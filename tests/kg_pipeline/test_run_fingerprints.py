import pytest
import yaml

from kg_pipeline.inventory import run_inventory
from kg_pipeline.run import init_run, load_run_manifest
from kg_pipeline.storage import ArtifactConflict


@pytest.mark.parametrize("relative", ["config/sources.yaml", "config/filter_policy_v1.yaml", "requirements.lock.txt", "src/kg_pipeline/example.py", "src/kge/example.py", "src/drift/example.py"])
def test_changed_dependency_prevents_resume(tmp_path, relative):
    init_run(tmp_path, "fingerprint_fixture", mode="inventory")
    path = tmp_path / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("changed", encoding="utf-8")
    with pytest.raises(ArtifactConflict, match="differs"):
        load_run_manifest(tmp_path, "fingerprint_fixture")
    with pytest.raises(ArtifactConflict, match="differs"):
        init_run(tmp_path, "fingerprint_fixture", mode="inventory")
    with pytest.raises(ArtifactConflict, match="differs"):
        run_inventory(tmp_path, "fingerprint_fixture", verify_inputs=False)
    assert not list((tmp_path / "runs/fingerprint_fixture/tables").glob("*.parquet"))


def test_unchanged_run_can_be_reused(tmp_path):
    init_run(tmp_path, "unchanged_fixture", mode="inventory")
    assert init_run(tmp_path, "unchanged_fixture", mode="inventory")["manifest"]["status"] == "REUSED"


@pytest.mark.parametrize("field,value", [("code_fingerprint_sha256", "changed"), ("raw_input_roots", ["other"]), ("run_id", "other_run")])
def test_manifest_mutation_detected(tmp_path, field, value):
    init_run(tmp_path, "manifest_fixture", mode="inventory")
    path = tmp_path / "runs/manifest_fixture/run_manifest.yaml"
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    payload[field] = value
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    with pytest.raises(ArtifactConflict, match="semantic hash mismatch"):
        load_run_manifest(tmp_path, "manifest_fixture")


def test_missing_configuration_never_automatically_frozen(tmp_path):
    init_run(tmp_path, "unapproved_fixture", mode="inventory")
    bundle = yaml.safe_load((tmp_path / "runs/unapproved_fixture/inputs/proposed_config_bundle.yaml").read_text(encoding="utf-8"))
    assert bundle["status"] == "PROPOSED_UNFROZEN"
    assert bundle["approval_blockers"]


def test_changed_approval_prevents_resume(tmp_path, monkeypatch):
    import json
    from kg_pipeline.hashing import sha256_file, sha256_json
    from kg_pipeline import run

    (tmp_path / "config").mkdir()
    relative = "config/example.yaml"
    (tmp_path / relative).write_text("version: 1\n", encoding="utf-8")
    digest = sha256_file(tmp_path / relative)
    files = {relative: digest}

    monkeypatch.setattr(run, "config_fingerprints", lambda x: [{"path": relative, "exists": True, "sha256": digest}])

    (tmp_path / "data/manifests").mkdir(parents=True)
    approval = {"status": "APPROVED", "baseline_id": "synthetic_fixture", "decision_id": "fixture_decision", "files": files}
    (tmp_path / "data/manifests/config_baseline.json").write_text(json.dumps(approval), encoding="utf-8")

    (tmp_path / "decisions").mkdir()
    decision = {
        "decision_id": "fixture_decision",
        "action": "approve_config_baseline",
        "baseline_sha256": sha256_json({"baseline_id": "synthetic_fixture", "files": files}),
        "approved_by": "reviewer",
        "date_real": "2026-09-20"
    }
    log_path = tmp_path / "decisions/decision_log.jsonl"
    log_path.write_text(json.dumps(decision) + "\n", encoding="utf-8")

    # Write a dummy protocol so it doesn't fail parsing, though config_candidates covers many
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs/protocol_v1.yaml").write_text("sources: {}\n", encoding="utf-8")

    init_run(tmp_path, "approval_fixture", mode="inventory")

    # Change the decision log so approval is no longer FROZEN
    log_path.write_text("\n", encoding="utf-8")

    with pytest.raises(ArtifactConflict, match="Configuration approval differs"):
        load_run_manifest(tmp_path, "approval_fixture")


def test_adding_llm_adapter_invalidates_inventory_baseline_resume(tmp_path):
    import json
    from kg_pipeline.hashing import sha256_json
    from kg_pipeline.run import config_fingerprints

    (tmp_path / "configs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data/manifests").mkdir(parents=True, exist_ok=True)
    (tmp_path / "decisions").mkdir(parents=True, exist_ok=True)
    (tmp_path / "configs/protocol_v1.yaml").write_text("sources: {vnexpress: {}, tuoitre: {}}\n", encoding="utf-8")
    (tmp_path / "configs/data.yaml").write_text("version: 1\n", encoding="utf-8")
    (tmp_path / "config/protocol.yaml").write_text("protocol_version: 0.1.0\n", encoding="utf-8")
    (tmp_path / "config/ontology.yaml").write_text("relations: {r: {}}\n", encoding="utf-8")
    (tmp_path / "config/schema.yaml").write_text("schema_version: '1.0'\nraw_inventory:\n  fields: [raw_path]\n", encoding="utf-8")
    (tmp_path / "config/sources.yaml").write_text("sources: {}\n", encoding="utf-8")
    (tmp_path / "config/corpus_scope.yaml").write_text("historical_window: {start: '2025-03-01', end: '2026-08-31'}\n", encoding="utf-8")
    (tmp_path / "config/filter_policy_v1.yaml").write_text("filter_version: '1.0.0'\n", encoding="utf-8")
    (tmp_path / "config/stage_4_3.yaml").write_text("expected_blocks: 108\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text('[project]\nname="fixture"\nversion="0.0.1"\ndependencies=["fixture==1.0.0"]\n', encoding="utf-8")
    (tmp_path / "requirements.lock.txt").write_text("fixture==1.0.0\n", encoding="utf-8")
    (tmp_path / "data/manifests/sources.lock.json").write_text('{"locked": true}\n', encoding="utf-8")

    excluded = ["config/snapshot_cutoffs.yaml", "config/entity_catalog.yaml", "configs/kge.yaml", "configs/statistics.yaml"]
    files = {item["path"]: item["sha256"] for item in config_fingerprints(tmp_path) if item["path"] not in excluded}
    digest = sha256_json({
        "baseline_id": "inv_resume_fixture",
        "baseline_scope": "inventory",
        "allowed_modes": ["inventory"],
        "files": files,
        "unconfigured_optional_files": ["config/llm_adapter.yaml"],
        "excluded_downstream_unapproved_files": excluded,
    })
    (tmp_path / "data/manifests/config_baseline.json").write_text(json.dumps({
        "status": "APPROVED",
        "baseline_id": "inv_resume_fixture",
        "baseline_scope": "inventory",
        "allowed_modes": ["inventory"],
        "decision_id": "approve_inv_resume",
        "unconfigured_optional_files": ["config/llm_adapter.yaml"],
        "excluded_downstream_unapproved_files": excluded,
        "files": files,
    }), encoding="utf-8")
    (tmp_path / "decisions/decision_log.jsonl").write_text(json.dumps({
        "decision_id": "approve_inv_resume",
        "action": "approve_config_baseline",
        "baseline_scope": "inventory",
        "baseline_sha256": digest,
        "approved_by": "synthetic-test-reviewer",
        "date_real": "2026-12-02",
    }) + "\n", encoding="utf-8")

    init_run(tmp_path, "inv_baseline_resume", mode="inventory", scientific_locked=True)

    (tmp_path / "config/llm_adapter.yaml").write_text("type: local\nmodel: test\n", encoding="utf-8")
    with pytest.raises(ArtifactConflict, match="Configuration differs"):
        load_run_manifest(tmp_path, "inv_baseline_resume")
