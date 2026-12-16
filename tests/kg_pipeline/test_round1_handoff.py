from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from kg_pipeline import stage_4_10_to_4_18_prod as pipeline
from kg_pipeline.hashing import sha256_file, sha256_text


@pytest.mark.parametrize("status,retrieved", [
    ("INCLUDE", None), ("INCLUDE", "2026-01-02T10:00:00"), ("EXCLUDE", "2026-01-02T10:00:00Z"),
    ("", "2026-01-02T10:00:00Z"),
])
def test_tier2_requires_authoritative_include_and_real_retrieval(status: str, retrieved: str | None) -> None:
    result = pipeline.resolve_article_temporal_v2(
        {"body_variant_id": "b", "source_id": "genk_ai_tech", "review_status": "INCLUDE",
         "published_at_declared": "2026-01-01T12:00:00Z", "retrieved_at_real": retrieved},
        {}, {"b": status} if status else {},
    )
    assert not result["temporal_eligible"]
    assert result["evidence_observed_at"] is None


def test_no_combined_production(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="4.10"):
        pipeline.run_stage_4_10_to_4_18(
            mode="production", claims_jsonl=tmp_path, s46_dates_jsonl=tmp_path, s46_decisions_jsonl=None,
            s44_tables_dir=None, s44_workspace_dir=None, body_workspace_dir=tmp_path, expansion_workspaces=None,
            ontology_yaml=tmp_path, out_dir=tmp_path / "run",
        )
    assert not (tmp_path / "run").exists()


@pytest.mark.parametrize("occupied", [True, False])
def test_neo4j_refuses_existing_nodes_and_rolls_back_dev(occupied: bool) -> None:
    driver = MagicMock()
    session = driver.session.return_value.__enter__.return_value
    tx = session.begin_transaction.return_value.__enter__.return_value
    tx.run.return_value.single.return_value = {"c": int(occupied)}
    session.run.return_value.single.return_value = {"c": 0}
    with patch("neo4j.GraphDatabase.driver", return_value=driver):
        args = dict(uri="bolt://localhost", user="test", password="", database="kg-parity-s418", cleanup_after=True)
        if occupied:
            with pytest.raises(ValueError, match="empty"):
                pipeline._materialize_and_verify_neo4j({"T01": []}, **args)
            assert tx.run.call_count == 1
        else:
            pipeline._materialize_and_verify_neo4j({"T01": []}, **args)
            tx.rollback.assert_called_once()
    tx.commit.assert_not_called()
    assert "DELETE" not in str(driver.mock_calls)


def fixture_bundle(tmp_path: Path) -> dict[str, Any]:
    articles, sources, decisions = [], [], []
    for aid in ("v5", "manual", "unknown"):
        text = f"Alice works at Org {aid}."
        html = tmp_path / f"{aid}.html"
        html.write_text('<script type="application/ld+json">{"@type":"Article",'
                        '"datePublished":"2025-05-01T04:00:00Z","dateModified":"2025-05-01T04:10:00Z"}'
                        f'</script>{text}', encoding="utf-8")
        claim = {"subject": "Alice", "object": f"Org {aid}", "relation_id": "works_at",
                 "evidence_quote": text, "subject_type": "Person", "object_type": "Organization",
                 "span_verified": True, "strict_ontology_valid": True}
        article = {"body_variant_id": aid, "body_text_sha256": sha256_text(text), "claims": [claim]}
        if aid == "manual":
            article.update(extractor_version=pipeline.MANUAL, decision_id="approval")
            claim.update(claim_id="accepted", extractor_version=pipeline.MANUAL, evidence_span_start=0,
                         evidence_span_end=len(text), evidence_text_hash=sha256_text(text),
                         is_negative=False, is_speculative=False, assertion_status="ASSERTED")
        else:
            article["cache_key"] = sha256_text(aid)
        articles.append(article)
        decisions.append({"body_variant_id": aid, "decision": "INCLUDE", "body_text_sha256": sha256_text(text),
                          "source_id": "genk_ai_tech"})
        sources.append({"body_variant_id": aid, "source_version_id": f"sv-{aid}", "source_id": "genk_ai_tech",
                        "source_url": f"https://example.test/{aid}", "body_sha256": sha256_text(text),
                        "clean_text": text, "raw_html_path": str(html), "raw_blob_sha256": sha256_file(html),
                        "retrieval_id": f"ret-{aid}", "retrieved_at_real": None if aid == "unknown" else "2025-06-01T00:00:00Z"})
    sources[0].update(archive_datetime="2025-05-03T05:00:00Z",
                      adapter_version="historical_wayback_memento_capture_v1")
    return {"scope": "fixture", "articles": articles, "source_versions": sources, "decisions": decisions,
            "review": {"decision_id": "approval", "accepted": ["accepted"], "review_required": ["pending"],
                       "status": "APPROVED"}}


def test_fixture_only_mixed_lineage_and_no_loss(tmp_path: Path) -> None:
    from kg_pipeline.stage410_handoff import run_stage410_fixture

    payload = fixture_bundle(tmp_path)
    run = tmp_path / "first"
    report = run_stage410_fixture(payload, run)
    assert report["input_claim_count"] == 3 and report["verified_claim_count"] == 2
    ct = {r["claim_id"]: r for r in pq.read_table(run / "claims_temporal.parquet").to_pylist()}
    assert ct["accepted"]["evidence_time_confidence"] == 0.75
    assert ct["v5__c000"]["evidence_time_confidence"] == 0.96
    assert ct["unknown__c000"]["evidence_observed_at"] is None
    sidecar = json.loads((run / "handoff.json").read_bytes())
    assert set(sidecar["lineage"]) == set(ct)
    assert sidecar["lineage"]["accepted"]["decision_id"] == "approval"
    assert sidecar["lineage"]["accepted"]["extractor_version"] == pipeline.MANUAL
    assert sidecar["lineage"]["v5__c000"]["cache_key"] == sha256_text("v5")
    assert sidecar["time_audit"]["manual"]["modified_after_publication"]
    assert not (run / "fact_versions.parquet").exists()
    with pytest.raises(FileExistsError):
        run_stage410_fixture(payload, run)


@pytest.mark.parametrize("problem", ["production", "duplicate", "hash", "span", "review", "assertion", "archive", "source"])
def test_fixture_rejects_invalid_inputs(tmp_path: Path, problem: str) -> None:
    from kg_pipeline.stage410_handoff import run_stage410_fixture

    payload = fixture_bundle(tmp_path)
    manual = payload["articles"][1]["claims"][0]
    if problem == "production":
        payload["scope"] = "production"
    elif problem == "duplicate":
        payload["articles"].append(payload["articles"][0])
    elif problem == "hash":
        payload["source_versions"][0]["raw_blob_sha256"] = sha256_text("wrong")
    elif problem == "span":
        manual["evidence_span_end"] -= 1
    elif problem == "review":
        manual["claim_id"] = "pending"
    elif problem == "assertion":
        manual["is_negative"] = True
    elif problem == "archive":
        payload["source_versions"][0]["adapter_version"] = None
    elif problem == "source":
        payload["decisions"][0]["decision"] = "EXCLUDE"
    with pytest.raises(ValueError):
        run_stage410_fixture(payload, tmp_path / "new")
    assert not (tmp_path / "new" / "handoff.json").is_file()


@pytest.mark.parametrize("field", ["mapping_available_at", "accepted_into_kg_at"])
def test_future_mapping_or_acceptance_cannot_retract_visible_fact(field: str) -> None:
    fact = {"subject_id": "x", "object_id": "y", "relation": "works_at", "assertion_status": "ASSERTED",
            "fact_version_id": "1", "logical_fact_id": "L", "evidence_observed_at": "2025-01-01T00:00:00Z"}
    later = {**fact, "fact_version_id": "2", "revision_type": "RETRACT", field: "2026-01-01T00:00:00Z"}
    edges, exclusions = pipeline.project_snapshot_edges_strict_3b1([fact, later], "2025-06-01T00:00:00Z")
    assert len(edges) == 1
    assert [e["field"] for e in exclusions] == [field]


def test_unresolved_quote_is_never_default_asserted() -> None:
    for quote in ("", "Apple phủ nhận tin đang đàm phán thương vụ."):
        with pytest.raises(ValueError):
            pipeline.claim_assertion({"evidence_quote": quote}, pipeline.V5)


def test_capture_and_retrieval_remain_on_same_row(tmp_path: Path) -> None:
    sha = sha256_text("html")
    rows = [
        {"raw_blob_sha256": sha, "retrieval_id": "first", "archive_datetime": None,
         "retrieved_at_real": "2025-01-01T00:00:00Z"},
        {"raw_blob_sha256": sha, "retrieval_id": "archive", "archive_datetime": "2025-02-01T00:00:00Z",
         "retrieved_at_real": "2025-03-01T00:00:00Z"},
    ]
    pq.write_table(pa.Table.from_pylist(rows), tmp_path / "retrievals.parquet")
    membership = {"body_variant_id": "bound", "raw_blob_sha256": sha}
    pq.write_table(pa.Table.from_pylist([membership]), tmp_path / "document_memberships.parquet")
    pq.write_table(pa.Table.from_pylist([{"content_hash_sha256": sha}]), tmp_path / "raw_source_versions.parquet")
    index = pipeline.load_s44_provenance_index(tmp_path)
    assert index["ret_by_hash"][sha]["retrieval_id"] == "archive"
    assert index["ret_by_hash"][sha]["retrieved_at_real"].month == 3
    detached = pipeline.resolve_article_temporal_v2(
        {**membership, "body_variant_id": "other", "source_id": "genk_ai_tech", "publication_day": "2025-01-01"},
        index, {"other": "INCLUDE"},
    )
    assert detached["evidence_observed_at"] is None


def test_no_publication_from_queue_date_or_acquisition() -> None:
    meta = {"source_id": "genk_ai_tech", "body_variant_id": "b", "publication_day": "2025-01-01",
            "retrieved_at_real": "2025-03-01T00:00:00Z", "evidence_observed_at": "2025-02-01T00:00:00Z"}
    assert not pipeline.resolve_article_temporal_v2(meta, {}, {"b": "INCLUDE"})["temporal_eligible"]
    meta["published_at_declared"] = "2025-03-02T00:00:00Z"
    result = pipeline.resolve_article_temporal_v2(meta, {}, {"b": "INCLUDE"})
    assert not result["temporal_eligible"]
    assert result["temporal_reason_code"] == "PUBLISHED_AFTER_RETRIEVED_FAIL_CLOSED"


def test_dryrun_cannot_commit() -> None:
    with patch("neo4j.GraphDatabase.driver") as driver, pytest.raises(ValueError, match="roll back"):
        pipeline._materialize_and_verify_neo4j(
            {}, uri="bolt://localhost", user="test", password="", database="test", cleanup_after=False,
        )
    driver.assert_not_called()
