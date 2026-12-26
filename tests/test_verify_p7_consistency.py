"""Regression, unit, and integration tests for scripts/verify_p7_consistency.py."""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import patch
from xml.etree import ElementTree as ET

import numpy as np
import pytest

from scripts import verify_p7_consistency as vp7

ROOT = Path(__file__).resolve().parents[1]
P6_PATH = ROOT / "reports/p6/submission_manifest.json"
MANIFEST_PATH = ROOT / "reports/p7/submission_manifest.json"
DEV128_MANIFEST_PATH = ROOT / "reports/sedqr_dev128_20261225_v1/manifest.json"
W8_MANIFEST_REL = "outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json"
G2_CERT_REL = "outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/m1_s418_descriptive_g2_cert.json"

# Pinned historical commits inspected by lineage regression tests.
DECLARED_GIT_COMMIT = "009bfa820ba33e6ae637f74aa552e65ae0bb5579"
PARENT_WITHOUT_DEV128 = "07a34757d9be2b5e46b3313398017ef87b79d06f"
OLDER_WITH_DIFF_CONTENT = "b4815cd1ea67cbdc7982dc9d8a8f2ee950016814"
PINNED_HISTORICAL_COMMITS = frozenset(
    {
        DECLARED_GIT_COMMIT,
        PARENT_WITHOUT_DEV128,
        OLDER_WITH_DIFF_CONTENT,
    }
)


def _load_dev128_npz_paths() -> tuple[str, ...]:
    doc = json.loads(DEV128_MANIFEST_PATH.read_bytes())
    paths = sorted(
        rel
        for rel in doc["artifacts"]["hashes"]
        if rel.startswith("outputs/sedqr_dev128_20261225_v1_scores/") and rel.endswith(".npz")
    )
    assert len(paths) == 128, f"Expected 128 pinned Dev128 NPZ paths, got {len(paths)}"
    return tuple(paths)


# Derived strictly from canonical 28 local-only artifacts + 128 pinned Dev128 NPZ files (156 total).
PRIVATE_LOCAL_FILES: tuple[str, ...] = tuple(
    sorted(set(vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS) | set(_load_dev128_npz_paths()))
)
PRIVATE_DATASET_DIRS: tuple[str, ...] = tuple(
    sorted({"/".join(Path(p).parts[:2]) for p in PRIVATE_LOCAL_FILES})
)


# Independent frozen W8 reference constants (from approved commit 87bcd4a / locked W8 manifest).
# Never derived from the manifest under test.
PINNED_W8_PROTOCOL_VERSION = "v1.0-frozen"
PINNED_W8_INPUTS: dict[str, str] = {
    "data_hash": "866c4d797c2f8b78904a253e50451e58672991c81c26680ff5a2c9ed04fe8ab3",
    "snapshot_hash": "be4494e0ed8974ccf2e26a62fec806668fd1de94d064b71984f8dc6a2a47bf1f",
    "query_hash": "af8b4fa3172121c601dadbe48bf793da00c3d0d2f45833bf988e015dab367dfc",
    "entity_map_hash": "5e00514bd80f77ae7c2d4bbe95b2fe3b2437d59c9a6780a812983409a94d6096",
    "relation_map_hash": "a3f2ed64048db4766dbfdb415387d3f20d4d939edb0d02413f61d20c585ac31f",
    "config_hash": "8978922030175df1eab77e5c4ad8c973d6c8699d33bbddd78dad25ea9ea64b19",
}
PINNED_G2_CERT_STATUS = "PASS_WITH_DESCRIPTIVE_G2"
PINNED_T06_SENS = 68 / 248
PINNED_T10_SENS = 126 / 426


def _has_any_private_dataset(root: Path | None = None) -> bool:
    base = ROOT if root is None else root
    return any((base / rel).exists() for rel in (*PRIVATE_DATASET_DIRS, *PRIVATE_LOCAL_FILES))


def _require_private_datasets(root: Path | None = None) -> None:
    """Skip integration tests ONLY when ALL 11 out-of-Git dataset roots and 156 local files are absent.

    If ANY dataset root or file exists (even partially, empty, or with a lone fake manifest),
    do NOT skip so the test fails loudly on broken local evidence.
    """
    if not _has_any_private_dataset(root):
        pytest.skip(
            "Out-of-Git P7 private datasets are absent "
            "(tracked-only checkout: none of 11 dataset roots / 156 local files exist)."
        )


def _require_git_commit(commit: str, root: Path | None = None) -> None:
    """Skip ONLY when a pinned historical commit is genuinely missing in a real shallow repository.

    Requires ALL of:
      1) `commit` is in `PINNED_HISTORICAL_COMMITS`.
      2) `git rev-parse --show-toplevel` exits 0, stderr empty, and matches `base.resolve()`
         (prevents Git from walking up to a parent repository).
      3) `git rev-parse --is-shallow-repository` exits 0, stderr empty, and exact stdout `true`.
      4) `git cat-file --batch-check` on the RAW SHA (no `^{commit}` suffix) exits 0,
         stderr completely empty, and exact stdout `<commit> missing\\n`.
    Never swallows fake SHAs, exit 128, non-empty stderr, broken Git binaries, corrupted repos,
    wrong object types, malformed output, parent repos, or non-shallow repositories.
    """
    if commit not in PINNED_HISTORICAL_COMMITS:
        return
    base = (ROOT if root is None else root).resolve()
    top_res = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=base,
        capture_output=True,
        check=False,
    )
    if top_res.returncode != 0 or top_res.stderr:
        return
    try:
        top_path = Path(top_res.stdout.decode("utf-8").strip()).resolve()
    except (OSError, UnicodeDecodeError):
        return
    if top_path != base:
        return

    shallow_res = subprocess.run(
        ["git", "rev-parse", "--is-shallow-repository"],
        cwd=base,
        capture_output=True,
        check=False,
    )
    if shallow_res.returncode != 0 or shallow_res.stderr or shallow_res.stdout.strip() != b"true":
        return

    check_res = subprocess.run(
        ["git", "cat-file", "--batch-check"],
        cwd=base,
        input=(commit + "\n").encode("ascii"),
        capture_output=True,
        check=False,
    )
    if (
        check_res.returncode == 0
        and check_res.stderr == b""
        and check_res.stdout.replace(b"\r\n", b"\n") == f"{commit} missing\n".encode("ascii")
    ):
        pytest.skip(f"Shallow Git clone lacks pinned historical commit {commit[:12]}.")


def _parse_tracked_tables() -> dict[str, vp7.Table]:
    """Parse all 23 Markdown tables from tracked REPORT_P7.md in p7_tables.tex order."""
    report = (ROOT / "reports/p7/REPORT_P7.md").read_text(encoding="utf-8")
    tex_names = re.findall(r"\\tbl(\w+)\{\}", (ROOT / "reports/p7/report_p7.tex").read_text(encoding="utf-8"))
    raw_tables: list[vp7.Table] = []
    lines = report.splitlines()
    i = 0
    while i < len(lines):
        if (
            lines[i].startswith("| ")
            and i + 1 < len(lines)
            and re.fullmatch(r"\| --- \|(?: ---:\s*\|)+", lines[i + 1])
        ):
            hdr = [c.strip() for c in lines[i].strip()[1:-1].split("|")]
            rows: vp7.Table = [hdr]
            j = i + 2
            while j < len(lines) and lines[j].startswith("| "):
                rows.append([c.strip() for c in lines[j].strip()[1:-1].split("|")])
                j += 1
            raw_tables.append(rows)
            i = j
        else:
            i += 1
    assert len(raw_tables) == len(tex_names) == 23
    by_name = dict(zip(tex_names, raw_tables, strict=True))
    tex_order = re.findall(r"\\newcommand\{\\tbl(\w+)\}", (ROOT / "reports/p7/p7_tables.tex").read_text(encoding="utf-8"))
    return {k: by_name[k] for k in tex_order}


def _make_minimal_w8_fixture() -> dict[str, Any]:
    """Minimal W8 fixture built strictly from independent pinned constants (zero manifest input)."""
    return {
        "protocol_version": PINNED_W8_PROTOCOL_VERSION,
        "inputs": copy.deepcopy(PINNED_W8_INPUTS),
        "m2_positive_control_by_transition": {
            "T05->T06": {"pooled": {"sensitivity_sed_ge_2": PINNED_T06_SENS}},
            "T09->T10": {"pooled": {"sensitivity_sed_ge_2": PINNED_T10_SENS}},
        },
        "m4_summary": {
            "H1_LOTO": {f"T0{i}->T0{i + 1}" if i < 9 else "T09->T10": {} for i in range(1, 10)},
            "H1_sensitivity": {
                "sed_plus_mean": {"status": "OK"},
                "sed_plus_max": {"status": "OK"},
                "signed_excess_median": {"status": "OK"},
                "control_log_degree": {"status": "OK"},
            },
        },
    }


@pytest.fixture(scope="module")
def manifest_doc() -> dict[str, Any]:
    return json.loads(MANIFEST_PATH.read_bytes())


@pytest.fixture(scope="module")
def tracked_verify_env(
    manifest_doc: dict[str, Any],
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[str, Any]:
    """Tracked-only verification env using independent pinned W8/G2 fixtures.

    Does NOT mock protocol_matrix_data(): real verifier logic computes the 5-item matrix from
    tracked configs/*.yaml + minimal independent W8 fixture JSON.
    """
    tmp = tmp_path_factory.mktemp("p7_tracked_env")
    w8_dir = tmp / "outputs/w8_locked_s418_20261225"
    w8_dir.mkdir(parents=True)
    w8_doc = _make_minimal_w8_fixture()
    g2_doc = {"status": PINNED_G2_CERT_STATUS}
    w8_path = w8_dir / "prod_m2_m3_m4_manifest.json"
    g2_path = tmp / "m1_s418_descriptive_g2_cert.json"
    w8_path.write_text(json.dumps(w8_doc), encoding="utf-8")
    g2_path.write_text(json.dumps(g2_doc), encoding="utf-8")
    return {
        "mode": "tracked",
        "history": dict(manifest_doc["historical_sha256"]),
        "tables": _parse_tracked_tables(),
        "manifest": manifest_doc,
        "sources": dict(manifest_doc["sources_sha256"]),
        "w8_dir": w8_dir,
        "w8_doc": w8_doc,
        "g2_doc": g2_doc,
        "w8_path": w8_path,
        "g2_path": g2_path,
    }


@pytest.fixture(scope="module")
def verify_ctx(
    manifest_doc: dict[str, Any],
    tracked_verify_env: dict[str, Any],
) -> dict[str, Any]:
    """Dual-mode context: real verifier with ZERO mocks when private datasets exist (or partial);
    independent tracked-only fixture ONLY when all 11 dataset roots and 156 local files are absent.
    """
    if _has_any_private_dataset():
        return {
            "mode": "real",
            "history": vp7.historical(),
            "tables": vp7.evidence(),
            "manifest": manifest_doc,
            "sources": vp7.sources(),
        }
    return tracked_verify_env


@pytest.fixture(scope="module")
def baseline(manifest_doc: dict[str, Any]) -> tuple[dict[str, str], dict[str, Any], dict[str, Any]]:
    _require_private_datasets()
    history = vp7.historical()
    tables = vp7.evidence()
    return history, tables, manifest_doc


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


def _run_verify_tracked(
    env: dict[str, Any],
    manifest: dict[str, Any],
) -> None:
    real_read = vp7.read
    real_verify_matrix = vp7._verify_protocol_matrix
    w8_real = (ROOT / W8_MANIFEST_REL).resolve()
    g2_real = (ROOT / G2_CERT_REL).resolve()
    manifest_real = MANIFEST_PATH.resolve()

    def fake_read(path: Path) -> dict[str, Any]:
        rp = path.resolve()
        if rp == manifest_real:
            return manifest
        if rp == w8_real:
            return env["w8_doc"]
        if rp == g2_real:
            return env["g2_doc"]
        return real_read(path)

    def fake_verify_matrix(entries: Any, expected_items: list[str], expected_entries: Any = None) -> None:
        # expected_entries comes directly from real vp7.protocol_matrix_data() (NOT mocked!).
        # Redirect only W8_MANIFEST_REL to the minimal independent fixture JSON on disk.
        rewritten = copy.deepcopy(entries)
        truth = copy.deepcopy(expected_entries)
        w8_fix_str = str(env["w8_path"])
        if isinstance(rewritten, list):
            for e in rewritten:
                if isinstance(e, dict) and e.get("evidence_path") == W8_MANIFEST_REL:
                    e["evidence_path"] = w8_fix_str
        if isinstance(truth, list):
            for t in truth:
                if isinstance(t, dict) and t.get("evidence_path") == W8_MANIFEST_REL:
                    t["evidence_path"] = w8_fix_str
        real_verify_matrix(rewritten, expected_items, truth)

    with (
        patch.object(vp7, "W", env["w8_dir"]),
        patch.object(vp7, "read", side_effect=fake_read),
        patch.object(vp7, "sources", return_value=dict(env["sources"])),
        patch.object(vp7, "_verify_protocol_matrix", side_effect=fake_verify_matrix),
    ):
        vp7.verify(env["tables"], env["history"])


def _run_verify_ctx(ctx: dict[str, Any], manifest: dict[str, Any]) -> None:
    if ctx["mode"] == "real":
        _run_verify_with_manifest(ctx["history"], ctx["tables"], manifest)
    else:
        _run_verify_tracked(ctx, manifest)


# ---------------------------------------------------------------------------
# Integration tests requiring real out-of-Git private datasets (outputs/, runs/)
# ---------------------------------------------------------------------------
def test_real_submission_passes(baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]]) -> None:
    history, tables, manifest = baseline
    _run_verify_with_manifest(history, tables, manifest)


def test_real_protocol_matrix_matches_w8_manifest(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    _, _, manifest = baseline
    entries = vp7.protocol_matrix_data()
    expected = [e["item"] for e in entries]
    vp7._verify_protocol_matrix(entries, expected, entries)
    assert manifest["protocol_sensitivity_matrix"] == entries


def test_real_end_to_end_negative_mutation_on_live_w8(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    history, tables, manifest = baseline
    mutated = copy.deepcopy(manifest)
    mutated["interpretation"]["G3"] = "PASS"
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

    # Swapping far_isolated and shared_relation_far must trigger mismatch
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


def test_p7_v3_e3_report_missing_fails_end_to_end(
    baseline: tuple[dict[str, str], dict[str, Any], dict[str, Any]],
) -> None:
    history, tables, real_m = baseline
    mutated = copy.deepcopy(real_m)
    mutated["sources_sha256"].pop(vp7.E3_REPORT_REL)
    with pytest.raises(ValueError, match="sources_sha256 keys mismatch"):
        _run_verify_with_manifest(history, tables, mutated)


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


# ---------------------------------------------------------------------------
# Tracked-only tests (run in CI without private outputs/ or runs/ datasets)
# ---------------------------------------------------------------------------
def test_p7_8_artifact_hashes_and_39_git_sources_tracked_only(
    manifest_doc: dict[str, Any],
) -> None:
    # Always verify all 8 P7 artifact hashes on disk, even with zero private datasets.
    art_hashes = manifest_doc["artifacts"]["hashes"]
    assert len(art_hashes) == 8
    for rel, expected_sha in art_hashes.items():
        path = ROOT / rel
        assert path.is_file(), f"Missing P7 artifact: {rel}"
        assert vp7.sha(path) == expected_sha, f"P7 artifact hash mismatch: {rel}"

    # Verify canonical 39/28 lineage classification and all 39 direct Git blobs at git.commit.
    combined = {**manifest_doc["historical_sha256"], **manifest_doc["sources_sha256"]}
    assert set(combined) == (vp7.CANONICAL_GIT_SOURCES | vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS)
    declared_commit = manifest_doc["git"]["commit"]
    _require_git_commit(declared_commit)
    git_only = {k: v for k, v in combined.items() if k in vp7.CANONICAL_GIT_SOURCES}
    assert len(git_only) == 39
    assert vp7._verify_git_commit_lineage(declared_commit, git_only) == (39, 0)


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


def test_pdf_unicode_clean_zero_ethiopic() -> None:
    # Mandatory check: must FAIL (never skip) if PyMuPDF or report_p7.pdf is missing or corrupt.
    pdf_path = ROOT / "reports/p7/report_p7.pdf"
    assert pdf_path.is_file(), f"Missing tracked PDF: {pdf_path}"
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


def test_p7_unit_pdf_missing_or_corrupt_fails_closed(tmp_path: Path) -> None:
    missing = tmp_path / "missing.pdf"
    with pytest.raises(Exception):
        vp7._verify_pdf(missing, 16)

    corrupt = tmp_path / "corrupt.pdf"
    corrupt.write_bytes(b"not a valid pdf")
    with pytest.raises(Exception):
        vp7._verify_pdf(corrupt, 16)


def test_protocol_matrix_rejects_bad_status_missing_path_or_spoofed_evidence(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    w8_file = tmp_path / W8_MANIFEST_REL
    w8_file.parent.mkdir(parents=True, exist_ok=True)
    w8_file.write_text(
        json.dumps(
            {
                "m4_summary": {
                    "H1_LOTO": {"T01->T02": {}},
                    "H1_sensitivity": {
                        "sed_plus_mean": {},
                        "sed_plus_max": {},
                        "signed_excess_median": {},
                        "control_log_degree": {},
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    demo_file = tmp_path / "reports/p7/DEMO_P7.md"
    demo_file.parent.mkdir(parents=True, exist_ok=True)
    demo_file.write_text("# demo fixture\n", encoding="utf-8")
    monkeypatch.setattr(vp7, "ROOT", tmp_path)

    entries = [
        {
            "item": "LOTO",
            "status": "EXECUTED",
            "evidence_path": W8_MANIFEST_REL,
            "evidence_key": "m4_summary.H1_LOTO (fixture)",
            "note": "ok",
        },
        {
            "item": "delta_RR_stable_subset",
            "status": "NOT_FOUND",
            "evidence_path": "",
            "evidence_key": "missing",
            "note": "open gap",
        },
    ]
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

    # P7-AUD-06: NOT_FOUND item spoofed as EXECUTED pointing to W8 JSON with nonexistent key
    spoof_missing_key = copy.deepcopy(entries)
    spoof_missing_key[1]["status"] = "EXECUTED"
    spoof_missing_key[1]["evidence_path"] = W8_MANIFEST_REL
    spoof_missing_key[1]["evidence_key"] = "m4_summary.H1_sensitivity.delta_RR_stable_subset"
    with pytest.raises(ValueError, match="Missing JSON key"):
        vp7._verify_protocol_matrix(spoof_missing_key, expected, entries)

    # P7-AUD-06: NOT_FOUND item spoofed as EXECUTED reusing an existing key in W8 JSON
    spoof_reused_key = copy.deepcopy(entries)
    spoof_reused_key[1]["status"] = "EXECUTED"
    spoof_reused_key[1]["evidence_path"] = W8_MANIFEST_REL
    spoof_reused_key[1]["evidence_key"] = "m4_summary.H1_LOTO"
    with pytest.raises(ValueError, match="Protocol sensitivity matrix mismatch"):
        vp7._verify_protocol_matrix(spoof_reused_key, expected, entries)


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
    verify_ctx: dict[str, Any],
    mutator_name: str,
    field_path: tuple[str, ...],
    bad_value: Any,
) -> None:
    _require_git_commit(verify_ctx["manifest"]["git"]["commit"])
    mutated = copy.deepcopy(verify_ctx["manifest"])
    target: Any = mutated
    for key in field_path[:-1]:
        target = target[key]
    target[field_path[-1]] = bad_value
    with pytest.raises(ValueError):
        _run_verify_ctx(verify_ctx, mutated)


@pytest.mark.parametrize("missing_key", sorted(vp7.REQUIRED_MANIFEST_KEYS))
def test_missing_required_manifest_key_fails(
    verify_ctx: dict[str, Any],
    missing_key: str,
) -> None:
    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated.pop(missing_key)
    with pytest.raises(ValueError, match="Missing required manifest keys"):
        _run_verify_ctx(verify_ctx, mutated)


@pytest.mark.parametrize("src_key", vp7.REQUIRED_GOVERNANCE_SOURCES)
def test_missing_each_governance_source_fails(
    verify_ctx: dict[str, Any],
    src_key: str,
) -> None:
    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated["sources_sha256"].pop(src_key)
    with pytest.raises(ValueError, match="Missing required governance source"):
        if verify_ctx["mode"] == "real":
            _run_verify_ctx(verify_ctx, mutated)
        else:
            # Tracked-only / shallow mode exercises _verify_sources_map without needing Git history.
            vp7._verify_sources_map(mutated["sources_sha256"], verify_ctx["sources"])


def test_tampered_source_hash_fails(verify_ctx: dict[str, Any]) -> None:
    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated["sources_sha256"]["configs/protocol_v1.yaml"] = "0" * 64
    with pytest.raises(ValueError, match="Source hash mismatch"):
        if verify_ctx["mode"] == "real":
            _run_verify_ctx(verify_ctx, mutated)
        else:
            vp7._verify_sources_map(mutated["sources_sha256"], verify_ctx["sources"])


def test_p6_sources_accepts_head_lf_hash(verify_ctx: dict[str, Any]) -> None:
    _require_git_commit(verify_ctx["manifest"]["git"]["commit"])
    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated["sources_sha256"][vp7.P6_REL] = vp7.P6_HEAD_LF_SHA256
    _run_verify_ctx(verify_ctx, mutated)

    bad = copy.deepcopy(verify_ctx["manifest"])
    bad["sources_sha256"][vp7.P6_REL] = "0" * 64
    with pytest.raises(ValueError, match="Source hash mismatch"):
        _run_verify_ctx(verify_ctx, bad)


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
    verify_ctx: dict[str, Any],
    parent_key: str,
    sub_key: str,
) -> None:
    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated[parent_key].pop(sub_key)
    with pytest.raises(ValueError):
        _run_verify_ctx(verify_ctx, mutated)


def test_manifest_spoofed_protocol_matrix_fails_end_to_end(
    verify_ctx: dict[str, Any],
) -> None:
    _require_git_commit(verify_ctx["manifest"]["git"]["commit"])
    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated["protocol_sensitivity_matrix"][1] = {
        "item": "delta_RR_stable_subset",
        "status": "EXECUTED",
        "evidence_path": "reports/p7/DEMO_P7.md",
        "evidence_key": "m4_summary.H1_LOTO",
        "note": "Spoofed completion",
    }
    with pytest.raises(ValueError, match="must be JSON"):
        _run_verify_ctx(verify_ctx, mutated)


@pytest.mark.parametrize("dirty_state", [False, True])
def test_p7_r01_declared_commit_missing_blocks_csv_fails(
    verify_ctx: dict[str, Any],
    dirty_state: bool,
) -> None:
    _require_git_commit(PARENT_WITHOUT_DEV128)
    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated["git"]["commit"] = PARENT_WITHOUT_DEV128
    mutated["git"]["dirty_state"] = dirty_state
    with pytest.raises(ValueError, match=r"Missing Git blob.*blocks\.csv"):
        _run_verify_ctx(verify_ctx, mutated)


def test_p7_r01_declared_commit_wrong_blob_content_fails(
    manifest_doc: dict[str, Any],
) -> None:
    _require_git_commit(OLDER_WITH_DIFF_CONTENT)
    subset = {
        "configs/protocol_v1.yaml": manifest_doc["sources_sha256"]["configs/protocol_v1.yaml"],
    }
    with pytest.raises(ValueError, match=r"Git blob hash mismatch.*configs/protocol_v1\.yaml"):
        vp7._verify_git_commit_lineage(OLDER_WITH_DIFF_CONTENT, subset)


def test_p7_r01_declared_commit_wrong_blob_content_end_to_end_fails(
    verify_ctx: dict[str, Any],
) -> None:
    _require_git_commit(OLDER_WITH_DIFF_CONTENT)
    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated["git"]["commit"] = OLDER_WITH_DIFF_CONTENT
    mutated["git"]["dirty_state"] = False
    with pytest.raises(ValueError, match=r"Missing Git blob|Git blob hash mismatch"):
        _run_verify_ctx(verify_ctx, mutated)


def test_p7_r01_declared_commit_valid_and_p6_crlf_lf_compat(
    manifest_doc: dict[str, Any],
) -> None:
    declared_commit = manifest_doc["git"]["commit"]
    _require_git_commit(declared_commit)
    combined = {**manifest_doc["historical_sha256"], **manifest_doc["sources_sha256"]}

    tracked_n, local_n = vp7._verify_git_commit_lineage(declared_commit, combined)
    assert tracked_n > 0
    assert local_n > 0
    assert tracked_n + local_n == len(combined)

    combined_lf = dict(combined)
    combined_lf[vp7.P6_REL] = vp7.P6_HEAD_LF_SHA256
    assert vp7._verify_git_commit_lineage(declared_commit, combined_lf) == (tracked_n, local_n)

    combined_bad_p6 = dict(combined)
    combined_bad_p6[vp7.P6_REL] = "1" * 64
    with pytest.raises(ValueError, match=r"Git blob hash mismatch.*reports/p6/submission_manifest\.json"):
        vp7._verify_git_commit_lineage(declared_commit, combined_bad_p6)


def test_p7_r01_local_only_artifacts_not_required_in_git_commit(
    manifest_doc: dict[str, Any],
) -> None:
    _require_git_commit(PARENT_WITHOUT_DEV128)
    local_only = {
        "outputs/w8_locked_s418_20261225/m2_entity_drift.parquet": manifest_doc["sources_sha256"][
            "outputs/w8_locked_s418_20261225/m2_entity_drift.parquet"
        ],
        "runs/p3_full168_r3_audit_20261225/audit.log": manifest_doc["sources_sha256"][
            "runs/p3_full168_r3_audit_20261225/audit.log"
        ],
    }
    tracked_n, local_n = vp7._verify_git_commit_lineage(PARENT_WITHOUT_DEV128, local_only)
    assert (tracked_n, local_n) == (0, 2)


def test_p7_r01_raw_crlf_csv_blob_mismatch_detected(
    manifest_doc: dict[str, Any],
) -> None:
    declared_commit = manifest_doc["git"]["commit"]
    _require_git_commit(declared_commit)
    blocks_rel = "reports/sedqr_dev128_20261225_v1/blocks.csv"
    real_hash = manifest_doc["sources_sha256"][blocks_rel]
    assert vp7._verify_git_commit_lineage(declared_commit, {blocks_rel: real_hash}) == (1, 0)

    raw_bytes = (ROOT / blocks_rel).read_bytes()
    lf_hash = vp7.sha_bytes(raw_bytes.replace(b"\r\n", b"\n"))
    assert lf_hash != real_hash
    with pytest.raises(ValueError, match=r"Git blob hash mismatch.*blocks\.csv"):
        vp7._verify_git_commit_lineage(declared_commit, {blocks_rel: lf_hash})


@pytest.mark.parametrize("dirty_state", [False, True])
def test_p7_r01_nonexistent_git_index_still_rejects_bad_commit(
    verify_ctx: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    dirty_state: bool,
) -> None:
    _require_git_commit(PARENT_WITHOUT_DEV128)
    fake_index = tmp_path / "nonexistent_git.index"
    assert not fake_index.exists()
    monkeypatch.setenv("GIT_INDEX_FILE", str(fake_index))

    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated["git"]["commit"] = PARENT_WITHOUT_DEV128
    mutated["git"]["dirty_state"] = dirty_state
    with pytest.raises(ValueError, match=r"Missing Git blob.*blocks\.csv"):
        _run_verify_ctx(verify_ctx, mutated)


def test_p7_r01_index_hiding_dev128_still_rejects_parent_commit(
    verify_ctx: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _require_git_commit(PARENT_WITHOUT_DEV128)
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

    mutated = copy.deepcopy(verify_ctx["manifest"])
    mutated["git"]["commit"] = PARENT_WITHOUT_DEV128
    mutated["git"]["dirty_state"] = True
    with pytest.raises(ValueError, match=r"Missing Git blob.*blocks\.csv"):
        _run_verify_ctx(verify_ctx, mutated)


def test_p7_r01_index_tracking_local_parquet_still_accepts_valid_commit(
    manifest_doc: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _require_git_commit(manifest_doc["git"]["commit"])
    tmp_index = tmp_path / "index_with_local_parquet"
    shutil.copy2(ROOT / ".git" / "index", tmp_index)
    sample_oid = subprocess.check_output(
        ["git", "rev-parse", f"{manifest_doc['git']['commit']}:configs/protocol_v1.yaml"],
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

    combined = {**manifest_doc["historical_sha256"], **manifest_doc["sources_sha256"]}
    tracked_n, local_n = vp7._verify_git_commit_lineage(
        manifest_doc["git"]["commit"],
        combined,
        require_complete=True,
    )
    assert (tracked_n, local_n) == (39, 28)


def test_p7_r01_missing_git_dir_fails_closed(
    manifest_doc: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(vp7, "ROOT", tmp_path)
    combined = {**manifest_doc["historical_sha256"], **manifest_doc["sources_sha256"]}
    with pytest.raises(ValueError, match=r"Missing \.git"):
        vp7._verify_git_commit_lineage(manifest_doc["git"]["commit"], combined)


def test_p7_r01_git_binary_unavailable_fails_closed(
    manifest_doc: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    combined = {**manifest_doc["historical_sha256"], **manifest_doc["sources_sha256"]}

    def raise_missing(*args: Any, **kwargs: Any) -> Any:
        raise FileNotFoundError("git executable not found")

    monkeypatch.setattr(vp7.subprocess, "run", raise_missing)
    with pytest.raises(ValueError, match=r"Git unavailable"):
        vp7._verify_git_commit_lineage(manifest_doc["git"]["commit"], combined)


def test_p7_r01_unclassified_or_incomplete_lineage_fails(
    manifest_doc: dict[str, Any],
) -> None:
    combined = {**manifest_doc["historical_sha256"], **manifest_doc["sources_sha256"]}
    assert len(vp7.CANONICAL_GIT_SOURCES) == 39
    assert len(vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS) == 28
    assert vp7.CANONICAL_GIT_SOURCES.isdisjoint(vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS)
    assert set(combined) == (vp7.CANONICAL_GIT_SOURCES | vp7.CANONICAL_LOCAL_ONLY_ARTIFACTS)

    with_extra = dict(combined)
    with_extra["docs/unlisted_exempt.md"] = "a" * 64
    with pytest.raises(ValueError, match=r"Unclassified lineage source path"):
        vp7._verify_git_commit_lineage(manifest_doc["git"]["commit"], with_extra)

    missing_one = dict(combined)
    missing_one.pop("reports/sedqr_dev128_20261225_v1/blocks.csv")
    with pytest.raises(ValueError, match=r"Missing canonical Git source"):
        vp7._verify_git_commit_lineage(manifest_doc["git"]["commit"], missing_one, require_complete=True)


def test_p7_v3_e3_report_eol_pair_and_tamper_guard(
    manifest_doc: dict[str, Any],
) -> None:
    e3_rel = vp7.E3_REPORT_REL
    e3_disk = (ROOT / e3_rel).read_bytes()
    _require_git_commit(manifest_doc["git"]["commit"])
    e3_blob = subprocess.check_output(
        ["git", "cat-file", "-p", f"{manifest_doc['git']['commit']}:{e3_rel}"],
        cwd=ROOT,
    )
    e3_lf = e3_blob.replace(b"\r\n", b"\n")
    e3_crlf = e3_lf.replace(b"\n", b"\r\n")
    allowed, head_lf, label = vp7.EOL_PAIR_SOURCES[e3_rel]

    assert vp7._verify_eol_pair_bytes(e3_disk, allowed, head_lf, label) in allowed
    assert e3_disk.replace(b"\r\n", b"\n") == e3_lf
    assert vp7._verify_eol_pair_bytes(e3_crlf, allowed, head_lf, label) == vp7.E3_REPORT_DISK_CRLF_SHA256
    assert vp7._verify_eol_pair_bytes(e3_lf, allowed, head_lf, label) == vp7.E3_REPORT_HEAD_LF_SHA256

    corrupted_crlf = bytearray(e3_crlf)
    corrupted_crlf[0] ^= 0x01
    with pytest.raises(ValueError, match="E3 report changed"):
        vp7._verify_eol_pair_bytes(bytes(corrupted_crlf), allowed, head_lf, label)

    corrupted_lf = bytearray(e3_lf)
    corrupted_lf[0] ^= 0x01
    with pytest.raises(ValueError, match="E3 report changed"):
        vp7._verify_eol_pair_bytes(bytes(corrupted_lf), allowed, head_lf, label)

    with pytest.raises(ValueError, match="E3 report changed"):
        vp7._verify_eol_pair_bytes(e3_lf.replace(b"\n", b"\r", 1), allowed, head_lf, label)

    live_lf = dict(manifest_doc["sources_sha256"])
    live_lf[e3_rel] = vp7.E3_REPORT_HEAD_LF_SHA256
    live_lf[vp7.P6_REL] = vp7.P6_HEAD_LF_SHA256
    vp7._verify_sources_map(manifest_doc["sources_sha256"], live_lf)

    rec_lf = dict(manifest_doc["sources_sha256"])
    rec_lf[e3_rel] = vp7.E3_REPORT_HEAD_LF_SHA256
    rec_lf[vp7.P6_REL] = vp7.P6_HEAD_LF_SHA256
    vp7._verify_sources_map(rec_lf, live_lf)
    assert vp7._verify_git_commit_lineage(
        manifest_doc["git"]["commit"],
        {e3_rel: vp7.E3_REPORT_HEAD_LF_SHA256, vp7.P6_REL: vp7.P6_HEAD_LF_SHA256},
    ) == (2, 0)

    bad_live_lf = dict(live_lf)
    bad_live_lf[e3_rel] = "0" * 64
    with pytest.raises(ValueError, match=r"Source hash mismatch.*M2-EXT-E3-20261222\.md"):
        vp7._verify_sources_map(rec_lf, bad_live_lf)

    missing_rec = dict(manifest_doc["sources_sha256"])
    missing_rec.pop(e3_rel)
    with pytest.raises(ValueError, match="sources_sha256 keys mismatch"):
        vp7._verify_sources_map(missing_rec, live_lf)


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


def test_p7_unit_private_dataset_guard_covers_all_11_roots_and_156_files(tmp_path: Path) -> None:
    assert len(PRIVATE_LOCAL_FILES) == 156
    assert len(PRIVATE_DATASET_DIRS) == 11
    for expected_root in (
        "outputs/b1_dev_screen_20261215_v1",
        "outputs/m2_b51_a1_screening_20261213",
        "outputs/role48_dev_20261220_gpu_fresh_v1",
        "outputs/sedqr_dev128_20261225_v1",
        "outputs/sedqr_dev128_20261225_v1_scores",
        "outputs/w8_locked_s418_20261225",
        "outputs/w8_locked_s418_20261225_audit",
        "outputs/ext_20261221_v1",
        "outputs/m1_s418_production_20261214",
        "outputs/g2_annotation",
        "runs/p3_full168_r3_audit_20261225",
    ):
        assert expected_root in PRIVATE_DATASET_DIRS

    # Completely empty tracked-only root -> skip with clear reason
    with pytest.raises(pytest.skip.Exception, match="tracked-only checkout"):
        _require_private_datasets(tmp_path)

    # Every single dataset root present ALONE (empty or fake lone file) must NOT skip
    for idx, drel in enumerate(PRIVATE_DATASET_DIRS):
        sub_root = tmp_path / f"case_{idx}"
        (sub_root / drel).mkdir(parents=True)
        _require_private_datasets(sub_root)

    # Lone fake B1 manifest file must NOT skip
    b1_root = tmp_path / "lone_fake_b1"
    b1_file = b1_root / "outputs/b1_dev_screen_20261215_v1/manifest.json"
    b1_file.parent.mkdir(parents=True)
    b1_file.write_text("{}", encoding="utf-8")
    _require_private_datasets(b1_root)


def test_p7_unit_shallow_guard_never_swallows_fake_sha_or_broken_git(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import tempfile

    # 1) Non-git dir with fake .git/shallow inside repo (.pytest-tmp) MUST NOT skip
    #    (even if the parent repo were shallow, show-toplevel != corrupt_dir).
    corrupt_dir = tmp_path / "corrupt_non_git"
    (corrupt_dir / ".git").mkdir(parents=True)
    (corrupt_dir / ".git" / "shallow").write_text("0" * 40 + "\n", encoding="utf-8")
    _require_git_commit(PARENT_WITHOUT_DEV128, corrupt_dir)

    # 2) Real isolated temp repos outside repo tree (no touch to real .git)
    with tempfile.TemporaryDirectory(prefix="p7_ci02_git_") as td:
        base = Path(td)
        iso_corrupt = base / "corrupt_iso"
        (iso_corrupt / ".git").mkdir(parents=True)
        (iso_corrupt / ".git" / "shallow").write_text("0" * 40 + "\n", encoding="utf-8")
        _require_git_commit(PARENT_WITHOUT_DEV128, iso_corrupt)

        # Build a real 2-commit origin repo and a real depth-1 shallow clone
        origin = base / "origin"
        origin.mkdir()
        git_env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        subprocess.run(["git", "init", "--quiet", "-b", "main"], cwd=origin, env=git_env, check=True)
        (origin / "a.txt").write_text("first\n", encoding="utf-8")
        subprocess.run(["git", "add", "a.txt"], cwd=origin, env=git_env, check=True)
        subprocess.run(["git", "commit", "--quiet", "-m", "c1"], cwd=origin, env=git_env, check=True)
        c1 = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=origin, text=True).strip()

        (origin / "a.txt").write_text("second\n", encoding="utf-8")
        subprocess.run(["git", "add", "a.txt"], cwd=origin, env=git_env, check=True)
        subprocess.run(["git", "commit", "--quiet", "-m", "c2"], cwd=origin, env=git_env, check=True)
        c2 = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=origin, text=True).strip()
        blob_sha = subprocess.check_output(["git", "rev-parse", "HEAD:a.txt"], cwd=origin, text=True).strip()

        shallow = base / "shallow"
        subprocess.run(
            ["git", "clone", "--quiet", "--depth", "1", f"file://{origin.as_posix()}", str(shallow)],
            env=git_env,
            check=True,
        )
        # Nested fake .git/shallow INSIDE a real shallow parent repo MUST NOT skip!
        nested = shallow / "nested_corrupt"
        (nested / ".git").mkdir(parents=True)
        (nested / ".git" / "shallow").write_text(c1 + "\n", encoding="utf-8")

        old_pinned = PINNED_HISTORICAL_COMMITS
        try:
            globals()["PINNED_HISTORICAL_COMMITS"] = frozenset({c1, c2, blob_sha})
            # Parent-walkup trap inside real shallow repo MUST NOT skip
            _require_git_commit(c1, nested)
            # Existing commit in shallow repo MUST NOT skip
            _require_git_commit(c2, shallow)
            # Wrong object type (blob) in real shallow repo MUST NOT skip
            _require_git_commit(blob_sha, shallow)
            # Genuine missing pinned commit in real shallow repo MUST skip cleanly
            with pytest.raises(pytest.skip.Exception, match=f"Shallow Git clone lacks pinned historical commit {c1[:12]}"):
                _require_git_commit(c1, shallow)
        finally:
            globals()["PINNED_HISTORICAL_COMMITS"] = old_pinned

    # 3) Fake SHAs must NEVER skip
    _require_git_commit("f" * 40, corrupt_dir)
    _require_git_commit("0" * 40, corrupt_dir)

    # 4) Missing git binary (OSError) must raise, never skip
    def raise_missing(*args: Any, **kwargs: Any) -> Any:
        raise FileNotFoundError("git missing")

    monkeypatch.setattr(subprocess, "run", raise_missing)
    with pytest.raises(FileNotFoundError):
        _require_git_commit(PARENT_WITHOUT_DEV128, corrupt_dir)

    # 5) Mocked command edge cases: toplevel mismatch, non-empty stderr, exit 128,
    #    false/maybe shallow, suffixed stdout, wrong object type, existing commit, garbage
    top_ok = (str(corrupt_dir.resolve()) + "\n").encode("utf-8")

    def _run_seq(top_res: Any, shallow_res: Any, check_res: Any):
        def _fn(args: list[str], *a: Any, **kw: Any) -> Any:
            if "--show-toplevel" in args:
                return top_res
            if "--is-shallow-repository" in args:
                return shallow_res
            assert kw.get("input") == (PARENT_WITHOUT_DEV128 + "\n").encode("ascii")
            return check_res

        return _fn

    ok_top = subprocess.CompletedProcess(["git"], 0, top_ok, b"")
    ok_shallow = subprocess.CompletedProcess(["git"], 0, b"true\n", b"")
    ok_missing = subprocess.CompletedProcess(["git"], 0, f"{PARENT_WITHOUT_DEV128} missing\n".encode("ascii"), b"")

    bad_cases = [
        # toplevel errors
        (subprocess.CompletedProcess(["git"], 128, b"", b"fatal: not a git repository"), ok_shallow, ok_missing),
        (subprocess.CompletedProcess(["git"], 0, b"/some/parent/repo\n", b""), ok_shallow, ok_missing),
        (subprocess.CompletedProcess(["git"], 0, top_ok, b"warning: unsafe\n"), ok_shallow, ok_missing),
        # is-shallow errors
        (ok_top, subprocess.CompletedProcess(["git"], 128, b"", b"fatal"), ok_missing),
        (ok_top, subprocess.CompletedProcess(["git"], 0, b"false\n", b""), ok_missing),
        (ok_top, subprocess.CompletedProcess(["git"], 0, b"maybe\n", b""), ok_missing),
        (ok_top, subprocess.CompletedProcess(["git"], 0, b"true\n", b"warning\n"), ok_missing),
        # cat-file --batch-check errors (incl. exit 0 + missing + non-empty stderr!)
        (ok_top, ok_shallow, subprocess.CompletedProcess(["git"], 128, b"", b"fatal: corrupt db")),
        (
            ok_top,
            ok_shallow,
            subprocess.CompletedProcess(
                ["git"],
                0,
                f"{PARENT_WITHOUT_DEV128} missing\n".encode("ascii"),
                b"error: object expected commit type\n",
            ),
        ),
        (
            ok_top,
            ok_shallow,
            subprocess.CompletedProcess(["git"], 0, f"{PARENT_WITHOUT_DEV128}^{{commit}} missing\n".encode("ascii"), b""),
        ),
        (ok_top, ok_shallow, subprocess.CompletedProcess(["git"], 0, f"{PARENT_WITHOUT_DEV128} blob 12\n".encode("ascii"), b"")),
        (ok_top, ok_shallow, subprocess.CompletedProcess(["git"], 0, f"{PARENT_WITHOUT_DEV128} commit 297\n".encode("ascii"), b"")),
        (ok_top, ok_shallow, subprocess.CompletedProcess(["git"], 0, b"garbage\n", b"")),
    ]
    for tr, sr, cr in bad_cases:
        monkeypatch.setattr(subprocess, "run", _run_seq(tr, sr, cr))
        _require_git_commit(PARENT_WITHOUT_DEV128, corrupt_dir)

    # 6) Only exact clean triple skips
    monkeypatch.setattr(subprocess, "run", _run_seq(ok_top, ok_shallow, ok_missing))
    with pytest.raises(pytest.skip.Exception, match="Shallow Git clone lacks pinned historical commit"):
        _require_git_commit(PARENT_WITHOUT_DEV128, corrupt_dir)


def test_p7_ci03_tracked_env_rejects_pre_fixture_tampering(
    tracked_verify_env: dict[str, Any],
) -> None:
    _require_git_commit(tracked_verify_env["manifest"]["git"]["commit"])

    # Case A: inputs.config_hash mutated to 'b'*64 BEFORE fixture creation must fail on inputs mismatch
    bad_inputs = copy.deepcopy(tracked_verify_env["manifest"])
    bad_inputs["inputs"]["config_hash"] = "b" * 64
    with pytest.raises(ValueError, match="Manifest inputs mismatch vs locked W8 manifest"):
        _run_verify_tracked(tracked_verify_env, bad_inputs)

    # Case B: note in protocol_sensitivity_matrix mutated must fail vs real protocol_matrix_data()
    bad_note = copy.deepcopy(tracked_verify_env["manifest"])
    bad_note["protocol_sensitivity_matrix"][0]["note"] = "Tampered note"
    with pytest.raises(ValueError, match="Protocol sensitivity matrix mismatch vs verified artifact truth"):
        _run_verify_tracked(tracked_verify_env, bad_note)

    # Case C: delta_RR_stable_subset faked as EXECUTED pointing to H1_LOTO must fail vs truth
    bad_matrix = copy.deepcopy(tracked_verify_env["manifest"])
    bad_matrix["protocol_sensitivity_matrix"][1] = {
        "item": "delta_RR_stable_subset",
        "status": "EXECUTED",
        "evidence_path": W8_MANIFEST_REL,
        "evidence_key": "m4_summary.H1_LOTO",
        "note": "Spoofed completion pointing to existing H1_LOTO key",
    }
    with pytest.raises(ValueError, match="Protocol sensitivity matrix mismatch vs verified artifact truth"):
        _run_verify_tracked(tracked_verify_env, bad_matrix)


def test_p7_unit_real_protocol_matrix_data_independent_of_manifest(
    tracked_verify_env: dict[str, Any],
) -> None:
    # Directly verify real vp7.protocol_matrix_data() produces exact 5-item truth without mocking it
    with patch.object(vp7, "W", tracked_verify_env["w8_dir"]):
        truth = vp7.protocol_matrix_data()
    assert len(truth) == 5
    assert [e["item"] for e in truth] == [
        "LOTO",
        "delta_RR_stable_subset",
        "mean_max_query_drift",
        "signed_raw_excess",
        "one_pre_specified_covariance",
    ]
    assert truth[1]["status"] == "NOT_FOUND"
    assert truth == tracked_verify_env["manifest"]["protocol_sensitivity_matrix"]


def test_p7_unit_e3_spillover_builder_and_guard() -> None:
    rows: list[dict[str, Any]] = []
    for ds in ("WN18RR", "FACT", "RELATION"):
        for arm in ("iv_random", "iv_degree"):
            for blk in range(16):
                is_wn_rand = (ds, arm) == ("WN18RR", "iv_random")
                sed_hits = (2 if blk < 2 else 1) if is_wn_rand else 12
                q95_hits = (6 if blk < 2 else 5) if is_wn_rand else 6
                tpr5_hits = (6 if blk < 6 else 5) if is_wn_rand else 6
                rows.append(
                    {
                        "bucket": -1,
                        "dataset": ds,
                        "arm": arm,
                        "block": blk,
                        "n": 12,
                        "sed2": sed_hits / 12,
                        "rate": q95_hits / 12,
                        "tpr5": tpr5_hits / 12,
                        "propagation": {
                            "shared_relation_far": {"flags": 6, "n": 100},
                            "far_isolated": {"flags": 1, "n": 100},
                        },
                    }
                )
    tbl = vp7._build_e3_spillover(rows)
    assert len(tbl) == 7
    assert tbl[1] == ["WN18RR random", "6,000%", "1,000%", "18/192", "82/192", "86/192"]

    with pytest.raises(ValueError, match="Expected 16 E3 IV blocks"):
        vp7._build_e3_spillover(rows[:-1])

    bad = copy.deepcopy(rows)
    bad[0]["sed2"] = 0.0
    with pytest.raises(ValueError, match="Unexpected WN18RR random target detections"):
        vp7._build_e3_spillover(bad)


def test_p7_unit_dev128_paired_npz_guards(tmp_path: Path) -> None:
    hashes: dict[str, str] = {}
    for i in range(128):
        name = f"blk_{i:03d}.npz"
        p = tmp_path / name
        masks = np.zeros((7, 10), dtype=np.int8)
        growth = np.zeros((10, 1), dtype=np.int8)
        rw = np.ones((10, 1), dtype=np.int8)
        np.savez(p, masks=masks, growth_flags=growth, rw_flags=rw)
        hashes[f"outputs/sedqr_dev128_20261225_v1_scores/{name}"] = vp7.sha(p)
    dev_m = {"artifacts": {"hashes": hashes}}

    dropped = copy.deepcopy(dev_m)
    first_key = next(iter(hashes))
    dropped["artifacts"]["hashes"].pop(first_key)
    with pytest.raises(ValueError, match="Expected 128 pinned Dev128 NPZ entries"):
        vp7._build_dev_paired(dropped, tmp_path)

    bad_hash = copy.deepcopy(dev_m)
    bad_hash["artifacts"]["hashes"][first_key] = "0" * 64
    with pytest.raises(ValueError, match="Dev128 NPZ hash mismatch"):
        vp7._build_dev_paired(bad_hash, tmp_path)

    (tmp_path / Path(first_key).name).unlink()
    with pytest.raises(ValueError, match="Missing Dev128 NPZ"):
        vp7._build_dev_paired(dev_m, tmp_path)
