"""Independent verification suite for MAJ-01 and MAJ-02 remediation artifacts."""

from __future__ import annotations

import csv
import itertools
import json

import numpy as np
from manifest_remediation import (
    ORIG_CODE,
    ORIG_MANIFEST_SHA,
    ORIG_OUT,
    ORIG_REPORT_SHA,
    P1_CODE_SHA,
    P1_JSON_SHA,
    REM_OUT,
    digest,
    get,
    hj,
)
from pilot_bucket import (
    ARMS,
    BUCKET_LABELS,
    CONTRACTS,
    EXT,
    LOCK,
    NEG,
    OUT_CSV,
    OUT_JSON,
    OUT_MD,
    graph,
    identity,
    ratios,
    roles,
    scores,
    train_bucket,
    verify_split,
)


def verify_maj01() -> dict:
    # Original evidence files must remain untouched.
    assert digest(ORIG_OUT / "manifest.json") == ORIG_MANIFEST_SHA
    assert digest(ORIG_OUT / "REPORT.md") == ORIG_REPORT_SHA

    rem_manifest_path = REM_OUT / "manifest.json"
    m = get(rem_manifest_path)
    src = m["config"]["source_hashes"]
    art = m["artifacts"]["hashes"]

    assert len(src) == 9, f"Expected 9 source hashes, got {len(src)}"
    assert len(art) == 19, f"Expected 19 artifact hashes, got {len(art)}"
    assert src["p1_check.py"] == P1_CODE_SHA
    assert art["p1_check.json"] == P1_JSON_SHA

    # Every file on disk in original dirs matches manifest 100%.
    assert {p.name for p in ORIG_CODE.iterdir() if p.is_file()} == set(src)
    assert {
        p.name for p in ORIG_OUT.iterdir() if p.is_file() and p.name != "manifest.json"
    } == set(art)
    for k, v in src.items():
        assert digest(ORIG_CODE / k) == v, f"Source hash mismatch: {k}"
    for k, v in art.items():
        assert digest(ORIG_OUT / k) == v, f"Artifact hash mismatch: {k}"

    assert m["config_hash"] == hj(m["config"]) == m["inputs"]["config_hash"]
    assert m["output_hash"] == hj(art)
    assert m["supersedes"]["manifest_sha256"] == ORIG_MANIFEST_SHA
    return dict(
        status="PASS",
        source_count=len(src),
        artifact_count=len(art),
        manifest_sha256=digest(rem_manifest_path),
        config_hash=m["config_hash"],
        output_hash=m["output_hash"],
    )


def verify_maj02_anti_leakage_fixtures() -> dict:
    rng = np.random.default_rng(20261222)
    # 1200 entities: 600 fit, 300 cal (100 per bucket), 300 eval (100 per bucket).
    role = np.repeat([0, 1, 2], [600, 300, 300])
    bucket = np.concatenate(
        [
            np.repeat([0, 1, 2], 200),
            np.repeat([0, 1, 2], 100),
            np.repeat([0, 1, 2], 100),
        ]
    )
    x = rng.normal(size=(1200, 4))
    y = np.zeros((12, 1200), dtype=float)
    y[:8, :] = 0.10
    # Heteroscedastic bucket-specific calibration shifts.
    cal_shifts = {0: 0.30, 1: 0.20, 2: 0.15}
    for b_idx, shift in cal_shifts.items():
        y[8:12, (role == 1) & (bucket == b_idx)] = shift

    q_base, meta = train_bucket(x, y, role, bucket)
    for b_idx, b_label in enumerate(BUCKET_LABELS):
        assert meta["buckets"][b_label]["cal_ids"] == 100
        assert meta["buckets"][b_label]["cal_n"] == 400
        assert meta["buckets"][b_label]["order"] == 381
        np.testing.assert_allclose(
            q_base[bucket[role == 2] == b_idx], cal_shifts[b_idx], rtol=0, atol=1e-12
        )

    # Test 1: NaN out all non-fit entries in blocks 0-7 and non-cal entries in blocks 8-11.
    y_masked = y.copy()
    y_masked[:8, role != 0] = np.nan
    y_masked[8:12, role != 1] = np.nan
    q_masked, _ = train_bucket(x, y_masked, role, bucket)
    np.testing.assert_array_equal(q_base, q_masked)

    # Test 2: Corrupt cal values of other buckets (should not alter target bucket's offset or q).
    for target_b in (0, 1, 2):
        y_other = y.copy()
        y_other[8:12, (role == 1) & (bucket != target_b)] += 999.0
        q_other, meta_other = train_bucket(x, y_other, role, bucket)
        lbl = BUCKET_LABELS[target_b]
        assert meta_other["buckets"][lbl]["offset"] == meta["buckets"][lbl]["offset"]
        np.testing.assert_array_equal(
            q_base[bucket[role == 2] == target_b],
            q_other[bucket[role == 2] == target_b],
        )

    # Test 3: AUROC tie handling & empty positive cell.
    for arr in ([0, 1], [-1, 0, 1], [2, 4]):
        neg, pos = np.array(arr), np.array([0, 1])
        actual = ratios(scores(neg, pos))[0]
        expected = np.mean(
            [(int(a > b) + int(a >= b)) / 2 for a, b in itertools.product(pos, neg)]
        )
        assert actual[2] == expected
    assert np.isnan(ratios(scores(np.array([0]), np.array([])))[0, 1:3]).all()
    return dict(
        status="PASS",
        checks=[
            "fit_cal_role_mask_nan_invariance",
            "per_bucket_cal_isolation",
            "order_statistic_ceil_0.95_n_plus_1",
            "auroc_ties_and_empty_cells",
        ],
    )


def verify_maj02_outputs() -> dict:
    assert digest(LOCK) == get(OUT_JSON)["lock"]
    assert get(LOCK) == dict(**identity(), split_sha=CONTRACTS["roles.json"])
    verify_split()

    pilot = get(OUT_JSON)
    old_pilot = get(ORIG_OUT / "pilot.json")

    with OUT_CSV.open(encoding="utf-8") as f:
        csv_rows = list(csv.DictReader(f))
    assert len(csv_rows) == 648
    csv_index = {
        (r["dataset"], r["family"], r["arm"], r["group"]): r for r in csv_rows
    }
    assert len(csv_index) == 648

    within_bucket_auroc_checked = 0
    for ds in EXT:
        n_eval = int((roles(graph(ds)["token"]) == 2).sum())
        for family, arm in itertools.product(NEG, ARMS):
            key = f"{family}/{arm}"
            grps = pilot["results"][ds][key]["groups"]
            old_grps = old_pilot["results"][ds][key]["groups"]
            assert grps["all"]["negatives"] == 4 * n_eval
            for field in ("fp", "tp", "positives", "negatives"):
                assert (
                    sum(grps[g][field] for g in ("one", "multi"))
                    == grps["all"][field]
                )
                assert (
                    sum(grps[g][field] for g in BUCKET_LABELS) == grps["all"][field]
                )
            for label, row in grps.items():
                # Sample counts must match original homoscedastic P4 identically.
                old_row = old_grps[label]
                for count_key in (
                    "negatives",
                    "positives",
                    "ids_negative",
                    "ids_positive",
                ):
                    assert row[count_key] == old_row[count_key], (
                        ds,
                        key,
                        label,
                        count_key,
                    )
                assert (
                    row["positives"]
                    == pilot["results"][ds][f"{family}/D"]["groups"][label]["positives"]
                )
                # Within any single degree bucket, adding a constant bucket offset preserves AUROC.
                if label in BUCKET_LABELS and row["auroc"]["value"] is not None:
                    assert (
                        abs(row["auroc"]["value"] - old_row["auroc"]["value"]) < 1e-12
                    ), (ds, key, label)
                    within_bucket_auroc_checked += 1
                # Verify CSV matches JSON exactly.
                crow = csv_index[ds, family, arm, label]
                assert int(crow["fp"]) == row["fp"]
                assert int(crow["negatives"]) == row["negatives"]
                assert int(crow["tp"]) == row["tp"]
                assert int(crow["positives"]) == row["positives"]
                totals = np.sum(row["block_counts"], axis=0)
                for i, metric in enumerate(("fpr", "sensitivity", "auroc", "pinball")):
                    v = row[metric]["value"]
                    if totals[2 * i + 1]:
                        assert abs(v - totals[2 * i] / totals[2 * i + 1]) < 1e-12
                        assert abs(float(crow[metric]) - v) < 1e-12
                    else:
                        assert v is None and crow[metric] == ""

    assert within_bucket_auroc_checked > 0
    return dict(
        status="PASS",
        csv_rows=len(csv_rows),
        within_bucket_auroc_invariance_checked=within_bucket_auroc_checked,
        freeze_sha256=digest(LOCK),
        json_sha256=digest(OUT_JSON),
        csv_sha256=digest(OUT_CSV),
        md_sha256=digest(OUT_MD),
    )


def main() -> None:
    report = dict(
        maj01=verify_maj01(),
        maj02_fixtures=verify_maj02_anti_leakage_fixtures(),
        maj02_outputs=verify_maj02_outputs(),
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
