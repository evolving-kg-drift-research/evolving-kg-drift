"""Stage 4.4 crash-safe raw acquisition writer with append-only attempt WAL."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .hashing import stable_id, utc_now_iso
from .inventory import _parse_aware_utc
from .run import get_run_dir, load_run_manifest
from .storage import append_jsonl, write_bytes_cas

ATTEMPT_RULE_VERSION = "s44_attempt_v1"
ATTEMPT_WAL_RELATIVE = Path("logs") / "acquisition_attempts_wal.jsonl"
RAW_ACQUISITION_LOG_RELATIVE = Path("logs") / "raw_acquisition_log.jsonl"


@dataclass(frozen=True)
class AcquisitionTarget:
    source_id: str
    requested_url: str


@dataclass(frozen=True)
class TransportResult:
    ok: bool
    final_url: str | None = None
    payload: bytes | None = None
    retrieved_at_real: str | None = None
    archive_datetime: str | None = None
    http_status: int | None = None
    failure_reason: str | None = None


def make_attempt_id(
    run_id: str,
    source_id: str,
    requested_url: str,
    attempt_index: int,
) -> str:
    """Return a deterministic attempt_id distinguishing retries on the same target."""
    return stable_id(
        "attempt",
        {
            "rule_version": ATTEMPT_RULE_VERSION,
            "run_id": run_id,
            "source_id": source_id,
            "requested_url": requested_url,
            "attempt_index": attempt_index,
        },
    )


def load_attempt_wal(wal_path: Path) -> list[dict[str, Any]]:
    if not wal_path.is_file():
        return []
    return [
        json.loads(line)
        for line in wal_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def record_zero_attempt_scope(repo_root: Path, run_id: str, reason: str) -> dict[str, Any]:
    """Explicitly attest that zero acquisition attempts were planned for a run."""
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Explicit zero-attempt scope requires a non-empty reason")
    load_run_manifest(repo_root, run_id)
    run_dir = get_run_dir(repo_root, run_id)
    event = {
        "event_type": "RUN_ATTEMPT_SCOPE",
        "run_id": run_id,
        "planned_attempt_count": 0,
        "explicit_empty_scope": True,
        "reason": reason.strip(),
        "recorded_at_real": utc_now_iso(),
    }
    append_jsonl(run_dir / ATTEMPT_WAL_RELATIVE, event)
    return event


def acquire_raw_targets(
    repo_root: Path,
    run_id: str,
    targets: Sequence[AcquisitionTarget],
    transport: Callable[[AcquisitionTarget], TransportResult],
    *,
    retry_failed: bool = False,
    close_interrupted: bool = False,
) -> dict[str, Any]:
    """Acquire raw payloads through an injected transport, recording start before I/O."""
    load_run_manifest(repo_root, run_id)
    run_dir = get_run_dir(repo_root, run_id)
    wal_path = run_dir / ATTEMPT_WAL_RELATIVE
    retrieval_log_path = repo_root / RAW_ACQUISITION_LOG_RELATIVE

    existing_events = load_attempt_wal(wal_path)
    started_by_id: dict[str, dict[str, Any]] = {}
    outcomes_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    max_index_by_key: dict[tuple[str, str], int] = defaultdict(int)

    for event in existing_events:
        etype = event.get("event_type")
        aid = event.get("attempt_id")
        if etype == "ATTEMPT_STARTED" and isinstance(aid, str):
            started_by_id[aid] = event
            key = (str(event.get("source_id", "")), str(event.get("requested_url", "")))
            idx = event.get("attempt_index")
            if isinstance(idx, int) and idx > max_index_by_key[key]:
                max_index_by_key[key] = idx
        elif etype == "ATTEMPT_OUTCOME" and isinstance(aid, str):
            outcomes_by_id[aid].append(event)

    closed_interrupted: list[str] = []
    if close_interrupted:
        for aid, started in sorted(started_by_id.items()):
            if aid not in outcomes_by_id:
                outcome = {
                    "event_type": "ATTEMPT_OUTCOME",
                    "attempt_id": aid,
                    "run_id": run_id,
                    "source_id": started["source_id"],
                    "requested_url": started["requested_url"],
                    "attempt_index": started["attempt_index"],
                    "status": "FAILURE",
                    "failed_at_real": utc_now_iso(),
                    "failure_reason": "INTERRUPTED_BEFORE_OUTCOME_CLOSED_ON_RESUME",
                    "http_status": None,
                }
                append_jsonl(wal_path, outcome)
                outcomes_by_id[aid].append(outcome)
                closed_interrupted.append(aid)

    succeeded_keys: set[tuple[str, str]] = set()
    failed_keys: set[tuple[str, str]] = set()
    open_keys: set[tuple[str, str]] = set()
    for aid, started in started_by_id.items():
        key = (str(started.get("source_id", "")), str(started.get("requested_url", "")))
        outs = outcomes_by_id.get(aid, [])
        if not outs:
            open_keys.add(key)
        elif any(o.get("status") == "SUCCESS" for o in outs):
            succeeded_keys.add(key)
        else:
            failed_keys.add(key)

    started_now: list[str] = []
    succeeded_now: list[str] = []
    failed_now: list[str] = []
    skipped_existing: list[str] = []

    for target in targets:
        key = (target.source_id, target.requested_url)
        if key in succeeded_keys:
            skipped_existing.append(target.requested_url)
            continue
        if key in open_keys:
            skipped_existing.append(target.requested_url)
            continue
        if key in failed_keys and not retry_failed:
            skipped_existing.append(target.requested_url)
            continue

        attempt_index = max_index_by_key[key] + 1
        max_index_by_key[key] = attempt_index
        attempt_id = make_attempt_id(run_id, target.source_id, target.requested_url, attempt_index)

        # Record start append-only BEFORE calling transport so any crash leaves an open attempt.
        start_event = {
            "event_type": "ATTEMPT_STARTED",
            "attempt_id": attempt_id,
            "run_id": run_id,
            "source_id": target.source_id,
            "requested_url": target.requested_url,
            "attempt_index": attempt_index,
            "started_at_real": utc_now_iso(),
        }
        append_jsonl(wal_path, start_event)
        started_now.append(attempt_id)

        try:
            result = transport(target)
        except (OSError, TimeoutError, ValueError) as exc:
            failure_event = {
                "event_type": "ATTEMPT_OUTCOME",
                "attempt_id": attempt_id,
                "run_id": run_id,
                "source_id": target.source_id,
                "requested_url": target.requested_url,
                "attempt_index": attempt_index,
                "status": "FAILURE",
                "failed_at_real": utc_now_iso(),
                "failure_reason": f"{type(exc).__name__}: {exc}",
                "http_status": None,
            }
            append_jsonl(wal_path, failure_event)
            failed_now.append(attempt_id)
            continue

        if result.ok:
            if result.payload is None or not isinstance(result.final_url, str) or not result.final_url.strip():
                raise ValueError(f"Successful transport result for {attempt_id} missing payload or final_url")
            retrieved_utc = _parse_aware_utc(str(result.retrieved_at_real or "")).isoformat()
            archive_utc = (
                _parse_aware_utc(result.archive_datetime).isoformat()
                if isinstance(result.archive_datetime, str) and result.archive_datetime.strip()
                else None
            )
            payload_hash = hashlib.sha256(result.payload).hexdigest()
            rel_blob = f"data/raw/stage_4_4/blobs/sha256/{payload_hash[:2]}/{payload_hash}.bin"
            write_bytes_cas(repo_root / rel_blob, result.payload, payload_hash)

            retrieval_record = {
                "status": "SUCCESS",
                "event_id": attempt_id,
                "attempt_id": attempt_id,
                "run_id": run_id,
                "payload_sha256": payload_hash,
                "source_id": target.source_id,
                "requested_url": target.requested_url,
                "final_url": result.final_url,
                "retrieved_at_real": retrieved_utc,
                "archive_datetime": archive_utc,
                "http_status": result.http_status,
            }
            append_jsonl(retrieval_log_path, retrieval_record)

            success_event = {
                "event_type": "ATTEMPT_OUTCOME",
                "attempt_id": attempt_id,
                "run_id": run_id,
                "source_id": target.source_id,
                "requested_url": target.requested_url,
                "final_url": result.final_url,
                "attempt_index": attempt_index,
                "status": "SUCCESS",
                "retrieved_at_real": retrieved_utc,
                "archive_datetime": archive_utc,
                "content_hash_sha256": payload_hash,
                "raw_blob_path": rel_blob,
                "http_status": result.http_status,
            }
            append_jsonl(wal_path, success_event)
            succeeded_keys.add(key)
            succeeded_now.append(attempt_id)
        else:
            reason = result.failure_reason if isinstance(result.failure_reason, str) and result.failure_reason.strip() else "UNKNOWN_FAILURE_UNSPECIFIED"
            failure_event = {
                "event_type": "ATTEMPT_OUTCOME",
                "attempt_id": attempt_id,
                "run_id": run_id,
                "source_id": target.source_id,
                "requested_url": target.requested_url,
                "attempt_index": attempt_index,
                "status": "FAILURE",
                "failed_at_real": utc_now_iso(),
                "failure_reason": reason,
                "http_status": result.http_status,
            }
            append_jsonl(wal_path, failure_event)
            failed_now.append(attempt_id)

    return {
        "run_id": run_id,
        "wal_path": str(wal_path),
        "closed_interrupted": closed_interrupted,
        "started_now": started_now,
        "succeeded_now": succeeded_now,
        "failed_now": failed_now,
        "skipped_existing": skipped_existing,
    }
