"""Paired, out-of-sample comparison of fixed K. Inputs are synthetic features only."""

from __future__ import annotations

import ctypes
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import classify as cl
import numpy as np
import pairs_run as s
import replay
from score import LABEL, N, metrics, summary

CONTRASTS = ((2, 1), (3, 1), (6, 1), (3, 2), (6, 3))


def load_means(size: int, paths: list[Path]) -> dict[int, np.ndarray]:
    # Negative, anchor and pooled alternatives have the same underlying shocks.
    means = {k: np.empty((2 * N, 12, 17), np.float64) for k in s.K}
    for i, path in enumerate(paths):
        with np.load(path, allow_pickle=False) as f:
            a = f[str(size)].reshape(16 * 384, 6, 12, 18)[..., :17]
            for k in s.K:
                means[k][i * 6144 : (i + 1) * 6144] = a[:, :k].mean(axis=1)
    return means


def train_score(
    gpu: Any, means: dict[int, np.ndarray], size: int, pos: int, di: int, k: int
) -> tuple[float, dict[tuple[str, int, int], np.ndarray], float]:
    def examples(d: int, count: int, part: slice) -> np.ndarray:
        x = means[count][part]
        return np.vstack((x[:, 3 * d + pos], x[:, 3 * d]))

    # One fit per K/domain. All reuse of that fit, including threshold, is explicit.
    tr = examples(di, k, slice(0, N))
    jobs = [("in_domain", di, k)]
    if di == 0:
        jobs.extend(("transfer", other, k) for other in (1, 2, 3))
    if k == 1:
        jobs.extend(("frozen1", di, j) for j in (2, 3, 6))
    query = np.vstack([tr[N:], *(examples(d, j, slice(N, None)) for _, d, j in jobs)])
    x, q = cl.standardize_fit_apply(tr, query)
    out = gpu.fit_predict(x, LABEL, q)
    assert np.isfinite(out).all()
    cut = float(np.quantile(out[:N], 0.95, method="linear"))
    err = 0.0
    if size == 23 and pos == 2 and di == 0 and k in (1, 6):
        # P3.5a CPU fit from unscaled train rows, interleaving every scoring task.
        idx = np.arange(0, len(query), 997)
        expected, _ = cl.fit_predict_model("RBF_Kernel", tr, LABEL, query[idx])
        np.testing.assert_allclose(out[idx], expected, rtol=0, atol=1e-8)
        err = float(np.max(np.abs(out[idx] - expected)))
    return cut, dict(zip(jobs, np.split(out[N:], len(jobs)), strict=True)), err


def evaluate(
    gpu: Any,
    means: dict[int, np.ndarray],
    size: int,
    pos: int,
    rows: list[dict[str, Any]],
    diffs: list[dict[str, Any]],
) -> float:
    regime = "uniform40" if pos == 1 else "pooled81"
    details = {}
    archive = {}
    err = 0.0
    for d in range(4):
        for k in s.K:
            cut, results, diff = train_score(gpu, means, size, pos, d, k)
            err = max(err, diff)
            for (fit, di, count), scores in results.items():
                key = (fit, di, count)
                assert key not in details
                pooled, v = metrics(scores, cut)
                details[key] = v
                name = f"{fit}__{s.DOMAINS[di]}__{count}"
                archive[name] = scores.copy()
                rows.append(
                    dict(
                        size=size,
                        regime=regime,
                        domain=s.DOMAINS[di],
                        fit=fit,
                        k=count,
                        cut=cut,
                        pooled_auc=pooled,
                        **summary(v),
                    )
                )
    assert len(details) == 40
    for d, domain in enumerate(s.DOMAINS):
        for fit in ("in_domain", "transfer", "frozen1"):
            if fit == "transfer" and d == 0:
                continue
            for high, low in CONTRASTS:
                reference = "in_domain" if fit == "frozen1" and low == 1 else fit
                delta = details[fit, d, high] - details[reference, d, low]
                diffs.append(
                    dict(
                        size=size,
                        regime=regime,
                        domain=domain,
                        fit=fit,
                        k=high,
                        baseline=low,
                        **summary(delta),
                    )
                )
    with (s.AN / f"scores_{size}_{regime}.npz").open("xb") as fh:
        np.savez(fh, **archive)
    print(size, regime, "passed, RBF max error", err, flush=True)
    return err


def main(token: str) -> None:
    paths = replay.chunks(token)
    checks = json.loads((s.OUT / "replay.json").read_bytes())
    assert checks["cpu_blocks"] == 256 and checks["token"] == token
    reg = json.loads(s.REG.read_bytes())
    end = json.loads((s.RAW / "end.json").read_bytes())
    ram = (ctypes.c_uint64 * 8)()
    ram[0] = ctypes.sizeof(ram)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ram)):
        raise ctypes.WinError()
    driver = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
    ).strip()
    s.AN.mkdir()
    start = time.perf_counter()
    rows: list[dict[str, Any]] = []
    diffs: list[dict[str, Any]] = []
    err = 0.0
    with s.analyze.rbf_session() as gpu:
        for size in s.SIZES:
            means = load_means(size, paths)
            for pos in (1, 2):
                err = max(err, evaluate(gpu, means, size, pos, rows, diffs))
            del means
    assert len(rows) == 160 and len(diffs) == 220
    cl.write_csv(s.AN / "metrics.csv", rows)
    cl.write_csv(s.AN / "contrasts.csv", diffs)
    assert s.hashes() == reg["config"]["inputs"] and s.sha(s.REG) == token
    files = [s.REG, s.OUT / "replay.json", *s.RAW.iterdir(), *s.AN.iterdir()]
    manifest = dict(
        experiment_id="p35b_20261221",
        protocol_version="v1-draft",
        seed=s.SEED,
        git=reg["git"],
        inputs=dict(
            config_hash=token,
            data_hash=s.sha(
                Path("research_notes/M2-ROLE48-deep-20261220/mechanisms.csv")
            ),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            hashes=s.hashes(),
        ),
        environment=dict(
            python=platform.python_version(),
            os=platform.platform(),
            numpy=np.__version__,
            cuda=reg["config"]["hardware"]["nvrtc_version"],
            driver=driver,
        ),
        hardware=dict(
            cpu=platform.processor(),
            ram=int(ram[1]),
            gpu=reg["config"]["hardware"]["name"],
            peak_vram=end["peak_vram"],
            elapsed_seconds=end["elapsed_seconds"],
        ),
        artifacts=dict(hashes={p.as_posix(): s.sha(p) for p in sorted(files)}),
        access=dict(state="dev", timestamp=s.now(), actor_or_runner="P35B-RTX2050"),
        verification=dict(
            **checks,
            synthetic_only=True,
            kg_trainings=0,
            d6_d10_unchanged=True,
            rbf_error=err,
            analysis_seconds=time.perf_counter() - start,
        ),
    )
    s.write_json(s.AN / "manifest.json", manifest)
    print("PASS", len(rows), len(diffs), s.sha(s.AN / "manifest.json"), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
