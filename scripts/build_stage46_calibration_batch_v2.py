"""Deterministic builder for Stage 4.6 60-body 18-month calibration batch v2."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

SEED = "20261203-v2"
ALL_18_MONTHS = [
    "2025-03", "2025-04", "2025-05", "2025-06", "2025-07", "2025-08",
    "2025-09", "2025-10", "2025-11", "2025-12", "2026-01", "2026-02",
    "2026-03", "2026-04", "2026-05", "2026-06", "2026-07", "2026-08",
]
STRATUM_DEFS = [
    (("vnexpress_sohoa", True), 0),
    (("vnexpress_sohoa", False), 5),
    (("tuoitre_congnghe", True), 10),
    (("tuoitre_congnghe", False), 14),
]


def build_calibration_batch_v2(eligible_queue_path: Path) -> tuple[list[dict], dict]:
    elig_sha = hashlib.sha256(eligible_queue_path.read_bytes()).hexdigest()
    eligible_rows = [
        json.loads(line)
        for line in eligible_queue_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    strata: dict[tuple[str, bool], dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for rec in eligible_rows:
        src = rec["source_ids"][0]
        kw = rec["keyword_matched"]
        days = sorted(mp["v3_publication_day"] for mp in rec["memberships"] if mp["v3_publication_day"])
        month = days[0][:7] if days else "UNKNOWN"
        strata[(src, kw)][month].append(rec)

    for key in strata:
        for m in strata[key]:
            strata[key][m].sort(
                key=lambda r: hashlib.sha256(f"{SEED}:{r['body_variant_id']}".encode()).hexdigest()
            )

    cal_v2: list[dict] = []
    stratum_counts: dict[str, int] = {}
    month_counts: Counter[str] = Counter()

    for key, offset in STRATUM_DEFS:
        by_month = strata[key]
        ordered_months = ALL_18_MONTHS[offset:] + ALL_18_MONTHS[:offset]
        picked = []
        idx = 0
        while len(picked) < 15:
            progress = False
            for m in ordered_months:
                if len(picked) >= 15:
                    break
                if idx < len(by_month[m]):
                    base = dict(by_month[m][idx])
                    base["calibration_stratum"] = f"{key[0]}|kw={key[1]}"
                    base["calibration_month"] = m
                    base["review_template"] = {
                        "reviewer_id": None,
                        "independent_reviewer_id": None,
                        "independent_review_status": "NOT_STARTED",
                        "review_status": "UNREVIEWED",
                        "full_body_reviewed": False,
                        "reviewed_text_scope": None,
                        "body_text_sha256_verified": base["body_text_sha256"],
                        "domain_relevant": None,
                        "domain_rationale": None,
                        "ontology_relation_possible": None,
                        "candidate_relation_ids": [],
                        "spans": [],
                        "pending_reason": None,
                        "review_duration_seconds": None,
                    }
                    picked.append(base)
                    month_counts[m] += 1
                    progress = True
            if not progress:
                break
            idx += 1
        stratum_counts[f"{key[0]}|kw={key[1]}"] = len(picked)
        cal_v2.extend(picked)

    payload_bytes = ("\n".join(json.dumps(r, ensure_ascii=False) for r in cal_v2) + "\n").encode("utf-8")
    batch_sha = hashlib.sha256(payload_bytes).hexdigest()
    manifest = {
        "batch_id": "stage46_calibration_batch_60_v2",
        "algorithm": "stratified_source_keyword_staggered_18_months_sha256_v2",
        "seed": SEED,
        "source_queue_sha256": elig_sha,
        "batch_sha256": batch_sha,
        "total_bodies": len(cal_v2),
        "months_covered_count": len(month_counts),
        "missing_months": [m for m in ALL_18_MONTHS if month_counts[m] == 0],
        "stratum_counts": stratum_counts,
        "month_counts": dict(sorted(month_counts.items())),
    }
    return cal_v2, manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--eligible-queue",
        type=Path,
        default=Path("docs/audit/M1-S46-REVIEW-READINESS-03/review_eligible_queue.jsonl"),
    )
    args = parser.parse_args()
    _, manifest = build_calibration_batch_v2(args.eligible_queue)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
