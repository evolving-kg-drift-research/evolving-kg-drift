"""Independent checks of split, invariance, graph accounting, P4, exports and bootstrap."""

from __future__ import annotations

import csv
import hashlib
import math
from pathlib import Path

import numpy as np
from core import (
    FAMILIES,
    LABELS,
    ci,
    design,
    fit,
    graph,
    partition,
    ratio,
    replay_data,
    weights,
)
from locks import DATA, OUT, SEED, B, E, R, put, read
from scipy.stats import spearmanr


def fixtures() -> None:
    from core import blocks
    from pairs import block_pearson

    values = np.random.default_rng(SEED).normal(size=(16, 3)) + np.arange(16)[:, None]
    boot = block_pearson(values, np.array([0]), np.array([1]), [np.ones(1)])
    for b, mult in enumerate(blocks()):
        picked = np.repeat(values[:, :2], mult, axis=0)
        assert abs(np.corrcoef(picked.T)[0, 1] - boot[b, 0]) < 1e-12
    for n, count, valid in [
        (9, B, False),
        (10, 3686, False),
        (10, 3687, True),
        (10, B, True),
    ]:
        x = np.ones(B)
        x[count:] = np.nan
        out = ci(x, n)
        assert (out["ci95"] is not None) == valid and out["n_undefined"] == B - count
    assert ci(ratio(np.ones(B), np.zeros(B)), 20)["n_defined"] == 0
    w = weights(19)
    assert np.array_equal(w, weights(19))
    assert np.array_equal(
        w[0],
        np.bincount(np.random.default_rng(SEED).integers(19, size=19), minlength=19),
    )
    n = 76
    adj = [set(range(1, n))] + [{0} for _ in range(n - 1)]
    token = np.array([hashlib.sha256(str(i).encode()).hexdigest() for i in range(n)])
    g = dict(
        adj=adj,
        d=np.array([n - 1] + [1] * (n - 1)),
        token=token,
        h=np.zeros(n - 1, int),
        t=np.arange(1, n),
    )
    labels, meta = partition(g, np.ones(n, bool))
    assert np.array_equal(labels, partition(g, np.ones(n, bool))[0])
    assert set(np.where(labels == 0)[0]) == {
        0,
        *sorted(range(1, n), key=token.__getitem__)[:49],
    }
    assert meta["K"] == 27 and abs(meta["cut"] - 26 / 75) < 1e-15


def leakage(g: dict) -> None:
    b, role = g["bucket"], g["role"]
    independent = [
        0 if v < 128 else 1 if v < 192 else 2
        for v in [hashlib.sha256(x.encode()).digest()[0] for x in g["ids"]]
    ]
    assert np.array_equal(independent, role)
    x = design(g, "DNR")
    z = g["z"][:, 1, 0].copy()
    p, c, a = fit(x, z, role, b)
    clean = z.copy()
    clean[12:] += 999
    clean[:, role == 2] -= 99
    clean[:8, role != 0] += 88
    clean[8:12, role != 1] -= 55
    p1, c1, a1 = fit(x, clean, role, b)
    assert np.array_equal(p, p1) and np.array_equal(c, c1)
    for key in a:
        assert np.array_equal(a[key], a1[key])
    x[role != 0] += 3
    _, _, a2 = fit(x, clean, role, b)
    assert all(np.array_equal(a[key], a2[key]) for key in a)
    clean[8:12, role == 1] += 2
    p2, c2, _ = fit(design(g, "DNR"), clean, role, b)
    assert np.array_equal(p, p2)
    np.testing.assert_allclose(
        c2 - c, np.tile([2.0, 0.0, 0.0], (3, 1)), atol=1e-12, rtol=0
    )
    for k in range(3):
        ix = (role == 1) & (b == k)
        v = np.sort((z[8:12, ix] - p[ix]).ravel())
        assert ix.sum() >= 100 and v[math.ceil(0.95 * (len(v) + 1)) - 1] == c[k, 0]


def compare_clusters(
    g: dict, mask: np.ndarray, expected: np.ndarray, meta: dict
) -> None:
    degree = np.bincount(np.r_[g["h"], g["t"]])
    digest = [hashlib.sha256(x.encode()).digest() for x in g["ids"]]
    labels = np.full(len(mask), -1)
    sizes = []
    for i in sorted(
        np.flatnonzero(mask), key=lambda j: (degree[j], digest[j]), reverse=True
    ):
        if labels[i] >= 0:
            continue
        labels[i] = len(sizes)
        take = [
            j
            for j in sorted(g["adj"][i], key=digest.__getitem__)
            if mask[j] and labels[j] == -1
        ][:49]
        labels[take] = len(sizes)
        sizes.append(len(take) + 1)
    assert np.array_equal(labels[mask], expected)
    assert (
        meta["K"] == len(sizes)
        and abs(meta["K_eff"] - sum(sizes) ** 2 / sum(x * x for x in sizes)) < 1e-10
    )
    m = mask[g["h"]] & mask[g["t"]]
    assert (labels[g["h"][m]] != labels[g["t"][m]]).mean() == meta["cut"]


def check_ci(obj: dict) -> int:
    if not isinstance(obj, dict):
        return 0
    if "ego" in obj:
        rec = obj["ego"]
        assert rec["n_defined"] + rec["n_undefined"] == B
        valid = rec["support"] >= 10 and rec["n_defined"] / B >= 0.90
        assert valid == (rec["ci95"] is not None) == (rec["flag"] is None)
        assert valid or rec["flag"] == "UNSTABLE_CLUSTER_SUPPORT"
        return 1
    return sum(map(check_ci, obj.values()))


def dataset(ds: str) -> dict:
    g = graph(ds)
    leakage(g)
    scores = read(OUT / f"{ds}_scores.json")
    pairs = read(OUT / f"{ds}_pairs_v2.json")
    rel = read(OUT / f"{ds}_relations.json")
    ref = read(R / "p4_bucket.json")["results"][ds]
    rep = replay_data(ds)
    test = g["role"] == 2
    compare_clusters(g, test, scores["labels"], scores["cluster"])
    z = g["z"]
    with np.load(OUT / f"{ds}_pairs.npz") as pack:
        compare_clusters(g, g["d"] > 0, pack["cluster"], pairs["cluster"])
        i, j, k = pack["pairs"].T
        assert len(np.unique(i.astype(np.int64) * len(test) + j)) == len(i)
        assert (i < j).all() and (k >= 7).sum() == ((k >= 4) & (k < 7)).sum() == 50000
        for a, b, c in zip(i[::97], j[::97], k[::97], strict=True):
            assert (b in g["adj"][a]) == (c < 4)
            if c >= 4:
                assert (not g["adj"][a].isdisjoint(g["adj"][b])) == (c < 7)
        for t, fam in enumerate(FAMILIES):
            actual = pack[fam]
            for arm in ("D", "DNR"):
                p = fit(design(g, arm), z[:, t, 0], g["role"], g["bucket"])[0]
                dev = z[:, t, 0] - p
                dev -= dev.mean(axis=0)
                cov = np.einsum("ij,ij->j", dev[:, i], dev[:, j]) / 15
                sd = dev.std(axis=0, ddof=1)
                np.testing.assert_allclose(cov, actual[:, 2], atol=1e-12, rtol=0)
                np.testing.assert_allclose(
                    cov / (sd[i] * sd[j]), actual[:, 0], atol=1e-12, rtol=0
                )
                assert (
                    abs(spearmanr(dev[:, i[0]], dev[:, j[0]]).statistic - actual[0, 1])
                    < 1e-12
                )
    with (OUT / f"{ds}_entities.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
        assert [r["id"] for r in rows] == g["ids"]
        assert (
            sum(int(r["is_6plus_one"]) for r in rows)
            == rel["channels"]["random"]["groups"]["6+/one"]["n"]
        )
    with (OUT / f"{ds}_ranks.csv").open(encoding="utf-8") as file:
        ranks = list(csv.DictReader(file))
    differences = []
    for fam, data in scores["families"].items():
        for arm, rec in data.items():
            for scope, cell in rec["cells"].items():
                orig = ref[fam + "/" + arm]["groups"][scope]
                for metric in ("auroc", "fpr", "sensitivity", "pinball"):
                    x = cell["margin_add"][metric]
                    for key in ("value", "diff_D", "per_block", "loo"):
                        a, b = [
                            np.asarray(q[key], dtype=float) for q in [x, orig[metric]]
                        ]
                        np.testing.assert_allclose(
                            a, b, atol=1e-12, rtol=0, equal_nan=True
                        )
                        differences.extend(np.atleast_1d(abs(a - b)).tolist())
                for score, record in cell.items():
                    subset = [
                        r
                        for r in ranks
                        if (r["family"], r["arm"], r["scope"], r["score"])
                        == (fam, arm, scope, score)
                    ]
                    assert len(subset) == record["positives"]
                    wins = sum(
                        1 + int(r["negative_n"]) - float(r["rank_from_top"])
                        for r in subset
                    )
                    assert (
                        abs(
                            wins / sum(int(r["negative_n"]) for r in subset)
                            - record["auroc"]["value"]
                        )
                        < 1e-12
                    )
                    if scope != "all" and score != "raw":
                        assert (
                            abs(
                                record["auroc"]["value"]
                                - cell["resid"]["auroc"]["value"]
                            )
                            < 1e-12
                        )
    assert rep["shift"].shape == (16, 5, 3, 5, len(g["rel"]))
    assert np.isfinite(rep["shift"]).all() and np.isfinite(rep["gram"]).all()
    return dict(
        max_abs_p4=np.nanmax(differences),
        p4_numeric_fields=np.isfinite(differences).sum(),
        rank_rows=len(ranks),
        pairs=len(i),
        cluster_checks=sum(map(check_ci, [scores, pairs, rel])),
    )


def exports() -> None:
    from summary import load

    with (OUT / "summary.csv").open(encoding="utf-8") as f:
        sheet = list(csv.DictReader(f))
    rebuilt = [row for ds in DATA for row in load(ds)]
    assert len(sheet) == len(rebuilt) == 24
    for line, expected in zip(sheet, rebuilt, strict=True):
        assert {
            key: str(v) if v is not None else "" for key, v in expected.items()
        } == line
    with (OUT / "power.csv").open(encoding="utf-8") as f:
        csv_rows = list(csv.DictReader(f))
    table = read(OUT / "power.json")["table"]
    assert len(table) == len(csv_rows) == 24
    for row, export in zip(table, csv_rows, strict=True):
        assert {k: str(v) if v is not None else "" for k, v in row.items()} == export
        assert row["bucket"] in ("all", *LABELS)
        assert row["n_pos"] == sum(
            read(OUT / "power.json")["cells"][
                "/".join((row["dataset"], row["family"], row["bucket"]))
            ]["positive_counts"]
        )
        assert row["n_pos"] < 20 and 0 < row["power_mc_05"] < 1
        assert abs(row["mde_independent"] / row["mde_paired"] - np.sqrt(5)) < 1e-9
    assert (Path(E) / "e3/manifest.json").is_file()


if __name__ == "__main__":
    fixtures()
    results = {name: dataset(name) for name in DATA}
    exports()
    print(results)
    put(
        "checks.json",
        dict(
            status="PASS",
            datasets=results,
            fixtures="PASS",
            power_csv="PASS",
            fit_cal_invariance="PASS",
        ),
    )
