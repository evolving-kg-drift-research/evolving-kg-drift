"""Bit-exact 9-run TransE-L2 loss replay for B1 Dev (T01, T02, T05 x seeds 13/37/101).

Replays the exact 0_base graphs of block 0 (random/A/0) from b1_dev_screen_20261215_v1
for 400 epochs, verifies bit-exact equality (max_abs_diff == 0.0) against the saved B1
NPZ checkpoints, and exports loss_history.json, loss_history.csv, summary.json, and a
3-panel convergence PNG figure.
"""

from __future__ import annotations

import csv
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import b1_contract as c  # noqa: E402
import matplotlib  # noqa: E402
import numpy as np  # noqa: E402
from b1_contract import a, check  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TARGET_KEYS: tuple[c.Key, ...] = (
    ("T01", "random", "A", 0),
    ("T02", "random", "A", 0),
    ("T05", "random", "A", 0),
)
SEED_COLORS = {13: "#0072B2", 37: "#E69F00", 101: "#009E73"}


def replay_worker(
    job: tuple[str, dict[str, Any], int, str],
) -> tuple[str, int, np.ndarray, list[float], float]:
    """Run exact B1 TransE-L2 training and record per-epoch margin-ranking loss."""
    sid, g, seed, domain = job
    t0 = time.monotonic()
    entities = g["entities"]
    rel_names = sorted(g["relations"])
    e2i = {e: i for i, e in enumerate(entities)}
    r2i = {r: i for i, r in enumerate(rel_names)}
    cfg = a.TransEConfig(
        dimension=a.DIM,
        norm=2,
        margin=a.MARGIN,
        seed=seed,
        epochs=a.EPOCHS,
        learning_rate=a.LR,
        batch_size=1,
        normalize_entities=True,
    )
    model = a.TransEModel(e2i, r2i, cfg)
    model.entity_embeddings = [a._id_vector(seed, domain, "entity", e) for e in entities]
    model.relation_embeddings = [
        a._id_vector(seed, domain, "relation", r) for r in rel_names
    ]

    rows = list(range(len(entities)))
    triples = [(e2i[h], r2i[r], e2i[t]) for h, r, t in g["triples"]]
    pos = set(triples)
    rng = a.SplitStream(seed, domain, rows)
    epoch_losses: list[float] = []
    for _ in range(a.EPOCHS):
        loss = model.train_epoch(triples, rng, pos)
        if not math.isfinite(loss):
            raise RuntimeError(f"Non-finite loss in {sid} seed={seed}")
        epoch_losses.append(float(loss))

    e_mat = np.asarray(model.entity_embeddings, dtype=np.float64)
    if not np.isfinite(e_mat).all():
        raise RuntimeError(f"Non-finite embeddings in {sid} seed={seed}")
    elapsed = time.monotonic() - t0
    return sid, seed, e_mat, epoch_losses, elapsed


def plot_convergence(
    runs_by_sid: dict[str, list[dict[str, Any]]],
    out_png: Path,
) -> None:
    """Render a clean 1x3 publication-ready convergence figure."""
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.4), sharey=True)
    epochs_x = np.arange(1, a.EPOCHS + 1)

    for ax, sid in zip(axes, ("T01", "T02", "T05"), strict=True):
        entries = sorted(runs_by_sid[sid], key=lambda r: r["seed"])
        for entry in entries:
            seed = entry["seed"]
            ax.plot(
                epochs_x,
                entry["epoch_losses"],
                label=f"Seed {seed}",
                color=SEED_COLORS[seed],
                linewidth=1.5,
                alpha=0.9,
            )
        ep1_mean = float(np.mean([e["loss_ep1"] for e in entries]))
        ep400_mean = float(np.mean([e["loss_ep400"] for e in entries]))
        nodes = entries[0]["nodes"]
        edges = entries[0]["edges"]
        ax.set_title(f"{sid} ({nodes:,} nodes, {edges:,} edges)", fontsize=11, pad=8)
        ax.set_xlabel("Epoch", fontsize=10)
        ax.set_xlim(1, a.EPOCHS)
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.legend(loc="upper right", frameon=True, fontsize=8.5)
        ax.text(
            0.97,
            0.62,
            f"Mean ep 1: {ep1_mean:.4f}\nMean ep 400: {ep400_mean:.4f}",
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=8.5,
            bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "alpha": 0.85, "edgecolor": "#cccccc"},
        )

    axes[0].set_ylabel("Margin-ranking Loss", fontsize=10)
    fig.suptitle(
        "TransE-L2 Training Loss Convergence (400 Epochs · Bit-Exact Replay of B1 Dev 0_base)",
        fontsize=12.5,
        fontweight="bold",
        y=0.99,
    )
    fig.text(
        0.5,
        0.92,
        "d=64, margin=2.0, lr=0.01, seeds={13, 37, 101} · Verified max_abs_diff = 0.0 vs b1_dev_screen_20261215_v1 NPZ",
        ha="center",
        fontsize=9,
        color="#444444",
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.89))
    fig.savefig(out_png, dpi=200)
    plt.close(fig)


def main() -> None:
    specs, _ = c.inputs()
    b1_dir = a.ROOT / "outputs/b1_dev_screen_20261215_v1"
    out_dir = a.ROOT / "outputs/b1_dev_screen_20261215_v1_evidence/loss_replay_9runs"
    out_dir.mkdir(parents=True, exist_ok=True)

    jobs: list[tuple[str, dict[str, Any], int, str]] = []
    meta_by_sid: dict[str, dict[str, Any]] = {}
    for key in TARGET_KEYS:
        sid = key[0]
        base_g = specs[sid][0]
        dom = c.domain(key, 0)
        meta_by_sid[sid] = {
            "key": list(key),
            "domain": dom,
            "nodes": len(base_g["entities"]),
            "edges": len(base_g["triples"]),
            "npz": c.path_for(key),
        }
        for seed in c.SEEDS:
            jobs.append((sid, base_g, seed, dom))

    with ProcessPoolExecutor(max_workers=len(jobs)) as pool:
        results = list(pool.map(replay_worker, jobs))

    runs: list[dict[str, Any]] = []
    runs_by_sid: dict[str, list[dict[str, Any]]] = {"T01": [], "T02": [], "T05": []}

    for sid, seed, e_mat, epoch_losses, elapsed in results:
        info = meta_by_sid[sid]
        npz_path = b1_dir / info["npz"]
        with np.load(npz_path, allow_pickle=False) as f:
            saved = f["0_base"][c.SEEDS.index(seed)]
        max_abs_diff = float(np.max(np.abs(e_mat - saved)))
        bit_exact = bool(np.array_equal(e_mat, saved))
        check(
            bit_exact and max_abs_diff == 0.0,
            f"Bit-exact mismatch on {sid} seed={seed}: max_abs_diff={max_abs_diff}",
        )
        entry = {
            "snapshot_id": sid,
            "seed": seed,
            "nodes": info["nodes"],
            "edges": info["edges"],
            "domain": info["domain"],
            "source_npz": info["npz"],
            "bit_exact_match_vs_b1_npz": bit_exact,
            "max_abs_diff": max_abs_diff,
            "loss_ep1": round(epoch_losses[0], 6),
            "loss_ep50": round(epoch_losses[49], 6),
            "loss_ep100": round(epoch_losses[99], 6),
            "loss_ep200": round(epoch_losses[199], 6),
            "loss_ep300": round(epoch_losses[299], 6),
            "loss_ep400": round(epoch_losses[399], 6),
            "min_loss": round(min(epoch_losses), 6),
            "elapsed_seconds": round(elapsed, 3),
            "epoch_losses": epoch_losses,
        }
        runs.append(entry)
        runs_by_sid[sid].append(entry)

    commit, dirty = a.get_git_info(a.ROOT)
    hyperparams = {
        "model": "TransE-L2",
        "dimension": a.DIM,
        "margin": a.MARGIN,
        "learning_rate": a.LR,
        "epochs": a.EPOCHS,
        "seeds": list(c.SEEDS),
        "batch_size": 1,
        "normalize_entities": True,
    }

    history_path = out_dir / "loss_history.json"
    history_payload = {
        "source_run": "b1_dev_screen_20261215_v1",
        "git": {"commit": commit, "dirty_state": dirty},
        "hyperparameters": hyperparams,
        "all_bit_exact_vs_b1_npz": all(r["bit_exact_match_vs_b1_npz"] for r in runs),
        "runs": runs,
    }
    history_path.write_text(
        json.dumps(history_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    csv_path = out_dir / "loss_history.csv"
    with csv_path.open("w", encoding="utf-8", newline="\n") as f:
        writer = csv.writer(f)
        writer.writerow(["snapshot_id", "seed", "epoch", "loss"])
        for r in runs:
            for ep_idx, val in enumerate(r["epoch_losses"], start=1):
                writer.writerow([r["snapshot_id"], r["seed"], ep_idx, f"{val:.8f}"])

    png_path = out_dir / "b1_loss_convergence_400ep.png"
    plot_convergence(runs_by_sid, png_path)

    compact_runs = [
        {k: v for k, v in r.items() if k != "epoch_losses"} for r in runs
    ]
    summary_payload = {
        "source_run": "b1_dev_screen_20261215_v1",
        "git": {"commit": commit, "dirty_state": dirty},
        "hyperparameters": hyperparams,
        "all_bit_exact_vs_b1_npz": all(r["bit_exact_match_vs_b1_npz"] for r in runs),
        "runs_count": len(runs),
        "runs": compact_runs,
        "artifacts": {
            "loss_history.json": a.sha256_file(history_path),
            "loss_history.csv": a.sha256_file(csv_path),
            "b1_loss_convergence_400ep.png": a.sha256_file(png_path),
        },
    }
    summary_path = out_dir / "summary.json"
    summary_path.write_text(
        json.dumps(summary_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary_payload, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
