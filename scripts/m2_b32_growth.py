"""B3.2 — separate training nuisance and growth using previously exposed Dev graphs."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from scripts.m2_b3 import PLAN, ROOT, SEEDS, Row, batch, binding, check, finish, graph
from scripts.m2_calibration_study import AlignmentUnavailable, align, cf, save_rows
from scripts.m2_dev_measure import reduce_pair
from scripts.m2_dev_pairs import prepare, sha256_file, source

PARENT = ROOT / "outputs/m2_b2_20261212/fit"


def old_fit(sid: str) -> Row:
    path = PARENT / "manifest.json"
    check(sha256_file(path) == PLAN["fit_parent"], "Unrecognized B2 fit")
    meta = json.loads(path.read_bytes())
    for name, sha in meta["code"].items():
        check(sha256_file(ROOT / name) == sha, name)
    for ext in ("json", "npz"):
        name = f"{sid}.{ext}"
        check(sha256_file(PARENT / name) == meta["artifacts"]["hashes"][name], "B2 weights changed")
    data = json.loads((PARENT / f"{sid}.json").read_bytes())
    check(json.dumps(data, sort_keys=True) == json.dumps(prepare(sid), sort_keys=True), "B2 input binding")
    return data


def growth() -> tuple[dict[str, Row], list[tuple[int, int]]]:
    first, last = (graph(source(sid)[0]) for sid in ("T01", "T02"))
    check(set(first["triples"]) <= set(last["triples"]), "Unexpected deletions")
    old = set(first["entities"])
    extra = [(h, r, t) for h, r, t in last["triples"] if h not in old and t not in old]
    apart = graph(sorted(first["triples"] + extra))
    edges = apart["triples"].copy()
    used, swaps = set(), []
    for i, (a, r, b) in enumerate(apart["triples"]):
        if a not in old or r not in ("works_at", "developed_by") or a in used or b in used or a == b:
            continue
        for j, (c, s, d) in enumerate(apart["triples"]):
            if c not in old and s == r and c not in used and d not in used and c != d:
                edges[i], edges[j] = (a, r, d), (c, r, b)
                used.update((a, b, c, d))
                swaps.append((i, j))
                break
        if len(swaps) == 12:
            break
    joined = graph(edges)
    check(bool(swaps) and all(joined[k] == apart[k] for k in ("entities", "relations", "degree")),
          "Invalid intervention")
    check(Counter((r, t) for h, r, t in edges) == Counter((r, t) for h, r, t in apart["triples"]), "Marginals")
    return {"base": first, "apart": apart, "joined": joined, "observed": last}, swaps


def panel(g: Row, salt: str) -> tuple[np.ndarray, np.ndarray]:
    buckets = np.array([cf.degree_bucket(d) for d in g["degree"]])
    folds = cf.stratified_folds(g["entities"], buckets.tolist(), salt, 5)
    return buckets, folds


def weights(arrays: Row, name: str, g: Row, ids: list[str]) -> np.ndarray:
    positions = {e: i for i, e in enumerate(g["entities"])}
    rows = [positions[e] for e in ids]
    return np.stack([arrays[f"{name}_{s}"][rows] for s in SEEDS])


def run(out: Path) -> None:
    graphs, swaps = growth()
    first = graphs["base"]
    old_fit("T01")
    old_fit("T02")
    out.mkdir(parents=True, exist_ok=False)
    (out / "graphs.json").write_text(json.dumps(dict(graphs=graphs, swaps=swaps), sort_keys=True))
    arms = {"row": (False, False), "id": (True, False), "split": (False, True), "both": (True, True)}
    jobs = [(f"{arm}_{k}", g, s, keyed, separate, "dev") for arm, (keyed, separate) in arms.items()
            for k, g in graphs.items() for s in SEEDS]
    arrays = batch(jobs)
    np.savez(out / "weights.npz", **arrays)
    for k, sid in [("base", "T01"), ("observed", "T02")]:
        with np.load(PARENT / f"{sid}.npz") as fit:
            for seed in SEEDS:
                np.testing.assert_array_equal(arrays[f"row_{k}_{seed}"], fit[f"base_{seed}_400"])
    buckets, folds = panel(first, "T01->T02")
    rows, log = [], []
    raw = {"buckets": buckets, "folds": folds}
    for arm in arms:
        for a, b in (("base", "apart"), ("base", "joined"), ("apart", "joined"), ("base", "observed")):
            label = f"{arm}_{a}_{b}"
            audit: list[Row] = []
            try:
                x, y = (weights(arrays, f"{arm}_{k}", graphs[k], first["entities"]) for k in (a, b))
                distances, _ = align(x, y, folds, audit)
            except AlignmentUnavailable as exc:
                rows.append(dict(label=label, status="UNAVAILABLE", reason=str(exc)))
                continue
            finally:
                log.extend(dict(label=label, **entry) for entry in audit)
            raw[label] = distances
            scores = reduce_pair(distances, None, buckets)
            changed = {e for h, _, t in set(graphs[a]["triples"]) ^ set(graphs[b]["triples"]) for e in (h, t)}
            local = np.array([e in changed for e in first["entities"]])
            for group, mask in (("all", np.ones(len(local), bool)), ("incident", local), ("other", ~local)):
                result = dict(label=label, group=group, n=int(mask.sum()), status="MEASURED" if mask.any() else "EMPTY")
                if mask.any():
                    result.update({k: float(scores[k][mask].mean()) for k in ("delta", "r", "sed")})
                    result.update(q=int(scores["q_call"][mask].sum()), zeros=int((scores["sed"][mask] == 0).sum()))
                rows.append(result)
    save_rows(out / "rates.csv", rows)
    save_rows(out / "folds.csv", log)
    np.savez(out / "distances.npz", **raw)
    finish(out, "B3.2", "scripts/m2_b32_growth.py", graphs, **binding(list(graphs.values())),
           parent_fit=PLAN["fit_parent"])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
