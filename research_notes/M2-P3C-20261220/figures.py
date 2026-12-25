"""Generate concise summary figures for P3.0c & P3.1c from verified CSV/JSON."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ANALYSIS = Path("reports/figures_c/p3c_20261220_analysis")


def main() -> None:
    d30 = json.loads((ANALYSIS / "diagnostics_p30c.json").read_text(encoding="utf8"))
    d31 = json.loads((ANALYSIS / "diagnostics_p31c.json").read_text(encoding="utf8"))
    ref = d30["role48_ref"]

    # ------------------------------------------------------------------
    # Figure 1: P3.0c ROLE48 Footprint Comparison (T02A >= 60 extreme)
    # ------------------------------------------------------------------
    arms = list(d30["arms"].keys())
    labels = [
        "global_p02",
        "bern_cov75",
        "community",
        "subgraph_rad",
        "graded_mag",
        "dist_decay",
        "hetero_local",
        "two_regime",
    ]
    x = np.arange(len(arms))

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.3), dpi=150)
    panels = [
        ("active_T02A", "Active blocks at T02 deg A", ref["active_T02A"]),
        ("max_T02A", "Max hub flags in 1 block", ref["max_T02A"]),
        ("top5_hi_T02A", "Flags in top-5 hub blocks", ref["top5_hi_T02A"]),
    ]
    for ax, (key, title, rval) in zip(axes, panels, strict=True):
        means = [d30["arms"][a]["extreme_T02A_ge_60"][key]["mean"] for a in arms]
        ses = [d30["arms"][a]["extreme_T02A_ge_60"][key]["se"] for a in arms]
        colors = ["#6b7280" if a == "global_p02" else "#2563eb" for a in arms]
        ax.bar(x, means, yerr=ses, capsize=3, color=colors, alpha=0.88, edgecolor="#1e293b", linewidth=0.5)
        ax.axhline(rval, color="#dc2626", linestyle="--", linewidth=1.6, label=f"ROLE48 ({rval})")
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=32, ha="right", fontsize=8)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.grid(axis="y", linestyle=":", alpha=0.45)
        ax.legend(fontsize=8, loc="best")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle(
        "P3.0c · Localized Shock Footprint vs Real ROLE48 (conditional on T02A ≥ 60, n=2,048 paired reps/arm)",
        fontsize=11,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(ANALYSIS / "p30c_footprint.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 2: P3.1c Calibration MSE & High-Low Gap (23 hub IDs)
    # ------------------------------------------------------------------
    scens = list(d31["sizes"]["23"].keys())
    s_labels = [
        "binary\nstatic",
        "continuous\nstatic",
        "time-varying\ndrift",
        "cont +\nlocal shock",
        "ID-shock\ninteraction",
        "global\npulse",
    ]
    meths = ["EB_group", "EB_shrink10", "EB_shrink5", "EB_smyth"]
    m_colors = {
        "EB_group": "#64748b",
        "EB_shrink10": "#2563eb",
        "EB_shrink5": "#0d9488",
        "EB_smyth": "#d97706",
    }
    w = 0.19
    sx = np.arange(len(scens))

    fig, axes = plt.subplots(1, 3, figsize=(14.0, 4.4), dpi=150)
    # Panel A: Per-ID MSE (pp^2)
    ax = axes[0]
    for i, m in enumerate(meths):
        vals = [d31["sizes"]["23"][s][m]["mse"]["mean"] for s in scens]
        errs = [d31["sizes"]["23"][s][m]["mse"]["se"] for s in scens]
        ax.bar(sx + (i - 1.5) * w, vals, width=w, yerr=errs, capsize=2, label=m, color=m_colors[m])
    ax.set_xticks(sx)
    ax.set_xticklabels(s_labels, fontsize=8)
    ax.set_ylabel("Two-half per-ID MSE (pp²)")
    ax.set_title("Per-ID Calibration MSE (23 hubs)", fontsize=10, fontweight="bold")
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel B: High - Low variance stratum gap (pp)
    ax = axes[1]
    for i, m in enumerate(meths):
        vals = [d31["sizes"]["23"][s][m]["gap_low_high_pp"]["mean"] for s in scens]
        errs = [d31["sizes"]["23"][s][m]["gap_low_high_pp"]["se"] for s in scens]
        ax.bar(sx + (i - 1.5) * w, vals, width=w, yerr=errs, capsize=2, label=m, color=m_colors[m])
    ax.axhline(0.0, color="#111827", linewidth=0.8)
    ax.set_xticks(sx)
    ax.set_xticklabels(s_labels, fontsize=8)
    ax.set_ylabel("High − Low var flag rate (pp)")
    ax.set_title("Stratum Bias Gap (23 hubs)", fontsize=10, fontweight="bold")
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel C: Hub Sensitivity at delta=0.40 (%)
    ax = axes[2]
    for i, m in enumerate(meths):
        vals = [d31["sizes"]["23"][s][m]["sens_hub40"]["mean"] * 100.0 for s in scens]
        errs = [d31["sizes"]["23"][s][m]["sens_hub40"]["se"] * 100.0 for s in scens]
        ax.bar(sx + (i - 1.5) * w, vals, width=w, yerr=errs, capsize=2, label=m, color=m_colors[m])
    ax.set_xticks(sx)
    ax.set_xticklabels(s_labels, fontsize=8)
    ax.set_ylabel("Hub sensitivity at Δ=0.40 (%)")
    ax.set_title("Positive-Signal Power (23 hubs)", fontsize=10, fontweight="bold")
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.00), fontsize=9)
    fig.suptitle(
        "P3.1c · Per-ID Calibration Robustness & Power Across Stress Scenarios (n=256 paired reps)",
        fontsize=11,
        fontweight="bold",
        y=1.07,
    )
    fig.tight_layout()
    fig.savefig(ANALYSIS / "p31c_robustness_power.png", bbox_inches="tight")
    plt.close(fig)
    print("Wrote p30c_footprint.png and p31c_robustness_power.png")


if __name__ == "__main__":
    main()
