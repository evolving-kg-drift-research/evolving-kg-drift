"""Independent read-only verification of complete ROUND02A 30/30 closure.

Verifies both the historical 27-claim ledger (s49_round02a_20261213.jsonl) and the
append-only 3-claim final ledger (s49_round02a_final3_20261213.jsonl), checking
exact prefix SHA-256 preservation, A1 immutability, verbatim spans, ontology rules,
Q7 assertion flags, and residual count == 1,043.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import sha256_file, sha256_json, sha256_text  # noqa: E402

DECISION_LOG = ROOT / "decisions/decision_log.jsonl"
PARTIAL_LEDGER = ROOT / "decisions/s49_round02a_20261213.jsonl"
FINAL3_LEDGER = ROOT / "decisions/s49_round02a_final3_20261213.jsonl"
PROPOSALS = ROOT / "docs/audit/S49-ROUND02A-20261212/proposals.jsonl"
QUEUE = ROOT / "outputs/m1_s49_b5_triage_20261213/queue.csv"
A1_HANDOFF = ROOT / "outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl"
S46_QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
MANUAL = "manual_review_a1_v1"


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify() -> dict[str, object]:
    lines = DECISION_LOG.read_bytes().splitlines(keepends=True)
    idx_partial, = [
        i for i, raw in enumerate(lines)
        if raw.strip() and json.loads(raw).get("decision_id") == "s49_round02a_partial_20261213"
    ]
    idx_final, = [
        i for i, raw in enumerate(lines)
        if raw.strip() and json.loads(raw).get("decision_id") == "s49_round02a_final_20261213"
    ]
    require(idx_final > idx_partial, "Ordering violated")

    partial_policy = json.loads(lines[idx_partial])
    final_policy = json.loads(lines[idx_final])

    require(
        hashlib.sha256(b"".join(lines[:idx_partial])).hexdigest() == partial_policy["prefix_sha256"],
        "Partial prefix hash mismatch",
    )
    require(
        hashlib.sha256(b"".join(lines[:idx_final])).hexdigest() == final_policy["prefix_sha256"],
        "Final prefix hash mismatch",
    )
    require(sha256_file(PARTIAL_LEDGER) == partial_policy["ledger_sha256"] == final_policy["partial_ledger_sha256"],
            "Partial ledger hash mismatch")
    require(sha256_file(FINAL3_LEDGER) == final_policy["ledger_sha256"], "Final3 ledger hash mismatch")
    require(final_policy["status"] == "APPROVED_ROUND02A_COMPLETE" and final_policy["pending"] == [], "Status")

    proposals = {r["case_id"]: r for r in load_jsonl(PROPOSALS)}
    with QUEUE.open(encoding="utf-8") as f:
        queue = {r["claim_id"]: r for r in csv.DictReader(f)}
    require(len(proposals) == 30 and len(queue) == 1073, "Base counts")

    s46_articles = {r["body_variant_id"]: r for r in load_jsonl(S46_QUEUE)}
    a1_records = {r["body_variant_id"]: r for r in load_jsonl(A1_HANDOFF)}

    partial_rows = load_jsonl(PARTIAL_LEDGER)
    final_rows = load_jsonl(FINAL3_LEDGER)
    all_rows = partial_rows + final_rows
    require(len(partial_rows) == 27 and len(final_rows) == 3 and len(all_rows) == 30, "Row counts")
    require({r["case_id"] for r in all_rows} == set(proposals), "Missing ROUND02A cases")
    require(len({r["claim_id"] for r in all_rows}) == 30, "Duplicate claim_id")
    require(len({r["decision_id"] for r in all_rows}) == 30, "Duplicate decision_id")

    for row in final_rows:
        cid = row["claim_id"]
        case_id = row["case_id"]
        p = proposals[case_id]
        aid = row["article"]
        raw_rec = a1_records[aid]
        raw_claim = raw_rec["claims"][row["ordinal"]]
        body = (WORKSPACE / s46_articles[aid]["body_file"]).read_text(encoding="utf-8")

        require(cid == p["claim_id"] and row["review_id"] == final_policy["decision_id"], cid)
        require(sha256_json(raw_claim) == row["original_sha256"] == queue[cid]["claim_sha256"], cid)
        require(sha256_text(body) == row["body_sha256"] == p["body_text_sha256"], cid)
        require(raw_rec["cache_key"] == row["original_cache_key"], cid)

        excerpt = body[row["start"]:row["end"]]
        require(excerpt == p["excerpt"]["text"] and body.count(excerpt) == 1, cid)
        require(sha256_text(excerpt) == row["excerpt_sha256"], cid)

        rec = row["replacement"]
        claim, = rec["claims"]
        require(row["action"] == "REPAIR_SPAN" and sha256_json(rec) == row["replacement_sha256"], cid)
        require(rec["decision_id"] == row["decision_id"] and rec["body_variant_id"] == aid, cid)
        require(not rec.get("cache_key") and rec["extractor_version"] == MANUAL, cid)
        require(claim["claim_id"] != cid and claim["evidence_quote"] == excerpt, cid)
        require(claim["evidence_span_start"] == row["start"] and claim["evidence_span_end"] == row["end"], cid)
        require(claim["evidence_text_hash"] == row["excerpt_sha256"], cid)
        require((claim["assertion_status"], claim["is_negative"], claim["is_speculative"]) == ("ASSERTED", False, False),
                cid)
        for field in ("subject", "object", "subject_type", "object_type", "relation_id", "attributes"):
            require(raw_claim.get(field, {}) == claim[field], f"{cid}:{field}")

    closed_ids = {r["claim_id"] for r in all_rows}
    remaining = {k: v for k, v in queue.items() if k not in closed_ids}
    require(len(remaining) == 1043, f"Expected 1043 remaining, got {len(remaining)}")
    require(sum(v["group"] == "02A" for v in remaining.values()) == 0, "Open 02A claims remain")

    actions = Counter(r["action"] for r in all_rows)
    summary = {
        "round02a_closed": len(all_rows),
        "actions": dict(actions),
        "remaining_review_required": len(remaining),
        "partial_ledger_sha256": sha256_file(PARTIAL_LEDGER),
        "final3_ledger_sha256": sha256_file(FINAL3_LEDGER),
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return summary


if __name__ == "__main__":
    verify()
