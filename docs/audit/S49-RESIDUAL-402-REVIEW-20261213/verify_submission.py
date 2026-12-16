"""Read-only cryptographic, span, ontology, Q7, and provenance verifier for S49-RESIDUAL-402-v1 submissions.

Pure Python stdlib (no pyarrow/_socket dependency) so it runs cleanly on Windows Python 3.12.
"""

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

PACK_DIR = ROOT / "outputs/m1_s49_residual_402_review_20261213"
RESIDUAL_JSONL = PACK_DIR / "residual_402.jsonl"
MANIFEST_JSON = PACK_DIR / "manifest.json"
S46_QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"

EXPECTED_PACKET = "S49-RESIDUAL-402-v1"
EXPECTED_VERSION = "s49_residual_402_pack_1"
VALID_ACTIONS = frozenset({"PROPOSE_SPAN", "QUARANTINE", "REVIEW"})
IMMUTABLE_FIELDS = (
    "group",
    "article",
    "claim_id",
    "claim_sha256",
    "ordinal",
    "case_id",
    "reasons",
    "disposition",
    "body_sha256",
    "source",
    "structural_valid",
    "structural_status",
)

# Exact Q7 patterns matching src/kg_pipeline/stage_4_10_to_4_18_prod.py lines 98-135
Q7_NEGATED_PATTERNS = (
    "không phải",
    "không còn",
    "phủ nhận",
    "bác bỏ",
    "chấm dứt",
    "hủy bỏ",
    "rút lui",
    "ngừng hợp tác",
    "không đầu tư",
    "không mua lại",
    "rời ghế",
    "từ chức",
    "bị sa thải",
    "denied",
    "no longer",
    "canceled",
    "cancelled",
)
Q7_SPECULATIVE_PATTERNS = (
    "tin đồn",
    "đồn đoán",
    "rò rỉ",
    "được cho là",
    "có thể sẽ",
    "dự kiến sẽ",
    "đang đàm phán",
    "đang cân nhắc",
    "khả năng cao",
    "nguồn tin tiết lộ",
    "theo nguồn tin",
    "rumored",
    "rumoured",
    "reportedly",
    "allegedly",
    "may acquire",
    "might",
)


def classify_q7_assertion(quote: str) -> tuple[str, bool, bool, str]:
    low = quote.casefold()
    neg_hit = next((p for p in Q7_NEGATED_PATTERNS if p in low), None)
    spec_hit = next((p for p in Q7_SPECULATIVE_PATTERNS if p in low), None)
    is_neg = bool(neg_hit)
    is_spec = bool(spec_hit)
    if is_neg and not is_spec:
        return "NEGATED", True, False, f"neg:{neg_hit}"
    if is_spec and not is_neg:
        return "HEDGED", False, True, f"spec:{spec_hit}"
    if is_neg and is_spec:
        return "HEDGED", True, True, f"both:{neg_hit}|{spec_hit}"
    return "ASSERTED", False, False, "asserted_default"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_iso_utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def verify_submission(submission_path: Path) -> dict[str, Any]:
    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    expected_inputs = manifest["inputs"]["data_hash"]

    ref_by_id = {r["claim_id"]: r for r in load_jsonl(RESIDUAL_JSONL)}
    s46_by_id = {r["body_variant_id"]: r for r in load_jsonl(S46_QUEUE)}
    body_cache: dict[str, str] = {}

    def get_body(aid: str) -> str:
        if aid not in body_cache:
            body_cache[aid] = (WORKSPACE / s46_by_id[aid]["body_file"]).read_text(encoding="utf-8")
        return body_cache[aid]

    raw_bytes = submission_path.read_bytes()
    sub_sha = sha256_bytes(raw_bytes)
    lines = [ln for ln in raw_bytes.decode("utf-8").splitlines() if ln.strip()]

    errors: list[str] = []
    warnings: list[str] = []

    prev_sha: str | None = None
    latest_by_claim: dict[str, dict[str, Any]] = {}
    claim_occ: Counter[str] = Counter()
    reviewers: Counter[str] = Counter()
    timestamps: list[datetime] = []
    seq_groups: list[str] = []
    reason_lens: list[int] = []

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
            errors.append(f"Line {idx}: sha256 mismatch")

        try:
            row = json.loads(payload_str)
        except json.JSONDecodeError as exc:
            errors.append(f"Line {idx}: invalid inner JSON: {exc}")
            continue

        if row.get("sequence") != idx:
            errors.append(f"Line {idx}: sequence mismatch ({row.get('sequence')} != {idx})")
        if row.get("previous") != prev_sha:
            errors.append(f"Line {idx}: previous hash mismatch")
        prev_sha = claimed_sha

        if row.get("packet") != EXPECTED_PACKET:
            errors.append(f"Line {idx}: packet mismatch ({row.get('packet')})")
        if row.get("version") != EXPECTED_VERSION:
            errors.append(f"Line {idx}: version mismatch ({row.get('version')})")
        if row.get("inputs") != expected_inputs:
            errors.append(f"Line {idx}: inputs mismatch")

        cid = row.get("claim_id")
        if cid not in ref_by_id:
            errors.append(f"Line {idx}: unknown claim_id {cid!r}")
        else:
            ref = ref_by_id[cid]
            for fld in IMMUTABLE_FIELDS:
                if row.get(fld) != ref.get(fld):
                    errors.append(f"Line {idx} ({cid}): field {fld!r} mismatch")

        act = row.get("action")
        if act not in VALID_ACTIONS:
            errors.append(f"Line {idx} ({cid}): invalid action {act!r}")
        rev = str(row.get("reviewer") or "").strip()
        if not rev:
            errors.append(f"Line {idx} ({cid}): empty reviewer")
        else:
            reviewers[rev] += 1
        reason_str = str(row.get("reason") or "").strip()
        if not reason_str:
            errors.append(f"Line {idx} ({cid}): empty reason")
        reason_lens.append(len(reason_str))

        try:
            timestamps.append(parse_iso_utc(str(row.get("time"))))
            seq_groups.append(str(row.get("group") or ""))
        except Exception as exc:
            errors.append(f"Line {idx} ({cid}): invalid time: {exc}")

        if isinstance(cid, str):
            claim_occ[cid] += 1
            latest_by_claim[cid] = row

    missing = sorted(set(ref_by_id) - set(latest_by_claim))
    extra = sorted(set(latest_by_claim) - set(ref_by_id))
    if missing:
        errors.append(f"Missing {len(missing)} claims out of 402")
    if extra:
        errors.append(f"Found {len(extra)} unexpected claims")

    group_actions: dict[str, Counter[str]] = defaultdict(Counter)
    q7_non_asserted: list[dict[str, Any]] = []
    non_first_occurrence_spans: list[dict[str, Any]] = []
    ambiguous_verbatim_spans: list[dict[str, Any]] = []
    entity_missing_in_quote: list[dict[str, Any]] = []
    long_quotes_gt_500: list[dict[str, Any]] = []
    review_cases: list[dict[str, Any]] = []
    all_summaries: list[dict[str, Any]] = []

    for cid, ref in ref_by_id.items():
        row = latest_by_claim.get(cid)
        if row is None:
            continue
        grp = ref["group"]
        act = row["action"]
        claim = ref["claim"]
        group_actions[grp][act] += 1

        entry: dict[str, Any] = {
            "sequence": row["sequence"],
            "group": grp,
            "claim_id": cid,
            "article": ref["article"],
            "source": ref["source"],
            "subject": claim.get("subject"),
            "subject_type": claim.get("subject_type"),
            "relation_id": claim.get("relation_id"),
            "object": claim.get("object"),
            "object_type": claim.get("object_type"),
            "attributes": claim.get("attributes", {}),
            "orig_quote": claim.get("evidence_quote", ""),
            "action": act,
            "reason": row["reason"],
            "reviewer": row["reviewer"],
            "time": row["time"],
        }

        if act == "PROPOSE_SPAN":
            if not ref["structural_valid"]:
                errors.append(f"{cid}: PROPOSE_SPAN disallowed on structurally invalid claim ({ref['structural_status']})")
            start = row.get("start")
            end = row.get("end")
            quote = row.get("quote")
            q_sha = row.get("quote_sha256")
            body = get_body(ref["article"])
            if not isinstance(start, int) or not isinstance(end, int) or not isinstance(quote, str) or not quote.strip():
                errors.append(f"{cid}: invalid PROPOSE_SPAN coordinates or quote")
            else:
                actual_slice = body[start:end]
                if actual_slice != quote:
                    errors.append(f"{cid}: body[{start}:{end}] != quote")
                if sha256_text(quote) != q_sha:
                    errors.append(f"{cid}: quote_sha256 mismatch")
                if grp == "repeat" and quote != claim.get("evidence_quote"):
                    errors.append(f"{cid}: repeat PROPOSE_SPAN altered original quote")

                occ_count = body.count(quote)
                first_pos = body.find(quote)
                if first_pos != start:
                    non_first_occurrence_spans.append(
                        {"claim_id": cid, "group": grp, "start": start, "first_pos": first_pos, "occ_count": occ_count}
                    )
                if grp == "verbatim" and occ_count > 1:
                    ambiguous_verbatim_spans.append(
                        {"claim_id": cid, "start": start, "occ_count": occ_count, "quote": quote[:120]}
                    )
                if len(quote) > 500:
                    long_quotes_gt_500.append({"claim_id": cid, "group": grp, "len": len(quote)})

                q7_status, is_neg, is_spec, q7_hit = classify_q7_assertion(quote)
                entry.update(
                    {
                        "start": start,
                        "end": end,
                        "quote": quote,
                        "quote_sha256": q_sha,
                        "occ_count": occ_count,
                        "q7_status": q7_status,
                        "q7_hit": q7_hit,
                    }
                )
                if q7_status != "ASSERTED":
                    q7_non_asserted.append(
                        {
                            "sequence": row["sequence"],
                            "claim_id": cid,
                            "group": grp,
                            "triple": f"{claim.get('subject')} --{claim.get('relation_id')}--> {claim.get('object')}",
                            "q7_status": q7_status,
                            "q7_hit": q7_hit,
                            "quote": quote[:180],
                        }
                    )
                q_low = quote.casefold()
                subj_s = str(claim.get("subject") or "").strip().casefold()
                obj_s = str(claim.get("object") or "").strip().casefold()
                if (subj_s and subj_s not in q_low) or (obj_s and obj_s not in q_low):
                    entity_missing_in_quote.append(
                        {
                            "sequence": row["sequence"],
                            "claim_id": cid,
                            "group": grp,
                            "subject": claim.get("subject"),
                            "object": claim.get("object"),
                            "relation_id": claim.get("relation_id"),
                            "quote": quote[:180],
                        }
                    )
        elif act == "REVIEW":
            review_cases.append(entry)

        all_summaries.append(entry)

    # Forensic timing diagnostics
    deltas_s = [(t1 - t0).total_seconds() for t0, t1 in zip(timestamps, timestamps[1:])]
    total_span_s = (timestamps[-1] - timestamps[0]).total_seconds() if len(timestamps) >= 2 else 0.0
    le_1s = sum(d <= 1.0 for d in deltas_s)
    le_5s = sum(d <= 5.0 for d in deltas_s)
    gt_30s = sum(d > 30.0 for d in deltas_s)
    gt_60s = sum(d > 60.0 for d in deltas_s)
    neg_deltas = sum(d < 0 for d in deltas_s)
    mean_reason_len = round(sum(reason_lens) / len(reason_lens), 1) if reason_lens else 0.0

    per_group_deltas: dict[str, list[float]] = defaultdict(list)
    group_jumps: list[dict[str, Any]] = []
    for idx_d, (d_val, g0, g1) in enumerate(zip(deltas_s, seq_groups, seq_groups[1:]), start=1):
        if g0 == g1:
            per_group_deltas[g1].append(d_val)
        else:
            group_jumps.append({"from_seq": idx_d, "from_group": g0, "to_group": g1, "delta_s": round(d_val, 3)})

    per_group_timing = {
        g: {
            "n": len(vals),
            "min_s": round(min(vals), 3),
            "max_s": round(max(vals), 3),
            "mean_s": round(sum(vals) / len(vals), 3),
        }
        for g, vals in per_group_deltas.items()
    }

    if neg_deltas:
        warnings.append(f"NON_MONOTONIC_TIMESTAMPS: {neg_deltas} negative deltas")
    if len(deltas_s) >= 20 and total_span_s < 10.0:
        warnings.append(f"PROVENANCE_SYNTHETIC_TIMING: {len(lines)} records span only {total_span_s:.3f}s")
    if len(deltas_s) >= 20 and le_1s > len(deltas_s) * 0.8:
        warnings.append(f"PROVENANCE_BURST_SERIALIZATION: {le_1s}/{len(deltas_s)} deltas <= 1.0s")
    if len(deltas_s) >= 50 and mean_reason_len >= 200 and (total_span_s / len(lines)) < 8.0:
        warnings.append(
            f"PROVENANCE_IMPLAUSIBLE_MANUAL_PACE: {len(lines)} records averaging {mean_reason_len} chars/reason "
            f"in {total_span_s:.3f}s ({total_span_s / len(lines):.2f}s/item)"
        )
    if abs((total_span_s + 0.001) - round(total_span_s + 0.001)) < 1e-6 and round(total_span_s + 0.001) % 60 == 0:
        warnings.append(
            f"PROVENANCE_EXACT_WINDOW_MINUS_1MS: total_span_seconds={total_span_s:.3f}s "
            f"({int(round(total_span_s + 0.001)) // 60}m - 1ms)"
        )

    all_summaries.sort(key=lambda r: r["sequence"])

    return {
        "submission_path": str(submission_path),
        "submission_sha256": sub_sha,
        "line_count": len(lines),
        "unique_claims": len(latest_by_claim),
        "revisions_count": sum(1 for v in claim_occ.values() if v > 1),
        "head_sha256": prev_sha,
        "cryptographic_and_schema_pass": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "reviewers": dict(reviewers),
        "mean_reason_chars": mean_reason_len,
        "timing": {
            "first_time": timestamps[0].isoformat() if timestamps else None,
            "last_time": timestamps[-1].isoformat() if timestamps else None,
            "total_span_seconds": round(total_span_s, 3),
            "min_delta_s": round(min(deltas_s), 3) if deltas_s else None,
            "max_delta_s": round(max(deltas_s), 3) if deltas_s else None,
            "mean_delta_s": round(sum(deltas_s) / len(deltas_s), 3) if deltas_s else None,
            "le_1s": le_1s,
            "le_5s": le_5s,
            "gt_30s": gt_30s,
            "gt_60s": gt_60s,
            "per_group": per_group_timing,
            "group_jumps": group_jumps,
        },
        "group_actions": {g: dict(group_actions[g]) for g in ("exception", "mixed", "repeat", "verbatim")},
        "review_count": len(review_cases),
        "review_cases": review_cases,
        "q7_non_asserted_count": len(q7_non_asserted),
        "q7_non_asserted": q7_non_asserted,
        "non_first_occurrence_spans_count": len(non_first_occurrence_spans),
        "non_first_occurrence_spans": non_first_occurrence_spans,
        "ambiguous_verbatim_spans_count": len(ambiguous_verbatim_spans),
        "ambiguous_verbatim_spans": ambiguous_verbatim_spans,
        "entity_missing_in_quote_count": len(entity_missing_in_quote),
        "entity_missing_in_quote": entity_missing_in_quote,
        "long_quotes_gt_500_count": len(long_quotes_gt_500),
        "all_cases": all_summaries,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify an S49-RESIDUAL-402-v1 review JSONL submission.")
    parser.add_argument("submission", type=Path)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    res = verify_submission(args.submission)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Submission SHA-256: {res['submission_sha256']}")
    print(f"Lines: {res['line_count']} | Unique: {res['unique_claims']} | Revisions: {res['revisions_count']}")
    print(f"Crypto & Schema PASS: {res['cryptographic_and_schema_pass']} (errors={len(res['errors'])})")
    for e in res["errors"][:20]:
        print(f"  ERROR: {e}")
    for w in res["warnings"]:
        print(f"  WARN: {w}")
    print(f"Reviewers: {res['reviewers']} | Mean reason chars: {res['mean_reason_chars']}")
    print(f"Timing: {res['timing']}")
    print("Group actions:")
    for g, cnts in res["group_actions"].items():
        print(f"  {g}: {cnts}")
    print(f"REVIEW cases: {res['review_count']}")
    print(f"PROPOSE_SPAN Q7 non-ASSERTED: {res['q7_non_asserted_count']}")
    print(f"PROPOSE_SPAN non-first occurrence: {res['non_first_occurrence_spans_count']}")
    print(f"PROPOSE_SPAN ambiguous verbatim (count>1): {res['ambiguous_verbatim_spans_count']}")
    print(f"PROPOSE_SPAN subject/object string absent from quote: {res['entity_missing_in_quote_count']}")
    print(f"PROPOSE_SPAN long quotes (>500 chars): {res['long_quotes_gt_500_count']}")
    return 0 if res["cryptographic_and_schema_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
