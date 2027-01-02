"""Deterministic uncertainty estimators for M2-EXT-P3 r2/r3.

Implements:
- ego_cluster_boot_v1 (MAJ-P0-02 locked primary Tier-2 algorithm)
- Block-level cluster bootstrap (full M^M enumeration when M <= 4, multinomial otherwise)
- Delete-1-block leave-one-out (LOO) stability check
- Exact paired Wilcoxon signed-rank & exact paired sign-flip permutation test (pure stdlib/numpy)
- Strict non-confirmation annotation when n_blocks <= 4
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Sequence
from typing import Any

import numpy as np

from .contracts import (
    BOOTSTRAP_B,
    BOOTSTRAP_SEED,
    EGO_C_MAX,
    MIN_BOOT_DEFINED_FRAC,
    MIN_POSITIVE_CLUSTERS,
    sha256_utf8_hex,
)


def _safe_ratio(num: np.ndarray | float, den: np.ndarray | float) -> np.ndarray:
    num_a = np.asarray(num, dtype=np.float64)
    den_a = np.asarray(den, dtype=np.float64)
    shape = np.broadcast_shapes(num_a.shape, den_a.shape)
    out = np.full(shape, np.nan, dtype=np.float64)
    np.divide(num_a, den_a, out=out, where=(den_a != 0.0) & np.isfinite(den_a) & np.isfinite(num_a))
    return out


def ego_cluster_partition_v1(
    entity_ids: Sequence[str],
    edges: Iterable[tuple[int, int]],
    active_mask: Sequence[bool] | np.ndarray,
    *,
    c_max: int = EGO_C_MAX,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Deterministic capped greedy 1-hop ego-cluster partitioning (ego_cluster_boot_v1).

    Seed order: descending (deg_G0(v), sha256_hex(v)).
    Neighbor order: ascending sha256_hex(u).
    Cap: C_max = 50 (default). Output-blind (uses only G0 structure and entity IDs).
    """
    n = len(entity_ids)
    active = np.asarray(active_mask, dtype=bool)
    if active.shape != (n,):
        raise ValueError(f"active_mask shape {active.shape} != ({n},)")
    if c_max < 1:
        raise ValueError(f"c_max must be >= 1, got {c_max}")

    adj: list[set[int]] = [set() for _ in range(n)]
    edge_pairs: list[tuple[int, int]] = []
    deg_g0 = np.zeros(n, dtype=np.int64)
    for u, v in edges:
        ui, vi = int(u), int(v)
        if not (0 <= ui < n and 0 <= vi < n):
            raise ValueError(f"Edge endpoint out of range: ({ui}, {vi}) for n={n}")
        deg_g0[ui] += 1
        deg_g0[vi] += 1
        edge_pairs.append((ui, vi))
        if ui != vi:
            adj[ui].add(vi)
            adj[vi].add(ui)

    tokens = [sha256_utf8_hex(eid) for eid in entity_ids]
    left = set(int(i) for i in np.flatnonzero(active))
    labels = np.full(n, -1, dtype=np.int64)
    order = sorted(left, key=lambda i: (int(deg_g0[i]), tokens[i]), reverse=True)

    k = 0
    for v in order:
        if v not in left:
            continue
        nbrs = sorted((adj[v] & left) - {v}, key=tokens.__getitem__)[: c_max - 1]
        members = [v, *nbrs]
        for m in members:
            labels[m] = k
        left.difference_update(members)
        k += 1

    if left:
        raise RuntimeError("Unassigned active vertices remained after ego_cluster_partition_v1")

    active_labels = labels[active]
    if k == 0:
        return labels, {
            "algorithm": "ego_cluster_boot_v1",
            "c_max": c_max,
            "K": 0,
            "K_eff": 0.0,
            "sizes": [0.0, 0.0, 0.0, 0.0],
            "vertices": 0,
            "edges_in_target": 0,
            "boundary_edge_fraction": None,
            "sensitivity_recommended": True,
        }

    sizes = np.bincount(active_labels, minlength=k).astype(np.float64)
    k_eff = float((sizes.sum() ** 2) / (sizes @ sizes))
    size_q = [float(x) for x in np.quantile(sizes, [0.0, 0.5, 0.95, 1.0])]

    edges_in_target = 0
    cut_edges = 0
    for u, v in edge_pairs:
        if labels[u] >= 0 and labels[v] >= 0:
            edges_in_target += 1
            if labels[u] != labels[v]:
                cut_edges += 1
    cut_frac = float(cut_edges / edges_in_target) if edges_in_target > 0 else 0.0

    return labels, {
        "algorithm": "ego_cluster_boot_v1",
        "c_max": c_max,
        "K": int(k),
        "K_eff": k_eff,
        "sizes": size_q,
        "vertices": int(active.sum()),
        "edges_in_target": int(edges_in_target),
        "boundary_edge_fraction": cut_frac,
        "sensitivity_recommended": bool(k_eff < 50.0 or cut_frac > 0.75),
    }


def cluster_boot_weights(k: int, *, n_boot: int = BOOTSTRAP_B, seed: int = BOOTSTRAP_SEED) -> np.ndarray:
    """Uniform multinomial cluster multiplicities shape (n_boot, k), deterministic."""
    if k <= 0:
        raise ValueError(f"k must be positive, got {k}")
    rng = np.random.default_rng(seed)
    w = np.empty((n_boot, k), dtype=np.int32)
    step = 64
    for start in range(0, n_boot, step):
        end = min(start + step, n_boot)
        draws = rng.integers(0, k, size=(end - start, k))
        for row_idx in range(end - start):
            w[start + row_idx] = np.bincount(draws[row_idx], minlength=k)
    return w


def summarize_bootstrap(
    draws: np.ndarray,
    *,
    expected_b: int | None = None,
    support_clusters: int | None = None,
    min_defined_frac: float = MIN_BOOT_DEFINED_FRAC,
    min_positive_clusters: int = MIN_POSITIVE_CLUSTERS,
) -> dict[str, Any]:
    """Fail-closed 95% CI summary from bootstrap draws."""
    arr = np.asarray(draws, dtype=np.float64)
    total = int(arr.size)
    finite = arr[np.isfinite(arr)]
    n_def = int(finite.size)
    n_undef = total - n_def

    flags: list[str] = []
    if total == 0 or n_def < 2:
        flags.append("UNDEFINED")
    if expected_b is not None and total != expected_b:
        flags.append("BOOTSTRAP_COUNT_MISMATCH")
    if support_clusters is not None:
        if total == 0 or (n_def / total) < min_defined_frac:
            flags.append("UNSTABLE_CLUSTER_SUPPORT")
        if support_clusters < min_positive_clusters:
            flags.append("UNSTABLE_CLUSTER_SUPPORT")

    ok = len(flags) == 0
    return {
        "n_total": total,
        "n_defined": n_def,
        "n_undefined": n_undef,
        "support_clusters": int(support_clusters) if support_clusters is not None else None,
        "ci95": [float(x) for x in np.quantile(finite, [0.025, 0.975])] if ok else None,
        "se": float(np.std(finite, ddof=1)) if ok else None,
        "flag": flags[0] if flags else None,
        "flags": sorted(set(flags)),
    }


def ego_ratio_bootstrap(
    cluster_num: np.ndarray,
    cluster_den: np.ndarray,
    *,
    support_clusters: int,
    n_boot: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
    weights: np.ndarray | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Ratio-of-sums cluster bootstrap over K ego clusters (never unweighted mean of ratios)."""
    num = np.asarray(cluster_num, dtype=np.float64)
    den = np.asarray(cluster_den, dtype=np.float64)
    if num.ndim != 1 or num.shape != den.shape:
        raise ValueError(f"cluster_num/den must be matching 1D arrays, got {num.shape} vs {den.shape}")
    k = num.shape[0]
    if k == 0:
        empty = np.full(n_boot, np.nan, dtype=np.float64)
        return empty, summarize_bootstrap(empty, expected_b=n_boot, support_clusters=0)
    w = weights if weights is not None else cluster_boot_weights(k, n_boot=n_boot, seed=seed)
    if w.shape != (n_boot, k):
        raise ValueError(f"weights shape {w.shape} != ({n_boot}, {k})")
    boot_num = w @ num
    boot_den = w @ den
    draws = _safe_ratio(boot_num, boot_den)
    return draws, summarize_bootstrap(draws, expected_b=n_boot, support_clusters=support_clusters)


def block_ratio_bootstrap(
    block_num: np.ndarray,
    block_den: np.ndarray,
    *,
    n_boot: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Tier-1 block-level ratio-of-sums bootstrap.

    Uses exact M^M enumeration when M <= 4 (e.g., 4^4 = 256 for eval blocks 12..15),
    otherwise multinomial resampling of intact blocks (B = 4096).
    ALWAYS marks n_blocks <= 4 as descriptive-only / insufficient for confirmation.
    """
    num = np.asarray(block_num, dtype=np.float64)
    den = np.asarray(block_den, dtype=np.float64)
    if num.ndim != 1 or num.shape != den.shape:
        raise ValueError(f"block_num/den must be matching 1D arrays, got {num.shape} vs {den.shape}")
    m = num.shape[0]
    if m == 0:
        return {
            "point": None,
            "n_blocks": 0,
            "method": "none",
            "per_block": [],
            "loo": [],
            "ci": summarize_bootstrap(np.array([], dtype=np.float64)),
            "four_blocks_insufficient_for_confirmation": True,
            "confirmation_allowed": False,
        }

    total_num = float(np.sum(num))
    total_den = float(np.sum(den))
    point = float(_safe_ratio(total_num, total_den))
    per_block = [float(x) if np.isfinite(x) else None for x in _safe_ratio(num, den)]
    loo = (
        [float(x) if np.isfinite(x) else None for x in _safe_ratio(total_num - num, total_den - den)]
        if m >= 2
        else []
    )

    if m <= 4:
        method = f"exact_enumeration_{m}^{m}"
        combos = np.array(list(itertools.product(range(m), repeat=m)), dtype=np.int64)
        draws = _safe_ratio(num[combos].sum(axis=1), den[combos].sum(axis=1))
        expected_b = m**m
    else:
        method = "multinomial_block_bootstrap"
        w = np.random.default_rng(seed).multinomial(m, [1.0 / m] * m, size=n_boot).astype(np.float64)
        draws = _safe_ratio(w @ num, w @ den)
        expected_b = n_boot

    ci = summarize_bootstrap(draws, expected_b=expected_b)
    return {
        "point": point if math.isfinite(point) else None,
        "n_blocks": int(m),
        "method": method,
        "per_block": per_block,
        "loo": loo,
        "ci": ci,
        "four_blocks_insufficient_for_confirmation": bool(m <= 4),
        "confirmation_allowed": False,
        "note": (
            "Descriptive stability only: <= 4 blocks cannot provide valid asymptotic 95% coverage "
            "or confirmatory evidence."
            if m <= 4
            else "Block-level bootstrap preserves intra-block RNG correlation."
        ),
    }


def block_mean_bootstrap(
    values_by_block: np.ndarray,
    *,
    n_boot: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Convenience wrapper for paired block-level mean differences."""
    arr = np.asarray(values_by_block, dtype=np.float64)
    if arr.ndim != 1:
        raise ValueError(f"values_by_block must be 1D, got shape {arr.shape}")
    return block_ratio_bootstrap(arr, np.ones_like(arr), n_boot=n_boot, seed=seed)


def exact_paired_permutation_pvalue(diffs: Sequence[float] | np.ndarray) -> dict[str, Any]:
    """Exact two-sided paired sign-flip permutation test (for M <= 16 blocks)."""
    d = np.asarray(diffs, dtype=np.float64)
    d = d[np.isfinite(d)]
    m = int(d.size)
    if m == 0:
        return {"n_blocks": 0, "obs_mean": None, "p_two_sided": None, "min_attainable_p": None}
    obs = abs(float(np.mean(d)))
    if m <= 16:
        signs = np.array(list(itertools.product((-1.0, 1.0), repeat=m)), dtype=np.float64)
        means = np.abs((signs @ d) / m)
        p_val = float(np.mean(means >= obs - 1e-15))
        min_p = float(2.0 / (2**m))
        method = "exact_sign_flip"
    else:
        rng = np.random.default_rng(BOOTSTRAP_SEED)
        signs = rng.choice((-1.0, 1.0), size=(BOOTSTRAP_B, m))
        means = np.abs((signs @ d) / m)
        p_val = float((1 + np.sum(means >= obs - 1e-15)) / (BOOTSTRAP_B + 1))
        min_p = float(1.0 / (BOOTSTRAP_B + 1))
        method = "mc_sign_flip"
    return {
        "n_blocks": m,
        "method": method,
        "obs_mean": float(np.mean(d)),
        "p_two_sided": p_val,
        "min_attainable_p": min_p,
        "four_blocks_insufficient_for_confirmation": bool(m <= 4),
    }


def exact_wilcoxon_signed_rank(diffs: Sequence[float] | np.ndarray) -> dict[str, Any]:
    """Two-sided Wilcoxon signed-rank test with mid-rank ties and exact null for n_nonzero <= 16."""
    d = np.asarray(diffs, dtype=np.float64)
    d = d[np.isfinite(d)]
    nz = d[np.abs(d) > 1e-15]
    n = int(nz.size)
    if n == 0:
        return {"n_nonzero": 0, "w_plus": 0.0, "p_two_sided": None, "min_attainable_p": None}

    abs_nz = np.abs(nz)
    order = np.argsort(abs_nz, kind="mergesort")
    sorted_abs = abs_nz[order]
    ranks = np.empty(n, dtype=np.float64)
    i = 0
    while i < n:
        j = i + 1
        while j < n and abs(sorted_abs[j] - sorted_abs[i]) <= 1e-15:
            j += 1
        mid_rank = 0.5 * ((i + 1) + j)
        ranks[order[i:j]] = mid_rank
        i = j

    w_plus = float(np.sum(ranks[nz > 0.0]))
    w_total = float(np.sum(ranks))
    obs_dev = abs(w_plus - 0.5 * w_total)

    if n <= 16:
        signs = np.array(list(itertools.product((0.0, 1.0), repeat=n)), dtype=np.float64)
        w_null = signs @ ranks
        p_val = float(np.mean(np.abs(w_null - 0.5 * w_total) >= obs_dev - 1e-15))
        min_p = float(2.0 / (2**n))
        method = "exact_signed_rank"
    else:
        rng = np.random.default_rng(BOOTSTRAP_SEED)
        signs = rng.choice((0.0, 1.0), size=(BOOTSTRAP_B, n))
        w_null = signs @ ranks
        p_val = float((1 + np.sum(np.abs(w_null - 0.5 * w_total) >= obs_dev - 1e-15)) / (BOOTSTRAP_B + 1))
        min_p = float(1.0 / (BOOTSTRAP_B + 1))
        method = "mc_signed_rank"

    return {
        "n_nonzero": n,
        "method": method,
        "w_plus": w_plus,
        "w_total": w_total,
        "p_two_sided": p_val,
        "min_attainable_p": min_p,
        "four_blocks_insufficient_for_confirmation": bool(len(d) <= 4),
    }
