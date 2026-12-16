"""Two-Way Fixed Effects OLS estimation, Transition-clustered WCB inference, and pseudo-drift falsification.

Implements exact within-transformation (balanced and unbalanced panels), nested-FE CRV1
degrees-of-freedom adjustment (Cameron & Miller 2015; Correia 2016), and exact Restricted
Wild Cluster Bootstrap-t with Webb 6-point weights re-projecting fixed effects on bootstrap
residuals via the linear cluster-projection identity of Roodman et al. (2019).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np


def _prepare_panel_indices(
    query_indices: np.ndarray,
    time_indices: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, int, int, bool]:
    """Map arbitrary discrete query/time labels to contiguous 0..N-1 / 0..T-1 indices."""
    q_arr = np.asarray(query_indices)
    t_arr = np.asarray(time_indices)
    if q_arr.shape != t_arr.shape or q_arr.ndim != 1 or len(q_arr) == 0:
        raise ValueError("query_indices and time_indices must be non-empty 1D arrays of equal length")
    _, q_inv = np.unique(q_arr, return_inverse=True)
    _, t_inv = np.unique(t_arr, return_inverse=True)
    n_q = int(q_inv.max()) + 1
    n_t = int(t_inv.max()) + 1

    is_balanced = False
    if len(q_inv) == n_q * n_t:
        counts = np.zeros((n_q, n_t), dtype=np.int64)
        np.add.at(counts, (q_inv, t_inv), 1)
        is_balanced = bool(np.all(counts == 1))
    return q_inv, t_inv, n_q, n_t, is_balanced


def _count_bipartite_components(q_inv: np.ndarray, t_inv: np.ndarray, n_q: int, n_t: int) -> int:
    """Count connected components in the bipartite (query, time) observation graph."""
    parent = list(range(n_q + n_t))

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for q, t in zip(q_inv.tolist(), t_inv.tolist()):
        rq = find(q)
        rt = find(n_q + t)
        if rq != rt:
            parent[rq] = rt

    return len({find(node) for node in range(n_q + n_t)})


def _demean_array(
    arr: np.ndarray,
    q_inv: np.ndarray,
    t_inv: np.ndarray,
    n_q: int,
    n_t: int,
    is_balanced: bool,
    *,
    tol: float = 1e-12,
    max_iter: int = 500,
) -> np.ndarray:
    """Project a 1D (M,) or 2D (M, P) array onto the orthogonal complement of two-way fixed effects."""
    data = np.asarray(arr, dtype=float)
    was_1d = data.ndim == 1
    mat = data.reshape(-1, 1).copy() if was_1d else data.copy()
    n_cols = mat.shape[1]

    if is_balanced:
        grid = np.empty((n_q, n_t, n_cols), dtype=float)
        grid[q_inv, t_inv, :] = mat
        mean_q = grid.mean(axis=1, keepdims=True)
        mean_t = grid.mean(axis=0, keepdims=True)
        grand = grid.mean(axis=(0, 1), keepdims=True)
        res = (grid - mean_q - mean_t + grand)[q_inv, t_inv, :]
        return res[:, 0] if was_1d else res

    q_counts = np.bincount(q_inv, minlength=n_q).astype(float)[:, None]
    t_counts = np.bincount(t_inv, minlength=n_t).astype(float)[:, None]

    for _ in range(max_iter):
        prev = mat.copy()

        q_sums = np.zeros((n_q, n_cols), dtype=float)
        np.add.at(q_sums, q_inv, mat)
        mat -= (q_sums / q_counts)[q_inv]

        t_sums = np.zeros((n_t, n_cols), dtype=float)
        np.add.at(t_sums, t_inv, mat)
        mat -= (t_sums / t_counts)[t_inv]

        if float(np.max(np.abs(mat - prev))) < tol:
            break

    return mat[:, 0] if was_1d else mat


def two_way_demean(
    y: np.ndarray,
    x: np.ndarray,
    query_indices: np.ndarray,
    time_indices: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Demean y and x across query fixed effects (i) and transition fixed effects (t).

    For balanced panels, applies exact closed-form two-way demeaning:
      y_tilde = y - mean_i(y) - mean_t(y) + grand_mean(y)
    For unbalanced panels, runs vectorized alternating projections until < 1e-12 convergence.
    """
    q_inv, t_inv, n_q, n_t, is_balanced = _prepare_panel_indices(query_indices, time_indices)
    y_tilde = _demean_array(y, q_inv, t_inv, n_q, n_t, is_balanced)
    x_tilde = _demean_array(x, q_inv, t_inv, n_q, n_t, is_balanced)
    return y_tilde, x_tilde


def fit_two_way_fe(
    y: np.ndarray,
    x: np.ndarray,
    query_indices: np.ndarray,
    time_indices: np.ndarray,
) -> dict[str, Any]:
    """Fit Two-Way Fixed Effects OLS on demeaned panel with transition-clustered CRV1 SE."""
    y_arr = np.asarray(y, dtype=float)
    x_arr = np.asarray(x, dtype=float)
    x_mat = x_arr.reshape(-1, 1) if x_arr.ndim == 1 else x_arr

    q_inv, t_inv, n_q, n_t, is_balanced = _prepare_panel_indices(query_indices, time_indices)
    y_tilde = _demean_array(y_arr, q_inv, t_inv, n_q, n_t, is_balanced)
    x_tilde = _demean_array(x_mat, q_inv, t_inv, n_q, n_t, is_balanced)

    # OLS on within-transformed data: beta = (X'^X)^(-1) X'Y
    XtX = x_tilde.T @ x_tilde
    if np.linalg.matrix_rank(XtX) < x_mat.shape[1]:
        raise ValueError("Degenerate design matrix in Two-Way FE")

    XtX_inv = np.linalg.inv(XtX)
    beta = XtX_inv @ (x_tilde.T @ y_tilde)
    residuals = y_tilde - x_tilde @ beta

    # Transition-clustered CRV1 standard errors (clustered by time_indices).
    # Time FE are nested inside time clusters; non-nested absorbed FE count is (n_q - n_components)
    # following Cameron & Miller (2015) / reghdfe / fixest nested-FE convention.
    G = n_t
    if G < 2:
        raise ValueError("Clustered SE requires at least 2 transition clusters")
    N_total = len(y_arr)
    K = x_mat.shape[1]
    n_components = _count_bipartite_components(q_inv, t_inv, n_q, n_t)
    k_non_nested_fe = max(0, n_q - n_components)
    denom_df = max(1, N_total - K - k_non_nested_fe)
    df_adjust = (G / (G - 1)) * ((N_total - 1) / denom_df)

    meat = np.zeros((K, K), dtype=float)
    cluster_scores = []
    for g in range(G):
        idx = t_inv == g
        score_g = x_tilde[idx].T @ residuals[idx]
        meat += np.outer(score_g, score_g)
        cluster_scores.append(score_g)

    cluster_cov = df_adjust * (XtX_inv @ meat @ XtX_inv)
    se = np.sqrt(np.maximum(0.0, np.diag(cluster_cov)))
    t_stat = np.divide(beta, se, out=np.full_like(beta, np.nan),
                       where=np.isfinite(se) & (se > 1e-12))

    return {
        "beta": beta.flatten().tolist(),
        "se": se.flatten().tolist(),
        "t_stat": t_stat.flatten().tolist(),
        "residuals": residuals,
        "x_tilde": x_tilde,
        "y_tilde": y_tilde,
        "XtX_inv": XtX_inv,
        "cluster_scores": cluster_scores,
        "n_obs": N_total,
        "n_clusters": G,
        "n_queries": n_q,
        "n_components": n_components,
        "k_non_nested_fe": k_non_nested_fe,
        "df_adjust": float(df_adjust),
        "query_indices": np.asarray(query_indices).copy(),
    }


def wild_cluster_bootstrap(
    fit_result: dict[str, Any],
    time_indices: np.ndarray,
    n_draws: int = 999,
    seed: int = 101,
    query_indices: np.ndarray | None = None,
) -> float:
    """Restricted Wild Cluster Bootstrap-t test for H0: beta_0 = 0 using Webb 6-point distribution.

    Exact under Two-Way Fixed Effects (Roodman et al. 2019): because M_FE is linear,
    for cluster-weighted restricted residuals y* = sum_g v_g e^(g), the re-demeaned
    bootstrap outcome M_FE y* equals U @ v where U = M_FE E has only G columns, yielding
    exact bootstrap residuals res* = M_FE y* - x_tilde @ beta* without re-running FE
    absorption inside the bootstrap loop.
    """
    se_orig = float(fit_result["se"][0])
    t_stat_orig = abs(float(fit_result["t_stat"][0]))
    if not math.isfinite(se_orig) or se_orig <= 1e-12 or not math.isfinite(t_stat_orig):
        raise ValueError("WCB undefined for a degenerate SE or non-finite observed t statistic")
    rng = np.random.default_rng(seed)
    t_arr = np.asarray(time_indices)
    _, t_inv = np.unique(t_arr, return_inverse=True)
    G = int(t_inv.max()) + 1

    x_tilde = np.asarray(fit_result["x_tilde"], dtype=float)
    if x_tilde.ndim == 1:
        x_tilde = x_tilde.reshape(-1, 1)
    y_tilde = np.asarray(fit_result["y_tilde"], dtype=float)
    XtX_inv = np.asarray(fit_result["XtX_inv"], dtype=float)
    K = x_tilde.shape[1]
    N_total = len(t_inv)

    if "df_adjust" in fit_result:
        df_adjust = float(fit_result["df_adjust"])
    else:
        df_adjust = (G / (G - 1)) * ((N_total - 1) / max(1, N_total - K))

    # Restricted residuals under H0: beta_0 = 0 (never reads unrestricted fit_result["residuals"]).
    if K == 1:
        e_r = y_tilde
    else:
        x_other = x_tilde[:, 1:]
        coef_r = np.linalg.lstsq(x_other, y_tilde, rcond=None)[0]
        e_r = y_tilde - x_other @ coef_r

    # Build cluster-split restricted residual matrix E (N_total x G), then project out Two-Way FE once.
    E = np.zeros((N_total, G), dtype=float)
    for g in range(G):
        idx = t_inv == g
        E[idx, g] = e_r[idx]

    q_src = query_indices if query_indices is not None else fit_result.get("query_indices")
    if q_src is not None:
        q_inv, t_inv_q, n_q, n_t_q, is_balanced = _prepare_panel_indices(np.asarray(q_src), t_arr)
        U = _demean_array(E, q_inv, t_inv_q, n_q, n_t_q, is_balanced)
    else:
        U = E

    # Precompute exact cluster score blocks: score_g* = H_g @ v - S_g @ beta*
    H_blocks = np.empty((G, K, G), dtype=float)
    S_blocks = np.empty((G, K, K), dtype=float)
    for g in range(G):
        idx = t_inv == g
        Xg = x_tilde[idx]
        H_blocks[g] = Xg.T @ U[idx]
        S_blocks[g] = Xg.T @ Xg
    XtU = H_blocks.sum(axis=0)  # (K, G) == x_tilde.T @ U

    # Webb 6-point distribution: {-sqrt(3/2), -1, -sqrt(1/2), sqrt(1/2), 1, sqrt(3/2)}
    webb_points = np.array([
        -math.sqrt(1.5), -1.0, -math.sqrt(0.5),
        math.sqrt(0.5), 1.0, math.sqrt(1.5),
    ])

    extreme_count = 0
    for _ in range(n_draws):
        v_g = rng.choice(webb_points, size=G)
        beta_star = XtX_inv @ (XtU @ v_g)
        scores_star = np.einsum("gkh,h->gk", H_blocks, v_g) - np.einsum("gkj,j->gk", S_blocks, beta_star)
        meat_star = scores_star.T @ scores_star
        cov_star = df_adjust * (XtX_inv @ meat_star @ XtX_inv)
        se_star = math.sqrt(max(0.0, float(cov_star[0, 0])))
        t_star = abs(float(beta_star[0]) / se_star) if se_star > 1e-12 else 0.0
        if t_star >= t_stat_orig:
            extreme_count += 1

    p_value = (extreme_count + 1) / (n_draws + 1)
    return p_value
