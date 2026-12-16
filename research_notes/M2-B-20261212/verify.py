"""Independent readback of M2-B artifacts. No model fitting or use of the scoring code."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DESIGN = json.loads((HERE / "design.json").read_bytes())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError(why)


def verify(path: Path) -> None:
    manifest = json.loads((path / "manifest.json").read_bytes())
    require(manifest["scope"] == "DEV_SYNTHETIC_ONLY" and not manifest["scientific_certification"], "Scope")
    require(manifest["inputs"]["design_sha256"] == digest(HERE / "design.json"), "Design changed")
    require(digest(ROOT / DESIGN["config"]) == DESIGN["config_sha256"], "Config changed")
    for base, files in [(ROOT, manifest["code"]), (path, manifest["artifacts"]["hashes"])]:
        for name, expected in files.items():
            require(digest(base / name) == expected, name)


def measure(x: np.ndarray, ref: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Alternative implementation using sorted order statistics, each row across all repeats."""
    sed = np.empty_like(x)
    flag = np.empty_like(x, dtype=bool)
    for i in range(len(groups)):
        peers = (groups == groups[i]) & (np.arange(len(groups)) != i)
        sample = np.sort(ref[:, peers], axis=1)
        m = int(peers.sum())
        require(m in (59, 79), "Unexpected support")
        center = sample[:, m // 2]
        mad = np.sort(abs(sample - center[:, None]), axis=1)[:, m // 2]
        require(bool(np.all(mad >= 1e-12)), "Degenerate support")
        sed[:, i] = (x[:, i] - center).clip(min=0) / (1.4826 * mad + 0.0001)
        flag[:, i] = x[:, i] > sample[:, int(np.ceil(m * .95)) - 1]
    return sed >= 2, flag


def main(path: Path) -> None:
    graph = path.parent / "graph"
    verify(graph)
    verify(path)
    m = json.loads((path / "manifest.json").read_bytes())
    require(m["inputs"]["graph_manifest"] == digest(graph / "manifest.json"), "Graph binding")
    with (path / "simulation.csv").open(encoding="utf-8") as f:
        summary = {(r["scenario"], float(r["angle"]), r["method"], r["group"]): r for r in csv.DictReader(f)}
    require(len(summary) == 540, "Incomplete simulation summary")
    for scenario, *_ in DESIGN["scenarios"]:
        with np.load(path / f"{scenario}.npz") as file:
            arr = file["distances"].reshape(96, 4, 240, 9)
            diag = file["diagnostics"]
            require(diag.shape == (384, 9, 5, 5) and np.isfinite(arr).all() and np.isfinite(diag).all(), scenario)
            require(bool((diag[..., 0] >= .9).all() and (diag[..., 1] <= 1e-6).all()
                         and (diag[..., 3] <= 1.5).all() and (diag[..., 4] <= .65).all()), "Bad fold")
            buckets, target = file["buckets"], file["target"]
        for step, angle in enumerate(DESIGN["angles_rad"], 1):
            d = arr[:, step]
            x = np.sort(d[:, :, :3], axis=2)[:, :, 1]
            refs = {"left3": np.median(d[:, :, 3:6], axis=2), "right3": np.median(d[:, :, 6:], axis=2),
                    "within6": np.median(d[:, :, 3:], axis=2), "paired3": np.median(arr[:, 0, :, :3], axis=2)}
            for method, ref in refs.items():
                for key, call in zip(("sed_call", "q_call"), measure(x, ref, buckets)):
                    for label, mask in (("all", np.ones(240, bool)), ("target", target), ("other", ~target)):
                        row = summary[scenario, angle, method, label]
                        rates = call[:, mask].mean(axis=1)
                        np.testing.assert_allclose([rates.mean(), rates.std(ddof=1)/np.sqrt(96)],
                                                   [float(row[key]), float(row[key + "_mcse"])], atol=1e-13)
    with (path / "graph_folds.csv").open(encoding="utf-8") as f:
        folds = list(csv.DictReader(f))
    require(len({(r["epoch"], r["arm"], r["pair"], r["fold"]) for r in folds}) == len(folds) == 270, "Graph folds")
    with (path / "graph.csv").open(encoding="utf-8") as f:
        graph_rows = list(csv.DictReader(f))
    with np.load(path / "graph_measurements.npz") as file:
        for epoch in ("40", "400"):
            for arm in DESIGN["graph"]["arms"]:
                rows = [r for r in graph_rows if r["arm"] == arm and r["epoch"] == epoch]
                key = f"{arm}_{epoch}_dist"
                failed = any(r["valid"] == "False" for r in folds if r["arm"] == arm and r["epoch"] == epoch)
                if failed:
                    require(key not in file and len(rows) == 1 and rows[0]["status"] == "UNAVAILABLE"
                            and not rows[0]["sed_call"] and not rows[0]["q_call"], "Invalid measurement emitted")
                    continue
                d = file[key]
                calls = measure(np.median(d[:, :3], axis=1)[None], np.median(d[:, 3:], axis=1)[None], file["buckets"])
                for label, mask in [("all", np.ones(180, bool)), ("target", file["target"])]:
                    row, = [r for r in rows if r["method"] == "within6" and r["group"] == label]
                    np.testing.assert_allclose([a[0, mask].mean() for a in calls],
                                               [float(row["sed_call"]), float(row["q_call"])])
    print("Verified stored hashes, 86,400 simulated folds, 360 rate/MCSE pairs and 270 graph folds. Dev only.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
