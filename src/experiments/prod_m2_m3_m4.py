"""Unified M2 -> M3 -> M4 Production & Dry-Run Pipeline (AMEND-2026-007).

Dual/Triple-loader architecture:
- mode="production" -> kge.adapter.load_snapshots_from_run(repo_root, run_id).
- mode="production_certified" -> reads M1 dir certified by scripts/certify_m1_production_gates.py
  (verifies status==PASS_READY_FOR_W7_FREEZE, scientific_certified==True, certificate_sha256,
  and all 10 .sha256 parquet sidecars; fails closed with PermissionError on dry-run certs).
- mode="dev_dryrun" -> reads snapshots/Txx_edges.parquet and stamps scientific_certification=False.

Features:
- Parallel trajectory TransE-L2 training via ProcessPoolExecutor (bit-identical to workers=1;
  trains once to max(epoch_checkpoints) and snapshots weights at e.g. E=300, 400, 500).
- H1 primary regressor: sed_plus_median (per configs/protocol_v1.yaml:56).
- Complete Sensitivity matrix: sed_plus_max, signed_excess_median, sed_plus_knn, sed_plus_matched_n3,
  sed_plus_qn (Rousseeuw & Croux Q_n), sed_plus_affine, sed_plus_l2, and H1_LOTO (Leave-One-Transition-Out).
- Paired transition-clustered WCR-t inference for H2 (Seen-at-T1 + secondary Open-World) and H3a (Arm C - Arm B).
- Stratified positive control by degree bucket ([0,2], [3,5], [6+]) and deg >= 3 (S3).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import random
import subprocess
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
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
    merged_groups,
    rouss_qn_scale,
    stratified_folds,
    symmetrized_pseudo_drift,
)
from evaluation.n1_panel import (
    cap_per_head,
    eligible_paths,
    path_answers,
    path_relations,
    reciprocal_rank_path,
    support_entities,
)
from kge.adapter import load_snapshots_from_run
from kge.contract import SnapshotDataset
from kge.model import TransEConfig, TransEModel
from kg_pipeline.canonical_m1_adapter import (
    load_canonical_s418_cutoffs,
    load_canonical_s418_snapshots,
    validate_and_resolve_s412_fact_versions,
)
from kg_pipeline.hashing import sha256_file, sha256_json, utc_now_iso
from paths.bounded_paths import (
    BoundedPathFeature,
    build_directed_adjacency,
    extract_bounded_path_features_from_head,
    extract_bounded_path_features_from_head_adj,
    rerank_arm_c,
)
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
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if isinstance(val, (np.integer, int)):
        return int(val)
    return val


def _git_commit(repo_root: Path | None = None) -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo_root, text=True).strip()
    except Exception:
        return "UNKNOWN"


def _git_dirty_state(repo_root: Path | None = None) -> bool:
    try:
        out = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo_root, text=True).strip()
        return bool(out)
    except Exception:
        return True


def _parse_iso_dt_safe(val: Any) -> datetime | None:
    if not val:
        return None
    s = str(val).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _load_cutoffs_by_snapshot(base_dir: Path | None) -> dict[str, str]:
    """Load snapshot cutoff timestamps from snapshot_boundaries.json or snapshot_manifest.yaml."""
    if base_dir is None or not base_dir.is_dir():
        return {}
    cutoffs: dict[str, str] = {}
    bpath = base_dir / "snapshot_boundaries.json"
    if bpath.is_file():
        try:
            bdata = json.loads(bpath.read_text(encoding="utf-8"))
            for idx, c in enumerate(bdata.get("cutoffs") or [], start=1):
                if c:
                    cutoffs[f"T{idx:02d}"] = str(c)
        except Exception:
            pass
    snaps_dir = base_dir / "snapshots"
    if snaps_dir.is_dir():
        for mpath in sorted(snaps_dir.glob("T*/snapshot_manifest.yaml")):
            try:
                mdata = yaml.safe_load(mpath.read_text(encoding="utf-8")) or {}
                sid = str(mdata.get("snapshot_id") or mpath.parent.name)
                c = mdata.get("cutoff_utc") or mdata.get("cutoff")
                if sid and c:
                    cutoffs[sid] = str(c)
            except Exception:
                pass
    return cutoffs


def _load_snapshots_from_dir(base_dir: Path, *, verify_sha256_sidecars: bool = False) -> dict[str, SnapshotDataset]:
    snaps_dir = base_dir / "snapshots"
    if not snaps_dir.is_dir():
        raise FileNotFoundError(f"Snapshots directory missing: {snaps_dir}")
    datasets: dict[str, SnapshotDataset] = {}
    for p in sorted(snaps_dir.glob("T*_edges.parquet")):
        if verify_sha256_sidecars:
            sidecar = p.with_name(f"{p.name}.sha256")
            if not sidecar.is_file():
                raise PermissionError(f"Missing required .sha256 sidecar for {p.name}")
            expected = sidecar.read_text(encoding="utf-8").strip().split()[0]
            actual = hashlib.sha256(p.read_bytes()).hexdigest()
            if actual != expected:
                raise PermissionError(f"SHA-256 sidecar mismatch for {p.name}: expected={expected} actual={actual}")
        sid = p.name.split("_")[0]
        rows = pq.read_table(p).to_pylist()
        triples = sorted((str(r["subject_id"]), str(r["relation_id"]), str(r["object_id"])) for r in rows)
        datasets[sid] = SnapshotDataset.create(sid, triples)
    if not datasets:
        raise ValueError(f"No T*_edges.parquet found in {snaps_dir}")
    return datasets


def _validate_production_cert(
    cpath: Path,
    *,
    repo_root: Path,
    m1_layout: str,
    allow_descriptive_g2: bool,
) -> tuple[dict[str, Any], bool | str, str, str, str | None]:
    """Fail-closed validation of a production M1 gate certificate.

    Returns (cert, scientific_certification, access_state, cert_status, amendment_id).
    Never maps PASS_WITH_DESCRIPTIVE_G2 to scientific_certification=True.
    """
    if not cpath.is_file():
        raise PermissionError(f"Missing M1 production certificate: {cpath}")
    cert = json.loads(cpath.read_text(encoding="utf-8"))
    semantic = {k: v for k, v in cert.items() if k not in ("evaluated_at_utc", "certificate_sha256")}
    if (
        cert.get("mode") != "production"
        or cert.get("blockers")
        or cert.get("certificate_sha256") != sha256_json(semantic)
    ):
        raise PermissionError(
            f"Fail-closed: certificate at {cpath} failed integrity/mode/blocker check "
            f"(status={cert.get('status')}, mode={cert.get('mode')})"
        )

    status = str(cert.get("status") or "")
    if status == "PASS_READY_FOR_W7_FREEZE" and cert.get("scientific_certified") is True:
        return cert, True, "locked", status, (str(cert["amendment_id"]) if cert.get("amendment_id") else None)

    if status == "PASS_WITH_DESCRIPTIVE_G2":
        if not allow_descriptive_g2:
            raise PermissionError(
                f"Fail-closed: {cpath} is PASS_WITH_DESCRIPTIVE_G2; requires allow_descriptive_g2=True."
            )
        if m1_layout != "canonical_s418" or cert.get("m1_layout") != "canonical_s418":
            raise PermissionError(
                f"Fail-closed: PASS_WITH_DESCRIPTIVE_G2 requires m1_layout='canonical_s418' "
                f"(arg={m1_layout!r}, cert={cert.get('m1_layout')!r})."
            )
        if cert.get("amendment_id") != "AMEND-2026-013":
            raise PermissionError(
                f"Fail-closed: PASS_WITH_DESCRIPTIVE_G2 requires amendment_id='AMEND-2026-013' "
                f"(got={cert.get('amendment_id')!r})."
            )
        if cert.get("g1_status") != "PASS":
            raise PermissionError(f"Fail-closed: PASS_WITH_DESCRIPTIVE_G2 requires g1_status='PASS' (got={cert.get('g1_status')!r}).")
        if cert.get("scientific_certified") is not False:
            raise PermissionError("Fail-closed: PASS_WITH_DESCRIPTIVE_G2 must declare scientific_certified=False.")
        am_path = repo_root / "amendments" / "AMEND-2026-013.yaml"
        if not am_path.is_file():
            raise PermissionError(f"Fail-closed: missing amendment file: {am_path}")
        am_doc = yaml.safe_load(am_path.read_text(encoding="utf-8")) or {}
        if am_doc.get("amendment_id") != "AMEND-2026-013" or am_doc.get("status") != "APPROVED":
            raise PermissionError(
                f"Fail-closed: AMEND-2026-013 is not APPROVED (status={am_doc.get('status')!r})."
            )
        return cert, "DESCRIPTIVE_G2_NO_THRESHOLD", "locked", status, "AMEND-2026-013"

    raise PermissionError(
        f"Fail-closed: certificate at {cpath} is not a valid PRODUCTION PASS certificate "
        f"(status={cert.get('status')}, certified={cert.get('scientific_certified')})"
    )


def load_snapshots_for_mode(
    *,
    mode: str,
    repo_root: Path,
    run_id: str | None = None,
    dryrun_dir: Path | None = None,
    cert_path: Path | None = None,
    m1_layout: str = "legacy",
    allow_descriptive_g2: bool = False,
) -> tuple[dict[str, SnapshotDataset], Path | None, bool]:
    """Triple loader returning (snapshots_by_id, fact_versions_path, scientific_certified)."""
    if m1_layout not in ("legacy", "canonical_s418"):
        raise ValueError(f"Unsupported m1_layout: {m1_layout!r}")

    if mode == "production":
        if not run_id:
            raise ValueError("mode='production' requires --run-id")
        datasets = load_snapshots_from_run(repo_root, run_id, verify_manifest=True)
        fv_path = repo_root / "runs" / run_id / "tables" / "fact_versions.parquet"
        return datasets, (fv_path if fv_path.is_file() else None), True

    if mode == "production_certified":
        if dryrun_dir is None:
            raise ValueError("mode='production_certified' requires --dryrun-dir (M1 production dir)")
        cpath = cert_path or (dryrun_dir / "m1_gate_readiness_production.json")
        _, cert_label, _, _, _ = _validate_production_cert(
            cpath,
            repo_root=repo_root,
            m1_layout=m1_layout,
            allow_descriptive_g2=allow_descriptive_g2,
        )
        if m1_layout == "canonical_s418":
            datasets = load_canonical_s418_snapshots(dryrun_dir, verify_hashes=True)
        else:
            datasets = _load_snapshots_from_dir(dryrun_dir, verify_sha256_sidecars=True)
        fv_path = dryrun_dir / "fact_versions.parquet"
        return datasets, (fv_path if fv_path.is_file() else None), (cert_label is True)

    if mode == "dev_dryrun":
        if dryrun_dir is None:
            raise ValueError("mode='dev_dryrun' requires --dryrun-dir")
        if m1_layout == "canonical_s418":
            datasets = load_canonical_s418_snapshots(dryrun_dir, verify_hashes=False)
        else:
            datasets = _load_snapshots_from_dir(dryrun_dir, verify_sha256_sidecars=False)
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


def _train_trajectory_worker(task: tuple[Any, ...]) -> tuple[str, int, dict[int, tuple[np.ndarray, np.ndarray, dict[str, int], dict[str, int]]]]:
    """Top-level picklable worker: trains once to max(checkpoints) and snapshots weights at each checkpoint."""
    sid, seed, e2i, r2i, triples, dimension, lr, margin, checkpoints = task
    max_ep = max(checkpoints)
    ckpt_set = set(checkpoints)
    idx = [(e2i[h], r2i[r], e2i[t]) for h, r, t in triples if h in e2i and r in r2i and t in e2i]
    cfg = TransEConfig(
        dimension=dimension,
        norm=2,
        margin=margin,
        learning_rate=lr,
        epochs=max_ep,
        batch_size=1,
        seed=seed,
        normalize_entities=True,
    )
    model = TransEModel(e2i, r2i, cfg)
    rng = random.Random(seed)
    pos = set(idx)
    snaps: dict[int, tuple[np.ndarray, np.ndarray, dict[str, int], dict[str, int]]] = {}
    for ep in range(1, max_ep + 1):
        model.train_epoch(idx, rng, positive_triples_set=pos)
        if ep in ckpt_set:
            snaps[ep] = (
                np.asarray(model.entity_embeddings, dtype=np.float64).copy(),
                np.asarray(model.relation_embeddings, dtype=np.float64).copy(),
                dict(e2i),
                dict(r2i),
            )
    return sid, seed, snaps


def _make_model_shell(
    ent_mat: np.ndarray,
    rel_mat: np.ndarray,
    e2i: dict[str, int],
    r2i: dict[str, int],
    *,
    seed: int,
    dimension: int,
    lr: float,
    margin: float,
    epochs: int,
) -> TransEModel:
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
    m = TransEModel(e2i, r2i, cfg)
    m.entity_embeddings = ent_mat.tolist()
    m.relation_embeddings = rel_mat.tolist()
    return m


def _entity_scores_qn(
    delta: np.ndarray,
    null_value: np.ndarray,
    buckets: np.ndarray,
    support: int,
    eps: float,
    mad_threshold: float = 1e-12,
) -> np.ndarray:
    """LTO SED+ using Rousseeuw & Croux (1993) Q_n scale with merged_groups matching entity_scores."""
    n = len(delta)
    avail = np.isfinite(delta) & np.isfinite(null_value)
    counts = {int(b): int(np.sum((buckets == b) & avail)) for b in np.unique(buckets)}
    groups = merged_groups(counts, support)
    sed_qn = np.full(n, np.nan, dtype=np.float64)
    for i in range(n):
        if not avail[i]:
            continue
        group_i = groups[int(buckets[i])]
        members = [j for j in range(n) if avail[j] and groups[int(buckets[j])] == group_i and j != i]
        if len(members) < support:
            continue
        ref = null_value[members]
        med = float(np.median(ref))
        qn = rouss_qn_scale(ref)
        if np.isfinite(qn) and qn >= mad_threshold:
            sed_qn[i] = max(0.0, float(delta[i]) - med) / (qn + eps)
    return sed_qn


def _check_output_dir_clean(out_dir: Path) -> None:
    """Fail closed if target immutable output artifacts already exist in out_dir."""
    if not out_dir.exists():
        return
    fixed = ("m2_entity_drift.parquet", "m4_qa_panel.parquet", "prod_m2_m3_m4_manifest.json")
    existing = [name for name in fixed if (out_dir / name).exists()]
    existing.extend(sorted(p.name for p in out_dir.glob("m4_qa_panel_E*.parquet")))
    if existing:
        raise FileExistsError(
            f"Fail-closed: refusing to overwrite existing output artifacts in {out_dir}: {existing}"
        )


def _resolve_repo_path(repo_root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    candidate = repo_root / path
    return candidate if candidate.exists() else path


def run_m2_backbone_and_drift(
    datasets: dict[str, SnapshotDataset],
    *,
    seeds: tuple[int, ...] = SEEDS_DEFAULT,
    pairs: tuple[tuple[int, int], ...] = PAIRS_DEFAULT,
    dimension: int = 64,
    lr: float = 0.01,
    margin: float = 2.0,
    epochs: int = 400,
    epoch_checkpoints: tuple[int, ...] | None = None,
    workers: int = 1,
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
    pos_ctrl_injected_fraction: float = 0.10,
    pos_ctrl_seed: int = 101,
) -> dict[str, Any]:
    """Run M2 with parallel trajectory TransE-L2 training + full Primary/Sensitivity + stratified Controls."""
    if tuple(seeds) != SEEDS_DEFAULT or tuple(pairs) != PAIRS_DEFAULT or k_folds != 5:
        raise ValueError("M2 design requires 13,37,101, the three registered pairs and five folds")
    if not (0.0 < pos_ctrl_injected_fraction <= 1.0):
        raise ValueError(f"pos_ctrl_injected_fraction must be in (0, 1], got {pos_ctrl_injected_fraction!r}")
    sids = sorted(datasets)
    ckpts = tuple(sorted(set(epoch_checkpoints) | {epochs})) if epoch_checkpoints else (epochs,)

    tasks = []
    for sid in sids:
        ds = datasets[sid]
        e2i, r2i = ds.get_entity_mapping(), ds.get_relation_mapping()
        triples = sorted((t.subject_id, t.relation_id, t.object_id) for t in ds.triples)
        for s in seeds:
            tasks.append((sid, s, e2i, r2i, triples, dimension, lr, margin, ckpts))

    if workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=min(workers, len(tasks))) as pool:
            results = list(pool.map(_train_trajectory_worker, tasks))
    else:
        results = [_train_trajectory_worker(t) for t in tasks]

    models_by_ep: dict[int, dict[tuple[str, int], TransEModel]] = {ep: {} for ep in ckpts}
    embs_by_ep: dict[int, dict[tuple[str, int], np.ndarray]] = {ep: {} for ep in ckpts}
    ents_by_sid: dict[str, list[str]] = {}

    for sid, s, snap_dict in results:
        for ep, (ent_mat, rel_mat, e2i, r2i) in snap_dict.items():
            ents = sorted(e2i)
            ents_by_sid[sid] = ents
            rows = [e2i[e] for e in ents]
            embs_by_ep[ep][(sid, s)] = ent_mat[rows]
            models_by_ep[ep][(sid, s)] = _make_model_shell(
                ent_mat, rel_mat, e2i, r2i, seed=s, dimension=dimension, lr=lr, margin=margin, epochs=ep
            )

    def _measure_epoch(
        ep: int, do_pos_ctrl: bool
    ) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
        embs = embs_by_ep[ep]
        drift_rows: list[dict[str, Any]] = []
        transition_g3: list[dict[str, Any]] = []
        pos_ctrl_summary: dict[str, Any] = {}
        pos_ctrl_by_tid: dict[str, Any] = {}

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
            if require_all_folds_valid and (not ents or len(ents) - np.bincount(folds).max() <= dimension):
                raise ValueError(f"{tid} epoch={ep}: undersized centered fit")

            gate_kw = {
                "max_orthogonality_error": max_orthogonality_error,
                "min_rank_fraction": min_rank_fraction,
                "max_gap": max_gap,
                "max_relative_holdout_residual": max_relative_holdout_residual,
                "require_all_folds_valid": require_all_folds_valid,
            }

            primary: dict[str, list[dict[str, Any]]] = {}

            def checked_distance(
                label: str, left: np.ndarray, right: np.ndarray, **options: str
            ) -> np.ndarray:
                prefix = f"{tid} epoch={ep} {label} {options}"
                if not np.isfinite(left).all() or not np.isfinite(right).all():
                    raise ValueError(f"{prefix}: nonfinite input")
                d, dg = crossfit_distances(left, right, folds, k_folds, **gate_kw, **options)
                if len(dg) != k_folds or {row.get("fold") for row in dg} != set(range(k_folds)):
                    raise ValueError(f"{prefix}: missing or repeated fold")
                failed = [(row["fold"], row.get("reason")) for row in dg if not row.get("valid")]
                if d.shape != (len(ents),) or not np.isfinite(d).all() or failed:
                    if require_all_folds_valid or d.shape != (len(ents),):
                        raise ValueError(f"{prefix}: incomplete alignment {failed} or nonfinite distance")
                    d = d.copy()
                    d[~np.isfinite(d) | np.isin(folds, [k for k, _ in failed])] = np.nan
                if not options and not label.startswith("control"):
                    primary[label] = dg
                return d

            def distances(**options: str) -> np.ndarray:
                time = [checked_distance(f"time/{s}", embs[a, s][idx_a], embs[b, s][idx_b], **options)
                        for s in seeds]
                within = [checked_distance(f"{sid}/{s1}/{s2}", embs[sid, s1][idx], embs[sid, s2][idx], **options)
                          for sid, idx in ((a, idx_a), (b, idx_b)) for s1, s2 in pairs]
                return np.column_stack(time + within)

            # A missing seed must never silently shorten any entity's median.
            primary_distances = distances()
            delta_time = np.median(primary_distances[:, :3], axis=1)
            all_6 = primary_distances[:, 3:]
            null_med = np.median(all_6, axis=1)
            null_n3 = matched_sample_null_median(all_6, n_pairs=3)
            affine = distances(cosine_estimand="affine")
            delta_aff = np.median(affine[:, :3], axis=1)
            null_aff_med = np.median(affine[:, 3:], axis=1)
            l2 = distances(distance_metric="euclidean_l2")
            delta_l2 = np.median(l2[:, :3], axis=1)
            null_l2_med = np.median(l2[:, 3:], axis=1)

            scores = entity_scores(delta_time, null_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)
            scores_aff = entity_scores(delta_aff, null_aff_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)
            scores_l2 = entity_scores(delta_l2, null_l2_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)
            scores_knn = entity_scores_knn(
                delta_time, null_med, deg_arr, k_neighbors=min(50, max(5, len(ents) - 1)), eps=mad_epsilon, mad_threshold=mad_threshold
            )
            scores_n3 = entity_scores(delta_time, null_n3, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)
            sed_qn = _entity_scores_qn(delta_time, null_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)

            at_a_med = np.median(all_6[:, :3], axis=1)
            at_b_med = np.median(all_6[:, 3:], axis=1)
            sym_neg = symmetrized_pseudo_drift(
                at_a_med, at_b_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold
            )

            time_diags = [d for s in seeds for d in primary[f"time/{s}"]]
            counts = {label: sum(bool(d.get("valid")) for d in diag) for label, diag in primary.items()}
            valid_fold_counts = [counts[f"time/{s}"] for s in seeds]
            hold_frobs = [float(d["hold_rel_frob"]) for d in time_diags if "hold_rel_frob" in d and np.isfinite(d["hold_rel_frob"])]
            gaps = [float(d["gap"]) for d in time_diags if "gap" in d and np.isfinite(d["gap"])]
            avail_mask = np.isfinite(scores["sed_plus"])
            neg_sed = sym_neg["sed_plus_symmetrized"]
            neg_avail = np.isfinite(neg_sed)

            transition_g3.append({
                "transition": tid,
                "persistent_entities": len(ents),
                "valid_folds_per_seed": valid_fold_counts,
                "valid_folds_by_comparison": counts,
                "all_folds_valid": len(counts) == 9 and all(v == k_folds for v in counts.values())
                and bool(np.isfinite(primary_distances).all()),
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
                    "sed_plus_affine": float(scores_aff["sed_plus"][idx_e]),
                    "sed_plus_l2": float(scores_l2["sed_plus"][idx_e]),
                    "sed_plus_knn": float(scores_knn["sed_plus"][idx_e]),
                    "sed_plus_matched_n3": float(scores_n3["sed_plus"][idx_e]),
                    "sed_plus_qn": float(sed_qn[idx_e]),
                    "pseudo_drift_sym_excess": float(sym_neg["signed_excess_symmetrized"][idx_e]),
                    "pseudo_drift_sym_sed": float(sym_neg["sed_plus_symmetrized"][idx_e]),
                    "available": bool(avail_mask[idx_e]),
                })

            pos_target_indices = {len(sids) - 2}
            if len(sids) >= 6:
                pos_target_indices.add((len(sids) - 1) // 2)
            if do_pos_ctrl and i in pos_target_indices and len(ents) >= 20:
                ranked_ents = sorted(ents, key=lambda e: hashlib.sha256(f"pos-ctrl|{tid}|{e}".encode()).hexdigest())
                n_inj = max(2, int(round(pos_ctrl_injected_fraction * len(ents))))
                injected = set(ranked_ents[:n_inj])
                b_triples = sorted((t.subject_id, t.relation_id, t.object_id) for t in datasets[b].triples)
                b_triples_set = set(b_triples)
                rewired_triples: list[tuple[str, str, str]] = []
                rewired_set: set[tuple[str, str, str]] = set()
                touched_non_injected: set[str] = set()
                collisions_unrewired = 0
                rewired_edges = 0
                pool = sorted(ents_by_sid[b])
                rng_rw = random.Random(pos_ctrl_seed)
                for h, r, t_ent in b_triples:
                    forbidden = b_triples_set | rewired_set
                    if h in injected:
                        chosen = t_ent
                        rewired = False
                        for _ in range(16):
                            cand = rng_rw.choice(pool)
                            if cand != h and (h, r, cand) not in forbidden:
                                chosen = cand
                                rewired = True
                                break
                        if rewired:
                            rewired_edges += 1
                            if t_ent not in injected:
                                touched_non_injected.add(t_ent)
                            if chosen not in injected:
                                touched_non_injected.add(chosen)
                        else:
                            collisions_unrewired += 1
                        nt = (h, r, chosen)
                    elif t_ent in injected:
                        chosen = h
                        rewired = False
                        for _ in range(16):
                            cand = rng_rw.choice(pool)
                            if cand != t_ent and (cand, r, t_ent) not in forbidden:
                                chosen = cand
                                rewired = True
                                break
                        if rewired:
                            rewired_edges += 1
                            if h not in injected:
                                touched_non_injected.add(h)
                            if chosen not in injected:
                                touched_non_injected.add(chosen)
                        else:
                            collisions_unrewired += 1
                        nt = (chosen, r, t_ent)
                    else:
                        nt = (h, r, t_ent)
                    if nt not in rewired_set:
                        rewired_set.add(nt)
                        rewired_triples.append(nt)
                rw_per_seed = []
                for s in seeds:
                    _, rw_emb, _ = train_transe_snapshot(
                        datasets[b], seed=s, dimension=dimension, lr=lr, margin=margin, epochs=ep,
                        triples_override=rewired_triples,
                    )
                    d_rw = checked_distance(f"control/{s}", embs[(a, s)][idx_a], rw_emb[idx_b])
                    rw_per_seed.append(d_rw)
                delta_rw = np.median(np.stack(rw_per_seed), axis=0)
                sc_rw = entity_scores(delta_rw, null_med, buckets, support_minimum, mad_epsilon, mad_threshold=mad_threshold)
                sed_rw = sc_rw["sed_plus"]
                inj_arr = np.array([e in injected for e in ents])
                touched_arr = np.array([e in touched_non_injected for e in ents])
                fin_arr = np.isfinite(sed_rw)

                def _strat_stats(mask: np.ndarray) -> dict[str, Any]:
                    im = mask & inj_arr & fin_arr
                    nm_clean = mask & (~inj_arr) & (~touched_arr) & fin_arr
                    nm_all = mask & (~inj_arr) & fin_arr
                    return {
                        "injected_count": int(np.sum(im)),
                        "untouched_non_injected_count": int(np.sum(nm_clean)),
                        "sensitivity_sed_ge_2": float(np.mean(sed_rw[im] >= 2.0)) if np.any(im) else None,
                        "non_injected_fpr_sed_ge_2": float(np.mean(sed_rw[nm_clean] >= 2.0)) if np.any(nm_clean) else None,
                        "non_injected_all_fpr_sed_ge_2": float(np.mean(sed_rw[nm_all] >= 2.0)) if np.any(nm_all) else None,
                    }

                pc_entry = {
                    "transition": tid,
                    "injected_fraction": float(pos_ctrl_injected_fraction),
                    "rewire_seed": int(pos_ctrl_seed),
                    "original_edge_count": int(len(b_triples)),
                    "rewired_edge_count": int(len(rewired_triples)),
                    "rewired_edges": int(rewired_edges),
                    "collisions_unrewired": int(collisions_unrewired),
                    "pooled": _strat_stats(np.ones(len(ents), dtype=bool)),
                    "deg_ge_3_S3": _strat_stats(deg_arr >= 3),
                    "by_bucket": {
                        f"bucket_{b_id}": _strat_stats(buckets == b_id) for b_id in (0, 1, 2)
                    },
                }
                pos_ctrl_by_tid[tid] = pc_entry
                if i == len(sids) - 2:
                    pos_ctrl_summary = pc_entry

        return pd.DataFrame(drift_rows), transition_g3, pos_ctrl_summary, pos_ctrl_by_tid

    main_df, main_g3, main_pos, main_pos_by_tid = _measure_epoch(epochs, run_positive_control)
    by_epoch_dfs: dict[int, pd.DataFrame] = {epochs: main_df}
    for ep in ckpts:
        if ep != epochs:
            df_ep, _, _, _ = _measure_epoch(ep, False)
            by_epoch_dfs[ep] = df_ep

    return {
        "models": models_by_ep[epochs],
        "models_by_epoch": models_by_ep,
        "drift_df": main_df,
        "drift_by_epoch": by_epoch_dfs,
        "transition_g3": main_g3,
        "positive_control": main_pos,
        "positive_control_by_transition": main_pos_by_tid,
    }


def _score_model_on_candidates(
    model: TransEModel,
    head: str,
    rels: tuple[str, ...],
    gold_tail: str,
    candidates: list[str],
    other_true_tails: set[str],
    *,
    ent_mat: np.ndarray | None = None,
    rel_mat: np.ndarray | None = None,
) -> float:
    """Exact mid-rank reciprocal rank on an explicit candidate universe with OOV/OOU=0.0 and OOV cands=-inf."""
    if gold_tail not in candidates:
        return 0.0
    e2i = model.entity_to_id
    r2i = model.relation_to_id
    if head not in e2i or gold_tail not in e2i or any(r not in r2i for r in rels):
        return 0.0
    ent_arr = np.asarray(model.entity_embeddings, dtype=np.float64) if ent_mat is None else ent_mat
    rel_arr = np.asarray(model.relation_embeddings, dtype=np.float64) if rel_mat is None else rel_mat
    q_vec = ent_arr[e2i[head]].copy()
    for r in rels:
        q_vec = q_vec + rel_arr[r2i[r]]
    cand_idx = np.array([e2i.get(c, -1) for c in candidates], dtype=np.int64)
    scores = np.full(len(candidates), float("-inf"), dtype=np.float64)
    valid_m = cand_idx >= 0
    if np.any(valid_m):
        scores[valid_m] = -np.linalg.norm(ent_arr[cand_idx[valid_m]] - q_vec, axis=1)
    gold_idx = candidates.index(gold_tail)
    gold_score = float(scores[gold_idx])
    if not np.isfinite(gold_score):
        return 0.0
    other_set = set(other_true_tails) - {gold_tail}
    keep = np.array([c not in other_set for c in candidates], dtype=bool)
    better = int(np.count_nonzero(keep & (scores > gold_score)))
    tied_others = int(np.count_nonzero(keep & (scores == gold_score))) - 1
    rank = 1.0 + better + 0.5 * max(0, tied_others)
    return 1.0 / rank


def _score_arm_a_oov_aware(
    model_t1: TransEModel,
    head: str,
    rels: tuple[str, ...],
    gold_tail: str,
    candidates: list[str],
    other_true_tails: set[str],
    *,
    ent_mat: np.ndarray | None = None,
    rel_mat: np.ndarray | None = None,
) -> float:
    return _score_model_on_candidates(
        model_t1,
        head,
        rels,
        gold_tail,
        candidates,
        other_true_tails,
        ent_mat=ent_mat,
        rel_mat=rel_mat,
    )


def _score_arm_c_for_query(
    model_t: TransEModel,
    triples_t: list[tuple[str, str, str]],
    head: str,
    rels: tuple[str, ...],
    gold_tail: str,
    candidates: list[str],
    other_true_tails: set[str],
    path_cache: dict[tuple[str, str], Any] | None = None,
    *,
    adjacency_bundle: tuple[dict[str, list[tuple[str, str]]], set[tuple[str, str]]] | None = None,
    head_path_cache: dict[str, dict[str, BoundedPathFeature]] | None = None,
    return_scores: bool = False,
    ent_mat: np.ndarray | None = None,
    rel_mat: np.ndarray | None = None,
) -> tuple[float, bool] | tuple[float, bool, np.ndarray]:
    """Leakage-free Arm C scoring via single-source bounded BFS from head (never inspects gold_tail)."""
    del path_cache  # Legacy pair-cache superseded by leakage-free single-source head_path_cache
    e2i = model_t.entity_to_id
    r2i = model_t.relation_to_id
    if head not in e2i or gold_tail not in e2i or any(r not in r2i for r in rels):
        empty_scores = np.full(len(candidates), float("-inf"), dtype=np.float64)
        return (0.0, True, empty_scores) if return_scores else (0.0, True)
    ent_arr = np.asarray(model_t.entity_embeddings, dtype=np.float64) if ent_mat is None else ent_mat
    rel_arr = np.asarray(model_t.relation_embeddings, dtype=np.float64) if rel_mat is None else rel_mat
    q_vec = ent_arr[e2i[head]].copy()
    for r in rels:
        q_vec = q_vec + rel_arr[r2i[r]]
    cand_idx = np.array([e2i.get(c, -1) for c in candidates], dtype=np.int64)
    arm_b_arr = np.full(len(candidates), float("-inf"), dtype=np.float64)
    valid_m = cand_idx >= 0
    if np.any(valid_m):
        arm_b_arr[valid_m] = -np.linalg.norm(ent_arr[cand_idx[valid_m]] - q_vec, axis=1)

    if head_path_cache is not None and head in head_path_cache:
        path_feats = head_path_cache[head]
    else:
        if adjacency_bundle is not None:
            adj, direct_links = adjacency_bundle
            path_feats = extract_bounded_path_features_from_head_adj(adj, direct_links, head, max_hops=3)
        else:
            path_feats = extract_bounded_path_features_from_head(triples_t, head, max_hops=3)
        if head_path_cache is not None:
            head_path_cache[head] = path_feats

    res = rerank_arm_c(
        arm_b_arr,
        candidates,
        gold_tail,
        path_feats,
        feature_name="pcra_score",
        others=other_true_tails,
    )
    if return_scores:
        return float(res["reciprocal_rank"]), bool(res.get("fallback_used", False)), np.asarray(res["scores"], dtype=np.float64)
    return float(res["reciprocal_rank"]), bool(res.get("fallback_used", False))


def _paired_cluster_bootstrap(
    deltas: np.ndarray,
    clusters: np.ndarray,
    draws: int = 999,
    seed: int = 101,
) -> dict[str, Any]:
    """Exact Restricted Webb-6 Wild Cluster Bootstrap-t (WCR-t) for H0: mean(delta) == 0."""
    n = len(deltas)
    if n < 2:
        return {"mean_delta": float(np.mean(deltas)) if n else None, "se_cluster": None, "p_wcb": None}
    mean_d = float(np.mean(deltas))
    uniq = np.unique(clusters)
    g = len(uniq)
    if g < 2:
        return {"mean_delta": mean_d, "se_cluster": None, "p_wcb": None}
    c_sums_raw = np.array([float(np.sum(deltas[clusters == c])) for c in uniq], dtype=np.float64)
    c_counts = np.array([int(np.sum(clusters == c)) for c in uniq], dtype=np.float64)
    c_sums_obs = c_sums_raw - c_counts * mean_d
    se = math.sqrt(max(0.0, (g / (g - 1)) * float(np.sum(c_sums_obs**2))) / (n * n))
    if not math.isfinite(se) or se <= 1e-12:
        return {
            "mean_delta": mean_d,
            "se_cluster": 0.0 if math.isfinite(se) else None,
            "t_stat": None,
            "p_wcb": None,
            "status": "DEGENERATE_SE",
        }
    t_obs = abs(mean_d / se)
    webb = np.array([-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)])
    rng = np.random.default_rng(seed)
    exceed = 0
    valid_draws = 0
    for _ in range(draws):
        w = rng.choice(webb, size=g)
        # Restricted wild bootstrap under H0: mu = 0 multiplies raw cluster sums directly
        b_sums = w * c_sums_raw
        b_mean = float(np.sum(b_sums) / n)
        b_se = math.sqrt(max(0.0, (g / (g - 1)) * float(np.sum((b_sums - c_counts * b_mean) ** 2))) / (n * n))
        if math.isfinite(b_se) and b_se > 1e-12:
            valid_draws += 1
            if abs(b_mean / b_se) >= t_obs:
                exceed += 1
    if valid_draws == 0:
        return {
            "mean_delta": mean_d,
            "se_cluster": se,
            "t_stat": mean_d / se,
            "p_wcb": None,
            "status": "DEGENERATE_BOOTSTRAP_DRAWS",
        }
    p_val = (exceed + 1) / (valid_draws + 1)
    return {"mean_delta": mean_d, "se_cluster": se, "t_stat": mean_d / se, "p_wcb": p_val, "valid_draws": valid_draws}


def run_m3_auditor(
    drift_df: pd.DataFrame,
    fact_versions_path: Path | None,
    *,
    sed_threshold: float = 2.0,
    cutoffs_by_snapshot: dict[str, str] | None = None,
    max_records: int | None = None,
) -> dict[str, Any]:
    """Evidence-constrained M3 semantic auditor with INV-01 cutoff enforcement and RETAIN/REPLACE/DECAY/ABSTAIN routing."""
    fv_by_entity: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if fact_versions_path is not None and fact_versions_path.is_file():
        for row in pq.read_table(fact_versions_path).to_pylist():
            fvid = str(row.get("fact_version_id") or "")
            if not fvid:
                continue
            entry = {
                "fact_version_id": fvid,
                "obs_dt": _parse_iso_dt_safe(row.get("evidence_observed_at")),
                "revision_type": str(row.get("revision_type") or "").upper(),
                "supersedes_version_id": str(row.get("supersedes_version_id") or "").strip(),
                "assertion_status": str(row.get("assertion_status") or "").upper(),
                "valid_to_dt": _parse_iso_dt_safe(row.get("valid_to")),
            }
            subj = str(row.get("subject_id") or "")
            obj = str(row.get("object_id") or "")
            if subj:
                fv_by_entity[subj].append(entry)
            if obj and obj != subj:
                fv_by_entity[obj].append(entry)

    parsed_cutoffs: dict[str, datetime] = {}
    if cutoffs_by_snapshot is not None:
        if not cutoffs_by_snapshot and (not drift_df.empty or fv_by_entity):
            raise ValueError("INV-01 fail-closed: cutoffs_by_snapshot is empty.")
        for snap_id, raw_cutoff in sorted(cutoffs_by_snapshot.items()):
            dt = _parse_iso_dt_safe(raw_cutoff)
            if dt is None:
                raise ValueError(
                    f"INV-01 fail-closed: unparseable cutoff for snapshot {snap_id!r}: {raw_cutoff!r}"
                )
            parsed_cutoffs[str(snap_id)] = dt
        if not drift_df.empty and "transition" in drift_df.columns:
            for tid_val in sorted(str(t) for t in drift_df["transition"].dropna().unique()):
                snap_b = tid_val.split("->")[-1] if "->" in tid_val else tid_val
                if snap_b not in parsed_cutoffs:
                    raise ValueError(
                        f"INV-01 fail-closed: missing cutoff for target snapshot {snap_b!r} (transition={tid_val!r})"
                    )

    high_drift = drift_df[(drift_df["available"]) & (drift_df["sed_plus"] >= sed_threshold)].copy()
    if not high_drift.empty:
        high_drift = high_drift.sort_values(
            by=["sed_plus", "transition", "entity_id"], ascending=[False, True, True]
        )
    if max_records is not None:
        high_drift = high_drift.head(max_records)

    label_counts: Counter[str] = Counter()
    records_validated = 0
    for idx, row in zip(high_drift.index.tolist(), high_drift.to_dict("records")):
        eid = str(row["entity_id"])
        tid = str(row["transition"])
        snap_b = tid.split("->")[-1] if "->" in tid else tid
        cutoff_b_dt = parsed_cutoffs[snap_b] if cutoffs_by_snapshot is not None else None

        replace_ids: list[str] = []
        decay_ids: list[str] = []
        retain_ids: list[str] = []

        for entry in fv_by_entity.get(eid, []):
            if cutoff_b_dt is not None:
                obs_dt = entry["obs_dt"]
                if obs_dt is None or obs_dt > cutoff_b_dt:
                    continue  # Strict INV-01: never leak post-cutoff evidence
            fvid = entry["fact_version_id"]
            rev = entry["revision_type"]
            status = entry["assertion_status"]
            vto = entry["valid_to_dt"]
            is_expired = vto is not None and cutoff_b_dt is not None and vto <= cutoff_b_dt

            if rev == "RETRACT" or status == "NEGATED" or is_expired:
                decay_ids.append(fvid)
            elif rev in ("SUPERSEDE", "REPLACE") or bool(entry["supersedes_version_id"]):
                replace_ids.append(fvid)
            elif status in ("", "ASSERTED"):
                retain_ids.append(fvid)

        allowed_ids = sorted(set(replace_ids + decay_ids + retain_ids))
        item = {
            "audit_id": f"aud_{tid}_{eid}_{idx}",
            "target_id": eid,
            "transition_id": tid,
            "replacement_evidence_ids": sorted(set(replace_ids)),
            "decay_evidence_ids": sorted(set(decay_ids)),
            "supporting_evidence_ids": sorted(set(retain_ids)),
        }
        rec = rule_based_evidence_auditor(item, allowed_evidence_ids=allowed_ids)
        validate_audit_record(rec, allowed_evidence_ids=allowed_ids)
        label_counts[rec.label] += 1
        records_validated += 1

    return {
        "high_drift_entity_transitions": int(len(drift_df[(drift_df["available"]) & (drift_df["sed_plus"] >= sed_threshold)])),
        "audited_and_validated": records_validated,
        "inv01_cutoff_enforced": bool(parsed_cutoffs),
        "label_distribution": dict(label_counts),
    }


def run_m4_eval_and_stats(
    datasets: dict[str, SnapshotDataset],
    models: dict[tuple[str, int], TransEModel],
    drift_df: pd.DataFrame,
    *,
    seeds: tuple[int, ...] = SEEDS_DEFAULT,
    max_queries_per_head: int = 5,
    hops: tuple[int, ...] = (2, 3),
    panel_salt: str = "prod-m4-v1",
    wcb_draws: int = 9999,
    wcb_seed: int = 101,
) -> dict[str, Any]:
    """Run M4 with H1 primary=sed_plus_median, full Sensitivity + MDE80 + LOTO, paired WCR-t H2 & H3a."""
    sids = sorted(datasets)
    t1_sid = sids[0]
    seen_at_t1 = sorted(datasets[t1_sid].entities)
    seen_at_t1_set = set(seen_at_t1)

    drift_map: dict[tuple[str, str], dict[str, Any]] = {
        (str(rec["transition"]), str(rec["entity_id"])): rec
        for rec in drift_df.to_dict("records")
    }
    model_arrays: dict[tuple[str, int], tuple[np.ndarray, np.ndarray]] = {
        key: (
            np.asarray(mdl.entity_embeddings, dtype=np.float64),
            np.asarray(mdl.relation_embeddings, dtype=np.float64),
        )
        for key, mdl in models.items()
    }

    panel_rows: list[dict[str, Any]] = []
    excluded_missing_support = 0
    arm_c_fallback_count = 0
    arm_c_total_evals = 0

    for i in range(len(sids) - 1):
        a, b = sids[i], sids[i + 1]
        tid = f"{a}->{b}"
        triples_a = sorted((t.subject_id, t.relation_id, t.object_id) for t in datasets[a].triples)
        triples_b = sorted((t.subject_id, t.relation_id, t.object_id) for t in datasets[b].triples)
        ents_a = sorted(datasets[a].entities)
        ents_b = sorted(datasets[b].entities)
        ents_b_set = set(ents_b)
        cand_seen_t1 = sorted(ents_b_set & seen_at_t1_set)
        cand_seen_t1_set = set(cand_seen_t1)

        deg_a: Counter[str] = Counter()
        for h_t, _, t_t in triples_a:
            deg_a[h_t] += 1
            deg_a[t_t] += 1
        deg_b: Counter[str] = Counter()
        for h_t, _, t_t in triples_b:
            deg_b[h_t] += 1
            deg_b[t_t] += 1

        by_hop = eligible_paths(triples_a, ents_a, hops=hops)
        capped: list[tuple[str, ...]] = []
        for hop in hops:
            capped.extend(cap_per_head(by_hop.get(hop, []), max_queries_per_head, salt=panel_salt))

        adj_b = build_directed_adjacency(triples_b)
        head_path_cache: dict[str, dict[str, BoundedPathFeature]] = {}

        for path in capped:
            h = path[0]
            rels = path_relations(path)
            gold = path[-1]
            if h not in ents_b_set or gold not in ents_b_set:
                continue
            qid = "|".join(path)
            supp = support_entities(path)
            seds, excesses, pseudos = [], [], []
            knns, n3s, qns, affs, l2s = [], [], [], [], []
            complete = True
            for se in supp:
                dinfo = drift_map.get((tid, se))
                if dinfo is None or not dinfo.get("available") or not np.isfinite(dinfo.get("sed_plus", np.nan)):
                    complete = False
                    break
                seds.append(float(dinfo["sed_plus"]))
                excesses.append(float(dinfo["signed_excess"]))
                pseudos.append(float(dinfo["pseudo_drift_sym_sed"]))
                knns.append(float(dinfo.get("sed_plus_knn", np.nan)))
                n3s.append(float(dinfo.get("sed_plus_matched_n3", np.nan)))
                qns.append(float(dinfo.get("sed_plus_qn", np.nan)))
                affs.append(float(dinfo.get("sed_plus_affine", np.nan)))
                l2s.append(float(dinfo.get("sed_plus_l2", np.nan)))
            if not complete or not seds:
                excluded_missing_support += 1
                continue

            others = path_answers(triples_b, h, rels) - {gold}
            others_seen = others & cand_seen_t1_set

            # Open-World (ents_b): Arm B and Arm A on identical ents_b universe
            rr_b_open_seeds = [
                reciprocal_rank_path(
                    model_arrays[(b, s)][0],
                    model_arrays[(b, s)][1],
                    models[(b, s)].entity_to_id,
                    models[(b, s)].relation_to_id,
                    h,
                    rels,
                    gold,
                    others,
                )
                for s in seeds
            ]
            rr_a_open_seeds = [
                _score_arm_a_oov_aware(
                    models[(t1_sid, s)],
                    h,
                    rels,
                    gold,
                    ents_b,
                    others,
                    ent_mat=model_arrays[(t1_sid, s)][0],
                    rel_mat=model_arrays[(t1_sid, s)][1],
                )
                for s in seeds
            ]

            # Primary H2 Seen-at-T1: BOTH Arm A and Arm B ranked on identical cand_seen_t1 = E(T_b) ∩ E(T_1)
            rr_a_seen_seeds = [
                _score_model_on_candidates(
                    models[(t1_sid, s)],
                    h,
                    rels,
                    gold,
                    cand_seen_t1,
                    others_seen,
                    ent_mat=model_arrays[(t1_sid, s)][0],
                    rel_mat=model_arrays[(t1_sid, s)][1],
                )
                for s in seeds
            ]
            rr_b_seen_seeds = [
                _score_model_on_candidates(
                    models[(b, s)],
                    h,
                    rels,
                    gold,
                    cand_seen_t1,
                    others_seen,
                    ent_mat=model_arrays[(b, s)][0],
                    rel_mat=model_arrays[(b, s)][1],
                )
                for s in seeds
            ]

            # Leakage-free Arm C on ents_b
            rr_c_seeds = []
            for s in seeds:
                rr_c, fb = _score_arm_c_for_query(
                    models[(b, s)],
                    triples_b,
                    h,
                    rels,
                    gold,
                    ents_b,
                    others,
                    adjacency_bundle=adj_b,
                    head_path_cache=head_path_cache,
                    ent_mat=model_arrays[(b, s)][0],
                    rel_mat=model_arrays[(b, s)][1],
                )
                rr_c_seeds.append(rr_c)
                arm_c_total_evals += 1
                if fb:
                    arm_c_fallback_count += 1

            def _safe_med(vals: list[float]) -> float:
                arr = np.asarray(vals, dtype=np.float64)
                return float(np.nanmedian(arr)) if np.any(np.isfinite(arr)) else float("nan")

            rr_a_open_med = float(np.median(rr_a_open_seeds))
            rr_b_open_med = float(np.median(rr_b_open_seeds))
            panel_rows.append({
                "query_id": qid,
                "transition": tid,
                "hop": int(len(rels)),
                "sed_plus_median": float(np.median(seds)),
                "sed_plus_mean": float(np.mean(seds)),
                "sed_plus_max": float(max(seds)),
                "signed_excess_median": float(np.median(excesses)),
                "pseudo_drift_sym_sed": float(np.median(pseudos)),
                "sed_plus_knn_median": _safe_med(knns),
                "sed_plus_matched_n3_median": _safe_med(n3s),
                "sed_plus_qn_median": _safe_med(qns),
                "sed_plus_affine_median": _safe_med(affs),
                "sed_plus_l2_median": _safe_med(l2s),
                "control_log_degree": float(np.mean([math.log1p(deg_b[e]) for e in supp])),
                "min_support_deg_a": int(min(deg_a[e] for e in supp)),
                "rr_arm_a": rr_a_open_med,
                "rr_arm_a_seen_t1": float(np.median(rr_a_seen_seeds)),
                "rr_arm_b_seen_t1": float(np.median(rr_b_seen_seeds)),
                "rr_arm_a_open": rr_a_open_med,
                "rr_arm_b_open": rr_b_open_med,
                "rr_arm_b": rr_b_open_med,
                "rr_arm_c": float(np.median(rr_c_seeds)),
                "gold_in_seen_t1": gold in cand_seen_t1_set and h in cand_seen_t1_set,
            })

    panel_df = pd.DataFrame(panel_rows)

    def _run_twfe(
        df: pd.DataFrame,
        xcol: str,
        ycol: str = "rr_arm_b",
        control_cols: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        req_cols = [xcol, ycol, *control_cols]
        if df.empty or any(c not in df.columns for c in req_cols):
            return {"status": "EMPTY_PANEL", "n_obs": 0}
        sub = df.dropna(subset=req_cols)
        q_counts = sub.groupby("query_id").size()
        sub = sub[sub["query_id"].map(q_counts) >= 2]
        if len(sub) < 10 or sub["transition"].nunique() < 3:
            return {
                "status": "TOO_FEW_OBSERVATIONS_OR_CLUSTERS",
                "n_obs": int(len(sub)),
                "n_clusters": int(sub["transition"].nunique()) if not sub.empty else 0,
            }
        y = sub[ycol].to_numpy(float)
        if control_cols:
            x = np.column_stack([sub[xcol].to_numpy(float), *[sub[c].to_numpy(float) for c in control_cols]])
        else:
            x = sub[xcol].to_numpy(float)
        q = pd.factorize(sub["query_id"])[0]
        t = pd.factorize(sub["transition"])[0]
        try:
            fit = fit_two_way_fe(y, x, q, t)
            p_wcb = wild_cluster_bootstrap(fit, t, wcb_draws, wcb_seed)
            se0 = float(fit["se"][0])
            return {
                "status": "OK",
                "n_obs": int(len(y)),
                "n_queries": int(len(np.unique(q))),
                "n_clusters": int(fit["n_clusters"]),
                "beta": float(fit["beta"][0]),
                "se": se0,
                "mde80": float(2.8 * se0),
                "t_stat": float(fit["t_stat"][0]),
                "p_wcb": float(p_wcb),
            }
        except ValueError as exc:
            return {"status": f"DEGENERATE:{exc}", "n_obs": int(len(y))}

    # Primary H1 strictly uses sed_plus_median per configs/protocol_v1.yaml:56
    h1_res = _run_twfe(panel_df, "sed_plus_median", "rr_arm_b")
    h1_falsif = _run_twfe(panel_df, "pseudo_drift_sym_sed", "rr_arm_b")

    h1_sens = {
        col: _run_twfe(panel_df, col, "rr_arm_b")
        for col in (
            "sed_plus_mean",
            "sed_plus_max",
            "signed_excess_median",
            "sed_plus_knn_median",
            "sed_plus_matched_n3_median",
            "sed_plus_qn_median",
            "sed_plus_affine_median",
            "sed_plus_l2_median",
        )
    }
    if not panel_df.empty:
        h1_sens["control_log_degree"] = _run_twfe(
            panel_df, "sed_plus_median", "rr_arm_b", control_cols=("control_log_degree",)
        )
        h1_sens["deg_ge_3_S3"] = _run_twfe(
            panel_df[panel_df["min_support_deg_a"] >= 3], "sed_plus_median", "rr_arm_b"
        )
        h1_sens["hop2_only"] = _run_twfe(panel_df[panel_df["hop"] == 2], "sed_plus_median", "rr_arm_b")
        h1_sens["hop3_only"] = _run_twfe(panel_df[panel_df["hop"] == 3], "sed_plus_median", "rr_arm_b")
        h1_sens["seen_t1_outcome"] = _run_twfe(
            panel_df[panel_df["gold_in_seen_t1"]], "sed_plus_median", "rr_arm_b_seen_t1"
        )

    # LOTO (Leave-One-Transition-Out)
    loto_results: dict[str, Any] = {}
    if not panel_df.empty:
        for tid in sorted(panel_df["transition"].unique()):
            loto_results[f"drop_{tid}"] = _run_twfe(panel_df[panel_df["transition"] != tid], "sed_plus_median", "rr_arm_b")

    if not panel_df.empty:
        seen_df = panel_df[panel_df["gold_in_seen_t1"]]
        h2_seen_test = (
            _paired_cluster_bootstrap(
                (seen_df["rr_arm_b_seen_t1"] - seen_df["rr_arm_a_seen_t1"]).to_numpy(float),
                pd.factorize(seen_df["transition"])[0],
                draws=wcb_draws,
                seed=wcb_seed,
            )
            if not seen_df.empty
            else {}
        )
        h2_open_test = _paired_cluster_bootstrap(
            (panel_df["rr_arm_b"] - panel_df["rr_arm_a_open"]).to_numpy(float),
            pd.factorize(panel_df["transition"])[0],
            draws=wcb_draws,
            seed=wcb_seed,
        )
        h3a_test = _paired_cluster_bootstrap(
            (panel_df["rr_arm_c"] - panel_df["rr_arm_b"]).to_numpy(float),
            pd.factorize(panel_df["transition"])[0],
            draws=wcb_draws,
            seed=wcb_seed,
        )
        h2_res = {
            "seen_t1_obs": int(len(seen_df)),
            "oov_obs": int(len(panel_df) - len(seen_df)),
            "candidate_universe": "E(T_b) ∩ E(T_1)",
            "mean_rr_arm_a": float(seen_df["rr_arm_a_seen_t1"].mean()) if not seen_df.empty else None,
            "mean_rr_arm_b": float(seen_df["rr_arm_b_seen_t1"].mean()) if not seen_df.empty else None,
            "mean_delta_b_minus_a": (
                float((seen_df["rr_arm_b_seen_t1"] - seen_df["rr_arm_a_seen_t1"]).mean()) if not seen_df.empty else None
            ),
            **h2_seen_test,
        }
        h2_open = {
            "obs": int(len(panel_df)),
            "candidate_universe": "E(T_b)",
            "mean_rr_arm_a": float(panel_df["rr_arm_a_open"].mean()),
            "mean_rr_arm_b": float(panel_df["rr_arm_b"].mean()),
            **h2_open_test,
        }
        h3a_res = {
            "obs": int(len(panel_df)),
            "mean_rr_arm_b": float(panel_df["rr_arm_b"].mean()),
            "mean_rr_arm_c": float(panel_df["rr_arm_c"].mean()),
            "mean_delta_c_minus_b": float((panel_df["rr_arm_c"] - panel_df["rr_arm_b"]).mean()),
            "exact_b_fallback_rate": round(arm_c_fallback_count / arm_c_total_evals, 4) if arm_c_total_evals else 1.0,
            **h3a_test,
        }
        by_hop_counts = {f"hop_{int(k)}": int(v) for k, v in panel_df.groupby("hop").size().items()}
    else:
        h2_res = {"seen_t1_obs": 0, "oov_obs": 0, "candidate_universe": "E(T_b) ∩ E(T_1)"}
        h2_open = {"obs": 0, "candidate_universe": "E(T_b)"}
        h3a_res = {"obs": 0, "exact_b_fallback_rate": 1.0}
        by_hop_counts = {}

    return {
        "panel_df": panel_df,
        "panel_obs": int(len(panel_df)),
        "panel_universe_note": (
            "rr_arm_a, rr_arm_b, rr_arm_a_open, rr_arm_b_open, rr_arm_c share Open-World E(T_b); "
            "rr_arm_a_seen_t1 and rr_arm_b_seen_t1 share E(T_b) ∩ E(T_1) (primary H2)."
        ),
        "panel_by_hop": by_hop_counts,
        "excluded_missing_support": excluded_missing_support,
        "H1_primary_sed_plus": h1_res,
        "H1_falsification_sym_pseudo_drift": h1_falsif,
        "H1_sensitivity": h1_sens,
        "H1_LOTO": loto_results,
        "H2_retrain_vs_frozen_seen_t1": h2_res,
        "H2_secondary_open_world": h2_open,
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
    cert_path: Path | None = None,
    epochs_override: int | None = None,
    sensitivity_epochs: tuple[int, ...] | None = None,
    workers: int | None = None,
    wcb_draws_override: int | None = None,
    max_queries_per_head_override: int | None = None,
    m1_layout: str = "legacy",
    allow_descriptive_g2: bool = False,
    s412_dir: Path | None = None,
) -> dict[str, Any]:
    t0 = time.monotonic()
    _check_output_dir_clean(out_dir)
    if m1_layout == "canonical_s418" and s412_dir is None:
        if mode == "production_certified":
            raise PermissionError(
                "Fail-closed: mode='production_certified' with m1_layout='canonical_s418' requires s412_dir "
                "(cannot silently omit fact_versions.parquet)."
            )
        raise ValueError(
            "Fail-closed: m1_layout='canonical_s418' requires s412_dir (cannot silently omit fact_versions.parquet)."
        )
    resolved_cfg_path = _resolve_repo_path(repo_root, config_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load(resolved_cfg_path.read_text(encoding="utf-8"))
    cfg_hash = hashlib.sha256(resolved_cfg_path.read_bytes()).hexdigest()

    proto_path = repo_root / "configs" / "protocol_v1.yaml"
    proto_version = "v1-draft"
    if proto_path.is_file():
        proto_version = str((yaml.safe_load(proto_path.read_text(encoding="utf-8")) or {}).get("protocol_version") or "v1-draft")

    datasets, fv_path, certified = load_snapshots_for_mode(
        mode=mode,
        repo_root=repo_root,
        run_id=run_id,
        dryrun_dir=dryrun_dir,
        cert_path=cert_path,
        m1_layout=m1_layout,
        allow_descriptive_g2=allow_descriptive_g2,
    )
    fv_provenance: dict[str, Any] | None = None
    if s412_dir is not None:
        if m1_layout != "canonical_s418" or dryrun_dir is None:
            raise ValueError("s412_dir requires m1_layout='canonical_s418' and dryrun_dir (M1 S418 dir)")
        fv_provenance = validate_and_resolve_s412_fact_versions(dryrun_dir, s412_dir)
        fv_path = Path(fv_provenance["fact_versions_path"])
    cert_label: bool | str = certified
    access_state = "locked" if certified else "dev"
    cert_status: str | None = None
    amendment_id: str | None = None
    if mode == "production_certified" and dryrun_dir is not None:
        cpath = cert_path or (dryrun_dir / "m1_gate_readiness_production.json")
        _, cert_label, access_state, cert_status, amendment_id = _validate_production_cert(
            cpath,
            repo_root=repo_root,
            m1_layout=m1_layout,
            allow_descriptive_g2=allow_descriptive_g2,
        )

    source_base_dir = (repo_root / "runs" / run_id) if (mode == "production" and run_id) else dryrun_dir
    if m1_layout == "canonical_s418" and dryrun_dir is not None:
        cutoffs_by_snap = load_canonical_s418_cutoffs(dryrun_dir)
    else:
        cutoffs_by_snap = _load_cutoffs_by_snapshot(source_base_dir)
    if fv_path is not None and not cutoffs_by_snap and mode == "production_certified":
        raise ValueError("INV-01 fail-closed: missing snapshot cutoffs for production_certified M3 auditor.")

    epochs = epochs_override if epochs_override is not None else int(cfg["backbone"]["main_epochs"])
    wcb_draws = wcb_draws_override if wcb_draws_override is not None else int(cfg["m4_evaluation_and_stats"]["wcb_draws"])
    n_workers = workers if workers is not None else min(8, os.cpu_count() or 1)
    max_q = (
        max_queries_per_head_override
        if max_queries_per_head_override is not None
        else int(cfg["m4_evaluation_and_stats"]["max_queries_per_head"])
    )
    pos_cfg = (cfg.get("controls") or {}).get("positive") or {}
    pos_ctrl_injected_fraction = float(pos_cfg.get("injected_fraction", 0.10))
    pos_ctrl_seed = int(pos_cfg.get("rewire_seed", 101))

    m2 = run_m2_backbone_and_drift(
        datasets,
        seeds=tuple(cfg["backbone"]["seeds"]),
        pairs=tuple(tuple(p) for p in cfg["null_and_drift"]["pairs"]),
        dimension=int(cfg["backbone"]["dimension"]),
        lr=float(cfg["backbone"]["learning_rate"]),
        margin=float(cfg["backbone"]["margin"]),
        epochs=epochs,
        epoch_checkpoints=sensitivity_epochs,
        workers=n_workers,
        k_folds=int(cfg["alignment"]["cross_fit_folds"]),
        require_all_folds_valid=bool(cfg["alignment"]["require_all_folds_valid"]),
        max_orthogonality_error=float(cfg["alignment"]["max_orthogonality_error"]),
        min_rank_fraction=float(cfg["alignment"]["min_rank_fraction"]),
        max_gap=float(cfg["alignment"]["max_gap"]),
        max_relative_holdout_residual=float(cfg["alignment"]["max_relative_holdout_residual"]),
        support_minimum=int(cfg["null_and_drift"]["support_minimum"]),
        mad_epsilon=float(cfg["null_and_drift"]["mad_epsilon"]),
        mad_threshold=float(cfg["null_and_drift"]["mad_threshold"]),
        pos_ctrl_injected_fraction=pos_ctrl_injected_fraction,
        pos_ctrl_seed=pos_ctrl_seed,
    )
    drift_out = out_dir / "m2_entity_drift.parquet"
    m2["drift_df"].to_parquet(drift_out, index=False)

    m3 = run_m3_auditor(
        m2["drift_df"],
        fv_path,
        sed_threshold=float(cfg["m3_support"]["semantic_auditor"]["sed_threshold"]),
        cutoffs_by_snapshot=cutoffs_by_snap or None,
    )

    m4 = run_m4_eval_and_stats(
        datasets,
        m2["models"],
        m2["drift_df"],
        seeds=tuple(cfg["backbone"]["seeds"]),
        max_queries_per_head=max_q,
        wcb_draws=wcb_draws,
        wcb_seed=int(cfg["m4_evaluation_and_stats"]["wcb_seed"]),
    )
    panel_out = out_dir / "m4_qa_panel.parquet"
    if not m4["panel_df"].empty:
        m4["panel_df"].to_parquet(panel_out, index=False)

    # Evaluate all sensitivity_epochs in M4 (H4)
    m4_by_epoch: dict[str, Any] = {
        f"E{epochs}": {
            "panel_obs": m4["panel_obs"],
            "H1_primary_sed_plus": m4["H1_primary_sed_plus"],
            "H1_falsification_sym_pseudo_drift": m4["H1_falsification_sym_pseudo_drift"],
            "H2_retrain_vs_frozen_seen_t1": m4["H2_retrain_vs_frozen_seen_t1"],
            "H3a_arm_c_vs_arm_b": m4["H3a_arm_c_vs_arm_b"],
        }
    }
    artifact_hashes: dict[str, str] = {"m2_entity_drift.parquet": sha256_file(drift_out)}
    if panel_out.is_file():
        artifact_hashes["m4_qa_panel.parquet"] = sha256_file(panel_out)

    for ep in sorted(m2["drift_by_epoch"]):
        if ep == epochs:
            continue
        m4_ep = run_m4_eval_and_stats(
            datasets,
            m2["models_by_epoch"][ep],
            m2["drift_by_epoch"][ep],
            seeds=tuple(cfg["backbone"]["seeds"]),
            max_queries_per_head=max_q,
            wcb_draws=wcb_draws,
            wcb_seed=int(cfg["m4_evaluation_and_stats"]["wcb_seed"]),
        )
        ep_panel_out = out_dir / f"m4_qa_panel_E{ep}.parquet"
        if not m4_ep["panel_df"].empty:
            m4_ep["panel_df"].to_parquet(ep_panel_out, index=False)
            artifact_hashes[ep_panel_out.name] = sha256_file(ep_panel_out)
        m4_by_epoch[f"E{ep}"] = {
            "panel_obs": m4_ep["panel_obs"],
            "H1_primary_sed_plus": m4_ep["H1_primary_sed_plus"],
            "H1_falsification_sym_pseudo_drift": m4_ep["H1_falsification_sym_pseudo_drift"],
            "H2_retrain_vs_frozen_seen_t1": m4_ep["H2_retrain_vs_frozen_seen_t1"],
            "H3a_arm_c_vs_arm_b": m4_ep["H3a_arm_c_vs_arm_b"],
        }

    # Compute deterministic input hashes for experiment_manifest.schema.yaml (H5)
    snap_hash = sha256_json({
        sid: sorted((t.subject_id, t.relation_id, t.object_id) for t in ds.triples)
        for sid, ds in sorted(datasets.items())
    })
    entity_map_hash = sha256_json({sid: sorted(ds.entities) for sid, ds in sorted(datasets.items())})
    relation_map_hash = sha256_json({sid: sorted(ds.relations) for sid, ds in sorted(datasets.items())})
    query_hash = (
        sha256_json(sorted(set(m4["panel_df"]["query_id"].tolist())))
        if not m4["panel_df"].empty
        else sha256_json([])
    )
    data_hash = sha256_file(fv_path) if (fv_path is not None and fv_path.is_file()) else snap_hash
    elapsed_sec = round(time.monotonic() - t0, 3)
    git_commit = _git_commit(repo_root)
    git_dirty = _git_dirty_state(repo_root)

    manifest = _clean_json({
        "schema_version": "experiment_manifest_v1",
        "experiment_id": f"prod_m2_m3_m4_{mode}_{out_dir.name}",
        "protocol_version": proto_version,
        "mode": mode,
        "m1_layout": m1_layout,
        "certificate_status": cert_status,
        "amendment_id": amendment_id,
        "scientific_certification": cert_label,
        "generated_at_utc": utc_now_iso(),
        "git_commit": git_commit,
        "git": {"commit": git_commit, "dirty_state": git_dirty},
        "inputs": {
            "data_hash": data_hash,
            "snapshot_hash": snap_hash,
            "query_hash": query_hash,
            "entity_map_hash": entity_map_hash,
            "relation_map_hash": relation_map_hash,
            "config_hash": cfg_hash,
        },
        "seed": int(cfg["m4_evaluation_and_stats"]["wcb_seed"]),
        "environment": {"python": platform.python_version(), "os": platform.platform()},
        "hardware": {
            "cpu": platform.processor() or f"cores={os.cpu_count() or 1}",
            "ram": "local_host",
            "elapsed_seconds": elapsed_sec,
        },
        "artifacts": {"hashes": artifact_hashes},
        "access": {
            "state": access_state,
            **({"designation": "locked_descriptive_g2"} if cert_status == "PASS_WITH_DESCRIPTIVE_G2" else {}),
            "timestamp": utc_now_iso(),
            "actor_or_runner": "prod_m2_m3_m4",
        },
        "config_path": str(resolved_cfg_path),
        "config_sha256": cfg_hash,
        "epochs_used": epochs,
        "sensitivity_epochs": list(sensitivity_epochs) if sensitivity_epochs else [epochs],
        "workers_used": n_workers,
        "wcb_draws_used": wcb_draws,
        "snapshots_loaded": sorted(datasets),
        "m2_g3_transitions": m2["transition_g3"],
        "m2_positive_control": m2["positive_control"],
        "m2_positive_control_by_transition": m2["positive_control_by_transition"],
        "m3_semantic_auditor": m3,
        "m3_fact_versions_provenance": fv_provenance,
        "m4_summary": {k: v for k, v in m4.items() if k != "panel_df"},
        "m4_sensitivity_by_epoch": m4_by_epoch,
    })
    (out_dir / "prod_m2_m3_m4_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest
