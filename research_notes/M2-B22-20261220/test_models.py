from __future__ import annotations

import numpy as np
import pytest
from models import fit, lto


def test_equal_and_native() -> None:
    rng = np.random.default_rng(7)
    b = np.repeat([0, 1, 2], [53, 17, 9])
    c = rng.random((6, len(b)))
    for mask in (b >= 0, b == 0):
        raw, eq = lto(c, b, mask)
        for j, i in enumerate(np.flatnonzero(mask)):
            keep = mask & (np.arange(len(b)) != i)
            v = c[:, keep].flatten()
            assert raw[j] == np.quantile(v, 0.95, method="inverted_cdf")
            labels = np.tile(b[keep], 6)
            w = 1 / np.bincount(labels)[labels]
            order = v.argsort()
            assert (
                eq[j]
                == v[order][np.searchsorted(w[order].cumsum(), 0.95 * w.sum() - 1e-10)]
            )
    with pytest.raises(ValueError):
        lto(c, b, b > 0)


def test_exclusion() -> None:
    d = np.repeat([1, 2, 3, 4, 6, 7], [200, 50, 22, 11, 8, 5])
    c = np.random.default_rng(13).lognormal(-2, 0.3, (6, len(d)))
    orig = fit(c, d)
    c[:, 0] *= 3
    new = fit(c, d)
    for m in ("B1", "equal_mass", "QR"):
        assert orig[m][0] == new[m][0]
    assert orig["EB"][0] != new["EB"][0]
    c[0, 0] = np.nan
    with pytest.raises(ValueError):
        fit(c, d)
    with pytest.raises(ValueError):
        fit(c[:5], d)
