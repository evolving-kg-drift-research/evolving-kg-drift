"""Cross-check all preregistered summaries and report exploratory diagnostics."""

from __future__ import annotations

import csv
import json
import math

import numpy as np
from rebuild import GROUPS, METHODS, HERE, OUT, ROOT, SRC, check, read, sha, hash_json


def csvrows(name: str) -> list[dict]:
    with (SRC / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def match(row: dict, **fields: object) -> None:
    for k, v in fields.items():
        ok = (
            row[k] == ""
            if v is None
            else (
                row[k] == v
                if isinstance(v, str)
                else abs(float(row[k]) - float(v)) < 1e-10
            )
        )
        check(ok, f"{k} expected {v}, stored {row[k]}")


def primary(means: np.ndarray, hits: np.ndarray, sizes: np.ndarray) -> dict:
    # Use rates explicitly; the locked code uses counts before RMS standardization.
    rates = hits[:, :, :, 3, :] / sizes[:, None, None, :]
    vals = np.concatenate([means, rates], axis=-1)
    dif = vals - vals.mean(axis=2, keepdims=True)
    rms = np.sqrt(np.mean(dif**2, axis=(1, 2), keepdims=True))
    check((rms > 0).all(), "zero scale")
    z = (dif / rms).mean(axis=3) * 7 / 6
    actual = z[:, :, 6].mean(axis=1)
    votes = dif.copy()
    counts = hits[:, :, :, 3, :]
    votes[:, :, :, 3:] = 7 * counts - counts.sum(axis=2, keepdims=True)

    def agree(x: np.ndarray) -> np.ndarray:
        return np.count_nonzero(x[:, 0::2] * x[:, 1::2] > 0, axis=(1, 2))

    obs = int(agree(votes[:, :, 6].sum(1)[None])[0])
    rng = np.random.default_rng(4820261220)
    lower = np.ones(8, int)
    upper = np.ones(8, int)
    extreme = 0
    for _ in range(500):
        sel = (
            np.arange(8)[None, :, None],
            np.arange(48),
            rng.integers(7, size=(100, 8, 48)),
        )
        boot = z[sel].mean(axis=2)
        lower += (boot <= actual + 1e-14).sum(0)
        upper += (boot >= actual - 1e-14).sum(0)
        extreme += int(np.count_nonzero(agree(votes[sel].sum(axis=2)) >= obs))
    lo, hi = lower / 50001, upper / 50001
    rows = csvrows("primary")
    check(len(rows) == 4, "primary count")
    for i, row in enumerate(rows):
        j = 2 * i
        adj = min(1.0, 8 * min(max(lo[j : j + 2]), max(hi[j : j + 2])))
        match(
            row,
            snapshot=GROUPS[j][0],
            family=GROUPS[j][1],
            A=actual[j],
            B=actual[j + 1],
            adjusted=adj,
            lower_A=lo[j],
            lower_B=lo[j + 1],
            upper_A=hi[j],
            upper_B=hi[j + 1],
            status="REPLICATED" if adj <= 0.05 else "NOT_ESTABLISHED",
        )
    match(csvrows("agreement")[0], agree=obs, extreme=extreme, p=(1 + extreme) / 50001)
    return dict(
        agreement=obs,
        extreme=extreme,
        replicas=actual.tolist(),
        p=[float(row["adjusted"]) for row in rows],
    )


def table(rows: list[dict], effects: bool) -> dict:
    keys = ["snapshot", "family", "replica", "method", "bucket"] + (
        ["contrast"] if effects else []
    )
    lookup = {tuple(x[k] for k in keys): x for x in rows}
    check(len(lookup) == len(rows) == (480 if effects else 120), "table inventory")
    return lookup


def main() -> None:
    cells = table(csvrows("cells"), False)
    effects = table(csvrows("effects"), True)
    f = np.load(HERE / "reconstructed.npz", allow_pickle=False)
    means, hits = f["means"], f["hits"]
    geo = f["geometry"]
    crit = 2.01174051
    sizes = []
    diagnostics = []
    checked = []
    for g, grp in enumerate(GROUPS):
        d = f["degree" + str(g)]
        b = np.searchsorted([3, 6], d, side="right")
        size = np.bincount(b)
        sizes.append(size)
        y = hits[g] / size
        for h, m in enumerate(METHODS):
            for k in range(3):
                key = (*grp, m, str(k))
                allrates = y[:, :, h, k]
                vals = allrates[:, 6]
                nominal = int(48 * size[k])
                count = int(hits[g, :, 6, h, k].sum())
                p = count / nominal
                sd = vals.std(ddof=1)
                neff = left = right = None
                status = "INCONCLUSIVE"
                if sd > 1e-12:
                    neff = min(float(nominal), 48 * p * (1 - p) / (sd * sd))
                    left, right = sorted(
                        np.roots(
                            [neff + crit**2, -2 * neff * p - crit**2, neff * p * p]
                        )
                    )
                    if left >= 0.02 and right <= 0.09:
                        status = "INSIDE"
                    if left > 0.09 or right < 0.02:
                        status = "CLEAR_FAIL"
                match(
                    cells[key],
                    hits=count,
                    n=nominal,
                    rate=p,
                    lo=left,
                    hi=right,
                    status=status,
                )
                diff = allrates - y[:, :, 0, k]
                for name, x in (
                    ("rotated", allrates.mean(1)),
                    ("position", allrates[:, 6] - allrates[:, :6].mean(1)),
                    ("vs_B1", diff.mean(1)),
                    ("interaction", diff[:, 6] - diff[:, :6].mean(1)),
                ):
                    half = crit * math.sqrt(np.var(x, ddof=1) / 48)
                    match(
                        effects[(*key, name)],
                        estimate=x.mean(),
                        lo=x.mean() - half if half > 1e-12 else None,
                        hi=x.mean() + half if half > 1e-12 else None,
                    )
                checked.append(
                    dict(
                        snapshot=grp[0],
                        family=grp[1],
                        replica=grp[2],
                        method=m,
                        bucket=k,
                        ids=int(size[k]),
                        n=nominal,
                        hits=count,
                        p=p,
                        lo=left,
                        hi=right,
                        status=status,
                        neff=neff,
                        point_in=bool(0.02 <= p <= 0.09),
                        blocks_nonzero=int(np.count_nonzero(vals)),
                        max_block_share=float(vals.max() / vals.sum())
                        if count
                        else None,
                        rotated=float(allrates.mean()),
                    )
                )
        diag = f["diag" + str(g)]
        eb = f["eb" + str(g)]
        for k in range(3):
            a = eb[:, 6, :][:, b == k]
            check(np.array_equal(a.sum(1), hits[g, :, 6, 3, k]), "per ID flags")
            row = diag[:, 6, k]
            flags = a.sum(1)
            counts = a.sum(0)
            v = diag[:, 6, :, 1]
            diagnostics.append(
                dict(
                    snapshot=grp[0],
                    family=grp[1],
                    replica=grp[2],
                    bucket=k,
                    ids=int(size[k]),
                    ids_flagged=int(np.count_nonzero(counts)),
                    blocks_flagged=int(np.count_nonzero(flags)),
                    top_block_hits=int(flags.max()),
                    top_id_hits=int(counts.max()),
                    flags=int(flags.sum()),
                    loo_tail=float(row[:, 0].mean()),
                    within_log_var=float(row[:, 1].mean()),
                    variance_ratio=float((v[:, k] / v[:, 0]).mean()),
                    q95_ratio_median=float(np.median(row[:, 2])),
                    q95_ratio_above1=int((row[:, 2] > 1).sum()),
                    weight_mean=float(row[:, 3].mean()),
                    zero_weights=int((row[:, 3] == 0).sum()),
                    median_log_margin=float(np.median(row[:, 4])),
                    eb_critical=float(row[:, 5].mean()),
                    block_rate_sd=float(a.mean(1).std(ddof=1)),
                    eb_rotated=float(eb[:, :, b == k].mean()),
                    common_shock=float(np.corrcoef(y[:, 6, 3, k], y[:, 6, 3, 0])[0, 1]),
                )
            )
    pr = primary(means, hits, np.array(sizes))
    with np.load(SRC / "observations.npz", allow_pickle=False) as z:
        check(
            np.array_equal(hits, z["hits"])
            and np.allclose(means, z["means"], rtol=0, atol=1e-12),
            "observations",
        )
    print(pr, geo.min(0), geo.max(0))
    for name, records in [("cells_rechecked", checked), ("mechanisms", diagnostics)]:
        with (HERE / (name + ".csv")).open("x", encoding="utf-8", newline="") as fp:
            writer = csv.DictWriter(fp, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    report = dict(
        primary=pr,
        tables=dict(cells=120, contrasts=480, hits=hits.size, means=means.size),
        folds=len(geo),
        min_rank=float(geo[:, 0].min()),
        max_orth=float(geo[:, 1].max()),
        max_holdout=float(geo[:, 2].max()),
        max_gap=float(geo[:, 3].max()),
        sizes=sizes[0].tolist() + sizes[-1].tolist(),
    )
    with (HERE / "verified.json").open("x") as fp:
        json.dump(report, fp, indent=2)
    from gpu5 import a
    import platform

    commit, dirty = a.get_git_info()
    m = read(OUT / "manifest.json")
    source = {
        str(path.relative_to(ROOT)): sha(path)
        for path in (
            HERE / "rebuild.py",
            HERE / "audit.py",
            ROOT / "research_notes/M2-GPU12-20261220/gpu73.py",
            ROOT / "research_notes/M2-GPU9-20261220/lab9.py",
        )
    }
    manifest = dict(
        experiment_id="ROLE48-GPU-Fresh-deep-review",
        protocol_version=m["protocol_version"],
        git=dict(commit=commit, dirty_state=dirty),
        inputs={
            **m["inputs"],
            "training_manifest": sha(OUT / "manifest.json"),
            "analysis_manifest": sha(SRC / "manifest.json"),
            "audit_source": source,
            "audit_hash": hash_json(source),
        },
        seed=4820261220,
        training_seeds=[13, 37, 101],
        environment=dict(
            python=platform.python_version(),
            os=platform.platform(),
            numpy=np.__version__,
        ),
        hardware=dict(cpu=platform.processor(), ram="16 GB"),
        access=dict(
            state="dev",
            timestamp=a.utc_now_iso(),
            actor_or_runner="rebuild.py and audit.py",
        ),
        artifacts=dict(
            hashes={
                name: sha(HERE / name)
                for name in (
                    "cells_rechecked.csv",
                    "mechanisms.csv",
                    "verified.json",
                    "reconstructed.npz",
                )
            }
        ),
    )
    with (HERE / "manifest.json").open("x") as fp:
        json.dump(manifest, fp, indent=2)


if __name__ == "__main__":
    main()
