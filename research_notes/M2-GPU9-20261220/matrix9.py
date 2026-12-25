"""Fixed input, warm pools, paired repeats. Timing includes reassembly and digest."""

from __future__ import annotations

import hashlib
import time
from random import Random

from lab9 import LabPool, check, isolate, prepare, source, write


def consume(stream: object, n: int) -> str:
    import numpy as np

    h = hashlib.sha256()
    windows = 0
    for step, arm, w, parts in stream:
        chunk = np.empty((21, w, parts[0][1].shape[2], 5), np.int32)
        for sl, arr in parts:
            chunk[sl] = arr
        h.update(f"{step}:{arm}:{w}:".encode())
        h.update(chunk.tobytes())
        windows += 1
    check(windows == 2 * n, "window count")
    return h.hexdigest()


def main() -> None:
    isolate()
    from backend import schedule
    from run_a1_screening import SplitStream
    from sampling7 import pair_windows
    import numpy as np

    spec, _, _ = prepare(source(), 0)
    epochs = 10
    # Independently reproduce A1 sampling in each arm, then restore the emission order.
    refs = [
        [
            schedule(edges, n, epochs, SplitStream(seed, domain, list(range(n))))
            for n, edges in g
        ]
        for seed, domain, g, _ in spec
    ]
    seed, domain, pair, _ = spec[0]
    order = [i for i, _ in pair_windows(pair, seed, domain, epochs, 1)]

    def oracle():
        pos = [0, 0]
        for step, arm in enumerate(order):
            arr = np.stack([row[arm][pos[arm] : pos[arm] + 1] for row in refs])
            pos[arm] += 1
            yield step, arm, 1, [(slice(None), arr)]

    expected = consume(oracle(), epochs)
    print("Oracle", expected, flush=True)
    cells = [(w, p) for w in (3, 4, 6) for p in (2, 4, 8)]
    Random(13).shuffle(cells)
    rows = []
    for w, p in cells:
        start = time.perf_counter()
        with LabPool(w, p) as sampler:
            consume(sampler.stream_block(spec, 1, 1), 1)
            warm = time.perf_counter() - start
            samples = []
            for _ in range(3):
                tick = time.perf_counter()
                got = consume(sampler.stream_block(spec, epochs, 1), epochs)
                elapsed = time.perf_counter() - tick
                check(got == expected, "slot digest")
                check(
                    len({r["pid"] for r in sampler.last_worker_stats}) == w,
                    "worker count",
                )
                samples.append(
                    dict(
                        seconds=elapsed,
                        cpu_s=sum(r["cpu_s"] for r in sampler.last_worker_stats),
                        sha=got,
                    )
                )
        rows.append(dict(workers=w, prefetch=p, warm_s=warm, runs=samples))
        print(w, p, [round(s["seconds"], 3) for s in samples], flush=True)
    write("matrix.json", dict(epochs=epochs, width=1, oracle=expected, rows=rows))


if __name__ == "__main__":
    main()
