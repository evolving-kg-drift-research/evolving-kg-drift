"""S410-DEV-06: one Dev temporal-evidence table for the 319 Arm 1 R2 claims. Offline only.

Usage:
    python scripts/s410_dev06_consolidate.py --out-dir <new or empty directory>

Base: DEV-01 sample_lock.json, joined on (reading_id, claim_index). Sources: DEV-02 (149 VnExpress,
archive), DEV-03 (127 Tuoi Tre, Wayback replay; 7 unreachable), DEV-04B (28 VnExpress, offline replay),
DEV-05 (8 remaining VnExpress, reasons only). Writes claim_temporal_evidence.parquet and manifest.json.
Stops with a conflict message on a duplicate key, a claim verified by two sources, or a claim with no source.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[1]
RUN_ID = "arm1_r2_seed20261129_8d5778a0"
VERSION = "s410_dev06_consolidate_v1"
DEV01 = REPO / "docs/audit/S410-DEV-01" / RUN_ID
DEV02 = REPO / "docs/audit/S410-DEV-02" / RUN_ID
DEV03 = REPO / "docs/audit/S410-DEV-03" / RUN_ID
DEV04 = REPO / "docs/audit/S410-DEV-04" / RUN_ID
DEV04B = REPO / "docs/audit/S410-DEV-04B" / RUN_ID
DEV05 = REPO / "docs/audit/S410-DEV-05" / RUN_ID
REPLAY_MANIFEST = REPO / "outputs/v4_stage7_dev_replay/20261125_v2_0_d1/replay_manifest.json"
BLOB_DIR = REPO / "data/raw/stage_4_4/blobs/sha256"
DEV05_SCRIPT_ARTIFACT = DEV05 / "artifacts/s410_dev05_offline.py.txt"
PARQUET_NAME = "claim_temporal_evidence.parquet"
MANIFEST_NAME = "manifest.json"
CUTOFF_LABELS = ["Dev-T1", "Dev-T2", "Dev-T3"]
EXPECTED_ROWS = 319
EXPECTED_VERIFIED = 304
EXPECTED_UNVERIFIED = 15
EXPECTED_UNVERIFIED_BY_READING = {"R21": 5, "R41": 3, "R45": 7}
EXPECTED_VERIFIED_BY_SOURCE = {"DEV-02": 149, "DEV-03": 127, "DEV-04B": 28}
R12_EXCLUDED_AT_T1 = ["R12::c003", "R12::c006", "R12::c007", "R12::c008", "R12::c009"]

SCHEMA = pa.schema([
    ("claim_key", pa.string()),
    ("reading_id", pa.string()),
    ("claim_index", pa.int32()),
    ("source_id", pa.string()),
    ("window_id", pa.string()),
    ("story_group_id", pa.string()),
    ("article_url", pa.string()),
    ("status", pa.string()),
    ("verified_evidence_observed_at_utc", pa.timestamp("us", tz="UTC")),
    ("verified_by", pa.string()),
    ("capture_origin", pa.string()),
    ("capture_replay_url", pa.string()),
    ("trace_source", pa.string()),
    ("locator", pa.string()),
    ("raw_sha256", pa.string()),
    ("raw_sha256_kind", pa.string()),
    ("raw_path", pa.string()),
    ("text_sha256", pa.string()),
    ("text_sha256_kind", pa.string()),
    ("capture_span_offsets_json", pa.string()),
    ("old_dev_evidence_observed_at_utc", pa.timestamp("us", tz="UTC")),
    ("missing_reason_dev01", pa.string()),
    ("missing_reason_final", pa.string()),
    ("eligible_dev_t1", pa.bool_()),
    ("eligible_dev_t2", pa.bool_()),
    ("eligible_dev_t3", pa.bool_()),
    ("source_flags_agree", pa.bool_()),
])


class ConsolidationConflict(RuntimeError):
    """A duplicate key, a double verification, a coverage gap, or a failed hash check. Nothing is written."""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(text: str | None) -> datetime | None:
    if text is None or not text.strip():
        return None
    return datetime.fromisoformat(text.strip()).astimezone(timezone.utc)


def rel(path: Path) -> str:
    return path.relative_to(REPO).as_posix()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse_key(claim_id: str) -> tuple[str, int]:
    reading, index = claim_id.split("::c")
    return reading, int(index)


def parse_offsets(text: str) -> list[list[int]]:
    text = text.strip()
    if text.startswith("["):
        return [list(map(int, pair)) for pair in json.loads(text)]
    pairs: list[list[int]] = []
    for item in (part.strip() for part in text.split(";")):
        if item:
            start, end = item.split(":")
            pairs.append([int(start), int(end)])
    return pairs


def new_flag(value: str) -> bool:
    """DEV-02/03 store 'OLD->NEW'. The NEW side is eligibility under the current time basis."""
    return value.split("->")[-1].strip() == "ELIGIBLE"


def load_cutoffs() -> list[tuple[str, datetime]]:
    manifest = json.loads(REPLAY_MANIFEST.read_text(encoding="utf-8"))
    cutoffs = [(snap["snapshot_id"], utc(snap["cutoff_utc"])) for snap in manifest["snapshots"]]
    labels = [label for label, _ in cutoffs]
    if labels != CUTOFF_LABELS:
        raise ConsolidationConflict(f"unexpected snapshot labels in replay manifest: {labels}")
    return cutoffs


class Registry:
    """Collects one record per claim key. Any second record for the same key is a conflict."""

    def __init__(self) -> None:
        self.verified: dict[tuple[str, int], dict[str, Any]] = {}
        self.unverified: dict[tuple[str, int], dict[str, Any]] = {}

    def add_verified(self, key: tuple[str, int], record: dict[str, Any], source: str) -> None:
        if key in self.verified:
            raise ConsolidationConflict(f"{key}: verified twice ({self.verified[key]['verified_by']} and {source})")
        if key in self.unverified:
            raise ConsolidationConflict(f"{key}: verified by {source} but also unverified by {self.unverified[key]['verified_by']}")
        record["verified_by"] = source
        self.verified[key] = record

    def add_unverified(self, key: tuple[str, int], record: dict[str, Any], source: str) -> None:
        if key in self.verified:
            raise ConsolidationConflict(f"{key}: unverified by {source} but verified by {self.verified[key]['verified_by']}")
        if key in self.unverified:
            raise ConsolidationConflict(f"{key}: unverified twice ({self.unverified[key]['verified_by']} and {source})")
        record["verified_by"] = source
        self.unverified[key] = record


def load_base() -> tuple[dict[tuple[str, int], dict[str, Any]], dict[tuple[str, int], dict[str, str]]]:
    sample = json.loads((DEV01 / "sample_lock.json").read_text(encoding="utf-8"))
    base: dict[tuple[str, int], dict[str, Any]] = {}
    for claim in sample["locked_claims"]:
        key = (claim["reading_id"], int(claim["claim_index"]))
        if key in base:
            raise ConsolidationConflict(f"DEV-01 sample_lock: duplicate key {key}")
        base[key] = claim
    meta: dict[tuple[str, int], dict[str, str]] = {}
    for row in read_csv(DEV01 / "claim_trace.csv"):
        key = (row["reading_id"], int(row["claim_index"]))
        if key in meta:
            raise ConsolidationConflict(f"DEV-01 claim_trace: duplicate key {key}")
        meta[key] = row
    if set(base) != set(meta):
        raise ConsolidationConflict("DEV-01 sample_lock and claim_trace disagree on the claim key set")
    if len(base) != EXPECTED_ROWS:
        raise ConsolidationConflict(f"DEV-01 base has {len(base)} claims, expected {EXPECTED_ROWS}")
    return base, meta


def load_known_captures() -> dict[str, set[datetime]]:
    """Every DEV-02 candidate capture (all 33 versions), used to label DEV-04 duplicates."""
    known: dict[str, set[datetime]] = {}
    for row in read_csv(DEV02 / "sv_recovery_candidates.csv"):
        known.setdefault(row["archived_original_url"], set()).add(utc(row["archive_or_revision_datetime"]))
    return known


def load_dev02(registry: Registry) -> dict[str, int]:
    sv_rows = {row["source_version_id"]: row for row in read_csv(DEV02 / "sv_recovery_candidates.csv")}
    trace = DEV02 / "recovery_trace.csv"
    checks = {"raw_hash": 0}
    for row in read_csv(trace):
        key = parse_key(row["claim_id"])
        if (row["reading_id"], int(row["claim_index"])) != key:
            raise ConsolidationConflict(f"DEV-02 row {row['claim_id']}: reading/index disagree with claim_id")
        if row["final_status"] != "VERIFIED_RECOVERY":
            raise ConsolidationConflict(f"DEV-02 row {row['claim_id']}: unexpected status {row['final_status']}")
        when = utc(row["verified_evidence_observed_at"])
        sv = sv_rows[row["verified_source_version_id"]]
        if utc(sv["archive_or_revision_datetime"]) != when:
            raise ConsolidationConflict(f"DEV-02 {row['claim_id']}: capture time differs from sv_recovery_candidates")
        if sv["raw_blob_sha256"] != row["raw_blob_sha256"]:
            raise ConsolidationConflict(f"DEV-02 {row['claim_id']}: raw hash differs from sv_recovery_candidates")
        raw = BLOB_DIR / row["raw_blob_sha256"][:2] / f"{row['raw_blob_sha256']}.bin"
        if sha256_file(raw) != row["raw_blob_sha256"]:
            raise ConsolidationConflict(f"DEV-02 {row['claim_id']}: raw blob bytes do not match their SHA-256")
        checks["raw_hash"] += 1
        registry.add_verified(key, {
            "trace_source": rel(trace),
            "capture_origin": "DEV-02 archive capture from S44-004 historical Wayback",
            "capture_replay_url": row["wayback_final_url"],
            "locator": (f"archive_member={row['archive_member']};log_line={row['log_line']};"
                        f"acquisition_event_id={row['acquisition_event_id']};"
                        f"source_version_id={row['verified_source_version_id']}"),
            "verified_at": when,
            "raw_sha256": row["raw_blob_sha256"],
            "raw_sha256_kind": "archive_blob_bytes (hash checked against sv_recovery_candidates.csv)",
            "raw_path": rel(raw),
            "text_sha256": row["body_text_sha256"],
            "text_sha256_kind": "legacy_body_text_sha256 (extract_body, html_body_extract_v1)",
            "offsets": parse_offsets(row["wb_span_offsets"]),
            "source_flags": {label: new_flag(row[f"Dev_{label.split('-')[1]}_eligibility"]) for label in CUTOFF_LABELS},
            "old_time_text": row["old_dev_evidence_observed_at"],
        }, "DEV-02")
    return checks


def load_dev03(registry: Registry) -> dict[str, int]:
    trace = DEV03 / "claim_trace.csv"
    reqlog = read_jsonl(DEV03 / "request_log.jsonl")
    checks = {"raw_hash": 0, "request_index": 0}
    for row in read_csv(trace):
        key = parse_key(row["claim_id"])
        if (row["reading_id"], int(row["claim_index"])) != key:
            raise ConsolidationConflict(f"DEV-03 row {row['claim_id']}: reading/index disagree with claim_id")
        if row["final_status"] == "VERIFIED_WAYBACK_REPLAY":
            when = utc(row["verified_capture_at"])
            raw = REPO / row["raw_blob_path"]
            if sha256_file(raw) != row["raw_blob_sha256"]:
                raise ConsolidationConflict(f"DEV-03 {row['claim_id']}: raw bytes do not match their SHA-256")
            checks["raw_hash"] += 1
            index = int(row["request_log_index"])
            positions = [pos for pos, entry in enumerate(reqlog, start=1)
                         if entry.get("primary_request_index") == index and entry.get("final_url") == row["wayback_final_url"]]
            if len(positions) != 1:
                raise ConsolidationConflict(
                    f"DEV-03 {row['claim_id']}: request_log_index {index} matches {len(positions)} log lines, expected 1")
            checks["request_index"] += 1
            registry.add_verified(key, {
                "trace_source": rel(trace),
                "capture_origin": "DEV-03 Wayback Memento capture (new in DEV-03)",
                "capture_replay_url": row["wayback_final_url"],
                "locator": (f"primary_request_index={index};request_log_line={positions[0]};"
                            f"probe_role={row['probe_role']};probe_utc={row['probe_utc']}"),
                "verified_at": when,
                "raw_sha256": row["raw_blob_sha256"],
                "raw_sha256_kind": f"wire_bytes_as_stored (wire_encoding={row['wire_encoding']})",
                "raw_path": rel(raw),
                "text_sha256": row["normalized_text_sha256"],
                "text_sha256_kind": f"normalized_text_sha256 ({row['parser_version']})",
                "offsets": parse_offsets(row["wb_span_offsets"]),
                "source_flags": {label: new_flag(row[f"Dev_{label.split('-')[1]}_eligibility"]) for label in CUTOFF_LABELS},
                "old_time_text": row["old_dev_evidence_observed_at"],
            }, "DEV-03")
        elif row["final_status"] == "TIME_BASIS_UNVERIFIED":
            registry.add_unverified(key, {
                "trace_source": rel(trace),
                "reason": f"DEV03:{row['reason_code']}",
                "old_time_text": row["old_dev_evidence_observed_at"],
            }, "DEV-03")
        else:
            raise ConsolidationConflict(f"DEV-03 row {row['claim_id']}: unexpected status {row['final_status']}")
    return checks


def load_dev04b(registry: Registry, dev04_log: list[dict[str, Any]], known: dict[str, set[datetime]]) -> dict[str, int]:
    trace_path = DEV04B / "offline_trace.json"
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    request_log_sha = sha256_file(DEV04 / "request_log.jsonl")
    checks = {"raw_hash": 0, "probe_match": 0}
    for item in trace["traces"]:
        key = parse_key(item["claim_id"])
        captured = item["verified_capture"]
        if captured is None:
            continue
        when = utc(captured["time"])
        raw = captured["raw_sha256"]
        raw_path = DEV04 / "raw_responses" / f"{raw}.bin"
        if sha256_file(raw_path) != raw:
            raise ConsolidationConflict(f"DEV-04B {item['claim_id']}: raw bytes do not match their SHA-256")
        checks["raw_hash"] += 1
        matching = [e for e in dev04_log
                    if e["url"] == item["url"] and e["raw_sha256"] == raw and utc(e["capture_utc"]) == when]
        probes = sorted(e["probe_index"] for e in matching)
        if not probes:
            raise ConsolidationConflict(f"DEV-04B {item['claim_id']}: no DEV-04 request log entry for this capture")
        replay_url = matching[0]["final_url"]
        checks["probe_match"] += 1
        duplicate_of_dev02 = when in known.get(item["url"], set())
        registry.add_verified(key, {
            "trace_source": rel(trace_path),
            "capture_origin": ("DEV-04 probe capture, same time as a DEV-02 known capture (re-reviewed in DEV-04B)"
                               if duplicate_of_dev02 else "DEV-04 probe capture, new in DEV-04"),
            "capture_replay_url": replay_url,
            "locator": f"dev04_probe_index={','.join(map(str, probes))};request_log_sha256={request_log_sha}",
            "verified_at": when,
            "raw_sha256": raw,
            "raw_sha256_kind": "wire_bytes_as_stored (DEV-04 raw_responses, gzip if Wayback sent gzip)",
            "raw_path": rel(raw_path),
            "text_sha256": captured["text_sha256"],
            "text_sha256_kind": "expanded_text_sha256 (vne-title-sapo-article-v1)",
            "offsets": captured["offsets"],
            "source_flags": {label: bool(item["cutoffs"][label]) for label in CUTOFF_LABELS},
            "old_time_text": None,
        }, "DEV-04B")
    return checks


def load_dev05(registry: Registry) -> None:
    trace = DEV05 / "claim_trace.csv"
    for row in read_csv(trace):
        key = parse_key(row["claim_id"])
        if row["final_status"] != "TIME_BASIS_UNVERIFIED" or row["verified_capture_utc"]:
            raise ConsolidationConflict(f"DEV-05 {row['claim_id']}: expected unverified, DEV-05 adds 0 verified claims")
        registry.add_unverified(key, {
            "trace_source": rel(trace),
            "reason": f"DEV05:{row['reason_code']}",
            "old_time_text": row["old_dev_evidence_observed_at"],
        }, "DEV-05")


def build_rows(base, meta, registry: Registry, cutoffs) -> list[dict[str, Any]]:
    missing = set(base) - set(registry.verified) - set(registry.unverified)
    extra = (set(registry.verified) | set(registry.unverified)) - set(base)
    if missing:
        raise ConsolidationConflict(f"claims with no source record: {sorted(missing)[:5]} (+{max(0, len(missing) - 5)})")
    if extra:
        raise ConsolidationConflict(f"source records outside the DEV-01 key set: {sorted(extra)[:5]}")
    rows: list[dict[str, Any]] = []
    for key in sorted(base):
        claim = base[key]
        row_meta = meta[key]
        dev01_old = utc(row_meta["old_dev_evidence_observed_at"])
        if key in registry.verified:
            rec = registry.verified[key]
            verified_at = rec["verified_at"]
            status = "VERIFIED"
            reason_final = None
            flags = {label: verified_at is not None and verified_at <= cutoff for label, cutoff in cutoffs}
            agree = all(rec["source_flags"][label] == flags[label] for label, _ in cutoffs)
            if rec["old_time_text"] is not None and utc(rec["old_time_text"]) != dev01_old:
                raise ConsolidationConflict(f"{key}: old Dev time differs between DEV-01 and {rec['verified_by']}")
            trace_source = rec["trace_source"]
            verified_by = rec["verified_by"]
            locator = rec["locator"]
            raw_sha = rec["raw_sha256"]
            raw_kind = rec["raw_sha256_kind"]
            raw_path = rec["raw_path"]
            text_sha = rec["text_sha256"]
            text_kind = rec["text_sha256_kind"]
            offsets = json.dumps(rec["offsets"])
            capture_origin = rec["capture_origin"]
            replay_url = rec["capture_replay_url"]
        else:
            rec = registry.unverified[key]
            verified_at = None
            status = "TIME_BASIS_UNVERIFIED"
            reason_final = rec["reason"]
            flags = {label: False for label, _ in cutoffs}
            agree = True
            trace_source = rec["trace_source"]
            verified_by = None
            locator = None
            raw_sha = raw_kind = raw_path = text_sha = text_kind = offsets = None
            capture_origin = replay_url = None
        rows.append({
            "claim_key": claim["claim_id"],
            "reading_id": key[0],
            "claim_index": key[1],
            "source_id": claim["source_id"],
            "window_id": claim["window_id"],
            "story_group_id": claim["story_group_id"],
            "article_url": row_meta["primary_url"],
            "status": status,
            "verified_evidence_observed_at_utc": verified_at,
            "verified_by": verified_by,
            "capture_origin": capture_origin,
            "capture_replay_url": replay_url,
            "trace_source": trace_source,
            "locator": locator,
            "raw_sha256": raw_sha,
            "raw_sha256_kind": raw_kind,
            "raw_path": raw_path,
            "text_sha256": text_sha,
            "text_sha256_kind": text_kind,
            "capture_span_offsets_json": offsets,
            "old_dev_evidence_observed_at_utc": dev01_old,
            "missing_reason_dev01": row_meta["primary_missing_reason"],
            "missing_reason_final": reason_final,
            "eligible_dev_t1": flags["Dev-T1"],
            "eligible_dev_t2": flags["Dev-T2"],
            "eligible_dev_t3": flags["Dev-T3"],
            "source_flags_agree": agree,
        })
    return rows


def acceptance(rows: list[dict[str, Any]], cutoffs, checks: dict[str, Any]) -> dict[str, Any]:
    verified = [r for r in rows if r["status"] == "VERIFIED"]
    unverified = [r for r in rows if r["status"] != "VERIFIED"]
    by_source = Counter(r["verified_by"] for r in verified)
    by_reading = Counter(r["reading_id"] for r in unverified)
    counts = {
        "rows": len(rows),
        "unique_keys": len({r["claim_key"] for r in rows}),
        "verified": len(verified),
        "unverified": len(unverified),
        "verified_by_source": dict(sorted(by_source.items())),
        "vnexpress_verified": sum(1 for r in verified if r["source_id"] == "vnexpress_sohoa"),
        "tuoitre_verified": sum(1 for r in verified if r["source_id"] == "tuoitre_congnghe"),
        "unverified_by_reading": dict(sorted(by_reading.items())),
        "eligible_by_cutoff": {label: sum(1 for r in rows if r[f"eligible_dev_t{i + 1}"]) for i, (label, _) in enumerate(cutoffs)},
        "r12_excluded_at_dev_t1": sorted(r["claim_key"] for r in verified if r["claim_key"] in R12_EXCLUDED_AT_T1 and not r["eligible_dev_t1"]),
        "source_flags_agree_all": all(r["source_flags_agree"] for r in rows),
        "verified_share_percent": round(100 * len(verified) / len(rows), 2),
        "raw_hash_checks": checks,
    }
    failures = []
    if counts["rows"] != EXPECTED_ROWS or counts["unique_keys"] != EXPECTED_ROWS:
        failures.append("row or key count")
    if counts["verified"] != EXPECTED_VERIFIED or counts["unverified"] != EXPECTED_UNVERIFIED:
        failures.append("verified or unverified count")
    if by_source != Counter(EXPECTED_VERIFIED_BY_SOURCE):
        failures.append(f"verified by source {dict(by_source)}")
    if by_reading != Counter(EXPECTED_UNVERIFIED_BY_READING):
        failures.append(f"unverified by reading {dict(by_reading)}")
    if counts["r12_excluded_at_dev_t1"] != sorted(R12_EXCLUDED_AT_T1):
        failures.append("R12 exclusion at Dev-T1")
    if not counts["source_flags_agree_all"]:
        failures.append("source eligibility flags disagree with recomputed flags")
    if failures:
        raise ConsolidationConflict("acceptance failed: " + "; ".join(failures))
    return counts


def git_state() -> dict[str, Any]:
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
        porcelain = subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True, check=True).stdout.splitlines()
        return {"head": head, "dirty_state": bool(porcelain), "dirty_paths_count": len(porcelain)}
    except (OSError, subprocess.CalledProcessError):
        return {"head": "UNAVAILABLE", "dirty_state": None, "dirty_paths_count": None}


def consolidate(out_dir: Path) -> dict[str, Any]:
    if out_dir.exists() and any(out_dir.iterdir()):
        raise ConsolidationConflict(f"output directory is not empty: {out_dir}")
    cutoffs = load_cutoffs()
    base, meta = load_base()
    registry = Registry()
    known = load_known_captures()
    checks: dict[str, Any] = {}
    checks["DEV-02"] = load_dev02(registry)
    checks["DEV-03"] = load_dev03(registry)
    dev04_log = read_jsonl(DEV04 / "request_log.jsonl")
    checks["DEV-04B"] = load_dev04b(registry, dev04_log, known)
    load_dev05(registry)
    rows = build_rows(base, meta, registry, cutoffs)
    counts = acceptance(rows, cutoffs, checks)

    out_dir.mkdir(parents=True, exist_ok=True)
    parquet_path = out_dir / PARQUET_NAME
    table = pa.Table.from_pylist(rows, schema=SCHEMA)
    pq.write_table(table, parquet_path, compression="zstd")

    inputs = [
        DEV01 / "sample_lock.json", DEV01 / "claim_trace.csv",
        DEV02 / "recovery_trace.csv", DEV02 / "sv_recovery_candidates.csv",
        DEV03 / "claim_trace.csv", DEV03 / "request_log.jsonl",
        DEV04 / "request_log.jsonl",
        DEV04B / "offline_trace.json", DEV04B / "scope_lock.json",
        DEV05 / "claim_trace.csv", DEV05 / "scope_lock.json", DEV05 / "dev05_summary.json",
        REPLAY_MANIFEST, Path(__file__).resolve(),
    ]
    if DEV05_SCRIPT_ARTIFACT.exists():
        inputs.append(DEV05_SCRIPT_ARTIFACT)
    manifest = {
        "handoff_id": "S410-DEV-06",
        "run_id": RUN_ID,
        "consolidator": {"path": rel(Path(__file__).resolve()), "version": VERSION,
                         "sha256": sha256_file(Path(__file__).resolve()),
                         "pyarrow": pa.__version__, "python": sys.version.split()[0]},
        "git": git_state(),
        "config": {
            "replay_manifest": rel(REPLAY_MANIFEST),
            "replay_manifest_sha256": sha256_file(REPLAY_MANIFEST),
            "cutoffs": [{"snapshot_id": label, "cutoff_utc": cutoff.isoformat()} for label, cutoff in cutoffs],
            "cutoff_rule": "eligible if verified_evidence_observed_at_utc <= cutoff_utc (inclusive)",
        },
        "inputs": [{"path": rel(p), "sha256": sha256_file(p), "bytes": p.stat().st_size} for p in inputs],
        "output": {"path": rel(parquet_path), "sha256": sha256_file(parquet_path),
                   "bytes": parquet_path.stat().st_size, "rows": len(rows), "sort_key": "(reading_id, claim_index)"},
        "acceptance_counts": counts,
        "scope_statement": ("The 95.30% figure is temporal-evidence coverage on the 319-claim Arm 1 R2 Dev sample. "
                            "It does not confirm corpus quality and does not open Gate A, G1/G2 or Stage 4.11 production."),
    }
    (out_dir / MANIFEST_NAME).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                         encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", type=Path, required=True, help="new or empty directory")
    args = parser.parse_args()
    try:
        manifest = consolidate(args.out_dir.resolve())
    except ConsolidationConflict as exc:
        print(f"CONFLICT: {exc}")
        raise SystemExit(2)
    print(json.dumps({"output": manifest["output"]["path"], "sha256": manifest["output"]["sha256"],
                      "rows": manifest["output"]["rows"], "verified": manifest["acceptance_counts"]["verified"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
