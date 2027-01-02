"""H1-H5 statistical estimators for M2-EXT-P3 (r2/r3).

Pure NumPy + Python stdlib (no SciPy/PyArrow/PyTorch dependency, minimal RAM).
Preserves negative and inconclusive results faithfully; never tunes thresholds.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .bootstrap import (
    block_mean_bootstrap,
    exact_paired_permutation_pvalue,
    exact_wilcoxon_signed_rank,
)
from .contracts import (
    BOOTSTRAP_B,
    BOOTSTRAP_SEED,
    BUCKET_LABELS,
    DATASET_ROLE_POLICY,
    DENOM_EPS,
    MIN_CAL_IDS_PER_BUCKET,
    SCALE_EPS,
    ContractViolationError,
    validate_neg_mode_pair,
)


# ---------------------------------------------------------------------------
# Basic ranking, correlation, and regression helpers
# ---------------------------------------------------------------------------


def _midranks(values: np.ndarray) -> np.ndarray:
    arr = np.asarray(values, dtype=np.float64)
    n = arr.size
    if n == 0:
        return np.array([], dtype=np.float64)
    order = np.argsort(arr, kind="mergesort")
    s = arr[order]
    ranks = np.empty(n, dtype=np.float64)
    i = 0
    while i < n:
        j = i + 1
        while j < n and s[j] == s[i]:
            j += 1
        ranks[order[i:j]] = 0.5 * ((i + 1) + j)
        i = j
    return ranks


def pearson_corr(x: np.ndarray, y: np.ndarray) -> float | None:
    xa = np.asarray(x, dtype=np.float64)
    ya = np.asarray(y, dtype=np.float64)
    mask = np.isfinite(xa) & np.isfinite(ya)
    if int(mask.sum()) < 3:
        return None
    xc = xa[mask] - np.mean(xa[mask])
    yc = ya[mask] - np.mean(ya[mask])
    sx = float(np.linalg.norm(xc))
    sy = float(np.linalg.norm(yc))
    if sx < SCALE_EPS or sy < SCALE_EPS:
        return None
    return float(np.dot(xc, yc) / (sx * sy))


def spearman_corr(x: np.ndarray, y: np.ndarray) -> float | None:
    xa = np.asarray(x, dtype=np.float64)
    ya = np.asarray(y, dtype=np.float64)
    mask = np.isfinite(xa) & np.isfinite(ya)
    if int(mask.sum()) < 3:
        return None
    return pearson_corr(_midranks(xa[mask]), _midranks(ya[mask]))


def partial_spearman(x: np.ndarray, y: np.ndarray, covariates: np.ndarray) -> float | None:
    """Rank x, y, covariates then compute residualized Pearson correlation."""
    xa = np.asarray(x, dtype=np.float64)
    ya = np.asarray(y, dtype=np.float64)
    cov = np.asarray(covariates, dtype=np.float64)
    if cov.ndim == 1:
        cov = cov[:, None]
    mask = np.isfinite(xa) & np.isfinite(ya) & np.all(np.isfinite(cov), axis=1)
    n = int(mask.sum())
    if n < cov.shape[1] + 3:
        return None
    rx = _midranks(xa[mask])
    ry = _midranks(ya[mask])
    rc = np.column_stack([_midranks(cov[mask, j]) for j in range(cov.shape[1])])
    design = np.column_stack([np.ones(n, dtype=np.float64), rc])
    bx, *_ = np.linalg.lstsq(design, rx, rcond=None)
    by, *_ = np.linalg.lstsq(design, ry, rcond=None)
    return pearson_corr(rx - design @ bx, ry - design @ by)


def compute_auroc(scores: np.ndarray, labels: np.ndarray) -> float | None:
    """Exact Mann-Whitney AUROC with mid-ranks for ties; None if degenerate."""
    s = np.asarray(scores, dtype=np.float64)
    y = np.asarray(labels, dtype=bool)
    mask = np.isfinite(s)
    s, y = s[mask], y[mask]
    n_pos = int(np.sum(y))
    n_neg = int(y.size - n_pos)
    if n_pos == 0 or n_neg == 0:
        return None
    ranks = _midranks(s)
    rank_sum_pos = float(np.sum(ranks[y]))
    u_stat = rank_sum_pos - 0.5 * n_pos * (n_pos + 1)
    return float(u_stat / (n_pos * n_neg))


def pinball_loss(residuals: np.ndarray, tau: float = 0.95) -> float | None:
    r = np.asarray(residuals, dtype=np.float64)
    r = r[np.isfinite(r)]
    if r.size == 0:
        return None
    return float(np.mean(np.maximum(tau * r, (tau - 1.0) * r)))


def compute_vif_and_cond(x_fit: np.ndarray) -> dict[str, Any]:
    """Compute Variance Inflation Factors (VIF) and condition number on fit set."""
    x = np.asarray(x_fit, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[0] < 3 or not np.all(np.isfinite(x)):
        return {"valid": False, "reason": "INSUFFICIENT_OR_NONFINITE", "vif": None, "condition_number": None}
    stds = np.std(x, axis=0)
    keep = stds > SCALE_EPS
    if not np.any(keep):
        return {"valid": False, "reason": "ALL_CONSTANT_COLUMNS", "vif": None, "condition_number": None}
    xs = (x[:, keep] - np.mean(x[:, keep], axis=0)) / stds[keep]
    corr = (xs.T @ xs) / xs.shape[0]
    try:
        svals = np.linalg.svd(xs, compute_uv=False)
        cond = float(svals[0] / svals[-1]) if svals[-1] > SCALE_EPS else float("inf")
        inv_corr = np.linalg.pinv(corr)
        vifs_kept = [float(inv_corr[j, j]) for j in range(corr.shape[0])]
    except np.linalg.LinAlgError:
        return {"valid": False, "reason": "LINALG_FAILURE", "vif": None, "condition_number": None}

    vifs: list[float | None] = []
    idx = 0
    for ok in keep.tolist():
        if ok:
            vifs.append(vifs_kept[idx])
            idx += 1
        else:
            vifs.append(None)
    finite_vifs = [v for v in vifs if v is not None and math.isfinite(v)]
    return {
        "valid": True,
        "kept_columns": [int(i) for i in np.flatnonzero(keep)],
        "dropped_constant_columns": [int(i) for i in np.flatnonzero(~keep)],
        "vif": vifs,
        "max_vif": max(finite_vifs) if finite_vifs else None,
        "condition_number": cond if math.isfinite(cond) else None,
    }


def _safe_median_ratio(num: np.ndarray, den: np.ndarray, *, denom_eps: float = DENOM_EPS) -> float:
    nf = num[np.isfinite(num)]
    df = den[np.isfinite(den)]
    if nf.size == 0 or df.size == 0:
        return float("nan")
    d_med = float(np.median(df))
    if not math.isfinite(d_med) or d_med < denom_eps:
        return float("nan")
    return float(np.median(nf) / d_med)


def _safe_mean_ratio(num: np.ndarray, den: np.ndarray, *, denom_eps: float = DENOM_EPS) -> float:
    nf = num[np.isfinite(num)]
    df = den[np.isfinite(den)]
    if nf.size == 0 or df.size == 0:
        return float("nan")
    d_mean = float(np.mean(df))
    if not math.isfinite(d_mean) or d_mean < denom_eps:
        return float("nan")
    return float(np.mean(nf) / d_mean)


def _json_num(val: float | None) -> float | None:
    if val is None:
        return None
    f = float(val)
    return f if math.isfinite(f) else None


# ---------------------------------------------------------------------------
# H1: Structural mechanism (Phase 1 observational + Phase 2 causal P3-Edge)
# ---------------------------------------------------------------------------


def simpson_decomposition(
    delta: np.ndarray,
    bucket: np.ndarray,
    is_repeat: np.ndarray,
) -> dict[str, Any]:
    """Exact Simpson decomposition comparing low (0-2) minus high (6+) across d=u and d>u strata."""
    d = np.asarray(delta, dtype=np.float64)
    b = np.asarray(bucket, dtype=np.int64)
    rep = np.asarray(is_repeat, dtype=bool)
    valid = np.isfinite(d) & (b >= 0) & (b <= 2)

    pooled: list[float | None] = []
    eq_stratum: list[float | None] = []
    gt_stratum: list[float | None] = []
    p_repeat: list[float | None] = []

    for bi in (0, 1, 2):
        mb = valid & (b == bi)
        pooled.append(float(np.mean(d[mb])) if np.any(mb) else None)
        m_eq = mb & (~rep)
        m_gt = mb & rep
        eq_stratum.append(float(np.mean(d[m_eq])) if np.any(m_eq) else None)
        gt_stratum.append(float(np.mean(d[m_gt])) if np.any(m_gt) else None)
        p_repeat.append(float(np.mean(rep[mb])) if np.any(mb) else None)

    def _diff(vals: Sequence[float | None]) -> float | None:
        if vals[0] is None or vals[2] is None:
            return None
        return float(vals[0] - vals[2])

    pooled_gap = _diff(pooled)
    eq_gap = _diff(eq_stratum)
    gt_gap = _diff(gt_stratum)

    # Exact Kitagawa decomposition between bucket 0 (0-2) and bucket 2 (6+)
    within_effect: float | None = None
    composition_effect: float | None = None
    if all(v is not None for v in (eq_stratum[0], eq_stratum[2], gt_stratum[0], gt_stratum[2], p_repeat[0], p_repeat[2])):
        p0, p2 = float(p_repeat[0]), float(p_repeat[2])
        e0, e2 = float(eq_stratum[0]), float(eq_stratum[2])
        g0, g2 = float(gt_stratum[0]), float(gt_stratum[2])
        p_bar = 0.5 * (p0 + p2)
        e_bar = 0.5 * (e0 + e2)
        g_bar = 0.5 * (g0 + g2)
        within_effect = (1.0 - p_bar) * (e0 - e2) + p_bar * (g0 - g2)
        composition_effect = (p0 - p2) * (g_bar - e_bar)

    def _monotone_decreasing(vals: Sequence[float | None]) -> bool | None:
        if any(v is None for v in vals):
            return None
        return bool(float(vals[0]) > float(vals[1]) > float(vals[2]))

    reversal = (
        pooled_gap is not None
        and pooled_gap < 0.0
        and eq_gap is not None
        and gt_gap is not None
        and eq_gap > 0.0
        and gt_gap > 0.0
    )

    return {
        "pooled_means": pooled,
        "stratum_d_eq_u_means": eq_stratum,
        "stratum_d_gt_u_means": gt_stratum,
        "p_repeat_by_bucket": p_repeat,
        "pooled_low_minus_high": pooled_gap,
        "d_eq_u_low_minus_high": eq_gap,
        "d_gt_u_low_minus_high": gt_gap,
        "within_stratum_effect": within_effect,
        "composition_effect": composition_effect,
        "monotone_d_eq_u": _monotone_decreasing(eq_stratum),
        "monotone_d_gt_u": _monotone_decreasing(gt_stratum),
        "simpson_reversal": bool(reversal),
    }


def stratum_transition_matrix(
    is_repeat_orig: np.ndarray,
    is_repeat_rewired: np.ndarray,
    *,
    bucket_g0: np.ndarray | None = None,
) -> dict[str, Any]:
    """Track d=u / d>u transitions from G0 to G0_rewire (r3 requirement)."""
    ro = np.asarray(is_repeat_orig, dtype=bool)
    rr = np.asarray(is_repeat_rewired, dtype=bool)
    if ro.shape != rr.shape:
        raise ValueError(f"Stratum arrays must match shape: {ro.shape} vs {rr.shape}")
    counts = {
        "d_eq_u_to_d_eq_u": int(np.sum((~ro) & (~rr))),
        "d_eq_u_to_d_gt_u": int(np.sum((~ro) & rr)),
        "d_gt_u_to_d_eq_u": int(np.sum(ro & (~rr))),
        "d_gt_u_to_d_gt_u": int(np.sum(ro & rr)),
    }
    by_bucket: dict[str, dict[str, int]] = {}
    if bucket_g0 is not None:
        b = np.asarray(bucket_g0, dtype=np.int64)
        for bi, label in enumerate(BUCKET_LABELS):
            m = b == bi
            by_bucket[label] = {
                "d_eq_u_to_d_eq_u": int(np.sum(m & (~ro) & (~rr))),
                "d_eq_u_to_d_gt_u": int(np.sum(m & (~ro) & rr)),
                "d_gt_u_to_d_eq_u": int(np.sum(m & ro & (~rr))),
                "d_gt_u_to_d_gt_u": int(np.sum(m & ro & rr)),
            }
    return {"overall": counts, "by_g0_bucket": by_bucket}


def evaluate_h1_observational(
    *,
    dataset: str,
    pair_rho_shared_edge: np.ndarray,
    pair_rho_matched_non_edge: np.ndarray,
    shared_edge_clusters: np.ndarray | None = None,
    non_edge_clusters: np.ndarray | None = None,
    residual_6plus_one: np.ndarray | None = None,
    delta_r_6plus_one: np.ndarray | None = None,
    n_blocks: int = 16,
    n_boot: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Phase 1 observational H1 check (residual covariance + relation-vector shift)."""
    se = np.asarray(pair_rho_shared_edge, dtype=np.float64)
    ne = np.asarray(pair_rho_matched_non_edge, dtype=np.float64)
    se = se[np.isfinite(se)]
    ne = ne[np.isfinite(ne)]
    if se.size == 0 or ne.size == 0:
        return {
            "hypothesis": "H1_observational",
            "dataset": dataset,
            "verdict": "INCONCLUSIVE",
            "reason": "EMPTY_PAIR_GROUP",
            "confirmation_allowed": False,
        }

    diff_mean = float(np.mean(se) - np.mean(ne))
    ci95: list[float] | None = None
    ci_flag: str | None = None

    if shared_edge_clusters is not None and non_edge_clusters is not None:
        # Ego-cluster ratio-of-sums bootstrap over shared union of cluster IDs
        sc = np.asarray(shared_edge_clusters, dtype=np.int64)
        nc = np.asarray(non_edge_clusters, dtype=np.int64)
        all_c = np.unique(np.concatenate([sc, nc]))
        k = int(all_c.size)
        if k >= 2:
            c_map = {int(c): idx for idx, c in enumerate(all_c)}
            se_sum = np.zeros(k, dtype=np.float64)
            se_cnt = np.zeros(k, dtype=np.float64)
            ne_sum = np.zeros(k, dtype=np.float64)
            ne_cnt = np.zeros(k, dtype=np.float64)
            for val, cl in zip(pair_rho_shared_edge, sc, strict=True):
                if math.isfinite(val):
                    idx = c_map[int(cl)]
                    se_sum[idx] += float(val)
                    se_cnt[idx] += 1.0
            for val, cl in zip(pair_rho_matched_non_edge, nc, strict=True):
                if math.isfinite(val):
                    idx = c_map[int(cl)]
                    ne_sum[idx] += float(val)
                    ne_cnt[idx] += 1.0
            rng = np.random.default_rng(seed)
            draws = np.empty(n_boot, dtype=np.float64)
            for bi in range(n_boot):
                w = np.bincount(rng.integers(0, k, size=k), minlength=k).astype(np.float64)
                ds = float(w @ se_cnt)
                dn = float(w @ ne_cnt)
                draws[bi] = (float(w @ se_sum) / ds - float(w @ ne_sum) / dn) if (ds > 0 and dn > 0) else np.nan
            fin = draws[np.isfinite(draws)]
            if fin.size >= 0.90 * n_boot and k >= 10:
                ci95 = [float(x) for x in np.quantile(fin, [0.025, 0.975])]
            else:
                ci_flag = "UNSTABLE_CLUSTER_SUPPORT"
        else:
            ci_flag = "UNSTABLE_CLUSTER_SUPPORT"

    rho_s: float | None = None
    if residual_6plus_one is not None and delta_r_6plus_one is not None:
        rho_s = spearman_corr(residual_6plus_one, delta_r_6plus_one)

    ci_excludes_zero = ci95 is not None and (ci95[0] > 0.0 or ci95[1] < 0.0)
    support_pair = diff_mean > 0.05 and ci_excludes_zero
    refute_pair = -0.02 <= diff_mean <= 0.02
    refute_rel = rho_s is None or abs(rho_s) < 0.10

    if support_pair:
        verdict = "SUPPORT_OBSERVATIONAL"
    elif refute_pair and refute_rel:
        verdict = "REFUTED_OBSERVATIONAL"
    else:
        verdict = "INCONCLUSIVE"

    return {
        "hypothesis": "H1_observational",
        "dataset": dataset,
        "verdict": verdict,
        "diff_mean_rho": diff_mean,
        "mean_rho_shared_edge": float(np.mean(se)),
        "mean_rho_matched_non_edge": float(np.mean(ne)),
        "ci95_diff": ci95,
        "ci_flag": ci_flag,
        "spearman_resid_vs_delta_r_6plus_one": rho_s,
        "n_blocks": int(n_blocks),
        "confirmation_allowed": False,
        "note": "Phase 1 observational check only; does not establish causation.",
    }


def evaluate_h1_intervention(
    *,
    dataset_variant: str,
    delta_orig_by_block: np.ndarray,
    delta_rewire_by_block: np.ndarray,
    bucket_g0: np.ndarray,
    is_repeat_g0: np.ndarray,
    is_repeat_rewired: np.ndarray,
    neg_mode_orig: str = "edge_keyed",
    neg_mode_rewire: str = "edge_keyed",
    n_boot: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Phase 2 block-paired H1 intervention analysis (r2/r3 dataset role policy enforced)."""
    validate_neg_mode_pair("P3-Base/FullRetrain", neg_mode_orig, "P3-Edge-Base/Retrain", neg_mode_rewire)
    if dataset_variant not in DATASET_ROLE_POLICY:
        raise ContractViolationError(f"Unknown dataset_variant {dataset_variant!r}")
    policy = DATASET_ROLE_POLICY[dataset_variant]

    d_orig = np.asarray(delta_orig_by_block, dtype=np.float64)
    d_rew = np.asarray(delta_rewire_by_block, dtype=np.float64)
    if d_orig.ndim != 2 or d_orig.shape != d_rew.shape:
        raise ValueError(f"delta arrays must have identical 2D shape (n_blocks, n_entities), got {d_orig.shape} vs {d_rew.shape}")
    m, n = d_orig.shape
    b = np.asarray(bucket_g0, dtype=np.int64)
    ro = np.asarray(is_repeat_g0, dtype=bool)
    rr = np.asarray(is_repeat_rewired, dtype=bool)
    if b.shape != (n,) or ro.shape != (n,) or rr.shape != (n,):
        raise ValueError("bucket_g0, is_repeat_g0, is_repeat_rewired must have shape (n_entities,)")

    # Block-paired overall effect: rewire minus orig
    block_diff_overall = np.nanmean(d_rew - d_orig, axis=1)
    paired_boot = block_mean_bootstrap(block_diff_overall, n_boot=n_boot, seed=seed)
    perm_test = exact_paired_permutation_pvalue(block_diff_overall)
    wilcoxon_test = exact_wilcoxon_signed_rank(block_diff_overall)

    # Fixed-G0 bucket-wise paired differences
    by_g0_bucket: dict[str, Any] = {}
    for bi, label in enumerate(BUCKET_LABELS):
        mb = b == bi
        if not np.any(mb):
            by_g0_bucket[label] = {"n_entities": 0, "mean_diff": None}
            continue
        bd = np.nanmean(d_rew[:, mb] - d_orig[:, mb], axis=1)
        by_g0_bucket[label] = {
            "n_entities": int(np.sum(mb)),
            "mean_orig": _json_num(float(np.nanmean(d_orig[:, mb]))),
            "mean_rewire": _json_num(float(np.nanmean(d_rew[:, mb]))),
            "mean_diff": _json_num(float(np.nanmean(bd))),
            "sign_consistency": f"{int(np.sum(bd < 0))}/{m}_neg,{int(np.sum(bd > 0))}/{m}_pos",
            "block_bootstrap": block_mean_bootstrap(bd, n_boot=n_boot, seed=seed),
        }

    # Simpson decomposition on fixed G0 strata (and separately post-rewire)
    mean_orig = np.nanmean(d_orig, axis=0)
    mean_rew = np.nanmean(d_rew, axis=0)
    simp_orig = simpson_decomposition(mean_orig, b, ro)
    simp_rew_on_g0 = simpson_decomposition(mean_rew, b, ro)
    simp_rew_post = simpson_decomposition(mean_rew, b, rr)

    # Repeat-minus-norepeat gap within same G0 bucket (average across valid buckets)
    gap_orig_list: list[float] = []
    gap_rew_list: list[float] = []
    for bi in (0, 1, 2):
        m_eq = (b == bi) & (~ro)
        m_gt = (b == bi) & ro
        if np.any(m_eq) and np.any(m_gt):
            gap_orig_list.append(float(np.nanmean(mean_orig[m_gt]) - np.nanmean(mean_orig[m_eq])))
            gap_rew_list.append(float(np.nanmean(mean_rew[m_gt]) - np.nanmean(mean_rew[m_eq])))
    gap_orig = float(np.mean(gap_orig_list)) if gap_orig_list else None
    gap_rew = float(np.mean(gap_rew_list)) if gap_rew_list else None
    gap_reduction: float | None = None
    if gap_orig is not None and gap_rew is not None and abs(gap_orig) >= DENOM_EPS:
        gap_reduction = float((gap_orig - gap_rew) / abs(gap_orig))

    # Block-level sign check for paired gap reduction (fixed G0 strata)
    block_gap_diffs: list[float] = []
    for bk in range(m):
        bo_l, br_l = [], []
        for bi in (0, 1, 2):
            m_eq = (b == bi) & (~ro)
            m_gt = (b == bi) & ro
            if np.any(m_eq) and np.any(m_gt):
                bo_l.append(float(np.nanmean(d_orig[bk, m_gt]) - np.nanmean(d_orig[bk, m_eq])))
                br_l.append(float(np.nanmean(d_rew[bk, m_gt]) - np.nanmean(d_rew[bk, m_eq])))
        if bo_l:
            block_gap_diffs.append(float(np.mean(br_l) - np.mean(bo_l)))
    gap_wilcoxon = exact_wilcoxon_signed_rank(block_gap_diffs)
    gap_perm = exact_paired_permutation_pvalue(block_gap_diffs)

    # Apply dataset role policy strictly!
    if policy["allow_r2_h1_thresholds"]:
        orig_rev = simp_orig["simpson_reversal"]
        rew_rev = simp_rew_on_g0["simpson_reversal"]
        reversal_cleared = bool(orig_rev and not rew_rev)
        if (gap_reduction is not None and gap_reduction >= 0.50) or reversal_cleared:
            verdict = "STRONG_SUPPORT"
        elif (gap_reduction is not None and gap_reduction < 0.10) and (rew_rev or not orig_rev):
            verdict = "REFUTED_DIRECT_ROLE" if rew_rev else "INCONCLUSIVE"
        else:
            verdict = "INCONCLUSIVE"
        threshold_applied = True
    else:
        # 1170 control (STRUCTURE_SENSITIVITY_ONLY) or FACT (EXPLORATORY_ONLY):
        # NEVER apply WN18RR primary threshold!
        verdict = policy["analysis_role"]
        threshold_applied = False

    return {
        "hypothesis": "H1_intervention",
        "dataset_variant": dataset_variant,
        "analysis_role": policy["analysis_role"],
        "threshold_applied": threshold_applied,
        "verdict": verdict,
        "n_blocks": int(m),
        "four_blocks_insufficient_for_confirmation": bool(m <= 4),
        "confirmation_allowed": False,
        "paired_overall_diff": paired_boot,
        "paired_overall_permutation": perm_test,
        "paired_overall_wilcoxon": wilcoxon_test,
        "by_g0_bucket": by_g0_bucket,
        "repeat_minus_norepeat_gap_g0_orig": _json_num(gap_orig),
        "repeat_minus_norepeat_gap_g0_rewire": _json_num(gap_rew),
        "gap_reduction_fraction": _json_num(gap_reduction),
        "gap_paired_wilcoxon": gap_wilcoxon,
        "gap_paired_permutation": gap_perm,
        "simpson_orig_g0": simp_orig,
        "simpson_rewire_fixed_g0": simp_rew_on_g0,
        "simpson_rewire_post_strata": simp_rew_post,
        "stratum_transitions": stratum_transition_matrix(ro, rr, bucket_g0=b),
        "note": policy["note"],
    }


# ---------------------------------------------------------------------------
# H2: Two-step collinearity / over-absorption (H2a) vs scale distortion (H2b)
# ---------------------------------------------------------------------------


def _fit_ridge_and_cal(
    x: np.ndarray,
    delta_blocks: np.ndarray,
    entity_roles: np.ndarray,
    bucket: np.ndarray,
    *,
    fit_block_idx: Sequence[int],
    cal_block_idx: Sequence[int],
    ridge_lambda: float = 1.0,
    min_cal_per_bucket: int = MIN_CAL_IDS_PER_BUCKET,
) -> dict[str, Any]:
    """Fit ridge (lambda=1, unpenalized intercept) on fit only; Q95/IQR/MAD on cal only."""
    train_ent = entity_roles == 0
    if int(np.sum(train_ent)) < 2:
        raise ContractViolationError("Insufficient fit entities (need >= 2)")
    x_tr = x[train_ent]
    keep = np.ptp(x_tr, axis=0) > 0.0
    if not np.any(keep):
        raise ContractViolationError("All feature columns constant on fit set")
    mean = np.mean(x_tr[:, keep], axis=0)
    scale = np.std(x_tr[:, keep], axis=0)
    xs = (x[:, keep] - mean) / scale
    y_fit = np.mean(delta_blocks[list(fit_block_idx)][:, train_ent], axis=0)
    y_mean = float(np.mean(y_fit))
    a_tr = xs[train_ent]
    reg = ridge_lambda * np.eye(a_tr.shape[1], dtype=np.float64)
    coef = np.linalg.solve(a_tr.T @ a_tr + reg, a_tr.T @ (y_fit - y_mean))
    pred = y_mean + xs @ coef

    offsets: list[float] = []
    iqrs: list[float] = []
    mads: list[float] = []
    for bi in range(3):
        mask = (entity_roles == 1) & (bucket == bi)
        n_cal_ids = int(np.sum(mask))
        if n_cal_ids < min_cal_per_bucket:
            raise ContractViolationError(
                f"Insufficient cal entities in bucket {BUCKET_LABELS[bi]}: {n_cal_ids} < {min_cal_per_bucket}"
            )
        resid_cal = (delta_blocks[list(cal_block_idx)][:, mask] - pred[mask]).ravel()
        resid_cal = resid_cal[np.isfinite(resid_cal)]
        if resid_cal.size == 0:
            raise ContractViolationError(f"All cal residuals non-finite in bucket {BUCKET_LABELS[bi]}")
        order = (95 * (resid_cal.size + 1) + 99) // 100
        order = min(order, resid_cal.size)
        offset = float(np.sort(resid_cal)[order - 1])
        iqr = float(np.ptp(np.quantile(resid_cal, [0.25, 0.75])))
        mad = float(1.4826 * np.median(np.abs(resid_cal - np.median(resid_cal))))
        offsets.append(offset)
        iqrs.append(max(iqr, SCALE_EPS))
        mads.append(max(mad, SCALE_EPS))

    if not np.all(np.isfinite(pred)):
        raise ContractViolationError("Non-finite ridge predictions")

    return {
        "pred": pred,
        "offsets": np.array(offsets, dtype=np.float64),
        "iqrs": np.array(iqrs, dtype=np.float64),
        "mads": np.array(mads, dtype=np.float64),
        "vif": compute_vif_and_cond(x_tr),
        "kept_columns": [int(i) for i in np.flatnonzero(keep)],
    }


def evaluate_h2_two_step(
    *,
    dataset: str,
    family: str,
    x_d: np.ndarray,
    x_dnr: np.ndarray,
    delta_neg_blocks: np.ndarray,
    delta_iv_eval_blocks: np.ndarray,
    target_mask_eval: np.ndarray,
    entity_roles: np.ndarray,
    degree: np.ndarray,
    bucket: np.ndarray,
    fit_block_idx: Sequence[int],
    cal_block_idx: Sequence[int],
    eval_block_idx: Sequence[int],
    min_cal_per_bucket: int = MIN_CAL_IDS_PER_BUCKET,
) -> dict[str, Any]:
    """Evaluate H2a (over-absorption) and H2b (inter-bucket scale distortion) strictly leak-free."""
    fb, cb, eb = set(fit_block_idx), set(cal_block_idx), set(eval_block_idx)
    if (fb & cb) or (fb & eb) or (cb & eb):
        raise ContractViolationError("H2 block split leakage detected (overlapping fit/cal/eval blocks)")

    # Fit arms strictly on fit_block_idx x role=0; calibrate strictly on cal_block_idx x role=1
    arms: dict[str, dict[str, Any]] = {}
    for name, x_mat in (("D", np.asarray(x_d, dtype=np.float64)), ("DNR", np.asarray(x_dnr, dtype=np.float64))):
        arms[name] = _fit_ridge_and_cal(
            x_mat,
            np.asarray(delta_neg_blocks, dtype=np.float64),
            np.asarray(entity_roles, dtype=np.int64),
            np.asarray(bucket, dtype=np.int64),
            fit_block_idx=fit_block_idx,
            cal_block_idx=cal_block_idx,
            min_cal_per_bucket=min_cal_per_bucket,
        )

    roles = np.asarray(entity_roles, dtype=np.int64)
    b_all = np.asarray(bucket, dtype=np.int64)
    d_all = np.asarray(degree, dtype=np.float64)
    eval_mask = roles == 2
    eval_neg = np.asarray(delta_neg_blocks, dtype=np.float64)[list(eval_block_idx)][:, eval_mask]
    eval_iv = np.asarray(delta_iv_eval_blocks, dtype=np.float64)[:, eval_mask]
    eval_tgt = np.asarray(target_mask_eval, dtype=bool)[:, eval_mask]
    b_eval = b_all[eval_mask]
    d_eval = d_all[eval_mask]

    if eval_iv.shape != eval_neg.shape or eval_tgt.shape != eval_neg.shape:
        raise ValueError(
            f"Eval shape mismatch: neg={eval_neg.shape}, iv={eval_iv.shape}, tgt={eval_tgt.shape}"
        )

    def _scores_for_arm(arm: dict[str, Any]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        p = arm["pred"][eval_mask][None, :]
        q = arm["offsets"][b_eval][None, :]
        iqr = arm["iqrs"][b_eval][None, :]
        mad = arm["mads"][b_eval][None, :]
        add_neg = eval_neg - (p + q)
        add_pos = eval_iv - (p + q)
        return {
            "raw": (eval_neg, eval_iv),
            "resid": (eval_neg - p, eval_iv - p),
            "margin_add": (add_neg, add_pos),
            "margin_std": (add_neg / iqr, add_pos / iqr),
            "margin_mad": (add_neg / mad, add_pos / mad),
        }

    scored = {name: _scores_for_arm(arm) for name, arm in arms.items()}
    metrics_by_scale: dict[str, dict[str, Any]] = {}
    invariance_errors: list[str] = []

    for sc_name in ("raw", "resid", "margin_add", "margin_std", "margin_mad"):
        sc_out: dict[str, Any] = {}
        for scope in ("all", *BUCKET_LABELS):
            if scope == "all":
                sm = np.ones(b_eval.shape[0], dtype=bool)
            else:
                sm = b_eval == BUCKET_LABELS.index(scope)
            row: dict[str, Any] = {}
            for arm_name in ("D", "DNR"):
                x_neg, x_pos = scored[arm_name][sc_name]
                neg_vals = x_neg[:, sm].ravel()
                pos_vals = x_pos[:, sm][eval_tgt[:, sm]]
                comb_scores = np.concatenate([neg_vals, pos_vals])
                comb_labels = np.concatenate([np.zeros(neg_vals.size, dtype=bool), np.ones(pos_vals.size, dtype=bool)])
                auc = compute_auroc(comb_scores, comb_labels)
                if sc_name in ("margin_add", "margin_std", "margin_mad"):
                    fpr = float(np.mean(neg_vals > 0.0)) if neg_vals.size else None
                    sens = float(np.mean(pos_vals > 0.0)) if pos_vals.size else None
                    pb = pinball_loss(neg_vals, tau=0.95)
                else:
                    fpr, sens, pb = None, None, None
                row[arm_name] = {
                    "auroc": auc,
                    "fpr": fpr,
                    "sensitivity": sens,
                    "pinball": pb,
                    "n_pos": int(pos_vals.size),
                    "n_neg": int(neg_vals.size),
                }
            a_d = row["D"]["auroc"]
            a_dnr = row["DNR"]["auroc"]
            row["delta_auroc_DNR_minus_D"] = (
                float(a_dnr - a_d) if (a_d is not None and a_dnr is not None) else None
            )
            sc_out[scope] = row
        metrics_by_scale[sc_name] = sc_out

    # Verify exact within-bucket monotonicity invariance (resid == margin_add == margin_std == margin_mad)
    for label in BUCKET_LABELS:
        for arm_name in ("D", "DNR"):
            base_auc = metrics_by_scale["resid"][label][arm_name]["auroc"]
            if base_auc is None:
                continue
            for other in ("margin_add", "margin_std", "margin_mad"):
                oth_auc = metrics_by_scale[other][label][arm_name]["auroc"]
                if oth_auc is None or abs(oth_auc - base_auc) > 1e-12:
                    invariance_errors.append(
                        f"within_bucket_invariance_failed:{label}:{arm_name}:{other}:{oth_auc}!={base_auc}"
                    )

    # H2a over-absorption diagnostics: delta_hat_NR = pred_DNR - pred_D
    d_hat_nr = (arms["DNR"]["pred"] - arms["D"]["pred"])[eval_mask]
    diff_abs_by_bucket: dict[str, float | None] = {}
    for bi, label in enumerate(BUCKET_LABELS):
        mb = b_eval == bi
        pos_hits = np.any(eval_tgt[:, mb], axis=0)
        vals = d_hat_nr[mb]
        if np.any(pos_hits) and np.any(~pos_hits):
            diff_abs_by_bucket[label] = float(np.mean(vals[pos_hits]) - np.mean(vals[~pos_hits]))
        else:
            diff_abs_by_bucket[label] = None

    pos_indicator_eval = np.any(eval_tgt, axis=0).astype(np.float64)
    partial_rho_pos = partial_spearman(
        d_hat_nr,
        pos_indicator_eval,
        np.column_stack([np.log1p(d_eval), b_eval.astype(np.float64)]),
    )
    delta_add_all = metrics_by_scale["margin_add"]["all"]["delta_auroc_DNR_minus_D"]
    delta_std_all = metrics_by_scale["margin_std"]["all"]["delta_auroc_DNR_minus_D"]
    h2b_drop_recovered: float | None = None
    if delta_add_all is not None and delta_std_all is not None and delta_add_all < -DENOM_EPS:
        h2b_drop_recovered = float((delta_std_all - delta_add_all) / abs(delta_add_all))

    within_drops = [
        metrics_by_scale["margin_add"][lb]["delta_auroc_DNR_minus_D"]
        for lb in BUCKET_LABELS
        if metrics_by_scale["margin_add"][lb]["delta_auroc_DNR_minus_D"] is not None
    ]
    h2a_flag = (
        family == "degree"
        and any(v is not None and v > 0.0 for v in diff_abs_by_bucket.values())
        and any(v < -0.01 for v in within_drops)
        and (arms["DNR"]["vif"].get("max_vif") or 0.0) > 10.0
    )
    h2b_flag = h2b_drop_recovered is not None and h2b_drop_recovered >= 0.75

    if invariance_errors:
        raise ContractViolationError("; ".join(invariance_errors))

    return {
        "hypothesis": "H2",
        "dataset": dataset,
        "family": family,
        "scales": metrics_by_scale,
        "h2a_over_absorption": {
            "diff_abs_by_bucket": diff_abs_by_bucket,
            "partial_spearman_dhat_nr_vs_pos": partial_rho_pos,
            "max_vif_DNR": arms["DNR"]["vif"].get("max_vif"),
            "condition_number_DNR": arms["DNR"]["vif"].get("condition_number"),
            "supported_flag": bool(h2a_flag),
        },
        "h2b_scale_distortion": {
            "delta_auroc_all_margin_add": delta_add_all,
            "delta_auroc_all_margin_std": delta_std_all,
            "drop_recovered_fraction": _json_num(h2b_drop_recovered),
            "supported_flag": bool(h2b_flag),
        },
        "within_bucket_invariance_ok": True,
        "n_eval_blocks": len(eval_block_idx),
        "four_blocks_insufficient_for_confirmation": bool(len(eval_block_idx) <= 4),
        "confirmation_allowed": False,
    }


# ---------------------------------------------------------------------------
# H3, H4, H5: Factor attribution (MAJ-P0-01 3-layer metric separation)
# ---------------------------------------------------------------------------


def verify_unit_norm_delta_identity(
    z_base: np.ndarray,
    z_arm: np.ndarray,
    delta: np.ndarray,
    *,
    tol: float = 1e-6,
) -> dict[str, Any]:
    """Check ||z_arm - z_base||^2 == 2 * delta on unit-norm aligned embeddings."""
    zb = np.asarray(z_base, dtype=np.float64)
    za = np.asarray(z_arm, dtype=np.float64)
    d = np.asarray(delta, dtype=np.float64)
    nb = np.linalg.norm(zb, axis=1)
    na = np.linalg.norm(za, axis=1)
    if np.max(np.abs(nb - 1.0)) > 1e-5 or np.max(np.abs(na - 1.0)) > 1e-5:
        return {"valid": False, "reason": "NOT_UNIT_NORM"}
    sq = np.sum((za - zb) ** 2, axis=1)
    err = np.abs(sq - 2.0 * d)
    max_err = float(np.nanmax(err))
    return {"valid": bool(max_err <= tol), "max_abs_error": max_err, "tolerance": tol}


def compute_balanced_2x2x2_anova(
    states_8: Mapping[tuple[int, int, int], np.ndarray | Mapping[str, Any]],
    bucket: np.ndarray,
    *,
    alignment_meta: Mapping[tuple[int, int, int], Mapping[str, Any]] | None = None,
    unit_norm_tol: float = 1e-5,
) -> dict[str, Any]:
    """Balanced 3-way orthogonal ANOVA variance share for optional Phase 2b.

    Each cell in ``states_8`` must carry aligned unit-norm embeddings plus verified
    alignment metadata (either embedded in a mapping cell with keys
    ``z_aligned_unit``, ``alignment_verified=True``, ``frame_id``, or provided via
    ``alignment_meta[key]``). Fails closed on unaligned, mismatched ``frame_id``,
    or non-unit-norm embeddings.
    """
    required = [(a, c, e) for a in (0, 1) for c in (0, 1) for e in (0, 1)]
    missing = [k for k in required if k not in states_8]
    if missing:
        raise ContractViolationError(f"2x2x2 ANOVA missing factorial cells: {missing}")

    arrays: list[np.ndarray] = []
    frame_ids: set[str] = set()
    ref_shape: tuple[int, ...] | None = None

    for k in required:
        entry = states_8[k]
        if isinstance(entry, Mapping):
            meta = entry
            if "z_aligned_unit" not in entry:
                raise ContractViolationError(f"2x2x2 ANOVA cell {k} missing 'z_aligned_unit'")
            z_raw = entry["z_aligned_unit"]
        else:
            z_raw = entry
            if alignment_meta is None or k not in alignment_meta:
                raise ContractViolationError(
                    f"2x2x2 ANOVA cell {k} missing alignment metadata "
                    "(requires alignment_verified=True and shared frame_id)"
                )
            meta = alignment_meta[k]

        if meta.get("alignment_verified") is not True:
            raise ContractViolationError(
                f"2x2x2 ANOVA cell {k} failed alignment_verified check: {meta.get('alignment_verified')!r}"
            )
        fid = meta.get("frame_id")
        if not isinstance(fid, str) or not fid.strip():
            raise ContractViolationError(f"2x2x2 ANOVA cell {k} missing valid frame_id: {fid!r}")
        frame_ids.add(fid.strip())

        z = np.asarray(z_raw, dtype=np.float64)
        if z.ndim != 2 or z.shape[0] < 1 or z.shape[1] < 1:
            raise ContractViolationError(f"2x2x2 ANOVA cell {k} must be 2D non-empty array, got {z.shape}")
        if ref_shape is None:
            ref_shape = z.shape
        elif z.shape != ref_shape:
            raise ContractViolationError(
                f"2x2x2 ANOVA cell {k} shape {z.shape} != expected {ref_shape}"
            )
        if not np.all(np.isfinite(z)):
            raise ContractViolationError(f"Non-finite embedding in 2x2x2 ANOVA cell {k}")
        norms = np.linalg.norm(z, axis=1)
        max_norm_err = float(np.max(np.abs(norms - 1.0)))
        if not math.isfinite(max_norm_err) or max_norm_err >= unit_norm_tol:
            raise ContractViolationError(
                f"2x2x2 ANOVA cell {k} violates unit-norm check: max | ||z_i|| - 1 | = {max_norm_err:.3e} >= {unit_norm_tol:.3e}"
            )
        arrays.append(z)

    if len(frame_ids) != 1:
        raise ContractViolationError(
            f"2x2x2 ANOVA cells do not share a single frame_id: {sorted(frame_ids)}"
        )
    shared_frame_id = next(iter(frame_ids))

    stack = np.stack(arrays, axis=0)
    n_entities = stack.shape[1]
    mean_state = np.mean(stack, axis=0)
    ss_total_i = np.sum((stack - mean_state[None, :, :]) ** 2, axis=(0, 2))

    # Exact orthogonal sign vectors for 7 factorial effects
    sign_defs: dict[str, np.ndarray] = {
        "Init": np.array([1.0 if a else -1.0 for a, c, e in required]),
        "Neg": np.array([1.0 if c else -1.0 for a, c, e in required]),
        "Batch": np.array([1.0 if e else -1.0 for a, c, e in required]),
        "Init_x_Neg": np.array([1.0 if (a == c) else -1.0 for a, c, e in required]),
        "Init_x_Batch": np.array([1.0 if (a == e) else -1.0 for a, c, e in required]),
        "Neg_x_Batch": np.array([1.0 if (c == e) else -1.0 for a, c, e in required]),
        "Init_x_Neg_x_Batch": np.array([1.0 if ((a + c + e) % 2 == 1) else -1.0 for a, c, e in required]),
    }

    ss_i: dict[str, np.ndarray] = {}
    for name, sgn in sign_defs.items():
        contrast = np.tensordot(sgn, stack, axes=(0, 0))  # (n_entities, dim)
        ss_i[name] = np.sum(contrast**2, axis=1) / 8.0

    # Verify Parseval / orthogonality identity per entity
    ss_sum_i = sum(ss_i.values())
    max_orth_err = float(np.max(np.abs(ss_sum_i - ss_total_i)))
    if max_orth_err > 1e-8 * max(1.0, float(np.max(ss_total_i))):
        raise ContractViolationError(f"2x2x2 ANOVA orthogonality check failed: max_err={max_orth_err}")

    b = np.asarray(bucket, dtype=np.int64)
    scopes: dict[str, Any] = {}
    for scope in ("all", *BUCKET_LABELS):
        m = np.ones(n_entities, dtype=bool) if scope == "all" else (b == BUCKET_LABELS.index(scope))
        denom = float(np.sum(ss_total_i[m]))
        if denom < DENOM_EPS:
            scopes[scope] = {"valid": False, "reason": "DEGENERATE_TOTAL_SS", "eta2": None}
            continue
        eta2 = {name: float(np.sum(ss_i[name][m]) / denom) for name in sign_defs}
        scopes[scope] = {
            "valid": True,
            "ss_total": denom,
            "eta2": eta2,
            "eta2_sum": float(sum(eta2.values())),
            "is_variance_share": True,
            "additive": True,
        }
    return {
        "frame_id": shared_frame_id,
        "alignment_verified": True,
        "unit_norm_verified": True,
        "max_orthogonality_error": max_orth_err,
        "scopes": scopes,
    }


def evaluate_h3_h4_h5(
    *,
    delta_init_by_block: np.ndarray,
    delta_neg_by_block: np.ndarray,
    delta_batch_by_block: np.ndarray,
    delta_full_by_block: np.ndarray,
    bucket: np.ndarray,
    is_repeat: np.ndarray,
    is_6plus_one: np.ndarray | None = None,
    neg_modes: Mapping[str, str] | None = None,
    states_8_for_anova: Mapping[tuple[int, int, int], np.ndarray | Mapping[str, Any]] | None = None,
    anova_alignment_meta: Mapping[tuple[int, int, int], Mapping[str, Any]] | None = None,
    seed_pairs_overlapping: bool = True,
    n_boot: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Compute MAJ-P0-01 separated H3/H4/H5 metrics and r2 decision labels."""
    if neg_modes is not None:
        for arm_name, mode in neg_modes.items():
            validate_neg_mode_pair(arm_name, mode, "P3-Base", "edge_keyed")

    d_init = np.asarray(delta_init_by_block, dtype=np.float64)
    d_neg = np.asarray(delta_neg_by_block, dtype=np.float64)
    d_batch = np.asarray(delta_batch_by_block, dtype=np.float64)
    d_full = np.asarray(delta_full_by_block, dtype=np.float64)
    if not (d_init.shape == d_neg.shape == d_batch.shape == d_full.shape and d_init.ndim == 2):
        raise ValueError("All factor delta arrays must have identical 2D shape (n_blocks, n_entities)")

    m, n = d_init.shape
    b = np.asarray(bucket, dtype=np.int64)
    rep = np.asarray(is_repeat, dtype=bool)
    if b.shape != (n,) or rep.shape != (n,):
        raise ValueError("bucket and is_repeat must have shape (n_entities,)")

    factors = {"Init": d_init, "Neg": d_neg, "Batch": d_batch}
    scopes: dict[str, np.ndarray] = {
        "all": np.ones(n, dtype=bool),
        "0-2": b == 0,
        "3-5": b == 1,
        "6+": b == 2,
        "d_eq_u": ~rep,
        "d_gt_u": rep,
    }
    if is_6plus_one is not None:
        scopes["6+_one"] = np.asarray(is_6plus_one, dtype=bool)

    results_by_scope: dict[str, Any] = {}
    phase2b_needed = False

    for sc_name, mask in scopes.items():
        if not np.any(mask):
            results_by_scope[sc_name] = {"valid": False, "reason": "EMPTY_SCOPE", "n_entities": 0}
            continue
        m_f: dict[str, float | None] = {}
        m_f_blocks: dict[str, np.ndarray] = {}
        v_f: dict[str, float | None] = {}
        v_f_blocks: dict[str, np.ndarray] = {}

        for fname, arr in factors.items():
            blk_m = np.array([_safe_median_ratio(arr[k, mask], d_full[k, mask]) for k in range(m)], dtype=np.float64)
            blk_v = np.array([_safe_mean_ratio(arr[k, mask], d_full[k, mask]) for k in range(m)], dtype=np.float64)
            m_f_blocks[fname] = blk_m
            v_f_blocks[fname] = blk_v
            m_f[fname] = _json_num(float(np.nanmean(blk_m))) if np.any(np.isfinite(blk_m)) else None
            v_f[fname] = _json_num(float(np.nanmean(blk_v))) if np.any(np.isfinite(blk_v)) else None

        gamma_blocks = 1.0 - (v_f_blocks["Init"] + v_f_blocks["Neg"] + v_f_blocks["Batch"])
        gamma_int = _json_num(float(np.nanmean(gamma_blocks))) if np.any(np.isfinite(gamma_blocks)) else None
        if gamma_int is not None and abs(gamma_int) > 0.25:
            phase2b_needed = True

        # Pairwise contrasts on M_f across intact blocks
        contrasts: dict[str, Any] = {}
        for f1, f2 in (("Init", "Neg"), ("Init", "Batch"), ("Neg", "Batch")):
            diff_blk = m_f_blocks[f1] - m_f_blocks[f2]
            contrasts[f"{f1}_minus_{f2}"] = block_mean_bootstrap(diff_blk, n_boot=n_boot, seed=seed)

        results_by_scope[sc_name] = {
            "valid": True,
            "n_entities": int(np.sum(mask)),
            "shift_magnitude_ratio_M_f": {
                "values": m_f,
                "per_block": {k: [_json_num(x) for x in v] for k, v in m_f_blocks.items()},
                "bootstrap": {k: block_mean_bootstrap(v, n_boot=n_boot, seed=seed) for k, v in m_f_blocks.items()},
                "additive": False,
                "is_variance_share": False,
            },
            "marginal_sq_disp_ratio_V_f": {
                "values": v_f,
                "per_block": {k: [_json_num(x) for x in v] for k, v in v_f_blocks.items()},
                "bootstrap": {k: block_mean_bootstrap(v, n_boot=n_boot, seed=seed) for k, v in v_f_blocks.items()},
                "gamma_interaction": gamma_int,
                "gamma_per_block": [_json_num(x) for x in gamma_blocks],
                "is_variance_share": False,
            },
            "pairwise_M_contrasts": contrasts,
        }

    # Evaluate r2 verdict rules (no threshold tuning!)
    def _ci_low(scope: str, fname: str) -> float | None:
        sc = results_by_scope.get(scope, {})
        if not sc.get("valid"):
            return None
        ci = sc["shift_magnitude_ratio_M_f"]["bootstrap"][fname]["ci"]["ci95"]
        return float(ci[0]) if ci is not None else None

    def _contrast_low(scope: str, key: str) -> float | None:
        sc = results_by_scope.get(scope, {})
        if not sc.get("valid"):
            return None
        ci = sc["pairwise_M_contrasts"][key]["ci"]["ci95"]
        return float(ci[0]) if ci is not None else None

    def _contrast_high(scope: str, key: str) -> float | None:
        sc = results_by_scope.get(scope, {})
        if not sc.get("valid"):
            return None
        ci = sc["pairwise_M_contrasts"][key]["ci"]["ci95"]
        return float(ci[1]) if ci is not None else None

    all_sc = results_by_scope["all"]
    bucket_ok = [results_by_scope[lb] for lb in BUCKET_LABELS if results_by_scope[lb].get("valid")]

    # H3 (Init)
    h3_verdict = "INCONCLUSIVE"
    if all_sc.get("valid") and bucket_ok:
        mi = all_sc["shift_magnitude_ratio_M_f"]["values"]["Init"]
        m0 = results_by_scope["0-2"]["shift_magnitude_ratio_M_f"]["values"]["Init"] if results_by_scope["0-2"].get("valid") else None
        m2 = results_by_scope["6+"]["shift_magnitude_ratio_M_f"]["values"]["Init"] if results_by_scope["6+"].get("valid") else None
        cond_main = (mi is not None and mi >= 0.50 and (_ci_low("all", "Init") or -1e9) > 0.30)
        cond_deg = (m0 is not None and m2 is not None and (m0 - m2) > 0.15)
        cond_dom = (_contrast_low("all", "Init_minus_Neg") or -1e9) > 0.0 and (_contrast_low("all", "Init_minus_Batch") or -1e9) > 0.0
        refute_h3 = all(
            (sc["shift_magnitude_ratio_M_f"]["values"]["Init"] is not None and sc["shift_magnitude_ratio_M_f"]["values"]["Init"] < 0.20)
            and (sc["marginal_sq_disp_ratio_V_f"]["values"]["Init"] is not None and sc["marginal_sq_disp_ratio_V_f"]["values"]["Init"] < 0.20)
            for sc in bucket_ok
        )
        if (cond_main or cond_deg) and cond_dom:
            h3_verdict = "SUPPORT"
        elif refute_h3:
            h3_verdict = "REFUTED"

    # H4 (Neg)
    def _neg_dominates(scope: str) -> bool:
        hi_in = _contrast_high(scope, "Init_minus_Neg")
        lo_nb = _contrast_low(scope, "Neg_minus_Batch")
        return (hi_in is not None and hi_in < 0.0) and (lo_nb is not None and lo_nb > 0.0)

    h4_verdict = "INCONCLUSIVE"
    if all_sc.get("valid") and bucket_ok:
        mn = all_sc["shift_magnitude_ratio_M_f"]["values"]["Neg"]
        dom_all = _neg_dominates("all")
        dom_target_stratum = _neg_dominates("d_gt_u") or _neg_dominates("6+_one")
        refute_h4 = all(
            (sc["shift_magnitude_ratio_M_f"]["values"]["Neg"] is not None and sc["shift_magnitude_ratio_M_f"]["values"]["Neg"] < 0.15)
            and (sc["marginal_sq_disp_ratio_V_f"]["values"]["Neg"] is not None and sc["marginal_sq_disp_ratio_V_f"]["values"]["Neg"] < 0.15)
            for sc in bucket_ok
        )
        if (mn is not None and mn >= 0.40 and dom_all) or dom_target_stratum:
            h4_verdict = "SUPPORT"
        elif refute_h4:
            h4_verdict = "REFUTED"

    # H5 (Batch)
    h5_verdict = "INCONCLUSIVE"
    if all_sc.get("valid") and bucket_ok:
        mb = all_sc["shift_magnitude_ratio_M_f"]["values"]["Batch"]
        b_ci = all_sc["shift_magnitude_ratio_M_f"]["bootstrap"]["Batch"]["ci"]["ci95"]
        b_gt = results_by_scope["d_gt_u"]["shift_magnitude_ratio_M_f"]["values"]["Batch"] if results_by_scope["d_gt_u"].get("valid") else None
        b_eq = results_by_scope["d_eq_u"]["shift_magnitude_ratio_M_f"]["values"]["Batch"] if results_by_scope["d_eq_u"].get("valid") else None
        if mb is not None and mb >= 0.30 and (b_ci is not None and b_ci[0] > 0.0) and b_gt is not None and b_eq is not None and (b_gt - b_eq) >= 0.10:
            h5_verdict = "SUPPORT"
        elif all(
            (sc["shift_magnitude_ratio_M_f"]["values"]["Batch"] is not None and sc["shift_magnitude_ratio_M_f"]["values"]["Batch"] < 0.10)
            and (sc["marginal_sq_disp_ratio_V_f"]["values"]["Batch"] is not None and sc["marginal_sq_disp_ratio_V_f"]["values"]["Batch"] < 0.10)
            for sc in bucket_ok
        ):
            h5_verdict = "REFUTED"

    anova_out: dict[str, Any] | None = None
    if states_8_for_anova is not None:
        anova_out = compute_balanced_2x2x2_anova(
            states_8_for_anova,
            b,
            alignment_meta=anova_alignment_meta,
        )

    return {
        "hypotheses": {
            "H3_init": {"verdict": h3_verdict, "confirmation_allowed": False},
            "H4_neg": {"verdict": h4_verdict, "confirmation_allowed": False},
            "H5_batch": {"verdict": h5_verdict, "confirmation_allowed": False},
        },
        "n_blocks": int(m),
        "seed_pairs_overlapping": bool(seed_pairs_overlapping),
        "independent_pair_replicates": False,
        "four_blocks_insufficient_for_confirmation": bool(m <= 4),
        "confirmation_allowed": False,
        "phase2b_recommended": bool(phase2b_needed),
        "scopes": results_by_scope,
        "optional_2x2x2_anova": anova_out,
        "note": (
            "M_f is non-additive median shift magnitude ratio (NOT variance share). "
            "V_f_marg is marginal squared-displacement ratio; Gamma_int captures non-additivity. "
            "True variance share eta^2 requires optional balanced 2x2x2 ANOVA. "
            "Cyclic seed pairs (13,37),(37,101),(101,13) overlap and are NOT 3 independent replicates."
        ),
    }
