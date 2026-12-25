"""Research-only, create-once freeze and exploratory scoring of existing external weights."""
from __future__ import annotations

import hashlib
import itertools
import platform
import subprocess
import sys

import numpy as np

from audit import E, EXT, HEAD, INT, NEG, OUT, ROOT, SEEDS, digest, get, hj, put
from measure import ARMS, checked, crossfit, design, graph, groups, median_distance

FILES = ("audit.py", "parquet_check.py", "measure.py", "pilot.py", "protocol.md")
BLOCKS = [0]*8+[1]*4+[2]*4
LOCK = OUT/"freeze.json"
SPLITS = OUT/"roles.json"
RESAMPLES = np.array(list(itertools.product(range(4), repeat=4)))
METRICS = ("fpr", "sensitivity", "auroc", "pinball")


def roles(tokens):
    return np.array([int(int(v[0], 16) >= 8)+int(int(v[0], 16) >= 12) for v in tokens])


def identity():
    assert subprocess.check_output(["git", "--no-optional-locks", "rev-parse", "HEAD"]).decode().strip() == HEAD
    contracts = {"verified.json": "fb331e066f3fedc1c25f5fa0dc830fed0df5c27eaa58fb70f1370492346e2c7b",
                 "parquet.json": "2a885d53e48c4a30916bf0a3331b0ecfe29e4a11ed8a1858d6b4eff198308f40",
                 "p25.json": "a8cd54b5b66e1c011e52c86892402c00390928c714011e59c02884074a8b8d12"}
    assert all(digest(OUT/k) == v for k, v in contracts.items())
    code = {k: digest(ROOT/k) for k in FILES}
    return dict(git_commit=HEAD, dirty_state=True, seed=SEEDS, inputs=contracts, code=code, config_hash=hj(code),
                python=platform.python_version(), numpy=np.__version__, platform=platform.platform(),
                certification=False, units="RNG blocks conditional on graph", eligible=list(EXT), alpha=.05)


def split():
    mapping, counts = {}, {}
    for ds in EXT + INT:
        tokens = graph(ds)["token"]
        role = roles(tokens)
        assert len(set(tokens)) == len(tokens)
        for key, val in zip(tokens.tolist(), role.tolist(), strict=True):
            assert mapping.setdefault(key, val) == val
        counts[ds] = np.bincount(role, minlength=3).tolist()
    assert all(BLOCKS[i] == BLOCKS[i+1] for i in range(0, 16, 2))
    return dict(role_by_hash=mapping, block_roles=BLOCKS, counts=counts, label=["fit", "cal", "eval"])


def freeze():
    base = identity()
    assert not LOCK.exists() and not (OUT/"pilot.json").exists()
    assignments = split()
    put(SPLITS, assignments)
    put(LOCK, dict(**base, split_sha=digest(SPLITS)))
    print("freeze", digest(LOCK), "split", digest(SPLITS), assignments["counts"], flush=True)


def train(x, z, role):
    """Return evaluation thresholds. Only supplied negative fit and calibration responses enter."""
    fit, cal, test = (role == i for i in range(3))
    assert len(z) == 12 and fit.sum() >= 100 and cal.sum() >= 100
    scale = x[fit].std(axis=0)
    use = np.ptp(x[fit], axis=0) > 0
    a = (x[:, use]-x[fit][:, use].mean(axis=0))/scale[use]
    y = z[:8, fit].mean(axis=0)
    coef = np.linalg.solve(a[fit].T @ a[fit] + np.eye(a.shape[1]), a[fit].T @ (y-y.mean()))
    prediction = y.mean() + a @ coef
    residual = (z[8:12, cal]-prediction[cal]).ravel()
    k = (95*(len(residual)+1)+99)//100
    assert k <= len(residual)
    offset = float(np.partition(residual, k-1)[k-1])
    assert np.isfinite(prediction).all() and np.isfinite(offset)
    return prediction[test]+offset, dict(offset=offset, features=int(use.sum()), cal_n=len(residual), order=k)


def extract(ds, g, refs, cf, z, observations):
    ids = get(checked(E/"e1"/ds/"entities.json", refs))
    tokens = [hashlib.sha256(v.encode()).hexdigest() for v in ids]
    assert np.array_equal(tokens, g["token"])
    assert max(ids) < "__ext_" and len(ids) == z.shape[-1]
    folds = cf.stratified_folds(ids, g["bucket"].tolist(), "ext-v1|E3|"+ds, 5)
    result = {family: [] for family in NEG}
    for first in (12, 14):
        paths = [E/"e3"/f"{ds}-{first:02}_{name}-0.npz" for name in ("base", "growth")]
        a, b = [get(checked(p.with_suffix(".receipt"), refs))["targets"] for p in paths]
        assert a == b
        with np.load(checked(paths[0], refs), allow_pickle=False) as base, np.load(
                checked(paths[1], refs), allow_pickle=False) as growth:
            for block in (first, first+1):
                left = np.stack([base[f"e_{6*(block%2)+i}"] for i in range(3)])
                for j, family in enumerate(NEG):
                    targets = a[str(block)][family]
                    mask = np.isin(ids, list(targets))
                    assert mask.sum() == len(targets) == 12
                    for iv in (0, 1):
                        start = 12*(block % 2)+3*j+6*iv
                        weights = np.stack([growth[f"e_{start+i}"] for i in range(3)])
                        assert weights.shape == (3, len(ids)+(len(ids)+9)//10, 64)
                        delta = median_distance(cf, left, weights[:, :len(ids)], folds)
                        if iv == 0:
                            np.testing.assert_allclose(delta, z[block, j+1, 0], rtol=0, atol=1e-10)
                        else:
                            for bucket in (-1, 0, 1, 2):
                                ix = mask if bucket < 0 else mask & (g["bucket"] == bucket)
                                rec = observations[ds, block, "iv_"+family, bucket]
                                assert rec["n"] == ix.sum() and abs(delta[ix].mean()-rec["delta"]) <= 1e-10
                            result[family].append((mask, delta))
    return result


def scores(negative, positive):
    ordered = np.sort(negative)
    wins = np.searchsorted(ordered, positive, side="left").sum()/2 + np.searchsorted(
        ordered, positive, side="right").sum()/2
    return [int((negative > 0).sum()), len(negative), int((positive > 0).sum()), len(positive),
            float(wins), len(positive)*len(negative), float(np.maximum(.95*negative, -.05*negative).sum()), len(negative)]


def ratios(counts):
    arr = np.array(counts, float).reshape(-1, 4, 2)
    return np.divide(arr[:, :, 0], arr[:, :, 1], out=np.full(arr.shape[:2], np.nan), where=arr[:, :, 1] > 0)


def as_list(a):
    return [float(x) if np.isfinite(x) else None for x in a]


def summarize(arr, baseline, n_unique, overall):
    total = arr.sum(axis=0)
    point = ratios(total)[0]
    loo = ratios(total-arr)
    blocks = ratios(arr)
    payload = dict(ids_negative=int(total[1]/4), ids_positive=n_unique, negatives=int(total[1]),
                   positives=int(total[3]), fp=int(total[0]), tp=int(total[2]), small=bool(total[1]<400 or total[3]<20),
                   block_counts=arr.tolist())
    for i, key in enumerate(METRICS):
        per = blocks[:, i]
        valid = per[np.isfinite(per)]
        row = dict(value=as_list(point)[i], per_block=as_list(per), loo=as_list(loo[:, i]),
                   block_range=[float(valid.min()), float(valid.max())] if len(valid) else None,
                   diff_D=as_list(point-ratios(baseline.sum(axis=0))[0])[i])
        if overall:
            boot = ratios(arr[RESAMPLES].sum(axis=1))[:, i]
            compare = ratios(baseline[RESAMPLES].sum(axis=1))[:, i]
            valid = np.isfinite(boot) & np.isfinite(compare)
            row["defined"] = int(valid.sum())
            if valid.any():
                row["ci95"] = np.quantile(boot[valid], [.025, .975]).tolist()
                row["diff_ci95"] = np.quantile((boot-compare)[valid], [.025, .975]).tolist()
        payload[key] = row
    return payload


def evaluate(ds, refs, cf, observations):
    g = graph(ds)
    role = roles(g["token"])
    test = role == 2
    z = np.load(checked(E/"diagnostics_20261222"/(ds+".npy"), refs), allow_pickle=False)
    assert z.shape == (16, 3, 6, len(role))
    positives = extract(ds, g, refs, cf, z, observations)
    results = {}
    for j, family in enumerate(NEG):
        neg = z[:, j+1, 0]
        targets, delta = [np.array(seq)[:, test] for seq in zip(*positives[family])]
        baseline = {}
        for arm in ARMS:
            q, fit = train(design(g, arm), neg[:12], role)
            rows = {}
            for label, ix in groups(g):
                keep = ix[test]
                counts = np.array([scores((neg[12+i, test]-q)[keep], (delta[i]-q)[keep & targets[i]]) for i in range(4)])
                if arm == "D":
                    baseline[label] = counts
                unique = int(targets[:, keep].any(axis=0).sum())
                rows[label] = summarize(counts, baseline[label], unique, label == "all")
            results[family+"/"+arm] = dict(fit=fit, groups=rows)
    return results


def run(lock_sha):
    assert digest(LOCK) == lock_sha and get(LOCK) == dict(**identity(), split_sha=digest(SPLITS))
    assert get(SPLITS) == split()
    refs = get(OUT/"verified.json")["hashes"]
    cf = crossfit(refs)
    observations = {(r["dataset"], r["block"], r["arm"], r["bucket"]): r
                    for r in get(checked(E/"analysis_e3/rows.json", refs))}
    results = {}
    for ds in EXT:
        results[ds] = evaluate(ds, refs, cf, observations)
        print(ds, "validated", flush=True)
    assert digest(LOCK) == lock_sha and get(LOCK) == dict(**identity(), split_sha=digest(SPLITS))
    put(OUT/"pilot.json", dict(lock=lock_sha, counts=["fp", "negative", "tp", "positive", "wins", "pairs",
                                                      "loss", "negative"], results=results))


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        freeze()
    elif len(sys.argv) == 3 and sys.argv[1] == "run":
        run(sys.argv[2])
    else:
        raise SystemExit("Use freeze, then run <freeze-sha256>")
