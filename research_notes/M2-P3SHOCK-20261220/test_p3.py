"""Independent fixture seeds outside the registered runs."""

from __future__ import annotations

import numpy as np
from p3sim import SHOCK, ID, eb_batch, make, inputs, old


def test_eb() -> None:
    for g in (0, 7):
        x = inputs("shock", 900, g)
        d = x["d"]
        for arm in SHOCK + ID:
            y, mask, _, _ = make(x, arm)
            v = eb_batch(y[:, :, :6], d)
            for j in [0, 11, 32, 47, int(mask.any(1).argmax())]:
                ref = old.fit_eb_log_calibration(
                    y[j, :, :6],
                    np.log1p(d),
                    var_mode="pooled",
                    quantile_mode="loo_empirical",
                )["q95_log"]
                np.testing.assert_allclose(v[j], ref, rtol=0, atol=2e-12)
                np.testing.assert_array_equal(y[j, :, 6] > v[j], y[j, :, 6] > ref)
            y[:, :, 6] = -10
            np.testing.assert_array_equal(eb_batch(y[:, :, :6], d), v)
        base = make(x, "normal")[0]
        offset = make(x, "offset")[0]
        np.testing.assert_array_equal(
            base[:, :, 6] > eb_batch(base[:, :, :6], d),
            offset[:, :, 6] > eb_batch(offset[:, :, :6], d),
        )


def test_id() -> None:
    x = inputs("id", 901, 4)
    d, b = x["d"], x["b"]
    base = make(x, "fixed")[0]
    assert np.array_equal(base, make(inputs("id", 901, 4), "fixed")[0])
    assert not np.array_equal(base, make(inputs("shock", 901, 4), "fixed")[0])
    for arm in ID:
        y, _, u, clipped = make(x, arm)
        assert clipped == 0
        np.testing.assert_allclose(
            y - u[:, :, None],
            base - np.sqrt(x["tau"]) * x["u"][None, :, None],
            atol=1e-12,
        )
        a = y[0, :, :6].copy()
        q = old.qr(a, d, b)
        a[-1, :] += 2
        assert old.qr(a, d, b)[-1] == q[-1]
        if arm == "shuffle":
            for k in range(3):
                assert (
                    np.sort(u[:, b == k], axis=1)
                    == np.sort(x["u"][b == k] * np.sqrt(x["tau"]))
                ).all()
        if arm == "fixed":
            assert (u == u[0]).all()
    print("EB and QR controls, shift invariance, ID pairing and separation OK")


if __name__ == "__main__":
    test_eb()
    test_id()
