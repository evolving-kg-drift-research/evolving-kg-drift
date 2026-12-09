"""Resolve publication dates/windows for existing_s45 bodies and inspect modality prerequisites."""

from __future__ import annotations

import collections
import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parents[1]
EXP_ROOT = REPO_ROOT / "outputs" / "m1_s45_expansion_full_20261208"
WORKSPACE = EXP_ROOT / "workspace"
S44_TABLES = (
    REPO_ROOT
    / "outputs"
    / "m1_s44_parser_v3_preexec_01"
    / "workspace"
    / "runs"
    / "m1_s44_parser_v3_02"
    / "tables"
)

REVIEW_FILES = [
    EXP_ROOT / "tier1_vnexpress_exports_R01_20261209_full" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_tuoitre_exports_R01" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_genk_exports_R01_20261209" / "merged" / "content_reviews.json",
    EXP_ROOT / "tier1_vietnamnet_exports_R01_20261209_v2" / "merged" / "content_reviews.json",
    EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_cleanup_27" / "content_reviews.json",
    EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_delta_4" / "content_reviews.json",
]


def _to_window_6m(date_str: str) -> str:
    d = (date_str or "").strip()[:10]
    if len(d) < 10:
        return "UNKNOWN"
    if "2025-03-01" <= d <= "2025-08-31":
        return "W1_2025-03_to_2025-08"
    if "2025-09-01" <= d <= "2026-02-28":
        return "W2_2025-09_to_2026-02"
    if "2026-03-01" <= d <= "2026-08-31":
        return "W3_2026-03_to_2026-08"
    return "OUTSIDE_WINDOW"


def main() -> None:
    queue_rows = [
        json.loads(line)
        for line in (WORKSPACE / "merged_body_queue.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    # 1. Build body_variant_id -> published_at_declared via document_memberships + raw_source_versions
    rsv_rows = pq.read_table(S44_TABLES / "raw_source_versions.parquet").to_pylist()
    dm_rows = pq.read_table(S44_TABLES / "document_memberships.parquet").to_pylist()
    bv_rows = pq.read_table(S44_TABLES / "body_variants.parquet").to_pylist()

    pub_by_hash: dict[str, str] = {}
    for r in rsv_rows:
        pub = str(r.get("published_at_declared") or r.get("archive_or_revision_datetime") or "").strip()[:10]
        h = str(r.get("content_hash_sha256") or "").strip()
        if pub and h and h not in pub_by_hash:
            pub_by_hash[h] = pub

    pub_by_bv: dict[str, str] = {}
    for dm in dm_rows:
        bvid = str(dm.get("body_variant_id") or "")
        h = str(dm.get("raw_blob_sha256") or "").strip()
        if bvid and h and bvid not in pub_by_bv and h in pub_by_hash:
            pub_by_bv[bvid] = pub_by_hash[h]

    quality_flag_counts: collections.Counter[str] = collections.Counter()
    for bv in bv_rows:
        raw_flags = bv.get("quality_flags_json") or "[]"
        try:
            flags = json.loads(raw_flags) if isinstance(raw_flags, str) else raw_flags
        except json.JSONDecodeError:
            flags = []
        if isinstance(flags, list):
            for fl in flags:
                quality_flag_counts[str(fl)] += 1

    # 2. Load INCLUDE set
    fnr_v1_files = list((EXP_ROOT / "fnr_200_exports_R01").rglob("content_reviews.json"))
    reviews: dict[str, dict[str, Any]] = {}
    for r in json.loads(fnr_v1_files[0].read_text(encoding="utf-8"))["content_reviews"]:
        reviews[str(r["body_variant_id"])] = r
    for path in REVIEW_FILES:
        for r in json.loads(path.read_text(encoding="utf-8"))["content_reviews"]:
            reviews[str(r["body_variant_id"])] = r
    fnr_v1_1_path = EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_fnr_200_v1_1" / "content_reviews.json"
    for r in json.loads(fnr_v1_1_path.read_text(encoding="utf-8"))["content_reviews"]:
        bvid = str(r["body_variant_id"])
        if bvid not in reviews:
            reviews[bvid] = r

    resolved_dates: dict[str, dict[str, str]] = {}
    include_by_window: collections.Counter[str] = collections.Counter()
    include_by_src_win: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    resolved_existing = 0
    unresolved_existing = 0

    for row in queue_rows:
        bvid = str(row["body_variant_id"])
        src = str(row["source_id"])
        pub_day = str(row.get("publication_day") or "").strip()
        win = str(row.get("window_6m") or "UNKNOWN").strip()
        if row.get("cohort") == "existing_s45":
            pub = pub_by_bv.get(bvid, "")
            if pub:
                pub_day = pub
                win = _to_window_6m(pub)
                resolved_existing += 1
            else:
                unresolved_existing += 1
        resolved_dates[bvid] = {"source_id": src, "publication_day": pub_day, "window_6m": win}
        rev = reviews.get(bvid)
        if rev and rev.get("domain_relevant") and rev.get("ontology_relation_possible"):
            include_by_window[win] += 1
            include_by_src_win[src][win] += 1

    (WORKSPACE / "body_publication_dates_resolved.json").write_text(
        json.dumps(resolved_dates, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    report = {
        "existing_s45_resolved_dates": resolved_existing,
        "existing_s45_unresolved_dates": unresolved_existing,
        "include_by_window_resolved": dict(sorted(include_by_window.items())),
        "include_by_source_window_resolved": {
            s: dict(sorted(c.items())) for s, c in sorted(include_by_src_win.items())
        },
        "s44_quality_flag_counts": dict(quality_flag_counts.most_common(20)),
    }
    (WORKSPACE / "s46_production_prereqs_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
