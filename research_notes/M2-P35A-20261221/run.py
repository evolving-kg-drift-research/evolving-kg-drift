"""P3.5a synthetic-only GPU runner: 18-feature single-pair identifiability on RTX 2050."""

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
from gpu_engine import _Buf, _check, _d2h, _h2d, _launch, cu, device_info, nvrtc

D = Path("research_notes/M2-P35A-20261221")
OUT = Path("reports/figures_c/p35a_20261221")
REG = OUT / "registration.json"
SEED = 20351256
REPS = 256
BATCH = 32
TRAIN_REPS = 128
SCENES = ("none", "local", "interaction", "global")
SCENE_IDS = (0, 3, 4, 5)
CAL_METHODS = ("EB_smyth", "EB_adaptive")
FRACS = (0.05, 0.10, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60, 0.75)
AMPS = (0.10, 0.25, 0.40)
PATS = ("uniform", "hub_only", "low_only")
SIZES = (13, 23)
NFEAT = 18
FEAT_NAMES = (
    "z_med_all",
    "z_q25_all",
    "z_q75_all",
    "z_med_low",
    "z_med_mid",
    "z_med_hub",
    "z_tail_low",
    "z_tail_mid",
    "z_tail_hub",
    "z_iqr_all",
    "z_skew_bowley",
    "z_sd_all",
    "z_mean_all",
    "z_q90_all",
    "z_q95_all",
    "z_kurt_excess",
    "z_hub_minus_low",
    "corr_z_logsd",
)
F6_IDX = (0, 3, 5, 6, 8, 16)
F17_IDX = tuple(range(17))
F18_IDX = tuple(range(18))

FILES = [
    *base.FILES,
    base.D / "results.py",
    Path("research_notes/M2-P33-20261220/p33.cu"),
    Path("research_notes/M2-P34A-20261220/p34a.cu"),
    Path("research_notes/M2-P34B-20261220/p34b.cu"),
    Path("configs/schemas/experiment_manifest.schema.yaml"),
    *(D / f for f in ("design.md", "p35a.cu", "run.py", "reference.py", "classify.py")),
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


def k_table(n0: int, n1: int, n2: int) -> np.ndarray:
    """Exact [9, 3] int32 active drifted counts per (fraction, bucket)."""
    rows = []
    for f in FRACS:
        rows.append([max(1, round(f * n0)), max(1, round(f * n1)), max(1, round(f * n2))])
    return np.array(rows, dtype=np.int32)


def pack_params(ent: dict[str, np.ndarray], n_ent: int) -> tuple[np.ndarray, np.ndarray]:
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


@lru_cache(maxsize=1)
def compile_ptx() -> bytes:
    src = (
        (base.D / "kernels.cu").read_bytes()
        + b"\n"
        + Path("research_notes/M2-P33-20261220/p33.cu").read_bytes()
        + b"\n"
        + Path("research_notes/M2-P34A-20261220/p34a.cu").read_bytes()
        + b"\n"
        + Path("research_notes/M2-P34B-20261220/p34b.cu").read_bytes()
        + b"\n"
        + (D / "p35a.cu").read_bytes()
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


class P35ASession:
    def __init__(self, mod: Any, stack: ExitStack) -> None:
        self.fn_cal = _check(cu.cuModuleGetFunction(mod, b"p35a_gen_cal"))
        self.fn_eval = _check(cu.cuModuleGetFunction(mod, b"p35a_eval_amp_feats"))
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

    def run_cal(
        self,
        *,
        params: np.ndarray,
        bucket: np.ndarray,
        kt: np.ndarray,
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

        null_hits = np.empty((batch, 48, 2, 3), dtype=np.int32)
        hflags = np.empty((batch, 48, 2, n2), dtype=np.uint8)
        feats0 = np.empty((batch, 48, NFEAT), dtype=np.float64)
        clip = np.empty((batch, 48), dtype=np.int32)

        pp = self._buf("p", params.nbytes)
        pb = self._buf("b", bucket.nbytes)
        pk = self._buf("k", kt.nbytes)
        pw = self._buf("w", n_blk * 26 * n * 8)
        pcu = self._buf("cu", n_blk * 3 * 9 * 8)
        pnh = self._buf("nh", null_hits.nbytes)
        phf = self._buf("hf", hflags.nbytes)
        pf0 = self._buf("f0", feats0.nbytes)
        pcl = self._buf("cl", clip.nbytes)

        _h2d(pp, params)
        _h2d(pb, bucket)
        _h2d(pk, kt)
        _launch(
            self.fn_cal,
            n_blk,
            256,
            [
                np.uint64(pp), np.uint64(pb), np.uint64(pk), np.uint64(pw),
                np.uint64(pcu), np.uint64(pnh), np.uint64(phf),
                np.uint64(pf0), np.uint64(pcl),
                np.int32(n0), np.int32(n1), np.int32(n2),
                np.int32(scene_id), np.int32(arm), np.int32(g),
                np.int32(start), np.uint32(seed), np.float64(v0),
            ],
        )
        _check(cu.cuCtxSynchronize())
        _d2h(pnh, null_hits)
        _d2h(phf, hflags)
        _d2h(pf0, feats0)
        _d2h(pcl, clip)
        return dict(null_hits=null_hits, hflags=hflags, feats0=feats0, clip=clip)

    def run_amp_feats(
        self, *, batch: int, n0: int, n1: int, n2: int, dose: float
    ) -> np.ndarray:
        n = n0 + n1 + n2
        n_blk = batch * 48
        feats = np.empty((batch, 48, 27, NFEAT), dtype=np.float64)
        pzb = self._buf("zb", n_blk * n * 8)
        pft = self._buf("ft", feats.nbytes)
        _launch(
            self.fn_eval,
            n_blk,
            256,
            [
                np.uint64(self.bufs["b"].ptr),
                np.uint64(self.bufs["k"].ptr),
                np.uint64(self.bufs["w"].ptr),
                np.uint64(pzb),
                np.uint64(self.bufs["cu"].ptr),
                np.uint64(pft),
                np.int32(n0), np.int32(n1), np.int32(n2), np.float64(dose),
            ],
        )
        _check(cu.cuCtxSynchronize())
        _d2h(pft, feats)
        return feats


@contextmanager
def session() -> Iterator[P35ASession]:
    _check(cu.cuInit(0))
    dev = _check(cu.cuDeviceGet(0))
    ptx = compile_ptx()
    with ExitStack() as stack:
        ctx = _check(cu.cuCtxCreate(0, dev))
        stack.callback(lambda: _check(cu.cuCtxDestroy(ctx)))
        mod = _check(cu.cuModuleLoadData(np.frombuffer(ptx, dtype=np.uint8).ctypes.data))
        stack.callback(lambda: _check(cu.cuModuleUnload(mod)))
        sess = P35ASession(mod, stack)
        try:
            yield sess
        finally:
            sess.close()


def settings() -> dict[str, Any]:
    hw = device_info()
    if hw["name"] != "NVIDIA GeForce RTX 2050" or hw["compute_capability"] != "8.6":
        raise RuntimeError(hw)
    return dict(
        seed=SEED,
        reps=REPS,
        train_reps=TRAIN_REPS,
        batch=BATCH,
        scenes=list(SCENES),
        cal_methods=list(CAL_METHODS),
        fracs=list(FRACS),
        amps=list(AMPS),
        pats=list(PATS),
        sizes=list(SIZES),
        nfeat=NFEAT,
        feat_names=list(FEAT_NAMES),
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
            ["git", "status", "--porcelain", "--", "research_notes", "docs", "configs", "reports"]
        )
    )
    OUT.mkdir(parents=True, exist_ok=False)
    write_json(REG, dict(registered=now(), git=dict(commit=commit, dirty_state=dirty), config=config))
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
            # 1. NONE scene: all 82 configs (0% null + 81 drift) x 18 features + calibration ref
            for size in SIZES:
                for ch in range(REPS // BATCH):
                    start = ch * BATCH
                    nh_c = np.empty((BATCH, 8, 48, 2, 3), dtype=np.int32)
                    hf_c = np.empty((BATCH, 8, 48, 2, size), dtype=np.uint8)
                    cl_c = np.empty((BATCH, 8, 48), dtype=np.int32)
                    feats_c = np.empty((BATCH, 8, 48, 82, NFEAT), dtype=np.float32)
                    for g in range(8):
                        ent = base.make_entity_batch("id", g, start, BATCH)
                        n0, n1 = int(ent["n0"]), int(ent["n1"])
                        params, bucket = pack_params(ent, n0 + n1 + size)
                        kt = k_table(n0, n1, size)
                        cal = sess.run_cal(
                            params=params, bucket=bucket, kt=kt,
                            n0=n0, n1=n1, n2=size, scene_id=0,
                            arm=0, g=g, start=start, seed=SEED, v0=float(ent["v0"]),
                        )
                        nh_c[:, g] = cal["null_hits"]
                        hf_c[:, g] = cal["hflags"]
                        cl_c[:, g] = cal["clip"]
                        feats_c[:, g, :, 0] = cal["feats0"].astype(np.float32)
                        for ai, dose in enumerate(AMPS):
                            ft = sess.run_amp_feats(batch=BATCH, n0=n0, n1=n1, n2=size, dose=dose)
                            off = 1 + ai * 27
                            feats_c[:, g, :, off : off + 27] = ft.astype(np.float32)
                    sess.record_vram()
                    # Save calibration ref separately (tiny) and features chunk
                    cp = raw / f"cal_none_{size}_c{ch:02d}.npz"
                    with cp.open("xb") as f:
                        np.savez_compressed(f, null_hits=nh_c, hflags=hf_c, clip=cl_c)
                    receipts.write(
                        json.dumps(dict(file=cp.name, kind="cal", scene="none", size=size, chunk=ch, sha256=sha(cp))) + "\n"
                    )
                    fp = raw / f"feats_none_{size}_c{ch:02d}.npz"
                    with fp.open("xb") as f:
                        np.savez_compressed(f, feats=feats_c)
                    receipts.write(
                        json.dumps(dict(file=fp.name, kind="feats_none", scene="none", size=size, chunk=ch, sha256=sha(fp))) + "\n"
                    )
                    receipts.flush()
                print(
                    f"[P3.5a] none size={size} done | elapsed={time.perf_counter()-t0:.1f}s | "
                    f"peak_vram={sess.peak_vram/1e6:.1f}MB",
                    flush=True,
                )

            # 2. C0E1 forced eval-shock features (18 features per block) for local/interaction/global
            for sc_name, sc_id in zip(SCENES[1:], SCENE_IDS[1:], strict=True):
                for size in SIZES:
                    feats_e1 = np.empty((REPS, 8, 48, NFEAT), dtype=np.float64)
                    for ch in range(REPS // BATCH):
                        start = ch * BATCH
                        for g in range(8):
                            ent = base.make_entity_batch("id", g, start, BATCH)
                            n0, n1 = int(ent["n0"]), int(ent["n1"])
                            params, bucket = pack_params(ent, n0 + n1 + size)
                            kt = k_table(n0, n1, size)
                            cal = sess.run_cal(
                                params=params, bucket=bucket, kt=kt,
                                n0=n0, n1=n1, n2=size, scene_id=sc_id,
                                arm=1, g=g, start=start, seed=SEED, v0=float(ent["v0"]),
                            )
                            feats_e1[start : start + BATCH, g] = cal["feats0"]
                        sess.record_vram()
                    ep = raw / f"c0e1_{sc_name}_{size}.npz"
                    with ep.open("xb") as f:
                        np.savez_compressed(f, feats=feats_e1)
                    receipts.write(
                        json.dumps(dict(file=ep.name, kind="c0e1", scene=sc_name, size=size, chunk=0, sha256=sha(ep))) + "\n"
                    )
                    receipts.flush()
                print(
                    f"[P3.5a] C0E1 {sc_name:11s} done | elapsed={time.perf_counter()-t0:.1f}s",
                    flush=True,
                )

            # 3. Natural stream calibration reference (EB_smyth & EB_adaptive, 0% drift) for shock scenes
            for sc_name, sc_id in zip(SCENES[1:], SCENE_IDS[1:], strict=True):
                for size in SIZES:
                    nh_all = np.empty((REPS, 8, 48, 2, 3), dtype=np.int32)
                    hf_all = np.empty((REPS, 8, 48, 2, size), dtype=np.uint8)
                    cl_all = np.empty((REPS, 8, 48), dtype=np.int32)
                    for ch in range(REPS // BATCH):
                        start = ch * BATCH
                        for g in range(8):
                            ent = base.make_entity_batch("id", g, start, BATCH)
                            n0, n1 = int(ent["n0"]), int(ent["n1"])
                            params, bucket = pack_params(ent, n0 + n1 + size)
                            kt = k_table(n0, n1, size)
                            cal = sess.run_cal(
                                params=params, bucket=bucket, kt=kt,
                                n0=n0, n1=n1, n2=size, scene_id=sc_id,
                                arm=2, g=g, start=start, seed=SEED, v0=float(ent["v0"]),
                            )
                            nh_all[start : start + BATCH, g] = cal["null_hits"]
                            hf_all[start : start + BATCH, g] = cal["hflags"]
                            cl_all[start : start + BATCH, g] = cal["clip"]
                        sess.record_vram()
                    cp = raw / f"cal_{sc_name}_{size}.npz"
                    with cp.open("xb") as f:
                        np.savez_compressed(f, null_hits=nh_all, hflags=hf_all, clip=cl_all)
                    receipts.write(
                        json.dumps(dict(file=cp.name, kind="cal", scene=sc_name, size=size, chunk=0, sha256=sha(cp))) + "\n"
                    )
                    receipts.flush()
                print(
                    f"[P3.5a] cal  {sc_name:11s} done | elapsed={time.perf_counter()-t0:.1f}s",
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
                ),
            )
            print(f"DONE P3.5a in {elapsed:.2f}s | peak VRAM={sess.peak_vram/1e6:.2f}MB")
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
