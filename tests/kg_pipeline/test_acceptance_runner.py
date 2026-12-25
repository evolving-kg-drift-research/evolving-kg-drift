from __future__ import annotations

import json
from pathlib import Path
import pytest

from kg_pipeline.acceptance_runner import STAGES, readiness, run_one_stage
from kg_pipeline.cli import main


def test_missing_authority_does_not_create_or_execute_any_stage(tmp_path):
    for stage in STAGES:
        report = run_one_stage(tmp_path, "not_created", stage, "pilot", {"path": "missing.json", "sha256": "a" * 64})
        assert report["status"] == "BLOCKED"
        assert report["next_stage_executed"] is False
    assert not (tmp_path / "runs").exists()


def test_stage_cli_requires_single_stage_and_phase(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["run-stage", "--run", "r", "--stage", "all"])
    assert main(["--repo-root", str(tmp_path), "run-stage", "--run", "not_created", "--stage", "4.9",
                 "--phase", "pilot", "--inputs", "missing.json", "--inputs-sha256", "a" * 64]) == 2
    assert "BLOCKED" in capsys.readouterr().out


def test_registry_never_combines_adjudication_and_fact_publication():
    assert STAGES["4.11"].outputs == ("adjudication_decisions", "pending_conflicts")
    assert STAGES["4.12"].previous == "4.11"
    assert "fact_versions" in STAGES["4.12"].outputs


def test_readiness_reports_candidate_without_activating_current_schema():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    before = (root / "config/schema.yaml").read_bytes()
    report = readiness(root)
    assert report["status"] == "BLOCKED"
    assert report["candidate_table_count"] == 25
    assert report["candidate_activation"] == "NOT_APPROVED_NOT_APPLIED"
    assert report["runtime_schema"]["schema_version"] == "2.0.0"
    assert report["runtime_schema"]["status"] == "PASS"
    assert report["runtime_schema"]["physical_contract_status"] == "PASS"
    assert len(report["runtime_schema"]["tables"]) == 23
    assert all(c["status"] == "PASS" for c in report["candidate_hash_checks"])
    assert before == (root / "config/schema.yaml").read_bytes()


def test_stage_4_5_blocks_renamed_gate_a_report_as_previous_stage_handoff(tmp_path):
    from kg_pipeline.hashing import sha256_file
    from kg_pipeline.run import init_run

    (tmp_path / "configs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    real_repo = Path(__file__).resolve().parents[2]
    (tmp_path / "config/schema.yaml").write_text((real_repo / "config/schema.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "configs/protocol_v1.yaml").write_text("sources: {}\n", encoding="utf-8")

    init_run(tmp_path, "fake_handoff", mode="inventory")
    fake_gate_a = tmp_path / "runs/fake_handoff/reports/renamed_gate_a.json"
    fake_gate_a.parent.mkdir(parents=True, exist_ok=True)
    fake_gate_a.write_text(json.dumps({"gate": "A", "status": "PASS", "checks": []}), encoding="utf-8")

    inputs_path = tmp_path / "s45_inputs.json"
    inputs_path.write_text(
        json.dumps(
            {
                "run_id": "fake_handoff",
                "stage": "4.5",
                "phase": "main",
                "previous_stage_report_ref": {
                    "path": "runs/fake_handoff/reports/renamed_gate_a.json",
                    "sha256": sha256_file(fake_gate_a),
                },
            }
        ),
        encoding="utf-8",
    )
    report = run_one_stage(
        tmp_path,
        "fake_handoff",
        "4.5",
        "main",
        {"path": "s45_inputs.json", "sha256": sha256_file(inputs_path)},
    )
    assert report["status"] == "BLOCKED"
    assert report["next_stage_executed"] is False
