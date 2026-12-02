"""Ticket A readiness gate. A blocked inventory is evidence, never a passing gate."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pyarrow.parquet as pq

from .baseline import inspect_config_approval, inspect_source_lock
from .contract_authority import audit_machine_contract
from .contracts import (
    CONTRACT_VERSION,
    TABLE_SCHEMAS,
    validate_document_cluster_rows,
    validate_document_membership_provenance,
    validate_foreign_keys,
    validate_lineage_edge_rows,
    validate_near_duplicate_candidate_rows,
    validate_retrieval_rows,
)
from .evidence import certify_body_variant_span
from .hashing import sha256_file, sha256_json, stable_id, utc_now_iso
from .inventory import (
    BLOB_SCOPE_RELATIVE,
    RAW_HASH_MANIFEST_RELATIVE,
    RAW_HASH_MANIFEST_VERSION,
    RAW_SOURCE_ID_RULE_VERSION,
    SOURCE_REVISION_EDGE_RULE_VERSION,
    SOURCE_REVISION_EDGES_MANIFEST_RELATIVE,
    SOURCE_REVISION_EDGES_MANIFEST_VERSION,
    _parse_aware_utc,
    derive_source_revision_edges,
)
from .rebuild_artifacts import RebuildBlocked, read_verified, require_decision, verified_path
from temporal.schema import ContractError as TemporalContractError
from .readiness import raw_input_blockers
from .retrieval_evidence import verify_retrieval_evidence
from .run import (
    config_fingerprints,
    get_run_dir,
    load_run_manifest,
    loaded_package_fingerprint,
    resolve_run_table_path,
    verified_run_ancestry,
)
from .storage import ArtifactConflict, read_json, read_yaml, verify_parquet_artifact, write_json_immutable

REQUIRED_TABLES = (
    "raw_inventory",
    "raw_hash_audit",
    "retrievals",
    "source_versions",
    "provenance_recovery_ledger",
    "body_variants",
    "document_memberships",
    "document_clusters",
    "lineage_edges",
    "near_duplicate_candidates",
    "missing_coverage_ledger",
    "coverage_ledger",
)


def _check(check_id: str, status: str, detail: str, evidence_path: str) -> dict[str, str]:
    return {"check_id": check_id, "status": status, "detail": detail, "evidence_path": evidence_path}


def _required_tables_for_run(repo_root: Path, manifest: dict[str, Any]) -> tuple[str, ...]:
    required = list(REQUIRED_TABLES)
    machine_schema = manifest.get("machine_schema") or {}
    schema_path = repo_root / "config" / "schema.yaml"
    if machine_schema.get("status") == "PRESENT" and schema_path.is_file():
        document = read_yaml(schema_path)
        for table_name in ("source_registry", "raw_source_versions"):
            table_def = document.get(table_name) if isinstance(document, dict) else None
            if isinstance(table_def, dict) and table_def.get("columns") is not None:
                if table_name not in required:
                    required.append(table_name)
    return tuple(required)


def _read_table(run_dir: Path, table_name: str) -> list[dict[str, Any]]:
    return pq.read_table(run_dir / "tables" / f"{table_name}.parquet").to_pylist()


def _persist_evaluation(run_dir: Path, result: dict[str, Any]) -> None:
    stamp = result["evaluated_at_real"].replace(":", "-")
    path = run_dir / "gates" / "A" / f"{stamp}_{uuid4().hex}.json"
    write_json_immutable(path, result)


def latest_gate_a_report(run_dir: Path) -> dict[str, Any] | None:
    paths = list((run_dir / "gates" / "A").glob("*.json"))
    if paths:
        reports = [read_json(p) for p in paths]
        reports.sort(key=lambda r: r.get("evaluated_at_real", ""))
        return reports[-1]
    legacy = run_dir / "gates" / "gate_A.json"
    return read_json(legacy) if legacy.is_file() else None


def require_gate_a(repo_root: Path, run_id: str, *, check_workspace: bool = True) -> dict[str, str]:
    """Bind a downstream stage to a verified readiness report in its run ancestry."""
    from .run import verify_stage_manifest
    from .storage import ArtifactConflict

    verified_run_ancestry(repo_root, run_id, check_workspace=check_workspace)
    current: str | None = run_id
    while current:
        run_dir = get_run_dir(repo_root, current)
        report = latest_gate_a_report(run_dir)
        if report is not None:
            if report.get("status") != "PASS":
                raise PermissionError(f"Gate A status is {report.get('status')}, expected PASS")
            semantic = {k: v for k, v in report.items() if k not in {"evaluated_at_real", "semantic_sha256"}}
            if report.get("semantic_sha256") != sha256_json(semantic):
                raise ArtifactConflict("Gate A report semantic hash mismatch")
            if report.get("gate") != "A" or report.get("run_id") != current:
                raise ArtifactConflict("Gate A report identity mismatch")
            checks = report.get("checks")
            if not checks or any(check.get("status") != "PASS" for check in checks):
                raise ArtifactConflict("Gate A report does not contain passing checks")
            manifest = load_run_manifest(
                repo_root, current, check_workspace=check_workspace and current == run_id
            )
            if report.get("run_manifest_semantic_sha256") != manifest["semantic_sha256"]:
                raise ArtifactConflict("Gate A run binding mismatch")
            lock_path = run_dir / "inputs" / "input_lock.json"
            lock = read_json(lock_path)
            lock_semantic = {k: v for k, v in lock.items() if k not in {"created_at_real", "semantic_sha256"}}
            if lock.get("semantic_sha256") != sha256_json(lock_semantic) or lock.get("status") != "READY":
                raise ArtifactConflict("Gate A input lock is not intact and ready")
            if report.get("input_lock_semantic_sha256") != lock["semantic_sha256"]:
                raise ArtifactConflict("Gate A input lock binding mismatch")
            verify_stage_manifest(
                repo_root, current, "inventory", check_workspace=check_workspace and current == run_id
            )
            return {"gate": "A", "run_id": current, "semantic_sha256": report["semantic_sha256"]}
        current = load_run_manifest(repo_root, current, check_workspace=False).get("parent_run_id")
    raise PermissionError(f"Gate A has not been evaluated for run {run_id}")


def evaluate_gate_a(repo_root: Path, run_id: str) -> dict[str, Any]:
    """Evaluate readiness using persisted evidence; returns non-PASS rather than masking blockers."""

    run_dir = get_run_dir(repo_root, run_id)
    manifest = load_run_manifest(repo_root, run_id)
    input_lock_path = run_dir / "inputs" / "input_lock.json"
    checks: list[dict[str, str]] = []
    if not input_lock_path.is_file():
        checks.append(_check("A-001", "NOT_RUN", "Inventory input_lock.json is absent", "inputs/input_lock.json"))
        semantic = {"gate": "A", "run_id": run_id, "status": "NOT_RUN", "checks": checks}
        result = {**semantic, "evaluated_at_real": utc_now_iso(), "semantic_sha256": sha256_json(semantic)}
        _persist_evaluation(run_dir, result)
        return result

    input_lock = read_json(input_lock_path)
    stage_report_path = run_dir / "reports" / "stage_4_3_reconciliation.json"
    stage_status = read_json(stage_report_path).get("status") if stage_report_path.is_file() else "NOT_RUN"
    checks.append(
        _check(
            "A-001",
            "PASS" if stage_status == "PASS" else "FAIL" if stage_status == "FAIL" else "BLOCKED",
            f"Stage 4.3 reconciliation={stage_status}",
            "reports/stage_4_3_reconciliation.json",
        )
    )

    table_rows: dict[str, list[dict[str, Any]]] = {}
    table_errors: list[str] = []
    for table_name in _required_tables_for_run(repo_root, manifest):
        path = run_dir / "tables" / f"{table_name}.parquet"
        manifest_path = path.with_suffix(path.suffix + ".manifest.json")
        try:
            verify_parquet_artifact(path, table_name)
            table = pq.read_table(path)
            if table.schema.names != TABLE_SCHEMAS[table_name].names:
                raise ValueError("schema field names do not match contract")
            if not manifest_path.is_file():
                raise ValueError("immutable Parquet manifest is absent")
            table_rows[table_name] = table.to_pylist()
        except Exception as exc:  # noqa: BLE001 - a gate must report every unreadable artifact as FAIL.
            table_errors.append(f"{table_name}: {type(exc).__name__}: {exc}")
    checks.append(
        _check(
            "A-002",
            "PASS" if not table_errors else "FAIL",
            "all required Ticket A tables are readable and match the contract" if not table_errors else "; ".join(table_errors),
            "tables/",
        )
    )

    raw_rows = table_rows.get("raw_inventory", [])
    read_errors = [row for row in raw_rows if row.get("read_status") != "OK"]
    filename_mismatches = [row for row in raw_rows if row.get("filename_hash_status") == "MISMATCH"]
    checks.append(
        _check(
            "A-003",
            "FAIL" if read_errors or filename_mismatches else "PASS",
            f"read_errors={len(read_errors)}; filename_hash_mismatches={len(filename_mismatches)}",
            "tables/raw_inventory.parquet",
        )
    )

    retrieval_rows = table_rows.get("retrievals", [])
    try:
        validate_retrieval_rows(retrieval_rows)
        duplicate_ids = len({row["retrieval_id"] for row in retrieval_rows}) != len(retrieval_rows)
        evidence_issues = verify_retrieval_evidence(
            repo_root,
            retrieval_rows,
            table_rows.get("source_versions", []),
            provenance_recovery_ledger=table_rows.get("provenance_recovery_ledger"),
        )
        first_issue = f"; first_issue={evidence_issues[0]}" if evidence_issues else ""
        checks.append(
            _check(
                "A-004",
                "FAIL" if duplicate_ids or evidence_issues else "PASS",
                f"retrieval_records={len(retrieval_rows)}; unique_retrieval_ids={len({row['retrieval_id'] for row in retrieval_rows})}; evidence_issues={len(evidence_issues)}{first_issue}",
                "tables/retrievals.parquet",
            )
        )
    except Exception as exc:  # noqa: BLE001 - a gate must report every contract failure as FAIL.
        checks.append(_check("A-004", "FAIL", f"retrieval contract violation: {exc}", "tables/retrievals.parquet"))

    strict_raw_paths = sum(bool(row.get("strict_input_eligible")) for row in raw_rows)
    unresolved_raw_paths = sum(row.get("source_provenance_status") == "UNRESOLVED_NO_ACQUISITION_EVIDENCE" for row in raw_rows)
    checks.append(
        _check(
            "A-005",
            "BLOCKED" if raw_input_blockers(raw_rows, table_rows.get("missing_coverage_ledger", [])) else "PASS",
            f"strict_raw_paths={strict_raw_paths}; unresolved_raw_paths={unresolved_raw_paths}",
            "tables/raw_inventory.parquet",
        )
    )

    source_lock = inspect_source_lock(repo_root)
    checks.append(
        _check(
            "A-006",
            "PASS" if source_lock.get("status") == "PASS" else "BLOCKED",
            source_lock.get("reason") or "source lock satisfied",
            "inputs/input_lock.json",
        )
    )
    bundle_path = run_dir / "inputs" / "proposed_config_bundle.yaml"
    bundle = read_yaml(bundle_path) if bundle_path.is_file() else {}
    current_approval = inspect_config_approval(repo_root, config_fingerprints(repo_root), mode=manifest.get("mode"))
    approval_matches = current_approval["status"] == "FROZEN" and all(bundle.get(key) == value for key, value in current_approval.items())
    checks.append(
        _check(
            "A-007",
            "PASS" if approval_matches else "BLOCKED",
            f"config bundle status={bundle.get('status', 'MISSING')}",
            "inputs/proposed_config_bundle.yaml",
        )
    )
    near_policy_rows = table_rows.get("near_duplicate_candidates", [])
    near_policy_blocked = any(row.get("policy_status") == "BLOCKED_UNFROZEN_SEMANTIC_POLICY" for row in near_policy_rows)
    checks.append(
        _check(
            "A-008",
            "BLOCKED" if near_policy_blocked else "PASS",
            "near-duplicate/copy/lineage policy remains unfrozen" if near_policy_blocked else "near-duplicate policy is versioned",
            "tables/near_duplicate_candidates.parquet",
        )
    )
    safety_scope = manifest.get("safety_scope", {})
    raw_roots = manifest.get("raw_input_roots", [])
    legacy_safe = safety_scope.get("legacy_decision_inputs") == "EXCLUDED" and raw_roots == ["data/raw/stage_4_4"]
    checks.append(
        _check(
            "A-009",
            "PASS" if legacy_safe else "FAIL",
            "new run consumes the declared raw root only; legacy decision artifacts are excluded" if legacy_safe else "run manifest safety scope is not intact",
            "run_manifest.yaml",
        )
    )
    lock_status = input_lock.get("status")
    checks.append(
        _check(
            "A-010",
            "PASS" if lock_status == "READY" else "BLOCKED",
            f"input lock status={lock_status}",
            "inputs/input_lock.json",
        )
    )

    fk_errors = validate_foreign_keys(table_rows)

    checks.append(
        _check(
            "A-011",
            "PASS" if not fk_errors else "FAIL",
            "all foreign keys resolve" if not fk_errors else f"{len(fk_errors)} FK violations; first: {fk_errors[0]}",
            "tables/",
        )
    )

    membership_errors = validate_document_membership_provenance(table_rows)
    checks.append(
        _check(
            "A-012",
            "PASS" if not membership_errors else "FAIL",
            (
                "document_memberships provenance and strict eligibility verified"
                if not membership_errors
                else f"{len(membership_errors)} membership provenance violations; first: {membership_errors[0]}"
            ),
            "tables/document_memberships.parquet",
        )
    )

    statuses = {check["status"] for check in checks}
    status = "FAIL" if "FAIL" in statuses else "BLOCKED" if "BLOCKED" in statuses else "NOT_RUN" if "NOT_RUN" in statuses else "PASS"
    semantic = {
        "gate": "A",
        "run_id": run_id,
        "status": status,
        "checks": checks,
        "input_lock_semantic_sha256": input_lock.get("semantic_sha256"),
        "run_manifest_semantic_sha256": manifest.get("semantic_sha256"),
        "commands": [
            f"python -m kg_pipeline inventory --run {run_id} --verify-inputs",
            f"python -m kg_pipeline verify --run {run_id} --gate A",
        ],
    }
    result = {**semantic, "evaluated_at_real": utc_now_iso(), "semantic_sha256": sha256_json(semantic)}
    _persist_evaluation(run_dir, result)
    return result


STAGE_4_5_CONTRACT_TABLES: tuple[str, ...] = (
    "document_memberships",
    "document_clusters",
    "near_duplicate_candidates",
    "lineage_edges",
)

GATE_A_BLOCKER_REMEDIATION: dict[str, str] = {
    "A-001": "Produce and verify reports/stage_4_3_reconciliation.json with status PASS (Stage 4.3 reconciliation).",
    "A-005": "Resolve raw_input_blockers() in tables/raw_inventory.parquet and missing_coverage_ledger; keep known failed blobs excluded rather than relabeling them strict.",
    "A-006": "Verify data/manifests/sources.lock.json via inspect_source_lock() without unapproved edits to protocol_v1.yaml or sources.lock.json.",
    "A-007": "Obtain approved config baseline (data/manifests/config_baseline.json) matching the active config and runs/<run_id>/inputs/proposed_config_bundle.yaml.",
    "A-010": "Ensure inputs/input_lock.json reaches status READY.",
}


def _add_blocker(blockers: list[str], code: str) -> None:
    if code not in blockers:
        blockers.append(code)


def _verify_stage_4_5_locked_inputs(
    repo_root: Path,
    run_id: str,
    run_dir: Path,
    manifest: dict[str, Any] | None,
    stage_inputs_ref: dict[str, Any] | None,
    blockers: list[str],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, dict[str, Any]], str | None]:
    ref = stage_inputs_ref
    if ref is None:
        ref_path = run_dir / "inputs" / "stage_4_5_inputs.ref.json"
        if ref_path.is_file():
            try:
                loaded_ref = read_json(ref_path)
                if isinstance(loaded_ref, dict):
                    ref = loaded_ref
            except Exception:
                ref = None
    if not isinstance(ref, dict) or not ref.get("path") or not ref.get("sha256"):
        _add_blocker(blockers, "STAGE_4_5_LOCKED_INPUTS_MISSING")
        _add_blocker(blockers, "COPY_ORIGIN_EVIDENCE_MISSING")
        _add_blocker(blockers, "NEAR_DUPLICATE_POLICY_NOT_LOCKED")
        return None, None, {}, None

    try:
        inputs = read_verified(repo_root, ref)
    except (RebuildBlocked, OSError, ValueError):
        _add_blocker(blockers, "STAGE_4_5_LOCKED_INPUTS_INVALID")
        _add_blocker(blockers, "COPY_ORIGIN_EVIDENCE_MISSING")
        _add_blocker(blockers, "NEAR_DUPLICATE_POLICY_NOT_LOCKED")
        return None, None, {}, None
    resolved_input_sha = str(ref["sha256"])

    expected_manifest_sha = (manifest or {}).get("semantic_sha256")
    if (
        not isinstance(inputs, dict)
        or manifest is None
        or inputs.get("run_id") != run_id
        or inputs.get("stage") != "4.5"
        or inputs.get("phase") not in {"pilot", "main"}
        or inputs.get("run_manifest_sha256") != expected_manifest_sha
    ):
        _add_blocker(blockers, "STAGE_4_5_INPUT_SCOPE_MISMATCH")

    try:
        require_decision(
            repo_root,
            str(inputs.get("execution_decision_id") or ""),
            action="approve_stage_execution",
            bindings={
                "stage": "4.5",
                "phase": str(inputs.get("phase") or ""),
                "input_manifest_sha256": str(ref.get("sha256") or ""),
                "run_manifest_sha256": str(expected_manifest_sha or ""),
            },
        )
    except (RebuildBlocked, OSError, ValueError):
        _add_blocker(blockers, "STAGE_4_5_APPROVAL_DECISION_INVALID")

    refs = inputs.get("references") if isinstance(inputs, dict) else None
    if not isinstance(refs, dict) or set(refs) != {"dedup_policy", "copy_origin_evidence"}:
        _add_blocker(blockers, "STAGE_4_5_INPUT_REFERENCES_INVALID")
        return None, None, {}, resolved_input_sha

    locked_policy: dict[str, Any] | None = None
    try:
        policy_path = verified_path(repo_root, refs["dedup_policy"])
        pol_payload = read_verified(repo_root, refs["dedup_policy"])
        alg_ver = pol_payload.get("algorithm_version") if isinstance(pol_payload, dict) else None
        pol_run_id = pol_payload.get("run_id") if isinstance(pol_payload, dict) else None
        pol_manifest_sha = pol_payload.get("run_manifest_sha256") if isinstance(pol_payload, dict) else None
        pol_sha_decl = pol_payload.get("policy_sha256") if isinstance(pol_payload, dict) else None
        if (
            isinstance(pol_payload, dict)
            and pol_payload.get("policy_status") == "STAGE_4_5_LOCKED_POLICY"
            and isinstance(alg_ver, str)
            and bool(alg_ver.strip())
            and pol_run_id in (None, run_id)
            and pol_manifest_sha in (None, expected_manifest_sha)
            and (pol_sha_decl is None or pol_sha_decl == sha256_file(policy_path))
        ):
            locked_policy = pol_payload
        else:
            _add_blocker(blockers, "NEAR_DUPLICATE_POLICY_NOT_LOCKED")
    except (RebuildBlocked, OSError, ValueError):
        _add_blocker(blockers, "NEAR_DUPLICATE_POLICY_NOT_LOCKED")

    copy_origin: dict[str, Any] | None = None
    attested_basis: dict[str, dict[str, Any]] = {}
    evidence_bad = False
    try:
        ev_payload = read_verified(repo_root, refs["copy_origin_evidence"])
        rule_ver = ev_payload.get("rule_version") if isinstance(ev_payload, dict) else None
        if (
            not isinstance(ev_payload, dict)
            or manifest is None
            or ev_payload.get("run_id") != run_id
            or ev_payload.get("run_manifest_sha256") != expected_manifest_sha
            or not isinstance(rule_ver, str)
            or not rule_ver.strip()
        ):
            _add_blocker(blockers, "COPY_ORIGIN_EVIDENCE_SCOPE_MISMATCH")
            evidence_bad = True
        else:
            copy_origin = ev_payload
            raw_items = ev_payload.get("evidence_items")
            items_iter: list[tuple[str, dict[str, Any]]] = []
            if isinstance(raw_items, dict):
                items_iter = [(str(k), v) for k, v in raw_items.items() if isinstance(v, dict)]
                if len(items_iter) != len(raw_items):
                    evidence_bad = True
            elif isinstance(raw_items, list):
                for item in raw_items:
                    if isinstance(item, dict) and isinstance(item.get("basis_ref"), str) and item["basis_ref"].strip():
                        items_iter.append((item["basis_ref"], item))
                    else:
                        evidence_bad = True
            else:
                evidence_bad = True

            for basis_ref, item in items_iter:
                item_run_id = item.get("run_id")
                if item_run_id is not None and item_run_id != run_id:
                    evidence_bad = True
                    continue
                art_ref = item.get("artifact_ref")
                if art_ref is None and "path" in item and "sha256" in item:
                    art_ref = {"path": item["path"], "sha256": item["sha256"]}
                if not isinstance(art_ref, dict):
                    evidence_bad = True
                    continue
                try:
                    verified_path(repo_root, art_ref)
                except (RebuildBlocked, OSError, ValueError):
                    evidence_bad = True
                    continue
                hit_raw_blobs = {
                    str(h["raw_blob_sha256"])
                    for h in item.get("hits", [])
                    if isinstance(h, dict) and isinstance(h.get("raw_blob_sha256"), str)
                }
                if not hit_raw_blobs:
                    hit_raw_blobs = {str(art_ref["sha256"])}
                attested_basis[basis_ref] = {
                    "path": str(art_ref["path"]),
                    "sha256": str(art_ref["sha256"]),
                    "run_id": item_run_id or run_id,
                    "body_variant_id": item.get("body_variant_id") if isinstance(item.get("body_variant_id"), str) else None,
                    "source_version_ids": set(item.get("source_version_ids", [])) if isinstance(item.get("source_version_ids"), list) else None,
                    "upstream_origins": set(item.get("upstream_origins", [])) if isinstance(item.get("upstream_origins"), list) else None,
                    "hit_raw_blobs": hit_raw_blobs,
                }
            if evidence_bad:
                _add_blocker(blockers, "COPY_ORIGIN_EVIDENCE_VERIFICATION_FAILED")
                attested_basis = {}
    except (RebuildBlocked, OSError, ValueError):
        _add_blocker(blockers, "COPY_ORIGIN_EVIDENCE_MISSING")
        attested_basis = {}

    return locked_policy, copy_origin, attested_basis, resolved_input_sha


def _verify_stage_4_5_tables(
    repo_root: Path,
    run_id: str,
    run_dir: Path,
    locked_policy: dict[str, Any] | None,
    copy_origin: dict[str, Any] | None,
    attested_basis: dict[str, dict[str, Any]],
    blockers: list[str],
    *,
    is_child_run: bool = False,
) -> tuple[list[str], int, dict[str, Path], str]:
    attested_lineage_rows = 0
    validators = {
        "document_clusters": validate_document_cluster_rows,
        "near_duplicate_candidates": validate_near_duplicate_candidate_rows,
        "lineage_edges": validate_lineage_edge_rows,
    }
    output_only_tables = {"document_clusters", "near_duplicate_candidates", "lineage_edges"}
    loaded: dict[str, list[dict[str, Any]]] = {}
    table_paths: dict[str, Path] = {}
    lineage_table_invalid = False
    for table_name in ("document_memberships", "body_variants", "source_versions", "retrievals", "document_clusters", "near_duplicate_candidates", "lineage_edges"):
        local_path = run_dir / "tables" / f"{table_name}.parquet"
        path: Path | None = local_path if local_path.is_file() else None
        if path is None and not (is_child_run and table_name in output_only_tables):
            try:
                path = resolve_run_table_path(repo_root, run_id, table_name)
            except FileNotFoundError:
                path = None
            except Exception:  # noqa: BLE001 - fail-closed on parent lineage / producer conflicts.
                _add_blocker(blockers, f"STAGE_4_5_TABLE_INVALID:{table_name}")
                if table_name == "lineage_edges":
                    lineage_table_invalid = True
                continue
        if path is None or not path.is_file():
            continue
        try:
            if path.with_suffix(".parquet.manifest.json").is_file():
                verify_parquet_artifact(path, table_name)
            rows = pq.read_table(path).to_pylist()
            if table_name in validators:
                validators[table_name](rows)
            loaded[table_name] = rows
            table_paths[table_name] = path
        except Exception:  # noqa: BLE001 - fail-closed on any corrupt or schema-invalid Stage 4.5 table.
            _add_blocker(blockers, f"STAGE_4_5_TABLE_INVALID:{table_name}")
            if table_name == "lineage_edges":
                lineage_table_invalid = True

    strict_membership_ids = [
        str(row["membership_id"])
        for row in loaded.get("document_memberships", [])
        if row.get("strict_input_eligible") is True and isinstance(row.get("membership_id"), str) and row["membership_id"]
    ]

    for row in loaded.get("near_duplicate_candidates", []):
        pstat = row.get("policy_status")
        mdec = row.get("merge_decision")
        if pstat == "STAGE_4_5_LOCKED_POLICY" or mdec == "MERGED":
            if locked_policy is None or row.get("algorithm_version") != locked_policy.get("algorithm_version"):
                _add_blocker(blockers, "UNVERIFIED_LOCKED_POLICY_LABEL")
            elif mdec == "MERGED" and row.get("basis_ref") not in attested_basis:
                _add_blocker(blockers, "UNVERIFIED_NEAR_DUP_MERGE_BASIS")
        if "body_variants" in loaded:
            valid_bv_ids = {bv["body_variant_id"] for bv in loaded["body_variants"]}
            for endpoint in (row.get("left_body_variant_id"), row.get("right_body_variant_id")):
                if endpoint is not None and endpoint not in valid_bv_ids:
                    _add_blocker(blockers, "STAGE_4_5_ORPHAN_BODY_VARIANT_REF")

    if "document_clusters" in loaded and strict_membership_ids:
        clustered_members: list[str] = []
        valid_bv_ids = {bv["body_variant_id"] for bv in loaded.get("body_variants", [])}
        for cl in loaded["document_clusters"]:
            if valid_bv_ids and cl.get("body_variant_id") not in valid_bv_ids:
                _add_blocker(blockers, "STAGE_4_5_ORPHAN_BODY_VARIANT_REF")
            clustered_members.extend(json.loads(cl["member_ids_json"]))
        if len(clustered_members) != len(set(clustered_members)) or set(clustered_members) != set(strict_membership_ids):
            _add_blocker(blockers, "STAGE_4_5_CLUSTER_MEMBERSHIP_COVERAGE_MISMATCH")

    sv_by_id = {sv["source_version_id"]: sv for sv in loaded.get("source_versions", [])}
    retr_by_id = {rt["retrieval_id"]: rt for rt in loaded.get("retrievals", [])}
    strict_mems = [
        m
        for m in loaded.get("document_memberships", [])
        if m.get("strict_input_eligible") is True and isinstance(m.get("membership_id"), str) and m["membership_id"]
    ]
    mem_ownership = {
        (m.get("raw_blob_sha256"), m.get("body_variant_id"), rid)
        for m in strict_mems
        for rid in json.loads(m.get("retrieval_ids_json") or "[]")
    }
    for row in loaded.get("lineage_edges", []):
        if sv_by_id:
            for sv_col in ("from_source_version_id", "to_source_version_id"):
                sv_val = row.get(sv_col)
                if sv_val is not None and sv_val not in sv_by_id:
                    _add_blocker(blockers, "STAGE_4_5_ORPHAN_SOURCE_VERSION_REF")
        if row.get("evidence_status") == "ATTESTED":
            attested_lineage_rows += 1
            bref = row.get("basis_ref")
            ev_path = row.get("evidence_path")
            if (
                copy_origin is None
                or not isinstance(bref, str)
                or bref not in attested_basis
                or row.get("rule_version") != copy_origin.get("rule_version")
            ):
                _add_blocker(blockers, "UNVERIFIED_ATTESTED_LINEAGE_EDGE")
            elif ev_path is not None and ev_path != attested_basis[bref]["path"]:
                _add_blocker(blockers, "UNVERIFIED_ATTESTED_LINEAGE_EDGE")
            else:
                basis_meta = attested_basis[bref]
                allowed_svs = basis_meta.get("source_version_ids")
                sv_id = row.get("from_source_version_id")
                if allowed_svs is not None and sv_id not in allowed_svs:
                    _add_blocker(blockers, "UNVERIFIED_ATTESTED_LINEAGE_EDGE")
                allowed_origins = basis_meta.get("upstream_origins")
                uorg = row.get("upstream_origin_id")
                if allowed_origins is not None and uorg is not None and uorg not in allowed_origins:
                    _add_blocker(blockers, "UNVERIFIED_ATTESTED_LINEAGE_EDGE")
                if sv_by_id and retr_by_id and isinstance(sv_id, str) and sv_id in sv_by_id:
                    rid = sv_by_id[sv_id].get("retrieval_id")
                    retr = retr_by_id.get(rid)
                    bv_meta = basis_meta.get("body_variant_id")
                    hit_blobs = basis_meta.get("hit_raw_blobs") or set()
                    if retr is None or retr.get("raw_blob_sha256") not in hit_blobs:
                        _add_blocker(blockers, "UNVERIFIED_ATTESTED_LINEAGE_EDGE")
                    elif isinstance(bv_meta, str) and (retr.get("raw_blob_sha256"), bv_meta, rid) not in mem_ownership:
                        _add_blocker(blockers, "UNVERIFIED_ATTESTED_LINEAGE_EDGE")

    if lineage_table_invalid:
        lineage_table_state = "INVALID"
    elif "lineage_edges" not in loaded:
        lineage_table_state = "NOT_CREATED"
    elif len(loaded["lineage_edges"]) == 0:
        lineage_table_state = "EXISTS_EMPTY"
    else:
        lineage_table_state = "POPULATED"

    return strict_membership_ids, attested_lineage_rows, table_paths, lineage_table_state


def _verify_stage_4_5_execution(
    repo_root: Path,
    run_id: str,
    run_dir: Path,
    manifest: dict[str, Any] | None,
    input_manifest_sha256: str | None,
    input_readiness_status: str,
    strict_membership_ids: list[str],
    attested_lineage_rows: int,
    table_paths: dict[str, Path],
    lineage_table_state: str,
    stage_execution_ref: dict[str, Any] | None,
) -> tuple[str, list[str]]:
    from .run import loaded_package_fingerprint, verify_stage_manifest

    exec_blockers: list[str] = []
    if manifest and manifest.get("parent_run_id"):
        if (run_dir / "reports" / "stage_4_5_manifest.yaml").is_file():
            try:
                verify_stage_manifest(repo_root, run_id, "stage_4_5", check_workspace=False)
            except (ArtifactConflict, OSError, ValueError):
                _add_blocker(exec_blockers, "STAGE_4_5_MANIFEST_INVALID")
        elif input_readiness_status == "PASS" and stage_execution_ref is not None:
            _add_blocker(exec_blockers, "STAGE_4_5_MANIFEST_MISSING")
    ref = stage_execution_ref
    if ref is None:
        ref_path = run_dir / "reports" / "stage_4_5_execution.ref.json"
        if ref_path.is_file():
            try:
                loaded_ref = read_json(ref_path)
                if isinstance(loaded_ref, dict):
                    ref = loaded_ref
            except Exception:
                ref = None

    if not isinstance(ref, dict) or not ref.get("path") or not ref.get("sha256"):
        if input_readiness_status != "PASS":
            return "BLOCKED", ["INPUT_READINESS_BLOCKED"]
        return "NOT_RUN_OR_INCOMPLETE", ["STAGE_4_5_EXECUTION_RECORD_MISSING"]

    if input_readiness_status != "PASS":
        _add_blocker(exec_blockers, "INPUT_READINESS_BLOCKED")

    try:
        exec_payload = read_verified(repo_root, ref)
    except (RebuildBlocked, OSError, ValueError):
        _add_blocker(exec_blockers, "STAGE_4_5_EXECUTION_RECORD_INVALID")
        return "BLOCKED", exec_blockers

    expected_manifest_sha = (manifest or {}).get("semantic_sha256")
    if (
        not isinstance(exec_payload, dict)
        or manifest is None
        or not input_manifest_sha256
        or exec_payload.get("run_id") != run_id
        or exec_payload.get("stage") != "4.5"
        or exec_payload.get("status") != "COMPLETE"
        or exec_payload.get("run_manifest_sha256") != expected_manifest_sha
        or exec_payload.get("input_manifest_sha256") != input_manifest_sha256
    ):
        _add_blocker(exec_blockers, "EXECUTION_RECORD_INVALID_OR_SCOPE_MISMATCH")

    evaluated_ids = exec_payload.get("evaluated_membership_ids") if isinstance(exec_payload, dict) else None
    if (
        not strict_membership_ids
        or not isinstance(evaluated_ids, list)
        or any(not isinstance(mid, str) or not mid for mid in evaluated_ids)
        or len(set(evaluated_ids)) != len(evaluated_ids)
        or set(evaluated_ids) != set(strict_membership_ids)
    ):
        _add_blocker(exec_blockers, "EXECUTION_MEMBERSHIP_COVERAGE_MISMATCH")

    if exec_payload.get("attested_edge_count") != attested_lineage_rows:
        _add_blocker(exec_blockers, "EXECUTION_LINEAGE_COUNT_MISMATCH")
    exec_fp = exec_payload.get("producer_code_fingerprint_sha256") if isinstance(exec_payload, dict) else None
    if exec_fp is not None and exec_fp != loaded_package_fingerprint():
        _add_blocker(exec_blockers, "PRODUCER_CODE_FINGERPRINT_MISMATCH")

    required_outputs = ("document_clusters", "near_duplicate_candidates", "lineage_edges")
    out_refs = exec_payload.get("output_artifacts") if isinstance(exec_payload, dict) else None
    if lineage_table_state == "NOT_CREATED" or not isinstance(out_refs, dict):
        _add_blocker(exec_blockers, "EXECUTION_OUTPUT_ARTIFACT_INVALID")
    else:
        for table_name in required_outputs:
            actual_path = table_paths.get(table_name)
            art_ref = out_refs.get(table_name)
            if actual_path is None or not isinstance(art_ref, dict):
                _add_blocker(exec_blockers, "EXECUTION_OUTPUT_ARTIFACT_INVALID")
                continue
            try:
                verified_out = verified_path(repo_root, art_ref)
                if verified_out.resolve() != actual_path.resolve():
                    _add_blocker(exec_blockers, "EXECUTION_OUTPUT_ARTIFACT_INVALID")
            except (RebuildBlocked, OSError, ValueError):
                _add_blocker(exec_blockers, "EXECUTION_OUTPUT_ARTIFACT_INVALID")

    if exec_blockers:
        return "BLOCKED", exec_blockers
    return "PASS", []


def evaluate_stage_4_5_readiness(
    repo_root: Path,
    run_id: str,
    *,
    stage_inputs_ref: dict[str, Any] | None = None,
    stage_execution_ref: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Separate schema compliance, locked Stage 4.5 input readiness, and execution coverage verification."""
    run_dir = get_run_dir(repo_root, run_id)
    contract_root = (
        repo_root
        if (repo_root / "config" / "schema.yaml").is_file()
        else Path(__file__).resolve().parents[2]
    )
    schema_audit = audit_machine_contract(contract_root, list(STAGE_4_5_CONTRACT_TABLES))
    schema_status = "PASS" if schema_audit.get("status") == "PASS" else "BLOCKED"
    evidence_blockers: list[str] = []

    try:
        manifest = load_run_manifest(repo_root, run_id, check_workspace=False)
    except Exception:  # noqa: BLE001 - missing or corrupted run manifest blocks execution readiness.
        manifest = None
        _add_blocker(evidence_blockers, "RUN_MANIFEST_INVALID_OR_MISSING")

    is_child_run = bool(manifest and manifest.get("parent_run_id"))
    if is_child_run:
        try:
            require_gate_a(repo_root, run_id, check_workspace=False)
            gate_a_status = "PASS"
            failing_gate_a_checks = []
        except Exception:  # noqa: BLE001 - fail-closed on missing/invalid ancestor Gate A.
            gate_a_status = "BLOCKED"
            failing_gate_a_checks = ["ANCESTOR_GATE_A"]
            _add_blocker(evidence_blockers, "GATE_A_NOT_PASS")
    else:
        gate_a = evaluate_gate_a(repo_root, run_id)
        gate_a_status = str(gate_a.get("status", "BLOCKED"))
        failing_gate_a_checks = [
            check["check_id"]
            for check in gate_a.get("checks", [])
            if check.get("status") != "PASS"
        ]
        if gate_a_status != "PASS":
            _add_blocker(evidence_blockers, "GATE_A_NOT_PASS")

    locked_policy, copy_origin, attested_basis, input_manifest_sha256 = _verify_stage_4_5_locked_inputs(
        repo_root,
        run_id,
        run_dir,
        manifest,
        stage_inputs_ref,
        evidence_blockers,
    )
    if stage_inputs_ref is not None and input_manifest_sha256 is not None:
        try:
            inputs_meta = read_verified(repo_root, stage_inputs_ref)
            locked_fp = inputs_meta.get("producer_code_fingerprint_sha256")
            if isinstance(locked_fp, str) and locked_fp != loaded_package_fingerprint():
                _add_blocker(evidence_blockers, "PRODUCER_CODE_FINGERPRINT_MISMATCH")
        except Exception:  # noqa: BLE001
            pass

    strict_membership_ids, attested_lineage_rows, table_paths, lineage_table_state = _verify_stage_4_5_tables(
        repo_root,
        run_id,
        run_dir,
        locked_policy,
        copy_origin,
        attested_basis,
        evidence_blockers,
        is_child_run=is_child_run,
    )

    input_readiness_status = "PASS" if (schema_status == "PASS" and not evidence_blockers) else "BLOCKED"
    evidence_status = "PASS" if not evidence_blockers else "BLOCKED"
    overall_status = input_readiness_status

    execution_verification_status, execution_blockers = _verify_stage_4_5_execution(
        repo_root,
        run_id,
        run_dir,
        manifest,
        input_manifest_sha256,
        input_readiness_status,
        strict_membership_ids,
        attested_lineage_rows,
        table_paths,
        lineage_table_state,
        stage_execution_ref,
    )

    blocker_guidance = dict(GATE_A_BLOCKER_REMEDIATION)
    if not is_child_run:
        for check in gate_a.get("checks", []):
            cid = check.get("check_id")
            if check.get("status") != "PASS" and cid and cid not in blocker_guidance:
                blocker_guidance[cid] = str(check.get("detail") or f"Resolve failing Gate A check {cid}.")

    return {
        "run_id": run_id,
        "status": overall_status,
        "schema_status": schema_status,
        "input_readiness_status": input_readiness_status,
        "evidence_status": evidence_status,
        "execution_verification_status": execution_verification_status,
        "execution_blockers": execution_blockers,
        "lineage_table_state": lineage_table_state,
        "zero_attested_edges_implies_independence": False,
        "attested_lineage_edge_count": attested_lineage_rows,
        "strict_membership_count": len(strict_membership_ids),
        "gate_a_status": gate_a_status,
        "contract_tables": list(STAGE_4_5_CONTRACT_TABLES),
        "schema_audit": schema_audit,
        "evidence_blockers": evidence_blockers,
        "failing_gate_a_checks": failing_gate_a_checks,
        "gate_a_blocker_guidance": blocker_guidance,
    }


def latest_gate_g2_report(run_dir: Path) -> dict[str, Any] | None:
    paths = list((run_dir / "gates" / "G2").glob("*.json"))
    if paths:
        reports = [read_json(p) for p in paths]
        reports.sort(key=lambda r: r.get("evaluated_at_real", ""))
        return reports[-1]
    legacy = run_dir / "gates" / "gate_G2.json"
    return read_json(legacy) if legacy.is_file() else None


def evaluate_m1_structure(repo_root: Path, run_id: str) -> dict[str, Any]:
    """Evaluate structural diagnostics only; these cannot certify scientific G2.

    validates evidence span cryptographic integrity, temporal separation,
    point-in-time entity resolution, strict conservation accounting, and snapshot manifest parity.
    """
    run_dir = get_run_dir(repo_root, run_id)
    checks: list[dict[str, str]] = []

    # Read M1 pipeline tables if present
    claims_path = run_dir / "tables" / "extracted_claims.parquet"
    facts_path = run_dir / "tables" / "fact_versions.parquet"
    decisions_path = run_dir / "tables" / "adjudication_decisions.parquet"
    edges_path = run_dir / "tables" / "snapshot_edges.parquet"
    snapshots_dir = run_dir / "snapshots"

    claims_rows: list[dict[str, Any]] = []
    if claims_path.is_file():
        try:
            claims_rows = pq.read_table(claims_path).to_pylist()
        except Exception:
            claims_rows = []

    facts_rows: list[dict[str, Any]] = []
    if facts_path.is_file():
        try:
            facts_rows = pq.read_table(facts_path).to_pylist()
        except Exception:
            facts_rows = []

    decisions_rows: list[dict[str, Any]] = []
    if decisions_path.is_file():
        try:
            decisions_rows = pq.read_table(decisions_path).to_pylist()
        except Exception:
            decisions_rows = []

    edges_rows: list[dict[str, Any]] = []
    if edges_path.is_file():
        try:
            edges_rows = pq.read_table(edges_path).to_pylist()
        except Exception:
            edges_rows = []

    # G2-001: Evaluated count check (must fail/block if evaluated_count == 0)
    evaluated_count = len(claims_rows) + len(facts_rows) + len(edges_rows)
    if evaluated_count == 0:
        checks.append(
            _check(
                "G2-001",
                "FAIL",
                f"evaluated_count == 0 (claims={len(claims_rows)}, facts={len(facts_rows)}, edges={len(edges_rows)}); G2 requires evaluated_count > 0",
                "tables/",
            )
        )
    else:
        checks.append(
            _check(
                "G2-001",
                "PASS",
                f"evaluated_count={evaluated_count} (claims={len(claims_rows)}, facts={len(facts_rows)}, edges={len(edges_rows)})",
                "tables/",
            )
        )

    # G2-002: Evidence Span & Hash Cryptographic Integrity
    span_errors: list[str] = []
    bv_cache: dict[str, tuple[dict[str, Any], str]] = {}
    bv_path = run_dir / "tables" / "body_variants.parquet"
    if bv_path.is_file():
        try:
            bv_table = pq.read_table(bv_path).to_pylist()
            for b_row in bv_table:
                b_id = b_row.get("body_variant_id")
                rel_p = b_row.get("body_blob_relative_path")
                if b_id and rel_p:
                    full_p = run_dir / rel_p
                    if full_p.is_file():
                        bv_cache[b_id] = (b_row, full_p.read_bytes().decode("utf-8"))
        except Exception:
            pass

    for c in claims_rows:
        cid = c.get("claim_id")
        b_id = c.get("body_variant_id")
        start = c.get("evidence_span_start")
        end = c.get("evidence_span_end")
        h = c.get("evidence_text_hash")
        if h in ("placeholder", "placeholder_hash", "") or h is None:
            span_errors.append(f"Claim {cid} has placeholder/empty evidence_text_hash: {h}")
            continue
        if start is None or end is None or start >= end:
            span_errors.append(f"Claim {cid} has invalid span [{start}, {end})")
            continue
        if b_id in bv_cache:
            b_row, text = bv_cache[b_id]
            try:
                span = certify_body_variant_span(b_row, text, start, end)
            except TemporalContractError as exc:
                span_errors.append(f"Claim {cid} failed span certification: {exc}")
            else:
                if h != span.text_sha256:
                    span_errors.append(f"Claim {cid} hash mismatch: expected {span.text_sha256}, got {h}")
        else:
            span_errors.append(f"Claim {cid} referenced body_variant {b_id} text blob not found in text cache")

    checks.append(
        _check(
            "G2-002",
            "FAIL" if span_errors else "PASS",
            f"verified {len(claims_rows)} evidence spans; errors={len(span_errors)}" if not span_errors else f"span verification failed: {span_errors[:3]}",
            "tables/extracted_claims.parquet",
        )
    )

    # G2-003: Temporal Decoupling & Invariant Verification
    temp_errors: list[str] = []
    for f in facts_rows:
        fid = f.get("fact_version_id")
        obs_str = f.get("evidence_observed_at")
        ing_str = f.get("ingested_at_real")
        if not obs_str:
            temp_errors.append(f"Fact {fid} missing evidence_observed_at")
        if not ing_str:
            temp_errors.append(f"Fact {fid} missing ingested_at_real")
        vf = f.get("valid_from")
        vt = f.get("valid_to")
        if vf and vt and vf >= vt:
            temp_errors.append(f"Fact {fid} valid_from {vf} >= valid_to {vt}")

    checks.append(
        _check(
            "G2-003",
            "FAIL" if temp_errors else "PASS",
            f"verified temporal integrity of {len(facts_rows)} facts" if not temp_errors else f"temporal violations: {temp_errors[:3]}",
            "tables/fact_versions.parquet",
        )
    )

    # G2-004: Point-in-Time Entity Resolution & No Future Mapping Leakage
    future_errors: list[str] = []
    if snapshots_dir.is_dir():
        for snap_dir in sorted(snapshots_dir.iterdir()):
            if not snap_dir.is_dir():
                continue
            manifest_p = snap_dir / "snapshot_manifest.yaml"
            if not manifest_p.is_file():
                manifest_p = snap_dir / "snapshot_manifest.json"
            if not manifest_p.is_file():
                continue
            try:
                m_data = read_yaml(manifest_p) if manifest_p.suffix in (".yaml", ".yml") else read_json(manifest_p)
                cutoff_raw = m_data.get("cutoff")
                if not cutoff_raw:
                    continue
                if isinstance(cutoff_raw, datetime):
                    cutoff_dt = cutoff_raw
                else:
                    cutoff_dt = datetime.fromisoformat(str(cutoff_raw).replace("Z", "+00:00"))
                if cutoff_dt.tzinfo is None or cutoff_dt.utcoffset() is None:
                    raise ValueError("snapshot cutoff lacks an explicit timezone")
                # Check edges against support
                supp_p = snap_dir / "snapshot_edge_support.parquet"
                if supp_p.is_file():
                    supp_rows = pq.read_table(supp_p).to_pylist()
                    fact_by_id = {row["fact_version_id"]: row for row in facts_rows if row.get("fact_version_id")}
                    for s in supp_rows:
                        f_vid = s.get("fact_version_id")
                        f_match = fact_by_id.get(f_vid)
                        if f_match:
                            f_obs = f_match.get("evidence_observed_at")
                            if f_obs:
                                f_obs_dt = f_obs if isinstance(f_obs, datetime) else datetime.fromisoformat(str(f_obs).replace("Z", "+00:00"))
                                if f_obs_dt.tzinfo is None or f_obs_dt.utcoffset() is None:
                                    raise ValueError(f"fact {f_vid} observation lacks an explicit timezone")
                                if f_obs_dt > cutoff_dt:
                                    future_errors.append(f"Snapshot {snap_dir.name} has fact {f_vid} with obs {f_obs} > cutoff {cutoff_dt.isoformat()}")

                # Check point-in-time entity resolution: no future entity mappings in snapshot
                ent_path = run_dir / "tables" / "entity_mapping_versions.parquet"
                if not ent_path.is_file():
                    try:
                        ent_path = resolve_run_table_path(repo_root, run_id, "entity_mapping_versions")
                    except Exception:
                        pass
                if ent_path.is_file():
                    ent_rows = pq.read_table(ent_path).to_pylist()
                    future_mappings: dict[str, str] = {}
                    for erow in ent_rows:
                        m_avail = erow.get("mapping_available_at")
                        if m_avail:
                            m_dt = m_avail if isinstance(m_avail, datetime) else datetime.fromisoformat(str(m_avail).replace("Z", "+00:00"))
                            if m_dt.tzinfo is None or m_dt.utcoffset() is None:
                                raise ValueError("entity mapping availability lacks an explicit timezone")
                            if m_dt > cutoff_dt:
                                future_mappings[erow.get("canonical_entity_id")] = erow.get("mention")

                    edges_p = snap_dir / "snapshot_edges.parquet"
                    if edges_p.is_file() and future_mappings:
                        e_rows = pq.read_table(edges_p).to_pylist()
                        for er in e_rows:
                            sub = er.get("subject_id")
                            obj = er.get("object_id")
                            for ent_id in (sub, obj):
                                if ent_id in future_mappings and ent_id != future_mappings[ent_id]:
                                    future_errors.append(
                                        f"Snapshot {snap_dir.name} has future mapped entity {ent_id} "
                                        f"(mapping available after cutoff {cutoff_dt.isoformat()})"
                                    )
            except Exception as e:
                future_errors.append(f"Error checking snapshot {snap_dir.name}: {e}")

    checks.append(
        _check(
            "G2-004",
            "FAIL" if future_errors else "PASS",
            "no future evidence or entity mappings in snapshots" if not future_errors else f"future leakage: {future_errors[:3]}",
            "snapshots/",
        )
    )

    # G2-005: Strict Conservation Accounting
    conservation_errors: list[str] = []
    if len(claims_rows) > 0:
        claimed_ids = {c["claim_id"] for c in claims_rows if c.get("claim_id")}
        decision_claim_ids = {d["claim_id"] for d in decisions_rows if d.get("claim_id")}
        missing_decisions = claimed_ids - decision_claim_ids
        if missing_decisions:
            conservation_errors.append(f"Claims missing explicit adjudication decisions: {len(missing_decisions)}")

    checks.append(
        _check(
            "G2-005",
            "FAIL" if conservation_errors else "PASS",
            f"strict conservation holds: {len(claims_rows)} claims all have explicit decisions" if not conservation_errors else f"conservation mismatch: {conservation_errors}",
            "tables/adjudication_decisions.parquet",
        )
    )

    # G2-006: Snapshot Manifest & Hash Parity Check
    manifest_errors: list[str] = []
    if not snapshots_dir.is_dir() or not any(snapshots_dir.iterdir()):
        manifest_errors.append("No snapshots generated in snapshots/")
    else:
        for snap_dir in sorted(snapshots_dir.iterdir()):
            if not snap_dir.is_dir():
                continue
            m_yaml = snap_dir / "snapshot_manifest.yaml"
            if not m_yaml.is_file():
                manifest_errors.append(f"Missing snapshot_manifest.yaml in {snap_dir.name}")
                continue
            try:
                m_data = read_yaml(m_yaml)
                exp_graph_hash = m_data.get("graph_semantic_hash")
                exp_manifest_hash = m_data.get("snapshot_manifest_hash")
                semantic = {
                    k: (v.isoformat() if isinstance(v, (datetime, date)) else v)
                    for k, v in m_data.items()
                    if k not in ("created_at_real", "snapshot_manifest_hash")
                }
                computed_m_hash = hashlib.sha256(json.dumps(semantic, sort_keys=True, default=str).encode("utf-8")).hexdigest()
                if exp_manifest_hash != computed_m_hash:
                    manifest_errors.append(f"Manifest hash mismatch in {snap_dir.name}")
                edges_p = snap_dir / "snapshot_edges.parquet"
                if not edges_p.is_file():
                    manifest_errors.append(f"Missing snapshot_edges.parquet in {snap_dir.name}")
                else:
                    e_table = pq.read_table(edges_p).to_pylist()
                    sorted_triples = sorted((r["subject_id"], r["relation_id"], r["object_id"]) for r in e_table)
                    hasher = hashlib.sha256()
                    for s, r, o in sorted_triples:
                        hasher.update(f"{s}\t{r}\t{o}\n".encode("utf-8"))
                    computed_graph_hash = hasher.hexdigest()
                    if exp_graph_hash != computed_graph_hash:
                        manifest_errors.append(f"Graph hash mismatch in {snap_dir.name}: {exp_graph_hash} vs {computed_graph_hash}")
            except Exception as e:
                manifest_errors.append(f"Failed verifying snapshot {snap_dir.name}: {e}")

    checks.append(
        _check(
            "G2-006",
            "FAIL" if manifest_errors else "PASS",
            "all snapshot manifests exist and match graph semantic hashes" if not manifest_errors else f"snapshot manifest parity errors: {manifest_errors[:3]}",
            "snapshots/",
        )
    )

    statuses = {check["status"] for check in checks}
    status = "FAIL" if "FAIL" in statuses else "BLOCKED" if "BLOCKED" in statuses else "NOT_RUN" if "NOT_RUN" in statuses else "PASS"

    semantic = {
        "gate": "M1_STRUCTURE",
        "scope": "code_conformance",
        "run_id": run_id,
        "status": status,
        "checks": checks,
        "structural_record_count": evaluated_count,
        "claims_count": len(claims_rows),
        "facts_count": len(facts_rows),
        "edges_count": len(edges_rows),
        "commands": [
            f"python scripts/verify_g2.py --run {run_id} --code-checks",
        ],
    }
    result = {**semantic, "evaluated_at_real": utc_now_iso(), "semantic_sha256": sha256_json(semantic)}

    stamp = result["evaluated_at_real"].replace(":", "-")
    path = run_dir / "gates" / "M1_STRUCTURE" / f"{stamp}_{uuid4().hex}.json"
    write_json_immutable(path, result)
    return result


def evaluate_scientific_gate(repo_root: Path, run_id: str | None, gate: str) -> dict[str, Any]:
    """Fail closed until the complete production certification path is available.

    Recompute available components, but do not mistake component checks or
    pytest results for the complete scientific certificate.
    """
    if gate not in {"G1", "G2"}:
        raise ValueError(f"Unsupported scientific gate: {gate}")
    checks = []
    manifest = None
    if not run_id:
        checks.append(_check("RUN_REQUIRED", "BLOCKED", "An explicit --run is required", ""))
    else:
        try:
            manifest = load_run_manifest(repo_root, run_id)
        except (OSError, ValueError, RuntimeError) as exc:
            checks.append(_check("RUN_UNVERIFIED", "BLOCKED", str(exc), "run_manifest.yaml"))
    detail = (
        "Artifact-backed temporal/replay and actual Neo4j read-back verification is not implemented"
        if gate == "G1" else
        "Independent pilot gold, locked thresholds and their artifact-backed quality evaluator are required"
    )
    evidence_report = None
    if manifest is not None and (get_run_dir(repo_root, run_id) / "inputs/acceptance_gate_inputs.json").is_file():
        from .acceptance_gates import evaluate_quality_artifacts, evaluate_temporal_artifacts
        from .contract_authority import audit_machine_contract
        from .rebuild_artifacts import RebuildViolation
        from .parity import ParityError

        try:
            require_gate_a(repo_root, run_id)
            if manifest.get("scientific_locked") is not True or audit_machine_contract(repo_root)["status"] != "PASS":
                raise ValueError("Frozen run and complete typed runtime contracts required")
            gate_inputs = read_json(get_run_dir(repo_root, run_id) / "inputs/acceptance_gate_inputs.json")
            if gate_inputs.get("run_manifest_sha256") != manifest["semantic_sha256"]:
                raise ValueError("Scientific gate input manifest differs from run")
            if gate == "G1":
                evidence_report = evaluate_temporal_artifacts(repo_root, run_id, gate_inputs["G1"])
            else:
                evidence_report = evaluate_quality_artifacts(repo_root, gate_inputs["G2"], phase="main", run_manifest=manifest)
                structure = evaluate_m1_structure(repo_root, run_id)
                if structure["status"] != "PASS":
                    checks.append(_check("STRUCTURAL_EVIDENCE_CHECKS", structure["status"],
                                         "Structural/evidence conservation checks did not pass", "tables/"))
            checks.append(_check("ARTIFACT_BACKED_EVALUATION", evidence_report["status"],
                                 "Recomputed from exact artifact inputs", "inputs/acceptance_gate_inputs.json"))
            # Component checks cannot open M2 before the complete certification
            # path has been independently validated against migrated artifacts.
            checks.append(_check("FINAL_CERTIFICATION_INCOMPLETE", "BLOCKED",
                                 "Physical rebuild certification, final QA feasibility and migrated producer lineage are not activated",
                                 "inputs/acceptance_gate_inputs.json"))
        except (RebuildViolation, ParityError) as exc:
            checks.append(_check("ARTIFACT_BACKED_EVALUATION", "FAIL", str(exc), "inputs/acceptance_gate_inputs.json"))
        except Exception as exc:  # noqa: BLE001 - real dependencies must fail closed, never fall back to fixtures.
            checks.append(_check("ARTIFACT_BACKED_EVALUATION", "BLOCKED", str(exc), "inputs/acceptance_gate_inputs.json"))
    else:
        checks.append(_check("SCIENTIFIC_EVALUATOR_UNAVAILABLE", "BLOCKED", detail, ""))
    semantic = {
        "gate": gate, "scope": "scientific", "evaluator_version": "m1_acceptance_gate_v1",
        "run_id": run_id, "status": "PASS" if checks and all(c["status"] == "PASS" for c in checks) else "FAIL" if any(c["status"] == "FAIL" for c in checks) else "BLOCKED", "checks": checks,
        "evaluated_count": evidence_report.get("evaluated_count", 0) if evidence_report else 0,
        "run_manifest_semantic_sha256": manifest.get("semantic_sha256") if manifest else None,
        "evidence_report": evidence_report,
    }
    result = {**semantic, "evaluated_at_real": utc_now_iso(), "semantic_sha256": sha256_json(semantic)}
    # A missing/unverified run must not be created by a verification command.
    if manifest is not None:
        stamp = result["evaluated_at_real"].replace(":", "-")
        write_json_immutable(get_run_dir(repo_root, run_id) / "gates" / gate / f"{stamp}_{uuid4().hex}.json", result)
    return result


def evaluate_gate_g2(repo_root: Path, run_id: str | None) -> dict[str, Any]:
    return evaluate_scientific_gate(repo_root, run_id, "G2")


def _table_semantic_sha256(table_name: str, rows: list[dict[str, Any]]) -> str:
    return sha256_json({"table_name": table_name, "contract_version": CONTRACT_VERSION, "rows": rows})


def _inventory_declares(run_dir: Path, relative: str) -> bool:
    """True when this run's inventory stage bound the JSON artifact, i.e. it is a required output."""
    stage_path = run_dir / "reports" / "inventory_manifest.yaml"
    stage = (read_yaml(stage_path) if stage_path.is_file() else None) or {}
    return any(ref.get("path") == relative for ref in stage.get("output_manifests") or [])


def _read_pinned_table(run_dir: Path, ref: dict[str, Any], errors: list[str]) -> list[dict[str, Any]] | None:
    """Read a table pinned by path + hashes in a run-local JSON manifest, recomputing both hashes."""
    relative = Path(str(ref.get("path") or ""))
    path = (run_dir / relative).resolve()
    if relative.is_absolute() or run_dir.resolve() not in path.parents or not path.is_file():
        errors.append(f"pinned table reference invalid or missing: {ref.get('path')!r}")
        return None
    rows = pq.read_table(path).to_pylist()
    if sha256_file(path) != ref.get("physical_sha256"):
        errors.append(f"{ref.get('table_name')} physical_sha256 mismatch")
    if _table_semantic_sha256(str(ref.get("table_name")), rows) != ref.get("semantic_sha256"):
        errors.append(f"{ref.get('table_name')} semantic_sha256 mismatch")
    return rows


def _validate_source_revision_edges(
    run_dir: Path,
    rsv_rows: list[dict[str, Any]],
    ledger_rows: list[dict[str, Any]],
    override_edges: list[dict[str, Any]] | None,
) -> dict[str, str]:
    """S44-003: edge endpoints, per-endpoint retrieval evidence, and completeness against re-derived transitions."""
    evidence = "tables/source_revision_edges.parquet"
    retrieval_path = run_dir / "tables" / "retrievals.parquet"
    retrieval_rows = pq.read_table(retrieval_path).to_pylist() if retrieval_path.is_file() else []
    errors: list[str] = []
    manifest: dict[str, Any] | None = None
    if override_edges is not None:
        edges = override_edges
    else:
        manifest_rel = SOURCE_REVISION_EDGES_MANIFEST_RELATIVE.as_posix()
        manifest_path = run_dir / SOURCE_REVISION_EDGES_MANIFEST_RELATIVE
        if not manifest_path.is_file():
            if _inventory_declares(run_dir, manifest_rel):
                return _check("S44-003", "FAIL", f"required {manifest_rel} is declared by the inventory stage but missing", evidence)
            return _check(
                "S44-003",
                "GAP_NO_PRODUCER",
                f"historical run: no {manifest_rel} producer output; revision edges unproven, prior artifacts left unchanged",
                evidence,
            )
        manifest = read_json(manifest_path)
        semantic = {key: value for key, value in manifest.items() if key != "semantic_sha256"}
        if manifest.get("semantic_sha256") != sha256_json(semantic):
            errors.append("edge manifest semantic hash mismatch")
        if manifest.get("manifest_version") != SOURCE_REVISION_EDGES_MANIFEST_VERSION:
            errors.append(f"unsupported manifest_version={manifest.get('manifest_version')!r}")
        if manifest.get("rule_version") != SOURCE_REVISION_EDGE_RULE_VERSION:
            errors.append(f"rule_version={manifest.get('rule_version')!r} != {SOURCE_REVISION_EDGE_RULE_VERSION}")
        if manifest.get("run_id") != run_dir.name:
            errors.append(f"manifest run_id={manifest.get('run_id')!r} != {run_dir.name!r}")
        if errors:
            return _check("S44-003", "FAIL", "; ".join(errors), evidence)
        lock_path = run_dir / "inputs" / "input_lock.json"
        locked = (read_json(lock_path).get("table_semantic_hashes") or {}) if lock_path.is_file() else {}
        for name, ref in sorted((manifest.get("input_tables") or {}).items()):
            _read_pinned_table(run_dir, ref, errors)
            if ref.get("semantic_sha256") != locked.get(name):
                errors.append(f"input {name} is not the table sealed in input_lock.json")
        if set(manifest.get("input_tables") or {}) != {"retrievals", "raw_source_versions"}:
            errors.append("edge manifest must pin retrievals and raw_source_versions")
        edges = _read_pinned_table(run_dir, manifest.get("output_table") or {}, errors) or []
        if errors:
            return _check("S44-003", "FAIL", "; ".join(errors[:4]), evidence)
        strict_count = sum(row.get("strict_source_input_eligible") is True for row in retrieval_rows)
        if manifest.get("strict_observation_count") != strict_count:
            errors.append(f"strict_observation_count {manifest.get('strict_observation_count')} != {strict_count}")

    # Endpoint existence and no self-edges.
    rsv_by_id = {str(row["raw_source_id"]): row for row in rsv_rows if row.get("raw_source_id")}
    for idx, edge in enumerate(edges):
        src_id, dst_id = edge.get("from_raw_source_id"), edge.get("to_raw_source_id")
        if not src_id or not dst_id:
            errors.append(f"edge[{idx}] missing endpoint")
            continue
        if src_id == dst_id:
            errors.append(f"edge[{idx}] self revision edge {src_id!r}")
        if src_id not in rsv_by_id or dst_id not in rsv_by_id:
            errors.append(f"edge[{idx}] dangling endpoint ({src_id!r} -> {dst_id!r})")

    # Each endpoint must be proven by a strict retrieval of exactly that state at the recorded UTC time.
    retrieval_by_id = {str(row["retrieval_id"]): row for row in retrieval_rows}
    for idx, edge in enumerate(edges):
        for side in ("from", "to"):
            retrieval = retrieval_by_id.get(str(edge.get(f"{side}_retrieval_id")))
            state = rsv_by_id.get(str(edge.get(f"{side}_raw_source_id")))
            if retrieval is None or state is None or retrieval.get("strict_source_input_eligible") is not True:
                errors.append(f"edge[{idx}] {side} endpoint lacks strict retrieval evidence")
                continue
            if (retrieval.get("source_id"), retrieval.get("raw_blob_sha256"), retrieval.get("final_url")) != (
                state["source_id"], state["content_hash_sha256"], state["url"]
            ) or _parse_aware_utc(str(retrieval.get("retrieved_at_real"))).isoformat() != edge.get(f"{side}_retrieved_at_real"):
                errors.append(f"edge[{idx}] {side} retrieval evidence does not match its raw_source_id state/time")

    # Completeness: the persisted table must equal the transitions re-derived from the sealed inputs.
    expected_edges, expected_unresolved = derive_source_revision_edges(retrieval_rows, rsv_rows)
    expected = {row["revision_edge_id"]: row for row in expected_edges}
    actual: dict[str, dict[str, Any]] = {}
    for edge in edges:
        edge_id = str(edge.get("revision_edge_id"))
        if edge_id in actual:
            errors.append(f"duplicate revision edge {edge_id}")
        actual[edge_id] = edge
    for edge_id in sorted(set(expected) - set(actual)):
        row = expected[edge_id]
        errors.append(f"missing revision edge {edge_id} ({row['from_retrieval_id']} -> {row['to_retrieval_id']})")
    errors.extend(f"unexpected revision edge {edge_id}" for edge_id in sorted(set(actual) - set(expected)))
    errors.extend(
        f"revision edge {edge_id} differs from re-derived transition"
        for edge_id in sorted(set(actual) & set(expected))
        if {k: actual[edge_id].get(k) for k in expected[edge_id]} != expected[edge_id]
    )

    unresolved_ids = [row["issue_id"] for row in expected_unresolved]
    if manifest is not None and manifest.get("unresolved_order_issue_ids") != unresolved_ids:
        errors.append("edge manifest unresolved_order_issue_ids differ from re-derived ties")
    ledger_ids = {row.get("issue_id") for row in ledger_rows}
    errors.extend(f"unresolved order {issue_id} missing from missing_coverage_ledger" for issue_id in unresolved_ids if issue_id not in ledger_ids)

    if errors:
        return _check("S44-003", "FAIL", "; ".join(errors[:4]), evidence)
    if unresolved_ids:
        return _check(
            "S44-003",
            "BLOCKED",
            f"{len(expected)} edges complete but {len(unresolved_ids)} locator instant(s) have unresolved observation order",
            evidence,
        )
    return _check("S44-003", "PASS", f"verified {len(edges)} revision edges complete against re-derived transitions", evidence)


def _validate_raw_hash_manifest(repo_root: Path, run_dir: Path, rsv_rows: list[dict[str, Any]]) -> dict[str, str]:
    """S44-006: manifest coverage vs the run's locked RAW_BLOB inventory, then byte-level re-hash of every entry."""
    evidence = RAW_HASH_MANIFEST_RELATIVE.as_posix()
    manifest_path = run_dir / RAW_HASH_MANIFEST_RELATIVE
    if not manifest_path.is_file():
        if _inventory_declares(run_dir, evidence):
            return _check("S44-006", "FAIL", f"required {evidence} is declared by the inventory stage but missing", evidence)
        return _check(
            "S44-006",
            "MISSING_EVIDENCE",
            f"historical run: inventory stage predates {evidence}; raw blob coverage is unproven, prior artifacts left unchanged",
            evidence,
        )

    errors: list[str] = []
    manifest = read_json(manifest_path)
    semantic = {key: value for key, value in manifest.items() if key != "semantic_sha256"}
    if manifest.get("semantic_sha256") != sha256_json(semantic):
        errors.append("manifest semantic hash mismatch")
    if manifest.get("manifest_version") != RAW_HASH_MANIFEST_VERSION:
        errors.append(f"unsupported manifest_version={manifest.get('manifest_version')!r}")
    if manifest.get("run_id") != run_dir.name:
        errors.append(f"manifest run_id={manifest.get('run_id')!r} != {run_dir.name!r}")
    if manifest.get("raw_blob_scope") != BLOB_SCOPE_RELATIVE.as_posix():
        errors.append(f"unexpected raw_blob_scope={manifest.get('raw_blob_scope')!r}")
    if errors:
        return _check("S44-006", "FAIL", "; ".join(errors), evidence)

    # Detail table must be exactly the one the manifest pins (recomputed, sidecar not trusted).
    detail_ref = manifest.get("detail_table") or {}
    detail_rel = Path(str(detail_ref.get("path") or ""))
    detail_path = (run_dir / detail_rel).resolve()
    if detail_rel.is_absolute() or run_dir.resolve() not in detail_path.parents or not detail_path.is_file():
        return _check("S44-006", "FAIL", f"detail table reference invalid or missing: {detail_ref.get('path')!r}", evidence)
    if sha256_file(detail_path) != detail_ref.get("physical_sha256"):
        errors.append("detail table physical_sha256 mismatch")
    detail_rows = pq.read_table(detail_path).to_pylist()
    if _table_semantic_sha256("raw_hash_audit", detail_rows) != detail_ref.get("semantic_sha256"):
        errors.append("detail table semantic_sha256 mismatch")
    if len(detail_rows) != detail_ref.get("row_count"):
        errors.append(f"detail table row_count {len(detail_rows)} != {detail_ref.get('row_count')}")

    # Scope = RAW_BLOB rows of this run's inventory, as sealed in input_lock.json.
    inventory_path = run_dir / "tables" / "raw_inventory.parquet"
    lock_path = run_dir / "inputs" / "input_lock.json"
    if not inventory_path.is_file() or not lock_path.is_file():
        errors.append("raw_inventory.parquet or input_lock.json missing; RAW_BLOB scope unknown")
        return _check("S44-006", "FAIL", "; ".join(errors), evidence)
    inventory_rows = pq.read_table(inventory_path).to_pylist()
    locked = (read_json(lock_path).get("table_semantic_hashes") or {}).get("raw_inventory")
    if _table_semantic_sha256("raw_inventory", inventory_rows) != locked:
        errors.append("raw_inventory.parquet does not match input_lock.json")
    inventory_blobs = {row["relative_path"]: row for row in inventory_rows if row["raw_kind"] == "RAW_BLOB"}

    scope_prefix = BLOB_SCOPE_RELATIVE.as_posix() + "/"
    entries = [row for row in detail_rows if str(row["relative_path"]).startswith(scope_prefix)]
    seen: set[str] = set()
    for row in entries:
        if row["relative_path"] in seen:
            errors.append(f"duplicate manifest entry: {row['relative_path']}")
        seen.add(row["relative_path"])
    errors.extend(f"missing from manifest: {path}" for path in sorted(set(inventory_blobs) - seen))
    errors.extend(f"not in locked RAW_BLOB inventory: {path}" for path in sorted(seen - set(inventory_blobs)))
    if len(entries) != manifest.get("raw_blob_entry_count"):
        errors.append(f"raw_blob_entry_count {manifest.get('raw_blob_entry_count')} != {len(entries)} entries")

    # Re-open every readable entry; unreadable entries must keep their error trace.
    blob_root = (repo_root / BLOB_SCOPE_RELATIVE).resolve()
    verified: set[str] = set()
    for row in entries:
        rel = row["relative_path"]
        inv = inventory_blobs.get(rel)
        if inv and (inv["read_status"], inv["raw_blob_sha256"]) != (row["read_status"], row["computed_sha256"]):
            errors.append(f"{rel}: manifest entry disagrees with inventory")
        if row["read_status"] != "OK":
            if not row.get("read_error") or row.get("computed_sha256") is not None:
                errors.append(f"{rel}: unreadable entry lacks read_error trace")
            continue
        blob_path = (repo_root / rel).resolve()
        if blob_root not in blob_path.parents:
            errors.append(f"{rel}: path escapes raw blob scope")
        elif not blob_path.is_file():
            errors.append(f"{rel}: missing blob file")
        elif blob_path.stat().st_size != row["bytes"]:
            errors.append(f"{rel}: size {blob_path.stat().st_size} != {row['bytes']}")
        elif (actual := sha256_file(blob_path)) != row["computed_sha256"]:
            errors.append(f"{rel}: recomputed sha256 {actual} != manifest {row['computed_sha256']}")
        else:
            verified.add(rel)
    for row in rsv_rows:
        if row.get("raw_blob_path") not in verified:
            errors.append(f"{row.get('raw_source_id')}: raw_blob_path {row.get('raw_blob_path')!r} not hash-verified by manifest")

    unreadable = sum(row["read_status"] != "OK" for row in entries)
    return _check(
        "S44-006",
        "FAIL" if errors else "PASS",
        "; ".join(errors[:4])
        if errors
        else f"manifest covers {len(entries)} raw blob path(s); {len(verified)} re-hashed, {unreadable} unreadable with error trace",
        evidence,
    )


def validate_stage_4_4_gate(
    repo_root: Path,
    run_id: str,
    *,
    revision_edges: list[dict[str, Any]] | None = None,
    attempted_targets: list[dict[str, Any]] | None = None,
    historical_archive: Path | None = None,
) -> dict[str, Any]:
    """Validate Stage 4.4 §8.12 criteria independently from stored raw bytes and Parquet tables."""
    run_dir = get_run_dir(repo_root, run_id)
    rsv_path = run_dir / "tables" / "raw_source_versions.parquet"
    ledger_path = run_dir / "tables" / "missing_coverage_ledger.parquet"
    rsv_rows = pq.read_table(rsv_path).to_pylist() if rsv_path.is_file() else []
    ledger_rows = pq.read_table(ledger_path).to_pylist() if ledger_path.is_file() else []

    checks: list[dict[str, str]] = []

    # S44-001: raw_source_id uniqueness & deterministic (source_id, sha256, url) mapping
    identity_errors: list[str] = []
    seen_ids: set[str] = set()
    for idx, row in enumerate(rsv_rows):
        raw_source_id = row.get("raw_source_id")
        if not isinstance(raw_source_id, str) or not raw_source_id:
            identity_errors.append(f"row[{idx}] missing raw_source_id")
            continue
        if raw_source_id in seen_ids:
            identity_errors.append(f"duplicate raw_source_id={raw_source_id}")
        seen_ids.add(raw_source_id)
        expected_id = stable_id(
            "rawsource",
            {
                "rule_version": RAW_SOURCE_ID_RULE_VERSION,
                "source_id": row.get("source_id"),
                "raw_blob_sha256": row.get("content_hash_sha256"),
                "url": row.get("url"),
            },
        )
        if raw_source_id != expected_id:
            identity_errors.append(f"non-deterministic raw_source_id={raw_source_id}, expected={expected_id}")
    checks.append(
        _check(
            "S44-001",
            "FAIL" if identity_errors else "PASS",
            f"verified {len(rsv_rows)} raw_source_id states" if not identity_errors else "; ".join(identity_errors[:3]),
            "tables/raw_source_versions.parquet",
        )
    )

    # S44-002: independent byte-level blob existence & recomputed SHA-256 verification
    blob_errors: list[str] = []
    for row in rsv_rows:
        raw_source_id = row.get("raw_source_id")
        rel_path = row.get("raw_blob_path")
        expected_hash = row.get("content_hash_sha256")
        if not isinstance(rel_path, str) or not rel_path.strip():
            blob_errors.append(f"{raw_source_id}: missing raw_blob_path")
            continue
        blob_path = repo_root / rel_path
        if not blob_path.is_file():
            blob_errors.append(f"{raw_source_id}: missing blob file {rel_path}")
            continue
        actual_hash = sha256_file(blob_path)
        if actual_hash != expected_hash:
            blob_errors.append(
                f"{raw_source_id}: recomputed sha256 {actual_hash} != stored {expected_hash}"
            )
    checks.append(
        _check(
            "S44-002",
            "FAIL" if blob_errors else "PASS",
            f"recomputed sha256 matched {len(rsv_rows)} blobs" if not blob_errors else "; ".join(blob_errors[:3]),
            "tables/raw_source_versions.parquet",
        )
    )

    # S44-003: revision edges re-derived from locked retrievals/states; endpoints, evidence, completeness
    checks.append(_validate_source_revision_edges(run_dir, rsv_rows, ledger_rows, revision_edges))

    # S44-004: every attempted target has success OR explicit failure, reconciled by attempt_id
    wal_path = run_dir / "logs" / "acquisition_attempts_wal.jsonl"
    legacy_attempts_path = run_dir / "reports" / "acquisition_attempts.jsonl"
    retrievals_path = run_dir / "tables" / "retrievals.parquet"
    retrieval_rows = pq.read_table(retrievals_path).to_pylist() if retrievals_path.is_file() else []

    raw_events: list[dict[str, Any]] | None = attempted_targets
    attempt_evidence_path = "reports/acquisition_attempts.jsonl"
    if raw_events is None:
        if wal_path.is_file():
            attempt_evidence_path = "logs/acquisition_attempts_wal.jsonl"
            raw_events = [
                json.loads(line)
                for line in wal_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        elif legacy_attempts_path.is_file():
            attempt_evidence_path = "reports/acquisition_attempts.jsonl"
            raw_events = [
                json.loads(line)
                for line in legacy_attempts_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]

    reconciliation_summary: dict[str, Any] = {
        "started_count": 0,
        "succeeded_count": 0,
        "failed_count": 0,
        "started_without_outcome": [],
        "outcome_without_start": [],
        "conflicting_outcomes": [],
        "outcome_errors": [],
        "explicit_zero_scope": False,
    }
    historical_reconciliation: dict[str, Any] | None = None
    if raw_events is None and historical_archive is not None:
        from .historical_acquisition import EVIDENCE_LIMITATIONS, REFERENCE_RELATIVE, reconcile_historical_acquisition

        try:
            historical_reconciliation = reconcile_historical_acquisition(
                historical_archive, retrievals_path, repo_root / REFERENCE_RELATIVE,
            )
            errors = historical_reconciliation["structural_errors"]
            check = _check(
                "S44-004", "FAIL" if errors else "HISTORICAL_TARGET_LEVEL",
                "; ".join(errors[:3]) if errors else (
                    f"historical targets={historical_reconciliation['targets_with_outcome']}; "
                    f"outcome lines={historical_reconciliation['outcome_lines']}; not attempt-level WAL PASS. "
                    + " ".join(EVIDENCE_LIMITATIONS)
                ),
                str(historical_archive),
            )
        except (OSError, ValueError, KeyError, TypeError) as exc:
            check = _check("S44-004", "FAIL", f"historical evidence rejected: {exc}", str(historical_archive))
        checks.append(check)
    elif raw_events is None:
        checks.append(
            _check(
                "S44-004",
                "GAP_NO_PRODUCER",
                "No persisted acquisition attempt WAL exists yet; historical attempts are not reconstructed from blobs.",
                attempt_evidence_path,
            )
        )
    elif any("event_type" in item for item in raw_events) or (
        raw_events == [] and (wal_path.is_file() or legacy_attempts_path.is_file() or attempted_targets == [])
    ):
        started_by_id: dict[str, dict[str, Any]] = {}
        outcomes_by_id: dict[str, list[dict[str, Any]]] = {}
        duplicate_starts: list[str] = []
        explicit_zero_scope = False

        for idx, item in enumerate(raw_events):
            etype = item.get("event_type")
            aid = item.get("attempt_id")
            if etype == "RUN_ATTEMPT_SCOPE":
                if item.get("explicit_empty_scope") is True and item.get("planned_attempt_count") == 0:
                    explicit_zero_scope = True
                continue
            if etype == "ATTEMPT_STARTED":
                if not isinstance(aid, str) or not aid.strip():
                    reconciliation_summary["outcome_errors"].append(f"event[{idx}] ATTEMPT_STARTED missing attempt_id")
                elif aid in started_by_id:
                    duplicate_starts.append(aid)
                else:
                    started_by_id[aid] = item
            elif etype == "ATTEMPT_OUTCOME":
                if not isinstance(aid, str) or not aid.strip():
                    reconciliation_summary["outcome_errors"].append(f"event[{idx}] ATTEMPT_OUTCOME missing attempt_id")
                else:
                    outcomes_by_id.setdefault(aid, []).append(item)
            else:
                reconciliation_summary["outcome_errors"].append(f"event[{idx}] unknown event_type={etype!r}")

        started_without_outcome = sorted(aid for aid in started_by_id if aid not in outcomes_by_id)
        outcome_without_start = sorted(aid for aid in outcomes_by_id if aid not in started_by_id)
        conflicting_outcomes = sorted(aid for aid, outs in outcomes_by_id.items() if len(outs) > 1)

        strict_retrievals_by_key: dict[tuple[str, str, str], list[datetime]] = {}
        for r in retrieval_rows:
            if r.get("strict_source_input_eligible") is True:
                key = (str(r.get("source_id", "")), str(r.get("raw_blob_sha256", "")), str(r.get("final_url", "")))
                try:
                    ts = _parse_aware_utc(str(r.get("retrieved_at_real") or ""))
                    strict_retrievals_by_key.setdefault(key, []).append(ts)
                except Exception:  # noqa: BLE001
                    pass

        succeeded_count = 0
        failed_count = 0
        outcome_errors = list(reconciliation_summary["outcome_errors"])
        for aid in duplicate_starts:
            outcome_errors.append(f"duplicate ATTEMPT_STARTED for attempt_id={aid}")

        for aid, outs in sorted(outcomes_by_id.items()):
            if len(outs) != 1:
                continue
            out = outs[0]
            status_val = out.get("status")
            if status_val == "SUCCESS":
                succeeded_count += 1
                expected_hash = out.get("content_hash_sha256")
                rel_blob = out.get("raw_blob_path")
                src_id = out.get("source_id")
                final_url = out.get("final_url")
                if not isinstance(expected_hash, str) or len(expected_hash) != 64 or any(
                    ch not in "0123456789abcdef" for ch in expected_hash
                ):
                    outcome_errors.append(f"{aid}: SUCCESS invalid content_hash_sha256={expected_hash!r}")
                    continue
                if not isinstance(rel_blob, str) or not (repo_root / rel_blob).is_file():
                    outcome_errors.append(f"{aid}: SUCCESS missing raw_blob_path={rel_blob!r}")
                    continue
                if sha256_file(repo_root / rel_blob) != expected_hash:
                    outcome_errors.append(f"{aid}: SUCCESS blob sha256 mismatch at {rel_blob!r}")
                    continue
                try:
                    ret_utc = _parse_aware_utc(str(out.get("retrieved_at_real") or ""))
                except Exception as exc:  # noqa: BLE001
                    outcome_errors.append(f"{aid}: SUCCESS invalid retrieved_at_real ({exc})")
                    continue
                r_key = (str(src_id or ""), expected_hash, str(final_url or ""))
                matched_times = strict_retrievals_by_key.get(r_key, [])
                if not any(abs((candidate - ret_utc).total_seconds()) < 1e-6 for candidate in matched_times):
                    outcome_errors.append(
                        f"{aid}: SUCCESS has no matching strict retrieval in retrievals.parquet for {r_key}"
                    )
            elif status_val == "FAILURE":
                failed_count += 1
                reason = out.get("failure_reason")
                if not isinstance(reason, str) or not reason.strip():
                    outcome_errors.append(f"{aid}: FAILURE missing explicit failure_reason")
            else:
                outcome_errors.append(f"{aid}: invalid outcome status={status_val!r}")

        if len(started_by_id) == 0 and len(outcomes_by_id) == 0:
            if not (explicit_zero_scope and len(rsv_rows) == 0 and len(retrieval_rows) == 0):
                outcome_errors.append(
                    "empty acquisition attempt log without explicit zero-attempt scope (planned_attempt_count=0)"
                )

        reconciliation_summary.update(
            {
                "started_count": len(started_by_id),
                "succeeded_count": succeeded_count,
                "failed_count": failed_count,
                "started_without_outcome": started_without_outcome,
                "outcome_without_start": outcome_without_start,
                "conflicting_outcomes": conflicting_outcomes,
                "outcome_errors": outcome_errors,
                "explicit_zero_scope": explicit_zero_scope,
            }
        )
        all_errors: list[str] = []
        if started_without_outcome:
            all_errors.append(f"started_without_outcome={started_without_outcome}")
        if outcome_without_start:
            all_errors.append(f"outcome_without_start={outcome_without_start}")
        if conflicting_outcomes:
            all_errors.append(f"conflicting_outcomes={conflicting_outcomes}")
        all_errors.extend(outcome_errors)
        checks.append(
            _check(
                "S44-004",
                "FAIL" if all_errors else "PASS",
                (
                    f"reconciled started={len(started_by_id)} (success={succeeded_count}, failure={failed_count})"
                    if not all_errors
                    else "; ".join(all_errors[:4])
                ),
                attempt_evidence_path,
            )
        )
    else:
        attempt_errors: list[str] = ["attempt_id WAL required for new runs; target-only outcomes are insufficient"]
        for idx, attempt in enumerate(raw_events):
            target = attempt.get("target_url") or f"attempt[{idx}]"
            status_val = attempt.get("status")
            if status_val == "SUCCESS":
                if not attempt.get("retrieved_at_real") or not attempt.get("content_hash_sha256"):
                    attempt_errors.append(f"{target}: SUCCESS missing retrieved_at_real or content_hash_sha256")
            elif status_val == "FAILURE":
                reason = attempt.get("failure_reason")
                if not isinstance(reason, str) or not reason.strip():
                    attempt_errors.append(f"{target}: FAILURE missing explicit failure_reason")
            else:
                attempt_errors.append(f"{target}: missing neither SUCCESS nor explicit FAILURE status ({status_val!r})")
        checks.append(
            _check(
                "S44-004",
                "FAIL" if attempt_errors else "PASS",
                f"verified {len(raw_events)} attempted targets" if not attempt_errors else "; ".join(attempt_errors[:3]),
                attempt_evidence_path,
            )
        )

    # S44-005: retrieved_at_real present/tz-aware, evidence_observed_at absent, no archive conflicts
    temporal_errors: list[str] = []
    for row in rsv_rows:
        raw_source_id = row.get("raw_source_id")
        if row.get("evidence_observed_at") is not None:
            temporal_errors.append(f"{raw_source_id}: evidence_observed_at must be absent/null in Stage 4.4")
        try:
            _parse_aware_utc(str(row.get("retrieved_at_real") or ""))
        except Exception as exc:  # noqa: BLE001
            temporal_errors.append(f"{raw_source_id}: invalid retrieved_at_real ({exc})")
    archive_conflicts = [
        row for row in ledger_rows if row.get("issue_type") == "CONFLICTING_ARCHIVE_DATETIME"
    ]
    if archive_conflicts:
        temporal_errors.append(
            f"{len(archive_conflicts)} conflicting archive_datetime blocker(s): {archive_conflicts[0].get('reason')}"
        )
    checks.append(
        _check(
            "S44-005",
            "FAIL" if temporal_errors else "PASS",
            "retrieved_at_real valid, evidence_observed_at absent, and no conflicting archive_datetime blockers"
            if not temporal_errors
            else "; ".join(temporal_errors[:3]),
            "tables/raw_source_versions.parquet",
        )
    )

    checks.append(_validate_raw_hash_manifest(repo_root, run_dir, rsv_rows))

    statuses = {c["status"] for c in checks}
    overall = (
        "FAIL"
        if "FAIL" in statuses
        else "BLOCKED"
        if statuses & {"BLOCKED", "GAP_NO_PRODUCER", "MISSING_EVIDENCE", "HISTORICAL_TARGET_LEVEL"}
        else "PASS"
    )
    return {
        "gate": "STAGE_4_4",
        "run_id": run_id,
        "status": overall,
        "checks": checks,
        "attempt_reconciliation": reconciliation_summary,
        "historical_reconciliation": historical_reconciliation,
    }
