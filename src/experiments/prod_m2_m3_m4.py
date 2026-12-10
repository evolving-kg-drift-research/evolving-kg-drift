"""Unified M2 -> M3 -> M4 Production & Dry-Run Pipeline (AMEND-2026-007).

Dual-loader architecture:
- mode="production" -> kge.adapter.load_snapshots_from_run(repo_root, run_id) (full G1/G2 cert).
- mode="dev_dryrun" -> reads snapshots/Txx_edges.parquet from Stage 4.10-4.18 dry-run output
  and stamps scientific_certification=False in manifest.

Core stages operate strictly on dict[str, SnapshotDataset] + optional fact_versions.parquet:
- M2: Controlled TransE-L2 (seeds 13, 37, 101), 5-fold Cross-Fit Centered Procrustes
  (require_all_folds_valid=True, relative Frobenius residual gap <= 0.65, hold_rel_frob <= 1.50),
  6-pair same-snapshot empirical null with LTO, Primary (Centered) + Sensitivity (Affine, L2,
  Q_n, kNN, matched_n3), symmetrized_pseudo_drift negative control, and positive rewire control.
- M3: Bounded simple directed paths (pcra_score, exact-B fallback) for Arm C +
  rule_based_evidence_auditor (RETAIN/REPLACE/DECAY/ABSTAIN) grounded in fact_version_id.
- M4: Recurring 2-hop QA panel (filtered ranking via n1_panel), Arm A (T01 frozen, OOV=-inf),
  Arm B (Tt retrained), Arm C (bounded paths), strict complete_support_only (closes M4-AUD-001),
  TWFE + WCR-t Webb-6 for H1, H1_falsification (same_snapshot_pseudo_drift, closes M4-AUD-002),
  H2 (Arm B - Arm A on Seen-at-T1), and H3a (Arm C - Arm B).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import yaml

from auditor.semantic_auditor import rule_based_evidence_auditor, validate_audit_record
from drift.crossfit import (
    crossfit_distances,
    degree_bucket,
    entity_scores,
    entity_scores_knn,
    matched_sample_null_median,
    stratified_folds,
    symmetrized_pseudo_drift,
)
from evaluation.n1_panel import (
    cap_per_head,
    eligible_paths,
    path_answers,
    reciprocal_rank_path,
    support_entities,
)
from kge.adapter import load_snapshots_from_run
from kge.contract import SnapshotDataset
from kge.model import TransEConfig, TransEModel
from paths.bounded_paths import extract_bounded_path_features, rerank_arm_c
from statistics.two_way_fixed_effects import fit_two_way_fe, wild_cluster_bootstrap

SEEDS_DEFAULT = (13, 37, 101)
PAIRS_DEFAULT = ((13, 37), (13, 101), (37, 101))


def _clean_json(val: Any) -> Any:
    if isinstance(val, dict):
        return {k: _clean_json(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_clean_json(v) for v in val]
    if isinstance(val, (np.floating, float)):
        f = float(val)
        return None if not math.isfinite(f) else f
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    return val


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "UNKNOWN"


def load_snapshots_for_mode(
    *,
    mode: str,
    repo_root: Path,
    run_id: str | None = None,
    dryrun_dir: Path | None = None,
) -> tuple[dict[str, SnapshotDataset], Path | None, bool]:
    """Dual loader returning (snapshots_by_id, fact_versions_path, scientific_certified)."""
    if mode == "production":
        if not run_id:
            raise ValueError("mode='production' requires --run-id")
        datasets = load_snapshots_from_run(repo_root, run_id, verify_manifest=True)
        fv_path = repo_root / "runs" / run_id / "tables" / "fact_versions.parquet"
        return datasets, (fv_path if fv_path.is_file() else None), True

    if mode == "dev_dryrun":
        if dryrun_dir is None or not (dryrun_dir / "snapshots").is_dir():
            raise FileNotFoundError(f"Dry-run snapshots directory missing: {dryrun_dir}")
        datasets = {}
        for p in sorted((dryrun_dir / "snapshots").glob("T*_edges.parquet")):
            sid = p.name.split("_")[0]
            rows = pq.read_table(p).to_pylist()
            triples = sorted((str(r["subject_id"]), str(r["relation_id"]), str(r["object_id"])) for r in rows)
            datasets[sid] = SnapshotDataset.create(sid, triples)
        if not datasets:
            raise ValueError(f"No T*_edges.parquet found in {dryrun_dir / 'snapshots'}")
        fv_path = dryrun_dir / "fact_versions.parquet"
        return datasets, (fv_path if fv_path.is_file() else None), False

    raise ValueError(f"Unsupported mode: {mode!r}")


def train_transe_snapshot(
    ds: SnapshotDataset,
    *,
    seed: int,
    dimension: int = 64,
    lr: float = 0.01,
    margin: float = 2.0,
    epochs: int = 400,
    triples_override: list[tuple[str, str, str]] | None = None,
) -> tuple[TransEModel, np.ndarray, list[str]]:
    """Train deterministic TransE-L2 on a SnapshotDataset; returns (model, sorted_entity_emb, sorted_entities)."""
    e2i = ds.get_entity_mapping()
    r2i = ds.get_relation_mapping()
    triples = triples_override if triples_override is not None else sorted(
        (t.subject_id, t.relation_id, t.object_id) for t in ds.triples
    )
    idx = [(e2i[h], r2i[r], e2i[t]) for h, r, t in triples if h in e2i and r in r2i and t in e2i]
    cfg = TransEConfig(
        dimension=dimension,
        norm=2,
        margin=margin,
        learning_rate=lr,
        epochs=epochs,
        batch_size=1,
        seed=seed,
        normalize_entities=True,
    )
    model = TransEModel(e2i, r2i, cfg)
    rng = random.Random(seed)
    pos = set(idx)
    for _ in range(epochs):
        model.train_epoch(idx, rng, positive_triples_set=pos)
    ents = sorted(e2i)
    rows = [e2i[e] for e in ents]
    return model, np.asarray(model.entity_embeddings, dtype=np.float64)[rows], ents


def run_m2_backbone_and_drift(
    datasets: dict[str, SnapshotDataset],
    *,
    seeds: tuple[int, ...] = SEEDS_DEFAULT,
    pairs: tuple[tuple[int, int], ...] = PAIRS_DEFAULT,
    dimension: int = 64,
    lr: float = 0.01,
    margin: float = 2.0,
    epochs: int = 400,
    k_folds: int = 5,
    require_all_folds_valid: bool = True,
    max_orthogonality_error: float = 1e-6,
    min_rank_fraction: float = 0.90,
    max_gap: float = 0.65,
    max_relative_holdout_residual: float = 1.50,
    support_minimum: int = 50,
    mad_epsilon: float = 1e-4,
    mad_threshold: float = 1e-12,
    run_positive_control: bool = True,
) -> dict[str, Any]:
    """Run M2: TransE-L2 training + 5-fold Cross-Fit + 6-pair null + Primary/Sensitivity + Controls."""
    sids = sorted(datasets)
    models: dict[tuple[str, int], TransEModel] = {}
    embs: dict[tuple[str, int], np.ndarray] = {}
    ents_by_sid: dict[str, list[str]] = {}

    for sid in sids:
        for s in seeds:
            m, emb, ents = train_transe_snapshot(
                datasets[sid], seed=s, dimension=dimension, lr=lr, margin=margin, epochs=epochs
            )
            models[(sid, s)] = m
            embs[(sid, s)] = emb
            ents_by_sid[sid] = ents

    drift_rows: list[dict[str, Any]] = []
    transition_g3: list[dict[str, Any]] = []
    pos_ctrl_summary: dict[str, Any] = {}

    for i in range(len(sids) - 1):
        a, b = sids[i], sids[i + 1]
        tid = f"{a}->{b}"
        pos_a = {e: idx for idx, e in enumerate(ents_by_sid[a])}
        pos_b = {e: idx for idx, e in enumerate(ents_by_sid[b])}
        ents = sorted(set(pos_a) & set(pos_b))
        idx_a = [pos_a[e] for e in ents]
        idx_b = [pos_b[e] for e in ents]
        deg = Counter([t.subject_id for t in datasets[a].triples] + [t.object_id for t in datasets[a].triples])
        deg_arr = np.array([deg[e] for e in ents], dtype=np.float64)
        buckets = np.array([degree_bucket(deg[e]) for e in ents], dtype=int)
        folds = stratified_folds(ents, buckets.tolist(), f"{tid}", k_folds)

        gate_kw = {
            "max_orthogonality_error": max_orthogonality_error,
            "min_rank_fraction": min_rank_fraction,
            "max_gap": max_gap,
            "max_relative_holdout_residual": max_relative_holdout_residual,
            "require_all_folds_valid": require_all_folds_valid,
        }

        # Primary (centered cosine)
        time_per_seed = []
        time_diags = []
        for s in seeds:
            d_s, dg = crossfit_distances(embs[(a, s)][idx_a], embs[(b, s)][idx_b], folds, k_folds, **gate_kw)
            time_per_seed.append(d_s)
            time_diags.extend(dg)
        delta_time = np.nanmedian(np.stack(time_per_seed), axis=0)

        # Sensitivity: affine cosine & euclidean_l2
        aff_seed = [
            crossfit_distances(
                embs[(a, s)][idx_a], embs[(b, s)][idx_b], folds, k_folds, cosine_estimand="affine", **gate_kw
            )[0]
            for s in seeds
        ]
        l2_seed = [
            crossfit_distances(
                embs[(a, s)][idx_a], embs[(b, s)][idx_b], folds, k_folds, distance_metric="euclidean_l2", **gate_kw
            )[0]
            for s in seeds
        ]
        delta_aff = np.nanmedian(np.stack(aff_seed), axis=0)
        delta_l2 = np.nanmedian(np.stack(l2_seed), axis=0)

        # 6-pair same-snapshot empirical null
        at_a_pairs = [
            crossfit_distances(embs[(a, s1)][idx_a], embs[(a, s2)][idx_a], folds, k_folds, **gate_kw)[0]
            for s1, s2 in pairs
        ]
        at_b_pairs = [
            crossfit_distances(embs[(b, s1)][idx_b], embs[(b, s2)][idx_b], folds, k_folds, **gate_kw)[0]
            for s1, s2 in pairs
        ]
        all_6 = np.stack(at_a_pairs + at_b_pairs, axis=1)  # (n_entities, 6)
        null_med = np.nanmedian(all_6, axis=1)
        null_n3 = matched_sample_null_median(all_6, n_pairs=3)

        scores = entity_scores(delta_time, null_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)
        scores_knn = entity_scores_knn(delta_time, null_med, deg_arr, k_neighbors=min(50, max(5, len(ents) - 1)), eps=mad_epsilon, mad_threshold=mad_threshold)
        scores_n3 = entity_scores(delta_time, null_n3, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)

        # Symmetrized negative control (a <-> b)
        at_a_med = np.nanmedian(np.stack(at_a_pairs), axis=0)
        at_b_med = np.nanmedian(np.stack(at_b_pairs), axis=0)
        sym_neg = symmetrized_pseudo_drift(at_a_med, at_b_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)

        valid_fold_counts = [sum(1 for d in time_diags[k * k_folds : (k + 1) * k_folds] if d.get("valid")) for k in range(len(seeds))]
        hold_frobs = [float(d["hold_rel_frob"]) for d in time_diags if "hold_rel_frob" in d and np.isfinite(d["hold_rel_frob"])]
        gaps = [float(d["gap"]) for d in time_diags if "gap" in d and np.isfinite(d["gap"])]
        avail_mask = np.isfinite(scores["sed_plus"])
        neg_sed = sym_neg["sed_plus_symmetrized"]
        neg_avail = np.isfinite(neg_sed)

        transition_g3.append({
            "transition": tid,
            "persistent_entities": len(ents),
            "valid_folds_per_seed": valid_fold_counts,
            "all_folds_valid": all(v == k_folds for v in valid_fold_counts),
            "hold_rel_frob_median": float(np.median(hold_frobs)) if hold_frobs else None,
            "rel_frob_gap_median": float(np.median(gaps)) if gaps else None,
            "sed_available_entities": int(np.sum(avail_mask)),
            "share_sed_ge_2": float(np.mean(scores["sed_plus"][avail_mask] >= 2.0)) if np.any(avail_mask) else None,
            "sym_neg_ctrl_fpr_ge_2": float(np.mean(neg_sed[neg_avail] >= 2.0)) if np.any(neg_avail) else None,
        })

        for idx_e, eid in enumerate(ents):
            drift_rows.append({
                "transition": tid,
                "entity_id": eid,
                "degree_a": int(deg[eid]),
                "bucket": int(buckets[idx_e]),
                "delta_time": float(delta_time[idx_e]),
                "delta_affine": float(delta_aff[idx_e]),
                "delta_l2": float(delta_l2[idx_e]),
                "null_median": float(null_med[idx_e]),
                "signed_excess": float(scores["signed_excess"][idx_e]),
                "sed_plus": float(scores["sed_plus"][idx_e]),
                "sed_plus_knn": float(scores_knn["sed_plus"][idx_e]),
                "sed_plus_matched_n3": float(scores_n3["sed_plus"][idx_e]),
                "pseudo_drift_sym_excess": float(sym_neg["signed_excess_symmetrized"][idx_e]),
                "pseudo_drift_sym_sed": float(sym_neg["sed_plus_symmetrized"][idx_e]),
                "available": bool(avail_mask[idx_e]),
            })

        # Positive control on the last transition (10% persistent entities rewired at strength 1.0)
        if run_positive_control and i == len(sids) - 2 and len(ents) >= 20:
            ranked_ents = sorted(ents, key=lambda e: hashlib.sha256(f"pos-ctrl|{tid}|{e}".encode()).hexdigest())
            n_inj = max(2, int(round(0.10 * len(ents))))
            injected = set(ranked_ents[:n_inj])
            b_triples = sorted((t.subject_id, t.relation_id, t.object_id) for t in datasets[b].triples)
            rewired_triples = []
            pool = sorted(ents_by_sid[b])
            rng_rw = random.Random(101)
            for h, r, t_ent in b_triples:
                if h in injected:
                    rewired_triples.append((h, r, rng_rw.choice(pool)))
                elif t_ent in injected:
                    rewired_triples.append((rng_rw.choice(pool), r, t_ent))
                else:
                    rewired_triples.append((h, r, t_ent))
            rw_per_seed = []
            for s in seeds:
                _, rw_emb, _ = train_transe_snapshot(
                    datasets[b], seed=s, dimension=dimension, lr=lr, margin=margin, epochs=epochs,
                    triples_override=rewired_triples,
                )
                d_rw, _ = crossfit_distances(embs[(a, s)][idx_a], rw_emb[idx_b], folds, k_folds, **gate_kw)
                rw_per_seed.append(d_rw)
            delta_rw = np.nanmedian(np.stack(rw_per_seed), axis=0)
            sc_rw = entity_scores(delta_rw, null_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)
            inj_mask = np.array([e in injected for e in ents]) & np.isfinite(sc_rw["sed_plus"])
            non_mask = np.array([e not in injected for e in ents]) & np.isfinite(sc_rw["sed_plus"])
            pos_ctrl_summary = {
                "transition": tid,
                "injected_count": int(np.sum(inj_mask)),
                "sensitivity_sed_ge_2": float(np.mean(sc_rw["sed_plus"][inj_mask] >= 2.0)) if np.any(inj_mask) else None,
                "non_injected_fpr_sed_ge_2": float(np.mean(sc_rw["sed_plus"][non_mask] >= 2.0)) if np.any(non_mask) else None,
            }

    return {
        "models": models,
        "drift_df": pd.DataFrame(drift_rows),
        "transition_g3": transition_g3,
        "positive_control": pos_ctrl_summary,
    }


def _score_arm_a_oov_aware(
    model_t1: TransEModel,
    head: str,
    rels: tuple[str, ...],
    gold_tail: str,
    candidates: list[str],
    other_true_tails: set[str],
) -> float:
    """Arm A (frozen T01): OOV gold -> RR=0.0; OOV candidates -> -inf."""
    e2i = model_t1.entity_to_id
    r2i = model_t1.relation_to_id
    if head not in e2i or gold_tail not in e2i or any(r not in r2i for r in rels):
        return 0.0
    ent_mat = np.asarray(model_t1.entity_embeddings, dtype=np.float64)
    rel_mat = np.asarray(model_t1.relation_embeddings, dtype=np.float64)
    q_vec = ent_mat[e2i[head]].copy()
    for r in rels:
        q_vec = q_vec + rel_mat[r2i[r]]
    gold_score = -float(np.linalg.norm(q_vec - ent_mat[e2i[gold_tail]]))
    better = 0
    for cand in candidates:
        if cand == gold_tail or cand in other_true_tails:
            continue
        if cand not in e2i:
            continue  # OOV candidate gets -inf, never beats gold
        sc = -float(np.linalg.norm(q_vec - ent_mat[e2i[cand]]))
        if sc > gold_score:
            better += 1
    return 1.0 / (1 + better)


def _score_arm_c_for_query(
    model_t: TransEModel,
    triples_t: list[tuple[str, str, str]],
    head: str,
    rels: tuple[str, ...],
    gold_tail: str,
    candidates: list[str],
    other_true_tails: set[str],
    path_cache: dict[tuple[str, str], Any] | None = None,
) -> tuple[float, bool]:
    """Arm C: bounded simple path PCRA reranking with mandatory exact-B fallback."""
    e2i = model_t.entity_to_id
    r2i = model_t.relation_to_id
    if head not in e2i or gold_tail not in e2i or any(r not in r2i for r in rels):
        return 0.0, True
    ent_mat = np.asarray(model_t.entity_embeddings, dtype=np.float64)
    rel_mat = np.asarray(model_t.relation_embeddings, dtype=np.float64)
    q_vec = ent_mat[e2i[head]].copy()
    for r in rels:
        q_vec = q_vec + rel_mat[r2i[r]]
    # Vectorized Arm B scoring
    cand_idx = np.array([e2i.get(c, -1) for c in candidates], dtype=np.int64)
    arm_b_arr = np.full(len(candidates), float("-inf"), dtype=np.float64)
    valid_m = cand_idx >= 0
    if np.any(valid_m):
        arm_b_arr[valid_m] = -np.linalg.norm(ent_mat[cand_idx[valid_m]] - q_vec, axis=1)
    top_idx = np.argsort(-arm_b_arr)[:3]
    probe_cands = {candidates[int(i)] for i in top_idx} | {gold_tail}
    path_feats = {}
    for c in probe_cands:
        key = (head, c)
        if path_cache is not None and key in path_cache:
            path_feats[c] = path_cache[key]
        else:
            feat = extract_bounded_path_features(triples_t, head, c, max_hops=3)
            if path_cache is not None:
                path_cache[key] = feat
            path_feats[c] = feat
    res = rerank_arm_c(
        arm_b_arr,
        candidates,
        gold_tail,
        path_feats,
        feature_name="pcra_score",
        others=other_true_tails,
    )
    return float(res["reciprocal_rank"]), bool(res.get("fallback_used", False))


def run_m3_auditor(
    drift_df: pd.DataFrame,
    fact_versions_path: Path | None,
    *,
    sed_threshold: float = 2.0,
) -> dict[str, Any]:
    """Run M3 rule_based_evidence_auditor on entities with SED+ >= sed_threshold."""
    fv_by_entity: dict[str, list[str]] = defaultdict(list)
    if fact_versions_path is not None and fact_versions_path.is_file():
        for row in pq.read_table(fact_versions_path).to_pylist():
            fvid = str(row.get("fact_version_id") or "")
            if not fvid:
                continue
            fv_by_entity[str(row.get("subject_id") or "")].append(fvid)
            fv_by_entity[str(row.get("object_id") or "")].append(fvid)

    high_drift = drift_df[(drift_df["available"]) & (drift_df["sed_plus"] >= sed_threshold)]
    label_counts: Counter[str] = Counter()
    records_validated = 0
    for idx, row in high_drift.head(200).iterrows():
        eid = str(row["entity_id"])
        tid = str(row["transition"])
        ev_ids = fv_by_entity.get(eid, [])[:5]
        item = {
            "audit_id": f"aud_{tid}_{eid}_{idx}",
            "target_id": eid,
            "transition_id": tid,
            "supporting_evidence_ids": ev_ids,
        }
        rec = rule_based_evidence_auditor(item, allowed_evidence_ids=ev_ids)
        validate_audit_record(rec, allowed_evidence_ids=ev_ids)
        label_counts[rec.label] += 1
        records_validated += 1
    return {
        "high_drift_entity_transitions": int(len(high_drift)),
        "audited_and_validated": records_validated,
        "label_distribution": dict(label_counts),
    }


def run_m4_eval_and_stats(
    datasets: dict[str, SnapshotDataset],
    models: dict[tuple[str, int], TransEModel],
    drift_df: pd.DataFrame,
    *,
    seeds: tuple[int, ...] = SEEDS_DEFAULT,
    max_queries_per_head: int = 5,
    wcb_draws: int = 9999,
    wcb_seed: int = 101,
) -> dict[str, Any]:
    """Run M4: Recurring 2-hop QA panel (Arm A/B/C), complete_support_only, TWFE+WCB (H1, H2, H3a, Falsification)."""
    sids = sorted(datasets)
    t1_sid = sids[0]
    seen_at_t1 = sorted(datasets[t1_sid].entities)

    drift_map: dict[tuple[str, str], dict[str, Any]] = {}
    for _, row in drift_df.iterrows():
        drift_map[(str(row["transition"]), str(row["entity_id"]))] = row.to_dict()

    panel_rows: list[dict[str, Any]] = []
    excluded_missing_support = 0
    arm_c_fallback_count = 0
    arm_c_total_evals = 0

    for i in range(len(sids) - 1):
        a, b = sids[i], sids[i + 1]
        tid = f"{a}->{b}"
        triples_b = sorted((t.subject_id, t.relation_id, t.object_id) for t in datasets[b].triples)
        ents_b = sorted(datasets[b].entities)
        all_paths = eligible_paths(triples_b, ents_b, hops=(2,))[2]
        capped = cap_per_head(all_paths, max_queries_per_head, salt=f"m4-{tid}")
        path_cache: dict[tuple[str, str], Any] = {}

        for path in capped:
            h = path[0]
            rels = (path[1], path[3])
            gold = path[-1]
            qid = f"{h}|{rels[0]}|{rels[1]}|{gold}"
            supp = support_entities(path)
            # Enforce complete_support_only (closes M4-AUD-001)
            seds = []
            excesses = []
            pseudos = []
            complete = True
            for se in supp:
                dinfo = drift_map.get((tid, se))
                if dinfo is None or not dinfo.get("available") or not np.isfinite(dinfo.get("sed_plus", np.nan)):
                    complete = False
                    break
                seds.append(float(dinfo["sed_plus"]))
                excesses.append(float(dinfo["signed_excess"]))
                pseudos.append(float(dinfo["pseudo_drift_sym_sed"]))
            if not complete or not seds:
                excluded_missing_support += 1
                continue

            others = path_answers(triples_b, h, rels) - {gold}
            rr_b_seeds = [
                reciprocal_rank_path(
                    np.asarray(models[(b, s)].entity_embeddings, dtype=np.float64),
                    np.asarray(models[(b, s)].relation_embeddings, dtype=np.float64),
                    models[(b, s)].entity_to_id,
                    models[(b, s)].relation_to_id,
                    h,
                    rels,
                    gold,
                    others,
                )
                for s in seeds
            ]
            rr_a_seeds = [
                _score_arm_a_oov_aware(models[(t1_sid, s)], h, rels, gold, seen_at_t1, others)
                for s in seeds
            ]
            rr_c_seeds = []
            for s in seeds:
                rr_c, fb = _score_arm_c_for_query(
                    models[(b, s)], triples_b, h, rels, gold, ents_b, others, path_cache=path_cache
                )
                rr_c_seeds.append(rr_c)
                arm_c_total_evals += 1
                if fb:
                    arm_c_fallback_count += 1

            panel_rows.append({
                "query_id": qid,
                "transition": tid,
                "sed_plus_max": float(max(seds)),
                "sed_plus_median": float(np.median(seds)),
                "signed_excess_median": float(np.median(excesses)),
                "pseudo_drift_sym_sed": float(np.median(pseudos)),
                "rr_arm_a": float(np.median(rr_a_seeds)),
                "rr_arm_b": float(np.median(rr_b_seeds)),
                "rr_arm_c": float(np.median(rr_c_seeds)),
                "gold_in_seen_t1": gold in seen_at_t1 and h in seen_at_t1,
            })

    panel_df = pd.DataFrame(panel_rows)

    def _run_twfe(df: pd.DataFrame, xcol: str, ycol: str = "rr_arm_b") -> dict[str, Any]:
        if df.empty:
            return {"status": "EMPTY_PANEL", "n_obs": 0}
        sub = df.dropna(subset=[xcol, ycol])
        q_counts = sub.groupby("query_id").size()
        sub = sub[sub["query_id"].map(q_counts) >= 2]
        if len(sub) < 10 or sub["transition"].nunique() < 3:
            return {
                "status": "TOO_FEW_OBSERVATIONS_OR_CLUSTERS",
                "n_obs": int(len(sub)),
                "n_clusters": int(sub["transition"].nunique()) if not sub.empty else 0,
            }
        y = sub[ycol].to_numpy(float)
        x = sub[xcol].to_numpy(float)
        q = pd.factorize(sub["query_id"])[0]
        t = pd.factorize(sub["transition"])[0]
        try:
            fit = fit_two_way_fe(y, x, q, t)
            p_wcb = wild_cluster_bootstrap(fit, t, wcb_draws, wcb_seed)
            return {
                "status": "OK",
                "n_obs": int(len(y)),
                "n_queries": int(len(np.unique(q))),
                "n_clusters": int(fit["n_clusters"]),
                "beta": float(fit["beta"][0]),
                "se": float(fit["se"][0]),
                "t_stat": float(fit["t_stat"][0]),
                "p_wcb": float(p_wcb),
            }
        except ValueError as exc:
            return {"status": f"DEGENERATE:{exc}", "n_obs": int(len(y))}

    h1_res = _run_twfe(panel_df, "sed_plus_max", "rr_arm_b")
    h1_falsif = _run_twfe(panel_df, "pseudo_drift_sym_sed", "rr_arm_b")

    if not panel_df.empty:
        seen_df = panel_df[panel_df["gold_in_seen_t1"]]
        h2_res = {
            "seen_t1_obs": int(len(seen_df)),
            "oov_obs": int(len(panel_df) - len(seen_df)),
            "mean_rr_arm_a": float(seen_df["rr_arm_a"].mean()) if not seen_df.empty else None,
            "mean_rr_arm_b": float(seen_df["rr_arm_b"].mean()) if not seen_df.empty else None,
            "mean_delta_b_minus_a": float((seen_df["rr_arm_b"] - seen_df["rr_arm_a"]).mean()) if not seen_df.empty else None,
        }
        h3a_res = {
            "obs": int(len(panel_df)),
            "mean_rr_arm_b": float(panel_df["rr_arm_b"].mean()),
            "mean_rr_arm_c": float(panel_df["rr_arm_c"].mean()),
            "mean_delta_c_minus_b": float((panel_df["rr_arm_c"] - panel_df["rr_arm_b"]).mean()),
            "exact_b_fallback_rate": round(arm_c_fallback_count / arm_c_total_evals, 4) if arm_c_total_evals else 1.0,
        }
    else:
        h2_res = {"seen_t1_obs": 0, "oov_obs": 0}
        h3a_res = {"obs": 0, "exact_b_fallback_rate": 1.0}

    return {
        "panel_df": panel_df,
        "panel_obs": int(len(panel_df)),
        "excluded_missing_support": excluded_missing_support,
        "H1_primary_sed_plus": h1_res,
        "H1_falsification_sym_pseudo_drift": h1_falsif,
        "H2_retrain_vs_frozen_seen_t1": h2_res,
        "H3a_arm_c_vs_arm_b": h3a_res,
    }


def run_prod_m2_m3_m4(
    *,
    mode: str,
    repo_root: Path,
    out_dir: Path,
    config_path: Path = Path("configs/prod_m2_m3_m4_v1.yaml"),
    run_id: str | None = None,
    dryrun_dir: Path | None = None,
    epochs_override: int | None = None,
    wcb_draws_override: int | None = None,
    max_queries_per_head_override: int | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    cfg_hash = hashlib.sha256(config_path.read_bytes()).hexdigest()

    datasets, fv_path, certified = load_snapshots_for_mode(
        mode=mode, repo_root=repo_root, run_id=run_id, dryrun_dir=dryrun_dir
    )
    epochs = epochs_override if epochs_override is not None else int(cfg["backbone"]["main_epochs"])
    wcb_draws = wcb_draws_override if wcb_draws_override is not None else int(cfg["m4_evaluation_and_stats"]["wcb_draws"])

    m2 = run_m2_backbone_and_drift(
        datasets,
        seeds=tuple(cfg["backbone"]["seeds"]),
        dimension=int(cfg["backbone"]["dimension"]),
        lr=float(cfg["backbone"]["learning_rate"]),
        margin=float(cfg["backbone"]["margin"]),
        epochs=epochs,
        k_folds=int(cfg["alignment"]["cross_fit_folds"]),
        require_all_folds_valid=bool(cfg["alignment"]["require_all_folds_valid"]),
        max_orthogonality_error=float(cfg["alignment"]["max_orthogonality_error"]),
        min_rank_fraction=float(cfg["alignment"]["min_rank_fraction"]),
        max_gap=float(cfg["alignment"]["max_gap"]),
        max_relative_holdout_residual=float(cfg["alignment"]["max_relative_holdout_residual"]),
        support_minimum=int(cfg["null_and_drift"]["support_minimum"]),
        mad_epsilon=float(cfg["null_and_drift"]["mad_epsilon"]),
        mad_threshold=float(cfg["null_and_drift"]["mad_threshold"]),
    )
    m2["drift_df"].to_parquet(out_dir / "m2_entity_drift.parquet", index=False)

    m3 = run_m3_auditor(
        m2["drift_df"],
        fv_path,
        sed_threshold=float(cfg["m3_support"]["semantic_auditor"]["sed_threshold"]),
    )

    m4 = run_m4_eval_and_stats(
        datasets,
        m2["models"],
        m2["drift_df"],
        seeds=tuple(cfg["backbone"]["seeds"]),
        max_queries_per_head=(
            max_queries_per_head_override
            if max_queries_per_head_override is not None
            else int(cfg["m4_evaluation_and_stats"]["max_queries_per_head"])
        ),
        wcb_draws=wcb_draws,
        wcb_seed=int(cfg["m4_evaluation_and_stats"]["wcb_seed"]),
    )
    if not m4["panel_df"].empty:
        m4["panel_df"].to_parquet(out_dir / "m4_qa_panel.parquet", index=False)

    manifest = _clean_json({
        "mode": mode,
        "scientific_certification": certified,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": _git_commit(),
        "config_path": str(config_path),
        "config_sha256": cfg_hash,
        "epochs_used": epochs,
        "wcb_draws_used": wcb_draws,
        "snapshots_loaded": sorted(datasets),
        "m2_g3_transitions": m2["transition_g3"],
        "m2_positive_control": m2["positive_control"],
        "m3_semantic_auditor": m3,
        "m4_summary": {k: v for k, v in m4.items() if k != "panel_df"},
    })
    (out_dir / "prod_m2_m3_m4_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest
