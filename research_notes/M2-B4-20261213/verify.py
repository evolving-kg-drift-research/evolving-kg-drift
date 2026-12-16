"""B4 independent readback of files and order statistics. No model or runner imports."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = json.loads((HERE/"design.json").read_bytes())
B3 = ROOT/"outputs/m2_b3_20261213"


def require(condition: bool, label: str) -> None:
    if not condition:
        raise ValueError(label)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify_manifest(path: Path) -> dict:
    m = json.loads((path/"manifest.json").read_bytes())
    require(not m["scientific_certification"] and m["access"]["state"] == "dev", "Scope")
    require(m["inputs"]["design_sha256"] == digest(HERE/"design.json") and
            m["inputs"]["backbone_sha256"] == digest(ROOT/"configs/prod_m2_m3_m4_v1.yaml"), "Design")
    require(m["training_seeds"] == [13, 37, 101], "Seed set")
    for parent, files in ((ROOT, m["code"]), (path, m["artifacts"]["hashes"])):
        for k, v in files.items():
            require(digest(parent/k) == v, k)
    return m


def verify_reference(raw: dict, g: dict) -> None:
    degree = np.array(g["base"]["degree"])
    n = len(degree)
    bucket = np.searchsorted([2, 5], degree)
    np.testing.assert_array_equal(raw["buckets"], bucket)
    require(n in (296, 599), "Unexpected Dev transition")
    merged = np.minimum(bucket, int(n == 599))
    cal = np.stack([np.sort(raw[f"apart_{i}"][:, :3])[:, 1] for i in range(6)])
    labels = [f"{a}_{b}" for a in ("apart", "joined") for b in range(6, 12)] + ["replica_A", "replica_B"]
    distance = np.stack([raw[k] for k in labels])
    require(distance.shape == (14, n, 9) and np.isfinite(distance).all(), "Coverage")
    delta = np.sort(distance[:, :, :3], axis=2)[:, :, 1]
    base = np.sort(distance[:, :, 3:], axis=2)[:, :, 2:4].mean(2)
    for method in ("within6", "growth", "growth50"):
        observed = np.stack([raw[k+"_"+method] for k in labels])
        for i in range(n):
            others = np.flatnonzero((merged == merged[i]) & (np.arange(n) != i))
            if method == "growth50":
                dist = np.abs(np.log1p(degree) - np.log1p(degree[i]))
                dist[i] = np.inf
                others = np.argsort(dist, kind="stable")[:50]
            require(i not in others and len(others) >= 50, "LTO")
            refs = base[:, others] if method == "within6" else cal[:, others].reshape(1, -1)
            x = np.sort(refs, axis=1)
            depth = x.shape[1]
            m = np.median(x, axis=1)
            mad = np.median(np.abs(x-m[:, None]), axis=1)
            d = delta[:, i]
            q = x[:, (95*depth+99)//100-1]
            iqr = np.percentile(x, 75, axis=1)-np.percentile(x, 25, axis=1)
            rank = ((d[:, None] > x).mean(1) + (d[:, None] >= x).mean(1))*.5
            z = (d-m)/(1.4826*mad+1e-4)
            expected = np.stack(np.broadcast_arrays(d, d-m, np.maximum(0, z), z, (d-m)/(iqr/1.349+1e-4),
                                                     rank, m, mad, q, d > q, z >= 2), axis=1)
            np.testing.assert_allclose(observed[:, i], expected, atol=1e-12, rtol=1e-11)


def verify_graphs(fit: Path, out: Path) -> None:
    designs = json.loads((fit/"graphs.json").read_bytes())
    log = read(out/"folds.csv")
    require(len({(r["tid"], r["label"], r["pair"], r["fold"]) for r in log}) == len(log) == 1800 and
            all(r["valid"] == "True" for r in log), "Expected 40 full contrasts")
    for tid, g in designs.items():
        old = set(g["base"]["entities"])
        apart = set(map(tuple, g["apart"]["triples"]))
        joined = set(map(tuple, g["joined"]["triples"]))
        require(len(apart-joined) == len(joined-apart) == 48 and
                g["apart"]["degree"] == g["joined"]["degree"], "Incidence")
        require(all((h in old) == (t in old) for h, _, t in apart), "Disjoint component")
        require({e for e in apart if e[0] in old} == set(map(tuple, g["base"]["triples"])), "Base edges")
        for i in range(12):
            with np.load(fit/f"{tid}_{i:02d}.npz") as w:
                arms = ("base", "apart", "joined") if i >= 6 else ("base", "apart")
                require(len(w.files) == len(arms)*6, "Checkpoint inventory")
                for a in arms:
                    for s in (13, 37, 101):
                        require(w[f"{a}_{s}"].shape == (len(g[a]["entities"]), 64), "Embedding dimensions")
        with np.load(out/f"{tid}.npz") as r:
            raw = dict(r)
        verify_reference(raw, g)
        prev = tid.replace("-", "->")
        path = B3/"panel"
        inventory = json.loads((path/"manifest.json").read_bytes())["artifacts"]["hashes"]
        for file in ("distances.npz", "replicas.csv"):
            require(inventory[file] == digest(path/file), file)
        idx = {e: i for i, e in enumerate(g["base"]["entities"])}
        query = [r["query"] for r in read(path/"replicas.csv") if r["tid"] == prev]
        require(len(query) == len(set(query)) == 249, "Recurring queries")
        members = [[idx[e] for e in dict.fromkeys(p.split("|")[::2])] for p in query]
        with np.load(path/"distances.npz") as earlier:
            for rep in ("replica_A", "replica_B"):
                np.testing.assert_array_equal(earlier[prev+"_"+rep+"_d"], raw[rep])
                for method in ("within6", "growth", "growth50"):
                    a = raw[rep+"_"+method]
                    if method == "within6":
                        np.testing.assert_allclose(a[:, 2], earlier[prev+"_"+rep+"_sed"], atol=1e-13)
                    for col, metric in enumerate(("delta", "r", "sed", "mad_z", "iqr_z", "rank")):
                        expected = [np.median(a[m, col]) for m in members]
                        np.testing.assert_array_equal(expected, raw[f"qa_{rep}_{method}_{metric}"])
        for k in range(3):
            require((raw["target"] & (raw["buckets"] == k)).sum() == 8, "Targets")
        for row in read(out/"retention_blocks.csv"):
            if row["tid"] != tid or row["group"] != "target":
                continue
            col = ("delta", "r", "sed", "mad_z", "iqr_z", "rank").index(row["metric"])
            x, y = [raw[f"{a}_{row['block']}_{row['method']}"][raw["target"], col] for a in ("apart", "joined")]
            win = (1+np.sign(y-x).mean())/2
            auc = (1+np.sign(np.subtract.outer(y, x)).mean())/2
            np.testing.assert_allclose([win, auc], [float(row["win"]), float(row["auc"])], atol=1e-12)


def verify_sim(out: Path) -> None:
    runs = read(out/"blocks.csv")
    require(len({(r["block"], r["method"], r["effect"], r["scenario"]) for r in runs})
            == len(runs) == 384*4*4*5, "Simulation inventory")
    for row in read(out/"summary.csv"):
        cell = [r for r in runs if all(r[k] == row[k] for k in ("method", "effect", "scenario"))]
        require(len(cell) == 384 and int(row["n"])+int(row["missing"]) == 384, "Denominator")
        for name in ("reject_zero", "cover"):
            x = np.array([float(r[name]) for r in cell if int(r["available"])])
            require(len(x) == int(row["n"]), "Unavailable")
            if len(x):
                p = x.mean()
                np.testing.assert_allclose([p, np.sqrt(p*(1-p)/(len(x)-1))],
                                           [float(row[name]), float(row[name+"_mcse"])], atol=1e-12)
        if float(row["effect"]) == 0:
            require(all(float(r["reject_zero"])+float(r["cover"]) == 1 for r in cell if int(r["available"])), "Null")


def verify_diagnostics(root: Path) -> None:
    d = root/"diagnostics"
    m = verify_manifest(d)
    require(m["inputs"]["parents"] == [digest(root/k/"manifest.json") for k in ("fit", "scores")], "Parents")
    blocks = {(r["tid"], r["block"], r["group"]): r for r in read(root/"scores/detection_blocks.csv")
              if r["method"] == "growth"}
    pairs = read(d/"crossed.csv")
    require(len(pairs) == 24, "Crossed comparisons")
    for row in pairs:
        ref = blocks[row["tid"], row["block"], {"remote": "other", "target": "target"}[row["group"]]]
        require(row["n"] == ref["n"], "Crossed denominator")
        for field, key in (("baseline", "q_before"), ("observed", "q_after")):
            require(float(row[field]) == float(ref[key]), "Diagonal")
        require(all(0 <= float(row[k]) <= 1 for k in ("rotation_only", "weights_only")), "Crossed rates")
    data = []
    for tid in ("T01-T02", "T02-T03"):
        with np.load(root/"scores"/f"{tid}.npz") as f:
            data.append(dict(f))
    rows = read(d/"query.csv")
    require(len(rows) == 36, "Query diagnostics")
    for row in rows:
        key = "qa_{replica}_{method}_{metric}".format(**row)
        a, b = [x[key] for x in data]
        require(int(row["zeros"]) == 498-np.count_nonzero([a, b]) and
                int(row["varying"]) == np.count_nonzero(a != b), "Query counts")
        power = np.sort((a-b-np.mean(a-b))**2)
        np.testing.assert_allclose(power[-4:].sum()/power.sum(), float(row["top4_share"]))
    rows = read(d/"localization.csv")
    require(len(rows) == 648, "Localization")
    for row in rows:
        raw = data[("T01-T02", "T02-T03").index(row["tid"])]
        k = ("delta", "r", "sed", "mad_z", "iqr_z", "rank").index(row["metric"])
        x = raw["joined_{block}_{method}".format(**row)][:, k]
        mask = raw["buckets"] == int(row["bucket"])
        a = x[mask & raw["target"]]
        b = x[mask & ~raw["target"] & ~raw["touched"]]
        require(len(a) == 8 and len(b) == int(row["n_other"]), "Comparison denominator")
        dif = a[:, None]-b
        np.testing.assert_allclose(((dif > 0).mean() + (dif == 0).mean()/2), float(row["auc"]))


def main(root: Path) -> None:
    hashes = json.loads((HERE/"manifests.json").read_bytes())
    require(set(hashes) == {"fit", "scores", "inference_r2", "diagnostics"}, "Recorded runs")
    for folder, sha in hashes.items():
        require(digest(root/folder/"manifest.json") == sha, folder)
    for k, name in (("replicas_sha256", "replicas"), ("panel_sha256", "panel"), ("simulation_sha256", "inference")):
        require(digest(B3/name/"manifest.json") == PLAN[k], name)
    verify_manifest(root/"fit")
    meta = verify_manifest(root/"scores")
    require(meta["inputs"]["fit"] == digest(root/"fit/manifest.json"), "Fit provenance")
    verify_manifest(root/"inference_r2")
    verify_graphs(root/"fit", root/"scores")
    verify_sim(root/"inference_r2")
    verify_diagnostics(root)
    print("Dev B4 readback passed: manifests, 180 trajectories, 1800 folds, LTO metrics and 30720 trial rows.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
