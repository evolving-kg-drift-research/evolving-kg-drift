"""Validate slot-level equivalence, then compare 400 continuous and streamed epochs."""

from __future__ import annotations

import json
from time import perf_counter

import numpy as np
import run_a1_screening as a
from backend import schedule, train
from device import session
from paired import windows
from representative import KEYS, low_priority, pair
from verify_fixture import GRAPH, SEEDS, digest, fixture


def original(graphs: tuple, seed: int, domain: str, epochs: int) -> list[np.ndarray]:
    return [
        schedule(edges, n, epochs, a.SplitStream(seed, domain, list(range(n))))
        for n, edges in graphs
    ]


def streamed(
    graphs: tuple, seed: int, domain: str, epochs: int, width: int
) -> list[np.ndarray]:
    result: list[list[np.ndarray]] = [[], []]
    for arm, x in windows(graphs, seed, domain, epochs, width):
        result[arm].append(x)
    return [np.concatenate(v) for v in result]


def main() -> None:
    low_priority()
    dense = (2, [(h, 0, t) for h in range(2) for t in range(2)])
    cases = [
        pair(0),
        pair(1),
        (dense, (6, GRAPH)),
        ((6, GRAPH), dense),
        ((1, [(0, 0, 0)]), dense),
    ]
    checked = 0
    for graphs in cases:
        for seed in SEEDS:
            ref = original(graphs, seed, "validation", 5)
            for width in (1, 2, 5):
                for x, y in zip(
                    ref, streamed(graphs, seed, "validation", 5, width), strict=True
                ):
                    np.testing.assert_array_equal(x, y)
                    checked += len(x) * x.shape[1]
    timings = {}
    for k in (0, 1):
        graphs = pair(k)
        times = []
        for j in range(6):
            row = {}
            for name in ("old", "paired") if j % 2 == 0 else ("paired", "old"):
                start = perf_counter()
                args = (graphs, *KEYS[j], 10)
                values = original(*args) if name == "old" else streamed(*args, 2)
                row[name] = perf_counter() - start
                if len(row) == 1:
                    prior = values
                else:
                    for x, y in zip(prior, values, strict=True):
                        np.testing.assert_array_equal(x, y)
            times.append(row)
        timings[k] = times
    inputs, ref = fixture(GRAPH, 6, 400)
    with session() as ws:
        for engine in ("numba", "cuda"):
            e, r, s = inputs
            losses = []
            for first in range(0, 400, 17):
                e, r, epoch_loss = train(
                    e,
                    r,
                    s[:, first : first + 17],
                    backend=engine,
                    workspace=ws if engine == "cuda" else None,
                )
                losses.append(epoch_loss)
            if digest((e, r, np.concatenate(losses, axis=1))) != digest(ref):
                raise RuntimeError(engine)
    print(json.dumps(dict(checked=checked, times=timings, sha400=digest(ref))))


if __name__ == "__main__":
    main()
