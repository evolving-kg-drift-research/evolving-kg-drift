"""Relation propagation on fixed G0 profiles and negative-only H1 diagnostics."""

from __future__ import annotations

import csv

import numpy as np
from core import (
    FAMILIES,
    LABELS,
    Array,
    blocks,
    design,
    dual,
    fit,
    graph,
    partition,
    replay_data,
    weights,
)
from locks import DATA, OUT, A, B, put, read
from scipy.stats import rankdata


def summary(x: Array) -> dict:
    return dict(mean=x.mean(), sd=x.std(), q=np.quantile(x, [0, 0.25, 0.5, 0.75, 1]))


def association(x: Array, y: Array) -> dict:
    if np.ptp(x) <= 1e-12 or np.ptp(y) <= 1e-12:
        return dict(pearson=None, spearman=None, slope=None, reason="constant_at_1e-12")
    dx = x - x.mean()
    return dict(
        pearson=np.corrcoef(x, y)[0, 1],
        spearman=np.corrcoef(rankdata(x), rankdata(y))[0, 1],
        slope=(dx @ (y - y.mean())) / (dx @ dx),
    )


def spearman_ci(x: Array, y: Array, cl: Array, w: Array) -> dict:
    # Re-rank under each resample, including ties and replication.
    n = len(cl)
    code = [np.unique(z, return_inverse=True)[1].ravel() for z in (x, y)]

    def estimate(matrix: Array, index: Array) -> Array:
        values = np.empty(B)
        for lo in range(0, B, 64):
            freq = matrix[lo : lo + 64, index].astype(float)
            ranks = []
            for inv in code:
                mass = np.array(
                    [np.bincount(inv, v, minlength=int(inv.max() + 1)) for v in freq]
                )
                centered = (
                    mass.cumsum(axis=1)
                    - 0.5 * mass
                    - 0.5 * mass.sum(axis=1, keepdims=True)
                )
                ranks.append(centered[:, inv])
            a, b = ranks
            den = np.sqrt((freq * a * a).sum(axis=1) * (freq * b * b).sum(axis=1))
            values[lo : lo + 64] = np.divide(
                (freq * a * b).sum(axis=1),
                den,
                out=np.full(len(den), np.nan),
                where=den > 0,
            )
        return values

    return dual(
        estimate(blocks(), np.repeat(np.arange(16), n)),
        estimate(w, np.tile(cl, 16)),
        len(np.unique(cl)),
    )


def deff(x: Array) -> float | None:
    den = x.var(axis=0, ddof=1).sum()
    return float(x.sum(axis=1).var(ddof=1) / den) if den else None


def run(ds: str) -> None:
    g = graph(ds)
    pack = replay_data(ds)
    d, u, nr, md, role = [g[k] for k in ["d", "u", "nr", "md", "role"]]
    fold = pack["folds"]
    labels, meta = partition(g, d > 0)
    w = weights(meta["K"])
    names = list(g["rel"])
    assert list(g["rel"].values()) == list(range(len(names)))
    n = len(names)
    profile = g["R"][:, 4:].reshape(len(d), n, 2).sum(axis=2)
    np.testing.assert_allclose(profile.sum(axis=1), 1, atol=1e-12, rtol=0)
    one = (d >= 6) & (nr == 1)
    multi = (d >= 6) & (nr > 1)
    old = read(A / "p25.json")["negative"]
    classes = {
        "6+/one": one,
        "6+/multi": multi,
        "d>u": d > u,
        "d=u": d == u,
        "loop": g["loops"] > 0,
        "reciprocal": g["recip"] > 0,
    }
    for k, b in enumerate(LABELS):
        for tag, mask in [("repeat", d > u), ("unique", d == u)]:
            classes[b + "/" + tag] = (g["bucket"] == k) & mask
    rows = []
    out = dict(
        cluster=meta,
        fold_cut=(fold[g["h"]] != fold[g["t"]]).sum(),
        reciprocal_pairs=g["recip"].sum() // 2,
        self_loops=g["loops"].sum(),
        channels={},
    )
    for i in range(len(d)):
        rows.append(
            dict(
                id=g["ids"][i],
                d=d[i],
                u=u[i],
                is_repeat=int(d[i] > u[i]),
                repeat_ratio=1 - u[i] / d[i],
                n_recip_same_rel=g["recip"][i],
                n_self_loop=g["loops"][i],
                nr=nr[i],
                md=md[i],
                is_6plus_one=int(one[i]),
                only_relation=names[profile[i].argmax()] if nr[i] == 1 else "",
                role=role[i],
                fold=fold[i],
                cluster=labels[i],
            )
        )
    for j, family in enumerate(FAMILIES):
        z = g["z"][:, j, 0]
        flag = g["z"][:, j, 5]
        assert flag[:, one].sum() == old[ds + "/flag_" + family]["6+/one"]["hits"]
        shift = np.median(pack["shift"][:, j], axis=1)
        norm = np.median(pack["norms"][:, j + 1], axis=1)
        aligned = np.empty_like(z)
        for k in range(5):
            aligned[:, fold == k] = shift[:, k] @ profile[fold == k].T
        norm_bar = norm @ profile.T
        gram = pack["gram"][:, j + 1] - pack["gram"][:, 0]
        gram_change = np.linalg.norm(gram, axis=(1, 2)) / np.sqrt(n * (n - 1))
        fitted = {
            arm: fit(design(g, arm), z, role, g["bucket"])[:2] for arm in ("D", "DNR")
        }
        q = {arm: p + c[g["bucket"], 0] for arm, (p, c) in fitted.items()}
        groups = {}
        for tag, mask in classes.items():
            if not mask.any():
                groups[tag] = dict(n=0)
                continue
            x = aligned[:, mask].ravel()
            s = norm_bar[:, mask].ravel()
            rec = dict(
                n=mask.sum(),
                d=summary(d[mask]),
                md=summary(md[mask]),
                loop_rate=(g["loops"][mask] > 0).mean(),
                repeat_rate=(d[mask] > u[mask]).mean(),
                md_le10_rate=(md[mask] <= 10).mean(),
                shift=summary(x),
                norm=summary(s),
                delta=summary(z[:, mask]),
                old_fp=flag[:, mask].sum(),
                old_trials=mask.sum() * 16,
            )
            for arm, (p, _) in fitted.items():
                residual = z[:, mask] - p[mask]
                y = residual.ravel()
                ev = mask & (role == 2)
                e = z[12:, ev] - q[arm][ev]
                info = dict(
                    residual=summary(y),
                    shift=association(x, y),
                    norm=association(s, y),
                    eval_n=ev.sum(),
                    fp=(e > 0).sum(),
                    trials=e.size,
                    per_block=(e > 0).sum(axis=1),
                    threshold=summary(q[arm][ev]) if e.size else None,
                    eval_delta=summary(z[12:, ev]) if e.size else None,
                    eval_margin=summary(e) if e.size else None,
                )
                if tag == "6+/one":
                    info["spearman_ci"] = spearman_ci(x, y, labels[mask], w)
                rec[arm] = info
            groups[tag] = rec
        dist = []
        for k in np.unique(profile[one].argmax(axis=1)):
            m = one & (profile[:, k] > 0)
            ev = m & (role == 2)
            dist.append(
                dict(
                    relation=names[k],
                    n=m.sum(),
                    eval_n=ev.sum(),
                    repeat=(d[m] > u[m]).sum(),
                    loop=(g["loops"][m] > 0).sum(),
                    low_md=(md[m] <= 10).sum(),
                    md=summary(md[m]),
                    shift=aligned[:, m].mean(),
                    old_fp=flag[:, m].sum(),
                    **{arm: (z[12:, ev] > q[arm][ev]).sum() for arm in q},
                )
            )
        split = {}
        for name, mask in [
            ("loop", g["loops"] > 0),
            ("no_loop", g["loops"] == 0),
            ("low_md", md <= 10),
            ("high_md", md > 10),
            ("repeat", d > u),
            ("unique", d == u),
        ]:
            m = one & mask
            ev = m & (role == 2)
            split[name] = dict(
                n=m.sum(),
                eval_n=ev.sum(),
                old_fp=flag[:, m].sum(),
                **{arm: (z[12:, ev] > q[arm][ev]).sum() for arm in q},
            )
        de = {}
        for k, tag in enumerate(("all", *LABELS)):
            m = d > 0 if k == 0 else g["bucket"] == k - 1
            de[tag] = dict(
                mean=deff(z[:, m]),
                flag=deff(flag[:, m]),
                eval_mean=deff(z[:, m & (role == 2)]),
                eval_flag=deff(flag[:, m & (role == 2)]),
            )
        out["channels"][family] = dict(
            groups=groups,
            by_relation=dist,
            split=split,
            all_rel_shift=summary(shift.mean(axis=(0, 1))),
            gram_rms=gram_change,
            deff=de,
        )
    put(ds + "_relations.json", out)
    with (OUT / f"{ds}_entities.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(ds, "relations", flush=True)


if __name__ == "__main__":
    for ds in DATA:
        run(ds)
