"""Isolated ROLE48 microbenchmarks. No writes to the experiment."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "outputs/role48_dev_20261220_gpu_fresh_v1"
PIN = "3b0c42982ff0a12c992a95c0a79f3fd20e154f3442bf83aece618b1e66a32d0e"
AFFINITY = 0xFAA
KEYS = [("T01", "degree", "A", j) for j in (0, 1)]


def isolate() -> None:
    k = ctypes.windll.kernel32
    me = ctypes.c_void_p(-1)
    if not k.SetPriorityClass(me, 0x40) or not k.SetProcessAffinityMask(me, AFFINITY):
        raise OSError("Could not isolate benchmark process")


def check(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError(why)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def registration() -> dict:
    path = OUT / "registration.json"
    check(sha(path) == PIN, "GPU registration")
    h = json.loads(path.read_bytes())
    for name, v in h["inputs"]["code"].items():
        check(sha(ROOT / name) == v, name)
    return h


def source() -> tuple:
    from gpu5 import load

    graphs, _ = load()
    header = registration()
    e, r, edges = graphs[0]
    ent, rel = list(e), list(r)
    base = dict(
        sid="T01",
        entities=ent,
        relations=r,
        triples=[(ent[h], rel[i], ent[t]) for h, i, t in edges],
    )
    counters = []
    for _, rs, rows in graphs:
        names = list(rs)
        counters.append(Counter(names[i] for _, i, _ in rows))
    a, b = counters
    growth = {k: b[k] - a[k] for k in sorted(set(a) | set(b))}
    return {"T01": (base, len(graphs[1][0]) - len(ent), growth)}, header


def prepare(data: tuple, index: int) -> tuple:
    from gpu73 import prepare_block
    from gpu7 import _init_tables

    sys.path.insert(0, str(ROOT / "research_notes/M2-ROLE48-20261220"))
    import run as role

    specs, header = data
    pairs, spec, edges, _, _ = prepare_block(role, specs, header, KEYS[index])
    return spec, edges, _init_tables(pairs)


def write(name: str, record: dict[str, Any]) -> None:
    from gpu5 import a

    h = registration()
    git, dirty = a.get_git_info()
    check(git != "unknown", "git")
    record.update(
        pin=PIN,
        git=dict(commit=git, dirty_state=dirty),
        keys=KEYS,
        plans=[h["schedule"]["_".join(map(str, k))] for k in KEYS],
        finished=a.utc_now_iso(),
        affinity=AFFINITY,
        priority="Idle",
        python=sys.version,
        source={p.name: sha(p) for p in HERE.glob("*.py")},
    )
    with (HERE / name).open("x", encoding="utf8") as f:
        json.dump(record, f, indent=2, allow_nan=False)


def worker(cmd: Any, out: Any) -> None:
    import time
    import traceback

    isolate()
    try:
        import numpy as np
        from sampling7 import pair_windows, _validate_chunk

        while True:
            msg = cmd.get()
            if msg is None:
                break
            tag, tasks, epochs, width = msg
            check(tag == "run", "tag")
            start = time.perf_counter()
            cpu = time.process_time()
            generators = [
                pair_windows(spec, seed, domain, epochs, width)
                for _, seed, domain, spec, _ in tasks
            ]
            for step, values in enumerate(zip(*generators, strict=True)):
                arm = values[0][0]
                check(all(i == arm for i, _ in values), "arm alignment")
                chunk = np.stack([x for _, x in values])
                _validate_chunk(chunk, tasks[0][3][arm][0], tasks[0][4][arm])
                out.put(("ok", step, arm, chunk))
            out.put(
                (
                    "done",
                    dict(
                        pid=os.getpid(),
                        cpu_s=time.process_time() - cpu,
                        wall_s=time.perf_counter() - start,
                        pairs=len(tasks),
                    ),
                )
            )
    except BaseException:
        out.put(("err", traceback.format_exc()))


class LabPool:
    """Separate CPU sampler with GPU.7 queue protocol and a bounded per-worker queue."""

    def __init__(self, n: int, q: int) -> None:
        from multiprocessing import get_context

        check(n in (3, 4, 6) and q in (2, 4, 8), "matrix bounds")
        self.workers = n
        self.prefetch = q
        self.ctx = get_context("spawn")
        self._cmd_qs: list[Any] = []
        self._out_qs: list[Any] = []
        self._procs: list[Any] = []
        self.active = False
        self.last_worker_stats: list[dict] = []

    def __enter__(self) -> LabPool:
        for _ in range(self.workers):
            cmd, out = self.ctx.Queue(), self.ctx.Queue(self.prefetch)
            proc = self.ctx.Process(target=worker, args=(cmd, out), daemon=True)
            proc.start()
            self._cmd_qs.append(cmd)
            self._out_qs.append(out)
            self._procs.append(proc)
        self.active = True
        return self

    def __exit__(self, *args: Any) -> None:
        from sampling7 import ParallelSampler

        ParallelSampler.__exit__(self, *args)

    def stream_block(self, *args: Any) -> Any:
        from sampling7 import ParallelSampler

        return ParallelSampler.stream_block(self, *args)
