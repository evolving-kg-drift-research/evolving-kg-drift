"""Small deterministic M2 diagnostics. No data or pipeline calls. Run from repo root."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path("src").resolve()))
from drift import crossfit as cf  # noqa: E402


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def main() -> None:
    n = 80
    rng = np.random.default_rng(12)
    x = rng.normal(size=(n, 8))
    buckets = np.zeros(n, dtype=int)
    folds = cf.stratified_folds([str(i) for i in range(n)], buckets.tolist(), "T01->T02", 5)
    a = [unit(x + 0.1 * rng.normal(size=x.shape)) for _ in range(3)]
    b = [unit(x + 0.3 * rng.normal(size=x.shape)) for _ in range(2)] + [np.tile(np.eye(8)[0], (n, 1))]
    valid: list[int] = []

    def dist(u: np.ndarray, v: np.ndarray) -> np.ndarray:
        y, g = cf.crossfit_distances(u, v, folds, 5, require_all_folds_valid=True)
        valid.append(sum(bool(t["valid"]) for t in g))
        return y

    # Replicate reducer expressions from prod_m2_m3_m4.py:439,464–465,496.
    temporal = np.stack([dist(u, v) for u, v in zip(a, b)])
    pairs = np.stack([dist(i, j) for u, v, w in (a, b) for i, j in ((u, v), (u, w), (v, w))], axis=1)
    delta = np.nanmedian(temporal, axis=0)
    null = np.nanmedian(pairs, axis=1)
    scores = cf.entity_scores(delta, null, buckets, 50, 1e-4)
    assert valid == [5, 5, 0, 5, 5, 5, 5, 0, 0]
    assert np.isfinite(scores["sed_plus"]).sum() == n
    print("valid folds", valid, "finite SED", n)

    # Exactly equal endpoint shape and different location. Clipping precedes averaging.
    p = np.arange(51) * 0.001 + 0.1
    q = p + 0.2
    group = np.zeros(len(p), dtype=int)
    sym = cf.symmetrized_pseudo_drift(p, q, group, 50, 1e-4)
    r = sym["signed_excess_symmetrized"][25]
    z = sym["sed_plus_symmetrized"][25]
    assert abs(r) < 1e-12 and abs(z - 0.1 / (1.4826 * 0.013 + 1e-4)) < 1e-9
    print("middle entity signed pseudo", round(r, 9), "pseudo SED", round(z, 6))
    cols = np.array([[0.1] * 3 + [0.3] * 3])
    matched = [float(cf.matched_sample_null_median(row)[0]) for row in (cols, cols[:, ::-1])]
    assert matched == [0.1, 0.3]
    print("matched n=3 in two orders", matched)

    small = unit(rng.normal(size=(40, 64)))
    _, _, _, geometry = cf._procrustes(small, small)
    assert geometry["rank_fraction"] == 1 and np.linalg.matrix_rank(small - small.mean(axis=0)) == 39
    print("rank 39/64, rank_fraction", geometry["rank_fraction"])
    zero = cf.entity_scores(p, np.ones_like(p), group, 50, 1e-4)
    assert np.isnan(zero["sed_plus"]).all() and set(zero["unavailable_reason"]) == {"ZERO_MAD"}
    # Translation plus rotation should vanish for centered distances in a full-rank fixture.
    rot = np.linalg.qr(rng.normal(size=(8, 8)))[0]
    assert np.max(dist(a[0], a[0] @ rot + 3)) < 1e-12
    print("zero MAD and rigid transformation guards OK")


if __name__ == "__main__":
    main()
