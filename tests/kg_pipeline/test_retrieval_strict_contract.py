"""M1-RETRIEVAL-01 (F7, F6): row rules for strict and partial retrieval and source-version rows."""

from __future__ import annotations

import pytest

from kg_pipeline.contracts import ContractError, make_row, table_from_rows

VERIFIED = "VERIFIED_ACQUISITION_EVIDENCE"
PARTIAL = "HASH_MATCHED_EVIDENCE_METADATA_PARTIAL"
EVENT_TIME = "2026-09-07T06:00:00+00:00"


def _strict(**overrides):
    values = {
        "retrieval_id": "retrieval_strict",
        "raw_blob_sha256": "a" * 64,
        "source_id": "vnexpress_sohoa",
        "requested_url": "https://vnexpress.net/a.html",
        "final_url": "https://vnexpress.net/a.html",
        "retrieved_at_real": EVENT_TIME,
        "archive_datetime": None,
        "recorded_event_at": EVENT_TIME,
        "recorded_event_time_field": "retrieved_at_real",
        "provenance_status": VERIFIED,
        "strict_source_input_eligible": True,
        "evidence_path": "logs/acquisition.jsonl",
        "evidence_locator": "line:1",
        "evidence_file_sha256": "b" * 64,
        "evidence_record_sha256": "c" * 64,
    }
    values.update(overrides)
    return make_row("retrievals", **values)


def _partial(**overrides):
    values = {
        "retrieval_id": "retrieval_partial",
        "raw_blob_sha256": "d" * 64,
        "source_id": None,
        "requested_url": None,
        "final_url": None,
        "retrieved_at_real": None,
        "archive_datetime": None,
        "recorded_event_at": None,
        "recorded_event_time_field": None,
        "provenance_status": PARTIAL,
        "strict_source_input_eligible": False,
        "evidence_path": None,
        "evidence_locator": None,
        "evidence_file_sha256": None,
        "evidence_record_sha256": None,
    }
    values.update(overrides)
    return make_row("retrievals", **values)


def _version(retrieval, **overrides):
    values = {
        "source_version_id": f"sv_{retrieval['retrieval_id']}",
        "raw_blob_sha256": retrieval["raw_blob_sha256"],
        "retrieval_id": retrieval["retrieval_id"],
        "source_id": retrieval["source_id"],
        "canonical_or_final_url": retrieval["final_url"] or retrieval["requested_url"],
        "retrieved_at_real": retrieval["retrieved_at_real"],
        "archive_datetime": retrieval["archive_datetime"],
        "source_version_status": retrieval["provenance_status"],
        "strict_source_input_eligible": retrieval["strict_source_input_eligible"],
        "evidence_path": retrieval["evidence_path"],
        "evidence_locator": retrieval["evidence_locator"],
    }
    values.update(overrides)
    return make_row("source_versions", **values)


def test_valid_strict_retrieval_is_kept():
    row = _strict()
    assert table_from_rows("retrievals", [row]).to_pylist() == [row]


@pytest.mark.parametrize("field", ["evidence_path", "evidence_locator", "evidence_file_sha256", "evidence_record_sha256"])
def test_strict_retrieval_without_an_evidence_reference_is_refused(field):
    with pytest.raises(ContractError, match=field):
        table_from_rows("retrievals", [_strict(**{field: None})])


@pytest.mark.parametrize("status", [None, "", "STRICT", PARTIAL])
def test_strict_retrieval_needs_the_verified_provenance_status(status):
    with pytest.raises(ContractError, match="provenance_status"):
        table_from_rows("retrievals", [_strict(provenance_status=status)])


@pytest.mark.parametrize(
    "path", ["/abs/acquisition.jsonl", "../outside.jsonl", "logs/../x.jsonl", "logs\\acquisition.jsonl", "C:/x.jsonl"]
)
def test_strict_retrieval_evidence_path_must_be_a_safe_relative_path(path):
    with pytest.raises(ContractError, match="evidence_path"):
        table_from_rows("retrievals", [_strict(evidence_path=path)])


@pytest.mark.parametrize("locator", ["row 3", "line:0", "line:x", "entries[0]", ""])
def test_strict_retrieval_locator_must_be_a_line_or_json_pointer(locator):
    with pytest.raises(ContractError, match="evidence_locator"):
        table_from_rows("retrievals", [_strict(evidence_locator=locator)])


@pytest.mark.parametrize("field", ["discovered_at_real", "ingested_at_real", "event_at_real"])
def test_strict_retrieval_event_time_must_come_from_retrieved_at_real(field):
    with pytest.raises(ContractError, match="recorded_event_time_field"):
        table_from_rows("retrievals", [_strict(recorded_event_time_field=field)])


def test_strict_retrieval_recorded_event_must_repeat_retrieved_at_real():
    with pytest.raises(ContractError, match="recorded_event_at"):
        table_from_rows("retrievals", [_strict(recorded_event_at="2026-09-07T07:00:00+00:00")])


def test_non_strict_row_keeps_discovery_time_as_metadata():
    row = _partial(recorded_event_time_field="discovered_at_real", recorded_event_at="2026-09-06T14:24:36+00:00")
    assert table_from_rows("retrievals", [row]).to_pylist() == [row]


def test_non_strict_row_keeps_missing_evidence_pointers():
    row = _partial(provenance_status="PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN")
    assert table_from_rows("retrievals", [row]).to_pylist() == [row]


def test_non_strict_row_must_keep_its_provenance_reason():
    with pytest.raises(ContractError, match="provenance_status"):
        table_from_rows("retrievals", [_partial(provenance_status=None)])


def test_non_strict_row_cannot_carry_the_verified_status():
    with pytest.raises(ContractError, match="provenance_status"):
        table_from_rows("retrievals", [_partial(provenance_status=VERIFIED)])


def test_valid_strict_source_version_is_kept():
    version = _version(_strict())
    assert table_from_rows("source_versions", [version]).to_pylist() == [version]


def test_strict_source_version_needs_the_verified_status():
    with pytest.raises(ContractError, match="source_version_status"):
        table_from_rows("source_versions", [_version(_strict(), source_version_status="STRICT")])


def test_strict_source_version_without_evidence_path_is_refused():
    with pytest.raises(ContractError, match="evidence_path"):
        table_from_rows("source_versions", [_version(_strict(), evidence_path=None)])


def test_non_strict_source_version_cannot_carry_the_verified_status():
    with pytest.raises(ContractError, match="source_version_status"):
        table_from_rows("source_versions", [_version(_partial(), source_version_status=VERIFIED)])


def test_partial_source_version_may_omit_evidence_pointers():
    version = _version(_partial(), strict_source_input_eligible=False)
    assert table_from_rows("source_versions", [version]).to_pylist() == [version]
