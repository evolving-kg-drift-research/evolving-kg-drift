from __future__ import annotations

import numpy as np
import pytest

from drift.crossfit import (
    crossfit_distances,
    degree_bucket,
    entity_scores,
    entity_scores_knn,
    merged_groups,
    rouss_qn_scale,
    stratified_folds,
)


def test_degree_bucket_edges() -> None:
    assert [degree_bucket(d) for d in (1, 2, 3, 5, 6, 40)] == [0, 0, 1, 1, 2, 2]


def test_folds_are_stratified_deterministic_and_balanced() -> None:
    ents = [f"e{i}" for i in range(100)]
    buckets = [0] * 70 + [1] * 20 + [2] * 10
    folds = stratified_folds(ents, buckets, "T01->T02", 5)
    assert (folds == stratified_folds(ents, buckets, "T01->T02", 5)).all()
    for b, size in ((0, 14), (1, 4), (2, 2)):
        assert all(int(np.sum((folds == f) & (np.array(buckets) == b))) == size for f in range(5))


def test_crossfit_recovers_a_rotation_and_flags_unrelated_matrices() -> None:
    rng = np.random.default_rng(0)
    a = rng.normal(size=(200, 12))
    q, _ = np.linalg.qr(rng.normal(size=(12, 12)))
    folds = stratified_folds([f"e{i}" for i in range(200)], [0] * 200, "t", 5)
    dist, diag = crossfit_distances(a, a @ q.T + 2.0, folds, 5)
    assert np.nanmax(dist) < 1e-9 and all(d["valid"] for d in diag)
    noise_dist, noise_diag = crossfit_distances(a, rng.normal(size=a.shape), folds, 5)
    assert np.nanmedian(noise_dist) > 0.5 and len(noise_diag) == 5


def test_rank_deficient_fit_makes_entities_unavailable() -> None:
    a = np.random.default_rng(1).normal(size=(12, 40))
    folds = np.array([0, 1] * 6)
    dist, diag = crossfit_distances(a, a.copy(), folds, 2, min_rank_fraction=1.01)
    assert np.isnan(dist).all() and all("RANK" in str(d["reason"]) for d in diag)


def test_merge_rule_merges_sparse_bucket_with_larger_neighbour_tie_left() -> None:
    # 20 -> merges left into bucket 1 (50 entities, reference 49 < 50) -> still sparse -> merges left into bucket 0
    assert merged_groups({0: 200, 1: 30, 2: 20}, 50) == {0: (0, 1, 2), 1: (0, 1, 2), 2: (0, 1, 2)}
    assert merged_groups({0: 200, 1: 30, 2: 70}, 50) == {0: (0, 1), 1: (0, 1), 2: (2,)}   # larger neighbour is on the left
    assert merged_groups({0: 60, 1: 30, 2: 200}, 50) == {0: (0,), 1: (1, 2), 2: (1, 2)}   # larger neighbour is on the right
    assert merged_groups({0: 200, 1: 200, 2: 200}, 50) == {0: (0,), 1: (1,), 2: (2,)}
    only_left = merged_groups({0: 100, 1: 10, 2: 100}, 50)
    assert only_left[1] == (0, 1)                        # tie between neighbours -> left
    assert merged_groups({0: 10, 1: 10, 2: 10}, 50) == {0: (0, 1, 2), 1: (0, 1, 2), 2: (0, 1, 2)}


def test_scores_use_leave_target_out_and_zero_below_null() -> None:
    rng = np.random.default_rng(2)
    null = rng.normal(0.5, 0.02, 300)
    delta = null.copy()
    delta[0] = 0.9                                       # strong outlier
    delta[1] = 0.2                                       # below the null: SED+ must be exactly 0
    s = entity_scores(delta, null, np.zeros(300, dtype=int), support=50, eps=1e-4)
    assert s["sed_plus"][0] > 5 and s["sed_plus"][1] == 0.0 and s["signed_excess"][1] < 0
    # the target is excluded from its own reference: changing its own null value does not change its reference
    null2 = null.copy()
    null2[0] = 5.0
    s2 = entity_scores(delta, null2, np.zeros(300, dtype=int), support=50, eps=1e-4)
    assert s["reference_median"][0] == s2["reference_median"][0]


def test_entity_unavailable_when_support_cannot_be_met() -> None:
    s = entity_scores(np.full(30, 0.5), np.full(30, 0.5), np.zeros(30, dtype=int), support=50, eps=1e-4)
    assert np.isnan(s["sed_plus"]).all()
    assert all(r == "INSUFFICIENT_SUPPORT" for r in s["unavailable_reason"])


def test_zero_mad_fails_closed_instead_of_epsilon_amplification() -> None:
    """When reference MAD < mad_threshold, SED+ must remain NaN (ZERO_MAD), never amplified by eps."""
    delta = np.full(60, 0.8)
    null = np.full(60, 0.2)  # exact constant null -> MAD = 0
    s = entity_scores(delta, null, np.zeros(60, dtype=int), support=50, eps=1e-4, mad_threshold=1e-12)
    assert np.isnan(s["sed_plus"]).all()
    assert all(r == "ZERO_MAD" for r in s["unavailable_reason"])
    np.testing.assert_allclose(s["signed_excess"], 0.6, atol=1e-12)


def test_crossfit_norm_floor_and_affine_vs_centered_estimand() -> None:
    """Verify norm_floor fail-closed behavior and explicit centered vs affine divergence under mean shift."""
    rng = np.random.default_rng(7)
    base = rng.normal(size=(100, 6))
    # Mean-shifted target where all points live far from the origin
    shifted_a = base + 20.0
    shifted_b = base.copy()
    # Perturb the first row orthogonally around the mean
    shifted_a[0] = shifted_a[1:].mean(axis=0) + np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    shifted_b[0] = shifted_b[1:].mean(axis=0) + np.array([0.0, 1.0, 0.0, 0.0, 0.0, 0.0])

    folds = stratified_folds([f"e{i}" for i in range(100)], [0] * 100, "shift", 5)
    d_cent, diag_c = crossfit_distances(shifted_a, shifted_b, folds, 5, cosine_estimand="centered")
    d_aff, diag_a = crossfit_distances(shifted_a, shifted_b, folds, 5, cosine_estimand="affine")
    assert all(d["valid"] for d in diag_c) and all(d["valid"] for d in diag_a)
    # Orthogonal centered perturbation gives ~1.0 under centered cosine, but tiny angle under affine shift (+20)
    assert d_cent[0] > 0.8 and d_aff[0] < 0.02

    # Zero-norm target vector after centering must fail closed to NaN
    a_zero = base.copy()
    fold0_mask = folds == 0
    fit_mean = a_zero[~fold0_mask].mean(axis=0)
    first_hold = int(np.flatnonzero(fold0_mask)[0])
    a_zero[first_hold] = fit_mean
    d_floor, _ = crossfit_distances(a_zero, a_zero.copy(), folds, 5, norm_floor=1e-9)
    assert np.isnan(d_floor[first_hold])


def test_orthogonality_error_uses_normalized_frobenius_pdf_eq24() -> None:
    rng = np.random.default_rng(11)
    a = rng.normal(size=(80, 8))
    folds = stratified_folds([f"e{i}" for i in range(80)], [0] * 80, "orth", 4)
    _, diag = crossfit_distances(a, a.copy(), folds, 4)
    for d in diag:
        assert d["valid"]
        assert float(d["orthogonality_error"]) <= 1e-12
        assert "max_entry_orthogonality_error" in d


def test_knn_null_and_qn_scale_sensitivity() -> None:
    rng = np.random.default_rng(42)
    # Q_n matches Gaussian sigma (~1.0) even with 20% extreme outliers
    clean = rng.normal(0.0, 1.0, size=400)
    contaminated = clean.copy()
    contaminated[:80] = 1000.0
    assert 0.85 < rouss_qn_scale(clean) < 1.15
    assert 0.85 < rouss_qn_scale(contaminated) < 1.50

    # Conditional kNN LTO null separates high-degree low-noise hub from low-degree high-noise tail
    degrees = np.concatenate([np.full(80, 2), np.full(80, 50)])
    null_vals = np.concatenate([rng.normal(0.45, 0.03, 80), rng.normal(0.10, 0.01, 80)])
    delta = null_vals.copy()
    delta[80] = 0.25  # huge drift for a deg=50 hub (null=0.10), though below deg=2 noise (0.45)!

    res_mad = entity_scores_knn(delta, null_vals, degrees, k_neighbors=50, eps=1e-4, scale_estimator="mad")
    res_qn = entity_scores_knn(delta, null_vals, degrees, k_neighbors=50, eps=1e-4, scale_estimator="qn")
    assert res_mad["sed_plus"][80] > 5.0 and res_qn["sed_plus"][80] > 5.0
    # LTO check: altering hub 80's own null does not alter its reference median
    null_alt = null_vals.copy()
    null_alt[80] = 1.9
    res_alt = entity_scores_knn(delta, null_alt, degrees, k_neighbors=50, eps=1e-4, scale_estimator="mad")
    assert res_mad["reference_median"][80] == res_alt["reference_median"][80]


def test_crossfit_euclidean_l2_sensitivity_and_radial_shift() -> None:
    """Verify euclidean_l2 sensitivity: rotation/translation invariance, radial sensitivity, fail-closed."""
    rng = np.random.default_rng(19)
    a = rng.normal(size=(150, 8))
    q, _ = np.linalg.qr(rng.normal(size=(8, 8)))
    folds = stratified_folds([f"e{i}" for i in range(150)], [0] * 150, "l2", 5)

    dist_rot, diag_rot = crossfit_distances(a, a @ q.T + 2.0, folds, 5, distance_metric="euclidean_l2")
    assert np.nanmax(dist_rot) < 1e-9
    assert all(d["valid"] and d["distance_metric"] == "euclidean_l2" for d in diag_rot)

    # Translation invariance: centered and affine coordinates yield identical Euclidean L2 distances
    b_noisy = a @ q.T + 5.0 + rng.normal(0.0, 0.05, size=a.shape)
    l2_cent, _ = crossfit_distances(a, b_noisy, folds, 5, cosine_estimand="centered", distance_metric="euclidean_l2")
    l2_aff, _ = crossfit_distances(a, b_noisy, folds, 5, cosine_estimand="affine", distance_metric="euclidean_l2")
    np.testing.assert_allclose(l2_cent, l2_aff, atol=1e-12)

    # Radial scaling along the same ray: cosine ~ 0, but euclidean_l2 captures radial shift
    b_radial = a.copy()
    fold0_mask = folds == 0
    fit_mean = a[~fold0_mask].mean(axis=0)
    idx0 = int(np.flatnonzero(fold0_mask)[0])
    b_radial[idx0] = fit_mean + 3.0 * (a[idx0] - fit_mean)
    d_cos, _ = crossfit_distances(a, b_radial, folds, 5, cosine_estimand="centered", distance_metric="cosine")
    d_l2, _ = crossfit_distances(a, b_radial, folds, 5, cosine_estimand="centered", distance_metric="euclidean_l2")
    assert d_cos[idx0] < 1e-9 and d_l2[idx0] > 0.5

    # Non-finite row fails closed to NaN; invalid metric raises ValueError
    b_nan = a.copy()
    b_nan[idx0, 0] = np.nan
    d_nan, _ = crossfit_distances(a, b_nan, folds, 5, distance_metric="euclidean_l2")
    assert np.isnan(d_nan[idx0])
    with pytest.raises(ValueError, match="Unsupported distance_metric"):
        crossfit_distances(a, a.copy(), folds, 5, distance_metric="l1")
