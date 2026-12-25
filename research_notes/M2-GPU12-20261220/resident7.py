"""GPU.7.2: Overlapped H2D/compute CUDA session keeping weights resident on VRAM."""

from __future__ import annotations

import ctypes
import sys
import time
from collections.abc import Iterator, Sequence
from contextlib import ExitStack, contextmanager
from typing import Any

import numpy as np
from cuda.bindings import driver as cu

from device import check, compile_ptx

Tables = tuple[np.ndarray, np.ndarray, np.ndarray]
ArmInit = tuple[np.ndarray, np.ndarray]
WorkerChunk = tuple[slice, np.ndarray]
WindowItem = tuple[int, int, int, list[WorkerChunk]]

MAX_VRAM_BYTES = 128 * 1024**2
MAX_PINNED_BYTES = 64 * 1024**2


def _align256(nbytes: int) -> int:
    return (nbytes + 255) // 256 * 256


def _kick_stream(stream: Any) -> None:
    """Prompt Windows WDDM driver to flush queued work without blocking host."""
    status = cu.cuStreamQuery(stream)[0]
    if status not in (
        cu.CUresult.CUDA_SUCCESS,
        cu.CUresult.CUDA_ERROR_NOT_READY,
    ):
        raise RuntimeError(str(status))


def _validate_arm_tables(
    arms_init: Sequence[ArmInit], edges_per_arm: Sequence[int]
) -> tuple[int, list[int], list[int]]:
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Reference requires CPython 3.12")
    if not arms_init or len(arms_init) != len(edges_per_arm):
        raise ValueError("Expected matching nonempty arms_init and edges_per_arm")
    models: int | None = None
    ne_list: list[int] = []
    nr_list: list[int] = []
    for (e, r), edges in zip(arms_init, edges_per_arm, strict=True):
        if edges <= 0:
            raise ValueError("edges must be positive")
        for table in (e, r):
            if (
                table.ndim != 3
                or table.shape[2] != 64
                or table.dtype != np.float64
                or not np.isfinite(table).all()
            ):
                raise ValueError("Expected finite float64 (models, rows, 64)")
            if table.size >= 2**31:
                raise ValueError("32-bit kernel offset overflow")
        if models is None:
            models = int(e.shape[0])
        if e.shape[0] != models or r.shape[0] != models:
            raise ValueError("Model count mismatch across arms")
        ne_list.append(int(e.shape[1]))
        nr_list.append(int(r.shape[1]))
    assert models is not None and models > 0
    return models, ne_list, nr_list


class ResidentSession:
    """Single-thread CUDA session with double-buffered async slot staging."""

    def __init__(
        self,
        kernel: Any,
        copy_stream: Any,
        compute_stream: Any,
        ev_h2d: list[Any],
        ev_done: list[Any],
        stack: ExitStack,
    ) -> None:
        self.kernel = kernel
        self.copy_stream = copy_stream
        self.compute_stream = compute_stream
        self.ev_h2d = ev_h2d
        self.ev_done = ev_done
        self._dev_stack = stack.enter_context(ExitStack())
        self._pin_stack = stack.enter_context(ExitStack())
        self.capacity = 0
        self.base = 0
        self.pinned_capacity = 0
        self._pinned_ptrs: list[int] = []
        self._pinned_views: list[np.ndarray] = []
        self.active = True

    def _ensure_device(self, required: int) -> None:
        if required > MAX_VRAM_BYTES:
            raise ValueError("Resident workspace exceeds 128 MiB")
        if required <= self.capacity:
            return
        check(cu.cuCtxSynchronize())
        self._dev_stack.close()
        self.capacity = 0
        self.base = 0
        ptr = check(cu.cuMemAlloc(required))
        self._dev_stack.callback(lambda alloc=ptr: check(cu.cuMemFree(alloc)))
        self.base = int(ptr)
        self.capacity = required

    def _ensure_pinned(self, per_buffer_bytes: int) -> None:
        if per_buffer_bytes > MAX_PINNED_BYTES:
            raise ValueError("Pinned staging buffer exceeds 64 MiB")
        if per_buffer_bytes <= self.pinned_capacity:
            return
        check(cu.cuCtxSynchronize())
        self._pinned_views.clear()
        self._pinned_ptrs.clear()
        self._pin_stack.close()
        self.pinned_capacity = 0
        ptrs: list[int] = []
        views: list[np.ndarray] = []
        for _ in range(2):
            ptr = check(cu.cuMemHostAlloc(per_buffer_bytes, 0))
            self._pin_stack.callback(lambda p=ptr: check(cu.cuMemFreeHost(p)))
            addr = int(ptr)
            raw = (ctypes.c_ubyte * per_buffer_bytes).from_address(addr)
            ptrs.append(addr)
            views.append(np.frombuffer(raw, dtype=np.uint8))
        self._pinned_ptrs = ptrs
        self._pinned_views = views
        self.pinned_capacity = per_buffer_bytes

    def train_overlapped(
        self,
        arms_init: Sequence[ArmInit],
        window_stream: Iterator[WindowItem],
        *,
        epochs: int,
        width: int,
        edges_per_arm: Sequence[int],
    ) -> tuple[list[Tables], dict[str, Any]]:
        if not self.active:
            raise RuntimeError("Closed CUDA session")
        if not 0 < width <= epochs:
            raise ValueError("Invalid window width")
        models, ne_list, nr_list = _validate_arm_tables(arms_init, edges_per_arm)
        n_arms = len(arms_init)
        max_edges = max(edges_per_arm)
        max_slot_elems = models * width * max_edges * 5
        if max_slot_elems >= 2**31:
            raise ValueError("32-bit kernel offset overflow")
        max_slot_bytes = max_slot_elems * 4

        # Compute 256-byte-aligned VRAM layout keeping all arms resident.
        offset = 0
        d_e_off: list[int] = []
        d_r_off: list[int] = []
        d_l_off: list[int] = []
        for e, r in arms_init:
            d_e_off.append(offset)
            offset += _align256(e.nbytes)
            d_r_off.append(offset)
            offset += _align256(r.nbytes)
            d_l_off.append(offset)
            offset += _align256(models * epochs * 8)
        d_s_off = [offset, offset + _align256(max_slot_bytes)]
        total_vram = d_s_off[1] + _align256(max_slot_bytes)

        self._ensure_device(total_vram)
        self._ensure_pinned(max_slot_bytes)

        d_e = [self.base + x for x in d_e_off]
        d_r = [self.base + x for x in d_r_off]
        d_l = [self.base + x for x in d_l_off]
        d_s = [self.base + x for x in d_s_off]

        weight_h2d_transfers = 0
        weight_h2d_bytes = 0
        weight_dtoh_transfers = 0
        weight_dtoh_bytes = 0
        slot_h2d_transfers = 0
        slot_h2d_bytes = 0
        loss_dtoh_transfers = 0
        loss_dtoh_bytes = 0

        # Upload initial weights ONCE per arm before the window loop.
        t_upload = time.perf_counter()
        for arm, (e, r) in enumerate(arms_init):
            e_src = np.ascontiguousarray(e)
            r_src = np.ascontiguousarray(r)
            check(cu.cuMemcpyHtoD(d_e[arm], e_src.ctypes.data, e_src.nbytes))
            check(cu.cuMemcpyHtoD(d_r[arm], r_src.ctypes.data, r_src.nbytes))
            weight_h2d_transfers += 2
            weight_h2d_bytes += e_src.nbytes + r_src.nbytes
        init_upload_s = time.perf_counter() - t_upload

        epoch_offset = [0] * n_arms
        win_widths: list[list[int]] = [[] for _ in range(n_arms)]
        host_wait_s = 0.0
        gpu_wait_s = 0.0
        pack_submit_s = 0.0

        step_count = 0
        it = iter(window_stream)
        while True:
            t0 = time.perf_counter()
            try:
                step, arm, w_epochs, chunks = next(it)
            except StopIteration:
                break
            host_wait_s += time.perf_counter() - t0

            if step != step_count:
                raise RuntimeError(f"Window step mismatch: {step} != {step_count}")
            if not 0 <= arm < n_arms:
                raise ValueError(f"Invalid arm index: {arm}")
            if w_epochs <= 0 or w_epochs > width:
                raise ValueError(f"Invalid window epochs: {w_epochs}")
            edges = edges_per_arm[arm]
            nbytes = models * w_epochs * edges * 5 * 4
            if nbytes > max_slot_bytes:
                raise ValueError("Window exceeds staging buffer")

            buf_idx = step & 1
            if step >= 2:
                tw = time.perf_counter()
                check(cu.cuEventSynchronize(self.ev_done[buf_idx]))
                gpu_wait_s += time.perf_counter() - tw

            ts = time.perf_counter()
            slot_view = (
                self._pinned_views[buf_idx][:nbytes]
                .view(np.int32)
                .reshape(models, w_epochs, edges, 5)
            )
            covered = 0
            for sl, chunk in chunks:
                if (
                    chunk.dtype != np.int32
                    or chunk.shape[1:] != (w_epochs, edges, 5)
                ):
                    raise ValueError("Chunk shape or dtype mismatch")
                slot_view[sl] = chunk
                covered += int(chunk.shape[0])
            if covered != models:
                raise RuntimeError(f"Incomplete batch: {covered} != {models}")

            check(
                cu.cuMemcpyHtoDAsync(
                    d_s[buf_idx],
                    self._pinned_ptrs[buf_idx],
                    nbytes,
                    self.copy_stream,
                )
            )
            check(cu.cuEventRecord(self.ev_h2d[buf_idx], self.copy_stream))
            check(cu.cuStreamWaitEvent(self.compute_stream, self.ev_h2d[buf_idx], 0))

            d_loss_win = d_l[arm] + epoch_offset[arm] * models * 8
            chunk_ep = max(1, 512 // edges)
            ne = ne_list[arm]
            nr = nr_list[arm]
            for first in range(0, w_epochs, chunk_ep):
                stop_ep = min(w_epochs, first + chunk_ep)
                args = [
                    np.uint64(d_e[arm]),
                    np.uint64(d_r[arm]),
                    np.uint64(d_s[buf_idx]),
                    np.uint64(d_loss_win),
                    np.int32(ne),
                    np.int32(nr),
                    np.int32(w_epochs),
                    np.int32(edges),
                    np.int32(first * edges),
                    np.int32(stop_ep * edges),
                ]
                buffers = [np.asarray(x) for x in args]
                params = np.array([b.ctypes.data for b in buffers], dtype=np.uint64)
                check(
                    cu.cuLaunchKernel(
                        self.kernel,
                        models,
                        1,
                        1,
                        64,
                        1,
                        1,
                        0,
                        self.compute_stream,
                        params.ctypes.data,
                        0,
                    )
                )
            check(cu.cuEventRecord(self.ev_done[buf_idx], self.compute_stream))
            _kick_stream(self.compute_stream)
            pack_submit_s += time.perf_counter() - ts

            epoch_offset[arm] += w_epochs
            win_widths[arm].append(w_epochs)
            slot_h2d_transfers += 1
            slot_h2d_bytes += nbytes
            step_count += 1

        if epoch_offset != [epochs] * n_arms:
            raise RuntimeError(
                f"Incomplete epoch coverage: {epoch_offset} != {[epochs] * n_arms}"
            )

        # Single final synchronization and D2H readout for weights & losses.
        tf = time.perf_counter()
        check(cu.cuStreamSynchronize(self.compute_stream))
        outputs: list[Tables] = []
        for arm, (e, r) in enumerate(arms_init):
            e_out = np.empty(e.shape, dtype=np.float64, order="C")
            r_out = np.empty(r.shape, dtype=np.float64, order="C")
            raw_losses = np.empty(models * epochs, dtype=np.float64, order="C")
            check(cu.cuMemcpyDtoH(e_out.ctypes.data, d_e[arm], e_out.nbytes))
            check(cu.cuMemcpyDtoH(r_out.ctypes.data, d_r[arm], r_out.nbytes))
            check(
                cu.cuMemcpyDtoH(
                    raw_losses.ctypes.data, d_l[arm], raw_losses.nbytes
                )
            )
            weight_dtoh_transfers += 2
            weight_dtoh_bytes += e_out.nbytes + r_out.nbytes
            loss_dtoh_transfers += 1
            loss_dtoh_bytes += raw_losses.nbytes

            parts: list[np.ndarray] = []
            pos = 0
            for w in win_widths[arm]:
                count = models * w
                parts.append(raw_losses[pos : pos + count].reshape(models, w))
                pos += count
            losses_arm = np.concatenate(parts, axis=1)
            if any(not np.isfinite(x).all() for x in (e_out, r_out, losses_arm)):
                raise FloatingPointError("Nonfinite training output")
            outputs.append((e_out, r_out, losses_arm))
        final_sync_dtoh_s = time.perf_counter() - tf

        stats: dict[str, Any] = dict(
            windows=step_count,
            capacity=self.capacity,
            required_vram=total_vram,
            pinned_capacity=self.pinned_capacity,
            required_pinned=max_slot_bytes,
            weight_h2d_transfers=weight_h2d_transfers,
            weight_h2d_bytes=weight_h2d_bytes,
            weight_dtoh_transfers=weight_dtoh_transfers,
            weight_dtoh_bytes=weight_dtoh_bytes,
            slot_h2d_transfers=slot_h2d_transfers,
            slot_h2d_bytes=slot_h2d_bytes,
            loss_dtoh_transfers=loss_dtoh_transfers,
            loss_dtoh_bytes=loss_dtoh_bytes,
            init_upload_s=init_upload_s,
            host_wait_s=host_wait_s,
            gpu_wait_s=gpu_wait_s,
            pack_submit_s=pack_submit_s,
            final_sync_dtoh_s=final_sync_dtoh_s,
        )
        return outputs, stats


@contextmanager
def resident_session() -> Iterator[ResidentSession]:
    check(cu.cuInit(0))
    dev = check(cu.cuDeviceGet(0))
    ptx = compile_ptx()
    with ExitStack() as stack:
        ctx = check(cu.cuCtxCreate(0, dev))
        stack.callback(lambda: check(cu.cuCtxDestroy(ctx)))
        mod = check(
            cu.cuModuleLoadData(np.frombuffer(ptx, dtype=np.uint8).ctypes.data)
        )
        stack.callback(lambda: check(cu.cuModuleUnload(mod)))
        kernel = check(cu.cuModuleGetFunction(mod, b"train"))
        s_flags = int(cu.CUstream_flags.CU_STREAM_NON_BLOCKING)
        e_flags = int(cu.CUevent_flags.CU_EVENT_DISABLE_TIMING)
        copy_stream = check(cu.cuStreamCreate(s_flags))
        stack.callback(lambda: check(cu.cuStreamDestroy(copy_stream)))
        compute_stream = check(cu.cuStreamCreate(s_flags))
        stack.callback(lambda: check(cu.cuStreamDestroy(compute_stream)))
        ev_h2d: list[Any] = []
        ev_done: list[Any] = []
        for _ in range(2):
            h = check(cu.cuEventCreate(e_flags))
            stack.callback(lambda ev=h: check(cu.cuEventDestroy(ev)))
            ev_h2d.append(h)
            d = check(cu.cuEventCreate(e_flags))
            stack.callback(lambda ev=d: check(cu.cuEventDestroy(ev)))
            ev_done.append(d)
        ws = ResidentSession(kernel, copy_stream, compute_stream, ev_h2d, ev_done, stack)
        try:
            yield ws
        finally:
            ws.active = False
            try:
                check(cu.cuCtxSynchronize())
            finally:
                ws._pinned_views.clear()
                ws._pinned_ptrs.clear()


def train_resident_single(
    entities: np.ndarray,
    relations: np.ndarray,
    slots: np.ndarray,
    *,
    width: int,
    workspace: ResidentSession,
) -> tuple[Tables, dict[str, Any]]:
    """Single-arm helper over a precomputed (models, epochs, edges, 5) slot tensor."""
    if (
        slots.ndim != 4
        or slots.shape[-1] != 5
        or slots.dtype != np.int32
        or not all(slots.shape)
        or len(slots) != len(entities)
        or len(slots) != len(relations)
    ):
        raise ValueError("Expected nonempty int32 (models, epochs, edges, 5)")
    for i, limit in enumerate(
        (entities.shape[1], relations.shape[1], entities.shape[1], 2, entities.shape[1])
    ):
        if slots[..., i].min() < (-1 if i == 4 else 0) or slots[..., i].max() >= limit:
            raise ValueError("Invalid slot index")
    models, epochs, edges, _ = slots.shape
    eff_width = min(width, epochs)

    def gen() -> Iterator[WindowItem]:
        step = 0
        for first in range(0, epochs, eff_width):
            chunk = np.ascontiguousarray(slots[:, first : first + eff_width])
            yield step, 0, int(chunk.shape[1]), [(slice(0, models), chunk)]
            step += 1

    outputs, stats = workspace.train_overlapped(
        [(entities, relations)],
        gen(),
        epochs=epochs,
        width=eff_width,
        edges_per_arm=(edges,),
    )
    return outputs[0], stats
