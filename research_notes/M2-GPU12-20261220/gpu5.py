"""Isolated actual Dev replay. No ROLE48 outputs except the pinned registration."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Any

from representative import low_priority

if __name__ in ("__main__", "__mp_main__"):
    low_priority()

import numpy as np  # noqa: E402
import run_a1_screening as a  # noqa: E402
from paired import windows  # noqa: E402

HERE = Path(__file__).resolve().parent
REG = Path("outputs/role48_dev_20261220_v1/registration.json")
REGHASH = "46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c"
DOMAIN = "gpu5-independent-dev-replay-1"
SEEDS = (13, 37, 101)
IDS = ("T01", "T02")
WIDTH = 10
EPOCHS = 400
CONFIG = dict(
    snapshots=IDS,
    seeds=SEEDS,
    domain=DOMAIN,
    epochs=EPOCHS,
    width=WIDTH,
    dimension=64,
    margin=2.0,
    lr=0.01,
    batch_size=1,
    workers=2,
    affinity=85,
    priority="BelowNormal",
    repeats=2,
)
CLOCK = time.perf_counter


def verify(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def load() -> tuple:
    verify(a.sha256_file(REG) == REGHASH, "registration")
    binding = json.loads(REG.read_bytes())["inputs"]
    verify(
        a.sha256_file(a.DRYRUN_MANIFEST) == a.EXPECTED_DRYRUN_MANIFEST_SHA, "manifest"
    )
    verify(
        (a.DIM, a.LR, a.MARGIN, a.EPOCHS, a.SEEDS) == (64, 0.01, 2, 400, SEEDS),
        "configuration",
    )
    for name, h in binding["code"].items():
        verify(a.sha256_file(Path(name)) == h, name)
    manifest = json.loads(a.DRYRUN_MANIFEST.read_bytes())
    verify(manifest["mode"] == "dev_dryrun", "scope")
    graphs = []
    info = {}
    for sid in IDS:
        (record,) = [s for s in manifest["snapshots"] if s["snapshot_id"] == sid]
        g, h = a.load_verified_snapshot(sid, record)
        verify(h == binding["snapshot_files"][sid], sid)
        e = {v: i for i, v in enumerate(g["entities"])}
        r = {v: i for i, v in enumerate(sorted(g["relations"]))}
        edges = [(e[x], r[y], e[z]) for x, y, z in g["triples"]]
        graphs.append((e, r, edges))
        info[sid] = dict(
            parquet=h,
            entities=a.sha256_json(e),
            relations=a.sha256_json(r),
            nodes=len(e),
            edges=len(edges),
            nrel=len(r),
        )
    return graphs, info


def init(graph: tuple, seed: int) -> Any:
    e, r, _ = graph
    model = a.TransEModel(
        e,
        r,
        a.TransEConfig(
            seed=seed,
            dimension=64,
            margin=2.0,
            learning_rate=0.01,
            epochs=400,
            batch_size=1,
        ),
    )
    model.entity_embeddings = [a._id_vector(seed, DOMAIN, "entity", key) for key in e]
    model.relation_embeddings = [
        a._id_vector(seed, DOMAIN, "relation", key) for key in r
    ]
    return model


def digest(x: Any) -> str:
    arr = np.asarray(x, dtype="<f8")
    verify(np.isfinite(arr).all(), "nonfinite")
    return hashlib.sha256(arr.tobytes()).hexdigest()


def reference(graphs: list, seed: int) -> dict:
    outputs = {}
    for sid, g in zip(IDS, graphs, strict=True):
        model = init(g, seed)
        rng = a.SplitStream(seed, DOMAIN, list(range(len(g[0]))))
        edges = g[2]
        positive = set(edges)
        trace = []
        for _ in range(EPOCHS // WIDTH):
            losses = [model.train_epoch(edges, rng, positive) for _ in range(WIDTH)]
            trace.append(
                (
                    digest(model.entity_embeddings),
                    digest(model.relation_embeddings),
                    digest(losses),
                )
            )
        outputs[f"{sid}-{seed}"] = trace
    return outputs


def accelerated(graphs: list, seeds: tuple, ws: Any = None) -> tuple:
    from backend import train

    tables = []
    outputs = {f"{sid}-{seed}": [] for sid in IDS for seed in seeds}
    for g in graphs:
        models = [init(g, s) for s in seeds]
        tables.append(
            (
                np.array([m.entity_embeddings for m in models]),
                np.array([m.relation_embeddings for m in models]),
            )
        )
    pair = tuple((len(e), edges) for e, _, edges in graphs)
    streams = [windows(pair, seed, DOMAIN, EPOCHS, WIDTH) for seed in seeds]
    sampling = updates = 0.0
    for _ in range(2 * (EPOCHS // WIDTH)):
        start = CLOCK()
        batch = [next(stream) for stream in streams]
        i = batch[0][0]
        verify(all(j == i for j, _ in batch), "unaligned")
        slots = np.stack([s for _, s in batch])
        middle = CLOCK()
        e, r, lost = train(
            *tables[i], slots, backend="numba" if ws is None else "cuda", workspace=ws
        )
        sampling += middle - start
        updates += CLOCK() - middle
        tables[i] = (e, r)
        for j, seed in enumerate(seeds):
            outputs[f"{IDS[i]}-{seed}"].append(
                (digest(e[j]), digest(r[j]), digest(lost[j]))
            )
    verify(all(len(v) == 40 for v in outputs.values()), "incomplete")
    return outputs, dict(schedule_s=sampling, update_s=updates)


def work(mode: str, graphs: list, seed: int) -> tuple:
    start = time.process_time()
    out, stats = (
        (reference(graphs, seed), {})
        if mode == "python"
        else accelerated(graphs, (seed,))
    )
    return out, dict(
        stats, pid=os.getpid(), seed=seed, cpu_s=time.process_time() - start
    )


def warm(mode: str, barrier: Any) -> None:
    if mode == "numba":
        from backend import train

        x = np.zeros((1, 2, 64))
        train(x, x, np.zeros((1, 1, 1, 5), np.int32), backend="numba")
    barrier.wait(timeout=600)


def main(mode: str) -> None:
    from contextlib import ExitStack

    verify(mode in ("python", "numba", "cuda"), "backend")
    dest = HERE / f"dev5-{mode}.json"
    verify(not dest.exists(), "immutable output exists")
    graphs, info = load()
    names = [
        "gpu5.py",
        "representative.py",
        "backend.py",
        "paired.py",
        "device.py",
        "transe.cu",
    ]
    code = {p: a.sha256_file(HERE / p) for p in names}
    commit, dirty = a.get_git_info()
    verify(commit != "unknown", "git")
    record = dict(
        mode=mode,
        config=CONFIG,
        config_hash=a.sha256_json(CONFIG),
        code=code,
        registration=REGHASH,
        data_hash=a.EXPECTED_DRYRUN_MANIFEST_SHA,
        inputs=info,
        git=dict(commit=commit, dirty_state=dirty),
        python=platform.python_version(),
        numpy=np.__version__,
        os=platform.platform(),
        start=a.utc_now_iso(),
        runs=[],
    )
    print("verified", mode, info, flush=True)
    start = CLOCK()
    with ExitStack() as stack:
        if mode == "cuda":
            from device import session
            from backend import train

            ws = stack.enter_context(session())
            x = np.zeros((1, 2, 64))
            train(x, x, np.zeros((1, 1, 1, 5), np.int32), workspace=ws)
        else:
            ctx = get_context("spawn")
            pool = stack.enter_context(
                ProcessPoolExecutor(
                    2, mp_context=ctx, initializer=warm, initargs=(mode, ctx.Barrier(2))
                )
            )
            futures = [pool.submit(os.getpid) for _ in range(2)]
            for future in futures:
                future.result()
        record["setup_s"] = CLOCK() - start
        print("ready", mode, record["setup_s"], flush=True)
        for rep in range(2):
            start = CLOCK()
            if mode == "cuda":
                out, stats = accelerated(graphs, SEEDS, ws)
                stats["workspace_bytes"] = ws.capacity
            else:
                jobs = [pool.submit(work, mode, graphs, s) for s in SEEDS]
                out = {}
                stats = []
                for job in jobs:
                    values, stat = job.result()
                    out.update(values)
                    stats.append(stat)
                    print(mode, rep, stat, flush=True)
                verify(len({x["pid"] for x in stats}) == 2, "worker count")
            seconds = CLOCK() - start
            fingerprint = a.sha256_json(out)
            print(mode, rep, seconds, fingerprint, flush=True)
            if rep == 0:
                record["trace"] = out
            verify(record["trace"] == out, "nonreproducible")
            record["runs"].append(dict(wall_s=seconds, stats=stats, sha256=fingerprint))
    verify(code == {p: a.sha256_file(HERE / p) for p in names}, "source changed")
    verify(info == load()[1], "inputs changed")
    record["end"] = a.utc_now_iso()
    with dest.open("x", encoding="utf8") as f:
        json.dump(record, f, indent=2)


if __name__ == "__main__":
    main(sys.argv[1])
