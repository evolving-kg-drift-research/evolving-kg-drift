"""Bounded PyTorch CUDA transport for the pinned P3 TransE kernel."""

from __future__ import annotations

import hashlib
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import engine_p3 as engine
import graphs_p3
import numpy as np
import pilot_stream
import runner_p3 as runner

OPTIONS = ("--fmad=false", "--prec-div=true", "--prec-sqrt=true", "--ftz=false")
BACKEND = "torch_cuda"
FIXTURE_SHA = "2943030d9aac048e4ff94a6cc0a0de2956bd3313696a0e065c81cdbebafa0a06"


def _resources(out: Path) -> dict[str, Any]:
    info = runner.check_resources(out)
    if info["ram_free_gb"] is None:
        raise RuntimeError("Free RAM unavailable")
    return info


def _validate(job: engine.Job, epochs: int, fixture: bool, mode: str = "pilot") -> tuple[int, int, int]:
    if type(epochs) is not int or mode not in ("pilot", "full") or (
        (mode == "pilot" and not 1 <= epochs <= 20)
        or (mode == "full" and epochs != runner.EPOCHS_FULL)
    ):
        raise ValueError("Invalid epoch count for pilot/full mode")
    if type(fixture) is not bool or any(
        type(v) is not int or v not in engine.ALLOWED_SEEDS
        for v in (job.init_seed, job.neg_seed, job.batch_seed)
    ):
        raise ValueError("Invalid fixture flag or seed")
    dims = engine.validate_batch_jobs([job], allow_slot_indexed=fixture)
    triples = [(job.ids[h], job.labels[r], job.ids[t]) for h, r, t in job.edges]
    if fixture:
        engine.assert_slot_indexed_parity_only(job)
        if (job.init_seed not in engine.ALLOWED_SEEDS or dims != (8, 3, 12)
                or job.domain != f"p3-parity-fixture|s{job.init_seed}"):
            raise ValueError("Expected the registered parity fixture")
        expected_hash = FIXTURE_SHA
    else:
        matches = [s for s in runner.build_plan_168(epochs=epochs)
                   if (mode == "full" or s.block_id == s.pair_idx == 0)
                   and s.key_5tuple() == engine.job_key(job)]
        if len(matches) != 1:
            raise ValueError("Outside bounded pilot")
        expected_hash = matches[0].graph_json_sha256
    if (triples != sorted(triples) or graphs_p3.graph_hash(triples) != expected_hash
            or job.ids != sorted({v for h, _, t in triples for v in (h, t)})
            or job.labels != sorted({r for _, r, _ in triples})):
        raise ValueError("Graph or mapping mismatch")
    return dims


def _check_runtime(torch: Any) -> None:
    if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise RuntimeError("Expected 64-bit Python 3.12")
    if torch.__version__ != "2.9.1+cu128" or torch.version.cuda != "12.8" or not torch.cuda.is_available():
        raise RuntimeError("Expected PyTorch 2.9.1+cu128 with CUDA 12.8")
    if torch.cuda.get_device_capability() != (8, 6):
        raise RuntimeError("Expected compute capability 8.6")
    if (engine.DIM, engine.LR, engine.MARGIN, engine.EPS) != (64, 0.01, 2.0, 1e-12):
        raise RuntimeError("Unexpected TransE kernel constants")


def _launch_scalars(ne: int, nr: int, edges: int, first: int, stop: int) -> list[int]:
    # torch.cuda._compile_kernel marshals Python ints as signed C ints.
    values = [ne, nr, 1, edges, first, stop]
    if any(type(v) is not int or not 0 <= v < 2**31 for v in values):
        raise ValueError("Expected int32 CUDA scalar")
    if not (ne > 0 and nr > 0 and first < stop <= edges and stop - first <= engine.CHUNK):
        raise ValueError("Invalid CUDA dimensions or launch window")
    return values


class TorchPilot:
    """One block per model, on CUDA only. The caller supplies the evidence directory."""

    def __init__(self, out: Path) -> None:
        graphs_p3.check_environment()
        engine.verify_pinned_sources()
        runner.verified_r3_manifest_sha256()
        self.out = out
        _resources(out)
        import torch

        _check_runtime(torch)
        self.torch = torch
        # _compile_kernel prepends extern C unless the entry starts with it.
        header, entry = engine.kernel_source().decode("ascii").split('extern "C"', 1)
        self.kernel = torch.cuda._compile_kernel(
            'extern "C"' + entry, "train", compute_capability="86",
            header_code=header, nvcc_options=list(OPTIONS)
        )
        _resources(out)

    def train_batch(
        self,
        jobs: list[engine.Job],
        epochs: int,
        *,
        fixture: bool = False,
        mode: str = "pilot",
        metrics_callback: Callable[[dict[str, Any]], None] | None = None,
        metrics_context: dict[str, Any] | None = None,
        max_workers: int = 3,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
        start = time.perf_counter()
        count = len(jobs)
        if (count != 3 if fixture else (count != 7 if mode == "pilot" else not 1 <= count <= 7)):
            raise ValueError("Expected a registered pilot batch or a non-empty full batch up to seven models")
        ne, nr, edges = engine.validate_batch_jobs(jobs, allow_slot_indexed=fixture)
        for job in jobs:
            _validate(job, epochs, fixture, mode)
        torch = self.torch
        _check_runtime(torch)
        resources = _resources(self.out)
        free = torch.cuda.mem_get_info()[0]
        if count > engine.capacity(ne, nr, edges, free):
            raise RuntimeError("Batch exceeds device capacity")
        torch.cuda.reset_peak_memory_stats()
        workers = pilot_stream.worker_count(count, resources["ram_free_gb"], max_workers)
        digests = [hashlib.sha256() for _ in jobs]
        losses = np.empty((epochs, count), dtype=np.float64)
        wait = compute = longest = sampling = 0.0
        measurements = []
        windows = []
        with pilot_stream.stream(jobs, epochs, workers, lambda: _resources(self.out)) as stream:
            initial, batches, intervals = stream
            arrays = [np.stack(part) for part in zip(*initial, strict=True)]
            for x, rows in zip(arrays, (ne, nr), strict=True):
                if x.shape != (count, rows, 64) or x.dtype != np.float64 or not x.flags.c_contiguous:
                    raise ValueError("Expected contiguous FP64 TransE matrices")
            e, r = (torch.from_numpy(x).cuda() for x in arrays)
            del arrays
            slots = torch.empty((count, edges, 5), dtype=torch.int32, device="cuda")
            loss = torch.empty(count, dtype=torch.float64, device="cuda")
            init_s = time.perf_counter() - start
            for ep in range(epochs):
                tick = time.perf_counter()
                batch = next(batches)
                wait += time.perf_counter() - tick
                engine._validate_slots_array(batch, (count, edges, 5), ne, nr)
                for digest, row in zip(digests, batch, strict=True):
                    digest.update(memoryview(row))
                slots.copy_(torch.from_numpy(batch))
                sample_start = time.perf_counter()
                resources = _resources(self.out)
                sampling += time.perf_counter() - sample_start
                for first in range(0, edges, engine.CHUNK):
                    before = time.perf_counter()
                    self.kernel(
                        grid=(count, 1, 1), block=(engine.DIM, 1, 1),
                        args=[e, r, slots, loss, *_launch_scalars(
                            ne, nr, edges, first, min(edges, first + engine.CHUNK)
                        )],
                    )
                    torch.cuda.synchronize()
                    end = time.perf_counter()
                    dt = end - before
                    if not runner.valid_launch(dt):
                        raise RuntimeError("Unsafe CUDA launch")
                    windows.append([before, end])
                    longest = max(longest, dt)
                    compute += dt
                losses[ep] = loss.cpu().numpy()
                if not np.isfinite(losses[ep]).all() or not all(torch.isfinite(x).all().item() for x in (e, r)):
                    raise RuntimeError("Nonfinite CUDA result")
                measurements.append(dict(seconds=time.perf_counter() - tick, **resources))
                if metrics_callback is not None:
                    context = metrics_context or {}
                    row_losses = {str(context["model_ids"][i]): float(losses[ep, i])
                                  for i in range(count)}
                    metrics_callback({
                        "utc": runner._utc_now(), "mode": mode,
                        "block": context["block"], "pair_idx": context.get("pair_idx", 0),
                        "dataset": context["dataset"],
                        "host_probe_respawns": runner.HOST_PROBE.respawns if runner.HOST_PROBE else 0,
                        "epoch": ep + 1, "epochs_total": epochs, "batch_models": count,
                        "loss_min": min(row_losses.values()),
                        "loss_mean": float(np.mean(losses[ep])),
                        "loss_max": max(row_losses.values()), "losses": row_losses,
                        "epoch_s": measurements[-1]["seconds"],
                        "cuda_s_cum": compute, "host_wait_s_cum": wait,
                        "ram_check_s_cum": sampling, "max_launch_s": longest,
                        "workers": workers, "ram_free_gb": resources["ram_free_gb"],
                        "disk_free_gb": resources["disk_free_gb"],
                        "peak_alloc_mb": torch.cuda.max_memory_allocated() / (1024**2),
                        "peak_res_mb": torch.cuda.max_memory_reserved() / (1024**2),
                        "completed_models_total": context["completed_models_total"],
                        "planned_models_total": runner.EXPECTED_TOTAL_MODELS,
                        "resumed": bool(context.get("resumed", False)),
                    })
        ef, rf = e.cpu().numpy(), r.cpu().numpy()
        return ef, rf, losses.T.copy(), {
            "execution_backend": BACKEND, "gpu_parity_claimed": False, "parity_verified": False,
            "seconds": time.perf_counter() - start, "epochs": epochs, "epoch_samples": measurements,
            "schedules": [h.hexdigest() for h in digests], "host_wait_s": wait, "cuda_s": compute,
            "max_launch_s": longest, "free": free, "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "peak_reserved_bytes": torch.cuda.max_memory_reserved(), "workers": workers, "init_s": init_s,
            "ram_check_s": sampling, "producer_intervals": intervals, "cuda_intervals": windows,
            "models": count, "keys": [list(engine.job_key(j)) for j in jobs],
        }
