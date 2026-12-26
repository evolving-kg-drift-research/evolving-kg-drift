"""Shared Dev-only B3 replay. No production imports of these training variants."""
from __future__ import annotations

import json
import math
import platform
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from kge.math_utils import normalize_vector
from kge.model import TransEConfig, TransEModel
from kg_pipeline.hashing import get_git_info, utc_now_iso
from scripts.m2_dev_pairs import (
    CFG, CONFIG, DESIGN_PATH, ROOT, SEEDS, Edge, Row, check, sha256_file, sha256_json,
)

DESIGN = ROOT / "research_notes/M2-B3-20261213/design.json"
PLAN = json.loads(DESIGN.read_bytes())
check(list(SEEDS) == PLAN["seeds"] and PLAN["dimension"] == CFG["backbone"]["dimension"]
      and PLAN["epochs"] == CFG["backbone"]["main_epochs"], "Training plan")
CODE = ["scripts/m2_b3.py", "scripts/m2_dev_pairs.py", "scripts/m2_dev_measure.py",
        "scripts/m2_graph_controls.py", "scripts/m2_calibration_study.py", "src/drift/crossfit.py",
        "src/kge/model.py", "src/kge/contract.py", "src/kge/math_utils.py",
        str(DESIGN_PATH.relative_to(ROOT)), "research_notes/M2-B-20261212/design.json"]


def finish(out: Path, step: str, script: str, data: Any, **inputs: Any) -> None:
    commit, dirty = get_git_info(ROOT)
    check(commit != "unknown", "Git metadata")
    files = [*CODE, script, *inputs.pop("extra_files", [])]
    record = {
        "experiment_id": f"{PLAN['study']}-{step}-{out.name}", "protocol_version": "v1-draft",
        "scope": PLAN["scope"], "scientific_certification": False, "git": {"commit": commit, "dirty_state": dirty},
        "inputs": {"config_hash": sha256_json([PLAN, CFG]), "design_sha256": sha256_file(DESIGN),
                   "backbone_sha256": sha256_file(CONFIG), "data_hash": sha256_json(data),
                   "snapshot_hash": None, "query_hash": None, "entity_map_hash": None, "relation_map_hash": None,
                   **inputs},
        "seed": PLAN["simulation_seed"], "training_seeds": SEEDS,
        "code": {name: sha256_file(ROOT / name) for name in files},
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "os": platform.platform()},
        "hardware": {"cpu": platform.machine(), "ram": None},
        "access": {"state": "dev", "timestamp": utc_now_iso(), "actor_or_runner": script},
        "artifacts": {"hashes": {p.name: sha256_file(p) for p in sorted(out.iterdir()) if p.is_file()}},
    }
    with (out / "manifest.json").open("x") as stream:
        json.dump(record, stream, sort_keys=True, indent=2, allow_nan=False)


def graph(edges: list[Edge]) -> Row:
    degree = Counter(x for h, _, t in edges for x in (h, t))
    names = sorted(degree)
    check(bool(edges) and len(set(edges)) == len(edges), "Empty or duplicate triples")
    return dict(entities=names, relations={r: i for i, r in enumerate(sorted({r for _, r, _ in edges}))},
                triples=edges, degree=[degree[e] for e in names])


def binding(graphs: list[Row]) -> Row:
    return dict(snapshot_hash=sha256_json([g["triples"] for g in graphs]),
                entity_map_hash=sha256_json([g["entities"] for g in graphs]),
                relation_map_hash=sha256_json([g["relations"] for g in graphs]))


def vector(seed: int, domain: str, kind: str, name: str) -> list[float]:
    check(seed in SEEDS and kind in ("entity", "relation") and bool(name), "Invalid ID or seed")
    rng = random.Random(sha256_json(["b3-id-v1", seed, domain, kind, name]))
    d = PLAN["dimension"]
    bound = 6.0 / math.sqrt(d)
    return normalize_vector([rng.uniform(-bound, bound) for _ in range(d)])


def make_model(g: Row, seed: int, keyed: bool, domain: str, reverse: bool = False) -> TransEModel:
    check(seed in SEEDS, "Unregistered seed")
    entities = sorted(g["entities"], reverse=reverse)
    relations = sorted(g["relations"], reverse=reverse)
    cfg = CFG["backbone"]
    m = TransEModel({e: i for i, e in enumerate(entities)}, {r: i for i, r in enumerate(relations)},
                    TransEConfig(dimension=cfg["dimension"], norm=2, margin=cfg["margin"], seed=seed,
                                 epochs=PLAN["epochs"], learning_rate=cfg["learning_rate"],
                                 batch_size=1, normalize_entities=True))
    if keyed:
        m.entity_embeddings = [vector(seed, domain, "entity", e) for e in entities]
        m.relation_embeddings = [vector(seed, domain, "relation", r) for r in relations]
    return m


class SplitStream(random.Random):
    """One proposal stream per shuffled slot. Retries cannot desynchronize other slots."""

    def __new__(cls, *args: Any, **kwargs: Any) -> SplitStream:
        # Python 3.10 _random.Random.__new__ accepts at most 1 positional arg.
        return super().__new__(cls)

    def __init__(self, seed: int, domain: str, rows: list[int]):
        super().__init__(seed)
        self.order = random.Random(sha256_json([domain, seed, "order"]))
        self.side = random.Random(sha256_json([domain, seed, "side"]))
        self.proposals = random.Random(sha256_json([domain, seed, "proposals"]))
        self.rows = rows
        self.draw = random.Random(0)

    def shuffle(self, x: list[Any]) -> None:
        self.order.shuffle(x)

    def random(self) -> float:
        self.draw.seed(self.proposals.getrandbits(128))
        return self.side.random()

    def randint(self, a: int, b: int) -> int:
        check(a == 0 and b == len(self.rows)-1, "Candidate universe")
        return self.rows[self.draw.randint(a, b)]


def train(job: tuple[str, Row, int, bool, bool, str], *, reverse: bool = False,
          epochs: int = PLAN["epochs"]) -> tuple[str, int, np.ndarray, np.ndarray]:
    name, g, seed, keyed, split, domain = job
    m = make_model(g, seed, keyed, domain, reverse)
    ei, ri = m.entity_to_id, m.relation_to_id
    rows = [ei[e] for e in g["entities"]]
    triples = [(ei[h], ri[r], ei[t]) for h, r, t in g["triples"]]
    pos = set(triples)
    rng = SplitStream(seed, domain, rows) if split else random.Random(seed)
    for _ in range(epochs):
        check(math.isfinite(m.train_epoch(triples, rng, pos)), "Nonfinite loss")
    e = np.asarray(m.entity_embeddings)[rows]
    r = np.asarray(m.relation_embeddings)[[ri[k] for k in sorted(ri)]]
    check(bool(np.isfinite(e).all() and np.isfinite(r).all()), "Invalid weights")
    return name, seed, e, r


def batch(jobs: list[tuple[str, Row, int, bool, bool, str]]) -> dict[str, np.ndarray]:
    result = {}
    with ProcessPoolExecutor(max_workers=8) as pool:
        for name, seed, e, r in pool.map(train, jobs):
            check(f"{name}_{seed}" not in result, "Duplicate job")
            result[f"{name}_{seed}"] = e
            result[f"{name}_{seed}_relations"] = r
            if seed == SEEDS[-1]:
                print(name, flush=True)
    return result
