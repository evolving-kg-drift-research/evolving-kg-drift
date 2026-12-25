"""GPU.7.1 + GPU.7.2 benchmark and exact replay of ROLE48 block T01_degree_A_0.

Read-only with respect to ROLE48 and all GPU.1-GPU.6 artifacts. Writes only
dev7-cuda.json exclusively via open('x').
"""

from __future__ import annotations

import hashlib
import json
import platform
import time
from typing import Any

from representative import low_priority

if __name__ in ("__main__", "__mp_main__"):
    low_priority()

import numpy as np  # noqa: E402
from gpu5 import EPOCHS, HERE, SEEDS, WIDTH, a, digest, verify  # noqa: E402
from gpu6 import BLOCK, KEY, prepare, start_model  # noqa: E402
from resident7 import resident_session, train_resident_single  # noqa: E402
from sampling7 import PairSpec, ParallelSampler  # noqa: E402

CLOCK = time.perf_counter
CONFIG = dict(
    key=KEY,
    seeds=SEEDS,
    epochs=EPOCHS,
    width=WIDTH,
    dimension=64,
    margin=2.0,
    learning_rate=0.01,
    batch_size=1,
    cuda_batch=21,
    sampler_workers=3,
    prefetch=2,
    repeats=2,
    affinity=85,
    priority="BelowNormal",
)


def _to_pair_specs(pairs: list) -> tuple[list[PairSpec], tuple[int, int]]:
    specs: list[PairSpec] = []
    edges_0 = len(pairs[0][2][0][3])
    edges_1 = len(pairs[0][2][1][3])
    for seed, domain, arms in pairs:
        g0 = (len(arms[0][1]), arms[0][3])
        g1 = (len(arms[1][1]), arms[1][3])
        verify(len(g0[1]) == edges_0 and len(g1[1]) == edges_1, "edge count mismatch")
        nrs = (len(arms[0][2]), len(arms[1][2]))
        specs.append((seed, domain, (g0, g1), nrs))
    return specs, (edges_0, edges_1)


def run_sampling_bench(
    specs: list[PairSpec], workers: int, prefetch: int
) -> dict[str, Any]:
    t0 = CLOCK()
    with ParallelSampler(workers=workers, prefetch=prefetch) as sampler:
        setup_s = CLOCK() - t0
        t1 = CLOCK()
        sha = hashlib.sha256()
        win_count = 0
        models = len(specs)
        for step, arm, w_epochs, chunks in sampler.stream_block(specs, EPOCHS, WIDTH):
            edges = chunks[0][1].shape[2]
            buf = np.empty((models, w_epochs, edges, 5), dtype=np.int32)
            for sl, chunk in chunks:
                buf[sl] = chunk
            sha.update(f"{step}:{arm}:{w_epochs}:".encode())
            sha.update(buf.tobytes())
            win_count += 1
        wall_s = CLOCK() - t1
        worker_stats = sampler.last_worker_stats
    verify(win_count == 2 * (EPOCHS // WIDTH), "window count")
    verify(len({x["pid"] for x in worker_stats}) == workers, "worker pid count")
    return dict(
        workers=workers,
        prefetch=prefetch,
        setup_s=setup_s,
        wall_s=wall_s,
        windows=win_count,
        slots_sha256=sha.hexdigest(),
        worker_stats=worker_stats,
    )


def _init_tables(pairs: list) -> list[tuple[np.ndarray, np.ndarray]]:
    tables: list[tuple[np.ndarray, np.ndarray]] = []
    for arm in (0, 1):
        models = [
            start_model(arms[arm], seed, domain) for seed, domain, arms in pairs
        ]
        tables.append(tuple(np.stack(x) for x in zip(*models, strict=True)))
    return tables


def _extract_outputs(
    pairs: list, arm_outputs: list[tuple[np.ndarray, np.ndarray, np.ndarray]]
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


def main() -> None:
    files = [
        HERE / name
        for name in (
            "gpu7.py",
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
    path = HERE / "dev7-cuda.json"
    verify(not path.exists(), "immutable output exists")

    pairs, expected, bindings = prepare()
    dev6_path = HERE / "dev6-cuda.json"
    dev6_sha = a.sha256_file(dev6_path)
    dev6 = json.loads(dev6_path.read_bytes())
    ref_loss = {k: [row[2] for row in rows] for k, rows in dev6["trace"].items()}
    git, dirty = a.get_git_info()
    verify(git != "unknown", "git")
    config_hash = a.sha256_json(CONFIG)
    specs, edges_per_arm = _to_pair_specs(pairs)
    print("Plan verified", BLOCK, bindings["plan"], flush=True)

    started = a.utc_now_iso()

    # Part A: GPU.7.1 standalone parallel sampling benchmark (w=1 vs w=3)
    w1 = run_sampling_bench(specs, workers=1, prefetch=2)
    print(f"GPU.7.1 w1: wall={w1['wall_s']:.2f}s sha={w1['slots_sha256']}", flush=True)
    w3 = run_sampling_bench(specs, workers=3, prefetch=2)
    print(f"GPU.7.1 w3: wall={w3['wall_s']:.2f}s sha={w3['slots_sha256']}", flush=True)
    verify(w1["slots_sha256"] == w3["slots_sha256"], "GPU.7.1 w1 != w3")

    # Part B: GPU.7.2 overlapped CPU prep + VRAM-resident GPU training (2 repeats)
    t_setup = CLOCK()
    runs: list[dict[str, Any]] = []
    ref_final_out: dict[str, list[str]] | None = None
    ref_loss_out: dict[str, list[str]] | None = None
    final_sha = ""
    loss_sha = ""
    with (
        ParallelSampler(workers=3, prefetch=2) as sampler,
        resident_session() as ws,
    ):
        tiny = np.zeros((1, 2, 64), dtype=np.float64)
        train_resident_single(
            tiny, tiny, np.zeros((1, 1, 1, 5), np.int32), width=1, workspace=ws
        )
        setup_s = CLOCK() - t_setup
        print(f"GPU.7.2 ready in {setup_s:.2f}s", flush=True)
        for rep in range(2):
            t_start = CLOCK()
            tables = _init_tables(pairs)
            init_s = CLOCK() - t_start
            t_train = CLOCK()
            arm_outputs, stats = ws.train_overlapped(
                tables,
                sampler.stream_block(specs, EPOCHS, WIDTH),
                epochs=EPOCHS,
                width=WIDTH,
                edges_per_arm=edges_per_arm,
            )
            train_wall_s = CLOCK() - t_train
            wall_s = CLOCK() - t_start
            final, loss_trace = _extract_outputs(pairs, arm_outputs)
            verify(final == expected, f"ROLE48 final mismatch rep={rep}")
            verify(loss_trace == ref_loss, f"GPU.6 loss mismatch rep={rep}")
            cur_final_sha = a.sha256_json(final)
            cur_loss_sha = a.sha256_json(loss_trace)
            if ref_final_out is None:
                ref_final_out = final
                ref_loss_out = loss_trace
                final_sha = cur_final_sha
                loss_sha = cur_loss_sha
            else:
                verify(final == ref_final_out, "repeat final mismatch")
                verify(loss_trace == ref_loss_out, "repeat loss mismatch")
            worker_stats = sampler.last_worker_stats
            verify(len({x["pid"] for x in worker_stats}) == 3, "worker pid count")
            runs.append(
                dict(
                    repeat=rep,
                    init_s=init_s,
                    train_wall_s=train_wall_s,
                    wall_s=wall_s,
                    stats=stats,
                    worker_stats=worker_stats,
                    final_sha256=cur_final_sha,
                    loss_trace_sha256=cur_loss_sha,
                )
            )
            print(
                f"GPU.7.2 rep={rep}: wall={wall_s:.2f}s init={init_s:.2f}s "
                f"host_wait={stats['host_wait_s']:.2f}s gpu_wait={stats['gpu_wait_s']:.2f}s "
                f"pack_submit={stats['pack_submit_s']:.2f}s "
                f"final_dtoh={stats['final_sync_dtoh_s']:.2f}s "
                f"vram={stats['capacity']} pinned={stats['pinned_capacity']}",
                flush=True,
            )

    verify(all(a.sha256_file(p) == code[p.name] for p in files), "source changed")
    verify(prepare()[1:] == (expected, bindings), "bindings changed")
    verify(a.sha256_file(dev6_path) == dev6_sha, "dev6 changed")

    result = dict(
        mode="cuda_resident_overlapped",
        start=started,
        end=a.utc_now_iso(),
        inputs=bindings,
        dev6_cuda_sha256=dev6_sha,
        config=CONFIG,
        config_hash=config_hash,
        code=code,
        git=dict(commit=git, dirty_state=dirty),
        python=platform.python_version(),
        numpy=np.__version__,
        os=platform.platform(),
        gpu71=dict(w1=w1, w3=w3),
        gpu72=dict(setup_s=setup_s, runs=runs),
        final=ref_final_out,
        loss_trace=ref_loss_out,
        final_sha256=final_sha,
        loss_trace_sha256=loss_sha,
    )
    with path.open("x", encoding="utf8") as f:
        json.dump(result, f, sort_keys=True, allow_nan=False)
    print("Wrote", path.name, "final=", final_sha, "loss=", loss_sha, flush=True)


if __name__ == "__main__":
    main()
