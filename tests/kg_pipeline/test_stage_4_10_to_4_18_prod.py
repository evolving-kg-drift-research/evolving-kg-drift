"""Unit and contract tests for Stage 4.10-4.18 production engine and crossfit.py (AMEND-2026-007 + B1a-Hotfix)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from src.drift.crossfit import (
    crossfit_distances,
    matched_sample_null_median,
    stratified_folds,
    symmetrized_pseudo_drift,
)
from src.kg_pipeline.stage_4_10_to_4_18_prod import (
    APPROVED_SOURCES,
    _parse_iso_dt,
    apply_s410_structural_guards,
    classify_q7_assertion,
    detect_named_attestation,
    load_s44_provenance_index,
    normalize_developed_by_stage,
    project_snapshot_edges_strict_3b1,
    resolve_article_temporal_v2,
)
from temporal.snapshot import LOGICAL_FACT_ID_RULE_VERSION, compute_logical_fact_id
from kg_pipeline.stage_4_10_to_4_16_bridge import load_ontology_v2_rules


def test_q7_quote_classifier_v1() -> None:
    assert classify_q7_assertion("OpenAI chính thức ra mắt GPT-5.")[0] == "ASSERTED"
    assert classify_q7_assertion("Apple phủ nhận tin mua lại công ty này.")[0] == "NEGATED"
    assert classify_q7_assertion("Theo nguồn tin tiết lộ, Google đang đàm phán thương vụ.")[0] == "HEDGED"


def test_developed_by_stage_norm_v1_preserves_rd_and_flips_commercial() -> None:
    s1, ver, reason1 = normalize_developed_by_stage(
        "developed_by", "ONGOING", "OPPO Find N5 đã chính thức bán ra tại Việt Nam."
    )
    assert s1 == "COMPLETED"
    assert ver == "developed_by_stage_norm_v1"
    assert reason1 == "NORMALIZED_ONGOING_TO_COMPLETED"

    s2, _, reason2 = normalize_developed_by_stage(
        "developed_by", "ONGOING", "Apple đang thử nghiệm nội bộ mô hình AI mới."
    )
    assert s2 == "ONGOING"
    assert reason2.startswith("RD_LEXICON_MATCH:")

    s3, _, reason3 = normalize_developed_by_stage(
        "developed_by", "ONGOING", "Dự án đang được nhắc đến.", has_completed_release_same_article=True
    )
    assert s3 == "COMPLETED"
    assert reason3 == "CROSS_CLAIM_RELEASED_BY_COMPLETED"


def test_s410_structural_guards_blocks_self_loop_and_opposite_direction() -> None:
    claims = [
        {"claim_id": "c1", "article_id": "a1", "subject_id": "E1", "relation": "developed_by", "object_id": "E1"},
        {"claim_id": "c2", "article_id": "a1", "subject_id": "E2", "relation": "developed_by", "object_id": "E3"},
        {"claim_id": "c3", "article_id": "a1", "subject_id": "E3", "relation": "developed_by", "object_id": "E2"},
        {"claim_id": "c4", "article_id": "a1", "subject_id": "E4", "relation": "developed_by", "object_id": "E5"},
    ]
    kept, quarantined = apply_s410_structural_guards(claims)
    assert [c["claim_id"] for c in kept] == ["c4"]
    assert {q["claim_id"] for q in quarantined} == {"c1", "c2", "c3"}


def test_parse_iso_dt_date_only_and_naive_rejection() -> None:
    dt_day = _parse_iso_dt("2026-05-29", allow_date_only=True)
    assert dt_day is not None
    assert dt_day.utcoffset() is not None
    # Naive datetime with time component must fail closed even when allow_date_only=True
    assert _parse_iso_dt("2026-05-29T10:00:00", allow_date_only=True) is None
    assert _parse_iso_dt("2026-05-29", allow_date_only=False) is None


def test_load_s44_provenance_index_fails_closed_on_missing_dir(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_s44_provenance_index(tmp_path / "does_not_exist")


def test_resolve_article_temporal_v2_tiers_bvid_sync_and_fail_closed() -> None:
    s44_idx = {
        "hashes_by_bv": {"bv_1": ["sha1"]},
        "ret_by_hash": {
            "sha1": {
                "archive_datetime": datetime(2025, 5, 1, 10, 0, tzinfo=timezone.utc),
                "retrieved_at_real": datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
            }
        },
        "html_by_hash": {},
    }
    t1 = resolve_article_temporal_v2(
        {"body_variant_id": "bv_1", "evidence_observed_at": "2025-04-30"},
        s44_idx,
        {"bv_1": "INCLUDED_HUMAN_VERIFIED"},
    )
    assert t1["evidence_time_basis"] == "wayback_archive_datetime"
    assert t1["evidence_time_confidence"] == 0.96
    assert t1["temporal_eligible"] is True
    assert t1["review_status_synced"] == "INCLUDED_HUMAN_VERIFIED"

    # Tier 2 YYYY-MM-DD + published_at <= retrieved_at_real
    t2 = resolve_article_temporal_v2(
        {
            "body_variant_id": "bv_2",
            "evidence_observed_at": "2025-06-10",
            "retrieved_at_real": "2026-12-08T00:00:00+00:00",
        },
        {"hashes_by_bv": {}, "ret_by_hash": {}, "html_by_hash": {}},
        {"bv_2": "INCLUDED_HUMAN_VERIFIED"},
    )
    assert t2["evidence_time_basis"] == "publisher_declared_published_at"
    assert t2["evidence_time_confidence"] == 0.75
    assert t2["temporal_eligible"] is True
    assert t2["published_vs_retrieved_checked"] is True
    assert t2["review_status_synced"] == "INCLUDED_HUMAN_VERIFIED"

    # Fail-closed when published_at > retrieved_at_real
    t3 = resolve_article_temporal_v2(
        {
            "body_variant_id": "bv_3",
            "evidence_observed_at": "2026-12-20",
            "retrieved_at_real": "2026-12-08T00:00:00+00:00",
        },
        {"hashes_by_bv": {}, "ret_by_hash": {}, "html_by_hash": {}},
        {},
    )
    assert t3["temporal_eligible"] is False
    assert t3["evidence_time_basis"] == "TIME_BASIS_UNVERIFIED"


def test_approved_sources_and_logical_fact_id_v2_key_attributes() -> None:
    assert APPROVED_SOURCES == frozenset({
        "vnexpress_sohoa",
        "tuoitre_congnghe",
        "genk_ai_tech",
        "vietnamnet_congnghe",
    })
    rules = load_ontology_v2_rules(Path("config/ontology.yaml"))
    lf1 = compute_logical_fact_id(
        "e_prod", "released_by", "e_org",
        ontology_rules=rules,
        key_attributes={"release_edition_key": "v1"},
        rule_version=LOGICAL_FACT_ID_RULE_VERSION,
    )
    lf2 = compute_logical_fact_id(
        "e_prod", "released_by", "e_org",
        ontology_rules=rules,
        key_attributes={"release_edition_key": "v2"},
        rule_version=LOGICAL_FACT_ID_RULE_VERSION,
    )
    assert lf1 != lf2


def test_strict_3b1_excludes_is_ceo_of_without_valid_from() -> None:
    fvs = [
        {
            "fact_version_id": "fv1",
            "subject_id": "P1",
            "relation": "is_CEO_of",
            "object_id": "O1",
            "event_stage_normalized": None,
            "org_role": None,
            "valid_from": None,
            "evidence_observed_at": "2025-05-01T00:00:00+00:00",
        },
        {
            "fact_version_id": "fv2",
            "subject_id": "M1",
            "relation": "developed_by",
            "object_id": "O1",
            "event_stage_normalized": "COMPLETED",
            "org_role": None,
            "valid_from": None,
            "evidence_observed_at": "2025-05-01T00:00:00+00:00",
        },
    ]
    edges, excl = project_snapshot_edges_strict_3b1(fvs, "2025-05-01T16:59:59.999999+00:00")
    assert len(edges) == 1
    assert edges[0]["relation_id"] == "developed_by"
    assert len(excl) == 1
    assert excl[0]["reason_code"] == "IS_CEO_OF_MISSING_VALID_FROM_STRICT_3B1"


def test_detect_named_attestation() -> None:
    assert detect_named_attestation("CEO OpenAI xác nhận công ty sẽ đầu tư.") is True
    assert detect_named_attestation("OpenAI và Microsoft hợp tác AI.") is False


def test_crossfit_relative_frobenius_gap_and_symmetrized_pseudo_drift() -> None:
    rng = np.random.default_rng(42)
    n, d = 60, 8
    a = rng.normal(size=(n, d))
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    q_true, _ = np.linalg.qr(rng.normal(size=(d, d)))
    b = a @ q_true + 0.02 * rng.normal(size=(n, d))
    b /= np.linalg.norm(b, axis=1, keepdims=True)

    entities = [f"E{i}" for i in range(n)]
    buckets = np.array([i % 3 for i in range(n)])
    folds = stratified_folds(entities, buckets.tolist(), salt="test", k=5)
    dists, diags = crossfit_distances(a, b, folds, k=5, require_all_folds_valid=True)
    assert len(diags) == 5
    assert all(diag["valid"] for diag in diags)
    assert all(diag["gap_unit"] == "relative_frobenius_residual" for diag in diags)
    assert np.all(np.isfinite(dists))

    at_a = np.full(30, 0.25) + rng.normal(0, 0.01, size=30)
    at_b = np.full(30, 0.15) + rng.normal(0, 0.01, size=30)
    b30 = np.zeros(30, dtype=int)
    sym = symmetrized_pseudo_drift(at_a, at_b, b30, support=5, eps=1e-6)
    assert abs(float(np.nanmedian(sym["signed_excess_symmetrized"]))) < 0.01

    pairs = rng.uniform(0.1, 0.2, size=(10, 6))
    m3 = matched_sample_null_median(pairs, n_pairs=3)
    assert m3.shape == (10,)
