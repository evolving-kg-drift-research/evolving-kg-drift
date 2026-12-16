from __future__ import annotations

import pytest

from kg_pipeline.stage413_v2 import draw_ids, in_core
from temporal.schema import ContractError


def test_d19_after_effective_projection() -> None:
    assert in_core("works_at")
    for relation in ("version_of", "succeeded_by", "is_CEO_of"):
        assert not in_core(relation)
    with pytest.raises(ContractError):
        in_core("typo")


def test_fact_sampling_without_replacement_or_url_deduplication() -> None:
    frame = {"works_at": ["b", "a"], "based_on": ["c", "d", "e"]}
    allocation = {"works_at": 2, "based_on": 1}
    sample = draw_ids(frame, allocation, "test")
    assert len(set(sample)) == 3 and {"a", "b"} <= set(sample)
    assert sample == draw_ids(
        {k: v[::-1] for k, v in reversed(frame.items())}, allocation, "test"
    )
    for invalid in (["a"], ["a", "a"], ["a", "c"]):
        with pytest.raises(ContractError):
            draw_ids({**frame, "works_at": invalid}, allocation, "test")


def test_d19_tiny_snapshot_after_clock_and_revision_resolution() -> None:
    from dataclasses import replace
    from datetime import datetime, timezone

    from temporal.schema import FactVersion
    from temporal.snapshot import build_snapshot_edges_and_support

    t1, t2, t3 = [datetime(2026, month, 1, tzinfo=timezone.utc) for month in (1, 2, 3)]
    base = FactVersion(
        fact_version_id="old",
        logical_fact_id="lf",
        subject_id="A",
        relation_id="works_at",
        object_id="B",
        valid_from=t1,
        valid_to=None,
        evidence_observed_at=t1,
        ingested_at_real=t1,
        supersedes_version_id=None,
        revision_type="creation",
        source_id="s",
        source_url="https://example.test",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="a" * 64,
    )
    facts = [
        base,
        replace(
            base,
            fact_version_id="new",
            object_id="C",
            valid_from=t2,
            supersedes_version_id="old",
            revision_type="correction",
        ),
        replace(
            base,
            fact_version_id="stop",
            object_id="C",
            valid_from=t3,
            evidence_observed_at=t3,
            ingested_at_real=t3,
            supersedes_version_id="new",
            revision_type="retraction",
        ),
    ]
    for rel in ("version_of", "succeeded_by"):
        facts.append(
            replace(base, relation_id=rel, logical_fact_id=rel, fact_version_id=rel)
        )
    for cutoff, expected in ((t1, ["B"]), (t2, ["C"]), (t3, [])):
        for ordered in (facts, facts[::-1]):
            edges, _, _ = build_snapshot_edges_and_support(
                ordered,
                cutoff,
                accepted_at_by_fact_id={
                    f.fact_version_id: f.evidence_observed_at for f in facts
                },
                require_accepted_clock=True,
            )
            assert {e.relation_id for e in edges} >= {"version_of", "succeeded_by"}
            assert [e.object_id for e in edges if in_core(e.relation_id)] == expected
