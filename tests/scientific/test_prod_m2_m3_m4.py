"""Unit and synthetic E2E tests for unified M2 -> M3 -> M4 runner (Làn B2 / AMEND-2026-007)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from kge.contract import SnapshotDataset
from src.experiments.prod_m2_m3_m4 import (
    _score_arm_a_oov_aware,
    _score_arm_c_for_query,
    run_m2_backbone_and_drift,
    run_m3_auditor,
    run_m4_eval_and_stats,
    train_transe_snapshot,
)


def _make_synthetic_snapshots() -> dict[str, SnapshotDataset]:
    """Build 4 growing snapshots with enough entities/paths for M2+M3+M4 smoke test."""
    base_triples: list[tuple[str, str, str]] = []
    for i in range(18):
        p = f"prod_{i:02d}"
        o = f"org_{i % 6:02d}"
        o2 = f"org_{(i + 1) % 6:02d}"
        base_triples.append((p, "developed_by", o))
        base_triples.append((o, "partners_with", o2))
    snaps: dict[str, SnapshotDataset] = {}
    for idx, sid in enumerate(("T01", "T02", "T03", "T04")):
        extra = [(f"prod_extra_{idx}_{k}", "developed_by", f"org_{k % 6:02d}") for k in range(3)]
        snaps[sid] = SnapshotDataset.create(sid, sorted(set(base_triples + extra)))
    return snaps


def test_arm_a_oov_gold_returns_zero_and_oov_candidates_never_beat_gold() -> None:
    ds = SnapshotDataset.create("T01", [("p1", "developed_by", "o1"), ("p2", "developed_by", "o2")])
    model, _, _ = train_transe_snapshot(ds, seed=13, dimension=8, epochs=5)
    # OOV gold -> 0.0
    assert _score_arm_a_oov_aware(model, "p1", ("developed_by",), "o_oov", ["o1", "o2", "o_oov"], set()) == 0.0
    # In-vocab gold with OOV candidates -> OOV candidates ignored (-inf)
    rr = _score_arm_a_oov_aware(model, "p1", ("developed_by",), "o1", ["o1", "o_oov_1", "o_oov_2"], set())
    assert rr == 1.0


def test_arm_c_exact_b_fallback_when_no_bounded_path() -> None:
    triples = [("p1", "developed_by", "o1"), ("p2", "developed_by", "o2")]
    ds = SnapshotDataset.create("T01", triples)
    model, _, _ = train_transe_snapshot(ds, seed=13, dimension=8, epochs=5)
    rr_c, fb = _score_arm_c_for_query(model, triples, "p1", ("developed_by",), "o1", ["o1", "o2"], set())
    assert fb is True
    assert 0.0 < rr_c <= 1.0


def test_m4_complete_support_only_drops_missing_never_fills_zero() -> None:
    snaps = _make_synthetic_snapshots()
    m2 = run_m2_backbone_and_drift(
        snaps, dimension=8, epochs=5, support_minimum=5, run_positive_control=False, require_all_folds_valid=False
    )
    # Mark all entities unavailable -> complete_support_only must drop all queries (never fill 0.0)
    empty_drift = m2["drift_df"].copy()
    empty_drift["available"] = False
    empty_drift["sed_plus"] = np.nan
    m4 = run_m4_eval_and_stats(snaps, m2["models"], empty_drift, wcb_draws=19)
    assert m4["panel_obs"] == 0
    assert m4["excluded_missing_support"] > 0


def test_synthetic_e2e_m2_m3_m4_pipeline() -> None:
    snaps = _make_synthetic_snapshots()
    m2 = run_m2_backbone_and_drift(
        snaps, dimension=8, epochs=10, support_minimum=5, run_positive_control=True, require_all_folds_valid=False
    )
    assert len(m2["transition_g3"]) == 3
    assert isinstance(m2["drift_df"], pd.DataFrame) and not m2["drift_df"].empty
    assert "pseudo_drift_sym_sed" in m2["drift_df"].columns

    m3 = run_m3_auditor(m2["drift_df"], fact_versions_path=None, sed_threshold=0.0)
    assert m3["audited_and_validated"] >= 0

    # Grounded fact_versions -> RETAIN
    import pyarrow as pa
    import pyarrow.parquet as pq
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as td:
        fv_p = Path(td) / "fact_versions.parquet"
        pq.write_table(
            pa.Table.from_pylist([{"fact_version_id": "fv_test_1", "subject_id": "org_00", "object_id": "org_01"}]),
            fv_p,
        )
        m3_grounded = run_m3_auditor(m2["drift_df"], fact_versions_path=fv_p, sed_threshold=0.0)
        assert m3_grounded["label_distribution"].get("RETAIN", 0) >= 1

    m4 = run_m4_eval_and_stats(snaps, m2["models"], m2["drift_df"], wcb_draws=49)
    assert "H1_primary_sed_plus" in m4
    assert "H1_falsification_sym_pseudo_drift" in m4
    assert "H2_retrain_vs_frozen_seen_t1" in m4
    assert "H3a_arm_c_vs_arm_b" in m4
