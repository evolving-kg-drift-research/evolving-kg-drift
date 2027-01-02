"""Bounded CPU producers. Each worker owns consecutive jobs and one pipe."""
from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from multiprocessing import get_context
from typing import Any

import engine_p3 as engine
import numpy as np


def worker_count(models: int, free_gib: float, max_workers: int = 3) -> int:
    if (type(models) is not int or not 1 <= models <= 7 or
            type(max_workers) is not int or not 1 <= max_workers <= 6 or
            type(free_gib) not in (int, float) or not 2 <= free_gib < float("inf")):
        raise ValueError("Invalid pilot capacity")
    # Reserve headroom for spawned Python, the graph, and pipe buffers.
    return min(models, max_workers, max(1, int((free_gib - 2.0) / 0.45)))


def produce(tx: Any, jobs: list[engine.Job], epochs: int) -> None:
    with tx:
        start = time.perf_counter()
        generators = [engine.schedule(job, epochs) for job in jobs]
        initial = [engine.init(job) for job in jobs]
        tx.send((-1, initial, start, time.perf_counter()))
        del initial
        for epoch in range(epochs):
            start = time.perf_counter()
            batch = np.stack([next(g) for g in generators])
            tx.send((epoch, batch, start, time.perf_counter()))


@contextmanager
def stream(
    jobs: list[engine.Job], epochs: int, workers: int, gate: Callable[[], Any],
) -> Iterator[Any]:
    if not 1 <= workers <= min(6, len(jobs)) or not 1 <= epochs <= 400:
        raise ValueError("Invalid producer limits")
    ctx = get_context("spawn")
    procs, readers = [], []
    intervals: list[list[float]] = []

    def receive(index: int) -> list[Any]:
        rows = []
        for rx in readers:
            deadline = time.monotonic() + 180
            while not rx.poll(2):
                gate()
                if time.monotonic() >= deadline:
                    raise TimeoutError("No producer progress")
            epoch, data, start, end = rx.recv()
            if epoch != index or not start <= end:
                raise RuntimeError("Producer epoch or timer mismatch")
            intervals.append([index, start, end])
            rows.append(data)
        return rows

    def batches() -> Iterator[np.ndarray]:
        for epoch in range(epochs):
            yield np.concatenate(receive(epoch), axis=0)

    try:
        for i in range(workers):
            gate()
            group = jobs[i * len(jobs) // workers:(i + 1) * len(jobs) // workers]
            rx, tx = ctx.Pipe(duplex=False)
            readers.append(rx)
            with tx:
                proc = ctx.Process(target=produce, args=(tx, group, epochs))
                proc.start()
                procs.append(proc)
        initial = [row for group in receive(-1) for row in group]
        gate()
        yield initial, batches(), intervals
        for proc in procs:
            proc.join(30)
            if proc.exitcode != 0:
                raise RuntimeError("Failed pilot producer")
    finally:
        for rx in readers:
            rx.close()
        for proc in procs:
            if proc.is_alive():
                proc.terminate()
            proc.join()
