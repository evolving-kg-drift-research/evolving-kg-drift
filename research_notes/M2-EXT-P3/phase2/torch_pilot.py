"""Explicit r3 parity, bounded pilot, and block-resumable full-plan execution."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import engine_p3 as engine
import graphs_p3 as graphs
import numpy as np
import pilot_resources
import runner_p3 as runner
import torch_p3 as backend

FULL_PLAN_SHA = "1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d"
PILOT_PLAN_SHA = "8fc673f18bcf3441b8ad49a6a5ac7db1bdd12267785efcea42d3f9d5fe1b2687"
FULL_EPOCHS = 400
PROTOCOL_SHA = "8bf3d42125ad902ecef581ae16db3b770eb1f418422381489d607ea20465ed65"
GRAPHS_SHA = "a2dce8dc5f673c8ba64d638949c284138fa09cc4e2cf9333e7b06ae1ee0c36d9"
EPOCHS = 20
Result = tuple[np.ndarray, np.ndarray, np.ndarray]


def save(out: Path, name: str, **fields: Any) -> None:
    with (out / f"{name}.json").open("x", encoding="utf-8") as f:
        json.dump(dict(utc=runner._utc_now(), **fields), f, indent=2, allow_nan=False)


def save_atomic(out: Path, name: str, **fields: Any) -> None:
    data = json.dumps(dict(utc=runner._utc_now(), **fields), indent=2, allow_nan=False) + "\n"
    runner._write_bytes_atomic(out / f"{name}.json", data.encode("utf-8"))


METRIC_FIELDS = frozenset({
    "utc", "mode", "block", "pair_idx", "dataset", "epoch", "epochs_total", "batch_models",
    "loss_min", "loss_mean", "loss_max", "losses", "epoch_s", "cuda_s_cum",
    "host_wait_s_cum", "ram_check_s_cum", "max_launch_s", "workers", "ram_free_gb",
    "disk_free_gb", "peak_alloc_mb", "peak_res_mb", "completed_models_total",
    "planned_models_total", "host_probe_respawns",
})
LEGACY_METRIC_FIELDS = METRIC_FIELDS - {"pair_idx", "host_probe_respawns"}


class MetricsJSONL:
    """Append-only epoch log; malformed prior lines block resume without truncation."""

    def __init__(self, path: Path) -> None:
        self.path = path
        if path.exists():
            with path.open("rb") as f:
                for number, raw in enumerate(f, 1):
                    if not raw.endswith(b"\n"):
                        raise ValueError(f"Incomplete metrics.jsonl line {number}")
                    row = json.loads(raw)
                    if not isinstance(row, dict) or not any(
                        fields <= row.keys() for fields in (METRIC_FIELDS, LEGACY_METRIC_FIELDS)
                    ):
                        raise ValueError(f"Invalid metrics.jsonl schema at line {number}")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open("a", encoding="utf-8", buffering=1)

    def append(self, row: dict[str, Any]) -> None:
        if not METRIC_FIELDS <= row.keys():
            raise ValueError("Incomplete metrics row")
        self.file.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
        self.file.flush()
        os.fsync(self.file.fileno())

    def __enter__(self) -> MetricsJSONL:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def close(self) -> None:
        self.file.close()


def pilot_specs() -> list[runner.ModelSpec]:
    full = runner.build_plan_168()
    if runner.compute_specs_sha256(full) != FULL_PLAN_SHA:
        raise ValueError("Full dry-plan drift")
    # Project the sealed plan without changing graph, domain, seed or arm.
    subset = [replace(s, epochs=EPOCHS) for s in full if s.block_id == s.pair_idx == 0]
    if runner.compute_specs_sha256(subset) != PILOT_PLAN_SHA:
        raise ValueError("Pilot dry-plan drift")
    if len(subset) != 14 or any(
        s.dataset_variant not in ("WN18RR_7320", "FACT_822") or s.seed_pair != (13, 37)
        or s.neg_mode != "edge_keyed" or s.epochs != 20 for s in subset
    ):
        raise ValueError("Outside r3 pilot")
    return subset


def git_status() -> list[str]:
    return subprocess.check_output(
        [runner.git_executable(), "status", "--porcelain=v1", "--untracked-files=normal"],
        cwd=runner.REPO_ROOT, text=True,
    ).splitlines()


def check_git(out: Path, stage: str, expected_head: str | None = None) -> str:
    head = runner.get_git_commit()
    status = git_status()
    save(out, f"git_{stage}", git_commit=head, dirty_state=bool(status), status=status)
    if status:
        raise RuntimeError("Git working tree is dirty")
    if expected_head is not None and head != expected_head:
        raise RuntimeError("Git HEAD changed during preflight")
    return head


def code_hashes() -> dict[str, str]:
    pins = engine.verify_pinned_sources()
    for name in ("engine_p3.py", "graphs_p3.py", "torch_p3.py", "runner_p3.py",
                 "pilot_resources.py", "pilot_stream.py", "torch_pilot.py", "test_p3_phase2.py", "../phase0_r3/protocol.md"):
        path = (runner.HERE / name).resolve()
        digest = runner._sha256_file(path)
        if (name == "graphs_p3.py" and digest != GRAPHS_SHA) or (
            name.endswith("protocol.md") and digest != PROTOCOL_SHA
        ):
            raise ValueError(f"Pin mismatch: {name}")
        pins[path.relative_to(runner.REPO_ROOT).as_posix()] = digest
    return pins


def compare(got: Result, reference: Result) -> dict[str, float]:
    diffs = {}
    for key, a, b in zip(("E", "R", "loss_history"), got, reference, strict=True):
        if a.dtype != np.float64 or b.dtype != np.float64 or a.shape != b.shape or not a.size:
            raise ValueError(f"Invalid FP64 shape/dtype: {key}")
        if not np.isfinite(a).all() or not np.isfinite(b).all():
            raise ValueError(f"Nonfinite: {key}")
        diffs[key] = float(np.max(np.abs(a - b)))
        if a.tobytes() != b.tobytes():
            raise ValueError(f"Bit mismatch: {key}, max_abs_diff={diffs[key]}")
    if got[2].ndim != 1 or got[2].shape != (EPOCHS,):
        raise ValueError("Expected one loss scalar per epoch")
    diffs["final_loss"] = float(abs(got[2][-1] - reference[2][-1]))
    return diffs


@contextmanager
def native_epoch_checks(out: Path, schedule: Any, batch: int) -> Iterator[list[dict[str, Any]]]:
    """With workers=0 the pinned stream yields one schedule per job before each launch."""
    samples: list[dict[str, Any]] = []
    if not runner._wsl2():
        yield samples
        return
    monitor = sys.monitoring
    tool = 3  # CPython 3.12 user tool slot. Fail if already in use.
    event = monitor.events.PY_YIELD
    count = 0

    def check_epoch(*_: Any) -> None:
        nonlocal count
        count += 1
        if count % batch == 0:
            samples.append(backend._resources(out))

    monitor.use_tool_id(tool, "p3-wsl-host-ram")
    try:
        monitor.register_callback(tool, event, check_epoch)
        monitor.set_local_events(tool, schedule.__code__, event)
        yield samples
        if count != batch * EPOCHS:
            raise RuntimeError("Incomplete native epoch resource checks")
    finally:
        monitor.set_local_events(tool, schedule.__code__, 0)
        monitor.register_callback(tool, event, None)
        monitor.free_tool_id(tool)


def parity(out: Path, pilot: backend.TorchPilot, *, native: bool) -> bool:
    # Fixture and the path-pinned legacy import are shared with CPU regression tests.
    from test_p3_phase2 import _fixture_graph
    from test_p3_phase2 import engine as legacy

    if Path(legacy.__file__).resolve() != engine.LEGACY_ENGINE_PY.resolve():
        raise RuntimeError("Legacy module shadowed")
    graph = _fixture_graph()
    jobs, results, schedules = [], [], []
    candidates, references = [], []
    for seed in (13, 37, 101):
        domain = f"p3-parity-fixture|s{seed}"
        old = legacy.job(graph, seed, domain)
        job = engine.job(graph, init_seed=seed, neg_seed=seed, batch_seed=seed,
                         domain=domain, neg_mode="slot_indexed")
        initial = legacy.init(old)
        slots = np.stack(list(legacy.schedule(old, EPOCHS)))
        if any(x.tobytes() != y.tobytes() for x, y in zip(initial, engine.init(job), strict=True)):
            raise RuntimeError("Initialization mismatch")
        if slots.tobytes() != np.stack(list(engine.schedule(job, EPOCHS))).tobytes():
            raise RuntimeError("Schedule mismatch")
        digest = hashlib.sha256(slots.tobytes()).hexdigest()
        cpu = engine.run_slots_cpu(*initial, slots)
        jobs.append(old)
        candidates.append(job)
        references.append(cpu)
        schedules.append(digest)
    e, r, loss, info = pilot.train_batch(candidates, EPOCHS, fixture=True)
    if info["schedules"] != schedules or not runner.valid_launch(info["max_launch_s"]):
        raise RuntimeError("Invalid torch fixture schedule or launch")
    save(out, "fixture_batch", stats=info)
    for i, job in enumerate(candidates):
        result = (e[i], r[i], loss[i])
        save(out, f"torch_fixture_{job.init_seed}", seed=job.init_seed,
             reference="engine.py init/schedule + engine_p3.run_slots_cpu",
             max_abs_diff=compare(result, references[i]), parity_verified=False)
        results.append(result)
    if not native:
        save(out, "native", status="BLOCKED", reason="Native engine.train proof required by r3")
        return False
    backend._resources(out)
    try:
        with legacy.gpu() as kernel:
            backend._resources(out)
            with native_epoch_checks(out, legacy.schedule, len(jobs)) as samples:
                ef, rf, lf, stats = legacy.train(kernel, jobs, EPOCHS, workers=0)
            stats["host_resource_samples"] = samples
    except (ImportError, OSError) as exc:
        save(out, "native", status="BLOCKED", reason=str(exc))
        return False
    if stats["schedules"] != schedules or not runner.valid_launch(stats["max_launch_s"]):
        raise RuntimeError("Invalid native schedule or launch")
    diffs = [compare(row, (ef[i], rf[i], lf[i])) for i, row in enumerate(results)]
    save(out, "native", status="PASS", seeds=[13, 37, 101], max_abs_diff=diffs, stats=stats)
    return True


def graph_lookup() -> dict[str, dict[str, Any]]:
    pins = graphs.load_pins()
    roles = graphs.load_roles(pins)
    f0, f1, _ = graphs.build_fact_822(pins, roles)
    w0, sensitivity, w1, _ = graphs.build_wn_graphs(pins, roles)
    if sensitivity.schedulable_in_main_168:
        raise ValueError("1170 is RAM only")
    return {g.variant: {"entities": g.entities, "relations": g.relations, "triples": g.triples}
            for g in (f0, f1, w0, w1)}


def execute(args: argparse.Namespace) -> bool:
    if args.mode not in ("parity", "pilot"):
        raise ValueError("Only parity and pilot modes are supported")
    if not args.approve_gpu_run or not args.review_id.strip():
        raise ValueError("Explicit GPU approval and independent review required")
    if args.manifest_pin != runner.verified_r3_manifest_sha256():
        raise ValueError("Bad r3 pin")
    graphs.check_environment()
    specs = pilot_specs()
    hashes = code_hashes()
    out = args.out.resolve()
    runner.check_forbidden_paths([out])
    runner.check_not_protected_output(out)
    if out.parent != (runner.REPO_ROOT / "outputs/m2_ext_p3").resolve() or not out.name.startswith("pilot_"):
        raise ValueError("Use a fresh outputs/m2_ext_p3/pilot_* directory")
    out.mkdir(exist_ok=False)
    try:
        head = check_git(out, "preflight")
        pin = runner._sha256_json([args.manifest_pin, hashes, FULL_PLAN_SHA, PILOT_PLAN_SHA, head])
        save(out, "registration", manifest=args.manifest_pin, code_hashes=hashes, run_pin=pin,
             review_id=args.review_id, git_commit=head, dirty_state=False, mode=args.mode,
             full_plan_sha256=FULL_PLAN_SHA, specs_sha256=PILOT_PLAN_SHA,
             specs=[s.to_canonical_dict() for s in specs],
             roles=runner.check_roles_and_leakage(), resources=backend._resources(out))
        pilot = backend.TorchPilot(out)
        save(out, "runtime", python=sys.version, executable=sys.executable,
             torch=pilot.torch.__version__, cuda=pilot.torch.version.cuda,
             device=pilot.torch.cuda.get_device_name(), capability=pilot.torch.cuda.get_device_capability(),
             nvrtc_options=backend.OPTIONS, resources=backend._resources(out))
        if not parity(out, pilot, native=args.native_reference):
            save(out, "report", status="BLOCKED", parity_verified=False, pilot_models=0)
            return False
        if args.mode == "parity":
            save(out, "report", status="PARITY_PASS", parity_verified=True, pilot_models=0)
            return True
        backend._resources(out)
        lookup = graph_lookup()
        backend._resources(out)
        if hashes != code_hashes():
            raise RuntimeError("Code drift during preflight")
        check_git(out, "before_pilot", head)

        models = out / "models"
        models.mkdir()
        results = []
        for dataset in runner.DATASETS:
            group = [s for s in specs if s.dataset == dataset]
            jobs = [engine.job(lookup[s.graph_variant], init_seed=s.init_seed, neg_seed=s.neg_seed,
                               batch_seed=s.batch_seed, domain=s.domain, neg_mode=s.neg_mode) for s in group]
            e, r, loss, stats = pilot.train_batch(jobs, EPOCHS)
            if stats["execution_backend"] != backend.BACKEND or stats["keys"] != [
                list(s.key_5tuple()) for s in group
            ]:
                raise RuntimeError("Backend or model binding mismatch")
            save(out, "batch_" + dataset, stats=stats, seconds_scope="shared batch wall time")
            tick = time.perf_counter()
            for i, spec in enumerate(group):
                backend._resources(out)
                rec = runner.commit_model_atomic(
                    models, spec, pin, e=e[i], r=r[i], loss_history=loss[i], entity_ids=jobs[i].ids,
                    schedule_sha256=stats["schedules"][i], execution_backend=backend.BACKEND,
                    gpu_parity_claimed=True, parity_verified=True, seconds=stats["seconds"],
                    max_launch_s=stats["max_launch_s"], code_hashes=hashes, manifest_sha256=args.manifest_pin,
                    specs_sha256=PILOT_PLAN_SHA, git_commit=head,
                )
                results.append({"model_id": spec.model_id, "status": "executed",
                                "receipt_body_sha256": rec["receipt_body_sha256"]})
            save(out, "commit_" + dataset, seconds=time.perf_counter() - tick)
            del e, r, loss, jobs
        summary = {"total": len(specs), "executed": len(results), "results": results,
                   "seconds_scope": "each receipt reports shared batch time; do not sum across models",
                   "host_requests": runner.HOST_PROBE.seq, "host_probe_s": runner.HOST_PROBE.seconds}
        if summary["executed"] != len(specs):
            raise RuntimeError("Incomplete fresh pilot")
        save(out, "report", status="PILOT_EXECUTED", parity_verified=True, summary=summary,
             specs_sha256=PILOT_PLAN_SHA, full_plan_sha256=FULL_PLAN_SHA)
        return True
    except Exception as exc:
        save(out, "failure", status="BLOCKED", reason=str(exc), error_type=type(exc).__name__)
        raise


def full_specs() -> list[runner.ModelSpec]:
    specs = runner.build_plan_168(epochs=FULL_EPOCHS)
    if len(specs) != runner.EXPECTED_TOTAL_MODELS or runner.compute_specs_sha256(specs) != FULL_PLAN_SHA:
        raise ValueError("Pinned 168-model full plan drift")
    return specs


def _full_registration(out: Path, args: argparse.Namespace, specs: list[runner.ModelSpec],
                       hashes: dict[str, str], head: str, native_sha: str) -> dict[str, Any]:
    manifest = args.manifest_pin
    run_pin = runner._sha256_json([manifest, hashes, FULL_PLAN_SHA, "full", FULL_EPOCHS, head])
    return {
        "mode": "full", "epochs": FULL_EPOCHS, "manifest_sha256": manifest,
        "plan_sha256": FULL_PLAN_SHA, "code_hashes": hashes, "execution_backend": backend.BACKEND,
        "parity_verified": True, "native_sha256": native_sha, "git_commit": head,
        "run_pin": run_pin, "blocks": sorted({s.block_id for s in specs}),
        "models_total": len(specs), "roles": runner.check_roles_and_leakage(),
        "review_id": args.review_id,
    }


def _verify_native(out: Path, registration: dict[str, Any]) -> None:
    path = out / "native.json"
    native = json.loads(path.read_text(encoding="utf-8"))
    if runner._sha256_file(path) != registration.get("native_sha256"):
        raise RuntimeError("Native parity evidence hash mismatch on resume")
    if native.get("status") != "PASS" or native.get("seeds") != [13, 37, 101]:
        raise RuntimeError("Native three-seed parity evidence is not PASS")
    if any(any(value != 0.0 for value in row.values()) for row in native.get("max_abs_diff", [])):
        raise RuntimeError("Native parity evidence contains a nonzero difference")


def _verify_full_registration(actual: dict[str, Any], expected: dict[str, Any]) -> None:
    for key in ("mode", "epochs", "manifest_sha256", "plan_sha256", "code_hashes",
                "execution_backend", "parity_verified", "native_sha256", "git_commit", "run_pin"):
        if actual.get(key) != expected.get(key):
            raise RuntimeError(f"Resume registration mismatch: {key}")
    if actual.get("parity_verified") is not True:
        raise RuntimeError("Resume registration lacks verified native parity")


def execute_full(args: argparse.Namespace) -> bool:
    if not args.approve_gpu_run or not args.review_id.strip() or not args.native_reference:
        raise ValueError("Full mode requires owner review, explicit GPU approval, and native parity")
    if args.manifest_pin != runner.verified_r3_manifest_sha256():
        raise ValueError("Bad r3 manifest pin")
    if args.max_blocks is not None and (type(args.max_blocks) is not int or args.max_blocks <= 0):
        raise ValueError("--max-blocks must be a positive integer")
    graphs.check_environment()
    specs = full_specs()
    hashes = code_hashes()
    out = args.out_dir.resolve()
    runner.check_forbidden_paths([out])
    runner.check_not_protected_output(out)
    if args.resume:
        if not out.is_dir():
            raise FileNotFoundError(f"Resume directory does not exist: {out}")
    else:
        out.mkdir(parents=True, exist_ok=False)

    try:
        head = runner.get_git_commit()
        status = git_status()
        save_atomic(out, "git_preflight", git_commit=head, dirty_state=bool(status), status=status)
        if status:
            raise RuntimeError("Git working tree is dirty")
        if args.resume:
            actual = json.loads((out / "registration.json").read_text(encoding="utf-8"))
            provisional = _full_registration(out, args, specs, hashes, head,
                                              str(actual.get("native_sha256", "")))
            _verify_full_registration(actual, provisional)
            registration = actual
            _verify_native(out, registration)
        else:
            pilot = backend.TorchPilot(out)
            save_atomic(out, "runtime", python=sys.version, executable=sys.executable,
                        torch=pilot.torch.__version__, cuda=pilot.torch.version.cuda,
                        device=pilot.torch.cuda.get_device_name(),
                        capability=pilot.torch.cuda.get_device_capability(),
                        nvrtc_options=backend.OPTIONS, resources=backend._resources(out))
            if not parity(out, pilot, native=True):
                save_atomic(out, "report", status="BLOCKED", parity_verified=False,
                            completed_blocks=[], remaining_blocks=sorted({s.block_id for s in specs}),
                            completed_models=0, planned_models=len(specs))
                return False
            native_sha = runner._sha256_file(out / "native.json")
            registration = _full_registration(out, args, specs, hashes, head, native_sha)
            save_atomic(out, "registration", **registration)

        # Resume initializes CUDA only after the immutable run registration is validated.
        if args.resume:
            pilot = backend.TorchPilot(out)
        lookup = graph_lookup()
        if hashes != code_hashes() or runner.get_git_commit() != head or git_status():
            raise RuntimeError("Code, HEAD, or worktree changed during full-run preflight")
        models_dir = out / "models"
        models_dir.mkdir(exist_ok=True)

        def valid_receipt(spec: runner.ModelSpec) -> bool:
            ok, reason = runner.verify_model_receipt(
                models_dir, spec, registration["run_pin"], expected_backend=backend.BACKEND,
                expected_manifest_sha256=args.manifest_pin, expected_specs_sha256=FULL_PLAN_SHA,
                expected_code_hashes=hashes,
            )
            if ok:
                return True
            ckpt, receipt = runner.model_paths(models_dir, spec.model_id)
            if reason != "missing" or ckpt.exists() or receipt.exists():
                raise RuntimeError(f"Invalid existing receipt for {spec.model_id}: {reason}")
            return False

        completed_ids = {s.model_id for s in specs if valid_receipt(s)}
        blocks = sorted({s.block_id for s in specs})
        complete_blocks = {b for b in blocks if all(s.model_id in completed_ids for s in specs if s.block_id == b)}
        completed_this_call = 0
        metrics = MetricsJSONL(out / "metrics.jsonl")
        try:
            for block in blocks:
                block_specs = [s for s in specs if s.block_id == block]
                if block in complete_blocks:
                    save_atomic(out, f"commit_block_{block}", status="COMPLETED",
                                block=block, model_ids=[s.model_id for s in block_specs],
                                receipt_sha256={s.model_id: json.loads(
                                    runner.model_paths(models_dir, s.model_id)[1].read_text(encoding="utf-8")
                                )["receipt_body_sha256"] for s in block_specs})
                    continue
                if args.max_blocks is not None and completed_this_call >= args.max_blocks:
                    continue
                for pair_idx in sorted({s.pair_idx for s in block_specs}):
                    for dataset in runner.DATASETS:
                        group = [s for s in block_specs if s.pair_idx == pair_idx and s.dataset == dataset]
                        missing = [s for s in group if s.model_id not in completed_ids]
                        if not missing:
                            continue
                        jobs = [engine.job(lookup[s.graph_variant], init_seed=s.init_seed,
                                           neg_seed=s.neg_seed, batch_seed=s.batch_seed,
                                           domain=s.domain, neg_mode=s.neg_mode) for s in missing]
                        completed_before_batch = len(completed_ids)
                        e, r, losses, stats = pilot.train_batch(
                            jobs, FULL_EPOCHS, mode="full", metrics_callback=metrics.append,
                            max_workers=getattr(args, "max_workers", 3),
                            metrics_context={"block": block, "pair_idx": pair_idx, "dataset": dataset,
                                             "model_ids": [s.model_id for s in missing],
                                             "completed_models_total": completed_before_batch,
                                             "resumed": args.resume},
                        )
                        if stats["execution_backend"] != backend.BACKEND or stats["keys"] != [
                            list(s.key_5tuple()) for s in missing
                        ]:
                            raise RuntimeError("Full batch backend or model binding mismatch")
                        save_atomic(out, f"batch_b{block}_p{pair_idx}_{dataset}",
                                    stats=stats, seconds_scope="shared batch wall time",
                                    model_ids=[s.model_id for s in missing])
                        jobs_by_id = {engine.job_key(job): job for job in jobs}
                        for i, spec in enumerate(missing):
                            backend._resources(out)
                            job = jobs_by_id[spec.key_5tuple()]
                            rec = runner.commit_model_atomic(
                                models_dir, spec, registration["run_pin"], e=e[i], r=r[i],
                                loss_history=losses[i], entity_ids=job.ids,
                                schedule_sha256=stats["schedules"][i], execution_backend=backend.BACKEND,
                                gpu_parity_claimed=True, parity_verified=True,
                                seconds=stats["seconds"], max_launch_s=stats["max_launch_s"],
                                code_hashes=hashes, manifest_sha256=args.manifest_pin,
                                specs_sha256=FULL_PLAN_SHA, git_commit=head,
                            )
                            completed_ids.add(spec.model_id)
                            if not rec["parity_verified"]:
                                raise RuntimeError(f"Receipt parity missing for {spec.model_id}")
                        del e, r, losses, jobs, jobs_by_id
                if not all(s.model_id in completed_ids and valid_receipt(s) for s in block_specs):
                    raise RuntimeError(f"Block {block} did not verify completely")
                complete_blocks.add(block)
                completed_this_call += 1
                save_atomic(out, f"commit_block_{block}", status="COMPLETED", block=block,
                            model_ids=[s.model_id for s in block_specs],
                            receipt_sha256={s.model_id: json.loads(
                                runner.model_paths(models_dir, s.model_id)[1].read_text(encoding="utf-8")
                            )["receipt_body_sha256"] for s in block_specs})
                remaining = [b for b in blocks if b not in complete_blocks]
                save_atomic(out, "report", status="FULL_COMPLETED" if not remaining else "FULL_PARTIAL",
                            mode="full", epochs=FULL_EPOCHS, plan_sha256=FULL_PLAN_SHA,
                            completed_blocks=sorted(complete_blocks), remaining_blocks=remaining,
                            completed_models=len(completed_ids), planned_models=len(specs),
                            parity_verified=True, run_pin=registration["run_pin"])
            remaining = [b for b in blocks if b not in complete_blocks]
            save_atomic(out, "report", status="FULL_COMPLETED" if not remaining else "FULL_PARTIAL",
                        mode="full", epochs=FULL_EPOCHS, plan_sha256=FULL_PLAN_SHA,
                        completed_blocks=sorted(complete_blocks), remaining_blocks=remaining,
                        completed_models=len(completed_ids), planned_models=len(specs),
                        parity_verified=True, run_pin=registration["run_pin"])
            return not remaining
        finally:
            metrics.close()
    except Exception as exc:
        save_atomic(out, "failure", status="BLOCKED", reason=str(exc), error_type=type(exc).__name__)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("parity", "pilot", "full"), required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--review-id", required=True)
    parser.add_argument("--manifest-pin", required=True)
    parser.add_argument("--approve-gpu-run", action="store_true")
    parser.add_argument("--native-reference", action="store_true")
    parser.add_argument("--max-blocks", type=int)
    parser.add_argument("--max-workers", type=int, default=3)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if type(args.max_workers) is not int or not 1 <= args.max_workers <= 6:
        parser.error("--max-workers must be an integer from 1 through 6")
    with pilot_resources.host_probe(runner):
        if args.mode == "full":
            if args.out is not None or args.out_dir is None:
                parser.error("full mode requires --out-dir and does not accept --out")
            sys.exit(0 if execute_full(args) else 2)
        if args.out is None or args.out_dir is not None or args.resume or args.max_blocks is not None or args.max_workers != 3:
            parser.error("parity/pilot require --out and do not accept full-mode options")
        sys.exit(0 if execute(args) else 2)
