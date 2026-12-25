from __future__ import annotations

import numpy as np
from study import generate, hierarchical, posterior, group, old


def test_dense() -> None:
    v = np.array([0.013, 0.019, 0.027, 0.032])
    t = 0.14
    k = 6
    y = np.array([0.2, 0.4, 0.1, -0.3])
    for a, c in [(0, 0), (0.01, 0), (0, 0.008), (0.01, 0.008)]:
        mu, sd = posterior(y, k, np.zeros(4), v, t, a, c)
        obs = np.diag(t + v / k) + a + c / k
        cross = np.eye(4) * t + a
        target = np.diag(t + v) + a + c
        np.testing.assert_allclose(mu, cross @ np.linalg.solve(obs, y), atol=1e-13)
        np.testing.assert_allclose(
            sd**2, np.diag(target - cross @ np.linalg.solve(obs, cross)), atol=1e-13
        )


def test_sim() -> None:
    old.checks()
    p, pd, b, _ = generate(50, 100, 0, 1)
    y, d, _, _ = generate(50, 100, 0, 0)
    assert np.array_equal(y, generate(50, 100, 0, 0)[0])
    assert not np.array_equal(p, y[:, :, :6])
    q, _ = hierarchical(p, pd, b, y[:, :, :6], d)
    y[:, :, 6] = -9
    assert np.array_equal(q, hierarchical(p, pd, b, y[:, :, :6], d)[0])
    for s in [0, 1, 2, 48, 60]:
        v, pars = group(s, 100, 7)
        assert (v[:, 0] <= v[:, 1]).all() and (pars >= 0).all()
    print("posterior, determinism, holdout, controls OK")


if __name__ == "__main__":
    test_dense()
    test_sim()
