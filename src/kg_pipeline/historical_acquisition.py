"""Hash-bound historical S44-004 evidence under AMEND-2026-004; no attempt-level certification."""
from __future__ import annotations

import hashlib
import io
import json
import re
import tarfile
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

ARCHIVE_SHA256 = "9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184"
RETRIEVALS = Path("data/evolving_kg_downstream_v3_1/tables/retrievals.parquet")
RETRIEVALS_SHA256 = "23d67689080d7c10dfd4db32d409698459c048baa1ed6d281fc74b8cab29e5da"
ROOT = "data/stage_4_4_runs/"
FULL_PLAN = ROOT + "stage4_4_plan_v1/acquisition_plan.parquet"
CANONICAL_V2 = ROOT + "stage4_4_final_canonical_v2/"
# Historical raw run -> plan that defined its targets (one plan per run).
SIDE_PLANS = {
    "stage4_4_raw_pilot_v1": ROOT + "stage4_4_pilot_plan_v1/pilot_acquisition_plan.parquet",
    "stage4_4_raw_retry_2026_05_v1": ROOT + "stage4_4_retry_plan_2026_05_v1/pilot_acquisition_plan.parquet",
    "stage4_4_raw_fallback_2026_05_v1": ROOT + "stage4_4_fallback_plan_2026_05_v1/pilot_acquisition_plan.parquet",
    "stage4_4_raw_resolved_fallback_2025_10_v1": ROOT
    + "stage4_4_resolved_fallback_plan_2025_10_v1/pilot_acquisition_plan.parquet",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def table(files: dict[str, bytes], path: str) -> list[dict[str, Any]]:
    return pq.read_table(io.BytesIO(files[path])).to_pylist()


def plan_for_run(run: str) -> str:
    if run in SIDE_PLANS:
        return SIDE_PLANS[run]
    match = re.fullmatch(r"stage4_4_prod_batch_(\d{3})_(current|historical)_(tuoitre|vnexpress)_v1", run)
    if not match:
        raise ValueError(f"no plan mapping for run {run}")
    number, mode, source = match.groups()
    return f"{ROOT}stage4_4_production_batches_v1/batch_{number}_{mode}_{source}/pilot_acquisition_plan.parquet"


REFERENCE_RELATIVE = "docs/audit/m1_pi_proposals_20261127/s44_004_reconciliation.json"
REFERENCE_SHA256 = "764ad2b0f4f66f40910bd4c8bbe778d4bddef56aa0081363954e035582842da3"
EVIDENCE_LIMITATIONS = (
    "Intermediate tries within 14 retry events have no individual outcomes.",
    "Unlogged abandoned runs cannot be ruled out.",
    "Seven HTTP-200 failures have no error detail.",
)


def reconcile_historical_acquisition(
    archive_path: Path, retrievals_path: Path, reference_path: Path,
) -> dict[str, Any]:
    """Read only the AMEND-2026-004 hash-bound historical evidence; never certify a new run."""
    archive = archive_path.read_bytes()
    if sha(archive) != ARCHIVE_SHA256:
        raise ValueError("archive checksum mismatch")
    retrievals_bytes = retrievals_path.read_bytes()
    if sha(retrievals_bytes) != RETRIEVALS_SHA256:
        raise ValueError("v3.1 retrievals.parquet checksum mismatch; new runs require attempt_id WAL")
    reference_bytes = reference_path.read_bytes()
    if sha(reference_bytes) != REFERENCE_SHA256:
        raise ValueError("historical reference checksum mismatch")
    expected_inputs = json.loads(reference_bytes)["inputs"]
    files: dict[str, bytes] = {}
    with pa.CompressedInputStream(pa.BufferReader(archive), "zstd") as stream, tarfile.open(
        fileobj=stream, mode="r|"
    ) as tar:
        for member in tar:
            if member.isfile() and member.name.startswith(ROOT) and (
                member.name in expected_inputs or member.name.endswith("/raw_acquisition_log.jsonl")
            ):
                if member.name in files:
                    raise ValueError(f"duplicate archive member {member.name}")
                files[member.name] = tar.extractfile(member).read()
    for path, expected in expected_inputs.items():
        if path not in files or sha(files[path]) != expected:
            raise ValueError(f"historical member checksum mismatch: {path}")

    used: set[str] = {FULL_PLAN, CANONICAL_V2 + "raw_acquisition_events.parquet",
                      CANONICAL_V2 + "acquisition_failures.parquet",
                      CANONICAL_V2 + "reclassification_decisions.parquet",
                      CANONICAL_V2 + "stage_4_4_audit.json"}
    errors: list[str] = []

    full_plan_rows = table(files, FULL_PLAN)
    full_plan = {row["acquisition_target_id"]: row for row in full_plan_rows}
    if len(full_plan) != len(full_plan_rows) or not full_plan:
        errors.append("empty or duplicate full-plan targets")

    # 1. Per run log: header/footer and plan-target equality (target-level write-ahead evidence).
    logs = sorted(k for k in files if k.endswith("/raw_acquisition_log.jsonl"))
    per_run: dict[str, dict[str, Any]] = {}
    outcomes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    line_index: dict[tuple[str, str], dict[str, Any]] = {}
    for log in logs:
        run = log.split("/")[2]
        plan_path = plan_for_run(run)
        used.update({log, plan_path})
        plan_rows = table(files, plan_path)
        plan_targets = {row["acquisition_target_id"] for row in plan_rows}
        if len(plan_targets) != len(plan_rows):
            errors.append(f"duplicate plan target in {run}")
        records = [(n, json.loads(line)) for n, line in enumerate(files[log].splitlines(), 1) if line.strip()]
        started = [r for _, r in records if r["event_type"] == "stage_4_4_pilot_started"]
        completed = [r for _, r in records if r["event_type"] == "stage_4_4_pilot_completed"]
        events = [(n, r) for n, r in records if r["event_type"] == "raw_acquisition"]
        other = Counter(r["event_type"] for _, r in records) - Counter(
            {"stage_4_4_pilot_started": len(started), "stage_4_4_pilot_completed": len(completed), "raw_acquisition": len(events)}
        )
        event_targets = [r["acquisition_target_id"] for _, r in events]
        summary = {
            "log_sha256": sha(files[log]),
            "plan_path": plan_path,
            "plan_targets": len(plan_targets),
            "header_target_count": started[0]["target_count"] if len(started) == 1 else None,
            "footer_event_count": completed[0].get("event_count") if len(completed) == 1 else None,
            "outcome_lines": len(events),
            "unique_outcome_targets": len(set(event_targets)),
            "header_first": bool(records) and records[0][1]["event_type"] == "stage_4_4_pilot_started",
            "footer_last": bool(records) and records[-1][1]["event_type"] == "stage_4_4_pilot_completed",
        }
        ok = (
            len(started) == 1 and len(completed) == 1 and not other
            and summary["header_first"] and summary["footer_last"]
            and summary["header_target_count"] == summary["footer_event_count"] == len(events) == len(plan_targets)
            and set(event_targets) == plan_targets and len(set(event_targets)) == len(event_targets)
        )
        summary["consistent"] = ok
        if not ok:
            errors.append(f"log/plan mismatch in {run}")
        per_run[run] = summary
        for n, rec in events:
            entry = {
                "run": run, "line": n, "acquisition_event_id": rec["acquisition_event_id"],
                "provenance_status": rec["provenance_status"], "http_status": rec.get("http_status"),
                "error": rec.get("error"), "request_attempts": rec.get("request_attempts"),
                "retrieved_at_real": rec.get("retrieved_at_real"),
            }
            outcomes[rec["acquisition_target_id"]].append(entry)
            line_index[(log, f"line:{n}")] = entry

    # 2. Soft-404 reclassification decided later in canonical v2.
    reclassified = {r["acquisition_event_id"]: r for r in table(files, CANONICAL_V2 + "reclassification_decisions.parquet")}

    def outcome_class(entry: dict[str, Any]) -> str:
        if entry["acquisition_event_id"] in reclassified:
            return "FAILURE_SOFT404_RECLASSIFIED_V2"
        return "SUCCESS" if entry["provenance_status"] == "complete" else f"FAILURE_{entry['provenance_status']}"

    all_entries = [e for entries in outcomes.values() for e in entries]
    allowed_statuses = {"complete", "historical_archive_http_or_content_failure",
                        "current_http_or_content_failure", "historical_archive_original_mismatch"}
    final_entries = []
    for target, entries in outcomes.items():
        dated = []
        for entry in entries:
            if entry["provenance_status"] not in allowed_statuses:
                errors.append(f"{target}: missing explicit acquisition outcome")
            try:
                timestamp = datetime.fromisoformat(str(entry["retrieved_at_real"]).replace("Z", "+00:00"))
                if timestamp.tzinfo is None:
                    raise ValueError("naive acquisition timestamp")
                dated.append((timestamp.astimezone(timezone.utc), entry))
            except ValueError:
                errors.append(f"{target}: invalid retrieved_at_real")
        if len(dated) == len(entries):
            final_entries.append(max(dated, key=lambda pair: pair[0])[1])
    if len({e["acquisition_event_id"] for e in all_entries}) != len(all_entries):
        errors.append("duplicate acquisition_event_id")
    failures = [e for e in all_entries if outcome_class(e) != "SUCCESS"]
    unexplained_failures = [
        e for e in failures
        if e["acquisition_event_id"] not in reclassified and not e["error"] and e["http_status"] in (None, 200)
        and e["provenance_status"] != "historical_archive_original_mismatch"
    ]
    # Labelled failures (provenance_status) are explicit outcomes; a missing detail is a limitation, not a gap.

    # 3. Target coverage against the full locked plan.
    plan_without_outcome = sorted(set(full_plan) - set(outcomes))
    outcome_outside_plan = sorted(set(outcomes) - set(full_plan))
    if plan_without_outcome or outcome_outside_plan:
        errors.append("full plan coverage mismatch")
    repeated = {t: v for t, v in outcomes.items() if len(v) > 1}

    # 4. Canonical v2 cross-check for the 23 production batches.
    v2_events = table(files, CANONICAL_V2 + "raw_acquisition_events.parquet")
    v2_failures = table(files, CANONICAL_V2 + "acquisition_failures.parquet")
    batch_entries = {e["acquisition_event_id"] for e in all_entries if e["run"].startswith("stage4_4_prod_batch_")}
    v2_ids = {r["acquisition_event_id"] for r in v2_events}
    if v2_ids != batch_entries:
        errors.append("canonical v2 events differ from production batch log lines")
    batch_failure_ids = {e["acquisition_event_id"] for e in failures if e["run"].startswith("stage4_4_prod_batch_")}
    if {r["acquisition_event_id"] for r in v2_failures} != batch_failure_ids:
        errors.append("canonical v2 failures differ from production batch failure classes")

    # 5. v3.1 strict retrievals -> historical outcome lines (bijection check).
    strict = [r for r in pq.read_table(io.BytesIO(retrievals_bytes)).to_pylist() if r["strict_source_input_eligible"] is True]
    strict_classes: Counter = Counter()
    unmatched = []
    matched_keys = set()
    failure_retrievals = []
    for row in strict:
        key = (row["evidence_path"], row["evidence_locator"])
        entry = line_index.get(key)
        if entry is None:
            unmatched.append(row["retrieval_id"])
            continue
        matched_keys.add(key)
        cls = outcome_class(entry)
        strict_classes[cls] += 1
        if cls != "SUCCESS":
            failure_retrievals.append({"retrieval_id": row["retrieval_id"], "raw_blob_sha256": row["raw_blob_sha256"],
                                       "outcome_class": cls, **{k: entry[k] for k in ("run", "line", "acquisition_event_id", "http_status", "error")}})
    if unmatched or len(strict) != len(line_index) or len(matched_keys) != len(line_index):
        errors.append("v3.1 strict retrievals are not a bijection with historical outcome lines")

    if used != set(expected_inputs):
        errors.append("historical input member scope differs from locked reference")

    report = {
        "archive_sha256": ARCHIVE_SHA256,
        "retrievals_parquet_sha256": RETRIEVALS_SHA256,
        "inputs": {path: sha(files[path]) for path in sorted(used)},
        "logs": len(logs),
        "per_run": per_run,
        "full_plan_targets": len(full_plan),
        "targets_with_outcome": len(set(outcomes) & set(full_plan)),
        "plan_targets_without_outcome": plan_without_outcome,
        "outcome_targets_outside_plan": outcome_outside_plan,
        "outcome_lines": len(all_entries),
        "outcome_classes": dict(Counter(outcome_class(e) for e in all_entries)),
        "targets_with_repeated_outcomes": repeated,
        "final_target_outcomes": dict(Counter(outcome_class(e) for e in final_entries)),
        "failures_labelled_without_error_detail": unexplained_failures,
        "events_with_request_attempts_gt_1": sorted(
            ({"acquisition_event_id": e["acquisition_event_id"], "run": e["run"], "line": e["line"],
              "request_attempts": e["request_attempts"], "outcome_class": outcome_class(e)} for e in all_entries
             if (e["request_attempts"] or 1) > 1), key=lambda x: (x["run"], x["line"])),
        "canonical_v2": {"events": len(v2_events), "failures": len(v2_failures), "reclassified_soft404": len(reclassified),
                         "audit": json.loads(files[CANONICAL_V2 + "stage_4_4_audit.json"])},
        "v31_strict_retrievals": len(strict),
        "v31_strict_by_outcome_class": dict(strict_classes),
        "v31_strict_unmatched": unmatched,
        "v31_strict_on_failure_outcomes": sorted(failure_retrievals, key=lambda x: x["retrieval_id"]),
        "structural_errors": errors,
        "status": "TARGET_LEVEL_RECONCILED" if not errors else "FAIL",
    }
    return report
