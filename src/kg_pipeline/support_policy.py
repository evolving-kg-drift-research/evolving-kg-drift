"""C6-SUPPORT-01 source independence, per-relation A1 sufficiency, and append-only support/revisions."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml

from temporal.evidence_time import parse_aware
from temporal.schema import (
    ASSERTION_STATUSES,
    Claim,
    ContractError,
    EntityMappingVersion,
    FactVersion,
    derive_assertion_status,
)
from temporal.snapshot import (
    LOGICAL_FACT_ID_RULE_VERSION,
    compute_logical_fact_id,
    resolve_entity_mapping_at_cutoff,
)
from .hashing import sha256_json, stable_id

DEFAULT_C6_POLICY_PATH = Path("configs/c6_support_policy.yaml")
DEFAULT_SOURCES_PATH = Path("config/sources.yaml")
REQUIRED_RELATIONS = (
    "developed_by",
    "released_by",
    "version_of",
    "succeeded_by",
    "based_on",
    "integrated_into",
    "is_CEO_of",
    "works_at",
    "partners_with",
    "acquired_by",
    "invested_in",
)
ALLOWED_ASSERTION_STATUSES = set(ASSERTION_STATUSES)
ALLOWED_REVISION_TYPES = {"creation", "correction", "closure", "retraction"}


@dataclass(frozen=True)
class LoadedSupportPolicy:
    policy_id: str
    policy_version: str
    policy_sha256: str
    independence_rule: dict[str, Any]
    acceptance_modes: dict[str, Any]
    attestation_policy: dict[str, Any]
    relation_policies: dict[str, dict[str, Any]]
    support_and_revision: dict[str, Any]
    raw: dict[str, Any]


@dataclass(frozen=True)
class IndependenceEvaluation:
    status: str
    origin_ids: tuple[str, ...]
    origin_id_by_key: dict[str, str]
    reason: str


@dataclass(frozen=True)
class C6AdjudicationResult:
    accepted_facts: list[FactVersion]
    review_queue: list[dict[str, Any]]
    decisions: list[dict[str, Any]]
    support_events: list[dict[str, Any]]
    policy_version: str
    policy_sha256: str


def load_c6_support_policy(policy_path: Path | None = None) -> LoadedSupportPolicy:
    """Load and validate the versioned C6-SUPPORT-01 policy YAML with deterministic hash."""
    path = policy_path or DEFAULT_C6_POLICY_PATH
    if not path.is_file():
        raise ContractError(f"Missing C6-SUPPORT-01 policy file: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("policy_id") != "C6-SUPPORT-01":
        raise ContractError("Invalid C6-SUPPORT-01 policy document.")
    version = data.get("policy_version")
    if not isinstance(version, str) or not version.strip():
        raise ContractError("C6-SUPPORT-01 policy requires non-empty policy_version.")
    relations = data.get("relation_policies")
    if not isinstance(relations, dict):
        raise ContractError("C6-SUPPORT-01 policy requires relation_policies mapping.")
    missing_rels = [rel for rel in REQUIRED_RELATIONS if rel not in relations]
    if missing_rels:
        raise ContractError(f"C6-SUPPORT-01 policy missing relations: {missing_rels}")
    for section in ("independence_rule", "acceptance_modes", "attestation_policy_group2_a1", "support_and_revision"):
        if not isinstance(data.get(section), dict):
            raise ContractError(f"C6-SUPPORT-01 policy missing section: {section}")
    return LoadedSupportPolicy(
        policy_id=str(data["policy_id"]),
        policy_version=version.strip(),
        policy_sha256=sha256_json(data),
        independence_rule=dict(data["independence_rule"]),
        acceptance_modes=dict(data["acceptance_modes"]),
        attestation_policy=dict(data["attestation_policy_group2_a1"]),
        relation_policies={k: dict(v) for k, v in relations.items()},
        support_and_revision=dict(data["support_and_revision"]),
        raw=dict(data),
    )


def load_source_registry(
    sources_path: Path | None = None,
    *,
    rows: Iterable[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Load registered publisher sources from source_registry rows or config/sources.yaml."""
    if rows is not None:
        registry: dict[str, dict[str, Any]] = {}
        for row in rows:
            sid = row.get("source_id")
            if isinstance(sid, str) and sid.strip():
                registry[sid.strip()] = {
                    "source_id": sid.strip(),
                    "enabled": bool(row.get("enabled", False)),
                    "source_type": str(row.get("source_type") or ""),
                    "domain": str(row.get("domain") or ""),
                }
        return registry

    path = sources_path or DEFAULT_SOURCES_PATH
    if not path.is_file():
        raise ContractError(f"Missing source registry config: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    sources = data.get("sources") if isinstance(data, dict) else None
    if not isinstance(sources, dict):
        raise ContractError(f"Malformed source registry config: {path}")
    registry = {}
    for key, entry in sources.items():
        if not isinstance(entry, dict):
            continue
        sid = str(entry.get("source_id") or key).strip()
        if sid:
            registry[sid] = {
                "source_id": sid,
                "enabled": bool(entry.get("enabled", False)),
                "source_type": str(entry.get("source_type") or ""),
                "domain": str(entry.get("domain") or ""),
            }
    return registry


def _non_empty_str(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _parse_optional_dt(value: str | None, *, field: str) -> datetime | None:
    if not value:
        return None
    parsed = parse_aware(value)
    if parsed is None:
        raise ContractError(f"Invalid timezone-aware timestamp for {field}: {value}")
    return parsed.astimezone(timezone.utc)


def evaluate_source_independence(
    supports: Iterable[dict[str, Any]],
    *,
    policy: LoadedSupportPolicy,
) -> IndependenceEvaluation:
    """Apply S1 source-independence rules across provenance paths.

    - Multiple URLs/retrievals from the same publisher collapse to at most 1 origin.
    - Two outlets citing the same upstream wire/press release collapse to 1 origin.
    - Shared story_group_id requires an explicit approved copy/merge basis; otherwise UNKNOWN.
    - Multiple distinct origins require origin_basis_ref proving independent chains; else UNKNOWN.
    """
    records = list(supports)
    if not records:
        raise ContractError("Source independence evaluation requires at least one support record.")

    for record in records:
        if str(record.get("origin_independence_status") or "").upper() == "UNKNOWN" or record.get("same_event_only") is True:
            return IndependenceEvaluation(
                status="UNKNOWN",
                origin_ids=(),
                origin_id_by_key={},
                reason="INDEPENDENCE_UNKNOWN",
            )

    by_story_group: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        sg_id = _non_empty_str(record.get("story_group_id"))
        if sg_id:
            by_story_group.setdefault(sg_id, []).append(record)

    if policy.independence_rule.get("story_group_merge_requires_approved_basis", True):
        for group_records in by_story_group.values():
            if len(group_records) > 1:
                for rec in group_records:
                    has_merge_basis = bool(
                        _non_empty_str(rec.get("story_group_merge_basis_ref"))
                        or (_non_empty_str(rec.get("upstream_origin_id")) and _non_empty_str(rec.get("origin_basis_ref")))
                    )
                    if not has_merge_basis:
                        return IndependenceEvaluation(
                            status="UNKNOWN",
                            origin_ids=(),
                            origin_id_by_key={},
                            reason="UNAPPROVED_STORY_GROUP_MERGE",
                        )

    origin_by_key: dict[str, str] = {}
    origin_records: dict[str, list[dict[str, Any]]] = {}
    collapsed_reasons: set[str] = set()
    publishers_by_text_key: dict[tuple[str, str], set[str]] = {}
    origins_by_text_key: dict[tuple[str, str], set[str]] = {}

    for idx, record in enumerate(records):
        key = _non_empty_str(record.get("provenance_id")) or _non_empty_str(record.get("claim_id")) or f"rec_{idx}"
        publisher = _non_empty_str(record.get("publisher_source_id")) or _non_empty_str(record.get("source_id"))
        if not publisher:
            return IndependenceEvaluation(
                status="UNKNOWN",
                origin_ids=(),
                origin_id_by_key={},
                reason="MISSING_PUBLISHER_SOURCE_ID",
            )
        lineage_status = (_non_empty_str(record.get("lineage_evidence_status")) or "").upper()
        lineage_basis = (
            _non_empty_str(record.get("lineage_basis_ref"))
            or _non_empty_str(record.get("basis_ref"))
            or _non_empty_str(record.get("origin_basis_ref"))
        )
        if lineage_status in {"UNKNOWN", "UNRESOLVED"}:
            return IndependenceEvaluation(
                status="UNKNOWN",
                origin_ids=(),
                origin_id_by_key={},
                reason="UNVERIFIED_LINEAGE_EVIDENCE",
            )
        if lineage_status == "ATTESTED" and not lineage_basis:
            return IndependenceEvaluation(
                status="UNKNOWN",
                origin_ids=(),
                origin_id_by_key={},
                reason="UNVERIFIED_LINEAGE_EVIDENCE",
            )

        upstream = _non_empty_str(record.get("upstream_origin_id"))
        lineage_group = _non_empty_str(record.get("source_lineage_group_id"))
        story_group = _non_empty_str(record.get("story_group_id"))
        has_story_merge = bool(_non_empty_str(record.get("story_group_merge_basis_ref")))
        has_explicit_synd_none = "is_syndicated_copy" in record and record["is_syndicated_copy"] is None
        is_syndicated = bool(record.get("is_syndicated_copy", False))

        if upstream:
            origin_id = f"upstream:{upstream}"
            collapsed_reasons.add("SHARED_UPSTREAM_ORIGIN")
        elif lineage_group:
            origin_id = f"lineage:{lineage_group}"
            collapsed_reasons.add("SHARED_LINEAGE_GROUP")
        elif story_group and has_story_merge:
            origin_id = f"story_group:{story_group}"
            collapsed_reasons.add("APPROVED_STORY_GROUP_COPY")
        elif is_syndicated:
            return IndependenceEvaluation(
                status="UNKNOWN",
                origin_ids=(),
                origin_id_by_key={},
                reason="SYNDICATED_COPY_MISSING_LINEAGE",
            )
        elif has_explicit_synd_none:
            return IndependenceEvaluation(
                status="UNKNOWN",
                origin_ids=(),
                origin_id_by_key={},
                reason="SYNDICATION_STATUS_UNKNOWN",
            )
        else:
            origin_id = f"publisher:{publisher}"

        exact_cid = _non_empty_str(record.get("exact_cluster_id"))
        if exact_cid:
            publishers_by_text_key.setdefault(("exact_cluster_id", exact_cid), set()).add(publisher)
            origins_by_text_key.setdefault(("exact_cluster_id", exact_cid), set()).add(origin_id)
        body_vid = _non_empty_str(record.get("body_variant_id"))
        if body_vid:
            publishers_by_text_key.setdefault(("body_variant_id", body_vid), set()).add(publisher)
            origins_by_text_key.setdefault(("body_variant_id", body_vid), set()).add(origin_id)

        origin_by_key[key] = origin_id
        origin_records.setdefault(origin_id, []).append(record)

    for text_key, pub_set in publishers_by_text_key.items():
        if len(pub_set) >= 2 and len(origins_by_text_key.get(text_key, set())) >= 2:
            return IndependenceEvaluation(
                status="UNKNOWN",
                origin_ids=(),
                origin_id_by_key={},
                reason="SHARED_EXACT_BODY_MISSING_LINEAGE",
            )

    distinct_origins = tuple(sorted(origin_records))
    if len(distinct_origins) >= 2:
        if policy.independence_rule.get("require_origin_basis_ref_for_multi_origin", True):
            for rec in records:
                if not _non_empty_str(rec.get("origin_basis_ref")):
                    return IndependenceEvaluation(
                        status="UNKNOWN",
                        origin_ids=(),
                        origin_id_by_key={},
                        reason="MISSING_ORIGIN_BASIS_FOR_MULTI_ORIGIN",
                    )
        return IndependenceEvaluation(
            status="RESOLVED_MULTI_ORIGIN",
            origin_ids=distinct_origins,
            origin_id_by_key=origin_by_key,
            reason="INDEPENDENT_ORIGINS_ATTESTED",
        )

    if len(records) > 1:
        reason = "+".join(sorted(collapsed_reasons)) if collapsed_reasons else "SAME_PUBLISHER"
        return IndependenceEvaluation(
            status="COLLAPSED_SAME_ORIGIN",
            origin_ids=distinct_origins,
            origin_id_by_key=origin_by_key,
            reason=reason,
        )

    return IndependenceEvaluation(
        status="RESOLVED_SINGLE_ORIGIN",
        origin_ids=distinct_origins,
        origin_id_by_key=origin_by_key,
        reason="ATTESTED_SINGLE_ORIGIN",
    )


def resolve_assertion_status(claim: Any, *, evidence: dict[str, Any] | None = None) -> str:
    """Deterministically derive Q7 assertion_status using the shared strict rule."""
    if isinstance(claim, dict):
        if "is_negative" not in claim or "is_speculative" not in claim:
            raise ContractError("Claim mapping is missing required is_negative/is_speculative flags.")
        is_neg = claim["is_negative"]
        is_spec = claim["is_speculative"]
        claim_explicit = claim.get("assertion_status")
        cid = claim.get("claim_id", "unknown")
    else:
        if not hasattr(claim, "is_negative") or not hasattr(claim, "is_speculative"):
            raise ContractError(
                f"Claim {getattr(claim, 'claim_id', 'unknown')} is missing required is_negative/is_speculative flags."
            )
        is_neg = claim.is_negative
        is_spec = claim.is_speculative
        claim_explicit = getattr(claim, "assertion_status", None)
        cid = getattr(claim, "claim_id", "unknown")

    ev_explicit = (evidence or {}).get("assertion_status") if evidence else None
    if claim_explicit is not None and ev_explicit is not None and claim_explicit != ev_explicit:
        raise ContractError(
            f"Claim {cid} has mismatched assertion_status {claim_explicit!r} vs evidence {ev_explicit!r}."
        )
    explicit = ev_explicit if ev_explicit is not None else claim_explicit
    return derive_assertion_status(is_neg, is_spec, assertion_status=explicit, context=f"Claim {cid}")


def _canonical_prop_and_bounds(fact: FactVersion, ontology_rules: dict[str, Any] | None) -> tuple[Any, ...]:
    rules = (ontology_rules or {}).get(fact.relation_id, {})
    if rules.get("symmetric"):
        s_id, o_id = sorted((fact.subject_id, fact.object_id))
    else:
        s_id, o_id = fact.subject_id, fact.object_id
    return (
        s_id,
        fact.relation_id,
        o_id,
        fact.valid_from,
        fact.valid_to,
        getattr(fact, "scope", None),
    )


def _intervals_can_overlap(
    start_a: datetime | None,
    end_a: datetime | None,
    start_b: datetime | None,
    end_b: datetime | None,
) -> bool:
    """Conservative overlap check treating null/open bounds as potentially overlapping."""
    if start_a is not None and end_b is not None and end_b <= start_a:
        return False
    if start_b is not None and end_a is not None and end_a <= start_b:
        return False
    return True


def _check_relation_and_a1(
    claim: Claim,
    *,
    rel_policy: dict[str, Any],
    policy: LoadedSupportPolicy,
    evidence: dict[str, Any],
    assertion_status: str,
    revision_intent: str,
) -> str | None:
    """Return a PENDING_REVIEW reason if claim violates S2(A1) policy, else None."""
    if revision_intent == "creation" and assertion_status not in rel_policy.get("required_assertion_status", ["ASSERTED"]):
        return "SPECULATIVE_OR_NEGATIVE"

    for attr in rel_policy.get("required_attributes", []):
        val = getattr(claim, attr, None)
        if not isinstance(val, str) or not val.strip():
            return "MISSING_REQUIRED_RELATION_ATTRIBUTES"

    stage = _non_empty_str(getattr(claim, "event_stage", None)) or _non_empty_str(evidence.get("event_stage"))
    if rel_policy.get("disallow_former_holder_without_active_tenure", False):
        if bool(evidence.get("is_former_holder", False)) or stage == "FORMER":
            return "FORMER_HOLDER_NOT_ACTIVE_INCUMBENCY"

    disallowed_stages = set(rel_policy.get("disallowed_event_stages", []))
    allowed_stages = set(rel_policy.get("allowed_event_stages", []))
    if stage is not None and stage in disallowed_stages:
        return "INCOMPLETE_OR_DISALLOWED_EVENT_STAGE"
    if allowed_stages and revision_intent == "creation":
        if claim.relation_name in {"acquired_by", "released_by", "developed_by"} and stage not in allowed_stages:
            if claim.relation_name == "acquired_by" or stage is not None:
                return "INCOMPLETE_OR_DISALLOWED_EVENT_STAGE"
        elif stage is not None and stage not in allowed_stages:
            return "INCOMPLETE_OR_DISALLOWED_EVENT_STAGE"

    allowed_org_roles = set(rel_policy.get("allowed_org_roles", []))
    org_role = _non_empty_str(getattr(claim, "org_role", None))
    if allowed_org_roles and org_role not in allowed_org_roles:
        return "INVALID_ORG_ROLE"

    allowed_qualifiers = set(rel_policy.get("allowed_role_qualifiers", []))
    qualifier = _non_empty_str(getattr(claim, "role_qualifier", None))
    if allowed_qualifiers and qualifier not in allowed_qualifiers:
        return "INVALID_ROLE_QUALIFIER"

    if rel_policy.get("require_direct_source_attestation", False):
        att_policy = policy.attestation_policy
        att_type = _non_empty_str(evidence.get("attestation_type"))
        allowed_att = set(att_policy.get("allowed_attestation_types", []))
        disallowed_att = set(att_policy.get("disallowed_attestation_types", []))
        if att_type in disallowed_att or att_type not in allowed_att:
            return "RUMOR_OR_UNATTESTED_CLAIM"
        if att_policy.get("require_non_empty_attesting_actor", True) and not _non_empty_str(evidence.get("attesting_actor")):
            return "RUMOR_OR_UNATTESTED_CLAIM"
        if att_policy.get("require_attestation_basis_ref", True) and not _non_empty_str(
            evidence.get("attestation_basis_ref") or evidence.get("evidence_quote_ref")
        ):
            return "RUMOR_OR_UNATTESTED_CLAIM"

    return None


def _resolve_claim_supports(
    claim: Claim,
    *,
    observed_at: datetime,
    body_to_sources: dict[str, list[dict[str, Any]]] | None,
    evidence: dict[str, Any],
) -> list[dict[str, Any]]:
    bv_id = getattr(claim, "body_variant_id", claim.source_id)
    rows = [dict(r) for r in (body_to_sources or {}).get(bv_id, [])]
    if not rows:
        rows = [{
            "publisher_source_id": evidence.get("publisher_source_id") or claim.source_id,
            "source_url": evidence.get("source_url") or f"internal://{claim.source_id}",
            "retrieval_id": evidence.get("retrieval_id") or f"ret_{claim.claim_id}",
            "provenance_id": evidence.get("provenance_id") or f"prov_{claim.claim_id}",
        }]
    enriched = []
    for idx, row in enumerate(rows):
        merged = dict(row)
        merged.setdefault("claim_id", claim.claim_id)
        merged.setdefault("provenance_id", f"prov_{claim.claim_id}_{idx}")
        merged.setdefault("retrieval_id", f"ret_{claim.claim_id}_{idx}")
        merged["evidence_observed_at"] = observed_at
        for key in (
            "upstream_origin_id",
            "source_lineage_group_id",
            "is_syndicated_copy",
            "story_group_id",
            "story_group_merge_basis_ref",
            "origin_basis_ref",
            "origin_independence_status",
            "same_event_only",
        ):
            if key not in merged and key in evidence:
                merged[key] = evidence[key]
        enriched.append(merged)
    return enriched


def adjudicate_claims_c6(
    claims: Iterable[Claim],
    observation_times: dict[str, datetime],
    ingested_at: datetime,
    *,
    support_policy: LoadedSupportPolicy,
    source_registry: dict[str, dict[str, Any]],
    ontology_rules: dict[str, Any],
    entity_mappings: Iterable[EntityMappingVersion],
    body_to_sources: dict[str, list[dict[str, Any]]] | None = None,
    claim_evidence: dict[str, dict[str, Any]] | None = None,
    existing_facts: Iterable[FactVersion] | None = None,
    extractor_version: str = "v1",
    entity_map_version: str = "v1",
    decided_at_real: datetime | None = None,
) -> C6AdjudicationResult:
    """Adjudicate claims under C6-SUPPORT-01 (S1, S2=A1, S3, S4)."""
    if ingested_at.tzinfo is None or ingested_at.utcoffset() is None:
        raise ValueError("ingested_at_real requires an independent timezone-aware event")
    for cid, obs in observation_times.items():
        if obs.tzinfo is None or obs.utcoffset() is None:
            raise ValueError(f"evidence_observed_at requires an explicit timezone: {cid}")

    decision_clock = (decided_at_real or ingested_at).astimezone(timezone.utc).isoformat()
    mapping_history = list(entity_mappings)
    prior_list = list(existing_facts or ())

    latest_by_logical_id: dict[str, FactVersion] = {}
    fact_by_id: dict[str, FactVersion] = {}
    for ef in prior_list:
        fact_by_id[ef.fact_version_id] = ef
        curr = latest_by_logical_id.get(ef.logical_fact_id)
        if curr is None or (ef.evidence_observed_at, ef.fact_version_id) > (
            curr.evidence_observed_at,
            curr.fact_version_id,
        ):
            latest_by_logical_id[ef.logical_fact_id] = ef

    active_regular_ceo: dict[str, list[FactVersion]] = {}
    for ef in latest_by_logical_id.values():
        if ef.relation_id == "is_CEO_of" and (ef.role_qualifier or "REGULAR") == "REGULAR" and ef.revision_type != "retraction":
            active_regular_ceo.setdefault(ef.object_id, []).append(ef)

    sorted_claims = sorted(
        claims,
        key=lambda c: (observation_times.get(c.claim_id, datetime.min.replace(tzinfo=timezone.utc)), c.claim_id),
    )

    # Pre-resolve temporal/entity/CEO batch conflicts so two competing REGULAR CEOs
    # or conflicting batch creations without a revision both go to PENDING_REVIEW.
    batch_resolved: dict[str, dict[str, Any]] = {}
    batch_regular_ceo_by_org: dict[str, list[tuple[str, str, datetime | None, datetime | None]]] = {}
    batch_creations_by_lfid: dict[str, list[tuple[str, tuple[Any, ...]]]] = {}

    for claim in sorted_claims:
        ev = dict((claim_evidence or {}).get(claim.claim_id, {}))
        obs = observation_times.get(claim.claim_id)
        if obs is None:
            continue
        subj_m = resolve_entity_mapping_at_cutoff(claim.subject_mention, mapping_history, obs)
        obj_m = resolve_entity_mapping_at_cutoff(claim.object_mention, mapping_history, obs)
        if subj_m is None or obj_m is None or subj_m.entity_map_version != obj_m.entity_map_version:
            continue
        valid_from = _parse_optional_dt(claim.valid_from_extracted, field="valid_from_extracted")
        valid_to = _parse_optional_dt(claim.valid_to_extracted, field="valid_to_extracted")
        rev_intent = _non_empty_str(ev.get("revision_type")) or (
            "retraction" if getattr(claim, "is_negative", None) is True else "creation"
        )
        lfid = compute_logical_fact_id(
            subj_m.canonical_entity_id,
            claim.relation_name,
            obj_m.canonical_entity_id,
            ontology_rules,
            key_attributes={
                "tenure_cycle_id": getattr(claim, "tenure_cycle_id", None),
                "release_edition_key": getattr(claim, "release_edition_key", None),
            },
        )
        batch_resolved[claim.claim_id] = {
            "subject_id": subj_m.canonical_entity_id,
            "object_id": obj_m.canonical_entity_id,
            "entity_map_version": subj_m.entity_map_version,
            "valid_from": valid_from,
            "valid_to": valid_to,
            "logical_fact_id": lfid,
            "revision_intent": rev_intent,
        }
        if rev_intent == "creation":
            rules = (ontology_rules or {}).get(claim.relation_name, {})
            if rules.get("symmetric"):
                s_id, o_id = sorted((subj_m.canonical_entity_id, obj_m.canonical_entity_id))
            else:
                s_id, o_id = subj_m.canonical_entity_id, obj_m.canonical_entity_id
            prop = (s_id, claim.relation_name, o_id, valid_from, valid_to, ev.get("scope"))
            batch_creations_by_lfid.setdefault(lfid, []).append((claim.claim_id, prop))
            if claim.relation_name == "is_CEO_of" and (_non_empty_str(getattr(claim, "role_qualifier", None)) or "REGULAR") == "REGULAR":
                batch_regular_ceo_by_org.setdefault(obj_m.canonical_entity_id, []).append(
                    (claim.claim_id, subj_m.canonical_entity_id, valid_from, valid_to)
                )

    conflicted_claim_reasons: dict[str, str] = {}
    for lfid, entries in batch_creations_by_lfid.items():
        if len({prop for _, prop in entries}) > 1:
            for cid, _ in entries:
                conflicted_claim_reasons[cid] = "REVISION_CONFLICT_PENDING_APPROVED_POLICY"
    for org_id, ceo_entries in batch_regular_ceo_by_org.items():
        for i, (cid_a, subj_a, s_a, e_a) in enumerate(ceo_entries):
            for cid_b, subj_b, s_b, e_b in ceo_entries[i + 1 :]:
                if subj_a != subj_b and _intervals_can_overlap(s_a, e_a, s_b, e_b):
                    conflicted_claim_reasons[cid_a] = "AMBIGUOUS_INCUMBENCY_CONFLICT"
                    conflicted_claim_reasons[cid_b] = "AMBIGUOUS_INCUMBENCY_CONFLICT"

    accepted: list[FactVersion] = []
    review_queue: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    support_events: list[dict[str, Any]] = []

    def _queue_pending(
        claim: Claim,
        reason: str,
        *,
        logical_fact_id: str = "",
        origin_ids: tuple[str, ...] = (),
        provisional_fact: FactVersion | None = None,
    ) -> None:
        item: dict[str, Any] = {"claim_id": claim.claim_id, "reason": reason, "claim": claim}
        if provisional_fact is not None:
            item["provisional_fact"] = provisional_fact
        review_queue.append(item)
        decisions.append({
            "decision_id": stable_id("decision", {"claim_id": claim.claim_id, "reason": reason, "status": "PENDING_REVIEW"}),
            "claim_id": claim.claim_id,
            "fact_version_id": getattr(provisional_fact, "fact_version_id", "") if provisional_fact else "",
            "logical_fact_id": logical_fact_id,
            "decision_type": "PENDING_REVIEW",
            "acceptance_mode": None,
            "policy_id": support_policy.policy_id,
            "policy_version": support_policy.policy_version,
            "policy_sha256": support_policy.policy_sha256,
            "basis_ref": "",
            "sufficient_support_claim_ids": [],
            "independent_origin_ids": list(origin_ids),
            "reviewer_id": None,
            "rule_id": f"c6_{reason.lower()}",
            "decider": support_policy.policy_version,
            "evaluated_at_real": decision_clock,
            "reason": reason,
        })

    for claim in sorted_claims:
        ev = dict((claim_evidence or {}).get(claim.claim_id, {}))
        observed_at = observation_times.get(claim.claim_id)
        if observed_at is None:
            _queue_pending(claim, "EVIDENCE_TIME_UNAVAILABLE")
            continue

        if bool(getattr(claim, "valid_from_inferred", False)) and not _non_empty_str(claim.valid_from_extracted):
            raise ContractError(f"Claim {claim.claim_id} sets valid_from_inferred=True with missing valid_from.")

        resolved = batch_resolved.get(claim.claim_id)
        if resolved is None:
            subj_m = resolve_entity_mapping_at_cutoff(claim.subject_mention, mapping_history, observed_at)
            obj_m = resolve_entity_mapping_at_cutoff(claim.object_mention, mapping_history, observed_at)
            if subj_m is None or obj_m is None:
                _queue_pending(claim, "UNRESOLVED_ENTITY")
            else:
                _queue_pending(claim, "MAPPING_VERSION_CONFLICT_PENDING_POLICY")
            continue

        if not _non_empty_str(ev.get("evidence_time_basis")):
            _queue_pending(claim, "MISSING_TEMPORAL_EVIDENCE_BASIS", logical_fact_id=resolved["logical_fact_id"])
            continue

        lfid = resolved["logical_fact_id"]
        subject_id = resolved["subject_id"]
        object_id = resolved["object_id"]
        valid_from = resolved["valid_from"]
        valid_to = resolved["valid_to"]
        rev_intent = resolved["revision_intent"]

        if rev_intent not in ALLOWED_REVISION_TYPES:
            _queue_pending(claim, "INVALID_REVISION_TYPE", logical_fact_id=lfid)
            continue

        rel_policy = support_policy.relation_policies.get(claim.relation_name)
        if rel_policy is None:
            _queue_pending(claim, "UNREGISTERED_RELATION", logical_fact_id=lfid)
            continue

        supports = _resolve_claim_supports(
            claim,
            observed_at=observed_at,
            body_to_sources=body_to_sources,
            evidence=ev,
        )
        # Validate every contributing publisher is registered & enabled in source_registry (never WHITELIST_SOURCES).
        unregistered = []
        for s_rec in supports:
            pub_id = _non_empty_str(s_rec.get("publisher_source_id")) or ""
            reg_entry = source_registry.get(pub_id)
            if not reg_entry or not bool(reg_entry.get("enabled", False)):
                unregistered.append(pub_id)
        if unregistered:
            _queue_pending(claim, "UNREGISTERED_OR_DISABLED_SOURCE", logical_fact_id=lfid)
            continue

        group_supports = list(ev.get("group_supports") or supports)
        independence = evaluate_source_independence(group_supports, policy=support_policy)
        if independence.status == "UNKNOWN":
            _queue_pending(claim, independence.reason, logical_fact_id=lfid)
            continue

        assertion_status = resolve_assertion_status(claim, evidence=ev)
        policy_failure = _check_relation_and_a1(
            claim,
            rel_policy=rel_policy,
            policy=support_policy,
            evidence=ev,
            assertion_status=assertion_status,
            revision_intent=rev_intent,
        )
        if policy_failure is not None:
            _queue_pending(claim, policy_failure, logical_fact_id=lfid, origin_ids=independence.origin_ids)
            continue

        if claim.claim_id in conflicted_claim_reasons:
            _queue_pending(
                claim,
                conflicted_claim_reasons[claim.claim_id],
                logical_fact_id=lfid,
                origin_ids=independence.origin_ids,
            )
            continue

        # Reviewer override or Policy auto-accept path (S3)
        reviewer_accept = ev.get("reviewer_accept")
        if isinstance(reviewer_accept, dict) and reviewer_accept.get("decision") == "accept":
            rev_id = _non_empty_str(reviewer_accept.get("reviewer_id"))
            rev_basis = _non_empty_str(reviewer_accept.get("basis_ref"))
            rev_claims = reviewer_accept.get("sufficient_support_claim_ids")
            if not rev_id or not rev_basis or not isinstance(rev_claims, list) or claim.claim_id not in rev_claims:
                _queue_pending(claim, "INVALID_REVIEWER_ACCEPTANCE", logical_fact_id=lfid, origin_ids=independence.origin_ids)
                continue
            acceptance_mode = "REVIEWER_ACCEPT"
            reviewer_id: str | None = rev_id
            basis_ref = rev_basis
            sufficient_ids = list(rev_claims)
        else:
            min_origins = int(rel_policy.get("min_independent_origins", 1))
            if len(independence.origin_ids) < min_origins:
                _queue_pending(
                    claim,
                    "INSUFFICIENT_INDEPENDENT_ORIGINS",
                    logical_fact_id=lfid,
                    origin_ids=independence.origin_ids,
                )
                continue
            acceptance_mode = "POLICY_AUTO_ACCEPT"
            reviewer_id = None
            basis_ref = f"{support_policy.policy_id}:{support_policy.policy_version}:{support_policy.policy_sha256[:12]}"
            sufficient_ids = [claim.claim_id]

        prior_fact = latest_by_logical_id.get(lfid)
        supersedes_id = _non_empty_str(ev.get("supersedes_version_id"))

        # S4 Revision validation
        if rev_intent != "creation":
            rev_basis_ref = _non_empty_str(ev.get("revision_basis_ref"))
            parent = fact_by_id.get(supersedes_id) if supersedes_id else None
            if parent is None or parent.logical_fact_id != lfid or not rev_basis_ref:
                _queue_pending(
                    claim,
                    "REVISION_MISSING_EVIDENCE_OR_PARENT",
                    logical_fact_id=lfid,
                    origin_ids=independence.origin_ids,
                )
                continue
            if parent.evidence_observed_at > observed_at:
                _queue_pending(
                    claim,
                    "REVISION_PARENT_OBSERVED_AFTER_CHILD",
                    logical_fact_id=lfid,
                    origin_ids=independence.origin_ids,
                )
                continue
            if rev_intent == "closure" and valid_to is None:
                _queue_pending(
                    claim,
                    "CLOSURE_MISSING_VALID_TO",
                    logical_fact_id=lfid,
                    origin_ids=independence.origin_ids,
                )
                continue
            if rev_intent in {"correction", "retraction"} and not _non_empty_str(
                ev.get("negation_or_replacement_evidence") or rev_basis_ref
            ):
                _queue_pending(
                    claim,
                    "REVISION_MISSING_REPLACEMENT_EVIDENCE",
                    logical_fact_id=lfid,
                    origin_ids=independence.origin_ids,
                )
                continue

        # S4 Corroborating support on existing active FactVersion -> append-only source_support_events
        elif prior_fact is not None:
            prior_key = _canonical_prop_and_bounds(prior_fact, ontology_rules)
            rules = (ontology_rules or {}).get(claim.relation_name, {})
            if rules.get("symmetric"):
                s_id, o_id = sorted((subject_id, object_id))
            else:
                s_id, o_id = subject_id, object_id
            curr_key = (s_id, claim.relation_name, o_id, valid_from, valid_to, ev.get("scope"))
            if prior_key == curr_key and prior_fact.revision_type != "retraction":
                event_id = stable_id(
                    "supportevent",
                    {
                        "logical_fact_id": lfid,
                        "claim_id": claim.claim_id,
                        "prior_fact_version_id": prior_fact.fact_version_id,
                        "origins": list(independence.origin_ids),
                    },
                )
                support_events.append({
                    "support_event_id": event_id,
                    "LogicalFactID": lfid,
                    "claim_ids": [claim.claim_id],
                    "independent_origin_ids": list(independence.origin_ids),
                    "event_type": support_policy.support_and_revision.get("corroboration_event_type", "CORROBORATION"),
                    "available_at": observed_at.isoformat(),
                    "reviewer_id": reviewer_id or support_policy.policy_version,
                    "basis_ref": basis_ref,
                    "basis_sha256": support_policy.policy_sha256,
                })
                decisions.append({
                    "decision_id": stable_id("decision", {"claim_id": claim.claim_id, "support_event_id": event_id}),
                    "claim_id": claim.claim_id,
                    "fact_version_id": prior_fact.fact_version_id,
                    "logical_fact_id": lfid,
                    "decision_type": "ACCEPT_SUPPORT_EVENT",
                    "support_event_id": event_id,
                    "acceptance_mode": acceptance_mode,
                    "policy_id": support_policy.policy_id,
                    "policy_version": support_policy.policy_version,
                    "policy_sha256": support_policy.policy_sha256,
                    "basis_ref": basis_ref,
                    "sufficient_support_claim_ids": sufficient_ids,
                    "independent_origin_ids": list(independence.origin_ids),
                    "reviewer_id": reviewer_id,
                    "rule_id": f"c6_{acceptance_mode.lower()}_corroboration",
                    "decider": reviewer_id or support_policy.policy_version,
                    "evaluated_at_real": decision_clock,
                    "reason": "Append-only corroboration support recorded without mutating prior FactVersion",
                })
                continue

            _queue_pending(
                claim,
                "CONFLICTING_EVIDENCE_WITHOUT_REVISION_BASIS",
                logical_fact_id=lfid,
                origin_ids=independence.origin_ids,
            )
            continue

        # Check is_CEO_of overlapping REGULAR tenure against active existing/accepted REGULAR holders
        if claim.relation_name == "is_CEO_of" and (getattr(claim, "role_qualifier", None) or "REGULAR") == "REGULAR":
            existing_holders = active_regular_ceo.get(object_id, [])
            if any(
                h.subject_id != subject_id
                and _intervals_can_overlap(h.valid_from, h.valid_to, valid_from, valid_to)
                for h in existing_holders
            ):
                _queue_pending(
                    claim,
                    "AMBIGUOUS_INCUMBENCY_CONFLICT",
                    logical_fact_id=lfid,
                    origin_ids=independence.origin_ids,
                )
                continue

        # Select latest as-of support, tie-breaking by retrieval_id then provenance_id (Q4 / C3-Q4-01)
        latest_obs = max(rec["evidence_observed_at"] for rec in supports)
        winner = min(
            (rec for rec in supports if rec["evidence_observed_at"] == latest_obs),
            key=lambda rec: (str(rec["retrieval_id"]), str(rec["provenance_id"])),
        )

        fact_version_id = f"{lfid}_{claim.claim_id}"
        announced_raw = getattr(claim, "announced_at_extracted", None)
        announced_at = _parse_optional_dt(announced_raw, field="announced_at_extracted") if announced_raw else None
        fact = FactVersion(
            fact_version_id=fact_version_id,
            logical_fact_id=lfid,
            subject_id=subject_id,
            relation_id=claim.relation_name,
            object_id=object_id,
            valid_from=valid_from,
            valid_to=valid_to,
            evidence_observed_at=observed_at,
            ingested_at_real=ingested_at,
            supersedes_version_id=supersedes_id if rev_intent != "creation" else None,
            revision_type=rev_intent,
            source_id=str(winner.get("publisher_source_id") or claim.source_id),
            source_url=str(winner.get("source_url") or f"internal://{claim.source_id}"),
            evidence_span_start=claim.evidence_span_start,
            evidence_span_end=claim.evidence_span_end,
            evidence_text_hash=claim.evidence_text_hash,
            extractor_version=extractor_version,
            entity_map_version=resolved["entity_map_version"],
            confidence=None,
            adjudication_status="AUTO_ACCEPTED" if acceptance_mode == "POLICY_AUTO_ACCEPT" else "REVIEWER_ACCEPTED",
            supporting_claim_ids=tuple(sorted(set(sufficient_ids))),
            evidence_time_basis=str(ev["evidence_time_basis"]),
            event_stage=getattr(claim, "event_stage", None),
            org_role=getattr(claim, "org_role", None),
            role_qualifier=getattr(claim, "role_qualifier", None),
            tenure_cycle_id=getattr(claim, "tenure_cycle_id", None),
            release_edition_key=getattr(claim, "release_edition_key", None),
            announced_at=announced_at,
            valid_from_inferred=bool(getattr(claim, "valid_from_inferred", False)),
            ontology_version=getattr(claim, "ontology_version", "") or "",
            logical_fact_id_rule_version=LOGICAL_FACT_ID_RULE_VERSION,
            assertion_status=assertion_status,
        )
        accepted.append(fact)
        fact_by_id[fact.fact_version_id] = fact
        latest_by_logical_id[lfid] = fact
        if fact.relation_id == "is_CEO_of" and (fact.role_qualifier or "REGULAR") == "REGULAR" and fact.revision_type != "retraction":
            active_regular_ceo[object_id] = [
                h for h in active_regular_ceo.get(object_id, []) if h.fact_version_id != fact.supersedes_version_id
            ] + [fact]

        decisions.append({
            "decision_id": stable_id("decision", {"claim_id": claim.claim_id, "fact_version_id": fact.fact_version_id}),
            "claim_id": claim.claim_id,
            "fact_version_id": fact.fact_version_id,
            "logical_fact_id": lfid,
            "decision_type": "ACCEPTED",
            "acceptance_mode": acceptance_mode,
            "policy_id": support_policy.policy_id,
            "policy_version": support_policy.policy_version,
            "policy_sha256": support_policy.policy_sha256,
            "basis_ref": basis_ref,
            "sufficient_support_claim_ids": list(fact.supporting_claim_ids),
            "independent_origin_ids": list(independence.origin_ids),
            "reviewer_id": reviewer_id,
            "rule_id": f"c6_{acceptance_mode.lower()}",
            "decider": reviewer_id or support_policy.policy_version,
            "evaluated_at_real": decision_clock,
            "reason": f"Accepted under {support_policy.policy_id} ({acceptance_mode})",
        })

    return C6AdjudicationResult(
        accepted_facts=accepted,
        review_queue=review_queue,
        decisions=decisions,
        support_events=support_events,
        policy_version=support_policy.policy_version,
        policy_sha256=support_policy.policy_sha256,
    )
