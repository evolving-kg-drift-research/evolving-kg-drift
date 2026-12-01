from __future__ import annotations

import json
from pathlib import Path

import yaml

from kg_pipeline.acquisition import (
    AcquisitionTarget,
    TransportResult,
    acquire_raw_targets,
    load_attempt_wal,
    record_zero_attempt_scope,
)
from kg_pipeline.gates import validate_stage_4_4_gate
from kg_pipeline.inventory import run_inventory
from kg_pipeline.run import get_run_dir, init_run


def _write_sources(repo_root: Path) -> None:
    cfg = repo_root / "config" / "sources.yaml"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(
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


def test_s44_004_rejects_empty_attempt_log_without_zero_scope(tmp_path: Path):
    init_run(tmp_path, "empty_attempts_run", mode="inventory")
    run_dir = get_run_dir(tmp_path, "empty_attempts_run")
    attempts_path = run_dir / "reports" / "acquisition_attempts.jsonl"
    attempts_path.parent.mkdir(parents=True, exist_ok=True)
    attempts_path.write_text("", encoding="utf-8")

    report = validate_stage_4_4_gate(tmp_path, "empty_attempts_run")
    s44_004 = next(check for check in report["checks"] if check["check_id"] == "S44-004")
    assert s44_004["status"] == "FAIL"
    assert "empty acquisition attempt log" in s44_004["detail"]


def test_s44_004_detects_missing_failure_outcome_for_started_attempt(tmp_path: Path):
    _write_sources(tmp_path)
    init_run(tmp_path, "dropped_failure_run", mode="inventory")
    run_dir = get_run_dir(tmp_path, "dropped_failure_run")
    targets = [
        AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/ok.html"),
        AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/fail.html"),
    ]

    def transport(target: AcquisitionTarget) -> TransportResult:
        if target.requested_url.endswith("ok.html"):
            return TransportResult(
                ok=True,
                final_url="https://vnexpress.net/ok.html",
                payload=b"<html><body><article>Success body</article></body></html>",
                retrieved_at_real="2026-09-07T04:00:00+00:00",
                http_status=200,
            )
        return TransportResult(ok=False, http_status=503, failure_reason="HTTP_503_SERVICE_UNAVAILABLE")

    res = acquire_raw_targets(tmp_path, "dropped_failure_run", targets, transport)
    run_inventory(tmp_path, "dropped_failure_run", verify_inputs=False)

    # Deliberately drop the failure outcome from WAL while keeping the valid success line intact.
    wal_path = run_dir / "logs" / "acquisition_attempts_wal.jsonl"
    failed_aid = res["failed_now"][0]
    filtered = [
        line
        for line in wal_path.read_text(encoding="utf-8").splitlines()
        if not (
            json.loads(line).get("event_type") == "ATTEMPT_OUTCOME"
            and json.loads(line).get("attempt_id") == failed_aid
        )
    ]
    wal_path.write_text("\n".join(filtered) + "\n", encoding="utf-8")

    report = validate_stage_4_4_gate(tmp_path, "dropped_failure_run")
    s44_004 = next(check for check in report["checks"] if check["check_id"] == "S44-004")
    assert s44_004["status"] == "FAIL"
    assert report["attempt_reconciliation"]["started_without_outcome"] == [failed_aid]


def test_acquire_success_and_failure_counts_reconcile_and_validate_deterministically(tmp_path: Path):
    _write_sources(tmp_path)
    init_run(tmp_path, "acq_ok_fail_run", mode="inventory")
    targets = [
        AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/a.html"),
        AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/404.html"),
    ]

    def transport(target: AcquisitionTarget) -> TransportResult:
        if target.requested_url.endswith("a.html"):
            return TransportResult(
                ok=True,
                final_url="https://web.archive.org/web/20260130185302id_/https://vnexpress.net/a.html",
                payload=b"<html><body><article>Full article payload</article></body></html>",
                retrieved_at_real="2026-09-07T04:06:59+00:00",
                archive_datetime="2026-01-30T18:53:02+00:00",
                http_status=200,
            )
        return TransportResult(ok=False, http_status=404, failure_reason="HTTP_404_NOT_FOUND")

    acq = acquire_raw_targets(tmp_path, "acq_ok_fail_run", targets, transport)
    assert len(acq["succeeded_now"]) == 1
    assert len(acq["failed_now"]) == 1

    # No blob written for failed target; 1 CAS blob written for succeeded target.
    blobs = list((tmp_path / "data" / "raw" / "stage_4_4" / "blobs" / "sha256").rglob("*.bin"))
    assert len(blobs) == 1

    run_inventory(tmp_path, "acq_ok_fail_run", verify_inputs=False)
    r1 = validate_stage_4_4_gate(tmp_path, "acq_ok_fail_run")
    r2 = validate_stage_4_4_gate(tmp_path, "acq_ok_fail_run")
    assert r1 == r2
    s44_004 = next(c for c in r1["checks"] if c["check_id"] == "S44-004")
    assert s44_004["status"] == "PASS"
    assert r1["attempt_reconciliation"]["started_count"] == 2
    assert r1["attempt_reconciliation"]["succeeded_count"] == 1
    assert r1["attempt_reconciliation"]["failed_count"] == 1
    assert r1["status"] == "PASS"  # fixture-level only; one state per locator -> valid empty revision edge table


def test_acquire_crash_leaves_open_attempt_and_resume_retry_preserves_history(tmp_path: Path):
    _write_sources(tmp_path)
    init_run(tmp_path, "crash_resume_run", mode="inventory")
    targets = [
        AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/first.html"),
        AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/flaky.html"),
    ]
    calls: list[str] = []

    def crashing_transport(target: AcquisitionTarget) -> TransportResult:
        calls.append(target.requested_url)
        if target.requested_url.endswith("first.html"):
            return TransportResult(
                ok=True,
                final_url="https://vnexpress.net/first.html",
                payload=b"<html><body><article>First ok</article></body></html>",
                retrieved_at_real="2026-09-07T04:00:00+00:00",
                http_status=200,
            )
        raise RuntimeError("Simulated worker crash during socket read")

    try:
        acquire_raw_targets(tmp_path, "crash_resume_run", targets, crashing_transport)
    except RuntimeError:
        pass

    run_dir = get_run_dir(tmp_path, "crash_resume_run")
    wal_after_crash = load_attempt_wal(run_dir / "logs" / "acquisition_attempts_wal.jsonl")
    assert len([e for e in wal_after_crash if e["event_type"] == "ATTEMPT_STARTED"]) == 2
    assert len([e for e in wal_after_crash if e["event_type"] == "ATTEMPT_OUTCOME"]) == 1

    # Before resume recovery, validator rejects the open started attempt.
    mid_report = validate_stage_4_4_gate(tmp_path, "crash_resume_run")
    assert next(c for c in mid_report["checks"] if c["check_id"] == "S44-004")["status"] == "FAIL"
    assert len(mid_report["attempt_reconciliation"]["started_without_outcome"]) == 1
    interrupted_aid = mid_report["attempt_reconciliation"]["started_without_outcome"][0]

    def recovered_transport(target: AcquisitionTarget) -> TransportResult:
        calls.append(target.requested_url)
        return TransportResult(
            ok=True,
            final_url="https://vnexpress.net/flaky.html",
            payload=b"<html><body><article>Recovered on attempt 2</article></body></html>",
            retrieved_at_real="2026-09-07T04:05:00+00:00",
            http_status=200,
        )

    resumed = acquire_raw_targets(
        tmp_path,
        "crash_resume_run",
        targets,
        recovered_transport,
        retry_failed=True,
        close_interrupted=True,
    )
    assert resumed["closed_interrupted"] == [interrupted_aid]
    assert resumed["skipped_existing"] == ["https://vnexpress.net/first.html"]
    assert len(resumed["succeeded_now"]) == 1
    retry_aid = resumed["succeeded_now"][0]
    assert retry_aid != interrupted_aid
    assert calls.count("https://vnexpress.net/first.html") == 1

    wal_after_resume = load_attempt_wal(run_dir / "logs" / "acquisition_attempts_wal.jsonl")
    assert len([e for e in wal_after_resume if e["event_type"] == "ATTEMPT_STARTED"]) == 3
    assert len([e for e in wal_after_resume if e["event_type"] == "ATTEMPT_OUTCOME"]) == 3

    run_inventory(tmp_path, "crash_resume_run", verify_inputs=False)
    final_report = validate_stage_4_4_gate(tmp_path, "crash_resume_run")
    assert next(c for c in final_report["checks"] if c["check_id"] == "S44-004")["status"] == "PASS"
    assert final_report["attempt_reconciliation"]["started_count"] == 3
    assert final_report["attempt_reconciliation"]["succeeded_count"] == 2
    assert final_report["attempt_reconciliation"]["failed_count"] == 1


def test_s44_004_catches_orphan_conflicting_and_mismatched_outcomes(tmp_path: Path):
    _write_sources(tmp_path)
    init_run(tmp_path, "bad_wal_run", mode="inventory")
    run_dir = get_run_dir(tmp_path, "bad_wal_run")
    wal_path = run_dir / "logs" / "acquisition_attempts_wal.jsonl"
    wal_path.parent.mkdir(parents=True, exist_ok=True)
    wal_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "event_type": "ATTEMPT_STARTED",
                        "attempt_id": "a_conflict",
                        "source_id": "vnexpress_sohoa",
                        "requested_url": "https://vnexpress.net/c.html",
                        "attempt_index": 1,
                    }
                ),
                json.dumps(
                    {
                        "event_type": "ATTEMPT_OUTCOME",
                        "attempt_id": "a_conflict",
                        "status": "FAILURE",
                        "failure_reason": "TIMEOUT",
                    }
                ),
                json.dumps(
                    {
                        "event_type": "ATTEMPT_OUTCOME",
                        "attempt_id": "a_conflict",
                        "status": "FAILURE",
                        "failure_reason": "HTTP_500",
                    }
                ),
                json.dumps(
                    {
                        "event_type": "ATTEMPT_OUTCOME",
                        "attempt_id": "orphan_1",
                        "status": "FAILURE",
                        "failure_reason": "ORPHAN",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    report = validate_stage_4_4_gate(tmp_path, "bad_wal_run")
    s44_004 = next(c for c in report["checks"] if c["check_id"] == "S44-004")
    assert s44_004["status"] == "FAIL"
    assert report["attempt_reconciliation"]["outcome_without_start"] == ["orphan_1"]
    assert report["attempt_reconciliation"]["conflicting_outcomes"] == ["a_conflict"]


def test_s44_004_zero_attempt_scope_passes_while_historical_without_wal_keeps_gap(tmp_path: Path):
    init_run(tmp_path, "zero_scope_run", mode="inventory")
    record_zero_attempt_scope(tmp_path, "zero_scope_run", "Fixture intentionally has zero acquisition targets.")
    zero_report = validate_stage_4_4_gate(tmp_path, "zero_scope_run")
    assert next(c for c in zero_report["checks"] if c["check_id"] == "S44-004")["status"] == "PASS"

    init_run(tmp_path, "hist_no_wal_run", mode="inventory")
    hist_report = validate_stage_4_4_gate(tmp_path, "hist_no_wal_run")
    assert next(c for c in hist_report["checks"] if c["check_id"] == "S44-004")["status"] == "GAP_NO_PRODUCER"
    assert hist_report["status"] == "BLOCKED"


def test_s44_004_rejects_success_without_matching_retrieval(tmp_path: Path):
    _write_sources(tmp_path)
    init_run(tmp_path, "unlinked_success_run", mode="inventory")

    def transport(target: AcquisitionTarget) -> TransportResult:
        return TransportResult(
            ok=True,
            final_url=target.requested_url,
            payload=b"<html><body><article>Standalone</article></body></html>",
            retrieved_at_real="2026-09-07T04:00:00+00:00",
            http_status=200,
        )

    acquire_raw_targets(
        tmp_path,
        "unlinked_success_run",
        [AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/unindexed.html")],
        transport,
    )
    # Intentionally skip run_inventory so retrievals.parquet is absent.
    report = validate_stage_4_4_gate(tmp_path, "unlinked_success_run")
    s44_004 = next(c for c in report["checks"] if c["check_id"] == "S44-004")
    assert s44_004["status"] == "FAIL"
    assert "no matching strict retrieval" in s44_004["detail"]
