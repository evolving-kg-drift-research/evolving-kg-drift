"""Dev-only, 16-block B1 screening. No training without explicit execution and binding."""

from __future__ import annotations

import argparse
import json
import platform
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Callable, Iterable

import b1_contract as c
import numpy as np
from b1_contract import Row, a, check
from step3.methods import korn_graubard_wilson_ci


def score(delta: np.ndarray, cal: np.ndarray, b: np.ndarray) -> np.ndarray:
    check(
        delta.shape == b.shape
        and cal.shape == (6, len(b))
        and len(b) > 50
        and np.isfinite(delta).all()
        and np.isfinite(cal).all(),
        "Invalid calibration",
    )
    mapping = a.cf.merged_groups(
        {int(k): int((b == k).sum()) for k in np.unique(b)}, 50
    )
    groups = np.array([min(mapping[int(k)]) for k in b])
    result = []
    for i, d in enumerate(delta):
        peers = np.flatnonzero((groups == groups[i]) & (np.arange(len(b)) != i))
        check(len(peers) >= 50, "Insufficient distinct IDs")
        ref = cal[:, peers].ravel()
        center = np.median(ref)
        mad = np.median(abs(ref - center))
        check(mad >= 1e-12, "Degenerate MAD")
        q = np.quantile(ref, 0.95, method="inverted_cdf")
        result.append(
            [d, d - center, max(d - center, 0) / (1.4826 * mad + 1e-4), q, float(d > q)]
        )
    return np.array(result)


def distance(x: np.ndarray, y: np.ndarray, folds: np.ndarray) -> np.ndarray:
    check(x.shape == y.shape == (3, len(folds), 64), "Seed alignment shape")
    rows = []
    for left, right in zip(x, y):
        delta, diags = a.cf.crossfit_distances(
            left,
            right,
            folds,
            5,
            max_relative_holdout_residual=1.5,
            require_all_folds_valid=True,
        )
        check(
            len(diags) == 5
            and all(d["valid"] for d in diags)
            and np.isfinite(delta).all(),
            "Invalid alignment",
        )
        rows.append(delta)
    return np.median(rows, axis=0)


def block(specs: Row, key: c.Key, mapper: Callable) -> Row:
    graphs, meta = c.plan(specs, key)
    meta["coupling"] = c.coupling(graphs, meta["domains"]["6_base"])
    base = graphs["0_base"]
    ids = base["entities"]
    b = np.array([a.cf.degree_bucket(v) for v in base["degree"]])
    folds = a.cf.stratified_folds(ids, b.tolist(), key[0] + "->" + c.PAIRS[key[0]], 5)
    jobs = [(k, g, s, meta["domains"][k]) for k, g in graphs.items() for s in c.SEEDS]
    data = {}
    for (k, _, s, _), (name, seed, ent, rel) in zip(
        jobs, mapper(a.train_worker, jobs), strict=True
    ):
        check(
            (name, seed) == (k, s)
            and np.isfinite(ent).all()
            and np.isfinite(rel).all(),
            "Worker mismatch",
        )
        if k not in data:
            data[k] = []
        idx = {v: i for i, v in enumerate(graphs[k]["entities"])}
        data[k].append(ent[[idx[e] for e in ids]])
    raw = {k: np.stack(v) for k, v in data.items()}
    c.unique_weights(raw)
    cal = np.stack(
        [distance(raw[f"{j}_base"], raw[f"{j}_growth"], folds) for j in range(6)]
    )
    for arm in ("growth", "positive"):
        delta = distance(raw["6_base"], raw["6_" + arm], folds)
        raw[arm] = score(delta, cal, b)
    raw["meta"] = np.array(json.dumps(meta, sort_keys=True, allow_nan=False))
    return raw


def metrics(b: np.ndarray, tiers: np.ndarray, neg: np.ndarray, pos: np.ndarray) -> Row:
    result = {}
    for i in (-1, 0, 1, 2):
        mask = b == i if i >= 0 else b >= 0
        target = mask & (tiers == "direct_target")
        untouched = mask & ~np.isin(tiers, ["direct_head", "direct_target"])
        check(target.any() and untouched.any(), "Missing comparison")
        result[f"cal/{i}"] = (float(neg[mask, 4].mean()), int(mask.sum()))
        result[f"sens/{i}"] = (float(pos[target, 4].mean()), int(target.sum()))
        result[f"auc/{i}"] = (a.compute_auroc(pos[target, 2], pos[untouched, 2]), None)
        result[f"before/{i}"] = (float(neg[target, 4].mean()), int(target.sum()))
        result[f"sed2/{i}"] = (float((pos[target, 2] >= 2).mean()), int(target.sum()))
    far = tiers == "far_isolated"
    result["far"] = (
        (float(pos[far, 4].mean()), int(far.sum())) if far.any() else (None, 0)
    )
    return result


def interval(values: list[float], n: int | None) -> list:
    x = np.array(values)
    p = float(x.mean())
    if x.std(ddof=1) <= 1e-12:
        return [p, None, None]
    if n is None:
        margin = 2.13144955 * x.std(ddof=1) / 4
        return [p, float(p - margin), float(p + margin)]
    ci = korn_graubard_wilson_ci(x[None, :], np.array([n]))
    return [p, ci["left"].item(), ci["right"].item()]


def save(path: Path, obj: Row) -> None:
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, sort_keys=True, allow_nan=False, indent=2)


def run(out: Path, specs: Row, binding: Row, workers: int, resume: bool) -> None:
    from verify_b1 import inspect_block, summarize, rates

    commit, dirty = a.get_git_info(a.ROOT)
    check(commit != "unknown", "Git provenance")
    header = dict(
        experiment_id=out.name,
        protocol_version="v1-draft",
        inputs=binding,
        config=c.config(),
        git=dict(commit=commit, dirty_state=dirty),
        seed=None,
        environment=dict(
            python=platform.python_version(),
            os=platform.platform(),
            numpy=np.__version__,
        ),
        hardware=dict(cpu=platform.processor() or platform.machine(), ram=None),
    )
    if resume:
        check(not (out / "summary.json").exists(), "Sealed summary")
        check(
            not (out / "manifest.json").exists()
            and json.loads((out / "header.json").read_bytes()) == header,
            "Run closed or provenance changed",
        )
    else:
        out.mkdir(parents=True, exist_ok=False)
        save(out / "header.json", header)
    rows = {}
    hashes = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for key in c.keys():
            path = out / c.path_for(key)
            receipt = path.with_suffix(".json")
            if not receipt.exists():
                check(not path.exists(), "Orphan checkpoint: use new run ID")
                start = time.monotonic()
                data = block(specs, key, pool.map)
                with path.open("xb") as f:
                    np.savez(f, **data)
                save(
                    receipt,
                    dict(
                        config_hash=binding["config_hash"],
                        sha256=a.sha256_file(path),
                        key=list(key),
                        elapsed=time.monotonic() - start,
                    ),
                )
            data = inspect_block(out, specs, key, binding["config_hash"])
            rows[key] = metrics(*data)
            replayed = rates(*data)
            for label, (v, n) in rows[key].items():
                u, m = replayed[label]
                check(
                    n == m
                    and (
                        v == u
                        or (v is not None and u is not None and abs(v - u) < 1e-12)
                    ),
                    "Independent metric replay",
                )
            for f in (path, receipt):
                hashes[f.name] = a.sha256_file(f)
            print(len(rows), path.name, flush=True)
    check(c.inputs()[1] == binding, "Inputs changed")
    save(out / "blocks.json", {c.path_for(key): row for key, row in rows.items()})
    save(out / "summary.json", summarize(rows, interval))
    for f in ("header.json", "blocks.json", "summary.json"):
        hashes[f] = a.sha256_file(out / f)
    save(
        out / "manifest.json",
        dict(
            **header,
            artifacts=dict(hashes=hashes),
            access=dict(
                state="dev", timestamp=a.utc_now_iso(), actor_or_runner="run_b1.py"
            ),
        ),
    )


def main(argv: Iterable[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "action",
        choices=["preflight", "execute", "resume"],
        nargs="?",
        default="preflight",
    )
    p.add_argument("--binding")
    p.add_argument("--run-id")
    p.add_argument("--workers", type=int, choices=range(1, 11), default=1)
    args = p.parse_args(argv)
    specs, binding = c.inputs()
    if args.action == "preflight":
        for key in c.keys():
            c.plan(specs, key)
        print(
            json.dumps(dict(binding=binding["config_hash"], blocks=192, training=False))
        )
        return
    import re

    check(
        args.binding == binding["config_hash"]
        and re.fullmatch(r"b1_dev_[a-zA-Z0-9_-]+", args.run_id or "") is not None,
        "Require exact preflight --binding and new b1_dev_* run ID",
    )
    out = a.ROOT / "outputs" / args.run_id
    check(out.resolve() == out, "Redirected output")
    run(out, specs, binding, args.workers, args.action == "resume")


if __name__ == "__main__":
    main()
