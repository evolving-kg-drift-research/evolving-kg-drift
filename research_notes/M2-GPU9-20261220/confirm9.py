"""Contrasts at the actual width with 10 windows per input and reversed ordering."""

from __future__ import annotations

import time

from lab9 import LabPool, check, isolate, prepare, source, write
from matrix9 import consume


def main() -> None:
    isolate()
    specs = prepare(source(), 0)[0]
    runs = []
    cells = [(3, 2), (3, 8), (6, 2)]
    for w, p in cells + cells[::-1]:
        with LabPool(w, p) as sampler:
            consume(sampler.stream_block(specs, 1, 1), 1)
            tick = time.perf_counter()
            sha = consume(sampler.stream_block(specs, 50, 10), 5)
            duration = time.perf_counter() - tick
            runs.append(dict(workers=w, prefetch=p, seconds=duration, sha=sha))
            check(sha == runs[0]["sha"], "confirmation parity")
            print(w, p, duration, flush=True)
    write("confirm.json", dict(epochs=50, width=10, runs=runs))


if __name__ == "__main__":
    main()
