"""P3.2 synthetic only. Run from the repository root with P3c on PYTHONPATH."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

import experiment as base
import numpy as np
from gpu_engine import (
    P3CSession,
    _check,
    _d2h,
    _h2d,
    _launch,
    cu,
    device_info,
    nvrtc,
)

D = Path("research_notes/M2-P32-20261220")
OUT = Path("reports/figures_c/p32_20261220")
REG = OUT / "registration.json"
REPS, BATCH, SEED = 128, 16, 20325217
SCENES = ("local", "interaction", "global")
ARMS = ("C0E0", "C0E1", "C1E0", "C1E1", "natural")
METHODS = ("EB_group", "EB_smyth", "EB_weight")
SIZES = (13, 23)
FILES = [
    *base.FILES,
    base.D / "results.py",
    Path("configs/schemas/experiment_manifest.schema.yaml"),
    *(D / f for f in ("design.md", "p32.cu", "run.py", "reference.py", "verify.py")),
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs() -> dict[str, str]:
    return {p.as_posix(): sha(p) for p in FILES}


def write(path: Path, data: Any) -> None:
    with path.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def settings() -> dict[str, Any]:
    hw = device_info()
    if hw["name"] != "NVIDIA GeForce RTX 2050" or hw["compute_capability"] != "8.6":
        raise RuntimeError(hw)
    return dict(
        seed=SEED,
        reps=REPS,
        batch=BATCH,
        hardware=hw,
        hashes=inputs(),
        python=platform.python_version(),
        numpy=np.__version__,
        ptx=hashlib.sha256(compile_ptx()).hexdigest(),
    )


def register() -> None:
    config = settings()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    dirty = bool(
        subprocess.check_output(
            [
                "git",
                "status",
                "--porcelain",
                "--",
                "research_notes",
                "docs",
                "configs",
                "reports",
            ]
        )
    )
    OUT.mkdir(exist_ok=False)
    write(
        REG,
        dict(
            registered=now(), git=dict(commit=commit, dirty_state=dirty), config=config
        ),
    )
    print(sha(REG))


def check(token: str) -> dict[str, Any]:
    if not __debug__ or len(token) != 64 or sha(REG) != token:
        raise ValueError("Registration mismatch or assertions disabled")
    reg = json.loads(REG.read_bytes())
    if settings() != reg["config"]:
        raise RuntimeError("Frozen input, environment or PTX changed")
    return reg


# Compilation and CUDA lifetime follow P3c gpu_engine.py.
@lru_cache(maxsize=1)
def compile_ptx() -> bytes:
    src_path = base.D / "kernels.cu"
    source = src_path.read_bytes() + b"\n" + (D / "p32.cu").read_bytes()
    prog = _check(nvrtc.nvrtcCreateProgram(source, b"kernels.cu", 0, [], []))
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
def session() -> Iterator[tuple[P3CSession, Any]]:
    _check(cu.cuInit(0))
    dev = _check(cu.cuDeviceGet(0))
    ptx = compile_ptx()
    with ExitStack() as stack:
        ctx = _check(cu.cuCtxCreate(0, dev))
        stack.callback(lambda: _check(cu.cuCtxDestroy(ctx)))
        ptx_arr = np.frombuffer(ptx, dtype=np.uint8)
        mod = _check(cu.cuModuleLoadData(ptx_arr.ctypes.data))
        stack.callback(lambda: _check(cu.cuModuleUnload(mod)))
        sess = P3CSession(mod, stack)
        try:
            yield sess, _check(cu.cuModuleGetFunction(mod, b"study32"))
        finally:
            sess.close()


def entities(g: int, start: int, batch: int, seed: int) -> dict[str, Any]:
    old = base.SEED
    try:
        base.SEED = seed
        return base.make_entity_batch("id", g, start, batch)
    finally:
        base.SEED = old


def launch(
    gpu: tuple[P3CSession, Any],
    ent: dict[str, Any],
    n2: int,
    scene: int,
    arm: int,
    g: int,
    start: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    session_obj, fn = gpu
    n0, n1 = ent["n0"], ent["n1"]
    n = n0 + n1 + n2
    x = ent["x_logd"][:, :n]
    batch = len(x)
    mx = x.mean(1, keepdims=True)
    sxx = ((x - mx) ** 2).sum(1, keepdims=True)
    assert (sxx > 0).all() and n <= 600
    params = np.concatenate(
        [
            x,
            *(ent[key][:, :n] for key in ("mu_base", "v_base", "h_arr", "theta_arr")),
            mx,
            sxx,
        ],
        axis=1,
    )
    bucket = ent["bucket"][0, :n]
    stats = np.empty((batch, 48, 47), np.float64)
    flags = np.empty((batch, 48, 3, n2), np.uint8)
    ptrs = [
        session_obj._buf(key, size)
        for key, size in (
            ("params", params.nbytes),
            ("bucket", bucket.nbytes),
            ("work", batch * 48 * n * 18 * 8),
            ("stats", stats.nbytes),
            ("flags", flags.nbytes),
        )
    ]
    _h2d(ptrs[0], params)
    _h2d(ptrs[1], bucket)
    _launch(
        fn,
        batch * 48,
        256,
        [
            *map(np.uint64, ptrs),
            *map(np.int32, (n0, n1, n2, scene, arm, g, start)),
            np.uint32(seed),
            np.float64(ent["v0"]),
        ],
    )
    _check(cu.cuCtxSynchronize())
    _d2h(ptrs[3], stats)
    _d2h(ptrs[4], flags)
    session_obj.record_vram()
    assert np.isfinite(stats).all() and flags.max() <= 1
    return stats, flags


def execute(token: str) -> None:
    reg = check(token)
    raw = OUT / "raw"
    raw.mkdir()
    t0 = time.perf_counter()
    write(raw / "start.json", dict(start=now(), registration=token))
    print("registered", reg["registered"], "started", now(), flush=True)
    with session() as gpu, (raw / "receipts.jsonl").open("x", encoding="utf8") as log:
        for start in range(0, REPS, BATCH):
            packs = [entities(g, start, BATCH, SEED) for g in range(8)]
            for scene, name in enumerate(SCENES, 3):
                data = {}
                for size in SIZES:
                    stats = np.empty((BATCH, 5, 8, 48, 47))
                    flags = np.empty((BATCH, 5, 8, 48, 3, size), np.uint8)
                    for arm in range(5):
                        for g, ent in enumerate(packs):
                            stats[:, arm, g], flags[:, arm, g] = launch(
                                gpu, ent, size, scene, arm, g, start, SEED
                            )
                    data[f"stats{size}"] = stats
                    data[f"flags{size}"] = flags
                file = raw / f"{name}_{start:03}.npz"
                with file.open("xb") as stream:
                    np.savez(stream, **data)
                print(json.dumps([file.name, sha(file)]), file=log, flush=True)
                print(file.name, round(time.perf_counter() - t0, 2), "s", flush=True)
        write(
            raw / "end.json",
            dict(
                end=now(),
                elapsed_seconds=time.perf_counter() - t0,
                peak_vram=gpu[0].peak_used_bytes,
            ),
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["register"]:
        register()
    elif len(sys.argv) == 3 and sys.argv[1] == "run":
        execute(sys.argv[2])
    else:
        raise SystemExit("run.py register | run.py run SHA256")
