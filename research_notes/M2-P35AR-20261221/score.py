"""Fit source once and score frozen vs refitted models on paired new blocks."""

from __future__ import annotations

import ctypes
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import audit
import classify as cl
import numpy as np
import stress_run as s

N = 128 * 384
TIERS = {
    "F6": list(s.old.F6_IDX),
    "F17": list(range(17)),
    "F16": [*range(15), 16],
    "kurt": [15],
}
LABEL = np.repeat([1.0, 0.0], N)
METRICS = ("auc", "tpr", "fpr")


def archive(size: int) -> tuple[np.ndarray, np.ndarray]:
    # Read only train replicas. Source drift features were stored in FP32.
    parts = []
    ids = s.plan(s.SEED)[:128].ravel()
    for chunk in range(4):
        with np.load(
            s.SOURCE / f"feats_none_{size}_c{chunk:02}.npz", allow_pickle=False
        ) as pack:
            a = pack["feats"].reshape(-1, 82, 18)
            idx = np.arange(len(a))
            parts.append(
                np.stack((a[:, 70], a[idx, ids[idx + chunk * len(a)]]), axis=1)
            )
    with np.load(s.SOURCE / f"c0e1_local_{size}.npz", allow_pickle=False) as pack:
        neg = pack["feats"][:128].reshape(N, 18)
    pos = np.concatenate(parts).astype(np.float64)
    assert np.isfinite(pos).all() and np.isfinite(neg).all()
    return pos, neg


def pairs(regime: int) -> dict[str, tuple[int, int]]:
    # Offsets into [none:2, matched and variants:11, t5:5].
    result = {"legacy": (regime, 4)}
    for name, index in (("matched", 4), ("smooth", 7), ("graded", 10), ("t5", 15)):
        result[name + "_separate"] = ((13 if name == "t5" else 2) + regime, index)
        result[name + "_mixed"] = (index + 1 + regime, index)
    return result


def kernel(x: np.ndarray, centers: np.ndarray) -> np.ndarray:
    return np.exp((-1.0 / x.shape[1]) * cl._sq_dists(x, centers))


class Model:
    def __init__(self, train: np.ndarray, cols: list[int], crosscheck: bool) -> None:
        self.cols = cols
        tr = np.ascontiguousarray(train[:, cols])
        self.mu = tr.mean(0)
        self.sd = tr.std(0)
        assert (self.sd > 1e-12).all() and tr.shape[0] == 2 * N
        x = (tr - self.mu) / self.sd
        if len(cols) == 1:
            self.sign = 1 if cl.auroc_fast(LABEL, x[:, 0]) >= 0.5 else -1
            pred = self.sign * x[:, 0]
        else:
            ix = np.linspace(0, N - 1, 128, dtype=int)
            self.centers = x[np.r_[N + ix, ix]]
            a = kernel(x, self.centers)
            self.weights = np.linalg.solve(a.T @ a + 0.01 * np.eye(256), a.T @ LABEL)
            pred = a @ self.weights
            if crosscheck:
                small = tr[::997]
                ref, _ = cl.fit_predict_model("RBF_Kernel", tr, LABEL, small)
                np.testing.assert_allclose(pred[::997], ref, rtol=0, atol=1e-9)
        self.cut = float(np.quantile(pred[N:], 0.95, method="linear"))
        assert np.isfinite(self.cut)

    def score(self, data: np.ndarray) -> np.ndarray:
        x = (np.ascontiguousarray(data[:, self.cols]) - self.mu) / self.sd
        if len(self.cols) == 1:
            return self.sign * x[:, 0]
        return kernel(x, self.centers) @ self.weights


def metrics(scores: np.ndarray, cut: float) -> tuple[float, np.ndarray]:
    assert scores.shape == (2 * N,) and np.isfinite(scores).all()
    a, b = scores.reshape(2, 128, 384)
    rr = np.stack([np.mean(a > cut, 1), np.mean(b > cut, 1)], axis=1)
    # Independent rank check: reverse order within ties, average both rank sums.
    joined = np.column_stack([a, b])
    first = np.argsort(joined, axis=1, kind="stable")
    last = np.argsort(joined[:, ::-1], axis=1, kind="stable")
    ranks = np.arange(1, 769)
    u = ((first < 384) @ ranks + (last >= 384) @ ranks - 384 * 385) / (2 * 384**2)
    check = np.array(
        [cl.auroc_fast(LABEL.reshape(2, -1)[:, :384].ravel(), row) for row in joined]
    )
    np.testing.assert_array_equal(check, u)
    return cl.auroc_fast(LABEL, scores), np.column_stack((u, rr))


def summary(x: np.ndarray) -> dict[str, float]:
    return {
        key + suffix: float(v)
        for j, key in enumerate(METRICS)
        for suffix, v in (
            ("", x[:, j].mean()),
            ("_mcse", x[:, j].std(ddof=1) / np.sqrt(128)),
        )
    }


def evaluate(
    paths: list[Path],
    size: int,
    rows: list[dict[str, Any]],
    deltas: list[dict[str, Any]],
) -> None:
    blocks = np.empty((2 * N, 18, 18))
    for j, path in enumerate(paths):
        with np.load(path, allow_pickle=False) as z:
            blocks[j * 6144 : (j + 1) * 6144] = z[str(size)].reshape(6144, 18, 18)
    source, neg = archive(size)
    for regime, label in enumerate(("uniform40", "pooled81")):
        spec = dict(size=size, regime=label)
        trials = {}
        for tier, cols in TIERS.items():
            frozen = Model(np.vstack((source[:, regime], neg)), cols, True)
            saved = {}
            for domain, (ip, iq) in pairs(regime).items():
                train = np.vstack((blocks[:N, ip], blocks[:N, iq]))
                test = np.vstack((blocks[N:, ip], blocks[N:, iq]))
                for fit in ("source", "target"):
                    if fit == "source":
                        model = frozen
                        for idx in (ip, iq):
                            if idx not in saved:
                                saved[idx] = model.score(blocks[N:, idx])
                        scores = np.r_[saved[ip], saved[iq]]
                    else:
                        model = Model(train, cols, domain == "matched_mixed")
                        scores = model.score(test)
                    pooled, measure = metrics(scores, model.cut)
                    trials[domain, fit, tier] = measure
                    rows.append(
                        dict(
                            **spec,
                            domain=domain,
                            fit=fit,
                            tier=tier,
                            cut=model.cut,
                            pooled_auc=pooled,
                            **summary(measure),
                        )
                    )
            print(size, label, tier, "complete", flush=True)
        for (domain, fit, tier), v in trials.items():
            comparisons = {}
            if fit == "target":
                comparisons["target-source"] = trials[domain, "source", tier]
            elif domain != "legacy":
                comparisons["source-legacy"] = trials["legacy", "source", tier]
            if tier == "F17":
                for alt in ("F6", "F16"):
                    comparisons["F17-" + alt] = trials[domain, fit, alt]
            for contrast, ref in comparisons.items():
                deltas.append(
                    dict(
                        **spec,
                        domain=domain,
                        fit=fit,
                        tier=tier,
                        contrast=contrast,
                        **summary(v - ref),
                    )
                )
        with (s.AN / f"by_rep_{size}_{label}.npz").open("xb") as fh:
            np.savez(fh, **{"__".join(key): v for key, v in trials.items()})


def main(token: str) -> None:
    tic = time.perf_counter()
    paths = audit.chunks(token)
    replay = json.loads((s.OUT / "replay.json").read_bytes())
    assert replay["token"] == token and replay["cpu_blocks"] == 256
    reg = json.loads(s.REG.read_bytes())
    end = json.loads((s.RAW / "end.json").read_bytes())
    memory = (ctypes.c_uint64 * 8)()
    memory[0] = ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise ctypes.WinError()
    driver = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
    ).strip()
    s.AN.mkdir()
    rows: list[dict[str, Any]] = []
    deltas: list[dict[str, Any]] = []
    for size in s.SIZES:
        evaluate(paths, size, rows, deltas)
    assert len(rows) == 288 and len(deltas) == 416
    cl.write_csv(s.AN / "metrics.csv", rows)
    cl.write_csv(s.AN / "contrasts.csv", deltas)
    files = [s.REG, s.OUT / "replay.json", *s.RAW.iterdir(), *s.AN.iterdir()]
    assert s.hashes() == reg["config"]["inputs"]
    manifest = dict(
        experiment_id="p35ar_20261221",
        protocol_version="v1-draft",
        seed=s.SEED,
        git=reg["git"],
        inputs=dict(
            config_hash=token,
            data_hash=s.sha(s.SOURCE / "receipts.jsonl"),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            hashes=reg["config"]["inputs"],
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
            ram=int(memory[1]),
            gpu=reg["config"]["hardware"]["name"],
            peak_vram=end["peak_vram"],
            elapsed_seconds=end["elapsed_seconds"],
        ),
        artifacts=dict(hashes={p.as_posix(): s.sha(p) for p in sorted(files)}),
        access=dict(state="dev", timestamp=s.now(), actor_or_runner="P35AR-RTX2050"),
        verification=dict(
            **replay,
            synthetic_only=True,
            kg_trainings=0,
            d6_d10_unchanged=True,
            analysis_seconds=time.perf_counter() - tic,
        ),
    )
    s.write_json(s.AN / "manifest.json", manifest)
    print("PASS", len(rows), len(deltas), s.sha(s.AN / "manifest.json"))


if __name__ == "__main__":
    main(sys.argv[1])
