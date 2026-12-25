"""GPU.8: Isolated ROLE48 GPU.7.2 runner supporting fresh and handoff registrations.

Strictly forbids writes to outputs/role48_dev_20261220_v1 and keeps preflight runs
outside outputs/. Reuses the exact locked 384-block schedule of ROLE48.
"""

from __future__ import annotations

import statistics  # noqa: F401  # load stdlib before repo src/statistics

import argparse
import hashlib
import json
import os
import platform
import shutil
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROLE_DIR = ROOT / "research_notes/M2-ROLE48-20261220"
M_DIR = ROOT / "research_notes/M2-B5-20261213/measurement"
FORBIDDEN_CPU_OUT = (ROOT / "outputs/role48_dev_20261220_v1").resolve()
OUTPUTS_ROOT = (ROOT / "outputs").resolve()
SOURCE_REG_PIN = "46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c"
SEEDS = (13, 37, 101)
EPOCHS = 400
WIDTH = 10
SAMPLER_WORKERS = 3
PREFETCH = 2

for _p in (str(HERE), str(M_DIR), str(ROLE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import b1_contract as c  # noqa: E402
import numpy as np  # noqa: E402
import run as role  # noqa: E402
from b1_contract import a, check, sha256_file, sha256_json  # noqa: E402
from representative import low_priority  # noqa: E402
from resident7 import resident_session, train_resident_single  # noqa: E402
from sampling7 import PairSpec, ParallelSampler  # noqa: E402

Row = dict[str, Any]
Key = tuple[str, str, str, int]
CLOCK = time.perf_counter

GPU_CODE_FILES = (
    "sampling7.py",
    "resident7.py",
    "device.py",
    "transe.cu",
    "representative.py",
    "role48_gpu.py",
)


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent)
        return True
    except ValueError:
        return False


def _guard_out(out: Path, *, allow_outputs: bool) -> Path:
    resolved = out.resolve()
    if _is_within(resolved, FORBIDDEN_CPU_OUT):
        raise ValueError(f"Refusing to write inside locked CPU run: {resolved}")
    if not allow_outputs and _is_within(resolved, OUTPUTS_ROOT):
        raise ValueError(f"Preflight refuses to write inside outputs/: {resolved}")
    return resolved


def _save_exclusive(path: Path, obj: Row) -> None:
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, sort_keys=True, indent=2, allow_nan=False)


def _gpu_env_info() -> Row:
    from cuda.bindings import driver as cu

    cu.cuInit(0)
    status, drv = cu.cuDriverGetVersion()
    check(int(status) == 0, f"cuDriverGetVersion failed: {status}")
    status, dev = cu.cuDeviceGet(0)
    check(int(status) == 0, f"cuDeviceGet failed: {status}")
    status, raw_name = cu.cuDeviceGetName(128, dev)
    check(int(status) == 0, f"cuDeviceGetName failed: {status}")
    dev_name = raw_name.split(b"\x00", 1)[0].decode("utf8", errors="replace").strip()
    return dict(
        python=platform.python_version(),
        numpy=np.__version__,
        pyarrow=sys.modules["pyarrow"].__version__,
        os=platform.platform(),
        cuda="NVRTC 12.9.86",
        driver_api=drv,
        gpu_device=dev_name,
        sampler_workers=SAMPLER_WORKERS,
        prefetch=PREFETCH,
        window_width=WIDTH,
        epochs=EPOCHS,
        backend="cuda_gpu72_resident_overlapped",
    )


def _bind_gpu() -> tuple[Row, Row]:
    specs, binding = role.bind()
    gpu_code = {
        (HERE / fname).relative_to(ROOT).as_posix(): sha256_file(HERE / fname)
        for fname in GPU_CODE_FILES
    }
    binding["code"].update(gpu_code)
    binding.pop("config_hash")
    binding["environment"] = _gpu_env_info()
    binding["config_hash"] = sha256_json([role.CFG, binding])
    return specs, binding


def _verify_source_block(
    src_dir: Path, key: Key, src_binding: Row, expected_plan: str, specs: Row
) -> tuple[str, str]:
    bname = role.name(key)
    npz_path = src_dir / f"{bname}.npz"
    json_path = src_dir / f"{bname}.json"
    check(npz_path.is_file() and json_path.is_file(), f"missing source block {bname}")
    receipt = role.verify(src_dir, key, src_binding)
    _, meta = role.jobs(specs, key)
    check(sha256_json(meta) == expected_plan, f"source schedule {bname}")
    check(
        [[x["label"], x["seed"]] for x in receipt["jobs"]] == meta["order"],
        f"source order {bname}",
    )
    return sha256_file(npz_path), sha256_file(json_path)


def _build_handoff_meta(
    source_dir: Path,
    boundary: int | None,
    specs: Row,
    schedule: dict[str, str],
) -> Row:
    src = source_dir.resolve()
    src_reg_path = src / "registration.json"
    check(src_reg_path.is_file(), "source registration.json missing")
    src_reg_sha = sha256_file(src_reg_path)
    check(src_reg_sha == SOURCE_REG_PIN, f"unexpected source registration: {src_reg_sha}")
    src_header = json.loads(src_reg_path.read_bytes())
    src_binding = src_header["inputs"]
    all_keys = role.keys()

    if boundary is None:
        count = 0
        for key in all_keys:
            bname = role.name(key)
            if (src / f"{bname}.npz").is_file() and (src / f"{bname}.json").is_file():
                count += 1
            else:
                break
        boundary = count
    check(0 < boundary < len(all_keys), f"invalid handoff boundary: {boundary}")

    # Verify contiguous prefix and ensure no gap later is claimed.
    carried: list[Row] = []
    for idx, key in enumerate(all_keys[:boundary]):
        bname = role.name(key)
        npz_sha, json_sha = _verify_source_block(
            src, key, src_binding, schedule[bname], specs
        )
        carried.append(
            dict(
                index=idx,
                block=bname,
                npz_sha256=npz_sha,
                json_sha256=json_sha,
            )
        )
    return dict(
        mode="handoff",
        source_dir=src.relative_to(ROOT).as_posix() if _is_within(src, ROOT) else str(src),
        source_registration_sha256=src_reg_sha,
        source_environment=src_binding["environment"],
        boundary_index=boundary,
        carried_count=len(carried),
        remaining_count=len(all_keys) - len(carried),
        carried_blocks=carried,
    )


def register_run(
    out: Path,
    mode: str,
    *,
    source: Path | None = None,
    boundary: int | None = None,
    allow_outputs: bool = True,
) -> tuple[str, Row]:
    resolved = _guard_out(out, allow_outputs=allow_outputs)
    check(mode in ("fresh", "handoff"), f"invalid mode: {mode}")
    check(not resolved.exists(), f"output already exists: {resolved}")
    specs, binding = _bind_gpu()
    schedule = {role.name(k): sha256_json(role.jobs(specs, k)[1]) for k in role.keys()}
    check(len(schedule) == 384, "expected 384 blocks")

    if mode == "handoff":
        check(source is not None, "--source required for handoff mode")
        handoff = _build_handoff_meta(source, boundary, specs, schedule)
    else:
        handoff = dict(mode="fresh", carried_count=0, remaining_count=384, carried_blocks=[])

    header: Row = dict(
        version="ROLE48-DEV-1-GPU8",
        mode=mode,
        config=role.CFG,
        inputs=binding,
        handoff=handoff,
        git=a.get_git_info(ROOT),
        schedule=schedule,
        registered=a.utc_now_iso(),
    )
    resolved.mkdir(parents=True, exist_ok=False)
    reg_path = resolved / "registration.json"
    _save_exclusive(reg_path, header)
    return sha256_file(reg_path), header


def _copy_carried_block(
    out: Path,
    src_dir: Path,
    entry: Row,
    key: Key,
    gpu_config_hash: str,
) -> None:
    bname = entry["block"]
    src_npz = src_dir / f"{bname}.npz"
    src_json = src_dir / f"{bname}.json"
    check(sha256_file(src_npz) == entry["npz_sha256"], f"carried npz changed {bname}")
    check(sha256_file(src_json) == entry["json_sha256"], f"carried json changed {bname}")
    dst_npz = out / f"{bname}.npz"
    dst_json = out / f"{bname}.json"
    with dst_npz.open("xb") as dst, src_npz.open("rb") as src:
        shutil.copyfileobj(src, dst)
    check(sha256_file(dst_npz) == entry["npz_sha256"], f"copied npz hash {bname}")
    orig_receipt = json.loads(src_json.read_bytes())
    wrapped = dict(
        key=list(key),
        config_hash=gpu_config_hash,
        sha256=entry["npz_sha256"],
        backend="carried_cpu_role48_v1",
        source_config_hash=orig_receipt["config_hash"],
        source_receipt_sha256=entry["json_sha256"],
        jobs=orig_receipt["jobs"],
    )
    _save_exclusive(dst_json, wrapped)


def _train_gpu_block(
    out: Path,
    specs: Row,
    key: Key,
    expected_plan: str,
    config_hash: str,
    sampler: ParallelSampler,
    ws: Any,
) -> Row:
    bname = role.name(key)
    ids = specs[key[0]][0]["entities"]
    plan, meta = role.jobs(specs, key)
    check(sha256_json(meta) == expected_plan, f"plan changed {bname}")

    groups: dict[tuple[int, int, str], dict[str, Any]] = {}
    for label, g, s, domain in plan:
        j_str, arm = label.split("_")
        ent = {x: i for i, x in enumerate(g["entities"])}
        rel = {x: i for i, x in enumerate(sorted(g["relations"]))}
        triples = [(ent[h], rel[r], ent[t]) for h, r, t in g["triples"]]
        old = [i for x, i in ent.items() if not x.startswith("B1_" + domain + "_")]
        check([g["entities"][i] for i in old] == ids, "old ID order")
        groups.setdefault((int(j_str), s, domain), {})[arm] = (
            label,
            ent,
            rel,
            triples,
            old,
        )
    check(len(groups) == 21, f"pair count {bname}")
    pairs = [
        (s, d, (arms["base"], arms["growth"]))
        for (_, s, d), arms in sorted(groups.items())
    ]
    edges_0 = len(pairs[0][2][0][3])
    edges_1 = len(pairs[0][2][1][3])
    pair_specs: list[PairSpec] = []
    for seed, domain, arms in pairs:
        g0 = (len(arms[0][1]), arms[0][3])
        g1 = (len(arms[1][1]), arms[1][3])
        pair_specs.append((seed, domain, (g0, g1), (len(arms[0][2]), len(arms[1][2]))))

    t_start_iso = a.utc_now_iso()
    t0 = CLOCK()
    tables: list[tuple[np.ndarray, np.ndarray]] = []
    for arm in (0, 1):
        models = [
            tuple(
                np.array([a._id_vector(seed, domain, kind, row) for row in rows])
                for kind, rows in (("entity", arms[arm][1]), ("relation", arms[arm][2]))
            )
            for seed, domain, arms in pairs
        ]
        tables.append(tuple(np.stack(x) for x in zip(*models, strict=True)))
    arm_outputs, stats = ws.train_overlapped(
        tables,
        sampler.stream_block(pair_specs, EPOCHS, WIDTH),
        epochs=EPOCHS,
        width=WIDTH,
        edges_per_arm=(edges_0, edges_1),
    )
    wall_s = CLOCK() - t0
    t_end_iso = a.utc_now_iso()

    check(
        stats["weight_h2d_transfers"] == 4
        and stats["weight_dtoh_transfers"] == 4
        and stats["slot_h2d_transfers"] == 80
        and stats["loss_dtoh_transfers"] == 2,
        f"vram residency {bname}",
    )

    raw_old: dict[tuple[str, int], np.ndarray] = {}
    job_info: dict[tuple[str, int], Row] = {}
    pid = os.getpid()
    for j, (seed, _, arms) in enumerate(pairs):
        for arm in (0, 1):
            label = arms[arm][0]
            old_idx = arms[arm][4]
            e_arm, r_arm, _ = arm_outputs[arm]
            e_mat = e_arm[j]
            r_mat = r_arm[j]
            raw_old[label, seed] = e_mat[old_idx]
            job_info[label, seed] = dict(
                start=t_start_iso,
                end=t_end_iso,
                pid=pid,
                label=label,
                seed=seed,
                entities=hashlib.sha256(e_mat.tobytes()).hexdigest(),
                relations=hashlib.sha256(r_mat.tobytes()).hexdigest(),
            )

    arrays = {
        label: np.stack([raw_old[label, s] for s in SEEDS])
        for label in sorted(meta["graphs"])
    }
    c.unique_weights(arrays)
    receipt_jobs = [job_info[lbl, s] for lbl, s in meta["order"]]

    dst_npz = out / f"{bname}.npz"
    dst_json = out / f"{bname}.json"
    with dst_npz.open("xb") as f:
        np.savez(f, meta=json.dumps(meta, sort_keys=True), **arrays)
    receipt: Row = dict(
        key=list(key),
        config_hash=config_hash,
        sha256=sha256_file(dst_npz),
        backend="cuda_gpu72",
        wall_s=wall_s,
        vram_transfers=dict(
            weight_h2d=stats["weight_h2d_transfers"],
            weight_dtoh=stats["weight_dtoh_transfers"],
            slot_h2d=stats["slot_h2d_transfers"],
            loss_dtoh=stats["loss_dtoh_transfers"],
            capacity=stats["capacity"],
            pinned_capacity=stats["pinned_capacity"],
        ),
        sampler_workers=[w["pid"] for w in sampler.last_worker_stats],
        jobs=receipt_jobs,
    )
    _save_exclusive(dst_json, receipt)
    return receipt


def _verify_block(out: Path, key: Key, config_hash: str) -> Row:
    bname = role.name(key)
    npz_path = out / f"{bname}.npz"
    receipt = json.loads((out / f"{bname}.json").read_bytes())
    check(
        receipt["config_hash"] == config_hash
        and receipt["sha256"] == sha256_file(npz_path)
        and receipt["key"] == list(key)
        and len(receipt["jobs"]) == 42,
        f"verify block {bname}",
    )
    return receipt


def execute_blocks(
    out: Path,
    pin: str,
    *,
    subset_blocks: Sequence[str] | None = None,
    resume: bool = False,
    allow_outputs: bool = True,
) -> Row:
    resolved = _guard_out(out, allow_outputs=allow_outputs)
    reg_path = resolved / "registration.json"
    check(sha256_file(reg_path) == pin, "registration pin mismatch")
    header = json.loads(reg_path.read_bytes())
    specs, binding = _bind_gpu()
    check(
        header["inputs"] == binding and header["config"] == role.CFG,
        "binding or config mismatch",
    )
    check(not (resolved / "manifest.json").exists(), "archive already complete")

    if not resume and subset_blocks is None:
        _save_exclusive(
            resolved / "started.json",
            dict(at=a.utc_now_iso(), binding=binding["config_hash"], pin=pin),
        )
    if subset_blocks is None:
        check((resolved / "started.json").is_file(), "not started")

    all_keys = role.keys()
    key_by_name = {role.name(k): k for k in all_keys}
    selected = (
        [key_by_name[b] for b in subset_blocks] if subset_blocks is not None else all_keys
    )
    carried_map = {e["block"]: e for e in header["handoff"]["carried_blocks"]}
    src_dir = (
        Path(header["handoff"]["source_dir"])
        if header["mode"] == "handoff"
        else None
    )
    if src_dir is not None and not src_dir.is_absolute():
        src_dir = ROOT / src_dir

    with ParallelSampler(workers=SAMPLER_WORKERS, prefetch=PREFETCH) as sampler, resident_session() as ws:
        tiny = np.zeros((1, 2, 64), dtype=np.float64)
        train_resident_single(
            tiny, tiny, np.zeros((1, 1, 1, 5), np.int32), width=1, workspace=ws
        )
        for idx, key in enumerate(selected, 1):
            bname = role.name(key)
            dst_npz = resolved / f"{bname}.npz"
            dst_json = resolved / f"{bname}.json"
            if dst_npz.exists() or dst_json.exists():
                check(resume, f"prior block exists: {bname}")
                _verify_block(resolved, key, binding["config_hash"])
                continue
            if bname in carried_map:
                assert src_dir is not None
                _copy_carried_block(
                    resolved, src_dir, carried_map[bname], key, binding["config_hash"]
                )
                print(a.utc_now_iso(), idx, "CARRIED", bname, flush=True)
            else:
                receipt = _train_gpu_block(
                    resolved,
                    specs,
                    key,
                    header["schedule"][bname],
                    binding["config_hash"],
                    sampler,
                    ws,
                )
                print(
                    a.utc_now_iso(),
                    idx,
                    "CUDA",
                    bname,
                    f"{receipt['wall_s']:.2f}s",
                    flush=True,
                )

    check(_bind_gpu()[1] == binding, "inputs changed during run")
    for key in selected:
        _verify_block(resolved, key, binding["config_hash"])

    if subset_blocks is None:
        hashes = {
            p.name: sha256_file(p)
            for p in sorted(resolved.iterdir())
            if p.suffix in (".json", ".npz")
        }
        manifest: Row = dict(
            experiment_id=resolved.name,
            protocol_version="v1-draft",
            mode=header["mode"],
            handoff=header["handoff"],
            config=role.CFG,
            inputs=binding,
            seed=None,
            training_seeds=list(SEEDS),
            git=header["git"],
            environment=binding["environment"],
            hardware=dict(
                cpu=platform.processor(),
                gpu=binding["environment"]["gpu_device"],
                sampler_workers=SAMPLER_WORKERS,
            ),
            access=dict(
                state="dev",
                timestamp=a.utc_now_iso(),
                actor_or_runner="role48_gpu.py",
            ),
            artifacts=dict(hashes=hashes),
            completed=16128,
        )
        _save_exclusive(resolved / "manifest.json", manifest)
        return manifest
    return dict(preflight=True, blocks=list(subset_blocks), pin=pin)


def verify_archive(out: Path, pin: str) -> Row:
    resolved = out.resolve()
    reg_path = resolved / "registration.json"
    check(sha256_file(reg_path) == pin, "registration pin mismatch")
    header = json.loads(reg_path.read_bytes())
    manifest = json.loads((resolved / "manifest.json").read_bytes())
    check(
        manifest["completed"] == 16128 and manifest["inputs"] == header["inputs"],
        "manifest incomplete",
    )
    check(len(manifest["artifacts"]["hashes"]) == 770, "expected 770 files")
    for fname, expected_sha in manifest["artifacts"]["hashes"].items():
        check(sha256_file(resolved / fname) == expected_sha, f"artifact {fname}")
    for key in role.keys():
        _verify_block(resolved, key, header["inputs"]["config_hash"])
    return dict(ok=True, completed=16128, files=770)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ROLE48 GPU.7.2 isolated runner")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_reg = sub.add_parser("register")
    p_reg.add_argument("--out", type=Path, required=True)
    p_reg.add_argument("--mode", choices=("fresh", "handoff"), required=True)
    p_reg.add_argument("--source", type=Path, default=None)
    p_reg.add_argument("--boundary", type=int, default=None)

    p_exec = sub.add_parser("execute")
    p_exec.add_argument("--out", type=Path, required=True)
    p_exec.add_argument("--pin", type=str, required=True)
    p_exec.add_argument("--resume", action="store_true")
    p_exec.add_argument("--normal-priority", action="store_true")

    p_pre = sub.add_parser("preflight")
    p_pre.add_argument("--out", type=Path, required=True)
    p_pre.add_argument("--mode", choices=("fresh", "handoff"), required=True)
    p_pre.add_argument("--blocks", type=str, required=True)
    p_pre.add_argument("--source", type=Path, default=None)
    p_pre.add_argument("--boundary", type=int, default=None)

    p_ver = sub.add_parser("verify-archive")
    p_ver.add_argument("--out", type=Path, required=True)
    p_ver.add_argument("--pin", type=str, required=True)

    args = parser.parse_args(argv)
    if args.cmd == "register":
        low_priority()
        pin, _ = register_run(
            args.out, args.mode, source=args.source, boundary=args.boundary
        )
        print(json.dumps(dict(registration_sha256=pin, mode=args.mode)))
    elif args.cmd == "execute":
        if not args.normal_priority:
            low_priority()
        execute_blocks(args.out, args.pin, resume=args.resume)
    elif args.cmd == "preflight":
        low_priority()
        blocks = [b.strip() for b in args.blocks.split(",") if b.strip()]
        pin, _ = register_run(
            args.out,
            args.mode,
            source=args.source,
            boundary=args.boundary,
            allow_outputs=False,
        )
        res = execute_blocks(
            args.out, pin, subset_blocks=blocks, allow_outputs=False
        )
        print(json.dumps(res))
    elif args.cmd == "verify-archive":
        print(json.dumps(verify_archive(args.out, args.pin)))


if __name__ == "__main__":
    main()
