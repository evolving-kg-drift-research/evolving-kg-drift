"""Dev diagnostic arms. No evaluation data are passed to fit()."""

from __future__ import annotations
import sys
from hashlib import sha256
import numpy as np
from source import PLAN, require

sys.path.insert(0, "research_notes/M2-B5-20261213/measurement/step3")
from methods import fit_eb_log_calibration  # noqa: E402

EPS = PLAN["epsilon"]


def lto(
    cal: np.ndarray, b: np.ndarray, peers: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Exact left quantiles. Second arm gives equal total mass to each bucket."""
    ids = np.flatnonzero(peers)
    require(len(ids) > 50, "support")
    ref = cal[:, ids].T.flatten()
    owners = np.repeat(ids, 6)
    order = np.argsort(ref)
    ref = ref[order]
    owners = owners[order]
    buckets = b[owners]
    ans = np.empty((2, len(ids)))
    for k in np.unique(buckets):
        sel = np.flatnonzero(b[ids] == k)
        counts = np.bincount(buckets)
        counts[k] -= 6
        require(counts[k] > 0, "empty stratum")
        # Integer weights avoid changing the decision at an exact 95% boundary.
        scale = np.lcm.reduce(counts[counts > 0])
        for j, w in enumerate((np.ones(len(ref), dtype=int), scale // counts[buckets])):
            if j and len(np.unique(buckets)) == 1:
                ans[j, sel] = ans[0, sel]
                continue
            cw = w.cumsum()
            mass = int(w[buckets == k][0])
            rank = (95 * (cw[-1] - 6 * mass) + 99) // 100
            # Binary search after subtracting the held ID's cumulative weight.
            positions = np.argsort(owners, kind="stable").reshape(len(ids), 6)[sel]
            lo = np.zeros(len(sel), dtype=int)
            hi = np.full_like(lo, len(ref) - 1)
            while (lo < hi).any():
                mid = (lo + hi) // 2
                passed = cw[mid] - mass * (positions <= mid[:, None]).sum(1) >= rank
                hi = np.where(passed, mid, hi)
                lo = np.where(passed, lo, mid + 1)
            ans[j, sel] = ref[lo]
    return ans[0], ans[1]


def qr(y: np.ndarray, d: np.ndarray, b: np.ndarray) -> np.ndarray:
    x = np.log1p(d)
    X = np.column_stack(
        (
            np.ones(len(x)),
            x,
            np.maximum(x - np.log(4), 0),
            np.maximum(x - np.log(7), 0),
            b == 1,
            b == 2,
        )
    )
    folds = np.empty(len(d), dtype=int)
    for k in range(3):
        ix = np.flatnonzero(b == k)
        keys = [sha256(f"B22-qr-{i}".encode()).hexdigest() for i in ix]
        folds[ix[np.argsort(keys)]] = np.arange(len(ix)) % 5
    pred = np.empty(len(d))
    for fold in range(5):
        keep = folds != fold
        require(int(keep.sum()) >= 50, "QR support")
        a = X[keep]
        z = y[keep]
        beta = np.zeros(6)
        beta[0] = np.quantile(z, 0.95)
        penalty = np.diag([0] + [0.001] * 5)

        def loss(v: np.ndarray) -> float:
            r = z - (a @ v)[:, None]
            return float(
                (0.95 * r + 0.01 * np.logaddexp(0, -r / 0.01)).mean()
                + 0.5 * v @ penalty @ v
            )

        for _ in range(60):
            r = (z - (a @ beta)[:, None]) / 0.01
            p = 1 / (1 + np.exp(np.clip(r, -700, 700)))
            grad = a.T @ (p - 0.95).mean(1) / len(a) + penalty @ beta
            if np.max(abs(grad)) < 1e-8:
                break
            H = a.T @ (((p * (1 - p)).mean(1) / 0.01)[:, None] * a) / len(a) + penalty
            step = np.linalg.solve(H, grad)
            rate = 1.0
            while loss(beta - rate * step) > loss(beta) - 1e-4 * rate * (grad @ step):
                rate *= 0.5
                require(rate > 1e-12, "QR line search")
            beta -= rate * step
        else:
            raise ValueError("QR convergence")
        pred[~keep] = X[~keep] @ beta
    return pred


def fit(cal: np.ndarray, d: np.ndarray) -> dict[str, np.ndarray]:
    require(
        cal.shape == (6, len(d)) and np.isfinite(cal).all() and (cal >= 0).all(), "cal"
    )
    b = np.digitize(d, [3, 6])
    require(tuple(np.bincount(b)) in ((250, 33, 13), (516, 60, 23)), "Dev population")
    qs = {m: np.empty(len(d)) for m in PLAN["arms"]}
    for group in np.unique(b > 0) if len(d) == 599 else [None]:
        mask = (b > 0) == group if group is not None else np.ones_like(b, dtype=bool)
        qs["B1"][mask], qs["equal_mass"][mask] = lto(cal, b, mask)
    y = np.log(cal.T + EPS)
    qs["QR"] = np.exp(qr(y, d, b)) - EPS
    for k in (-1, 0, 1, 2):
        ix = b >= 0 if k < 0 else b == k
        model = fit_eb_log_calibration(
            y[ix], np.log1p(d[ix]), var_mode="pooled", quantile_mode="loo_empirical"
        )
        qs["EB" if k == -1 else "EB_group"][ix] = np.exp(model["q95_log"]) - EPS
    require(
        all(np.isfinite(v).all() and (v >= 0).all() for v in qs.values()), "quantiles"
    )
    return qs
