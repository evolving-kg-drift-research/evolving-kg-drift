"""Isolated Stage 4.12 FactVersion Store & EntityMappingVersion runner (D15-D18).

Readiness mode (default) pins verified Stage 4.11 Production + Stage 4.9 handoff inputs,
builds append-only fact_versions (D15: supersedes_version_id=None for FIRST_ASSERTION and
CORROBORATION), fact_version_lineage (M1-S417-003, M1-S410-SENS-009), and
entity_mapping_versions (M1-S414-005, INV-02), validates every row against canonical
FactVersion / EntityMappingVersion dataclasses and an in-memory snapshot smoke projection
via temporal.snapshot.build_snapshot_edges_and_support(), and writes ONLY readiness JSONs.

Production mode (--execute-approved-stage412) writes Stage 4.12 Parquet/manifest outputs
only and stops strictly before Stage 4.13/4.15 (no kg_events, no snapshots, no Neo4j).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from platform import platform, processor, python_version
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from temporal.evidence_time import parse_aware
from temporal.schema import ContractError, EntityMappingVersion, FactVersion
from temporal.snapshot import build_snapshot_edges_and_support, resolve_entity_mapping_at_cutoff

from .contracts import TABLE_SCHEMAS
from .entity_map_v2 import ENTITY_MAP_VERSION, canonical_key, entity_id_v2
from .hashing import get_git_info, sha256_file, sha256_json, stable_id, utc_now_iso
from .stage_4_10_to_4_18_prod import claim_lineage

Row = dict[str, Any]
ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ROOT / "outputs"
S411_DIR = OUTPUTS / "m1_s411_production_20261214"
S49_HANDOFF = OUTPUTS / "m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl"

PINNED_INPUT_SHA256 = {
    "s411_enriched": "8b99157f9b47080c73719a84bdde09ca32630274c4b96e03ba64a8ebf256b4f2",
    "s411_decisions": "bc73ecf3ba86f590e945cb76f99636d6b2dac7194af6d9f9f22ccd6352284600",
    "s49_verified_handoff": "eb06110e22758d1488d211ff1bb0fdf47af7a49abf3d3cd67cf96459979f930f",
}

FACT_VERSION_LINEAGE_SCHEMA = pa.schema([
    pa.field("schema_version", pa.string(), nullable=False),
    pa.field("fact_version_id", pa.string(), nullable=False),
    pa.field("logical_fact_id", pa.string(), nullable=False),
    pa.field("claim_id", pa.string(), nullable=False),
    pa.field("decision_id", pa.string(), nullable=False),
    pa.field("body_variant_id", pa.string(), nullable=False),
    pa.field("source_id", pa.string(), nullable=False),
    pa.field("source_url", pa.string(), nullable=False),
    pa.field("winning_provenance_id", pa.string(), nullable=False),
    pa.field("source_version_id", pa.string(), nullable=False),
    pa.field("retrieval_id", pa.string(), nullable=False),
    pa.field("raw_blob_sha256", pa.string(), nullable=False),
    pa.field("body_sha256", pa.string(), nullable=False),
    pa.field("extractor_version", pa.string(), nullable=False),
    pa.field("cache_key", pa.string(), nullable=True),
    pa.field("manual_decision_id", pa.string(), nullable=True),
    pa.field("evidence_span_start", pa.int64(), nullable=False),
    pa.field("evidence_span_end", pa.int64(), nullable=False),
    pa.field("evidence_text_hash", pa.string(), nullable=False),
    pa.field("evidence_observed_at", pa.string(), nullable=False),
    pa.field("evidence_time_basis", pa.string(), nullable=False),
    pa.field("accepted_into_kg_at", pa.string(), nullable=False),
    pa.field("revision_type", pa.string(), nullable=False),
    pa.field("supersedes_version_id", pa.string(), nullable=True),
    pa.field("silent_edit_gt_24h", pa.bool_(), nullable=False),
    pa.field("option1_decision", pa.string(), nullable=False),
    pa.field("option2_decision", pa.string(), nullable=False),
    pa.field("is_effective_3b1_projectable", pa.bool_(), nullable=False),
])


def _require(ok: bool, msg: str) -> None:
    if not ok:
        raise ContractError(msg)


def _dump_json(path: Path, data: Any) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        fh.write("\n")


def _schema_sig(schema: pa.Schema) -> list[tuple[str, str]]:
    return [(f.name, str(f.type).replace("list<element:", "list<item:")) for f in schema]


def is_effective_3b1_projectable(row: Row) -> bool:
    """True when an accepted FactVersion satisfies Ontology 2.0 3B-1 edge projection rules."""
    if row.get("assertion_status") != "ASSERTED":
        return False
    rel = str(row.get("relation_id") or "")
    stage = row.get("event_stage_normalized")
    if rel == "developed_by":
        return stage == "COMPLETED"
    if rel == "released_by":
        return stage == "COMPLETED" and row.get("org_role") == "PUBLISHER"
    if rel == "integrated_into":
        return stage in (None, "EFFECTIVE")
    if rel == "is_CEO_of":
        if stage not in (None, "EFFECTIVE"):
            return False
        return row.get("valid_from") is not None
    return True


def load_mentions_by_claim_id(s49_records: list[Row]) -> dict[str, tuple[str, str]]:
    """Extract verbatim (subject, object) surface mentions keyed by claim_id from Stage 4.9 handoff."""
    mentions: dict[str, tuple[str, str]] = {}
    for rec in s49_records:
        for idx, claim in enumerate(rec.get("claims") or []):
            origin = claim_lineage(rec, idx, claim)
            cid = origin["claim_id"]
            _require(cid not in mentions, f"Duplicate claim_id in Stage 4.9 handoff: {cid}")
            subj = str(claim.get("subject") or "").strip()
            obj = str(claim.get("object") or "").strip()
            mentions[cid] = (subj, obj)
    return mentions


def build_stage412_store(
    *,
    enriched_rows: list[Row],
    decision_rows: list[Row],
    mentions_by_claim_id: dict[str, tuple[str, str]],
    ingested_at_real: str,
) -> dict[str, Any]:
    """Build Stage 4.12 FactVersion, lineage, and EntityMappingVersion tables per D15-D18."""
    _require(bool(parse_aware(ingested_at_real)), f"ingested_at_real must be timezone-aware: {ingested_at_real!r}")
    dec_by_cid = {str(r["claim_id"]): r for r in decision_rows}
    enr_by_cid = {str(r["claim_id"]): r for r in enriched_rows}
    _require(len(dec_by_cid) == len(decision_rows), "Duplicate claim_id in adjudication_decisions")
    _require(len(enr_by_cid) == len(enriched_rows), "Duplicate claim_id in stage411_claim_adjudication_enriched")
    _require(set(dec_by_cid) == set(enr_by_cid), "Stage 4.11 decisions/enriched claim_id set mismatch")

    for cid, erow in enr_by_cid.items():
        drow = dec_by_cid[cid]
        _require(str(erow["decision_id"]) == str(drow["decision_id"]), f"decision_id mismatch on {cid}")
        _require(str(erow["option2_decision"]) == str(drow["decision_type"]), f"decision_type mismatch on {cid}")

    accepted = [r for r in enriched_rows if r.get("option2_decision") == "POLICY_AUTO_ACCEPT"]
    accepted.sort(key=lambda r: (str(r.get("evidence_observed_at") or ""), str(r["claim_id"])))

    fact_versions: list[Row] = []
    lineage_rows: list[Row] = []
    seen_fvids: set[str] = set()
    rev_counts: Counter[str] = Counter()
    eff_lfids: set[str] = set()
    all_lfids: set[str] = set()

    # Track surface mentions grouped by casefold() for INV-02 EntityMappingVersion (M1-S414-005)
    cf_surfaces: dict[str, set[str]] = defaultdict(set)
    cf_eids: dict[str, set[str]] = defaultdict(set)
    cf_earliest_obs: dict[str, str] = {}

    for r in accepted:
        cid = str(r["claim_id"])
        lfid = str(r["logical_fact_id"])
        rev_type = str(r.get("option2_revision_candidate") or "")
        _require(r.get("assertion_status") == "ASSERTED", f"Non-ASSERTED row accepted: {cid}")
        _require(rev_type in ("FIRST_ASSERTION", "CORROBORATION"), f"Invalid revision_type on {cid}: {rev_type!r}")
        _require(bool(lfid), f"Empty logical_fact_id on {cid}")

        span_start = r.get("evidence_span_start")
        span_end = r.get("evidence_span_end")
        _require(
            type(span_start) is int and type(span_end) is int and 0 <= span_start < span_end,
            f"Invalid span on {cid}: ({span_start!r}, {span_end!r})",
        )
        ev_hash = str(r.get("evidence_text_hash") or "")
        raw_blob = str(r.get("raw_blob_sha256") or "")
        svid = str(r.get("source_version_id") or "")
        src_id = str(r.get("source_id") or "")
        src_url = str(r.get("source_url") or "")
        win_prov = str(r.get("winning_provenance_id") or "")
        ret_id = str(r.get("retrieval_id") or "")
        obs_at = str(r.get("evidence_observed_at") or "")
        acc_at = str(r.get("atomic_cutoff_utc") or "")

        _require(bool(ev_hash) and ev_hash not in ("placeholder", "placeholder_hash"), f"Invalid evidence_text_hash on {cid}")
        _require(bool(raw_blob) and raw_blob != ev_hash, f"M1-S417-003 violation on {cid}: raw_blob == evidence_text_hash")
        _require(bool(svid) and svid != src_id, f"M1-S417-003 violation on {cid}: source_version_id == source_id")
        _require(bool(win_prov) and not win_prov.startswith("prov__"), f"M1-S417-003 violation on {cid}: synthetic provenance_id")
        _require(bool(src_id) and bool(src_url) and bool(ret_id), f"Missing source/retrieval metadata on {cid}")
        _require(bool(parse_aware(obs_at)) and bool(parse_aware(acc_at)), f"Invalid timestamps on {cid}")
        _require(not (bool(r.get("valid_from_inferred")) and r.get("valid_from") is None), f"Q5(a) violation on {cid}")

        fvid = f"fv__{hashlib.sha256(f'{lfid}|{cid}'.encode('utf-8')).hexdigest()[:20]}"
        _require(fvid not in seen_fvids, f"Duplicate fact_version_id: {fvid}")
        seen_fvids.add(fvid)

        eff_3b1 = is_effective_3b1_projectable(r)
        all_lfids.add(lfid)
        if eff_3b1:
            eff_lfids.add(lfid)
        rev_counts[rev_type] += 1

        # D15: FIRST_ASSERTION and CORROBORATION are append-only with supersedes_version_id=None
        fact_versions.append({
            "schema_version": "2.0.0",
            "fact_version_id": fvid,
            "supporting_claim_ids": [cid],
            "logical_fact_id": lfid,
            "logical_fact_id_rule_version": str(r["logical_fact_id_rule_version"]),
            "subject_id": str(r["subject_id"]),
            "relation_id": str(r["relation_id"]),
            "object_id": str(r["object_id"]),
            "valid_from": r.get("valid_from"),
            "valid_to": r.get("valid_to"),
            "evidence_observed_at": obs_at,
            "ingested_at_real": ingested_at_real,
            "supersedes_version_id": None,
            "revision_type": rev_type,
            "source_id": src_id,
            "source_url": src_url,
            "evidence_span_start": span_start,
            "evidence_span_end": span_end,
            "evidence_text_hash": ev_hash,
            "extractor_version": str(r["extractor_version"]),
            "entity_map_version": str(r["entity_map_version"]),
            "confidence": float(r["evidence_time_confidence"]) if r.get("evidence_time_confidence") is not None else None,
            "adjudication_status": "POLICY_AUTO_ACCEPT",
            "event_stage": r.get("event_stage_normalized"),
            "org_role": r.get("org_role"),
            "role_qualifier": r.get("role_qualifier"),
            "tenure_cycle_id": r.get("tenure_cycle_id"),
            "release_edition_key": r.get("release_edition_key"),
            "announced_at": None,
            "valid_from_inferred": bool(r.get("valid_from_inferred", False)),
            "assertion_status": "ASSERTED",
            "ontology_version": "2.0",
            "accepted_into_kg_at": acc_at,
            "event_stage_raw": r.get("event_stage_raw"),
            "event_stage_normalized": r.get("event_stage_normalized"),
            "has_explicit_named_attestation": bool(r.get("has_explicit_named_attestation", False)),
        })

        lineage_rows.append({
            "schema_version": "2.0.0",
            "fact_version_id": fvid,
            "logical_fact_id": lfid,
            "claim_id": cid,
            "decision_id": str(r["decision_id"]),
            "body_variant_id": str(r["body_variant_id"]),
            "source_id": src_id,
            "source_url": src_url,
            "winning_provenance_id": win_prov,
            "source_version_id": svid,
            "retrieval_id": ret_id,
            "raw_blob_sha256": raw_blob,
            "body_sha256": str(r["body_sha256"]),
            "extractor_version": str(r["extractor_version"]),
            "cache_key": r.get("cache_key"),
            "manual_decision_id": r.get("manual_decision_id"),
            "evidence_span_start": span_start,
            "evidence_span_end": span_end,
            "evidence_text_hash": ev_hash,
            "evidence_observed_at": obs_at,
            "evidence_time_basis": str(r["evidence_time_basis"]),
            "accepted_into_kg_at": acc_at,
            "revision_type": rev_type,
            "supersedes_version_id": None,
            "silent_edit_gt_24h": bool(r.get("silent_edit_gt_24h", False)),
            "option1_decision": str(r["option1_decision"]),
            "option2_decision": str(r["option2_decision"]),
            "is_effective_3b1_projectable": eff_3b1,
        })

        _require(cid in mentions_by_claim_id, f"Missing surface mentions for claim {cid}")
        subj_surf, obj_surf = mentions_by_claim_id[cid]
        _require(entity_id_v2(canonical_key(subj_surf)) == str(r["subject_id"]), f"Subject entity_id mismatch on {cid}")
        _require(entity_id_v2(canonical_key(obj_surf)) == str(r["object_id"]), f"Object entity_id mismatch on {cid}")
        for surf, eid in ((subj_surf, str(r["subject_id"])), (obj_surf, str(r["object_id"]))):
            cf = surf.casefold()
            cf_surfaces[cf].add(surf)
            cf_eids[cf].add(eid)
            if cf not in cf_earliest_obs or obs_at < cf_earliest_obs[cf]:
                cf_earliest_obs[cf] = obs_at

    entity_mapping_versions: list[Row] = []
    for cf in sorted(cf_surfaces):
        eids = cf_eids[cf]
        _require(len(eids) == 1, f"Ambiguous casefold mention {cf!r} -> {sorted(eids)}")
        eid = next(iter(eids))
        rep_mention = min(cf_surfaces[cf])
        emap_id = stable_id(
            "emap2",
            {"mention_casefold": cf, "canonical_entity_id": eid, "entity_map_version": ENTITY_MAP_VERSION},
        )
        entity_mapping_versions.append({
            "schema_version": "2.0.0",
            "entity_mapping_id": emap_id,
            "mention": rep_mention,
            "canonical_entity_id": eid,
            "mapping_available_at": cf_earliest_obs[cf],
            "entity_map_version": ENTITY_MAP_VERSION,
            "supersedes_mapping_id": None,
            "mapping_basis": "deterministic_local_mention_v2",
            "mapping_confidence": 1.0,
        })
    entity_mapping_versions.sort(
        key=lambda r: (str(r["mapping_available_at"]), str(r["canonical_entity_id"]), str(r["entity_mapping_id"]))
    )

    return {
        "fact_versions": fact_versions,
        "fact_version_lineage": lineage_rows,
        "entity_mapping_versions": entity_mapping_versions,
        "stats": {
            "stage411_total_claims": len(enriched_rows),
            "fact_versions_count": len(fact_versions),
            "fact_version_lineage_count": len(lineage_rows),
            "entity_mapping_versions_count": len(entity_mapping_versions),
            "revision_type_counts": dict(rev_counts),
            "unique_logical_fact_ids": len(all_lfids),
            "effective_3b1_unique_lfids": len(eff_lfids),
            "supersedes_non_null_count": sum(1 for r in fact_versions if r["supersedes_version_id"] is not None),
            "manual_lineage_count": sum(
                1 for r in lineage_rows if r["extractor_version"] == "manual_review_a1_v1" and r["manual_decision_id"]
            ),
            "v5_lineage_count": sum(
                1 for r in lineage_rows if r["extractor_version"] == "gemini_35_flash_lite_prompt_v5" and r["cache_key"]
            ),
            "silent_edit_gt_24h_fact_versions": sum(1 for r in lineage_rows if r["silent_edit_gt_24h"]),
        },
    }


def verify_stage412_in_memory(result: dict[str, Any]) -> dict[str, Any]:
    """Validate schemas, FactVersion/EntityMappingVersion dataclasses, and in-memory snapshot smoke projection."""
    fv_rows = result["fact_versions"]
    lin_rows = result["fact_version_lineage"]
    em_rows = result["entity_mapping_versions"]

    fv_tbl = pa.Table.from_pylist(fv_rows, schema=TABLE_SCHEMAS["fact_versions"])
    lin_tbl = pa.Table.from_pylist(lin_rows, schema=FACT_VERSION_LINEAGE_SCHEMA)
    em_tbl = pa.Table.from_pylist(em_rows, schema=TABLE_SCHEMAS["entity_mapping_versions"])
    pa_null_cols = [
        f"{name}.{f.name}"
        for name, tbl in (("fact_versions", fv_tbl), ("fact_version_lineage", lin_tbl), ("entity_mapping_versions", em_tbl))
        for f in tbl.schema
        if pa.types.is_null(f.type)
    ]
    _require(not pa_null_cols, f"pa.null() columns detected: {pa_null_cols}")

    fv_objs: list[FactVersion] = []
    accepted_clocks: dict[str, datetime] = {}
    max_acc_dt: datetime | None = None
    for r in fv_rows:
        obs_dt = parse_aware(r["evidence_observed_at"])
        ing_dt = parse_aware(r["ingested_at_real"])
        acc_dt = parse_aware(r["accepted_into_kg_at"])
        vf_dt = parse_aware(r["valid_from"]) if r.get("valid_from") else None
        vt_dt = parse_aware(r["valid_to"]) if r.get("valid_to") else None
        assert obs_dt is not None and ing_dt is not None and acc_dt is not None
        if max_acc_dt is None or acc_dt > max_acc_dt:
            max_acc_dt = acc_dt
        fv = FactVersion(
            fact_version_id=r["fact_version_id"],
            logical_fact_id=r["logical_fact_id"],
            subject_id=r["subject_id"],
            relation_id=r["relation_id"],
            object_id=r["object_id"],
            valid_from=vf_dt,
            valid_to=vt_dt,
            evidence_observed_at=obs_dt,
            ingested_at_real=ing_dt,
            supersedes_version_id=r["supersedes_version_id"],
            revision_type=r["revision_type"],
            source_id=r["source_id"],
            source_url=r["source_url"],
            evidence_span_start=int(r["evidence_span_start"]),
            evidence_span_end=int(r["evidence_span_end"]),
            evidence_text_hash=r["evidence_text_hash"],
            extractor_version=r["extractor_version"],
            entity_map_version=r["entity_map_version"],
            confidence=r["confidence"],
            adjudication_status=r["adjudication_status"],
            supporting_claim_ids=tuple(r["supporting_claim_ids"]),
            event_stage=r["event_stage"],
            org_role=r["org_role"],
            role_qualifier=r["role_qualifier"],
            tenure_cycle_id=r["tenure_cycle_id"],
            release_edition_key=r["release_edition_key"],
            announced_at=None,
            valid_from_inferred=bool(r["valid_from_inferred"]),
            ontology_version=r["ontology_version"],
            logical_fact_id_rule_version=r["logical_fact_id_rule_version"],
            assertion_status=r["assertion_status"],
            accepted_into_kg_at=acc_dt,
            event_stage_raw=r["event_stage_raw"],
            event_stage_normalized=r["event_stage_normalized"],
            has_explicit_named_attestation=bool(r["has_explicit_named_attestation"]),
        )
        fv_objs.append(fv)
        accepted_clocks[fv.fact_version_id] = acc_dt

    em_objs: list[EntityMappingVersion] = []
    for r in em_rows:
        avail_dt = parse_aware(r["mapping_available_at"])
        assert avail_dt is not None
        em_objs.append(
            EntityMappingVersion(
                entity_mapping_id=r["entity_mapping_id"],
                mention=r["mention"],
                canonical_entity_id=r["canonical_entity_id"],
                mapping_available_at=avail_dt,
                entity_map_version=r["entity_map_version"],
                supersedes_mapping_id=r["supersedes_mapping_id"],
                mapping_basis=r["mapping_basis"],
                mapping_confidence=float(r["mapping_confidence"]),
            )
        )

    assert max_acc_dt is not None
    smoke_cutoff = max_acc_dt + timedelta(seconds=1)
    ambiguity_errors = 0
    for em in em_objs:
        resolved = resolve_entity_mapping_at_cutoff(em.mention, em_objs, smoke_cutoff)
        if resolved is None or resolved.canonical_entity_id != em.canonical_entity_id:
            ambiguity_errors += 1
    _require(ambiguity_errors == 0, f"EntityMappingVersion resolution errors: {ambiguity_errors}")

    prov_map: dict[str, list[dict[str, str]]] = {}
    lin_by_fvid = {r["fact_version_id"]: r for r in lin_rows}
    for r in lin_rows:
        prov_map[r["fact_version_id"]] = [{
            "claim_id": r["claim_id"],
            "membership_id": f"bv__{r['body_variant_id']}",
            "source_version_id": r["source_version_id"],
            "provenance_id": r["winning_provenance_id"],
            "retrieval_id": r["retrieval_id"],
            "raw_blob_sha256": r["raw_blob_sha256"],
        }]

    edges, supports, exclusions = build_snapshot_edges_and_support(
        fv_objs,
        cutoff=smoke_cutoff,
        snapshot_id="s412_smoke",
        entity_mappings=em_objs,
        provenance_map=prov_map,
        accepted_at_by_fact_id=accepted_clocks,
        require_accepted_clock=True,
        ontology_version="2.0",
    )
    ceo_edges = sum(1 for e in edges if e.relation_id == "is_CEO_of")
    bad_supp = 0
    for s in supports:
        lin = lin_by_fvid[s.fact_version_id]
        if (
            s.raw_blob_sha256 == lin["evidence_text_hash"]
            or s.source_version_id == lin["source_id"]
            or s.provenance_id.startswith("prov__")
        ):
            bad_supp += 1
    _require(ceo_edges == 0, f"Expected 0 is_CEO_of edges under 3B-1, got {ceo_edges}")
    _require(bad_supp == 0, f"M1-S417-003 support provenance errors in smoke projection: {bad_supp}")

    return {
        "status": "PASS",
        "pa_null_columns": pa_null_cols,
        "fact_versions_dataclass_verified": len(fv_objs),
        "entity_mappings_dataclass_verified": len(em_objs),
        "entity_mapping_ambiguity_errors": ambiguity_errors,
        "in_memory_snapshot_smoke": {
            "smoke_cutoff_utc": smoke_cutoff.isoformat(),
            "projected_edges": len(edges),
            "projected_support_rows": len(supports),
            "exclusions_count": len(exclusions),
            "is_CEO_of_edges": ceo_edges,
            "support_provenance_pass": bad_supp == 0,
        },
    }


def compute_stage412_semantic_hashes(result: dict[str, Any]) -> dict[str, str]:
    """Compute wall-clock-independent semantic SHA-256 hashes for INV-04 replay verification."""
    fv_semantic = [{k: v for k, v in r.items() if k != "ingested_at_real"} for r in result["fact_versions"]]
    hashes = {
        "fact_versions_semantic_sha256": sha256_json(fv_semantic),
        "fact_version_lineage_sha256": sha256_json(result["fact_version_lineage"]),
        "entity_mapping_versions_sha256": sha256_json(result["entity_mapping_versions"]),
    }
    hashes["overall_semantic_sha256"] = sha256_json(hashes)
    return hashes


def verify_stage412_outputs(out_dir: Path, *, expected_fact_versions: int, expected_mappings: int) -> dict[str, Any]:
    """Read back and verify isolated Stage 4.12 outputs; fail closed on schema or stage leakage."""
    _require(not (out_dir / "kg_events.parquet").exists(), "Stage 4.12 must NOT write kg_events.parquet")
    _require(not (out_dir / "snapshots").exists(), "Stage 4.12 must NOT write snapshots/")

    fv_path = out_dir / "fact_versions.parquet"
    lin_path = out_dir / "fact_version_lineage.parquet"
    em_path = out_dir / "entity_mapping_versions.parquet"
    _require(fv_path.is_file() and lin_path.is_file() and em_path.is_file(), "Missing Stage 4.12 Parquet outputs")

    _require(_schema_sig(pq.read_schema(fv_path)) == _schema_sig(TABLE_SCHEMAS["fact_versions"]), "fact_versions schema mismatch")
    _require(
        [(f.name, str(f.type), f.nullable) for f in pq.read_schema(lin_path)]
        == [(f.name, str(f.type), f.nullable) for f in FACT_VERSION_LINEAGE_SCHEMA],
        "fact_version_lineage schema mismatch",
    )
    _require(
        _schema_sig(pq.read_schema(em_path)) == _schema_sig(TABLE_SCHEMAS["entity_mapping_versions"]),
        "entity_mapping_versions schema mismatch",
    )

    fv_rows = pq.read_table(fv_path).to_pylist()
    lin_rows = pq.read_table(lin_path).to_pylist()
    em_rows = pq.read_table(em_path).to_pylist()
    _require(len(fv_rows) == expected_fact_versions == len(lin_rows), "Row count mismatch in fact_versions/lineage")
    _require(len(em_rows) == expected_mappings, "Row count mismatch in entity_mapping_versions")
    _require({r["fact_version_id"] for r in fv_rows} == {r["fact_version_id"] for r in lin_rows}, "fact_version_id mismatch")
    _require(all(r["supersedes_version_id"] is None for r in fv_rows), "D15 violation: non-null supersedes_version_id")

    return {
        "status": "PASS",
        "fact_versions_verified": len(fv_rows),
        "fact_version_lineage_verified": len(lin_rows),
        "entity_mapping_versions_verified": len(em_rows),
    }


def write_stage412_artifacts(
    out_dir: Path,
    *,
    result: dict[str, Any],
    semantic_hashes: dict[str, str],
) -> dict[str, Any]:
    """Write Stage 4.12 Production Parquet tables + fact_store_manifest.json only (stops before 4.13/4.15)."""
    pq.write_table(
        pa.Table.from_pylist(result["fact_versions"], schema=TABLE_SCHEMAS["fact_versions"]),
        out_dir / "fact_versions.parquet",
    )
    pq.write_table(
        pa.Table.from_pylist(result["fact_version_lineage"], schema=FACT_VERSION_LINEAGE_SCHEMA),
        out_dir / "fact_version_lineage.parquet",
    )
    pq.write_table(
        pa.Table.from_pylist(result["entity_mapping_versions"], schema=TABLE_SCHEMAS["entity_mapping_versions"]),
        out_dir / "entity_mapping_versions.parquet",
    )
    _dump_json(
        out_dir / "fact_store_manifest.json",
        {
            "stage": "4.12",
            "schema_version": "2.0.0",
            "ontology_version": "2.0",
            "corroboration_model": "D15_append_only_no_supersede",
            "entity_map_version": ENTITY_MAP_VERSION,
            "stats": result["stats"],
            "semantic_hashes": semantic_hashes,
            "table_hashes": {
                name: sha256_file(out_dir / name)
                for name in ("fact_versions.parquet", "fact_version_lineage.parquet", "entity_mapping_versions.parquet")
            },
        },
    )
    return verify_stage412_outputs(
        out_dir,
        expected_fact_versions=len(result["fact_versions"]),
        expected_mappings=len(result["entity_mapping_versions"]),
    )


def run(out_dir: Path, *, production: bool = False, ingested_at_real: str | None = None) -> Row:
    if out_dir.exists():
        raise FileExistsError(out_dir)

    pinned_paths = {
        "s411_enriched": S411_DIR / "stage411_claim_adjudication_enriched.parquet",
        "s411_decisions": S411_DIR / "adjudication_decisions.parquet",
        "s49_verified_handoff": S49_HANDOFF,
    }
    input_hashes: dict[str, str] = {}
    for key, path in pinned_paths.items():
        actual = sha256_file(path)
        _require(actual == PINNED_INPUT_SHA256[key], f"Pinned SHA-256 mismatch for {key}: {actual}")
        input_hashes[key] = actual

    enriched_rows = pq.read_table(pinned_paths["s411_enriched"]).to_pylist()
    decision_rows = pq.read_table(pinned_paths["s411_decisions"]).to_pylist()
    s49_records = [json.loads(line) for line in S49_HANDOFF.read_bytes().splitlines() if line.strip()]
    mentions_by_cid = load_mentions_by_claim_id(s49_records)

    ing_ts = ingested_at_real or utc_now_iso()
    result = build_stage412_store(
        enriched_rows=enriched_rows,
        decision_rows=decision_rows,
        mentions_by_claim_id=mentions_by_cid,
        ingested_at_real=ing_ts,
    )
    contract_check = verify_stage412_in_memory(result)
    semantic_hashes = compute_stage412_semantic_hashes(result)

    out_dir.mkdir(parents=True, exist_ok=False)
    summary: Row = {
        "stage": "4.12",
        "mode": "production" if production else "readiness",
        "corroboration_model": "D15_append_only_no_supersede",
        "ontology_version": "2.0",
        "entity_map_version": ENTITY_MAP_VERSION,
        "stats": result["stats"],
        "contract_check": contract_check,
        "semantic_hashes": semantic_hashes,
    }
    _dump_json(out_dir / "contract_check.json", contract_check)

    if production:
        summary["verification"] = write_stage412_artifacts(out_dir, result=result, semantic_hashes=semantic_hashes)

    _dump_json(out_dir / "summary.json", summary)
    commit, dirty = get_git_info(ROOT)
    cfg = {
        "corroboration_model": "D15_append_only_no_supersede",
        "ontology_version": "2.0",
        "entity_map_version": ENTITY_MAP_VERSION,
        "code": {
            p.name: sha256_file(p)
            for p in (
                Path(__file__),
                Path(__file__).with_name("contracts.py"),
                Path(__file__).with_name("entity_map_v2.py"),
                ROOT / "src/temporal/schema.py",
                ROOT / "src/temporal/snapshot.py",
            )
        },
    }
    _dump_json(
        out_dir / "manifest.json",
        {
            "experiment_id": out_dir.name,
            "protocol_version": "v1-draft",
            "git": {"commit": commit, "dirty_state": dirty},
            "inputs": {
                "files": input_hashes,
                "data_hash": sha256_json(input_hashes),
                "config_hash": sha256_json(cfg),
                "snapshot_hash": None,
                "entity_map_hash": None,
                "relation_map_hash": None,
                "query_hash": None,
            },
            "config": cfg,
            "seed": None,
            "environment": {"os": platform(), "python": python_version()},
            "hardware": {
                "cpu": processor() or os.cpu_count(),
                "ram": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") if hasattr(os, "sysconf") else None,
            },
            "artifacts": {
                "hashes": {p.name: sha256_file(p) for p in out_dir.iterdir() if p.is_file()},
                "semantic_hashes": semantic_hashes,
            },
            "semantic_sha256": semantic_hashes["overall_semantic_sha256"],
            "access": {
                "state": "dev",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "actor_or_runner": "stage412_production",
            },
            "mode": summary["mode"],
            "scientific_certification": False,
        },
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--execute-approved-stage412", action="store_true")
    parser.add_argument("--ingested-at-real", default=None, type=str)
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.out_dir, production=args.execute_approved_stage412, ingested_at_real=args.ingested_at_real),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
