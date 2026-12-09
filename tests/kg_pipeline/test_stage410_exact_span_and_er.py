"""Unit tests for Stage 4.10 exact-span grounding, INV-02 as-of entity resolution, and atomic calendar cutoffs."""

from __future__ import annotations

import hashlib

from kg_pipeline.stage_4_10_exact_span_and_er import (
    AliasRule,
    assign_calendar_snapshot,
    ground_claim_exact_span,
    resolve_entity_as_of,
)


def test_exact_span_hash_vietnamese_and_not_whole_body() -> None:
    body = "Ngày 1/12, OpenAI chính thức ra mắt mô hình GPT-5 với nhiều cải tiến vượt bậc."
    body_sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
    quote = "OpenAI chính thức ra mắt mô hình GPT-5"
    claim = {
        "subject": "GPT-5",
        "subject_type": "AI_Model",
        "relation_id": "released_by",
        "object": "OpenAI",
        "object_type": "Organization",
        "evidence_quote": quote,
    }
    accepted, quarantined = ground_claim_exact_span(claim, body, body_sha)
    assert quarantined is None
    assert accepted is not None
    start = accepted["evidence_span_start"]
    end = accepted["evidence_span_end"]
    assert body[start:end] == quote
    assert accepted["evidence_text_hash"] == hashlib.sha256(quote.encode("utf-8")).hexdigest()
    assert accepted["evidence_text_hash"] != body_sha


def test_quarantine_non_verbatim_and_self_loop() -> None:
    body = "OpenAI ra mắt ChatGPT."
    body_sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
    bad_quote = {
        "subject": "ChatGPT",
        "relation_id": "released_by",
        "object": "OpenAI",
        "evidence_quote": "OpenAI vừa công bố ChatGPT",
    }
    acc, q = ground_claim_exact_span(bad_quote, body, body_sha)
    assert acc is None and q is not None and q["reason"] == "SPAN_NOT_VERBATIM"

    self_loop = {
        "subject": "Công ty OpenAI",
        "relation_id": "developed_by",
        "object": "OpenAI",
        "evidence_quote": "OpenAI ra mắt ChatGPT.",
    }
    acc2, q2 = ground_claim_exact_span(self_loop, body, body_sha)
    assert acc2 is None and q2 is not None and q2["reason"] == "SELF_LOOP_FORBIDDEN"


def test_inv02_no_future_entity_mapping() -> None:
    rules = [
        AliasRule(
            surface_norm="x.ai",
            canonical_name="xAI",
            entity_type="Organization",
            mapping_available_at="2025-10-01",
            basis="verified_alias_2025_10",
        )
    ]
    early = resolve_entity_as_of("x.AI", "Organization", "2025-08-31", rules)
    late = resolve_entity_as_of("x.AI", "Organization", "2025-11-30", rules)
    assert early["canonical_name"] == "x.AI"
    assert early["mapping_basis"] == "deterministic_surface_norm_v1"
    assert late["canonical_name"] == "xAI"
    assert late["mapping_basis"] == "verified_alias_2025_10"
    assert early["entity_map_version"] != "v1_mock"


def test_atomic_calendar_snapshot_assignment() -> None:
    assert assign_calendar_snapshot("2025-05-31", "quarterly_6") == ("T01", "2025-05-31")
    assert assign_calendar_snapshot("2025-06-01", "quarterly_6") == ("T02", "2025-08-31")
    assert assign_calendar_snapshot("2026-08-31", "bimonthly_9") == ("T09", "2026-08-31")
    assert assign_calendar_snapshot("2026-09-01", "quarterly_6") is None
