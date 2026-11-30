"""S410-DEV-05: offline reconciliation of the 8 remaining R21/R41 VnExpress claims. No network.

Modes, run once each in order:
  lock    writes scope_lock.json. Reads claim spans, DEV-01/02/04/04B metadata and
          authenticates the two DEV-02 proof logs by SHA-256. It does NOT read any
          capture body or locator line.
  verify  reads locator lines and raw bytes, reuses the DEV-04B parser
          (vne-title-sapo-article-v1) and the DEV-04B match rule, then writes outputs.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import s410_dev04_archive_probe as p  # noqa: E402

from kg_pipeline.hashing import sha256_json, sha256_text  # noqa: E402

AUDIT_ID = "S410-DEV-05"
RUN_ID = p.RUN_ID
OUT = p.REPO / "docs/audit/S410-DEV-05" / RUN_ID
LOCK_PATH = OUT / "scope_lock.json"
TRACE_PATH = OUT / "claim_trace.csv"
SUMMARY_PATH = OUT / "dev05_summary.json"
D04B = p.REPO / "docs/audit/S410-DEV-04B" / RUN_ID
S44_RECONCILIATION = p.REPO / "docs/audit/S44-004/20261128T104345Z/reconciliation/s44_004_reconciliation.json"
ZIP_PATH = p.REPO / "evolving-kg-drift.zip"
ZIP_PREFIX = "evolving-kg-drift/"
TARGET_CLAIMS = {
    "R21": ["R21::c002", "R21::c004", "R21::c006", "R21::c007", "R21::c008"],
    "R41": ["R41::c006", "R41::c007", "R41::c009"],
}
VNEXPRESS_TOTAL = 185
DEV_TOTAL = 319
VNEXPRESS_BEFORE = 177
DEV_BEFORE = 304
TRACE_FIELDS = [
    "claim_id", "reading_id", "claim_index", "primary_url", "old_dev_evidence_observed_at",
    "dev04b_reviewed_candidates", "new_dev02_candidates", "same_time_byte_check",
    "verified_capture_utc", "verified_candidate", "verified_span_offsets",
    "final_status", "reason_code", "Dev_T1_eligibility", "Dev_T2_eligibility", "Dev_T3_eligibility",
    "lag_days_vs_old",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def find_strings(obj: Any, key: str):
    if isinstance(obj, dict):
        for name, value in obj.items():
            if name == key:
                yield value
            yield from find_strings(value, key)
    elif isinstance(obj, list):
        for value in obj:
            yield from find_strings(value, key)


def authenticate_log(member: str) -> dict[str, Any]:
    reconciliation = json.loads(S44_RECONCILIATION.read_text(encoding="utf-8"))
    authenticated = [v for v in find_strings(reconciliation, member) if isinstance(v, str)]
    with zipfile.ZipFile(ZIP_PATH) as archive:
        digest = hashlib.sha256(archive.read(ZIP_PREFIX + member)).hexdigest()
    return {
        "member": member, "authenticated_sha256": authenticated, "zip_member_sha256": digest,
        "match": digest in authenticated,
    }


def load_claims() -> list[dict[str, Any]]:
    adjudicated = p.load_adjudicated_index()
    rows = {r["claim_id"]: r for r in csv.DictReader(open(p.DEV01_DIR / "claim_trace.csv", encoding="utf-8", newline=""))}
    trace_4b = {t["claim_id"]: t for t in json.loads((D04B / "offline_trace.json").read_text(encoding="utf-8"))["traces"]}
    claims = []
    for cid in [c for ids in TARGET_CLAIMS.values() for c in ids]:
        row = rows[cid]
        reading_id, index = row["reading_id"], int(row["claim_index"])
        article = (p.ARTICLES_DIR / f"{reading_id}.txt").read_text(encoding="utf-8")
        assert sha256_text(article) == row["delivered_text_sha256"], cid
        spans = adjudicated[(reading_id, index)]["evidence_spans"]
        hashes = []
        for span in spans:
            snippet = article[span["start"]:span["end"]]
            assert snippet == span["text"], cid
            hashes.append(sha256_text(snippet))
        assert len(spans) == int(row["span_count"]) and sha256_json(hashes) == row["span_text_hash_computed"], cid
        claims.append({
            "claim_id": cid, "reading_id": reading_id, "claim_index": index, "primary_url": row["primary_url"],
            "old_dev_evidence_observed_at": row["old_dev_evidence_observed_at"],
            "spans": [{"start": s["start"], "end": s["end"], "text": s["text"], "text_sha256": sha256_text(s["text"])} for s in spans],
            "dev04b_candidates": [
                {"capture_utc": c["time"], "statuses": c["statuses"], "match": c["match"]}
                for c in trace_4b[cid]["candidates"]
            ],
        })
    return claims


def load_candidates(claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    urls = sorted({c["primary_url"] for c in claims})
    dev02 = [r for r in csv.DictReader(open(p.DEV02_DIR / "sv_recovery_candidates.csv", encoding="utf-8", newline=""))
             if r["archived_original_url"] in urls]
    dev04 = [e for e in p.read_log() if e["url"] in urls and e["outcome"] == "CAPTURE_FOUND"]
    dev04_times = {(e["url"], utc(e["capture_utc"])) for e in dev04}
    candidates: list[dict[str, Any]] = []
    for row in dev02:
        when = utc(row["archive_or_revision_datetime"])
        final_ts = row["final_url"].split("/web/")[1][:14]
        assert final_ts == when.strftime("%Y%m%d%H%M%S"), row["source_version_id"]
        same_time = (row["archived_original_url"], when) in dev04_times
        member, line = row["archive_member"], int(row["evidence_locator"].split(":")[1])
        candidates.append({
            "candidate_id": f"DEV02-{row['source_version_id'][-12:]}", "source": "DEV-02", "url": row["archived_original_url"],
            "capture_utc": iso(when), "classification": "REVIEWED_SAME_TIME_AS_DEV04" if same_time else "NEW_UNREVIEWED",
            "source_version_id": row["source_version_id"], "retrieval_id": row["retrieval_id"],
            "raw_blob_sha256": row["raw_blob_sha256"], "body_text_sha256": row["body_text_sha256"],
            "locator": {"archive_member": member, "line": line},
            "blob_path": (p.BLOB_DIR / row["raw_blob_sha256"][:2] / f"{row['raw_blob_sha256']}.bin").relative_to(p.REPO).as_posix(),
        })
    for e in dev04:
        when = utc(e["capture_utc"])
        if (e["url"], when) in {(r["archived_original_url"], utc(r["archive_or_revision_datetime"])) for r in dev02}:
            continue
        candidates.append({
            "candidate_id": f"DEV04-{e['probe_index']:02d}", "source": "DEV-04", "url": e["url"],
            "capture_utc": iso(when), "classification": "REVIEWED_IN_DEV04B_DEV04_ONLY",
            "raw_wire_sha256": e["raw_sha256"], "raw_path": e["raw_path"], "probe_index": e["probe_index"],
        })
    return candidates


def cmd_lock() -> None:
    if LOCK_PATH.exists():
        raise SystemExit("scope_lock.json already exists; refusing to re-lock")
    claims = load_claims()
    candidates = load_candidates(claims)
    new_by_url: dict[str, int] = {}
    for c in candidates:
        if c["classification"] == "NEW_UNREVIEWED":
            new_by_url[c["url"]] = new_by_url.get(c["url"], 0) + 1
    members = sorted({c["locator"]["archive_member"] for c in candidates if c["source"] == "DEV-02"})
    inputs = [
        p.DEV02_DIR / "sv_recovery_candidates.csv", p.DEV02_DIR / "recovery_trace.csv",
        p.LOG_PATH, p.DEV01_DIR / "claim_trace.csv", D04B / "scope_lock.json", D04B / "offline_trace.json",
        p.ADJUDICATED, S44_RECONCILIATION,
    ] + [p.ARTICLES_DIR / f"{r}.txt" for r in sorted({c["reading_id"] for c in claims})] + [
        SCRIPTS_DIR / "s410_dev05_offline.py", SCRIPTS_DIR / "s410_dev04b_offline.py",
        SCRIPTS_DIR / "s410_dev04_archive_probe.py", SCRIPTS_DIR / "s410_dev04_verify.py",
    ]
    lock = {
        "audit_id": AUDIT_ID, "run_id": RUN_ID, "locked_at_real": iso(datetime.now(timezone.utc).replace(microsecond=0)),
        "network_requests": 0,
        "denominators": {"vnexpress_total": VNEXPRESS_TOTAL, "dev_total": DEV_TOTAL,
                         "vnexpress_verified_before": VNEXPRESS_BEFORE, "dev_verified_before": DEV_BEFORE},
        "rule": {
            "parser": "vne-title-sapo-article-v1 (scripts/s410_dev04b_offline.py extract_page)",
            "match": "every span exact, UTF-8 SHA-256 equal to the locked R*.txt slice hash, exactly one occurrence in the same capture",
            "no_cross_revision_combination": True, "two_passes_reversed_order": True,
            "earliest_passing_capture_is_verified": True,
        },
        "claims": claims,
        "candidates": candidates,
        "new_candidates_by_url": new_by_url,
        "stop_if_no_new_candidates_for_both_urls": True,
        "authenticated_logs": [authenticate_log(m) for m in members],
        "script_sha256": sha256_file(Path(__file__).resolve()),
        "inputs_sha256": {path.relative_to(p.REPO).as_posix(): sha256_file(path) for path in inputs},
    }
    if not all(entry["match"] for entry in lock["authenticated_logs"]):
        raise SystemExit("a proof log failed SHA-256 authentication; refusing to lock")
    OUT.mkdir(parents=True, exist_ok=True)
    LOCK_PATH.write_text(json.dumps(lock, ensure_ascii=False, indent=2), encoding="utf-8")
    print("locked", len(claims), "claims;", len(candidates), "candidates; new per URL:", new_by_url)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["lock", "verify"])
    args = parser.parse_args()
    if args.mode == "lock":
        cmd_lock()
    else:
        raise SystemExit("verify mode is added after the lock is reviewed")


if __name__ == "__main__":
    main()
