"""P3.0c & P3.1c GPU-accelerated synthetic studies (RTX 2050, native CUDA FP64).

Run from repository root with PYTHONPATH including:
  .cache/gpu12/deps;research_notes/M2-P3SHOCK-20261220;research_notes/M2-P3C-20261220
"""

from __future__ import annotations

import json
import math
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import gpu_engine as ge
import numpy as np
import p3sim as p

D = Path("research_notes/M2-P3C-20261220")
OUT = Path("reports/figures_c/p3c_20261220")
SEED = 20314863
digest = p.old.digest
N = p.N

P30_ARMS = [
    "global_p02",
    "bernoulli_cov75",
    "community_indep",
    "subgraph_radius",
    "graded_magnitude",
    "distance_decay",
    "hetero_local",
    "two_regime",
]
P31_SCENARIOS = [
    "binary_static",
    "continuous_static",
    "time_varying_drift",
    "cont_plus_local_shock",
    "id_shock_interaction",
    "global_pulse_stress",
]
P31_METHODS = [
    "EB_orig",
    "EB_group",
    "EB_shrink10",
    "EB_shrink5",
    "EB_smyth",
    "oracle",
]

P30_REPS = 2048
P30_CHUNK = 64
P30_LAUNCH = 32  # WDDM TDR safe (<0.5s per launch)

P31_REPS = 256
P31_CHUNK = 16
P31_LAUNCH = 16

FILES = [
    D / "design.md",
    D / "kernels.cu",
    D / "gpu_engine.py",
    D / "experiment.py",
    *p.FILES,
]

TWO_PI = 2.0 * math.pi
INV_2P32 = 1.0 / 4294967296.0
Z95 = 1.6448536269514722
LOG_L = float(p.L)
LOG_U = float(p.U)


# -----------------------------------------------------------------------------
# Exact NumPy reference Philox4x32-10 PRNG (matches kernels.cu bit-for-bit)
# -----------------------------------------------------------------------------
def philox4x32_10_np(
    c0: np.ndarray,
    c1: np.ndarray,
    c2: np.ndarray,
    c3: np.ndarray,
    k0: np.ndarray | int,
    k1: np.ndarray | int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    with np.errstate(over="ignore"):
        o0 = np.asarray(c0, dtype=np.uint32).copy()
        o1 = np.asarray(c1, dtype=np.uint32).copy()
        o2 = np.asarray(c2, dtype=np.uint32).copy()
        o3 = np.asarray(c3, dtype=np.uint32).copy()
        kk0 = np.broadcast_to(np.asarray(k0, dtype=np.uint32), o0.shape).copy()
        kk1 = np.broadcast_to(np.asarray(k1, dtype=np.uint32), o0.shape).copy()
        m0 = np.uint64(0xD2511F53)
        m1 = np.uint64(0xCD9E8D57)
        w0 = np.uint32(0x9E3779B9)
        w1 = np.uint32(0xBB67AE85)
        for _ in range(10):
            p0 = o0.astype(np.uint64) * m0
            p1 = o2.astype(np.uint64) * m1
            lo0 = p0.astype(np.uint32)
            hi0 = (p0 >> np.uint64(32)).astype(np.uint32)
            lo1 = p1.astype(np.uint32)
            hi1 = (p1 >> np.uint64(32)).astype(np.uint32)
            o0, o1, o2, o3 = hi1 ^ o1 ^ kk0, lo1, hi0 ^ o3 ^ kk1, lo0
            kk0 = kk0 + w0
            kk1 = kk1 + w1
    return o0, o1, o2, o3


def u01_open_np(x: np.ndarray) -> np.ndarray:
    return (x.astype(np.float64) + 0.5) * INV_2P32


def std_normal_single_np(x0: np.ndarray, x1: np.ndarray) -> np.ndarray:
    return np.sqrt(-2.0 * np.log(u01_open_np(x0))) * np.cos(TWO_PI * u01_open_np(x1))


def draw_beta_15_25_np(
    c0: np.ndarray,
    c1: np.ndarray,
    c2: np.ndarray,
    c3: np.ndarray,
    k0: int,
    k1: int,
) -> np.ndarray:
    a0, a1, a2, a3 = philox4x32_10_np(c0, c1, c2, c3, k0, k1)
    b0, b1, b2, _ = philox4x32_10_np(c0, c1, np.asarray(c2, np.uint32) + np.uint32(1), c3, k0, k1)
    z1 = std_normal_single_np(a0, a1)
    z2 = std_normal_single_np(a2, a3)
    g1 = 0.5 * z1 * z1 - np.log(u01_open_np(b0))
    g2 = 0.5 * z2 * z2 - np.log(u01_open_np(b1)) - np.log(u01_open_np(b2))
    return g1 / (g1 + g2)


def erfc_approx(x: np.ndarray) -> np.ndarray:
    """Exact math.erfc vectorized."""
    return np.vectorize(math.erfc, otypes=[np.float64])(x)


def digamma_py(x: float) -> float:
    out = 0.0
    cur = x
    while cur < 8.0:
        out -= 1.0 / cur
        cur += 1.0
    inv = 1.0 / cur
    inv2 = inv * inv
    return out + math.log(cur) - 0.5 * inv - inv2 * (
        1.0 / 12.0 - inv2 * (1.0 / 120.0 - inv2 * (1.0 / 252.0 - inv2 * (1.0 / 240.0)))
    )


def trigamma_py(x: float) -> float:
    out = 0.0
    cur = x
    while cur < 8.0:
        out += 1.0 / (cur * cur)
        cur += 1.0
    inv = 1.0 / cur
    inv2 = inv * inv
    return out + inv + 0.5 * inv2 + inv2 * inv * (
        1.0 / 6.0 - inv2 * (1.0 / 30.0 - inv2 * (1.0 / 42.0 - inv2 * (1.0 / 30.0)))
    )


def solve_smyth_d0_py(excess: float) -> float:
    if excess <= 1e-9:
        return math.inf
    lo_y, hi_y = 1e-3, 1e6
    if trigamma_py(hi_y) >= excess:
        return math.inf
    if trigamma_py(lo_y) <= excess:
        return 2.0 * lo_y
    for _ in range(80):
        mid = math.sqrt(lo_y * hi_y)
        if trigamma_py(mid) > excess:
            lo_y = mid
        else:
            hi_y = mid
    return 2.0 * math.sqrt(lo_y * hi_y)


# -----------------------------------------------------------------------------
# Deterministic entity-level inputs for a batch of reps
# -----------------------------------------------------------------------------
def make_entity_batch(
    kind: str, g: int, rep_start: int, batch: int
) -> dict[str, np.ndarray]:
    n = N[g].copy()
    if kind == "id":
        n[2] = 23
    n0, n1, n2 = int(n[0]), int(n[1]), int(n[2])
    n_ent = n0 + n1 + n2
    prof = p.PROFILE[g // 2]
    b_vec = np.repeat(np.arange(3, dtype=np.int32), n)
    v_vec = prof[0, 0] * prof[b_vec, 1]
    w = float(prof[0, 2])
    tau = float(np.average(prof[:, 0], weights=N[g]) * w / (6.0 * (1.0 - w)))

    x_logd = np.empty((batch, n_ent), dtype=np.float64)
    bucket = np.broadcast_to(b_vec[None, :], (batch, n_ent)).copy()
    mu_base = np.empty((batch, n_ent), dtype=np.float64)
    v_base = np.broadcast_to(v_vec[None, :], (batch, n_ent)).copy()
    h_arr = np.empty((batch, n_ent), dtype=np.float64)
    theta_arr = np.empty((batch, n_ent), dtype=np.float64)
    mean_x = np.empty(batch, dtype=np.float64)
    sxx = np.empty(batch, dtype=np.float64)

    for loc in range(batch):
        r = rep_start + loc
        rng = np.random.default_rng([SEED, int(kind == "id"), r, g])
        d = np.concatenate(
            [rng.integers(a, c, k) for a, c, k in zip([1, 3, 6], [3, 6, 21], n)]
        )
        lx = np.log1p(d.astype(np.float64))
        u = rng.normal(size=n_ent)
        h = rng.normal(size=n_ent)
        theta = rng.random(size=n_ent)
        x_logd[loc] = lx
        mu_base[loc] = -3.0 + 0.15 * lx + math.sqrt(tau) * u
        h_arr[loc] = h
        theta_arr[loc] = theta
        mx = float(lx.mean())
        mean_x[loc] = mx
        sxx[loc] = float(((lx - mx) ** 2).sum())

    return dict(
        x_logd=x_logd,
        bucket=bucket,
        mu_base=mu_base,
        v_base=v_base,
        h_arr=h_arr,
        theta_arr=theta_arr,
        mean_x=mean_x,
        sxx=sxx,
        n0=n0,
        n1=n1,
        n2=n2,
        n_ent=n_ent,
        v0=float(prof[0, 0] * prof[0, 1]),
    )


def make_p31_scales(
    scenario: int, h_arr: np.ndarray, g: int, rep_start: int
) -> np.ndarray:
    """Return variance multiplier scale_arr [batch, 48, n_ent, 2] (cal, eval)."""
    batch, n_ent = h_arr.shape
    out = np.empty((batch, 48, n_ent, 2), dtype=np.float64)
    if scenario == 0:
        s = np.where(h_arr >= 0.0, 1.5, 0.5)
        out[..., 0] = s[:, None, :]
        out[..., 1] = s[:, None, :]
        return out
    if scenario in (1, 3, 4, 5):
        s = np.exp(0.55 * h_arr - 0.5 * (0.55**2))
        out[..., 0] = s[:, None, :]
        out[..., 1] = s[:, None, :]
        return out
    # scenario == 2: time_varying_drift (AR(1) across blocks phi=0.70, within-block drift 0.60)
    phi = 0.70
    innov_sd = math.sqrt(1.0 - phi * phi)
    for loc in range(batch):
        r = rep_start + loc
        rng = np.random.default_rng([SEED, 2, r, g])
        eta_cal = np.empty((48, n_ent), dtype=np.float64)
        eta_cal[0] = rng.normal(size=n_ent)
        for blk in range(1, 48):
            eta_cal[blk] = phi * eta_cal[blk - 1] + innov_sd * rng.normal(size=n_ent)
        zeta = rng.normal(size=(48, n_ent))
        eta_ev = 0.60 * eta_cal + 0.80 * zeta
        out[loc, :, :, 0] = np.exp(0.55 * eta_cal - 0.5 * (0.55**2))
        out[loc, :, :, 1] = np.exp(0.55 * eta_ev - 0.5 * (0.55**2))
    return out


# -----------------------------------------------------------------------------
# Exact CPU Reference Implementations for verification & parity testing
# -----------------------------------------------------------------------------
def cpu_eb_predict(
    cal: np.ndarray, x_logd: np.ndarray, bucket: np.ndarray, mode: int
) -> np.ndarray:
    """cal: [n_ent, 6], x_logd: [n_ent], bucket: [n_ent]. Returns q95 [n_ent]."""
    n_ent = len(x_logd)
    mean_x = float(x_logd.mean())
    sxx = float(((x_logd - mean_x) ** 2).sum())

    def fit(y_mat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        k = y_mat.shape[1]
        u = y_mat.mean(1)
        s = y_mat.var(1, ddof=1)
        mean_y = float(u.mean())
        c1 = float(((x_logd - mean_x) * u).sum()) / sxx
        c0 = mean_y - c1 * mean_x
        trend = c0 + c1 * x_logd
        vg_arr = np.array([s[bucket == j].mean() for j in range(3)], dtype=np.float64)
        vg = vg_arr[bucket]
        if mode == 0:
            v = np.full(n_ent, float(s.mean()), dtype=np.float64)
        elif mode == 1:
            v = vg
        elif mode == 2:
            v = (10.0 * vg + (k - 1) * s) / (10.0 + k - 1)
        elif mode == 3:
            v = (5.0 * vg + (k - 1) * s) / (5.0 + k - 1)
        else:
            psi_h = digamma_py(0.5 * (k - 1))
            tri_h = trigamma_py(0.5 * (k - 1))
            log_h = math.log(0.5 * (k - 1))
            ratio = s / np.maximum(vg, 1e-15)
            valid = np.isfinite(ratio) & (ratio > 1e-15)
            d0 = math.inf
            if valid.sum() >= 3:
                e = np.log(ratio[valid]) - psi_h + log_h
                excess = float(e.var(ddof=1)) - tri_h
                d0 = solve_smyth_d0_py(excess)
            v = vg if math.isinf(d0) else (d0 * vg + (k - 1) * s) / (d0 + k - 1)
        v = np.maximum(v, 1e-12)
        tau = max(0.0, float(((u - trend) ** 2).sum() / (n_ent - 2)) - float(v.mean()) / k)
        w = tau / (tau + v / k) if tau > 0.0 else np.zeros(n_ent, dtype=np.float64)
        return trend + w * (u - trend), np.sqrt(v * (1.0 + w / k))

    zs = []
    for j in range(6):
        m, sd = fit(np.delete(cal, j, axis=1))
        zs.append((cal[:, j] - m) / sd)
    zz = np.concatenate(zs)
    rank = int(math.ceil(0.95 * (zz.size + 1))) - 1
    crit = float(np.sort(zz)[rank])
    m, sd = fit(cal)
    return m + crit * sd


def cpu_p30c_block(
    ent: dict[str, np.ndarray], loc: int, blk: int, arm: int, g: int, rep_abs: int
) -> tuple[np.ndarray, int, np.ndarray]:
    n_ent = int(ent["n_ent"])
    n0, n1 = int(ent["n0"]), int(ent["n1"])
    x_r = ent["x_logd"][loc]
    b_r = ent["bucket"][loc]
    mu_r = ent["mu_base"][loc]
    v_r = ent["v_base"][loc]
    h_r = ent["h_arr"][loc]
    th_r = ent["theta_arr"][loc]
    v0 = float(ent["v0"])

    key0 = (SEED ^ ((g * 2654435761) & 0xFFFFFFFF)) & 0xFFFFFFFF
    key1 = (((rep_abs * 2246822519) ^ (blk * 3266489917) ^ 0xA030C001)) & 0xFFFFFFFF

    o0, o1, _, _ = philox4x32_10_np(
        np.uint32(0), np.uint32(0), np.uint32(0), np.uint32(0), key0, key1
    )
    s_ab = math.sqrt(0.1 * v0) * float(std_normal_single_np(o0, o1))

    j_idx = np.arange(1, 8, dtype=np.uint32)
    p0, p1, p2, p3 = philox4x32_10_np(j_idx, 1, 0, 0, key0, key1)
    q0, q1, _, _ = philox4x32_10_np(j_idx, 2, 0, 0, key0, key1)
    pair_cbg = std_normal_single_np(p0, p1)
    u_ev = u01_open_np(p2)
    pair_phi = u01_open_np(p3)
    pair_amp = -np.log(u01_open_np(q0))
    pair_e2 = (u01_open_np(q1) < 0.12).astype(np.float64)
    if arm == 0:
        pair_ev = (u_ev < 0.02).astype(np.float64)
    elif arm == 1:
        pair_ev = (u_ev < 0.04).astype(np.float64)
    elif arm == 2:
        pair_ev = np.zeros(7, dtype=np.float64)
    elif arm in (3, 5):
        pair_ev = (u_ev < 0.08).astype(np.float64)
    elif arm in (4, 6):
        pair_ev = (u_ev < 0.10).astype(np.float64)
    else:
        pair_ev = (u_ev < 0.025).astype(np.float64)
    pair_q = (
        draw_beta_15_25_np(j_idx, 3, 0, 0, key0, key1)
        if arm == 3
        else np.zeros(7, dtype=np.float64)
    )
    pair_comm = np.zeros((7, 4), dtype=np.float64)
    events = pair_ev.astype(np.int32)
    if arm == 2:
        c0, c1, c2, c3 = philox4x32_10_np(j_idx, 4, 0, 0, key0, key1)
        pair_comm[:, 0] = (u01_open_np(c0) < 0.04).astype(np.float64)
        pair_comm[:, 1] = (u01_open_np(c1) < 0.04).astype(np.float64)
        pair_comm[:, 2] = (u01_open_np(c2) < 0.04).astype(np.float64)
        pair_comm[:, 3] = (u01_open_np(c3) < 0.04).astype(np.float64)
        events = pair_comm.sum(1).astype(np.int32)

    ii = np.arange(n_ent, dtype=np.uint32)[:, None]
    jj = np.arange(7, dtype=np.uint32)[None, :]
    oo0, oo1, oo2, oo3 = philox4x32_10_np(ii, jj, 10, 0, key0, key1)
    e_ij = std_normal_single_np(oo0, oo1)
    u_m1 = u01_open_np(oo2)
    u_m2 = u01_open_np(oo3)

    rho = np.array([0.20, 0.35, 0.70], dtype=np.float64)[b_r]
    if arm == 6:
        phi_h = 0.5 * erfc_approx(-h_r / math.sqrt(2.0))
        rho = rho + 0.19 * (2.0 * phi_h - 1.0)
    sc_c = np.sqrt(v_r * rho)[:, None]
    sc_e = np.sqrt(v_r * (1.0 - rho))[:, None]

    if arm == 0:
        z_sh = (pair_ev[None, :] - 0.02) / math.sqrt(0.02 * 0.98)
    elif arm == 1:
        z_sh = (pair_ev[None, :] * (u_m1 < 0.75) - 0.03) / math.sqrt(0.03 * 0.97)
    elif arm == 2:
        comm = np.arange(n_ent) & 3
        comm[b_r == 1] = (np.arange(n_ent)[b_r == 1] - n0) & 3
        comm[b_r == 2] = (np.arange(n_ent)[b_r == 2] - n0 - n1) & 3
        r = pair_comm[np.arange(7)[None, :], comm[:, None]]
        z_sh = (r - 0.04) / math.sqrt(0.04 * 0.96)
    elif arm == 3:
        cd = np.abs(th_r[:, None] - pair_phi[None, :])
        cd = np.minimum(cd, 1.0 - cd)
        m = (cd <= 0.5 * pair_q[None, :]).astype(np.float64)
        z_sh = (pair_ev[None, :] * m - 0.03) / math.sqrt(0.03 * 0.97)
    elif arm in (4, 6):
        m = (u_m1 < 0.75).astype(np.float64)
        z_sh = (pair_ev[None, :] * m * pair_amp[None, :] - 0.075) / math.sqrt(0.144375)
    elif arm == 5:
        cd = np.abs(th_r[:, None] - pair_phi[None, :])
        cd = np.minimum(cd, 1.0 - cd)
        m = np.exp(-cd / 0.12)
        em_dd = 0.24 * (1.0 - math.exp(-0.5 / 0.12))
        em2_dd = 0.12 * (1.0 - math.exp(-1.0 / 0.12))
        er_dd = 0.08 * em_dd
        sd_dd = math.sqrt(0.08 * em2_dd - er_dd * er_dd)
        z_sh = (pair_ev[None, :] * m - er_dd) / sd_dd
    else:
        m1 = (u_m1 < 0.75).astype(np.float64)
        m2 = (u_m2 < 0.25).astype(np.float64)
        z1 = (pair_ev[None, :] * m1 - 0.01875) / math.sqrt(0.01875 * (1.0 - 0.01875))
        z2 = (pair_e2[None, :] * m2 - 0.03) / math.sqrt(0.03 * 0.97)
        z_sh = math.sqrt(0.6) * z1 + math.sqrt(0.4) * z2

    y = (
        (mu_r + s_ab)[:, None]
        + sc_c * (math.sqrt(0.2) * pair_cbg[None, :] + math.sqrt(0.8) * z_sh)
        + sc_e * e_ij
    )
    clip = int(((y < LOG_L) | (y > LOG_U)).sum())
    y = np.clip(y, LOG_L, LOG_U)
    q95 = cpu_eb_predict(y[:, :6], x_r, b_r, 0)
    flags = y[:, 6] > q95
    hits = np.array([int(flags[b_r == k].sum()) for k in range(3)], dtype=np.int32)
    return hits, clip, events


def cpu_p31c_block(
    ent: dict[str, np.ndarray],
    scales: np.ndarray,
    loc: int,
    blk: int,
    scenario: int,
    n2_use: int,
    g: int,
    rep_abs: int,
) -> dict[str, np.ndarray]:
    n0, n1 = int(ent["n0"]), int(ent["n1"])
    n_ent = n0 + n1 + n2_use
    x_r = ent["x_logd"][loc, :n_ent]
    b_r = ent["bucket"][loc, :n_ent]
    mu_r = ent["mu_base"][loc, :n_ent]
    v_r = ent["v_base"][loc, :n_ent]
    h_r = ent["h_arr"][loc, :n_ent]
    th_r = ent["theta_arr"][loc, :n_ent]
    sc_cal = scales[loc, blk, :n_ent, 0]
    sc_ev = scales[loc, blk, :n_ent, 1]
    v0 = float(ent["v0"])

    key0 = (SEED ^ ((g * 2654435761) & 0xFFFFFFFF) ^ 0x511C0000) & 0xFFFFFFFF
    key1 = (((rep_abs * 2246822519) ^ (blk * 3266489917) ^ 0xB031C001)) & 0xFFFFFFFF

    o0, o1, _, _ = philox4x32_10_np(0, 0, 0, 0, key0, key1)
    s_ab = math.sqrt(0.1 * v0) * float(std_normal_single_np(o0, o1))
    j_idx = np.arange(1, 8, dtype=np.uint32)
    p0, p1, p2, p3 = philox4x32_10_np(j_idx, 1, 0, 0, key0, key1)
    pair_cbg = std_normal_single_np(p0, p1)
    u_ev = u01_open_np(p2)
    pair_phi = u01_open_np(p3)
    has_shock = scenario >= 3
    if scenario in (3, 4):
        pair_ev = (u_ev < 0.08).astype(np.float64)
        pair_q = draw_beta_15_25_np(j_idx, 3, 0, 0, key0, key1)
    elif scenario == 5:
        pair_ev = (u_ev < 0.02).astype(np.float64)
        pair_q = np.zeros(7, dtype=np.float64)
    else:
        pair_ev = np.zeros(7, dtype=np.float64)
        pair_q = np.zeros(7, dtype=np.float64)

    ii = np.arange(n_ent, dtype=np.uint32)[:, None]
    jj = np.arange(7, dtype=np.uint32)[None, :]
    oo0, oo1, _, _ = philox4x32_10_np(ii, jj, 20, 0, key0, key1)
    e_ij = std_normal_single_np(oo0, oo1)

    rho = np.full(n_ent, 0.35, dtype=np.float64)
    if has_shock:
        rho = np.array([0.20, 0.35, 0.70], dtype=np.float64)[b_r]
        if scenario == 4:
            phi_h = 0.5 * erfc_approx(-h_r / math.sqrt(2.0))
            rho = rho + 0.19 * (2.0 * phi_h - 1.0)

    c_term = np.broadcast_to(pair_cbg[None, :], (n_ent, 7)).copy()
    shock_cal = np.zeros(n_ent, dtype=np.uint8)
    shock_ev = np.zeros(n_ent, dtype=np.uint8)
    if has_shock:
        if scenario in (3, 4):
            cd = np.abs(th_r[:, None] - pair_phi[None, :])
            cd = np.minimum(cd, 1.0 - cd)
            hit_m = (pair_ev[None, :] > 0.5) & (cd <= 0.5 * pair_q[None, :])
            z_sh = (hit_m.astype(np.float64) - 0.03) / math.sqrt(0.03 * 0.97)
        else:
            hit_m = np.broadcast_to(pair_ev[None, :] > 0.5, (n_ent, 7))
            z_sh = (hit_m.astype(np.float64) - 0.02) / math.sqrt(0.02 * 0.98)
        shock_cal = hit_m[:, :6].any(1).astype(np.uint8)
        shock_ev = hit_m[:, 6].astype(np.uint8)
        c_term = math.sqrt(0.2) * pair_cbg[None, :] + math.sqrt(0.8) * z_sh

    sc_mat = np.concatenate(
        [np.repeat(sc_cal[:, None], 6, axis=1), sc_ev[:, None]], axis=1
    )
    vi_mat = v_r[:, None] * sc_mat
    y = (
        (mu_r + s_ab)[:, None]
        + np.sqrt(vi_mat * rho[:, None]) * c_term
        + np.sqrt(vi_mat * (1.0 - rho[:, None])) * e_ij
    )
    clip = int(((y < LOG_L) | (y > LOG_U)).sum())
    y = np.clip(y, LOG_L, LOG_U)

    hits = np.zeros((6, 3), dtype=np.int32)
    pos25 = np.zeros((6, 3), dtype=np.int32)
    pos40 = np.zeros((6, 3), dtype=np.int32)
    hflags = np.zeros((6, n2_use), dtype=np.uint8)
    q_ora = mu_r + s_ab + Z95 * np.sqrt(v_r * sc_ev)
    yn = y[:, 6]
    y25 = np.minimum(yn + 0.25, LOG_U)
    y40 = np.minimum(yn + 0.40, LOG_U)
    qerr = np.zeros(6, dtype=np.float64)
    au25 = np.zeros(6, dtype=np.float64)
    au40 = np.zeros(6, dtype=np.float64)
    for m in range(6):
        q = q_ora if m == 5 else cpu_eb_predict(y[:, :6], x_r, b_r, m)
        fn = yn > q
        f25 = y25 > q
        f40 = y40 > q
        for k in range(3):
            hits[m, k] = int(fn[b_r == k].sum())
            pos25[m, k] = int(f25[b_r == k].sum())
            pos40[m, k] = int(f40[b_r == k].sum())
        hflags[m] = fn[b_r == 2].astype(np.uint8)
        qerr[m] = float((q - q_ora)[b_r == 2].mean())
        sn = (yn - q)[b_r == 2]
        s25 = (y25 - q)[b_r == 2]
        s40 = (y40 - q)[b_r == 2]
        au25[m] = float(
            ((s25[:, None] > sn[None, :]) + 0.5 * (s25[:, None] == sn[None, :])).mean()
        )
        au40[m] = float(
            ((s40[:, None] > sn[None, :]) + 0.5 * (s40[:, None] == sn[None, :])).mean()
        )
    return dict(
        hits=hits,
        pos25=pos25,
        pos40=pos40,
        hub_flags=hflags,
        hub_shock_cal=shock_cal[b_r == 2],
        hub_shock_ev=shock_ev[b_r == 2],
        auroc25=au25,
        auroc40=au40,
        qerr=qerr,
        clip=np.array(clip, dtype=np.int32),
    )


# -----------------------------------------------------------------------------
# Unit, parity, variance conservation & WDDM TDR safety tests
# -----------------------------------------------------------------------------
def run_tests() -> None:
    print("GPU:", ge.device_info())
    with ge.session() as sess:
        # 1. Exact bit-for-bit Philox4x32-10 parity
        cnt = 4096
        gu, gz, gb = sess.test_philox(SEED, cnt)
        idx = np.arange(cnt, dtype=np.uint32)
        o0, o1, o2, _ = philox4x32_10_np(idx, 0, 0, 0, SEED, 0x12345678)
        cu_ref = u01_open_np(o0)
        cz_ref = std_normal_single_np(o1, o2)
        cb_ref = draw_beta_15_25_np(idx, 1, 0, 0, SEED, 0x12345678)
        np.testing.assert_allclose(gu, cu_ref, rtol=0, atol=1e-15)
        np.testing.assert_allclose(gz, cz_ref, rtol=0, atol=1e-13)
        np.testing.assert_allclose(gb, cb_ref, rtol=0, atol=1e-13)
        print(
            f"[PASS] Philox parity: u_max={np.max(np.abs(gu-cu_ref)):.2e} "
            f"z_max={np.max(np.abs(gz-cz_ref)):.2e} b_max={np.max(np.abs(gb-cb_ref)):.2e} "
            f"beta_mean={gb.mean():.4f} (theory 0.3750)"
        )

        # 2. Verify cpu_eb_predict mode 1 matches p3sim.eb_batch / M2-P3B predict(...,0)
        x_old = p.inputs("id", 5000, 0)
        cal_old = p.make(x_old, "fixed")[0][0, :, :6]
        ref_old = p.old.eb(cal_old, x_old["d"], x_old["b"])
        got_old = cpu_eb_predict(cal_old, np.log1p(x_old["d"]), x_old["b"], 1)
        np.testing.assert_allclose(got_old, ref_old, rtol=0, atol=1e-11)
        print("[PASS] CPU EB_group matches M2-QRVAR/P3B reference (atol=1e-11)")

        # 3. GPU vs CPU exact parity for all 8 P3.0c arms (T01 g=0 and T02 g=4)
        for g in (0, 4):
            ent = make_entity_batch("shock", g, 9000, 1)
            for arm in range(len(P30_ARMS)):
                gh, gc, ge_ = sess.run_p30c(
                    x_logd=ent["x_logd"],
                    bucket=ent["bucket"],
                    mu_base=ent["mu_base"],
                    v_base=ent["v_base"],
                    h_arr=ent["h_arr"],
                    theta_arr=ent["theta_arr"],
                    mean_x=ent["mean_x"],
                    sxx=ent["sxx"],
                    n0=int(ent["n0"]),
                    n1=int(ent["n1"]),
                    n2=int(ent["n2"]),
                    v0=float(ent["v0"]),
                    arm=arm,
                    g=g,
                    rep_start=9000,
                    seed=SEED,
                )
                for blk in (0, 17, 47):
                    ch, cc, ce = cpu_p30c_block(ent, 0, blk, arm, g, 9000)
                    np.testing.assert_array_equal(gh[0, blk], ch)
                    np.testing.assert_array_equal(gc[0, blk], cc)
                    np.testing.assert_array_equal(ge_[0, blk], ce)
        print("[PASS] P3.0c GPU vs CPU exact integer parity (all 8 arms, T01 & T02)")

        # 4. GPU vs CPU exact parity for all 6 P3.1c scenarios & both nested sizes (13, 23)
        ent = make_entity_batch("id", 4, 9100, 1)
        n0, n1 = int(ent["n0"]), int(ent["n1"])
        for scen in range(len(P31_SCENARIOS)):
            sc = make_p31_scales(scen, ent["h_arr"], 4, 9100)
            res23 = sess.run_p31c(
                x_logd=ent["x_logd"],
                bucket=ent["bucket"],
                mu_base=ent["mu_base"],
                v_base=ent["v_base"],
                h_arr=ent["h_arr"],
                theta_arr=ent["theta_arr"],
                scale_arr=sc,
                mean_x=ent["mean_x"],
                sxx=ent["sxx"],
                n_ent=n0 + n1 + 23,
                n0=n0,
                n1=n1,
                n2=23,
                v0=float(ent["v0"]),
                scenario=scen,
                g=4,
                rep_start=9100,
                seed=SEED,
            )
            res13 = sess.run_p31c(
                x_logd=ent["x_logd"],
                bucket=ent["bucket"],
                mu_base=ent["mu_base"],
                v_base=ent["v_base"],
                h_arr=ent["h_arr"],
                theta_arr=ent["theta_arr"],
                scale_arr=sc,
                mean_x=ent["mean_x"],
                sxx=ent["sxx"],
                n_ent=n0 + n1 + 13,
                n0=n0,
                n1=n1,
                n2=13,
                v0=float(ent["v0"]),
                scenario=scen,
                g=4,
                rep_start=9100,
                seed=SEED,
            )
            # Nested oracle identity
            np.testing.assert_array_equal(
                res13["hub_flags"][:, :, 5, :],
                res23["hub_flags"][:, :, 5, :13],
            )
            for blk in (0, 23):
                c23 = cpu_p31c_block(ent, sc, 0, blk, scen, 23, 4, 9100)
                np.testing.assert_array_equal(res23["hits"][0, blk], c23["hits"])
                np.testing.assert_array_equal(res23["pos25"][0, blk], c23["pos25"])
                np.testing.assert_array_equal(res23["pos40"][0, blk], c23["pos40"])
                np.testing.assert_array_equal(res23["hub_flags"][0, blk], c23["hub_flags"])
                np.testing.assert_array_equal(res23["hub_shock_cal"][0, blk], c23["hub_shock_cal"])
                np.testing.assert_array_equal(res23["hub_shock_ev"][0, blk], c23["hub_shock_ev"])
                np.testing.assert_allclose(res23["qerr"][0, blk], c23["qerr"], rtol=0, atol=1e-11)
                np.testing.assert_allclose(res23["auroc25"][0, blk], c23["auroc25"], rtol=0, atol=1e-12)
                np.testing.assert_allclose(res23["auroc40"][0, blk], c23["auroc40"], rtol=0, atol=1e-12)
        print("[PASS] P3.1c GPU vs CPU exact parity + nested oracle identity (all 6 scenarios)")

        # 5. Determinism (INV-04) & WDDM TDR launch timing check
        ent32 = make_entity_batch("shock", 4, 0, P30_LAUNCH)
        t0 = time.perf_counter()
        a1, c1, e1 = sess.run_p30c(
            x_logd=ent32["x_logd"],
            bucket=ent32["bucket"],
            mu_base=ent32["mu_base"],
            v_base=ent32["v_base"],
            h_arr=ent32["h_arr"],
            theta_arr=ent32["theta_arr"],
            mean_x=ent32["mean_x"],
            sxx=ent32["sxx"],
            n0=int(ent32["n0"]),
            n1=int(ent32["n1"]),
            n2=int(ent32["n2"]),
            v0=float(ent32["v0"]),
            arm=7,
            g=4,
            rep_start=0,
            seed=SEED,
        )
        dt30 = time.perf_counter() - t0
        a2, c2, e2 = sess.run_p30c(
            x_logd=ent32["x_logd"],
            bucket=ent32["bucket"],
            mu_base=ent32["mu_base"],
            v_base=ent32["v_base"],
            h_arr=ent32["h_arr"],
            theta_arr=ent32["theta_arr"],
            mean_x=ent32["mean_x"],
            sxx=ent32["sxx"],
            n0=int(ent32["n0"]),
            n1=int(ent32["n1"]),
            n2=int(ent32["n2"]),
            v0=float(ent32["v0"]),
            arm=7,
            g=4,
            rep_start=0,
            seed=SEED,
        )
        np.testing.assert_array_equal(a1, a2)
        np.testing.assert_array_equal(c1, c2)
        np.testing.assert_array_equal(e1, e2)
        used_b, tot_b = sess.record_vram()
        print(
            f"[PASS] INV-04 GPU determinism & TDR check: "
            f"p30c_launch(batch={P30_LAUNCH}, T02)={dt30:.3f}s, "
            f"VRAM={used_b/1e6:.1f}/{tot_b/1e6:.1f} MB"
        )
        if dt30 >= 1.8:
            raise RuntimeError(f"Launch too close to WDDM TDR: {dt30:.3f}s")
    print("ALL P3c TESTS OK")


def execute_full(pin: str) -> None:
    reg = OUT / "registration.json"
    cfg = _config()
    if digest(reg) != pin or json.loads(reg.read_bytes())["config"] != cfg:
        raise ValueError("registration mismatch")
    t_start = time.perf_counter()
    gpu_info = ge.device_info()
    print(f"Starting P3c on {gpu_info['name']} (sm_{gpu_info['compute_capability']})")

    receipts_path = OUT / "receipts.txt"
    with receipts_path.open("x", encoding="utf8") as rf, ge.session() as sess:
        # ---- Branch A: P3.0c (2048 reps, 32 chunks of 64 reps) ----
        for chunk_idx in range(P30_REPS // P30_CHUNK):
            r0 = chunk_idx * P30_CHUNK
            hits = np.empty((P30_CHUNK, 8, len(P30_ARMS), 48, 3), dtype=np.int32)
            clip = np.empty((P30_CHUNK, 8, len(P30_ARMS), 48), dtype=np.int32)
            events = np.empty((P30_CHUNK, 8, len(P30_ARMS), 48, 7), dtype=np.int32)
            for off in range(0, P30_CHUNK, P30_LAUNCH):
                rep_start = r0 + off
                for g in range(8):
                    ent = make_entity_batch("shock", g, rep_start, P30_LAUNCH)
                    for arm in range(len(P30_ARMS)):
                        gh, gc, ge_ = sess.run_p30c(
                            x_logd=ent["x_logd"],
                            bucket=ent["bucket"],
                            mu_base=ent["mu_base"],
                            v_base=ent["v_base"],
                            h_arr=ent["h_arr"],
                            theta_arr=ent["theta_arr"],
                            mean_x=ent["mean_x"],
                            sxx=ent["sxx"],
                            n0=int(ent["n0"]),
                            n1=int(ent["n1"]),
                            n2=int(ent["n2"]),
                            v0=float(ent["v0"]),
                            arm=arm,
                            g=g,
                            rep_start=rep_start,
                            seed=SEED,
                        )
                        hits[off : off + P30_LAUNCH, g, arm] = gh
                        clip[off : off + P30_LAUNCH, g, arm] = gc
                        events[off : off + P30_LAUNCH, g, arm] = ge_
            out_path = OUT / f"p30c_chunk{chunk_idx:02d}.npz"
            with out_path.open("xb") as f:
                np.savez_compressed(f, hits=hits, clip=clip, events=events)
            h_sha = digest(out_path)
            print(f"p30c_chunk{chunk_idx:02d}.npz {h_sha}", file=rf, flush=True)
            sess.record_vram()
            if (chunk_idx + 1) % 4 == 0:
                print(
                    f"[P3.0c] chunk {chunk_idx+1}/{P30_REPS//P30_CHUNK} "
                    f"elapsed={time.perf_counter()-t_start:.1f}s "
                    f"peak_vram={sess.peak_used_bytes/1e6:.1f}MB",
                    flush=True,
                )

        # ---- Branch B: P3.1c (256 reps, 16 chunks of 16 reps) ----
        for chunk_idx in range(P31_REPS // P31_CHUNK):
            r0 = chunk_idx * P31_CHUNK
            save_dict: dict[str, np.ndarray] = {}
            for size in (13, 23):
                s = str(size)
                save_dict[f"hits{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6, 3), dtype=np.int32
                )
                save_dict[f"pos25_{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6, 3), dtype=np.int32
                )
                save_dict[f"pos40_{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6, 3), dtype=np.int32
                )
                save_dict[f"hflags{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6, size), dtype=np.uint8
                )
                save_dict[f"hp25_{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6, size), dtype=np.uint8
                )
                save_dict[f"hp40_{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6, size), dtype=np.uint8
                )
                save_dict[f"hscal{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, size), dtype=np.uint8
                )
                save_dict[f"hsev{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, size), dtype=np.uint8
                )
                save_dict[f"au25_{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6), dtype=np.float64
                )
                save_dict[f"au40_{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6), dtype=np.float64
                )
                save_dict[f"qerr{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48, 6), dtype=np.float64
                )
                save_dict[f"clip{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), 48), dtype=np.int32
                )
                save_dict[f"h_hub{s}"] = np.empty((P31_CHUNK, 8, size), dtype=np.float64)
                save_dict[f"sc_hub_mean{s}"] = np.empty(
                    (P31_CHUNK, 8, len(P31_SCENARIOS), size), dtype=np.float64
                )

            for g in range(8):
                ent = make_entity_batch("id", g, r0, P31_CHUNK)
                n0, n1 = int(ent["n0"]), int(ent["n1"])
                for size in (13, 23):
                    s = str(size)
                    save_dict[f"h_hub{s}"][:, g, :] = ent["h_arr"][:, n0 + n1 : n0 + n1 + size]
                for scen in range(len(P31_SCENARIOS)):
                    sc = make_p31_scales(scen, ent["h_arr"], g, r0)
                    for size in (13, 23):
                        s = str(size)
                        res = sess.run_p31c(
                            x_logd=ent["x_logd"],
                            bucket=ent["bucket"],
                            mu_base=ent["mu_base"],
                            v_base=ent["v_base"],
                            h_arr=ent["h_arr"],
                            theta_arr=ent["theta_arr"],
                            scale_arr=sc,
                            mean_x=ent["mean_x"],
                            sxx=ent["sxx"],
                            n_ent=n0 + n1 + size,
                            n0=n0,
                            n1=n1,
                            n2=size,
                            v0=float(ent["v0"]),
                            scenario=scen,
                            g=g,
                            rep_start=r0,
                            seed=SEED,
                        )
                        save_dict[f"hits{s}"][:, g, scen] = res["hits"]
                        save_dict[f"pos25_{s}"][:, g, scen] = res["pos25"]
                        save_dict[f"pos40_{s}"][:, g, scen] = res["pos40"]
                        save_dict[f"hflags{s}"][:, g, scen] = res["hub_flags"]
                        save_dict[f"hp25_{s}"][:, g, scen] = res["hub_p25"]
                        save_dict[f"hp40_{s}"][:, g, scen] = res["hub_p40"]
                        save_dict[f"hscal{s}"][:, g, scen] = res["hub_shock_cal"]
                        save_dict[f"hsev{s}"][:, g, scen] = res["hub_shock_ev"]
                        save_dict[f"au25_{s}"][:, g, scen] = res["auroc25"]
                        save_dict[f"au40_{s}"][:, g, scen] = res["auroc40"]
                        save_dict[f"qerr{s}"][:, g, scen] = res["qerr"]
                        save_dict[f"clip{s}"][:, g, scen] = res["clip"]
                        save_dict[f"sc_hub_mean{s}"][:, g, scen] = sc[
                            :, :, n0 + n1 : n0 + n1 + size, 1
                        ].mean(1)
            out_path = OUT / f"p31c_chunk{chunk_idx:02d}.npz"
            with out_path.open("xb") as f:
                np.savez_compressed(f, **save_dict)
            h_sha = digest(out_path)
            print(f"p31c_chunk{chunk_idx:02d}.npz {h_sha}", file=rf, flush=True)
            sess.record_vram()
            if (chunk_idx + 1) % 2 == 0:
                print(
                    f"[P3.1c] chunk {chunk_idx+1}/{P31_REPS//P31_CHUNK} "
                    f"elapsed={time.perf_counter()-t_start:.1f}s "
                    f"peak_vram={sess.peak_used_bytes/1e6:.1f}MB",
                    flush=True,
                )

        elapsed = time.perf_counter() - t_start
        telemetry = dict(
            elapsed_seconds=round(elapsed, 3),
            peak_vram_bytes=sess.peak_used_bytes,
            gpu=gpu_info,
            p30_reps=P30_REPS,
            p31_reps=P31_REPS,
        )
        (OUT / "telemetry.json").write_text(json.dumps(telemetry, indent=2), encoding="utf8")
        print(f"DONE P3c in {elapsed:.1f}s | peak VRAM={sess.peak_used_bytes/1e6:.1f}MB")


def _config() -> dict:
    return dict(
        seed=SEED,
        p30_arms=P30_ARMS,
        p30_reps=P30_REPS,
        p30_chunk=P30_CHUNK,
        p31_scenarios=P31_SCENARIOS,
        p31_methods=P31_METHODS,
        p31_reps=P31_REPS,
        p31_chunk=P31_CHUNK,
        hashes={str(f): digest(f) for f in FILES},
        python=platform.python_version(),
        numpy=np.__version__,
    )


if __name__ == "__main__":
    arg = sys.argv[1]
    if arg == "test":
        run_tests()
    elif arg == "register":
        OUT.mkdir(parents=True, exist_ok=False)
        reg = OUT / "registration.json"
        meta = dict(
            config=_config(),
            time=datetime.now(timezone.utc).isoformat(),
            commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--porcelain"])),
            gpu=ge.device_info(),
        )
        reg.write_text(json.dumps(meta, indent=2), encoding="utf8")
        print(digest(reg))
    else:
        execute_full(arg)
