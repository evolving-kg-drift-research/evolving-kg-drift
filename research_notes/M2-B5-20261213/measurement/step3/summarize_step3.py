"""Print compact summary tables of M2-B5.1b Step 3 CSV outputs."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("outputs/m2_b51b_step3_20261213")


def show_ci() -> None:
    p = OUT / "block_ci_comparison.csv"
    if not p.is_file():
        return
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    print("=== BLOCK CI: p=0.05, m=48 ===")
    for r in rows:
        if r["truth"] == "0.05" and r["m"] == "48" and r["group"] in ("T01", "T05", "all_three"):
            print(
                f"{r['method']:16s} icc={r['icc']:4s} grp={r['group']:9s} "
                f"cov={r['coverage']:6s} w={r['mean_width']:7s} pass={r['passed']:6s} out={r['outside']:6s}"
            )
    print("\n=== BLOCK CI: p=0.05, m=16 (screening) ===")
    for r in rows:
        if r["truth"] == "0.05" and r["m"] == "16" and r["group"] in ("T01", "T05", "all_three"):
            print(
                f"{r['method']:16s} icc={r['icc']:4s} grp={r['group']:9s} "
                f"cov={r['coverage']:6s} w={r['mean_width']:7s} pass={r['passed']:6s} out={r['outside']:6s}"
            )
    print("\n=== BLOCK CI: icc=0.05, m=48, boundary/outside ===")
    for r in rows:
        if r["icc"] == "0.05" and r["m"] == "48" and r["truth"] in ("0.01", "0.02", "0.09", "0.12") and r["group"] in ("T01", "T05", "all_three"):
            print(
                f"{r['method']:16s} p={r['truth']:4s} grp={r['group']:9s} "
                f"cov={r['coverage']:6s} pass={r['passed']:6s} out={r['outside']:6s}"
            )


def show_eb() -> None:
    p = OUT / "eb_log_mc.csv"
    if p.is_file():
        print("\n=== EB-LOG MC (B=6) ===")
        for r in csv.DictReader(p.open(encoding="utf-8")):
            if r["B"] == "6":
                print(
                    f"{r['regime']:14s} {r['method']:20s} all={r['overall_rate']:7s} "
                    f"low10={r['low_var_decile_rate']:7s} hi10={r['high_var_decile_rate']:7s} "
                    f"crit={r['mean_crit']:6s} d0_inf={r['frac_d0_inf']:6s} med_d0={r['median_finite_d0']}"
                )
    p2 = OUT / "eb_log_b4_empirical.csv"
    if p2.is_file():
        print("\n=== EB-LOG B4 EMPIRICAL ===")
        for r in csv.DictReader(p2.open(encoding="utf-8")):
            print(
                f"{r['pair']:7s} eps={r['eps']:6s} {r['method']:20s} d0={r['d0']:6s} crit={r['crit']:6s} "
                f"null(all/b0/b1/b2/t0)={r['null_all']}/{r['null_b0']}/{r['null_b1']}/{r['null_b2_hub']}/{r['null_target0']} "
                f"pos(t_all/t_b2/oth)={r['pos_target_all']}/{r['pos_target_b2_hub']}/{r['pos_other']}"
            )
    p3 = OUT / "hierarchical_cal.csv"
    if p3.is_file():
        print("\n=== HIERARCHICAL CAL (B=6) ===")
        for r in csv.DictReader(p3.open(encoding="utf-8")):
            if r["B"] == "6" and r["icc_cal"] == "0.025":
                print(
                    f"{r['design']:11s} {r['ci_method']:16s} tr={r['trains_decision']:5s} hr={r['hours_decision']:5s} "
                    f"covT01={r['cov_T01']} covT05={r['cov_T05']} passT05={r['pass_T05']} passAll={r['pass_all_three']}"
                )


if __name__ == "__main__":
    show_ci()
    show_eb()
