"""Pure-NumPy CPU reference & strict pre-run verification suite for P3.5a."""

from __future__ import annotations

import math
import time

import experiment as base
import numpy as np
import run as r
from gpu_engine import _check, cu

TEST_SEED = 20359001
Z75 = 0.6744897501960817


def _eb_smyth_all(
    cal: np.ndarray, x_logd: np.ndarray, bucket: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = len(x_logd)
    mx = float(x_logd.mean())
    sxx = float(((x_logd - mx) ** 2).sum())

    def fit(ym: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        k = ym.shape[1]
        u = ym.mean(1)
        s = ym.var(1, ddof=1)
        c1 = float(((x_logd - mx) * u).sum()) / sxx
        c0 = float(u.mean()) - c1 * mx
        tr = c0 + c1 * x_logd
        vg_arr = np.array([s[bucket == j].mean() for j in range(3)], dtype=np.float64)
        vg = vg_arr[bucket]
        psi_h = base.digamma_py(0.5 * (k - 1))
        tri_h = base.trigamma_py(0.5 * (k - 1))
        log_h = math.log(0.5 * (k - 1))
        ratio = s / np.maximum(vg, 1e-15)
        valid = np.isfinite(ratio) & (ratio > 1e-15)
        d0 = math.inf
        if valid.sum() >= 3:
            e = np.log(ratio[valid]) - psi_h + log_h
            excess = float(e.var(ddof=1)) - tri_h
            d0 = base.solve_smyth_d0_py(excess)
        v = vg if math.isinf(d0) else (d0 * vg + (k - 1) * s) / (d0 + k - 1)
        v = np.maximum(v, 1e-12)
        tau = max(0.0, float(((u - tr) ** 2).sum() / (n - 2)) - float(v.mean()) / k)
        w = tau / (tau + v / k) if tau > 0.0 else np.zeros(n, dtype=np.float64)
        return tr + w * (u - tr), np.sqrt(v * (1.0 + w / k))

    loo_z = np.empty((n, 6), dtype=np.float64)
    for j in range(6):
        mj, sdj = fit(np.delete(cal, j, axis=1))
        loo_z[:, j] = (cal[:, j] - mj) / sdj
    mf, sdf = fit(cal)
    return loo_z, mf, sdf


def compute_18_features_np(ze: np.ndarray, sd_smy: np.ndarray, b: np.ndarray) -> np.ndarray:
    q25, q50, q75, q90, q95 = np.quantile(ze, [0.25, 0.50, 0.75, 0.90, 0.95], method="linear")
    mb0 = float(np.quantile(ze[b == 0], 0.50, method="linear"))
    mb1 = float(np.quantile(ze[b == 1], 0.50, method="linear"))
    mb2 = float(np.quantile(ze[b == 2], 0.50, method="linear"))
    tl0 = float((ze[b == 0] > 2.0).mean())
    tl1 = float((ze[b == 1] > 2.0).mean())
    tl2 = float((ze[b == 2] > 2.0).mean())
    iqr = float(q75 - q25)
    skew_b = float((q75 + q25 - 2.0 * q50) / iqr) if iqr > 1e-12 else 0.0
    mean_z = float(ze.mean())
    dz = ze - mean_z
    var_z = max(float((dz * dz).mean()), 0.0)
    sd_z = math.sqrt(var_z)
    kurt_ex = float(((dz**4).mean()) / (var_z * var_z) - 3.0) if sd_z > 1e-12 else 0.0
    ls = np.log(sd_smy)
    dl = ls - float(ls.mean())
    sum_zz = float((dz * dz).sum())
    sum_ll = float((dl * dl).sum())
    denom_c = math.sqrt(max(sum_zz * sum_ll, 0.0))
    corr_zl = float((dz * dl).sum() / denom_c) if denom_c > 1e-12 else 0.0
    return np.array(
        [
            q50,
            q25,
            q75,
            mb0,
            mb1,
            mb2,
            tl0,
            tl1,
            tl2,
            iqr,
            skew_b,
            sd_z,
            mean_z,
            q90,
            q95,
            kurt_ex,
            mb2 - mb0,
            corr_zl,
        ],
        dtype=np.float64,
    )


def cpu_block(
    ent: dict[str, np.ndarray],
    loc: int,
    blk: int,
    scene_id: int,
    arm: int,
    n2: int,
    g: int,
    rep_abs: int,
    seed: int,
) -> dict[str, np.ndarray]:
    n0, n1 = int(ent["n0"]), int(ent["n1"])
    n = n0 + n1 + n2
    lx = ent["x_logd"][loc, :n]
    b = ent["bucket"][loc, :n]
    mu = ent["mu_base"][loc, :n]
    v = ent["v_base"][loc, :n]
    h = ent["h_arr"][loc, :n]
    th = ent["theta_arr"][loc, :n]
    v0 = float(ent["v0"])

    k0 = (seed ^ ((g * 2654435761) & 0xFFFFFFFF) ^ 0x511C0000) & 0xFFFFFFFF
    k1 = (((rep_abs * 2246822519) ^ (blk * 3266489917) ^ 0xB035A001)) & 0xFFFFFFFF

    oa, oc, _, _ = base.philox4x32_10_np(0, 0, 0, 0, k0, k1)
    offset = math.sqrt(0.1 * v0) * float(base.std_normal_single_np(oa, oc))
    j_idx = np.arange(1, 8, dtype=np.uint32)
    pa, pc, pd, pf = base.philox4x32_10_np(j_idx, 1, 0, 0, k0, k1)
    bg = base.std_normal_single_np(pa, pc)
    phi = base.u01_open_np(pf)
    width = (
        np.ones(7, dtype=np.float64)
        if scene_id == 5
        else base.draw_beta_15_25_np(j_idx, 3, 0, 0, k0, k1)
    )
    if scene_id == 0 or arm == 0:
        event = np.zeros(7, dtype=bool)
    elif arm == 1:
        event = np.arange(7) == 6
    else:
        event = base.u01_open_np(pd) < (0.02 if scene_id == 5 else 0.08)

    rho = np.array([0.20, 0.35, 0.70], dtype=np.float64)[b]
    if scene_id == 4:
        rho = rho + 0.19 * (base.erfc_approx(-h / math.sqrt(2.0)) - 1.0)
    vi = v * np.exp(0.55 * h - 0.5 * 0.55 * 0.55)
    p_m = 0.02 if scene_id == 5 else 0.03
    ii = np.arange(n, dtype=np.uint32)[:, None]
    jj = np.arange(7, dtype=np.uint32)[None, :]
    ea, ec, _, _ = base.philox4x32_10_np(ii, jj, 20, 0, k0, k1)
    eps = base.std_normal_single_np(ea, ec)
    if scene_id == 0:
        c_term = np.broadcast_to(bg[None, :], (n, 7))
    else:
        cd = np.abs(th[:, None] - phi[None, :])
        cd = np.minimum(cd, 1.0 - cd)
        hit = event[None, :] & (cd <= 0.5 * width[None, :])
        z_sh = (hit.astype(np.float64) - p_m) / math.sqrt(p_m * (1.0 - p_m))
        c_term = math.sqrt(0.2) * bg[None, :] + math.sqrt(0.8) * z_sh
    y_all = (
        (mu + offset)[:, None]
        + np.sqrt(vi * rho)[:, None] * c_term
        + np.sqrt(vi * (1.0 - rho))[:, None] * eps
    )
    clip = int(((y_all < base.LOG_L) | (y_all > base.LOG_U)).sum())
    y_all = np.clip(y_all, base.LOG_L, base.LOG_U)
    cal, ev = y_all[:, :6], y_all[:, 6]

    ka, _, _, _ = base.philox4x32_10_np(np.arange(n, dtype=np.uint32), 99, 30, 0, k0, k1)
    u_key = base.u01_open_np(ka) + np.arange(n, dtype=np.float64) * 1e-15

    rank = int(math.ceil(0.95 * (6 * n + 1))) - 1
    z_smy, m_smy, sd_smy = _eb_smyth_all(cal, lx, b)
    c_smy = float(np.sort(z_smy.ravel())[rank])
    q50_c = np.quantile(z_smy, 0.50, axis=0, method="linear")
    q25_c = np.quantile(z_smy, 0.25, axis=0, method="linear")
    cad_c = np.minimum(q50_c, q25_c + Z75)
    c_adapt = float(np.sort((z_smy - cad_c[None, :]).ravel())[rank])

    ze0 = (ev - m_smy) / sd_smy
    feats0 = compute_18_features_np(ze0, sd_smy, b)
    q25_e, q50_e = np.quantile(ze0, [0.25, 0.50], method="linear")
    cad_e = min(float(q50_e), float(q25_e) + Z75)
    fl0 = [ze0 > c_smy, (ze0 - cad_e) > c_adapt]
    null_hits = np.array([[int(fl0[m][b == bi].sum()) for bi in range(3)] for m in range(2)], dtype=np.int32)
    hflags = np.array([fl0[m][b == 2].astype(np.uint8) for m in range(2)], dtype=np.uint8)

    kt = r.k_table(n0, n1, n2)
    sorted_u = [np.sort(u_key[b == bi]) for bi in range(3)]
    feats_all = np.zeros((3, 27, r.NFEAT), dtype=np.float64)
    for ai, dose in enumerate(r.AMPS):
        for fi in range(9):
            for pat in range(3):
                cfg = fi * 3 + pat
                mask = np.zeros(n, dtype=bool)
                kb = [
                    0 if pat == 1 else int(kt[fi, 0]),
                    int(kt[fi, 1]) if pat == 0 else 0,
                    0 if pat == 2 else int(kt[fi, 2]),
                ]
                for bi in range(3):
                    if kb[bi] > 0:
                        cut = sorted_u[bi][kb[bi] - 1]
                        mask |= (b == bi) & (u_key <= cut)
                yd = np.where(mask, np.minimum(ev + dose, base.LOG_U), ev)
                ze = (yd - m_smy) / sd_smy
                feats_all[ai, cfg] = compute_18_features_np(ze, sd_smy, b)

    return dict(
        null_hits=null_hits,
        hflags=hflags,
        feats0=feats0,
        clip=np.array(clip, dtype=np.int32),
        feats_all=feats_all,
    )


def main() -> None:
    max_f0 = 0.0
    max_fa = 0.0
    checked = 0
    with r.session() as sess:
        for fn_name, fn in (("p35a_gen_cal", sess.fn_cal), ("p35a_eval_amp_feats", sess.fn_eval)):
            regs = _check(cu.cuFuncGetAttribute(cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_NUM_REGS, fn))
            sh = _check(cu.cuFuncGetAttribute(cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_SHARED_SIZE_BYTES, fn))
            loc = _check(cu.cuFuncGetAttribute(cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_LOCAL_SIZE_BYTES, fn))
            occ = _check(cu.cuOccupancyMaxActiveBlocksPerMultiprocessor(fn, 256, 0))
            print(f"[KERNEL] {fn_name:20s}: regs={regs} shared={sh}B local={loc}B occ={occ}blk/SM ({occ*256/1536*100:.1f}%)")
            if regs > 128:
                raise RuntimeError(f"{fn_name} exceeded 128 regs: {regs}")

        # 1. Strict CPU/GPU parity: 16 blocks (4 scenes x 2 sizes x 2 contexts) x 82 configs x 18 features
        for sc_name, sc_id in zip(r.SCENES, r.SCENE_IDS, strict=True):
            for size in r.SIZES:
                for g in (0, 7):
                    ent = base.make_entity_batch("id", g, 0, 2)
                    n0, n1 = int(ent["n0"]), int(ent["n1"])
                    params, bucket = r.pack_params(ent, n0 + n1 + size)
                    kt = r.k_table(n0, n1, size)
                    arm = 0 if sc_id == 0 else (1 if g == 0 else 2)
                    gpu = sess.run_cal(
                        params=params, bucket=bucket, kt=kt,
                        n0=n0, n1=n1, n2=size, scene_id=sc_id, arm=arm,
                        g=g, start=0, seed=TEST_SEED, v0=float(ent["v0"]),
                    )
                    cpu = cpu_block(ent, 0, 0, sc_id, arm, size, g, 0, TEST_SEED)
                    assert int(gpu["clip"][0, 0]) == int(cpu["clip"])
                    assert np.array_equal(gpu["null_hits"][0, 0], cpu["null_hits"])
                    assert np.array_equal(gpu["hflags"][0, 0], cpu["hflags"])
                    df0 = float(np.max(np.abs(gpu["feats0"][0, 0] - cpu["feats0"])))
                    max_f0 = max(max_f0, df0)
                    assert df0 <= 1e-11, f"feats0 mismatch {sc_name} s={size} g={g}: {df0}"
                    for ai, dose in enumerate(r.AMPS):
                        gf = sess.run_amp_feats(batch=2, n0=n0, n1=n1, n2=size, dose=dose)
                        dfa = float(np.max(np.abs(gf[0, 0] - cpu["feats_all"][ai])))
                        max_fa = max(max_fa, dfa)
                        assert dfa <= 1e-11, f"feats_all mismatch {sc_name} s={size} g={g} a={dose}: {dfa}"
                    checked += 1
        print(f"[PARITY] {checked}/16 blocks x 82 configs x 18 feats | max_f0={max_f0:.2e} max_fa={max_fa:.2e}")

        # 2. Byte-exact GPU-GPU determinism (batch=16 vs batch=32, and repeat launch) + TDR timing
        g = 7
        size = 23
        ent32 = base.make_entity_batch("id", g, 0, 32)
        n0, n1 = int(ent32["n0"]), int(ent32["n1"])
        p32, b32 = r.pack_params(ent32, n0 + n1 + size)
        kt = r.k_table(n0, n1, size)
        t0 = time.perf_counter()
        c32a = sess.run_cal(params=p32, bucket=b32, kt=kt, n0=n0, n1=n1, n2=size, scene_id=3, arm=2, g=g, start=0, seed=TEST_SEED, v0=float(ent32["v0"]))
        t_cal = time.perf_counter() - t0
        t1 = time.perf_counter()
        f32a = sess.run_amp_feats(batch=32, n0=n0, n1=n1, n2=size, dose=0.40)
        t_amp = time.perf_counter() - t1

        c32b = sess.run_cal(params=p32, bucket=b32, kt=kt, n0=n0, n1=n1, n2=size, scene_id=3, arm=2, g=g, start=0, seed=TEST_SEED, v0=float(ent32["v0"]))
        f32b = sess.run_amp_feats(batch=32, n0=n0, n1=n1, n2=size, dose=0.40)

        p16, b16 = r.pack_params(base.make_entity_batch("id", g, 0, 16), n0 + n1 + size)
        c16 = sess.run_cal(params=p16, bucket=b16, kt=kt, n0=n0, n1=n1, n2=size, scene_id=3, arm=2, g=g, start=0, seed=TEST_SEED, v0=float(ent32["v0"]))
        f16 = sess.run_amp_feats(batch=16, n0=n0, n1=n1, n2=size, dose=0.40)

        for k in ("null_hits", "hflags", "feats0", "clip"):
            assert c32a[k].tobytes() == c32b[k].tobytes(), f"repeat mismatch {k}"
            assert c32a[k][:16].tobytes() == c16[k].tobytes(), f"batch16/32 mismatch {k}"
        assert f32a.tobytes() == f32b.tobytes(), "repeat mismatch feats"
        assert f32a[:16].tobytes() == f16.tobytes(), "batch16/32 mismatch feats"
        print(f"[GPU-GPU] EXACT BYTE MATCH (repeat + b16 vs b32) | cal={t_cal:.3f}s amp={t_amp:.3f}s")
        assert t_cal < 1.0 and t_amp < 1.0, f"TDR safety margin exceeded: cal={t_cal:.3f}s amp={t_amp:.3f}s"


if __name__ == "__main__":
    main()
