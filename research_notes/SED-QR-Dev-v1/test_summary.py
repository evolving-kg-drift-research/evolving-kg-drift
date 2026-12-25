from __future__ import annotations
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import summarize as u  # noqa: E402
import numpy as np  # noqa: E402


def test_equal_strata_missing_and_paired() -> None:
    n = np.full((8, 16), 4)
    n[0, 0] = 0
    n[0, 1:] = 2
    y = np.tile([0, 1], (8, 8))
    ix = np.random.default_rng(8).integers(0, 16, (8, 500, 16))
    vals, draws = u.estimate(y, n, ix)
    assert vals[0]["blocks"] == 15 and vals[0]["ci"] == "block-bootstrap"
    assert vals[1]["ci"] == "Wilson-KG"
    assert abs(vals[-1]["rate"] - (8 / 30 + 7 / 8) / 8) < 1e-12
    x, second = u.estimate(2 * y, n, ix)
    np.testing.assert_array_equal(draws * 2, second)
    assert x[-1]["lo"] == vals[-1]["lo"] * 2


def test_degenerate_or_no_observations() -> None:
    n = np.full((8, 16), 4)
    ix = np.random.default_rng(8).integers(0, 16, (8, 500, 16))
    vals, _ = u.estimate(n, n, ix)
    assert vals[-1]["rate"] == 1 and vals[-1]["lo"] is None
    n[0] = 0
    vals, _ = u.estimate(n, n, ix)
    assert vals[0]["rate"] is None and vals[-1]["rate"] is None
    assert vals[-1]["undefined_draws"] == 500


def test_qr_and_oracle() -> None:
    d = np.tile(np.arange(1, 10), 30)
    x = np.random.default_rng(101).lognormal(-2.0, 0.4, (6, len(d)))
    mask = np.random.default_rng(13).random(x.shape) > 0.3
    u.check_qr(d, x, mask, u.s.qr(x, d, mask))
    b = np.digitize(d, [3, 6])
    np.testing.assert_allclose(
        u.oracle(x[0], x, b), u.s.b1.score(x[0], x, b), atol=1e-12, rtol=0
    )


def test_qr_excludes_all_heldout_ids() -> None:
    import hashlib

    d = np.tile(np.arange(1, 9), 15)
    b = np.digitize(d, [3, 6])
    x = np.random.default_rng(137).lognormal(-1.0, 0.35, (6, len(d)))
    mask = np.ones_like(x, dtype=bool)
    fold = []
    for k in range(3):
        fold += sorted(
            np.flatnonzero(b == k),
            key=lambda i: hashlib.sha256(f"B22-qr-{i}".encode()).hexdigest(),
        )[::5]
    before = u.s.qr(x, d, mask)
    x[:, fold] *= 2
    np.testing.assert_array_equal(before[fold], u.s.qr(x, d, mask)[fold])
