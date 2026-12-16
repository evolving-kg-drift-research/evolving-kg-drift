"""Dev-only regression for M2-B1-001, independent of Python's hash randomization."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("seed", ["0", "37"])
def test_positive_hashes(seed: str) -> None:
    here = Path(__file__).resolve().parent
    subprocess.run(
        [sys.executable, "-B", "-c", """
import replay
import json
import numpy as np
c = replay.contract
specs, binding = c.inputs()
c.check(binding["config_hash"] == replay.BINDING, "historical code")
def test_graphs(out):
    for left in c.PAIRS:
        key = left, 'random', 'A', 0
        with np.load(out / c.path_for(key), allow_pickle=False) as f:
            expected = json.loads(str(f["meta"]))
        graphs, actual = c.plan(specs, key)
        actual["coupling"] = c.coupling(graphs, actual["domains"]["6_base"])
        c.check(actual == expected, "Graph/domain binding")
    return {}
replay.verify_b1.verify = test_graphs
replay.replay()
"""],
        cwd=here,
        env=dict(os.environ, PYTHONHASHSEED=seed),
        check=True,
    )
