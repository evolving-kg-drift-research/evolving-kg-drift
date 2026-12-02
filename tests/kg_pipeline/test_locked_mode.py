import pytest
import yaml

from kg_pipeline.locked_mode import (
    scientific_locked_flag,
    validate_dependency_lock_content,
    validate_scientific_locked_run,
)
from kg_pipeline.run import _bundle_payload, init_run, load_run_manifest
from kg_pipeline.storage import read_yaml, ArtifactConflict
from temporal.schema import ContractError


def _locked_config():
    return {
        "scientific_locked": True,
        "resolved_config": {
            "llm_adapter": {
                "type": "local",
                "base_url": "http://127.0.0.1:8000/v1",
            "model": "model-v1",
            "model_revision": "sha256:model-pin",
            "tokenizer_revision": "sha256:tokenizer-pin",
            "runtime_fingerprint": "c" * 64,
            "temperature": 0.0,
            "top_p": None,
            "max_tokens": None,
            }
        },
    }


def _run_manifest(status="FROZEN"):
    return {
        "scientific_locked": True,
        "config_approval": {"status": status},
        "config_candidates": [
            {"path": "pyproject.toml", "exists": True, "sha256": "b" * 64},
            {"path": "requirements.lock.txt", "exists": True, "sha256": "a" * 64},
        ],
    }


def _write_authoritative_protocol(repo_root):
    protocol = repo_root / "configs" / "protocol_v1.yaml"
    protocol.parent.mkdir(parents=True, exist_ok=True)
    protocol.write_text("protocol_version: fixture-v1\nsources: {}\n", encoding="utf-8")


def test_locked_mode_requires_frozen_baseline_and_pinned_local_adapter():
    config = _locked_config()
    metadata = config["resolved_config"]["llm_adapter"]
    validate_scientific_locked_run(config, _run_manifest(), adapter_metadata=metadata)


def test_locked_dependency_validation_rejects_unpinned_or_unlocked_dependencies():
    project = {"project": {"dependencies": ["example-pkg==1.2.3"]}}
    validate_dependency_lock_content(project, "example_pkg==1.2.3\ntransitive==4.5.6\n")
    with pytest.raises(ContractError, match="exact package==version pins"):
        validate_dependency_lock_content(
            {"project": {"dependencies": ["example-pkg>=1.2.3"]}},
            "example-pkg==1.2.3\n",
        )
    with pytest.raises(ContractError, match="not exactly pinned"):
        validate_dependency_lock_content(project, "example-pkg==1.2.2\n")


def test_locked_dependency_validation_covers_build_requirements():
    project = {
        "project": {"dependencies": ["example-pkg==1.2.3"]},
        "build-system": {"requires": ["setuptools>=68"]},
    }
    with pytest.raises(ContractError, match="exact package==version pins"):
        validate_dependency_lock_content(project, "example-pkg==1.2.3\nsetuptools==84.0.0\n")
    with pytest.raises(ContractError, match="build requirement"):
        validate_dependency_lock_content(
            {**project, "build-system": {"requires": ["setuptools==84.0.0"]}},
            "example-pkg==1.2.3\nsetuptools==84.0.1\n",
        )


@pytest.mark.parametrize("value", ["false", 1, None])
def test_locked_flag_rejects_truthy_or_ambiguous_config_values(value):
    with pytest.raises(ContractError, match="YAML boolean"):
        scientific_locked_flag({"scientific_locked": value})


def test_locked_mode_rejects_draft_baseline_and_remote_endpoint():
    config = _locked_config()
    with pytest.raises(ContractError, match="frozen configuration"):
        validate_scientific_locked_run(config, _run_manifest("PROPOSED_UNFROZEN"))

    config["resolved_config"]["llm_adapter"]["base_url"] = "https://hosted.example/v1"
    with pytest.raises(ContractError, match="local inference endpoint"):
        validate_scientific_locked_run(config, _run_manifest())


def test_locked_mode_requires_exact_local_runtime_fingerprint_binding():
    config = _locked_config()
    adapter = config["resolved_config"]["llm_adapter"]
    metadata = dict(adapter)
    metadata["runtime_fingerprint"] = "d" * 64
    with pytest.raises(ContractError, match="does not match llm_adapter.runtime_fingerprint"):
        validate_scientific_locked_run(config, _run_manifest(), adapter_metadata=metadata)

    adapter["runtime_fingerprint"] = "sha256:runtime-label"
    with pytest.raises(ContractError, match="SHA-256 local inference runtime fingerprint"):
        validate_scientific_locked_run(config, _run_manifest(), adapter_metadata=adapter)


def test_run_manifest_binds_locked_mode_and_cannot_be_downgraded(tmp_path, monkeypatch):
    from kg_pipeline import run as run_module

    frozen_approval = {
        "status": "FROZEN", "approval_blockers": [], "baseline_id": "fixture-baseline",
        "baseline_sha256": "a" * 64, "approval_file_sha256": "b" * 64,
    }
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="fixture"\nversion="0.0.1"\ndependencies=["fixture==1.0.0"]\n',
        encoding="utf-8",
    )
    (tmp_path / "requirements.lock.txt").write_text("fixture==1.0.0\n", encoding="utf-8")
    monkeypatch.setattr(run_module, "inspect_config_approval", lambda *args, **kwargs: frozen_approval)
    _write_authoritative_protocol(tmp_path)
    adapter_path = tmp_path / "config" / "llm_adapter.yaml"
    adapter_path.parent.mkdir(parents=True)
    adapter_path.write_text(yaml.safe_dump(_locked_config()["resolved_config"]["llm_adapter"]), encoding="utf-8")
    init_run(tmp_path, "locked_fixture", mode="extraction", scientific_locked=True)
    manifest = load_run_manifest(tmp_path, "locked_fixture")
    bundle = read_yaml(tmp_path / "runs/locked_fixture/inputs/proposed_config_bundle.yaml")
    assert manifest["scientific_locked"] is True
    assert bundle["scientific_locked"] is True
    assert bundle["resolved_config"]["llm_adapter"]["type"] == "local"
    assert any(item["path"] == "config/llm_adapter.yaml" for item in manifest["config_candidates"])
    with pytest.raises(ArtifactConflict, match="cannot be changed in place"):
        init_run(tmp_path, "locked_fixture", mode="extraction", scientific_locked=False)


def test_locked_extraction_requires_explicit_local_adapter_before_creating_run(tmp_path, monkeypatch):
    from kg_pipeline import run as run_module

    frozen_approval = {
        "status": "FROZEN", "approval_blockers": [], "baseline_id": "fixture-baseline",
        "baseline_sha256": "a" * 64, "approval_file_sha256": "b" * 64,
    }
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="fixture"\nversion="0.0.1"\ndependencies=["fixture==1.0.0"]\n',
        encoding="utf-8",
    )
    (tmp_path / "requirements.lock.txt").write_text("fixture==1.0.0\n", encoding="utf-8")
    monkeypatch.setattr(run_module, "inspect_config_approval", lambda *args, **kwargs: frozen_approval)
    _write_authoritative_protocol(tmp_path)
    with pytest.raises(ArtifactConflict, match="pinned local adapter"):
        init_run(tmp_path, "locked_missing_adapter", mode="extraction", scientific_locked=True)
    assert not (tmp_path / "runs" / "locked_missing_adapter").exists()


def test_locked_run_rejects_unapproved_baseline(tmp_path):
    with pytest.raises(ArtifactConflict, match="draft or unapproved"):
        init_run(tmp_path, "locked_draft", mode="extraction", scientific_locked=True)


def test_legacy_protocol_mapping_is_never_used_as_authoritative_fallback(tmp_path):
    legacy_protocol = tmp_path / "config" / "protocol.yaml"
    legacy_protocol.parent.mkdir(parents=True)
    legacy_protocol.write_text("protocol_version: legacy\n", encoding="utf-8")
    assert _bundle_payload(tmp_path)["resolved_config"]["protocol"] is None


def test_locked_run_rejects_missing_authoritative_protocol_even_if_legacy_exists(tmp_path, monkeypatch):
    from kg_pipeline import run as run_module

    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="fixture"\nversion="0.0.1"\ndependencies=["fixture==1.0.0"]\n',
        encoding="utf-8",
    )
    (tmp_path / "requirements.lock.txt").write_text("fixture==1.0.0\n", encoding="utf-8")
    legacy_protocol = tmp_path / "config" / "protocol.yaml"
    legacy_protocol.parent.mkdir(parents=True)
    legacy_protocol.write_text("protocol_version: legacy\n", encoding="utf-8")
    monkeypatch.setattr(
        run_module,
        "inspect_config_approval",
        lambda *args, **kwargs: {"status": "FROZEN", "approval_blockers": []},
    )
    with pytest.raises(ArtifactConflict, match="authoritative configs/protocol_v1.yaml"):
        init_run(tmp_path, "locked_legacy_protocol", mode="inventory", scientific_locked=True)
    assert not (tmp_path / "runs" / "locked_legacy_protocol").exists()


def test_locked_run_wraps_unlocked_dependency_as_a_blocker_before_creating_run(tmp_path, monkeypatch):
    from kg_pipeline import run as run_module

    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="fixture"\nversion="0.0.1"\ndependencies=["fixture>=1.0"]\n',
        encoding="utf-8",
    )
    (tmp_path / "requirements.lock.txt").write_text("fixture==1.0.0\n", encoding="utf-8")
    monkeypatch.setattr(
        run_module,
        "inspect_config_approval",
        lambda *args, **kwargs: {"status": "FROZEN", "approval_blockers": []},
    )
    with pytest.raises(ArtifactConflict, match="exactly pinned in requirements.lock.txt"):
        init_run(tmp_path, "locked_unpinned_dependency", mode="inventory", scientific_locked=True)
    assert not (tmp_path / "runs" / "locked_unpinned_dependency").exists()


def test_run_bundle_tampering_invalidates_run_manifest(tmp_path):
    init_run(tmp_path, "bundle_fixture", mode="inventory")
    bundle_path = tmp_path / "runs/bundle_fixture/inputs/proposed_config_bundle.yaml"
    bundle = read_yaml(bundle_path)
    bundle["scientific_locked"] = True
    bundle_path.write_text(yaml.safe_dump(bundle), encoding="utf-8")
    with pytest.raises(ArtifactConflict, match="bundle semantic hash mismatch"):
        load_run_manifest(tmp_path, "bundle_fixture")


def test_inventory_scoped_baseline_authorizes_locked_inventory_only(tmp_path):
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
        "baseline_id": "inv_locked_fixture",
        "baseline_scope": "inventory",
        "allowed_modes": ["inventory"],
        "files": files,
        "unconfigured_optional_files": ["config/llm_adapter.yaml"],
        "excluded_downstream_unapproved_files": excluded,
    })
    (tmp_path / "data/manifests/config_baseline.json").write_text(json.dumps({
        "status": "APPROVED",
        "baseline_id": "inv_locked_fixture",
        "baseline_scope": "inventory",
        "allowed_modes": ["inventory"],
        "decision_id": "approve_inv_locked",
        "unconfigured_optional_files": ["config/llm_adapter.yaml"],
        "excluded_downstream_unapproved_files": excluded,
        "files": files,
    }), encoding="utf-8")
    (tmp_path / "decisions/decision_log.jsonl").write_text(json.dumps({
        "decision_id": "approve_inv_locked",
        "action": "approve_config_baseline",
        "baseline_scope": "inventory",
        "baseline_sha256": digest,
        "approved_by": "synthetic-test-reviewer",
        "date_real": "2026-12-02",
    }) + "\n", encoding="utf-8")

    init_run(tmp_path, "locked_inventory_only", mode="inventory", scientific_locked=True)
    manifest = load_run_manifest(tmp_path, "locked_inventory_only")
    bundle = read_yaml(tmp_path / "runs/locked_inventory_only/inputs/proposed_config_bundle.yaml")
    assert manifest["config_approval"]["status"] == "FROZEN"
    assert manifest["config_approval"]["baseline_scope"] == "inventory"
    assert bundle["resolved_config"]["llm_adapter"] is None

    with pytest.raises(ArtifactConflict, match="draft or unapproved"):
        init_run(tmp_path, "locked_extraction_blocked", mode="extraction", scientific_locked=True)
    assert not (tmp_path / "runs" / "locked_extraction_blocked").exists()
