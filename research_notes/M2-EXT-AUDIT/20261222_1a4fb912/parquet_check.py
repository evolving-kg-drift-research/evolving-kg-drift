"""Run in WSL2. Build a read-only-derived graph cache for the two analyses."""
from __future__ import annotations

import hashlib
import tarfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow
import pyarrow.parquet as pq

from audit import E, EXT, INT, OUT, digest, get, hj, put


def design(triples, ds):
    nei, inc = defaultdict(set), defaultdict(list)
    for h, r, t in triples:
        nei[h].add(t)
        nei[t].add(h)
        inc[h].append((r, 1))
        inc[t].append((r, 0))
    ids = sorted(inc)
    deg = {v: len(inc[v]) for v in ids}
    d = np.array(list(deg.values()))
    bucket = np.digitize(d, [3, 6])
    rel = sorted({r for _, r, _ in triples})
    freq = Counter(r for _, r, _ in triples)
    lookup = {r: i for i, r in enumerate(rel)}
    D = np.column_stack([np.ones(len(d)), np.log1p(d), np.eye(11)[np.minimum(d, 11)-1]])
    N, R, nr = [], [], []
    for v in ids:
        a = np.log1p([deg[t] for t in sorted(nei[v])])
        counts = Counter(r for r, _ in inc[v])
        p = np.array(list(counts.values()), float) / deg[v]
        s = np.zeros(2*len(rel))
        for r, direction in inc[v]:
            s[2*lookup[r]+direction] += 1/deg[v]
        nr.append(len(counts))
        N.append([np.log1p(len(nei[v])), 1-len(nei[v])/deg[v], float(len(nei[v]) < deg[v]),
                  a.mean(), np.median(a), a.min(), a.max(), a.std()])
        R.append([np.log1p(len(counts)), np.sum(p*p), np.mean([np.log1p(freq[r]) for r, _ in inc[v]]),
                  s[1::2].sum(), *s])
    fold = np.empty(len(d), int)
    for k in range(3):
        ix = sorted(np.flatnonzero(bucket == k), key=lambda j: hashlib.sha256(("P2|"+ids[j]).encode()).digest())
        fold[ix] = np.arange(len(ix)) % 5
    if ds in EXT:
        assert ids == get(E / "e1" / ds / "entities.json")
        assert lookup == get(E / "e1" / ds / "relations.json")
    return ids, dict(D=D, N=np.array(N), R=np.array(R), d=d, nr=np.array(nr), fold=fold, bucket=bucket,
                     u=np.array([len(nei[v]) for v in ids]), md=np.array([np.median([deg[t] for t in nei[v]]) for v in ids]),
                     token=np.array([hashlib.sha256(v.encode()).hexdigest() for v in ids]))


def main():
    refs = get(OUT / "verified.json")["hashes"]
    report, graphs, folds, caches = {}, {}, {}, {}
    for ds in (*EXT, *INT, "T03", "T06"):
        folder = E / "e1" / ds if ds in EXT else Path("outputs/m1_prod_dryrun_20261210/snapshots") / ds
        path = folder / ("edges.parquet" if ds in EXT else "snapshot_edges.parquet")
        assert digest(path) == refs[path.as_posix()]
        rows = pq.ParquetFile(path).read().to_pylist()
        triples = sorted((r["subject_id"], r["relation_id"], r["object_id"]) for r in rows)
        assert len(set(triples)) == len(rows) and all(all(x) for x in triples)
        graphs[ds] = set(triples)
        meta = folder / ("snapshot.json" if ds in EXT else "snapshot_manifest.yaml")
        info = get(meta)
        if ds in EXT:
            assert digest(meta) == refs[meta.as_posix()]
            for name in ("edges.parquet", "entities.json", "relations.json"):
                assert digest(folder / name) == info["hashes"][name] == refs[(folder / name).as_posix()]
            if ds == "WN18RR":
                archive = E / "archives/WN18RR.tar.gz"
                assert digest(archive) == refs[archive.as_posix()]
                with tarfile.open(archive) as tf:
                    raw = tf.extractfile("train.txt").read()
            else:
                archive = E / "archives/dataset.zip"
                assert digest(archive) == refs[archive.as_posix()]
                with zipfile.ZipFile(archive) as z:
                    raw = z.read(f"data/{ds}/0/train.txt")
            assert sorted(tuple(t.split("\t")) for t in raw.decode().splitlines()) == triples
        else:
            assert info["snapshot_id"] == ds and info["edge_count"] == len(rows)
            assert all(r["snapshot_id"] == ds for r in rows)
            assert info["edges_sha256"] == hj(rows)
            assert info["snapshot_manifest_hash"] == hj({k: v for k, v in info.items() if k != "snapshot_manifest_hash"})
        report[ds] = dict(edges=len(rows), cutoff=info.get("cutoff_utc"), meta_sha=digest(meta))
        if ds not in EXT + INT:
            continue
        ids, data = design(triples, ds)
        folds[ds] = dict(zip(ids, data["fold"].tolist()))
        report[ds].update(entities=len(ids), cross_edges=sum(folds[ds][h] != folds[ds][t] for h, _, t in triples))
        caches[ds] = data
    for x, y in [("FACT", "RELATION"), ("T01", "T02"), ("T02", "T05"), ("T01", "T05")]:
        ids = folds[x].keys() & folds[y].keys()
        report[x+"+"+y] = dict(ids=len(ids), triples=len(graphs[x] & graphs[y]),
                              different_fold=sum(folds[x][v] != folds[y][v] for v in ids))
    print(report, flush=True)
    for ds, data in caches.items():
        target = OUT / (ds+".npz")
        with target.open("xb") as f:
            np.savez_compressed(f, **data)
        report[ds]["cache_sha"] = digest(target)
    put(OUT / "parquet.json", dict(pyarrow=pyarrow.__version__, graphs=report, inputs=digest(OUT / "verified.json")))


if __name__ == "__main__":
    main()
