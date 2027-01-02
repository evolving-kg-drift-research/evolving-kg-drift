"""A1 GPU execution. One model per CUDA block. No shared RNG or global backend patches."""

from __future__ import annotations

import hashlib
import sys
import time
from contextlib import ExitStack, contextmanager
from collections.abc import Iterator
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np
import run_a1_screening as a
from run_a1_screening import require

MIB = 1024**2
KERNEL = Path(__file__).resolve().parent.parent / "M2-GPU12-20261220/transe.cu"
CHUNK = 4096
WORKERS = 6
BATCH = 36


@dataclass
class Job:
    ids: list[str]
    labels: list[str]
    edges: list[tuple[int, int, int]]
    seed: int
    domain: str


def job(g: dict[str, Any], seed: int, domain: str) -> Job:
    ids = g["entities"]
    ent = {e: i for i, e in enumerate(ids)}
    rel = g["relations"]
    require(rel == {r: i for i, r in enumerate(sorted(rel))}, "relation order")
    return Job(
        ids,
        sorted(rel),
        [(ent[h], rel[r], ent[t]) for h, r, t in g["triples"]],
        seed,
        domain,
    )


def init(j: Job) -> tuple[np.ndarray, np.ndarray]:
    return (
        np.array([a._id_vector(j.seed, j.domain, "entity", e) for e in j.ids]),
        np.array([a._id_vector(j.seed, j.domain, "relation", r) for r in j.labels]),
    )


def schedule(j: Job, epochs: int) -> Iterator[np.ndarray]:
    """Same draws as SplitStream including rejection and the 100-attempt cap."""
    n = len(j.ids)
    rng = a.SplitStream(j.seed, j.domain, list(range(n)))
    positive = set(j.edges)
    require(len(positive) == len(j.edges) > 0, "malformed graph")
    side = rng.side.random
    propose = rng.proposals.getrandbits
    reset = rng.draw.seed
    bits = rng.draw.getrandbits
    width = n.bit_length()
    for _ in range(epochs):
        order = j.edges.copy()
        rng.shuffle(order)
        slots = np.empty((len(order), 5), np.int32)
        flat = memoryview(slots.reshape(-1))
        for i, (h, r, t) in enumerate(order):
            reset(propose(128))
            head = side() < 0.5
            for _ in range(100):
                c = bits(width)
                while c >= n:
                    c = bits(width)
                if (
                    c != (h if head else t)
                    and ((c, r, t) if head else (h, r, c)) not in positive
                ):
                    break
            else:
                c = -1
            p = 5 * i
            flat[p] = h
            flat[p + 1] = r
            flat[p + 2] = t
            flat[p + 3] = head
            flat[p + 4] = c
        yield slots


def _producer(pipe: Any, jobs: list[Job], epochs: int) -> None:
    try:
        streams = [schedule(j, epochs) for j in jobs]
        pipe.send(list(map(init, jobs)))
        for i in range(epochs):
            pipe.send((i, np.stack([next(stream) for stream in streams])))
    finally:
        pipe.close()


@contextmanager
def stream(jobs: list[Job], epochs: int, workers: int) -> Iterator[Any]:
    """Bounded pipes overlap next epoch sampling with GPU computation."""
    if not workers:
        generators = [schedule(j, epochs) for j in jobs]
        yield (
            list(map(init, jobs)),
            (np.stack([next(it) for it in generators]) for _ in range(epochs)),
        )
        return
    ctx = get_context("spawn")
    procs = []
    readers = []
    try:
        width = (len(jobs) + workers - 1) // workers
        for i in range(0, len(jobs), width):
            rx, tx = ctx.Pipe(duplex=False)
            proc = ctx.Process(target=_producer, args=(tx, jobs[i : i + width], epochs))
            proc.start()
            tx.close()
            readers.append(rx)
            procs.append(proc)
        initial = [row for rx in readers for row in rx.recv()]

        def windows() -> Iterator[np.ndarray]:
            for i in range(epochs):
                parts = [rx.recv() for rx in readers]
                require(all(idx == i for idx, _ in parts), "window ordering")
                yield np.concatenate([x for _, x in parts], axis=0)

        yield initial, windows()
        for proc in procs:
            proc.join(30)
            require(proc.exitcode == 0, "producer failure")
    finally:
        for rx in readers:
            rx.close()
        for proc in procs:
            if proc.is_alive():
                proc.terminate()
            proc.join()


def workspace(ne: int, nr: int, edges: int) -> int:
    # One resident weight pair, one epoch of slots and one FP64 loss per model.
    return (ne + nr) * 64 * 8 + edges * 5 * 4 + 8


def capacity(ne: int, nr: int, edges: int, free: int) -> int:
    require(min(ne, nr, edges) > 0, "empty batch")
    budget = min(2048 * MIB, free - 768 * MIB)
    count = min(
        BATCH,
        budget // workspace(ne, nr, edges),
        (2**31 - 1) // max(ne * 64, nr * 64, edges * 5),
    )
    require(count > 0, "insufficient memory or offset overflow")
    return count


def kernel_source() -> bytes:
    # Only the partial loss crosses launches. A model still executes SGD steps in order.
    raw = KERNEL.read_bytes()
    old = b"double total = 0.;"
    end = b"if ((k+1)%edges == 0)"
    require(raw.count(old) == raw.count(end) == 1, "unexpected historical kernel")
    return raw.replace(old, b"double total = start ? loss[0] : 0.;").replace(
        end, b"if (!i && k+1 == stop && stop < edges) loss[0] = total;\n        " + end
    )


@contextmanager
def gpu() -> Iterator[Any]:
    from device import check, cu, nvrtc

    require(sys.version_info[:2] == (3, 12), "use CPython 3.12 for bit parity")
    check(cu.cuInit(0))
    dev = check(cu.cuDeviceGet(0))
    prog = check(nvrtc.nvrtcCreateProgram(kernel_source(), b"external.cu", 0, [], []))
    try:
        opts = [
            b"--gpu-architecture=compute_86",
            b"--fmad=false",
            b"--prec-div=true",
            b"--prec-sqrt=true",
            b"--ftz=false",
        ]
        check(nvrtc.nvrtcCompileProgram(prog, len(opts), opts))
        ptx = bytes(check(nvrtc.nvrtcGetPTXSize(prog)))
        check(nvrtc.nvrtcGetPTX(prog, ptx))
    finally:
        check(nvrtc.nvrtcDestroyProgram(prog))
    with ExitStack() as stack:
        ctx = check(cu.cuCtxCreate(0, dev))
        stack.callback(lambda: check(cu.cuCtxDestroy(ctx)))
        mod = check(cu.cuModuleLoadData(np.frombuffer(ptx, dtype=np.uint8).ctypes.data))
        stack.callback(lambda: check(cu.cuModuleUnload(mod)))
        yield check(cu.cuModuleGetFunction(mod, b"train"))


def free_bytes() -> int:
    from device import cu

    status, free, _ = cu.cuMemGetInfo()
    require(int(status) == 0, "CUDA memory query")
    return int(free)


def train(
    kernel: Any,
    jobs: list[Job],
    epochs: int,
    workers: int = WORKERS,
    chunk: int = CHUNK,
) -> tuple[Any, ...]:
    from device import check, cu

    start = time.perf_counter()
    m = len(jobs)
    require(
        m > 0 and epochs > 0 and 0 < chunk <= CHUNK and 0 <= workers <= WORKERS,
        "limits",
    )
    sizes = {(len(j.ids), len(j.labels), len(j.edges)) for j in jobs}
    require(
        len(sizes) == 1 and len({(j.domain, j.seed) for j in jobs}) == m,
        "batch mismatch or recycled domain",
    )
    ne, nr, edges = sizes.pop()
    free = free_bytes()
    require(m <= capacity(ne, nr, edges, free), "batch too large")
    peak = workspace(ne, nr, edges) * m
    digests = [hashlib.sha256() for _ in jobs]
    loss = np.empty((epochs, m), np.float64)
    wait = compute = longest = 0.0
    with ExitStack() as stack:

        def alloc(size: int) -> int:
            ptr = check(cu.cuMemAlloc(size))
            stack.callback(lambda: check(cu.cuMemFree(ptr)))
            return int(ptr)

        initial, it = stack.enter_context(stream(jobs, epochs, workers))
        e, r = (np.stack(part) for part in zip(*initial, strict=True))
        del initial
        de, dr, ds, dl = map(alloc, [e.nbytes, r.nbytes, m * edges * 20, 8 * m])
        for ptr, x in ((de, e), (dr, r)):
            check(cu.cuMemcpyHtoD(ptr, x.ctypes.data, x.nbytes))
        init_s = time.perf_counter() - start
        for ep in range(epochs):
            tick = time.perf_counter()
            slots = next(it)
            wait += time.perf_counter() - tick
            require(
                slots.shape == (m, edges, 5)
                and slots.dtype == np.int32
                and slots.flags.c_contiguous,
                "slot layout",
            )
            for col, lim in enumerate((ne, nr, ne, 2, ne)):
                require(
                    slots[:, :, col].min() >= (-1 if col == 4 else 0)
                    and slots[:, :, col].max() < lim,
                    "slot range",
                )
            for h, s in zip(digests, slots, strict=True):
                h.update(memoryview(s))
            check(cu.cuMemcpyHtoD(ds, slots.ctypes.data, slots.nbytes))
            for first in range(0, edges, chunk):
                t = time.perf_counter()
                args = [np.asarray(x, np.uint64) for x in (de, dr, ds, dl)]
                args.extend(
                    np.asarray(x, np.int32)
                    for x in (ne, nr, 1, edges, first, min(edges, first + chunk))
                )
                params = np.array([x.ctypes.data for x in args], dtype=np.uint64)
                check(
                    cu.cuLaunchKernel(
                        kernel, m, 1, 1, 64, 1, 1, 0, 0, params.ctypes.data, 0
                    )
                )
                check(cu.cuCtxSynchronize())
                dt = time.perf_counter() - t
                require(dt < 1.5, "launch wall time unsafe for WDDM")
                longest = max(longest, dt)
                compute += dt
            check(cu.cuMemcpyDtoH(loss[ep].ctypes.data, dl, 8 * m))
        for ptr, x in ((de, e), (dr, r)):
            check(cu.cuMemcpyDtoH(x.ctypes.data, ptr, x.nbytes))
        require(all(np.isfinite(x).all() for x in (e, r, loss)), "non-finite training")
    return (
        e,
        r,
        loss.T.copy(),
        dict(
            seconds=time.perf_counter() - start,
            init_s=init_s,
            models=m,
            edges=edges,
            epochs=epochs,
            free=free,
            workspace=peak,
            host_wait_s=wait,
            cuda_s=compute,
            max_launch_s=longest,
            schedules=[h.hexdigest() for h in digests],
        ),
    )
