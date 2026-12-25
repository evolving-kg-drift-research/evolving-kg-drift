"""NumPy audit of generation, leave-pair-out calibration, ranking and flags."""

from __future__ import annotations

import math
from typing import Any

import experiment as e
import numpy as np
import run


def smyth(
    y: np.ndarray, x: np.ndarray, b: np.ndarray
) -> tuple[np.ndarray, np.ndarray, int]:
    def fit(cal: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        k = cal.shape[1]
        u = cal.mean(axis=1)
        trend = np.polyval(np.polyfit(x, u, 1), x)
        s = cal.var(axis=1, ddof=1)
        vg = np.array([s[b == j].mean() for j in range(3)])[b]
        ratio = s / np.maximum(vg, 1e-15)
        logs = np.log(ratio[ratio > 1e-15])
        d = e.solve_smyth_d0_py(float(logs.var(ddof=1)) - e.trigamma_py((k - 1) / 2))
        v = vg if math.isinf(d) else (vg * d + s * (k - 1)) / (d + k - 1)
        v = np.maximum(v, 1e-12)
        tau = max(0.0, ((u - trend) ** 2).sum() / (len(x) - 2) - v.mean() / k)
        w = tau / (tau + v / k)
        return trend + w * (u - trend), np.sqrt(v * (1 + w / k))

    z = np.empty_like(y)
    for j in range(6):
        mu, sd = fit(np.delete(y, j, axis=1))
        z[:, j] = (y[:, j] - mu) / sd
    q = np.where((z > 2).mean(axis=0) > 0.20, 0.25, 1.0)
    order = z.ravel().argsort()
    zsort = z.ravel()[order]
    cum = np.broadcast_to(q, z.shape).ravel()[order].cumsum()
    crit = zsort[np.searchsorted(cum, 0.95 * (1 + cum[-1]))]
    mu, sd = fit(y)
    plain = mu + sd * zsort[math.ceil(0.95 * (len(zsort) + 1)) - 1]
    np.testing.assert_allclose(plain, e.cpu_eb_predict(y, x, b, 4), rtol=0, atol=1e-11)
    return plain, mu + sd * crit, int((q < 1).sum())


def cpu(
    ent: dict[str, Any],
    n2: int,
    scene: int,
    arm: int,
    g: int,
    rep: int,
    blk: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    n = ent["n0"] + ent["n1"] + n2
    x, b, mu, v, h, theta = [
        ent[key][0, :n]
        for key in ("x_logd", "bucket", "mu_base", "v_base", "h_arr", "theta_arr")
    ]
    k0 = (seed ^ (g * 2654435761) ^ 0x511C0000) & 0xFFFFFFFF
    k1 = ((rep * 2246822519) ^ (blk * 3266489917) ^ 0xB031C001) & 0xFFFFFFFF
    a, c, d, _ = e.philox4x32_10_np(0, 0, 0, 0, k0, k1)
    offset = math.sqrt(0.1 * ent["v0"]) * float(e.std_normal_single_np(a, c))
    j = np.arange(1, 8, dtype=np.uint32)
    a, c, d2, f = e.philox4x32_10_np(j, 1, 0, 0, k0, k1)
    bg = e.std_normal_single_np(a, c)
    ev = e.u01_open_np(d2) < (0.02 if scene == 5 else 0.08)
    if arm != 4:
        ev[:] = False
        ev[-1] = bool(arm % 2)
        if arm >= 2:
            ev[int(6 * float(e.u01_open_np(d)))] = True
    p = 0.02 if scene == 5 else 0.03
    hit = np.broadcast_to(ev, (n, 7)).copy()
    if scene != 5:
        dist = np.abs(theta[:, None] - e.u01_open_np(f))
        hit &= np.minimum(dist, 1 - dist) <= 0.5 * e.draw_beta_15_25_np(
            j, 3, 0, 0, k0, k1
        )
    rho = np.array([0.2, 0.35, 0.7])[b]
    if scene == 4:
        rho += 0.19 * np.array([math.erf(t / math.sqrt(2)) for t in h])
    v = v * np.exp(0.55 * h - 0.55**2 / 2)
    a, c, _, _ = e.philox4x32_10_np(
        np.arange(n, dtype=np.uint32)[:, None], j - 1, 20, 0, k0, k1
    )
    y = (
        (mu + offset)[:, None]
        + np.sqrt(v * rho)[:, None]
        * (math.sqrt(0.2) * bg + math.sqrt(0.8) * (hit - p) / math.sqrt(p * (1 - p)))
        + np.sqrt(v * (1 - rho))[:, None] * e.std_normal_single_np(a, c)
    )
    clipped = int(((y < e.LOG_L) | (y > e.LOG_U)).sum())
    y = np.clip(y, e.LOG_L, e.LOG_U)
    cal = y[:, :6]
    plain, weighted, reduced = smyth(cal, x, b)
    stats = []
    flags = []
    for q in (e.cpu_eb_predict(cal, x, b, 1), plain, weighted):
        scores = (
            np.minimum(e.LOG_U, y[:, 6, None] + np.array([0, 0.25, 0.40])) - q[:, None]
        )
        flags.append(scores[b == 2, 0] > 0)
        for i in range(3):
            sg = scores[b == i]
            stats.extend((sg > 0).sum(axis=0))
            dif = sg[:, None, 1:] - sg[None, :, 0, None]
            stats.extend(((dif > 0) + 0.5 * (dif == 0)).mean(axis=(0, 1)))
    return np.array([*stats, reduced, clipped]), np.array(flags)


def test() -> None:
    seed = 991431
    with run.session() as gpu:
        for scene in (3, 4, 5):
            g = scene + 1 if scene != 4 else 0
            ent = run.entities(g, 3, 2, seed)
            for n2 in run.SIZES:
                arms = []
                for arm in range(5):
                    a, f = run.launch(gpu, ent, n2, scene, arm, g, 3, seed)
                    arms.append(a)
                    for blk in (0, 37):
                        b, h = cpu(ent, n2, scene, arm, g, 3, blk, seed)
                        np.testing.assert_array_equal(a[0, blk], b)
                        np.testing.assert_array_equal(f[0, blk], h)
                    no = a[:, :, 45] == 0
                    np.testing.assert_array_equal(a[no, 15:30], a[no, 30:45])
                for i in (0, 2):
                    np.testing.assert_array_equal(
                        arms[i][:, :, 45], arms[i + 1][:, :, 45]
                    )
        print(
            "PASS 60 CPU/GPU blocks, all methods, null/positive counts, AUROC, weights and hub flags"
        )


if __name__ == "__main__":
    test()
