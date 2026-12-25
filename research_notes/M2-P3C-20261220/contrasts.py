"""Deep paired contrasts & diagnostic summaries for P3.0c and P3.1c."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

ANALYSIS = Path("reports/figures_c/p3c_20261220_analysis")
P30_ARMS = [
    "global_p02",
    "bernoulli_cov75",
    "community_indep",
    "subgraph_radius",
    "graded_magnitude",
    "distance_decay",
    "hetero_local",
    "two_regime",
]
P31_SCENARIOS = [
    "binary_static",
    "continuous_static",
    "time_varying_drift",
    "cont_plus_local_shock",
    "id_shock_interaction",
    "global_pulse_stress",
]
P31_METHODS = [
    "EB_orig",
    "EB_group",
    "EB_shrink10",
    "EB_shrink5",
    "EB_smyth",
    "oracle",
]


def _load(name: str) -> list[dict[str, str]]:
    with (ANALYSIS / name).open(encoding="utf8") as fp:
        return list(csv.DictReader(fp))


def _mc_summary(vals: np.ndarray) -> dict[str, float]:
    valid = vals[np.isfinite(vals)]
    if len(valid) == 0:
        return dict(mean=float("nan"), se=float("nan"), n=0)
    return dict(
        mean=float(valid.mean()),
        se=float(valid.std(ddof=1) / math.sqrt(len(valid))) if len(valid) > 1 else 0.0,
        n=int(len(valid)),
    )


def _binom_upper_95(k: int, n: int) -> float:
    """Exact one-sided 95% upper bound for k=0 (or Clopper-Pearson approximation)."""
    if k == 0:
        return float(1.0 - 0.05 ** (1.0 / n))
    return float("nan")


def main() -> None:
    # -------------------------------------------------------------------------
    # P3.0c Summary & Paired Contrasts vs global_p02
    # -------------------------------------------------------------------------
    r30 = _load("p30c_trials.csv")
    by_arm = {arm: [x for x in r30 if x["arm"] == arm] for arm in P30_ARMS}
    count_cols = [
        "two", "target", "exact", "gap", "joint", "triple",
        "focus", "sparse", "no_sweep", "corr80", "combined", "full_footprint", "high_focus",
    ]
    cont_cols = [
        "inside", "hub", "T01A", "T02A", "T02B",
        "active_T02A", "active_T02B", "max_T02A", "top5_hi_T02A", "hi_in_top5_lo_T02A",
        "corr_lo_hi_T02A", "clip",
    ]
    p30_summary: dict = {"arms": {}, "contrasts_vs_global_p02": {}, "role48_ref": {
        "T01A": 2, "T02A": 90, "T02B": 6, "active_T02A": 15, "active_T02B": 5,
        "max_T02A": 18, "top5_hi_T02A": 66, "hi_in_top5_lo_T02A": 64, "corr_lo_hi_T02A": 0.905,
    }}

    print("=== P3.0c SUMMARY (n=2048 paired reps per arm) ===")
    print(
        f"{'arm':18s} {'two':>5s} {'targ':>5s} {'gap':>5s} {'joint':>5s} "
        f"{'trip':>5s} {'comb':>5s} {'full':>5s} {'actA':>6s} {'maxA':>6s} {'top5h':>6s} {'corr':>6s}"
    )
    base_arr = {c: np.array([float(x[c]) for x in by_arm["global_p02"]]) for c in count_cols + cont_cols}
    for arm in P30_ARMS:
        rows = by_arm[arm]
        n = len(rows)
        arm_d: dict = {"n": n, "counts": {}, "rates": {}, "cont": {}}
        for c in count_cols:
            arr = np.array([int(x[c]) for x in rows])
            k = int(arr.sum())
            arm_d["counts"][c] = k
            arm_d["rates"][c] = round(k / n, 6)
            if k == 0 and c in ("combined", "full_footprint"):
                arm_d["rates"][f"{c}_upper95"] = round(_binom_upper_95(0, n), 6)
        for c in cont_cols:
            arr = np.array([float(x[c]) for x in rows])
            arm_d["cont"][c] = _mc_summary(arr)
            # Also conditional on T02A >= 60 (extreme blocks)
        t02a = np.array([float(x["T02A"]) for x in rows])
        ext_mask = t02a >= 60
        arm_d["extreme_T02A_ge_60"] = dict(
            n=int(ext_mask.sum()),
            active_T02A=_mc_summary(np.array([float(x["active_T02A"]) for x in rows])[ext_mask]),
            max_T02A=_mc_summary(np.array([float(x["max_T02A"]) for x in rows])[ext_mask]),
            top5_hi_T02A=_mc_summary(np.array([float(x["top5_hi_T02A"]) for x in rows])[ext_mask]),
            hi_in_top5_lo_T02A=_mc_summary(np.array([float(x["hi_in_top5_lo_T02A"]) for x in rows])[ext_mask]),
            corr_lo_hi_T02A=_mc_summary(np.array([float(x["corr_lo_hi_T02A"]) for x in rows])[ext_mask]),
        )
        p30_summary["arms"][arm] = arm_d
        if arm != "global_p02":
            ct = {}
            for c in ("two", "joint", "gap", "active_T02A", "max_T02A", "top5_hi_T02A"):
                diff = np.array([float(x[c]) for x in rows]) - base_arr[c]
                ct[c] = _mc_summary(diff)
            p30_summary["contrasts_vs_global_p02"][arm] = ct

        print(
            f"{arm:18s} {arm_d['counts']['two']:5d} {arm_d['counts']['target']:5d} "
            f"{arm_d['counts']['gap']:5d} {arm_d['counts']['joint']:5d} "
            f"{arm_d['counts']['triple']:5d} {arm_d['counts']['combined']:5d} "
            f"{arm_d['counts']['full_footprint']:5d} "
            f"{arm_d['cont']['active_T02A']['mean']:6.2f} "
            f"{arm_d['cont']['max_T02A']['mean']:6.2f} "
            f"{arm_d['cont']['top5_hi_T02A']['mean']:6.2f} "
            f"{arm_d['cont']['corr_lo_hi_T02A']['mean']:6.3f}"
        )

    print("\n--- P3.0c Conditional on T02A >= 60 (compare real ROLE48: act=15, max=18, top5h=66, hi_in_top5l=64, corr=0.905) ---")
    for arm in P30_ARMS:
        ex = p30_summary["arms"][arm]["extreme_T02A_ge_60"]
        print(
            f"{arm:18s} n={ex['n']:4d} "
            f"actA={ex['active_T02A']['mean']:5.2f} "
            f"maxA={ex['max_T02A']['mean']:5.2f} "
            f"top5h={ex['top5_hi_T02A']['mean']:5.2f} "
            f"hi_in_t5l={ex['hi_in_top5_lo_T02A']['mean']:5.2f} "
            f"corr={ex['corr_lo_hi_T02A']['mean']:5.3f}"
        )

    (ANALYSIS / "diagnostics_p30c.json").write_text(
        json.dumps(p30_summary, indent=2), encoding="utf8"
    )

    # -------------------------------------------------------------------------
    # P3.1c Summary & Paired Contrasts
    # -------------------------------------------------------------------------
    p31_summary: dict = {"sizes": {}, "contrasts": {}}
    metrics = [
        "any_fail", "all_ok", "inside", "hub", "low_rate", "high_rate",
        "q1", "q2", "q3", "q4", "top_share", "flagged", "mse", "mse_gap",
        "sens_pooled25", "sens_hub25", "sens_low25", "sens_high25", "auroc25",
        "sens_pooled40", "sens_hub40", "sens_low40", "sens_high40", "auroc40",
        "cal_clean_ev_clean", "cal_shock_ev_clean", "ev_shock",
    ]
    for size in (13, 23):
        rows = _load(f"p31c_trials{size}.csv")
        sz_d: dict = {}
        ct_d: dict = {}
        print(f"\n=== P3.1c SUMMARY (size={size}, n=256 paired reps) ===")
        for scen in P31_SCENARIOS:
            sc_d: dict = {}
            ct_sc: dict = {}
            s_rows = [x for x in rows if x["scenario"] == scen]
            m_map = {m: [x for x in s_rows if x["method"] == m] for m in P31_METHODS}
            print(f"\n  [{scen}]")
            print(
                f"  {'method':12s} {'fail':>5s} {'ins':>6s} {'hub%':>6s} {'low%':>6s} "
                f"{'hi%':>6s} {'MSE':>7s} {'s25h%':>6s} {'s40h%':>6s} {'auc25':>6s} {'auc40':>6s}"
            )
            for m in P31_METHODS:
                mr = m_map[m]
                md = {k: _mc_summary(np.array([float(x[k]) for x in mr])) for k in metrics}
                md["any_fail_count"] = int(sum(int(x["any_fail"]) for x in mr))
                md["all_ok_count"] = int(sum(int(x["all_ok"]) for x in mr))
                md["youden_hub25"] = _mc_summary(
                    np.array([float(x["sens_hub25"]) - float(x["hub"]) for x in mr])
                )
                md["youden_hub40"] = _mc_summary(
                    np.array([float(x["sens_hub40"]) - float(x["hub"]) for x in mr])
                )
                md["gap_low_high_pp"] = _mc_summary(
                    np.array([(float(x["high_rate"]) - float(x["low_rate"])) * 100.0 for x in mr])
                )
                sc_d[m] = md
                print(
                    f"  {m:12s} {md['any_fail_count']:5d} {md['inside']['mean']:6.2f} "
                    f"{md['hub']['mean']*100:6.2f} {md['low_rate']['mean']*100:6.2f} "
                    f"{md['high_rate']['mean']*100:6.2f} {md['mse']['mean']:7.2f} "
                    f"{md['sens_hub25']['mean']*100:6.2f} {md['sens_hub40']['mean']*100:6.2f} "
                    f"{md['auroc25']['mean']:6.3f} {md['auroc40']['mean']:6.3f}"
                )
            # Key paired contrasts vs EB_group
            grp = m_map["EB_group"]
            for m in ("EB_shrink10", "EB_shrink5", "EB_smyth"):
                mr = m_map[m]
                ct_sc[f"{m}_vs_group"] = {
                    k: _mc_summary(
                        np.array([float(a[k]) - float(b[k]) for a, b in zip(mr, grp)])
                    )
                    for k in ("mse", "mse_gap", "inside", "any_fail", "hub", "sens_hub25", "sens_hub40", "auroc25", "auroc40")
                }
            sz_d[scen] = sc_d
            ct_d[scen] = ct_sc
        p31_summary["sizes"][str(size)] = sz_d
        p31_summary["contrasts"][str(size)] = ct_d

    (ANALYSIS / "diagnostics_p31c.json").write_text(
        json.dumps(p31_summary, indent=2), encoding="utf8"
    )
    print("\nWrote diagnostics_p30c.json and diagnostics_p31c.json")


if __name__ == "__main__":
    main()
