"""Score human blind labels (s3a_blind_80_human_labels.jsonl) against developed_by_stage_norm_v1.

Supports stratified Horvitz-Thompson population-weighted accuracy, post-B1a-Hotfix surviving subset
comparison, per-keyword breakdown, Wilson 95% CI, and JSON report export.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


def wilson_ci(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def evaluate_blind_pack(
    pack_path: Path,
    human_path: Path,
    *,
    manifest_path: Path | None = None,
    fact_versions_path: Path | None = None,
) -> dict[str, Any]:
    pack_rows = [
        json.loads(line)
        for line in pack_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    human_rows = [
        json.loads(line)
        for line in human_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    pred_by_id = {r["sample_id"]: r for r in pack_rows}
    human_by_id = {r["sample_id"]: r["human_label"] for r in human_rows}

    cm: Counter[tuple[str, str]] = Counter()
    by_reason: dict[str, Counter[str]] = defaultdict(Counter)
    for sid, p in pred_by_id.items():
        hl = str(human_by_id.get(sid) or "MISSING")
        pred = str(p["event_stage_normalized"])
        cm[(hl, pred)] += 1
        by_reason[str(p["stage_norm_reason"])][hl] += 1

    dec_correct = cm[("COMPLETED", "COMPLETED")] + cm[("ONGOING", "ONGOING")]
    dec_total = sum(v for (hl, _), v in cm.items() if hl in ("COMPLETED", "ONGOING"))
    lo_all, hi_all = wilson_ci(dec_correct, dec_total)

    strata: dict[str, Any] = {}
    for st in ("COMPLETED", "ONGOING"):
        k_ok = cm[(st, st)]
        n_dec = cm[("COMPLETED", st)] + cm[("ONGOING", st)]
        n_all = n_dec + cm[("UNCERTAIN", st)]
        lo, hi = wilson_ci(k_ok, n_dec)
        strata[st] = {
            "decisive_correct": k_ok,
            "decisive_total": n_dec,
            "decisive_accuracy": round(k_ok / n_dec, 4) if n_dec else 0.0,
            "wilson_95ci": [round(lo, 4), round(hi, 4)],
            "total_including_uncertain": n_all,
        }

    report: dict[str, Any] = {
        "option_decision": "OPTION_A_KEEP_DEVELOPED_BY_STAGE_NORM_V1_NO_POSTHOC_RETUNING",
        "inv06_note": "Blind validation set R01 is held out strictly for evaluation; lexicon v1 is NOT retuned on this set.",
        "human_labels_sha256": hashlib.sha256(human_path.read_bytes()).hexdigest(),
        "total_pack": len(pred_by_id),
        "decisive_human_labels": dec_total,
        "uncertain_or_missing": len(pred_by_id) - dec_total,
        "unweighted_decisive_accuracy": round(dec_correct / dec_total, 4) if dec_total else 0.0,
        "unweighted_wilson_95ci": [round(lo_all, 4), round(hi_all, 4)],
        "confusion_matrix_human_vs_pred": {f"human={h}|pred={p}": c for (h, p), c in sorted(cm.items())},
        "per_stratum": strata,
        "by_reason": {k: dict(v) for k, v in sorted(by_reason.items())},
    }

    if manifest_path is not None and manifest_path.is_file():
        m = json.loads(manifest_path.read_text(encoding="utf-8"))
        sn = m.get("stage_norm_counts", {})
        pop_flip = int(sn.get("NORMALIZED_ONGOING_TO_COMPLETED", 0)) + int(
            sn.get("CROSS_CLAIM_RELEASED_BY_COMPLETED", 0)
        )
        pop_keep = sum(int(v) for k, v in sn.items() if k.startswith("RD_LEXICON_MATCH:"))
        pop_tot = pop_flip + pop_keep
        if pop_tot > 0:
            w_flip, w_keep = pop_flip / pop_tot, pop_keep / pop_tot
            p_flip = strata["COMPLETED"]["decisive_accuracy"]
            p_keep = strata["ONGOING"]["decisive_accuracy"]
            p_raw_in_flip = (
                cm[("ONGOING", "COMPLETED")] / strata["COMPLETED"]["decisive_total"]
                if strata["COMPLETED"]["decisive_total"]
                else 0.0
            )
            pop_acc = w_flip * p_flip + w_keep * p_keep
            pop_raw = w_flip * p_raw_in_flip + w_keep * p_keep
            report["population_weighted_horvitz_thompson"] = {
                "population_raw_ongoing_total": pop_tot,
                "weight_flipped": round(w_flip, 4),
                "weight_kept_ongoing": round(w_keep, 4),
                "stage_norm_v1_accuracy": round(pop_acc, 4),
                "raw_v5_baseline_accuracy": round(pop_raw, 4),
                "accuracy_gain_pp": round((pop_acc - pop_raw) * 100.0, 2),
            }

    if fact_versions_path is not None and fact_versions_path.is_file():
        fv_by_cid = {r["claim_id"]: r for r in pq.read_table(fact_versions_path).to_pylist()}
        surv = [sid for sid in pred_by_id if sid in fv_by_cid]
        cm_s = Counter((str(human_by_id.get(sid) or "MISSING"), str(fv_by_cid[sid]["event_stage_normalized"])) for sid in surv)
        ok_s = cm_s[("COMPLETED", "COMPLETED")] + cm_s[("ONGOING", "ONGOING")]
        dec_s = sum(v for (hl, _), v in cm_s.items() if hl in ("COMPLETED", "ONGOING"))
        n_fc = cm_s[("COMPLETED", "COMPLETED")] + cm_s[("ONGOING", "COMPLETED")]
        n_ko = cm_s[("COMPLETED", "ONGOING")] + cm_s[("ONGOING", "ONGOING")]
        p_fc = cm_s[("COMPLETED", "COMPLETED")] / n_fc if n_fc else 0.0
        p_ko = cm_s[("ONGOING", "ONGOING")] / n_ko if n_ko else 0.0
        ht = report.get("population_weighted_horvitz_thompson")
        pop_surv = round(ht["weight_flipped"] * p_fc + ht["weight_kept_ongoing"] * p_ko, 4) if ht else None
        report["post_b1a_hotfix_surviving_subset"] = {
            "survived_count": len(surv),
            "decisive_count": dec_s,
            "unweighted_decisive_accuracy": round(ok_s / dec_s, 4) if dec_s else 0.0,
            "flipped_accuracy": round(p_fc, 4),
            "kept_ongoing_accuracy": round(p_ko, 4),
            "population_weighted_accuracy": pop_surv,
            "confusion_matrix": {f"human={h}|pred={p}": c for (h, p), c in sorted(cm_s.items())},
        }

    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--pack",
        type=Path,
        default=Path("outputs/m1_prod_dryrun_20261210/s3a_developed_by_blind_validation_80.jsonl"),
    )
    ap.add_argument("--human", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, default=None)
    ap.add_argument("--fact-versions", type=Path, default=None)
    ap.add_argument("--out-json", type=Path, default=None)
    args = ap.parse_args()

    report = evaluate_blind_pack(
        args.pack,
        args.human,
        manifest_path=args.manifest,
        fact_versions_path=args.fact_versions,
    )
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
