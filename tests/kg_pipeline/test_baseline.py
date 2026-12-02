import json

import pytest
from kg_pipeline.baseline import inspect_config_approval
from kg_pipeline.hashing import sha256_file, sha256_json


def test_missing_approval_is_blocked(tmp_path):
    assert inspect_config_approval(tmp_path, [])["status"] == "PROPOSED_UNFROZEN"


def test_exact_decision_binding_and_changed_hash(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config/example.yaml").write_text("version: 1\n", encoding="utf-8")
    (tmp_path / "data/manifests").mkdir(parents=True)
    (tmp_path / "decisions").mkdir()
    relative = "config/example.yaml"
    digest = sha256_file(tmp_path / relative)
    candidates = [{"path": relative, "exists": True, "sha256": digest}]
    files = {relative: digest}
    approval = {"status": "APPROVED", "baseline_id": "synthetic_fixture", "decision_id": "fixture_decision", "files": files}
    (tmp_path / "data/manifests/config_baseline.json").write_text(json.dumps(approval), encoding="utf-8")
    decision = {"decision_id": "fixture_decision", "action": "approve_config_baseline", "baseline_sha256": sha256_json({"baseline_id": "synthetic_fixture", "files": files}), "approved_by": "synthetic-test-reviewer", "date_real": "2026-09-20"}
    log = tmp_path / "decisions/decision_log.jsonl"
    log.write_text(json.dumps(decision) + "\n", encoding="utf-8")
    assert inspect_config_approval(tmp_path, candidates)["status"] == "FROZEN"
    candidates[0]["sha256"] = "0" * 64
    assert inspect_config_approval(tmp_path, candidates)["status"] == "PROPOSED_UNFROZEN"
    candidates[0]["sha256"] = digest
    decision["baseline_sha256"] = "wrong"
    log.write_text(json.dumps(decision) + "\n", encoding="utf-8")
    assert inspect_config_approval(tmp_path, candidates)["status"] == "PROPOSED_UNFROZEN"


@pytest.mark.parametrize("relative,content,expected_error", [
    ("configs/protocol_v1.yaml", "version: 1\n", "Protocol configuration lacks valid 'sources' mapping"),
    ("config/ontology.yaml", "version: 1\n", "Ontology configuration lacks 'relations'"),
    ("config/corpus_scope.yaml", "version: 1\n", "Corpus scope lacks date boundaries"),
])
def test_component_specific_validation(tmp_path, relative, content, expected_error):
    path = tmp_path / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    digest = sha256_file(path)
    candidates = [{"path": relative, "exists": True, "sha256": digest}]
    files = {relative: digest}

    (tmp_path / "data/manifests").mkdir(parents=True, exist_ok=True)
    approval = {"status": "APPROVED", "baseline_id": "synthetic_fixture", "decision_id": "fixture_decision", "files": files}
    (tmp_path / "data/manifests/config_baseline.json").write_text(json.dumps(approval), encoding="utf-8")

    (tmp_path / "decisions").mkdir(exist_ok=True)
    decision = {
        "decision_id": "fixture_decision",
        "action": "approve_config_baseline",
        "baseline_sha256": sha256_json({"baseline_id": "synthetic_fixture", "files": files}),
        "approved_by": "reviewer",
        "date_real": "2026-09-20"
    }
    (tmp_path / "decisions/decision_log.jsonl").write_text(json.dumps(decision) + "\n", encoding="utf-8")

    result = inspect_config_approval(tmp_path, candidates)
    assert result["status"] == "PROPOSED_UNFROZEN"
    assert any(expected_error in blocker for blocker in result["approval_blockers"])


def _write_inventory_baseline_fixture(tmp_path, *, include_excluded=True):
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
    if include_excluded:
        (tmp_path / "config/entity_catalog.yaml").write_text("entities: {}\n", encoding="utf-8")
        (tmp_path / "config/snapshot_cutoffs.yaml").write_text("protocol_version: v1-draft\n", encoding="utf-8")
        (tmp_path / "configs/kge.yaml").write_text("status: TO_BE_FROZEN_W2\n", encoding="utf-8")
        (tmp_path / "configs/statistics.yaml").write_text("status: TO_BE_FROZEN_W7\n", encoding="utf-8")

    candidates = config_fingerprints(tmp_path)
    excluded = [
        "config/snapshot_cutoffs.yaml",
        "config/entity_catalog.yaml",
        "configs/kge.yaml",
        "configs/statistics.yaml",
    ]
    files = {
        item["path"]: item["sha256"]
        for item in candidates
        if item["path"] not in excluded
    }
    assert files["config/llm_adapter.yaml"] is None
    unconfigured_optional = ["config/llm_adapter.yaml"]
    payload = {
        "baseline_id": "inventory_fixture_v2",
        "baseline_scope": "inventory",
        "allowed_modes": ["inventory"],
        "files": files,
        "unconfigured_optional_files": unconfigured_optional,
        "excluded_downstream_unapproved_files": excluded,
    }
    digest = sha256_json(payload)
    approval = {
        "status": "APPROVED",
        "baseline_id": "inventory_fixture_v2",
        "baseline_scope": "inventory",
        "allowed_modes": ["inventory"],
        "decision_id": "approve_inventory_fixture_v2",
        "unconfigured_optional_files": unconfigured_optional,
        "excluded_downstream_unapproved_files": excluded,
        "files": files,
    }
    (tmp_path / "data/manifests/config_baseline.json").write_text(json.dumps(approval), encoding="utf-8")
    decision = {
        "decision_id": "approve_inventory_fixture_v2",
        "action": "approve_config_baseline",
        "baseline_scope": "inventory",
        "baseline_sha256": digest,
        "approved_by": "synthetic-test-reviewer",
        "date_real": "2026-12-02",
    }
    (tmp_path / "decisions/decision_log.jsonl").write_text(json.dumps(decision) + "\n", encoding="utf-8")
    return candidates


def test_inventory_scoped_baseline_allows_unconfigured_adapter_and_rejects_extraction(tmp_path):
    from kg_pipeline.run import config_fingerprints

    candidates = _write_inventory_baseline_fixture(tmp_path)

    inv_result = inspect_config_approval(tmp_path, candidates, mode="inventory")
    assert inv_result["status"] == "FROZEN"
    assert inv_result["baseline_scope"] == "inventory"
    assert inv_result["unconfigured_optional_files"] == ["config/llm_adapter.yaml"]

    ext_result = inspect_config_approval(tmp_path, candidates, mode="extraction")
    assert ext_result["status"] == "PROPOSED_UNFROZEN"
    assert any("inventory" in msg.lower() for msg in ext_result["approval_blockers"])

    # Creating config/llm_adapter.yaml later must immediately invalidate the inventory baseline.
    (tmp_path / "config/llm_adapter.yaml").write_text("type: local\nmodel: test\n", encoding="utf-8")
    invalidated = inspect_config_approval(tmp_path, config_fingerprints(tmp_path), mode="inventory")
    assert invalidated["status"] == "PROPOSED_UNFROZEN"
