"""Unit, equivalence, and read-only audit verifier for GPU.7.1 and GPU.7.2."""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any

from representative import low_priority

if __name__ in ("__main__", "__mp_main__"):
    low_priority()

import numpy as np  # noqa: E402
import run_a1_screening as a  # noqa: E402
from backend import schedule, train  # noqa: E402
from device import session  # noqa: E402
from paired import windows as ref_windows  # noqa: E402
from representative import KEYS, init, pair  # noqa: E402
from resident7 import resident_session, train_resident_single  # noqa: E402
from sampling7 import PairSpec, ParallelSampler, pair_windows  # noqa: E402
from verify_fixture import GOLDEN, GRAPH, SEEDS, digest, fixture  # noqa: E402
from verify_gpu5 import HERE, canonical, check, file_digest  # noqa: E402

ROOT = HERE.parents[1]
RUN = ROOT / "outputs/role48_dev_20261220_v1"
REGHASH = "46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c"
BLOCK = "T01_degree_A_0"


def _make_pair_specs(graphs: tuple, count: int) -> list[PairSpec]:
    nrs = (
        max(r for _, r, _ in graphs[0][1]) + 1,
        max(r for _, r, _ in graphs[1][1]) + 1,
    )
    return [(seed, domain, graphs, nrs) for seed, domain in KEYS[:count]]


def _collect_sampler_hash(
    sampler: ParallelSampler, specs: list[PairSpec], epochs: int, width: int
) -> tuple[str, list[np.ndarray]]:
    sha = hashlib.sha256()
    collected: list[np.ndarray] = []
    for step, arm, w_epochs, chunks in sampler.stream_block(specs, epochs, width):
        full = np.empty(
            (len(specs), w_epochs, chunks[0][1].shape[2], 5), dtype=np.int32
        )
        for sl, arr in chunks:
            full[sl] = arr
        sha.update(f"{step}:{arm}:{w_epochs}:".encode())
        sha.update(full.tobytes())
        collected.append(full)
    return sha.hexdigest(), collected


def test_pair_windows_parity() -> int:
    dense = (2, [(h, 0, t) for h in range(2) for t in range(2)])
    cases = [
        pair(0),
        pair(1),
        (dense, (6, GRAPH)),
        ((6, GRAPH), dense),
        ((1, [(0, 0, 0)]), dense),
    ]
    checked = 0
    for graphs in cases:
        for seed in SEEDS:
            orig_sched = [
                schedule(edges, n, 5, a.SplitStream(seed, "val7", list(range(n))))
                for n, edges in graphs
            ]
            for width in (1, 2, 5):
                r_out: list[list[np.ndarray]] = [[], []]
                f_out: list[list[np.ndarray]] = [[], []]
                for arm, x in ref_windows(graphs, seed, "val7", 5, width):
                    r_out[arm].append(x)
                for arm, y in pair_windows(graphs, seed, "val7", 5, width):
                    f_out[arm].append(y)
                for arm in (0, 1):
                    check(len(r_out[arm]) == len(f_out[arm]), "window count")
                    for x, y in zip(r_out[arm], f_out[arm], strict=True):
                        np.testing.assert_array_equal(x, y)
                    np.testing.assert_array_equal(
                        np.concatenate(f_out[arm]), orig_sched[arm]
                    )
                    checked += int(orig_sched[arm].size // 5)
    print(f"[PASS] GPU.7.1 pair_windows exact parity: {checked} slots", flush=True)
    return checked


def test_parallel_sampler_invariance() -> None:
    graphs = pair(0)
    specs = _make_pair_specs(graphs, 6)
    for width in (2, 3):
        ref_sha = hashlib.sha256()
        streams = [
            ref_windows(graphs, s, d, 10, width) for s, d, _, _ in specs
        ]
        n_win = 2 * ((10 + width - 1) // width)
        for step in range(n_win):
            batch = [next(it) for it in streams]
            arm = batch[0][0]
            check(all(a_i == arm for a_i, _ in batch), "ref arm mismatch")
            full = np.stack([arr for _, arr in batch])
            ref_sha.update(f"{step}:{arm}:{full.shape[1]}:".encode())
            ref_sha.update(full.tobytes())
        expected_sha = ref_sha.hexdigest()
        for workers, prefetch in ((1, 1), (2, 2), (3, 2)):
            with ParallelSampler(workers=workers, prefetch=prefetch) as sampler:
                got_sha, _ = _collect_sampler_hash(sampler, specs, 10, width)
                check(got_sha == expected_sha, f"invariance w={workers} p={prefetch}")
                check(len(sampler.last_worker_stats) == workers, "worker stats count")
            try:
                list(sampler.stream_block(specs, 10, width))
            except RuntimeError as exc:
                check(str(exc) == "Closed ParallelSampler", "closed sampler msg")
            else:
                raise RuntimeError("Closed sampler accepted work")
    print("[PASS] GPU.7.1 ParallelSampler worker-count invariance", flush=True)


def test_resident_fixture_parity() -> None:
    with resident_session() as ws:
        for epochs in (1, 10, 100, 400):
            inputs, expected = fixture(GRAPH, 6, epochs)
            original = digest(inputs)
            e, r, s = inputs
            width = 17 if epochs == 400 else max(1, epochs // 2)
            out, stats = train_resident_single(e, r, s, width=width, workspace=ws)
            check(digest(inputs) == original, "input mutated")
            for actual, target in zip(out, expected, strict=True):
                np.testing.assert_array_equal(
                    actual.view(np.uint64), target.view(np.uint64)
                )
            check(digest(out) == GOLDEN[epochs], f"golden {epochs}")
            exp_win = (epochs + width - 1) // width
            check(
                stats["weight_h2d_transfers"] == 2
                and stats["weight_dtoh_transfers"] == 2
                and stats["loss_dtoh_transfers"] == 1
                and stats["slot_h2d_transfers"] == exp_win,
                f"transfer counts {epochs}",
            )
        # Saturated graph (all c == -1)
        sat_in, sat_exp = fixture(
            [(h, 0, t) for h in range(2) for t in range(2)], 2, 3
        )
        sat_out, _ = train_resident_single(*sat_in, width=2, workspace=ws)
        for actual, target in zip(sat_out, sat_exp, strict=True):
            np.testing.assert_array_equal(
                actual.view(np.uint64), target.view(np.uint64)
            )
        # Zero-norm graph
        z_in, z_exp = fixture(GRAPH, 6, 2, zero=True)
        z_out, _ = train_resident_single(*z_in, width=1, workspace=ws)
        for actual, target in zip(z_out, z_exp, strict=True):
            np.testing.assert_array_equal(
                actual.view(np.uint64), target.view(np.uint64)
            )
        # Reject invalid inputs
        bad_e, bad_r, bad_s = fixture(GRAPH, 6, 1)[0]
        for fn in (
            lambda: train_resident_single(
                bad_e.astype(np.float32), bad_r, bad_s, width=1, workspace=ws
            ),
            lambda: train_resident_single(
                np.where(np.arange(bad_e.size).reshape(bad_e.shape) == 0, np.nan, bad_e),
                bad_r,
                bad_s,
                width=1,
                workspace=ws,
            ),
            lambda: train_resident_single(
                bad_e, bad_r, np.full_like(bad_s, 99), width=1, workspace=ws
            ),
        ):
            try:
                fn()
            except ValueError:
                pass
            else:
                raise RuntimeError("Invalid input accepted")
    try:
        train_resident_single(bad_e, bad_r, bad_s, width=1, workspace=ws)
    except RuntimeError as exc:
        check(str(exc) == "Closed CUDA session", "closed session msg")
    else:
        raise RuntimeError("Closed CUDA session accepted work")
    print("[PASS] GPU.7.2 ResidentSession fixture parity & guards", flush=True)


def test_end_to_end_two_arm_parity() -> None:
    graphs = pair(0)
    count = 6
    epochs = 8
    width = 2
    specs = _make_pair_specs(graphs, count)
    tables: list[tuple[np.ndarray, np.ndarray]] = []
    for n, _ in graphs:
        models = [init(n, *key) for key in KEYS[:count]]
        tables.append(
            (
                np.array([m.entity_embeddings for m in models]),
                np.array([m.relation_embeddings for m in models]),
            )
        )
    # GPU.6 reference
    ref_tables = [(e.copy(), r.copy()) for e, r in tables]
    ref_losses: list[list[np.ndarray]] = [[], []]
    streams = [ref_windows(graphs, s, d, epochs, width) for s, d, _, _ in specs]
    with session() as ws6:
        for _ in range(2 * (epochs // width)):
            batch = [next(it) for it in streams]
            arm = batch[0][0]
            slots = np.stack([x for _, x in batch])
            e, r, v = train(*ref_tables[arm], slots, workspace=ws6)
            ref_tables[arm] = (e, r)
            ref_losses[arm].append(v)
    ref_out = [
        (ref_tables[arm][0], ref_tables[arm][1], np.concatenate(ref_losses[arm], axis=1))
        for arm in (0, 1)
    ]

    # GPU.7.1 + GPU.7.2 overlapped
    edges_per_arm = (len(graphs[0][1]), len(graphs[1][1]))
    with ParallelSampler(workers=3, prefetch=2) as sampler, resident_session() as ws7:
        got_out, stats = ws7.train_overlapped(
            tables,
            sampler.stream_block(specs, epochs, width),
            epochs=epochs,
            width=width,
            edges_per_arm=edges_per_arm,
        )
    for arm in (0, 1):
        for actual, target in zip(got_out[arm], ref_out[arm], strict=True):
            np.testing.assert_array_equal(
                actual.view(np.uint64), target.view(np.uint64)
            )
    check(
        stats["weight_h2d_transfers"] == 4
        and stats["weight_dtoh_transfers"] == 4
        and stats["slot_h2d_transfers"] == 8
        and stats["loss_dtoh_transfers"] == 2,
        "two-arm transfer counts",
    )
    print("[PASS] GPU.7.1+7.2 end-to-end two-arm parity vs GPU.6", flush=True)


def run_unit_tests() -> None:
    test_pair_windows_parity()
    test_parallel_sampler_invariance()
    test_resident_fixture_parity()
    test_end_to_end_two_arm_parity()


def validate_receipt() -> dict[str, Any]:
    reg = RUN / "registration.json"
    check(file_digest(reg) == REGHASH, "registration hash")
    header = json.loads(reg.read_bytes())
    b = header["inputs"]
    for path, h in b["code"].items():
        check(file_digest(ROOT / path) == h, path)

    receipt_path = RUN / (BLOCK + ".json")
    original = json.loads(receipt_path.read_bytes())
    npz_path = RUN / (BLOCK + ".npz")
    check(
        file_digest(npz_path) == original["sha256"]
        and original["config_hash"] == b["config_hash"],
        "registered output",
    )
    seeds = [13, 37, 101]
    ref_final: dict[str, list[str]] = {}
    with np.load(npz_path, allow_pickle=False) as raw:
        meta = json.loads(str(raw["meta"]))
        check(canonical(meta) == header["schedule"][BLOCK], "schedule")
        for job in original["jobs"]:
            label, s = job["label"], job["seed"]
            arr = raw[label]
            ref_final[f"{label}-{s}"] = [
                job["entities"],
                job["relations"],
                hashlib.sha256(arr[seeds.index(s)].tobytes()).hexdigest(),
            ]
    check(len(ref_final) == 42, "ref coverage")

    dev6_cuda_path = HERE / "dev6-cuda.json"
    dev6_numba_path = HERE / "dev6-numba.json"
    dev6_cuda = json.loads(dev6_cuda_path.read_bytes())
    dev6_numba = json.loads(dev6_numba_path.read_bytes())
    ref_loss = {
        k: [row[2] for row in rows] for k, rows in dev6_cuda["trace"].items()
    }
    ref_loss_numba = {
        k: [row[2] for row in rows] for k, rows in dev6_numba["trace"].items()
    }
    check(ref_loss == ref_loss_numba, "dev6 loss cross-check")

    dev7_path = HERE / "dev7-cuda.json"
    d = json.loads(dev7_path.read_bytes())
    for name, h in d["code"].items():
        check(file_digest(HERE / name) == h, name)

    inputs = d["inputs"]
    check(
        inputs["registration"] == file_digest(reg)
        and inputs["plan"] == canonical(meta)
        and inputs["receipt"] == file_digest(receipt_path)
        and inputs["arrays"] == file_digest(npz_path),
        "bindings",
    )
    base = ROOT / "outputs/m1_prod_dryrun_20261210"
    check(
        inputs["manifest"] == file_digest(base / "stage_4_10_to_4_18_manifest.json"),
        "manifest",
    )
    for sid in ("T01", "T02"):
        check(
            file_digest(base / "snapshots" / sid / "snapshot_edges.parquet")
            == inputs["inputs"][sid]["parquet"]
            == b["snapshot_files"][sid],
            sid,
        )
    check(d["config_hash"] == canonical(d["config"]), "config hash")
    check(d["dev6_cuda_sha256"] == file_digest(dev6_cuda_path), "dev6 cuda binding")

    # Part A: GPU.7.1 standalone sampling parity
    g71 = d["gpu71"]
    check(
        g71["w1"]["slots_sha256"] == g71["w3"]["slots_sha256"]
        and g71["w1"]["windows"] == 80
        and g71["w3"]["windows"] == 80
        and len({x["pid"] for x in g71["w3"]["worker_stats"]}) == 3,
        "gpu71 sampling parity",
    )

    # Part B: GPU.7.2 resident overlapped parity across 2 repeats
    g72 = d["gpu72"]
    runs = g72["runs"]
    check(len(runs) == 2, "two repeats")
    check(d["final"] == ref_final, "42/42 ROLE48 final match")
    check(d["loss_trace"] == ref_loss, "1680/1680 GPU.6 loss match")
    check(canonical(d["final"]) == d["final_sha256"], "final sha256")
    check(canonical(d["loss_trace"]) == d["loss_trace_sha256"], "loss sha256")
    for rep, run in enumerate(runs):
        st = run["stats"]
        check(
            run["final_sha256"] == d["final_sha256"]
            and run["loss_trace_sha256"] == d["loss_trace_sha256"]
            and run["wall_s"] > 0
            and st["weight_h2d_transfers"] == 4
            and st["weight_dtoh_transfers"] == 4
            and st["slot_h2d_transfers"] == 80
            and st["loss_dtoh_transfers"] == 2
            and st["capacity"] > 0
            and st["pinned_capacity"] > 0
            and len({x["pid"] for x in run["worker_stats"]}) == 3,
            f"gpu72 run {rep} invariants",
        )
    print(
        f"[PASS] GPU.7 audit: 42/42 ROLE48 final, 1680/1680 loss, "
        f"slots_sha256={g71['w3']['slots_sha256']}",
        flush=True,
    )
    print(
        f"  gpu71 wall_s: w1={g71['w1']['wall_s']:.2f}s, w3={g71['w3']['wall_s']:.2f}s",
        flush=True,
    )
    for rep, run in enumerate(runs):
        st = run["stats"]
        print(
            f"  gpu72 rep={rep}: wall={run['wall_s']:.2f}s init={run['init_s']:.2f}s "
            f"host_wait={st['host_wait_s']:.2f}s gpu_wait={st['gpu_wait_s']:.2f}s "
            f"pack_submit={st['pack_submit_s']:.2f}s final_dtoh={st['final_sync_dtoh_s']:.2f}s "
            f"vram={st['capacity']} pinned={st['pinned_capacity']}",
            flush=True,
        )

    artifacts = {
        p.name: file_digest(p)
        for p in (
            HERE / "dev7-cuda.json",
            HERE / "verify_gpu7.py",
            HERE / "verify_gpu6.py",
            HERE / "verify_gpu5.py",
        )
    }
    maps = inputs["maps"]
    return dict(
        experiment_id="gpu7-T01-degree-A-0",
        protocol_version="v1-draft",
        git=d["git"],
        inputs=dict(
            data_hash=inputs["manifest"],
            snapshot_hash=canonical(inputs["inputs"]),
            entity_map_hash=canonical({s: v[0] for s, v in maps.items()}),
            relation_map_hash=canonical({s: v[1] for s, v in maps.items()}),
            config_hash=d["config_hash"],
            query_hash=canonical([]),
            plan=canonical(meta),
            code=d["code"],
            registration=inputs["registration"],
            receipt=inputs["receipt"],
            arrays=inputs["arrays"],
            dev6_cuda=d["dev6_cuda_sha256"],
        ),
        seed=None,
        training_seeds=seeds,
        environment=dict(
            python=d["python"],
            os=d["os"],
            numpy=d["numpy"],
            cuda="NVRTC 12.9.86",
            driver="621.14",
        ),
        hardware=dict(cpu="Intel Core i5-12450H", ram="16 GB", gpu="RTX 2050"),
        artifacts=dict(hashes=artifacts),
        access=dict(
            actor_or_runner="gpu7.py",
            state="dev",
            timestamp=d["start"],
        ),
        slots_sha256=g71["w3"]["slots_sha256"],
        final_sha256=d["final_sha256"],
        loss_trace_sha256=d["loss_trace_sha256"],
    )


def main() -> None:
    args = sys.argv[1:]
    if args == ["--unit-only"]:
        run_unit_tests()
        return
    if args and args != ["--create"]:
        raise ValueError(f"Unexpected arguments: {args}")
    run_unit_tests()
    manifest = validate_receipt()
    target = HERE / "dev7-manifest.json"
    if args == ["--create"]:
        with target.open("x", encoding="utf8") as f:
            json.dump(manifest, f, indent=2)
    check(json.loads(target.read_bytes()) == manifest, "manifest mismatch")


if __name__ == "__main__":
    main()
