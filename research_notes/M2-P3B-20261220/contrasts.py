"""Paired means and exploratory pulse inspection."""

from __future__ import annotations
import numpy as np
import csv
from pathlib import Path

d = Path("reports/figures_c/p3b_20261220_analysis")


def rows(n):
    return list(csv.DictReader(open(d / f"trials{n}.csv")))


def compare(n, m, a, b, cols):
    def v(n, a):
        return np.array(
            [[float(r[k]) for k in cols.split()] for r in rows(n) if r["arm"] == a]
        )

    x = v(n, a) - v(m, b)
    print(n, a, b, x.mean(0).round(5), (x.std(0, ddof=1) / len(x) ** 0.5).round(5))


for n in [13, 23]:
    compare(n, n, "shrink", "group", "mse inside hub share")
compare(23, 13, "QR", "QR", "any_fail inside hub mse")
for arm in ["fixed", "rotating", "linked", "variance"]:
    compare(0, 0, arm, "uniform", "two joint")
for r in rows(0):
    if int(r["joint"]) or int(r["triple"]):
        print(*[r[k] for k in "arm r joint triple T01A T02A T02B focus sparse".split()])

for r in sorted({int(row["r"]) for row in rows(0) if int(row["joint"])}):
    with np.load(d.with_name("p3b_20261220") / f"shock{r:03}.npz") as f:
        for g in [0, 4, 5]:
            e = f["events"][g]
            print(
                r,
                g,
                e[:, 6].sum(),
                (e[:, 6] & ~e[:, :6].any(1)).sum(),
                (f["hits"][g, :, :, 2] > 0).sum(1),
                f["hits"][g, :, e[:, 6], 2].sum(0),
            )
