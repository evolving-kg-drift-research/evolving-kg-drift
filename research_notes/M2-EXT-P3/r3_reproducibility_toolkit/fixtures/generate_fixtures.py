"""Tiny deterministic synthetic fixture generator for testing the R2-R3 toolkit.

Creates full 168-model directory trees with tiny float64 arrays (shape (2, 64), epochs=4)
so the EXACT 168-model verification code path runs in <1 second without real checkpoints or GPU.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

TOOLKIT_DIR = Path(__file__).resolve().parent.parent
if str(TOOLKIT_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLKIT_DIR))

import toolkit_common as tc  # noqa: E402

FIXTURE_EPOCHS = 4
FIXTURE_CODE_HASHES = {
    "research_notes/M2-EXT-P3/phase2/engine_p3.py": "1" * 64,
    "research_notes/M2-EXT-P3/phase2/torch_p3.py": "2" * 64,
}


def make_fixture_run(
    run_dir: Path,
    *,
    created_at_utc: str = "2026-12-24T10:00:00+00:00",
    epochs: int = FIXTURE_EPOCHS,
    base_seed_salt: int = 2026,
    value_offset: float = 0.0,
    workers: int = 1,
    include_interrupted_attempt: bool = False,
    reverse_write_order: bool = False,
    max_blocks_complete: int = 4,
    seconds_val: float = 1.25,
    max_launch_s: float = 0.123,
) -> dict[str, Any]:
    """Create a valid synthetic p3_phase2_v1 run directory in a fresh temp directory."""
    run_dir.mkdir(parents=True, exist_ok=True)
    models_dir = run_dir / "models"
    models_dir.mkdir(exist_ok=True)

    specs = tc.build_expected_specs_minimal(epochs=epochs)
    if reverse_write_order:
        specs_write = list(reversed(specs))
    else:
        specs_write = specs

    # Native parity evidence
    native = {
        "utc": created_at_utc,
        "status": "PASS",
        "seeds": list(tc.EXPECTED_SEEDS),
        "max_abs_diff": [
            {"E": 0.0, "R": 0.0, "loss_history": 0.0, "final_loss": 0.0}
            for _ in tc.EXPECTED_SEEDS
        ],
    }
    native_path = run_dir / "native.json"
    native_path.write_text(json.dumps(native, indent=2) + "\n", encoding="utf-8")
    native_sha = tc.sha256_file(native_path)

    # Registration
    reg = {
        "utc": created_at_utc,
        "mode": "full",
        "epochs": epochs,
        "manifest_sha256": tc.EXPECTED_MANIFEST_SHA256,
        "plan_sha256": tc.EXPECTED_PLAN_SHA256,
        "code_hashes": dict(FIXTURE_CODE_HASHES),
        "execution_backend": tc.EXPECTED_BACKEND,
        "parity_verified": True,
        "native_sha256": native_sha,
        "git_commit": tc.EXPECTED_GIT_COMMIT,
        "run_pin": tc.EXPECTED_RUN_PIN,
        "blocks": list(tc.EXPECTED_BLOCKS),
        "models_total": tc.EXPECTED_TOTAL_MODELS,
        "roles": {
            "roles_sha256": tc.EXPECTED_ROLES_SHA256,
            "labels": ["fit", "cal", "eval"],
            "block_roles": [0] * 8 + [1] * 4 + [2] * 4,
            "counts": dict(tc.EXPECTED_ROLE_COUNTS),
            "outcome_arrays_read": False,
        },
    }
    (run_dir / "registration.json").write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
    (run_dir / "git_preflight.json").write_text(
        json.dumps(
            {
                "utc": created_at_utc,
                "git_commit": tc.EXPECTED_GIT_COMMIT,
                "dirty_state": False,
                "status": [],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    entity_ids = ["e_0", "e_1"]
    receipt_body_hashes: dict[str, str] = {}
    losses_by_model: dict[str, list[float]] = {}
    schedules_by_model: dict[str, str] = {}

    for spec in specs_write:
        mid = spec["model_id"]
        if spec["block_id"] >= max_blocks_complete:
            continue
        rng_seed = int(hashlib.sha256(f"{base_seed_salt}|{mid}".encode("utf-8")).hexdigest()[:8], 16)
        rng = np.random.default_rng(rng_seed)
        e_arr = rng.normal(size=(2, tc.EXPECTED_DIM)).astype(np.float64)
        e_arr = e_arr / np.linalg.norm(e_arr, axis=1, keepdims=True)
        r_arr = rng.normal(size=(2, tc.EXPECTED_DIM)).astype(np.float64)
        l_arr = np.linspace(1.0, 0.5, epochs, dtype=np.float64) + (rng.random(epochs) * 0.01)
        if value_offset != 0.0 and mid == specs[0]["model_id"]:
            e_arr[0, 0] += value_offset
        final_loss = np.asarray(float(l_arr[-1]), dtype=np.float64)
        sch_sha = hashlib.sha256(f"sched|{base_seed_salt}|{mid}".encode("utf-8")).hexdigest()
        schedules_by_model[mid] = sch_sha
        losses_by_model[mid] = l_arr.tolist()

        arrays = {
            "schema_version": np.asarray(tc.EXPECTED_SCHEMA_VERSION),
            "dataset_variant": np.asarray(spec["dataset_variant"]),
            "arm": np.asarray(spec["arm"]),
            "block_id": np.asarray(spec["block_id"], dtype=np.int64),
            "seed": np.asarray(spec["seed"], dtype=np.int64),
            "pair_idx": np.asarray(spec["pair_idx"], dtype=np.int64),
            "seed_pair": np.asarray(spec["seed_pair"], dtype=np.int64),
            "seed_role": np.asarray(spec["seed_role"]),
            "seed_pairs_overlapping": np.asarray(True, dtype=np.bool_),
            "neg_mode": np.asarray(spec["neg_mode"]),
            "graph_json_sha256": np.asarray(spec["graph_json_sha256"]),
            "manifest_sha256": np.asarray(tc.EXPECTED_MANIFEST_SHA256),
            "specs_sha256": np.asarray(tc.EXPECTED_PLAN_SHA256),
            "git_commit": np.asarray(tc.EXPECTED_GIT_COMMIT),
            "created_at_utc": np.asarray(created_at_utc),
            "parity_verified": np.asarray(True, dtype=np.bool_),
            "entity_ids": np.asarray(entity_ids),
            "E": np.ascontiguousarray(e_arr, dtype=np.float64),
            "R": np.ascontiguousarray(r_arr, dtype=np.float64),
            "loss_history": np.ascontiguousarray(l_arr, dtype=np.float64),
            "final_loss": final_loss,
            "init_seed": np.asarray(spec["init_seed"], dtype=np.int64),
            "neg_seed": np.asarray(spec["neg_seed"], dtype=np.int64),
            "batch_seed": np.asarray(spec["batch_seed"], dtype=np.int64),
            "graph_tag": np.asarray(spec["graph_tag"]),
            "graph_variant": np.asarray(spec["graph_variant"]),
            "domain": np.asarray(spec["domain"]),
            "epochs": np.asarray(spec["epochs"], dtype=np.int64),
            "dim": np.asarray(spec["dim"], dtype=np.int64),
        }
        ckpt_path = models_dir / f"{mid}.npz"
        np.savez(ckpt_path, **arrays)
        with np.load(ckpt_path, allow_pickle=False) as z:
            loaded = {k: z[k] for k in z.files}
        body = {
            "schema_version": tc.EXPECTED_SCHEMA_VERSION,
            "model_id": mid,
            "binding_sha256": tc.sha256_json([tc.EXPECTED_RUN_PIN, spec]),
            "dataset_variant": spec["dataset_variant"],
            "arm": spec["arm"],
            "block_id": spec["block_id"],
            "seed": spec["seed"],
            "pair_idx": spec["pair_idx"],
            "seed_pair": list(spec["seed_pair"]),
            "seed_role": spec["seed_role"],
            "seed_pairs_overlapping": True,
            "neg_mode": spec["neg_mode"],
            "graph_json_sha256": spec["graph_json_sha256"],
            "manifest_sha256": tc.EXPECTED_MANIFEST_SHA256,
            "specs_sha256": tc.EXPECTED_PLAN_SHA256,
            "git_commit": tc.EXPECTED_GIT_COMMIT,
            "created_at_utc": created_at_utc,
            "parity_verified": True,
            "entity_ids": entity_ids,
            "final_loss": float(final_loss.item()),
            "spec": spec,
            "checkpoint_file": ckpt_path.name,
            "checkpoint_sha256": tc.sha256_file(ckpt_path),
            "checkpoint_size_bytes": ckpt_path.stat().st_size,
            "payload_sha256": tc.full_payload_sha256(loaded),
            "shapes": {"E": [2, 64], "R": [2, 64], "loss_history": [epochs], "entity_ids": [2]},
            "dtypes": {"E": "float64", "R": "float64", "loss_history": "float64", "final_loss": "float64"},
            "schedule_sha256": sch_sha,
            "execution_backend": tc.EXPECTED_BACKEND,
            "gpu_parity_claimed": True,
            "seconds": seconds_val,
            "max_launch_s": max_launch_s,
            "kernel_max_seconds": max_launch_s,
            "code_hashes": dict(sorted(FIXTURE_CODE_HASHES.items())),
            "finished_utc": created_at_utc,
        }
        rec = dict(body)
        rec["receipt_body_sha256"] = tc.sha256_json(body)
        receipt_body_hashes[mid] = rec["receipt_body_sha256"]
        (models_dir / f"{mid}.receipt.json").write_text(
            json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    # Batches & metrics.jsonl
    metrics_lines: list[str] = []
    for b in range(max_blocks_complete):
        block_specs = [s for s in specs if s["block_id"] == b]
        c_doc = {
            "utc": created_at_utc,
            "status": "COMPLETED",
            "block": b,
            "model_ids": [s["model_id"] for s in block_specs],
            "receipt_sha256": {s["model_id"]: receipt_body_hashes[s["model_id"]] for s in block_specs},
        }
        (run_dir / f"commit_block_{b}.json").write_text(json.dumps(c_doc, indent=2) + "\n", encoding="utf-8")

        for p in range(3):
            for ds in tc.EXPECTED_DATASETS:
                grp = [s for s in block_specs if s["pair_idx"] == p and s["dataset"] == ds]
                mids = [s["model_id"] for s in grp]
                b_doc = {
                    "utc": created_at_utc,
                    "model_ids": mids,
                    "seconds_scope": "shared batch wall time",
                    "stats": {
                        "execution_backend": tc.EXPECTED_BACKEND,
                        "parity_verified": False,  # mirrors torch_p3.py real behavior
                        "max_launch_s": max_launch_s,
                        "workers": workers,
                        "schedules": [schedules_by_model[mid] for mid in mids],
                    },
                }
                (run_dir / f"batch_b{b}_p{p}_{ds}.json").write_text(json.dumps(b_doc, indent=2) + "\n", encoding="utf-8")

                if include_interrupted_attempt and b == 0 and p == 0 and ds == "WN18RR":
                    # Simulate interrupted 2-epoch attempt before successful resumed 4-epoch attempt
                    for ep in range(1, max(2, epochs - 1)):
                        row_l = {mid: losses_by_model[mid][ep - 1] for mid in mids}
                        metrics_lines.append(
                            json.dumps(
                                {
                                    "utc": created_at_utc,
                                    "mode": "full",
                                    "block": b,
                                    "pair_idx": p,
                                    "dataset": ds,
                                    "epoch": ep,
                                    "epochs_total": epochs,
                                    "batch_models": len(mids),
                                    "loss_min": min(row_l.values()),
                                    "loss_mean": float(np.mean(list(row_l.values()))),
                                    "loss_max": max(row_l.values()),
                                    "losses": row_l,
                                    "epoch_s": 0.1,
                                    "cuda_s_cum": 0.05 * ep,
                                    "host_wait_s_cum": 0.04 * ep,
                                    "ram_check_s_cum": 0.01 * ep,
                                    "max_launch_s": max_launch_s,
                                    "workers": workers,
                                    "ram_free_gb": 2.05,
                                    "disk_free_gb": 100.0,
                                    "peak_alloc_mb": 10.0,
                                    "peak_res_mb": 20.0,
                                    "completed_models_total": 0,
                                    "planned_models_total": tc.EXPECTED_TOTAL_MODELS,
                                    "host_probe_respawns": 0,
                                    "resumed": False,
                                },
                                separators=(",", ":"),
                            )
                        )

                for ep in range(1, epochs + 1):
                    row_l = {mid: losses_by_model[mid][ep - 1] for mid in mids}
                    metrics_lines.append(
                        json.dumps(
                            {
                                "utc": created_at_utc,
                                "mode": "full",
                                "block": b,
                                "pair_idx": p,
                                "dataset": ds,
                                "epoch": ep,
                                "epochs_total": epochs,
                                "batch_models": len(mids),
                                "loss_min": min(row_l.values()),
                                "loss_mean": float(np.mean(list(row_l.values()))),
                                "loss_max": max(row_l.values()),
                                "losses": row_l,
                                "epoch_s": 0.1,
                                "cuda_s_cum": 0.05 * ep,
                                "host_wait_s_cum": 0.04 * ep,
                                "ram_check_s_cum": 0.01 * ep,
                                "max_launch_s": max_launch_s,
                                "workers": workers,
                                "ram_free_gb": 4.2,
                                "disk_free_gb": 100.0,
                                "peak_alloc_mb": 10.0,
                                "peak_res_mb": 20.0,
                                "completed_models_total": b * 42,
                                "planned_models_total": tc.EXPECTED_TOTAL_MODELS,
                                "host_probe_respawns": 0,
                                "resumed": bool(include_interrupted_attempt or b > 0),
                            },
                            separators=(",", ":"),
                        )
                    )

    (run_dir / "metrics.jsonl").write_text("\n".join(metrics_lines) + "\n", encoding="utf-8")

    # report.json
    completed_blocks = list(range(max_blocks_complete))
    remaining_blocks = [b for b in tc.EXPECTED_BLOCKS if b not in completed_blocks]
    report = {
        "utc": created_at_utc,
        "status": "FULL_COMPLETED" if not remaining_blocks else "FULL_PARTIAL",
        "mode": "full",
        "epochs": epochs,
        "plan_sha256": tc.EXPECTED_PLAN_SHA256,
        "completed_blocks": completed_blocks,
        "remaining_blocks": remaining_blocks,
        "completed_models": 42 * max_blocks_complete,
        "planned_models": tc.EXPECTED_TOTAL_MODELS,
        "parity_verified": True,
        "run_pin": tc.EXPECTED_RUN_PIN,
    }
    (run_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return {"reg": reg, "specs": specs, "report": report}
