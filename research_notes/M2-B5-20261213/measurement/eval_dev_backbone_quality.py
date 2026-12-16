"""Held-out 5-fold CV Link Prediction evaluation for TransE-L2 on Dev T01, T02, T05.

Scope C (AMEND-2026-008): Dev m1_prod_dryrun_20261210 snapshots T01, T02, T05 only.
Evaluates backbone embedding quality (Filtered MRR, Hits@1, Hits@3, Hits@10, 95%
bootstrap CIs, Frequency & Random baselines, and validation MRR learning curves)
with strict zero-leakage and exact parity with ``src/kge/validation.py``.
"""

from __future__ import annotations

import csv
import json
import os
import random
import subprocess
import sys
import time
from collections import defaultdict
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

for _env_var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[_env_var] = "1"

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _p in (str(ROOT / "src"), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import b1_contract  # noqa: E402
from kge.model import TransEConfig, TransEModel  # noqa: E402
from kge.validation import (  # noqa: E402
    Triple,
    _rank,
    _truth_maps,
    bootstrap_ci,
    make_folds,
    random_baseline_mrr,
)
from kg_pipeline.hashing import sha256_file  # noqa: E402

SNAPSHOTS: tuple[str, ...] = ("T01", "T02", "T05")
FOLDS = 5
SALT = "s3-valfold-v1"
DIM = 64
LR = 0.01
MARGIN = 2.0
EPOCHS = 400
PROBE_EPOCHS: tuple[int, ...] = (25, 50, 100, 150, 200, 300, 400)
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261216
MAX_WORKERS = 10
OUT_DIR = (
    ROOT
    / "outputs"
    / "b1_dev_screen_20261215_v1_evidence"
    / "backbone_quality_dev_t01_t02_t05"
)


def filtered_link_metrics(
    entity: np.ndarray,
    relation: np.ndarray,
    e2i: Mapping[str, int],
    r2i: Mapping[str, int],
    held_out: Sequence[Triple],
    all_triples: Sequence[Triple],
) -> dict[str, np.ndarray]:
    """Per held-out triple: mean of tail- and head-prediction filtered RR and Hits@1/3/10."""
    tails, heads = _truth_maps(all_triples, e2i)
    n_held = len(held_out)
    rr = np.zeros(n_held, dtype=float)
    hits1 = np.zeros(n_held, dtype=float)
    hits3 = np.zeros(n_held, dtype=float)
    hits10 = np.zeros(n_held, dtype=float)
    n = entity.shape[0]
    for i, (h, r, t) in enumerate(held_out):
        hi, ri, ti = e2i[h], r2i[r], e2i[t]
        r_vals: list[float] = []
        for target, scores, others in (
            (ti, -np.linalg.norm(entity[hi] + relation[ri] - entity, axis=1), tails[(h, r)]),
            (hi, -np.linalg.norm(entity + relation[ri] - entity[ti], axis=1), heads[(r, t)]),
        ):
            mask = np.zeros(n, dtype=bool)
            mask[list(others - {target})] = True
            r_vals.append(_rank(float(scores[target]), scores, mask))
        rr[i] = sum(1.0 / rv for rv in r_vals) / 2.0
        hits1[i] = sum(1.0 if rv <= 1.0 else 0.0 for rv in r_vals) / 2.0
        hits3[i] = sum(1.0 if rv <= 3.0 else 0.0 for rv in r_vals) / 2.0
        hits10[i] = sum(1.0 if rv <= 10.0 else 0.0 for rv in r_vals) / 2.0
    return {"rr": rr, "hits1": hits1, "hits3": hits3, "hits10": hits10}


def frequency_baseline_metrics(
    e2i: Mapping[str, int],
    train: Sequence[Triple],
    held_out: Sequence[Triple],
    all_triples: Sequence[Triple],
) -> dict[str, np.ndarray]:
    """Filtered RR and Hits@1/3/10 for the relation-conditioned training frequency baseline."""
    n = len(e2i)
    tail_count: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(n, dtype=float))
    head_count: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(n, dtype=float))
    for h, r, t in train:
        tail_count[r][e2i[t]] += 1.0
        head_count[r][e2i[h]] += 1.0
    tails, heads = _truth_maps(all_triples, e2i)
    n_held = len(held_out)
    rr = np.zeros(n_held, dtype=float)
    hits1 = np.zeros(n_held, dtype=float)
    hits3 = np.zeros(n_held, dtype=float)
    hits10 = np.zeros(n_held, dtype=float)
    for i, (h, r, t) in enumerate(held_out):
        r_vals: list[float] = []
        for target, scores, others in (
            (e2i[t], tail_count[r], tails[(h, r)]),
            (e2i[h], head_count[r], heads[(r, t)]),
        ):
            mask = np.zeros(n, dtype=bool)
            mask[list(others - {target})] = True
            r_vals.append(_rank(float(scores[target]), scores, mask))
        rr[i] = sum(1.0 / rv for rv in r_vals) / 2.0
        hits1[i] = sum(1.0 if rv <= 1.0 else 0.0 for rv in r_vals) / 2.0
        hits3[i] = sum(1.0 if rv <= 3.0 else 0.0 for rv in r_vals) / 2.0
        hits10[i] = sum(1.0 if rv <= 10.0 else 0.0 for rv in r_vals) / 2.0
    return {"rr": rr, "hits1": hits1, "hits3": hits3, "hits10": hits10}


def eval_fold_worker(
    task: tuple[
        str,
        int,
        int,
        list[str],
        list[str],
        list[Triple],
        list[Triple],
        tuple[int, ...],
    ],
) -> dict[str, Any]:
    """Train TransE-L2 on one (snapshot, fold, seed) with zero leakage and evaluate held-out."""
    sid, fold_idx, seed, entities, relations, all_triples, held_out, probe_epochs = task
    held_set = set(held_out)
    all_set = set(all_triples)
    if not held_set.issubset(all_set):
        raise ValueError(f"{sid} fold {fold_idx}: held_out is not a subset of all_triples")
    train = [tr for tr in all_triples if tr not in held_set]
    if len(train) + len(held_out) != len(all_triples):
        raise ValueError(f"{sid} fold {fold_idx}: duplicate triples detected in split")

    train_entities = {h for h, _, _ in train} | {t for _, _, t in train}
    train_relations = {r for _, r, _ in train}
    for h, r, t in held_out:
        if h not in train_entities or t not in train_entities or r not in train_relations:
            raise ValueError(f"{sid} fold {fold_idx}: orphaned entity or relation in held_out")

    e2i = {e: i for i, e in enumerate(entities)}
    r2i = {r: i for i, r in enumerate(relations)}
    train_idx = [(e2i[h], r2i[r], e2i[t]) for h, r, t in train]
    pos_train = set(train_idx)

    max_ep = max(probe_epochs)
    probe_set = set(probe_epochs)
    cfg = TransEConfig(
        dimension=DIM,
        norm=2,
        margin=MARGIN,
        learning_rate=LR,
        epochs=max_ep,
        batch_size=1,
        seed=seed,
        normalize_entities=True,
    )
    model = TransEModel(e2i, r2i, cfg)
    rng = random.Random(seed)

    epoch_mrr: dict[int, float] = {}
    final_metrics: dict[str, np.ndarray] | None = None
    last_loss = float("nan")
    for ep in range(1, max_ep + 1):
        last_loss = float(model.train_epoch(train_idx, rng, pos_train))
        if ep in probe_set:
            metrics = filtered_link_metrics(
                np.asarray(model.entity_embeddings, dtype=float),
                np.asarray(model.relation_embeddings, dtype=float),
                e2i,
                r2i,
                held_out,
                all_triples,
            )
            epoch_mrr[ep] = float(metrics["rr"].mean())
            if ep == max_ep:
                final_metrics = metrics

    if final_metrics is None:
        raise RuntimeError(f"{sid} fold {fold_idx} seed {seed}: missing final metrics")

    return {
        "snapshot_id": sid,
        "fold": fold_idx,
        "seed": seed,
        "n_train": len(train),
        "n_held_out": len(held_out),
        "final_loss": last_loss,
        "epoch_mrr": epoch_mrr,
        "rr": final_metrics["rr"].tolist(),
        "hits1": final_metrics["hits1"].tolist(),
        "hits3": final_metrics["hits3"].tolist(),
        "hits10": final_metrics["hits10"].tolist(),
    }


def _git_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        )
        return out.strip()
    except Exception:
        return "UNKNOWN"


def main() -> None:
    t0 = time.perf_counter()
    specs, hashes = b1_contract.inputs()

    tasks: list[
        tuple[str, int, int, list[str], list[str], list[Triple], list[Triple], tuple[int, ...]]
    ] = []
    snap_meta: dict[str, dict[str, Any]] = {}

    for sid in SNAPSHOTS:
        g = specs[sid][0]
        entities: list[str] = list(g["entities"])
        relations: list[str] = list(g["relations"])
        triples: list[Triple] = [tuple(tr) for tr in g["triples"]]
        folds = make_folds(triples, k=FOLDS, snapshot_id=sid, salt=SALT)
        e2i = {e: i for i, e in enumerate(entities)}

        freq_by_fold: dict[int, dict[str, np.ndarray]] = {}
        for f_idx, held_out in enumerate(folds):
            held_set = set(held_out)
            train = [tr for tr in triples if tr not in held_set]
            freq_by_fold[f_idx] = frequency_baseline_metrics(e2i, train, held_out, triples)
            for seed in b1_contract.SEEDS:
                tasks.append(
                    (sid, f_idx, seed, entities, relations, triples, held_out, PROBE_EPOCHS)
                )

        snap_meta[sid] = {
            "entities": entities,
            "relations": relations,
            "triples": triples,
            "folds": folds,
            "freq_by_fold": freq_by_fold,
        }

    print(
        f"[eval_dev_backbone_quality] Running {len(tasks)} jobs "
        f"({len(SNAPSHOTS)} snapshots x {FOLDS} folds x {len(b1_contract.SEEDS)} seeds) "
        f"with {MAX_WORKERS} workers..."
    )
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        for res in pool.map(eval_fold_worker, tasks):
            results.append(res)

    by_key = {(r["snapshot_id"], r["fold"], r["seed"]): r for r in results}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = OUT_DIR / "held_out_scores.csv"

    summary_snaps: dict[str, Any] = {}
    csv_rows: list[dict[str, Any]] = []

    for sid in SNAPSHOTS:
        meta = snap_meta[sid]
        folds: list[list[Triple]] = meta["folds"]
        freq_by_fold = meta["freq_by_fold"]
        n_entities = len(meta["entities"])
        n_triples = len(meta["triples"])
        fold_sizes = [len(f) for f in folds]

        transe_rr_agg: list[float] = []
        transe_h1_agg: list[float] = []
        transe_h3_agg: list[float] = []
        transe_h10_agg: list[float] = []
        freq_rr_all: list[float] = []
        freq_h1_all: list[float] = []
        freq_h3_all: list[float] = []
        freq_h10_all: list[float] = []

        per_seed_rr: dict[int, list[float]] = {s: [] for s in b1_contract.SEEDS}
        # Weighted average across folds by fold size for each (epoch, seed)
        curve_per_seed: dict[int, dict[int, float]] = {
            ep: {} for ep in PROBE_EPOCHS
        }
        total_held = sum(fold_sizes)
        for seed in b1_contract.SEEDS:
            for ep in PROBE_EPOCHS:
                weighted = sum(
                    by_key[(sid, f_idx, seed)]["epoch_mrr"][ep] * len(folds[f_idx])
                    for f_idx in range(FOLDS)
                )
                curve_per_seed[ep][seed] = weighted / total_held

        for f_idx, held_out in enumerate(folds):
            f_freq = freq_by_fold[f_idx]
            seed_runs = [by_key[(sid, f_idx, s)] for s in b1_contract.SEEDS]
            for s, run in zip(b1_contract.SEEDS, seed_runs):
                per_seed_rr[s].extend(run["rr"])
            for i, (h, r, t) in enumerate(held_out):
                rr_s = [run["rr"][i] for run in seed_runs]
                h1_s = [run["hits1"][i] for run in seed_runs]
                h3_s = [run["hits3"][i] for run in seed_runs]
                h10_s = [run["hits10"][i] for run in seed_runs]
                rr_mean = float(np.mean(rr_s))
                h1_mean = float(np.mean(h1_s))
                h3_mean = float(np.mean(h3_s))
                h10_mean = float(np.mean(h10_s))
                transe_rr_agg.append(rr_mean)
                transe_h1_agg.append(h1_mean)
                transe_h3_agg.append(h3_mean)
                transe_h10_agg.append(h10_mean)
                freq_rr_all.append(float(f_freq["rr"][i]))
                freq_h1_all.append(float(f_freq["hits1"][i]))
                freq_h3_all.append(float(f_freq["hits3"][i]))
                freq_h10_all.append(float(f_freq["hits10"][i]))
                csv_rows.append(
                    {
                        "snapshot_id": sid,
                        "fold": f_idx,
                        "head": h,
                        "relation": r,
                        "tail": t,
                        "transe_rr_mean3": f"{rr_mean:.8f}",
                        "transe_rr_s13": f"{rr_s[0]:.8f}",
                        "transe_rr_s37": f"{rr_s[1]:.8f}",
                        "transe_rr_s101": f"{rr_s[2]:.8f}",
                        "transe_hits1_mean3": f"{h1_mean:.8f}",
                        "transe_hits3_mean3": f"{h3_mean:.8f}",
                        "transe_hits10_mean3": f"{h10_mean:.8f}",
                        "freq_rr": f"{float(f_freq['rr'][i]):.8f}",
                        "freq_hits1": f"{float(f_freq['hits1'][i]):.8f}",
                        "freq_hits3": f"{float(f_freq['hits3'][i]):.8f}",
                        "freq_hits10": f"{float(f_freq['hits10'][i]):.8f}",
                    }
                )

        mrr_m, mrr_lo, mrr_hi = bootstrap_ci(transe_rr_agg, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
        h1_m, h1_lo, h1_hi = bootstrap_ci(transe_h1_agg, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
        h3_m, h3_lo, h3_hi = bootstrap_ci(transe_h3_agg, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
        h10_m, h10_lo, h10_hi = bootstrap_ci(transe_h10_agg, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
        fmrr_m, fmrr_lo, fmrr_hi = bootstrap_ci(freq_rr_all, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
        fh1_m, fh1_lo, fh1_hi = bootstrap_ci(freq_h1_all, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
        fh3_m, fh3_lo, fh3_hi = bootstrap_ci(freq_h3_all, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
        fh10_m, fh10_lo, fh10_hi = bootstrap_ci(freq_h10_all, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
        rand_mrr = random_baseline_mrr(n_entities)

        learning_curve = {}
        for ep in PROBE_EPOCHS:
            vals = [curve_per_seed[ep][s] for s in b1_contract.SEEDS]
            learning_curve[str(ep)] = {
                "mean": float(np.mean(vals)),
                "min": float(np.min(vals)),
                "max": float(np.max(vals)),
                "per_seed": {str(s): float(curve_per_seed[ep][s]) for s in b1_contract.SEEDS},
            }

        summary_snaps[sid] = {
            "n_entities": n_entities,
            "n_relations": len(meta["relations"]),
            "n_triples": n_triples,
            "n_held_out": total_held,
            "fold_sizes": fold_sizes,
            "transe_l2": {
                "mrr": {"mean": mrr_m, "ci95_lo": mrr_lo, "ci95_hi": mrr_hi},
                "hits1": {"mean": h1_m, "ci95_lo": h1_lo, "ci95_hi": h1_hi},
                "hits3": {"mean": h3_m, "ci95_lo": h3_lo, "ci95_hi": h3_hi},
                "hits10": {"mean": h10_m, "ci95_lo": h10_lo, "ci95_hi": h10_hi},
                "per_seed_mrr": {
                    str(s): float(np.mean(per_seed_rr[s])) for s in b1_contract.SEEDS
                },
            },
            "frequency_baseline": {
                "mrr": {"mean": fmrr_m, "ci95_lo": fmrr_lo, "ci95_hi": fmrr_hi},
                "hits1": {"mean": fh1_m, "ci95_lo": fh1_lo, "ci95_hi": fh1_hi},
                "hits3": {"mean": fh3_m, "ci95_lo": fh3_lo, "ci95_hi": fh3_hi},
                "hits10": {"mean": fh10_m, "ci95_lo": fh10_lo, "ci95_hi": fh10_hi},
            },
            "random_baseline_mrr": rand_mrr,
            "beats_frequency_ci95": bool(mrr_lo > fmrr_hi),
            "beats_frequency_point": bool(mrr_m > fmrr_m),
            "beats_random_ratio": float(mrr_m / rand_mrr) if rand_mrr > 0 else float("nan"),
            "learning_curve_mrr": learning_curve,
        }

    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(csv_rows)

    elapsed = time.perf_counter() - t0
    summary = {
        "schema_version": "backbone_quality_dev_v1",
        "scope": "dev_dryrun_T01_T02_T05_only",
        "certified": False,
        "note": (
            "Dev backbone Link Prediction quality check only. Does NOT certify G3 "
            "or Production KG."
        ),
        "config": {
            "snapshots": list(SNAPSHOTS),
            "folds": FOLDS,
            "salt": SALT,
            "seeds": list(b1_contract.SEEDS),
            "dimension": DIM,
            "norm": 2,
            "margin": MARGIN,
            "learning_rate": LR,
            "epochs": EPOCHS,
            "probe_epochs": list(PROBE_EPOCHS),
            "bootstrap_draws": BOOTSTRAP_DRAWS,
            "bootstrap_seed": BOOTSTRAP_SEED,
        },
        "provenance": {
            "git_commit": _git_commit(),
            "script": str(Path(__file__).resolve().relative_to(ROOT)).replace("\\", "/"),
            "script_sha256": sha256_file(Path(__file__).resolve()),
            "manifest_sha256": hashes["data_hash"],
            "snapshot_hashes": {sid: hashes[sid] for sid in SNAPSHOTS if sid in hashes},
            "held_out_scores_csv_sha256": sha256_file(csv_path),
            "elapsed_seconds": round(elapsed, 2),
        },
        "snapshots": summary_snaps,
    }

    summary_path = OUT_DIR / "backbone_quality_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[eval_dev_backbone_quality] Done in {elapsed:.1f}s -> {summary_path}")
    for sid in SNAPSHOTS:
        s = summary_snaps[sid]
        tm = s["transe_l2"]["mrr"]
        fm = s["frequency_baseline"]["mrr"]
        print(
            f"  {sid}: N={s['n_held_out']} | TransE MRR={tm['mean']:.4f} "
            f"[{tm['ci95_lo']:.4f}, {tm['ci95_hi']:.4f}] | "
            f"H@1={s['transe_l2']['hits1']['mean']:.4f} "
            f"H@3={s['transe_l2']['hits3']['mean']:.4f} "
            f"H@10={s['transe_l2']['hits10']['mean']:.4f} | "
            f"Freq MRR={fm['mean']:.4f} [{fm['ci95_lo']:.4f}, {fm['ci95_hi']:.4f}] | "
            f"Rand={s['random_baseline_mrr']:.4f} | "
            f"beats_CI95={s['beats_frequency_ci95']}"
        )


if __name__ == "__main__":
    main()
