"""GPU.8 preflight and read-only audit for ROLE48 GPU.7.2 migration runner.

Runs strictly outside outputs/ (under .cache/gpu12/preflight_gpu8_tmp/) and
cleans up its temporary directory in finally. Zero writes to outputs/.
"""

from __future__ import annotations

import statistics  # noqa: F401  # load stdlib before repo src/statistics

import hashlib
import json
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

from representative import low_priority

if __name__ in ("__main__", "__mp_main__"):
    low_priority()

import numpy as np  # noqa: E402
import role48_gpu as g8  # noqa: E402
from verify_gpu5 import HERE, canonical, check, file_digest  # noqa: E402

ROOT = HERE.parents[1]
CPU_RUN = ROOT / "outputs/role48_dev_20261220_v1"
TMP_ROOT = ROOT / ".cache/gpu12/preflight_gpu8_tmp"
SEEDS = [13, 37, 101]


def _load_block_map(directory: Path, block: str) -> tuple[dict[str, list[str]], dict[str, Any]]:
    receipt = json.loads((directory / f"{block}.json").read_bytes())
    npz_path = directory / f"{block}.npz"
    check(file_digest(npz_path) == receipt["sha256"], f"npz hash {block}")
    out: dict[str, list[str]] = {}
    with np.load(npz_path, allow_pickle=False) as raw:
        for job in receipt["jobs"]:
            label, s = job["label"], job["seed"]
            arr = raw[label]
            out[f"{label}-{s}"] = [
                job["entities"],
                job["relations"],
                hashlib.sha256(arr[SEEDS.index(s)].tobytes()).hexdigest(),
            ]
    check(len(out) == 42, f"coverage {block}")
    return out, receipt


def _check_safety_guards(tmp_dir: Path) -> list[str]:
    triggered: list[str] = []
    # 1. Refuse writing inside locked CPU run
    try:
        g8.register_run(CPU_RUN, "fresh")
    except ValueError:
        triggered.append("refuse_locked_cpu_run")
    else:
        raise RuntimeError("Failed to reject locked CPU output directory")

    # 2. Refuse preflight inside outputs/
    try:
        g8.register_run(
            ROOT / "outputs/_forbidden_gpu8_preflight_test",
            "fresh",
            allow_outputs=False,
        )
    except ValueError:
        triggered.append("refuse_preflight_in_outputs")
    else:
        raise RuntimeError("Failed to reject preflight under outputs/")

    # 3. Refuse existing directory overwrite
    existing = tmp_dir / "existing_guard"
    existing.mkdir(parents=True, exist_ok=False)
    try:
        g8.register_run(existing, "fresh", allow_outputs=False)
    except ValueError:
        triggered.append("refuse_overwrite_existing")
    else:
        raise RuntimeError("Failed to reject existing output dir")

    # 4. Refuse mismatched registration pin
    pin_dir = tmp_dir / "pin_guard"
    g8.register_run(pin_dir, "fresh", allow_outputs=False)
    try:
        g8.execute_blocks(pin_dir, "0" * 64, subset_blocks=["T01_degree_A_0"], allow_outputs=False)
    except ValueError:
        triggered.append("refuse_mismatched_pin")
    else:
        raise RuntimeError("Failed to reject mismatched pin")
    return triggered


def run_preflight() -> dict[str, Any]:
    check(not (HERE / "dev8-preflight.json").exists(), "immutable output exists")
    src_reg_path = CPU_RUN / "registration.json"
    check(file_digest(src_reg_path) == g8.SOURCE_REG_PIN, "source pin")
    src_header = json.loads(src_reg_path.read_bytes())

    # Check 384/384 schedule parity before running any training
    specs, _ = g8._bind_gpu()
    schedule_gpu = {
        g8.role.name(k): g8.sha256_json(g8.role.jobs(specs, k)[1])
        for k in g8.role.keys()
    }
    check(schedule_gpu == src_header["schedule"] and len(schedule_gpu) == 384, "384/384 schedule")
    print("[PASS] GPU.8 schedule parity: 384/384 identical to ROLE48", flush=True)

    d73 = json.loads((HERE / "dev73-cuda.json").read_bytes())

    if TMP_ROOT.exists():
        shutil.rmtree(TMP_ROOT)
    TMP_ROOT.mkdir(parents=True, exist_ok=False)
    try:
        guards = _check_safety_guards(TMP_ROOT)
        print(f"[PASS] GPU.8 safety guards: {guards}", flush=True)

        # Fresh mode preflight: T01_degree_A_0 and T02_degree_A_0
        fresh_dir = TMP_ROOT / "fresh_run"
        fresh_pin, fresh_reg = g8.register_run(
            fresh_dir, "fresh", allow_outputs=False
        )
        g8.execute_blocks(
            fresh_dir,
            fresh_pin,
            subset_blocks=["T01_degree_A_0", "T02_degree_A_0"],
            allow_outputs=False,
        )
        ref_t01_da, _ = _load_block_map(CPU_RUN, "T01_degree_A_0")
        got_t01_da, rec_t01_da = _load_block_map(fresh_dir, "T01_degree_A_0")
        got_t02_da, rec_t02_da = _load_block_map(fresh_dir, "T02_degree_A_0")
        check(got_t01_da == ref_t01_da, "fresh T01_degree_A_0 mismatch")
        check(got_t02_da == d73["blocks"]["T02_degree_A_0"]["final"], "fresh T02_degree_A_0 mismatch")
        check(
            rec_t01_da["backend"] == "cuda_gpu72"
            and rec_t02_da["backend"] == "cuda_gpu72"
            and rec_t01_da["vram_transfers"]["weight_h2d"] == 4
            and rec_t01_da["vram_transfers"]["weight_dtoh"] == 4
            and rec_t01_da["vram_transfers"]["slot_h2d"] == 80
            and rec_t01_da["vram_transfers"]["loss_dtoh"] == 2
            and rec_t02_da["vram_transfers"]["weight_h2d"] == 4
            and rec_t02_da["vram_transfers"]["weight_dtoh"] == 4
            and rec_t02_da["vram_transfers"]["slot_h2d"] == 80
            and rec_t02_da["vram_transfers"]["loss_dtoh"] == 2,
            "fresh residency",
        )
        print("[PASS] GPU.8 fresh preflight: T01_degree_A_0 & T02_degree_A_0 42/42 MATCH", flush=True)

        # Handoff mode preflight: carry T01_degree_A_0 read-only, train T01_degree_B_0 on GPU
        ho_dir = TMP_ROOT / "handoff_run"
        ho_pin, ho_reg = g8.register_run(
            ho_dir,
            "handoff",
            source=CPU_RUN,
            boundary=1,
            allow_outputs=False,
        )
        check(
            ho_reg["handoff"]["boundary_index"] == 1
            and ho_reg["handoff"]["carried_count"] == 1
            and ho_reg["handoff"]["remaining_count"] == 383
            and ho_reg["handoff"]["source_registration_sha256"] == g8.SOURCE_REG_PIN,
            "handoff metadata",
        )
        g8.execute_blocks(
            ho_dir,
            ho_pin,
            subset_blocks=["T01_degree_A_0", "T01_degree_B_0"],
            allow_outputs=False,
        )
        check(
            file_digest(ho_dir / "T01_degree_A_0.npz")
            == file_digest(CPU_RUN / "T01_degree_A_0.npz"),
            "carried npz byte mismatch",
        )
        carried_rec = json.loads((ho_dir / "T01_degree_A_0.json").read_bytes())
        check(carried_rec["backend"] == "carried_cpu_role48_v1", "carried backend")
        ref_t01_db, _ = _load_block_map(CPU_RUN, "T01_degree_B_0")
        got_t01_db, rec_t01_db = _load_block_map(ho_dir, "T01_degree_B_0")
        check(got_t01_db == ref_t01_db and rec_t01_db["backend"] == "cuda_gpu72", "handoff T01_degree_B_0")
        print("[PASS] GPU.8 handoff preflight: carried byte-exact + T01_degree_B_0 42/42 MATCH", flush=True)

        code_hashes = {
            fname: file_digest(HERE / fname)
            for fname in (*g8.GPU_CODE_FILES, "verify_gpu8.py")
        }
        report: dict[str, Any] = dict(
            mode="gpu8_preflight",
            source_registration_sha256=g8.SOURCE_REG_PIN,
            schedules_matched=384,
            schedule_digest=canonical(schedule_gpu),
            guards_verified=guards,
            fresh_preflight=dict(
                pin=fresh_pin,
                blocks=["T01_degree_A_0", "T02_degree_A_0"],
                T01_degree_A_0_wall_s=rec_t01_da["wall_s"],
                T02_degree_A_0_wall_s=rec_t02_da["wall_s"],
                T01_degree_A_0_vram=rec_t01_da["vram_transfers"],
                T02_degree_A_0_vram=rec_t02_da["vram_transfers"],
                T01_degree_A_0_final_sha256=canonical(got_t01_da),
                T02_degree_A_0_final_sha256=canonical(got_t02_da),
            ),
            handoff_preflight=dict(
                pin=ho_pin,
                boundary_index=1,
                carried_block="T01_degree_A_0",
                carried_npz_sha256=file_digest(ho_dir / "T01_degree_A_0.npz"),
                gpu_block="T01_degree_B_0",
                gpu_wall_s=rec_t01_db["wall_s"],
                gpu_vram=rec_t01_db["vram_transfers"],
                gpu_final_sha256=canonical(got_t01_db),
            ),
            code=code_hashes,
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
            git=list(g8.a.get_git_info(ROOT)),
            timestamp=g8.a.utc_now_iso(),
        )
        with (HERE / "dev8-preflight.json").open("x", encoding="utf8") as f:
            json.dump(report, f, indent=2, sort_keys=True)
        return report
    finally:
        if TMP_ROOT.exists():
            shutil.rmtree(TMP_ROOT)


def audit() -> dict[str, Any]:
    pre_path = HERE / "dev8-preflight.json"
    d = json.loads(pre_path.read_bytes())
    check(d["source_registration_sha256"] == g8.SOURCE_REG_PIN, "source pin")
    check(d["schedules_matched"] == 384, "384 schedules")
    for fname, expected in d["code"].items():
        check(file_digest(HERE / fname) == expected, f"code {fname}")
    check(len(d["guards_verified"]) == 4, "4 guards")
    check(
        d["fresh_preflight"]["blocks"] == ["T01_degree_A_0", "T02_degree_A_0"]
        and d["handoff_preflight"]["boundary_index"] == 1
        and d["handoff_preflight"]["carried_block"] == "T01_degree_A_0",
        "preflight structure",
    )
    print(
        "[PASS] GPU.8 audit: 384/384 schedules, 4 guards, fresh+handoff preflight verified",
        flush=True,
    )
    return dict(
        experiment_id="gpu8-role48-migration-preflight",
        protocol_version="v1-draft",
        git=dict(commit=d["git"][0], dirty_state=d["git"][1]),
        inputs=dict(
            source_registration=d["source_registration_sha256"],
            schedule_digest=d["schedule_digest"],
            code=d["code"],
        ),
        environment=dict(
            python=d["python"],
            numpy=d["numpy"],
            os=d["os"],
            cuda="NVRTC 12.9.86",
            driver="621.14",
        ),
        artifacts=dict(
            hashes={
                "dev8-preflight.json": file_digest(pre_path),
                "verify_gpu8.py": file_digest(HERE / "verify_gpu8.py"),
                "role48_gpu.py": file_digest(HERE / "role48_gpu.py"),
            }
        ),
        access=dict(
            actor_or_runner="verify_gpu8.py",
            state="dev",
            timestamp=d["timestamp"],
        ),
    )


def main() -> None:
    args = sys.argv[1:]
    if args == ["--audit-only"]:
        manifest = audit()
        check(json.loads((HERE / "dev8-manifest.json").read_bytes()) == manifest, "manifest")
        return
    if args and args != ["--create"]:
        raise ValueError(f"Unexpected arguments: {args}")
    run_preflight()
    manifest = audit()
    target = HERE / "dev8-manifest.json"
    if args == ["--create"]:
        with target.open("x", encoding="utf8") as f:
            json.dump(manifest, f, indent=2)
    check(json.loads(target.read_bytes()) == manifest, "manifest mismatch")


if __name__ == "__main__":
    main()
