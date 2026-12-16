"""Unit tests for M2-B5.1b Step 3 statistical helpers (cluster CIs & Smyth/LOO EB-log)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import methods as meth  # noqa: E402


def test_digamma_trigamma_identities() -> None:
    # Known exact values: psi_1(1) = pi^2/6, psi_1(1/2) = pi^2/2, psi_1(5/2) = pi^2/2 - 4 - 4/9
    assert float(meth.trigamma(1.0)) == pytest.approx(math.pi**2 / 6.0, rel=1e-11)
    assert float(meth.trigamma(0.5)) == pytest.approx(math.pi**2 / 2.0, rel=1e-11)
    assert float(meth.trigamma(2.5)) == pytest.approx(math.pi**2 / 2.0 - 4.0 - 4.0 / 9.0, rel=1e-11)
    # Recurrence psi(x + 1) - psi(x) == 1/x
    for x in (0.5, 1.5, 2.5, 7.0, 15.0):
        assert float(meth.digamma(x + 1.0) - meth.digamma(x)) == pytest.approx(1.0 / x, rel=1e-11)


def test_block_ci_fail_closed_zero_variance() -> None:
    x = np.full((3, 16, 2), 0.05, dtype=np.float64)
    n = np.array([13.0, 48.0])
    for ci in (
        meth.block_t_ci(x),
        meth.korn_graubard_wilson_ci(x, n),
        meth.arcsine_block_t_ci(x),
        meth.block_bootstrap_ci(x, n_boot=199, seed=1, method="percentile"),
        meth.block_bootstrap_ci(x, n_boot=199, seed=1, method="bca"),
    ):
        assert not ci["valid"].any()
        assert not ci["inside"].any()
        assert not ci["outside"].any()


def test_kg_wilson_asymmetry_and_bounds() -> None:
    rng = np.random.default_rng(42)
    x = rng.binomial(48, 0.05, size=(50, 48, 1)) / 48.0
    ci = meth.korn_graubard_wilson_ci(x, np.array([48.0]))
    assert ci["valid"].all()
    assert (ci["left"] >= 0.0).all() and (ci["right"] <= 1.0).all()
    p_hat = x.mean(axis=1)
    # Near p=0.05, Wilson score CI is strictly right-asymmetric: (right - p_hat) > (p_hat - left)
    assert ((ci["right"] - p_hat) > (p_hat - ci["left"])).all()


def test_smyth_prior_homoscedastic_vs_heteroscedastic() -> None:
    rng = np.random.default_rng(123)
    # Pure homoscedastic chi2_5 / 5 variances -> d0 should be very large or inf
    s2_hom = rng.chisquare(df=5, size=5000) / 5.0 * 0.04
    d0_hom, s0_hom = meth.estimate_smyth_prior(s2_hom, df=5)
    assert math.isinf(d0_hom) or d0_hom > 40.0
    assert s0_hom == pytest.approx(0.04, rel=0.10)

    # Strong heteroscedasticity (Inv-Gamma / lognormal true variance spread) -> finite modest d0
    true_var = 0.04 * np.exp(rng.normal(scale=0.8, size=5000))
    s2_het = true_var * rng.chisquare(df=5, size=5000) / 5.0
    d0_het, _ = meth.estimate_smyth_prior(s2_het, df=5)
    assert math.isfinite(d0_het) and 1.0 < d0_het < 15.0


def test_eb_log_loo_empirical_rejects_bad_inputs_and_calibrates() -> None:
    rng = np.random.default_rng(77)
    deg = np.log1p(rng.integers(1, 30, size=300).astype(float))
    cal_y = rng.normal(loc=-4.0, scale=0.2, size=(300, 6))
    fit = meth.fit_eb_log_calibration(cal_y, deg, var_mode="smyth_eb", quantile_mode="loo_empirical")
    assert fit["q95_log"].shape == (300,)
    assert np.isfinite(fit["q95_log"]).all()
    assert 1.2 < float(fit["crit"]) < 2.5

    bad = cal_y.copy()
    bad[0, 0] = np.nan
    with pytest.raises(ValueError, match="Non-finite"):
        meth.fit_eb_log_calibration(bad, deg)
    with pytest.raises(ValueError, match="B >= 3"):
        meth.fit_eb_log_calibration(cal_y[:, :2], deg)
