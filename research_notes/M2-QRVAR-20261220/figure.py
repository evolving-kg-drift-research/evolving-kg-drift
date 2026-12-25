"""Generate a descriptive figure separately from the immutable simulation archive."""

from __future__ import annotations

import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from verify import DIR, sha, table


def main() -> None:
    dest = DIR.with_name(DIR.name + "_figure_v2")
    m = json.loads((DIR / "manifest.json").read_bytes())
    for name in ["strata.csv", "summary.csv"]:
        if sha(DIR / name) != m["artifacts"]["hashes"][name]:
            raise ValueError(name)
    strata, summary = table("strata"), table("summary")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), sharex=True, sharey=True)
    fig.subplots_adjust(
        left=0.085, right=0.97, bottom=0.18, top=0.83, wspace=0.12, hspace=0.43
    )
    fig.text(
        0.055,
        0.944,
        "Hiệu chuẩn theo bậc trên dữ liệu mô phỏng",
        weight="bold",
        size=18,
        color="#162e44",
    )
    fig.text(
        0.055,
        0.898,
        "Tỷ lệ vượt Q95 trên đối chứng âm (%)    •    Trung bình 64 lần lặp và 8 tổ hợp mỗi nhóm",
        size=11,
    )
    for ax, (scenario, title) in zip(
        axes.flat,
        [
            ("flat", "A   Phương sai đồng nhất"),
            ("down", "B   Phương sai giảm theo bậc"),
            ("up", "C   Phương sai tăng theo bậc"),
            ("tail_down", "D   Phương sai giảm, đuôi dày"),
        ],
    ):
        ax.set_title(title, loc="left", weight="bold", size=12, pad=9)
        ax.axhspan(2, 9, color="#e8f4ed")
        ax.axhline(5, color="#748879", ls="--", lw=1)
        for j, (method, label, color, marker) in enumerate(
            zip(
                ["QR", "EB", "EB_var"],
                [
                    "QR loại fold ID",
                    "EB phương sai chung",
                    "EB phương sai theo nhóm bậc",
                ],
                ["#185aab", "#c04c19", "#07765c"],
                ["o", "s", "D"],
            )
        ):
            rates = (
                np.array(
                    [
                        float(r["null"])
                        for r in strata
                        if r["scenario"] == scenario and r["method"] == method
                    ]
                )
                .reshape(8, 3)
                .mean(0)
                * 100
            )
            ax.plot(
                np.arange(3) + 0.045 * (j - 1),
                rates,
                label=label,
                color=color,
                marker=marker,
                lw=2,
                ms=6,
            )
        ax.set_xticks(range(3), ["0–2", "3–5", "≥6"])
        ax.tick_params(labelbottom=True, length=0, pad=6)
        ax.set_xlim(-0.25, 2.25)
        ax.set_ylim(-0.6, 21)
        ax.set_yticks([0, 2, 5, 9, 12, 16, 20])
        for line in ax.lines:
            assert np.all((np.array(line.get_ydata()) >= 0) & (np.array(line.get_ydata()) < 21))
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#85949d")
        ax.grid(axis="y", alpha=0.23)
    assert len(summary) == 12
    fig.legend(
        *axes[0, 0].get_legend_handles_labels(),
        loc="lower center",
        ncol=3,
        bbox_to_anchor=(0.5, 0.072),
        frameon=False,
        fontsize=11,
    )
    fig.text(
        0.055,
        0.035,
        "Vùng xanh là dải 2–9%. Quyết định dùng khoảng tin cậy từng ô. Đường nối chỉ giúp đọc ba nhóm bậc.",
        size=10,
    )
    dest.mkdir(exist_ok=False)
    out = dest / "calibration.png"
    fig.savefig(out, dpi=165)
    m["supersedes"] = "qrvar_20261220_figure (clipped y-axis in panel C)"
    m["experiment_id"] = dest.name
    m["inputs"].update(
        data_hash=sha(DIR / "manifest.json"),
        figure_script=sha(Path(__file__)),
        verifier=sha(Path(__file__).with_name("verify.py")),
    )
    m["environment"].update(
        matplotlib=matplotlib.__version__, python=platform.python_version()
    )
    m["artifacts"] = {"hashes": {out.name: sha(out)}}
    m["access"]["timestamp"] = datetime.now(timezone.utc).isoformat()
    m["access"]["actor_or_runner"] = sys.argv[0]
    (dest / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
