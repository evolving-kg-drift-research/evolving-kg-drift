"""Untrained B5.1a prototypes. Integer vertices use a private, synthetic namespace."""
from __future__ import annotations

import random
from collections import Counter

import numpy as np

from kg_pipeline.hashing import sha256_json


def extension(n: int, delta: dict[str, int], skew: bool, domain: str, *,
              retries: int = 1000) -> tuple[list[tuple[int, str, int]], int]:
    """Counts only. Assign all vertices before filling the rest of each relation."""
    if n < 2 or any(type(v) is not int or v < 0 or v > n*(n-1) for v in delta.values()) or 2*sum(delta.values()) < n:
        raise ValueError("INFEASIBLE")
    if not domain or retries < 0:
        raise ValueError("Missing RNG domain or invalid retry limit")
    rng = random.Random(sha256_json([5131204, domain, skew]))
    labels = [r for r in sorted(delta) for _ in range(delta[r])]
    rng.shuffle(labels)
    ids = list(range(n))
    rng.shuffle(ids)
    tails = ids[1::2] + ([ids[0]] if n % 2 else [])
    edges = list(zip(ids[::2], labels, tails))
    used = set(edges)
    weights = [1/(k+1)**.9 for k in range(n)] if skew else None
    fallback = 0
    cursors: dict[str, int] = {}
    for r in labels[len(edges):]:
        for _ in range(retries):
            h, t = rng.choices(ids, weights=weights, k=2)
            if h != t and (h, r, t) not in used:
                break
        else:
            fallback += 1
            for k in range(cursors.get(r, 0), n*n):
                h, t = divmod(k, n)
                if h != t and (h, r, t) not in used:
                    cursors[r] = k+1
                    break
            else:
                raise RuntimeError("Feasible count but no free pair")
        used.add((h, r, t))
        edges.append((h, r, t))
    if (len(used) != len(edges) or any(h == t for h, _, t in edges)
            or Counter(r for _, r, _ in edges) != Counter(delta)
            or {v for h, _, t in edges for v in (h, t)} != set(ids)):
        raise RuntimeError("Invalid extension")
    return edges, fallback


def relation_shift(base: np.ndarray, later: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Matched relation rows for one validated fold and seed. TransE translations have no centroid."""
    if (base.ndim != 2 or not base.size or base.shape != later.shape or q.shape != (base.shape[1],)*2
            or not all(np.isfinite(m).all() for m in (base, later, q))
            or not np.allclose(q.T @ q, np.eye(len(q)), atol=1e-6, rtol=0)):
        raise ValueError("Unusable relation alignment")
    return np.linalg.norm(later @ q-base, axis=1)


def cross_degree(a: np.ndarray, b: np.ndarray, bucket: np.ndarray) -> float:
    """Cross-sectional diagnostic only. Caller must match one row per entity on the same support."""
    if (a.ndim != 1 or a.shape != b.shape or a.shape != bucket.shape or set(bucket.tolist()) != {0, 1, 2}
            or not np.isfinite(a).all() or not np.isfinite(b).all()):
        raise ValueError("Missing stratum or unmatched support")
    x, y = a.astype(float), b.astype(float)
    for z in (x, y):
        for k in range(3):
            mask = bucket == k
            sd = z[mask].std()
            if sd <= 1e-12:
                raise ValueError("Unidentified cross correlation")
            z[mask] = (z[mask]-z[mask].mean())/sd
    return float(np.corrcoef(x, y)[0, 1])
