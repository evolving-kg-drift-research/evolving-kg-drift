"""P2.5. All inference conditions on the fixed graph and observed entities."""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import numpy as np

from audit import B, E, EXT, INT, NEG, OUT, P, digest, get, put

ARMS = ("D", "DN", "DR", "DNR")
QUANTILES = [.5, .9, .95, .99]
BOOT = 4096
RNG = 20261222


def checked(p, refs):
    assert digest(p) == refs[p.as_posix()], p
    return p


def crossfit(refs):
    path = checked(Path("src/drift/crossfit.py"), refs)
    spec = importlib.util.spec_from_file_location("centered", path)
    cf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cf)
    return cf


def graph(ds):
    info = get(OUT / "parquet.json")
    assert info["inputs"] == digest(OUT / "verified.json")
    f = OUT / (ds+".npz")
    assert digest(f) == info["graphs"][ds]["cache_sha"]
    with np.load(f, allow_pickle=False) as z:
        return dict(z)


def groups(g):
    yield "all", g["d"] > 0
    yield "one", g["nr"] == 1
    yield "multi", g["nr"] >= 2
    for i, b in enumerate(("0-2", "3-5", "6+")):
        ids = g["bucket"] == i
        yield b, ids
        for label, mask in [("m<=10", g["md"] <= 10), ("10<m<=100", (g["md"] > 10) & (g["md"] <= 100)),
                            ("m>100", g["md"] > 100), ("one", g["nr"] == 1), ("multi", g["nr"] >= 2),
                            ("no_repeat", g["d"] == g["u"]), ("repeat", g["d"] > g["u"])]:
            yield b+"/"+label, ids & mask


def design(g, arm):
    return np.column_stack([g[k] for k in arm])


def predict(x, y, fold):
    result = np.empty_like(y, dtype=float)
    penalty = np.eye(x.shape[1])
    penalty[0, 0] = 0
    for k in range(5):
        fit = fold != k
        a = x[fit]
        result[~fit] = x[~fit] @ np.linalg.solve(a.T @ a + penalty, a.T @ y[fit])
    return result


def ci(samples):
    return np.quantile(samples, [.025, .975], method="linear").tolist()


def mse(residuals, expected, weights):
    result, base = {}, None
    for i, arm in enumerate(ARMS):
        r = residuals[i]
        gram = r.T @ r / len(r)
        blocks = np.diag(gram)
        avg = np.mean(gram)
        np.testing.assert_allclose(np.r_[blocks, avg], expected[i], rtol=1e-9, atol=1e-13)
        if base is None:
            base = gram
        stats = {}
        for name, mat in [("mean_target", gram), ("mean_block_mse", np.diag(blocks))]:
            ref = base if name == "mean_target" else np.diag(np.diag(base))
            if name == "mean_target":
                def estimate(a, w):
                    return ((w @ a) * w).sum(axis=1)
            else:
                def estimate(a, w):
                    return w @ np.diag(a)
            point = np.full((1, 16), 1/16)
            loo = (1-np.eye(16))/15
            dif = estimate(mat-ref, loo)
            stats[name] = dict(value=estimate(mat, point).item(), ci95=ci(estimate(mat, weights)),
                               delta_vs_D=estimate(mat-ref, point).item(), paired_ci95=ci(estimate(mat-ref, weights)),
                               loo_delta_range=[float(dif.min()), float(dif.max())])
        result[arm] = dict(blocks=blocks.tolist(), **stats)
    result["undefined_ratio_blocks"] = np.flatnonzero(np.diag(base) <= 1e-24).tolist()
    return result


def negative(g, delta, flags, weights):
    out = {}
    for group, ix in groups(g):
        n = int(ix.sum())
        row = dict(ids=n, trials=n*16, blocks=16, small=n < 100, rare_q99=n < 500)
        if n:
            z = delta[:, ix]
            row.update(pooled=np.quantile(z, QUANTILES).tolist(),
                       per_block=np.quantile(z, QUANTILES, axis=1).T.tolist())
            if flags is not None:
                hits = flags[:, ix].sum(axis=1).astype(int)
                rates = hits/n
                row.update(hits=int(hits.sum()), fpr=float(rates.mean()), counts=hits.tolist(),
                           block_ci95=ci(weights @ rates), boundary=bool(np.ptp(rates) == 0),
                           loo_range=[float((rates.sum()-rates.max())/15), float((rates.sum()-rates.min())/15)])
        out[group] = row
    return out


def median_distance(cf, a, b, folds):
    assert a.shape == b.shape == (3, len(folds), 64)
    distances = []
    for left, right in zip(a, b):
        z, diag = cf.crossfit_distances(left, right, folds, 5, require_all_folds_valid=True)
        assert np.isfinite(z).all() and len(diag) == 5 and all(r["valid"] for r in diag)
        distances.append(z)
    return np.median(distances, axis=0)


def channels(ds, g, refs, cf, domains):
    if ds in EXT:
        q = np.load(checked(E / "diagnostics_20261222" / (ds+".npy"), refs), allow_pickle=False)
        assert q.shape == (16, 3, 6, len(g["d"])) and np.isfinite(q).all()
        z = np.load(checked(P / (ds+".npy"), refs), allow_pickle=False)
        np.testing.assert_allclose(z, q[:, 0, 0], rtol=0, atol=1e-12)
        yield "noise_E3", z, None
        for i, family in enumerate(("retrain", *NEG)):
            delta, flags = q[:, i, 0], q[:, i, 5]
            assert np.array_equal(flags, delta > q[:, i, 1])
            yield "flag_"+family, delta, flags
        return
    for family in NEG:
        for rep in "AB":
            label = family+"_"+rep
            name = ds+"_"+label
            z = np.load(checked(P / (name+".npy"), refs), allow_pickle=False)
            assert z.shape == (16, 3, len(g["d"]))
            for i in range(16):
                path = B / f"{name}_{i}.npz"
                with np.load(checked(path, refs), allow_pickle=False) as pack:
                    meta = json.loads(pack["meta"].item())
                    assert meta["key"] == [ds, family, rep, i]
                    streams = set(meta["domains"].values())
                    assert len(streams) == 7 and not streams & domains
                    domains.update(streams)
                    x = pack["growth"]
                    assert np.array_equal(z[i, 1], x[:, 0]) and np.array_equal(z[i, 2], x[:, 4])
                    assert np.array_equal(x[:, 4], x[:, 0] > x[:, 3])
            yield "noise_"+label, z[:, 0], None
            yield "flag_"+label, z[:, 1], z[:, 2]


def main():
    refs = get(OUT / "verified.json")["hashes"]
    cf = crossfit(refs)
    p2 = get(checked(P / "p2.json", refs))
    with checked(P / "comparison.csv", refs).open(encoding="utf-8-sig") as f:
        table = list(csv.DictReader(f))
    for row in table:
        series = p2[row["dataset"]+"/"+row["outcome"]+"_"+row["series"]]["metrics"]["mse"]
        np.testing.assert_allclose([float(row["MSE_"+a]) for a in ARMS], [s[-1] for s in series], rtol=1e-13)
    assert len(table) == 36
    weights = np.random.default_rng(RNG).multinomial(16, np.full(16, 1/16), BOOT)/16
    errors, controls, domains = {}, {}, set()
    for ds in EXT + INT:
        g = graph(ds)
        channels_here = list(channels(ds, g, refs, cf, domains))
        y = np.column_stack([(z if flag is None else flag).T for _, z, flag in channels_here])
        assert np.isfinite(y).all()
        residuals = [y-predict(design(g, arm), y, g["fold"]) for arm in ARMS]
        for i, (name, delta, flag) in enumerate(channels_here):
            key = ds+"/"+name
            errors[key] = mse([r[:, i*16:(i+1)*16] for r in residuals], p2[key]["metrics"]["mse"], weights)
            controls[key] = negative(g, delta, flag, weights)
            if flag is not None:
                groups_ref = [row for label, row in controls[key].items() if "/" in label]
                for row, (n, rate) in zip(groups_ref, p2[key]["subgroups"], strict=True):
                    assert n == row["ids"] and (not n or abs(rate-row["fpr"]) < 1e-12)
        print(ds, len(errors), flush=True)
    assert len(domains) == 1344 and set(errors) == set(p2)
    put(OUT / "p25.json", dict(mse=errors, negative=controls, quantiles=QUANTILES, boot=BOOT, rng=RNG,
                                bootstrap_unit="paired RNG block within fixed graph and channel", domains=len(domains)))


if __name__ == "__main__":
    main()
