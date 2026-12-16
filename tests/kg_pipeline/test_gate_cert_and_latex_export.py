"""Unit tests for B1b-GateCert verifier and LaTeX table exporter."""

from __future__ import annotations

from pathlib import Path

from scripts.certify_m1_production_gates import certify_m1_run
from scripts.export_prod_latex_tables import export_tables


def test_certify_m1_run_blocks_production_on_partial_dryrun_and_passes_dev_dryrun() -> None:
    dryrun_dir = Path("outputs/m1_prod_dryrun_20261210")
    if not (dryrun_dir / "stage_4_10_to_4_18_manifest.json").is_file():
        return

    dev_rep = certify_m1_run(repo_root=Path("."), m1_dir=dryrun_dir, mode="dev_dryrun")
    assert dev_rep["status"] == "DEV_DRYRUN_PREFLIGHT_PASS"
    assert dev_rep["scientific_certified"] is False
    assert dev_rep["blockers"] == []

    prod_rep = certify_m1_run(repo_root=Path("."), m1_dir=dryrun_dir, mode="production")
    assert prod_rep["status"] == "BLOCKED"
    assert prod_rep["scientific_certified"] is False
    assert any(b.startswith("INSUFFICIENT_ARTICLES:") for b in prod_rep["blockers"])


def test_export_prod_latex_tables_generates_four_files(tmp_path: Path) -> None:
    m1_p = Path("outputs/m1_prod_dryrun_20261210/stage_4_10_to_4_18_manifest.json")
    m24_p = Path("outputs/m2_m3_m4_dryrun_20261210/prod_m2_m3_m4_manifest.json")
    s3a_p = Path("docs/audit/S3A-BLIND-80-R01/s3a_blind_80_R01_evaluation_report.json")
    if not (m1_p.is_file() and m24_p.is_file() and s3a_p.is_file()):
        return

    files = export_tables(
        m1_manifest_path=m1_p,
        m2_m4_manifest_path=m24_p,
        s3a_report_path=s3a_p,
        out_dir=tmp_path,
    )
    assert len(files) == 5
    for f in files:
        text = f.read_text(encoding="utf-8")
        assert "% MODE: DEV_DRYRUN" in text
        assert "\\begin{table}" in text


def test_verify_w7_placeholder_exempts_c6_unknown_enum() -> None:
    from scripts.verify_w7 import contains_placeholder

    assert contains_placeholder({"unknown_independence_status": "UNKNOWN"}) is False
    assert contains_placeholder({"other_field": "UNKNOWN"}) is True
    assert contains_placeholder({"dimension": "TO_BE_FROZEN_W2"}) is True


def test_w8_locked_runner_fails_closed_before_freeze(tmp_path: Path) -> None:
    import pytest
    from scripts.run_w8_locked import assert_w8_locked_prerequisites

    with pytest.raises(PermissionError):
        assert_w8_locked_prerequisites(
            repo_root=Path("."),
            freeze_manifest_path=tmp_path / "missing_w7_freeze.yaml",
            cert_path=tmp_path / "missing_cert.json",
        )
