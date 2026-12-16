"""B3.4 fresh T01 full permutations, fixed 4 pilot + 12 evaluation blocks."""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from scripts.m2_b3 import PLAN, SEEDS, binding, check, finish
from scripts.m2_b32_growth import old_fit
from scripts.m2_dev_pairs import fit, sha256_json

N_PILOT = 4
N_EVAL = 12
ARMS = ("cal0", "cal1", "eval0", "both", "paired10")


def permutations(block: int, size: int) -> dict[str, list[int]]:
    return {arm: sorted(range(size), key=lambda i: sha256_json([PLAN["study"], "B34", block, arm, i]))
            for arm in ARMS[:4]}


def run(out: Path) -> None:
    g = old_fit("T01")
    perms = [permutations(i, len(g["entities"])) for i in range(N_PILOT + N_EVAL)]
    check(len({tuple(ids) for block in perms for ids in block.values()}) == 4*len(perms), "Reused stream")
    out.mkdir(parents=True, exist_ok=False)
    (out / "permutations.json").write_text(json.dumps(perms, sort_keys=True))
    with ProcessPoolExecutor(max_workers=10) as pool:
        for begin, end in ((0, N_PILOT), (N_PILOT, len(perms))):
            jobs = [(dict(g, permutations=perms[i]), arm, seed, (400,))
                    for i in range(begin, end) for arm in ARMS for seed in SEEDS]
            it = pool.map(fit, jobs)
            for i in range(begin, end):
                results = {}
                for _ in range(len(ARMS)*len(SEEDS)):
                    a, s, checkpoint = next(it)
                    w = checkpoint[400]
                    check(w.shape == (len(g["entities"]), 64) and np.isfinite(w).all(), "Checkpoint")
                    results[f"{a}_{s}"] = w
                check(len(results) == 15, "Duplicate fit")
                np.savez(out / f"block_{i:02d}.npz", **results)
                print("pilot" if i < N_PILOT else "evaluation", i, flush=True)
    finish(out, "B3.4-fit", "scripts/m2_b34_fit.py", [g, perms], **binding([g]),
           permutations=sha256_json(perms), extra_files=["scripts/m2_b32_growth.py"], parent=PLAN["fit_parent"])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
