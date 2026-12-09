"""Generate a 4-panel scientific visualization of the reviewed Step 1 Dev frame.

Reads only finalized Step 1 outputs (`outputs/v4_step1_frame_reviewed/`) and writes
`reports/figures/v4_step1_frame_overview.png`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FRAME_DIR = ROOT / "outputs/v4_step1_frame_reviewed"
DEFAULT_PRE_DIR = ROOT / "outputs/v4_step1_frame"
DEFAULT_OUTPUT = ROOT / "reports/figures/v4_step1_frame_overview.png"

# Colorblind-safe, high-contrast palette anchored to Okabe-Ito on white + neutral slate
C_TT = "#0072B2"       # Tuoi Tre Cong nghe (deep blue)
C_VNE = "#D55E00"      # VnExpress So hoa (vermillion)
C_X1 = "#6D28D9"       # X1 Pilot isolated (deep violet, >6:1 on white)
C_EXCL = "#64748B"     # Excluded filter blobs (slate)
C_RAW = "#CBD5E1"      # Context light slate
C_MERGE = "#047857"    # Human-reviewed cross-source MERGE (emerald, >5:1 on white)
C_DARK = "#0F172A"
C_MUTED = "#475569"
C_GRID = "#E2E8F0"


def load_step1_stats(frame_dir: Path, pre_dir: Path | None = None) -> dict[str, Any]:
    """Load and aggregate verified counts from Step 1 outputs."""
    frame_df = pd.read_parquet(frame_dir / "frame.parquet")
    story_df = pd.read_parquet(frame_dir / "story_groups.parquet")
    report = json.loads((frame_dir / "frame_report.json").read_text(encoding="utf-8"))
    pre_report = None
    if pre_dir is not None and (pre_dir / "frame_report.json").is_file():
        pre_report = json.loads((pre_dir / "frame_report.json").read_text(encoding="utf-8"))

    v4_blobs = frame_df[frame_df["split_partition"] == "V4_OPEN_CANDIDATE"]
    x1_blobs = frame_df[frame_df["split_partition"] == "X1_PILOT"]
    excl_blobs = frame_df[frame_df["split_partition"] == "EXCLUDED_FILTER"]

    v4_sg = story_df[story_df["split_partition"] == "V4_OPEN_CANDIDATE"]
    x1_sg = story_df[story_df["split_partition"] == "X1_PILOT"]
    cross_sg = v4_sg[v4_sg["is_cross_source_group"]].copy()

    months = sorted(v4_sg["representative_published_month_vn"].unique())
    monthly = (
        pd.crosstab(v4_sg["representative_published_month_vn"], v4_sg["representative_source_id"])
        .reindex(index=months, columns=["tuoitre_congnghe", "vnexpress_sohoa"], fill_value=0)
    )

    x1_win = (
        pd.crosstab(x1_sg["representative_source_id"], x1_sg["representative_window_id"])
        .reindex(index=["tuoitre_congnghe", "vnexpress_sohoa"], columns=["CW1", "CW2", "CW3"], fill_value=0)
    )

    group_sizes = story_df["group_size"].value_counts().sort_index().to_dict()
    excl_reasons = excl_blobs["reason_code"].value_counts()

    return {
        "frame_df": frame_df,
        "story_df": story_df,
        "report": report,
        "pre_report": pre_report,
        "v4_blobs": v4_blobs,
        "x1_blobs": x1_blobs,
        "excl_blobs": excl_blobs,
        "v4_sg": v4_sg,
        "x1_sg": x1_sg,
        "cross_sg": cross_sg,
        "months": months,
        "monthly": monthly,
        "x1_win": x1_win,
        "group_sizes": group_sizes,
        "excl_no_kw": int(excl_reasons.get("NO_DOMAIN_KEYWORD", 0)),
        "excl_other": int(len(excl_blobs) - int(excl_reasons.get("NO_DOMAIN_KEYWORD", 0))),
    }


def _fmt(n: int) -> str:
    """Format integer with Vietnamese dot thousands separator."""
    return f"{int(n):,}".replace(",", ".")


def _style_axis(ax: plt.Axes, *, grid_axis: str = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#94A3B8")
    ax.spines["bottom"].set_color("#94A3B8")
    ax.tick_params(colors=C_DARK, labelsize=9.5)
    ax.grid(axis=grid_axis, color=C_GRID, linestyle="--", linewidth=0.8, alpha=0.85)
    ax.set_axisbelow(True)


def build_step1_figure(
    frame_dir: Path = DEFAULT_FRAME_DIR,
    output_path: Path = DEFAULT_OUTPUT,
    pre_dir: Path | None = DEFAULT_PRE_DIR,
) -> Figure:
    """Create and save the 4-panel Step 1 frame overview figure."""
    plt.rcParams["font.family"] = "Segoe UI"
    plt.rcParams["axes.edgecolor"] = "#94A3B8"

    s = load_step1_stats(frame_dir, pre_dir=pre_dir)
    rep = s["report"]
    pre_rep = s["pre_report"]
    nh = rep["nh_eligible_matrix"]

    fig = plt.figure(figsize=(16.5, 10.6), dpi=200, facecolor="#FFFFFF", layout="constrained")
    gs = fig.add_gridspec(2, 2, hspace=0.22, wspace=0.14)

    pre_v4_str = (
        f" · Trước rà tay: {_fmt(pre_rep['grouping_summary']['group_counts_by_partition']['V4_OPEN_CANDIDATE'])} nhóm → sau 3 MERGE"
        if pre_rep is not None
        else ""
    )
    frame_sha = rep["output_hashes"]["frame.parquet"][:12]
    total_blobs = len(s["frame_df"])
    v4_sg_total = len(s["v4_sg"])
    fig.suptitle(
        f"Bước 1 (v4): Khung Lấy Mẫu Dev Sau Rà Tay — Từ {_fmt(total_blobs)} Blob Tới {_fmt(v4_sg_total)} Story Groups Đủ Điều Kiện",
        fontsize=15.5,
        fontweight="bold",
        color=C_DARK,
    )

    # -------------------------------------------------------------------------
    # PANEL A: Funnel & X1 Isolation (Horizontal stacked bars on 0..5,600 scale)
    # -------------------------------------------------------------------------
    ax_a = fig.add_subplot(gs[0, 0])
    _style_axis(ax_a, grid_axis="x")
    ax_a.set_title(
        "A. Phễu Lọc Kho, Pool So Trùng & Cô Lập X1 (nền gốc 0)",
        loc="left",
        fontsize=11.8,
        fontweight="bold",
        color=C_DARK,
        pad=10,
    )

    y_pos = np.array([3, 2, 1, 0])
    labels_a = [
        "1. Blob duy nhất\n(từ 20.698 dòng S4.4)",
        "2. Loại ngoài pool\n(từ khóa / lỗi KT)",
        "3. Pool Bước 1\n(so trùng 3 lớp)",
        "4. Story Group cuối\n(sau 3 MERGE)",
    ]

    tt_total = int((s["frame_df"]["source_id"] == "tuoitre_congnghe").sum())
    vne_total = int((s["frame_df"]["source_id"] == "vnexpress_sohoa").sum())
    ax_a.barh(y_pos[0], tt_total, height=0.52, color=C_TT, edgecolor="white", linewidth=1)
    ax_a.barh(
        y_pos[0],
        vne_total,
        left=tt_total,
        height=0.52,
        color=C_VNE,
        edgecolor="white",
        linewidth=1,
        hatch="///",
    )
    ax_a.text(
        tt_total / 2,
        y_pos[0],
        f"TT\n{_fmt(tt_total)}",
        ha="center",
        va="center",
        color="white",
        fontweight="bold",
        fontsize=8.8,
    )
    ax_a.text(
        tt_total + vne_total / 2,
        y_pos[0],
        f"VnExpress {_fmt(vne_total)}",
        ha="center",
        va="center",
        color="white",
        fontweight="bold",
        fontsize=9.2,
        bbox={"boxstyle": "round,pad=0.22", "facecolor": C_VNE, "edgecolor": "none"},
    )
    ax_a.text(total_blobs + 85, y_pos[0], f"{_fmt(total_blobs)} blobs", va="center", ha="left", fontweight="bold", color=C_DARK, fontsize=9.5)

    # Row 2 (y=2): NO_DOMAIN_KEYWORD + Other filter/quality exclusions
    ax_a.barh(y_pos[1], s["excl_no_kw"], height=0.52, color=C_EXCL, edgecolor="white", linewidth=1)
    ax_a.barh(y_pos[1], s["excl_other"], left=s["excl_no_kw"], height=0.52, color="#334155", edgecolor="white", linewidth=1)
    ax_a.text(s["excl_no_kw"] / 2, y_pos[1], f"Ngoài từ khóa: {_fmt(s['excl_no_kw'])}", ha="center", va="center", color="white", fontweight="bold", fontsize=9.0)
    ax_a.text(
        len(s["excl_blobs"]) + 85,
        y_pos[1],
        f"{_fmt(len(s['excl_blobs']))} (+{s['excl_other']} lỗi đọc / <200 ký tự / thiếu giờ)",
        va="center",
        ha="left",
        color=C_MUTED,
        fontsize=8.8,
    )

    # Row 3 (y=1): Pool = V4 blobs + X1 blobs
    v4_blob_n = len(s["v4_blobs"])
    x1_blob_n = len(s["x1_blobs"])
    x1_locked_n = int(rep["x1_verification"]["x1_locked_blobs_in_inventory"])
    x1_revised_n = x1_blob_n - x1_locked_n
    ax_a.barh(y_pos[2], v4_blob_n, height=0.52, color="#0284C7", edgecolor="white", linewidth=1)
    ax_a.barh(y_pos[2], x1_blob_n, left=v4_blob_n, height=0.52, color=C_X1, edgecolor="white", linewidth=1, hatch="xx")
    ax_a.text(v4_blob_n / 2, y_pos[2], f"Ứng viên v4: {_fmt(v4_blob_n)} blobs", ha="center", va="center", color="white", fontweight="bold", fontsize=9.0)
    ax_a.text(
        v4_blob_n + x1_blob_n + 85,
        y_pos[2],
        f"{_fmt(v4_blob_n + x1_blob_n)} (gồm {x1_blob_n} X1: {x1_locked_n} khóa + {x1_revised_n} bản sửa URL/ID)",
        va="center",
        ha="left",
        color=C_X1,
        fontweight="semibold",
        fontsize=8.7,
    )

    # Row 4 (y=0): Story groups = eligible + X1
    v4_sg_n = len(s["v4_sg"])
    x1_sg_n = len(s["x1_sg"])
    dev_sg_n = int(s["x1_sg"]["touches_x1_dev"].sum())
    gold_sg_n = int(s["x1_sg"]["touches_x1_gold"].sum())
    ax_a.barh(y_pos[3], v4_sg_n, height=0.52, color=C_MERGE, edgecolor="white", linewidth=1)
    ax_a.barh(y_pos[3], x1_sg_n, left=v4_sg_n, height=0.52, color=C_X1, edgecolor="white", linewidth=1, hatch="xx")
    ax_a.text(v4_sg_n / 2, y_pos[3], f"Đủ ĐK v4: {_fmt(v4_sg_n)} nhóm", ha="center", va="center", color="white", fontweight="bold", fontsize=9.2)
    ax_a.text(
        v4_sg_n + x1_sg_n + 85,
        y_pos[3],
        f"{_fmt(v4_sg_n + x1_sg_n)} nhóm (+{x1_sg_n} X1 cô lập: {dev_sg_n} Dev, {gold_sg_n} Gold · 0 giao)",
        va="center",
        ha="left",
        color=C_DARK,
        fontweight="bold",
        fontsize=8.8,
    )

    ax_a.set_yticks(y_pos)
    ax_a.set_yticklabels(labels_a, fontsize=9.2, fontweight="semibold")
    ax_a.set_xlim(0, 6250)
    ax_a.set_ylim(-0.55, 3.6)
    ax_a.set_xlabel("Số lượng phiên bản (blobs) hoặc nhóm câu chuyện (story_group_id)", fontsize=9.5, color=C_MUTED)

    # -------------------------------------------------------------------------
    # PANEL B: Deduplication Compression & Group Sizes + Rule Breakdown
    # -------------------------------------------------------------------------
    ax_b = fig.add_subplot(gs[0, 1])
    _style_axis(ax_b, grid_axis="y")
    ax_b.set_title(
        "B. Mức Nén Khử Trùng Theo Nguồn & Cơ Cấu Gộp (V4 + X1)",
        loc="left",
        fontsize=11.8,
        fontweight="bold",
        color=C_DARK,
        pad=10,
    )

    categories_b = ["Tuổi Trẻ\n(pool blobs vs nhóm)", "VnExpress\n(pool blobs vs nhóm)", "Quy mô nhóm\n(N = 1.790 nhóm)"]
    x_b = np.array([0.0, 1.35, 2.85])
    w_b = 0.34

    # Tuoi Tre: pool blobs (871 V4 + 12 X1 = 883) vs story groups (870 V4 + 12 X1 = 882)
    tt_pool_v4 = int((s["v4_blobs"]["source_id"] == "tuoitre_congnghe").sum())
    tt_pool_x1 = int((s["x1_blobs"]["source_id"] == "tuoitre_congnghe").sum())
    tt_sg_v4 = int((s["v4_sg"]["representative_source_id"] == "tuoitre_congnghe").sum())
    tt_sg_x1 = int((s["x1_sg"]["representative_source_id"] == "tuoitre_congnghe").sum())

    # VnExpress: pool blobs (1721 V4 + 90 X1 = 1811) vs story groups (861 V4 + 47 X1 = 908)
    vne_pool_v4 = int((s["v4_blobs"]["source_id"] == "vnexpress_sohoa").sum())
    vne_pool_x1 = int((s["x1_blobs"]["source_id"] == "vnexpress_sohoa").sum())
    vne_sg_v4 = int((s["v4_sg"]["representative_source_id"] == "vnexpress_sohoa").sum())
    vne_sg_x1 = int((s["x1_sg"]["representative_source_id"] == "vnexpress_sohoa").sum())

    # Bars for Tuoi Tre (x=0)
    ax_b.bar(x_b[0] - w_b / 2 - 0.03, tt_pool_v4, width=w_b, color="#7DD3FC", edgecolor=C_TT, linewidth=1.1, label="Pool blobs (v4)")
    ax_b.bar(x_b[0] - w_b / 2 - 0.03, tt_pool_x1, bottom=tt_pool_v4, width=w_b, color=C_X1, edgecolor="white")
    ax_b.bar(x_b[0] + w_b / 2 + 0.03, tt_sg_v4, width=w_b, color=C_TT, edgecolor="white", label="Story groups (v4)")
    ax_b.bar(x_b[0] + w_b / 2 + 0.03, tt_sg_x1, bottom=tt_sg_v4, width=w_b, color=C_X1, edgecolor="white")

    # Bars for VnExpress (x=1.35)
    ax_b.bar(x_b[1] - w_b / 2 - 0.03, vne_pool_v4, width=w_b, color="#FDBA74", edgecolor=C_VNE, linewidth=1.1, hatch="///")
    ax_b.bar(x_b[1] - w_b / 2 - 0.03, vne_pool_x1, bottom=vne_pool_v4, width=w_b, color=C_X1, edgecolor="white", hatch="xx")
    ax_b.bar(x_b[1] + w_b / 2 + 0.03, vne_sg_v4, width=w_b, color=C_VNE, edgecolor="white", hatch="///")
    ax_b.bar(x_b[1] + w_b / 2 + 0.03, vne_sg_x1, bottom=vne_sg_v4, width=w_b, color=C_X1, edgecolor="white", hatch="xx")

    ax_b.text(x_b[0] - w_b / 2 - 0.03, tt_pool_v4 + tt_pool_x1 + 35, f"{tt_pool_v4 + tt_pool_x1:,}\n({tt_pool_x1} X1)".replace(",", "."), ha="center", va="bottom", fontsize=8.4, color=C_DARK)
    ax_b.text(x_b[0] + w_b / 2 + 0.03, tt_sg_v4 + tt_sg_x1 + 35, f"{tt_sg_v4 + tt_sg_x1:,}\n({tt_sg_x1} X1)".replace(",", "."), ha="center", va="bottom", fontsize=8.4, fontweight="bold", color=C_TT)
    ax_b.text(x_b[1] - w_b / 2 - 0.03, vne_pool_v4 + vne_pool_x1 + 35, f"{vne_pool_v4 + vne_pool_x1:,}\n({vne_pool_x1} X1)".replace(",", "."), ha="center", va="bottom", fontsize=8.4, color=C_DARK)
    ax_b.text(x_b[1] + w_b / 2 + 0.03, vne_sg_v4 + vne_sg_x1 + 35, f"{vne_sg_v4 + vne_sg_x1:,}\n({vne_sg_x1} X1)".replace(",", "."), ha="center", va="bottom", fontsize=8.4, fontweight="bold", color=C_VNE)

    # Group size bars at x = 2.60, 2.95, 3.30
    gs_x = [2.52, 2.90, 3.28]
    gs_vals = [s["group_sizes"].get(1, 0), s["group_sizes"].get(2, 0), s["group_sizes"].get(3, 0)]
    gs_colors = ["#334155", "#0284C7", C_MERGE]
    for gx, gv, gc, glbl in zip(gs_x, gs_vals, gs_colors, ["1 bài", "2 bài", "3 bài"]):
        ax_b.bar(gx, gv, width=0.28, color=gc, edgecolor="white")
        ax_b.text(gx, gv + 30, f"{gv}\n({glbl})", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=C_DARK)

    # Compact annotation box detailing merge rules
    merge_links = rep["grouping_summary"]["merge_links_applied_by_rule"]
    total_edges = sum(int(v) for v in merge_links.values())
    rule_box = (
        f"Liên kết gộp đã nối ({_fmt(total_edges)} cạnh):\n"
        f"• URL chuẩn hóa: {merge_links.get('CANONICAL_URL_MATCH', 0)}\n"
        f"• Văn bản v2 trùng 100%: {merge_links.get('EXACT_V2_TEXT', 0)}\n"
        f"• Duyệt tay MERGE xuyên nguồn: {merge_links.get('HUMAN_REVIEW_MERGE', 0)}\n"
        f"• Đổi slug cùng mã bài: {merge_links.get('PUBLISHER_ARTICLE_ID_MATCH', 0)}\n"
        "→ VnExpress nén ~2,0× (bắt nhiều ảnh Wayback)"
    )
    ax_b.text(
        0.58,
        0.95,
        rule_box,
        transform=ax_b.transAxes,
        va="top",
        ha="left",
        fontsize=8.3,
        color=C_DARK,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#F8FAFC", "edgecolor": "#CBD5E1", "linewidth": 1.0},
    )

    ax_b.set_xticks([0.0, 1.35, 2.90])
    ax_b.set_xticklabels(categories_b, fontsize=9.2, fontweight="semibold")
    ax_b.set_ylim(0, 2120)
    ax_b.set_ylabel("Số lượng blob / story_group_id", fontsize=9.5, color=C_MUTED)
    ax_b.legend(
        handles=[
            plt.Rectangle((0, 0), 1, 1, facecolor="#94A3B8", edgecolor=C_DARK, label="Cột trái mỗi nguồn: Pool blobs"),
            plt.Rectangle((0, 0), 1, 1, facecolor=C_DARK, label="Cột phải mỗi nguồn: Story groups cuối"),
            plt.Rectangle((0, 0), 1, 1, facecolor=C_X1, hatch="xx", edgecolor="white", label="Phần X1 bị cô lập (đỉnh cột)"),
        ],
        loc="upper left",
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor=C_GRID,
        fontsize=8.2,
    )

    # -------------------------------------------------------------------------
    # PANEL C: 6-Stratum N_h Sampling Matrix vs n_h = 4 gate
    # -------------------------------------------------------------------------
    ax_c = fig.add_subplot(gs[1, 0])
    _style_axis(ax_c, grid_axis="y")
    ax_c.set_title(
        f"C. Ma Trận 6 Tầng N_h Cho Bước 2 (Tổng {_fmt(v4_sg_n)} nhóm · min N_h = {rep['min_cell_nh']})",
        loc="left",
        fontsize=11.8,
        fontweight="bold",
        color=C_DARK,
        pad=10,
    )

    w_ids = ["CW1", "CW2", "CW3"]
    w_labels = [
        "CW1\n(2025-03..2025-08)",
        "CW2\n(2025-09..2026-02)",
        "CW3\n(2026-03..2026-08)",
    ]
    x_c = np.arange(len(w_ids))
    bar_w = 0.34

    tt_nh = [nh["tuoitre_congnghe"][w] for w in w_ids]
    vne_nh = [nh["vnexpress_sohoa"][w] for w in w_ids]
    tt_x1_w = [int(s["x1_win"].loc["tuoitre_congnghe", w]) for w in w_ids]
    vne_x1_w = [int(s["x1_win"].loc["vnexpress_sohoa", w]) for w in w_ids]

    b_tt = ax_c.bar(x_c - bar_w / 2 - 0.02, tt_nh, width=bar_w, color=C_TT, edgecolor="white", label="Tuổi Trẻ Công nghệ (đủ ĐK)")
    b_vne = ax_c.bar(x_c + bar_w / 2 + 0.02, vne_nh, width=bar_w, color=C_VNE, edgecolor="white", hatch="///", label="VnExpress Số hóa (đủ ĐK)")

    for idx, bar in enumerate(b_tt):
        val = tt_nh[idx]
        ax_c.text(bar.get_x() + bar.get_width() / 2, val + 6, f"{val}\n(-{tt_x1_w[idx]} X1)", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=C_TT)
    for idx, bar in enumerate(b_vne):
        val = vne_nh[idx]
        ax_c.text(bar.get_x() + bar.get_width() / 2, val + 6, f"{val}\n(-{vne_x1_w[idx]} X1)", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=C_VNE)

    # Mark threshold n_h = 4 per cell cleanly in top whitespace (no overlap on bars)
    ax_c.axhline(4, color="#DC2626", linestyle="--", linewidth=1.6, zorder=4)
    ax_c.text(
        2.44,
        384,
        f"Ngưỡng rút Bước 2: n_h = 4 nhóm/ô (đường đỏ đứt nét)\nmin N_h = {rep['min_cell_nh']} (dư {rep['min_cell_nh'] // 4}×, π = 1,30%–1,45%)",
        ha="right",
        va="top",
        fontsize=8.3,
        color="#991B1B",
        fontweight="semibold",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#FEF2F2", "edgecolor": "#FCA5A5"},
    )

    ax_c.set_xticks(x_c)
    ax_c.set_xticklabels(w_labels, fontsize=9.5, fontweight="semibold")
    ax_c.set_ylim(0, 398)
    ax_c.set_ylabel("Số story_group_id đủ điều kiện (N_h)", fontsize=9.5, color=C_MUTED)
    ax_c.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor=C_GRID, fontsize=8.8)

    # -------------------------------------------------------------------------
    # PANEL D: 18-Month Temporal Trajectory + 3 Cross-Source MERGE Callouts
    # -------------------------------------------------------------------------
    ax_d = fig.add_subplot(gs[1, 1])
    _style_axis(ax_d, grid_axis="y")
    ax_d.set_title(
        f"D. Phân Bố Theo Tháng Của {_fmt(v4_sg_n)} Nhóm Đủ Điều Kiện (2025-03 .. 2026-08)",
        loc="left",
        fontsize=11.8,
        fontweight="bold",
        color=C_DARK,
        pad=10,
    )

    xm = np.arange(len(s["months"]))
    tt_m = s["monthly"]["tuoitre_congnghe"].to_numpy()
    vne_m = s["monthly"]["vnexpress_sohoa"].to_numpy()

    # Window background bands: CW1 (0..5), CW2 (6..11), CW3 (12..17)
    ax_d.axvspan(-0.5, 5.5, color="#F1F5F9", alpha=0.85, zorder=0)
    ax_d.axvspan(5.5, 11.5, color="#FFFFFF", alpha=1.0, zorder=0)
    ax_d.axvspan(11.5, 17.5, color="#F1F5F9", alpha=0.85, zorder=0)
    ax_d.axvline(5.5, color="#94A3B8", linestyle=":", linewidth=1.2)
    ax_d.axvline(11.5, color="#94A3B8", linestyle=":", linewidth=1.2)

    ax_d.plot(xm, tt_m, color=C_TT, marker="o", linewidth=2.2, markersize=6, label=f"Tuổi Trẻ Công nghệ ({_fmt(tt_sg_v4)} nhóm)")
    ax_d.plot(xm, vne_m, color=C_VNE, marker="s", linestyle="--", linewidth=2.2, markersize=5.8, label=f"VnExpress Số hóa ({_fmt(vne_sg_v4)} nhóm)")

    # Direct labels for key monthly extremes (placed safely away from borders)
    tt_max_i, tt_min_i = int(np.argmax(tt_m)), int(np.argmin(tt_m))
    vne_max_i, vne_min_i = int(np.argmax(vne_m)), int(np.argmin(vne_m))
    for i, val, dy, col in [
        (tt_max_i, tt_m[tt_max_i], 5, C_TT),
        (tt_min_i, tt_m[tt_min_i], -8, C_TT),
        (vne_max_i, vne_m[vne_max_i], 5, C_VNE),
        (vne_min_i, vne_m[vne_min_i], -8, C_VNE),
    ]:
        ax_d.text(i, val + dy, f"{int(val)}", ha="center", va="center", fontsize=8.4, fontweight="bold", color=col)

    # Window banners cleanly above peaks
    cw_totals = [tt_nh[idx] + vne_nh[idx] for idx in range(3)]
    for x0, lbl, tot in [(2.5, "CW1", cw_totals[0]), (8.5, "CW2", cw_totals[1]), (14.5, "CW3", cw_totals[2])]:
        ax_d.text(x0, 107, f"{lbl} ({tot} nhóm)", ha="center", va="top", fontsize=9.0, fontweight="bold", color=C_MUTED)

    # Highlight months containing the 3 approved cross-source MERGE groups with accurate representative points
    idx_jan = s["months"].index("2026-01")
    idx_may = s["months"].index("2026-05")
    ax_d.annotate(
        "2 MERGE xuyên nguồn (01/2026)\n• Âu Lạc (12/01, đại diện VNE)\n• Asus (30/01, đại diện TT)",
        xy=(idx_jan, vne_m[idx_jan]),
        xytext=(13.6, 94),
        ha="center",
        va="center",
        fontsize=7.9,
        fontweight="semibold",
        color=C_MERGE,
        bbox={"boxstyle": "round,pad=0.32", "facecolor": "#ECFDF5", "edgecolor": "#6EE7B7"},
        arrowprops={"arrowstyle": "->", "color": C_MERGE, "lw": 1.25},
    )
    ax_d.annotate(
        "1 MERGE xuyên nguồn (05/2026)\n• Robot HEIS (25 & 30/05, đại diện TT)",
        xy=(idx_may, tt_m[idx_may]),
        xytext=(14.4, 14),
        ha="center",
        va="center",
        fontsize=7.9,
        fontweight="semibold",
        color=C_MERGE,
        bbox={"boxstyle": "round,pad=0.32", "facecolor": "#ECFDF5", "edgecolor": "#6EE7B7"},
        arrowprops={"arrowstyle": "->", "color": C_MERGE, "lw": 1.25},
    )

    ax_d.set_xticks(xm)
    ax_d.set_xticklabels([m[2:] for m in s["months"]], rotation=35, ha="right", fontsize=8.6)
    ax_d.set_xlim(-0.5, 17.5)
    ax_d.set_ylim(0, 124)
    ax_d.set_xlabel("Tháng đăng khai báo (published_month_vn của bài đại diện)", fontsize=9.5, color=C_MUTED)
    ax_d.set_ylabel("Số story_group_id / tháng", fontsize=9.5, color=C_MUTED)
    ax_d.legend(loc="upper center", ncol=2, frameon=True, facecolor="#FFFFFF", edgecolor=C_GRID, fontsize=8.4)

    # Footer provenance via constrained-layout supxlabel so margins never clip
    fig.supxlabel(
        f"Nguồn dữ liệu thật: outputs/v4_step1_frame_reviewed/ (frame.parquet SHA-256: {frame_sha}…{pre_v4_str}) · "
        f"gate_status = {rep['gate_status']} · Cô lập X1 = 0 giao · Tái lập --workers 8 vs 1 trùng 100%",
        fontsize=8.6,
        color=C_MUTED,
        fontweight="normal",
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200)
    return fig


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frame-dir", type=Path, default=DEFAULT_FRAME_DIR)
    parser.add_argument("--pre-dir", type=Path, default=DEFAULT_PRE_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    build_step1_figure(frame_dir=args.frame_dir, output_path=args.output, pre_dir=args.pre_dir)
    print(f"Saved figure to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
