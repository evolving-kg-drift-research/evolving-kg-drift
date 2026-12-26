import pytest

from kg_pipeline.contracts import (
    ContractError,
    make_row,
    validate_raw_source_version_rows,
    validate_retrieval_rows,
)
from kg_pipeline.inventory import _parse_aware_utc, _recovery_row

VERIFIED = "VERIFIED_ACQUISITION_EVIDENCE"
PARTIAL = "PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN"


def retrieval(value, *, strict=True, archive_datetime=None):
    """A strict row carries the verified status and an evidence reference; a partial row carries its reason."""
    if not strict:
        return make_row(
            "retrievals",
            retrieval_id="fixture",
            raw_blob_sha256="a" * 64,
            source_id="fixture",
            final_url="https://example.test/article",
            retrieved_at_real=value,
            archive_datetime=archive_datetime,
            recorded_event_at=value,
            recorded_event_time_field="retrieved_at_real",
            provenance_status=PARTIAL,
            strict_source_input_eligible=False,
        )
    return make_row(
        "retrievals",
        retrieval_id="fixture",
        raw_blob_sha256="a" * 64,
        source_id="fixture",
        final_url="https://example.test/article",
        retrieved_at_real=value,
        archive_datetime=archive_datetime,
        recorded_event_at=value,
        recorded_event_time_field="retrieved_at_real",
        provenance_status=VERIFIED,
        strict_source_input_eligible=True,
        evidence_path="data/stage_4_4_runs/fixture/raw_acquisition_log.jsonl",
        evidence_locator="line:1",
        evidence_file_sha256="b" * 64,
        evidence_record_sha256="c" * 64,
    )


@pytest.mark.parametrize("value", ["UNKNOWN", "2025-02-30T12:00:00Z", "2025-01-01", "2025-01-01T12:00:00", 123])
def test_invalid_strict_timestamp_rejected(value):
    with pytest.raises(ContractError, match="timezone-aware ISO"):
        validate_retrieval_rows([retrieval(value)])


@pytest.mark.parametrize("value", ["2025-01-01T12:00:00Z", "2025-01-01T19:00:00+07:00"])
def test_explicit_timezone_preserved(value):
    row = retrieval(value)
    validate_retrieval_rows([row])
    assert row["retrieved_at_real"] == value


def test_non_strict_unknown_remains_auditable():
    row = retrieval("UNKNOWN", strict=False)
    validate_retrieval_rows([row])
    assert not row["strict_source_input_eligible"]


@pytest.mark.parametrize("value", ["UNKNOWN", "2025-02-30T12:00:00Z", "2025-01-01", "2025-01-01T12:00:00", "", 123])
def test_invalid_strict_archive_datetime_rejected_with_locator(value):
    row = retrieval("2025-01-01T12:00:00Z", archive_datetime=value)
    with pytest.raises(ContractError) as exc_info:
        validate_retrieval_rows([row])
    message = str(exc_info.value)
    assert "timezone-aware ISO" in message
    assert "raw_acquisition_log.jsonl" in message
    assert "line:1" in message


def test_recovery_row_does_not_substitute_capture_and_normalizes_utc():
    no_capture = _recovery_row(
        "a" * 64,
        {
            "event_id": "evt-1",
            "status": "SUCCESS",
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/a.html",
            "retrieved_at_real": "2026-09-07T11:07:59+07:00",
            "published_at_declared": "2026-01-09T00:00:00+00:00",
            "updated_at_declared": "2026-01-10T00:00:00+00:00",
            "archive_or_revision_datetime": "2026-01-11T00:00:00+00:00",
        },
        "logs/acquisition.jsonl",
        "line:1",
        "b" * 64,
        set(),
        False,
    )
    assert no_capture["archive_datetime"] is None
    assert no_capture["retrieved_at_real"] == "2026-09-07T11:07:59+07:00"
    assert no_capture["strict_source_input_eligible"] is True

    with_capture = _recovery_row(
        "a" * 64,
        {
            "event_id": "evt-2",
            "status": "SUCCESS",
            "source_id": "vnexpress_sohoa",
            "final_url": "https://web.archive.org/web/20260130185302id_/https://vnexpress.net/a.html",
            "retrieved_at_real": "2026-09-07T04:00:00+00:00",
            "archive_datetime": "2026-01-31T01:53:02+07:00",
        },
        "logs/acquisition.jsonl",
        "line:2",
        "b" * 64,
        set(),
        False,
    )
    assert with_capture["archive_datetime"] == _parse_aware_utc("2026-01-30T18:53:02Z").isoformat()
    validate_retrieval_rows([no_capture, with_capture])


def test_raw_source_versions_rejects_naive_archive_or_revision_datetime():
    row = make_row(
        "raw_source_versions",
        raw_source_id="rawsource_1",
        source_id="vnexpress_sohoa",
        url="https://vnexpress.net/a.html",
        content_hash_sha256="a" * 64,
        retrieved_at_real="2026-09-07T04:00:00+00:00",
        published_at_declared=None,
        updated_at_declared=None,
        archive_or_revision_datetime="2026-01-30T18:53:02",
        source_version_relation="unknown",
        raw_blob_path="data/raw/stage_4_4/blobs/sha256/aa/" + "a" * 64 + ".bin",
    )
    with pytest.raises(ContractError, match="timezone-aware"):
        validate_raw_source_version_rows([row])


@pytest.mark.parametrize("value", ["2025-01-01T12:00:00Z", "2025-01-01T12:00:00z"])
def test_z_suffix_accepted_and_preserved_across_contracts_and_inventory(value):
    ret_row = retrieval(value)
    validate_retrieval_rows([ret_row])
    assert ret_row["retrieved_at_real"] == value

    rsv_row = make_row(
        "raw_source_versions",
        raw_source_id="rawsource_z",
        source_id="vnexpress_sohoa",
        url="https://vnexpress.net/z.html",
        content_hash_sha256="a" * 64,
        retrieved_at_real=value,
        published_at_declared=None,
        updated_at_declared=None,
        archive_or_revision_datetime=value,
        source_version_relation="unknown",
        raw_blob_path="data/raw/stage_4_4/blobs/sha256/aa/" + "a" * 64 + ".bin",
    )
    validate_raw_source_version_rows([rsv_row])
    assert rsv_row["retrieved_at_real"] == value

    recovered = _recovery_row(
        "a" * 64,
        {
            "event_id": "evt-z",
            "status": "SUCCESS",
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/z.html",
            "retrieved_at_real": value,
        },
        "logs/acquisition.jsonl",
        "line:1",
        "b" * 64,
        set(),
        False,
    )
    assert recovered["retrieved_at_real"] == value
    assert recovered["strict_source_input_eligible"] is True
    validate_retrieval_rows([recovered])


@pytest.mark.parametrize(
    "bad_value",
    [
        "2025-01-01T12:00:00+00:00Z",
        "2025-01-01T12:00:00zZ",
        "2025-01-01T12:00:00ZZ",
        "2025-01-01T12:00:00xZ",
        "2025-01-01T12:00:00 Z",
        "2025-01-01T12:00:00x+00:00",
        "2025-01-01T12:00:00 +00:00",
        "2025-01-01T12:00:00+00:60",
        "2025-01-01T12:00:00+24:00",
        "2025-01-01T12:00:00+25:00",
        "2025-01-01T12:00:00+00:00:00",
        "2025-01-01T12:00:00+00",
        "2025-01-01T12:00:00+00Z",
        "2025-01-01T12:00:00,5Z",
        "2025-01-01T12:00:00.1234567Z",
        "2025-01-01T12:00:00Z\n",
        "2025-01-01 12:00:00Z",
        "2025-01-01T12:00Z",
        "٢٠٢٥-01-01T12:00:00Z",
    ],
)
def test_malformed_z_suffix_rejected_fail_closed(bad_value):
    with pytest.raises(ContractError, match="timezone-aware ISO"):
        validate_retrieval_rows([retrieval(bad_value)])
    with pytest.raises(ContractError):
        _parse_aware_utc(bad_value)
    recovered = _recovery_row(
        "a" * 64,
        {
            "event_id": "evt-bad-z",
            "status": "SUCCESS",
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/bad.html",
            "retrieved_at_real": bad_value,
        },
        "logs/acquisition.jsonl",
        "line:1",
        "b" * 64,
        set(),
        False,
    )
    assert recovered["strict_source_input_eligible"] is False
    assert recovered["provenance_status"] == "INVALID_ACQUISITION_TIME_FORMAT"

    with pytest.raises(ContractError, match="timezone-aware ISO"):
        validate_retrieval_rows([retrieval("2025-01-01T12:00:00Z", archive_datetime=bad_value)])


@pytest.mark.parametrize("bad_value", [" 2025-01-01T12:00:00Z", "2025-01-01T12:00:00Z ", "2025-01-01T12:00:00+00:00 "])
def test_padded_z_suffix_rejected_by_strict_contract(bad_value):
    with pytest.raises(ContractError, match="timezone-aware ISO"):
        validate_retrieval_rows([retrieval(bad_value)])
    with pytest.raises(ContractError):
        _parse_aware_utc(bad_value)
    recovered = _recovery_row(
        "a" * 64,
        {
            "event_id": "evt-pad-z",
            "status": "SUCCESS",
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/pad.html",
            "retrieved_at_real": bad_value,
        },
        "logs/acquisition.jsonl",
        "line:1",
        "b" * 64,
        set(),
        False,
    )
    assert recovered["strict_source_input_eligible"] is False
    assert recovered["provenance_status"] == "INVALID_ACQUISITION_TIME_FORMAT"


@pytest.mark.parametrize(
    ("value", "expected_utc"),
    [
        ("2025-01-01T12:00:00Z", "2025-01-01T12:00:00+00:00"),
        ("2025-01-01T12:00:00z", "2025-01-01T12:00:00+00:00"),
        ("2025-01-01t12:00:00z", "2025-01-01T12:00:00+00:00"),
        ("2025-01-01T12:00:00-00:00", "2025-01-01T12:00:00+00:00"),
        ("2025-01-01T12:00:00.5Z", "2025-01-01T12:00:00.500000+00:00"),
        ("2025-01-01T12:00:00.123456Z", "2025-01-01T12:00:00.123456+00:00"),
        ("2025-01-01T19:00:00.123+07:00", "2025-01-01T12:00:00.123000+00:00"),
        ("2025-01-01T07:00:00-05:00", "2025-01-01T12:00:00+00:00"),
        ("2024-02-29T23:59:59+00:00", "2024-02-29T23:59:59+00:00"),
    ],
)
def test_valid_iso_precision_and_utc_instant_preserved(value, expected_utc):
    assert _parse_aware_utc(value).isoformat() == expected_utc
    row = retrieval(value)
    validate_retrieval_rows([row])
    assert row["retrieved_at_real"] == value
    recovered = _recovery_row(
        "a" * 64,
        {
            "event_id": "evt-ok",
            "status": "SUCCESS",
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/ok.html",
            "retrieved_at_real": value,
        },
        "logs/acquisition.jsonl",
        "line:1",
        "b" * 64,
        set(),
        False,
    )
    assert recovered["retrieved_at_real"] == value
    assert recovered["strict_source_input_eligible"] is True
    assert recovered["provenance_status"] == VERIFIED
    validate_retrieval_rows([recovered])
