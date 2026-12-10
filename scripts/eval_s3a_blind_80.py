"""Score human blind labels (s3a_blind_80_human_labels.jsonl) against developed_by_stage_norm_v1."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path


def wilson_ci(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--pack",
        type=Path,
        default=Path("outputs/m1_prod_dryrun_20261210/s3a_developed_by_blind_validation_80.jsonl"),
    )
    ap.add_argument("--human", type=Path, required=True)
    args = ap.parse_args()

    pred_by_id = {
        obj["sample_id"]: obj["event_stage_normalized"]
        for obj in (json.loads(line) for line in args.pack.read_text(encoding="utf-8").splitlines() if line.strip())
    }
    human_by_id = {
        obj["sample_id"]: obj["human_label"]
        for obj in (json.loads(line) for line in args.human.read_text(encoding="utf-8").splitlines() if line.strip())
    }

    cm: Counter[tuple[str, str]] = Counter()
    correct = 0
    decisive = 0
    uncertain = 0
    for sid, pred in pred_by_id.items():
        hl = human_by_id.get(sid)
        if hl not in ("COMPLETED", "ONGOING"):
            uncertain += 1
            continue
        decisive += 1
        cm[(hl, pred)] += 1
        if hl == pred:
            correct += 1

    lo, hi = wilson_ci(correct, decisive)
    report = {
        "total_pack": len(pred_by_id),
        "decisive_human_labels": decisive,
        "uncertain_or_missing": uncertain,
        "accuracy": round(correct / decisive, 4) if decisive else 0.0,
        "wilson_95ci": [round(lo, 4), round(hi, 4)],
        "confusion_matrix_human_vs_pred": {f"human={h}|pred={p}": c for (h, p), c in sorted(cm.items())},
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
