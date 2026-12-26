"""M2-B2 research only. Fit controlled TransE pairs on immutable, previously seen Dev inputs."""
from __future__ import annotations

import argparse
import json
import os
import platform
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from scripts.m2_graph_controls import CFG, CONFIG, SEEDS  # noqa: E402
from kge.contract import SnapshotDataset  # noqa: E402
from kge.model import TransEConfig, TransEModel  # noqa: E402
from kg_pipeline.hashing import get_git_info, sha256_file, sha256_json, utc_now_iso  # noqa: E402

DESIGN_PATH = ROOT / "research_notes/M2-B2-20261212/design.json"
PLAN = json.loads(DESIGN_PATH.read_bytes())
BASE = ROOT / PLAN["upstream"]
ARMS = (*PLAN["ablation"], "cal0", "cal1", "eval0", "fixed5", "fixed10", "paired5", "paired10")
Edge = tuple[str, str, str]
Row = dict[str, Any]


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def manifest(out: Path, files: list[str], inputs: Row, **extra: Any) -> None:
    commit, dirty = get_git_info(ROOT)
    check(commit != "unknown", "Missing git provenance")
    meta = {
        "experiment_id": out.name, "scope": PLAN["scope"], "scientific_certification": False,
        "protocol_version": "v1-draft", "git": {"commit": commit, "dirty_state": dirty},
        "code": {name: sha256_file(ROOT / name) for name in files},
        "inputs": {"config_hash": sha256_json([PLAN, CFG]), "design_sha256": sha256_file(DESIGN_PATH),
                   "backbone_config_sha256": sha256_file(CONFIG), "snapshot_hash": None, "query_hash": None,
                   "entity_map_hash": None, "relation_map_hash": None, **inputs},
        "seed": PLAN["simulation_seed"], "training_seeds": SEEDS,
        "environment": {"python": platform.python_version(), "os": platform.platform(), "numpy": np.__version__},
        "hardware": {"cpu": platform.machine(), "ram": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
                     if hasattr(os, "sysconf") else None},
        "artifacts": {"hashes": {p.name: sha256_file(p) for p in sorted(out.iterdir()) if p.is_file()}},
        "access": {"state": "dev", "timestamp": utc_now_iso(), "actor_or_runner": files[0]}, **extra,
    }
    with (out / "manifest.json").open("x", encoding="utf-8") as f:
        json.dump(meta, f, sort_keys=True, indent=2, allow_nan=False)


def source(sid: str) -> tuple[list[Edge], Row]:
    i = PLAN["snapshots"].index(sid)
    root = BASE / "stage_4_10_to_4_18_manifest.json"
    check(sha256_file(root) == PLAN["manifest_sha256"], "Dev manifest changed")
    m = json.loads(root.read_bytes())
    s = m["snapshots"][i]
    check(m["mode"] == "dev_dryrun" and s["snapshot_id"] == sid, "Unexpected snapshot")
    path = BASE / "snapshots" / sid / "snapshot_edges.parquet"
    binding = json.loads((path.parent / "snapshot_manifest.yaml").read_bytes())
    check(sha256_json({k: v for k, v in binding.items() if k != "snapshot_manifest_hash"})
          == binding["snapshot_manifest_hash"], "Snapshot metadata changed")
    digest = sha256_file(path)
    check(digest == PLAN["bytes_sha256"][i] == path.with_suffix(".parquet.sha256").read_text().split()[0],
          "Unbound snapshot bytes")
    rows = pq.read_table(path).to_pylist()
    check(sha256_json(rows) == s["edges_sha256"] == binding["edges_sha256"] and
          binding["boundary_sha256"] == m["boundary_sha256"] and s["cutoff_utc"] == binding["cutoff_utc"]
          and all(row["snapshot_id"] == sid for row in rows), "Semantic hash or cutoff mismatch")
    edges = sorted((r["subject_id"], r["relation_id"], r["object_id"]) for r in rows)
    check(len(set(edges)) == len(edges) == s["edges"] == binding["edge_count"], "Invalid edge inventory")
    return edges, s


def intervene(edges: list[Edge], degree: dict[str, int], sid: str) -> tuple[list[Edge], list[Edge]]:
    """Nested same-relation two-edge switches, balanced by target degree before measurement."""
    original, used, changes = set(edges), set(), []
    buckets = {e: int(d > 2) + int(d > 5) for e, d in degree.items()}
    slots = sorted((i for i, (_, r, _) in enumerate(edges) if r in PLAN["relations"]),
                   key=lambda i: sha256_json([PLAN["study"], sid, i]))
    options = []
    for i, j in combinations(slots, 2):
        h, r, t = edges[i]
        x, s, y = edges[j]
        if r == s and len({h, t, x, y}) == 4 and (h, r, y) not in original and (x, r, t) not in original:
            options.append((i, j))
    limits = [2 * round(p * len(edges) / 2) for p in PLAN["edge_fractions"]]
    scheduled = set()
    while len(changes) * 2 < limits[-1]:
        best = None
        for i, j in options:
            h, r, t = edges[i]
            x, _, y = edges[j]
            if t in used or y in used or h in used or x in used or t in scheduled or y in scheduled:
                continue
            b = len(changes) % 3
            cost = int(buckets[t] != b) + int(buckets[y] != b)
            if best is None or cost < best[0]:
                best = cost, i, j
                if not cost:
                    break
        check(best is not None, "Not enough disjoint valid switches")
        _, i, j = best
        changes.append((i, j))
        used.update((edges[i][2], edges[j][2]))
        scheduled.update((edges[i][0], edges[j][0]))
    variants = []
    for limit in limits:
        new = edges.copy()
        for i, j in changes[:limit // 2]:
            h, r, t = edges[i]
            x, _, y = edges[j]
            new[i], new[j] = (h, r, y), (x, r, t)
        check(len(set(new)) == len(edges) and len(set(new) - original) == limit and
              Counter((r, t) for _, r, t in edges) == Counter((r, t) for _, r, t in new),
              "Intervention changed degree or created duplicates")
        variants.append(new)
    return variants[0], variants[1]


def prepare(sid: str) -> Row:
    edges, binding = source(sid)
    data = SnapshotDataset.create(sid, edges)
    names = sorted(data.get_entity_mapping())
    check(len(names) == binding["nodes"], "Node count mismatch")
    degree = Counter(e for h, _, t in edges for e in (h, t))
    low, high = intervene(edges, degree, sid)
    permutations = {label: sorted(range(len(names)), key=lambda i: sha256_json([PLAN["study"], sid, label, i]))
                    for label in ("both", "cal0", "cal1", "eval0")}
    return {"sid": sid, "binding": binding, "entities": names, "degree": [degree[e] for e in names],
            "triples": edges, "low": low, "high": high, "permutations": permutations,
            "relations": data.get_relation_mapping()}


class CanonicalNegative(random.Random):
    """Map the sampled canonical entity to its physical row without changing the random stream."""

    def __new__(cls, *args: Any, **kwargs: Any) -> CanonicalNegative:
        # Python 3.10 _random.Random.__new__ accepts at most 1 positional arg.
        return super().__new__(cls)

    def __init__(self, seed: int, rows: list[int]):
        super().__init__(seed)
        self.rows = rows

    def randint(self, a: int, b: int) -> int:
        check((a, b) == (0, len(self.rows) - 1), "Unexpected sampling domain")
        return self.rows[super().randint(a, b)]


def fit(job: tuple[Row, str, int, tuple[int, ...]]) -> tuple[str, int, dict[int, np.ndarray]]:
    data, arm, seed, epochs = job
    check(arm in ARMS and seed in SEEDS, "Unregistered arm or seed")
    names, relations = data["entities"], data["relations"]
    if arm in ("base", "order", "fixed5", "fixed10"):
        rows = list(range(len(names)))
    else:
        rows = data["permutations"][arm if arm in ("cal0", "cal1", "eval0") else "both"]
    index = dict(zip(names, rows))
    edges = data["low"] if arm.endswith("5") else data["high"] if arm.endswith("10") else data["triples"]
    triples = [(index[h], relations[r], index[t]) for h, r, t in edges]
    if arm == "order":
        triples.reverse()
    cfg = CFG["backbone"]
    model = TransEModel(index, relations, TransEConfig(
        dimension=cfg["dimension"], norm=2, margin=cfg["margin"], learning_rate=cfg["learning_rate"],
        batch_size=1, normalize_entities=True, seed=seed, epochs=max(epochs)))
    if arm in ("sham", "negative"):
        init = model.entity_embeddings.copy()
        for canonical, physical in enumerate(rows):
            model.entity_embeddings[physical] = init[canonical]
    rng = CanonicalNegative(seed, rows) if arm in ("sham", "init") else random.Random(seed)
    positive = set(triples)
    weights = {}
    for epoch in range(1, max(epochs)+1):
        loss = model.train_epoch(triples, rng, positive_triples_set=positive)
        check(bool(np.isfinite(loss)), "Nonfinite loss")
        if epoch in epochs:
            mat = np.asarray(model.entity_embeddings)[rows]
            check(bool(np.isfinite(mat).all() and np.isfinite(model.relation_embeddings).all()), "Invalid weights")
            weights[epoch] = mat
    return arm, seed, weights


def train(out: Path) -> None:
    check(list(SEEDS) == PLAN["training_seeds"] and CFG["backbone"]["dimension"] == PLAN["dimension"],
          "Design and training parameters disagree")
    snapshots = [prepare(sid) for sid in PLAN["snapshots"]]
    out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=4) as pool:
        for data in snapshots:
            sid = data["sid"]
            (out / f"{sid}.json").write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
            jobs = [(data, arm, s, tuple(PLAN["epochs"])) for arm in ARMS for s in SEEDS]
            arrays = {}
            for arm, seed, weights in pool.map(fit, jobs):
                for ep, matrix in weights.items():
                    arrays[f"{arm}_{seed}_{ep}"] = matrix
                if seed == SEEDS[-1]:
                    print(sid, arm, flush=True)
            for ep in PLAN["epochs"]:
                for s in SEEDS:
                    check(np.array_equal(arrays[f"base_{s}_{ep}"], arrays[f"sham_{s}_{ep}"]),
                          "Physical remapping changed a fully compensated checkpoint")
            np.savez(out / f"{sid}.npz", **arrays)
    manifest(out, ["scripts/m2_dev_pairs.py", "scripts/m2_graph_controls.py", "src/kge/model.py",
                   "src/kge/math_utils.py", "src/kge/contract.py"],
             {"data_hash": sha256_json(snapshots), "snapshot_hash": sha256_json([d["binding"] for d in snapshots]),
              "entity_map_hash": sha256_json([[d["entities"], d["permutations"]] for d in snapshots]),
              "relation_map_hash": sha256_json([d["relations"] for d in snapshots])})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    train(parser.parse_args().output)
