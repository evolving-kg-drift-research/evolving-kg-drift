"""Predeclared P3 synthetic experiments. Read only ROLE48 aggregate profiles."""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

DIR = Path("research_notes/M2-P3SHOCK-20261220")
OUT = Path("reports/figures_c/p3shock_20261220")
H = Path("research_notes/M2-HIER48-20261220")
sys.path.insert(0, str(H))
from study import L, U, N, PROFILE, old, FILES as PRIOR  # noqa: E402

SEED = 312202648
SHOCK = [
    "normal",
    "offset",
    "volatility",
    "student",
    "pulse",
    "cluster",
    "scale",
    "hub",
    "strong",
    "strong_pulse",
]
ID = ["fresh", "half", "persistent", "fixed", "shuffle", "weak", "none"]
REPS = {"shock": 512, "id": 96}
FILES = [DIR / "p3sim.py", DIR / "design.md", DIR / "test_p3.py", *PRIOR]
JOBS = [(k, i) for k in ("id", "shock") for i in range(REPS[k])]
Array = np.ndarray


def eb_batch(cal: Array, d: Array) -> Array:
    """Batch equivalent of pooled loo_empirical; rows are separate blocks."""
    if cal.shape != (48, len(d), 6):
        raise ValueError("six calibration values per ID")
    x = np.column_stack([np.ones(len(d)), np.log1p(d)])
    pinv = np.linalg.pinv(x)
    means = cal.mean(2)
    dev = cal - means[:, :, None]
    ss = (dev**2).sum(2)

    def fit(y: Array, s: Array, k: int) -> tuple[Array, Array]:
        trend = (y @ pinv.T) @ x.T
        resid = y - trend
        v = np.maximum(s.mean(1, keepdims=True) / (k - 1), 1e-12)
        t = np.maximum(resid.var(1, ddof=2, keepdims=True) - v / k, 0)
        w = t / (t + v / k)
        return trend + w * resid, np.sqrt(v * (1 + w / k))

    mu, sd = fit(means, ss, 6)
    scores = []
    for j in range(6):
        z = dev[:, :, j]
        a, b = fit(means - z / 5, ss - 1.2 * z**2, 5)
        scores.append((cal[:, :, j] - a) / b)
    zs = np.concatenate(scores, axis=1)
    rank = int(np.ceil(0.95 * (zs.shape[1] + 1))) - 1
    return mu + sd * np.partition(zs, rank, axis=1)[:, rank, None]


def inputs(kind: str, r: int, g: int) -> dict[str, Any]:
    rng = np.random.default_rng([SEED, 0 if kind == "shock" else 1, r, g])
    n = N[g]
    b = np.repeat(np.arange(3), n)
    d = np.concatenate(
        [rng.integers(a, c, k) for a, c, k in zip([1, 3, 6], [3, 6, 21], n)]
    )
    p = PROFILE[g // 2]
    v = p[0, 0] * p[:, 1]
    w = p[0, 2]
    tau = np.average(p[:, 0], weights=n) * w / (6 * (1 - w))
    return dict(
        d=d,
        b=b,
        trend=-3 + 0.15 * np.log1p(d),
        v=v[b],
        tau=tau,
        low=v[0],
        u=rng.normal(size=len(d)),
        a=rng.normal(size=(48, 1, 1)),
        c=rng.normal(size=(48, 1, 7)),
        e=rng.normal(size=(48, len(d), 7)),
        block=rng.random((48, 1, 1)),
        pair=rng.random((48, 1, 7)),
        tail=rng.standard_t(4, (48, 1, 7)) / np.sqrt(2),
        fresh=rng.normal(size=(48, len(d))),
        order=rng.random((48, len(d))),
    )


def make(x: dict[str, Any], arm: str) -> tuple[Array, Array, Array, int]:
    b = x["b"]
    lam = {"fresh": 0.0, "half": 0.5, "persistent": 0.9}.get(arm, 1.0)
    tau = {"none": 0.0, "weak": 0.18**2}.get(arm, x["tau"])
    u = np.sqrt(lam) * x["u"] + np.sqrt(1 - lam) * x["fresh"]
    if arm == "shuffle":
        for k in range(3):
            take = b == k
            u[:, take] = x["u"][take][x["order"][:, take].argsort(axis=1)]
    u = u * np.sqrt(tau)
    rho = 0.70 if arm in ("strong", "strong_pulse") else 0.35
    c = rho * x["v"].min()
    if arm == "hub":
        c = np.array([0.20, 0.35, 0.70])[b] * x["v"]
    ca = np.asarray(c).reshape(1, -1, 1)
    a = x["a"]
    z = x["c"]
    e = x["e"]
    mask = np.zeros((48, 1, 7), dtype=bool)
    if arm in ("offset", "volatility"):
        event = x["block"] < 0.05
        mask = np.broadcast_to(event, mask.shape)
        if arm == "offset":
            a = (event - 0.05) / np.sqrt(0.05 * 0.95)
        else:
            z = z * np.where(event, 4.0, 1.0) / np.sqrt(1.75)
    elif arm == "student":
        z = x["tail"]
    elif arm in ("pulse", "cluster", "strong_pulse", "hub"):
        mask = (
            ((x["block"] < 0.1) & (x["pair"] < 0.20))
            if arm == "cluster"
            else x["pair"] < 0.02
        )
        z = np.sqrt(0.2) * z + np.sqrt(0.8) * (mask - 0.02) / np.sqrt(0.02 * 0.98)
    elif arm == "scale":
        mask = x["pair"] < 0.02
        scale = np.where(mask, 4.0, 1.0) / np.sqrt(1.30)
        z = z * scale
        e = e * scale
    y = (
        x["trend"][None, :, None]
        + u[:, :, None]
        + np.sqrt(0.1 * x["low"]) * a
        + np.sqrt(ca) * z
        + np.sqrt(x["v"][None, :, None] - ca) * e
    )
    return np.clip(y, L, U), mask[:, 0], u, int(((y < L) | (y > U)).sum())


def counts(flags: Array, b: Array) -> Array:
    return np.stack([flags[:, b == k].sum(1) for k in range(3)], axis=1)


def group(kind: str, r: int, g: int) -> dict[str, Array]:
    x = inputs(kind, r, g)
    b, d = x["b"], x["d"]
    arms = SHOCK if kind == "shock" else ID
    result: dict[str, list[Array]] = {}
    for arm in arms:
        y, mask, u, clipped = make(x, arm)
        cal = y[:, :, :6]
        test = y[:, :, 6]
        eb = eb_batch(cal, d)
        vals = dict(eb=counts(test > eb, b), clipped=np.array(clipped))
        if kind == "shock":
            vals["events"] = mask
        else:
            q = np.stack([old.qr(a, d, b) for a in cal])
            if not np.isfinite(q).all():
                raise ValueError("QR predictions")
            flag = test > q
            # Known marginal 95th percentile under Gaussian DGP, diagnostic only.
            tau = {"none": 0.0, "weak": 0.18**2}.get(arm, x["tau"])
            ref = (
                x["trend"]
                + np.sqrt(0.1 * x["low"]) * x["a"][:, 0]
                + 1.6448536269514722 * np.sqrt(x["v"] + tau)
            )
            take = b == 2
            vals.update(
                qr=counts(flag, b),
                reference=counts(test > ref, b),
                q_error=(q - ref)[:, take].mean(1),
                hub_flags=flag[:, take],
                hub_u=u[:, take],
                q_hub=(q[:, take] - x["trend"][take]).mean(1),
            )
        if not np.isfinite(eb).all():
            raise ValueError("EB predictions")
        for key, value in vals.items():
            result.setdefault(key, []).append(value)
    return {k: np.asarray(arr) for k, arr in result.items()}


def trial(job: tuple[str, int]) -> str:
    kind, r = job
    path = OUT / f"{kind}{r:03}.npz"
    out = {}
    for g in range(8):
        for k, v in group(kind, r, g).items():
            out[k + str(g)] = v
    with path.open("xb") as f:
        np.savez_compressed(f, **out)
    return old.digest(path)


def main() -> None:
    reg = OUT / "registration.json"
    cfg = dict(
        seed=SEED,
        reps=REPS,
        shock=SHOCK,
        id=ID,
        n=N.tolist(),
        profile=PROFILE.tolist(),
        code={str(p): old.digest(p) for p in FILES},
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
    if old.digest(reg) != sys.argv[1] or json.loads(reg.read_bytes())["config"] != cfg:
        raise ValueError("locked inputs changed")
    with (
        (OUT / "receipts.txt").open("x", encoding="utf8") as f,
        ProcessPoolExecutor(7) as pool,
    ):
        for job, h in zip(JOBS, pool.map(trial, JOBS)):
            print(*job, h, file=f, flush=True)
            if (job[1] + 1) % 8 == 0:
                print(datetime.now().isoformat(), job[0], job[1] + 1, flush=True)


if __name__ == "__main__":
    main()
