"""GPU.7.1: Bounded parallel SplitStream negative sampling with exact parity."""

from __future__ import annotations

import os
import queue
import time
import traceback
from collections.abc import Iterator, Sequence
from multiprocessing import get_context
from typing import Any

import numpy as np

from representative import low_priority

Edge = tuple[int, int, int]
Graph = tuple[int, list[Edge]]
PairSpec = tuple[int, str, tuple[Graph, Graph], tuple[int, int]]
WorkerChunk = tuple[slice, np.ndarray]
WindowItem = tuple[int, int, int, list[WorkerChunk]]


def pair_windows(
    pair: tuple[Graph, Graph], seed: int, domain: str, epochs: int, width: int
) -> Iterator[tuple[int, np.ndarray]]:
    """Bit-exact fast path of paired.windows preserving SplitStream RNG order."""
    from run_a1_screening import SplitStream

    if not 0 < width <= epochs or len(pair) != 2:
        raise ValueError("Invalid window")
    streams = []
    pos_sets: list[set[int]] = []
    n_list: list[int] = []
    nr_list: list[int] = []
    nr_n_list: list[int] = []
    shifts: list[int] = []
    edges_list: list[list[Edge]] = []
    sizes: list[int] = []
    buffers: list[np.ndarray] = []
    views: list[memoryview] = []
    write_pos: list[int] = [0, 0]
    ep_counters: list[int] = [0, 0]
    j_counters: list[int] = [0, 0]
    orders: list[list[Edge] | None] = [None, None]

    for n, edges in pair:
        if not (0 < n < 2**31 and edges) or any(
            not (0 <= h < n and 0 <= t < n and 0 <= r < 2**31) for h, r, t in edges
        ):
            raise ValueError("Invalid graph")
        nr = max(r for _, r, _ in edges) + 1
        nr_n = nr * n
        pos_keys = {(h * nr + r) * n + t for h, r, t in edges}
        m = len(edges)
        buf = np.empty(width * m * 5, np.int32)
        streams.append(SplitStream(seed, domain, list(range(n))))
        pos_sets.append(pos_keys)
        n_list.append(n)
        nr_list.append(nr)
        nr_n_list.append(nr_n)
        shifts.append(32 - n.bit_length())
        edges_list.append(edges)
        sizes.append(m)
        buffers.append(buf)
        views.append(memoryview(buf))

    common = streams[0]
    side_random = common.side.random
    prop_bits = common.proposals.getrandbits
    draw_seed = common.draw.seed
    draw_bits = common.draw.getrandbits
    shuffles = (streams[0].shuffle, streams[1].shuffle)

    total_steps = epochs * max(sizes[0], sizes[1])
    for _ in range(total_steps):
        head = 1 if side_random() < 0.5 else 0
        draw_seed(prop_bits(128))
        words: list[int] = []
        n_words = 0

        for arm in (0, 1):
            ep = ep_counters[arm]
            if ep >= epochs:
                continue
            j = j_counters[arm]
            if j == 0:
                order = edges_list[arm].copy()
                shuffles[arm](order)
                orders[arm] = order
            order = orders[arm]
            assert order is not None
            h, r, t = order[j]
            n = n_list[arm]
            nr = nr_list[arm]
            nr_n = nr_n_list[arm]
            shift = shifts[arm]
            pos_keys = pos_sets[arm]

            idx = 0
            attempts = 0
            chosen = -1
            if head:
                rt_key = r * n + t
                while attempts < 100:
                    if idx == n_words:
                        words.append(draw_bits(32))
                        n_words += 1
                    c = words[idx] >> shift
                    idx += 1
                    if c >= n:
                        continue
                    attempts += 1
                    if c != h and (c * nr_n + rt_key) not in pos_keys:
                        chosen = c
                        break
            else:
                hr_key = (h * nr + r) * n
                while attempts < 100:
                    if idx == n_words:
                        words.append(draw_bits(32))
                        n_words += 1
                    c = words[idx] >> shift
                    idx += 1
                    if c >= n:
                        continue
                    attempts += 1
                    if c != t and (hr_key + c) not in pos_keys:
                        chosen = c
                        break

            mv = views[arm]
            p = write_pos[arm]
            mv[p] = h
            mv[p + 1] = r
            mv[p + 2] = t
            mv[p + 3] = head
            mv[p + 4] = chosen
            p += 5
            write_pos[arm] = p

            j += 1
            if j == sizes[arm]:
                j_counters[arm] = 0
                ep_next = ep + 1
                ep_counters[arm] = ep_next
                if ep_next % width == 0 or ep_next == epochs:
                    m = sizes[arm]
                    win_epochs = p // (m * 5)
                    out = buffers[arm][:p].reshape(win_epochs, m, 5)
                    yield arm, out
                    if ep_next < epochs:
                        new_buf = np.empty(width * m * 5, np.int32)
                        buffers[arm] = new_buf
                        views[arm] = memoryview(new_buf)
                        write_pos[arm] = 0
            else:
                j_counters[arm] = j


def _validate_chunk(chunk: np.ndarray, n: int, nr: int) -> None:
    if chunk.dtype != np.int32 or chunk.ndim != 4 or chunk.shape[-1] != 5:
        raise ValueError("Invalid slot chunk layout")
    for i, lo, hi in (
        (0, 0, n),
        (1, 0, nr),
        (2, 0, n),
        (3, 0, 2),
        (4, -1, n),
    ):
        col = chunk[..., i]
        if int(col.min()) < lo or int(col.max()) >= hi:
            raise ValueError(f"Invalid slot index in column {i}")


def _sampler_worker(cmd_q: Any, out_q: Any) -> None:
    """Persistent CPU-only worker process for bounded parallel sampling."""
    low_priority()
    try:
        while True:
            cmd = cmd_q.get()
            if cmd is None:
                break
            tag, tasks, epochs, width = cmd
            if tag != "run":
                raise ValueError(f"Unknown sampler command: {tag!r}")
            t_cpu = time.process_time()
            t_wall = time.perf_counter()
            generators = [
                pair_windows(spec, seed, domain, epochs, width)
                for _, seed, domain, spec, _ in tasks
            ]
            n_list = [(spec[0][0], spec[1][0]) for _, _, _, spec, _ in tasks]
            nr_list = [nrs for _, _, _, _, nrs in tasks]
            n_windows = 2 * ((epochs + width - 1) // width)
            for step in range(n_windows):
                first_arm: int | None = None
                first_epochs: int | None = None
                arrs: list[np.ndarray] = []
                for gen in generators:
                    arm, arr = next(gen)
                    if first_arm is None:
                        first_arm = arm
                        first_epochs = arr.shape[0]
                    elif arm != first_arm or arr.shape[0] != first_epochs:
                        raise RuntimeError("Worker window alignment mismatch")
                    arrs.append(arr)
                assert first_arm is not None
                chunk = np.stack(arrs)
                max_n = max(pair_n[first_arm] for pair_n in n_list)
                max_nr = max(pair_nr[first_arm] for pair_nr in nr_list)
                _validate_chunk(chunk, max_n, max_nr)
                out_q.put(("ok", step, first_arm, chunk))
            out_q.put(
                (
                    "done",
                    dict(
                        pid=os.getpid(),
                        cpu_s=time.process_time() - t_cpu,
                        wall_s=time.perf_counter() - t_wall,
                        pairs=len(tasks),
                    ),
                )
            )
    except BaseException:
        try:
            out_q.put(("err", traceback.format_exc()))
        except Exception:
            pass


def _partition_slices(total: int, active: int) -> list[slice]:
    q, rem = divmod(total, active)
    slices: list[slice] = []
    start = 0
    for w in range(active):
        size = q + (1 if w < rem else 0)
        slices.append(slice(start, start + size))
        start += size
    return slices


class ParallelSampler:
    """Reusable spawn-based pool streaming synchronized pair windows."""

    def __init__(self, workers: int = 3, prefetch: int = 2) -> None:
        if not 1 <= workers <= 4:
            raise ValueError("workers must be in 1..4")
        if not 1 <= prefetch <= 4:
            raise ValueError("prefetch must be in 1..4")
        self.workers = workers
        self.prefetch = prefetch
        self.ctx = get_context("spawn")
        self._cmd_qs: list[Any] = []
        self._out_qs: list[Any] = []
        self._procs: list[Any] = []
        self.active = False
        self.last_worker_stats: list[dict[str, Any]] = []

    def __enter__(self) -> ParallelSampler:
        if self.active or self._procs:
            raise RuntimeError("ParallelSampler already started")
        for _ in range(self.workers):
            cmd_q = self.ctx.Queue()
            out_q = self.ctx.Queue(maxsize=self.prefetch)
            proc = self.ctx.Process(
                target=_sampler_worker, args=(cmd_q, out_q), daemon=True
            )
            proc.start()
            self._cmd_qs.append(cmd_q)
            self._out_qs.append(out_q)
            self._procs.append(proc)
        self.active = True
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.active = False
        for cmd_q in self._cmd_qs:
            try:
                cmd_q.put_nowait(None)
            except Exception:
                pass
        for out_q in self._out_qs:
            while True:
                try:
                    out_q.get_nowait()
                except (queue.Empty, ValueError, OSError):
                    break
        for proc in self._procs:
            proc.join(timeout=5.0)
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=2.0)
        for q in (*self._cmd_qs, *self._out_qs):
            try:
                q.close()
                q.join_thread()
            except Exception:
                pass
        self._cmd_qs.clear()
        self._out_qs.clear()
        self._procs.clear()

    def stream_block(
        self, pairs_spec: Sequence[PairSpec], epochs: int, width: int
    ) -> Iterator[WindowItem]:
        if not self.active:
            raise RuntimeError("Closed ParallelSampler")
        total = len(pairs_spec)
        if total == 0:
            raise ValueError("Empty pairs_spec")
        if not 0 < width <= epochs:
            raise ValueError("Invalid window")
        active = min(self.workers, total)
        slices = _partition_slices(total, active)
        self.last_worker_stats = []
        for w, sl in enumerate(slices):
            tasks = [
                (idx, *pairs_spec[idx]) for idx in range(sl.start, sl.stop)
            ]
            self._cmd_qs[w].put(("run", tasks, epochs, width))

        n_windows = 2 * ((epochs + width - 1) // width)
        for step in range(n_windows):
            ref_arm: int | None = None
            ref_epochs: int | None = None
            chunks: list[WorkerChunk] = []
            for w, sl in enumerate(slices):
                msg = self._out_qs[w].get()
                tag = msg[0]
                if tag == "err":
                    raise RuntimeError(f"Sampler worker {w} failed:\n{msg[1]}")
                if tag != "ok":
                    raise RuntimeError(f"Unexpected sampler message: {tag!r}")
                _, w_step, w_arm, chunk = msg
                if w_step != step:
                    raise RuntimeError(f"Step mismatch: {w_step} != {step}")
                w_epochs = int(chunk.shape[1])
                if ref_arm is None:
                    ref_arm = w_arm
                    ref_epochs = w_epochs
                elif w_arm != ref_arm or w_epochs != ref_epochs:
                    raise RuntimeError("Cross-worker window alignment mismatch")
                chunks.append((sl, chunk))
            assert ref_arm is not None and ref_epochs is not None
            yield step, ref_arm, ref_epochs, chunks

        stats: list[dict[str, Any]] = []
        for w in range(active):
            msg = self._out_qs[w].get()
            tag = msg[0]
            if tag == "err":
                raise RuntimeError(f"Sampler worker {w} failed:\n{msg[1]}")
            if tag != "done":
                raise RuntimeError(f"Expected done from worker {w}, got {tag!r}")
            stats.append(msg[1])
        self.last_worker_stats = stats
