"""Report builder strictly decoupled from verification execution.

Reads ONLY already-generated verification/post-analysis JSON files and renders
R3_REPRODUCIBILITY_REPORT_TEMPLATE.md into a new UTF-8 Markdown file.
Never fabricates missing R3 numbers: absent R3 fields remain explicitly PENDING.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import toolkit_common as tc  # noqa: E402

DEFAULT_TEMPLATE = HERE / "R3_REPRODUCIBILITY_REPORT_TEMPLATE.md"


def _fmt_num(value: Any, digits: int = 6) -> str:
    if value is None:
        return "PENDING"
    try:
        return f"{float(value):.{digits}f}"
    except Exception:
        return str(value)


def _fmt_ci(ci: Any, digits: int = 6) -> str:
    if not isinstance(ci, list) or len(ci) != 2:
        return "PENDING"
    return f"[{float(ci[0]):.{digits}f}; {float(ci[1]):.{digits}f}]"


def build_replacements(
    verify_payload: dict[str, Any] | None,
    analysis_payload: dict[str, Any] | None,
) -> dict[str, str]:
    reps: dict[str, str] = {
        "REPORT_GENERATED_AT": tc.utc_now_iso(),
        "TOOLKIT_VERSION": tc.TOOLKIT_VERSION,
        "OVERALL_STATUS": "PENDING",
        "R2_STATUS": "PENDING",
        "R3_STATUS": "PENDING",
        "COMPARE_STATUS": "PENDING",
        "R3_COMPLETENESS_BLOCK": "PENDING — Chưa chạy verifier trên dữ liệu R3.",
        "R3_NUMERICAL_BLOCK": "PENDING — Chưa có bảng đối chiếu pairwise R2–R3.",
        "R3_H1_BLOCK": "PENDING — Chưa có kết quả post-analysis cho R3.",
        "R3_SIMPSON_BLOCK": "PENDING — Chưa có phân rã Simpson cho R3.",
        "R3_H3_H5_BLOCK": "PENDING — Chưa có kết quả H3–H5 cho R3.",
        "R3_WN_FACT_BLOCK": "PENDING — Chưa có so sánh WN18RR_7320 / FACT_822 cho R3.",
        "R3_DISCREPANCIES_BLOCK": "PENDING — Chờ kết quả đối chiếu R2–R3.",
        "R3_CONCLUSION_BLOCK": "PENDING — Không kết luận tái lập trước khi hoàn tất nghiệm thu R3.",
    }

    if verify_payload is not None:
        reps["OVERALL_STATUS"] = str(verify_payload.get("overall_status", "NOT_VERIFIED"))
        reps["R2_STATUS"] = str(verify_payload.get("r2_status", "NOT_VERIFIED"))
        reps["R3_STATUS"] = str(verify_payload.get("r3_status", "NOT_VERIFIED"))
        reps["COMPARE_STATUS"] = str(verify_payload.get("compare_status", "NOT_VERIFIED"))

        r3_sum = verify_payload.get("r3_summary") or {}
        if r3_sum.get("exists"):
            m = r3_sum.get("metrics") or {}
            lines = [
                f"- Trạng thái tổng thể R3: **`{reps['R3_STATUS']}`**",
                f"- Tổng dòng `metrics.jsonl`: `{m.get('total_lines', 'NOT_VERIFIED')}`",
                f"- Lượt hoàn tất 400 epoch: `{len(m.get('completed_attempts', []))}` (`{m.get('completed_rows_count', 0)}` dòng)",
                f"- Lượt bị gián đoạn/resume: `{len(m.get('interrupted_attempts', []))}` (`{m.get('interrupted_rows_count', 0)}` dòng)",
                f"- Worker ghi nhận: `{m.get('workers_seen', 'NOT_VERIFIED')}`",
                f"- Số respawn host probe tối đa: `{m.get('max_host_probe_respawns', 'NOT_VERIFIED')}`",
            ]
            reps["R3_COMPLETENESS_BLOCK"] = "\n".join(lines)

        ps = verify_payload.get("pairwise_summary") or {}
        if ps.get("n_compared", 0) > 0:
            lines = [
                f"- Trạng thái đối chiếu pairwise (ghép theo `model_id`): **`{reps['COMPARE_STATUS']}`**",
                f"- Đã so sánh: `{ps.get('n_compared')}` | `PASS={ps.get('n_pass')}` | `FAIL={ps.get('n_fail')}` | `INCOMPLETE={ps.get('n_incomplete')}` | `NOT_VERIFIED={ps.get('n_not_verified')}`",
                f"- Model chỉ khác metadata biến động (`created_at_utc` / hash bao bì): `{ps.get('volatile_metadata_diff_models')}`",
                f"- Model sai khác số học/shape/dtype: `{ps.get('numerical_fail_count')}` | Sai tham số bất biến: `{ps.get('param_fail_count')}` | Sai schedule SHA: `{ps.get('schedule_fail_count')}`",
            ]
            reps["R3_NUMERICAL_BLOCK"] = "\n".join(lines)

        not_ver_or_fail = [
            c for c in verify_payload.get("checks", []) if c.get("status") != "PASS"
        ]
        if not_ver_or_fail:
            dlines = [f"- `{c['check_id']}`: **`{c['status']}`** (required={c['required']}) — {c['summary']}" for c in not_ver_or_fail]
            reps["R3_DISCREPANCIES_BLOCK"] = "\n".join(dlines)
        elif ps.get("n_compared", 0) > 0:
            reps["R3_DISCREPANCIES_BLOCK"] = "- Không ghi nhận sai lệch kỹ thuật nào trên các hạng mục đã kiểm (riêng `raw_rng_state_snapshot` vẫn `NOT_VERIFIED` do giới hạn schema `p3_phase2_v1`)."

        if reps["OVERALL_STATUS"] == "PASS":
            reps["R3_CONCLUSION_BLOCK"] = "Toàn bộ kiểm tra bắt buộc R2–R3 đạt `PASS` trong phạm vi thiết kế Dev lặp lại (không cộng R2 và R3 thành 8 block độc lập; không tự chứng nhận G2/G3)."
        else:
            reps["R3_CONCLUSION_BLOCK"] = f"Trạng thái tổng thể hiện tại là **`{reps['OVERALL_STATUS']}`** — CHƯA đạt nghiệm thu tái lập hoàn toàn. Giữ nguyên mọi bằng chứng và rà soát danh sách sai khác/hạng mục chưa hoàn tất."

    if analysis_payload is not None:
        r3_an = (analysis_payload.get("runs") or {}).get("R3")
        if r3_an is not None:
            wn = r3_an["h1_summary"]["WN18RR"]
            fa = r3_an["h1_summary"]["FACT"]
            h1_lines = [
                "| KG | Phương pháp Procrustes | Edge − Control | CI 95% mô tả (t, df=3) | Exact p |",
                "|---|---|---:|---|---:|",
                f"| WN18RR_7320 (chính) | v1 (toàn fit) | {_fmt_num(wn['v1_full_fit']['mean_edge_minus_control'])} | {_fmt_ci(wn['v1_full_fit']['tests']['ci95_t_descriptive'])} | {_fmt_num(wn['v1_full_fit']['tests']['exact_sign_flip_p_two_sided'], 3)} |",
                f"| WN18RR_7320 (chính) | v2 (5-fold mean) | {_fmt_num(wn['v2_5fold_mean']['mean_edge_minus_control'])} | {_fmt_ci(wn['v2_5fold_mean']['tests']['ci95_t_descriptive'])} | {_fmt_num(wn['v2_5fold_mean']['tests']['exact_sign_flip_p_two_sided'], 3)} |",
                f"| FACT_822 (thăm dò) | v1 (toàn fit) | {_fmt_num(fa['v1_full_fit']['mean_edge_minus_control'])} | {_fmt_ci(fa['v1_full_fit']['tests']['ci95_t_descriptive'])} | {_fmt_num(fa['v1_full_fit']['tests']['exact_sign_flip_p_two_sided'], 3)} |",
                f"| FACT_822 (thăm dò) | v2 (5-fold mean) | {_fmt_num(fa['v2_5fold_mean']['mean_edge_minus_control'])} | {_fmt_ci(fa['v2_5fold_mean']['tests']['ci95_t_descriptive'])} | {_fmt_num(fa['v2_5fold_mean']['tests']['exact_sign_flip_p_two_sided'], 3)} |",
            ]
            reps["R3_H1_BLOCK"] = "\n".join(h1_lines)

            s_lines = [
                "| KG | Trạng thái | 0–2 | 3–5 | 6+ | 0–2 − 6+ | low>high | Giảm đều |",
                "|---|---|---:|---:|---:|---:|---:|---:|",
            ]
            for s in r3_an.get("simpson_summary", []):
                s_lines.append(
                    f"| {s['dataset']} | {s['state']} | {_fmt_num(s['mean_0_2'])} | {_fmt_num(s['mean_3_5'])} | {_fmt_num(s['mean_6plus'])} | {_fmt_num(s['mean_low_minus_high'])} | {s['low_gt_high_blocks']}/4 | {s['strict_decrease_blocks']}/4 |"
                )
            reps["R3_SIMPSON_BLOCK"] = "\n".join(s_lines)

            dr_lines = [
                "| KG | L2 Control | L2 Edge | 1−cos Control | 1−cos Edge |",
                "|---|---:|---:|---:|---:|",
            ]
            for d in r3_an.get("delta_r_summary", []):
                dr_lines.append(
                    f"| {d['dataset']} | {_fmt_num(d['l2_control_mean'])} | {_fmt_num(d['l2_edge_mean'])} | {_fmt_num(d['one_minus_cos_control_mean'])} | {_fmt_num(d['one_minus_cos_edge_mean'])} |"
                )
            reps["R3_WN_FACT_BLOCK"] = "\n".join(dr_lines) + "\n\n*(Không gộp WN18RR_7320 và FACT_822; không áp ngưỡng H1 nhân quả lên FACT_822.)*"

            if r3_an.get("fact_6plus_one_summary"):
                f6 = [
                    "| Nhóm | n eval | n tổng | Control G0 | Edge rewire | Thay đổi |",
                    "|---|---:|---:|---:|---:|---:|",
                ]
                for row in r3_an["fact_6plus_one_summary"]:
                    f6.append(
                        f"| {row['group']} | {row['n_eval']} | {row['n_total']} | {_fmt_num(row['mean_delta_control_G0'])} | {_fmt_num(row['mean_delta_edge_native'])} | {_fmt_num(row['delta_change'])} |"
                    )
                reps["R3_WN_FACT_BLOCK"] += "\n\n" + "\n".join(f6)

            reps["R3_H3_H5_BLOCK"] = "Xem bảng CSV đầy đủ `R3_h3_h5_summary.csv`, `R3_h3_h5_contrasts.csv` và `R3_h3_h5_pair_metrics.csv`. Các tỷ số `M`, `V` không cộng thành tỷ trọng phương sai."
    return reps


def render_report(
    template_path: Path,
    out_path: Path,
    *,
    verify_json: Path | None = None,
    analysis_json: Path | None = None,
) -> str:
    tc.check_forbidden_input_path(template_path)
    tc.check_safe_output_file(out_path)

    verify_payload = tc.read_strict_json(verify_json) if (verify_json and verify_json.is_file()) else None
    analysis_payload = tc.read_strict_json(analysis_json) if (analysis_json and analysis_json.is_file()) else None
    text = template_path.read_text(encoding="utf-8")
    reps = build_replacements(verify_payload, analysis_payload)
    for k, v in reps.items():
        text = text.replace("{{" + k + "}}", v)
    tc.write_text_exclusive(out_path, text)
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render R3 reproducibility report from verified JSON outputs only")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    parser.add_argument("--verify-json", type=Path, default=None)
    parser.add_argument("--analysis-json", type=Path, default=None)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    if args.dry_run:
        tc.check_safe_output_file(args.out)
        print(json.dumps({"dry_run": True, "template": str(args.template), "out": str(args.out)}, indent=2))
        return 0

    render_report(args.template, args.out, verify_json=args.verify_json, analysis_json=args.analysis_json)
    print(json.dumps({"rendered": str(args.out), "sha256": tc.sha256_file(args.out)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
