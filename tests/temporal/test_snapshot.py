from datetime import datetime, timezone

import pytest
from temporal.schema import FactVersion, Claim, ContractError
from temporal.snapshot import (
    build_snapshot,
    build_snapshot_edges_and_support,
    compute_graph_semantic_hash,
)


def dt(year, month, day, hour=0, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)


def make_fact(
    fact_id,
    *,
    evidence_at,
    valid_from,
    valid_to=None,
    parent_id=None,
    revision_type="creation",
    logical_id="lf1",
    object_id="B",
):
    return FactVersion(
        fact_version_id=fact_id,
        logical_fact_id=logical_id,
        subject_id="A",
        relation_id="REL",
        object_id=object_id,
        valid_from=valid_from,
        valid_to=valid_to,
        evidence_observed_at=evidence_at,
        ingested_at_real=evidence_at,
        supersedes_version_id=parent_id,
        revision_type=revision_type,
        source_id="source-1",
        source_url="https://source.test/item",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="a" * 64,
    )


def build_edge_view(facts, cutoff, acceptance=None):
    if acceptance is None:
        acceptance = {
            fact.fact_version_id: fact.evidence_observed_at for fact in facts
        }
    return build_snapshot_edges_and_support(
        facts,
        cutoff,
        accepted_at_by_fact_id=acceptance,
        require_accepted_clock=True,
    )[0]

def test_claim_contract_requires_span():
    with pytest.raises(ContractError, match="Evidence span offsets are mandatory"):
        Claim("c1", "s1", "A", "REL", "B", None, None, "hash")

    with pytest.raises(ContractError, match="strictly less than end"):
        Claim("c1", "s1", "A", "REL", "B", 10, 10, "hash")


def test_fact_version_contract_timezone():
    with pytest.raises(ContractError, match="must be timezone-aware"):
        FactVersion(
            "fv1", "lf1", "A", "REL", "B",
            valid_from=dt(2021, 1, 1), valid_to=None,
            evidence_observed_at=datetime(2021, 1, 1), # Naive
            ingested_at_real=dt(2021, 1, 2),
            supersedes_version_id=None, revision_type="creation",
            source_id="s1", source_url="",
            evidence_span_start=0, evidence_span_end=10, evidence_text_hash="hash"
        )


def test_late_alias_does_not_rewrite_history():
    fact_v1 = FactVersion(
        fact_version_id="fv1",
        logical_fact_id="lf1",
        subject_id="CompanyA",
        relation_id="CEO",
        object_id="PersonAlias",
        valid_from=dt(2020, 1, 1),
        valid_to=None,
        evidence_observed_at=dt(2020, 1, 1),
        ingested_at_real=dt(2025, 1, 1),
        supersedes_version_id=None,
        revision_type="creation",
        source_id="s1",
        source_url="http://s1",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="hash",
        entity_map_version="v1"
    )
    
    # We learn at 2021-01-01 that PersonAlias is canonical_person_1
    fact_v2 = FactVersion(
        fact_version_id="fv2",
        logical_fact_id="lf1",
        subject_id="CompanyA",
        relation_id="CEO",
        object_id="canonical_person_1",
        valid_from=dt(2020, 1, 1),
        valid_to=None,
        evidence_observed_at=dt(2021, 1, 1), # Learned later
        ingested_at_real=dt(2025, 1, 1),
        supersedes_version_id="fv1",
        revision_type="alias_resolution",
        source_id="s1",
        source_url="http://s1",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="hash",
        entity_map_version="v2"
    )

    facts = [fact_v1, fact_v2]

    # Snapshot at 2020-06-01: fact_v2 is NOT known yet.
    snap_2020, _ = build_snapshot(facts, cutoff=dt(2020, 6, 1))
    assert len(snap_2020) == 1
    assert snap_2020[0].object_id == "PersonAlias"

    # Snapshot at 2021-06-01: fact_v2 IS known, supersedes fact_v1.
    snap_2021, _ = build_snapshot(facts, cutoff=dt(2021, 6, 1))
    assert len(snap_2021) == 1
    assert snap_2021[0].object_id == "canonical_person_1"


def test_retraction_closes_logical_fact():
    fact_v1 = FactVersion(
        fact_version_id="fv1",
        logical_fact_id="lf1",
        subject_id="A", relation_id="REL", object_id="B",
        valid_from=dt(2020, 1, 1), valid_to=None,
        evidence_observed_at=dt(2020, 1, 1), ingested_at_real=dt(2020, 1, 1),
        supersedes_version_id=None, revision_type="creation",
        source_id="s1", source_url="",
        evidence_span_start=0, evidence_span_end=10, evidence_text_hash="hash"
    )

    fact_v2 = FactVersion(
        fact_version_id="fv2",
        logical_fact_id="lf1",
        subject_id="A", relation_id="REL", object_id="B",
        valid_from=dt(2020, 1, 1), valid_to=None,
        evidence_observed_at=dt(2020, 2, 1), ingested_at_real=dt(2020, 2, 1),
        supersedes_version_id="fv1", revision_type="retraction",
        source_id="s2", source_url="",
        evidence_span_start=0, evidence_span_end=10, evidence_text_hash="hash"
    )

    facts = [fact_v1, fact_v2]

    snap_jan, _ = build_snapshot(facts, cutoff=dt(2020, 1, 15))
    assert len(snap_jan) == 1

    snap_feb, _ = build_snapshot(facts, cutoff=dt(2020, 2, 15))
    assert len(snap_feb) == 0  # Retracted


def test_snapshot_canonical_determinism():
    fact = FactVersion(
        fact_version_id="fv1", logical_fact_id="lf1",
        subject_id="A", relation_id="REL", object_id="B",
        valid_from=dt(2020, 1, 1), valid_to=None,
        evidence_observed_at=dt(2020, 1, 1), ingested_at_real=dt(2020, 1, 1),
        supersedes_version_id=None, revision_type="creation",
        source_id="s1", source_url="",
        evidence_span_start=0, evidence_span_end=10, evidence_text_hash="hash"
    )
    
    snap1, hash1 = build_snapshot([fact], cutoff=dt(2025, 1, 1))
    snap2, hash2 = build_snapshot([fact], cutoff=dt(2025, 1, 1))
    
    assert hash1 == hash2


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_future_effective_correction_keeps_old_fact_until_effective(builder):
    old = make_fact(
        "old",
        evidence_at=dt(2020, 1, 1),
        valid_from=dt(2020, 1, 1),
    )
    correction = make_fact(
        "correction",
        evidence_at=dt(2021, 1, 1),
        valid_from=dt(2022, 1, 1),
        parent_id="old",
        revision_type="correction",
        object_id="C",
    )

    before_effective = builder([old, correction], dt(2021, 6, 1))
    at_effective = builder([old, correction], dt(2022, 1, 1))

    if builder is build_snapshot:
        assert [fact.fact_version_id for fact in before_effective[0]] == ["old"]
        assert [fact.fact_version_id for fact in at_effective[0]] == ["correction"]
    else:
        assert [(edge.subject_id, edge.relation_id, edge.object_id) for edge in before_effective] == [
            ("A", "REL", "B")
        ]
        assert [(edge.subject_id, edge.relation_id, edge.object_id) for edge in at_effective] == [
            ("A", "REL", "C")
        ]


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_future_effective_retraction_does_not_remove_old_fact_early(builder):
    old = make_fact(
        "old",
        evidence_at=dt(2020, 1, 1),
        valid_from=dt(2020, 1, 1),
    )
    retraction = make_fact(
        "retraction",
        evidence_at=dt(2021, 1, 1),
        valid_from=dt(2022, 1, 1),
        parent_id="old",
        revision_type="retraction",
    )

    before_effective = builder([old, retraction], dt(2021, 6, 1))
    at_effective = builder([old, retraction], dt(2022, 1, 1))

    if builder is build_snapshot:
        assert [fact.fact_version_id for fact in before_effective[0]] == ["old"]
        assert at_effective[0] == []
    else:
        assert len(before_effective) == 1
        assert at_effective == []


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
@pytest.mark.parametrize(
    "facts",
    [
        [
            make_fact("revision", evidence_at=dt(2021, 1, 1), valid_from=dt(2021, 1, 1), parent_id="missing", revision_type="correction"),
        ],
        [
            make_fact("old", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1)),
            make_fact("other-logical-id", evidence_at=dt(2021, 1, 1), valid_from=dt(2021, 1, 1), parent_id="old", revision_type="correction", logical_id="lf2"),
        ],
        [
            make_fact("first", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1), parent_id="second", revision_type="correction"),
            make_fact("second", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1), parent_id="first", revision_type="correction"),
        ],
        [
            make_fact("old", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1)),
            make_fact("correction-a", evidence_at=dt(2021, 1, 1), valid_from=dt(2021, 1, 1), parent_id="old", revision_type="correction"),
            make_fact("correction-b", evidence_at=dt(2021, 1, 2), valid_from=dt(2021, 1, 1), parent_id="old", revision_type="correction"),
        ],
        [
            make_fact("duplicate", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1)),
            make_fact("duplicate", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1), object_id="C"),
        ],
    ],
    ids=["missing-parent", "cross-logical-id", "cycle", "competing-revisions", "duplicate-id"],
)
def test_revision_graph_errors_are_rejected(builder, facts):
    with pytest.raises(ContractError):
        builder(facts, dt(2022, 1, 1))


def test_production_snapshot_excludes_future_accepted_revision():
    old = make_fact(
        "old",
        evidence_at=dt(2020, 1, 1),
        valid_from=dt(2020, 1, 1),
    )
    correction = make_fact(
        "correction",
        evidence_at=dt(2021, 1, 1),
        valid_from=dt(2021, 1, 1),
        parent_id="old",
        revision_type="correction",
        object_id="C",
    )
    edges = build_edge_view(
        [old, correction],
        dt(2022, 1, 1),
        acceptance={"old": dt(2020, 1, 2), "correction": dt(2023, 1, 1)},
    )

    assert [(edge.subject_id, edge.relation_id, edge.object_id) for edge in edges] == [
        ("A", "REL", "B")
    ]


def test_production_snapshot_requires_acceptance_clock():
    fact = make_fact(
        "fact",
        evidence_at=dt(2020, 1, 1),
        valid_from=dt(2020, 1, 1),
    )

    with pytest.raises(ContractError, match="Missing accepted_into_kg_at"):
        build_edge_view([fact], dt(2021, 1, 1), acceptance={})


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_closed_correction_supersedes_open_parent_after_valid_to(builder):
    open_fact = make_fact(
        "a0",
        evidence_at=dt(2020, 1, 1),
        valid_from=dt(2020, 1, 1),
        valid_to=None,
    )
    closing_correction = make_fact(
        "a1",
        evidence_at=dt(2020, 5, 15),
        valid_from=dt(2020, 1, 1),
        valid_to=dt(2020, 6, 1),
        parent_id="a0",
        revision_type="correction",
    )

    before_obs = builder([open_fact, closing_correction], dt(2020, 5, 1))
    while_valid = builder([open_fact, closing_correction], dt(2020, 5, 20))
    at_valid_to = builder([open_fact, closing_correction], dt(2020, 6, 1))
    after_valid_to = builder([open_fact, closing_correction], dt(2020, 7, 1))

    if builder is build_snapshot:
        assert [f.fact_version_id for f in before_obs[0]] == ["a0"]
        assert [f.fact_version_id for f in while_valid[0]] == ["a1"]
        assert at_valid_to[0] == []
        assert after_valid_to[0] == []
    else:
        assert len(before_obs) == 1
        assert len(while_valid) == 1
        assert at_valid_to == []
        assert after_valid_to == []

        edges, _, exclusions = build_snapshot_edges_and_support(
            [open_fact, closing_correction],
            dt(2020, 7, 1),
            accepted_at_by_fact_id={
                "a0": open_fact.evidence_observed_at,
                "a1": closing_correction.evidence_observed_at,
            },
            require_accepted_clock=True,
        )
        assert edges == []
        reasons = {ex.fact_version_id: ex.reason_code for ex in exclusions}
        assert reasons == {
            "a0": "SUPERSEDED_BY_REVISION",
            "a1": "EXPIRED_WORLD_VALIDITY",
        }


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_late_closed_correction_preserves_past_replay_and_closes_later(builder):
    open_fact = make_fact(
        "a0",
        evidence_at=dt(2020, 1, 1),
        valid_from=dt(2020, 1, 1),
        valid_to=None,
    )
    late_close = make_fact(
        "a1",
        evidence_at=dt(2020, 6, 5),
        valid_from=dt(2020, 1, 1),
        valid_to=dt(2020, 6, 1),
        parent_id="a0",
        revision_type="correction",
    )

    before_observed = builder([open_fact, late_close], dt(2020, 6, 2))
    after_observed = builder([open_fact, late_close], dt(2020, 6, 6))

    if builder is build_snapshot:
        assert [f.fact_version_id for f in before_observed[0]] == ["a0"]
        assert after_observed[0] == []
    else:
        assert len(before_observed) == 1
        assert after_observed == []


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_retraction_with_valid_to_removes_fact_at_and_after_cutoff(builder):
    rumor = make_fact(
        "fv1",
        evidence_at=dt(2024, 1, 2),
        valid_from=dt(2024, 1, 1),
        valid_to=None,
    )
    retraction = make_fact(
        "fv_retract",
        evidence_at=dt(2024, 1, 10),
        valid_from=dt(2024, 1, 1),
        valid_to=dt(2024, 1, 10),
        parent_id="fv1",
        revision_type="retraction",
    )

    after_retract = builder([rumor, retraction], dt(2024, 1, 15))
    if builder is build_snapshot:
        assert after_retract[0] == []
    else:
        assert after_retract == []


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_early_announced_replacement_with_confirmed_expiry_has_unknown_gap(builder):
    a0 = make_fact(
        "a0",
        evidence_at=dt(2020, 5, 1),
        valid_from=dt(2020, 5, 1),
        valid_to=None,
        object_id="A",
    )
    a1_closed = make_fact(
        "a1",
        evidence_at=dt(2020, 5, 10),
        valid_from=dt(2020, 5, 1),
        valid_to=dt(2020, 5, 20),
        parent_id="a0",
        revision_type="correction",
        object_id="A",
    )
    b1_future = make_fact(
        "b1",
        evidence_at=dt(2020, 5, 10),
        valid_from=dt(2020, 5, 25),
        valid_to=None,
        parent_id="a1",
        revision_type="state_change",
        object_id="B",
    )

    facts = [a0, a1_closed, b1_future]
    at_may15 = builder(facts, dt(2020, 5, 15))
    at_may21 = builder(facts, dt(2020, 5, 21))
    at_may25 = builder(facts, dt(2020, 5, 25))

    if builder is build_snapshot:
        assert [(f.fact_version_id, f.object_id) for f in at_may15[0]] == [("a1", "A")]
        assert at_may21[0] == []
        assert [(f.fact_version_id, f.object_id) for f in at_may25[0]] == [("b1", "B")]
    else:
        assert [e.object_id for e in at_may15] == ["A"]
        assert at_may21 == []
        assert [e.object_id for e in at_may25] == ["B"]


def test_delayed_replacement_acceptance_preserves_replay_hash_and_gap():
    a0 = make_fact(
        "a0",
        evidence_at=dt(2020, 5, 1),
        valid_from=dt(2020, 5, 1),
        valid_to=None,
        object_id="A",
    )
    a1_closed = make_fact(
        "a1",
        evidence_at=dt(2020, 5, 10),
        valid_from=dt(2020, 5, 1),
        valid_to=dt(2020, 5, 20),
        parent_id="a0",
        revision_type="correction",
        object_id="A",
    )
    b1_late = make_fact(
        "b1",
        evidence_at=dt(2020, 5, 23),
        valid_from=dt(2020, 5, 20),
        valid_to=None,
        parent_id="a1",
        revision_type="state_change",
        object_id="B",
    )
    acceptance = {
        "a0": dt(2020, 5, 1),
        "a1": dt(2020, 5, 10),
        "b1": dt(2020, 5, 25),
    }

    edges_21_without_b = build_edge_view([a0, a1_closed], dt(2020, 5, 21), acceptance={"a0": dt(2020, 5, 1), "a1": dt(2020, 5, 10)})
    edges_21_with_b = build_edge_view([a0, a1_closed, b1_late], dt(2020, 5, 21), acceptance=acceptance)
    edges_24 = build_edge_view([a0, a1_closed, b1_late], dt(2020, 5, 24), acceptance=acceptance)
    edges_25 = build_edge_view([a0, a1_closed, b1_late], dt(2020, 5, 25), acceptance=acceptance)

    assert edges_21_without_b == []
    assert edges_21_with_b == []
    assert compute_graph_semantic_hash(edges_21_without_b) == compute_graph_semantic_hash(edges_21_with_b)
    assert edges_24 == []
    assert [e.object_id for e in edges_25] == ["B"]


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_multistep_chain_with_expired_intermediate_resolves_latest_valid(builder):
    a0 = make_fact("a0", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1), valid_to=None, object_id="A")
    a1 = make_fact(
        "a1",
        evidence_at=dt(2020, 2, 1),
        valid_from=dt(2020, 1, 1),
        valid_to=dt(2020, 3, 1),
        parent_id="a0",
        revision_type="correction",
        object_id="A",
    )
    a2 = make_fact(
        "a2",
        evidence_at=dt(2020, 3, 1),
        valid_from=dt(2020, 3, 1),
        valid_to=None,
        parent_id="a1",
        revision_type="state_change",
        object_id="C",
    )

    at_mar15 = builder([a0, a1, a2], dt(2020, 3, 15))
    if builder is build_snapshot:
        assert [(f.fact_version_id, f.object_id) for f in at_mar15[0]] == [("a2", "C")]
    else:
        assert [e.object_id for e in at_mar15] == ["C"]


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_competing_expired_revisions_still_rejected(builder):
    a0 = make_fact("a0", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1), valid_to=None)
    a1 = make_fact(
        "a1",
        evidence_at=dt(2020, 2, 1),
        valid_from=dt(2020, 1, 1),
        valid_to=dt(2020, 3, 1),
        parent_id="a0",
        revision_type="correction",
    )
    a2 = make_fact(
        "a2",
        evidence_at=dt(2020, 2, 2),
        valid_from=dt(2020, 1, 1),
        valid_to=dt(2020, 4, 1),
        parent_id="a0",
        revision_type="correction",
    )
    with pytest.raises(ContractError, match="Competing effective revisions"):
        builder([a0, a1, a2], dt(2020, 5, 1))


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_retraction_followed_by_restoring_correction_across_cutoffs(builder):
    a0 = make_fact("a0", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1), object_id="A")
    a1_retract = make_fact(
        "a1",
        evidence_at=dt(2020, 2, 1),
        valid_from=dt(2020, 1, 1),
        valid_to=dt(2020, 2, 1),
        parent_id="a0",
        revision_type="retraction",
        object_id="A",
    )
    a2_restore = make_fact(
        "a2",
        evidence_at=dt(2020, 3, 1),
        valid_from=dt(2020, 1, 1),
        valid_to=None,
        parent_id="a1",
        revision_type="correction",
        object_id="A",
    )

    facts = [a0, a1_retract, a2_restore]
    at_jan15 = builder(facts, dt(2020, 1, 15))
    at_feb15 = builder(facts, dt(2020, 2, 15))
    at_mar15 = builder(facts, dt(2020, 3, 15))

    if builder is build_snapshot:
        assert [f.fact_version_id for f in at_jan15[0]] == ["a0"]
        assert at_feb15[0] == []
        assert [f.fact_version_id for f in at_mar15[0]] == ["a2"]
    else:
        assert [e.object_id for e in at_jan15] == ["A"]
        assert at_feb15 == []
        assert [e.object_id for e in at_mar15] == ["A"]


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_correction_pulling_future_replacement_earlier_supersedes_open_parent(builder):
    a0 = make_fact("a0", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1), object_id="A")
    a1_future = make_fact(
        "a1",
        evidence_at=dt(2020, 2, 1),
        valid_from=dt(2020, 3, 1),
        parent_id="a0",
        revision_type="state_change",
        object_id="B",
    )
    a2_earlier = make_fact(
        "a2",
        evidence_at=dt(2020, 2, 5),
        valid_from=dt(2020, 2, 10),
        parent_id="a1",
        revision_type="correction",
        object_id="B",
    )

    at_feb15 = builder([a0, a1_future, a2_earlier], dt(2020, 2, 15))
    if builder is build_snapshot:
        assert [(f.fact_version_id, f.object_id) for f in at_feb15[0]] == [("a2", "B")]
    else:
        assert [e.object_id for e in at_feb15] == ["B"]


@pytest.mark.parametrize("builder", [build_snapshot, build_edge_view])
def test_competing_effective_branch_through_future_intermediate_rejected(builder):
    a0 = make_fact("a0", evidence_at=dt(2020, 1, 1), valid_from=dt(2020, 1, 1), object_id="A")
    a1_future = make_fact(
        "a1",
        evidence_at=dt(2020, 2, 1),
        valid_from=dt(2020, 3, 1),
        parent_id="a0",
        revision_type="state_change",
        object_id="B",
    )
    a2_earlier = make_fact(
        "a2",
        evidence_at=dt(2020, 2, 5),
        valid_from=dt(2020, 2, 10),
        parent_id="a1",
        revision_type="correction",
        object_id="B",
    )
    b1_branch = make_fact(
        "b1",
        evidence_at=dt(2020, 2, 6),
        valid_from=dt(2020, 2, 12),
        parent_id="a0",
        revision_type="state_change",
        object_id="C",
    )

    with pytest.raises(ContractError, match="Competing effective revisions"):
        builder([a0, a1_future, a2_earlier, b1_branch], dt(2020, 2, 15))
