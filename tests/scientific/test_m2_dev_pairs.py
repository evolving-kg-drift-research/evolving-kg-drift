"""Safety and identification checks for the Dev-only M2-B2 study."""
from __future__ import annotations

import random
from collections import Counter

import numpy as np
import pytest

from scripts import m2_anchor_pool as pool
from scripts import m2_dev_measure as measure
from scripts import m2_dev_pairs as pairs


def miniature():
    names = [f"node{i}" for i in range(8)]
    edges = [(e, "test", names[(i+1) % 8]) for i, e in enumerate(names)]
    return {"entities": names, "relations": {"test": 0}, "triples": edges,
            "permutations": {"both": [5, 4, 7, 3, 2, 0, 1, 6]}}


def test_mapping_compensation_and_seed_domain() -> None:
    data = miniature()
    checkpoint = lambda arm: pairs.fit((data, arm, 13, (2,)))[2][2]  # noqa: E731
    baseline = checkpoint("base")
    np.testing.assert_array_equal(checkpoint("sham"), baseline)
    for arm in ("init", "negative", "both", "order"):
        assert not np.array_equal(checkpoint(arm), baseline)
    with pytest.raises(ValueError, match="Unregistered"):
        pairs.fit((data, "base", 999, (2,)))


def test_negative_proposals_refer_to_same_canonical_entities() -> None:
    rows = miniature()["permutations"]["both"]
    normal, remapped = random.Random(101), pairs.CanonicalNegative(101, rows)
    for _ in range(128):
        assert normal.random() == remapped.random()
        assert rows[normal.randint(0, 7)] == remapped.randint(0, 7)
    with pytest.raises(ValueError, match="domain"):
        remapped.randint(1, 6)


def test_swap_preserves_typed_incidence_and_has_nested_exposure() -> None:
    edges = [(f"p{i}", "works_at", f"o{i}") for i in range(80)]
    degrees = Counter(e for h, _, t in edges for e in (h, t))
    low, high = pairs.intervene(edges, degrees, "fixture")
    assert set(edges) - set(low) < set(edges) - set(high)
    for variant, n in ((low, 4), (high, 8)):
        assert len(set(variant)) == len(edges) and len(set(edges) - set(variant)) == n
        assert Counter(t for _, _, t in edges) == Counter(t for _, _, t in variant)
        assert all(a[:2] == b[:2] for a, b in zip(edges, variant))
    bad = [("p", "works_at", f"o{i}") for i in range(80)]
    with pytest.raises(ValueError, match="switches"):
        pairs.intervene(bad, degrees, "fixture")


def test_degree_merge_and_no_incomplete_score() -> None:
    b = np.repeat([0, 1, 2], [516, 60, 23])
    assert np.unique(measure.groups(b), return_counts=True)[1].tolist() == [516, 83]
    assert len(np.unique(measure.groups(np.repeat([0, 1, 2], [250, 33, 13])))) == 1
    dist = np.random.default_rng(37).uniform(size=(599, 9))
    result = measure.reduce_pair(dist, None, b)
    assert np.isfinite(result["sed"]).all()
    dist[1, 6] = np.nan
    with pytest.raises(ValueError, match="Incomplete"):
        measure.reduce_pair(dist, None, b)


def test_anchor_pool_preserves_evaluation_panel_and_unchanged_entities() -> None:
    samples = pool.contrasts(0, 0.8)
    _, cal_a, _ = next(samples)
    _, a, b = next(samples)
    assert not np.array_equal(a, cal_a)
    assert [np.bincount(pool.FOLDS[:n]).tolist() for n in pool.SIZES] == [[48]*5, [192]*5]
    for _, shifted_a, shifted_b in samples:
        np.testing.assert_array_equal(shifted_a, a)
        np.testing.assert_array_equal(shifted_b[:, ~pool.TARGET], b[:, ~pool.TARGET])
        assert not np.array_equal(shifted_b[:, pool.TARGET], b[:, pool.TARGET])
    for n in pool.SIZES:
        assert int(pool.TARGET[:n].sum()) == n // 10
