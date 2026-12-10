"""S4-S6 pure functions: cross-fitted Procrustes distances, null bucket merging, SED+ with leave-target-out.

Hardened to unify PDF Gate C diagnostics (||Q^T Q - I||_F / d), fail-closed ZERO_MAD and
norm_floor guards, explicit centered vs affine cosine estimands, optional post-Procrustes
euclidean_l2 distance sensitivity, and optional scale/null sensitivity estimators
(Rousseeuw & Croux 1993 Q_n scale; log-degree conditional kNN null).
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence

import numpy as np

BUCKETS = ((0, 2), (3, 5), (6, 10**9))
MAD_FACTOR = 1.4826
QN_CONSISTENCY_FACTOR = 2.21914


def degree_bucket(degree: int) -> int:
    for index, (lo, hi) in enumerate(BUCKETS):
        if lo <= degree <= hi:
            return index
    raise ValueError(f"degree {degree} outside the registered buckets")


def stratified_folds(entities: Sequence[str], buckets: Sequence[int], salt: str, k: int) -> np.ndarray:
    """Fold index per entity: inside each bucket, rank by hash and take rank mod k (deterministic, stratified)."""
    folds = np.zeros(len(entities), dtype=int)
    for bucket in sorted(set(buckets)):
        members = [i for i, b in enumerate(buckets) if b == bucket]
        members.sort(key=lambda i: hashlib.sha256(f"s5-fold|{salt}|{entities[i]}".encode()).hexdigest())
        for rank, i in enumerate(members):
            folds[i] = rank % k
    return folds


def _procrustes(a_fit: np.ndarray, b_fit: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, float]]:
    ca, cb = a_fit.mean(axis=0), b_fit.mean(axis=0)
    u, s, vt = np.linalg.svd((b_fit - cb).T @ (a_fit - ca))
    q = u @ vt
    tolerance = s.max() * max(a_fit.shape) * np.finfo(float).eps if s.size else 0.0
    rank = int(np.sum(s > tolerance))
    d = q.shape[0]
    full = min(a_fit.shape[1], a_fit.shape[0] - 1)
    diff = q.T @ q - np.eye(d)
    # PDF eq. (24): normalized Frobenius orthogonality error ||Q^T Q - I_d||_F / d
    orth_frob_norm = float(np.linalg.norm(diff, ord="fro") / d) if d > 0 else 0.0
    return q, ca, cb, {
        "orthogonality_error": orth_frob_norm,
        "max_entry_orthogonality_error": float(np.abs(diff).max()) if diff.size else 0.0,
        "rank_fraction": rank / full if full > 0 else 0.0,
    }


def _cosine_distance(x: np.ndarray, y: np.ndarray, norm_floor: float = 1e-12) -> np.ndarray:
    """Compute clamped 1 - cosine(x, y), failing closed to NaN when either vector norm < norm_floor."""
    nx = np.linalg.norm(x, axis=1)
    ny = np.linalg.norm(y, axis=1)
    valid = np.isfinite(nx) & np.isfinite(ny) & (nx >= norm_floor) & (ny >= norm_floor)
    out = np.full(x.shape[0], np.nan, dtype=np.float64)
    if np.any(valid):
        cos = np.sum((x[valid] / nx[valid, None]) * (y[valid] / ny[valid, None]), axis=1)
        out[valid] = np.maximum(0.0, 1.0 - np.clip(cos, -1.0, 1.0))
    return out


def _euclidean_distance(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Compute row-wise Euclidean L2 distance ||x - y||_2, failing closed to NaN on non-finite rows."""
    valid = np.all(np.isfinite(x), axis=1) & np.all(np.isfinite(y), axis=1)
    out = np.full(x.shape[0], np.nan, dtype=np.float64)
    if np.any(valid):
        out[valid] = np.linalg.norm(x[valid] - y[valid], axis=1)
    return out


def crossfit_distances(
    a: np.ndarray,
    b: np.ndarray,
    folds: np.ndarray,
    k: int,
    max_orthogonality_error: float = 1e-6,
    min_rank_fraction: float = 0.90,
    max_gap: float = 0.65,
    *,
    cosine_estimand: str = "centered",
    distance_metric: str = "cosine",
    norm_floor: float = 1e-12,
) -> tuple[np.ndarray, list[dict[str, object]]]:
    """Per-row distance of ``b`` aligned onto ``a``, each row measured by a fit that excludes its own fold.

    Primary uses ``distance_metric="cosine"`` with ``cosine_estimand="centered"``.
    Supports ``cosine_estimand`` in ``{"centered", "affine"}`` and ``distance_metric`` in
    ``{"cosine", "euclidean_l2"}`` for pre-specified sensitivity analysis. Rows of a fold whose fit
    fails a diagnostic or vectors failing finite/norm checks get NaN (fail-closed).
    """
    if cosine_estimand not in ("centered", "affine"):
        raise ValueError(f"Unsupported cosine_estimand: {cosine_estimand!r} (expected 'centered' or 'affine')")
    if distance_metric not in ("cosine", "euclidean_l2"):
        raise ValueError(f"Unsupported distance_metric: {distance_metric!r} (expected 'cosine' or 'euclidean_l2')")
    if not np.isfinite(norm_floor) or norm_floor <= 0.0:
        raise ValueError("norm_floor must be positive and finite")

    out = np.full(a.shape[0], np.nan)
    diagnostics: list[dict[str, object]] = []
    for fold in range(k):
        hold, fit = np.where(folds == fold)[0], np.where(folds != fold)[0]
        finite_fit = np.all(np.isfinite(a[fit]), axis=1) & np.all(np.isfinite(b[fit]), axis=1)
        fit = fit[finite_fit]
        if len(hold) == 0 or len(fit) < 2:
            diagnostics.append({"fold": fold, "valid": False, "reason": "EMPTY_FOLD_OR_FIT"})
            continue
        q, ca, cb, geo = _procrustes(a[fit], b[fit])
        if cosine_estimand == "centered":
            a_fit_al, b_fit_al = a[fit] - ca, (b[fit] - cb) @ q
            a_hold_al, b_hold_al = a[hold] - ca, (b[hold] - cb) @ q
        else:
            a_fit_al, b_fit_al = a[fit], (b[fit] - cb) @ q + ca
            a_hold_al, b_hold_al = a[hold], (b[hold] - cb) @ q + ca

        if distance_metric == "cosine":
            fit_dist = _cosine_distance(a_fit_al, b_fit_al, norm_floor=norm_floor)
            hold_dist = _cosine_distance(a_hold_al, b_hold_al, norm_floor=norm_floor)
        else:
            fit_dist = _euclidean_distance(a_fit_al, b_fit_al)
            hold_dist = _euclidean_distance(a_hold_al, b_hold_al)
        fit_med = float(np.nanmedian(fit_dist)) if np.any(np.isfinite(fit_dist)) else float("nan")
        hold_med = float(np.nanmedian(hold_dist)) if np.any(np.isfinite(hold_dist)) else float("nan")
        gap = hold_med - fit_med
        reasons = []
        if geo["orthogonality_error"] > max_orthogonality_error:
            reasons.append("ORTHOGONALITY")
        if geo["rank_fraction"] < min_rank_fraction:
            reasons.append("RANK")
        if not np.isfinite(gap) or gap > max_gap:
            reasons.append("FIT_HOLDOUT_GAP")
        diagnostics.append({
            "fold": fold,
            "valid": not reasons,
            "reason": ",".join(reasons) or None,
            "gap": gap,
            "fit_median": fit_med,
            "hold_median": hold_med,
            "cosine_estimand": cosine_estimand,
            "distance_metric": distance_metric,
            **geo,
        })
        if not reasons:
            out[hold] = hold_dist
    return out, diagnostics


def merged_groups(counts: Mapping[int, int], support: int) -> dict[int, tuple[int, ...]]:
    """Merge buckets whose reference (count - 1 after leave-target-out) is below ``support``.

    A sparse bucket merges with the adjacent bucket holding more entities (tie: left), repeating until every group
    has count - 1 >= support or only one group remains.
    """
    groups: list[list[int]] = [[b] for b in sorted(counts)]
    size = lambda g: sum(counts[b] for b in g)  # noqa: E731
    while len(groups) > 1:
        sparse = [i for i, g in enumerate(groups) if size(g) - 1 < support]
        if not sparse:
            break
        i = min(sparse, key=lambda j: size(groups[j]))
        left, right = i - 1, i + 1
        if left >= 0 and (right >= len(groups) or size(groups[left]) >= size(groups[right])):
            groups[left] += groups.pop(i)
        else:
            groups[i] += groups.pop(right)
    return {b: tuple(g) for g in groups for b in g}


def rouss_qn_scale(values: np.ndarray) -> float:
    """Rousseeuw & Croux (1993) Q_n robust scale estimator (50% breakdown, 82% Gaussian efficiency, asymmetry-safe)."""
    arr = np.asarray(values, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 2:
        return float("nan")
    i_idx, j_idx = np.triu_indices(n, k=1)
    diffs = np.abs(arr[i_idx] - arr[j_idx])
    h = n // 2 + 1
    k = h * (h - 1) // 2
    kth = float(np.partition(diffs, k - 1)[k - 1])
    # Small-sample consistency correction factor d_n from Rousseeuw & Croux (1993)
    if n <= 9:
        dn_table = {2: 0.399, 3: 0.994, 4: 0.512, 5: 0.844, 6: 0.611, 7: 0.857, 8: 0.669, 9: 0.872}
        dn = dn_table[n]
    elif n % 2 == 1:
        dn = n / (n + 1.4)
    else:
        dn = n / (n + 3.8)
    return QN_CONSISTENCY_FACTOR * dn * kth


def entity_scores(
    delta: np.ndarray,
    null_value: np.ndarray,
    buckets: np.ndarray,
    support: int,
    eps: float,
    *,
    mad_threshold: float = 1e-12,
) -> dict[str, np.ndarray]:
    """Signed excess and SED+ per entity against a leave-target-out reference inside its (merged) bucket.

    Fails closed (SED+ = NaN) whenever reference support < ``support`` or MAD < ``mad_threshold``
    so ``eps`` can never artificially amplify a degenerate zero-MAD bucket.
    """
    n = len(delta)
    available = np.isfinite(delta) & np.isfinite(null_value)
    counts = {int(b): int(np.sum((buckets == b) & available)) for b in np.unique(buckets)}
    groups = merged_groups(counts, support)
    excess = np.full(n, np.nan)
    sed = np.full(n, np.nan)
    ref_median = np.full(n, np.nan)
    ref_mad = np.full(n, np.nan)
    group_id = np.full(n, -1)
    reasons = np.full(n, "", dtype=object)

    for i in range(n):
        if not available[i]:
            reasons[i] = "INPUT_UNAVAILABLE"
            continue
        members = [j for j in range(n) if available[j] and groups[int(buckets[j])] == groups[int(buckets[i])] and j != i]
        group_id[i] = min(groups[int(buckets[i])])
        if len(members) < support:
            reasons[i] = "INSUFFICIENT_SUPPORT"
            continue
        ref = null_value[members]
        median = float(np.median(ref))
        mad = float(np.median(np.abs(ref - median)))
        ref_median[i], ref_mad[i] = median, mad
        excess[i] = delta[i] - median
        if mad < mad_threshold:
            reasons[i] = "ZERO_MAD"
            continue
        sed[i] = max(0.0, excess[i]) / (MAD_FACTOR * mad + eps)
    return {
        "signed_excess": excess,
        "sed_plus": sed,
        "reference_median": ref_median,
        "reference_mad": ref_mad,
        "group": group_id,
        "unavailable_reason": reasons,
    }


def entity_scores_knn(
    delta: np.ndarray,
    null_value: np.ndarray,
    degrees: np.ndarray,
    *,
    k_neighbors: int = 50,
    eps: float = 1e-4,
    mad_threshold: float = 1e-12,
    scale_estimator: str = "mad",
) -> dict[str, np.ndarray]:
    """Conditional kNN leave-target-out null calibration in log(1 + degree) space (PDF §3.2.4 fallback).

    Eliminates hard bucket-boundary jumps when hub degrees span wide ranges (e.g., 6..150).
    Supports ``scale_estimator`` in ``{"mad", "qn"}`` for sensitivity analysis.
    """
    if scale_estimator not in ("mad", "qn"):
        raise ValueError(f"Unsupported scale_estimator: {scale_estimator!r}")
    if k_neighbors <= 0:
        raise ValueError("k_neighbors must be positive")

    n = len(delta)
    log_deg = np.log1p(np.asarray(degrees, dtype=np.float64))
    available = np.isfinite(delta) & np.isfinite(null_value) & np.isfinite(log_deg)
    avail_idx = np.flatnonzero(available)

    excess = np.full(n, np.nan)
    sed = np.full(n, np.nan)
    ref_median = np.full(n, np.nan)
    ref_scale = np.full(n, np.nan)
    reasons = np.full(n, "", dtype=object)

    for i in range(n):
        if not available[i]:
            reasons[i] = "INPUT_UNAVAILABLE"
            continue
        others = avail_idx[avail_idx != i]
        if len(others) < k_neighbors:
            reasons[i] = "INSUFFICIENT_SUPPORT"
            continue
        # Deterministic tie-breaking by index after distance in log(1 + degree)
        dists = np.abs(log_deg[others] - log_deg[i])
        order = np.lexsort((others, dists))[:k_neighbors]
        ref = null_value[others[order]]
        median = float(np.median(ref))
        if scale_estimator == "mad":
            mad = float(np.median(np.abs(ref - median)))
            scale = MAD_FACTOR * mad
            degenerate = mad < mad_threshold
        else:
            scale = rouss_qn_scale(ref)
            degenerate = not np.isfinite(scale) or scale < mad_threshold
        ref_median[i] = median
        ref_scale[i] = scale
        excess[i] = delta[i] - median
        if degenerate:
            reasons[i] = "ZERO_SCALE"
            continue
        sed[i] = max(0.0, excess[i]) / (scale + eps)

    return {
        "signed_excess": excess,
        "sed_plus": sed,
        "reference_median": ref_median,
        "reference_scale": ref_scale,
        "unavailable_reason": reasons,
    }
