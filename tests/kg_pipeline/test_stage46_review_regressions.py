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


def test_v3_tuoitre_invalid_jsonld_with_owned_article_published_time_resolves():
    from kg_pipeline.stage_4_6 import publication_evidence

    raw = (
        b'<html><head>'
        b'<link rel="canonical" href="https://tuoitre.vn/bai-1.htm"/>'
        b'<meta property="article:published_time" content="2026-08-28T13:33:00+07:00"/>'
        b'<script type="application/ld+json">{"@type":"NewsArticle","description":"line1\nline2","datePublished":"2026-08-28T13:33:00+07:00"}</script>'
        b'</head></html>'
    )
    ev = publication_evidence(raw, ["https://tuoitre.vn/bai-1.htm"])
    assert ev["status"] == "PASS"
    assert ev["jsonld_invalid"] is True
    assert ev["day"] == "2026-08-28"


def test_v3_tuoitre_invalid_jsonld_without_owned_canonical_stays_pending():
    from kg_pipeline.stage_4_6 import publication_evidence

    raw = (
        b'<html><head>'
        b'<link rel="canonical" href="https://tuoitre.vn/other.htm"/>'
        b'<meta property="article:published_time" content="2026-08-28T13:33:00+07:00"/>'
        b'<script type="application/ld+json">{"@type":"NewsArticle","description":"line1\nline2"}</script>'
        b'</head></html>'
    )
    ev = publication_evidence(raw, ["https://tuoitre.vn/bai-1.htm"])
    assert ev["status"] == "PUBLICATION_IDENTITY_CONFLICT"


def test_v3_vnexpress_pubdate_and_its_publication_match_resolves():
    from kg_pipeline.stage_4_6 import publication_evidence

    raw = (
        b'<html><head>'
        b'<link rel="canonical" href="https://vnexpress.net/bai-2.html"/>'
        b'<meta content="2026-03-31T09:34:58+07:00" itemprop="datePublished" name="pubdate"/>'
        b'<meta name="its_publication" content="1774924498"/>'
        b'</head></html>'
    )
    ev = publication_evidence(raw, ["https://vnexpress.net/bai-2.html"])
    assert ev["status"] == "PASS"
    assert ev["day"] == "2026-03-31"


def test_v3_vnexpress_conflicting_its_publication_stays_pending():
    from kg_pipeline.stage_4_6 import publication_evidence

    raw = (
        b'<html><head>'
        b'<link rel="canonical" href="https://vnexpress.net/bai-2.html"/>'
        b'<meta content="2026-03-31T09:34:58+07:00" itemprop="datePublished" name="pubdate"/>'
        b'<meta name="its_publication" content="1774924500"/>'
        b'</head></html>'
    )
    ev = publication_evidence(raw, ["https://vnexpress.net/bai-2.html"])
    assert ev["status"] == "PUBLICATION_CONFLICT"


def test_v3_duplicate_meta_conflicting_and_lastmod_only_stay_pending():
    from kg_pipeline.stage_4_6 import publication_evidence

    dup = (
        b'<html><head>'
        b'<link rel="canonical" href="https://example.org/a"/>'
        b'<meta property="article:published_time" content="2026-03-01T10:00:00+07:00"/>'
        b'<meta property="article:published_time" content="2026-03-02T10:00:00+07:00"/>'
        b'</head></html>'
    )
    assert publication_evidence(dup, ["https://example.org/a"])["status"] == "PUBLICATION_CONFLICT"

    lastmod_only = (
        b'<html><head>'
        b'<link rel="canonical" href="https://example.org/a"/>'
        b'<meta content="2026-03-01T10:00:00+07:00" itemprop="dateModified" name="lastmod"/>'
        b'</head></html>'
    )
    assert publication_evidence(lastmod_only, ["https://example.org/a"])["status"] == "PUBLICATION_MISSING_OR_UNOWNED"


@pytest.mark.parametrize(
    ("utc_iso", "expected_day", "expected_decision"),
    [
        ("2025-02-28T16:59:59+00:00", "2025-02-28", "EXCLUDE"),
        ("2025-02-28T17:00:00+00:00", "2025-03-01", "INCLUDE"),
        ("2026-08-31T16:59:59+00:00", "2026-08-31", "INCLUDE"),
        ("2026-08-31T17:00:00+00:00", "2026-09-01", "EXCLUDE"),
    ],
)
def test_v3_utc_plus_7_window_boundaries(utc_iso, expected_day, expected_decision):
    d = document()
    raw = (
        b'<html><head>'
        b'<link rel="canonical" href="https://example.org/a"/>'
        + f'<meta property="article:published_time" content="{utc_iso}"/>'.encode("utf-8")
        + b'</head></html>'
    )
    d["raw_bytes"] = raw
    d["raw_blob_sha256"] = hashlib.sha256(raw).hexdigest()
    rows, _, _ = evaluate([d], [review(d)])
    assert rows[0]["publication_day"] == expected_day
    assert rows[0]["filter_decision"] == expected_decision


def test_v3_narrowed_rules_reject_single_meta_and_arbitrary_jsonld_syntax_error():
    from kg_pipeline.stage_4_6 import publication_evidence

    # 1. its_publication alone MUST NOT pass
    only_its = (
        b'<html><head>'
        b'<link rel="canonical" href="https://vnexpress.net/bai-2.html"/>'
        b'<meta name="its_publication" content="1774924498"/>'
        b'</head></html>'
    )
    assert publication_evidence(only_its, ["https://vnexpress.net/bai-2.html"])["status"] == "PUBLICATION_MISSING_OR_UNOWNED"

    # 2. pubdate alone MUST NOT pass
    only_pubdate = (
        b'<html><head>'
        b'<link rel="canonical" href="https://vnexpress.net/bai-2.html"/>'
        b'<meta content="2026-03-31T09:34:58+07:00" itemprop="datePublished" name="pubdate"/>'
        b'</head></html>'
    )
    assert publication_evidence(only_pubdate, ["https://vnexpress.net/bai-2.html"])["status"] == "PUBLICATION_MISSING_OR_UNOWNED"

    # 3. Arbitrary JSON-LD syntax error (not control character) MUST NOT fall back to article:published_time
    broken_jsonld = (
        b'<html><head>'
        b'<link rel="canonical" href="https://tuoitre.vn/bai-1.htm"/>'
        b'<meta property="article:published_time" content="2026-08-28T13:33:00+07:00"/>'
        b'<script type="application/ld+json">{"@type":"NewsArticle", broken_syntax}</script>'
        b'</head></html>'
    )
    assert publication_evidence(broken_jsonld, ["https://tuoitre.vn/bai-1.htm"])["status"] == "PUBLICATION_INVALID_JSONLD"


def test_prepare_stage46_package_policy_sync():
    from pathlib import Path
    import importlib.util

    repo = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("prepare_stage46_package", repo / "scripts/prepare_stage46_package.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    policy, digest = mod.load_and_verify_policy(repo / "config/filter_policy_v3.yaml")
    assert policy["rule_version"] == "publication_content_review_v3"
    assert len(digest) == 64

    with pytest.raises(ValueError, match="does not match any supported runtime Stage 4.6 policy"):
        mod.load_and_verify_policy(repo / "config/filter_policy_v2.yaml")
