"""B3.4 estimate paired uncertainty at the block level, keeping controls separate from evaluation."""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from scripts.m2_anchor_pool import FOLDS, GROUP, PANEL, TARGET, contrasts
from scripts.m2_b3 import PLAN, SEEDS, Row, binding, check, finish
from scripts.m2_b32_growth import old_fit, panel
from scripts.m2_b34_fit import N_EVAL, N_PILOT, permutations
from scripts.m2_calibration_study import AlignmentUnavailable, align, lto, save_rows
from scripts.m2_dev_measure import groups, roles
from scripts.m2_dev_pairs import PLAN as B2
from scripts.m2_dev_pairs import sha256_file, sha256_json

SELF = "scripts/m2_b34_calibrate.py"
EXTRA = ["scripts/m2_anchor_pool.py", "scripts/m2_b32_growth.py", "scripts/m2_b34_fit.py"]


def block_rows(block: int, stage: str, scenario: str, samples: dict[str, np.ndarray],
               buckets: np.ndarray, target: np.ndarray, strata: bool) -> list[Row]:
    merged = groups(buckets)
    ref = np.median(samples["ref"][:, :3], axis=1)
    output = []
    baseline: dict[str, Row] = {}
    for treatment, d in samples.items():
        if treatment == "ref":
            continue
        delta = np.median(d[:, :3], axis=1)
        for method, null in [("within6", np.median(d[:, 3:], axis=1)), ("paired3", ref)]:
            scores = lto(delta, null, merged)
            if treatment == "zero":
                baseline[method] = scores
            for group, mask in (("all", np.ones(len(target), bool)), ("target", target), ("other", ~target)):
                for b in ((-1, 0, 1, 2) if strata else (-1,)):
                    idx = mask if b == -1 else mask & (buckets == b)
                    check(bool(idx.any()), "Empty stratum")
                    flags, old = scores["q_call"][idx], baseline[method]["q_call"][idx]
                    output.append(dict(block=block, stage=stage, scenario=scenario, treatment=treatment,
                                       group=group, bucket=b, n=int(idx.sum()), method=method,
                                       q=float(flags.mean()), new=float((flags & ~old).mean()),
                                       lost=float((~flags & old).mean()), sed2=float(scores["sed_call"][idx].mean()),
                                       zeros=float((scores["sed"][idx] == 0).mean()),
                                       mean_sed=float(scores["sed"][idx].mean())))
    return output


def summary(rows: list[Row]) -> list[Row]:
    by_cell: dict[tuple, dict[int, Row]] = defaultdict(dict)
    keys = ("stage", "scenario", "treatment", "group", "bucket", "n")
    for row in rows:
        k = tuple(row[col] for col in keys)
        v = by_cell[k].setdefault(row["block"], {})
        check(row["method"] not in v, "Duplicate block contribution")
        v[row["method"]] = row
    results = []
    for k, blocks in by_cell.items():
        for metric in ("q", "new", "lost", "sed2", "zeros", "mean_sed"):
            a, b = np.array([[x["within6"][metric], x["paired3"][metric]] for x in blocks.values()]).T
            diff = b-a
            sd = float(diff.std(ddof=1)) if len(a) > 1 else None
            results.append(dict(**dict(zip(keys, k)), metric=metric, blocks=len(a), within6=a.mean(), paired3=b.mean(),
                                difference=diff.mean(), paired_mcse=None if sd is None else sd/math.sqrt(len(a)),
                                within6_mcse=None if sd is None else a.std(ddof=1)/math.sqrt(len(a)),
                                paired3_mcse=None if sd is None else b.std(ddof=1)/math.sqrt(len(a)),
                                planned_blocks_at_1pp=math.ceil((sd/.01)**2) if sd is not None and k[0] == "pilot"
                                and metric != "mean_sed" else None))
    return results


def sim_block(job: tuple[int, float]) -> tuple[list[Row], np.ndarray, np.ndarray]:
    i, rho = job
    samples, diagnostics = {}, []
    # Skip all previously used B2 latent draws. The second index of the seed vector identifies the block.
    stream = contrasts(PLAN["simulation_seed"] + i, rho)
    for name, (_, x, y) in zip(("ref", "zero", "weak", "strong"), stream):
        samples[name], diag = align(x[:, :PANEL], y[:, :PANEL], FOLDS[:PANEL])
        diagnostics.append(diag)
    rows = block_rows(i, "simulation", str(rho), samples, GROUP[:PANEL], TARGET[:PANEL], False)
    return rows, np.stack(list(samples.values())), np.stack(diagnostics)


def simulate(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        for rho in (0, .8):
            jobs = [(i, rho) for i in range(PLAN["simulation_blocks"])]
            output = list(pool.map(sim_block, jobs))
            rows.extend(row for block, _, _ in output for row in block)
            np.savez(out / f"rho_{rho}.npz", distances=np.stack([x[1] for x in output]),
                     diagnostics=np.stack([x[2] for x in output]), folds=FOLDS[:PANEL],
                     target=TARGET[:PANEL], buckets=GROUP[:PANEL])
    save_rows(out / "blocks.csv", rows)
    save_rows(out / "summary.csv", summary(rows))
    finish(out, "B3.4-simulation", SELF, [PLAN, FOLDS.tolist(), GROUP.tolist(), TARGET.tolist()],
           synthetic_only=True, extra_files=EXTRA)


def calibrate(fit: Path, out: Path) -> None:
    g = old_fit("T01")
    upstream = fit / "manifest.json"
    m = json.loads(upstream.read_bytes())
    check(m["scope"] == PLAN["scope"] and m["inputs"]["parent"] == PLAN["fit_parent"], "Wrong fit")
    for k, v in m["artifacts"]["hashes"].items():
        check(sha256_file(fit/k) == v, "Changed fit")
    perm = json.loads((fit/"permutations.json").read_bytes())
    check(perm == [permutations(i, 296) for i in range(N_PILOT + N_EVAL)] and
          m["inputs"]["data_hash"] == sha256_json([g, perm]), "Block binding")
    out.mkdir(parents=True, exist_ok=False)
    buckets, folds = panel(g, B2["study"] + "T01")
    target = roles(g, 10)["target"]
    rows, log, status = [], [], []
    raw = {"buckets": buckets, "folds": folds, "target": target}
    for i in range(len(perm)):
        stage = "pilot" if i < N_PILOT else "evaluation"
        samples, failures = {}, []
        with np.load(fit / f"block_{i:02d}.npz") as arrays:
            for name, a, b in (("ref", "cal0", "cal1"), ("zero", "eval0", "both"), ("high", "eval0", "paired10")):
                x, y = (np.stack([arrays[f"{k}_{s}"] for s in SEEDS]) for k in (a, b))
                audit: list[Row] = []
                try:
                    samples[name], _ = align(x, y, folds, audit)
                    raw[f"{i}_{name}"] = samples[name]
                except AlignmentUnavailable as exc:
                    failures.append(str(exc))
                finally:
                    log.extend(dict(stage=stage, block=i, contrast=name, **e) for e in audit)
        status.append(dict(stage=stage, block=i, available=int(not failures), reasons=" | ".join(failures)))
        if not failures:
            rows.extend(block_rows(i, stage, "T01", samples, buckets, target, True))
    np.savez(out / "distances.npz", **raw)
    for name, data in (("status", status), ("folds", log), ("blocks", rows), ("summary", summary(rows))):
        save_rows(out / f"{name}.csv", data)
    finish(out, "B3.4", SELF, [g, perm], fit_manifest=sha256_file(upstream),
           extra_files=EXTRA, **binding([g]))


if __name__ == "__main__":
    if sys.argv[1] == "simulate":
        simulate(Path(sys.argv[2]))
    else:
        calibrate(Path(sys.argv[1]), Path(sys.argv[2]))
