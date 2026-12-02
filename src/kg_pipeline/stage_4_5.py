"""Stage 4.4 acceptance handoff and Stage 4.5 duplicate clustering / lineage producer."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from .baseline import inspect_source_lock
from .contract_authority import audit_machine_contract
from .contracts import (
    CONTRACT_VERSION,
    make_row,
    validate_document_cluster_rows,
    validate_lineage_edge_rows,
    validate_near_duplicate_candidate_rows,
)
from .gates import evaluate_gate_a, evaluate_stage_4_5_readiness, require_gate_a
from .hashing import canonical_json, sha256_file, sha256_json, stable_id, utc_now_iso
from .rebuild_artifacts import RebuildBlocked, artifact_path, verified_path
from .run import (
    create_stage_manifest,
    get_run_dir,
    load_run_manifest,
    loaded_package_fingerprint,
    resolve_run_table_path,
)
from .storage import ArtifactConflict, read_json, verify_parquet_artifact, write_json_immutable, write_parquet_immutable

STAGE_4_4_CONTRACT_TABLES: tuple[str, ...] = (
    "source_registry",
    "raw_source_versions",
    "retrievals",
    "source_versions",
    "source_revision_edges",
    "body_variants",
    "document_memberships",
)

STAGE_4_5_OUTPUT_TABLES: tuple[str, ...] = (
    "document_clusters",
    "near_duplicate_candidates",
    "lineage_edges",
)

STAGE_4_5_REQUIRED_SCHEMA_TABLES: tuple[str, ...] = (
    *STAGE_4_4_CONTRACT_TABLES,
    *STAGE_4_5_OUTPUT_TABLES,
)

STAGE_4_4_HANDOFF_TABLES: tuple[str, ...] = (
    "raw_inventory",
    "retrievals",
    "raw_source_versions",
    "source_versions",
    "source_revision_edges",
    "body_variants",
    "document_memberships",
)

STAGE_4_5_EXECUTION_CONTRACT_VERSION = "stage_4_5_execution_v1"

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def _contract_root(repo_root: Path) -> Path:
    return repo_root if (repo_root / "config" / "schema.yaml").is_file() else Path(__file__).resolve().parents[2]


def build_stage_4_4_acceptance_report(
    repo_root: Path,
    run_id: str,
    *,
    phase: str = "main",
) -> dict[str, str]:
    """Build and verify an artifact-backed Stage 4.4 acceptance report for Stage 4.5 handoff."""
    if phase not in {"pilot", "main"}:
        raise RebuildBlocked(f"Invalid phase for Stage 4.4 acceptance report: {phase}")

    manifest = load_run_manifest(repo_root, run_id, check_workspace=False)
    if manifest.get("scientific_locked") is not True:
        raise RebuildBlocked("Stage 4.4 acceptance requires a scientifically locked run")
    if manifest.get("mode") != "inventory" or manifest.get("config_approval", {}).get("status") != "FROZEN":
        raise RebuildBlocked("Stage 4.4 acceptance requires a FROZEN inventory baseline run")
    if inspect_source_lock(repo_root).get("status") != "PASS":
        raise RebuildBlocked("Authoritative source lock is not PASS")

    schema_audit = audit_machine_contract(_contract_root(repo_root), list(STAGE_4_4_CONTRACT_TABLES))
    if schema_audit.get("status") != "PASS":
        raise RebuildBlocked("Stage 4.4 typed/physical schema audit is not PASS")

    run_dir = get_run_dir(repo_root, run_id)
    s43_path = run_dir / "reports" / "stage_4_3_reconciliation.json"
    if not s43_path.is_file():
        raise RebuildBlocked("Stage 4.4 acceptance requires verified Stage 4.3 reconciliation report")
    s43 = read_json(s43_path)
    if s43.get("status") != "PASS":
        raise RebuildBlocked("Gate A / Stage 4.3 reconciliation is not PASS")

    input_lock_path = run_dir / "inputs" / "input_lock.json"
    if not input_lock_path.is_file():
        raise RebuildBlocked("Stage 4.4 acceptance requires inputs/input_lock.json")
    input_lock = read_json(input_lock_path)
    if input_lock.get("status") != "READY":
        raise RebuildBlocked(f"Input lock is not READY: {input_lock.get('status')}")

    if (repo_root / "src" / "kg_pipeline").is_dir() and loaded_package_fingerprint() != manifest.get("code_fingerprint_sha256"):
        # For historical Stage 4.4 run inspection, read latest persisted verified Gate A if code progressed.
        from .gates import latest_gate_a_report
        gate_a = latest_gate_a_report(run_dir)
        if gate_a is None:
            raise RebuildBlocked("Stage 4.4 Gate A report is missing")
    else:
        gate_a = evaluate_gate_a(repo_root, run_id)
    if gate_a.get("status") != "PASS" or any(c.get("status") != "PASS" for c in gate_a.get("checks", [])):
        raise RebuildBlocked("Stage 4.4 acceptance requires Gate A status=PASS with all checks PASS")

    output_refs: list[dict[str, str]] = []
    counts: dict[str, int] = {}
    for table_name in STAGE_4_4_HANDOFF_TABLES:
        tpath = run_dir / "tables" / f"{table_name}.parquet"
        manifest_path = tpath.with_suffix(".parquet.manifest.json")
        if not tpath.is_file() or not manifest_path.is_file():
            raise RebuildBlocked(f"Missing verified Stage 4.4 output table: {table_name}")
        verify_parquet_artifact(tpath, table_name)
        rows = pq.read_table(tpath).to_pylist()
        counts[table_name] = len(rows)
        if table_name == "document_memberships":
            counts["strict_memberships"] = sum(1 for row in rows if row.get("strict_input_eligible") is True)
        output_refs.append({"path": tpath.relative_to(repo_root).as_posix(), "sha256": sha256_file(tpath)})

    if counts.get("raw_inventory", 0) <= 0 or counts.get("strict_memberships", 0) <= 0 or counts.get("body_variants", 0) <= 0:
        raise RebuildBlocked("Stage 4.4 outputs cannot be empty for acceptance handoff")

    semantic = {
        "stage": "4.4",
        "phase": phase,
        "run_id": run_id,
        "run_manifest_sha256": manifest["semantic_sha256"],
        "scope": "artifact_backed_stage",
        "status": "PASS",
        "gate_a_semantic_sha256": gate_a["semantic_sha256"],
        "input_lock_semantic_sha256": input_lock["semantic_sha256"],
        "stage_4_3_semantic_sha256": s43["semantic_sha256"],
        "counts": counts,
        "output_refs": output_refs,
    }
    report_path = run_dir / "reports" / "stage_4_4_acceptance.json"
    if report_path.is_file():
        existing = read_json(report_path)
        if existing.get("semantic_sha256") == sha256_json(semantic):
            return {"path": report_path.relative_to(repo_root).as_posix(), "sha256": sha256_file(report_path)}
    payload = {**semantic, "evaluated_at_real": utc_now_iso(), "semantic_sha256": sha256_json(semantic)}
    write_json_immutable(report_path, payload)
    return {"path": report_path.relative_to(repo_root).as_posix(), "sha256": sha256_file(report_path)}


def _shingle_tokens_v1(text: str, *, k: int = 5) -> set[tuple[str, ...]]:
    tokens = _TOKEN_RE.findall(unicodedata.normalize("NFC", text).lower())
    if len(tokens) < k:
        return set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def _read_and_verify_body_texts(producer_run_dir: Path, body_variants: list[dict[str, Any]]) -> dict[str, str]:
    texts: dict[str, str] = {}
    for row in body_variants:
        bvid = row.get("body_variant_id")
        rel = row.get("body_blob_relative_path")
        expected_sha = row.get("body_text_sha256")
        expected_len = row.get("text_char_count")
        if not isinstance(bvid, str) or not isinstance(rel, str):
            raise RebuildBlocked("Invalid body_variants row missing ID or blob path")
        blob_path = artifact_path(producer_run_dir, rel)
        if not blob_path.is_file():
            raise RebuildBlocked(f"Missing body blob for {bvid}: {rel}")
        raw_bytes = blob_path.read_bytes()
        if sha256_file(blob_path) != expected_sha:
            raise RebuildBlocked(f"Body blob SHA-256 mismatch for {bvid}")
        text = raw_bytes.decode("utf-8")
        if len(text) != expected_len:
            raise RebuildBlocked(f"Body blob char count mismatch for {bvid}")
        texts[bvid] = text
    return texts


def _build_exact_clusters(
    strict_memberships: list[dict[str, Any]],
    bv_by_id: dict[str, dict[str, Any]],
    dedup_policy: dict[str, Any],
) -> list[dict[str, Any]]:
    exact_cfg = dedup_policy.get("exact_body_policy")
    if not isinstance(exact_cfg, dict):
        raise RebuildBlocked("Locked dedup_policy requires exact_body_policy")
    if exact_cfg.get("preserves_all_memberships_and_retrievals") is False:
        raise RebuildBlocked("Exact dedup policy must preserve all memberships and retrievals")

    cluster_type = str(exact_cfg.get("cluster_type") or "EXACT_BODY")
    dedup_method = str(exact_cfg.get("dedup_method") or "NORMALIZED_BODY_SHA256_V1")
    alg_ver = str(exact_cfg.get("algorithm_version") or "exact_body_sha256_v1")
    canon_rule = str(exact_cfg.get("canonical_selection_rule") or "MIN_LEX_MEMBERSHIP_ID_V1")
    policy_status = str(dedup_policy.get("policy_status") or "")

    retention = dedup_policy.get("edge_region_retention_rules")
    if isinstance(retention, dict):
        strict_id_set = {m["membership_id"] for m in strict_memberships}
        for key in ("retain_hold_variants", "retain_title_sapo_only_variants"):
            for required_mid in retention.get(key, []):
                if required_mid not in strict_id_set:
                    raise RebuildBlocked(f"Required edge-region membership missing from strict memberships: {required_mid}")

    groups: dict[str, list[dict[str, Any]]] = {}
    for m in strict_memberships:
        bvid = m.get("body_variant_id")
        if not isinstance(bvid, str) or bvid not in bv_by_id:
            raise RebuildBlocked(f"Strict membership references missing body_variant_id: {bvid}")
        groups.setdefault(bvid, []).append(m)

    cluster_rows: list[dict[str, Any]] = []
    for bvid in sorted(groups):
        members = sorted(groups[bvid], key=lambda row: row["membership_id"])
        member_ids = [row["membership_id"] for row in members]
        canonical_id = min(member_ids) if canon_rule == "MIN_LEX_MEMBERSHIP_ID_V1" else member_ids[0]
        cluster_rows.append(
            make_row(
                "document_clusters",
                cluster_id=members[0]["exact_cluster_id"],
                cluster_type=cluster_type,
                body_variant_id=bvid,
                canonical_document_id=canonical_id,
                canonical_selection_rule=canon_rule,
                member_count=len(member_ids),
                member_ids_json=canonical_json(member_ids),
                dedup_method=dedup_method,
                dedup_score=None,
                algorithm_version=alg_ver,
                policy_status=policy_status,
            )
        )
    validate_document_cluster_rows(cluster_rows)
    return cluster_rows


def _build_near_duplicate_candidates(
    body_variants: list[dict[str, Any]],
    body_texts: dict[str, str],
    pubs_by_bv: dict[str, tuple[str, ...]],
    dedup_policy: dict[str, Any],
) -> list[dict[str, Any]]:
    near_cfg = dedup_policy.get("near_duplicate_policy")
    if not isinstance(near_cfg, dict):
        raise RebuildBlocked("Locked dedup_policy requires near_duplicate_policy")
    if near_cfg.get("auto_merge_allowed") is not False:
        raise RebuildBlocked("Stage 4.5 policy forbids auto_merge_allowed=True")
    if near_cfg.get("default_merge_decision") != "NO_AUTO_MERGE":
        raise RebuildBlocked("Stage 4.5 near_duplicate_policy requires default_merge_decision='NO_AUTO_MERGE'")

    alg_ver = str(dedup_policy["algorithm_version"])
    sim_method = str(near_cfg.get("similarity_method") or "SHINGLE_5_JACCARD_V1")
    policy_status = str(dedup_policy["policy_status"])
    shingle_k = int(near_cfg.get("shingle_k") or 5)
    cross_thresh = float(near_cfg.get("cross_publisher_candidate_threshold", 0.25))
    same_thresh = float(near_cfg.get("same_publisher_candidate_threshold", 0.80))

    sorted_ids = sorted(row["body_variant_id"] for row in body_variants)
    shingles: list[set[tuple[str, ...]]] = []
    inverted: dict[tuple[str, ...], list[int]] = {}
    for idx, bvid in enumerate(sorted_ids):
        sset = _shingle_tokens_v1(body_texts[bvid], k=shingle_k)
        shingles.append(sset)
        for sh in sset:
            inverted.setdefault(sh, []).append(idx)

    candidates: list[dict[str, Any]] = []
    for i, sset in enumerate(shingles):
        if not sset:
            continue
        overlaps: dict[int, int] = {}
        for sh in sset:
            for j in inverted[sh]:
                if j > i:
                    overlaps[j] = overlaps.get(j, 0) + 1
        li = len(sset)
        left_id = sorted_ids[i]
        left_pubs = pubs_by_bv.get(left_id, ())
        for j in sorted(overlaps):
            c = overlaps[j]
            lj = len(shingles[j])
            score = round(c / (li + lj - c), 4)
            right_id = sorted_ids[j]
            right_pubs = pubs_by_bv.get(right_id, ())
            is_cross = left_pubs != right_pubs
            threshold = cross_thresh if is_cross else same_thresh
            if score < threshold:
                continue
            reason = (
                "Cross-publisher similarity candidate reviewed under NO_AUTO_MERGE policy; copy/independence unattested."
                if is_cross
                else "Same-publisher high-similarity candidate under NO_AUTO_MERGE policy."
            )
            candidates.append(
                make_row(
                    "near_duplicate_candidates",
                    candidate_id=stable_id("ndup", {"left": left_id, "right": right_id, "algorithm_version": alg_ver}),
                    left_body_variant_id=left_id,
                    right_body_variant_id=right_id,
                    similarity_method=sim_method,
                    similarity_score=score,
                    algorithm_version=alg_ver,
                    candidate_generation_status="CANDIDATES_GENERATED_NO_AUTO_MERGE",
                    merge_decision="NO_AUTO_MERGE",
                    basis_ref=None,
                    reason=reason,
                    policy_status=policy_status,
                )
            )
    validate_near_duplicate_candidate_rows(candidates)
    return candidates


def _verify_evidence_item(
    repo_root: Path,
    run_id: str,
    bref: str,
    item: dict[str, Any],
    bv_by_id: dict[str, dict[str, Any]],
    body_texts: dict[str, str],
) -> tuple[str, str, list[str], list[str], set[str]]:
    if item.get("run_id") not in (None, run_id):
        raise RebuildBlocked(f"Copy-origin evidence item run mismatch: {bref}")
    art_ref = item.get("artifact_ref") or ({"path": item["path"], "sha256": item["sha256"]} if "path" in item and "sha256" in item else None)
    if not isinstance(art_ref, dict):
        raise RebuildBlocked(f"Copy-origin evidence missing artifact_ref: {bref}")
    raw_file = verified_path(repo_root, art_ref)
    art_sha = str(art_ref["sha256"])

    bvid = item.get("body_variant_id")
    if not isinstance(bvid, str) or bvid not in bv_by_id:
        raise RebuildBlocked(f"Copy-origin evidence references unknown body_variant_id: {bvid}")

    expected_sha = bv_by_id[bvid]["body_text_sha256"]
    hits = [h for h in item.get("hits", []) if isinstance(h, dict)]
    if not hits:
        raise RebuildBlocked(f"Copy-origin evidence item requires verified excerpt hits: {bref}")

    verified_hit_blobs: set[str] = set()
    raw_html_cache: dict[str, str] = {}
    for hit in hits:
        if hit.get("body_text_sha256") not in (None, expected_sha):
            raise RebuildBlocked(f"Copy-origin evidence body_text_sha256 mismatch for {bvid}")
        span = hit.get("body_char_span")
        if not isinstance(span, list) or len(span) != 2:
            raise RebuildBlocked(f"Copy-origin evidence missing body_char_span for {bvid}")
        s, e = int(span[0]), int(span[1])
        if body_texts[bvid][s:e] != hit.get("matched_text"):
            raise RebuildBlocked(f"Copy-origin evidence body_char_span mismatch for {bvid}")

        hit_blob_sha = hit.get("raw_blob_sha256")
        hit_rel = hit.get("raw_html_rel_path")
        if not isinstance(hit_blob_sha, str) or not isinstance(hit_rel, str):
            raise RebuildBlocked(f"Copy-origin evidence hit missing raw blob reference: {bref}")
        hit_file = verified_path(repo_root, {"path": hit_rel, "sha256": hit_blob_sha})
        verified_hit_blobs.add(hit_blob_sha)
        hspan = hit.get("raw_html_char_span")
        if not isinstance(hspan, list) or len(hspan) != 2 or "raw_html_snippet" not in hit:
            raise RebuildBlocked(f"Copy-origin evidence hit missing raw_html_char_span: {bref}")
        if hit_rel not in raw_html_cache:
            raw_html_cache[hit_rel] = hit_file.read_bytes().decode("utf-8", errors="ignore")
        hs, he = int(hspan[0]), int(hspan[1])
        if raw_html_cache[hit_rel][hs:he] != hit.get("raw_html_snippet"):
            raise RebuildBlocked(f"Copy-origin evidence raw_html_char_span mismatch for {bvid}")

    if art_sha not in verified_hit_blobs:
        raise RebuildBlocked(f"Evidence artifact_ref does not match verified hit raw blobs: {bref}")

    sv_ids = [str(s) for s in item.get("source_version_ids", []) if isinstance(s, str) and s]
    scope = str(item.get("attribution_scope") or "INLINE_FACT_OR_QUOTE_CITATION")
    if scope == "END_OF_ARTICLE_ATTRIBUTION":
        scoped_origins = sorted(
            {
                str(h["upstream_origin_id"])
                for h in hits
                if h.get("attribution_scope") == "END_OF_ARTICLE_ATTRIBUTION" and h.get("upstream_origin_id")
            }
        )
    else:
        scoped_origins = [str(o) for o in item.get("upstream_origins", []) if isinstance(o, str) and o]
    _ = raw_file  # verified above
    return str(art_ref["path"]), bvid, sv_ids, scoped_origins, verified_hit_blobs


def _build_lineage_edges(
    repo_root: Path,
    run_id: str,
    copy_origin: dict[str, Any],
    bv_by_id: dict[str, dict[str, Any]],
    body_texts: dict[str, str],
    sv_by_id: dict[str, dict[str, Any]],
    retrievals: dict[str, dict[str, Any]],
    mem_ownership: set[tuple[str, str, str]],
) -> list[dict[str, Any]]:
    """Build lineage_edges enforcing full sv -> retrieval -> raw_blob -> membership -> body_variant ownership."""
    rule_version = str(copy_origin.get("rule_version") or "")
    if not rule_version.strip():
        raise RebuildBlocked("copy_origin_evidence requires rule_version")
    raw_items = copy_origin.get("evidence_items")
    if isinstance(raw_items, dict):
        items = [(str(k), v) for k, v in sorted(raw_items.items())]
    elif isinstance(raw_items, list):
        items = [(str(it["basis_ref"]), it) for it in raw_items if isinstance(it, dict) and isinstance(it.get("basis_ref"), str)]
    else:
        raise RebuildBlocked("copy_origin_evidence must define evidence_items")

    edges: list[dict[str, Any]] = []
    for bref, item in items:
        if not isinstance(item, dict):
            raise RebuildBlocked(f"Invalid evidence item: {bref}")
        art_path, bvid, item_svs, origins, verified_hit_blobs = _verify_evidence_item(
            repo_root, run_id, bref, item, bv_by_id, body_texts
        )
        if not item_svs:
            raise RebuildBlocked(f"Copy-origin evidence item missing explicit source_version_ids: {bref}")

        for sv_id in sorted(item_svs):
            sv_row = sv_by_id.get(sv_id)
            if sv_row is None:
                raise RebuildBlocked(f"Copy-origin evidence references unknown source_version_id: {sv_id}")
            rid = sv_row["retrieval_id"]
            retr_row = retrievals.get(rid)
            if retr_row is None:
                raise RebuildBlocked(f"Source version retrieval missing from verified inputs: {sv_id}")
            sv_raw_sha = retr_row["raw_blob_sha256"]
            if (sv_raw_sha, bvid, rid) not in mem_ownership:
                raise RebuildBlocked(
                    f"Provenance ownership mismatch: {sv_id} ({rid}, {sv_raw_sha}) does not belong to {bvid}"
                )
            if sv_raw_sha not in verified_hit_blobs:
                raise RebuildBlocked(
                    f"Multi-blob evidence mismatch: {sv_id} raw_blob {sv_raw_sha} was not verified in {bref}"
                )

            scope = str(item.get("attribution_scope") or "INLINE_FACT_OR_QUOTE_CITATION")
            if scope == "END_OF_ARTICLE_ATTRIBUTION":
                if len(origins) != 1:
                    raise RebuildBlocked(f"End-of-article attribution requires exactly one upstream origin: {bref}")
                edges.append(
                    make_row(
                        "lineage_edges",
                        lineage_edge_id=stable_id("lineage", {"sv": sv_id, "basis_ref": bref, "scope": scope}),
                        from_source_version_id=sv_id,
                        to_source_version_id=None,
                        source_lineage_group_id=None,
                        upstream_origin_id=origins[0],
                        relation_type="WHOLE_ARTICLE_EXTERNAL_ATTRIBUTION",
                        is_syndicated_copy=None,
                        evidence_status="ATTESTED",
                        basis_ref=bref,
                        rule_version=rule_version,
                        reason=f"Verified end-of-article external attribution byline ({origins[0]}); syndication status unverified (null), zero cross-article grouping.",
                        evidence_path=art_path,
                    )
                )
            else:
                reason = (
                    "PHOTO_OR_VISUAL_CREDIT_ONLY: image/graphic credit does not attest article copy or syndication (null)."
                    if scope == "PHOTO_OR_VISUAL_CREDIT"
                    else "INLINE_FACT_OR_QUOTE_CITATION_ONLY: single fact/quote citation does not prove shared lineage or syndication (null)."
                )
                edges.append(
                    make_row(
                        "lineage_edges",
                        lineage_edge_id=stable_id("lineage", {"sv": sv_id, "basis_ref": bref, "scope": scope}),
                        from_source_version_id=sv_id,
                        to_source_version_id=None,
                        source_lineage_group_id=None,
                        upstream_origin_id=None,
                        relation_type="UNRESOLVED_UNKNOWN",
                        is_syndicated_copy=None,
                        evidence_status="UNKNOWN",
                        basis_ref=None,
                        rule_version=rule_version,
                        reason=reason,
                        evidence_path=None,
                    )
                )
    edges.sort(key=lambda row: row["lineage_edge_id"])
    validate_lineage_edge_rows(edges)
    return edges


def _write_or_reuse_child_table(
    run_dir: Path,
    table_name: str,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    path = run_dir / "tables" / f"{table_name}.parquet"
    manifest_path = path.with_suffix(".parquet.manifest.json")
    if path.is_file() or manifest_path.is_file():
        existing_manifest = verify_parquet_artifact(path, table_name)
        new_sem = sha256_json({"table_name": table_name, "contract_version": CONTRACT_VERSION, "rows": rows})
        if existing_manifest.get("semantic_sha256") != new_sem:
            raise ArtifactConflict(f"Refusing to overwrite existing Stage 4.5 output table: {path}")
        return {"status": "REUSED", "path": path, "sha256": sha256_file(path), "semantic_sha256": new_sem}
    result = write_parquet_immutable(path, table_name, rows)
    return {"status": result["write_status"], "path": path, "sha256": sha256_file(path), "semantic_sha256": result["semantic_sha256"]}


def run_stage_4_5(
    repo_root: Path,
    run_id: str,
    *,
    phase: str,
    manifest: dict[str, Any],
    inputs: dict[str, Any],
    inputs_ref: dict[str, Any],
) -> dict[str, Any]:
    """Execute Stage 4.5 in an isolated child run using verified parent-run ArtifactRefs."""
    parent_run_id = manifest.get("parent_run_id")
    if not isinstance(parent_run_id, str) or not parent_run_id.strip():
        raise RebuildBlocked("Stage 4.5 must execute in a child run with an explicit parent_run_id")

    gate_a_ref = require_gate_a(repo_root, run_id, check_workspace=False)
    run_dir = get_run_dir(repo_root, run_id)
    dedup_policy = inputs["dedup_policy"]
    copy_origin = inputs["copy_origin_evidence"]

    if dedup_policy.get("policy_status") != "STAGE_4_5_LOCKED_POLICY":
        raise RebuildBlocked("Stage 4.5 requires STAGE_4_5_LOCKED_POLICY")
    if dedup_policy.get("run_id") not in (None, run_id) or dedup_policy.get("run_manifest_sha256") not in (None, manifest["semantic_sha256"]):
        raise RebuildBlocked("dedup_policy scope mismatch")
    if copy_origin.get("run_id") != run_id or copy_origin.get("run_manifest_sha256") != manifest["semantic_sha256"]:
        raise RebuildBlocked("copy_origin_evidence scope mismatch")

    memberships_path = resolve_run_table_path(repo_root, run_id, "document_memberships")
    body_variants_path = resolve_run_table_path(repo_root, run_id, "body_variants")
    retrievals_path = resolve_run_table_path(repo_root, run_id, "retrievals")
    source_versions_path = resolve_run_table_path(repo_root, run_id, "source_versions")

    memberships = pq.read_table(memberships_path).to_pylist()
    body_variants = pq.read_table(body_variants_path).to_pylist()
    retrievals = {r["retrieval_id"]: r for r in pq.read_table(retrievals_path).to_pylist()}
    source_versions = pq.read_table(source_versions_path).to_pylist()
    sv_by_id = {r["source_version_id"]: r for r in source_versions}

    strict_memberships = [m for m in memberships if m.get("strict_input_eligible") is True]
    if not strict_memberships:
        raise RebuildBlocked("No strict_input_eligible memberships available for Stage 4.5")

    bv_by_id = {row["body_variant_id"]: row for row in body_variants}
    body_producer_dir = body_variants_path.parent.parent
    body_texts = _read_and_verify_body_texts(body_producer_dir, body_variants)

    pubs_by_bv: dict[str, set[str]] = {}
    mem_ownership: set[tuple[str, str, str]] = set()
    for m in strict_memberships:
        bvid = m["body_variant_id"]
        m_raw_sha = m["raw_blob_sha256"]
        for rid in json.loads(m["retrieval_ids_json"]):
            retr_row = retrievals.get(rid)
            if retr_row is None:
                raise RebuildBlocked(f"Membership references unknown retrieval_id: {rid}")
            pubs_by_bv.setdefault(bvid, set()).add(retr_row["source_id"])
            if retr_row["raw_blob_sha256"] != m_raw_sha:
                raise RebuildBlocked(f"Membership raw_blob_sha256 mismatch for retrieval {rid}")
            mem_ownership.add((m_raw_sha, bvid, rid))

    cluster_rows = _build_exact_clusters(strict_memberships, bv_by_id, dedup_policy)
    near_dup_rows = _build_near_duplicate_candidates(
        body_variants,
        body_texts,
        {k: tuple(sorted(v)) for k, v in pubs_by_bv.items()},
        dedup_policy,
    )
    lineage_rows = _build_lineage_edges(
        repo_root,
        run_id,
        copy_origin,
        bv_by_id,
        body_texts,
        sv_by_id,
        retrievals,
        mem_ownership,
    )

    out_meta = {
        "document_clusters": _write_or_reuse_child_table(run_dir, "document_clusters", cluster_rows),
        "near_duplicate_candidates": _write_or_reuse_child_table(run_dir, "near_duplicate_candidates", near_dup_rows),
        "lineage_edges": _write_or_reuse_child_table(run_dir, "lineage_edges", lineage_rows),
    }

    evaluated_ids = sorted(m["membership_id"] for m in strict_memberships)
    attested_edge_count = sum(1 for row in lineage_rows if row["evidence_status"] == "ATTESTED")
    output_artifacts = {
        name: {"path": info["path"].relative_to(repo_root).as_posix(), "sha256": info["sha256"]}
        for name, info in out_meta.items()
    }
    exec_semantic = {
        "manifest_version": STAGE_4_5_EXECUTION_CONTRACT_VERSION,
        "run_id": run_id,
        "parent_run_id": parent_run_id,
        "stage": "4.5",
        "phase": phase,
        "status": "COMPLETE",
        "run_manifest_sha256": manifest["semantic_sha256"],
        "input_manifest_sha256": inputs_ref["sha256"],
        "producer_code_fingerprint_sha256": loaded_package_fingerprint(),
        "evaluated_membership_ids": evaluated_ids,
        "attested_edge_count": attested_edge_count,
        "output_artifacts": output_artifacts,
    }
    exec_path = run_dir / "reports" / "stage_4_5_execution.json"
    exec_payload = {**exec_semantic, "semantic_sha256": sha256_json(exec_semantic)}
    if exec_path.is_file():
        existing_exec = read_json(exec_path)
        if existing_exec.get("semantic_sha256") != exec_payload["semantic_sha256"]:
            raise ArtifactConflict("Stage 4.5 execution record already exists with different parameters")
    else:
        write_json_immutable(exec_path, exec_payload)

    exec_ref = {"path": exec_path.relative_to(repo_root).as_posix(), "sha256": sha256_file(exec_path)}
    ref_path = run_dir / "reports" / "stage_4_5_execution.ref.json"
    if not ref_path.is_file():
        write_json_immutable(ref_path, exec_ref)

    create_stage_manifest(
        repo_root,
        run_id,
        "stage_4_5",
        input_artifacts=[
            {"table": "document_memberships", "path": str(memberships_path)},
            {"table": "body_variants", "path": str(body_variants_path)},
            {"table": "retrievals", "path": str(retrievals_path)},
            {"table": "source_versions", "path": str(source_versions_path)},
        ],
        output_artifacts=[
            {"table": "document_clusters", "path": str(out_meta["document_clusters"]["path"]), "count": len(cluster_rows)},
            {"table": "near_duplicate_candidates", "path": str(out_meta["near_duplicate_candidates"]["path"]), "count": len(near_dup_rows)},
            {"table": "lineage_edges", "path": str(out_meta["lineage_edges"]["path"]), "count": len(lineage_rows)},
        ],
        output_manifests=[
            {"path": str(exec_path), "contract_version": STAGE_4_5_EXECUTION_CONTRACT_VERSION},
        ],
        conservation_metrics={
            "strict_memberships": len(evaluated_ids),
            "document_clusters": len(cluster_rows),
            "near_duplicate_candidates": len(near_dup_rows),
            "lineage_edges": len(lineage_rows),
            "attested_lineage_edges": attested_edge_count,
        },
        parent_run_id=parent_run_id,
        gate_a_ref=gate_a_ref,
    )

    readiness = evaluate_stage_4_5_readiness(
        repo_root,
        run_id,
        stage_inputs_ref=inputs_ref,
        stage_execution_ref=exec_ref,
    )
    if readiness["input_readiness_status"] != "PASS" or readiness["execution_verification_status"] != "PASS":
        raise RebuildBlocked(
            f"Stage 4.5 verification failed: input={readiness['evidence_blockers']}, exec={readiness['execution_blockers']}"
        )

    return {
        "stage": "4.5",
        "phase": phase,
        "run_id": run_id,
        "parent_run_id": parent_run_id,
        "status": "PASS",
        "scope": "artifact_backed_stage",
        "counts": {
            "strict_memberships": len(evaluated_ids),
            "document_clusters": len(cluster_rows),
            "near_duplicate_candidates": len(near_dup_rows),
            "lineage_edges": len(lineage_rows),
            "attested_lineage_edges": attested_edge_count,
        },
        "output_refs": list(output_artifacts.values()),
        "execution_record": exec_ref,
        "next_stage_executed": False,
    }
