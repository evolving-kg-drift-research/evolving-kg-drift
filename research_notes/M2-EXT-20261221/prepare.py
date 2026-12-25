"""E1. Public archives are read in place. Never extract archive paths."""

from __future__ import annotations

import json
import tarfile
import zipfile
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from external import (
    Graph,
    SETS,
    OUT,
    ARMS,
    ROOT,
    a,
    allocate,
    controls,
    dump,
    graph,
    require,
    sha,
)

PINS = {
    "WN18RR.tar.gz": "1eb9152f804c140d163462c0d49f65e5a0b30ab5fbb375c5e3353c11a6249060",
    "dataset.zip": "9c77b3f021d2b9c6f8138ee38aed3a4ac5f698a2eaf6ccae151f9d35b33b36c2",
}


def snapshot(folder: Path, name: str, g: Graph) -> Graph:
    d = folder / name
    d.mkdir()
    table = pa.table(
        dict(
            zip(
                ("subject_id", "relation_id", "object_id"),
                zip(*g["triples"], strict=True),
                strict=True,
            )
        )
    )
    pq.write_table(table, d / "edges.parquet", compression="NONE")
    dump(d / "entities.json", g["entities"])
    dump(d / "relations.json", g["relations"])
    counts = Counter(r for _, r, _ in g["triples"])
    data = dict(
        name=name,
        entities=len(g["entities"]),
        edges=len(g["triples"]),
        relations=len(counts),
        loops=sum(h == t for h, _, t in g["triples"]),
        top2=counts.most_common(2),
        buckets=Counter(map(a.cf.degree_bucket, g["degree"])),
        delta=allocate(counts),
        hashes={f.name: sha(f) for f in d.iterdir()},
    )
    dump(d / "snapshot.json", data)
    return data


def load(folder: Path, name: str, info: Graph) -> Graph:
    d = folder / name
    for file in ("edges.parquet", "entities.json", "relations.json"):
        require(sha(d / file) == info["hashes"][file], "input changed")
    data = pq.read_table(d / "edges.parquet").to_pydict()
    g = graph(
        list(
            zip(
                *(data[k] for k in ("subject_id", "relation_id", "object_id")),
                strict=True,
            )
        )
    )
    for field in ("entities", "relations"):
        require(
            g[field] == json.loads((d / f"{field}.json").read_bytes()),
            "mapping mismatch",
        )
    return g


def witness(graphs: dict[str, Graph], meta: Graph) -> Graph:
    return {
        "graphs": {k: a.sha256_json(graphs[k]["triples"]) for k in ARMS},
        "targets": {k: a.sha256_json(v["targets"]) for k, v in meta.items()},
    }


def prepare(folder: Path) -> None:
    folder.mkdir()
    archives = OUT / "archives"
    sources = {}
    for file, pin in PINS.items():
        rec = json.loads((archives / (file + ".json")).read_bytes())
        require(
            sha(archives / file) == pin == rec["sha256"]
            and rec["source"]
            in (ROOT / "amendments/AMEND-2026-012.yaml").read_text(encoding="utf8"),
            "archive mismatch",
        )
        sources[file] = rec
    catalog = {}
    with (
        tarfile.open(archives / "WN18RR.tar.gz") as tf,
        zipfile.ZipFile(archives / "dataset.zip") as z,
    ):
        for ds in SETS:
            rows = []
            for k in range(1 if ds == "WN18RR" else 5):
                if ds == "WN18RR":
                    member = tf.extractfile("train.txt")
                    if member is None:
                        raise ValueError("missing WN18RR train")
                    payload = member.read()
                else:
                    payload = z.read(f"data/{ds}/{k}/train.txt")
                rows.extend(
                    tuple(line.split("\t"))
                    for line in payload.decode("utf8").splitlines()
                )
                g = graph(rows)
                if k in (0, 4):
                    name = ds if k == 0 else ds + "_S5"
                    catalog[name] = snapshot(folder, name, g)
                    print(
                        name,
                        len(rows),
                        len(g["entities"]),
                        len(g["relations"]),
                        flush=True,
                    )
    checks = {}
    for ds in SETS:
        base = load(folder, ds, catalog[ds])
        for stage, num in [("E3", 16), ("E2", 2)]:
            domain = f"ext-v1|{stage}|{ds}"
            for b in range(num):
                checks[f"{domain}|{b}"] = witness(*controls(base, domain, b))
                print(domain, b, "OK", flush=True)
    dump(
        folder / "catalog.json", dict(sources=sources, snapshots=catalog, checks=checks)
    )


if __name__ == "__main__":
    prepare(OUT / "e1")
