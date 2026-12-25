"""Fit-only collinearity and evaluation-only rank diagnostics."""

from __future__ import annotations

import numpy as np
from core import ARMS, LABELS, Array, design, fit, graph, replay_data
from locks import DATA, put
from scipy.stats import kendalltau, rankdata


def names(g: dict) -> dict:
    return dict(
        D=["constant", "log_d"] + ["degree_" + str(k) for k in range(1, 12)],
        N=[
            "log_u",
            "repeat_ratio",
            "repeat",
            "mean_log_nei",
            "median_log_nei",
            "min_log_nei",
            "max_log_nei",
            "sd_log_nei",
        ],
        R=["log_nr", "HHI", "mean_log_freq", "head_share"]
        + [f"{r}_{s}" for r in g["rel"] for s in ["tail", "head"]],
    )


def vif(x: Array, columns: list) -> dict:
    keep = np.ptp(x, axis=0) > 0
    a = x[:, keep]
    a = (a - a.mean(axis=0)) / a.std(axis=0)
    u, s, vt = np.linalg.svd(a, full_matrices=False)
    ok = s > s[0] * max(a.shape) * np.finfo(float).eps
    # A column participating in an exact linear dependency has R^2=1.
    unidentifiable = (vt[~ok] ** 2).sum(axis=0) > 1e-16
    v = (vt[ok].T ** 2) @ (len(a) / s[ok] ** 2)
    values = {
        k: ("Inf" if bad else val)
        for k, val, bad in zip(
            np.array(columns)[keep].tolist(), v, unidentifiable, strict=True
        )
    }
    return dict(
        vif=values,
        removed=np.array(columns)[~keep].tolist(),
        rank=ok.sum(),
        condition_xtx=(s[0] / s[-1]) ** 2 if ok.all() else "Inf",
        singular=s,
        ridge_xtx_eigenvalues=s * s + 1,
        condition_ridge=(s[0] ** 2 + 1) / (s[-1] ** 2 + 1),
    )


def corr(x: Array, y: Array, d: Array, b: Array) -> dict:
    out = dict(n=len(x), spearman=None, kendall=None, partial=None)
    if len(x) < 2 or np.ptp(y) == 0 or np.ptp(x) == 0:
        return out
    ranks = rankdata(np.column_stack([x, y]), axis=0)
    out["spearman"] = np.corrcoef(ranks.T)[0, 1]
    out["kendall"] = kendalltau(x, y).statistic
    ctrl = np.column_stack([rankdata(np.log1p(d)), np.eye(3)[b]])
    coef, _, rank, _ = np.linalg.lstsq(ctrl, ranks, rcond=None)
    res = ranks - ctrl @ coef
    if (
        len(x) > rank + 1
        and (np.linalg.norm(res, axis=0) > 1e-10 * np.linalg.norm(ranks, axis=0)).all()
    ):
        out["partial"] = np.corrcoef(res.T)[0, 1]
    return out


def run(ds: str) -> None:
    g = graph(ds)
    fit_id = g["role"] == 0
    test = g["role"] == 2
    name = names(g)
    audit = {}
    for arm in (*ARMS, "R"):
        x = design(g, arm)[fit_id]
        audit[arm] = vif(x, sum([name[k] for k in arm], []))
    audit["summary"] = vif(
        np.column_stack([g["D"][:, 1], g["N"], g["R"][:, :4]])[fit_id],
        ["log_d"] + name["N"] + name["R"][:4],
    )
    rep = replay_data(ds)
    results = {}
    for t, family in enumerate(("random", "degree")):
        z = g["z"][:, t + 1, 0]
        preds = {arm: fit(design(g, arm), z, g["role"], g["bucket"])[0] for arm in ARMS}
        target = rep["targets"][12:, t] & test
        bi, idx = np.where(target)
        amp = rep["iv"][bi + 12, t, idx] - z[bi + 12, idx]
        d, b = g["d"], g["bucket"]
        modes = {}
        for arm in ARMS[1:]:
            inc = preds[arm] - preds["D"]
            res = {}
            for k, scope in enumerate(("all", *LABELS)):
                sub = test if k == 0 else test & (b == k - 1)
                p = np.ones(len(idx), bool) if k == 0 else b[idx] == k - 1
                sel = idx[p]
                neg = np.tile(np.flatnonzero(sub), 4)
                both = np.r_[neg, sel]
                y = np.r_[np.zeros(len(neg)), np.ones(len(sel))]
                features = {}
                for typ in "NR":
                    for col, key in enumerate(name[typ]):
                        if k and typ == "R" and col >= 4:
                            continue
                        features[key] = corr(inc[sub], g[typ][sub, col], d[sub], b[sub])
                res[scope] = dict(
                    diff_abs=inc[sel].mean() - inc[sub].mean(),
                    mean_pos=inc[sel].mean(),
                    mean_neg=inc[sub].mean(),
                    degree=corr(inc[sub], d[sub], d[sub], b[sub]),
                    label=corr(inc[both], y, d[both], b[both]),
                    amplitude=corr(inc[sel], amp[p], d[sel], b[sel]),
                    features=features,
                )
            modes[arm] = res
        results[family] = modes
    put(ds + "_diagnostics.json", dict(design=audit, adjustments=results))
    print(ds, "VIF and correlations", flush=True)


if __name__ == "__main__":
    for ds in DATA:
        run(ds)
