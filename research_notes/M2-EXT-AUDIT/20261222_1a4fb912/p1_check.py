"""Recompute all archived P1 strata without invoking any training or ingestion module."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from audit import E, EXT, INT, OUT, P, digest, get, put
from measure import checked, graph


def verify(mask, g, z, expected):
    bucket = g["bucket"]
    split = g["d"] > g["u"]
    summaries = []
    for ix in (mask, mask & ~split, mask & split):
        cells = [ix & (bucket == k) for k in range(3)]
        n = np.array([np.count_nonzero(c) for c in cells])
        if min(n) == 0:
            assert expected == dict(missing=True, n=n.tolist())
            return None
        summaries.append((n, np.stack([z[:, c].mean(axis=1) for c in cells])))
    n, m = map(np.array, zip(*summaries, strict=True))
    np.testing.assert_array_equal(n, expected["n"])
    np.testing.assert_allclose(m.mean(axis=2), expected["means"], rtol=0, atol=1e-12)
    descending = (np.diff(m, axis=1) < 0).all(axis=1)
    assert descending.sum(axis=1).tolist() == expected["descending"]
    gap = m[:, 0]-m[:, 2]
    mix_weights = n[1:]/n[0]
    within = mix_weights[:, [0, 2]].mean(axis=1) @ gap[1:]
    mix = (mix_weights[:, 0]-mix_weights[:, 2]) @ m[1:, [0, 2]].mean(axis=1)
    np.testing.assert_allclose(within+mix, gap[0], atol=1e-12, rtol=0)
    means = np.stack([*gap, within, mix])
    values = means.mean(axis=1)
    half = 2.13144955*means.std(axis=1, ddof=1)/4
    np.testing.assert_allclose(np.column_stack([values, values-half, values+half]),
                               [*expected["gap"], expected["within"], expected["mix"]], atol=1e-12, rtol=0)
    reversals = int(((gap[0] < 0) & descending[1] & descending[2]).sum())
    assert reversals == expected["reversals"]
    return reversals


def main():
    refs = get(OUT/"verified.json")["hashes"]
    p1 = get(checked(P/"p1.json", refs))
    results = {}
    for ds in EXT+INT:
        f = E/"e1"/ds/"edges.parquet" if ds in EXT else (
            Path("outputs/m1_prod_dryrun_20261210/snapshots")/ds/"snapshot_edges.parquet")
        rows = pq.ParquetFile(checked(f, refs)).read(columns=["subject_id", "relation_id", "object_id"]).to_pylist()
        ids = sorted({row[k] for row in rows for k in ("subject_id", "object_id")})
        g = graph(ds)
        assert np.array_equal([hashlib.sha256(v.encode()).hexdigest() for v in ids], g["token"])
        loops = {r["subject_id"] for r in rows if r["subject_id"] == r["object_id"]}
        split = np.array([hashlib.sha256(("split|"+v).encode()).digest()[0] % 2 for v in ids])
        masks = dict(all=g["d"] > 0, no_loop=~np.isin(ids, list(loops)), half0=split == 0, half1=split == 1)
        if ds == "WN18RR":
            for r in sorted({v["relation_id"] for v in rows}):
                omit = {v[k] for v in rows if v["relation_id"] == r for k in ("subject_id", "object_id")}
                masks["without_"+r] = ~np.isin(ids, list(omit))
        for name, checks in p1.items():
            if not name.startswith(ds+"/"):
                continue
            file = P/((ds if ds in EXT else name.replace("/", "_"))+".npy")
            z = np.load(checked(file, refs), allow_pickle=False)
            assert set(masks) == set(checks)
            results[name] = {key: verify(mask, g, z if ds in EXT else z[:, 0], checks[key])
                             for key, mask in masks.items()}
    assert len(results) == 15
    print(sum(map(len, results.values())), results["WN18RR/E3"])
    put(OUT/"p1_check.json", dict(reversals=results, inputs=digest(OUT/"verified.json"),
                                 code=digest(Path(__file__))))


if __name__ == "__main__":
    main()
