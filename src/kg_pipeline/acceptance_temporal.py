"""Deterministic occurrence identity, reviewed clocks and independent snapshot reconstruction."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from .acceptance_contract import utc_timestamp
from .evidence import EvidenceSpan
from .hashing import sha256_json, stable_id
from .rebuild_artifacts import RebuildBlocked


def occurrence_id(body_variant_id: str, text: str, start: int, end: int, *,
                  normalization_version: str, mention_rule_version: str) -> str:
    if not body_variant_id or not mention_rule_version:
        raise RebuildBlocked("Occurrence identity requires explicit body/rule versions")
    span = EvidenceSpan.from_text(text, start, end, normalization_version)
    return stable_id("mention", {"body_variant_id": body_variant_id, "body_sha256": span.clean_text_sha256,
                                "start": start, "end": end, "normalization_version": normalization_version,
                                "mention_rule_version": mention_rule_version})


def observed_at(proof: dict[str, Any], *, body_sha256: str, policy: dict[str, Any]) -> str:
    allowed = policy.get("observation_basis")
    if not isinstance(allowed, list) or not allowed or proof.get("basis") not in allowed:
        raise RebuildBlocked("Unregistered observation basis")
    if (proof.get("body_sha256") != body_sha256 or not proof.get("proof_ref")
            or not proof.get("content_version_id") or not proof.get("original_url")):
        raise RebuildBlocked("Observation proof must bind exact public content version")
    return utc_timestamp(proof.get("observed_at"))


def acceptance_at(supports: list[dict[str, Any]], mappings: list[dict[str, Any]],
                  review: dict[str, Any]) -> str:
    if (review.get("decision") != "accept" or not review.get("reviewer_id")
            or not review.get("basis_ref") or not supports or not mappings):
        raise RebuildBlocked("Explicit reviewer acceptance and support/mapping proofs required")
    ids = [s["claim_id"] for s in supports]
    if len(set(ids)) != len(ids) or sorted(ids) != review.get("sufficient_support_claim_ids"):
        raise RebuildBlocked("Selected sufficient supports differ from reviewed support set")
    origins = [s.get("independent_origin_id") for s in supports]
    if any(not origin for origin in origins) or len(set(origins)) != len(origins):
        raise RebuildBlocked("Selected supports need attested independent origins")
    times = []
    for support in supports:
        if not support.get("proof_ref") or not support.get("origin_basis_ref"):
            raise RebuildBlocked("Missing support observation/independence evidence")
        times.append(utc_timestamp(support.get("observed_at")))
    for mapping in mappings:
        if not mapping.get("availability_basis_ref"):
            raise RebuildBlocked("Missing mapping availability evidence")
        times.append(utc_timestamp(mapping.get("mapping_available_at")))
    # datetime comparison also handles timestamps whose fractional-second precision differs.
    result = max(times, key=datetime.fromisoformat)
    if review.get("accepted_into_kg_at") != result:
        raise RebuildBlocked("Reviewed acceptance clock differs from sufficient-support availability")
    return result


def snapshot_triples(
    facts: list[dict[str, Any]], mappings: list[dict[str, Any]], cutoff: str, *,
    policy: dict[str, Any],
) -> tuple[list[tuple[str, str, str]], list[dict[str, str]]]:
    """Reconstruct from registered fact-to-mapping links, never a current name catalog.

    The caller verifies schemas, evidence refs and policy approvals before using
    this independent reconstruction as one part of G1.
    """
    at = datetime.fromisoformat(utc_timestamp(cutoff))
    revisions = policy.get("revision_types")
    tombstones = policy.get("tombstone_types")
    if (not isinstance(revisions, list) or not revisions or not isinstance(tombstones, list)
            or not set(tombstones) <= set(revisions)):
        raise RebuildBlocked("Registered revision/tombstone semantics required")
    index = {}
    for fact in facts:
        fid = fact.get("FactVersionID")
        if not fid or fid in index or fact.get("revision_type") not in revisions:
            raise RebuildBlocked("Invalid fact/revision identity")
        index[fid] = fact
    for fid, fact in index.items():
        visited = {fid}
        parent = fact.get("supersedes_version_id")
        while parent is not None:
            if parent not in index or parent in visited or index[parent]["LogicalFactID"] != fact["LogicalFactID"]:
                raise RebuildBlocked("Missing/cyclic/cross-fact revision parent")
            if datetime.fromisoformat(utc_timestamp(index[parent]["evidence_observed_at"])) > datetime.fromisoformat(
                    utc_timestamp(fact["evidence_observed_at"])):
                raise RebuildBlocked("Revision parent was not observable before child")
            visited.add(parent)
            parent = index[parent].get("supersedes_version_id")
    mapping_index = {}
    for mapping in mappings:
        mid = mapping.get("entity_mapping_id")
        if not mid or mid in mapping_index or not mapping.get("availability_basis_ref"):
            raise RebuildBlocked("Mapping identity/availability proof missing or duplicated")
        utc_timestamp(mapping.get("mapping_available_at"))
        mapping_index[mid] = mapping
    eligible = {}
    known_ids: set[str] = set()
    end_by_id: dict[str, datetime | None] = {}
    excluded = []
    for fid, fact in index.items():
        observed = datetime.fromisoformat(utc_timestamp(fact.get("evidence_observed_at")))
        accepted = datetime.fromisoformat(utc_timestamp(fact.get("accepted_into_kg_at")))
        raw_start = fact.get("valid_from")
        if raw_start is None and fact.get("valid_from_inferred"):
            raise RebuildBlocked("Fabricated valid_from_inferred=True with null valid_from")
        start = datetime.fromisoformat(utc_timestamp(raw_start)) if raw_start is not None else None
        end = datetime.fromisoformat(utc_timestamp(fact["valid_to"])) if fact.get("valid_to") is not None else None
        if accepted < observed or (start is not None and end is not None and end <= start):
            raise RebuildBlocked("Invalid acceptance/validity interval")
        if observed <= at and accepted <= at:
            known_ids.add(fid)
        reason = None
        if observed > at:
            reason = "FUTURE_EVIDENCE"
        elif accepted > at:
            reason = "NOT_ACCEPTED_AS_OF"
        elif start is not None and start > at:
            reason = "NOT_WORLD_VALID_AS_OF"
        if reason:
            excluded.append({"FactVersionID": fid, "reason_code": reason})
        else:
            eligible[fid] = fact
            end_by_id[fid] = end

    for fid in known_ids:
        parent = index[fid].get("supersedes_version_id")
        if parent is not None and parent not in known_ids:
            raise RebuildBlocked("Revision parent is not yet known at this cutoff")

    superseded: set[str] = set()
    roots: dict[str, str] = {}
    for fid in eligible:
        root = fid
        while (parent := index[root].get("supersedes_version_id")) is not None:
            superseded.add(parent)
            root = parent
        roots[fid] = root

    active = [f for fid, f in eligible.items() if fid not in superseded]
    # An expired closure or a tombstone can still be one of two competing revisions.
    if len({roots[f["FactVersionID"]] for f in active}) != len(active):
        raise RebuildBlocked("Competing effective revisions require adjudication")

    logical = {}
    candidate_facts: list[dict[str, Any]] = []
    regular_ceo_by_org: dict[str, list[dict[str, Any]]] = {}
    is_v2_policy = policy.get("ontology_version") == "2.0"

    def _is_v2_record(fact: dict[str, Any]) -> bool:
        return bool(
            is_v2_policy
            or fact.get("ontology_version") == "2.0"
            or fact.get("relation_id") == "developed_by"
            or any(
                fact.get(k) is not None
                for k in ("event_stage", "org_role", "role_qualifier", "tenure_cycle_id", "release_edition_key", "announced_at")
            )
        )

    for fact in active:
        if fact["revision_type"] in tombstones:
            excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "TOMBSTONE"})
            continue
        end = end_by_id[fact["FactVersionID"]]
        if end is not None and at >= end:
            excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "NOT_WORLD_VALID_AS_OF"})
            continue
        key = fact["LogicalFactID"]
        if key in logical:
            raise RebuildBlocked("Competing active revisions require adjudication")
        logical[key] = fact["FactVersionID"]
        if fact.get("object_id") is None:
            excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "LITERAL_NOT_KGE_ENTITY"})
            continue
        mapping_ok = True
        for role in ("subject", "object"):
            mapping = mapping_index.get(fact.get(f"{role}_mapping_id"))
            if mapping is None or mapping.get("canonical_entity_id") != fact.get(f"{role}_id"):
                raise RebuildBlocked("Fact-to-mapping support is missing or inconsistent")
            if datetime.fromisoformat(utc_timestamp(mapping["mapping_available_at"])) > at:
                mapping_ok = False
        if not mapping_ok:
            excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "FUTURE_MAPPING"})
            continue
        if not all(isinstance(fact.get(f), str) and fact[f] for f in ("subject_id", "relation_id", "object_id")):
            raise RebuildBlocked("Missing canonical triple identifier")

        if fact.get("assertion_status") is not None and fact.get("assertion_status") != "ASSERTED":
            excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "ASSERTION_NOT_ASSERTED"})
            continue

        if _is_v2_record(fact):
            rel = fact["relation_id"]
            stage = fact.get("event_stage")
            org_role = fact.get("org_role")
            if rel == "developed_by" and stage != "COMPLETED":
                excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "STAGE_NOT_EFFECTIVE_AT_CUTOFF"})
                continue
            if rel == "released_by" and (stage != "COMPLETED" or org_role != "PUBLISHER"):
                excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "STAGE_NOT_EFFECTIVE_AT_CUTOFF"})
                continue
            if rel == "integrated_into" and stage not in (None, "EFFECTIVE"):
                excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "STAGE_NOT_EFFECTIVE_AT_CUTOFF"})
                continue
            if rel == "is_CEO_of":
                if stage not in (None, "EFFECTIVE"):
                    excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "STAGE_NOT_EFFECTIVE_AT_CUTOFF"})
                    continue
                obs_dt = datetime.fromisoformat(utc_timestamp(fact["evidence_observed_at"]))
                if fact.get("valid_from") is None and obs_dt < at:
                    excluded.append({"FactVersionID": fact["FactVersionID"], "reason_code": "INSUFFICIENT_EVIDENCE_FOR_INCUMBENCY_AT_CUTOFF"})
                    continue
                if (fact.get("role_qualifier") or "REGULAR") == "REGULAR":
                    regular_ceo_by_org.setdefault(fact["object_id"], []).append(fact)

        candidate_facts.append(fact)

    conflicted_ceo_ids: set[str] = set()
    for _org_id, org_facts in regular_ceo_by_org.items():
        if len({f["subject_id"] for f in org_facts}) > 1:
            for f in org_facts:
                conflicted_ceo_ids.add(f["FactVersionID"])
                excluded.append({"FactVersionID": f["FactVersionID"], "reason_code": "AMBIGUOUS_INCUMBENCY_CONFLICT"})

    triples = {
        (f["subject_id"], f["relation_id"], f["object_id"])
        for f in candidate_facts
        if f["FactVersionID"] not in conflicted_ceo_ids
    }
    return sorted(triples), sorted(excluded, key=lambda r: (r["FactVersionID"], r["reason_code"]))


def event_boundaries(events: list[dict[str, Any]], *, target: int, allowed: tuple[int, int]) -> dict[str, Any]:
    if type(target) is not int or not allowed[0] <= target <= allowed[1]:
        raise RebuildBlocked("Invalid registered boundary target/range")
    groups: dict[str, set[str]] = {}
    seen = set()
    for event in events:
        eid = event.get("event_id")
        if not eid or eid in seen or not event.get("time_basis_ref"):
            raise RebuildBlocked("Event requires unique identity and temporal basis")
        seen.add(eid)
        stamp = utc_timestamp(event.get("graph_effective_at"))
        groups.setdefault(stamp, set()).add(eid)
    ordered = sorted(groups, key=datetime.fromisoformat)
    total = len(events)
    if not total:
        raise RebuildBlocked("No graph change events")
    cumulative = []
    count = 0
    for stamp in ordered:
        count += len(groups[stamp])
        cumulative.append((stamp, count))
    selected = []
    for position in range(1, target + 1):
        # Integer distances avoid float/platform tie changes. Earlier time wins exact ties.
        stamp, _ = min(cumulative, key=lambda pair: (abs(pair[1] * target - total * position),
                                                    datetime.fromisoformat(pair[0])))
        selected.append(stamp)
    if len(set(selected)) != target:
        raise RebuildBlocked("INSUFFICIENT_DISTINCT_EVENT_BOUNDARIES")
    semantic = {"algorithm": "atomic-event-quantiles-v1", "target": target, "allowed": list(allowed),
                "events": sorted(events, key=lambda e: e["event_id"]), "cutoffs": selected}
    return {**semantic, "boundary_sha256": sha256_json(semantic)}
