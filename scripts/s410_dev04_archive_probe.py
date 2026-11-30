"""S410-DEV-04: bounded archive probe for the 36 unverified VnExpress claims.

Run the modes once each, in order: lock -> fetch -> verify.
  lock    writes scope_lock.json before any archive request
  fetch   runs the locked HTTP GET requests to the Wayback replay endpoint (resumable)
  verify  offline: re-checks locked inputs, re-extracts saved captures, locates spans
"""

from __future__ import annotations

import argparse
import csv
import email.utils
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from kg_pipeline.evidence import NFC_NORMALIZATION_VERSION, normalize_clean_text  # noqa: E402
from kg_pipeline.hashing import sha256_text  # noqa: E402
from kg_pipeline.inventory import extract_body  # noqa: E402

AUDIT_ID = "S410-DEV-04"
RUN_ID = "arm1_r2_seed20261129_8d5778a0"
RUN_DIR = REPO / "docs/audit/S410-DEV-04" / RUN_ID
DEV01_DIR = REPO / "docs/audit/S410-DEV-01" / RUN_ID
DEV02_DIR = REPO / "docs/audit/S410-DEV-02" / RUN_ID
OUTPUT_DIR = REPO / "outputs/v4_confirmation_arm1_r2" / RUN_ID
ARTICLES_DIR = OUTPUT_DIR / "annotator_package/articles"
ADJUDICATED = OUTPUT_DIR / "labels/adjudicated.jsonl"
READING_MAP = OUTPUT_DIR / "reading_id_mapping.csv"
BLOB_DIR = REPO / "data/raw/stage_4_4/blobs/sha256"
LOCK_PATH = RUN_DIR / "scope_lock.json"
LOG_PATH = RUN_DIR / "request_log.jsonl"
RAW_DIR = RUN_DIR / "raw_responses"
TRACE_PATH = RUN_DIR / "claim_trace.csv"
SUMMARY_PATH = RUN_DIR / "dev04_summary.json"

TARGET_REASON = "PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_AND_SPAN_MISSING"
PROBE_ROLES = (("plus7d", 7), ("plus30d", 30))
CUTOFFS = (
    ("Dev-T1", "2025-08-31T23:59:59+00:00"),
    ("Dev-T2", "2026-02-28T23:59:59+00:00"),
    ("Dev-T3", "2026-08-31T23:59:59+00:00"),
)
EXPECTED_CLAIMS = 36
EXPECTED_URLS = 18
MAX_ATTEMPTS = 54  # 36 primary probes + at most 18 transport retries
PACING_SECONDS = 5
RETRY_PAUSE_SECONDS = 30
REQUEST_TIMEOUT_SECONDS = 60
USER_AGENT = "evolving-kg-drift-audit/S410-DEV-04"
NETWORK = "NETWORK_OR_ARCHIVE_UNREACHABLE"
CAPTURE_RE = re.compile(r"^https?://web\.archive\.org/web/(\d{14})id_/(.+)$")
DECISION_RULES = [
    "Unit of lookup: article URL. Unit of acceptance: each claim, all of its evidence spans inside one NEW capture.",
    "A capture counts only if HTTP 200, the archived original URL equals the primary URL, the raw bytes hash to the logged SHA-256, and the body is extracted by kg_pipeline.inventory.extract_body (html_body_extract_v1).",
    "Span search runs on NFC clean text (clean-text-nfc-v1). Each span must occur exactly once and its SHA-256 must equal the DEV-01 locked span hash.",
    "A capture whose Memento time equals a known DEV-02 capture or an earlier NEW capture of the same URL is DUPLICATE_OF_KNOWN_CAPTURE and is not proof.",
    "verified_evidence_observed_at = Memento time of the earliest NEW capture carrying all spans of the claim. Otherwise the claim stays TIME_BASIS_UNVERIFIED.",
    "Denominators stay 319 (Dev) and 185 (VnExpress). No relabeling, no Stage 4.11, no change to Dev originals or to the 149 recovered claims.",
    "Failure to recover within this budget is reported as not recovered within budget, never as absence of archived evidence.",
]
TRACE_FIELDS = [
    "claim_id", "reading_id", "claim_index", "story_group_id", "window_id", "primary_url",
    "old_dev_evidence_observed_at", "span_count", "url_probe_outcomes", "per_capture_span_status",
    "verified_capture_utc", "verified_capture_raw_sha256", "verified_span_offsets",
    "final_status", "reason_code", "Dev_T1_eligibility", "Dev_T2_eligibility", "Dev_T3_eligibility",
    "lag_days_vs_old",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def ts14(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y%m%d%H%M%S")


def capture_from_ts14(value: str) -> datetime:
    return datetime.strptime(value, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def wayback_request_url(timestamp: str, url: str) -> str:
    return f"https://web.archive.org/web/{timestamp}id_/{url}"


def parse_capture_url(final_url: str | None) -> tuple[str, str] | None:
    match = CAPTURE_RE.match(final_url or "")
    return (match.group(1), match.group(2)) if match else None


def find_all(haystack: str, needle: str) -> list[int]:
    """Every start index, overlapping occurrences included."""
    positions: list[int] = []
    start = 0
    while True:
        index = haystack.find(needle, start)
        if index < 0:
            return positions
        positions.append(index)
        start = index + 1


def locate_span(text: str, span_text: str) -> tuple[str, int | None]:
    """Only exactly one occurrence is usable; zero or several are reported, never guessed."""
    positions = find_all(text, span_text)
    if not positions:
        return "SPAN_ABSENT", None
    if len(positions) > 1:
        return "SPAN_AMBIGUOUS", None
    return "SPAN_FOUND", positions[0]


def git_state() -> dict[str, Any]:
    def run(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout

    try:
        porcelain = run("status", "--porcelain").splitlines()
        return {"git_commit": run("rev-parse", "HEAD").strip(), "dirty_state": bool(porcelain), "dirty_paths_count": len(porcelain)}
    except (OSError, subprocess.CalledProcessError):
        return {"git_commit": "UNAVAILABLE", "dirty_state": None, "dirty_paths_count": None}


def load_target_rows() -> list[dict[str, str]]:
    with (DEV01_DIR / "claim_trace.csv").open(encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["primary_missing_reason"] == TARGET_REASON]
    if len(rows) != EXPECTED_CLAIMS:
        raise SystemExit(f"expected {EXPECTED_CLAIMS} target claims, found {len(rows)}")
    return rows


def load_adjudicated_index() -> dict[tuple[str, int], dict[str, Any]]:
    index: dict[tuple[str, int], dict[str, Any]] = {}
    for line in ADJUDICATED.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        reading = json.loads(line)
        for claim in reading["claims"]:
            key = (reading["reading_id"], int(claim["claim_index"]))
            if key in index:
                raise SystemExit(f"duplicate claim key {key}")
            index[key] = claim
    return index


def load_known_captures() -> dict[str, list[dict[str, str]]]:
    known: dict[str, list[dict[str, str]]] = defaultdict(list)
    with (DEV02_DIR / "sv_recovery_candidates.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            known[row["archived_original_url"]].append(
                {
                    "source_version_id": row["source_version_id"],
                    "archive_or_revision_datetime": iso(parse_iso(row["archive_or_revision_datetime"])),
                    "raw_blob_sha256": row["raw_blob_sha256"],
                    "body_text_sha256": row["body_text_sha256"],
                }
            )
    return dict(known)


def cmd_lock() -> None:
    if LOCK_PATH.exists() or LOG_PATH.exists():
        raise SystemExit("scope_lock.json or request_log.jsonl already exists; refusing to re-lock")
    rows = load_target_rows()
    adjudicated = load_adjudicated_index()
    known = load_known_captures()
    locked_at = utc_now()
    claims: list[dict[str, Any]] = []
    urls: dict[str, dict[str, Any]] = {}
    for row in rows:
        reading_id, index = row["reading_id"], int(row["claim_index"])
        claim = adjudicated[(reading_id, index)]
        article = (ARTICLES_DIR / f"{reading_id}.txt").read_text(encoding="utf-8")
        if sha256_text(article) != row["delivered_text_sha256"]:
            raise SystemExit(f"article hash mismatch for {reading_id}")
        spans = claim["evidence_spans"]
        if len(spans) != int(row["span_count"]):
            raise SystemExit(f"span_count mismatch for {row['claim_id']}")
        for span in spans:
            if article[span["start"]:span["end"]] != span["text"]:
                raise SystemExit(f"span text mismatch for {row['claim_id']}")
        # DEV-01's span_text_hash_computed does not reproduce from R*.txt (0/319); recorded, not trusted.
        reproduced = sorted(row["span_text_hash_computed"].split(";")) == sorted(sha256_text(span["text"]) for span in spans)
        url = row["primary_url"]
        if url not in known:
            raise SystemExit(f"no DEV-02 capture recorded for {url}")
        claims.append(
            {
                "claim_id": row["claim_id"], "reading_id": reading_id, "claim_index": index,
                "story_group_id": row["story_group_id"], "window_id": row["window_id"],
                "primary_url": url, "old_dev_evidence_observed_at": row["old_dev_evidence_observed_at"],
                "span_count": len(spans),
                "dev01_span_hash_recorded": row["span_text_hash_computed"],
                "dev01_span_hash_reproduced": reproduced,
                "spans": [
                    {"start": s["start"], "end": s["end"], "text": s["text"], "text_sha256": sha256_text(s["text"])}
                    for s in spans
                ],
            }
        )
        entry = urls.setdefault(url, {"url": url, "reading_ids": [], "claim_ids": [], "known_captures": known[url]})
        if reading_id not in entry["reading_ids"]:
            entry["reading_ids"].append(reading_id)
        entry["claim_ids"].append(row["claim_id"])
    probes: list[dict[str, Any]] = []
    for url in sorted(urls):
        latest = max(parse_iso(c["archive_or_revision_datetime"]) for c in urls[url]["known_captures"])
        urls[url]["latest_known_capture_utc"] = iso(latest)
        for role, days in PROBE_ROLES:
            target = latest + timedelta(days=days)
            if target > locked_at:
                raise SystemExit(f"future probe target for {url}: {iso(target)}")
            stamp = ts14(target)
            probes.append(
                {
                    "probe_index": len(probes) + 1, "url": url, "probe_role": role,
                    "target_utc": iso(target), "target_ts14": stamp,
                    "requested_url": wayback_request_url(stamp, url),
                }
            )
    if len(claims) != EXPECTED_CLAIMS or len(urls) != EXPECTED_URLS or len(probes) != 2 * EXPECTED_URLS:
        raise SystemExit("scope counts do not match the plan")
    dev01_reproduced = sum(1 for c in claims if c["dev01_span_hash_reproduced"])
    readings = sorted({c["reading_id"] for c in claims})
    input_paths = [
        DEV01_DIR / "claim_trace.csv", DEV01_DIR / "sample_lock.json",
        DEV02_DIR / "sv_recovery_candidates.csv", DEV02_DIR / "recovery_trace.csv", DEV02_DIR / "scope_lock.json",
        ADJUDICATED, READING_MAP,
    ] + [ARTICLES_DIR / f"{reading}.txt" for reading in readings]
    lock = {
        "audit_id": AUDIT_ID, "run_id": RUN_ID, "locked_at_real": iso(locked_at), **git_state(),
        "script": {"path": "scripts/s410_dev04_archive_probe.py", "sha256": sha256_file(Path(__file__).resolve())},
        "scope": {
            "source_id": "vnexpress_sohoa",
            "claim_selection_rule": f"claim_trace.csv rows with primary_missing_reason == {TARGET_REASON}",
            "claim_count": len(claims), "url_count": len(urls),
            "denominators": {"dev_claims": 319, "vnexpress_claims": 185, "verified_before_dev_total": 276, "verified_before_vnexpress": 149},
        },
        "budget": {
            "primary_probes": len(probes), "max_attempts_including_retries": MAX_ATTEMPTS,
            "retry_policy": "at most one retry per primary probe, only after a transport error",
            "pacing_seconds": PACING_SECONDS, "retry_pause_seconds": RETRY_PAUSE_SECONDS,
            "timeout_seconds": REQUEST_TIMEOUT_SECONDS, "user_agent": USER_AGENT,
            "endpoint": "https://web.archive.org/web/{timestamp}id_/{url} (HTTP GET only; no CDX or search API)",
        },
        "cutoffs": [{"label": label, "utc": utc} for label, utc in CUTOFFS],
        "audit_notes": {
            "dev01_span_text_hash_reproduced": f"{dev01_reproduced}/{len(claims)}",
            "span_text_source": "adjudicated evidence_spans text; equals R*.txt[start:end] for every locked claim",
            "hash_definition": "SHA-256 (utf-8) of the exact R*.txt substring, the same definition as S410-DEV-02 audit_computed_span_hashes",
        },
        "decision_rules": DECISION_RULES,
        "inputs_sha256": {p.relative_to(REPO).as_posix(): sha256_file(p) for p in input_paths},
        "urls": [urls[u] for u in sorted(urls)],
        "probe_plan": probes,
        "claims": claims,
    }
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    LOCK_PATH.write_text(json.dumps(lock, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"locked {len(claims)} claims, {len(urls)} URLs, {len(probes)} probes -> {LOCK_PATH.relative_to(REPO).as_posix()}")


def load_lock() -> dict[str, Any]:
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    if sha256_file(Path(__file__).resolve()) != lock["script"]["sha256"]:
        raise SystemExit("script changed after lock; refusing to continue")
    for rel, digest in lock["inputs_sha256"].items():
        if sha256_file(REPO / rel) != digest:
            raise SystemExit(f"input changed after lock: {rel}")
    return lock


def read_log() -> list[dict[str, Any]]:
    if not LOG_PATH.exists():
        return []
    return [json.loads(line) for line in LOG_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_log(entry: dict[str, Any]) -> None:
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def is_done(history: list[dict[str, Any]]) -> bool:
    """A probe is terminal after any non-transport answer, or after its one allowed retry."""
    if any(entry["outcome"] != NETWORK for entry in history):
        return True
    return len(history) >= 2


def perform_request(probe: dict[str, Any], attempt: int) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "probe_index": probe["probe_index"], "attempt": attempt, "is_retry": attempt > 1,
        "url": probe["url"], "probe_role": probe["probe_role"], "target_utc": probe["target_utc"],
        "requested_url": probe["requested_url"], "retrieved_at_real": iso(utc_now()),
    }
    request = urllib.request.Request(probe["requested_url"], headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            body = response.read()
            status = response.status
            final_url = response.geturl()
            memento_header = response.headers.get("Memento-Datetime")
    except urllib.error.HTTPError as exc:
        return {**entry, "outcome": f"HTTP_{exc.code}", "http_status": exc.code, "final_url": exc.url}
    except OSError as exc:  # URLError, TimeoutError and ConnectionRefusedError all derive from OSError
        return {**entry, "outcome": NETWORK, "error": f"{type(exc).__name__}: {exc}"[:200]}
    parsed = parse_capture_url(final_url)
    entry.update(http_status=status, final_url=final_url, memento_datetime_header=memento_header)
    if status != 200 or parsed is None or parsed[1] != probe["url"]:
        return {**entry, "outcome": "NO_CAPTURE_OR_URL_MISMATCH"}
    capture_ts, _ = parsed
    capture_utc = capture_from_ts14(capture_ts)
    header_agrees: bool | None = None
    if memento_header:
        try:
            header_agrees = email.utils.parsedate_to_datetime(memento_header).astimezone(timezone.utc) == capture_utc
        except (TypeError, ValueError):
            header_agrees = None
    raw_sha = hashlib.sha256(body).hexdigest()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = RAW_DIR / f"{raw_sha}.bin"
    if not raw_path.exists():
        raw_path.write_bytes(body)
    return {
        **entry, "outcome": "CAPTURE_FOUND", "capture_utc": iso(capture_utc), "capture_ts14": capture_ts,
        "memento_header_agrees": header_agrees, "raw_sha256": raw_sha, "raw_bytes": len(body),
        "raw_path": raw_path.relative_to(REPO).as_posix(),
    }


def cmd_fetch() -> None:
    lock = load_lock()
    history_by_probe: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for entry in read_log():
        history_by_probe[entry["probe_index"]].append(entry)
    attempts = sum(len(history) for history in history_by_probe.values())
    for probe in lock["probe_plan"]:
        history = history_by_probe[probe["probe_index"]]
        while not is_done(history):
            if attempts >= MAX_ATTEMPTS:
                print(f"attempt ceiling {MAX_ATTEMPTS} reached; remaining probes stay NOT_RUN")
                return
            if attempts > 0:
                time.sleep(RETRY_PAUSE_SECONDS if history else PACING_SECONDS)
            entry = perform_request(probe, attempt=len(history) + 1)
            append_log(entry)
            history.append(entry)
            attempts += 1
            print(f"probe {probe['probe_index']:02d} attempt {entry['attempt']} -> {entry['outcome']}")
    print(f"all {len(lock['probe_plan'])} primary probes terminal; attempts used {attempts}/{MAX_ATTEMPTS}")


def selfcheck_reextraction() -> dict[str, Any]:
    """Offline: the extraction used here must reproduce the DEV-02 body hashes exactly."""
    checked = reproduced = 0
    mismatches: list[str] = []
    with (DEV02_DIR / "sv_recovery_candidates.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            checked += 1
            sha = row["raw_blob_sha256"]
            path = BLOB_DIR / sha[:2] / f"{sha}.bin"
            body = extract_body(path, "text/html").get("body_text") if path.exists() else None
            if body is not None and sha256_text(body) == row["body_text_sha256"]:
                reproduced += 1
            else:
                mismatches.append(row["source_version_id"])
    return {"candidates": checked, "reproduced": reproduced, "mismatches": mismatches}


def cmd_verify() -> None:
    lock = load_lock()
    selfcheck = selfcheck_reextraction()
    if selfcheck["reproduced"] != selfcheck["candidates"]:
        raise SystemExit(f"self-check failed: {selfcheck}")
    log = read_log()
    known = load_known_captures()
    seen: dict[str, set[datetime]] = {
        url: {parse_iso(c["archive_or_revision_datetime"]) for c in caps} for url, caps in known.items()
    }
    captures: list[dict[str, Any]] = []
    for entry in log:
        if entry["outcome"] != "CAPTURE_FOUND":
            continue
        capture_utc = parse_iso(entry["capture_utc"])
        classification = "DUPLICATE_OF_KNOWN_CAPTURE" if capture_utc in seen[entry["url"]] else "NEW_CAPTURE"
        seen[entry["url"]].add(capture_utc)
        raw_path = REPO / entry["raw_path"]
        if sha256_file(raw_path) != entry["raw_sha256"]:
            raise SystemExit(f"raw bytes changed for probe {entry['probe_index']}")
        body = extract_body(raw_path, "text/html").get("body_text")
        captures.append(
            {
                "probe_index": entry["probe_index"], "url": entry["url"], "capture_utc": capture_utc,
                "class": classification, "raw_sha256": entry["raw_sha256"],
                "nfc_text": normalize_clean_text(body, NFC_NORMALIZATION_VERSION) if body else None,
            }
        )
    class_by_probe = {c["probe_index"]: c["class"] for c in captures}
    history_by_probe: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for entry in log:
        history_by_probe[entry["probe_index"]].append(entry)
    url_outcomes: dict[str, list[str]] = defaultdict(list)
    probes_terminal = 0
    for probe in lock["probe_plan"]:
        history = history_by_probe.get(probe["probe_index"], [])
        if not history:
            outcome = "NOT_RUN"
        else:
            if is_done(history):
                probes_terminal += 1
            last = history[-1]["outcome"]
            outcome = class_by_probe.get(probe["probe_index"], last) if last == "CAPTURE_FOUND" else last
        url_outcomes[probe["url"]].append(outcome)

    rows: list[dict[str, Any]] = []
    verified = 0
    eligible_count = {label: 0 for label, _ in CUTOFFS}
    for claim in lock["claims"]:
        url = claim["primary_url"]
        new_captures = [c for c in captures if c["url"] == url and c["class"] == "NEW_CAPTURE"]
        per_capture: list[str] = []
        proofs: list[tuple[dict[str, Any], list[list[int]]]] = []
        for capture in new_captures:
            if capture["nfc_text"] is None:
                per_capture.append(f"{iso(capture['capture_utc'])}:EXTRACTION_FAILED")
                continue
            statuses: list[str] = []
            offsets: list[list[int]] = []
            for span in claim["spans"]:
                status, start = locate_span(capture["nfc_text"], span["text"])
                if status == "SPAN_FOUND":
                    end = start + len(span["text"])
                    if sha256_text(capture["nfc_text"][start:end]) == span["text_sha256"]:
                        offsets.append([start, end])
                    else:
                        status = "SPAN_HASH_MISMATCH"
                statuses.append(status)
            per_capture.append(f"{iso(capture['capture_utc'])}:" + "+".join(statuses))
            if len(offsets) == len(claim["spans"]):
                proofs.append((capture, offsets))
        old_value = parse_iso(claim["old_dev_evidence_observed_at"]) if claim["old_dev_evidence_observed_at"] else None
        row: dict[str, Any] = {
            "claim_id": claim["claim_id"], "reading_id": claim["reading_id"], "claim_index": claim["claim_index"],
            "story_group_id": claim["story_group_id"], "window_id": claim["window_id"], "primary_url": url,
            "old_dev_evidence_observed_at": claim["old_dev_evidence_observed_at"], "span_count": claim["span_count"],
            "url_probe_outcomes": "|".join(url_outcomes[url]), "per_capture_span_status": "; ".join(per_capture),
        }
        if proofs:
            capture, offsets = min(proofs, key=lambda item: item[0]["capture_utc"])
            verified += 1
            row.update(
                verified_capture_utc=iso(capture["capture_utc"]), verified_capture_raw_sha256=capture["raw_sha256"],
                verified_span_offsets=json.dumps(offsets), final_status="VERIFIED", reason_code="SPAN_FOUND_IN_NEW_CAPTURE",
            )
            verified_at: datetime | None = capture["capture_utc"]
        else:
            verified_at = None
            if not new_captures:
                reason = "NO_NEW_CAPTURE_FOR_URL"
            elif any("SPAN_AMBIGUOUS" in item for item in per_capture):
                reason = "SPAN_AMBIGUOUS_IN_NEW_CAPTURE"
            else:
                reason = "SPAN_ABSENT_IN_ALL_NEW_CAPTURES"
            row.update(
                verified_capture_utc="", verified_capture_raw_sha256="", verified_span_offsets="",
                final_status="TIME_BASIS_UNVERIFIED", reason_code=reason,
            )
        for label, cutoff in CUTOFFS:
            if verified_at is None:
                row[f"{label.replace('-', '_')}_eligibility"] = "UNVERIFIED"
            elif verified_at <= parse_iso(cutoff):
                row[f"{label.replace('-', '_')}_eligibility"] = "ELIGIBLE"
                eligible_count[label] += 1
            else:
                row[f"{label.replace('-', '_')}_eligibility"] = "EXCLUDED_AFTER_CUTOFF"
        row["lag_days_vs_old"] = (
            round((verified_at - old_value).total_seconds() / 86400, 4) if verified_at and old_value else ""
        )
        rows.append(row)

    with TRACE_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=TRACE_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in TRACE_FIELDS})

    summary = {
        "audit_id": AUDIT_ID, "run_id": RUN_ID,
        "scope_lock_sha256": sha256_file(LOCK_PATH), "script_sha256": lock["script"]["sha256"],
        "request_log_sha256": sha256_file(LOG_PATH) if LOG_PATH.exists() else None,
        "claim_trace_sha256": sha256_file(TRACE_PATH),
        "raw_responses_count": len(list(RAW_DIR.glob("*.bin"))) if RAW_DIR.exists() else 0,
        "self_check_reextraction": selfcheck,
        "primary_probes_planned": len(lock["probe_plan"]),
        "primary_probes_terminal": probes_terminal,
        "attempts_logged": len(log),
        "attempt_ceiling": MAX_ATTEMPTS,
        "outcome_counts": dict(Counter(entry["outcome"] for entry in log)),
        "new_captures": sum(1 for c in captures if c["class"] == "NEW_CAPTURE"),
        "duplicate_captures": sum(1 for c in captures if c["class"] == "DUPLICATE_OF_KNOWN_CAPTURE"),
        "claims_planned": len(lock["claims"]),
        "claims_verified_k": verified,
        "claims_still_unverified": len(lock["claims"]) - verified,
        "reason_counts": dict(Counter(row["reason_code"] for row in rows if row["final_status"] != "VERIFIED")),
        "eligible_verified_claims_by_cutoff": eligible_count,
        "headline": {
            "k_of_36": f"{verified}/36",
            "vnexpress_after": f"{149 + verified}/185",
            "dev_total_after": f"{276 + verified}/319",
        },
        "tuoitre_claims_untouched": 7,
    }
    SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary["headline"], ensure_ascii=False), "| k =", verified, "| terminal probes =", probes_terminal)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["lock", "fetch", "verify"])
    args = parser.parse_args()
    {"lock": cmd_lock, "fetch": cmd_fetch, "verify": cmd_verify}[args.mode]()


if __name__ == "__main__":
    main()
