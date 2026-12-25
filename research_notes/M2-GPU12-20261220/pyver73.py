"""Cross-Python-version parity probe (run under CPython 3.12.10 and 3.12.14).

Checks:
  1. Fixture GOLDEN (Python, Numba, GPU.7.2 ResidentSession) at 1, 10, 100, 400 epochs.
  2. All 8/8 ROLE48 block-0 schedule SHA-256 hashes + init table hashes.
  3. 4 unmodified pure-Python a.train_worker models across T01_random_A_0 and T02_degree_A_0.
  4. 2 full 42-model GPU.7.2 CUDA blocks (T01_random_A_0 and T02_degree_A_0).

Writes immutably to dev73-<tag>.json via open('x').
"""

from __future__ import annotations

import statistics  # noqa: F401  # load stdlib before repo src/statistics

import json
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from typing import Any

from representative import low_priority

if __name__ in ("__main__", "__mp_main__"):
    low_priority()

import numpy as np  # noqa: E402
from backend import train  # noqa: E402
from gpu5 import EPOCHS, HERE, WIDTH, a, digest, verify  # noqa: E402
from gpu73 import (  # noqa: E402
    PYTHON_PROBE_LABELS,
    _extract_outputs,
    _import_role,
    _init_tables,
    _low_init,
    _python_probe_worker,
    load_t01_t02_t03_specs,
    prepare_block,
)
from resident7 import resident_session, train_resident_single  # noqa: E402
from sampling7 import ParallelSampler  # noqa: E402
from verify_fixture import GOLDEN, GRAPH, digest as fix_digest, fixture  # noqa: E402

CLOCK = time.perf_counter
EIGHT_CONTEXTS: tuple[tuple[str, str, str, int], ...] = (
    ("T01", "degree", "A", 0),
    ("T01", "degree", "B", 0),
    ("T01", "random", "A", 0),
    ("T01", "random", "B", 0),
    ("T02", "degree", "A", 0),
    ("T02", "degree", "B", 0),
    ("T02", "random", "A", 0),
    ("T02", "random", "B", 0),
)
CUDA_BLOCKS: tuple[tuple[str, str, str, int], ...] = (
    ("T01", "random", "A", 0),
    ("T02", "degree", "A", 0),
)


def main(tag: str) -> None:
    if tag not in ("py31210", "py31214"):
        raise ValueError(f"Unsupported tag: {tag!r}")
    out_path = HERE / f"dev73-{tag}.json"
    verify(not out_path.exists(), "immutable output exists")

    files = [
        HERE / name
        for name in (
            "pyver73.py",
            "gpu73.py",
            "sampling7.py",
            "resident7.py",
            "backend.py",
            "device.py",
            "transe.cu",
        )
    ]
    code = {p.name: a.sha256_file(p) for p in files}
    role = _import_role()
    specs, snap_info, header = load_t01_t02_t03_specs()
    git, dirty = a.get_git_info()
    started = a.utc_now_iso()

    # 1. Fixture GOLDEN across Python, Numba, and GPU.7.2 CUDA
    golden_check: dict[str, dict[str, str]] = {}
    with resident_session() as ws:
        for epochs in (1, 10, 100, 400):
            inputs, expected = fixture(GRAPH, 6, epochs)
            py_sha = fix_digest(expected)
            nb_out = train(*inputs, backend="numba")
            nb_sha = fix_digest(nb_out)
            width = 17 if epochs == 400 else max(1, epochs // 2)
            cu_out, _ = train_resident_single(
                *inputs, width=width, workspace=ws
            )
            cu_sha = fix_digest(cu_out)
            verify(
                py_sha == nb_sha == cu_sha == GOLDEN[epochs],
                f"GOLDEN mismatch epochs={epochs}",
            )
            golden_check[str(epochs)] = dict(python=py_sha, numba=nb_sha, cuda=cu_sha)
    print(f"[{tag}] fixture GOLDEN 4/4 MATCH (py={platform.python_version()})", flush=True)

    # 2. All 8/8 block-0 schedules + init hashes for the 2 CUDA blocks
    schedules: dict[str, str] = {}
    for key in EIGHT_CONTEXTS:
        block_name = role.name(key)
        _, meta = role.jobs(specs, key)
        h = a.sha256_json(meta)
        verify(h == header["schedule"][block_name], f"schedule {block_name}")
        schedules[block_name] = h

    init_hashes: dict[str, list[str]] = {}
    prepared: dict[str, Any] = {}
    for key in CUDA_BLOCKS:
        block_name = role.name(key)
        prep = prepare_block(role, specs, header, key)
        prepared[block_name] = prep
        tables = _init_tables(prep[0])
        init_hashes[block_name] = [
            digest(tables[0][0]),
            digest(tables[0][1]),
            digest(tables[1][0]),
            digest(tables[1][1]),
        ]
    print(f"[{tag}] schedules 8/8 & init hashes ready", flush=True)

    # 3. 4 pure-Python a.train_worker models across T01_random_A_0 and T02_degree_A_0
    ctx = get_context("spawn")
    py_tasks: list[tuple[str, Any]] = []
    for key in CUDA_BLOCKS:
        block_name = role.name(key)
        job_list = prepared[block_name][4]
        by_key = {(lbl, s): job for lbl, g, s, d in job_list for job in [(lbl, g, s, d)]}
        for lbl, s in PYTHON_PROBE_LABELS:
            py_tasks.append((block_name, by_key[(lbl, s)]))

    py_models: dict[str, dict[str, list[str]]] = {role.name(k): {} for k in CUDA_BLOCKS}
    with ProcessPoolExecutor(
        max_workers=2, mp_context=ctx, initializer=_low_init
    ) as pool:
        futs = [pool.submit(_python_probe_worker, job) for _, job in py_tasks]
        for (block_name, _), fut in zip(py_tasks, futs, strict=True):
            res = fut.result()
            py_models[block_name][f"{res['label']}-{res['seed']}"] = res["entry"]
    print(f"[{tag}] 4/4 pure-Python probe models done", flush=True)

    # 4. 2 full 42-model GPU.7.2 CUDA blocks
    cuda_blocks: dict[str, dict[str, Any]] = {}
    with ParallelSampler(workers=3, prefetch=2) as sampler, resident_session() as ws:
        tiny = np.zeros((1, 2, 64), dtype=np.float64)
        train_resident_single(
            tiny, tiny, np.zeros((1, 1, 1, 5), np.int32), width=1, workspace=ws
        )
        for key in CUDA_BLOCKS:
            block_name = role.name(key)
            pairs, pair_specs, edges_per_arm, _, _ = prepared[block_name]
            t0 = CLOCK()
            tables = _init_tables(pairs)
            arm_outputs, stats = ws.train_overlapped(
                tables,
                sampler.stream_block(pair_specs, EPOCHS, WIDTH),
                epochs=EPOCHS,
                width=WIDTH,
                edges_per_arm=edges_per_arm,
            )
            wall_s = CLOCK() - t0
            final, loss_trace = _extract_outputs(pairs, arm_outputs)
            verify(
                stats["weight_h2d_transfers"] == 4
                and stats["weight_dtoh_transfers"] == 4
                and stats["slot_h2d_transfers"] == 80
                and stats["loss_dtoh_transfers"] == 2,
                f"residency {block_name}",
            )
            for mkey, entry in py_models[block_name].items():
                verify(final[mkey] == entry, f"CUDA != Python {block_name} {mkey}")
            cuda_blocks[block_name] = dict(
                wall_s=wall_s,
                stats=stats,
                final=final,
                loss_trace=loss_trace,
                final_sha256=a.sha256_json(final),
                loss_trace_sha256=a.sha256_json(loss_trace),
            )
            print(
                f"[{tag}] CUDA {block_name}: wall={wall_s:.2f}s "
                f"final={cuda_blocks[block_name]['final_sha256'][:16]}...",
                flush=True,
            )

    verify(all(a.sha256_file(p) == code[p.name] for p in files), "source changed")

    record = dict(
        tag=tag,
        start=started,
        end=a.utc_now_iso(),
        python=platform.python_version(),
        sys_version=sys.version,
        executable=sys.executable,
        numpy=np.__version__,
        pyarrow=sys.modules["pyarrow"].__version__,
        os=platform.platform(),
        git=dict(commit=git, dirty_state=dirty),
        code=code,
        inputs=dict(
            registration=header["inputs"]["config_hash"],
            snapshots=snap_info,
        ),
        golden=golden_check,
        schedules=schedules,
        init_hashes=init_hashes,
        python_models=py_models,
        cuda_blocks=cuda_blocks,
    )
    with out_path.open("x", encoding="utf8") as f:
        json.dump(record, f, sort_keys=True, allow_nan=False)
    print(f"[{tag}] Wrote {out_path.name}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
