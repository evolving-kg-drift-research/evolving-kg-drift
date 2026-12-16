"""Append-only recording of final 3 ROUND02A approvals (02A-01, 02A-08, 02A-11).

Preserves the exact historical prefix of decisions/decision_log.jsonl and leaves
decisions/s49_round02a_20261213.jsonl untouched.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import canonical_json, sha256_file, sha256_json, sha256_text  # noqa: E402

DECISION_LOG = ROOT / "decisions/decision_log.jsonl"
PARTIAL_LEDGER = ROOT / "decisions/s49_round02a_20261213.jsonl"
FINAL3_LEDGER = ROOT / "decisions/s49_round02a_final3_20261213.jsonl"
PROPOSALS = ROOT / "docs/audit/S49-ROUND02A-20261212/proposals.jsonl"
QUEUE = ROOT / "outputs/m1_s49_b5_triage_20261213/queue.csv"
A1_HANDOFF = ROOT / "outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl"
S46_QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"

EXPECTED_PREFIX_SHA = "a1190551d766005874bef5e9ebe931b6f25e4e080110150088b116df9ed69673"
EXPECTED_PARTIAL_SHA = "cb5c91e144ac7616f74fcfc0e6043411cedc4a472b1869847904da71076b61fb"
EXPECTED_PROPOSALS_SHA = "05f0c4ad36ff6c47759f93ef1c81eda11e310c46385c454b94db838b948916d5"
EXPECTED_QUEUE_SHA = "ced003140f23f06bc648817877058fefb45d39f102d1c0f2d23eab2558fb5bbb"
MANUAL = "manual_review_a1_v1"

TARGET_CASES: dict[str, dict[str, str]] = {
    "02A-01": {
        "reason": "narrow_span_works_at_affiliation_v1",
        "rationale": (
            "Approved span [3840, 3876) 'Chuyên gia Mark Gurman của Bloomberg' directly attaches "
            "professional role to Bloomberg and isolates away unrelated negation/rumor clauses in "
            "the full sentence. Governed by s49_works_at_affiliation_guideline_v1 (3 CHECKED "
            "precedents for Mark Gurman -> Bloomberg)."
        ),
    },
    "02A-08": {
        "reason": "verbatim_span_integrated_into_effective",
        "rationale": (
            "Approved verbatim span [3862, 3979) establishes current ('hiện nay') ChatGPT -> Siri "
            "integration ('dùng Siri làm trung gian', contrasted with Gemini 'trong tương lai'). "
            "Consistent with 425 empty-attribute integrated_into claims and 11/11 ChatGPT -> Siri "
            "(AI_Model -> Software) CHECKED claims; no hidden Stage 4.10 attribute required."
        ),
    },
    "02A-11": {
        "reason": "verbatim_span_is_ceo_of_regular_current",
        "rationale": (
            "Approved verbatim span [714, 748) 'CEO mới của Intel - ông Lip-Bu Tan' isolates away "
            "unrelated leak/ranking clauses and preserves REGULAR/current with valid_from=null. "
            "Consistent with 3/3 Lip-Bu Tan -> Intel and 1,335/1,375 is_CEO_of CHECKED claims."
        ),
    },
}


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    require(not FINAL3_LEDGER.exists(), f"Already exists: {FINAL3_LEDGER}")
    raw_log = DECISION_LOG.read_bytes()
    require(raw_log.endswith(b"\n"), "decision_log.jsonl must end with newline")
    prefix_sha = hashlib.sha256(raw_log).hexdigest()
    require(prefix_sha == EXPECTED_PREFIX_SHA, f"Unexpected decision_log prefix SHA: {prefix_sha}")
    require(sha256_file(PARTIAL_LEDGER) == EXPECTED_PARTIAL_SHA, "Partial ledger changed")
    require(sha256_file(PROPOSALS) == EXPECTED_PROPOSALS_SHA, "Proposals changed")
    require(sha256_file(QUEUE) == EXPECTED_QUEUE_SHA, "Queue changed")

    proposals = {r["case_id"]: r for r in load_jsonl(PROPOSALS)}
    partial = load_jsonl(PARTIAL_LEDGER)
    partial_cases = {r["case_id"] for r in partial}
    require(len(partial) == 27 and set(proposals) - partial_cases == set(TARGET_CASES), "Case set mismatch")

    with QUEUE.open(encoding="utf-8") as f:
        queue = {r["claim_id"]: r for r in csv.DictReader(f)}
    require(len(queue) == 1073, "Queue count mismatch")

    s46_articles = {r["body_variant_id"]: r for r in load_jsonl(S46_QUEUE)}
    a1_records = {r["body_variant_id"]: r for r in load_jsonl(A1_HANDOFF)}
    require(len(s46_articles) == 3126 and len(a1_records) == 3126, "A1/S46 count mismatch")

    tz_vn = timezone.utc
    now_iso = datetime.now(tz_vn).astimezone().isoformat()
    review_id = "s49_round02a_final_20261213"

    rows_out: list[dict] = []
    for case_id in sorted(TARGET_CASES):
        p = proposals[case_id]
        r2 = p["r2"]
        aid = r2["body_variant_id"]
        cid = p["claim_id"]
        ordinal = int(r2["ordinal"])
        raw_rec = a1_records[aid]
        raw_claim = raw_rec["claims"][ordinal]
        body = (WORKSPACE / s46_articles[aid]["body_file"]).read_text(encoding="utf-8")

        require(sha256_text(body) == p["body_text_sha256"] == raw_rec["body_text_sha256"], f"Body hash {case_id}")
        require(sha256_json(raw_claim) == r2["claim_sha256"] == queue[cid]["claim_sha256"], f"Claim hash {case_id}")

        ex = p["excerpt"]
        start, end = int(ex["start"]), int(ex["end"])
        snippet = body[start:end]
        require(ex["role"] == "PROPOSED_SPAN", f"Role {case_id}")
        require(snippet == ex["text"] and body.count(snippet) == 1, f"Span uniqueness {case_id}")
        require(sha256_text(snippet) == ex["sha256"], f"Span hash {case_id}")

        suffix = case_id.split("-")[1]
        decision_id = f"{review_id}_{suffix}"
        replacement_claim = {
            "assertion_status": "ASSERTED",
            "attributes": raw_claim.get("attributes", {}),
            "claim_id": f"{aid}-{case_id}-repair-v1",
            "evidence_quote": snippet,
            "evidence_span_end": end,
            "evidence_span_start": start,
            "evidence_text_hash": ex["sha256"],
            "extractor_version": MANUAL,
            "is_negative": False,
            "is_speculative": False,
            "object": raw_claim["object"],
            "object_type": raw_claim["object_type"],
            "relation_id": raw_claim["relation_id"],
            "span_verified": True,
            "strict_ontology_valid": True,
            "subject": raw_claim["subject"],
            "subject_type": raw_claim["subject_type"],
        }
        replacement = {
            "body_variant_id": aid,
            "claims": [replacement_claim],
            "decision_id": decision_id,
            "extractor_version": MANUAL,
        }
        row = {
            "action": "REPAIR_SPAN",
            "article": aid,
            "body_sha256": p["body_text_sha256"],
            "case_id": case_id,
            "claim_id": cid,
            "decision_id": decision_id,
            "end": end,
            "excerpt_role": "PROPOSED_SPAN",
            "excerpt_sha256": ex["sha256"],
            "ordinal": ordinal,
            "original_cache_key": raw_rec["cache_key"],
            "original_sha256": r2["claim_sha256"],
            "proposal_sha256": EXPECTED_PROPOSALS_SHA,
            "rationale": TARGET_CASES[case_id]["rationale"],
            "reason": TARGET_CASES[case_id]["reason"],
            "recorded_at": now_iso,
            "replacement": replacement,
            "replacement_sha256": sha256_json(replacement),
            "review_id": review_id,
            "reviewer": "project_owner_via_chat",
            "source": p["source_id"],
            "start": start,
        }
        rows_out.append(row)

    ledger_text = "".join(canonical_json(r) + "\n" for r in rows_out)
    with FINAL3_LEDGER.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(ledger_text)
    ledger_sha = sha256_file(FINAL3_LEDGER)

    policy_entry = {
        "authority": (
            "Project owner explicitly confirmed approval of 02A-01, 02A-08, and 02A-11 in chat, "
            "completing ROUND02A 30/30."
        ),
        "date_real": now_iso,
        "decision_id": review_id,
        "depends_on": ["s49_round02a_partial_20261213"],
        "ledger": "decisions/s49_round02a_final3_20261213.jsonl",
        "ledger_sha256": ledger_sha,
        "partial_ledger": "decisions/s49_round02a_20261213.jsonl",
        "partial_ledger_sha256": EXPECTED_PARTIAL_SHA,
        "pending": [],
        "prefix_sha256": prefix_sha,
        "remaining_review_required": 1043,
        "repaired": ["02A-01", "02A-08", "02A-11"],
        "round02a_summary": {"pending": 0, "quarantined": 26, "repaired": 4, "total": 30},
        "scope": (
            "Stage 4.9 ROUND02A completion only (30/30 dispositions recorded). No A1 handoff "
            "overwrite, no Stage 4.10 authorization, Stage 4.9 remains EXECUTED (not VERIFIED)."
        ),
        "status": "APPROVED_ROUND02A_COMPLETE",
        "works_at_guideline": {
            "applied_immediately_to": ["02A-01", "open_REVIEW_REQUIRED_queue_1043"],
            "checked_consistency_check": "Scheduled prior to Stage 4.9 VERIFIED; does not block ROUND02A closure.",
            "exclusions": [
                "source_attribution_only",
                "guest_or_interviewee_mention",
                "ambiguous_possession",
                "negated_or_speculative_role",
            ],
            "id": "s49_works_at_affiliation_guideline_v1",
            "rule": (
                "Non-CEO professional role directly and unambiguously attached to an organization "
                "in verbatim text supports works_at; do not infer employment contract or tenure."
            ),
        },
    }
    with DECISION_LOG.open("ab") as handle:
        handle.write((canonical_json(policy_entry) + "\n").encode("utf-8"))

    print("Recorded", len(rows_out), "final ROUND02A approvals.")
    print("FINAL3_LEDGER_SHA256:", ledger_sha)
    print("DECISION_LOG_NEW_SHA256:", sha256_file(DECISION_LOG))


if __name__ == "__main__":
    main()
