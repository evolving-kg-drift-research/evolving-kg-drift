from __future__ import annotations

import json
from pathlib import Path

import pyarrow.parquet as pq
import yaml

from kg_pipeline.gates import validate_stage_4_4_gate
from kg_pipeline.hashing import repo_relative, sha256_json
from kg_pipeline.inventory import run_inventory
from kg_pipeline.run import get_run_dir, init_run
from kg_pipeline.storage import write_parquet_immutable

RUN_ID = "raw_hash_manifest_run"


def _s44(report: dict, check_id: str) -> dict:
    return next(c for c in report["checks"] if c["check_id"] == check_id)


def _rewrite_manifest(path: Path, **changes: object) -> None:
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload.update(changes)
    payload.pop("semantic_sha256")
    payload["semantic_sha256"] = sha256_json(payload)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _fixture(tmp_path: Path, blob_writer) -> tuple[Path, Path]:
    """One strict blob with acquisition evidence and one real blob without provenance."""
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "sources.yaml").write_text(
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
            }
        ),
        encoding="utf-8",
    )
    strict_path, strict_hash = blob_writer(tmp_path, "Strict blob with hash-linked acquisition evidence.")
    orphan_path, _ = blob_writer(tmp_path, "Real blob that has no acquisition provenance at all.")
    log_path = tmp_path / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True)
    log_path.write_text(
        json.dumps(
            {
                "event_id": "strict-fetch-1",
                "status": "SUCCESS",
                "payload_sha256": strict_hash,
                "source_id": "vnexpress_sohoa",
                "final_url": "https://vnexpress.net/strict.html",
                "retrieved_at_real": "2026-09-07T04:06:59+00:00",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    init_run(tmp_path, RUN_ID, mode="inventory")
    return strict_path, orphan_path


def test_raw_hash_manifest_covers_unprovenanced_blob_and_detects_coverage_and_content_faults(tmp_path, blob_writer):
    strict_path, orphan_path = _fixture(tmp_path, blob_writer)
    orphan_rel = repo_relative(orphan_path, tmp_path)
    first = run_inventory(tmp_path, RUN_ID, verify_inputs=False)
    run_dir = get_run_dir(tmp_path, RUN_ID)
    manifest_path = run_dir / "reports" / "raw_hash_manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)

    # Clean run: both blobs are hash-verified although only one has a raw_source_versions row.
    assert first["raw_hash_manifest_write_status"] == "CREATED"
    assert manifest["raw_blob_entry_count"] == 2
    assert manifest["detail_table"]["path"] == "tables/raw_hash_audit.parquet"
    rsv_rows = pq.read_table(run_dir / "tables" / "raw_source_versions.parquet").to_pylist()
    assert [row["raw_blob_path"] for row in rsv_rows] == [repo_relative(strict_path, tmp_path)]
    inventory = {r["relative_path"]: r for r in pq.read_table(run_dir / "tables" / "raw_inventory.parquet").to_pylist()}
    assert inventory[orphan_rel]["strict_input_eligible"] is False  # hash result does not grant strictness
    clean = validate_stage_4_4_gate(tmp_path, RUN_ID)
    assert _s44(clean, "S44-002")["status"] == "PASS"
    assert _s44(clean, "S44-006")["status"] == "PASS", _s44(clean, "S44-006")["detail"]
    assert "2 raw blob" in _s44(clean, "S44-006")["detail"]
    stage = yaml.safe_load((run_dir / "reports" / "inventory_manifest.yaml").read_text(encoding="utf-8"))
    assert "reports/raw_hash_manifest.json" in [ref["path"] for ref in stage["output_manifests"]]

    # Rerun of the same run reuses the immutable artifact byte-for-byte.
    second = run_inventory(tmp_path, RUN_ID, verify_inputs=False)
    assert second["raw_hash_manifest_write_status"] == "REUSED"
    assert manifest_path.read_bytes() == manifest_bytes

    # Coverage fault: drop the unprovenanced blob from the detail table and re-seal manifest references.
    detail_path = run_dir / "tables" / "raw_hash_audit.parquet"
    sidecar_path = detail_path.with_suffix(".parquet.manifest.json")
    detail_bytes, sidecar_bytes = detail_path.read_bytes(), sidecar_path.read_bytes()
    kept = [r for r in pq.read_table(detail_path).to_pylist() if r["relative_path"] != orphan_rel]
    detail_path.unlink()
    sidecar_path.unlink()
    resealed = write_parquet_immutable(detail_path, "raw_hash_audit", kept)
    _rewrite_manifest(
        manifest_path,
        raw_blob_entry_count=1,
        detail_table={
            **manifest["detail_table"],
            "row_count": resealed["row_count"],
            "semantic_sha256": resealed["semantic_sha256"],
            "physical_sha256": resealed["physical_sha256_computed_at_real"],
        },
    )
    coverage = _s44(validate_stage_4_4_gate(tmp_path, RUN_ID), "S44-006")
    assert coverage["status"] == "FAIL"
    assert f"missing from manifest: {orphan_rel}" in coverage["detail"]
    assert "hash mismatch" not in coverage["detail"]
    detail_path.unlink()
    sidecar_path.unlink()
    detail_path.write_bytes(detail_bytes)
    sidecar_path.write_bytes(sidecar_bytes)
    manifest_path.write_bytes(manifest_bytes)

    # Content fault: one flipped byte, same size, on the blob that S44-002 never opens.
    original = orphan_path.read_bytes()
    orphan_path.write_bytes(original[:-1] + bytes([original[-1] ^ 0x01]))
    content = validate_stage_4_4_gate(tmp_path, RUN_ID)
    assert _s44(content, "S44-002")["status"] == "PASS"
    assert _s44(content, "S44-006")["status"] == "FAIL"
    assert f"{orphan_rel}: recomputed sha256" in _s44(content, "S44-006")["detail"]
    orphan_path.write_bytes(original)

    # Wrong detail-table reference.
    _rewrite_manifest(manifest_path, detail_table={**manifest["detail_table"], "physical_sha256": "0" * 64})
    wrong_ref = _s44(validate_stage_4_4_gate(tmp_path, RUN_ID), "S44-006")
    assert wrong_ref["status"] == "FAIL"
    assert "detail table physical_sha256 mismatch" in wrong_ref["detail"]
    # Edited manifest without resealing its own semantic hash.
    manifest_path.write_text(json.dumps({**manifest, "raw_blob_entry_count": 3}), encoding="utf-8")
    assert "manifest semantic hash mismatch" in _s44(validate_stage_4_4_gate(tmp_path, RUN_ID), "S44-006")["detail"]
    manifest_path.write_bytes(manifest_bytes)
    assert _s44(validate_stage_4_4_gate(tmp_path, RUN_ID), "S44-006")["status"] == "PASS"

    # Missing manifest on a run whose inventory stage declares it: blocks acceptance.
    manifest_path.unlink()
    missing = validate_stage_4_4_gate(tmp_path, RUN_ID)
    assert _s44(missing, "S44-006")["status"] == "FAIL"
    assert missing["status"] == "FAIL"


def test_historical_run_without_raw_hash_manifest_reports_missing_evidence(tmp_path, blob_writer):
    _fixture(tmp_path, blob_writer)
    run_inventory(tmp_path, RUN_ID, verify_inputs=False)
    run_dir = get_run_dir(tmp_path, RUN_ID)
    # Simulate a run produced before raw_hash_manifest.json existed.
    (run_dir / "reports" / "raw_hash_manifest.json").unlink()
    stage_path = run_dir / "reports" / "inventory_manifest.yaml"
    stage = yaml.safe_load(stage_path.read_text(encoding="utf-8"))
    stage["output_manifests"] = []
    stage_path.write_text(yaml.safe_dump(stage), encoding="utf-8")
    before = {p: p.read_bytes() for p in run_dir.rglob("*") if p.is_file()}

    report = validate_stage_4_4_gate(tmp_path, RUN_ID)
    check = _s44(report, "S44-006")
    assert check["status"] == "MISSING_EVIDENCE"
    assert "historical run" in check["detail"]
    assert report["status"] != "PASS"
    assert {p: p.read_bytes() for p in run_dir.rglob("*") if p.is_file()} == before
