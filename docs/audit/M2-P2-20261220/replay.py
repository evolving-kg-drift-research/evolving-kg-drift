"""Descriptive Dev replay. Run at repository root, with a new destination."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pyarrow
import pyarrow.parquet as pq

sys.path.insert(0, "src")
from drift import crossfit as cf  # noqa: E402

A = Path("outputs/m2_b51_a1_screening_20261213")
B = Path("outputs/b1_dev_screen_20261215_v1")
DEV = Path("outputs/m1_prod_dryrun_20261210/snapshots")
PAIRS = {"T01": "T02", "T02": "T03", "T05": "T06"}


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def q95(x: np.ndarray) -> float:
    return float(np.sort(x.ravel())[math.ceil(.95 * x.size) - 1])


def replay(path: Path, deg: np.ndarray, folds: np.ndarray) -> list[dict]:
    t, family, rep, block = path.stem.split("_")
    b = np.array(list(map(cf.degree_bucket, deg)))
    groups = cf.merged_groups(Counter(b.tolist()), 50)
    values, diagnostics, before = [], [], []
    with np.load(path, allow_pickle=False) as f:
        g = f["growth"]
        coupling = [x for x in json.loads(str(f["meta"]))["coupling"] if x["arm"] == "6_growth"]
        require(len(coupling) == 3, "coupling")
        for j in range(7):
            x, y = f[f"{j}_base"], f[f"{j}_growth"]
            ds = []
            for u, v in zip(x, y, strict=True):
                d, info = cf.crossfit_distances(u, v, folds, 5, require_all_folds_valid=True)
                require(len(info) == 5 and np.isfinite(d).all() and all(i["valid"] for i in info), path.name)
                diagnostics.extend(info)
                ds.append(d)
                if j == 6:
                    left, right = np.empty_like(u), np.empty_like(v)
                    for k in range(5):
                        for raw, centered in [(u, left), (v, right)]:
                            centered[folds == k] = raw[folds == k] - raw[folds != k].mean(0)
                    before.append(cf._cosine_distance(left, right))
            require(len(ds) == 3, "seeds")
            values.append(np.median(ds, axis=0))
    cal, ev = np.array(values[:6]), values[6]
    require(np.allclose(ev, g[:, 0], atol=1e-12, rtol=0), "delta " + path.name)
    rows = []
    for k in range(3):
        ids = np.flatnonzero(b == k)
        peers = np.flatnonzero(np.isin(b, groups[k]))
        # Six observations per peer. Removing a target shifts the order statistic by at most six.
        ref = cal[:, peers].T.ravel()
        rank = math.ceil(.95 * (len(ref) - 6)) - 1
        order = np.argsort(ref)
        window = order[rank:rank+7]
        owners = peers[order // 6]
        shift = np.bincount(owners[:rank], minlength=len(b))[ids]
        for offset in range(6):
            shift += (shift >= offset) & (owners[rank + offset] == ids)
        thresholds = ref[window[shift]]
        require(len(peers) > 50 and np.allclose(thresholds, g[ids, 3], atol=1e-12, rtol=0), "Q95")
        flags = ev[ids] > thresholds
        require(np.array_equal(flags, g[ids, 4]), "flags")
        tail = owners[ref[order] > q95(ref)]
        rows.append(dict(
            t=t, family=family, rep=rep, block=block, bucket=k, n=len(ids),
            degree_max=deg[ids].max(), peers=len(peers)-1, hits=flags.sum(),
            rate=flags.mean(), pre=np.median(before, axis=0)[ids].mean(), post=ev[ids].mean(),
            cal_mean=cal[:, ids].mean(), cal_p95=q95(cal[:, ids]), eval_p95=q95(ev[ids]),
            threshold=thresholds.mean(), own_tail=(b[tail] == k).mean(),
            pooled_rate=g[peers, 4].mean(), min_rank=min(i["rank_fraction"] for i in diagnostics),
            gap=max(i["gap"] for i in diagnostics), hold=max(i["hold_rel_frob"] for i in diagnostics),
            same_neg=sum(r["same_negative_id"] for r in coupling)/sum(r["shared"] for r in coupling),
            same_side=sum(r["same_side"] for r in coupling)/sum(r["shared"] for r in coupling),
        ))
    return rows


def main(out: Path) -> None:
    m = json.loads((B / "manifest.json").read_bytes())
    inputs = m["inputs"]
    source = [A/"manifest.json", B/"manifest.json", Path(__file__)]
    for folder in (A, B):
        hashes = json.loads((folder/"manifest.json").read_bytes())["artifacts"]["hashes"]
        for name, expected in hashes.items():
            if folder == B or name in ("neg_control_blocks.csv", "gate1_calibration_cis.csv"):
                require(digest(folder/name) == expected, name)
                if folder == A:
                    source.append(folder/name)
    require(len(source) == 5, "A1")
    for name in ["src/drift/crossfit.py", "configs/protocol_v1.yaml"]:
        require(digest(Path(name)) == inputs["code"][name], name)
    summary = json.loads((B/"summary.json").read_bytes())["cells"]
    blocks = json.loads((B/"blocks.json").read_bytes())
    require(len(blocks) == 192, "blocks")
    rows = []
    for t, end in PAIRS.items():
        p = DEV/t/"snapshot_edges.parquet"
        require(digest(p) == inputs["snapshot_files"][t], t)
        data = pq.read_table(p).to_pylist()
        degree = Counter(r[key] for r in data for key in ("subject_id", "object_id"))
        names = sorted(degree)
        deg = np.array([degree[n] for n in names])
        folds = cf.stratified_folds(names, list(map(cf.degree_bucket, deg)), t+"->"+end, 5)
        for name in sorted(blocks):
            if name.startswith(t+"_"):
                for row in replay(B/name, deg, folds):
                    v, n = blocks[name]["cal/"+str(row["bucket"])]
                    require(n == row["n"] and abs(v-row["rate"]) < 1e-12, name)
                    rows.append(row)
        print(t, len(rows), flush=True)
    require(len(rows) == 576, "cell count")
    cells = []
    for key, (p_hat, lo, hi, verdict) in sorted(summary.items()):
        if "/cal/" not in key or key.endswith("-1"):
            continue
        t, family, rep, _, k = key.split("/")
        group = [r for r in rows if (r["t"],r["family"],r["rep"],r["bucket"]) == (t,family,rep,int(k))]
        require(len({r["block"] for r in group}) == len(group) == 16, key)
        stats = {h: np.mean([r[h] for r in group]) for h in list(group[0])[5:]}
        require(abs(stats["rate"]-p_hat) < 1e-12, key)
        cells.append(dict(key=key, verdict=verdict, lo=lo, hi=hi, **stats))
    require(len(cells) == 36, "summary")
    out.mkdir(exist_ok=False)
    artifacts = {}
    for name, records in [("blocks.csv", rows), ("cells.csv", cells)]:
        with (out/name).open("x", newline="", encoding="utf8") as stream:
            writer = csv.DictWriter(stream, list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        artifacts[name] = digest(out/name)
    inputs["p2_files"] = {str(p): digest(p) for p in source}
    inputs["parent_config_hash"] = inputs["config_hash"]
    inputs["config_hash"] = hashlib.sha256(json.dumps(inputs["p2_files"],sort_keys=True).encode()).hexdigest()
    manifest = dict(experiment_id="M2-P2-20261220", protocol_version=m["protocol_version"],
        git=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                 dirty_state=bool(subprocess.check_output(["git","status","--short"]))),
        inputs=inputs, seed=None, training_seeds=[13,37,101],
        environment=dict(python=platform.python_version(), os=platform.platform(), numpy=np.__version__, pyarrow=pyarrow.__version__),
        hardware=dict(cpu=platform.processor(),ram=None), artifacts=dict(hashes=artifacts),
        access=dict(state="dev",timestamp=datetime.now(timezone.utc).isoformat(),actor_or_runner="P2 replay"))
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))