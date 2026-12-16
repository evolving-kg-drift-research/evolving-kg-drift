"""Dev B4 checks. No production snapshots required."""
from __future__ import annotations

import numpy as np
import pytest

from scripts.m2_b4_diagnostics import crossed
from scripts.m2_b4_fit import CAL, EVAL, domain
from scripts.m2_b4_scores import compare, peer_sets, score


def test_crossed_center_and_rotation_recover_diagonal_only() -> None:
    x = np.random.default_rng(13).normal(size=(3, 50, 4))
    z = x[..., ::-1]+2.0
    y = crossed(x, x, z, np.arange(50) % 5)
    np.testing.assert_allclose(y[[0, 1], [0, 1]], 0, atol=1e-12)
    assert min(y[0, 1].mean(), y[1, 0].mean()) > .1


def test_disjoint_random_streams() -> None:
    assert len({domain(t, i) for t in ("a", "b") for i in range(CAL+EVAL)}) == 2*(CAL+EVAL)


@pytest.mark.parametrize("knn", [False, True])
def test_no_self_in_any_training_block(knn: bool) -> None:
    rng = np.random.default_rng(101)
    degree = np.repeat([1, 3, 12], [60, 35, 20])
    peers = peer_sets(degree, knn)
    ref = rng.random((CAL, len(degree)))
    x = ref[0].copy()
    base = score(x, ref, peers)
    ref[:, 20] = 1000
    changed = score(x, ref, peers)
    for k in base:
        assert base[k][20] == changed[k][20]
    assert len(peers[0]) == (50 if knn else 59)
    assert all(len(set(v)) == len(v) and i not in v for i, v in enumerate(peers))


def test_calibration_rejects_pseudoreplication_and_degeneracy() -> None:
    with pytest.raises(ValueError):
        peer_sets(np.ones(50), True)
    refs = np.ones((6, 51))
    peers = peer_sets(np.ones(51), False)
    with pytest.raises(ValueError):
        score(np.zeros(51), refs, peers)
    refs[0, 2] = np.nan
    with pytest.raises(ValueError):
        score(np.zeros(51), refs, peers)


def test_order_statistics_ties_and_clipping() -> None:
    degree = np.ones(51)
    ref = np.arange(51.)[None, :]/51
    x = np.full(51, 48/51)
    values = score(x, ref, peer_sets(degree, False))
    assert values["q95"][0] == 48/51 and not values["q"][0]
    assert values["rank"][0] == 47.5/50
    x[0] = 0
    values = score(x, ref, peer_sets(degree, False))
    assert values["r"][0] < 0 and values["mad_z"][0] < 0 and values["sed"][0] == 0
    a = np.array([0., 1., 1.])
    b = np.array([0., 1., 2.])
    comp = compare(a, b)
    np.testing.assert_allclose([comp["win"], comp["tie"], comp["auc"]], [2/3, 2/3, 5.5/9])


def test_fresh_twfe_and_resampling_on_unbalanced_repeated_panel() -> None:
    from scripts.m2_b4_inference import GROUPS, methods, within

    rng = np.random.default_rng(101)
    q, t = np.repeat(np.arange(36), 9), np.tile(np.arange(9), 36)
    keep = (2*q+t) % 5 != 0
    q, t = q[keep], t[keep]
    x = rng.normal(size=len(q))
    y = rng.random((len(q), 2))
    for periods in (*GROUPS["gap"], *GROUPS["contiguous"]):
        mask = np.isin(t, periods)
        a = np.column_stack([np.eye(36)[q[mask]], np.eye(9)[t[mask]]])
        expected = x[mask] - a @ np.linalg.lstsq(a, x[mask], rcond=None)[0]
        np.testing.assert_allclose(within(x[mask], q[mask], t[mask]), expected, atol=1e-11)
    values = methods(x, y, q, t, np.array([0., .01]), 101, validate=True)
    assert set(values) == {"webb", "cv3j", "contiguous", "gap"}
    assert all(v[0, 0] == v[1, 0] for v in values.values())
    failed = methods(np.ones(len(x)), y, q, t, np.zeros(2), 101)
    assert all(np.isnan(v).all() for v in failed.values())


def test_controls_keep_old_incidence_and_never_update_inputs() -> None:
    from scripts.m2_b3 import graph
    from scripts.m2_b4_fit import build

    edges = [(f"h{i}", "works_at", f"t{i}") for i in range(3)]
    edges += [(f"x{i}_{j}", "other", f"t{i}") for i in range(3) for j in range(3*i)]
    additions = [(f"new{i}", "works_at", f"fresh{i}") for i in range(3)]
    first = graph(edges)
    last = graph(edges+additions+[("h0", "works_at", "fresh1")])
    result = build(first, last, "fixture")
    assert len(result["swaps"]) == 3
    assert set(result["apart"]["triples"]) == set(edges+additions)
    assert result["apart"]["degree"] == result["joined"]["degree"]
    assert first["triples"] == edges and last["triples"][-1] == ("h0", "works_at", "fresh1")
    assert build(first, last, "fixture") == result


def test_group_missing_max_query_id() -> None:
    from scripts.m2_b4_inference import recurring_mask

    q = np.array([0, 0, 1, 1, 7, 7])
    keep = np.array([True, True, False, True, False, False])
    np.testing.assert_array_equal(recurring_mask(q, keep), [True, True, False, False, False, False])
