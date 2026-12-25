"""Native CUDA. No simulator or implicit CPU fallback."""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from cuda.bindings import driver as cu, nvrtc


def check(result: tuple[Any, ...]) -> Any:
    status, *values = result
    if int(status):
        raise RuntimeError(str(status))
    return values[0] if values else None


@lru_cache(maxsize=1)
def compile_ptx() -> bytes:
    source = Path(__file__).with_name("transe.cu").read_bytes()
    prog = check(nvrtc.nvrtcCreateProgram(source, b"transe.cu", 0, [], []))
    try:
        opts = [
            b"--gpu-architecture=compute_86",
            b"--fmad=false",
            b"--prec-div=true",
            b"--prec-sqrt=true",
            b"--ftz=false",
        ]
        try:
            check(nvrtc.nvrtcCompileProgram(prog, len(opts), opts))
        except RuntimeError as exc:
            log = bytes(check(nvrtc.nvrtcGetProgramLogSize(prog)))
            check(nvrtc.nvrtcGetProgramLog(prog, log))
            raise RuntimeError(log.decode()) from exc
        ptx = bytes(check(nvrtc.nvrtcGetPTXSize(prog)))
        check(nvrtc.nvrtcGetPTX(prog, ptx))
        return ptx
    finally:
        check(nvrtc.nvrtcDestroyProgram(prog))


class Session:
    """Single-thread, current-context workspace. Created only by session()."""

    def __init__(self, kernel: Any, stack: ExitStack) -> None:
        self.kernel = kernel
        self.buffers = stack.enter_context(ExitStack())
        self.capacity = 0
        self.base = 0
        self.active = True

    def launch(
        self, e: np.ndarray, r: np.ndarray, slots: np.ndarray, losses: np.ndarray
    ) -> None:
        if not self.active:
            raise RuntimeError("Closed CUDA session")
        arrays = (e, r, slots, losses)
        sizes = [(a.nbytes + 255) // 256 * 256 for a in arrays]
        required = sum(sizes)
        if required > 128 * 1024**2:
            raise ValueError("Fixture workspace exceeds 128 MiB")
        if required > self.capacity:
            self.buffers.close()
            self.capacity = 0
            ptr = check(cu.cuMemAlloc(required))
            self.buffers.callback(lambda allocation=ptr: check(cu.cuMemFree(allocation)))
            self.base = int(ptr)
            self.capacity = required
        pointers = [self.base + sum(sizes[:i]) for i in range(4)]
        for ptr, arr in zip(pointers[:3], arrays[:3], strict=True):
            check(cu.cuMemcpyHtoD(ptr, arr.ctypes.data, arr.nbytes))
        models, epochs, edges, _ = slots.shape
        # Split on epoch boundaries. Weights stay on device between launches.
        chunk = max(1, 512 // edges)
        for first in range(0, epochs, chunk):
            scalars = [
                e.shape[1],
                r.shape[1],
                epochs,
                edges,
                first * edges,
                min(epochs, first + chunk) * edges,
            ]
            args = [np.uint64(int(p)) for p in pointers] + [
                np.int32(x) for x in scalars
            ]
            buffers = [np.asarray(x) for x in args]
            params = np.array([a.ctypes.data for a in buffers], dtype=np.uint64)
            check(
                cu.cuLaunchKernel(
                    self.kernel, models, 1, 1, 64, 1, 1, 0, 0, params.ctypes.data, 0
                )
            )
        check(cu.cuCtxSynchronize())
        for idx, table in ((0, e), (1, r), (3, losses)):
            check(cu.cuMemcpyDtoH(table.ctypes.data, pointers[idx], table.nbytes))


@contextmanager
def session() -> Iterator[Session]:
    check(cu.cuInit(0))
    dev = check(cu.cuDeviceGet(0))
    ptx = compile_ptx()
    with ExitStack() as stack:
        ctx = check(cu.cuCtxCreate(0, dev))
        stack.callback(lambda: check(cu.cuCtxDestroy(ctx)))
        mod = check(cu.cuModuleLoadData(np.frombuffer(ptx, dtype=np.uint8).ctypes.data))
        stack.callback(lambda: check(cu.cuModuleUnload(mod)))
        workspace = Session(check(cu.cuModuleGetFunction(mod, b"train")), stack)
        try:
            yield workspace
        finally:
            workspace.active = False


def launch(e: np.ndarray, r: np.ndarray, slots: np.ndarray, losses: np.ndarray) -> None:
    with session() as workspace:
        workspace.launch(e, r, slots, losses)
