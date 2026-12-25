"""Synthetic ROLE48 experiments, no KG input. Run from repository root."""

from __future__ import annotations

import csv
import json
import platform
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from itertools import product
from pathlib import Path

import numpy as np

D = Path("research_notes/M2-HIER48-20261220")
Q = Path("research_notes/M2-QRVAR-20261220")
DATA = Path("research_notes/M2-ROLE48-deep-20261220/mechanisms.csv")
OUT = Path("reports/figures_c/hier48_20261220")
sys.path.insert(0, str(Q))
import simulate as old  # noqa: E402

SEED = 202612204819
N = np.repeat([[250, 33, 13], [516, 60, 23]], 4, axis=0)
METHODS = ["QR", "EB", "EB_var", "H0", "Hpair", "Hfull"]
GRID = list(
    product([1.0, 0.85, 0.70, 0.60], [0.0, 0.10, 0.20, 0.35], ["normal", "t4", "skew"])
)
CASES = (
    [(x, r, f, 0.1, 12) for x, r, f in GRID]
    + [
        (None, r, f, 0.1, 24)
        for r, f in product([0.0, 0.10, 0.20, 0.35], ["normal", "t4", "skew"])
    ]
    + [(None, 0.2, "normal", 0.0, 24)]
)
FILES = [
    D / "study.py",
    D / "design.md",
    Q / "simulate.py",
    old.SRC / "models.py",
    old.SRC / "plan.json",
    old.STEP / "methods.py",
    Path("configs/protocol_v1.yaml"),
    Path("research_notes/M2-B5-20261213/D6-D10.md"),
    DATA,
]
JOBS = [(s, r) for s, c in enumerate(CASES) for r in range(c[-1])]
L, U = np.log([1e-6, 2 + 1e-6])


def profiles() -> np.ndarray:
    if (
        old.digest(DATA)
        != "514a3ee680f0a13c918532f94d20957ce32d4b31f7a11ea54cb784e44dad5d64"
    ):
        raise ValueError("ROLE48 profile changed")
    with DATA.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    keys = list(product(["T01", "T02"], ["degree", "random"], ["A", "B"], "012"))
    if [(x["snapshot"], x["family"], x["replica"], x["bucket"]) for x in rows] != keys:
        raise ValueError("profile order")
    z = np.array(
        [
            [float(x[k]) for k in ["within_log_var", "variance_ratio", "weight_mean"]]
            for x in rows
        ]
    )
    return z.reshape(4, 2, 3, 3).mean(1)


PROFILE = profiles()


def generate(
    s: int, r: int, g: int, pilot: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    ratio, rho, f, alpha, _ = CASES[s]
    rng = np.random.default_rng([SEED, s, r, g, pilot])
    b = np.repeat(np.arange(3), N[g])
    d = np.concatenate(
        [rng.integers(a, c, n) for a, c, n in zip([1, 3, 6], [3, 6, 21], N[g])]
    )
    p = PROFILE[g // 2]
    v = p[0, 0] * (
        p[:, 1] if ratio is None else np.array([1.0, (1 + ratio) / 2, ratio])
    )
    w = p[0, 2]
    tau = np.average(p[:, 0], weights=N[g]) * w / (6 * (1 - w))
    c = rho * v.min()
    a = alpha * v[0]
    k = 6 if pilot else 7
    mu = -3 + 0.15 * np.log1p(d) + np.sqrt(tau) * rng.normal(size=len(d))
    size = (48, len(d), k)
    if f == "normal":
        e = rng.normal(size=size)
    elif f == "t4":
        e = rng.standard_t(4, size) / np.sqrt(2)
    else:
        e = (rng.chisquare(4, size) - 4) / np.sqrt(8)
    y = (
        mu[None, :, None]
        + np.sqrt(a) * rng.normal(size=(48, 1, 1))
        + np.sqrt(c) * rng.normal(size=(48, 1, k))
        + np.sqrt(v[b] - c)[None, :, None] * e
    )
    return np.clip(y, L, U), d, b, np.r_[a, c, tau, v]


def estimate(
    y: np.ndarray, d: np.ndarray, b: np.ndarray
) -> tuple[np.ndarray, np.ndarray, float, float, float]:
    # Moment estimates from the independent pilot only.
    k = y.shape[2]
    gm = y.mean(1)
    within = gm.var(1, ddof=1).mean()
    total = y.var(2, ddof=1).mean(0)
    c = max(0.0, (within - total.mean() / len(d)) / (1 - 1 / len(d)))
    a = max(0.0, gm.mean(1).var(ddof=1) - within / k)
    v = np.maximum(np.bincount(b, weights=total) / np.bincount(b) - c, 1e-10)
    x = np.column_stack([np.ones(len(d)), np.log1p(d)])
    means = y.mean((0, 2))
    beta = np.linalg.lstsq(x, means, rcond=None)[0]
    tau = max(1e-10, (means - x @ beta).var(ddof=2) - v[b].mean() / (k * len(y)))
    return beta, v, tau, a, c


def posterior(
    avg: np.ndarray,
    k: int,
    trend: np.ndarray,
    v: np.ndarray,
    tau: float,
    a: float,
    c: float,
) -> tuple[np.ndarray, np.ndarray]:
    # Integrate the block intercept and the mean of k pair shocks.
    h = a + c / k
    w = tau / (tau + v / k)
    pr = 1 / (tau + v / k)
    post = h / (1 + h * pr.sum())
    z = ((avg - trend) * pr).sum(-1, keepdims=True) * post
    f = a / h if h else 0.0
    mean = trend + w * (avg - trend) + (f - w) * z
    var = v + c + w * v / k + a * (1 - f) + (f - w) ** 2 * post
    return mean, np.sqrt(var)


def hierarchical(
    pilot: np.ndarray, pd: np.ndarray, b: np.ndarray, cal: np.ndarray, d: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    beta, v, tau, a, c = estimate(pilot, pd, b)
    pred = []
    critical = []
    for aa, cc in [(0.0, 0.0), (0.0, c), (a, c)]:
        noise = v[b] + c - cc
        trend = beta[0] + beta[1] * np.log1p(pd)
        total = pilot.sum(2)
        z = []
        for j in range(6):
            mu, sd = posterior(
                (total - pilot[:, :, j]) / 5, 5, trend, noise, tau, aa, cc
            )
            z.append((pilot[:, :, j] - mu) / sd)
        zz = np.ravel(z)
        rank = int(np.ceil(0.95 * (len(zz) + 1))) - 1
        crit = np.partition(zz, rank)[rank]
        critical.append(crit)
        mu, sd = posterior(
            cal.mean(2), 6, beta[0] + beta[1] * np.log1p(d), noise, tau, aa, cc
        )
        pred.append(mu + sd * crit)
    return np.stack(pred, axis=1), np.r_[a, c, tau, v + c, critical]


def group(s: int, r: int, g: int) -> tuple[np.ndarray, np.ndarray]:
    pilot, pd, b, truth = generate(s, r, g, 1)
    y, d, bb, _ = generate(s, r, g, 0)
    if not np.array_equal(b, bb):
        raise ValueError("buckets")
    q, params = hierarchical(pilot, pd, b, y[:, :, :6], d)
    shift = 0.4
    z = y[:, :, 6][:, None, :]
    hs = np.stack([z > q, np.minimum(z + shift, U) > q, q], axis=1)
    extra = np.stack([hs[:, :, :, b == k].mean(3) for k in range(3)], axis=-1)
    base = np.array([old.score(row, d, b) for row in y])
    val = np.concatenate([base, extra], axis=2)
    if val.shape != (48, 3, 6, 3) or not np.isfinite(val).all():
        raise ValueError("predictions")
    return val, np.r_[truth, params]


def trial(job: tuple[int, int]) -> str:
    s, r = job
    val, par = map(np.array, zip(*(group(s, r, g) for g in range(8))))
    path = OUT / f"s{s:02}_r{r:02}.npz"
    with path.open("xb") as f:
        np.savez(f, values=val, params=par)
    return old.digest(path)


def main() -> None:
    reg = OUT / "registration.json"
    cfg = dict(
        seed=SEED,
        cases=CASES,
        methods=METHODS,
        sizes=N.tolist(),
        profiles=PROFILE.tolist(),
        hashes={str(p): old.digest(p) for p in FILES},
        python=platform.python_version(),
        numpy=np.__version__,
    )
    if sys.argv[1] == "register":
        OUT.mkdir(exist_ok=False)
        meta = dict(
            config=cfg,
            time=datetime.now(timezone.utc).isoformat(),
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--porcelain"])),
        )
        reg.write_text(json.dumps(meta, indent=2), encoding="utf8")
        print(old.digest(reg))
        return
    if old.digest(reg) != sys.argv[1] or json.loads(reg.read_bytes())[
        "config"
    ] != json.loads(json.dumps(cfg)):
        raise ValueError("registration mismatch")
    with (
        (OUT / "receipts.txt").open("x", encoding="utf8") as f,
        ProcessPoolExecutor(7) as pool,
    ):
        for i, (job, h) in enumerate(zip(JOBS, pool.map(trial, JOBS)), 1):
            print(*job, h, file=f, flush=True)
            if i % 24 == 0:
                print(datetime.now().isoformat(), i, len(JOBS), flush=True)


if __name__ == "__main__":
    main()
