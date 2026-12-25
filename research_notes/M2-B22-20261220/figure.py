"""Summarize existing decisions only."""

from __future__ import annotations
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
import platform
import subprocess
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from hashlib import sha256


def draw(out: Path) -> None:
    root = Path("reports/figures_c")
    inputs = [root / f"b22_{k}" / "cells.csv" for k in ("dev_v1", "sim_v3")]
    cells, sim = [
        list(csv.DictReader(p.read_text(encoding="utf8").splitlines())) for p in inputs
    ]
    teal, navy, red = "#00776d", "#17344e", "#ae3e2f"
    fig, axes = plt.subplots(
        1, 2, figsize=(13.5, 5.5), gridspec_kw={"width_ratios": [1, 1.15]}
    )
    fig.subplots_adjust(left=0.11, right=0.97, top=0.75, bottom=0.2, wspace=0.61)
    fig.text(
        0.032,
        0.92,
        "Hiệu chuẩn trên KG Dev và giới hạn của mô phỏng",
        weight="bold",
        size=19,
        color=navy,
    )
    fig.text(
        0.032,
        0.845,
        "Mỗi ô đạt khi toàn bộ khoảng tin cậy 95% nằm trong dải 2–9%. Hai phần dùng dữ liệu và cỡ mẫu khác nhau.",
        size=12,
        color=navy,
    )
    for ax in axes:
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7, labelcolor=navy)
        ax.invert_yaxis()
        ax.set_ylim(4.5, -0.5)
    left, right = axes
    left.set_title(
        "T01 và T02  /  16 khối", loc="left", weight="bold", color=navy, pad=15
    )
    left.set_yticks(
        range(5), ["B1", "Trọng số đều", "QR loại ID", "EB chính", "EB theo nhóm"]
    )
    left.set_xlim(0, 24)
    left.set_xticks([0, 6, 12, 18, 24])
    bars = np.zeros(5)
    for status, col, text in (
        ("INSIDE", teal, "white"),
        ("INCONCLUSIVE", "#dee5ed", navy),
        ("CLEAR_FAIL", red, "white"),
    ):
        n = np.array(
            [
                sum(
                    x["method"] == m
                    and x["metric"].startswith("cal")
                    and x["status"] == status
                    for x in cells
                )
                for m in ("B1", "equal_mass", "QR", "EB", "EB_group")
            ]
        )
        left.barh(range(5), n, left=bars, color=col, height=0.6)
        for i, v in enumerate(n):
            if v:
                left.text(
                    bars[i] + v / 2,
                    i,
                    str(v),
                    color=text,
                    ha="center",
                    va="center",
                    weight="bold",
                )
        bars += n
    left.set_xlabel("Số ô trên 24", color=navy)
    for x, c, s in (
        (0.07, teal, "Đạt"),
        (0.14, navy, "Chưa kết luận (xám)"),
        (0.31, red, "Trượt rõ"),
    ):
        fig.text(x, 0.045, s, color=c, size=11)
    right.set_title(
        "Mô phỏng V3  /  96 khối × 5 lần", loc="left", color=navy, weight="bold", pad=15
    )
    right.set_yticks(
        range(5),
        [
            "Chuẩn",
            "Khác phương sai",
            "Lệch phải, sốc chung",
            "Lệch lặp lại",
            "Lệch mới",
        ],
    )
    for i, s in enumerate(
        ("normal", "heterogeneous", "skew_common", "shift_stress", "new_shift")
    ):
        for m, dy, c in (("baseline", -0.16, navy), ("role_matched", 0.16, teal)):
            v = sum(
                r["scenario"] == s and r["method"] == m and r["status"] == "INSIDE"
                for r in sim
            )
            right.barh(i + dy, v, color=c, height=0.24)
            right.text(v + 1, i + dy, str(v), va="center", color=c, fontsize=10)
    right.set_xlim(0, 134)
    right.set_xticks([0, 30, 60, 90, 120])
    right.set_xlabel("Số ô đạt trên 120", color=navy)
    fig.text(0.615, 0.045, "Nền thông thường", color=navy, size=11)
    fig.text(0.775, 0.045, "Thí điểm đúng vai trò", color=teal, size=11)
    out.mkdir(exist_ok=False, parents=True)
    target = out / "comparison.png"
    fig.savefig(target, dpi=160)
    plt.close(fig)
    parent = json.loads((inputs[0].parent / "manifest.json").read_bytes())
    files = {
        p.resolve().relative_to(Path.cwd()).as_posix(): sha256(
            p.read_bytes()
        ).hexdigest()
        for p in inputs + [Path(__file__)]
    }
    parent["experiment_id"] = out.name
    parent["config"] = {"mode": "descriptive comparison", "inputs": list(files)[:2]}
    parent["inputs"].update(
        files=files,
        cache_sha256=None,
        data_hash=sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
        config_hash=sha256(
            json.dumps(parent["config"], sort_keys=True).encode()
        ).hexdigest(),
    )
    parent["environment"] = dict(
        os=platform.platform(),
        python=platform.python_version(),
        matplotlib=matplotlib.__version__,
        numpy=np.__version__,
    )
    parent["git"] = dict(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        dirty_state=bool(subprocess.check_output(["git", "status", "--short"])),
    )
    parent["access"] = dict(
        state="dev",
        timestamp=datetime.now(timezone.utc).isoformat(),
        actor_or_runner="figure.py",
    )
    parent["artifacts"] = dict(
        hashes={target.name: sha256(target.read_bytes()).hexdigest()}
    )
    (out / "manifest.json").write_text(json.dumps(parent, indent=2), encoding="utf8")


if __name__ == "__main__":
    draw(Path(sys.argv[1]))
