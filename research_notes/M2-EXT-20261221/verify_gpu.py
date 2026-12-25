"""Synthetic tests only. CUDA required. No output artifacts."""

from __future__ import annotations

import hashlib
import numpy as np
from engine import gpu, init, job, schedule, train, capacity, MIB
from external import a, graph, require
from backend import schedule as reference, train as legacy


def verify() -> None:
    g = graph(
        [
            ("a", "r", "a"),
            ("b", "r", "a"),
            ("a", "s", "b"),
            ("c", "r", "a"),
            ("c", "s", "b"),
            ("b", "s", "c"),
        ]
    )
    jobs = [
        job(g, seed, "fixture|" + str(side)) for seed in a.SEEDS for side in range(2)
    ]
    require(capacity(45038, 11, 95519, 3400 * MIB) == 36, "large batch")
    e, r = map(np.stack, zip(*(init(j) for j in jobs), strict=True))
    expected = []
    for j in jobs:
        slots = reference(
            j.edges,
            len(j.ids),
            400,
            a.SplitStream(j.seed, j.domain, list(range(len(j.ids)))),
        )
        np.testing.assert_array_equal(slots, np.stack(list(schedule(j, 400))))
        expected.append(slots)
    require(not np.array_equal(expected[0], expected[1]), "shared RNG")
    slots = np.stack(expected)
    h = hashlib.sha256()
    with gpu() as kernel:
        for epochs in (1, 10, 100, 400):
            cpu = legacy(e, r, slots[:, :epochs], backend="numba")
            out = train(kernel, jobs, epochs, workers=0, chunk=4)
            for x, y in zip(cpu, out[:3], strict=True):
                require(x.tobytes() == y.tobytes(), "CPU / CUDA mismatch")
                h.update(y.tobytes())
            if epochs == 400:
                for i, j in enumerate(jobs):
                    _, _, ee, rr = a.train_worker(("fixture", g, j.seed, j.domain))
                    require(
                        ee.tobytes() == out[0][i].tobytes()
                        and rr.tobytes() == out[1][i].tobytes(),
                        "historical worker mismatch",
                    )
            print("PASS", epochs, flush=True)
        solo = train(kernel, jobs[:1], 400, workers=1, chunk=4096)
        require(
            all(
                x[:1].tobytes() == y.tobytes()
                for x, y in zip(cpu, solo[:3], strict=True)
            ),
            "worker/launch parity",
        )
        print("digest", h.hexdigest(), flush=True)


if __name__ == "__main__":
    verify()
