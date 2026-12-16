"""Independent read-only verifier for Stage 1 A1 Screening output artifacts."""

from __future__ import annotations

import csv
import itertools
import json
import math
from collections import Counter
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import sha256_file  # noqa: E402

DEFAULT_OUT = ROOT / "outputs/m2_b51_a1_screening_20261213"
EXPECTED_DESIGN_SHA = "d78218d929f226b53ae50c9bb5b87ab40d482d146c14591448a4f293a5a498f3"


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def interval(
    values: list[float], n: int | None
) -> tuple[float, float | None, float | None]:
    """Independent scalar calculation, fixed 16-block design, t(15)."""
    require(
        len(values) == 16 and all(0 <= x <= 1 for x in values), "Invalid block rates"
    )
    p = math.fsum(values) / 16
    sd = math.sqrt(math.fsum((x - p) ** 2 for x in values) / 15)
    if sd <= 1e-12:
        return p, None, None
    t = 2.13144955
    if n is None:
        return p, p - t * sd / 4, p + t * sd / 4
    effective = 16 * min(n, max(p * (1 - p), 1e-12) / sd**2)
    k = t**2 / effective
    radius = math.sqrt(k * (p * (1 - p) + k / 4))
    return p, (p + k / 2 - radius) / (1 + k), (p + k / 2 + radius) / (1 + k)


def replay(out: Path, neg: list[dict[str, str]], pos: list[dict[str, str]]) -> dict:
    def read(name: str) -> list[dict[str, str]]:
        with (out / name).open(encoding="utf8") as f:
            return list(csv.DictReader(f))

    def compare(row: dict, fields: str, result: tuple) -> None:
        for field, x in zip(fields.split(), result, strict=True):
            require(
                row[field] == ""
                if x is None
                else abs(float(row[field]) - x) <= 5.01e-7,
                field,
            )

    def blocks(rows: list[dict], **keys: str) -> list[dict]:
        found = sorted(
            (r for r in rows if all(r[k] == v for k, v in keys.items())),
            key=lambda r: int(r["block"]),
        )
        require([int(r["block"]) for r in found] == list(range(16)), str(keys))
        return found

    def table(name: str, fields: str, grid: list) -> dict:
        rows = read(name)
        indexed = {tuple(r[k] for k in fields.split()): r for r in rows}
        require(
            len(indexed) == len(rows) and set(indexed) == set(itertools.product(*grid)),
            name,
        )
        return indexed

    pairs = ["T01->T02", "T02->T03", "T05->T06"]
    strata = ["bucket_0", "bucket_1", "bucket_2", "all"]
    g1 = table(
        "gate1_calibration_cis.csv",
        "scope control bucket",
        [
            pairs + ["equal_3pair_avg"],
            ["growth_random", "growth_degree", "invariant_retrain"],
            strata,
        ],
    )
    g2 = table(
        "gate2_detection_cis.csv",
        "transition family stratum",
        [pairs, ["random", "degree"], strata],
    )
    first, second, errata = [], [], []
    for (scope, ctrl, bucket), row in g1.items():
        groups = [
            blocks(neg, transition=t, control=ctrl, bucket=bucket)
            for t in (pairs if scope not in pairs else [scope])
        ]
        require(
            all(len({r["n"] for r in group}) == 1 for group in groups), "changing n"
        )
        values = [
            math.fsum(float(r["q95_rate"]) for r in rs) / len(rs)
            for rs in zip(*groups, strict=True)
        ]
        n = sum(int(g[0]["n"]) for g in groups)
        require(n == int(row["n_per_block"]) and int(row["m_blocks"]) == 16, "gate1 n")
        calc = interval(values, n)
        compare(row, "p_hat ci_low ci_high", calc)
        _, low, high = calc
        fail = low is not None and (high < 0.02 or low > 0.09)
        inside = low is not None and low >= 0.02 and high <= 0.09
        require(
            (row["valid"], row["clear_fail_disjoint"], row["inside_02_09"])
            == (str(low is not None), str(fail), str(inside)),
            "gate1 flags",
        )
        if fail and bucket != "all":
            first.append([scope, ctrl, bucket])
    for key, row in g2.items():
        t, fam, bucket = key
        group = blocks(pos, transition=t, family=fam, stratum=bucket)
        n = 12 if bucket == "all" else 4
        require(
            all(int(r["n_target"]) == n for r in group)
            and float(row["mean_n_target"]) == n
            and int(row["m_blocks"]) == 16,
            "gate2 n",
        )
        for metric, col, limit in [
            ("sens", "sens_q95", {"all": 0.50, "bucket_2": 0.30}.get(bucket)),
            ("auroc", "auroc_sed_plus", None if bucket == "all" else 0.75),
        ]:
            calc = interval(
                [float(r[col]) for r in group], n if metric == "sens" else None
            )
            base = "sens_q95" if metric == "sens" else "auroc_sed"
            compare(row, f"{base}_mean {base}_ci_low {base}_ci_high", calc)
            upper = calc[2]
            require(row[metric + "_valid"] == str(upper is not None), "gate2 validity")
            fail = limit is not None and upper is not None and upper < limit
            if fail:
                second.append([*key, metric])
            if row["clear_fail_" + metric] != str(fail):
                require(
                    (*key, metric, upper)
                    == ("T05->T06", "degree", "bucket_2", "sens", None)
                    and row["clear_fail_sens"] == "True",
                    "unexpected discrepancy",
                )
                errata.append([*key, metric, "INCONCLUSIVE"])
    panel = [
        r
        for r in read("real_dev_within_fe_reliability.csv")
        if r["metric"] == "sed_plus"
    ]
    require(
        sorted(r["replica"] for r in panel) == ["A", "B"]
        and len({r["rho_within_fe"] for r in panel}) == 1,
        "panel",
    )
    for r in panel:
        require(
            int(r["n_recurring_queries"]) == 249 and int(r["n_panel_rows"]) == 498,
            "support",
        )
        changed = float(r["changed_fraction"])
        require(0 <= changed <= 1, "fraction")
        if changed < 0.5:
            second.append(["changed_fraction", r["replica"]])
    rho = float(panel[0]["rho_within_fe"])
    require(-1 <= rho <= 1, "rho")
    if rho < 0.8:
        second.append(["rho_within_fe"])
    verdict = (
        "CLEAR_FAIL_BOTH_GATE1_AND_GATE2"
        if first and second
        else "CLEAR_FAIL_GATE1"
        if first
        else "CLEAR_FAIL_GATE2"
        if second
        else "ADVANCE_TO_STAGE2_CONFIRMATION"
    )
    return dict(
        gate1=first,
        gate2=second,
        errata=errata,
        stage1_verdict=verdict,
        crn_authorized=bool(first or second),
    )


def verify(out_dir: Path = DEFAULT_OUT) -> dict[str, object]:
    require(
        sha256_file(HERE / "a1_screening_design.json") == EXPECTED_DESIGN_SHA,
        "Design changed",
    )
    if out_dir.resolve() == DEFAULT_OUT.resolve():
        require(
            sha256_file(out_dir / "manifest.json")
            == "e97d5d235d7114761e63a6c2a2d531274357f6a600c5f2363869072ded285294",
            "Historical manifest",
        )
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    require(
        manifest["scientific_certification"] is False,
        "Must not claim scientific certification",
    )
    require(
        manifest["inputs"]["design_sha256"] == EXPECTED_DESIGN_SHA,
        "Design SHA-256 mismatch",
    )
    require(
        manifest["trains_executed"] == 894,
        f"Expected 894 trains, got {manifest['trains_executed']}",
    )
    require(
        sorted(manifest["inputs"]["snapshots"].keys())
        == ["T01", "T02", "T03", "T05", "T06"],
        "Unexpected snapshot scope",
    )

    for name, expected in manifest["artifacts"]["hashes"].items():
        require(
            sha256_file(out_dir / name) == expected,
            f"Artifact SHA-256 mismatch: {name}",
        )

    with (out_dir / "neg_control_blocks.csv").open(encoding="utf-8") as f:
        neg_rows = list(csv.DictReader(f))
    # 3 transitions x 16 blocks x 3 controls x 4 strata (all, 0, 1, 2) = 576 rows
    require(
        len(neg_rows) == 576,
        f"Expected 576 neg_control_blocks rows, got {len(neg_rows)}",
    )

    with (out_dir / "pos_control_blocks.csv").open(encoding="utf-8") as f:
        pos_rows = list(csv.DictReader(f))
    # 3 transitions x 16 blocks x 2 families x 4 strata = 384 rows
    require(
        len(pos_rows) == 384,
        f"Expected 384 pos_control_blocks rows, got {len(pos_rows)}",
    )

    with (out_dir / "alignment_and_relation_shift.csv").open(encoding="utf-8") as f:
        diag_rows = list(csv.DictReader(f))
    # These are aggregate diagnostics. Individual fold residuals are not in this CSV.
    require(
        {(r["transition"], int(r["block"]), r["arm"]) for r in diag_rows}
        == set(
            itertools.product(
                ["T01->T02", "T02->T03", "T05->T06"],
                range(16),
                [
                    "invariant_retrain",
                    "growth_random",
                    "growth_degree",
                    "intervened_random",
                    "intervened_degree",
                ],
            )
        ),
        "G3 grid",
    )
    require(
        len(diag_rows) == 240,
        f"Expected 240 alignment diagnostic rows, got {len(diag_rows)}",
    )
    require(
        all(
            float(r["max_gap"]) <= 0.65 and float(r["max_hold_rel_frob"]) <= 1.50
            for r in diag_rows
        ),
        "G3 bounds",
    )

    blocks = []
    for pair in ("T01_T02", "T02_T03", "T05_T06"):
        for i in range(16):
            block = json.loads(
                (out_dir / "_checkpoints" / f"{pair}_blk{i:02}.json").read_bytes()
            )
            for kind, count in (("neg", 12), ("pos", 8), ("diag", 5)):
                require(
                    len(block[kind]) == count
                    and all(
                        r["block"] == i and r["transition"] == pair.replace("_", "->")
                        for r in block[kind]
                    ),
                    f"Checkpoint mismatch: {pair}/{i}/{kind}",
                )
            blocks.append(block)
    for kind, rows in (("neg", neg_rows), ("pos", pos_rows), ("diag", diag_rows)):
        stored = Counter(
            tuple(sorted((k, str(v)) for k, v in r.items()))
            for b in blocks
            for r in b[kind]
        )
        require(
            stored == Counter(tuple(sorted(r.items())) for r in rows),
            f"Checkpoint data: {kind}",
        )
    verdict = json.loads((out_dir / "verdict_summary.json").read_text(encoding="utf-8"))
    require(
        verdict["stage1_verdict"]
        in {
            "ADVANCE_TO_STAGE2_CONFIRMATION",
            "CLEAR_FAIL_GATE1",
            "CLEAR_FAIL_GATE2",
            "CLEAR_FAIL_BOTH_GATE1_AND_GATE2",
        },
        "Unexpected stage1_verdict",
    )

    check = replay(out_dir, neg_rows, pos_rows)
    require(
        check["stage1_verdict"] == verdict["stage1_verdict"]
        and check["crn_authorized"] is verdict["crn_b1_b2_authorized_by_d10"]
        and len(check["gate1"]) == verdict["gate1_clear_fail_count"]
        and len(check["gate2"]) + len(check["errata"])
        == verdict["gate2_clear_fail_count"],
        "verdict mismatch",
    )
    summary = {
        **check,
        "elapsed_seconds": verdict["elapsed_seconds"],
        "gate1_fails": verdict["gate1_clear_fail_count"],
        "gate2_fails": len(check["gate2"]),
        "stage1_verdict": verdict["stage1_verdict"],
        "trains_executed": verdict["trains_executed"],
    }
    print(json.dumps(summary, sort_keys=True))
    return summary


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT)
