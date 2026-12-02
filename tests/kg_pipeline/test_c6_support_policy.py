"""Acceptance and regression tests for C6-SUPPORT-01 (S1, S2=A1, S3, S4)."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from kg_pipeline import adjudicate as adjudicate_runner
from kg_pipeline.acceptance_contract import PublicContract
from kg_pipeline.adjudicate import _approved_temporal_inputs, run_adjudication
from kg_pipeline.adjudication import (
    adjudicate_claims,
    adjudicate_claims_c6,
    evaluate_source_independence,
    load_c6_support_policy,
    load_source_registry,
)
from kg_pipeline.contracts import CONTRACT_VERSION, make_row
from kg_pipeline.hashing import stable_id
from kg_pipeline.storage import write_parquet_immutable
from kg_pipeline.support_policy import resolve_assertion_status
from temporal.schema import ClaimCandidate, ContractError, EntityMappingVersion
from temporal.snapshot import build_snapshot_edges_and_support

ROOT = Path(__file__).resolve().parents[2]


def _dt(year: int, month: int, day: int, hour: int = 0) -> datetime:
    return datetime(year, month, day, hour, 0, 0, tzinfo=timezone.utc)


def _base_mappings(available_at: datetime) -> list[EntityMappingVersion]:
    return [
        EntityMappingVersion(
            entity_mapping_id="map_org_a",
            mention="CongTyA",
            canonical_entity_id="org_a",
            mapping_available_at=available_at,
            entity_map_version="map-v2",
            mapping_basis="registry-v2",
        ),
        EntityMappingVersion(
            entity_mapping_id="map_org_b",
            mention="CongTyB",
            canonical_entity_id="org_b",
            mapping_available_at=available_at,
            entity_map_version="map-v2",
            mapping_basis="registry-v2",
        ),
        EntityMappingVersion(
            entity_mapping_id="map_per_x",
            mention="OngX",
            canonical_entity_id="per_x",
            mapping_available_at=available_at,
            entity_map_version="map-v2",
            mapping_basis="registry-v2",
        ),
        EntityMappingVersion(
            entity_mapping_id="map_per_y",
            mention="BaY",
            canonical_entity_id="per_y",
            mapping_available_at=available_at,
            entity_map_version="map-v2",
            mapping_basis="registry-v2",
        ),
        EntityMappingVersion(
            entity_mapping_id="map_model_m",
            mention="ModelM",
            canonical_entity_id="model_m",
            mapping_available_at=available_at,
            entity_map_version="map-v2",
            mapping_basis="registry-v2",
        ),
        EntityMappingVersion(
            entity_mapping_id="map_model_m2",
            mention="ModelM2",
            canonical_entity_id="model_m2",
            mapping_available_at=available_at,
            entity_map_version="map-v2",
            mapping_basis="registry-v2",
        ),
    ]


def _ontology_rules() -> dict[str, dict]:
    return {
        "developed_by": {"logical_key": ["subject", "relation", "object"]},
        "released_by": {"logical_key": ["subject", "relation", "object", "release_edition_key"]},
        "is_CEO_of": {"logical_key": ["subject", "relation", "object", "tenure_cycle_id"]},
        "integrated_into": {"logical_key": ["subject", "relation", "object"]},
        "acquired_by": {"logical_key": ["subject", "relation", "object"]},
        "version_of": {"logical_key": ["subject", "relation", "object"]},
        "succeeded_by": {"logical_key": ["subject", "relation", "object"]},
        "partners_with": {"logical_key": ["subject", "relation", "object"], "symmetric": True},
        "invested_in": {"logical_key": ["subject", "relation", "object"]},
        "based_on": {"logical_key": ["subject", "relation", "object"]},
        "works_at": {"logical_key": ["subject", "relation", "object"]},
    }


def _claim(
    cid: str,
    rel: str,
    subj: str,
    obj: str,
    *,
    bv_id: str = "bv_vnexpress",
    valid_from: str | None = None,
    valid_to: str | None = None,
    is_negative: bool = False,
    is_speculative: bool = False,
    event_stage: str | None = None,
    org_role: str | None = None,
    role_qualifier: str | None = None,
    tenure_cycle_id: str | None = None,
    release_edition_key: str | None = None,
) -> ClaimCandidate:
    return ClaimCandidate(
        claim_id=cid,
        body_variant_id=bv_id,
        subject_mention=subj,
        relation_name=rel,
        object_mention=obj,
        evidence_span_start=0,
        evidence_span_end=24,
        evidence_text_hash=f"hash_{cid}",
        valid_from_extracted=valid_from,
        valid_to_extracted=valid_to,
        is_negative=is_negative,
        is_speculative=is_speculative,
        event_stage=event_stage,
        org_role=org_role,
        role_qualifier=role_qualifier,
        tenure_cycle_id=tenure_cycle_id,
        release_edition_key=release_edition_key,
        ontology_version="2.0",
    )


def test_c6_s1_source_independence_scmp_collapse_multi_origin_and_unknown():
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")

    # 1. Multiple URLs/retrievals of the same publisher collapse to max 1 origin.
    same_pub = evaluate_source_independence(
        [
            {
                "claim_id": "c1",
                "provenance_id": "p1",
                "retrieval_id": "r1",
                "publisher_source_id": "vnexpress_sohoa",
                "source_url": "https://vnexpress.net/bai-1.html",
            },
            {
                "claim_id": "c2",
                "provenance_id": "p2",
                "retrieval_id": "r2",
                "publisher_source_id": "vnexpress_sohoa",
                "source_url": "https://vnexpress.net/bai-1.html?utm=rss",
            },
        ],
        policy=policy,
    )
    assert same_pub.status == "COLLAPSED_SAME_ORIGIN"
    assert len(same_pub.origin_ids) == 1
    assert same_pub.origin_ids == ("publisher:vnexpress_sohoa",)

    # 2. Two outlets (vnexpress + tuoitre) both citing SCMP -> collapse to 1 origin.
    scmp_shared = evaluate_source_independence(
        [
            {
                "claim_id": "c_vne",
                "provenance_id": "p_vne",
                "retrieval_id": "r_vne",
                "publisher_source_id": "vnexpress_sohoa",
                "source_url": "https://vnexpress.net/robot-heis.html",
                "upstream_origin_id": "wire:scmp",
                "origin_basis_ref": "wire_citation_scmp_v1",
            },
            {
                "claim_id": "c_tto",
                "provenance_id": "p_tto",
                "retrieval_id": "r_tto",
                "publisher_source_id": "tuoitre_congnghe",
                "source_url": "https://tuoitre.vn/robot-heis.htm",
                "upstream_origin_id": "wire:scmp",
                "origin_basis_ref": "wire_citation_scmp_v1",
            },
        ],
        policy=policy,
    )
    assert scmp_shared.status == "COLLAPSED_SAME_ORIGIN"
    assert scmp_shared.origin_ids == ("upstream:wire:scmp",)
    assert len(scmp_shared.origin_id_by_key) == 2

    # 3. Two independent outlets with origin_basis_ref attesting separate chains -> 2 origins.
    independent_two = evaluate_source_independence(
        [
            {
                "claim_id": "c_vne",
                "provenance_id": "p_vne",
                "retrieval_id": "r_vne",
                "publisher_source_id": "vnexpress_sohoa",
                "source_url": "https://vnexpress.net/ai-event.html",
                "origin_basis_ref": "independent_reporting_vne_event_doc",
            },
            {
                "claim_id": "c_tto",
                "provenance_id": "p_tto",
                "retrieval_id": "r_tto",
                "publisher_source_id": "tuoitre_congnghe",
                "source_url": "https://tuoitre.vn/ai-event.htm",
                "origin_basis_ref": "independent_reporting_tto_interview",
            },
        ],
        policy=policy,
    )
    assert independent_two.status == "RESOLVED_MULTI_ORIGIN"
    assert independent_two.origin_ids == ("publisher:tuoitre_congnghe", "publisher:vnexpress_sohoa")

    # 4. Same event / shared story_group_id without approved copy basis -> UNKNOWN (never summed to 2).
    unapproved_group = evaluate_source_independence(
        [
            {
                "claim_id": "c_vne",
                "provenance_id": "p_vne",
                "retrieval_id": "r_vne",
                "publisher_source_id": "vnexpress_sohoa",
                "story_group_id": "sg_unreviewed",
            },
            {
                "claim_id": "c_tto",
                "provenance_id": "p_tto",
                "retrieval_id": "r_tto",
                "publisher_source_id": "tuoitre_congnghe",
                "story_group_id": "sg_unreviewed",
            },
        ],
        policy=policy,
    )
    assert unapproved_group.status == "UNKNOWN"
    assert unapproved_group.origin_ids == ()

    missing_basis = evaluate_source_independence(
        [
            {"claim_id": "c1", "provenance_id": "p1", "publisher_source_id": "vnexpress_sohoa"},
            {"claim_id": "c2", "provenance_id": "p2", "publisher_source_id": "tuoitre_congnghe"},
        ],
        policy=policy,
    )
    assert missing_basis.status == "UNKNOWN"
    assert missing_basis.origin_ids == ()


def test_c6_s2_a1_both_directions_same_outlet_and_group2_guards():
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")
    registry = load_source_registry(ROOT / "config" / "sources.yaml")
    mappings = _base_mappings(_dt(2025, 1, 1))
    obs = _dt(2025, 5, 1)
    ing = _dt(2025, 5, 2)
    rules = _ontology_rules()

    sources = {
        "bv_vne_direct": [{
            "publisher_source_id": "vnexpress_sohoa",
            "source_url": "https://vnexpress.net/ceo-confirmed.html",
            "retrieval_id": "ret_vne_1",
        }],
        "bv_vne_rumor": [{
            "publisher_source_id": "vnexpress_sohoa",
            "source_url": "https://vnexpress.net/ceo-rumor.html",
            "retrieval_id": "ret_vne_2",
        }],
        "bv_vne_ma_neg": [{
            "publisher_source_id": "vnexpress_sohoa",
            "source_url": "https://vnexpress.net/ma-negotiating.html",
            "retrieval_id": "ret_vne_3",
        }],
        "bv_vne_former": [{
            "publisher_source_id": "vnexpress_sohoa",
            "source_url": "https://vnexpress.net/former-ceo.html",
            "retrieval_id": "ret_vne_4",
        }],
    }

    c_direct = _claim(
        "c_direct_ceo", "is_CEO_of", "OngX", "CongTyA",
        bv_id="bv_vne_direct", valid_from="2025-05-01T00:00:00+00:00",
        role_qualifier="REGULAR", tenure_cycle_id="cycle_2025",
    )
    c_rumor = _claim(
        "c_rumor_ceo", "is_CEO_of", "BaY", "CongTyB",
        bv_id="bv_vne_rumor", valid_from="2025-05-01T00:00:00+00:00",
        role_qualifier="REGULAR", tenure_cycle_id="cycle_b_2025",
    )
    c_negotiating = _claim(
        "c_ma_negotiating", "acquired_by", "CongTyA", "CongTyB",
        bv_id="bv_vne_ma_neg", event_stage="NEGOTIATING",
    )
    c_former = _claim(
        "c_former_ceo", "is_CEO_of", "BaY", "CongTyB",
        bv_id="bv_vne_former", role_qualifier="REGULAR", tenure_cycle_id="cycle_former",
        event_stage="FORMER",
    )

    result = adjudicate_claims_c6(
        claims=[c_direct, c_rumor, c_negotiating, c_former],
        observation_times={c.claim_id: obs for c in (c_direct, c_rumor, c_negotiating, c_former)},
        ingested_at=ing,
        support_policy=policy,
        source_registry=registry,
        ontology_rules=rules,
        entity_mappings=mappings,
        body_to_sources=sources,
        claim_evidence={
            "c_direct_ceo": {
                "evidence_time_basis": "published_at_verified",
                "attestation_type": "OFFICIAL_STATEMENT",
                "attesting_actor": "CongTyA Board Resolution 05/2025",
                "attestation_basis_ref": "span_quote_official_filing_01",
            },
            "c_rumor_ceo": {
                "evidence_time_basis": "published_at_verified",
                "attestation_type": "RUMOR",
            },
            "c_ma_negotiating": {
                "evidence_time_basis": "published_at_verified",
                "attestation_type": "NAMED_SPEAKER_CONFIRMATION",
                "attesting_actor": "CEO OngX",
                "attestation_basis_ref": "span_quote_talks_02",
            },
            "c_former_ceo": {
                "evidence_time_basis": "published_at_verified",
                "attestation_type": "NAMED_SPEAKER_CONFIRMATION",
                "attesting_actor": "CongTyB spokesperson",
                "attestation_basis_ref": "span_quote_former_03",
                "is_former_holder": True,
            },
        },
    )

    assert len(result.accepted_facts) == 1
    assert result.accepted_facts[0].fact_version_id.endswith("_c_direct_ceo")
    assert result.accepted_facts[0].source_id == "vnexpress_sohoa"
    assert result.accepted_facts[0].adjudication_status == "AUTO_ACCEPTED"

    review_by_cid = {r["claim_id"]: r["reason"] for r in result.review_queue}
    assert review_by_cid == {
        "c_rumor_ceo": "RUMOR_OR_UNATTESTED_CLAIM",
        "c_ma_negotiating": "INCOMPLETE_OR_DISALLOWED_EVENT_STAGE",
        "c_former_ceo": "FORMER_HOLDER_NOT_ACTIVE_INCUMBENCY",
    }

    dec_by_cid = {d["claim_id"]: d for d in result.decisions}
    assert dec_by_cid["c_direct_ceo"]["acceptance_mode"] == "POLICY_AUTO_ACCEPT"
    assert dec_by_cid["c_direct_ceo"]["policy_version"] == policy.policy_version
    assert dec_by_cid["c_direct_ceo"]["policy_sha256"] == policy.policy_sha256
    assert dec_by_cid["c_direct_ceo"]["sufficient_support_claim_ids"] == ["c_direct_ceo"]


def test_c6_s2_two_overlapping_regular_ceos_both_go_pending():
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")
    registry = load_source_registry(ROOT / "config" / "sources.yaml")
    mappings = _base_mappings(_dt(2025, 1, 1))
    rules = _ontology_rules()
    sources = {
        "bv_vne": [{"publisher_source_id": "vnexpress_sohoa", "source_url": "https://vnexpress.net/ceo1", "retrieval_id": "r1"}],
        "bv_tto": [{"publisher_source_id": "tuoitre_congnghe", "source_url": "https://tuoitre.vn/ceo2", "retrieval_id": "r2"}],
    }
    c1 = _claim(
        "c_ceo_x", "is_CEO_of", "OngX", "CongTyA",
        bv_id="bv_vne", valid_from="2025-04-01T00:00:00+00:00",
        role_qualifier="REGULAR", tenure_cycle_id="cycle_x",
    )
    c2 = _claim(
        "c_ceo_y", "is_CEO_of", "BaY", "CongTyA",
        bv_id="bv_tto", valid_from="2025-05-01T00:00:00+00:00",
        role_qualifier="REGULAR", tenure_cycle_id="cycle_y",
    )

    res = adjudicate_claims_c6(
        claims=[c1, c2],
        observation_times={"c_ceo_x": _dt(2025, 4, 2), "c_ceo_y": _dt(2025, 5, 2)},
        ingested_at=_dt(2025, 5, 3),
        support_policy=policy,
        source_registry=registry,
        ontology_rules=rules,
        entity_mappings=mappings,
        body_to_sources=sources,
        claim_evidence={
            "c_ceo_x": {
                "evidence_time_basis": "published_at_verified",
                "attestation_type": "OFFICIAL_STATEMENT",
                "attesting_actor": "CongTyA",
                "attestation_basis_ref": "doc_1",
            },
            "c_ceo_y": {
                "evidence_time_basis": "published_at_verified",
                "attestation_type": "OFFICIAL_STATEMENT",
                "attesting_actor": "CongTyA",
                "attestation_basis_ref": "doc_2",
            },
        },
    )

    assert res.accepted_facts == []
    assert {r["claim_id"]: r["reason"] for r in res.review_queue} == {
        "c_ceo_x": "AMBIGUOUS_INCUMBENCY_CONFLICT",
        "c_ceo_y": "AMBIGUOUS_INCUMBENCY_CONFLICT",
    }


def test_c6_s4_corroborating_support_emits_append_only_event_and_preserves_kge_edge_count():
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")
    registry = load_source_registry(ROOT / "config" / "sources.yaml")
    mappings = _base_mappings(_dt(2025, 1, 1))
    rules = _ontology_rules()
    sources = {
        "bv_vne": [{"publisher_source_id": "vnexpress_sohoa", "source_url": "https://vnexpress.net/rel-1", "retrieval_id": "r1"}],
        "bv_tto": [{"publisher_source_id": "tuoitre_congnghe", "source_url": "https://tuoitre.vn/rel-2", "retrieval_id": "r2"}],
    }
    c1 = _claim(
        "c_rel_vne", "released_by", "ModelM", "CongTyA",
        bv_id="bv_vne", valid_from="2025-05-01T00:00:00+00:00",
        event_stage="COMPLETED", org_role="PUBLISHER", release_edition_key="v1.0",
    )
    c2 = _claim(
        "c_rel_tto", "released_by", "ModelM", "CongTyA",
        bv_id="bv_tto", valid_from="2025-05-01T00:00:00+00:00",
        event_stage="COMPLETED", org_role="PUBLISHER", release_edition_key="v1.0",
    )

    initial = adjudicate_claims_c6(
        claims=[c1],
        observation_times={"c_rel_vne": _dt(2025, 5, 1)},
        ingested_at=_dt(2025, 5, 2),
        support_policy=policy,
        source_registry=registry,
        ontology_rules=rules,
        entity_mappings=mappings,
        body_to_sources=sources,
        claim_evidence={"c_rel_vne": {"evidence_time_basis": "published_at_verified"}},
    )
    assert len(initial.accepted_facts) == 1
    prior_fact = initial.accepted_facts[0]
    snapshot_before, _, _ = build_snapshot_edges_and_support(
        [prior_fact], cutoff=_dt(2025, 5, 10), entity_mappings=mappings, ontology_rules=rules, ontology_version="2.0"
    )
    assert len(snapshot_before) == 1

    followup = adjudicate_claims_c6(
        claims=[c2],
        observation_times={"c_rel_tto": _dt(2025, 5, 4)},
        ingested_at=_dt(2025, 5, 5),
        support_policy=policy,
        source_registry=registry,
        ontology_rules=rules,
        entity_mappings=mappings,
        body_to_sources=sources,
        claim_evidence={
            "c_rel_tto": {
                "evidence_time_basis": "published_at_verified",
                "origin_basis_ref": "independent_report_tto",
            }
        },
        existing_facts=[prior_fact],
    )

    # S4: prior FactVersion stays immutable, no extra FactVersion, 1 append-only support event, KGE edge count unchanged.
    assert followup.accepted_facts == []
    assert followup.review_queue == []
    assert prior_fact.supporting_claim_ids == ("c_rel_vne",)
    assert len(followup.support_events) == 1
    event = followup.support_events[0]
    assert event["LogicalFactID"] == prior_fact.logical_fact_id
    assert event["claim_ids"] == ["c_rel_tto"]
    assert event["independent_origin_ids"] == ["publisher:tuoitre_congnghe"]
    assert event["event_type"] == "CORROBORATION"

    # Validate support event row against candidate v3 typed PublicContract schema.
    v3_contract = PublicContract.load(ROOT / "docs" / "audit" / "m1_acceptance_design_v3" / "schema_1_1_candidate.yaml")
    v3_contract.validate("source_support_events", followup.support_events)

    snapshot_after, _, _ = build_snapshot_edges_and_support(
        [prior_fact, *followup.accepted_facts],
        cutoff=_dt(2025, 5, 10),
        entity_mappings=mappings,
        ontology_rules=rules,
        ontology_version="2.0",
    )
    assert len(snapshot_after) == len(snapshot_before) == 1


def test_c6_s4_revision_requires_parent_and_evidence_and_s3_blocks_whitelist_bypass():
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")
    registry = load_source_registry(ROOT / "config" / "sources.yaml")
    mappings = _base_mappings(_dt(2025, 1, 1))
    rules = _ontology_rules()
    sources = {
        "bv_vne": [{"publisher_source_id": "vnexpress_sohoa", "source_url": "https://vnexpress.net/ver", "retrieval_id": "r1"}],
        "bv_wl": [{"publisher_source_id": "trusted_registry_1", "source_url": "https://legacy.test/wl", "retrieval_id": "r2"}],
    }

    c_base = _claim("c_base", "version_of", "ModelM2", "ModelM", bv_id="bv_vne")
    c_wl = _claim("c_wl", "based_on", "ModelM2", "ModelM", bv_id="bv_wl")
    c_no_time_basis = _claim("c_no_tb", "succeeded_by", "ModelM", "ModelM2", bv_id="bv_vne")

    res_init = adjudicate_claims(
        [c_base, c_wl, c_no_time_basis],
        {"c_base": _dt(2025, 5, 1), "c_wl": _dt(2025, 5, 1), "c_no_tb": _dt(2025, 5, 1)},
        _dt(2025, 5, 2),
        {},
        body_to_sources=sources,
        ontology_rules=rules,
        entity_mappings=mappings,
        support_policy=policy,
        source_registry=registry,
        claim_evidence={
            "c_base": {"evidence_time_basis": "published_at_verified"},
            "c_wl": {"evidence_time_basis": "published_at_verified"},
            "c_no_tb": {},
        },
    )
    accepted_init, review_init = res_init
    assert [f.supporting_claim_ids for f in accepted_init] == [("c_base",)]
    # S3: hardcoded WHITELIST_SOURCES ("trusted_registry_1") has no authority unless in source_registry;
    # missing temporal evidence_time_basis stays pending.
    assert {r["claim_id"]: r["reason"] for r in review_init} == {
        "c_wl": "UNREGISTERED_OR_DISABLED_SOURCE",
        "c_no_tb": "MISSING_TEMPORAL_EVIDENCE_BASIS",
    }

    prior_fact = accepted_init[0]
    c_bad_rev = _claim("c_bad_rev", "version_of", "ModelM2", "ModelM", bv_id="bv_vne", is_negative=True)
    c_bad_closure = _claim("c_bad_close", "version_of", "ModelM2", "ModelM", bv_id="bv_vne")
    c_good_retract = _claim("c_retract", "version_of", "ModelM2", "ModelM", bv_id="bv_vne", is_negative=True)

    res_rev = adjudicate_claims_c6(
        claims=[c_bad_rev, c_bad_closure, c_good_retract],
        observation_times={
            "c_bad_rev": _dt(2025, 5, 3),
            "c_bad_close": _dt(2025, 5, 4),
            "c_retract": _dt(2025, 5, 5),
        },
        ingested_at=_dt(2025, 5, 6),
        support_policy=policy,
        source_registry=registry,
        ontology_rules=rules,
        entity_mappings=mappings,
        body_to_sources=sources,
        existing_facts=[prior_fact],
        claim_evidence={
            "c_bad_rev": {
                "evidence_time_basis": "published_at_verified",
                "revision_type": "retraction",
                # Missing supersedes_version_id and revision_basis_ref
            },
            "c_bad_close": {
                "evidence_time_basis": "published_at_verified",
                "revision_type": "closure",
                "supersedes_version_id": prior_fact.fact_version_id,
                "revision_basis_ref": "closure_notice_missing_valid_to",
            },
            "c_retract": {
                "evidence_time_basis": "published_at_verified",
                "revision_type": "retraction",
                "supersedes_version_id": prior_fact.fact_version_id,
                "revision_basis_ref": "official_erratum_2025_05_05",
                "negation_or_replacement_evidence": "Publisher issued erratum retracting ModelM2 version_of ModelM",
            },
        },
    )

    assert [f.revision_type for f in res_rev.accepted_facts] == ["retraction"]
    assert res_rev.accepted_facts[0].supersedes_version_id == prior_fact.fact_version_id
    assert {r["claim_id"]: r["reason"] for r in res_rev.review_queue} == {
        "c_bad_rev": "REVISION_MISSING_EVIDENCE_OR_PARENT",
        "c_bad_close": "CLOSURE_MISSING_VALID_TO",
    }


def test_c6_q7_contradiction_raises_and_stage_4_10_guard_remains_closed(tmp_path: Path):
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")
    registry = load_source_registry(ROOT / "config" / "sources.yaml")
    with pytest.raises(ContractError, match="is_negative=True and is_speculative=True"):
        _claim("c_bad_q7", "developed_by", "ModelM", "CongTyA", is_negative=True, is_speculative=True)

    c_asserted = _claim("c_ok_q7", "developed_by", "ModelM", "CongTyA", is_negative=False, is_speculative=False)
    with pytest.raises(ContractError, match="mismatched assertion_status"):
        adjudicate_claims_c6(
            claims=[c_asserted],
            observation_times={"c_ok_q7": _dt(2025, 5, 1)},
            ingested_at=_dt(2025, 5, 2),
            support_policy=policy,
            source_registry=registry,
            ontology_rules=_ontology_rules(),
            entity_mappings=_base_mappings(_dt(2025, 1, 1)),
            body_to_sources={"bv_vnexpress": [{"publisher_source_id": "vnexpress_sohoa", "source_url": "https://vnexpress.net/x", "retrieval_id": "r1"}]},
            claim_evidence={"c_ok_q7": {"evidence_time_basis": "published_at_verified", "assertion_status": "NEGATED"}},
        )

    with pytest.raises(ContractError, match="approved evidence_observed_at"):
        _approved_temporal_inputs(tmp_path / "runs/r_c6", [])


def test_c6_group1_relations_and_snapshot_projection_rules_preserved():
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")
    registry = load_source_registry(ROOT / "config" / "sources.yaml")
    mappings = _base_mappings(_dt(2025, 1, 1))
    rules = _ontology_rules()
    sources = {
        "bv_vne": [{"publisher_source_id": "vnexpress_sohoa", "source_url": "https://vnexpress.net/tech", "retrieval_id": "r1"}]
    }
    obs = _dt(2025, 5, 1)

    c_dev_ongoing = _claim("c_dev_on", "developed_by", "ModelM", "CongTyA", bv_id="bv_vne", event_stage="ONGOING")
    c_rel_announced = _claim(
        "c_rel_ann", "released_by", "ModelM", "CongTyA", bv_id="bv_vne",
        event_stage="ANNOUNCED", org_role="ANNOUNCER", release_edition_key="v2",
    )
    c_int_effective = _claim("c_int_eff", "integrated_into", "ModelM", "CongTyA", bv_id="bv_vne", event_stage="EFFECTIVE")
    c_int_ongoing = _claim("c_int_on", "integrated_into", "ModelM2", "CongTyB", bv_id="bv_vne", event_stage="ONGOING")

    res = adjudicate_claims_c6(
        claims=[c_dev_ongoing, c_rel_announced, c_int_effective, c_int_ongoing],
        observation_times={c.claim_id: obs for c in (c_dev_ongoing, c_rel_announced, c_int_effective, c_int_ongoing)},
        ingested_at=_dt(2025, 5, 2),
        support_policy=policy,
        source_registry=registry,
        ontology_rules=rules,
        entity_mappings=mappings,
        body_to_sources=sources,
        claim_evidence={
            cid: {"evidence_time_basis": "published_at_verified"}
            for cid in ("c_dev_on", "c_rel_ann", "c_int_eff", "c_int_on")
        },
    )

    assert [f.relation_id for f in res.accepted_facts] == ["developed_by", "integrated_into", "released_by"]
    assert {r["claim_id"]: r["reason"] for r in res.review_queue} == {
        "c_int_on": "INCOMPLETE_OR_DISALLOWED_EVENT_STAGE"
    }

    # Projection parity: ONGOING developed_by and ANNOUNCED/ANNOUNCER released_by stay out of snapshot_edges.
    edges, _, exclusions = build_snapshot_edges_and_support(
        res.accepted_facts,
        cutoff=_dt(2025, 5, 10),
        entity_mappings=mappings,
        ontology_rules=rules,
        ontology_version="2.0",
    )
    assert [(e.subject_id, e.relation_id, e.object_id) for e in edges] == [
        ("model_m", "integrated_into", "org_a")
    ]
    assert {ex.reason_code for ex in exclusions} == {"STAGE_NOT_EFFECTIVE_AT_CUTOFF"}


def test_c6_adjudicate_scmp_and_independent_two_outlets_in_adjudicate_claims():
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")
    registry = load_source_registry(ROOT / "config" / "sources.yaml")
    mappings = _base_mappings(_dt(2025, 1, 1))
    rules = _ontology_rules()

    # Single claim backed by two provenance rows (vnexpress + tuoitre) citing SCMP -> accepted as 1 origin,
    # keeping both provenance rows available in body_to_sources.
    c_scmp = _claim("c_scmp", "partners_with", "CongTyA", "CongTyB", bv_id="bv_scmp")
    # Independent two-outlet group with origin_basis_ref -> 2 attested origins accepted via reviewer/policy.
    c_ind = _claim("c_ind", "invested_in", "CongTyA", "CongTyB", bv_id="bv_ind", event_stage="COMPLETED")

    res = adjudicate_claims_c6(
        claims=[c_scmp, c_ind],
        observation_times={"c_scmp": _dt(2025, 5, 1), "c_ind": _dt(2025, 5, 2)},
        ingested_at=_dt(2025, 5, 3),
        support_policy=policy,
        source_registry=registry,
        ontology_rules=rules,
        entity_mappings=mappings,
        body_to_sources={
            "bv_scmp": [
                {
                    "publisher_source_id": "vnexpress_sohoa",
                    "source_url": "https://vnexpress.net/scmp-partner.html",
                    "retrieval_id": "r_vne_1",
                    "upstream_origin_id": "wire:scmp",
                    "origin_basis_ref": "wire_citation_scmp_v1",
                },
                {
                    "publisher_source_id": "tuoitre_congnghe",
                    "source_url": "https://tuoitre.vn/scmp-partner.htm",
                    "retrieval_id": "r_tto_2",
                    "upstream_origin_id": "wire:scmp",
                    "origin_basis_ref": "wire_citation_scmp_v1",
                },
            ],
            "bv_ind": [
                {
                    "publisher_source_id": "vnexpress_sohoa",
                    "source_url": "https://vnexpress.net/invest-1.html",
                    "retrieval_id": "r_vne_3",
                    "origin_basis_ref": "ind_report_vne_invest",
                },
                {
                    "publisher_source_id": "tuoitre_congnghe",
                    "source_url": "https://tuoitre.vn/invest-2.htm",
                    "retrieval_id": "r_tto_4",
                    "origin_basis_ref": "ind_report_tto_invest",
                },
            ],
        },
        claim_evidence={
            "c_scmp": {
                "evidence_time_basis": "published_at_verified",
                "attestation_type": "OFFICIAL_STATEMENT",
                "attesting_actor": "CongTyA-CongTyB Joint Release",
                "attestation_basis_ref": "scmp_joint_release_quote",
            },
            "c_ind": {
                "evidence_time_basis": "published_at_verified",
                "attestation_type": "FILING_OR_REGISTRY",
                "attesting_actor": "Investment Filing 2025",
                "attestation_basis_ref": "filing_ref_2025",
            },
        },
    )

    assert len(res.accepted_facts) == 2
    dec_by_cid = {d["claim_id"]: d for d in res.decisions}
    assert dec_by_cid["c_scmp"]["independent_origin_ids"] == ["upstream:wire:scmp"]
    assert dec_by_cid["c_ind"]["independent_origin_ids"] == ["publisher:tuoitre_congnghe", "publisher:vnexpress_sohoa"]


def test_q7_boolean_truth_table_string_false_and_enum_contradiction():
    # 4 strict Boolean combinations
    assert resolve_assertion_status(_claim("c_ff", "developed_by", "ModelM", "CongTyA", is_negative=False, is_speculative=False)) == "ASSERTED"
    assert resolve_assertion_status(_claim("c_tf", "developed_by", "ModelM", "CongTyA", is_negative=True, is_speculative=False)) == "NEGATED"
    assert resolve_assertion_status(_claim("c_ft", "developed_by", "ModelM", "CongTyA", is_negative=False, is_speculative=True)) == "HEDGED"

    with pytest.raises(ContractError):
        resolve_assertion_status(SimpleNamespace(claim_id="c_tt", is_negative=True, is_speculative=True))

    # Missing, None/null, and string "false" must fail closed (never coerce via bool() or default False).
    with pytest.raises(ContractError):
        resolve_assertion_status(SimpleNamespace(claim_id="c_missing"))
    with pytest.raises(ContractError):
        resolve_assertion_status(SimpleNamespace(claim_id="c_null", is_negative=None, is_speculative=False))
    with pytest.raises(ContractError):
        resolve_assertion_status(SimpleNamespace(claim_id="c_str_false", is_negative="false", is_speculative=False))

    # Explicit assertion_status contradicting Boolean flags must fail closed.
    c_valid = _claim("c_mismatch", "developed_by", "ModelM", "CongTyA", is_negative=False, is_speculative=False)
    with pytest.raises(ContractError):
        resolve_assertion_status(c_valid, evidence={"assertion_status": "NEGATED"})


def test_q7_real_reader_blocks_missing_or_null_flags_from_policy_auto_accept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from kg_pipeline import contract_authority, gates

    run_id = "q7_reader_run"
    run_dir = tmp_path / "runs" / run_id
    tables = run_dir / "tables"
    tables.mkdir(parents=True)
    (tmp_path / "configs").mkdir(parents=True)
    (tmp_path / "config").mkdir(parents=True)
    (tmp_path / "configs" / "c6_support_policy.yaml").write_bytes(
        (ROOT / "configs" / "c6_support_policy.yaml").read_bytes()
    )
    (tmp_path / "config" / "sources.yaml").write_bytes(
        (ROOT / "config" / "sources.yaml").read_bytes()
    )
    (tmp_path / "config" / "ontology.yaml").write_bytes(
        (ROOT / "config" / "ontology.yaml").read_bytes()
    )

    monkeypatch.setattr(
        adjudicate_runner,
        "resolve_run_table_path",
        lambda repo_root, rid, name: repo_root / "runs" / rid / "tables" / f"{name}.parquet",
    )
    monkeypatch.setattr(adjudicate_runner, "create_stage_manifest", lambda *args, **kwargs: {})
    monkeypatch.setattr(adjudicate_runner, "load_run_manifest", lambda *args, **kwargs: {"parent_run_id": None})
    monkeypatch.setattr(gates, "require_gate_a", lambda *args, **kwargs: {"gate": "A"})
    monkeypatch.setattr(contract_authority, "require_schema_compatible", lambda *args, **kwargs: {})

    digest = "c" * 64
    write_parquet_immutable(
        tables / "document_memberships.parquet",
        "document_memberships",
        [make_row(
            "document_memberships",
            membership_id="mem_1",
            raw_blob_sha256=digest,
            raw_candidate_id="raw_1",
            body_variant_id="bv_1",
            exact_cluster_id="cl_1",
            retrieval_ids_json=json.dumps(["ret_1"]),
            source_provenance_status="STRICT",
            strict_input_eligible=True,
            membership_status="INCLUDED",
            reason=None,
        )],
    )
    write_parquet_immutable(
        tables / "retrievals.parquet",
        "retrievals",
        [make_row(
            "retrievals",
            retrieval_id="ret_1",
            raw_blob_sha256=digest,
            source_id="vnexpress_sohoa",
            requested_url="https://vnexpress.net/q7-test.html",
            final_url="https://vnexpress.net/q7-test.html",
            retrieved_at_real="2025-05-01T01:00:00+00:00",
            archive_datetime=None,
            recorded_event_at="2025-05-01T01:00:00+00:00",
            recorded_event_time_field="retrieved_at_real",
            provenance_status="VERIFIED_ACQUISITION_EVIDENCE",
            strict_source_input_eligible=True,
            evidence_path="proof.json",
            evidence_locator="line:1",
            evidence_file_sha256=digest,
            evidence_record_sha256=digest,
        )],
    )
    write_parquet_immutable(
        tables / "source_versions.parquet",
        "source_versions",
        [make_row(
            "source_versions",
            source_version_id="sv_1",
            raw_blob_sha256=digest,
            retrieval_id="ret_1",
            source_id="vnexpress_sohoa",
            canonical_or_final_url="https://vnexpress.net/q7-test.html",
            retrieved_at_real="2025-05-01T01:00:00+00:00",
            archive_datetime=None,
            source_version_status="VERIFIED_ACQUISITION_EVIDENCE",
            strict_source_input_eligible=True,
            evidence_path="proof.json",
            evidence_locator="line:1",
        )],
    )
    write_parquet_immutable(
        tables / "entity_mapping_versions.parquet",
        "entity_mapping_versions",
        [
            make_row(
                "entity_mapping_versions",
                entity_mapping_id="map_m",
                mention="ModelM",
                canonical_entity_id="model_m",
                mapping_available_at="2025-01-01T00:00:00+00:00",
                entity_map_version="map-v2",
                supersedes_mapping_id=None,
                mapping_basis="registry-v2",
                mapping_confidence=1.0,
            ),
            make_row(
                "entity_mapping_versions",
                entity_mapping_id="map_a",
                mention="CongTyA",
                canonical_entity_id="org_a",
                mapping_available_at="2025-01-01T00:00:00+00:00",
                entity_map_version="map-v2",
                supersedes_mapping_id=None,
                mapping_basis="registry-v2",
                mapping_confidence=1.0,
            ),
        ],
    )

    # Write extracted_claims.parquet with missing/null is_negative and is_speculative flags.
    raw_claims_schema = pa.schema([
        pa.field("schema_version", pa.string(), nullable=False),
        pa.field("claim_id", pa.string(), nullable=True),
        pa.field("body_variant_id", pa.string(), nullable=True),
        pa.field("source_id", pa.string(), nullable=True),
        pa.field("subject_mention", pa.string(), nullable=True),
        pa.field("relation_name", pa.string(), nullable=True),
        pa.field("object_mention", pa.string(), nullable=True),
        pa.field("evidence_span_start", pa.int64(), nullable=True),
        pa.field("evidence_span_end", pa.int64(), nullable=True),
        pa.field("evidence_text_hash", pa.string(), nullable=True),
        pa.field("valid_from_extracted", pa.string(), nullable=True),
        pa.field("valid_to_extracted", pa.string(), nullable=True),
        pa.field("is_negative", pa.bool_(), nullable=True),
        pa.field("is_speculative", pa.bool_(), nullable=True),
        pa.field("event_stage", pa.string(), nullable=True),
        pa.field("ontology_version", pa.string(), nullable=True),
    ])
    raw_claim = {
        "schema_version": CONTRACT_VERSION,
        "claim_id": "claim_missing_flags",
        "body_variant_id": "bv_1",
        "source_id": "bv_1",
        "subject_mention": "ModelM",
        "relation_name": "developed_by",
        "object_mention": "CongTyA",
        "evidence_span_start": 0,
        "evidence_span_end": 18,
        "evidence_text_hash": digest,
        "valid_from_extracted": None,
        "valid_to_extracted": None,
        "is_negative": None,
        "is_speculative": None,
        "event_stage": "COMPLETED",
        "ontology_version": "2.0",
    }
    pq.write_table(pa.Table.from_pylist([raw_claim], schema=raw_claims_schema), tables / "extracted_claims.parquet")
    write_parquet_immutable(
        tables / "claim_provenance.parquet",
        "claim_provenance",
        [make_row(
            "claim_provenance",
            provenance_id=stable_id("claimprovenance", {
                "claim_id": "claim_missing_flags",
                "membership_id": "mem_1",
                "source_version_id": "sv_1",
                "retrieval_id": "ret_1",
                "raw_blob_sha256": digest,
            }),
            claim_id="claim_missing_flags",
            membership_id="mem_1",
            source_version_id="sv_1",
            retrieval_id="ret_1",
            raw_blob_sha256=digest,
            publisher_source_id="vnexpress_sohoa",
            source_url="https://vnexpress.net/q7-test.html",
        )],
    )

    monkeypatch.setattr(
        adjudicate_runner,
        "_approved_temporal_inputs",
        lambda _run_dir, claims: (
            {c.claim_id: _dt(2025, 5, 1) for c in claims},
            _dt(2025, 5, 2),
        ),
    )

    import shutil

    # Prepare clean variant directories BEFORE running run_adjudication on run_id.
    variant_configs = (
        (
            "missing_cols",
            pa.schema([f for f in raw_claims_schema if f.name not in {"is_negative", "is_speculative"}]),
            {k: v for k, v in raw_claim.items() if k not in {"is_negative", "is_speculative"}},
            "MISSING_OR_INVALID_ASSERTION_FLAGS",
        ),
        (
            "string_false",
            pa.schema([
                pa.field("is_negative", pa.string(), nullable=True) if f.name == "is_negative" else f
                for f in raw_claims_schema
            ]),
            {**raw_claim, "is_negative": "false", "is_speculative": False},
            "MISSING_OR_INVALID_ASSERTION_FLAGS",
        ),
        (
            "both_true",
            raw_claims_schema,
            {**raw_claim, "is_negative": True, "is_speculative": True},
            "CONTRADICTORY_ASSERTION_STATUS",
        ),
    )
    for variant_name, extra_schema, variant_row, _ in variant_configs:
        var_run_dir = tmp_path / "runs" / f"{run_id}_{variant_name}"
        shutil.copytree(tables, var_run_dir / "tables")
        var_claims_path = var_run_dir / "tables" / "extracted_claims.parquet"
        var_claims_path.unlink()
        pq.write_table(pa.Table.from_pylist([variant_row], schema=extra_schema), var_claims_path)

    result = run_adjudication(tmp_path, run_id)
    assert result["adjudicated_facts_count"] == 0
    decisions = json.loads((run_dir / "reports" / "c6_adjudication_decisions.json").read_text(encoding="utf-8"))["decisions"]
    assert len(decisions) == 1
    assert decisions[0]["decision_type"] == "PENDING_REVIEW"
    assert decisions[0]["acceptance_mode"] is None
    assert decisions[0]["reason"] == "MISSING_OR_INVALID_ASSERTION_FLAGS"

    for variant_name, _, _, expected_reason in variant_configs:
        var_run_id = f"{run_id}_{variant_name}"
        var_run_dir = tmp_path / "runs" / var_run_id
        var_res = run_adjudication(tmp_path, var_run_id)
        assert var_res["adjudicated_facts_count"] == 0, variant_name
        var_dec = json.loads(
            (var_run_dir / "reports" / "c6_adjudication_decisions.json").read_text(encoding="utf-8")
        )["decisions"]
        assert var_dec[0]["decision_type"] == "PENDING_REVIEW", variant_name
        assert var_dec[0]["acceptance_mode"] is None, variant_name
        assert var_dec[0]["reason"] == expected_reason, variant_name


def test_c6_s45_contract_02_four_provenance_and_lineage_invariants():
    policy = load_c6_support_policy(ROOT / "configs" / "c6_support_policy.yaml")

    # 1. Multiple retrievals for same publisher/document keep full retrieval provenance without creating multi-origin.
    multi_ret = evaluate_source_independence(
        [
            {
                "claim_id": "c1",
                "provenance_id": "p1",
                "retrieval_id": "ret_1",
                "publisher_source_id": "tuoitre_congnghe",
                "exact_cluster_id": "cluster_tt_1",
                "origin_basis_ref": "rep_tt_1",
            },
            {
                "claim_id": "c1",
                "provenance_id": "p2",
                "retrieval_id": "ret_2",
                "publisher_source_id": "tuoitre_congnghe",
                "exact_cluster_id": "cluster_tt_1",
                "origin_basis_ref": "rep_tt_2",
            },
        ],
        policy=policy,
    )
    assert multi_ret.status == "COLLAPSED_SAME_ORIGIN"
    assert len(multi_ret.origin_id_by_key) == 2
    assert multi_ret.origin_ids == ("publisher:tuoitre_congnghe",)

    # 2. Same text (shared exact_cluster_id) across different outlets NEVER becomes multiple independent origins.
    same_text_cross_pub = evaluate_source_independence(
        [
            {
                "claim_id": "c1",
                "provenance_id": "p_vne",
                "retrieval_id": "ret_vne",
                "publisher_source_id": "vnexpress_sohoa",
                "exact_cluster_id": "cluster_shared_exact",
                "origin_basis_ref": "claim_basis_vne",
            },
            {
                "claim_id": "c1",
                "provenance_id": "p_tto",
                "retrieval_id": "ret_tto",
                "publisher_source_id": "tuoitre_congnghe",
                "exact_cluster_id": "cluster_shared_exact",
                "origin_basis_ref": "claim_basis_tto",
            },
        ],
        policy=policy,
    )
    assert same_text_cross_pub.status == "UNKNOWN"
    assert same_text_cross_pub.reason == "SHARED_EXACT_BODY_MISSING_LINEAGE"
    assert same_text_cross_pub.origin_ids == ()

    # 3. Different texts (distinct exact_cluster_id) across two outlets do NOT become independent without origin_basis_ref.
    diff_text_unattested = evaluate_source_independence(
        [
            {
                "claim_id": "c1",
                "provenance_id": "p_vne",
                "retrieval_id": "ret_vne",
                "publisher_source_id": "vnexpress_sohoa",
                "exact_cluster_id": "cluster_diff_vne",
            },
            {
                "claim_id": "c1",
                "provenance_id": "p_tto",
                "retrieval_id": "ret_tto",
                "publisher_source_id": "tuoitre_congnghe",
                "exact_cluster_id": "cluster_diff_tto",
            },
        ],
        policy=policy,
    )
    assert diff_text_unattested.status == "UNKNOWN"
    assert diff_text_unattested.reason == "MISSING_ORIGIN_BASIS_FOR_MULTI_ORIGIN"
    assert diff_text_unattested.origin_ids == ()

    # 4. Lineage missing basis_ref / UNKNOWN lineage_evidence_status stays UNKNOWN.
    unverified_lineage = evaluate_source_independence(
        [
            {
                "claim_id": "c1",
                "provenance_id": "p_vne",
                "retrieval_id": "ret_vne",
                "publisher_source_id": "vnexpress_sohoa",
                "exact_cluster_id": "cluster_diff_vne",
                "lineage_evidence_status": "UNKNOWN",
            },
            {
                "claim_id": "c1",
                "provenance_id": "p_tto",
                "retrieval_id": "ret_tto",
                "publisher_source_id": "tuoitre_congnghe",
                "exact_cluster_id": "cluster_diff_tto",
                "origin_basis_ref": "tto_basis",
            },
        ],
        policy=policy,
    )
    assert unverified_lineage.status == "UNKNOWN"
    assert unverified_lineage.origin_ids == ()

    # 5. Explicit is_syndicated_copy=None (unknown syndication) without upstream/lineage group never proves independence.
    synd_null = evaluate_source_independence(
        [
            {
                "claim_id": "c1",
                "provenance_id": "p_vne",
                "retrieval_id": "ret_vne",
                "publisher_source_id": "vnexpress_sohoa",
                "exact_cluster_id": "cluster_diff_vne",
                "lineage_evidence_status": "ATTESTED",
                "basis_ref": "bref_1",
                "is_syndicated_copy": None,
                "origin_basis_ref": "vne_basis",
            },
            {
                "claim_id": "c1",
                "provenance_id": "p_tto",
                "retrieval_id": "ret_tto",
                "publisher_source_id": "tuoitre_congnghe",
                "exact_cluster_id": "cluster_diff_tto",
                "lineage_evidence_status": "ATTESTED",
                "basis_ref": "bref_2",
                "is_syndicated_copy": None,
                "origin_basis_ref": "tto_basis",
            },
        ],
        policy=policy,
    )
    assert synd_null.status == "UNKNOWN"
    assert synd_null.origin_ids == ()
    assert synd_null.reason == "SYNDICATION_STATUS_UNKNOWN"
