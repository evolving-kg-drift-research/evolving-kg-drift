"""Regression and negative-mutation tests for scripts/verify_p7_consistency.py."""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from scripts import verify_p7_consistency as vp7

ROOT = Path(__file__).resolve().parents[1]
P6_PATH = ROOT / "reports/p6/submission_manifest.json"
MANIFEST_PATH = ROOT / "reports/p7/submission_manifest.json"


@pytest.fixture(scope="module")
def baseline() -> tuple[dict[str, str], dict[str, Any], dict[str, Any]]:
    history = vp7.historical()
    tables = vp7.evidence()
    manifest = json.loads(MANIFEST_PATH.read_bytes())
    return history, tables, manifest


def _run_verify_with_manifest(
    history: dict[str, str],
    tables: dict[str, Any],
    manifest: dict[str, Any],
) -> None:
    real_read = vp7.read

    def fake_read(path: Path) -> dict[str, Any]:
        if path.resolve() == MANIFEST_PATH.resolve():
            return manifest
        return real_read(path)

    with patch.object(vp7, "read", side_effect=fake_read):
        vp7.verify(tables, history)


def test_real_submission_passes(baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]]) -> None:
    history, tables, manifest = baseline
    _run_verify_with_manifest(history, tables, manifest)


def test_p6_accepts_disk_crlf_and_head_lf_rejects_one_byte_change() -> None:
    p6_disk = P6_PATH.read_bytes()
    p6_head = subprocess.check_output(
        ["git", "show", "HEAD:reports/p6/submission_manifest.json"],
        cwd=ROOT,
    )
    p6_lf = p6_head.replace(b"\r\n", b"\n")
    p6_crlf = p6_lf.replace(b"\n", b"\r\n")

    assert vp7.verify_p6_bytes(p6_disk) in vp7.P6_ALLOWED_SHA256
    assert p6_disk.replace(b"\r\n", b"\n") == p6_lf
    assert vp7.verify_p6_bytes(p6_crlf) == vp7.P6_DISK_CRLF_SHA256
    assert vp7.verify_p6_bytes(p6_lf) == vp7.P6_HEAD_LF_SHA256

    # Flip 1 byte in payload (not CRLF/LF) on both authenticated byte forms
    corrupted_crlf = bytearray(p6_crlf)
    idx = corrupted_crlf.index(b"e")
    corrupted_crlf[idx] = ord("f")
    with pytest.raises(ValueError, match="P6 manifest changed"):
        vp7.verify_p6_bytes(bytes(corrupted_crlf))

    corrupted_lf = bytearray(p6_lf)
    idx = corrupted_lf.index(b"e")
    corrupted_lf[idx] = ord("f")
    with pytest.raises(ValueError, match="P6 manifest changed"):
        vp7.verify_p6_bytes(bytes(corrupted_lf))

    # Bare CR byte must be rejected
    with pytest.raises(ValueError, match="P6 manifest changed"):
        vp7.verify_p6_bytes(p6_lf.replace(b"\n", b"\r", 1))


def test_p7_text_files_and_verifier_match_git_lf() -> None:
    tracked = [
        "reports/p7/REPORT_P7.md",
        "reports/p7/report_p7.tex",
        "reports/p7/p7_tables.tex",
        "reports/p7/QA_P7.md",
        "reports/p7/DEMO_P7.md",
        "reports/p7/submission_manifest.json",
        "scripts/verify_p7_consistency.py",
        "tests/test_verify_p7_consistency.py",
    ]
    for rel in tracked:
        raw = (ROOT / rel).read_bytes()
        assert b"\r" not in raw, f"CR found in {rel}"
        h_filt = subprocess.check_output(["git", "hash-object", rel], cwd=ROOT).decode().strip()
        h_nofilt = subprocess.check_output(["git", "hash-object", "--no-filters", rel], cwd=ROOT).decode().strip()
        assert h_filt == h_nofilt, f"git filter mismatch for {rel}: {h_filt} vs {h_nofilt}"


@pytest.mark.parametrize(
    ("mutator_name", "field_path", "bad_value"),
    [
        ("scientific_certified_true", ("scientific_certified",), True),
        ("scientific_certified_int", ("scientific_certified",), 0),
        ("g3_pass", ("interpretation", "G3"), "PASS"),
        ("g2_wrong", ("interpretation", "G2"), "PASS"),
        ("pages_wrong", ("pages",), 1),
        ("pages_bool", ("pages",), True),
        ("tables_wrong", ("tables",), 0),
        ("tables_bool", ("tables",), False),
        ("table_rows_wrong", ("table_rows",), 1),
        ("questions_wrong", ("questions",), 0),
        ("seed_neg_one", ("seed",), -1),
        ("seed_bool", ("seed",), True),
        ("slides_wrong", ("slides",), 15),
        ("pptx_tables_wrong", ("pptx_tables",), 0),
        ("pptx_charts_wrong", ("pptx_charts",), 0),
        ("pptx_workbooks_wrong", ("pptx_workbooks",), 0),
        ("pptx_notes_wrong", ("pptx_notes",), 0),
        ("schema_version_wrong", ("schema_version",), "v0"),
        ("experiment_id_empty", ("experiment_id",), ""),
        ("protocol_version_wrong", ("protocol_version",), "v0.9"),
        ("git_commit_zeros", ("git", "commit"), "0" * 40),
        ("git_commit_unreachable", ("git", "commit"), "f" * 40),
        ("git_dirty_int", ("git", "dirty_state"), 1),
        ("inputs_data_hash_zeros", ("inputs", "data_hash"), "0" * 64),
        ("inputs_config_hash_wrong", ("inputs", "config_hash"), "a" * 64),
        ("env_python_empty", ("environment", "python"), ""),
        ("hw_cpu_empty", ("hardware", "cpu"), ""),
        ("access_state_locked", ("access", "state"), "locked"),
        ("access_state_invalid", ("access", "state"), "prod"),
        ("access_actor_empty", ("access", "actor_or_runner"), ""),
    ],
)
def test_manifest_single_field_mutation_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    mutator_name: str,
    field_path: tuple[str, ...],
    bad_value: Any,
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    target: Any = mutated
    for key in field_path[:-1]:
        target = target[key]
    target[field_path[-1]] = bad_value
    with pytest.raises(ValueError):
        _run_verify_with_manifest(history, tables, mutated)


@pytest.mark.parametrize("missing_key", sorted(vp7.REQUIRED_MANIFEST_KEYS))
def test_missing_required_manifest_key_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    missing_key: str,
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated.pop(missing_key)
    with pytest.raises(ValueError, match="Missing required manifest keys"):
        _run_verify_with_manifest(history, tables, mutated)


@pytest.mark.parametrize("src_key", vp7.REQUIRED_GOVERNANCE_SOURCES)
def test_missing_each_governance_source_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    src_key: str,
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated["sources_sha256"].pop(src_key)
    with pytest.raises(ValueError, match="Missing required governance source"):
        _run_verify_with_manifest(history, tables, mutated)


def test_tampered_source_hash_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated["sources_sha256"]["configs/protocol_v1.yaml"] = "0" * 64
    with pytest.raises(ValueError, match="Source hash mismatch"):
        _run_verify_with_manifest(history, tables, mutated)


def test_p6_sources_accepts_head_lf_hash(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated["sources_sha256"][vp7.P6_REL] = vp7.P6_HEAD_LF_SHA256
    _run_verify_with_manifest(history, tables, mutated)

    bad = copy.deepcopy(manifest)
    bad["sources_sha256"][vp7.P6_REL] = "0" * 64
    with pytest.raises(ValueError, match="Source hash mismatch"):
        _run_verify_with_manifest(history, tables, bad)


def test_pdf_unicode_clean_zero_ethiopic() -> None:
    pdf_path = ROOT / "reports/p7/report_p7.pdf"
    pymupdf = vp7._import_pymupdf()
    with pymupdf.open(pdf_path) as doc:
        n_pages = len(doc)
        eth_total = sum(
            1
            for page in doc
            for ch in page.get_text()
            if 0x1200 <= ord(ch) <= 0x137F
        )
    assert eth_total == 0
    pages_checked, eth_checked = vp7._verify_pdf(pdf_path, n_pages)
    assert pages_checked == n_pages
    assert eth_checked == 0


def test_protocol_matrix_rejects_bad_status_missing_path_or_spoofed_evidence() -> None:
    entries = vp7.protocol_matrix_data()
    expected = [e["item"] for e in entries]
    vp7._verify_protocol_matrix(entries, expected, entries)

    bad_status = copy.deepcopy(entries)
    bad_status[1]["status"] = "WAIVED"
    with pytest.raises(ValueError, match="Invalid status"):
        vp7._verify_protocol_matrix(bad_status, expected, entries)

    bad_path = copy.deepcopy(entries)
    bad_path[0]["evidence_path"] = "outputs/does_not_exist.json"
    with pytest.raises(ValueError, match="Missing evidence path"):
        vp7._verify_protocol_matrix(bad_path, expected, entries)

    # P7-AUD-06: NOT_FOUND item spoofed as EXECUTED with unrelated existing Markdown file
    spoof_md = copy.deepcopy(entries)
    spoof_md[1]["status"] = "EXECUTED"
    spoof_md[1]["evidence_path"] = "reports/p7/DEMO_P7.md"
    with pytest.raises(ValueError, match="must be JSON"):
        vp7._verify_protocol_matrix(spoof_md, expected, entries)

    # P7-AUD-06: NOT_FOUND item spoofed as EXECUTED pointing to real W8 JSON with nonexistent key
    spoof_missing_key = copy.deepcopy(entries)
    spoof_missing_key[1]["status"] = "EXECUTED"
    spoof_missing_key[1]["evidence_path"] = "outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json"
    spoof_missing_key[1]["evidence_key"] = "m4_summary.H1_sensitivity.delta_RR_stable_subset"
    with pytest.raises(ValueError, match="Missing JSON key"):
        vp7._verify_protocol_matrix(spoof_missing_key, expected, entries)

    # P7-AUD-06: NOT_FOUND item spoofed as EXECUTED reusing an existing key in W8 JSON
    spoof_reused_key = copy.deepcopy(entries)
    spoof_reused_key[1]["status"] = "EXECUTED"
    spoof_reused_key[1]["evidence_path"] = "outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json"
    spoof_reused_key[1]["evidence_key"] = "m4_summary.H1_LOTO"
    with pytest.raises(ValueError, match="Protocol sensitivity matrix mismatch"):
        vp7._verify_protocol_matrix(spoof_reused_key, expected, entries)


@pytest.mark.parametrize(
    ("parent_key", "sub_key"),
    [
        ("git", "commit"),
        ("git", "dirty_state"),
        ("inputs", "data_hash"),
        ("environment", "os"),
        ("hardware", "ram"),
        ("access", "timestamp"),
    ],
)
def test_missing_nested_schema_subfield_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    parent_key: str,
    sub_key: str,
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated[parent_key].pop(sub_key)
    with pytest.raises(ValueError):
        _run_verify_with_manifest(history, tables, mutated)


def test_manifest_spoofed_protocol_matrix_fails_end_to_end(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated["protocol_sensitivity_matrix"][1] = {
        "item": "delta_RR_stable_subset",
        "status": "EXECUTED",
        "evidence_path": "reports/p7/DEMO_P7.md",
        "evidence_key": "m4_summary.H1_LOTO",
        "note": "Spoofed completion",
    }
    with pytest.raises(ValueError):
        _run_verify_with_manifest(history, tables, mutated)


def test_new_audit_evidence_tables_content(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, tables, _ = baseline
    # P7-A01: NegControl
    nc = tables["NegControl"]
    assert len(nc) == 11  # header + 9 transitions + pooled
    assert nc[1] == ["T01 → T02", "57", "494", "11,54%"]
    assert nc[9] == ["T09 → T10", "117", "4.256", "2,75%"]
    # P7-A03: HtwoDecomp
    h2d = tables["HtwoDecomp"]
    assert h2d[1][1:3] == ["4.930", "55,41%"]
    assert h2d[2][1:3] == ["3.353", "37,68%"]
    assert h2d[3][1:3] == ["615", "6,91%"]
    assert h2d[4][3] == "−0,05270"
    # P7-A04: HthreeStruct
    h3s = dict((row[0], row[1]) for row in tables["HthreeStruct"][1:])
    assert h3s["Dòng đường đi × chuyển tiếp"] == "65.844"
    assert h3s["Tổ hợp (chuyển tiếp, đầu, chuỗi quan hệ)"] == "35.308"
    assert h3s["Gold thuộc tập đáp án hợp lệ"] == "65.844/65.844"
    assert h3s["Dòng có >1 đáp án hợp lệ"] == "60.750 (92,26%)"


# P7-R01: Git commit lineage verification against declared git.commit
PARENT_WITHOUT_DEV128 = "07a34757d9be2b5e46b3313398017ef87b79d06f"
OLDER_WITH_DIFF_CONTENT = "b4815cd1ea67cbdc7982dc9d8a8f2ee950016814"


@pytest.mark.parametrize("dirty_state", [False, True])
def test_p7_r01_declared_commit_missing_blocks_csv_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    dirty_state: bool,
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated["git"]["commit"] = PARENT_WITHOUT_DEV128
    mutated["git"]["dirty_state"] = dirty_state
    with pytest.raises(ValueError, match=r"Missing Git blob.*blocks\.csv"):
        _run_verify_with_manifest(history, tables, mutated)


def test_p7_r01_declared_commit_wrong_blob_content_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, _, manifest = baseline
    subset = {
        "configs/protocol_v1.yaml": manifest["sources_sha256"]["configs/protocol_v1.yaml"],
    }
    with pytest.raises(ValueError, match=r"Git blob hash mismatch.*configs/protocol_v1\.yaml"):
        vp7._verify_git_commit_lineage(OLDER_WITH_DIFF_CONTENT, subset)


def test_p7_r01_declared_commit_wrong_blob_content_end_to_end_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated["git"]["commit"] = OLDER_WITH_DIFF_CONTENT
    mutated["git"]["dirty_state"] = False
    with pytest.raises(ValueError, match=r"Missing Git blob|Git blob hash mismatch"):
        _run_verify_with_manifest(history, tables, mutated)


def test_p7_r01_declared_commit_valid_and_p6_crlf_lf_compat(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, _, manifest = baseline
    declared_commit = manifest["git"]["commit"]
    combined = {**manifest["historical_sha256"], **manifest["sources_sha256"]}

    # Real manifest commit passes with CRLF P6 hash (working tree convention)
    tracked_n, local_n = vp7._verify_git_commit_lineage(declared_commit, combined)
    assert tracked_n > 0
    assert local_n > 0
    assert tracked_n + local_n == len(combined)

    # Also passes with authenticated LF P6 hash
    combined_lf = dict(combined)
    combined_lf[vp7.P6_REL] = vp7.P6_HEAD_LF_SHA256
    assert vp7._verify_git_commit_lineage(declared_commit, combined_lf) == (tracked_n, local_n)

    # Rejects tampered P6 hash
    combined_bad_p6 = dict(combined)
    combined_bad_p6[vp7.P6_REL] = "1" * 64
    with pytest.raises(ValueError, match=r"Git blob hash mismatch.*reports/p6/submission_manifest\.json"):
        vp7._verify_git_commit_lineage(declared_commit, combined_bad_p6)


def test_p7_r01_local_only_artifacts_not_required_in_git_commit(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, _, manifest = baseline
    local_only = {
        "outputs/w8_locked_s418_20261225/m2_entity_drift.parquet": manifest["sources_sha256"][
            "outputs/w8_locked_s418_20261225/m2_entity_drift.parquet"
        ],
        "runs/p3_full168_r3_audit_20261225/audit.log": manifest["sources_sha256"][
            "runs/p3_full168_r3_audit_20261225/audit.log"
        ],
    }
    tracked_n, local_n = vp7._verify_git_commit_lineage(PARENT_WITHOUT_DEV128, local_only)
    assert (tracked_n, local_n) == (0, 2)


def test_p7_r01_raw_crlf_csv_blob_mismatch_detected(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, _, manifest = baseline
    declared_commit = manifest["git"]["commit"]
    blocks_rel = "reports/sedqr_dev128_20261225_v1/blocks.csv"
    real_hash = manifest["sources_sha256"][blocks_rel]
    assert vp7._verify_git_commit_lineage(declared_commit, {blocks_rel: real_hash}) == (1, 0)

    # Wrong hash (e.g. LF-normalized instead of raw CRLF bound by -text) must fail
    raw_bytes = (ROOT / blocks_rel).read_bytes()
    lf_hash = vp7.sha_bytes(raw_bytes.replace(b"\r\n", b"\n"))
    assert lf_hash != real_hash
    with pytest.raises(ValueError, match=r"Git blob hash mismatch.*blocks\.csv"):
        vp7._verify_git_commit_lineage(declared_commit, {blocks_rel: lf_hash})


# P7-R01 round 2: index independence, fixed 39/28 canonical sets, and fail-closed Git checks
@pytest.mark.parametrize("dirty_state", [False, True])
def test_p7_r01_nonexistent_git_index_still_rejects_bad_commit(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    dirty_state: bool,
) -> None:
    history, tables, manifest = baseline
    fake_index = tmp_path / "nonexistent_git.index"
    assert not fake_index.exists()
    monkeypatch.setenv("GIT_INDEX_FILE", str(fake_index))

    mutated = copy.deepcopy(manifest)
    mutated["git"]["commit"] = PARENT_WITHOUT_DEV128
    mutated["git"]["dirty_state"] = dirty_state
    with pytest.raises(ValueError, match=r"Missing Git blob.*blocks\.csv"):
        _run_verify_with_manifest(history, tables, mutated)


def test_p7_r01_index_hiding_dev128_still_rejects_parent_commit(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    history, tables, manifest = baseline
    tmp_index = tmp_path / "index_without_dev128"
    shutil.copy2(ROOT / ".git" / "index", tmp_index)
    dev128_files = [
        "reports/sedqr_dev128_20261225_v1/README.md",
        "reports/sedqr_dev128_20261225_v1/blocks.csv",
        "reports/sedqr_dev128_20261225_v1/estimates.csv",
        "reports/sedqr_dev128_20261225_v1/manifest.json",
        "reports/sedqr_dev128_20261225_v1/paired.csv",
    ]
    subprocess.run(
        ["git", "rm", "--cached", "--quiet", "--", *dev128_files],
        cwd=ROOT,
        env={**os.environ, "GIT_INDEX_FILE": str(tmp_index)},
        check=True,
    )
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_index))

    mutated = copy.deepcopy(manifest)
    mutated["git"]["commit"] = PARENT_WITHOUT_DEV128
    mutated["git"]["dirty_state"] = True
    with pytest.raises(ValueError, match=r"Missing Git blob.*blocks\.csv"):
        _run_verify_with_manifest(history, tables, mutated)


def test_p7_r01_index_tracking_local_parquet_still_accepts_valid_commit(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _, _, manifest = baseline
    tmp_index = tmp_path / "index_with_local_parquet"
    shutil.copy2(ROOT / ".git" / "index", tmp_index)
    # Use an existing blob OID from the repo so .git/objects is never modified.
    sample_oid = subprocess.check_output(
        ["git", "rev-parse", f"{manifest['git']['commit']}:configs/protocol_v1.yaml"],
        cwd=ROOT,
        text=True,
    ).strip()
    local_parquet = "outputs/w8_locked_s418_20261225/m2_entity_drift.parquet"
    subprocess.run(
        ["git", "update-index", "--add", "--cacheinfo", f"100644,{sample_oid},{local_parquet}"],
        cwd=ROOT,
        env={**os.environ, "GIT_INDEX_FILE": str(tmp_index)},
        check=True,
    )
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_index))

    combined = {**manifest["historical_sha256"], **manifest["sources_sha256"]}
    tracked_n, local_n = vp7._verify_git_commit_lineage(
        manifest["git"]["commit"],
        combined,
        require_complete=True,
    )
    assert (tracked_n, local_n) == (39, 28)


def test_p7_r01_missing_git_dir_fails_closed(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _, _, manifest = baseline
    monkeypatch.setattr(vp7, "ROOT", tmp_path)
    combined = {**manifest["historical_sha256"], **manifest["sources_sha256"]}
    with pytest.raises(ValueError, match=r"Missing \.git"):
        vp7._verify_git_commit_lineage(manifest["git"]["commit"], combined)


def test_p7_r01_git_binary_unavailable_fails_closed(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, manifest = baseline
    combined = {**manifest["historical_sha256"], **manifest["sources_sha256"]}

    def raise_missing(*args: Any, **kwargs: Any) -> Any:
        raise FileNotFoundError("git executable not found")

    monkeypatch.setattr(vp7.subprocess, "run", raise_missing)
    with pytest.raises(ValueError, match=r"Git unavailable"):
        vp7._verify_git_commit_lineage(manifest["git"]["commit"], combined)


def test_p7_r01_unclassified_or_incomplete_lineage_fails(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, _, manifest = baseline
    combined = {**manifest["historical_sha256"], **manifest["sources_sha256"]}
    assert len(vp7.CANONICAL_GIT_SOURCES) == 39
    assert len(vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS) == 28
    assert vp7.CANONICAL_GIT_SOURCES.isdisjoint(vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS)
    assert set(combined) == (vp7.CANONICAL_GIT_SOURCES | vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS)

    with_extra = dict(combined)
    with_extra["docs/unlisted_exempt.md"] = "a" * 64
    with pytest.raises(ValueError, match=r"Unclassified lineage source path"):
        vp7._verify_git_commit_lineage(manifest["git"]["commit"], with_extra)

    missing_one = dict(combined)
    missing_one.pop("reports/sedqr_dev128_20261225_v1/blocks.csv")
    with pytest.raises(ValueError, match=r"Missing canonical Git source"):
        vp7._verify_git_commit_lineage(manifest["git"]["commit"], missing_one, require_complete=True)


# P7 v3: E3 spillover, Dev128 paired NPZ verification, and M2-EXT-E3 EOL-pair checks
def test_p7_v3_e3_spillover_order_and_far_columns(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, tables, _ = baseline
    sp = tables["Spillover"]
    assert sp[0] == ["KG / nhánh", "Xa chung", "Xa khác", "SED⁺ ≥ 2", "δ > Q95", "TPR@5"]
    assert sp[1:] == [
        ["WN18RR random", "5,964%", "1,313%", "18/192", "82/192", "86/192"],
        ["WN18RR degree", "6,888%", "2,312%", "48/192", "111/192", "102/192"],
        ["FACT S1 random", "4,349%", "11,334%", "192/192", "155/192", "116/192"],
        ["FACT S1 degree", "4,562%", "11,869%", "190/192", "137/192", "105/192"],
        ["RELATION S1 random", "25,322%", "21,563%", "192/192", "164/192", "148/192"],
        ["RELATION S1 degree", "20,622%", "22,119%", "192/192", "160/192", "149/192"],
    ]

    # Swapping far_isolated and shared_relation_far must trigger ValueError in builder
    rows_raw = json.loads((vp7.E3 / "rows.json").read_bytes())
    swapped = copy.deepcopy(rows_raw)
    for r in swapped:
        if r.get("bucket") == -1 and r.get("dataset") == "WN18RR" and r.get("arm") == "iv_random":
            p = r["propagation"]
            p["shared_relation_far"], p["far_isolated"] = p["far_isolated"], p["shared_relation_far"]
    built_swapped = vp7._build_e3_spillover(swapped)
    assert built_swapped[1][1] == "1,313%" and built_swapped[1][2] == "5,964%"
    assert built_swapped != sp

    # Wrong WN18RR random target detection count (threshold/number drift) fails closed
    bad_sed = copy.deepcopy(rows_raw)
    for r in bad_sed:
        if r.get("bucket") == -1 and r.get("dataset") == "WN18RR" and r.get("arm") == "iv_random":
            r["sed2"] = 0.0
    with pytest.raises(ValueError, match="Unexpected WN18RR random target detections"):
        vp7._build_e3_spillover(bad_sed)


def test_p7_v3_dev128_paired_table_and_npz_hash_guards(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
    tmp_path: Path,
) -> None:
    _, tables, _ = baseline
    dp = tables["DevPaired"]
    assert dp[1:] == [
        ["Tăng trưởng thuần túy", "4,24574%", "38.877", "—"],
        ["Nối lại cạnh (không chạm)", "46,89040%", "38.877", "—"],
        ["Chênh lệch (nối lại − tăng trưởng)", "+42,64466 đpt", "38.877", "128/128"],
    ]

    dev_m = vp7.read(vp7.QR / "manifest.json")
    scores_dir = ROOT / "outputs/sedqr_dev128_20261225_v1_scores"

    # Tampered NPZ hash in manifest fails closed
    bad_hash_m = copy.deepcopy(dev_m)
    first_npz = sorted(
        k
        for k in bad_hash_m["artifacts"]["hashes"]
        if k.startswith("outputs/sedqr_dev128_20261225_v1_scores/") and k.endswith(".npz")
    )[0]
    bad_hash_m["artifacts"]["hashes"][first_npz] = "0" * 64
    with pytest.raises(ValueError, match="Dev128 NPZ hash mismatch"):
        vp7._build_dev_paired(bad_hash_m, scores_dir)

    # Missing NPZ file fails closed
    with pytest.raises(ValueError, match="Missing Dev128 NPZ"):
        vp7._build_dev_paired(dev_m, tmp_path)

    # Missing NPZ entry (e.g. dropping 1 block) fails closed
    dropped_m = copy.deepcopy(dev_m)
    dropped_m["artifacts"]["hashes"].pop(first_npz)
    with pytest.raises(ValueError, match="Expected 128 pinned Dev128 NPZ entries"):
        vp7._build_dev_paired(dropped_m, scores_dir)


def test_p7_v3_e3_report_eol_pair_and_tamper_guard(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    history, tables, manifest = baseline
    e3_rel = vp7.E3_REPORT_REL
    e3_disk = (ROOT / e3_rel).read_bytes()
    e3_blob = subprocess.check_output(
        ["git", "cat-file", "-p", f"{manifest['git']['commit']}:{e3_rel}"],
        cwd=ROOT,
    )
    e3_lf = e3_blob.replace(b"\r\n", b"\n")
    e3_crlf = e3_lf.replace(b"\n", b"\r\n")
    allowed, head_lf, label = vp7.EOL_PAIR_SOURCES[e3_rel]

    assert vp7._verify_eol_pair_bytes(e3_disk, allowed, head_lf, label) in allowed
    assert e3_disk.replace(b"\r\n", b"\n") == e3_lf
    assert vp7._verify_eol_pair_bytes(e3_crlf, allowed, head_lf, label) == vp7.E3_REPORT_DISK_CRLF_SHA256
    assert vp7._verify_eol_pair_bytes(e3_lf, allowed, head_lf, label) == vp7.E3_REPORT_HEAD_LF_SHA256

    # Reject 1-byte payload mutation on both authenticated CRLF and LF forms
    corrupted_crlf = bytearray(e3_crlf)
    corrupted_crlf[0] ^= 0x01
    with pytest.raises(ValueError, match="E3 report changed"):
        vp7._verify_eol_pair_bytes(bytes(corrupted_crlf), allowed, head_lf, label)

    corrupted_lf = bytearray(e3_lf)
    corrupted_lf[0] ^= 0x01
    with pytest.raises(ValueError, match="E3 report changed"):
        vp7._verify_eol_pair_bytes(bytes(corrupted_lf), allowed, head_lf, label)

    # Bare CR byte must be rejected
    with pytest.raises(ValueError, match="E3 report changed"):
        vp7._verify_eol_pair_bytes(e3_lf.replace(b"\n", b"\r", 1), allowed, head_lf, label)

    # Simulate LF checkout (eol=lf) through _verify_sources_map & _verify_git_commit_lineage
    # without modifying disk files or .git
    live_lf = vp7.sources()
    live_lf[e3_rel] = vp7.E3_REPORT_HEAD_LF_SHA256
    live_lf[vp7.P6_REL] = vp7.P6_HEAD_LF_SHA256
    vp7._verify_sources_map(manifest["sources_sha256"], live_lf)

    rec_lf = dict(manifest["sources_sha256"])
    rec_lf[e3_rel] = vp7.E3_REPORT_HEAD_LF_SHA256
    rec_lf[vp7.P6_REL] = vp7.P6_HEAD_LF_SHA256
    vp7._verify_sources_map(rec_lf, live_lf)
    assert vp7._verify_git_commit_lineage(
        manifest["git"]["commit"],
        {e3_rel: vp7.E3_REPORT_HEAD_LF_SHA256, vp7.P6_REL: vp7.P6_HEAD_LF_SHA256},
    ) == (2, 0)

    # Wrong LF-checkout content must still fail closed
    bad_live_lf = dict(live_lf)
    bad_live_lf[e3_rel] = "0" * 64
    with pytest.raises(ValueError, match=r"Source hash mismatch.*M2-EXT-E3-20261222\.md"):
        vp7._verify_sources_map(rec_lf, bad_live_lf)

    # Missing E3 report from sources_sha256 fails closed
    mutated = copy.deepcopy(manifest)
    mutated["sources_sha256"].pop(e3_rel)
    with pytest.raises(ValueError, match="sources_sha256 keys mismatch"):
        _run_verify_with_manifest(history, tables, mutated)


def test_p7_v4_dev128_csv_keep_minus_text_attr() -> None:
    csvs = [
        "reports/sedqr_dev128_20261225_v1/blocks.csv",
        "reports/sedqr_dev128_20261225_v1/estimates.csv",
        "reports/sedqr_dev128_20261225_v1/paired.csv",
    ]
    out = subprocess.check_output(["git", "check-attr", "text", "--", *csvs], cwd=ROOT, text=True)
    for rel in csvs:
        assert f"{rel}: text: unset" in out


def test_p7_v4_demo_lists_all_67_sources_and_128_npz() -> None:
    demo_txt = (ROOT / "reports/p7/DEMO_P7.md").read_text(encoding="utf-8")
    for rel in sorted(vp7.CANONICAL_GIT_SOURCES | vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS):
        assert rel in demo_txt, f"Missing source in DEMO_P7.md: {rel}"
    assert "outputs/sedqr_dev128_20261225_v1_scores/*.npz" in demo_txt
    assert "reports/sedqr_dev128_20261225_v1/manifest.json" in demo_txt
    assert "128" in demo_txt


def test_p7_v4_wording_date_notes_and_report_c_limitation() -> None:
    import zipfile
    from xml.etree import ElementTree as ET

    report_txt = (ROOT / "reports/p7/REPORT_P7.md").read_text(encoding="utf-8")
    tex_txt = (ROOT / "reports/p7/report_p7.tex").read_text(encoding="utf-8")
    assert "P7 v4 / 26.12.2026" in report_txt
    assert "P7 v4" in tex_txt and "26.12.2026" in tex_txt
    assert "(Bảng 3b), tỷ lệ lan truyền xa `shared_relation_far` và `far_isolated` đổi dấu" not in report_txt
    assert r"(Bảng 3b), lan truyền xa \texttt{shared\_relation\_far} và \texttt{far\_isolated} đổi dấu" not in tex_txt
    assert "chênh lệch giữa hai tỷ lệ lan truyền xa `shared_relation_far` và `far_isolated` đổi dấu" in report_txt
    assert r"chênh lệch hai tỷ lệ lan truyền xa \texttt{shared\_relation\_far} và \texttt{far\_isolated} đổi dấu" in tex_txt
    assert "9f047fa4" in report_txt and "9f047fa4" in tex_txt
    assert "không phụ thuộc" in report_txt and "không phụ thuộc" in tex_txt

    with zipfile.ZipFile(ROOT / "reports/p7/Defense_P7.pptx") as deck:
        s1 = " ".join(ET.fromstring(deck.read("ppt/slides/slide1.xml")).itertext())
        n15 = " ".join(ET.fromstring(deck.read("ppt/notesSlides/notesSlide15.xml")).itertext())
        n17 = " ".join(ET.fromstring(deck.read("ppt/notesSlides/notesSlide17.xml")).itertext())
    assert "P7 v4" in s1 and "26.12.2026" in s1
    assert "25/12/2026" not in s1 and "Bảo vệ" not in s1
    assert "tr. 11 và 16" in n15
    assert "P7 v4" in n17


def test_p7_v3_rejects_growth_as_retrain_confusion_in_report(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, tables, _ = baseline
    # Confirm retrain baselines stay strictly separate from Dev128 growth (4.24574%)
    ext = dict((row[0], row[1:]) for row in tables["External"][1:])
    assert ext["WN18RR"][:2] == ["5,44%", "0,24%"]
    assert ext["FACT S1"][:2] == ["5,14%", "30,45%"]
    assert ext["RELATION S1"][:2] == ["5,08%", "20,72%"]
    report_txt = (ROOT / "reports/p7/REPORT_P7.md").read_text(encoding="utf-8")
    assert "không phải retrain" in report_txt
    assert "4,24574%" in report_txt and "46,89040%" in report_txt
