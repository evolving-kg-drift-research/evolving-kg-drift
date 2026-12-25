"""Isolated TransE-L2 fixture backend. Each batch row is an independent model."""

from __future__ import annotations

import math
import sys
from random import Random
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from device import Session

import numpy as np
from numba import njit

Tables = tuple[np.ndarray, np.ndarray, np.ndarray]


def schedule(
    triples: list[tuple[int, int, int]], n: int, epochs: int, rng: Random
) -> np.ndarray:
    """Replay train_epoch sampling, including exhausted slots in the denominator."""
    positive = set(triples)
    slots = np.empty((epochs, len(triples), 5), np.int32)
    for epoch in slots:
        order = list(triples)
        rng.shuffle(order)
        for slot, (h, r, t) in zip(epoch, order, strict=True):
            head = rng.random() < 0.5
            for _ in range(100):
                c = rng.randint(0, n - 1)
                negative = (c, r, t) if head else (h, r, c)
                if c != (h if head else t) and negative not in positive:
                    break
            else:
                c = -1
            slot[:] = h, r, t, head, c
    return slots


@njit(fastmath=False)
def _norm(v: np.ndarray) -> float:
    # Match CPython 3.12 sum over nonnegative float squares.
    hi = lo = 0.0
    for x in v:
        y = x * x
        t = hi + y
        lo += (hi - t) + y if hi >= y else (y - t) + hi
        hi = t
    return math.sqrt(hi + lo)


@njit(fastmath=False)
def _cpu(e: np.ndarray, rel: np.ndarray, slots: np.ndarray, losses: np.ndarray) -> None:
    for epoch in range(len(slots)):
        total = 0.0
        for row in slots[epoch]:
            h, r, t, head, c = row
            if c < 0:
                continue
            a, b = (c, t) if head else (h, c)
            p = e[h] + rel[r] - e[t]
            q = e[a] + rel[r] - e[b]
            u, v = _norm(p), _norm(q)
            loss = 2.0 + u - v
            if loss <= 0:
                continue
            total += loss
            for i in range(64):
                x = p[i] * (1.0 / max(u, 1e-12))
                y = q[i] * (1.0 / max(v, 1e-12))
                rel[r, i] -= 0.01 * (x - y)
                if head:
                    e[h, i] -= 0.01 * x
                    e[c, i] += 0.01 * y
                else:
                    e[h, i] -= 0.01 * (x - y)
                e[t, i] += 0.01 * x
                e[b, i] -= 0.01 * y
            for j in (h, t, c):
                d = _norm(e[j])
                for i in range(64):
                    e[j, i] = 0.0 if d < 1e-12 else e[j, i] / d
        losses[epoch] = total / len(slots[epoch])


def train(
    entities: np.ndarray,
    relations: np.ndarray,
    slots: np.ndarray,
    *,
    backend: Literal["cuda", "numba"] = "cuda",
    workspace: Session | None = None,
) -> Tables:
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Reference requires CPython 3.12")
    for table in (entities, relations):
        if (
            table.ndim != 3
            or table.shape[2] != 64
            or table.dtype != np.float64
            or not np.isfinite(table).all()
        ):
            raise ValueError("Expected finite float64 (models, rows, 64)")
    if (
        slots.ndim != 4
        or slots.shape[-1] != 5
        or slots.dtype != np.int32
        or not all(slots.shape)
        or len(slots) != len(entities)
        or len(slots) != len(relations)
    ):
        raise ValueError("Expected nonempty int32 (models, epochs, edges, 5)")
    for arr in (entities, relations, slots):
        if arr.size >= 2**31:
            raise ValueError("32-bit kernel offset overflow")
    for i, limit in enumerate(
        (entities.shape[1], relations.shape[1], entities.shape[1], 2, entities.shape[1])
    ):
        if slots[..., i].min() < (-1 if i == 4 else 0) or slots[..., i].max() >= limit:
            raise ValueError("Invalid slot index")
    e, r = entities.copy(order="C"), relations.copy(order="C")
    losses = np.empty(slots.shape[:2], np.float64)
    if backend == "cuda":
        from device import launch

        submit = launch if workspace is None else workspace.launch
        submit(e, r, np.ascontiguousarray(slots), losses)
    elif backend == "numba":
        if workspace is not None:
            raise ValueError("Unexpected CUDA workspace")
        for m in range(len(e)):
            _cpu(e[m], r[m], slots[m], losses[m])
    else:
        raise ValueError("Unknown backend")
    if any(not np.isfinite(x).all() for x in (e, r, losses)):
        raise FloatingPointError("Nonfinite training output")
    return e, r, losses
