"""Independent read-only verification of S49-STRUCT-v1 641-claim closure and 402 residual queue."""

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

from kg_pipeline.entity_map_v2 import canonical_key, entity_id_v2  # noqa: E402
from kg_pipeline.hashing import sha256_file, sha256_json, sha256_text  # noqa: E402
from kg_pipeline.stage_4_10_exact_span_and_er import normalize_surface  # noqa: E402
from kg_pipeline.stage_4_10_to_4_16_bridge import load_ontology_v2_rules, validate_claim_ontology_v2  # noqa: E402

DECISION_LOG = ROOT / "decisions/decision_log.jsonl"
PARTIAL_LEDGER = ROOT / "decisions/s49_round02a_20261213.jsonl"
FINAL3_LEDGER = ROOT / "decisions/s49_round02a_final3_20261213.jsonl"
STRUCT_LEDGER = ROOT / "decisions/s49_struct_v1_641_20261213.jsonl"
QUEUE_CSV = ROOT / "outputs/m1_s49_b5_triage_20261213/queue.csv"
STRUCT_641_CSV = ROOT / "outputs/m1_s49_struct_v1_audit_20261213/structural_641_full.csv"
A1_HANDOFF = ROOT / "outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl"
S46_QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
ONTOLOGY_YAML = ROOT / "config/ontology.yaml"
OUT_DIR = ROOT / "outputs/m1_s49_struct_v1_final_20261213"


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify() -> dict[str, object]:
    lines = DECISION_LOG.read_bytes().splitlines(keepends=True)
    idx_r2a_final, = [
        i for i, raw in enumerate(lines)
        if raw.strip() and json.loads(raw).get("decision_id") == "s49_round02a_final_20261213"
    ]
    idx_struct, = [
        i for i, raw in enumerate(lines)
        if raw.strip() and json.loads(raw).get("decision_id") == "s49_struct_v1_641_20261213"
    ]
    require(idx_struct > idx_r2a_final, "Decision log ordering violated")

    struct_policy = json.loads(lines[idx_struct])
    require(
        hashlib.sha256(b"".join(lines[:idx_struct])).hexdigest() == struct_policy["prefix_sha256"],
        "Prefix SHA-256 mismatch on s49_struct_v1_641_20261213",
    )
    require(struct_policy["status"] == "APPROVED_S49_STRUCT_V1_COMPLETE", "Unexpected policy status")
    require(sha256_file(STRUCT_LEDGER) == struct_policy["ledger_sha256"], "Struct ledger SHA-256 mismatch")

    preaudit_record = OUT_DIR / "assisted_preaudit_225_verified.json"
    require(
        sha256_file(preaudit_record) == struct_policy["assisted_preaudit"]["in_repo_verified_record_sha256"],
        "Pre-audit verified record SHA-256 mismatch",
    )

    partial_rows = load_jsonl(PARTIAL_LEDGER)
    final3_rows = load_jsonl(FINAL3_LEDGER)
    struct_rows = load_jsonl(STRUCT_LEDGER)
    require(len(partial_rows) == 27 and len(final3_rows) == 3 and len(struct_rows) == 641, "Ledger row counts mismatch")

    r2a_ids = {r["claim_id"] for r in partial_rows + final3_rows}
    struct_ids = {r["claim_id"] for r in struct_rows}
    require(len(r2a_ids) == 30 and len(struct_ids) == 641 and not (r2a_ids & struct_ids), "Claim ID overlap or duplicate")
    require(len({r["decision_id"] for r in struct_rows}) == 641, "Duplicate decision_id in struct ledger")

    with QUEUE_CSV.open(encoding="utf-8") as f:
        queue = {r["claim_id"]: r for r in csv.DictReader(f)}
    require(len(queue) == 1073, "queue.csv count mismatch")

    with STRUCT_641_CSV.open(encoding="utf-8") as f:
        ref_641 = {r["claim_id"]: r for r in csv.DictReader(f)}
    require(set(ref_641) == struct_ids, "Mismatch against structural_641_full.csv")

    s46_articles = {r["body_variant_id"]: r for r in load_jsonl(S46_QUEUE)}
    a1_records = {r["body_variant_id"]: r for r in load_jsonl(A1_HANDOFF)}
    ont_rules = load_ontology_v2_rules(ONTOLOGY_YAML)

    body_cache: dict[str, tuple[str, str]] = {}
    reason_counts: Counter[str] = Counter()
    group_counts: Counter[str] = Counter()
    errata_count = 0

    for row in struct_rows:
        cid = row["claim_id"]
        aid = row["article"]
        raw_rec = a1_records[aid]
        raw_claim = raw_rec["claims"][row["ordinal"]]

        if aid not in body_cache:
            btext = (WORKSPACE / s46_articles[aid]["body_file"]).read_text(encoding="utf-8")
            body_cache[aid] = (btext, sha256_text(btext))
        btext, bsha = body_cache[aid]

        require(row["action"] == "QUARANTINE" and row["review_id"] == "s49_struct_v1_641_20261213", cid)
        require(row["body_sha256"] == bsha == raw_rec["body_text_sha256"], cid)
        require(row["original_sha256"] == sha256_json(raw_claim) == queue[cid]["claim_sha256"], cid)
        require(row["original_cache_key"] == raw_rec["cache_key"], cid)
        require(row["group"] == ref_641[cid]["group"] and row["audit_scope"] == ref_641[cid]["audit_scope"], cid)

        snippet = btext[row["start"] : row["end"]]
        require(snippet == raw_claim["evidence_quote"] and btext.count(snippet) == 1, cid)
        require(sha256_text(snippet) == row["excerpt_sha256"] and row["excerpt_role"] == "CONTEXT_ONLY", cid)

        ont_err = validate_claim_ontology_v2(raw_claim, ont_rules)
        s_norm = normalize_surface(str(raw_claim.get("subject") or ""))
        o_norm = normalize_surface(str(raw_claim.get("object") or ""))
        s_key = canonical_key(str(raw_claim.get("subject") or ""))
        o_key = canonical_key(str(raw_claim.get("object") or ""))
        ent_same = bool(s_key and o_key and entity_id_v2(s_key) == entity_id_v2(o_key))

        if row["group"] == "domain":
            require(ont_err == "ONTOLOGY_DOMAIN_RANGE_MISMATCH" and not ent_same, cid)
            require(row["reason"] == "QUARANTINE_ONTOLOGY_DOMAIN_RANGE_MISMATCH", cid)
        elif row["group"] == "both":
            require(ont_err == "ONTOLOGY_DOMAIN_RANGE_MISMATCH" and s_norm == o_norm and ent_same, cid)
            require(row["reason"] == "QUARANTINE_ONTOLOGY_AND_SELF_LOOP", cid)
        elif row["group"] == "loop":
            require(ont_err is None and s_norm == o_norm and ent_same and row["audit_scope"] == "IN_SAMPLE_225", cid)
            require(
                row["reason"] in {"QUARANTINE_SELF_LOOP_V5_ERROR", "QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY"},
                cid,
            )
        else:
            raise ValueError(f"Unexpected group on {cid}")

        if row["rationale_erratum"] is not None:
            errata_count += 1
        reason_counts[row["reason"]] += 1
        group_counts[row["group"]] += 1

    require(errata_count == 3, f"Expected 3 errata rows, got {errata_count}")
    require(dict(group_counts) == {"domain": 459, "loop": 77, "both": 105}, "Group counts mismatch")
    require(
        dict(reason_counts)
        == {
            "QUARANTINE_ONTOLOGY_DOMAIN_RANGE_MISMATCH": 459,
            "QUARANTINE_ONTOLOGY_AND_SELF_LOOP": 105,
            "QUARANTINE_SELF_LOOP_V5_ERROR": 62,
            "QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY": 15,
        },
        "Reason counts mismatch",
    )

    closed_all = r2a_ids | struct_ids
    remaining = [r for cid, r in queue.items() if cid not in closed_all]
    require(len(remaining) == 402, f"Expected 402 remaining, got {len(remaining)}")
    rem_groups = Counter(r["group"] for r in remaining)
    require(dict(rem_groups) == {"repeat": 192, "verbatim": 173, "mixed": 31, "exception": 6}, "Residual group mismatch")

    rem_csv = OUT_DIR / "remaining_402.csv"
    with rem_csv.open(encoding="utf-8") as f:
        rem_on_disk = list(csv.DictReader(f))
    require([r["claim_id"] for r in rem_on_disk] == [r["claim_id"] for r in remaining], "remaining_402.csv mismatch")

    summary = {
        "cumulative_closed": len(closed_all),
        "remaining_groups": dict(rem_groups),
        "remaining_review_required": len(remaining),
        "round02a_closed": len(r2a_ids),
        "struct_ledger_sha256": sha256_file(STRUCT_LEDGER),
        "struct_v1_closed": len(struct_ids),
        "struct_v1_reasons": dict(reason_counts),
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return summary


if __name__ == "__main__":
    verify()
