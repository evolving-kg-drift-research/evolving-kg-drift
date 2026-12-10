"""C3 checks: schema authority and independent temporal clocks."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml

from kg_pipeline.acceptance_temporal import acceptance_at, snapshot_triples
from kg_pipeline.adjudicate import _approved_temporal_inputs, _fact_version_from_row, run_adjudication
from kg_pipeline.adjudication import (
    adjudicate_claims,
    parse_extracted_date,
    select_decisive_fact_support,
)
from kg_pipeline.cli import main as cli_main
from kg_pipeline.contract_authority import (
    audit_machine_contract,
    load_machine_contract,
    require_schema_compatible,
)
from kg_pipeline.contracts import CONTRACT_VERSION, ContractError, make_row, table_from_rows
from kg_pipeline.rebuild_artifacts import RebuildBlocked
from kg_pipeline.run import init_run, load_run_manifest
from kg_pipeline.storage import ArtifactConflict, write_parquet_immutable
from temporal.schema import (
    ClaimCandidate,
    ContractError as TemporalContractError,
    EntityMappingVersion,
    FactVersion,
)
from temporal.snapshot import (
    build_snapshot_edges_and_support,
    compute_logical_fact_id,
    query_q2_active_incumbency_at_cutoff,
    query_q3_start_date,
    resolve_entity_mapping_at_cutoff,
)


ROOT = Path(__file__).resolve().parents[2]


def test_matching_retrieval_contract_round_trip():
    audit = audit_machine_contract(ROOT, ["retrievals", "source_versions"])
    assert audit["status"] == "PASS"
    assert all(entry["physical_contract"]["status"] == "PASS" for entry in audit["tables"])
    row = make_row(
        "retrievals", retrieval_id="r1", raw_blob_sha256="a" * 64,
        source_id="s", final_url="https://example.test/a",
        retrieved_at_real="2025-02-01T12:00:00+07:00",
        recorded_event_at="2025-02-01T12:00:00+07:00", recorded_event_time_field="retrieved_at_real",
        provenance_status="VERIFIED_ACQUISITION_EVIDENCE",
        evidence_path="logs/a.jsonl", evidence_locator="line:1",
        evidence_file_sha256="b" * 64, evidence_record_sha256="c" * 64,
        strict_source_input_eligible=True,
    )
    assert table_from_rows("retrievals", [row]).to_pylist() == [row]


def test_fact_contract_drift_is_explicit_blocker(tmp_path):
    # Live repository schema v2.0.0 must PASS 23/23
    live_audit = audit_machine_contract(ROOT, ["fact_versions", "adjudication_decisions"])
    assert live_audit["status"] == "PASS"

    # Intentionally drifted schema in tmp_path must still fail closed (BLOCKED)
    drifted = tmp_path / "config/schema.yaml"
    drifted.parent.mkdir()
    doc = yaml.safe_load((ROOT / "config/schema.yaml").read_text(encoding="utf-8"))
    doc["fact_versions"]["fields"] = ["FactVersionID", "undeclared_col"]
    drifted.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    audit = audit_machine_contract(tmp_path, ["fact_versions"])
    assert audit["status"] == "BLOCKED"
    with pytest.raises(ContractError, match="Authoritative schema drift"):
        require_schema_compatible(tmp_path, ["fact_versions"])


def test_schema_audit_cli_exits_nonzero_on_repository_drift(capsys, tmp_path):
    assert cli_main(["--repo-root", str(ROOT), "audit-schema"]) == 0
    assert '"status": "PASS"' in capsys.readouterr().out

    drifted = tmp_path / "config/schema.yaml"
    drifted.parent.mkdir()
    doc = yaml.safe_load((ROOT / "config/schema.yaml").read_text(encoding="utf-8"))
    doc["fact_versions"]["fields"] = ["FactVersionID"]
    drifted.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    assert cli_main(["--repo-root", str(tmp_path), "audit-schema"]) == 2
    assert '"status": "BLOCKED"' in capsys.readouterr().out


def test_adjudication_runner_blocks_schema_drift_before_outputs(tmp_path, monkeypatch):
    from kg_pipeline import gates

    target = tmp_path / "config/schema.yaml"
    target.parent.mkdir()
    doc = yaml.safe_load((ROOT / "config/schema.yaml").read_text(encoding="utf-8"))
    doc["fact_versions"]["fields"] = ["FactVersionID"]
    target.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    monkeypatch.setattr(gates, "require_gate_a", lambda *args, **kwargs: {"gate": "A"})
    with pytest.raises(ContractError, match="Authoritative schema drift"):
        run_adjudication(tmp_path, "blocked_run")
    assert not (tmp_path / "runs/blocked_run/tables").exists()


def test_missing_or_malformed_machine_schema_blocks(tmp_path):
    with pytest.raises(ContractError, match="missing"):
        load_machine_contract(tmp_path)
    path = tmp_path / "config/schema.yaml"
    path.parent.mkdir()
    path.write_text(yaml.safe_dump({"schema_version": "1.0.0", "retrievals": {"fields": ["x", "x"]}}), encoding="utf-8")
    with pytest.raises(ContractError, match="Duplicate field"):
        load_machine_contract(tmp_path)


def test_run_binds_machine_schema_version_and_hash(tmp_path):
    target = tmp_path / "config/schema.yaml"
    target.parent.mkdir()
    target.write_bytes((ROOT / "config/schema.yaml").read_bytes())
    init_run(tmp_path, "schema_bound_run", mode="inventory")
    manifest = load_run_manifest(tmp_path, "schema_bound_run")
    assert manifest["machine_schema"]["schema_version"] == "2.0.0"
    assert len(manifest["machine_schema"]["physical_sha256"]) == 64
    target.write_text(target.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    with pytest.raises(ArtifactConflict, match="Configuration differs"):
        load_run_manifest(tmp_path, "schema_bound_run")


def test_naive_or_invalid_extracted_dates_are_not_silently_accepted():
    with pytest.raises(ValueError, match="explicit timezone"):
        parse_extracted_date("2022-01-01T00:00:00")
    with pytest.raises(ValueError, match="Invalid extracted validity"):
        parse_extracted_date("not-a-date")


def test_retrieval_clock_never_replaces_ingestion_clock():
    claim = ClaimCandidate(
        claim_id="c1", body_variant_id="b1", subject_mention="Alpha",
        relation_name="is_CEO_of", object_mention="Beta",
        evidence_span_start=0, evidence_span_end=5, evidence_text_hash="evidence",
    )
    observed = datetime(2024, 1, 1, tzinfo=timezone.utc)
    ingested = datetime(2025, 1, 1, tzinfo=timezone.utc)
    accepted, _ = adjudicate_claims(
        [claim], {"c1": observed}, ingested,
        {"Alpha": "a", "Beta": "b"},
        body_to_sources={"b1": [{
            "publisher_source_id": "trusted_registry_1", "source_url": "https://example.test",
            "retrieved_at_real": "2030-01-01T00:00:00+00:00",
        }]},
    )
    assert len(accepted) == 1
    assert accepted[0].evidence_observed_at == observed
    assert accepted[0].ingested_at_real == ingested


def test_missing_approved_temporal_artifact_blocks_instead_of_defaulting(tmp_path):
    with pytest.raises(TemporalContractError, match="retrieved_at_real or archive_datetime cannot substitute"):
        _approved_temporal_inputs(tmp_path / "runs/r1", [])


def _fact_version_row_from_model(fact: FactVersion) -> dict:
    return make_row(
        "fact_versions",
        fact_version_id=fact.fact_version_id,
        supporting_claim_ids=list(fact.supporting_claim_ids),
        logical_fact_id=fact.logical_fact_id,
        subject_id=fact.subject_id,
        relation_id=fact.relation_id,
        object_id=fact.object_id,
        valid_from=fact.valid_from.isoformat() if fact.valid_from else None,
        valid_to=fact.valid_to.isoformat() if fact.valid_to else None,
        evidence_observed_at=fact.evidence_observed_at.isoformat(),
        ingested_at_real=fact.ingested_at_real.isoformat(),
        supersedes_version_id=fact.supersedes_version_id,
        revision_type=fact.revision_type,
        source_id=fact.source_id,
        source_url=fact.source_url,
        evidence_span_start=fact.evidence_span_start,
        evidence_span_end=fact.evidence_span_end,
        evidence_text_hash=fact.evidence_text_hash,
        extractor_version=fact.extractor_version,
        entity_map_version=fact.entity_map_version,
        confidence=fact.confidence,
        adjudication_status=fact.adjudication_status,
        event_stage=fact.event_stage,
        org_role=fact.org_role,
        role_qualifier=fact.role_qualifier,
        tenure_cycle_id=fact.tenure_cycle_id,
        release_edition_key=fact.release_edition_key,
        announced_at=fact.announced_at.isoformat() if fact.announced_at else None,
        valid_from_inferred=fact.valid_from_inferred,
        assertion_status=fact.assertion_status,
    )


def test_q5_missing_valid_from_roundtrip_preserves_evidence_and_null_and_answers_unknown(tmp_path):
    claim_path = tmp_path / "extracted_claims.parquet"
    claim_row = make_row(
        "extracted_claims",
        claim_id="claim_q5_missing",
        body_variant_id="bv_1",
        source_id="trusted_registry_1",
        subject_mention="Ong A",
        relation_name="is_CEO_of",
        object_mention="CongTy X",
        evidence_span_start=0,
        evidence_span_end=18,
        evidence_text_hash="b" * 64,
        valid_from_extracted=None,
        valid_to_extracted=None,
        is_negative=False,
        is_speculative=False,
        tenure_cycle_id="cycle_2025",
        valid_from_inferred=False,
        ontology_version="2.0",
    )
    write_parquet_immutable(claim_path, "extracted_claims", [claim_row])
    read_claim_row = pq.read_table(claim_path).to_pylist()[0]
    assert "valid_from_extracted" in read_claim_row
    assert "valid_from" not in read_claim_row
    assert read_claim_row["valid_from_extracted"] is None
    assert read_claim_row["valid_from_inferred"] is False

    claim = ClaimCandidate(
        claim_id=read_claim_row["claim_id"],
        body_variant_id=read_claim_row["body_variant_id"],
        subject_mention=read_claim_row["subject_mention"],
        relation_name=read_claim_row["relation_name"],
        object_mention=read_claim_row["object_mention"],
        evidence_span_start=read_claim_row["evidence_span_start"],
        evidence_span_end=read_claim_row["evidence_span_end"],
        evidence_text_hash=read_claim_row["evidence_text_hash"],
        valid_from_extracted=read_claim_row["valid_from_extracted"],
        valid_to_extracted=read_claim_row["valid_to_extracted"],
        source_id=read_claim_row["source_id"],
        tenure_cycle_id=read_claim_row["tenure_cycle_id"],
        valid_from_inferred=read_claim_row["valid_from_inferred"],
        ontology_version=read_claim_row["ontology_version"],
    )
    observed = datetime(2025, 8, 15, tzinfo=timezone.utc)
    ingested = datetime(2025, 8, 16, tzinfo=timezone.utc)
    accepted, _ = adjudicate_claims(
        [claim],
        {"claim_q5_missing": observed},
        ingested,
        {"Ong A": "ent_a", "CongTy X": "ent_x"},
        ontology_rules={"is_CEO_of": {"logical_key": ["subject", "relation", "object", "tenure_cycle_id"]}},
        body_to_sources={"bv_1": [{
            "publisher_source_id": "trusted_registry_1",
            "source_url": "https://example.test/news/1",
            "retrieved_at_real": "2025-08-15T12:00:00+00:00",
        }]},
    )
    assert len(accepted) == 1
    assert accepted[0].valid_from is None
    assert accepted[0].valid_from_inferred is False
    assert accepted[0].evidence_observed_at == observed

    fact_path = tmp_path / "fact_versions.parquet"
    write_parquet_immutable(fact_path, "fact_versions", [_fact_version_row_from_model(accepted[0])])
    read_fact_row = pq.read_table(fact_path).to_pylist()[0]
    assert "valid_from" in read_fact_row
    assert "valid_from_extracted" not in read_fact_row
    assert read_fact_row["valid_from"] is None
    assert read_fact_row["valid_from_inferred"] is False

    reloaded = _fact_version_from_row(read_fact_row)
    assert reloaded.valid_from is None
    assert reloaded.valid_from_inferred is False
    assert reloaded.evidence_observed_at == observed
    assert reloaded.evidence_span_start == 0
    assert reloaded.evidence_span_end == 18
    assert reloaded.evidence_text_hash == "b" * 64
    q2_result = query_q2_active_incumbency_at_cutoff(
        [reloaded], datetime(2025, 9, 1, tzinfo=timezone.utc), "ent_x", ontology_version="2.0"
    )
    assert q2_result["status"] == "UNKNOWN"
    q3_result = query_q3_start_date(
        [reloaded], datetime(2025, 9, 1, tzinfo=timezone.utc), reloaded.logical_fact_id
    )
    assert q3_result["status"] == "UNKNOWN"
    assert q3_result["valid_from"] is None


def test_q5_valid_from_inferred_true_with_null_start_is_rejected_everywhere(tmp_path):
    with pytest.raises(TemporalContractError, match="valid_from_inferred"):
        ClaimCandidate(
            claim_id="c_bad_none",
            body_variant_id="b1",
            subject_mention="Alpha",
            relation_name="is_CEO_of",
            object_mention="Beta",
            evidence_span_start=0,
            evidence_span_end=5,
            evidence_text_hash="c" * 64,
            valid_from_extracted=None,
            valid_from_inferred=True,
        )

    with pytest.raises(TemporalContractError, match="valid_from_inferred"):
        ClaimCandidate(
            claim_id="c_bad_blank",
            body_variant_id="b1",
            subject_mention="Alpha",
            relation_name="is_CEO_of",
            object_mention="Beta",
            evidence_span_start=0,
            evidence_span_end=5,
            evidence_text_hash="c" * 64,
            valid_from_extracted="   ",
            valid_from_inferred=True,
        )

    obs = datetime(2025, 8, 15, tzinfo=timezone.utc)
    with pytest.raises(TemporalContractError, match="valid_from_inferred"):
        FactVersion(
            fact_version_id="fv_bad",
            logical_fact_id="lf_bad",
            subject_id="ent_a",
            relation_id="is_CEO_of",
            object_id="ent_b",
            valid_from=None,
            valid_to=None,
            evidence_observed_at=obs,
            ingested_at_real=obs,
            supersedes_version_id=None,
            revision_type="creation",
            source_id="trusted_registry_1",
            source_url="https://example.test/news/1",
            evidence_span_start=0,
            evidence_span_end=5,
            evidence_text_hash="c" * 64,
            extractor_version="v1",
            entity_map_version="v1",
            confidence=0.9,
            adjudication_status="AUTO_ACCEPTED",
            valid_from_inferred=True,
        )

    bad_claim_row = make_row(
        "extracted_claims",
        claim_id="c_bad_parquet",
        body_variant_id="b1",
        source_id="trusted_registry_1",
        subject_mention="Alpha",
        relation_name="is_CEO_of",
        object_mention="Beta",
        evidence_span_start=0,
        evidence_span_end=5,
        evidence_text_hash="c" * 64,
        valid_from_extracted=None,
        valid_from_inferred=True,
    )
    with pytest.raises(ContractError, match="valid_from_inferred"):
        table_from_rows("extracted_claims", [bad_claim_row])

    bad_fact_row = make_row(
        "fact_versions",
        fact_version_id="fv_bad_parquet",
        supporting_claim_ids=["c1"],
        logical_fact_id="lf1",
        subject_id="ent_a",
        relation_id="is_CEO_of",
        object_id="ent_b",
        valid_from=None,
        evidence_observed_at=obs.isoformat(),
        ingested_at_real=obs.isoformat(),
        revision_type="creation",
        source_id="trusted_registry_1",
        source_url="https://example.test/news/1",
        evidence_span_start=0,
        evidence_span_end=5,
        evidence_text_hash="c" * 64,
        valid_from_inferred=True,
    )
    with pytest.raises(ContractError, match="valid_from_inferred"):
        table_from_rows("fact_versions", [bad_fact_row])

    bypass_path = tmp_path / "bypass_fact.parquet"
    raw_fields = [
        pa.field("schema_version", pa.string()),
        pa.field("fact_version_id", pa.string()),
        pa.field("supporting_claim_ids", pa.list_(pa.string())),
        pa.field("logical_fact_id", pa.string()),
        pa.field("subject_id", pa.string()),
        pa.field("relation_id", pa.string()),
        pa.field("object_id", pa.string()),
        pa.field("valid_from", pa.string()),
        pa.field("valid_to", pa.string()),
        pa.field("evidence_observed_at", pa.string()),
        pa.field("ingested_at_real", pa.string()),
        pa.field("supersedes_version_id", pa.string()),
        pa.field("revision_type", pa.string()),
        pa.field("source_id", pa.string()),
        pa.field("source_url", pa.string()),
        pa.field("evidence_span_start", pa.int64()),
        pa.field("evidence_span_end", pa.int64()),
        pa.field("evidence_text_hash", pa.string()),
        pa.field("extractor_version", pa.string()),
        pa.field("entity_map_version", pa.string()),
        pa.field("confidence", pa.float64()),
        pa.field("adjudication_status", pa.string()),
        pa.field("valid_from_inferred", pa.bool_()),
    ]
    raw_row = {
        "schema_version": CONTRACT_VERSION,
        "fact_version_id": "fv_bad_read",
        "supporting_claim_ids": ["c1"],
        "logical_fact_id": "lf1",
        "subject_id": "ent_a",
        "relation_id": "is_CEO_of",
        "object_id": "ent_b",
        "valid_from": None,
        "valid_to": None,
        "evidence_observed_at": obs.isoformat(),
        "ingested_at_real": obs.isoformat(),
        "supersedes_version_id": None,
        "revision_type": "creation",
        "source_id": "trusted_registry_1",
        "source_url": "https://example.test/news/1",
        "evidence_span_start": 0,
        "evidence_span_end": 5,
        "evidence_text_hash": "c" * 64,
        "extractor_version": "v1",
        "entity_map_version": "v1",
        "confidence": 0.9,
        "adjudication_status": "AUTO_ACCEPTED",
        "valid_from_inferred": True,
    }
    pq.write_table(pa.Table.from_pylist([raw_row], schema=pa.schema(raw_fields)), bypass_path)
    loaded_bad = pq.read_table(bypass_path).to_pylist()[0]
    with pytest.raises(TemporalContractError, match="valid_from_inferred"):
        _fact_version_from_row(loaded_bad)

    corrupted_claim = ClaimCandidate(
        claim_id="c_corrupted",
        body_variant_id="b1",
        subject_mention="Alpha",
        relation_name="is_CEO_of",
        object_mention="Beta",
        evidence_span_start=0,
        evidence_span_end=5,
        evidence_text_hash="c" * 64,
        valid_from_extracted=None,
        valid_from_inferred=False,
    )
    object.__setattr__(corrupted_claim, "valid_from_inferred", True)
    with pytest.raises(TemporalContractError, match="valid_from_inferred"):
        adjudicate_claims(
            [corrupted_claim],
            {"c_corrupted": obs},
            obs,
            {"Alpha": "ent_a", "Beta": "ent_b"},
            body_to_sources={"b1": [{
                "publisher_source_id": "trusted_registry_1",
                "source_url": "https://example.test/news/1",
            }]},
        )


def test_q5_valid_explicit_date_preserved_distinct_from_observed_across_parquet_roundtrip(tmp_path):
    start_iso = "2025-05-01T00:00:00+07:00"
    inferred_iso = "2025-06-01T00:00:00+00:00"
    claim_rows = [
        make_row(
            "extracted_claims",
            claim_id="c_explicit",
            body_variant_id="b1",
            source_id="trusted_registry_1",
            subject_mention="Ong A",
            relation_name="is_CEO_of",
            object_mention="CongTy X",
            evidence_span_start=0,
            evidence_span_end=10,
            evidence_text_hash="d" * 64,
            valid_from_extracted=start_iso,
            tenure_cycle_id="cycle_1",
            valid_from_inferred=False,
            ontology_version="2.0",
        ),
        make_row(
            "extracted_claims",
            claim_id="c_inferred_with_date",
            body_variant_id="b1",
            source_id="trusted_registry_1",
            subject_mention="Ba B",
            relation_name="is_CEO_of",
            object_mention="CongTy Y",
            evidence_span_start=11,
            evidence_span_end=21,
            evidence_text_hash="e" * 64,
            valid_from_extracted=inferred_iso,
            tenure_cycle_id="cycle_2",
            valid_from_inferred=True,
            ontology_version="2.0",
        ),
    ]
    claim_path = tmp_path / "extracted_claims_valid.parquet"
    write_parquet_immutable(claim_path, "extracted_claims", claim_rows)
    loaded_claims = [
        ClaimCandidate(
            claim_id=r["claim_id"],
            body_variant_id=r["body_variant_id"],
            subject_mention=r["subject_mention"],
            relation_name=r["relation_name"],
            object_mention=r["object_mention"],
            evidence_span_start=r["evidence_span_start"],
            evidence_span_end=r["evidence_span_end"],
            evidence_text_hash=r["evidence_text_hash"],
            valid_from_extracted=r["valid_from_extracted"],
            source_id=r["source_id"],
            tenure_cycle_id=r["tenure_cycle_id"],
            valid_from_inferred=r["valid_from_inferred"],
            ontology_version=r["ontology_version"],
        )
        for r in pq.read_table(claim_path).to_pylist()
    ]
    observed = datetime(2025, 8, 15, tzinfo=timezone.utc)
    ingested = datetime(2025, 8, 16, tzinfo=timezone.utc)
    accepted, _ = adjudicate_claims(
        loaded_claims,
        {"c_explicit": observed, "c_inferred_with_date": observed},
        ingested,
        {"Ong A": "ent_a", "CongTy X": "ent_x", "Ba B": "ent_b", "CongTy Y": "ent_y"},
        ontology_rules={"is_CEO_of": {"logical_key": ["subject", "relation", "object", "tenure_cycle_id"]}},
        body_to_sources={"b1": [{
            "publisher_source_id": "trusted_registry_1",
            "source_url": "https://example.test/news/1",
        }]},
    )
    assert len(accepted) == 2

    fact_path = tmp_path / "fact_versions_valid.parquet"
    write_parquet_immutable(
        fact_path, "fact_versions", [_fact_version_row_from_model(f) for f in accepted]
    )
    reloaded = [_fact_version_from_row(r) for r in pq.read_table(fact_path).to_pylist()]
    by_id = {f.fact_version_id: f for f in reloaded}
    expected_explicit = datetime(2025, 5, 1, 0, 0, tzinfo=timezone(timedelta(hours=7)))
    expected_inferred = datetime(2025, 6, 1, 0, 0, tzinfo=timezone.utc)
    assert by_id[accepted[0].fact_version_id].valid_from == expected_explicit
    assert by_id[accepted[0].fact_version_id].valid_from != observed
    assert by_id[accepted[0].fact_version_id].valid_from_inferred is False
    assert by_id[accepted[1].fact_version_id].valid_from == expected_inferred
    assert by_id[accepted[1].fact_version_id].valid_from_inferred is True


def test_q9_fact_version_records_logical_fact_id_rule_version_across_parquet_roundtrip(tmp_path):
    ontology_rules = yaml.safe_load((ROOT / "config/ontology.yaml").read_text(encoding="utf-8"))["relations"]
    obs = datetime(2025, 8, 15, tzinfo=timezone.utc)
    ing = datetime(2025, 8, 16, tzinfo=timezone.utc)
    c1 = ClaimCandidate(
        claim_id="c_partner_1",
        body_variant_id="b1",
        source_id="trusted_registry_1",
        subject_mention="OrgBeta",
        relation_name="partners_with",
        object_mention="OrgAlpha",
        evidence_span_start=0,
        evidence_span_end=12,
        evidence_text_hash="f" * 64,
        ontology_version="2.0",
    )
    c2 = ClaimCandidate(
        claim_id="c_partner_2",
        body_variant_id="b2",
        source_id="trusted_registry_1",
        subject_mention="OrgAlpha",
        relation_name="partners_with",
        object_mention="OrgBeta",
        evidence_span_start=0,
        evidence_span_end=12,
        evidence_text_hash="a" * 64,
        ontology_version="2.0",
    )
    accepted, review = adjudicate_claims(
        [c1, c2],
        {"c_partner_1": obs, "c_partner_2": obs},
        ing,
        {"OrgBeta": "ent_beta", "OrgAlpha": "ent_alpha"},
        ontology_rules=ontology_rules,
        body_to_sources={
            "b1": [{"publisher_source_id": "trusted_registry_1", "source_url": "https://example.test/1"}],
            "b2": [{"publisher_source_id": "trusted_registry_1", "source_url": "https://example.test/2"}],
        },
    )
    assert review == []
    assert len(accepted) == 1
    assert accepted[0].logical_fact_id.startswith("logical_fact_id_v2__")
    assert accepted[0].logical_fact_id_rule_version == "logical_fact_id_v2"
    assert set(accepted[0].supporting_claim_ids) == {"c_partner_1", "c_partner_2"}

    row = _fact_version_row_from_model(accepted[0])
    row["logical_fact_id_rule_version"] = accepted[0].logical_fact_id_rule_version
    fact_path = tmp_path / "fact_versions_q9.parquet"
    write_parquet_immutable(fact_path, "fact_versions", [row])
    reloaded = _fact_version_from_row(pq.read_table(fact_path).to_pylist()[0])
    assert reloaded.logical_fact_id == accepted[0].logical_fact_id
    assert reloaded.logical_fact_id_rule_version == "logical_fact_id_v2"


def test_q3_q4_q14_decisive_support_selection_and_adjudicate_blocker(tmp_path):
    t_early = datetime(2025, 5, 1, tzinfo=timezone.utc)
    t_accept = datetime(2025, 5, 4, tzinfo=timezone.utc)
    supports = [
        {
            "provenance_id": "prov_early",
            "claim_id": "c1",
            "retrieval_id": "ret_01",
            "raw_source_id": "raw_01",
            "source_id": "source_early",
            "source_url": "https://example.test/early",
            "retrieved_at_real": "2025-05-01T01:00:00+00:00",
            "evidence_observed_at": t_early,
        },
        {
            "provenance_id": "prov_late_b",
            "claim_id": "c2",
            "retrieval_id": "ret_20",
            "raw_source_id": "raw_20",
            "source_id": "source_b",
            "source_url": "https://example.test/b",
            "retrieved_at_real": "2025-05-04T02:00:00+00:00",
            "evidence_observed_at": t_accept,
        },
        {
            "provenance_id": "prov_late_a",
            "claim_id": "c3",
            "retrieval_id": "ret_10",
            "raw_source_id": "raw_10",
            "source_id": "source_a",
            "source_url": "https://example.test/a",
            "retrieved_at_real": "2025-05-04T03:00:00+00:00",
            "evidence_observed_at": t_accept,
        },
    ]
    winner = select_decisive_fact_support(supports, acceptance_time=t_accept)
    assert winner["retrieval_id"] == "ret_10"
    assert winner["source_id"] == "source_a"
    assert len(supports) == 3  # provenance list remains intact
    # Only c1 and c2 established acceptance; c3 ties in time but did not contribute.
    assert select_decisive_fact_support(
        supports, acceptance_time=t_accept, sufficient_claim_ids=["c1", "c2"],
    ) is supports[1]
    tied = {**supports[2], "provenance_id": "a"}
    assert select_decisive_fact_support([*supports, tied], acceptance_time=t_accept) is tied

    with pytest.raises(TemporalContractError, match="support"):
        select_decisive_fact_support([], acceptance_time=t_accept)
    with pytest.raises(TemporalContractError, match="acceptance_time"):
        select_decisive_fact_support(supports, acceptance_time=datetime(2025, 6, 1, tzinfo=timezone.utc))
    with pytest.raises(TemporalContractError, match="retrieval_id"):
        select_decisive_fact_support([{"evidence_observed_at": t_accept}], acceptance_time=t_accept)

    # Q14 fail-closed guard in adjudicate.py must remain active until Stage 4.10 + C6-SUPPORT-01.
    with pytest.raises(TemporalContractError, match="retrieved_at_real or archive_datetime cannot substitute"):
        _approved_temporal_inputs(tmp_path / "runs/r_q14", [])


def test_c3_q4_01_mapping_arrives_after_all_sources_keeps_source_date_and_acceptance_clock(tmp_path):
    """C3-Q4-01: source observed 01/05, mandatory mapping available 03/05, no source on 03/05."""
    t_source = datetime(2025, 5, 1, tzinfo=timezone.utc)
    t_cutoff_mid = datetime(2025, 5, 2, tzinfo=timezone.utc)
    t_mapping = datetime(2025, 5, 3, tzinfo=timezone.utc)
    t_adjudicated = datetime(2025, 5, 4, tzinfo=timezone.utc)
    ontology_rules = {"is_CEO_of": {"logical_key": ["subject", "relation", "object", "tenure_cycle_id"]}}

    claim = ClaimCandidate(
        claim_id="c_may01",
        body_variant_id="bv_may01",
        source_id="trusted_registry_1",
        subject_mention="OngAlpha",
        relation_name="is_CEO_of",
        object_mention="CongTyLate",
        evidence_span_start=0,
        evidence_span_end=24,
        evidence_text_hash="a" * 64,
        valid_from_extracted=t_source.isoformat(),
        tenure_cycle_id="cycle_2025",
        valid_from_inferred=False,
        ontology_version="2.0",
    )
    entity_mappings = [
        EntityMappingVersion(
            entity_mapping_id="map_alpha_0501",
            mention="OngAlpha",
            canonical_entity_id="ent_alpha",
            mapping_available_at=t_source,
            entity_map_version="map-v2",
            mapping_basis="registry-v2-alpha",
        ),
        EntityMappingVersion(
            entity_mapping_id="map_late_0503",
            mention="CongTyLate",
            canonical_entity_id="ent_org_late",
            mapping_available_at=t_mapping,
            entity_map_version="map-v2",
            mapping_basis="registry-v2-late-alias",
        ),
    ]

    # Pre-03/05 cutoffs (01/05 and 02/05) cannot resolve the late mapping;
    # adjudicate_claims resolves at observed_at=01/05 and leaves the claim unresolved.
    assert resolve_entity_mapping_at_cutoff("CongTyLate", entity_mappings, t_source) is None
    assert resolve_entity_mapping_at_cutoff("CongTyLate", entity_mappings, t_cutoff_mid) is None
    resolved_may03 = resolve_entity_mapping_at_cutoff("CongTyLate", entity_mappings, t_mapping)
    assert resolved_may03 is not None
    assert resolved_may03.entity_mapping_id == "map_late_0503"
    assert resolved_may03.canonical_entity_id == "ent_org_late"

    accepted_early, review_early = adjudicate_claims(
        [claim],
        {"c_may01": t_source},
        t_adjudicated,
        {},
        ontology_rules=ontology_rules,
        entity_mappings=entity_mappings,
        body_to_sources={
            "bv_may01": [{
                "publisher_source_id": "trusted_registry_1",
                "source_url": "https://example.test/may01",
                "retrieved_at_real": "2025-05-01T01:00:00+00:00",
            }]
        },
    )
    assert accepted_early == []
    assert [r["reason"] for r in review_early] == ["UNRESOLVED_ENTITY"]

    # Q14 acceptance clock from supports (01/05) + mandatory mappings (03/05) must be 03/05.
    q14_supports = [{
        "claim_id": "c_may01",
        "independent_origin_id": "origin_may01",
        "proof_ref": "proof_may01",
        "origin_basis_ref": "origin_basis_01",
        "observed_at": t_source.isoformat(),
    }]
    q14_mappings = [
        {
            "entity_mapping_id": "map_alpha_0501",
            "canonical_entity_id": "ent_alpha",
            "mapping_available_at": t_source.isoformat(),
            "availability_basis_ref": "map_basis_01",
        },
        {
            "entity_mapping_id": "map_late_0503",
            "canonical_entity_id": "ent_org_late",
            "mapping_available_at": t_mapping.isoformat(),
            "availability_basis_ref": "map_basis_03",
        },
    ]
    q14_review = {
        "decision": "accept",
        "reviewer_id": "reviewer_1",
        "basis_ref": "c6_rule_placeholder",
        "sufficient_support_claim_ids": ["c_may01"],
        "accepted_into_kg_at": t_mapping.isoformat(),
        "adjudicated_at_real": t_adjudicated.isoformat(),
    }
    accepted_iso = acceptance_at(q14_supports, q14_mappings, q14_review)
    assert accepted_iso == t_mapping.isoformat()
    accepted_time = parse_extracted_date(accepted_iso)
    assert accepted_time == t_mapping
    assert accepted_time != t_source
    with pytest.raises(RebuildBlocked, match="differs"):
        acceptance_at(q14_supports, q14_mappings, {**q14_review, "accepted_into_kg_at": t_source.isoformat()})

    supports = [{
        "provenance_id": "prov_may01",
        "claim_id": "c_may01",
        "membership_id": "mem_may01",
        "source_version_id": "sv_may01",
        "retrieval_id": "ret_01",
        "raw_source_id": "raw_01",
        "raw_blob_sha256": "b" * 64,
        "source_id": "trusted_registry_1",
        "source_url": "https://example.test/may01",
        "retrieved_at_real": "2025-05-01T01:00:00+00:00",
        "evidence_observed_at": t_source,
    }]

    logical_fact_id = compute_logical_fact_id(
        "ent_alpha",
        "is_CEO_of",
        "ent_org_late",
        ontology_rules,
        key_attributes={"tenure_cycle_id": "cycle_2025"},
    )
    source_record = supports[0]
    fact = FactVersion(
        fact_version_id=f"{logical_fact_id}_c_may01",
        logical_fact_id=logical_fact_id,
        subject_id="ent_alpha",
        relation_id="is_CEO_of",
        object_id="ent_org_late",
        valid_from=t_source,
        valid_to=None,
        evidence_observed_at=source_record["evidence_observed_at"],
        ingested_at_real=t_adjudicated,
        supersedes_version_id=None,
        revision_type="creation",
        source_id=source_record["source_id"],
        source_url=source_record["source_url"],
        evidence_span_start=0,
        evidence_span_end=24,
        evidence_text_hash="a" * 64,
        extractor_version="v1",
        entity_map_version="map-v2",
        confidence=0.9,
        adjudication_status="AUTO_ACCEPTED",
        supporting_claim_ids=("c_may01",),
        tenure_cycle_id="cycle_2025",
        ontology_version="2.0",
    )
    assert fact.evidence_observed_at == t_source

    provenance_map = {fact.fact_version_id: supports}
    accepted_clocks = {fact.fact_version_id: accepted_time}
    edges_mid, sup_mid, excl_mid = build_snapshot_edges_and_support(
        [fact],
        cutoff=t_cutoff_mid,
        entity_mappings=entity_mappings,
        provenance_map=provenance_map,
        accepted_at_by_fact_id=accepted_clocks,
        require_accepted_clock=True,
        ontology_version="2.0",
    )
    assert edges_mid == []
    assert sup_mid == []
    assert any(
        ex.reason_code == "FUTURE_KG_ACCEPTANCE" and ex.fact_version_id == fact.fact_version_id
        for ex in excl_mid
    )

    edges_acc, sup_acc, _ = build_snapshot_edges_and_support(
        [fact],
        cutoff=t_mapping,
        entity_mappings=entity_mappings,
        provenance_map=provenance_map,
        accepted_at_by_fact_id=accepted_clocks,
        require_accepted_clock=True,
        ontology_version="2.0",
    )
    assert [(e.subject_id, e.relation_id, e.object_id) for e in edges_acc] == [
        ("ent_alpha", "is_CEO_of", "ent_org_late")
    ]
    assert len(sup_acc) == 1
    assert sup_acc[0].provenance_id == "prov_may01"

    policy = {"revision_types": ["creation"], "tombstone_types": [], "ontology_version": "2.0"}
    fact_record = {
        "FactVersionID": fact.fact_version_id,
        "LogicalFactID": fact.logical_fact_id,
        "subject_id": fact.subject_id,
        "relation_id": fact.relation_id,
        "object_id": fact.object_id,
        "object_value": None,
        "valid_from": fact.valid_from.isoformat(),
        "valid_to": None,
        "evidence_observed_at": fact.evidence_observed_at.isoformat(),
        "accepted_into_kg_at": accepted_iso,
        "revision_type": "creation",
        "supersedes_version_id": None,
        "subject_mapping_id": "map_alpha_0501",
        "object_mapping_id": "map_late_0503",
        "tenure_cycle_id": "cycle_2025",
        "ontology_version": "2.0",
    }
    triples_mid, excluded_mid = snapshot_triples([fact_record], q14_mappings, t_cutoff_mid.isoformat(), policy=policy)
    assert triples_mid == []
    assert excluded_mid == [{"FactVersionID": fact.fact_version_id, "reason_code": "NOT_ACCEPTED_AS_OF"}]
    # Even if a buggy producer backdated accepted_into_kg_at to 01/05, 02/05 still blocks via FUTURE_MAPPING.
    triples_mid_backdated, excluded_mid_backdated = snapshot_triples(
        [{**fact_record, "accepted_into_kg_at": t_source.isoformat()}],
        q14_mappings,
        t_cutoff_mid.isoformat(),
        policy=policy,
    )
    assert triples_mid_backdated == []
    assert excluded_mid_backdated == [{"FactVersionID": fact.fact_version_id, "reason_code": "FUTURE_MAPPING"}]
    triples_acc, excluded_acc = snapshot_triples([fact_record], q14_mappings, t_mapping.isoformat(), policy=policy)
    assert triples_acc == [("ent_alpha", "is_CEO_of", "ent_org_late")]
    assert excluded_acc == []

    fact_path = tmp_path / "fact_versions_c3_q4_01.parquet"
    write_parquet_immutable(fact_path, "fact_versions", [_fact_version_row_from_model(fact)])
    reloaded = _fact_version_from_row(pq.read_table(fact_path).to_pylist()[0])
    assert reloaded.evidence_observed_at == t_source
    assert reloaded.valid_from == t_source
    assert reloaded.source_id == "trusted_registry_1"
    assert reloaded.source_url == "https://example.test/may01"
    assert reloaded.supporting_claim_ids == ("c_may01",)
    assert reloaded.entity_map_version == "map-v2"

    records = [
        *supports,
        {**source_record, "claim_id": "unrelated", "evidence_observed_at": t_cutoff_mid},
        {**source_record, "evidence_observed_at": t_adjudicated},
    ]
    selected = dict(acceptance_time=accepted_time, sufficient_claim_ids=["c_may01"],
                    required_mapping_ids=["map_alpha_0501", "map_late_0503"])
    winner = select_decisive_fact_support(records, mappings=q14_mappings, **selected)
    assert select_decisive_fact_support(records, mappings=entity_mappings, **selected) is winner
    with pytest.raises(TemporalContractError, match="mapping"):
        select_decisive_fact_support(records, mappings=q14_mappings[:1], **selected)
    for invalid in ({"availability_basis_ref": ""}, {"mapping_available_at": "2025-05-03"},
                    {"mapping_available_at": t_adjudicated}):
        with pytest.raises(TemporalContractError):
            select_decisive_fact_support(records, mappings=[q14_mappings[0], {**q14_mappings[1], **invalid}], **selected)
    assert winner["evidence_observed_at"] == t_source
    assert winner["retrieved_at_real"] == "2025-05-01T01:00:00+00:00"
    assert winner["raw_source_id"] == "raw_01"
    assert winner["retrieval_id"] == "ret_01"
    assert winner["source_id"] == "trusted_registry_1"
    assert winner["source_url"] == "https://example.test/may01"
    assert winner["provenance_id"] == "prov_may01"
    assert len(supports) == 1


def test_q7_assertion_status_parquet_roundtrip_and_snapshot_projection(tmp_path):
    from kg_pipeline.contracts import TABLE_SCHEMAS
    from scripts.prepare_m1_acceptance_package import prepare as prepare_package

    assert "assertion_status" in TABLE_SCHEMAS["extracted_claims"].names
    assert "assertion_status" in TABLE_SCHEMAS["fact_versions"].names

    obs = datetime(2025, 5, 1, tzinfo=timezone.utc)
    ing = datetime(2025, 5, 2, tzinfo=timezone.utc)
    cutoff = datetime(2025, 5, 10, tzinfo=timezone.utc)

    # 1. extracted_claims Parquet round-trip preserves ASSERTED, NEGATED, HEDGED.
    claim_rows = [
        make_row(
            "extracted_claims",
            claim_id="c_q7_asserted",
            body_variant_id="bv_1",
            source_id="vnexpress_sohoa",
            subject_mention="ModelM",
            relation_name="released_by",
            object_mention="CongTyA",
            evidence_span_start=0,
            evidence_span_end=15,
            evidence_text_hash="a" * 64,
            is_negative=False,
            is_speculative=False,
            event_stage="ANNOUNCED",
            org_role="ANNOUNCER",
            release_edition_key="ed_1",
            valid_from_inferred=False,
            ontology_version="2.0",
        ),
        make_row(
            "extracted_claims",
            claim_id="c_q7_negated",
            body_variant_id="bv_1",
            source_id="vnexpress_sohoa",
            subject_mention="ModelM",
            relation_name="developed_by",
            object_mention="CongTyA",
            evidence_span_start=16,
            evidence_span_end=30,
            evidence_text_hash="b" * 64,
            is_negative=True,
            is_speculative=False,
            event_stage="COMPLETED",
            valid_from_inferred=False,
            ontology_version="2.0",
        ),
        make_row(
            "extracted_claims",
            claim_id="c_q7_hedged",
            body_variant_id="bv_1",
            source_id="vnexpress_sohoa",
            subject_mention="ModelM",
            relation_name="developed_by",
            object_mention="CongTyB",
            evidence_span_start=31,
            evidence_span_end=45,
            evidence_text_hash="c" * 64,
            is_negative=False,
            is_speculative=True,
            event_stage="COMPLETED",
            valid_from_inferred=False,
            ontology_version="2.0",
        ),
    ]
    claims_path = tmp_path / "extracted_claims_q7.parquet"
    write_parquet_immutable(claims_path, "extracted_claims", claim_rows)
    loaded_claims = {r["claim_id"]: r for r in pq.read_table(claims_path).to_pylist()}
    assert loaded_claims["c_q7_asserted"]["assertion_status"] == "ASSERTED"
    assert loaded_claims["c_q7_negated"]["assertion_status"] == "NEGATED"
    assert loaded_claims["c_q7_hedged"]["assertion_status"] == "HEDGED"

    # Reject contradictory enum / flags and string "false" at contract table boundary.
    with pytest.raises(ContractError):
        table_from_rows("extracted_claims", [{**claim_rows[0], "assertion_status": "NEGATED"}])
    with pytest.raises(ContractError):
        table_from_rows("extracted_claims", [{**claim_rows[0], "is_negative": "false"}])

    # 2. fact_versions Parquet round-trip + snapshot projection rules for Q7.
    mappings = [
        EntityMappingVersion("m_m", "ModelM", "model_m", datetime(2025, 1, 1, tzinfo=timezone.utc), "map-v2"),
        EntityMappingVersion("m_a", "CongTyA", "org_a", datetime(2025, 1, 1, tzinfo=timezone.utc), "map-v2"),
        EntityMappingVersion("m_b", "CongTyB", "org_b", datetime(2025, 1, 1, tzinfo=timezone.utc), "map-v2"),
    ]
    prov_base = {
        "provenance_id": "prov_q7",
        "membership_id": "mem_q7",
        "source_version_id": "sv_q7",
        "retrieval_id": "ret_q7",
        "raw_blob_sha256": "d" * 64,
        "publisher_source_id": "vnexpress_sohoa",
        "source_url": "https://vnexpress.net/q7.html",
    }
    fv_announced = FactVersion(
        fact_version_id="fv_announced_asserted",
        logical_fact_id="lf_rel_ann",
        subject_id="model_m",
        relation_id="released_by",
        object_id="org_a",
        valid_from=None,
        valid_to=None,
        evidence_observed_at=obs,
        ingested_at_real=ing,
        supersedes_version_id=None,
        revision_type="creation",
        source_id="vnexpress_sohoa",
        source_url="https://vnexpress.net/q7.html",
        evidence_span_start=0,
        evidence_span_end=15,
        evidence_text_hash="a" * 64,
        extractor_version="v1",
        entity_map_version="map-v2",
        adjudication_status="AUTO_ACCEPTED",
        supporting_claim_ids=("c_q7_asserted",),
        event_stage="ANNOUNCED",
        org_role="ANNOUNCER",
        release_edition_key="ed_1",
        ontology_version="2.0",
        assertion_status="ASSERTED",
    )
    fv_completed = FactVersion(
        fact_version_id="fv_completed_asserted",
        logical_fact_id="lf_rel_comp",
        subject_id="model_m",
        relation_id="released_by",
        object_id="org_b",
        valid_from=obs,
        valid_to=None,
        evidence_observed_at=obs,
        ingested_at_real=ing,
        supersedes_version_id=None,
        revision_type="creation",
        source_id="vnexpress_sohoa",
        source_url="https://vnexpress.net/q7.html",
        evidence_span_start=0,
        evidence_span_end=15,
        evidence_text_hash="a" * 64,
        extractor_version="v1",
        entity_map_version="map-v2",
        adjudication_status="AUTO_ACCEPTED",
        supporting_claim_ids=("c_q7_completed",),
        event_stage="COMPLETED",
        org_role="PUBLISHER",
        release_edition_key="ed_2",
        ontology_version="2.0",
        assertion_status="ASSERTED",
    )
    fv_negated = FactVersion(
        fact_version_id="fv_negated",
        logical_fact_id="lf_dev_neg",
        subject_id="model_m",
        relation_id="developed_by",
        object_id="org_a",
        valid_from=obs,
        valid_to=None,
        evidence_observed_at=obs,
        ingested_at_real=ing,
        supersedes_version_id=None,
        revision_type="creation",
        source_id="vnexpress_sohoa",
        source_url="https://vnexpress.net/q7.html",
        evidence_span_start=16,
        evidence_span_end=30,
        evidence_text_hash="b" * 64,
        extractor_version="v1",
        entity_map_version="map-v2",
        adjudication_status="REVIEWER_ACCEPTED",
        supporting_claim_ids=("c_q7_negated",),
        event_stage="COMPLETED",
        ontology_version="2.0",
        assertion_status="NEGATED",
    )
    fv_hedged = FactVersion(
        fact_version_id="fv_hedged",
        logical_fact_id="lf_dev_hedge",
        subject_id="model_m",
        relation_id="developed_by",
        object_id="org_b",
        valid_from=obs,
        valid_to=None,
        evidence_observed_at=obs,
        ingested_at_real=ing,
        supersedes_version_id=None,
        revision_type="creation",
        source_id="vnexpress_sohoa",
        source_url="https://vnexpress.net/q7.html",
        evidence_span_start=31,
        evidence_span_end=45,
        evidence_text_hash="c" * 64,
        extractor_version="v1",
        entity_map_version="map-v2",
        adjudication_status="REVIEWER_ACCEPTED",
        supporting_claim_ids=("c_q7_hedged",),
        event_stage="COMPLETED",
        ontology_version="2.0",
        assertion_status="HEDGED",
    )

    facts_path = tmp_path / "fact_versions_q7.parquet"
    write_parquet_immutable(
        facts_path,
        "fact_versions",
        [_fact_version_row_from_model(f) for f in (fv_announced, fv_completed, fv_negated, fv_hedged)],
    )
    reloaded = [_fact_version_from_row(r) for r in pq.read_table(facts_path).to_pylist()]
    assert [r.assertion_status for r in reloaded] == ["ASSERTED", "ASSERTED", "NEGATED", "HEDGED"]

    edges, _, exclusions = build_snapshot_edges_and_support(
        reloaded,
        cutoff=cutoff,
        entity_mappings=mappings,
        provenance_map={f.fact_version_id: [{**prov_base, "claim_id": f.supporting_claim_ids[0]}] for f in reloaded},
        accepted_at_by_fact_id={f.fact_version_id: obs for f in reloaded},
        require_accepted_clock=True,
        ontology_version="2.0",
    )
    # Only ASSERTED + COMPLETED + PUBLISHER creates positive edge;
    # ASSERTED + ANNOUNCED obeys released_by rule; NEGATED/HEDGED never create positive edges.
    assert [(e.subject_id, e.relation_id, e.object_id) for e in edges] == [
        ("model_m", "released_by", "org_b")
    ]
    assert {ex.fact_version_id: ex.reason_code for ex in exclusions} == {
        "fv_announced_asserted": "STAGE_NOT_EFFECTIVE_AT_CUTOFF",
        "fv_negated": "ASSERTION_NOT_ASSERTED",
        "fv_hedged": "ASSERTION_NOT_ASSERTED",
    }

    # Verify snapshot_triples independent replay matches the same Q7 exclusions.
    q14_maps = [
        {"entity_mapping_id": "m_m", "canonical_entity_id": "model_m", "mapping_available_at": "2025-01-01T00:00:00+00:00", "availability_basis_ref": "b1"},
        {"entity_mapping_id": "m_a", "canonical_entity_id": "org_a", "mapping_available_at": "2025-01-01T00:00:00+00:00", "availability_basis_ref": "b2"},
        {"entity_mapping_id": "m_b", "canonical_entity_id": "org_b", "mapping_available_at": "2025-01-01T00:00:00+00:00", "availability_basis_ref": "b3"},
    ]
    triple_records = [
        {
            "FactVersionID": f.fact_version_id,
            "LogicalFactID": f.logical_fact_id,
            "subject_id": f.subject_id,
            "relation_id": f.relation_id,
            "object_id": f.object_id,
            "object_value": None,
            "valid_from": f.valid_from.isoformat() if f.valid_from else None,
            "valid_to": None,
            "evidence_observed_at": f.evidence_observed_at.isoformat(),
            "accepted_into_kg_at": obs.isoformat(),
            "revision_type": "creation",
            "supersedes_version_id": None,
            "subject_mapping_id": "m_m",
            "object_mapping_id": "m_a" if f.object_id == "org_a" else "m_b",
            "event_stage": f.event_stage,
            "org_role": f.org_role,
            "release_edition_key": f.release_edition_key,
            "assertion_status": f.assertion_status,
            "ontology_version": "2.0",
        }
        for f in reloaded
    ]
    triples, trip_excl = snapshot_triples(
        triple_records,
        q14_maps,
        cutoff.isoformat(),
        policy={"revision_types": ["creation"], "tombstone_types": [], "ontology_version": "2.0"},
    )
    assert triples == [("model_m", "released_by", "org_b")]
    assert {e["FactVersionID"]: e["reason_code"] for e in trip_excl} == {
        "fv_announced_asserted": "STAGE_NOT_EFFECTIVE_AT_CUTOFF",
        "fv_negated": "ASSERTION_NOT_ASSERTED",
        "fv_hedged": "ASSERTION_NOT_ASSERTED",
    }

    # Verify prepare_m1_acceptance_package supports Q7 in v4 candidate while refusing to overwrite locked v2/v3.
    v4_manifest = prepare_package(ROOT, tmp_path / "pkg_v4", package_version="m1-acceptance-design-v4")
    assert v4_manifest["package_version"] == "m1-acceptance-design-v4"
    v4_schema = yaml.safe_load((tmp_path / "pkg_v4" / "schema_1_1_candidate.yaml").read_text(encoding="utf-8"))
    assert v4_schema["claims"]["columns"]["assertion_status"] == {"arrow_type": "string", "nullable": False}
    assert v4_schema["fact_versions"]["columns"]["assertion_status"] == {"arrow_type": "string", "nullable": False}
    with pytest.raises(ValueError, match="immutable"):
        prepare_package(ROOT, ROOT / "docs/audit/m1_acceptance_design_v3", package_version="m1-acceptance-design-v4")
