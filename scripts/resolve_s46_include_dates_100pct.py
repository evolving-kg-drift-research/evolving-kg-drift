"""Resolve 100% evidence_observed_at (publication_day) for all 3,126 INCLUDE articles using Stage 4.6 v3 parser."""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from kg_pipeline.stage_4_6 import publication_evidence  # noqa: E402

S46_PROD = REPO_ROOT / "outputs" / "m1_s46_production_20261209"
S44_WS = REPO_ROOT / "outputs" / "m1_s44_parser_v3_preexec_01" / "workspace"
S44_TABLES = S44_WS / "runs" / "m1_s44_parser_v3_02" / "tables"

QUARTERLY_6 = [
    ("Q1", "2025-03-01", "2025-05-31"),
    ("Q2", "2025-06-01", "2025-08-31"),
    ("Q3", "2025-09-01", "2025-11-30"),
    ("Q4", "2025-12-01", "2026-02-28"),
    ("Q5", "2026-03-01", "2026-05-31"),
    ("Q6", "2026-06-01", "2026-08-31"),
]

BIMONTHLY_9 = [
    ("B1", "2025-03-01", "2025-04-30"),
    ("B2", "2025-05-01", "2025-06-30"),
    ("B3", "2025-07-01", "2025-08-31"),
    ("B4", "2025-09-01", "2025-10-31"),
    ("B5", "2025-11-01", "2025-12-31"),
    ("B6", "2026-01-01", "2026-02-28"),
    ("B7", "2026-03-01", "2026-04-30"),
    ("B8", "2026-05-01", "2026-06-30"),
    ("B9", "2026-07-01", "2026-08-31"),
]


def _bucket(day: str, ranges: list[tuple[str, str, str]]) -> str:
    d = (day or "").strip()[:10]
    if len(d) < 10:
        return "UNKNOWN"
    for name, start, end in ranges:
        if start <= d <= end:
            return name
    return "OUTSIDE_WINDOW"


def _window_6m(day: str) -> str:
    d = (day or "").strip()[:10]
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
    inc_rows = [
        json.loads(line)
        for line in (S46_PROD / "stage46_include_queue_3126.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    # Map body_variant_id -> raw HTML blob paths + URLs for existing_s45
    dm_rows = pq.read_table(S44_TABLES / "document_memberships.parquet").to_pylist()
    sv_path = S44_TABLES / "source_versions.parquet"
    sv_rows = pq.read_table(sv_path).to_pylist() if sv_path.exists() else []
    ret_path = S44_TABLES / "retrievals.parquet"
    ret_rows = pq.read_table(ret_path).to_pylist() if ret_path.exists() else []
    rsv_rows = pq.read_table(S44_TABLES / "raw_source_versions.parquet").to_pylist()

    urls_by_hash: dict[str, list[str]] = collections.defaultdict(list)
    blob_by_hash: dict[str, Path] = {}
    for r in sv_rows:
        h = str(r.get("raw_blob_sha256") or "").strip()
        u = str(r.get("canonical_or_final_url") or "").strip()
        if h and u and u not in urls_by_hash[h]:
            urls_by_hash[h].append(u)
    for r in ret_rows:
        h = str(r.get("raw_blob_sha256") or "").strip()
        if not h:
            continue
        for key in ("requested_url", "final_url"):
            u = str(r.get(key) or "").strip()
            if u and u not in urls_by_hash[h]:
                urls_by_hash[h].append(u)
    for r in rsv_rows:
        h = str(r.get("content_hash_sha256") or "").strip()
        u = str(r.get("url") or "").strip()
        p = str(r.get("raw_blob_path") or "").strip()
        if h and u and u not in urls_by_hash[h]:
            urls_by_hash[h].append(u)
        if h and p and h not in blob_by_hash:
            candidates = [S44_WS / p, REPO_ROOT / p]
            p_path = Path(p)
            if p_path.is_absolute():
                candidates.append(p_path)
            for cand in candidates:
                if cand.exists():
                    blob_by_hash[h] = cand
                    break

    hashes_by_bv: dict[str, list[str]] = collections.defaultdict(list)
    for dm in dm_rows:
        bvid = str(dm.get("body_variant_id") or "")
        h = str(dm.get("raw_blob_sha256") or "").strip()
        if bvid and h and h not in hashes_by_bv[bvid]:
            hashes_by_bv[bvid].append(h)

    out_rows: list[dict[str, Any]] = []
    win6_cnt: collections.Counter[str] = collections.Counter()
    q6_cnt: collections.Counter[str] = collections.Counter()
    b9_cnt: collections.Counter[str] = collections.Counter()
    src_win_cnt: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    unresolved_ids: list[str] = []
    unresolved_diagnostics: list[dict[str, Any]] = []

    for row in inc_rows:
        bvid = str(row["body_variant_id"])
        pub_day = str(row.get("publication_day") or "").strip()[:10]
        pub_iso = pub_day
        pub_source = "stage_4_3_expansion" if row.get("cohort") != "existing_s45" else "existing_cached"
        last_ev_status: str | None = None

        if row.get("cohort") == "existing_s45" and (not pub_day or len(pub_day) < 10):
            for h in hashes_by_bv.get(bvid, []):
                blob_path = blob_by_hash.get(h)
                if blob_path is None:
                    # Fallback to standard CAS layout
                    for base in (S44_WS, REPO_ROOT):
                        cand = base / "data" / "raw" / "stage_4_4" / "blobs" / "sha256" / h[:2] / f"{h}.bin"
                        if cand.exists():
                            blob_path = cand
                            break
                if blob_path is None:
                    last_ev_status = "BLOB_MISSING"
                    continue
                ev = publication_evidence(blob_path.read_bytes(), urls_by_hash.get(h, []))
                last_ev_status = str(ev.get("status") or "UNKNOWN")
                if ev.get("status") == "PASS" and ev.get("day"):
                    pub_day = str(ev["day"])
                    pub_iso = str(ev.get("datetime_utc") or pub_day)
                    pub_source = f"stage_4_6_v3:{ev.get('rule_version', 'pass')}"
                    break

        w6 = _window_6m(pub_day)
        q6 = _bucket(pub_day, QUARTERLY_6)
        b9 = _bucket(pub_day, BIMONTHLY_9)
        if w6 == "UNKNOWN":
            unresolved_ids.append(bvid)
            if len(unresolved_diagnostics) < 10:
                unresolved_diagnostics.append(
                    {
                        "body_variant_id": bvid,
                        "source_id": str(row["source_id"]),
                        "last_ev_status": last_ev_status or "NO_HASH",
                    }
                )

        win6_cnt[w6] += 1
        q6_cnt[q6] += 1
        b9_cnt[b9] += 1
        src_win_cnt[str(row["source_id"])][w6] += 1
        out_rows.append({
            **row,
            "publication_day": pub_day,
            "evidence_observed_at": pub_iso,
            "publication_date_source": pub_source,
            "window_6m": w6,
            "quarter_6": q6,
            "bimonth_9": b9,
        })

    out_jsonl = S46_PROD / "stage46_include_3126_with_dates.jsonl"
    out_jsonl.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in out_rows) + "\n", encoding="utf-8"
    )
    profile = {
        "total_include": len(out_rows),
        "resolved_count": len(out_rows) - len(unresolved_ids),
        "unresolved_count": len(unresolved_ids),
        "unresolved_sample": unresolved_ids[:10],
        "unresolved_diagnostics": unresolved_diagnostics,
        "window_6m": dict(sorted(win6_cnt.items())),
        "quarterly_6": dict(sorted(q6_cnt.items())),
        "bimonthly_9": dict(sorted(b9_cnt.items())),
        "by_source_window_6m": {s: dict(sorted(c.items())) for s, c in sorted(src_win_cnt.items())},
    }
    (S46_PROD / "stage46_include_temporal_profile.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(profile, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
