"""Generate the unified overview diagram for the Evolving-KG v4 Data & Measurement Framework.

Outputs:
    reports/figures/v4_data_framework_overview.png
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "reports/figures/v4_data_framework_overview.png"
FONT_FAMILY = "Segoe UI"


def add_round_box(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    facecolor: str = "#FFFFFF",
    edgecolor: str = "#CBD5E1",
    linewidth: float = 1.4,
    radius: float = 0.75,
    linestyle: str = "-",
    zorder: int = 2,
) -> FancyBboxPatch:
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0,rounding_size={radius}",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=linewidth,
        linestyle=linestyle,
        zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def add_header_pill(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    *,
    facecolor: str,
    textcolor: str = "#FFFFFF",
    fontsize: float = 10.2,
    radius: float = 0.45,
    zorder: int = 4,
) -> None:
    add_round_box(
        ax,
        x,
        y,
        w,
        h,
        facecolor=facecolor,
        edgecolor=facecolor,
        linewidth=0.0,
        radius=radius,
        zorder=zorder,
    )
    ax.text(
        x + w / 2,
        y + h / 2,
        title,
        ha="center",
        va="center",
        fontsize=fontsize,
        fontweight="bold",
        color=textcolor,
        fontfamily=FONT_FAMILY,
        zorder=zorder + 1,
    )


def add_arrow(
    ax: Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    color: str = "#334155",
    linewidth: float = 2.0,
    linestyle: str = "-",
    mutation_scale: float = 12.5,
    zorder: int = 6,
) -> None:
    arrow = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=mutation_scale,
        color=color,
        linewidth=linewidth,
        linestyle=linestyle,
        zorder=zorder,
    )
    ax.add_patch(arrow)


def add_subcard(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    lines: list[str],
    *,
    facecolor: str = "#FFFFFF",
    edgecolor: str = "#94A3B8",
    title_color: str = "#0F172A",
    body_color: str = "#334155",
    title_size: float = 9.0,
    body_size: float = 7.9,
    line_spacing: float = 1.38,
    radius: float = 0.42,
    zorder: int = 3,
) -> None:
    add_round_box(
        ax,
        x,
        y,
        w,
        h,
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=1.1,
        radius=radius,
        zorder=zorder,
    )
    ax.text(
        x + 0.7,
        y + h - 0.65,
        title,
        ha="left",
        va="top",
        fontsize=title_size,
        fontweight="bold",
        color=title_color,
        fontfamily=FONT_FAMILY,
        zorder=zorder + 1,
    )
    top_body = y + h - 2.05
    for idx, text in enumerate(lines):
        ax.text(
            x + 0.7,
            top_body - idx * line_spacing,
            text,
            ha="left",
            va="top",
            fontsize=body_size,
            color=body_color,
            fontfamily=FONT_FAMILY,
            zorder=zorder + 1,
        )


def build_diagram(output_path: Path = OUTPUT_PATH) -> Figure:
    fig = Figure(figsize=(24.0, 17.6), dpi=200, facecolor="#F8FAFC")
    ax = fig.add_axes((0.0, 0.0, 1.0, 1.0))
    ax.set_xlim(0.0, 100.0)
    ax.set_ylim(0.0, 100.0)
    ax.axis("off")

    # ------------------------------------------------------------------
    # 1. HEADER BANNER (y = 93.4 .. 99.0)
    # ------------------------------------------------------------------
    add_round_box(
        ax,
        1.1,
        93.4,
        97.8,
        5.6,
        facecolor="#0F2942",
        edgecolor="#0F2942",
        radius=0.8,
        zorder=2,
    )
    ax.text(
        2.2,
        97.15,
        "KHUNG DỮ LIỆU & ĐO LƯỜNG v4 HỢP NHẤT (8 BƯỚC · G0–G19 · 22 TIÊU CHUẨN V4-01..V4-22)",
        ha="left",
        va="center",
        fontsize=16.8,
        fontweight="bold",
        color="#FFFFFF",
        fontfamily=FONT_FAMILY,
        zorder=3,
    )
    ax.text(
        2.2,
        94.75,
        "Kiến trúc 6 tầng · 25+2 bảng (Schema v2.0) · Bitemporal valid_at = known_at = T · Phân tách [0] Bắt buộc = 0 · [GT] Giao thức · [Dev] Xác lập trên Dev · [CD] Chẩn đoán",
        ha="left",
        va="center",
        fontsize=9.3,
        color="#BAE6FD",
        fontfamily=FONT_FAMILY,
        zorder=3,
    )
    add_header_pill(
        ax,
        75.5,
        94.85,
        22.2,
        2.7,
        "Đường găng: Thời gian → Đo lường → Khóa W7/W8",
        facecolor="#1E4976",
        textcolor="#E0F2FE",
        fontsize=8.6,
        radius=0.4,
    )

    # ------------------------------------------------------------------
    # 2. LEGACY BASELINE STRIP (y = 87.1 .. 92.4)
    # ------------------------------------------------------------------
    add_round_box(
        ax,
        1.1,
        87.1,
        97.8,
        5.3,
        facecolor="#FFFBEB",
        edgecolor="#F59E0B",
        linewidth=1.3,
        radius=0.6,
        zorder=2,
    )
    ax.text(
        2.0,
        91.0,
        "VÌ SAO DỮ LIỆU CŨ v3.3 KHÔNG ĐO ĐƯỢC H1 (KẾT LUẬN: NOT_TESTABLE · M1 BLOCKED):",
        ha="left",
        va="center",
        fontsize=8.9,
        fontweight="bold",
        color="#92400E",
        fontfamily=FONT_FAMILY,
        zorder=3,
    )
    legacy_chips = [
        ("1. Thưa & ít đổi quanh cũ", "71% bậc 1 (TB 1,71) · ≤ 8% anchor đổi"),
        ("2. Lệch thời gian & 0 cạnh mất", "v3.1: 923 giờ crawl · v3.3: 0 mất/9 bước"),
        ("3. Trích ít & 3/10 nhãn = 70%", "41% bài 0 claim · 883 Tuổi Trẻ bị bỏ sót"),
        ("4. IQR(d_sed)=0 & FPR leo thang", "90,6–93,2% d_sed=0 · PC 17,0%@E500"),
        ("5. Lệch Schema & q_id dính Gold", "9/17+17/17 fail · 7 cụm (1 vs 259 dòng)"),
    ]
    chip_w = 18.78
    for idx, (c_title, c_sub) in enumerate(legacy_chips):
        cx = 2.0 + idx * (chip_w + 0.68)
        add_round_box(
            ax,
            cx,
            87.65,
            chip_w,
            2.35,
            facecolor="#FEF3C7",
            edgecolor="#D97706",
            linewidth=0.8,
            radius=0.35,
            zorder=3,
        )
        ax.text(
            cx + 0.45,
            89.4,
            c_title,
            ha="left",
            va="center",
            fontsize=7.95,
            fontweight="bold",
            color="#78350F",
            fontfamily=FONT_FAMILY,
            zorder=4,
        )
        ax.text(
            cx + 0.45,
            88.3,
            c_sub,
            ha="left",
            va="center",
            fontsize=7.25,
            color="#92400E",
            fontfamily=FONT_FAMILY,
            zorder=4,
        )

    # ------------------------------------------------------------------
    # 3. ROW 1: KHỐI A -> KHỐI B -> KHỐI C (y = 57.1 .. 86.2)
    # ------------------------------------------------------------------
    r1_y, r1_h = 57.1, 29.1

    # --- KHỐI A (x = 1.1 .. 29.1, w = 28.0) ---
    ka_x, ka_w = 1.1, 28.0
    add_round_box(
        ax,
        ka_x,
        r1_y,
        ka_w,
        r1_h,
        facecolor="#EFF6FF",
        edgecolor="#2563EB",
        linewidth=1.5,
        radius=0.7,
        zorder=2,
    )
    add_header_pill(
        ax,
        ka_x + 0.7,
        r1_y + r1_h - 3.25,
        ka_w - 1.4,
        2.55,
        "BƯỚC 1–2 & 5 · KHỐI A: THIẾT KẾ NGƯỢC & PILOT TÁCH RỜI",
        facecolor="#1D4ED8",
        fontsize=9.1,
    )
    add_subcard(
        ax,
        ka_x + 0.85,
        r1_y + 19.1,
        ka_w - 1.7,
        6.1,
        "Bước 1 (G0) · Miền thử, CQ & Ngữ nghĩa [V4-01, 14, 20]",
        [
            "• Miền chính: Vòng đời phần mềm/API/AI · 4 nhóm QG",
            "• valid_at=known_at=T [GT] · 4 tập rời [0] · CQ-01..06",
            "• SESOI = 0,05 RR/IQR_Dev (nếu MRR ≥ 0,60) [Dev]",
        ],
        edgecolor="#60A5FA",
        title_color="#1E3A8A",
        body_size=7.65,
        line_spacing=1.34,
    )
    add_subcard(
        ax,
        ka_x + 0.85,
        r1_y + 11.4,
        12.75,
        6.7,
        "G6a-X1 (Nhánh riêng) [GT]",
        [
            "• 63 tệp đã xác minh · Gold chờ khóa",
            "• Dev v3 PASS (10/10, 31/31)",
            "• GO: P≥0,85 · R≥0,60",
        ],
        facecolor="#FFFFFF",
        edgecolor="#3B82F6",
        title_color="#1E40AF",
        title_size=8.3,
        body_size=7.45,
        line_spacing=1.34,
    )
    add_subcard(
        ax,
        ka_x + 14.35,
        r1_y + 11.4,
        12.8,
        6.7,
        "Bước 2 · G6a-Mở [V4-01..04]",
        [
            "• Kiểm kê nguồn×kỳ & SP×mở/đóng",
            "• 24 nhóm (ontology · ≥4/tầng rời X1)",
            "• Tách riêng độ phủ trích/TG/QA",
        ],
        facecolor="#FFFFFF",
        edgecolor="#0284C7",
        title_color="#0369A1",
        title_size=8.5,
        body_size=7.45,
        line_spacing=1.34,
    )
    add_arrow(ax, (ka_x + 7.2, r1_y + 19.1), (ka_x + 7.2, r1_y + 18.15), color="#1D4ED8", linewidth=1.5, mutation_scale=9.5)
    add_arrow(ax, (ka_x + 20.7, r1_y + 19.1), (ka_x + 20.7, r1_y + 18.15), color="#0284C7", linewidth=1.5, mutation_scale=9.5)
    add_arrow(ax, (ka_x + 7.2, r1_y + 11.4), (ka_x + 7.2, r1_y + 10.45), color="#1D4ED8", linewidth=1.5, mutation_scale=9.5)
    add_arrow(ax, (ka_x + 20.7, r1_y + 11.4), (ka_x + 20.7, r1_y + 10.45), color="#0284C7", linewidth=1.5, mutation_scale=9.5)

    add_subcard(
        ax,
        ka_x + 0.85,
        r1_y + 0.85,
        ka_w - 1.7,
        9.55,
        "G1-Sim · Mô phỏng Công suất & Cổng Đầu tư [V4-13, 20]",
        [
            "• TransE vector hóa (đã kiểm tương đương) trên đồ thị đuôi dài",
            "• Suy ra k*, N_core, M, K, Q sao cho MDE₈₀ ≤ SESOI [Dev]",
            "• Đạt vùng khả thi → Nhánh A (Tin Việt) / +nguồn W1 [GT]",
            "• Ngoài vùng khả thi → Nhánh C (ICEWS/TGB 2.0/PAT/CLARK)",
        ],
        facecolor="#DBEAFE",
        edgecolor="#1D4ED8",
        title_color="#1E3A8A",
        body_size=7.7,
        line_spacing=1.38,
    )

    # --- KHỐI B (x = 30.8 .. 71.7, w = 40.9) ---
    kb_x, kb_w = 30.8, 40.9
    add_round_box(
        ax,
        kb_x,
        r1_y,
        kb_w,
        r1_h,
        facecolor="#F0FDFA",
        edgecolor="#0D9488",
        linewidth=1.5,
        radius=0.7,
        zorder=2,
    )
    add_header_pill(
        ax,
        kb_x + 0.7,
        r1_y + r1_h - 3.25,
        kb_w - 1.4,
        2.55,
        "BƯỚC 2–4 · KHỐI B: KIẾN TRÚC 6 TẦNG (25+2 BẢNG) & 3 TRỤC THỜI GIAN",
        facecolor="#0F766E",
        fontsize=9.1,
    )
    add_subcard(
        ax,
        kb_x + 0.85,
        r1_y + 18.8,
        19.2,
        6.4,
        "Tầng 1 · Nguồn & Thu thập (7 bảng · V4-01/02)",
        [
            "• source_registry, raw_inventory, raw_hash_audit,",
            "  retrievals, source_versions, prov_recovery_ledger",
            "• source_coverage_monthly (≥90% [Dev]), Parser v2",
        ],
        edgecolor="#5EEAD4",
        title_color="#115E59",
        title_size=8.45,
        body_size=7.45,
        line_spacing=1.28,
    )
    add_subcard(
        ax,
        kb_x + 20.85,
        r1_y + 18.8,
        19.2,
        6.4,
        "Tầng 2 · Cụm & Phân hoạch (8 bảng · V4-03)",
        [
            "• body_variants, memberships, clusters, lineage,",
            "  near_dup, missing/coverage_ledger, corpus_filtered",
            "• 4 split_partition rời story_group_id = 0 trùng [0]",
        ],
        edgecolor="#5EEAD4",
        title_color="#115E59",
        title_size=8.45,
        body_size=7.45,
        line_spacing=1.28,
    )
    add_subcard(
        ax,
        kb_x + 0.85,
        r1_y + 10.9,
        19.2,
        7.25,
        "Tầng 3 · Bằng chứng & Thực thể (5 bảng · V4-04..07)",
        [
            "• open_discovery_claims, entity_mentions,",
            "  entity_mapping_versions (≤T), extracted_claims, prov",
            "• Ontology v2.0: 0 nghịch đảo [0] · Gold v4 [Dev]",
            "• 100% span Unicode [0] · Linking ≥0,90 [Dev]",
        ],
        edgecolor="#14B8A6",
        title_color="#115E59",
        title_size=8.45,
        body_size=7.45,
        line_spacing=1.28,
    )
    add_subcard(
        ax,
        kb_x + 20.85,
        r1_y + 10.9,
        19.2,
        7.25,
        "Tầng 4 · FactVersion (2 bảng · G9–10 · V4-09/11)",
        [
            "• adjudication_decisions + fact_versions (khớp 1-1)",
            "• slot_id / episode_id · trạng thái UNKNOWN khi khuyết",
            "• Sửa snapshot.py:464 (đóng A0 khi A1 hết hạn) + R02",
            "• Schema v2.0: 0 lệch tên trường/PK/FK [0]",
        ],
        edgecolor="#14B8A6",
        title_color="#115E59",
        title_size=8.45,
        body_size=7.35,
        line_spacing=1.28,
    )

    # 3-Axis box
    add_round_box(
        ax,
        kb_x + 0.85,
        r1_y + 0.85,
        kb_w - 1.7,
        9.4,
        facecolor="#CCFBF1",
        edgecolor="#0F766E",
        linewidth=1.15,
        radius=0.45,
        zorder=3,
    )
    ax.text(
        kb_x + 1.65,
        r1_y + 9.25,
        "TÁCH BIỆT TUYỆT ĐỐI 3 TRỤC THỜI GIAN (INV-01..03 · V4-08 · [0] BẮT BUỘC = 0 VI PHẠM):",
        ha="left",
        va="center",
        fontsize=8.1,
        fontweight="bold",
        color="#134E4A",
        fontfamily=FONT_FAMILY,
        zorder=4,
    )
    axes_rows = [
        ("1. Hiệu lực thế giới:", "[valid_from, valid_to) + time_precision (chỉ khi bài nêu rõ; 0 sao chép giờ quan sát)", "#0F766E"),
        ("2. Quan sát công khai:", "evidence_observed_at ≤ T (thống nhất 1 căn cứ P/W) + accepted_into_kg_at ≤ T (lịch sử)", "#1D4ED8"),
        ("3. Kỹ thuật dự án:", "retrieved_at_real, ingested_at_real, adjudicated_at_real (0 dùng làm giờ bằng chứng)", "#B45309"),
    ]
    for idx, (ax_lbl, ax_desc, ax_col) in enumerate(axes_rows):
        ry = r1_y + 7.2 - idx * 2.25
        add_round_box(
            ax,
            kb_x + 1.6,
            ry - 0.78,
            9.5,
            1.56,
            facecolor=ax_col,
            edgecolor=ax_col,
            radius=0.28,
            zorder=4,
        )
        ax.text(
            kb_x + 6.35,
            ry,
            ax_lbl,
            ha="center",
            va="center",
            fontsize=7.55,
            fontweight="bold",
            color="#FFFFFF",
            fontfamily=FONT_FAMILY,
            zorder=5,
        )
        ax.text(
            kb_x + 11.6,
            ry,
            ax_desc,
            ha="left",
            va="center",
            fontsize=7.55,
            color="#0F172A",
            fontfamily=FONT_FAMILY,
            zorder=5,
        )

    # --- KHỐI C (x = 73.4 .. 98.9, w = 25.5) ---
    kc_x, kc_w = 73.4, 25.5
    add_round_box(
        ax,
        kc_x,
        r1_y,
        kc_w,
        r1_h,
        facecolor="#ECFDF5",
        edgecolor="#059669",
        linewidth=1.5,
        radius=0.7,
        zorder=2,
    )
    add_header_pill(
        ax,
        kc_x + 0.7,
        r1_y + r1_h - 3.25,
        kc_w - 1.4,
        2.55,
        "BƯỚC 4–5 · KHỐI C: SNAPSHOT & G12",
        facecolor="#047857",
        fontsize=9.1,
    )
    add_subcard(
        ax,
        kc_x + 0.85,
        r1_y + 15.0,
        kc_w - 1.7,
        10.2,
        "Tầng 5 · Snapshot tại T (3 bảng · V4-10/11)",
        [
            "• snapshot_edges, edge_support, exclusions",
            "• Replay: valid_from≤T → supersedes → valid_to",
            "• Test đóng A0, UNKNOWN, nhánh xung đột, cha as-of",
            "• 8–12 mốc [GT], 0 cắt nhóm · 0 lệch parity [0]",
            "• Gate A / G1 / G2 M1 PASS trước bàn giao M2",
        ],
        edgecolor="#34D399",
        title_color="#065F46",
        title_size=8.5,
        body_size=7.35,
        line_spacing=1.32,
    )
    add_arrow(ax, (kc_x + kc_w / 2, r1_y + 15.0), (kc_x + kc_w / 2, r1_y + 14.05), color="#059669", linewidth=1.7, mutation_scale=10.5)

    add_subcard(
        ax,
        kc_x + 0.85,
        r1_y + 0.85,
        kc_w - 1.7,
        13.15,
        "G12 · CỔNG CẤU TRÚC (V4-12, V4-13 · Mù kết quả)",
        [
            "• Δ+, Δ-, swap, A→B→A & 5 loại cạnh rời [CD]",
            "• Đổi lân cận theo loại/hướng · p_endpoint/p_fact",
            "• A1b Quần thể lõi (≥ k*): ≥ N_core [Dev]",
            "• A3 Anchor lõi đổi lân cận: ≥ M / bước [Dev]",
            "• A5 Anchor/bucket: ≥51 · A7 LCC ≥50% [Dev]",
            "• A8 ≥50 triple/qh [Dev] · 0 nghịch đảo [0]",
            "→ TRƯỢT G12: H1=NOT_TESTABLE → Nhánh C",
        ],
        facecolor="#D1FAE5",
        edgecolor="#059669",
        title_color="#064E3B",
        title_size=8.5,
        body_size=7.35,
        line_spacing=1.34,
    )

    add_arrow(ax, (ka_x + ka_w + 0.12, r1_y + r1_h * 0.56), (kb_x - 0.12, r1_y + r1_h * 0.56), color="#1D4ED8", linewidth=2.1)
    add_arrow(ax, (kb_x + kb_w + 0.12, r1_y + r1_h * 0.56), (kc_x - 0.12, r1_y + r1_h * 0.56), color="#0F766E", linewidth=2.1)

    # ------------------------------------------------------------------
    # 4. 22-CRITERIA ACCEPTANCE LAYER BAND (y = 46.5 .. 56.2)
    # ------------------------------------------------------------------
    c_y, c_h = 46.5, 9.7
    add_round_box(
        ax,
        1.1,
        c_y,
        97.8,
        c_h,
        facecolor="#F8FAFC",
        edgecolor="#475569",
        linewidth=1.4,
        radius=0.65,
        zorder=2,
    )
    add_header_pill(
        ax,
        1.8,
        c_y + c_h - 2.6,
        96.4,
        2.05,
        "LỚP 22 TIÊU CHUẨN NGHIỆM THU (reports/Chuẩn dữ liệu nghiên cứu v4.md · V4-01..V4-22): TÁCH BẠCH BẮT BUỘC = 0 VS XÁC LẬP TRÊN DEV",
        facecolor="#1E293B",
        fontsize=8.85,
        radius=0.35,
    )
    crit_cols = [
        (
            "[0] BẮT BUỘC = 0 (Bất biến & Hợp đồng cứng — 0 vi phạm)",
            [
                "• V4-02/03/06: Raw bất biến, 0 trùng nhóm giữa các tập, 100% span & phiên bản",
                "• V4-08/09/10: 0 giờ crawl, 0 chứng cứ/mapping > T, 0 cắt nhóm timestamp",
                "• V4-11/14/15/21–22: 0 lệch Schema/Parity, q_id bất biến, 0 đường tắt, W7 sạch",
            ],
            "#FEF2F2",
            "#DC2626",
            "#991B1B",
        ),
        (
            "[GT] GIAO THỨC HIỆN HÀNH (Khóa trong protocol_v1 / AGENTS / X1)",
            [
                "• V4-01/10: Nguồn công khai no-API (W1), 8–12 snapshot (đích 10)",
                "• V4-16: H1 lặp non-OOV; H2 Seen-at-T1 (chính) & OOV (phụ); H3a exact-B",
                "• V4-18/19/20: TransE-L2 seeds 13/37/101, NC1 ≤0,10 (N1), TWFE + Webb WCB 9.999",
            ],
            "#EFF6FF",
            "#2563EB",
            "#1E40AF",
        ),
        (
            "[Dev] XÁC LẬP TRÊN DEV / DỰ THẢO (Chốt sau kiểm kê, 24 nhóm mở & Dev slice)",
            [
                "• V4-01/04–07: Độ phủ HT, cỡ Gold v4, P/R/F1, linking ≥0,90, ≥95% TZ [Dev]",
                "• V4-12–15/17: N_core, k*, M, LCC≥50%, 51 anchor, ≥50 triple/qh, trần & cụm",
                "• V4-18–20: Kiểm margin, z_r (RV-16), IQR_Dev>0, SESOI 0,05 RR/IQR, MDE₈₀≤SESOI",
            ],
            "#FFFBEB",
            "#D97706",
            "#92400E",
        ),
    ]
    cc_w = 31.65
    for idx, (ctitle, clines, cbg, cedge, ctc) in enumerate(crit_cols):
        cx = 1.8 + idx * (cc_w + 0.72)
        add_subcard(
            ax,
            cx,
            c_y + 0.55,
            cc_w,
            6.15,
            ctitle,
            clines,
            facecolor=cbg,
            edgecolor=cedge,
            title_color=ctc,
            title_size=8.1,
            body_size=7.25,
            line_spacing=1.28,
            radius=0.35,
            zorder=3,
        )

    # Arrows across Row 1 -> Criteria Band -> Row 2
    add_arrow(ax, (86.1, r1_y), (86.1, c_y + c_h + 0.05), color="#047857", linewidth=2.0, mutation_scale=11)
    add_arrow(ax, (24.5, c_y), (24.5, 45.65), color="#6D28D9", linewidth=2.0, mutation_scale=11)

    # ------------------------------------------------------------------
    # 5. ROW 2: KHỐI D & KHỐI E (y = 19.6 .. 45.6)
    # ------------------------------------------------------------------
    r2_y, r2_h = 19.6, 26.0

    # --- KHỐI D (x = 1.1 .. 48.2, w = 47.1) ---
    kd_x, kd_w = 1.1, 47.1
    add_round_box(
        ax,
        kd_x,
        r2_y,
        kd_w,
        r2_h,
        facecolor="#F5F3FF",
        edgecolor="#7C3AED",
        linewidth=1.5,
        radius=0.7,
        zorder=2,
    )
    add_header_pill(
        ax,
        kd_x + 0.7,
        r2_y + r2_h - 3.15,
        kd_w - 1.4,
        2.45,
        "BƯỚC 7 · KHỐI D: KGE, CĂN CHỈNH & HIỆU CHUẨN DRIFT (G13–G16 · V4-18, V4-19, V4-20)",
        facecolor="#6D28D9",
        fontsize=9.1,
    )
    add_subcard(
        ax,
        kd_x + 0.85,
        r2_y + 11.7,
        22.25,
        10.4,
        "G13–G14 · Backbone & Căn chỉnh [V4-18]",
        [
            "• TransE-L2, seed 13/37/101 [GT] · Kiểm margin [Dev]",
            "• Ghi passes/updates/neg · Chọn E* Dev (mù H1)",
            "• Cross-fit Procrustes 5-fold (n_fit ≥ d+1)",
            "• Tách RNG eval/train · Affine đã khóa (log #8) vs runtime",
            "• Chẩn đoán G3: rank≥0,9 · gap≤0,65 · ortho ≤1e-5 (log #9)",
        ],
        edgecolor="#A78BFA",
        title_color="#4C1D95",
        title_size=8.6,
        body_size=7.45,
        line_spacing=1.38,
    )
    add_subcard(
        ax,
        kd_x + 24.0,
        r2_y + 11.7,
        22.25,
        10.4,
        "G15 · Null & Thước đo (R24, RV-16) [V4-18]",
        [
            "• Null 3-vs-3 + chia bucket chi tiết trong deg≥3",
            "  (chặn âm giả -0,137 cho super-hub trong QA)",
            "• Leave-Target-Out (≥50 tham chiếu/bucket) [Dev]",
            "• Giữ SED⁺ + nâng z_r có dấu (amendment mở)",
            "• Bắt buộc kiểm IQR_Dev(D)>0 & sd(D|FE)>0 [Dev]",
            "• Độ vững không căn chỉnh: k-NN, cos bậc 2 [CD]",
        ],
        edgecolor="#A78BFA",
        title_color="#4C1D95",
        title_size=8.6,
        body_size=7.55,
        line_spacing=1.31,
    )
    add_subcard(
        ax,
        kd_x + 0.85,
        r2_y + 0.85,
        kd_w - 1.7,
        10.2,
        "G16 · Đối chứng Đa tầng & Mô phỏng Công suất [V4-19, V4-20]",
        [
            "• Âm: NC1 (cùng snapshot khác seed, FPR ≤0,10 mọi E [GT]) + NC2 (bootstrap story_group_id)",
            "• Dương: PC1 (+25/+50/+100% cạnh theo phân phối thật) + PC_state_swap (thay khóa) + PC2–3",
            "• Gây nhiễu: DC1–3 ≤ FPR nền · Tách tỷ lệ gọi nhóm untouched với FPR trên graph bất biến",
            "• Mô phỏng rank rời rạc: kiểm Type-I, độ phủ CI, quy đổi MDE_IQR = MDE_raw×IQR_Dev ≤ SESOI",
            "→ Trượt kiểm chuẩn / công suất ở bất kỳ mức E đã đăng ký nào → H1 = NOT_TESTABLE",
        ],
        facecolor="#EDE9FE",
        edgecolor="#7C3AED",
        title_color="#4C1D95",
        title_size=8.6,
        body_size=7.45,
        line_spacing=1.34,
    )

    # --- KHỐI E (x = 50.2 .. 98.9, w = 48.7) ---
    ke_x, ke_w = 50.2, 48.7
    add_round_box(
        ax,
        ke_x,
        r2_y,
        ke_w,
        r2_h,
        facecolor="#FFF1F2",
        edgecolor="#E11D48",
        linewidth=1.5,
        radius=0.7,
        zorder=2,
    )
    add_header_pill(
        ax,
        ke_x + 0.7,
        r2_y + r2_h - 3.15,
        ke_w - 1.4,
        2.45,
        "BƯỚC 6 & 8 · KHỐI E: PANEL QA BẤT BIẾN, H1–H3a & KHÓA W7/W8 (G17–G19 · V4-14..17, 20–22)",
        facecolor="#BE123C",
        fontsize=8.95,
    )
    add_subcard(
        ax,
        ke_x + 0.85,
        r2_y + 11.7,
        23.1,
        10.4,
        "Bước 6 (G17) · Tầng 6 QA Bất biến [V4-14, 15]",
        [
            "• qa_panel_snapshots + qa_panel_transitions",
            "• q_id bất biến (SDK→dịch vụ→mặc định tại T) [0]",
            "• Tạo gold_set_at_T & proof_edge_ids tại từng T [0]",
            "• Tách cohort ổn định vs CHALLENGE · G_eff=1/ΣL_g²",
            "• Lọc 4 đường tắt · Template 2/3-hop (0 fallback) [0]",
            "• Trần: head≤3 · đáp án≤5% · sai nghĩa≤10% [Dev]",
        ],
        edgecolor="#FDA4AF",
        title_color="#881337",
        title_size=8.55,
        body_size=7.4,
        line_spacing=1.31,
    )
    add_subcard(
        ax,
        ke_x + 24.75,
        r2_y + 11.7,
        23.1,
        10.4,
        "Đa nhánh & Staleness [V4-16, 17]",
        [
            "• Arm A (T01) vs Arm B (T_t) vs Arm C (exact-B H3a)",
            "• H2: Seen-at-T1 (chính) & Open-World (phụ) [GT]",
            "• Top-1 Staleness Rate + cơ hội xếp nhầm đáp án cũ",
            "• Khóa luật nối support & so các E trên giao hàng [Dev]",
            "• Lưu mã OOV / no_active / missing_support [0]",
        ],
        edgecolor="#FDA4AF",
        title_color="#881337",
        title_size=8.55,
        body_size=7.4,
        line_spacing=1.38,
    )
    add_subcard(
        ax,
        ke_x + 0.85,
        r2_y + 0.85,
        ke_w - 1.7,
        10.2,
        "Bước 8 (G18–G19) · Ước lượng H1, Báo cáo 3 Trạng thái & Freeze W7 → W8 [V4-20..22]",
        [
            "• TWFE: RR_B(q,t) = β·D(q,t) + α_q + γ_t + ε | Suy luận: Webb WCB (9.999 lần) [GT] · Báo β_raw & β_IQR",
            "• Độ vững: falsification_pseudo, RV-06, LOTO, stable-subset, hop, E-robust (cả 3 mức E)",
            "• Phân biệt kết luận: NOT_TESTABLE | Chưa kết luận (CI chứa 0 & SESOI) | Có thể diễn giải (liên hệ ĐK)",
            "• Freeze W7 (verify_w7.py --ci, cây git sạch, manifest, Datasheet/PII, kiểm độc lập) → Mở W8",
        ],
        facecolor="#FFE4E6",
        edgecolor="#E11D48",
        title_color="#881337",
        title_size=8.55,
        body_size=7.45,
        line_spacing=1.42,
    )

    add_arrow(ax, (kd_x + kd_w + 0.12, r2_y + r2_h * 0.50), (ke_x - 0.12, r2_y + r2_h * 0.50), color="#6D28D9", linewidth=2.1)

    # ------------------------------------------------------------------
    # 6. ROW 3: TRACEABILITY L01-L28 -> V4-01..22 -> GATES (y = 2.2 .. 18.6)
    # ------------------------------------------------------------------
    f_y, f_h = 2.2, 16.4
    add_round_box(
        ax,
        1.1,
        f_y,
        97.8,
        f_h,
        facecolor="#F1F5F9",
        edgecolor="#64748B",
        linewidth=1.3,
        radius=0.65,
        zorder=2,
    )
    add_header_pill(
        ax,
        1.8,
        f_y + f_h - 2.75,
        96.4,
        2.15,
        "BẢN ĐỒ TRUY VẾT & ĐÓNG TOÀN BỘ KHUYẾT ĐIỂM: LỖI v3 (L01–L28) → TIÊU CHUẨN (V4-01..V4-22) → BƯỚC / CỔNG KHUNG v4",
        facecolor="#334155",
        fontsize=8.95,
        radius=0.35,
    )

    fix_cards = [
        ("1. Parser & Độ phủ (L01–04, L28 → V4-01..03)", "v3: Teaser Tuổi Trẻ (45–85B), mất 883 bài.", "v4 Bước 2 (G3–G5): Parser v2, bảng nguồn/SP×kỳ."),
        ("2. Trích & 4 Tỷ lệ đo (L05–08 → V4-02, 05–06)", "v3: 41% bài 0 claim, 3% đầu, 15/1803 span khớp.", "v4 Bước 2–3 (G6a/b, G7): 4 tỷ lệ đo tách, exact span."),
        ("3. Miền thử & Ontology (L25–26 → V4-04, 06, 09)", "v3: 3/10 nhãn = 70%, gộp phát triển/phát hành.", "v4 Bước 1–3: Vòng đời PM/API/AI, 4 nhóm QG, 24 nhóm."),
        ("4. Thực thể As-Of (L09–11, F4 → V4-05, 07)", "v3: ≥31 alias, 'ông' bậc 17, chưa đo linking.", "v4 Bước 3–4 (G8): entity_map_v2 ≤T, NIL, linking ≥0,90."),
        ("5. Trạng thái & snapshot.py (L12–14, L27 → V4-08..10)", "v3: 923 giờ crawl, 0 cạnh mất, lỗi đóng khoảng A0.", "v4 Bước 4 (G9–11): slot/episode, UNKNOWN, sửa :464."),
        ("6. Cấu trúc & Cân bằng (L15–17, L24 → V4-12–13)", "v3: Bậc TB 1,71, ≥58% đầu mới, LCC 35%.", "v4 Bước 1, 5 (G1-Sim, G12): Δ±/swap, 5 loại rời, Nhánh C."),
        ("7. KGE, Ngân sách & Null (F6–7, R24 → V4-18..20)", "v3: Margin 2,0, IQR(d_sed)=0, β đổi dấu theo E.", "v4 Bước 7 (G13–G16): passes/updates, vùng E*, 3-vs-3, z_r."),
        ("8. QA, Cụm & Schema (L18–23 → V4-11, 14–17, 21–22)", "v3: 9/17+17/17 fail, 7 cụm lệch, q_id dính Gold.", "v4 Bước 4, 6, 8 (G10, G17–19): 25+2 bảng, G_eff, W7."),
    ]
    cw = 23.4
    ch = 5.95
    for idx, (ftitle, fold, fnew) in enumerate(fix_cards):
        row_i = idx // 4
        col_i = idx % 4
        cx = 1.8 + col_i * (cw + 0.9)
        cy = f_y + 0.75 + (1 - row_i) * (ch + 0.65)
        add_round_box(
            ax,
            cx,
            cy,
            cw,
            ch,
            facecolor="#FFFFFF",
            edgecolor="#94A3B8",
            linewidth=0.95,
            radius=0.35,
            zorder=3,
        )
        ax.text(
            cx + 0.55,
            cy + ch - 0.55,
            ftitle,
            ha="left",
            va="top",
            fontsize=7.65,
            fontweight="bold",
            color="#0F2942",
            fontfamily=FONT_FAMILY,
            zorder=4,
        )
        ax.text(
            cx + 0.55,
            cy + ch - 2.25,
            fold,
            ha="left",
            va="top",
            fontsize=7.25,
            color="#B91C1C",
            fontfamily=FONT_FAMILY,
            zorder=4,
        )
        ax.text(
            cx + 0.55,
            cy + ch - 3.9,
            fnew,
            ha="left",
            va="top",
            fontsize=7.25,
            fontweight="semibold",
            color="#047857",
            fontfamily=FONT_FAMILY,
            zorder=4,
        )

    # Footer
    ax.text(
        1.1,
        1.05,
        "Nguồn: docs/EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v4.md, reports/Chuẩn dữ liệu nghiên cứu v4.md & reports/Thiết kế v4 theo trạng thái.md · Tuân thủ protocol_v1.yaml & AGENTS.md",
        ha="left",
        va="center",
        fontsize=7.6,
        color="#475569",
        fontfamily=FONT_FAMILY,
    )
    ax.text(
        98.9,
        1.05,
        "Phiên bản hợp nhất v4.4 · Ngày lập: 23/11/2026",
        ha="right",
        va="center",
        fontsize=7.8,
        color="#475569",
        fontfamily=FONT_FAMILY,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200)
    return fig


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    build_diagram(args.output)
    print(f"Saved diagram to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
