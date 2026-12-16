"""Read-only cryptographic, schema, provenance, and substantive verifier for S49-STRUCT-v1 audit submissions."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SAMPLE_JSONL = ROOT / "outputs/m1_s49_struct_v1_audit_20261213/sample_225.jsonl"
MANIFEST_JSON = ROOT / "outputs/m1_s49_struct_v1_audit_20261213/manifest.json"

EXPECTED_PACKET = "S49-STRUCT-v1"
EXPECTED_VERSION = "s49_struct_v1_pack_1"
VALID_ACTIONS = frozenset({"QUARANTINE", "STOP_BATCH", "REVIEW"})
IMMUTABLE_FIELDS = (
    "group",
    "article",
    "claim_id",
    "claim_sha256",
    "ordinal",
    "case_id",
    "reasons",
    "disposition",
    "review_sample",
    "body_sha256",
    "audit_scope",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_iso_utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def verify_submission(submission_path: Path, sample_path: Path = SAMPLE_JSONL, manifest_path: Path = MANIFEST_JSON) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_inputs = manifest["inputs"]["data_hash"]

    sample_by_id: dict[str, dict[str, Any]] = {}
    for line in sample_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        sample_by_id[rec["claim_id"]] = rec

    raw_bytes = submission_path.read_bytes()
    sub_sha256 = sha256_bytes(raw_bytes)
    lines = [ln for ln in raw_bytes.decode("utf-8").splitlines() if ln.strip()]

    errors: list[str] = []
    warnings: list[str] = []

    prev_sha: str | None = None
    parsed_rows: list[dict[str, Any]] = []
    latest_by_claim: dict[str, dict[str, Any]] = {}
    claim_occurrences: Counter[str] = Counter()
    reviewers: Counter[str] = Counter()
    timestamps: list[datetime] = []

    for idx, line in enumerate(lines, start=1):
        try:
            wrapper = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"Line {idx}: invalid outer JSON: {exc}")
            continue
        if set(wrapper.keys()) != {"payload", "sha256"}:
            errors.append(f"Line {idx}: unexpected wrapper keys {sorted(wrapper.keys())}")
            continue
        payload_str = wrapper["payload"]
        claimed_sha = wrapper["sha256"]
        actual_sha = sha256_bytes(payload_str.encode("utf-8"))
        if actual_sha != claimed_sha:
            errors.append(f"Line {idx}: sha256 mismatch (claimed={claimed_sha}, actual={actual_sha})")

        try:
            row = json.loads(payload_str)
        except json.JSONDecodeError as exc:
            errors.append(f"Line {idx}: invalid inner payload JSON: {exc}")
            continue

        if row.get("sequence") != idx:
            errors.append(f"Line {idx}: sequence mismatch ({row.get('sequence')} != {idx})")
        if row.get("previous") != prev_sha:
            errors.append(f"Line {idx}: previous hash mismatch ({row.get('previous')} != {prev_sha})")
        prev_sha = claimed_sha

        if row.get("packet") != EXPECTED_PACKET:
            errors.append(f"Line {idx}: packet mismatch ({row.get('packet')})")
        if row.get("version") != EXPECTED_VERSION:
            errors.append(f"Line {idx}: version mismatch ({row.get('version')})")
        if row.get("inputs") != expected_inputs:
            errors.append(f"Line {idx}: inputs hash mismatch ({row.get('inputs')})")

        cid = row.get("claim_id")
        if cid not in sample_by_id:
            errors.append(f"Line {idx}: unknown claim_id {cid!r}")
        else:
            ref = sample_by_id[cid]
            for field in IMMUTABLE_FIELDS:
                if row.get(field) != ref.get(field):
                    errors.append(
                        f"Line {idx} ({cid}): field {field!r} mismatch ({row.get(field)!r} != {ref.get(field)!r})"
                    )

        action = row.get("action")
        if action not in VALID_ACTIONS:
            errors.append(f"Line {idx} ({cid}): invalid action {action!r}")
        reviewer = str(row.get("reviewer") or "").strip()
        if not reviewer:
            errors.append(f"Line {idx} ({cid}): empty reviewer")
        else:
            reviewers[reviewer] += 1
        reason = str(row.get("reason") or "").strip()
        if not reason:
            errors.append(f"Line {idx} ({cid}): empty reason")

        ts_raw = row.get("time")
        try:
            timestamps.append(parse_iso_utc(str(ts_raw)))
        except Exception as exc:
            errors.append(f"Line {idx} ({cid}): invalid time {ts_raw!r}: {exc}")

        parsed_rows.append(row)
        if isinstance(cid, str):
            claim_occurrences[cid] += 1
            latest_by_claim[cid] = row

    missing_claims = sorted(set(sample_by_id.keys()) - set(latest_by_claim.keys()))
    extra_claims = sorted(set(latest_by_claim.keys()) - set(sample_by_id.keys()))
    if missing_claims:
        errors.append(f"Missing {len(missing_claims)} claims from sample_225")
    if extra_claims:
        errors.append(f"Found {len(extra_claims)} unexpected claims")

    revisions = {cid: cnt for cid, cnt in claim_occurrences.items() if cnt > 1}

    # Per-group breakdown
    group_actions: dict[str, Counter[str]] = defaultdict(Counter)
    stop_cases: list[dict[str, Any]] = []
    review_cases: list[dict[str, Any]] = []
    loop_quarantine_diff_types: list[dict[str, Any]] = []
    loop_quarantine_same_types: list[dict[str, Any]] = []
    rationale_ontology_slips: list[dict[str, Any]] = []
    all_case_summaries: list[dict[str, Any]] = []

    for cid, ref in sample_by_id.items():
        row = latest_by_claim.get(cid)
        if row is None:
            continue
        grp = ref["group"]
        act = row["action"]
        group_actions[grp][act] += 1
        claim = ref["claim"]
        subj_type = claim.get("subject_type")
        obj_type = claim.get("object_type")
        rel_id = claim.get("relation_id")
        summary_entry = {
            "sequence": row["sequence"],
            "group": grp,
            "claim_id": cid,
            "article": ref["article"],
            "body_sha256": ref["body_sha256"],
            "subject": claim.get("subject"),
            "subject_type": subj_type,
            "relation_id": rel_id,
            "object": claim.get("object"),
            "object_type": obj_type,
            "attributes": claim.get("attributes", {}),
            "evidence_quote": claim.get("evidence_quote", ""),
            "action": act,
            "reason": row["reason"],
            "reviewer": row["reviewer"],
            "time": row["time"],
        }
        all_case_summaries.append(summary_entry)
        if act == "STOP_BATCH":
            stop_cases.append(summary_entry)
        elif act == "REVIEW":
            review_cases.append(summary_entry)

        if grp == "loop" and act == "QUARANTINE":
            if subj_type != obj_type:
                loop_quarantine_diff_types.append(summary_entry)
            else:
                loop_quarantine_same_types.append(summary_entry)

        reason_low = row["reason"].lower()
        if ("tổ chức/cá nhân" in reason_low or "cá nhân" in reason_low) and rel_id in {
            "developed_by",
            "released_by",
        }:
            rationale_ontology_slips.append(
                {
                    "sequence": row["sequence"],
                    "claim_id": cid,
                    "group": grp,
                    "relation_id": rel_id,
                    "reason": row["reason"],
                }
            )

    # Forensic timestamp spacing analysis
    deltas_ms: list[float] = []
    for t0, t1 in zip(timestamps, timestamps[1:]):
        deltas_ms.append(round((t1 - t0).total_seconds() * 1000.0, 3))
    delta_hist = Counter(deltas_ms)
    total_span_s = (timestamps[-1] - timestamps[0]).total_seconds() if len(timestamps) >= 2 else 0.0
    if len(deltas_ms) >= 10 and total_span_s < 5.0:
        warnings.append(
            f"PROVENANCE_SYNTHETIC_TIMING: {len(lines)} records span only {total_span_s:.3f}s "
            f"(most common inter-record delta={delta_hist.most_common(1)[0]} ms); "
            "indicates programmatic serialization rather than manual browser-click entry."
        )

    stop_cases.sort(key=lambda x: x["sequence"])
    review_cases.sort(key=lambda x: x["sequence"])
    all_case_summaries.sort(key=lambda x: x["sequence"])

    return {
        "submission_path": str(submission_path),
        "submission_sha256": sub_sha256,
        "line_count": len(lines),
        "unique_claims": len(latest_by_claim),
        "revisions_count": len(revisions),
        "head_sha256": prev_sha,
        "cryptographic_and_schema_pass": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "reviewers": dict(reviewers),
        "timing": {
            "first_time": timestamps[0].isoformat() if timestamps else None,
            "last_time": timestamps[-1].isoformat() if timestamps else None,
            "total_span_seconds": total_span_s,
            "delta_ms_histogram": {str(k): v for k, v in delta_hist.most_common(10)},
        },
        "group_actions": {g: dict(group_actions[g]) for g in ("domain", "loop", "both")},
        "stop_batch_count": len(stop_cases),
        "review_count": len(review_cases),
        "stop_batch_cases": stop_cases,
        "review_cases": review_cases,
        "loop_quarantine_breakdown": {
            "different_types_count": len(loop_quarantine_diff_types),
            "same_types_count": len(loop_quarantine_same_types),
        },
        "rationale_ontology_slips": rationale_ontology_slips,
        "all_cases": all_case_summaries,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify an S49-STRUCT-v1 audit JSONL submission.")
    parser.add_argument("submission", type=Path, help="Path to exported s49-struct-v1-audit-*.jsonl")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional path to write full JSON report")
    args = parser.parse_args()

    result = verify_submission(args.submission)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Submission SHA-256: {result['submission_sha256']}")
    print(f"Lines: {result['line_count']} | Unique claims: {result['unique_claims']} | Revisions: {result['revisions_count']}")
    print(f"Crypto & Schema PASS: {result['cryptographic_and_schema_pass']} (errors={len(result['errors'])})")
    for err in result["errors"][:20]:
        print(f"  ERROR: {err}")
    for warn in result["warnings"]:
        print(f"  WARN: {warn}")
    print(f"Reviewers: {result['reviewers']}")
    print(f"Timing: {result['timing']}")
    print("Group actions:")
    for g, counts in result["group_actions"].items():
        print(f"  {g}: {counts}")
    print(f"STOP_BATCH count: {result['stop_batch_count']} | REVIEW count: {result['review_count']}")
    for sc in result["stop_batch_cases"]:
        print(
            f"  STOP #{sc['sequence']:03d} [{sc['group']}] {sc['claim_id']}: "
            f"{sc['subject']} ({sc['subject_type']}) --{sc['relation_id']}--> {sc['object']} ({sc['object_type']})"
        )
    print(f"Loop QUARANTINE breakdown: {result['loop_quarantine_breakdown']}")
    print(f"Rationale ontology phrasing slips: {len(result['rationale_ontology_slips'])}")
    return 0 if result["cryptographic_and_schema_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
