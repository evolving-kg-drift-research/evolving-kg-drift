"""Generate an 8K UHD PNG (7680x4320) and scalable vector SVG visualizing the v4 data scope, sizing, 7-step roadmap, and timeline.

Outputs:
    reports/figures/v4_data_roadmap_8k.svg
    reports/figures/v4_data_roadmap_8k.png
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
SVG_OUTPUT = ROOT / "reports/figures/v4_data_roadmap_8k.svg"
PNG_OUTPUT = ROOT / "reports/figures/v4_data_roadmap_8k.png"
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
    linewidth: float = 1.6,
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


def add_header_bar(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    *,
    facecolor: str,
    textcolor: str = "#FFFFFF",
    fontsize: float = 13.0,
    radius: float = 0.55,
    zorder: int = 4,
    ha: str = "left",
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
    tx = x + 1.0 if ha == "left" else x + w / 2.0
    ax.text(
        tx,
        y + h / 2.0,
        title,
        ha=ha,
        va="center",
        fontsize=fontsize,
        fontweight="bold",
        color=textcolor,
        fontfamily=FONT_FAMILY,
        zorder=zorder + 1,
    )


def add_pill(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    label: str,
    *,
    facecolor: str,
    edgecolor: str,
    textcolor: str,
    fontsize: float = 9.5,
    zorder: int = 6,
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
        radius=0.45,
        zorder=zorder,
    )
    ax.text(
        x + w / 2.0,
        y + h / 2.0,
        label,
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
    rad: float = 0.0,
    linestyle: str = "-",
    zorder: int = 7,
) -> None:
    arrow = FancyArrowPatch(
        start,
        end,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>,head_length=8.0,head_width=4.8",
        color=color,
        linewidth=linewidth,
        linestyle=linestyle,
        zorder=zorder,
    )
    ax.add_patch(arrow)


def add_lines(
    ax: Axes,
    x: float,
    y_top: float,
    lines: list[tuple[str, str, bool]],
    *,
    fontsize: float = 10.0,
    step: float = 1.25,
    zorder: int = 5,
) -> None:
    """Render styled text lines: list of (text, color, is_bold)."""
    y = y_top
    for text, color, is_bold in lines:
        ax.text(
            x,
            y,
            text,
            ha="left",
            va="top",
            fontsize=fontsize,
            fontweight="bold" if is_bold else "normal",
            color=color,
            fontfamily=FONT_FAMILY,
            zorder=zorder,
        )
        y -= step


def add_card(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    lines: list[tuple[str, str, bool]],
    *,
    facecolor: str = "#FFFFFF",
    edgecolor: str = "#CBD5E1",
    title_color: str = "#0F172A",
    title_size: float = 11.2,
    body_size: float = 9.8,
    step: float = 1.22,
    radius: float = 0.55,
    zorder: int = 4,
) -> None:
    add_round_box(
        ax,
        x,
        y,
        w,
        h,
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=1.3,
        radius=radius,
        zorder=zorder,
    )
    ax.text(
        x + 0.9,
        y + h - 0.6,
        title,
        ha="left",
        va="top",
        fontsize=title_size,
        fontweight="bold",
        color=title_color,
        fontfamily=FONT_FAMILY,
        zorder=zorder + 1,
    )
    add_lines(
        ax,
        x + 0.9,
        y + h - 1.95,
        lines,
        fontsize=body_size,
        step=step,
        zorder=zorder + 1,
    )


def add_step_card(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    badge: str,
    title: str,
    duration: str,
    accent: str,
    soft_bg: str,
    gate_bg: str,
    gate_border: str,
    gate_text: str,
    body_lines: list[tuple[str, str, bool]],
) -> None:
    add_round_box(
        ax,
        x,
        y,
        w,
        h,
        facecolor="#FFFFFF",
        edgecolor=accent,
        linewidth=1.6,
        radius=0.65,
        zorder=3,
    )
    # Top strip
    add_round_box(
        ax,
        x + 0.45,
        y + h - 2.65,
        w - 0.9,
        2.2,
        facecolor=soft_bg,
        edgecolor=accent,
        linewidth=0.8,
        radius=0.45,
        zorder=4,
    )
    add_pill(
        ax,
        x + 0.75,
        y + h - 2.35,
        5.8,
        1.6,
        badge,
        facecolor=accent,
        edgecolor=accent,
        textcolor="#FFFFFF",
        fontsize=9.6,
        zorder=5,
    )
    ax.text(
        x + 7.1,
        y + h - 1.55,
        title,
        ha="left",
        va="center",
        fontsize=11.0,
        fontweight="bold",
        color="#0F172A",
        fontfamily=FONT_FAMILY,
        zorder=5,
    )
    add_pill(
        ax,
        x + w - 7.8,
        y + h - 2.35,
        7.05,
        1.6,
        duration,
        facecolor="#FFFFFF",
        edgecolor=accent,
        textcolor=accent,
        fontsize=9.0,
        zorder=5,
    )
    add_lines(
        ax,
        x + 0.85,
        y + h - 3.3,
        body_lines,
        fontsize=9.4,
        step=1.22,
        zorder=5,
    )
    # Bottom stop-gate bar
    add_round_box(
        ax,
        x + 0.55,
        y + 0.5,
        w - 1.1,
        2.35,
        facecolor=gate_bg,
        edgecolor=gate_border,
        linewidth=1.1,
        radius=0.4,
        zorder=4,
    )
    ax.text(
        x + 0.95,
        y + 1.68,
        gate_text,
        ha="left",
        va="center",
        fontsize=9.1,
        fontweight="bold",
        color="#7C2D12" if gate_border == "#EA580C" else "#1E293B",
        fontfamily=FONT_FAMILY,
        zorder=5,
    )


def build_figure() -> Figure:
    matplotlib.rcParams["svg.fonttype"] = "none"
    matplotlib.rcParams["font.family"] = FONT_FAMILY

    # 38.4 x 21.6 inches at 200 DPI = exact 7680 x 4320 px (8K UHD 16:9)
    fig = Figure(figsize=(38.4, 21.6), dpi=200, facecolor="#F1F5F9")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0.0, 160.0)
    ax.set_ylim(0.0, 90.0)
    ax.axis("off")

    # =========================================================================
    # 0. HEADER BANNER (y = 82.6 .. 89.2)
    # =========================================================================
    add_round_box(
        ax,
        1.0,
        82.6,
        158.0,
        6.6,
        facecolor="#0F172A",
        edgecolor="#0F172A",
        linewidth=0.0,
        radius=0.9,
        zorder=2,
    )
    ax.text(
        2.6,
        87.25,
        "LỘ TRÌNH XÂY DỰNG BỘ DỮ LIỆU NGHIÊN CỨU v4 · PHẠM VI · QUY MÔ 5 TẦNG · 7 BƯỚC & TIẾN ĐỘ",
        ha="left",
        va="center",
        fontsize=20.5,
        fontweight="bold",
        color="#F8FAFC",
        fontfamily=FONT_FAMILY,
        zorder=3,
    )
    ax.text(
        2.6,
        84.35,
        "Câu hỏi nghiên cứu: Trên các câu hỏi đa bước được lặp qua thời gian và có đủ thực thể hỗ trợ, độ dịch chuyển biểu diễn đã hiệu chuẩn theo nhiễu tái huấn luyện liên hệ như thế nào với thứ hạng đáp án đúng (RR_B) tại mốc đích?",
        ha="left",
        va="center",
        fontsize=11.0,
        color="#CBD5E1",
        fontfamily=FONT_FAMILY,
        zorder=3,
    )
    # Top-right legend pills
    legend_pills = [
        ("[0] Bắt buộc = 0", "#7F1D1D", "#F87171", "#FEE2E2", 11.2),
        ("[GT] Giao thức", "#1E3A8A", "#60A5FA", "#DBEAFE", 10.6),
        ("[Dev] Xác lập trên Dev", "#78350F", "#FBBF24", "#FEF3C7", 13.6),
        ("[ĐÃ CÓ] Kiểm kê Dev v4", "#064E3B", "#34D399", "#D1FAE5", 14.4),
    ]
    px = 107.2
    for label, bg, border, fg, pw in legend_pills:
        add_pill(
            ax,
            px,
            86.1,
            pw,
            2.1,
            label,
            facecolor=bg,
            edgecolor=border,
            textcolor=fg,
            fontsize=9.3,
            zorder=4,
        )
        px += pw + 0.65

    # =========================================================================
    # 1. ROW 1: PHẦN 1 (PHẠM VI) + PHẦN 2 (QUY MÔ 5 TẦNG) (y = 57.4 .. 81.6)
    # =========================================================================
    r1_y, r1_h = 57.4, 24.2

    # --- PHẦN 1: PHẠM VI (x = 1.0 .. 54.8, w = 53.8) ---
    p1_x, p1_w = 1.0, 53.8
    add_round_box(
        ax,
        p1_x,
        r1_y,
        p1_w,
        r1_h,
        facecolor="#EEF2FF",
        edgecolor="#4F46E5",
        linewidth=1.8,
        radius=0.8,
        zorder=2,
    )
    add_header_bar(
        ax,
        p1_x + 0.7,
        r1_y + r1_h - 3.0,
        p1_w - 1.4,
        2.3,
        "PHẦN 1 · PHẠM VI DỮ LIỆU NGHIÊN CỨU v4 & PHÂN HOẠCH CHỐNG RÒ RỈ",
        facecolor="#3730A3",
        fontsize=11.6,
    )

    add_card(
        ax,
        p1_x + 0.8,
        r1_y + 12.95,
        p1_w - 1.6,
        7.75,
        "1.1 Nguồn chính, Cửa sổ lịch & Ngữ nghĩa thời gian",
        [
            ("• Nguồn chính (config/sources.yaml): vnexpress_sohoa + tuoitre_congnghe (parser v2) · Tiếng Việt.", "#0F172A", False),
            ("• Cửa sổ lịch chung: 2025-03-01 → 2026-08-31 (18 tháng = 3 cửa sổ 6 tháng: CW1 · CW2 · CW3).", "#0F172A", False),
            ("• Mở rộng có điều kiện: Chỉ mở Gate W1 (tài liệu chính chủ, no-API) hoặc Nhánh C nếu sau 24 nhóm mở thiếu đóng.", "#1E40AF", True),
            ("• Ngữ nghĩa: Bitemporal valid_at = known_at = T · Tách 3 trục (hiệu lực · quan sát/chấp nhận · kỹ thuật) [0].", "#0F172A", False),
            ("• Đơn vị lấy mẫu: story_group_id (gộp bản sửa/đăng lại/cùng sự kiện); đại diện có evidence_observed_at sớm nhất.", "#0F172A", False),
        ],
        edgecolor="#818CF8",
        title_color="#312E81",
        body_size=9.05,
        step=1.10,
    )

    add_card(
        ax,
        p1_x + 0.8,
        r1_y + 6.1,
        25.8,
        6.4,
        "1.2 Miền & 4 nhóm quan hệ ứng viên",
        [
            ("• Chính: Vòng đời phần mềm/API/AI + lãnh đạo + thương vụ.", "#0F172A", False),
            ("• (1) Bối cảnh: version_of, sdk_for · (2) Đồng thời: supports/serves.", "#0F172A", False),
            ("• (3) Đơn trị theo phạm vi (slot_id/episode_id): default, is_CEO_of", "#0F172A", False),
            ("  (hướng person → org, hỗ trợ đồng-CEO & trạng thái UNKNOWN).", "#334155", False),
            ("• (4) Sự kiện/thông báo: tách announced / expected / effective.", "#0F172A", False),
        ],
        edgecolor="#818CF8",
        title_color="#312E81",
        body_size=8.75,
        step=0.88,
    )

    add_card(
        ax,
        p1_x + 27.2,
        r1_y + 6.1,
        25.8,
        6.4,
        "1.3 Bốn phân hoạch rời story_group_id [0]",
        [
            ("• [1] X1_PILOT: 10 Dev + 50 Gold (60 bài / 63 blobs) — nhánh riêng.", "#0F172A", False),
            ("• [2] V4_OPEN_DISCOVERY: 24 nhóm xác suất + 6–10 ca CHALLENGE.", "#0F172A", False),
            ("• [3] V4_DEV_AND_G6B: 3 snapshot Dev, Gold v4, chọn E*, IQR_Dev.", "#0F172A", False),
            ("• [4] W8_LOCKED_TEST: Khóa kín tuyệt đối trước khi W7 PASS.", "#991B1B", True),
            ("• Quy tắc: Mỗi q_id giữ trọn lịch sử lặp trong đúng phân hoạch.", "#334155", False),
        ],
        edgecolor="#818CF8",
        title_color="#312E81",
        body_size=8.75,
        step=0.88,
    )

    # Bottom prohibition bar in P1
    add_round_box(
        ax,
        p1_x + 0.8,
        r1_y + 0.65,
        p1_w - 1.6,
        5.0,
        facecolor="#FEF2F2",
        edgecolor="#DC2626",
        linewidth=1.2,
        radius=0.5,
        zorder=4,
    )
    ax.text(
        p1_x + 1.6,
        r1_y + 5.05,
        "NGOÀI PHẠM VI & RÀNG BUỘC BẤT BIẾN (AGENTS.md · INV-01..06)",
        ha="left",
        va="top",
        fontsize=9.5,
        fontweight="bold",
        color="#991B1B",
        fontfamily=FONT_FAMILY,
        zorder=5,
    )
    add_lines(
        ax,
        p1_x + 1.6,
        r1_y + 3.75,
        [
            ("• CẤM chạy lại Stage 4.3 (108 blocks đã khóa) · CẤM dùng API bên thứ ba cho dữ liệu nghiên cứu (AGENTS §9).", "#7F1D1D", False),
            ("• CẤM dùng retrieved_at_real làm giờ bằng chứng · CẤM dùng drift/RR/MRR/H1 chọn mẫu, cutoff, anchor, bucket, E (INV-06).", "#7F1D1D", False),
            ("• Nếu H1 vẫn NOT_TESTABLE → Đóng góp chính: Bộ dữ liệu + Benchmark QA tái lập + Chẩn đoán giới hạn đo lường.", "#0F172A", True),
        ],
        fontsize=8.7,
        step=1.02,
    )

    # --- PHẦN 2: QUY MÔ 5 TẦNG TÍNH NGƯỢC (x = 55.9 .. 159.0, w = 103.1) ---
    p2_x, p2_w = 55.9, 103.1
    add_round_box(
        ax,
        p2_x,
        r1_y,
        p2_w,
        r1_h,
        facecolor="#F0FDFA",
        edgecolor="#0D9488",
        linewidth=1.8,
        radius=0.8,
        zorder=2,
    )
    add_header_bar(
        ax,
        p2_x + 0.7,
        r1_y + r1_h - 3.0,
        p2_w - 1.4,
        2.3,
        "PHẦN 2 · QUY MÔ BỘ DỮ LIỆU CẦN DÙNG (5 TẦNG — TÍNH NGƯỢC TỪ CÔNG SUẤT H1 XUỐNG KHO THÔ)",
        facecolor="#0F766E",
        fontsize=11.6,
    )

    tier_specs = [
        (
            "TẦNG 1 · KHO THÔ [ĐÃ CÓ]",
            "#047857",
            "#ECFDF5",
            [
                ("Raw Stage 4.4: 5.168 blobs", "#065F46", True),
                ("• TT: 1.529 · VNE: 3.639", "#0F172A", False),
                ("• 100% khớp SHA-256 trên đĩa", "#0F172A", False),
                ("Đọc thân & qua sàng (v2):", "#065F46", True),
                ("• 2.692 blobs → 2.588 cụm v2", "#0F172A", False),
                ("• Ngoài X1: 2.530 cụm v2", "#047857", True),
                ("  TT: 278 / 308 / 285 (CW1–3)", "#334155", False),
                ("  VNE: 558 / 556 / 545", "#334155", False),
                ("→ story_group_id ≤ 2.530", "#B45309", True),
                ("  được đo chính xác ở Bước 1.", "#334155", False),
            ],
        ),
        (
            "TẦNG 2 · NHÃN NGƯỜI (3 TẬP)",
            "#0369A1",
            "#F0F9FF",
            [
                ("1) X1 (Nhánh riêng) [Đã khóa]", "#075985", True),
                ("• 10 Dev + 50 Gold (63 blobs)", "#0F172A", False),
                ("• Chấm extractor trên 10 nhãn", "#334155", False),
                ("2) Pilot mở v4 [Brief v4]", "#075985", True),
                ("• 24 nhóm (2×3×4, DISCOVERY)", "#0F172A", False),
                ("• + 6–10 ca khó (CHALLENGE)", "#0F172A", False),
                ("• Đo độ phủ ontology (HT)", "#334155", False),
                ("3) Gold v4 (G6b) [Dev]", "#B45309", True),
                ("• Cỡ mẫu tính theo CI mục tiêu", "#0F172A", False),
                ("  sau B2 (dự kiến ~50–80 nhóm)", "#334155", False),
            ],
        ),
        (
            "TẦNG 3 · SNAPSHOT & LÕI KG",
            "#4338CA",
            "#EEF2FF",
            [
                ("Chuỗi thời gian [GT]", "#3730A3", True),
                ("• 8–12 mốc (đích 10) → 9 kỳ", "#0F172A", False),
                ("• 0 cắt nhóm · 0 lệch parity [0]", "#991B1B", True),
                ("Khắc phục 0 cạnh rời v3.3:", "#3730A3", True),
                ("• v3.1: 0/1.803 có valid_to", "#334155", False),
                ("• v4: bắt buộc Δ- & state_swap", "#0F172A", False),
                ("  + đổi lân cận giữ nguyên bậc", "#334155", False),
                ("Ngưỡng lõi ứng viên [Dev]:", "#B45309", True),
                ("• ≥51 neo/bucket · LCC ≥50%", "#0F172A", False),
                ("• ≥50 triple/qh (khóa qua G1)", "#334155", False),
            ],
        ),
        (
            "TẦNG 4 · PANEL QA & CỠ MẪU",
            "#BE123C",
            "#FFF1F2",
            [
                ("Cân bằng panel [Dev]:", "#9F1239", True),
                ("• 8–9 cụm hữu dụng (≤2× med)", "#0F172A", False),
                ("• ≤3 câu/head · ≤5% đáp án", "#0F172A", False),
                ("• Duyệt tay mù ≥50 câu QA", "#0F172A", False),
                ("Công thức tính ngược kỳ t:", "#9F1239", True),
                ("N_uv(t) = N_hd(t) / p_pass(t)", "#BE123C", True),
                ("  p_pass = p_gold·p_proof", "#334155", False),
                ("           ·p_nonOOV·p_supp", "#334155", False),
                ("VD: 100 / 0,40 ≈ 250 cặp/kỳ", "#0F172A", True),
                ("Đích: MDE₈₀ ≤ SESOI (IQR>0)", "#B45309", True),
            ],
        ),
        (
            "TẦNG 5 · KGE & HIỆU CHUẨN",
            "#6D28D9",
            "#F5F3FF",
            [
                ("Backbone cố định [GT]:", "#5B21B6", True),
                ("• TransE-L2 (‖h + r − o‖₂)", "#0F172A", False),
                ("• 3 seeds (13/37/101) × 10 mốc", "#0F172A", False),
                ("  = 30 mô hình / mỗi mức E", "#334155", False),
                ("Ngân sách huấn luyện [Dev]:", "#5B21B6", True),
                ("• Ghi epoch, passes, steps, neg", "#0F172A", False),
                ("• Chọn vùng E* ổn định mù H1", "#0F172A", False),
                ("Đã khóa vs Chờ duyệt:", "#B45309", True),
                ("• Khóa: Affine Cosine & 1e-5", "#047857", True),
                ("• Chờ duyệt: 3v3, bucket, z_r", "#334155", False),
            ],
        ),
    ]

    tw = 19.2
    tgap = 1.35
    tx0 = p2_x + 0.9
    ty0 = r1_y + 5.7
    th = 14.95
    for idx, (t_title, accent, bg, lines) in enumerate(tier_specs):
        cx = tx0 + idx * (tw + tgap)
        add_round_box(
            ax,
            cx,
            ty0,
            tw,
            th,
            facecolor="#FFFFFF",
            edgecolor=accent,
            linewidth=1.4,
            radius=0.55,
            zorder=3,
        )
        add_header_bar(
            ax,
            cx + 0.35,
            ty0 + th - 2.35,
            tw - 0.7,
            1.95,
            t_title,
            facecolor=accent,
            fontsize=8.9,
            radius=0.4,
            ha="center",
        )
        add_lines(
            ax,
            cx + 0.7,
            ty0 + th - 2.95,
            lines,
            fontsize=8.65,
            step=1.15,
            zorder=5,
        )
        if idx < len(tier_specs) - 1:
            add_arrow(
                ax,
                (cx + tw + 0.1, ty0 + th / 2.0),
                (cx + tw + tgap - 0.1, ty0 + th / 2.0),
                color="#0F766E",
                linewidth=2.0,
            )

    # Bottom insight bar inside P2
    add_round_box(
        ax,
        p2_x + 0.9,
        r1_y + 0.8,
        p2_w - 1.8,
        4.25,
        facecolor="#FFFBEB",
        edgecolor="#D97706",
        linewidth=1.2,
        radius=0.5,
        zorder=4,
    )
    ax.text(
        p2_x + 1.7,
        r1_y + 4.45,
        "HIỆN TRẠNG TỪ KIỂM KÊ DEV v4 (outputs/v4_dev_inventory/ · ĐỌC-CHỈ · SHA-256 ĐÃ KHÓA)",
        ha="left",
        va="top",
        fontsize=9.4,
        fontweight="bold",
        color="#92400E",
        fontfamily=FONT_FAMILY,
        zorder=5,
    )
    add_lines(
        ax,
        p2_x + 1.7,
        r1_y + 3.15,
        [
            ("• Bảng 2 sàng từ vựng (269 dòng / 21 cặp chủ thể × phạm vi): chỉ 3 cặp có cả tín hiệu mở & đóng (Intel ceo_role, ChatGPT/GPT default & lifecycle); 15 cặp thiếu tín hiệu đóng; 1 cặp thiếu đầu (Windows 10); 2 cặp chưa phân giải.", "#0F172A", False),
            ("• Kết luận kiểm kê: Kho đủ rộng để dựng khung mẫu (min_cell = 278 cụm v2 ngoài X1), NHƯNG chưa xác nhận story_group_id (0 nhóm xác minh) và chưa đủ để kết luận mở nguồn W1 trước khi gán mở 24 nhóm.", "#78350F", True),
        ],
        fontsize=8.75,
        step=1.15,
    )

    # =========================================================================
    # 2. ROW 2: PHẦN 3 — LỘ TRÌNH 7 BƯỚC + RẼ NHÁNH FAIL-CLOSED (y = 20.6 .. 56.2)
    # =========================================================================
    r2_y, r2_h = 20.6, 35.6
    add_round_box(
        ax,
        1.0,
        r2_y,
        158.0,
        r2_h,
        facecolor="#FFFFFF",
        edgecolor="#334155",
        linewidth=1.8,
        radius=0.85,
        zorder=2,
    )
    add_header_bar(
        ax,
        1.7,
        r2_y + r2_h - 3.0,
        156.6,
        2.3,
        "PHẦN 3 · LỘ TRÌNH 7 BƯỚC XÂY DỰNG BỘ DỮ LIỆU v4 (MỖI BƯỚC CHẠY 1 GIAI ĐOẠN · BÁO CÁO & DỪNG THEO AGENTS.md §8.2)",
        facecolor="#1E293B",
        fontsize=11.8,
    )

    cw = 37.3
    cgap = 2.0
    ch = 14.7
    row_top_y = r2_y + 16.9
    row_bot_y = r2_y + 1.0
    x_cols = [1.9 + i * (cw + cgap) for i in range(4)]

    # Top row: Steps 1 -> 2 -> 3 -> 4
    add_step_card(
        ax,
        x_cols[0],
        row_top_y,
        cw,
        ch,
        badge="BƯỚC 1",
        title="story_group_id & Khóa khung",
        duration="0,5–1 ngày",
        accent="#2563EB",
        soft_bg="#EFF6FF",
        gate_bg="#FEF3C7",
        gate_border="#D97706",
        gate_text="CỔNG DỪNG B1: Mọi ô (2×3) còn ≥ 4 nhóm xác minh ngoài X1 mới sang B2",
        body_lines=[
            ("Đầu vào: blob_inventory.parquet (2.588 cụm v2) + 63 tệp X1.", "#0F172A", True),
            ("Việc làm:", "#1D4ED8", True),
            ("• Gom cụm xuyên URL/phiên bản/2 báo → story_group_id v4.", "#0F172A", False),
            ("• Loại trừ toàn bộ nhóm giao với cả 10 Dev lẫn 50 Gold X1 [0].", "#0F172A", False),
            ("• Chọn bài đại diện (evidence_observed_at sớm nhất), tính N_h.", "#0F172A", False),
            ("Đầu ra: frame.parquet · frame_report.json (ca nghi trùng).", "#0F172A", False),
            ("Công: Máy/Code 0,5 ngày · Người rà trùng 0,5–1 giờ.", "#475569", True),
        ],
    )

    add_step_card(
        ax,
        x_cols[1],
        row_top_y,
        cw,
        ch,
        badge="BƯỚC 2",
        title="Gán nhãn mở 24 nhóm",
        duration="2–3 ngày",
        accent="#0891B2",
        soft_bg="#ECFEFF",
        gate_bg="#FFEDD5",
        gate_border="#EA580C",
        gate_text="CỔNG DỪNG B2: Nếu thiếu bằng chứng đóng hệ thống → mở hồ sơ W1",
        body_lines=[
            ("Đầu vào: frame.parquet đã khóa (đủ ≥ 4 nhóm mỗi ô).", "#0F172A", True),
            ("Việc làm:", "#0E7490", True),
            ("• Rút 2×3×4 = 24 nhóm DISCOVERY (lưu N_h, n_h, pi_h, seed).", "#0F172A", False),
            ("• Tuyển riêng 6–10 ca CHALLENGE (sửa muộn, đồng-CEO, EOL).", "#0F172A", False),
            ("• 2 người đọc toàn bài mù (ẩn X1/Gemini) → người 3 phân xử.", "#0F172A", False),
            ("• Đo độ phủ ontology HT & tách 3 khoảng trống (nhãn/nội dung/giờ).", "#0F172A", False),
            ("Công: Máy 0,5 ngày · Người 8–12 giờ (2 lượt + phân xử).", "#475569", True),
        ],
    )

    add_step_card(
        ax,
        x_cols[2],
        row_top_y,
        cw,
        ch,
        badge="BƯỚC 3",
        title="Ontology v2 & Schema v2",
        duration="1,5–2 ngày",
        accent="#4F46E5",
        soft_bg="#EEF2FF",
        gate_bg="#FEF3C7",
        gate_border="#D97706",
        gate_text="CỔNG DỪNG B3: Duyệt Ontology v2 + Schema v2.0 gỡ BLOCKED M1",
        body_lines=[
            ("Đầu vào: Ma trận độ phủ & phiếu KEEP/SPLIT/MERGE/ADD/DEFER.", "#0F172A", True),
            ("Việc làm:", "#3730A3", True),
            ("• Chốt Ontology v2.0 (event vs state, slot_id/episode_id, 0 đảo [0]).", "#0F172A", False),
            ("• Hợp nhất schema.yaml ↔ contracts.py (25+2 bảng, PK/FK).", "#0F172A", False),
            ("• Chốt accepted_into_kg_at lịch sử, đồng bộ Affine Cosine / 1e-5.", "#0F172A", False),
            ("• Lập hồ sơ duyệt (nếu áp dụng) cho 3-vs-3, bucket mới, z_r.", "#0F172A", False),
            ("Công: Code 1–1,5 ngày · Chủ dự án duyệt 2–4 giờ.", "#475569", True),
        ],
    )

    add_step_card(
        ax,
        x_cols[3],
        row_top_y,
        cw,
        ch,
        badge="BƯỚC 4",
        title="Gold v4 (G6b) & Extractor",
        duration="3–5 ngày",
        accent="#7C3AED",
        soft_bg="#F5F3FF",
        gate_bg="#FFEDD5",
        gate_border="#EA580C",
        gate_text="CỔNG DỪNG B4: Trượt P/R/span/linking → CẤM trích toàn kho",
        body_lines=[
            ("Đầu vào: Phân hoạch V4_DEV_AND_G6B (rời X1 & 24 nhóm mở).", "#0F172A", True),
            ("Việc làm:", "#6D28D9", True),
            ("• Tính cỡ mẫu Gold v4 theo CI cụm (~50–80 nhóm dự kiến).", "#0F172A", False),
            ("• 2 người gán độc lập + phân xử; khóa gold_v4_adjudicated.", "#0F172A", False),
            ("• Đo tách bạch: độ phủ trích xuất (P/R/F1, exact span Unicode [0]),", "#0F172A", False),
            ("  liên kết thực thể as-of (NIL), và độ đúng [valid_from, valid_to).", "#0F172A", False),
            ("Công: Code 1 ngày · Người 20–35 giờ (nút thắt lớn nhất).", "#991B1B", True),
        ],
    )

    # Arrows top row: B1 -> B2 -> B3 -> B4
    for i in range(3):
        add_arrow(
            ax,
            (x_cols[i] + cw + 0.15, row_top_y + ch / 2.0),
            (x_cols[i + 1] - 0.15, row_top_y + ch / 2.0),
            color="#334155",
            linewidth=2.2,
        )

    # Connector from B4 down to B5 (clean stepped path via gap between rows)
    mid_y = row_bot_y + ch + 0.6
    ax.plot(
        [x_cols[3] + cw / 2.0, x_cols[3] + cw / 2.0, x_cols[0] + cw / 2.0],
        [row_top_y - 0.05, mid_y, mid_y],
        color="#334155",
        linewidth=2.0,
        zorder=6,
    )
    add_arrow(
        ax,
        (x_cols[0] + cw / 2.0, mid_y),
        (x_cols[0] + cw / 2.0, row_bot_y + ch + 0.1),
        color="#334155",
        linewidth=2.2,
    )

    # Bottom row: Steps 5 -> 6 -> 7 + Fail-Closed/Parallel Branch card
    add_step_card(
        ax,
        x_cols[0],
        row_bot_y,
        cw,
        ch,
        badge="BƯỚC 5",
        title="3 Snapshot Dev & Mẫu QA",
        duration="2 ngày",
        accent="#0D9488",
        soft_bg="#F0FDFA",
        gate_bg="#FEF3C7",
        gate_border="#D97706",
        gate_text="CỔNG DỪNG B5: 0 lỗi temporal/parity [0] · đo đủ suất qua lọc kỳ",
        body_lines=[
            ("Đầu vào: Bài qua B4 + snapshot.py & acceptance_temporal.py đã vá.", "#0F172A", True),
            ("Việc làm:", "#0F766E", True),
            ("• Replay 3 snapshot Dev (valid_at=known_at=T), kiểm 5 ca biên.", "#0F172A", False),
            ("• Đo Δ+, Δ-, state_swap, UNKNOWN, p_endpoint/p_fact, parity Neo4j.", "#0F172A", False),
            ("• Dựng panel QA q_id bất biến (không lộ tên tổ chức cầu nối).", "#0F172A", False),
            ("• Đo riêng độ phủ thời gian + QA, lọc 4 đường tắt, duyệt ≥50 câu.", "#0F172A", False),
            ("Công: Code/Chạy 1–1,5 ngày · Người duyệt QA 2–4 giờ.", "#475569", True),
        ],
    )

    add_step_card(
        ax,
        x_cols[1],
        row_bot_y,
        cw,
        ch,
        badge="BƯỚC 6",
        title="G1-Sim, Vùng E* & Cổng Đầu tư",
        duration="2–3 ngày",
        accent="#D97706",
        soft_bg="#FFFBEB",
        gate_bg="#FFEDD5",
        gate_border="#EA580C",
        gate_text="CỔNG ĐẦU TƯ (MÙ H1): MDE₈₀ ≤ SESOI & IQR>0 → B7 | Trượt → Rẽ",
        body_lines=[
            ("Đầu vào: Suất qua lọc, baseline MRR QA đa bước & cấu trúc B5.", "#0F172A", True),
            ("Việc làm:", "#B45309", True),
            ("• Vector hóa/GPU TransE-L2 (RTX 2050, kiểm tương đương v3.3).", "#0F172A", False),
            ("• Chọn vùng E* ổn định trên snapshot Dev đầu/giữa/cuối (mù H1).", "#0F172A", False),
            ("• Chạy đối chứng NC1/NC2, PC1+PC_state_swap, DC1–3 theo E.", "#0F172A", False),
            ("• Mô phỏng thứ hạng rời rạc (chung snapshot) → KHÓA SESOI.", "#0F172A", False),
            ("Công: Code/GPU 1,5–2 ngày · Chủ dự án chốt cổng 1–2 giờ.", "#475569", True),
        ],
    )

    add_step_card(
        ax,
        x_cols[2],
        row_bot_y,
        cw,
        ch,
        badge="BƯỚC 7",
        title="Toàn kho, 10 Snapshot & W7",
        duration="2–3 ngày",
        accent="#059669",
        soft_bg="#ECFDF5",
        gate_bg="#DCFCE7",
        gate_border="#16A34A",
        gate_text="CHỐT W7 → W8: verify_w7.py --ci PASS trên git sạch mới mở W8",
        body_lines=[
            ("Đầu vào: Toàn bộ kho ngoài W8 sau khi vượt Cổng Đầu tư B6.", "#0F172A", True),
            ("Việc làm:", "#047857", True),
            ("• Trích xuất ~2.500 bài có cache đóng băng (~2–4h chạy API).", "#0F172A", False),
            ("• Dựng 10 snapshot tie-safe (0 lỗi G1/G2/parity), đủ Arm A/B/C.", "#0F172A", False),
            ("• Lập qa_panel_snapshots/transitions, H1/H2/H3a & Staleness.", "#0F172A", False),
            ("• Kiểm độc lập VERIFIED, Datasheet/PII, manifest hash → W7.", "#0F172A", False),
            ("Công: Chạy pipeline 1,5–2 ngày · Kiểm độc lập 2–3 giờ.", "#475569", True),
        ],
    )

    # Arrows bottom row: B5 -> B6 -> B7
    add_arrow(
        ax,
        (x_cols[0] + cw + 0.15, row_bot_y + ch / 2.0),
        (x_cols[1] - 0.15, row_bot_y + ch / 2.0),
        color="#334155",
        linewidth=2.2,
    )
    add_arrow(
        ax,
        (x_cols[1] + cw + 0.15, row_bot_y + ch / 2.0),
        (x_cols[2] - 0.15, row_bot_y + ch / 2.0),
        color="#059669",
        linewidth=2.2,
    )

    # Card 8: Fail-Closed Branches & Parallel X1 Track
    bx = x_cols[3]
    add_round_box(
        ax,
        bx,
        row_bot_y,
        cw,
        ch,
        facecolor="#FFF1F2",
        edgecolor="#E11D48",
        linewidth=1.6,
        linestyle="--",
        radius=0.65,
        zorder=3,
    )
    add_header_bar(
        ax,
        bx + 0.5,
        row_bot_y + ch - 2.6,
        cw - 1.0,
        2.1,
        "RẼ NHÁNH FAIL-CLOSED & NHÁNH SONG SONG X1",
        facecolor="#BE123C",
        fontsize=10.2,
        ha="center",
    )
    add_lines(
        ax,
        bx + 0.9,
        row_bot_y + ch - 3.1,
        [
            ("1) Rẽ từ B2 (Nếu báo Việt thiếu bằng chứng đóng):", "#9F1239", True),
            ("• Mở hồ sơ Gate W1 bổ sung tài liệu chính chủ (changelog,", "#0F172A", False),
            ("  release notes, no-API); báo cáo tách theo nguồn/ngôn ngữ.", "#334155", False),
            ("• Bổ sung +4–7 ngày cho W1, parser v2 và kiểm kê lại.", "#9F1239", True),
            ("2) Rẽ từ B6 (Nếu ngoài vùng công suất H1):", "#9F1239", True),
            ("• Dừng trước B7 → đóng gói Lát cắt Dev + Benchmark QA", "#0F172A", False),
            ("  tái lập + Chẩn đoán giới hạn đo lường (Kịch bản C).", "#334155", False),
            ("• Tùy chọn: chạy đối chứng phương pháp trên Nhánh C (+3–4d).", "#0F172A", False),
            ("3) Nhánh song song X1 (Độc lập, không chặn B1–B2):", "#1D4ED8", True),
            ("• verify-sample 63 tệp PASS; khóa prompt_v3 → chấm 50 Gold.", "#0F172A", False),
        ],
        fontsize=8.9,
        step=1.06,
        zorder=5,
    )

    # Dashed red stepped branch connector strictly inside Row 2 bottom margin (B6 -> Card 8)
    branch_y = r2_y + 0.48
    ax.plot(
        [x_cols[1] + cw / 2.0, x_cols[1] + cw / 2.0, bx + cw / 2.0],
        [row_bot_y, branch_y, branch_y],
        color="#BE123C",
        linewidth=1.8,
        linestyle="--",
        zorder=8,
    )
    add_arrow(
        ax,
        (bx + cw / 2.0, branch_y),
        (bx + cw / 2.0, row_bot_y + 0.05),
        color="#BE123C",
        linewidth=1.8,
        linestyle="--",
        zorder=8,
    )

    # =========================================================================
    # 3. ROW 3: PHẦN 4 — TIMELINE GANTT 3 KỊCH BẢN + 3 NÚT THẮT (y = 3.0 .. 19.6)
    # =========================================================================
    r3_y, r3_h = 3.0, 16.6

    # --- LEFT: GANTT TIMELINE (x = 1.0 .. 103.5, w = 102.5) ---
    g_x, g_w = 1.0, 102.5
    add_round_box(
        ax,
        g_x,
        r3_y,
        g_w,
        r3_h,
        facecolor="#F8FAFC",
        edgecolor="#334155",
        linewidth=1.6,
        radius=0.8,
        zorder=2,
    )
    add_header_bar(
        ax,
        g_x + 0.7,
        r3_y + r3_h - 2.9,
        g_w - 1.4,
        2.2,
        "PHẦN 4 · ƯỚC LƯỢNG TIẾN ĐỘ THEO 3 KỊCH BẢN THỰC TẾ (BIỂU ĐỒ GANTT 0 → 26 NGÀY LỊCH)",
        facecolor="#334155",
        fontsize=11.3,
    )

    # Gantt coordinate mapping: x_bar_start .. x_bar_end represents Day 0 .. Day 27
    gx0 = g_x + 25.5
    gx1 = g_x + g_w - 2.5
    max_day = 27.0

    def day_to_x(d: float) -> float:
        return gx0 + (d / max_day) * (gx1 - gx0)

    # Vertical grid lines & day ticks
    grid_top = r3_y + r3_h - 3.6
    grid_bot = r3_y + 2.3
    for d in [0, 5, 10, 15, 20, 25]:
        xx = day_to_x(float(d))
        ax.plot([xx, xx], [grid_bot, grid_top], color="#CBD5E1", linewidth=1.0, linestyle=":", zorder=3)
        ax.text(
            xx,
            grid_bot - 0.45,
            f"Ngày {d}",
            ha="center",
            va="top",
            fontsize=8.8,
            fontweight="bold",
            color="#475569",
            fontfamily=FONT_FAMILY,
            zorder=5,
        )

    # Early decision line at Day 3.5
    x_early = day_to_x(3.5)
    ax.plot([x_early, x_early], [grid_bot, grid_top + 0.2], color="#DC2626", linewidth=1.5, linestyle="--", zorder=6)
    ax.text(
        x_early + 0.35,
        grid_top + 0.15,
        "Mốc quyết định sớm (Ngày 3–4 · sau B1+B2)",
        ha="left",
        va="top",
        fontsize=8.5,
        fontweight="bold",
        color="#B91C1C",
        fontfamily=FONT_FAMILY,
        zorder=7,
    )

    scenarios = [
        (
            "Kịch bản A · Nhanh nhất",
            "Giữ kho tin Việt · 13–19 ngày",
            r3_y + 9.7,
            [
                ("B1", 0.0, 1.0, "#2563EB"),
                ("B2 (24 nhóm)", 1.0, 3.5, "#0891B2"),
                ("B3", 3.5, 5.2, "#4F46E5"),
                ("B4 · Gold v4", 5.2, 9.5, "#7C3AED"),
                ("B5", 9.5, 11.5, "#0D9488"),
                ("B6 · G1-Sim", 11.5, 14.0, "#D97706"),
                ("B7 · Toàn kho", 14.0, 16.8, "#059669"),
            ],
            "~13–19 ngày (2–3 tuần)",
        ),
        (
            "Kịch bản B · Thêm nguồn W1",
            "Bổ sung tài liệu chính chủ · 18–26 ngày",
            r3_y + 6.3,
            [
                ("B1", 0.0, 1.0, "#2563EB"),
                ("B2", 1.0, 3.5, "#0891B2"),
                ("+W1 / Parser / Kiểm kê (+5,5d)", 3.5, 9.0, "#E11D48"),
                ("B3", 9.0, 10.8, "#4F46E5"),
                ("B4 · Gold v4", 10.8, 15.5, "#7C3AED"),
                ("B5", 15.5, 17.5, "#0D9488"),
                ("B6", 17.5, 20.0, "#D97706"),
                ("B7", 20.0, 23.0, "#059669"),
            ],
            "~18–26 ngày (3–4 tuần)",
        ),
        (
            "Kịch bản C · Cắt sớm tại B6",
            "Đóng gói Dev + Chẩn đoán · 10–14 ngày",
            r3_y + 2.9,
            [
                ("B1", 0.0, 1.0, "#2563EB"),
                ("B2", 1.0, 3.5, "#0891B2"),
                ("B3", 3.5, 5.2, "#4F46E5"),
                ("B4 · Gold", 5.2, 8.8, "#7C3AED"),
                ("B5", 8.8, 10.6, "#0D9488"),
                ("B6", 10.6, 12.8, "#D97706"),
                ("Đóng gói / Nhánh C", 12.8, 16.5, "#64748B"),
            ],
            "~10–14 ngày (+3–4d Nhánh C)",
        ),
    ]

    bar_h = 2.35
    for sc_title, sc_sub, sy, segs, end_note in scenarios:
        ax.text(
            g_x + 1.3,
            sy + bar_h * 0.68,
            sc_title,
            ha="left",
            va="center",
            fontsize=10.0,
            fontweight="bold",
            color="#0F172A",
            fontfamily=FONT_FAMILY,
            zorder=5,
        )
        ax.text(
            g_x + 1.3,
            sy + bar_h * 0.22,
            sc_sub,
            ha="left",
            va="center",
            fontsize=8.5,
            color="#475569",
            fontfamily=FONT_FAMILY,
            zorder=5,
        )
        last_x = gx0
        for label, d0, d1, col in segs:
            sx0 = day_to_x(d0)
            sx1 = day_to_x(d1)
            sw = sx1 - sx0
            add_round_box(
                ax,
                sx0 + 0.08,
                sy,
                max(sw - 0.16, 0.3),
                bar_h,
                facecolor=col,
                edgecolor="#FFFFFF",
                linewidth=0.8,
                radius=0.3,
                zorder=4,
            )
            ax.text(
                sx0 + sw / 2.0,
                sy + bar_h / 2.0,
                label,
                ha="center",
                va="center",
                fontsize=8.2 if sw > 4.0 else 7.6,
                fontweight="bold",
                color="#FFFFFF",
                fontfamily=FONT_FAMILY,
                zorder=5,
            )
            last_x = sx1
        ax.text(
            last_x + 0.5,
            sy + bar_h / 2.0,
            end_note,
            ha="left",
            va="center",
            fontsize=8.7,
            fontweight="bold",
            color="#1E293B",
            fontfamily=FONT_FAMILY,
            zorder=5,
        )

    # --- RIGHT: 3 BOTTLENECKS + 4 OPEN DECISIONS (x = 104.6 .. 159.0, w = 54.4) ---
    b_x, b_w = 104.6, 54.4
    add_round_box(
        ax,
        b_x,
        r3_y,
        b_w,
        r3_h,
        facecolor="#FFFBEB",
        edgecolor="#D97706",
        linewidth=1.6,
        radius=0.8,
        zorder=2,
    )
    add_header_bar(
        ax,
        b_x + 0.7,
        r3_y + r3_h - 2.9,
        b_w - 1.4,
        2.2,
        "BA NÚT THẮT TIẾN ĐỘ & CÁC MỤC CHỜ CHỐT (B3 / B6)",
        facecolor="#B45309",
        fontsize=11.3,
    )

    add_card(
        ax,
        b_x + 0.85,
        r3_y + 5.75,
        b_w - 1.7,
        7.55,
        "Ba nút thắt quyết định nhanh hay chậm nhất",
        [
            ("1. Nhân sự gán nhãn 2 lượt + phân xử (chiếm ~50–60% thời gian lịch):", "#991B1B", True),
            ("   24 bài B2 + ~50–80 bài B4 + duyệt ≥50 câu QA B5. Nếu làm bán thời gian cuối tuần, lịch tăng 1,5–2×.", "#0F172A", False),
            ("2. Tốc độ huấn luyện KGE ở Bước 6 (G1-Sim & đối chứng):", "#92400E", True),
            ("   Trainer Python CPU hiện chậm gấp 5–10× → vector hóa NumPy/PyTorch trên RTX 2050 4 GB rút xuống vài giờ.", "#0F172A", False),
            ("3. Quyết định mở nguồn chính chủ W1 (Biết rõ ngay ngày 3–4):", "#1E40AF", True),
            ("   Chỉ tốn công gán 24 bài ở B2 để kiểm chứng thiếu bằng chứng đóng trước khi đầu tư B4 & trích toàn kho.", "#0F172A", False),
        ],
        edgecolor="#F59E0B",
        title_color="#92400E",
        body_size=8.85,
        step=0.92,
    )

    add_round_box(
        ax,
        b_x + 0.85,
        r3_y + 0.65,
        b_w - 1.7,
        4.65,
        facecolor="#FFFFFF",
        edgecolor="#0F766E",
        linewidth=1.2,
        radius=0.5,
        zorder=4,
    )
    ax.text(
        b_x + 1.65,
        r3_y + 4.8,
        "BỐN QUYẾT ĐỊNH CHỜ CHỦ DỰ ÁN CHỐT (KHÔNG CHẶN BƯỚC 1–2)",
        ha="left",
        va="top",
        fontsize=9.2,
        fontweight="bold",
        color="#0F766E",
        fontfamily=FONT_FAMILY,
        zorder=5,
    )
    add_lines(
        ax,
        b_x + 1.65,
        r3_y + 3.55,
        [
            ("• (1) Phê duyệt Schema v2.0 (25 M1 + 2 M4 = 27 bảng, PK/FK) để gỡ BLOCKED Gate A/G1 ở Bước 3.", "#0F172A", False),
            ("• (2) Đồng bộ runtime M2 theo decision_log (Affine Cosine & 1e-5) · (3) Hồ sơ duyệt 3-vs-3 / bucket / z_r.", "#0F172A", False),
            ("• (4) Khóa chính thức SESOI (dự thảo 0,05 RR/IQR) & quy mô mục tiêu sau baseline QA Dev + mô phỏng B6.", "#0F172A", False),
        ],
        fontsize=8.75,
        step=0.92,
    )

    # =========================================================================
    # 4. FOOTER (y = 0.5 .. 2.2)
    # =========================================================================
    ax.text(
        1.2,
        1.35,
        "Nguồn đối chiếu: docs/EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v4.md · outputs/v4_dev_inventory/inventory_report.md · config/sources.yaml · configs/protocol_v1.yaml · AGENTS.md",
        ha="left",
        va="center",
        fontsize=8.8,
        color="#475569",
        fontfamily=FONT_FAMILY,
    )
    ax.text(
        158.8,
        1.35,
        "Định dạng: Vector SVG + 8K UHD PNG (7680 × 4320 px) · Ngày lập: 24/11/2026",
        ha="right",
        va="center",
        fontsize=8.8,
        fontweight="bold",
        color="#334155",
        fontfamily=FONT_FAMILY,
    )

    return fig


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg", type=Path, default=SVG_OUTPUT, help="Output SVG path")
    parser.add_argument("--png", type=Path, default=PNG_OUTPUT, help="Output 8K PNG path")
    parser.add_argument("--dpi", type=int, default=200, help="PNG DPI (200 -> 7680x4320)")
    args = parser.parse_args()

    args.svg.parent.mkdir(parents=True, exist_ok=True)
    args.png.parent.mkdir(parents=True, exist_ok=True)

    fig = build_figure()
    fig.savefig(args.svg, format="svg", facecolor=fig.get_facecolor())
    fig.savefig(args.png, format="png", dpi=args.dpi, facecolor=fig.get_facecolor())
    print(f"Saved SVG: {args.svg} ({args.svg.stat().st_size:,} bytes)")
    print(f"Saved PNG: {args.png} ({args.png.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
