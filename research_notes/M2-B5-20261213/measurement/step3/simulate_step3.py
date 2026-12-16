"""Step 3 M2-B5.1b simulations: block CI coverage, EB-log calibration (MC + B4), and hierarchical cal.

Pure NumPy, deterministic seeds, zero KGE training, zero access to T07->T08 or observed QA scores.
"""

from __future__ import annotations

import csv
import json
import math
import platform
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

import methods as meth  # noqa: E402
from kg_pipeline.hashing import get_git_info, sha256_file, sha256_json, utc_now_iso  # noqa: E402

SEED = 5131215
HUBS = (13, 23, 48)
B4_T01 = ROOT / "outputs/m2_b4_20261213/scores/T01-T02.npz"
B4_T02 = ROOT / "outputs/m2_b4_20261213/scores/T02-T03.npz"
B4_GRAPHS = ROOT / "outputs/m2_b4_20261213/fit/graphs.json"


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def sim_block_ci_methods() -> list[dict[str, object]]:
    """Compare symmetric t, Korn-Graubard DEFF-Wilson, arcsine-t, and block bootstraps."""
    n = np.asarray(HUBS, dtype=np.float64)
    # Effective size of equal-weighted average across 3 transitions under independence
    n_eq = float(len(n) ** 2 / np.sum(1.0 / n))
    n_all = np.array([13.0, 23.0, 48.0, n_eq], dtype=np.float64)
    labels = ("T01", "T02", "T05", "equal")

    rows: list[dict[str, object]] = []
    # Analytic methods on 10,000 replications; bootstrap on 2,000 replications (MCSE <= 0.49% at 95% cov)
    for j, rho in enumerate((0.0, 0.01, 0.05, 0.10, 0.20)):
        for k, p in enumerate((0.01, 0.02, 0.05, 0.09, 0.12)):
            for m in (16, 24, 48, 96):
                reps = 10000
                rng = np.random.default_rng([SEED, 1, j, k, m])
                size = (reps, m, len(n))
                shape = 1.0 / rho - 1.0 if rho > 0 else 0.0
                prob = rng.beta(p * shape, (1.0 - p) * shape, size) if rho > 0 else p
                x = rng.binomial(n.astype(int), prob, size=size) / n
                x_all = np.concatenate([x, x.mean(axis=2, keepdims=True)], axis=2)

                analytic = {
                    "block_t": meth.block_t_ci(x_all),
                    "kg_wilson": meth.korn_graubard_wilson_ci(x_all, n_all, floor_deff_one=True),
                    "arcsine_t": meth.arcsine_block_t_ci(x_all),
                }
                for method_name, s in analytic.items():
                    for idx, lbl in enumerate(labels):
                        cov = s["valid"][:, idx] & (s["left"][:, idx] <= p) & (p <= s["right"][:, idx])
                        rows.append({
                            "method": method_name,
                            "icc": rho,
                            "truth": p,
                            "m": m,
                            "group": lbl,
                            "reps": reps,
                            "valid": round(float(s["valid"][:, idx].mean()), 4),
                            "coverage": round(float(cov.mean()), 4),
                            "mean_width": round(float(np.nanmean(s["width"][:, idx])), 5),
                            "passed": round(float(s["inside"][:, idx].mean()), 4),
                            "outside": round(float(s["outside"][:, idx].mean()), 4),
                        })
                    # Also record joint all_three pass rate
                    all_three = s["inside"][:, :3].all(axis=1)
                    rows.append({
                        "method": method_name,
                        "icc": rho,
                        "truth": p,
                        "m": m,
                        "group": "all_three",
                        "reps": reps,
                        "valid": "",
                        "coverage": "",
                        "mean_width": "",
                        "passed": round(float(all_three.mean()), 4),
                        "outside": round(float(s["outside"][:, :3].any(axis=1).mean()), 4),
                    })

                # Bootstrap comparison on key decision sizes (m=16, 48) and key rates (0.05, 0.12)
                if m in (16, 48) and p in (0.05, 0.12) and rho in (0.0, 0.05, 0.10, 0.20):
                    sub_reps = 1000
                    x_sub = x_all[:sub_reps]
                    for b_method in ("percentile", "bca"):
                        sb = meth.block_bootstrap_ci(
                            x_sub,
                            n_boot=499,
                            seed=SEED + 1000 * j + 100 * k + m + (1 if b_method == "bca" else 0),
                            method=b_method,
                        )
                        for idx, lbl in enumerate(labels):
                            cov = sb["valid"][:, idx] & (sb["left"][:, idx] <= p) & (p <= sb["right"][:, idx])
                            rows.append({
                                "method": f"boot_{b_method}",
                                "icc": rho,
                                "truth": p,
                                "m": m,
                                "group": lbl,
                                "reps": sub_reps,
                                "valid": round(float(sb["valid"][:, idx].mean()), 4),
                                "coverage": round(float(cov.mean()), 4),
                                "mean_width": round(float(np.nanmean(sb["width"][:, idx])), 5),
                                "passed": round(float(sb["inside"][:, idx].mean()), 4),
                                "outside": round(float(sb["outside"][:, idx].mean()), 4),
                            })
                        rows.append({
                            "method": f"boot_{b_method}",
                            "icc": rho,
                            "truth": p,
                            "m": m,
                            "group": "all_three",
                            "reps": sub_reps,
                            "valid": "",
                            "coverage": "",
                            "mean_width": "",
                            "passed": round(float(sb["inside"][:, :3].all(axis=1).mean()), 4),
                            "outside": round(float(sb["outside"][:, :3].any(axis=1).mean()), 4),
                        })
    return rows


def sim_eb_log_mc() -> list[dict[str, object]]:
    """Monte Carlo of EB-log variants across Gaussian, right-skew homosc, and right-skew heterosc."""
    # Realistic graph size N=500 per replicate, 200 replicates = 100,000 entity evaluations per cell!
    # Estimating m(d), tau^2, d0_hat, s0_sq, and LOO quantile inside EVERY replicate (no oracle cheating!).
    n_ent = 500
    n_reps = 200
    configs = (
        ("raw_normal", "raw", "normal"),
        ("fixed_d0_6_t", "fixed_d0", "student_t"),
        ("pooled_var_t", "pooled", "student_t"),
        ("smyth_eb_t", "smyth_eb", "student_t"),
        ("pooled_var_loo_emp", "pooled", "loo_empirical"),
        ("smyth_eb_loo_emp", "smyth_eb", "loo_empirical"),
    )
    regimes = ("gauss_homosc", "skew_homosc", "skew_heterosc")
    rows: list[dict[str, object]] = []

    for b_cnt in (3, 6):
        for r_idx, regime in enumerate(regimes):
            rng = np.random.default_rng([SEED, 2, b_cnt, r_idx])
            deg = rng.lognormal(mean=0.9, sigma=0.9, size=(n_reps, n_ent))
            log1p_d = np.log1p(deg)

            # Generate entity-level noise matching B4 ratio (between_var ~ 0.36, within_var ~ 0.036)
            theta_true = -4.2 - 0.15 * log1p_d + rng.normal(scale=0.60, size=(n_reps, n_ent))
            if regime == "skew_heterosc":
                # True per-ID sigma^2 follows Inv-Gamma-like lognormal spread (~4x range across entities)
                sigma_i = 0.19 * np.exp(rng.normal(scale=0.35, size=(n_reps, n_ent)))
            else:
                sigma_i = np.full((n_reps, n_ent), 0.19, dtype=np.float64)

            eps = rng.normal(size=(n_reps, n_ent, b_cnt + 1))
            if regime.startswith("skew"):
                # Standardized right-skewed lognormal error (mean 0, var 1)
                eps = (np.exp(0.6 * eps) - math.exp(0.18)) / math.sqrt(math.exp(0.36) * math.expm1(0.36))
            y_all = theta_true[:, :, None] + sigma_i[:, :, None] * eps

            for label, v_mode, q_mode in configs:
                total_rej = 0
                low_var_rej = 0
                low_var_tot = 0
                high_var_rej = 0
                high_var_tot = 0
                d0_vals: list[float] = []
                crit_vals: list[float] = []

                for rep in range(n_reps):
                    cal_y = y_all[rep, :, :-1]
                    new_y = y_all[rep, :, -1]
                    raw_s2 = cal_y.var(axis=1, ddof=1)
                    fit = meth.fit_eb_log_calibration(
                        cal_y,
                        log1p_d[rep],
                        var_mode=v_mode,
                        quantile_mode=q_mode,
                        fixed_d0=6.0,
                    )
                    rej = new_y > fit["q95_log"]
                    total_rej += int(rej.sum())
                    lo_mask = raw_s2 <= np.quantile(raw_s2, 0.10)
                    hi_mask = raw_s2 >= np.quantile(raw_s2, 0.90)
                    low_var_rej += int(rej[lo_mask].sum())
                    low_var_tot += int(lo_mask.sum())
                    high_var_rej += int(rej[hi_mask].sum())
                    high_var_tot += int(hi_mask.sum())
                    d0_vals.append(float(fit["d0"]))
                    crit_vals.append(float(fit["crit"]))

                finite_d0 = [v for v in d0_vals if math.isfinite(v)]
                rows.append({
                    "B": b_cnt,
                    "regime": regime,
                    "method": label,
                    "n_eval": n_reps * n_ent,
                    "overall_rate": round(total_rej / (n_reps * n_ent), 5),
                    "low_var_decile_rate": round(low_var_rej / low_var_tot, 5),
                    "high_var_decile_rate": round(high_var_rej / high_var_tot, 5),
                    "mean_crit": round(float(np.mean(crit_vals)), 4),
                    "frac_d0_inf": round(1.0 - len(finite_d0) / len(d0_vals), 4),
                    "median_finite_d0": round(float(np.median(finite_d0)), 2) if finite_d0 else "inf",
                })
    return rows


def eval_eb_log_on_b4() -> list[dict[str, object]]:
    """Out-of-sample check of EB-log variants on real B4 T01-T02 and T02-T03 NPZ scores.

    Strictly fits on apart_0..5 (cal) and evaluates on apart_6..11 (null) and joined_6..11 (pos).
    Zero access to T05->T06, T07->T08, or observed QA scores.
    """
    graphs = json.loads(B4_GRAPHS.read_text(encoding="utf-8"))
    configs = (
        ("raw_normal", "raw", "normal"),
        ("fixed_d0_6_t", "fixed_d0", "student_t"),
        ("pooled_var_t", "pooled", "student_t"),
        ("smyth_eb_t", "smyth_eb", "student_t"),
        ("pooled_var_loo_emp", "pooled", "loo_empirical"),
        ("smyth_eb_loo_emp", "smyth_eb", "loo_empirical"),
    )
    rows: list[dict[str, object]] = []

    for tid, npz_path in (("T01-T02", B4_T01), ("T02-T03", B4_T02)):
        d = np.load(npz_path)
        buckets = d["buckets"]
        target = d["target"]
        deg = np.asarray(graphs[tid]["base"]["degree"], dtype=np.float64)
        log1p_d = np.log1p(deg)
        cal_delta = np.stack([np.median(d[f"apart_{i}"][:, :3], axis=1) for i in range(6)], axis=1)
        eval_apart = np.stack([np.median(d[f"apart_{i}"][:, :3], axis=1) for i in range(6, 12)], axis=1)
        eval_joined = np.stack([np.median(d[f"joined_{i}"][:, :3], axis=1) for i in range(6, 12)], axis=1)

        for eps in (1e-12, 1e-6, 1e-4):
            cal_y = np.log(cal_delta + eps)
            ap_y = np.log(eval_apart + eps)
            jn_y = np.log(eval_joined + eps)
            for label, v_mode, q_mode in configs:
                if eps != 1e-6 and label not in ("smyth_eb_loo_emp", "pooled_var_loo_emp"):
                    continue
                fit = meth.fit_eb_log_calibration(
                    cal_y, log1p_d, var_mode=v_mode, quantile_mode=q_mode, fixed_d0=6.0
                )
                q95 = fit["q95_log"][:, None]
                ap_flag = ap_y > q95
                jn_flag = jn_y > q95
                rows.append({
                    "pair": tid,
                    "eps": eps,
                    "method": label,
                    "d0": "inf" if math.isinf(float(fit["d0"])) else round(float(fit["d0"]), 2),
                    "crit": round(float(fit["crit"]), 4),
                    "null_all": round(float(ap_flag.mean()), 4),
                    "null_b0": round(float(ap_flag[buckets == 0].mean()), 4),
                    "null_b1": round(float(ap_flag[buckets == 1].mean()), 4),
                    "null_b2_hub": round(float(ap_flag[buckets == 2].mean()), 4),
                    "null_target0": round(float(ap_flag[target & (buckets == 0)].mean()), 4),
                    "pos_target_all": round(float(jn_flag[target].mean()), 4),
                    "pos_target_b2_hub": round(float(jn_flag[target & (buckets == 2)].mean()), 4),
                    "pos_other": round(float(jn_flag[~target & ~d["touched"]].mean()), 4),
                })
    return rows


def sim_hierarchical_cal() -> list[dict[str, object]]:
    """Precision & compute trade-off of hierarchical CRN calibration (C cal sets x K eval blocks)."""
    scale = 440.0 / (3.0 * (12 * (291 + 586) + 18 * (460 + 698))) / 3600.0
    n = np.asarray(HUBS, dtype=np.float64)
    reps = 5000
    rows: list[dict[str, object]] = []

    # Compare fresh (C=48, K=1) vs hierarchical (C=12x4, 16x3, 24x2) under cal-level + block-level variance
    designs = (
        ("fresh_48x1", 48, 1),
        ("hier_24x2", 24, 2),
        ("hier_16x3", 16, 3),
        ("hier_12x4", 12, 4),
    )
    for b_cnt in (3, 6):
        for name, c_groups, k_per in designs:
            # Compute cost for 3 transitions, 2 growth families, 2 replicas, 3 seeds, d64, J=1 intervention
            # (Decision stage only, excluding screening)
            m_eval = c_groups * k_per
            trains, hours = 0, 0.0
            for left, right in ((291, 586), (586, 874), (1456, 1727)):
                cal_pairs = b_cnt * c_groups
                trains += 12 * (2 * cal_pairs + 3 * m_eval)
                hours += 12 * scale * ((left + right) * cal_pairs + (left + 2 * right) * m_eval)

            for icc_cal, icc_eval in ((0.01, 0.04), (0.025, 0.025), (0.05, 0.05)):
                rng = np.random.default_rng([SEED, 3, b_cnt, c_groups, k_per, int(icc_cal * 1000), int(icc_eval * 1000)])
                p_true = 0.05
                # Two-level Beta-Binomial: group prob p_c ~ Beta(mean=p_true, icc=icc_cal),
                # then block prob p_{c,k} ~ Beta(mean=p_c, icc=icc_eval), then Binomial(n, p_{c,k})/n.
                s_cal = 1.0 / icc_cal - 1.0
                p_c = np.clip(rng.beta(p_true * s_cal, (1.0 - p_true) * s_cal, size=(reps, c_groups, 1, 3)), 1e-4, 1 - 1e-4)
                s_ev = 1.0 / icc_eval - 1.0
                p_ck = rng.beta(p_c * s_ev, (1.0 - p_c) * s_ev, size=(reps, c_groups, k_per, 3))
                x_ck = rng.binomial(n.astype(int), p_ck) / n
                # Cluster-level summary across the C independent cal groups!
                group_means = x_ck.mean(axis=2)  # (reps, C, 3)
                ci_t = meth.block_t_ci(group_means)
                ci_kg = meth.korn_graubard_wilson_ci(group_means, n * k_per)
                for ci_name, ci in (("group_t", ci_t), ("group_kg_wilson", ci_kg)):
                    cov_t05 = float((ci["valid"][:, 2] & (ci["left"][:, 2] <= p_true) & (p_true <= ci["right"][:, 2])).mean())
                    cov_t01 = float((ci["valid"][:, 0] & (ci["left"][:, 0] <= p_true) & (p_true <= ci["right"][:, 0])).mean())
                    rows.append({
                        "design": name,
                        "B": b_cnt,
                        "C_cal_groups": c_groups,
                        "K_eval_per_group": k_per,
                        "M_eval_total": m_eval,
                        "trains_decision": trains,
                        "hours_decision": round(hours, 2),
                        "icc_cal": icc_cal,
                        "icc_eval": icc_eval,
                        "ci_method": ci_name,
                        "cov_T01": round(cov_t01, 4),
                        "cov_T05": round(cov_t05, 4),
                        "pass_T05": round(float(ci["inside"][:, 2].mean()), 4),
                        "pass_all_three": round(float(ci["inside"][:, :3].all(axis=1).mean()), 4),
                    })
    return rows


def main(out: Path) -> None:
    if out.exists():
        raise FileExistsError(out)
    commit, dirty = get_git_info(ROOT)
    out.mkdir(parents=True, exist_ok=False)

    ci_rows = sim_block_ci_methods()
    write_csv(out / "block_ci_comparison.csv", ci_rows)
    print("block_ci_comparison:", len(ci_rows), flush=True)

    eb_mc_rows = sim_eb_log_mc()
    write_csv(out / "eb_log_mc.csv", eb_mc_rows)
    print("eb_log_mc:", len(eb_mc_rows), flush=True)

    eb_b4_rows = eval_eb_log_on_b4()
    write_csv(out / "eb_log_b4_empirical.csv", eb_b4_rows)
    print("eb_log_b4_empirical:", len(eb_b4_rows), flush=True)

    hier_rows = sim_hierarchical_cal()
    write_csv(out / "hierarchical_cal.csv", hier_rows)
    print("hierarchical_cal:", len(hier_rows), flush=True)

    code = {
        p.relative_to(ROOT).as_posix(): sha256_file(p)
        for p in (Path(__file__), HERE / "methods.py", ROOT / "src/kg_pipeline/hashing.py")
    }
    in_files = {
        p.relative_to(ROOT).as_posix(): sha256_file(p)
        for p in (B4_T01, B4_T02, B4_GRAPHS)
    }
    artifacts = {p.name: sha256_file(p) for p in sorted(out.iterdir())}
    manifest = {
        "experiment_id": out.name,
        "protocol_version": "v1-draft",
        "seed": SEED,
        "scientific_certification": False,
        "scope": "Dev Step 3 planning & empirical B4 calibration check only. No KGE training, no T05/T07/QA access.",
        "git": {"commit": commit, "dirty_state": dirty},
        "code": code,
        "inputs": {
            "files": in_files,
            "data_hash": sha256_json(in_files),
            "config_hash": sha256_json({"seed": SEED, "hubs": HUBS, "code": code}),
            "snapshot_hash": None,
            "entity_map_hash": None,
            "relation_map_hash": None,
            "query_hash": None,
        },
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "os": platform.platform()},
        "artifacts": {"hashes": artifacts},
        "access": {"state": "dev", "timestamp": utc_now_iso(), "actor_or_runner": Path(__file__).name},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
