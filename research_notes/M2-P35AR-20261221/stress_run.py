"""P3.5a-R synthetic-only GPU runner, from the repository root."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import run as old
from gpu_engine import _check, _d2h, _h2d, _launch, cu, device_info, nvrtc
from run import P35ASession, now, sha, write_json

D = Path("research_notes/M2-P35AR-20261221")
OUT = Path("reports/figures_c/p35ar_20261221")
REG = OUT / "registration.json"
RAW = OUT / "raw"
AN = OUT / "analysis"
SEED, TEST, BATCH = 20359123, 912417, 16
ROWS = (2, 11, 5)
SIZES = (13, 23)
SOURCE = old.OUT / "raw"


def plan(seed: int) -> np.ndarray:
    halves = []
    for j in range(2):
        rng = np.random.default_rng([seed, 81, j])
        ids = rng.permutation(1 + np.arange(128 * 384, dtype=np.int32) % 81)
        halves.append(ids.reshape(128, 8, 48))
    return np.concatenate(halves)


def hashes() -> dict[str, str]:
    prior = old.OUT / "analysis" / "manifest.json"
    hist = json.loads(prior.read_bytes())
    assert (
        old.inputs() == hist["input_hashes"]
        and sha(old.REG) == hist["registration_sha256"]
    )
    receipt = SOURCE / "receipts.jsonl"
    mapping = {
        x["file"]: x["sha256"]
        for x in map(json.loads, receipt.read_text().splitlines())
    }
    files = [
        prior,
        receipt,
        old.REG,
        *(
            D / f
            for f in ("design.md", "stress.cu", "stress_run.py", "audit.py", "score.py")
        ),
    ]
    for size in SIZES:
        for name in [
            f"c0e1_local_{size}.npz",
            *(f"feats_none_{size}_c{i:02}.npz" for i in range(4)),
        ]:
            p = SOURCE / name
            assert sha(p) == mapping[name]
            files.append(p)
    return {**hist["input_hashes"], **{p.as_posix(): sha(p) for p in files}}


@lru_cache(maxsize=1)
def compile_ptx() -> bytes:
    src = (
        (old.base.D / "kernels.cu").read_bytes()
        + b"\n"
        + Path("research_notes/M2-P33-20261220/p33.cu").read_bytes()
        + b"\n"
        + Path("research_notes/M2-P34A-20261220/p34a.cu").read_bytes()
        + b"\n"
        + Path("research_notes/M2-P34B-20261220/p34b.cu").read_bytes()
        + b"\n"
        + (old.D / "p35a.cu").read_bytes()
        + b"\n"
        + (D / "stress.cu").read_bytes()
    )
    prog = _check(nvrtc.nvrtcCreateProgram(src, b"p35a.cu", 0, [], []))
    try:
        opts = [
            b"--gpu-architecture=compute_86",
            b"--fmad=false",
            b"--prec-div=true",
            b"--prec-sqrt=true",
            b"--ftz=false",
        ]
        try:
            _check(nvrtc.nvrtcCompileProgram(prog, len(opts), opts))
        except RuntimeError as exc:
            log_sz = _check(nvrtc.nvrtcGetProgramLogSize(prog))
            log = bytearray(log_sz)
            _check(nvrtc.nvrtcGetProgramLog(prog, log))
            raise RuntimeError(log.decode("utf-8", errors="replace")) from exc
        ptx_sz = _check(nvrtc.nvrtcGetPTXSize(prog))
        ptx = bytearray(ptx_sz)
        _check(nvrtc.nvrtcGetPTX(prog, ptx))
        return bytes(ptx)
    finally:
        _check(nvrtc.nvrtcDestroyProgram(prog))


@contextmanager
def session() -> Iterator[tuple[P35ASession, Any]]:
    _check(cu.cuInit(0))
    dev = _check(cu.cuDeviceGet(0))
    ptx = compile_ptx()
    with ExitStack() as stack:
        ctx = _check(cu.cuCtxCreate(0, dev))
        stack.callback(lambda: _check(cu.cuCtxDestroy(ctx)))
        mod = _check(
            cu.cuModuleLoadData(np.frombuffer(ptx, dtype=np.uint8).ctypes.data)
        )
        stack.callback(lambda: _check(cu.cuModuleUnload(mod)))
        sess = P35ASession(mod, stack)
        try:
            yield sess, _check(cu.cuModuleGetFunction(mod, b"stress"))
        finally:
            sess.close()


def config() -> dict[str, Any]:
    hw = device_info()
    if hw["name"] != "NVIDIA GeForce RTX 2050" or hw["compute_capability"] != "8.6":
        raise RuntimeError(hw)
    return dict(
        seed=SEED,
        reps=256,
        train=128,
        batch=BATCH,
        hardware=hw,
        inputs=hashes(),
        schedule=hashlib.sha256(plan(SEED).tobytes()).hexdigest(),
        ptx=hashlib.sha256(compile_ptx()).hexdigest(),
        python=platform.python_version(),
        numpy=np.__version__,
    )


def register() -> None:
    cfg = config()
    git = dict(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        dirty_state=bool(
            subprocess.check_output(
                [
                    "git",
                    "status",
                    "--porcelain",
                    "--",
                    "docs",
                    "reports",
                    "research_notes",
                    "configs",
                ]
            )
        ),
    )
    OUT.mkdir(exist_ok=False)
    write_json(REG, dict(registered=now(), git=git, config=cfg))
    print(sha(REG))


def check(token: str) -> dict[str, Any]:
    if not __debug__ or sha(REG) != token:
        raise RuntimeError("Invalid registration token or assertions disabled")
    reg = json.loads(REG.read_bytes())
    if reg["config"] != config():
        raise RuntimeError("Registration changed")
    return reg


def entities(g: int, start: int, batch: int, seed: int) -> dict[str, Any]:
    prev = old.base.SEED
    try:
        old.base.SEED = seed
        return old.base.make_entity_batch("id", g, start, batch)
    finally:
        old.base.SEED = prev


def launch(
    gpu: tuple[P35ASession, Any],
    ent: dict[str, Any],
    g: int,
    size: int,
    seed: int,
    start: int,
    mix: np.ndarray,
) -> np.ndarray:
    dev, fn = gpu
    n0, n1 = ent["n0"], ent["n1"]
    n = n0 + n1 + size
    batch = len(mix)
    assert (
        mix.shape == (batch, 48)
        and mix.dtype == np.int32
        and batch == len(ent["x_logd"])
    )
    arrays = [
        *old.pack_params(ent, n),
        old.k_table(n0, n1, size),
        np.ascontiguousarray(mix),
    ]
    ptr = []
    for i, arr in enumerate(arrays):
        ptr.append(dev._buf(str(i), arr.nbytes))
        _h2d(ptr[-1], arr)
    ptr.extend(
        [
            dev._buf("work", batch * 48 * 16 * n * 8),
            dev._buf("out", batch * 48 * max(ROWS) * 18 * 8),
        ]
    )
    parts = []
    for domain, rows in enumerate(ROWS):
        _launch(
            fn,
            batch * 48,
            256,
            [
                *map(np.uint64, ptr),
                *map(np.int32, (n0, n1, size, domain, g, start)),
                np.uint32(seed),
                np.float64(ent["v0"]),
            ],
        )
        _check(cu.cuCtxSynchronize())
        values = np.empty((batch, 48, rows, 18), np.float64)
        _d2h(ptr[-1], values)
        assert np.isfinite(values).all()
        parts.append(values)
    dev.record_vram()
    return np.concatenate(parts, axis=2)


def execute(token: str) -> None:
    check(token)
    RAW.mkdir()
    schedule = plan(SEED)
    write_json(RAW / "start.json", dict(start=now(), token=token))
    tic = time.perf_counter()
    with session() as gpu, (RAW / "receipts.jsonl").open("x", encoding="utf8") as log:
        for i in range(0, 256, BATCH):
            data = {
                str(size): np.empty((BATCH, 8, 48, sum(ROWS), 18)) for size in SIZES
            }
            for g in range(8):
                ent = entities(g, i, BATCH, SEED)
                for size in SIZES:
                    data[str(size)][:, g] = launch(
                        gpu, ent, g, size, SEED, i, schedule[i : i + BATCH, g]
                    )
            path = RAW / f"chunk{i:03}.npz"
            with path.open("xb") as fh:
                np.savez(fh, mix=schedule[i : i + BATCH], **data)
            print(json.dumps([path.name, sha(path)]), file=log, flush=True)
            print(path.name, round(time.perf_counter() - tic, 2), "s", flush=True)
        write_json(
            RAW / "end.json",
            dict(
                end=now(),
                elapsed_seconds=time.perf_counter() - tic,
                peak_vram=gpu[0].peak_vram,
            ),
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["register"] and __debug__:
        register()
    elif len(sys.argv) == 3 and sys.argv[1] == "run":
        execute(sys.argv[2])
    else:
        raise SystemExit("stress_run.py register | stress_run.py run SHA256")
