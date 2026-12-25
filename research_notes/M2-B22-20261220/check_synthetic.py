"""Recompute interval decisions for both independent simulation designs."""

from __future__ import annotations
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, variance
from hashlib import sha256


def check(condition: bool, where: str) -> None:
    if not condition:
        raise ValueError(where)


def rows(path: Path) -> list[dict[str, str]]:
    return list(csv.DictReader(path.read_text(encoding="utf8").splitlines()))


def main() -> None:
    for name in ("dev_v1", "precision_v1", "sim_v1", "sim_v2", "sim_v3"):
        folder = Path("reports/figures_c/b22_" + name)
        meta = json.loads((folder / "manifest.json").read_bytes())
        for base, files in (
            (Path.cwd(), meta["inputs"]["files"]),
            (folder, meta["artifacts"]["hashes"]),
        ):
            for f, h in files.items():
                check(sha256((base / f).read_bytes()).hexdigest() == h, f)
        if name == "precision_v1":
            check(len(rows(folder / "precision.csv")) == 72, name)
        if not name.startswith("sim_"):
            continue
        second = name != "sim_v1"
        keys = ("scenario", "run" if second else "phase", "method", "group", "bucket")
        rates: dict[tuple[str, ...], list[float]] = defaultdict(list)
        counts = {}
        for r in rows(folder / ("counts.csv" if second else "blocks.csv")):
            key = tuple(r[k] for k in keys)
            n = int(r["n"])
            counts[key] = n
            rates[key].extend(int(h) / n for h in r["hits"].split())
        cells = rows(folder / "cells.csv")
        check(
            len(cells)
            == len(rates)
            == (1200 if name == "sim_v3" else 2160 if second else 576),
            name,
        )
        for r in cells:
            key = tuple(r[k] for k in keys)
            v = rates.pop(key)
            m = len(v)
            check(m == (48 if "development" in key else 96), name)
            p = mean(v)
            check(abs(p - float(r["estimate"])) < 1e-12, name)
            status = "INCONCLUSIVE"
            if variance(v) > 1e-24:
                size = m * min(counts[key], max(p * (1 - p), 1e-12) / variance(v))
                t = {48: 2.01174051, 96: 1.98525100}[m]
                width = t * math.sqrt(size * p * (1 - p) + t * t / 4)
                lo = (p * size + t * t / 2 - width) / (size + t * t)
                hi = (p * size + t * t / 2 + width) / (size + t * t)
                check(
                    abs(lo - float(r["lo"])) < 1e-12
                    and abs(hi - float(r["hi"])) < 1e-12,
                    str(key),
                )
                if lo >= 0.02 and hi <= 0.09:
                    status = "INSIDE"
                if hi < 0.02 or lo > 0.09:
                    status = "CLEAR_FAIL"
            check(status == r["status"], str(key))
        print(name, len(cells), "cells OK")


if __name__ == "__main__":
    main()
