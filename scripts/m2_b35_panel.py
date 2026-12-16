"""Dev-only B3.5. Matched recurring rows, common checkpoint diagnostic, and LOTO."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from evaluation.n1_panel import cap_per_head, eligible_paths, path_answers, path_relations, reciprocal_rank_path, support_entities
from scripts.m2_b3 import PLAN, ROOT, SEEDS, Row, binding, check, finish, sha256_file, sha256_json
from scripts.m2_b32_growth import panel, weights
from scripts.m2_b35_replicas import DOMAINS, SIDS, graphs
from scripts.m2_calibration_study import NULL, align, cf, save_rows
from scripts.m2_dev_measure import reduce_pair
from statistics.two_way_fixed_effects import two_way_demean

OLD = ROOT / "outputs/m2_m3_m4_dryrun_20261210"
DEPS = ["scripts/m2_b32_growth.py", "scripts/m2_b35_replicas.py", "src/evaluation/n1_panel.py",
        "src/statistics/two_way_fixed_effects.py"]


def dev_panel() -> tuple[np.ndarray, np.ndarray, np.ndarray, str]:
    p = OLD / "prod_m2_m3_m4_manifest.json"
    check(sha256_file(p) == PLAN["panel_parent"], "Unexpected Dev manifest")
    meta = json.loads(p.read_bytes())
    f = OLD / "m4_qa_panel.parquet"
    check(meta["mode"] == "dev_dryrun" and not meta["scientific_certification"] and
          sha256_file(f) == meta["artifacts"]["hashes"][f.name], "Panel provenance")
    table = pq.read_table(f)
    q, t = (np.array(table[k].to_pylist()) for k in ("query_id", "transition"))
    check(len(set(zip(q, t))) == len(q), "Duplicate rows")
    z = np.column_stack([table[k].to_numpy() for k in ("sed_plus_median", "pseudo_drift_sym_sed", "rr_arm_b")])
    keep = identical_rows(q, z)
    return q[keep], t[keep], z[keep], sha256_file(f)


def identical_rows(q: np.ndarray, z: np.ndarray) -> np.ndarray:
    masks = []
    for col in z.T:
        ok = np.isfinite(col) & np.isfinite(z[:, -1])
        counts = Counter(q[ok])
        masks.append(ok & np.array([counts[key] >= 2 for key in q]))
    check(all(np.array_equal(masks[0], m) for m in masks[1:]), "Non-identical recurring samples")
    return masks[0]


def within(values: np.ndarray, q: np.ndarray, t: np.ndarray) -> np.ndarray:
    x = two_way_demean(values[:, 0], values, q, t)[1]
    check(bool(np.isfinite(x).all() and (x.std(axis=0) > 1e-12).all()), "Unidentified within variation")
    return x


def old_contrasts(q: np.ndarray, t: np.ndarray, z: np.ndarray) -> list[Row]:
    rows = []
    for drop in ["none", *sorted(set(t))]:
        keep = t != drop
        keep[keep] = identical_rows(q[keep], z[keep])
        x, p, y = within(z[keep], q[keep], t[keep]).T
        a, b = x/x.std(), p/p.std()
        dx, dp = float(a @ y / len(y)), float(b @ y / len(y))
        rows.append(dict(omit=drop, n=len(x), queries=len(set(q[keep])), transitions=len(set(t[keep])),
                         zeros=float(np.mean(z[keep, 0] == 0)), sd=x.std(), pseudo_sd=p.std(),
                         correlation=float(a @ b / len(x)), beta_sd=dx, pseudo_beta_sd=dp, difference=dx-dp))
    return rows


def support_panel(data: dict[str, Row], models: Row, out: Path) -> tuple[list[Row], list[Row]]:
    saved, log, indices, paths = {}, [], {}, {}
    for a, b in zip(SIDS, SIDS[1:]):
        tid = f"{a}->{b}"
        g = data[a]
        check(set(g["entities"]) <= set(data[b]["entities"]), "Unexpected disappearing entities")
        buckets, folds = panel(g, tid)
        by_hop = eligible_paths(g["triples"], g["entities"], hops=(2, 3))
        paths[tid] = [p for k in (2, 3) for p in cap_per_head(by_hop[k], 5, salt="prod-m4-v1")]
        indices[tid] = {e: i for i, e in enumerate(g["entities"])}
        for rep in DOMAINS:
            u, v = (weights(models, f"{rep}_{s}", data[s], g["entities"]) for s in (a, b))
            audit: list[Row] = []
            d, _ = align(u, v, folds, audit)
            log.extend(dict(tid=tid, replica=rep, **r) for r in audit)
            result = reduce_pair(d, None, buckets)
            saved[f"{tid}_{rep}_d"] = d
            saved[f"{tid}_{rep}_sed"] = result["sed"]
            saved[f"{tid}_{rep}_pseudo"] = cf.symmetrized_pseudo_drift(
                np.median(d[:, 3:6], axis=1), np.median(d[:, 6:], axis=1), buckets,
                NULL["support_minimum"], NULL["mad_epsilon"], mad_threshold=NULL["mad_threshold"]
            )["sed_plus_symmetrized"]
    np.savez(out / "distances.npz", **saved)
    save_rows(out / "folds.csv", log)
    recurring = set.intersection(*(set(ps) for ps in paths.values()))
    check(len(recurring) > 0, "No recurring paths")
    rows = []
    for tid in paths:
        for path in sorted(recurring):
            ids = [indices[tid][e] for e in support_entities(path)]
            row = {"query": "|".join(path), "tid": tid}
            for rep in DOMAINS:
                for metric in ("sed", "pseudo"):
                    v = saved[f"{tid}_{rep}_{metric}"][ids]
                    check(bool(np.isfinite(v).all()), "Missing support")
                    row[f"{rep}_{metric}"] = float(np.median(v))
            rows.append(row)
    q, t = (np.array([r[k] for r in rows]) for k in ("query", "tid"))
    metrics = [f"{rep}_{m}" for rep in DOMAINS for m in ("sed", "pseudo")]
    x = np.array([[r[k] for k in metrics] for r in rows])
    xw = within(x, q, t)
    audit_support = [dict(score=k, n=len(q), zeros=int((x[:, j] == 0).sum()), within_sd=xw[:, j].std(),
                          queries_varying=len(set(q[abs(xw[:, j]) > 1e-12]))) for j, k in enumerate(metrics)]
    save_rows(out / "support_before_rr.csv", audit_support)
    # Evaluate only after fixing the common support and checking within variation.
    for r in rows:
        b = r["tid"].split("->")[1]
        g = data[b]
        e2i = {e: i for i, e in enumerate(g["entities"])}
        path = tuple(r["query"].split("|"))
        rels = path_relations(path)
        others = path_answers(g["triples"], path[0], rels) - {path[-1]}
        for rep in DOMAINS:
            rr = [reciprocal_rank_path(models[f"{rep}_{b}_{s}"], models[f"{rep}_{b}_{s}_relations"],
                                       e2i, g["relations"], path[0], rels, path[-1], others) for s in SEEDS]
            check(all(0 < v <= 1 for v in rr), "Non-eligible RR")
            r[f"{rep}_rr"] = float(np.median(rr))
    y = within(np.array([[r[f"{rep}_rr"] for rep in DOMAINS] for r in rows]), q, t)
    contrasts = []
    for j, name in enumerate(("sed", "pseudo")):
        a, b = xw[:, j], xw[:, j+2]
        c, d = y.T
        same = float((a@c + b@d)/(2*len(a)))
        cross = float((a@d + b@c)/(2*len(a)))
        np.testing.assert_allclose(same-cross, np.mean((a-b)*(c-d))*.5, atol=1e-14)
        contrasts.append(dict(metric=name, n=len(q), queries=len(recurring), same=same, cross=cross, gap=same-cross))
    return rows, contrasts


def run(fit: Path, out: Path) -> None:
    data = graphs()
    parent = fit / "manifest.json"
    m = json.loads(parent.read_bytes())
    check(m["inputs"]["data_hash"] == sha256_json([data, DOMAINS]) and m["scope"] == PLAN["scope"]
          and sha256_file(fit / "weights.npz") == m["artifacts"]["hashes"]["weights.npz"], "Replica provenance")
    for name, digest in m["code"].items():
        check(sha256_file(ROOT / name) == digest, "Changed training source")
    out.mkdir(parents=True, exist_ok=False)
    with np.load(fit / "weights.npz") as f:
        rows, diagnostics = support_panel(data, dict(f), out)
    save_rows(out / "replicas.csv", rows)
    save_rows(out / "covariance.csv", diagnostics)
    q, t, z, source = dev_panel()
    subset = {(qid, tid) for qid, tid in zip(q, t) if tid in {r["tid"] for r in rows}}
    check({(r["query"], r["tid"]) for r in rows} <= subset, "New panel not contained in seen Dev")
    save_rows(out / "loto.csv", old_contrasts(q, t, z))
    finish(out, "B3.5-panel", "scripts/m2_b35_panel.py", [data, source], **binding(list(data.values())),
           fit_manifest=sha256_file(parent), old_manifest=PLAN["panel_parent"], panel=source,
           query_hash=sha256_json([(r["query"], r["tid"]) for r in rows]), extra_files=DEPS)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
