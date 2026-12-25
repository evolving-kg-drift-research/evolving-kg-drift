"""Small synthetic workload only. Timings include host sampling and output assembly."""

from __future__ import annotations

import json
from time import perf_counter
from typing import Any

import numpy as np
import run_a1_screening as a
from backend import Tables, schedule, train
from device import Session, session
from verify_fixture import GRAPH, SEEDS, digest

JOBS = [(s, f"gpu34-v1-{i}") for i in range(14) for s in SEEDS]
NAMES = ["python", "numba", "gpu1", "gpu3", "gpu7", "gpu14", "gpu21", "gpu42"]


def measure(
    name: str, epochs: int, ws: Session | None, count: int = 42
) -> tuple[Tables, list[float]]:
    start = perf_counter()
    entities = {f"e{i}": i for i in range(6)}
    relations = {"r0": 0, "r1": 1}
    jobs = []
    for seed, domain in JOBS[:count]:
        cfg = a.TransEConfig(
            seed=seed,
            dimension=64,
            learning_rate=0.01,
            margin=2.0,
            batch_size=1,
            epochs=epochs,
        )
        m = a.TransEModel(entities, relations, cfg)
        m.entity_embeddings = [
            a._id_vector(seed, domain, "entity", key) for key in entities
        ]
        m.relation_embeddings = [
            a._id_vector(seed, domain, "relation", key) for key in relations
        ]
        jobs.append((m, a.SplitStream(seed, domain, list(range(6)))))
    initialized = perf_counter()
    if name == "python":
        rows = []
        pos = set(GRAPH)
        for m, rng in jobs:
            losses = [m.train_epoch(GRAPH, rng, pos) for _ in range(epochs)]
            rows.append((m.entity_embeddings, m.relation_embeddings, losses))
        out = tuple(np.stack(x) for x in zip(*rows, strict=True))
        prepared = initialized
    else:
        inputs = (
            np.array([m.entity_embeddings for m, _ in jobs]),
            np.array([m.relation_embeddings for m, _ in jobs]),
            np.stack([schedule(GRAPH, 6, epochs, rng) for _, rng in jobs]),
        )
        prepared = perf_counter()
        if name == "numba":
            out = train(*inputs, backend="numba")
        else:
            size = int(name[3:])
            chunks = [
                train(*(x[i : i + size] for x in inputs), workspace=ws)
                for i in range(0, count, size)
            ]
            out = (
                chunks[0]
                if len(chunks) == 1
                else tuple(np.concatenate(x) for x in zip(*chunks, strict=True))
            )
    end = perf_counter()
    return out, [
        round(1000 * t, 4)
        for t in (
            initialized - start,
            prepared - initialized,
            end - prepared,
            end - start,
        )
    ]


def main() -> None:
    data: dict[str, Any] = {
        "columns_ms": ["init", "schedule_pack", "train_output", "total"],
        "samples": {n: [] for n in NAMES},
    }
    ref, _ = measure("python", 1, None, 1)
    for name in ("numba", "gpu1"):
        out, t = measure(name, 1, None, 1)
        if digest(out) != digest(ref):
            raise RuntimeError("Cold mismatch")
        data["cold_" + name] = t
    with session() as ws:
        expected = ""
        for repeat in range(5):
            order = NAMES[repeat:] + NAMES[:repeat]
            for name in order:
                out, t = measure(name, 20, ws)
                if not expected:
                    expected = digest(out)
                if digest(out) != expected:
                    raise RuntimeError((name, repeat))
                data["samples"][name].append(t)
        data["sha20"] = expected
        data["median_ms"] = {
            name: np.median(times, axis=0).round(4).tolist()
            for name, times in data["samples"].items()
        }
        long_ref, t = measure("python", 400, None)
        data["long_ms"] = [["python", t]]
        data["sha400"] = digest(long_ref)
        for name in ("numba", "gpu14", "gpu42", "gpu42", "gpu14", "numba"):
            out, t = measure(name, 400, ws)
            if digest(out) != data["sha400"]:
                raise RuntimeError((name, 400))
            data.setdefault("long_ms", []).append([name, t])
        data["workspace_bytes"] = ws.capacity
    try:
        measure("gpu1", 1, ws, 1)
    except RuntimeError as exc:
        if str(exc) != "Closed CUDA session":
            raise
    else:
        raise RuntimeError("Stale workspace accepted")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
