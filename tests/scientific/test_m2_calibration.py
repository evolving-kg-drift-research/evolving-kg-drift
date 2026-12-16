"""Method B. No production data or downstream outcomes."""
from __future__ import annotations

from collections import Counter

import numpy as np
import pytest

from scripts import m2_calibration_study as study
from scripts.m2_graph_controls import fixture


def test_graph_swap_has_no_noop_duplicates_or_degree_change() -> None:
    base, new, selected, touched = fixture()
    assert len(base) == len(new) == len(set(base)) == len(set(new)) == 360
    assert len(selected) == 18 and not selected & touched
    assert len(set(base) - set(new)) == len(set(new) - set(base)) == 72
    for col in range(3):
        assert Counter(t[col] for t in base) == Counter(t[col] for t in new)
    for a, b in zip(base, new):
        assert (a != b) == (a[0] in selected)
        assert a[:2] == b[:2] and a[2].startswith("org-") and b[2].startswith("org-")


def test_strict_q95_ties_lto_and_threshold() -> None:
    noise = np.arange(80, dtype=float)
    delta = np.zeros_like(noise)
    delta[-1] = 75
    group = np.zeros(80, dtype=int)
    values = study.lto(delta, noise, group, verify=True)
    assert values["q95"][-1] == 75 and not values["q_call"][-1]
    noise[-1], delta[-1] = 1e4, 75.1
    changed = study.lto(delta, noise, group, verify=True)
    assert changed["q_call"][-1]
    for key in ("q95", "mad", "center"):
        assert changed[key][-1] == values[key][-1]
    assert np.isclose(values["sed"][-1], 36 / (1.4826 * 20 + 1e-4))


def test_no_score_with_incomplete_support_or_zero_mad() -> None:
    group = np.zeros(50, dtype=int)
    with pytest.raises(ValueError, match="Insufficient"):
        study.lto(group, np.arange(50), group)
    group = np.zeros(51, dtype=int)
    with pytest.raises(ValueError, match="MAD"):
        study.lto(np.ones(51), np.zeros(51), group)
    for column in range(9):
        dist = np.ones((51, 9))
        dist[0, column] = np.nan
        with pytest.raises(ValueError, match="nine distances"):
            study.scores(dist, group, None, False)


def test_failed_pair_rejects_entire_measurement() -> None:
    n = 180
    rng = np.random.default_rng(13)
    a = study.unit(rng.normal(size=(3, n, study.DIM)))
    folds = np.arange(n) % 5
    with pytest.raises(ValueError, match="three-seed"):
        study.align(a[:2], a, folds)
    b = a.copy()
    b[2] = 0
    audit = []
    with pytest.raises(study.AlignmentUnavailable, match="comparison 2"):
        study.align(a, b, folds, audit)
    assert len(audit) == 45
    assert {r["pair"] for r in audit if not r["valid"]} == {2, 7, 8}
    distances, diag = study.align(a, a, folds)
    assert distances.shape == (n, 9) and diag.shape == (9, 5, 5)
    assert np.max(distances[:, :3]) < 1e-12


def test_same_seed_innovations_and_independent_calibration_stream() -> None:
    buckets = np.repeat(np.arange(3), 80)
    target = np.arange(len(buckets)) % 10 == 0
    scenario = study.DESIGN["scenarios"][0]
    gen = study.simulate(1, scenario, buckets, target)
    _, ref, _ = next(gen)
    _, a, b = next(gen)
    assert not np.array_equal(a, ref)
    for _, left, right in gen:
        np.testing.assert_array_equal(a, left)
        np.testing.assert_array_equal(b[:, ~target], right[:, ~target])
        assert not np.array_equal(b[:, target], right[:, target])
    _, ref2, _ = next(study.simulate(1, scenario, buckets, target))
    np.testing.assert_array_equal(ref, ref2)


def test_endpoint_order_and_positive_part_artifact() -> None:
    p = 0.1 + 0.001 * np.arange(51)
    q = p + 0.2
    dist = np.column_stack([p, p, p, p, p, p, q, q, q])
    group = np.zeros(51, dtype=int)
    fwd = study.scores(dist, group, None, True)
    rev = study.scores(dist[:, [0, 1, 2, 6, 7, 8, 3, 4, 5]], group, None, True)
    for key in ("sed", "q95", "r", "pseudo"):
        np.testing.assert_allclose(fwd["within6"][key], rev["within6"][key])
    assert np.isclose(fwd["within6"]["pseudo_r"][25], 0.0)
    assert fwd["within6"]["pseudo"][25] > 5.16
    assert fwd["left3"]["center"][25] != rev["left3"]["center"][25]


def test_intervention_summary_is_paired_by_replication() -> None:
    rows = [dict(block=i, group="target", method="within6", angle=angle, scenario="iid",
                 n=24, sed_call=(i % 2 + angle) / 2)
            for angle in (0, 0.5) for i in range(study.DESIGN["blocks"])]
    effect = study.summarize(rows)[1]
    assert effect["sed_call_mcse"] > 0
    assert effect["sed_call_minus_zero"] == 0.25
    assert effect["sed_call_minus_zero_mcse"] == 0
    with pytest.raises(ValueError, match="simulation blocks"):
        study.summarize(rows[:-1])
