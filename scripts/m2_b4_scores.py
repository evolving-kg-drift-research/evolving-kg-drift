"""B4.1 and B4.2: leave the entire target ID out across calibration draws."""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from evaluation.n1_panel import cap_per_head, eligible_paths, support_entities
from scripts.m2_b3 import Row, binding, check, sha256_file, sha256_json
from scripts.m2_b4_fit import B3, CAL, EVAL, PLAN, finish, inputs, verify_input
from scripts.m2_b32_growth import panel, weights
from scripts.m2_b35_replicas import DOMAINS, graphs
from scripts.m2_calibration_study import NULL, align, cf, lto, save_rows
from scripts.m2_dev_measure import groups

METHODS = ("within6", "growth", "growth50")
SCORES = ("delta", "r", "sed", "mad_z", "iqr_z", "rank")
FIELDS = (*SCORES, "center", "mad", "q95", "q", "sed2")


def peer_sets(degree: np.ndarray, knn: bool) -> list[np.ndarray]:
    check(bool(degree.ndim == 1 and np.isfinite(degree).all() and (degree >= 0).all()), "Invalid degree")
    minimum = NULL["support_minimum"]
    check(len(degree) > minimum, "Insufficient distinct IDs")
    group = groups(np.array([cf.degree_bucket(int(v)) for v in degree]))
    z = np.log1p(degree)
    result = []
    for i in range(len(z)):
        other = np.flatnonzero(np.arange(len(z)) != i)
        if knn:
            other = other[np.lexsort((other, abs(z[other]-z[i])))[:minimum]]
        else:
            other = other[group[other] == group[i]]
        check(len(other) >= minimum, "Insufficient LTO peers")
        result.append(other)
    return result


def score(delta: np.ndarray, ref: np.ndarray, peers: list[np.ndarray]) -> Row:
    check(ref.ndim == 2 and ref.shape[0] > 0 and ref.shape[1] == len(peers) and delta.shape == (len(peers),)
          and bool(np.isfinite(delta).all() and np.isfinite(ref).all()), "Incomplete scores")
    center, mad, q95, scale, rank = (np.empty_like(delta, dtype=float) for _ in range(5))
    for i, ids in enumerate(peers):
        check(i not in ids and len(np.unique(ids)) == len(ids) >= NULL["support_minimum"], "LTO violation")
        x = np.sort(ref[:, ids].ravel())
        center[i] = np.median(x)
        mad[i] = np.median(abs(x-center[i]))
        lo, hi = np.quantile(x, [.25, .75], method="linear")
        scale[i] = (hi-lo)/1.349
        q95[i] = x[int(np.ceil(.95*len(x)))-1]
        rank[i] = (np.searchsorted(x, delta[i], side="left") + np.searchsorted(x, delta[i], side="right"))/(2*len(x))
    check(bool((mad >= NULL["mad_threshold"]).all() and (scale >= NULL["mad_threshold"]).all()),
          "Degenerate location-scale reference")
    r = delta-center
    z = r/(cf.MAD_FACTOR*mad+NULL["mad_epsilon"])
    sed = np.maximum(0, z)
    return dict(delta=delta, r=r, sed=sed, mad_z=z, iqr_z=r/(scale+NULL["mad_epsilon"]), rank=rank,
                center=center, mad=mad, q95=q95, q=delta > q95, sed2=sed >= NULL["detection_call"])


def compare(a: np.ndarray, b: np.ndarray) -> Row:
    check(a.shape == b.shape and a.size > 0 and bool(np.isfinite(a+b).all()), "Unpaired contrast")
    ties = np.mean(a == b)
    return dict(win=np.mean(b > a)+ties/2, tie=ties, change=np.mean(b-a),
                auc=np.mean(b[:, None] > a)+.5*np.mean(b[:, None] == a),
                zero_before=np.mean(a == 0), zero_after=np.mean(b == 0))


def calls(old: Row, new: Row, take: np.ndarray) -> Row:
    result = {}
    for k in ("q", "sed2"):
        a, b = old[k][take], new[k][take]
        result.update({k+"_before": a.mean(), k+"_after": b.mean(), k+"_new": (b & ~a).mean(),
                       k+"_lost": (a & ~b).mean()})
    return result


def average(rows: list[Row], keys: list[str]) -> list[Row]:
    cells = defaultdict(list)
    for r in rows:
        cells[tuple(r[k] for k in keys)].append(r)
    results = []
    for key, cell in cells.items():
        check(sorted(x["block"] for x in cell) == list(range(CAL, CAL+EVAL)), "Evaluation coverage")
        row = dict(zip(keys, key))
        for k in cell[0]:
            if k not in keys and k != "block":
                arr = np.array([x[k] for x in cell])
                row[k] = arr.mean()
                row[k+"_mcse"] = arr.std(ddof=1)/np.sqrt(EVAL)
        results.append(row)
    return results


def paths(g: Row) -> set[tuple[str, ...]]:
    by_hop = eligible_paths(g["triples"], g["entities"], hops=(2, 3))
    return {p for hop in (2, 3) for p in cap_per_head(by_hop[hop], 5, salt="prod-m4-v1")}


def run(fit: Path, out: Path) -> None:
    designs = inputs()
    m = verify_input(fit, sha256_file(fit / "manifest.json"))
    check(m["inputs"]["data_hash"] == sha256_json(designs) == sha256_json(json.loads((fit/"graphs.json").read_bytes()))
          and m["scope"] == PLAN["scope"] and m["inputs"]["design_sha256"] == sha256_file(
              Path(__file__).resolve().parents[1] / "research_notes/M2-B4-20261213/design.json"), "Fit binding")
    verify_input(B3 / "replicas", PLAN["replicas_sha256"])
    previous = verify_input(B3 / "panel", PLAN["panel_sha256"])
    out.mkdir(parents=True, exist_ok=False)
    observed = graphs()
    recurring = sorted(set.intersection(*(paths(g["base"]) for g in designs.values())))
    query_hash = sha256_json([("|".join(p), tid.replace("-", "->")) for tid in designs for p in recurring])
    check(query_hash == previous["inputs"]["query_hash"], "Query inventory changed")
    audit, detection, retention, transfer = [], [], [], []
    with np.load(B3 / "replicas/weights.npz") as data:
        models = dict(data)
    for tid, g in designs.items():
        a, b = tid.split("-")
        ids = g["base"]["entities"]
        index = {e: i for i, e in enumerate(ids)}
        buckets, folds = panel(g["base"], f"{a}->{b}")
        degree = np.array(g["base"]["degree"])
        peers = {k: peer_sets(degree, k == "growth50") for k in METHODS}
        target = np.isin(ids, [row[3] for row in g["swaps"]])
        touched = np.isin(ids, [row[2] for row in g["swaps"]])
        check(not (target & touched).any(), "Overlapping endpoints")
        raw = dict(buckets=buckets, folds=folds, target=target, touched=touched)
        cal = []

        def measure(label: str, x: np.ndarray, y: np.ndarray) -> np.ndarray:
            log: list[Row] = []
            d, _ = align(x, y, folds, log)
            check(len({(v["pair"], v["fold"]) for v in log}) == 45, "Missing comparisons")
            audit.extend(dict(tid=tid, label=label, **v) for v in log)
            raw[label] = d
            return d

        def evaluate(label: str, d: np.ndarray) -> dict:
            check(len(cal) == CAL, "Calibration not complete")
            delta = np.median(d[:, :3], axis=1)
            within = np.median(d[:, 3:], axis=1)
            result = {}
            for method in METHODS:
                values = score(delta, within[None, :] if method == "within6" else np.stack(cal), peers[method])
                if method == "within6":
                    oracle = lto(delta, within, groups(buckets), verify=True)
                    for k in ("r", "sed", "q95"):
                        np.testing.assert_allclose(values[k], oracle[k], atol=1e-13)
                raw[f"{label}_{method}"] = np.column_stack([values[k] for k in FIELDS])
                result[method] = values
            return result

        for i in range(CAL+EVAL):
            with np.load(fit / f"{tid}_{i:02d}.npz") as data:
                block = dict(data)
            left = weights(block, "base", g["base"], ids)
            label = f"apart_{i}"
            d = measure(label, left, weights(block, "apart", g["apart"], ids))
            if i < CAL:
                cal.append(np.median(d[:, :3], axis=1))
                continue
            before = evaluate(label, d)
            name = f"joined_{i}"
            after = evaluate(name, measure(name, left, weights(block, "joined", g["joined"], ids)))
            strata = {"all": np.ones(len(ids), bool), "target": target, "head": touched, "other": ~(target|touched)}
            for j in range(3):
                strata[f"degree{j}"] = buckets == j
                strata[f"target{j}"] = target & (buckets == j)
            for method in METHODS:
                for group, take in strata.items():
                    check(bool(take.any()), "Empty stratum")
                    keys = dict(tid=tid, block=i, method=method, group=group, n=int(take.sum()))
                    detection.append(dict(**keys, **calls(before[method], after[method], take)))
                    for k in SCORES:
                        retention.append(dict(**keys, metric=k,
                                              **compare(before[method][k][take], after[method][k][take])))
        for rep in DOMAINS:
            x, y = (weights(models, f"{rep}_{sid}", observed[sid], ids) for sid in (a, b))
            measures = evaluate(rep, measure(rep, x, y))
            for method, result in measures.items():
                for k in SCORES:
                    values = [np.median(result[k][[index[e] for e in support_entities(p)]]) for p in recurring]
                    raw[f"qa_{rep}_{method}_{k}"] = np.asarray(values)
                    transfer.append(dict(tid=tid, replica=rep, method=method, metric=k, n=len(values),
                                         zeros=int(np.sum(np.asarray(values) == 0)), median=np.median(values)))
        np.savez(out / f"{tid}.npz", **raw)
        print(tid, "complete", flush=True)
    save_rows(out / "folds.csv", audit)
    save_rows(out / "transfer.csv", transfer)
    for label, rows in (("detection", detection), ("retention", retention)):
        keys = ["tid", "method", "group", "n"] + (["metric"] if label == "retention" else [])
        save_rows(out / f"{label}_blocks.csv", rows)
        save_rows(out / f"{label}.csv", average(rows, keys))
    (out/"columns.json").write_text(json.dumps(FIELDS))
    finish(out, "scores", ["scripts/m2_b32_growth.py", "src/evaluation/n1_panel.py", "scripts/m2_b4_scores.py"],
           [m["inputs"]["data_hash"], PLAN["replicas_sha256"]], query_hash=query_hash,
           fit=sha256_file(fit/"manifest.json"), **binding(list(observed.values())))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
