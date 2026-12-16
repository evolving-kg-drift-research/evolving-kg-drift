"""Export clean Vietnamese LaTeX booktabs tables from M1, M2-M4, and S3A-BLIND-80-R01 manifests.

Never overwrites reports/report_latex_final/chapters/*.tex directly; writes standalone .tex tables
into --out-dir with explicit % MODE: DEV_DRYRUN vs % MODE: PRODUCTION headers.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _fmt_num(val: Any, digits: int = 4) -> str:
    if val is None:
        return "--"
    if isinstance(val, int):
        return f"{val:,}".replace(",", ".")
    return f"{float(val):.{digits}f}".replace(".", "{,}")


def _fmt_pct(val: Any, digits: int = 2) -> str:
    if val is None:
        return "--"
    return f"{float(val) * 100.0:.{digits}f}\\%".replace(".", "{,}")


def export_tables(
    *,
    m1_manifest_path: Path,
    m2_m4_manifest_path: Path,
    s3a_report_path: Path,
    out_dir: Path,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    m1 = json.loads(m1_manifest_path.read_text(encoding="utf-8"))
    m24 = json.loads(m2_m4_manifest_path.read_text(encoding="utf-8"))
    s3a = json.loads(s3a_report_path.read_text(encoding="utf-8"))

    is_prod = bool(m24.get("scientific_certification")) and m1.get("mode") == "production"
    hdr = "% MODE: PRODUCTION (CERTIFIED)\n" if is_prod else "% MODE: DEV_DRYRUN (NOT FINAL PRODUCTION)\n"

    written: list[Path] = []

    # 1. M1 Snapshots Summary
    rows_m1 = []
    for s in m1.get("snapshots", []):
        rows_m1.append(
            f"{s['snapshot_id']} & {str(s['cutoff_utc'])[:10]} & {_fmt_num(int(s['nodes']))} & "
            f"{_fmt_num(int(s['edges']))} & {s['distinct_relations']} & "
            f"{_fmt_num(int(s['developed_by_edges']))} & {s['is_CEO_of_edges']} \\\\"
        )
    t1 = out_dir / "tab_m1_snapshots_summary.tex"
    t1.write_text(
        hdr
        + "\\begin{table}[htbp]\n\\centering\n"
        + "\\caption{Tóm tắt 10 lát cắt thời gian $T_{01}$--$T_{10}$ theo quy tắc cân bằng sự kiện KG (\\texttt{AMEND-2026-007}).}\n"
        + "\\label{tab:m1_snapshots_summary}\n"
        + "\\begin{tabular}{lrrrrrr}\n\\toprule\n"
        + "Lát cắt & Mốc ngày (UTC) & Số nút & Số cạnh & Số QH & \\texttt{developed\\_by} & \\texttt{is\\_CEO\\_of} \\\\\n\\midrule\n"
        + "\n".join(rows_m1)
        + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n",
        encoding="utf-8",
    )
    written.append(t1)

    # 2. S3A Blind-80 R01 Validation Table
    ht = s3a.get("population_weighted_horvitz_thompson", {})
    st_c = s3a["per_stratum"]["COMPLETED"]
    st_o = s3a["per_stratum"]["ONGOING"]
    post = s3a.get("post_b1a_hotfix_surviving_subset", {})
    t2 = out_dir / "tab_s3a_blind_80_r01.tex"
    t2.write_text(
        hdr
        + "\\begin{table}[htbp]\n\\centering\n"
        + "\\caption{Kết quả kiểm định mù độc lập R01 ($n = 80$) cho quy tắc chuẩn hóa \\texttt{developed\\_by\\_stage\\_norm\\_v1} (Phương án A).}\n"
        + "\\label{tab:s3a_blind_80_r01}\n"
        + "\\begin{tabular}{lrrr}\n\\toprule\n"
        + "Hạng mục đánh giá & Mẫu / Tỷ trọng & Độ chính xác & Khoảng tin cậy 95\\% \\\\\n\\midrule\n"
        + f"Tầng chuyển \\texttt{{COMPLETED}} & {st_c['decisive_correct']}/{st_c['decisive_total']} ({_fmt_pct(ht.get('weight_flipped'))}) & {_fmt_pct(st_c['decisive_accuracy'])} & [{_fmt_pct(st_c['wilson_95ci'][0])}; {_fmt_pct(st_c['wilson_95ci'][1])}] \\\\\n"
        + f"Tầng giữ R\\&D \\texttt{{ONGOING}} & {st_o['decisive_correct']}/{st_o['decisive_total']} ({_fmt_pct(ht.get('weight_kept_ongoing'))}) & {_fmt_pct(st_o['decisive_accuracy'])} & [{_fmt_pct(st_o['wilson_95ci'][0])}; {_fmt_pct(st_o['wilson_95ci'][1])}] \\\\\n"
        + f"Gộp có trọng số Horvitz--Thompson (\\texttt{{v1}}) & $N = {_fmt_num(int(ht.get('population_raw_ongoing_total', 0)))}$ & \\textbf{{{_fmt_pct(ht.get('stage_norm_v1_accuracy'))}}} & -- \\\\\n"
        + f"Baseline Gemini V5 thô (\\texttt{{3A-1}}) & $N = {_fmt_num(int(ht.get('population_raw_ongoing_total', 0)))}$ & {_fmt_pct(ht.get('raw_v5_baseline_accuracy'))} & -- \\\\\n"
        + f"Tập sống sót sau \\texttt{{B1a-Hotfix}} & {post.get('survived_count', 0)}/80 & {_fmt_pct(post.get('population_weighted_accuracy'))} & -- \\\\\n"
        + "\\bottomrule\n\\end{tabular}\n\\end{table}\n",
        encoding="utf-8",
    )
    written.append(t2)

    # 3. M2 G3 Transitions Table
    rows_m2 = []
    for t in m24.get("m2_g3_transitions", []):
        vf = "/".join(str(x) for x in t.get("valid_folds_per_seed", []))
        tr_tex = str(t["transition"]).replace("->", "$\\to$")
        rows_m2.append(
            f"{tr_tex} & {_fmt_num(int(t['persistent_entities']))} & "
            f"{vf} & {_fmt_num(t.get('hold_rel_frob_median'), 3)} & {_fmt_num(t.get('rel_frob_gap_median'), 3)} & "
            f"{_fmt_pct(t.get('share_sed_ge_2'))} & {_fmt_pct(t.get('sym_neg_ctrl_fpr_ge_2'))} \\\\"
        )
    t3 = out_dir / "tab_m2_g3_transitions.tex"
    t3.write_text(
        hdr
        + "\\begin{table}[htbp]\n\\centering\n"
        + "\\caption{Chẩn đoán cổng G3 (5-fold Cross-Fit Procrustes) và đối chứng âm đối xứng trên 9 chuyển tiếp.}\n"
        + "\\label{tab:m2_g3_transitions}\n"
        + "\\begin{tabular}{lrrrrrr}\n\\toprule\n"
        + "Chuyển tiếp & Thực thể bền & Fold hợp lệ & $R_{\\text{hold}}$ & $\\text{Gap}_{\\text{Frob}}$ & $\\text{SED}^+\\ge 2$ & FPR đối chứng âm \\\\\n\\midrule\n"
        + "\n".join(rows_m2)
        + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n",
        encoding="utf-8",
    )
    written.append(t3)

    # 4. M4 Hypotheses Summary Table
    m4 = m24.get("m4_summary", {})
    h1 = m4.get("H1_primary_sed_plus", {})
    hf = m4.get("H1_falsification_sym_pseudo_drift", {})
    h2 = m4.get("H2_retrain_vs_frozen_seen_t1", {})
    h2o = m4.get("H2_secondary_open_world", {})
    h3a = m4.get("H3a_arm_c_vs_arm_b", {})
    t4 = out_dir / "tab_m4_hypotheses_summary.tex"
    t4.write_text(
        hdr
        + "\\begin{table}[htbp]\n\\centering\n"
        + "\\caption{Tổng hợp kết quả kiểm định giả thuyết $H_1$, giả mạo đối chứng âm, $H_2$ và $H_{3a}$.}\n"
        + "\\label{tab:m4_hypotheses_summary}\n"
        + "\\begin{tabular}{lrrrr}\n\\toprule\n"
        + "Giả thuyết / Mô hình & Số quan sát & Ước lượng ($\\hat{\\beta}$ / $\\Delta\\text{MRR}$) & SE & $p_{\\text{WCB}}$ \\\\\n\\midrule\n"
        + f"$H_1$ chính (\\texttt{{SED+}} trung vị, TWFE) & {_fmt_num(int(h1.get('n_obs', 0)))} & {_fmt_num(h1.get('beta'), 4)} & {_fmt_num(h1.get('se'), 4)} & {_fmt_num(h1.get('p_wcb'), 3)} \\\\\n"
        + f"$H_1$ giả mạo (đối chứng âm đối xứng) & {_fmt_num(int(hf.get('n_obs', 0)))} & {_fmt_num(hf.get('beta'), 4)} & {_fmt_num(hf.get('se'), 4)} & {_fmt_num(hf.get('p_wcb'), 3)} \\\\\n"
        + f"$H_2$ chính (Arm B $-$ Arm A, Seen-at-$T_1$) & {_fmt_num(int(h2.get('seen_t1_obs', 0)))} & {_fmt_num(h2.get('mean_delta_b_minus_a'), 4)} & {_fmt_num(h2.get('se_cluster'), 4)} & {_fmt_num(h2.get('p_wcb'), 3)} \\\\\n"
        + f"$H_2$ phụ (Arm B $-$ Arm A, Open-World) & {_fmt_num(int(h2o.get('obs', 0)))} & {_fmt_num(h2o.get('mean_delta'), 4)} & {_fmt_num(h2o.get('se_cluster'), 4)} & {_fmt_num(h2o.get('p_wcb'), 3)} \\\\\n"
        + f"$H_{{3a}}$ (Arm C $-$ Arm B, PCRA) & {_fmt_num(int(h3a.get('obs', 0)))} & {_fmt_num(h3a.get('mean_delta_c_minus_b'), 4)} & {_fmt_num(h3a.get('se_cluster'), 4)} & {_fmt_num(h3a.get('p_wcb'), 3)} \\\\\n"
        + "\\bottomrule\n\\end{tabular}\n\\end{table}\n",
        encoding="utf-8",
    )
    written.append(t4)

    # 5. M4 Sensitivity & LOTO Table
    sens = m4.get("H1_sensitivity", {})
    loto = m4.get("H1_LOTO", {})
    sens_labels = (
        ("sed_plus_mean", "Gộp theo trung bình (\\texttt{sed\\_plus\\_mean})"),
        ("sed_plus_max", "Gộp theo cực đại (\\texttt{sed\\_plus\\_max})"),
        ("signed_excess_median", "Phần dư có dấu (\\texttt{signed\\_excess\\_median})"),
        ("sed_plus_knn_median", "Nhiễu nền kNN ($k=50$)"),
        ("sed_plus_matched_n3_median", "Cỡ mẫu khớp ($n=3$)"),
        ("sed_plus_qn_median", "Thang đo Rousseeuw--Croux $Q_n$"),
        ("sed_plus_affine_median", "Cô-sin sau biến đổi afin (Affine Null)"),
        ("sed_plus_l2_median", "Khoảng cách Euclidean $L_2$"),
        ("control_log_degree", "Kiểm soát $\\log(1+\\text{deg})$"),
        ("deg_ge_3_S3", "Phân tầng $S_3$ ($\\text{deg} \\ge 3$)"),
        ("hop2_only", "Chỉ câu hỏi 2 chặng"),
        ("hop3_only", "Chỉ câu hỏi 3 chặng"),
    )
    rows_s = []
    for key, lbl in sens_labels:
        r = sens.get(key, {})
        rows_s.append(
            f"{lbl} & {_fmt_num(int(r.get('n_obs', 0)))} & {_fmt_num(r.get('beta'), 4)} & "
            f"{_fmt_num(r.get('se'), 4)} & {_fmt_num(r.get('p_wcb'), 3)} \\\\"
        )
    loto_betas = [float(v["beta"]) for v in loto.values() if isinstance(v, dict) and v.get("beta") is not None]
    loto_ps = [float(v["p_wcb"]) for v in loto.values() if isinstance(v, dict) and v.get("p_wcb") is not None]
    if loto_betas:
        rows_s.append(
            f"LOTO (bỏ từng chuyển tiếp, {len(loto_betas)} lần) & -- & "
            f"[{_fmt_num(min(loto_betas), 4)}; {_fmt_num(max(loto_betas), 4)}] & -- & "
            f"[{_fmt_num(min(loto_ps), 3)}; {_fmt_num(max(loto_ps), 3)}] \\\\"
        )
    t5 = out_dir / "tab_m4_sensitivity_and_loto.tex"
    t5.write_text(
        hdr
        + "\\begin{table}[htbp]\n\\centering\n"
        + "\\caption{Phân tích độ nhạy đa thước đo và kiểm định Leave-One-Transition-Out (LOTO) cho $H_1$.}\n"
        + "\\label{tab:m4_sensitivity_and_loto}\n"
        + "\\begin{tabular}{lrrrr}\n\\toprule\n"
        + "Nhánh độ nhạy & Số quan sát & $\\hat{\\beta}$ & SE & $p_{\\text{WCB}}$ \\\\\n\\midrule\n"
        + "\n".join(rows_s)
        + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n",
        encoding="utf-8",
    )
    written.append(t5)
    return written


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--m1-manifest",
        type=Path,
        default=Path("outputs/m1_prod_dryrun_20261210/stage_4_10_to_4_18_manifest.json"),
    )
    ap.add_argument(
        "--m2-m4-manifest",
        type=Path,
        default=Path("outputs/m2_m3_m4_dryrun_20261210/prod_m2_m3_m4_manifest.json"),
    )
    ap.add_argument(
        "--s3a-report",
        type=Path,
        default=Path("docs/audit/S3A-BLIND-80-R01/s3a_blind_80_R01_evaluation_report.json"),
    )
    ap.add_argument("--out-dir", type=Path, default=Path("outputs/latex_tables_dryrun_20261211"))
    args = ap.parse_args()

    files = export_tables(
        m1_manifest_path=args.m1_manifest,
        m2_m4_manifest_path=args.m2_m4_manifest,
        s3a_report_path=args.s3a_report,
        out_dir=args.out_dir,
    )
    print(f"LATEX_EXPORT_OK count={len(files)} out_dir={args.out_dir}")


if __name__ == "__main__":
    main()
