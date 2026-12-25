"""Pure-NumPy CPU reference & strict pre-run verification suite for P3.4b."""

from __future__ import annotations

import math
import time

import experiment as base
import numpy as np
import run as r
from gpu_engine import _check, cu

TEST_SEED = 20349001
Z75 = 0.6744897501960817


def _eb_fit_all(
    cal: np.ndarray, x_logd: np.ndarray, bucket: np.ndarray, mode: int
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
        if mode == 1:
            v = vg
        else:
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
    k1 = (((rep_abs * 2246822519) ^ (blk * 3266489917) ^ 0xB034B001)) & 0xFFFFFFFF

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
    z_grp, m_grp, sd_grp = _eb_fit_all(cal, lx, b, 1)
    c_grp = float(np.sort(z_grp.ravel())[rank])
    q_grp = m_grp + c_grp * sd_grp

    z_smy, m_smy, sd_smy = _eb_fit_all(cal, lx, b, 4)
    c_smy = float(np.sort(z_smy.ravel())[rank])
    q50_c = np.quantile(z_smy, 0.50, axis=0, method="linear")
    q25_c = np.quantile(z_smy, 0.25, axis=0, method="linear")
    cad_c = np.minimum(q50_c, q25_c + Z75)
    c_med = float(np.sort((z_smy - q50_c[None, :]).ravel())[rank])
    c_adapt = float(np.sort((z_smy - cad_c[None, :]).ravel())[rank])
    z_bm = z_smy.copy()
    mb0 = np.quantile(z_smy[b == 0], 0.50, axis=0, method="linear")
    for bi in range(3):
        bm = b == bi
        z_bm[bm] -= np.quantile(z_smy[bm], 0.50, axis=0, method="linear")[None, :]
    c_bmed = float(np.sort(z_bm.ravel())[rank])
    c_lowmed = float(np.sort((z_smy - mb0[None, :]).ravel())[rank])

    def eval_feats(ze: np.ndarray) -> np.ndarray:
        q25 = float(np.quantile(ze, 0.25, method="linear"))
        q50 = float(np.quantile(ze, 0.50, method="linear"))
        m0 = float(np.quantile(ze[b == 0], 0.50, method="linear"))
        m2 = float(np.quantile(ze[b == 2], 0.50, method="linear"))
        return np.array(
            [
                q50,
                m0,
                m2,
                float((ze[b == 0] > 2.0).mean()),
                float((ze[b == 2] > 2.0).mean()),
                m2 - m0,
                min(q50, q25 + Z75),
            ],
            dtype=np.float64,
        )

    def eval_flags(yd: np.ndarray, ze: np.ndarray) -> list[np.ndarray]:
        q25 = float(np.quantile(ze, 0.25, method="linear"))
        q50 = float(np.quantile(ze, 0.50, method="linear"))
        cad = min(q50, q25 + Z75)
        mb = [float(np.quantile(ze[b == bi], 0.50, method="linear")) for bi in range(3)]
        return [
            yd > q_grp,
            ze > c_smy,
            (ze - q50) > c_med,
            (ze - np.array(mb)[b]) > c_bmed,
            (ze - mb[0]) > c_lowmed,
            (ze - cad) > c_adapt,
        ]

    # Null (0%)
    ze0 = (ev - m_smy) / sd_smy
    bf0 = eval_feats(ze0)
    fl0 = eval_flags(ev, ze0)
    null_hits = np.array([[int(fl0[m][b == bi].sum()) for bi in range(3)] for m in range(6)], dtype=np.int32)
    hflags = np.array([fl0[m][b == 2].astype(np.uint8) for m in range(6)], dtype=np.uint8)

    # All 81 positive drift configs
    kt = r.k_table(n0, n1, n2)
    sorted_u = [np.sort(u_key[b == bi]) for bi in range(3)]
    ds_all = np.zeros((3, 27, 6, 3, 3), dtype=np.float64)
    bf_all = np.zeros((3, 27, 7), dtype=np.float64)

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
                bf_all[ai, cfg] = eval_feats(ze)
                fls = eval_flags(yd, ze)
                sc_grp = yd - q_grp
                for bi in range(3):
                    bm = b == bi
                    dm_b = mask[bm]
                    cl_b = ~dm_b
                    if kb[bi] > 0:
                        sg_p = sc_grp[bm][dm_b][:, None]
                        sg_n = sc_grp[bm][cl_b][None, :]
                        auc_grp = float(((sg_p > sg_n) + 0.5 * (sg_p == sg_n)).mean())
                        zs_p = ze[bm][dm_b][:, None]
                        zs_n = ze[bm][cl_b][None, :]
                        auc_smy = float(((zs_p > zs_n) + 0.5 * (zs_p == zs_n)).mean())
                    else:
                        auc_grp = 0.0
                        auc_smy = 0.0
                    for m in range(6):
                        fb = fls[m][bm]
                        ds_all[ai, cfg, m, bi, 0] = float(fb[dm_b].mean()) if dm_b.any() else 0.0
                        ds_all[ai, cfg, m, bi, 1] = float(fb[cl_b].mean()) if cl_b.any() else 0.0
                        ds_all[ai, cfg, m, bi, 2] = auc_grp if m == 0 else auc_smy

    return dict(
        null_hits=null_hits,
        hflags=hflags,
        bfeat0=bf0,
        clip=np.array(clip, dtype=np.int32),
        ds_all=ds_all,
        bf_all=bf_all,
    )


def main() -> None:
    max_ds = 0.0
    max_bf = 0.0
    checked = 0
    with r.session() as sess:
        # Static register & occupancy report
        _check(cu.cuInit(0))
        dev = _check(cu.cuDeviceGet(0))
        max_thr = int(_check(cu.cuDeviceGetAttribute(cu.CUdevice_attribute.CU_DEVICE_ATTRIBUTE_MAX_THREADS_PER_MULTIPROCESSOR, dev)))
        for name, fn in (("p34b_gen_cal", sess.fn_cal), ("p34b_eval_amp", sess.fn_eval)):
            regs = int(_check(cu.cuFuncGetAttribute(cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_NUM_REGS, fn)))
            loc = int(_check(cu.cuFuncGetAttribute(cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_LOCAL_SIZE_BYTES, fn)))
            sm = int(_check(cu.cuFuncGetAttribute(cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_SHARED_SIZE_BYTES, fn)))
            occ = int(_check(cu.cuOccupancyMaxActiveBlocksPerMultiprocessor(fn, 256, 0)))
            print(f"[PROFILE] {name:14s} regs={regs:3d} local={loc:3d}B smem={sm:5d}B occ={occ} blk/SM ({occ*256*100/max_thr:.1f}%)")

        # 1. Exact CPU vs GPU parity across all 4 scenes x 2 sizes (all 82 drift configs!)
        for sc_name, sc_id in zip(r.SCENES, r.SCENE_IDS, strict=True):
            for size in r.SIZES:
                g = 0 if size == 13 else 4
                ent = base.make_entity_batch("id", g, 0, 1)
                n0, n1 = int(ent["n0"]), int(ent["n1"])
                params, bucket = r.pack_params(ent, n0 + n1 + size)
                kt = r.k_table(n0, n1, size)
                arm = 0 if sc_name == "none" else 2
                cal = sess.run_cal(
                    params=params, bucket=bucket, kt=kt,
                    n0=n0, n1=n1, n2=size, scene_id=sc_id,
                    arm=arm, g=g, start=0, seed=TEST_SEED, v0=float(ent["v0"]),
                )
                ds_g = []
                bf_g = []
                for dose in r.AMPS:
                    d, b = sess.run_amp(batch=1, n0=n0, n1=n1, n2=size, dose=dose)
                    ds_g.append(d)
                    bf_g.append(b)
                for blk in (0, 29):
                    ref = cpu_block(ent, 0, blk, sc_id, arm, size, g, 0, TEST_SEED)
                    np.testing.assert_array_equal(cal["null_hits"][0, blk], ref["null_hits"])
                    np.testing.assert_array_equal(cal["hflags"][0, blk], ref["hflags"])
                    np.testing.assert_array_equal(cal["clip"][0, blk], ref["clip"])
                    d_bf0 = float(np.max(np.abs(cal["bfeat0"][0, blk] - ref["bfeat0"])))
                    max_bf = max(max_bf, d_bf0)
                    assert d_bf0 <= 1e-11
                    for ai in range(3):
                        d_ds = float(np.max(np.abs(ds_g[ai][0, blk] - ref["ds_all"][ai])))
                        d_bf = float(np.max(np.abs(bf_g[ai][0, blk] - ref["bf_all"][ai])))
                        max_ds = max(max_ds, d_ds)
                        max_bf = max(max_bf, d_bf)
                        assert d_ds <= 1e-11, f"{sc_name} s={size} ai={ai} ds={d_ds}"
                        assert d_bf <= 1e-11, f"{sc_name} s={size} ai={ai} bf={d_bf}"
                    checked += 1
        print(f"[PASS] CPU/GPU parity: {checked}/16 blocks x 82 configs exact | max_ds={max_ds:.2e} max_bf={max_bf:.2e}")

        # 2. Byte-level GPU-GPU parity (.tobytes()): batch=16 vs batch=32 & repeat run
        ent32 = base.make_entity_batch("id", 4, 0, 32)
        n0, n1 = int(ent32["n0"]), int(ent32["n1"])
        p32, b32 = r.pack_params(ent32, n0 + n1 + 23)
        kt = r.k_table(n0, n1, 23)
        t0 = time.perf_counter()
        c32_1 = sess.run_cal(params=p32, bucket=b32, kt=kt, n0=n0, n1=n1, n2=23, scene_id=4, arm=2, g=4, start=0, seed=TEST_SEED, v0=float(ent32["v0"]))
        dt_cal = time.perf_counter() - t0
        t1 = time.perf_counter()
        ds32_1, bf32_1 = sess.run_amp(batch=32, n0=n0, n1=n1, n2=23, dose=0.40)
        dt_amp = time.perf_counter() - t1

        # Repeat launch (INV-04 byte-level)
        c32_2 = sess.run_cal(params=p32, bucket=b32, kt=kt, n0=n0, n1=n1, n2=23, scene_id=4, arm=2, g=4, start=0, seed=TEST_SEED, v0=float(ent32["v0"]))
        ds32_2, bf32_2 = sess.run_amp(batch=32, n0=n0, n1=n1, n2=23, dose=0.40)
        for k in c32_1:
            assert c32_1[k].tobytes() == c32_2[k].tobytes(), f"Repeat byte mismatch {k}"
        assert ds32_1.tobytes() == ds32_2.tobytes()
        assert bf32_1.tobytes() == bf32_2.tobytes()

        # Batch=16 x 2 vs batch=32 (INV-04 byte-level)
        c16_a = sess.run_cal(params=p32[:16], bucket=b32, kt=kt, n0=n0, n1=n1, n2=23, scene_id=4, arm=2, g=4, start=0, seed=TEST_SEED, v0=float(ent32["v0"]))
        ds16_a, bf16_a = sess.run_amp(batch=16, n0=n0, n1=n1, n2=23, dose=0.40)
        c16_b = sess.run_cal(params=p32[16:], bucket=b32, kt=kt, n0=n0, n1=n1, n2=23, scene_id=4, arm=2, g=4, start=16, seed=TEST_SEED, v0=float(ent32["v0"]))
        ds16_b, bf16_b = sess.run_amp(batch=16, n0=n0, n1=n1, n2=23, dose=0.40)
        for k in c32_1:
            assert np.concatenate([c16_a[k], c16_b[k]], axis=0).tobytes() == c32_1[k].tobytes(), f"Cross-batch byte mismatch {k}"
        assert np.concatenate([ds16_a, ds16_b], axis=0).tobytes() == ds32_1.tobytes()
        assert np.concatenate([bf16_a, bf16_b], axis=0).tobytes() == bf32_1.tobytes()

        used, tot = sess.record_vram()
        print(
            f"[PASS] GPU-GPU .tobytes() EXACT BYTE MATCH (repeat & b16 vs b32) | "
            f"T02 b32: cal={dt_cal:.3f}s amp={dt_amp:.3f}s | VRAM={used/1e6:.1f}/{tot/1e6:.1f} MB"
        )
        if dt_cal >= 1.2 or dt_amp >= 1.2:
            raise RuntimeError(f"Launch too close to WDDM TDR: cal={dt_cal:.3f}s amp={dt_amp:.3f}s")


if __name__ == "__main__":
    main()
