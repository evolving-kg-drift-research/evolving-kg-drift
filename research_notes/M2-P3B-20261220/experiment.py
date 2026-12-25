"""P3b synthetic only, run from repository root."""

from __future__ import annotations
import sys
import json
import platform
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import p3sim as p

D = Path("research_notes/M2-P3B-20261220")
OUT = Path("reports/figures_c/p3b_20261220")
SEED = 20314862
digest = p.old.digest
N = p.N
ARMS = ["uniform", "fixed", "rotating", "linked", "variance"]
MODELS = ["QR", "EB", "group", "shrink", "oracle"]
JOBS = [(k, r) for k, n in [("id", 48), ("shock", 512)] for r in range(n)]
FILES = [D / "experiment.py", D / "design.md", *p.FILES]


def predict(
    cal: np.ndarray, d: np.ndarray, b: np.ndarray, strength: float
) -> np.ndarray:
    x = np.column_stack([np.ones(len(d)), np.log1p(d)])
    inv = np.linalg.pinv(x)

    def fit(y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        k = y.shape[2]
        u = y.mean(2)
        trend = (u @ inv.T) @ x.T
        s = y.var(2, ddof=1)
        pooled = np.stack([s[:, b == j].mean(1) for j in range(3)], axis=1)[:, b]
        v = (
            pooled
            if not strength
            else (strength * pooled + (k - 1) * s) / (strength + k - 1)
        )
        v = np.maximum(v, 1e-12)
        t = np.maximum(
            0, (u - trend).var(1, ddof=2, keepdims=True) - v.mean(1, keepdims=True) / k
        )
        w = t / (t + v / k)
        return trend + w * (u - trend), np.sqrt(v * (1 + w / k))

    z = []
    for i in range(6):
        m, sd = fit(np.delete(cal, i, axis=2))
        z.append((cal[:, :, i] - m) / sd)
    zz = np.concatenate(z, 1)
    rank = int(np.ceil(0.95 * (zz.shape[1] + 1))) - 1
    m, sd = fit(cal)
    return m + sd * np.partition(zz, rank, axis=1)[:, rank, None]


def group(kind: str, r: int, g: int) -> dict[str, np.ndarray]:
    rng = np.random.default_rng([SEED, int(kind == "id"), r, g])
    n = N[g].copy()
    if kind == "id":
        n[2] = 23
    b = np.repeat(np.arange(3), n)
    d = np.concatenate(
        [rng.integers(a, c, k) for a, c, k in zip([1, 3, 6], [3, 6, 21], n)]
    )
    prof = p.PROFILE[g // 2]
    v = prof[0, 0] * prof[b, 1]
    w = prof[0, 2]
    t = np.average(prof[:, 0], weights=N[g]) * w / (6 * (1 - w))
    u = rng.normal(size=len(b))
    mu = -3 + 0.15 * np.log1p(d) + np.sqrt(t) * u
    a = np.sqrt(0.1 * v[0]) * rng.normal(size=(48, 1, 1))
    e = rng.normal(size=(48, len(b), 7))
    c = rng.normal(size=(48, 1, 7))
    h = rng.normal(size=len(b))
    out = []
    clip = []
    if kind == "shock":
        mask = rng.random(c.shape) < 0.02
        z = np.sqrt(0.2) * c + np.sqrt(0.8) * (mask - 0.02) / 0.14
        base = np.array([0.2, 0.35, 0.70])[b]
        for arm in ARMS:
            force = np.broadcast_to(base, (48, len(b))).copy()
            if arm != "uniform":
                score = (
                    rng.normal(size=force.shape)
                    if arm == "rotating"
                    else np.broadcast_to(u if arm == "linked" else h, force.shape)
                )
                for j in range(3):
                    ix = b == j
                    rank = score[:, ix].argsort(1).argsort(1)
                    force[:, ix] += 0.19 * (2 * rank / (ix.sum() - 1) - 1)
            vi = v.copy()
            if arm == "variance":
                vi = v * (1 + 2.5 * (force[0] - base))
            y = (
                mu[None, :, None]
                + a
                + np.sqrt(vi * force)[:, :, None] * z
                + np.sqrt(vi * (1 - force))[:, :, None] * e
            )
            clip.append(((y < p.L) | (y > p.U)).sum())
            y = np.clip(y, p.L, p.U)
            flag = y[:, :, 6] > p.eb_batch(y[:, :, :6], d)
            out.append(p.counts(flag, b))
        return dict(hits=np.array(out), events=mask[:, 0], clip=np.array(clip))
    # Persistent ID-specific variance, independent of the ID mean.
    scale = np.where(h >= 0, 1.5, 0.5)
    vi = v * scale
    y = (
        mu[None, :, None]
        + a
        + np.sqrt(vi)[None, :, None] * (np.sqrt(0.35) * c + np.sqrt(0.65) * e)
    )
    res = {}
    for num in (13, 23):
        k = int(n[:2].sum() + num)
        dd, bb = d[:k], b[:k]
        cal = np.clip(y[:, :k, :6], p.L, p.U)
        test = np.clip(y[:, :k, 6], p.L, p.U)
        qr = np.array([p.old.qr(mat, dd, bb) for mat in cal])
        oracle = mu[:k] + a[:, :, 0] + 1.6448536269514722 * np.sqrt(vi[:k])
        q = np.stack(
            [
                qr,
                p.eb_batch(cal, dd),
                predict(cal, dd, bb, 0),
                predict(cal, dd, bb, 10),
                oracle,
            ]
        )
        if not np.isfinite(q).all():
            raise ValueError("prediction")
        flags = test[None] > q
        res[f"hits{num}"] = np.array([p.counts(f, bb) for f in flags])
        res[f"flags{num}"] = flags[:, :, -num:]
        res[f"scale{num}"] = scale[:k][-num:]
        res[f"error{num}"] = (q - oracle)[:, :, -num:].mean(1)
    res["clip"] = np.array(((y < p.L) | (y > p.U)).sum())
    return res


def run(job: tuple[str, int]) -> str:
    k, r = job
    groups = [group(k, r, g) for g in range(8)]
    path = OUT / f"{k}{r:03}.npz"
    with path.open("xb") as f:
        np.savez_compressed(
            f, **{name: np.stack([g[name] for g in groups]) for name in groups[0]}
        )
    return digest(path)


def test() -> None:
    p.old.checks()
    x = p.inputs("id", 5000, 0)
    y = p.make(x, "fixed")[0]
    cal = y[:, :, :6]
    ref = p.old.eb(cal[0], x["d"], x["b"])
    np.testing.assert_allclose(
        predict(cal, x["d"], x["b"], 0)[0], ref, rtol=0, atol=1e-11
    )
    for k in ("id", "shock"):
        one = group(k, 7000, 0)
        two = group(k, 7000, 0)
        for name in one:
            np.testing.assert_array_equal(one[name], two[name])
        if k == "id":
            np.testing.assert_array_equal(one["scale13"], one["scale23"][:13])
            np.testing.assert_array_equal(
                one["flags13"][-1], one["flags23"][-1, :, :13]
            )
    print("tests OK")


if __name__ == "__main__":
    arg = sys.argv[1]
    if arg == "test":
        test()
    else:
        reg = OUT / "registration.json"
        cfg = dict(
            seed=SEED,
            hashes={str(f): digest(f) for f in FILES},
            python=platform.python_version(),
            numpy=np.__version__,
            jobs=len(JOBS),
        )
        if arg == "register":
            OUT.mkdir(exist_ok=False)
            reg.write_text(
                json.dumps(
                    dict(
                        config=cfg,
                        time=datetime.now(timezone.utc).isoformat(),
                        commit=subprocess.check_output(
                            ["git", "rev-parse", "HEAD"], text=True
                        ).strip(),
                        dirty_state=bool(
                            subprocess.check_output(["git", "status", "--porcelain"])
                        ),
                    ),
                    indent=2,
                ),
                encoding="utf8",
            )
            print(digest(reg))
        else:
            if digest(reg) != arg or json.loads(reg.read_bytes())["config"] != cfg:
                raise ValueError("registration")
            with (OUT / "receipts.txt").open("x") as f, ProcessPoolExecutor(7) as pool:
                for i, (job, h) in enumerate(zip(JOBS, pool.map(run, JOBS))):
                    print(*job, h, file=f, flush=True)
                    if i % 32 == 15:
                        print(i + 1, flush=True)

