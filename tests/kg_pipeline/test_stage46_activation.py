from __future__ import annotations

import copy
import hashlib
import importlib

import pytest


def engine():
    return importlib.import_module("kg_pipeline.stage_4_6")


def document(mid="m1", published="2025-03-01T00:00:00+07:00"):
    text = "Alpha developed the neural platform."
    raw = (
        '<link rel="canonical" href="https://example.org/a">'
        '<script type="application/ld+json">'
        '{"@type":"NewsArticle","url":"https://example.org/a","datePublished":"'
        + published
        + '"}</script>'
    ).encode()
    return dict(
        membership_id=mid,
        document_cluster_id="c1",
        body_variant_id="b1",
        body_text=text,
        body_text_sha256=hashlib.sha256(text.encode()).hexdigest(),
        raw_bytes=raw,
        raw_blob_sha256=hashlib.sha256(raw).hexdigest(),
        source_ids=["news"],
        urls=["https://example.org/a"],
        quality_flags=[],
    )


def review(d):
    return dict(
        body_variant_id="b1",
        body_text_sha256=d["body_text_sha256"],
        reviewer_id="fixture_reviewer",
        full_body_reviewed=True,
        domain_relevant=True,
        ontology_relation_possible=True,
        relation_ids=["developed_by"],
        spans=[
            dict(start=0, end=len(d["body_text"]), text_sha256=d["body_text_sha256"])
        ],
    )


def evaluate(docs, reviews):
    return engine().build_filter_decisions(
        docs,
        reviews,
        engine().default_policy(),
        {"relations": {"developed_by": {}}},
        {"news"},
    )


def test_missing_review_stays_pending_and_keywords_do_not_decide():
    d = document()
    rows, corpus, audit = evaluate([d], [])
    assert rows[0]["filter_decision"] is None
    assert rows[0]["reason_code"] == "CONTENT_REVIEW_REQUIRED"
    assert not corpus and audit["pending"] == 1
    rows, corpus, _ = evaluate([d], [review(d)])
    assert rows[0]["filter_decision"] == "INCLUDE"
    assert len(corpus) == 1


@pytest.mark.parametrize(
    "stamp,want",
    [
        ("2025-02-28T17:00:00Z", "INCLUDE"),
        ("2025-02-28T16:59:59Z", "EXCLUDE"),
        ("2026-08-31T16:59:59Z", "INCLUDE"),
        ("2026-08-31T17:00:00Z", "EXCLUDE"),
        ("2025-03-01T00:00:00", None),
    ],
)
def test_publication_boundary_uses_vietnam_day(stamp, want):
    d = document(published=stamp)
    rows, _, _ = evaluate([d], [review(d)])
    assert rows[0]["filter_decision"] == want


def test_related_article_date_is_not_publication_evidence():
    d = document()
    d["raw_bytes"] = d["raw_bytes"].replace(
        b'"url":"https://example.org/a"', b'"url":"https://example.org/other"'
    )
    d["raw_blob_sha256"] = hashlib.sha256(d["raw_bytes"]).hexdigest()
    rows, _, _ = evaluate([d], [review(d)])
    assert rows[0]["filter_decision"] is None


def test_conflicting_dates_never_fall_back_to_capture():
    d = document()
    d["raw_bytes"] += (
        b'<meta property="article:published_time" content="2026-04-01T00:00:00Z">'
    )
    d["raw_blob_sha256"] = hashlib.sha256(d["raw_bytes"]).hexdigest()
    d["archive_datetime"] = "2025-03-02T00:00:00Z"
    rows, _, _ = evaluate([d], [review(d)])
    assert rows[0]["reason_code"] == "PUBLICATION_CONFLICT"
    assert rows[0]["filter_decision"] is None


@pytest.mark.parametrize("flag", ["UNVERIFIED_ARTICLE_REGION_HOLD", "TITLE_SAPO_ONLY"])
def test_incomplete_body_cannot_be_repaired_by_review_boolean(flag):
    d = document()
    d["quality_flags"] = [flag]
    rows, _, _ = evaluate([d], [review(d)])
    assert rows[0]["reason_code"] == "BODY_REVIEW_BLOCKED"


def test_same_body_does_not_promote_outside_window_membership():
    a, b = document(), document("m2", "2024-01-01T00:00:00Z")
    rows, corpus, _ = evaluate([a, b], [review(a)])
    assert [r["filter_decision"] for r in rows] == ["INCLUDE", "EXCLUDE"]
    assert corpus[0]["eligible_membership_ids_json"] == '["m1"]'


@pytest.mark.parametrize("change", ["hash", "span", "relation", "duplicate"])
def test_invalid_review_is_fatal(change):
    d = document()
    r = review(d)
    if change == "hash":
        r["body_text_sha256"] = "0" * 64
    if change == "span":
        r["spans"][0]["end"] += 1
    if change == "relation":
        r["relation_ids"] = ["invented"]
    with pytest.raises(ValueError):
        evaluate([d], [r, copy.deepcopy(r)] if change == "duplicate" else [r])


def test_audit_attestation_is_bound_to_real_decisions():
    d = document()
    rows, corpus, audit = evaluate([d], [review(d)])
    assert not engine().audit_is_accepted(audit, {})
    att = dict(
        reviewer_id="independent_fixture",
        decision_sha256=audit["decision_sha256"],
        reviewed_membership_ids=audit["audit_membership_ids"],
        disagreements=[],
    )
    assert engine().audit_is_accepted(audit, att)
    att["decision_sha256"] = "0" * 64
    assert not engine().audit_is_accepted(audit, att)
    assert corpus and rows
