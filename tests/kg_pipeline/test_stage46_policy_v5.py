"""Unit tests for Stage 4.6 filter_policy_v5 (AMEND-2026-006)."""

from __future__ import annotations

import hashlib
import json

import pytest

from kg_pipeline.contracts import ContractError
from kg_pipeline.stage_4_6 import (
    AUDIT_VERSION_V2,
    build_filter_decisions,
    policy_v5,
)

ONTOLOGY = {"relations": {"released_by": {}, "developed_by": {}, "is_CEO_of": {}}}
ALLOWED_SOURCES = {"vnexpress_sohoa", "genk_ai_tech"}

LEXICON = {
    "class_a_exact_case_boundary": [r"(?<!\w)AI(?!\w)", r"(?<!\w)GPT-?(?:\d+[a-z]*|o\d+)(?!\w)"],
    "class_b_case_insensitive_boundary": [r"(?<!\w)OpenAI(?!\w)", r"(?<!\w)ChatGPT(?!\w)"],
    "class_c_vietnamese_nfc_case_insensitive": ["trí tuệ nhân tạo"],
}


def _make_doc(mid: str, bvid: str, body: str, *, quality_flags: list[str] | None = None) -> dict:
    raw = (
        '<html><head><script type="application/ld+json">'
        '{"@type":"NewsArticle","url":"https://vnexpress.net/test-123456.html","datePublished":"2025-07-10T10:00:00+07:00"}'
        f"</script></head><body><p>{body}</p></body></html>"
    ).encode("utf-8")
    return {
        "membership_id": mid,
        "document_cluster_id": f"cl_{bvid}",
        "body_variant_id": bvid,
        "raw_bytes": raw,
        "raw_blob_sha256": hashlib.sha256(raw).hexdigest(),
        "body_text": body,
        "body_text_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "source_ids": ["vnexpress_sohoa"],
        "urls": ["https://vnexpress.net/test-123456.html"],
        "quality_flags": list(quality_flags or []),
    }


def _make_review(doc: dict, *, domain_relevant: bool, relation_possible: bool) -> dict:
    quote = doc["body_text"][:20]
    return {
        "body_variant_id": doc["body_variant_id"],
        "body_text_sha256": doc["body_text_sha256"],
        "reviewer_id": "R01",
        "full_body_reviewed": True,
        "domain_relevant": domain_relevant,
        "ontology_relation_possible": relation_possible,
        "relation_ids": ["released_by"] if relation_possible else [],
        "spans": [
            {
                "start": 0,
                "end": len(quote),
                "quote": quote,
                "text_sha256": hashlib.sha256(quote.encode("utf-8")).hexdigest(),
            }
        ],
    }


def _pass_fnr_report(sample_ids: list[str]) -> dict:
    # Pad with external IDs not in by_body to satisfy min sample_size >= 200
    padded = list(sample_ids) + [f"bv_fnr_pad_{i:03d}" for i in range(max(0, 200 - len(sample_ids)))]
    return {
        "status": "PASS",
        "sample_size": len(padded),
        "sample_body_variant_ids": padded,
    }


def test_v5_tier1_verified_precedence_and_twin_propagation() -> None:
    doc_ai = _make_doc("m1", "bv1", "OpenAI ra mắt GPT-4o mới năm 2025.")
    doc_twin_no_kw = _make_doc("m2", "bv2", "Bài song sinh không nhắc từ khóa nhưng giống 95%.")
    doc_non_ai = _make_doc("m3", "bv3", "Tin tức bóng đá cuối tuần tại Hà Nội rất sôi động.")
    doc_blocked = _make_doc(
        "m4", "bv4", "Tiêu đề ngắn bị khuyết thân bài.", quality_flags=["TITLE_SAPO_ONLY"]
    )
    doc_fnr = _make_doc("m5", "bv5", "Bài mẫu FNR về thời tiết và nông nghiệp miền Bắc.")

    reviews = [
        _make_review(doc_ai, domain_relevant=True, relation_possible=True),
        _make_review(doc_fnr, domain_relevant=False, relation_possible=False),
    ]
    rows, corpus, audit = build_filter_decisions(
        [doc_ai, doc_twin_no_kw, doc_non_ai, doc_blocked, doc_fnr],
        reviews,
        policy_v5(),
        ONTOLOGY,
        ALLOWED_SOURCES,
        tier1_filter_spec=LEXICON,
        fnr_validation_report=_pass_fnr_report(["bv5"]),
        twin_pairs=[("bv1", "bv2", 0.95)],
    )
    by_mid = {r["membership_id"]: r for r in rows}

    # m1: human INCLUDE
    assert by_mid["m1"]["filter_decision"] == "INCLUDE"
    # m2: pulled into CONTENT_REVIEW_REQUIRED via connected-components twin propagation from bv1
    assert by_mid["m2"]["filter_decision"] is None
    assert by_mid["m2"]["reason_code"] == "CONTENT_REVIEW_REQUIRED"
    # m3: non-AI, no review -> OUTSIDE_DOMAIN_TIER1_VERIFIED with provenance hashes
    assert by_mid["m3"]["filter_decision"] == "EXCLUDE"
    assert by_mid["m3"]["reason_code"] == "OUTSIDE_DOMAIN_TIER1_VERIFIED"
    basis_m3 = json.loads(by_mid["m3"]["basis_json"])
    assert basis_m3["tier1_filter_sha256"] and basis_m3["fnr_validation_report_sha256"]
    assert basis_m3["tier1_matched"] is False
    # m4: TITLE_SAPO_ONLY must stay BODY_REVIEW_BLOCKED (never overridden by Tier-1)
    assert by_mid["m4"]["filter_decision"] is None
    assert by_mid["m4"]["reason_code"] == "BODY_REVIEW_BLOCKED"
    # m5: FNR sample with human review -> uses human OUTSIDE_DOMAIN, not Tier-1
    assert by_mid["m5"]["reason_code"] == "OUTSIDE_DOMAIN"

    assert audit["audit_version"] == AUDIT_VERSION_V2
    assert set(audit["audit_membership_ids"]) == {"m1", "m3", "m5"}
    assert len(corpus) == 1


def test_v5_fail_closed_guards() -> None:
    doc = _make_doc("m1", "bv1", "Bài viết thể thao ngoài miền.")
    # Missing required v5 arguments
    with pytest.raises(ContractError, match="tier1_filter_spec"):
        build_filter_decisions([doc], [], policy_v5(), ONTOLOGY, ALLOWED_SOURCES)

    # FNR report FAIL
    with pytest.raises(ContractError, match="status == PASS"):
        build_filter_decisions(
            [doc],
            [],
            policy_v5(),
            ONTOLOGY,
            ALLOWED_SOURCES,
            tier1_filter_spec=LEXICON,
            fnr_validation_report={"status": "FAIL", "sample_size": 200, "sample_body_variant_ids": ["bv1"] * 200},
            twin_pairs=[],
        )

    # Missing human review for an FNR sample body_variant_id
    with pytest.raises(ContractError, match="FNR sample body_variant_id"):
        build_filter_decisions(
            [doc],
            [],
            policy_v5(),
            ONTOLOGY,
            ALLOWED_SOURCES,
            tier1_filter_spec=LEXICON,
            fnr_validation_report=_pass_fnr_report(["bv1"]),
            twin_pairs=[],
        )
