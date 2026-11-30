"""S410-DEV-04 verifier: offline, run after `s410_dev04_archive_probe.py fetch`.

Why a separate file: scope_lock.json pins the probe script's hash, and the fetch
already ran. This verifier reuses the probe module's locked helpers and fixes two
things the probe script's own `verify` mode got wrong on the first pass:
  1. Wayback returned gzip-encoded bodies (29 of 36 responses). They must be
     decompressed before extraction; otherwise the body is empty.
  2. An extraction failure is reported as EXTRACTION_FAILED, not as an absent span.
Acceptance rules are unchanged (see DECISION_RULES in the probe module).
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
import zlib
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import s410_dev04_archive_probe as probe  # noqa: E402

from kg_pipeline.evidence import NFC_NORMALIZATION_VERSION, normalize_clean_text  # noqa: E402
from kg_pipeline.hashing import sha256_text  # noqa: E402
from kg_pipeline.inventory import extract_body  # noqa: E402

DECODED_DIR = probe.RUN_DIR / "decoded_html"


def decode_wire(raw: bytes) -> tuple[bytes | None, str]:
    """Undo the transport gzip layer; any other bytes are taken as they are."""
    if raw[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(raw), "gzip"
        except (OSError, EOFError, zlib.error):  # zlib.error: corrupt deflate payload inside gzip
            return None, "GZIP_DECODE_ERROR"
    return raw, "identity"


def load_captures(log: list[dict[str, Any]]) -> list[dict[str, Any]]:
    known = probe.load_known_captures()
    seen: dict[str, set[datetime]] = {
        url: {probe.parse_iso(c["archive_or_revision_datetime"]) for c in caps} for url, caps in known.items()
    }
    captures: list[dict[str, Any]] = []
    for entry in log:
        if entry["outcome"] != "CAPTURE_FOUND":
            continue
        capture_utc = probe.parse_iso(entry["capture_utc"])
        classification = "DUPLICATE_OF_KNOWN_CAPTURE" if capture_utc in seen[entry["url"]] else "NEW_CAPTURE"
        seen[entry["url"]].add(capture_utc)
        raw_path = probe.REPO / entry["raw_path"]
        if probe.sha256_file(raw_path) != entry["raw_sha256"]:
            raise SystemExit(f"raw bytes changed for probe {entry['probe_index']}")
        decoded, wire = decode_wire(raw_path.read_bytes())
        body: str | None = None
        decoded_sha: str | None = None
        if decoded is not None:
            decoded_sha = hashlib.sha256(decoded).hexdigest()
            DECODED_DIR.mkdir(parents=True, exist_ok=True)
            decoded_path = DECODED_DIR / f"{decoded_sha}.html"
            if not decoded_path.exists():
                decoded_path.write_bytes(decoded)
            body = extract_body(decoded_path, "text/html").get("body_text")
        captures.append(
            {
                "probe_index": entry["probe_index"], "url": entry["url"], "capture_utc": capture_utc,
                "class": classification, "raw_sha256": entry["raw_sha256"], "wire_encoding": wire,
                "decoded_sha256": decoded_sha, "body_chars": len(body) if body else 0,
                "nfc_text": normalize_clean_text(body, NFC_NORMALIZATION_VERSION) if body else None,
            }
        )
    return captures


def cmd_verify() -> None:
    lock = probe.load_lock()
    selfcheck = probe.selfcheck_reextraction()
    if selfcheck["reproduced"] != selfcheck["candidates"]:
        raise SystemExit(f"self-check failed: {selfcheck}")
    log = probe.read_log()
    captures = load_captures(log)
    class_by_probe = {c["probe_index"]: c["class"] for c in captures}
    history_by_probe: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for entry in log:
        history_by_probe[entry["probe_index"]].append(entry)
    url_outcomes: dict[str, list[str]] = defaultdict(list)
    probes_terminal = 0
    for planned in lock["probe_plan"]:
        history = history_by_probe.get(planned["probe_index"], [])
        if not history:
            outcome = "NOT_RUN"
        else:
            if probe.is_done(history):
                probes_terminal += 1
            last = history[-1]["outcome"]
            outcome = class_by_probe.get(planned["probe_index"], last) if last == "CAPTURE_FOUND" else last
        url_outcomes[planned["url"]].append(outcome)

    rows: list[dict[str, Any]] = []
    verified = 0
    eligible_count = {label: 0 for label, _ in probe.CUTOFFS}
    for claim in lock["claims"]:
        url = claim["primary_url"]
        new_captures = [c for c in captures if c["url"] == url and c["class"] == "NEW_CAPTURE"]
        per_capture: list[str] = []
        proofs: list[tuple[dict[str, Any], list[list[int]]]] = []
        for capture in new_captures:
            stamp = probe.iso(capture["capture_utc"])
            if capture["nfc_text"] is None:
                per_capture.append(f"{stamp}:EXTRACTION_FAILED({capture['wire_encoding']})")
                continue
            statuses: list[str] = []
            offsets: list[list[int]] = []
            for span in claim["spans"]:
                status, start = probe.locate_span(capture["nfc_text"], span["text"])
                if status == "SPAN_FOUND":
                    end = start + len(span["text"])
                    if sha256_text(capture["nfc_text"][start:end]) == span["text_sha256"]:
                        offsets.append([start, end])
                    else:
                        status = "SPAN_HASH_MISMATCH"
                statuses.append(status)
            per_capture.append(f"{stamp}:" + "+".join(statuses))
            if len(offsets) == len(claim["spans"]):
                proofs.append((capture, offsets))
        old_raw = claim["old_dev_evidence_observed_at"]
        old_value = probe.parse_iso(old_raw) if old_raw else None
        row: dict[str, Any] = {
            "claim_id": claim["claim_id"], "reading_id": claim["reading_id"], "claim_index": claim["claim_index"],
            "story_group_id": claim["story_group_id"], "window_id": claim["window_id"], "primary_url": url,
            "old_dev_evidence_observed_at": old_raw, "span_count": claim["span_count"],
            "url_probe_outcomes": "|".join(url_outcomes[url]), "per_capture_span_status": "; ".join(per_capture),
        }
        if proofs:
            capture, offsets = min(proofs, key=lambda item: item[0]["capture_utc"])
            verified += 1
            verified_at: datetime | None = capture["capture_utc"]
            row.update(
                verified_capture_utc=probe.iso(verified_at), verified_capture_raw_sha256=capture["raw_sha256"],
                verified_span_offsets=json.dumps(offsets), final_status="VERIFIED",
                reason_code="SPAN_FOUND_IN_NEW_CAPTURE",
            )
        else:
            verified_at = None
            if not new_captures:
                reason = "NO_NEW_CAPTURE_FOR_URL"
            elif any("EXTRACTION_FAILED" in item for item in per_capture):
                reason = "EXTRACTION_FAILED_IN_NEW_CAPTURE"
            elif any("SPAN_AMBIGUOUS" in item for item in per_capture):
                reason = "SPAN_AMBIGUOUS_IN_NEW_CAPTURE"
            else:
                reason = "SPAN_ABSENT_IN_ALL_NEW_CAPTURES"
            row.update(
                verified_capture_utc="", verified_capture_raw_sha256="", verified_span_offsets="",
                final_status="TIME_BASIS_UNVERIFIED", reason_code=reason,
            )
        for label, cutoff in probe.CUTOFFS:
            key = label.replace("-", "_") + "_eligibility"
            if verified_at is None:
                row[key] = "UNVERIFIED"
            elif verified_at <= probe.parse_iso(cutoff):
                row[key] = "ELIGIBLE"
                eligible_count[label] += 1
            else:
                row[key] = "EXCLUDED_AFTER_CUTOFF"
        row["lag_days_vs_old"] = (
            round((verified_at - old_value).total_seconds() / 86400, 4) if verified_at and old_value else ""
        )
        rows.append(row)

    with probe.TRACE_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=probe.TRACE_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in probe.TRACE_FIELDS})

    summary = {
        "audit_id": probe.AUDIT_ID, "run_id": probe.RUN_ID,
        "verifier": {"path": "scripts/s410_dev04_verify.py", "sha256": probe.sha256_file(Path(__file__).resolve())},
        "probe_script_sha256_locked": lock["script"]["sha256"],
        "scope_lock_sha256": probe.sha256_file(probe.LOCK_PATH),
        "request_log_sha256": probe.sha256_file(probe.LOG_PATH),
        "claim_trace_sha256": probe.sha256_file(probe.TRACE_PATH),
        "raw_responses_count": len(list(probe.RAW_DIR.glob("*.bin"))),
        "decoded_html_count": len(list(DECODED_DIR.glob("*.html"))) if DECODED_DIR.exists() else 0,
        "self_check_reextraction": selfcheck,
        "primary_probes_planned": len(lock["probe_plan"]),
        "primary_probes_terminal": probes_terminal,
        "attempts_logged": len(log),
        "attempt_ceiling": probe.MAX_ATTEMPTS,
        "outcome_counts": dict(Counter(entry["outcome"] for entry in log)),
        "captures_new": sum(1 for c in captures if c["class"] == "NEW_CAPTURE"),
        "captures_duplicate": sum(1 for c in captures if c["class"] == "DUPLICATE_OF_KNOWN_CAPTURE"),
        "wire_encoding_counts": dict(Counter(c["wire_encoding"] for c in captures)),
        "captures_with_body_text": sum(1 for c in captures if c["body_chars"] > 0),
        "claims_planned": len(lock["claims"]),
        "claims_verified_k": verified,
        "claims_still_unverified": len(lock["claims"]) - verified,
        "reason_counts": dict(Counter(r["reason_code"] for r in rows if r["final_status"] != "VERIFIED")),
        "eligible_verified_claims_by_cutoff": eligible_count,
        "headline": {
            "k_of_36": f"{verified}/36",
            "vnexpress_after": f"{149 + verified}/185",
            "dev_total_after": f"{276 + verified}/319",
        },
        "tuoitre_claims_untouched": 7,
        "superseded_first_pass": "superseded_verify_v1/ (probe script verify mode; gzip not decoded, failures counted as absent)",
    }
    probe.SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("headline:", json.dumps(summary["headline"], ensure_ascii=False), "| k =", verified)


if __name__ == "__main__":
    cmd_verify()
