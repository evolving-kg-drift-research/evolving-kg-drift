"""Unit tests for M3 Support Modules: bounded simple paths (Arm C + exact-B fallback) and semantic auditor."""

from __future__ import annotations

import numpy as np
import pytest

from auditor.semantic_auditor import (
    SemanticAuditRecord,
    compute_audit_metrics,
    rule_based_evidence_auditor,
    validate_audit_record,
)
from paths.bounded_paths import (
    BoundedPathFeature,
    extract_bounded_path_features,
    rerank_arm_c,
)


def test_bounded_paths_excludes_cycles_and_direct_shortcuts() -> None:
    triples = [
        ("A", "r1", "B"),
        ("B", "r2", "C"),
        ("B", "r3", "A"),  # cycle back to A
        ("A", "direct", "C"),  # direct 1-hop shortcut
    ]
    feat_no_shortcut = extract_bounded_path_features(triples, "A", "C", exclude_direct_shortcut=True)
    assert feat_no_shortcut.has_direct_shortcut is True
    assert feat_no_shortcut.path_exists == 0
    assert feat_no_shortcut.path_count == 0
    assert feat_no_shortcut.pcra_score == 0.0

    feat_allow = extract_bounded_path_features(triples, "A", "C", exclude_direct_shortcut=False)
    assert feat_allow.path_exists == 1
    assert feat_allow.path_count == 1
    assert feat_allow.shortest_hop == 2
    assert 0.0 < feat_allow.pcra_score <= 1.0


def test_pcra_downweights_high_degree_hub_paths() -> None:
    triples_specific = [("A", "r1", "Specific"), ("Specific", "r2", "Target")]
    triples_hub = [("A", "r1", "Hub"), ("Hub", "r2", "Target")] + [
        ("Hub", "r2", f"Other_{i}") for i in range(9)
    ]
    f_spec = extract_bounded_path_features(triples_specific, "A", "Target")
    f_hub = extract_bounded_path_features(triples_hub, "A", "Target")
    assert f_spec.path_exists == 1 and f_hub.path_exists == 1
    assert f_spec.path_count == f_hub.path_count == 1
    assert f_spec.pcra_score == pytest.approx(1.0)
    assert f_hub.pcra_score == pytest.approx(0.1)
    assert f_spec.pcra_score > f_hub.pcra_score


def test_arm_c_exact_b_fallback_when_no_path_exists() -> None:
    candidates = ["c0", "c1", "c2", "c3"]
    arm_b_scores = np.array([-0.8, -0.3, -1.2, -np.inf])
    no_paths = {c: BoundedPathFeature(0, 0, 0.0, False, None) for c in candidates}

    out = rerank_arm_c(arm_b_scores, candidates, "c0", no_paths, alpha=0.5)
    assert out["fallback_used"] is True
    assert out["path_eligible"] is False
    np.testing.assert_array_equal(out["scores"], arm_b_scores)
    assert out["rank"] == out["arm_b_rank"] == 2.0
    assert out["reciprocal_rank"] == out["arm_b_reciprocal_rank"] == 0.5


def test_arm_c_reranking_preserves_oov_negative_infinity_and_improves_grounded_gold() -> None:
    candidates = ["gold", "distractor", "oov_entity"]
    arm_b_scores = np.array([-0.50, -0.40, -np.inf])
    feats = {
        "gold": BoundedPathFeature(1, 2, 0.8, False, 2),
        "distractor": BoundedPathFeature(0, 0, 0.0, False, None),
        "oov_entity": BoundedPathFeature(1, 5, 1.0, False, 2),
    }
    out = rerank_arm_c(arm_b_scores, candidates, "gold", feats, feature_name="pcra_score", alpha=0.3)
    assert out["fallback_used"] is False
    assert out["path_eligible"] is True
    assert out["arm_b_rank"] == 2.0
    assert out["rank"] == 1.0
    assert out["reciprocal_rank"] == 1.0
    assert out["scores"][2] == -np.inf


def test_auditor_rejects_fabricated_evidence_ids_and_contradictory_abstention() -> None:
    allowed = {"ev_001", "ev_002"}
    bad_ev = SemanticAuditRecord("a1", "q1", "T01->T02", "RETAIN", False, ("ev_fake",), "bad")
    with pytest.raises(ValueError, match="ungrounded evidence_ids"):
        validate_audit_record(bad_ev, allowed)

    missing_ev = SemanticAuditRecord("a2", "q1", "T01->T02", "REPLACE", False, (), "missing")
    with pytest.raises(ValueError, match="requires at least one grounded evidence_id"):
        validate_audit_record(missing_ev, allowed)

    contradiction = SemanticAuditRecord("a3", "q1", "T01->T02", "RETAIN", True, ("ev_001",), "bad")
    with pytest.raises(ValueError, match="Contradictory abstention"):
        validate_audit_record(contradiction, allowed)


def test_rule_based_auditor_labels_retain_replace_decay_abstain() -> None:
    allowed = {"ev_sup", "ev_rep", "ev_dec"}
    r_rep = rule_based_evidence_auditor(
        {"audit_id": "a1", "target_id": "f1", "transition_id": "T01->T02", "replacement_evidence_ids": ["ev_rep"]},
        allowed,
    )
    r_dec = rule_based_evidence_auditor(
        {"audit_id": "a2", "target_id": "f2", "transition_id": "T01->T02", "decay_evidence_ids": ["ev_dec"]},
        allowed,
    )
    r_ret = rule_based_evidence_auditor(
        {"audit_id": "a3", "target_id": "f3", "transition_id": "T01->T02", "supporting_evidence_ids": ["ev_sup"]},
        allowed,
    )
    r_abs = rule_based_evidence_auditor(
        {"audit_id": "a4", "target_id": "f4", "transition_id": "T01->T02", "supporting_evidence_ids": ["ev_unknown"]},
        allowed,
    )
    assert (r_rep.label, r_dec.label, r_ret.label, r_abs.label) == ("REPLACE", "DECAY", "RETAIN", "ABSTAIN")
    assert r_abs.abstention is True and r_abs.evidence_ids == ()

    metrics = compute_audit_metrics(
        [r_rep, r_dec, r_ret, r_abs],
        {"a1": allowed, "a2": allowed, "a3": allowed, "a4": allowed},
        gold_labels={"a1": "REPLACE", "a2": "DECAY", "a3": "RETAIN", "a4": "RETAIN"},
    )
    assert metrics["grounding_rate"] == 1.0
    assert metrics["abstention_rate"] == 0.25
    assert metrics["accuracy_on_decisive"] == 1.0
    assert metrics["creates_rerank_arm"] is False


def test_m3_determinism_under_shuffled_triple_order() -> None:
    triples = [
        ("A", "r1", "M1"),
        ("M1", "r2", "T"),
        ("A", "r1", "M2"),
        ("M2", "r2", "T"),
        ("M2", "r3", "Z"),
    ]
    f1 = extract_bounded_path_features(triples, "A", "T")
    f2 = extract_bounded_path_features(list(reversed(triples)), "A", "T")
    assert f1 == f2
