"""Independent verification of trial counts, intervals, effects and EB predictive thresholds."""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any
import numpy as np
from source import PLAN, a, extract, require

Row = dict[str, str]


def predictive(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, float]:
    n, m = y.shape
    z = y.mean(1)
    dev = x - x.mean()
    trend = z.mean() + dev * (dev @ (z - z.mean())) / (dev @ dev)
    var = np.sum((y - z[:, None]) ** 2) / (n * (m - 1))
    tau = max(0.0, np.sum((z - trend) ** 2) / (n - 2) - var / m)
    w = tau / (tau + var / m)
    return (1 - w) * trend + w * z, math.sqrt(var * (1 + w / m))


def reference(cal: np.ndarray, d: np.ndarray) -> np.ndarray:
    y = np.log(cal.T + PLAN["epsilon"])
    x = np.log(1 + d)
    mu, s = predictive(y, x)
    err = []
    for j in range(6):
        loc, scale = predictive(np.delete(y, j, axis=1), x)
        err.extend((y[:, j] - loc) / scale)
    return (
        np.exp(mu + s * sorted(err)[(95 * (len(err) + 1) + 99) // 100 - 1])
        - PLAN["epsilon"]
    )


def check(out: Path, data: Any) -> None:
    manifest = json.loads((out / "manifest.json").read_bytes())
    for name, h in manifest["inputs"]["files"].items():
        require(a.digest(Path(name)) == h, name)
    for name, h in manifest["artifacts"]["hashes"].items():
        require(a.digest(out / name) == h, name)

    def rows(name: str) -> list[Row]:
        return list(csv.DictReader((out / (name + ".csv")).read_text().splitlines()))

    blocks = rows("blocks")
    cells = rows("cells")
    effects = rows("effects")
    require((len(blocks), len(cells), len(effects)) == (15360, 240, 432), "sizes")
    groups: dict[tuple[str, str, str], dict[tuple[int, int], float | None]] = (
        defaultdict(dict)
    )
    sizes: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for r in blocks:
        key = (r["group"], r["method"], r["metric"])
        ij = int(r["block"]), int(r["held"])
        n, hits = int(r["n"]), int(r["hits"])
        require(0 <= hits <= n and ij not in groups[key], "observations")
        groups[key][ij] = hits / n if n else None
        if ij[1] == 6:
            sizes[key].append(n)
    for r in cells:
        key = (r["group"], r["method"], r["metric"])
        v = [groups[key][i, 6] for i in range(16)]
        est = lo = hi = None
        status = "INCONCLUSIVE"
        if None not in v:
            est = np.mean(v)
            sd = np.std(v, ddof=1)
            if sd > 1e-12 and len(set(sizes[key])) == 1:
                neff = 16 * min(sizes[key][0], max(1e-12, est * (1 - est)) / sd**2)
                t = 2.13144955
                roots = np.roots([neff + t * t, -2 * neff * est - t * t, neff * est**2])
                lo, hi = sorted(roots)
                lower, upper = {
                    "far": (0, 0.09),
                    "sens/-1": (0.5, 1),
                    "sens/2": (0.3, 1),
                }.get(key[-1], (0.02, 0.09))
                if lo >= lower and hi <= upper:
                    status = "INSIDE"
                if hi < lower or lo > upper:
                    status = "CLEAR_FAIL"
        require(status == r["status"], str(key))
        for field, x in zip(("estimate", "lo", "hi"), (est, lo, hi)):
            require(
                not r[field] if x is None else abs(x - float(r[field])) < 1e-10, field
            )
    for r in effects:
        m, op = next(
            (m, r["contrast"][len(m) + 1 :])
            for m in sorted(PLAN["arms"], key=len, reverse=True)
            if r["contrast"].startswith(m + "_")
        )
        values = []
        for i in range(16):
            line = []
            for j in range(7):
                k = r["group"], m, "cal/" + r["bucket"]
                z = groups[k][i, j]
                if op in ("vs_B1", "interaction"):
                    z -= groups[k[0], "B1", k[2]][i, j]
                line.append(z)
            values.append(
                sum(line) / 7
                if op in ("rotated", "vs_B1")
                else line[-1] - sum(line[:-1]) / 6
            )
        mu = sum(values) / 16
        h = 2.13144955 * math.sqrt(sum((x - mu) ** 2 for x in values) / 240)
        require(abs(mu - float(r["mean"])) < 1e-12, "contrast")
        for field, x in (("lo", mu - h), ("hi", mu + h)):
            require(
                not r[field] if h <= 1e-12 else abs(x - float(r[field])) < 1e-12, field
            )
    for key in data:
        t, f, rep, i = key.split("_")
        g = "/".join((t, f, rep))
        d = data[key][0].astype(int)
        b = np.digitize(d, [3, 6])
        pairs = data[key][1:8]
        for j in range(7):
            cal = np.delete(pairs, j, axis=0)
            q = reference(cal, d)
            for k in range(3):
                mask = b == k
                for m, z in (
                    ("EB", q[mask]),
                    ("EB_group", reference(cal[:, mask], d[mask])),
                ):
                    require(
                        np.mean(pairs[j, mask] > z)
                        == groups[g, m, f"cal/{k}"][int(i), j],
                        key,
                    )
    print("OK 240 cells, 432 contrasts, EB and EB_group counts for 896 rotations")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    if len(sys.argv) > 2:
        cache = Path(sys.argv[2])
        require(
            a.digest(cache)
            == json.loads((out / "manifest.json").read_bytes())["inputs"][
                "cache_sha256"
            ],
            "cache",
        )
        check(out, np.load(cache, allow_pickle=False))
    else:
        check(out, extract())
