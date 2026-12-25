"""Reproduce the supplemental count checks, paired summaries and plot."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from verify_p3 import DEST, OUT, sha, rows
from p3sim import DIR, SHOCK, ID

RESULT = OUT.with_name(OUT.name + "_diagnostics")


def main() -> None:
    m = json.loads((DEST / "manifest.json").read_bytes())
    if any(sha(Path(p)) != h for p, h in m["artifacts"]["hashes"].items()):
        raise ValueError("input hashes")
    tr = rows("trials")
    tab = rows("summary")
    shocks = rows("shocks")
    ids = rows("ids")
    cells = rows("cells")
    shock_summary = []
    id_summary = []
    counts = []
    for arm in SHOCK:
        t = [z for z in tr if z["branch"] == "shock" and z["arm"] == arm]

        def count(*keys: str) -> int:
            return sum(all(float(z[key]) for key in keys) for z in t)

        record = dict(
            arm=arm,
            **{
                k: count(k)
                for k in (
                    "two_under",
                    "designated",
                    "exact_role",
                    "low_A",
                    "high_A",
                    "low_B",
                    "triple",
                    "gap_abs",
                    "gap_signed",
                    "few_B",
                    "top_share_A",
                    "valid_share_A",
                    "many_cluster_A",
                    "broad_gap_sparse",
                )
            },
            designated_and_gap=count("designated", "gap_abs"),
            both_low=count("low_A", "low_B"),
        )
        for cal in "01":
            for ev in "01":
                r = [
                    z
                    for z in shocks
                    if z["arm"] == arm and z["cal"] == cal and z["eval"] == ev
                ]
                tag = cal + ev
                record["n" + tag] = sum(int(z["blocks"]) for z in r)
                for col in ["low", "high"]:
                    den = sum(int(z[col + "_ids"]) for z in r)
                    record[col + tag] = (
                        sum(int(z[col + "_hits"]) for z in r) / den if den else None
                    )
        shock_summary.append(record)
        for a in t:
            if float(a["exact_role"]):
                r = int(a["r"])
                with np.load(OUT / f"shock{r:03}.npz", allow_pickle=False) as f:
                    y = [
                        int(f[f"eb{g}"][SHOCK.index(arm), :, 2].sum())
                        for g in (0, 4, 5)
                    ]
                    counts.append(
                        dict(
                            arm=arm,
                            r=r,
                            T01A=y[0],
                            T02A=y[1],
                            T02B=y[2],
                            gap=y[1] - y[2],
                            inside=int(float(a["inside"])),
                            invalid=int(float(a["invalid"])),
                        )
                    )
    for r in range(512):
        with np.load(OUT / f"shock{r:03}.npz", allow_pickle=False) as f:
            for g in range(8):
                z = f[f"eb{g}"]
                if not np.array_equal(z[0], z[1]):
                    raise ValueError("common translation")
    for arm in ID:
        for n in (13, 23):
            sub = [a for a in ids if a["arm"] == arm and int(a["n"]) == n]
            c = [
                a
                for a in cells
                if a["arm"] == arm and a["method"] == "qr" and int(a["N"]) == n
            ]

            def avg(t: list[dict[str, str]], k: str) -> float:
                return float(np.mean([float(u[k]) for u in t]))

            id_summary.append(
                dict(
                    arm=arm,
                    n=n,
                    **{
                        k: avg(sub, k)
                        for k in [
                            "fraction_flagged",
                            "max_hits",
                            "max_share",
                            "split",
                            "q_error",
                            "peak_u_corr",
                        ]
                    },
                    **{k: avg(c, k) for k in ["mean", "sd", "block_sd"]},
                    **{
                        k: sum(int(u[k]) for u in c)
                        for k in ["above", "below", "invalid"]
                    },
                )
            )
    RESULT.mkdir(exist_ok=False)
    for name, records in [
        ("shock_check", shock_summary),
        ("id_check", id_summary),
        ("matches", counts),
    ]:
        with (RESULT / f"{name}.csv").open("x", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    navy = "#14334c"
    teal = "#08765c"
    rust = "#b1461c"
    blue = "#1764a0"
    fig, axes = plt.subplots(2, 2, figsize=(13, 9.8))
    fig.subplots_adjust(
        left=0.17, right=0.95, top=0.835, bottom=0.12, hspace=0.52, wspace=0.32
    )
    fig.text(
        0.04,
        0.943,
        "Cú sốc hiếm và hiệu ứng ID trong mô phỏng ROLE48",
        fontsize=19,
        color=navy,
        weight="bold",
    )
    fig.text(
        0.04,
        0.9,
        "P3.0    |    512 lần lặp ghép cặp trên mỗi cơ chế nhiễu. Các cột ghi số lần xuất hiện.",
        fontsize=12,
        color=navy,
    )
    labels = [
        "Chuẩn",
        "Dịch cả khối",
        "Biến động theo khối",
        "Đuôi dày t₄",
        "Xung độc lập",
        "Xung theo cụm",
        "Khuếch đại cặp",
        "Xung theo bậc",
        "Nhiễu chung mạnh",
        "Xung chung mạnh",
    ]
    ax, bx = axes[0]
    for a, title, k, c in [
        (ax, "A    Ít nhất hai ô bậc cao trượt dưới 2%", "two_under", blue),
        (bx, "B    Chênh lệch T02 degree |A − B| ≥ 84 cờ", "gap_abs", rust),
    ]:
        vals = [int(r[k]) for r in shock_summary]
        bars = a.barh(range(len(vals)), vals, color=c, height=0.58)
        a.bar_label(bars, padding=4, fontsize=10)
        a.set_yticks(range(len(labels)), labels if a is ax else [""] * len(labels))
        a.invert_yaxis()
        a.set_title(title, loc="left", fontsize=11, weight="bold", pad=9)
        a.set_xlim(0, 425 if a is ax else 5.6)
        a.set_xticks([0, 100, 200, 300, 400] if a is ax else range(6))
        a.grid(axis="x", alpha=0.2)
        a.tick_params(length=0, pad=5)
    fig.text(
        0.04,
        0.47,
        "P3.1    |    96 lần lặp ghép cặp. Chỉ thay độ bền của hiệu ứng ID, giữ nguyên phương sai biên.",
        fontsize=12,
        color=navy,
    )
    cx, dx = axes[1]
    risks = [
        100
        * float(
            next(z["any_fail"] for z in tab if z["method"] == "qr" and z["arm"] == arm)
        )
        for arm in ID[:4]
    ]
    shares = [
        100 * np.mean([r["max_share"] for r in id_summary if r["arm"] == arm])
        for arm in ID[:4]
    ]
    for a, title, vals, c in [
        (cx, "C    QR có ít nhất một ô trượt rõ (%)", risks, blue),
        (dx, "D    Tỷ trọng cờ của ID bậc cao đứng đầu (%)", shares, teal),
    ]:
        bars = a.bar(range(4), vals, width=0.56, color=c)
        a.bar_label(
            bars, labels=[f"{v:.1f}".replace(".", ",") for v in vals], padding=4
        )
        a.set_xticks(range(4), ["0", "0,5", "0,9", "1"])
        a.set_xlabel("Độ bền λ của hiệu ứng ID", labelpad=5)
        a.set_title(title, fontsize=11, loc="left", weight="bold", pad=8)
        a.set_ylim(0, 85)
        a.grid(axis="y", alpha=0.2)
    for a in axes.flat:
        a.set_axisbelow(True)
        a.spines[["top", "right", "left"]].set_visible(False)
    fig.text(
        0.04,
        0.033,
        "A và B có thang đo khác nhau. D là trung bình trên các tổ hợp có cờ bậc cao. Dữ liệu tổng hợp, chưa xác nhận cổng D6.",
        fontsize=10,
    )
    fig.savefig(RESULT / "results.png", dpi=145)
    m["experiment_id"] = RESULT.name
    m["inputs"].update(
        source_manifest=sha(DEST / "manifest.json"),
        verifier=sha(DIR / "verify_p3.py"),
        script=sha(Path(__file__)),
    )
    m["environment"]["matplotlib"] = matplotlib.__version__
    m["access"]["timestamp"] = datetime.now(timezone.utc).isoformat()
    m["artifacts"]["hashes"] = {str(p): sha(p) for p in RESULT.iterdir()}
    with (RESULT / "manifest.json").open("x", encoding="utf8") as f:
        json.dump(m, f, indent=2)


if __name__ == "__main__":
    main()
