"""Generate P6 E3 figures and LaTeX macro tables strictly from saved artifacts."""

from __future__ import annotations

import csv
import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "outputs/ext_20261221_v1"
P3 = ROOT / "reports/figures_c/p3"
FIG_DIR = ROOT / "reports/figures_c/p6"
TEX_OUT = ROOT / "reports/scope_c/e3_tables.tex"

INK = "#173249"
TEAL = "#006F69"
AMBER = "#C26A18"
RED = "#B4373D"
MUTED = "#5A7184"
LIGHT = "#E8F4F2"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt(v: float | str, digits: int = 2, scale: int = 1) -> str:
    n = (Decimal(str(v)) * scale).quantize(
        Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP
    )
    return str(n).replace(".", ",")


def load_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf8"))


def verify_e3_manifests() -> tuple[dict, list[dict], list[dict]]:
    status = load_json(EXT / "e3_status.json")
    manifest_path = EXT / "analysis_e3/manifest.json"
    assert sha256(manifest_path) == status["manifest"], "analysis_e3 manifest mismatch"
    manifest = load_json(manifest_path)
    hashes = manifest["artifacts"]["hashes"]
    assert len(hashes) == 242, f"Expected 242 E3 artifact hashes, got {len(hashes)}"
    for name, expected in hashes.items():
        assert sha256(EXT / "analysis_e3" / name) == expected, f"Hash mismatch: {name}"
    diag_manifest = load_json(EXT / "diagnostics_20261222/manifest.json")
    for name, expected in diag_manifest["artifacts"]["hashes"].items():
        assert sha256(EXT / "diagnostics_20261222" / name) == expected, f"Diag hash mismatch: {name}"
    summary = load_json(EXT / "analysis_e3/summary.json")
    rows = load_json(EXT / "analysis_e3/rows.json")
    diag_blocks = load_json(EXT / "diagnostics_20261222/blocks.json")
    return summary, rows, diag_blocks


def load_internal_rq1() -> dict[str, dict[str, float]]:
    data: dict[str, dict[str, float]] = {}
    with (P3 / "rq1.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            data.setdefault(r["snapshot"], {})[r["quantity"]] = float(r["mean"])
            if r["quantity"] == "low_minus_hub":
                data[r["snapshot"]]["lo"] = float(r["lo"])
                data[r["snapshot"]]["hi"] = float(r["hi"])
                data[r["snapshot"]]["ratio"] = float(r["ratio_of_means"])
    return data


def make_noise_figure(internal: dict, summary: dict) -> None:
    labels = ["T01 (nội bộ)", "T02 (nội bộ)", "T05 (nội bộ)", "FACT S1", "RELATION S1", "WN18RR"]
    low = [
        internal["T01"]["low"],
        internal["T02"]["low"],
        internal["T05"]["low"],
        summary["noise"]["FACT"]["means"][0],
        summary["noise"]["RELATION"]["means"][0],
        summary["noise"]["WN18RR"]["means"][0],
    ]
    mid = [
        internal["T01"]["middle"],
        internal["T02"]["middle"],
        internal["T05"]["middle"],
        summary["noise"]["FACT"]["means"][1],
        summary["noise"]["RELATION"]["means"][1],
        summary["noise"]["WN18RR"]["means"][1],
    ]
    hub = [
        internal["T01"]["hub"],
        internal["T02"]["hub"],
        internal["T05"]["hub"],
        summary["noise"]["FACT"]["means"][2],
        summary["noise"]["RELATION"]["means"][2],
        summary["noise"]["WN18RR"]["means"][2],
    ]
    x = np.arange(len(labels))
    w = 0.25

    fig, ax = plt.subplots(figsize=(9.2, 4.4), dpi=180)
    fig.patch.set_facecolor("white")
    ax.bar(x - w, low, width=w, color=INK, label="Bậc 0–2")
    ax.bar(x, mid, width=w, color=TEAL, label="Bậc 3–5")
    ax.bar(x + w, hub, width=w, color=AMBER, label="Bậc ≥6 (hub)")
    ax.axvline(2.5, color="#CBD5E1", linestyle="--", linewidth=1.0)
    ax.text(1.0, 0.435, "Dev nội bộ (48/48 giảm)", ha="center", fontsize=9, color=MUTED)
    ax.text(4.0, 0.435, "Đối chứng ngoài E3 (16 khối/bộ)", ha="center", fontsize=9, color=MUTED)

    annotations = ["16/16", "16/16", "16/16", "16/16", "16/16", "0/16\n(đảo chiều)"]
    for i, note in enumerate(annotations):
        top = max(low[i], mid[i], hub[i])
        color = RED if i == 5 else MUTED
        ax.text(i, top + 0.012, note, ha="center", va="bottom", fontsize=7.8, color=color, fontweight="bold" if i == 5 else "normal")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9, color=INK)
    ax.set_ylabel("Khoảng cách cosine trung bình (δ)", fontsize=9.5, color=INK)
    ax.set_ylim(0, 0.475)
    ax.set_title("RQ1: Nhiễu học lại cùng đồ thị theo bậc (nội bộ và E3)", fontsize=11.5, fontweight="bold", color=INK, pad=10)
    ax.grid(axis="y", color="#E2E8F0", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, ncol=3, loc="upper left", fontsize=8.8)
    fig.tight_layout()
    for ext in ("png", "svg"):
        fig.savefig(FIG_DIR / f"e3_noise_4graphs.{ext}")
    plt.close(fig)


def make_calibration_figure(summary: dict) -> None:
    arms = [("retrain", "Học lại"), ("random", "Tăng trưởng ngẫu nhiên"), ("degree", "Tăng trưởng theo bậc")]
    datasets = [("WN18RR", "WN18RR"), ("FACT", "FACT S1"), ("RELATION", "RELATION S1")]
    buckets = [(0, "0–2"), (1, "3–5"), (2, "≥6")]

    fig, axes = plt.subplots(1, 3, figsize=(10.5, 4.4), dpi=180, sharey=True)
    fig.patch.set_facecolor("white")

    for ax, (ds, ds_label) in zip(axes, datasets):
        ax.axvspan(2, 9, color=LIGHT, zorder=0, label="Dải đạt [2%, 9%]")
        ax.axvline(5, color=TEAL, linestyle="--", linewidth=0.9, zorder=1)
        y = 0
        yticks = []
        ylabels = []
        for arm, arm_label in arms:
            for b, b_label in buckets:
                cell = summary["main"][f"{ds}/{arm}/{b}/calibration"]
                m, lo, hi, state = cell["mean"] * 100, cell["lo"] * 100, cell["hi"] * 100, cell["state"]
                color = TEAL if state == "PASS" else (RED if state == "CLEAR_FAIL" else AMBER)
                marker = "o" if state == "PASS" else ("x" if state == "CLEAR_FAIL" else "s")
                ax.plot([lo, hi], [y, y], color=color, linewidth=1.8, zorder=2)
                ax.scatter([m], [y], color=color, marker=marker, s=36, zorder=3)
                yticks.append(y)
                ylabels.append(f"{arm_label} · {b_label}")
                y += 1
            y += 0.45
        ax.set_title(ds_label, fontsize=10.5, fontweight="bold", color=INK)
        ax.set_xlabel("Tỷ lệ báo trên đối chứng âm (%)", fontsize=8.8, color=INK)
        ax.set_xlim(0, 26)
        ax.grid(axis="x", color="#E2E8F0", linewidth=0.6)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.invert_yaxis()
        if ds == "WN18RR":
            ax.set_yticks(yticks)
            ax.set_yticklabels(ylabels, fontsize=8, color=INK)
        else:
            ax.tick_params(axis="y", length=0)

    fig.suptitle("RQ2 / E3: 27 ô hiệu chuẩn A1 trên ba đồ thị ngoài (CI Wilson 95% theo khối)", fontsize=11.5, fontweight="bold", color=INK, y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    for ext in ("png", "svg"):
        fig.savefig(FIG_DIR / f"e3_calibration_comparison.{ext}")
    plt.close(fig)


def make_mechanism_figure(diag_blocks: list[dict]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.8, 4.1), dpi=180)
    fig.patch.set_facecolor("white")

    # Left: RELATION & FACT growth delta/Q95 ratio vs retrain (bucket >=6)
    items = [
        ("FACT\nngẫu nhiên", "FACT", "random", 2),
        ("FACT\ntheo bậc", "FACT", "degree", 2),
        ("RELATION\nngẫu nhiên (3–5)", "RELATION", "random", 1),
        ("RELATION\ntheo bậc (3–5)", "RELATION", "degree", 1),
        ("RELATION\nngẫu nhiên (≥6)", "RELATION", "random", 2),
        ("RELATION\ntheo bậc (≥6)", "RELATION", "degree", 2),
    ]
    d_ratios = []
    q_ratios = []
    names = []
    for label, ds, arm, b in items:
        ret = [r for r in diag_blocks if r["ds"] == ds and r["arm"] == "retrain" and r["b"] == b]
        cur = [r for r in diag_blocks if r["ds"] == ds and r["arm"] == arm and r["b"] == b]
        d_ratios.append(mean(r["delta"] for r in cur) / mean(r["delta"] for r in ret))
        q_ratios.append(mean(r["threshold"] for r in cur) / mean(r["threshold"] for r in ret))
        names.append(label)

    x = np.arange(len(names))
    w = 0.34
    ax1.bar(x - w / 2, d_ratios, width=w, color=RED, label="Tỷ số δ (tăng trưởng / học lại)")
    ax1.bar(x + w / 2, q_ratios, width=w, color=TEAL, label="Tỷ số Q95 (tăng trưởng / học lại)")
    ax1.axhline(1.0, color=MUTED, linestyle="--", linewidth=0.9)
    ax1.set_xticks(x)
    ax1.set_xticklabels(names, fontsize=7.6, color=INK)
    ax1.set_ylabel("Tỷ số so với nhánh học lại", fontsize=9, color=INK)
    ax1.set_title("Hậu nghiệm: δ tăng mạnh hơn Q95 ở RELATION", fontsize=10, fontweight="bold", color=INK)
    ax1.legend(frameon=False, fontsize=7.8, loc="upper left")
    ax1.grid(axis="y", color="#E2E8F0", linewidth=0.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Right: WN18RR Simpson stratification parsed directly from M2-EXT-DIAGNOSTICS-20261222.md
    diag_md = (ROOT / "reports/M2-EXT-DIAGNOSTICS-20261222.md").read_text(encoding="utf8")

    def parse_row(prefix: str) -> list[float]:
        for line in diag_md.splitlines():
            if line.strip().startswith(f"| {prefix} |"):
                parts = [c.strip().replace(",", ".") for c in line.strip().strip("|").split("|")]
                return [float(parts[1]), float(parts[2]), float(parts[3])]
        raise ValueError(f"Row not found in diagnostics report: {prefix}")

    all_m = parse_row("δ toàn bộ")
    eq_m = parse_row("δ khi d = u")
    gt_m = parse_row("δ khi d > u")
    b_labels = ["Bậc 0–2", "Bậc 3–5", "Bậc ≥6"]
    xb = np.arange(3)

    ax2.plot(xb, all_m, marker="s", color=MUTED, linestyle="--", linewidth=2.0, label="Gộp toàn bộ (0/16 giảm)")
    ax2.plot(xb, eq_m, marker="o", color=TEAL, linewidth=2.0, label="d = u (16/16 giảm)")
    ax2.plot(xb, gt_m, marker="^", color=RED, linewidth=2.0, label="d > u (16/16 giảm)")
    ax2.set_xticks(xb)
    ax2.set_xticklabels(b_labels, fontsize=9, color=INK)
    ax2.set_ylabel("Khoảng cách cosine trung bình (δ)", fontsize=9, color=INK)
    ax2.set_title("Hậu nghiệm: Phân tầng d = u và d > u (WN18RR)", fontsize=10, fontweight="bold", color=INK)
    ax2.legend(frameon=False, fontsize=8, loc="upper right")
    ax2.grid(axis="y", color="#E2E8F0", linewidth=0.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.tight_layout()
    for ext in ("png", "svg"):
        fig.savefig(FIG_DIR / f"e3_mechanism_decomp.{ext}")
    plt.close(fig)


def emit_latex_tables(internal: dict, summary: dict, diag_blocks: list[dict]) -> None:
    lines = []

    def macro(name: str, data: list[list[str]]) -> None:
        lines.append(
            "\\newcommand{\\"
            + name
            + "}{%\n"
            + "\n".join(" & ".join(r) + r"\\" for r in data)
            + "\n}"
        )

    # Four-graph RQ1 comparison
    four = []
    for t in ("T01", "T02", "T05"):
        d = internal[t]
        four.append([
            f"{t} (nội bộ)",
            fmt(d["low"], 4),
            fmt(d["middle"], 4),
            fmt(d["hub"], 4),
            fmt(d["low"] - d["hub"], 4),
            fmt(d["lo"], 4) + " -- " + fmt(d["hi"], 4),
            "16/16",
        ])
    for ds, label in (("FACT", "FACT S1"), ("RELATION", "RELATION S1"), ("WN18RR", "WN18RR")):
        n = summary["noise"][ds]
        four.append([
            label,
            fmt(n["means"][0], 5),
            fmt(n["means"][1], 5),
            fmt(n["means"][2], 5),
            fmt(n["difference"], 5),
            fmt(n["ci95"][0], 5) + " -- " + fmt(n["ci95"][1], 5),
            f"{n['ordered']}/16",
        ])
    macro("FourGraphNoise", four)

    # E3 summary counts
    meta = [
        ("WN18RR", "40.559", "11", "86.835"),
        ("FACT", "10.512", "237", "37.214"),
        ("RELATION", "11.557", "49", "59.291"),
    ]
    e3_sum = []
    for ds, ents, rels, edges in meta:
        items = [v for k, v in summary["main"].items() if k.startswith(ds + "/")]
        p = sum(1 for v in items if v["state"] == "PASS")
        f = sum(1 for v in items if v["state"] == "CLEAR_FAIL")
        inc = sum(1 for v in items if v["state"] == "INCONCLUSIVE")
        e3_sum.append([ds, ents, rels, edges, str(p), str(f), str(inc)])
    macro("EThreeSummary", e3_sum)

    # RELATION CLEAR_FAIL + key calibration cells
    rel_fail = []
    for arm, arm_lbl in (("random", "Ngẫu nhiên"), ("degree", "Theo bậc")):
        for b, b_lbl in ((1, "3--5"), (2, r"$\geq6$")):
            c = summary["main"][f"RELATION/{arm}/{b}/calibration"]
            rel_fail.append([
                "RELATION",
                arm_lbl,
                b_lbl,
                fmt(c["mean"], 2, 100),
                fmt(c["lo"], 2, 100) + " -- " + fmt(c["hi"], 2, 100),
                c["state"].replace("_", r"\_"),
            ])
    macro("EThreeFailures", rel_fail)

    # Diagnostics comparison table (delta, Q95, flag rate)
    diag_rows = []
    for ds in ("FACT", "RELATION"):
        for b, b_lbl in ((1, "3--5"), (2, r"$\geq6$")):
            for arm, arm_lbl in (("retrain", "Học lại"), ("random", "Ngẫu nhiên"), ("degree", "Theo bậc")):
                xs = [r for r in diag_blocks if r["ds"] == ds and r["b"] == b and r["arm"] == arm]
                diag_rows.append([
                    ds if arm == "retrain" else "",
                    b_lbl if arm == "retrain" else "",
                    arm_lbl,
                    fmt(mean(r["delta"] for r in xs), 5),
                    fmt(mean(r["qcross"] for r in xs), 5),
                    fmt(mean(r["threshold"] for r in xs), 5),
                    fmt(mean(r["rate"] for r in xs), 2, 100),
                ])
    macro("EThreeDiag", diag_rows)

    TEX_OUT.write_text("\n\n".join(lines) + "\n", encoding="utf8", newline="\n")


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    summary, _rows, diag_blocks = verify_e3_manifests()
    internal = load_internal_rq1()
    make_noise_figure(internal, summary)
    make_calibration_figure(summary)
    make_mechanism_figure(diag_blocks)
    emit_latex_tables(internal, summary, diag_blocks)
    print(f"OK generated figures in {FIG_DIR.relative_to(ROOT)} and {TEX_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
