"""One-shot paired diagnostic on archived B1 Dev blocks."""

from __future__ import annotations
import json
import platform
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from source import B, HERE, PLAN, a, extract, inputs, raw_for, require
from models import fit
from demo import bounds

Row = dict[str, Any]
ROOT = Path.cwd()
CACHE_HASH = "790c6b46e690cab2d2262a444506ca8499e041535e72fc7ec689a6d86016f286"


def contrast(group: str, k: int, name: str, x: np.ndarray) -> Row:
    require(x.shape == (16,), "blocks")
    m = x.mean()
    h = 2.13144955 * x.std(ddof=1) / 4
    return dict(
        group=group,
        bucket=k,
        contrast=name,
        mean=m,
        lo=m - h if h > 1e-12 else None,
        hi=m + h if h > 1e-12 else None,
    )


def trial(data: Any, files: dict[str, Path]) -> dict[str, list[Row]]:
    rows = []
    results = []
    effects = []
    ref = json.loads(files[B + "blocks.json"].read_bytes())
    summary = json.loads(files[B + "summary.json"].read_bytes())["cells"]
    require(len(data) == 128, "coverage")
    for t in PLAN["pairs"]:
        for f in PLAN["families"]:
            for rep in PLAN["replicas"]:
                group = f"{t}/{f}/{rep}"
                rates: dict[tuple[str, int], list[float]] = defaultdict(list)
                for i in range(16):
                    key = group.replace("/", "_") + f"_{i}"
                    raw = raw_for(key, files)
                    tiers = np.array(json.loads(raw["meta"].item())["tiers"])
                    d = data[key][0].astype(int)
                    b = np.digitize(d, [3, 6])
                    pairs = data[key][1:8]
                    pos = raw["positive"]
                    for j in range(7):
                        pred = fit(np.delete(pairs, j, axis=0), d)
                        if j == 6:
                            np.testing.assert_allclose(
                                pred["B1"], raw["growth"][:, 3], atol=1e-12, rtol=0
                            )
                            np.testing.assert_array_equal(
                                pairs[j] > pred["B1"], raw["growth"][:, 4]
                            )
                        for method, q in pred.items():
                            for k in range(3):
                                mask = b == k
                                hits = int((pairs[j, mask] > q[mask]).sum())
                                n = int(mask.sum())
                                rates[method, k].append(hits / n)
                                rows.append(
                                    dict(
                                        group=group,
                                        block=i,
                                        held=j,
                                        method=method,
                                        metric=f"cal/{k}",
                                        hits=hits,
                                        n=n,
                                    )
                                )
                            if j != 6:
                                continue
                            for k in (-1, 2, 3):
                                mask = tiers == "direct_target"
                                if k == 2:
                                    mask &= b == 2
                                if k == 3:
                                    mask = tiers == "far_isolated"
                                rows.append(
                                    dict(
                                        group=group,
                                        block=i,
                                        held=j,
                                        method=method,
                                        metric="far" if k == 3 else f"sens/{k}",
                                        hits=int((pos[mask, 0] > q[mask]).sum()),
                                        n=int(mask.sum()),
                                    )
                                )
                for method in PLAN["arms"]:
                    for metric in (
                        "cal/0",
                        "cal/1",
                        "cal/2",
                        "sens/-1",
                        "sens/2",
                        "far",
                    ):
                        r = [
                            x
                            for x in rows
                            if x["group"] == group
                            and x["method"] == method
                            and x["metric"] == metric
                            and x["held"] == 6
                        ]
                        require(len(r) == 16, group)
                        vals = [x["hits"] / x["n"] if x["n"] else None for x in r]
                        p = lo = hi = None
                        if None not in vals:
                            if len({x["n"] for x in r}) == 1:
                                p, lo, hi = bounds(vals, r[0]["n"])
                            else:
                                p = sum(vals) / 16
                        lower, upper = {
                            "sens/-1": (0.5, 1.0),
                            "sens/2": (0.3, 1.0),
                            "far": (0, 0.09),
                        }.get(metric, (0.02, 0.09))
                        verdict = "INCONCLUSIVE"
                        if lo is not None and hi is not None:
                            if lo >= lower and hi <= upper:
                                verdict = "INSIDE"
                            elif hi < lower or lo > upper:
                                verdict = "CLEAR_FAIL"
                        if method == "B1":
                            for x, v in zip(r, vals):
                                require(
                                    ref[group.replace("/", "_") + f"_{x['block']}.npz"][
                                        metric
                                    ]
                                    == [v, x["n"]],
                                    metric,
                                )
                            orig = summary[group + "/" + metric]
                            require(
                                orig[3] == verdict
                                and all(
                                    x == y
                                    or (
                                        x is not None
                                        and y is not None
                                        and abs(x - y) < 1e-10
                                    )
                                    for x, y in zip([p, lo, hi], orig)
                                ),
                                group + metric,
                            )
                        results.append(
                            dict(
                                group=group,
                                method=method,
                                metric=metric,
                                estimate=p,
                                lo=lo,
                                hi=hi,
                                status=verdict,
                            )
                        )
                for k in range(3):
                    y = {m: np.array(rates[m, k]).reshape(16, 7) for m in PLAN["arms"]}

                    def pair(x: np.ndarray) -> np.ndarray:
                        return x[:, 6] - x[:, :6].mean(1)

                    for m, x in y.items():
                        effects.append(contrast(group, k, m + "_rotated", x.mean(1)))
                        effects.append(contrast(group, k, m + "_pair6", pair(x)))
                        if m != "B1":
                            diff = x - y["B1"]
                            effects.append(
                                contrast(group, k, m + "_vs_B1", diff.mean(1))
                            )
                            effects.append(
                                contrast(group, k, m + "_interaction", pair(diff))
                            )
                print(group, flush=True)
    for m in PLAN["arms"]:
        print(
            m,
            Counter(
                r["status"]
                for r in results
                if r["method"] == m and r["metric"].startswith("cal")
            ),
        )
    return dict(blocks=rows, cells=results, effects=effects)


def main(out: Path, cache: Path | None) -> None:
    require(not out.exists(), "Use new output directory")
    files = inputs()
    if cache:
        require(a.digest(cache) == CACHE_HASH, "cache")
        data = np.load(cache, allow_pickle=False)
    else:
        data = extract()
    tables = trial(data, files)
    a.save(out, tables)
    parent = json.loads(Path("reports/figures_c/b20_21/manifest.json").read_bytes())
    paths = [
        *files.values(),
        *HERE.glob("*.py"),
        HERE / "plan.json",
        Path("amendments/AMEND-2026-009.yaml"),
        Path("research_notes/M2-B5-20261213/measurement/step3/methods.py"),
        Path(a.__file__),
        Path("reports/defense/demo.py"),
        Path("reports/defense/verify_vectors.py"),
        Path("reports/scope_c/sources.json"),
    ]
    hashes = {p.resolve().relative_to(ROOT).as_posix(): a.digest(p) for p in paths}
    raw = json.loads(files[B + "manifest.json"].read_bytes())

    def hashed(obj: Any) -> str:
        return a.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()

    bindings = {k: v for k, v in raw["inputs"].items() if "map" in k}
    snap = {k: v for k, v in hashes.items() if k.endswith("parquet")}
    manifest = dict(
        experiment_id=out.name,
        protocol_version=parent["protocol_version"],
        config=PLAN,
        git=dict(
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--short"])),
        ),
        inputs=dict(
            files=hashes,
            config_hash=hashed(PLAN),
            data_hash=hashed(hashes),
            snapshot_hash=hashed(snap),
            query_hash=None,
            entity_map_hash=bindings.get("entity_map_hash"),
            relation_map_hash=bindings.get("relation_map_hash"),
            cache_sha256=CACHE_HASH if cache else None,
        ),
        seed=None,
        training_seeds=PLAN["seeds"],
        environment=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
            pyarrow=a.pyarrow.__version__,
        ),
        hardware=dict(cpu=platform.processor(), ram=None),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="trial.py",
        ),
        artifacts=dict(hashes={f.name: a.digest(f) for f in sorted(out.iterdir())}),
    )
    with (out / "manifest.json").open("x", encoding="utf8") as file:
        json.dump(manifest, file, indent=2)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else None)
