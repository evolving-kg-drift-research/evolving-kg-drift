"""P3.4a CUDA optimization & bit-exact verification harness on RTX 2050.

Tests:
  1. Synthetic tie-handling unit tests for parallel rank-sum AUROC (exact bit match)
  2. Static hardware/occupancy profile for V0_p33, V1_ranksum, V2_ranksum_regcap, V3_k1/k2/k3
  3. Head-to-head ablation (64 reps = 3,072 blocks, batch=16) on T01 & T02
  4. Strict bit-exact FP64 parity of V1, V2, V3 vs frozen V0_p33 + 12 CPU checks
  5. Batch sweep (8, 16, 32[, 64 if TDR-safe]) for the fastest verified variant
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import experiment as base
import numpy as np
import reference as p33_ref
import run as p33
from gpu_engine import _check, _d2h, _h2d, _launch, cu, device_info, nvrtc

_gb_spec = importlib.util.spec_from_file_location(
    "gpubench_mod", Path("research_notes/M2-GPUBENCH-20261220/benchmark.py")
)
assert _gb_spec is not None and _gb_spec.loader is not None
gpubench = importlib.util.module_from_spec(_gb_spec)
_gb_spec.loader.exec_module(gpubench)

HERE = Path("research_notes/M2-P34A-20261220")
OUT = Path("reports/figures_c/p34a_20261220")
TEST_SEED = 20340001
gpubench.TEST_SEED = TEST_SEED
TOTAL_REPS = 64
REPEATS = 3
SCENE_ID = 4
ARM_ID = 2
TDR_SAFE_MS = 1650.0


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_p34a_ptx() -> bytes:
    src = (
        (base.D / "kernels.cu").read_bytes()
        + b"\n"
        + (p33.D / "p33.cu").read_bytes()
        + b"\n"
        + (HERE / "p34a.cu").read_bytes()
    )
    prog = _check(nvrtc.nvrtcCreateProgram(src, b"p34a.cu", 0, [], []))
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


def query_fn_profile(fn: Any, max_threads_sm: int) -> dict[str, Any]:
    attr_map = {
        "num_regs": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_NUM_REGS,
        "local_bytes": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_LOCAL_SIZE_BYTES,
        "shared_bytes": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_SHARED_SIZE_BYTES,
        "max_threads": cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_MAX_THREADS_PER_BLOCK,
    }
    attrs = {k: int(_check(cu.cuFuncGetAttribute(v, fn))) for k, v in attr_map.items()}
    occ_def = int(_check(cu.cuOccupancyMaxActiveBlocksPerMultiprocessor(fn, 256, 0)))
    _check(
        cu.cuFuncSetAttribute(
            fn,
            cu.CUfunction_attribute.CU_FUNC_ATTRIBUTE_PREFERRED_SHARED_MEMORY_CARVEOUT,
            100,
        )
    )
    occ_100 = int(_check(cu.cuOccupancyMaxActiveBlocksPerMultiprocessor(fn, 256, 0)))
    return dict(
        **attrs,
        blk_sm_default=occ_def,
        occ_default_pct=round(occ_def * 256 * 100.0 / max_threads_sm, 2),
        blk_sm_carve100=occ_100,
        occ_carve100_pct=round(occ_100 * 256 * 100.0 / max_threads_sm, 2),
    )


def run_tie_unit_tests(fn_test: Any) -> int:
    """Assert bit-exact parity of ranksum_auroc vs pairwise O(N^2) on 6 tie cases."""
    rng = np.random.default_rng(TEST_SEED)
    cases = []
    # 1. No ties (n=516, half drifted)
    s1 = rng.normal(size=516)
    m1 = np.zeros(516, dtype=np.int32)
    m1[:258] = 1
    cases.append(("no_ties_516", s1, m1))
    # 2. All tied (n=250)
    cases.append(("all_tied_250", np.full(250, 0.5, dtype=np.float64), (np.arange(250) < 125).astype(np.int32)))
    # 3. 50% tied at LOG_U (n=23)
    s3 = rng.normal(size=23)
    s3[s3 > 0.0] = 0.6931476805598204
    m3 = (np.arange(23) % 2 == 0).astype(np.int32)
    cases.append(("clip_ties_23", s3, m3))
    # 4. Alternating tie blocks (n=60)
    s4 = np.repeat(np.arange(10, dtype=np.float64), 6)
    m4 = (np.arange(60) % 3 == 0).astype(np.int32)
    cases.append(("alt_blocks_60", s4, m4))
    # 5. Single positive (n=13)
    s5 = rng.normal(size=13)
    m5 = np.zeros(13, dtype=np.int32)
    m5[7] = 1
    cases.append(("single_pos_13", s5, m5))
    # 6. Single negative (n=13)
    s6 = rng.normal(size=13)
    m6 = np.ones(13, dtype=np.int32)
    m6[4] = 0
    cases.append(("single_neg_13", s6, m6))

    for cname, scores, mask in cases:
        scores = np.ascontiguousarray(scores, dtype=np.float64)
        mask = np.ascontiguousarray(mask, dtype=np.int32)
        k_d = int(mask.sum())
        out = np.empty(1, dtype=np.float64)
        ps = int(_check(cu.cuMemAlloc(((scores.nbytes + 255) // 256) * 256)))
        pm = int(_check(cu.cuMemAlloc(((mask.nbytes + 255) // 256) * 256)))
        po = int(_check(cu.cuMemAlloc(256)))
        try:
            _h2d(ps, scores)
            _h2d(pm, mask)
            _launch(
                fn_test, 1, 256,
                [np.uint64(ps), np.uint64(pm), np.int32(len(scores)), np.int32(k_d), np.uint64(po)],
            )
            _check(cu.cuCtxSynchronize())
            _d2h(po, out)
        finally:
            _check(cu.cuMemFree(ps))
            _check(cu.cuMemFree(pm))
            _check(cu.cuMemFree(po))
        pos = scores[mask == 1][:, None]
        neg = scores[mask == 0][None, :]
        ref = float(((pos > neg) + 0.5 * (pos == neg)).mean())
        assert out[0] == ref, f"Tie test {cname} mismatch: got={out[0]!r} ref={ref!r}"
    return len(cases)


def launch_split3(
    fn_k1: Any, fn_k2: Any, fn_k3: Any,
    ptrs: dict[str, int], ptr_crits: int, outs: dict[str, np.ndarray],
    params: np.ndarray, bucket: np.ndarray, k_drift: np.ndarray,
    n0: int, n1: int, n2: int, g: int, start: int, v0: float,
    evs: list[Any],
) -> tuple[float, float, float, float, float]:
    e0, e1, e2, e3, e4, e5 = evs
    batch = params.shape[0]
    n_blk = batch * 48
    _check(cu.cuEventRecord(e0, 0))
    _h2d(ptrs["p"], params)
    _h2d(ptrs["b"], bucket)
    _h2d(ptrs["k"], k_drift)
    _check(cu.cuEventRecord(e1, 0))
    _launch(
        fn_k1, n_blk, 256,
        [
            np.uint64(ptrs["p"]), np.uint64(ptrs["b"]), np.uint64(ptrs["w"]), np.uint64(ptrs["cl"]),
            np.int32(n0), np.int32(n1), np.int32(n2), np.int32(SCENE_ID), np.int32(ARM_ID),
            np.int32(g), np.int32(start), np.uint32(TEST_SEED), np.float64(v0),
        ],
    )
    _check(cu.cuEventRecord(e2, 0))
    _launch(
        fn_k2, n_blk, 256,
        [
            np.uint64(ptrs["p"]), np.uint64(ptrs["b"]), np.uint64(ptrs["w"]), np.uint64(ptr_crits),
            np.int32(n0), np.int32(n1), np.int32(n2),
        ],
    )
    _check(cu.cuEventRecord(e3, 0))
    _launch(
        fn_k3, n_blk, 256,
        [
            np.uint64(ptrs["b"]), np.uint64(ptrs["k"]), np.uint64(ptrs["w"]), np.uint64(ptrs["m"]),
            np.uint64(ptr_crits), np.uint64(ptrs["nh"]), np.uint64(ptrs["hf"]),
            np.uint64(ptrs["ds"]), np.uint64(ptrs["bf"]),
            np.int32(n0), np.int32(n1), np.int32(n2),
        ],
    )
    _check(cu.cuEventRecord(e4, 0))
    _d2h(ptrs["nh"], outs["null_hits"])
    _d2h(ptrs["hf"], outs["hflags"])
    _d2h(ptrs["ds"], outs["drift_stats"])
    _d2h(ptrs["bf"], outs["block_feat"])
    _d2h(ptrs["cl"], outs["clip"])
    _check(cu.cuEventRecord(e5, 0))
    _check(cu.cuEventSynchronize(e5))
    return (
        gpubench.ev_elapsed_ms(e0, e1),
        gpubench.ev_elapsed_ms(e1, e2),
        gpubench.ev_elapsed_ms(e2, e3),
        gpubench.ev_elapsed_ms(e3, e4),
        gpubench.ev_elapsed_ms(e4, e5),
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    hw = device_info()
    print(f"GPU: {hw['name']} (sm_{hw['compute_capability']}, {hw['multiprocessors']} SMs)")

    _check(cu.cuInit(0))
    dev = _check(cu.cuDeviceGet(0))
    ctx = _check(cu.cuCtxCreate(0, dev))
    evs4 = [_check(cu.cuEventCreate(0)) for _ in range(4)]
    evs6 = [_check(cu.cuEventCreate(0)) for _ in range(6)]

    try:
        ptx = compile_p34a_ptx()
        mod = _check(cu.cuModuleLoadData(np.frombuffer(ptx, dtype=np.uint8).ctypes.data))
        fn_test = _check(cu.cuModuleGetFunction(mod, b"test_ranksum_kernel"))
        fn_v0 = _check(cu.cuModuleGetFunction(mod, b"study33"))
        fn_v1 = _check(cu.cuModuleGetFunction(mod, b"study34_v1"))
        fn_v2 = _check(cu.cuModuleGetFunction(mod, b"study34_v2"))
        fn_k1 = _check(cu.cuModuleGetFunction(mod, b"k1_generate"))
        fn_k2 = _check(cu.cuModuleGetFunction(mod, b"k2_calibrate"))
        fn_k3 = _check(cu.cuModuleGetFunction(mod, b"k3_evaluate"))

        max_threads_sm = int(
            _check(
                cu.cuDeviceGetAttribute(
                    cu.CUdevice_attribute.CU_DEVICE_ATTRIBUTE_MAX_THREADS_PER_MULTIPROCESSOR, dev
                )
            )
        )

        # 1. Tie unit tests
        n_ties = run_tie_unit_tests(fn_test)
        print(f"[PASS] Rank-sum tie unit tests: {n_ties}/{n_ties} EXACT bit match")

        # 2. Static hardware/occupancy profiles
        profiles = {
            "V0_p33": query_fn_profile(fn_v0, max_threads_sm),
            "V1_ranksum": query_fn_profile(fn_v1, max_threads_sm),
            "V2_ranksum_regcap": query_fn_profile(fn_v2, max_threads_sm),
            "V3_k1_generate": query_fn_profile(fn_k1, max_threads_sm),
            "V3_k2_calibrate": query_fn_profile(fn_k2, max_threads_sm),
            "V3_k3_evaluate": query_fn_profile(fn_k3, max_threads_sm),
        }
        print("\n=== STATIC KERNEL PROFILES ===")
        for name, pr in profiles.items():
            print(
                f"  {name:18s} regs={pr['num_regs']:3d} local={pr['local_bytes']:3d}B "
                f"smem={pr['shared_bytes']:5d}B occ_def={pr['blk_sm_default']}({pr['occ_default_pct']:5.1f}%) "
                f"occ_100={pr['blk_sm_carve100']}({pr['occ_carve100_pct']:5.1f}%)"
            )

        # 3. Ablation (V0 vs V1 vs V2 vs V3) at batch=16, 64 reps = 3,072 blocks
        ablation_rows: list[dict[str, Any]] = []
        parity_summary: dict[str, Any] = {"tie_tests": n_ties, "vs_v0": {}, "cpu_checks": 0, "cross_batch": {}}
        configs = [("T01_13hub", 0, 13), ("T02_23hub", 4, 23)]
        fastest_variant: dict[str, str] = {}

        for cfg_name, g, n2 in configs:
            ent0 = base.make_entity_batch("id", g, 0, 16)
            n0, n1 = int(ent0["n0"]), int(ent0["n1"])
            n = n0 + n1 + n2
            v0_val = float(ent0["v0"])
            k_d = p33.drift_counts(n0, n1, n2)
            # Pre-prepare all 4 batches of 16 reps
            batches_data = []
            for start in range(0, TOTAL_REPS, 16):
                es = base.make_entity_batch("id", g, start, 16)
                ps, bs = p33.pack_params(es, n)
                batches_data.append((start, ps, bs))

            ptrs, outs, buf_bytes = gpubench.alloc_buffers(16, n, n2)
            ptr_crits = int(_check(cu.cuMemAlloc(((16 * 48 * 4 * 8 + 255) // 256) * 256)))
            v0_saved: dict[str, np.ndarray] | None = None
            v0_kern_ms = 0.0
            best_ms = 1e30
            best_name = ""

            print(f"\n=== ABLATION {cfg_name} (n={n}, batch=16, {TOTAL_REPS} reps = 3,072 blocks) ===")
            try:
                for vname, fn in (
                    ("V0_p33", fn_v0),
                    ("V1_ranksum", fn_v1),
                    ("V2_ranksum_regcap", fn_v2),
                    ("V3_split3", None),
                ):
                    # Warmup
                    if fn is not None:
                        gpubench.launch_timed(fn, ptrs, outs, batches_data[0][1], batches_data[0][2], k_d, n0, n1, n2, g, 0, v0_val, evs4)
                    else:
                        launch_split3(fn_k1, fn_k2, fn_k3, ptrs, ptr_crits, outs, batches_data[0][1], batches_data[0][2], k_d, n0, n1, n2, g, 0, v0_val, evs6)

                    kern_list, k1_l, k2_l, k3_l = [], [], [], []
                    saved: dict[str, np.ndarray] = {}
                    for rep_p in range(REPEATS):
                        tk = tk1 = tk2 = tk3 = 0.0
                        if rep_p == 0:
                            saved = {
                                "null_hits": np.empty((TOTAL_REPS, 48, 4, 3), dtype=np.int32),
                                "hflags": np.empty((TOTAL_REPS, 48, 4, n2), dtype=np.uint8),
                                "drift_stats": np.empty((TOTAL_REPS, 48, 4, 4, 3, 3), dtype=np.float64),
                                "block_feat": np.empty((TOTAL_REPS, 48, 5, 6), dtype=np.float64),
                                "clip": np.empty((TOTAL_REPS, 48), dtype=np.int32),
                            }
                        for start, ps, bs in batches_data:
                            if fn is not None:
                                _, dk, _ = gpubench.launch_timed(fn, ptrs, outs, ps, bs, k_d, n0, n1, n2, g, start, v0_val, evs4)
                                tk += dk
                            else:
                                _, d1, d2, d3, _ = launch_split3(fn_k1, fn_k2, fn_k3, ptrs, ptr_crits, outs, ps, bs, k_d, n0, n1, n2, g, start, v0_val, evs6)
                                tk1 += d1
                                tk2 += d2
                                tk3 += d3
                                tk += d1 + d2 + d3
                            if rep_p == 0:
                                for key in saved:
                                    saved[key][start : start + 16] = outs[key]
                        kern_list.append(tk)
                        k1_l.append(tk1)
                        k2_l.append(tk2)
                        k3_l.append(tk3)

                    med_k = float(np.median(kern_list))
                    if vname == "V0_p33":
                        v0_saved = saved
                        v0_kern_ms = med_k
                    else:
                        assert v0_saved is not None
                        for key in v0_saved:
                            np.testing.assert_array_equal(saved[key], v0_saved[key])
                        parity_summary["vs_v0"][f"{cfg_name}_{vname}"] = "EXACT_BIT_MATCH"
                        if med_k < best_ms:
                            best_ms = med_k
                            best_name = vname

                    sp = v0_kern_ms / med_k
                    row = dict(
                        config=cfg_name,
                        variant=vname,
                        kernel_ms=round(med_k, 2),
                        single_launch_ms=round(med_k / 4.0, 2),
                        blocks_per_sec=round(3072.0 / (med_k / 1000.0), 1),
                        speedup_vs_v0=round(sp, 3),
                        k1_ms=round(float(np.median(k1_l)), 2) if fn is None else None,
                        k2_ms=round(float(np.median(k2_l)), 2) if fn is None else None,
                        k3_ms=round(float(np.median(k3_l)), 2) if fn is None else None,
                        parity="BASELINE" if vname == "V0_p33" else "EXACT_BIT_MATCH",
                    )
                    ablation_rows.append(row)
                    extra = f" (k1={row['k1_ms']} k2={row['k2_ms']} k3={row['k3_ms']})" if fn is None else ""
                    print(
                        f"  {vname:18s} kern={med_k:7.2f}ms  launch={row['single_launch_ms']:6.2f}ms  "
                        f"{row['blocks_per_sec']:6.0f} blk/s  speedup={sp:.3f}x  [{row['parity']}]{extra}"
                    )

                # Spot CPU checks against V0 saved outputs (6 blocks/config = 12 total)
                assert v0_saved is not None
                for rep_i in (0, 23, 63):
                    e1 = base.make_entity_batch("id", g, rep_i, 1)
                    for blk in (0, 29):
                        cref = p33_ref.cpu_block(e1, 0, blk, SCENE_ID, ARM_ID, n2, g, rep_i, TEST_SEED)
                        np.testing.assert_array_equal(v0_saved["null_hits"][rep_i, blk], cref["null_hits"])
                        np.testing.assert_array_equal(v0_saved["hflags"][rep_i, blk], cref["hflags"])
                        np.testing.assert_array_equal(v0_saved["clip"][rep_i, blk], cref["clip"])
                        np.testing.assert_allclose(v0_saved["drift_stats"][rep_i, blk], cref["drift_stats"], rtol=0, atol=1e-11)
                        np.testing.assert_allclose(v0_saved["block_feat"][rep_i, blk], cref["block_feat"], rtol=0, atol=1e-11)
                        parity_summary["cpu_checks"] += 1
            finally:
                gpubench.free_buffers(ptrs)
                _check(cu.cuMemFree(ptr_crits))
            fastest_variant[cfg_name] = best_name

        # 4. Batch sweep (8, 16, 32[, 64 if TDR-safe]) for fastest verified variant
        sweep_rows: list[dict[str, Any]] = []
        fn_map = {"V1_ranksum": fn_v1, "V2_ranksum_regcap": fn_v2, "V3_split3": None}
        for cfg_name, g, n2 in configs:
            vname = fastest_variant[cfg_name]
            fn = fn_map[vname]
            ent0 = base.make_entity_batch("id", g, 0, 1)
            n0, n1 = int(ent0["n0"]), int(ent0["n1"])
            n = n0 + n1 + n2
            v0_val = float(ent0["v0"])
            k_d = p33.drift_counts(n0, n1, n2)
            ref_b8: dict[str, np.ndarray] | None = None
            last_launch_ms = 0.0
            print(f"\n=== BATCH SWEEP for {cfg_name} using {vname} ===")

            for batch in (8, 16, 32, 64):
                if cfg_name == "T02_23hub" and batch == 64 and 2.0 * last_launch_ms >= TDR_SAFE_MS:
                    print(f"  [GUARD] batch=64 skipped (projected {2*last_launch_ms:.0f}ms >= {TDR_SAFE_MS:.0f}ms)")
                    sweep_rows.append(dict(config=cfg_name, variant=vname, batch=batch, status="SKIPPED_TDR_GUARD"))
                    continue
                ptrs, outs, buf_bytes = gpubench.alloc_buffers(batch, n, n2)
                ptr_crits = int(_check(cu.cuMemAlloc(((batch * 48 * 4 * 8 + 255) // 256) * 256)))
                try:
                    status, free_b, tot_b = cu.cuMemGetInfo()
                    if int(status):
                        raise RuntimeError(status)
                    dev_used_mb = (int(tot_b) - int(free_b)) / 1e6
                    ew = base.make_entity_batch("id", g, 0, batch)
                    pw, bw = p33.pack_params(ew, n)
                    if fn is not None:
                        gpubench.launch_timed(fn, ptrs, outs, pw, bw, k_d, n0, n1, n2, g, 0, v0_val, evs4)
                    else:
                        launch_split3(fn_k1, fn_k2, fn_k3, ptrs, ptr_crits, outs, pw, bw, k_d, n0, n1, n2, g, 0, v0_val, evs6)

                    kern_l, tot_l = [], []
                    saved = {}
                    for rep_p in range(REPEATS):
                        tk = 0.0
                        t0 = time.perf_counter()
                        if rep_p == 0:
                            saved = {
                                "null_hits": np.empty((TOTAL_REPS, 48, 4, 3), dtype=np.int32),
                                "hflags": np.empty((TOTAL_REPS, 48, 4, n2), dtype=np.uint8),
                                "drift_stats": np.empty((TOTAL_REPS, 48, 4, 4, 3, 3), dtype=np.float64),
                                "block_feat": np.empty((TOTAL_REPS, 48, 5, 6), dtype=np.float64),
                                "clip": np.empty((TOTAL_REPS, 48), dtype=np.int32),
                            }
                        for start in range(0, TOTAL_REPS, batch):
                            es = base.make_entity_batch("id", g, start, batch)
                            ps, bs = p33.pack_params(es, n)
                            if fn is not None:
                                _, dk, _ = gpubench.launch_timed(fn, ptrs, outs, ps, bs, k_d, n0, n1, n2, g, start, v0_val, evs4)
                                tk += dk
                            else:
                                _, d1, d2, d3, _ = launch_split3(fn_k1, fn_k2, fn_k3, ptrs, ptr_crits, outs, ps, bs, k_d, n0, n1, n2, g, start, v0_val, evs6)
                                tk += d1 + d2 + d3
                            if rep_p == 0:
                                for key in saved:
                                    saved[key][start : start + batch] = outs[key]
                        kern_l.append(tk)
                        tot_l.append((time.perf_counter() - t0) * 1000.0)

                    if ref_b8 is None:
                        ref_b8 = saved
                    else:
                        for key in ref_b8:
                            np.testing.assert_array_equal(saved[key], ref_b8[key])
                        parity_summary["cross_batch"][f"{cfg_name}_{vname}_b{batch}_vs_b8"] = "EXACT_BIT_MATCH"

                    sampler = gpubench.NvidiaSmiSampler(interval_s=0.08)
                    sampler.start()
                    ts0 = time.perf_counter()
                    while (time.perf_counter() - ts0) < 2.0:
                        if fn is not None:
                            gpubench.launch_timed(fn, ptrs, outs, pw, bw, k_d, n0, n1, n2, g, 0, v0_val, evs4)
                        else:
                            launch_split3(fn_k1, fn_k2, fn_k3, ptrs, ptr_crits, outs, pw, bw, k_d, n0, n1, n2, g, 0, v0_val, evs6)
                    tel = sampler.stop()

                    med_k = float(np.median(kern_l))
                    med_t = float(np.median(tot_l))
                    sl_ms = med_k / (TOTAL_REPS // batch)
                    last_launch_ms = sl_ms
                    row = dict(
                        config=cfg_name, variant=vname, batch=batch, status="OK",
                        launch_ms=round(sl_ms, 2), kernel_ms=round(med_k, 2), e2e_ms=round(med_t, 2),
                        blocks_per_sec=round(3072.0 / (med_k / 1000.0), 1),
                        buffer_mb=round((buf_bytes + batch * 48 * 4 * 8) / 1e6, 2),
                        device_vram_mb=round(dev_used_mb, 2),
                        gpu_util_med=tel.get("gpu_util_med"),
                        mem_util_med=tel.get("mem_util_med"),
                        power_w_med=tel.get("power_w_med"),
                    )
                    sweep_rows.append(row)
                    print(
                        f"  batch={batch:2d} | launch={sl_ms:6.2f}ms | kern={med_k:7.2f}ms "
                        f"({row['blocks_per_sec']:6.0f} blk/s) | buf={row['buffer_mb']:6.1f}MB | "
                        f"GPU={row['gpu_util_med']}% MEM={row['mem_util_med']}% PWR={row['power_w_med']}W"
                    )
                finally:
                    gpubench.free_buffers(ptrs)
                    _check(cu.cuMemFree(ptr_crits))

        _check(cu.cuModuleUnload(mod))
    finally:
        for ev in evs4 + evs6:
            _check(cu.cuEventDestroy(ev))
        _check(cu.cuCtxDestroy(ctx))

    # Write outputs
    with (OUT / "ablation.csv").open("w", encoding="utf8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(ablation_rows[0]))
        w.writeheader()
        w.writerows(ablation_rows)
    skeys = sorted({k for row in sweep_rows for k in row})
    with (OUT / "batch_sweep.csv").open("w", encoding="utf8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=skeys)
        w.writeheader()
        w.writerows(sweep_rows)
    results = dict(
        timestamp=datetime.now(timezone.utc).isoformat(),
        gpu=hw,
        profiles=profiles,
        fastest_variant=fastest_variant,
        parity=parity_summary,
        ablation=ablation_rows,
        batch_sweep=sweep_rows,
    )
    (OUT / "results.json").write_text(json.dumps(results, indent=2), encoding="utf8")

    art_files = [HERE / "p34a.cu", HERE / "benchmark.py", OUT / "ablation.csv", OUT / "batch_sweep.csv", OUT / "results.json"]
    manifest = dict(
        experiment_id="p34a_cuda_opt_20261220",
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
        access=dict(state="dev", timestamp=datetime.now(timezone.utc).isoformat(), actor_or_runner="P3.4a-RTX2050"),
    )
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"\n[PASS] P3.4a COMPLETE | tie_tests={n_ties} | cpu_checks={parity_summary['cpu_checks']} | wrote {OUT / 'manifest.json'}")


if __name__ == "__main__":
    main()
