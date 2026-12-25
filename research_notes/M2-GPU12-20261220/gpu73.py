"""GPU.7.3: Bit-exact equivalence across the 7 remaining ROLE48 contexts.

Complements T01_degree_A_0 (verified in GPU.6/GPU.7.1-7.2) to cover all 8/8
(T01/T02 x degree/random x A/B) contexts at block index 0:
  - Phase A: GPU.7.2 resident overlapped CUDA on all 7 blocks in one reused session.
  - Phase B: Direct 42/42 match vs archived ROLE48 Python 3.12.16 on T01_degree_B_0,
             T01_random_A_0, T01_random_B_0.
  - Phase C: Full 42/42 + 1680/1680 loss cross-check vs Numba CPU on all 4 T02 blocks.
  - Phase D: Unmodified pure-Python a.train_worker on 2 models/block across all 4 T02 blocks.

Read-only with respect to ROLE48 and all GPU.1-GPU.7.2 artifacts.
Writes only dev73-cuda.json exclusively via open('x').
"""

from __future__ import annotations

import statistics  # noqa: F401  # load stdlib before repo src/statistics

import json
import os
import platform
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from typing import Any

from representative import low_priority

if __name__ in ("__main__", "__mp_main__"):
    low_priority()

import numpy as np  # noqa: E402
from gpu5 import EPOCHS, HERE, REG, REGHASH, SEEDS, WIDTH, a, digest, verify, warm  # noqa: E402
from gpu6 import start_model  # noqa: E402
from resident7 import resident_session, train_resident_single  # noqa: E402
from sampling7 import PairSpec, ParallelSampler, pair_windows  # noqa: E402

ROOT = HERE.parents[1]
ROLE_DIR = ROOT / "research_notes/M2-ROLE48-20261220"
CLOCK = time.perf_counter
ARCHIVED_KEYS: tuple[tuple[str, str, str, int], ...] = (
    ("T01", "degree", "B", 0),
    ("T01", "random", "A", 0),
    ("T01", "random", "B", 0),
)
T02_KEYS: tuple[tuple[str, str, str, int], ...] = (
    ("T02", "degree", "A", 0),
    ("T02", "degree", "B", 0),
    ("T02", "random", "A", 0),
    ("T02", "random", "B", 0),
)
ALL_KEYS = ARCHIVED_KEYS + T02_KEYS
PYTHON_PROBE_LABELS: tuple[tuple[str, int], ...] = (
    ("0_base", 13),
    ("6_growth", 101),
)
CONFIG: dict[str, Any] = dict(
    archived_keys=[list(k) for k in ARCHIVED_KEYS],
    t02_keys=[list(k) for k in T02_KEYS],
    python_probes=[[lbl, s] for lbl, s in PYTHON_PROBE_LABELS],
    seeds=list(SEEDS),
    epochs=EPOCHS,
    width=WIDTH,
    dimension=64,
    margin=2.0,
    learning_rate=0.01,
    batch_size=1,
    cuda_batch=21,
    sampler_workers=3,
    prefetch=2,
    numba_workers=2,
    python_workers=2,
    affinity=85,
    priority="BelowNormal",
)


def _import_role() -> Any:
    role_path = str(ROLE_DIR.resolve())
    if role_path not in sys.path:
        sys.path.insert(0, role_path)
    import run as role  # noqa: PLC0415

    return role


def load_t01_t02_t03_specs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Verify registration/code/snapshots and build T01 and T02 specs identically to ROLE48."""
    verify(a.sha256_file(REG) == REGHASH, "registration hash")
    header = json.loads(REG.read_bytes())
    binding = header["inputs"]
    verify(
        a.sha256_file(a.DRYRUN_MANIFEST) == a.EXPECTED_DRYRUN_MANIFEST_SHA,
        "dryrun manifest hash",
    )
    verify(
        (a.DIM, a.LR, a.MARGIN, a.EPOCHS, a.SEEDS) == (64, 0.01, 2, 400, SEEDS),
        "A1 configuration",
    )
    for rel, expected_sha in binding["code"].items():
        verify(a.sha256_file(ROOT / rel) == expected_sha, f"locked code {rel}")
    manifest = json.loads(a.DRYRUN_MANIFEST.read_bytes())
    verify(manifest["mode"] == "dev_dryrun", "manifest scope")

    graphs: dict[str, dict[str, Any]] = {}
    info: dict[str, dict[str, Any]] = {}
    for sid in ("T01", "T02", "T03"):
        (record,) = [s for s in manifest["snapshots"] if s["snapshot_id"] == sid]
        g, pq_sha = a.load_verified_snapshot(sid, record)
        verify(pq_sha == binding["snapshot_files"][sid], f"snapshot hash {sid}")
        e_map = {v: i for i, v in enumerate(g["entities"])}
        r_map = {v: i for i, v in enumerate(sorted(g["relations"]))}
        graphs[sid] = g
        info[sid] = dict(
            parquet=pq_sha,
            entities=a.sha256_json(e_map),
            relations=a.sha256_json(r_map),
            nodes=len(g["entities"]),
            edges=len(g["triples"]),
            nrel=len(g["relations"]),
        )

    specs: dict[str, tuple[dict[str, Any], int, dict[str, int]]] = {}
    for left, right in (("T01", "T02"), ("T02", "T03")):
        gl, gr = graphs[left], graphs[right]
        cl = Counter(r for _, r, _ in gl["triples"])
        cr = Counter(r for _, r, _ in gr["triples"])
        growth = {rel: cr[rel] - cl[rel] for rel in sorted(set(cl) | set(cr))}
        new_nodes = len(gr["entities"]) - len(gl["entities"])
        verify(new_nodes >= 0 and all(v >= 0 for v in growth.values()), f"delta {left}")
        specs[left] = (gl, new_nodes, growth)
    return specs, info, header


def prepare_block(
    role: Any,
    specs: dict[str, Any],
    header: dict[str, Any],
    key: tuple[str, str, str, int],
) -> tuple[list[Any], list[PairSpec], tuple[int, int], dict[str, Any], list[Any]]:
    block_name = role.name(key)
    names = specs[key[0]][0]["entities"]
    job_list, meta = role.jobs(specs, key)
    plan_sha = a.sha256_json(meta)
    verify(plan_sha == header["schedule"][block_name], f"schedule {block_name}")

    groups: dict[tuple[int, int, str], dict[str, Any]] = {}
    for label, g, s, domain in job_list:
        j_str, arm = label.split("_")
        ent = {x: i for i, x in enumerate(g["entities"])}
        rel = {x: i for i, x in enumerate(sorted(g["relations"]))}
        triples = [(ent[h], rel[r], ent[t]) for h, r, t in g["triples"]]
        old = [i for x, i in ent.items() if not x.startswith("B1_" + domain + "_")]
        verify([g["entities"][i] for i in old] == names, "old ID order")
        groups.setdefault((int(j_str), s, domain), {})[arm] = (
            label,
            ent,
            rel,
            triples,
            old,
        )
    verify(len(groups) == 21, f"pair count {block_name}")
    pairs = [
        (s, d, (arms["base"], arms["growth"]))
        for (_, s, d), arms in sorted(groups.items())
    ]
    pair_specs: list[PairSpec] = []
    edges_0 = len(pairs[0][2][0][3])
    edges_1 = len(pairs[0][2][1][3])
    for seed, domain, arms in pairs:
        g0 = (len(arms[0][1]), arms[0][3])
        g1 = (len(arms[1][1]), arms[1][3])
        verify(len(g0[1]) == edges_0 and len(g1[1]) == edges_1, "uniform edge count")
        nrs = (len(arms[0][2]), len(arms[1][2]))
        pair_specs.append((seed, domain, (g0, g1), nrs))
    return pairs, pair_specs, (edges_0, edges_1), meta, job_list


def _init_tables(pairs: list[Any]) -> list[tuple[np.ndarray, np.ndarray]]:
    tables: list[tuple[np.ndarray, np.ndarray]] = []
    for arm in (0, 1):
        models = [
            start_model(arms[arm], seed, domain) for seed, domain, arms in pairs
        ]
        tables.append(tuple(np.stack(x) for x in zip(*models, strict=True)))
    return tables


def _extract_outputs(
    pairs: list[Any], arm_outputs: list[tuple[np.ndarray, np.ndarray, np.ndarray]]
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    final: dict[str, list[str]] = {}
    loss_trace: dict[str, list[str]] = {}
    n_win = EPOCHS // WIDTH
    for j, (seed, _, arms) in enumerate(pairs):
        for arm in (0, 1):
            label = arms[arm][0]
            old_idx = arms[arm][4]
            e_arm, r_arm, l_arm = arm_outputs[arm]
            key = f"{label}-{seed}"
            final[key] = [digest(e_arm[j]), digest(r_arm[j]), digest(e_arm[j, old_idx])]
            loss_trace[key] = [
                digest(l_arm[j, w * WIDTH : (w + 1) * WIDTH]) for w in range(n_win)
            ]
    return final, loss_trace


def _load_archived_ref(
    role: Any,
    key: tuple[str, str, str, int],
    header: dict[str, Any],
    meta: dict[str, Any],
) -> tuple[dict[str, list[str]], str, str]:
    block_name = role.name(key)
    receipt = role.verify(REG.parent, key, header["inputs"])
    verify(
        [[x["label"], x["seed"]] for x in receipt["jobs"]] == meta["order"],
        f"archived order {block_name}",
    )
    npz_path = REG.parent / (block_name + ".npz")
    json_path = REG.parent / (block_name + ".json")
    expected: dict[str, list[str]] = {}
    with np.load(npz_path, allow_pickle=False) as saved:
        verify(
            json.loads(str(saved["meta"])) == meta
            and set(saved.files) == set(meta["graphs"]) | {"meta"},
            f"archived meta {block_name}",
        )
        for entry in receipt["jobs"]:
            label, s = entry["label"], entry["seed"]
            mat = saved[label]
            expected[f"{label}-{s}"] = [
                entry["entities"],
                entry["relations"],
                digest(mat[SEEDS.index(s)]),
            ]
    verify(len(expected) == 42, f"archived count {block_name}")
    return expected, a.sha256_file(json_path), a.sha256_file(npz_path)


def _numba_pair_worker(pair: tuple[int, str, tuple[Any, Any]]) -> dict[str, Any]:
    """Run one (base, growth) pair on Numba CPU with exact pair_windows parity."""
    from backend import train

    t_cpu = time.process_time()
    seed, domain, arms = pair
    tables = []
    loss_trace: dict[str, list[str]] = {}
    for arm in (0, 1):
        e_init, r_init = start_model(arms[arm], seed, domain)
        tables.append((e_init[None], r_init[None]))
        loss_trace[f"{arms[arm][0]}-{seed}"] = []
    spec = ((len(arms[0][1]), arms[0][3]), (len(arms[1][1]), arms[1][3]))
    for arm, slots in pair_windows(spec, seed, domain, EPOCHS, WIDTH):
        e_out, r_out, loss_out = train(*tables[arm], slots[None], backend="numba")
        tables[arm] = (e_out, r_out)
        loss_trace[f"{arms[arm][0]}-{seed}"].append(digest(loss_out[0]))
    final: dict[str, list[str]] = {}
    for arm in (0, 1):
        label = arms[arm][0]
        old_idx = arms[arm][4]
        e_arm, r_arm = tables[arm]
        key = f"{label}-{seed}"
        verify(len(loss_trace[key]) == EPOCHS // WIDTH, f"numba loss len {key}")
        final[key] = [digest(e_arm[0]), digest(r_arm[0]), digest(e_arm[0, old_idx])]
    return dict(
        pid=os.getpid(),
        cpu_s=time.process_time() - t_cpu,
        final=final,
        loss_trace=loss_trace,
    )


def _python_probe_worker(job: tuple[str, dict[str, Any], int, str]) -> dict[str, Any]:
    """Run unmodified A1 train_worker in a BelowNormal CPU process."""
    t_cpu = time.process_time()
    t_wall = time.perf_counter()
    label, seed, ent, rel = a.train_worker(job)
    old_idx = [
        i for i, e in enumerate(job[1]["entities"]) if not e.startswith("B1_" + job[3] + "_")
    ]
    return dict(
        pid=os.getpid(),
        label=label,
        seed=seed,
        cpu_s=time.process_time() - t_cpu,
        wall_s=time.perf_counter() - t_wall,
        entry=[digest(ent), digest(rel), digest(ent[old_idx])],
    )


def _low_init() -> None:
    low_priority()


def _numba_init(barrier: Any) -> None:
    low_priority()
    warm("numba", barrier)


def main() -> None:
    files = [
        HERE / name
        for name in (
            "gpu73.py",
            "sampling7.py",
            "resident7.py",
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
    out_path = HERE / "dev73-cuda.json"
    verify(not out_path.exists(), "immutable output exists")

    role = _import_role()
    specs, snap_info, header = load_t01_t02_t03_specs()
    git, dirty = a.get_git_info()
    verify(git != "unknown", "git")
    config_hash = a.sha256_json(CONFIG)
    started = a.utc_now_iso()

    prepared: dict[str, tuple[list[Any], list[PairSpec], tuple[int, int], dict[str, Any], list[Any]]] = {}
    for key in ALL_KEYS:
        prepared[role.name(key)] = prepare_block(role, specs, header, key)

    # Phase A: GPU.7.2 CUDA across all 7 blocks in ONE reused sampler + resident session
    blocks_out: dict[str, dict[str, Any]] = {}
    t_setup = CLOCK()
    with ParallelSampler(workers=3, prefetch=2) as sampler, resident_session() as ws:
        tiny = np.zeros((1, 2, 64), dtype=np.float64)
        train_resident_single(
            tiny, tiny, np.zeros((1, 1, 1, 5), np.int32), width=1, workspace=ws
        )
        cuda_setup_s = CLOCK() - t_setup
        print(f"GPU.7.3 CUDA session ready in {cuda_setup_s:.2f}s", flush=True)
        for key in ALL_KEYS:
            block_name = role.name(key)
            pairs, pair_specs, edges_per_arm, meta, _ = prepared[block_name]
            t0 = CLOCK()
            tables = _init_tables(pairs)
            init_s = CLOCK() - t0
            t1 = CLOCK()
            arm_outputs, stats = ws.train_overlapped(
                tables,
                sampler.stream_block(pair_specs, EPOCHS, WIDTH),
                epochs=EPOCHS,
                width=WIDTH,
                edges_per_arm=edges_per_arm,
            )
            train_wall_s = CLOCK() - t1
            wall_s = CLOCK() - t0
            final, loss_trace = _extract_outputs(pairs, arm_outputs)
            worker_stats = sampler.last_worker_stats
            verify(
                stats["weight_h2d_transfers"] == 4
                and stats["weight_dtoh_transfers"] == 4
                and stats["slot_h2d_transfers"] == 80
                and stats["loss_dtoh_transfers"] == 2
                and len({w["pid"] for w in worker_stats}) == 3,
                f"residency invariants {block_name}",
            )
            blocks_out[block_name] = dict(
                key=list(key),
                plan_sha256=header["schedule"][block_name],
                edges_per_arm=list(edges_per_arm),
                nodes_per_arm=[int(tables[0][0].shape[1]), int(tables[1][0].shape[1])],
                init_s=init_s,
                train_wall_s=train_wall_s,
                wall_s=wall_s,
                stats=stats,
                worker_stats=worker_stats,
                final=final,
                loss_trace=loss_trace,
                final_sha256=a.sha256_json(final),
                loss_trace_sha256=a.sha256_json(loss_trace),
            )
            print(
                f"  [CUDA] {block_name}: wall={wall_s:.2f}s init={init_s:.2f}s "
                f"host_wait={stats['host_wait_s']:.2f}s gpu_wait={stats['gpu_wait_s']:.2f}s "
                f"pack={stats['pack_submit_s']:.2f}s dtoh={stats['final_sync_dtoh_s']:.2f}s "
                f"vram={stats['capacity']} pinned={stats['pinned_capacity']}",
                flush=True,
            )

    # Phase B: Verify archived ROLE48 Python 3.12.16 on T01_degree_B_0, T01_random_A_0, T01_random_B_0
    archived_checks: dict[str, dict[str, Any]] = {}
    for key in ARCHIVED_KEYS:
        block_name = role.name(key)
        _, _, _, meta, _ = prepared[block_name]
        expected, receipt_sha, arrays_sha = _load_archived_ref(role, key, header, meta)
        verify(
            blocks_out[block_name]["final"] == expected,
            f"ROLE48 mismatch on {block_name}",
        )
        archived_checks[block_name] = dict(
            receipt_sha256=receipt_sha,
            arrays_sha256=arrays_sha,
            matched=42,
            final_sha256=a.sha256_json(expected),
        )
        print(f"  [ROLE48 3.12.16] {block_name}: 42/42 MATCH", flush=True)

    # Phase C: Full 42/42 + 1680/1680 loss Numba CPU cross-check on all 4 T02 blocks
    ctx = get_context("spawn")
    t_numba = CLOCK()
    numba_checks: dict[str, dict[str, Any]] = {}
    with ProcessPoolExecutor(
        max_workers=2,
        mp_context=ctx,
        initializer=_numba_init,
        initargs=(ctx.Barrier(2),),
    ) as pool:
        for fut in [pool.submit(os.getpid) for _ in range(2)]:
            fut.result()
        numba_setup_s = CLOCK() - t_numba
        print(f"GPU.7.3 Numba pool ready in {numba_setup_s:.2f}s", flush=True)
        for key in T02_KEYS:
            block_name = role.name(key)
            pairs, _, _, _, _ = prepared[block_name]
            t0 = CLOCK()
            numba_final: dict[str, list[str]] = {}
            numba_loss: dict[str, list[str]] = {}
            pids: set[int] = set()
            cpu_total = 0.0
            for fut in as_completed([pool.submit(_numba_pair_worker, p) for p in pairs]):
                res = fut.result()
                pids.add(res["pid"])
                cpu_total += res["cpu_s"]
                numba_final.update(res["final"])
                numba_loss.update(res["loss_trace"])
            wall_s = CLOCK() - t0
            verify(len(pids) == 2 and len(numba_final) == 42, f"numba coverage {block_name}")
            verify(
                numba_final == blocks_out[block_name]["final"],
                f"numba final mismatch {block_name}",
            )
            verify(
                numba_loss == blocks_out[block_name]["loss_trace"],
                f"numba loss mismatch {block_name}",
            )
            numba_checks[block_name] = dict(
                wall_s=wall_s,
                cpu_s=cpu_total,
                workers=sorted(pids),
                matched_final=42,
                matched_loss=42 * (EPOCHS // WIDTH),
                final_sha256=a.sha256_json(numba_final),
                loss_trace_sha256=a.sha256_json(numba_loss),
            )
            print(
                f"  [Numba] {block_name}: wall={wall_s:.2f}s cpu={cpu_total:.2f}s "
                f"42/42 final & 1680/1680 loss MATCH",
                flush=True,
            )

    # Phase D: Unmodified pure-Python a.train_worker on 2 models/block across all 4 T02 blocks
    py_tasks: list[tuple[str, tuple[str, dict[str, Any], int, str]]] = []
    for key in T02_KEYS:
        block_name = role.name(key)
        _, _, _, _, job_list = prepared[block_name]
        by_key = {(lbl, s): job for lbl, g, s, d in job_list for job in [(lbl, g, s, d)]}
        for lbl, s in PYTHON_PROBE_LABELS:
            py_tasks.append((block_name, by_key[(lbl, s)]))

    t_py = CLOCK()
    python_checks: dict[str, dict[str, list[str]]] = {role.name(k): {} for k in T02_KEYS}
    python_stats: list[dict[str, Any]] = []
    with ProcessPoolExecutor(
        max_workers=2, mp_context=ctx, initializer=_low_init
    ) as pool:
        futs = [pool.submit(_python_probe_worker, job) for _, job in py_tasks]
        for (block_name, _), fut in zip(py_tasks, futs, strict=True):
            res = fut.result()
            mkey = f"{res['label']}-{res['seed']}"
            verify(
                res["entry"] == blocks_out[block_name]["final"][mkey],
                f"pure python mismatch {block_name} {mkey}",
            )
            python_checks[block_name][mkey] = res["entry"]
            python_stats.append(
                dict(
                    block=block_name,
                    model=mkey,
                    pid=res["pid"],
                    cpu_s=res["cpu_s"],
                    wall_s=res["wall_s"],
                )
            )
            print(
                f"  [Python a.train_worker] {block_name} {mkey}: MATCH ({res['wall_s']:.2f}s)",
                flush=True,
            )
    python_wall_s = CLOCK() - t_py

    verify(all(a.sha256_file(p) == code[p.name] for p in files), "source changed")
    verify(load_t01_t02_t03_specs()[1] == snap_info, "inputs changed")

    result = dict(
        mode="gpu73_multi_context",
        start=started,
        end=a.utc_now_iso(),
        inputs=dict(
            registration=REGHASH,
            manifest=a.EXPECTED_DRYRUN_MANIFEST_SHA,
            snapshots=snap_info,
        ),
        config=CONFIG,
        config_hash=config_hash,
        code=code,
        git=dict(commit=git, dirty_state=dirty),
        python=platform.python_version(),
        numpy=np.__version__,
        pyarrow=sys.modules["pyarrow"].__version__,
        os=platform.platform(),
        cuda_setup_s=cuda_setup_s,
        numba_setup_s=numba_setup_s,
        python_wall_s=python_wall_s,
        blocks=blocks_out,
        archived_checks=archived_checks,
        numba_checks=numba_checks,
        python_checks=python_checks,
        python_stats=python_stats,
    )
    with out_path.open("x", encoding="utf8") as f:
        json.dump(result, f, sort_keys=True, allow_nan=False)
    print("Wrote", out_path.name, flush=True)


if __name__ == "__main__":
    main()
