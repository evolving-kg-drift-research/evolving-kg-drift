"""B4 Dev growth contrasts. The canonical snapshot and trainer are read-only."""
from __future__ import annotations

import json
import os
import platform
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from kg_pipeline.hashing import get_git_info, utc_now_iso
from scripts.m2_b3 import CFG, CODE, CONFIG, ROOT, SEEDS, Row, binding, check, graph, sha256_file, sha256_json, train
from scripts.m2_b35_replicas import SIDS, graphs
from scripts.m2_calibration_study import cf

DESIGN = ROOT / "research_notes/M2-B4-20261213/design.json"
PLAN = json.loads(DESIGN.read_bytes())
B3 = ROOT / "outputs/m2_b3_20261213"
PAIRS = tuple(zip(SIDS, SIDS[1:]))
FILES = [*CODE, PLAN["parent"], "scripts/m2_b35_replicas.py", "scripts/m2_b4_fit.py"]
CAL, EVAL = PLAN["calibration"], PLAN["evaluation"]
check(list(SIDS) == PLAN["sids"] and list(SEEDS) == PLAN["seeds"] and
      PLAN["epochs"] == CFG["backbone"]["main_epochs"] and PLAN["dimension"] == CFG["backbone"]["dimension"],
      "B4 backbone mismatch")


def finish(out: Path, step: str, extra: list[str], data: object, **inputs: object) -> None:
    commit, dirty = get_git_info(ROOT)
    check(commit != "unknown", "Git provenance")
    record = {
        "experiment_id": f"{PLAN['study']}-{step}-{out.name}", "protocol_version": "v1-draft",
        "scope": PLAN["scope"], "scientific_certification": False,
        "git": {"commit": commit, "dirty_state": dirty},
        "inputs": {"data_hash": sha256_json(data), "config_hash": sha256_json([PLAN, CFG]),
                   "design_sha256": sha256_file(DESIGN), "backbone_sha256": sha256_file(CONFIG),
                   "snapshot_hash": None, "entity_map_hash": None, "relation_map_hash": None,
                   "query_hash": None, **inputs},
        "seed": PLAN["simulation_seed"], "training_seeds": SEEDS,
        "environment": {"python": platform.python_version(), "os": platform.platform(), "numpy": np.__version__,
                        "threads": {k: os.environ.get(k) for k in
                                    ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS")}},
        "hardware": {"cpu": platform.machine(), "ram": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")},
        "code": {f: sha256_file(ROOT / f) for f in FILES + extra},
        "artifacts": {"hashes": {p.name: sha256_file(p) for p in sorted(out.iterdir()) if p.is_file()}},
        "access": {"state": "dev", "timestamp": utc_now_iso(), "actor_or_runner": (extra or FILES)[-1]},
    }
    with (out / "manifest.json").open("x") as f:
        json.dump(record, f, indent=2, sort_keys=True, allow_nan=False)


def verify_input(folder: Path, digest: str) -> Row:
    p = folder / "manifest.json"
    check(sha256_file(p) == digest, "Changed parent manifest")
    m = json.loads(p.read_bytes())
    check(m["access"]["state"] == "dev" and not m["scientific_certification"], "Wrong parent scope")
    for path, hashes in ((ROOT, m["code"]), (folder, m["artifacts"]["hashes"])):
        for name, expected in hashes.items():
            check(sha256_file(path / name) == expected, name)
    return m


def build(a: Row, b: Row, tid: str) -> Row:
    old = set(a["entities"])
    check(set(a["triples"]) <= set(b["triples"]), "Expected cumulative Dev edges")
    extra = [(h, r, t) for h, r, t in b["triples"] if h not in old and t not in old]
    apart = graph(sorted(a["triples"] + extra))
    edges = apart["triples"]
    joined = edges.copy()
    deg = dict(zip(a["entities"], a["degree"]))
    order = sorted(range(len(edges)), key=lambda i: sha256_json([PLAN["study"], tid, edges[i]]))
    used, swaps = set(), []
    for bucket in (2, 1, 0):
        n = 0
        for i in order:
            h, r, t = edges[i]
            if h not in old or r not in ("works_at", "developed_by") or cf.degree_bucket(deg[t]) != bucket:
                continue
            if h in used or t in used or h == t:
                continue
            for j in order:
                u, s, v = edges[j]
                if u not in old and s == r and u != v and u not in used and v not in used:
                    joined[i], joined[j] = (h, r, v), (u, r, t)
                    swaps.append((i, j, h, t, bucket))
                    used.update((h, t, u, v))
                    n += 1
                    break
            if n == PLAN["per_bucket"]:
                break
        check(n > 0, f"No targets in {tid} stratum {bucket}")
    linked = graph(joined)
    check(len(set(edges)-set(joined)) == len(swaps)*2 and
          all(apart[k] == linked[k] for k in ("entities", "relations", "degree")) and
          Counter((r, t) for _, r, t in edges) == Counter((r, t) for _, r, t in joined), "Invalid switches")
    return dict(base=a, apart=apart, joined=linked, swaps=swaps)


def inputs() -> dict[str, Row]:
    g = graphs()
    return {a+"-"+b: build(g[a], g[b], a+"-"+b) for a, b in PAIRS}


def domain(tid: str, i: int) -> str:
    return f"{PLAN['study']}/{tid}/{'cal' if i < CAL else 'eval'}/{i}"


def run(out: Path) -> None:
    designs = inputs()
    out.mkdir(parents=True, exist_ok=False)
    (out / "graphs.json").write_text(json.dumps(designs, sort_keys=True))
    with ProcessPoolExecutor(max_workers=10) as pool:
        for tid, g in designs.items():
            for group in (range(CAL), range(CAL, CAL+EVAL)):
                arms = ("base", "apart") if group.start == 0 else ("base", "apart", "joined")
                jobs = [(arm, g[arm], seed, True, True, domain(tid, i)) for i in group
                        for arm in arms for seed in SEEDS]
                it = pool.map(train, jobs)
                for i in group:
                    saved = {}
                    for _ in range(len(arms)*len(SEEDS)):
                        name, s, e, r = next(it)
                        saved[f"{name}_{s}"] = e
                        saved[f"{name}_{s}_relations"] = r
                    check(len(saved) == 2*len(arms)*len(SEEDS), "Missing seed")
                    np.savez(out / f"{tid}_{i:02d}.npz", **saved)
                    print(domain(tid, i), flush=True)
    finish(out, "fit", [], designs, **binding([g[k] for g in designs.values() for k in ("base", "apart", "joined")]))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
