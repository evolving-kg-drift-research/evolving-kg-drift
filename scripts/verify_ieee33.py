"""Verify the public IEEE v3.3 tables without reading the locked QA panel."""

from __future__ import annotations

import csv
import hashlib
import json
from math import fsum
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "outputs/ieee_v33"
DEV = "sedqr_dev128_20261225_v1"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition: bool, label: str) -> None:
    if not condition:
        raise ValueError(label)


def verify() -> None:
    for line in (INDEX / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        check(digest(ROOT / name) == expected, name)
    snaps = json.loads((INDEX / "snapshots.json").read_bytes())["snapshots"]
    check(
        len(snaps) == 10
        and all(
            s["status"] == "PASS"
            and sum(s["relations"].values()) == s["edges_verified"]
            for s in snaps
        ),
        "snapshot counts",
    )
    w = INDEX / "w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json"
    check(
        digest(w) == "b0032c107cf0d1ca26cee4971d3e5474e858a99085d99bdfcd5e65b8a93039f0",
        "W8 pin",
    )
    run = json.loads(w.read_bytes())
    config = ROOT / run["config_path"]
    check(digest(config) == run["config_sha256"], "W8 config")
    check(
        yaml.safe_load(config.read_bytes())["backbone"]["seeds"] == [13, 37, 101]
        and run["epochs_used"] == 400,
        "training",
    )
    for step, n, hits in [("T05->T06", 248, 68), ("T09->T10", 426, 126)]:
        pool = run["m2_positive_control_by_transition"][step]["pooled"]
        check(
            pool["injected_count"] == n and pool["sensitivity_sed_ge_2"] == hits / n,
            step,
        )
    ext = INDEX / "ext_20261221_v1"
    e = ext / "analysis_e3"
    status = json.loads((ext / "e3_status.json").read_bytes())
    check(
        status["models"] == 864 and digest(e / "manifest.json") == status["manifest"],
        "E3",
    )
    manifest = json.loads((e / "manifest.json").read_bytes())
    check(manifest["config"]["seeds"] == [13, 37, 101], "E3 seeds")
    for name, sha in manifest["artifacts"]["hashes"].items():
        check(digest(e / name) == sha, name)
    rows = json.loads((e / "rows.json").read_bytes())
    for arm, metric, expected in [
        ("retrain", "sed2", [0.24, 30.45, 20.72]),
        ("retrain", "rate", [5.44, 5.14, 5.08]),
        ("random", "rate", [5.71, 5.86, 16.60]),
        ("degree", "rate", [6.41, 6.01, 15.33]),
    ]:
        for dataset, value in zip(
            ["WN18RR", "FACT", "RELATION"], expected, strict=True
        ):
            cell = [
                r
                for r in rows
                if (r["dataset"], r["arm"], r["bucket"]) == (dataset, arm, -1)
            ]
            check(sorted(r["block"] for r in cell) == list(range(16)), dataset)
            check(
                round(100 * fsum(r[metric] for r in cell) / len(cell), 2) == value,
                dataset + arm + metric,
            )
    dev = json.loads((INDEX / DEV / "manifest.json").read_bytes())
    check(dev["trains"] == 8448 and dev["seeds"] == [13, 37, 101], "SED-QR")
    reports = ROOT / "reports" / DEV
    hashes = json.loads((reports / "manifest.json").read_bytes())["artifacts"]["hashes"]
    check(len(hashes) == 131, "128 scores and three tables")
    for name, sha in hashes.items():
        # The original scoring manifest names private run directories.
        path = (
            INDEX / Path(name).relative_to("outputs")
            if name.startswith("outputs/")
            else ROOT / name
        )
        check(digest(path) == sha, name)
    with (reports / "paired.csv").open(encoding="utf8") as stream:
        diffs = {
            (r["arm"], r["metric"]): round(float(r["difference"]) * 100, 2)
            for r in csv.DictReader(stream)
            if r["group"] == "all" and r["comparison"] == "M3-M2"
        }
    check(
        diffs["rw", "fpr"] == -45.08 and diffs["swap", "tpr"] == -15.95,
        "SED-QR contrasts",
    )
    qa = json.loads((INDEX / "qa.json").read_bytes())
    summary = run["m4_summary"]
    check(
        summary["H1_primary_sed_plus"]["p_wcb"] == 0.6599
        and summary["H1_falsification_sym_pseudo_drift"]["p_wcb"] == 0.4232,
        "W8 H1",
    )
    for key, n in [
        ("H2_retrain_vs_frozen_seen_t1", 8898),
        ("H2_secondary_open_world", 65844),
        ("H3a_arm_c_vs_arm_b", 65844),
    ]:
        part = [r for r in qa if r["comparison"] == key]
        check(
            len({r["transition"] for r in part}) == len(part) == 9
            and sum(r["n"] for r in part) == n,
            key,
        )
        check(all(r["wins"] + r["ties"] + r["losses"] == r["n"] for r in part), key)
        check(
            abs(
                sum(r["n"] * r["mean_delta"] for r in part) / n
                - summary[key]["mean_delta"]
            )
            < 1e-11,
            key,
        )
    print("IEEE v3.3 public checksums and selected table values agree.")


if __name__ == "__main__":
    verify()
