"""Isolated Stage 4.11 Adjudication runner (R4.1-R4.5).

Readiness mode (default) verifies C6 v2, pins Stage 4.9/4.10 inputs, performs fail-closed 1-1 join,
runs deterministic dry-run adjudication with Option 2 (primary) vs Option 1 (comparator), verifies
the M1-S417-003 provenance contract, and audits M1-S417-007 without writing Production tables.
Production mode (--execute-approved-stage411) writes Stage 4.11 artifacts only and stops strictly
before Stage 4.12 (no FactVersion, no kg_events, no Neo4j writes).
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from platform import platform, processor, python_version
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from temporal.evidence_time import parse_aware
from temporal.schema import ContractError
from temporal.snapshot import LOGICAL_FACT_ID_RULE_VERSION, compute_logical_fact_id

from . import role_scope
from .contracts import TABLE_SCHEMAS
from .entity_map_v2 import ENTITY_MAP_VERSION, canonical_key, entity_id_v2, is_generic_mention
from .hashing import get_git_info, sha256_file, sha256_json, sha256_text, stable_id, utc_now_iso
from .stage_4_10_exact_span_and_er import ground_claim_exact_span
from .stage_4_10_to_4_16_bridge import load_ontology_v2_rules
from .stage_4_10_to_4_18_prod import (
    NAMED_ATTESTATION_KEYWORDS,
    RULE_VERSION_ATTESTATION,
    RULE_VERSION_GUARDS,
    RULE_VERSION_Q7,
    RULE_VERSION_STAGE_NORM,
    apply_s410_structural_guards,
    atomic_vn_day_cutoff,
    claim_lineage,
    detect_named_attestation,
    normalize_developed_by_stage,
)
from .support_policy import REQUIRED_RELATIONS

Row = dict[str, Any]
ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ROOT / "outputs"
S46_QUEUE = OUTPUTS / "m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
BODY_DIR = OUTPUTS / "m1_s45_expansion_full_20261208/workspace"
S49_HANDOFF = OUTPUTS / "m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl"
S410_DIR = OUTPUTS / "m1_s410_production_20261213"
POLICY_V2_PATH = ROOT / "configs/c6_support_policy_v2.yaml"
ONTOLOGY_PATH = ROOT / "config/ontology.yaml"
ROLE_SCOPE_PATH = Path(__file__).with_name("role_scope.py")

PINNED_INPUT_SHA256 = {
    "s46_include_queue": "86ca04a3c416271958b10cdbd8adcfb2f5eb6aaf1588b10332e18b73a89af60f",
    "s49_verified_handoff": "eb06110e22758d1488d211ff1bb0fdf47af7a49abf3d3cd67cf96459979f930f",
    "s410_claims_temporal": "2b781ab406f4e93051cafafa9c4c9a5b9e90389329ee6af6c183d43968a8a984",
    "s410_evidence_time_provenance": "36d059cbd310b8788b7513b0e9fb8a687009f2913ece42e57834f159843da6c8",
    "s410_source_audit": "23a7c11b003e555572c77917599441b059ed90db6b21230b223447176b59271f",
    "role_scope_py": "b5c72b53a004807a16fde0899d0d6e7724a980e191de54ab52d599372611832c",
    "ontology_yaml": "51bb40fbaa29cc8ab76acd4e52787914bccf7c1eea703a9bce0ec171c5f1e9dd",
}

STAGE411_ENRICHED_SCHEMA = pa.schema([
    pa.field("schema_version", pa.string(), nullable=False),
    pa.field("decision_id", pa.string(), nullable=False),
    pa.field("claim_id", pa.string(), nullable=False),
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
    pa.field("entity_map_version", pa.string(), nullable=False),
    pa.field("logical_fact_id", pa.string(), nullable=False),
    pa.field("logical_fact_id_rule_version", pa.string(), nullable=False),
    pa.field("subject_id", pa.string(), nullable=False),
    pa.field("relation_id", pa.string(), nullable=False),
    pa.field("object_id", pa.string(), nullable=False),
    pa.field("option2_decision", pa.string(), nullable=False),
    pa.field("option1_decision", pa.string(), nullable=False),
    pa.field("option2_revision_candidate", pa.string(), nullable=True),
    pa.field("option1_revision_candidate", pa.string(), nullable=True),
    pa.field("role_scope_tier", pa.int64(), nullable=False),
    pa.field("role_scope_reason", pa.string(), nullable=False),
    pa.field("object_absent_in_quote", pa.bool_(), nullable=False),
    pa.field("silent_edit_gt_24h", pa.bool_(), nullable=False),
    pa.field("event_stage_raw", pa.string(), nullable=True),
    pa.field("event_stage_normalized", pa.string(), nullable=True),
    pa.field("has_explicit_named_attestation", pa.bool_(), nullable=False),
    pa.field("evidence_observed_at", pa.string(), nullable=True),
    pa.field("evidence_time_basis", pa.string(), nullable=False),
    pa.field("evidence_time_confidence", pa.float64(), nullable=True),
    pa.field("atomic_cutoff_utc", pa.string(), nullable=True),
    pa.field("evidence_span_start", pa.int64(), nullable=False),
    pa.field("evidence_span_end", pa.int64(), nullable=False),
    pa.field("evidence_text_hash", pa.string(), nullable=False),
    pa.field("valid_from", pa.string(), nullable=True),
    pa.field("valid_to", pa.string(), nullable=True),
    pa.field("valid_from_inferred", pa.bool_(), nullable=False),
    pa.field("assertion_status", pa.string(), nullable=False),
    pa.field("org_role", pa.string(), nullable=True),
    pa.field("role_qualifier", pa.string(), nullable=True),
    pa.field("tenure_cycle_id", pa.string(), nullable=True),
    pa.field("release_edition_key", pa.string(), nullable=True),
    pa.field("reason", pa.string(), nullable=False),
])


@dataclass(frozen=True)
class LoadedC6PolicyV2:
    policy_version: str
    amendment_id: str
    status: str
    policy_sha256: str
    approved_sources: frozenset[str]
    group_1_relations: frozenset[str]
    group_2_relations: frozenset[str]
    disallowed_group2_stages: frozenset[str]
    corroboration_policy: dict[str, Any]
    q7_version: str
    named_attestation_keywords: tuple[str, ...]
    raw: dict[str, Any]


def _require(ok: bool, msg: str) -> None:
    if not ok:
        raise ContractError(msg)


def _dump_json(path: Path, data: Any) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        fh.write("\n")


def load_c6_support_policy_v2(policy_path: Path | None = None) -> LoadedC6PolicyV2:
    """Load and strictly validate configs/c6_support_policy_v2.yaml (M1-S411-001)."""
    path = policy_path or POLICY_V2_PATH
    if not path.is_file():
        raise ContractError(f"Missing C6 v2 policy file: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ContractError("C6 v2 policy must be a YAML mapping")
    if data.get("policy_version") != "c6_support_policy_v2":
        raise ContractError(f"Expected policy_version='c6_support_policy_v2', got {data.get('policy_version')!r}")
    if data.get("status") != "APPROVED":
        raise ContractError(f"C6 v2 policy status must be APPROVED, got {data.get('status')!r}")
    amendment_id = str(data.get("amendment_id") or "").strip()
    if not amendment_id:
        raise ContractError("C6 v2 policy requires non-empty amendment_id")

    sources_raw = data.get("approved_stage46_sources")
    if not isinstance(sources_raw, list) or not sources_raw or any(not isinstance(s, str) or not s.strip() for s in sources_raw):
        raise ContractError("C6 v2 policy requires non-empty approved_stage46_sources list")

    g1 = data.get("group_1_relations")
    g2 = data.get("group_2_relations")
    if not isinstance(g1, dict) or not isinstance(g2, dict):
        raise ContractError("C6 v2 policy requires group_1_relations and group_2_relations mappings")
    g1_rels = frozenset(str(r).strip() for r in (g1.get("relations") or []) if str(r).strip())
    g2_rels = frozenset(str(r).strip() for r in (g2.get("relations") or []) if str(r).strip())
    if g1_rels & g2_rels:
        raise ContractError(f"Overlapping group_1/group_2 relations: {sorted(g1_rels & g2_rels)}")
    expected_rels = frozenset(REQUIRED_RELATIONS)
    if (g1_rels | g2_rels) != expected_rels:
        raise ContractError(
            f"C6 v2 relations mismatch: missing={sorted(expected_rels - (g1_rels | g2_rels))}, "
            f"extra={sorted((g1_rels | g2_rels) - expected_rels)}"
        )

    disallowed = frozenset(str(s).strip().upper() for s in (g2.get("disallowed_event_stages") or []) if str(s).strip())
    if not disallowed:
        raise ContractError("C6 v2 policy requires non-empty group_2_relations.disallowed_event_stages")

    corroboration = data.get("corroboration_policy")
    if not isinstance(corroboration, dict) or corroboration.get("emit_kg_event_on_corroboration") is not False:
        raise ContractError("C6 v2 policy requires corroboration_policy.emit_kg_event_on_corroboration=false")

    q7_cfg = data.get("q7_quote_classifier")
    q7_ver = str((q7_cfg or {}).get("version") or "").strip() if isinstance(q7_cfg, dict) else ""
    if not q7_ver:
        raise ContractError("C6 v2 policy requires q7_quote_classifier.version")

    att_kw = tuple(str(k).strip() for k in (g2.get("named_attestation_keywords") or []) if str(k).strip())
    if not att_kw:
        raise ContractError("C6 v2 policy requires non-empty named_attestation_keywords")
    if att_kw != NAMED_ATTESTATION_KEYWORDS:
        raise ContractError("C6 v2 policy named_attestation_keywords mismatch with named_attestation_v1")

    return LoadedC6PolicyV2(
        policy_version="c6_support_policy_v2",
        amendment_id=amendment_id,
        status="APPROVED",
        policy_sha256=sha256_json(data),
        approved_sources=frozenset(s.strip() for s in sources_raw),
        group_1_relations=g1_rels,
        group_2_relations=g2_rels,
        disallowed_group2_stages=disallowed,
        corroboration_policy=dict(corroboration),
        q7_version=q7_ver,
        named_attestation_keywords=att_kw,
        raw=dict(data),
    )


def join_stage49_stage410(
    *,
    s49_records: list[Row],
    claims_temporal_rows: list[Row],
    provenance_rows: list[Row],
    source_audit_rows: list[Row],
    body_by_variant_id: dict[str, str],
) -> tuple[list[Row], dict[str, int]]:
    """Fail-closed 1-1 join of Stage 4.9 semantics/provenance with Stage 4.10 temporal tables (M1-S411-002)."""
    temporal_by_cid = {str(r["claim_id"]): r for r in claims_temporal_rows}
    prov_by_cid = {str(r["claim_id"]): r for r in provenance_rows}
    _require(len(temporal_by_cid) == len(claims_temporal_rows), "Duplicate claim_id in claims_temporal")
    _require(len(prov_by_cid) == len(provenance_rows), "Duplicate claim_id in evidence_time_provenance")
    _require(set(temporal_by_cid) == set(prov_by_cid), "claims_temporal and evidence_time_provenance claim_id mismatch")

    src_by_svid = {str(r["source_version_id"]): r for r in source_audit_rows}
    _require(len(src_by_svid) == len(source_audit_rows), "Duplicate source_version_id in source_audit")

    joined: list[Row] = []
    seen_cids: set[str] = set()
    articles_with_claims = 0
    articles_without_claims = 0

    for rec in s49_records:
        aid = str(rec.get("body_variant_id") or "")
        body_sha = str(rec.get("body_text_sha256") or "")
        _require(bool(aid) and bool(body_sha), f"Malformed Stage 4.9 article record: {aid!r}")
        _require(aid in body_by_variant_id, f"Missing body text for {aid}")
        body_text = body_by_variant_id[aid]
        _require(sha256_text(body_text) == body_sha, f"body_text_sha256 mismatch on {aid}")
        claims_list = rec.get("claims")
        _require(isinstance(claims_list, list), f"Invalid claims list on {aid}")
        if not claims_list:
            articles_without_claims += 1
            continue
        articles_with_claims += 1

        for idx, claim in enumerate(claims_list):
            origin = claim_lineage(rec, idx, claim)
            cid = origin["claim_id"]
            _require(cid not in seen_cids, f"Duplicate claim_id in Stage 4.9 handoff: {cid}")
            seen_cids.add(cid)

            trow = temporal_by_cid.get(cid)
            prow = prov_by_cid.get(cid)
            _require(trow is not None and prow is not None, f"Missing Stage 4.10 row for {cid}")
            _require(str(trow["body_variant_id"]) == aid, f"body_variant_id mismatch on {cid}")
            _require(str(trow["body_sha256"]) == body_sha, f"body_sha256 mismatch on {cid}")
            _require(str(prow["body_sha256"]) == body_sha, f"provenance body_sha256 mismatch on {cid}")
            _require(str(trow["source_version_id"]) == str(prow["source_version_id"]), f"source_version_id mismatch on {cid}")
            _require(str(trow["retrieval_id"]) == str(prow["retrieval_id"]), f"retrieval_id mismatch on {cid}")
            _require(str(trow["provenance_id"]) == str(prow["winning_provenance_id"]), f"provenance_id mismatch on {cid}")

            svid = str(trow["source_version_id"] or "")
            srow = src_by_svid.get(svid)
            _require(srow is not None, f"Missing source_audit entry for source_version_id={svid} ({cid})")
            raw_blob_sha = str(srow.get("raw_blob_sha256") or "")
            _require(bool(raw_blob_sha), f"Missing raw_blob_sha256 in source_audit for {svid}")

            rel = str(claim.get("relation_id") or claim.get("relation") or "").strip()
            quote = str(claim.get("evidence_quote") or "")
            claim_for_span = dict(claim)
            claim_for_span["relation_id"] = rel
            grounded, span_err = ground_claim_exact_span(claim_for_span, body_text, body_sha)
            _require(grounded is not None and span_err is None, f"Exact span grounding failed for {cid}: {span_err}")
            assert grounded is not None
            span_start = int(grounded["evidence_span_start"])
            span_end = int(grounded["evidence_span_end"])
            ev_hash = str(grounded["evidence_text_hash"])
            _require(
                0 <= span_start < span_end <= len(body_text) and body_text[span_start:span_end] == quote,
                f"Grounded span slice mismatch on {cid}",
            )
            if origin["extractor_version"] == "manual_review_a1_v1":
                _require(
                    claim.get("evidence_span_start") == span_start and claim.get("evidence_span_end") == span_end,
                    f"Manual span offset mismatch on {cid}",
                )

            clock = srow.get("clock") or {}
            joined.append({
                "claim_id": cid,
                "body_variant_id": aid,
                "source_id": str(srow["source_id"]),
                "source_url": str(trow.get("source_url") or srow.get("source_url") or ""),
                "source_version_id": svid,
                "retrieval_id": str(trow["retrieval_id"]),
                "winning_provenance_id": str(prow["winning_provenance_id"]),
                "raw_blob_sha256": raw_blob_sha,
                "body_sha256": body_sha,
                "extractor_version": origin["extractor_version"],
                "cache_key": origin["cache_key"],
                "manual_decision_id": origin["decision_id"],
                "subject": str(claim.get("subject") or "").strip(),
                "object": str(claim.get("object") or "").strip(),
                "relation_id": rel,
                "attributes": dict(claim.get("attributes") or {}),
                "evidence_quote": quote,
                "evidence_span_start": span_start,
                "evidence_span_end": span_end,
                "evidence_text_hash": ev_hash,
                "assertion_status": str(trow["assertion_status"]),
                "temporal_eligible": bool(trow["temporal_eligible"]),
                "evidence_observed_at": trow.get("evidence_observed_at"),
                "evidence_time_basis": str(trow["evidence_time_basis"]),
                "evidence_time_confidence": trow.get("evidence_time_confidence"),
                "temporal_reason_code": str(trow["temporal_reason_code"]),
                "valid_from": trow.get("valid_from"),
                "valid_to": trow.get("valid_to"),
                "valid_from_inferred": bool(trow.get("valid_from_inferred", False)),
                "silent_edit_gt_24h": bool(clock.get("silent_edit_gt_24h", False)),
                "publisher_parser": clock.get("publisher_parser"),
                "temporal_row": trow,
            })

    _require(seen_cids == set(temporal_by_cid), f"Stage 4.9/4.10 claim set mismatch: {len(seen_cids)} vs {len(temporal_by_cid)}")
    return joined, {
        "articles_total": len(s49_records),
        "articles_with_claims": articles_with_claims,
        "articles_without_claims": articles_without_claims,
        "claims_joined": len(joined),
    }


def adjudicate_claims_stage411(
    joined_claims: list[Row],
    *,
    policy: LoadedC6PolicyV2,
    ontology_rules: dict[str, Any],
    evaluated_at_real: str,
) -> dict[str, Any]:
    """Deterministic Stage 4.11 adjudication (C6 v2 + Q7 + role_scope_local_v3 + Option 1 comparator)."""
    pre_guard_blocked: dict[str, str] = {}
    struct_inputs: list[Row] = []
    completed_releases_by_article: dict[str, set[tuple[str, str]]] = defaultdict(set)
    resolved_entities: dict[str, tuple[str, str]] = {}

    for c in joined_claims:
        cid = c["claim_id"]
        rel = c["relation_id"]
        if c["source_id"] not in policy.approved_sources:
            pre_guard_blocked[cid] = "UNAPPROVED_SOURCE_ID"
            continue
        if rel not in policy.group_1_relations and rel not in policy.group_2_relations:
            pre_guard_blocked[cid] = "BLOCKED_UNKNOWN_RELATION"
            continue
        if is_generic_mention(c["subject"]) or is_generic_mention(c["object"]):
            pre_guard_blocked[cid] = "GENERIC_MENTION_EXCLUDED"
            continue
        s_key = canonical_key(c["subject"])
        o_key = canonical_key(c["object"])
        if not s_key or not o_key or s_key == o_key:
            pre_guard_blocked[cid] = "SELF_LOOP_OR_EMPTY_ENTITY"
            continue
        s_id = entity_id_v2(s_key)
        o_id = entity_id_v2(o_key)
        resolved_entities[cid] = (s_id, o_id)
        attrs = c["attributes"]
        raw_stage = attrs.get("event_stage")
        if c["assertion_status"] == "ASSERTED":
            if rel == "released_by" and str(raw_stage or "").upper() == "COMPLETED":
                completed_releases_by_article[c["body_variant_id"]].add((s_id, o_id))
            struct_inputs.append({
                "claim_id": cid,
                "article_id": c["body_variant_id"],
                "subject_id": s_id,
                "relation": rel,
                "object_id": o_id,
            })

    _kept_struct, struct_quar = apply_s410_structural_guards(struct_inputs)
    for q in struct_quar:
        pre_guard_blocked[str(q["claim_id"])] = str(q["guard_reason"])

    ordered = sorted(joined_claims, key=lambda r: (str(r.get("evidence_observed_at") or "9999"), r["claim_id"]))

    adjudication_decisions: list[Row] = []
    enriched_rows: list[Row] = []
    non_asserted_claims: list[Row] = []
    pending_review_claims: list[Row] = []

    opt2_active_lfids: set[str] = set()
    opt1_active_lfids: set[str] = set()
    counts_opt2: Counter[str] = Counter()
    counts_opt1: Counter[str] = Counter()
    role_scope_counts: Counter[str] = Counter()

    for c in ordered:
        cid = c["claim_id"]
        rel = c["relation_id"]
        attrs = c["attributes"]
        s_id, o_id = resolved_entities.get(cid, ("", ""))
        raw_stage = str(attrs["event_stage"]) if attrs.get("event_stage") is not None else None
        org_role = str(attrs["org_role"]) if attrs.get("org_role") is not None else None
        role_qualifier = str(attrs["role_qualifier"]) if attrs.get("role_qualifier") is not None else None
        tenure_cycle_id = str(attrs["tenure_cycle_id"]) if attrs.get("tenure_cycle_id") is not None else None
        release_edition_key = str(attrs["release_edition_key"]) if attrs.get("release_edition_key") is not None else None

        has_rel_comp = (s_id, o_id) in completed_releases_by_article[c["body_variant_id"]] if s_id and o_id else False
        stage_norm, _stage_ver, _stage_reason = normalize_developed_by_stage(
            rel, raw_stage, c["evidence_quote"], has_rel_comp
        )
        has_attest = detect_named_attestation(c["evidence_quote"])
        obs_dt = parse_aware(c["evidence_observed_at"]) if c.get("evidence_observed_at") else None
        atomic_cutoff = atomic_vn_day_cutoff(obs_dt) if obs_dt is not None else None

        lfid = (
            compute_logical_fact_id(
                s_id,
                rel,
                o_id,
                ontology_rules=dict(ontology_rules),
                key_attributes=attrs,
                rule_version=LOGICAL_FACT_ID_RULE_VERSION,
            )
            if s_id and o_id
            else ""
        )

        rs_tier = 0
        rs_reason = "NOT_APPLICABLE"
        obj_absent = False
        rs_opt2_gate = "CONTINUE_C6"
        if rel in role_scope.RELATIONS:
            rs = role_scope.screen(
                {
                    "claim_id": cid,
                    "relation_id": rel,
                    "subject": c["subject"],
                    "object": c["object"],
                    "evidence_quote": c["evidence_quote"],
                    "attributes": attrs,
                },
                c["temporal_row"],
            )
            rs_tier = int(rs["tier"])
            rs_reason = str(rs["reason"])
            obj_absent = bool(rs["object_absent_in_quote"])
            rs_opt2_gate = str(rs["option2_role_gate"])
            role_scope_counts[f"{rel}|tier{rs_tier}|{rs_reason}"] += 1

        guard_reason = pre_guard_blocked.get(cid)
        opt2_rev_cand: str | None = None
        opt1_rev_cand: str | None = None

        if guard_reason is not None:
            opt2_dec = "QUARANTINED"
            opt1_dec = "QUARANTINED"
            rule_id = RULE_VERSION_GUARDS
            reason = guard_reason
        elif not c["temporal_eligible"]:
            opt2_dec = "BLOCKED_TEMPORAL_UNVERIFIED"
            opt1_dec = "BLOCKED_TEMPORAL_UNVERIFIED"
            rule_id = "stage410_temporal_gate"
            reason = c["temporal_reason_code"]
        elif c["assertion_status"] == "NEGATED":
            opt2_dec = "NON_ASSERTED_NEGATED"
            opt1_dec = "NON_ASSERTED_NEGATED"
            rule_id = RULE_VERSION_Q7
            reason = "Q7_NEGATED_PRESERVED_NO_AUTO_RETRACT"
            non_asserted_claims.append({
                "claim_id": cid,
                "body_variant_id": c["body_variant_id"],
                "source_id": c["source_id"],
                "extractor_version": c["extractor_version"],
                "cache_key": c["cache_key"],
                "manual_decision_id": c["manual_decision_id"],
                "logical_fact_id": lfid,
                "subject": c["subject"],
                "object": c["object"],
                "subject_id": s_id,
                "relation_id": rel,
                "object_id": o_id,
                "assertion_status": "NEGATED",
                "evidence_observed_at": c["evidence_observed_at"],
                "winning_provenance_id": c["winning_provenance_id"],
                "source_version_id": c["source_version_id"],
                "raw_blob_sha256": c["raw_blob_sha256"],
                "evidence_span_start": int(c["evidence_span_start"]),
                "evidence_span_end": int(c["evidence_span_end"]),
                "evidence_text_hash": c["evidence_text_hash"],
                "evidence_quote": c["evidence_quote"],
                "reason_code": reason,
            })
        elif c["assertion_status"] != "ASSERTED":
            opt2_dec = f"NON_ASSERTED_{c['assertion_status']}"
            opt1_dec = opt2_dec
            rule_id = RULE_VERSION_Q7
            reason = f"Q7_{c['assertion_status']}_PRESERVED"
            non_asserted_claims.append({
                "claim_id": cid,
                "body_variant_id": c["body_variant_id"],
                "source_id": c["source_id"],
                "extractor_version": c["extractor_version"],
                "cache_key": c["cache_key"],
                "manual_decision_id": c["manual_decision_id"],
                "logical_fact_id": lfid,
                "subject": c["subject"],
                "object": c["object"],
                "subject_id": s_id,
                "relation_id": rel,
                "object_id": o_id,
                "assertion_status": c["assertion_status"],
                "evidence_observed_at": c["evidence_observed_at"],
                "winning_provenance_id": c["winning_provenance_id"],
                "source_version_id": c["source_version_id"],
                "raw_blob_sha256": c["raw_blob_sha256"],
                "evidence_span_start": int(c["evidence_span_start"]),
                "evidence_span_end": int(c["evidence_span_end"]),
                "evidence_text_hash": c["evidence_text_hash"],
                "evidence_quote": c["evidence_quote"],
                "reason_code": reason,
            })
        elif rel in policy.group_2_relations and str(stage_norm or "").upper() in policy.disallowed_group2_stages:
            opt2_dec = "BLOCKED_GROUP2_DISALLOWED_STAGE"
            opt1_dec = "BLOCKED_GROUP2_DISALLOWED_STAGE"
            rule_id = policy.policy_version
            reason = f"DISALLOWED_GROUP2_STAGE:{stage_norm}"
        else:
            # Eligible ASSERTED claim -> evaluate Option 1 (no role gate) and Option 2 (D12/D14 role gate)
            opt1_dec = "POLICY_AUTO_ACCEPT"
            if lfid not in opt1_active_lfids:
                opt1_active_lfids.add(lfid)
                opt1_rev_cand = "FIRST_ASSERTION"
            else:
                opt1_rev_cand = "CORROBORATION"

            if rs_opt2_gate == "PENDING_REVIEW":
                opt2_dec = "PENDING_REVIEW"
                rule_id = f"{role_scope.VERSION}:tier{rs_tier}"
                reason = rs_reason
                pending_review_claims.append({
                    "claim_id": cid,
                    "body_variant_id": c["body_variant_id"],
                    "source_id": c["source_id"],
                    "extractor_version": c["extractor_version"],
                    "cache_key": c["cache_key"],
                    "manual_decision_id": c["manual_decision_id"],
                    "logical_fact_id": lfid,
                    "subject": c["subject"],
                    "object": c["object"],
                    "subject_id": s_id,
                    "relation_id": rel,
                    "object_id": o_id,
                    "role_scope_tier": rs_tier,
                    "role_scope_reason": rs_reason,
                    "tenure_cycle_id": tenure_cycle_id,
                    "evidence_observed_at": c["evidence_observed_at"],
                    "winning_provenance_id": c["winning_provenance_id"],
                    "source_version_id": c["source_version_id"],
                    "raw_blob_sha256": c["raw_blob_sha256"],
                    "evidence_span_start": int(c["evidence_span_start"]),
                    "evidence_span_end": int(c["evidence_span_end"]),
                    "evidence_text_hash": c["evidence_text_hash"],
                    "evidence_quote": c["evidence_quote"],
                })
            else:
                opt2_dec = "POLICY_AUTO_ACCEPT"
                rule_id = f"{policy.policy_version}:{policy.policy_sha256[:12]}"
                if lfid not in opt2_active_lfids:
                    opt2_active_lfids.add(lfid)
                    opt2_rev_cand = "FIRST_ASSERTION"
                    reason = "POLICY_AUTO_ACCEPT_FIRST_ASSERTION"
                else:
                    opt2_rev_cand = "CORROBORATION"
                    reason = "POLICY_AUTO_ACCEPT_CORROBORATION"

        counts_opt2[opt2_dec] += 1
        counts_opt1[opt1_dec] += 1

        dec_id = stable_id("adj411", {"claim_id": cid, "decision_type": opt2_dec, "rule_id": rule_id, "reason": reason})
        adjudication_decisions.append({
            "schema_version": "2.0.0",
            "decision_id": dec_id,
            "claim_id": cid,
            "fact_version_id": "",
            "decision_type": opt2_dec,
            "rule_id": rule_id,
            "decider": f"{policy.policy_version}+{role_scope.VERSION}",
            "evaluated_at_real": evaluated_at_real,
            "reason": reason,
        })
        enriched_rows.append({
            "schema_version": "2.0.0",
            "decision_id": dec_id,
            "claim_id": cid,
            "body_variant_id": c["body_variant_id"],
            "source_id": c["source_id"],
            "source_url": c["source_url"],
            "winning_provenance_id": c["winning_provenance_id"],
            "source_version_id": c["source_version_id"],
            "retrieval_id": c["retrieval_id"],
            "raw_blob_sha256": c["raw_blob_sha256"],
            "body_sha256": c["body_sha256"],
            "extractor_version": c["extractor_version"],
            "cache_key": c["cache_key"],
            "manual_decision_id": c["manual_decision_id"],
            "entity_map_version": ENTITY_MAP_VERSION,
            "logical_fact_id": lfid,
            "logical_fact_id_rule_version": LOGICAL_FACT_ID_RULE_VERSION,
            "subject_id": s_id,
            "relation_id": rel,
            "object_id": o_id,
            "option2_decision": opt2_dec,
            "option1_decision": opt1_dec,
            "option2_revision_candidate": opt2_rev_cand,
            "option1_revision_candidate": opt1_rev_cand,
            "role_scope_tier": rs_tier,
            "role_scope_reason": rs_reason,
            "object_absent_in_quote": obj_absent,
            "silent_edit_gt_24h": c["silent_edit_gt_24h"],
            "event_stage_raw": raw_stage,
            "event_stage_normalized": stage_norm,
            "has_explicit_named_attestation": has_attest,
            "evidence_observed_at": c["evidence_observed_at"],
            "evidence_time_basis": c["evidence_time_basis"],
            "evidence_time_confidence": c["evidence_time_confidence"],
            "atomic_cutoff_utc": atomic_cutoff,
            "evidence_span_start": c["evidence_span_start"],
            "evidence_span_end": c["evidence_span_end"],
            "evidence_text_hash": c["evidence_text_hash"],
            "valid_from": c["valid_from"],
            "valid_to": c["valid_to"],
            "valid_from_inferred": c["valid_from_inferred"],
            "assertion_status": c["assertion_status"],
            "org_role": org_role,
            "role_qualifier": role_qualifier,
            "tenure_cycle_id": tenure_cycle_id,
            "release_edition_key": release_edition_key,
            "reason": reason,
        })

    return {
        "adjudication_decisions": adjudication_decisions,
        "enriched_rows": enriched_rows,
        "non_asserted_claims": non_asserted_claims,
        "pending_review_claims": pending_review_claims,
        "counts_option2": dict(counts_opt2),
        "counts_option1": dict(counts_opt1),
        "option2_unique_lfids": len(opt2_active_lfids),
        "option1_unique_lfids": len(opt1_active_lfids),
        "role_scope_counts": dict(role_scope_counts),
    }


def check_provenance_contract_m1_s417_003(enriched_rows: list[Row]) -> dict[str, Any]:
    """Verify every row preserves real Stage 4.10 HTML raw_blob_sha256 and source_version_id."""
    bad_raw_blob = 0
    bad_svid = 0
    bad_prov = 0
    manual_with_decision = 0
    v5_with_cache = 0
    for r in enriched_rows:
        if not r.get("raw_blob_sha256") or r["raw_blob_sha256"] == r.get("evidence_text_hash"):
            bad_raw_blob += 1
        if not r.get("source_version_id") or r["source_version_id"] == r.get("source_id"):
            bad_svid += 1
        if not r.get("winning_provenance_id") or str(r["winning_provenance_id"]).startswith("prov__"):
            bad_prov += 1
        if r.get("extractor_version") == "manual_review_a1_v1" and r.get("manual_decision_id"):
            manual_with_decision += 1
        elif r.get("extractor_version") == "gemini_35_flash_lite_prompt_v5" and r.get("cache_key"):
            v5_with_cache += 1
    ok = bad_raw_blob == 0 and bad_svid == 0 and bad_prov == 0
    return {
        "status": "PASS" if ok else "FAIL",
        "rows_checked": len(enriched_rows),
        "raw_blob_equals_quote_hash_or_missing": bad_raw_blob,
        "source_version_id_equals_source_id_or_missing": bad_svid,
        "synthetic_or_missing_provenance_id": bad_prov,
        "manual_claims_with_decision_id": manual_with_decision,
        "v5_claims_with_cache_key": v5_with_cache,
    }


def audit_ceo_cutoff_boundary_m1_s417_007(joined_claims: list[Row]) -> dict[str, Any]:
    """Audit M1-S417-007: is_CEO_of with valid_from=None at obs < cutoff vs obs == cutoff."""
    total_ceo = 0
    null_vf = 0
    lt_cutoff = 0
    eq_cutoff = 0
    gt_cutoff = 0
    eq_examples: list[str] = []
    for c in joined_claims:
        if c["relation_id"] != "is_CEO_of":
            continue
        total_ceo += 1
        if c.get("valid_from") is not None:
            continue
        null_vf += 1
        obs_dt = parse_aware(c["evidence_observed_at"]) if c.get("evidence_observed_at") else None
        if obs_dt is None:
            continue
        cutoff_dt = parse_aware(atomic_vn_day_cutoff(obs_dt))
        assert cutoff_dt is not None
        if obs_dt < cutoff_dt:
            lt_cutoff += 1
        elif obs_dt == cutoff_dt:
            eq_cutoff += 1
            eq_examples.append(c["claim_id"])
        else:
            gt_cutoff += 1
    return {
        "finding_id": "M1-S417-007",
        "is_CEO_of_total": total_ceo,
        "valid_from_null_count": null_vf,
        "obs_strictly_less_than_atomic_vn_cutoff": lt_cutoff,
        "obs_equal_to_atomic_vn_cutoff": eq_cutoff,
        "obs_greater_than_atomic_vn_cutoff": gt_cutoff,
        "eq_cutoff_claim_ids": eq_examples,
        "discrepancy_note": (
            "src/temporal/snapshot.py:720 excludes valid_from=None when evidence_observed_at < cutoff; "
            "src/kg_pipeline/stage_4_10_to_4_18_prod.py:762 excludes when evidence_observed_at <= cutoff. "
            "Must be reconciled before Stage 4.17 Production."
        ),
    }


def check_span_and_schema_contract(result: dict[str, Any]) -> dict[str, Any]:
    """Validate explicit STAGE411_ENRICHED_SCHEMA and non-null span contract (M1-S411-PROD-001/002)."""
    table = pa.Table.from_pylist(result["enriched_rows"], schema=STAGE411_ENRICHED_SCHEMA)
    actual_sig = [(f.name, str(f.type), f.nullable) for f in table.schema]
    expected_sig = [(f.name, str(f.type), f.nullable) for f in STAGE411_ENRICHED_SCHEMA]
    pa_null_columns = [f.name for f in table.schema if pa.types.is_null(f.type)]

    bad_spans = 0
    for r in result["enriched_rows"]:
        start, end = r.get("evidence_span_start"), r.get("evidence_span_end")
        if type(start) is not int or type(end) is not int or start < 0 or end <= start:
            bad_spans += 1
    for group_key in ("non_asserted_claims", "pending_review_claims"):
        for r in result[group_key]:
            start, end = r.get("evidence_span_start"), r.get("evidence_span_end")
            quote = r.get("evidence_quote")
            if type(start) is not int or type(end) is not int or start < 0 or end <= start or not quote:
                bad_spans += 1

    schema_match = actual_sig == expected_sig
    ok = schema_match and not pa_null_columns and bad_spans == 0
    return {
        "status": "PASS" if ok else "FAIL",
        "enriched_rows_checked": len(result["enriched_rows"]),
        "non_asserted_checked": len(result["non_asserted_claims"]),
        "pending_review_checked": len(result["pending_review_claims"]),
        "null_or_invalid_spans": bad_spans,
        "pa_null_columns": pa_null_columns,
        "schema_exact_match": schema_match,
    }


def compute_stage411_semantic_hashes(result: dict[str, Any]) -> dict[str, str]:
    """Compute wall-clock-independent semantic SHA-256 hashes for INV-04 replay verification (M1-S411-PROD-003)."""
    dec_semantic = [
        {k: v for k, v in row.items() if k != "evaluated_at_real"} for row in result["adjudication_decisions"]
    ]
    hashes = {
        "adjudication_decisions_semantic_sha256": sha256_json(dec_semantic),
        "enriched_rows_sha256": sha256_json(result["enriched_rows"]),
        "non_asserted_claims_sha256": sha256_json(result["non_asserted_claims"]),
        "pending_review_claims_sha256": sha256_json(result["pending_review_claims"]),
    }
    hashes["overall_semantic_sha256"] = sha256_json(hashes)
    return hashes


def verify_stage411_outputs(out_dir: Path, *, expected_claims: int) -> dict[str, Any]:
    """Read back and verify isolated Stage 4.11 outputs; fail closed on schema or stage leakage."""
    _require(not (out_dir / "fact_versions.parquet").exists(), "Stage 4.11 must NOT write fact_versions.parquet")
    _require(not (out_dir / "kg_events.parquet").exists(), "Stage 4.11 must NOT write kg_events.parquet")

    dec_path = out_dir / "adjudication_decisions.parquet"
    enr_path = out_dir / "stage411_claim_adjudication_enriched.parquet"
    non_ass_path = out_dir / "non_asserted_claims.jsonl"
    pend_path = out_dir / "pending_review_claims.jsonl"
    _require(dec_path.is_file() and enr_path.is_file(), "Missing Stage 4.11 Parquet outputs")
    _require(non_ass_path.is_file() and pend_path.is_file(), "Missing Stage 4.11 JSONL outputs")

    actual_sc = pq.read_schema(dec_path)
    expected_sc = TABLE_SCHEMAS["adjudication_decisions"]
    actual_sig = [(f.name, str(f.type)) for f in actual_sc]
    expected_sig = [(f.name, str(f.type)) for f in expected_sc]
    _require(actual_sig == expected_sig, f"adjudication_decisions schema mismatch: {actual_sig} != {expected_sig}")

    enr_sc = pq.read_schema(enr_path)
    enr_sig = [(f.name, str(f.type), f.nullable) for f in enr_sc]
    expected_enr_sig = [(f.name, str(f.type), f.nullable) for f in STAGE411_ENRICHED_SCHEMA]
    _require(enr_sig == expected_enr_sig, f"stage411_claim_adjudication_enriched schema mismatch: {enr_sig} != {expected_enr_sig}")
    _require(not any(pa.types.is_null(f.type) for f in enr_sc), "stage411_claim_adjudication_enriched contains pa.null() column")

    dec_rows = pq.read_table(dec_path).to_pylist()
    enr_rows = pq.read_table(enr_path).to_pylist()
    non_ass_rows = [json.loads(line) for line in non_ass_path.read_bytes().splitlines() if line.strip()]
    pend_rows = [json.loads(line) for line in pend_path.read_bytes().splitlines() if line.strip()]
    _require(len(dec_rows) == expected_claims == len(enr_rows), f"Row count mismatch: {len(dec_rows)} vs {expected_claims}")
    _require(len({r["claim_id"] for r in dec_rows}) == expected_claims, "Duplicate claim_id in adjudication_decisions")
    _require({r["claim_id"] for r in dec_rows} == {r["claim_id"] for r in enr_rows}, "claim_id set mismatch")

    prov_check = check_provenance_contract_m1_s417_003(enr_rows)
    _require(prov_check["status"] == "PASS", f"M1-S417-003 provenance check failed: {prov_check}")
    span_schema_check = check_span_and_schema_contract({
        "enriched_rows": enr_rows,
        "non_asserted_claims": non_ass_rows,
        "pending_review_claims": pend_rows,
    })
    _require(span_schema_check["status"] == "PASS", f"Span/schema contract check failed: {span_schema_check}")
    return {
        "status": "PASS",
        "decisions_verified": len(dec_rows),
        "enriched_verified": len(enr_rows),
        "provenance_contract": prov_check,
        "span_and_schema_contract": span_schema_check,
    }


def write_stage411_artifacts(
    out_dir: Path,
    *,
    result: dict[str, Any],
    expected_claims: int,
) -> dict[str, Any]:
    """Write Stage 4.11 Production Parquet/JSONL tables only (stops strictly before Stage 4.12)."""
    pq.write_table(
        pa.Table.from_pylist(result["adjudication_decisions"], schema=TABLE_SCHEMAS["adjudication_decisions"]),
        out_dir / "adjudication_decisions.parquet",
    )
    pq.write_table(
        pa.Table.from_pylist(result["enriched_rows"], schema=STAGE411_ENRICHED_SCHEMA),
        out_dir / "stage411_claim_adjudication_enriched.parquet",
    )
    (out_dir / "non_asserted_claims.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in result["non_asserted_claims"]),
        encoding="utf-8",
    )
    (out_dir / "pending_review_claims.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in result["pending_review_claims"]),
        encoding="utf-8",
    )
    return verify_stage411_outputs(out_dir, expected_claims=expected_claims)


def run(out_dir: Path, *, production: bool = False, evaluated_at_real: str | None = None) -> Row:
    if out_dir.exists():
        raise FileExistsError(out_dir)

    pinned_paths = {
        "s46_include_queue": S46_QUEUE,
        "s49_verified_handoff": S49_HANDOFF,
        "s410_claims_temporal": S410_DIR / "claims_temporal.parquet",
        "s410_evidence_time_provenance": S410_DIR / "evidence_time_provenance.parquet",
        "s410_source_audit": S410_DIR / "source_audit.json",
        "role_scope_py": ROLE_SCOPE_PATH,
        "ontology_yaml": ONTOLOGY_PATH,
    }
    input_hashes: dict[str, str] = {}
    for key, path in pinned_paths.items():
        actual = sha256_file(path)
        _require(actual == PINNED_INPUT_SHA256[key], f"Pinned SHA-256 mismatch for {key}: {actual}")
        input_hashes[key] = actual

    policy = load_c6_support_policy_v2(POLICY_V2_PATH)
    input_hashes["c6_support_policy_v2"] = sha256_file(POLICY_V2_PATH)
    ontology_rules = load_ontology_v2_rules(ONTOLOGY_PATH)

    s46_records = [json.loads(line) for line in S46_QUEUE.read_bytes().splitlines() if line.strip()]
    queue_by_aid = {str(r["body_variant_id"]): r for r in s46_records}
    _require(len(queue_by_aid) == len(s46_records) == 3126, f"Unexpected Stage 4.6 queue size: {len(queue_by_aid)}")

    s49_records = [json.loads(line) for line in S49_HANDOFF.read_bytes().splitlines() if line.strip()]
    _require(
        set(queue_by_aid) == {str(r["body_variant_id"]) for r in s49_records},
        "Stage 4.6 queue and Stage 4.9 handoff body_variant_id mismatch",
    )
    body_by_variant_id: dict[str, str] = {}
    for aid in sorted(queue_by_aid):
        q = queue_by_aid[aid]
        body_path = BODY_DIR / str(q["body_file"])
        _require(body_path.is_file(), f"Missing body file for {aid}: {body_path}")
        body_text = body_path.read_text(encoding="utf-8")
        _require(sha256_text(body_text) == str(q["body_text_sha256"]), f"Body SHA-256 mismatch for {aid}")
        body_by_variant_id[aid] = body_text

    claims_temporal_rows = pq.read_table(S410_DIR / "claims_temporal.parquet").to_pylist()
    provenance_rows = pq.read_table(S410_DIR / "evidence_time_provenance.parquet").to_pylist()
    source_audit_rows = json.loads((S410_DIR / "source_audit.json").read_bytes())

    joined, join_stats = join_stage49_stage410(
        s49_records=s49_records,
        claims_temporal_rows=claims_temporal_rows,
        provenance_rows=provenance_rows,
        source_audit_rows=source_audit_rows,
        body_by_variant_id=body_by_variant_id,
    )
    eval_ts = evaluated_at_real or utc_now_iso()
    result = adjudicate_claims_stage411(
        joined,
        policy=policy,
        ontology_rules=ontology_rules,
        evaluated_at_real=eval_ts,
    )
    prov_check = check_provenance_contract_m1_s417_003(result["enriched_rows"])
    _require(prov_check["status"] == "PASS", f"M1-S417-003 provenance check failed: {prov_check}")
    span_schema_check = check_span_and_schema_contract(result)
    _require(span_schema_check["status"] == "PASS", f"Span/schema contract check failed: {span_schema_check}")
    semantic_hashes = compute_stage411_semantic_hashes(result)
    ceo_boundary = audit_ceo_cutoff_boundary_m1_s417_007(joined)

    out_dir.mkdir(parents=True, exist_ok=False)
    summary: Row = {
        "stage": "4.11",
        "mode": "production" if production else "readiness",
        "policy_version": policy.policy_version,
        "policy_sha256": policy.policy_sha256,
        "role_scope_version": role_scope.VERSION,
        "join_stats": join_stats,
        "counts_option2_primary": result["counts_option2"],
        "counts_option1_comparator": result["counts_option1"],
        "option2_unique_lfids": result["option2_unique_lfids"],
        "option1_unique_lfids": result["option1_unique_lfids"],
        "non_asserted_preserved_count": len(result["non_asserted_claims"]),
        "pending_review_role_scope_count": len(result["pending_review_claims"]),
        "role_scope_breakdown": result["role_scope_counts"],
        "provenance_contract_m1_s417_003": prov_check,
        "span_and_schema_contract": span_schema_check,
        "semantic_hashes": semantic_hashes,
        "boundary_audit_m1_s417_007": ceo_boundary,
    }
    _dump_json(out_dir / "provenance_contract_check.json", prov_check)
    _dump_json(out_dir / "span_and_schema_contract_check.json", span_schema_check)
    _dump_json(out_dir / "boundary_audit_m1_s417_007.json", ceo_boundary)

    if production:
        summary["verification"] = write_stage411_artifacts(
            out_dir, result=result, expected_claims=join_stats["claims_joined"]
        )

    _dump_json(out_dir / "summary.json", summary)
    commit, dirty = get_git_info(ROOT)
    cfg = {
        "policy_version": policy.policy_version,
        "policy_sha256": policy.policy_sha256,
        "role_scope_version": role_scope.VERSION,
        "entity_map_version": ENTITY_MAP_VERSION,
        "logical_fact_id_rule_version": LOGICAL_FACT_ID_RULE_VERSION,
        "rule_versions": {
            "q7": RULE_VERSION_Q7,
            "stage_norm": RULE_VERSION_STAGE_NORM,
            "guards": RULE_VERSION_GUARDS,
            "attestation": RULE_VERSION_ATTESTATION,
        },
        "code": {
            p.name: sha256_file(p)
            for p in (
                Path(__file__),
                ROLE_SCOPE_PATH,
                Path(__file__).with_name("stage_4_10_exact_span_and_er.py"),
                Path(__file__).with_name("stage_4_10_to_4_18_prod.py"),
                Path(__file__).with_name("entity_map_v2.py"),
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
                "actor_or_runner": "stage411_production",
            },
            "mode": summary["mode"],
            "scientific_certification": False,
        },
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--execute-approved-stage411", action="store_true")
    parser.add_argument("--evaluated-at-real", default=None, type=str)
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.out_dir, production=args.execute_approved_stage411, evaluated_at_real=args.evaluated_at_real),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
