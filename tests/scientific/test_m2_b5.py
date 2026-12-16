"""Independent regressions for the B5.3 screen, including simultaneous AB/BA resampling."""
from __future__ import annotations

from statistics.two_way_fixed_effects import fit_two_way_fe, wild_cluster_bootstrap

import numpy as np
import pytest

from scripts.m2_b5_inference import PLAN, Panel, bartlett, bootstrap_p, multipliers


def toy() -> tuple[np.ndarray, ...]:
    rng = np.random.default_rng(37)
    q, t = np.repeat(np.arange(30), 9), np.tile(np.arange(9), 30)
    keep = (q+t) % 7 != 0
    q, t = q[keep], t[keep]
    return q, t, rng.normal(size=(len(q), 4)), rng.random((len(q), 2, 2))


def residual(a: np.ndarray, q: np.ndarray, t: np.ndarray, w: np.ndarray) -> np.ndarray:
    z = np.column_stack([np.eye(30)[q], np.eye(9)[t]])
    root = np.sqrt(w)[:, None]
    return a - z @ np.linalg.lstsq(root*z, root*a, rcond=None)[0]


@pytest.mark.parametrize("equal", [True, False])
def test_all_subgroups_match_weighted_dummy_regression(equal: bool) -> None:
    q, t, x, y = toy()
    panel = Panel(q, t, equal)
    b, _, _, _ = panel.components(x, y)
    refits = panel.refits(x, y)
    for j, rows in enumerate([np.arange(len(t))]+[r for r, _ in panel.sub]):
        w = panel.w[rows]
        xx = residual(x[rows], q[rows], t[rows], w)
        slopes = np.array([((w*xx[:, i]) @ y[rows, u]) / (w @ xx[:, i]**2)
                           for i, u in zip(panel.ix, panel.iy)])
        np.testing.assert_allclose(refits[j-1] if j else b, panel.comb @ slopes if j else slopes, atol=1e-12)


def test_restricted_webb_matches_native_runner() -> None:
    q, t, x, y = toy()
    panel = Panel(q, t)
    b, s, h, hx = panel.components(x, y)
    for value in (0., -.02):
        null = np.full(5, value)
        v = multipliers(101)[0]
        prob = bootstrap_p(b[:, 1], s, h[:, 1]-value*hx, panel.comb, null, v, np.eye(9))
        fit = fit_two_way_fe(y[:, 0, 1]-value*x[:, 0], x[:, 0], q, t)
        assert prob[0] == wild_cluster_bootstrap(fit, t, n_draws=PLAN["draws"], seed=101)


@pytest.mark.parametrize("lag", [1, 2])
def test_cross_replica_dwb_direct_joint_studentization(lag: int) -> None:
    q, t, x, y = toy()
    panel = Panel(q, t)
    k = bartlett(9, lag)
    assert np.min(np.linalg.eigvalsh(k)) > 0 and k[0, lag] > 0 and k[0, lag+1] == 0
    v = multipliers(13)[lag][:33]
    b, s, h, hx = panel.components(x, y)
    value = -.02
    fast = bootstrap_p(b[:, 1], s, h[:, 1]-value*hx, panel.comb, np.full(5, value), v, k)
    # Re-absorb each pseudo outcome and sum both directional influence vectors before computing HAC.
    xx = residual(x[:, :2], q, t, panel.w)
    yy = residual(y[:, ::-1, 1], q, t, panel.w)-value*xx

    def stat(a: np.ndarray) -> float:
        norm = (xx**2).sum(axis=0)
        slope = (xx*a).sum(axis=0)/norm
        score = np.bincount(t, weights=(xx*(a-slope*xx)/norm).mean(axis=1))
        return abs(slope.mean())/np.sqrt(score @ k @ score)

    ref = stat(yy)
    count = sum(stat(residual(yy*draw[t, None], q, t, panel.w)) >= ref for draw in v)
    assert fast[1] == (1+count)/(1+len(v))


def test_missing_statistic_never_a_significant_result() -> None:
    q, t, x, y = toy()
    est = Panel(q, t)
    _, tests = est.estimate(x, y*0, multipliers(37), {1: 2.6, 2: 2.9})
    assert np.isnan(tests).all()
    with pytest.raises(ValueError, match="Full FE design"):
        est.estimate(x*0, y, multipliers(37), {1: 2.6, 2: 2.9})
