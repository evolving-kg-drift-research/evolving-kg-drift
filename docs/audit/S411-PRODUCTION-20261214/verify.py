"""Independent read-only verifier for Stage 4.11 Production outputs."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline import stage411_production as s411  # noqa: E402
from kg_pipeline.contracts import TABLE_SCHEMAS  # noqa: E402
from kg_pipeline.hashing import sha256_file, sha256_text  # noqa: E402

PROD_DIR = ROOT / "outputs/m1_s411_production_20261214"
RECEIPT_PATH = Path(__file__).with_name("replay_receipt.json")


def _require(ok: bool, msg: str) -> None:
    if not ok:
        raise AssertionError(msg)


def verify() -> dict[str, Any]:
    _require(PROD_DIR.is_dir(), f"Missing Production dir: {PROD_DIR}")
    _require(not (PROD_DIR / "fact_versions.parquet").exists(), "Stage 4.12 leakage: fact_versions.parquet exists")
    _require(not (PROD_DIR / "kg_events.parquet").exists(), "Stage 4.12 leakage: kg_events.parquet exists")

    manifest = json.loads((PROD_DIR / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((PROD_DIR / "summary.json").read_text(encoding="utf-8"))
    _require(manifest["mode"] == "production" and summary["mode"] == "production", "Mode must be production")

    # 1. Verify all manifest artifact hashes match files on disk
    for fname, expected_sha in manifest["artifacts"]["hashes"].items():
        actual_sha = sha256_file(PROD_DIR / fname)
        _require(actual_sha == expected_sha, f"Manifest hash mismatch on {fname}: {actual_sha} != {expected_sha}")

    # 2. Verify upstream pinned inputs remain untouched
    pinned_files = {
        "s46_include_queue": s411.S46_QUEUE,
        "s49_verified_handoff": s411.S49_HANDOFF,
        "s410_claims_temporal": s411.S410_DIR / "claims_temporal.parquet",
        "s410_evidence_time_provenance": s411.S410_DIR / "evidence_time_provenance.parquet",
        "s410_source_audit": s411.S410_DIR / "source_audit.json",
        "role_scope_py": s411.ROLE_SCOPE_PATH,
        "ontology_yaml": s411.ONTOLOGY_PATH,
    }
    for key, path in pinned_files.items():
        _require(sha256_file(path) == s411.PINNED_INPUT_SHA256[key], f"Upstream input modified: {key}")

    # 3. Verify exact PyArrow schemas (0 pa.null() columns)
    dec_path = PROD_DIR / "adjudication_decisions.parquet"
    enr_path = PROD_DIR / "stage411_claim_adjudication_enriched.parquet"
    dec_sc = pq.read_schema(dec_path)
    enr_sc = pq.read_schema(enr_path)
    _require(
        [(f.name, str(f.type)) for f in dec_sc] == [(f.name, str(f.type)) for f in TABLE_SCHEMAS["adjudication_decisions"]],
        "adjudication_decisions schema mismatch",
    )
    _require(
        [(f.name, str(f.type), f.nullable) for f in enr_sc]
        == [(f.name, str(f.type), f.nullable) for f in s411.STAGE411_ENRICHED_SCHEMA],
        "stage411_claim_adjudication_enriched schema mismatch",
    )
    _require(not any(pa.types.is_null(f.type) for f in enr_sc), "Enriched parquet has pa.null() column")

    # 4. Read all 4 Production tables and check 1-1 claim bijection with Stage 4.9 and Stage 4.10
    dec_rows = pq.read_table(dec_path).to_pylist()
    enr_rows = pq.read_table(enr_path).to_pylist()
    non_ass_rows = [
        json.loads(line) for line in (PROD_DIR / "non_asserted_claims.jsonl").read_bytes().splitlines() if line.strip()
    ]
    pend_rows = [
        json.loads(line) for line in (PROD_DIR / "pending_review_claims.jsonl").read_bytes().splitlines() if line.strip()
    ]
    s410_cids = set(pq.read_table(s411.S410_DIR / "claims_temporal.parquet", columns=["claim_id"]).column(0).to_pylist())
    dec_cids = {r["claim_id"] for r in dec_rows}
    enr_cids = {r["claim_id"] for r in enr_rows}
    _require(len(dec_rows) == len(enr_rows) == len(s410_cids) == 11209, "Claim count mismatch")
    _require(dec_cids == enr_cids == s410_cids, "1-1 claim_id bijection failed")

    # 5. Exhaustive 11,209/11,209 span check against body_workspace
    s46_rows = [json.loads(line) for line in s411.S46_QUEUE.read_bytes().splitlines() if line.strip()]
    body_by_aid: dict[str, str] = {}
    for q in s46_rows:
        aid = str(q["body_variant_id"])
        txt = (s411.BODY_DIR / str(q["body_file"])).read_text(encoding="utf-8")
        _require(sha256_text(txt) == str(q["body_text_sha256"]), f"Body SHA mismatch on {aid}")
        body_by_aid[aid] = txt
    _require(len(body_by_aid) == 3126, f"Expected 3126 bodies, got {len(body_by_aid)}")

    for r in enr_rows:
        body = body_by_aid[r["body_variant_id"]]
        s, e = r["evidence_span_start"], r["evidence_span_end"]
        _require(type(s) is int and type(e) is int and 0 <= s < e <= len(body), f"Invalid span on {r['claim_id']}")
        _require(sha256_text(body[s:e]) == r["evidence_text_hash"], f"Span hash mismatch on {r['claim_id']}")

    for r in non_ass_rows + pend_rows:
        body = body_by_aid[r["body_variant_id"]]
        s, e = r["evidence_span_start"], r["evidence_span_end"]
        _require(type(s) is int and type(e) is int and 0 <= s < e <= len(body), f"Invalid JSONL span on {r['claim_id']}")
        _require(body[s:e] == r["evidence_quote"], f"JSONL span text mismatch on {r['claim_id']}")

    # 6. Verify M1-S417-003 provenance, Q7, D14 counts, and semantic hash
    prov = s411.check_provenance_contract_m1_s417_003(enr_rows)
    _require(prov["status"] == "PASS", f"Provenance check failed: {prov}")
    _require(prov["manual_claims_with_decision_id"] == 217 and prov["v5_claims_with_cache_key"] == 10992, "Origin count mismatch")

    c_opt2 = Counter(r["option2_decision"] for r in enr_rows)
    c_opt1 = Counter(r["option1_decision"] for r in enr_rows)
    _require(
        dict(c_opt2)
        == {"POLICY_AUTO_ACCEPT": 10783, "PENDING_REVIEW": 190, "NON_ASSERTED_NEGATED": 118, "NON_ASSERTED_HEDGED": 98, "QUARANTINED": 20},
        f"Unexpected Option 2 counts: {dict(c_opt2)}",
    )
    _require(
        dict(c_opt1) == {"POLICY_AUTO_ACCEPT": 10973, "NON_ASSERTED_NEGATED": 118, "NON_ASSERTED_HEDGED": 98, "QUARANTINED": 20},
        f"Unexpected Option 1 counts: {dict(c_opt1)}",
    )
    _require(len(non_ass_rows) == 216 and len(pend_rows) == 190, "JSONL row count mismatch")
    tier_counts = Counter(r["role_scope_tier"] for r in pend_rows)
    _require(dict(tier_counts) == {1: 93, 2: 97}, f"Unexpected pending tier counts: {dict(tier_counts)}")

    recomputed = s411.compute_stage411_semantic_hashes({
        "adjudication_decisions": dec_rows,
        "enriched_rows": enr_rows,
        "non_asserted_claims": non_ass_rows,
        "pending_review_claims": pend_rows,
    })
    _require(recomputed["overall_semantic_sha256"] == manifest["semantic_sha256"], "Recomputed semantic_sha256 mismatch")

    if RECEIPT_PATH.is_file():
        receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
        _require(receipt["overall_semantic_sha256"] == manifest["semantic_sha256"], "Replay receipt semantic_sha256 mismatch")
        _require(receipt["diff_ts_invariant_files_byte_match"] is True, "Replay diff_ts failed")
        _require(receipt["same_ts_all_files_byte_match"] is True, "Replay same_ts failed")

    return {
        "status": "PASS",
        "articles_verified": len(body_by_aid),
        "claims_verified": len(enr_rows),
        "spans_exhaustively_verified": len(enr_rows),
        "non_asserted_verified": len(non_ass_rows),
        "pending_review_verified": len(pend_rows),
        "overall_semantic_sha256": recomputed["overall_semantic_sha256"],
        "replay_receipt_checked": RECEIPT_PATH.is_file(),
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True))
