"""Freeze Stage 4.6 Production bundle (filter_policy_v5 + tier1_high_recall_lexicon_v1_2 + FNR v1.2 PASS)."""

from __future__ import annotations

import collections
import datetime
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from prepare_s46_cleanup_and_fnr_v1_1 import (
    EXP_ROOT,
    REPO_ROOT,
    TWIN_PAIRS,
    WORKSPACE,
    _connected_components,
    _load_jsonl,
)
from prepare_s46_fnr_v1_2 import _scan_lexicon

OUT_DIR = REPO_ROOT / "outputs" / "m1_s46_production_20261209"
LEXICON_V1_2 = REPO_ROOT / "config" / "tier1_high_recall_lexicon_v1_2.yaml"
FNR_V1_2_REPORT = (
    EXP_ROOT / "fnr_v1_2_delta_2_R01_20261209" / "fnr_validation_report_v1_2.json"
)
RESOLVED_DATES = WORKSPACE / "body_publication_dates_resolved.json"

HUMAN_REVIEW_FILES = [
    EXP_ROOT / "tier1_vnexpress_exports_R01_20261209_full" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_tuoitre_exports_R01" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_genk_exports_R01_20261209" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_vietnamnet_exports_R01_20261209_v2" / "merged" / "content_reviews.json",
    EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_cleanup_27" / "content_reviews.json",
    EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_delta_4" / "content_reviews.json",
    EXP_ROOT / "fnr_v1_2_delta_2_R01_20261209" / "merged_delta_2" / "content_reviews.json",
    EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_fnr_200_v1_1" / "content_reviews.json",
    EXP_ROOT / "fnr_v1_2_delta_2_R01_20261209" / "merged_fnr_200_v1_2" / "content_reviews.json",
]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except Exception:
        return "UNKNOWN"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fnr_rep = json.loads(FNR_V1_2_REPORT.read_text(encoding="utf-8"))
    if fnr_rep.get("status") != "PASS":
        raise RuntimeError(f"FNR v1.2 report is not PASS: {fnr_rep.get('status')}")
    fnr_sample_ids = set(fnr_rep["sample_body_variant_ids"])

    lex_sha = _sha256_file(LEXICON_V1_2)
    fnr_sha = _sha256_file(FNR_V1_2_REPORT)

    all_rows = _load_jsonl(WORKSPACE / "merged_body_queue.jsonl")
    by_id = {str(r["body_variant_id"]): r for r in all_rows}
    comps = _connected_components(list(by_id.keys()), TWIN_PAIRS)
    matched_v1_2, _ = _scan_lexicon(all_rows, LEXICON_V1_2, comps)

    dates_map: dict[str, dict[str, str]] = (
        json.loads(RESOLVED_DATES.read_text(encoding="utf-8"))
        if RESOLVED_DATES.exists()
        else {}
    )

    # Load all human reviews (FNR v1 first, then Tier-1 + cleanups + FNR v1.1/v1.2)
    reviews: dict[str, dict[str, Any]] = {}
    fnr_v1_files = list((EXP_ROOT / "fnr_200_exports_R01").rglob("content_reviews.json"))
    for r in json.loads(fnr_v1_files[0].read_text(encoding="utf-8"))["content_reviews"]:
        reviews[str(r["body_variant_id"])] = r
    for path in HUMAN_REVIEW_FILES:
        for r in json.loads(path.read_text(encoding="utf-8"))["content_reviews"]:
            reviews[str(r["body_variant_id"])] = r

    # Fail-closed checks
    missing_tier1 = [bvid for bvid in matched_v1_2 if bvid not in reviews]
    if missing_tier1:
        raise RuntimeError(f"Tier-1 v1.2 missing human reviews: {len(missing_tier1)}")
    missing_fnr = [bvid for bvid in fnr_sample_ids if bvid not in reviews]
    if missing_fnr:
        raise RuntimeError(f"FNR v1.2 sample missing human reviews: {len(missing_fnr)}")

    decisions: list[dict[str, Any]] = []
    include_queue: list[dict[str, Any]] = []
    reason_counts: collections.Counter[str] = collections.Counter()
    audit_buckets: dict[str, list[str]] = {
        "INCLUDE": [],
        "EXCLUDE_HUMAN": [],
        "OUTSIDE_DOMAIN_TIER1_VERIFIED": [],
    }

    for row in all_rows:
        bvid = str(row["body_variant_id"])
        dm = dates_map.get(bvid, {})
        pub_day = dm.get("publication_day") or str(row.get("publication_day") or "")
        win_6m = dm.get("window_6m") or str(row.get("window_6m") or "UNKNOWN")
        rev = reviews.get(bvid)
        if rev is not None:
            if rev.get("domain_relevant") and rev.get("ontology_relation_possible"):
                decision = "INCLUDE"
                reason_code = "INCLUDED_HUMAN_VERIFIED"
                audit_buckets["INCLUDE"].append(bvid)
            elif rev.get("domain_relevant"):
                decision = "EXCLUDE"
                reason_code = "NO_RELEVANT_RELATION"
                audit_buckets["EXCLUDE_HUMAN"].append(bvid)
            else:
                decision = "EXCLUDE"
                reason_code = "OUTSIDE_DOMAIN"
                audit_buckets["EXCLUDE_HUMAN"].append(bvid)
            dec_row = {
                "body_variant_id": bvid,
                "source_id": row["source_id"],
                "cohort": row["cohort"],
                "publication_day": pub_day,
                "window_6m": win_6m,
                "body_file": row["body_file"],
                "body_text_sha256": row["body_text_sha256"],
                "tier1_v1_2_matched": bvid in matched_v1_2,
                "decision": decision,
                "reason_code": reason_code,
                "reviewer_id": rev.get("reviewer_id"),
                "relation_ids": rev.get("relation_ids") or [],
            }
        else:
            decision = "EXCLUDE"
            reason_code = "OUTSIDE_DOMAIN_TIER1_VERIFIED"
            audit_buckets["OUTSIDE_DOMAIN_TIER1_VERIFIED"].append(bvid)
            dec_row = {
                "body_variant_id": bvid,
                "source_id": row["source_id"],
                "cohort": row["cohort"],
                "publication_day": pub_day,
                "window_6m": win_6m,
                "body_file": row["body_file"],
                "body_text_sha256": row["body_text_sha256"],
                "tier1_v1_2_matched": False,
                "decision": decision,
                "reason_code": reason_code,
                "reviewer_id": None,
                "basis": {
                    "policy_version": "filter_policy_v5",
                    "tier1_lexicon_version": "1.2.0",
                    "tier1_lexicon_sha256": lex_sha,
                    "fnr_validation_report_sha256": fnr_sha,
                    "fnr_status": "PASS",
                },
            }
        reason_counts[reason_code] += 1
        decisions.append(dec_row)
        if decision == "INCLUDE":
            include_queue.append({
                **row,
                "publication_day": pub_day,
                "window_6m": win_6m,
                "relation_ids": dec_row["relation_ids"],
            })

    # Deterministic 3-stratum audit sample (20 per stratum)
    audit_samples: dict[str, list[str]] = {}
    for stratum, ids in audit_buckets.items():
        if len(ids) < 20:
            raise RuntimeError(f"Audit stratum {stratum} has < 20 rows: {len(ids)}")
        sorted_ids = sorted(
            ids,
            key=lambda x: hashlib.sha256(f"s46_audit_v2|{stratum}|{x}".encode("utf-8")).hexdigest(),
        )
        audit_samples[stratum] = sorted_ids[:20]

    out_full = OUT_DIR / "stage46_decisions_full_8746.jsonl"
    out_inc = OUT_DIR / "stage46_include_queue_3126.jsonl"
    out_full.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in decisions) + "\n", encoding="utf-8"
    )
    out_inc.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in include_queue) + "\n", encoding="utf-8"
    )

    manifest = {
        "schema": "s46_production_bundle_v5_manifest_v1",
        "created_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "git_commit": _git_commit(),
        "amendment_id": "AMEND-2026-006",
        "decision_id": "approve_amend_2026_006_s46_v5_and_s49_v5_20261209",
        "policy_version": "filter_policy_v5",
        "audit_version": "stage46_membership_audit_v2",
        "inputs": {
            "tier1_lexicon_path": str(LEXICON_V1_2.relative_to(REPO_ROOT)),
            "tier1_lexicon_sha256": lex_sha,
            "fnr_validation_report_path": str(FNR_V1_2_REPORT.relative_to(REPO_ROOT)),
            "fnr_validation_report_sha256": fnr_sha,
        },
        "counts": {
            "total_corpus": len(decisions),
            "tier1_v1_2_matched": len(matched_v1_2),
            "human_reviewed_total": len(reviews),
            "pending": 0,
            "include_total": len(include_queue),
            "by_reason_code": dict(reason_counts),
        },
        "audit_3_strata_counts": {k: len(v) for k, v in audit_samples.items()},
        "outputs": {
            "decisions_full_jsonl": str(out_full.relative_to(REPO_ROOT)),
            "decisions_full_sha256": _sha256_file(out_full),
            "include_queue_jsonl": str(out_inc.relative_to(REPO_ROOT)),
            "include_queue_sha256": _sha256_file(out_inc),
        },
    }
    out_manifest = OUT_DIR / "stage46_production_manifest.json"
    out_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
