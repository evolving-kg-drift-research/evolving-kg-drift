"""Post-screen diagnostic of position effects. No candidate training or selection."""

from __future__ import annotations
import csv
import json
import platform
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
import numpy as np
from source import HERE, a, extract, inputs, raw_for, require

PREV = Path("reports/figures_c/b22_dev_v1")
CODE = Path("research_notes/M2-B5-20261213/measurement")


def tails(scores: np.ndarray) -> tuple[float, float]:
    """Conditional exact lower and upper tail including ties, last column observed."""
    require(
        scores.ndim == 2
        and scores.shape[1] == 7
        and len(scores) <= 16
        and scores.dtype.kind == "i",
        "scores",
    )
    mass = np.array([1], dtype=np.int64)
    for row in scores:
        mass = np.convolve(mass, np.bincount(row))
    total = 7 ** len(scores)
    require(mass.sum() == total, "probability")
    obs = scores[:, -1].sum()
    return float(mass[: obs + 1].sum() / total), float(mass[obs:].sum() / total)


def test() -> None:
    x = np.array([[1, 2, 2, 3, 1, 4, 1], [2, 0, 0, 0, 0, 0, 0]])
    sums = [sum(v) for v in product(*x)]
    require(tails(x) == (sums.count(1) / 49, 1.0), "ties")
    require(tails(np.zeros((16, 7), dtype=int)) == (1.0, 1.0), "constant")
    require(tails(np.tile(np.arange(7), (16, 1))) == (1.0, 1 / 7**16), "endpoint")


def concordance(records: list[dict], rows: list[dict]) -> dict:
    # Keep the same position for every metric and bucket in a given block.
    n_trials = 50000
    rng = np.random.default_rng(202612201)
    hist: Counter[int] = Counter()
    observed = sum(bool(row["A"] * row["B"] > 0) for row in rows)
    groups = sorted({row["group"] for row in records})
    require(len(groups) == 8, "groups")
    values = np.zeros((8, 16, 7, 6))
    for row in records:
        idx = groups.index(row["group"])
        col = row["bucket"] + 3 * (row["metric"] == "EB")
        field = "score" if col >= 3 else "value"
        values[idx, row["block"], :, col] = [row[f"{field}{j}"] for j in range(7)]
    centered = 7 * values - values.sum(2, keepdims=True)
    actual = centered[:, :, 6].sum(1)
    require(
        int((actual[::2] * actual[1::2] > 0).sum()) == observed, "same observed signs"
    )
    for _ in range(n_trials // 500):
        labels = rng.integers(0, 7, (500, 8, 16))
        sums = centered[np.arange(8)[None, :, None], np.arange(16), labels].sum(2)
        hist.update(map(int, (sums[:, ::2] * sums[:, 1::2] > 0).sum((1, 2))))
    extreme = sum(count for hits, count in hist.items() if hits >= observed)
    return dict(
        trials=n_trials,
        seed=202612201,
        observed=observed,
        extreme=extreme,
        p=(1 + extreme) / (1 + n_trials),
        histogram=dict(sorted(hist.items())),
    )


def main(out: Path, cache: Path | None) -> None:
    test()
    require(not out.exists(), "fresh output")
    files = inputs()
    meta = json.loads((PREV / "manifest.json").read_bytes())
    digest = a.digest
    blocks = PREV / "blocks.csv"
    require(digest(blocks) == meta["artifacts"]["hashes"][blocks.name], "blocks")
    if cache is not None:
        require(digest(cache) == meta["inputs"]["cache_sha256"], "cache")
        data = np.load(cache, allow_pickle=False)
    else:
        data = extract()
    counts = {}
    for row in csv.DictReader(blocks.read_text().splitlines()):
        if row["method"] == "EB" and row["metric"].startswith("cal/"):
            key = (
                row["group"],
                int(row["block"]),
                int(row["metric"][-1]),
                int(row["held"]),
            )
            require(key not in counts, "duplicate")
            counts[key] = int(row["hits"]), int(row["n"])
    require(len(counts) == 2688, "size")
    seen = set()
    rows = []
    records = []
    fallback = 0
    for t, f in product(("T01", "T02"), ("random", "degree")):
        samples = {}
        for rep in "AB":
            g = f"{t}/{f}/{rep}"
            batch = []
            for i in range(16):
                key = g.replace("/", "_") + f"_{i}"
                raw = raw_for(key, files)
                info = json.loads(raw["meta"].item())
                require(info["key"] == [t, f, rep, i], key)
                for j in range(7):
                    parts = [
                        "B1-DEV-screen-1",
                        t,
                        f,
                        rep,
                        i,
                        "eval" if j == 6 else "cal",
                        j,
                    ]
                    h = a.sha256(
                        json.dumps(parts, separators=(",", ":")).encode()
                    ).hexdigest()
                    arms = ["base", "growth"] + (["positive"] if j == 6 else [])
                    require(
                        h not in seen
                        and all(info["domains"][f"{j}_{arm}"] == h for arm in arms),
                        key,
                    )
                    seen.add(h)
                    fallback += int(info["fallback"][j])
                v = data[key]
                require(
                    np.isfinite(v).all()
                    and np.allclose(v[7], raw["growth"][:, 0], atol=1e-12, rtol=0),
                    key,
                )
                batch.append(v)
            arr = np.stack(batch)
            require(bool((arr[:, 0] == arr[0, 0]).all()), g)
            b = np.digitize(arr[0, 0], [3, 6])
            for k in range(3):
                n = int((b == k).sum())
                mean = arr[:, 1:8, :][:, :, b == k].mean(2)
                hits = np.array(
                    [[counts[g, i, k, j][0] for j in range(7)] for i in range(16)]
                )
                require(
                    all(
                        counts[g, i, k, j][1] == n for i in range(16) for j in range(7)
                    ),
                    g,
                )
                ranks = (mean[:, :, None] > mean[:, None, :]).sum(2)
                require(
                    bool((np.sort(ranks, axis=1) == np.arange(7)).all()), "tied means"
                )
                for label, values, scores in (
                    ("delta", mean, ranks),
                    ("EB", hits / n, hits),
                ):
                    lo, hi = tails(scores)
                    diff = values[:, 6] - values[:, :6].mean(1)
                    samples[k, label, rep] = (lo, hi, diff.mean())
                    for i in range(16):
                        records.append(
                            dict(
                                group=g,
                                bucket=k,
                                metric=label,
                                block=i,
                                n=n,
                                **{f"score{j}": scores[i, j] for j in range(7)},
                                **{f"value{j}": values[i, j] for j in range(7)},
                                diff=diff[i],
                            )
                        )
        for k, label in product(range(3), ("delta", "EB")):
            la, ha, da = samples[k, label, "A"]
            lb, hb, db = samples[k, label, "B"]
            p = min(1.0, 2 * min(max(la, lb), max(ha, hb)))
            rows.append(
                dict(
                    snapshot=t,
                    family=f,
                    bucket=k,
                    metric=label,
                    A=da,
                    B=db,
                    lower_A=la,
                    upper_A=ha,
                    lower_B=lb,
                    upper_B=hb,
                    concordant_p=p,
                    adjusted=min(1.0, 24 * p),
                )
            )
    require(len(seen) == 896, "domains")
    joint = concordance(records, rows)
    a.save(out, dict(replicas=rows, scores=records))
    (out / "joint.json").write_text(json.dumps(joint, indent=2), encoding="utf8")
    src = [
        Path(__file__),
        HERE / "source.py",
        Path(a.__file__),
        blocks,
        PREV / "manifest.json",
        *files.values(),
        CODE / "b1_contract.py",
        CODE / "run_a1_screening.py",
        CODE / "run_b1.py",
    ]
    paths = {p.resolve().relative_to(Path.cwd()).as_posix(): digest(p) for p in src}
    config = dict(
        mode="posthoc diagnostic",
        domains=len(seen),
        fallback=fallback,
        metrics=["delta rank", "EB hits"],
        tests=24,
        permutation_seed=joint["seed"],
        permutations=joint["trials"],
    )

    def sha(x: dict) -> str:
        return a.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()

    meta.update(
        seed=joint["seed"],
        experiment_id=out.name,
        config=config,
        environment=dict(
            os=platform.platform(),
            python=platform.python_version(),
            numpy=np.__version__,
        ),
        git=dict(
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--short"])),
        ),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="role_audit.py",
        ),
        artifacts=dict(hashes={f.name: digest(f) for f in sorted(out.iterdir())}),
    )
    meta["inputs"].update(
        files=paths,
        data_hash=sha(paths),
        config_hash=sha(config),
        cache_sha256=digest(cache) if cache else None,
    )
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    print(config)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
