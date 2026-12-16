"""Read-only R3 blind submission verifier and D13b decision scorer.

Enforces s411_d13b_r3_thresholds_20261214 verbatim without mutating any ledger or artifact.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R3_DIR = ROOT / "outputs/m1_s411_r3_blind_20261214"
AUDIT_V3 = ROOT / "outputs/m1_s411_r2_20261214_v3/audit.jsonl"
FRAME_PATH = ROOT / "outputs/m1_s410_readiness_20261213_v2/works_at_frame.json"
LOCK_PATH = HERE / "r3_lock.json"

ALLOWED_ACTIONS = frozenset({
    "SUPPORTED",
    "UNSUPPORTED",
    "PAST_ROLE",
    "ACTIVE_TENURE_NOT_ESTABLISHED",
    "REVIEW",
})
TARGET_ACTIONS = frozenset({"PAST_ROLE", "ACTIVE_TENURE_NOT_ESTABLISHED"})

EXPECTED_SAMPLE_SHA = "10a9eeefe525afeaeeb116c36fd210f8439c2bfd61df95ee4d6dbc532589b8b3"
EXPECTED_LOCK_SHA = "a6feb27ad3039bbfb6fc5a4f90768595ee09e160860c5be6ec5bb77e16a7568f"
EXPECTED_AUDIT_SHA = "f93feba3940d506b87902ea94c5c06b5be791bbec77da13b56fb77b54567f9e3"
EXPECTED_FRAME_SHA = "48bd44886d2bbffa396ee4c97d2efab6a26d8e005dc6954a4bee5dbd0de04d9d"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def wilson_95(k: int, n: int) -> dict[str, float | int | None]:
    if n <= 0:
        return {"k": k, "n": n, "rate": None, "ci_low": None, "ci_high": None}
    z = 1.959963984540054
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n) / denom
    return {
        "k": k,
        "n": n,
        "rate": round(p, 6),
        "ci_low": round(max(0.0, center - half), 6),
        "ci_high": round(min(1.0, center + half), 6),
    }


def _parse_iso_aware(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        return None
    return dt


def evaluate_r3_submission(
    jsonl_lines: list[dict[str, Any]],
    *,
    sample_rows: list[dict[str, Any]],
    sample_sha256: str,
    strata_by_cid: dict[str, str],
    expected_quotas: dict[str, int],
) -> dict[str, Any]:
    """Verify append-only JSONL chain and evaluate exact D13b thresholds."""
    sample_by_cid = {str(r["claim_id"]): r for r in sample_rows}
    blocking_reasons: list[str] = []
    warnings: list[str] = []

    if len(sample_by_cid) != len(sample_rows):
        blocking_reasons.append("DUPLICATE_SAMPLE_CLAIM_ID")

    prev_sha: str | None = None
    latest_by_cid: dict[str, dict[str, Any]] = {}
    timestamps: list[datetime] = []
    reviewers: Counter[str] = Counter()

    for seq_idx, row in enumerate(jsonl_lines, start=1):
        if not isinstance(row, dict) or not isinstance(row.get("payload"), str) or not isinstance(row.get("sha256"), str):
            blocking_reasons.append(f"MALFORMED_ENVELOPE_AT_SEQ_{seq_idx}")
            continue
        payload_str = row["payload"]
        if sha256_bytes(payload_str.encode("utf-8")) != row["sha256"]:
            blocking_reasons.append(f"SHA256_MISMATCH_AT_SEQ_{seq_idx}")
            continue
        try:
            payload = json.loads(payload_str)
        except json.JSONDecodeError:
            blocking_reasons.append(f"INVALID_PAYLOAD_JSON_AT_SEQ_{seq_idx}")
            continue

        if payload.get("sequence") != seq_idx:
            blocking_reasons.append(f"SEQUENCE_MISMATCH_AT_SEQ_{seq_idx}")
        if payload.get("previous") != prev_sha:
            blocking_reasons.append(f"PREVIOUS_HASH_MISMATCH_AT_SEQ_{seq_idx}")
        prev_sha = row["sha256"]

        if payload.get("sample") != sample_sha256:
            blocking_reasons.append(f"SAMPLE_HASH_MISMATCH_AT_SEQ_{seq_idx}")
        cid = str(payload.get("claim_id") or "")
        srow = sample_by_cid.get(cid)
        if srow is None:
            blocking_reasons.append(f"UNKNOWN_CLAIM_ID_AT_SEQ_{seq_idx}:{cid}")
            continue
        if payload.get("quote_sha256") != srow.get("quote_sha256"):
            blocking_reasons.append(f"QUOTE_SHA256_MISMATCH_AT_SEQ_{seq_idx}:{cid}")
        action = payload.get("action")
        if action not in ALLOWED_ACTIONS:
            blocking_reasons.append(f"INVALID_ACTION_AT_SEQ_{seq_idx}:{action!r}")
        reviewer = str(payload.get("reviewer") or "").strip()
        reason = str(payload.get("reason") or "").strip()
        if not reviewer or not reason:
            blocking_reasons.append(f"EMPTY_REVIEWER_OR_REASON_AT_SEQ_{seq_idx}:{cid}")
        ts = _parse_iso_aware(payload.get("time"))
        if ts is None:
            blocking_reasons.append(f"INVALID_TIMESTAMP_AT_SEQ_{seq_idx}:{cid}")
        else:
            timestamps.append(ts)

        reviewers[reviewer] += 1
        latest_by_cid[cid] = payload

    missing = sorted(set(sample_by_cid) - set(latest_by_cid))
    if missing:
        blocking_reasons.append(f"MISSING_CLAIMS:{len(missing)}")

    review_open = sorted(cid for cid, p in latest_by_cid.items() if p.get("action") == "REVIEW")
    if review_open:
        blocking_reasons.append(f"OPEN_REVIEW_CLAIMS:{len(review_open)}")

    observed_quotas = Counter(strata_by_cid.get(cid, "UNKNOWN") for cid in sample_by_cid)
    if dict(observed_quotas) != dict(expected_quotas):
        blocking_reasons.append(f"QUOTA_MISMATCH:observed={dict(observed_quotas)},expected={dict(expected_quotas)}")

    if len(timestamps) >= 2:
        span_s = (max(timestamps) - min(timestamps)).total_seconds()
        pace_s = span_s / len(timestamps)
        if pace_s < 5.0:
            warnings.append(f"FAST_REVIEW_PACE: {len(timestamps)} rows in {span_s:.3f}s ({pace_s:.2f}s/row)")

    if blocking_reasons:
        return {
            "decision_id": "s411_d13b_r3_thresholds_20261214",
            "verdict": "BLOCKED",
            "blocking_reasons": blocking_reasons,
            "warnings": warnings,
            "rows_read": len(jsonl_lines),
            "unique_claims": len(latest_by_cid),
            "reviewers": dict(reviewers),
        }

    # Compute exact unweighted counts per stratum and per arm
    per_stratum: dict[str, dict[str, int]] = {}
    for st in sorted(expected_quotas):
        per_stratum[st] = {
            "n": 0,
            "SUPPORTED": 0,
            "PAST_ROLE": 0,
            "ACTIVE_TENURE_NOT_ESTABLISHED": 0,
            "TARGET": 0,
            "UNSUPPORTED": 0,
        }

    for cid, payload in latest_by_cid.items():
        st = strata_by_cid[cid]
        act = str(payload["action"])
        per_stratum[st]["n"] += 1
        per_stratum[st][act] += 1
        if act in TARGET_ACTIONS:
            per_stratum[st]["TARGET"] += 1

    tier2_strata = [st for st in per_stratum if st.startswith("2-")]
    tier0_strata = [st for st in per_stratum if st.startswith("0-")]
    tier0_out_ceo = [st for st in ("0-1", "0-2") if st in per_stratum]

    t2_n = sum(per_stratum[st]["n"] for st in tier2_strata)
    t2_sup = sum(per_stratum[st]["SUPPORTED"] for st in tier2_strata)
    t2_tgt = sum(per_stratum[st]["TARGET"] for st in tier2_strata)
    t2_unsup = sum(per_stratum[st]["UNSUPPORTED"] for st in tier2_strata)

    t0_n = sum(per_stratum[st]["n"] for st in tier0_strata)
    t0_tgt = sum(per_stratum[st]["TARGET"] for st in tier0_strata)
    t0_unsup = sum(per_stratum[st]["UNSUPPORTED"] for st in tier0_strata)

    t0_oc_n = sum(per_stratum[st]["n"] for st in tier0_out_ceo)
    t0_oc_tgt = sum(per_stratum[st]["TARGET"] for st in tier0_out_ceo)

    tier2_breaches: list[str] = []
    if t2_sup > 3:
        tier2_breaches.append(f"tier2_supported={t2_sup} > 3")
    if t2_tgt < 29:
        tier2_breaches.append(f"tier2_target={t2_tgt} < 29")

    tier0_breaches: list[str] = []
    if t0_tgt > 5:
        tier0_breaches.append(f"tier0_target={t0_tgt} > 5")
    if t0_oc_tgt > 2:
        tier0_breaches.append(f"tier0_outside_plus_ceo_target={t0_oc_tgt} > 2")

    if tier2_breaches:
        verdict = "FALLBACK_TIER1_ONLY"
    elif tier0_breaches:
        verdict = "ESCALATE"
    else:
        verdict = "PASS"

    return {
        "decision_id": "s411_d13b_r3_thresholds_20261214",
        "verdict": verdict,
        "tier2_breaches": tier2_breaches,
        "concurrent_tier0_breaches": tier0_breaches,
        "warnings": warnings,
        "rows_read": len(jsonl_lines),
        "unique_claims": len(latest_by_cid),
        "reviewers": dict(reviewers),
        "arms": {
            "tier2": {
                "n": t2_n,
                "supported": wilson_95(t2_sup, t2_n),
                "target": wilson_95(t2_tgt, t2_n),
                "unsupported_g2": wilson_95(t2_unsup, t2_n),
            },
            "tier0": {
                "n": t0_n,
                "target": wilson_95(t0_tgt, t0_n),
                "unsupported_g2": wilson_95(t0_unsup, t0_n),
                "outside_works_at_plus_ceo": wilson_95(t0_oc_tgt, t0_oc_n),
            },
        },
        "per_stratum": per_stratum,
    }


def load_pinned_r3_context() -> tuple[list[dict[str, Any]], str, dict[str, str], dict[str, int]]:
    if sha256_bytes(LOCK_PATH.read_bytes()) != EXPECTED_LOCK_SHA:
        raise ValueError("r3_lock.json SHA-256 mismatch")
    sample_bytes = (R3_DIR / "sample.json").read_bytes()
    if sha256_bytes(sample_bytes) != EXPECTED_SAMPLE_SHA:
        raise ValueError("R3 sample.json SHA-256 mismatch")
    audit_bytes = AUDIT_V3.read_bytes()
    if sha256_bytes(audit_bytes) != EXPECTED_AUDIT_SHA:
        raise ValueError("v3 audit.jsonl SHA-256 mismatch")
    frame_bytes = FRAME_PATH.read_bytes()
    if sha256_bytes(frame_bytes) != EXPECTED_FRAME_SHA:
        raise ValueError("works_at_frame.json SHA-256 mismatch")

    receipt = json.loads((R3_DIR / "receipt.json").read_bytes())
    sample_rows = json.loads(sample_bytes)
    frame_cids = {str(r["claim_id"]) for r in json.loads(frame_bytes)}
    sample_cids = {str(r["claim_id"]) for r in sample_rows}

    strata_by_cid: dict[str, str] = {}
    for line in audit_bytes.splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        cid = str(r["claim_id"])
        if cid not in sample_cids:
            continue
        h = 2 if r["relation"] == "is_CEO_of" else int(cid not in frame_cids)
        strata_by_cid[cid] = f"{r['tier']}-{h}"

    return sample_rows, EXPECTED_SAMPLE_SHA, strata_by_cid, dict(receipt["counts"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission", type=Path, required=True, help="Path to blind R3 review JSONL")
    args = parser.parse_args()
    sample_rows, sample_sha, strata_by_cid, expected_quotas = load_pinned_r3_context()
    lines = [
        json.loads(line)
        for line in args.submission.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = evaluate_r3_submission(
        lines,
        sample_rows=sample_rows,
        sample_sha256=sample_sha,
        strata_by_cid=strata_by_cid,
        expected_quotas=expected_quotas,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
