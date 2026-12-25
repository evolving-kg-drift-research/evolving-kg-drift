"""Replay frozen E3 on CPU. Capture the exact rotation used by crossfit."""

from __future__ import annotations

import importlib.util

import numpy as np
import pyarrow.parquet as pq
from locks import DATA, OUT, A, E, read, verify

CHANNELS = ("retrain", "random", "degree", "iv_random", "iv_degree")


def load_cf():
    spec = importlib.util.spec_from_file_location("cf", "src/drift/crossfit.py")
    assert spec and spec.loader
    cf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cf)
    assert tuple(cf.BUCKETS) == ((0, 2), (3, 5), (6, 10**9))
    return cf


def replay(ds: str) -> dict:
    cf = load_cf()
    ids = read(E / "e1" / ds / "entities.json")
    rel = read(E / "e1" / ds / "relations.json")
    n, m = len(ids), len(rel)
    g = np.load(A / f"{ds}.npz")
    folds = cf.stratified_folds(ids, g["bucket"].tolist(), "ext-v1|E3|" + ds, 5)
    diag = np.load(E / "diagnostics_20261222" / f"{ds}.npy", mmap_mode="r")
    rows = {
        (x["block"], x["arm"], x["bucket"]): x
        for x in read(E / "analysis_e3/rows.json")
        if x["dataset"] == ds
    }
    shift = np.empty((16, 5, 3, 5, m))
    norms = np.empty((16, 6, 3, m))
    gram = np.empty((16, 6, m, m))
    targets = np.zeros((16, 2, n), bool)
    iv = np.empty((16, 2, n))
    rotations = []
    original = cf._procrustes

    def capture(a: np.ndarray, b: np.ndarray) -> tuple:
        out = original(a, b)
        rotations.append(out[0])
        return out

    cf._procrustes = capture

    def relation(
        z: np.lib.npyio.NpzFile, idx: int, block: int, channel: int, seed: int
    ) -> np.ndarray:
        r = z[f"r_{idx}"]
        assert r.shape == (m, 64) and r.dtype == np.float64 and np.isfinite(r).all()
        norm = np.linalg.norm(r, axis=1)
        assert norm.min() > 1e-12
        norms[block, channel, seed] = norm
        return r / norm[:, None]

    for start in range(0, 16, 2):
        paths = [
            E / "e3" / f"{ds}-{start:02}_{name}-0.npz" for name in ("base", "growth")
        ]
        a, b = [read(x.with_suffix(".receipt"))["targets"] for x in paths]
        assert a == b
        with np.load(paths[0]) as base, np.load(paths[1]) as growth:
            for block in (start, start + 1):
                parity = block % 2
                left = [base[f"e_{6 * parity + i}"] for i in range(3)]
                r0 = [relation(base, 6 * parity + i, block, 0, i) for i in range(3)]
                gram[block, 0] = np.median([r @ r.T for r in r0], axis=0)
                for j, name in enumerate(CHANNELS):
                    pack = growth if j else base
                    idx = 12 * parity + 3 * (j - 1) if j else 6 * parity + 3
                    distances = []
                    grams = []
                    for i in range(3):
                        right = pack[f"e_{idx + i}"][:n]
                        assert (
                            right.shape == left[i].shape == (n, 64)
                            and right.dtype == left[i].dtype == np.float64
                        )
                        rotations.clear()
                        delta, checks = cf.crossfit_distances(
                            left[i], right, folds, 5, require_all_folds_valid=True
                        )
                        assert (
                            len(rotations) == 5
                            and all(x["valid"] for x in checks)
                            and np.isfinite(delta).all()
                        )
                        distances.append(delta)
                        r = relation(pack, idx + i, block, j + 1, i)
                        grams.append(r @ r.T)
                        shift[block, j, i] = 1 - (
                            (r @ np.stack(rotations)) * r0[i]
                        ).sum(axis=2)
                    gram[block, j + 1] = np.median(grams, axis=0)
                    med = np.median(distances, axis=0)
                    if j < 3:
                        np.testing.assert_allclose(
                            med, diag[block, j, 0], rtol=0, atol=1e-10
                        )
                    else:
                        iv[block, j - 3] = med
                        mask = np.isin(ids, list(a[str(block)][name[3:]]))
                        assert mask.sum() == 12
                        targets[block, j - 3] = mask
                        for k in (-1, 0, 1, 2):
                            ix = mask if k < 0 else mask & (g["bucket"] == k)
                            row = rows[block, name, k]
                            assert (
                                ix.sum() == row["n"]
                                and abs(med[ix].mean() - row["delta"]) <= 1e-10
                            )
        print(ds, start, flush=True)
    return dict(
        folds=folds, shift=shift, norms=norms, gram=gram, targets=targets, iv=iv
    )


if __name__ == "__main__":
    verify()
    for name in DATA:
        assert pq.read_table(E / "e1" / name / "edges.parquet").num_rows > 0
    OUT.mkdir(exist_ok=False)
    for name in DATA:
        arrays = replay(name)
        with (OUT / f"{name}_replay.npz").open("xb") as file:
            np.savez_compressed(file, **arrays)
