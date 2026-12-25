"""Block-paired P4 accounting with positive-cluster ownership of concordance pairs."""

from __future__ import annotations

import csv
import itertools

import numpy as np
from core import (
    ARMS,
    LABELS,
    Array,
    design,
    dual,
    fit,
    graph,
    partition,
    ratio,
    replay_data,
    weights,
)
from locks import DATA, OUT, R, put, read

RESAMPLE = np.array(list(itertools.product(range(4), repeat=4)))
METRICS = ("fpr", "sensitivity", "auroc", "pinball")
SCALES = ("raw", "resid", "margin_add", "margin_std", "mad")


def groups(g: dict) -> dict:
    d, n, m, u = [g[v] for v in ("d", "nr", "md", "u")]
    masks = {"all": d > 0, "one": n == 1, "multi": n >= 2}
    for b, name in enumerate(LABELS):
        mask = g["bucket"] == b
        masks[name] = mask
        for tag, sub in [
            ("one", n == 1),
            ("multi", n >= 2),
            ("repeat", d > u),
            ("no_repeat", d == u),
            ("m<=10", m <= 10),
            ("10<m<=100", (m > 10) & (m <= 100)),
            ("m>100", m > 100),
        ]:
            masks[name + "/" + tag] = mask & sub
    return masks


def scale(y: Array, p: Array, cal: Array, b: Array) -> dict:
    q, iqr, mad = cal[b].T
    add = y - (p + q)
    return dict(raw=y, resid=y - p, margin_add=add, margin_std=add / iqr, mad=add / mad)


def counts(x: Array, y: Array, target: Array) -> tuple:
    n = x.shape[1]
    wins = np.zeros_like(x)
    for i in range(4):
        neg = np.sort(x[i])
        pos = y[i, target[i]]
        wins[i, target[i]] = (
            np.searchsorted(neg, pos, "left") + np.searchsorted(neg, pos, "right")
        ) / 2
    c = np.stack(
        [
            x > 0,
            np.ones_like(x),
            (y > 0) & target,
            target,
            wins,
            target * n,
            np.maximum(0.95 * x, -0.05 * x),
            np.ones_like(x),
        ],
        axis=2,
    )
    return c, wins


def ratios(x: Array) -> Array:
    return ratio(x[..., ::2], x[..., 1::2])


def clean(x: Array) -> list:
    return [float(v) if np.isfinite(v) else None for v in x]


def evaluate(c: Array, cl: Array, w: Array, baseline: tuple | None) -> tuple:
    arr = c.transpose(0, 2, 1).copy().sum(axis=2)
    sums = arr.sum(axis=0)
    point = ratios(sums)
    per = ratios(arr)
    loo = ratios(sums - arr)
    boot = ratios(arr[RESAMPLE].sum(axis=1))
    agg = np.zeros((w.shape[1], 8))
    np.add.at(agg, cl, c.sum(axis=0))
    support = int((agg[:, 3] > 0).sum())
    ego = ratios(w @ agg)
    pack = (point, per, loo, boot, ego)
    dp, dper, dloo, db, de = [
        u - v for u, v in zip(pack, baseline or pack, strict=True)
    ]
    out = dict(
        block_counts=arr,
        positives=int(sums[3]),
        negatives=int(sums[1]),
        positive_clusters=support,
        small_pos=bool(sums[3] < 20),
    )
    for j, name in enumerate(METRICS):
        # The positive support guard is also applied to FPR and loss for the P4 cell.
        out[name] = dict(
            value=point[j],
            per_block=clean(per[:, j]),
            loo=clean(loo[:, j]),
            diff_D=dp[j],
            diff_per_block=clean(dper[:, j]),
            diff_loo=clean(dloo[:, j]),
            uncertainty=dual(boot[:, j], ego[:, j], support),
            diff_uncertainty=dual(db[:, j], de[:, j], support),
        )
    return out, pack


def run(ds: str) -> None:
    g = graph(ds)
    ref = read(R / "p4_bucket.json")["results"][ds]
    rep = replay_data(ds)
    test = g["role"] == 2
    labels, meta = partition(g, test)
    w = weights(meta["K"]).astype(float)
    result = dict(
        cluster=meta, eval_ids=np.flatnonzero(test), labels=labels[test], families={}
    )
    trace = []
    for t, family in enumerate(("random", "degree")):
        z = g["z"][:, t + 1, 0]
        targets = rep["targets"][12:, t]
        iv = rep["iv"][12:, t]
        out = {}
        baseline = {}
        rank = {}
        for arm in ARMS:
            p, cal, params = fit(design(g, arm), z, g["role"], g["bucket"])
            key = family + "/" + arm
            reference = ref[key]
            np.testing.assert_allclose(
                cal[:, 0],
                [reference["fit"]["buckets"][b]["offset"] for b in LABELS],
                atol=1e-12,
                rtol=0,
            )
            neg = scale(z[12:], p, cal, g["bucket"])
            pos = scale(iv, p, cal, g["bucket"])
            cells = {}
            for name, mask in groups(g).items():
                keep = mask & test
                target = targets[:, keep]
                cell = {}
                for score in SCALES if name in ("all", *LABELS) else ("margin_add",):
                    x, y = neg[score][:, keep], pos[score][:, keep]
                    c, wins = counts(x, y, target)
                    if score == "margin_add":
                        np.testing.assert_allclose(
                            c.transpose(0, 2, 1).copy().sum(axis=2),
                            reference["groups"][name]["block_counts"],
                            rtol=0,
                            atol=1e-12,
                            err_msg=f"{ds} {key} {name}",
                        )
                    if name not in ("all", *LABELS):
                        continue
                    row, pack = evaluate(
                        c, labels[keep], w, baseline.get((name, score))
                    )
                    if arm == "D":
                        baseline[name, score] = pack
                        rank[name, score] = wins
                    if score in ("margin_add", "margin_std", "mad") and name != "all":
                        assert (
                            abs(row["auroc"]["value"] - cell["resid"]["auroc"]["value"])
                            <= 1e-12
                        )
                    if score == "margin_add":
                        for k in METRICS:
                            assert (
                                abs(
                                    row[k]["value"]
                                    - reference["groups"][name][k]["value"]
                                )
                                <= 1e-12
                            )
                    for b, j in zip(*np.where(target), strict=True):
                        i = np.flatnonzero(keep)[j]
                        trace.append(
                            dict(
                                family=family,
                                arm=arm,
                                score=score,
                                scope=name,
                                block=12 + b,
                                entity=g["ids"][i],
                                bucket=LABELS[g["bucket"][i]],
                                degree=g["d"][i],
                                delta_iv=iv[b, i],
                                delta_neg=z[12 + b, i],
                                prediction=p[i],
                                offset=cal[g["bucket"][i], 0],
                                score_pos=y[b, j],
                                negative_n=len(x[b]),
                                rank_from_top=1 + len(x[b]) - wins[b, j],
                                rank_loss_vs_D=rank[name, score][b, j] - wins[b, j],
                            )
                        )
                    if score != "margin_add":
                        row = {
                            k: v
                            for k, v in row.items()
                            if k
                            not in ["fpr", "sensitivity", "pinball", "block_counts"]
                        }
                    cell[score] = row
                if cell:
                    cells[name] = cell
            out[arm] = dict(parameters=params, cal=cal, cells=cells)
        result["families"][family] = out
    put(ds + "_scores.json", result)
    with (OUT / f"{ds}_ranks.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(trace[0]))
        writer.writeheader()
        writer.writerows(trace)
    print(ds, "P4 PASS", flush=True)


if __name__ == "__main__":
    for ds in DATA:
        run(ds)
