"""Independent synthetic log-distance study. Run from repository root."""

from __future__ import annotations

import sys
import hashlib
import json
import platform
import subprocess
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = Path("research_notes")
SRC = ROOT / "M2-B22-20261220"
STEP = ROOT / "M2-B5-20261213/measurement/step3"
sys.path[:0] = [str(SRC), str(STEP)]
from models import qr  # noqa: E402
from methods import fit_eb_log_calibration, korn_graubard_wilson_ci  # noqa: E402

OUT = Path("reports/figures_c/qrvar_20261220")
PLAN = dict(
    seed=731202620,
    repetitions=64,
    blocks=48,
    calibration=6,
    sizes=[[250, 33, 13], [516, 60, 23]],
    rho=[0.0, 0.35],
    scenarios=["flat", "down", "up", "tail_down"],
    shift=0.4,
    methods=["QR", "EB", "EB_var"],
    endpoints=["null", "shift", "q_log"],
)
FILES = [
    Path(__file__),
    SRC / "models.py",
    SRC / "plan.json",
    STEP / "methods.py",
    ROOT / "M2-B5-20261213/D6-D10.md",
    HERE / "design.md",
    HERE / "summary.py",
    Path("configs/protocol_v1.yaml"),
]


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def eb(y: np.ndarray, d: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Only change pooled within-ID variance. Keep shared trend, tau and critical value."""
    x = np.column_stack([np.ones(len(d)), np.log1p(d)])
    inv = np.linalg.pinv(x)
    counts = np.bincount(b)

    def fit(z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        k = z.shape[1]
        mean = z.mean(1)
        trend = x @ (inv @ mean)
        s = z.var(1, ddof=1)
        v = np.maximum(np.bincount(b, weights=s) / counts, 1e-12)[b]
        tau = max(0.0, (mean - trend).var(ddof=2) - v.mean() / k)
        w = tau / (tau + v / k)
        return trend + w * (mean - trend), np.sqrt(v * (1 + w / k))

    zscores = []
    for j in range(6):
        mu, sd = fit(np.delete(y, j, axis=1))
        zscores.append((y[:, j] - mu) / sd)
    mu, sd = fit(y)
    z = np.concatenate(zscores)
    rank = int(np.ceil(0.95 * (z.size + 1))) - 1
    return mu + sd * np.partition(z, rank)[rank]


def sample(s: int, r: int, g: int, i: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng([PLAN["seed"], s, r, g, i])
    n = PLAN["sizes"][g // 4]
    b = np.repeat(np.arange(3), n)
    d = np.concatenate(
        [rng.integers(a, c, count) for a, c, count in zip([1, 3, 6], [3, 6, 21], n)]
    )
    x = np.log1p(d)
    rho = PLAN["rho"][g // 2 % 2]
    mu = -3 + 0.15 * x + 0.18 * rng.normal(size=(len(d), 1)).ravel()
    scale = np.array(
        [[0.24, 0.24, 0.24], [0.30, 0.22, 0.14], [0.14, 0.22, 0.30], [0.30, 0.22, 0.14]]
    )[s, b]
    e = (
        rng.standard_t(4, (len(d), 7)) / np.sqrt(2)
        if s == 3
        else rng.normal(size=(len(d), 7))
    )
    y = mu[:, None] + scale[:, None] * (
        np.sqrt(rho) * rng.normal(size=7) + np.sqrt(1 - rho) * e
    )
    return np.clip(y, np.log(1e-6), np.log(2 + 1e-6)), d, b


def score(y: np.ndarray, d: np.ndarray, b: np.ndarray) -> np.ndarray:
    cal = y[:, :6]
    q = np.stack(
        [
            qr(cal, d, b),
            fit_eb_log_calibration(
                cal, np.log1p(d), var_mode="pooled", quantile_mode="loo_empirical"
            )["q95_log"],
            eb(cal, d, b),
        ]
    )
    if not np.isfinite(q).all():
        raise ValueError("nonfinite prediction")
    v = np.stack(
        [y[:, 6] > q, np.minimum(y[:, 6] + PLAN["shift"], np.log(2 + 1e-6)) > q, q]
    )
    return np.stack([v[:, :, b == k].mean(2) for k in range(3)], axis=-1)


def trial(j: int) -> np.ndarray:
    s, r = divmod(j, PLAN["repetitions"])
    return np.array([[score(*sample(s, r, g, i)) for i in range(48)] for g in range(8)])


def checks() -> None:
    y, d, b = sample(3, 99, 2, 0)
    assert np.array_equal(y, sample(3, 99, 2, 0)[0])
    assert not np.array_equal(y, sample(3, 99, 3, 0)[0])
    a = score(y, d, b)
    y[:, -1] = -10
    assert np.array_equal(score(y, d, b)[2], a[2])
    assert (a[1] >= a[0]).all()
    pooled = fit_eb_log_calibration(y[:, :6], np.log1p(d), var_mode="pooled")
    np.testing.assert_allclose(
        eb(y[:, :6], d, b * 0), pooled["q95_log"], atol=1e-11, rtol=0
    )
    v = qr(y[:, :6], d, b)
    y[0, :6] += 1
    assert qr(y[:, :6], d, b)[0] == v[0]
    assert not korn_graubard_wilson_ci(np.zeros((1, 48, 3)), np.array([250, 33, 13]))[
        "valid"
    ].any()
    print("fixture checks OK")


def main() -> None:
    inputs = {str(p): digest(p) for p in FILES}
    reg = OUT / "registration.json"
    if sys.argv[1] == "register":
        OUT.mkdir(parents=True, exist_ok=False)
        meta = dict(
            plan=PLAN,
            hashes=inputs,
            utc=datetime.now(timezone.utc).isoformat(),
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--porcelain"])),
            python=platform.python_version(),
            numpy=np.__version__,
        )
        reg.write_text(json.dumps(meta, indent=2), encoding="utf8")
        print(digest(reg))
        return
    meta = json.loads(reg.read_bytes())
    if (
        digest(reg) != sys.argv[1]
        or inputs != meta["hashes"]
        or meta["plan"] != PLAN
        or meta["python"] != platform.python_version()
        or meta["numpy"] != np.__version__
    ):
        raise ValueError("registration mismatch")
    with ProcessPoolExecutor(6) as pool:
        for j, values in enumerate(pool.map(trial, range(4 * PLAN["repetitions"]))):
            with (OUT / f"trial{j:03}.npy").open("xb") as f:
                np.save(f, values, allow_pickle=False)
            if j % 8 == 7:
                print(datetime.now().isoformat(), j + 1, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "test":
        checks()
    else:
        main()
