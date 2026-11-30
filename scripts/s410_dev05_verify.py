"""S410-DEV-05 verifier: offline, after `scripts/s410_dev05_offline.py lock`. No network.

Separate from the lock script because the lock pins that script's SHA-256.
Reuses the DEV-04B parser (extract_page) and the DEV-04B exact-once match rule.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import s410_dev04_archive_probe as p  # noqa: E402
import s410_dev04b_offline as dev04b  # noqa: E402
import s410_dev05_offline as lockmod  # noqa: E402
from s410_dev04_verify import decode_wire  # noqa: E402

from kg_pipeline.hashing import sha256_text  # noqa: E402


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def check_lock(lock: dict[str, Any]) -> None:
    if lockmod.sha256_file(SCRIPTS_DIR / "s410_dev05_offline.py") != lock["script_sha256"]:
        raise SystemExit("lock script changed after lock; refusing to verify")
    for rel, digest in lock["inputs_sha256"].items():
        if lockmod.sha256_file(p.REPO / rel) != digest:
            raise SystemExit(f"input changed after lock: {rel}")


def evaluate(claim: dict[str, Any], expanded: str) -> dict[str, Any]:
    """DEV-04B rule: every span exact, hash-equal, and exactly once in this capture."""
    statuses: list[str] = []
    offsets: list[list[int]] = []
    for span in claim["spans"]:
        status, start = p.locate_span(expanded, span["text"])
        if status == "SPAN_FOUND":
            end = start + len(span["text"])
            if sha256_text(expanded[start:end]) == span["text_sha256"]:
                offsets.append([start, end])
            else:
                status = "SPAN_HASH_MISMATCH"
        statuses.append(status)
    return {"statuses": statuses, "offsets": offsets, "pass": len(offsets) == len(claim["spans"])}


def dev04_pages(lock: dict[str, Any], url: str) -> dict[str, dict[str, Any]]:
    """Unique DEV-04 captures of one URL, keyed by capture time, with decoded HTML paths."""
    pages: dict[str, dict[str, Any]] = {}
    for entry in p.read_log():
        if entry["url"] != url or entry["outcome"] != "CAPTURE_FOUND":
            continue
        raw_path = p.REPO / entry["raw_path"]
        decoded, wire = decode_wire(raw_path.read_bytes())
        assert decoded is not None, entry["probe_index"]
        html_path = p.RUN_DIR / "decoded_html" / f"{sha256_bytes(decoded)}.html"
        assert html_path.read_bytes() == decoded
        pages.setdefault(entry["capture_utc"], {"probe_index": entry["probe_index"], "wire": wire,
                                                "raw_sha256": entry["raw_sha256"], "decoded_bytes": decoded,
                                                "html_path": html_path})
    return pages


def classify_unverified(new_statuses: list[str], reviewed_statuses: list[str]) -> str:
    """Why a claim stays TIME_BASIS_UNVERIFIED. An empty new list means no unreviewed capture exists."""
    if not new_statuses:
        if any(s == "SPAN_FOUND" for s in reviewed_statuses) and any(s != "SPAN_FOUND" for s in reviewed_statuses):
            return "NO_NEW_CAPTURE+PARTIAL_MATCH_REVIEWED"
        return "NO_NEW_CAPTURE+SPAN_MISSING_REVIEWED"
    if any(s == "SPAN_AMBIGUOUS" for s in new_statuses):
        return "REPEATED_PASSAGE"
    if any(s == "SPAN_FOUND" for s in new_statuses) and any(s != "SPAN_FOUND" for s in new_statuses):
        return "PARTIAL_MATCH"
    return "SPAN_MISSING"


def cmd_verify() -> None:
    lock = json.loads(lockmod.LOCK_PATH.read_text(encoding="utf-8"))
    check_lock(lock)
    claims = {c["claim_id"]: c for c in lock["claims"]}
    urls = sorted({c["primary_url"] for c in lock["claims"]})
    dev02 = {r["source_version_id"]: r for r in csv.DictReader(
        open(p.DEV02_DIR / "sv_recovery_candidates.csv", encoding="utf-8", newline=""))}
    checks: dict[str, Any] = {"locator": [], "control": [], "byte_check": []}

    evaluations: list[dict[str, Any]] = []
    for cand in lock["candidates"]:
        if cand["source"] != "DEV-02":
            continue
        row = dev02[cand["source_version_id"]]
        member, line_no = cand["locator"]["archive_member"], cand["locator"]["line"]
        with zipfile.ZipFile(lockmod.ZIP_PATH) as archive:
            lines = archive.read(lockmod.ZIP_PREFIX + member).decode("utf-8").splitlines()
        rec = json.loads(lines[line_no - 1])
        when = utc(cand["capture_utc"])
        checks["locator"].append({
            "candidate_id": cand["candidate_id"], "line": line_no,
            "acquisition_event_id_match": rec.get("acquisition_event_id") == row["acquisition_event_id"],
            "url_match": rec.get("archived_original_url") == cand["url"],
            "capture_time_match": utc(rec.get("archive_or_revision_datetime", "1970-01-01T00:00:00+00:00")) == when,
            "final_url_timestamp_match": f"/web/{when.strftime('%Y%m%d%H%M%S')}id_/" in rec.get("final_url", ""),
            "http_status": rec.get("http_status"),
            "content_hash_equals_blob_sha256": rec.get("content_hash_sha256") == cand["raw_blob_sha256"],
        })
        blob = p.REPO / cand["blob_path"]
        blob_bytes = blob.read_bytes()
        assert sha256_bytes(blob_bytes) == cand["raw_blob_sha256"], cand["candidate_id"]
        body, expanded = dev04b.extract_page(blob)
        control_ok = sha256_text(body) == cand["body_text_sha256"]
        checks["control"].append({"candidate_id": cand["candidate_id"], "legacy_body_sha256_match": control_ok})
        entry = {"candidate_id": cand["candidate_id"], "source": "DEV-02", "url": cand["url"],
                 "capture_utc": cand["capture_utc"], "classification": cand["classification"],
                 "expanded_sha256": sha256_text(expanded), "control_ok": control_ok, "results": {}}
        for claim_id, claim in claims.items():
            if claim["primary_url"] == cand["url"]:
                entry["results"][claim_id] = evaluate(claim, expanded)
        evaluations.append(entry)

    # Same-time pairs: compare DEV-02 blob bytes with DEV-04 decoded bytes of the same URL and time.
    for entry in list(evaluations):
        if entry["classification"] != "REVIEWED_SAME_TIME_AS_DEV04":
            continue
        pages = dev04_pages(lock, entry["url"])
        pair = pages[entry["capture_utc"]]
        blob_bytes = (p.REPO / next(c["blob_path"] for c in lock["candidates"] if c["candidate_id"] == entry["candidate_id"])).read_bytes()
        checks["byte_check"].append({
            "candidate_id": entry["candidate_id"], "capture_utc": entry["capture_utc"],
            "dev04_wire": pair["wire"], "dev04_decoded_sha256": sha256_bytes(pair["decoded_bytes"]),
            "dev02_blob_sha256": sha256_bytes(blob_bytes), "bytes_equal": pair["decoded_bytes"] == blob_bytes,
        })

    # DEV-04 pages (reviewed in DEV-04B): re-evaluate and compare with the DEV-04B trace.
    dev04b_trace = {c["claim_id"]: {x["capture_utc"]: x["statuses"] for x in c["dev04b_candidates"]}
                    for c in lock["claims"]}
    reproduction: list[dict[str, Any]] = []
    for url in urls:
        for capture_utc, page in dev04_pages(lock, url).items():
            _, expanded = dev04b.extract_page(page["html_path"])
            entry = {"candidate_id": f"DEV04-{page['probe_index']:02d}", "source": "DEV-04", "url": url,
                     "capture_utc": capture_utc, "classification": "REVIEWED_IN_DEV04B", "control_ok": True,
                     "expanded_sha256": sha256_text(expanded), "results": {}}
            for claim_id, claim in claims.items():
                if claim["primary_url"] == url:
                    entry["results"][claim_id] = evaluate(claim, expanded)
                    reproduction.append({"claim_id": claim_id, "capture_utc": capture_utc,
                                         "reproduces_dev04b": entry["results"][claim_id]["statuses"]
                                         == dev04b_trace[claim_id].get(utc(capture_utc).isoformat(), [None])})
            evaluations.append(entry)

    def passing_map(order: list[dict[str, Any]]) -> dict[str, Any]:
        best: dict[str, Any] = {}
        for entry in order:
            for claim_id, result in entry["results"].items():
                if result["pass"]:
                    current = best.get(claim_id)
                    key = (utc(entry["capture_utc"]), entry["candidate_id"])
                    if current is None or key < (utc(current["capture_utc"]), current["candidate_id"]):
                        best[claim_id] = {"candidate_id": entry["candidate_id"], "capture_utc": entry["capture_utc"],
                                          "offsets": result["offsets"]}
        return best

    forward = passing_map(evaluations)
    reverse = passing_map(list(reversed(evaluations)))
    two_pass_equal = forward == reverse

    rows: list[dict[str, Any]] = []
    verified = 0
    eligible = {label: 0 for label, _ in p.CUTOFFS}
    for claim_id, claim in claims.items():
        chosen = forward.get(claim_id)
        relevant = [e for e in evaluations if claim_id in e["results"]]
        new = [e for e in relevant if e["classification"] == "NEW_UNREVIEWED"]
        statuses_new = [e["results"][claim_id]["statuses"] for e in new]
        flat = [s for group in statuses_new for s in group]
        if chosen:
            verified += 1
            reason = "SPAN_SET_IN_ONE_CAPTURE_EXACT_ONCE"
            final = "VERIFIED"
            verified_at = utc(chosen["capture_utc"])
        else:
            final = "TIME_BASIS_UNVERIFIED"
            verified_at = None
            reviewed = [s for c in claim["dev04b_candidates"] for s in c["statuses"]]
            reason = classify_unverified(flat, reviewed)
        row: dict[str, Any] = {
            "claim_id": claim_id, "reading_id": claim["reading_id"], "claim_index": claim["claim_index"],
            "primary_url": claim["primary_url"], "old_dev_evidence_observed_at": claim["old_dev_evidence_observed_at"],
            "dev04b_reviewed_candidates": "; ".join(f"{c['capture_utc'][:19]}:{'+'.join(c['statuses'])}"
                                                   for c in claim["dev04b_candidates"]),
            "new_dev02_candidates": "; ".join(f"{e['capture_utc'][:19]}:{'+'.join(e['results'][claim_id]['statuses'])}"
                                             for e in new) or "NONE",
            "same_time_byte_check": "; ".join(f"{b['capture_utc'][:19]}:{'EQUAL' if b['bytes_equal'] else 'DIFFER'}"
                                              for b in checks["byte_check"]),
            "verified_capture_utc": chosen["capture_utc"] if chosen else "",
            "verified_candidate": chosen["candidate_id"] if chosen else "",
            "verified_span_offsets": json.dumps(chosen["offsets"]) if chosen else "",
            "final_status": final, "reason_code": reason,
        }
        for label, cutoff in p.CUTOFFS:
            key = label.replace("-", "_") + "_eligibility"
            if verified_at is None:
                row[key] = "UNVERIFIED"
            elif verified_at <= utc(cutoff):
                row[key] = "ELIGIBLE"
                eligible[label] += 1
            else:
                row[key] = "EXCLUDED_AFTER_CUTOFF"
        old = utc(claim["old_dev_evidence_observed_at"]) if claim["old_dev_evidence_observed_at"] else None
        row["lag_days_vs_old"] = round((verified_at - old).total_seconds() / 86400, 4) if verified_at and old else ""
        rows.append(row)

    OUT_FIELDS = lockmod.TRACE_FIELDS
    with lockmod.TRACE_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUT_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({f: row.get(f, "") for f in OUT_FIELDS})

    summary = {
        "audit_id": lockmod.AUDIT_ID, "run_id": lockmod.RUN_ID,
        "network_requests": 0,
        "scope_lock_sha256": lockmod.sha256_file(lockmod.LOCK_PATH),
        "claim_trace_sha256": lockmod.sha256_file(lockmod.TRACE_PATH),
        "verifier": {"path": "scripts/s410_dev05_verify.py", "sha256": lockmod.sha256_file(Path(__file__).resolve())},
        "candidates_evaluated": len(evaluations),
        "new_candidates_by_url": lock["new_candidates_by_url"],
        "locator_checks": checks["locator"],
        "legacy_control_checks": checks["control"],
        "same_time_byte_checks": checks["byte_check"],
        "dev04b_reproduction_all_equal": all(r["reproduces_dev04b"] for r in reproduction),
        "two_pass_reversed_order_equal": two_pass_equal,
        "claims_planned": len(claims), "claims_verified_k": verified,
        "reason_counts": dict(Counter(r["reason_code"] for r in rows if r["final_status"] != "VERIFIED")),
        "eligible_verified_claims_by_cutoff": eligible,
        "headline": {"k_of_8": f"{verified}/8", "vnexpress_after": f"{lockmod.VNEXPRESS_BEFORE + verified}/{lockmod.VNEXPRESS_TOTAL}",
                     "dev_total_after": f"{lockmod.DEV_BEFORE + verified}/{lockmod.DEV_TOTAL}"},
        "tuoitre_claims_untouched": 7,
    }
    SUMMARY_PATH_TEXT = json.dumps(summary, ensure_ascii=False, indent=2)
    lockmod.SUMMARY_PATH.write_text(SUMMARY_PATH_TEXT, encoding="utf-8")
    print("headline:", json.dumps(summary["headline"], ensure_ascii=False), "| two-pass:", two_pass_equal,
          "| dev04b reproduced:", summary["dev04b_reproduction_all_equal"])


if __name__ == "__main__":
    cmd_verify()
