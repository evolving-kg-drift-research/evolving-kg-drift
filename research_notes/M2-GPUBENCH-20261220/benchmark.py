"""Independent RTX 2050 GPU performance benchmark for frozen P3.3 kernel.

Measures:
  - PTXAS registers, spills, shared/local/const memory via cuLink + cuFuncGetAttribute
  - Exact SM occupancy & Ampere shared-memory carveout probe
  - CUDA-event timed batch sweep (8, 16, 32, 64) on T01 & T02 with WDDM TDR safety guard
  - Sustained nvidia-smi telemetry (GPU%, MEM%, power, clocks, temp)
  - Isolated phase-breakdown timing (data gen vs EB vs eval/medians vs O(N^2) AUROC)
  - Strict FP64 bit-exact cross-batch parity + pure-NumPy CPU parity checks

Zero modifications to prior M2-P3* code or artifacts.
"""

from __future__ import annotations

import csv
import ctypes
import hashlib
import json
import platform
import re
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import experiment as base
import numpy as np
import reference as p33_ref
import run as p33
from gpu_engine import _check, _d2h, _h2d, _launch, cu, device_info, nvrtc

HERE = Path("research_notes/M2-GPUBENCH-20261220")
OUT = Path("reports/figures_c/gpubench_p33_20261220")
TEST_SEED = 20339991
TOTAL_REPS = 64
BATCHES = (8, 16, 32, 64)
REPEATS = 3
TDR_SAFE_MS = 1650.0
SCENE_ID = 4  # interaction
ARM_ID = 2    # natural


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_combined_ptx(extra_path: Path | None = None) -> bytes:
    src = (base.D / "kernels.cu").read_bytes() + b"\n" + (p33.D / "p33.cu").read_bytes()
    if extra_path is not None:
        src += b"\n" + extra_path.read_bytes()
    prog = _check(nvrtc.nvrtcCreateProgram(src, b"bench.cu", 0, [], []))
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


def inspect_kernel_ptxas(ptx: bytes, dev: Any) -> tuple[Any, dict[str, Any]]:
    """Link PTX with verbose PTXAS log & query exact Driver API attributes/occupancy."""
    ptxas_log = ""
    try:
        log_buf = ctypes.create_string_buffer(65536)
        err_buf = ctypes.create_string_buffer(65536)
        opts = [
            cu.CUjit_option.CU_JIT_INFO_LOG_BUFFER,
            cu.CUjit_option.CU_JIT_INFO_LOG_BUFFER_SIZE_BYTES,
            cu.CUjit_option.CU_JIT_ERROR_LOG_BUFFER,
            cu.CUjit_option.CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES,
            cu.CUjit_option.CU_JIT_LOG_VERBOSE,
        ]
        vals = [
            ctypes.addressof(log_buf),
            65536,
            ctypes.addressof(err_buf),
            65536,
            1,
        ]
        link = _check(cu.cuLinkCreate(len(opts), opts, vals))
        try:
            ptx_arr = np.frombuffer(ptx, dtype=np.uint8)
            _check(
                cu.cuLinkAddData(
                    link,
                    cu.CUjitInputType.CU_JIT_INPUT_PTX,
                    ptx_arr.ctypes.data,
                    len(ptx),
                    b"p33.ptx",
                    0,
                    [],
                    [],
                )
            )
            status, cubin_ptr, cubin_sz = cu.cuLinkComplete(link)
            if int(status):
                raise RuntimeError(f"cuLinkComplete failed: {status}")
            cubin_bytes = ctypes.string_at(int(cubin_ptr), int(cubin_sz))
            ptxas_log = log_buf.value.decode("utf-8", errors="replace")
            mod = _check(
                cu.cuModuleLoadData(
                    np.frombuffer(cubin_bytes, dtype=np.uint8).ctypes.data
                )
            )
        finally:
            _check(cu.cuLinkDestroy(link))
    except Exception as exc:
        ptxas_log = f"cuLink unavailable ({exc}); falling back to cuModuleLoadData"
        ptx_arr = np.frombuffer(ptx, dtype=np.uint8)
        mod = _check(cu.cuModuleLoadData(ptx_arr.ctypes.data))

    fn = _check(cu.cuModuleGetFunction(mod, b"study33"))
    attr_map = {
        "num_regs": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_NUM_REGS,
        "local_bytes_per_thread": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_LOCAL_SIZE_BYTES,
        "shared_bytes_static": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_SHARED_SIZE_BYTES,
        "const_bytes": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_CONST_SIZE_BYTES,
        "max_threads_per_block": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_MAX_THREADS_PER_BLOCK,
    }
    attrs = {k: int(_check(cu.cuFuncGetAttribute(v, fn))) for k, v in attr_map.items()}
    max_threads_sm = int(
        _check(
            cu.cuDeviceGetAttribute(
                cu.CUdevice_attribute.CU_DEVICE_ATTRIBUTE_MAX_THREADS_PER_MULTIPROCESSOR,
                dev,
            )
        )
    )
    max_smem_sm = int(
        _check(
            cu.cuDeviceGetAttribute(
                cu.CUdevice_attribute.CU_DEVICE_ATTRIBUTE_MAX_SHARED_MEMORY_PER_MULTIPROCESSOR,
                dev,
            )
        )
    )
    max_smem_optin = int(
        _check(
            cu.cuDeviceGetAttribute(
                cu.CUdevice_attribute.CU_DEVICE_ATTRIBUTE_MAX_SHARED_MEMORY_PER_BLOCK_OPTIN,
                dev,
            )
        )
    )
    occ_default = int(_check(cu.cuOccupancyMaxActiveBlocksPerMultiprocessor(fn, 256, 0)))

    # Parse spill info from PTXAS verbose log if available
    spills = {}
    m_study = re.search(
        r"Function properties for study33(.*?)(?:Function properties for|$)",
        ptxas_log,
        re.S,
    )
    snippet = m_study.group(1) if m_study else ptxas_log
    for key, pat in (
        ("stack_frame_bytes", r"(\d+)\s+bytes\s+stack\s+frame"),
        ("spill_stores_bytes", r"(\d+)\s+bytes\s+spill\s+stores"),
        ("spill_loads_bytes", r"(\d+)\s+bytes\s+spill\s+loads"),
    ):
        m = re.search(pat, snippet)
        spills[key] = int(m.group(1)) if m else None
    m_regs = re.search(r"Used\s+(\d+)\s+registers", snippet)
    if m_regs:
        spills["ptxas_regs"] = int(m_regs.group(1))

    # Probe Ampere 100% shared-memory carveout (does not affect math)
    _check(
        cu.cuFuncSetAttribute(
            fn,
            cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_PREFERRED_SHARED_MEMORY_CARVEOUT,
            100,
        )
    )
    occ_carve100 = int(_check(cu.cuOccupancyMaxActiveBlocksPerMultiprocessor(fn, 256, 0)))
    # Reset to default carveout (-1) for baseline sweep
    _check(
        cu.cuFuncSetAttribute(
            fn,
            cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_PREFERRED_SHARED_MEMORY_CARVEOUT,
            -1,
        )
    )

    info = dict(
        attrs=attrs,
        spills=spills,
        max_threads_per_sm=max_threads_sm,
        max_shared_mem_per_sm_bytes=max_smem_sm,
        max_shared_mem_optin_bytes=max_smem_optin,
        active_blocks_per_sm_default=occ_default,
        occupancy_pct_default=round(occ_default * 256 * 100.0 / max_threads_sm, 2),
        active_blocks_per_sm_carveout100=occ_carve100,
        occupancy_pct_carveout100=round(occ_carve100 * 256 * 100.0 / max_threads_sm, 2),
        ptxas_log_excerpt=snippet.strip()[:1200],
    )
    return mod, info


class NvidiaSmiSampler:
    """Background nvidia-smi poller during sustained GPU execution."""

    def __init__(self, interval_s: float = 0.08) -> None:
        self.interval_s = interval_s
        self.stop_ev = threading.Event()
        self.samples: list[dict[str, float]] = []
        self.thread: threading.Thread | None = None

    def _run(self) -> None:
        while not self.stop_ev.is_set():
            try:
                out = subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=utilization.gpu,utilization.memory,memory.used,power.draw,clocks.sm,clocks.mem,temperature.gpu",
                        "--format=csv,noheader,nounits",
                    ],
                    text=True,
                    timeout=2,
                ).strip()
                parts = [float(x.strip()) for x in out.split(",")]
                self.samples.append(
                    dict(
                        gpu_util=parts[0],
                        mem_util=parts[1],
                        mem_used_mb=parts[2],
                        power_w=parts[3],
                        clock_sm_mhz=parts[4],
                        clock_mem_mhz=parts[5],
                        temp_c=parts[6],
                    )
                )
            except Exception:
                pass
            self.stop_ev.wait(self.interval_s)

    def start(self) -> None:
        self.samples.clear()
        self.stop_ev.clear()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self) -> dict[str, Any]:
        self.stop_ev.set()
        if self.thread is not None:
            self.thread.join(timeout=3)
        if not self.samples:
            return dict(n_samples=0)
        summary: dict[str, Any] = dict(n_samples=len(self.samples))
        for k in self.samples[0]:
            arr = np.array([s[k] for s in self.samples], dtype=np.float64)
            summary[f"{k}_med"] = round(float(np.median(arr)), 2)
            summary[f"{k}_max"] = round(float(np.max(arr)), 2)
        return summary


def alloc_buffers(batch: int, n: int, n2: int) -> tuple[dict[str, int], dict[str, np.ndarray], int]:
    """Allocate exact P3.3 device buffers and return (ptrs, host_outs, total_buf_bytes)."""
    n_blk = batch * 48
    nh = np.empty((batch, 48, 4, 3), dtype=np.int32)
    hf = np.empty((batch, 48, 4, n2), dtype=np.uint8)
    ds = np.empty((batch, 48, 4, 4, 3, 3), dtype=np.float64)
    bf = np.empty((batch, 48, 5, 6), dtype=np.float64)
    cl = np.empty((batch, 48), dtype=np.int32)
    sizes = {
        "p": batch * (5 * n + 2) * 8,
        "b": n * 4,
        "k": 15 * 4,
        "w": n_blk * 24 * n * 8,
        "m": n_blk * n * 4,
        "nh": nh.nbytes,
        "hf": hf.nbytes,
        "ds": ds.nbytes,
        "bf": bf.nbytes,
        "cl": cl.nbytes,
    }
    ptrs = {name: int(_check(cu.cuMemAlloc(((sz + 255) // 256) * 256))) for name, sz in sizes.items()}
    return ptrs, dict(null_hits=nh, hflags=hf, drift_stats=ds, block_feat=bf, clip=cl), sum(sizes.values())


def free_buffers(ptrs: dict[str, int]) -> None:
    for ptr in ptrs.values():
        _check(cu.cuMemFree(ptr))


def ev_elapsed_ms(ev0: Any, ev1: Any) -> float:
    return float(_check(cu.cuEventElapsedTime(ev0, ev1)))


def launch_timed(
    fn: Any,
    ptrs: dict[str, int],
    outs: dict[str, np.ndarray],
    params: np.ndarray,
    bucket: np.ndarray,
    k_drift: np.ndarray,
    n0: int,
    n1: int,
    n2: int,
    g: int,
    start: int,
    v0: float,
    events: list[Any],
    stop_phase: int | None = None,
) -> tuple[float, float, float]:
    e0, e1, e2, e3 = events
    batch = params.shape[0]
    n_blk = batch * 48
    args: list[Any] = [
        np.uint64(ptrs["p"]),
        np.uint64(ptrs["b"]),
        np.uint64(ptrs["k"]),
        np.uint64(ptrs["w"]),
        np.uint64(ptrs["m"]),
        np.uint64(ptrs["nh"]),
        np.uint64(ptrs["hf"]),
        np.uint64(ptrs["ds"]),
        np.uint64(ptrs["bf"]),
        np.uint64(ptrs["cl"]),
        np.int32(n0),
        np.int32(n1),
        np.int32(n2),
        np.int32(SCENE_ID),
        np.int32(ARM_ID),
        np.int32(g),
        np.int32(start),
        np.uint32(TEST_SEED),
        np.float64(v0),
    ]
    if stop_phase is not None:
        args.append(np.int32(stop_phase))

    _check(cu.cuEventRecord(e0, 0))
    _h2d(ptrs["p"], params)
    _h2d(ptrs["b"], bucket)
    _h2d(ptrs["k"], k_drift)
    _check(cu.cuEventRecord(e1, 0))
    _launch(fn, n_blk, 256, args)
    _check(cu.cuEventRecord(e2, 0))
    _d2h(ptrs["nh"], outs["null_hits"])
    _d2h(ptrs["hf"], outs["hflags"])
    _d2h(ptrs["ds"], outs["drift_stats"])
    _d2h(ptrs["bf"], outs["block_feat"])
    _d2h(ptrs["cl"], outs["clip"])
    _check(cu.cuEventRecord(e3, 0))
    _check(cu.cuEventSynchronize(e3))
    return ev_elapsed_ms(e0, e1), ev_elapsed_ms(e1, e2), ev_elapsed_ms(e2, e3)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    hw = device_info()
    print(f"GPU: {hw['name']} (sm_{hw['compute_capability']}, {hw['multiprocessors']} SMs)")

    _check(cu.cuInit(0))
    dev = _check(cu.cuDeviceGet(0))
    ctx = _check(cu.cuCtxCreate(0, dev))
    events = [_check(cu.cuEventCreate(0)) for _ in range(4)]

    try:
        ptx_frozen = compile_combined_ptx()
        mod_frozen, static_info = inspect_kernel_ptxas(ptx_frozen, dev)
        fn_study33 = _check(cu.cuModuleGetFunction(mod_frozen, b"study33"))
        print(
            f"[STATIC] regs={static_info['attrs']['num_regs']} "
            f"local_bytes/thread={static_info['attrs']['local_bytes_per_thread']} "
            f"smem_static={static_info['attrs']['shared_bytes_static']}B "
            f"occ_default={static_info['active_blocks_per_sm_default']} blk/SM ({static_info['occupancy_pct_default']}%) "
            f"occ_carve100={static_info['active_blocks_per_sm_carveout100']} blk/SM ({static_info['occupancy_pct_carveout100']}%)"
        )
        if static_info["spills"]:
            print(f"[PTXAS] {static_info['spills']}")

        # ------------------------------------------------------------------
        # Batch sweep across T01 (g=0, n2=13) and T02 (g=4, n2=23)
        # ------------------------------------------------------------------
        sweep_rows: list[dict[str, Any]] = []
        ref_outputs: dict[int, dict[str, np.ndarray]] = {}
        parity_checks: dict[str, Any] = {"cross_batch": {}, "cpu_checks": 0}
        configs = [("T01_13hub", 0, 13), ("T02_23hub", 4, 23)]

        for cfg_name, g, n2 in configs:
            ent_full = base.make_entity_batch("id", g, 0, TOTAL_REPS)
            n0, n1 = int(ent_full["n0"]), int(ent_full["n1"])
            n = n0 + n1 + n2
            v0 = float(ent_full["v0"])
            k_d = p33.drift_counts(n0, n1, n2)
            ref_outputs.clear()
            last_launch_ms = 0.0
            last_batch = 0

            print(f"\n=== Sweeping {cfg_name} (n={n}, {TOTAL_REPS} reps = {TOTAL_REPS*48} blocks) ===")
            for batch in BATCHES:
                # WDDM TDR safety guard before batch=64 on T02
                if cfg_name == "T02_23hub" and batch == 64 and last_batch == 32:
                    proj = 2.0 * last_launch_ms
                    if proj >= TDR_SAFE_MS:
                        print(f"  [GUARD] batch=64 skipped (projected {proj:.0f}ms >= {TDR_SAFE_MS:.0f}ms TDR limit)")
                        sweep_rows.append(
                            dict(
                                config=cfg_name, batch=batch, status="SKIPPED_TDR_GUARD",
                                projected_single_launch_ms=round(proj, 2),
                            )
                        )
                        continue

                ptrs, outs, buf_bytes = alloc_buffers(batch, n, n2)
                try:
                    # Query device VRAM after allocation
                    status, free_b, tot_b = cu.cuMemGetInfo()
                    if int(status):
                        raise RuntimeError(f"cuMemGetInfo: {status}")
                    dev_used_mb = (int(tot_b) - int(free_b)) / 1e6

                    # Untimed warmup launch
                    ew = base.make_entity_batch("id", g, 0, batch)
                    pw, bw = p33.pack_params(ew, n)
                    launch_timed(fn_study33, ptrs, outs, pw, bw, k_d, n0, n1, n2, g, 0, v0, events)

                    # 3 timed full sweeps of 64 reps
                    prep_list, h2d_list, kern_list, d2h_list, tot_list = [], [], [], [], []
                    saved: dict[str, np.ndarray] = {}
                    for rep_pass in range(REPEATS):
                        t_prep = t_h2d = t_kern = t_d2h = 0.0
                        t_wall0 = time.perf_counter()
                        if rep_pass == 0:
                            saved = {
                                "null_hits": np.empty((TOTAL_REPS, 48, 4, 3), dtype=np.int32),
                                "hflags": np.empty((TOTAL_REPS, 48, 4, n2), dtype=np.uint8),
                                "drift_stats": np.empty((TOTAL_REPS, 48, 4, 4, 3, 3), dtype=np.float64),
                                "block_feat": np.empty((TOTAL_REPS, 48, 5, 6), dtype=np.float64),
                                "clip": np.empty((TOTAL_REPS, 48), dtype=np.int32),
                            }
                        for start in range(0, TOTAL_REPS, batch):
                            tp0 = time.perf_counter()
                            es = base.make_entity_batch("id", g, start, batch)
                            ps, bs = p33.pack_params(es, n)
                            t_prep += (time.perf_counter() - tp0) * 1000.0
                            dh, dk, dd = launch_timed(
                                fn_study33, ptrs, outs, ps, bs, k_d, n0, n1, n2, g, start, v0, events
                            )
                            t_h2d += dh
                            t_kern += dk
                            t_d2h += dd
                            if rep_pass == 0:
                                for key in saved:
                                    saved[key][start : start + batch] = outs[key]
                        t_tot = (time.perf_counter() - t_wall0) * 1000.0
                        prep_list.append(t_prep)
                        h2d_list.append(t_h2d)
                        kern_list.append(t_kern)
                        d2h_list.append(t_d2h)
                        tot_list.append(t_tot)

                    # Strict bit-exact cross-batch FP64 verification
                    if not ref_outputs:
                        ref_outputs = saved
                    else:
                        for key in ref_outputs:
                            np.testing.assert_array_equal(saved[key], ref_outputs[key])
                        parity_checks["cross_batch"][f"{cfg_name}_b{batch}_vs_b8"] = "EXACT_BIT_MATCH"

                    # Sustained nvidia-smi telemetry (~2.5s active loop)
                    sampler = NvidiaSmiSampler(interval_s=0.08)
                    sampler.start()
                    t_s0 = time.perf_counter()
                    while (time.perf_counter() - t_s0) < 2.5:
                        launch_timed(fn_study33, ptrs, outs, pw, bw, k_d, n0, n1, n2, g, 0, v0, events)
                    tel = sampler.stop()

                    n_launches = TOTAL_REPS // batch
                    med_prep = float(np.median(prep_list))
                    med_h2d = float(np.median(h2d_list))
                    med_kern = float(np.median(kern_list))
                    med_d2h = float(np.median(d2h_list))
                    med_tot = float(np.median(tot_list))
                    single_launch_ms = med_kern / n_launches
                    last_launch_ms = single_launch_ms
                    last_batch = batch
                    h2d_bytes = (pw.nbytes + bw.nbytes + k_d.nbytes) * n_launches
                    d2h_bytes = sum(v.nbytes for v in outs.values()) * n_launches
                    pcie_bw = (h2d_bytes + d2h_bytes) / max((med_h2d + med_d2h) * 1e6, 1e-9)

                    row = dict(
                        config=cfg_name,
                        batch=batch,
                        status="OK",
                        cuda_blocks_per_launch=batch * 48,
                        n_launches=n_launches,
                        buffer_vram_mb=round(buf_bytes / 1e6, 2),
                        device_vram_used_mb=round(dev_used_mb, 2),
                        host_prep_ms=round(med_prep, 2),
                        h2d_ms=round(med_h2d, 2),
                        kernel_ms=round(med_kern, 2),
                        kernel_min_ms=round(float(np.min(kern_list)), 2),
                        kernel_max_ms=round(float(np.max(kern_list)), 2),
                        d2h_ms=round(med_d2h, 2),
                        total_e2e_ms=round(med_tot, 2),
                        single_launch_ms=round(single_launch_ms, 2),
                        blocks_per_sec_kernel=round((TOTAL_REPS * 48) / (med_kern / 1000.0), 1),
                        blocks_per_sec_e2e=round((TOTAL_REPS * 48) / (med_tot / 1000.0), 1),
                        pcie_bw_gbs=round(pcie_bw, 2),
                        gpu_util_med_pct=tel.get("gpu_util_med"),
                        gpu_util_max_pct=tel.get("gpu_util_max"),
                        mem_util_med_pct=tel.get("mem_util_med"),
                        mem_util_max_pct=tel.get("mem_util_max"),
                        power_w_med=tel.get("power_w_med"),
                        clock_sm_mhz_med=tel.get("clock_sm_mhz_med"),
                        temp_c_max=tel.get("temp_c_max"),
                        smi_samples=tel.get("n_samples", 0),
                    )
                    sweep_rows.append(row)
                    print(
                        f"  batch={batch:2d} | launch={single_launch_ms:6.1f}ms | "
                        f"kern={med_kern:7.1f}ms ({row['blocks_per_sec_kernel']:6.0f} blk/s) | "
                        f"e2e={med_tot:7.1f}ms | buf={buf_bytes/1e6:6.1f}MB | "
                        f"GPU={tel.get('gpu_util_med')}% MEM={tel.get('mem_util_med')}% "
                        f"PWR={tel.get('power_w_med')}W"
                    )
                finally:
                    free_buffers(ptrs)

            # Spot CPU verification on 6 blocks per config against batch=8 reference
            for rep_i in (0, 17, 63):
                e1 = base.make_entity_batch("id", g, rep_i, 1)
                for blk in (0, 29):
                    cref = p33_ref.cpu_block(e1, 0, blk, SCENE_ID, ARM_ID, n2, g, rep_i, TEST_SEED)
                    np.testing.assert_array_equal(ref_outputs["null_hits"][rep_i, blk], cref["null_hits"])
                    np.testing.assert_array_equal(ref_outputs["hflags"][rep_i, blk], cref["hflags"])
                    np.testing.assert_array_equal(ref_outputs["clip"][rep_i, blk], cref["clip"])
                    np.testing.assert_allclose(ref_outputs["drift_stats"][rep_i, blk], cref["drift_stats"], rtol=0, atol=1e-11)
                    np.testing.assert_allclose(ref_outputs["block_feat"][rep_i, blk], cref["block_feat"], rtol=0, atol=1e-11)
                    parity_checks["cpu_checks"] += 1

        # ------------------------------------------------------------------
        # Carveout 100% micro-test on T02 batch=16 (occupancy impact)
        # ------------------------------------------------------------------
        _check(
            cu.cuFuncSetAttribute(
                fn_study33,
                cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_PREFERRED_SHARED_MEMORY_CARVEOUT,
                100,
            )
        )
        e16 = base.make_entity_batch("id", 4, 0, 16)
        n0, n1 = int(e16["n0"]), int(e16["n1"])
        n = n0 + n1 + 23
        p16, b16 = p33.pack_params(e16, n)
        k16 = p33.drift_counts(n0, n1, 23)
        ptrs16, outs16, _ = alloc_buffers(16, n, 23)
        try:
            launch_timed(fn_study33, ptrs16, outs16, p16, b16, k16, n0, n1, 23, 4, 0, float(e16["v0"]), events)
            ct = [
                launch_timed(fn_study33, ptrs16, outs16, p16, b16, k16, n0, n1, 23, 4, 0, float(e16["v0"]), events)[1]
                for _ in range(5)
            ]
            carve100_ms = float(np.median(ct))
        finally:
            free_buffers(ptrs16)
        print(f"\n[CARVEOUT=100%] T02 batch=16 single launch median={carve100_ms:.2f}ms")

        # ------------------------------------------------------------------
        # Phase-isolated bottleneck diagnosis on T02 batch=16
        # ------------------------------------------------------------------
        ptx_ph = compile_combined_ptx(HERE / "bench_phases.cu")
        mod_ph = _check(cu.cuModuleLoadData(np.frombuffer(ptx_ph, dtype=np.uint8).ctypes.data))
        fn_ph = _check(cu.cuModuleGetFunction(mod_ph, b"study33_phased"))
        ptrs16, outs16, _ = alloc_buffers(16, n, 23)
        phase_rows: list[dict[str, Any]] = []
        cum_ms: dict[int, float] = {}
        try:
            for sp, pname in (
                (1, "1_data_gen_philox"),
                (2, "2_eb_calibration_sort"),
                (3, "3_drift_eval_medians"),
                (4, "4_full_with_auroc"),
            ):
                # Warmup
                launch_timed(fn_ph, ptrs16, outs16, p16, b16, k16, n0, n1, 23, 4, 0, float(e16["v0"]), events, stop_phase=sp)
                ts = [
                    launch_timed(fn_ph, ptrs16, outs16, p16, b16, k16, n0, n1, 23, 4, 0, float(e16["v0"]), events, stop_phase=sp)[1]
                    for _ in range(5)
                ]
                med = float(np.median(ts))
                cum_ms[sp] = med
                delta = med - cum_ms.get(sp - 1, 0.0)
                phase_rows.append(dict(phase=pname, cumulative_ms=round(med, 3), delta_ms=round(delta, 3)))
            tot_p = cum_ms[4]
            for pr in phase_rows:
                pr["share_pct"] = round(pr["delta_ms"] * 100.0 / tot_p, 2)
                print(f"  [PHASE] {pr['phase']:24s} cum={pr['cumulative_ms']:7.2f}ms  delta={pr['delta_ms']:7.2f}ms ({pr['share_pct']:5.1f}%)")
        finally:
            free_buffers(ptrs16)

        _check(cu.cuModuleUnload(mod_ph))
        _check(cu.cuModuleUnload(mod_frozen))
    finally:
        for ev in events:
            _check(cu.cuEventDestroy(ev))
        _check(cu.cuCtxDestroy(ctx))

    # Write CSV & JSON artifacts
    sweep_keys = sorted({k for row in sweep_rows for k in row})
    with (OUT / "batch_sweep.csv").open("w", encoding="utf8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=sweep_keys)
        w.writeheader()
        w.writerows(sweep_rows)
    with (OUT / "phase_breakdown.csv").open("w", encoding="utf8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(phase_rows[0]))
        w.writeheader()
        w.writerows(phase_rows)

    results = dict(
        timestamp=datetime.now(timezone.utc).isoformat(),
        gpu=hw,
        environment=dict(python=platform.python_version(), numpy=np.__version__, os=platform.platform()),
        static_profile=static_info,
        carveout100_t02_b16_ms=round(carve100_ms, 3),
        parity_checks=parity_checks,
        batch_sweep=sweep_rows,
        phase_breakdown=phase_rows,
    )
    (OUT / "results.json").write_text(json.dumps(results, indent=2), encoding="utf8")

    art_files = [
        HERE / "bench_phases.cu",
        HERE / "benchmark.py",
        OUT / "batch_sweep.csv",
        OUT / "phase_breakdown.csv",
        OUT / "results.json",
    ]
    manifest = dict(
        experiment_id="gpubench_p33_20261220",
        protocol_version="v1-draft",
        seed=TEST_SEED,
        git=dict(
            commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--porcelain"])),
        ),
        inputs=dict(
            data_hash=sha(base.D / "kernels.cu"),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            config_hash=sha(p33.D / "p33.cu"),
        ),
        environment=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
            cuda=f"nvrtc-{hw['nvrtc_version']}-sm_{hw['compute_capability']}",
        ),
        hardware=dict(cpu=platform.processor(), gpu=hw["name"], ram=16890519552),
        artifacts=dict(hashes={p.as_posix(): sha(p) for p in art_files}),
        access=dict(state="dev", timestamp=datetime.now(timezone.utc).isoformat(), actor_or_runner="GPUBENCH-RTX2050"),
    )
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"\n[PASS] Benchmark complete | cpu_checks={parity_checks['cpu_checks']} | wrote {OUT / 'manifest.json'}")


if __name__ == "__main__":
    main()
