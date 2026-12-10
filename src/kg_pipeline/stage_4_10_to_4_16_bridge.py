"""Stage 4.10 -> 4.16 bridge connecting Stage 4.9 Ontology 2.0 claims to FactVersion & Snapshot builders.

Development-mode / offline bridge that strictly reuses the repository's verified kernels:
- `stage_4_10_exact_span_and_er.ground_claim_exact_span` (exact UTF-8 slice hash; prevents ACC-V2-002)
- `entity_map_v2` (deterministic mention-only canonical keys & IDs; satisfies INV-02)
- `temporal.schema` (`FactVersion`, `EntityMappingVersion`)
- `temporal.snapshot` (`compute_logical_fact_id`, `build_snapshot_edges_and_support`, `create_snapshot_manifest`)
- `kg_pipeline.parity.verify_snapshot_set_parity`
"""

from __future__ import annotations

import collections
import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

from kg_pipeline.entity_map_v2 import (
    ENTITY_MAP_VERSION,
    canonical_key,
    entity_id_v2,
    is_generic_mention,
)
from kg_pipeline.parity import verify_snapshot_set_parity
from kg_pipeline.stage_4_10_exact_span_and_er import (
    CALENDAR_SCHEDULES,
    ground_claim_exact_span,
)
from temporal.schema import EntityMappingVersion, FactVersion
from temporal.snapshot import (
    LOGICAL_FACT_ID_RULE_VERSION,
    build_snapshot_edges_and_support,
    compute_entity_mapping_hash,
    compute_logical_fact_id,
    create_snapshot_manifest,
)

_VN = timezone(timedelta(hours=7))


def parse_observed_at_utc(value: str) -> datetime:
    """Parse YYYY-MM-DD (in Asia/Ho_Chi_Minh +07:00) or timezone-aware ISO timestamp into UTC."""
    text = (value or "").strip()
    if not text:
        raise ValueError("Missing evidence_observed_at timestamp")
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        y, m, d = (int(part) for part in text.split("-"))
        return datetime(y, m, d, 0, 0, 0, tzinfo=_VN).astimezone(timezone.utc)
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"Timestamp must include explicit timezone: {value!r}")
    return dt.astimezone(timezone.utc)


def cutoff_end_of_day_utc(day: str) -> datetime:
    """Convert YYYY-MM-DD calendar cutoff day to 23:59:59+07:00 in UTC."""
    text = (day or "").strip()[:10]
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        raise ValueError(f"Invalid cutoff day (expected YYYY-MM-DD): {day!r}")
    y, m, d = (int(part) for part in text.split("-"))
    return datetime(y, m, d, 23, 59, 59, tzinfo=_VN).astimezone(timezone.utc)


def load_ontology_v2_rules(ontology_path: Path) -> dict[str, Any]:
    """Load Ontology 2.0 relation rules from config/ontology.yaml."""
    data = yaml.safe_load(ontology_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("relations"), dict):
        raise ValueError(f"Invalid ontology YAML structure: {ontology_path}")
    return dict(data["relations"])


def validate_claim_ontology_v2(
    claim: Mapping[str, Any],
    ontology_rules: Mapping[str, Any],
) -> str | None:
    """Validate Ontology 2.0 relation, domain/range, required_attributes, and allowed enum values."""
    rel = str(claim.get("relation_id") or "").strip()
    if rel not in ontology_rules:
        return "INVALID_ONTOLOGY_RELATION"
    rule = ontology_rules[rel]
    st = str(claim.get("subject_type") or "").strip()
    ot = str(claim.get("object_type") or "").strip()
    allowed_s = set(rule.get("subject") or [])
    allowed_o = set(rule.get("object") or [])
    if allowed_s and st not in allowed_s:
        return "ONTOLOGY_DOMAIN_RANGE_MISMATCH"
    if allowed_o and ot not in allowed_o:
        return "ONTOLOGY_DOMAIN_RANGE_MISMATCH"

    attrs = claim.get("attributes")
    attrs_dict: dict[str, Any] = attrs if isinstance(attrs, dict) else {}
    for req_key in rule.get("required_attributes") or []:
        val = attrs_dict.get(req_key)
        if val is None or (isinstance(val, str) and not val.strip()):
            return "MISSING_REQUIRED_ATTRIBUTE"

    enum_checks = (
        ("event_stage", "allowed_event_stages"),
        ("org_role", "allowed_org_roles"),
        ("role_qualifier", "allowed_role_qualifiers"),
    )
    for attr_key, rule_key in enum_checks:
        allowed_vals = rule.get(rule_key)
        val = attrs_dict.get(attr_key)
        if allowed_vals and val is not None and str(val) not in set(allowed_vals):
            return "INVALID_ATTRIBUTE_VALUE"
    return None


def _stable_hash(payload: dict[str, Any], length: int = 24) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:length]


def build_fact_versions_from_s49(
    extracted_records: Iterable[Mapping[str, Any]],
    date_index: Mapping[str, Mapping[str, Any]],
    body_text_loader: Callable[[str, Mapping[str, Any]], str],
    ontology_rules: Mapping[str, Any],
    *,
    extractor_version: str,
    ingested_at_real: datetime,
) -> dict[str, Any]:
    """Convert Stage 4.9 extracted_claims records into deterministic FactVersions, EntityMappings, and quarantines."""
    if ingested_at_real.tzinfo is None or ingested_at_real.utcoffset() is None:
        raise ValueError("ingested_at_real must be timezone-aware")

    quarantine_rows: list[dict[str, Any]] = []
    facts_by_id: dict[str, FactVersion] = {}
    provenance_map: dict[str, list[dict[str, str]]] = {}
    # Track unique EntityMappingVersion per mention.casefold() with earliest observed_at (INV-02).
    mention_earliest: dict[str, tuple[str, str, datetime]] = {}
    entity_display_name: dict[str, str] = {}
    total_claims = 0
    duplicate_facts_collapsed = 0

    for record in extracted_records:
        bvid = str(record["body_variant_id"])
        if bvid not in date_index:
            raise ValueError(f"Missing publication date metadata for body_variant_id={bvid!r}")
        meta = date_index[bvid]
        expected_sha = str(record["body_text_sha256"])
        body_text = body_text_loader(bvid, meta)
        actual_sha = hashlib.sha256(body_text.encode("utf-8")).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(
                f"body_text_sha256 mismatch for {bvid}: expected {expected_sha}, got {actual_sha}"
            )
        obs_raw = str(meta.get("evidence_observed_at") or meta.get("publication_day") or "")
        obs_utc = parse_observed_at_utc(obs_raw)
        source_id = str(meta.get("source_id") or "")
        source_url = str(meta.get("source_url") or f"body_variant://{bvid}")
        time_basis = str(meta.get("publication_date_source") or "stage_4_6_v3")

        for claim in record.get("claims") or []:
            total_claims += 1
            if not isinstance(claim, Mapping):
                quarantine_rows.append({"body_variant_id": bvid, "reason_code": "INVALID_CLAIM_OBJECT"})
                continue
            grounded, q_span = ground_claim_exact_span(dict(claim), body_text, expected_sha)
            if q_span is not None or grounded is None:
                quarantine_rows.append(
                    {
                        "body_variant_id": bvid,
                        "reason_code": str((q_span or {}).get("reason") or "SPAN_GROUNDING_FAILED"),
                        "relation_id": claim.get("relation_id"),
                    }
                )
                continue

            ont_err = validate_claim_ontology_v2(grounded, ontology_rules)
            if ont_err is not None:
                quarantine_rows.append(
                    {
                        "body_variant_id": bvid,
                        "reason_code": ont_err,
                        "relation_id": grounded.get("relation_id"),
                    }
                )
                continue

            subj_raw = str(grounded["subject"]).strip()
            obj_raw = str(grounded["object"]).strip()
            if is_generic_mention(subj_raw) or is_generic_mention(obj_raw):
                quarantine_rows.append(
                    {
                        "body_variant_id": bvid,
                        "reason_code": "GENERIC_MENTION_EXCLUDED",
                        "relation_id": grounded.get("relation_id"),
                    }
                )
                continue

            s_key = canonical_key(subj_raw)
            o_key = canonical_key(obj_raw)
            if not s_key or not o_key:
                quarantine_rows.append(
                    {
                        "body_variant_id": bvid,
                        "reason_code": "EMPTY_CANONICAL_KEY",
                        "relation_id": grounded.get("relation_id"),
                    }
                )
                continue
            if s_key == o_key:
                quarantine_rows.append(
                    {
                        "body_variant_id": bvid,
                        "reason_code": "SELF_LOOP_AFTER_NORMALIZATION",
                        "relation_id": grounded.get("relation_id"),
                    }
                )
                continue

            s_id = entity_id_v2(s_key)
            o_id = entity_id_v2(o_key)
            entity_display_name.setdefault(s_id, s_key)
            entity_display_name.setdefault(o_id, o_key)

            for mention_str, eid in ((subj_raw, s_id), (obj_raw, o_id)):
                m_low = mention_str.casefold()
                prev = mention_earliest.get(m_low)
                if prev is None or obs_utc < prev[2]:
                    mention_earliest[m_low] = (mention_str, eid, obs_utc)

            rel = str(grounded["relation_id"]).strip()
            attrs = grounded.get("attributes") if isinstance(grounded.get("attributes"), dict) else {}
            logical_fact_id = compute_logical_fact_id(
                s_id,
                rel,
                o_id,
                ontology_rules=dict(ontology_rules),
                key_attributes=attrs,
                rule_version=LOGICAL_FACT_ID_RULE_VERSION,
            )

            event_stage = str(attrs["event_stage"]) if attrs.get("event_stage") else None
            org_role = str(attrs["org_role"]) if attrs.get("org_role") else None
            role_qualifier = str(attrs["role_qualifier"]) if attrs.get("role_qualifier") else None
            tenure_cycle_id = str(attrs["tenure_cycle_id"]) if attrs.get("tenure_cycle_id") else None
            release_edition_key = (
                str(attrs["release_edition_key"]) if attrs.get("release_edition_key") else None
            )

            claim_id = "clm_" + _stable_hash(
                {
                    "bvid": bvid,
                    "logical_fact_id": logical_fact_id,
                    "start": grounded["evidence_span_start"],
                    "end": grounded["evidence_span_end"],
                    "hash": grounded["evidence_text_hash"],
                }
            )
            fact_version_id = "fv_" + _stable_hash(
                {
                    "bvid": bvid,
                    "logical_fact_id": logical_fact_id,
                    "start": grounded["evidence_span_start"],
                    "end": grounded["evidence_span_end"],
                    "hash": grounded["evidence_text_hash"],
                    "event_stage": event_stage,
                    "org_role": org_role,
                    "role_qualifier": role_qualifier,
                    "tenure_cycle_id": tenure_cycle_id,
                    "release_edition_key": release_edition_key,
                }
            )
            if fact_version_id in facts_by_id:
                duplicate_facts_collapsed += 1
                continue

            fv = FactVersion(
                fact_version_id=fact_version_id,
                logical_fact_id=logical_fact_id,
                subject_id=s_id,
                relation_id=rel,
                object_id=o_id,
                valid_from=None,
                valid_to=None,
                evidence_observed_at=obs_utc,
                ingested_at_real=ingested_at_real,
                supersedes_version_id=None,
                revision_type="initial",
                source_id=source_id,
                source_url=source_url,
                evidence_span_start=int(grounded["evidence_span_start"]),
                evidence_span_end=int(grounded["evidence_span_end"]),
                evidence_text_hash=str(grounded["evidence_text_hash"]),
                extractor_version=extractor_version,
                entity_map_version=ENTITY_MAP_VERSION,
                adjudication_status="DEV_BRIDGE_PROPOSED",
                supporting_claim_ids=(claim_id,),
                temporal_status="VALID",
                evidence_time_basis=time_basis,
                event_stage=event_stage,
                org_role=org_role,
                role_qualifier=role_qualifier,
                tenure_cycle_id=tenure_cycle_id,
                release_edition_key=release_edition_key,
                valid_from_inferred=False,
                ontology_version="2.0",
                logical_fact_id_rule_version=LOGICAL_FACT_ID_RULE_VERSION,
                assertion_status="ASSERTED",
            )
            facts_by_id[fact_version_id] = fv
            provenance_map[fact_version_id] = [
                {
                    "claim_id": claim_id,
                    "provenance_id": "prov_" + _stable_hash({"bvid": bvid, "claim_id": claim_id}, 16),
                    "membership_id": str(meta.get("membership_id") or bvid),
                    "retrieval_id": str(meta.get("retrieval_id") or f"ret_{bvid}"),
                    "source_version_id": bvid,
                    "raw_blob_sha256": expected_sha,
                }
            ]

    facts = sorted(
        facts_by_id.values(),
        key=lambda f: (f.evidence_observed_at.isoformat(), f.fact_version_id),
    )
    entity_mappings = sorted(
        (
            EntityMappingVersion(
                entity_mapping_id="emv2_" + _stable_hash({"m": m_low, "e": eid}, 16),
                mention=mention_str,
                canonical_entity_id=eid,
                mapping_available_at=earliest_obs,
                entity_map_version=ENTITY_MAP_VERSION,
                mapping_basis="deterministic_mention_only_v2",
                mapping_confidence=1.0,
            )
            for m_low, (mention_str, eid, earliest_obs) in mention_earliest.items()
        ),
        key=lambda m: (m.mention.casefold(), m.entity_mapping_id),
    )
    return {
        "total_claims": total_claims,
        "accepted_fact_versions": len(facts),
        "duplicate_facts_collapsed": duplicate_facts_collapsed,
        "quarantined_claims": len(quarantine_rows),
        "quarantine_reason_counts": dict(
            sorted(collections.Counter(r["reason_code"] for r in quarantine_rows).items())
        ),
        "fact_versions": facts,
        "entity_mappings": entity_mappings,
        "provenance_map": provenance_map,
        "entity_display_name": entity_display_name,
        "quarantine_rows": quarantine_rows,
    }


def build_calendar_snapshot_series(
    fact_versions: list[FactVersion],
    entity_mappings: list[EntityMappingVersion],
    provenance_map: dict[str, list[dict[str, str]]],
    ontology_rules: dict[str, Any],
    *,
    schedule_name: str,
    resolved_config_hash: str,
    code_fingerprint: str,
    entity_display_name: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build deterministic calendar snapshot series (quarterly_6 or bimonthly_9) with parity & degree diagnostics."""
    if schedule_name not in CALENDAR_SCHEDULES:
        raise ValueError(f"Unknown schedule_name: {schedule_name!r}")

    schedule = CALENDAR_SCHEDULES[schedule_name]
    boundary_hash = _stable_hash({"schedule_name": schedule_name, "schedule": schedule}, 64)
    mapping_hash = compute_entity_mapping_hash(entity_mappings)
    display_map = entity_display_name or {}

    snapshots_out: list[dict[str, Any]] = []
    node_sets_by_snap: list[tuple[str, set[str], dict[str, int]]] = []

    for snap_id, _start_day, end_day in schedule:
        cutoff_utc = cutoff_end_of_day_utc(end_day)
        edges, support, exclusions = build_snapshot_edges_and_support(
            fact_versions,
            cutoff=cutoff_utc,
            snapshot_id=snap_id,
            entity_mappings=entity_mappings,
            ontology_rules=ontology_rules,
            provenance_map=provenance_map,
            ontology_version="2.0",
        )
        manifest = create_snapshot_manifest(
            snapshot_id=snap_id,
            cutoff=cutoff_utc,
            edges=edges,
            support_records=support,
            exclusions=exclusions,
            fact_versions=fact_versions,
            entity_mapping_hash=mapping_hash,
            resolved_config_hash=resolved_config_hash,
            boundary_hash=boundary_hash,
            code_fingerprint=code_fingerprint,
            accepted_at_by_fact_id={f.fact_version_id: f.evidence_observed_at for f in fact_versions},
        )

        degree: collections.Counter[str] = collections.Counter()
        rel_counts: collections.Counter[str] = collections.Counter()
        canonical_edges_dicts: list[dict[str, Any]] = []
        for e in edges:
            degree[e.subject_id] += 1
            degree[e.object_id] += 1
            rel_counts[e.relation_id] += 1
            canonical_edges_dicts.append(asdict(e))

        nodes_sorted = sorted(degree.keys())
        parity = verify_snapshot_set_parity(
            nodes_sorted,
            canonical_edges_dicts,
            list(nodes_sorted),
            [dict(row) for row in canonical_edges_dicts],
        )

        excl_counts = dict(sorted(collections.Counter(x.reason_code for x in exclusions).items()))
        top10 = [
            {
                "entity_id": eid,
                "canonical_key": display_map.get(eid, eid),
                "degree": deg,
            }
            for eid, deg in degree.most_common(10)
        ]
        snapshots_out.append(
            {
                "snapshot_id": snap_id,
                "cutoff_day": end_day,
                "cutoff_utc": cutoff_utc.isoformat(),
                "node_count": len(nodes_sorted),
                "edge_count": len(edges),
                "support_count": len(support),
                "exclusion_count": len(exclusions),
                "relation_counts": dict(sorted(rel_counts.items())),
                "exclusion_reason_counts": excl_counts,
                "degree_ge_2": sum(1 for d in degree.values() if d >= 2),
                "degree_ge_5": sum(1 for d in degree.values() if d >= 5),
                "degree_ge_10": sum(1 for d in degree.values() if d >= 10),
                "degree_ge_20": sum(1 for d in degree.values() if d >= 20),
                "top_10_entities_by_degree": top10,
                "graph_semantic_hash": manifest.graph_semantic_hash,
                "fact_store_hash": manifest.fact_store_hash,
                "snapshot_manifest_hash": manifest.snapshot_manifest_hash,
                "local_parity_status": parity["status"],
            }
        )
        node_sets_by_snap.append((snap_id, set(nodes_sorted), dict(degree)))

    transitions: list[dict[str, Any]] = []
    for idx in range(len(node_sets_by_snap) - 1):
        s_prev, nodes_prev, deg_prev = node_sets_by_snap[idx]
        s_next, nodes_next, deg_next = node_sets_by_snap[idx + 1]
        shared = nodes_prev & nodes_next
        shared_deg2 = {e for e in shared if deg_prev.get(e, 0) >= 2 and deg_next.get(e, 0) >= 2}
        transitions.append(
            {
                "transition": f"{s_prev}->{s_next}",
                "persistent_entities": len(shared),
                "persistent_entities_deg_ge_2": len(shared_deg2),
            }
        )

    return {
        "schedule_name": schedule_name,
        "entity_mapping_hash": mapping_hash,
        "snapshots": snapshots_out,
        "transitions": transitions,
    }
