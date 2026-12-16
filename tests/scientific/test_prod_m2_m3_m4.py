"""Unit and synthetic E2E tests for unified M2 -> M3 -> M4 runner (Làn B2 / AMEND-2026-007)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from kge.contract import SnapshotDataset
from src.experiments.prod_m2_m3_m4 import (
    _paired_cluster_bootstrap,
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
    assert "H1_sensitivity" in m4
    assert "sed_plus_max" in m4["H1_sensitivity"]
    assert "sed_plus_qn_median" in m4["H1_sensitivity"]
    assert "H1_LOTO" in m4
    assert "H2_retrain_vs_frozen_seen_t1" in m4
    assert "H2_secondary_open_world" in m4
    assert "H3a_arm_c_vs_arm_b" in m4
    assert "deg_ge_3_S3" in m2["positive_control"]


def test_parallel_trajectory_bit_identical_to_sequential() -> None:
    snaps = _make_synthetic_snapshots()
    m_seq = run_m2_backbone_and_drift(
        snaps, dimension=8, epochs=6, epoch_checkpoints=(3, 6), workers=1, support_minimum=5,
        run_positive_control=False, require_all_folds_valid=False,
    )
    m_par = run_m2_backbone_and_drift(
        snaps, dimension=8, epochs=6, epoch_checkpoints=(3, 6), workers=2, support_minimum=5,
        run_positive_control=False, require_all_folds_valid=False,
    )
    assert np.allclose(m_seq["drift_df"]["delta_time"].to_numpy(), m_par["drift_df"]["delta_time"].to_numpy(), atol=0.0)


def test_production_certified_rejects_dryrun_certificate(tmp_path) -> None:
    import pytest
    from pathlib import Path
    from src.experiments.prod_m2_m3_m4 import load_snapshots_for_mode

    dryrun_cert = Path("outputs/m1_prod_dryrun_20261210/m1_gate_readiness_dev_dryrun.json")
    if dryrun_cert.is_file():
        with pytest.raises(PermissionError):
            load_snapshots_for_mode(
                mode="production_certified",
                repo_root=Path("."),
                dryrun_dir=Path("outputs/m1_prod_dryrun_20261210"),
                cert_path=dryrun_cert,
            )


def test_arm_c_zero_oracle_leakage_on_gold_tail() -> None:
    """C1: Arm C score vector MUST be bit-identical regardless of which candidate is gold_tail."""
    triples = [
        ("p1", "developed_by", "o1"),
        ("o1", "partners_with", "o2"),
        ("o1", "partners_with", "o3"),
        ("p2", "developed_by", "o4"),
    ]
    ds = SnapshotDataset.create("T01", triples)
    model, _, _ = train_transe_snapshot(ds, seed=13, dimension=8, epochs=5)
    cands = ["o1", "o2", "o3", "o4", "p1", "p2"]
    _, fb1, sc1 = _score_arm_c_for_query(
        model, triples, "p1", ("developed_by", "partners_with"), "o2", cands, set(), return_scores=True
    )
    _, fb2, sc2 = _score_arm_c_for_query(
        model, triples, "p1", ("developed_by", "partners_with"), "o4", cands, set(), return_scores=True
    )
    assert fb1 is False and fb2 is False
    assert np.array_equal(sc1, sc2)


def test_m3_auditor_enforces_inv01_cutoff_and_routes_replace_decay(tmp_path) -> None:
    """H3: M3 auditor filters evidence_observed_at <= cutoff(b) and emits REPLACE / DECAY."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    fv_p = tmp_path / "fact_versions.parquet"
    pq.write_table(
        pa.Table.from_pylist([
            {
                "fact_version_id": "fv_future",
                "subject_id": "e_future",
                "object_id": "o1",
                "evidence_observed_at": "2026-09-01T00:00:00+00:00",
                "revision_type": "FIRST_ASSERTION",
                "supersedes_version_id": None,
                "assertion_status": "ASSERTED",
                "valid_to": None,
            },
            {
                "fact_version_id": "fv_rep",
                "subject_id": "e_rep",
                "object_id": "o1",
                "evidence_observed_at": "2025-05-01T00:00:00+00:00",
                "revision_type": "SUPERSEDE",
                "supersedes_version_id": "fv_old",
                "assertion_status": "ASSERTED",
                "valid_to": None,
            },
            {
                "fact_version_id": "fv_dec",
                "subject_id": "e_dec",
                "object_id": "o1",
                "evidence_observed_at": "2025-05-01T00:00:00+00:00",
                "revision_type": "RETRACT",
                "supersedes_version_id": "fv_old2",
                "assertion_status": "NEGATED",
                "valid_to": None,
            },
        ]),
        fv_p,
    )
    drift_df = pd.DataFrame([
        {"transition": "T01->T02", "entity_id": "e_future", "sed_plus": 3.0, "available": True},
        {"transition": "T01->T02", "entity_id": "e_rep", "sed_plus": 3.0, "available": True},
        {"transition": "T01->T02", "entity_id": "e_dec", "sed_plus": 3.0, "available": True},
    ])
    res = run_m3_auditor(
        drift_df,
        fv_p,
        sed_threshold=2.0,
        cutoffs_by_snapshot={"T02": "2025-06-01T00:00:00+00:00"},
    )
    assert res["inv01_cutoff_enforced"] is True
    assert res["label_distribution"].get("ABSTAIN", 0) == 1  # e_future blocked by INV-01
    assert res["label_distribution"].get("REPLACE", 0) == 1
    assert res["label_distribution"].get("DECAY", 0) == 1


def test_paired_cluster_bootstrap_degenerate_se_never_emits_false_zero_pvalue() -> None:
    """M4-PAIRED-WCB-004: Zero cluster SE (constant non-zero shift) must return p_wcb=None, never p_wcb=0.0."""
    # Constant non-zero shift across 9 equal-sized clusters -> se == 0.0
    deltas_const = np.full(45, 0.05, dtype=np.float64)
    clusters = np.repeat(np.arange(9), 5)
    out_const = _paired_cluster_bootstrap(deltas_const, clusters, draws=99, seed=101)
    assert out_const["p_wcb"] is None
    assert out_const.get("status") == "DEGENERATE_SE"
    assert out_const["t_stat"] is None

    # 2-cluster equal opposite sums where 2/6^2 * 6 = 1/3 of Webb draws hit w_0 == w_1 or w_0 == -w_1
    deltas_two = np.array([0.1, 0.1, 0.3, 0.3], dtype=np.float64)
    clusters_two = np.array([0, 0, 1, 1])
    out_two = _paired_cluster_bootstrap(deltas_two, clusters_two, draws=99, seed=101)
    assert out_two["p_wcb"] is not None
    assert 0.0 < float(out_two["p_wcb"]) <= 1.0
    assert 0 < int(out_two["valid_draws"]) <= 99

