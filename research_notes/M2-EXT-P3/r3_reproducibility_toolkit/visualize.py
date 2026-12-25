"""Visualization generator for R2-R3 reproducibility & scientific post-analysis.

Uses matplotlib Agg backend (colorblind-safe Okabe-Ito palette).
When R3 data is absent, generates clearly watermarked PENDING placeholder charts without
fabricating any R3 numbers. Never overwrites existing output directories.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import toolkit_common as tc  # noqa: E402

# Okabe-Ito colorblind-safe palette
COLORS = {
    "blue": "#0072B2",
    "orange": "#E69F00",
    "green": "#009E73",
    "vermilion": "#D55E00",
    "purple": "#CC79A7",
    "sky": "#56B4E9",
    "gray": "#7F7F7F",
    "black": "#222222",
}


def _configure_matplotlib() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.dpi": 220,
        }
    )


def _add_pending_banner(fig: plt.Figure, text: str = "PENDING — CHƯA CÓ DỮ LIỆU R3 (KHÔNG PHẢI KẾT QUẢ THẬT)") -> None:
    fig.text(
        0.5,
        0.5,
        text,
        fontsize=12,
        color=COLORS["vermilion"],
        alpha=0.28,
        ha="center",
        va="center",
        rotation=18,
        weight="bold",
        transform=fig.transFigure,
    )


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def render_loss_curves(out_path: Path, r2_losses: dict[str, np.ndarray] | None, r3_losses: dict[str, np.ndarray] | None, *, max_models: int = 14) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=False)
    for ax, ds in zip(axes, ("WN18RR", "FACT")):
        ax.set_title(f"{ds} — Đường training loss R2 vs R3")
        ax.set_xlabel("Epoch")
        ax.set_ylabel("TransE-L2 Loss")
        has_any = False
        if r2_losses:
            for mid in sorted(k for k in r2_losses if k.startswith(ds + "__"))[:max_models]:
                y = r2_losses[mid]
                ax.plot(np.arange(1, len(y) + 1), y, color=COLORS["blue"], alpha=0.45, linewidth=1.1, label="R2" if not has_any else None)
                has_any = True
        if r3_losses:
            r3_labeled = False
            for mid in sorted(k for k in r3_losses if k.startswith(ds + "__"))[:max_models]:
                y = r3_losses[mid]
                ax.plot(np.arange(1, len(y) + 1), y, color=COLORS["vermilion"], linestyle="--", alpha=0.75, linewidth=1.0, label="R3" if not r3_labeled else None)
                r3_labeled = True
        if not has_any and not r3_losses:
            ax.text(0.5, 0.5, "PENDING: Chưa nạp chuỗi loss R2/R3", transform=ax.transAxes, ha="center", va="center", color=COLORS["gray"])
        else:
            ax.legend(frameon=False)
        ax.grid(alpha=0.25)
    if not r3_losses:
        _add_pending_banner(fig)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def render_delta_by_tier(out_path: Path, r2_an: dict[str, Any] | None, r3_an: dict[str, Any] | None) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), sharey=False)
    tiers = ["0-2", "3-5", "6+"]
    x = np.arange(len(tiers))
    width = 0.20
    for ax, ds in zip(axes, ("WN18RR", "FACT")):
        role = "Chính (WN18RR_7320)" if ds == "WN18RR" else "Thăm dò (FACT_822)"
        ax.set_title(f"{ds} · {role}\nDelta cosine theo bậc (Control vs Edge)")
        ax.set_xticks(x)
        ax.set_xticklabels(tiers)
        ax.set_xlabel("Bậc thực thể (G0 / post-rewire)")
        ax.set_ylabel("Trung bình delta cosine (v2)")
        if r2_an is not None:
            simp = {r["state"]: r for r in r2_an["simpson_summary"] if r["dataset"] == ds}
            if "control_G0" in simp and "edge_native_rewire" in simp:
                c_vals = [simp["control_G0"]["mean_0_2"], simp["control_G0"]["mean_3_5"], simp["control_G0"]["mean_6plus"]]
                e_vals = [simp["edge_native_rewire"]["mean_0_2"], simp["edge_native_rewire"]["mean_3_5"], simp["edge_native_rewire"]["mean_6plus"]]
                ax.bar(x - 1.5 * width, c_vals, width, color=COLORS["blue"], label="R2 Control (G0)")
                ax.bar(x - 0.5 * width, e_vals, width, color=COLORS["sky"], label="R2 Edge (rewire)")
        if r3_an is not None:
            simp3 = {r["state"]: r for r in r3_an["simpson_summary"] if r["dataset"] == ds}
            if "control_G0" in simp3 and "edge_native_rewire" in simp3:
                c_vals3 = [simp3["control_G0"]["mean_0_2"], simp3["control_G0"]["mean_3_5"], simp3["control_G0"]["mean_6plus"]]
                e_vals3 = [simp3["edge_native_rewire"]["mean_0_2"], simp3["edge_native_rewire"]["mean_3_5"], simp3["edge_native_rewire"]["mean_6plus"]]
                ax.bar(x + 0.5 * width, c_vals3, width, color=COLORS["vermilion"], label="R3 Control (G0)")
                ax.bar(x + 1.5 * width, e_vals3, width, color=COLORS["orange"], label="R3 Edge (rewire)")
        if r2_an is None and r3_an is None:
            ax.text(0.5, 0.5, "PENDING", transform=ax.transAxes, ha="center", va="center", color=COLORS["gray"])
        else:
            ax.legend(fontsize=8, frameon=False)
        ax.grid(axis="y", alpha=0.25)
    if r3_an is None:
        _add_pending_banner(fig)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def render_simpson(out_path: Path, r2_an: dict[str, Any] | None, r3_an: dict[str, Any] | None) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
    tiers = ["0-2", "3-5", "6+"]
    x = np.arange(len(tiers))
    for ax, ds in zip(axes, ("WN18RR", "FACT")):
        ax.set_title(f"{ds} — Minh họa Simpson trước/sau tái nối")
        ax.set_xticks(x)
        ax.set_xticklabels(tiers)
        ax.set_xlabel("Bậc thực thể")
        ax.set_ylabel("Trung bình delta cosine")
        plotted = False
        for lbl, an, ls, alpha in (("R2", r2_an, "-", 0.9), ("R3", r3_an, "--", 0.9)):
            if an is None:
                continue
            simp = {r["state"]: r for r in an["simpson_summary"] if r["dataset"] == ds}
            if "control_G0" in simp:
                s = simp["control_G0"]
                ax.plot(x, [s["mean_0_2"], s["mean_3_5"], s["mean_6plus"]], marker="o", linestyle=ls, alpha=alpha, color=COLORS["blue"], label=f"{lbl} Control G0 (0-2−6+={s['mean_low_minus_high']:+.4f})")
                plotted = True
            if "edge_native_rewire" in simp:
                s = simp["edge_native_rewire"]
                ax.plot(x, [s["mean_0_2"], s["mean_3_5"], s["mean_6plus"]], marker="s", linestyle=ls, alpha=alpha, color=COLORS["green"], label=f"{lbl} Edge rewire (0-2−6+={s['mean_low_minus_high']:+.4f})")
                plotted = True
        if not plotted:
            ax.text(0.5, 0.5, "PENDING", transform=ax.transAxes, ha="center", va="center", color=COLORS["gray"])
        else:
            ax.legend(fontsize=8, frameon=False)
        ax.grid(alpha=0.25)
    if r3_an is None:
        _add_pending_banner(fig)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def render_h3_h5(out_path: Path, r2_h3_rows: list[dict[str, str]], r3_h3_rows: list[dict[str, str]]) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), sharey=True)
    factors = ["init", "neg", "batch"]
    x = np.arange(len(factors))
    width = 0.19
    for ax, ds in zip(axes, ("WN18RR", "FACT")):
        ax.set_title(f"{ds} — H3–H5 (ALL_eval)\nM & V KHÔNG phải tỷ trọng phương sai")
        ax.set_xticks(x)
        ax.set_xticklabels(["Init (H3)", "Neg (H4)", "Batch (H5)"])
        ax.set_ylabel("Tỷ số so với FullRetrain")
        ax.set_ylim(0, 1.15)
        has_any = False

        def _extract(rows: list[dict[str, str]]) -> tuple[list[float], list[float]]:
            lookup = {r["factor"]: r for r in rows if r.get("dataset") == ds and r.get("group") == "ALL_eval"}
            ms = [float(lookup[f]["M_mean4"]) if f in lookup and lookup[f].get("M_mean4") else np.nan for f in factors]
            vs = [float(lookup[f]["V_mean4"]) if f in lookup and lookup[f].get("V_mean4") else np.nan for f in factors]
            return ms, vs

        if r2_h3_rows:
            ms, vs = _extract(r2_h3_rows)
            if not all(np.isnan(ms)):
                ax.bar(x - 1.5 * width, ms, width, color=COLORS["blue"], label="R2 M_ratio")
                ax.bar(x - 0.5 * width, vs, width, color=COLORS["sky"], label="R2 V_marginal")
                has_any = True
        if r3_h3_rows:
            ms3, vs3 = _extract(r3_h3_rows)
            if not all(np.isnan(ms3)):
                ax.bar(x + 0.5 * width, ms3, width, color=COLORS["vermilion"], label="R3 M_ratio")
                ax.bar(x + 1.5 * width, vs3, width, color=COLORS["orange"], label="R3 V_marginal")
                has_any = True
        if not has_any:
            ax.text(0.5, 0.5, "PENDING", transform=ax.transAxes, ha="center", va="center", color=COLORS["gray"])
        else:
            ax.legend(fontsize=8, frameon=False)
        ax.grid(axis="y", alpha=0.25)
    if not r3_h3_rows:
        _add_pending_banner(fig)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def render_discrepancy_summary(out_path: Path, verify_payload: dict[str, Any] | None) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.1))
    pw_models = (verify_payload or {}).get("pairwise_models") or []
    ax_hist, ax_bar = axes
    ax_hist.set_title("Phân bố max |R3 − R2| (E & R)")
    ax_hist.set_xlabel("max_abs_diff")
    ax_hist.set_ylabel("Số model")
    ax_bar.set_title("Phân loại trạng thái ghép cặp theo model_id")
    ax_bar.set_ylabel("Số model")

    if not pw_models:
        ax_hist.text(0.5, 0.5, "PENDING: Chưa có pairwise R2–R3", transform=ax_hist.transAxes, ha="center", va="center", color=COLORS["gray"])
        ax_bar.text(0.5, 0.5, "PENDING: Chưa có pairwise R2–R3", transform=ax_bar.transAxes, ha="center", va="center", color=COLORS["gray"])
        _add_pending_banner(fig)
    else:
        e_diffs = [float(r["E_max_abs_diff"]) for r in pw_models if r.get("E_max_abs_diff") is not None]
        r_diffs = [float(r["R_max_abs_diff"]) for r in pw_models if r.get("R_max_abs_diff") is not None]
        if e_diffs:
            ax_hist.hist(e_diffs, bins=20, color=COLORS["blue"], alpha=0.7, label="E")
        if r_diffs:
            ax_hist.hist(r_diffs, bins=20, color=COLORS["orange"], alpha=0.6, label="R")
        ax_hist.legend(frameon=False)
        statuses = ["PASS", "FAIL", "INCOMPLETE", "NOT_VERIFIED"]
        counts = [sum(1 for r in pw_models if r.get("status") == s) for s in statuses]
        bar_colors = [COLORS["green"], COLORS["vermilion"], COLORS["orange"], COLORS["gray"]]
        ax_bar.bar(statuses, counts, color=bar_colors)
        for i, c in enumerate(counts):
            ax_bar.text(i, c + 0.5, str(c), ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def render_acceptance_dashboard(out_path: Path, verify_payload: dict[str, Any] | None) -> None:
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.axis("off")
    ax.set_title("Bảng tổng hợp nghiệm thu kỹ thuật & khoa học (R2–R3)", fontsize=12, weight="bold", pad=12)

    if verify_payload is None or not verify_payload.get("checks"):
        rows = [
            ["Tính đầy đủ 168 model ID", "R2: PASS (ref)", "R3: PENDING"],
            ["Hash/Receipt/Manifest/Git", "R2: PASS (ref)", "R3: PENDING"],
            ["Native parity 3 seed", "R2: PASS (0.0)", "R3: PENDING"],
            ["Tái lập bitwise E/R/loss", "—", "PENDING"],
            ["H1 / Simpson / H3–H5", "R2 v3: EXECUTED", "R3: PENDING"],
            ["G2 (54 đơn vị chấm kép)", "PENDING", "BLOCKED (không tự chứng nhận)"],
        ]
        col_labels = ["Hạng mục", "Trạng thái R2 / Hiện hành", "Trạng thái R3"]
        table = ax.table(cellText=rows, colLabels=col_labels, loc="center", cellLoc="left")
        table.auto_set_font_size(False)
        table.set_fontsize(9.5)
        table.scale(1.0, 1.8)
        _add_pending_banner(fig)
    else:
        rows = [[c["check_id"], c["category"], c["status"], str(c["required"])] for c in verify_payload["checks"][:18]]
        col_labels = ["Check ID", "Nhóm", "Trạng thái", "Bắt buộc"]
        table = ax.table(cellText=rows, colLabels=col_labels, loc="center", cellLoc="left")
        table.auto_set_font_size(False)
        table.set_fontsize(8.5)
        table.scale(1.0, 1.35)
        color_map = {"PASS": "#D5F5E3", "FAIL": "#FADBD8", "INCOMPLETE": "#FCF3CF", "NOT_VERIFIED": "#EBEDEF"}
        for r_idx, row in enumerate(rows, start=1):
            table[(r_idx, 2)].set_facecolor(color_map.get(row[2], "white"))
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def generate_all_figures(
    out_dir: Path,
    *,
    verify_json: Path | None = None,
    analysis_json: Path | None = None,
    r2_h3_csv: Path | None = None,
    r3_h3_csv: Path | None = None,
    r2_losses_npz: Path | None = None,
    r3_losses_npz: Path | None = None,
) -> list[str]:
    _configure_matplotlib()
    tc.check_safe_output_dir(out_dir)
    out_dir.mkdir(parents=True, exist_ok=False)

    verify_payload = tc.read_strict_json(verify_json) if (verify_json and verify_json.is_file()) else None
    an_payload = tc.read_strict_json(analysis_json) if (analysis_json and analysis_json.is_file()) else None
    r2_an = (an_payload or {}).get("runs", {}).get("R2")
    r3_an = (an_payload or {}).get("runs", {}).get("R3")
    r2_h3_rows = _read_csv_rows(r2_h3_csv) if r2_h3_csv else []
    r3_h3_rows = _read_csv_rows(r3_h3_csv) if r3_h3_csv else []
    r2_losses = tc.safe_load_npz(r2_losses_npz) if (r2_losses_npz and r2_losses_npz.is_file()) else None
    r3_losses = tc.safe_load_npz(r3_losses_npz) if (r3_losses_npz and r3_losses_npz.is_file()) else None

    files = [
        "fig01_training_loss_r2_r3.png",
        "fig02_delta_cosine_by_degree_tier.png",
        "fig03_simpson_before_after_rewire.png",
        "fig04_h3_h5_factor_isolation.png",
        "fig05_r2_r3_discrepancy_summary.png",
        "fig06_acceptance_dashboard.png",
    ]
    render_loss_curves(out_dir / files[0], r2_losses, r3_losses)
    render_delta_by_tier(out_dir / files[1], r2_an, r3_an)
    render_simpson(out_dir / files[2], r2_an, r3_an)
    render_h3_h5(out_dir / files[3], r2_h3_rows, r3_h3_rows)
    render_discrepancy_summary(out_dir / files[4], verify_payload)
    render_acceptance_dashboard(out_dir / files[5], verify_payload)

    pw_models = (verify_payload or {}).get("pairwise_models") or []
    failed = [r for r in pw_models if r.get("status") != "PASS"]
    tc.write_csv_exclusive(
        out_dir / "failed_models_table.csv",
        failed,
        fieldnames=["model_id", "status", "failure_reasons", "E_max_abs_diff", "R_max_abs_diff"],
    )
    tc.write_json_exclusive(
        out_dir / "figures_manifest.json",
        {
            "toolkit_version": tc.TOOLKIT_VERSION,
            "generated_at_utc": tc.utc_now_iso(),
            "r3_present": r3_an is not None or bool(pw_models),
            "pending_placeholders": r3_an is None and not bool(pw_models),
            "files": {fn: tc.sha256_file(out_dir / fn) for fn in [*files, "failed_models_table.csv"]},
        },
    )
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render R2-R3 reproducibility figures (Agg, PNG, no overwrite)")
    parser.add_argument("--verify-json", type=Path, default=None)
    parser.add_argument("--analysis-json", type=Path, default=None)
    parser.add_argument("--r2-h3-csv", type=Path, default=None)
    parser.add_argument("--r3-h3-csv", type=Path, default=None)
    parser.add_argument("--r2-losses-npz", type=Path, default=None)
    parser.add_argument("--r3-losses-npz", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    if args.dry_run:
        tc.check_safe_output_dir(args.out_dir)
        print(json.dumps({"dry_run": True, "out_dir": str(args.out_dir), "figures_planned": 6}, indent=2))
        return 0

    files = generate_all_figures(
        args.out_dir,
        verify_json=args.verify_json,
        analysis_json=args.analysis_json,
        r2_h3_csv=args.r2_h3_csv,
        r3_h3_csv=args.r3_h3_csv,
        r2_losses_npz=args.r2_losses_npz,
        r3_losses_npz=args.r3_losses_npz,
    )
    print(json.dumps({"out_dir": str(args.out_dir), "generated": files}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
