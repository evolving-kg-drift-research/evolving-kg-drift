from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from kg_pipeline.gates import validate_stage_4_4_gate


def _parquet(rows: list[dict]) -> bytes:
    stream = io.BytesIO()
    table = pa.Table.from_pylist(rows) if rows else pa.table({"acquisition_event_id": pa.array([], type=pa.string())})
    pq.write_table(table, stream)
    return stream.getvalue()


@pytest.fixture
def historical(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from kg_pipeline import historical_acquisition as h

    first, retry = list(h.SIDE_PLANS)[:2]
    files = {h.FULL_PLAN: _parquet([{"acquisition_target_id": t} for t in ("a", "b")])}
    retrievals = []
    for run, targets, hour in ((first, ["a", "b"], "01"), (retry, ["b"], "02")):
        files[h.plan_for_run(run)] = _parquet([{"acquisition_target_id": t} for t in targets])
        records = [{"event_type": "stage_4_4_pilot_started", "target_count": len(targets)}]
        for target in targets:
            records.append({"event_type": "raw_acquisition", "acquisition_target_id": target,
                            "acquisition_event_id": run + target, "provenance_status": "complete" if target == "a" else "historical_archive_http_or_content_failure",
                            "http_status": 200 if target == "a" else 504, "error": None if target == "a" else "HTTP 504",
                            "request_attempts": 1, "retrieved_at_real": f"2026-09-07T{hour}:00:00+00:00"})
            retrievals.append({"retrieval_id": run + target, "strict_source_input_eligible": True,
                               "evidence_path": h.ROOT + run + "/raw_acquisition_log.jsonl",
                               "evidence_locator": f"line:{len(records)}", "raw_blob_sha256": "a" * 64})
        records.append({"event_type": "stage_4_4_pilot_completed", "event_count": len(targets)})
        files[h.ROOT + run + "/raw_acquisition_log.jsonl"] = ("\n".join(json.dumps(r) for r in records) + "\n").encode()
    for name in ("raw_acquisition_events.parquet", "acquisition_failures.parquet", "reclassification_decisions.parquet"):
        files[h.CANONICAL_V2 + name] = _parquet([])
    files[h.CANONICAL_V2 + "stage_4_4_audit.json"] = b"{}"
    table_path = tmp_path / "runs/historical/tables/retrievals.parquet"
    table_path.parent.mkdir(parents=True)
    table_path.write_bytes(_parquet(retrievals))
    reference_path = tmp_path / "reference.json"
    archive = tmp_path / "archive.tar.zst"

    def seal():
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as tar:
            for name, content in files.items():
                member = tarfile.TarInfo(name)
                member.size = len(content)
                tar.addfile(member, io.BytesIO(content))
        archive.write_bytes(pa.compress(raw.getvalue(), codec="zstd"))
        reference_path.write_text(json.dumps({"inputs": {p: h.sha(b) for p, b in files.items()}}), encoding="utf-8")
        monkeypatch.setattr(h, "ARCHIVE_SHA256", h.sha(archive.read_bytes()))
        monkeypatch.setattr(h, "RETRIEVALS_SHA256", h.sha(table_path.read_bytes()))
        monkeypatch.setattr(h, "REFERENCE_SHA256", h.sha(reference_path.read_bytes()))

    seal()
    return h, files, table_path, reference_path, archive, seal


def test_historical_preserves_repeated_rows_and_final_outcomes(historical):
    h, _, table, reference, archive, _ = historical
    report = h.reconcile_historical_acquisition(archive, table, reference)
    assert report["status"] == "TARGET_LEVEL_RECONCILED"
    assert report["full_plan_targets"] == report["targets_with_outcome"] == 2
    assert report["outcome_lines"] == 3
    assert len(report["targets_with_repeated_outcomes"]["b"]) == 2
    assert report["final_target_outcomes"] == {"SUCCESS": 1, "FAILURE_historical_archive_http_or_content_failure": 1}


def test_final_outcome_follows_acquisition_time_not_run_name(historical):
    h, files, table, reference, archive, seal = historical
    log = h.ROOT + list(h.SIDE_PLANS)[0] + "/raw_acquisition_log.jsonl"
    records = [json.loads(line) for line in files[log].splitlines()]
    records[2].update(provenance_status="complete", http_status=200, error=None,
                      retrieved_at_real="2026-09-07T03:00:00+00:00")
    files[log] = ("\n".join(json.dumps(r) for r in records) + "\n").encode()
    seal()
    report = h.reconcile_historical_acquisition(archive, table, reference)
    assert report["status"] == "TARGET_LEVEL_RECONCILED"
    assert report["final_target_outcomes"] == {"SUCCESS": 2}
    assert report["outcome_lines"] == 3


def test_historical_rejects_duplicate_retrieval_locator(historical):
    h, _, table, reference, archive, seal = historical
    rows = pq.read_table(table).to_pylist()
    rows.append({**rows[0], "retrieval_id": "duplicate_locator"})
    table.write_bytes(_parquet(rows))
    seal()
    report = h.reconcile_historical_acquisition(archive, table, reference)
    assert report["status"] == "FAIL"
    assert "bijection" in "; ".join(report["structural_errors"])


@pytest.mark.parametrize("part", ["archive", "retrievals", "reference", "member"])
def test_historical_rejects_wrong_hash(historical, part):
    h, _, table, reference, archive, _ = historical
    path = {"archive": archive, "retrievals": table, "reference": reference}.get(part)
    if path is not None:
        path.write_bytes(path.read_bytes() + b"tampered")
    else:
        reference.write_text(json.dumps({"inputs": {h.FULL_PLAN: "0" * 64}}), encoding="utf-8")
        h.REFERENCE_SHA256 = h.sha(reference.read_bytes())
    with pytest.raises(ValueError, match="checksum|member"):
        h.reconcile_historical_acquisition(archive, table, reference)


@pytest.mark.parametrize("fault", ["header", "footer", "missing_target", "extra_target", "count", "unknown_outcome"])
def test_historical_rejects_log_or_target_gaps(historical, fault):
    h, files, table, reference, archive, seal = historical
    log = h.ROOT + list(h.SIDE_PLANS)[0] + "/raw_acquisition_log.jsonl"
    records = [json.loads(line) for line in files[log].splitlines()]
    if fault == "header":
        records.pop(0)
    elif fault == "footer":
        records.pop()
    elif fault == "missing_target":
        records[2]["acquisition_target_id"] = "a"
    elif fault == "extra_target":
        records[2]["acquisition_target_id"] = "outside"
    elif fault == "count":
        records[0]["target_count"] += 1
    else:
        records[1]["provenance_status"] = ""
    files[log] = ("\n".join(json.dumps(r) for r in records) + "\n").encode()
    seal()
    assert h.reconcile_historical_acquisition(archive, table, reference)["status"] == "FAIL"


def test_historical_gate_label_and_new_run_cannot_reuse_exception(historical, monkeypatch, tmp_path: Path):
    h, _, table, reference, archive, _ = historical
    monkeypatch.setattr(h, "REFERENCE_RELATIVE", reference.relative_to(tmp_path).as_posix())
    report = validate_stage_4_4_gate(tmp_path, "historical", historical_archive=archive)
    check = next(c for c in report["checks"] if c["check_id"] == "S44-004")
    assert check["status"] == "HISTORICAL_TARGET_LEVEL"
    assert "not attempt-level" in check["detail"]
    assert report["status"] == "BLOCKED"
    assert report["historical_reconciliation"]["outcome_lines"] == 3
    table.write_bytes(_parquet([{"retrieval_id": "new_run"}]))
    report = validate_stage_4_4_gate(tmp_path, "historical", historical_archive=archive)
    assert next(c for c in report["checks"] if c["check_id"] == "S44-004")["status"] == "FAIL"


def test_new_run_target_only_success_without_attempt_id_wal_is_blocked(tmp_path: Path):
    attempts = tmp_path / "runs/new_run/reports/acquisition_attempts.jsonl"
    attempts.parent.mkdir(parents=True)
    attempts.write_text(json.dumps({"target_url": "https://example.test/a", "status": "SUCCESS", "retrieved_at_real": "2026-11-28T00:00:00Z", "content_hash_sha256": "a" * 64}) + "\n", encoding="utf-8")
    report = validate_stage_4_4_gate(tmp_path, "new_run")
    check = next(c for c in report["checks"] if c["check_id"] == "S44-004")
    assert check["status"] == "FAIL"
    assert "attempt_id" in check["detail"]
