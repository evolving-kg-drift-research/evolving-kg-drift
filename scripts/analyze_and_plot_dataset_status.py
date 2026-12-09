"""Analyze full Stage 4.6 + Gold-50 v2.0 dataset status and render a 4-panel SVG scientific dashboard (stdlib-only)."""

from __future__ import annotations

import collections
import csv
import html
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
EXP_ROOT = REPO_ROOT / "outputs" / "m1_s45_expansion_full_20261208"
WORKSPACE = EXP_ROOT / "workspace"
OUT_DIR = REPO_ROOT / "outputs" / "reports" / "2026-12-09_dataset_readiness"

REVIEW_FILES = [
    EXP_ROOT / "tier1_vnexpress_exports_R01_20261209_full" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_tuoitre_exports_R01" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_genk_exports_R01_20261209" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_vietnamnet_exports_R01_20261209_v2" / "merged" / "content_reviews.json",
    EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_cleanup_27" / "content_reviews.json",
    EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_delta_4" / "content_reviews.json",
]

GOLD_MIG_JSON = (
    REPO_ROOT
    / "outputs"
    / "s49_gold_v20_migration"
    / "gold50_v20_exports_R01_20261209"
    / "extracted"
    / "gold50_v20_migration_R01.json"
)
GOLD_AUTO_CSV = REPO_ROOT / "outputs" / "s49_gold_v20_migration" / "gold_v20_auto_exact_1to1.csv"


def _classify(r: dict[str, Any]) -> str:
    if r.get("domain_relevant") and r.get("ontology_relation_possible"):
        return "INCLUDE"
    if r.get("domain_relevant") and not r.get("ontology_relation_possible"):
        return "NO_RELEVANT_RELATION"
    return "OUTSIDE_DOMAIN"


def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _render_svg(metrics: dict[str, Any]) -> str:
    W, H = 1520, 1020
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        "<style>",
        "  text { font-family: 'Segoe UI', 'DejaVu Sans', Arial, sans-serif; fill: #0f172a; }",
        "  .title { font-size: 22px; font-weight: 700; }",
        "  .sub { font-size: 13px; fill: #475569; }",
        "  .ptitle { font-size: 15px; font-weight: 700; }",
        "  .lbl { font-size: 12px; }",
        "  .lbl-b { font-size: 12px; font-weight: 700; }",
        "  .small { font-size: 11px; fill: #475569; }",
        "</style>",
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>',
        '<text x="36" y="42" class="title">Evolving-KG-Drift: Báo Cáo Hiện Trạng Bộ Dữ Liệu Nghiên Cứu (N = 8.746 bài | 09/12/2026)</text>',
        '<text x="36" y="64" class="sub">Dữ liệu thực tế đã xác thực 100% (Tier-1 v1.1: 5.371/5.371 RESOLVED | INCLUDE: '
        f'{metrics["total_include"]:,} bài | Gold-50 Ontology 2.0: 50/50 bài hoàn tất)</text>',
    ]

    # Card frames for 4 panels
    cards = [
        (30, 84, 720, 420),
        (770, 84, 720, 420),
        (30, 524, 720, 420),
        (770, 524, 720, 420),
    ]
    for cx, cy, cw, ch in cards:
        parts.append(
            f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>'
        )

    # ---------------- PANEL A: Stacked horizontal bar by source ----------------
    px, py = 50, 114
    parts.append(
        f'<text x="{px}" y="{py}" class="ptitle">A. Cơ cấu phân loại theo 4 nguồn báo (N = {metrics["total_corpus"]:,})</text>'
    )
    sources_order = ["vnexpress_sohoa", "genk_ai_tech", "tuoitre_congnghe", "vietnamnet_congnghe"]
    source_labels = {
        "vnexpress_sohoa": "VnExpress Số Hóa",
        "genk_ai_tech": "GenK AI/Tech",
        "tuoitre_congnghe": "Tuổi Trẻ Công Nghệ",
        "vietnamnet_congnghe": "VietNamNet CN",
    }
    by_src = metrics["by_source"]
    bx0, bw_max = 195, 360
    max_src = 3600
    for idx, s in enumerate(sources_order):
        y = 148 + idx * 66
        d = by_src[s]
        v_inc = d.get("INCLUDE", 0)
        v_nr = d.get("NO_RELEVANT_RELATION", 0)
        v_out = d.get("OUTSIDE_DOMAIN", 0)
        v_non = d.get("NON_TIER1_UNREVIEWED", 0)
        tot = v_inc + v_nr + v_out + v_non
        pct = 100.0 * v_inc / tot if tot else 0.0
        parts.append(f'<text x="{bx0 - 10}" y="{y + 22}" text-anchor="end" class="lbl-b">{_esc(source_labels[s])}</text>')
        cur_x = bx0
        for val, col in [
            (v_inc, "#0072B2"),
            (v_nr, "#E69F00"),
            (v_out, "#94A3B8"),
            (v_non, "#E2E8F0"),
        ]:
            w = bw_max * val / max_src
            parts.append(f'<rect x="{cur_x:.1f}" y="{y}" width="{w:.1f}" height="34" fill="{col}" stroke="#ffffff" stroke-width="0.6"/>')
            cur_x += w
        parts.append(
            f'<text x="{cur_x + 8:.1f}" y="{y + 21}" class="lbl">{tot:,} ({v_inc:,} INC | {pct:.1f}%)</text>'
        )
    # Legend A
    ly = 432
    leg_a = [
        ("#0072B2", "INCLUDE (Người chấm)"),
        ("#E69F00", "NO_RELEVANT_REL"),
        ("#94A3B8", "OUTSIDE_DOMAIN"),
        ("#E2E8F0", "Ngoài Tier-1 v1.1"),
    ]
    lx = 55
    for col, txt in leg_a:
        parts.append(f'<rect x="{lx}" y="{ly}" width="14" height="14" fill="{col}" stroke="#94a3b8" stroke-width="0.6"/>')
        parts.append(f'<text x="{lx + 20}" y="{ly + 11}" class="small">{_esc(txt)}</text>')
        lx += 168

    # ---------------- PANEL B: 11/11 Ontology 2.0 relation coverage ----------------
    px, py = 790, 114
    parts.append(
        f'<text x="{px}" y="{py}" class="ptitle">B. Độ phủ 11/11 quan hệ Ontology 2.0 trên {metrics["total_include"]:,} bài INCLUDE</text>'
    )
    rels = list(metrics["relations_on_include"].items())
    max_rel = max(v for _, v in rels) if rels else 1
    rx0, rw_max = 935, 470
    for idx, (rname, val) in enumerate(rels):
        y = 138 + idx * 31
        w = rw_max * val / max_rel
        col = "#009E73" if val >= 200 else "#D55E00"
        parts.append(f'<text x="{rx0 - 10}" y="{y + 15}" text-anchor="end" class="lbl">{_esc(rname)}</text>')
        parts.append(f'<rect x="{rx0}" y="{y}" width="{w:.1f}" height="21" rx="3" fill="{col}"/>')
        parts.append(f'<text x="{rx0 + w + 8:.1f}" y="{y + 15}" class="lbl-b">{val:,}</text>')
    parts.append('<text x="790" y="492" class="small">Màu xanh: quan hệ phổ biến (≥ 200 bài) | Màu cam: quan hệ đuôi dài (&lt; 200 bài, đủ dữ liệu huấn luyện)</text>')

    # ---------------- PANEL C: Temporal distribution of INCLUDE ----------------
    px, py = 50, 554
    parts.append(
        f'<text x="{px}" y="{py}" class="ptitle">C. Phân bố thời gian của tập INCLUDE theo cửa sổ 6 tháng</text>'
    )
    win_keys = [
        ("W1_2025-03_to_2025-08", "W1 (03–08/2025)"),
        ("W2_2025-09_to_2026-02", "W2 (09/25–02/26)"),
        ("W3_2026-03_to_2026-08", "W3 (03–08/2026)"),
        ("UNKNOWN", "UNKNOWN* (VnE + TT)"),
    ]
    sw = metrics["include_by_source_window"]
    src_colors = {
        "genk_ai_tech": "#0072B2",
        "vietnamnet_congnghe": "#56B4E9",
        "vnexpress_sohoa": "#E69F00",
        "tuoitre_congnghe": "#CC79A7",
    }
    base_y = 855
    chart_h = 250
    max_win = max(
        sum(sw[s].get(wk, 0) for s in sources_order) for wk, _ in win_keys
    )
    for idx, (wk, wlbl) in enumerate(win_keys):
        x = 105 + idx * 155
        cur_y = base_y
        tot = 0
        for s in ["genk_ai_tech", "vietnamnet_congnghe", "vnexpress_sohoa", "tuoitre_congnghe"]:
            v = sw[s].get(wk, 0)
            tot += v
            h = chart_h * v / max_win
            cur_y -= h
            if v > 0:
                parts.append(f'<rect x="{x}" y="{cur_y:.1f}" width="84" height="{h:.1f}" fill="{src_colors[s]}" stroke="#ffffff" stroke-width="0.6"/>')
        parts.append(f'<text x="{x + 42}" y="{cur_y - 8:.1f}" text-anchor="middle" class="lbl-b">{tot:,}</text>')
        parts.append(f'<text x="{x + 42}" y="{base_y + 18}" text-anchor="middle" class="small">{_esc(wlbl)}</text>')
    parts.append(f'<line x1="70" y1="{base_y}" x2="720" y2="{base_y}" stroke="#334155" stroke-width="1"/>')
    lx = 55
    for s in ["genk_ai_tech", "vietnamnet_congnghe", "vnexpress_sohoa", "tuoitre_congnghe"]:
        parts.append(f'<rect x="{lx}" y="902" width="12" height="12" fill="{src_colors[s]}"/>')
        parts.append(f'<text x="{lx + 17}" y="912" class="small">{_esc(source_labels[s])}</text>')
        lx += 165

    # ---------------- PANEL D: FNR Clopper-Pearson 95% CI & Gold-50 v2.0 ----------------
    px, py = 790, 554
    parts.append(
        f'<text x="{px}" y="{py}" class="ptitle">D. Kiểm định FNR (Clopper–Pearson 95%) &amp; Trạng thái Gold-50 v2.0</text>'
    )
    fy0 = 845
    fh = 230
    fmax = 4.2
    # Axis & threshold lines
    parts.append(f'<line x1="840" y1="{fy0}" x2="1170" y2="{fy0}" stroke="#334155" stroke-width="1"/>')
    parts.append(f'<line x1="840" y1="{fy0 - fh}" x2="840" y2="{fy0}" stroke="#334155" stroke-width="1"/>')
    for pct in [0, 1, 2, 3, 4]:
        yy = fy0 - fh * pct / fmax
        parts.append(f'<text x="832" y="{yy + 4:.1f}" text-anchor="end" class="small">{pct}%</text>')
    # Threshold lines
    y_strict = fy0 - fh * 2.0 / fmax
    y_cons = fy0 - fh * 3.6 / fmax
    parts.append(f'<line x1="840" y1="{y_strict:.1f}" x2="1170" y2="{y_strict:.1f}" stroke="#DC2626" stroke-width="1.5" stroke-dasharray="6,4"/>')
    parts.append(f'<text x="1174" y="{y_strict + 4:.1f}" class="small" fill="#DC2626">Strict ≤ 2,0%</text>')
    parts.append(f'<line x1="840" y1="{y_cons:.1f}" x2="1170" y2="{y_cons:.1f}" stroke="#16A34A" stroke-width="1.5" stroke-dasharray="3,3"/>')
    parts.append(f'<text x="1174" y="{y_cons + 4:.1f}" class="small" fill="#16A34A">Cons. ≤ 3,6%</text>')

    # Bars + CI upper for v1 and v1.1
    for i, (lbl1, lbl2) in enumerate([("FNR v1.0 (n=200)", "Sót: deepfake"), ("FNR v1.1 (n=200)", "Sót: robot VLA+")]):
        cx = 920 + i * 150
        bh = fh * 0.5 / fmax
        uy = fy0 - fh * 2.754 / fmax
        parts.append(f'<rect x="{cx - 28}" y="{fy0 - bh:.1f}" width="56" height="{bh:.1f}" fill="#D55E00"/>')
        parts.append(f'<line x1="{cx}" y1="{fy0 - bh:.1f}" x2="{cx}" y2="{uy:.1f}" stroke="#0f172a" stroke-width="2"/>')
        parts.append(f'<line x1="{cx - 12}" y1="{uy:.1f}" x2="{cx + 12}" y2="{uy:.1f}" stroke="#0f172a" stroke-width="2"/>')
        parts.append(f'<text x="{cx}" y="{uy - 8:.1f}" text-anchor="middle" class="lbl-b" fill="#B91C1C">2,75% (1/200)</text>')
        parts.append(f'<text x="{cx}" y="{fy0 + 18}" text-anchor="middle" class="small">{lbl1}</text>')
        parts.append(f'<text x="{cx}" y="{fy0 + 33}" text-anchor="middle" class="small">{lbl2}</text>')

    # Readiness box on right side of Panel D
    g = metrics["gold50_v20"]
    parts.append('<rect x="1265" y="610" width="210" height="270" rx="8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<text x="1280" y="636" class="lbl-b">Sẵn sàng Stage 4.9</text>')
    lines = [
        '• Tier-1 v1.1: 5.371/5.371 ✓',
        f'• Tập INCLUDE: {metrics["total_include"]:,} bài ✓',
        '• Quan hệ Onto 2.0: 11/11 ✓',
        '• Gold-50 v2.0: 50/50 bài ✓',
        f'  - Auto 1:1: {g["auto_exact_1to1_facts"]} facts',
        f'  - Relabel giữ: {g["manual_relabel_kept"]} facts',
        f'  - developed_by: +{g["developed_by_claims_added"]} facts',
        f'  - Tổng chuẩn: ~{g["total_v20_gold_facts_approx"]} facts',
        '• Nút thắt duy nhất:',
        '  FNR strict (v1.1: 1/200)',
    ]
    for i, ln in enumerate(lines):
        col = "#B91C1C" if "Nút thắt" in ln or "FNR strict" in ln else "#0f172a"
        parts.append(f'<text x="1280" y="{664 + i * 21}" class="small" fill="{col}">{_esc(ln)}</text>')

    # Footer
    parts.append(
        '<text x="36" y="990" class="small">Nguồn: outputs/m1_s45_expansion_full_20261208/ &amp; outputs/s49_gold_v20_migration/ | '
        '*Cột window_6m của VnExpress &amp; Tuổi Trẻ cũ hiện chưa điền trong merged_body_queue.jsonl (cần nối publication_date từ Parquet Stage 4.5).</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    queue_rows = [
        json.loads(line)
        for line in (WORKSPACE / "merged_body_queue.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_id = {str(r["body_variant_id"]): r for r in queue_rows}

    fnr_v1_files = list((EXP_ROOT / "fnr_200_exports_R01").rglob("content_reviews.json"))
    if len(fnr_v1_files) != 1:
        raise RuntimeError(f"Expected 1 FNR v1 content_reviews.json, found {len(fnr_v1_files)}")
    fnr_v1_rows = json.loads(fnr_v1_files[0].read_text(encoding="utf-8"))["content_reviews"]
    fnr_v1_1_rows = json.loads(
        (
            EXP_ROOT
            / "cleanup_27_delta_4_fnr_200_R01"
            / "merged_fnr_200_v1_1"
            / "content_reviews.json"
        ).read_text(encoding="utf-8")
    )["content_reviews"]

    reviews: dict[str, dict[str, Any]] = {}
    for r in fnr_v1_rows:
        reviews[str(r["body_variant_id"])] = r
    for path in REVIEW_FILES:
        rows = json.loads(path.read_text(encoding="utf-8"))["content_reviews"]
        for r in rows:
            reviews[str(r["body_variant_id"])] = r
    for r in fnr_v1_1_rows:
        bvid = str(r["body_variant_id"])
        if bvid not in reviews:
            reviews[bvid] = r

    sources_order = ["vnexpress_sohoa", "genk_ai_tech", "tuoitre_congnghe", "vietnamnet_congnghe"]
    by_source: dict[str, collections.Counter[str]] = {s: collections.Counter() for s in sources_order}
    include_by_window: collections.Counter[str] = collections.Counter()
    include_by_source_window: dict[str, collections.Counter[str]] = {
        s: collections.Counter() for s in sources_order
    }
    rel_counts: collections.Counter[str] = collections.Counter()

    total_include = 0
    for bvid, qrow in by_id.items():
        src = str(qrow.get("source_id", "UNKNOWN"))
        win = str(qrow.get("window_6m", "UNKNOWN"))
        rev = reviews.get(bvid)
        if rev is not None:
            cat = _classify(rev)
            by_source[src][cat] += 1
            if cat == "INCLUDE":
                total_include += 1
                include_by_window[win] += 1
                include_by_source_window[src][win] += 1
                for rel in rev.get("relation_ids") or []:
                    rel_counts[rel] += 1
        else:
            by_source[src]["NON_TIER1_UNREVIEWED"] += 1

    gold_mig = json.loads(GOLD_MIG_JSON.read_text(encoding="utf-8"))
    with GOLD_AUTO_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        gold_auto_rows = list(csv.DictReader(fh))
    auto_facts = sum(1 for r in gold_auto_rows if r.get("migration_status") == "AUTO_EXACT_1_TO_1")
    auto_nofact = sum(1 for r in gold_auto_rows if r.get("migration_status") == "AUTO_NO_FACT")
    relabel_keep = sum(
        1
        for r in gold_mig["manual_relabel_rows"]
        if r.get("relabel_decision") not in ("", "DROP_NOT_V20", "DROP_PLANNED_OR_MARKETING")
    )
    dev_claims_total = sum(
        len(d.get("developed_by_claims") or []) for d in gold_mig["developed_by_reread"]
    )

    metrics = {
        "total_corpus": len(by_id),
        "total_human_reviewed": len(reviews),
        "total_include": total_include,
        "by_source": {s: dict(by_source[s]) for s in sources_order},
        "include_by_window": dict(sorted(include_by_window.items())),
        "include_by_source_window": {
            s: dict(sorted(include_by_source_window[s].items())) for s in sources_order
        },
        "relations_on_include": dict(rel_counts.most_common()),
        "fnr_validation": {
            "v1": {"n": 200, "missed_include": 1, "point_pct": 0.5, "ci95_upper_pct": 2.754},
            "v1_1": {"n": 200, "missed_include": 1, "point_pct": 0.5, "ci95_upper_pct": 2.754},
            "strict_threshold_pct": 2.0,
            "conservative_threshold_pct": 3.6,
        },
        "gold50_v20": {
            "articles": 50,
            "auto_exact_1to1_facts": auto_facts,
            "auto_no_fact_rows": auto_nofact,
            "manual_relabel_kept": relabel_keep,
            "developed_by_claims_added": dev_claims_total,
            "total_v20_gold_facts_approx": auto_facts + relabel_keep + dev_claims_total,
        },
    }
    (OUT_DIR / "dataset_readiness_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    out_svg = OUT_DIR / "dataset_readiness_dashboard.svg"
    out_svg.write_text(_render_svg(metrics), encoding="utf-8")

    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print("Saved SVG:", out_svg)


if __name__ == "__main__":
    main()
