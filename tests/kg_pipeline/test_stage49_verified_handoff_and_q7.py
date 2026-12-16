"""Regression tests for M1-S49-Q7-402, M1-S49-410-HANDOFF-001, and M1-S49-410-SPAN-002."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
import pytest

from kg_pipeline import stage_4_10_to_4_18_prod as pipeline
from kg_pipeline.hashing import sha256_file, sha256_text
from kg_pipeline.stage410_handoff import run_stage410_fixture
from kg_pipeline.stage_4_10_exact_span_and_er import ground_claim_exact_span


def test_q7_s4_retraction_blocks_auto_retract_and_allows_valid_s4() -> None:
    parent_fv = {
        "fact_version_id": "fv__parent_001",
        "logical_fact_id": "lfid_bezos_amazon_former1",
        "revision_type": "FIRST_ASSERTION",
        "evidence_observed_at": "2025-05-01T00:00:00+00:00",
    }
    fv_by_id = {parent_fv["fact_version_id"]: parent_fv}
    active = {"lfid_bezos_amazon_former1"}

    # #096/#162 Jeff Bezos NEGATED with active LFID but no explicit parent/S4 -> BLOCKED
    ok, reason, pid = pipeline.evaluate_q7_s4_retraction(
        {"evidence_observed_at": "2025-06-01T00:00:00+00:00"},
        "lfid_bezos_amazon_former1",
        fv_by_id,
        active,
    )
    assert (ok, reason, pid) == (False, "NEGATED_RETRACTION_BLOCKED_MISSING_PARENT_OR_S4", None)

    # #348 Robert Holdheim NEGATED with NO active prior LFID -> preserved, no retract
    ok, reason, pid = pipeline.evaluate_q7_s4_retraction(
        {"evidence_observed_at": "2025-06-01T00:00:00+00:00"},
        "lfid_holdheim_builder",
        fv_by_id,
        active,
    )
    assert (ok, reason, pid) == (False, "NON_ASSERTED_NEGATED_NO_ACTIVE_PRIOR_FACT", None)

    # Wrong LFID parent -> BLOCKED
    ok, reason, pid = pipeline.evaluate_q7_s4_retraction(
        {
            "evidence_observed_at": "2025-06-01T00:00:00+00:00",
            "supersedes_version_id": "fv__parent_001",
            "revision_basis_ref": "s4_ref_001",
        },
        "lfid_other",
        fv_by_id,
        {"lfid_bezos_amazon_former1", "lfid_other"},
    )
    assert (ok, reason, pid) == (False, "NEGATED_RETRACTION_BLOCKED_WRONG_LFID", None)

    # Parent observed after child -> BLOCKED
    ok, reason, pid = pipeline.evaluate_q7_s4_retraction(
        {
            "evidence_observed_at": "2025-04-01T00:00:00+00:00",
            "supersedes_version_id": "fv__parent_001",
            "revision_basis_ref": "s4_ref_001",
        },
        "lfid_bezos_amazon_former1",
        fv_by_id,
        active,
    )
    assert (ok, reason, pid) == (False, "NEGATED_RETRACTION_BLOCKED_PARENT_AFTER_CHILD", None)

    # Missing S4 revision_basis_ref -> BLOCKED
    ok, reason, pid = pipeline.evaluate_q7_s4_retraction(
        {
            "evidence_observed_at": "2025-06-01T00:00:00+00:00",
            "supersedes_version_id": "fv__parent_001",
        },
        "lfid_bezos_amazon_former1",
        fv_by_id,
        active,
    )
    assert (ok, reason, pid) == (False, "NEGATED_RETRACTION_BLOCKED_MISSING_S4_EVIDENCE", None)

    # Valid explicit parent on same LFID + parent_obs <= child_obs + S4 evidence -> ALLOWED
    ok, reason, pid = pipeline.evaluate_q7_s4_retraction(
        {
            "evidence_observed_at": "2025-06-01T00:00:00+00:00",
            "supersedes_version_id": "fv__parent_001",
            "revision_basis_ref": "s4_official_filing_2025",
            "negation_or_replacement_evidence": "Official SEC filing confirms departure.",
        },
        "lfid_bezos_amazon_former1",
        fv_by_id,
        active,
    )
    assert (ok, reason, pid) == (True, "RETRACTION_SUPERSEDE", "fv__parent_001")


def test_explicit_asserted_flags_override_quote_negation_for_youhug_cases() -> None:
    claim = {
        "evidence_quote": "Qin Lingyue không phải người thật mà là nhân vật AI do Youhug phát triển.",
        "is_negative": False,
        "is_speculative": False,
        "assertion_status": "ASSERTED",
    }
    status, is_neg, is_spec, rule = pipeline.claim_assertion(claim, pipeline.MANUAL)
    assert (status, is_neg, is_spec, rule) == ("ASSERTED", False, False, "explicit")


def test_mixed_article_lineage_and_non_first_occurrence_span_in_stage410_fixture(tmp_path: Path) -> None:
    quote_rep = "Alice works at Acme."
    body = f"Intro: {quote_rep} Context later: {quote_rep} Bob works at Beta."
    second_start = body.find(quote_rep, 10)
    assert second_start > body.find(quote_rep)
    second_end = second_start + len(quote_rep)

    html = tmp_path / "mix.html"
    html.write_text(
        '<script type="application/ld+json">{"@type":"Article","datePublished":"2025-05-01T04:00:00Z"}</script>' + body,
        encoding="utf-8",
    )
    cache_key = sha256_text("mix-cache")
    v5_claim = {
        "subject": "Bob",
        "object": "Beta",
        "relation_id": "works_at",
        "evidence_quote": "Bob works at Beta.",
        "subject_type": "Person",
        "object_type": "Organization",
        "span_verified": True,
        "strict_ontology_valid": True,
        "original_ordinal": 2,
        "claim_id": "mix__c002",
    }
    manual_claim = {
        "subject": "Alice",
        "object": "Acme",
        "relation_id": "works_at",
        "evidence_quote": quote_rep,
        "subject_type": "Person",
        "object_type": "Organization",
        "span_verified": True,
        "strict_ontology_valid": True,
        "claim_id": "mix-R402-001-repair-v1",
        "extractor_version": pipeline.MANUAL,
        "decision_id": "s49_residual_402_20261213_001",
        "evidence_span_start": second_start,
        "evidence_span_end": second_end,
        "evidence_text_hash": sha256_text(quote_rep),
        "is_negative": False,
        "is_speculative": False,
        "assertion_status": "ASSERTED",
    }
    bundle: dict[str, Any] = {
        "scope": "fixture",
        "articles": [
            {
                "body_variant_id": "mix",
                "body_text_sha256": sha256_text(body),
                "cache_key": cache_key,
                "claims": [manual_claim, v5_claim],
            }
        ],
        "source_versions": [
            {
                "body_variant_id": "mix",
                "source_version_id": "sv-mix",
                "source_id": "genk_ai_tech",
                "source_url": "https://example.test/mix",
                "body_sha256": sha256_text(body),
                "clean_text": body,
                "raw_html_path": str(html),
                "raw_blob_sha256": sha256_file(html),
                "retrieval_id": "ret-mix",
                "retrieved_at_real": "2025-06-01T00:00:00Z",
            }
        ],
        "decisions": [
            {
                "body_variant_id": "mix",
                "decision": "INCLUDE",
                "body_text_sha256": sha256_text(body),
                "source_id": "genk_ai_tech",
            }
        ],
        "review": {
            "status": "APPROVED",
            "accepted": ["mix-R402-001-repair-v1"],
            "accepted_decision_ids": {"mix-R402-001-repair-v1": "s49_residual_402_20261213_001"},
            "review_required": [],
        },
    }
    run_dir = tmp_path / "run"
    report = run_stage410_fixture(bundle, run_dir)
    assert report["input_claim_count"] == 2
    assert report["verified_claim_count"] == 2
    sidecar = json.loads((run_dir / "handoff.json").read_bytes())
    assert sidecar["lineage"]["mix__c002"]["extractor_version"] == pipeline.V5
    assert sidecar["lineage"]["mix__c002"]["cache_key"] == cache_key
    assert sidecar["lineage"]["mix-R402-001-repair-v1"]["extractor_version"] == pipeline.MANUAL
    assert sidecar["lineage"]["mix-R402-001-repair-v1"]["cache_key"] is None
    assert sidecar["lineage"]["mix-R402-001-repair-v1"]["decision_id"] == "s49_residual_402_20261213_001"
    rows = {r["claim_id"]: r for r in pq.read_table(run_dir / "claims_temporal.parquet").to_pylist()}
    assert set(rows) == {"mix__c002", "mix-R402-001-repair-v1"}

    # Fail-closed checks: tampered span, mismatched V5 ordinal/claim_id, V5 with decision_id
    bad_span = {**manual_claim, "evidence_span_end": second_end - 1}
    grounded, err = ground_claim_exact_span(bad_span, body, sha256_text(body))
    assert grounded is None and err is not None and err["reason"] == "EXPLICIT_SPAN_TEXT_MISMATCH"

    with pytest.raises(ValueError, match="Mismatched V5 claim_id"):
        pipeline.claim_lineage(
            {"body_variant_id": "mix", "cache_key": cache_key},
            0,
            {**v5_claim, "claim_id": "mix__c000"},
        )
    with pytest.raises(ValueError, match="V5 cache binding"):
        pipeline.claim_lineage(
            {"body_variant_id": "mix", "cache_key": cache_key},
            0,
            {**v5_claim, "decision_id": "should_not_exist"},
        )
