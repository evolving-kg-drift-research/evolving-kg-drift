"""M1-RETRIEVAL-01 (F7): strict retrieval rows must resolve to their evidence file, hash, record and blob."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from kg_pipeline.contracts import make_row
from kg_pipeline.inventory import scan_acquisition_evidence
from kg_pipeline.retrieval_evidence import verify_retrieval_evidence


def _record(source_id: str, final_url: str, retrieved_at: str) -> dict[str, Any]:
    return {
        "event_id": f"fetch-{source_id}",
        "status": "SUCCESS",
        "source_id": source_id,
        "final_url": final_url,
        "retrieved_at_real": retrieved_at,
    }


ONE = [_record("publisher_a", "https://pub.test/a", "2026-09-01T10:00:00+00:00")]
TWO = ONE + [_record("publisher_b", "https://pub.test/b", "2026-09-02T11:00:00+00:00")]


def _scan(tmp_path: Path, blob_writer, records, *, log: str = "logs/acquisition.jsonl", as_json: bool = False):
    """Write one blob and evidence records the way acquisition does, then let the producer build the rows."""
    _, digest = blob_writer(tmp_path, "Evidence fixture article body")
    stamped = [{**record, "payload_sha256": digest} for record in records]
    target = tmp_path / log
    target.parent.mkdir(parents=True, exist_ok=True)
    if as_json:
        target.write_text(json.dumps({"entries": stamped}), encoding="utf-8")
    else:
        target.write_text("\n".join(json.dumps(record) for record in stamped) + "\n", encoding="utf-8")
    rows, errors = scan_acquisition_evidence(tmp_path, {digest})
    assert errors == []
    return rows


def _version(retrieval, **overrides):
    values = {
        "source_version_id": f"sv_{retrieval['retrieval_id']}",
        "raw_blob_sha256": retrieval["raw_blob_sha256"],
        "retrieval_id": retrieval["retrieval_id"],
        "source_id": retrieval["source_id"],
        "canonical_or_final_url": retrieval["final_url"],
        "retrieved_at_real": retrieval["retrieved_at_real"],
        "archive_datetime": retrieval["archive_datetime"],
        "source_version_status": retrieval["provenance_status"],
        "strict_source_input_eligible": retrieval["strict_source_input_eligible"],
        "evidence_path": retrieval["evidence_path"],
        "evidence_locator": retrieval["evidence_locator"],
    }
    values.update(overrides)
    return make_row("source_versions", **values)


def test_producer_strict_rows_resolve_to_file_hash_locator_and_record(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, TWO)
    assert [row["strict_source_input_eligible"] for row in rows] == [True, True]
    assert verify_retrieval_evidence(tmp_path, rows, []) == []


def test_json_pointer_locator_resolves_inside_a_json_evidence_file(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, ONE, log="data/manifests/acquisition.json", as_json=True)
    assert rows[0]["evidence_locator"] == "$.entries[0]"
    assert verify_retrieval_evidence(tmp_path, rows, []) == []


def test_missing_evidence_file_is_reported(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, ONE)
    (tmp_path / "logs" / "acquisition.jsonl").unlink()
    issues = verify_retrieval_evidence(tmp_path, rows, [])
    assert len(issues) == 1 and "EVIDENCE_FILE_MISSING" in issues[0]


def test_changed_evidence_file_fails_the_file_hash(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, TWO)
    target = tmp_path / "logs" / "acquisition.jsonl"
    lines = target.read_text(encoding="utf-8").splitlines()
    lines[1] = lines[1].replace("publisher_b", "publisher_x")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    issues = verify_retrieval_evidence(tmp_path, rows, [])
    assert issues and all("EVIDENCE_FILE_HASH_MISMATCH" in issue for issue in issues)


def test_record_hash_must_match_the_record_at_the_locator(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, ONE)
    rows[0] = {**rows[0], "evidence_record_sha256": "0" * 64}
    issues = verify_retrieval_evidence(tmp_path, rows, [])
    assert len(issues) == 1 and "EVIDENCE_RECORD_HASH_MISMATCH" in issues[0]


def test_locator_must_point_to_an_existing_line(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, ONE)
    rows[0] = {**rows[0], "evidence_locator": "line:9"}
    issues = verify_retrieval_evidence(tmp_path, rows, [])
    assert len(issues) == 1 and "EVIDENCE_LOCATOR_NOT_FOUND" in issues[0]


def test_record_must_reference_the_row_blob(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, ONE)
    rows[0] = {**rows[0], "raw_blob_sha256": "e" * 64}
    issues = verify_retrieval_evidence(tmp_path, rows, [])
    assert len(issues) == 1 and "EVIDENCE_RECORD_NOT_LINKED_TO_BLOB" in issues[0]


@pytest.mark.parametrize(
    "field, value",
    [
        ("final_url", "https://elsewhere.test/a"),
        ("source_id", "other_publisher"),
        ("retrieved_at_real", "2026-09-05T00:00:00+00:00"),
    ],
)
def test_row_fields_must_match_the_evidence_record(tmp_path, blob_writer, field, value):
    rows = _scan(tmp_path, blob_writer, ONE)
    rows[0] = {**rows[0], field: value}
    issues = verify_retrieval_evidence(tmp_path, rows, [])
    assert len(issues) == 1 and f"EVIDENCE_FIELD_MISMATCH:{field}" in issues[0]


def test_evidence_path_must_stay_inside_the_repository(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, ONE)
    rows[0] = {**rows[0], "evidence_path": "../outside.jsonl"}
    issues = verify_retrieval_evidence(tmp_path, rows, [])
    assert len(issues) == 1 and "EVIDENCE_PATH_OUTSIDE_ROOT" in issues[0]


def test_partial_rows_are_not_file_checked(tmp_path):
    partial = make_row(
        "retrievals",
        retrieval_id="retrieval_partial",
        raw_blob_sha256="d" * 64,
        provenance_status="HASH_MATCHED_EVIDENCE_METADATA_PARTIAL",
        strict_source_input_eligible=False,
        evidence_path="data/manifests/missing.json",
        evidence_locator="$.entries[0]",
        evidence_file_sha256="e" * 64,
        evidence_record_sha256="f" * 64,
    )
    assert verify_retrieval_evidence(tmp_path, [partial], []) == []


def test_source_version_must_link_to_its_strict_retrieval(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, ONE)
    version = _version(rows[0])
    assert verify_retrieval_evidence(tmp_path, rows, [version]) == []

    issues = verify_retrieval_evidence(tmp_path, rows, [{**version, "retrieval_id": "retrieval_missing"}])
    assert len(issues) == 1 and "SOURCE_VERSION_RETRIEVAL_MISSING" in issues[0]

    for field, value in (
        ("raw_blob_sha256", "9" * 64),
        ("evidence_path", "logs/other.jsonl"),
        ("canonical_or_final_url", "https://x.test/"),
    ):
        issues = verify_retrieval_evidence(tmp_path, rows, [{**version, field: value}])
        assert len(issues) == 1 and f"SOURCE_VERSION_FIELD_MISMATCH:{field}" in issues[0]


def test_strict_source_version_cannot_point_at_a_non_strict_retrieval(tmp_path):
    partial = make_row(
        "retrievals",
        retrieval_id="retrieval_partial",
        raw_blob_sha256="d" * 64,
        provenance_status="HASH_MATCHED_EVIDENCE_METADATA_PARTIAL",
        strict_source_input_eligible=False,
    )
    version = make_row(
        "source_versions",
        source_version_id="sv_partial_strict",
        raw_blob_sha256="d" * 64,
        retrieval_id="retrieval_partial",
        source_version_status="VERIFIED_ACQUISITION_EVIDENCE",
        strict_source_input_eligible=True,
    )
    issues = verify_retrieval_evidence(tmp_path, [partial], [version])
    assert any("SOURCE_VERSION_RETRIEVAL_NOT_STRICT" in issue for issue in issues)


def test_link_checks_still_run_when_file_checks_are_disabled(tmp_path, blob_writer):
    rows = _scan(tmp_path, blob_writer, ONE)
    (tmp_path / "logs" / "acquisition.jsonl").unlink()
    assert verify_retrieval_evidence(tmp_path, rows, [], files=False) == []
    issues = verify_retrieval_evidence(
        tmp_path, rows, [_version(rows[0], retrieval_id="retrieval_missing")], files=False
    )
    assert len(issues) == 1 and "SOURCE_VERSION_RETRIEVAL_MISSING" in issues[0]


def test_retrieval_cannot_invent_archive_datetime_when_record_has_no_capture(tmp_path, blob_writer):
    live_rows = _scan(tmp_path, blob_writer, ONE)
    tampered = [{**live_rows[0], "archive_datetime": "2026-09-01T10:00:00+00:00"}]
    issues = verify_retrieval_evidence(tmp_path, tampered, [])
    assert len(issues) == 1 and "EVIDENCE_FIELD_MISMATCH:archive_datetime" in issues[0]

    legacy_record = {
        **_record("publisher_c", "https://pub.test/c", "2026-09-03T12:00:00+00:00"),
        "archive_or_revision_datetime": "2026-01-30T18:53:02+00:00",
    }
    legacy_rows = _scan(tmp_path, blob_writer, [legacy_record], log="logs/legacy.jsonl")
    tampered_legacy = [{**legacy_rows[0], "archive_datetime": "2026-01-30T18:53:02+00:00"}]
    legacy_issues = verify_retrieval_evidence(tmp_path, tampered_legacy, [])
    assert len(legacy_issues) == 1 and "EVIDENCE_FIELD_MISMATCH:archive_datetime" in legacy_issues[0]


@pytest.mark.parametrize("bad_row_capture", ["2026-01-30T19:53:02+00:00", None])
def test_retrieval_archive_datetime_must_match_evidence_record_instant(tmp_path, blob_writer, bad_row_capture):
    record = {
        **_record("publisher_a", "https://pub.test/a", "2026-09-01T10:00:00+00:00"),
        "archive_datetime": "2026-01-30T18:53:02Z",
    }
    rows = _scan(tmp_path, blob_writer, [record])
    tampered = [{**rows[0], "archive_datetime": bad_row_capture}]
    issues = verify_retrieval_evidence(tmp_path, tampered, [])
    assert len(issues) == 1 and "EVIDENCE_FIELD_MISMATCH:archive_datetime" in issues[0]


@pytest.mark.parametrize(
    "retrieval_capture, version_capture",
    [
        ("2026-01-30T18:53:02+00:00", "2026-01-30T19:53:02+00:00"),
        ("2026-01-30T18:53:02+00:00", None),
        (None, "2026-01-30T18:53:02+00:00"),
    ],
)
def test_source_version_archive_datetime_must_match_retrieval_instant(
    tmp_path, blob_writer, retrieval_capture, version_capture
):
    base_record = _record("publisher_a", "https://pub.test/a", "2026-09-01T10:00:00+00:00")
    record = {**base_record, "archive_datetime": retrieval_capture} if retrieval_capture is not None else base_record
    rows = _scan(tmp_path, blob_writer, [record])
    version = _version(rows[0], archive_datetime=version_capture)
    issues = verify_retrieval_evidence(tmp_path, rows, [version])
    assert len(issues) == 1 and "SOURCE_VERSION_FIELD_MISMATCH:archive_datetime" in issues[0]
    issues_link_only = verify_retrieval_evidence(tmp_path, rows, [version], files=False)
    assert len(issues_link_only) == 1 and "SOURCE_VERSION_FIELD_MISMATCH:archive_datetime" in issues_link_only[0]


def test_archive_datetime_matches_across_different_timezone_offsets_for_same_utc_instant(tmp_path, blob_writer):
    record = {
        **_record("publisher_a", "https://pub.test/a", "2026-09-01T10:00:00+00:00"),
        "archive_datetime": "2026-01-31T01:53:02+07:00",
    }
    rows = _scan(tmp_path, blob_writer, [record])
    row_z = [{**rows[0], "archive_datetime": "2026-01-30T18:53:02Z"}]
    version_est = _version(rows[0], archive_datetime="2026-01-30T13:53:02-05:00")
    assert verify_retrieval_evidence(tmp_path, row_z, [version_est]) == []


def test_live_crawl_and_unclassified_legacy_record_pass_with_null_archive_datetime(tmp_path, blob_writer):
    live_record = _record("publisher_a", "https://pub.test/live", "2026-09-01T10:00:00+00:00")
    legacy_record = {
        **_record("publisher_b", "https://pub.test/legacy", "2026-09-02T11:00:00+00:00"),
        "archive_or_revision_datetime": "2026-01-30T18:53:02+00:00",
    }
    rows = _scan(tmp_path, blob_writer, [live_record, legacy_record])
    assert [row["archive_datetime"] for row in rows] == [None, None]
    versions = [_version(row) for row in rows]
    assert [version["archive_datetime"] for version in versions] == [None, None]
    assert verify_retrieval_evidence(tmp_path, rows, versions) == []


def test_corroborating_evidence_references_are_verified_for_file_hash_record_and_consistency(
    tmp_path, blob_writer
):
    from kg_pipeline.acquisition import AcquisitionTarget, TransportResult, acquire_raw_targets
    from kg_pipeline.inventory import run_inventory
    from kg_pipeline.run import get_run_dir, init_run

    import pyarrow.parquet as pq
    import yaml

    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "sources.yaml").write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    init_run(tmp_path, "f4_verifier_run", mode="inventory")
    acquire_raw_targets(
        tmp_path,
        "f4_verifier_run",
        [AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/f4-verify.html")],
        lambda target: TransportResult(
            ok=True,
            final_url="https://vnexpress.net/f4-verify.html",
            payload=b"<html><body><article><p>F4 verifier fixture body.</p></article></body></html>",
            retrieved_at_real="2026-09-07T04:06:59+00:00",
            archive_datetime="2026-01-30T18:53:02+00:00",
            http_status=200,
        ),
    )
    run_dir = get_run_dir(tmp_path, "f4_verifier_run")
    wal_mirror = tmp_path / "logs" / "acquisition_attempts_wal.jsonl"
    wal_mirror.write_text((run_dir / "logs" / "acquisition_attempts_wal.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    run_inventory(tmp_path, "f4_verifier_run", verify_inputs=False)

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()
    assert len(ret_rows) == 1
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=prov_rows) == []

    # 1. Free-form prose / missing structured record_sha256 in corroborating reference must fail.
    bad_reason = [
        {**r, "reason": "also seen in second log without structured json"}
        if r["field_name"] == "retrieval_evidence_reference"
        else r
        for r in prov_rows
    ]
    issues = verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=bad_reason)
    assert any("EVIDENCE_REF_INVALID_METADATA" in issue for issue in issues)

    # 2. Orphan retrieval_id in ledger must fail.
    orphan_ref = [
        {**r, "recovered_value": "retrieval_missing_999"}
        if r["field_name"] == "retrieval_evidence_reference"
        else r
        for r in prov_rows
    ]
    issues = verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=orphan_ref)
    assert any("EVIDENCE_REF_ORPHAN_RETRIEVAL" in issue for issue in issues)

    # 3. Corroborating locator missing or record hash mismatch must fail.
    bad_locator = [
        {**r, "evidence_locator": "line:999"}
        if r["recovery_status"] == "RETRIEVAL_EVIDENCE_CORROBORATING"
        else r
        for r in prov_rows
    ]
    issues = verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=bad_locator)
    assert any("EVIDENCE_LOCATOR_NOT_FOUND" in issue for issue in issues)

    # 4. Mutated corroborating evidence file on disk must fail file hash check.
    orig_bytes = (tmp_path / "logs" / "raw_acquisition_log.jsonl").read_bytes()
    (tmp_path / "logs" / "raw_acquisition_log.jsonl").write_bytes(
        orig_bytes.replace(b"f4-verify.html", b"f4-tamper.html")
    )
    issues = verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=prov_rows)
    assert any("EVIDENCE_FILE_HASH_MISMATCH" in issue for issue in issues)


def _write_f4_review_fixture(
    tmp_path: Path,
    blob_writer: Any,
    *,
    extra_fetch_same_blob: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    import pyarrow.parquet as pq
    import yaml

    from kg_pipeline.acquisition import AcquisitionTarget, TransportResult, acquire_raw_targets
    from kg_pipeline.inventory import run_inventory
    from kg_pipeline.run import get_run_dir, init_run

    _ = blob_writer
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "sources.yaml").write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    init_run(tmp_path, "f4_review_run", mode="inventory")
    payload = b"<html><body><article><p>F4 review fixture body.</p></article></body></html>"
    acquire_raw_targets(
        tmp_path,
        "f4_review_run",
        [AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/f4-review.html")],
        lambda target: TransportResult(
            ok=True,
            final_url="https://vnexpress.net/f4-review.html",
            payload=payload,
            retrieved_at_real="2026-09-07T04:06:59+00:00",
            archive_datetime="2026-01-30T18:53:02+00:00",
            http_status=200,
        ),
    )
    if extra_fetch_same_blob:
        acquire_raw_targets(
            tmp_path,
            "f4_review_run",
            [AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/f4-review-2.html")],
            lambda target: TransportResult(
                ok=True,
                final_url="https://vnexpress.net/f4-review.html",
                payload=payload,
                retrieved_at_real="2026-09-08T04:06:59+00:00",
                archive_datetime="2026-01-30T18:53:02+00:00",
                http_status=200,
            ),
        )
    run_dir = get_run_dir(tmp_path, "f4_review_run")
    wal_lines = (run_dir / "logs" / "acquisition_attempts_wal.jsonl").read_text(encoding="utf-8").splitlines()
    tz7_lines = []
    for line in wal_lines:
        rec = json.loads(line)
        if isinstance(rec.get("retrieved_at_real"), str):
            rec["retrieved_at_real"] = rec["retrieved_at_real"].replace("04:06:59+00:00", "11:06:59+07:00")
        tz7_lines.append(json.dumps(rec))
    (tmp_path / "logs" / "acquisition_attempts_wal.jsonl").write_text("\n".join(tz7_lines) + "\n", encoding="utf-8")

    run_inventory(tmp_path, "f4_review_run", verify_inputs=False)
    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()
    return ret_rows, sv_rows, prov_rows


def _tamper_corroborating_record(
    tmp_path: Path,
    prov_rows: list[dict[str, Any]],
    **field_updates: Any,
) -> list[dict[str, Any]]:
    import json

    from kg_pipeline.hashing import canonical_json, sha256_file, sha256_json

    updated_ledger: list[dict[str, Any]] = []
    for row in prov_rows:
        if (
            row.get("field_name") == "retrieval_evidence_reference"
            and row.get("recovery_status") == "RETRIEVAL_EVIDENCE_CORROBORATING"
        ):
            ev_path = tmp_path / str(row["evidence_path"])
            lines = ev_path.read_text(encoding="utf-8").splitlines()
            idx = int(str(row["evidence_locator"]).split(":", 1)[1]) - 1
            record = json.loads(lines[idx])
            record.update(field_updates)
            lines[idx] = json.dumps(record)
            ev_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            meta = json.loads(str(row["reason"]))
            meta["evidence_record_sha256"] = sha256_json(record)
            updated_ledger.append(
                {
                    **row,
                    "evidence_file_sha256": sha256_file(ev_path),
                    "reason": canonical_json(meta),
                }
            )
        else:
            updated_ledger.append(row)
    return updated_ledger


def test_f4_review_rejects_corroborating_tamper_with_valid_hashes(tmp_path: Path, blob_writer: Any) -> None:
    base_root = tmp_path / "base"
    ret_rows, sv_rows, prov_rows = _write_f4_review_fixture(base_root, blob_writer)
    assert len(ret_rows) == 1
    assert any(
        r.get("field_name") == "retrieval_evidence_reference"
        and r.get("recovery_status") == "RETRIEVAL_EVIDENCE_CORROBORATING"
        for r in prov_rows
    )
    assert verify_retrieval_evidence(base_root, ret_rows, sv_rows, provenance_recovery_ledger=prov_rows) == []

    # 1. Corroborating record with different attempt_id (hashes updated to match disk).
    root_a = tmp_path / "case_attempt"
    ret_a, sv_a, prov_a = _write_f4_review_fixture(root_a, blob_writer)
    prov_a_bad = _tamper_corroborating_record(root_a, prov_a, attempt_id="att-other-999")
    issues_a = verify_retrieval_evidence(root_a, ret_a, sv_a, provenance_recovery_ledger=prov_a_bad)
    assert any("EVIDENCE_REF_EVENT_IDENTITY_MISMATCH" in issue for issue in issues_a)

    # 2. Corroborating record with different run_id (hashes updated to match disk).
    root_b = tmp_path / "case_run"
    ret_b, sv_b, prov_b = _write_f4_review_fixture(root_b, blob_writer)
    prov_b_bad = _tamper_corroborating_record(root_b, prov_b, run_id="run-other-999")
    issues_b = verify_retrieval_evidence(root_b, ret_b, sv_b, provenance_recovery_ledger=prov_b_bad)
    assert any("EVIDENCE_REF_EVENT_IDENTITY_MISMATCH" in issue for issue in issues_b)

    # 3. Corroborating record with failed outcome (status=FAILURE, http_status=500).
    root_c = tmp_path / "case_fail"
    ret_c, sv_c, prov_c = _write_f4_review_fixture(root_c, blob_writer)
    prov_c_bad = _tamper_corroborating_record(
        root_c, prov_c, status="FAILURE", http_status=500, error="upstream_500"
    )
    issues_c = verify_retrieval_evidence(root_c, ret_c, sv_c, provenance_recovery_ledger=prov_c_bad)
    assert any("EVIDENCE_REF_OUTCOME" in issue for issue in issues_c)

    # 4. Corroborating record with conflicting http_status (201 vs 200 on primary).
    root_d = tmp_path / "case_http"
    ret_d, sv_d, prov_d = _write_f4_review_fixture(root_d, blob_writer)
    prov_d_bad = _tamper_corroborating_record(root_d, prov_d, http_status=201)
    issues_d = verify_retrieval_evidence(root_d, ret_d, sv_d, provenance_recovery_ledger=prov_d_bad)
    assert any("EVIDENCE_REF_OUTCOME" in issue for issue in issues_d)


def test_f4_review_rejects_bad_identity_metadata_and_group_structure(tmp_path: Path, blob_writer: Any) -> None:
    from kg_pipeline.hashing import canonical_json

    ret_rows, sv_rows, prov_rows = _write_f4_review_fixture(tmp_path, blob_writer)
    rid = ret_rows[0]["retrieval_id"]

    def _mutate_ref(target_status: str, **meta_updates: Any) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for row in prov_rows:
            if row.get("field_name") == "retrieval_evidence_reference" and row.get("recovery_status") == target_status:
                meta = json.loads(str(row["reason"]))
                meta.update(meta_updates)
                out.append({**row, "reason": canonical_json(meta)})
            else:
                out.append(row)
        return out

    # Unsupported rule_version fails in both files=False and files=True modes.
    bad_rule = _mutate_ref("RETRIEVAL_EVIDENCE_CORROBORATING", rule_version="retrieval_event_identity_v999")
    for files_mode in (False, True):
        issues = verify_retrieval_evidence(
            tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=bad_rule, files=files_mode
        )
        assert any("EVIDENCE_REF_UNSUPPORTED_RULE_VERSION" in issue for issue in issues)

    # Wrong event_identifier / run_scope / event_identity_key fails without needing disk read too.
    bad_ident = _mutate_ref(
        "RETRIEVAL_EVIDENCE_CORROBORATING",
        run_scope="run:wrong",
        event_identifier="att-wrong",
        event_identity_key=canonical_json(
            {
                "rule_version": "retrieval_event_identity_v1",
                "run_scope": "run:wrong",
                "id_namespace": "attempt_id",
                "event_identifier": "att-wrong",
            }
        ),
    )
    for files_mode in (False, True):
        issues = verify_retrieval_evidence(
            tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=bad_ident, files=files_mode
        )
        assert any("IDENTITY_MISMATCH" in issue for issue in issues)
        assert any("EVIDENCE_REF_GROUP_IDENTITY_MISMATCH" in issue for issue in issues)

    # Mismatched event_identity_key string only (declared fields untouched) fails.
    bad_key_only = _mutate_ref("RETRIEVAL_EVIDENCE_CORROBORATING", event_identity_key='{"tampered":true}')
    for files_mode in (False, True):
        issues = verify_retrieval_evidence(
            tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=bad_key_only, files=files_mode
        )
        assert any("IDENTITY_MISMATCH" in issue for issue in issues)
        assert any("EVIDENCE_REF_GROUP_IDENTITY_MISMATCH" in issue for issue in issues)

    # Role vs recovery_status mismatch rejected.
    bad_role = _mutate_ref("RETRIEVAL_EVIDENCE_CORROBORATING", role="PRIMARY")
    for files_mode in (False, True):
        issues = verify_retrieval_evidence(
            tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=bad_role, files=files_mode
        )
        assert any("EVIDENCE_REF_ROLE_MISMATCH" in issue for issue in issues)

    # Zero PRIMARY entries in ledger group rejected.
    zero_primary = [
        {
            **row,
            "recovery_status": "RETRIEVAL_EVIDENCE_CORROBORATING",
            "reason": canonical_json({**json.loads(str(row["reason"])), "role": "CORROBORATING"}),
        }
        if row.get("field_name") == "retrieval_evidence_reference"
        else row
        for row in prov_rows
    ]
    for files_mode in (False, True):
        issues = verify_retrieval_evidence(
            tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=zero_primary, files=files_mode
        )
        assert any(rid in issue and "EVIDENCE_REF_PRIMARY_COUNT" in issue for issue in issues)

    # Two PRIMARY entries in ledger group rejected.
    two_primary = [
        {
            **row,
            "recovery_status": "RETRIEVAL_EVIDENCE_PRIMARY",
            "reason": canonical_json({**json.loads(str(row["reason"])), "role": "PRIMARY"}),
        }
        if row.get("field_name") == "retrieval_evidence_reference"
        else row
        for row in prov_rows
    ]
    for files_mode in (False, True):
        issues = verify_retrieval_evidence(
            tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=two_primary, files=files_mode
        )
        assert any(rid in issue and "EVIDENCE_REF_PRIMARY_COUNT" in issue for issue in issues)


def test_f4_review_preserves_distinct_fetches_same_blob_and_pre_f4_compatibility(
    tmp_path: Path, blob_writer: Any
) -> None:
    ret_rows, sv_rows, prov_rows = _write_f4_review_fixture(
        tmp_path, blob_writer, extra_fetch_same_blob=True
    )
    assert len(ret_rows) == 2
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=prov_rows) == []
    # Pre-F4 compatibility: verifying strict rows without F4 ledger entries remains valid.
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=None) == []
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=[]) == []


def _write_wayback_case(
    tmp_path: Path,
    *,
    rel_log: str = "logs/historical_wayback.jsonl",
    record_overrides: dict[str, Any] | None = None,
    payload: bytes = b"<html><body><article><p>Wayback Memento fixture article body.</p></article></body></html>",
) -> tuple[str, dict[str, Any]]:
    import hashlib

    from kg_pipeline.run import init_run
    import yaml

    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    if not (cfg_dir / "sources.yaml").is_file():
        (cfg_dir / "sources.yaml").write_text(
            yaml.safe_dump(
                {
                    "source_registry_version": "1.0.0",
                    "sources": {
                        "vnexpress_sohoa": {
                            "source_id": "vnexpress_sohoa",
                            "name": "VnExpress So Hoa",
                            "domain": "vnexpress.net",
                            "source_type": "news",
                            "rss": "https://vnexpress.net/rss/so-hoa.rss",
                            "enabled": True,
                        }
                    },
                },
                sort_keys=False,
            ),
            encoding="utf-8",
        )
    digest = hashlib.sha256(payload).hexdigest()
    blob_path = tmp_path / "data" / "raw" / "stage_4_4" / "blobs" / "sha256" / digest[:2] / f"{digest}.bin"
    blob_path.parent.mkdir(parents=True, exist_ok=True)
    blob_path.write_bytes(payload)

    base_record: dict[str, Any] = {
        "event_type": "raw_acquisition",
        "acquisition_event_id": f"acq_{digest[:16]}",
        "run_id": "wayback_adapter_run",
        "source_id": "vnexpress_sohoa",
        "url": "https://vnexpress.net/sample-wayback.html",
        "requested_url": "https://web.archive.org/web/20251231124637id_/https://vnexpress.net/sample-wayback.html",
        "final_url": "https://web.archive.org/web/20251230052127id_/https://vnexpress.net/sample-wayback.html",
        "archived_original_url": "https://vnexpress.net/sample-wayback.html",
        "archive_original_matches_url": True,
        "acquisition_mode": "historical_wayback_article",
        "probe_target_datetime": "2025-12-31T12:46:37+00:00",
        "archive_or_revision_datetime": "2025-12-30T05:21:27+00:00",
        "retrieved_at_real": "2026-09-07T04:02:50+00:00",
        "published_at_declared": "2025-12-27T07:16:09+07:00",
        "updated_at_declared": "2025-12-28T06:58:17+07:00",
        "http_status": 200,
        "content_hash_sha256": digest,
        "provenance_status": "complete",
        "version_eligible": True,
        "http_headers_json": json.dumps(
            {
                "memento-datetime": "Tue, 30 Dec 2025 05:21:27 GMT",
                "x-archive-src": "GDELT-20251230034953-crawl928/warc.gz",
            }
        ),
    }
    if record_overrides:
        base_record.update(record_overrides)
    log_path = tmp_path / rel_log
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(base_record) + "\n", encoding="utf-8")
    if not (tmp_path / "data" / "manifests").exists():
        init_run(tmp_path, "wayback_adapter_run", mode="inventory")
    return digest, base_record


def test_wayback_adapter_promotes_valid_memento_capture_and_verifies_independently(tmp_path: Path) -> None:
    import pyarrow.parquet as pq

    from kg_pipeline.inventory import run_inventory
    from kg_pipeline.run import get_run_dir

    # Even when capture happens to equal published_at_declared / updated_at_declared, valid capture promotes.
    root = tmp_path / "valid_wayback"
    _write_wayback_case(
        root,
        record_overrides={
            "published_at_declared": "2025-12-30T05:21:27+00:00",
            "updated_at_declared": "2025-12-30T05:21:27+00:00",
        },
    )
    run_inventory(root, "wayback_adapter_run", verify_inputs=False)
    run_dir = get_run_dir(root, "wayback_adapter_run")
    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()
    missing_rows = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()

    assert len(ret_rows) == 1
    assert ret_rows[0]["strict_source_input_eligible"] is True
    assert ret_rows[0]["archive_datetime"] == "2025-12-30T05:21:27+00:00"
    assert sv_rows[0]["archive_datetime"] == "2025-12-30T05:21:27+00:00"
    assert not any(m.get("issue_type") == "UNCLASSIFIED_ARCHIVE_OR_REVISION_DATETIME" for m in missing_rows)

    arch_ledger = [
        r
        for r in prov_rows
        if r.get("field_name") == "archive_datetime" and r.get("raw_blob_sha256") == ret_rows[0]["raw_blob_sha256"]
    ]
    assert len(arch_ledger) == 1
    assert arch_ledger[0]["recovery_status"] == "RECOVERED_BY_ADAPTER"
    meta = json.loads(arch_ledger[0]["reason"])
    assert meta["adapter_version"] == "historical_wayback_memento_capture_v1"
    assert meta["evidence_locator"] == ret_rows[0]["evidence_locator"]
    assert meta["evidence_record_sha256"] == ret_rows[0]["evidence_record_sha256"]

    assert verify_retrieval_evidence(root, ret_rows, sv_rows, provenance_recovery_ledger=prov_rows, files=True) == []

    # Removing or tampering adapter provenance must fail verification when ledger is supplied.
    tampered_ledger = [
        {**r, "reason": json.dumps({**json.loads(r["reason"]), "adapter_version": "unknown_adapter_v0"})}
        if r.get("field_name") == "archive_datetime"
        else r
        for r in prov_rows
    ]
    issues = verify_retrieval_evidence(
        root, ret_rows, sv_rows, provenance_recovery_ledger=tampered_ledger, files=True
    )
    assert any("archive_datetime" in issue or "ADAPTER" in issue for issue in issues)


@pytest.mark.parametrize(
    "case_name, overrides",
    [
        ("missing_memento_header", {"http_headers_json": "{}"}),
        (
            "memento_vs_replay_url_conflict",
            {
                "http_headers_json": json.dumps({"memento-datetime": "Wed, 31 Dec 2025 12:46:37 GMT"}),
                "archive_or_revision_datetime": "2025-12-30T05:21:27+00:00",
            },
        ),
        (
            "legacy_contradicts_memento",
            {
                "archive_or_revision_datetime": "2025-12-29T00:00:00+00:00",
            },
        ),
        (
            "original_url_mismatch_despite_true_flag",
            {
                "url": "https://vnexpress.net/other-article-slug.html",
                "archive_original_matches_url": True,
            },
        ),
        (
            "probe_timestamp_only_without_replay_match",
            {
                "final_url": "https://web.archive.org/web/20251230052127id_/https://vnexpress.net/sample-wayback.html",
                "http_headers_json": json.dumps({"memento-datetime": "Wed, 31 Dec 2025 12:46:37 GMT"}),
                "archive_or_revision_datetime": "2025-12-31T12:46:37+00:00",
            },
        ),
    ],
)
def test_wayback_adapter_rejects_missing_header_contradictions_and_url_mismatch(
    tmp_path: Path, case_name: str, overrides: dict[str, Any]
) -> None:
    root = tmp_path / case_name
    digest, _ = _write_wayback_case(root, record_overrides=overrides)
    rows, errors = scan_acquisition_evidence(root, {digest})
    assert errors == []
    assert len(rows) == 1
    assert rows[0]["archive_datetime"] is None

    # Even if a downstream row tries to claim the timestamp, verifier recomputation must reject it.
    forged_row = [{**rows[0], "archive_datetime": "2025-12-30T05:21:27+00:00"}]
    issues = verify_retrieval_evidence(root, forged_row, [], files=True)
    assert any("archive_datetime" in issue or "ADAPTER" in issue for issue in issues)


def test_strict_outcome_guard_blocks_all_adverse_outcomes_without_f4_ledger(tmp_path: Path) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    adverse_cases = [
        (
            "hist_404",
            "logs/hist_404.jsonl",
            {
                "provenance_status": "historical_archive_http_or_content_failure",
                "http_status": 404,
                "error": "http_status_404",
                "version_eligible": False,
                "http_headers_json": "{}",
            },
        ),
        (
            "hist_mismatch",
            "logs/hist_mismatch.jsonl",
            {
                "provenance_status": "historical_archive_original_mismatch",
                "url": "https://vnexpress.net/40-trieu-tan.html",
                "archived_original_url": "https://vnexpress.net/40-tan.html",
                "final_url": "https://web.archive.org/web/20251230052127id_/https://vnexpress.net/40-tan.html",
                "archive_original_matches_url": False,
                "version_eligible": False,
            },
        ),
        (
            "current_failure",
            "logs/curr_fail.jsonl",
            {
                "acquisition_mode": "current_article",
                "final_url": "https://vnexpress.net/sample-wayback.html",
                "archive_or_revision_datetime": None,
                "http_headers_json": "{}",
                "provenance_status": "current_http_or_content_failure",
                "version_eligible": False,
            },
        ),
        (
            "current_soft404",
            "logs/curr_soft404.jsonl",
            {
                "acquisition_mode": "current_article",
                "final_url": "https://vnexpress.net/404.html",
                "archive_or_revision_datetime": None,
                "http_headers_json": "{}",
                "provenance_status": "complete",
                "version_eligible": True,
                "acquisition_event_id": "acq_soft404_test_01",
            },
        ),
    ]

    for name, rel_log, overrides in adverse_cases:
        case_root = tmp_path / name
        digest, _ = _write_wayback_case(
            case_root, rel_log=rel_log, record_overrides=overrides, payload=f"<body>{name}</body>".encode()
        )
        if name == "current_soft404":
            rev_path = case_root / "data" / "stage_4_4_runs" / "stage4_4_final_canonical_v2" / "reclassification_decisions.parquet"
            rev_path.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(
                pa.table({"acquisition_event_id": ["acq_soft404_test_01"]}),
                rev_path,
            )
        rows, errors = scan_acquisition_evidence(case_root, {digest})
        assert errors == []
        assert len(rows) == 1
        # Producer keeps the record for traceability, never promotes capture or sets strict=True.
        assert rows[0]["strict_source_input_eligible"] is False
        assert rows[0]["archive_datetime"] is None

        # Without any F4 ledger, verifier must still reject a forged strict=True claim via outcome verification.
        forged_strict = [{**rows[0], "strict_source_input_eligible": True}]
        for ledger in (None, []):
            issues = verify_retrieval_evidence(
                case_root, forged_strict, [], provenance_recovery_ledger=ledger, files=True
            )
            assert any("EVIDENCE_OUTCOME_BLOCKED" in issue for issue in issues), (name, issues)


def test_verify_blocks_forged_strict_vnexpress_soft404_destination_even_when_hashes_match(tmp_path: Path):
    forged_cases = [
        ("exact_404_html", "https://vnexpress.net/bai-goc-4993785.html", "https://vnexpress.net/404.html"),
        ("query_and_fragment", "https://vnexpress.net/bai-goc-4992586.html", "https://VNEXPRESS.NET/404.html?x=1#y"),
    ]
    for name, req_url, fin_url in forged_cases:
        case_root = tmp_path / name
        digest, _ = _write_wayback_case(
            case_root,
            rel_log="data/stage_4_4_runs/stage4_4_raw_pilot_v1/raw_acquisition_log.jsonl",
            record_overrides={
                "acquisition_mode": "current_article",
                "requested_url": req_url,
                "final_url": fin_url,
                "archive_or_revision_datetime": None,
                "http_headers_json": "{}",
                "provenance_status": "complete",
                "version_eligible": True,
                "http_status": 200,
            },
            payload=b"<html><body><div>62KB style error template</div></body></html>",
        )
        rows, errors = scan_acquisition_evidence(case_root, {digest})
        assert errors == []
        assert len(rows) == 1
        assert rows[0]["strict_source_input_eligible"] is False
        assert rows[0]["provenance_status"] == "acquisition_success_v3:SOFT404_VNEXPRESS_DESTINATION_V1"

        # Forge strict=True & provenance_status=VERIFIED while file, record, blob, URL, and timestamps all match 100%.
        forged_strict = [
            {
                **rows[0],
                "strict_source_input_eligible": True,
                "provenance_status": "VERIFIED_ACQUISITION_EVIDENCE",
            }
        ]
        issues = verify_retrieval_evidence(case_root, forged_strict, [], files=True)
        assert any("EVIDENCE_OUTCOME_BLOCKED:SOFT404_VNEXPRESS_DESTINATION_V1" in issue for issue in issues), (
            name,
            issues,
        )

    # Negative controls: valid article containing 404 in slug, other host /404.html, and requested_url=/404.html -> 0 issues
    valid_controls = [
        ("slug_404", "https://vnexpress.net/loi-404-thuong-gap-5000001.html", "https://vnexpress.net/loi-404-thuong-gap-5000001.html"),
        ("other_host", "https://example.org/404.html", "https://example.org/404.html"),
        ("requested_404_final_ok", "https://vnexpress.net/404.html", "https://vnexpress.net/tin-chinh-thuc-5000002.html"),
    ]
    for name, req_url, fin_url in valid_controls:
        case_root = tmp_path / f"ctrl_{name}"
        digest, _ = _write_wayback_case(
            case_root,
            rel_log="data/stage_4_4_runs/stage4_4_raw_pilot_v1/raw_acquisition_log.jsonl",
            record_overrides={
                "acquisition_mode": "current_article",
                "requested_url": req_url,
                "final_url": fin_url,
                "archive_or_revision_datetime": None,
                "http_headers_json": "{}",
                "provenance_status": "complete",
                "version_eligible": True,
                "http_status": 200,
            },
            payload=f"<html><body><article>{name}</article></body></html>".encode(),
        )
        rows, errors = scan_acquisition_evidence(case_root, {digest})
        assert errors == []
        assert len(rows) == 1
        assert rows[0]["strict_source_input_eligible"] is True
        issues = verify_retrieval_evidence(case_root, rows, [], files=True)
        assert issues == [], (name, issues)

