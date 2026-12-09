"""Stage 4.10 Q2(a) temporal normalization contracts and fixture tests."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from kg_pipeline.acceptance_runner import STAGES
from kg_pipeline.adjudicate import _approved_temporal_inputs
from kg_pipeline.contract_authority import audit_machine_contract
from kg_pipeline.contracts import CONTRACT_VERSION, ContractError, validate_foreign_keys
from kg_pipeline.evidence import IDENTITY_NORMALIZATION_VERSION
from kg_pipeline.hashing import sha256_file, sha256_text
from kg_pipeline.rebuild_artifacts import RebuildBlocked
from kg_pipeline.temporal_normalization import (
    STAGE_410_RULE_VERSION,
    lookup_claim_temporal_trace,
    run_stage410_temporal_normalization,
    verify_stage410_artifacts,
)
from temporal.evidence_time import BASIS_UNVERIFIED, BASIS_WAYBACK
from temporal.schema import ContractError as TemporalContractError
from temporal.schema import EntityMappingVersion, FactVersion
from temporal.snapshot import build_snapshot_edges_and_support


ROOT = Path(__file__).resolve().parents[2]
UTC = timezone.utc

DEFAULT_TEMPORAL_POLICY = {
    "policy_version": "stage410_policy_v1",
    "rule_version": STAGE_410_RULE_VERSION,
    "allowed_observation_bases": [
        "wayback_archive_datetime",
        "public_capture",
        "public_revision",
    ],
    "confidence_by_basis": {
        "wayback_archive_datetime": 0.96,
        "public_capture": 0.92,
        "public_revision": 0.88,
    },
    "rejected_non_evidence_bases": [
        "published_at_declared",
        "event_date",
        "replay_request_time",
        "retrieved_at_real",
    ],
}


def _write_proof_file(directory: Path, name: str, payload: dict) -> tuple[str, str]:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return str(path), sha256_file(path)


def _claim(
    claim_id: str,
    *,
    body_variant_id: str,
    body_text: str,
    span_start: int,
    span_end: int,
    valid_from_extracted: str | None = None,
    valid_to_extracted: str | None = None,
    valid_from_inferred: bool = False,
    assertion_status: str = "ASSERTED",
    is_negative: bool = False,
    is_speculative: bool = False,
    relation_name: str = "is_CEO_of",
    org_role: str | None = "CEO",
) -> dict:
    return {
        "schema_version": CONTRACT_VERSION,
        "claim_id": claim_id,
        "body_variant_id": body_variant_id,
        "source_id": "vnexpress_sohoa",
        "subject_mention": "Alice",
        "relation_name": relation_name,
        "object_mention": "OrgX",
        "evidence_span_start": span_start,
        "evidence_span_end": span_end,
        "evidence_text_hash": sha256_text(body_text[span_start:span_end]),
        "valid_from_extracted": valid_from_extracted,
        "valid_to_extracted": valid_to_extracted,
        "is_negative": is_negative,
        "is_speculative": is_speculative,
        "assertion_status": assertion_status,
        "event_stage": None,
        "org_role": org_role,
        "role_qualifier": "REGULAR" if relation_name == "is_CEO_of" else None,
        "tenure_cycle_id": None,
        "release_edition_key": None,
        "announced_at_extracted": None,
        "valid_from_inferred": valid_from_inferred,
        "ontology_version": "2.0",
    }


def _provenance(
    provenance_id: str,
    claim_id: str,
    source_version_id: str,
    retrieval_id: str,
    raw_blob_sha256: str,
    source_url: str,
) -> dict:
    return {
        "schema_version": CONTRACT_VERSION,
        "provenance_id": provenance_id,
        "claim_id": claim_id,
        "membership_id": f"mem_{provenance_id}",
        "source_version_id": source_version_id,
        "retrieval_id": retrieval_id,
        "raw_blob_sha256": raw_blob_sha256,
        "publisher_source_id": "vnexpress_sohoa",
        "source_url": source_url,
    }


def test_stage410_schema_authority_and_registry_and_guard_stays_closed() -> None:
    audit = audit_machine_contract(ROOT, ["claims_temporal", "evidence_time_provenance"])
    assert audit["status"] == "PASS"
    assert all(entry["physical_contract"]["status"] == "PASS" for entry in audit["tables"])
    assert set(STAGES["4.10"].outputs) == {
        "claims_temporal",
        "evidence_time_provenance",
        "temporal_extraction_audit",
    }
    with pytest.raises(TemporalContractError, match="Adjudication is blocked"):
        _approved_temporal_inputs(ROOT, [])


def test_stage410_verified_archive_capture_vs_feb28_snapshot_exclusion(tmp_path: Path) -> None:
    """CEO start 01/01, archive capture 01/03 (Mar 1), crawled 01/09 (Sep 1) -> excluded on 28/02."""
    text = "Alice became CEO of OrgX on 2025-01-01."
    body_sha = sha256_text(text)
    raw_sha = sha256_text("<html>" + text + "</html>")
    url = "https://example.test/ceo-appointment"
    proof_path, proof_sha = _write_proof_file(
        tmp_path / "proofs",
        "p_ceo.json",
        {
            "proof_id": "proof_wayback_0103",
            "original_url": url,
            "source_version_id": "sv_ceo_0103",
            "content_version_id": "sv_ceo_0103",
            "body_sha256": body_sha,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-01T12:00:00+00:00",
            "replay_requested_at": "2025-09-01T08:00:00+00:00",
        },
    )
    claims = [
        _claim(
            "c_ceo_0101",
            body_variant_id="bv_ceo_0103",
            body_text=text,
            span_start=0,
            span_end=len(text),
            valid_from_extracted="2025-01-01T00:00:00+00:00",
        )
    ]
    provenance = [
        _provenance("prov_ceo_1", "c_ceo_0101", "sv_ceo_0103", "ret_0109", raw_sha, url)
    ]
    source_versions = [
        {
            "source_version_id": "sv_ceo_0103",
            "body_variant_id": "bv_ceo_0103",
            "source_url": url,
            "raw_blob_sha256": raw_sha,
            "body_sha256": body_sha,
            "clean_text": text,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "retrieved_at_real": "2025-09-01T08:00:00+00:00",
            "published_at_declared": "2025-01-01T09:00:00+07:00",
            "replay_requested_at": "2025-09-01T07:59:00+00:00",
        }
    ]
    proofs = [
        {
            "proof_id": "proof_wayback_0103",
            "proof_path": proof_path,
            "proof_sha256": proof_sha,
            "original_url": url,
            "source_version_id": "sv_ceo_0103",
            "content_version_id": "sv_ceo_0103",
            "body_sha256": body_sha,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-01T12:00:00+00:00",
            "replay_requested_at": "2025-09-01T08:00:00+00:00",
        }
    ]

    run_dir = tmp_path / "run_01"
    result = run_stage410_temporal_normalization(
        run_dir,
        run_id="run_01",
        claims=claims,
        claim_provenance=provenance,
        source_versions=source_versions,
        observation_proofs=proofs,
        temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )
    assert result["input_claim_count"] == 1
    assert result["verified_claim_count"] == 1
    assert result["unverified_claim_count"] == 0

    ct_rows = pq.read_table(run_dir / "claims_temporal.parquet").to_pylist()
    assert len(ct_rows) == 1
    row = ct_rows[0]
    assert row["valid_from"] == "2025-01-01T00:00:00+00:00"
    assert row["evidence_observed_at"] == "2025-03-01T12:00:00+00:00"
    assert row["evidence_time_basis"] == BASIS_WAYBACK
    assert row["evidence_time_confidence"] == pytest.approx(0.96)
    assert row["temporal_eligible"] is True

    # Snapshot at 2025-02-28 excludes the claim even though valid_from is 2025-01-01; 2025-03-02 includes it.
    obs_dt = datetime.fromisoformat(row["evidence_observed_at"])
    fv = FactVersion(
        fact_version_id="fv_ceo_0101",
        logical_fact_id="lf_ceo_0101",
        subject_id="ent_alice",
        relation_id="is_CEO_of",
        object_id="ent_orgx",
        valid_from=datetime.fromisoformat(row["valid_from"]),
        valid_to=None,
        evidence_observed_at=obs_dt,
        ingested_at_real=datetime(2025, 9, 1, 8, 0, tzinfo=UTC),
        supersedes_version_id=None,
        revision_type="creation",
        source_id="vnexpress_sohoa",
        source_url=url,
        evidence_span_start=0,
        evidence_span_end=len(text),
        evidence_text_hash=sha256_text(text),
        extractor_version="v2",
        entity_map_version="map-v2",
        adjudication_status="REVIEWER_ACCEPTED",
        supporting_claim_ids=("c_ceo_0101",),
        org_role="CEO",
        role_qualifier="REGULAR",
        ontology_version="2.0",
        assertion_status="ASSERTED",
    )
    mappings = [
        EntityMappingVersion("m_a", "Alice", "ent_alice", datetime(2025, 1, 1, tzinfo=UTC), "map-v2"),
        EntityMappingVersion("m_o", "OrgX", "ent_orgx", datetime(2025, 1, 1, tzinfo=UTC), "map-v2"),
    ]
    prov_map = {"fv_ceo_0101": provenance}
    edges_feb, _, excl_feb = build_snapshot_edges_and_support(
        [fv],
        cutoff=datetime(2025, 2, 28, 23, 59, 59, tzinfo=UTC),
        entity_mappings=mappings,
        provenance_map=prov_map,
        accepted_at_by_fact_id={"fv_ceo_0101": obs_dt},
        require_accepted_clock=True,
        ontology_version="2.0",
    )
    assert edges_feb == []
    assert [e.reason_code for e in excl_feb] == ["FUTURE_EVIDENCE_OBSERVED_AT"]

    edges_mar, _, _ = build_snapshot_edges_and_support(
        [fv],
        cutoff=datetime(2025, 3, 2, 0, 0, 0, tzinfo=UTC),
        entity_mappings=mappings,
        provenance_map=prov_map,
        accepted_at_by_fact_id={"fv_ceo_0101": obs_dt},
        require_accepted_clock=True,
        ontology_version="2.0",
    )
    assert [(e.subject_id, e.relation_id, e.object_id) for e in edges_mar] == [
        ("ent_alice", "is_CEO_of", "ent_orgx")
    ]


def test_stage410_unverified_non_evidence_clocks_retained_with_explicit_reason(tmp_path: Path) -> None:
    """Declared date, event date, replay request time, or crawl time alone -> TIME_BASIS_UNVERIFIED."""
    body = "Alice leads OrgX since 2025-01-05."
    body_sha = sha256_text(body)
    raw_sha = sha256_text("<html>" + body + "</html>")
    claims = [
        _claim("c1_declared", body_variant_id="bv_decl", body_text=body, span_start=0, span_end=len(body), valid_from_extracted="2025-01-05T00:00:00+00:00"),
        _claim("c2_event_only", body_variant_id="bv_evt", body_text=body, span_start=0, span_end=len(body), valid_from_extracted="2025-01-05T00:00:00+00:00"),
        _claim("c3_replay_req", body_variant_id="bv_rpl", body_text=body, span_start=0, span_end=len(body)),
        _claim("c4_live_crawl", body_variant_id="bv_live", body_text=body, span_start=0, span_end=len(body)),
    ]
    provenance = [
        _provenance("p1", "c1_declared", "sv_decl", "r1", raw_sha, "https://example.test/1"),
        _provenance("p2", "c2_event_only", "sv_evt", "r2", raw_sha, "https://example.test/2"),
        _provenance("p3", "c3_replay_req", "sv_rpl", "r3", raw_sha, "https://example.test/3"),
        _provenance("p4", "c4_live_crawl", "sv_live", "r4", raw_sha, "https://example.test/4"),
    ]
    source_versions = [
        {
            "source_version_id": "sv_decl",
            "body_variant_id": "bv_decl",
            "source_url": "https://example.test/1",
            "raw_blob_sha256": raw_sha,
            "body_sha256": body_sha,
            "clean_text": body,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "published_at_declared": "2025-01-10T00:00:00+07:00",
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
        {
            "source_version_id": "sv_evt",
            "body_variant_id": "bv_evt",
            "source_url": "https://example.test/2",
            "raw_blob_sha256": raw_sha,
            "body_sha256": body_sha,
            "clean_text": body,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "published_at_declared": None,
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
        {
            "source_version_id": "sv_rpl",
            "body_variant_id": "bv_rpl",
            "source_url": "https://example.test/3",
            "raw_blob_sha256": raw_sha,
            "body_sha256": body_sha,
            "clean_text": body,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "replay_requested_at": "2025-06-01T00:00:00+00:00",
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
        {
            "source_version_id": "sv_live",
            "body_variant_id": "bv_live",
            "source_url": "https://example.test/4",
            "raw_blob_sha256": raw_sha,
            "body_sha256": body_sha,
            "clean_text": body,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
    ]

    run_dir = tmp_path / "run_unverified"
    summary = run_stage410_temporal_normalization(
        run_dir,
        run_id="run_unverified",
        claims=claims,
        claim_provenance=provenance,
        source_versions=source_versions,
        observation_proofs=[],
        temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )
    assert summary["input_claim_count"] == 4
    assert summary["verified_claim_count"] == 0
    assert summary["unverified_claim_count"] == 4

    ct_rows = {r["claim_id"]: r for r in pq.read_table(run_dir / "claims_temporal.parquet").to_pylist()}
    etp_rows = {r["claim_id"]: r for r in pq.read_table(run_dir / "evidence_time_provenance.parquet").to_pylist()}
    assert set(ct_rows) == {"c1_declared", "c2_event_only", "c3_replay_req", "c4_live_crawl"}
    assert set(etp_rows) == set(ct_rows)
    for cid, row in ct_rows.items():
        assert row["evidence_observed_at"] is None
        assert row["evidence_time_basis"] == BASIS_UNVERIFIED
        assert row["evidence_time_confidence"] is None
        assert row["temporal_eligible"] is False
        assert row["temporal_reason_code"]
        assert etp_rows[cid]["observed_at"] is None
        assert etp_rows[cid]["basis"] == BASIS_UNVERIFIED
        assert etp_rows[cid]["temporal_eligible"] is False
    assert ct_rows["c1_declared"]["temporal_reason_code"] == "DECLARED_DATE_ONLY_UNVERIFIED"
    assert ct_rows["c2_event_only"]["temporal_reason_code"] == "EVENT_DATE_ONLY_UNVERIFIED"
    assert ct_rows["c3_replay_req"]["temporal_reason_code"] == "REPLAY_REQUEST_TIME_NOT_EVIDENCE"
    assert ct_rows["c4_live_crawl"]["temporal_reason_code"] == "RETRIEVED_AT_REAL_NOT_EVIDENCE"
    assert verify_stage410_artifacts(run_dir)["status"] == "PASS"


@pytest.mark.parametrize(
    "defect",
    [
        "naive_timestamp",
        "wrong_body_hash",
        "wrong_revision",
        "wrong_url",
        "replay_request_basis",
        "missing_proof_file",
        "missing_policy_confidence",
        "tampered_clean_text_bytes",
    ],
)
def test_stage410_integrity_errors_and_naive_timestamps_fail_closed(tmp_path: Path, defect: str) -> None:
    text = "Alice founded OrgX."
    body_sha = sha256_text(text)
    raw_sha = sha256_text("<html>" + text + "</html>")
    url = "https://example.test/founder"
    observed = "2025-03-01T12:00:00" if defect == "naive_timestamp" else "2025-03-01T12:00:00+00:00"
    proof_body_sha = sha256_text("DIFFERENT BODY") if defect == "wrong_body_hash" else body_sha
    proof_sv = "sv_other_revision" if defect == "wrong_revision" else "sv_1"
    proof_url = "https://example.test/other-article" if defect == "wrong_url" else url
    proof_basis = "replay_request_time" if defect == "replay_request_basis" else BASIS_WAYBACK
    policy = (
        {
            **DEFAULT_TEMPORAL_POLICY,
            "confidence_by_basis": {"public_capture": 0.92},
        }
        if defect == "missing_policy_confidence"
        else DEFAULT_TEMPORAL_POLICY
    )

    proof_payload = {
        "proof_id": "p_bad",
        "original_url": proof_url,
        "source_version_id": proof_sv,
        "content_version_id": proof_sv,
        "body_sha256": proof_body_sha,
        "basis": proof_basis,
        "observed_at": observed,
    }
    proof_path, proof_sha = _write_proof_file(tmp_path / "proofs", "p_bad.json", proof_payload)
    if defect == "missing_proof_file":
        Path(proof_path).unlink()

    with pytest.raises((ContractError, RebuildBlocked)):
        run_stage410_temporal_normalization(
            tmp_path / f"run_{defect}",
            run_id=f"run_{defect}",
            claims=[_claim("c_1", body_variant_id="bv_1", body_text=text, span_start=0, span_end=len(text))],
            claim_provenance=[_provenance("prov_1", "c_1", "sv_1", "ret_1", raw_sha, url)],
            source_versions=[
                {
                    "source_version_id": "sv_1",
                    "body_variant_id": "bv_1",
                    "source_url": url,
                    "raw_blob_sha256": raw_sha,
                    "body_sha256": body_sha,
                    "clean_text": "Tampered bytes!" if defect == "tampered_clean_text_bytes" else text,
                    "normalization_version": IDENTITY_NORMALIZATION_VERSION,
                    "retrieved_at_real": "2025-09-01T00:00:00+00:00",
                }
            ],
            observation_proofs=[
                {
                    **proof_payload,
                    "proof_path": proof_path,
                    "proof_sha256": proof_sha,
                }
            ],
            temporal_policy=policy,
        )


def test_stage410_partial_version_proof_same_url_only_verifies_covered_claim(tmp_path: Path) -> None:
    """Same URL lineage: old capture proves c_old only; claim c_added_later added in unverified edit stays null."""
    url = "https://example.test/evolving-article"
    text_v1 = "Alice is CEO of OrgX."
    text_v2 = "Alice is CEO of OrgX. Bob joined OrgX later."
    sha_v1 = sha256_text(text_v1)
    sha_v2 = sha256_text(text_v2)
    raw_v1 = sha256_text("<html>" + text_v1 + "</html>")
    raw_v2 = sha256_text("<html>" + text_v2 + "</html>")
    span_bob_start = text_v2.index("Bob joined")
    span_bob_end = len(text_v2)

    proof_path, proof_sha = _write_proof_file(
        tmp_path / "proofs",
        "p_v1.json",
        {
            "proof_id": "proof_v1",
            "original_url": url,
            "source_version_id": "sv_v1",
            "content_version_id": "sv_v1",
            "body_sha256": sha_v1,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-01T00:00:00+00:00",
        },
    )
    claims = [
        _claim("c_old", body_variant_id="bv_v1", body_text=text_v1, span_start=0, span_end=len(text_v1)),
        _claim(
            "c_added_later",
            body_variant_id="bv_v2",
            body_text=text_v2,
            span_start=span_bob_start,
            span_end=span_bob_end,
            relation_name="works_at",
            org_role=None,
        ),
    ]
    provenance = [
        _provenance("prov_old", "c_old", "sv_v1", "ret_1", raw_v1, url),
        _provenance("prov_new", "c_added_later", "sv_v2", "ret_2", raw_v2, url),
    ]
    source_versions = [
        {
            "source_version_id": "sv_v1",
            "body_variant_id": "bv_v1",
            "source_url": url,
            "raw_blob_sha256": raw_v1,
            "body_sha256": sha_v1,
            "clean_text": text_v1,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
        {
            "source_version_id": "sv_v2",
            "body_variant_id": "bv_v2",
            "source_url": url,
            "raw_blob_sha256": raw_v2,
            "body_sha256": sha_v2,
            "clean_text": text_v2,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
    ]
    proofs = [
        {
            "proof_id": "proof_v1",
            "proof_path": proof_path,
            "proof_sha256": proof_sha,
            "original_url": url,
            "source_version_id": "sv_v1",
            "content_version_id": "sv_v1",
            "body_sha256": sha_v1,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-01T00:00:00+00:00",
        }
    ]

    run_dir = tmp_path / "run_partial"
    summary = run_stage410_temporal_normalization(
        run_dir,
        run_id="run_partial",
        claims=claims,
        claim_provenance=provenance,
        source_versions=source_versions,
        observation_proofs=proofs,
        temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )
    assert summary["verified_claim_count"] == 1
    assert summary["unverified_claim_count"] == 1
    rows = {r["claim_id"]: r for r in pq.read_table(run_dir / "claims_temporal.parquet").to_pylist()}
    assert rows["c_old"]["evidence_observed_at"] == "2025-03-01T00:00:00+00:00"
    assert rows["c_old"]["source_version_id"] == "sv_v1"
    assert rows["c_added_later"]["evidence_observed_at"] is None
    assert rows["c_added_later"]["evidence_time_basis"] == BASIS_UNVERIFIED
    assert rows["c_added_later"]["temporal_eligible"] is False
    assert rows["c_added_later"]["temporal_reason_code"] == "CLAIM_ABSENT_IN_VERIFIED_CAPTURE"


def test_stage410_multipath_determinism_hash_binding_and_verifier_tamper_detection(tmp_path: Path) -> None:
    text = "Alice leads OrgX."
    body_sha = sha256_text(text)
    raw_sha1 = sha256_text("<html>1:" + text + "</html>")
    raw_sha2 = sha256_text("<html>2:" + text + "</html>")
    url1 = "https://example.test/story-a"
    url2 = "https://mirror.test/story-a"
    p_early_path, p_early_sha = _write_proof_file(
        tmp_path / "proofs",
        "p_early.json",
        {
            "proof_id": "proof_early",
            "original_url": url1,
            "source_version_id": "sv_m1",
            "content_version_id": "sv_m1",
            "body_sha256": body_sha,
            "basis": "public_capture",
            "observed_at": "2025-03-05T08:00:00+00:00",
        },
    )
    p_late_path, p_late_sha = _write_proof_file(
        tmp_path / "proofs",
        "p_late.json",
        {
            "proof_id": "proof_late",
            "original_url": url2,
            "source_version_id": "sv_m2",
            "content_version_id": "sv_m2",
            "body_sha256": body_sha,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-10T08:00:00+00:00",
        },
    )
    claims = [
        _claim("c_multi", body_variant_id="bv_m1", body_text=text, span_start=0, span_end=len(text)),
        _claim("c_unproven", body_variant_id="bv_u1", body_text=text, span_start=0, span_end=len(text)),
    ]
    provenance = [
        _provenance("prov_late", "c_multi", "sv_m2", "ret_2", raw_sha2, url2),
        _provenance("prov_early", "c_multi", "sv_m1", "ret_1", raw_sha1, url1),
        _provenance("prov_u", "c_unproven", "sv_u1", "ret_u", sha256_text("u"), "https://example.test/u"),
    ]
    source_versions = [
        {
            "source_version_id": "sv_m1",
            "body_variant_id": "bv_m1",
            "source_url": url1,
            "raw_blob_sha256": raw_sha1,
            "body_sha256": body_sha,
            "clean_text": text,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
        {
            "source_version_id": "sv_m2",
            "body_variant_id": "bv_m1",
            "source_url": url2,
            "raw_blob_sha256": raw_sha2,
            "body_sha256": body_sha,
            "clean_text": text,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
        {
            "source_version_id": "sv_u1",
            "body_variant_id": "bv_u1",
            "source_url": "https://example.test/u",
            "raw_blob_sha256": sha256_text("u"),
            "body_sha256": body_sha,
            "clean_text": text,
            "normalization_version": IDENTITY_NORMALIZATION_VERSION,
            "retrieved_at_real": "2025-09-01T00:00:00+00:00",
        },
    ]
    proofs = [
        {
            "proof_id": "proof_late",
            "proof_path": p_late_path,
            "proof_sha256": p_late_sha,
            "original_url": url2,
            "source_version_id": "sv_m2",
            "content_version_id": "sv_m2",
            "body_sha256": body_sha,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-10T08:00:00+00:00",
        },
        {
            "proof_id": "proof_early",
            "proof_path": p_early_path,
            "proof_sha256": p_early_sha,
            "original_url": url1,
            "source_version_id": "sv_m1",
            "content_version_id": "sv_m1",
            "body_sha256": body_sha,
            "basis": "public_capture",
            "observed_at": "2025-03-05T08:00:00+00:00",
        },
    ]

    run_a = tmp_path / "run_a"
    run_b = tmp_path / "run_b"
    sum_a = run_stage410_temporal_normalization(
        run_a, run_id="det_run", claims=claims, claim_provenance=provenance,
        source_versions=source_versions, observation_proofs=proofs, temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )
    sum_b = run_stage410_temporal_normalization(
        run_b, run_id="det_run", claims=list(reversed(claims)), claim_provenance=list(reversed(provenance)),
        source_versions=list(reversed(source_versions)), observation_proofs=list(reversed(proofs)),
        temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )

    for fname in ("claims_temporal.parquet", "evidence_time_provenance.parquet", "temporal_extraction_audit.csv"):
        assert sha256_file(run_a / fname) == sha256_file(run_b / fname)
    assert sum_a["input_claims_sha256"] == sum_b["input_claims_sha256"]
    assert sum_a["temporal_policy_sha256"] == sum_b["temporal_policy_sha256"]

    # Reviewer traceability by claim_id
    trace_multi = lookup_claim_temporal_trace(run_a, "c_multi")
    assert trace_multi["winning_provenance_id"] == "prov_early"
    assert trace_multi["source_version_id"] == "sv_m1"
    assert trace_multi["observed_at"] == "2025-03-05T08:00:00+00:00"
    assert trace_multi["candidate_provenance_count"] == 2
    assert trace_multi["verified_candidate_count"] == 2

    trace_unproven = lookup_claim_temporal_trace(run_a, "c_unproven")
    assert trace_unproven["observed_at"] is None
    assert trace_unproven["basis"] == BASIS_UNVERIFIED
    assert trace_unproven["reason_code"] == "RETRIEVED_AT_REAL_NOT_EVIDENCE"

    # CSV and Parquet preserve all input claims 1-to-1 and share manifest hashes
    with (run_a / "temporal_extraction_audit.csv").open("r", encoding="utf-8", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    assert [r["claim_id"] for r in csv_rows] == ["c_multi", "c_unproven"]
    ct_list = pq.read_table(run_a / "claims_temporal.parquet").to_pylist()
    etp_list = pq.read_table(run_a / "evidence_time_provenance.parquet").to_pylist()
    assert validate_foreign_keys({"claims_temporal": ct_list, "evidence_time_provenance": etp_list}) == []

    verification = verify_stage410_artifacts(run_a)
    assert verification["status"] == "PASS"

    # Artifact integrity check: corrupting proof file hash or claiming verified when proof missing halts!
    Path(p_early_path).write_text('{"tampered": true}\n', encoding="utf-8")
    with pytest.raises(RebuildBlocked, match="proof_sha256|hash"):
        verify_stage410_artifacts(run_a)

    # Validate v4 review candidate includes Q2(a) claims_temporal + nullable proof evidence_time_provenance.
    import yaml
    from scripts.prepare_m1_acceptance_package import prepare

    v4_manifest = prepare(ROOT, tmp_path / "pkg_v4_stage410", package_version="m1-acceptance-design-v4")
    assert "c3_q2_stage410_temporal_evidence_approval_20261130" in v4_manifest["approved_decisions"]
    v4_schema = yaml.safe_load((tmp_path / "pkg_v4_stage410" / "schema_1_1_candidate.yaml").read_text(encoding="utf-8"))
    assert "claims_temporal" in v4_schema
    assert v4_schema["claims_temporal"]["columns"]["evidence_observed_at"]["nullable"] is True
    assert v4_schema["evidence_time_provenance"]["columns"]["observed_at"]["nullable"] is True


def test_stage410_unified_fixture_counts_and_hash_verification(tmp_path: Path) -> None:
    """7-claim fixture verifying exact counts (2 verified, 5 unverified by distinct reason) & hashes."""
    t_v1 = "Alice became CEO of OrgX on 2025-01-01."
    t_v2 = t_v1 + " Bob joined OrgX later."
    t_decl = "OrgY launched ProductZ."
    p1_path, p1_sha = _write_proof_file(
        tmp_path / "proofs",
        "p1.json",
        {
            "proof_id": "pr_0103",
            "original_url": "https://example.test/a",
            "source_version_id": "sv_v1",
            "content_version_id": "sv_v1",
            "body_sha256": sha256_text(t_v1),
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-01T12:00:00+00:00",
        },
    )
    p2_path, p2_sha = _write_proof_file(
        tmp_path / "proofs",
        "p2.json",
        {
            "proof_id": "pr_m1",
            "original_url": "https://example.test/m1",
            "source_version_id": "sv_m1",
            "content_version_id": "sv_m1",
            "body_sha256": sha256_text(t_decl),
            "basis": "public_capture",
            "observed_at": "2025-03-05T08:00:00+00:00",
        },
    )
    p3_path, p3_sha = _write_proof_file(
        tmp_path / "proofs",
        "p3.json",
        {
            "proof_id": "pr_m2",
            "original_url": "https://example.test/m2",
            "source_version_id": "sv_m2",
            "content_version_id": "sv_m2",
            "body_sha256": sha256_text(t_decl),
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-10T08:00:00+00:00",
        },
    )
    claims = [
        _claim("c1_ceo_0101", body_variant_id="bv_v1", body_text=t_v1, span_start=0, span_end=len(t_v1), valid_from_extracted="2025-01-01T00:00:00+00:00"),
        _claim("c2_absent_in_v1", body_variant_id="bv_v2", body_text=t_v2, span_start=len(t_v1) + 1, span_end=len(t_v2), relation_name="works_at", org_role=None),
        _claim("c3_declared_only", body_variant_id="bv_decl", body_text=t_decl, span_start=0, span_end=len(t_decl), valid_from_extracted="2025-01-10T00:00:00+00:00", relation_name="released_by", org_role=None),
        _claim("c4_event_only", body_variant_id="bv_evt", body_text=t_decl, span_start=0, span_end=len(t_decl), valid_from_extracted="2025-01-05T00:00:00+00:00", relation_name="released_by", org_role=None),
        _claim("c5_replay_req", body_variant_id="bv_rpl", body_text=t_decl, span_start=0, span_end=len(t_decl), relation_name="released_by", org_role=None),
        _claim("c6_live_only", body_variant_id="bv_live", body_text=t_decl, span_start=0, span_end=len(t_decl), relation_name="released_by", org_role=None),
        _claim("c7_multipath", body_variant_id="bv_m1", body_text=t_decl, span_start=0, span_end=len(t_decl), relation_name="released_by", org_role=None),
    ]
    provenance = [
        _provenance("pr1", "c1_ceo_0101", "sv_v1", "ret1", sha256_text("h1"), "https://example.test/a"),
        _provenance("pr2", "c2_absent_in_v1", "sv_v2", "ret2", sha256_text("h2"), "https://example.test/a"),
        _provenance("pr3", "c3_declared_only", "sv_decl", "ret3", sha256_text("h3"), "https://example.test/d"),
        _provenance("pr4", "c4_event_only", "sv_evt", "ret4", sha256_text("h4"), "https://example.test/e"),
        _provenance("pr5", "c5_replay_req", "sv_rpl", "ret5", sha256_text("h5"), "https://example.test/r"),
        _provenance("pr6", "c6_live_only", "sv_live", "ret6", sha256_text("h6"), "https://example.test/l"),
        _provenance("pr7b", "c7_multipath", "sv_m2", "ret7b", sha256_text("h7b"), "https://example.test/m2"),
        _provenance("pr7a", "c7_multipath", "sv_m1", "ret7a", sha256_text("h7a"), "https://example.test/m1"),
    ]
    svs = [
        {"source_version_id": "sv_v1", "body_variant_id": "bv_v1", "source_url": "https://example.test/a", "raw_blob_sha256": sha256_text("h1"), "body_sha256": sha256_text(t_v1), "clean_text": t_v1, "normalization_version": IDENTITY_NORMALIZATION_VERSION, "retrieved_at_real": "2025-09-01T08:00:00+00:00"},
        {"source_version_id": "sv_v2", "body_variant_id": "bv_v2", "source_url": "https://example.test/a", "raw_blob_sha256": sha256_text("h2"), "body_sha256": sha256_text(t_v2), "clean_text": t_v2, "normalization_version": IDENTITY_NORMALIZATION_VERSION, "retrieved_at_real": "2025-09-01T08:00:00+00:00"},
        {"source_version_id": "sv_decl", "body_variant_id": "bv_decl", "source_url": "https://example.test/d", "raw_blob_sha256": sha256_text("h3"), "body_sha256": sha256_text(t_decl), "clean_text": t_decl, "normalization_version": IDENTITY_NORMALIZATION_VERSION, "published_at_declared": "2025-01-10T00:00:00+07:00", "retrieved_at_real": "2025-09-01T08:00:00+00:00"},
        {"source_version_id": "sv_evt", "body_variant_id": "bv_evt", "source_url": "https://example.test/e", "raw_blob_sha256": sha256_text("h4"), "body_sha256": sha256_text(t_decl), "clean_text": t_decl, "normalization_version": IDENTITY_NORMALIZATION_VERSION, "retrieved_at_real": "2025-09-01T08:00:00+00:00"},
        {"source_version_id": "sv_rpl", "body_variant_id": "bv_rpl", "source_url": "https://example.test/r", "raw_blob_sha256": sha256_text("h5"), "body_sha256": sha256_text(t_decl), "clean_text": t_decl, "normalization_version": IDENTITY_NORMALIZATION_VERSION, "replay_requested_at": "2025-06-01T00:00:00+00:00", "retrieved_at_real": "2025-09-01T08:00:00+00:00"},
        {"source_version_id": "sv_live", "body_variant_id": "bv_live", "source_url": "https://example.test/l", "raw_blob_sha256": sha256_text("h6"), "body_sha256": sha256_text(t_decl), "clean_text": t_decl, "normalization_version": IDENTITY_NORMALIZATION_VERSION, "retrieved_at_real": "2025-09-01T08:00:00+00:00"},
        {"source_version_id": "sv_m1", "body_variant_id": "bv_m1", "source_url": "https://example.test/m1", "raw_blob_sha256": sha256_text("h7a"), "body_sha256": sha256_text(t_decl), "clean_text": t_decl, "normalization_version": IDENTITY_NORMALIZATION_VERSION, "retrieved_at_real": "2025-09-01T08:00:00+00:00"},
        {"source_version_id": "sv_m2", "body_variant_id": "bv_m1", "source_url": "https://example.test/m2", "raw_blob_sha256": sha256_text("h7b"), "body_sha256": sha256_text(t_decl), "clean_text": t_decl, "normalization_version": IDENTITY_NORMALIZATION_VERSION, "retrieved_at_real": "2025-09-01T08:00:00+00:00"},
    ]
    proofs = [
        {"proof_id": "pr_0103", "proof_path": p1_path, "proof_sha256": p1_sha, "original_url": "https://example.test/a", "source_version_id": "sv_v1", "content_version_id": "sv_v1", "body_sha256": sha256_text(t_v1), "basis": BASIS_WAYBACK, "observed_at": "2025-03-01T12:00:00+00:00"},
        {"proof_id": "pr_m1", "proof_path": p2_path, "proof_sha256": p2_sha, "original_url": "https://example.test/m1", "source_version_id": "sv_m1", "content_version_id": "sv_m1", "body_sha256": sha256_text(t_decl), "basis": "public_capture", "observed_at": "2025-03-05T08:00:00+00:00"},
        {"proof_id": "pr_m2", "proof_path": p3_path, "proof_sha256": p3_sha, "original_url": "https://example.test/m2", "source_version_id": "sv_m2", "content_version_id": "sv_m2", "body_sha256": sha256_text(t_decl), "basis": BASIS_WAYBACK, "observed_at": "2025-03-10T08:00:00+00:00"},
    ]
    summary = run_stage410_temporal_normalization(
        tmp_path / "run_unified",
        run_id="unified_stage410",
        claims=claims,
        claim_provenance=provenance,
        source_versions=svs,
        observation_proofs=proofs,
        temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )
    assert summary["input_claim_count"] == 7
    assert summary["verified_claim_count"] == 2
    assert summary["unverified_claim_count"] == 5
    assert summary["unverified_by_reason"] == {
        "CLAIM_ABSENT_IN_VERIFIED_CAPTURE": 1,
        "DECLARED_DATE_ONLY_UNVERIFIED": 1,
        "EVENT_DATE_ONLY_UNVERIFIED": 1,
        "REPLAY_REQUEST_TIME_NOT_EVIDENCE": 1,
        "RETRIEVED_AT_REAL_NOT_EVIDENCE": 1,
    }
    verified = verify_stage410_artifacts(tmp_path / "run_unified")
    assert verified["status"] == "PASS"
    assert verified["artifacts"] == summary["artifacts"]


@pytest.mark.parametrize("variant", ["missing_clean_text", "missing_evidence_text_hash"])
def test_s410_01_repro_missing_clean_text_and_missing_evidence_text_hash(
    tmp_path: Path, variant: str
) -> None:
    """S410-01 RED: missing clean_text or missing evidence_text_hash must NEVER grant observed_at."""
    text = "Alice became CEO of OrgX on 2025-01-01."
    body_sha = sha256_text(text)
    raw_sha = sha256_text("<html>" + text + "</html>")
    url = "https://example.test/s410-repro"
    proof_payload = {
        "proof_id": "proof_s410_valid",
        "original_url": url,
        "source_version_id": "sv_valid",
        "content_version_id": "sv_valid",
        "body_sha256": body_sha,
        "basis": BASIS_WAYBACK,
        "observed_at": "2025-03-01T12:00:00+00:00",
    }
    proof_path, proof_sha = _write_proof_file(tmp_path / "proofs", "p_s410.json", proof_payload)

    claim = _claim(
        "c_s410",
        body_variant_id="bv_valid",
        body_text=text,
        span_start=0,
        span_end=len(text),
    )
    if variant == "missing_evidence_text_hash":
        claim["evidence_text_hash"] = None

    sv = {
        "source_version_id": "sv_valid",
        "body_variant_id": "bv_valid",
        "source_url": url,
        "raw_blob_sha256": raw_sha,
        "body_sha256": body_sha,
        "normalization_version": IDENTITY_NORMALIZATION_VERSION,
        "retrieved_at_real": "2025-09-01T00:00:00+00:00",
    }
    if variant == "missing_evidence_text_hash":
        sv["clean_text"] = text

    run_dir = tmp_path / f"run_{variant}"
    summary = run_stage410_temporal_normalization(
        run_dir,
        run_id=f"run_{variant}",
        claims=[claim],
        claim_provenance=[_provenance("prov_s410", "c_s410", "sv_valid", "ret_s410", raw_sha, url)],
        source_versions=[sv],
        observation_proofs=[{**proof_payload, "proof_path": proof_path, "proof_sha256": proof_sha}],
        temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )
    assert summary["input_claim_count"] == 1
    assert summary["verified_claim_count"] == 0
    assert summary["unverified_claim_count"] == 1

    ct_rows = pq.read_table(run_dir / "claims_temporal.parquet").to_pylist()
    etp_rows = pq.read_table(run_dir / "evidence_time_provenance.parquet").to_pylist()
    assert len(ct_rows) == 1
    assert len(etp_rows) == 1
    ct = ct_rows[0]
    etp = etp_rows[0]
    assert ct["claim_id"] == "c_s410"
    assert ct["evidence_observed_at"] is None
    assert ct["evidence_time_basis"] == BASIS_UNVERIFIED
    assert ct["evidence_time_confidence"] is None
    assert ct["temporal_eligible"] is False
    expected_reason = "CLEAN_TEXT_UNAVAILABLE" if variant == "missing_clean_text" else "MISSING_EVIDENCE_TEXT_HASH"
    assert ct["temporal_reason_code"] == expected_reason
    assert etp["observed_at"] is None
    assert etp["basis"] == BASIS_UNVERIFIED
    assert etp["temporal_eligible"] is False
    assert etp["reason_code"] == expected_reason


@pytest.mark.parametrize("march_defect", ["missing_clean_text", "span_hash_mismatch"])
def test_s410_01_prefers_later_verified_span_capture_and_verifier_rejects_march_misbinding(
    tmp_path: Path, march_defect: str
) -> None:
    """Same URL captured 01/03 (no claim span proof) and 01/04 (span verified) -> takes 01/04, excludes on 15/03."""
    from kg_pipeline.contracts import validate_rows
    from kg_pipeline.hashing import sha256_json
    from kg_pipeline.storage import write_json_immutable

    url = "https://example.test/policy-evolution"
    apr_text = "Header. Alice became CEO of OrgX on 2025-01-01."
    mar_text = "Header only. No leadership claim yet."
    span_start = apr_text.index("Alice became")
    span_end = len(apr_text)

    apr_body_sha = sha256_text(apr_text)
    mar_body_sha = sha256_text(mar_text) if march_defect == "span_hash_mismatch" else sha256_text("Archived bytes mar01")
    raw_mar = sha256_text("<html>mar01</html>")
    raw_apr = sha256_text("<html>apr01</html>")

    p_mar_path, p_mar_sha = _write_proof_file(
        tmp_path / "proofs",
        "p_mar.json",
        {
            "proof_id": "proof_mar01",
            "original_url": url,
            "source_version_id": "sv_mar01",
            "content_version_id": "sv_mar01",
            "body_sha256": mar_body_sha,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-01T00:00:00+00:00",
        },
    )
    p_apr_path, p_apr_sha = _write_proof_file(
        tmp_path / "proofs",
        "p_apr.json",
        {
            "proof_id": "proof_apr01",
            "original_url": url,
            "source_version_id": "sv_apr01",
            "content_version_id": "sv_apr01",
            "body_sha256": apr_body_sha,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-04-01T00:00:00+00:00",
        },
    )

    claims = [
        _claim(
            "c_policy",
            body_variant_id="bv_apr01",
            body_text=apr_text,
            span_start=span_start,
            span_end=span_end,
            valid_from_extracted="2025-01-01T00:00:00+00:00",
        )
    ]
    provenance = [
        _provenance("prov_mar", "c_policy", "sv_mar01", "ret_mar", raw_mar, url),
        _provenance("prov_apr", "c_policy", "sv_apr01", "ret_apr", raw_apr, url),
    ]
    sv_mar = {
        "source_version_id": "sv_mar01",
        "body_variant_id": "bv_apr01",
        "source_url": url,
        "raw_blob_sha256": raw_mar,
        "body_sha256": mar_body_sha,
        "normalization_version": IDENTITY_NORMALIZATION_VERSION,
        "retrieved_at_real": "2025-09-01T00:00:00+00:00",
    }
    if march_defect == "span_hash_mismatch":
        sv_mar["clean_text"] = mar_text
    sv_apr = {
        "source_version_id": "sv_apr01",
        "body_variant_id": "bv_apr01",
        "source_url": url,
        "raw_blob_sha256": raw_apr,
        "body_sha256": apr_body_sha,
        "clean_text": apr_text,
        "normalization_version": IDENTITY_NORMALIZATION_VERSION,
        "retrieved_at_real": "2025-09-01T00:00:00+00:00",
    }
    proofs = [
        {
            "proof_id": "proof_mar01",
            "proof_path": p_mar_path,
            "proof_sha256": p_mar_sha,
            "original_url": url,
            "source_version_id": "sv_mar01",
            "content_version_id": "sv_mar01",
            "body_sha256": mar_body_sha,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-03-01T00:00:00+00:00",
        },
        {
            "proof_id": "proof_apr01",
            "proof_path": p_apr_path,
            "proof_sha256": p_apr_sha,
            "original_url": url,
            "source_version_id": "sv_apr01",
            "content_version_id": "sv_apr01",
            "body_sha256": apr_body_sha,
            "basis": BASIS_WAYBACK,
            "observed_at": "2025-04-01T00:00:00+00:00",
        },
    ]

    run_dir = tmp_path / f"run_two_ver_{march_defect}"
    summary = run_stage410_temporal_normalization(
        run_dir,
        run_id="two_ver_run",
        claims=claims,
        claim_provenance=provenance,
        source_versions=[sv_mar, sv_apr],
        observation_proofs=proofs,
        temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )
    assert summary["verified_claim_count"] == 1

    ct_row = pq.read_table(run_dir / "claims_temporal.parquet").to_pylist()[0]
    etp_row = pq.read_table(run_dir / "evidence_time_provenance.parquet").to_pylist()[0]
    assert ct_row["evidence_observed_at"] == "2025-04-01T00:00:00+00:00"
    assert etp_row["source_version_id"] == "sv_apr01"
    assert etp_row["winning_provenance_id"] == "prov_apr"

    # Snapshot at 15/03 excludes the claim; snapshot at 02/04 includes it.
    obs_dt = datetime.fromisoformat(ct_row["evidence_observed_at"])
    fv = FactVersion(
        fact_version_id="fv_policy",
        logical_fact_id="lf_policy",
        subject_id="ent_alice",
        relation_id="is_CEO_of",
        object_id="ent_orgx",
        valid_from=datetime.fromisoformat(ct_row["valid_from"]),
        valid_to=None,
        evidence_observed_at=obs_dt,
        ingested_at_real=datetime(2025, 9, 1, 0, 0, tzinfo=UTC),
        supersedes_version_id=None,
        revision_type="creation",
        source_id="vnexpress_sohoa",
        source_url=url,
        evidence_span_start=span_start,
        evidence_span_end=span_end,
        evidence_text_hash=claims[0]["evidence_text_hash"],
        extractor_version="v2",
        entity_map_version="map-v2",
        adjudication_status="REVIEWER_ACCEPTED",
        supporting_claim_ids=("c_policy",),
        org_role="CEO",
        role_qualifier="REGULAR",
        ontology_version="2.0",
        assertion_status="ASSERTED",
    )
    mappings = [
        EntityMappingVersion("m_a", "Alice", "ent_alice", datetime(2025, 1, 1, tzinfo=UTC), "map-v2"),
        EntityMappingVersion("m_o", "OrgX", "ent_orgx", datetime(2025, 1, 1, tzinfo=UTC), "map-v2"),
    ]
    edges_mar15, _, excl_mar15 = build_snapshot_edges_and_support(
        [fv],
        cutoff=datetime(2025, 3, 15, 0, 0, tzinfo=UTC),
        entity_mappings=mappings,
        provenance_map={"fv_policy": [provenance[1]]},
        accepted_at_by_fact_id={"fv_policy": obs_dt},
        require_accepted_clock=True,
        ontology_version="2.0",
    )
    assert edges_mar15 == []
    assert [e.reason_code for e in excl_mar15] == ["FUTURE_EVIDENCE_OBSERVED_AT"]

    edges_apr02, _, _ = build_snapshot_edges_and_support(
        [fv],
        cutoff=datetime(2025, 4, 2, 0, 0, tzinfo=UTC),
        entity_mappings=mappings,
        provenance_map={"fv_policy": [provenance[1]]},
        accepted_at_by_fact_id={"fv_policy": obs_dt},
        require_accepted_clock=True,
        ontology_version="2.0",
    )
    assert len(edges_apr02) == 1

    # Independent verifier passes on the honest April output.
    assert verify_stage410_artifacts(run_dir, claims=claims, source_versions=[sv_mar, sv_apr])["status"] == "PASS"

    # Deterministic rebuild across permuted inputs yields identical SHA-256 for all 3 artifacts.
    run_dir_perm = tmp_path / f"run_two_ver_perm_{march_defect}"
    run_stage410_temporal_normalization(
        run_dir_perm,
        run_id="two_ver_run",
        claims=list(reversed(claims)),
        claim_provenance=list(reversed(provenance)),
        source_versions=[sv_apr, sv_mar],
        observation_proofs=list(reversed(proofs)),
        temporal_policy=DEFAULT_TEMPORAL_POLICY,
    )
    for fname in ("claims_temporal.parquet", "evidence_time_provenance.parquet", "temporal_extraction_audit.csv"):
        assert sha256_file(run_dir / fname) == sha256_file(run_dir_perm / fname)

    # Independent verifier MUST reject a forged artifact that binds c_policy to March sv_mar01 (01/03).
    forged_dir = tmp_path / f"run_forged_march_{march_defect}"
    forged_dir.mkdir(parents=True, exist_ok=True)
    forged_ct = {
        **ct_row,
        "provenance_id": "prov_mar",
        "source_version_id": "sv_mar01",
        "retrieval_id": "ret_mar",
        "body_sha256": mar_body_sha,
        "evidence_observed_at": "2025-03-01T00:00:00+00:00",
        "proof_ref": p_mar_path,
    }
    forged_etp = {
        **etp_row,
        "winning_provenance_id": "prov_mar",
        "source_version_id": "sv_mar01",
        "retrieval_id": "ret_mar",
        "proof_id": "proof_mar01",
        "proof_path": p_mar_path,
        "proof_sha256": p_mar_sha,
        "observed_at": "2025-03-01T00:00:00+00:00",
        "body_sha256": mar_body_sha,
    }
    from kg_pipeline.storage import write_parquet_immutable
    from kg_pipeline.temporal_normalization import AUDIT_CSV_FIELDS

    validate_rows("claims_temporal", [forged_ct])
    validate_rows("evidence_time_provenance", [forged_etp])
    write_parquet_immutable(forged_dir / "claims_temporal.parquet", "claims_temporal", [forged_ct])
    write_parquet_immutable(forged_dir / "evidence_time_provenance.parquet", "evidence_time_provenance", [forged_etp])
    with (forged_dir / "temporal_extraction_audit.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=AUDIT_CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerow({
            "run_id": forged_ct["run_id"],
            "claim_id": "c_policy",
            "temporal_eligible": "true",
            "evidence_observed_at": "2025-03-01T00:00:00+00:00",
            "evidence_time_basis": BASIS_WAYBACK,
            "evidence_time_confidence": f"{forged_ct['evidence_time_confidence']:.6f}",
            "temporal_reason_code": "VERIFIED_OBSERVATION_TIME",
            "winning_provenance_id": "prov_mar",
            "source_version_id": "sv_mar01",
            "retrieval_id": "ret_mar",
            "proof_id": "proof_mar01",
            "proof_path": p_mar_path,
            "proof_sha256": p_mar_sha,
            "body_sha256": mar_body_sha,
            "candidate_provenance_count": str(forged_etp["candidate_provenance_count"]),
            "verified_candidate_count": str(forged_etp["verified_candidate_count"]),
            "temporal_rule_version": forged_ct["temporal_rule_version"],
            "temporal_policy_sha256": forged_ct["temporal_policy_sha256"],
            "input_claims_sha256": forged_ct["input_claims_sha256"],
        })
    manifest = json.loads((run_dir / "temporal_normalization_manifest.json").read_text(encoding="utf-8"))
    forged_semantic = {
        **{k: v for k, v in manifest.items() if k not in {"created_at_real", "semantic_sha256"}},
        "artifacts": {
            "claims_temporal.parquet": {"sha256": sha256_file(forged_dir / "claims_temporal.parquet"), "row_count": 1},
            "evidence_time_provenance.parquet": {"sha256": sha256_file(forged_dir / "evidence_time_provenance.parquet"), "row_count": 1},
            "temporal_extraction_audit.csv": {"sha256": sha256_file(forged_dir / "temporal_extraction_audit.csv"), "row_count": 1},
        },
    }
    write_json_immutable(
        forged_dir / "temporal_normalization_manifest.json",
        {**forged_semantic, "created_at_real": manifest["created_at_real"], "semantic_sha256": sha256_json(forged_semantic)},
    )
    with pytest.raises(RebuildBlocked, match="March|sv_mar01|span|clean_text|CLAIM_ABSENT|evidence_text_hash|CLEAN_TEXT"):
        verify_stage410_artifacts(forged_dir, claims=claims, source_versions=[sv_mar, sv_apr])
