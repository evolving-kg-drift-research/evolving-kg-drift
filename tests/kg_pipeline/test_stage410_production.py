from __future__ import annotations

from pathlib import Path

import pyarrow.parquet as pq
import pytest

from kg_pipeline import stage410_production as stage


def versions(tmp_path: Path, with_time: bool = True) -> list[dict]:
    html = tmp_path / "source.html"
    html.write_text(
        '<meta property="article:published_time" content="2025-01-01T00:00:00Z">'
        if with_time
        else "unknown"
    )
    q = dict(source_id="vnexpress_sohoa", body_text_sha256=stage.sha256_text("ABC"))
    direct = dict(
        raw_html_path=str(html),
        retrieval_id="r1",
        raw_blob_sha256=stage.sha256_file(html),
        retrieved_at_real="2026-01-01T00:00:00Z",
        source_url="https://vnexpress.net/a",
        evidence_record_sha256=stage.sha256_text("record"),
        evidence_path="fixture",
        evidence_locator="line:1",
    )
    archive = dict(
        direct,
        retrieval_id="r2",
        archive_datetime="2025-02-01T00:00:00Z",
        adapter_version=stage.WAYBACK_CAPTURE_ADAPTER_VERSION,
    )
    return stage.inspect_sources(
        "bv", q, "ABC", [direct, archive] if with_time else [direct]
    )


@pytest.mark.parametrize("eligible", [True, False])
def test_only_temporal_artifacts(tmp_path: Path, eligible: bool) -> None:
    sv = versions(tmp_path, eligible)
    if eligible:
        assert sv[0]["clock"]["temporal_eligible"]
        assert stage.preferred(sv)[0]["retrieval_id"] == "r2"
    claims = [
        dict(
            body_variant_id="bv",
            claim_id="c1",
            evidence_span_start=0,
            evidence_span_end=3,
            evidence_text_hash=stage.sha256_text("ABC"),
            assertion_status="NEGATED",
            is_negative=True,
            is_speculative=False,
            valid_from_inferred=False,
        )
    ]
    result = stage.normalize(tmp_path, claims, sv)
    assert result["verified_claim_count"] == int(eligible)
    row = pq.read_table(tmp_path / "claims_temporal.parquet").to_pylist()[0]
    assert row["assertion_status"] == "NEGATED"
    assert row["retrieval_id"] == ("r2" if eligible else "r1")
    assert (row["evidence_observed_at"] is not None) == eligible
    assert {p.name for p in tmp_path.glob("*.parquet")} == {
        "claims_temporal.parquet",
        "evidence_time_provenance.parquet",
    }
    assert (tmp_path / "temporal_extraction_audit.csv").exists()
    with pytest.raises(FileExistsError):
        stage.run(tmp_path, production=True)


def test_bad_html(tmp_path: Path) -> None:
    sv = versions(tmp_path)[0]
    Path(sv["raw_html_path"]).write_text("changed")
    with pytest.raises(ValueError, match="Unbound"):
        stage._clock(sv, {"decision": "INCLUDE"})


def test_sample_filter_and_order() -> None:
    flags = [
        dict(
            claim_id=str(i),
            subject="A",
            object="B",
            body_variant_id="a",
            evidence_quote="AB",
            categories=["x", "y"],
        )
        for i in range(65)
    ]
    claims = [
        dict(
            f,
            source_id="s",
            relation_id="works_at",
            assertion_status="ASSERTED" if i < 63 else "HEDGED",
            evidence_span_start=0,
            evidence_span_end=2,
            evidence_text_hash=stage.sha256_text("AB"),
        )
        for i, f in enumerate(flags)
    ]
    population, sample = stage.candidates(claims, flags)
    assert len(population) == 65 and len(sample) == 59
    assert all(x["assertion_status"] == "ASSERTED" for x in sample)
    assert sample == stage.candidates(claims, flags[::-1])[1]


@pytest.mark.parametrize("field", ["headline", "description", "keywords", "other"])
def test_jsonld_text_crlf_only(field: str) -> None:
    html = (
        f'<script type="application/ld+json">{{"@type":"NewsArticle","{field}":"line\n2",'
        '"datePublished":"2025-01-01T10:00:00+07:00"}</script>'
    ).encode()
    result = stage.publisher_date(html)
    if field == "other":
        assert result is None
    else:
        assert (
            result and result[0].hour == 3 and result[2] == "newsarticle_text_crlf_v1"
        )
    assert stage.publisher_date(html.replace(b"+07:00", b"")) is None
    assert stage.publisher_date(html.replace(b"10:00", b"10:\n00")) is None
    assert stage.publisher_date(html + html) is None
    assert stage.publisher_date(html.replace(b"datePublished", b"dateModified")) is None
