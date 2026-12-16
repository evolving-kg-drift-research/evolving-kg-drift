"""Read-only B1 replay from aligned-ID checkpoints, without importing the B1 runner."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Callable

import b1_contract as c
import numpy as np
from b1_contract import Row, a, check
from verify_a1_screening import interval


def oracle(delta: np.ndarray, cal: np.ndarray, b: np.ndarray) -> np.ndarray:
    groups = a.cf.merged_groups({int(k): int((b == k).sum()) for k in np.unique(b)}, 50)
    rows = []
    for i, d in enumerate(delta):
        peers = [
            j
            for j in range(len(b))
            if i != j and groups[int(b[i])] == groups[int(b[j])]
        ]
        check(len(peers) >= 50, "LTO")
        ref = np.sort(cal.T[peers].flatten())
        q = ref[math.ceil(0.95 * len(ref)) - 1]
        m = np.median(ref)
        mad = np.median(np.abs(ref - m))
        check(mad >= 1e-12, "MAD")
        rows.append(
            [d, d - m, max(0, (d - m) / (1.4826 * mad + 0.0001)), q, int(d > q)]
        )
    return np.asarray(rows)


def inspect_block(out: Path, specs: Row, key: c.Key, binding: str) -> tuple:
    path = out / c.path_for(key)
    receipt = json.loads(path.with_suffix(".json").read_bytes())
    check(
        receipt["sha256"] == a.sha256_file(path)
        and receipt["key"] == list(key)
        and receipt["config_hash"] == binding
        and 0 < receipt["elapsed"] < math.inf,
        "Receipt",
    )
    graphs, meta = c.plan(specs, key)
    meta["coupling"] = c.coupling(graphs, meta["domains"]["6_base"])
    g = graphs["0_base"]
    b = np.array(list(map(a.cf.degree_bucket, g["degree"])))
    folds = a.cf.stratified_folds(
        g["entities"], list(map(int, b)), key[0] + "->" + c.PAIRS[key[0]], 5
    )
    with np.load(path, allow_pickle=False) as f:
        check(
            sorted(f.files) == sorted([*graphs, "meta", "growth", "positive"]),
            "Checkpoint inventory",
        )
        check(json.loads(str(f["meta"])) == meta, "Graph/domain binding")
        emb = {k: f[k] for k in graphs}
        check(
            all(
                x.shape == (3, len(b), 64) and np.isfinite(x).all()
                for x in emb.values()
            ),
            "Embedding",
        )
        c.unique_weights(emb)

        def replay(j: int, arm: str) -> np.ndarray:
            cols = []
            for seed in range(3):
                d, diag = a.cf.crossfit_distances(
                    emb[f"{j}_base"][seed],
                    emb[f"{j}_{arm}"][seed],
                    folds,
                    5,
                    max_relative_holdout_residual=1.50,
                    require_all_folds_valid=True,
                )
                check(
                    np.isfinite(d).all()
                    and len(diag) == 5
                    and all(t["valid"] for t in diag),
                    "Fold",
                )
                cols.append(d)
            return np.sort(cols, axis=0)[1]

        cal = np.array([replay(i, "growth") for i in range(6)])
        scores = []
        for arm in ("growth", "positive"):
            x = oracle(replay(6, arm), cal, b)
            check(
                x.shape == f[arm].shape and np.allclose(x, f[arm], atol=1e-12, rtol=0),
                "Score replay",
            )
            scores.append(x)
    return b, np.asarray(meta["tiers"]), *scores


def rates(b: np.ndarray, t: np.ndarray, neg: np.ndarray, pos: np.ndarray) -> Row:
    result = {}
    for i in (-1, 0, 1, 2):
        ids = np.flatnonzero((b >= 0) if i < 0 else b == i)
        targets = ids[t[ids] == "direct_target"]
        other = ids[~np.isin(t[ids], ["direct_target", "direct_head"])]
        check(len(targets) > 0 and len(other) > 0, "Target coverage")
        for metric, arr, idx in (
            ("cal", neg, ids),
            ("before", neg, targets),
            ("sens", pos, targets),
        ):
            result[f"{metric}/{i}"] = (
                int(np.sum(arr[idx, 0] > arr[idx, 3])) / len(idx),
                len(idx),
            )
        result[f"sed2/{i}"] = (
            int(np.sum(pos[targets, 2] >= 2)) / len(targets),
            len(targets),
        )
        z = np.sort(pos[other, 2])
        auc = sum(
            int(z.searchsorted(x, "left") + z.searchsorted(x, "right"))
            for x in pos[targets, 2]
        )
        result[f"auc/{i}"] = (auc / (2 * len(z) * len(targets)), None)
    far = np.flatnonzero(t == "far_isolated")
    result["far"] = (
        float(np.mean(pos[far, 0] > pos[far, 3])) if len(far) else None,
        len(far),
    )
    return result


def summarize(rows: Row, ci: Callable = interval) -> Row:
    check(set(rows) == set(c.keys()), "Incomplete blocks")
    cells = {}
    for left, family, rep in sorted({k[:3] for k in rows}):
        group = [rows[left, family, rep, j] for j in range(16)]
        for name in sorted(group[0]):
            values, counts = zip(*(g[name] for g in group))
            bounds = None
            if name in ("cal/0", "cal/1", "cal/2"):
                bounds = (0.02, 0.09)
            elif name in ("sens/-1", "sens/2"):
                bounds = (0.5 if name == "sens/-1" else 0.3, 1.0)
            elif name in ("auc/0", "auc/1", "auc/2"):
                bounds = (0.75, 1.0)
            elif name == "far":
                bounds = (0.0, 0.09)
            p = lo = hi = None
            if None not in values:
                p, lo, hi = (
                    ci(list(values), counts[0])
                    if len(set(counts)) == 1
                    else (sum(values) / 16, None, None)
                )
            status = "DESCRIPTIVE"
            if bounds:
                status = "INCONCLUSIVE"
                if lo is not None and hi is not None:
                    if hi < bounds[0] or lo > bounds[1]:
                        status = "CLEAR_FAIL"
                    elif lo >= bounds[0] and hi <= bounds[1]:
                        status = "INSIDE"
            cells["/".join([left, family, rep, name])] = [p, lo, hi, status]
    return dict(
        cells=cells,
        panel="NOT_EVALUATED",
        certified=False,
        screening="CLEAR_FAIL"
        if any(v[-1] == "CLEAR_FAIL" for v in cells.values())
        else "INCONCLUSIVE",
    )


def verify(out: Path) -> Row:
    specs, binding = c.inputs()
    manifest = json.loads((out / "manifest.json").read_bytes())
    header = json.loads((out / "header.json").read_bytes())
    check(
        header["protocol_version"] == "v1-draft"
        and header["git"]["commit"] not in ("", "unknown")
        and isinstance(header["git"]["dirty_state"], bool)
        and header["seed"] is None
        and manifest["access"]["actor_or_runner"] == "run_b1.py"
        and bool(manifest["access"]["timestamp"]),
        "Provenance",
    )
    check(
        header["inputs"] == binding
        and header["config"] == c.config()
        and header["experiment_id"] == out.name
        and manifest["access"]["state"] == "dev"
        and all(manifest[k] == v for k, v in header.items()),
        "Manifest",
    )
    files = {"header.json", "blocks.json", "summary.json"}
    for key in c.keys():
        files.update([c.path_for(key), Path(c.path_for(key)).with_suffix(".json").name])
    check({p.name for p in out.iterdir()} == files | {"manifest.json"}, "Run inventory")
    check(
        manifest["artifacts"]["hashes"] == {f: a.sha256_file(out / f) for f in files},
        "Artifact hashes",
    )
    rows = {
        k: rates(*inspect_block(out, specs, k, binding["config_hash"]))
        for k in c.keys()
    }
    saved = json.loads((out / "blocks.json").read_bytes())
    check(set(saved) == {c.path_for(k) for k in rows}, "Block table")
    for key, row in rows.items():
        metrics = saved[c.path_for(key)]
        check(set(metrics) == set(row), "Block metrics")
        for name, (value, count) in row.items():
            other, n = metrics[name]
            check(
                n == count
                and (
                    other == value
                    or (
                        other is not None
                        and value is not None
                        and abs(value - other) < 1e-12
                    )
                ),
                "Block metric replay",
            )
    expected = summarize(rows)
    observed = json.loads((out / "summary.json").read_bytes())
    for key, row in expected["cells"].items():
        got = observed["cells"][key]
        check(
            len(got) == 4
            and all(
                x == y or (x is not None and y is not None and abs(x - y) < 1e-10)
                for x, y in zip(row[:3], got[:3])
            ),
            "Interval replay",
        )
        got[:3] = row[:3]
    check(expected == observed, "Verdict replay")
    return dict(blocks=len(rows), screening=expected["screening"], certified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory)))
