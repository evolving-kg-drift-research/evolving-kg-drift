"""Independent A1 inputs and exact order statistics. No Dev runner dispatch."""

from __future__ import annotations

import json
import hashlib
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import run_a1_screening as a
from run_a1_screening import require

Graph = dict[str, Any]
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/ext_20261221_v1"
SETS = ("WN18RR", "FACT", "RELATION")
ARMS = ("base", "retrain", "random", "degree", "iv_random", "iv_degree")


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def dump(path: Path, obj: Any) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, sort_keys=True, allow_nan=False, indent=2)


def write_checkpoint(dest: Path, binding: str, arrays: dict[str, np.ndarray]) -> None:
    path = dest.with_suffix(".npz")
    require(
        all(v.dtype != object and np.isfinite(v).all() for v in arrays.values()),
        "invalid checkpoint",
    )
    with path.open("xb") as f:
        np.savez(f, **arrays)
    dump(dest.with_suffix(".json"), dict(binding=binding, sha256=sha(path)))


def read_checkpoint(dest: Path, binding: str) -> dict[str, np.ndarray]:
    path = dest.with_suffix(".npz")
    record = json.loads(dest.with_suffix(".json").read_bytes())
    require(
        record == dict(binding=binding, sha256=sha(path)),
        "checkpoint binding/hash mismatch",
    )
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def graph(rows: list[tuple[str, str, str]]) -> Graph:
    require(
        bool(rows)
        and all(
            len(e) == 3 and all(v.strip() and v == v.strip() for v in e) for e in rows
        ),
        "malformed triples",
    )
    require(len(set(rows)) == len(rows), "duplicate triples")
    degrees = Counter(x for h, _, t in rows for x in (h, t))
    ids = sorted(degrees)
    rels = sorted({r for _, r, _ in rows})
    return dict(
        entities=ids,
        relations={r: i for i, r in enumerate(rels)},
        triples=sorted(rows),
        degree=[degrees[x] for x in ids],
    )


def allocate(counts: dict[str, int]) -> dict[str, int]:
    total = sum(counts.values())
    target = (total + 9) // 10
    out = {r: n * target // total for r, n in counts.items()}
    order = sorted(out, key=lambda r: (-(counts[r] * target % total), r))
    for r in order[: target - sum(out.values())]:
        out[r] += 1
    return out


def validate_targets(base: Graph, growth: Graph, iv: Graph, meta: Graph) -> None:
    buckets = dict(
        zip(base["entities"], map(a.cf.degree_bucket, base["degree"]), strict=True)
    )
    targets = meta["targets"]
    require(
        Counter(buckets[t] for t in targets) == {0: 4, 1: 4, 2: 4},
        "INFEASIBLE target count",
    )
    tiers = meta["tier_by_entity"]
    for b in range(3):
        require(
            any(
                buckets[e] == b and tiers[e] not in ("direct_head", "direct_target")
                for e in buckets
            ),
            "INFEASIBLE AUROC",
        )
    old = set(growth["triples"])
    new = set(iv["triples"])
    require(
        len(new) == len(old) == len(iv["triples"])
        and all(h != t for h, _, t in new - old),
        "swap collision",
    )
    for pos in (0, 2):
        require(
            Counter((e[pos], e[1]) for e in old - new)
            == Counter((e[pos], e[1]) for e in new - old),
            "degree or relation changed",
        )
    removed = Counter(t for _, _, t in old - new)
    deg = dict(zip(base["entities"], base["degree"], strict=True))
    for t, info in targets.items():
        require(
            removed[t] == info["k_swapped"] == (deg[t] + 1) // 2
            and buckets[t] == info["bucket"],
            "dose mismatch",
        )
    require(
        len(old - new) == 2 * sum(removed[t] for t in targets), "unexpected extra swaps"
    )


def controls(
    base: Graph, domain: str, block: int
) -> tuple[dict[str, Graph], dict[str, Graph]]:
    counts = allocate(Counter(r for _, r, _ in base["triples"]))
    n = (len(base["entities"]) + 9) // 10
    graphs = {"base": base, "retrain": base}
    meta = {}
    for family in ("random", "degree"):
        growth, edges, fallback = a.build_synthetic_extension_graph(
            base,
            n,
            counts,
            skew=family == "degree",
            ext_domain=f"{domain}|{block}|{family}",
            prefix=f"__ext_{block}_{family}",
        )
        require(
            Counter(r for _, r, _ in edges) == counts
            and all(h != t for h, _, t in edges),
            "growth invalid",
        )
        iv, m = a.build_50pct_intervention_graph(
            base, growth, counts, tid=domain, family=family, block=block
        )
        validate_targets(base, growth, iv, m)
        graphs[family] = growth
        graphs["iv_" + family] = iv
        m["ext_fallback"] = fallback
        meta[family] = m
    return graphs, meta


def _excluding(values: np.ndarray, k: int) -> np.ndarray:
    """Order statistic k of each sample excluding its own row (zero based)."""
    order = np.argsort(values, kind="stable")
    result = np.full(len(order), values[order[k]])
    result[order[: k + 1]] = values[order[k + 1]]
    return result


def _median(values: np.ndarray) -> np.ndarray:
    n = len(values) - 1
    hi = _excluding(values, n // 2)
    return hi if n % 2 else (_excluding(values, n // 2 - 1) + hi) * 0.5


def lto(
    delta: np.ndarray, null: np.ndarray, groups: np.ndarray
) -> dict[str, np.ndarray]:
    require(
        delta.shape == null.shape == groups.shape
        and delta.ndim == 1
        and len(delta) > 0
        and np.isfinite(delta).all()
        and np.isfinite(null).all()
        and np.isfinite(groups).all(),
        "invalid LTO",
    )
    center, mad, q95 = np.empty((3, len(delta)))
    for group in np.unique(groups):
        idx = np.flatnonzero(groups == group)
        x = null[idx].astype(np.float64)
        n = len(x) - 1
        require(n >= a.SUPPORT_MIN, "LTO support")
        med = _median(x)
        center[idx] = med
        # Excluding one point produces at most three distinct medians.
        for m in np.unique(med):
            mask = med == m
            mad[idx[mask]] = _median(np.abs(x - m))[mask]
        q95[idx] = _excluding(x, int(np.ceil(0.95 * n)) - 1)
    require(bool((mad >= a.MAD_THRESH).all()), "degenerate MAD")
    r = delta - center
    sed = np.maximum(0.0, r) / (a.cf.MAD_FACTOR * mad + a.MAD_EPS)
    return dict(
        delta=delta,
        within6=null,
        r=r,
        sed_plus=sed,
        q95=q95,
        q_call=delta > q95,
        sed2_call=sed >= 2.0,
    )


def score(
    left: np.ndarray, right: np.ndarray, folds: np.ndarray, buckets: np.ndarray
) -> tuple[Graph, list[Graph]]:
    require(
        left.shape == right.shape == (3, len(folds), 64)
        and np.isfinite(left).all()
        and np.isfinite(right).all(),
        "invalid weights",
    )
    pairs = list(zip(left, right, strict=True)) + [
        (m[i], m[j]) for m in (left, right) for i, j in a.SEED_PAIRS_WITHIN
    ]
    cols = []
    diagnostics = []
    for x, y in pairs:
        dist, diag = a.cf.crossfit_distances(
            x, y, folds, 5, require_all_folds_valid=True
        )
        require(
            len(diag) == 5
            and all(row["valid"] for row in diag)
            and np.isfinite(dist).all(),
            "invalid fold",
        )
        diagnostics.extend(diag)
        cols.append(dist)
    matrix = np.column_stack(cols)
    return lto(
        np.median(matrix[:, :3], axis=1),
        np.median(matrix[:, 3:], axis=1),
        a.merged_group_array(buckets),
    ), diagnostics
