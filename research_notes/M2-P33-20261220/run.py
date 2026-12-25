"""P3.3 synthetic-only GPU runner (RTX 2050, native CUDA FP64).

Run from repository root with M2-P33-20261220 and M2-P3C-20261220 on PYTHONPATH.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import experiment as base
import numpy as np
from gpu_engine import (
    _Buf,
    _check,
    _d2h,
    _h2d,
    _launch,
    cu,
    device_info,
    nvrtc,
)

D = Path("research_notes/M2-P33-20261220")
OUT = Path("reports/figures_c/p33_20261220")
REG = OUT / "registration.json"
REPS, BATCH, SEED = 128, 16, 20336319
SCENES = ("local", "interaction", "global")
SCENE_IDS = (3, 4, 5)
ARMS = ("C0E0", "C0E1", "natural")
METHODS = ("EB_group", "EB_smyth", "EB_med", "EB_bmed")
DRIFTS = ("null", "drift_10pct", "drift_25pct", "drift_50pct", "drift_hub_only")
SIZES = (13, 23)
FILES = [
    *base.FILES,
    base.D / "results.py",
    Path("configs/schemas/experiment_manifest.schema.yaml"),
    *(D / f for f in ("design.md", "p33.cu", "run.py", "reference.py", "verify.py")),
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs() -> dict[str, str]:
    return {p.as_posix(): sha(p) for p in FILES}


def write_json(path: Path, data: Any) -> None:
    with path.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def drift_counts(n0: int, n1: int, n2: int) -> np.ndarray:
    """Exact [5, 3] int32 drifted entity counts per (drift_regime, bucket)."""
    return np.array(
        [
            [0, 0, 0],
            [round(0.10 * n0), round(0.10 * n1), max(2, round(0.10 * n2))],
            [round(0.25 * n0), round(0.25 * n1), round(0.25 * n2)],
            [round(0.50 * n0), round(0.50 * n1), round(0.50 * n2)],
            [0, 0, round(0.50 * n2)],
        ],
        dtype=np.int32,
    )


@lru_cache(maxsize=1)
def compile_ptx() -> bytes:
    source = (base.D / "kernels.cu").read_bytes() + b"\n" + (D / "p33.cu").read_bytes()
    prog = _check(nvrtc.nvrtcCreateProgram(source, b"p33.cu", 0, [], []))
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


class P33Session:
    def __init__(self, mod: Any, stack: ExitStack) -> None:
        self.fn = _check(cu.cuModuleGetFunction(mod, b"study33"))
        self.bufs: dict[str, _Buf] = {}
        self.stack = stack
        self.peak_vram = 0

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
        if used_b > self.peak_vram:
            self.peak_vram = used_b
        return used_b, int(total_b)

    def close(self) -> None:
        for b in self.bufs.values():
            b.free()
        self.bufs.clear()

    def launch(
        self,
        *,
        params: np.ndarray,
        bucket: np.ndarray,
        k_drift: np.ndarray,
        n0: int,
        n1: int,
        n2: int,
        scene_id: int,
        arm: int,
        g: int,
        start: int,
        seed: int,
        v0: float,
    ) -> dict[str, np.ndarray]:
        batch = params.shape[0]
        n = n0 + n1 + n2
        n_blk = batch * 48

        null_hits = np.empty((batch, 48, 4, 3), dtype=np.int32)
        hflags = np.empty((batch, 48, 4, n2), dtype=np.uint8)
        dstats = np.empty((batch, 48, 4, 4, 3, 3), dtype=np.float64)
        bfeat = np.empty((batch, 48, 5, 6), dtype=np.float64)
        clip = np.empty((batch, 48), dtype=np.int32)

        pp = self._buf("p", params.nbytes)
        pb = self._buf("b", bucket.nbytes)
        pk = self._buf("k", k_drift.nbytes)
        pw = self._buf("w", n_blk * 24 * n * 8)
        pm = self._buf("m", n_blk * n * 4)
        pnh = self._buf("nh", null_hits.nbytes)
        phf = self._buf("hf", hflags.nbytes)
        pds = self._buf("ds", dstats.nbytes)
        pbf = self._buf("bf", bfeat.nbytes)
        pcl = self._buf("cl", clip.nbytes)

        _h2d(pp, params)
        _h2d(pb, bucket)
        _h2d(pk, k_drift)

        _launch(
            self.fn,
            n_blk,
            256,
            [
                np.uint64(pp),
                np.uint64(pb),
                np.uint64(pk),
                np.uint64(pw),
                np.uint64(pm),
                np.uint64(pnh),
                np.uint64(phf),
                np.uint64(pds),
                np.uint64(pbf),
                np.uint64(pcl),
                np.int32(n0),
                np.int32(n1),
                np.int32(n2),
                np.int32(scene_id),
                np.int32(arm),
                np.int32(g),
                np.int32(start),
                np.uint32(seed),
                np.float64(v0),
            ],
        )
        _check(cu.cuCtxSynchronize())
        _d2h(pnh, null_hits)
        _d2h(phf, hflags)
        _d2h(pds, dstats)
        _d2h(pbf, bfeat)
        _d2h(pcl, clip)
        return dict(
            null_hits=null_hits,
            hflags=hflags,
            drift_stats=dstats,
            block_feat=bfeat,
            clip=clip,
        )


@contextmanager
def session() -> Iterator[P33Session]:
    _check(cu.cuInit(0))
    dev = _check(cu.cuDeviceGet(0))
    ptx = compile_ptx()
    with ExitStack() as stack:
        ctx = _check(cu.cuCtxCreate(0, dev))
        stack.callback(lambda: _check(cu.cuCtxDestroy(ctx)))
        ptx_arr = np.frombuffer(ptx, dtype=np.uint8)
        mod = _check(cu.cuModuleLoadData(ptx_arr.ctypes.data))
        stack.callback(lambda: _check(cu.cuModuleUnload(mod)))
        sess = P33Session(mod, stack)
        try:
            yield sess
        finally:
            sess.close()


def pack_params(ent: dict[str, np.ndarray], n_ent: int) -> tuple[np.ndarray, np.ndarray]:
    """Pack [batch, 5*n_ent + 2] float64 params and [n_ent] int32 bucket array."""
    batch = ent["x_logd"].shape[0]
    params = np.empty((batch, 5 * n_ent + 2), dtype=np.float64)
    for r in range(batch):
        lx = ent["x_logd"][r, :n_ent]
        mx = float(lx.mean())
        sxx = float(((lx - mx) ** 2).sum())
        off = 0
        for arr in (
            lx,
            ent["mu_base"][r, :n_ent],
            ent["v_base"][r, :n_ent],
            ent["h_arr"][r, :n_ent],
            ent["theta_arr"][r, :n_ent],
        ):
            params[r, off : off + n_ent] = arr
            off += n_ent
        params[r, off] = mx
        params[r, off + 1] = sxx
    bucket = np.ascontiguousarray(ent["bucket"][0, :n_ent], dtype=np.int32)
    return params, bucket


def settings() -> dict[str, Any]:
    hw = device_info()
    if hw["name"] != "NVIDIA GeForce RTX 2050" or hw["compute_capability"] != "8.6":
        raise RuntimeError(hw)
    return dict(
        seed=SEED,
        reps=REPS,
        batch=BATCH,
        scenes=list(SCENES),
        arms=list(ARMS),
        methods=list(METHODS),
        drifts=list(DRIFTS),
        sizes=list(SIZES),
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
    OUT.mkdir(parents=True, exist_ok=False)
    write_json(
        REG,
        dict(
            registered=now(),
            git=dict(commit=commit, dirty_state=dirty),
            config=config,
        ),
    )
    print(sha(REG))


def check_reg(token: str) -> dict[str, Any]:
    if not __debug__ or len(token) != 64 or sha(REG) != token:
        raise ValueError("Registration mismatch or assertions disabled")
    reg = json.loads(REG.read_bytes())
    if settings() != reg["config"]:
        raise RuntimeError("Frozen input, environment or PTX changed")
    return reg


def execute(token: str) -> None:
    check_reg(token)
    raw = OUT / "raw"
    raw.mkdir(exist_ok=False)
    t0 = time.perf_counter()
    write_json(raw / "start.json", dict(started=now(), token=token))
    receipts = (raw / "receipts.jsonl").open("x", encoding="utf8", newline="\n")
    try:
        with receipts, session() as sess:
            for sc_i, (sc_name, sc_id) in enumerate(zip(SCENES, SCENE_IDS, strict=True)):
                for size in SIZES:
                    for ch in range(REPS // BATCH):
                        start = ch * BATCH
                        nh_all = np.empty((BATCH, 3, 8, 48, 4, 3), dtype=np.int32)
                        hf_all = np.empty((BATCH, 3, 8, 48, 4, size), dtype=np.uint8)
                        ds_all = np.empty((BATCH, 3, 8, 48, 4, 4, 3, 3), dtype=np.float64)
                        bf_all = np.empty((BATCH, 3, 8, 48, 5, 6), dtype=np.float64)
                        cl_all = np.empty((BATCH, 3, 8, 48), dtype=np.int32)
                        for g in range(8):
                            ent = base.make_entity_batch("id", g, start, BATCH)
                            n0, n1 = int(ent["n0"]), int(ent["n1"])
                            n_ent = n0 + n1 + size
                            params, bucket = pack_params(ent, n_ent)
                            k_d = drift_counts(n0, n1, size)
                            for arm_i in range(len(ARMS)):
                                res = sess.launch(
                                    params=params,
                                    bucket=bucket,
                                    k_drift=k_d,
                                    n0=n0,
                                    n1=n1,
                                    n2=size,
                                    scene_id=sc_id,
                                    arm=arm_i,
                                    g=g,
                                    start=start,
                                    seed=SEED,
                                    v0=float(ent["v0"]),
                                )
                                nh_all[:, arm_i, g] = res["null_hits"]
                                hf_all[:, arm_i, g] = res["hflags"]
                                ds_all[:, arm_i, g] = res["drift_stats"]
                                bf_all[:, arm_i, g] = res["block_feat"]
                                cl_all[:, arm_i, g] = res["clip"]
                        sess.record_vram()
                        name = f"{sc_name}_{size}_c{ch:02d}.npz"
                        path = raw / name
                        with path.open("xb") as f:
                            np.savez_compressed(
                                f,
                                null_hits=nh_all,
                                hflags=hf_all,
                                drift_stats=ds_all,
                                block_feat=bf_all,
                                clip=cl_all,
                            )
                        receipts.write(
                            json.dumps(
                                dict(
                                    file=name,
                                    scene=sc_name,
                                    size=size,
                                    chunk=ch,
                                    start=start,
                                    sha256=sha(path),
                                )
                            )
                            + "\n"
                        )
                        receipts.flush()
                    print(
                        f"[P3.3] {sc_name} size={size} done | "
                        f"elapsed={time.perf_counter()-t0:.1f}s | "
                        f"peak_vram={sess.peak_vram/1e6:.1f}MB",
                        flush=True,
                    )
            elapsed = time.perf_counter() - t0
            write_json(
                raw / "telemetry.json",
                dict(
                    finished=now(),
                    elapsed_seconds=round(elapsed, 3),
                    peak_vram_bytes=sess.peak_vram,
                    gpu=device_info(),
                    sc_count=sc_i + 1,
                ),
            )
            print(f"DONE P3.3 in {elapsed:.2f}s | peak VRAM={sess.peak_vram/1e6:.2f}MB")
    except Exception:
        raise


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "register":
        register()
    elif cmd == "run":
        execute(sys.argv[2])
    else:
        raise ValueError(f"Unknown command: {cmd}")
