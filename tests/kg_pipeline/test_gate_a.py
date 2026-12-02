from __future__ import annotations

import json

import pyarrow.parquet as pq

from kg_pipeline.cli import main
from kg_pipeline.gates import evaluate_gate_a, evaluate_stage_4_5_readiness
from kg_pipeline.inventory import run_inventory
from kg_pipeline.run import get_run_dir, init_run
from kg_pipeline.storage import write_parquet_immutable


def test_gate_a_is_blocked_not_pass_when_source_lock_and_provenance_are_missing(tmp_path, blob_writer, source_lock_writer):
    blob_writer(tmp_path, "A sufficiently long fixture article body. " * 12)
    source_lock_writer(tmp_path)
    init_run(tmp_path, "fixture_blocked", mode="inventory")
    run_inventory(tmp_path, "fixture_blocked", verify_inputs=False)

    gate = evaluate_gate_a(tmp_path, "fixture_blocked")

    assert gate["status"] == "BLOCKED"
    assert next(check for check in gate["checks"] if check["check_id"] == "A-006")["status"] == "BLOCKED"
    assert main(["--repo-root", str(tmp_path), "verify", "--run", "fixture_blocked", "--gate", "A"]) != 0


def test_gate_a_fails_when_hash_named_blob_does_not_match_its_bytes(tmp_path, blob_writer):
    blob_writer(tmp_path, "A sufficiently long fixture article body. " * 12, filename_hash="f" * 64)
    init_run(tmp_path, "fixture_hash_failure", mode="inventory")
    run_inventory(tmp_path, "fixture_hash_failure", verify_inputs=False)

    gate = evaluate_gate_a(tmp_path, "fixture_hash_failure")

    assert gate["status"] == "FAIL"
    assert next(check for check in gate["checks"] if check["check_id"] == "A-003")["status"] == "FAIL"


def test_gate_a_fails_when_membership_drops_shared_blob_retrieval_provenance(
    tmp_path, blob_writer, acquisition_log_writer
):
    _, digest = blob_writer(tmp_path, "Gate A shared-blob multi-retrieval fixture. " * 6)
    acquisition_log_writer(tmp_path, digest, count=2)
    init_run(tmp_path, "gate_a_mem_prov", mode="inventory")
    run_inventory(tmp_path, "gate_a_mem_prov", verify_inputs=False)

    baseline_gate = evaluate_gate_a(tmp_path, "gate_a_mem_prov")
    assert next(c for c in baseline_gate["checks"] if c["check_id"] == "A-011")["status"] == "PASS"
    assert next(c for c in baseline_gate["checks"] if c["check_id"] == "A-012")["status"] == "PASS"

    # Tamper document_memberships to drop 1 of 2 retrievals while keeping valid Parquet manifest/FKs.
    mem_path = get_run_dir(tmp_path, "gate_a_mem_prov") / "tables" / "document_memberships.parquet"
    rows = pq.read_table(mem_path).to_pylist()
    assert len(rows) == 1
    rids = json.loads(rows[0]["retrieval_ids_json"])
    assert len(rids) == 2
    tampered = [{**rows[0], "retrieval_ids_json": json.dumps([rids[0]])}]
    mem_path.unlink()
    mem_path.with_suffix(".parquet.manifest.json").unlink()
    write_parquet_immutable(mem_path, "document_memberships", tampered)

    gate = evaluate_gate_a(tmp_path, "gate_a_mem_prov")
    assert gate["status"] == "FAIL"
    assert next(c for c in gate["checks"] if c["check_id"] == "A-011")["status"] == "PASS"
    a012 = next(c for c in gate["checks"] if c["check_id"] == "A-012")
    assert a012["status"] == "FAIL"
    assert "MISSING_BLOB_RETRIEVAL_PROVENANCE" in a012["detail"]
    assert main(["--repo-root", str(tmp_path), "verify", "--run", "gate_a_mem_prov", "--gate", "A"]) == 2


def test_evaluate_stage_4_5_readiness_separates_schema_match_from_evidence_and_keeps_gate_a_strict(
    tmp_path, blob_writer, acquisition_log_writer
):
    _, digest = blob_writer(tmp_path, "Stage 4.5 readiness separation fixture body. " * 6)
    acquisition_log_writer(tmp_path, digest, count=1)
    init_run(tmp_path, "s45_readiness_run", mode="inventory")
    run_inventory(tmp_path, "s45_readiness_run", verify_inputs=False)

    # Gate A remains non-PASS (missing config freeze, Stage 4.3, source lock, etc.) - never relaxed.
    gate_a = evaluate_gate_a(tmp_path, "s45_readiness_run")
    assert gate_a["status"] in {"FAIL", "BLOCKED"}

    readiness = evaluate_stage_4_5_readiness(tmp_path, "s45_readiness_run")
    assert readiness["schema_status"] == "PASS"
    assert readiness["evidence_status"] == "BLOCKED"
    assert readiness["status"] == "BLOCKED"
    assert "GATE_A_NOT_PASS" in readiness["evidence_blockers"]
    assert "COPY_ORIGIN_EVIDENCE_MISSING" in readiness["evidence_blockers"]
    assert set(readiness["gate_a_blocker_guidance"]) >= {"A-001", "A-005", "A-007", "A-010"}
