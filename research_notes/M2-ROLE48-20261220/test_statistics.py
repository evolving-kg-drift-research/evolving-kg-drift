from __future__ import annotations

import numpy as np
import analysis as s


def test_registered_permutation_and_intervals() -> None:
    rng = np.random.default_rng(51)
    means = rng.normal(size=(8, 48, 7, 3))
    n = np.array([[250, 33, 13]] * 4 + [[516, 60, 23]] * 4)
    hits = rng.binomial(n[:, None, None, None, :], 0.05, size=(8, 48, 7, 5, 3))
    means[:2, :, 6] += 9
    hits[:2, :, 6, 3, :] = n[:2, None, :]
    result = s.summary(means, hits)
    assert result["primary"][0]["status"] == "REPLICATED"
    assert len(result["cells"]) == 120 and len(result["effects"]) == 480
    assert result["cells"][9]["status"] == "INCONCLUSIVE"
    assert result["cells"][0]["n"] == 12000
    for r in result["effects"]:
        if r["method"] == "B1" and r["contrast"] in ("vs_B1", "interaction"):
            assert r["estimate"] == 0
