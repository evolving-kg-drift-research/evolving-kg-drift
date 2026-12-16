"""Post-hoc B4 diagnostics. Hold the fitted transform fixed without changing any anchor membership."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from scripts.m2_b3 import SEEDS, Row, check, sha256_file
from scripts.m2_b4_fit import CAL, EVAL, finish, verify_input
from scripts.m2_b4_scores import METHODS, SCORES, save_rows, weights

FIT = "ab295b4898210943d22ae3e00f2e386d25f4f7d2dc5b3ffb108c55af0a53f3ee"
MEASURE = "b06fe0cf395951b34cc80e78b75179849f2eac59272eece4d6329a0a3851b88e"


def crossed(x: np.ndarray, y: np.ndarray, z: np.ndarray, folds: np.ndarray) -> np.ndarray:
    """Rows represent RHS vectors (apart, joined), columns represent the source of the alignment."""
    changes = np.empty((2, 2, len(SEEDS), len(folds)))
    for seed, a in enumerate(x):
        for f in range(5):
            fit = folds != f
            center = a[fit].mean(axis=0)
            hold = a[~fit]-center
            for j, rhs in enumerate((y[seed], z[seed])):
                m = rhs[fit].mean(axis=0)
                u, _, vt = np.linalg.svd((a[fit]-center).T @ (rhs[fit]-m))
                rotated = hold @ (u @ vt)
                for i, matrix in enumerate((y[seed], z[seed])):
                    other = matrix[~fit]-m
                    norm = np.linalg.norm(rotated, axis=1)*np.linalg.norm(other, axis=1)
                    check(bool((norm > 1e-12).all()), "Degenerate holdout")
                    changes[i, j, seed, ~fit] = 1-((rotated*other).sum(1)/norm).clip(-1, 1)
    return np.median(changes, axis=2)


def run(root: Path, out: Path) -> None:
    fit, scores = root/"fit", root/"scores"
    verify_input(fit, FIT)
    m = verify_input(scores, MEASURE)
    check(sha256_file(fit/"manifest.json") == m["inputs"]["fit"], "Parent")
    designs = json.loads((fit/"graphs.json").read_bytes())
    out.mkdir(parents=True, exist_ok=False)
    effects: list[Row] = []
    localization, panel, qa = [], [], []
    for tid, g in designs.items():
        with np.load(scores/f"{tid}.npz") as source:
            raw = dict(source)
        ids = g["base"]["entities"]
        target = raw["target"]
        remote = ~(target | raw["touched"])
        qa.append({k: v for k, v in raw.items() if k.startswith("qa_")})
        for b in range(CAL, CAL+EVAL):
            with np.load(fit/f"{tid}_{b:02d}.npz") as data:
                w = dict(data)
            a, p, j = [weights(w, k, g[k], ids) for k in ("base", "apart", "joined")]
            mix = crossed(a, p, j, raw["folds"])
            for k, key in enumerate(("apart", "joined")):
                np.testing.assert_allclose(mix[k, k], np.median(raw[f"{key}_{b}"][:, :3], axis=1),
                                           atol=1e-12, rtol=1e-10)
            q95 = raw[f"apart_{b}_growth"][:, 8]
            np.testing.assert_array_equal(q95, raw[f"joined_{b}_growth"][:, 8])
            for name, mask in (("target", target), ("remote", remote)):
                v = mix[:, :, mask]
                calls = (v > q95[mask]).mean(axis=2)
                effects.append(dict(tid=tid, block=b, group=name, n=mask.sum(), baseline=calls[0, 0],
                                    rotation_only=calls[0, 1], weights_only=calls[1, 0], observed=calls[1, 1],
                                    delta_change=np.mean(v[1, 1]-v[0, 0]),
                                    shift_fixed_map=np.mean(v[1, 0]-v[0, 0])))
            for method in METHODS:
                x = raw[f"joined_{b}_{method}"]
                for group in range(3):
                    hi = target & (raw["buckets"] == group)
                    lo = remote & (raw["buckets"] == group)
                    check(hi.any() and lo.any(), "Empty comparison")
                    for k, metric in enumerate(SCORES):
                        auc = .5+.5*np.sign(np.subtract.outer(x[hi, k], x[lo, k])).mean()
                        localization.append(dict(tid=tid, block=b, method=method, metric=metric, bucket=group,
                                                 n_target=hi.sum(), n_other=lo.sum(), auc=auc))
    for method in METHODS:
        for metric in SCORES:
            differences = []
            for rep in ("replica_A", "replica_B"):
                x, y = (v[f"qa_{rep}_{method}_{metric}"] for v in qa)
                diff = y-x
                deviations = diff-diff.mean()
                share = deviations**2/(deviations@deviations)
                check(bool(np.isfinite(share).all()), "Degenerate within variation")
                differences.append(diff)
                panel.append(dict(method=method, metric=metric, replica=rep, queries=len(x),
                                  zeros=int((x==0).sum()+(y==0).sum()), varying=np.count_nonzero(diff),
                                  top4_share=np.sort(share)[-4:].sum(), within_sd=deviations.std()/2))
            for r in panel[-2:]:
                r["change_corr"] = np.corrcoef(differences)[0, 1]
    save_rows(out/"localization.csv", localization)
    save_rows(out/"crossed.csv", effects)
    save_rows(out/"query.csv", panel)
    finish(out, "descriptive", ["scripts/m2_b32_growth.py", "scripts/m2_b4_scores.py",
                               "scripts/m2_b4_diagnostics.py"], [FIT, MEASURE], parents=[FIT, MEASURE],
           **{k: m["inputs"][k] for k in ("query_hash", "entity_map_hash", "relation_map_hash", "snapshot_hash")})


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
