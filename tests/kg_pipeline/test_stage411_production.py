"""Regression and contract tests for isolated Stage 4.11 runner (R4.1-R4.5)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from kg_pipeline import stage411_production as s411
from kg_pipeline.hashing import sha256_file, sha256_text
from kg_pipeline.stage_4_10_to_4_16_bridge import load_ontology_v2_rules
from temporal.schema import ContractError


def _make_fixture_inputs() -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, str],
]:
    quote_bezos = "Jeff Bezos không còn là CEO Amazon."
    body_a = f"Alice là cựu kỹ sư Google. Bob works at Acme. {quote_bezos} OpenAI ra mắt GPT-5."
    body_b = "Bob works at Acme."
    body_empty = "No claims"
    bezos_start = body_a.index(quote_bezos)
    bezos_end = bezos_start + len(quote_bezos)
    sha_a = sha256_text(body_a)
    sha_b = sha256_text(body_b)
    raw_html_a = sha256_text("<html>A</html>")
    raw_html_b = sha256_text("<html>B</html>")
    ck_a = sha256_text("cache-a")
    ck_b = sha256_text("cache-b")

    s49_records = [
        {
            "body_variant_id": "art_a",
            "body_text_sha256": sha_a,
            "cache_key": ck_a,
            "claims": [
                {
                    "claim_id": "art_a__c000",
                    "original_ordinal": 0,
                    "subject": "Alice",
                    "object": "Google",
                    "relation_id": "works_at",
                    "evidence_quote": "Alice là cựu kỹ sư Google.",
                    "attributes": {},
                    "span_verified": True,
                    "strict_ontology_valid": True,
                },
                {
                    "claim_id": "art_a__c001",
                    "original_ordinal": 1,
                    "subject": "Bob",
                    "object": "Acme",
                    "relation_id": "works_at",
                    "evidence_quote": "Bob works at Acme.",
                    "attributes": {},
                    "span_verified": True,
                    "strict_ontology_valid": True,
                },
                {
                    "claim_id": "art_a-R402-001-repair-v1",
                    "extractor_version": "manual_review_a1_v1",
                    "decision_id": "s49_residual_402_20261213_096",
                    "subject": "Jeff Bezos",
                    "object": "Amazon",
                    "relation_id": "is_CEO_of",
                    "evidence_quote": quote_bezos,
                    "evidence_span_start": bezos_start,
                    "evidence_span_end": bezos_end,
                    "evidence_text_hash": sha256_text(quote_bezos),
                    "attributes": {"role_qualifier": "REGULAR", "tenure_cycle_id": "former_1"},
                    "is_negative": True,
                    "is_speculative": False,
                    "assertion_status": "NEGATED",
                    "span_verified": True,
                    "strict_ontology_valid": True,
                },
            ],
        },
        {
            "body_variant_id": "art_b",
            "body_text_sha256": sha_b,
            "cache_key": ck_b,
            "claims": [
                {
                    "claim_id": "art_b__c000",
                    "original_ordinal": 0,
                    "subject": "Bob",
                    "object": "Acme",
                    "relation_id": "works_at",
                    "evidence_quote": "Bob works at Acme.",
                    "attributes": {},
                    "span_verified": True,
                    "strict_ontology_valid": True,
                }
            ],
        },
        {
            "body_variant_id": "art_empty",
            "body_text_sha256": sha256_text(body_empty),
            "cache_key": sha256_text("cache-empty"),
            "claims": [],
        },
    ]

    sv_a = sha256_text("sv-a")
    sv_b = sha256_text("sv-b")
    source_audit = [
        {
            "body_variant_id": "art_a",
            "source_version_id": sv_a,
            "source_id": "genk_ai_tech",
            "source_url": "https://genk.vn/a",
            "raw_blob_sha256": raw_html_a,
            "clock": {"silent_edit_gt_24h": False, "publisher_parser": "jsonld_strict"},
        },
        {
            "body_variant_id": "art_b",
            "source_version_id": sv_b,
            "source_id": "vnexpress_sohoa",
            "source_url": "https://vnexpress.net/b",
            "raw_blob_sha256": raw_html_b,
            "clock": {"silent_edit_gt_24h": True, "publisher_parser": "newsarticle_text_crlf_v1"},
        },
    ]

    def _trow(cid: str, aid: str, bsha: str, svid: str, rid: str, url: str, status: str, obs: str) -> dict[str, Any]:
        pid = hashlib.sha256(f"win-{cid}".encode()).hexdigest()
        return {
            "claim_id": cid,
            "body_variant_id": aid,
            "body_sha256": bsha,
            "provenance_id": pid,
            "source_version_id": svid,
            "retrieval_id": rid,
            "source_url": url,
            "assertion_status": status,
            "temporal_eligible": True,
            "evidence_observed_at": obs,
            "evidence_time_basis": "publisher_declared_published_at",
            "evidence_time_confidence": 0.75,
            "temporal_reason_code": "TIER2_PUBLISHER_DECLARED_AMEND_2026_007",
            "valid_from": None,
            "valid_to": None,
            "valid_from_inferred": False,
        }

    temporal = [
        _trow("art_a__c000", "art_a", sha_a, sv_a, "ret-a", "https://genk.vn/a", "ASSERTED", "2025-05-01T08:00:00+00:00"),
        _trow("art_a__c001", "art_a", sha_a, sv_a, "ret-a", "https://genk.vn/a", "ASSERTED", "2025-05-01T08:00:00+00:00"),
        _trow("art_a-R402-001-repair-v1", "art_a", sha_a, sv_a, "ret-a", "https://genk.vn/a", "NEGATED", "2025-05-01T08:00:00+00:00"),
        _trow("art_b__c000", "art_b", sha_b, sv_b, "ret-b", "https://vnexpress.net/b", "ASSERTED", "2025-05-02T08:00:00+00:00"),
    ]
    prov = [
        {
            "claim_id": r["claim_id"],
            "winning_provenance_id": r["provenance_id"],
            "source_version_id": r["source_version_id"],
            "retrieval_id": r["retrieval_id"],
            "body_sha256": r["body_sha256"],
        }
        for r in temporal
    ]
    bodies = {"art_a": body_a, "art_b": body_b, "art_empty": body_empty}
    return s49_records, temporal, prov, source_audit, bodies


def test_r41_load_c6_policy_v2_and_reject_v1(tmp_path: Path) -> None:
    policy = s411.load_c6_support_policy_v2()
    assert policy.policy_version == "c6_support_policy_v2"
    assert len(policy.group_1_relations | policy.group_2_relations) == 11
    with pytest.raises(ContractError):
        s411.load_c6_support_policy_v2(Path("configs/c6_support_policy.yaml"))
    bad = tmp_path / "bad.yaml"
    bad.write_text("policy_version: c6_support_policy_v2\nstatus: DRAFT\n", encoding="utf-8")
    with pytest.raises(ContractError):
        s411.load_c6_support_policy_v2(bad)


def test_r42_r43_r44_r45_isolated_stage411_fixture_and_determinism(tmp_path: Path) -> None:
    s49, temporal, prov, src_audit, bodies = _make_fixture_inputs()
    joined, stats = s411.join_stage49_stage410(
        s49_records=s49,
        claims_temporal_rows=temporal,
        provenance_rows=prov,
        source_audit_rows=src_audit,
        body_by_variant_id=bodies,
    )
    assert stats == {"articles_total": 3, "articles_with_claims": 2, "articles_without_claims": 1, "claims_joined": 4}

    policy = s411.load_c6_support_policy_v2()
    ont = load_ontology_v2_rules(Path("config/ontology.yaml"))
    fixed_ts = "2026-12-14T08:00:00+00:00"
    res = s411.adjudicate_claims_stage411(joined, policy=policy, ontology_rules=ont, evaluated_at_real=fixed_ts)

    enr_by_cid = {r["claim_id"]: r for r in res["enriched_rows"]}
    # Alice -> Google ("cựu kỹ sư Google"): Option 2 PENDING_REVIEW (tier2), Option 1 POLICY_AUTO_ACCEPT
    assert enr_by_cid["art_a__c000"]["option2_decision"] == "PENDING_REVIEW"
    assert enr_by_cid["art_a__c000"]["option1_decision"] == "POLICY_AUTO_ACCEPT"
    assert enr_by_cid["art_a__c000"]["role_scope_tier"] == 2
    # Bob -> Acme: FIRST_ASSERTION then CORROBORATION
    assert enr_by_cid["art_a__c001"]["option2_revision_candidate"] == "FIRST_ASSERTION"
    assert enr_by_cid["art_b__c000"]["option2_revision_candidate"] == "CORROBORATION"
    assert enr_by_cid["art_b__c000"]["silent_edit_gt_24h"] is True
    # Jeff Bezos NEGATED: preserved, no auto-retract, manual decision_id retained
    assert enr_by_cid["art_a-R402-001-repair-v1"]["option2_decision"] == "NON_ASSERTED_NEGATED"
    assert enr_by_cid["art_a-R402-001-repair-v1"]["manual_decision_id"] == "s49_residual_402_20261213_096"
    assert len(res["non_asserted_claims"]) == 1

    # Write Stage 4.11 outputs twice and verify exact byte determinism + M1-S417-003 + no Stage 4.12 leakage
    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"
    out1.mkdir()
    out2.mkdir()
    ver1 = s411.write_stage411_artifacts(out1, result=res, expected_claims=4)
    ver2 = s411.write_stage411_artifacts(out2, result=res, expected_claims=4)
    assert ver1["status"] == "PASS" and ver2["status"] == "PASS"
    assert ver1["provenance_contract"]["manual_claims_with_decision_id"] == 1
    assert ver1["provenance_contract"]["v5_claims_with_cache_key"] == 3
    assert sha256_file(out1 / "adjudication_decisions.parquet") == sha256_file(out2 / "adjudication_decisions.parquet")
    assert sha256_file(out1 / "stage411_claim_adjudication_enriched.parquet") == sha256_file(
        out2 / "stage411_claim_adjudication_enriched.parquet"
    )
    assert not (out1 / "fact_versions.parquet").exists()
    assert not (out1 / "kg_events.parquet").exists()
    assert len(pq.read_table(out1 / "adjudication_decisions.parquet").to_pylist()) == 4


def test_r42_join_fails_closed_on_missing_or_mismatched_claim() -> None:
    s49, temporal, prov, src_audit, bodies = _make_fixture_inputs()
    with pytest.raises(ContractError):
        s411.join_stage49_stage410(
            s49_records=s49,
            claims_temporal_rows=temporal[:-1],
            provenance_rows=prov[:-1],
            source_audit_rows=src_audit,
            body_by_variant_id=bodies,
        )


def test_r45_ceo_cutoff_boundary_audit() -> None:
    claims = [
        {"claim_id": "c_lt", "relation_id": "is_CEO_of", "valid_from": None, "evidence_observed_at": "2025-05-01T10:00:00+07:00"},
        {"claim_id": "c_eq", "relation_id": "is_CEO_of", "valid_from": None, "evidence_observed_at": "2025-05-01T23:59:59.999999+07:00"},
    ]
    rep = s411.audit_ceo_cutoff_boundary_m1_s417_007(claims)
    assert rep["is_CEO_of_total"] == 2
    assert rep["obs_strictly_less_than_atomic_vn_cutoff"] == 1
    assert rep["obs_equal_to_atomic_vn_cutoff"] == 1
    assert rep["eq_cutoff_claim_ids"] == ["c_eq"]


def test_m1_s411_prod_001_exact_span_grounding_and_jsonl_fields(tmp_path: Path) -> None:
    s49, temporal, prov, src_audit, bodies = _make_fixture_inputs()
    joined, _ = s411.join_stage49_stage410(
        s49_records=s49,
        claims_temporal_rows=temporal,
        provenance_rows=prov,
        source_audit_rows=src_audit,
        body_by_variant_id=bodies,
    )
    for row in joined:
        body = bodies[row["body_variant_id"]]
        s, e = row["evidence_span_start"], row["evidence_span_end"]
        assert isinstance(s, int) and isinstance(e, int) and 0 <= s < e <= len(body)
        assert body[s:e] == row["evidence_quote"]

    policy = s411.load_c6_support_policy_v2()
    ont = load_ontology_v2_rules(Path("config/ontology.yaml"))
    res = s411.adjudicate_claims_stage411(joined, policy=policy, ontology_rules=ont, evaluated_at_real="2026-12-14T08:00:00+00:00")
    out = tmp_path / "prod001"
    out.mkdir()
    s411.write_stage411_artifacts(out, result=res, expected_claims=4)

    for fname in ("non_asserted_claims.jsonl", "pending_review_claims.jsonl"):
        rows = [json.loads(line) for line in (out / fname).read_text(encoding="utf-8").splitlines() if line.strip()]
        assert rows
        for r in rows:
            assert isinstance(r["evidence_span_start"], int)
            assert isinstance(r["evidence_span_end"], int)
            assert 0 <= r["evidence_span_start"] < r["evidence_span_end"]
            assert r["evidence_quote"]
            assert r["subject"] and r["object"]

    # Non-verbatim quote must fail closed
    s49_bad, temporal_b, prov_b, src_b, bodies_b = _make_fixture_inputs()
    s49_bad[0]["claims"][0]["evidence_quote"] = "Not present in body text"
    with pytest.raises(ContractError):
        s411.join_stage49_stage410(
            s49_records=s49_bad,
            claims_temporal_rows=temporal_b,
            provenance_rows=prov_b,
            source_audit_rows=src_b,
            body_by_variant_id=bodies_b,
        )


def test_m1_s411_prod_002_explicit_enriched_parquet_schema_no_pa_null(tmp_path: Path) -> None:
    s49, temporal, prov, src_audit, bodies = _make_fixture_inputs()
    joined, _ = s411.join_stage49_stage410(
        s49_records=s49,
        claims_temporal_rows=temporal,
        provenance_rows=prov,
        source_audit_rows=src_audit,
        body_by_variant_id=bodies,
    )
    policy = s411.load_c6_support_policy_v2()
    ont = load_ontology_v2_rules(Path("config/ontology.yaml"))
    res = s411.adjudicate_claims_stage411(joined, policy=policy, ontology_rules=ont, evaluated_at_real="2026-12-14T08:00:00+00:00")
    out = tmp_path / "prod002"
    out.mkdir()
    ver = s411.write_stage411_artifacts(out, result=res, expected_claims=4)
    assert ver["span_and_schema_contract"]["status"] == "PASS"
    assert ver["span_and_schema_contract"]["pa_null_columns"] == []

    schema = pq.read_schema(out / "stage411_claim_adjudication_enriched.parquet")
    assert not any(pa.types.is_null(f.type) for f in schema)
    assert schema.field("valid_from").type == pa.string()
    assert schema.field("valid_to").type == pa.string()
    assert schema.field("evidence_span_start").type == pa.int64()
    assert schema.field("evidence_span_start").nullable is False
    assert schema.field("evidence_span_end").type == pa.int64()
    assert schema.field("evidence_span_end").nullable is False


def test_m1_s411_prod_003_semantic_sha256_and_replay_contract(tmp_path: Path) -> None:
    s49, temporal, prov, src_audit, bodies = _make_fixture_inputs()
    joined, _ = s411.join_stage49_stage410(
        s49_records=s49,
        claims_temporal_rows=temporal,
        provenance_rows=prov,
        source_audit_rows=src_audit,
        body_by_variant_id=bodies,
    )
    policy = s411.load_c6_support_policy_v2()
    ont = load_ontology_v2_rules(Path("config/ontology.yaml"))
    res1 = s411.adjudicate_claims_stage411(joined, policy=policy, ontology_rules=ont, evaluated_at_real="2026-12-14T08:00:00+00:00")
    res2 = s411.adjudicate_claims_stage411(joined, policy=policy, ontology_rules=ont, evaluated_at_real="2026-12-14T09:30:00+00:00")

    sem1 = s411.compute_stage411_semantic_hashes(res1)
    sem2 = s411.compute_stage411_semantic_hashes(res2)
    assert sem1 == sem2

    out1, out2 = tmp_path / "t1", tmp_path / "t2"
    out1.mkdir()
    out2.mkdir()
    s411.write_stage411_artifacts(out1, result=res1, expected_claims=4)
    s411.write_stage411_artifacts(out2, result=res2, expected_claims=4)
    for fname in ("stage411_claim_adjudication_enriched.parquet", "non_asserted_claims.jsonl", "pending_review_claims.jsonl"):
        assert sha256_file(out1 / fname) == sha256_file(out2 / fname)


def test_m1_s411_prod_004_negated_opposite_direction_does_not_quarantine_asserted() -> None:
    body = "OpenAI mua lại io. io không mua lại OpenAI."
    bsha = sha256_text(body)
    sv = sha256_text("sv-opp")
    raw_html = sha256_text("<html>opp</html>")
    ck = sha256_text("ck-opp")
    s49 = [{
        "body_variant_id": "art_opp",
        "body_text_sha256": bsha,
        "cache_key": ck,
        "claims": [
            {"claim_id": "art_opp__c000", "original_ordinal": 0, "subject": "OpenAI", "object": "io", "relation_id": "acquired_by", "evidence_quote": "OpenAI mua lại io.", "attributes": {}},
            {"claim_id": "art_opp__c001", "original_ordinal": 1, "subject": "io", "object": "OpenAI", "relation_id": "acquired_by", "evidence_quote": "io không mua lại OpenAI.", "attributes": {}},
        ],
    }]
    src_audit = [{"body_variant_id": "art_opp", "source_version_id": sv, "source_id": "genk_ai_tech", "source_url": "https://genk.vn/opp", "raw_blob_sha256": raw_html, "clock": {"silent_edit_gt_24h": False, "publisher_parser": "jsonld_strict"}}]

    def _mk(cid: str, status: str) -> dict[str, Any]:
        return {
            "claim_id": cid, "body_variant_id": "art_opp", "body_sha256": bsha,
            "provenance_id": sha256_text(f"p-{cid}"), "source_version_id": sv, "retrieval_id": "ret-opp",
            "source_url": "https://genk.vn/opp", "assertion_status": status, "temporal_eligible": True,
            "evidence_observed_at": "2025-06-01T08:00:00+00:00", "evidence_time_basis": "publisher_declared_published_at",
            "evidence_time_confidence": 0.75, "temporal_reason_code": "TIER2_PUBLISHER_DECLARED_AMEND_2026_007",
            "valid_from": None, "valid_to": None, "valid_from_inferred": False,
        }

    policy = s411.load_c6_support_policy_v2()
    ont = load_ontology_v2_rules(Path("config/ontology.yaml"))

    # ASSERTED vs NEGATED: ASSERTED must NOT be quarantined
    temporal_mixed = [_mk("art_opp__c000", "ASSERTED"), _mk("art_opp__c001", "NEGATED")]
    prov_mixed = [{"claim_id": r["claim_id"], "winning_provenance_id": r["provenance_id"], "source_version_id": sv, "retrieval_id": "ret-opp", "body_sha256": bsha} for r in temporal_mixed]
    joined_m, _ = s411.join_stage49_stage410(s49_records=s49, claims_temporal_rows=temporal_mixed, provenance_rows=prov_mixed, source_audit_rows=src_audit, body_by_variant_id={"art_opp": body})
    res_m = s411.adjudicate_claims_stage411(joined_m, policy=policy, ontology_rules=ont, evaluated_at_real="2026-12-14T08:00:00+00:00")
    dec_m = {r["claim_id"]: r["option2_decision"] for r in res_m["enriched_rows"]}
    assert dec_m["art_opp__c000"] == "POLICY_AUTO_ACCEPT"
    assert dec_m["art_opp__c001"] == "NON_ASSERTED_NEGATED"

    # ASSERTED vs ASSERTED: both MUST be quarantined
    temporal_both = [_mk("art_opp__c000", "ASSERTED"), _mk("art_opp__c001", "ASSERTED")]
    prov_both = [{"claim_id": r["claim_id"], "winning_provenance_id": r["provenance_id"], "source_version_id": sv, "retrieval_id": "ret-opp", "body_sha256": bsha} for r in temporal_both]
    joined_b, _ = s411.join_stage49_stage410(s49_records=s49, claims_temporal_rows=temporal_both, provenance_rows=prov_both, source_audit_rows=src_audit, body_by_variant_id={"art_opp": body})
    res_b = s411.adjudicate_claims_stage411(joined_b, policy=policy, ontology_rules=ont, evaluated_at_real="2026-12-14T08:00:00+00:00")
    dec_b = {r["claim_id"]: r["option2_decision"] for r in res_b["enriched_rows"]}
    assert dec_b["art_opp__c000"] == "QUARANTINED"
    assert dec_b["art_opp__c001"] == "QUARANTINED"
