"""Verify the frozen Scope C inputs and emit TeX table rows, without training."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics as st
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
P3 = ROOT / "reports/figures_c/p3"
A1 = OUT / "m2_b51_a1_screening_20261213"
B1 = OUT / "b1_dev_screen_20261215_v1"
P2 = OUT / "m2_p2_20261220_v1"
TIMES = ["T01", "T02", "T05"]


def check(ok: bool, context: str) -> None:
    if not ok:
        raise ValueError(context)


def read(p: Path) -> dict:
    return json.loads(p.read_bytes())


def rows(p: Path) -> list[dict[str, str]]:
    with p.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fmt(v: float | str, digits: int = 2, scale: int = 1) -> str:
    n = (Decimal(str(v)) * scale).quantize(
        Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP
    )
    return str(n).replace(".", ",")


def check_or_write_references(
    folder: Path, outputs: list[tuple[str, str]], *, write_references: bool = False
) -> None:
    """Compare generated references against canonical files, failing closed when missing."""
    for file, content in outputs:
        target = folder / file
        if not target.exists():
            if not write_references:
                raise FileNotFoundError(
                    f"Missing canonical reference file: {file} (use --write-references to generate)"
                )
            with target.open("x", encoding="utf8", newline="\n") as stream:
                stream.write(content)
            continue
        check(
            target.read_text(encoding="utf8") == content,
            file + " differs, preserve this version",
        )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write-references",
        action="store_true",
        help="Explicitly generate missing tables.tex / sources.json (default is read-only check).",
    )
    args = parser.parse_args(argv)
    if not args.write_references:
        for required in ("tables.tex", "sources.json"):
            target = HERE / required
            if not target.exists():
                raise FileNotFoundError(
                    f"Missing canonical reference file: {required} (use --write-references to generate)"
                )
    used = {}
    lines = []

    def record(p: Path, expected: str | None = None) -> None:
        value = digest(p)
        check(expected is None or value == expected, str(p))
        used[p.relative_to(ROOT).as_posix()] = value

    def table(name: str, data: list[list[str]]) -> None:
        lines.append(
            "\\newcommand{\\"
            + name
            + "}{%\n"
            + "\n".join(" & ".join(r) + r"\\" for r in data)
            + "\n}"
        )

    p3 = read(P3 / "manifest.json")
    record(P3 / "manifest.json")
    for path, expected in p3["inputs"]["files"].items():
        record(ROOT / path, expected)
    for folder in [P3, P2]:
        for path, expected in read(folder / "manifest.json")["artifacts"][
            "hashes"
        ].items():
            record(folder / path, expected)
    for folder, file in [(A1, "gate1_calibration_cis.csv"), (B1, "blocks.json")]:
        record(
            folder / file, read(folder / "manifest.json")["artifacts"]["hashes"][file]
        )
    a, b = read(A1 / "manifest.json"), read(B1 / "manifest.json")
    check(a["inputs"]["snapshots"] == b["inputs"]["snapshot_files"], "Dev snapshots")
    check(a["trains_executed"] == 894 and b["config"]["trains"] == 8640, "cost")
    for name, expected in b["inputs"]["snapshot_files"].items():
        record(
            OUT / "m1_prod_dryrun_20261210/snapshots" / name / "snapshot_edges.parquet",
            expected,
        )
    parity = OUT / "m1_s418_production_20261214/parity_report.json"
    cert = (
        OUT
        / "m1_certifications/m1_s418_production_20261214"
        / "02d9e00f2d73f8f05e4dbdfd37bdd0d291a315887f477a2272898280cc565f41"
        / "G1/g1_prod_v1/certificate.json"
    )
    score = (
        OUT
        / "g2_annotation/submissions/g2_std_v1_owner_v1_20261216/g2_owner_v1_score_report.json"
    )
    for p in [parity, cert, score]:
        record(p)
    m, g1, g2 = map(read, [parity, cert, score])
    check((m["status"], m["nodes"], m["edges"]) == ("PASS", 4686, 27409), "parity")
    check(g1["status"] == "PASS" and g1["evaluated_count"] == 10783, "G1")
    check(
        not g2["scientific_certified"]
        and g2["dual_adjudication_pending_counts"]["total"] == 54,
        "G2",
    )
    raw = g2["pool_a_primary"]["t10_canonical_kg"]
    ht = g2["pool_a_primary"]["t10_canonical_kg_ht"]
    check(
        (raw["tp"], raw["fp"], raw["fn"], ht["sample_n"], ht["frame_population_N"])
        == (82, 61, 167, 80, 2603),
        "G2 Pool A",
    )
    table(
        "Quality",
        [
            [
                k.capitalize(),
                fmt(raw[k], 2, 100),
                fmt(ht[k + "_ht"], 2, 100),
                " -- ".join(fmt(x, 2, 100) for x in ht[k + "_bootstrap_95ci"]),
            ]
            for k in ["precision", "recall", "f1"]
        ],
    )
    neg = rows(A1 / "neg_control_blocks.csv")
    rq = rows(P3 / "rq1.csv")
    noise = []
    for t in TIMES:
        x = {
            (int(r["block"]), r["bucket"]): float(r["delta_mean"])
            for r in neg
            if r["transition"].startswith(t) and r["control"] == "invariant_retrain"
        }
        groups = [[x[i, f"bucket_{k}"] for i in range(16)] for k in range(3)]
        check(all(low > mid > h for low, mid, h in zip(*groups)), t)
        delta = [low - h for low, h in zip(groups[0], groups[2])]
        for key, values in zip(
            ["low", "middle", "hub", "low_minus_hub"], [*groups, delta]
        ):
            (r,) = [z for z in rq if z["snapshot"] == t and z["quantity"] == key]
            mean, sd = st.mean(values), st.stdev(values)
            for field, num in [
                ("mean", mean),
                ("sd", sd),
                ("median", st.median(values)),
                ("lo", mean - 2.13144954556 * sd / 4),
                ("hi", mean + 2.13144954556 * sd / 4),
            ]:
                check(abs(float(r[field]) - num) < 1e-10, t + field)
        noise.append(
            [
                t,
                *[fmt(st.mean(v), 4) for v in groups],
                fmt(r["ratio_of_means"]),
                fmt(r["mean"], 4),
                fmt(r["lo"], 4) + " -- " + fmt(r["hi"], 4),
            ]
        )
    table("Noise", noise)
    blocks = rows(P2 / "blocks.csv")
    source = read(B1 / "blocks.json")
    summary = read(B1 / "summary.json")
    check(
        len(blocks) == 576
        and len(source) == 192
        and summary["screening"] == "CLEAR_FAIL",
        "run",
    )
    for r in blocks:
        key = "_".join(r[k] for k in ("t", "family", "rep", "block")) + ".npz"
        rate, n = source[key]["cal/" + r["bucket"]]
        check(
            n == int(r["n"])
            and math.isclose(rate, float(r["rate"]))
            and round(rate * n) == int(r["hits"]),
            key,
        )
    failures = []
    calibration = rows(P3 / "rq2_calibration.csv")
    check(
        Counter(r["status"] for r in calibration)
        == {"INSIDE": 14, "INCONCLUSIVE": 15, "CLEAR_FAIL": 7},
        "verdict",
    )
    for r in calibration:
        key = r["key"]
        t, family, rep, _, k = key.split("/")
        rate, lo, hi, status = summary["cells"][key]
        part = [
            s
            for s in blocks
            if (s["t"], s["family"], s["rep"], s["bucket"]) == (t, family, rep, k)
        ]
        check(
            len({s["block"] for s in part}) == 16
            and status == r["status"]
            and [rate, lo, hi] == [float(r[v]) for v in ("rate", "lo", "hi")]
            and all(sum(int(s[v]) for s in part) == int(r[v]) for v in ("hits", "n")),
            key,
        )
        if status == "CLEAR_FAIL":
            failures.append(
                [
                    t,
                    "Theo bậc" if family == "degree" else "Ngẫu nhiên",
                    rep,
                    "Hub" if k == "2" else "3--5",
                    r["hits"] + "/" + r["n"],
                    fmt(rate, 3, 100),
                    fmt(lo, 2, 100) + " -- " + fmt(hi, 2, 100),
                ]
            )
    table("Failures", failures)
    pooled = []
    for t in TIMES:
        for f in ["degree", "random"]:
            group = [
                r for r in blocks if (r["t"], r["family"], r["bucket"]) == (t, f, "2")
            ]
            check(len(group) == 32 and all(int(r["peers"]) >= 50 for r in group), t + f)
            pooled.append(
                [
                    t,
                    "Theo bậc" if f == "degree" else "Ngẫu nhiên",
                    fmt(int(group[0]["n"]) / (int(group[0]["peers"]) + 1), 2, 100),
                    *[
                        fmt(st.mean(float(r[k]) for r in group), 2, 100)
                        for k in ["own_tail", "pooled_rate", "rate"]
                    ],
                    str(sum(float(r["cal_p95"]) > float(r["threshold"]) for r in group))
                    + "/32",
                ]
            )
    table("Tail", pooled)
    det = rows(P3 / "rq2_detection.csv")
    corrected = rows(OUT / "m2_b51_a1_closure_20261213/gate2_detection_cis.csv")
    for r in det:
        if r["key"].endswith("A1"):
            t, f, _ = r["key"].split("/")
            (old,) = [
                v
                for v in corrected
                if v["transition"].startswith(t)
                and v["family"] == f
                and v["stratum"] == "all"
            ]
            check(r["estimate"] == old["sens_q95_mean"], r["key"])
        else:
            value, lo, hi, label = summary["cells"][r["key"][:-2] + r["metric"]]
            check(
                [value, lo, hi, label]
                == [
                    float(r["estimate"]),
                    float(r["lo"]) if r["lo"] else None,
                    float(r["hi"]) if r["hi"] else None,
                    r["verdict"],
                ],
                r["key"],
            )
    check(len(det) == 66, "detection")
    check_or_write_references(
        HERE,
        [
            ("tables.tex", "\n\n".join(lines) + "\n"),
            ("sources.json", json.dumps(used, sort_keys=True, indent=2) + "\n"),
        ],
        write_references=args.write_references,
    )
    print(
        f"PASS {len(used)} inputs, 48 A1 blocks, 192 B1 blocks, 36 calibration and 66 detection rows"
    )


if __name__ == "__main__":
    main()
