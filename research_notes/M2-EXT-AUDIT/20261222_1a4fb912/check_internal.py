"""WSL2 independent B1 measurement parity using only hash-bound local inputs."""
from __future__ import annotations

import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from audit import B, INT, NEG, OUT, P, digest, get, put
from measure import checked, crossfit, graph, median_distance


def main():
    refs = get(OUT / "verified.json")["hashes"]
    cf = crossfit(refs)
    errors = {}
    pair = get(checked(B/"manifest.json", refs))["config"]["pairs"]
    all_targets = set()
    for ds in INT:
        file = Path("outputs/m1_prod_dryrun_20261210/snapshots") / ds / "snapshot_edges.parquet"
        rows = pq.ParquetFile(checked(file, refs)).read(columns=["subject_id", "object_id"]).to_pydict()
        ids = sorted(set(rows["subject_id"]) | set(rows["object_id"]))
        g = graph(ds)
        assert np.array_equal([hashlib.sha256(v.encode()).hexdigest() for v in ids], g["token"])
        folds = cf.stratified_folds(ids, g["bucket"].tolist(), ds+"->"+pair[ds], 5)
        for family in NEG:
            for rep in "AB":
                key = f"{ds}_{family}_{rep}"
                z = np.load(checked(P / (key + ".npy"), refs), allow_pickle=False)
                checks = []
                for block in range(16):
                    with np.load(checked(B/f"{key}_{block}.npz", refs), allow_pickle=False) as p:
                        meta = json.loads(p["meta"].item())
                        ix = [i for i, tier in enumerate(meta["tiers"]) if tier == "direct_target"]
                        assert len(ix) == 12 and {ids[i] for i in ix} == set(meta["targets"])
                        all_targets.update(meta["targets"])
                        delta = median_distance(cf, p["0_base"], p["1_base"], folds)
                        growth = median_distance(cf, p["6_base"], p["6_growth"], folds)
                        errors_here = [float(abs(delta-z[block, 0]).max()), float(abs(growth-z[block, 1]).max())]
                        assert max(errors_here) < 1e-9
                        assert np.array_equal(growth > p["growth"][:, 3], z[block, 2])
                        checks.append(errors_here)
                errors[key] = checks
                print(key, np.max(checks), flush=True)
    put(OUT / "internal_check.json", dict(python=platform.python_version(), numpy=np.__version__,
        maximum_errors=errors, targets=len(all_targets), inputs=digest(OUT / "verified.json"),
        scope="checkpoint parity only, not training reproduction"))


if __name__ == "__main__":
    main()
