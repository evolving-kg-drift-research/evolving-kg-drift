"""Independent read-only verifier for Stage 4.12 Production outputs."""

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

from kg_pipeline import stage412_production as s412  # noqa: E402
from kg_pipeline.contracts import TABLE_SCHEMAS  # noqa: E402
from kg_pipeline.hashing import sha256_file  # noqa: E402

PROD_DIR = ROOT / "outputs/m1_s412_production_20261214"
RECEIPT_PATH = Path(__file__).with_name("replay_receipt.json")


def _require(ok: bool, msg: str) -> None:
    if not ok:
        raise AssertionError(msg)


def verify() -> dict[str, Any]:
    _require(PROD_DIR.is_dir(), f"Missing Production dir: {PROD_DIR}")
    _require(not (PROD_DIR / "kg_events.parquet").exists(), "Stage 4.15 leakage: kg_events.parquet exists")
    _require(not (PROD_DIR / "snapshots").exists(), "Stage 4.17 leakage: snapshots/ exists")

    manifest = json.loads((PROD_DIR / "manifest.json").read_text(encoding="utf-8"))
    store_manifest = json.loads((PROD_DIR / "fact_store_manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((PROD_DIR / "summary.json").read_text(encoding="utf-8"))
    _require(manifest["mode"] == "production" and summary["mode"] == "production", "Mode must be production")

    for fname, expected_sha in manifest["artifacts"]["hashes"].items():
        _require(sha256_file(PROD_DIR / fname) == expected_sha, f"Manifest hash mismatch on {fname}")
    for fname, expected_sha in store_manifest["table_hashes"].items():
        _require(sha256_file(PROD_DIR / fname) == expected_sha, f"Store manifest hash mismatch on {fname}")

    pinned_files = {
        "s411_enriched": s412.S411_DIR / "stage411_claim_adjudication_enriched.parquet",
        "s411_decisions": s412.S411_DIR / "adjudication_decisions.parquet",
        "s49_verified_handoff": s412.S49_HANDOFF,
    }
    for key, path in pinned_files.items():
        _require(sha256_file(path) == s412.PINNED_INPUT_SHA256[key], f"Upstream input modified: {key}")

    fv_path = PROD_DIR / "fact_versions.parquet"
    lin_path = PROD_DIR / "fact_version_lineage.parquet"
    em_path = PROD_DIR / "entity_mapping_versions.parquet"

    for p, expected in (
        (fv_path, TABLE_SCHEMAS["fact_versions"]),
        (lin_path, s412.FACT_VERSION_LINEAGE_SCHEMA),
        (em_path, TABLE_SCHEMAS["entity_mapping_versions"]),
    ):
        sc = pq.read_schema(p)
        _require(not any(pa.types.is_null(f.type) for f in sc), f"pa.null() column in {p.name}")
        _require(s412._schema_sig(sc) == s412._schema_sig(expected), f"Schema mismatch on {p.name}")

    fv_rows = pq.read_table(fv_path).to_pylist()
    lin_rows = pq.read_table(lin_path).to_pylist()
    em_rows = pq.read_table(em_path).to_pylist()

    s411_accepted = {
        r["claim_id"]
        for r in pq.read_table(pinned_files["s411_enriched"], columns=["claim_id", "option2_decision"]).to_pylist()
        if r["option2_decision"] == "POLICY_AUTO_ACCEPT"
    }
    lin_cids = {r["claim_id"] for r in lin_rows}
    _require(len(fv_rows) == len(lin_rows) == len(s411_accepted) == 10783, "FactVersion count mismatch")
    _require(lin_cids == s411_accepted, "1-1 claim_id bijection with Stage 4.11 POLICY_AUTO_ACCEPT failed")
    _require(all(r["supersedes_version_id"] is None for r in fv_rows), "D15 violation: non-null supersedes_version_id")
    rev_counts = Counter(r["revision_type"] for r in fv_rows)
    _require(dict(rev_counts) == {"FIRST_ASSERTION": 5918, "CORROBORATION": 4865}, f"Unexpected rev counts: {dict(rev_counts)}")

    recheck = s412.verify_stage412_in_memory({
        "fact_versions": fv_rows,
        "fact_version_lineage": lin_rows,
        "entity_mapping_versions": em_rows,
    })
    _require(recheck["status"] == "PASS", f"In-memory verification failed: {recheck}")
    smoke = recheck["in_memory_snapshot_smoke"]
    _require(smoke["projected_edges"] == 5269, f"Unexpected projected_edges: {smoke['projected_edges']}")
    _require(smoke["projected_support_rows"] == 9212, f"Unexpected support rows: {smoke['projected_support_rows']}")
    _require(smoke["exclusions_count"] == 1571, f"Unexpected exclusions: {smoke['exclusions_count']}")
    _require(smoke["is_CEO_of_edges"] == 0, f"Unexpected is_CEO_of_edges: {smoke['is_CEO_of_edges']}")

    recomputed = s412.compute_stage412_semantic_hashes({
        "fact_versions": fv_rows,
        "fact_version_lineage": lin_rows,
        "entity_mapping_versions": em_rows,
    })
    _require(recomputed["overall_semantic_sha256"] == manifest["semantic_sha256"], "Recomputed semantic_sha256 mismatch")

    if RECEIPT_PATH.is_file():
        receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
        _require(receipt["overall_semantic_sha256"] == manifest["semantic_sha256"], "Replay receipt semantic_sha256 mismatch")
        _require(receipt["diff_ts_invariant_files_byte_match"] is True, "Replay diff_ts failed")
        _require(receipt["same_ts_all_files_byte_match"] is True, "Replay same_ts failed")

    return {
        "status": "PASS",
        "fact_versions_verified": len(fv_rows),
        "fact_version_lineage_verified": len(lin_rows),
        "entity_mapping_versions_verified": len(em_rows),
        "smoke_projected_edges": smoke["projected_edges"],
        "smoke_projected_support_rows": smoke["projected_support_rows"],
        "overall_semantic_sha256": recomputed["overall_semantic_sha256"],
        "replay_receipt_checked": RECEIPT_PATH.is_file(),
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True))
