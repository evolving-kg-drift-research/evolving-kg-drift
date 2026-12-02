from __future__ import annotations

import json
from pathlib import Path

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
    assert set(readiness["gate_a_blocker_guidance"]) >= {"A-001", "A-005", "A-006", "A-007", "A-010"}
    assert "stage_4_3_reconciliation" in readiness["gate_a_blocker_guidance"]["A-001"]
    assert "raw_input_blockers" in readiness["gate_a_blocker_guidance"]["A-005"]
    assert "sources.lock.json" in readiness["gate_a_blocker_guidance"]["A-006"]
    assert "proposed_config_bundle.yaml" in readiness["gate_a_blocker_guidance"]["A-007"]
    assert "input_lock.json" in readiness["gate_a_blocker_guidance"]["A-010"]


def _setup_stage_4_5_lock(
    repo_root: Path,
    run_id: str,
    *,
    evidence_items: dict[str, dict],
    policy_run_id: str | None = None,
    evidence_run_id: str | None = None,
    coverage_status: str = "NOT_RUN",
    evaluated_member_count: int = 0,
    attested_edge_count: int = 0,
) -> dict[str, str]:
    from kg_pipeline.hashing import sha256_file
    from kg_pipeline.run import load_run_manifest

    manifest = load_run_manifest(repo_root, run_id, check_workspace=False)
    run_dir = get_run_dir(repo_root, run_id)
    inputs_dir = run_dir / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)

    policy_path = inputs_dir / "stage_4_5_dedup_policy.json"
    policy_payload = {
        "policy_status": "STAGE_4_5_LOCKED_POLICY",
        "algorithm_version": "minhash_locked_v1",
        "run_id": policy_run_id or run_id,
        "run_manifest_sha256": manifest["semantic_sha256"],
    }
    policy_path.write_text(json.dumps(policy_payload), encoding="utf-8")

    ev_path = inputs_dir / "stage_4_5_copy_origin_evidence.json"
    ev_payload = {
        "run_id": evidence_run_id or run_id,
        "run_manifest_sha256": manifest["semantic_sha256"],
        "rule_version": "lineage_evidence_v1",
        "coverage_status": coverage_status,
        "evaluated_member_count": evaluated_member_count,
        "attested_edge_count": attested_edge_count,
        "evidence_items": evidence_items,
    }
    ev_path.write_text(json.dumps(ev_payload), encoding="utf-8")

    inputs_manifest_path = inputs_dir / "stage_4_5_inputs.json"
    rel_policy = policy_path.relative_to(repo_root).as_posix()
    rel_ev = ev_path.relative_to(repo_root).as_posix()
    inputs_payload = {
        "run_id": run_id,
        "stage": "4.5",
        "phase": "pilot",
        "run_manifest_sha256": manifest["semantic_sha256"],
        "execution_decision_id": "dec_s45_exec_1",
        "references": {
            "dedup_policy": {"path": rel_policy, "sha256": sha256_file(policy_path)},
            "copy_origin_evidence": {"path": rel_ev, "sha256": sha256_file(ev_path)},
        },
    }
    inputs_manifest_path.write_text(json.dumps(inputs_payload), encoding="utf-8")
    inputs_sha = sha256_file(inputs_manifest_path)

    decision_log = repo_root / "decisions" / "decision_log.jsonl"
    decision_log.parent.mkdir(parents=True, exist_ok=True)
    decision_log.write_text(
        json.dumps(
            {
                "decision_id": "dec_s45_exec_1",
                "action": "approve_stage_execution",
                "approved_by": "reviewer",
                "date_real": "2026-12-02T00:00:00+00:00",
                "bindings": {
                    "stage": "4.5",
                    "phase": "pilot",
                    "input_manifest_sha256": inputs_sha,
                    "run_manifest_sha256": manifest["semantic_sha256"],
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    ref_obj = {
        "path": inputs_manifest_path.relative_to(repo_root).as_posix(),
        "sha256": inputs_sha,
    }
    (inputs_dir / "stage_4_5_inputs.ref.json").write_text(json.dumps(ref_obj), encoding="utf-8")
    return ref_obj


def _rewrite_table_with_manifest(run_dir: Path, table_name: str, rows: list[dict]) -> None:
    path = run_dir / "tables" / f"{table_name}.parquet"
    path.unlink()
    path.with_suffix(".parquet.manifest.json").unlink()
    write_parquet_immutable(path, table_name, rows)


def test_stage_4_5_readiness_blocks_label_only_tampered_cross_run_and_partial_rows_and_handles_empty_lineage(
    tmp_path, monkeypatch, blob_writer, acquisition_log_writer
):
    from kg_pipeline.contracts import make_row
    from kg_pipeline.hashing import sha256_file

    _, digest = blob_writer(tmp_path, "Stage 4.5 verification probe body text. " * 6)
    acquisition_log_writer(tmp_path, digest, count=1)
    init_run(tmp_path, "s45_verify_run", mode="inventory")
    run_inventory(tmp_path, "s45_verify_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "s45_verify_run")

    # Isolate Gate A to PASS in memory to test Stage 4.5 evidence verification specifically.
    monkeypatch.setattr("kg_pipeline.gates.evaluate_gate_a", lambda repo, rid: {"status": "PASS", "checks": []})

    # 1. Label-only near-dup row + nonexistent basis_ref in lineage_edges MUST stay BLOCKED (no locked inputs).
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    sv_id = sv_rows[0]["source_version_id"]
    _rewrite_table_with_manifest(
        run_dir,
        "near_duplicate_candidates",
        [
            make_row(
                "near_duplicate_candidates",
                candidate_id="cand_label_only",
                left_body_variant_id=None,
                right_body_variant_id=None,
                similarity_method=None,
                similarity_score=None,
                algorithm_version="minhash_locked_v1",
                candidate_generation_status="NOT_RUN_BY_FROZEN_STAGE_A_POLICY",
                merge_decision="NOT_APPLICABLE",
                basis_ref=None,
                reason="Bare label without locked manifest",
                policy_status="STAGE_4_5_LOCKED_POLICY",
            )
        ],
    )
    _rewrite_table_with_manifest(
        run_dir,
        "lineage_edges",
        [
            make_row(
                "lineage_edges",
                lineage_edge_id="lin_fake_1",
                from_source_version_id=sv_id,
                to_source_version_id=None,
                source_lineage_group_id="lg_fake",
                upstream_origin_id=None,
                relation_type="SYNDICATED_COPY",
                is_syndicated_copy=True,
                evidence_status="ATTESTED",
                basis_ref="nonexistent-evidence",
                rule_version="lineage_evidence_v1",
                reason="Fake string basis_ref",
                evidence_path=None,
            )
        ],
    )
    label_only = evaluate_stage_4_5_readiness(tmp_path, "s45_verify_run")
    assert label_only["status"] == "BLOCKED"
    assert label_only["evidence_status"] == "BLOCKED"
    assert "STAGE_4_5_LOCKED_INPUTS_MISSING" in label_only["evidence_blockers"]

    # Create one real evidence artifact inside run_dir/inputs/.
    good_ev_file = run_dir / "inputs" / "ev_good.json"
    good_ev_file.write_text('{"reprint_notice": "Theo VnExpress"}', encoding="utf-8")
    good_ev_rel = good_ev_file.relative_to(tmp_path).as_posix()
    good_ev_sha = sha256_file(good_ev_file)

    # 2a. Missing referenced evidence file -> BLOCKED.
    _setup_stage_4_5_lock(
        tmp_path,
        "s45_verify_run",
        evidence_items={
            "basis_missing": {
                "run_id": "s45_verify_run",
                "artifact_ref": {"path": "runs/s45_verify_run/inputs/does_not_exist.json", "sha256": good_ev_sha},
            }
        },
    )
    assert evaluate_stage_4_5_readiness(tmp_path, "s45_verify_run")["status"] == "BLOCKED"

    # 2b. Hash mismatch on referenced evidence file -> BLOCKED.
    _setup_stage_4_5_lock(
        tmp_path,
        "s45_verify_run",
        evidence_items={
            "basis_bad_hash": {
                "run_id": "s45_verify_run",
                "artifact_ref": {"path": good_ev_rel, "sha256": "0" * 64},
            }
        },
    )
    assert evaluate_stage_4_5_readiness(tmp_path, "s45_verify_run")["status"] == "BLOCKED"

    # 2c. Evidence belonging to another run -> BLOCKED.
    _setup_stage_4_5_lock(
        tmp_path,
        "s45_verify_run",
        evidence_items={
            "basis_other_run": {
                "run_id": "other_run_id",
                "artifact_ref": {"path": good_ev_rel, "sha256": good_ev_sha},
            }
        },
    )
    assert evaluate_stage_4_5_readiness(tmp_path, "s45_verify_run")["status"] == "BLOCKED"

    # 3. One valid ATTESTED row + one unverified ATTESTED row -> STILL BLOCKED (no partial PASS).
    _setup_stage_4_5_lock(
        tmp_path,
        "s45_verify_run",
        evidence_items={
            "basis_good": {
                "run_id": "s45_verify_run",
                "artifact_ref": {"path": good_ev_rel, "sha256": good_ev_sha},
            }
        },
        coverage_status="COMPLETE",
        evaluated_member_count=1,
        attested_edge_count=1,
    )
    _rewrite_table_with_manifest(
        run_dir,
        "lineage_edges",
        [
            make_row(
                "lineage_edges",
                lineage_edge_id="lin_good_1",
                from_source_version_id=sv_id,
                to_source_version_id=None,
                source_lineage_group_id="lg_1",
                upstream_origin_id=None,
                relation_type="SYNDICATED_COPY",
                is_syndicated_copy=True,
                evidence_status="ATTESTED",
                basis_ref="basis_good",
                rule_version="lineage_evidence_v1",
                reason="Verified basis_good",
                evidence_path=good_ev_rel,
            ),
            make_row(
                "lineage_edges",
                lineage_edge_id="lin_bad_2",
                from_source_version_id=sv_id,
                to_source_version_id=None,
                source_lineage_group_id="lg_2",
                upstream_origin_id=None,
                relation_type="SYNDICATED_COPY",
                is_syndicated_copy=True,
                evidence_status="ATTESTED",
                basis_ref="basis_unlisted_second_row",
                rule_version="lineage_evidence_v1",
                reason="Unverified second row must block",
                evidence_path=None,
            ),
        ],
    )
    partial_bad = evaluate_stage_4_5_readiness(tmp_path, "s45_verify_run")
    assert partial_bad["status"] == "BLOCKED"
    assert "UNVERIFIED_ATTESTED_LINEAGE_EDGE" in partial_bad["evidence_blockers"]

    # 4. Empty lineage_edges separates pre-run readiness from completion verification:
    _rewrite_table_with_manifest(run_dir, "lineage_edges", [])
    # 4a. Before Stage 4.5 completes (coverage_status="NOT_RUN"): ready to RUN, NOT completed!
    _setup_stage_4_5_lock(
        tmp_path,
        "s45_verify_run",
        evidence_items={
            "basis_good": {
                "run_id": "s45_verify_run",
                "artifact_ref": {"path": good_ev_rel, "sha256": good_ev_sha},
            }
        },
        coverage_status="NOT_RUN",
        evaluated_member_count=0,
        attested_edge_count=0,
    )
    empty_prer = evaluate_stage_4_5_readiness(tmp_path, "s45_verify_run")
    assert empty_prer["input_readiness_status"] == "PASS"
    assert empty_prer["status"] == "PASS"
    assert empty_prer["execution_verification_status"] == "NOT_RUN_OR_INCOMPLETE"
    assert empty_prer["zero_attested_edges_implies_independence"] is False

    # 4b. After full coverage over 1 strict membership with 0 attested edges: both ready & execution PASS,
    #     and zero_attested_edges_implies_independence stays False.
    _setup_stage_4_5_lock(
        tmp_path,
        "s45_verify_run",
        evidence_items={
            "basis_good": {
                "run_id": "s45_verify_run",
                "artifact_ref": {"path": good_ev_rel, "sha256": good_ev_sha},
            }
        },
        coverage_status="COMPLETE",
        evaluated_member_count=1,
        attested_edge_count=0,
    )
    empty_done = evaluate_stage_4_5_readiness(tmp_path, "s45_verify_run")
    assert empty_done["input_readiness_status"] == "PASS"
    assert empty_done["execution_verification_status"] == "PASS"
    assert empty_done["zero_attested_edges_implies_independence"] is False
