import pytest


# G1 / temporal integrity
def test_no_future_evidence():
    from temporal.schema import FactVersion
    from temporal.snapshot import build_snapshot
    from datetime import datetime, timezone
    
    cutoff = datetime(2020, 1, 1, tzinfo=timezone.utc)
    fact = FactVersion(
        fact_version_id="fv1", logical_fact_id="lf1",
        subject_id="A", relation_id="REL", object_id="B",
        valid_from=cutoff, valid_to=None,
        evidence_observed_at=datetime(2021, 1, 1, tzinfo=timezone.utc), # Future
        ingested_at_real=cutoff, supersedes_version_id=None, revision_type="creation",
        source_id="s1", source_url="", evidence_span_start=0, evidence_span_end=1, evidence_text_hash="h"
    )
    snap, _ = build_snapshot([fact], cutoff=cutoff)
    assert len(snap) == 0


def test_no_future_entity_mapping():
    from datetime import datetime, timezone
    from temporal.schema import EntityMappingVersion, FactVersion
    from temporal.snapshot import build_snapshot_edges_and_support

    cutoff_past = datetime(2020, 1, 1, tzinfo=timezone.utc)
    cutoff_future = datetime(2022, 1, 1, tzinfo=timezone.utc)

    fact = FactVersion(
        fact_version_id="fv1",
        logical_fact_id="lf1",
        subject_id="MentionA",
        relation_id="REL",
        object_id="MentionB",
        valid_from=cutoff_past,
        valid_to=None,
        evidence_observed_at=cutoff_past,
        ingested_at_real=cutoff_past,
        supersedes_version_id=None,
        revision_type="creation",
        source_id="s1",
        source_url="http://s1",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="hash",
    )

    mapping = EntityMappingVersion(
        entity_mapping_id="em1",
        mention="MentionA",
        canonical_entity_id="CanonicalA",
        mapping_available_at=datetime(2021, 1, 1, tzinfo=timezone.utc),
    )

    # In snapshot at cutoff_past (2020), mapping was not available yet
    edges_past, _, _ = build_snapshot_edges_and_support(
        [fact], cutoff=cutoff_past, entity_mappings=[mapping]
    )
    assert len(edges_past) == 1
    assert edges_past[0].subject_id == "MentionA"

    # In snapshot at cutoff_future (2022), mapping IS available
    edges_future, _, _ = build_snapshot_edges_and_support(
        [fact], cutoff=cutoff_future, entity_mappings=[mapping]
    )
    assert len(edges_future) == 1
    assert edges_future[0].subject_id == "CanonicalA"


def test_snapshot_reproducible():
    from datetime import datetime, timezone
    from temporal.schema import FactVersion
    from temporal.snapshot import build_snapshot_edges_and_support, compute_graph_semantic_hash

    cutoff = datetime(2020, 1, 1, tzinfo=timezone.utc)
    fact = FactVersion(
        fact_version_id="fv1",
        logical_fact_id="lf1",
        subject_id="A",
        relation_id="REL",
        object_id="B",
        valid_from=cutoff,
        valid_to=None,
        evidence_observed_at=cutoff,
        ingested_at_real=cutoff,
        supersedes_version_id=None,
        revision_type="creation",
        source_id="s1",
        source_url="",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="hash",
    )

    edges1, _, _ = build_snapshot_edges_and_support([fact], cutoff=cutoff)
    edges2, _, _ = build_snapshot_edges_and_support([fact], cutoff=cutoff)
    hash1 = compute_graph_semantic_hash(edges1)
    hash2 = compute_graph_semantic_hash(edges2)
    assert hash1 == hash2
    assert len(edges1) == 1


def test_canonical_parquet_neo4j_parity():
    from datetime import datetime, timezone
    from kg_pipeline.parity import ParityError, verify_neo4j_parity
    from temporal.schema import FactVersion

    dt = datetime(2021, 1, 1, tzinfo=timezone.utc)
    fact1 = FactVersion(
        fact_version_id="f1",
        logical_fact_id="lf1",
        subject_id="A",
        relation_id="REL",
        object_id="B",
        valid_from=dt,
        valid_to=None,
        evidence_observed_at=dt,
        ingested_at_real=dt,
        supersedes_version_id=None,
        revision_type="creation",
        source_id="s1",
        source_url="u1",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="h",
    )

    neo4j_edges = [
        {
            "subject_id": "A",
            "relation_id": "REL",
            "object_id": "B",
            "valid_from": dt.isoformat(),
            "valid_to": None,
            "fact_version_id": "f1",
        }
    ]
    report = verify_neo4j_parity([fact1], neo4j_edges)
    assert report["status"] == "PASS"
    assert report["edges_verified"] == 1

    with pytest.raises(ParityError, match="Missing in Neo4j"):
        verify_neo4j_parity([fact1], [])


# KGE / alignment / null (W7-2: all 10 hard invariants enforced, 0 skipped)
def test_embeddings_finite():
    import numpy as np

    from kge.contract import SnapshotDataset
    from src.experiments.prod_m2_m3_m4 import train_transe_snapshot

    ds = SnapshotDataset.create("T01", [("p1", "developed_by", "o1"), ("p2", "developed_by", "o2"), ("o1", "partners_with", "o2")])
    model, emb, _ = train_transe_snapshot(ds, seed=13, dimension=8, epochs=5)
    assert np.all(np.isfinite(emb))
    rel_mat = np.asarray(model.relation_embeddings, dtype=np.float64)
    assert np.all(np.isfinite(rel_mat))
    norms = np.linalg.norm(emb, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)


def test_procrustes_is_orthogonal():
    import numpy as np

    from drift.crossfit import _procrustes

    rng = np.random.default_rng(13)
    x = rng.normal(size=(30, 8))
    q_true, _ = np.linalg.qr(rng.normal(size=(8, 8)))
    y = x @ q_true + 0.01 * rng.normal(size=(30, 8))
    q_est, _ca, _cb, diag = _procrustes(x, y)
    assert diag["orthogonality_error"] < 1e-6
    assert np.linalg.norm(q_est.T @ q_est - np.eye(8), ord="fro") < 1e-6


def test_anchor_fit_holdout_disjoint():
    import numpy as np

    from drift.crossfit import stratified_folds

    ents = [f"e_{i:03d}" for i in range(50)]
    buckets = np.array([i % 3 for i in range(50)], dtype=np.int64)
    folds = stratified_folds(ents, buckets, "T01->T02", 5)
    all_idx = set(range(len(ents)))
    for k in range(5):
        hold_idx = {i for i, f in enumerate(folds) if f == k}
        fit_idx = {i for i, f in enumerate(folds) if f != k}
        assert hold_idx.isdisjoint(fit_idx)
        assert (hold_idx | fit_idx) == all_idx


def test_alignment_holdout_diagnostics_exist():
    import numpy as np

    from drift.crossfit import crossfit_distances, stratified_folds

    rng = np.random.default_rng(37)
    n, d = 40, 8
    x = rng.normal(size=(n, d))
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    q_true, _ = np.linalg.qr(rng.normal(size=(d, d)))
    y = x @ q_true + 0.02 * rng.normal(size=(n, d))
    y /= np.linalg.norm(y, axis=1, keepdims=True)
    folds = stratified_folds([f"e_{i}" for i in range(n)], np.zeros(n, dtype=np.int64), "diag", 5)
    dists, diags = crossfit_distances(x, y, folds, 5, require_all_folds_valid=False)
    assert len(dists) == n
    assert len(diags) == 5
    for dg in diags:
        for req_key in ("orthogonality_error", "rank_fraction", "hold_rel_frob", "gap", "valid"):
            assert req_key in dg


def test_null_excludes_target_entity_when_required():
    import numpy as np

    from drift.crossfit import entity_scores

    n = 60
    rng = np.random.default_rng(101)
    delta = rng.uniform(0.05, 0.2, size=n)
    null_a = rng.uniform(0.02, 0.08, size=n)
    null_b = null_a.copy()
    null_b[0] = 50.0  # Extreme perturbation of entity 0's own null value
    buckets = np.zeros(n, dtype=np.int64)

    res_a = entity_scores(delta, null_a, buckets, 10, 1e-4)
    res_b = entity_scores(delta, null_b, buckets, 10, 1e-4)
    # Leave-Target-Out: entity 0's own score MUST be identical when only null[0] changes
    assert np.isclose(res_a["sed_plus"][0], res_b["sed_plus"][0], atol=0.0)


def test_no_nan_inf_in_drift_artifacts():
    import numpy as np

    from drift.crossfit import entity_scores

    n = 60
    rng = np.random.default_rng(13)
    delta = rng.uniform(0.01, 0.3, size=n)
    null_med = rng.uniform(0.01, 0.1, size=n)
    buckets = np.zeros(n, dtype=np.int64)
    res = entity_scores(delta, null_med, buckets, 10, 1e-4)
    avail = np.isfinite(res["sed_plus"])
    assert np.any(avail)
    assert np.all(np.isfinite(res["sed_plus"][avail]))
    assert np.all(np.isfinite(res["signed_excess"][avail]))


# QA / H2 / H3a contracts
def test_ab_same_primary_candidate_universe():
    from kge.contract import SnapshotDataset
    from src.experiments.prod_m2_m3_m4 import _score_model_on_candidates, train_transe_snapshot

    ds_t1 = SnapshotDataset.create("T01", [("p1", "developed_by", "o1"), ("p2", "developed_by", "o2"), ("o1", "partners_with", "o2")])
    model, _, _ = train_transe_snapshot(ds_t1, seed=13, dimension=8, epochs=5)
    cand_seen = ["o1", "o2", "p1", "p2"]
    rr_a = _score_model_on_candidates(model, "p1", ("developed_by",), "o1", cand_seen, set())
    rr_b = _score_model_on_candidates(model, "p1", ("developed_by",), "o1", cand_seen, set())
    assert rr_a == rr_b and rr_a > 0.0


def test_frozen_oov_scoring_rule_exact():
    from kge.contract import SnapshotDataset
    from src.experiments.prod_m2_m3_m4 import _score_arm_a_oov_aware, train_transe_snapshot

    ds = SnapshotDataset.create("T01", [("p1", "developed_by", "o1"), ("p2", "developed_by", "o2")])
    model, _, _ = train_transe_snapshot(ds, seed=13, dimension=8, epochs=5)
    # OOV gold -> exact 0.0
    assert _score_arm_a_oov_aware(model, "p1", ("developed_by",), "o_oov", ["o1", "o2", "o_oov"], set()) == 0.0
    # OOV candidates score -inf and never beat in-vocab gold
    assert _score_arm_a_oov_aware(model, "p1", ("developed_by",), "o1", ["o1", "o_oov_1", "o_oov_2"], set()) == 1.0


def test_c_exact_b_fallback_when_no_path():
    import numpy as np

    from kge.contract import SnapshotDataset
    from src.experiments.prod_m2_m3_m4 import _score_arm_c_for_query, train_transe_snapshot

    triples = [("p1", "developed_by", "o1"), ("p2", "developed_by", "o2")]
    ds = SnapshotDataset.create("T01", triples)
    model, _, _ = train_transe_snapshot(ds, seed=13, dimension=8, epochs=5)
    rr_c, fb, sc1 = _score_arm_c_for_query(
        model, triples, "p1", ("developed_by",), "o1", ["o1", "o2"], set(), return_scores=True
    )
    assert fb is True
    assert 0.0 < rr_c <= 1.0
    # Oracle non-leakage: Arm C score vector must be bit-identical regardless of gold_tail
    _, _, sc2 = _score_arm_c_for_query(
        model, triples, "p1", ("developed_by",), "o2", ["o1", "o2"], set(), return_scores=True
    )
    assert np.array_equal(sc1, sc2)


# Locked-run access
def test_locked_test_not_accessed_before_freeze():
    from pathlib import Path
    import yaml

    proto = yaml.safe_load(Path("configs/protocol_v1.yaml").read_text(encoding="utf-8"))
    if "draft" in str(proto.get("protocol_version", "")).lower():
        access_log = Path("data/locked_test/access_log.jsonl")
        assert not access_log.exists(), "Locked test access_log must not exist before W7 protocol freeze"
