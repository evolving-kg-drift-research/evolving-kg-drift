"""Ticket A raw inventory, evidence recovery, body extraction, and exact deduplication."""

from __future__ import annotations

import json
import re
import urllib.parse
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import pyarrow.parquet as pq
from bs4 import BeautifulSoup

from temporal.evidence_time import is_strict_naive_iso, parse_strict_aware_iso

from .baseline import inspect_source_lock
from .contracts import ContractError, make_row
from .evidence import IDENTITY_NORMALIZATION_VERSION, normalize_clean_text
from .hashing import (
    canonical_json,
    repo_relative,
    sha256_file,
    sha256_json,
    sha256_text,
    stable_id,
    utc_now_iso,
)
from .readiness import raw_input_blockers
from .reconcile import reconcile_stage_4_3
from .run import (
    create_stage_manifest,
    get_run_dir,
    load_run_manifest,
    package_fingerprint,
)
from .storage import (
    append_jsonl,
    read_json,
    read_yaml,
    write_json_immutable,
    write_parquet_immutable,
    write_text_cas,
)
from .tuoitre_parser_v3 import (
    PARSER_VERSION as TUOITRE_PARSER_V3_VERSION,
    extract_tuoitre_components_v3,
)
from .tuoitre_parser_v2 import PARSER_VERSION as TUOITRE_PARSER_VERSION, extract_tuoitre_components

RAW_SCOPE_RELATIVE = Path("data/raw/stage_4_4")
BLOB_SCOPE_RELATIVE = RAW_SCOPE_RELATIVE / "blobs" / "sha256"
CANONICAL_REVIEW = Path("data/stage_4_4_runs/stage4_4_final_canonical_v2/reclassification_decisions.parquet")
V31_REVIEW_SHA256 = "aa16f2e83acd7cae4ae1b6d8f035a3e78f732ea93d98a68c20201631b58c3e27"
ELIGIBILITY_RULE = "acquisition_success_v3"
SOFT404_DESTINATION_RULE_VERSION = "vnexpress_soft404_destination_v1"
SOFT404_DESTINATION_VNEXPRESS_REASON = "SOFT404_VNEXPRESS_DESTINATION_V1"
RETRIEVAL_IDENTITY_RULE_VERSION = "retrieval_event_identity_v1"
WAYBACK_CAPTURE_ADAPTER_VERSION = "historical_wayback_memento_capture_v1"
_MEMENTO_DATE = re.compile(
    r"(?:(?P<weekday>[a-z]{3}),[ \t]+)?(?P<day>[0-9]{1,2})[ \t]+(?P<month>[a-z]{3})[ \t]+"
    r"(?P<year>[0-9]{4})[ \t]+(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2}):(?P<second>[0-9]{2})"
    r"[ \t]+(?P<zone>[a-z]{1,3}|[+-][0-9]{4})",
    re.ASCII | re.IGNORECASE,
)
_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_WEEKDAYS = "mon tue wed thu fri sat sun".split()
# Preserve the named zones recognized by the previous email date parser.
_ZONE_HOURS = {
    "UT": 0, "UTC": 0, "GMT": 0, "Z": 0,
    "AST": -4, "ADT": -3, "EST": -5, "EDT": -4, "CST": -6, "CDT": -5,
    "MST": -7, "MDT": -6, "PST": -8, "PDT": -7,
}
_WAYBACK_REPLAY_URL_RE = re.compile(
    r"^https?://web\.archive\.org/web/(\d{14})(?:[a-z_]+)?/(https?://.+)$",
    re.IGNORECASE,
)
LEGACY_PARSER_VERSION = "html_body_extract_v1"
PARSER_VERSION = "html_body_extract_v2"
VNEXPRESS_PROFILE_VERSION = "vnexpress_html_v1"
SUPPORTED_HTML_SOURCE_PARSERS = frozenset({"tuoitre_congnghe", "vnexpress_sohoa"})
RAW_SOURCE_ID_RULE_VERSION = "raw_source_state_v1"
RAW_HASH_MANIFEST_VERSION = "raw_hash_manifest_v1"
RAW_HASH_MANIFEST_RELATIVE = Path("reports/raw_hash_manifest.json")
SOURCE_REVISION_EDGE_RULE_VERSION = "observed_hash_change_v1"
SOURCE_REVISION_EDGES_MANIFEST_VERSION = "source_revision_edges_manifest_v1"
SOURCE_REVISION_EDGES_MANIFEST_RELATIVE = Path("reports/source_revision_edges_manifest.json")
HASH_FIELDS = {"payload_sha256", "raw_payload_sha256", "content_hash_sha256", "blob_sha256", "sha256"}
EVIDENCE_ROOTS = (
    Path("data/stage_4_3_runs"),
    Path("data/stage_4_4_runs"),
    Path("data/manifests"),
    Path("reports"),
    Path("logs"),
)


def _package_parser_fingerprint() -> str:
    inventory_path = Path(__file__)
    tuoitre_path = inventory_path.with_name("tuoitre_parser_v2.py")
    return sha256_json(
        {
            "inventory.py": sha256_file(inventory_path),
            "tuoitre_parser_v2.py": sha256_file(tuoitre_path),
        }
    )


def _sorted_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted((path for path in root.rglob("*") if path.is_file()), key=lambda path: path.as_posix())


def load_source_registry_rows(repo_root: Path) -> list[dict[str, Any]]:
    """Build deterministic source_registry rows from config/sources.yaml."""
    sources_path = repo_root / "config" / "sources.yaml"
    if not sources_path.is_file():
        return []
    document = read_yaml(sources_path)
    if not isinstance(document, dict) or not isinstance(document.get("sources"), dict):
        raise ContractError("config/sources.yaml must contain a 'sources' mapping")
    rows: list[dict[str, Any]] = []
    for key, spec in document["sources"].items():
        if not isinstance(spec, dict):
            raise ContractError(f"Source entry {key!r} in config/sources.yaml must be a mapping")
        declared_id = spec.get("source_id")
        if declared_id is not None and declared_id != key:
            raise ContractError(f"Source entry {key!r} mismatches declared source_id={declared_id!r}")
        source_id = declared_id or key
        trust_notes = spec.get("trust_notes")
        archive_availability = spec.get("archive_availability")
        robots_legal_notes = spec.get("robots_legal_notes")
        rows.append(
            make_row(
                "source_registry",
                source_id=source_id,
                name=spec.get("name"),
                domain=spec.get("domain"),
                source_type=spec.get("source_type"),
                rss=spec.get("rss"),
                enabled=spec.get("enabled"),
                trust_notes=trust_notes.strip() if isinstance(trust_notes, str) else trust_notes,
                archive_availability=(
                    archive_availability.strip()
                    if isinstance(archive_availability, str)
                    else archive_availability
                ),
                robots_legal_notes=(
                    robots_legal_notes.strip()
                    if isinstance(robots_legal_notes, str)
                    else robots_legal_notes
                ),
            )
        )
    return sorted(rows, key=lambda row: str(row["source_id"]))


def _parse_aware_utc(value: str) -> datetime:
    try:
        return parse_strict_aware_iso(value, normalize_utc=True)
    except ValueError as exc:
        raise ContractError(f"Timezone-aware ISO timestamp required, got {value!r}") from exc


def _normalize_wayback_original_url(raw_url: str) -> str | None:
    """Normalize HTTP(S) target/original URL deterministically without collapsing distinct paths."""
    if not isinstance(raw_url, str) or not raw_url.strip():
        return None
    parts = urllib.parse.urlsplit(raw_url.strip())
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"} or not parts.hostname:
        return None
    host = parts.hostname.lower()
    try:
        port = parts.port
    except ValueError:
        return None
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443) or port is None:
        netloc = host
    else:
        netloc = f"{host}:{port}"
    path = parts.path or "/"
    return urllib.parse.urlunsplit((scheme, netloc, path, parts.query, ""))


def _extract_wayback_replay(final_url: str | None) -> tuple[datetime, str] | None:
    """Parse actual Wayback replay final_url into (replay_utc, normalized_embedded_original_url)."""
    if not isinstance(final_url, str) or not final_url.strip():
        return None
    match = _WAYBACK_REPLAY_URL_RE.match(final_url.strip())
    if not match:
        return None
    digits, embedded = match.groups()
    try:
        replay_dt = datetime.strptime(digits, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    norm_embedded = _normalize_wayback_original_url(embedded)
    if norm_embedded is None:
        return None
    return replay_dt, norm_embedded


def _extract_memento_header_utc(record: Mapping[str, Any]) -> datetime | None:
    """Parse Memento-Datetime HTTP response header into aware UTC datetime."""
    raw_headers = record.get("http_headers_json")
    headers: Mapping[str, Any] | None = None
    if isinstance(raw_headers, Mapping):
        headers = raw_headers
    elif isinstance(raw_headers, str) and raw_headers.strip():
        try:
            parsed = json.loads(raw_headers)
        except json.JSONDecodeError:
            return None
        if isinstance(parsed, Mapping):
            headers = parsed
    if not headers:
        return None
    memento_raw = None
    for key, value in headers.items():
        if str(key).lower() == "memento-datetime" and isinstance(value, str) and value.strip():
            memento_raw = value.strip()
            break
    if memento_raw is None:
        return None
    # Email date parsing expands 0001 to 2001 and carries +0060 into +0100.
    # Read the original fields before comparing against the replay instant.
    match = _MEMENTO_DATE.fullmatch(memento_raw)
    if match is None:
        return None
    zone = match["zone"].upper()
    if zone in _ZONE_HOURS:
        offset = timedelta(hours=_ZONE_HOURS[zone])
    elif zone[0] in "+-" and zone != "-0000":
        hours, minutes = int(zone[1:3]), int(zone[3:])
        if hours > 23 or minutes > 59:
            return None
        offset = timedelta(hours=hours, minutes=minutes)
        if zone[0] == "-":
            offset = -offset
    else:
        return None
    try:
        parsed_dt = datetime(
            int(match["year"]), _MONTHS.index(match["month"].lower()) + 1, int(match["day"]),
            int(match["hour"]), int(match["minute"]), int(match["second"]), tzinfo=timezone(offset),
        )
    except ValueError:
        return None
    if match["weekday"] and match["weekday"].lower() != _WEEKDAYS[parsed_dt.weekday()]:
        return None
    try:
        return parsed_dt.astimezone(timezone.utc)
    except OverflowError:
        return None


def _has_unclassified_archive_or_revision(
    record: Mapping[str, Any],
    *,
    resolved_archive_datetime: str | None = None,
) -> bool:
    if record.get("archive_datetime") is not None or resolved_archive_datetime is not None:
        return False
    legacy_value = record.get("archive_or_revision_datetime")
    if legacy_value is None:
        return False
    return not isinstance(legacy_value, str) or bool(legacy_value.strip())


def _normalize_capture_datetime(
    record: Mapping[str, Any],
    *,
    evidence_path: str,
    evidence_locator: str,
) -> str | None:
    """Read and UTC-normalize explicit archive_datetime; never infer from archive_or_revision_datetime."""
    raw_capture = record.get("archive_datetime")
    if raw_capture is None:
        return None
    if not isinstance(raw_capture, str) or not raw_capture.strip():
        raise ContractError(
            f"Invalid archive_datetime at {evidence_path} ({evidence_locator}): "
            f"timezone-aware ISO timestamp required, got {raw_capture!r}"
        )
    try:
        return _parse_aware_utc(raw_capture).isoformat()
    except (ContractError, ValueError) as exc:
        raise ContractError(
            f"Invalid archive_datetime at {evidence_path} ({evidence_locator}): {exc}"
        ) from exc


def build_raw_source_version_rows(
    recovery_rows: Iterable[Mapping[str, Any]],
    raw_inventory_rows: Iterable[Mapping[str, Any]],
    source_registry_rows: Iterable[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Group strict registered retrievals by (source_id, sha256, final_url) using min UTC time."""
    registered_sources = {str(row["source_id"]) for row in source_registry_rows if row.get("source_id")}
    ok_blob_paths: dict[str, str] = {}
    for inv in sorted(raw_inventory_rows, key=lambda item: str(item.get("relative_path", ""))):
        raw_hash = inv.get("raw_blob_sha256")
        if inv.get("raw_kind") == "RAW_BLOB" and inv.get("read_status") == "OK" and isinstance(raw_hash, str):
            ok_blob_paths.setdefault(raw_hash, str(inv["relative_path"]))

    grouped: dict[tuple[str, str, str], list[Mapping[str, Any]]] = defaultdict(list)
    missing_issues: list[dict[str, Any]] = []
    for row in recovery_rows:
        if row.get("strict_source_input_eligible") is not True:
            continue
        source_id = row.get("source_id")
        raw_hash = row.get("raw_blob_sha256")
        final_url = row.get("final_url")
        retrieval_id = row.get("retrieval_id")
        if not isinstance(source_id, str) or source_id not in registered_sources:
            missing_issues.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id(
                        "issue",
                        {"kind": "unregistered_source_id", "retrieval_id": retrieval_id, "source_id": source_id},
                    ),
                    issue_type="UNREGISTERED_SOURCE_ID",
                    raw_candidate_id=None,
                    raw_blob_sha256=raw_hash if isinstance(raw_hash, str) else None,
                    severity="BLOCKER",
                    blocks_strict_input=True,
                    reason=(
                        f"Strict retrieval {retrieval_id} references unregistered source_id={source_id!r}; "
                        "excluded from raw_source_versions."
                    ),
                    recommended_next_action="Register source_id in config/sources.yaml or exclude unregistered source.",
                )
            )
            continue
        if not isinstance(raw_hash, str) or raw_hash not in ok_blob_paths:
            missing_issues.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id(
                        "issue",
                        {"kind": "unverified_blob_for_raw_source", "retrieval_id": retrieval_id, "raw_blob_sha256": raw_hash},
                    ),
                    issue_type="UNVERIFIED_RAW_BLOB_FOR_SOURCE_VERSION",
                    raw_candidate_id=None,
                    raw_blob_sha256=raw_hash if isinstance(raw_hash, str) else None,
                    severity="BLOCKER",
                    blocks_strict_input=True,
                    reason=f"Strict retrieval {retrieval_id} references missing or unreadable raw blob {raw_hash!r}.",
                    recommended_next_action="Verify raw blob bytes in data/raw/stage_4_4 before materializing raw_source_versions.",
                )
            )
            continue
        if not isinstance(final_url, str) or not final_url.strip():
            raise ContractError(f"Strict retrieval {retrieval_id} is missing final_url")
        grouped[(source_id, raw_hash, final_url)].append(row)

    rows: list[dict[str, Any]] = []
    for (source_id, raw_hash, final_url), group in sorted(grouped.items()):
        raw_source_id = stable_id(
            "rawsource",
            {
                "rule_version": RAW_SOURCE_ID_RULE_VERSION,
                "source_id": source_id,
                "raw_blob_sha256": raw_hash,
                "url": final_url,
            },
        )
        distinct_archive_times = sorted(
            {
                _parse_aware_utc(str(item["archive_datetime"]))
                for item in group
                if isinstance(item.get("archive_datetime"), str) and item["archive_datetime"].strip()
            }
        )
        if len(distinct_archive_times) > 1:
            retrieval_ids = sorted(str(item["retrieval_id"]) for item in group)
            conflicting_utc = [ts.isoformat() for ts in distinct_archive_times]
            missing_issues.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id(
                        "issue",
                        {
                            "kind": "conflicting_archive_datetime",
                            "raw_source_id": raw_source_id,
                            "conflicting_utc": conflicting_utc,
                            "retrieval_ids": retrieval_ids,
                        },
                    ),
                    issue_type="CONFLICTING_ARCHIVE_DATETIME",
                    raw_candidate_id=None,
                    raw_blob_sha256=raw_hash,
                    severity="BLOCKER",
                    blocks_strict_input=True,
                    reason=(
                        f"raw_source_id={raw_source_id} has conflicting archive_datetime values "
                        f"{canonical_json(conflicting_utc)} across retrievals {canonical_json(retrieval_ids)}; "
                        "certification blocked fail-closed."
                    ),
                    recommended_next_action=(
                        "Inspect all cited retrieval_ids for this (source_id, raw_blob_sha256, final_url) state "
                        "before certifying archive_or_revision_datetime."
                    ),
                )
            )
            continue
        min_retrieved = min(_parse_aware_utc(str(item["retrieved_at_real"])) for item in group).isoformat()
        archive_value = distinct_archive_times[0].isoformat() if distinct_archive_times else None
        rows.append(
            make_row(
                "raw_source_versions",
                raw_source_id=raw_source_id,
                source_id=source_id,
                url=final_url,
                content_hash_sha256=raw_hash,
                retrieved_at_real=min_retrieved,
                published_at_declared=None,
                updated_at_declared=None,
                archive_or_revision_datetime=archive_value,
                source_version_relation="unknown",
                raw_blob_path=ok_blob_paths[raw_hash],
            )
        )
    return sorted(rows, key=lambda row: str(row["raw_source_id"])), missing_issues


def derive_source_revision_edges(
    retrieval_rows: Iterable[Mapping[str, Any]],
    raw_source_rows: Iterable[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Policy observed_hash_change_v1 (decision package item 8): consecutive UTC observations of one
    (source_id, final_url) locator whose certified states differ. Returns (edges, unresolved-order blockers)."""
    state_ids = {
        (str(row["source_id"]), str(row["content_hash_sha256"]), str(row["url"])): str(row["raw_source_id"])
        for row in raw_source_rows
    }
    by_locator: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for row in retrieval_rows:
        if row.get("strict_source_input_eligible") is True or str(row.get("provenance_status")).startswith(ELIGIBILITY_RULE + ":"):
            by_locator[(str(row.get("source_id")), str(row.get("final_url")))].append(row)

    edges: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    for (source_id, url), group in sorted(by_locator.items()):
        buckets: dict[datetime, list[Mapping[str, Any]]] = defaultdict(list)
        for row in group:
            buckets[_parse_aware_utc(str(row["retrieved_at_real"]))].append(row)
        previous: tuple[str, Mapping[str, Any], datetime] | None = None
        for instant in sorted(buckets):
            at_instant = sorted(buckets[instant], key=lambda item: str(item["retrieval_id"]))
            if any(not item["strict_source_input_eligible"] for item in at_instant):
                previous = None
                continue
            hashes = sorted({str(item["raw_blob_sha256"]) for item in at_instant})
            if len(hashes) > 1:
                retrieval_ids = [str(item["retrieval_id"]) for item in at_instant]
                unresolved.append(
                    make_row(
                        "missing_coverage_ledger",
                        issue_id=stable_id(
                            "issue",
                            {"kind": "unresolved_observation_order", "source_id": source_id, "url": url,
                             "instant": instant.isoformat(), "retrieval_ids": retrieval_ids},
                        ),
                        issue_type="UNRESOLVED_OBSERVATION_ORDER",
                        raw_candidate_id=None,
                        raw_blob_sha256=None,
                        severity="BLOCKER",
                        blocks_strict_input=True,
                        reason=(
                            f"Locator ({source_id}, {url}) has {len(hashes)} different hashes {canonical_json(hashes)} "
                            f"at the same UTC instant {instant.isoformat()} across retrievals {canonical_json(retrieval_ids)}; "
                            "no revision edge enters, leaves, or bridges this instant."
                        ),
                        recommended_next_action="Recover ordering evidence for these retrievals; do not infer order from ids or mtime.",
                    )
                )
                previous = None
                continue
            observation = at_instant[0]
            raw_source_id = state_ids.get((source_id, hashes[0], url))
            if raw_source_id is None:
                previous = None  # uncertified state: never bridge across it
                continue
            if previous is not None and previous[0] != raw_source_id:
                from_id, from_obs, from_instant = previous
                edges.append(
                    make_row(
                        "source_revision_edges",
                        revision_edge_id=stable_id(
                            "revisionedge",
                            {"rule_version": SOURCE_REVISION_EDGE_RULE_VERSION,
                             "from_retrieval_id": from_obs["retrieval_id"], "to_retrieval_id": observation["retrieval_id"]},
                        ),
                        rule_version=SOURCE_REVISION_EDGE_RULE_VERSION,
                        edge_type="observed_hash_change",
                        source_version_relation="unknown",
                        source_id=source_id,
                        locator_url=url,
                        from_raw_source_id=from_id,
                        to_raw_source_id=raw_source_id,
                        from_content_hash_sha256=str(from_obs["raw_blob_sha256"]),
                        to_content_hash_sha256=hashes[0],
                        from_retrieval_id=str(from_obs["retrieval_id"]),
                        to_retrieval_id=str(observation["retrieval_id"]),
                        from_retrieved_at_real=from_instant.isoformat(),
                        to_retrieved_at_real=instant.isoformat(),
                    )
                )
            previous = (raw_source_id, observation, instant)
    return (
        sorted(edges, key=lambda row: row["revision_edge_id"]),
        sorted(unresolved, key=lambda row: row["issue_id"]),
    )


def trace_raw_source_retrievals(
    raw_source_row: Mapping[str, Any],
    retrieval_rows: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Deterministically trace a raw_source_versions row back to every proving strict retrieval."""
    source_id = raw_source_row.get("source_id")
    raw_hash = raw_source_row.get("content_hash_sha256")
    final_url = raw_source_row.get("url")
    matches = [
        dict(row)
        for row in retrieval_rows
        if row.get("strict_source_input_eligible") is True
        and row.get("source_id") == source_id
        and row.get("raw_blob_sha256") == raw_hash
        and row.get("final_url") == final_url
    ]
    return sorted(matches, key=lambda row: str(row.get("retrieval_id", "")))


def _filename_hash(path: Path) -> tuple[str | None, str]:
    candidate = path.stem.lower()
    if re.fullmatch(r"[0-9a-f]{64}", candidate):
        return candidate, "UNVERIFIED_FILENAME_CLAIM"
    return None, "NOT_HASH_NAMED"


def _sniff_content_type(path: Path) -> tuple[str, str]:
    with path.open("rb") as handle:
        header = handle.read(16384)
    trimmed = header.lstrip().lower()
    if b"<!doctype html" in trimmed[:1024] or b"<html" in trimmed[:4096]:
        return "text/html", "magic_html_prefix"
    if trimmed.startswith(b"<?xml"):
        return "application/xml", "magic_xml_prefix"
    if trimmed.startswith((b"{", b"[")):
        return "application/json", "magic_json_prefix"
    if b"\x00" not in header:
        try:
            header.decode("utf-8")
            return "text/plain", "utf8_probe"
        except UnicodeDecodeError:
            pass
    return "application/octet-stream", "binary_probe"


def _decode_raw(raw_bytes: bytes) -> tuple[str, str, list[str]]:
    """Decode bytes conservatively and record every non-default fallback."""

    head = raw_bytes[:8192].decode("latin-1", errors="ignore")
    declared = re.search(r"charset\s*=\s*[\"']?([A-Za-z0-9_\-]+)", head, flags=re.IGNORECASE)
    candidates = [declared.group(1)] if declared else []
    candidates.extend(["utf-8", "utf-8-sig", "windows-1258", "latin-1"])
    seen: set[str] = set()
    for encoding in candidates:
        normalized = encoding.lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        try:
            text = raw_bytes.decode(encoding)
            flags = [] if normalized in {"utf-8", "utf-8-sig"} else [f"DECODE_FALLBACK_{normalized.upper()}"]
            return text, encoding, flags
        except (LookupError, UnicodeDecodeError):
            continue
    return raw_bytes.decode("utf-8", errors="replace"), "utf-8-replace", ["DECODE_REPLACEMENT"]


_HTML_NOISE_TAGS = (
    "script",
    "style",
    "noscript",
    "template",
    "svg",
    "iframe",
    "form",
    "button",
    "nav",
    "footer",
    "aside",
    "header",
)


def _collapse_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u00a0", " ")).strip()


def _finalize_extracted_body(
    body_text: str,
    decoder: str,
    selector: str | None,
    flags: list[str],
    *,
    component_issue_reason: str | None = None,
    source_issue_type: str | None = None,
    source_issue_reason: str | None = None,
) -> dict[str, Any]:
    result_flags = list(flags)
    if not body_text:
        return {
            "extraction_status": "EMPTY_BODY",
            "body_text": None,
            "decoder": decoder,
            "selector": selector,
            "quality_flags": sorted(set(result_flags + ["EMPTY_BODY"])),
            "component_issue_reason": component_issue_reason,
            "source_issue_type": source_issue_type,
            "source_issue_reason": source_issue_reason,
        }
    if len(body_text) < 200:
        result_flags.append("SHORT_BODY_LT_200_CHARS")
    return {
        "extraction_status": "EXTRACTED",
        "body_text": body_text,
        "decoder": decoder,
        "selector": selector,
        "quality_flags": sorted(set(result_flags + ["BODY_EXTRACTED"])),
        "component_issue_reason": component_issue_reason,
        "source_issue_type": source_issue_type,
        "source_issue_reason": source_issue_reason,
    }


def _extract_generic_html(
    document: str,
    decoder: str,
    flags: list[str],
    *,
    selector_prefix: str = "",
    source_issue_type: str | None = None,
    source_issue_reason: str | None = None,
) -> dict[str, Any]:
    soup = BeautifulSoup(document, "html.parser")
    for node in soup(list(_HTML_NOISE_TAGS)):
        node.decompose()
    candidates: tuple[tuple[str, str], ...] = (
        ("article", "article"),
        ("article_body", "[class*='article-body'], [class*='article__body'], [class*='content-detail']"),
        ("main", "main"),
        ("body", "body"),
    )
    target = None
    selector = None
    for label, expression in candidates:
        target = soup.select_one(expression)
        if target is not None:
            selector = label
            break
    if target is None:
        return {
            "extraction_status": "PARSER_NO_BODY_NODE",
            "body_text": None,
            "decoder": decoder,
            "selector": None,
            "quality_flags": sorted(set(flags + ["PARSER_NO_BODY_NODE"])),
            "component_issue_reason": None,
            "source_issue_type": source_issue_type,
            "source_issue_reason": source_issue_reason,
        }
    body_text = _collapse_ws(target.get_text(" ", strip=True))
    local_flags = list(flags)
    if selector == "body":
        local_flags.append("PARSER_FALLBACK_BODY")
    full_selector = f"{selector_prefix}{selector}" if selector_prefix else selector
    return _finalize_extracted_body(
        body_text,
        decoder,
        full_selector,
        local_flags,
        source_issue_type=source_issue_type,
        source_issue_reason=source_issue_reason,
    )


def extract_body(path: Path, content_type: str) -> dict[str, Any]:
    """Legacy v1 body extraction preserved verbatim for historical scripts (s410_dev04*)."""

    if not content_type.startswith("text/"):
        return {
            "extraction_status": "NOT_APPLICABLE_NON_TEXT",
            "body_text": None,
            "decoder": None,
            "selector": None,
            "quality_flags": ["NON_TEXT_RAW"],
        }
    try:
        raw_bytes = path.read_bytes()
        document, decoder, flags = _decode_raw(raw_bytes)
        if content_type == "text/plain":
            body_text = _collapse_ws(document)
            result = _finalize_extracted_body(body_text, decoder, "raw_text", flags)
        else:
            result = _extract_generic_html(document, decoder, flags)
        return {
            key: result[key]
            for key in ("extraction_status", "body_text", "decoder", "selector", "quality_flags")
        }
    except Exception as exc:  # noqa: BLE001 - content remains in the raw inventory even if parser fails
        return {
            "extraction_status": "PARSER_ERROR",
            "body_text": None,
            "decoder": None,
            "selector": None,
            "quality_flags": ["PARSER_ERROR", type(exc).__name__],
        }


def _extract_tuoitre_for_inventory(
    document: str,
    decoder: str,
    flags: list[str],
    *,
    parser_version: str = TUOITRE_PARSER_VERSION,
) -> dict[str, Any]:
    if parser_version == TUOITRE_PARSER_V3_VERSION:
        parts = extract_tuoitre_components_v3(document)
        active_version = TUOITRE_PARSER_V3_VERSION
    elif parser_version == TUOITRE_PARSER_VERSION:
        parts = extract_tuoitre_components(document)
        active_version = TUOITRE_PARSER_VERSION
    else:
        raise ValueError(f"Unsupported Tuoi Tre parser version: {parser_version}")
    local_flags = list(flags)
    date_status = parts["date_published_status"]
    if date_status == "MISSING":
        local_flags.append("TUOITRE_DATE_PUBLISHED_MISSING")
    elif date_status == "NO_TIMEZONE":
        local_flags.append("TUOITRE_DATE_PUBLISHED_NO_TIMEZONE")
    elif date_status == "INVALID":
        local_flags.append("TUOITRE_DATE_PUBLISHED_INVALID")

    if not parts["has_title"] and not parts["has_sapo"] and not parts["has_content_node"]:
        # Never fall back to <article class="box-category-item"> related-news widgets on Tuoi Tre.
        return {
            "extraction_status": "PARSER_NO_BODY_NODE",
            "body_text": None,
            "decoder": decoder,
            "selector": None,
            "quality_flags": sorted(set(local_flags + ["PARSER_NO_BODY_NODE"])),
            "component_issue_reason": None,
            "source_issue_type": None,
            "source_issue_reason": None,
        }

    if not parts["text"]:
        return _finalize_extracted_body("", decoder, active_version, local_flags)

    component_issue_reason: str | None = None
    selector = active_version
    if not parts["has_title"]:
        local_flags.append("MISSING_TITLE")
        if not parts["has_sapo"]:
            local_flags.append("MISSING_SAPO")
        if (
            active_version == TUOITRE_PARSER_V3_VERSION
            and parts.get("layout_kind") == "emagazine_sp_detail_content"
            and parts.get("article_region_verified") is True
        ):
            local_flags.append("VERIFIED_EMAGAZINE_REGION")
            selector = f"{TUOITRE_PARSER_V3_VERSION}:emagazine_sp_detail_content"
        else:
            local_flags.append("UNVERIFIED_ARTICLE_REGION_HOLD")
            selector = f"{active_version}:content_only"
            component_issue_reason = (
                "Tuoi Tre article missing h1.detail-title/sapo; kept div[data-role='content'] text "
                "and held from automatic relation extraction pending region verification."
            )
    elif not parts["has_body"]:
        local_flags.extend(["MISSING_BODY_CONTENT", "TITLE_SAPO_ONLY"])
        if not parts["has_sapo"]:
            local_flags.append("MISSING_SAPO")
        selector = f"{active_version}:title_sapo_only"
        component_issue_reason = (
            "Tuoi Tre article has title+sapo only with empty div[data-role='content'] paragraphs "
            "after noise removal; do not treat as complete article body."
        )
    elif not parts["has_sapo"]:
        local_flags.append("MISSING_SAPO")

    return _finalize_extracted_body(
        str(parts["text"]),
        decoder,
        selector,
        local_flags,
        component_issue_reason=component_issue_reason,
    )


def _extract_vnexpress_for_inventory(document: str, decoder: str, flags: list[str]) -> dict[str, Any]:
    soup = BeautifulSoup(document, "html.parser")
    title_node = soup.select_one("h1.title-detail")
    sapo_node = soup.select_one("p.description")
    local_flags = list(flags)

    body_node = soup.select_one(".fck_detail")
    selector = f"{VNEXPRESS_PROFILE_VERSION}:fck_detail"
    if body_node is None:
        body_node = soup.select_one(".longform_wrapper")
        selector = f"{VNEXPRESS_PROFILE_VERSION}:longform_wrapper"
    if body_node is None:
        local_flags.append("VNEXPRESS_GENERIC_FALLBACK")
        return _extract_generic_html(
            document,
            decoder,
            local_flags,
            selector_prefix=f"{VNEXPRESS_PROFILE_VERSION}:fallback_",
        )

    body_node_ids = {id(body_node), *(id(desc) for desc in body_node.descendants)}
    protected_ancestors: set[int] = set()
    for node in (title_node, sapo_node):
        if node is not None:
            protected_ancestors.add(id(node))
            for parent in node.parents:
                protected_ancestors.add(id(parent))

    external_title = (
        _collapse_ws(title_node.get_text(" ", strip=True))
        if title_node is not None and id(title_node) not in body_node_ids
        else ""
    )
    external_sapo = (
        _collapse_ws(sapo_node.get_text(" ", strip=True))
        if sapo_node is not None and id(sapo_node) not in body_node_ids
        else ""
    )

    for noise in body_node(list(_HTML_NOISE_TAGS)):
        if id(noise) in protected_ancestors:
            continue
        noise.decompose()

    body_part = _collapse_ws(body_node.get_text(" ", strip=True))
    if title_node is None and sapo_node is None:
        local_flags.append("VNEXPRESS_LONGFORM_OR_ALT_LAYOUT")
    if not body_part and (external_title or external_sapo):
        local_flags.extend(["MISSING_BODY_CONTENT", "TITLE_SAPO_ONLY"])

    combined = "\n".join(part for part in (external_title, external_sapo, body_part) if part)
    return _finalize_extracted_body(combined, decoder, selector, local_flags)


def extract_body_for_source(
    path: Path,
    content_type: str,
    *,
    source_id: str | None = None,
    conflicting_sources: Sequence[str] = (),
    tuoitre_parser_version: str = TUOITRE_PARSER_VERSION,
) -> dict[str, Any]:
    """Versioned source-aware body extraction used by new inventory runs."""
    if tuoitre_parser_version not in {TUOITRE_PARSER_VERSION, TUOITRE_PARSER_V3_VERSION}:
        raise ValueError(f"Unsupported Tuoi Tre parser version: {tuoitre_parser_version}")

    if len(conflicting_sources) > 1:
        conflict_list = sorted({str(s).strip() for s in conflicting_sources if str(s).strip()})
        return {
            "extraction_status": "CONFLICTING_SOURCE_ID",
            "body_text": None,
            "decoder": None,
            "selector": None,
            "quality_flags": ["CONFLICTING_SOURCE_ID", *(f"SOURCE_ID:{s}" for s in conflict_list)],
            "component_issue_reason": None,
            "source_issue_type": None,
            "source_issue_reason": f"Conflicting source_ids for blob parser dispatch: {canonical_json(conflict_list)}",
        }

    normalized_source = source_id.strip() if isinstance(source_id, str) and source_id.strip() else None
    source_flags: list[str] = []
    source_issue_type: str | None = None
    source_issue_reason: str | None = None
    if normalized_source is None:
        source_flags.append("UNKNOWN_SOURCE_ID")
    elif normalized_source not in SUPPORTED_HTML_SOURCE_PARSERS:
        flag = f"UNREGISTERED_PARSER_SOURCE:{normalized_source}"
        source_flags.append(flag)
        source_issue_type = "UNREGISTERED_PARSER_SOURCE"
        source_issue_reason = (
            f"Source {normalized_source!r} has no source-specific HTML parser in {PARSER_VERSION}; "
            "used generic HTML selectors with explicit flag."
        )

    if not content_type.startswith("text/"):
        return {
            "extraction_status": "NOT_APPLICABLE_NON_TEXT",
            "body_text": None,
            "decoder": None,
            "selector": None,
            "quality_flags": sorted(set(["NON_TEXT_RAW", *source_flags])),
            "component_issue_reason": None,
            "source_issue_type": None,
            "source_issue_reason": None,
        }

    try:
        raw_bytes = path.read_bytes()
        document, decoder, decode_flags = _decode_raw(raw_bytes)
        all_flags = [*decode_flags, *source_flags]
        if content_type == "text/plain":
            body_text = _collapse_ws(document)
            return _finalize_extracted_body(
                body_text,
                decoder,
                "raw_text",
                all_flags,
                source_issue_type=source_issue_type,
                source_issue_reason=source_issue_reason,
            )
        if normalized_source == "tuoitre_congnghe":
            return _extract_tuoitre_for_inventory(
                document, decoder, decode_flags, parser_version=tuoitre_parser_version
            )
        if normalized_source == "vnexpress_sohoa":
            return _extract_vnexpress_for_inventory(document, decoder, decode_flags)
        return _extract_generic_html(
            document,
            decoder,
            all_flags,
            selector_prefix="generic_fallback:",
            source_issue_type=source_issue_type,
            source_issue_reason=source_issue_reason,
        )
    except Exception as exc:  # noqa: BLE001 - content remains in the raw inventory even if parser fails
        return {
            "extraction_status": "PARSER_ERROR",
            "body_text": None,
            "decoder": None,
            "selector": None,
            "quality_flags": sorted(set(["PARSER_ERROR", type(exc).__name__, *source_flags])),
            "component_issue_reason": None,
            "source_issue_type": source_issue_type,
            "source_issue_reason": source_issue_reason,
        }


def _evidence_files(repo_root: Path) -> list[Path]:
    paths: set[Path] = set()
    for relative in EVIDENCE_ROOTS:
        root = repo_root / relative
        if root.is_dir():
            paths.update(path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in {".json", ".jsonl"})
    return sorted(paths, key=lambda path: repo_relative(path, repo_root))


def _iter_json_records(payload: Any, locator: str = "$") -> Iterable[tuple[dict[str, Any], str]]:
    if isinstance(payload, dict):
        yield payload, locator
        for key, value in payload.items():
            yield from _iter_json_records(value, f"{locator}.{key}")
    elif isinstance(payload, list):
        for index, value in enumerate(payload):
            yield from _iter_json_records(value, f"{locator}[{index}]")


def _matched_hashes(record: dict[str, Any], raw_hashes: set[str]) -> set[str]:
    matches = set()
    for key, value in record.items():
        if key.lower() in HASH_FIELDS and isinstance(value, str) and value.lower() in raw_hashes:
            matches.add(value.lower())
    return matches


def _first_string(record: Mapping[str, Any], *names: str) -> tuple[str | None, str | None]:
    for name in names:
        value = record.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip(), name
    return None, None


NON_FETCH_RECORD_TYPES = {
    "attempt_started",
    "audit",
    "candidate",
    "discovery",
    "discovery_candidate",
    "discovery_log",
    "hash_inventory",
    "hash_manifest",
    "inventory",
    "manifest",
    "metadata",
    "migration",
    "migration_transfer",
    "raw_hash_audit",
    "raw_inventory",
    "summary",
    "transfer",
    "transfer_report",
}
FETCH_RECORD_TYPES = {
    "acquisition",
    "acquisition_event",
    "archive_fetch",
    "attempt_outcome",
    "fetch",
    "fetch_event",
    "http_fetch",
    "retrieval",
    "retrieval_event",
}
NON_FETCH_STATUSES = {
    "cataloged",
    "discovered",
    "indexed",
    "inventoried",
    "manifest_recorded",
    "migrated",
    "transferred",
}
ACQUISITION_STATUSES = {
    "blocked",
    "error",
    "failed",
    "failure",
    "http_error",
    "soft_404",
    "success",
    "timeout",
}
ACQUISITION_PROVENANCE_STATUSES = {"complete", "error", "failed", "soft_404"}


def _non_fetch_category_from_tag(tag: str) -> str:
    if tag == "attempt_started":
        return "WAL_ATTEMPT_STARTED"
    if "discovery" in tag or "candidate" in tag:
        return "DISCOVERY_METADATA"
    if "migration" in tag or "transfer" in tag:
        return "MIGRATION_OR_TRANSFER_REPORT"
    if "inventory" in tag or "manifest" in tag or "hash" in tag:
        return "INVENTORY_OR_HASH_MANIFEST"
    return "NON_FETCH_METADATA"


def _is_known_acquisition_filename(filename: str) -> bool:
    return filename in {
        "acquisition.json",
        "acquisition.jsonl",
        "acquisition_attempts_wal.jsonl",
        "acquisition_log.jsonl",
        "raw_acquisition_log.jsonl",
    } or (
        filename.startswith(("acquisition", "raw_acquisition"))
        and filename.endswith((".json", ".jsonl"))
    )


def _artifact_contract_role(relative_path: str, payload: Any) -> tuple[str | None, str | None]:
    filename = Path(relative_path).name.lower()
    rel_lower = relative_path.lower()

    if (
        filename in {"discovery_log.jsonl", "discovery_log.json", "discovered_urls.json", "discovered_urls.jsonl", "archive_candidates.json", "archive_candidates.jsonl"}
        or (rel_lower.startswith("data/stage_4_3_runs/") and not _is_known_acquisition_filename(filename))
    ):
        return "NON_FETCH_ARTIFACT", "DISCOVERY_METADATA"

    is_manifest_payload = isinstance(payload, dict) and (
        str(payload.get("manifest_version", "")).startswith("raw_hash_manifest")
        or ("entry_scope_rule" in payload and "raw_blob_scope" in payload)
    )
    if (
        filename in {"raw_hash_manifest.json", "raw_hash_audit.json", "raw_inventory.json"}
        or filename.startswith(("raw_hash_manifest_", "raw_hash_audit_"))
        or is_manifest_payload
    ):
        return "NON_FETCH_ARTIFACT", "INVENTORY_OR_HASH_MANIFEST"

    is_migration_payload = isinstance(payload, dict) and (
        "files_sample" in payload and not _is_known_acquisition_filename(filename)
    )
    if (
        filename in {
            "migration_transfer_report.json",
            "migration_transfer_report.jsonl",
            "stage_4_3_reconciliation.json",
            "stage_4_3_validation_report.json",
            "input_readiness_report.json",
            "attempt_reconciliation.json",
        }
        or filename.startswith(("migration_transfer", "transfer_report"))
        or is_migration_payload
    ):
        return "NON_FETCH_ARTIFACT", "MIGRATION_OR_TRANSFER_REPORT"

    if _is_known_acquisition_filename(filename):
        return "ACQUISITION_ARTIFACT", "ACQUISITION_ARTIFACT"

    return None, None


def _classify_evidence_record(
    relative_path: str,
    locator: str,
    record: Mapping[str, Any],
    payload: Any = None,
) -> tuple[bool, str, str, str]:
    """Classify a hash-matched record into FETCH_EVENT, CONFIRMED_NON_FETCH, UNVERIFIED_INSUFFICIENT_BASIS, or CONFLICTING_EVIDENCE."""
    artifact_role, artifact_category = _artifact_contract_role(relative_path, payload)

    non_fetch_tags: list[str] = []
    fetch_tags: list[str] = []
    for key in ("event_type", "record_type", "entry_type", "kind", "artifact_type", "log_type"):
        raw_tag = record.get(key)
        if isinstance(raw_tag, str) and raw_tag.strip():
            tag = raw_tag.strip().lower()
            if tag in NON_FETCH_RECORD_TYPES:
                non_fetch_tags.append(tag)
            elif tag in FETCH_RECORD_TYPES:
                fetch_tags.append(tag)

    status_val, _ = _first_string(record, "status")
    prov_val, _ = _first_string(record, "provenance_status")
    status_lower = status_val.lower() if status_val else None
    prov_lower = prov_val.lower() if prov_val else None

    is_non_fetch_status = (status_lower in NON_FETCH_STATUSES) or (prov_lower in NON_FETCH_STATUSES)
    is_acq_status = status_lower in ACQUISITION_STATUSES
    is_acq_prov_status = prov_lower in ACQUISITION_PROVENANCE_STATUSES

    has_strong_acq_id = _first_string(record, "acquisition_event_id", "retrieval_id")[0] is not None
    has_wal_or_req_id = _first_string(record, "attempt_id", "request_id")[0] is not None
    has_generic_event_id = _first_string(record, "event_id")[0] is not None
    has_source_id = _first_string(record, "source_id")[0] is not None
    has_final_url = _first_string(record, "final_url")[0] is not None
    has_any_url = has_final_url or _first_string(record, "requested_url", "url", "archive_uri")[0] is not None
    has_retrieved_at = _first_string(record, "retrieved_at_real")[0] is not None
    has_http_or_err = (record.get("http_status") is not None) or (
        _first_string(record, "error", "failure_reason")[0] is not None
    )

    non_fetch_time_field = next(
        (
            field
            for field in (
                "discovered_at_real",
                "migrated_at_real",
                "transferred_at_real",
                "inventoried_at_real",
                "ingested_at_real",
            )
            if _first_string(record, field)[0] is not None
        ),
        None,
    )

    has_fetch_contract = any(
        [
            bool(fetch_tags)
            and (has_strong_acq_id or has_wal_or_req_id or has_source_id or has_any_url or has_retrieved_at or is_acq_status or has_http_or_err),
            has_strong_acq_id
            and (has_source_id or has_any_url or has_retrieved_at or is_acq_status or is_acq_prov_status or has_http_or_err),
            is_acq_prov_status and (has_strong_acq_id or has_wal_or_req_id or has_source_id or has_any_url or has_retrieved_at),
            has_retrieved_at and (has_source_id or has_any_url or is_acq_status or has_http_or_err or has_wal_or_req_id or has_generic_event_id),
            (is_acq_status or has_http_or_err) and has_source_id and has_any_url,
            artifact_role == "ACQUISITION_ARTIFACT" and has_source_id and has_any_url and (has_wal_or_req_id or has_generic_event_id),
        ]
    )
    has_explicit_non_fetch_type = bool(non_fetch_tags) or is_non_fetch_status
    has_non_fetch_time_only = (non_fetch_time_field is not None) and not has_fetch_contract
    is_wal_start_only = non_fetch_tags == ["attempt_started"] and not is_non_fetch_status

    if has_explicit_non_fetch_type and has_fetch_contract:
        return (
            False,
            "CONFLICTING_EVIDENCE",
            "CONFLICTING_EVIDENCE_MARKERS",
            f"Conflicting fetch and non-fetch markers in record at {relative_path} ({locator})",
        )

    if artifact_role == "NON_FETCH_ARTIFACT" and has_fetch_contract:
        return (
            False,
            "CONFLICTING_EVIDENCE",
            "ARTIFACT_RECORD_CONFLICT",
            f"Fetch-contract record found inside non-fetch artifact {relative_path} ({locator})",
        )

    if artifact_role == "ACQUISITION_ARTIFACT" and has_explicit_non_fetch_type and not is_wal_start_only:
        return (
            False,
            "CONFLICTING_EVIDENCE",
            "ARTIFACT_RECORD_CONFLICT",
            f"Non-fetch metadata markers found inside acquisition artifact {relative_path} ({locator})",
        )

    if has_fetch_contract:
        return True, "FETCH_EVENT", "FETCH_EVENT", "acquisition/fetch event"

    if has_explicit_non_fetch_type or has_non_fetch_time_only:
        tag = non_fetch_tags[0] if non_fetch_tags else (status_lower or prov_lower or non_fetch_time_field or "metadata")
        if non_fetch_time_field == "discovered_at_real":
            category = "DISCOVERY_METADATA"
        elif non_fetch_time_field in {"migrated_at_real", "transferred_at_real"}:
            category = "MIGRATION_OR_TRANSFER_REPORT"
        elif non_fetch_time_field == "inventoried_at_real":
            category = "INVENTORY_OR_HASH_MANIFEST"
        else:
            category = _non_fetch_category_from_tag(tag)
        return (
            False,
            "CONFIRMED_NON_FETCH",
            category,
            f"Confirmed non-fetch metadata ({category}) at {relative_path} ({locator})",
        )

    if artifact_role == "NON_FETCH_ARTIFACT" and artifact_category is not None:
        return (
            False,
            "CONFIRMED_NON_FETCH",
            artifact_category,
            f"Confirmed non-fetch artifact {relative_path} ({locator}) excluded from retrievals",
        )

    return (
        False,
        "UNVERIFIED_INSUFFICIENT_BASIS",
        "INSUFFICIENT_FETCH_EVIDENCE",
        f"Unverified hash-matched record lacking fetch contract or correlated acquisition evidence at {relative_path} ({locator})",
    )


def is_vnexpress_soft404_destination(record: Mapping[str, Any]) -> bool:
    """Detect HTTP(S) soft-404 destinations at exact vnexpress.net/404.html from actual final_url only."""
    final_url = record.get("final_url")
    if not isinstance(final_url, str) or not final_url.strip():
        return False
    try:
        parsed = urllib.parse.urlsplit(final_url.strip())
    except ValueError:
        return False
    return (
        parsed.scheme.lower() in {"http", "https"}
        and (parsed.hostname or "").lower() == "vnexpress.net"
        and parsed.path == "/404.html"
    )


def outcome_block(record: Mapping[str, Any], reclassified: set[str], *, missing_review: bool) -> str | None:
    if record.get("acquisition_event_id") in reclassified:
        return "SOFT404_CANONICAL_V2"
    if is_vnexpress_soft404_destination(record):
        return SOFT404_DESTINATION_VNEXPRESS_REASON
    if record.get("version_eligible") is False:
        return "FAILURE_OR_CONFLICT"
    historical = record.get("provenance_status")
    status = record.get("status")
    http = record.get("http_status")
    if historical not in (None, "complete") or status not in (None, "SUCCESS"):
        return "FAILURE_OR_CONFLICT"
    if record.get("error") or record.get("failure_reason") or (
        http is not None and (type(http) is not int or not 200 <= http < 300)
    ):
        return "FAILURE_OR_CONFLICT"
    if missing_review or (historical != "complete" and status != "SUCCESS"):
        return "MISSING_OUTCOME_EVIDENCE"
    return None


def evaluate_wayback_memento_capture(
    record: Mapping[str, Any],
    *,
    evidence_path: str,
    evidence_locator: str,
    reclassified: set[str],
    missing_review: bool,
) -> tuple[str | None, dict[str, Any] | None]:
    """Promote Wayback Memento capture only when contract, outcome, normalized URL, and Memento/replay time agree."""
    if record.get("archive_datetime") is not None:
        return None, None
    mode, _ = _first_string(record, "acquisition_mode")
    if mode != "historical_wayback_article":
        return None, None

    meta_base: dict[str, Any] = {
        "adapter_version": WAYBACK_CAPTURE_ADAPTER_VERSION,
        "evidence_path": evidence_path,
        "evidence_locator": evidence_locator,
        "evidence_record_sha256": sha256_json(dict(record)),
    }

    block = outcome_block(record, reclassified, missing_review=missing_review)
    if block is not None:
        return None, {**meta_base, "status": "BLOCKED_OUTCOME", "basis": block}

    final_url, _ = _first_string(record, "final_url")
    replay = _extract_wayback_replay(final_url)
    if replay is None:
        return None, {**meta_base, "status": "REJECTED", "basis": "INVALID_OR_MISSING_REPLAY_FINAL_URL"}
    replay_dt, norm_replay_orig = replay

    target_url, _ = _first_string(record, "url")
    norm_target = _normalize_wayback_original_url(target_url) if target_url else None
    if norm_target is None or norm_target != norm_replay_orig:
        return None, {**meta_base, "status": "REJECTED", "basis": "ORIGINAL_URL_MISMATCH"}

    archived_orig, _ = _first_string(record, "archived_original_url")
    if archived_orig is not None:
        norm_archived = _normalize_wayback_original_url(archived_orig)
        if norm_archived is None or norm_archived != norm_replay_orig:
            return None, {**meta_base, "status": "REJECTED", "basis": "ARCHIVED_ORIGINAL_URL_MISMATCH"}

    if record.get("archive_original_matches_url") is False:
        return None, {**meta_base, "status": "REJECTED", "basis": "ARCHIVE_ORIGINAL_FLAG_FALSE"}

    memento_dt = _extract_memento_header_utc(record)
    if memento_dt is None:
        return None, {**meta_base, "status": "REJECTED", "basis": "MISSING_OR_INVALID_MEMENTO_HEADER"}
    if memento_dt != replay_dt:
        return None, {**meta_base, "status": "REJECTED", "basis": "MEMENTO_REPLAY_TIMESTAMP_MISMATCH"}

    legacy_raw = record.get("archive_or_revision_datetime")
    if legacy_raw is not None:
        if not isinstance(legacy_raw, str) or not legacy_raw.strip():
            return None, {**meta_base, "status": "REJECTED", "basis": "INVALID_LEGACY_ARCHIVE_OR_REVISION"}
        try:
            legacy_dt = _parse_aware_utc(legacy_raw)
        except (ContractError, ValueError):
            return None, {**meta_base, "status": "REJECTED", "basis": "INVALID_LEGACY_ARCHIVE_OR_REVISION"}
        if legacy_dt != memento_dt:
            return None, {**meta_base, "status": "REJECTED", "basis": "LEGACY_TIMESTAMP_CONTRADICTION"}

    promoted = memento_dt.isoformat()
    return promoted, {
        **meta_base,
        "status": "PROMOTED",
        "basis": "WAYBACK_MEMENTO_HEADER_AND_REPLAY_URL_MATCH",
        "memento_datetime_utc": promoted,
        "replay_url_timestamp_utc": replay_dt.isoformat(),
        "normalized_target_url": norm_target,
        "normalized_replay_original_url": norm_replay_orig,
    }


def _recovery_row(
    raw_blob_sha256: str,
    record: dict[str, Any],
    evidence_path: str,
    evidence_locator: str,
    evidence_file_sha256: str,
    reclassified: set[str],
    missing_review: bool,
    *,
    capture_adapter_out: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    source_id, _ = _first_string(record, "source_id")
    requested_url, _ = _first_string(record, "requested_url", "url", "archive_uri")
    final_url, _ = _first_string(record, "final_url")
    raw_retrieved = record.get("retrieved_at_real")
    retrieved_at_real = raw_retrieved if isinstance(raw_retrieved, str) and raw_retrieved != "" else None
    archive_datetime = _normalize_capture_datetime(
        record, evidence_path=evidence_path, evidence_locator=evidence_locator
    )
    adapter_meta: dict[str, Any] | None = None
    if archive_datetime is None:
        archive_datetime, adapter_meta = evaluate_wayback_memento_capture(
            record,
            evidence_path=evidence_path,
            evidence_locator=evidence_locator,
            reclassified=reclassified,
            missing_review=missing_review,
        )
    if retrieved_at_real is not None:
        recorded_event_at, recorded_event_time_field = retrieved_at_real, "retrieved_at_real"
    else:
        recorded_event_at, recorded_event_time_field = _first_string(
            record, "ingested_at_real", "discovered_at_real", "event_at_real"
        )
    evidence_record_sha256 = sha256_json(record)
    record_identifier, _ = _first_string(record, "retrieval_id", "event_id", "request_id", "acquisition_event_id")
    retrieval_id = stable_id(
        "retrieval",
        {
            "raw_blob_sha256": raw_blob_sha256,
            "evidence_path": evidence_path,
            "evidence_locator": evidence_locator,
            "record_identifier": record_identifier,
            "record_sha256": evidence_record_sha256,
        },
    )
    if capture_adapter_out is not None and adapter_meta is not None:
        capture_adapter_out["meta"] = adapter_meta
    strict = False
    provenance_status = "HASH_MATCHED_EVIDENCE_METADATA_PARTIAL"

    if source_id and final_url and retrieved_at_real:
        if is_strict_naive_iso(retrieved_at_real):
            provenance_status = "INVALID_ACQUISITION_TIME_MISSING_TZ"
        else:
            try:
                parse_strict_aware_iso(retrieved_at_real)
                block = outcome_block(record, reclassified, missing_review=missing_review)
                strict = block is None
                provenance_status = f"{ELIGIBILITY_RULE}:{block}" if block else "VERIFIED_ACQUISITION_EVIDENCE"
            except ValueError:
                provenance_status = "INVALID_ACQUISITION_TIME_FORMAT"
    elif source_id and (requested_url or final_url):
        provenance_status = "PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN"

    return make_row(
        "retrievals",
        retrieval_id=retrieval_id,
        raw_blob_sha256=raw_blob_sha256,
        source_id=source_id,
        requested_url=requested_url,
        final_url=final_url,
        retrieved_at_real=retrieved_at_real,
        archive_datetime=archive_datetime,
        recorded_event_at=recorded_event_at,
        recorded_event_time_field=recorded_event_time_field,
        provenance_status=provenance_status,
        strict_source_input_eligible=strict,
        evidence_path=evidence_path,
        evidence_locator=evidence_locator,
        evidence_file_sha256=evidence_file_sha256,
        evidence_record_sha256=evidence_record_sha256,
    )


_EVENT_ID_NAMESPACE_MAP = {
    "attempt_id": "attempt",
    "acquisition_event_id": "acquisition_event",
    "retrieval_id": "retrieval",
    "request_id": "request",
    "event_id": "event",
}


def _extract_event_identity(
    relative_path: str,
    record: Mapping[str, Any],
) -> tuple[tuple[str, str, str] | None, str]:
    """Return a versioned run-scoped producer identity key or an explicit reason if unmergable."""
    run_scope, _ = _first_string(record, "run_id")
    if run_scope is None:
        parts = PurePosixPath(relative_path).parts
        if len(parts) >= 4 and parts[0] == "data" and parts[1] == "stage_4_4_runs" and parts[2]:
            run_scope = f"stage_4_4_runs/{parts[2]}"
    event_identifier, id_field = _first_string(
        record, "attempt_id", "acquisition_event_id", "retrieval_id", "request_id", "event_id"
    )
    if run_scope is None and event_identifier is None:
        return None, "Record lacks both run_id scope and producer event identifier; kept separate."
    if run_scope is None:
        return (
            None,
            f"Record has {id_field}={event_identifier!r} without run_id scope; kept separate instead of guessing cross-log identity.",
        )
    if event_identifier is None:
        return None, f"Record has run_scope={run_scope!r} without producer event identifier; kept separate."
    return (run_scope, _EVENT_ID_NAMESPACE_MAP[id_field], event_identifier), "run_scoped_producer_identity"


def _utc_comparable_timestamp(raw_value: str | None) -> tuple[str, str | None]:
    if raw_value is None:
        return ("NONE", None)
    try:
        return ("UTC", _parse_aware_utc(raw_value).isoformat())
    except (ContractError, ValueError):
        return ("RAW_INVALID", raw_value)


def _candidate_consistency_fields(row: Mapping[str, Any], record: Mapping[str, Any]) -> dict[str, Any]:
    err_val, _ = _first_string(record, "error")
    fail_val, _ = _first_string(record, "failure_reason")
    return {
        "raw_blob_sha256": row.get("raw_blob_sha256"),
        "source_id": row.get("source_id"),
        "requested_url": row.get("requested_url"),
        "final_url": row.get("final_url"),
        "retrieved_at_utc": _utc_comparable_timestamp(row.get("retrieved_at_real")),
        "archive_utc": _utc_comparable_timestamp(row.get("archive_datetime")),
        "outcome": (
            row.get("strict_source_input_eligible"),
            row.get("provenance_status"),
            record.get("http_status"),
            err_val,
            fail_val,
        ),
    }


def _reconcile_event_candidates(
    candidates: list[dict[str, Any]],
    *,
    unclassified_archive_records: list[dict[str, Any]] | None,
    event_merge_records: list[dict[str, Any]] | None,
    capture_adapter_records: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Conditionally merge run-scoped producer records, fail-closing conflicts and preserving all locators."""
    by_identity: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    recoveries: list[dict[str, Any]] = []

    for candidate in candidates:
        identity_key = candidate["identity_key"]
        if identity_key is None:
            row = candidate["row"]
            recoveries.append(row)
            if capture_adapter_records is not None and candidate.get("adapter_meta") is not None:
                capture_adapter_records[row["retrieval_id"]] = candidate["adapter_meta"]
            if unclassified_archive_records is not None and candidate["has_unclassified_archive"]:
                unclassified_archive_records.append(
                    {
                        "retrieval_id": row["retrieval_id"],
                        "raw_blob_sha256": row["raw_blob_sha256"],
                        "evidence_path": row["evidence_path"],
                        "evidence_locator": row["evidence_locator"],
                    }
                )
            if event_merge_records is not None:
                event_merge_records.append(
                    {
                        "kind": "INSUFFICIENT_IDENTITY",
                        "retrieval_id": row["retrieval_id"],
                        "raw_blob_sha256": row["raw_blob_sha256"],
                        "evidence_path": row["evidence_path"],
                        "evidence_locator": row["evidence_locator"],
                        "evidence_file_sha256": row["evidence_file_sha256"],
                        "evidence_record_sha256": row["evidence_record_sha256"],
                        "reason": candidate["identity_reason"],
                    }
                )
        else:
            by_identity[identity_key].append(candidate)

    for identity_key, group in sorted(by_identity.items()):
        run_scope, id_namespace, event_identifier = identity_key
        event_key_str = canonical_json(
            {
                "rule_version": RETRIEVAL_IDENTITY_RULE_VERSION,
                "run_scope": run_scope,
                "id_namespace": id_namespace,
                "event_identifier": event_identifier,
            }
        )
        ordered = sorted(
            group,
            key=lambda item: (
                item["row"]["evidence_path"],
                item["row"]["evidence_locator"],
                item["row"]["evidence_record_sha256"],
            ),
        )
        signatures = [_candidate_consistency_fields(item["row"], item["record"]) for item in ordered]
        conflicting_fields = [
            field
            for field in signatures[0]
            if len({repr(sig[field]) for sig in signatures}) > 1
        ]
        if conflicting_fields:
            blocked_rows: list[dict[str, Any]] = []
            for item in ordered:
                blocked = {
                    **item["row"],
                    "strict_source_input_eligible": False,
                    "provenance_status": f"{ELIGIBILITY_RULE}:CONFLICTING_EVENT_EVIDENCE",
                }
                recoveries.append(blocked)
                blocked_rows.append(blocked)
                if unclassified_archive_records is not None and item["has_unclassified_archive"]:
                    unclassified_archive_records.append(
                        {
                            "retrieval_id": blocked["retrieval_id"],
                            "raw_blob_sha256": blocked["raw_blob_sha256"],
                            "evidence_path": blocked["evidence_path"],
                            "evidence_locator": blocked["evidence_locator"],
                        }
                    )
            if event_merge_records is not None:
                event_merge_records.append(
                    {
                        "kind": "CONFLICTING_EVENT",
                        "event_identity_key": event_key_str,
                        "run_scope": run_scope,
                        "id_namespace": id_namespace,
                        "event_identifier": event_identifier,
                        "conflicting_fields": conflicting_fields,
                        "records": [
                            {
                                "retrieval_id": row["retrieval_id"],
                                "raw_blob_sha256": row["raw_blob_sha256"],
                                "evidence_path": row["evidence_path"],
                                "evidence_locator": row["evidence_locator"],
                                "evidence_file_sha256": row["evidence_file_sha256"],
                                "evidence_record_sha256": row["evidence_record_sha256"],
                            }
                            for row in blocked_rows
                        ],
                    }
                )
            continue

        merged_rid = stable_id(
            "retrieval",
            {
                "rule_version": RETRIEVAL_IDENTITY_RULE_VERSION,
                "run_scope": run_scope,
                "id_namespace": id_namespace,
                "event_identifier": event_identifier,
            },
        )
        representative = {**ordered[0]["row"], "retrieval_id": merged_rid}
        recoveries.append(representative)
        if capture_adapter_records is not None and ordered[0].get("adapter_meta") is not None:
            capture_adapter_records[merged_rid] = ordered[0]["adapter_meta"]
        if unclassified_archive_records is not None and any(item["has_unclassified_archive"] for item in ordered):
            unclassified_archive_records.append(
                {
                    "retrieval_id": merged_rid,
                    "raw_blob_sha256": representative["raw_blob_sha256"],
                    "evidence_path": representative["evidence_path"],
                    "evidence_locator": representative["evidence_locator"],
                }
            )
        if event_merge_records is not None and len(ordered) > 1:
            event_merge_records.append(
                {
                    "kind": "MERGED_EVIDENCE_REFS",
                    "retrieval_id": merged_rid,
                    "raw_blob_sha256": representative["raw_blob_sha256"],
                    "event_identity_key": event_key_str,
                    "run_scope": run_scope,
                    "id_namespace": id_namespace,
                    "event_identifier": event_identifier,
                    "refs": [
                        {
                            "role": "PRIMARY" if idx == 0 else "CORROBORATING",
                            "evidence_path": item["row"]["evidence_path"],
                            "evidence_locator": item["row"]["evidence_locator"],
                            "evidence_file_sha256": item["row"]["evidence_file_sha256"],
                            "evidence_record_sha256": item["row"]["evidence_record_sha256"],
                        }
                        for idx, item in enumerate(ordered)
                    ],
                }
            )
    return recoveries


def scan_acquisition_evidence(
    repo_root: Path,
    raw_hashes: set[str],
    *,
    unclassified_archive_records: list[dict[str, Any]] | None = None,
    non_fetch_metadata_records: list[dict[str, Any]] | None = None,
    event_merge_records: list[dict[str, Any]] | None = None,
    capture_adapter_records: dict[str, dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Recover only direct hash-linked evidence; mtime and page metadata are never consulted."""

    candidates: list[dict[str, Any]] = []
    scan_errors: list[str] = []
    review = repo_root / CANONICAL_REVIEW
    reviewed = review.is_file()
    reclassified = set(pq.read_table(review, columns=["acquisition_event_id"]).column(0).to_pylist()) if reviewed else set()
    historical_review_verified = reviewed and sha256_file(review) == V31_REVIEW_SHA256

    def _collect(
        raw_hash: str,
        record: dict[str, Any],
        relative: str,
        locator: str,
        evidence_sha256: str,
        missing_review: bool,
        *,
        payload: Any = None,
    ) -> None:
        is_fetch, outcome, metadata_category, metadata_reason = _classify_evidence_record(
            relative, locator, record, payload=payload
        )
        if not is_fetch:
            if non_fetch_metadata_records is not None:
                non_fetch_metadata_records.append(
                    {
                        "raw_blob_sha256": raw_hash,
                        "classification_outcome": outcome,
                        "metadata_category": metadata_category,
                        "reason": metadata_reason,
                        "evidence_path": relative,
                        "evidence_locator": locator,
                        "evidence_file_sha256": evidence_sha256,
                        "evidence_record_sha256": sha256_json(record),
                    }
                )
            return
        adapter_box: dict[str, dict[str, Any]] = {}
        row = _recovery_row(
            raw_hash,
            record,
            relative,
            locator,
            evidence_sha256,
            reclassified,
            missing_review,
            capture_adapter_out=adapter_box,
        )
        identity_key, identity_reason = _extract_event_identity(relative, record)
        candidates.append(
            {
                "row": row,
                "record": record,
                "identity_key": identity_key,
                "identity_reason": identity_reason,
                "has_unclassified_archive": _has_unclassified_archive_or_revision(
                    record, resolved_archive_datetime=row["archive_datetime"]
                ),
                "adapter_meta": adapter_box.get("meta"),
            }
        )

    for path in _evidence_files(repo_root):
        relative = repo_relative(path, repo_root)
        batch = relative.startswith("data/stage_4_4_runs/stage4_4_prod_batch_")
        missing_review = batch and not historical_review_verified
        try:
            evidence_sha256 = sha256_file(path)
            if path.suffix.lower() == ".jsonl":
                with path.open("r", encoding="utf-8") as handle:
                    for line_number, line in enumerate(handle, start=1):
                        if not line.strip():
                            continue
                        try:
                            record = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if not isinstance(record, dict):
                            continue
                        for raw_hash in sorted(_matched_hashes(record, raw_hashes)):
                            _collect(raw_hash, record, relative, f"line:{line_number}", evidence_sha256, missing_review)
            else:
                payload = json.loads(path.read_text(encoding="utf-8"))
                for record, locator in _iter_json_records(payload):
                    for raw_hash in sorted(_matched_hashes(record, raw_hashes)):
                        _collect(
                            raw_hash,
                            record,
                            relative,
                            locator,
                            evidence_sha256,
                            missing_review,
                            payload=payload,
                        )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            scan_errors.append(f"{relative}: {type(exc).__name__}: {exc}")
    recoveries = _reconcile_event_candidates(
        candidates,
        unclassified_archive_records=unclassified_archive_records,
        event_merge_records=event_merge_records,
        capture_adapter_records=capture_adapter_records,
    )
    recoveries.sort(key=lambda row: (row["raw_blob_sha256"], row["evidence_path"], row["evidence_locator"], row["retrieval_id"]))
    return recoveries, scan_errors


def _artifact_semantic_hash(run_dir: Path, stem: str) -> str | None:
    manifest_path = run_dir / "tables" / f"{stem}.parquet.manifest.json"
    return read_json(manifest_path).get("semantic_sha256") if manifest_path.is_file() else None


def _stage_4_3_summary(run_dir: Path) -> dict[str, Any]:
    report_path = run_dir / "reports" / "stage_4_3_reconciliation.json"
    if not report_path.is_file():
        return {"status": "NOT_RUN", "counts": {}}
    return read_json(report_path)


def run_inventory(
    repo_root: Path,
    run_id: str,
    *,
    verify_inputs: bool,
    tuoitre_parser_version: str = TUOITRE_PARSER_VERSION,
) -> dict[str, Any]:
    if tuoitre_parser_version not in {TUOITRE_PARSER_VERSION, TUOITRE_PARSER_V3_VERSION}:
        raise ValueError(f"Unsupported Tuoi Tre parser version: {tuoitre_parser_version}")
    active_parser_version = (
        PARSER_VERSION
        if tuoitre_parser_version == TUOITRE_PARSER_VERSION
        else f"{PARSER_VERSION}+{tuoitre_parser_version}"
    )
    """Create a fresh immutable Ticket A inventory without changing raw or upstream artifacts."""

    load_run_manifest(repo_root, run_id)
    run_dir = get_run_dir(repo_root, run_id)
    if verify_inputs:
        reconcile_stage_4_3(repo_root, run_id)
    stage_4_3 = _stage_4_3_summary(run_dir)
    raw_scope = repo_root / RAW_SCOPE_RELATIVE
    raw_files = _sorted_files(raw_scope)
    raw_infos: list[dict[str, Any]] = []
    for path in raw_files:
        relative = repo_relative(path, repo_root)
        raw_kind = "RAW_BLOB" if path.is_relative_to(repo_root / BLOB_SCOPE_RELATIVE) else "RAW_AUXILIARY"
        filename_sha256, filename_status = _filename_hash(path)
        try:
            current_hash = sha256_file(path)
            if filename_sha256:
                filename_status = "MATCH" if filename_sha256 == current_hash else "MISMATCH"
            content_type, content_type_basis = _sniff_content_type(path)
            read_status = "OK"
            read_error = None
        except OSError as exc:
            current_hash = None
            content_type = None
            content_type_basis = None
            read_status = "READ_ERROR"
            read_error = f"{type(exc).__name__}: {exc}"
        raw_candidate_id = stable_id("raw", {"relative_path": relative})
        raw_infos.append(
            {
                "path": path,
                "relative_path": relative,
                "raw_kind": raw_kind,
                "raw_candidate_id": raw_candidate_id,
                "raw_blob_sha256": current_hash,
                "filename_sha256": filename_sha256,
                "filename_hash_status": filename_status,
                "bytes": path.stat().st_size if read_status == "OK" else None,
                "content_type_detected": content_type,
                "content_type_basis": content_type_basis,
                "read_status": read_status,
                "read_error": read_error,
            }
        )
    raw_hashes = {info["raw_blob_sha256"] for info in raw_infos if info["raw_blob_sha256"]}
    unclassified_archive_records: list[dict[str, Any]] = []
    non_fetch_metadata_records: list[dict[str, Any]] = []
    event_merge_records: list[dict[str, Any]] = []
    capture_adapter_records: dict[str, dict[str, Any]] = {}
    recovery_rows, recovery_scan_errors = scan_acquisition_evidence(
        repo_root,
        raw_hashes,
        unclassified_archive_records=unclassified_archive_records,
        non_fetch_metadata_records=non_fetch_metadata_records,
        event_merge_records=event_merge_records,
        capture_adapter_records=capture_adapter_records,
    )
    unclassified_archive_ids = {item["retrieval_id"] for item in unclassified_archive_records}
    recoveries_by_hash: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in recovery_rows:
        recoveries_by_hash[row["raw_blob_sha256"]].append(row)

    raw_inventory_rows: list[dict[str, Any]] = []
    hash_audit_rows: list[dict[str, Any]] = []
    source_version_rows: list[dict[str, Any]] = []
    provenance_rows: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []
    for info in raw_infos:
        raw_hash = info["raw_blob_sha256"]
        recoveries = recoveries_by_hash.get(raw_hash, []) if raw_hash else []
        strict_from_evidence = any(row["strict_source_input_eligible"] for row in recoveries)
        historical_hash_status = "VERIFIED_AGAINST_ACQUISITION_EVIDENCE" if recoveries else "NO_HISTORICAL_HASH_EVIDENCE"
        if info["read_status"] != "OK":
            source_status = "ERROR_UNREADABLE_RAW"
            strict = False
            unknown_reason = "Byte read failed; hash and provenance cannot be verified"
        elif strict_from_evidence and info["filename_hash_status"] == "MATCH":
            source_status = "VERIFIED_ACQUISITION_EVIDENCE"
            strict = True
            unknown_reason = None
        elif recoveries:
            source_status = "PARTIAL_ACQUISITION_EVIDENCE"
            strict = False
            unknown_reason = "No eligible acquisition: " + ", ".join(sorted({r["provenance_status"] for r in recoveries}))
        else:
            source_status = "UNRESOLVED_NO_ACQUISITION_EVIDENCE"
            strict = False
            unknown_reason = "No direct hash-linked acquisition record was found in allowed evidence roots"
        raw_inventory_rows.append(
            make_row(
                "raw_inventory",
                inventory_row_id=stable_id("inventory", {"raw_candidate_id": info["raw_candidate_id"]}),
                raw_candidate_id=info["raw_candidate_id"],
                raw_kind=info["raw_kind"],
                relative_path=info["relative_path"],
                raw_blob_sha256=raw_hash,
                filename_sha256=info["filename_sha256"],
                filename_hash_status=info["filename_hash_status"],
                bytes=info["bytes"],
                content_type_detected=info["content_type_detected"],
                content_type_basis=info["content_type_basis"],
                read_status=info["read_status"],
                read_error=info["read_error"],
                hash_computed_now=info["read_status"] == "OK",
                historical_hash_evidence_status=historical_hash_status,
                historical_hash_evidence_count=len(recoveries),
                source_provenance_status=source_status,
                strict_input_eligible=strict,
                unknown_reason=unknown_reason,
            )
        )
        hash_audit_rows.append(
            make_row(
                "raw_hash_audit",
                hash_audit_id=stable_id("hashaudit", {"raw_candidate_id": info["raw_candidate_id"]}),
                raw_candidate_id=info["raw_candidate_id"],
                relative_path=info["relative_path"],
                bytes=info["bytes"],
                computed_sha256=raw_hash,
                hash_computed_now=info["read_status"] == "OK",
                filename_sha256=info["filename_sha256"],
                filename_hash_status=info["filename_hash_status"],
                historical_hash_evidence_status=historical_hash_status,
                historical_hash_evidence_count=len(recoveries),
                read_status=info["read_status"],
                read_error=info["read_error"],
            )
        )
        if raw_hash:
            provenance_rows.append(
                make_row(
                    "provenance_recovery_ledger",
                    ledger_id=stable_id("provenance", {"raw": raw_hash, "field": "raw_blob_sha256", "path": info["relative_path"]}),
                    raw_blob_sha256=raw_hash,
                    field_name="raw_blob_sha256",
                    recovered_value=raw_hash,
                    recovery_status="COMPUTED_NOW_NOT_HISTORICAL_PROOF",
                    reason="SHA-256 was recomputed from bytes present during Ticket A inventory",
                    evidence_path=info["relative_path"],
                    evidence_locator="bytes:0-end",
                    evidence_file_sha256=raw_hash,
                )
            )
        if not recoveries:
            missing_rows.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id("issue", {"raw_candidate_id": info["raw_candidate_id"], "kind": "acquisition_provenance"}),
                    issue_type="UNRESOLVED_ACQUISITION_PROVENANCE",
                    raw_candidate_id=info["raw_candidate_id"],
                    raw_blob_sha256=raw_hash,
                    severity="BLOCKER",
                    blocks_strict_input=True,
                    reason=unknown_reason,
                    recommended_next_action="Locate an immutable acquisition manifest/log with exact blob hash, source URL, and retrieved_at_real; do not infer from mtime or article metadata.",
                )
            )
        elif not strict:
            missing_rows.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id("issue", {"raw_candidate_id": info["raw_candidate_id"], "kind": "partial_acquisition_provenance"}),
                    issue_type="PARTIAL_ACQUISITION_PROVENANCE",
                    raw_candidate_id=info["raw_candidate_id"],
                    raw_blob_sha256=raw_hash,
                    severity="BLOCKER",
                    blocks_strict_input=True,
                    reason=unknown_reason,
                    recommended_next_action="Recover the missing acquisition fields from a trusted manifest or log; leave unknown until then.",
                )
            )
        for retrieval in recoveries:
            source_version_id = stable_id(
                "sourceversion", {"raw_blob_sha256": retrieval["raw_blob_sha256"], "retrieval_id": retrieval["retrieval_id"]}
            )
            source_version_rows.append(
                make_row(
                    "source_versions",
                    source_version_id=source_version_id,
                    raw_blob_sha256=retrieval["raw_blob_sha256"],
                    retrieval_id=retrieval["retrieval_id"],
                    source_id=retrieval["source_id"],
                    canonical_or_final_url=retrieval["final_url"] or retrieval["requested_url"],
                    retrieved_at_real=retrieval["retrieved_at_real"],
                    archive_datetime=retrieval["archive_datetime"],
                    source_version_status=retrieval["provenance_status"],
                    strict_source_input_eligible=retrieval["strict_source_input_eligible"],
                    evidence_path=retrieval["evidence_path"],
                    evidence_locator=retrieval["evidence_locator"],
                )
            )
            for field_name in ("source_id", "requested_url", "final_url", "retrieved_at_real", "archive_datetime"):
                value = retrieval[field_name]
                recovery_status = "RECOVERED" if value else "UNKNOWN"
                reason = retrieval["provenance_status"]
                if (
                    field_name == "final_url"
                    and retrieval["provenance_status"] == f"{ELIGIBILITY_RULE}:{SOFT404_DESTINATION_VNEXPRESS_REASON}"
                ):
                    reason = f"{reason} (rule={SOFT404_DESTINATION_RULE_VERSION})"
                adapter_meta = capture_adapter_records.get(retrieval["retrieval_id"])
                if field_name == "archive_datetime" and adapter_meta is not None:
                    recovery_status = "RECOVERED_BY_ADAPTER" if adapter_meta.get("status") == "PROMOTED" else "UNKNOWN"
                    reason = canonical_json({"retrieval_id": retrieval["retrieval_id"], **adapter_meta})
                elif field_name == "archive_datetime" and retrieval["retrieval_id"] in unclassified_archive_ids:
                    reason = (
                        f"{reason}: UNCLASSIFIED_ARCHIVE_OR_REVISION_DATETIME "
                        "(archive_or_revision_datetime lacks capture/revision basis)"
                    )
                provenance_rows.append(
                    make_row(
                        "provenance_recovery_ledger",
                        ledger_id=stable_id("provenance", {"retrieval": retrieval["retrieval_id"], "field": field_name}),
                        raw_blob_sha256=retrieval["raw_blob_sha256"],
                        field_name=field_name,
                        recovered_value=value,
                        recovery_status=recovery_status,
                        reason=reason,
                        evidence_path=retrieval["evidence_path"],
                        evidence_locator=retrieval["evidence_locator"],
                        evidence_file_sha256=retrieval["evidence_file_sha256"],
                    )
                )

    inventory_by_id = {row["raw_candidate_id"]: row for row in raw_inventory_rows}
    body_variant_rows_by_id: dict[str, dict[str, Any]] = {}
    memberships: list[dict[str, Any]] = []
    extraction_cache: dict[tuple[str, str, str], dict[str, Any]] = {}
    for info in raw_infos:
        inventory = inventory_by_id[info["raw_candidate_id"]]
        if info["raw_kind"] != "RAW_BLOB" or info["read_status"] != "OK":
            continue
        raw_hash = info["raw_blob_sha256"]
        if not inventory["strict_input_eligible"] and any(
            r["provenance_status"].startswith(ELIGIBILITY_RULE + ":") for r in recoveries_by_hash.get(raw_hash, [])
        ):
            continue
        blob_recoveries = recoveries_by_hash.get(raw_hash, [])
        strict_recoveries = [r for r in blob_recoveries if r.get("strict_source_input_eligible")]
        candidate_recoveries = strict_recoveries or blob_recoveries
        resolved_sources = sorted(
            {str(r.get("source_id") or "").strip() for r in candidate_recoveries if str(r.get("source_id") or "").strip()}
        )
        if len(resolved_sources) > 1:
            resolved_source_id = None
            conflicting_sources: tuple[str, ...] = tuple(resolved_sources)
            source_cache_key = "CONFLICT:" + "|".join(resolved_sources)
        elif len(resolved_sources) == 1:
            resolved_source_id = resolved_sources[0]
            conflicting_sources = ()
            source_cache_key = resolved_source_id
        else:
            resolved_source_id = None
            conflicting_sources = ()
            source_cache_key = "__UNKNOWN__"
        cache_key = (raw_hash, source_cache_key, tuoitre_parser_version)
        if cache_key not in extraction_cache:
            extraction_cache[cache_key] = extract_body_for_source(
                info["path"],
                info["content_type_detected"],
                source_id=resolved_source_id,
                conflicting_sources=conflicting_sources,
                tuoitre_parser_version=tuoitre_parser_version,
            )
        extraction = extraction_cache[cache_key]
        body_variant_id = None
        exact_cluster_id = None
        if extraction.get("source_issue_type") == "UNREGISTERED_PARSER_SOURCE":
            missing_rows.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id(
                        "issue",
                        {"raw_candidate_id": info["raw_candidate_id"], "kind": "unregistered_parser_source", "source_id": resolved_source_id},
                    ),
                    issue_type="UNREGISTERED_PARSER_SOURCE",
                    raw_candidate_id=info["raw_candidate_id"],
                    raw_blob_sha256=raw_hash,
                    severity="REVIEW",
                    blocks_strict_input=False,
                    reason=str(extraction.get("source_issue_reason") or "Unregistered parser source_id"),
                    recommended_next_action="Register a versioned source parser or verify generic extraction output.",
                )
            )
        if extraction["body_text"]:
            clean_text = normalize_clean_text(extraction["body_text"], IDENTITY_NORMALIZATION_VERSION)
            body_sha256 = sha256_text(clean_text)
            body_blob_path = run_dir / "body_blobs" / "sha256" / body_sha256[:2] / f"{body_sha256}.txt"
            write_text_cas(body_blob_path, clean_text, body_sha256)
            body_variant_id = stable_id(
                "bodyvariant",
                {
                    "body_text_sha256": body_sha256,
                    "parser_version": active_parser_version,
                    "parser_fingerprint": _package_parser_fingerprint(),
                    "normalization_version": IDENTITY_NORMALIZATION_VERSION,
                },
            )
            exact_cluster_id = stable_id("cluster", {"type": "EXACT_BODY_SHA256_V1", "body_text_sha256": body_sha256})
            body_variant_rows_by_id.setdefault(
                body_variant_id,
                make_row(
                    "body_variants",
                    body_variant_id=body_variant_id,
                    body_text_sha256=body_sha256,
                    body_blob_relative_path=body_blob_path.relative_to(run_dir).as_posix(),
                    parser_version=active_parser_version,
                    parser_fingerprint_sha256=_package_parser_fingerprint(),
                    decoder=extraction["decoder"],
                    selector=extraction["selector"],
                    text_char_count=len(clean_text),
                    extraction_status=extraction["extraction_status"],
                    quality_flags_json=canonical_json(extraction["quality_flags"]),
                    normalization_version=IDENTITY_NORMALIZATION_VERSION,
                ),
            )
            if extraction.get("component_issue_reason"):
                missing_rows.append(
                    make_row(
                        "missing_coverage_ledger",
                        issue_id=stable_id("issue", {"raw_candidate_id": info["raw_candidate_id"], "kind": "body_component_missing"}),
                        issue_type="BODY_COMPONENT_MISSING",
                        raw_candidate_id=info["raw_candidate_id"],
                        raw_blob_sha256=raw_hash,
                        severity="REVIEW",
                        blocks_strict_input=False,
                        reason=f"{extraction['component_issue_reason']} flags={canonical_json(extraction['quality_flags'])}",
                        recommended_next_action="Verify missing headline/sapo/body region before promoting to automatic relation extraction.",
                    )
                )
        else:
            not_ready_detail = extraction.get("source_issue_reason") or canonical_json(extraction["quality_flags"])
            missing_rows.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id("issue", {"raw_candidate_id": info["raw_candidate_id"], "kind": extraction["extraction_status"]}),
                    issue_type="BODY_EXTRACTION_NOT_READY",
                    raw_candidate_id=info["raw_candidate_id"],
                    raw_blob_sha256=raw_hash,
                    severity="REVIEW",
                    blocks_strict_input=False,
                    reason=f"{extraction['extraction_status']}: {not_ready_detail}",
                    recommended_next_action="Review parser evidence without treating this as a corpus filter decision.",
                )
            )
        memberships.append(
            make_row(
                "document_memberships",
                membership_id=stable_id("membership", {"raw_candidate_id": info["raw_candidate_id"], "body_variant_id": body_variant_id}),
                raw_blob_sha256=raw_hash,
                raw_candidate_id=info["raw_candidate_id"],
                body_variant_id=body_variant_id,
                exact_cluster_id=exact_cluster_id,
                retrieval_ids_json=canonical_json([row["retrieval_id"] for row in recoveries_by_hash.get(raw_hash, [])]),
                source_provenance_status=inventory["source_provenance_status"],
                strict_input_eligible=inventory["strict_input_eligible"],
                membership_status="BODY_EXTRACTED" if body_variant_id else extraction["extraction_status"],
                reason="No content scope/filter decision was made in Ticket A.",
            )
        )

    members_by_cluster: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for membership in memberships:
        if membership["exact_cluster_id"]:
            members_by_cluster[membership["exact_cluster_id"]].append(membership)
    cluster_rows: list[dict[str, Any]] = []
    for cluster_id, members in sorted(members_by_cluster.items()):
        members.sort(key=lambda row: row["membership_id"])
        cluster_rows.append(
            make_row(
                "document_clusters",
                cluster_id=cluster_id,
                cluster_type="EXACT_BODY",
                body_variant_id=members[0]["body_variant_id"],
                canonical_document_id=members[0]["membership_id"],
                canonical_selection_rule="MIN_LEX_MEMBERSHIP_ID_V1",
                member_count=len(members),
                member_ids_json=canonical_json([member["membership_id"] for member in members]),
                dedup_method="NORMALIZED_BODY_SHA256_V1",
                dedup_score=None,
                algorithm_version="exact_body_sha256_v1",
                policy_status="IMPLEMENTED_EXACT_ONLY",
            )
        )

    near_duplicate_rows = [
        make_row(
            "near_duplicate_candidates",
            candidate_id=stable_id(
                "nearcandidate",
                {"policy": "EXACT_BODY_ONLY_STAGE_A_V1"},
            ),
            left_body_variant_id=None,
            right_body_variant_id=None,
            similarity_method=None,
            similarity_score=None,
            algorithm_version="EXACT_ONLY_STAGE_A_V1",
            candidate_generation_status="NOT_RUN_BY_FROZEN_STAGE_A_POLICY",
            merge_decision="NOT_APPLICABLE",
            basis_ref=None,
            reason=(
                "ADR 0005 freezes Stage A at Exact-body CAS Deduplication. "
                "Near-duplicate/copy/lineage inference is intentionally deferred "
                "to a later stage; no pairwise inference was made."
            ),
            policy_status="VERSIONED_EXACT_ONLY_STAGE_A",
        )
    ]
    missing_rows.append(
        make_row(
            "missing_coverage_ledger",
            issue_id=stable_id(
                "issue",
                {"kind": "near_duplicate_policy_deferred"},
            ),
            issue_type="NEAR_DUPLICATE_POLICY_DEFERRED",
            raw_candidate_id=None,
            raw_blob_sha256=None,
            severity="INFO",
            blocks_strict_input=False,
            reason=(
                "ADR 0005 explicitly freezes Stage A at Exact-body CAS "
                "Deduplication and intentionally defers near-duplicate/copy/"
                "lineage inference."
            ),
            recommended_next_action=(
                "Introduce a separately approved versioned near-duplicate/"
                "copy/lineage policy only in the later stage where that "
                "inference is enabled."
            ),
        )
    )
    for error in recovery_scan_errors:
        missing_rows.append(
            make_row(
                "missing_coverage_ledger",
                issue_id=stable_id("issue", {"kind": "evidence_scan_error", "error": error}),
                issue_type="EVIDENCE_SCAN_ERROR",
                raw_candidate_id=None,
                raw_blob_sha256=None,
                severity="REVIEW",
                blocks_strict_input=False,
                reason=error,
                recommended_next_action="Inspect the listed evidence file; no recovery was inferred from an unreadable record.",
            )
        )
    for item in unclassified_archive_records:
        missing_rows.append(
            make_row(
                "missing_coverage_ledger",
                issue_id=stable_id(
                    "issue",
                    {"kind": "unclassified_archive_or_revision_datetime", "retrieval_id": item["retrieval_id"]},
                ),
                issue_type="UNCLASSIFIED_ARCHIVE_OR_REVISION_DATETIME",
                raw_candidate_id=None,
                raw_blob_sha256=item["raw_blob_sha256"],
                severity="REVIEW",
                blocks_strict_input=False,
                reason=(
                    f"Retrieval {item['retrieval_id']} at {item['evidence_path']} ({item['evidence_locator']}) "
                    "carries archive_or_revision_datetime without capture-vs-revision classification basis; "
                    "archive_datetime kept null."
                ),
                recommended_next_action=(
                    "Do not promote archive_or_revision_datetime to archive_datetime without a versioned "
                    "capture-vs-revision classification adapter."
                ),
            )
        )
    for item in non_fetch_metadata_records:
        outcome = item["classification_outcome"]
        if outcome == "CONFLICTING_EVIDENCE":
            field_name = "conflicting_blob_reference"
            recovery_status = "CONFLICTING_EVIDENCE_NEEDS_REVIEW"
            missing_rows.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id(
                        "issue",
                        {
                            "kind": "conflicting_fetch_vs_metadata_evidence",
                            "raw_blob_sha256": item["raw_blob_sha256"],
                            "evidence_path": item["evidence_path"],
                            "evidence_locator": item["evidence_locator"],
                            "record_sha256": item["evidence_record_sha256"],
                        },
                    ),
                    issue_type="CONFLICTING_FETCH_VS_METADATA_EVIDENCE",
                    raw_candidate_id=None,
                    raw_blob_sha256=item["raw_blob_sha256"],
                    severity="REVIEW",
                    blocks_strict_input=False,
                    reason=(
                        f"{item['reason']} (record_sha256={item['evidence_record_sha256']}); "
                        "excluded from retrievals pending review."
                    ),
                    recommended_next_action=(
                        "Inspect the conflicting artifact and record evidence before certifying whether a fetch event occurred."
                    ),
                )
            )
        elif outcome == "UNVERIFIED_INSUFFICIENT_BASIS":
            field_name = "unclassified_blob_reference"
            recovery_status = "INSUFFICIENT_FETCH_EVIDENCE_UNVERIFIED"
        else:
            field_name = "non_fetch_blob_reference"
            recovery_status = f"NON_FETCH_METADATA:{item['metadata_category']}"
        provenance_rows.append(
            make_row(
                "provenance_recovery_ledger",
                ledger_id=stable_id(
                    "provenance",
                    {
                        "kind": field_name,
                        "raw_blob_sha256": item["raw_blob_sha256"],
                        "evidence_path": item["evidence_path"],
                        "evidence_locator": item["evidence_locator"],
                        "record_sha256": item["evidence_record_sha256"],
                    },
                ),
                raw_blob_sha256=item["raw_blob_sha256"],
                field_name=field_name,
                recovered_value=item["raw_blob_sha256"],
                recovery_status=recovery_status,
                reason=(
                    f"{item['reason']} (record_sha256={item['evidence_record_sha256']}); "
                    "preserved for traceability and excluded from retrievals."
                ),
                evidence_path=item["evidence_path"],
                evidence_locator=item["evidence_locator"],
                evidence_file_sha256=item["evidence_file_sha256"],
            )
        )
    for event_item in event_merge_records:
        kind = event_item["kind"]
        if kind == "MERGED_EVIDENCE_REFS":
            for ref in event_item["refs"]:
                role = ref["role"]
                status = (
                    "RETRIEVAL_EVIDENCE_PRIMARY" if role == "PRIMARY" else "RETRIEVAL_EVIDENCE_CORROBORATING"
                )
                metadata = canonical_json(
                    {
                        "rule_version": RETRIEVAL_IDENTITY_RULE_VERSION,
                        "event_identity_key": event_item["event_identity_key"],
                        "run_scope": event_item["run_scope"],
                        "id_namespace": event_item["id_namespace"],
                        "event_identifier": event_item["event_identifier"],
                        "evidence_record_sha256": ref["evidence_record_sha256"],
                        "role": role,
                    }
                )
                provenance_rows.append(
                    make_row(
                        "provenance_recovery_ledger",
                        ledger_id=stable_id(
                            "provenance",
                            {
                                "kind": "retrieval_evidence_reference",
                                "retrieval_id": event_item["retrieval_id"],
                                "evidence_path": ref["evidence_path"],
                                "evidence_locator": ref["evidence_locator"],
                                "record_sha256": ref["evidence_record_sha256"],
                            },
                        ),
                        raw_blob_sha256=event_item["raw_blob_sha256"],
                        field_name="retrieval_evidence_reference",
                        recovered_value=event_item["retrieval_id"],
                        recovery_status=status,
                        reason=metadata,
                        evidence_path=ref["evidence_path"],
                        evidence_locator=ref["evidence_locator"],
                        evidence_file_sha256=ref["evidence_file_sha256"],
                    )
                )
        elif kind == "INSUFFICIENT_IDENTITY":
            provenance_rows.append(
                make_row(
                    "provenance_recovery_ledger",
                    ledger_id=stable_id(
                        "provenance",
                        {
                            "kind": "event_identity_basis",
                            "retrieval_id": event_item["retrieval_id"],
                            "evidence_path": event_item["evidence_path"],
                            "evidence_locator": event_item["evidence_locator"],
                            "record_sha256": event_item["evidence_record_sha256"],
                        },
                    ),
                    raw_blob_sha256=event_item["raw_blob_sha256"],
                    field_name="event_identity_basis",
                    recovered_value=event_item["retrieval_id"],
                    recovery_status="EVENT_IDENTITY_INSUFFICIENT_KEPT_SEPARATE",
                    reason=event_item["reason"],
                    evidence_path=event_item["evidence_path"],
                    evidence_locator=event_item["evidence_locator"],
                    evidence_file_sha256=event_item["evidence_file_sha256"],
                )
            )
        elif kind == "CONFLICTING_EVENT":
            locators = [f"{r['evidence_path']} ({r['evidence_locator']})" for r in event_item["records"]]
            missing_rows.append(
                make_row(
                    "missing_coverage_ledger",
                    issue_id=stable_id(
                        "issue",
                        {
                            "kind": "conflicting_event_identity_evidence",
                            "event_identity_key": event_item["event_identity_key"],
                            "conflicting_fields": event_item["conflicting_fields"],
                            "records": event_item["records"],
                        },
                    ),
                    issue_type="CONFLICTING_EVENT_IDENTITY_EVIDENCE",
                    raw_candidate_id=None,
                    raw_blob_sha256=event_item["records"][0]["raw_blob_sha256"],
                    severity="BLOCKER",
                    blocks_strict_input=True,
                    reason=(
                        f"Event identity ({event_item['run_scope']}, {event_item['id_namespace']}={event_item['event_identifier']}) "
                        f"has conflicting fields {canonical_json(event_item['conflicting_fields'])} across {canonical_json(locators)}; "
                        "entire group blocked from strict input."
                    ),
                    recommended_next_action=(
                        "Inspect all cited log records sharing this event identity; do not pick a winner."
                    ),
                )
            )
            for rec_ref in event_item["records"]:
                provenance_rows.append(
                    make_row(
                        "provenance_recovery_ledger",
                        ledger_id=stable_id(
                            "provenance",
                            {
                                "kind": "conflicting_event_evidence",
                                "retrieval_id": rec_ref["retrieval_id"],
                                "evidence_path": rec_ref["evidence_path"],
                                "evidence_locator": rec_ref["evidence_locator"],
                                "record_sha256": rec_ref["evidence_record_sha256"],
                            },
                        ),
                        raw_blob_sha256=rec_ref["raw_blob_sha256"],
                        field_name="conflicting_event_evidence",
                        recovered_value=rec_ref["retrieval_id"],
                        recovery_status="CONFLICTING_EVENT_EVIDENCE_BLOCKED",
                        reason=canonical_json(
                            {
                                "rule_version": RETRIEVAL_IDENTITY_RULE_VERSION,
                                "event_identity_key": event_item["event_identity_key"],
                                "conflicting_fields": event_item["conflicting_fields"],
                                "evidence_record_sha256": rec_ref["evidence_record_sha256"],
                            }
                        ),
                        evidence_path=rec_ref["evidence_path"],
                        evidence_locator=rec_ref["evidence_locator"],
                        evidence_file_sha256=rec_ref["evidence_file_sha256"],
                    )
                )

    raw_blob_count = len({row["raw_blob_sha256"] for row in raw_inventory_rows if row["raw_blob_sha256"]})
    coverage_rows = [
        make_row(
            "coverage_ledger",
            coverage_row_id=stable_id("coverage", {"stage": "4.3", "raw_blob_count": raw_blob_count}),
            upstream_scope="Stage 4.3 production discovery",
            upstream_observation_count=stage_4_3.get("counts", {}).get("production_observations"),
            upstream_unique_url_count=stage_4_3.get("counts", {}).get("unique_urls"),
            raw_blob_count=raw_blob_count,
            recovered_retrieval_count=len(recovery_rows),
            strict_retrieval_count=sum(bool(row["strict_source_input_eligible"]) for row in recovery_rows),
            comparison_status="NOT_COMPARABLE_WITHOUT_RAW_URL_MEMBERSHIP",
            reason="Discovery observations, URLs, retrieval events, and raw blobs are different units; Ticket A does not force their counts to match.",
        )
    ]

    source_registry_rows = load_source_registry_rows(repo_root)
    raw_source_version_rows, rsv_missing = build_raw_source_version_rows(
        recovery_rows, raw_inventory_rows, source_registry_rows
    )
    missing_rows.extend(rsv_missing)
    revision_edge_rows, unresolved_order_rows = derive_source_revision_edges(recovery_rows, raw_source_version_rows)
    missing_rows.extend(unresolved_order_rows)
    table_rows = {
        "source_registry": source_registry_rows,
        "raw_source_versions": raw_source_version_rows,
        "raw_inventory": sorted(raw_inventory_rows, key=lambda row: row["relative_path"]),
        "raw_hash_audit": sorted(hash_audit_rows, key=lambda row: row["relative_path"]),
        "retrievals": recovery_rows,
        "source_versions": sorted(source_version_rows, key=lambda row: row["source_version_id"]),
        "provenance_recovery_ledger": sorted(provenance_rows, key=lambda row: row["ledger_id"]),
        "body_variants": sorted(body_variant_rows_by_id.values(), key=lambda row: row["body_variant_id"]),
        "document_memberships": sorted(memberships, key=lambda row: row["membership_id"]),
        "document_clusters": cluster_rows,
        "lineage_edges": [],
        "source_revision_edges": revision_edge_rows,
        "near_duplicate_candidates": near_duplicate_rows,
        "missing_coverage_ledger": sorted(missing_rows, key=lambda row: row["issue_id"]),
        "coverage_ledger": coverage_rows,
    }
    table_manifests = {
        table_name: write_parquet_immutable(run_dir / "tables" / f"{table_name}.parquet", table_name, rows)
        for table_name, rows in table_rows.items()
    }

    # §8.11 raw_hash_manifest.json: per-path entries live in raw_hash_audit; this JSON pins that table and the scope.
    blob_rows = [row for row in raw_inventory_rows if row["raw_kind"] == "RAW_BLOB"]
    audit_manifest = table_manifests["raw_hash_audit"]
    raw_hash_manifest_semantic = {
        "manifest_version": RAW_HASH_MANIFEST_VERSION,
        "run_id": run_id,
        "raw_blob_scope": BLOB_SCOPE_RELATIVE.as_posix(),
        "entry_scope_rule": "raw_inventory rows with raw_kind == RAW_BLOB; body text blobs are a separate artifact",
        "detail_table": {
            "path": "tables/raw_hash_audit.parquet",
            "table_name": "raw_hash_audit",
            "row_count": audit_manifest["row_count"],
            "semantic_sha256": audit_manifest["semantic_sha256"],
            "physical_sha256": audit_manifest["physical_sha256_computed_at_real"],
        },
        "raw_blob_entry_count": len(blob_rows),
        "raw_blob_read_error_count": sum(row["read_status"] != "OK" for row in blob_rows),
        "distinct_raw_blob_sha256_count": len({row["raw_blob_sha256"] for row in blob_rows if row["raw_blob_sha256"]}),
    }

    source_lock = inspect_source_lock(repo_root)
    proposed_bundle = read_yaml(run_dir / "inputs" / "proposed_config_bundle.yaml")
    unreadable_raw_count = sum(row["read_status"] != "OK" for row in raw_inventory_rows)
    strict_raw_count = sum(bool(row["strict_input_eligible"]) for row in raw_inventory_rows)
    unresolved_raw_count = sum(row["source_provenance_status"] == "UNRESOLVED_NO_ACQUISITION_EVIDENCE" for row in raw_inventory_rows)
    blockers: list[dict[str, Any]] = raw_input_blockers(raw_inventory_rows, missing_rows)
    if stage_4_3.get("status") != "PASS":
        blockers.append({"id": "STAGE_4_3_RECONCILIATION", "detail": f"Stage 4.3 reconciliation status is {stage_4_3.get('status')}"})
    if source_lock["status"] != "PASS":
        blockers.append({"id": "SOURCE_LOCK", "detail": source_lock["reason"], "items": source_lock["items"]})
    if proposed_bundle.get("status") != "FROZEN":
        blockers.append({"id": "CONFIG_BASELINE", "detail": f"Config bundle is {proposed_bundle.get('status')}, not FROZEN"})
    if unreadable_raw_count:
        blockers.append({"id": "RAW_READ_ERRORS", "detail": f"{unreadable_raw_count} raw paths could not be read"})
    if unresolved_raw_count:
        blockers.append({"id": "UNRESOLVED_RAW_PROVENANCE", "detail": f"{unresolved_raw_count} raw paths lack direct acquisition evidence"})
    if any(row["blocks_strict_input"] and row["issue_type"] == "NEAR_DUPLICATE_POLICY_UNFROZEN" for row in missing_rows):
        blockers.append({"id": "NEAR_DUPLICATE_POLICY", "detail": "Near-duplicate/copy/lineage policy is not frozen"})
    input_lock_semantic = {
        "run_id": run_id,
        "status": "READY" if not blockers else "BLOCKED",
        "raw_scope": str(RAW_SCOPE_RELATIVE.as_posix()),
        "execution_code_fingerprint_sha256": package_fingerprint(repo_root),
        "source_lock": source_lock,
        "config_bundle_status": proposed_bundle.get("status"),
        "stage_4_3_reconciliation_status": stage_4_3.get("status"),
        "table_semantic_hashes": {name: manifest["semantic_sha256"] for name, manifest in table_manifests.items()},
        "eligibility_rule_version": ELIGIBILITY_RULE,
        "soft404_destination_rule_version": SOFT404_DESTINATION_RULE_VERSION,
        "body_parser_version": active_parser_version,
        "canonical_review_sha256": sha256_file(repo_root / CANONICAL_REVIEW) if (repo_root / CANONICAL_REVIEW).is_file() else None,
        "raw_summary": {
            "source_registry": len(source_registry_rows),
            "raw_source_versions": len(raw_source_version_rows),
            "raw_paths": len(raw_inventory_rows),
            "distinct_raw_hashes": raw_blob_count,
            "strict_raw_paths": strict_raw_count,
            "unresolved_raw_paths": unresolved_raw_count,
            "read_error_paths": unreadable_raw_count,
            "retrieval_records": len(recovery_rows),
            "body_variants": len(body_variant_rows_by_id),
            "exact_clusters": len(cluster_rows),
        },
        "blockers": blockers,
    }
    input_lock = {
        **input_lock_semantic,
        "created_at_real": utc_now_iso(),
        "semantic_sha256": sha256_json(input_lock_semantic),
    }
    write_json_immutable(run_dir / "inputs" / "input_lock.json", input_lock)

    readiness_semantic = {
        "ticket": "A",
        "implementation_status": "COMPLETE_WITH_READINESS_BLOCKERS",
        "scientific_input_readiness": input_lock_semantic["status"],
        "raw_summary": input_lock_semantic["raw_summary"],
        "blockers": blockers,
        "scope_exclusions": ["LLM inference", "pilot", "full corpus execution", "network refetch", "Neo4j materialization"],
    }
    readiness = {
        **readiness_semantic,
        "reported_at_real": utc_now_iso(),
        "semantic_sha256": sha256_json(readiness_semantic),
    }
    write_json_immutable(run_dir / "reports" / "input_readiness_report.json", readiness)
    # Written after input_lock so a conflicting rerun of a historical run adds nothing to it.
    raw_hash_manifest_path = run_dir / RAW_HASH_MANIFEST_RELATIVE
    raw_hash_manifest_write = write_json_immutable(
        raw_hash_manifest_path,
        {**raw_hash_manifest_semantic, "semantic_sha256": sha256_json(raw_hash_manifest_semantic)},
    )

    def _table_ref(name: str) -> dict[str, Any]:
        return {
            "path": f"tables/{name}.parquet",
            "table_name": name,
            "row_count": table_manifests[name]["row_count"],
            "semantic_sha256": table_manifests[name]["semantic_sha256"],
            "physical_sha256": table_manifests[name]["physical_sha256_computed_at_real"],
        }

    revision_manifest_semantic = {
        "manifest_version": SOURCE_REVISION_EDGES_MANIFEST_VERSION,
        "run_id": run_id,
        "rule_version": SOURCE_REVISION_EDGE_RULE_VERSION,
        "input_tables": {name: _table_ref(name) for name in ("retrievals", "raw_source_versions")},
        "output_table": _table_ref("source_revision_edges"),
        "eligibility_rule_version": ELIGIBILITY_RULE,
        "strict_observation_count": sum(row.get("strict_source_input_eligible") is True for row in recovery_rows),
        "edge_count": len(revision_edge_rows),
        "unresolved_order_issue_ids": [row["issue_id"] for row in unresolved_order_rows],
    }
    revision_manifest_path = run_dir / SOURCE_REVISION_EDGES_MANIFEST_RELATIVE
    write_json_immutable(
        revision_manifest_path,
        {**revision_manifest_semantic, "semantic_sha256": sha256_json(revision_manifest_semantic)},
    )
    create_stage_manifest(
        repo_root, run_id, "inventory",
        output_artifacts=[
            {"table": name, "path": str(run_dir / "tables" / f"{name}.parquet"), "count": len(rows)}
            for name, rows in table_rows.items()
        ],
        output_manifests=[
            {"path": str(raw_hash_manifest_path), "contract_version": RAW_HASH_MANIFEST_VERSION},
            {"path": str(revision_manifest_path), "contract_version": SOURCE_REVISION_EDGES_MANIFEST_VERSION},
        ],
        conservation_metrics={"raw_paths": len(raw_inventory_rows), "retrievals": len(recovery_rows)},
    )
    append_jsonl(
        run_dir / "logs" / "inventory_operations.jsonl",
        {
            "event_type": "inventory_completed",
            "run_id": run_id,
            "occurred_at_real": utc_now_iso(),
            "input_lock_semantic_sha256": input_lock["semantic_sha256"],
            "raw_inventory_semantic_sha256": _artifact_semantic_hash(run_dir, "raw_inventory"),
        },
    )
    return {
        "run_id": run_id,
        "input_lock_status": input_lock["status"],
        "raw_summary": input_lock_semantic["raw_summary"],
        "stage_4_3_status": stage_4_3.get("status"),
        "table_write_statuses": {name: manifest["write_status"] for name, manifest in table_manifests.items()},
        "raw_hash_manifest_write_status": raw_hash_manifest_write["status"],
    }
