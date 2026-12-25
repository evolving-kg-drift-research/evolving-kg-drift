"""Overlap exactly one next block's topology and ID-salted tables with sampling."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from time import perf_counter
from typing import Any

from lab9 import LabPool, check, isolate, prepare, source, write
from matrix9 import consume


def stage(data: tuple, index: int) -> tuple:
    isolate()
    return prepare(data, index)


def pipeline(
    executor: ProcessPoolExecutor, data: tuple, sampler: LabPool, ahead: bool
) -> dict[str, Any]:
    from gpu5 import digest
    from run_a1_screening import sha256_json

    start = perf_counter()
    future = executor.submit(stage, data, 0)
    proof = []
    waiting = []
    for i in range(2):
        tick = perf_counter()
        specs, edges, tables = future.result()
        waiting.append(perf_counter() - tick)
        if not i and ahead:
            future = executor.submit(stage, data, 1)
        hashes = [digest(x) for table in tables for x in table]
        slots = consume(sampler.stream_block(specs, 10, 1), 10)
        proof.append(dict(index=i, tables=hashes, slots=slots, edges=edges))
        if not i and not ahead:
            future = executor.submit(stage, data, 1)
    return dict(
        ahead=ahead,
        seconds=perf_counter() - start,
        wait=waiting,
        sha=sha256_json(proof),
        proof=proof,
    )


def main() -> None:
    isolate()
    data = source()
    rows = []
    with (
        ProcessPoolExecutor(
            1, mp_context=get_context("spawn"), initializer=isolate
        ) as executor,
        LabPool(3, 2) as sampler,
    ):
        specs, _, _ = executor.submit(stage, data, 0).result()
        consume(sampler.stream_block(specs, 1, 1), 1)
        for flag in (False, True, True, False, False, True):
            row = pipeline(executor, data, sampler, flag)
            rows.append(row)
            check(row["proof"] == rows[0]["proof"], "cross-block parity")
            print(flag, row["seconds"], row["wait"], flush=True)
    write("ahead.json", dict(workers=3, prefetch=2, epochs=10, width=1, runs=rows))


if __name__ == "__main__":
    main()
