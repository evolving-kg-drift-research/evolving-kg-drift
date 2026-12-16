"""Unit tests for Dev backbone held-out Link Prediction evaluation."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
MEAS_DIR = ROOT / "research_notes" / "M2-B5-20261213" / "measurement"
for _p in (str(ROOT / "src"), str(MEAS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eval_dev_backbone_quality as eq  # noqa: E402
from kge.validation import (  # noqa: E402
    filtered_reciprocal_ranks,
    frequency_baseline_reciprocal_ranks,
    make_folds,
)


def _toy_graph() -> tuple[list[str], list[str], list[tuple[str, str, str]]]:
    entities = [f"e{i}" for i in range(8)]
    relations = ["r0", "r1"]
    triples = [
        ("e0", "r0", "e1"),
        ("e1", "r0", "e2"),
        ("e2", "r0", "e3"),
        ("e3", "r0", "e0"),
        ("e0", "r1", "e2"),
        ("e2", "r1", "e0"),
        ("e1", "r1", "e3"),
        ("e3", "r1", "e1"),
        ("e4", "r0", "e5"),
        ("e5", "r0", "e6"),
        ("e6", "r0", "e7"),
        ("e7", "r0", "e4"),
        ("e4", "r1", "e6"),
        ("e6", "r1", "e4"),
        ("e5", "r1", "e7"),
        ("e7", "r1", "e5"),
    ]
    return entities, relations, triples


def test_filtered_link_metrics_parity_and_monotonicity() -> None:
    entities, relations, triples = _toy_graph()
    e2i = {e: i for i, e in enumerate(entities)}
    r2i = {r: i for i, r in enumerate(relations)}
    rng = np.random.default_rng(42)
    ent_emb = rng.normal(size=(len(entities), 8))
    rel_emb = rng.normal(size=(len(relations), 8))
    held_out = triples[:4]

    ref_rr = filtered_reciprocal_ranks(ent_emb, rel_emb, e2i, r2i, held_out, triples)
    got = eq.filtered_link_metrics(ent_emb, rel_emb, e2i, r2i, held_out, triples)

    np.testing.assert_allclose(got["rr"], ref_rr, atol=1e-12, rtol=0.0)
    assert np.all(got["hits1"] <= got["hits3"] + 1e-12)
    assert np.all(got["hits3"] <= got["hits10"] + 1e-12)
    assert np.all((got["hits1"] >= 0.0) & (got["hits10"] <= 1.0))


def test_frequency_baseline_metrics_parity() -> None:
    entities, _, triples = _toy_graph()
    e2i = {e: i for i, e in enumerate(entities)}
    held_out = triples[:4]
    train = triples[4:]

    ref_rr = frequency_baseline_reciprocal_ranks(e2i, train, held_out, triples)
    got = eq.frequency_baseline_metrics(e2i, train, held_out, triples)

    np.testing.assert_allclose(got["rr"], ref_rr, atol=1e-12, rtol=0.0)
    assert np.all(got["hits1"] <= got["hits3"] + 1e-12)
    assert np.all(got["hits3"] <= got["hits10"] + 1e-12)


def test_eval_fold_worker_determinism_and_no_orphan_guard() -> None:
    entities, relations, triples = _toy_graph()
    folds = make_folds(triples, k=4, snapshot_id="TOY", salt="s3-valfold-v1")
    held_out = next(f for f in folds if len(f) > 0)

    task = ("TOY", 0, 13, entities, relations, triples, held_out, (5, 10))
    r1 = eq.eval_fold_worker(task)
    r2 = eq.eval_fold_worker(task)
    assert r1 == r2
    assert set(r1["epoch_mrr"].keys()) == {5, 10}

    # Orphan entity guard must fail closed
    bad_triples = list(triples) + [("e_orphan", "r0", "e0")]
    bad_entities = list(entities) + ["e_orphan"]
    bad_task = (
        "TOY",
        0,
        13,
        bad_entities,
        relations,
        bad_triples,
        [("e_orphan", "r0", "e0")],
        (5,),
    )
    with pytest.raises(ValueError, match="orphaned"):
        eq.eval_fold_worker(bad_task)
