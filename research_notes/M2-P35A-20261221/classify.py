"""P3.5a independent verification and out-of-sample multi-feature classification analysis."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import experiment as base
import numpy as np
import reference as ref
import results as res
import run as r

AN = r.OUT / "analysis"
RAW = r.OUT / "raw"
TIERS = {
    "F6_p34b": list(r.F6_IDX),
    "F17_nocorr": list(r.F17_IDX),
    "F18_all": list(r.F18_IDX),
}
MODELS = ("BestSingle", "LogReg_L2", "QDA_Reg", "RBF_Kernel")


def auroc_fast(y_true: np.ndarray, score: np.ndarray) -> float:
    pos = np.sort(score[y_true == 1])
    neg = np.sort(score[y_true == 0])
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    lo = np.searchsorted(neg, pos, side="left")
    hi = np.searchsorted(neg, pos, side="right")
    return float((lo.sum() + 0.5 * (hi - lo).sum()) / (len(pos) * len(neg)))


def tpr_at_fpr5(y_true: np.ndarray, score: np.ndarray) -> float:
    neg = score[y_true == 0]
    pos = score[y_true == 1]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    thr = float(np.quantile(neg, 0.95, method="linear"))
    return float((pos > thr).mean())


def rep_mcse_auroc(
    y_rep: np.ndarray, score_pos_rep: np.ndarray, score_neg_rep: np.ndarray
) -> float:
    """Independent per-replication MCSE across the 128 held-out test reps."""
    n_rep = score_pos_rep.shape[0]
    vals = np.empty(n_rep, dtype=np.float64)
    for i in range(n_rep):
        sc = np.concatenate([score_pos_rep[i].ravel(), score_neg_rep[i].ravel()])
        vals[i] = auroc_fast(y_rep, sc)
    return float(vals.std(ddof=1) / math.sqrt(n_rep))


def standardize_fit_apply(
    x_tr: np.ndarray, x_te: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    mu = x_tr.mean(axis=0, dtype=np.float64)
    sd = x_tr.std(axis=0, dtype=np.float64)
    sd = np.where(sd > 1e-12, sd, 1.0)
    return (x_tr - mu) / sd, (x_te - mu) / sd


def fit_predict_best_single(
    x_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray
) -> tuple[np.ndarray, int, int]:
    best_j = 0
    best_sgn = 1
    best_auc = -1.0
    for j in range(x_tr.shape[1]):
        auc = auroc_fast(y_tr, x_tr[:, j])
        sgn = 1 if auc >= 0.5 else -1
        u_auc = auc if sgn == 1 else (1.0 - auc)
        if u_auc > best_auc:
            best_auc = u_auc
            best_j = j
            best_sgn = sgn
    return float(best_sgn) * x_te[:, best_j], best_j, best_sgn


def fit_predict_logreg_l2(
    x_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray, lam: float = 1e-2
) -> np.ndarray:
    n, d = x_tr.shape
    a_tr = np.empty((n, d + 1), dtype=np.float64)
    a_tr[:, 0] = 1.0
    a_tr[:, 1:] = x_tr
    w = np.zeros(d + 1, dtype=np.float64)
    reg = np.full(d + 1, lam, dtype=np.float64)
    reg[0] = 0.0
    for _ in range(25):
        z = np.clip(a_tr @ w, -35.0, 35.0)
        p = 1.0 / (1.0 + np.exp(-z))
        wt = np.maximum(p * (1.0 - p), 1e-12)
        grad = a_tr.T @ (p - y_tr) + reg * w
        hess = (a_tr.T * wt) @ a_tr + np.diag(reg)
        step = np.linalg.solve(hess, grad)
        w -= step
        if float(np.max(np.abs(step))) < 1e-8:
            break
    return w[0] + x_te @ w[1:]


def fit_predict_qda_reg(
    x_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray, shrink: float = 0.05
) -> np.ndarray:
    d = x_tr.shape[1]
    eye = np.eye(d, dtype=np.float64)
    x0 = x_tr[y_tr == 0]
    x1 = x_tr[y_tr == 1]
    mu0 = x0.mean(axis=0)
    mu1 = x1.mean(axis=0)
    s0 = (1.0 - shrink) * np.cov(x0, rowvar=False, ddof=1) + shrink * eye
    s1 = (1.0 - shrink) * np.cov(x1, rowvar=False, ddof=1) + shrink * eye
    s0 = np.atleast_2d(s0)
    s1 = np.atleast_2d(s1)
    _, ld0 = np.linalg.slogdet(s0)
    _, ld1 = np.linalg.slogdet(s1)
    d0 = x_te - mu0
    d1 = x_te - mu1
    q0 = np.sum(d0 * np.linalg.solve(s0, d0.T).T, axis=1)
    q1 = np.sum(d1 * np.linalg.solve(s1, d1.T).T, axis=1)
    prior = math.log(max(len(x1), 1) / max(len(x0), 1))
    return 0.5 * (ld0 - ld1 + q0 - q1) + prior


def _sq_dists(x: np.ndarray, c: np.ndarray) -> np.ndarray:
    x2 = np.sum(x * x, axis=1, keepdims=True)
    c2 = np.sum(c * c, axis=1, keepdims=True).T
    return np.maximum(x2 + c2 - 2.0 * (x @ c.T), 0.0)


def fit_predict_rbf_nystrom(
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    x_te: np.ndarray,
    n_landmarks: int = 256,
    lam: float = 1e-2,
) -> np.ndarray:
    d = x_tr.shape[1]
    gamma = 1.0 / float(d)
    idx0 = np.flatnonzero(y_tr == 0)
    idx1 = np.flatnonzero(y_tr == 1)
    half = n_landmarks // 2
    sel0 = idx0[np.linspace(0, len(idx0) - 1, min(half, len(idx0)), dtype=int)]
    sel1 = idx1[np.linspace(0, len(idx1) - 1, min(half, len(idx1)), dtype=int)]
    centers = np.vstack([x_tr[sel0], x_tr[sel1]])
    k_tr = np.exp(-gamma * _sq_dists(x_tr, centers))
    k_te = np.exp(-gamma * _sq_dists(x_te, centers))
    m = centers.shape[0]
    a_mat = k_tr.T @ k_tr + lam * np.eye(m, dtype=np.float64)
    b_vec = k_tr.T @ y_tr
    w = np.linalg.solve(a_mat, b_vec)
    return k_te @ w


def fit_predict_model(
    model: str, x_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray
) -> tuple[np.ndarray, dict[str, Any]]:
    x_trs, x_tes = standardize_fit_apply(x_tr, x_te)
    if model == "BestSingle":
        sc, j, sgn = fit_predict_best_single(x_trs, y_tr, x_tes)
        return sc, dict(best_idx=j, best_sign=sgn)
    if model == "LogReg_L2":
        return fit_predict_logreg_l2(x_trs, y_tr, x_tes), {}
    if model == "QDA_Reg":
        return fit_predict_qda_reg(x_trs, y_tr, x_tes), {}
    if model == "RBF_Kernel":
        return fit_predict_rbf_nystrom(x_trs, y_tr, x_tes), {}
    raise ValueError(model)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("x", encoding="utf8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def verify_raw(token: str) -> list[dict[str, Any]]:
    r.check_reg(token)
    receipts = [
        json.loads(line)
        for line in (RAW / "receipts.jsonl").read_text(encoding="utf8").splitlines()
        if line.strip()
    ]
    for rec in receipts:
        p = RAW / rec["file"]
        if r.sha(p) != rec["sha256"]:
            raise RuntimeError(f"SHA mismatch on {rec['file']}")
    print(f"[VERIFY] {len(receipts)}/{len(receipts)} raw chunk SHA-256 verified")

    # CPU spot re-simulation on 16 blocks from the actual production run
    checked = 0
    max_err = 0.0
    for sc_name, sc_id in zip(r.SCENES[1:], r.SCENE_IDS[1:], strict=True):
        for size in r.SIZES:
            c0e1 = np.load(RAW / f"c0e1_{sc_name}_{size}.npz")["feats"]
            for g in (0, 7):
                ent = base.make_entity_batch("id", g, 0, 1)
                cpu = ref.cpu_block(ent, 0, 0, sc_id, 1, size, g, 0, r.SEED)
                err = float(np.max(np.abs(c0e1[0, g, 0] - cpu["feats0"])))
                max_err = max(max_err, err)
                assert err <= 1e-11, f"Spot check C0E1 {sc_name} s={size} g={g}: {err}"
                checked += 1
    for size in r.SIZES:
        fn = np.load(RAW / f"feats_none_{size}_c00.npz")["feats"]
        for g in (0, 7):
            ent = base.make_entity_batch("id", g, 0, 1)
            cpu = ref.cpu_block(ent, 0, 0, 0, 0, size, g, 0, r.SEED)
            err0 = float(np.max(np.abs(fn[0, g, 0, 0].astype(np.float64) - cpu["feats0"])))
            erra = float(
                np.max(np.abs(fn[0, g, 0, 1:].astype(np.float64) - cpu["feats_all"].reshape(81, r.NFEAT)))
            )
            max_err = max(max_err, err0, erra)
            assert max(err0, erra) <= 1e-5, f"Spot check none f32 s={size} g={g}: {err0}, {erra}"
            checked += 1
    print(f"[VERIFY] {checked}/16 CPU spot re-simulations matched (max_err={max_err:.2e})")
    return receipts


def calibration_ref() -> tuple[list[dict[str, Any]], int]:
    rows: list[dict[str, Any]] = []
    n_wilson = 0
    for sc_name in r.SCENES:
        for size in r.SIZES:
            if sc_name == "none":
                chunks = [np.load(RAW / f"cal_none_{size}_c{ch:02d}.npz") for ch in range(r.REPS // r.BATCH)]
                nh = np.concatenate([c["null_hits"] for c in chunks], axis=0)
                hf = np.concatenate([c["hflags"] for c in chunks], axis=0)
                for c in chunks:
                    c.close()
            else:
                z = np.load(RAW / f"cal_{sc_name}_{size}.npz")
                nh = z["null_hits"]
                hf = z["hflags"]
                z.close()
            for mi, mname in enumerate(r.CAL_METHODS):
                # nh shape: [256, 8, 48, 2, 3]
                # Per-rep, per-context, per-degree cell check (Wilson 95% CI vs 0.05)
                ok_cells = np.zeros((r.REPS, 24), dtype=bool)
                n_ents_list = []
                for g in range(8):
                    ent = base.make_entity_batch("id", g, 0, 1)
                    n_ents_list.append((int(ent["n0"]), int(ent["n1"]), size))
                for rep in range(r.REPS):
                    for g in range(8):
                        n0, n1, n2 = n_ents_list[g]
                        for bi, nb in enumerate((n0, n1, n2)):
                            hits = int(nh[rep, g, :, mi, bi].sum())
                            tot = 48 * nb
                            w_ok = bool(res.wilson_check(hits, tot)[0])
                            ok_cells[rep, g * 3 + bi] = w_ok
                            n_wilson += 1
                all_ok = int(ok_cells.all(axis=1).sum())
                inside_mean = float(ok_cells.sum(axis=1).mean())
                any_fail = r.REPS - all_ok
                hub_fpr = float(hf[:, :, :, mi, :].mean())
                # Hub per-ID squared error (percentage points^2) using split halves
                id_r1 = hf[:128, :, :, mi, :].mean(axis=(0, 2)) * 100.0
                id_r2 = hf[128:, :, :, mi, :].mean(axis=(0, 2)) * 100.0
                mse_hub = float(np.mean((id_r1 - 5.0) * (id_r2 - 5.0)))
                rows.append(
                    dict(
                        scene=sc_name,
                        size=size,
                        method=mname,
                        reps=r.REPS,
                        all_ok=all_ok,
                        any_fail=any_fail,
                        inside_mean=round(inside_mean, 4),
                        hub_fpr=round(hub_fpr, 6),
                        hub_mse_pp2=round(mse_hub, 4),
                    )
                )
    print(f"[CAL] Built {len(rows)} calibration_ref rows ({n_wilson} Wilson 95% CI decisions)")
    return rows, n_wilson


def load_none_feats(size: int) -> np.ndarray:
    parts = []
    for ch in range(r.REPS // r.BATCH):
        with np.load(RAW / f"feats_none_{size}_c{ch:02d}.npz") as z:
            parts.append(z["feats"])
    return np.concatenate(parts, axis=0)  # [256, 8, 48, 82, 18] float32


def main(token: str) -> None:
    t0 = time.perf_counter()
    receipts = verify_raw(token)
    AN.mkdir(exist_ok=False)

    cal_rows, n_wilson = calibration_ref()
    write_csv(AN / "calibration_ref.csv", cal_rows)

    single_rows: list[dict[str, Any]] = []
    pw_rows: list[dict[str, Any]] = []
    comp_rows: list[dict[str, Any]] = []
    trans_rows: list[dict[str, Any]] = []

    cfg_meta: list[tuple[int, float, str, float]] = [(0, 0.0, "null", 0.0)]
    for ai, amp in enumerate(r.AMPS):
        for fi, frac in enumerate(r.FRACS):
            for pi, pat in enumerate(r.PATS):
                cfg_meta.append((1 + ai * 27 + fi * 3 + pi, amp, pat, frac))

    y_rep_1 = np.concatenate([np.ones(384, dtype=np.float64), np.zeros(384, dtype=np.float64)])
    n_tr_b = r.TRAIN_REPS * 8 * 48
    n_te_b = (r.REPS - r.TRAIN_REPS) * 8 * 48
    y_bin_tr = np.concatenate([np.ones(n_tr_b, dtype=np.float64), np.zeros(n_tr_b, dtype=np.float64)])
    y_bin_te = np.concatenate([np.ones(n_te_b, dtype=np.float64), np.zeros(n_te_b, dtype=np.float64)])

    # Deterministic balanced subsample indices for Composite/Transfer (max 49,152 pos + 49,152 neg on train)
    # Use 600 blocks per drift config across reps 0..127 -> 81 * 600 = 48,600 pos vs 48,600 neg (balanced!)
    rng = np.random.default_rng(r.SEED + 777)

    for size in r.SIZES:
        fn = load_none_feats(size)  # [256, 8, 48, 82, 18]
        # Pre-slice train/test flattened indices for balanced pooled training
        tr_flat_81 = fn[: r.TRAIN_REPS].reshape(n_tr_b, 82, r.NFEAT)
        te_flat_81 = fn[r.TRAIN_REPS :].reshape(n_te_b, 82, r.NFEAT)
        pos_sel_pool = rng.integers(0, n_tr_b, size=(81, 600))
        x_pool_pos = np.concatenate(
            [tr_flat_81[pos_sel_pool[ci], ci + 1] for ci in range(81)], axis=0
        ).astype(np.float64)

        for sc_name in r.SCENES[1:]:
            with np.load(RAW / f"c0e1_{sc_name}_{size}.npz") as z:
                e1 = z["feats"]  # [256, 8, 48, 18] float64
            e1_tr = e1[: r.TRAIN_REPS].reshape(n_tr_b, r.NFEAT)
            e1_te = e1[r.TRAIN_REPS :].reshape(n_te_b, r.NFEAT)
            neg_pool_idx = rng.choice(n_tr_b, size=x_pool_pos.shape[0], replace=False)
            x_pool_neg = e1_tr[neg_pool_idx]

            # -----------------------------------------------------------------
            # Protocol 1: Single-feature AUROC (all 18 feats x 82 configs)
            # -----------------------------------------------------------------
            for cfg_i, amp, pat, frac in cfg_meta:
                pos_te = te_flat_81[:, cfg_i].astype(np.float64)
                for fj, fname in enumerate(r.FEAT_NAMES):
                    sc_te = np.concatenate([pos_te[:, fj], e1_te[:, fj]])
                    raw_auc = auroc_fast(y_bin_te, sc_te)
                    single_rows.append(
                        dict(
                            scene=sc_name,
                            size=size,
                            cfg=cfg_i,
                            amp=amp,
                            pat=pat,
                            frac=frac,
                            feature=fname,
                            raw_auroc=round(raw_auc, 6),
                            unsigned_auroc=round(max(raw_auc, 1.0 - raw_auc), 6),
                        )
                    )

            # -----------------------------------------------------------------
            # Protocol 1: Pointwise multi-feature (train & test per config)
            # -----------------------------------------------------------------
            # Run on all 82 configs for all 3 tiers x 4 models
            for cfg_i, amp, pat, frac in cfg_meta:
                pos_tr = tr_flat_81[:, cfg_i].astype(np.float64)
                pos_te = te_flat_81[:, cfg_i].astype(np.float64)
                x_tr_full = np.vstack([pos_tr, e1_tr])
                x_te_full = np.vstack([pos_te, e1_te])
                for tier_name, idxs in TIERS.items():
                    xt = x_tr_full[:, idxs]
                    xe = x_te_full[:, idxs]
                    for model in MODELS:
                        sc_te, meta = fit_predict_model(model, xt, y_bin_tr, xe)
                        auc = auroc_fast(y_bin_te, sc_te)
                        tpr5 = tpr_at_fpr5(y_bin_te, sc_te)
                        sc_pos_rep = sc_te[:n_te_b].reshape(r.REPS - r.TRAIN_REPS, 384)
                        sc_neg_rep = sc_te[n_te_b:].reshape(r.REPS - r.TRAIN_REPS, 384)
                        mcse = rep_mcse_auroc(y_rep_1, sc_pos_rep, sc_neg_rep)
                        pw_rows.append(
                            dict(
                                scene=sc_name,
                                size=size,
                                cfg=cfg_i,
                                amp=amp,
                                pat=pat,
                                frac=frac,
                                tier=tier_name,
                                model=model,
                                auroc=round(auc, 6),
                                mcse=round(mcse, 6),
                                tpr_at_fpr5=round(tpr5, 6),
                                best_feature=r.FEAT_NAMES[idxs[meta["best_idx"]]] if "best_idx" in meta else "",
                                best_sign=meta.get("best_sign", ""),
                            )
                        )

            # -----------------------------------------------------------------
            # Protocol 2A: Pooled_Unknown (train balanced on 81 drift vs C0E1)
            # -----------------------------------------------------------------
            x_tr_pool = np.vstack([x_pool_pos, x_pool_neg])
            y_tr_pool = np.concatenate(
                [np.ones(len(x_pool_pos), dtype=np.float64), np.zeros(len(x_pool_neg), dtype=np.float64)]
            )
            # Build held-out test matrix across 81 drift configs (600 per cfg = 48,600 balanced)
            pos_te_sel = rng.integers(0, n_te_b, size=(81, 600))
            x_te_pool_pos = np.concatenate(
                [te_flat_81[pos_te_sel[ci], ci + 1] for ci in range(81)], axis=0
            ).astype(np.float64)
            neg_te_sel = rng.choice(n_te_b, size=x_te_pool_pos.shape[0], replace=False)
            x_te_pool = np.vstack([x_te_pool_pos, e1_te[neg_te_sel]])
            y_te_pool = np.concatenate(
                [np.ones(len(x_te_pool_pos), dtype=np.float64), np.zeros(len(x_te_pool_pos), dtype=np.float64)]
            )
            # Also evaluate pooled models on representative individual test regimes
            key_cfgs = [
                (0, "null_0pct"),
                (1 + 2 * 27 + 1 * 3 + 0, "u_0.40_10pct"),
                (1 + 2 * 27 + 5 * 3 + 0, "u_0.40_40pct"),
                (1 + 2 * 27 + 6 * 3 + 0, "u_0.40_50pct"),
                (1 + 2 * 27 + 8 * 3 + 0, "u_0.40_75pct"),
                (1 + 2 * 27 + 5 * 3 + 1, "hub_0.40_40pct"),
                (1 + 2 * 27 + 5 * 3 + 2, "low_0.40_40pct"),
                (1 + 1 * 27 + 5 * 3 + 0, "u_0.25_40pct"),
                (1 + 0 * 27 + 5 * 3 + 0, "u_0.10_40pct"),
            ]
            for tier_name, idxs in TIERS.items():
                xt = x_tr_pool[:, idxs]
                eval_list = [x_te_pool[:, idxs]]
                for kc, _ in key_cfgs:
                    eval_list.append(np.vstack([te_flat_81[:, kc].astype(np.float64), e1_te])[:, idxs])
                xe_cat = np.vstack(eval_list)
                lens = [len(arr) for arr in eval_list]
                offs = np.cumsum([0, *lens])
                for model in MODELS:
                    sc_cat, meta = fit_predict_model(model, xt, y_tr_pool, xe_cat)
                    sc_all = sc_cat[offs[0] : offs[1]]
                    comp_rows.append(
                        dict(
                            scene=sc_name,
                            size=size,
                            eval_slice="pooled_all81",
                            tier=tier_name,
                            model=model,
                            auroc=round(auroc_fast(y_te_pool, sc_all), 6),
                            tpr_at_fpr5=round(tpr_at_fpr5(y_te_pool, sc_all), 6),
                            best_feature=r.FEAT_NAMES[idxs[meta["best_idx"]]] if "best_idx" in meta else "",
                        )
                    )
                    for ki, (_, kname) in enumerate(key_cfgs):
                        sc_k = sc_cat[offs[ki + 1] : offs[ki + 2]]
                        comp_rows.append(
                            dict(
                                scene=sc_name,
                                size=size,
                                eval_slice=kname,
                                tier=tier_name,
                                model=model,
                                auroc=round(auroc_fast(y_bin_te, sc_k), 6),
                                tpr_at_fpr5=round(tpr_at_fpr5(y_bin_te, sc_k), 6),
                                best_feature=r.FEAT_NAMES[idxs[meta["best_idx"]]] if "best_idx" in meta else "",
                            )
                        )

            # -----------------------------------------------------------------
            # Protocol 2B: Cross-Regime Transfer
            # (a) Leave_Pattern_Out: train on uniform (all amps & fracs), test on hub_only & low_only
            # (b) Leave_Amp_Out: train on Δ=0.40 (all pats & fracs), test on Δ=0.10 & Δ=0.25
            # -----------------------------------------------------------------
            def eval_transfer(
                task_name: str, tr_cfgs: list[int], te_groups: dict[str, list[int]]
            ) -> None:
                per_cfg_tr = max(1, 48600 // len(tr_cfgs))
                pos_tr_list = [
                    tr_flat_81[rng.integers(0, n_tr_b, size=per_cfg_tr), ci] for ci in tr_cfgs
                ]
                xp = np.concatenate(pos_tr_list, axis=0).astype(np.float64)
                xn = e1_tr[rng.choice(n_tr_b, size=len(xp), replace=False)]
                xtr = np.vstack([xp, xn])
                ytr = np.concatenate([np.ones(len(xp)), np.zeros(len(xp))])
                for tslice, te_cfgs in te_groups.items():
                    per_cfg_te = max(1, 48600 // len(te_cfgs))
                    pos_te_list = [
                        te_flat_81[rng.integers(0, n_te_b, size=per_cfg_te), ci] for ci in te_cfgs
                    ]
                    xep = np.concatenate(pos_te_list, axis=0).astype(np.float64)
                    xen = e1_te[rng.choice(n_te_b, size=len(xep), replace=False)]
                    xte = np.vstack([xep, xen])
                    yte = np.concatenate([np.ones(len(xep)), np.zeros(len(xep))])
                    for tier_name, idxs in TIERS.items():
                        for model in MODELS:
                            sc, meta = fit_predict_model(model, xtr[:, idxs], ytr, xte[:, idxs])
                            trans_rows.append(
                                dict(
                                    scene=sc_name,
                                    size=size,
                                    task=task_name,
                                    test_slice=tslice,
                                    tier=tier_name,
                                    model=model,
                                    auroc=round(auroc_fast(yte, sc), 6),
                                    tpr_at_fpr5=round(tpr_at_fpr5(yte, sc), 6),
                                    best_feature=r.FEAT_NAMES[idxs[meta["best_idx"]]] if "best_idx" in meta else "",
                                )
                            )

            u_cfgs = [c for c, _, p, _ in cfg_meta if p == "uniform"]
            h_cfgs = [c for c, _, p, _ in cfg_meta if p == "hub_only"]
            l_cfgs = [c for c, _, p, _ in cfg_meta if p == "low_only"]
            a40_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.40]
            a25_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.25]
            a10_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.10]

            eval_transfer("Leave_Pattern_Out", u_cfgs, dict(hub_only=h_cfgs, low_only=l_cfgs))
            eval_transfer("Leave_Amp_Out", a40_cfgs, dict(amp_025=a25_cfgs, amp_010=a10_cfgs))

            print(
                f"[ANALYZE] {sc_name:11s} size={size} done | elapsed={time.perf_counter()-t0:.1f}s",
                flush=True,
            )

    write_csv(AN / "single_feature_auroc.csv", single_rows)
    write_csv(AN / "pointwise_auroc.csv", pw_rows)
    write_csv(AN / "composite_auroc.csv", comp_rows)
    write_csv(AN / "transfer_auroc.csv", trans_rows)

    reg = json.loads(r.REG.read_bytes())
    art_hashes = {
        p.name: r.sha(p)
        for p in sorted(AN.iterdir())
        if p.is_file() and p.name != "manifest.json"
    }
    manifest = dict(
        experiment_id="P3.5a-IDENTIFIABILITY-20261221",
        status="VERIFIED_SYNTHETIC_ONLY",
        created_at=r.now(),
        git_commit=reg["git"]["commit"],
        dirty_state=reg["git"]["dirty_state"],
        registration_sha256=token,
        seed=r.SEED,
        config_hash=hashlib.sha256(
            json.dumps(reg["config"], sort_keys=True).encode("utf8")
        ).hexdigest(),
        raw_receipts_count=len(receipts),
        wilson_decisions=n_wilson,
        input_hashes=reg["config"]["hashes"],
        artifact_hashes=art_hashes,
        notes=(
            "Independent synthetic-only simulation on RTX 2050. "
            "Zero KG trainings, zero T07/locked_test access, D6-D10 unchanged, G3 uncertified."
        ),
    )
    r.write_json(AN / "manifest.json", manifest)
    print(f"DONE classify.py in {time.perf_counter()-t0:.2f}s | artifacts={len(art_hashes)}")


if __name__ == "__main__":
    main(sys.argv[1])
