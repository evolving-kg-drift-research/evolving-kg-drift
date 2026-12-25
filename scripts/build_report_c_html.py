"""Generate 8 artifact-backed figures and a self-contained progress HTML report for Scope C.

Reads all current metrics strictly read-only from verified/audited on-disk artifacts:
- M1 Dev (m1_prod_dryrun_20261210) & M1 Production Stage 4.18 (m1_s418_production_20261214)
- M1 Gate G2 single-rater scoring (g2_std_v1_owner_v1_20261216)
- M2 A1 Screening + Closure Addendum (m2_b51_a1_screening_20261213, m2_b51_a1_closure_20261213)
- M2 B1 Dev Screening + M2-B1-001 Read-Only Audit + 9-Run Bit-Exact Loss Replay
  + 5-fold CV Held-Out Link Prediction (Dev T01, T02, T05)
  (b1_dev_screen_20261215_v1, b1_dev_screen_20261215_v1_evidence)
- Historical v3.3 baseline numbers recorded in docs/index.html (17-25/11/2026)

Outputs:
- reports/figures_c/fig1_kg_growth_and_buckets.png
- reports/figures_c/fig2_g2_quality_owner_v1.png
- reports/figures_c/fig3_loss_convergence_400ep.png
- reports/figures_c/fig4_backbone_link_prediction_dev.png
- reports/figures_c/fig5_retraining_noise_by_degree.png
- reports/figures_c/fig6_calibration_a1_vs_b1.png
- reports/figures_c/fig7_detection_auroc_a1_vs_b1.png
- reports/figures_c/fig8_diagnostics_alignment_propagation.png
- reports/report_c_detailed.html (self-contained with embedded base64 PNGs)
"""

from __future__ import annotations

import base64
import csv
import html
import json
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "reports/figures_c"
OUT_HTML = ROOT / "reports/report_c_detailed.html"

# Okabe-Ito colorblind-safe palette
C_BLUE = "#0072B2"
C_ORANGE = "#E69F00"
C_GREEN = "#009E73"
C_RED = "#D55E00"
C_PURPLE = "#CC79A7"
C_SKY = "#56B4E9"
C_DARK = "#1E293B"
C_MUTED = "#64748B"

BUCKET_LABELS = {0: "Bậc 0–2", 1: "Bậc 3–5", 2: "Hub (≥6)"}
TRANSITIONS = [("T01", "T01->T02"), ("T02", "T02->T03"), ("T05", "T05->T06")]
TIERS_ORDER = [
    "direct_target",
    "direct_head",
    "hop_1_2",
    "shared_relation_far",
    "far_isolated",
]
TIER_LABELS = {
    "direct_target": "Đích can thiệp\n(direct_target)",
    "direct_head": "Đầu cạnh bị sửa\n(direct_head)",
    "hop_1_2": "Lân cận 1–2 bước\n(hop_1_2)",
    "shared_relation_far": "Xa, chung quan hệ\n(shared_rel_far)",
    "far_isolated": "Xa, cô lập\n(far_isolated)",
}


def load_json(rel: str) -> dict[str, Any]:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def load_csv(rel: str) -> list[dict[str, str]]:
    with (ROOT / rel).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fmt_int(val: int) -> str:
    return f"{int(val):,}".replace(",", ".")


def fmt_num(val: float | None, digits: int = 4) -> str:
    if val is None or not np.isfinite(val):
        return "—"
    q = Decimal("1") if digits == 0 else Decimal(f"1e-{digits}")
    rounded = Decimal(str(float(val))).quantize(q, rounding=ROUND_HALF_UP)
    s = f"{rounded:,.{digits}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def pct(val: float | None, digits: int = 2) -> str:
    if val is None or not np.isfinite(val):
        return "—"
    return f"{fmt_num(val * 100.0, digits)}%"


def fmt_ci_pct(lo: float | None, hi: float | None) -> str:
    if lo is None or hi is None:
        return "—"
    return f"[{pct(lo)}, {pct(hi)}]"


def badge(status: str) -> str:
    mapping = {
        "VERIFIED": ("badge-green", "VERIFIED"),
        "PASS": ("badge-green", "PASS"),
        "INSIDE": ("badge-green", "INSIDE"),
        "EXECUTED": ("badge-blue", "EXECUTED"),
        "TESTED": ("badge-blue", "TESTED"),
        "IMPLEMENTED / TESTED": ("badge-blue", "IMPLEMENTED / TESTED"),
        "CLEAR_FAIL": ("badge-red", "CLEAR_FAIL"),
        "FAIL": ("badge-red", "FAIL"),
        "INCONCLUSIVE": ("badge-amber", "INCONCLUSIVE"),
        "PENDING": ("badge-amber", "PENDING"),
        "BLOCKED": ("badge-gray", "BLOCKED"),
        "DESCRIPTIVE": ("badge-gray", "DESCRIPTIVE"),
        "NO_CLEAR_FAIL": ("badge-amber", "NO_CLEAR_FAIL"),
        "Vượt CI 95%": ("badge-green", "Vượt CI 95%"),
    }
    cls, label = mapping.get(status, ("badge-gray", html.escape(status)))
    return f'<span class="badge {cls}">{label}</span>'


def plot_fig1_kg_growth_and_buckets(
    m1_dev: dict[str, Any],
    m1_prod: dict[str, Any],
    neg_rows: list[dict[str, str]],
    out_path: Path,
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.7))

    sids = [s["snapshot_id"] for s in m1_dev["snapshots"]]
    x = np.arange(len(sids))
    dev_nodes = [s["nodes"] for s in m1_dev["snapshots"]]
    dev_edges = [s["edges"] for s in m1_dev["snapshots"]]
    prod_nodes = [s["nodes_verified"] for s in m1_prod["snapshots"]]
    prod_edges = [s["edges_verified"] for s in m1_prod["snapshots"]]

    ax1.plot(x, prod_edges, "-o", color=C_BLUE, lw=2.0, ms=5, label="Production 4.18 — Cạnh")
    ax1.plot(x, prod_nodes, "--s", color=C_SKY, lw=1.8, ms=4.5, label="Production 4.18 — Nút")
    ax1.plot(x, dev_edges, "-o", color=C_RED, lw=2.0, ms=5, label="Dev (A1/B1) — Cạnh")
    ax1.plot(x, dev_nodes, "--s", color=C_ORANGE, lw=1.8, ms=4.5, label="Dev (A1/B1) — Nút")

    for idx in (0, 1, 4):
        ax1.axvline(idx, color="#94A3B8", ls=":", lw=1.1, zorder=0)
    ax1.text(0.08, 120, "T01", fontsize=8.2, color=C_MUTED, ha="left")
    ax1.text(1.08, 120, "T02", fontsize=8.2, color=C_MUTED, ha="left")
    ax1.text(4.08, 120, "T05", fontsize=8.2, color=C_MUTED, ha="left")

    ax1.set_xticks(x)
    ax1.set_xticklabels(sids, fontsize=9)
    ax1.set_ylabel("Số lượng thực thể / cạnh", fontsize=10)
    ax1.set_title("(A) Tăng trưởng KG qua 10 mốc thời gian (Dev vs Production)", fontsize=10.8, pad=8)
    ax1.grid(True, ls="--", alpha=0.35)
    ax1.legend(loc="upper left", fontsize=8.5, frameon=True)

    counts: dict[str, list[int]] = {}
    for sid, tid in TRANSITIONS:
        row_map = {}
        for r in neg_rows:
            if r["transition"] == tid and r["control"] == "invariant_retrain" and r["block"] == "0":
                row_map[r["bucket"]] = int(r["n"])
        counts[sid] = [row_map["bucket_0"], row_map["bucket_1"], row_map["bucket_2"]]

    gx = np.arange(3)
    w = 0.25
    colors = [C_SKY, C_BLUE, C_RED]
    for b_idx in range(3):
        vals = [counts[sid][b_idx] for sid, _ in TRANSITIONS]
        bars = ax2.bar(
            gx + (b_idx - 1) * w,
            vals,
            width=w,
            color=colors[b_idx],
            label=BUCKET_LABELS[b_idx],
            edgecolor="white",
        )
        for bar, v in zip(bars, vals, strict=True):
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                v * 1.08,
                fmt_int(v),
                ha="center",
                va="bottom",
                fontsize=8.5,
                fontweight="bold" if b_idx == 2 else "normal",
                color=C_RED if b_idx == 2 else C_DARK,
            )

    ax2.axhline(50, color=C_RED, ls="--", lw=1.4, label="Ngưỡng gộp LTO (support = 50)")
    ax2.set_yscale("log")
    ax2.set_ylim(5, 8000)
    ax2.set_xticks(gx)
    ax2.set_xticklabels(["T01 (296 nút)", "T02 (599 nút)", "T05 (1.422 nút)"], fontsize=9.5)
    ax2.set_ylabel("Số thực thể (thang log)", fontsize=10)
    ax2.set_title("(B) Phân bố 3 nhóm bậc trên Dev & ngưỡng gộp support = 50", fontsize=10.8, pad=8)
    ax2.grid(True, axis="y", ls="--", alpha=0.35)
    ax2.legend(loc="upper left", fontsize=8.5, frameon=True)

    fig.suptitle(
        "Hình 1 · Quy mô tăng trưởng KG (M1) và độ thưa nhóm Hub trên bộ thí nghiệm Dev",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.94))
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_fig2_g2_quality_owner_v1(
    g2_report: dict[str, Any],
    out_path: Path,
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4))

    pc = g2_report["pool_c_released_by_g07"]
    pd = g2_report["pool_d_out_of_frame"]
    pcd = g2_report["pool_cd_combined"]
    pe = g2_report["pool_e_non_accepted"]
    pf = g2_report["pool_f_source_copy"]

    items_a = [
        ("C · Supported", pc["supported"], C_BLUE),
        ("C · Span hỗ trợ", pc["span_semantically_supports"], C_SKY),
        ("D · Supported", pd["supported"], C_BLUE),
        ("D · Span hỗ trợ", pd["span_semantically_supports"], C_SKY),
        ("C+D · Entity link", pcd["entity_link_correct"], C_GREEN),
        ("C+D · Temporal", pcd["temporal_correct"], C_GREEN),
        ("E · Loại đúng", pe["rejection_correct"], C_RED),
        ("F · Phân loại sao chép", pf["copy_classification_correct"], C_PURPLE),
    ]
    y_pos = np.arange(len(items_a))
    rates = [it[1]["rate"] * 100.0 for it in items_a]
    lo_err = [(it[1]["rate"] - it[1]["wilson_95ci"][0]) * 100.0 for it in items_a]
    hi_err = [(it[1]["wilson_95ci"][1] - it[1]["rate"]) * 100.0 for it in items_a]
    colors_a = [it[2] for it in items_a]

    ax1.barh(
        y_pos,
        rates,
        xerr=[lo_err, hi_err],
        color=colors_a,
        alpha=0.88,
        capsize=3,
        height=0.62,
        edgecolor="white",
    )
    for idx, (_, blk, _) in enumerate(items_a):
        label_txt = f"{blk['numerator']}/{blk['denominator']} ({pct(blk['rate'], 1)})"
        x_txt = min(blk["wilson_95ci"][1] * 100.0 + 1.5, 102.0)
        ax1.text(x_txt, idx, label_txt, va="center", ha="left", fontsize=8.0, color=C_DARK)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([it[0] for it in items_a], fontsize=8.5)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 128)
    ax1.set_xlabel("Tỷ lệ chính xác (%) kèm Wilson 95% CI", fontsize=9.5)
    ax1.set_title("(A) Kiểm định Pools C–F (122 mục · đơn người chấm)", fontsize=10.5, pad=8)
    ax1.grid(True, axis="x", ls="--", alpha=0.35)

    pa_t10 = g2_report["pool_a_primary"]["t10_canonical_kg"]
    pa_ht = g2_report["pool_a_primary"]["t10_canonical_kg_ht"]
    pb_t10 = g2_report["pool_b_only_targeted"]["t10_canonical_kg"]

    rels_active = ["works_at", "developed_by", "released_by", "partners_with", "integrated_into", "based_on"]
    labels_b = [
        "Pool A (Unw.)",
        "Pool A (HT)",
        "Pool B-only",
        *rels_active,
    ]
    prec_b = [
        pa_t10["precision"] * 100.0,
        pa_ht["precision_ht"] * 100.0,
        pb_t10["precision"] * 100.0,
        *[(pa_t10["per_relation"][r]["precision"] or 0.0) * 100.0 for r in rels_active],
    ]
    rec_b = [
        pa_t10["recall"] * 100.0,
        pa_ht["recall_ht"] * 100.0,
        pb_t10["recall"] * 100.0,
        *[(pa_t10["per_relation"][r]["recall"] or 0.0) * 100.0 for r in rels_active],
    ]
    xb = np.arange(len(labels_b))
    bw = 0.36
    ax2.bar(xb - bw / 2, prec_b, width=bw, color=C_BLUE, label="Precision (%)", edgecolor="white")
    ax2.bar(xb + bw / 2, rec_b, width=bw, color=C_ORANGE, label="Recall (%)", edgecolor="white")
    ax2.axvline(2.5, color=C_MUTED, ls=":", lw=1.1)

    # Annotate integrated_into (0 TP / 3 FP / 22 FN) so the empty column is explicit
    int_idx = labels_b.index("integrated_into")
    ax2.text(
        int_idx,
        2.5,
        "0%\n(0/22)",
        ha="center",
        va="bottom",
        fontsize=7.8,
        fontweight="bold",
        color=C_RED,
    )

    ax2.set_xticks(xb)
    ax2.set_xticklabels(labels_b, rotation=28, ha="right", fontsize=8.0)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Tỷ lệ (%)", fontsize=9.5)
    ax2.set_title("(B) Pool A (80 bài) & Pool B-only (19 bài) · T10 Canonical KG", fontsize=10.5, pad=8)
    ax2.grid(True, axis="y", ls="--", alpha=0.35)
    ax2.legend(loc="upper right", fontsize=8.5, frameon=True)

    fig.suptitle(
        "Hình 2 · Đánh giá chất lượng G2 đơn người chấm (owner_v1 · chờ phân xử kép 54 đơn vị)",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.93))
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_fig3_loss_convergence(loss_data: dict[str, Any], out_path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.4), sharey=True)
    seed_colors = {13: C_BLUE, 37: C_ORANGE, 101: C_GREEN}
    by_sid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in loss_data["runs"]:
        by_sid[r["snapshot_id"]].append(r)

    epochs_x = np.arange(1, 401)
    for ax, sid in zip(axes, ("T01", "T02", "T05"), strict=True):
        entries = sorted(by_sid[sid], key=lambda r: r["seed"])
        for e in entries:
            s = e["seed"]
            ax.plot(
                epochs_x,
                e["epoch_losses"],
                label=f"Seed {s}",
                color=seed_colors[s],
                lw=1.45,
                alpha=0.9,
            )
        ep1_m = float(np.mean([e["loss_ep1"] for e in entries]))
        ep400_m = float(np.mean([e["loss_ep400"] for e in entries]))
        ax.set_title(
            f"{sid} ({fmt_int(entries[0]['nodes'])} nút, {fmt_int(entries[0]['edges'])} cạnh)",
            fontsize=10.8,
            pad=8,
        )
        ax.set_xlabel("Epoch", fontsize=10)
        ax.set_xlim(1, 400)
        ax.grid(True, ls="--", alpha=0.35)
        ax.legend(loc="upper right", fontsize=8.5, frameon=True)
        ax.text(
            0.97,
            0.60,
            f"TB epoch 1: {fmt_num(ep1_m, 4)}\nTB epoch 400: {fmt_num(ep400_m, 4)}",
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=8.5,
            bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "alpha": 0.9, "edgecolor": "#cbd5e1"},
        )

    axes[0].set_ylabel("Margin-ranking Loss", fontsize=10)
    fig.suptitle(
        "Hình 3 · Hội tụ Loss TransE-L2 qua 400 epoch (9 lượt chạy lại trùng từng bit, max_abs_diff = 0,0)",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.93))
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_fig4_backbone_link_prediction_dev(
    lp_sum: dict[str, Any],
    out_path: Path,
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 4.9))
    snaps = ("T01", "T02", "T05")
    snap_colors = {"T01": C_BLUE, "T02": C_ORANGE, "T05": C_GREEN}
    snap_markers = {"T01": "o", "T02": "s", "T05": "^"}
    probe_epochs = [int(ep) for ep in lp_sum["config"]["probe_epochs"]]

    for sid in snaps:
        sdata = lp_sum["snapshots"][sid]
        lc = sdata["learning_curve_mrr"]
        means = np.array([float(lc[str(ep)]["mean"]) for ep in probe_epochs])
        mins = np.array([float(lc[str(ep)]["min"]) for ep in probe_epochs])
        maxs = np.array([float(lc[str(ep)]["max"]) for ep in probe_epochs])
        col = snap_colors[sid]
        ax1.plot(
            probe_epochs,
            means,
            color=col,
            marker=snap_markers[sid],
            lw=2.0,
            ms=5.2,
            label=f"{sid} (N={fmt_int(sdata['n_held_out'])}, TB & dải 3 seed)",
        )
        ax1.fill_between(probe_epochs, mins, maxs, color=col, alpha=0.14)
        peak_idx = int(np.argmax(means))
        ax1.scatter(
            [probe_epochs[peak_idx]],
            [means[peak_idx]],
            s=90,
            facecolors="none",
            edgecolors=col,
            linewidths=1.6,
            zorder=5,
        )

    ax1.axvline(400, color=C_MUTED, ls=":", lw=1.2, label="Mốc mặc định 400 epoch")
    ax1.set_xticks(probe_epochs)
    ax1.set_xlim(15, 415)
    ax1.set_ylim(0.08, 0.64)
    ax1.set_xlabel("Epoch huấn luyện", fontsize=9.8)
    ax1.set_ylabel("Filtered MRR trên tập ẩn (5-fold CV)", fontsize=9.8)
    ax1.set_title("(A) Đường học MRR kiểm định (vòng tròn rỗng = đỉnh)", fontsize=10.6, pad=8)
    ax1.grid(True, ls="--", alpha=0.35)
    ax1.legend(loc="lower right", fontsize=8.2, frameon=True)

    gx = np.arange(len(snaps))
    w = 0.25
    transe_m, transe_lo, transe_hi = [], [], []
    freq_m, freq_lo, freq_hi = [], [], []
    rand_m = []
    for sid in snaps:
        tm = lp_sum["snapshots"][sid]["transe_l2"]["mrr"]
        fm = lp_sum["snapshots"][sid]["frequency_baseline"]["mrr"]
        transe_m.append(float(tm["mean"]))
        transe_lo.append(float(tm["mean"] - tm["ci95_lo"]))
        transe_hi.append(float(tm["ci95_hi"] - tm["mean"]))
        freq_m.append(float(fm["mean"]))
        freq_lo.append(float(fm["mean"] - fm["ci95_lo"]))
        freq_hi.append(float(fm["ci95_hi"] - fm["mean"]))
        rand_m.append(float(lp_sum["snapshots"][sid]["random_baseline_mrr"]))

    b1 = ax2.bar(
        gx - w,
        transe_m,
        yerr=[transe_lo, transe_hi],
        width=w,
        color=C_BLUE,
        capsize=3,
        edgecolor="white",
        label="TransE-L2 (ep 400, CI 95%)",
        error_kw={"elinewidth": 1.1, "ecolor": C_DARK},
    )
    b2 = ax2.bar(
        gx,
        freq_m,
        yerr=[freq_lo, freq_hi],
        width=w,
        color=C_ORANGE,
        capsize=3,
        edgecolor="white",
        label="Chuẩn tần suất (CI 95%)",
        error_kw={"elinewidth": 1.1, "ecolor": C_DARK},
    )
    b3 = ax2.bar(
        gx + w,
        rand_m,
        width=w,
        color=C_MUTED,
        edgecolor="white",
        label="Ngẫu nhiên (kỳ vọng)",
    )
    for bars, tops in (
        (b1, [m + h for m, h in zip(transe_m, transe_hi, strict=True)]),
        (b2, [m + h for m, h in zip(freq_m, freq_hi, strict=True)]),
        (b3, rand_m),
    ):
        for bar, top_y in zip(bars, tops, strict=True):
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                top_y + 0.012,
                fmt_num(float(bar.get_height()), 3),
                ha="center",
                va="bottom",
                fontsize=7.9,
                color=C_DARK,
            )

    ax2.set_xticks(gx)
    ax2.set_xticklabels(
        [f"{sid}\n(N={fmt_int(lp_sum['snapshots'][sid]['n_held_out'])})" for sid in snaps],
        fontsize=9.3,
    )
    ax2.set_ylim(0, 0.72)
    ax2.set_ylabel("Filtered MRR", fontsize=9.8)
    ax2.set_title("(B) So sánh tại epoch 400 với 2 mốc chuẩn", fontsize=10.6, pad=8)
    ax2.grid(True, axis="y", ls="--", alpha=0.35)
    ax2.legend(loc="upper right", fontsize=8.2, frameon=True)

    fig.suptitle(
        "Hình 4 · Chất lượng nhúng TransE-L2 trên Dev: dự đoán liên kết ẩn 5-fold CV (T01, T02, T05)",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.93))
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_fig5_retraining_noise(neg_rows: list[dict[str, str]], out_path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.5), sharey=True)
    ctrls = [
        ("invariant_retrain", "Học lại cùng KG", C_BLUE),
        ("growth_random", "Tăng trưởng ngẫu nhiên", C_ORANGE),
        ("growth_degree", "Tăng trưởng thiên lệch bậc", C_RED),
    ]
    gx = np.arange(3)
    w = 0.25

    for ax, (sid, tid) in zip(axes, TRANSITIONS, strict=True):
        for c_idx, (cname, clabel, col) in enumerate(ctrls):
            means, sds = [], []
            for b_idx in range(3):
                vals = [
                    float(r["delta_mean"])
                    for r in neg_rows
                    if r["transition"] == tid and r["control"] == cname and r["bucket"] == f"bucket_{b_idx}"
                ]
                means.append(float(np.mean(vals)))
                sds.append(float(np.std(vals, ddof=1)))
            ax.bar(
                gx + (c_idx - 1) * w,
                means,
                yerr=sds,
                width=w,
                color=col,
                label=clabel,
                capsize=3,
                edgecolor="white",
                error_kw={"elinewidth": 1.0, "ecolor": "#334155"},
            )
        ax.set_xticks(gx)
        ax.set_xticklabels([BUCKET_LABELS[0], BUCKET_LABELS[1], BUCKET_LABELS[2]], fontsize=9.2)
        ax.set_title(f"{tid}", fontsize=11, pad=8)
        ax.grid(True, axis="y", ls="--", alpha=0.35)
        if sid == "T01":
            ax.legend(loc="upper right", fontsize=8.2, frameon=True)

    axes[0].set_ylabel("Khoảng cách cosine căn tâm TB (δ_mean ± 1 SD)", fontsize=9.8)
    fig.suptitle(
        "Hình 5 · Câu hỏi 1: Nhiễu học lại theo bậc và dịch chuyển nền khi KG tăng trưởng (16 khối/mốc)",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.93))
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_fig6_calibration_a1_vs_b1(
    a1_g1: list[dict[str, str]],
    b1_sum: dict[str, Any],
    out_path: Path,
) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(13.8, 7.2), sharex=True, sharey=True)
    a1_map = {
        (r["scope"], r["control"], r["bucket"]): r
        for r in a1_g1
        if r["scope"] in {"T01->T02", "T02->T03", "T05->T06"}
    }
    b1_cells = b1_sum["cells"]
    families = [
        ("random", "growth_random", "Tăng trưởng ngẫu nhiên (random)"),
        ("degree", "growth_degree", "Tăng trưởng thiên lệch bậc (degree)"),
    ]
    offsets = [-0.22, 0.0, 0.22]
    series_cfg = [
        ("A1 (within6)", C_MUTED, "s"),
        ("B1 Rep A", C_BLUE, "o"),
        ("B1 Rep B", C_GREEN, "^"),
    ]

    for row_i, (fam, a1_ctrl, row_title) in enumerate(families):
        for col_i, (sid, tid) in enumerate(TRANSITIONS):
            ax = axes[row_i, col_i]
            ax.axvspan(
                2.0,
                9.0,
                color="#dcfce7",
                alpha=0.85,
                zorder=0,
                label="Dải mục tiêu [2%, 9%]" if (row_i == 0 and col_i == 0) else None,
            )
            ax.axvline(2.0, color=C_GREEN, ls="--", lw=1.0, alpha=0.8)
            ax.axvline(9.0, color=C_GREEN, ls="--", lw=1.0, alpha=0.8)

            for b_idx in range(3):
                r_a1 = a1_map[(tid, a1_ctrl, f"bucket_{b_idx}")]
                a1_p = float(r_a1["p_hat"]) * 100
                a1_lo = float(r_a1["ci_low"]) * 100 if r_a1["ci_low"] else None
                a1_hi = float(r_a1["ci_high"]) * 100 if r_a1["ci_high"] else None
                a1_fail = r_a1["clear_fail_disjoint"] == "True"

                b1_a = b1_cells[f"{sid}/{fam}/A/cal/{b_idx}"]
                b1_b = b1_cells[f"{sid}/{fam}/B/cal/{b_idx}"]

                items = [
                    (a1_p, a1_lo, a1_hi, a1_fail),
                    (
                        b1_a[0] * 100,
                        b1_a[1] * 100 if b1_a[1] is not None else None,
                        b1_a[2] * 100 if b1_a[2] is not None else None,
                        b1_a[3] == "CLEAR_FAIL",
                    ),
                    (
                        b1_b[0] * 100,
                        b1_b[1] * 100 if b1_b[1] is not None else None,
                        b1_b[2] * 100 if b1_b[2] is not None else None,
                        b1_b[3] == "CLEAR_FAIL",
                    ),
                ]
                for s_idx, (p_val, lo_val, hi_val, is_fail) in enumerate(items):
                    y_pos = b_idx + offsets[s_idx]
                    label, col, mk = series_cfg[s_idx]
                    plot_col = C_RED if is_fail else col
                    lbl = label if (row_i == 0 and col_i == 0 and b_idx == 0) else None
                    if lo_val is not None and hi_val is not None:
                        ax.errorbar(
                            p_val,
                            y_pos,
                            xerr=[[max(0.0, p_val - lo_val)], [max(0.0, hi_val - p_val)]],
                            fmt=mk,
                            color=plot_col,
                            markersize=6.2 if is_fail else 5.2,
                            capsize=2.5,
                            lw=1.4 if is_fail else 1.1,
                            label=lbl,
                            zorder=4 if is_fail else 3,
                        )
                    else:
                        ax.plot(
                            p_val,
                            y_pos,
                            marker=mk,
                            color=plot_col,
                            markerfacecolor="white",
                            markersize=5.5,
                            linestyle="None",
                            label=lbl,
                            zorder=3,
                        )

            ax.set_yticks([0, 1, 2])
            ax.set_yticklabels([BUCKET_LABELS[0], BUCKET_LABELS[1], BUCKET_LABELS[2]], fontsize=9.2)
            ax.set_xlim(-0.8, 30.0)
            ax.grid(True, axis="x", ls="--", alpha=0.35)
            if row_i == 0:
                ax.set_title(f"{tid}", fontsize=11, pad=8)
            if col_i == 0:
                ax.set_ylabel(f"{row_title}\nNhóm bậc", fontsize=9.2)
            if row_i == 1:
                ax.set_xlabel("Tỷ lệ vượt Q95 trên đối chứng âm (%)", fontsize=9.5)

    axes[0, 0].plot([], [], marker="o", color=C_RED, ls="-", lw=1.4, label="Ô CLEAR_FAIL (CI ngoài [2%,9%])")
    axes[0, 0].legend(loc="lower right", fontsize=7.8, frameon=True)

    fig.suptitle(
        "Hình 6 · Câu hỏi 2 (Hiệu chuẩn): A1 và B1 (Rep A/B) trên đối chứng âm kèm CI 95% Korn–Graubard Wilson",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.94))
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_fig7_detection_auroc(
    a1_g2: list[dict[str, str]],
    b1_sum: dict[str, Any],
    out_path: Path,
) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14.2, 4.9))
    a1_map = {(r["transition"], r["family"], r["stratum"]): r for r in a1_g2}
    b1_cells = b1_sum["cells"]

    combos = [
        ("T01", "T01->T02", "random", "T01\nrnd"),
        ("T01", "T01->T02", "degree", "T01\ndeg"),
        ("T02", "T02->T03", "random", "T02\nrnd"),
        ("T02", "T02->T03", "degree", "T02\ndeg"),
        ("T05", "T05->T06", "random", "T05\nrnd"),
        ("T05", "T05->T06", "degree", "T05\ndeg"),
    ]
    x = np.arange(len(combos))
    w = 0.26

    for ax, a1_strat, b1_key, thresh, title in [
        (axes[0], "all", "sens/-1", 50.0, "(A) Độ nhạy gộp liều 50% (ngưỡng ≥ 50%)"),
        (axes[1], "bucket_2", "sens/2", 30.0, "(B) Độ nhạy nhóm Hub ≥6 (ngưỡng ≥ 30%)"),
    ]:
        a1_vals = [float(a1_map[(tid, fam, a1_strat)]["sens_q95_mean"]) * 100 for _, tid, fam, _ in combos]
        b1a_vals = [b1_cells[f"{sid}/{fam}/A/{b1_key}"][0] * 100 for sid, _, fam, _ in combos]
        b1b_vals = [b1_cells[f"{sid}/{fam}/B/{b1_key}"][0] * 100 for sid, _, fam, _ in combos]

        ax.bar(x - w, a1_vals, width=w, color=C_MUTED, label="A1 (đính chính)", edgecolor="white")
        ax.bar(x, b1a_vals, width=w, color=C_BLUE, label="B1 Rep A", edgecolor="white")
        ax.bar(x + w, b1b_vals, width=w, color=C_GREEN, label="B1 Rep B", edgecolor="white")
        ax.axhline(thresh, color=C_RED, ls="--", lw=1.4, label=f"Ngưỡng {thresh:.0f}%")
        ax.set_xticks(x)
        ax.set_xticklabels([lbl for *_, lbl in combos], fontsize=8.5)
        ax.set_ylim(0, 126)
        ax.set_ylabel("Độ nhạy vượt Q95 (%)", fontsize=9.5)
        ax.set_title(title, fontsize=10.5, pad=8)
        ax.grid(True, axis="y", ls="--", alpha=0.35)
        ax.legend(loc="upper left", ncol=2, fontsize=7.6, frameon=True)

    ax = axes[2]
    a1_auc_mean, a1_auc_lo, a1_auc_hi = [], [], []
    b1a_auc_mean, b1a_auc_lo, b1a_auc_hi = [], [], []
    b1b_auc_mean, b1b_auc_lo, b1b_auc_hi = [], [], []
    for sid, tid, fam, _ in combos:
        v_a1 = [float(a1_map[(tid, fam, f"bucket_{b}")]["auroc_sed_mean"]) for b in range(3)]
        v_b1a = [b1_cells[f"{sid}/{fam}/A/auc/{b}"][0] for b in range(3)]
        v_b1b = [b1_cells[f"{sid}/{fam}/B/auc/{b}"][0] for b in range(3)]
        for arr, m_l, lo_l, hi_l in [
            (v_a1, a1_auc_mean, a1_auc_lo, a1_auc_hi),
            (v_b1a, b1a_auc_mean, b1a_auc_lo, b1a_auc_hi),
            (v_b1b, b1b_auc_mean, b1b_auc_lo, b1b_auc_hi),
        ]:
            m = float(np.mean(arr))
            m_l.append(m)
            lo_l.append(m - min(arr))
            hi_l.append(max(arr) - m)

    ax.errorbar(
        x - 0.18,
        a1_auc_mean,
        yerr=[a1_auc_lo, a1_auc_hi],
        fmt="s",
        color=C_MUTED,
        capsize=3,
        ms=5.5,
        label="A1 (TB & dải 3 bậc)",
    )
    ax.errorbar(
        x,
        b1a_auc_mean,
        yerr=[b1a_auc_lo, b1a_auc_hi],
        fmt="o",
        color=C_BLUE,
        capsize=3,
        ms=5.5,
        label="B1 Rep A",
    )
    ax.errorbar(
        x + 0.18,
        b1b_auc_mean,
        yerr=[b1b_auc_lo, b1b_auc_hi],
        fmt="^",
        color=C_GREEN,
        capsize=3,
        ms=5.5,
        label="B1 Rep B",
    )
    ax.axhline(0.75, color=C_RED, ls="--", lw=1.4, label="Ngưỡng 0,75")
    ax.set_xticks(x)
    ax.set_xticklabels([lbl for *_, lbl in combos], fontsize=8.5)
    ax.set_ylim(0.66, 1.02)
    ax.set_ylabel("AUROC định vị (SED⁺)", fontsize=9.5)
    ax.set_title("(C) AUROC định vị theo bậc (ngưỡng ≥ 0,75)", fontsize=10.5, pad=8)
    ax.grid(True, axis="y", ls="--", alpha=0.35)
    ax.legend(loc="lower left", fontsize=7.8, frameon=True)

    fig.suptitle(
        "Hình 7 · Câu hỏi 2 (Độ nhạy & Định vị): A1 và B1 trên can thiệp liều 50%",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.93))
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_fig8_diagnostics_alignment_propagation(
    align_rows: list[dict[str, str]],
    tier_rows: list[dict[str, str]],
    out_path: Path,
) -> dict[str, Any]:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 4.8))

    arms = [
        ("invariant_retrain", "Học lại\ncùng KG"),
        ("growth_random", "Tăng trưởng\nngẫu nhiên"),
        ("growth_degree", "Tăng trưởng\nthiên lệch bậc"),
        ("intervened_random", "Can thiệp 50%\n(random)"),
        ("intervened_degree", "Can thiệp 50%\n(degree)"),
    ]
    ax_x = np.arange(len(arms))
    w = 0.34
    gap_means, gap_maxs = [], []
    hold_means, hold_maxs = [], []
    for arm_key, _ in arms:
        g_vals = [float(r["max_gap"]) for r in align_rows if r["arm"] == arm_key]
        h_vals = [float(r["max_hold_rel_frob"]) for r in align_rows if r["arm"] == arm_key]
        gap_means.append(float(np.mean(g_vals)))
        gap_maxs.append(float(np.max(g_vals)))
        hold_means.append(float(np.mean(h_vals)))
        hold_maxs.append(float(np.max(h_vals)))

    ax1.bar(ax_x - w / 2, gap_means, width=w, color=C_SKY, label="max_gap (TB 48 khối)", edgecolor="white")
    ax1.scatter(ax_x - w / 2, gap_maxs, color=C_BLUE, marker="D", s=26, zorder=4, label="max_gap (cực đại)")
    ax1.bar(ax_x + w / 2, hold_means, width=w, color=C_ORANGE, label="max_hold_rel_frob (TB)", edgecolor="white")
    ax1.scatter(
        ax_x + w / 2,
        hold_maxs,
        color=C_RED,
        marker="D",
        s=26,
        zorder=4,
        label="max_hold_rel_frob (cực đại)",
    )

    ax1.axhline(0.65, color=C_BLUE, ls="--", lw=1.2, label="Ngưỡng G3 gap ≤ 0,65")
    ax1.axhline(1.50, color=C_RED, ls="--", lw=1.2, label="Ngưỡng G3 hold ≤ 1,50")
    ax1.set_xticks(ax_x)
    ax1.set_xticklabels([lbl for _, lbl in arms], fontsize=8.3)
    ax1.set_ylim(0, 1.65)
    ax1.set_ylabel("Sai số Frobenius tương đối", fontsize=9.5)
    ax1.set_title("(A) Chẩn đoán căn chỉnh Procrustes 5-fold (A1, 240 tổ hợp)", fontsize=10.5, pad=8)
    ax1.grid(True, axis="y", ls="--", alpha=0.35)
    ax1.legend(loc="upper left", fontsize=7.6, ncol=2, frameon=True)

    # Panel B: 5-tier propagation across ALL 96 A1 blocks and ALL 192 B1 blocks
    a1_means: dict[str, float] = {}
    for t in TIERS_ORDER:
        vals = [float(r["q95_rate"]) for r in tier_rows if r["tier"] == t]
        a1_means[t] = float(np.mean(vals)) if vals else 0.0

    b1_dir = ROOT / "outputs/b1_dev_screen_20261215_v1"
    npz_paths = sorted(b1_dir.glob("*.npz"))
    b1_tier_rates: dict[str, list[float]] = {t: [] for t in TIERS_ORDER}
    for npz_path in npz_paths:
        with np.load(npz_path, allow_pickle=False) as f:
            meta = json.loads(str(f["meta"]))
            pos = f["positive"]
            tiers = np.asarray(meta["tiers"])
            for t in TIERS_ORDER:
                mask = tiers == t
                if np.any(mask):
                    b1_tier_rates[t].append(float(np.mean(pos[mask, 4])))

    b1_means = {t: (float(np.mean(b1_tier_rates[t])) if b1_tier_rates[t] else 0.0) for t in TIERS_ORDER}
    b1_counts = {t: len(b1_tier_rates[t]) for t in TIERS_ORDER}

    tx = np.arange(len(TIERS_ORDER))
    tw = 0.34
    ax2.bar(
        tx - tw / 2,
        [a1_means[t] * 100.0 for t in TIERS_ORDER],
        width=tw,
        color=C_MUTED,
        label="A1 (TB 96 khối)",
        edgecolor="white",
    )
    ax2.bar(
        tx + tw / 2,
        [b1_means[t] * 100.0 for t in TIERS_ORDER],
        width=tw,
        color=C_GREEN,
        label=f"B1 (TB {len(npz_paths)} khối)",
        edgecolor="white",
    )
    ax2.axhline(9.0, color=C_RED, ls="--", lw=1.2, label="Ngưỡng nhóm xa ≤ 9%")
    ax2.set_xticks(tx)
    ax2.set_xticklabels([TIER_LABELS[t] for t in TIERS_ORDER], fontsize=8.0)
    ax2.set_ylim(0, 108)
    ax2.set_ylabel("Tỷ lệ vượt Q95 (%)", fontsize=9.5)
    ax2.set_title("(B) Lan truyền tín hiệu qua 5 tầng cấu trúc KG (A1 vs B1)", fontsize=10.5, pad=8)
    ax2.grid(True, axis="y", ls="--", alpha=0.35)
    ax2.legend(loc="upper right", fontsize=8.2, frameon=True)

    fig.suptitle(
        "Hình 8 · Chẩn đoán căn chỉnh Procrustes và lan truyền tín hiệu can thiệp qua 5 tầng cấu trúc",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.93))
    fig.savefig(out_path, dpi=200)
    plt.close(fig)

    return {
        "n_b1_blocks": len(npz_paths),
        "a1_means": a1_means,
        "b1_means": b1_means,
        "b1_counts": b1_counts,
    }


def img_to_b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def build_html(
    *,
    m1_dev: dict[str, Any],
    m1_prod: dict[str, Any],
    neg_rows: list[dict[str, str]],
    a1_g1: list[dict[str, str]],
    a1_g2: list[dict[str, str]],
    a1_wfe: list[dict[str, str]],
    a1_cross: list[dict[str, str]],
    b1_sum: dict[str, Any],
    b1_audit: dict[str, Any],
    loss_sum: dict[str, Any],
    lp_sum: dict[str, Any],
    g2_report: dict[str, Any],
    prop_stats: dict[str, Any],
    figs: dict[str, Path],
) -> str:
    # Question 1 table (invariant_retrain, growth_random, growth_degree delta_mean)
    q1_rows_html = []
    for sid, tid in TRANSITIONS:
        for cname, clabel in [
            ("invariant_retrain", "Học lại cùng KG"),
            ("growth_random", "Tăng trưởng ngẫu nhiên"),
            ("growth_degree", "Tăng trưởng thiên lệch bậc"),
        ]:
            vals = []
            for b_idx in range(3):
                arr = [
                    float(r["delta_mean"])
                    for r in neg_rows
                    if r["transition"] == tid and r["control"] == cname and r["bucket"] == f"bucket_{b_idx}"
                ]
                vals.append(float(np.mean(arr)))
            ratio = vals[0] / vals[2] if vals[2] > 0 else 0.0
            q1_rows_html.append(
                f"<tr><td><strong>{sid}</strong> ({tid})</td><td>{clabel}</td>"
                f"<td class='num'>{fmt_num(vals[0], 4)}</td><td class='num'>{fmt_num(vals[1], 4)}</td>"
                f"<td class='num'>{fmt_num(vals[2], 4)}</td><td class='num'>{fmt_num(ratio, 2)}×</td></tr>"
            )

    # Loss replay table
    loss_rows_html = []
    for r in loss_sum["runs"]:
        loss_rows_html.append(
            f"<tr><td><strong>{r['snapshot_id']}</strong></td><td class='num'>{r['seed']}</td>"
            f"<td class='num'>{fmt_int(r['nodes'])} / {fmt_int(r['edges'])}</td>"
            f"<td class='num'>{fmt_num(r['loss_ep1'], 4)}</td><td class='num'>{fmt_num(r['loss_ep100'], 4)}</td>"
            f"<td class='num'>{fmt_num(r['loss_ep200'], 4)}</td><td class='num'>{fmt_num(r['loss_ep300'], 4)}</td>"
            f"<td class='num'>{fmt_num(r['loss_ep400'], 4)}</td><td class='num'>0,0</td></tr>"
        )

    # Link Prediction (5-fold CV) table
    lp_rows_html = []
    lp_peaks: dict[str, tuple[int, float]] = {}
    for sid in ("T01", "T02", "T05"):
        s = lp_sum["snapshots"][sid]
        lc = s["learning_curve_mrr"]
        peak_ep = max(lc.keys(), key=lambda ep: float(lc[ep]["mean"]))
        peak_val = float(lc[peak_ep]["mean"])
        lp_peaks[sid] = (int(peak_ep), peak_val)
        tm = s["transe_l2"]["mrr"]
        h1 = s["transe_l2"]["hits1"]["mean"]
        h3 = s["transe_l2"]["hits3"]["mean"]
        h10 = s["transe_l2"]["hits10"]["mean"]
        fm = s["frequency_baseline"]["mrr"]
        rand_v = float(s["random_baseline_mrr"])
        ratio = float(s["beats_random_ratio"])
        verdict = "Vượt CI 95%" if s["beats_frequency_ci95"] else "INCONCLUSIVE"
        lp_rows_html.append(
            f"<tr><td><strong>{sid}</strong><br><span class='ci'>{fmt_int(s['n_entities'])} nút · {fmt_int(s['n_triples'])} cạnh</span></td>"
            f"<td class='num'>{fmt_int(s['n_held_out'])}</td>"
            f"<td class='num'><strong>{fmt_num(tm['mean'], 4)}</strong><br><span class='ci'>[{fmt_num(tm['ci95_lo'], 4)}, {fmt_num(tm['ci95_hi'], 4)}]</span></td>"
            f"<td class='num'>{fmt_num(peak_val, 4)}<br><span class='ci'>ep {peak_ep}</span></td>"
            f"<td class='num'>{pct(h1, 1)} / {pct(h3, 1)} / {pct(h10, 1)}</td>"
            f"<td class='num'>{fmt_num(fm['mean'], 4)}<br><span class='ci'>[{fmt_num(fm['ci95_lo'], 4)}, {fmt_num(fm['ci95_hi'], 4)}]</span></td>"
            f"<td class='num'>{fmt_num(rand_v, 4)}<br><span class='ci'>({fmt_num(ratio, 1)}×)</span></td>"
            f"<td>{badge(verdict)}</td></tr>"
        )

    # Calibration comparison table (A1 vs B1 Rep A & B)
    a1_g1_map = {
        (r["scope"], r["control"], r["bucket"]): r
        for r in a1_g1
        if r["scope"] in {"T01->T02", "T02->T03", "T05->T06"}
    }
    b1_cells = b1_sum["cells"]
    cal_rows_html = []
    for sid, tid in TRANSITIONS:
        for fam, a1_ctrl in (("random", "growth_random"), ("degree", "growth_degree")):
            for b_idx in range(3):
                ra = a1_g1_map[(tid, a1_ctrl, f"bucket_{b_idx}")]
                a1_p = float(ra["p_hat"])
                a1_lo = float(ra["ci_low"]) if ra["ci_low"] else None
                a1_hi = float(ra["ci_high"]) if ra["ci_high"] else None
                a1_st = (
                    "CLEAR_FAIL"
                    if ra["clear_fail_disjoint"] == "True"
                    else ("INSIDE" if ra["inside_02_09"] == "True" else "INCONCLUSIVE")
                )

                ba = b1_cells[f"{sid}/{fam}/A/cal/{b_idx}"]
                bb = b1_cells[f"{sid}/{fam}/B/cal/{b_idx}"]
                row_cls = " class='row-fail'" if (ba[3] == "CLEAR_FAIL" or bb[3] == "CLEAR_FAIL") else ""
                cal_rows_html.append(
                    f"<tr{row_cls}><td>{tid}</td><td>{fam}</td><td>{BUCKET_LABELS[b_idx]}</td>"
                    f"<td class='num'>{pct(a1_p)} <span class='ci'>{fmt_ci_pct(a1_lo, a1_hi)}</span> {badge(a1_st)}</td>"
                    f"<td class='num'>{pct(ba[0])} <span class='ci'>{fmt_ci_pct(ba[1], ba[2])}</span> {badge(ba[3])}</td>"
                    f"<td class='num'>{pct(bb[0])} <span class='ci'>{fmt_ci_pct(bb[1], bb[2])}</span> {badge(bb[3])}</td></tr>"
                )

    # Detection & AUROC comparison table
    a1_g2_map = {(r["transition"], r["family"], r["stratum"]): r for r in a1_g2}
    det_rows_html = []
    for sid, tid in TRANSITIONS:
        for fam in ("random", "degree"):
            ra_all = a1_g2_map[(tid, fam, "all")]
            ra_hub = a1_g2_map[(tid, fam, "bucket_2")]
            a1_auc_min = min(float(a1_g2_map[(tid, fam, f"bucket_{b}")]["auroc_sed_mean"]) for b in range(3))
            a1_auc_max = max(float(a1_g2_map[(tid, fam, f"bucket_{b}")]["auroc_sed_mean"]) for b in range(3))

            b1a_all = b1_cells[f"{sid}/{fam}/A/sens/-1"][0]
            b1b_all = b1_cells[f"{sid}/{fam}/B/sens/-1"][0]
            b1a_hub = b1_cells[f"{sid}/{fam}/A/sens/2"][0]
            b1b_hub = b1_cells[f"{sid}/{fam}/B/sens/2"][0]
            b1_auc_vals = [b1_cells[f"{sid}/{fam}/{rep}/auc/{b}"][0] for rep in ("A", "B") for b in range(3)]

            det_rows_html.append(
                f"<tr><td><strong>{tid}</strong></td><td>{fam}</td>"
                f"<td class='num'>{pct(float(ra_all['sens_q95_mean']))}</td>"
                f"<td class='num'><strong>{pct(b1a_all)} / {pct(b1b_all)}</strong></td>"
                f"<td class='num'>{pct(float(ra_hub['sens_q95_mean']))}</td>"
                f"<td class='num'><strong>{pct(b1a_hub)} / {pct(b1b_hub)}</strong></td>"
                f"<td class='num'>{fmt_num(a1_auc_min, 3)}–{fmt_num(a1_auc_max, 3)}</td>"
                f"<td class='num'><strong>{fmt_num(min(b1_auc_vals), 3)}–{fmt_num(max(b1_auc_vals), 3)}</strong></td></tr>"
            )

    # Panel reliability table (A1 real Dev)
    wfe_rows_html = []
    for r in a1_wfe:
        wfe_rows_html.append(
            f"<tr><td><code>{r['metric']}</code></td><td>Rep {r['replica']}</td>"
            f"<td class='num'>{r['zero_panel_rows']} / {r['n_panel_rows']}</td>"
            f"<td class='num'>{pct(float(r['changed_fraction']))}</td>"
            f"<td class='num'>{fmt_num(float(r['top4_share']) * 100.0, 1)}%</td>"
            f"<td class='num'>{fmt_num(float(r['rho_within_fe']), 4)}</td></tr>"
        )

    cross_sed = [float(r["rho_cross_degree"]) for r in a1_cross if r["metric"] == "sed_plus"]
    cross_r = [float(r["rho_cross_degree"]) for r in a1_cross if r["metric"] == "r"]

    dev_t10 = m1_dev["snapshots"][-1]
    prod_t10 = m1_prod["snapshots"][-1]
    b1_hours = b1_audit["total_block_elapsed_seconds"] / 3600.0
    pa_t10 = g2_report["pool_a_primary"]["t10_canonical_kg"]
    pa_ht = g2_report["pool_a_primary"]["t10_canonical_kg_ht"]
    pa_s412 = g2_report["pool_a_primary"]["s412_all_core8rel"]
    pb_t10 = g2_report["pool_b_only_targeted"]["t10_canonical_kg"]

    a1_prop = prop_stats["a1_means"]
    b1_prop = prop_stats["b1_means"]
    b1_prop_n = prop_stats["b1_counts"]

    b64 = {k: img_to_b64(p) for k, p in figs.items()}

    doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Báo cáo tiến độ Phạm vi C · Độ trôi biểu diễn và nhiễu huấn luyện lại trên KG tiến hóa</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --card: #ffffff;
      --ink: #0f172a;
      --muted: #475569;
      --border: #e2e8f0;
      --accent: #0072b2;
      --accent-soft: #eff6ff;
      --green: #047857;
      --green-bg: #ecfdf5;
      --red: #b91c1c;
      --red-bg: #fef2f2;
      --amber: #b45309;
      --amber-bg: #fffbeb;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.65;
      font-size: 15px;
    }}
    .layout {{
      display: grid;
      grid-template-columns: 250px minmax(0, 1fr);
      max-width: 1420px;
      margin: 0 auto;
      gap: 28px;
      padding: 24px 28px 64px;
    }}
    nav.toc {{
      position: sticky;
      top: 20px;
      align-self: start;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 16px;
      font-size: 13.5px;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    }}
    nav.toc h3 {{
      margin: 0 0 10px;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
    }}
    nav.toc a {{
      display: block;
      color: var(--ink);
      text-decoration: none;
      padding: 5px 8px;
      border-radius: 6px;
      margin-bottom: 2px;
    }}
    nav.toc a:hover {{
      background: var(--accent-soft);
      color: var(--accent);
    }}
    main {{ min-width: 0; }}
    header.hero {{
      background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
      color: #f8fafc;
      border-radius: 14px;
      padding: 30px 34px;
      margin-bottom: 24px;
      box-shadow: 0 4px 16px rgba(15, 23, 42, 0.12);
    }}
    header.hero .eyebrow {{
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #93c5fd;
      margin-bottom: 8px;
      font-weight: 600;
    }}
    header.hero h1 {{
      margin: 0 0 8px;
      font-size: 26px;
      line-height: 1.28;
    }}
    header.hero .subtitle {{
      margin: 0 0 16px;
      font-style: italic;
      color: #cbd5e1;
      font-size: 15px;
    }}
    header.hero .meta-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px 18px;
      font-size: 13px;
      color: #e2e8f0;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px;
      margin: 18px 0 24px;
    }}
    .kpi {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 15px 16px;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
    }}
    .kpi .label {{
      font-size: 12px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
      margin-bottom: 4px;
    }}
    .kpi .value {{
      font-size: 21px;
      font-weight: 700;
      color: var(--ink);
      margin-bottom: 4px;
    }}
    .kpi .sub {{
      font-size: 12.5px;
      color: var(--muted);
    }}
    section {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 24px 28px;
      margin-bottom: 22px;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
    }}
    h2 {{
      margin: 0 0 14px;
      font-size: 20px;
      color: #0f172a;
      border-bottom: 2px solid #e2e8f0;
      padding-bottom: 8px;
    }}
    h3 {{
      margin: 20px 0 10px;
      font-size: 16px;
      color: #1e293b;
    }}
    p {{ margin: 0 0 12px; }}
    ul, ol {{ margin: 0 0 14px; padding-left: 22px; }}
    li {{ margin-bottom: 6px; }}
    .callout {{
      border-left: 4px solid var(--accent);
      background: var(--accent-soft);
      padding: 14px 16px;
      border-radius: 0 8px 8px 0;
      margin: 14px 0 18px;
    }}
    .callout.warn {{
      border-left-color: var(--amber);
      background: var(--amber-bg);
    }}
    .callout.danger {{
      border-left-color: var(--red);
      background: var(--red-bg);
    }}
    .callout.success {{
      border-left-color: var(--green);
      background: var(--green-bg);
    }}
    .table-wrap {{
      overflow-x: auto;
      margin: 14px 0 18px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13.5px;
    }}
    th, td {{
      padding: 8px 10px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      vertical-align: top;
    }}
    th {{
      background: #f1f5f9;
      font-weight: 600;
      color: #1e293b;
      white-space: nowrap;
    }}
    td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    tbody tr:nth-child(even) {{ background: #f8fafc; }}
    tbody tr.row-fail {{ background: #fef2f2; }}
    .ci {{ color: var(--muted); font-size: 12px; }}
    .badge {{
      display: inline-block;
      padding: 2px 7px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.02em;
      vertical-align: middle;
    }}
    .badge-green {{ background: #d1fae5; color: #065f46; }}
    .badge-blue {{ background: #dbeafe; color: #1e40af; }}
    .badge-red {{ background: #fee2e2; color: #991b1b; }}
    .badge-amber {{ background: #fef3c7; color: #92400e; }}
    .badge-gray {{ background: #e2e8f0; color: #334155; }}
    figure {{
      margin: 18px 0 22px;
      padding: 12px;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: #ffffff;
      text-align: center;
    }}
    figure img {{
      max-width: 100%;
      height: auto;
      display: block;
      margin: 0 auto;
    }}
    figcaption {{
      margin-top: 10px;
      font-size: 13px;
      color: var(--muted);
      text-align: left;
      line-height: 1.5;
    }}
    code {{
      background: #f1f5f9;
      padding: 1px 5px;
      border-radius: 4px;
      font-family: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", Menlo, monospace;
      font-size: 12.5px;
    }}
    pre {{
      background: #0f172a;
      color: #e2e8f0;
      padding: 14px 16px;
      border-radius: 8px;
      overflow-x: auto;
      font-size: 12.5px;
      line-height: 1.5;
    }}
    details {{
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 14px;
      margin: 12px 0;
      background: #f8fafc;
    }}
    summary {{
      cursor: pointer;
      font-weight: 600;
      color: #1e293b;
    }}
    .lede {{
      margin: 12px 0 14px;
      color: #e2e8f0;
      font-size: 14.5px;
      line-height: 1.6;
      max-width: 84ch;
    }}
    details.explain {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px 20px;
      margin: 0 0 22px;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
    }}
    details.explain > summary {{
      font-size: 15.5px;
      color: #0f172a;
    }}
    details.explain > summary span {{
      font-weight: 400;
      color: var(--muted);
      font-size: 13px;
      margin-left: 6px;
    }}
    .glossary-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 14px;
      margin-top: 14px;
    }}
    .glossary-card {{
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      font-size: 13.5px;
    }}
    .glossary-card h4 {{
      margin: 0 0 8px;
      font-size: 14px;
      color: #0f172a;
      border-bottom: 1px solid var(--border);
      padding-bottom: 5px;
    }}
    .glossary-card ul {{
      margin: 0;
      padding-left: 18px;
    }}
    .glossary-card li {{
      margin-bottom: 5px;
    }}
    @media (max-width: 980px) {{
      .layout {{ grid-template-columns: 1fr; padding: 14px; }}
      nav.toc {{ position: static; }}
    }}
    @media print {{
      .layout {{ display: block; padding: 0; }}
      nav.toc {{ display: none; }}
      section, figure {{ break-inside: avoid; box-shadow: none; }}
      header.hero {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    }}
  </style>
</head>
<body>
<div class="layout">
  <nav class="toc">
    <h3>Mục lục Báo cáo C</h3>
    <a href="#glossary">Từ điển ký hiệu</a>
    <a href="#sec1">1. Dự án đang ở đâu?</a>
    <a href="#sec2">2. Khác gì so với báo cáo cũ?</a>
    <a href="#sec3">3. Dữ liệu M1 &amp; chấm G2</a>
    <a href="#sec4">4. Cách đo M2 &amp; chất lượng TransE</a>
    <a href="#sec5">5. Câu hỏi 1: Nhiễu theo bậc</a>
    <a href="#sec6">6. Câu hỏi 2: Hiệu chuẩn &amp; độ nhạy</a>
    <a href="#sec7">7. Căn chỉnh, lan truyền &amp; Panel</a>
    <a href="#sec8">8. Lỗi M2-B1-001, chi phí &amp; tái lập</a>
  </nav>

  <main>
    <header class="hero">
      <div class="eyebrow">Báo cáo tiến độ Phạm vi C · Cập nhật 20/12/2026</div>
      <h1>Độ trôi biểu diễn và nhiễu huấn luyện lại trên Đồ thị Tri thức Tiến hóa</h1>
      <div class="subtitle">An Empirical Study of Representation Drift and Retraining Noise in Evolving Knowledge Graphs</div>
      <p class="lede">
        Đề tài dựng một đồ thị tri thức từ tin công nghệ tiếng Việt qua 10 mốc thời gian (<code>T01</code>–<code>T10</code>):
        mỗi công ty, nhân vật hay sản phẩm là một nút; mỗi quan hệ còn hiệu lực là một cạnh. Ở từng mốc, mô hình
        <strong>TransE-L2</strong> học cho mỗi thực thể một vector. Hai câu hỏi cốt lõi của báo cáo này là:
        khi học lại trên cùng dữ liệu, vector dao động ngẫu nhiên (<em>nhiễu</em>) nhiều tới đâu theo số cạnh của thực thể;
        và khi đồ thị lớn lên, phép đo có tách được thay đổi thật khỏi nhiễu hay không.
      </p>
      <div class="meta-row">
        <span><strong>Phạm vi hoạt động:</strong> Dữ liệu/KG (M1) và Đo độ trôi trên dữ liệu phát triển (M2)</span>
        <span><strong>Mô hình gốc:</strong> TransE-L2 (64 chiều, 400 epoch, 3 seed 13/37/101)</span>
        <span><strong>Chứng nhận Production:</strong> Chưa cấp (<code>certified = false</code>)</span>
      </div>
    </header>

    <div class="kpi-grid">
      <div class="kpi">
        <div class="label">Dữ liệu chính thức (M1 · G1 đạt)</div>
        <div class="value">{fmt_int(prod_t10['nodes_verified'])} nút · {fmt_int(prod_t10['edges_verified'])} cạnh (mốc T10)</div>
        <div class="sub">{fmt_int(m1_prod['edges'])} lượt cạnh qua 10 mốc · Khớp Neo4j 10/10 {badge("PASS")} · G1 {badge("PASS")}</div>
      </div>
      <div class="kpi">
        <div class="label">Chấm chất lượng (G2 · 1 người chấm)</div>
        <div class="value">Chính xác {pct(pa_ht['precision_ht'])} · Phủ {pct(pa_ht['recall_ht'])}</div>
        <div class="sub">{badge("EXECUTED")} (99 bài + 122 mục) · Chờ người thứ 2 phân xử 54 đơn vị</div>
      </div>
      <div class="kpi">
        <div class="label">Thử nghiệm phép đo (M2 trên Dev)</div>
        <div class="value">A1 và B1 đều trượt sàng lọc</div>
        <div class="sub">A1 (894 lượt): trượt cả 2 cổng · B1 (8.640 lượt): nhạy 84–100%, trượt 7 ô hiệu chuẩn</div>
      </div>
      <div class="kpi">
        <div class="label">Chứng nhận &amp; Cổng kế tiếp</div>
        <div class="value">Chưa chứng nhận (false)</div>
        <div class="sub">Loss 9/9 trùng từng bit · LP Dev MRR 0,41–0,54 · Đã vá <code>M2-B1-001</code> · G2, G3 còn đóng</div>
      </div>
    </div>

    <details class="explain" id="glossary" open>
      <summary>Từ điển ký hiệu &amp; Cách đọc nhanh báo cáo <span>dành cho người đọc lần đầu — bấm để thu gọn</span></summary>
      <div class="glossary-grid">
        <div class="glossary-card">
          <h4>1. Các phần việc (Mô-đun &amp; Phạm vi)</h4>
          <ul>
            <li><strong>M1 (Dữ liệu &amp; Đồ thị tri thức):</strong> Thu thập bài báo, trích xuất mệnh đề, gắn ngày công khai, dựng 10 mốc đồ thị Parquet và đối chiếu với Neo4j.</li>
            <li><strong>M2 (Mô hình &amp; Đo độ trôi):</strong> Huấn luyện TransE-L2, xoay căn chỉnh không gian vector và kiểm tra xem phép đo có tách được thay đổi thật khỏi nhiễu học lại không.</li>
            <li><strong>M3 &amp; M4 (tạm gác):</strong> Tìm đường suy luận / kiểm toán ngữ nghĩa (M3); hỏi đáp đa bước (QA) và kiểm định giả thuyết <code>H1, H2, H3a</code> (M4).</li>
            <li><strong>Phạm vi C (<code>AMEND-2026-008</code>):</strong> Bản báo cáo rút gọn hiện tại, chỉ chốt M1 và M2. <strong>Phương án B</strong> (chỉ mở sau C nếu còn thời gian) là phần hỏi đáp mô tả — <em>khác hoàn toàn</em> với tên thí nghiệm <code>B1/B2</code> ở M2.</li>
            <li><strong>Dev / Production / locked_test:</strong> <code>Dev</code> là tập dữ liệu phát triển dùng để thử phép đo (A1, B1); <code>Production</code> là tập chính thức lớn hơn đã qua kiểm tra M1; <code>locked_test</code> là tập cất riêng chỉ mở một lần ở cuối dự án.</li>
          </ul>
        </div>
        <div class="glossary-card">
          <h4>2. Cổng kiểm duyệt (G1–G5, W7–W8) &amp; Mức xác minh</h4>
          <ul>
            <li><strong>G1 (Toàn vẹn thời gian):</strong> Bảo đảm không lọt tin tương lai, dữ liệu Parquet khớp Neo4j và dựng lại ra đúng từng bit.</li>
            <li><strong>G2 (Chất lượng dữ liệu):</strong> Người chấm đọc bài báo gốc để đo độ chính xác (Precision), độ phủ (Recall) và kiểm tra lỗi trích xuất/lọc.</li>
            <li><strong>G3 (Phép đo M2):</strong> Chứng nhận mô hình học đạt, phép xoay căn chỉnh hợp lệ và phép đo độ trôi đạt cả hiệu chuẩn lẫn độ nhạy.</li>
            <li><strong>G4, G5, W7, W8:</strong> Cổng cho bộ câu hỏi QA (G4), mô-đun hỗ trợ (G5), đóng băng thiết kế (W7) và chạy một lần trên tập khóa (W8) — đều đang đóng trong Phạm vi C.</li>
            <li><strong>4 mức xác minh:</strong> <code>IMPLEMENTED</code> (đã viết mã) → <code>TESTED</code> (qua kiểm thử tự động) → <code>EXECUTED</code> (đã chạy trên dữ liệu thật) → <code>VERIFIED</code> (đã kiểm chứng độc lập lại tệp kết quả).</li>
          </ul>
        </div>
        <div class="glossary-card">
          <h4>3. Hai phương án đo M2 (A1, B1) và B2</h4>
          <ul>
            <li><strong>A1 (Phương án gốc — nền cùng mốc <code>within6</code>):</strong> Mỗi lần học dùng luồng ngẫu nhiên riêng, rồi lấy độ lệch giữa 6 cặp khác seed <em>trong cùng một mốc thời gian</em> làm mốc nhiễu chuẩn.</li>
            <li><strong>B1 (Ghép ngẫu nhiên có kiểm soát — <code>CRN</code> + nền tăng trưởng rời):</strong> Ghép cùng khởi tạo theo mã thực thể và cùng luồng rút mẫu giữa hai đầu so sánh để giảm nhiễu kỹ thuật, đồng thời dùng 6 đồ thị <em>tăng trưởng rời độc lập</em> (thêm nút/cạnh mới không đụng nút cũ) làm mốc nhiễu chuẩn.</li>
            <li><strong>B2 (chưa chạy):</strong> Hướng hiệu chỉnh bằng Empirical Bayes, nằm ngoài Phạm vi C.</li>
          </ul>
        </div>
        <div class="glossary-card">
          <h4>4. Thước đo, quy tắc &amp; nhãn phán quyết</h4>
          <ul>
            <li><strong>Bậc &amp; Hub:</strong> Số cạnh nối vào thực thể; nhóm <code>Hub</code> là thực thể có từ 6 cạnh trở lên.</li>
            <li><strong>δ, Q95, r, SED⁺, LTO, AUROC:</strong> <code>δ</code> là khoảng cách dịch chuyển <code>1 − cosine</code> sau khi xoay Procrustes 5 phần; <code>Q95</code> là phân vị 95% của nền nhiễu (vượt <code>Q95</code> là bị gắn cờ trôi); <code>r = δ − trung vị nền</code>; <code>SED⁺</code> là phần dương của <code>r</code> chia cho độ phân tán <code>MAD</code>; <code>LTO</code> là bỏ chính thực thể đang xét khỏi tập tham chiếu; <code>AUROC</code> đo khả năng xếp thực thể bị sửa cạnh lên trên thực thể đứng yên (0,5 là đoán bừa, 1,0 là tách tuyệt đối).</li>
            <li><strong>MRR &amp; Hits@k (kiểm tra chất lượng học TransE):</strong> Ẩn một phần cạnh khỏi tập học, rồi để mô hình xếp hạng đáp án đúng trong toàn bộ thực thể (đã lọc các cạnh đúng khác). <code>MRR</code> là trung bình nghịch đảo thứ hạng (gần 1 là đứng đầu); <code>Hits@k</code> là tỷ lệ đáp án đúng lọt vào top <em>k</em>.</li>
            <li><strong>INSIDE / INCONCLUSIVE / CLEAR_FAIL:</strong> Khoảng tin cậy 95% nằm trọn trong vùng đạt <code>[2%, 9%]</code> (<code>INSIDE</code>), còn cắt biên chưa đủ chắc (<code>INCONCLUSIVE</code>), hoặc nằm tách hẳn ngoài vùng đạt (<code>CLEAR_FAIL</code> — trượt chắc chắn).</li>
            <li><strong>P_HT / R_HT, D19, 3B-1, M2-B1-001:</strong> <code>P_HT/R_HT</code> là Precision/Recall có trọng số Horvitz–Thompson suy rộng từ 80 bài mẫu ra 2.603 bài; <code>D19</code> là quyết định giữ 8 quan hệ cốt lõi; <code>3B-1</code> là quy tắc lọc cạnh hiệu lực; <code>M2-B1-001</code> là mã lỗi bất định đa tiến trình trên nhánh đối chứng dương <code>6_positive</code> của B1 (đã vá).</li>
          </ul>
        </div>
      </div>
    </details>

    <section id="sec1">
      <h2>1. Dự án đang ở đâu? (20/12/2026)</h2>
      <p>
        Từ ngày 15/12/2026, dự án chốt chạy theo <strong>Phạm vi C</strong> (<code>AMEND-2026-008</code>, <code>docs/SCOPE_C.md</code>),
        tập trung giải quyết hai phần gốc là chất lượng dữ liệu (<strong>M1</strong>) và tính hợp lệ của phép đo độ trôi (<strong>M2</strong>).
        Phần hỏi đáp đa bước mô tả (Phương án B) chỉ mở sau khi đóng C nếu còn thời gian; M3, kiểm định giả thuyết H1/H2/H3a, B2 và tập khóa
        <code>data/locked_test/</code> đều tạm dừng.
      </p>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Hạng mục</th>
              <th>Bộ dữ liệu</th>
              <th>Quy mô đã chạy</th>
              <th>Mức xác minh</th>
              <th>Kết quả &amp; Điểm chặn hiện tại</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>M1 · Chấm mù 4.13 &amp; Đối chiếu 4.18</strong></td>
              <td>Production (<code>m1_s418_production_20261214</code>)</td>
              <td>10 mốc · T10: {fmt_int(prod_t10['nodes_verified'])} nút, {fmt_int(prod_t10['edges_verified'])} cạnh ({fmt_int(m1_prod['edges'])} lượt cạnh)</td>
              <td>{badge("VERIFIED")}</td>
              <td>Chấm mù Stage 4.13 đạt độ chính xác <code>P_HT = 80,16%</code>; đối chiếu Parquet–Neo4j khớp 10/10 mốc (0 thiếu, 0 thừa).</td>
            </tr>
            <tr>
              <td><strong>M1 · Cổng G1 (Toàn vẹn thời gian)</strong></td>
              <td>Production (<code>g1_prod_v1</code>)</td>
              <td>10.783 bản ghi FactVersion</td>
              <td>{badge("VERIFIED")}</td>
              <td>{badge("PASS")} 7/7 kiểm tra; dựng lại xuôi và ngược cho mã băm SHA-256 giống hệt.</td>
            </tr>
            <tr>
              <td><strong>M1 · Cổng G2 (Chất lượng dữ liệu)</strong></td>
              <td>Production (người chấm 1: <code>owner_v1</code>)</td>
              <td>99 bài báo gốc (426 bộ ba chuẩn) + 122 mục kiểm tra lỗi</td>
              <td>{badge("EXECUTED")} / {badge("TESTED")}</td>
              <td>Khung chính 80 bài (Pool A): độ chính xác <code>P_HT = {pct(pa_ht['precision_ht'])}</code>, độ phủ <code>R_HT = {pct(pa_ht['recall_ht'])}</code>. <strong>Đang chặn:</strong> chờ người chấm thứ 2 phân xử 54 đơn vị và khóa phụ lục ngưỡng số G2.</td>
            </tr>
            <tr>
              <td><strong>M2 · Phương án A1 (nền cùng mốc)</strong></td>
              <td>Dev (<code>m1_prod_dryrun_20261210</code>)</td>
              <td>894 lượt học · 10.800 fold (mốc T01, T02, T05)</td>
              <td>{badge("VERIFIED")}</td>
              <td>{badge("CLEAR_FAIL")} — trượt cả hiệu chuẩn (4 lỗi) lẫn độ nhạy phát hiện (10 lỗi).</td>
            </tr>
            <tr>
              <td><strong>M2 · Phương án B1 (ghép RNG + nền tăng trưởng)</strong></td>
              <td>Dev (<code>m1_prod_dryrun_20261210</code>)</td>
              <td>8.640 lượt học · 192 khối · 23.040 fold</td>
              <td>{badge("EXECUTED")} (Kiểm toán phụ {badge("PASS")})</td>
              <td>{badge("CLEAR_FAIL")} — độ nhạy đạt 84–100% nhưng trượt 7 ô hiệu chuẩn; chưa đánh giá trên panel câu hỏi thật.</td>
            </tr>
            <tr>
              <td><strong>M2 · Vá lỗi <code>M2-B1-001</code> &amp; Replay Loss</strong></td>
              <td>Dev <code>0_base</code> (T01, T02, T05)</td>
              <td>52 kiểm thử hồi quy · 9 lượt × 400 epoch</td>
              <td>Vá: {badge("IMPLEMENTED / TESTED")} · Loss: {badge("VERIFIED")}</td>
              <td>Đã vá lỗi sắp xếp <code>sorted(growing_rels)</code>; Ruff 0 lỗi; 9/9 lượt chạy lại trùng từng bit (<code>diff = 0,0</code>).</td>
            </tr>
            <tr>
              <td><strong>M2 · Chất lượng học TransE-L2 (5-fold CV)</strong></td>
              <td>Dev (<code>T01, T02, T05</code>)</td>
              <td>45 lượt học · 973 bộ ba ẩn (5 fold × 3 seed)</td>
              <td>{badge("EXECUTED")} / {badge("TESTED")}</td>
              <td>Filtered MRR đạt <strong>0,4115–0,5395</strong> (vượt hẳn CI 95% chuẩn tần suất 0,1145–0,1528 và gấp 25,5×–74,7× ngẫu nhiên). Không chứng nhận G3 vì hiệu chuẩn B1 vẫn trượt.</td>
            </tr>
            <tr>
              <td><strong>G3–G5, Phương án B (QA), M3, H1–H3a, W7/W8</strong></td>
              <td>Production / Locked</td>
              <td>Chưa mở trong Phạm vi C</td>
              <td>{badge("BLOCKED")}</td>
              <td>Chỉ xem xét sau khi đóng C và có phê duyệt riêng.</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="callout success">
        <strong>Trả lời Câu hỏi 1 (Nhiễu học lại theo số cạnh):</strong>
        Khi học lại trên cùng một đồ thị đứng yên với 3 seed (13, 37, 101) và xoay căn chỉnh bằng Procrustes 5 phần,
        nhóm <strong>bậc 0–2 dịch chuyển trung bình gấp 3,19× đến 3,96× nhóm Hub (≥6)</strong> trên cả ba mốc Dev
        (<code>T01</code>: 0,2032 so với 0,0638; <code>T02</code>: 0,2855 so với 0,0720; <code>T05</code>: 0,3077 so với 0,0859).
        Khi thêm một phần đồ thị rời mà không sửa cạnh cũ, mức dịch chuyển tăng ở mọi bậc. Vì vậy, lấy nhiễu trong cùng một mốc tĩnh (A1) sẽ lệch ngưỡng khi đồ thị lớn lên.
      </div>

      <div class="callout warn">
        <strong>Trả lời Câu hỏi 2 (Hiệu chuẩn và định vị khi đồ thị lớn lên — A1 vs B1):</strong>
        <ul>
          <li><strong>A1 (nền cùng mốc <code>within6</code>, tách luồng ngẫu nhiên):</strong> Trượt cả hai cổng. Hiệu chuẩn lệch mạnh ở <code>T02→T03</code> (bậc 3–5 lên 17,19%–21,56%, Hub tụt còn 0,27%) và độ nhạy khi sửa 50% cạnh chỉ đạt 18,75%–48,44% (nhóm Hub: 0,00%–21,88%).</li>
          <li><strong>B1 (ghép luồng ngẫu nhiên + 6 cặp nền tăng trưởng rời, 8.640 lượt):</strong> Nâng độ nhạy gộp lên <strong>84,38%–100,00%</strong>, độ nhạy Hub lên <strong>64,06%–100,00%</strong> và AUROC lên <strong>0,930–0,996</strong>. Tuy nhiên B1 vẫn <strong>trượt sàng lọc (<code>CLEAR_FAIL</code>)</strong> vì <strong>7/36 ô hiệu chuẩn</strong> nằm hẳn ngoài dải [2%, 9%]: 6 ô ở nhóm Hub (<code>T01/degree</code>: 17,31%–18,27%; cả 4 tổ hợp <code>T05</code>: 0,13%–0,39%) và 1 ô bậc 3–5 (<code>T02/random/A</code>: 0,63%).</li>
        </ul>
      </div>
    </section>

    <section id="sec2">
      <h2>2. Khác gì so với báo cáo cũ (v3.3)?</h2>
      <p>
        Báo cáo tiến độ cũ (<code>docs/index.html</code>, mốc 17–25/11/2026) chạy trên bộ dữ liệu <strong>v3.3</strong>.
        Bản đó vẫn được giữ lại để đối chiếu lịch sử, nhưng cả quy mô dữ liệu, bộ quan hệ, cổng kiểm chứng lẫn cách tổ chức thí nghiệm M2 đều đã đổi ở bản hiện tại.
      </p>

      <h3>2.1. So sánh dữ liệu và kết quả (v3.3 cũ vs Dev hiện tại vs Production 4.18)</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Tiêu chí</th>
              <th>Báo cáo cũ · v3.3 (<code>docs/index.html</code>, 11/2026)</th>
              <th>Dev hiện tại (<code>m1_prod_dryrun_20261210</code>)</th>
              <th>Production hiện tại (<code>m1_s418_production_20261214</code>)</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Nguồn tin &amp; số bài</strong></td>
              <td>2 báo (VnExpress, Tuổi Trẻ) · 994 bài</td>
              <td>1.717 bài (bản chạy thử 4.10–4.18)</td>
              <td>4 báo (VnExpress, Tuổi Trẻ, VietNamNet, GenK) · 3.126 bài</td>
            </tr>
            <tr>
              <td><strong>Bộ quan hệ (Ontology)</strong></td>
              <td>Ontology cũ (10 quan hệ; độ phủ kiểm định sau đó chỉ 59,2%–62,0%)</td>
              <td>Ontology 2.0 + bộ lọc <code>3B-1</code> (10 quan hệ, 0 cạnh <code>is_CEO_of</code>)</td>
              <td>Ontology 2.0 + <code>D19</code> 8 quan hệ cốt lõi + <code>3B-1</code> (loại <code>succeeded_by</code>, <code>version_of</code>)</td>
            </tr>
            <tr>
              <td><strong>Mệnh đề &amp; căn cứ ngày</strong></td>
              <td>1.803 mệnh đề (1.751 giữ lại: 880 Wayback / 871 ngày đăng; cách ly 2,9%)</td>
              <td>6.199 claim → 6.107 FactVersion (2.006 Wayback / 4.189 ngày đăng; cách ly 491)</td>
              <td>12.067 → 11.209 claim sạch (2.013 Wayback / 9.196 ngày đăng) → 10.783 auto-accept → 8.851 D19</td>
            </tr>
            <tr>
              <td><strong>Quy mô KG (T01 → T10)</strong></td>
              <td>151 nút / 113 cạnh → <strong>1.286 nút / 1.098 cạnh</strong> (27/04/2025 – 15/08/2026)</td>
              <td>296 nút / 291 cạnh → <strong>{fmt_int(dev_t10['nodes'])} nút / {fmt_int(dev_t10['edges'])} cạnh</strong> (~2,5× v3.3; 31/03/2025 – 29/08/2026)</td>
              <td>494 nút / 501 cạnh → <strong>{fmt_int(prod_t10['nodes_verified'])} nút / {fmt_int(prod_t10['edges_verified'])} cạnh</strong> (~3,6× nút, ~4,5× cạnh; {fmt_int(m1_prod['edges'])} lượt cạnh)</td>
            </tr>
            <tr>
              <td><strong>Mật độ &amp; nhóm bậc</strong></td>
              <td>Cạnh ít hơn nút ở mọi mốc (T10 trung bình ~1,7 cạnh/nút); ~90% thực thể chỉ có 1–2 cạnh</td>
              <td>Cạnh nhiều hơn nút từ T04; nhóm Hub (≥6) tại T01/T02/T05 vẫn dưới 50 (13 / 23 / 48)</td>
              <td>Cạnh nhiều hơn nút ngay từ T01 (501/494) tới T10 (4.978/4.686)</td>
            </tr>
            <tr>
              <td><strong>Schema, Neo4j &amp; G1/G2</strong></td>
              <td>9/17 bảng lệch quy định; đối chiếu Neo4j và G1/G2 bị chặn; mới chốt Ontology 2.0 (phủ 88,0% trên 60 bài)</td>
              <td>23/23 bảng khớp schema; đối chiếu Neo4j 10/10 PASS (bản chạy thử)</td>
              <td>23/23 bảng khớp schema; chấm mù 4.13 <code>P_HT = 80,16%</code> PASS; Neo4j 10/10 PASS; G1 PASS; G2 đơn người chấm xong 99 bài + 122 mục</td>
            </tr>
            <tr>
              <td><strong>Đo drift M2 &amp; QA/H1</strong></td>
              <td>30 lượt chính (400 epoch) + kiểm 300/500; chạy thẳng QA/H1 (404 dòng, 7 chuyển tiếp) → <strong>H1 không kiểm định được</strong> (<code>MDE_80 = 0,362</code>; 90,6% dòng <code>SED⁺ = 0</code>)</td>
              <td>Sàng lọc có đối chứng theo D6–D10 trên T01–T06: A1 (894 lượt) và B1 (8.640 lượt) đều trượt; kiểm tra dự đoán liên kết 5-fold trên T01/T02/T05 đạt MRR 0,4115–0,5395; chưa mở T07→T08 hay QA/H1</td>
              <td>Chưa chạy M2, QA hay H1 (G2 chưa đóng, G3 bị chặn)</td>
            </tr>
          </tbody>
        </table>
      </div>

      <h3>2.2. So sánh quy trình thực hiện (Workflow cũ → Quy trình hiện tại)</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Bước</th>
              <th>Cách làm ở báo cáo cũ (v3.3)</th>
              <th>Quy trình hiện tại (Phạm vi C)</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>1. Trình tự chạy</strong></td>
              <td>Chạy một mạch từ dữ liệu → TransE → đo drift → QA đa bước → hồi quy H1, rồi mới thấy phép đo không tách được nhiễu và H1 thiếu lực thống kê.</td>
              <td>Chặn theo từng chặng và từng cổng: M1 đi từng bước tách biệt (4.9 phân xử claim → 4.10 gắn ngày → 4.11 lọc vai trò → 4.12 lưu phiên bản → 4.13 chấm mù → 4.18 đối chiếu Neo4j → G1 → G2); M2 phải qua sàng lọc trên Dev trước khi chạm tới QA hay H1.</td>
            </tr>
            <tr>
              <td><strong>2. Kiểm soát dữ liệu M1</strong></td>
              <td>Đã sửa lỗi ngày Wayback/tòa soạn từ v3.1 sang v3.3, nhưng 9/17 bảng chưa khớp schema và chưa có phân xử claim hay đánh giá G2 trên Production.</td>
              <td>Mọi thay đổi ngữ nghĩa đều ghi nối tiếp vào <code>decisions/decision_log.jsonl</code>; phân xử đủ 1.073 claim ở Stage 4.9; khóa mẫu G2 bằng <code>sampling_lock.json</code> trước khi gán nhãn.</td>
            </tr>
            <tr>
              <td><strong>3. Kiểm định phép đo M2</strong></td>
              <td>Đo một lần trên 9 chuyển tiếp thực với nền <code>within6</code>; thử đối chứng dương toàn đồ thị trượt (10,0%–12,8%) rồi mới tách nhánh bậc ≥3 sau khi đã xem kết quả.</td>
              <td>Tiền đăng ký quy tắc D6–D10 trên 3 mốc Dev (T01, T02, T05), giữ kín T07→T08. Lặp 16 khối × 2 họ tăng trưởng × 2 replica, tính khoảng tin cậy theo cụm khối (Korn–Graubard Wilson), kiểm đồng thời hiệu chuẩn, độ nhạy và AUROC từng bậc.</td>
            </tr>
            <tr>
              <td><strong>4. Lưu vết &amp; kiểm toán</strong></td>
              <td>Lần chạy chính 30 mô hình chỉ lưu loss đầu/cuối (phải mượn đường loss từ lần dò cấu hình); 4/243 lần xoay Procrustes ở T01 E=500 trượt điều kiện hạng.</td>
              <td>Chạy lại 9 lượt 400 epoch lưu đủ từng epoch và đối chiếu trùng từng bit với checkpoint B1; tách bộ kiểm chứng độc lập <code>verify_b1.py</code> (bắt được lỗi bất định đa tiến trình <code>M2-B1-001</code>).</td>
            </tr>
            <tr>
              <td><strong>5. Kỷ luật kết luận</strong></td>
              <td>Đặt mục tiêu trả lời H1 nhưng phải dừng ở "không kiểm định được" vì đồ thị quá thưa và nhiễu lấn át tín hiệu.</td>
              <td>Thu hẹp có chủ đích về Phạm vi C (M1 + M2) để xử lý hai gốc rễ đó trước. Cả A1 lẫn B1 đều trượt sàng lọc nên dừng đúng điểm chặn, không suy rộng sang G3 hay H1.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="sec3">
      <h2>3. Dữ liệu M1 và kết quả chấm chất lượng G2</h2>
      <p>
        Hệ thống dữ liệu M1 tách riêng ba loại thời gian để tránh rò rỉ thông tin tương lai: <em>thời gian sự kiện xảy ra thật</em> (<code>valid_from</code>, <code>valid_to</code>),
        <em>thời điểm bài báo công khai</em> (<code>evidence_observed_at</code> — trục duy nhất dùng để dựng lát cắt) và
        <em>thời điểm máy thu thập</em> (<code>ingested_at_real</code>). Dữ liệu gốc lưu dưới dạng bảng Parquet bất biến; Neo4j chỉ dùng để truy vấn và đối chiếu tập nút/cạnh ở Stage 4.18.
      </p>
      <ul>
        <li><strong>Bộ Production (<code>m1_s418_production_20261214</code>):</strong> Chấm mù Stage 4.13 đạt <code>P_HT = 80,16%</code> trên 7.052 dòng tươi (8.851 FactVersion theo 8 quan hệ cốt lõi D19). Đối chiếu Neo4j Stage 4.18 đạt 10/10 PASS với <strong>{fmt_int(prod_t10['nodes_verified'])} nút</strong> và <strong>{fmt_int(prod_t10['edges_verified'])} cạnh</strong> tại T10 (tổng {fmt_int(m1_prod['edges'])} lượt cạnh qua 10 mốc). Cổng G1 đạt PASS trên 10.783 bản ghi.</li>
        <li><strong>Bộ Dev (<code>m1_prod_dryrun_20261210</code> — dùng cho A1 và B1):</strong> 10 mốc từ <code>T01</code> (296 nút, 291 cạnh) tới <code>T10</code> ({fmt_int(dev_t10['nodes'])} nút, {fmt_int(dev_t10['edges'])} cạnh), đối chiếu Neo4j 10/10 PASS. Các thí nghiệm M2 chỉ dùng 5 mốc <code>T01, T02, T03, T05, T06</code>; không mở <code>T07→T08</code> hay <code>locked_test</code>.</li>
      </ul>

      <figure>
        <img src="data:image/png;base64,{b64['fig1']}" alt="Hình 1: Tăng trưởng KG và phân bố bậc" />
        <figcaption>
          <strong>Hình 1</strong> (<code>reports/figures_c/fig1_kg_growth_and_buckets.png</code>): (A) Số nút và số cạnh qua 10 mốc giữa bộ Dev (dùng cho A1/B1) và bộ Production Stage 4.18. (B) Số thực thể theo 3 nhóm bậc tại <code>T01, T02, T05</code> trên Dev: nhóm Hub (≥6) chỉ có <strong>13, 23 và 48 thực thể</strong>, đều dưới ngưỡng <code>support = 50</code> nên LTO phải gộp với nhóm bậc liền kề.
        </figcaption>
      </figure>

      <h3>3.1. Kết quả chấm G2 đơn người chấm (<code>owner_v1</code>)</h3>
      <p>
        Để đo chất lượng thật của đồ thị Production, bộ chấm G2 chia thành ba phần độc lập:
        <strong>Pool A</strong> (80 bài lấy mẫu phân tầng không thiên lệch, dùng để ước lượng độ chính xác và độ phủ cho toàn khung 2.603 bài),
        <strong>Pool B-only</strong> (19 bài chẩn đoán riêng cho quan hệ <code>based_on</code>, báo cáo tách riêng để không làm lệch chỉ số chính), và
        <strong>Pools C–F</strong> (122 mục kiểm tra từng loại lỗi: <code>C</code> là quan hệ <code>released_by</code>, <code>D</code> là cạnh ngoài khung, <code>E</code> là các mệnh đề bị hệ thống loại bỏ, <code>F</code> là phát hiện báo sao chép lẫn nhau).
      </p>
      <p>
        Gói bài nộp đầu tiên (<code>g2_std_v1_owner_v1_csv_only.zip</code>) đã lưu bất biến và qua kiểm tra toàn vẹn (0 lỗi định dạng hay ontology; 416/426 đoạn trích khớp từng ký tự, 10 khớp sau chuẩn hóa khoảng trắng). So khớp theo mã thực thể <code>entity_map_v2</code> trên đồ thị T10:
      </p>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Phạm vi / Đối chiếu</th>
              <th class="num">Số bài</th>
              <th class="num">Gold</th>
              <th class="num">Pred</th>
              <th class="num">TP / FP / FN</th>
              <th class="num">Precision</th>
              <th class="num">Recall</th>
              <th class="num">F1</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Pool A · Đồ thị T10 chuẩn (Không trọng số)</strong></td>
              <td class="num">80</td>
              <td class="num">{fmt_int(pa_t10['gold_total'])}</td>
              <td class="num">{fmt_int(pa_t10['pred_total'])}</td>
              <td class="num">{pa_t10['tp']} / {pa_t10['fp']} / {pa_t10['fn']}</td>
              <td class="num">{pct(pa_t10['precision'])}</td>
              <td class="num">{pct(pa_t10['recall'])}</td>
              <td class="num">{pct(pa_t10['f1'])}</td>
            </tr>
            <tr>
              <td><strong>Pool A · Đồ thị T10 chuẩn (Trọng số HT, N={fmt_int(pa_ht['frame_population_N'])})</strong></td>
              <td class="num">80</td>
              <td class="num">{fmt_num(pa_ht['estimated_totals']['ht_gold'], 1)}</td>
              <td class="num">{fmt_num(pa_ht['estimated_totals']['ht_pred'], 1)}</td>
              <td class="num">HT TP = {fmt_num(pa_ht['estimated_totals']['ht_tp'], 1)}</td>
              <td class="num">{pct(pa_ht['precision_ht'])}</td>
              <td class="num">{pct(pa_ht['recall_ht'])}</td>
              <td class="num">{pct(pa_ht['f1_ht'])}</td>
            </tr>
            <tr>
              <td>Pool A · Toàn bộ Stage 4.12 <code>core_8rel</code> (Đối chiếu bộ lọc 3B-1)</td>
              <td class="num">80</td>
              <td class="num">{fmt_int(pa_s412['gold_total'])}</td>
              <td class="num">{fmt_int(pa_s412['pred_total'])}</td>
              <td class="num">{pa_s412['tp']} / {pa_s412['fp']} / {pa_s412['fn']}</td>
              <td class="num">{pct(pa_s412['precision'])}</td>
              <td class="num">{pct(pa_s412['recall'])}</td>
              <td class="num">{pct(pa_s412['f1'])}</td>
            </tr>
            <tr>
              <td>Pool B-only · Đồ thị T10 chuẩn (Chẩn đoán <code>based_on</code>, tách riêng)</td>
              <td class="num">19</td>
              <td class="num">{fmt_int(pb_t10['gold_total'])}</td>
              <td class="num">{fmt_int(pb_t10['pred_total'])}</td>
              <td class="num">{pb_t10['tp']} / {pb_t10['fp']} / {pb_t10['fn']}</td>
              <td class="num">{pct(pb_t10['precision'])}</td>
              <td class="num">{pct(pb_t10['recall'])}</td>
              <td class="num">{pct(pb_t10['f1'])}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <figure>
        <img src="data:image/png;base64,{b64['fig2']}" alt="Hình 2: Đánh giá chất lượng G2 đơn người chấm" />
        <figcaption>
          <strong>Hình 2</strong> (<code>reports/figures_c/fig2_g2_quality_owner_v1.png</code>): (A) Tỷ lệ chính xác kèm khoảng tin cậy Wilson 95% trên Pools C–F (122 mục): nối thực thể <code>70/70 (100,0%)</code>, ngày tháng <code>60/63 (95,2%)</code>, phân loại sao chép <code>19/20 (95,0%)</code>, nhưng Pool E (kiểm tra mệnh đề bị loại) chỉ đạt <code>21/32 (65,6%)</code> vì 7/8 ca bị loại nhầm rơi vào nhóm mệnh đề bị gắn nhãn phủ định (<code>NON_ASSERTED_NEGATED</code>). (B) Precision và Recall trên Pool A và Pool B-only; hai quan hệ <code>acquired_by</code> và <code>invested_in</code> không có mẫu trong Pool A nên không vẽ cột, còn <code>integrated_into</code> đạt 0/22.
        </figcaption>
      </figure>

      <div class="callout warn">
        <strong>Trạng thái và 4 lỗ hổng lộ rõ từ G2 (chưa cấp chứng nhận PASS):</strong>
        Kết quả trên mới có một người chấm (<code>owner_v1</code>), còn thiếu <strong>người chấm thứ 2 cho 54 đơn vị phân xử kép</strong>
        (28 bài A/B và 26 mục C–F, đã chuẩn bị gói chấm mù R2) và chưa khóa phụ lục ngưỡng số G2 trong <code>decisions/decision_log.jsonl</code>.
        Bốn điểm yếu cụ thể đã lộ rõ:
        (1) 21 bộ ba đúng trong Pool A đã qua Stage 4.12 nhưng bị quy tắc chiếu <code>3B-1</code> lọc mất;
        (2) 18/20 bài trong nhóm hệ thống tưởng không có mệnh đề nào (<code>s2_zero_claim</code>) thực chất vẫn chứa 45 bộ ba chuẩn bị bỏ sót;
        (3) quan hệ <code>integrated_into</code> không khớp được bộ ba nào (0 TP / 3 FP / 22 FN); và
        (4) 11/32 mệnh đề bị loại sai ở Pool E, tập trung ở nhóm phủ định <code>NON_ASSERTED_NEGATED</code> (7/8 sai).
      </div>
    </section>

    <section id="sec4">
      <h2>4. Cách đo của M2: A1 khác B1 ở đâu?</h2>
      <p>
        Cả hai phương án đo <strong>A1</strong> và <strong>B1</strong> dùng chung một mô hình <strong>TransE-L2</strong> (<code>src/kge/model.py</code>):
        vector 64 chiều, biên xếp hạng <code>γ = 2,0</code>, tốc độ học <code>lr = 0,01</code>, chạy <code>400</code> epoch với cập nhật SGD theo từng bộ ba (<code>batch_size = 1</code>),
        lọc mẫu âm và chuẩn hóa L2 sau mỗi bước, lặp trên 3 seed cố định <code>&#123;13, 37, 101&#125;</code>.
      </p>
      <ul>
        <li><strong>Xoay căn chỉnh &amp; tính khoảng cách:</strong> Vì mỗi lần học không gian vector có thể xoay theo một hướng khác, hệ thống xoay các không gian về cùng hệ trục bằng <em>Centered Orthogonal Procrustes</em> chéo 5 phần trên các thực thể cũ bền vững (ngưỡng G3: <code>orth ≤ 10⁻⁶</code>, <code>rank ≥ 0,90</code>, <code>gap ≤ 0,65</code>, <code>hold_rel_frob ≤ 1,50</code>), rồi lấy trung vị khoảng cách <code>1 − cosine</code> qua 3 seed thành <code>δ</code>.</li>
        <li><strong>Chuẩn hóa theo nhóm bậc (LTO) &amp; gắn cờ:</strong> Loại chính thực thể đang xét khỏi tập tham chiếu cùng nhóm bậc (gộp nhóm liền kề nếu sau khi loại đích còn dưới 50 ID), tính phần vượt trung vị nền <code>r = δ − median</code>, điểm chuẩn hóa <code>SED⁺ = max(0, r) / (1,4826 × MAD + 10⁻⁴)</code> với <code>MAD ≥ 10⁻¹²</code>, và gắn cờ trôi khi <code>δ &gt; Q95</code>.</li>
        <li><strong>Điểm khác biệt giữa A1 và B1:</strong> <strong>A1</strong> để hai lần học dùng luồng ngẫu nhiên độc lập và lấy 6 cặp khác seed <em>trong cùng một mốc thời gian</em> (<code>within6</code>) làm nền nhiễu. <strong>B1</strong> ghép cùng khởi tạo theo mã thực thể và cùng luồng rút mẫu (<code>ID + slot</code>) cho từng cặp so sánh, đồng thời tạo 6 đồ thị <em>tăng trưởng rời độc lập</em> làm nền hiệu chuẩn (15 đồ thị × 3 seed = 45 lượt/khối × 192 khối = 8.640 lượt).</li>
      </ul>

      <details class="explain">
        <summary>Giải thích trực quan: Vì sao cần thử B1 sau khi A1 trượt? <span>bấm để mở</span></summary>
        <p style="margin-top:10px">
          Khi đồ thị lớn thêm nút và cạnh mới giữa hai mốc thời gian, ngay cả những thực thể cũ không hề bị sửa cạnh vẫn bị dịch nhẹ vì chia sẻ vector quan hệ và tập mẫu âm với phần đồ thị mới.
          <strong>A1</strong> đo nhiễu trên cùng một đồ thị tĩnh nên không tính phần dịch chuyển do tăng trưởng này — kết quả là ở đối chứng âm thì lệch ngưỡng, còn khi cố ý sửa 50% cạnh thì nhiễu nền lại che mất tín hiệu thật.
          <strong>B1</strong> thử khắc phục bằng hai cách: (1) dùng chung nguồn ngẫu nhiên (<code>CRN</code>) giữa mốc trước và mốc sau để triệt bớt dao động kỹ thuật, và (2) lấy mốc nhiễu từ các đồ thị tăng trưởng rời (thêm đúng lượng nút/cạnh mới nhưng không đụng vào nút cũ) để phản ánh đúng tác động của việc đồ thị lớn lên.
        </p>
      </details>

      <figure>
        <img src="data:image/png;base64,{b64['fig3']}" alt="Hình 3: Hội tụ Loss TransE-L2 400 epoch" />
        <figcaption>
          <strong>Hình 3</strong> (<code>reports/figures_c/fig3_loss_convergence_400ep.png</code>): Margin-ranking Loss qua 400 epoch cho 9 lượt chạy lại (<code>T01, T02, T05</code> <code>0_base</code> × 3 seed). Cả 9 lượt trùng từng bit (<code>max_abs_diff = 0,0</code>) với ma trận embedding đã lưu trong <code>b1_dev_screen_20261215_v1</code>; đường loss đi ngang quanh epoch 250–300.
        </figcaption>
      </figure>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mốc</th>
              <th class="num">Seed</th>
              <th class="num">Nút / Cạnh</th>
              <th class="num">Epoch 1</th>
              <th class="num">Epoch 100</th>
              <th class="num">Epoch 200</th>
              <th class="num">Epoch 300</th>
              <th class="num">Epoch 400</th>
              <th class="num">Lệch vs B1 NPZ</th>
            </tr>
          </thead>
          <tbody>
            {''.join(loss_rows_html)}
          </tbody>
        </table>
      </div>
      <h3>4.1. Bằng chứng mô hình học thật: dự đoán liên kết ẩn 5-fold CV (Dev)</h3>
      <p>
        Biểu đồ loss đi ngang (Hình 3) chỉ cho biết thuật toán tối ưu đã dừng giảm, chưa chứng minh vector đã học được cấu trúc đồ thị.
        Để kiểm chứng trực tiếp, <strong>TransE-L2</strong> (cùng cấu hình 64 chiều, <code>lr = 0,01</code>, <code>γ = 2,0</code>, 400 epoch, 3 seed)
        được huấn luyện lại trên 5 phần cắt chéo không rò rỉ dữ liệu của <code>T01, T02, T05</code> (45 lượt học, tổng <strong>973 bộ ba ẩn</strong>, bảo đảm không thực thể hay quan hệ nào bị cô lập trong tập học và không rò bộ ba ẩn vào tập lọc mẫu âm).
      </p>

      <figure>
        <img src="data:image/png;base64,{b64['fig4']}" alt="Hình 4: Dự đoán liên kết ẩn 5-fold CV trên Dev" />
        <figcaption>
          <strong>Hình 4</strong> (<code>reports/figures_c/fig4_backbone_link_prediction_dev.png</code>): (A) Đường học Filtered MRR trên tập ẩn từ epoch 25 đến 400 (đường đậm: trung bình 3 seed; dải mờ: min–max giữa 3 seed; vòng tròn rỗng: đỉnh MRR). (B) So sánh tại epoch 400 giữa TransE-L2, chuẩn tần suất theo quan hệ và kỳ vọng xếp ngẫu nhiên (thanh sai số: CI 95% bootstrap 10.000 lượt, lấy trung bình 3 seed trên từng bộ ba trước khi bootstrap để không phóng đại cỡ mẫu).
        </figcaption>
      </figure>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mốc Dev</th>
              <th class="num">Mẫu ẩn (N)</th>
              <th class="num">TransE MRR [CI 95%]</th>
              <th class="num">Đỉnh MRR</th>
              <th class="num">Hits@1 / @3 / @10</th>
              <th class="num">Tần suất MRR [CI 95%]</th>
              <th class="num">Ngẫu nhiên (bội số)</th>
              <th>So với tần suất</th>
            </tr>
          </thead>
          <tbody>
            {''.join(lp_rows_html)}
          </tbody>
        </table>
      </div>

      <div class="callout success">
        <strong>Đọc nhanh kết quả chất lượng học trên Dev:</strong>
        <ul>
          <li><strong>Học được cấu trúc thật và ổn định giữa 3 seed:</strong> Tại epoch 400, khoảng tin cậy 95% của TransE-L2 nằm tách hẳn trên chuẩn tần suất ở cả ba mốc (<code>T01</code>: 0,5395 so với 0,1528; <code>T02</code>: 0,5011 so với 0,1145; <code>T05</code>: 0,4115 so với 0,1332), gấp <strong>25,5× đến 74,7×</strong> đoán ngẫu nhiên; độ chênh giữa seed cao nhất và thấp nhất chỉ khoảng 0,014–0,020 MRR.</li>
          <li><strong>Dấu hiệu quá khớp nhẹ ở cuối 400 epoch:</strong> Đường kiểm định đạt đỉnh sớm hơn ở <code>T01</code> (epoch {lp_peaks['T01'][0]}: <strong>{fmt_num(lp_peaks['T01'][1], 4)}</strong>, giảm 0,0311 về epoch 400) và đạt đỉnh tại epoch {lp_peaks['T02'][0]} trên <code>T02</code> ({fmt_num(lp_peaks['T02'][1], 4)}) và epoch {lp_peaks['T05'][0]} trên <code>T05</code> ({fmt_num(lp_peaks['T05'][1], 4)}, giảm nhẹ ~0,008–0,010 về epoch 400). Điều này khớp với Hình 3 (loss đi ngang từ khoảng epoch 250–300).</li>
          <li><strong>Phạm vi giới hạn:</strong> Phép kiểm này chỉ xác nhận chất lượng biểu diễn <em>trên Dev T01, T02, T05</em>; không chứng nhận cổng <code>G3</code> (vì hiệu chuẩn độ trôi B1 vẫn trượt 7 ô) và chưa đánh giá trên bộ Production.</li>
        </ul>
      </div>
    </section>

    <section id="sec5">
      <h2>5. Câu hỏi 1: Thực thể ít cạnh nhiễu gấp hơn 3 lần nhóm Hub</h2>
      <p>
        Số liệu dưới đây là trung bình <code>delta_mean</code> qua 16 khối độc lập (từ <code>neg_control_blocks.csv</code>) cho ba tình huống đối chứng âm:
        giữ nguyên đồ thị (<code>invariant_retrain</code>), thêm một phần đồ thị rời ngẫu nhiên (<code>growth_random</code>) và thêm phần đồ thị rời thiên lệch bậc (<code>growth_degree</code>).
      </p>

      <figure>
        <img src="data:image/png;base64,{b64['fig5']}" alt="Hình 5: Nhiễu huấn luyện lại theo bậc" />
        <figcaption>
          <strong>Hình 5</strong> (<code>reports/figures_c/fig5_retraining_noise_by_degree.png</code>): Khoảng cách cosine sau căn chỉnh (<code>δ_mean ± 1 SD</code> qua 16 khối) theo 3 nhóm bậc. Nhiễu học lại giảm mạnh khi số cạnh tăng, trong khi việc thêm phần đồ thị rời đẩy mức dịch chuyển nền tăng lên ở cả 3 nhóm bậc.
        </figcaption>
      </figure>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mốc chuyển tiếp</th>
              <th>Tình huống đối chứng âm</th>
              <th class="num">Bậc 0–2</th>
              <th class="num">Bậc 3–5</th>
              <th class="num">Hub (≥6)</th>
              <th class="num">Tỷ số (Bậc 0–2 / Hub)</th>
            </tr>
          </thead>
          <tbody>
            {''.join(q1_rows_html)}
          </tbody>
        </table>
      </div>

      <p>
        Khi đồ thị giữ nguyên, nhóm bậc 0–2 có dịch chuyển trung bình cao hơn nhóm hub từ
        <strong>3,19× đến 3,96×</strong> (T01: 3,19×; T05: 3,58×; T02: 3,96×). Khi thêm phần đồ thị rời mà không sửa cạnh cũ,
        <code>δ_mean</code> của nhóm hub tăng từ <strong>2,11× đến 3,42×</strong> ở hai mốc nhỏ
        (T01: <code>0,0638 → 0,1832</code> với tăng trưởng ngẫu nhiên và <code>0,2182</code> với thiên lệch bậc; T02: <code>0,0720 → 0,1518</code> và <code>0,2024</code>).
        Sang T05 (1.422 nút), mức tăng này thu hẹp còn <strong>1,19×–1,24×</strong> (<code>0,0859 → 0,1026</code> và <code>0,1063</code>).
        Vì nền <code>within6</code> của A1 không chứa phần dịch chuyển do tăng trưởng này, A1 bị lệch ngưỡng ngay trên đối chứng âm.
      </p>
      <h3>RQ1 · Mức chênh lệch có ổn định qua các khối?</h3>
      <p>Trong cả <strong>48/48 khối</strong> giữ nguyên KG, khoảng cách trung bình giảm theo thứ tự bậc 0–2, 3–5, ≥6. So sánh từng cặp trong cùng khối cho phép giữ lại biến thiên chung giữa các nhóm.</p>
      <figure>
        <img src="data:image/png;base64,{img_to_b64(FIG_DIR / 'p3/rq1_noise.png')}" alt="Phân bố 16 trung bình khối theo bậc trên từng đồ thị A1">
        <figcaption><strong>Hình 5b.</strong> Chấm nhỏ biểu diễn trung bình của các thực thể trong một khối. Khoảng tin cậy phản ánh biến thiên khi học lại trên từng đồ thị Dev cố định.</figcaption>
      </figure>
      <div class="table-wrap"><table><thead><tr><th>KG</th><th>Chênh lệch 0–2 trừ ≥6</th><th>CI 95%</th><th>Trung vị</th><th>IQR</th></tr></thead>
      <tbody><tr><td>T01</td><td>0,1394</td><td>0,1363–0,1426</td><td>0,1386</td><td>0,0094</td></tr>
      <tr><td>T02</td><td>0,2134</td><td>0,2107–0,2162</td><td>0,2116</td><td>0,0059</td></tr>
      <tr><td>T05</td><td>0,2218</td><td>0,2203–0,2232</td><td>0,2216</td><td>0,0040</td></tr></tbody></table></div>
      <p>CI 95% mô tả dùng phân phối t với 15 bậc tự do trên 16 chênh lệch theo khối. IQR là Q3 − Q1. T02 có tỷ số hai trung bình lớn nhất, T05 có chênh lệch tuyệt đối lớn nhất. Ba đồ thị chưa cho phép tách tác động của bậc khỏi thành phần thực thể và cấu trúc lân cận.</p>
    </section>

    <section id="sec6">
      <h2>6. RQ2 · Độ nhạy và hiệu chuẩn khi đồ thị tăng trưởng</h2>

      <h3>6.1. Hiệu chuẩn trên đối chứng âm (tỷ lệ báo nhầm phải nằm trong dải 2% – 9%)</h3>
      <figure>
        <img src="data:image/png;base64,{b64['fig6']}" alt="Hình 6: So sánh hiệu chuẩn A1 vs B1" />
        <figcaption>
          <strong>Hình 6</strong> (<code>reports/figures_c/fig6_calibration_a1_vs_b1.png</code>): Tỷ lệ vượt ngưỡng Q95 kèm khoảng tin cậy 95% Korn–Graubard Wilson của A1 và B1 (Rep A, Rep B) trên 2 cách tăng trưởng. Vùng xanh là dải mục tiêu [2%, 9%]; điểm đỏ là ô <code>CLEAR_FAIL</code> (toàn bộ khoảng tin cậy nằm ngoài [2%, 9%]); điểm rỗng là ô có phương sai giữa khối bằng 0.
        </figcaption>
      </figure>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Chuyển tiếp</th>
              <th>Cách tăng trưởng</th>
              <th>Nhóm bậc</th>
              <th class="num">A1 (p̂ · CI 95%)</th>
              <th class="num">B1 Rep A (p̂ · CI 95%)</th>
              <th class="num">B1 Rep B (p̂ · CI 95%)</th>
            </tr>
          </thead>
          <tbody>
            {''.join(cal_rows_html)}
          </tbody>
        </table>
      </div>

      <div class="callout danger">
        <strong>Vì sao B1 vẫn trượt hiệu chuẩn ở 7 ô (<code>CLEAR_FAIL</code>):</strong>
        Ở nhóm <code>Bậc 0–2</code>, B1 không có ô nào trượt (9/12 ô đạt <code>INSIDE</code> trong khoảng 4,19%–5,48%; 3 ô ở <code>T02→T03</code> là <code>INCONCLUSIVE</code>: 2,18%, 2,94%, 7,06%).
        Bảy ô trượt có hai mẫu hình cần phân biệt.
        <ul>
          <li><strong>Gộp nhóm Hub quá ít thực thể dưới ngưỡng <code>support = 50</code> (6/7 ô):</strong> <code>T01</code> (13 Hub) và <code>T05</code> (48 Hub) đều dưới 50 nên LTO buộc phải gộp với nhóm liền kề. Tại <code>T05</code> (48 Hub gộp với 154 nút bậc 3–5), ngưỡng chung cao hơn mức dịch chuyển nền của Hub nên tỷ lệ báo tụt còn <strong>0,13%–0,39%</strong> trên cả 4 tổ hợp. Tại <code>T01/degree</code> (13 Hub), tăng trưởng thiên lệch bậc đẩy tỷ lệ báo của Hub vượt ngưỡng chung lên <strong>17,31%–18,27%</strong> ở cả Rep A và Rep B.</li>
          <li><strong>Biến thiên giữa hai lần lặp replica tại <code>T02</code> (ô thứ 7 — <code>T02/random/A</code> bậc 3–5 = 0,63%):</strong> Tại <code>T02</code>, 23 hub cần thêm ID tham chiếu nên dùng chung nền với 60 thực thể bậc 3–5. Trên cả 6 tổ hợp của <code>T02→T03</code>, Rep A đều thấp hơn Rep B (ví dụ <code>degree/Hub</code>: 4,89% so với 15,49%; <code>random/Bậc 3–5</code>: 0,63% so với 2,19%), cho thấy cần kiểm tra biến thiên giữa các replica trước khi suy rộng kết quả.</li>
        </ul>
      </div>

      <h3>6.2. Độ nhạy phát hiện &amp; AUROC định vị (khi cố ý sửa 50% cạnh)</h3>
      <figure>
        <img src="data:image/png;base64,{b64['fig7']}" alt="Hình 7: So sánh độ nhạy và AUROC A1 vs B1" />
        <figcaption>
          <strong>Hình 7</strong> (<code>reports/figures_c/fig7_detection_auroc_a1_vs_b1.png</code>): Độ nhạy gộp (A), độ nhạy nhóm Hub (B) và AUROC định vị theo bậc (C) của A1 (đã đính chính) và B1 (Rep A/B) khi can thiệp 50% cạnh. B1 đạt ngưỡng ở mọi tổ hợp (0 ô <code>CLEAR_FAIL</code> ở độ nhạy và AUROC).
        </figcaption>
      </figure>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Chuyển tiếp</th>
              <th>Cách tăng trưởng</th>
              <th class="num">A1 Độ nhạy gộp</th>
              <th class="num">B1 Độ nhạy gộp (A/B)</th>
              <th class="num">A1 Độ nhạy Hub</th>
              <th class="num">B1 Độ nhạy Hub (A/B)</th>
              <th class="num">A1 AUROC (3 bậc)</th>
              <th class="num">B1 AUROC (3 bậc)</th>
            </tr>
          </thead>
          <tbody>
            {''.join(det_rows_html)}
          </tbody>
        </table>
      </div>
      <h3>RQ2 · Vì sao tỷ lệ gộp che khuất sai lệch ở hub?</h3>
      <figure>
        <img src="data:image/png;base64,{img_to_b64(FIG_DIR / 'p3/rq2_calibration.png')}" alt="36 khoảng tin cậy hiệu chuẩn. Sáu trong bảy ô trượt thuộc nhóm hub.">
        <figcaption><strong>Hình 6b.</strong> Giữ nguyên CI Wilson có điều chỉnh phương sai theo khối của B1. Hình tròn chỉ 14 ô trong dải, hình vuông chỉ 15 ô chưa kết luận và dấu nhân chỉ 7 ô trượt rõ.</figcaption>
      </figure>
      <p>Để còn ít nhất 50 ID khác sau khi loại ID đích, T01 gộp cả ba bậc. T02 và T05 gộp hub với bậc 3–5. Trong sáu cặp hiệu chuẩn, tỷ trọng hub ở phần vượt P95 của nhóm gộp trước khi loại đích thay đổi mạnh.</p>
      <ul>
        <li><strong>T01 thiên lệch bậc.</strong> Hub chiếm 4,39% số ID nhưng đóng góp 13,49% đuôi trên. Tỷ lệ báo gộp là 6,11%, riêng hub là 17,79%.</li>
        <li><strong>T05.</strong> Hub chiếm 23,76% số ID nhưng chỉ đóng góp 1,35–1,56% đuôi trên. Tỷ lệ báo gộp là 4,38–4,95%, riêng hub là 0,13–0,33%.</li>
        <li><strong>T02 ngẫu nhiên.</strong> Bậc 3–5 ở A chỉ có 6/960 lượt vượt ngưỡng. Ngay cả nền gộp cũng chỉ báo 1,81%. Ở B, CI vẫn giao dải. Việc gộp nhóm chưa giải thích đầy đủ sai lệch này.</li>
      </ul>
      <figure>
        <img src="data:image/png;base64,{img_to_b64(FIG_DIR / 'p3/rq2_hub.png')}" alt="Ba chênh lệch ghép cặp theo từng replica, gồm ngưỡng, tỷ lệ báo và ảnh hưởng phép xoay">
        <figcaption><strong>Hình 6c.</strong> Từ trái sang phải là P95 riêng hub trước LTO trừ trung bình Q95 áp dụng, tỷ lệ báo hub trừ tỷ lệ của nhóm gộp có chứa hub và khoảng cách sau trừ trước xoay trên cùng fold đã căn tâm. CI t theo 16 khối là mô tả hậu nghiệm, không điều chỉnh đa so sánh. P95 riêng chỉ dùng chẩn đoán.</figcaption>
      </figure>
      <p>Ở T01 thiên lệch bậc, P95 hub cao hơn ngưỡng áp dụng trong 32/32 khối. Ở T05, P95 hub thấp hơn ngưỡng trong 64/64 khối. Các tỷ lệ gộp ở trên là trung bình của 32 khối mỗi họ. Không gộp replica khi xét gate. Kiểm tra lại 20.160 fold của bảy cặp nền và đối chứng cho thấy hạng đầy đủ, gap tối đa 0,0921 và residual ngoài fold tối đa 0,5839. Chưa tách được ảnh hưởng riêng của phép xoay, cách ghép RNG và tăng trưởng.</p>
      <p><strong>Giới hạn kết luận.</strong> B1 ở T05 thiên lệch bậc, replica B, đạt độ nhạy gộp quan sát 100% nhưng thiếu CI hợp lệ. Ô này vẫn chưa kết luận. AUROC hub 0,932–0,994 ở liều 50% chưa đảm bảo kiểm soát tỷ lệ báo nền hay phát hiện thay đổi nhỏ. Bảy ô trượt đều tái hiện độc lập với nhánh can thiệp bị lỗi. Dừng ở CLEAR_FAIL trên Dev.</p>
    </section>

    <section id="sec7">
      <h2>7. Kiểm tra phụ: Phép xoay căn chỉnh đạt chuẩn; tín hiệu B1 lan sang lân cận 1–2 bước</h2>
      <ul>
        <li><strong>Phép xoay Procrustes 5 phần không bị lỗi:</strong> Trên cả 240 tổ hợp A1 (10.800 fold) và 192 khối B1 (23.040 fold), mọi fold đều dưới ngưỡng G3 (<code>max_gap ≤ 0,65</code> và <code>max_hold_rel_frob ≤ 1,50</code>), không có fold suy biến hay NaN. Lỗi hiệu chuẩn của B1 không đến từ bước căn chỉnh.</li>
        <li><strong>Lan truyền tín hiệu qua 5 tầng cấu trúc (đủ 192 khối B1 vs 96 khối A1):</strong> Khi sửa 50% cạnh ở đích can thiệp (<code>direct_target</code>), B1 nâng tỷ lệ báo lên <strong>{pct(b1_prop['direct_target'])}</strong> (A1: {pct(a1_prop['direct_target'])}) và ở đầu cạnh bị nối lại (<code>direct_head</code>) lên <strong>{pct(b1_prop['direct_head'])}</strong> (A1: {pct(a1_prop['direct_head'])}). Đáng chú ý, B1 lan khá mạnh sang các nút lân cận cách 1–2 bước (<code>hop_1_2</code>) ở mức <strong>{pct(b1_prop['hop_1_2'])}</strong> (A1 chỉ {pct(a1_prop['hop_1_2'])}). Ngược lại, ở các nút xa nhưng dùng chung quan hệ (<code>shared_relation_far</code>), B1 đạt <strong>{pct(b1_prop['shared_relation_far'])}</strong> — thấp hơn A1 ({pct(a1_prop['shared_relation_far'])}) nhưng vẫn nhích nhẹ trên mốc 9%; còn nút xa cô lập (<code>far_isolated</code>, {b1_prop_n['far_isolated']}/192 khối có nút cô lập) giữ ở <strong>{pct(b1_prop['far_isolated'])}</strong> (A1: {pct(a1_prop['far_isolated'])}).</li>
        <li><strong>Độ lặp trên Panel 2 chuyển tiếp Dev thật (249 truy vấn lặp / 498 hàng, dữ liệu A1):</strong> Độ lặp cắt ngang theo bậc cao ở cả <code>SED⁺</code> (<code>ρ = {fmt_num(min(cross_sed), 4)}–{fmt_num(max(cross_sed), 4)}</code>) và <code>r</code> có dấu (<code>ρ = {fmt_num(min(cross_r), 4)}–{fmt_num(max(cross_r), 4)}</code>). Nhưng khi trừ hiệu ứng cố định của từng câu hỏi và từng chuyển tiếp (<code>within-FE</code>), việc cắt phần âm về 0 làm <code>SED⁺</code> có tới <strong>450–453/498 hàng bằng 0</strong> (chỉ 12,05%–12,85% câu hỏi đổi điểm, <code>ρ_within_FE = 0,7544 &lt; 0,80</code>), trong khi <strong><code>r</code> có dấu</strong> có 0 hàng bằng 0 và đạt <strong><code>ρ_within_FE = 0,8374</code></strong>.</li>
      </ul>

      <figure>
        <img src="data:image/png;base64,{b64['fig8']}" alt="Hình 8: Chẩn đoán căn chỉnh và lan truyền 5 tầng" />
        <figcaption>
          <strong>Hình 8</strong> (<code>reports/figures_c/fig8_diagnostics_alignment_propagation.png</code>): (A) Sai số căn chỉnh <code>max_gap</code> và <code>max_hold_rel_frob</code> trên 240 tổ hợp A1 đều dưới ngưỡng G3. (B) Tỷ lệ vượt Q95 theo 5 tầng lan truyền (A1: 96 khối; B1: đủ {prop_stats['n_b1_blocks']} khối): B1 tăng mạnh tín hiệu ở đích, đầu cạnh và lân cận 1–2 bước ({pct(b1_prop['hop_1_2'])}), trong khi <code>shared_relation_far</code> ({pct(b1_prop['shared_relation_far'])}) và <code>far_isolated</code> ({pct(b1_prop['far_isolated'])}) thấp hơn A1.
        </figcaption>
      </figure>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Thước đo</th>
              <th>Replica</th>
              <th class="num">Hàng bằng 0 / Tổng</th>
              <th class="num">Tỷ lệ câu hỏi đổi điểm</th>
              <th class="num">Tỷ trọng Top-4 câu hỏi</th>
              <th class="num">ρ_within_FE</th>
            </tr>
          </thead>
          <tbody>
            {''.join(wfe_rows_html)}
          </tbody>
        </table>
      </div>
    </section>

    <section id="sec8">
      <h2>8. Sự cố <code>M2-B1-001</code>, chi phí tính toán và giới hạn</h2>

      <div class="callout warn">
        <strong>Sự cố tái lập <code>M2-B1-001</code> (mức HIGH · vi phạm bất biến tái lập <code>INV-04</code>):</strong>
        Khi chạy bộ kiểm chứng độc lập <code>verify_b1.py</code> trên kết quả B1 trong một tiến trình Python mới, kiểm chứng dừng ở khối đầu tiên vì lệch mã băm đồ thị đối chứng dương <code>6_positive</code>.
        Nguyên nhân rất cụ thể: hàm <code>build_50pct_intervention_graph</code> (<code>run_a1_screening.py:236</code>) duyệt tập <code>set</code> <code>growing_rels</code> chưa sắp xếp trước khi xáo ngẫu nhiên, nên thứ tự phụ thuộc vào <code>PYTHONHASHSEED</code> của từng lần mở Python.
      </div>

      <ul>
        <li><strong>Kiểm toán chỉ-đọc trên kết quả B1 đã chạy (<code>m2_b1_001_audit.json</code>):</strong>
          {badge("PASS")} toàn bộ phần tất định và tái tính: <strong>387/387 SHA-256</strong> trong <code>manifest.json</code>,
          <strong>14/14 đồ thị nền <code>0_base..6_growth</code></strong> và ghép luồng <code>6_growth</code> khớp trên <strong>192/192 khối</strong>,
          tái tính <strong>23.040/23.040 fold Procrustes</strong>, điểm LTO, <code>blocks.json</code> và <code>summary.json</code>
          (sai số <code>atol = 10⁻¹²</code>). Quan trọng nhất: <strong>cả 7/7 ô <code>CLEAR_FAIL</code> đều nằm trên nhánh hiệu chuẩn <code>cal/*</code>, không phụ thuộc vào <code>6_positive</code></strong>.</li>
        <li><strong>Bản vá ({badge("IMPLEMENTED / TESTED")}):</strong> Sửa sang <code>sorted(growing_rels)</code> tại <code>run_a1_screening.py:236</code> và thêm kiểm thử đa tiến trình <code>test_intervention_cross_process_determinism</code> vào <code>test_b1.py</code>.
          <code>ruff check .</code> 0 lỗi, <strong>52 kiểm thử đạt</strong> (<code>-W error</code>), kiểm tra đa tiến trình trên <code>T01</code> Dev khớp 100%,
          <code>run_b1.py preflight</code> sau vá trả 192 khối với mã ràng buộc mới <code>68494c3a...</code>.</li>
      </ul>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Thí nghiệm</th>
              <th class="num">Số lượt học</th>
              <th class="num">Tổng epoch</th>
              <th class="num">Thời gian chạy thực tế</th>
              <th>Cấu hình máy</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>A1 Screening (Dev)</strong></td>
              <td class="num">894</td>
              <td class="num">357.600</td>
              <td class="num">4.281,94 giây (~1,19 giờ)</td>
              <td>CPU đa tiến trình (2 phiên)</td>
            </tr>
            <tr>
              <td><strong>B1 Screening (Dev)</strong></td>
              <td class="num">8.640</td>
              <td class="num">3.456.000</td>
              <td class="num">{fmt_num(b1_audit['total_block_elapsed_seconds'], 2)} giây (~{fmt_num(b1_hours, 2)} giờ)</td>
              <td>CPU 10 worker · 192 khối × 45 lượt</td>
            </tr>
            <tr>
              <td><strong>Chạy lại Loss 400 epoch</strong></td>
              <td class="num">9</td>
              <td class="num">3.600</td>
              <td class="num">~44 giây (thời gian đồng hồ)</td>
              <td>CPU 9 worker · 9/9 trùng từng bit</td>
            </tr>
            <tr>
              <td><strong>Link Prediction 5-fold CV (Dev)</strong></td>
              <td class="num">45</td>
              <td class="num">18.000</td>
              <td class="num">{fmt_num(lp_sum['provenance']['elapsed_seconds'], 2)} giây (~{fmt_num(lp_sum['provenance']['elapsed_seconds'] / 60.0, 2)} phút)</td>
              <td>CPU 10 worker · T01, T02, T05 × 5 fold × 3 seed</td>
            </tr>
          </tbody>
        </table>
      </div>

      <h3>Giới hạn bắt buộc ghi nhận</h3>
      <ol>
        <li>Toàn bộ bằng chứng A1 và B1 nằm trên dữ liệu phát triển <strong>Dev</strong> (<code>m1_prod_dryrun_20261210</code>), không suy rộng sang Production.</li>
        <li>Cổng <strong>G2</strong> trên Production mới hoàn tất đơn người chấm (<code>owner_v1</code>: 99 bài A/B + 122 mục C–F), <strong>chưa cấp chứng nhận PASS</strong> vì còn chờ phân xử kép 54 đơn vị và khóa phụ lục ngưỡng số.</li>
        <li>Đợt B1 giữ mức <code>EXECUTED</code> (kiểm toán chỉ-đọc PASS trên 387 mã băm, 14/14 đồ thị nền và 23.040 fold) vì bộ kiểm chứng nghiêm ngặt <code>verify_b1.py</code> dừng do lỗi <code>M2-B1-001</code> trên nhánh <code>6_positive</code>.</li>
        <li>Đợt kiểm định Link Prediction 5-fold CV chỉ đo chất lượng biểu diễn <strong>Dev</strong> (<code>T01, T02, T05</code>), không chứng nhận G3 hay Production, và không kết luận epoch 400 là tối ưu (vì MRR đạt đỉnh sớm ở epoch 150 trên T01 và epoch 300 trên T02/T05). Ghi chú truy vết nhỏ: trường <code>snapshot_hashes</code> trong tệp JSON tóm tắt để trống <code>&#123;&#125;</code> do <code>b1_contract.inputs()</code> lồng mã băm từng snapshot dưới khóa <code>snapshot_files</code>; <code>manifest_sha256</code> vẫn ràng buộc đúng manifest Dev.</li>
        <li><code>panel</code> câu hỏi thật của B1 chưa đánh giá (<code>NOT_EVALUATED</code>); chưa mở chặng 48 khối, B2, Phương án B (QA mô tả), H1/H2/H3a hay W7/W8.</li>
      </ol>

      <details>
        <summary>Lệnh tái lập kiểm chứng &amp; Mã băm (SHA-256) trọng yếu</summary>
        <pre># 1. Kiểm chứng độc lập A1 (Dev)
.\\.venv\\Scripts\\python.exe -B research_notes/M2-B5-20261213/measurement/verify_a1_screening.py

# 2. Chạy bộ kiểm thử hồi quy M2/B1/INV (bao gồm M2-B1-001) &amp; Ruff
$env:PYTHONPATH = 'src;.'
.\\.venv\\Scripts\\ruff.exe check .
.\\.venv\\Scripts\\python.exe -B -m pytest -q -p no:cacheprovider `
  research_notes/M2-B5-20261213/measurement/test_b1.py `
  research_notes/M2-B5-20261213/measurement/test_a1_closure.py `
  research_notes/M2-B5-20261213/measurement/planning/test_controls.py `
  tests/scientific/test_centered_cosine_estimand.py `
  tests/test_drift_crossfit.py tests/test_hard_invariants.py -W error

# 3. Kiểm tra preflight B1 sau khi vá M2-B1-001 (không huấn luyện)
.\\.venv\\Scripts\\python.exe -B research_notes/M2-B5-20261213/measurement/run_b1.py preflight

# 4. Tái tạo 9 lượt Loss 400 epoch (trùng từng bit vs B1 NPZ) &amp; dựng lại báo cáo HTML này
.\\.venv\\Scripts\\python.exe -B research_notes/M2-B5-20261213/measurement/replay_b1_loss_curves.py
.\\.venv\\Scripts\\python.exe -B scripts/build_report_c_html.py

# 5. Kiểm định chất lượng TransE-L2 5-fold CV trên Dev (T01, T02, T05) &amp; unit test tương ứng
.\\.venv\\Scripts\\python.exe -B -m pytest -q -p no:cacheprovider -p no:anyio tests/scientific/test_dev_backbone_quality.py -W error
.\\.venv\\Scripts\\python.exe -B research_notes/M2-B5-20261213/measurement/eval_dev_backbone_quality.py</pre>
        <ul>
          <li><code>B1 pre-patch config_hash</code>: <code>{b1_audit['pre_patch_config_hash']}</code></li>
          <li><code>B1 post-fix preflight binding</code>: <code>68494c3ac42ff2471a004ed282418f29976a52b6a17acff19b76cd8d091d9289</code></li>
          <li><code>M1 Dev manifest SHA-256</code>: <code>965d86b4b4286e9b5858df16a4c83a11454dbe03b8dd2a56eaf107d90fbea588</code></li>
          <li><code>Loss Replay PNG SHA-256</code>: <code>{loss_sum['artifacts']['b1_loss_convergence_400ep.png']}</code></li>
          <li><code>LP Eval Script SHA-256</code>: <code>{lp_sum['provenance']['script_sha256']}</code></li>
          <li><code>LP Held-Out Scores CSV SHA-256</code>: <code>{lp_sum['provenance']['held_out_scores_csv_sha256']}</code></li>
          <li><code>G2 owner_v1 Zip SHA-256</code>: <code>{g2_report['provenance']['zip_sha256']}</code></li>
          <li><code>G2 Score Report Semantic SHA-256</code>: <code>{g2_report['semantic_sha256']}</code></li>
        </ul>
      </details>
    </section>
  </main>
</div>
</body>
</html>
"""
    return doc


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in FIG_DIR.glob("*.png"):
        old_png.unlink()

    m1_dev = load_json("outputs/m1_prod_dryrun_20261210/stage_4_10_to_4_18_manifest.json")
    m1_prod = load_json("outputs/m1_s418_production_20261214/parity_report.json")
    neg_rows = load_csv("outputs/m2_b51_a1_screening_20261213/neg_control_blocks.csv")
    a1_g1 = load_csv("outputs/m2_b51_a1_screening_20261213/gate1_calibration_cis.csv")
    a1_g2 = load_csv("outputs/m2_b51_a1_closure_20261213/gate2_detection_cis.csv")
    align_rows = load_csv("outputs/m2_b51_a1_screening_20261213/alignment_and_relation_shift.csv")
    tier_rows = load_csv("outputs/m2_b51_a1_screening_20261213/propagation_tiers_blocks.csv")
    a1_wfe = load_csv("outputs/m2_b51_a1_screening_20261213/real_dev_within_fe_reliability.csv")
    a1_cross = load_csv("outputs/m2_b51_a1_screening_20261213/real_dev_cross_reliability.csv")
    b1_sum = load_json("outputs/b1_dev_screen_20261215_v1/summary.json")
    b1_audit = load_json("outputs/b1_dev_screen_20261215_v1_evidence/m2_b1_001_audit.json")
    loss_data = load_json("outputs/b1_dev_screen_20261215_v1_evidence/loss_replay_9runs/loss_history.json")
    loss_sum = load_json("outputs/b1_dev_screen_20261215_v1_evidence/loss_replay_9runs/summary.json")
    lp_sum = load_json(
        "outputs/b1_dev_screen_20261215_v1_evidence/backbone_quality_dev_t01_t02_t05/backbone_quality_summary.json"
    )
    g2_report = load_json("outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216/g2_owner_v1_score_report.json")

    figs = {
        "fig1": FIG_DIR / "fig1_kg_growth_and_buckets.png",
        "fig2": FIG_DIR / "fig2_g2_quality_owner_v1.png",
        "fig3": FIG_DIR / "fig3_loss_convergence_400ep.png",
        "fig4": FIG_DIR / "fig4_backbone_link_prediction_dev.png",
        "fig5": FIG_DIR / "fig5_retraining_noise_by_degree.png",
        "fig6": FIG_DIR / "fig6_calibration_a1_vs_b1.png",
        "fig7": FIG_DIR / "fig7_detection_auroc_a1_vs_b1.png",
        "fig8": FIG_DIR / "fig8_diagnostics_alignment_propagation.png",
    }

    plot_fig1_kg_growth_and_buckets(m1_dev, m1_prod, neg_rows, figs["fig1"])
    plot_fig2_g2_quality_owner_v1(g2_report, figs["fig2"])
    plot_fig3_loss_convergence(loss_data, figs["fig3"])
    plot_fig4_backbone_link_prediction_dev(lp_sum, figs["fig4"])
    plot_fig5_retraining_noise(neg_rows, figs["fig5"])
    plot_fig6_calibration_a1_vs_b1(a1_g1, b1_sum, figs["fig6"])
    plot_fig7_detection_auroc(a1_g2, b1_sum, figs["fig7"])
    prop_stats = plot_fig8_diagnostics_alignment_propagation(align_rows, tier_rows, figs["fig8"])

    html_text = build_html(
        m1_dev=m1_dev,
        m1_prod=m1_prod,
        neg_rows=neg_rows,
        a1_g1=a1_g1,
        a1_g2=a1_g2,
        a1_wfe=a1_wfe,
        a1_cross=a1_cross,
        b1_sum=b1_sum,
        b1_audit=b1_audit,
        loss_sum=loss_sum,
        lp_sum=lp_sum,
        g2_report=g2_report,
        prop_stats=prop_stats,
        figs=figs,
    )
    for bad in (">NaN<", ">None<", "TODO"):
        if bad in html_text:
            raise ValueError(f"Unexpected placeholder found in rendered HTML: {bad}")

    OUT_HTML.write_text(html_text, encoding="utf-8")
    summary = {
        "html_path": str(OUT_HTML.relative_to(ROOT)),
        "html_bytes": OUT_HTML.stat().st_size,
        "figures": {k: str(p.relative_to(ROOT)) for k, p in figs.items()},
        "b1_propagation_blocks": prop_stats["n_b1_blocks"],
        "zero_placeholder_check": "PASS",
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
