"""M1-RETRIEVAL-01 (F7), M1-CAPTURE-REVIEW-01 & M1-RETRIEVAL-F4-01: Gate A evidence checks.

contracts.py checks what one row must contain. This module checks what a strict row claims: the evidence
file it cites exists under the repository and hashes to the recorded value, the record at the locator is
the one the row was built from, that record links to the row's blob, and it repeats the row's source,
final URL, retrieval time, and explicit UTC capture time (if present). When corroborating evidence
references are recorded in provenance_recovery_ledger after F4 merging, it verifies every reference and
its cross-log consistency. Partial rows are kept as metadata and are not file-checked.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

from .contracts import ContractError
from .hashing import canonical_json, sha256_file, sha256_json, stable_id
from .inventory import (
    CANONICAL_REVIEW,
    RETRIEVAL_IDENTITY_RULE_VERSION,
    SOFT404_DESTINATION_RULE_VERSION,
    SOFT404_DESTINATION_VNEXPRESS_REASON,
    V31_REVIEW_SHA256,
    WAYBACK_CAPTURE_ADAPTER_VERSION,
    _candidate_consistency_fields,
    _extract_event_identity,
    _iter_json_records,
    _matched_hashes,
    _parse_aware_utc,
    evaluate_wayback_memento_capture,
    is_vnexpress_soft404_destination,
    outcome_block,
)

_SHA256_HEX = re.compile(r"[0-9a-f]{64}")
_REF_ROLE_BY_STATUS = {
    "RETRIEVAL_EVIDENCE_PRIMARY": "PRIMARY",
    "RETRIEVAL_EVIDENCE_CORROBORATING": "CORROBORATING",
}


def _parse_capture_instant(value: Any) -> tuple[bool, datetime | None]:
    """Parse an optional timezone-aware capture timestamp into a UTC instant."""
    if value is None:
        return True, None
    if not isinstance(value, str) or not value.strip():
        return False, None
    try:
        return True, _parse_aware_utc(value.strip())
    except (ContractError, ValueError):
        return False, None


def _capture_instants_match(expected: Any, observed: Any) -> bool:
    expected_ok, expected_dt = _parse_capture_instant(expected)
    observed_ok, observed_dt = _parse_capture_instant(observed)
    return expected_ok and observed_ok and expected_dt == observed_dt


def _resolve(repo_root: Path, evidence_path: str) -> Path | None:
    pure = PurePosixPath(evidence_path)
    if "\\" in evidence_path or pure.is_absolute() or ".." in pure.parts:
        return None
    root = repo_root.resolve()
    candidate = (root / pure).resolve()
    return candidate if candidate.is_relative_to(root) else None


def _record_at(path: Path, locator: str) -> dict[str, Any] | None:
    """Return the record at the locator, with the same line numbering and traversal the producer uses."""
    if path.suffix.lower() == ".jsonl":
        if not locator.startswith("line:") or not locator[5:].isdigit():
            return None
        wanted = int(locator[5:])
        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if line_number == wanted:
                    record = json.loads(line) if line.strip() else None
                    return record if isinstance(record, dict) else None
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    for record, found in _iter_json_records(payload):
        if found == locator:
            return record
    return None


def _load_canonical_review(repo_root: Path) -> tuple[set[str], bool]:
    review = repo_root / CANONICAL_REVIEW
    if not review.is_file():
        return set(), False
    import pyarrow.parquet as pq

    reclassified = set(pq.read_table(review, columns=["acquisition_event_id"]).column(0).to_pylist())
    verified = sha256_file(review) == V31_REVIEW_SHA256
    return reclassified, verified


def _adapter_ledger_matches(
    entry: dict[str, Any] | None,
    *,
    rid: str,
    evidence_path: str,
    evidence_locator: str,
    evidence_record_sha256: Any,
    expected_value: Any,
) -> bool:
    if entry is None:
        return False
    if entry.get("recovery_status") != "RECOVERED_BY_ADAPTER":
        return False
    if entry.get("evidence_path") != evidence_path or entry.get("evidence_locator") != evidence_locator:
        return False
    if not _capture_instants_match(entry.get("recovered_value"), expected_value):
        return False
    try:
        meta = json.loads(str(entry.get("reason") or ""))
    except (TypeError, json.JSONDecodeError):
        return False
    if not isinstance(meta, dict):
        return False
    if meta.get("adapter_version") != WAYBACK_CAPTURE_ADAPTER_VERSION:
        return False
    if meta.get("status") != "PROMOTED":
        return False
    if meta.get("evidence_locator") != evidence_locator:
        return False
    if meta.get("evidence_record_sha256") != evidence_record_sha256:
        return False
    if meta.get("retrieval_id") not in (None, rid):
        return False
    basis = meta.get("basis")
    return isinstance(basis, str) and bool(basis.strip())


def _load_and_check_evidence_reference(
    repo_root: Path,
    rid: str,
    row: dict[str, Any],
    *,
    evidence_path: Any,
    evidence_locator: Any,
    evidence_file_sha256: Any,
    evidence_record_sha256: Any,
    check_requested_url: bool = False,
    reclassified: set[str] | None = None,
    historical_review_verified: bool = False,
    enforce_outcome: bool = True,
    adapter_ledger_entry: dict[str, Any] | None = None,
    require_adapter_ledger: bool = False,
) -> tuple[list[str], dict[str, Any] | None]:
    if not isinstance(evidence_path, str) or not isinstance(evidence_locator, str):
        return [f"{rid}: EVIDENCE_REF_INVALID_METADATA"], None
    path = _resolve(repo_root, evidence_path)
    if path is None:
        return [f"{rid}: EVIDENCE_PATH_OUTSIDE_ROOT {evidence_path}"], None
    if not path.is_file():
        return [f"{rid}: EVIDENCE_FILE_MISSING {evidence_path}"], None
    if sha256_file(path) != evidence_file_sha256:
        return [f"{rid}: EVIDENCE_FILE_HASH_MISMATCH {evidence_path}"], None
    try:
        record = _record_at(path, evidence_locator)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"{rid}: EVIDENCE_UNREADABLE {type(exc).__name__}"], None
    if record is None:
        return [f"{rid}: EVIDENCE_LOCATOR_NOT_FOUND {evidence_locator}"], None
    if sha256_json(record) != evidence_record_sha256:
        return [f"{rid}: EVIDENCE_RECORD_HASH_MISMATCH"], None
    if row["raw_blob_sha256"] not in _matched_hashes(record, {row["raw_blob_sha256"]}):
        return [f"{rid}: EVIDENCE_RECORD_NOT_LINKED_TO_BLOB"], None
    issues = []
    missing_review = (
        evidence_path.startswith("data/stage_4_4_runs/stage4_4_prod_batch_") and not historical_review_verified
    )
    if enforce_outcome and row.get("strict_source_input_eligible") is True:
        block = outcome_block(record, reclassified or set(), missing_review=missing_review)
        if block is not None:
            issues.append(f"{rid}: EVIDENCE_OUTCOME_BLOCKED:{block}")
        elif is_vnexpress_soft404_destination(row):
            # Enforce the same versioned rule ({SOFT404_DESTINATION_RULE_VERSION}) against row.final_url directly.
            issues.append(f"{rid}: EVIDENCE_OUTCOME_BLOCKED:{SOFT404_DESTINATION_VNEXPRESS_REASON}:{SOFT404_DESTINATION_RULE_VERSION}")
    for field in ("source_id", "final_url"):
        value = record.get(field)
        observed = value.strip() if isinstance(value, str) else None
        if observed != row[field]:
            issues.append(f"{rid}: EVIDENCE_FIELD_MISMATCH:{field}")
    if check_requested_url:
        req_val = record.get("requested_url") or record.get("url") or record.get("archive_uri")
        observed_req = req_val.strip() if isinstance(req_val, str) and req_val.strip() else None
        if observed_req != row.get("requested_url"):
            issues.append(f"{rid}: EVIDENCE_FIELD_MISMATCH:requested_url")
    if not _capture_instants_match(record.get("retrieved_at_real"), row.get("retrieved_at_real")):
        issues.append(f"{rid}: EVIDENCE_FIELD_MISMATCH:retrieved_at_real")
    raw_record_capture = record.get("archive_datetime")
    if raw_record_capture is not None:
        if not _capture_instants_match(raw_record_capture, row.get("archive_datetime")):
            issues.append(f"{rid}: EVIDENCE_FIELD_MISMATCH:archive_datetime")
    elif row.get("archive_datetime") is not None:
        promoted_dt, _adapter_meta = evaluate_wayback_memento_capture(
            record,
            evidence_path=evidence_path,
            evidence_locator=evidence_locator,
            reclassified=reclassified or set(),
            missing_review=missing_review,
        )
        if promoted_dt is None or not _capture_instants_match(promoted_dt, row.get("archive_datetime")):
            issues.append(f"{rid}: EVIDENCE_FIELD_MISMATCH:archive_datetime")
        elif require_adapter_ledger and not _adapter_ledger_matches(
            adapter_ledger_entry,
            rid=rid,
            evidence_path=evidence_path,
            evidence_locator=evidence_locator,
            evidence_record_sha256=evidence_record_sha256,
            expected_value=row.get("archive_datetime"),
        ):
            issues.append(f"{rid}: EVIDENCE_CAPTURE_ADAPTER_PROVENANCE_MISMATCH:archive_datetime")
    return issues, record


def _check_evidence_reference(
    repo_root: Path,
    rid: str,
    row: dict[str, Any],
    *,
    evidence_path: Any,
    evidence_locator: Any,
    evidence_file_sha256: Any,
    evidence_record_sha256: Any,
    check_requested_url: bool = False,
) -> list[str]:
    issues, _ = _load_and_check_evidence_reference(
        repo_root,
        rid,
        row,
        evidence_path=evidence_path,
        evidence_locator=evidence_locator,
        evidence_file_sha256=evidence_file_sha256,
        evidence_record_sha256=evidence_record_sha256,
        check_requested_url=check_requested_url,
    )
    return issues


def _check_retrieval(
    repo_root: Path,
    row: dict[str, Any],
    *,
    reclassified: set[str] | None = None,
    historical_review_verified: bool = False,
    adapter_ledger_entry: dict[str, Any] | None = None,
    require_adapter_ledger: bool = False,
) -> list[str]:
    issues, _ = _load_and_check_evidence_reference(
        repo_root,
        row["retrieval_id"],
        row,
        evidence_path=row["evidence_path"],
        evidence_locator=row["evidence_locator"],
        evidence_file_sha256=row["evidence_file_sha256"],
        evidence_record_sha256=row["evidence_record_sha256"],
        reclassified=reclassified,
        historical_review_verified=historical_review_verified,
        enforce_outcome=True,
        adapter_ledger_entry=adapter_ledger_entry,
        require_adapter_ledger=require_adapter_ledger,
    )
    return issues


def _parse_reference_metadata(
    rid: str,
    entry: dict[str, Any],
) -> tuple[dict[str, str] | None, list[str]]:
    """Parse and validate structured F4 identity/role metadata on a reference ledger row."""
    try:
        meta = json.loads(str(entry.get("reason") or ""))
    except (TypeError, json.JSONDecodeError):
        return None, [f"{rid}: EVIDENCE_REF_INVALID_METADATA"]
    if not isinstance(meta, dict):
        return None, [f"{rid}: EVIDENCE_REF_INVALID_METADATA"]

    rec_sha = meta.get("evidence_record_sha256")
    if not isinstance(rec_sha, str) or not _SHA256_HEX.fullmatch(rec_sha):
        return None, [f"{rid}: EVIDENCE_REF_INVALID_METADATA"]

    issues: list[str] = []
    rule_version = meta.get("rule_version")
    if not isinstance(rule_version, str) or not rule_version.strip():
        issues.append(f"{rid}: EVIDENCE_REF_INVALID_METADATA")
    elif rule_version != RETRIEVAL_IDENTITY_RULE_VERSION:
        issues.append(f"{rid}: EVIDENCE_REF_UNSUPPORTED_RULE_VERSION:{rule_version}")

    run_scope = meta.get("run_scope")
    id_namespace = meta.get("id_namespace")
    event_identifier = meta.get("event_identifier")
    event_identity_key = meta.get("event_identity_key")
    required_strs = (run_scope, id_namespace, event_identifier, event_identity_key)
    if any(not isinstance(val, str) or not val.strip() for val in required_strs):
        issues.append(f"{rid}: EVIDENCE_REF_INVALID_METADATA")
    else:
        payload = {
            "rule_version": rule_version,
            "run_scope": run_scope,
            "id_namespace": id_namespace,
            "event_identifier": event_identifier,
        }
        if event_identity_key != canonical_json(payload):
            issues.append(f"{rid}: EVIDENCE_REF_EVENT_IDENTITY_MISMATCH:key")
        if rule_version == RETRIEVAL_IDENTITY_RULE_VERSION and stable_id("retrieval", payload) != rid:
            issues.append(f"{rid}: EVIDENCE_REF_EVENT_IDENTITY_MISMATCH:retrieval_id")

    recovery_status = entry.get("recovery_status")
    expected_role = _REF_ROLE_BY_STATUS.get(str(recovery_status))
    role = meta.get("role")
    if expected_role is None:
        issues.append(f"{rid}: EVIDENCE_REF_INVALID_METADATA")
    elif role != expected_role:
        issues.append(f"{rid}: EVIDENCE_REF_ROLE_MISMATCH:{role}!={expected_role}")

    return {
        "evidence_record_sha256": rec_sha,
        "rule_version": str(rule_version or ""),
        "event_identity_key": str(event_identity_key or ""),
        "run_scope": str(run_scope or ""),
        "id_namespace": str(id_namespace or ""),
        "event_identifier": str(event_identifier or ""),
        "role": str(role or ""),
    }, issues


def _check_corroborating_ledger(
    repo_root: Path,
    by_id: dict[str, dict[str, Any]],
    ledger_rows: list[dict[str, Any]],
    *,
    files: bool,
) -> list[str]:
    issues: list[str] = []
    seen_locators: set[tuple[str, str, str]] = set()
    ref_entries = [entry for entry in ledger_rows if entry.get("field_name") == "retrieval_evidence_reference"]
    if not ref_entries:
        return issues

    reclassified, historical_review_verified = _load_canonical_review(repo_root) if files else (set(), False)
    primary_counts: dict[str, int] = defaultdict(int)
    group_identity_sigs: dict[str, set[tuple[str, str, str, str, str]]] = defaultdict(set)
    group_outcomes: dict[str, list[tuple[Any, ...]]] = defaultdict(list)

    for entry in ref_entries:
        rid = entry.get("recovered_value")
        if not isinstance(rid, str) or rid not in by_id:
            issues.append(f"{rid}: EVIDENCE_REF_ORPHAN_RETRIEVAL")
            continue
        retrieval = by_id[rid]
        if entry.get("raw_blob_sha256") != retrieval["raw_blob_sha256"]:
            issues.append(f"{rid}: EVIDENCE_REF_BLOB_MISMATCH")

        parsed, parse_issues = _parse_reference_metadata(rid, entry)
        issues.extend(parse_issues)
        if entry.get("recovery_status") == "RETRIEVAL_EVIDENCE_PRIMARY":
            primary_counts[rid] += 1
        elif rid not in primary_counts:
            primary_counts[rid] += 0
        if parsed is None:
            continue

        group_identity_sigs[rid].add(
            (
                parsed["rule_version"],
                parsed["event_identity_key"],
                parsed["run_scope"],
                parsed["id_namespace"],
                parsed["event_identifier"],
            )
        )

        rec_sha = parsed["evidence_record_sha256"]
        ev_path = entry.get("evidence_path")
        ev_loc = entry.get("evidence_locator")
        ev_file_sha = entry.get("evidence_file_sha256")
        if not isinstance(ev_path, str) or not isinstance(ev_loc, str):
            issues.append(f"{rid}: EVIDENCE_REF_INVALID_METADATA")
            continue
        loc_key = (rid, ev_path, ev_loc)
        if loc_key in seen_locators:
            issues.append(f"{rid}: EVIDENCE_REF_DUPLICATE_LOCATOR {ev_path} ({ev_loc})")
            continue
        seen_locators.add(loc_key)
        if retrieval["strict_source_input_eligible"] is not True:
            continue
        if entry.get("recovery_status") == "RETRIEVAL_EVIDENCE_PRIMARY":
            if (ev_path, ev_loc, ev_file_sha, rec_sha) != (
                retrieval["evidence_path"],
                retrieval["evidence_locator"],
                retrieval["evidence_file_sha256"],
                retrieval["evidence_record_sha256"],
            ):
                issues.append(f"{rid}: EVIDENCE_REF_PRIMARY_MISMATCH")
        if files:
            ref_issues, record = _load_and_check_evidence_reference(
                repo_root,
                rid,
                retrieval,
                evidence_path=ev_path,
                evidence_locator=ev_loc,
                evidence_file_sha256=ev_file_sha,
                evidence_record_sha256=rec_sha,
                check_requested_url=True,
                reclassified=reclassified,
                historical_review_verified=historical_review_verified,
                enforce_outcome=False,
            )
            issues.extend(ref_issues)
            if record is not None:
                observed_identity, _ = _extract_event_identity(ev_path, record)
                declared_identity = (
                    parsed["rule_version"],
                    parsed["run_scope"],
                    parsed["id_namespace"],
                    parsed["event_identifier"],
                )
                if observed_identity is None or (RETRIEVAL_IDENTITY_RULE_VERSION, *observed_identity) != declared_identity:
                    issues.append(f"{rid}: EVIDENCE_REF_EVENT_IDENTITY_MISMATCH:{ev_path} ({ev_loc})")

                missing_review = (
                    ev_path.startswith("data/stage_4_4_runs/stage4_4_prod_batch_") and not historical_review_verified
                )
                block = outcome_block(record, reclassified, missing_review=missing_review)
                if block is not None:
                    issues.append(f"{rid}: EVIDENCE_REF_OUTCOME_BLOCKED:{block}")
                group_outcomes[rid].append(_candidate_consistency_fields(retrieval, record)["outcome"])

    for rid, count in primary_counts.items():
        if count != 1:
            issues.append(f"{rid}: EVIDENCE_REF_PRIMARY_COUNT:{count}")
    for rid, sigs in group_identity_sigs.items():
        if len(sigs) > 1:
            issues.append(f"{rid}: EVIDENCE_REF_GROUP_IDENTITY_MISMATCH")
    for rid, outcomes in group_outcomes.items():
        if len({repr(sig) for sig in outcomes}) > 1:
            issues.append(f"{rid}: EVIDENCE_REF_OUTCOME_CONFLICT")
    return issues


def _check_version(version: dict[str, Any], retrieval: dict[str, Any] | None) -> list[str]:
    vid = version["source_version_id"]
    if retrieval is None:
        return [f"{vid}: SOURCE_VERSION_RETRIEVAL_MISSING {version['retrieval_id']}"]
    issues = []
    if retrieval["strict_source_input_eligible"] is not True:
        issues.append(f"{vid}: SOURCE_VERSION_RETRIEVAL_NOT_STRICT {version['retrieval_id']}")
    for field in ("raw_blob_sha256", "source_id", "retrieved_at_real", "evidence_path", "evidence_locator"):
        if version[field] != retrieval[field]:
            issues.append(f"{vid}: SOURCE_VERSION_FIELD_MISMATCH:{field}")
    if not _capture_instants_match(retrieval.get("archive_datetime"), version.get("archive_datetime")):
        issues.append(f"{vid}: SOURCE_VERSION_FIELD_MISMATCH:archive_datetime")
    if version["canonical_or_final_url"] not in (retrieval["final_url"], retrieval["requested_url"]):
        issues.append(f"{vid}: SOURCE_VERSION_FIELD_MISMATCH:canonical_or_final_url")
    return issues


def verify_retrieval_evidence(
    repo_root: Path,
    retrievals: list[dict[str, Any]],
    source_versions: list[dict[str, Any]],
    *,
    provenance_recovery_ledger: list[dict[str, Any]] | None = None,
    files: bool = True,
) -> list[str]:
    """Return one issue per failed check. An empty list means every strict row and strict version resolves.

    files=False skips the file, hash and record checks and keeps the link checks. Use it only for an artifact
    whose evidence roots are absent from the checkout, and say so in the audit record.
    """
    issues: list[str] = []
    by_id = {row["retrieval_id"]: row for row in retrievals}
    has_archive_ledger = bool(
        provenance_recovery_ledger
        and any(entry.get("field_name") == "archive_datetime" for entry in provenance_recovery_ledger)
    )
    archive_ledger_by_lid: dict[str, dict[str, Any]] = {}
    if provenance_recovery_ledger:
        for entry in provenance_recovery_ledger:
            if entry.get("field_name") == "archive_datetime" and isinstance(entry.get("ledger_id"), str):
                archive_ledger_by_lid[entry["ledger_id"]] = entry
                if entry.get("recovery_status") == "RECOVERED_BY_ADAPTER":
                    try:
                        meta = json.loads(str(entry.get("reason") or ""))
                    except (TypeError, json.JSONDecodeError):
                        meta = None
                    if not isinstance(meta, dict) or meta.get("adapter_version") != WAYBACK_CAPTURE_ADAPTER_VERSION:
                        issues.append(f"{entry['ledger_id']}: EVIDENCE_CAPTURE_ADAPTER_PROVENANCE_MISMATCH")

    if files:
        reclassified, historical_review_verified = _load_canonical_review(repo_root)
        for row in retrievals:
            if row["strict_source_input_eligible"] is True:
                lid = stable_id("provenance", {"retrieval": row["retrieval_id"], "field": "archive_datetime"})
                issues.extend(
                    _check_retrieval(
                        repo_root,
                        row,
                        reclassified=reclassified,
                        historical_review_verified=historical_review_verified,
                        adapter_ledger_entry=archive_ledger_by_lid.get(lid),
                        require_adapter_ledger=has_archive_ledger,
                    )
                )
    for version in source_versions:
        if version["strict_source_input_eligible"] is True:
            issues.extend(_check_version(version, by_id.get(version["retrieval_id"])))
    if provenance_recovery_ledger is not None:
        issues.extend(_check_corroborating_ledger(repo_root, by_id, provenance_recovery_ledger, files=files))
    return issues
