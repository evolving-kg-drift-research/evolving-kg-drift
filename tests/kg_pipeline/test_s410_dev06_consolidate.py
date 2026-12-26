"""S410-DEV-06 acceptance tests. They read the Parquet table back from disk. No network access."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import s410_dev06_consolidate as dev06  # noqa: E402

HANDOFF = ROOT / "outputs/s410_dev06_handoff/arm1_r2_seed20261129_8d5778a0"
TABLE = HANDOFF / dev06.PARQUET_NAME
MANIFEST = HANDOFF / dev06.MANIFEST_NAME
TRACE_BY_SOURCE = {
    "DEV-02": ROOT / dev06.rel(dev06.DEV02 / "recovery_trace.csv"),
    "DEV-03": ROOT / dev06.rel(dev06.DEV03 / "claim_trace.csv"),
    "DEV-04B": ROOT / dev06.rel(dev06.DEV04B / "offline_trace.json"),
}
REASONS_PREFIX = ("DEV03:", "DEV05:")
OUT_OF_GIT_PATHS = (
    HANDOFF,
    TABLE,
    MANIFEST,
    dev06.REPLAY_MANIFEST.parent,
    dev06.REPLAY_MANIFEST,
    dev06.BLOB_DIR,
)


def _require_real_s410_dev06_artifacts(paths: tuple[Path, ...] = OUT_OF_GIT_PATHS) -> None:
    """Skip real-artifact tests ONLY when ALL out-of-Git S410-DEV-06 inputs/outputs are absent.

    If ANY path exists (even partially, empty, or missing one sibling file), do NOT skip so the
    test fails loudly on broken or incomplete local evidence.
    """
    if not any(path.exists() for path in paths):
        pytest.skip(
            "Out-of-Git S410-DEV-06 / Stage 7 Dev replay artifacts are absent (tracked-only checkout)."
        )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows() -> list[dict]:
    _require_real_s410_dev06_artifacts()
    if not TABLE.exists():
        pytest.fail(f"missing table {TABLE}; run scripts/s410_dev06_consolidate.py first")
    return pq.read_table(TABLE).to_pylist()


def cutoffs() -> dict[str, datetime]:
    _require_real_s410_dev06_artifacts()
    manifest = json.loads(dev06.REPLAY_MANIFEST.read_text(encoding="utf-8"))
    return {s["snapshot_id"]: datetime.fromisoformat(s["cutoff_utc"]).astimezone(timezone.utc)
            for s in manifest["snapshots"]}


def load_trace(source: str):
    if source == "DEV-04B":
        return {item["claim_id"]: item for item in json.loads(TRACE_BY_SOURCE[source].read_text(encoding="utf-8"))["traces"]}
    with TRACE_BY_SOURCE[source].open(encoding="utf-8", newline="") as handle:
        return {row["claim_id"]: row for row in csv.DictReader(handle)}


def test_keys_are_exactly_the_dev01_locked_claims_once_each() -> None:
    rows = read_rows()
    sample = json.loads((dev06.DEV01 / "sample_lock.json").read_text(encoding="utf-8"))
    locked = {(c["reading_id"], int(c["claim_index"])) for c in sample["locked_claims"]}
    keys = [(r["reading_id"], r["claim_index"]) for r in rows]
    assert len(rows) == 319
    assert len(set(keys)) == 319
    assert set(keys) == locked


def test_status_and_source_counts() -> None:
    rows = read_rows()
    verified = [r for r in rows if r["status"] == "VERIFIED"]
    unverified = [r for r in rows if r["status"] != "VERIFIED"]
    assert len(verified) == 304
    assert len(unverified) == 15
    assert sum(r["source_id"] == "vnexpress_sohoa" for r in verified) == 177
    assert sum(r["source_id"] == "tuoitre_congnghe" for r in verified) == 127
    assert Counter(r["reading_id"] for r in unverified) == {"R21": 5, "R41": 3, "R45": 7}
    assert Counter(r["verified_by"] for r in verified) == {"DEV-02": 149, "DEV-03": 127, "DEV-04B": 28}


@pytest.mark.parametrize("source", ["DEV-02", "DEV-03", "DEV-04B"])
def test_verified_rows_trace_back_to_the_same_claim_and_capture(source: str) -> None:
    trace = load_trace(source)
    rows = [r for r in read_rows() if r["verified_by"] == source]
    assert rows, f"no rows from {source}"
    for row in rows:
        source_row = trace[row["claim_key"]]
        if source == "DEV-04B":
            capture = source_row["verified_capture"]
            assert capture is not None, row["claim_key"]
            assert datetime.fromisoformat(capture["time"]).astimezone(timezone.utc) == row["verified_evidence_observed_at_utc"]
            assert capture["raw_sha256"] == row["raw_sha256"]
            assert capture["text_sha256"] == row["text_sha256"]
            assert json.loads(row["capture_span_offsets_json"]) == capture["offsets"]
        elif source == "DEV-02":
            assert datetime.fromisoformat(source_row["verified_evidence_observed_at"]).astimezone(timezone.utc) == row["verified_evidence_observed_at_utc"]
            assert source_row["raw_blob_sha256"] == row["raw_sha256"]
            assert source_row["wayback_final_url"] == row["capture_replay_url"]
            assert source_row["acquisition_event_id"] in row["locator"]
        else:
            assert datetime.fromisoformat(source_row["verified_capture_at"]).astimezone(timezone.utc) == row["verified_evidence_observed_at_utc"]
            assert source_row["raw_blob_sha256"] == row["raw_sha256"]
            assert source_row["wayback_final_url"] == row["capture_replay_url"]
        raw_file = ROOT / row["raw_path"]
        assert raw_file.exists(), row["raw_path"]
        assert sha256(raw_file) == row["raw_sha256"], row["claim_key"]


def test_unverified_rows_have_null_time_false_flags_and_a_specific_reason() -> None:
    for row in read_rows():
        if row["status"] == "VERIFIED":
            continue
        assert row["verified_evidence_observed_at_utc"] is None, row["claim_key"]
        assert row["eligible_dev_t1"] is False and row["eligible_dev_t2"] is False and row["eligible_dev_t3"] is False
        assert row["missing_reason_final"] and row["missing_reason_final"].startswith(REASONS_PREFIX), row["claim_key"]
    r45 = [r for r in read_rows() if r["reading_id"] == "R45" and r["status"] != "VERIFIED"]
    assert len(r45) == 7
    assert all(r["missing_reason_final"] == "DEV03:ARCHIVE_UNREACHABLE_OR_BLOCKED" for r in r45)


def test_eligibility_flags_are_recomputed_from_capture_time_and_replay_cutoffs() -> None:
    limits = cutoffs()
    for row in read_rows():
        stamp = row["verified_evidence_observed_at_utc"]
        for label, column in [("Dev-T1", "eligible_dev_t1"), ("Dev-T2", "eligible_dev_t2"), ("Dev-T3", "eligible_dev_t3")]:
            expected = stamp is not None and stamp <= limits[label]
            assert row[column] == expected, (row["claim_key"], label)
        assert row["source_flags_agree"] is True, row["claim_key"]


def test_five_r12_claims_are_excluded_at_dev_t1() -> None:
    limits = cutoffs()
    rows = {r["claim_key"]: r for r in read_rows()}
    for key in ["R12::c003", "R12::c006", "R12::c007", "R12::c008", "R12::c009"]:
        row = rows[key]
        assert row["status"] == "VERIFIED", key
        assert row["verified_evidence_observed_at_utc"] > limits["Dev-T1"], key
        assert row["eligible_dev_t1"] is False, key


def test_two_fresh_runs_in_new_directories_are_byte_identical() -> None:
    _require_real_s410_dev06_artifacts()
    # DEV-06 records repo-relative output paths even when pytest's basetemp is external.
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".pytest-dev06-") as scratch:
        first, second = Path(scratch) / "run_a", Path(scratch) / "run_b"
        dev06.consolidate(first)
        dev06.consolidate(second)
        digest_a = sha256(first / dev06.PARQUET_NAME)
        digest_b = sha256(second / dev06.PARQUET_NAME)
    assert digest_a == digest_b
    assert digest_a == sha256(TABLE)


def test_manifest_records_the_current_output_and_input_hashes() -> None:
    _require_real_s410_dev06_artifacts()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["output"]["sha256"] == sha256(TABLE)
    assert manifest["output"]["rows"] == 319
    assert manifest["acceptance_counts"]["verified"] == 304
    for item in manifest["inputs"]:
        assert sha256(ROOT / item["path"]) == item["sha256"], item["path"]


def test_registry_rejects_a_claim_verified_by_two_sources() -> None:
    registry = dev06.Registry()
    registry.add_verified(("R01", 1), {"verified_at": None}, "DEV-02")
    with pytest.raises(dev06.ConsolidationConflict):
        registry.add_verified(("R01", 1), {"verified_at": None}, "DEV-04B")


def test_new_flag_reads_the_new_side_of_old_to_new_values() -> None:
    assert dev06.new_flag("ELIGIBLE->ELIGIBLE") is True
    assert dev06.new_flag("ELIGIBLE->EXCLUDED") is False
    assert dev06.new_flag("EXCLUDED->EXCLUDED") is False
    assert dev06.new_flag("UNVERIFIED") is False


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _build_dev06_fixture(repo: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """Create a self-contained synthetic S410-DEV-06 workspace covering all 5 sources and cutoffs."""
    dev01 = repo / "dev01"
    dev02 = repo / "dev02"
    dev03 = repo / "dev03"
    dev04 = repo / "dev04"
    dev04b = repo / "dev04b"
    dev05 = repo / "dev05"
    blob_dir = repo / "blobs"
    replay_manifest = repo / "replay/replay_manifest.json"

    for d in (dev01, dev02, dev03, dev04, dev04b, dev05, replay_manifest.parent):
        d.mkdir(parents=True, exist_ok=True)

    blob02_bytes = b"dev02-raw-bytes"
    blob02_sha = hashlib.sha256(blob02_bytes).hexdigest()
    blob02_path = blob_dir / blob02_sha[:2] / f"{blob02_sha}.bin"
    blob02_path.parent.mkdir(parents=True, exist_ok=True)
    blob02_path.write_bytes(blob02_bytes)

    blob03_bytes = b"dev03-raw-bytes"
    blob03_sha = hashlib.sha256(blob03_bytes).hexdigest()
    blob03_path = dev03 / "raw_responses" / f"{blob03_sha}.bin"
    blob03_path.parent.mkdir(parents=True, exist_ok=True)
    blob03_path.write_bytes(blob03_bytes)

    blob04_bytes = b"dev04-raw-bytes"
    blob04_sha = hashlib.sha256(blob04_bytes).hexdigest()
    blob04_path = dev04 / "raw_responses" / f"{blob04_sha}.bin"
    blob04_path.parent.mkdir(parents=True, exist_ok=True)
    blob04_path.write_bytes(blob04_bytes)

    t1 = "2025-08-31T23:59:59+00:00"
    t2 = "2026-02-28T23:59:59+00:00"
    t3 = "2026-08-31T23:59:59+00:00"
    replay_manifest.write_text(
        json.dumps(
            {
                "snapshots": [
                    {"snapshot_id": "Dev-T1", "cutoff_utc": t1},
                    {"snapshot_id": "Dev-T2", "cutoff_utc": t2},
                    {"snapshot_id": "Dev-T3", "cutoff_utc": t3},
                ]
            }
        ),
        encoding="utf-8",
    )

    locked_claims = [
        {"claim_id": "R01::c001", "reading_id": "R01", "claim_index": 1, "source_id": "vnexpress_sohoa", "window_id": "CW1", "story_group_id": "sg1"},
        {"claim_id": "R12::c003", "reading_id": "R12", "claim_index": 3, "source_id": "tuoitre_congnghe", "window_id": "CW1", "story_group_id": "sg2"},
        {"claim_id": "R45::c001", "reading_id": "R45", "claim_index": 1, "source_id": "tuoitre_congnghe", "window_id": "CW1", "story_group_id": "sg3"},
        {"claim_id": "R20::c001", "reading_id": "R20", "claim_index": 1, "source_id": "vnexpress_sohoa", "window_id": "CW2", "story_group_id": "sg4"},
        {"claim_id": "R21::c002", "reading_id": "R21", "claim_index": 2, "source_id": "vnexpress_sohoa", "window_id": "CW2", "story_group_id": "sg5"},
    ]
    (dev01 / "sample_lock.json").write_text(json.dumps({"locked_claims": locked_claims}), encoding="utf-8")
    _write_csv(
        dev01 / "claim_trace.csv",
        ["reading_id", "claim_index", "primary_url", "old_dev_evidence_observed_at", "primary_missing_reason"],
        [
            {"reading_id": "R01", "claim_index": "1", "primary_url": "https://vne.test/1", "old_dev_evidence_observed_at": "2025-08-30T00:00:00+00:00", "primary_missing_reason": "NO_WB"},
            {"reading_id": "R12", "claim_index": "3", "primary_url": "https://tt.test/12", "old_dev_evidence_observed_at": "2025-08-30T00:00:00+00:00", "primary_missing_reason": "NO_WB"},
            {"reading_id": "R45", "claim_index": "1", "primary_url": "https://tt.test/45", "old_dev_evidence_observed_at": "2025-08-30T00:00:00+00:00", "primary_missing_reason": "NO_WB"},
            {"reading_id": "R20", "claim_index": "1", "primary_url": "https://vne.test/20", "old_dev_evidence_observed_at": "2026-01-01T00:00:00+00:00", "primary_missing_reason": "NO_WB"},
            {"reading_id": "R21", "claim_index": "2", "primary_url": "https://vne.test/21", "old_dev_evidence_observed_at": "2025-03-27T12:00:00+00:00", "primary_missing_reason": "NO_WB"},
        ],
    )

    _write_csv(
        dev02 / "sv_recovery_candidates.csv",
        ["source_version_id", "archived_original_url", "archive_or_revision_datetime", "raw_blob_sha256"],
        [
            {
                "source_version_id": "sv_1",
                "archived_original_url": "https://vne.test/1",
                "archive_or_revision_datetime": t1,  # Exact inclusive boundary at Dev-T1.
                "raw_blob_sha256": blob02_sha,
            }
        ],
    )
    _write_csv(
        dev02 / "recovery_trace.csv",
        [
            "claim_id", "reading_id", "claim_index", "final_status", "verified_source_version_id",
            "verified_evidence_observed_at", "raw_blob_sha256", "wayback_final_url", "archive_member",
            "log_line", "acquisition_event_id", "body_text_sha256", "wb_span_offsets",
            "Dev_T1_eligibility", "Dev_T2_eligibility", "Dev_T3_eligibility", "old_dev_evidence_observed_at",
        ],
        [
            {
                "claim_id": "R01::c001", "reading_id": "R01", "claim_index": "1",
                "final_status": "VERIFIED_RECOVERY", "verified_source_version_id": "sv_1",
                "verified_evidence_observed_at": t1, "raw_blob_sha256": blob02_sha,
                "wayback_final_url": "https://web.archive.org/1", "archive_member": "m.jsonl",
                "log_line": "1", "acquisition_event_id": "acq_1", "body_text_sha256": "b" * 64,
                "wb_span_offsets": "0:5",
                "Dev_T1_eligibility": "ELIGIBLE->ELIGIBLE",
                "Dev_T2_eligibility": "ELIGIBLE->ELIGIBLE",
                "Dev_T3_eligibility": "ELIGIBLE->ELIGIBLE",
                "old_dev_evidence_observed_at": "2025-08-30T00:00:00+00:00",
            }
        ],
    )

    _write_jsonl(
        dev03 / "request_log.jsonl",
        [{"primary_request_index": 1, "final_url": "https://web.archive.org/12"}],
    )
    _write_csv(
        dev03 / "claim_trace.csv",
        [
            "claim_id", "reading_id", "claim_index", "final_status", "reason_code",
            "verified_capture_at", "raw_blob_path", "raw_blob_sha256", "request_log_index",
            "wayback_final_url", "probe_role", "probe_utc", "wire_encoding",
            "normalized_text_sha256", "parser_version", "wb_span_offsets",
            "Dev_T1_eligibility", "Dev_T2_eligibility", "Dev_T3_eligibility", "old_dev_evidence_observed_at",
        ],
        [
            {
                "claim_id": "R12::c003", "reading_id": "R12", "claim_index": "3",
                "final_status": "VERIFIED_WAYBACK_REPLAY", "reason_code": "OK",
                "verified_capture_at": "2025-09-01T00:00:00+00:00",  # Strictly after Dev-T1.
                "raw_blob_path": blob03_path.relative_to(repo).as_posix(),
                "raw_blob_sha256": blob03_sha, "request_log_index": "1",
                "wayback_final_url": "https://web.archive.org/12", "probe_role": "declared_published_at",
                "probe_utc": "2025-08-30T00:00:00+00:00", "wire_encoding": "identity",
                "normalized_text_sha256": "c" * 64, "parser_version": "tuoitre_parser_v2",
                "wb_span_offsets": "1:4",
                "Dev_T1_eligibility": "ELIGIBLE->EXCLUDED",
                "Dev_T2_eligibility": "ELIGIBLE->ELIGIBLE",
                "Dev_T3_eligibility": "ELIGIBLE->ELIGIBLE",
                "old_dev_evidence_observed_at": "2025-08-30T00:00:00+00:00",
            },
            {
                "claim_id": "R45::c001", "reading_id": "R45", "claim_index": "1",
                "final_status": "TIME_BASIS_UNVERIFIED", "reason_code": "ARCHIVE_UNREACHABLE_OR_BLOCKED",
                "verified_capture_at": "", "raw_blob_path": "", "raw_blob_sha256": "",
                "request_log_index": "", "wayback_final_url": "", "probe_role": "",
                "probe_utc": "", "wire_encoding": "", "normalized_text_sha256": "",
                "parser_version": "", "wb_span_offsets": "",
                "Dev_T1_eligibility": "UNVERIFIED", "Dev_T2_eligibility": "UNVERIFIED",
                "Dev_T3_eligibility": "UNVERIFIED", "old_dev_evidence_observed_at": "2025-08-30T00:00:00+00:00",
            },
        ],
    )

    _write_jsonl(
        dev04 / "request_log.jsonl",
        [
            {
                "url": "https://vne.test/20",
                "raw_sha256": blob04_sha,
                "capture_utc": "2026-03-01T00:00:00+00:00",
                "probe_index": 7,
                "final_url": "https://web.archive.org/20",
            }
        ],
    )
    (dev04b / "scope_lock.json").write_text("{}", encoding="utf-8")
    (dev04b / "offline_trace.json").write_text(
        json.dumps(
            {
                "traces": [
                    {
                        "claim_id": "R20::c001",
                        "url": "https://vne.test/20",
                        "verified_capture": {
                            "time": "2026-03-01T00:00:00+00:00",
                            "raw_sha256": blob04_sha,
                            "text_sha256": "d" * 64,
                            "offsets": [[2, 6]],
                        },
                        "cutoffs": {"Dev-T1": False, "Dev-T2": False, "Dev-T3": True},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    (dev05 / "scope_lock.json").write_text("{}", encoding="utf-8")
    (dev05 / "dev05_summary.json").write_text("{}", encoding="utf-8")
    _write_csv(
        dev05 / "claim_trace.csv",
        ["claim_id", "final_status", "verified_capture_utc", "reason_code", "old_dev_evidence_observed_at"],
        [
            {
                "claim_id": "R21::c002",
                "final_status": "TIME_BASIS_UNVERIFIED",
                "verified_capture_utc": "",
                "reason_code": "SPAN_MISSING",
                "old_dev_evidence_observed_at": "2025-03-27T12:00:00+00:00",
            }
        ],
    )

    monkeypatch.setattr(dev06, "REPO", repo)
    monkeypatch.setattr(dev06, "DEV01", dev01)
    monkeypatch.setattr(dev06, "DEV02", dev02)
    monkeypatch.setattr(dev06, "DEV03", dev03)
    monkeypatch.setattr(dev06, "DEV04", dev04)
    monkeypatch.setattr(dev06, "DEV04B", dev04b)
    monkeypatch.setattr(dev06, "DEV05", dev05)
    monkeypatch.setattr(dev06, "DEV05_SCRIPT_ARTIFACT", dev05 / "missing_artifact.txt")
    monkeypatch.setattr(dev06, "REPLAY_MANIFEST", replay_manifest)
    monkeypatch.setattr(dev06, "BLOB_DIR", blob_dir)
    monkeypatch.setattr(dev06, "EXPECTED_ROWS", 5)
    monkeypatch.setattr(dev06, "EXPECTED_VERIFIED", 3)
    monkeypatch.setattr(dev06, "EXPECTED_UNVERIFIED", 2)
    monkeypatch.setattr(dev06, "EXPECTED_VERIFIED_BY_SOURCE", {"DEV-02": 1, "DEV-03": 1, "DEV-04B": 1})
    monkeypatch.setattr(dev06, "EXPECTED_UNVERIFIED_BY_READING", {"R21": 1, "R45": 1})
    monkeypatch.setattr(dev06, "R12_EXCLUDED_AT_T1", ["R12::c003"])
    monkeypatch.setattr(
        dev06,
        "rel",
        lambda path: path.relative_to(repo).as_posix() if path.is_relative_to(repo) else path.relative_to(ROOT).as_posix(),
    )
    return {"blob02": blob02_path, "blob03": blob03_path, "blob04": blob04_path}


def test_fixture_consolidate_end_to_end_deterministic_and_cutoff_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    _build_dev06_fixture(repo, monkeypatch)
    run_a, run_b = repo / "out_a", repo / "out_b"

    manifest_a = dev06.consolidate(run_a)
    manifest_b = dev06.consolidate(run_b)
    table_a = run_a / dev06.PARQUET_NAME
    table_b = run_b / dev06.PARQUET_NAME

    assert sha256(table_a) == sha256(table_b)
    assert manifest_a["output"]["sha256"] == sha256(table_a)
    assert manifest_b["output"]["sha256"] == manifest_a["output"]["sha256"]
    assert manifest_b["acceptance_counts"] == manifest_a["acceptance_counts"]
    assert manifest_a["acceptance_counts"]["eligible_by_cutoff"] == {"Dev-T1": 1, "Dev-T2": 2, "Dev-T3": 3}
    assert manifest_a["acceptance_counts"]["r12_excluded_at_dev_t1"] == ["R12::c003"]
    assert manifest_a["acceptance_counts"]["source_flags_agree_all"] is True

    by_key = {row["claim_key"]: row for row in pq.read_table(table_a).to_pylist()}
    assert by_key["R01::c001"]["eligible_dev_t1"] is True  # Inclusive <= boundary.
    assert by_key["R12::c003"]["eligible_dev_t1"] is False  # Strictly after Dev-T1.
    assert by_key["R20::c001"]["eligible_dev_t2"] is False and by_key["R20::c001"]["eligible_dev_t3"] is True
    assert by_key["R45::c001"]["missing_reason_final"] == "DEV03:ARCHIVE_UNREACHABLE_OR_BLOCKED"
    assert by_key["R21::c002"]["missing_reason_final"] == "DEV05:SPAN_MISSING"
    assert by_key["R21::c002"]["verified_evidence_observed_at_utc"] is None
    assert all(not by_key["R21::c002"][f"eligible_dev_t{i}"] for i in (1, 2, 3))

    with pytest.raises(dev06.ConsolidationConflict, match="not empty"):
        dev06.consolidate(run_a)


def test_fixture_consolidate_rejects_tampered_raw_blob(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    paths = _build_dev06_fixture(repo, monkeypatch)
    paths["blob02"].write_bytes(b"tampered-bytes!")
    with pytest.raises(dev06.ConsolidationConflict, match="raw blob bytes do not match"):
        dev06.consolidate(repo / "out_tampered")


def test_real_artifact_guard_skips_only_when_all_paths_absent(tmp_path: Path) -> None:
    absent = tuple(tmp_path / name for name in ("handoff", "table.parquet", "manifest.json", "replay_dir", "replay.json", "blobs"))
    with pytest.raises(pytest.skip.Exception, match="tracked-only checkout"):
        _require_real_s410_dev06_artifacts(absent)

    for existing in absent:
        if existing.suffix:
            existing.write_text("{}", encoding="utf-8")
        else:
            existing.mkdir()
        _require_real_s410_dev06_artifacts(absent)  # Must NOT skip when any single path exists.
        if existing.is_dir():
            existing.rmdir()
        else:
            existing.unlink()
