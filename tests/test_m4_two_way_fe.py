"""Unit tests for Two-Way Fixed Effects OLS and Wild Cluster Bootstrap."""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("twfe", ROOT / "src/statistics/two_way_fixed_effects.py")
assert _spec and _spec.loader
_twfe = importlib.util.module_from_spec(_spec)
sys.modules["twfe"] = _twfe
_spec.loader.exec_module(_twfe)
fit_two_way_fe = _twfe.fit_two_way_fe
two_way_demean = _twfe.two_way_demean
wild_cluster_bootstrap = _twfe.wild_cluster_bootstrap


@pytest.mark.parametrize("effect", [0.0, 1.0])
def test_exact_fit_rejects_undefined_wcb(effect: float) -> None:
    q, t = np.repeat(np.arange(4), 4), np.tile(np.arange(4), 4)
    x = np.where((q+t) % 2, 1., -1.)
    with np.errstate(divide="raise", invalid="raise"):
        fit = fit_two_way_fe(effect*x, x, q, t)
    assert fit["se"][0] == 0 and np.isnan(fit["t_stat"][0])
    with pytest.raises(ValueError, match="undefined"):
        wild_cluster_bootstrap(fit, t, n_draws=99)


@pytest.mark.parametrize(("se", "stat"), [(1., np.nan), (1., np.inf), (np.inf, 0.), (1e-12, 0.)])
def test_wcb_checks_original_statistic_before_drawing(se: float, stat: float) -> None:
    q, t = np.repeat(np.arange(4), 4), np.tile(np.arange(4), 4)
    fit = fit_two_way_fe(q*t, np.where((q+t) % 2, 1., -1.), q, t)
    fit.update(se=[se], t_stat=[stat])
    with pytest.raises(ValueError, match="undefined"):
        wild_cluster_bootstrap(fit, t, n_draws=99)


def test_two_way_demean_absorbs_query_and_time_fixed_effects() -> None:
    # 3 queries, 4 transitions
    N = 3
    T = 4
    alpha = np.array([10.0, 20.0, 30.0])
    gamma = np.array([1.0, 2.0, 3.0, 4.0])

    q_idx = np.repeat(np.arange(N), T)
    t_idx = np.tile(np.arange(T), N)

    # Pure fixed effects + zero residual
    y = np.array([alpha[q] + gamma[t] for q, t in zip(q_idx, t_idx)])
    x = np.random.randn(N * T)

    y_tilde, _ = two_way_demean(y, x, q_idx, t_idx)

    # All pure fixed effects should demean to 0
    np.testing.assert_allclose(y_tilde, 0.0, atol=1e-10)


def test_fit_two_way_fe_recovers_known_beta() -> None:
    N = 20
    T = 5
    true_beta = -0.45

    q_idx = np.repeat(np.arange(N), T)
    t_idx = np.tile(np.arange(T), N)

    rng = np.random.default_rng(7)
    alpha = rng.standard_normal(N) * 2.0
    gamma = rng.standard_normal(T) * 1.5

    x = rng.standard_normal(N * T)
    noise = rng.standard_normal(N * T) * 0.05

    y = np.array([alpha[q] + gamma[t] + true_beta * x[i] + noise[i]
                  for i, (q, t) in enumerate(zip(q_idx, t_idx))])

    res = fit_two_way_fe(y, x, q_idx, t_idx)
    assert abs(res["beta"][0] - true_beta) < 0.05
    assert res["t_stat"][0] < -2.0  # highly significant negative effect

    p_val = wild_cluster_bootstrap(res, t_idx, n_draws=199, seed=42)
    assert p_val < 0.05


def test_wild_cluster_bootstrap_uses_restricted_y_tilde() -> None:
    # Under H0 (true_beta = 0), restricted WCR draws y_star = v * y_tilde.
    # Corrupting unrestricted residuals should not affect restricted bootstrap.
    N = 15
    T = 6
    q_idx = np.repeat(np.arange(N), T)
    t_idx = np.tile(np.arange(T), N)

    rng = np.random.default_rng(123)
    x = rng.standard_normal(N * T)
    y = rng.standard_normal(N * T)  # Pure noise, beta = 0

    res = fit_two_way_fe(y, x, q_idx, t_idx)
    p_val_original = wild_cluster_bootstrap(res, t_idx, n_draws=99, seed=42)

    # Corrupt unrestricted residuals
    res_corrupted = dict(res)
    res_corrupted["residuals"] = np.full_like(res["residuals"], 99999.0)
    p_val_after = wild_cluster_bootstrap(res_corrupted, t_idx, n_draws=99, seed=42)

    # Must be bit-identical because restricted WCR uses y_tilde under H0, not residuals
    assert p_val_original == p_val_after


def _explicit_dummy_twfe_and_wcb(
    y: np.ndarray,
    x: np.ndarray,
    q_idx: np.ndarray,
    t_idx: np.ndarray,
    n_draws: int,
    seed: int,
) -> tuple[float, float, float, float]:
    """Reference brute-force TWFE + WCR-t using explicit query/time dummy matrices."""
    x_mat = x.reshape(-1, 1) if x.ndim == 1 else x
    K = x_mat.shape[1]
    uq, q_inv = np.unique(q_idx, return_inverse=True)
    ut, t_inv = np.unique(t_idx, return_inverse=True)
    n_q, G = len(uq), len(ut)
    M = len(y)

    # Full dummy matrix D = [Q_dummies (n_q), T_dummies (G - 1)] for connected panel
    D_q = np.eye(n_q)[q_inv]
    D_t = np.eye(G)[t_inv][:, 1:]
    D = np.hstack([D_q, D_t])
    X_full = np.hstack([x_mat, D])

    # Project out D via QR for exact residualization
    Q_orth, _ = np.linalg.qr(D, mode="reduced")

    def project(arr: np.ndarray) -> np.ndarray:
        return arr - Q_orth @ (Q_orth.T @ arr)

    # Unrestricted OLS
    coef_full = np.linalg.lstsq(X_full, y, rcond=None)[0]
    beta_hat = float(coef_full[0])
    res_full = y - X_full @ coef_full

    x_tilde = project(x_mat)
    XtX_inv = np.linalg.inv(x_tilde.T @ x_tilde)

    # Nested-FE CRV1 adjustment (time FE nested inside time clusters)
    df_adj = (G / (G - 1)) * ((M - 1) / (M - K - (n_q - 1)))

    def cluster_se0(res_vec: np.ndarray) -> float:
        meat = np.zeros((K, K))
        for g in range(G):
            idx = t_inv == g
            sg = x_tilde[idx].T @ res_vec[idx]
            meat += np.outer(sg, sg)
        cov = df_adj * (XtX_inv @ meat @ XtX_inv)
        return math.sqrt(float(cov[0, 0]))

    se_hat = cluster_se0(res_full)
    t_orig = abs(beta_hat / se_hat)

    # Restricted residuals under H0: beta_0 = 0 (regress y on [x[:, 1:], D])
    X_rest = D if K == 1 else np.hstack([x_mat[:, 1:], D])
    coef_rest = np.linalg.lstsq(X_rest, y, rcond=None)[0]
    e_r = y - X_rest @ coef_rest

    webb = np.array([-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)])
    rng = np.random.default_rng(seed)
    extreme = 0
    for _ in range(n_draws):
        v_g = rng.choice(webb, size=G)
        y_star = v_g[t_inv] * e_r
        # Explicit full-dummy OLS on y_star (re-estimates all query & time FEs!)
        coef_star = np.linalg.lstsq(X_full, y_star, rcond=None)[0]
        res_star = y_star - X_full @ coef_star
        se_star = cluster_se0(res_star)
        t_star = abs(float(coef_star[0]) / se_star) if se_star > 1e-12 else 0.0
        if t_star >= t_orig:
            extreme += 1

    return beta_hat, se_hat, t_orig, (extreme + 1) / (n_draws + 1)


def test_wcb_matches_explicit_dummy_ols_exact() -> None:
    """Verify fast Roodman et al. (2019) FE-projected WCB matches explicit-dummy OLS bit-for-bit."""
    rng = np.random.default_rng(2026)
    n_q, n_t = 12, 6
    # Unbalanced staggered panel (every query observed >= 2 times, connected graph)
    entries = rng.integers(0, n_t - 2, size=n_q)
    q_idx, t_idx = np.nonzero(np.arange(n_t)[None, :] >= entries[:, None])
    alpha = rng.normal(0.0, 2.0, size=n_q)
    gamma = rng.normal(0.0, 1.0, size=n_t)
    x = rng.normal(0.0, 1.0, size=len(q_idx))
    y = alpha[q_idx] + gamma[t_idx] + 0.15 * x + rng.normal(0.0, 0.5, size=len(q_idx))

    fit = fit_two_way_fe(y, x, q_idx, t_idx)
    p_fast = wild_cluster_bootstrap(fit, t_idx, n_draws=199, seed=101)
    beta_ref, se_ref, t_ref, p_ref = _explicit_dummy_twfe_and_wcb(y, x, q_idx, t_idx, n_draws=199, seed=101)

    np.testing.assert_allclose(fit["beta"][0], beta_ref, rtol=1e-10, atol=1e-10)
    np.testing.assert_allclose(fit["se"][0], se_ref, rtol=1e-10, atol=1e-10)
    np.testing.assert_allclose(abs(fit["t_stat"][0]), t_ref, rtol=1e-10, atol=1e-10)
    assert p_fast == p_ref


def test_unbalanced_demean_precision_and_noncontiguous_indices() -> None:
    """Two disconnected bipartite components with non-contiguous IDs converge to < 1e-10."""
    # Component 1: queries {10, 20} x times {0, 1}
    # Component 2: queries {50, 60} x times {5, 6}
    q_idx = np.array([10, 10, 20, 20, 50, 50, 60, 60])
    t_idx = np.array([0, 1, 0, 1, 5, 6, 5, 6])
    rng = np.random.default_rng(99)
    x = rng.standard_normal(len(q_idx))
    y = rng.standard_normal(len(q_idx))

    y_tilde, x_tilde = two_way_demean(y, x, q_idx, t_idx)
    for q in np.unique(q_idx):
        assert abs(float(np.mean(y_tilde[q_idx == q]))) < 1e-10
        assert abs(float(np.mean(x_tilde[q_idx == q]))) < 1e-10
    for t in np.unique(t_idx):
        assert abs(float(np.mean(y_tilde[t_idx == t]))) < 1e-10
        assert abs(float(np.mean(x_tilde[t_idx == t]))) < 1e-10

    fit = fit_two_way_fe(y, x, q_idx, t_idx)
    assert fit["n_components"] == 2
    assert fit["k_non_nested_fe"] == 2  # 4 unique queries - 2 connected components


def test_wcb_with_extra_control_covariate() -> None:
    """K = 2 (exposure + control covariate) matches explicit-dummy restricted WCR OLS."""
    rng = np.random.default_rng(314)
    n_q, n_t = 14, 6
    entries = rng.integers(0, n_t - 2, size=n_q)
    q_idx, t_idx = np.nonzero(np.arange(n_t)[None, :] >= entries[:, None])
    M = len(q_idx)
    x_mat = np.column_stack([rng.normal(0.0, 1.0, size=M), rng.normal(0.0, 1.5, size=M)])
    y = rng.normal(0.0, 1.0, size=n_q)[q_idx] + rng.normal(0.0, 0.5, size=n_t)[t_idx] + 0.1 * x_mat[:, 0] + 0.6 * x_mat[:, 1] + rng.normal(0.0, 0.4, size=M)

    fit = fit_two_way_fe(y, x_mat, q_idx, t_idx)
    p_fast = wild_cluster_bootstrap(fit, t_idx, n_draws=149, seed=77)
    beta_ref, se_ref, t_ref, p_ref = _explicit_dummy_twfe_and_wcb(y, x_mat, q_idx, t_idx, n_draws=149, seed=77)

    np.testing.assert_allclose(fit["beta"][0], beta_ref, rtol=1e-10, atol=1e-10)
    np.testing.assert_allclose(fit["se"][0], se_ref, rtol=1e-10, atol=1e-10)
    np.testing.assert_allclose(abs(fit["t_stat"][0]), t_ref, rtol=1e-10, atol=1e-10)
    assert p_fast == p_ref
