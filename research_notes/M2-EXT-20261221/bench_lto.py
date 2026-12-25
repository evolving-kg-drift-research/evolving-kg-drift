"""One-thread timing on synthetic arrays. Does not consume outcome data."""

from __future__ import annotations

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from external import OUT, a, dump, lto, sha, require
from execute import catalog, finish
from evaluate import verify_score
import json


def bench(folder: Path) -> None:
    folder.mkdir()
    data = catalog()
    cases = {"fixture": [1334, 1333, 1333]}
    cases.update(
        {
            ds: list(snapshot["buckets"].values())
            for ds, snapshot in data["snapshots"].items()
        }
    )
    stats = {}
    for name, counts in cases.items():
        rng = np.random.default_rng(101)
        b = np.repeat([0, 1, 2], counts)
        d, x = rng.random((2, len(b)))
        mg = a.merged_group_array(b)
        times = []
        for i in range(8):
            t = perf_counter()
            out = lto(d, x, mg)
            if i:
                times.append(perf_counter() - t)
        verify_score(out, b)
        row = dict(n=len(b), seconds=times, median=float(np.median(times)))
        if name == "fixture":
            t = perf_counter()
            old = a.cf.entity_scores(d, x, b, 50, 1e-4)
            row["reference_s"] = perf_counter() - t
            for k, ref in (("sed_plus", "sed_plus"), ("r", "signed_excess")):
                require(np.array_equal(old[ref], out[k]), "reference mismatch")
            row["ratio"] = row["reference_s"] / row["median"]
        stats[name] = row
    dump(folder / "timing.json", stats)
    reg = json.loads((OUT / "e1" / "registration.json").read_bytes())
    reg["experiment_id"] = folder.name
    reg["stage"] = "engineering_fixture"
    reg["seed"] = 101
    reg["config"] = dict(
        program=sha(Path(__file__)),
        reference=sha(Path(a.cf.__file__)),
        lto=sha(Path(__file__).with_name("external.py")),
        dimensions=cases,
        seed=101,
    )
    reg["inputs"]["config_hash"] = a.sha256_json(reg["config"])
    reg["access"] = dict(
        state="dev", actor_or_runner="bench_lto.py", timestamp=a.utc_now_iso()
    )
    finish(folder, reg)
    print(stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    args = parser.parse_args()
    require(args.folder.isidentifier(), "run name")
    bench(OUT / args.folder)
