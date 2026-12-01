from pathlib import Path

import pytest
import yaml

from kg_pipeline import snapshot_runner
from kg_pipeline.hashing import stable_id


class FakeTable:
    def __init__(self, rows):
        self.rows = rows

    def to_pylist(self):
        return self.rows


def valid_fact_row():
    return {
        "fact_version_id": "fv_1",
        "supporting_claim_ids": ["claim_1"],
        "logical_fact_id": "lf_1",
        "subject_id": "entity_a",
        "relation_id": "REL",
        "object_id": "entity_b",
        "valid_from": "2020-01-01T00:00:00Z",
        "valid_to": None,
        "evidence_observed_at": "2020-02-01T00:00:00Z",
        "ingested_at_real": "2020-02-02T00:00:00Z",
        "accepted_into_kg_at": "2020-02-03T00:00:00Z",
        "supersedes_version_id": None,
        "revision_type": "creation",
        "source_id": "publisher_1",
        "source_url": "https://publisher.test/item",
        "evidence_span_start": 10,
        "evidence_span_end": 20,
        "evidence_text_hash": "sha256:evidence",
        "extractor_version": "extractor-v1",
        "entity_map_version": "entity-map-v1",
        "confidence": 0.9,
        "adjudication_status": "AUTO_ACCEPTED",
    }


def valid_claim_row():
    return {
        "claim_id": "claim_1",
        "body_variant_id": "bv_1",
        "subject_mention": "Alpha",
        "relation_name": "REL",
        "object_mention": "Beta",
        "evidence_span_start": 10,
        "evidence_span_end": 20,
        "evidence_text_hash": "sha256:evidence",
    }


def setup_snapshot_io(monkeypatch, tmp_path: Path, rows, *, mapping_rows=None, claim_rows=None):
    run_dir = tmp_path / "runs" / "run1"
    run_dir.mkdir(parents=True)
    config_path = run_dir / "inputs" / "proposed_config_bundle.yaml"
    config_path.parent.mkdir(parents=True)
    config_path.write_text(yaml.safe_dump({
        "scientific_locked": False,
        "resolved_config": {
            "snapshot_boundaries": {
                "policy_version": "fixture-boundaries-v1",
                "snapshots": [{"id": "S1", "cutoff": "2021-01-01T00:00:00Z"}],
            }
        },
    }), encoding="utf-8")
    paths = {}
    fact_path = run_dir / "tables" / "fact_versions.parquet"
    fact_path.parent.mkdir()
    fact_path.touch()
    provenance_path = run_dir / "tables" / "claim_provenance.parquet"
    provenance_path.touch()
    digest = "a" * 64
    expected_provenance_id = stable_id("claimprovenance", {
        "claim_id": "claim_1",
        "membership_id": "membership_1",
        "source_version_id": "sv_1",
        "retrieval_id": "retrieval_1",
        "raw_blob_sha256": digest,
    })
    provenance_rows = [{
        "provenance_id": expected_provenance_id,
        "claim_id": "claim_1",
        "membership_id": "membership_1",
        "source_version_id": "sv_1",
        "retrieval_id": "retrieval_1",
        "raw_blob_sha256": digest,
        "publisher_source_id": "publisher_1",
        "source_url": "https://publisher.test/item",
    }]
    if claim_rows is None:
        claim_rows = [valid_claim_row()]
    membership_rows = [{
        "membership_id": "membership_1",
        "raw_blob_sha256": digest,
        "body_variant_id": "bv_1",
        "retrieval_ids_json": '["retrieval_1"]',
    }]
    retrieval_rows = [{
        "retrieval_id": "retrieval_1",
        "raw_blob_sha256": digest,
        "source_id": "publisher_1",
        "requested_url": "https://publisher.test/item",
        "final_url": "https://publisher.test/item",
    }]
    source_version_rows = [{
        "source_version_id": "sv_1",
        "retrieval_id": "retrieval_1",
        "raw_blob_sha256": digest,
    }]
    table_rows = {
        "fact_versions": rows,
        "claim_provenance": provenance_rows,
        "extracted_claims": claim_rows,
        "document_memberships": membership_rows,
        "retrievals": retrieval_rows,
        "source_versions": source_version_rows,
        "entity_mapping_versions": mapping_rows if mapping_rows is not None else [{
            "entity_mapping_id": "mapping_1", "mention": "entity_a",
            "canonical_entity_id": "entity_a", "mapping_available_at": "2019-01-01T00:00:00Z",
            "entity_map_version": "mapping-v1", "supersedes_mapping_id": None,
            "mapping_basis": "fixture", "mapping_confidence": 1.0,
        }],
    }
    for name in table_rows:
        path = run_dir / "tables" / f"{name}.parquet"
        path.touch()
        paths[name] = path
    path_to_name = {path: name for name, path in paths.items()}
    monkeypatch.setattr(
        snapshot_runner,
        "resolve_run_table_path",
        lambda repo_root, run_id, name: paths.get(name, run_dir / "tables" / f"{name}.parquet"),
    )
    monkeypatch.setattr(
        snapshot_runner.pq,
        "read_table",
        lambda path: FakeTable(table_rows[path_to_name[path]]),
    )
    writes = []
    monkeypatch.setattr(snapshot_runner, "write_parquet_immutable", lambda *args: writes.append(args))
    monkeypatch.setattr(snapshot_runner, "write_yaml_immutable", lambda *args: writes.append(args))
    monkeypatch.setattr(snapshot_runner, "create_stage_manifest", lambda *args, **kwargs: {})
    monkeypatch.setattr(snapshot_runner, "load_run_manifest", lambda *args, **kwargs: {
        "code_fingerprint_sha256": "f" * 64,
        "config_bundle_semantic_sha256": "e" * 64,
        "config_candidates": [], "config_approval": {"status": "PROPOSED_UNFROZEN"},
        "machine_schema": {},
    })
    from kg_pipeline import gates
    monkeypatch.setattr(gates, "require_gate_a", lambda *args, **kwargs: {"gate": "A"})
    from kg_pipeline import contract_authority
    monkeypatch.setattr(contract_authority, "require_schema_compatible", lambda *args, **kwargs: {})
    return run_dir, writes


@pytest.mark.parametrize(
    "field",
    [
        "evidence_observed_at",
        "ingested_at_real",
        "subject_id",
        "relation_id",
        "object_id",
        "source_id",
        "evidence_span_start",
        "evidence_span_end",
        "evidence_text_hash",
        "extractor_version",
        "entity_map_version",
        "accepted_into_kg_at",
    ],
)
def test_snapshot_runner_rejects_missing_fact_fields(monkeypatch, tmp_path, field):
    row = valid_fact_row()
    del row[field]
    _, writes = setup_snapshot_io(monkeypatch, tmp_path, [row])

    with pytest.raises(ValueError, match=field):
        snapshot_runner.run_snapshot(
            tmp_path, "run1", cutoff_iso="2021-01-01T00:00:00Z", snapshot_id="S1"
        )
    assert writes == []


def _drop(field):
    def mutate(row):
        del row[field]
    return mutate


def _set(field, value):
    def mutate(row):
        row[field] = value
    return mutate


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (_drop("evidence_span_start"), "evidence_span_start"),
        (_drop("evidence_span_end"), "evidence_span_end"),
        (_drop("evidence_text_hash"), "evidence_text_hash"),
        (_drop("body_variant_id"), "body_variant_id"),
        (_set("evidence_span_end", 10), "evidence span"),
        (_set("evidence_span_end", 5), "evidence span"),
        (_set("evidence_text_hash", "placeholder_hash"), "evidence_text_hash"),
    ],
    ids=["no_start", "no_end", "no_hash", "no_body_variant", "empty_span", "reversed_span", "placeholder_hash"],
)
def test_snapshot_runner_rejects_supporting_claim_without_real_evidence(monkeypatch, tmp_path, mutate, message):
    """C3-F4: provenance replay must not invent a [0, 1) span or an 'a' * 64 hash for a stored claim."""
    claim = valid_claim_row()
    mutate(claim)
    _, writes = setup_snapshot_io(monkeypatch, tmp_path, [valid_fact_row()], claim_rows=[claim])
    monkeypatch.setattr(snapshot_runner, "build_snapshot_edges_and_support", lambda **kwargs: ([], [], []))

    with pytest.raises(ValueError, match=rf"claim_1.*{message}"):
        snapshot_runner.run_snapshot(
            tmp_path, "run1", cutoff_iso="2021-01-01T00:00:00Z", snapshot_id="S1"
        )
    assert writes == []


def test_snapshot_runner_rejects_naive_timestamps(monkeypatch, tmp_path):
    row = valid_fact_row()
    row["evidence_observed_at"] = "2020-02-01T00:00:00"
    setup_snapshot_io(monkeypatch, tmp_path, [row])

    with pytest.raises(ValueError, match="evidence_observed_at.*timezone"):
        snapshot_runner.run_snapshot(
            tmp_path, "run1", cutoff_iso="2021-01-01T00:00:00Z", snapshot_id="S1"
        )


def test_snapshot_runner_requires_explicit_cutoff_or_operational_configuration(monkeypatch, tmp_path):
    row = valid_fact_row()
    run_dir, writes = setup_snapshot_io(monkeypatch, tmp_path, [row])
    monkeypatch.setattr(snapshot_runner, "read_yaml", lambda path: {})

    with pytest.raises(ValueError, match="cutoff"):
        snapshot_runner.run_snapshot(tmp_path, "run1")
    assert writes == []


def test_snapshot_runner_keeps_explicit_cutoff_and_fact_times(monkeypatch, tmp_path):
    row = valid_fact_row()
    setup_snapshot_io(monkeypatch, tmp_path, [row])
    monkeypatch.setattr(
        snapshot_runner,
        "build_snapshot_edges_and_support",
        lambda **kwargs: ([], [], []),
    )

    captured = {}

    def capture_build(**kwargs):
        captured.update(kwargs)
        return [], [], []

    monkeypatch.setattr(snapshot_runner, "build_snapshot_edges_and_support", capture_build)
    result = snapshot_runner.run_snapshot(
        tmp_path, "run1", cutoff_iso="2021-01-01T00:00:00Z", snapshot_id="S1"
    )

    fact = captured["fact_versions"][0]
    assert fact.evidence_observed_at.isoformat() == "2020-02-01T00:00:00+00:00"
    assert fact.ingested_at_real.isoformat() == "2020-02-02T00:00:00+00:00"
    assert captured["cutoff"].isoformat() == "2021-01-01T00:00:00+00:00"
    assert result["cutoffs_count"] == 1


def test_snapshot_runner_applies_mapping_versions_as_of_each_cutoff(monkeypatch, tmp_path):
    row = valid_fact_row()
    row["subject_id"] = "Alpha"
    row["object_id"] = "Beta"
    mapping_rows = [
        {
            "entity_mapping_id": "alpha-v1",
            "mention": "Alpha",
            "canonical_entity_id": "entity_alpha_v1",
            "mapping_available_at": "2019-01-01T00:00:00Z",
            "entity_map_version": "mapping-v1",
            "supersedes_mapping_id": None,
            "mapping_basis": "fixture",
            "mapping_confidence": 1.0,
        },
        {
            "entity_mapping_id": "alpha-v2",
            "mention": "Alpha",
            "canonical_entity_id": "entity_alpha_v2",
            "mapping_available_at": "2022-01-01T00:00:00Z",
            "entity_map_version": "mapping-v2",
            "supersedes_mapping_id": "alpha-v1",
            "mapping_basis": "fixture",
            "mapping_confidence": 1.0,
        },
        {
            "entity_mapping_id": "beta-v1",
            "mention": "Beta",
            "canonical_entity_id": "entity_beta",
            "mapping_available_at": "2019-01-01T00:00:00Z",
            "entity_map_version": "mapping-v1",
            "supersedes_mapping_id": None,
            "mapping_basis": "fixture",
            "mapping_confidence": 1.0,
        },
    ]
    _, writes = setup_snapshot_io(monkeypatch, tmp_path, [row], mapping_rows=mapping_rows)

    early_result = snapshot_runner.run_snapshot(
        tmp_path, "run1", cutoff_iso="2021-01-01T00:00:00Z", snapshot_id="early"
    )
    late_result = snapshot_runner.run_snapshot(
        tmp_path, "run1", cutoff_iso="2023-01-01T00:00:00Z", snapshot_id="late"
    )

    edge_rows_by_snapshot = {
        path.parent.name: rows
        for write in writes
        if len(write) == 3
        for path, table_name, rows in (write,)
        if table_name == "snapshot_edges" and path.parent.name in {"early", "late"}
    }
    assert early_result["status"] == late_result["status"] == "COMPLETED"
    assert edge_rows_by_snapshot["early"][0]["subject_id"] == "entity_alpha_v1"
    assert edge_rows_by_snapshot["late"][0]["subject_id"] == "entity_alpha_v2"
