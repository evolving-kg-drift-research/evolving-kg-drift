"""Scientific post-analysis pipeline for P3 R2/R3 (CPU-only, strictly read-only on inputs).

Reuses the exact mathematical definitions audited in R2 v1/v2/v3:
- Procrustes v1 (single fit on all fit IDs) and Procrustes v2 (mean delta across 5 fit-only folds)
  are computed and stored in strictly separate outputs; NEVER mixed.
- H1: Edge - Control, fixed-G0 gap (d>u minus d=u), BOTH ratio-of-means and mean-of-block-ratios
  labeled separately, descriptive t CI (df=3), exhaustive 4^4 block bootstrap CI, exact sign-flip
  and exact Wilcoxon signed-rank p-values (min p = 0.125 at n=4).
- Degree tiers 0-2, 3-5, 6+ separated into fixed_G0 and post_rewire.
- Simpson Kitagawa decomposition reporting BOTH low_gt_high (0-2 > 6+) and strict_decrease
  (0-2 > 3-5 > 6+) without choosing post-hoc.
- Transition groups (d=u -> d=u, d>u -> d=u, d>u -> d>u, d=u -> d>u).
- H3-H5: 72 single-factor checkpoints (P3-Init, P3-Neg, P3-Batch), reporting M_ratio,
  V_marginal_ratio, and Gamma_int (explicitly NOT variance shares).
- FACT_822 & 6+/one: analyzed independently; never pooled with WN18RR_7320; no causal H1 threshold.
- Delta_r: L2 and (1 - cosine) strictly separated; old definitions never overwritten.
- R2 vs R3 comparison: paired differences ONLY; NEVER pool R2 and R3 as independent blocks.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import toolkit_common as tc  # noqa: E402

TIERS = ("0-2", "3-5", "6+")
DUP_CLASSES = ("d=u", "d>u")
FACTOR_ARMS = {"P3-Init": "init", "P3-Neg": "neg", "P3-Batch": "batch"}


def _rank_abs(values: np.ndarray) -> np.ndarray:
    z = np.abs(np.asarray(values, dtype=np.float64))
    order = np.argsort(z, kind="mergesort")
    ranks = np.empty(len(z), dtype=np.float64)
    i = 0
    while i < len(z):
        j = i + 1
        while j < len(z) and z[order[j]] == z[order[i]]:
            j += 1
        ranks[order[i:j]] = (i + 1 + j) / 2.0
        i = j
    return ranks


def _rank_values(x: np.ndarray) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float64)
    order = np.argsort(arr, kind="mergesort")
    ranks = np.empty(len(arr), dtype=np.float64)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and arr[order[j]] == arr[order[i]]:
            j += 1
        ranks[order[i:j]] = (i + 1 + j) / 2.0
        i = j
    return ranks


def spearman_corr(x: np.ndarray, y: np.ndarray) -> float | None:
    xa = np.asarray(x, dtype=np.float64)
    ya = np.asarray(y, dtype=np.float64)
    if len(xa) < 3 or len(xa) != len(ya) or np.std(xa) == 0.0 or np.std(ya) == 0.0:
        return None
    if not (np.isfinite(xa).all() and np.isfinite(ya).all()):
        return None
    return float(np.corrcoef(_rank_values(xa), _rank_values(ya))[0, 1])


def ci95_block_t_descriptive(xs: list[float] | np.ndarray) -> list[float]:
    arr = np.asarray(xs, dtype=np.float64)
    if len(arr) != 4:
        raise ValueError(f"Descriptive block t-CI requires exactly 4 blocks, got {len(arr)}")
    mean = float(arr.mean())
    half = tc.STUDENT_T_95_DF3 * float(arr.std(ddof=1)) / 2.0
    return [mean - half, mean + half]


def ci95_exhaustive_4pow4(xs: list[float] | np.ndarray) -> list[float]:
    arr = np.asarray(xs, dtype=np.float64)
    if len(arr) != 4:
        raise ValueError(f"Exhaustive 4^4 bootstrap requires exactly 4 blocks, got {len(arr)}")
    means = np.array([float(np.mean(arr[list(idx)])) for idx in itertools.product(range(4), repeat=4)])
    return [
        float(np.quantile(means, 0.025, method="linear")),
        float(np.quantile(means, 0.975, method="linear")),
    ]


def exact_block_tests(xs: list[float] | np.ndarray) -> dict[str, Any]:
    arr = np.asarray(xs, dtype=np.float64)
    n = len(arr)
    if n != 4:
        raise ValueError(f"Exact block tests locked to n=4 blocks, got {n}")
    obs = abs(float(arr.mean()))
    perms = [abs(float(np.mean(arr * np.asarray(s)))) for s in itertools.product((-1.0, 1.0), repeat=n)]
    p_sign = sum(v >= obs - 1e-15 for v in perms) / len(perms)
    ranks = _rank_abs(arr)
    obs_w = abs(float(np.sum(np.sign(arr) * ranks)))
    w_stats = [abs(float(np.sum(np.asarray(s) * ranks))) for s in itertools.product((-1.0, 1.0), repeat=n)]
    p_wilcoxon = sum(v >= obs_w - 1e-15 for v in w_stats) / len(w_stats)
    return {
        "n_blocks": n,
        "exact_sign_flip_p_two_sided": float(p_sign),
        "exact_wilcoxon_signed_rank_p_two_sided": float(p_wilcoxon),
        "resolution_min_p": float(2.0 / (2**n)),
        "ci95_t_descriptive": ci95_block_t_descriptive(arr),
        "ci95_exhaustive_4pow4": ci95_exhaustive_4pow4(arr),
    }


def stratified_folds_deterministic(entities: list[str], buckets: list[str], salt: str, k: int = 5) -> np.ndarray:
    """Exact match to src.drift.crossfit.stratified_folds."""
    folds = np.zeros(len(entities), dtype=int)
    for bucket in sorted(set(buckets)):
        members = [i for i, b in enumerate(buckets) if b == bucket]
        members.sort(key=lambda i: hashlib.sha256(f"s5-fold|{salt}|{entities[i]}".encode("utf-8")).hexdigest())
        for rank, i in enumerate(members):
            folds[i] = rank % k
    return folds


def fit_centered_procrustes(
    a_fit: np.ndarray,
    b_fit: np.ndarray,
    *,
    min_rank_fraction: float = 0.90,
    max_orth_error: float = 1e-6,
    strict_geometry: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, float]]:
    """Centered orthogonal Procrustes SVD with full geometry diagnostics matching src.drift.crossfit._procrustes."""
    if a_fit.shape != b_fit.shape or a_fit.ndim != 2 or a_fit.shape[0] < 2:
        raise ValueError(f"Invalid Procrustes fit shapes: {a_fit.shape} vs {b_fit.shape}")
    if not (np.isfinite(a_fit).all() and np.isfinite(b_fit).all()):
        raise ValueError("Non-finite values in Procrustes fit matrix")
    ca = a_fit.mean(axis=0)
    cb = b_fit.mean(axis=0)
    u, s, vt = np.linalg.svd((b_fit - cb).T @ (a_fit - ca))
    q = u @ vt
    d = q.shape[0]
    tol = float(s.max() * max(a_fit.shape) * np.finfo(np.float64).eps) if s.size else 0.0
    rank = int(np.sum(s > tol))
    full_rank = min(a_fit.shape[1], a_fit.shape[0] - 1)
    rank_fraction = float(rank / full_rank) if full_rank > 0 else 0.0
    diff = q.T @ q - np.eye(d)
    orth_frob_norm = float(np.linalg.norm(diff, ord="fro") / d) if d > 0 else 0.0
    max_entry_err = float(np.max(np.abs(diff))) if diff.size else 0.0
    diag = {
        "rank": float(rank),
        "rank_fraction": rank_fraction,
        "min_singular_value": float(s.min()) if s.size else 0.0,
        "max_singular_value": float(s.max()) if s.size else 0.0,
        "orthogonality_error": orth_frob_norm,
        "max_entry_orthogonality_error": max_entry_err,
        "det_Q": float(np.linalg.det(q)),
    }
    if strict_geometry and (rank_fraction < min_rank_fraction or orth_frob_norm > max_orth_error):
        raise RuntimeError(f"Degenerate Procrustes geometry: {diag}")
    return q, ca, cb, diag


def cosine_delta(x: np.ndarray, y: np.ndarray, *, norm_floor: float = 1e-12) -> np.ndarray:
    nx = np.linalg.norm(x, axis=1)
    ny = np.linalg.norm(y, axis=1)
    if not (np.isfinite(nx).all() and np.isfinite(ny).all() and (nx > norm_floor).all() and (ny > norm_floor).all()):
        raise ValueError("Zero or non-finite embedding norm in cosine_delta")
    cos = np.sum((x / nx[:, None]) * (y / ny[:, None]), axis=1)
    return np.maximum(0.0, 1.0 - np.clip(cos, -1.0, 1.0))


def compute_deltas_v1_and_v2(
    a: np.ndarray,
    b: np.ndarray,
    fit_idx: np.ndarray,
    eval_idx: np.ndarray,
    fold_ids: np.ndarray,
    *,
    strict_geometry: bool = True,
) -> tuple[np.ndarray, np.ndarray, list[np.ndarray], dict[str, Any]]:
    """Compute Procrustes v1 (single full-fit) and v2 (5-fold mean) separately — NEVER mixed."""
    # V1: single centered Procrustes fit on all fit IDs (matches run_analysis.py / validation.py)
    q1, ca1, cb1, d1 = fit_centered_procrustes(a[fit_idx], b[fit_idx], strict_geometry=strict_geometry)
    delta_v1 = cosine_delta(a[eval_idx] - ca1, (b[eval_idx] - cb1) @ q1)

    # V2: 5-fold stratified within fit; average of 5 deltas on eval (matches extended_analysis.py)
    deltas_k: list[np.ndarray] = []
    qs_v2: list[np.ndarray] = []
    diags_v2: list[dict[str, float]] = []
    for f in sorted(set(int(x) for x in fold_ids.tolist())):
        tr = fit_idx[fold_ids != f]
        qf, caf, cbf, df = fit_centered_procrustes(a[tr], b[tr], strict_geometry=strict_geometry)
        deltas_k.append(cosine_delta(a[eval_idx] - caf, (b[eval_idx] - cbf) @ qf))
        qs_v2.append(qf)
        diags_v2.append(df)
    delta_v2 = np.mean(np.stack(deltas_k, axis=0), axis=0)
    return delta_v1, delta_v2, qs_v2, {"v1": d1, "v2_folds": diags_v2}


def compute_relation_shifts(ra: np.ndarray, rb: np.ndarray, qs: list[np.ndarray]) -> dict[str, np.ndarray]:
    """Separate L2 shift and (1 - cosine) angular shift for relations — never conflate them."""
    if ra.shape != rb.shape or not (np.isfinite(ra).all() and np.isfinite(rb).all()):
        raise ValueError("Invalid relation matrices for Delta_r")
    l2_list = []
    cos_list = []
    na = np.linalg.norm(ra, axis=1)
    nb = np.linalg.norm(rb, axis=1)
    if not ((na > 1e-12).all() and (nb > 1e-12).all()):
        raise ValueError("Zero-norm relation vector encountered in Delta_r")
    for q in qs:
        rbq = rb @ q
        l2_list.append(np.linalg.norm(rbq - ra, axis=1))
        nrbq = np.linalg.norm(rbq, axis=1)
        c = np.sum((rbq / nrbq[:, None]) * (ra / na[:, None]), axis=1)
        cos_list.append(np.maximum(0.0, 1.0 - np.clip(c, -1.0, 1.0)))
    return {
        "l2": np.mean(np.stack(l2_list, axis=0), axis=0),
        "one_minus_cos": np.mean(np.stack(cos_list, axis=0), axis=0),
        "norm_diff_b_minus_a": nb - na,
    }


def kitagawa_decomposition(
    low_by_class: dict[str, np.ndarray],
    high_by_class: dict[str, np.ndarray],
    classes: tuple[str, ...] = DUP_CLASSES,
) -> dict[str, Any] | None:
    """Symmetric Kitagawa decomposition of mean(low) - mean(high) into within-class + composition."""
    ml, mh, wl, wh = [], [], [], []
    for c in classes:
        x = np.asarray(low_by_class[c], dtype=np.float64)
        y = np.asarray(high_by_class[c], dtype=np.float64)
        if len(x) == 0 or len(y) == 0:
            return None
        ml.append(float(x.mean()))
        mh.append(float(y.mean()))
        wl.append(float(len(x)))
        wh.append(float(len(y)))
    wa = np.asarray(wl, dtype=np.float64)
    wb = np.asarray(wh, dtype=np.float64)
    wa /= wa.sum()
    wb /= wb.sum()
    ma = np.asarray(ml, dtype=np.float64)
    mb = np.asarray(mh, dtype=np.float64)
    within = float(sum(0.5 * (wa[i] + wb[i]) * (ma[i] - mb[i]) for i in range(len(classes))))
    comp = float(sum(0.5 * (ma[i] + mb[i]) * (wa[i] - wb[i]) for i in range(len(classes))))
    total = float(wa @ ma - wb @ mb)
    if not math.isclose(total, within + comp, rel_tol=0.0, abs_tol=1e-12):
        raise AssertionError("Kitagawa identity violated")
    return {
        "low_minus_high": total,
        "within": within,
        "composition": comp,
        "low_weights": dict(zip(classes, wa.tolist())),
        "high_weights": dict(zip(classes, wb.tolist())),
        "low_means": dict(zip(classes, ma.tolist())),
        "high_means": dict(zip(classes, mb.tolist())),
    }


def graph_entity_stats(triples: list[tuple[str, str, str]], ids: list[str]) -> dict[str, Any]:
    deg: collections.Counter[str] = collections.Counter()
    adj: dict[str, set[str]] = {v: set() for v in ids}
    rels: dict[str, set[str]] = {v: set() for v in ids}
    loops: collections.Counter[str] = collections.Counter()
    for h, r, t in triples:
        deg[h] += 1
        deg[t] += 1
        adj[h].add(t)
        adj[t].add(h)
        rels[h].add(r)
        rels[t].add(r)
        if h == t:
            loops[h] += 1
    dv = np.array([deg[v] for v in ids], dtype=np.int64)
    uv = np.array([len(adj[v]) for v in ids], dtype=np.int64)
    nrv = np.array([len(rels[v]) for v in ids], dtype=np.int64)
    bucket = np.where(dv <= 2, "0-2", np.where(dv <= 5, "3-5", "6+"))
    du = np.where(dv == uv, "d=u", "d>u")
    md = np.array([float(np.median([deg[n] for n in adj[v]])) if adj[v] else 0.0 for v in ids], dtype=np.float64)
    loop = np.array([loops[v] > 0 for v in ids], dtype=bool)
    return {"d": dv, "u": uv, "nr": nrv, "bucket": bucket, "du": du, "md": md, "loop": loop, "rels": rels}


def _load_real_graphs_and_roles(worktree_dir: Path) -> dict[str, Any]:
    """Import pinned graphs_p3 from worktree (requires pyarrow via PYTHONPATH=.cache/p2-deps)."""
    p2_dir = worktree_dir / "research_notes/M2-EXT-P3/phase2"
    if not p2_dir.is_dir():
        raise FileNotFoundError(f"Worktree phase2 directory not found: {p2_dir}")
    for p_str in (str(p2_dir), str(worktree_dir)):
        if p_str not in sys.path:
            sys.path.insert(0, p_str)
    import graphs_p3 as gg  # type: ignore[import-not-found]

    pins = gg.load_pins(worktree_dir)
    roles = gg.load_roles(pins, worktree_dir)
    role_by = roles["role_by_hash"]
    out: dict[str, Any] = {}
    for ds in tc.EXPECTED_DATASETS:
        if ds == "WN18RR":
            g0, _g1170, gr, diag = gg.build_wn_graphs(pins, roles, worktree_dir)
            if gr.graph_hash != gg.LOCKED_HASHES["WN18RR_7320"]:
                raise RuntimeError("WN18RR_7320 graph hash mismatch")
        else:
            g0, gr, diag = gg.build_fact_822(pins, roles, worktree_dir)
            if gr.graph_hash != gg.LOCKED_HASHES["FACT_822"]:
                raise RuntimeError("FACT_822 graph hash mismatch")
        ids = tc.read_strict_json(worktree_dir / f"outputs/ext_20261221_v1/e1/{ds}/entities.json")
        rel_list = tc.read_strict_json(worktree_dir / f"outputs/ext_20261221_v1/e1/{ds}/relations.json")
        role_arr = np.array([role_by[hashlib.sha256(v.encode("utf-8")).hexdigest()] for v in ids], dtype=np.int8)
        if [int(np.sum(role_arr == i)) for i in range(3)] != tc.EXPECTED_ROLE_COUNTS[ds]:
            raise RuntimeError(f"Role count mismatch for {ds}")
        st0 = graph_entity_stats(g0.triples, ids)
        st1 = graph_entity_stats(gr.triples, ids)
        if not np.array_equal(st0["bucket"], st1["bucket"]):
            raise RuntimeError(f"Degree buckets not preserved by rewiring in {ds}")
        out[ds] = {
            "ids": ids,
            "relations": rel_list,
            "roles": role_arr,
            "g0": g0.triples,
            "rewire": gr.triples,
            "stats0": st0,
            "stats1": st1,
            "diag": diag,
        }
    return out


def analyze_run(
    run_label: str,
    run_dir: Path,
    graph_data: dict[str, Any],
    *,
    strict_geometry: bool = True,
) -> dict[str, Any]:
    """Run full scientific post-analysis on a single verified P3 168-model run."""
    tc.check_forbidden_input_path(run_dir)
    models_dir = run_dir / "models"
    reg = tc.read_strict_json(run_dir / "registration.json")
    specs = tc.build_expected_specs_minimal(epochs=int(reg["epochs"]))
    by_key = {(s["dataset"], s["block_id"], s["pair_idx"], s["arm"]): s for s in specs}

    # Verify strict 1-factor isolation in spec before computing anything
    for ds in tc.EXPECTED_DATASETS:
        for b in tc.EXPECTED_BLOCKS:
            for p in range(3):
                bs = by_key[(ds, b, p, "P3-Base")]
                for arm, mask in (
                    ("P3-Init", (True, False, False)),
                    ("P3-Neg", (False, True, False)),
                    ("P3-Batch", (False, False, True)),
                    ("P3-FullRetrain", (True, True, True)),
                ):
                    ss = by_key[(ds, b, p, arm)]
                    if ss["neg_mode"] != "edge_keyed" or bs["neg_mode"] != "edge_keyed":
                        raise RuntimeError("Non-edge_keyed comparison forbidden")
                    diff_t = (
                        ss["init_seed"] != bs["init_seed"],
                        ss["neg_seed"] != bs["neg_seed"],
                        ss["batch_seed"] != bs["batch_seed"],
                    )
                    if diff_t != mask:
                        raise RuntimeError(f"Factor isolation violated for {ss['model_id']}")

    h1_effect_rows: list[dict[str, Any]] = []
    same_tier_rows: list[dict[str, Any]] = []
    simpson_rows: list[dict[str, Any]] = []
    transition_rows: list[dict[str, Any]] = []
    delta_r_pair_rows: list[dict[str, Any]] = []
    factor_pair_rows: list[dict[str, Any]] = []
    factor_summary_rows: list[dict[str, Any]] = []
    factor_contrast_rows: list[dict[str, Any]] = []
    fact_6plus_one_summary: list[dict[str, Any]] = []
    fact_6plus_one_by_rel: list[dict[str, Any]] = []
    residual_corr_rows: list[dict[str, Any]] = []
    geometry_issues: list[dict[str, Any]] = []

    h1_summary: dict[str, Any] = {}
    same_tier_summary: list[dict[str, Any]] = []
    simpson_summary: list[dict[str, Any]] = []
    delta_r_summary: list[dict[str, Any]] = []

    for ds in tc.EXPECTED_DATASETS:
        D = graph_data[ds]
        ids: list[str] = D["ids"]
        rel_list: list[str] = D["relations"]
        rel_map = {r: i for i, r in enumerate(rel_list)}
        roles_arr: np.ndarray = D["roles"]
        fit_idx = np.flatnonzero(roles_arr == 0)
        ev_idx = np.flatnonzero(roles_arr == 2)
        st0 = D["stats0"]
        st1 = D["stats1"]
        folds = stratified_folds_deterministic(
            [ids[i] for i in fit_idx],
            st0["bucket"][fit_idx].tolist(),
            f"P3-R2-{ds}",
            5,
        )
        ev_st0 = {k: v[ev_idx] for k, v in st0.items() if isinstance(v, np.ndarray)}
        ev_st1 = {k: v[ev_idx] for k, v in st1.items() if isinstance(v, np.ndarray)}

        block_v1_diff = []
        block_v2_diff = []
        block_v1_gap_ctrl = []
        block_v1_gap_edge = []
        block_v2_gap_ctrl = []
        block_v2_gap_edge = []
        all_ctrl_v2: list[np.ndarray] = []
        all_edge_v2: list[np.ndarray] = []
        all_rc_l2: list[np.ndarray] = []
        all_re_l2: list[np.ndarray] = []
        all_rc_cos: list[np.ndarray] = []
        all_re_cos: list[np.ndarray] = []

        groups_ev = {
            "ALL_eval": np.ones(len(ev_idx), dtype=bool),
            "d=u": ev_st0["du"] == "d=u",
            "d>u": ev_st0["du"] == "d>u",
            "6plus_one": (ev_st0["bucket"] == "6+") & (ev_st0["nr"] == 1),
            "6plus_multi": (ev_st0["bucket"] == "6+") & (ev_st0["nr"] >= 2),
            **{f"bucket_{t}": ev_st0["bucket"] == t for t in TIERS},
        }
        factor_block_buckets: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)

        for b in tc.EXPECTED_BLOCKS:
            ctrl_v1_pairs, edge_v1_pairs = [], []
            ctrl_v2_pairs, edge_v2_pairs = [], []
            factor_v2_by_pair: dict[tuple[int, str], np.ndarray] = {}
            full_v2_by_pair: dict[int, np.ndarray] = {}

            for p in range(3):
                arms_arr: dict[str, dict[str, np.ndarray]] = {}
                for arm in tc.EXPECTED_ARMS:
                    sp = by_key[(ds, b, p, arm)]
                    arr = tc.safe_load_npz(models_dir / f"{sp['model_id']}.npz")
                    eids = [str(x) for x in arr["entity_ids"].tolist()]
                    if eids != ids:
                        raise RuntimeError(f"entity_ids order mismatch in {sp['model_id']}")
                    arms_arr[arm] = arr

                base_E, base_R = arms_arr["P3-Base"]["E"], arms_arr["P3-Base"]["R"]
                eb_E, eb_R = arms_arr["P3-Edge-Base"]["E"], arms_arr["P3-Edge-Base"]["R"]

                c_v1, c_v2, q_ctrl, g_ctrl = compute_deltas_v1_and_v2(
                    base_E, arms_arr["P3-FullRetrain"]["E"], fit_idx, ev_idx, folds, strict_geometry=strict_geometry
                )
                e_v1, e_v2, q_edge, g_edge = compute_deltas_v1_and_v2(
                    eb_E, arms_arr["P3-Edge-Retrain"]["E"], fit_idx, ev_idx, folds, strict_geometry=strict_geometry
                )
                ctrl_v1_pairs.append(c_v1)
                edge_v1_pairs.append(e_v1)
                ctrl_v2_pairs.append(c_v2)
                edge_v2_pairs.append(e_v2)
                full_v2_by_pair[p] = c_v2

                # Relation shifts: strictly separate L2 vs 1 - cosine
                rs_c = compute_relation_shifts(base_R, arms_arr["P3-FullRetrain"]["R"], q_ctrl)
                rs_e = compute_relation_shifts(eb_R, arms_arr["P3-Edge-Retrain"]["R"], q_edge)
                all_rc_l2.append(rs_c["l2"])
                all_re_l2.append(rs_e["l2"])
                all_rc_cos.append(rs_c["one_minus_cos"])
                all_re_cos.append(rs_e["one_minus_cos"])
                for state, rs in (("control_G0", rs_c), ("edge_native_rewire", rs_e)):
                    delta_r_pair_rows.append(
                        {
                            "run": run_label,
                            "dataset": ds,
                            "block": b,
                            "pair_idx": p,
                            "state": state,
                            "n_rel": int(len(rs["l2"])),
                            "mean_delta_r_l2": float(rs["l2"].mean()),
                            "median_delta_r_l2": float(np.median(rs["l2"])),
                            "mean_delta_r_one_minus_cos": float(rs["one_minus_cos"].mean()),
                            "median_delta_r_one_minus_cos": float(np.median(rs["one_minus_cos"])),
                            "mean_norm_diff_b_minus_a": float(rs["norm_diff_b_minus_a"].mean()),
                        }
                    )

                for arm in FACTOR_ARMS:
                    _fv1, fv2, _qf, _gf = compute_deltas_v1_and_v2(
                        base_E, arms_arr[arm]["E"], fit_idx, ev_idx, folds, strict_geometry=strict_geometry
                    )
                    factor_v2_by_pair[(p, arm)] = fv2

                del arms_arr

            # Aggregate 3 overlapping seed pairs inside block b
            c1 = np.mean(np.stack(ctrl_v1_pairs, axis=0), axis=0)
            e1 = np.mean(np.stack(edge_v1_pairs, axis=0), axis=0)
            c2 = np.mean(np.stack(ctrl_v2_pairs, axis=0), axis=0)
            e2 = np.mean(np.stack(edge_v2_pairs, axis=0), axis=0)
            all_ctrl_v2.append(c2)
            all_edge_v2.append(e2)

            block_v1_diff.append(float((e1 - c1).mean()))
            block_v2_diff.append(float((e2 - c2).mean()))
            du_m = ev_st0["du"] == "d=u"
            dgtu_m = ev_st0["du"] == "d>u"
            block_v1_gap_ctrl.append(float(c1[dgtu_m].mean() - c1[du_m].mean()))
            block_v1_gap_edge.append(float(e1[dgtu_m].mean() - e1[du_m].mean()))
            block_v2_gap_ctrl.append(float(c2[dgtu_m].mean() - c2[du_m].mean()))
            block_v2_gap_edge.append(float(e2[dgtu_m].mean() - e2[du_m].mean()))

            h1_effect_rows.append(
                {
                    "run": run_label,
                    "dataset": ds,
                    "block": b,
                    "method": "v1_full_fit",
                    "delta_control_mean": float(c1.mean()),
                    "delta_edge_mean": float(e1.mean()),
                    "edge_minus_control": float((e1 - c1).mean()),
                    "fixed_G0_gap_control": block_v1_gap_ctrl[-1],
                    "fixed_G0_gap_edge": block_v1_gap_edge[-1],
                }
            )
            h1_effect_rows.append(
                {
                    "run": run_label,
                    "dataset": ds,
                    "block": b,
                    "method": "v2_5fold_mean",
                    "delta_control_mean": float(c2.mean()),
                    "delta_edge_mean": float(e2.mean()),
                    "edge_minus_control": float((e2 - c2).mean()),
                    "fixed_G0_gap_control": block_v2_gap_ctrl[-1],
                    "fixed_G0_gap_edge": block_v2_gap_edge[-1],
                }
            )

            # Same-tier fixed-G0 gaps (v2)
            for tier in TIERS:
                ix_u = (ev_st0["bucket"] == tier) & du_m
                ix_r = (ev_st0["bucket"] == tier) & dgtu_m
                cg = float(c2[ix_r].mean() - c2[ix_u].mean()) if ix_u.any() and ix_r.any() else None
                eg = float(e2[ix_r].mean() - e2[ix_u].mean()) if ix_u.any() and ix_r.any() else None
                pct = ((cg - eg) / abs(cg)) if (ds == "WN18RR" and cg is not None and eg is not None and cg != 0.0) else None
                same_tier_rows.append(
                    {
                        "run": run_label,
                        "dataset": ds,
                        "block": b,
                        "method": "v2_5fold_mean",
                        "degree_tier": tier,
                        "n_du": int(ix_u.sum()),
                        "n_dgtu": int(ix_r.sum()),
                        "gap_control_dgtu_minus_du": cg,
                        "gap_edge_fixedG0": eg,
                        "gap_change_edge_minus_control": (eg - cg) if (cg is not None and eg is not None) else None,
                        "edge_minus_control_tier": float((e2 - c2)[ev_st0["bucket"] == tier].mean()),
                        "pct_reduction_signed_WN_only": pct,
                    }
                )

            # Simpson Kitagawa decomposition (control on G0, edge on post-rewire native state)
            for state, delta_vec, st_cur in (("control_G0", c2, ev_st0), ("edge_native_rewire", e2, ev_st1)):
                t_means = {t: float(delta_vec[st_cur["bucket"] == t].mean()) for t in TIERS}
                low_cls = {cl: delta_vec[(st_cur["bucket"] == "0-2") & (st_cur["du"] == cl)] for cl in DUP_CLASSES}
                high_cls = {cl: delta_vec[(st_cur["bucket"] == "6+") & (st_cur["du"] == cl)] for cl in DUP_CLASSES}
                kd = kitagawa_decomposition(low_cls, high_cls)
                simpson_rows.append(
                    {
                        "run": run_label,
                        "dataset": ds,
                        "block": b,
                        "method": "v2_5fold_mean",
                        "state": state,
                        "n_eval": int(len(ev_idx)),
                        "n_0_2": int(np.sum(st_cur["bucket"] == "0-2")),
                        "n_3_5": int(np.sum(st_cur["bucket"] == "3-5")),
                        "n_6plus": int(np.sum(st_cur["bucket"] == "6+")),
                        "mean_0_2": t_means["0-2"],
                        "mean_3_5": t_means["3-5"],
                        "mean_6plus": t_means["6+"],
                        "low_minus_high": t_means["0-2"] - t_means["6+"],
                        "low_gt_high": bool(t_means["0-2"] > t_means["6+"]),
                        "strict_decrease": bool(t_means["0-2"] > t_means["3-5"] > t_means["6+"]),
                        "kitagawa_within": kd["within"] if kd else None,
                        "kitagawa_composition": kd["composition"] if kd else None,
                    }
                )

            # Transition groups G0 -> post-rewire (same eval IDs)
            for c0 in DUP_CLASSES:
                for c1_cls in DUP_CLASSES:
                    ix = (ev_st0["du"] == c0) & (ev_st1["du"] == c1_cls)
                    if ix.any():
                        transition_rows.append(
                            {
                                "run": run_label,
                                "dataset": ds,
                                "block": b,
                                "method": "v2_5fold_mean",
                                "from_G0": c0,
                                "to_rewire": c1_cls,
                                "n_eval": int(ix.sum()),
                                "delta_control": float(c2[ix].mean()),
                                "delta_edge": float(e2[ix].mean()),
                                "edge_minus_control": float((e2 - c2)[ix].mean()),
                            }
                        )

            # H3-H5 factor isolation (M_ratio, V_marginal_ratio — NEVER variance share!)
            for gname, gmask in groups_ev.items():
                if not gmask.any():
                    continue
                for arm, fac in FACTOR_ARMS.items():
                    ms, vs = [], []
                    for p in range(3):
                        num = factor_v2_by_pair[(p, arm)][gmask]
                        den = full_v2_by_pair[p][gmask]
                        den_m = float(np.median(den))
                        den_v = float(np.mean(den))
                        if den_m < 1e-6 or den_v < 1e-6:
                            m_val = None
                            v_val = None
                            geometry_issues.append({"dataset": ds, "block": b, "pair_idx": p, "group": gname, "reason": "denominator_below_1e-6"})
                        else:
                            m_val = float(np.median(num)) / den_m
                            v_val = float(np.mean(num)) / den_v
                            ms.append(m_val)
                            vs.append(v_val)
                        factor_pair_rows.append(
                            {
                                "run": run_label,
                                "dataset": ds,
                                "block": b,
                                "pair_idx": p,
                                "group": gname,
                                "n_entities": int(gmask.sum()),
                                "factor": fac,
                                "M_ratio": m_val,
                                "V_marginal_ratio": v_val,
                                "metric_warning": "NOT_VARIANCE_SHARE",
                            }
                        )
                    if len(ms) == 3:
                        factor_block_buckets[(gname, fac)].append(
                            {"block": b, "n": int(gmask.sum()), "M": float(np.mean(ms)), "V": float(np.mean(vs))}
                        )

        # Dataset-level H1 summaries — v1 and v2 kept strictly separate!
        def _ratio_summary(g_ctrl: list[float], g_edge: list[float], apply_threshold: bool) -> dict[str, Any]:
            mc = float(np.mean(g_ctrl))
            me = float(np.mean(g_edge))
            ratio_of_means = ((mc - me) / abs(mc)) if (apply_threshold and mc != 0.0) else None
            mean_of_block_ratios = float(np.mean([(c - e) / abs(c) for c, e in zip(g_ctrl, g_edge)])) if (apply_threshold and all(c != 0.0 for c in g_ctrl)) else None
            return {
                "control_gap_mean": mc,
                "edge_gap_mean": me,
                "gap_diff_tests": exact_block_tests(np.asarray(g_edge) - np.asarray(g_ctrl)),
                "pct_reduction_ratio_of_means": ratio_of_means,
                "pct_reduction_mean_of_block_ratios": mean_of_block_ratios,
            }

        is_primary = ds == "WN18RR"
        h1_summary[ds] = {
            "role": "primary_H1" if is_primary else "exploratory_only_no_causal_threshold",
            "n_independent_blocks": 4,
            "n_overlapping_seed_pairs_per_block": 3,
            "v1_full_fit": {
                "block_edge_minus_control": block_v1_diff,
                "mean_edge_minus_control": float(np.mean(block_v1_diff)),
                "tests": exact_block_tests(block_v1_diff),
                "fixed_G0_pooled": _ratio_summary(block_v1_gap_ctrl, block_v1_gap_edge, is_primary),
            },
            "v2_5fold_mean": {
                "block_edge_minus_control": block_v2_diff,
                "mean_edge_minus_control": float(np.mean(block_v2_diff)),
                "tests": exact_block_tests(block_v2_diff),
                "fixed_G0_pooled": _ratio_summary(block_v2_gap_ctrl, block_v2_gap_edge, is_primary),
            },
        }

        for tier in TIERS:
            rr = [x for x in same_tier_rows if x["dataset"] == ds and x["degree_tier"] == tier]
            cg = [x["gap_control_dgtu_minus_du"] for x in rr if x["gap_control_dgtu_minus_du"] is not None]
            eg = [x["gap_edge_fixedG0"] for x in rr if x["gap_edge_fixedG0"] is not None]
            diffs = [x["edge_minus_control_tier"] for x in rr]
            pcts = [x["pct_reduction_signed_WN_only"] for x in rr if x["pct_reduction_signed_WN_only"] is not None]
            same_tier_summary.append(
                {
                    "run": run_label,
                    "dataset": ds,
                    "degree_tier": tier,
                    "n_du": rr[0]["n_du"],
                    "n_dgtu": rr[0]["n_dgtu"],
                    "control_gap_mean": float(np.mean(cg)) if cg else None,
                    "edge_gap_mean": float(np.mean(eg)) if eg else None,
                    "gap_change_tests": exact_block_tests(np.asarray(eg) - np.asarray(cg)) if len(cg) == 4 and len(eg) == 4 else None,
                    "edge_minus_control_tests": exact_block_tests(diffs),
                    "n_blocks_negative": int(sum(x < 0 for x in diffs)),
                    "pct_reduction_mean_of_block_ratios_WN_only": float(np.mean(pcts)) if (is_primary and len(pcts) == 4) else None,
                    "pct_reduction_ratio_of_means_WN_only": ((float(np.mean(cg)) - float(np.mean(eg))) / abs(float(np.mean(cg)))) if (is_primary and len(cg) == 4 and float(np.mean(cg)) != 0.0) else None,
                }
            )

        for state in ("control_G0", "edge_native_rewire"):
            rr = [x for x in simpson_rows if x["dataset"] == ds and x["state"] == state]
            simpson_summary.append(
                {
                    "run": run_label,
                    "dataset": ds,
                    "state": state,
                    "mean_0_2": float(np.mean([x["mean_0_2"] for x in rr])),
                    "mean_3_5": float(np.mean([x["mean_3_5"] for x in rr])),
                    "mean_6plus": float(np.mean([x["mean_6plus"] for x in rr])),
                    "mean_low_minus_high": float(np.mean([x["low_minus_high"] for x in rr])),
                    "low_gt_high_blocks": int(sum(x["low_gt_high"] for x in rr)),
                    "strict_decrease_blocks": int(sum(x["strict_decrease"] for x in rr)),
                    "mean_kitagawa_within": float(np.mean([x["kitagawa_within"] for x in rr if x["kitagawa_within"] is not None])),
                    "mean_kitagawa_composition": float(np.mean([x["kitagawa_composition"] for x in rr if x["kitagawa_composition"] is not None])),
                }
            )

        # H3-H5 summaries & contrasts
        for (gname, fac), rr in sorted(factor_block_buckets.items()):
            if len(rr) != 4:
                continue
            ms = [x["M"] for x in rr]
            vs = [x["V"] for x in rr]
            have_all = all(len(factor_block_buckets[(gname, f)]) == 4 for f in ("init", "neg", "batch"))
            gamma_mean = None
            if have_all:
                gammas = [
                    1.0 - sum(factor_block_buckets[(gname, f)][i]["V"] for f in ("init", "neg", "batch"))
                    for i in range(4)
                ]
                gamma_mean = float(np.mean(gammas))
            factor_summary_rows.append(
                {
                    "run": run_label,
                    "dataset": ds,
                    "group": gname,
                    "factor": fac,
                    "n_entities": rr[0]["n"],
                    "M_mean4": float(np.mean(ms)),
                    "M_CI95_t_descriptive": ci95_block_t_descriptive(ms),
                    "M_CI95_exhaustive_4pow4": ci95_exhaustive_4pow4(ms),
                    "V_mean4": float(np.mean(vs)),
                    "V_CI95_t_descriptive": ci95_block_t_descriptive(vs),
                    "Gamma_int_mean4": gamma_mean,
                    "interpretation": "Shift magnitude / marginal squared-displacement ratio; NOT variance share",
                }
            )
        for gname in sorted({g for g, _f in factor_block_buckets}):
            have = {
                f: np.array([x["M"] for x in factor_block_buckets[(gname, f)]])
                for f in ("init", "neg", "batch")
                if len(factor_block_buckets[(gname, f)]) == 4
            }
            for f1, f2 in (("init", "neg"), ("init", "batch"), ("neg", "batch")):
                if f1 in have and f2 in have:
                    z = have[f1] - have[f2]
                    t = exact_block_tests(z)
                    factor_contrast_rows.append(
                        {
                            "run": run_label,
                            "dataset": ds,
                            "group": gname,
                            "contrast": f"{f1}-{f2}",
                            "mean_diff": float(z.mean()),
                            "ci95_t_descriptive": t["ci95_t_descriptive"],
                            "ci95_exhaustive_4pow4": t["ci95_exhaustive_4pow4"],
                            "exact_sign_flip_p": t["exact_sign_flip_p_two_sided"],
                        }
                    )

        # Delta_r summary (L2 vs 1 - cosine strictly separate)
        delta_r_summary.append(
            {
                "run": run_label,
                "dataset": ds,
                "n_rel": int(len(rel_list)),
                "l2_control_mean": float(np.mean(np.stack(all_rc_l2, axis=0))),
                "l2_edge_mean": float(np.mean(np.stack(all_re_l2, axis=0))),
                "one_minus_cos_control_mean": float(np.mean(np.stack(all_rc_cos, axis=0))),
                "one_minus_cos_edge_mean": float(np.mean(np.stack(all_re_cos, axis=0))),
            }
        )

        # Cell-centered residual vs equal-weighted incident relation L2 / cosine shift
        # (Explicitly labeled as NOT Phase 1 D-model residual!)
        c_mean_all = np.mean(np.stack(all_ctrl_v2, axis=0), axis=0)
        e_mean_all = np.mean(np.stack(all_edge_v2, axis=0), axis=0)
        for state, d_vec, st_cur, triples_cur, r_l2_list, r_cos_list in (
            ("control_G0", c_mean_all, ev_st0, D["g0"], all_rc_l2, all_rc_cos),
            ("edge_native_rewire", e_mean_all, ev_st1, D["rewire"], all_re_l2, all_re_cos),
        ):
            incident: dict[str, set[int]] = {v: set() for v in ids}
            for h, r, t in triples_cur:
                ri = rel_map[r]
                incident[h].add(ri)
                incident[t].add(ri)
            mean_r_l2 = np.mean(np.stack(r_l2_list, axis=0), axis=0)
            mean_r_cos = np.mean(np.stack(r_cos_list, axis=0), axis=0)
            ent_rl2 = np.array([float(mean_r_l2[list(incident[ids[i]])].mean()) if incident[ids[i]] else 0.0 for i in ev_idx])
            ent_rcos = np.array([float(mean_r_cos[list(incident[ids[i]])].mean()) if incident[ids[i]] else 0.0 for i in ev_idx])
            resid = np.zeros(len(ev_idx), dtype=np.float64)
            for tier in TIERS:
                for cls in DUP_CLASSES:
                    ix = (st_cur["bucket"] == tier) & (st_cur["du"] == cls)
                    if ix.any():
                        resid[ix] = d_vec[ix] - float(np.median(d_vec[ix]))
            for gname in ("ALL_eval", "6plus_one", "6plus_multi", "d=u", "d>u"):
                m = groups_ev[gname]
                residual_corr_rows.append(
                    {
                        "run": run_label,
                        "dataset": ds,
                        "state": state,
                        "group": gname,
                        "n_entities": int(m.sum()),
                        "spearman_rho_l2": spearman_corr(resid[m], ent_rl2[m]),
                        "spearman_rho_one_minus_cos": spearman_corr(resid[m], ent_rcos[m]),
                        "residual_definition": "delta minus median within same-state degree x d/u cell (NOT Phase 1 D-model residual)",
                    }
                )

        # FACT exploratory 6+/one vs 6+/multi breakdown
        if ds == "FACT":
            for gname, mask in (("6plus_one", groups_ev["6plus_one"]), ("6plus_multi", groups_ev["6plus_multi"])):
                fact_6plus_one_summary.append(
                    {
                        "run": run_label,
                        "group": gname,
                        "n_eval": int(mask.sum()),
                        "n_total": int(np.sum((st0["bucket"] == "6+") & ((st0["nr"] == 1) if gname == "6plus_one" else (st0["nr"] >= 2)))),
                        "mean_delta_control_G0": float(c_mean_all[mask].mean()) if mask.any() else None,
                        "mean_delta_edge_native": float(e_mean_all[mask].mean()) if mask.any() else None,
                        "delta_change": float((e_mean_all - c_mean_all)[mask].mean()) if mask.any() else None,
                        "repeat_share_eval": float(np.mean(ev_st0["du"][mask] == "d>u")) if mask.any() else None,
                        "selfloop_share_eval": float(np.mean(ev_st0["loop"][mask])) if mask.any() else None,
                    }
                )
            all_one_idx = np.flatnonzero((st0["bucket"] == "6+") & (st0["nr"] == 1))
            rel_counter = collections.Counter(next(iter(st0["rels"][ids[i]])) for i in all_one_idx)
            for rel_name, cnt in sorted(rel_counter.items(), key=lambda x: (-x[1], x[0])):
                ev_m = groups_ev["6plus_one"] & np.array([rel_name in st0["rels"][ids[i]] for i in ev_idx], dtype=bool)
                fact_6plus_one_by_rel.append(
                    {
                        "run": run_label,
                        "relation": rel_name,
                        "n_total_6plus_one": int(cnt),
                        "n_eval": int(ev_m.sum()),
                        "delta_control_mean_eval": float(c_mean_all[ev_m].mean()) if ev_m.any() else None,
                        "delta_edge_mean_eval": float(e_mean_all[ev_m].mean()) if ev_m.any() else None,
                    }
                )

    return {
        "run_label": run_label,
        "run_dir": str(run_dir),
        "generated_at_utc": tc.utc_now_iso(),
        "non_pooling_policy": "WN18RR_7320 (primary) and FACT_822 (exploratory) kept strictly separate; R2 and R3 NEVER pooled as n=8.",
        "h1_summary": h1_summary,
        "same_tier_summary": same_tier_summary,
        "simpson_summary": simpson_summary,
        "delta_r_summary": delta_r_summary,
        "fact_6plus_one_summary": fact_6plus_one_summary,
        "geometry_issues": geometry_issues,
        "tables": {
            "h1_effect_by_block": h1_effect_rows,
            "h1_same_tier_by_block": same_tier_rows,
            "h1_simpson_by_block": simpson_rows,
            "h1_transitions_by_block": transition_rows,
            "delta_r_by_pair": delta_r_pair_rows,
            "h3_h5_pair_metrics": factor_pair_rows,
            "h3_h5_summary": factor_summary_rows,
            "h3_h5_contrasts": factor_contrast_rows,
            "fact_6plus_one_by_relation": fact_6plus_one_by_rel,
            "residual_delta_r_spearman": residual_corr_rows,
        },
    }


def compare_scientific_summaries(r2_an: dict[str, Any], r3_an: dict[str, Any]) -> dict[str, Any]:
    """Side-by-side R3 - R2 comparison without ever pooling R2 and R3 into independent replicates."""
    diffs: dict[str, Any] = {
        "pooling_performed": False,
        "n_independent_blocks_max": 4,
        "note": "R2 and R3 share identical graphs, commit, and seeds (13/37/101); differences quantify replication stability, NOT new samples.",
        "h1_edge_minus_control_diff": {},
    }
    for ds in tc.EXPECTED_DATASETS:
        diffs["h1_edge_minus_control_diff"][ds] = {}
        for method in ("v1_full_fit", "v2_5fold_mean"):
            r2_val = r2_an["h1_summary"][ds][method]["mean_edge_minus_control"]
            r3_val = r3_an["h1_summary"][ds][method]["mean_edge_minus_control"]
            diffs["h1_edge_minus_control_diff"][ds][method] = {
                "r2_mean": r2_val,
                "r3_mean": r3_val,
                "r3_minus_r2": r3_val - r2_val,
                "exact_equal": r2_val == r3_val,
            }
    return diffs


def write_analysis_outputs(out_dir: Path, payload: dict[str, Any]) -> None:
    tc.check_safe_output_dir(out_dir)
    out_dir.mkdir(parents=True, exist_ok=False)
    # Write summary without giant nested tables inside JSON
    compact = {k: v for k, v in payload.items() if k != "runs"}
    if "runs" in payload:
        compact["runs"] = {lbl: {k: v for k, v in data.items() if k != "tables"} for lbl, data in payload["runs"].items()}
    tc.write_json_exclusive(out_dir / "post_analysis_summary.json", compact)
    for lbl, data in payload.get("runs", {}).items():
        for tname, rows in data["tables"].items():
            if rows:
                tc.write_csv_exclusive(out_dir / f"{lbl}_{tname}.csv", rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="P3 R2/R3 scientific post-analysis pipeline (CPU-only, read-only)")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--mode", choices=("r2-only", "r3-only", "compare"), default="compare")
    parser.add_argument("--r2-dir", type=Path, default=None)
    parser.add_argument("--r3-dir", type=Path, default=None)
    parser.add_argument("--worktree-dir", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    cfg = tc.load_config(args.config)
    r2_dir = args.r2_dir or (Path(cfg["r2_dir"]) if cfg.get("r2_dir") else None)
    r3_dir = args.r3_dir or (Path(cfg["r3_dir"]) if cfg.get("r3_dir") else None)
    wt = args.worktree_dir or (Path(cfg["worktree_dir"]) if cfg.get("worktree_dir") else None)
    if wt is None:
        parser.error("--worktree-dir (or config worktree_dir) required for real graph reconstruction")

    if args.dry_run:
        if args.out_dir is not None:
            tc.check_safe_output_dir(args.out_dir)
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "mode": args.mode,
                    "r2_dir": str(r2_dir) if r2_dir else None,
                    "r3_dir": str(r3_dir) if r3_dir else None,
                    "worktree_dir": str(wt),
                    "out_dir": str(args.out_dir) if args.out_dir else None,
                    "pooling_r2_r3": False,
                },
                indent=2,
            )
        )
        return 0

    graph_data = _load_real_graphs_and_roles(wt)
    runs_out: dict[str, Any] = {}
    status = "PASS"
    if args.mode in ("r2-only", "compare"):
        if r2_dir is None or not r2_dir.is_dir():
            raise FileNotFoundError(f"R2 directory missing: {r2_dir}")
        runs_out["R2"] = analyze_run("R2", r2_dir, graph_data)
    if args.mode in ("r3-only", "compare"):
        if r3_dir is None or not r3_dir.is_dir():
            status = "INCOMPLETE"
        else:
            runs_out["R3"] = analyze_run("R3", r3_dir, graph_data)

    r2_r3_diff = None
    if "R2" in runs_out and "R3" in runs_out:
        r2_r3_diff = compare_scientific_summaries(runs_out["R2"], runs_out["R3"])

    payload = {
        "toolkit_version": tc.TOOLKIT_VERSION,
        "mode": args.mode,
        "status": status,
        "generated_at_utc": tc.utc_now_iso(),
        "r2_r3_comparison": r2_r3_diff,
        "runs": runs_out,
    }
    if args.out_dir is not None:
        write_analysis_outputs(args.out_dir, payload)
    print(json.dumps({"status": status, "runs_analyzed": sorted(runs_out.keys()), "out_dir": str(args.out_dir) if args.out_dir else None}, indent=2))
    return 0 if status == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
