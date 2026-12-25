"""Synthetic sized fixture. No project data loaded. Run from a fresh Python process."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from typing import Any


def low_priority() -> None:
    # Local to benchmark processes on this i5-12450H. Never retarget ROLE48.
    if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), 0x55):
        raise OSError("Benchmark requires logical processors 0,2,4,6")
    if not ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000):
        raise OSError("Unable to set own below-normal priority")


if __name__ in ("__main__", "__mp_main__"):
    low_priority()

import numpy as np  # noqa: E402
import run_a1_screening as a  # noqa: E402

SHAPES = [(296, 291), (599, 586), (876, 874)]
KEYS = [(seed, f"gpu42-synthetic-{i}") for i in range(7) for seed in (13, 37, 101)]
EPOCHS = 8
WIDTH = 2


def graph(n: int, m: int, offset: int = 0) -> list[tuple[int, int, int]]:
    # Cover every vertex, then add hub edges, with eight synthetic relations.
    edges = [(offset + i, i % 8, offset + (i + 1) % n) for i in range(0, n, 2)]
    rng = random.Random(n)
    while len(edges) < m:
        edge = (
            offset + rng.randrange(5),
            rng.randrange(8),
            offset + rng.randrange(5, n),
        )
        if edge not in edges:
            edges.append(edge)
    return sorted(edges)


def pair(k: int) -> tuple:
    n, m = SHAPES[k]
    p, q = SHAPES[k + 1]
    edges = graph(n, m)
    return ((n, edges), (p, sorted(edges + graph(p - n, q - m, n))))


def init(n: int, seed: int, domain: str) -> Any:
    entities = {f"e{i}": i for i in range(n)}
    relations = {f"r{i}": i for i in range(8)}
    cfg = a.TransEConfig(
        seed=seed,
        dimension=64,
        margin=2.0,
        learning_rate=0.01,
        epochs=EPOCHS,
        batch_size=1,
    )
    model = a.TransEModel(entities, relations, cfg)
    model.entity_embeddings = [
        a._id_vector(seed, domain, "entity", key) for key in entities
    ]
    model.relation_embeddings = [
        a._id_vector(seed, domain, "relation", key) for key in relations
    ]
    return model


def digest(e: Any, r: Any, loss: Any) -> str:
    sha = hashlib.sha256()
    for arr in (e, r, loss):
        x = np.asarray(arr, dtype=np.float64)
        if not np.isfinite(x).all():
            raise ValueError("Nonfinite output")
        sha.update(x.tobytes())
    return sha.hexdigest()


def worker(spec: tuple) -> tuple:
    mode, k, idx = spec
    seed, domain = KEYS[idx]
    graphs = pair(k)
    if mode == "python":
        out = []
        for n, edges in graphs:
            m = init(n, seed, domain)
            rng = a.SplitStream(seed, domain, list(range(n)))
            pos = set(edges)
            losses = [m.train_epoch(edges, rng, pos) for _ in range(EPOCHS)]
            out.append(digest(m.entity_embeddings, m.relation_embeddings, losses))
    else:
        from backend import train
        from paired import windows

        tables = []
        loss: list[list[Any]] = [[], []]
        for n, _ in graphs:
            m = init(n, seed, domain)
            tables.append(
                (np.array([m.entity_embeddings]), np.array([m.relation_embeddings]))
            )
        for arm, s in windows(graphs, seed, domain, EPOCHS, WIDTH):
            e, r, v = train(*tables[arm], s[None], backend="numba")
            tables[arm] = (e, r)
            loss[arm].append(v[0])
        out = [digest(*tables[i], np.concatenate(loss[i])) for i in range(2)]
    return os.getpid(), out


def cuda(k: int, ws: Any) -> tuple:
    from backend import train
    from paired import windows

    graphs = pair(k)
    tables = []
    for n, _ in graphs:
        models = [init(n, *key) for key in KEYS]
        tables.append(
            (
                np.array([m.entity_embeddings for m in models]),
                np.array([m.relation_embeddings for m in models]),
            )
        )
        del models
    streams = [windows(graphs, *key, EPOCHS, WIDTH) for key in KEYS]
    loss: list[list[Any]] = [[], []]
    schedule_s = update_s = 0.0
    for _ in range(2 * ((EPOCHS + WIDTH - 1) // WIDTH)):
        start = time.perf_counter()
        batch = [next(it) for it in streams]
        arm = batch[0][0]
        if any(i != arm for i, _ in batch):
            raise RuntimeError("Window mismatch")
        s = np.stack([x for _, x in batch])
        middle = time.perf_counter()
        e, r, v = train(*tables[arm], s, workspace=ws)
        tables[arm] = (e, r)
        loss[arm].append(v)
        schedule_s += middle - start
        update_s += time.perf_counter() - middle
    results = [
        [
            digest(e[j], r[j], np.concatenate([v[j] for v in loss[i]]))
            for i, (e, r) in enumerate(tables)
        ]
        for j in range(len(KEYS))
    ]
    return results, dict(
        workspace=ws.capacity, schedule_s=schedule_s, update_s=update_s
    )


def warm(mode: str, barrier: Any) -> None:
    low_priority()
    if mode == "numba":
        from backend import train

        arr = np.zeros((1, 2, 64), np.float64)
        train(arr, arr, np.zeros((1, 1, 1, 5), np.int32), backend="numba")
    barrier.wait(timeout=150)


def ping() -> int:
    return os.getpid()


def main() -> None:
    from contextlib import ExitStack
    from device import session
    from backend import train

    log: dict[str, Any] = {}
    hashes = {}
    for mode, count in (("python", 10), ("numba", 2), ("cuda", 1)):
        runs = []
        log[mode] = runs
        start = time.perf_counter()
        with ExitStack() as stack:
            if mode == "cuda":
                ws = stack.enter_context(session())
                arr = np.zeros((1, 2, 64), np.float64)
                train(arr, arr, np.zeros((1, 1, 1, 5), np.int32), workspace=ws)
            else:
                ctx = get_context("spawn")
                pool = stack.enter_context(
                    ProcessPoolExecutor(
                        count,
                        mp_context=ctx,
                        initializer=warm,
                        initargs=(mode, ctx.Barrier(count)),
                    )
                )
                futures = [pool.submit(ping) for _ in range(count)]
                for f in futures:
                    f.result()
            log[mode + "_setup_s"] = time.perf_counter() - start
            for k in (0, 1, 1, 0):
                start = time.perf_counter()
                if mode == "cuda":
                    results, stats = cuda(k, ws)
                else:
                    rows = list(
                        pool.map(worker, [(mode, k, i) for i in range(len(KEYS))])
                    )
                    results = [row[1] for row in rows]
                    stats = {"workers": len({row[0] for row in rows})}
                elapsed = time.perf_counter() - start
                h = hashlib.sha256(json.dumps(results).encode()).hexdigest()
                if h != hashes.setdefault(k, h):
                    raise RuntimeError((mode, k, "mismatch"))
                runs.append(dict(k=k, seconds=elapsed, **stats))
                print(mode, runs[-1], flush=True)
    print(json.dumps(dict(runs=log, hashes=hashes)))


if __name__ == "__main__":
    main()
