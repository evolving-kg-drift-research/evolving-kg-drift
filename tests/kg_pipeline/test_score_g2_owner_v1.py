"""Unit and determinism tests for scripts/score_g2_owner_v1.py."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import score_g2_owner_v1 as scorer  # noqa: E402


def test_wilson_ci_bounds_and_zero_n() -> None:
    assert scorer.wilson_ci(0, 0) == (0.0, 0.0)
    lo, hi = scorer.wilson_ci(27, 30)
    assert 0.7 < lo < 0.9 < hi < 1.0
    lo_full, hi_full = scorer.wilson_ci(30, 30)
    assert lo_full > 0.85 and hi_full == pytest.approx(1.0)


def test_canon_triple_projects_ceo_and_orders_symmetric_partners() -> None:
    assert scorer.canon_triple("ent2_a", "is_CEO_of", "ent2_b") == (
        "ent2_a",
        "works_at",
        "ent2_b",
    )
    assert scorer.canon_triple("ent2_z", "partners_with", "ent2_a") == (
        "ent2_a",
        "partners_with",
        "ent2_z",
    )
    assert scorer.canon_triple("ent2_z", "developed_by", "ent2_a") == (
        "ent2_z",
        "developed_by",
        "ent2_a",
    )


def test_ht_ratio_metrics_handles_single_unit_strata_safely() -> None:
    # Includes two n_h == 1 zero_claim strata to verify no ZeroDivisionError
    weights = {
        "src1|W1|claims": {"stratum_N": 100, "stratum_n": 2},
        "src1|W1|zero_claim": {"stratum_N": 10, "stratum_n": 1},
        "src1|W2|zero_claim": {"stratum_N": 20, "stratum_n": 1},
    }
    rows = [
        {"stratum": "src1|W1|claims", "tp": 2, "pred": 3, "gold": 4},
        {"stratum": "src1|W1|claims", "tp": 1, "pred": 2, "gold": 2},
        {"stratum": "src1|W1|zero_claim", "tp": 0, "pred": 0, "gold": 1},
        {"stratum": "src1|W2|zero_claim", "tp": 0, "pred": 0, "gold": 0},
    ]
    res1 = scorer.compute_ht_ratio_metrics(rows, weights, seed=20261216, n_boot=500)
    res2 = scorer.compute_ht_ratio_metrics(rows, weights, seed=20261216, n_boot=500)
    assert res1 == res2
    assert res1["single_unit_strata"] == ["src1|W1|zero_claim", "src1|W2|zero_claim"]
    # ht_tp = 50*(2+1) = 150, ht_pred = 50*(3+2) = 250, ht_gold = 50*(4+2) + 10*1 = 310
    assert res1["precision_ht"] == pytest.approx(150 / 250, abs=1e-6)
    assert res1["recall_ht"] == pytest.approx(150 / 310, abs=1e-6)
    for k in (
        "precision_bootstrap_95ci",
        "precision_taylor_fpc_95ci",
        "recall_bootstrap_95ci",
        "recall_taylor_fpc_95ci",
        "f1_bootstrap_95ci",
    ):
        lo, hi = res1[k]
        assert math.isfinite(lo) and math.isfinite(hi) and 0.0 <= lo <= hi <= 1.0


def test_validate_pool_ab_fails_closed_on_bad_ontology_and_duplicates() -> None:
    blind_meta = {
        f"P{i:02d}": {"body_text": "OpenAI phát hành GPT-5 tại Mỹ."} for i in range(99)
    }
    status_rows = [
        {
            "pack_item_id": f"P{i:02d}",
            "pool": "A",
            "dual_adjudication": "False",
            "da_xong(Y)": "Y",
            "khong_co_quan_he(Y)": "Y" if i > 0 else "",
            "co_moc_thoi_gian(Y/N)": "N",
            "ghi_chu": "",
        }
        for i in range(99)
    ]
    bad_rel_gold = [
        {
            "pack_item_id": "P00",
            "subject": "GPT-5",
            "subject_type": "AI_Model",
            "relation_id": "version_of",
            "object": "OpenAI",
            "object_type": "Organization",
            "evidence_quote": "OpenAI phát hành GPT-5",
            "valid_from": "",
            "valid_to": "",
            "ghi_chu": "",
        }
    ]
    with pytest.raises(ValueError, match="Invalid relation_id"):
        scorer._validate_pool_ab(status_rows, bad_rel_gold, blind_meta)

    dup_row = {
        "pack_item_id": "P00",
        "subject": "GPT-5",
        "subject_type": "AI_Model",
        "relation_id": "released_by",
        "object": "OpenAI",
        "object_type": "Organization",
        "evidence_quote": "OpenAI phát hành GPT-5",
        "valid_from": "",
        "valid_to": "",
        "ghi_chu": "",
    }
    with pytest.raises(ValueError, match="Duplicate gold triple"):
        scorer._validate_pool_ab(status_rows, [dup_row, dict(dup_row)], blind_meta)
