"""Read-only recheck of B2 using order statistics and artifact digests, without M2 imports."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path: Path) -> dict:
    meta = json.loads((path / "manifest.json").read_bytes())
    check(not meta["scientific_certification"] and meta["access"]["state"] == "dev", "Wrong scope")
    check(digest(HERE / "design.json") == meta["inputs"]["design_sha256"], "Design changed")
    check(digest(ROOT / "configs/prod_m2_m3_m4_v1.yaml") == meta["inputs"]["backbone_config_sha256"], "Config")
    for base, files in ((ROOT, meta["code"]), (path, meta["artifacts"]["hashes"])):
        for name, sha in files.items():
            check(digest(base / name) == sha, name)
    return meta


def scores(x: np.ndarray, ref: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    margin, sed, excess = (np.empty_like(x) for _ in range(3))
    for i, group in enumerate(groups):
        others = (groups == group) & (np.arange(len(groups)) != i)
        n = int(others.sum())
        check(n >= 50, "Too few peers")
        peers = np.sort(ref[..., others], axis=-1)
        mid = np.median(peers, axis=-1)
        mad = np.median(np.abs(peers-mid[..., None]), axis=-1)
        check(bool((mad >= 1e-12).all()), "MAD")
        margin[..., i] = x[..., i] - peers[..., math.ceil(.95*n)-1]
        excess[..., i] = x[..., i] - mid
        sed[..., i] = np.maximum(0, excess[..., i]) / (1.4826*mad+1e-4)
    return margin, sed, excess


def roc5(control: np.ndarray, changed: np.ndarray) -> float:
    """Descriptive, post-hoc ROC ordinate only. Fractional inclusion at the placebo boundary."""
    check(control.shape == changed.shape and control.size > 0, "Unmatched panel")
    budget = len(control) / 20
    boundary = np.sort(control)[::-1][int(budget)]
    share = (budget - np.sum(control > boundary)) / np.sum(control == boundary)
    check(0 <= share <= 1, "Invalid interpolation")
    return float(np.mean(changed > boundary) + share * np.mean(changed == boundary))


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def recheck_distances(left: list[np.ndarray], right: list[np.ndarray], fold: np.ndarray, d: np.ndarray) -> None:
    """Rotate left onto right (the reverse of the study) and check every held-out cosine."""
    pairs = [*zip(left, right), *combinations(left, 2), *combinations(right, 2)]
    np.testing.assert_array_equal(np.unique(fold), np.arange(5))
    for j, (x, y) in enumerate(pairs):
        for k in range(5):
            fit = fold != k
            a, b = x - x[fit].mean(0), y - y[fit].mean(0)
            u, s, vt = np.linalg.svd(a[fit].T @ b[fit])
            check(np.sum(s > s[0]*fit.sum()*np.finfo(float).eps) == 64, "Expected full rank on B2 Dev")
            p, q = a[~fit] @ (u @ vt), b[~fit]
            cos = (p*q).sum(1) / np.sqrt((p*p).sum(1) * (q*q).sum(1))
            np.testing.assert_allclose(1 - cos.clip(-1, 1), d[~fit, j], atol=1e-12, rtol=1e-10)


def main(root: Path) -> None:
    sample = np.array([3., 3., 1.])
    np.testing.assert_allclose([roc5(sample, a) for a in (sample, sample+3, sample-3)], [.05, 1., 0.])
    fit, pool, result = root / "fit", root / "pool", root / "measure"
    verify(fit)
    verify(pool)
    meta = verify(result)
    check(meta["inputs"]["fit_manifest_sha256"] == digest(fit / "manifest.json"), "Checkpoint binding")
    rows = read(result / "rates.csv")
    folds = read(result / "folds.csv")
    check(len({(r["sid"], r["epoch"], r["arm"], r["pair"], r["fold"]) for r in folds}) == len(folds) == 1980,
          "Expected two graphs, two checkpoints and eleven contrasts with 45 folds each")
    for sid in ("T01", "T02"):
        graph = json.loads((fit / f"{sid}.json").read_bytes())
        with np.load(fit / f"{sid}.npz") as weights, np.load(result / f"{sid}_measurements.npz") as raw:
            buckets = np.searchsorted([2, 5], graph["degree"])
            np.testing.assert_array_equal(raw["buckets"], buckets)
            np.testing.assert_array_equal(raw["groups"], np.minimum(buckets, int(sid == "T02")))
            for ep in ("40", "400"):
                for seed in (13, 37, 101):
                    np.testing.assert_array_equal(weights[f"base_{seed}_{ep}"], weights[f"sham_{seed}_{ep}"])
                baselines = {}
                for arm in sorted(meta["contrasts"], key=lambda a: a not in ("sham", "placebo")):
                    key = f"{ep}_{arm}"
                    failed = any(r["valid"] == "False" for r in folds
                                 if (r["sid"], r["epoch"], r["arm"]) == (sid, ep, arm))
                    check((key not in raw) == failed, key)
                    if failed:
                        continue
                    d = raw[key]
                    check(d.shape == (len(graph["entities"]), 9) and np.isfinite(d).all(), key)
                    left, right = ([weights[f"{name}_{s}_{ep}"] for s in (13, 37, 101)]
                                   for name in meta["contrasts"][arm])
                    recheck_distances(left, right, raw["folds"], d)
                    if arm == "calibrate":
                        continue
                    delta = np.median(d[:, :3], axis=1)
                    masks = {"all": np.ones(len(delta), bool)}
                    if arm.endswith(("5", "10")):
                        alt = graph["low"] if arm.endswith("5") else graph["high"]
                        changes = [a for a, b in zip(graph["triples"], alt) if a != b]
                        target = np.isin(graph["entities"], [t for _, _, t in changes])
                        touched = np.isin(graph["entities"], [h for h, _, _ in changes])
                        masks.update(target=target, touched=touched, remote=~(target | touched))
                    for method in ("within6", "paired3"):
                        if method == "paired3" and (arm not in ("placebo", "paired5", "paired10")
                                                    or f"{ep}_calibrate" not in raw):
                            continue
                        ref = np.median(d[:, 3:], axis=1) if method == "within6" else np.median(
                            raw[f"{ep}_calibrate"][:, :3], axis=1)
                        margin, sed, excess = scores(delta, ref, raw["groups"])
                        q = margin > 0
                        if arm in ("sham", "placebo"):
                            baselines[arm, method] = (delta, margin, sed)
                        elif arm.startswith("paired"):
                            _, old_margin, old_sed = baselines["placebo", method]
                            t = masks["target"]
                            print(sid, ep, arm, method, "n", t.sum(), "ROC5 margin, SED+",
                                  f"{roc5(old_margin[t], margin[t]):.4f}", f"{roc5(old_sed[t], sed[t]):.4f}")
                        observed = [r for r in rows if (r["sid"], r["epoch"], r["arm"], r["method"])
                                    == (sid, ep, arm, method)]
                        check(len(observed) == len(masks)*4, key)
                        for r in observed:
                            select = masks[r["group"]].copy()
                            if int(r["bucket"]) >= 0:
                                select &= raw["buckets"] == int(r["bucket"])
                            check(select.sum() == int(r["n"]), key)
                            check(r["status"] == ("MEASURED" if select.any() else "EMPTY"), key)
                            if select.any():
                                np.testing.assert_allclose([a[select].mean() for a in (delta, excess, sed)],
                                                           [float(r[k]) for k in ("delta", "r", "sed")], atol=1e-13)
                                check(q[select].sum() == int(r["q_call"]) and
                                      (sed[select] >= 2).sum() == int(r["sed_call"]), key)
                                if arm in ("sham", "placebo"):
                                    continue
                                base = "placebo" if arm.startswith("paired") else "sham"
                                old, m0, s0 = baselines[base, method]
                                np.testing.assert_allclose((delta-old)[select].mean(), float(r["delta_change"]))
                                for k, a, b in (("q_call", m0 > 0, q), ("sed_call", s0 >= 2, sed >= 2)):
                                    for col, flag in (("before", a), ("new", b & ~a), ("lost", a & ~b)):
                                        check(int(r[f"{k}_{col}"]) == flag[select].sum(), key)
    summary = read(pool / "anchor_summary.csv")
    check(len(summary) == 72, "Missing anchor comparisons")
    for rho in ("0", "0.8"):
        with np.load(pool / f"rho_{rho}.npz") as raw:
            d = raw["distances"]
            diag = raw["diagnostics"]
            check(d.shape == (96, 4, 2, 240, 9) and np.isfinite(d).all(), "Distance coverage")
            check(diag.shape == (96, 4, 2, 9, 5, 5) and np.isfinite(diag).all()
                  and (diag[..., 0] >= .9).all() and (diag[..., 1] <= 1e-6).all()
                  and (diag[..., 3] <= 1.5).all() and (diag[..., 4] <= .65).all(), "Pool alignment")
            target = raw["target"][:240]
            masks = {"all": np.ones(240, bool), "target": target, "other": ~target}
            for j, angle in enumerate(("0", "0.2", "0.5"), 1):
                for method in ("within6", "paired3"):
                    ref = np.median(d[:, j, :, :, 3:] if method == "within6" else d[:, 0, :, :, :3], axis=-1)
                    margin, sed, _ = scores(np.median(d[:, j, :, :, :3], axis=-1), ref, raw["buckets"][:240])
                    calls = margin > 0, sed >= 2
                    for row in summary:
                        if (row["rho"], row["angle"], row["method"]) != (rho, angle, method):
                            continue
                        values = calls[int(row["rule"] == "SED2")][:, :, masks[row["group"]]].mean(axis=2)
                        diff = values[:, 1] - values[:, 0]
                        np.testing.assert_allclose([*values.mean(axis=0), diff.mean(), diff.std(ddof=1)/np.sqrt(96)],
                                                   [float(row[k]) for k in ("original", "extended", "difference",
                                                                          "paired_mcse")], atol=1e-13)
    print("Dev readback complete: 1,980 graph folds, 69,120 synthetic folds, all strata and 72 anchor summaries.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
