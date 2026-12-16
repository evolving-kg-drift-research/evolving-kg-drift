"""Two fresh three-seed replications on previously exposed Dev inputs, without access to RR."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from scripts.m2_b3 import PLAN, SEEDS, Row, batch, binding, check, finish, graph
from scripts.m2_dev_pairs import BASE, sha256_file, sha256_json, source

SIDS = ("T01", "T02", "T03")
DOMAINS = ("replica_A", "replica_B")


def graphs() -> dict[str, Row]:
    result = {s: graph(source(s)[0]) for s in SIDS[:2]}
    # source() verifies the B2-bound root Dev manifest. T03 is the next chronological record.
    m = json.loads((BASE / "stage_4_10_to_4_18_manifest.json").read_bytes())
    info = m["snapshots"][2]
    p = BASE / "snapshots/T03/snapshot_edges.parquet"
    meta = json.loads((p.parent / "snapshot_manifest.yaml").read_bytes())
    check(sha256_file(p) == PLAN["t03"] == p.with_suffix(".parquet.sha256").read_text().split()[0], "T03 bytes")
    check(info["snapshot_id"] == "T03" and meta["cutoff_utc"] == info["cutoff_utc"]
          and meta["boundary_sha256"] == m["boundary_sha256"]
          and sha256_json({k: v for k, v in meta.items() if k != "snapshot_manifest_hash"})
          == meta["snapshot_manifest_hash"], "T03 manifest")
    rows = pq.read_table(p).to_pylist()
    check(sha256_json(rows) == info["edges_sha256"] == meta["edges_sha256"] and
          all(r["snapshot_id"] == "T03" for r in rows), "T03 edges")
    result["T03"] = graph(sorted((r["subject_id"], r["relation_id"], r["object_id"]) for r in rows))
    check(len(rows) == info["edges"] and len(result["T03"]["entities"]) == info["nodes"], "T03 counts")
    return result


def run(out: Path) -> None:
    data = graphs()
    out.mkdir(parents=True, exist_ok=False)
    jobs = [(f"{d}_{sid}", g, seed, True, True, d) for d in DOMAINS for sid, g in data.items() for seed in SEEDS]
    arrays = batch(jobs)
    for sid in SIDS:
        for seed in SEEDS:
            check(not np.array_equal(arrays[f"replica_A_{sid}_{seed}"], arrays[f"replica_B_{sid}_{seed}"]),
                  "Identical replicates")
    np.savez(out / "weights.npz", **arrays)
    finish(out, "B3.5-fit", "scripts/m2_b35_replicas.py", [data, DOMAINS], **binding(list(data.values())))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
