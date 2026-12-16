from __future__ import annotations

import numpy as np
import pytest
from controls import cross_degree, extension, relation_shift


@pytest.mark.parametrize("skew", [True, False])
@pytest.mark.parametrize("n", [2, 3, 8, 13])
def test_capacity(n: int, skew: bool) -> None:
    full = n*(n-1)
    counts = {"x": full, "y": full}
    edges, used = extension(n, counts, skew, "cal/A/1", retries=0)
    assert used == 2*full-(n+1)//2
    assert set(edges) == {(h, r, t) for r in counts for h in range(n) for t in range(n) if h != t}
    assert extension(n, counts, skew, "eval/A/1") == extension(n, {"y": full, "x": full}, skew, "eval/A/1")


@pytest.mark.parametrize("delta", [{"x": -1, "y": 5}, {"x": 1}, {"x": 13}])
def test_reject(delta: dict[str, int]) -> None:
    with pytest.raises(ValueError, match="INFEASIBLE"):
        extension(4, delta, False, "cal")


def test_rotation() -> None:
    q = np.array([[0., 1.], [-1., 0.]])
    x = np.array([[1., 2.], [0., 4.]])
    np.testing.assert_allclose(relation_shift(x, x @ q.T, q), [0., 0.])
    np.testing.assert_allclose(relation_shift(x, x @ q.T + [3, 4], q), [5., 5.])
    with pytest.raises(ValueError):
        relation_shift(x, x, q*2)


def test_degree_standardization() -> None:
    k = np.repeat(np.arange(3), 3)
    x = np.arange(9)
    assert cross_degree(x, x-50*k, k) == pytest.approx(1.)
    with pytest.raises(ValueError):
        cross_degree(x, k, k)
