"""M2-EXT-P3 Phase 2 TransE-L2 engine with split RNG seeds and strict neg_mode guards.

Does NOT modify historical E3-pinned files:
  - research_notes/M2-EXT-20261221/engine.py
  - research_notes/M2-GPU12-20261220/device.py
  - research_notes/M2-GPU12-20261220/transe.cu

Key contract (Phase 0 r2/r3):
  - Main matrix arms use neg_mode='edge_keyed' exclusively.
  - neg_mode='slot_indexed' is restricted to technical parity fixtures with
    init_seed == neg_seed == batch_seed matching engine.py.
  - Duplicate guard checks exact 5-tuple (domain, init_seed, neg_seed, batch_seed, neg_mode).
  - CPU execution helper (run_slots_cpu / train_cpu) is for fixture tests ONLY and
    never acts as a silent fallback for GPU execution or a claim of GPU parity.
"""

from __future__ import annotations

import hashlib
import math
import random
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
for _sub in (
    "src",
    "research_notes/M2-B5-20261213/measurement",
    "research_notes/M2-GPU12-20261220",
):
    _p = str(REPO_ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import run_a1_screening as a  # noqa: E402
from kg_pipeline.hashing import sha256_json  # noqa: E402
from run_a1_screening import require  # noqa: E402

MIB = 1024**2
KERNEL = REPO_ROOT / "research_notes/M2-GPU12-20261220/transe.cu"
DEVICE_PY = REPO_ROOT / "research_notes/M2-GPU12-20261220/device.py"
LEGACY_ENGINE_PY = REPO_ROOT / "research_notes/M2-EXT-20261221/engine.py"

PINNED_KERNEL_SHA = "94add7341ca16a6faf2572d315c5328a736cdaf02f36401b204b0d666b7dfbc5"
PINNED_DEVICE_SHA = "0bff11417d832d68aefe86ce53cdd3ec981182986dbf4e17a1cbfafbffee4d40"
PINNED_LEGACY_ENGINE_SHA = (
    "515b77cfd5abdc61f0ae5d6472bdc3ac50cbbe5499e7c16f90064fad4eaccd6e"
)

CHUNK = 4096
WORKERS = 6
BATCH = 36
DIM = 64
LR = 0.01
MARGIN = 2.0
EPS = 1e-12
MAX_LAUNCH_S = 1.5
VALID_NEG_MODES = ("edge_keyed", "slot_indexed")
ALLOWED_SEEDS = (13, 37, 101)
SEED_PAIRS = ((13, 37), (37, 101), (101, 13))

JobKey = tuple[str, int, int, int, str]


@dataclass
class Job:
    ids: list[str]
    labels: list[str]
    edges: list[tuple[int, int, int]]
    init_seed: int
    neg_seed: int
    batch_seed: int
    domain: str
    neg_mode: str = "edge_keyed"

    def __post_init__(self) -> None:
        require(self.neg_mode in VALID_NEG_MODES, f"invalid neg_mode: {self.neg_mode}")
        require(isinstance(self.domain, str) and bool(self.domain), "empty domain")
        for name, val in (
            ("init_seed", self.init_seed),
            ("neg_seed", self.neg_seed),
            ("batch_seed", self.batch_seed),
        ):
            require(
                isinstance(val, int) and not isinstance(val, bool),
                f"invalid {name}: {val!r}",
            )


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def verify_pinned_sources() -> dict[str, str]:
    pins = {
        KERNEL: PINNED_KERNEL_SHA,
        DEVICE_PY: PINNED_DEVICE_SHA,
        LEGACY_ENGINE_PY: PINNED_LEGACY_ENGINE_SHA,
    }
    out: dict[str, str] = {}
    for path, expected in pins.items():
        got = _sha256_file(path)
        require(got == expected, f"pinned source mismatch: {path.name} got={got}")
        out[path.relative_to(REPO_ROOT).as_posix()] = got
    return out


def job_key(j: Job) -> JobKey:
    return (j.domain, j.init_seed, j.neg_seed, j.batch_seed, j.neg_mode)


def assert_no_duplicate_keys(jobs: list[Job]) -> None:
    keys = [job_key(j) for j in jobs]
    require(len(set(keys)) == len(keys), "duplicate 5-tuple job key detected")


def assert_edge_keyed_comparison(left_mode: str, right_mode: str) -> None:
    require(
        left_mode == "edge_keyed" and right_mode == "edge_keyed",
        f"forbidden neg_mode comparison: {left_mode!r} vs {right_mode!r} (must both be 'edge_keyed')",
    )


def assert_slot_indexed_parity_only(j: Job) -> None:
    require(j.neg_mode == "slot_indexed", f"expected slot_indexed, got {j.neg_mode}")
    require(
        j.init_seed == j.neg_seed == j.batch_seed,
        "slot_indexed is restricted to parity fixtures with init_seed == neg_seed == batch_seed",
    )


def validate_batch_jobs(
    jobs: list[Job], *, allow_slot_indexed: bool = False
) -> tuple[int, int, int]:
    require(len(jobs) > 0, "empty batch")
    sizes = {(len(j.ids), len(j.labels), len(j.edges)) for j in jobs}
    require(len(sizes) == 1, "batch graph size mismatch")
    assert_no_duplicate_keys(jobs)
    modes = {j.neg_mode for j in jobs}
    require(len(modes) == 1, f"mixed neg_mode in batch: {sorted(modes)}")
    mode = next(iter(modes))
    if mode == "slot_indexed":
        require(
            allow_slot_indexed,
            "slot_indexed forbidden in production runs; use edge_keyed",
        )
        for j in jobs:
            assert_slot_indexed_parity_only(j)
    else:
        require(mode == "edge_keyed", f"unknown neg_mode: {mode}")
    ne, nr, edges = sizes.pop()
    require(min(ne, nr, edges) > 0, "empty graph dimension")
    return ne, nr, edges


def job(
    g: dict[str, Any],
    *,
    init_seed: int,
    neg_seed: int,
    batch_seed: int,
    domain: str,
    neg_mode: str = "edge_keyed",
) -> Job:
    ids = g["entities"]
    ent = {e: i for i, e in enumerate(ids)}
    rel = g["relations"]
    require(rel == {r: i for i, r in enumerate(sorted(rel))}, "relation order")
    return Job(
        ids=list(ids),
        labels=sorted(rel),
        edges=[(ent[h], rel[r], ent[t]) for h, r, t in g["triples"]],
        init_seed=init_seed,
        neg_seed=neg_seed,
        batch_seed=batch_seed,
        domain=domain,
        neg_mode=neg_mode,
    )


def init(j: Job) -> tuple[np.ndarray, np.ndarray]:
    e = np.array(
        [a._id_vector(j.init_seed, j.domain, "entity", eid) for eid in j.ids],
        dtype=np.float64,
    )
    r = np.array(
        [a._id_vector(j.init_seed, j.domain, "relation", rid) for rid in j.labels],
        dtype=np.float64,
    )
    require(np.isfinite(e).all() and np.isfinite(r).all(), "non-finite init")
    return e, r


def _validate_slots_array(
    slots: np.ndarray, expected_shape: tuple[int, ...], ne: int, nr: int
) -> None:
    require(
        slots.shape == expected_shape
        and slots.dtype == np.int32
        and slots.flags.c_contiguous,
        "slot layout",
    )
    bounds = (ne, nr, ne, 2, ne)
    for col, lim in enumerate(bounds):
        col_slice = slots[..., col]
        low = -1 if col == 4 else 0
        require(
            int(col_slice.min()) >= low and int(col_slice.max()) < lim,
            f"slot range violation at col={col}",
        )


def schedule(j: Job, epochs: int) -> Iterator[np.ndarray]:
    """Generate per-epoch training slot arrays (int32, shape (edges, 5)).

    - neg_mode == 'slot_indexed': bit-exact match with engine.py / SplitStream.
    - neg_mode == 'edge_keyed': negative draw keyed strictly by
      sha256_json([domain, neg_seed, 'edge_neg', ep, h, r, t]) so batch order
      never changes which negative is drawn for a given (ep, h, r, t).
    """
    require(epochs > 0, "epochs must be > 0")
    n = len(j.ids)
    positive = set(j.edges)
    require(len(positive) == len(j.edges) > 0, "malformed graph")
    order_rng = random.Random(sha256_json([j.domain, j.batch_seed, "order"]))
    width = n.bit_length()

    if j.neg_mode == "slot_indexed":
        side = random.Random(sha256_json([j.domain, j.neg_seed, "side"])).random
        propose = random.Random(
            sha256_json([j.domain, j.neg_seed, "proposals"])
        ).getrandbits
        draw = random.Random(0)
        reset = draw.seed
        bits = draw.getrandbits
        for _ in range(epochs):
            order = j.edges.copy()
            order_rng.shuffle(order)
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
        return

    if j.neg_mode == "edge_keyed":
        for ep in range(epochs):
            order = j.edges.copy()
            order_rng.shuffle(order)
            slots = np.empty((len(order), 5), np.int32)
            flat = memoryview(slots.reshape(-1))
            for i, (h, r, t) in enumerate(order):
                edge_rng = random.Random(
                    sha256_json([j.domain, j.neg_seed, "edge_neg", ep, h, r, t])
                )
                head = edge_rng.random() < 0.5
                bits = edge_rng.getrandbits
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
        return

    raise ValueError(f"unsupported neg_mode: {j.neg_mode}")


def _norm64_compensated(vec: np.ndarray) -> float:
    """Exact Kahan compensated summation order matching transe.cu::norm64."""
    hi = 0.0
    lo = 0.0
    for j in range(DIM):
        x = float(vec[j])
        y = x * x
        t = hi + y
        if hi >= y:
            lo += (hi - t) + y
        else:
            lo += (y - t) + hi
        hi = t
    return math.sqrt(hi + lo)


def run_slots_cpu(
    e: np.ndarray,
    r: np.ndarray,
    slots_all_epochs: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """CPU reference step executor matching transe.cu arithmetic for fixtures ONLY.

    NOT a GPU fallback and does NOT prove GPU bit parity across hardware/NVRTC.
    """
    require(
        e.dtype == np.float64 and r.dtype == np.float64 and e.ndim == 2 and r.ndim == 2,
        "expected float64 2D E/R tables",
    )
    require(e.shape[1] == DIM and r.shape[1] == DIM, "expected DIM=64")
    require(
        slots_all_epochs.ndim == 3
        and slots_all_epochs.shape[2] == 5
        and slots_all_epochs.dtype == np.int32,
        "expected (epochs, edges, 5) int32 slots",
    )
    ne, nr = e.shape[0], r.shape[0]
    epochs, edges, _ = slots_all_epochs.shape
    _validate_slots_array(slots_all_epochs, (epochs, edges, 5), ne, nr)

    e_out = e.copy()
    r_out = r.copy()
    losses = np.empty((epochs,), dtype=np.float64)
    for ep in range(epochs):
        total = 0.0
        ep_slots = slots_all_epochs[ep]
        for k in range(edges):
            h = int(ep_slots[k, 0])
            rel = int(ep_slots[k, 1])
            t = int(ep_slots[k, 2])
            head = int(ep_slots[k, 3])
            c = int(ep_slots[k, 4])
            if c >= 0:
                a_idx = c if head else h
                b_idx = t if head else c
                p = e_out[h] + r_out[rel] - e_out[t]
                q = e_out[a_idx] + r_out[rel] - e_out[b_idx]
                u = _norm64_compensated(p)
                v = _norm64_compensated(q)
                delta = MARGIN + u - v
                if delta > 0.0:
                    total += delta
                    x = p * (1.0 / max(u, EPS))
                    y = q * (1.0 / max(v, EPS))
                    r_out[rel] -= LR * (x - y)
                    if head:
                        e_out[h] -= LR * x
                        e_out[c] += LR * y
                    else:
                        e_out[h] -= LR * (x - y)
                    e_out[t] += LR * x
                    e_out[b_idx] -= LR * y
                    for w in (h, t, c):
                        d = _norm64_compensated(e_out[w])
                        e_out[w] = 0.0 if d < EPS else e_out[w] / d
        losses[ep] = total / edges
    require(
        all(np.isfinite(x).all() for x in (e_out, r_out, losses)),
        "non-finite training",
    )
    return e_out, r_out, losses


def train_cpu(
    jobs: list[Job],
    epochs: int,
    *,
    allow_slot_indexed: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """CPU fixture-only trainer. Explicitly records gpu_parity_claimed=False."""
    start = time.perf_counter()
    require(epochs > 0, "epochs must be > 0")
    ne, nr, edges = validate_batch_jobs(jobs, allow_slot_indexed=allow_slot_indexed)
    e_list: list[np.ndarray] = []
    r_list: list[np.ndarray] = []
    l_list: list[np.ndarray] = []
    sched_hashes: list[str] = []
    for j in jobs:
        e0, r0 = init(j)
        ep_arrays = list(schedule(j, epochs))
        h = hashlib.sha256()
        for arr in ep_arrays:
            _validate_slots_array(arr, (edges, 5), ne, nr)
            h.update(memoryview(arr))
        slots_all = np.stack(ep_arrays, axis=0)
        ef, rf, lf = run_slots_cpu(e0, r0, slots_all)
        e_list.append(ef)
        r_list.append(rf)
        l_list.append(lf)
        sched_hashes.append(h.hexdigest())
    e_out = np.stack(e_list, axis=0)
    r_out = np.stack(r_list, axis=0)
    l_out = np.stack(l_list, axis=0)
    require(
        all(np.isfinite(x).all() for x in (e_out, r_out, l_out)),
        "non-finite training",
    )
    info = {
        "execution_backend": "cpu_fixture_only",
        "gpu_parity_claimed": False,
        "parity_verified": False,
        "seconds": time.perf_counter() - start,
        "models": len(jobs),
        "edges": edges,
        "epochs": epochs,
        "neg_modes": [j.neg_mode for j in jobs],
        "keys": [list(job_key(j)) for j in jobs],
        "schedules": sched_hashes,
        "max_launch_s": 0.0,
    }
    return e_out, r_out, l_out, info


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
    return (ne + nr) * DIM * 8 + edges * 5 * 4 + 8


def capacity(ne: int, nr: int, edges: int, free: int) -> int:
    require(min(ne, nr, edges) > 0, "empty batch")
    budget = min(2048 * MIB, free - 768 * MIB)
    count = min(
        BATCH,
        budget // workspace(ne, nr, edges),
        (2**31 - 1) // max(ne * DIM, nr * DIM, edges * 5),
    )
    require(count > 0, "insufficient memory or offset overflow")
    return count


def kernel_source() -> bytes:
    verify_pinned_sources()
    raw = KERNEL.read_bytes()
    old = b"double total = 0.;"
    end = b"if ((k+1)%edges == 0)"
    require(raw.count(old) == raw.count(end) == 1, "unexpected historical kernel")
    return raw.replace(old, b"double total = start ? loss[0] : 0.;").replace(
        end, b"if (!i && k+1 == stop && stop < edges) loss[0] = total;\n        " + end
    )


@contextmanager
def gpu() -> Iterator[Any]:
    verify_pinned_sources()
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
    *,
    allow_slot_indexed: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """Native CUDA training. No implicit CPU fallback."""
    start = time.perf_counter()
    require(
        epochs > 0 and 0 < chunk <= CHUNK and 0 <= workers <= WORKERS,
        "limits",
    )
    ne, nr, edges = validate_batch_jobs(jobs, allow_slot_indexed=allow_slot_indexed)
    from device import check, cu

    m = len(jobs)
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
            _validate_slots_array(slots, (m, edges, 5), ne, nr)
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
                        kernel, m, 1, 1, DIM, 1, 1, 0, 0, params.ctypes.data, 0
                    )
                )
                check(cu.cuCtxSynchronize())
                dt = time.perf_counter() - t
                require(dt < MAX_LAUNCH_S, "launch wall time unsafe for WDDM")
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
            execution_backend="cuda",
            gpu_parity_claimed=False,
            parity_verified=False,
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
            neg_modes=[j.neg_mode for j in jobs],
            keys=[list(job_key(j)) for j in jobs],
            schedules=[h.hexdigest() for h in digests],
        ),
    )
