"""Step 3 statistical methods for M2-B5.1b: cluster block CIs and Smyth/LOO EB-log calibration.

Pure NumPy implementations (no scipy dependency) with fail-closed guards.
"""

from __future__ import annotations

import math

import numpy as np

# Exact two-sided t_{0.975, df} and one-sided t_{0.95, df} critical values.
T975: dict[int, float] = {
    7: 2.36462425,
    11: 2.20098516,
    15: 2.13144955,
    23: 2.06865761,
    47: 2.01174051,
    95: 1.98525100,
}
Z975 = 1.959963984540054
Z95 = 1.6448536269514722


def digamma(x: float | np.ndarray) -> np.ndarray:
    """Asymptotic digamma psi(x) accurate to <1e-13 for x > 0."""
    arr = np.asarray(x, dtype=np.float64)
    if np.any(~np.isfinite(arr)) or np.any(arr <= 0.0):
        raise ValueError("digamma requires positive finite input")
    out = np.zeros_like(arr)
    cur = arr.copy()
    while np.any(cur < 8.0):
        mask = cur < 8.0
        out[mask] -= 1.0 / cur[mask]
        cur[mask] += 1.0
    inv = 1.0 / cur
    inv2 = inv * inv
    out += (
        np.log(cur)
        - 0.5 * inv
        - inv2 * (1.0 / 12.0 - inv2 * (1.0 / 120.0 - inv2 * (1.0 / 252.0 - inv2 * (1.0 / 240.0))))
    )
    return out


def trigamma(x: float | np.ndarray) -> np.ndarray:
    """Asymptotic trigamma psi_1(x) accurate to <1e-13 for x > 0."""
    arr = np.asarray(x, dtype=np.float64)
    if np.any(~np.isfinite(arr)) or np.any(arr <= 0.0):
        raise ValueError("trigamma requires positive finite input")
    out = np.zeros_like(arr)
    cur = arr.copy()
    while np.any(cur < 8.0):
        mask = cur < 8.0
        out[mask] += 1.0 / (cur[mask] * cur[mask])
        cur[mask] += 1.0
    inv = 1.0 / cur
    inv2 = inv * inv
    out += (
        inv
        + 0.5 * inv2
        + inv2 * inv * (1.0 / 6.0 - inv2 * (1.0 / 30.0 - inv2 * (1.0 / 42.0 - inv2 * (1.0 / 30.0))))
    )
    return out


def t_quantile_one_sided_95(df: float) -> float:
    """Cornish-Fisher expansion for t_{0.95, df} (accurate <1e-4 for df >= 4, exact limit for inf)."""
    if not np.isfinite(df):
        return Z95
    if df <= 0.0:
        raise ValueError("df must be positive")
    z = Z95
    g1 = (z**3 + z) / 4.0
    g2 = (5.0 * z**5 + 16.0 * z**3 + 3.0 * z) / 96.0
    g3 = (3.0 * z**7 + 19.0 * z**5 + 17.0 * z**3 - 15.0 * z) / 384.0
    g4 = (79.0 * z**9 + 776.0 * z**7 + 1482.0 * z**5 - 1920.0 * z**3 - 945.0 * z) / 92160.0
    return float(z + g1 / df + g2 / df**2 + g3 / df**3 + g4 / df**4)


def t_quantile_two_sided_95(df: int) -> float:
    """Two-sided 95% t critical value (exact table for key df, Cornish-Fisher fallback)."""
    if df in T975:
        return T975[df]
    if df <= 0:
        raise ValueError("df must be positive")
    z = Z975
    g1 = (z**3 + z) / 4.0
    g2 = (5.0 * z**5 + 16.0 * z**3 + 3.0 * z) / 96.0
    g3 = (3.0 * z**7 + 19.0 * z**5 + 17.0 * z**3 - 15.0 * z) / 384.0
    g4 = (79.0 * z**9 + 776.0 * z**7 + 1482.0 * z**5 - 1920.0 * z**3 - 945.0 * z) / 92160.0
    return float(z + g1 / df + g2 / df**2 + g3 / df**3 + g4 / df**4)


def block_t_ci(x: np.ndarray, lo: float = 0.02, hi: float = 0.09) -> dict[str, np.ndarray]:
    """Symmetric t-interval across M independent outer block rates (shape: reps x M x G)."""
    m = x.shape[1]
    tcrit = t_quantile_two_sided_95(m - 1)
    center = x.mean(axis=1)
    sd = x.std(axis=1, ddof=1)
    half = tcrit * sd / math.sqrt(m)
    left, right = center - half, center + half
    valid = sd > 1e-12
    return {
        "left": left,
        "right": right,
        "width": right - left,
        "valid": valid,
        "point": (center >= lo) & (center <= hi),
        "inside": valid & (left >= lo) & (right <= hi),
        "outside": valid & ((right < lo) | (left > hi)),
    }


def korn_graubard_wilson_ci(
    x: np.ndarray,
    n_per_block: np.ndarray,
    lo: float = 0.02,
    hi: float = 0.09,
    *,
    floor_deff_one: bool = True,
) -> dict[str, np.ndarray]:
    """DEFF- and df-adjusted asymmetric Wilson score interval (Korn-Graubard style).

    Uses block-level variance s_F^2 / M to estimate cluster design effect DEFF, scales
    effective sample size by (z / t_{M-1})^2, and evaluates the Wilson score interval.
    Fail-closed on degenerate variance (sd <= 1e-12).
    """
    m = x.shape[1]
    tcrit = t_quantile_two_sided_95(m - 1)
    p_hat = x.mean(axis=1)
    var_block = x.var(axis=1, ddof=1)
    sd_block = np.sqrt(var_block)
    valid = sd_block > 1e-12

    n_arr = np.asarray(n_per_block, dtype=np.float64)
    if n_arr.ndim == 1:
        n_arr = n_arr[None, :]
    n_total = m * n_arr

    se_sq = var_block / m
    # Under SRS of size n_total, variance is p(1-p)/n_total; so n_eff = p(1-p) / se_sq.
    # Clamp DEFF >= 1 (i.e. n_eff <= n_total) when requested to prevent anti-conservative
    # underdispersion artifacts.
    p_var = np.maximum(p_hat * (1.0 - p_hat), 1e-12)
    raw_neff = np.divide(p_var, se_sq, out=np.full_like(p_hat, np.nan), where=valid)
    if floor_deff_one:
        n_eff = np.minimum(n_total, raw_neff)
    else:
        n_eff = raw_neff
    # Korn-Graubard small-cluster df adjustment: shrink n_eff by (z / t_{M-1})^2
    n_eff_kg = n_eff * (Z975 / tcrit) ** 2

    z2 = Z975 * Z975
    denom = 1.0 + z2 / n_eff_kg
    center = (p_hat + z2 / (2.0 * n_eff_kg)) / denom
    half = Z975 * np.sqrt(p_hat * (1.0 - p_hat) / n_eff_kg + z2 / (4.0 * n_eff_kg * n_eff_kg)) / denom
    left = np.where(valid, np.clip(center - half, 0.0, 1.0), np.nan)
    right = np.where(valid, np.clip(center + half, 0.0, 1.0), np.nan)
    return {
        "left": left,
        "right": right,
        "width": right - left,
        "valid": valid,
        "point": (p_hat >= lo) & (p_hat <= hi),
        "inside": valid & (left >= lo) & (right <= hi),
        "outside": valid & ((right < lo) | (left > hi)),
    }


def arcsine_block_t_ci(x: np.ndarray, lo: float = 0.02, hi: float = 0.09) -> dict[str, np.ndarray]:
    """Variance-stabilized arcsine-sqrt block t-interval (note: checks Jensen bias in small n)."""
    m = x.shape[1]
    tcrit = t_quantile_two_sided_95(m - 1)
    u = np.arcsin(np.sqrt(np.clip(x, 0.0, 1.0)))
    center_u = u.mean(axis=1)
    sd_u = u.std(axis=1, ddof=1)
    valid = sd_u > 1e-12
    half_u = tcrit * sd_u / math.sqrt(m)
    left = np.where(valid, np.sin(np.clip(center_u - half_u, 0.0, math.pi / 2.0)) ** 2, np.nan)
    right = np.where(valid, np.sin(np.clip(center_u + half_u, 0.0, math.pi / 2.0)) ** 2, np.nan)
    p_hat = x.mean(axis=1)
    return {
        "left": left,
        "right": right,
        "width": right - left,
        "valid": valid,
        "point": (p_hat >= lo) & (p_hat <= hi),
        "inside": valid & (left >= lo) & (right <= hi),
        "outside": valid & ((right < lo) | (left > hi)),
    }


def block_bootstrap_ci(
    x: np.ndarray,
    *,
    n_boot: int = 999,
    seed: int = 5131205,
    lo: float = 0.02,
    hi: float = 0.09,
    method: str = "percentile",
) -> dict[str, np.ndarray]:
    """Block bootstrap CI (percentile or BCa) across M independent outer block rates."""
    if method not in ("percentile", "bca"):
        raise ValueError(f"Unsupported bootstrap method: {method}")
    reps, m, g = x.shape
    p_hat = x.mean(axis=1)
    sd_block = x.std(axis=1, ddof=1)
    valid = sd_block > 1e-12

    rng = np.random.default_rng(seed)
    left = np.full((reps, g), np.nan, dtype=np.float64)
    right = np.full((reps, g), np.nan, dtype=np.float64)

    # Chunk over replications for bounded RAM and fast cache-friendly indexing.
    chunk = 100
    for start in range(0, reps, chunk):
        end = min(reps, start + chunk)
        xc = x[start:end]  # (C, M, G)
        c_sz = end - start
        idx = rng.integers(0, m, size=(c_sz, n_boot, m))
        row_idx = np.arange(c_sz)[:, None, None]
        boot_vals = xc[row_idx, idx].mean(axis=2)  # (C, n_boot, G)
        if method == "percentile":
            lo_q = np.quantile(boot_vals, 0.025, axis=1)
            hi_q = np.quantile(boot_vals, 0.975, axis=1)
        else:
            prop_less = np.mean(boot_vals < p_hat[start:end, None, :], axis=1)
            prop_less = np.clip(prop_less, 1.0 / (n_boot + 1.0), n_boot / (n_boot + 1.0))
            z0 = _norm_ppf_approx(prop_less)
            total = xc.sum(axis=1, keepdims=True)
            jack = (total - xc) / (m - 1.0)
            jack_mean = jack.mean(axis=1, keepdims=True)
            diff = jack_mean - jack
            num = np.sum(diff**3, axis=1)
            den = 6.0 * np.power(np.maximum(np.sum(diff**2, axis=1), 1e-18), 1.5)
            acc = np.where(den > 1e-15, num / den, 0.0)
            a1 = _norm_cdf_approx(z0 + (z0 - Z975) / np.maximum(1.0 - acc * (z0 - Z975), 1e-6))
            a2 = _norm_cdf_approx(z0 + (z0 + Z975) / np.maximum(1.0 - acc * (z0 + Z975), 1e-6))
            a1 = np.clip(a1, 0.001, 0.999)
            a2 = np.clip(a2, 0.001, 0.999)
            sorted_b = np.sort(boot_vals, axis=1)
            i1 = np.clip(np.rint(a1 * (n_boot - 1)).astype(np.int64), 0, n_boot - 1)
            i2 = np.clip(np.rint(a2 * (n_boot - 1)).astype(np.int64), 0, n_boot - 1)
            r_grid = np.arange(c_sz)[:, None]
            g_grid = np.arange(g)[None, :]
            lo_q = sorted_b[r_grid, i1, g_grid]
            hi_q = sorted_b[r_grid, i2, g_grid]
        left[start:end] = np.where(valid[start:end], lo_q, np.nan)
        right[start:end] = np.where(valid[start:end], hi_q, np.nan)

    return {
        "left": left,
        "right": right,
        "width": right - left,
        "valid": valid,
        "point": (p_hat >= lo) & (p_hat <= hi),
        "inside": valid & (left >= lo) & (right <= hi),
        "outside": valid & ((right < lo) | (left > hi)),
    }


def _norm_cdf_approx(x: np.ndarray) -> np.ndarray:
    """Fast vectorized Abramowitz-Stegun 7.1.26 normal CDF (max error < 1.5e-7)."""
    v = np.asarray(x, dtype=np.float64) / math.sqrt(2.0)
    sign = np.where(v >= 0.0, 1.0, -1.0)
    av = np.abs(v)
    t = 1.0 / (1.0 + 0.3275911 * av)
    poly = (((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t)
    erf_v = sign * (1.0 - poly * np.exp(-av * av))
    return 0.5 * (1.0 + erf_v)


def _norm_ppf_approx(p: np.ndarray) -> np.ndarray:
    """Acklam rational approximation for standard normal inverse CDF (max err < 1.15e-9)."""
    arr = np.asarray(p, dtype=np.float64)
    a = (-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
         1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00)
    b = (-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
         6.680131188771972e01, -1.328068155288572e01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
         -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00)
    plow, phigh = 0.02425, 1.0 - 0.02425
    out = np.empty_like(arr)
    low = arr < plow
    high = arr > phigh
    mid = ~low & ~high
    if np.any(low):
        q = np.sqrt(-2.0 * np.log(arr[low]))
        out[low] = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    if np.any(mid):
        q = arr[mid] - 0.5
        r = q * q
        out[mid] = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (
            ((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0
        )
    if np.any(high):
        q = np.sqrt(-2.0 * np.log(1.0 - arr[high]))
        out[high] = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    return out


def estimate_smyth_prior(s2: np.ndarray, df: int) -> tuple[float, float]:
    """Smyth (2004) empirical-Bayes Inverse-Gamma prior (d0, s0_sq) from sample variances.

    Returns (math.inf, pooled_s0_sq) when observed log-variance dispersion does not exceed
    chi-square sampling variance trigamma(df/2), smoothly collapsing to pooled homoscedasticity.
    """
    arr = np.asarray(s2, dtype=np.float64)
    if arr.ndim != 1 or arr.size < 3 or df < 1:
        raise ValueError("Invalid sample variance array or df")
    valid = np.isfinite(arr) & (arr > 1e-15)
    if valid.sum() < 3:
        raise ValueError("Insufficient positive finite sample variances")
    z = np.log(arr[valid])
    psi_half = float(digamma(df / 2.0))
    tri_half = float(trigamma(df / 2.0))
    e = z - psi_half + math.log(df / 2.0)
    mean_e = float(np.mean(e))
    excess = float(np.var(e, ddof=1)) - tri_half
    if excess <= 1e-9:
        return math.inf, float(np.mean(arr[valid]))
    # Solve trigamma(d0 / 2) = excess via monotone bisection on log(y) where y = d0 / 2.
    lo_y, hi_y = 1e-3, 1e6
    if float(trigamma(hi_y)) >= excess:
        return math.inf, float(np.mean(arr[valid]))
    if float(trigamma(lo_y)) <= excess:
        y = lo_y
    else:
        for _ in range(80):
            mid = math.sqrt(lo_y * hi_y)
            if float(trigamma(mid)) > excess:
                lo_y = mid
            else:
                hi_y = mid
        y = math.sqrt(lo_y * hi_y)
    d0 = 2.0 * y
    s0_sq = math.exp(mean_e + float(digamma(y)) - math.log(y))
    return float(d0), float(s0_sq)


def fit_eb_log_calibration(
    cal_y: np.ndarray,
    log1p_deg: np.ndarray,
    *,
    var_mode: str = "smyth_eb",
    quantile_mode: str = "loo_empirical",
    fixed_d0: float = 6.0,
    q_level: float = 0.95,
) -> dict[str, np.ndarray | float]:
    """Fit EB-log predictive Q95 strictly inside calibration blocks (N x B).

    var_mode:
      - 'raw': plug-in per-entity sample variance s_i^2 (diagnostic baseline only)
      - 'fixed_d0': moderated variance with hardcoded prior df = fixed_d0
      - 'pooled': homoscedastic degree-pooled variance (d0 = inf)
      - 'smyth_eb': Smyth (2004) empirical-Bayes estimated d0_hat & s0_sq
    quantile_mode:
      - 'normal': Gaussian z_{0.95}
      - 'student_t': Student-t with posterior df = d0 + B - 1
      - 'loo_empirical': distribution-free empirical q_level quantile of leave-one-block-out
        out-of-block studentized residuals inside cal_y (no leakage from eval).
    """
    if cal_y.ndim != 2 or cal_y.shape[1] < 3:
        raise ValueError("cal_y must be 2D (N x B) with B >= 3")
    if log1p_deg.shape != (cal_y.shape[0],):
        raise ValueError("log1p_deg shape mismatch")
    if not (np.isfinite(cal_y).all() and np.isfinite(log1p_deg).all()):
        raise ValueError("Non-finite calibration inputs")

    def _fit_core(y_mat: np.ndarray) -> tuple[np.ndarray, np.ndarray, float, float, np.ndarray, np.ndarray]:
        n_ent, b_cnt = y_mat.shape
        ybar = y_mat.mean(axis=1)
        s2 = y_mat.var(axis=1, ddof=1)
        # Degree-smoothed location trend m(d) = a + b * log(1+d) via OLS (exact, deterministic)
        x_design = np.column_stack([np.ones(n_ent), log1p_deg])
        coef, *_ = np.linalg.lstsq(x_design, ybar, rcond=None)
        m_hat = x_design @ coef

        if var_mode == "raw":
            d0 = 0.0
            s0_sq = float(np.mean(s2))
            v_mod = np.maximum(s2, 1e-12)
        elif var_mode == "pooled":
            d0 = math.inf
            s0_sq = float(np.mean(s2))
            v_mod = np.full(n_ent, max(s0_sq, 1e-12), dtype=np.float64)
        elif var_mode == "fixed_d0":
            d0 = float(fixed_d0)
            s0_sq = float(np.mean(s2))
            v_mod = (d0 * s0_sq + (b_cnt - 1) * s2) / (d0 + b_cnt - 1)
            v_mod = np.maximum(v_mod, 1e-12)
        elif var_mode == "smyth_eb":
            d0, s0_sq = estimate_smyth_prior(s2, b_cnt - 1)
            if math.isinf(d0):
                v_mod = np.full(n_ent, max(s0_sq, 1e-12), dtype=np.float64)
            else:
                v_mod = (d0 * s0_sq + (b_cnt - 1) * s2) / (d0 + b_cnt - 1)
                v_mod = np.maximum(v_mod, 1e-12)
        else:
            raise ValueError(f"Unknown var_mode: {var_mode}")

        resid_m = ybar - m_hat
        # Between-ID variance tau^2 via method of moments (non-negative floor)
        tau_sq = max(0.0, float(np.var(resid_m, ddof=2 if n_ent > 3 else 1) - np.mean(v_mod) / b_cnt))
        w = tau_sq / (tau_sq + v_mod / b_cnt) if tau_sq > 0.0 else np.zeros(n_ent, dtype=np.float64)
        theta_hat = m_hat + w * resid_m
        pred_sd = np.sqrt(v_mod * (1.0 + w / b_cnt))
        return theta_hat, pred_sd, d0, s0_sq, v_mod, w

    theta_hat, pred_sd, d0, s0_sq, v_mod, w = _fit_core(cal_y)
    b_full = cal_y.shape[1]

    if quantile_mode == "normal":
        crit = Z95
    elif quantile_mode == "student_t":
        nu = math.inf if math.isinf(d0) else max(1.0, d0 + b_full - 1.0)
        crit = t_quantile_one_sided_95(nu)
    elif quantile_mode == "loo_empirical":
        loo_z_list = []
        for b_idx in range(b_full):
            keep = [j for j in range(b_full) if j != b_idx]
            th_loo, sd_loo, *_ = _fit_core(cal_y[:, keep])
            loo_z_list.append((cal_y[:, b_idx] - th_loo) / sd_loo)
        loo_z = np.concatenate(loo_z_list)
        # Finite-sample upper order statistic (ceil(q * (M+1)) / M style conservative empirical quantile)
        sorted_z = np.sort(loo_z)
        idx = min(len(sorted_z) - 1, int(math.ceil(q_level * (len(sorted_z) + 1))) - 1)
        crit = float(sorted_z[idx])
    else:
        raise ValueError(f"Unknown quantile_mode: {quantile_mode}")

    q95_log = theta_hat + crit * pred_sd
    return {
        "theta_hat": theta_hat,
        "pred_sd": pred_sd,
        "q95_log": q95_log,
        "crit": float(crit),
        "d0": float(d0),
        "s0_sq": float(s0_sq),
        "v_mod": v_mod,
        "w": w,
    }
