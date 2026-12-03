from __future__ import annotations
import hashlib
import pytest
from test_stage46_activation import document, evaluate, review


@pytest.mark.parametrize("case", ["other_id", "canonical_conflict", "duplicate_date"])
def test_ambiguous_publication_never_resolves(case):
    d = document()
    raw = d["raw_bytes"]
    if case == "other_id":
        raw = raw.replace(b'"url":"https://example.org/a"', b'"@id":"https://example.org/other"')
    if case == "canonical_conflict":
        raw = raw.replace(b'href="https://example.org/a"', b'href="https://example.org/other"')
    if case == "duplicate_date":
        raw = raw.replace(b'"datePublished":', b'"datePublished":"2024-01-01T00:00:00Z","datePublished":')
    d["raw_bytes"] = raw
    d["raw_blob_sha256"] = hashlib.sha256(raw).hexdigest()
    rows, corpus, _ = evaluate([d], [review(d)])
    assert rows[0]["filter_decision"] is None
    assert not corpus


def test_wayback_url_identity_does_not_become_publication_date():
    d = document()
    d["urls"] = ["https://web.archive.org/web/20260901120000id_/https://example.org/a"]
    rows, corpus, _ = evaluate([d], [review(d)])
    assert rows[0]["filter_decision"] == "INCLUDE"
    assert rows[0]["publication_day"] == "2025-03-01"
    assert corpus
