"""Pure-NumPy CPU reference & GPU parity test suite for P3.3."""

from __future__ import annotations

import math
import time

import experiment as base
import numpy as np
import run as r

TEST_SEED = 20330001


def _eb_fit_all(
    cal: np.ndarray, x_logd: np.ndarray, bucket: np.ndarray, mode: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (loo_z [n, 6], full_m [n], full_sd [n]) matching CUDA fit_eb_pass."""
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
    k1 = (((rep_abs * 2246822519) ^ (blk * 3266489917) ^ 0xB031C001)) & 0xFFFFFFFF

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
    if arm == 0:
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
    cd = np.abs(th[:, None] - phi[None, :])
    cd = np.minimum(cd, 1.0 - cd)
    hit = event[None, :] & (cd <= 0.5 * width[None, :])
    z_sh = (hit.astype(np.float64) - p_m) / math.sqrt(p_m * (1.0 - p_m))
    y_all = (
        (mu + offset)[:, None]
        + np.sqrt(vi * rho)[:, None] * (math.sqrt(0.2) * bg[None, :] + math.sqrt(0.8) * z_sh)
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
    z_med_cal = z_smy - np.median(z_smy, axis=0, keepdims=True)
    c_med = float(np.sort(z_med_cal.ravel())[rank])
    z_bmed_cal = z_smy.copy()
    for bi in range(3):
        bm = b == bi
        z_bmed_cal[bm] -= np.median(z_smy[bm], axis=0, keepdims=True)
    c_bmed = float(np.sort(z_bmed_cal.ravel())[rank])

    k_mat = r.drift_counts(n0, n1, n2)
    null_hits = np.zeros((4, 3), dtype=np.int32)
    hflags = np.zeros((4, n2), dtype=np.uint8)
    dstats = np.zeros((4, 4, 3, 3), dtype=np.float64)
    bfeat = np.zeros((5, 6), dtype=np.float64)

    for d_idx in range(5):
        mask = np.zeros(n, dtype=bool)
        for bi in range(3):
            kb = int(k_mat[d_idx, bi])
            if kb > 0:
                ix = np.flatnonzero(b == bi)
                sel = ix[np.argsort(u_key[ix])[:kb]]
                mask[sel] = True
        yd = np.where(mask, np.minimum(ev + 0.40, base.LOG_U), ev)
        ze = (yd - m_smy) / sd_smy
        m_all = float(np.median(ze))
        mb = [float(np.median(ze[b == bi])) for bi in range(3)]
        bfeat[d_idx] = [
            m_all,
            mb[0],
            mb[2],
            float((ze[b == 0] > 2.0).mean()),
            float((ze[b == 2] > 2.0).mean()),
            mb[2] - mb[0],
        ]
        scores_all = [
            yd - q_grp,
            ze - c_smy,
            (ze - m_all) - c_med,
            (ze - np.array(mb)[b]) - c_bmed,
        ]
        flags_all = [s > 0.0 for s in scores_all]
        for meth in range(4):
            fl = flags_all[meth]
            sc = scores_all[meth]
            if d_idx == 0:
                for bi in range(3):
                    null_hits[meth, bi] = int(fl[b == bi].sum())
                hflags[meth] = fl[b == 2].astype(np.uint8)
            else:
                for bi in range(3):
                    bm = b == bi
                    dm_b = mask[bm]
                    cl_b = ~dm_b
                    fl_b = fl[bm]
                    sc_b = sc[bm]
                    tpr = float(fl_b[dm_b].mean()) if dm_b.any() else 0.0
                    fpr = float(fl_b[cl_b].mean()) if cl_b.any() else 0.0
                    if dm_b.any() and cl_b.any():
                        sdm = sc_b[dm_b][:, None]
                        scl = sc_b[cl_b][None, :]
                        auc = float(((sdm > scl) + 0.5 * (sdm == scl)).mean())
                    else:
                        auc = 0.0
                    dstats[d_idx - 1, meth, bi] = [tpr, fpr, auc]

    return dict(
        null_hits=null_hits,
        hflags=hflags,
        drift_stats=dstats,
        block_feat=bfeat,
        clip=np.array(clip, dtype=np.int32),
    )


def main() -> None:
    checked = 0
    max_ds = 0.0
    max_bf = 0.0
    with r.session() as sess:
        for sc_name, sc_id in zip(r.SCENES, r.SCENE_IDS, strict=True):
            for size in r.SIZES:
                for g in (0, 4):
                    ent = base.make_entity_batch("id", g, 0, 1)
                    n0, n1 = int(ent["n0"]), int(ent["n1"])
                    params, bucket = r.pack_params(ent, n0 + n1 + size)
                    k_d = r.drift_counts(n0, n1, size)
                    for arm_i in range(len(r.ARMS)):
                        res = sess.launch(
                            params=params,
                            bucket=bucket,
                            k_drift=k_d,
                            n0=n0,
                            n1=n1,
                            n2=size,
                            scene_id=sc_id,
                            arm=arm_i,
                            g=g,
                            start=0,
                            seed=TEST_SEED,
                            v0=float(ent["v0"]),
                        )
                        for blk in (0, 23):
                            ref = cpu_block(
                                ent, 0, blk, sc_id, arm_i, size, g, 0, TEST_SEED
                            )
                            np.testing.assert_array_equal(
                                res["null_hits"][0, blk], ref["null_hits"]
                            )
                            np.testing.assert_array_equal(
                                res["hflags"][0, blk], ref["hflags"]
                            )
                            np.testing.assert_array_equal(
                                res["clip"][0, blk], ref["clip"]
                            )
                            d_ds = float(
                                np.max(np.abs(res["drift_stats"][0, blk] - ref["drift_stats"]))
                            )
                            d_bf = float(
                                np.max(np.abs(res["block_feat"][0, blk] - ref["block_feat"]))
                            )
                            max_ds = max(max_ds, d_ds)
                            max_bf = max(max_bf, d_bf)
                            assert d_ds <= 1e-11, f"drift_stats mismatch {d_ds}"
                            assert d_bf <= 1e-11, f"block_feat mismatch {d_bf}"
                            checked += 1
        # TDR timing & VRAM check with full production BATCH=16 on T02 size=23
        ent16 = base.make_entity_batch("id", 4, 0, r.BATCH)
        n0, n1 = int(ent16["n0"]), int(ent16["n1"])
        params, bucket = r.pack_params(ent16, n0 + n1 + 23)
        k_d = r.drift_counts(n0, n1, 23)
        t0 = time.perf_counter()
        out1 = sess.launch(
            params=params, bucket=bucket, k_drift=k_d,
            n0=n0, n1=n1, n2=23, scene_id=4, arm=2, g=4,
            start=0, seed=TEST_SEED, v0=float(ent16["v0"]),
        )
        dt = time.perf_counter() - t0
        out2 = sess.launch(
            params=params, bucket=bucket, k_drift=k_d,
            n0=n0, n1=n1, n2=23, scene_id=4, arm=2, g=4,
            start=0, seed=TEST_SEED, v0=float(ent16["v0"]),
        )
        for k in out1:
            np.testing.assert_array_equal(out1[k], out2[k])
        used, tot = sess.record_vram()
    print(
        f"[PASS] P3.3 CPU/GPU parity: {checked}/72 blocks exact | "
        f"max_ds={max_ds:.2e} max_bf={max_bf:.2e} | "
        f"launch(BATCH={r.BATCH}, T02, 23)={dt:.3f}s | "
        f"VRAM={used/1e6:.1f}/{tot/1e6:.1f} MB"
    )
    if dt >= 1.5:
        raise RuntimeError(f"Launch too close to WDDM TDR: {dt:.3f}s")


if __name__ == "__main__":
    main()
