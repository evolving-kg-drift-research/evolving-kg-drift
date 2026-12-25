"""Reproducible synthesis of the registered contrasts and descriptive checks."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from verify import DEST, OUT, METHODS, digest, table

FOLDER = OUT.with_name(OUT.name + "_diagnostics")


def main() -> None:
    m = json.loads((DEST / "manifest.json").read_bytes())
    if any(digest(Path(p)) != h for p, h in m["artifacts"]["hashes"].items()):
        raise ValueError("inputs")
    rows = table("cases")
    profile = [r for r in rows if r["branch"] == "profile"]
    pairs = table("paired")

    def average(data: list[dict[str, str]], key: str, **kw: str) -> float:
        return float(
            np.mean(
                [float(r[key]) for r in data if all(r[k] == v for k, v in kw.items())]
            )
        )

    stats = {}
    for line in pairs[:5]:
        arm, ref = line["method"], line["reference"]
        z = [
            r
            for r in pairs
            if r["method"] == arm and r["reference"] == ref and r["branch"] == "profile"
        ]
        stats[arm + "-" + ref] = {
            k: [
                average(z, k),
                float(np.linalg.norm([float(r[k + "_se"]) for r in z]) / len(z)),
            ]
            for k in ("inside", "any_fail", "all_inside", "hub_null", "hub_shift")
        }
    review = []
    for s in range(48, 60):
        for r in range(24):
            with np.load(OUT / f"s{s:02}_r{r:02}.npz", allow_pickle=False) as f:
                y = f["values"][:, :, 0, 1, 2]
                review.append(
                    [
                        y[0].mean(),
                        y[5].mean(),
                        y[4].mean(),
                        y[4].mean() - y[5].mean(),
                        sum(y[4] > 0),
                        sum(y[5] > 0),
                    ]
                )
    v = np.array(review)
    stats["posthoc_EB"] = {
        "columns": [
            "T01_degree_A",
            "T02_degree_B",
            "T02_degree_A",
            "A_minus_B_T02",
            "blocks_A",
            "blocks_B",
        ],
        "q0_025_975_1": np.quantile(v, [0, 0.025, 0.975, 1], axis=0).tolist(),
        "as_extreme": [
            int((v[:, 0] <= 2 / 624 + 1e-10).sum()),
            int((v[:, 1] <= 6 / 1104 + 1e-10).sum()),
            int((abs(v[:, 3]) >= 84 / 1104 - 1e-10).sum()),
        ],
    }
    rr = table("trials")
    ok = np.array(
        [
            [
                int(float(r["all_inside"]))
                for r in rr
                if int(r["case"]) in range(48, 60) and r["method"] == arm
            ]
            for arm in METHODS
        ]
    )
    stats["Hfull_only_H0_only"] = [int(sum(ok[5] > ok[3])), int(sum(ok[5] < ok[3]))]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12, 5.7))
    fig.subplots_adjust(left=0.075, right=0.97, top=0.78, bottom=0.255, wspace=0.23)
    fig.text(
        0.055,
        0.917,
        "HIER48   /   Hiệu chuẩn trên dữ liệu mô phỏng",
        size=18,
        weight="bold",
        color="#123047",
    )
    fig.text(
        0.055,
        0.858,
        "A   576 lần khảo sát tỷ số phương sai                         B   288 lần dùng hồ sơ tổng hợp ROLE48",
        size=12,
    )
    ax.set_title("Tỷ lệ cờ âm ở bậc ≥6 (%)", loc="left", fontsize=11)
    bx.set_title("Tỷ lệ lần đạt đồng thời 24 ô (%)", loc="left", fontsize=11)
    grid = [r for r in rows if r["branch"] == "grid"]
    ratios = ["0.6", "0.7", "0.85", "1.0"]
    rho = ["0.0", "0.1", "0.2", "0.35"]
    ax.axhspan(2, 9, color="#edf4ed")
    ax.axhline(5, color="#798879", ls="--", lw=1)
    colors = ["#845090", "#bb4411", "#137e5e", "#2074bc", "#bf8220", "#112a40"]
    for arm, color, marker in zip(METHODS, colors, "os^Dvx"):
        if arm in ["QR", "EB", "EB_var", "Hfull"]:
            ax.plot(
                list(map(float, ratios)),
                [100 * average(grid, "hub_null", method=arm, ratio=k) for k in ratios],
                color=color,
                marker=marker,
                lw=1.9,
            )
        bx.plot(
            list(map(float, rho)),
            [100 * average(profile, "all_inside", method=arm, rho=k) for k in rho],
            color=color,
            marker=marker,
            lw=1.8,
            label=arm,
            ls="--" if arm == "H0" else "-",
        )
    ax.set(
        ylim=(0, 10),
        xticks=list(map(float, ratios)),
        xlabel="Phương sai bậc cao / bậc thấp",
    )
    bx.set(
        ylim=(-3, 80),
        xticks=list(map(float, rho)),
        xlabel="Tỷ phần nhiễu chung của cặp (ρ)",
    )
    for a in (ax, bx):
        a.spines[["top", "right"]].set_visible(False)
        a.grid(axis="y", alpha=0.18)
        a.xaxis.labelpad = 8
    fig.legend(
        *bx.get_legend_handles_labels(),
        loc="lower center",
        bbox_to_anchor=(0.5, 0.08),
        ncol=6,
        frameon=False,
    )
    fig.text(
        0.055,
        0.04,
        "Vùng xanh biểu thị dải 2–9%. Quyết định dùng khoảng tin cậy từng ô. Các đường nối chỉ hỗ trợ đọc.",
        size=10,
    )
    FOLDER.mkdir(exist_ok=False)
    fig.savefig(FOLDER / "results.png", dpi=155)
    (FOLDER / "diagnostics.json").write_text(
        json.dumps(stats, indent=2), encoding="utf8"
    )
    m["experiment_id"] = FOLDER.name
    m["inputs"].update(
        source_manifest=digest(DEST / "manifest.json"),
        script=digest(Path(__file__)),
        verifier=digest(Path(__file__).with_name("verify.py")),
    )
    m["environment"]["matplotlib"] = matplotlib.__version__
    m["artifacts"]["hashes"] = {str(p): digest(p) for p in FOLDER.iterdir()}
    m["access"]["timestamp"] = datetime.now(timezone.utc).isoformat()
    (FOLDER / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
