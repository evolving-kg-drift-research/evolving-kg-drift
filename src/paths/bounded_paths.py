"""Simple bounded path features and exact-B fallback reranking for optional Arm C (M3 Support).

Adheres strictly to configs/protocol_v1.yaml (h3a) and docs/modules.md (src/paths):
- Bounded simple directed paths (2..max_hops, no node revisits, no Path Utility / Noisy-OR).
- Registered features: path_exists, path_count (capped), and bounded PCRA score (Lin et al. 2015).
- Mandatory exact-B ranking fallback whenever no valid bounded path exists for a query.
- Never alters the Arm B candidate universe or revives OOV (-inf) candidates.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

Triple = tuple[str, str, str]


@dataclass(frozen=True)
class BoundedPathFeature:
    """Registered simple bounded path feature record for one (head, candidate) pair."""

    path_exists: int
    path_count: int
    pcra_score: float
    has_direct_shortcut: bool
    shortest_hop: int | None


def build_directed_adjacency(
    triples: Sequence[Triple],
) -> tuple[dict[str, list[tuple[str, str]]], set[tuple[str, str]]]:
    """Build deterministic sorted directed adjacency list and direct endpoint link set."""
    adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
    direct_links: set[tuple[str, str]] = set()
    for head, relation, tail in sorted(set(triples)):
        adjacency[head].append((relation, tail))
        direct_links.add((head, tail))
    return dict(adjacency), direct_links


def extract_bounded_path_features(
    triples: Sequence[Triple],
    head: str,
    candidate: str,
    *,
    max_hops: int = 3,
    max_count_cap: int = 20,
    max_paths_explored: int = 200,
    exclude_direct_shortcut: bool = True,
) -> BoundedPathFeature:
    """Extract deterministic bounded simple directed paths (2..max_hops) from head to candidate.

    Computes:
      - path_exists: 1 if at least one simple path of length 2..max_hops reaches candidate else 0.
      - path_count: min(num_valid_paths, max_count_cap).
      - pcra_score: bounded Path-Constraint Resource Allocation (Lin et al. 2015), clamped to [0, 1],
        downweighting paths passing through high out-degree hub nodes.
    """
    if max_hops < 2 or max_hops > 3:
        raise ValueError("Bounded paths support max_hops in {2, 3}")
    if max_count_cap < 1 or max_paths_explored < 1:
        raise ValueError("max_count_cap and max_paths_explored must be positive")
    if head == candidate:
        return BoundedPathFeature(0, 0, 0.0, False, None)

    adjacency, direct_links = build_directed_adjacency(triples)
    has_direct = (head, candidate) in direct_links or (candidate, head) in direct_links
    if exclude_direct_shortcut and has_direct:
        return BoundedPathFeature(0, 0, 0.0, True, None)

    out_degree = {node: len(edges) for node, edges in adjacency.items()}
    frontier: list[tuple[tuple[str, ...], float]] = [((head,), 1.0)]
    valid_weights: list[float] = []
    shortest_hop: int | None = None

    for hop in range(1, max_hops + 1):
        next_frontier: list[tuple[tuple[str, ...], float]] = []
        for nodes, weight in frontier:
            cur = nodes[-1]
            edges = adjacency.get(cur)
            if not edges:
                continue
            deg = out_degree[cur]
            step_weight = weight / float(deg)
            for _rel, nxt in edges:
                if nxt in nodes:
                    continue  # Simple path only (no cycles)
                if nxt == candidate:
                    if hop >= 2:
                        valid_weights.append(step_weight)
                        if shortest_hop is None:
                            shortest_hop = hop
                        if len(valid_weights) >= max_paths_explored:
                            break
                elif hop < max_hops:
                    next_frontier.append((nodes + (nxt,), step_weight))
            if len(valid_weights) >= max_paths_explored:
                break
        frontier = next_frontier
        if len(valid_weights) >= max_paths_explored or not frontier:
            break

    if not valid_weights:
        return BoundedPathFeature(0, 0, 0.0, has_direct, None)

    pcra = float(min(1.0, sum(valid_weights)))
    return BoundedPathFeature(
        path_exists=1,
        path_count=min(len(valid_weights), max_count_cap),
        pcra_score=pcra,
        has_direct_shortcut=has_direct,
        shortest_hop=shortest_hop,
    )


def extract_bounded_path_features_from_head_adj(
    adjacency: Mapping[str, Sequence[tuple[str, str]]],
    direct_links: Collection[tuple[str, str]],
    head: str,
    *,
    max_hops: int = 3,
    max_count_cap: int = 20,
    max_paths_per_candidate: int = 200,
    exclude_direct_shortcut: bool = True,
) -> dict[str, BoundedPathFeature]:
    """Single-source bounded simple-path BFS (2..max_hops) from head to ALL reachable candidates.

    Oracle-leakage-free: never references any gold entity; scores all reachable targets identically.
    """
    if max_hops < 2 or max_hops > 3:
        raise ValueError("Bounded paths support max_hops in {2, 3}")
    if max_count_cap < 1 or max_paths_per_candidate < 1:
        raise ValueError("max_count_cap and max_paths_per_candidate must be positive")
    if head not in adjacency:
        return {}

    out_degree = {node: len(edges) for node, edges in adjacency.items()}
    frontier: list[tuple[tuple[str, ...], float]] = [((head,), 1.0)]
    weights_by_cand: dict[str, list[float]] = defaultdict(list)
    shortest_hop_by_cand: dict[str, int] = {}

    for hop in range(1, max_hops + 1):
        next_frontier: list[tuple[tuple[str, ...], float]] = []
        for nodes, weight in frontier:
            cur = nodes[-1]
            edges = adjacency.get(cur)
            if not edges:
                continue
            deg = out_degree[cur]
            step_weight = weight / float(deg)
            for _rel, nxt in edges:
                if nxt in nodes:
                    continue  # Simple path only (no cycles)
                if hop >= 2:
                    has_direct = (head, nxt) in direct_links or (nxt, head) in direct_links
                    if not (exclude_direct_shortcut and has_direct):
                        wlist = weights_by_cand[nxt]
                        if len(wlist) < max_paths_per_candidate:
                            wlist.append(step_weight)
                            if nxt not in shortest_hop_by_cand:
                                shortest_hop_by_cand[nxt] = hop
                if hop < max_hops:
                    next_frontier.append((nodes + (nxt,), step_weight))
        frontier = next_frontier
        if not frontier:
            break

    result: dict[str, BoundedPathFeature] = {}
    for cand, wlist in weights_by_cand.items():
        if not wlist:
            continue
        has_direct = (head, cand) in direct_links or (cand, head) in direct_links
        result[cand] = BoundedPathFeature(
            path_exists=1,
            path_count=min(len(wlist), max_count_cap),
            pcra_score=float(min(1.0, sum(wlist))),
            has_direct_shortcut=has_direct,
            shortest_hop=shortest_hop_by_cand.get(cand),
        )
    return result


def extract_bounded_path_features_from_head(
    triples: Sequence[Triple],
    head: str,
    *,
    max_hops: int = 3,
    max_count_cap: int = 20,
    max_paths_per_candidate: int = 200,
    exclude_direct_shortcut: bool = True,
) -> dict[str, BoundedPathFeature]:
    """Convenience wrapper building directed adjacency once and running single-source BFS from head."""
    adjacency, direct_links = build_directed_adjacency(triples)
    return extract_bounded_path_features_from_head_adj(
        adjacency,
        direct_links,
        head,
        max_hops=max_hops,
        max_count_cap=max_count_cap,
        max_paths_per_candidate=max_paths_per_candidate,
        exclude_direct_shortcut=exclude_direct_shortcut,
    )


def _rank_midrank_filtered(
    gold_entity: str,
    candidates: Sequence[str],
    scores: np.ndarray,
    others: Collection[str] = (),
) -> tuple[float, float]:
    """Compute exact mid-rank and reciprocal rank over candidates (filtered of other valid answers)."""
    if gold_entity not in candidates:
        return float("inf"), 0.0
    gold_idx = candidates.index(gold_entity)
    gold_score = float(scores[gold_idx])
    if not np.isfinite(gold_score):
        return float("inf"), 0.0

    other_set = set(others) - {gold_entity}
    keep = np.array([c not in other_set for c in candidates], dtype=bool)
    better = int(np.count_nonzero(keep & (scores > gold_score)))
    tied_others = int(np.count_nonzero(keep & (scores == gold_score))) - 1
    rank = 1.0 + better + 0.5 * max(0, tied_others)
    return rank, 1.0 / rank


def rerank_arm_c(
    arm_b_scores: np.ndarray,
    candidates: Sequence[str],
    gold_entity: str,
    path_features_by_candidate: Mapping[str, BoundedPathFeature],
    *,
    feature_name: str = "pcra_score",
    alpha: float = 0.25,
    max_bonus: float = 1.0,
    others: Collection[str] = (),
) -> dict[str, Any]:
    """Rerank Arm B candidates with a bounded linear path bonus, enforcing exact-B fallback.

    Contract (H3a):
    - Uses the exact same candidate list and gold entity as Arm B.
    - When alpha == 0 or no candidate has path_exists == 1, executes exact-B fallback
      (bit-identical scores, rank, and RR to Arm B).
    - Never revives OOV candidates whose Arm B score is -inf / non-finite.
    """
    if feature_name not in ("path_exists", "path_count", "pcra_score"):
        raise ValueError(f"Unsupported Arm C path feature: {feature_name!r}")
    if alpha < 0.0 or not np.isfinite(alpha):
        raise ValueError("alpha must be finite and non-negative")
    if max_bonus < 0.0 or not np.isfinite(max_bonus):
        raise ValueError("max_bonus must be finite and non-negative")

    base_scores = np.asarray(arm_b_scores, dtype=np.float64)
    if base_scores.shape != (len(candidates),):
        raise ValueError("arm_b_scores length must match candidates length")

    rank_b, rr_b = _rank_midrank_filtered(gold_entity, candidates, base_scores, others=others)

    any_path = any(
        (feat := path_features_by_candidate.get(cand)) is not None
        and feat.path_exists == 1
        and np.isfinite(base_scores[idx])
        for idx, cand in enumerate(candidates)
    )

    if alpha == 0.0 or not any_path:
        return {
            "scores": base_scores.copy(),
            "rank": rank_b,
            "reciprocal_rank": rr_b,
            "arm_b_rank": rank_b,
            "arm_b_reciprocal_rank": rr_b,
            "fallback_used": True,
            "path_eligible": False,
        }

    adjusted = base_scores.copy()
    for idx, cand in enumerate(candidates):
        if not np.isfinite(adjusted[idx]):
            continue  # Preserve -inf for OOV candidates
        feat = path_features_by_candidate.get(cand)
        if feat is None or feat.path_exists == 0:
            continue
        raw_val = float(getattr(feat, feature_name))
        bonus = min(max_bonus, alpha * raw_val)
        adjusted[idx] += bonus

    rank_c, rr_c = _rank_midrank_filtered(gold_entity, candidates, adjusted, others=others)
    return {
        "scores": adjusted,
        "rank": rank_c,
        "reciprocal_rank": rr_c,
        "arm_b_rank": rank_b,
        "arm_b_reciprocal_rank": rr_b,
        "fallback_used": False,
        "path_eligible": True,
    }
