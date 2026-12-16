"""Post-hoc numerical checks. Replay the zero-effect stress cells with the repository WCB implementation."""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from scripts.m2_b3 import CFG, PLAN, Row, check, finish, sha256_file, sha256_json
from scripts.m2_b35_inference import CASES, DESIGN, SPEC
from scripts.m2_b35_panel import DEPS, dev_panel, save_rows, within
from statistics.two_way_fixed_effects import fit_two_way_fe, wild_cluster_bootstrap

PARENTS = {"inference": "9a7da546d64dc9c2f705fb3df6d816739e436773f90d59e70c030b693baaf1e0",
           "panel": "9f89645aa2ff6fede450b670033dd00789594220f65329f06b4d92f62e8f9549"}
DRAWS = CFG["m4_evaluation_and_stats"]["wcb_draws"]


def replay(job: tuple[int, np.ndarray, np.ndarray, np.ndarray]) -> list[Row]:
    i, q, t, head = job
    seed = DESIGN["seed"]
    rng = np.random.default_rng([seed, i])
    nh, nt = head.max()+1, t.max()+1
    h = rng.choice([-1., 1.], (nh, nt+1))
    local = rng.choice([-1., 1.], len(q))
    x = (h[head, t]+h[head, t+1]+np.sqrt(2)*local)/2
    qfe = rng.choice([-1., 1.], q.max()+1)[q]
    tfe = rng.choice([-1., 1.], nt)[t]
    independent = rng.choice([-1., 1.], (nh, nt+1))[head, t+1]
    u = rng.choice([-1., 1.], nt+1)
    coin = rng.random(len(q))
    slope = rng.choice([-1., 1.], nt)[t]
    webb = int(np.random.default_rng([seed, i, 2]).integers(1, 2**31))
    rows = []
    for case in CASES:
        shock = slope if case == CASES[0] else (u[t]+u[t+1])/np.sqrt(2)
        noise = h[head, t+1] if case == CASES[2] else independent
        p = .5+(.03*(qfe+tfe)+.025*noise+.01*shock*x)/.9
        rr = np.where(coin < p, 1., .1)
        fit = fit_two_way_fe(rr, x, q, t)
        small, large = [wild_cluster_bootstrap(fit, t, n_draws=n, seed=webb) for n in (DESIGN["webb_draws"], DRAWS)]
        rows.append(dict(block=i, scenario=case, p_small=small, p_large=large))
    return rows


def run(root: Path, out: Path) -> None:
    for name, digest in PARENTS.items():
        path = root / name / "manifest.json"
        check(sha256_file(path) == digest, "Unexpected parent")
        for k, expected in json.loads(path.read_bytes())["artifacts"]["hashes"].items():
            check(sha256_file(path.parent / k) == expected, "Changed input")
    out.mkdir(parents=True, exist_ok=False)
    metrics = []
    with (root / "panel/replicas.csv").open() as f:
        records = list(csv.DictReader(f))
    for key in ("replica_A_sed", "replica_B_sed", "replica_A_pseudo", "replica_B_pseudo"):
        levels: dict[str, set[float]] = defaultdict(set)
        for r in records:
            levels[r["query"]].add(float(r[key]))
        metrics.append(dict(score=key, n_queries=len(levels), varying_raw=sum(len(v)>1 for v in levels.values()),
                            positive_rows=sum(float(r[key])>0 for r in records)))
    save_rows(out / "raw_support.csv", metrics)
    names, tids, z, source = dev_panel()
    q, t, heads = (np.unique(col, return_inverse=True)[1] for col in (names, tids, [s.split("|")[0] for s in names]))
    x, pseudo, y = within(z, q, t).T
    # Paired cluster influence resampling on the same rows. This spread is descriptive only.
    influences = []
    for col in (x, pseudo):
        xs = col/col.std()
        residual = y-xs*(xs@y)/(xs@xs)
        influences.append(np.bincount(t, weights=xs*residual)/(xs@xs))
    points = np.array([-np.sqrt(1.5), -1, -np.sqrt(.5), np.sqrt(.5), 1, np.sqrt(1.5)])
    v = np.random.default_rng(CFG["m4_evaluation_and_stats"]["wcb_seed"]).choice(points, (DRAWS, t.max()+1))
    np.savez(out / "joint.npz", scores=np.stack(influences), paired_draws=v@np.stack(influences).T)
    with (root / "inference/blocks.csv").open() as f:
        baseline = {(int(r["block"]), r["scenario"]): float(r["p_zero"]) for r in csv.DictReader(f)
                    if float(r["effect"]) == 0}
    with ProcessPoolExecutor(max_workers=6) as pool:
        jobs = [(i, q, t, heads) for i in range(DESIGN["blocks"])]
        rows = [r for block in pool.map(replay, jobs) for r in block]
    check(len(rows) == len(baseline) and all(baseline[r["block"], r["scenario"]] == r["p_small"]
                                            for r in rows), "Bootstrap implementation mismatch")
    save_rows(out / "replay.csv", rows)
    finish(out, "B3.5-recheck", "scripts/m2_b35_recheck.py", [source, PARENTS, PLAN],
           query_hash=sha256_json(list(zip(names.tolist(), tids.tolist()))), parents=PARENTS,
           extra_files=DEPS+["scripts/m2_b35_panel.py", "scripts/m2_b35_inference.py", SPEC])


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
