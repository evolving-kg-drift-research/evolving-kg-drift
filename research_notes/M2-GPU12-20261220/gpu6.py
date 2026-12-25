"""Read-only ROLE48 block replay. No scoring, no writes in the registered run."""

from __future__ import annotations

import json
import os
import platform
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path
from typing import Any

from representative import low_priority

if __name__ in ("__main__", "__mp_main__"):
    low_priority()

import numpy as np  # noqa: E402
from gpu5 import REG, REGHASH, HERE, SEEDS, WIDTH, EPOCHS, load, digest, verify, warm, a  # noqa: E402
from paired import windows  # noqa: E402

KEY = ("T01", "degree", "A", 0)
BLOCK = "T01_degree_A_0"
CONFIG = dict(
    key=KEY,
    seeds=SEEDS,
    epochs=EPOCHS,
    width=WIDTH,
    dimension=64,
    margin=2.0,
    learning_rate=0.01,
    workers=2,
    cuda_batch=21,
    affinity=85,
    priority="BelowNormal",
    batch_size=1,
)
CLOCK = time.perf_counter


def prepare() -> tuple:
    graphs, info = load()
    sys.path.insert(0, str(Path("research_notes/M2-ROLE48-20261220").resolve()))
    import run as role

    verify(role.keys()[0] == KEY and role.name(KEY) == BLOCK, "first key")
    e, r, edges = graphs[0]
    names = list(e)
    relations = list(r)
    base = dict(
        sid="T01",
        entities=names,
        relations=r,
        triples=[(names[h], relations[j], names[t]) for h, j, t in edges],
    )
    counts = []
    for _, rs, rows in graphs:
        labels = list(rs)
        counts.append(Counter(labels[j] for _, j, _ in rows))
    growth = {
        rel: counts[1][rel] - counts[0][rel]
        for rel in sorted(set(counts[0]) | set(counts[1]))
    }
    specs = {"T01": (base, len(graphs[1][0]) - len(e), growth)}
    jobs, meta = role.jobs(specs, KEY)
    header = json.loads(REG.read_bytes())
    verify(a.sha256_json(meta) == header["schedule"][BLOCK], "registered schedule")
    receipt = role.verify(REG.parent, KEY, header["inputs"])
    verify(
        [[x["label"], x["seed"]] for x in receipt["jobs"]] == meta["order"], "job order"
    )
    groups = {}
    mappings = {}
    expected = {}
    with np.load(REG.parent / (BLOCK + ".npz"), allow_pickle=False) as saved:
        verify(
            json.loads(str(saved["meta"])) == meta
            and set(saved.files) == set(meta["graphs"]) | {"meta"},
            "metadata",
        )
        for job, entry in zip(jobs, receipt["jobs"], strict=True):
            label, g, s, domain = job
            j, arm = label.split("_")
            ent = {x: i for i, x in enumerate(g["entities"])}
            rel = {x: i for i, x in enumerate(sorted(g["relations"]))}
            triples = [(ent[h], rel[r], ent[t]) for h, r, t in g["triples"]]
            old = [i for x, i in ent.items() if not x.startswith("B1_" + domain + "_")]
            verify([g["entities"][i] for i in old] == names, "old ID order")
            groups.setdefault((int(j), s, domain), {})[arm] = (
                label,
                ent,
                rel,
                triples,
                old,
            )
            mappings[label] = (a.sha256_json(ent), a.sha256_json(rel))
            mat = saved[label]
            verify(
                mat.shape == (3, len(names), 64) and mat.dtype == np.float64,
                "saved array",
            )
            expected[f"{label}-{s}"] = [
                entry["entities"],
                entry["relations"],
                digest(mat[SEEDS.index(s)]),
            ]
    verify(len(groups) == 21 and len(expected) == 42, "pair coverage")
    pairs = [
        (s, d, (arms["base"], arms["growth"]))
        for (_, s, d), arms in sorted(groups.items())
    ]
    bindings = dict(
        registration=REGHASH,
        manifest=a.EXPECTED_DRYRUN_MANIFEST_SHA,
        inputs=info,
        plan=header["schedule"][BLOCK],
        receipt=a.sha256_file(REG.parent / (BLOCK + ".json")),
        arrays=receipt["sha256"],
        maps=mappings,
    )
    return pairs, expected, bindings


def start_model(graph: tuple, seed: int, domain: str) -> tuple:
    _, e, r, _, _ = graph
    return tuple(
        np.array([a._id_vector(seed, domain, kind, name) for name in rows])
        for kind, rows in (("entity", e), ("relation", r))
    )


def batch(pairs: list, ws: Any = None) -> tuple:
    from backend import train

    cpu = time.process_time()
    start = CLOCK()
    tables = []
    streams = []
    outputs = {}
    for seed, domain, arms in pairs:
        spec = tuple((len(graph[1]), graph[3]) for graph in arms)
        streams.append(windows(spec, seed, domain, EPOCHS, WIDTH))
        for graph in arms:
            outputs[f"{graph[0]}-{seed}"] = []
    for i in range(2):
        models = [start_model(arms[i], seed, domain) for seed, domain, arms in pairs]
        tables.append(tuple(np.stack(x) for x in zip(*models, strict=True)))
        del models
    init_s = CLOCK() - start
    schedule_s = update_s = 0.0
    for step in range(2 * (EPOCHS // WIDTH)):
        tick = CLOCK()
        group = [next(stream) for stream in streams]
        arm = group[0][0]
        verify(all(k == arm for k, _ in group), "window order")
        slots = np.stack([v for _, v in group])
        mid = CLOCK()
        e, r, loss = train(
            *tables[arm], slots, backend="numba" if ws is None else "cuda", workspace=ws
        )
        schedule_s += mid - tick
        update_s += CLOCK() - mid
        tables[arm] = (e, r)
        for j, (s, _, arms) in enumerate(pairs):
            label = arms[arm][0]
            outputs[f"{label}-{s}"].append(
                [digest(e[j]), digest(r[j]), digest(loss[j])]
            )
        if ws is not None and (step + 1) % 20 == 0:
            print("CUDA windows", step + 1, flush=True)
    old = {}
    for j, (s, _, arms) in enumerate(pairs):
        for i, graph in enumerate(arms):
            key = f"{graph[0]}-{s}"
            verify(len(outputs[key]) == 40, "coverage")
            old[key] = digest(tables[i][0][j, graph[4]])
    return (
        outputs,
        old,
        dict(
            pid=os.getpid(),
            models=len(pairs) * 2,
            cpu_s=time.process_time() - cpu,
            init_s=init_s,
            schedule_s=schedule_s,
            update_s=update_s,
        ),
    )


def run_backend(mode: str, pairs: list, expected: dict) -> dict:
    start = CLOCK()
    results = []
    if mode == "numba":
        ctx = get_context("spawn")
        with ProcessPoolExecutor(
            2, mp_context=ctx, initializer=warm, initargs=(mode, ctx.Barrier(2))
        ) as pool:
            for future in [pool.submit(os.getpid) for _ in range(2)]:
                future.result()
            ready = CLOCK()
            print("Numba ready", ready - start, flush=True)
            for future in as_completed([pool.submit(batch, [p]) for p in pairs]):
                results.append(future.result())
                print("Numba pairs", len(results), flush=True)
            wall = CLOCK() - ready
        verify(len({item[2]["pid"] for item in results}) == 2, "worker count")
        capacity = None
    else:
        from device import session
        from backend import train

        with session() as ws:
            x = np.zeros((1, 2, 64))
            train(x, x, np.zeros((1, 1, 1, 5), np.int32), workspace=ws)
            ready = CLOCK()
            print("CUDA ready", ready - start, flush=True)
            results.append(batch(pairs, ws))
            wall = CLOCK() - ready
            capacity = ws.capacity
    trace = {k: v for out, _, _ in results for k, v in out.items()}
    final = {
        key: out[key][-1][:2] + [h] for out, old, _ in results for key, h in old.items()
    }
    verify(final == expected, "ROLE48 weight mismatch")
    return dict(
        mode=mode,
        setup_s=ready - start,
        wall_s=wall,
        capacity=capacity,
        stats=[row[2] for row in results],
        trace=trace,
        final=final,
        trace_hash=a.sha256_json(trace),
    )


def main() -> None:
    files = [
        HERE / name
        for name in (
            "gpu6.py",
            "gpu5.py",
            "representative.py",
            "paired.py",
            "backend.py",
            "transe.cu",
            "device.py",
        )
    ]
    code = {p.name: a.sha256_file(p) for p in files}
    pairs, expected, bindings = prepare()
    git, dirty = a.get_git_info()
    verify(git != "unknown", "git")
    config_hash = a.sha256_json(CONFIG)
    print("Plan verified", BLOCK, bindings["plan"], flush=True)
    prior = None
    for mode in ("numba", "cuda"):
        path = HERE / f"dev6-{mode}.json"
        verify(not path.exists(), "immutable output exists")
        timestamp = a.utc_now_iso()
        result = run_backend(mode, pairs, expected)
        verify(all(a.sha256_file(p) == code[p.name] for p in files), "source changed")
        verify(prepare()[1:] == (expected, bindings), "bindings changed")
        if prior is not None:
            verify(result["trace"] == prior, "trajectory mismatch")
        prior = result["trace"]
        result.update(
            start=timestamp,
            end=a.utc_now_iso(),
            inputs=bindings,
            config=CONFIG,
            config_hash=config_hash,
            code=code,
            git=dict(commit=git, dirty_state=dirty),
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
        )
        with path.open("x", encoding="utf8") as f:
            json.dump(result, f, sort_keys=True, allow_nan=False)
        print(mode, result["wall_s"], result["trace_hash"], flush=True)


if __name__ == "__main__":
    main()
