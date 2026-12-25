"""Native CUDA NVRTC engine for P3.0c & P3.1c on RTX 2050 (compute_86).

Strict IEEE-754 FP64 compilation flags (--fmad=false --prec-div=true --prec-sqrt=true --ftz=false).
Persistent device workspace inside Session() with WDDM-safe launch chunking.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from cuda.bindings import driver as cu, nvrtc


def _check(result: tuple[Any, ...]) -> Any:
    status, *values = result
    if int(status):
        raise RuntimeError(f"CUDA error: {status}")
    return values[0] if values else None


@lru_cache(maxsize=1)
def compile_ptx() -> bytes:
    src_path = Path(__file__).with_name("kernels.cu")
    source = src_path.read_bytes()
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


def _align256(nbytes: int) -> int:
    return ((nbytes + 255) // 256) * 256


class _Buf:
    """Reusable persistent device buffer."""

    def __init__(self, stack: ExitStack) -> None:
        self.stack = stack
        self.ptr = 0
        self.cap = 0

    def ensure(self, nbytes: int) -> int:
        req = _align256(max(nbytes, 1))
        if req > self.cap:
            if self.ptr:
                _check(cu.cuMemFree(self.ptr))
                self.ptr = 0
                self.cap = 0
            self.ptr = int(_check(cu.cuMemAlloc(req)))
            self.cap = req
        return self.ptr

    def free(self) -> None:
        if self.ptr:
            _check(cu.cuMemFree(self.ptr))
            self.ptr = 0
            self.cap = 0


def _h2d(ptr: int, arr: np.ndarray) -> None:
    arr_c = np.ascontiguousarray(arr)
    _check(cu.cuMemcpyHtoD(ptr, arr_c.ctypes.data, arr_c.nbytes))


def _d2h(ptr: int, arr: np.ndarray) -> None:
    _check(cu.cuMemcpyDtoH(arr.ctypes.data, ptr, arr.nbytes))


def _launch(fn: Any, grid_x: int, block_x: int, args: list[Any]) -> None:
    bufs = [np.asarray(a) for a in args]
    params = np.array([b.ctypes.data for b in bufs], dtype=np.uint64)
    _check(
        cu.cuLaunchKernel(
            fn, grid_x, 1, 1, block_x, 1, 1, 0, 0, params.ctypes.data, 0
        )
    )


class P3CSession:
    """Single-threaded persistent CUDA session for P3.0c & P3.1c."""

    def __init__(self, mod: Any, stack: ExitStack) -> None:
        self.fn_philox = _check(cu.cuModuleGetFunction(mod, b"test_philox_kernel"))
        self.fn_p30c = _check(cu.cuModuleGetFunction(mod, b"p30c_kernel"))
        self.fn_p31c = _check(cu.cuModuleGetFunction(mod, b"p31c_kernel"))
        self.bufs: dict[str, _Buf] = {}
        self.stack = stack
        self.peak_used_bytes = 0
        self.total_vram_bytes = 0

    def _buf(self, name: str, nbytes: int) -> int:
        b = self.bufs.get(name)
        if b is None:
            b = _Buf(self.stack)
            self.bufs[name] = b
        return b.ensure(nbytes)

    def record_vram(self) -> tuple[int, int]:
        status, free_b, total_b = cu.cuMemGetInfo()
        if int(status):
            raise RuntimeError(f"CUDA error: {status}")
        used_b = int(total_b) - int(free_b)
        self.total_vram_bytes = int(total_b)
        if used_b > self.peak_used_bytes:
            self.peak_used_bytes = used_b
        return used_b, int(total_b)

    def close(self) -> None:
        for b in self.bufs.values():
            b.free()
        self.bufs.clear()

    def test_philox(
        self, seed: int, count: int
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        out_u = np.empty(count, dtype=np.float64)
        out_z = np.empty(count, dtype=np.float64)
        out_b = np.empty(count, dtype=np.float64)
        pu = self._buf("tp_u", out_u.nbytes)
        pz = self._buf("tp_z", out_z.nbytes)
        pb = self._buf("tp_b", out_b.nbytes)
        grid_x = (count + 255) // 256
        _launch(
            self.fn_philox,
            grid_x,
            256,
            [
                np.uint32(seed),
                np.uint32(count),
                np.uint64(pu),
                np.uint64(pz),
                np.uint64(pb),
            ],
        )
        _check(cu.cuCtxSynchronize())
        _d2h(pu, out_u)
        _d2h(pz, out_z)
        _d2h(pb, out_b)
        return out_u, out_z, out_b

    def run_p30c(
        self,
        *,
        x_logd: np.ndarray,
        bucket: np.ndarray,
        mu_base: np.ndarray,
        v_base: np.ndarray,
        h_arr: np.ndarray,
        theta_arr: np.ndarray,
        mean_x: np.ndarray,
        sxx: np.ndarray,
        n0: int,
        n1: int,
        n2: int,
        v0: float,
        arm: int,
        g: int,
        rep_start: int,
        seed: int,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        batch, n_ent = x_logd.shape
        n_blocks = batch * 48
        px = self._buf("p30_x", x_logd.nbytes)
        pb = self._buf("p30_b", bucket.nbytes)
        pmu = self._buf("p30_mu", mu_base.nbytes)
        pv = self._buf("p30_v", v_base.nbytes)
        ph = self._buf("p30_h", h_arr.nbytes)
        pth = self._buf("p30_th", theta_arr.nbytes)
        pmx = self._buf("p30_mx", mean_x.nbytes)
        psx = self._buf("p30_sx", sxx.nbytes)
        pwy = self._buf("p30_wy", n_blocks * n_ent * 7 * 8)
        pwe = self._buf("p30_we", n_blocks * n_ent * 5 * 8)
        hits = np.empty((batch, 48, 3), dtype=np.int32)
        clip = np.empty((batch, 48), dtype=np.int32)
        events = np.empty((batch, 48, 7), dtype=np.int32)
        phits = self._buf("p30_hits", hits.nbytes)
        pclip = self._buf("p30_clip", clip.nbytes)
        pevs = self._buf("p30_evs", events.nbytes)

        _h2d(px, x_logd)
        _h2d(pb, bucket)
        _h2d(pmu, mu_base)
        _h2d(pv, v_base)
        _h2d(ph, h_arr)
        _h2d(pth, theta_arr)
        _h2d(pmx, mean_x)
        _h2d(psx, sxx)

        _launch(
            self.fn_p30c,
            n_blocks,
            256,
            [
                np.uint64(px),
                np.uint64(pb),
                np.uint64(pmu),
                np.uint64(pv),
                np.uint64(ph),
                np.uint64(pth),
                np.uint64(pmx),
                np.uint64(psx),
                np.uint64(pwy),
                np.uint64(pwe),
                np.uint64(phits),
                np.uint64(pclip),
                np.uint64(pevs),
                np.int32(n_ent),
                np.int32(n0),
                np.int32(n1),
                np.int32(n2),
                np.float64(v0),
                np.int32(arm),
                np.int32(g),
                np.int32(rep_start),
                np.uint32(seed),
            ],
        )
        _check(cu.cuCtxSynchronize())
        _d2h(phits, hits)
        _d2h(pclip, clip)
        _d2h(pevs, events)
        return hits, clip, events

    def run_p31c(
        self,
        *,
        x_logd: np.ndarray,
        bucket: np.ndarray,
        mu_base: np.ndarray,
        v_base: np.ndarray,
        h_arr: np.ndarray,
        theta_arr: np.ndarray,
        scale_arr: np.ndarray,
        mean_x: np.ndarray,
        sxx: np.ndarray,
        n_ent: int,
        n0: int,
        n1: int,
        n2: int,
        v0: float,
        scenario: int,
        g: int,
        rep_start: int,
        seed: int,
    ) -> dict[str, np.ndarray]:
        batch, n_stride = x_logd.shape
        n_blocks = batch * 48
        px = self._buf("p31_x", x_logd.nbytes)
        pb = self._buf("p31_b", bucket.nbytes)
        pmu = self._buf("p31_mu", mu_base.nbytes)
        pv = self._buf("p31_v", v_base.nbytes)
        ph = self._buf("p31_h", h_arr.nbytes)
        pth = self._buf("p31_th", theta_arr.nbytes)
        psc = self._buf("p31_sc", scale_arr.nbytes)
        pmx = self._buf("p31_mx", mean_x.nbytes)
        psx = self._buf("p31_sx", sxx.nbytes)
        pwy = self._buf("p31_wy", n_blocks * n_stride * 7 * 8)
        pwe = self._buf("p31_we", n_blocks * n_stride * 5 * 8)

        hits = np.empty((batch, 48, 6, 3), dtype=np.int32)
        pos25 = np.empty((batch, 48, 6, 3), dtype=np.int32)
        pos40 = np.empty((batch, 48, 6, 3), dtype=np.int32)
        hflags = np.empty((batch, 48, 6, n2), dtype=np.uint8)
        hp25 = np.empty((batch, 48, 6, n2), dtype=np.uint8)
        hp40 = np.empty((batch, 48, 6, n2), dtype=np.uint8)
        hscal = np.empty((batch, 48, n2), dtype=np.uint8)
        hsev = np.empty((batch, 48, n2), dtype=np.uint8)
        au25 = np.empty((batch, 48, 6), dtype=np.float64)
        au40 = np.empty((batch, 48, 6), dtype=np.float64)
        qerr = np.empty((batch, 48, 6), dtype=np.float64)
        clip = np.empty((batch, 48), dtype=np.int32)

        phits = self._buf("p31_hits", hits.nbytes)
        pp25 = self._buf("p31_p25", pos25.nbytes)
        pp40 = self._buf("p31_p40", pos40.nbytes)
        phf = self._buf("p31_hf", hflags.nbytes)
        php25 = self._buf("p31_hp25", hp25.nbytes)
        php40 = self._buf("p31_hp40", hp40.nbytes)
        phsc = self._buf("p31_hsc", hscal.nbytes)
        phse = self._buf("p31_hse", hsev.nbytes)
        pau25 = self._buf("p31_au25", au25.nbytes)
        pau40 = self._buf("p31_au40", au40.nbytes)
        pqerr = self._buf("p31_qerr", qerr.nbytes)
        pclip = self._buf("p31_clip", clip.nbytes)

        _h2d(px, x_logd)
        _h2d(pb, bucket)
        _h2d(pmu, mu_base)
        _h2d(pv, v_base)
        _h2d(ph, h_arr)
        _h2d(pth, theta_arr)
        _h2d(psc, scale_arr)
        _h2d(pmx, mean_x)
        _h2d(psx, sxx)

        _launch(
            self.fn_p31c,
            n_blocks,
            256,
            [
                np.uint64(px),
                np.uint64(pb),
                np.uint64(pmu),
                np.uint64(pv),
                np.uint64(ph),
                np.uint64(pth),
                np.uint64(psc),
                np.uint64(pmx),
                np.uint64(psx),
                np.uint64(pwy),
                np.uint64(pwe),
                np.uint64(phits),
                np.uint64(pp25),
                np.uint64(pp40),
                np.uint64(phf),
                np.uint64(php25),
                np.uint64(php40),
                np.uint64(phsc),
                np.uint64(phse),
                np.uint64(pau25),
                np.uint64(pau40),
                np.uint64(pqerr),
                np.uint64(pclip),
                np.int32(n_ent),
                np.int32(n0),
                np.int32(n1),
                np.int32(n2),
                np.int32(n_stride),
                np.float64(v0),
                np.int32(scenario),
                np.int32(g),
                np.int32(rep_start),
                np.uint32(seed),
            ],
        )
        _check(cu.cuCtxSynchronize())
        _d2h(phits, hits)
        _d2h(pp25, pos25)
        _d2h(pp40, pos40)
        _d2h(phf, hflags)
        _d2h(php25, hp25)
        _d2h(php40, hp40)
        _d2h(phsc, hscal)
        _d2h(phse, hsev)
        _d2h(pau25, au25)
        _d2h(pau40, au40)
        _d2h(pqerr, qerr)
        _d2h(pclip, clip)
        return dict(
            hits=hits,
            pos25=pos25,
            pos40=pos40,
            hub_flags=hflags,
            hub_p25=hp25,
            hub_p40=hp40,
            hub_shock_cal=hscal,
            hub_shock_ev=hsev,
            auroc25=au25,
            auroc40=au40,
            qerr=qerr,
            clip=clip,
        )


def device_info() -> dict[str, str | int]:
    _check(cu.cuInit(0))
    dev = _check(cu.cuDeviceGet(0))
    name_raw = _check(cu.cuDeviceGetName(128, dev))
    name = bytes(name_raw).split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()
    major = _check(
        cu.cuDeviceGetAttribute(
            cu.CUdevice_attribute.CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR, dev
        )
    )
    minor = _check(
        cu.cuDeviceGetAttribute(
            cu.CUdevice_attribute.CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR, dev
        )
    )
    mp_count = _check(
        cu.cuDeviceGetAttribute(
            cu.CUdevice_attribute.CU_DEVICE_ATTRIBUTE_MULTIPROCESSOR_COUNT, dev
        )
    )
    total_mem = int(_check(cu.cuDeviceTotalMem(dev)))
    return dict(
        name=name,
        compute_capability=f"{major}.{minor}",
        multiprocessors=int(mp_count),
        total_vram_bytes=total_mem,
        nvrtc_version=".".join(str(x) for x in nvrtc.nvrtcVersion()[1:]),
    )


@contextmanager
def session() -> Iterator[P3CSession]:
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
            yield sess
        finally:
            sess.close()
