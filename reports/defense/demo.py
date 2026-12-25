"""Read-only Scope C P5 replay. Standard library only."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from hashlib import sha256
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, stdev
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PIN = "3a9018b228811208fce0d47810f89ed163d3008751add3020b604ddfbf17581c"
T = 2.13144955
SNAPS = ("T01", "T02", "T05")


def require(ok: bool, context: str) -> None:
    if not ok:
        raise ValueError(context)


def inputs() -> dict[str, Path]:
    data = (ROOT / "reports/scope_c/sources.json").read_bytes()
    require(sha256(data).hexdigest() == PIN, "P4 index changed")
    paths = {}
    for name, digest in json.loads(data).items():
        path = (ROOT / name).resolve()
        require(path.is_relative_to(ROOT) and "locked_test" not in path.parts, name)
        require(sha256(path.read_bytes()).hexdigest() == digest, name)
        paths[name] = path
    return paths


def rq1(raw: Path, result: Path) -> None:
    groups: dict[tuple[str, int, str], float] = {}
    with raw.open(encoding="utf8") as f:
        for row in csv.DictReader(f):
            if row["control"] == "invariant_retrain" and row["bucket"] != "all":
                key = (row["transition"][:3], int(row["block"]), row["bucket"])
                require(key not in groups, str(key))
                groups[key] = float(row["delta_mean"])
    require(len(groups) == 144, "A1 coverage")
    with result.open(encoding="utf8") as f:
        ref = {(r["snapshot"], r["quantity"]): r for r in csv.DictReader(f)}
    for snap in SNAPS:
        low, mid, hub = [
            [groups[snap, i, f"bucket_{j}"] for i in range(16)] for j in range(3)
        ]
        ordered = sum(x > y > z for x, y, z in zip(low, mid, hub))
        ratio = mean(low) / mean(hub)
        diff = [x - z for x, z in zip(low, hub)]
        for name, values in zip(
            ("low", "middle", "hub", "low_minus_hub"), (low, mid, hub, diff)
        ):
            r = ref[snap, name]
            m, margin = mean(values), 2.131449545559323 * stdev(values) / 4
            for k, value in dict(
                mean=m,
                lo=m - margin,
                hi=m + margin,
                ratio_of_means=ratio,
                ordered=ordered,
            ).items():
                require(isclose(value, float(r[k]), abs_tol=1e-9), snap + name + k)
        print(
            f"A1 {snap} ordered={ordered}/16 ratio={ratio:.3f} diff={m:.4f} [{m - margin:.4f},{m + margin:.4f}]"
        )


def bounds(v: list[float], n: int | None) -> tuple[float, float | None, float | None]:
    p, sd = mean(v), stdev(v)
    if sd <= 1e-12:
        return p, None, None
    if n is None:
        return p, p - T * sd / 4, p + T * sd / 4
    k = T * T / (16 * min(n, max(1e-12, p * (1 - p)) / sd**2))
    center = (p + k / 2) / (1 + k)
    half = sqrt(k * p * (1 - p) + k * k / 4) / (1 + k)
    return p, center - half, center + half


def replay(raw: dict[str, Any], report: dict[str, Any], verbose: bool) -> None:
    require(len(raw) == 192, "B1 coverage")
    counts: Counter[str] = Counter()
    checked = 0
    for snap in SNAPS:
        for family in ("degree", "random"):
            for rep in "AB":
                group = f"{snap}_{family}_{rep}"
                rows = [raw[f"{group}_{i}.npz"] for i in range(16)]
                for metric in rows[0]:
                    key = group.replace("_", "/") + "/" + metric
                    rates, sizes = zip(*(r[metric] for r in rows))
                    p = lo = hi = None
                    if None not in rates:
                        if len(set(sizes)) == 1:
                            p, lo, hi = bounds(list(rates), sizes[0])
                        else:
                            p = mean(rates)
                    limits = {"sens/-1": (0.5, 1), "sens/2": (0.3, 1), "far": (0, 0.09)}
                    for j in range(3):
                        limits[f"cal/{j}"] = (0.02, 0.09)
                        limits[f"auc/{j}"] = (0.75, 1)
                    status = "DESCRIPTIVE"
                    if metric in limits:
                        a, b = limits[metric]
                        status = "INCONCLUSIVE"
                        if lo is not None and hi is not None:
                            if hi < a or lo > b:
                                status = "CLEAR_FAIL"
                            elif lo >= a and hi <= b:
                                status = "INSIDE"
                    ref = report["cells"][key]
                    for x, y in zip((p, lo, hi), ref):
                        require(
                            x == y
                            or (
                                x is not None
                                and y is not None
                                and isclose(x, y, abs_tol=1e-10, rel_tol=0)
                            ),
                            key,
                        )
                    require(ref[3] == status, key)
                    checked += 1
                    if metric in ("cal/0", "cal/1", "cal/2"):
                        counts[status] += 1
                        if verbose and status == "CLEAR_FAIL":
                            hits = sum(round(v * n) for v, n in zip(rates, sizes))
                            print(
                                f"{key} {hits}/{sum(sizes)} {p:.3%} [{lo:.2%},{hi:.2%}]"
                            )
    require(checked == len(report["cells"]) and sum(counts.values()) == 36, "cells")
    require(
        counts["CLEAR_FAIL"] > 0
        and report["screening"] == "CLEAR_FAIL"
        and report["certified"] is False
        and report["panel"] == "NOT_EVALUATED",
        "decision",
    )
    if verbose:
        print(
            f"B1 {checked} cells matched. Calibration {dict(counts)}. STOP CLEAR_FAIL"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    verified = inputs()
    print(f"P4 SHA256 OK ({len(verified)} paths)")
    paths = {
        p.name: p
        for p in verified.values()
        if p.name not in ("manifest.json", "snapshot_edges.parquet")
    }
    folder = paths["blocks.json"].parent
    manifest = folder / "manifest.json"
    require(manifest in verified.values(), "B1 manifest")
    hashes = json.loads(manifest.read_bytes())["artifacts"]["hashes"]
    for name, digest in hashes.items():
        path = (folder / name).resolve()
        require(
            path.parent == folder and sha256(path.read_bytes()).hexdigest() == digest,
            name,
        )
    print(f"B1 SHA256 OK ({len(hashes)} files)")
    cert = json.loads(paths["certificate.json"].read_bytes())
    parity = json.loads(paths["parity_report.json"].read_bytes())
    print(
        "Archived G1",
        cert["status"],
        cert["evaluated_count"],
        "nodes",
        parity["nodes"],
        "edges",
        parity["edges"],
    )
    rq1(paths["neg_control_blocks.csv"], paths["rq1.csv"])
    raw = json.loads(paths["blocks.json"].read_bytes())
    report = json.loads(paths["summary.json"].read_bytes())
    replay(raw, report, True)
    if args.self_test:
        report["cells"]["T01/degree/A/cal/2"][0] = 0
        try:
            replay(raw, report, False)
        except ValueError as exc:
            require(str(exc) == "T01/degree/A/cal/2", str(exc))
            print("SELF-TEST OK. Rejected in-memory edit", exc)
        else:
            raise RuntimeError("Undetected edit")


if __name__ == "__main__":
    main()
