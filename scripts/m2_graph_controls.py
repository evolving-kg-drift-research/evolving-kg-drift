"""Synthetic TransE replay, row-index placebo and degree-preserving edge intervention."""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import get_git_info, sha256_file, sha256_json, utc_now_iso  # noqa: E402

DESIGN_PATH = ROOT / "research_notes/M2-B-20261212/design.json"
DESIGN = json.loads(DESIGN_PATH.read_bytes())
CONFIG = ROOT / DESIGN["config"]
if sha256_file(CONFIG) != DESIGN["config_sha256"]:
    raise ValueError("M2 configuration changed since study design")
CFG = yaml.safe_load(CONFIG.read_bytes())
SEEDS = tuple(CFG["backbone"]["seeds"])
Edge = tuple[str, str, str]


def write_manifest(out: Path, files: list[Path], inputs: dict[str, Any]) -> None:
    commit, dirty = get_git_info(ROOT)
    if commit == "unknown":
        raise ValueError("Missing git provenance")
    code = {str(p.relative_to(ROOT)): sha256_file(p) for p in files}
    hashes = {p.name: sha256_file(p) for p in sorted(out.iterdir()) if p.is_file()}
    manifest = {
        "experiment_id": out.name, "protocol_version": yaml.safe_load(
            (ROOT / "configs/protocol_v1.yaml").read_bytes())["protocol_version"],
        "git": {"commit": commit, "dirty_state": dirty}, "code": code,
        "inputs": {"config_hash": sha256_json([DESIGN, CFG]), "design_sha256": sha256_file(DESIGN_PATH),
                   "snapshot_hash": None, "query_hash": None, "entity_map_hash": None,
                   "relation_map_hash": None, **inputs},
        "seed": DESIGN["simulation_seed"], "training_seeds": SEEDS,
        "hardware": {"cpu": platform.machine(), "ram": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
                     if hasattr(os, "sysconf") else None},
        "environment": {"python": platform.python_version(), "os": platform.platform(), "numpy": np.__version__},
        "artifacts": {"hashes": hashes}, "scope": DESIGN["scope"], "scientific_certification": False,
        "access": {"state": "dev", "timestamp": utc_now_iso(), "actor_or_runner": files[0].name},
    }
    with (out / "manifest.json").open("x", encoding="utf-8") as f:
        json.dump(manifest, f, sort_keys=True, indent=2, allow_nan=False)


def fixture() -> tuple[list[Edge], list[Edge], set[str], set[str]]:
    """Rotate tail assignments among six selected heads per stratum, preserving triple slots."""
    n = DESIGN["graph"]["per_type_per_degree"]
    before, after, targets = [], [], set()
    for d in DESIGN["graph"]["degrees"]:
        for i in range(n):
            head = f"product-{d}-{i:02d}"
            for j in range(d):
                shift = 0
                if i % 5 == 0:
                    targets.add(head)
                    shift = 10 if j % 2 == 0 else 15
                before.append((head, "developed_by", f"org-{d}-{(i+j) % n:02d}"))
                after.append((head, "developed_by", f"org-{d}-{(i+j+shift) % n:02d}"))
    diff = set(before) ^ set(after)
    if (len(set(after)) != len(before) or len(diff) != 144 or {h for h, _, _ in diff} != targets
            or Counter(t for _, _, t in before) != Counter(t for _, _, t in after)):
        raise ValueError("Synthetic intervention failed to preserve degrees or intended change count")
    touched = {t for _, _, t in diff}
    return before, after, targets, touched


def train(out: Path) -> None:
    from experiments.prod_m2_m3_m4 import _train_trajectory_worker
    from kge.contract import SnapshotDataset

    before, after, targets, touched = fixture()
    ds = SnapshotDataset.create("fixture", before)
    mapping, relations = ds.get_entity_mapping(), ds.get_relation_mapping()
    entities = sorted(mapping)
    rng = np.random.default_rng(DESIGN["simulation_seed"])
    permuted = dict(zip(entities, map(int, rng.permutation(len(entities)))))
    epochs = tuple(DESIGN["graph"]["epochs"])
    cfg = CFG["backbone"]
    arms = ("base", *DESIGN["graph"]["arms"])
    tasks = [(arm, seed, permuted if arm == "reindex" else mapping, relations,
              after if arm == "swap" else before, cfg["dimension"], cfg["learning_rate"], cfg["margin"], epochs)
             for arm in arms for seed in SEEDS]
    out.mkdir(parents=True, exist_ok=False)
    design = {"before": before, "after": after, "entities": entities, "targets": sorted(targets),
              "touched": sorted(touched), "mapping": mapping, "permuted": permuted, "relations": relations}
    (out / "graph.json").write_text(json.dumps(design, sort_keys=True), encoding="utf-8")
    arrays = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for arm, seed, trajectory in pool.map(_train_trajectory_worker, tasks):
            for ep, (weights, rel, index, _) in trajectory.items():
                if not np.isfinite(weights).all() or not np.isfinite(rel).all():
                    raise ValueError("Nonfinite synthetic checkpoint")
                arrays[f"{arm}_{ep}_{seed}"] = weights[[index[e] for e in entities]]
            print(arm, seed, flush=True)
    for ep in epochs:
        for seed in SEEDS:
            if not np.array_equal(arrays[f"base_{ep}_{seed}"], arrays[f"replay_{ep}_{seed}"]):
                raise ValueError("Non-deterministic replay")
    np.savez(out / "embeddings.npz", **arrays)
    write_manifest(out, [Path(__file__).resolve(), ROOT / "src/experiments/prod_m2_m3_m4.py",
                         ROOT / "src/kge/model.py", ROOT / "src/kge/contract.py"],
                   {"data_hash": sha256_json(design), "snapshot_hash": ds.snapshot_hash,
                    "entity_map_hash": sha256_json([mapping, permuted]), "relation_map_hash": sha256_json(relations)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    train(parser.parse_args().output)
