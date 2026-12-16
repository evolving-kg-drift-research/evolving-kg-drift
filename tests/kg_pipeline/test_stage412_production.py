"""Regression and contract tests for isolated Stage 4.12 FactVersion Store runner (D15-D18)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from kg_pipeline import stage412_production as s412
from kg_pipeline.contracts import TABLE_SCHEMAS
from kg_pipeline.entity_map_v2 import ENTITY_MAP_VERSION, canonical_key, entity_id_v2
from kg_pipeline.hashing import sha256_file, sha256_text
from temporal.schema import ContractError, EntityMappingVersion, FactVersion
from temporal.snapshot import build_snapshot_edges_and_support, resolve_entity_mapping_at_cutoff


def _make_row(
    *,
    cid: str,
    lfid: str,
    subj: str,
    rel: str,
    obj: str,
    obs: str,
    acc: str,
    rev: str = "FIRST_ASSERTION",
    stage: str | None = None,
    org_role: str | None = None,
    opt2: str = "POLICY_AUTO_ACCEPT",
    assertion_status: str = "ASSERTED",
    raw_blob: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any], tuple[str, str]]:
    s_id = entity_id_v2(canonical_key(subj))
    o_id = entity_id_v2(canonical_key(obj))
    ev_hash = sha256_text(f"quote-{cid}")
    blob = raw_blob if raw_blob is not None else sha256_text(f"html-{cid}")
    dec_id = f"adj411__{sha256_text(cid)[:12]}"
    enr = {
        "schema_version": "2.0.0",
        "decision_id": dec_id,
        "claim_id": cid,
        "body_variant_id": f"bv_{cid}",
        "source_id": "genk_ai_tech",
        "source_url": f"https://genk.vn/{cid}",
        "winning_provenance_id": sha256_text(f"prov-{cid}"),
        "source_version_id": sha256_text(f"sv-{cid}"),
        "retrieval_id": f"ret-{cid}",
        "raw_blob_sha256": blob,
        "body_sha256": sha256_text(f"body-{cid}"),
        "extractor_version": "gemini_35_flash_lite_prompt_v5",
        "cache_key": sha256_text(f"ck-{cid}"),
        "manual_decision_id": None,
        "entity_map_version": ENTITY_MAP_VERSION,
        "logical_fact_id": lfid,
        "logical_fact_id_rule_version": "logical_fact_id_v2",
        "subject_id": s_id,
        "relation_id": rel,
        "object_id": o_id,
        "option2_decision": opt2,
        "option1_decision": opt2,
        "option2_revision_candidate": rev if opt2 == "POLICY_AUTO_ACCEPT" else None,
        "option1_revision_candidate": rev if opt2 == "POLICY_AUTO_ACCEPT" else None,
        "role_scope_tier": 0,
        "role_scope_reason": "NOT_APPLICABLE",
        "object_absent_in_quote": False,
        "silent_edit_gt_24h": False,
        "event_stage_raw": stage,
        "event_stage_normalized": stage,
        "has_explicit_named_attestation": True,
        "evidence_observed_at": obs,
        "evidence_time_basis": "publisher_declared_published_at",
        "evidence_time_confidence": 0.75,
        "atomic_cutoff_utc": acc,
        "evidence_span_start": 0,
        "evidence_span_end": 18,
        "evidence_text_hash": ev_hash,
        "valid_from": None,
        "valid_to": None,
        "valid_from_inferred": False,
        "assertion_status": assertion_status,
        "org_role": org_role,
        "role_qualifier": None,
        "tenure_cycle_id": None,
        "release_edition_key": None,
        "reason": "POLICY_AUTO_ACCEPT_FIRST_ASSERTION",
    }
    dec = {
        "schema_version": "2.0.0",
        "decision_id": dec_id,
        "claim_id": cid,
        "fact_version_id": "",
        "decision_type": opt2,
        "rule_id": "c6_support_policy_v2",
        "decider": "c6_support_policy_v2+role_scope_local_v3",
        "evaluated_at_real": "2026-12-14T08:00:00+00:00",
        "reason": "POLICY_AUTO_ACCEPT_FIRST_ASSERTION",
    }
    return enr, dec, (subj, obj)


def test_d15_corroboration_no_supersede_preserves_completed_edge_and_multisource_support() -> None:
    items = [
        _make_row(cid="c1", lfid="lf_dev", subj="GPT-5", rel="developed_by", obj="OpenAI", obs="2025-05-01T08:00:00+00:00", acc="2025-05-01T16:59:59.999999+00:00", rev="FIRST_ASSERTION", stage="COMPLETED"),
        _make_row(cid="c2", lfid="lf_dev", subj="GPT-5", rel="developed_by", obj="OpenAI", obs="2025-05-05T08:00:00+00:00", acc="2025-05-05T16:59:59.999999+00:00", rev="CORROBORATION", stage="ONGOING"),
        _make_row(cid="c3", lfid="lf_rel", subj="GPT-5", rel="released_by", obj="OpenAI", obs="2025-05-02T08:00:00+00:00", acc="2025-05-02T16:59:59.999999+00:00", rev="FIRST_ASSERTION", stage="COMPLETED", org_role="PUBLISHER"),
        _make_row(cid="c4", lfid="lf_rel", subj="GPT-5", rel="released_by", obj="OpenAI", obs="2025-05-06T08:00:00+00:00", acc="2025-05-06T16:59:59.999999+00:00", rev="CORROBORATION", stage="ANNOUNCED", org_role="PUBLISHER"),
        _make_row(cid="c5", lfid="lf_wrk", subj="Bob", rel="works_at", obj="OpenAI", obs="2025-05-01T08:00:00+00:00", acc="2025-05-01T16:59:59.999999+00:00", rev="FIRST_ASSERTION"),
        _make_row(cid="c6", lfid="lf_wrk", subj="Bob", rel="works_at", obj="OpenAI", obs="2025-05-04T08:00:00+00:00", acc="2025-05-04T16:59:59.999999+00:00", rev="CORROBORATION"),
    ]
    res = s412.build_stage412_store(
        enriched_rows=[x[0] for x in items],
        decision_rows=[x[1] for x in items],
        mentions_by_claim_id={x[0]["claim_id"]: x[2] for x in items},
        ingested_at_real="2026-12-14T08:30:00+00:00",
    )
    assert all(r["supersedes_version_id"] is None for r in res["fact_versions"])
    check = s412.verify_stage412_in_memory(res)
    assert check["status"] == "PASS"
    # All 3 edges (developed_by, released_by, works_at) survive despite later ONGOING/ANNOUNCED corroborations!
    assert check["in_memory_snapshot_smoke"]["projected_edges"] == 3
    # 1 support for dev (c1) + 1 support for rel (c3) + 2 multi-source supports for works_at (c5, c6) = 4
    assert check["in_memory_snapshot_smoke"]["projected_support_rows"] == 4
    assert check["in_memory_snapshot_smoke"]["support_provenance_pass"] is True


def test_d15_stage_promotion_ongoing_then_completed_projects_at_t2_only() -> None:
    items = [
        _make_row(cid="c1", lfid="lf_dev", subj="ModelX", rel="developed_by", obj="Acme", obs="2025-05-01T08:00:00+00:00", acc="2025-05-01T16:59:59.999999+00:00", rev="FIRST_ASSERTION", stage="ONGOING"),
        _make_row(cid="c2", lfid="lf_dev", subj="ModelX", rel="developed_by", obj="Acme", obs="2025-05-10T08:00:00+00:00", acc="2025-05-10T16:59:59.999999+00:00", rev="CORROBORATION", stage="COMPLETED"),
    ]
    res = s412.build_stage412_store(
        enriched_rows=[x[0] for x in items],
        decision_rows=[x[1] for x in items],
        mentions_by_claim_id={x[0]["claim_id"]: x[2] for x in items},
        ingested_at_real="2026-12-14T08:30:00+00:00",
    )
    lin_by_cid = {r["claim_id"]: r for r in res["fact_version_lineage"]}
    assert lin_by_cid["c1"]["is_effective_3b1_projectable"] is False
    assert lin_by_cid["c2"]["is_effective_3b1_projectable"] is True

    fv_objs = [
        FactVersion(
            fact_version_id=r["fact_version_id"],
            logical_fact_id=r["logical_fact_id"],
            subject_id=r["subject_id"],
            relation_id=r["relation_id"],
            object_id=r["object_id"],
            valid_from=None,
            valid_to=None,
            evidence_observed_at=datetime.fromisoformat(r["evidence_observed_at"]),
            ingested_at_real=datetime.fromisoformat(r["ingested_at_real"]),
            supersedes_version_id=None,
            revision_type=r["revision_type"],
            source_id=r["source_id"],
            source_url=r["source_url"],
            evidence_span_start=r["evidence_span_start"],
            evidence_span_end=r["evidence_span_end"],
            evidence_text_hash=r["evidence_text_hash"],
            ontology_version="2.0",
            event_stage=r["event_stage"],
            assertion_status="ASSERTED",
        )
        for r in res["fact_versions"]
    ]
    e_t1, _, _ = build_snapshot_edges_and_support(fv_objs, cutoff=datetime(2025, 5, 5, tzinfo=timezone.utc), ontology_version="2.0")
    e_t2, _, _ = build_snapshot_edges_and_support(fv_objs, cutoff=datetime(2025, 5, 11, tzinfo=timezone.utc), ontology_version="2.0")
    assert len(e_t1) == 0
    assert len(e_t2) == 1


def test_m1_s414_005_entity_mapping_casefold_dedup_and_inv02_cutoff() -> None:
    items = [
        _make_row(cid="c1", lfid="lf1", subj="Alice", rel="works_at", obj="OpenAI", obs="2025-05-01T08:00:00+00:00", acc="2025-05-01T16:59:59.999999+00:00"),
        _make_row(cid="c2", lfid="lf2", subj="Bob", rel="works_at", obj="openai", obs="2025-05-05T08:00:00+00:00", acc="2025-05-05T16:59:59.999999+00:00"),
    ]
    res = s412.build_stage412_store(
        enriched_rows=[x[0] for x in items],
        decision_rows=[x[1] for x in items],
        mentions_by_claim_id={x[0]["claim_id"]: x[2] for x in items},
        ingested_at_real="2026-12-14T08:30:00+00:00",
    )
    openai_rows = [r for r in res["entity_mapping_versions"] if r["mention"].casefold() == "openai"]
    assert len(openai_rows) == 1
    assert openai_rows[0]["mapping_available_at"] == "2025-05-01T08:00:00+00:00"

    em_objs = [
        EntityMappingVersion(
            entity_mapping_id=r["entity_mapping_id"],
            mention=r["mention"],
            canonical_entity_id=r["canonical_entity_id"],
            mapping_available_at=datetime.fromisoformat(r["mapping_available_at"]),
            entity_map_version=r["entity_map_version"],
            supersedes_mapping_id=r["supersedes_mapping_id"],
            mapping_basis=r["mapping_basis"],
            mapping_confidence=r["mapping_confidence"],
        )
        for r in res["entity_mapping_versions"]
    ]
    assert resolve_entity_mapping_at_cutoff("openai", em_objs, datetime(2025, 4, 30, tzinfo=timezone.utc)) is None
    hit = resolve_entity_mapping_at_cutoff("OPENAI", em_objs, datetime(2025, 5, 2, tzinfo=timezone.utc))
    assert hit is not None and hit.canonical_entity_id == entity_id_v2(canonical_key("OpenAI"))


def test_stage412_parquet_schemas_and_semantic_replay_determinism(tmp_path: Path) -> None:
    items = [
        _make_row(cid="c1", lfid="lf1", subj="Alice", rel="works_at", obj="OpenAI", obs="2025-05-01T08:00:00+00:00", acc="2025-05-01T16:59:59.999999+00:00"),
    ]
    res1 = s412.build_stage412_store(
        enriched_rows=[x[0] for x in items],
        decision_rows=[x[1] for x in items],
        mentions_by_claim_id={x[0]["claim_id"]: x[2] for x in items},
        ingested_at_real="2026-12-14T08:30:00+00:00",
    )
    res2 = s412.build_stage412_store(
        enriched_rows=[x[0] for x in items],
        decision_rows=[x[1] for x in items],
        mentions_by_claim_id={x[0]["claim_id"]: x[2] for x in items},
        ingested_at_real="2026-12-14T09:45:00+00:00",
    )
    sem1 = s412.compute_stage412_semantic_hashes(res1)
    sem2 = s412.compute_stage412_semantic_hashes(res2)
    assert sem1 == sem2

    d1, d2, d3 = tmp_path / "r1", tmp_path / "r2", tmp_path / "r3"
    for d in (d1, d2, d3):
        d.mkdir()
    ver1 = s412.write_stage412_artifacts(d1, result=res1, semantic_hashes=sem1)
    ver2 = s412.write_stage412_artifacts(d2, result=res2, semantic_hashes=sem2)
    ver3 = s412.write_stage412_artifacts(d3, result=res1, semantic_hashes=sem1)
    assert ver1["status"] == ver2["status"] == ver3["status"] == "PASS"
    assert not (d1 / "kg_events.parquet").exists()

    for fname, expected in (
        ("fact_versions.parquet", TABLE_SCHEMAS["fact_versions"]),
        ("fact_version_lineage.parquet", s412.FACT_VERSION_LINEAGE_SCHEMA),
        ("entity_mapping_versions.parquet", TABLE_SCHEMAS["entity_mapping_versions"]),
    ):
        sc = pq.read_schema(d1 / fname)
        assert not any(pa.types.is_null(f.type) for f in sc)
        assert s412._schema_sig(sc) == s412._schema_sig(expected)

    assert sha256_file(d1 / "fact_version_lineage.parquet") == sha256_file(d2 / "fact_version_lineage.parquet")
    assert sha256_file(d1 / "entity_mapping_versions.parquet") == sha256_file(d2 / "entity_mapping_versions.parquet")
    assert sha256_file(d1 / "fact_versions.parquet") == sha256_file(d3 / "fact_versions.parquet")


def test_stage412_fail_closed_on_non_asserted_or_missing_provenance() -> None:
    enr, dec, m = _make_row(cid="c1", lfid="lf1", subj="Alice", rel="works_at", obj="OpenAI", obs="2025-05-01T08:00:00+00:00", acc="2025-05-01T16:59:59.999999+00:00", assertion_status="NEGATED")
    with pytest.raises(ContractError):
        s412.build_stage412_store(enriched_rows=[enr], decision_rows=[dec], mentions_by_claim_id={"c1": m}, ingested_at_real="2026-12-14T08:30:00+00:00")

    enr2, dec2, m2 = _make_row(cid="c2", lfid="lf2", subj="Alice", rel="works_at", obj="OpenAI", obs="2025-05-01T08:00:00+00:00", acc="2025-05-01T16:59:59.999999+00:00", raw_blob=sha256_text("quote-c2"))
    with pytest.raises(ContractError):
        s412.build_stage412_store(enriched_rows=[enr2], decision_rows=[dec2], mentions_by_claim_id={"c2": m2}, ingested_at_real="2026-12-14T08:30:00+00:00")
