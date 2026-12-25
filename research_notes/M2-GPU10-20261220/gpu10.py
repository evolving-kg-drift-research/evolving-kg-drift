"""Paired 400-epoch ROLE48 replay. Standalone read-only access to GPU Fresh."""

from __future__ import annotations

import json
import os
import platform
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import numpy as np
from gpu73 import _import_role, _init_tables, load_t01_t02_t03_specs, prepare_block
from gpu5 import a, digest
from lab9 import OUT, PIN, ROOT, check, registration, sha

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "M2-GPU12-20261220"
ORDER = (21, 42, 42, 21)
SIDS = ("T01", "T02")
SEEDS = (13, 37, 101)
EPOCHS = 400
WIDTH = 10
CFG = dict(
    order=ORDER,
    snapshots=SIDS,
    blocks=[0, 1],
    family="degree",
    replica="A",
    seeds=SEEDS,
    epochs=EPOCHS,
    width=WIDTH,
    dimension=64,
    precision="float64",
    lr=0.01,
    margin=2.0,
    workers=3,
    prefetch=2,
    batch_size=1,
)
clock = time.perf_counter
Row = dict[str, Any]


def keys(sid: str) -> list[tuple]:
    check(sid in SIDS, "Dev only")
    return [(sid, "degree", "A", i) for i in (0, 1)]


def sources() -> Row:
    names = [
        HERE / "gpu10.py",
        HERE / "verify10.py",
        HERE.parent / "M2-GPU9-20261220/lab9.py",
    ]
    names.extend(
        PARENT / name
        for name in (
            "gpu5.py",
            "gpu6.py",
            "gpu73.py",
            "sampling7.py",
            "resident7.py",
            "device.py",
            "transe.cu",
            "representative.py",
        )
    )
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in names}


def plan() -> tuple:
    head = registration()
    check(head["mode"] == "fresh", "wrong run")
    specs, info, prior = load_t01_t02_t03_specs()
    check(
        prior["schedule"] == head["schedule"] and len(head["schedule"]) == 384,
        "schedule",
    )
    role = _import_role()
    plans = {}
    for sid in SIDS:
        for key in keys(sid):
            pairs, _, edges, meta, _ = prepare_block(role, specs, head, key)
            plans[role.name(key)] = dict(
                schedule=a.sha256_json(meta),
                edges=edges,
                shapes=[[len(g[1]), len(g[2])] for g in pairs[0][2]],
                entity_map=a.sha256_json([g[1] for _, _, arms in pairs for g in arms]),
                relation_map=a.sha256_json(
                    [g[2] for _, _, arms in pairs for g in arms]
                ),
            )
            check(len(pairs) == 21 and len(meta["order"]) == 42, "model count")
            check(
                all(
                    [[len(g[1]), len(g[2])] for g in arms]
                    == plans[role.name(key)]["shapes"]
                    for _, _, arms in pairs
                ),
                "ragged models",
            )
        p, q = [plans[role.name(k)] for k in keys(sid)]
        check(
            p["shapes"] == q["shapes"] and p["edges"] == q["edges"], "cannot co-batch"
        )
    commit, dirty = a.get_git_info()
    check(commit != "unknown", "commit")
    return (
        role,
        specs,
        head,
        dict(
            config=CFG,
            config_hash=a.sha256_json(CFG),
            registration=PIN,
            plans=plans,
            source=sources(),
            inputs=info,
            git=dict(commit=commit, dirty_state=dirty),
            python=platform.python_version(),
            os=platform.platform(),
            numpy=np.__version__,
        ),
    )


def archive(head: Row) -> Row:
    # No creation of CUDA context before the caller has waited for the registered runner.
    manifest = OUT / "manifest.json"
    check(manifest.is_file(), "GPU Fresh not complete")
    m = json.loads(manifest.read_bytes())
    check(
        m["completed"] == 16128
        and m["inputs"] == head["inputs"]
        and m["mode"] == "fresh",
        "incomplete",
    )
    hashes = m["artifacts"]["hashes"]
    check(len(hashes) == 770 and hashes["registration.json"] == PIN, "inventory")
    for sid in SIDS:
        for k in keys(sid):
            for ext in (".json", ".npz"):
                name = "_".join(map(str, k)) + ext
                check(sha(OUT / name) == hashes[name], name)
    return m


def emit(directory: Path, meta: Row, name: str, pairs: list, tables: list) -> Row:
    # Same stacking order as role48_gpu._train_gpu_block. Only our private files.
    from b1_contract import unique_weights

    raw = {}
    weights = {}
    for j, (seed, _, arms) in enumerate(pairs):
        for i, g in enumerate(arms):
            label = g[0]
            e, r, loss = tables[i]
            check(loss.shape == (21, EPOCHS), "loss shape")
            old = e[j, g[4]]
            raw[label, seed] = old
            weights[f"{label}-{seed}"] = dict(
                e=digest(e[j]),
                r=digest(r[j]),
                old=digest(old),
                losses=[
                    digest(loss[j, n : n + WIDTH]) for n in range(0, EPOCHS, WIDTH)
                ],
            )
    check(len(weights) == 42, "missing jobs")
    arrays = {
        label: np.stack([raw[label, s] for s in SEEDS])
        for label in sorted(meta["graphs"])
    }
    unique_weights(arrays)
    path = directory / (name + ".npz")
    with path.open("xb") as f:
        np.savez(f, meta=json.dumps(meta, sort_keys=True), **arrays)
    result = dict(npz=sha(path), weights=weights)
    with (directory / (name + ".json")).open("x", encoding="utf8") as f:
        json.dump(result, f, sort_keys=True)
    return result


def trial(
    role: Any, specs: Row, head: Row, sid: str, size: int, sampler: Any, ws: Any
) -> Row:
    check(size in (21, 42), "concurrency")
    blocks = keys(sid)
    parts = []
    result = {}
    with TemporaryDirectory(prefix="gpu10-", dir=HERE) as tmp:
        start = clock()
        for offset in range(0, 2, size // 21):
            t0 = clock()
            items = [
                prepare_block(role, specs, head, key)
                for key in blocks[offset : offset + size // 21]
            ]
            pairs = [p for row in items for p in row[0]]
            ps = [p for row in items for p in row[1]]
            edges = items[0][2]
            check(
                len(pairs) == len(ps) == size and all(row[2] == edges for row in items),
                "batch",
            )
            t1 = clock()
            init = _init_tables(pairs)
            t2 = clock()
            outputs, stats = ws.train_overlapped(
                init,
                sampler.stream_block(ps, EPOCHS, WIDTH),
                epochs=EPOCHS,
                width=WIDTH,
                edges_per_arm=edges,
            )
            t3 = clock()
            check(
                [
                    stats[k + "_transfers"]
                    for k in ("weight_h2d", "weight_dtoh", "slot_h2d", "loss_dtoh")
                ]
                == [4, 4, 80, 2],
                "resident",
            )
            check(
                sum(r["pairs"] for r in sampler.last_worker_stats) == size
                and len(sampler.last_worker_stats) == 3,
                "sampling",
            )
            for j, item in enumerate(items):
                sliced = [
                    tuple(x[j * 21 : (j + 1) * 21] for x in table) for table in outputs
                ]
                name = role.name(blocks[offset + j])
                result[name] = emit(Path(tmp), item[3], name, item[0], sliced)
            parts.append(
                dict(
                    models=size,
                    plan_s=t1 - t0,
                    init_s=t2 - t1,
                    stream_s=t3 - t2,
                    write_hash_s=clock() - t3,
                    sampler=sampler.last_worker_stats,
                    cuda=stats,
                )
            )
        duration = clock() - start
        for name, value in result.items():
            check(
                json.loads((Path(tmp) / (name + ".json")).read_bytes()) == value,
                "receipt readback",
            )
    return dict(
        sid=sid,
        size=size,
        wall_s=duration,
        parts=parts,
        results=result,
        output_hash=a.sha256_json(result),
    )


def compare(row: Row, manifest: Row) -> None:
    for name, value in row["results"].items():
        receipt = json.loads((OUT / (name + ".json")).read_bytes())
        check(
            value["npz"]
            == receipt["sha256"]
            == manifest["artifacts"]["hashes"][name + ".npz"],
            "serialized archive " + name,
        )
        check(len(receipt["jobs"]) == 42, "receipt")
        for job in receipt["jobs"]:
            rec = value["weights"][f"{job['label']}-{job['seed']}"]
            check(
                rec["e"] == job["entities"] and rec["r"] == job["relations"],
                "weights " + name,
            )


def save(path: Path, value: Row) -> None:
    with path.open("x", encoding="utf8") as f:
        json.dump(value, f, sort_keys=True, allow_nan=False)


def main() -> None:
    role, specs, head, pre = plan()
    pin = HERE / "design-v1.json"
    for key in ("OPENBLAS_NUM_THREADS", "NUMBA_NUM_THREADS", "OMP_NUM_THREADS"):
        check(os.environ.get(key) == "1", key)
    if sys.argv[1:] == ["--plan"]:
        save(pin, pre)
        print("plan", sha(pin), pre["plans"], flush=True)
        return
    check(
        len(sys.argv) == 3 and sys.argv[1] == "--execute" and sys.argv[2] == sha(pin),
        "pin",
    )
    design = json.loads(pin.read_bytes())
    for key in pre:
        if key != "git":
            check(a.sha256_json(pre[key]) == a.sha256_json(design[key]), key)
    manifest = archive(head)
    check(
        not list(HERE.glob("trial-*.json")) and not (HERE / "summary.json").exists(),
        "immutable run",
    )
    from resident7 import resident_session, train_resident_single
    from sampling7 import ParallelSampler

    t0 = clock()
    start = a.utc_now_iso()
    records = []
    with ParallelSampler(workers=3, prefetch=2) as sampler, resident_session() as ws:
        x = np.zeros((1, 2, 64))
        train_resident_single(
            x, x, np.zeros((1, 1, 1, 5), np.int32), width=1, workspace=ws
        )
        # Exercise all worker queues, weights and both arms before timing.
        for sid in SIDS:
            pairs, ps, edges, _, _ = prepare_block(role, specs, head, keys(sid)[0])
            ws.train_overlapped(
                _init_tables(pairs),
                sampler.stream_block(ps, 1, 1),
                epochs=1,
                width=1,
                edges_per_arm=edges,
            )
        setup = clock() - t0
        print("warm", setup, flush=True)
        for sid in SIDS:
            expected = None
            for idx, size in enumerate(ORDER):
                row = trial(role, specs, head, sid, size, sampler, ws)
                compare(row, manifest)
                if expected is None:
                    expected = row["results"]
                check(expected == row["results"], "trajectory or final mismatch")
                name = f"trial-{sid}-{idx}.json"
                save(HERE / name, row)
                records.append(
                    dict(
                        file=name,
                        sha=sha(HERE / name),
                        seconds=row["wall_s"],
                        size=size,
                        sid=sid,
                    )
                )
                print(name, size, row["wall_s"], row["output_hash"], flush=True)
    check(
        sources() == pre["source"] and archive(registration()) == manifest,
        "source or binding changed",
    )
    save(
        HERE / "summary.json",
        dict(
            start=start,
            end=a.utc_now_iso(),
            warm_s=setup,
            records=records,
            design=sha(pin),
            git=pre["git"],
            archive=sha(OUT / "manifest.json"),
        ),
    )


if __name__ == "__main__":
    main()
