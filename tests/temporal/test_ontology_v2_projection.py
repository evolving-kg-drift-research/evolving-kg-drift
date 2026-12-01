"""Regression tests for Ontology 2.0 projection rules, LogicalFactID keys, and G1 parity."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from kg_pipeline.acceptance_temporal import snapshot_triples
from temporal.schema import ContractError, EntityMappingVersion, FactVersion
from temporal.snapshot import (
    LOGICAL_FACT_ID_RULE_VERSION,
    build_snapshot_edges_and_support,
    compute_graph_semantic_hash,
    compute_logical_fact_id,
    create_snapshot_manifest,
    query_q1_provenance,
    query_q2_active_incumbency_at_cutoff,
    query_q3_start_date,
)

UTC = timezone.utc


def _dt(year: int, month: int, day: int, hour: int = 0) -> datetime:
    return datetime(year, month, day, hour, 0, tzinfo=UTC)


def _make_fact(
    fid: str,
    lid: str,
    subj: str,
    rel: str,
    obj: str,
    obs: datetime,
    *,
    valid_from: datetime | None = None,
    valid_to: datetime | None = None,
    supersedes: str | None = None,
    event_stage: str | None = None,
    org_role: str | None = None,
    role_qualifier: str | None = None,
    tenure_cycle_id: str | None = None,
    release_edition_key: str | None = None,
    announced_at: datetime | None = None,
    ontology_version: str = "2.0",
) -> FactVersion:
    return FactVersion(
        fact_version_id=fid,
        logical_fact_id=lid,
        subject_id=subj,
        relation_id=rel,
        object_id=obj,
        valid_from=valid_from,
        valid_to=valid_to,
        evidence_observed_at=obs,
        ingested_at_real=obs,
        supersedes_version_id=supersedes,
        revision_type="creation" if supersedes is None else "revision",
        source_id="vnexpress_sohoa",
        source_url="https://example.test/news",
        evidence_span_start=0,
        evidence_span_end=24,
        evidence_text_hash="a" * 64,
        extractor_version="v2.0",
        entity_map_version="v1",
        confidence=0.9,
        adjudication_status="AUTO_ACCEPTED",
        supporting_claim_ids=(f"c_{fid}",),
        event_stage=event_stage,
        org_role=org_role,
        role_qualifier=role_qualifier,
        tenure_cycle_id=tenure_cycle_id,
        release_edition_key=release_edition_key,
        announced_at=announced_at,
        valid_from_inferred=False,
        ontology_version=ontology_version,
    )


def _acc_row(f: FactVersion, accepted_at: datetime) -> dict:
    return {
        "FactVersionID": f.fact_version_id,
        "LogicalFactID": f.logical_fact_id,
        "subject_id": f.subject_id,
        "relation_id": f.relation_id,
        "object_id": f.object_id,
        "subject_mapping_id": f"map_{f.subject_id}",
        "object_mapping_id": f"map_{f.object_id}",
        "valid_from": f.valid_from.isoformat() if f.valid_from else None,
        "valid_to": f.valid_to.isoformat() if f.valid_to else None,
        "evidence_observed_at": f.evidence_observed_at.isoformat(),
        "accepted_into_kg_at": accepted_at.isoformat(),
        "supersedes_version_id": f.supersedes_version_id,
        "revision_type": f.revision_type,
        "event_stage": f.event_stage,
        "org_role": f.org_role,
        "role_qualifier": f.role_qualifier,
        "tenure_cycle_id": f.tenure_cycle_id,
        "release_edition_key": f.release_edition_key,
        "announced_at": f.announced_at.isoformat() if f.announced_at else None,
        "valid_from_inferred": f.valid_from_inferred,
        "ontology_version": f.ontology_version,
    }


def _acc_mappings(facts: list[FactVersion]) -> list[dict]:
    seen: dict[str, dict] = {}
    for f in facts:
        for ent in (f.subject_id, f.object_id):
            mid = f"map_{ent}"
            if mid not in seen:
                seen[mid] = {
                    "entity_mapping_id": mid,
                    "canonical_entity_id": ent,
                    "mapping_available_at": _dt(2020, 1, 1).isoformat(),
                    "availability_basis_ref": "catalog_v1",
                }
    return list(seen.values())


def _acc_policy() -> dict:
    return {
        "ontology_version": "2.0",
        "revision_types": ["creation", "revision", "retraction"],
        "tombstone_types": ["retraction"],
    }


def test_compute_logical_fact_id_v2_fail_closed_on_missing_attributes():
    rules = {
        "is_CEO_of": {"logical_key": ["subject", "relation", "object", "tenure_cycle_id"]},
        "released_by": {"logical_key": ["subject", "relation", "object", "release_edition_key"]},
    }
    with pytest.raises(ContractError, match="tenure_cycle_id"):
        compute_logical_fact_id("P1", "is_CEO_of", "OrgA", rules)
    with pytest.raises(ContractError, match="release_edition_key"):
        compute_logical_fact_id("ProdX", "released_by", "OrgA", rules, key_attributes={"release_edition_key": "  "})

    k1 = compute_logical_fact_id("P1", "is_CEO_of", "OrgA", rules, key_attributes={"tenure_cycle_id": "cycle_1"})
    k2 = compute_logical_fact_id("P1", "is_CEO_of", "OrgA", rules, key_attributes={"tenure_cycle_id": "cycle_2"})
    assert k1 != k2


def test_tc_cq03_announced_vs_released_and_null_valid_from_event():
    rules = {"released_by": {"logical_key": ["subject", "relation", "object", "release_edition_key"]}}
    lid_ann = compute_logical_fact_id(
        "Product_X", "released_by", "Org_A", rules, key_attributes={"release_edition_key": "X__v1"}
    )
    lid_pub = compute_logical_fact_id(
        "Product_X", "released_by", "Org_B", rules, key_attributes={"release_edition_key": "X__v1"}
    )
    f_ann = _make_fact(
        "fv_ann", lid_ann, "Product_X", "released_by", "Org_A", _dt(2025, 9, 9),
        valid_from=None, event_stage="ANNOUNCED", org_role="ANNOUNCER",
        release_edition_key="X__v1", announced_at=_dt(2025, 9, 9),
    )
    # Event COMPLETED + PUBLISHER with valid_from=None must STILL project to snapshot_edges <= T2
    f_pub = _make_fact(
        "fv_pub", lid_pub, "Product_X", "released_by", "Org_B", _dt(2025, 10, 15),
        valid_from=None, event_stage="COMPLETED", org_role="PUBLISHER",
        release_edition_key="X__v1",
    )

    t1 = _dt(2025, 9, 15)
    edges_t1, _, exc_t1 = build_snapshot_edges_and_support([f_ann, f_pub], t1)
    assert edges_t1 == []
    assert {(e.fact_version_id, e.reason_code) for e in exc_t1} == {
        ("fv_ann", "STAGE_NOT_EFFECTIVE_AT_CUTOFF"),
        ("fv_pub", "FUTURE_EVIDENCE_OBSERVED_AT"),
    }

    t2 = _dt(2025, 11, 1)
    edges_t2, _, exc_t2 = build_snapshot_edges_and_support([f_ann, f_pub], t2)
    assert [(e.subject_id, e.relation_id, e.object_id) for e in edges_t2] == [
        ("Product_X", "released_by", "Org_B")
    ]
    assert [(e.fact_version_id, e.reason_code) for e in exc_t2] == [
        ("fv_ann", "STAGE_NOT_EFFECTIVE_AT_CUTOFF")
    ]

    triples_t2, g1_exc = snapshot_triples(
        [_acc_row(f_ann, _dt(2025, 9, 9)), _acc_row(f_pub, _dt(2025, 10, 15))],
        _acc_mappings([f_ann, f_pub]),
        t2.isoformat(),
        policy=_acc_policy(),
    )
    assert triples_t2 == [("Product_X", "released_by", "Org_B")]
    assert g1_exc == [{"FactVersionID": "fv_ann", "reason_code": "STAGE_NOT_EFFECTIVE_AT_CUTOFF"}]


def test_tc_missing_valid_from_three_queries_and_no_freshness_extrapolation():
    f_ceo = _make_fact(
        "fv_ceo1", "lid_ceo1", "Person_A", "is_CEO_of", "Org_A", _dt(2025, 5, 1),
        valid_from=None, event_stage="EFFECTIVE", role_qualifier="REGULAR",
        tenure_cycle_id="Org_A__Person_A__202505",
    )
    cutoff_t = _dt(2026, 1, 1)

    q1 = query_q1_provenance([f_ceo], cutoff_t, relation_id="is_CEO_of", object_id="Org_A")
    assert len(q1) == 1
    assert q1[0]["subject_id"] == "Person_A"
    assert q1[0]["evidence_observed_at"] == _dt(2025, 5, 1).isoformat()

    q2 = query_q2_active_incumbency_at_cutoff([f_ceo], cutoff_t, "Org_A")
    assert q2["status"] == "UNKNOWN"
    assert q2["holders"] == []
    assert [e.reason_code for e in q2["exclusions"]] == ["INSUFFICIENT_EVIDENCE_FOR_INCUMBENCY_AT_CUTOFF"]

    triples_g1, exc_g1 = snapshot_triples(
        [_acc_row(f_ceo, _dt(2025, 5, 1))],
        _acc_mappings([f_ceo]),
        cutoff_t.isoformat(),
        policy=_acc_policy(),
    )
    assert triples_g1 == []
    assert exc_g1 == [{"FactVersionID": "fv_ceo1", "reason_code": "INSUFFICIENT_EVIDENCE_FOR_INCUMBENCY_AT_CUTOFF"}]

    q3 = query_q3_start_date([f_ceo], cutoff_t, "lid_ceo1")
    assert q3["status"] == "UNKNOWN"
    assert q3["valid_from"] is None
    assert q3["exclusion"].reason_code == "MISSING_VALID_FROM_FOR_START_DATE_QUERY"


def test_co_ceo_concurrent_and_independent_closure():
    f_p1_open = _make_fact(
        "fv_p1_v1", "lid_p1", "Person_1", "is_CEO_of", "Org_C", _dt(2025, 1, 1),
        valid_from=_dt(2025, 1, 1), event_stage="EFFECTIVE", role_qualifier="CO_CEO",
        tenure_cycle_id="Org_C__Person_1__202501",
    )
    f_p2_open = _make_fact(
        "fv_p2_v1", "lid_p2", "Person_2", "is_CEO_of", "Org_C", _dt(2025, 1, 1),
        valid_from=_dt(2025, 1, 1), event_stage="EFFECTIVE", role_qualifier="CO_CEO",
        tenure_cycle_id="Org_C__Person_2__202501",
    )
    f_p1_closed = _make_fact(
        "fv_p1_v2", "lid_p1", "Person_1", "is_CEO_of", "Org_C", _dt(2025, 8, 1),
        valid_from=_dt(2025, 1, 1), valid_to=_dt(2025, 8, 1), supersedes="fv_p1_v1",
        event_stage="EFFECTIVE", role_qualifier="CO_CEO",
        tenure_cycle_id="Org_C__Person_1__202501",
    )

    edges_mid, _, _ = build_snapshot_edges_and_support([f_p1_open, f_p2_open], _dt(2025, 6, 1))
    assert sorted(e.subject_id for e in edges_mid) == ["Person_1", "Person_2"]

    edges_after, _, exc_after = build_snapshot_edges_and_support([f_p1_open, f_p2_open, f_p1_closed], _dt(2025, 9, 1))
    assert [e.subject_id for e in edges_after] == ["Person_2"]
    assert {(e.fact_version_id, e.reason_code) for e in exc_after} == {
        ("fv_p1_v1", "SUPERSEDED_BY_REVISION"),
        ("fv_p1_v2", "EXPIRED_WORLD_VALIDITY"),
    }


def test_ambiguous_regular_ceo_conflict_quarantined_in_both_engines():
    f_a = _make_fact(
        "fv_a", "lid_a", "Person_A", "is_CEO_of", "Org_X", _dt(2025, 1, 1),
        valid_from=_dt(2025, 1, 1), event_stage="EFFECTIVE", role_qualifier="REGULAR",
        tenure_cycle_id="Org_X__Person_A__202501",
    )
    f_b = _make_fact(
        "fv_b", "lid_b", "Person_B", "is_CEO_of", "Org_X", _dt(2025, 2, 1),
        valid_from=_dt(2025, 2, 1), event_stage="EFFECTIVE", role_qualifier="REGULAR",
        tenure_cycle_id="Org_X__Person_B__202502",
    )
    cutoff = _dt(2025, 6, 1)
    edges, _, exc = build_snapshot_edges_and_support([f_a, f_b], cutoff)
    assert edges == []
    assert {(e.fact_version_id, e.reason_code) for e in exc} == {
        ("fv_a", "AMBIGUOUS_INCUMBENCY_CONFLICT"),
        ("fv_b", "AMBIGUOUS_INCUMBENCY_CONFLICT"),
    }

    triples_g1, exc_g1 = snapshot_triples(
        [_acc_row(f_a, _dt(2025, 1, 1)), _acc_row(f_b, _dt(2025, 2, 1))],
        _acc_mappings([f_a, f_b]),
        cutoff.isoformat(),
        policy=_acc_policy(),
    )
    assert triples_g1 == []
    assert exc_g1 == [
        {"FactVersionID": "fv_a", "reason_code": "AMBIGUOUS_INCUMBENCY_CONFLICT"},
        {"FactVersionID": "fv_b", "reason_code": "AMBIGUOUS_INCUMBENCY_CONFLICT"},
    ]


def test_developed_by_and_integrated_into_stage_guards_and_determinism():
    f_dev_ong = _make_fact(
        "fv_d1", "lid_d1", "Chip_Z", "developed_by", "Org_D", _dt(2025, 3, 1),
        valid_from=None, event_stage="ONGOING",
    )
    f_dev_done = _make_fact(
        "fv_d2", "lid_d2", "Model_M", "developed_by", "Org_D", _dt(2025, 3, 2),
        valid_from=None, event_stage="COMPLETED",
    )
    f_int_ong = _make_fact(
        "fv_i1", "lid_i1", "Lens", "integrated_into", "Chrome", _dt(2025, 4, 1),
        valid_from=_dt(2025, 4, 1), event_stage="ONGOING",
    )
    f_int_eff = _make_fact(
        "fv_i2", "lid_i2", "Gemini", "integrated_into", "Chrome", _dt(2025, 4, 1),
        valid_from=_dt(2025, 4, 1), event_stage="EFFECTIVE",
    )

    facts = [f_dev_ong, f_dev_done, f_int_ong, f_int_eff]
    cutoff = _dt(2025, 5, 1)
    mappings = [
        EntityMappingVersion(
            entity_mapping_id=f"map_{ent}",
            mention=ent,
            canonical_entity_id=ent,
            mapping_available_at=_dt(2020, 1, 1),
        )
        for ent in ("Chip_Z", "Org_D", "Model_M", "Lens", "Chrome", "Gemini")
    ]
    clocks = {f.fact_version_id: f.evidence_observed_at for f in facts}

    e1, s1, ex1 = build_snapshot_edges_and_support(facts, cutoff, snapshot_id="s1", entity_mappings=mappings)
    e2, s2, ex2 = build_snapshot_edges_and_support(list(reversed(facts)), cutoff, snapshot_id="s1", entity_mappings=mappings)
    assert [(e.subject_id, e.relation_id, e.object_id) for e in e1] == [
        ("Gemini", "integrated_into", "Chrome"),
        ("Model_M", "developed_by", "Org_D"),
    ]
    assert compute_graph_semantic_hash(e1) == compute_graph_semantic_hash(e2)

    m1 = create_snapshot_manifest(
        "s1", cutoff, e1, s1, ex1, fact_versions=facts,
        entity_mapping_hash="b" * 64, resolved_config_hash="c" * 64,
        code_fingerprint="d" * 64, boundary_hash="e" * 64, accepted_at_by_fact_id=clocks,
    )
    m2 = create_snapshot_manifest(
        "s1", cutoff, e2, s2, ex2, fact_versions=list(reversed(facts)),
        entity_mapping_hash="b" * 64, resolved_config_hash="c" * 64,
        code_fingerprint="d" * 64, boundary_hash="e" * 64, accepted_at_by_fact_id=clocks,
    )
    assert m1.graph_semantic_hash == m2.graph_semantic_hash
    assert m1.exclusion_semantic_hash == m2.exclusion_semantic_hash
    assert m1.snapshot_manifest_hash == m2.snapshot_manifest_hash


def test_query_q2_multi_org_exclusions_isolated_with_as_of_mapping() -> None:
    """Q2 filters rel_exclusions strictly to target organization after as-of resolution."""
    cutoff = _dt(2025, 11, 1)
    mappings = [
        EntityMappingVersion(
            entity_mapping_id="map_org_b",
            mention="Org_B_alias",
            canonical_entity_id="Org_B",
            mapping_available_at=_dt(2025, 5, 1),
        ),
        EntityMappingVersion(
            entity_mapping_id="map_org_b_future",
            mention="Org_B_future_alias",
            canonical_entity_id="Org_B",
            mapping_available_at=_dt(2025, 12, 1),
        ),
    ]
    facts = [
        _make_fact(
            "fv_org_a",
            "lf_org_a",
            "CEO_A",
            "is_CEO_of",
            "Org_A",
            _dt(2025, 6, 1),
            valid_from=_dt(2024, 1, 1),
            event_stage="EFFECTIVE",
            org_role="NONE",
            role_qualifier="REGULAR",
            tenure_cycle_id="tc_a",
        ),
        _make_fact(
            "fv_org_b",
            "lf_org_b",
            "CEO_B",
            "is_CEO_of",
            "Org_B_alias",
            _dt(2025, 6, 2),
            valid_from=None,
            event_stage="EFFECTIVE",
            org_role="NONE",
            role_qualifier="REGULAR",
            tenure_cycle_id="tc_b",
        ),
        _make_fact(
            "fv_org_c1",
            "lf_org_c1",
            "CEO_C1",
            "is_CEO_of",
            "Org_C",
            _dt(2025, 6, 3),
            valid_from=_dt(2024, 2, 1),
            event_stage="EFFECTIVE",
            org_role="NONE",
            role_qualifier="REGULAR",
            tenure_cycle_id="tc_c1",
        ),
        _make_fact(
            "fv_org_c2",
            "lf_org_c2",
            "CEO_C2",
            "is_CEO_of",
            "Org_C",
            _dt(2025, 6, 4),
            valid_from=_dt(2025, 3, 1),
            event_stage="EFFECTIVE",
            org_role="NONE",
            role_qualifier="REGULAR",
            tenure_cycle_id="tc_c2",
        ),
        _make_fact(
            "fv_org_b_future",
            "lf_org_b_future",
            "CEO_B_Future",
            "is_CEO_of",
            "Org_B_future_alias",
            _dt(2025, 6, 5),
            valid_from=None,
            event_stage="EFFECTIVE",
            org_role="NONE",
            role_qualifier="REGULAR",
            tenure_cycle_id="tc_bf",
        ),
    ]

    q2_a = query_q2_active_incumbency_at_cutoff(facts, cutoff, "Org_A", entity_mappings=mappings)
    assert q2_a["status"] == "ACTIVE"
    assert q2_a["holders"] == ["CEO_A"]
    assert q2_a["exclusions"] == []

    q2_b = query_q2_active_incumbency_at_cutoff(facts, cutoff, "Org_B", entity_mappings=mappings)
    assert q2_b["status"] == "UNKNOWN"
    assert q2_b["holders"] == []
    assert [(ex.fact_version_id, ex.reason_code) for ex in q2_b["exclusions"]] == [
        ("fv_org_b", "INSUFFICIENT_EVIDENCE_FOR_INCUMBENCY_AT_CUTOFF")
    ]

    q2_c = query_q2_active_incumbency_at_cutoff(facts, cutoff, "Org_C", entity_mappings=mappings)
    assert q2_c["status"] == "UNKNOWN"
    assert q2_c["holders"] == []
    assert sorted((ex.fact_version_id, ex.reason_code) for ex in q2_c["exclusions"]) == [
        ("fv_org_c1", "AMBIGUOUS_INCUMBENCY_CONFLICT"),
        ("fv_org_c2", "AMBIGUOUS_INCUMBENCY_CONFLICT"),
    ]


def test_q9_logical_fact_id_ontology_v2_symmetric_versioning_and_key_order():
    from pathlib import Path
    import yaml

    ontology_path = Path(__file__).resolve().parents[2] / "config/ontology.yaml"
    relations = yaml.safe_load(ontology_path.read_text(encoding="utf-8"))["relations"]

    assert LOGICAL_FACT_ID_RULE_VERSION == "logical_fact_id_v2"

    # Symmetric relation (partners_with) canonicalizes (subject, object) ordering.
    p_ab = compute_logical_fact_id("Org_Zeta", "partners_with", "Org_Alpha", relations)
    p_ba = compute_logical_fact_id("Org_Alpha", "partners_with", "Org_Zeta", relations)
    assert p_ab == p_ba
    assert p_ab.startswith(f"{LOGICAL_FACT_ID_RULE_VERSION}__")

    # Asymmetric relation preserves direction.
    acq_ab = compute_logical_fact_id("Org_Zeta", "acquired_by", "Org_Alpha", relations)
    acq_ba = compute_logical_fact_id("Org_Alpha", "acquired_by", "Org_Zeta", relations)
    assert acq_ab != acq_ba

    # Changing rule_version changes LogicalFactID cleanly; empty rule_version fails closed.
    p_v3 = compute_logical_fact_id(
        "Org_Alpha", "partners_with", "Org_Zeta", relations, rule_version="logical_fact_id_v3"
    )
    assert p_v3 != p_ab
    assert p_v3.startswith("logical_fact_id_v3__")
    with pytest.raises(ContractError, match="rule_version"):
        compute_logical_fact_id("Org_Alpha", "partners_with", "Org_Zeta", relations, rule_version="  ")

    # Changing logical_key ordering changes ID even with matching values.
    k_ord1 = compute_logical_fact_id(
        "OrgSame", "custom_rel", "OrgSame", {"custom_rel": {"logical_key": ["subject", "relation", "object"]}}
    )
    k_ord2 = compute_logical_fact_id(
        "OrgSame", "custom_rel", "OrgSame", {"custom_rel": {"logical_key": ["object", "relation", "subject"]}}
    )
    assert k_ord1 != k_ord2

