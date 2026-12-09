"""Independent artifact checks after read-only historical reconciliation; no production writes."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tarfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    archive, output_dir = map(Path, sys.argv[1:3])
    original = Path("docs/audit/m1_pi_proposals_20261127/s44_004_reconciliation.json").read_bytes()
    rebuilt = (output_dir / "reconciliation/s44_004_reconciliation.json").read_bytes()
    assert original == rebuilt
    report = json.loads(rebuilt)
    archive_bytes = archive.read_bytes()
    assert digest(archive_bytes) == report["archive_sha256"]
    files = {}
    with pa.CompressedInputStream(pa.BufferReader(archive_bytes), "zstd") as stream, tarfile.open(fileobj=stream, mode="r|") as tar:
        for member in tar:
            if member.name in report["inputs"]:
                assert member.name not in files
                files[member.name] = tar.extractfile(member).read()
    assert set(files) == set(report["inputs"])
    assert all(digest(data) == report["inputs"][path] for path, data in files.items())
    targets = {r["acquisition_target_id"] for r in pq.read_table(io.BytesIO(files["data/stage_4_4_runs/stage4_4_plan_v1/acquisition_plan.parquet"])).to_pylist()}
    outcomes = defaultdict(list)
    locators = set()
    event_ids = set()
    for path, data in files.items():
        if not path.endswith("/raw_acquisition_log.jsonl"):
            continue
        records = [(i, json.loads(line)) for i, line in enumerate(data.splitlines(), 1) if line.strip()]
        assert records[0][1]["event_type"] == "stage_4_4_pilot_started"
        assert records[-1][1]["event_type"] == "stage_4_4_pilot_completed"
        events = [(i, r) for i, r in records if r["event_type"] == "raw_acquisition"]
        run = path.split("/")[2]
        plan = pq.read_table(io.BytesIO(files[report["per_run"][run]["plan_path"]])).to_pylist()
        assert {r["acquisition_target_id"] for r in plan} == {r["acquisition_target_id"] for _, r in events}
        assert len(plan) == len(events) == records[0][1]["target_count"] == records[-1][1]["event_count"]
        assert len(records) == len(events) + 2
        for line, row in events:
            assert row["acquisition_event_id"] not in event_ids
            event_ids.add(row["acquisition_event_id"])
            outcomes[row["acquisition_target_id"]].append(row)
            locators.add((path, f"line:{line}"))
    assert targets == set(outcomes) and len(targets) == 5270
    assert len(event_ids) == 5271
    reclassified = {r["acquisition_event_id"] for r in pq.read_table(io.BytesIO(files["data/stage_4_4_runs/stage4_4_final_canonical_v2/reclassification_decisions.parquet"])).to_pylist()}
    final = [max(rows, key=lambda r: datetime.fromisoformat(r["retrieved_at_real"]).astimezone(timezone.utc)) for rows in outcomes.values()]
    counts = Counter("SUCCESS" if r["provenance_status"] == "complete" and r["acquisition_event_id"] not in reclassified else "FAILURE" for r in final)
    assert counts == {"SUCCESS": 5210, "FAILURE": 60}
    repeated = {target: rows for target, rows in outcomes.items() if len(rows) > 1}
    assert len(repeated) == 1 and len(next(iter(repeated.values()))) == 2
    retrievals_bytes = Path("data/evolving_kg_downstream_v3_1/tables/retrievals.parquet").read_bytes()
    assert digest(retrievals_bytes) == report["retrievals_parquet_sha256"]
    strict = [r for r in pq.read_table(io.BytesIO(retrievals_bytes)).to_pylist() if r["strict_source_input_eligible"] is True]
    assert len(strict) == len(locators) == 5271
    assert {(r["evidence_path"], r["evidence_locator"]) for r in strict} == locators
    assert digest(archive.read_bytes()) == report["archive_sha256"]
    result = {"check_id": "S44-004", "status": "HISTORICAL_TARGET_LEVEL", "verification_tier": "VERIFIED",
              "verified_at_real": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "archive_sha256": report["archive_sha256"], "retrievals_sha256": report["retrievals_parquet_sha256"],
              "reconciliation_sha256": digest(rebuilt), "locked_reference_byte_equal": True,
              "input_members_verified": len(files), "logs_verified": report["logs"], "targets": len(targets),
              "outcome_lines": len(event_ids), "final_target_outcomes": dict(counts),
              "repeated_targets": {t: len(rows) for t, rows in repeated.items()},
              "limitations": ["No per-try outcomes for 14 retry events", "Cannot exclude unlogged abandoned runs", "Seven HTTP-200 failures lack error detail"],
              "production_gates": "BLOCKED; not attempt-level WAL PASS"}
    with (output_dir / "independent_verification.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
