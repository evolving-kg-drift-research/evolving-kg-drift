"""Execute pre-registered Stage 1 A1 Screening (M2-B5.1-A1-SCREENING-v1, 894 TransE-L2 trains).

Strictly Dev-only and outcome-blind:
- Verifies locked design SHA-256 and all 8 code/input bindings before training.
- Loads ONLY T01, T02, T03, T05, T06 from outputs/m1_prod_dryrun_20261210 (never T04, T07..T10,
  never data/locked_test, never observed QA RR or H1/H2/H3a outcomes).
- Trains 16 independent outer screening blocks x 3 transitions x 6 arms x 3 seeds = 864 trains,
  plus 2 independent real-Dev replicas x 5 snapshots x 3 seeds = 30 trains (total = 894 trains).
- Evaluates Gate 1 (degree-stratified calibration via Korn-Graubard DEFF-Wilson 95% CIs) and
  Gate 2 (50%-dose sensitivity, per-bucket localization AUROC, 5-tier propagation, relation shift,
  and real-Dev cross/within-FE reliability) to emit the exact pre-registered Stage 1 verdict.
"""

from __future__ import annotations

import csv
import json
import math
import os
import platform
import random
import sys
import time
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(HERE)]

from drift import crossfit as cf  # noqa: E402
from evaluation.n1_panel import cap_per_head, eligible_paths, support_entities  # noqa: E402
from kg_pipeline.hashing import get_git_info, sha256_file, sha256_json, utc_now_iso  # noqa: E402
from kge.math_utils import normalize_vector  # noqa: E402
from kge.model import TransEConfig, TransEModel  # noqa: E402
from planning.controls import cross_degree, extension, relation_shift  # noqa: E402
from step3.methods import block_t_ci, korn_graubard_wilson_ci  # noqa: E402
from verify_a1_design import verify as verify_locked_design  # noqa: E402

DESIGN_FILE = HERE / "a1_screening_design.json"
EXPECTED_DESIGN_SHA = "d78218d929f226b53ae50c9bb5b87ab40d482d146c14591448a4f293a5a498f3"
DRYRUN_BASE = ROOT / "outputs/m1_prod_dryrun_20261210"
DRYRUN_MANIFEST = DRYRUN_BASE / "stage_4_10_to_4_18_manifest.json"
EXPECTED_DRYRUN_MANIFEST_SHA = "965d86b4b4286e9b5858df16a4c83a11454dbe03b8dd2a56eaf107d90fbea588"

ALLOWED_SIDS = ("T01", "T02", "T03", "T05", "T06")
PAIRS = (("T01", "T02"), ("T02", "T03"), ("T05", "T06"))
SEEDS = (13, 37, 101)
SEED_PAIRS_WITHIN = ((0, 1), (0, 2), (1, 2))
DIM = 64
LR = 0.01
MARGIN = 2.0
EPOCHS = 400
FOLDS = 5
SUPPORT_MIN = 50
MAD_EPS = 1.0e-4
MAD_THRESH = 1.0e-12
TARGETS_PER_BUCKET = 4

Edge = tuple[str, str, str]
Row = dict[str, Any]


def clear_failure(valid: bool, upper: float | None, minimum: float) -> bool:
    """An invalid interval is inconclusive even when the observed rate is zero."""
    return valid and upper is not None and math.isfinite(upper) and upper < minimum


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def load_verified_snapshot(sid: str, snap_info: dict[str, Any]) -> tuple[dict[str, Any], str]:
    require(sid in ALLOWED_SIDS, f"Forbidden snapshot requested: {sid}")
    folder = DRYRUN_BASE / "snapshots" / sid
    pq_path = folder / "snapshot_edges.parquet"
    meta = json.loads((folder / "snapshot_manifest.yaml").read_bytes())
    h = sha256_file(pq_path)
    require(h == pq_path.with_suffix(".parquet.sha256").read_text().split()[0], f"Parquet hash mismatch on {sid}")
    require(
        meta["snapshot_id"] == snap_info["snapshot_id"] == sid
        and meta["cutoff_utc"] == snap_info["cutoff_utc"]
        and meta["edges_sha256"] == snap_info["edges_sha256"]
        and sha256_json({k: v for k, v in meta.items() if k != "snapshot_manifest_hash"})
        == meta["snapshot_manifest_hash"],
        f"Manifest mismatch on {sid}",
    )
    rows = pq.read_table(pq_path).to_pylist()
    require(len(rows) == snap_info["edges"] and sha256_json(rows) == snap_info["edges_sha256"], f"Row hash on {sid}")
    require(all(r["snapshot_id"] == sid for r in rows), f"Snapshot ID column mismatch on {sid}")
    triples = sorted((str(r["subject_id"]), str(r["relation_id"]), str(r["object_id"])) for r in rows)
    deg = Counter(x for h_id, _, t_id in triples for x in (h_id, t_id))
    entities = sorted(deg)
    relations = {r_id: idx for idx, r_id in enumerate(sorted({r_id for _, r_id, _ in triples}))}
    require(len(entities) == snap_info["nodes"] and len(set(triples)) == len(triples), f"Graph inventory on {sid}")
    return {
        "sid": sid,
        "entities": entities,
        "relations": relations,
        "triples": triples,
        "degree": [deg[e] for e in entities],
    }, h


class SplitStream(random.Random):
    """Independent RNG substreams for shuffle order, corruption side, and slot-bound negative proposals."""

    def __init__(self, seed: int, domain: str, rows: list[int]) -> None:
        super().__init__(seed)
        self.order = random.Random(sha256_json([domain, seed, "order"]))
        self.side = random.Random(sha256_json([domain, seed, "side"]))
        self.proposals = random.Random(sha256_json([domain, seed, "proposals"]))
        self.rows = rows
        self.draw = random.Random(0)

    def shuffle(self, x: list[Any]) -> None:
        self.order.shuffle(x)

    def random(self) -> float:
        self.draw.seed(self.proposals.getrandbits(128))
        return self.side.random()

    def randint(self, a: int, b: int) -> int:
        if a != 0 or b != len(self.rows) - 1:
            raise ValueError("Unexpected negative candidate universe bounds")
        return self.rows[self.draw.randint(a, b)]


def _id_vector(seed: int, domain: str, kind: str, name: str) -> list[float]:
    rng = random.Random(sha256_json(["m2-b51-a1-init-v1", seed, domain, kind, name]))
    bound = 6.0 / math.sqrt(DIM)
    return normalize_vector([rng.uniform(-bound, bound) for _ in range(DIM)])


def train_worker(job: tuple[str, dict[str, Any], int, str]) -> tuple[str, int, np.ndarray, np.ndarray]:
    """Train one TransE-L2 run with ID-salted domain initialization and split RNG streams."""
    job_key, g, seed, domain = job
    entities = g["entities"]
    rel_names = sorted(g["relations"])
    e2i = {e: i for i, e in enumerate(entities)}
    r2i = {r: i for i, r in enumerate(rel_names)}
    cfg = TransEConfig(
        dimension=DIM,
        norm=2,
        margin=MARGIN,
        seed=seed,
        epochs=EPOCHS,
        learning_rate=LR,
        batch_size=1,
        normalize_entities=True,
    )
    model = TransEModel(e2i, r2i, cfg)
    model.entity_embeddings = [_id_vector(seed, domain, "entity", e) for e in entities]
    model.relation_embeddings = [_id_vector(seed, domain, "relation", r) for r in rel_names]

    rows = list(range(len(entities)))
    triples = [(e2i[h], r2i[r], e2i[t]) for h, r, t in g["triples"]]
    pos = set(triples)
    rng = SplitStream(seed, domain, rows)
    for _ in range(EPOCHS):
        loss = model.train_epoch(triples, rng, pos)
        if not math.isfinite(loss):
            raise RuntimeError(f"Non-finite loss in {job_key} seed={seed}")
    e_mat = np.asarray(model.entity_embeddings, dtype=np.float64)
    r_mat = np.asarray(model.relation_embeddings, dtype=np.float64)
    if not (np.isfinite(e_mat).all() and np.isfinite(r_mat).all()):
        raise RuntimeError(f"Non-finite embeddings in {job_key} seed={seed}")
    return job_key, seed, e_mat, r_mat


def build_synthetic_extension_graph(
    base_g: dict[str, Any],
    new_nodes: int,
    by_relation: dict[str, int],
    *,
    skew: bool,
    ext_domain: str,
    prefix: str,
) -> tuple[dict[str, Any], list[Edge], int]:
    raw_edges, fallback = extension(new_nodes, by_relation, skew, ext_domain)
    old_set = set(base_g["entities"])
    syn_edges: list[Edge] = []
    for h_i, r_id, t_i in raw_edges:
        u = f"{prefix}_{h_i:04d}"
        v = f"{prefix}_{t_i:04d}"
        require(u not in old_set and v not in old_set, "Synthetic namespace collision")
        syn_edges.append((u, r_id, v))
    all_triples = sorted(base_g["triples"] + syn_edges)
    deg = Counter(x for h_id, _, t_id in all_triples for x in (h_id, t_id))
    entities = sorted(deg)
    relations = {r_id: idx for idx, r_id in enumerate(sorted({r_id for _, r_id, _ in all_triples}))}
    require(
        len(entities) == len(base_g["entities"]) + new_nodes
        and len(all_triples) == len(base_g["triples"]) + sum(by_relation.values())
        and len(set(all_triples)) == len(all_triples),
        "Synthetic extension graph count violation",
    )
    return (
        {
            "entities": entities,
            "relations": relations,
            "triples": all_triples,
            "degree": [deg[e] for e in entities],
        },
        syn_edges,
        fallback,
    )


def build_50pct_intervention_graph(
    base_g: dict[str, Any],
    growth_g: dict[str, Any],
    by_relation: dict[str, int],
    *,
    tid: str,
    family: str,
    block: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Construct degree-preserving 50%-dose same-relation tail-swap positive control on growth_g."""
    old_entities = base_g["entities"]
    old_set = set(old_entities)
    deg_map = dict(zip(old_entities, base_g["degree"]))
    growing_rels = {r for r, cnt in by_relation.items() if cnt > 0}

    edges = list(growth_g["triples"])
    edge_set = set(edges)

    # Index old incoming edges on growing relations by tail entity, and synthetic edges by relation.
    inc_by_tail: dict[str, list[int]] = {e: [] for e in old_entities}
    syn_by_rel: dict[str, list[int]] = {r: [] for r in sorted(growing_rels)}
    for idx, (h, r, t) in enumerate(edges):
        if r not in growing_rels or h == t:
            continue
        if h in old_set and t in old_set:
            inc_by_tail[t].append(idx)
        elif h not in old_set and t not in old_set:
            syn_by_rel[r].append(idx)

    rng = random.Random(sha256_json(["m2-b51-a1-pos50-v1", tid, family, block]))
    for r in syn_by_rel:
        rng.shuffle(syn_by_rel[r])

    eligible_by_bucket: dict[int, list[str]] = {0: [], 1: [], 2: []}
    ineligible_by_bucket: dict[int, int] = {0: 0, 1: 0, 2: 0}
    for e in old_entities:
        b = cf.degree_bucket(deg_map[e])
        k_req = (deg_map[e] + 1) // 2
        if len(inc_by_tail[e]) >= k_req and k_req > 0:
            eligible_by_bucket[b].append(e)
        else:
            ineligible_by_bucket[b] += 1

    for b in (2, 1, 0):
        rng.shuffle(eligible_by_bucket[b])

    used_old_edges: set[int] = set()
    used_syn_edges: set[int] = set()
    selected_targets: dict[str, dict[str, Any]] = {}
    touched_heads: set[str] = set()
    modified_rels: set[str] = set()

    # Prioritize bucket 2 -> 1 -> 0 so high-degree hubs never starve for synthetic swap partners.
    for b in (2, 1, 0):
        chosen_in_b = 0
        for target in eligible_by_bucket[b]:
            if target in touched_heads:
                continue
            k_req = (deg_map[target] + 1) // 2
            cand_old = [i for i in inc_by_tail[target] if i not in used_old_edges and edges[i][0] not in selected_targets]
            rng.shuffle(cand_old)
            if len(cand_old) < k_req:
                continue

            planned_pairs: list[tuple[int, int]] = []
            temp_syn_used: set[int] = set()
            temp_new_edges: set[Edge] = set()
            for old_idx in cand_old:
                h_old, rel, t_old = edges[old_idx]
                partner_idx = None
                for s_idx in syn_by_rel[rel]:
                    if s_idx in used_syn_edges or s_idx in temp_syn_used:
                        continue
                    u_syn, _, v_syn = edges[s_idx]
                    e1 = (h_old, rel, v_syn)
                    e2 = (u_syn, rel, t_old)
                    if (
                        h_old != v_syn
                        and u_syn != t_old
                        and e1 not in edge_set
                        and e2 not in edge_set
                        and e1 not in temp_new_edges
                        and e2 not in temp_new_edges
                    ):
                        partner_idx = s_idx
                        temp_syn_used.add(s_idx)
                        temp_new_edges.add(e1)
                        temp_new_edges.add(e2)
                        break
                if partner_idx is not None:
                    planned_pairs.append((old_idx, partner_idx))
                    if len(planned_pairs) == k_req:
                        break

            if len(planned_pairs) < k_req:
                continue

            # Commit all k_req swaps for this target atomically.
            for old_idx, s_idx in planned_pairs:
                h_old, rel, t_old = edges[old_idx]
                u_syn, _, v_syn = edges[s_idx]
                edge_set.remove(edges[old_idx])
                edge_set.remove(edges[s_idx])
                e1 = (h_old, rel, v_syn)
                e2 = (u_syn, rel, t_old)
                edges[old_idx] = e1
                edges[s_idx] = e2
                edge_set.add(e1)
                edge_set.add(e2)
                used_old_edges.add(old_idx)
                used_syn_edges.add(s_idx)
                touched_heads.add(h_old)
                modified_rels.add(rel)

            selected_targets[target] = {
                "bucket": b,
                "deg_pre": deg_map[target],
                "k_requested": k_req,
                "k_swapped": k_req,
                "realized_dose": k_req / deg_map[target],
                "dose_aliased_25_50": ((deg_map[target] + 1) // 2) == ((deg_map[target] + 3) // 4),
            }
            chosen_in_b += 1
            if chosen_in_b >= TARGETS_PER_BUCKET:
                break
        require(chosen_in_b > 0, f"No feasible 50%-dose targets in {tid} {family} block={block} bucket={b}")

    new_triples = sorted(edges)
    new_deg = Counter(x for h_id, _, t_id in new_triples for x in (h_id, t_id))
    require(
        len(set(new_triples)) == len(growth_g["triples"])
        and [new_deg[e] for e in growth_g["entities"]] == growth_g["degree"],
        "Intervention altered degree sequence or created duplicate triples",
    )

    # 5-tier propagation stratification on G_a persistent entities
    adj: dict[str, set[str]] = {e: set() for e in old_entities}
    rels_by_ent: dict[str, set[str]] = {e: set() for e in old_entities}
    for h, r, t in base_g["triples"]:
        adj[h].add(t)
        adj[t].add(h)
        rels_by_ent[h].add(r)
        rels_by_ent[t].add(r)

    direct_target_set = set(selected_targets)
    direct_head_set = touched_heads - direct_target_set
    seeds_bfs = direct_target_set | direct_head_set
    dist_map: dict[str, int] = {e: 0 for e in seeds_bfs}
    q: deque[str] = deque(seeds_bfs)
    while q:
        cur = q.popleft()
        if dist_map[cur] >= 2:
            continue
        for nxt in adj[cur]:
            if nxt not in dist_map:
                dist_map[nxt] = dist_map[cur] + 1
                q.append(nxt)

    tier_by_entity: dict[str, str] = {}
    for e in old_entities:
        if e in direct_target_set:
            tier_by_entity[e] = "direct_target"
        elif e in direct_head_set:
            tier_by_entity[e] = "direct_head"
        elif e in dist_map and dist_map[e] in (1, 2):
            tier_by_entity[e] = "hop_1_2"
        elif rels_by_ent[e] & modified_rels:
            tier_by_entity[e] = "shared_relation_far"
        else:
            tier_by_entity[e] = "far_isolated"

    intervened_g = {
        "entities": growth_g["entities"],
        "relations": growth_g["relations"],
        "triples": new_triples,
        "degree": growth_g["degree"],
    }
    meta = {
        "targets": selected_targets,
        "tier_by_entity": tier_by_entity,
        "eligible_counts": {b: len(eligible_by_bucket[b]) for b in (0, 1, 2)},
        "ineligible_counts": ineligible_by_bucket,
        "swaps_total": len(used_old_edges),
    }
    return intervened_g, meta


def align_and_score_within6(
    left_ent: np.ndarray,
    right_ent: np.ndarray,
    left_rel: np.ndarray,
    right_rel: np.ndarray,
    folds: np.ndarray,
    buckets: np.ndarray,
    merged_group_arr: np.ndarray,
) -> dict[str, Any]:
    """Run all 9 cross-fit Procrustes comparisons (45 folds), relation shift, and within6 LTO scoring."""
    n_ent = len(folds)
    require(left_ent.shape == right_ent.shape == (3, n_ent, DIM), "Invalid 3-seed entity matrix shape")
    comparisons = list(zip(left_ent, right_ent)) + [
        (mat[i], mat[j]) for mat in (left_ent, right_ent) for i, j in SEED_PAIRS_WITHIN
    ]
    cols = []
    fold_diags = []
    rel_shifts = []

    for pair_idx, (a_mat, b_mat) in enumerate(comparisons):
        dist, diag = cf.crossfit_distances(
            a_mat,
            b_mat,
            folds,
            FOLDS,
            max_orthogonality_error=1.0e-6,
            min_rank_fraction=0.90,
            max_gap=0.65,
            max_relative_holdout_residual=1.50,
            require_all_folds_valid=True,
        )
        require(len(diag) == FOLDS and all(d["valid"] for d in diag) and np.isfinite(dist).all(), f"Invalid fold in pair {pair_idx}")
        cols.append(dist)
        fold_diags.extend(diag)

        # Relation shift on the 3 cross-time seed comparisons (pair_idx in 0, 1, 2)
        if pair_idx < 3:
            r_base = left_rel[pair_idx]
            r_later = right_rel[pair_idx]
            for f in range(FOLDS):
                fit_mask = folds != f
                q_rot, _, _, _ = cf._procrustes(a_mat[fit_mask], b_mat[fit_mask])
                rel_shifts.append(relation_shift(r_base, r_later, q_rot))

    require(len(fold_diags) == 45, "Expected 45 valid folds")
    d_mat = np.column_stack(cols)
    delta = np.median(d_mat[:, :3], axis=1)
    within6 = np.median(d_mat[:, 3:], axis=1)

    # Exact within6 LTO on merged groups (support_minimum = 50)
    center = np.empty(n_ent, dtype=np.float64)
    mad = np.empty(n_ent, dtype=np.float64)
    q95 = np.empty(n_ent, dtype=np.float64)
    rank = np.empty(n_ent, dtype=np.float64)
    for i in range(n_ent):
        peers = np.flatnonzero((merged_group_arr == merged_group_arr[i]) & (np.arange(n_ent) != i))
        require(len(peers) >= SUPPORT_MIN, f"Insufficient LTO peers: {len(peers)}")
        x = np.sort(within6[peers])
        center[i] = np.median(x)
        mad[i] = np.median(np.abs(x - center[i]))
        q95[i] = x[int(math.ceil(0.95 * len(x))) - 1]
        rank[i] = (np.searchsorted(x, delta[i], side="left") + np.searchsorted(x, delta[i], side="right")) / (2.0 * len(x))

    require(bool((mad >= MAD_THRESH).all()), "Degenerate within6 MAD")
    r_signed = delta - center
    z_mad = r_signed / (cf.MAD_FACTOR * mad + MAD_EPS)
    sed_plus = np.maximum(0.0, z_mad)

    # Cross-check against canonical drift.crossfit.entity_scores
    oracle = cf.entity_scores(delta, within6, buckets, SUPPORT_MIN, MAD_EPS, mad_threshold=MAD_THRESH)
    require(np.allclose(sed_plus, oracle["sed_plus"], atol=1e-12), "Mismatch vs cf.entity_scores")

    rel_shift_arr = np.mean(np.stack(rel_shifts, axis=0), axis=0)
    return {
        "delta": delta,
        "within6": within6,
        "r": r_signed,
        "z_mad": z_mad,
        "sed_plus": sed_plus,
        "rank": rank,
        "q95": q95,
        "q_call": delta > q95,
        "sed2_call": sed_plus >= 2.0,
        "rel_shift_mean": float(np.mean(rel_shift_arr)),
        "rel_shift_max": float(np.max(rel_shift_arr)),
        "max_gap": float(max(d["gap"] for d in fold_diags)),
        "max_hold_rel_frob": float(max(d["hold_rel_frob"] for d in fold_diags)),
    }


def compute_auroc(pos_scores: np.ndarray, neg_scores: np.ndarray) -> float:
    diff = np.subtract.outer(pos_scores, neg_scores)
    return float(np.mean(diff > 0) + 0.5 * np.mean(diff == 0))


def compute_tpr_at_fpr5(pos_scores: np.ndarray, neg_scores: np.ndarray) -> float:
    xs = np.sort(neg_scores)
    thr = xs[int(math.ceil(0.95 * len(xs))) - 1]
    return float(np.mean(pos_scores > thr))


def merged_group_array(buckets: np.ndarray) -> np.ndarray:
    counts = Counter(int(b) for b in buckets)
    mg = cf.merged_groups(counts, SUPPORT_MIN)
    # Map each bucket k to canonical tuple index
    unique_groups = sorted({tuple(mg[k]) for k in range(3)})
    return np.array([unique_groups.index(tuple(mg[int(b)])) for b in buckets], dtype=np.int64)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    require(bool(rows), f"Cannot write empty CSV: {path}")
    with path.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def run_screening(out_dir: Path, max_workers: int = 12) -> dict[str, Any]:
    t_start = time.time()
    require(not (out_dir / "manifest.json").exists(), f"Completed run already exists: {out_dir}")
    require(sha256_file(DESIGN_FILE) == EXPECTED_DESIGN_SHA, "Locked design SHA-256 mismatch")
    verify_locked_design()

    require(sha256_file(DRYRUN_MANIFEST) == EXPECTED_DRYRUN_MANIFEST_SHA, "Dry-run M1 manifest SHA mismatch")
    parent_m = json.loads(DRYRUN_MANIFEST.read_bytes())
    require(parent_m["mode"] == "dev_dryrun", "Expected dev_dryrun M1 snapshots")
    snap_info_map = {s["snapshot_id"]: s for s in parent_m["snapshots"] if s["snapshot_id"] in ALLOWED_SIDS}

    snapshots: dict[str, dict[str, Any]] = {}
    snap_hashes: dict[str, str] = {}
    for sid in ALLOWED_SIDS:
        snapshots[sid], snap_hashes[sid] = load_verified_snapshot(sid, snap_info_map[sid])

    design = json.loads(DESIGN_FILE.read_text(encoding="utf-8"))
    m1_blocks = int(design["inference_and_stopping_rules"]["stage1_screen_blocks_M1"])
    require(m1_blocks == 16, "Expected M1=16 Stage 1 blocks")

    # Pre-compute transition specs and static folds on base snapshot G_a
    pair_specs: dict[str, dict[str, Any]] = {}
    for a, b in PAIRS:
        tid = f"{a}->{b}"
        ga, gb = snapshots[a], snapshots[b]
        before_rel = Counter(r for _, r, _ in ga["triples"])
        after_rel = Counter(r for _, r, _ in gb["triples"])
        by_rel = {r: after_rel[r] - before_rel[r] for r in sorted(set(before_rel) | set(after_rel))}
        new_nodes = len(gb["entities"]) - len(ga["entities"])
        buckets = np.array([cf.degree_bucket(d) for d in ga["degree"]], dtype=np.int64)
        folds = cf.stratified_folds(ga["entities"], buckets.tolist(), tid, FOLDS)
        mg_arr = merged_group_array(buckets)
        pair_specs[tid] = {
            "a": a,
            "b": b,
            "base": ga,
            "new_nodes": new_nodes,
            "by_relation": by_rel,
            "buckets": buckets,
            "folds": folds,
            "mg_arr": mg_arr,
        }

    out_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir = out_dir / "_checkpoints"
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    neg_block_rows: list[dict[str, Any]] = []
    pos_block_rows: list[dict[str, Any]] = []
    tier_block_rows: list[dict[str, Any]] = []
    target_detail_rows: list[dict[str, Any]] = []
    diag_block_rows: list[dict[str, Any]] = []
    unique_targets_covered: dict[tuple[str, str, int], set[str]] = {}

    total_trains_executed = 0

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        # 1. Execute M1 = 16 outer screening blocks per transition (864 trains)
        for a, b in PAIRS:
            tid = f"{a}->{b}"
            spec = pair_specs[tid]
            base_g = spec["base"]
            n_base = len(base_g["entities"])

            # Process in batches of 4 blocks (4 x 18 = 72 train jobs -> exact 6 waves on 12 workers, zero tail idle)
            for blk_start in range(0, m1_blocks, 4):
                blk_end = min(m1_blocks, blk_start + 4)
                todo_blks: list[int] = []
                for blk in range(blk_start, blk_end):
                    cp_file = ckpt_dir / f"{a}_{b}_blk{blk:02d}.json"
                    if cp_file.is_file():
                        cp = json.loads(cp_file.read_text(encoding="utf-8"))
                        neg_block_rows.extend(cp["neg"])
                        pos_block_rows.extend(cp["pos"])
                        tier_block_rows.extend(cp["tier"])
                        target_detail_rows.extend(cp["target"])
                        diag_block_rows.extend(cp["diag"])
                        for row_t in cp["target"]:
                            unique_targets_covered.setdefault((tid, row_t["family"], row_t["bucket"]), set()).add(
                                row_t["entity_id"]
                            )
                        total_trains_executed += 18
                    else:
                        todo_blks.append(blk)

                if not todo_blks:
                    print(f"[{tid}] resumed cached blocks {blk_start}..{blk_end - 1}", flush=True)
                    continue

                batch_jobs: list[tuple[str, dict[str, Any], int, str]] = []
                blk_graphs: dict[tuple[int, str], dict[str, Any]] = {}
                blk_pos_meta: dict[tuple[int, str], dict[str, Any]] = {}

                for blk in todo_blks:
                    gr_rnd, _, fb_rnd = build_synthetic_extension_graph(
                        base_g,
                        spec["new_nodes"],
                        spec["by_relation"],
                        skew=False,
                        ext_domain=f"ext|stage=1|blk={blk}|pair={tid}|family=random",
                        prefix=f"__syn_rnd_{blk:02d}",
                    )
                    gr_deg, _, fb_deg = build_synthetic_extension_graph(
                        base_g,
                        spec["new_nodes"],
                        spec["by_relation"],
                        skew=True,
                        ext_domain=f"ext|stage=1|blk={blk}|pair={tid}|family=degree",
                        prefix=f"__syn_deg_{blk:02d}",
                    )
                    iv_rnd, meta_rnd = build_50pct_intervention_graph(
                        base_g, gr_rnd, spec["by_relation"], tid=tid, family="random", block=blk
                    )
                    iv_deg, meta_deg = build_50pct_intervention_graph(
                        base_g, gr_deg, spec["by_relation"], tid=tid, family="degree", block=blk
                    )
                    meta_rnd["ext_fallback"] = fb_rnd
                    meta_deg["ext_fallback"] = fb_deg

                    arms = [
                        ("base", base_g, "left"),
                        ("invariant_retrain", base_g, "right"),
                        ("growth_random", gr_rnd, "right"),
                        ("growth_degree", gr_deg, "right"),
                        ("intervened_random", iv_rnd, "right"),
                        ("intervened_degree", iv_deg, "right"),
                    ]
                    for arm_name, g_obj, side_lbl in arms:
                        blk_graphs[(blk, arm_name)] = g_obj
                        dom = f"m2-b51-a1-v1|stage=1|blk={blk}|pair={tid}|arm={arm_name}|side={side_lbl}|rep=screen"
                        for s in SEEDS:
                            batch_jobs.append((f"{blk}:{arm_name}", g_obj, s, dom))
                    blk_pos_meta[(blk, "random")] = meta_rnd
                    blk_pos_meta[(blk, "degree")] = meta_deg

                trained_ent: dict[tuple[int, str, int], np.ndarray] = {}
                trained_rel: dict[tuple[int, str, int], np.ndarray] = {}
                for job_key, s, e_mat, r_mat in pool.map(train_worker, batch_jobs):
                    blk_s, arm_name = job_key.split(":", 1)
                    trained_ent[(int(blk_s), arm_name, s)] = e_mat
                    trained_rel[(int(blk_s), arm_name, s)] = r_mat
                    total_trains_executed += 1

                # Score blocks in this batch
                base_rels = sorted(base_g["relations"])
                for blk in todo_blks:
                    b_neg_start = len(neg_block_rows)
                    b_pos_start = len(pos_block_rows)
                    b_tier_start = len(tier_block_rows)
                    b_targ_start = len(target_detail_rows)
                    b_diag_start = len(diag_block_rows)
                    left_e = np.stack([trained_ent[(blk, "base", s)] for s in SEEDS], axis=0)
                    left_r = np.stack([trained_rel[(blk, "base", s)] for s in SEEDS], axis=0)

                    def slice_persistent(arm_name: str, _blk: int = blk) -> tuple[np.ndarray, np.ndarray]:
                        g_arm = blk_graphs[(_blk, arm_name)]
                        if len(g_arm["entities"]) == n_base:
                            e_idx = list(range(n_base))
                        else:
                            pos_map = {e: i for i, e in enumerate(g_arm["entities"])}
                            e_idx = [pos_map[e] for e in base_g["entities"]]
                        r_map = {r: i for i, r in enumerate(sorted(g_arm["relations"]))}
                        r_idx = [r_map[r] for r in base_rels]
                        e_3 = np.stack([trained_ent[(_blk, arm_name, s)][e_idx] for s in SEEDS], axis=0)
                        r_3 = np.stack([trained_rel[(_blk, arm_name, s)][r_idx] for s in SEEDS], axis=0)
                        return e_3, r_3

                    # 3 Negative controls
                    for neg_arm in ("invariant_retrain", "growth_random", "growth_degree"):
                        re_3, rr_3 = slice_persistent(neg_arm)
                        sc = align_and_score_within6(
                            left_e, re_3, left_r, rr_3, spec["folds"], spec["buckets"], spec["mg_arr"]
                        )
                        diag_block_rows.append(
                            {
                                "transition": tid,
                                "block": blk,
                                "arm": neg_arm,
                                "rel_shift_mean": sc["rel_shift_mean"],
                                "rel_shift_max": sc["rel_shift_max"],
                                "max_gap": sc["max_gap"],
                                "max_hold_rel_frob": sc["max_hold_rel_frob"],
                            }
                        )
                        for b_id in (-1, 0, 1, 2):
                            mask = np.ones(n_base, dtype=bool) if b_id == -1 else (spec["buckets"] == b_id)
                            neg_block_rows.append(
                                {
                                    "transition": tid,
                                    "block": blk,
                                    "control": neg_arm,
                                    "bucket": "all" if b_id == -1 else f"bucket_{b_id}",
                                    "n": int(mask.sum()),
                                    "q95_rate": float(sc["q_call"][mask].mean()),
                                    "sed2_rate": float(sc["sed2_call"][mask].mean()),
                                    "delta_mean": float(sc["delta"][mask].mean()),
                                    "sed_plus_mean": float(sc["sed_plus"][mask].mean()),
                                }
                            )

                    # 2 Positive-control arms (intervened_random, intervened_degree)
                    for fam, arm_name in (("random", "intervened_random"), ("degree", "intervened_degree")):
                        re_3, rr_3 = slice_persistent(arm_name)
                        sc = align_and_score_within6(
                            left_e, re_3, left_r, rr_3, spec["folds"], spec["buckets"], spec["mg_arr"]
                        )
                        meta = blk_pos_meta[(blk, fam)]
                        diag_block_rows.append(
                            {
                                "transition": tid,
                                "block": blk,
                                "arm": arm_name,
                                "rel_shift_mean": sc["rel_shift_mean"],
                                "rel_shift_max": sc["rel_shift_max"],
                                "max_gap": sc["max_gap"],
                                "max_hold_rel_frob": sc["max_hold_rel_frob"],
                            }
                        )

                        tiers = np.array([meta["tier_by_entity"][e] for e in base_g["entities"]])
                        is_target = tiers == "direct_target"
                        is_untouched = ~np.isin(tiers, ["direct_target", "direct_head"])

                        for idx_e, ent_id in enumerate(base_g["entities"]):
                            if ent_id in meta["targets"]:
                                tinfo = meta["targets"][ent_id]
                                unique_targets_covered.setdefault((tid, fam, tinfo["bucket"]), set()).add(ent_id)
                                target_detail_rows.append(
                                    {
                                        "transition": tid,
                                        "family": fam,
                                        "block": blk,
                                        "entity_id": ent_id,
                                        "bucket": tinfo["bucket"],
                                        "deg_pre": tinfo["deg_pre"],
                                        "k_requested": tinfo["k_requested"],
                                        "k_swapped": tinfo["k_swapped"],
                                        "realized_dose": round(tinfo["realized_dose"], 6),
                                        "dose_aliased_25_50": tinfo["dose_aliased_25_50"],
                                        "delta": float(sc["delta"][idx_e]),
                                        "sed_plus": float(sc["sed_plus"][idx_e]),
                                        "q_call": bool(sc["q_call"][idx_e]),
                                        "sed2_call": bool(sc["sed2_call"][idx_e]),
                                    }
                                )

                        for tier_name in (
                            "direct_target",
                            "direct_head",
                            "hop_1_2",
                            "shared_relation_far",
                            "far_isolated",
                        ):
                            t_mask = tiers == tier_name
                            if np.any(t_mask):
                                tier_block_rows.append(
                                    {
                                        "transition": tid,
                                        "family": fam,
                                        "block": blk,
                                        "tier": tier_name,
                                        "n": int(t_mask.sum()),
                                        "q95_rate": float(sc["q_call"][t_mask].mean()),
                                        "sed2_rate": float(sc["sed2_call"][t_mask].mean()),
                                        "delta_mean": float(sc["delta"][t_mask].mean()),
                                        "sed_plus_mean": float(sc["sed_plus"][t_mask].mean()),
                                    }
                                )

                        # Pooled + per-bucket target sensitivity & localization AUROC
                        pos_block_rows.append(
                            {
                                "transition": tid,
                                "family": fam,
                                "block": blk,
                                "stratum": "all",
                                "n_target": int(is_target.sum()),
                                "n_untouched": int(is_untouched.sum()),
                                "sens_q95": float(sc["q_call"][is_target].mean()),
                                "sens_sed2": float(sc["sed2_call"][is_target].mean()),
                                "tpr_at_fpr5_sed": compute_tpr_at_fpr5(
                                    sc["sed_plus"][is_target], sc["sed_plus"][is_untouched]
                                ),
                                "auroc_sed_plus": compute_auroc(
                                    sc["sed_plus"][is_target], sc["sed_plus"][is_untouched]
                                ),
                                "auroc_delta": compute_auroc(sc["delta"][is_target], sc["delta"][is_untouched]),
                            }
                        )
                        for b_id in (0, 1, 2):
                            t_b = is_target & (spec["buckets"] == b_id)
                            u_b = is_untouched & (spec["buckets"] == b_id)
                            require(bool(t_b.any() and u_b.any()), f"Empty pos/neg stratum {tid} b={b_id}")
                            pos_block_rows.append(
                                {
                                    "transition": tid,
                                    "family": fam,
                                    "block": blk,
                                    "stratum": f"bucket_{b_id}",
                                    "n_target": int(t_b.sum()),
                                    "n_untouched": int(u_b.sum()),
                                    "sens_q95": float(sc["q_call"][t_b].mean()),
                                    "sens_sed2": float(sc["sed2_call"][t_b].mean()),
                                    "tpr_at_fpr5_sed": compute_tpr_at_fpr5(
                                        sc["sed_plus"][t_b], sc["sed_plus"][u_b]
                                    ),
                                    "auroc_sed_plus": compute_auroc(sc["sed_plus"][t_b], sc["sed_plus"][u_b]),
                                    "auroc_delta": compute_auroc(sc["delta"][t_b], sc["delta"][u_b]),
                                }
                            )

                    cp_payload = {
                        "neg": neg_block_rows[b_neg_start:],
                        "pos": pos_block_rows[b_pos_start:],
                        "tier": tier_block_rows[b_tier_start:],
                        "target": target_detail_rows[b_targ_start:],
                        "diag": diag_block_rows[b_diag_start:],
                    }
                    cp_tmp = ckpt_dir / f"{a}_{b}_blk{blk:02d}.json.tmp"
                    cp_final = ckpt_dir / f"{a}_{b}_blk{blk:02d}.json"
                    cp_tmp.write_text(json.dumps(cp_payload, ensure_ascii=False), encoding="utf-8")
                    cp_tmp.replace(cp_final)

                print(
                    f"[{tid}] completed blocks {blk_start}..{blk_end - 1} "
                    f"(trains={total_trains_executed}, elapsed={time.time() - t_start:.1f}s)",
                    flush=True,
                )

        # 2. Execute 2 independent real-Dev A1 replicas across T01, T02, T03, T05, T06 (30 trains; zero RR read!)
        rep_jobs: list[tuple[str, dict[str, Any], int, str]] = []
        for rep in ("A", "B"):
            for sid in ALLOWED_SIDS:
                dom = f"m2-b51-a1-v1|stage=1|blk=real|pair={sid}|arm=real_snapshot|side={sid}|rep={rep}"
                for s in SEEDS:
                    rep_jobs.append((f"{rep}:{sid}", snapshots[sid], s, dom))

        rep_ent: dict[tuple[str, str, int], np.ndarray] = {}
        rep_rel: dict[tuple[str, str, int], np.ndarray] = {}
        for job_key, s, e_mat, r_mat in pool.map(train_worker, rep_jobs):
            rep, sid = job_key.split(":", 1)
            rep_ent[(rep, sid, s)] = e_mat
            rep_rel[(rep, sid, s)] = r_mat
            total_trains_executed += 1

    require(total_trains_executed == 894, f"Expected 894 trains, executed {total_trains_executed}")

    # Score real-Dev replicas on T01->T02, T02->T03, T05->T06 (strictly outcome-blind, no RR)
    real_scores: dict[tuple[str, str], dict[str, Any]] = {}
    real_entities_by_tid: dict[str, list[str]] = {}
    cross_rel_rows: list[dict[str, Any]] = []
    for a, b in PAIRS:
        tid = f"{a}->{b}"
        spec = pair_specs[tid]
        ga, gb = snapshots[a], snapshots[b]
        pos_b = {e: i for i, e in enumerate(gb["entities"])}
        e_idx_a = [i for i, e in enumerate(ga["entities"]) if e in pos_b]
        common_ents = [ga["entities"][i] for i in e_idx_a]
        e_idx_b = [pos_b[e] for e in common_ents]
        real_entities_by_tid[tid] = common_ents

        base_rels = sorted(ga["relations"])
        r_map_b = {r: i for i, r in enumerate(sorted(gb["relations"]))}
        r_idx_a = [i for i, r in enumerate(base_rels) if r in r_map_b]
        r_idx_b = [r_map_b[base_rels[i]] for i in r_idx_a]

        real_buckets = spec["buckets"][e_idx_a]
        real_folds = cf.stratified_folds(common_ents, real_buckets.tolist(), tid, FOLDS)
        real_mg = merged_group_array(real_buckets)

        for rep in ("A", "B"):
            le = np.stack([rep_ent[(rep, a, s)][e_idx_a] for s in SEEDS], axis=0)
            lr = np.stack([rep_rel[(rep, a, s)][r_idx_a] for s in SEEDS], axis=0)
            re = np.stack([rep_ent[(rep, b, s)][e_idx_b] for s in SEEDS], axis=0)
            rr = np.stack([rep_rel[(rep, b, s)][r_idx_b] for s in SEEDS], axis=0)
            real_scores[(rep, tid)] = align_and_score_within6(
                le, re, lr, rr, real_folds, real_buckets, real_mg
            )

        for metric in ("sed_plus", "r", "z_mad", "rank", "delta"):
            rho_cross = cross_degree(
                real_scores[("A", tid)][metric],
                real_scores[("B", tid)][metric],
                real_buckets,
            )
            cross_rel_rows.append({"transition": tid, "metric": metric, "rho_cross_degree": round(rho_cross, 6)})

    # Two-transition recurring query panel across T01->T02 and T02->T03 (outcome-blind support aggregation, zero RR!)
    def dev_query_paths(ga: dict[str, Any], gb: dict[str, Any]) -> set[tuple[str, ...]]:
        ents_b = set(gb["entities"])
        by_hop = eligible_paths(ga["triples"], ga["entities"], hops=(2, 3))
        capped = [p for hop in (2, 3) for p in cap_per_head(by_hop[hop], 5, salt="prod-m4-v1")]
        return {p for p in capped if p[0] in ents_b and p[-1] in ents_b and all(e in ents_b for e in support_entities(p))}

    q_t12 = dev_query_paths(snapshots["T01"], snapshots["T02"])
    q_t23 = dev_query_paths(snapshots["T02"], snapshots["T03"])
    recurring_paths = sorted(q_t12 & q_t23)
    require(len(recurring_paths) > 10, f"Too few recurring queries: {len(recurring_paths)}")

    idx_t01 = {e: i for i, e in enumerate(real_entities_by_tid["T01->T02"])}
    idx_t02 = {e: i for i, e in enumerate(real_entities_by_tid["T02->T03"])}

    within_fe_rows: list[dict[str, Any]] = []
    for metric in ("sed_plus", "r", "z_mad", "rank"):
        diffs_by_rep: dict[str, np.ndarray] = {}
        stats_by_rep: dict[str, dict[str, float]] = {}
        for rep in ("A", "B"):
            v12 = np.array(
                [
                    float(np.median([real_scores[(rep, "T01->T02")][metric][idx_t01[e]] for e in support_entities(p)]))
                    for p in recurring_paths
                ],
                dtype=np.float64,
            )
            v23 = np.array(
                [
                    float(np.median([real_scores[(rep, "T02->T03")][metric][idx_t02[e]] for e in support_entities(p)]))
                    for p in recurring_paths
                ],
                dtype=np.float64,
            )
            # For balanced 2-transition panel (N_q x 2), exact 2-way FE residual is +/- (d_q - mean(d)) / 2
            d_q = v23 - v12
            dev = d_q - d_q.mean()
            x_tilde = np.concatenate([-0.5 * dev, 0.5 * dev])
            changed_frac = float(np.mean(np.abs(d_q) > 1e-12))
            denom = float(dev @ dev)
            top4 = float(np.sort(dev**2 / denom)[-4:].sum()) if denom > 1e-24 else float("nan")
            within_sd = float(np.sqrt(np.mean(x_tilde**2)))
            p90_p10 = float(np.quantile(x_tilde, 0.90) - np.quantile(x_tilde, 0.10))
            zero_rows = int(np.sum(v12 == 0.0) + np.sum(v23 == 0.0))
            diffs_by_rep[rep] = dev
            stats_by_rep[rep] = {
                "changed_fraction": changed_frac,
                "within_sd": within_sd,
                "p90_minus_p10": p90_p10,
                "top4_share": top4,
                "zero_panel_rows": zero_rows,
            }

        da, db = diffs_by_rep["A"], diffs_by_rep["B"]
        if np.std(da) > 1e-12 and np.std(db) > 1e-12:
            rho_within = float(np.corrcoef(da, db)[0, 1])
        else:
            rho_within = float("nan")

        for rep in ("A", "B"):
            st = stats_by_rep[rep]
            within_fe_rows.append(
                {
                    "metric": metric,
                    "replica": rep,
                    "n_recurring_queries": len(recurring_paths),
                    "n_panel_rows": 2 * len(recurring_paths),
                    "zero_panel_rows": st["zero_panel_rows"],
                    "changed_fraction": round(st["changed_fraction"], 6),
                    "within_sd": round(st["within_sd"], 6),
                    "p90_minus_p10": round(st["p90_minus_p10"], 6),
                    "top4_share": round(st["top4_share"], 6),
                    "rho_within_fe": round(rho_within, 6) if np.isfinite(rho_within) else None,
                }
            )

    # 3. Compute Korn-Graubard Wilson 95% CIs and evaluate Stage 1 Stopping Rules
    gate1_ci_rows: list[dict[str, Any]] = []
    gate1_fail_reasons: list[str] = []

    for ctrl in ("invariant_retrain", "growth_random", "growth_degree"):
        for b_lbl in ("bucket_0", "bucket_1", "bucket_2", "all"):
            # Per-transition
            per_tid_rates = []
            per_tid_ns = []
            for a, b in PAIRS:
                tid = f"{a}->{b}"
                sub = [
                    r
                    for r in neg_block_rows
                    if r["transition"] == tid and r["control"] == ctrl and r["bucket"] == b_lbl
                ]
                sub.sort(key=lambda r: r["block"])
                arr = np.array([r["q95_rate"] for r in sub], dtype=np.float64)[None, :, None]
                n_val = float(sub[0]["n"])
                per_tid_rates.append(arr[0, :, 0])
                per_tid_ns.append(n_val)
                ci = korn_graubard_wilson_ci(arr, np.array([n_val]), lo=0.02, hi=0.09, floor_deff_one=True)
                valid = bool(ci["valid"][0, 0])
                outside = bool(ci["outside"][0, 0])
                inside = bool(ci["inside"][0, 0])
                p_hat = float(arr.mean())
                lo_ci = float(ci["left"][0, 0]) if valid else None
                hi_ci = float(ci["right"][0, 0]) if valid else None
                if b_lbl != "all" and outside:
                    gate1_fail_reasons.append(f"{tid}|{ctrl}|{b_lbl}: p_hat={p_hat:.4f} CI=[{lo_ci:.4f}, {hi_ci:.4f}]")
                gate1_ci_rows.append(
                    {
                        "scope": tid,
                        "control": ctrl,
                        "bucket": b_lbl,
                        "m_blocks": m1_blocks,
                        "n_per_block": int(n_val),
                        "p_hat": round(p_hat, 6),
                        "ci_low": round(lo_ci, 6) if lo_ci is not None else None,
                        "ci_high": round(hi_ci, 6) if hi_ci is not None else None,
                        "valid": valid,
                        "inside_02_09": inside,
                        "clear_fail_disjoint": outside,
                    }
                )
            # Equal-transition average across the 3 transitions
            avg_arr = np.mean(np.stack(per_tid_rates, axis=0), axis=0)[None, :, None]
            n_sum = float(sum(per_tid_ns))
            ci_avg = korn_graubard_wilson_ci(avg_arr, np.array([n_sum]), lo=0.02, hi=0.09, floor_deff_one=True)
            v_avg = bool(ci_avg["valid"][0, 0])
            out_avg = bool(ci_avg["outside"][0, 0])
            in_avg = bool(ci_avg["inside"][0, 0])
            p_avg = float(avg_arr.mean())
            lo_avg = float(ci_avg["left"][0, 0]) if v_avg else None
            hi_avg = float(ci_avg["right"][0, 0]) if v_avg else None
            if b_lbl != "all" and out_avg:
                gate1_fail_reasons.append(
                    f"equal_3pair_avg|{ctrl}|{b_lbl}: p_hat={p_avg:.4f} CI=[{lo_avg:.4f}, {hi_avg:.4f}]"
                )
            gate1_ci_rows.append(
                {
                    "scope": "equal_3pair_avg",
                    "control": ctrl,
                    "bucket": b_lbl,
                    "m_blocks": m1_blocks,
                    "n_per_block": int(n_sum),
                    "p_hat": round(p_avg, 6),
                    "ci_low": round(lo_avg, 6) if lo_avg is not None else None,
                    "ci_high": round(hi_avg, 6) if hi_avg is not None else None,
                    "valid": v_avg,
                    "inside_02_09": in_avg,
                    "clear_fail_disjoint": out_avg,
                }
            )

    gate2_ci_rows: list[dict[str, Any]] = []
    gate2_fail_reasons: list[str] = []

    for fam in ("random", "degree"):
        for a, b in PAIRS:
            tid = f"{a}->{b}"
            for stratum in ("all", "bucket_0", "bucket_1", "bucket_2"):
                sub = [
                    r
                    for r in pos_block_rows
                    if r["transition"] == tid and r["family"] == fam and r["stratum"] == stratum
                ]
                sub.sort(key=lambda r: r["block"])
                n_t_mean = float(np.mean([r["n_target"] for r in sub]))
                sens_arr = np.array([r["sens_q95"] for r in sub], dtype=np.float64)[None, :, None]
                ci_s = korn_graubard_wilson_ci(sens_arr, np.array([n_t_mean]), lo=0.0, hi=1.0, floor_deff_one=True)
                v_s = bool(ci_s["valid"][0, 0])
                p_s = float(sens_arr.mean())
                lo_s = float(ci_s["left"][0, 0]) if v_s else None
                hi_s = float(ci_s["right"][0, 0]) if v_s else None

                # Check sensitivity thresholds: pooled >= 0.50, hub (bucket_2) >= 0.30
                fail_sens = False
                if stratum == "all":
                    if clear_failure(v_s, hi_s, 0.50):
                        fail_sens = True
                        gate2_fail_reasons.append(
                            f"{tid}|{fam}|pooled_sens_q95: p_hat={p_s:.4f} ci_high={hi_s}"
                        )
                elif stratum == "bucket_2":
                    if clear_failure(v_s, hi_s, 0.30):
                        fail_sens = True
                        gate2_fail_reasons.append(
                            f"{tid}|{fam}|hub_sens_q95: p_hat={p_s:.4f} ci_high={hi_s}"
                        )

                auc_arr = np.array([r["auroc_sed_plus"] for r in sub], dtype=np.float64)[None, :, None]
                ci_a = block_t_ci(auc_arr, lo=0.75, hi=1.0)
                v_a = bool(ci_a["valid"][0, 0])
                m_a = float(auc_arr.mean())
                lo_a = float(ci_a["left"][0, 0]) if v_a else None
                hi_a = float(ci_a["right"][0, 0]) if v_a else None
                fail_auc = False
                if stratum != "all":
                    if clear_failure(v_a, hi_a, 0.75):
                        fail_auc = True
                        gate2_fail_reasons.append(
                            f"{tid}|{fam}|{stratum}_auroc_sed_plus: mean={m_a:.4f} ci_high={hi_a}"
                        )

                gate2_ci_rows.append(
                    {
                        "transition": tid,
                        "family": fam,
                        "stratum": stratum,
                        "m_blocks": m1_blocks,
                        "mean_n_target": round(n_t_mean, 2),
                        "sens_q95_mean": round(p_s, 6),
                        "sens_q95_ci_low": round(lo_s, 6) if lo_s is not None else None,
                        "sens_q95_ci_high": round(hi_s, 6) if hi_s is not None else None,
                        "sens_valid": v_s,
                        "clear_fail_sens": fail_sens,
                        "auroc_sed_mean": round(m_a, 6),
                        "auroc_sed_ci_low": round(lo_a, 6) if lo_a is not None else None,
                        "auroc_sed_ci_high": round(hi_a, 6) if hi_a is not None else None,
                        "auroc_valid": v_a,
                        "clear_fail_auroc": fail_auc,
                        "sens_sed2_mean": round(float(np.mean([r["sens_sed2"] for r in sub])), 6),
                        "tpr_at_fpr5_sed_mean": round(float(np.mean([r["tpr_at_fpr5_sed"] for r in sub])), 6),
                    }
                )

    # Check primary SED+ real-Dev query variation and within-FE reliability criteria
    sed_wfe = [r for r in within_fe_rows if r["metric"] == "sed_plus"]
    for r in sed_wfe:
        if r["changed_fraction"] < 0.50:
            gate2_fail_reasons.append(
                f"real_dev_panel|sed_plus|rep_{r['replica']}|changed_fraction={r['changed_fraction']:.4f} < 0.50"
            )
    rho_sed = sed_wfe[0]["rho_within_fe"]
    if rho_sed is None or not np.isfinite(rho_sed):
        raise ValueError("INCONCLUSIVE: missing within-FE reliability")
    if rho_sed < 0.80:
        gate2_fail_reasons.append(f"real_dev_panel|sed_plus|rho_within_fe={rho_sed} < 0.80")

    if gate1_fail_reasons and gate2_fail_reasons:
        verdict = "CLEAR_FAIL_BOTH_GATE1_AND_GATE2"
        crn_authorized = True
    elif gate1_fail_reasons:
        verdict = "CLEAR_FAIL_GATE1"
        crn_authorized = True
    elif gate2_fail_reasons:
        verdict = "CLEAR_FAIL_GATE2"
        crn_authorized = True
    else:
        verdict = "ADVANCE_TO_STAGE2_CONFIRMATION"
        crn_authorized = False

    # Write all output CSVs and summary JSON
    write_csv(out_dir / "neg_control_blocks.csv", neg_block_rows)
    write_csv(out_dir / "gate1_calibration_cis.csv", gate1_ci_rows)
    write_csv(out_dir / "pos_control_blocks.csv", pos_block_rows)
    write_csv(out_dir / "gate2_detection_cis.csv", gate2_ci_rows)
    write_csv(out_dir / "propagation_tiers_blocks.csv", tier_block_rows)
    write_csv(out_dir / "target_realized_doses.csv", target_detail_rows)
    write_csv(out_dir / "alignment_and_relation_shift.csv", diag_block_rows)
    write_csv(out_dir / "real_dev_cross_reliability.csv", cross_rel_rows)
    write_csv(out_dir / "real_dev_within_fe_reliability.csv", within_fe_rows)

    coverage_summary = {
        f"{tid}|{fam}|bucket_{b}": len(ids)
        for (tid, fam, b), ids in sorted(unique_targets_covered.items())
    }
    elapsed_s = round(time.time() - t_start, 2)
    verdict_summary = {
        "design_id": "M2-B5.1-A1-SCREENING-v1",
        "design_sha256": EXPECTED_DESIGN_SHA,
        "trains_executed": total_trains_executed,
        "elapsed_seconds": elapsed_s,
        "stage1_verdict": verdict,
        "crn_b1_b2_authorized_by_d10": crn_authorized,
        "gate1_clear_fail_count": len(gate1_fail_reasons),
        "gate1_clear_fail_reasons": gate1_fail_reasons,
        "gate2_clear_fail_count": len(gate2_fail_reasons),
        "gate2_clear_fail_reasons": gate2_fail_reasons,
        "unique_targets_covered_across_16_blocks": coverage_summary,
        "real_dev_within_fe_summary": within_fe_rows,
        "real_dev_cross_degree_summary": cross_rel_rows,
    }
    (out_dir / "verdict_summary.json").write_text(
        json.dumps(verdict_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    commit, dirty = get_git_info(ROOT)
    code_files = [
        "research_notes/M2-B5-20261213/measurement/run_a1_screening.py",
        "research_notes/M2-B5-20261213/measurement/a1_screening_design.json",
        "research_notes/M2-B5-20261213/measurement/planning/controls.py",
        "research_notes/M2-B5-20261213/measurement/step3/methods.py",
        "src/drift/crossfit.py",
        "src/kge/model.py",
    ]
    code_hashes = {f: sha256_file(ROOT / f) for f in code_files}
    artifact_hashes = {
        p.name: sha256_file(p) for p in sorted(out_dir.iterdir()) if p.is_file() and p.name != "manifest.json"
    }
    manifest = {
        "experiment_id": out_dir.name,
        "design_id": "M2-B5.1-A1-SCREENING-v1",
        "protocol_version": "v1-draft",
        "scientific_certification": False,
        "git": {"commit": commit, "dirty_state": dirty},
        "code": code_hashes,
        "inputs": {
            "design_sha256": EXPECTED_DESIGN_SHA,
            "data_hash": EXPECTED_DRYRUN_MANIFEST_SHA,
            "snapshot_hash": sha256_json(snap_hashes),
            "snapshots": snap_hashes,
            "config_hash": sha256_json(code_hashes),
        },
        "training_seeds": list(SEEDS),
        "trains_executed": total_trains_executed,
        "elapsed_seconds": elapsed_s,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "os": platform.platform(),
            "max_workers": max_workers,
            "threads": {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS")},
        },
        "artifacts": {"hashes": artifact_hashes},
        "access": {"state": "dev", "actor_or_runner": "run_a1_screening.py", "timestamp": utc_now_iso()},
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"verdict": verdict, "trains": total_trains_executed, "elapsed_s": elapsed_s}, sort_keys=True))
    return verdict_summary


if __name__ == "__main__":
    out_target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "outputs/m2_b51_a1_screening_20261213"
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    run_screening(out_target, max_workers=workers)
