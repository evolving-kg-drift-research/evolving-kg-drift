"""Snapshot execution stage producing deterministic point-in-time SnapshotEdge and support tables."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from .claims import resolve_claim_provenance
from .contracts import CONTRACT_VERSION
from .hashing import sha256_json, stable_id, utc_now_iso
from .run import create_stage_manifest, get_run_dir, load_run_manifest, resolve_run_table_path
from .locked_mode import scientific_locked_flag, validate_locked_baseline
from temporal.schema import ContractError
from .storage import read_yaml, write_parquet_immutable, write_yaml_immutable
from temporal.schema import ClaimCandidate, EntityMappingVersion, FactVersion
from temporal.snapshot import (
    SNAPSHOT_MANIFEST_CONTRACT_VERSION,
    build_snapshot_edges_and_support,
    compute_entity_mapping_hash,
    create_snapshot_manifest,
)

logger = logging.getLogger(__name__)


def _parse_tz_datetime(val: Any, *, field: str, required: bool = False) -> datetime | None:
    if val is None or val == "":
        if required:
            raise ValueError(f"Missing required snapshot field: {field}")
        return None
    if isinstance(val, datetime):
        dt = val
    elif isinstance(val, str):
        try:
            dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"Invalid {field} timestamp: {val}") from exc
    else:
        raise ValueError(f"Invalid {field} timestamp type: {type(val).__name__}")
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{field} timestamp must include an explicit timezone")
    return dt


def _required(row: dict[str, Any], field: str) -> Any:
    value = row.get(field)
    if value is None or value == "":
        raise ValueError(f"Missing required snapshot field: {field}")
    return value


def _required_int(row: dict[str, Any], field: str) -> int:
    value = _required(row, field)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Invalid required snapshot field: {field}")
    return value


def _claim_for_provenance(row: dict[str, Any]) -> ClaimCandidate:
    """Replay a stored claim exactly; missing or invalid evidence fails closed (AGENTS §4.3)."""
    claim_id = row.get("claim_id")
    try:
        body_variant_id = _required(row, "body_variant_id")
        evidence_hash = _required(row, "evidence_text_hash")
        span_start = _required_int(row, "evidence_span_start")
        span_end = _required_int(row, "evidence_span_end")
    except ValueError as exc:
        raise ValueError(f"Claim {claim_id}: {exc}") from exc
    if evidence_hash in {"placeholder", "placeholder_hash"}:
        raise ValueError(f"Claim {claim_id}: invalid evidence_text_hash")
    if span_start >= span_end:
        raise ValueError(f"Claim {claim_id}: invalid evidence span ({span_start}, {span_end})")
    return ClaimCandidate(
        claim_id=claim_id,
        body_variant_id=body_variant_id,
        subject_mention=row.get("subject_mention") or "",
        relation_name=row.get("relation_name") or "",
        object_mention=row.get("object_mention") or "",
        evidence_span_start=span_start,
        evidence_span_end=span_end,
        evidence_text_hash=evidence_hash,
    )


def run_snapshot(
    repo_root: Path,
    run_id: str,
    *,
    cutoff_iso: str | None = None,
    snapshot_id: str | None = None,
) -> dict[str, Any]:
    run_dir = get_run_dir(repo_root, run_id)
    config_path = run_dir / "inputs" / "proposed_config_bundle.yaml"
    config = read_yaml(config_path) if config_path.is_file() else {}
    locked_mode = scientific_locked_flag(config)
    run_manifest = load_run_manifest(repo_root, run_id)
    boundary_config = config.get("resolved_config", {}).get("snapshot_boundaries")
    if locked_mode:
        validate_locked_baseline(config, run_manifest)
        if not isinstance(boundary_config, dict) or not boundary_config.get("policy_version") or not isinstance(
            boundary_config.get("snapshots"), list
        ):
            raise ContractError(
                "Scientific locked snapshot requires approved snapshot boundaries and tie policy."
            )
        if not cutoff_iso:
            raise ContractError("Scientific locked snapshot requires an explicit frozen boundary selection.")
        if not any(
            row.get("id") == snapshot_id and row.get("cutoff") == cutoff_iso
            for row in boundary_config["snapshots"]
        ):
            raise ContractError("Requested snapshot cutoff is not one of the frozen approved boundaries.")

    config_bundle_hash = run_manifest.get("config_bundle_semantic_sha256")
    code_fingerprint = run_manifest.get("code_fingerprint_sha256")
    if not isinstance(config_bundle_hash, str) or len(config_bundle_hash) != 64:
        raise ContractError("Snapshot certification requires the initialized resolved-config bundle hash.")
    if not isinstance(code_fingerprint, str) or len(code_fingerprint) != 64:
        raise ContractError("Snapshot certification requires the initialized code fingerprint.")

    from .gates import require_gate_a
    gate_a_ref = require_gate_a(repo_root, run_id)
    from .contract_authority import require_schema_compatible
    require_schema_compatible(
        repo_root,
        [
            "fact_versions", "snapshot_edges", "snapshot_edge_support",
            "snapshot_exclusions", "entity_mapping_versions",
        ],
    )
    (run_dir / "tables").mkdir(parents=True, exist_ok=True)
    (run_dir / "reports").mkdir(parents=True, exist_ok=True)

    # 1. Resolve fact_versions table
    fact_versions_path = resolve_run_table_path(repo_root, run_id, "fact_versions")
    if not fact_versions_path.is_file():
        raise FileNotFoundError(f"Missing {fact_versions_path} for run {run_id}")

    table = pq.read_table(fact_versions_path)
    fact_rows = table.to_pylist()
    facts: list[FactVersion] = []
    accepted_at_by_fact_id: dict[str, datetime] = {}
    fact_id_by_claim: dict[str, str] = {}
    claim_ids_by_fact: dict[str, list[str]] = {}

    for row in fact_rows:
        valid_from = _parse_tz_datetime(row.get("valid_from"), field="valid_from")
        valid_to = _parse_tz_datetime(row.get("valid_to"), field="valid_to")
        ev_obs = _parse_tz_datetime(
            row.get("evidence_observed_at"), field="evidence_observed_at", required=True
        )
        ing_dt = _parse_tz_datetime(
            row.get("ingested_at_real"), field="ingested_at_real", required=True
        )
        if ev_obs is None or ing_dt is None:
            raise ValueError("evidence_observed_at and ingested_at_real are required")

        source_id = _required(row, "source_id")
        source_url = _required(row, "source_url")
        evidence_hash = _required(row, "evidence_text_hash")
        if evidence_hash in {"placeholder", "placeholder_hash"}:
            raise ValueError("Invalid required snapshot field: evidence_text_hash")
        span_start = _required_int(row, "evidence_span_start")
        span_end = _required_int(row, "evidence_span_end")
        if span_start >= span_end:
            raise ValueError("Invalid evidence span: evidence_span_start must be less than evidence_span_end")
        if not _required(row, "extractor_version"):
            raise ValueError("Missing required snapshot field: extractor_version")
        if not _required(row, "entity_map_version"):
            raise ValueError("Missing required snapshot field: entity_map_version")

        fact_version_id = _required(row, "fact_version_id")
        logical_fact_id = _required(row, "logical_fact_id")
        subject_id = _required(row, "subject_id")
        relation_id = _required(row, "relation_id")
        object_id = _required(row, "object_id")
        revision_type = _required(row, "revision_type")
        adjudication_status = _required(row, "adjudication_status")
        supporting_claim_ids = row.get("supporting_claim_ids")
        if isinstance(supporting_claim_ids, str):
            try:
                supporting_claim_ids = json.loads(supporting_claim_ids)
            except json.JSONDecodeError as exc:
                raise ValueError("Invalid supporting_claim_ids JSON") from exc
        if not isinstance(supporting_claim_ids, list) or not supporting_claim_ids:
            raise ValueError("Missing required snapshot field: supporting_claim_ids")
        if any(not isinstance(claim_id, str) or not claim_id for claim_id in supporting_claim_ids):
            raise ValueError("Invalid supporting_claim_ids entry")
        if len(set(supporting_claim_ids)) != len(supporting_claim_ids):
            raise ValueError(f"Duplicate supporting_claim_ids for fact version {fact_version_id}")
        for claim_id in supporting_claim_ids:
            if claim_id in fact_id_by_claim:
                raise ValueError(f"Claim {claim_id} links to multiple fact versions")
            fact_id_by_claim[claim_id] = fact_version_id
        claim_ids_by_fact[fact_version_id] = supporting_claim_ids
        facts.append(
            FactVersion(
                fact_version_id=fact_version_id,
                logical_fact_id=logical_fact_id,
                subject_id=subject_id,
                relation_id=relation_id,
                object_id=object_id,
                valid_from=valid_from,
                valid_to=valid_to,
                evidence_observed_at=ev_obs,
                ingested_at_real=ing_dt,
                supersedes_version_id=row.get("supersedes_version_id"),
                revision_type=revision_type,
                source_id=source_id,
                source_url=source_url,
                evidence_span_start=span_start,
                evidence_span_end=span_end,
                evidence_text_hash=evidence_hash,
                extractor_version=row["extractor_version"],
                entity_map_version=row["entity_map_version"],
                confidence=row.get("confidence"),
                adjudication_status=adjudication_status,
                supporting_claim_ids=tuple(supporting_claim_ids),
                event_stage=row.get("event_stage"),
                org_role=row.get("org_role"),
                role_qualifier=row.get("role_qualifier"),
                tenure_cycle_id=row.get("tenure_cycle_id"),
                release_edition_key=row.get("release_edition_key"),
                announced_at=_parse_tz_datetime(row.get("announced_at"), field="announced_at"),
                valid_from_inferred=bool(row.get("valid_from_inferred") or False),
                ontology_version=row.get("ontology_version") or "",
                logical_fact_id_rule_version=row.get("logical_fact_id_rule_version") or "",
                assertion_status=row.get("assertion_status"),
            )
        )

    # 2. Build the exact fact-version-to-claim provenance map.
    claim_provenance_path = resolve_run_table_path(repo_root, run_id, "claim_provenance")
    if not claim_provenance_path.is_file():
        raise FileNotFoundError(f"Missing {claim_provenance_path} for run {run_id}")
    provenance_rows = pq.read_table(claim_provenance_path).to_pylist()
    upstream_tables = {
        name: resolve_run_table_path(repo_root, run_id, name)
        for name in ("extracted_claims", "document_memberships", "retrievals", "source_versions")
    }
    for table_name, path in upstream_tables.items():
        if not path.is_file():
            raise FileNotFoundError(f"Missing required {table_name} provenance table: {path}")

    claim_rows = pq.read_table(upstream_tables["extracted_claims"]).to_pylist()
    memberships = pq.read_table(upstream_tables["document_memberships"]).to_pylist()
    retrievals = pq.read_table(upstream_tables["retrievals"]).to_pylist()
    source_versions = pq.read_table(upstream_tables["source_versions"]).to_pylist()
    claim_by_id = {row.get("claim_id"): row for row in claim_rows}
    if None in claim_by_id or len(claim_by_id) != len(claim_rows):
        raise ValueError("Duplicate or missing claim_id in extracted_claims table")
    missing_claim_ids = set(fact_id_by_claim) - set(claim_by_id)
    if missing_claim_ids:
        raise ValueError(
            f"Fact-version supporting claim IDs are missing from extracted_claims: {sorted(missing_claim_ids)}"
        )
    expected_provenance = resolve_claim_provenance(
        claims=[_claim_for_provenance(row) for row in claim_rows],
        memberships=memberships,
        retrievals=retrievals,
        source_versions=source_versions,
    )
    expected_by_id: dict[str, dict[str, str]] = {}
    for prov in expected_provenance:
        row = {
            "claim_id": prov.claim_id,
            "membership_id": prov.membership_id,
            "source_version_id": prov.source_version_id,
            "retrieval_id": prov.retrieval_id,
            "raw_blob_sha256": prov.raw_blob_sha256,
            "publisher_source_id": prov.publisher_source_id,
            "source_url": prov.source_url,
        }
        row["provenance_id"] = stable_id("claimprovenance", {
            "claim_id": prov.claim_id,
            "membership_id": prov.membership_id,
            "source_version_id": prov.source_version_id,
            "retrieval_id": prov.retrieval_id,
            "raw_blob_sha256": prov.raw_blob_sha256,
        })
        if row["provenance_id"] in expected_by_id:
            raise ValueError(f"Duplicate canonical claim provenance identity {row['provenance_id']}")
        expected_by_id[row["provenance_id"]] = row

    actual_by_id: dict[str, dict[str, str]] = {}
    for p in provenance_rows:
        provenance_id = p.get("provenance_id")
        if not provenance_id or provenance_id in actual_by_id:
            raise ValueError("Duplicate or missing provenance_id in claim_provenance table")
        actual_by_id[provenance_id] = {
            field: p.get(field)
            for field in (
                "claim_id", "membership_id", "source_version_id", "retrieval_id",
                "raw_blob_sha256", "publisher_source_id", "source_url", "provenance_id",
            )
        }
    if actual_by_id != expected_by_id:
        raise ValueError("claim_provenance does not match canonical membership/retrieval/source-version chain")

    provenance_map: dict[str, list[dict[str, str]]] = {}
    for p in provenance_rows:
        cid = p.get("claim_id")
        source_version_id = p.get("source_version_id")
        membership_id = p.get("membership_id")
        provenance_id = p.get("provenance_id")
        retrieval_id = p.get("retrieval_id")
        raw_blob_sha256 = p.get("raw_blob_sha256")
        if not all((provenance_id, cid, source_version_id, membership_id, retrieval_id, raw_blob_sha256)):
            raise ValueError(
                "Claim provenance rows require provenance_id, claim_id, membership_id, "
                "source_version_id, retrieval_id, and raw_blob_sha256"
            )
        if len(raw_blob_sha256) != 64 or any(ch not in "0123456789abcdef" for ch in raw_blob_sha256):
            raise ValueError(f"Invalid claim provenance raw_blob_sha256 for claim {cid}")
        fact_version_id = fact_id_by_claim.get(cid)
        if fact_version_id is None:
            continue
        provenance_map.setdefault(fact_version_id, []).append({
            "provenance_id": provenance_id,
            "claim_id": cid,
            "membership_id": membership_id,
            "source_version_id": source_version_id,
            "retrieval_id": retrieval_id,
            "raw_blob_sha256": raw_blob_sha256,
        })

    missing_provenance = sorted(
        (fact_version_id, claim_id)
        for fact_version_id, claim_ids in claim_ids_by_fact.items()
        for claim_id in claim_ids
        if not any(
            row["claim_id"] == claim_id
            for row in provenance_map.get(fact_version_id, [])
        )
    )
    if missing_provenance:
        raise ValueError(f"Missing claim provenance links: {missing_provenance[:5]}")
    for fact_version_id, rows in provenance_map.items():
        rows.sort(key=lambda row: (
            row["provenance_id"], row["claim_id"], row["membership_id"],
            row["source_version_id"], row["retrieval_id"], row["raw_blob_sha256"],
        ))
        keys = [tuple(row[field] for field in (
            "provenance_id", "claim_id", "membership_id", "source_version_id",
            "retrieval_id", "raw_blob_sha256",
        )) for row in rows]
        if len(keys) != len(set(keys)):
            raise ValueError(f"Duplicate claim provenance rows for fact version {fact_version_id}")
    for fact_version_id, claim_ids in claim_ids_by_fact.items():
        extra_claim_ids = {
            row["claim_id"] for row in provenance_map.get(fact_version_id, [])
        } - set(claim_ids)
        if extra_claim_ids:
            raise ValueError(
                f"Unexpected provenance claims for fact version {fact_version_id}: "
                f"{sorted(extra_claim_ids)}"
            )

    # Acceptance is an independent clock. Validate it after the complete
    # upstream provenance chain so malformed lineage is never masked by a
    # missing temporal-policy field.
    for row in fact_rows:
        fact_version_id = _required(row, "fact_version_id")
        accepted_at = _parse_tz_datetime(
            row.get("accepted_into_kg_at"),
            field="accepted_into_kg_at",
            required=True,
        )
        if accepted_at is None:
            raise ValueError("accepted_into_kg_at is required for a bitemporal snapshot")
        accepted_at_by_fact_id[fact_version_id] = accepted_at

    # 3. Determine cutoffs
    target_cutoffs: list[tuple[str, datetime]] = []
    if cutoff_iso:
        dt = _parse_tz_datetime(cutoff_iso, field="cutoff", required=True)
        if not dt:
            raise ValueError(f"Invalid cutoff timestamp: {cutoff_iso}")
        sid = snapshot_id or f"snap_{dt.strftime('%Y%m%d')}"
        target_cutoffs.append((sid, dt))
    else:
        cfg_path = repo_root / "config" / "snapshot_cutoffs.yaml"
        if cfg_path.is_file():
            cfg_data = read_yaml(cfg_path)
            prov_list = cfg_data.get("operational_snapshots", {}).get("provisional_cutoffs", [])
            for c_entry in prov_list:
                cid = c_entry.get("id")
                c_str = c_entry.get("cutoff")
                c_dt = _parse_tz_datetime(c_str, field="operational snapshot cutoff")
                if not cid or not c_dt:
                    raise ValueError("Operational snapshot cutoff entries require an id and cutoff")
                target_cutoffs.append((cid, c_dt))

        if not target_cutoffs:
            raise ValueError("No explicit cutoff or configured operational snapshot cutoffs are available")

    if not isinstance(boundary_config, dict) or not boundary_config.get("policy_version"):
        raise ContractError(
            "Snapshot publication requires a versioned, outcome-blind boundary policy; "
            "provisional cutoff configuration is not certifiable."
        )

    # A current catalog or an absent mapping history cannot certify a snapshot.
    entity_mappings: list[EntityMappingVersion] = []
    ent_map_path = resolve_run_table_path(repo_root, run_id, "entity_mapping_versions")
    if not ent_map_path.is_file():
        raise ValueError("Snapshot requires a verified entity mapping-decision artifact")
    ent_table = pq.read_table(ent_map_path).to_pylist()
    for erow in ent_table:
        avail_dt = _parse_tz_datetime(
            erow.get("mapping_available_at"), field="mapping_available_at", required=True
        )
        if avail_dt is None:
            raise ValueError("Mapping decision is missing mapping_available_at")
        entity_mappings.append(
            EntityMappingVersion(
                entity_mapping_id=erow.get("entity_mapping_id", ""),
                mention=erow.get("mention", ""),
                canonical_entity_id=erow.get("canonical_entity_id", ""),
                mapping_available_at=avail_dt,
                entity_map_version=erow.get("entity_map_version", ""),
                supersedes_mapping_id=erow.get("supersedes_mapping_id"),
                mapping_basis=erow.get("mapping_basis", ""),
                mapping_confidence=float(erow.get("mapping_confidence", 1.0)),
            )
        )

    # 4. Execute snapshot building across cutoffs
    all_edges: list[dict[str, Any]] = []
    all_supports: list[dict[str, Any]] = []
    all_exclusions: list[dict[str, Any]] = []
    seen_edge_keys: set[tuple[str, str, str, str]] = set()

    for s_id, s_cutoff in target_cutoffs:
        edges, supports, exclusions = build_snapshot_edges_and_support(
            fact_versions=facts,
            cutoff=s_cutoff,
            snapshot_id=s_id,
            entity_mappings=entity_mappings,
            provenance_map=provenance_map,
            accepted_at_by_fact_id=accepted_at_by_fact_id,
            require_accepted_clock=True,
        )

        snapshot_dir = run_dir / "snapshots" / s_id
        snapshot_dir.mkdir(parents=True, exist_ok=True)

        snap_edges_rows = []
        for e in edges:
            row = {
                "schema_version": CONTRACT_VERSION,
                "edge_id": e.edge_id,
                "subject_id": e.subject_id,
                "relation_id": e.relation_id,
                "object_id": e.object_id,
                "snapshot_id": e.snapshot_id,
            }
            snap_edges_rows.append(row)
            key = (e.snapshot_id, e.subject_id, e.relation_id, e.object_id)
            if key not in seen_edge_keys:
                seen_edge_keys.add(key)
                all_edges.append(row)

        snap_supports_rows = []
        for s in supports:
            row = {
                "schema_version": CONTRACT_VERSION,
                "support_id": s.support_id,
                "provenance_id": s.provenance_id,
                "edge_id": s.edge_id,
                "fact_version_id": s.fact_version_id,
                "claim_id": s.claim_id,
                "source_version_id": s.source_version_id,
                "raw_blob_sha256": s.raw_blob_sha256,
            }
            snap_supports_rows.append(row)
            all_supports.append(row)

        snap_exclusions_rows = []
        for ex in exclusions:
            ex_id = f"{s_id}_{ex.exclusion_id}" if not ex.exclusion_id.startswith(f"{s_id}_") else ex.exclusion_id
            row = {
                "schema_version": CONTRACT_VERSION,
                "exclusion_id": ex_id,
                "record_id": ex.record_id,
                "fact_version_id": ex.fact_version_id,
                "reason_code": ex.reason_code,
                "severity": ex.severity,
                "stage": ex.stage,
                "field": ex.field,
                "detail": ex.detail,
            }
            snap_exclusions_rows.append(row)
            all_exclusions.append(row)

        # 5a. Write isolated per-snapshot Parquet and manifest
        write_parquet_immutable(
            snapshot_dir / "snapshot_edges.parquet",
            "snapshot_edges",
            snap_edges_rows,
        )
        write_parquet_immutable(
            snapshot_dir / "snapshot_edge_support.parquet",
            "snapshot_edge_support",
            snap_supports_rows,
        )
        write_parquet_immutable(
            snapshot_dir / "snapshot_exclusions.parquet",
            "snapshot_exclusions",
            snap_exclusions_rows,
        )

        resolved_config_hash = sha256_json({
            "resolved_config_bundle_semantic_sha256": config_bundle_hash,
            "config_candidates": run_manifest.get("config_candidates"),
            "config_approval": run_manifest.get("config_approval"),
            "machine_schema": run_manifest.get("machine_schema"),
        })
        boundary_hash = sha256_json({
            "snapshot_id": s_id,
            "cutoff": s_cutoff.isoformat(),
            "boundary_policy": boundary_config,
        })
        s_manifest = create_snapshot_manifest(
            snapshot_id=s_id,
            cutoff=s_cutoff,
            edges=edges,
            support_records=supports,
            exclusions=exclusions,
            fact_versions=facts,
            entity_mapping_hash=compute_entity_mapping_hash(entity_mappings),
            resolved_config_hash=resolved_config_hash,
            boundary_hash=boundary_hash,
            code_fingerprint=code_fingerprint,
            accepted_at_by_fact_id=accepted_at_by_fact_id,
        )
        write_yaml_immutable(
            snapshot_dir / "snapshot_manifest.yaml",
            asdict(s_manifest),
        )

    # 5b. Write combined Parquet artifacts in tables/ for backward compatibility
    edges_parquet = run_dir / "tables" / "snapshot_edges.parquet"
    supports_parquet = run_dir / "tables" / "snapshot_edge_support.parquet"
    exclusions_parquet = run_dir / "tables" / "snapshot_exclusions.parquet"

    write_parquet_immutable(
        edges_parquet,
        "snapshot_edges",
        all_edges,
    )
    write_parquet_immutable(
        supports_parquet,
        "snapshot_edge_support",
        all_supports,
    )
    write_parquet_immutable(
        exclusions_parquet,
        "snapshot_exclusions",
        all_exclusions,
    )

    manifest_data = {
        "schema_version": CONTRACT_VERSION,
        "run_id": run_id,
        "created_at_real": utc_now_iso(),
        "cutoffs": [
            {"snapshot_id": sid, "cutoff": dt.isoformat()}
            for sid, dt in target_cutoffs
        ],
        "total_unique_edges": len(all_edges),
        "total_edge_supports": len(all_supports),
        "total_exclusions": len(all_exclusions),
    }
    write_yaml_immutable(
        run_dir / "reports" / "snapshot_manifest.yaml",
        manifest_data,
    )

    create_stage_manifest(
        repo_root,
        run_id,
        "snapshot_stage",
        input_artifacts=[
            {"table": "fact_versions", "path": str(fact_versions_path)},
            {"table": "claim_provenance", "path": str(claim_provenance_path)},
            *[{"table": name, "path": str(path)} for name, path in upstream_tables.items()],
            {"table": "entity_mapping_versions", "path": str(ent_map_path)},
        ],
        output_artifacts=[
            {"table": "snapshot_edges", "path": str(edges_parquet), "count": len(all_edges)},
            {"table": "snapshot_edge_support", "path": str(supports_parquet), "count": len(all_supports)},
            {"table": "snapshot_exclusions", "path": str(exclusions_parquet), "count": len(all_exclusions)},
            *[
                {"table": name, "path": str(run_dir / "snapshots" / sid / f"{name}.parquet")}
                for sid, _ in target_cutoffs
                for name in ("snapshot_edges", "snapshot_edge_support", "snapshot_exclusions")
            ],
        ],
        output_manifests=[
            {
                "path": str(run_dir / "snapshots" / sid / "snapshot_manifest.yaml"),
                "contract_version": SNAPSHOT_MANIFEST_CONTRACT_VERSION,
            }
            for sid, _ in target_cutoffs
        ],
        conservation_metrics={
            "cutoffs_count": len(target_cutoffs),
            "fact_versions_count": len(facts),
            "unique_edges_count": len(all_edges),
            "edge_supports_count": len(all_supports),
            "exclusions_count": len(all_exclusions),
        },
        gate_a_ref=gate_a_ref,
    )

    return {
        "status": "COMPLETED",
        "run_id": run_id,
        "cutoffs_count": len(target_cutoffs),
        "total_edges": len(all_edges),
        "total_supports": len(all_supports),
        "total_exclusions": len(all_exclusions),
    }
