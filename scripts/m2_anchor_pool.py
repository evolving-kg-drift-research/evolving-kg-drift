"""Controlled effect of adding fit entities without changing the 240-entity evaluation panel."""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.m2_calibration_study import DESIGN, DIM, K, align, cf, lto, save_rows, unit  # noqa: E402
from scripts.m2_dev_pairs import PLAN, SEEDS, Row, check, manifest, sha256_json  # noqa: E402

PANEL = 240
SIZES = (PANEL, 4 * PANEL)
GROUP = np.tile(np.repeat(np.arange(3), PANEL // 3), 4)
TARGET = np.arange(4 * PANEL) % 10 == 0
FOLDS = np.concatenate([cf.stratified_folds([f"entity-{i}" for i in range(start, stop)],
                        GROUP[start:stop].tolist(), PLAN["study"], K)
                        for start, stop in [(0, PANEL), SIZES]])


def contrasts(block: int, rho: float):
    """One independent lag-free calibration draw and three paired signal levels per block."""
    seed = [PLAN["simulation_seed"], block]
    rng = np.random.default_rng(seed)
    shape = (len(GROUP), DIM)
    u = unit(rng.normal(size=shape))
    t = rng.normal(size=shape)
    v = unit(t - (t*u).sum(axis=1, keepdims=True) * u)
    rotations = np.stack([np.linalg.qr(rng.normal(size=(DIM, DIM)))[0] for _ in range(6)])
    scale = np.asarray(DESIGN["noise_norm"])[GROUP, None] / np.sqrt(DIM)
    for stream, angles in [(1, [0]), (2, PLAN["simulation_angles"])]:
        draws = np.stack([np.random.default_rng([*seed, stream, s]).normal(size=(2, *shape)) for s in SEEDS])
        a = unit(u + scale * draws[:, 0]) @ rotations[:3]
        noise = scale * (rho * draws[:, 0] + np.sqrt(1-rho**2) * draws[:, 1])
        for angle in angles:
            truth = u.copy()
            truth[TARGET] = np.cos(angle)*u[TARGET] + np.sin(angle)*v[TARGET]
            b = unit(truth + noise) @ rotations[3:]
            yield angle, a, b


def simulate(job: tuple[int, float]) -> tuple[np.ndarray, np.ndarray]:
    block, rho = job
    measurements, diagnostics = [], []
    for _, a, b in contrasts(block, rho):
        for size in SIZES:
            dist, diag = align(a[:, :size], b[:, :size], FOLDS[:size])
            measurements.append(dist[:PANEL])
            diagnostics.append(diag)
    return np.stack(measurements).reshape(4, 2, PANEL, 9), np.stack(diagnostics).reshape(4, 2, 9, K, -1)


def summary(distances: np.ndarray, rho: float) -> list[Row]:
    rows = []
    delta = np.median(distances[..., :3], axis=-1)
    mask = TARGET[:PANEL]
    for j, angle in enumerate(PLAN["simulation_angles"], 1):
        for method in ("within6", "paired3"):
            flags = []
            for block in range(len(delta)):
                pair = []
                for index in range(2):
                    noise = (delta[block, 0, index] if method == "paired3" else
                             np.median(distances[block, j, index, :, 3:], axis=1))
                    result = lto(delta[block, j, index], noise, GROUP[:PANEL], verify=block == 0)
                    pair.append(np.stack([result["q_call"], result["sed_call"]]))
                flags.append(np.stack(pair))
            rates = np.stack(flags)
            for group, select in (("all", np.ones(PANEL, bool)), ("target", mask), ("other", ~mask)):
                for k, rule in enumerate(("Q95", "SED2")):
                    values = rates[:, :, k, :][:, :, select].mean(axis=-1)
                    diff = values[:, 1] - values[:, 0]
                    rows.append({"rho": rho, "angle": angle, "method": method, "group": group, "rule": rule,
                                 "blocks": len(diff), "denominator": int(select.sum()),
                                 "original": values[:, 0].mean(), "extended": values[:, 1].mean(),
                                 "difference": diff.mean(), "paired_mcse": diff.std(ddof=1)/np.sqrt(len(diff))})
    return rows


def run(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=False)
    check(len(GROUP) == len(FOLDS) == len(TARGET) == 960, "Pool size")
    rows = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        for rho in PLAN["simulation_rho"]:
            jobs = [(block, rho) for block in range(PLAN["simulation_blocks"])]
            values = list(pool.map(simulate, jobs))
            d, diag = (np.stack(items) for items in zip(*values))
            np.savez(out / f"rho_{rho}.npz", distances=d, diagnostics=diag, folds=FOLDS, buckets=GROUP, target=TARGET)
            rows.extend(summary(d, rho))
            print("rho", rho, "done", flush=True)
    save_rows(out / "anchor_summary.csv", rows)
    manifest(out, ["scripts/m2_anchor_pool.py", "scripts/m2_calibration_study.py", "scripts/m2_dev_pairs.py",
                   "scripts/m2_graph_controls.py", "src/drift/crossfit.py", "research_notes/M2-B-20261212/design.json"],
             {"data_hash": sha256_json([PLAN["simulation_seed"], GROUP.tolist(), TARGET.tolist(), FOLDS.tolist()])},
             synthetic_only=True, sizes=SIZES, panel=PANEL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
