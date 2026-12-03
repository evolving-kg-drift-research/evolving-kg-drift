from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml

from kg_pipeline.contracts import CONTRACT_VERSION, ContractError, validate_document_membership_provenance, validate_foreign_keys
from kg_pipeline.evidence import IDENTITY_NORMALIZATION_VERSION, certify_body_variant_span
from kg_pipeline.gates import evaluate_gate_a, evaluate_m1_structure, validate_stage_4_4_gate
from kg_pipeline.hashing import sha256_text
from kg_pipeline.inventory import RAW_SOURCE_ID_RULE_VERSION, run_inventory, trace_raw_source_retrievals
from kg_pipeline.run import get_run_dir, init_run
from kg_pipeline.storage import read_json, write_parquet_immutable
from temporal.schema import ContractError as TemporalContractError


def test_inventory_preserves_two_retrievals_for_one_blob_and_extracts_one_body_variant(tmp_path, blob_writer, acquisition_log_writer):
    _, digest = blob_writer(tmp_path, "A sufficiently long fixture article body. " * 12)
    acquisition_log_writer(tmp_path, digest, count=2)
    init_run(tmp_path, "fixture_inventory", mode="inventory")

    result = run_inventory(tmp_path, "fixture_inventory", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "fixture_inventory")
    retrievals = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    bodies = pq.read_table(run_dir / "tables" / "body_variants.parquet").to_pylist()
    memberships = pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()

    assert result["raw_summary"]["raw_paths"] == 1
    assert len(retrievals) == 2
    assert len({row["retrieval_id"] for row in retrievals}) == 2
    assert len(bodies) == 1
    assert len(memberships) == 1
    assert "retrieval_" in memberships[0]["retrieval_ids_json"]


def test_inventory_runner_and_cli_tuoitre_v3_artifacts_and_input_lock_parity(tmp_path, blob_writer):
    from kg_pipeline.cli import main as cli_main

    emag_html = (
        '<!doctype html><html><head>'
        '<link rel="canonical" href="https://tuoitre.vn/longform-emag-1.htm"/>'
        '<meta property="article:published_time" content="2025-11-24T11:15:00+07:00"/>'
        '</head><body>'
        '<div class="detail-content contentOuter sp-detail-content" data-role="content">'
        '<p>Viettel AI develops Vietnamese LLM for enterprise search across government agencies.</p>'
        '</div></body></html>'
    )
    _, digest = blob_writer(tmp_path, emag_html)
    (tmp_path / "logs").mkdir(exist_ok=True)
    log_record = {
        "event_id": "fetch-tt-emag-1",
        "status": "SUCCESS",
        "payload_sha256": digest,
        "source_id": "tuoitre_congnghe",
        "final_url": "https://tuoitre.vn/longform-emag-1.htm",
        "retrieved_at_real": "2026-09-01T10:00:00Z",
    }
    (tmp_path / "logs" / "acq.jsonl").write_text(json.dumps(log_record) + "\n", encoding="utf-8")

    # 1. Default v2 path via run_inventory keeps UNVERIFIED_ARTICLE_REGION_HOLD and v2 provenance
    init_run(tmp_path, "fixture_tt_v2", mode="inventory")
    run_inventory(tmp_path, "fixture_tt_v2", verify_inputs=False)
    dir_v2 = get_run_dir(tmp_path, "fixture_tt_v2")
    bodies_v2 = pq.read_table(dir_v2 / "tables" / "body_variants.parquet").to_pylist()
    lock_v2 = read_json(dir_v2 / "inputs" / "input_lock.json")
    flags_v2 = json.loads(bodies_v2[0]["quality_flags_json"])
    assert "UNVERIFIED_ARTICLE_REGION_HOLD" in flags_v2
    assert bodies_v2[0]["parser_version"] == lock_v2["body_parser_version"] == "html_body_extract_v2"

    # 2. v3 path via CLI passes --tuoitre-parser-version tuoitre_parser_v3 to run_inventory
    init_run(tmp_path, "fixture_tt_v3", mode="inventory")
    rc = cli_main([
        "--repo-root", str(tmp_path),
        "inventory",
        "--run", "fixture_tt_v3",
        "--tuoitre-parser-version", "tuoitre_parser_v3",
    ])
    assert rc == 0
    dir_v3 = get_run_dir(tmp_path, "fixture_tt_v3")
    bodies_v3 = pq.read_table(dir_v3 / "tables" / "body_variants.parquet").to_pylist()
    memberships_v3 = pq.read_table(dir_v3 / "tables" / "document_memberships.parquet").to_pylist()
    lock_v3 = read_json(dir_v3 / "inputs" / "input_lock.json")
    flags_v3 = json.loads(bodies_v3[0]["quality_flags_json"])

    assert "UNVERIFIED_ARTICLE_REGION_HOLD" not in flags_v3
    assert "VERIFIED_EMAGAZINE_REGION" in flags_v3
    assert "MISSING_TITLE" in flags_v3
    assert "MISSING_SAPO" in flags_v3
    assert bodies_v3[0]["parser_version"] == lock_v3["body_parser_version"] == "html_body_extract_v2+tuoitre_parser_v3"
    assert bodies_v3[0]["body_text_sha256"] == bodies_v2[0]["body_text_sha256"]
    assert bodies_v3[0]["body_variant_id"] != bodies_v2[0]["body_variant_id"]
    assert memberships_v3[0]["body_variant_id"] == bodies_v3[0]["body_variant_id"]


def test_genuine_repeated_fetch_same_bytes_different_publishers(tmp_path, blob_writer):
    _, digest = blob_writer(tmp_path, "A duplicated news piece")
    (tmp_path / "logs").mkdir()
    records = [
        {
            "event_id": "fetch-A",
            "status": "SUCCESS",
            "payload_sha256": digest,
            "source_id": "publisher_A",
            "final_url": "https://pubA.test/news",
            "retrieved_at_real": "2026-09-01T10:00:00Z"
        },
        {
            "event_id": "fetch-B",
            "status": "SUCCESS",
            "payload_sha256": digest,
            "source_id": "publisher_B",
            "final_url": "https://pubB.test/news",
            "retrieved_at_real": "2026-09-02T11:00:00Z"
        }
    ]
    (tmp_path / "logs/acquisition.jsonl").write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    init_run(tmp_path, "multi_pub_run", mode="inventory")
    run_inventory(tmp_path, "multi_pub_run", verify_inputs=False)

    run_dir = get_run_dir(tmp_path, "multi_pub_run")
    retrievals = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()

    # Assert two distinct retrievals from the two publishers, even though it's the exact same bytes
    assert len(retrievals) == 2
    sources = {r["source_id"] for r in retrievals}
    assert sources == {"publisher_A", "publisher_B"}
    assert all(r["strict_source_input_eligible"] is True for r in retrievals)

def test_same_event_appears_in_two_places(tmp_path, blob_writer):
    _, digest = blob_writer(tmp_path, "Some content")
    (tmp_path / "logs").mkdir()
    record = {
        "event_id": "fetch-1",
        "status": "SUCCESS",
        "payload_sha256": digest,
        "source_id": "publisher",
        "final_url": "https://pub.test/page",
        "retrieved_at_real": "2026-09-01T10:00:00Z"
    }

    (tmp_path / "logs/acquisition1.jsonl").write_text(json.dumps(record), encoding="utf-8")
    (tmp_path / "logs/acquisition2.jsonl").write_text(json.dumps(record), encoding="utf-8")

    init_run(tmp_path, "dup_event_run", mode="inventory")
    run_inventory(tmp_path, "dup_event_run", verify_inputs=False)

    run_dir = get_run_dir(tmp_path, "dup_event_run")
    retrievals = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()

    # We should have two identical semantic retrievals generated because they come from different locator paths,
    # but they share the exact same payload. However, since the record identifier and json bytes are the same,
    # but the path is different, the stable ID generator might treat them as different due to the locator path included.
    # Wait, the R2 plan says "Test cùng event xuất hiện hai nơi". If they appear in two places, they should be
    # represented but one might be de-duplicated or kept as 2 distinct provenance ledgers.
    # Actually, they form two entries in retrievals right now due to different evidence_path.
    assert len(retrievals) == 2

def test_partial_and_strict_timestamps_ledger(tmp_path, blob_writer):
    _, digest = blob_writer(tmp_path, "Timestamps test")
    (tmp_path / "logs").mkdir()
    records = [
        {
            "event_id": "strict-fetch",
            "status": "SUCCESS",
            "payload_sha256": digest,
            "source_id": "publisher",
            "final_url": "https://pub.test/strict",
            "retrieved_at_real": "2026-09-01T10:00:00+00:00" # Valid timezone
        },
        {
            "event_id": "partial-fetch-no-tz",
            "status": "SUCCESS",
            "payload_sha256": digest,
            "source_id": "publisher",
            "final_url": "https://pub.test/partial",
            "retrieved_at_real": "2026-09-01T10:00:00" # Missing timezone
        },
        {
            "event_id": "partial-fetch-fake",
            "status": "SUCCESS",
            "payload_sha256": digest,
            "source_id": "publisher",
            "final_url": "https://pub.test/fake",
            # No retrieved_at_real at all, just fake report info
            "mtime": "2026-09-01"
        }
    ]
    (tmp_path / "logs/acquisition.jsonl").write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    init_run(tmp_path, "partial_strict_run", mode="inventory")
    run_inventory(tmp_path, "partial_strict_run", verify_inputs=False)

    run_dir = get_run_dir(tmp_path, "partial_strict_run")
    retrievals = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()

    assert len(retrievals) == 3
    strict = [r for r in retrievals if r["strict_source_input_eligible"] is True]
    assert len(strict) == 1
    assert strict[0]["provenance_status"] == "VERIFIED_ACQUISITION_EVIDENCE"

    partial_no_tz = [r for r in retrievals if r["provenance_status"] == "INVALID_ACQUISITION_TIME_MISSING_TZ"]
    assert len(partial_no_tz) == 1
    assert partial_no_tz[0]["strict_source_input_eligible"] is False

    partial_unknown = [r for r in retrievals if r["provenance_status"] == "PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN"]
    assert len(partial_unknown) == 1
    assert partial_unknown[0]["strict_source_input_eligible"] is False

def test_inventory_rerun_reuses_immutable_semantic_artifacts_and_never_changes_raw(tmp_path, blob_writer, acquisition_log_writer):
    raw_path, digest = blob_writer(tmp_path, "A sufficiently long fixture article body. " * 12)
    acquisition_log_writer(tmp_path, digest, count=1)
    original_bytes = raw_path.read_bytes()
    init_run(tmp_path, "fixture_rerun", mode="inventory")

    first = run_inventory(tmp_path, "fixture_rerun", verify_inputs=False)
    second = run_inventory(tmp_path, "fixture_rerun", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "fixture_rerun")
    manifest = read_json(run_dir / "tables" / "raw_inventory.parquet.manifest.json")

    assert raw_path.read_bytes() == original_bytes
    assert first["table_write_statuses"]["raw_inventory"] == "CREATED"
    assert second["table_write_statuses"]["raw_inventory"] == "REUSED"
    assert manifest["semantic_sha256"]


def test_inventory_body_variants_unicode_nfd_roundtrip_and_span_certification(
    tmp_path, blob_writer, acquisition_log_writer
):
    nfd_text = "Cafe\u0301 hired Zo\u00eb."
    _, digest = blob_writer(tmp_path, nfd_text)
    acquisition_log_writer(tmp_path, digest, count=1)
    init_run(tmp_path, "nfd_body_run", mode="inventory")

    run_inventory(tmp_path, "nfd_body_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "nfd_body_run")
    bv_table = pq.read_table(run_dir / "tables" / "body_variants.parquet")
    assert all(not field.nullable for field in bv_table.schema)

    bodies = bv_table.to_pylist()
    assert len(bodies) == 1
    row = bodies[0]
    assert row["extraction_status"] == "EXTRACTED"
    assert row["normalization_version"] == IDENTITY_NORMALIZATION_VERSION
    assert row["text_char_count"] == len(nfd_text)

    blob_text = (run_dir / row["body_blob_relative_path"]).read_bytes().decode("utf-8")
    assert blob_text == nfd_text
    assert sha256_text(blob_text) == row["body_text_sha256"]

    span_accented = certify_body_variant_span(row, blob_text, 0, 5)
    span_target = certify_body_variant_span(row, blob_text, 12, 15)
    assert blob_text[span_accented.start : span_accented.end] == "Cafe\u0301"
    assert blob_text[span_target.start : span_target.end] == "Zo\u00eb"
    assert span_target.text_sha256 == sha256_text("Zo\u00eb")
    assert span_target.clean_text_sha256 == row["body_text_sha256"]


def test_inventory_empty_and_non_text_inputs_emit_no_body_variant_but_record_ledger_and_membership(tmp_path):
    empty_html = b"<!doctype html><html><body><article>   </article></body></html>"
    binary_pdf = b"%PDF-1.4\x00\xff\xfe"
    for suffix, payload in ((".bin", empty_html), (".bin", binary_pdf)):
        digest = hashlib.sha256(payload).hexdigest()
        blob_path = tmp_path / "data" / "raw" / "stage_4_4" / "blobs" / "sha256" / digest[:2] / f"{digest}{suffix}"
        blob_path.parent.mkdir(parents=True, exist_ok=True)
        blob_path.write_bytes(payload)

    init_run(tmp_path, "empty_and_binary_run", mode="inventory")
    run_inventory(tmp_path, "empty_and_binary_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "empty_and_binary_run")

    bodies = pq.read_table(run_dir / "tables" / "body_variants.parquet").to_pylist()
    ledger = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()
    memberships = pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()

    assert bodies == []
    body_issues = [row for row in ledger if row["issue_type"] == "BODY_EXTRACTION_NOT_READY"]
    assert len(body_issues) == 2
    assert {row["membership_status"] for row in memberships} == {"EMPTY_BODY", "NOT_APPLICABLE_NON_TEXT"}
    assert all(row["body_variant_id"] is None for row in memberships)


def test_historical_body_variants_readable_for_inventory_but_blocked_in_g2_and_span_certification(tmp_path):
    run_id = "historical_bv_audit_run"
    init_run(tmp_path, run_id, mode="inventory")
    run_dir = get_run_dir(tmp_path, run_id)

    text = "Legacy VnExpress body without normalization_version."
    body_hash = sha256_text(text)
    rel_path = f"body_blobs/sha256/{body_hash[:2]}/{body_hash}.txt"
    blob_path = run_dir / rel_path
    blob_path.parent.mkdir(parents=True, exist_ok=True)
    blob_path.write_bytes(text.encode("utf-8"))

    legacy_schema = pa.schema([
        pa.field("schema_version", pa.string()),
        pa.field("body_variant_id", pa.string()),
        pa.field("body_text_sha256", pa.string()),
        pa.field("body_blob_relative_path", pa.string()),
        pa.field("parser_version", pa.string()),
        pa.field("parser_fingerprint_sha256", pa.string()),
        pa.field("decoder", pa.string()),
        pa.field("selector", pa.string()),
        pa.field("text_char_count", pa.int64()),
        pa.field("extraction_status", pa.string()),
        pa.field("quality_flags_json", pa.string()),
    ])
    legacy_row = {
        "schema_version": CONTRACT_VERSION,
        "body_variant_id": "bv_legacy_hist_1",
        "body_text_sha256": body_hash,
        "body_blob_relative_path": rel_path,
        "parser_version": "html_body_extract_v1",
        "parser_fingerprint_sha256": "c" * 64,
        "decoder": "utf-8",
        "selector": "article",
        "text_char_count": len(text),
        "extraction_status": "EXTRACTED",
        "quality_flags_json": '["BODY_EXTRACTED"]',
    }
    bv_path = run_dir / "tables" / "body_variants.parquet"
    bv_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist([legacy_row], schema=legacy_schema), bv_path)

    # Readable for inventory inspection without retroactive backfill.
    inventory_rows = pq.read_table(bv_path).to_pylist()
    assert len(inventory_rows) == 1
    assert "normalization_version" not in inventory_rows[0]

    # Direct span certification fails closed.
    loaded_text = blob_path.read_bytes().decode("utf-8")
    with pytest.raises(TemporalContractError, match="body_variants.normalization_version"):
        certify_body_variant_span(inventory_rows[0], loaded_text, 0, 6)

    # Downstream G2-002 also blocks missing normalization_version instead of defaulting.
    write_parquet_immutable(
        run_dir / "tables" / "extracted_claims.parquet",
        "extracted_claims",
        [
            {
                "schema_version": CONTRACT_VERSION,
                "claim_id": "claim_hist_1",
                "body_variant_id": "bv_legacy_hist_1",
                "source_id": "vnexpress_sohoa",
                "subject_mention": "Legacy",
                "relation_name": "is_CEO_of",
                "object_mention": "VnExpress",
                "evidence_span_start": 0,
                "evidence_span_end": 6,
                "evidence_text_hash": sha256_text("Legacy"),
                "valid_from_extracted": None,
                "valid_to_extracted": None,
                "is_negative": False,
                "is_speculative": False,
                "event_stage": None,
                "org_role": None,
                "role_qualifier": None,
                "tenure_cycle_id": None,
                "release_edition_key": None,
                "announced_at_extracted": None,
                "valid_from_inferred": False,
                "ontology_version": "1.1",
            }
        ],
    )
    report = evaluate_m1_structure(tmp_path, run_id)
    g2_002 = next(check for check in report["checks"] if check["check_id"] == "G2-002")
    assert g2_002["status"] == "FAIL"
    assert "body_variants.normalization_version" in g2_002["detail"]


def test_inventory_emits_source_registry_from_sources_yaml_and_is_order_independent(tmp_path):
    sources_cfg = tmp_path / "config" / "sources.yaml"
    sources_cfg.parent.mkdir(parents=True, exist_ok=True)
    forward_doc = {
        "source_registry_version": "1.0.0",
        "sources": {
            "vnexpress_sohoa": {
                "source_id": "vnexpress_sohoa",
                "name": "VnExpress So Hoa",
                "domain": "vnexpress.net",
                "source_type": "news",
                "rss": "https://vnexpress.net/rss/so-hoa.rss",
                "enabled": True,
                "trust_notes": "Primary tech section",
                "archive_availability": "unknown",
                "robots_legal_notes": "check_before_crawl",
            },
            "tuoitre_congnghe": {
                "source_id": "tuoitre_congnghe",
                "name": "Tuoi Tre Cong Nghe",
                "domain": "tuoitre.vn",
                "source_type": "news",
                "rss": "https://tuoitre.vn/rss/nhip-song-so.rss",
                "enabled": True,
                "trust_notes": None,
                "archive_availability": None,
                "robots_legal_notes": None,
            },
            "manual_archive": {
                "source_id": "manual_archive",
                "name": "Manual Archive Feedless",
                "domain": "archive.example.org",
                "source_type": "archive",
                "rss": None,
                "enabled": False,
                "trust_notes": None,
                "archive_availability": "high",
                "robots_legal_notes": None,
            },
        },
    }
    sources_cfg.write_text(yaml.safe_dump(forward_doc, sort_keys=False), encoding="utf-8")

    init_run(tmp_path, "src_reg_forward", mode="inventory")
    res_a = run_inventory(tmp_path, "src_reg_forward", verify_inputs=False)
    run_a = get_run_dir(tmp_path, "src_reg_forward")
    table_a = pq.read_table(run_a / "tables" / "source_registry.parquet")
    rows_a = table_a.to_pylist()
    manifest_a = read_json(run_a / "tables" / "source_registry.parquet.manifest.json")

    assert res_a["raw_summary"]["source_registry"] == 3
    assert [row["source_id"] for row in rows_a] == ["manual_archive", "tuoitre_congnghe", "vnexpress_sohoa"]
    assert table_a.schema.field("rss").nullable is True
    assert table_a.schema.field("enabled").nullable is False
    assert rows_a[0]["rss"] is None
    assert rows_a[2]["rss"] == "https://vnexpress.net/rss/so-hoa.rss"

    reversed_doc = {
        "source_registry_version": "1.0.0",
        "sources": dict(reversed(list(forward_doc["sources"].items()))),
    }
    sources_cfg.write_text(yaml.safe_dump(reversed_doc, sort_keys=False), encoding="utf-8")

    init_run(tmp_path, "src_reg_reversed", mode="inventory")
    run_inventory(tmp_path, "src_reg_reversed", verify_inputs=False)
    run_b = get_run_dir(tmp_path, "src_reg_reversed")
    rows_b = pq.read_table(run_b / "tables" / "source_registry.parquet").to_pylist()
    manifest_b = read_json(run_b / "tables" / "source_registry.parquet.manifest.json")

    assert rows_a == rows_b
    assert manifest_a["semantic_sha256"] == manifest_b["semantic_sha256"]


def test_inventory_rejects_list_rss_in_sources_yaml(tmp_path):
    sources_cfg = tmp_path / "config" / "sources.yaml"
    sources_cfg.parent.mkdir(parents=True, exist_ok=True)
    sources_cfg.write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "bad_src": {
                        "source_id": "bad_src",
                        "name": "Bad Source",
                        "domain": "bad.example.org",
                        "source_type": "news",
                        "rss": ["https://bad.example.org/rss1.xml", "https://bad.example.org/rss2.xml"],
                        "enabled": True,
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    init_run(tmp_path, "bad_rss_run", mode="inventory")
    with pytest.raises(ContractError, match="rss"):
        run_inventory(tmp_path, "bad_rss_run", verify_inputs=False)


def test_gate_a_fails_when_new_contract_run_is_missing_source_registry(tmp_path):
    repo_root = Path(__file__).resolve().parents[2]
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "schema.yaml").write_bytes((repo_root / "config" / "schema.yaml").read_bytes())
    (cfg_dir / "sources.yaml").write_bytes((repo_root / "config" / "sources.yaml").read_bytes())

    init_run(tmp_path, "missing_sr_run", mode="inventory")
    run_inventory(tmp_path, "missing_sr_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "missing_sr_run")
    (run_dir / "tables" / "source_registry.parquet").unlink()
    (run_dir / "tables" / "source_registry.parquet.manifest.json").unlink()

    gate = evaluate_gate_a(tmp_path, "missing_sr_run")
    a_002 = next(check for check in gate["checks"] if check["check_id"] == "A-002")
    assert a_002["status"] == "FAIL"
    assert "source_registry" in a_002["detail"]


def test_inventory_raw_source_versions_cases_abc_identity_min_utc_and_order_independence(tmp_path, blob_writer):
    sources_cfg = tmp_path / "config" / "sources.yaml"
    sources_cfg.parent.mkdir(parents=True, exist_ok=True)
    sources_cfg.write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    },
                    "tuoitre_congnghe": {
                        "source_id": "tuoitre_congnghe",
                        "name": "Tuoi Tre Cong Nghe",
                        "domain": "tuoitre.vn",
                        "source_type": "news",
                        "rss": "https://tuoitre.vn/rss/nhip-song-so.rss",
                        "enabled": True,
                    },
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    _, blob_hash = blob_writer(tmp_path, "Stage 4.4 raw_source_versions deterministic identity and time fixture.")
    url_a = "https://web.archive.org/web/20260130185302id_/https://vnexpress.net/a.html"
    url_b = "https://web.archive.org/web/20260130185302id_/https://vnexpress.net/b.html"
    records = [
        {
            "event_id": "ca-a-later-plus7",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/a-alias-1.html",
            "final_url": url_a,
            "retrieved_at_real": "2026-09-07T11:07:59+07:00",
            "archive_datetime": "2026-01-30T18:53:02+00:00",
        },
        {
            "event_id": "ca-a-earliest-utc",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/a-alias-2.html",
            "final_url": url_a,
            "retrieved_at_real": "2026-09-07T04:06:59+00:00",
            "archive_datetime": "2026-01-30T18:53:02+00:00",
        },
        {
            "event_id": "ca-a-same-instant-plus7",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/a-alias-3.html",
            "final_url": url_a,
            "retrieved_at_real": "2026-09-07T11:06:59+07:00",
            "archive_datetime": "2026-01-30T18:53:02+00:00",
        },
        {
            "event_id": "shared-blob-diff-url",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/b.html",
            "final_url": url_b,
            "retrieved_at_real": "2026-09-07T05:00:00Z",
            "archive_datetime": "2026-01-30T18:53:02+00:00",
        },
        {
            "event_id": "ca-b-registered-missing-time",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "tuoitre_congnghe",
            "final_url": "https://tuoitre.vn/missing-time.html",
        },
        {
            "event_id": "ca-c-unregistered-strict",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "unregistered_blog",
            "final_url": "https://unregistered.example.test/post.html",
            "retrieved_at_real": "2026-09-07T06:00:00+00:00",
        },
    ]

    log_path = tmp_path / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "rsv_forward", mode="inventory")
    res_f = run_inventory(tmp_path, "rsv_forward", verify_inputs=False)
    run_f = get_run_dir(tmp_path, "rsv_forward")

    rsv_rows = pq.read_table(run_f / "tables" / "raw_source_versions.parquet").to_pylist()
    ret_rows = pq.read_table(run_f / "tables" / "retrievals.parquet").to_pylist()
    ledger_rows = pq.read_table(run_f / "tables" / "missing_coverage_ledger.parquet").to_pylist()
    manifest_f = read_json(run_f / "tables" / "raw_source_versions.parquet.manifest.json")

    assert res_f["raw_summary"]["raw_source_versions"] == 2
    assert len(rsv_rows) == 2
    assert len(ret_rows) == 6
    by_url = {row["url"]: row for row in rsv_rows}
    assert set(by_url) == {url_a, url_b}
    assert "tuoitre_congnghe" not in {row["source_id"] for row in rsv_rows}
    assert "unregistered_blog" not in {row["source_id"] for row in rsv_rows}

    row_a = by_url[url_a]
    assert row_a["retrieved_at_real"] == "2026-09-07T04:06:59+00:00"
    assert row_a["source_version_relation"] == "unknown"
    assert row_a["content_hash_sha256"] == blob_hash
    traced_a = trace_raw_source_retrievals(row_a, ret_rows)
    assert len(traced_a) == 3
    assert len({r["retrieval_id"] for r in traced_a}) == 3

    row_b = by_url[url_b]
    assert row_b["raw_source_id"] != row_a["raw_source_id"]
    assert row_b["retrieved_at_real"] == "2026-09-07T05:00:00+00:00"
    assert len(trace_raw_source_retrievals(row_b, ret_rows)) == 1
    assert RAW_SOURCE_ID_RULE_VERSION == "raw_source_state_v1"

    assert any(row["issue_type"] == "UNREGISTERED_SOURCE_ID" for row in ledger_rows)
    assert any(row["source_id"] == "tuoitre_congnghe" for row in ret_rows)
    assert any(row["source_id"] == "unregistered_blog" for row in ret_rows)

    # Reverse acquisition log order and verify identical output and semantic hash.
    log_path.write_text("\n".join(json.dumps(r) for r in reversed(records)) + "\n", encoding="utf-8")
    init_run(tmp_path, "rsv_reversed", mode="inventory")
    run_inventory(tmp_path, "rsv_reversed", verify_inputs=False)
    run_r = get_run_dir(tmp_path, "rsv_reversed")
    rsv_rev = pq.read_table(run_r / "tables" / "raw_source_versions.parquet").to_pylist()
    manifest_r = read_json(run_r / "tables" / "raw_source_versions.parquet.manifest.json")

    assert rsv_rows == rsv_rev
    assert manifest_f["semantic_sha256"] == manifest_r["semantic_sha256"]


def test_gate_a_fails_when_new_contract_run_is_missing_raw_source_versions(tmp_path):
    repo_root = Path(__file__).resolve().parents[2]
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "schema.yaml").write_bytes((repo_root / "config" / "schema.yaml").read_bytes())
    (cfg_dir / "sources.yaml").write_bytes((repo_root / "config" / "sources.yaml").read_bytes())

    init_run(tmp_path, "missing_rsv_run", mode="inventory")
    run_inventory(tmp_path, "missing_rsv_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "missing_rsv_run")
    (run_dir / "tables" / "raw_source_versions.parquet").unlink()
    (run_dir / "tables" / "raw_source_versions.parquet.manifest.json").unlink()

    gate = evaluate_gate_a(tmp_path, "missing_rsv_run")
    a_002 = next(check for check in gate["checks"] if check["check_id"] == "A-002")
    assert a_002["status"] == "FAIL"
    assert "raw_source_versions" in a_002["detail"]


def test_inventory_archive_datetime_same_utc_instant_and_conflict_blocking(tmp_path, blob_writer):
    sources_cfg = tmp_path / "config" / "sources.yaml"
    sources_cfg.parent.mkdir(parents=True, exist_ok=True)
    sources_cfg.write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    _, blob_hash = blob_writer(tmp_path, "Archive timestamp consistency and conflict fixture.")
    url_same_instant = "https://web.archive.org/web/20260130185302id_/https://vnexpress.net/same-instant.html"
    url_conflict = "https://web.archive.org/web/20260130185302id_/https://vnexpress.net/conflict.html"
    url_no_archive = "https://vnexpress.net/live-no-archive.html"

    records = [
        {
            "event_id": "same-inst-utc",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": url_same_instant,
            "retrieved_at_real": "2026-09-07T05:00:00+00:00",
            "archive_datetime": "2026-01-30T18:53:02+00:00",
        },
        {
            "event_id": "same-inst-plus7",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": url_same_instant,
            "retrieved_at_real": "2026-09-07T04:00:00+00:00",
            "archive_datetime": "2026-01-31T01:53:02+07:00",
        },
        {
            "event_id": "conflict-1",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": url_conflict,
            "retrieved_at_real": "2026-09-07T04:06:59+00:00",
            "archive_datetime": "2026-01-30T18:53:02+00:00",
        },
        {
            "event_id": "conflict-2",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": url_conflict,
            "retrieved_at_real": "2026-09-07T04:07:59+00:00",
            "archive_datetime": "2026-01-31T18:53:02+00:00",
        },
        {
            "event_id": "no-archive",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": url_no_archive,
            "retrieved_at_real": "2026-09-07T06:00:00+00:00",
        },
    ]
    log_path = tmp_path / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "archive_conflict_run", mode="inventory")
    run_inventory(tmp_path, "archive_conflict_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "archive_conflict_run")

    rsv_rows = pq.read_table(run_dir / "tables" / "raw_source_versions.parquet").to_pylist()
    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    ledger_rows = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()

    assert len(ret_rows) == 5
    by_url = {row["url"]: row for row in rsv_rows}
    assert set(by_url) == {url_same_instant, url_no_archive}
    assert url_conflict not in by_url
    assert by_url[url_same_instant]["archive_or_revision_datetime"] == "2026-01-30T18:53:02+00:00"
    assert by_url[url_same_instant]["retrieved_at_real"] == "2026-09-07T04:00:00+00:00"
    assert by_url[url_no_archive]["archive_or_revision_datetime"] is None

    conflict_ret_ids = sorted(
        row["retrieval_id"] for row in ret_rows if row["final_url"] == url_conflict
    )
    assert len(conflict_ret_ids) == 2
    conflict_blockers = [row for row in ledger_rows if row["issue_type"] == "CONFLICTING_ARCHIVE_DATETIME"]
    assert len(conflict_blockers) == 1
    assert conflict_blockers[0]["severity"] == "BLOCKER"
    assert conflict_blockers[0]["blocks_strict_input"] is True
    for rid in conflict_ret_ids:
        assert rid in conflict_blockers[0]["reason"]

    gate_report = validate_stage_4_4_gate(tmp_path, "archive_conflict_run")
    s44_005 = next(c for c in gate_report["checks"] if c["check_id"] == "S44-005")
    assert s44_005["status"] == "FAIL"
    assert "conflicting archive_datetime" in s44_005["detail"]


def test_stage_4_4_gate_catches_deliberate_faults_and_resume_idempotency(tmp_path, blob_writer):
    sources_cfg = tmp_path / "config" / "sources.yaml"
    sources_cfg.parent.mkdir(parents=True, exist_ok=True)
    sources_cfg.write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    raw_path, blob_hash = blob_writer(tmp_path, "Stage 4.4 resume and deliberate fault fixture.")
    original_bytes = raw_path.read_bytes()
    log_path = tmp_path / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        json.dumps(
            {
                "event_id": "clean-fetch-1",
                "status": "SUCCESS",
                "payload_sha256": blob_hash,
                "source_id": "vnexpress_sohoa",
                "final_url": "https://vnexpress.net/clean.html",
                "retrieved_at_real": "2026-09-07T04:06:59+00:00",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    init_run(tmp_path, "s44_fault_run", mode="inventory")
    first = run_inventory(tmp_path, "s44_fault_run", verify_inputs=False)
    second = run_inventory(tmp_path, "s44_fault_run", verify_inputs=False)
    assert first["table_write_statuses"]["raw_source_versions"] == "CREATED"
    assert second["table_write_statuses"]["raw_source_versions"] == "REUSED"
    assert raw_path.read_bytes() == original_bytes

    run_dir = get_run_dir(tmp_path, "s44_fault_run")
    rsv_rows = pq.read_table(run_dir / "tables" / "raw_source_versions.parquet").to_pylist()
    assert len(rsv_rows) == 1
    valid_id = rsv_rows[0]["raw_source_id"]

    # Clean baseline: byte verification, revision edges & temporal pass; attempt ledger reports GAP_NO_PRODUCER.
    baseline_gate = validate_stage_4_4_gate(tmp_path, "s44_fault_run")
    checks_by_id = {c["check_id"]: c for c in baseline_gate["checks"]}
    assert checks_by_id["S44-001"]["status"] == "PASS"
    assert checks_by_id["S44-002"]["status"] == "PASS"
    assert checks_by_id["S44-003"]["status"] == "PASS"
    assert checks_by_id["S44-004"]["status"] == "GAP_NO_PRODUCER"
    assert checks_by_id["S44-005"]["status"] == "PASS"
    assert baseline_gate["status"] == "BLOCKED"

    # Fault 1: revision edge with self-loop or missing endpoint.
    fault_edges = validate_stage_4_4_gate(
        tmp_path,
        "s44_fault_run",
        revision_edges=[
            {"from_raw_source_id": valid_id, "to_raw_source_id": valid_id},
            {"from_raw_source_id": valid_id, "to_raw_source_id": "rawsource_missing"},
        ],
    )
    s44_003 = next(c for c in fault_edges["checks"] if c["check_id"] == "S44-003")
    assert s44_003["status"] == "FAIL"
    assert "self revision edge" in s44_003["detail"]
    assert "dangling endpoint" in s44_003["detail"]

    # Fault 2: attempted target with neither success nor explicit failure reason.
    fault_attempts = validate_stage_4_4_gate(
        tmp_path,
        "s44_fault_run",
        attempted_targets=[{"target_url": "https://vnexpress.net/limbo.html", "status": "PENDING"}],
    )
    s44_004 = next(c for c in fault_attempts["checks"] if c["check_id"] == "S44-004")
    assert s44_004["status"] == "FAIL"
    assert "neither SUCCESS nor explicit FAILURE" in s44_004["detail"]

    # Fault 3: mutated blob bytes on disk even while raw_inventory still records read_status='OK'.
    raw_path.write_bytes(original_bytes + b"corrupted")
    fault_hash = validate_stage_4_4_gate(tmp_path, "s44_fault_run")
    assert next(c for c in fault_hash["checks"] if c["check_id"] == "S44-002")["status"] == "FAIL"

    # Fault 4: missing blob on disk.
    raw_path.unlink()
    fault_missing = validate_stage_4_4_gate(tmp_path, "s44_fault_run")
    s44_002_missing = next(c for c in fault_missing["checks"] if c["check_id"] == "S44-002")
    assert s44_002_missing["status"] == "FAIL"
    assert "missing blob" in s44_002_missing["detail"]


def _write_minimal_sources(repo_root: Path) -> None:
    sources_cfg = repo_root / "config" / "sources.yaml"
    sources_cfg.parent.mkdir(parents=True, exist_ok=True)
    sources_cfg.write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def test_f2_archive_or_revision_datetime_not_promoted_to_capture_time(tmp_path, blob_writer):
    from kg_pipeline.retrieval_evidence import verify_retrieval_evidence

    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F2 legacy archive_or_revision_datetime fixture.")
    record = {
        "event_id": "legacy-ambiguous-1",
        "status": "SUCCESS",
        "payload_sha256": blob_hash,
        "source_id": "vnexpress_sohoa",
        "final_url": "https://vnexpress.net/legacy-ambiguous.html",
        "retrieved_at_real": "2026-09-07T04:06:59+00:00",
        "archive_or_revision_datetime": "2026-01-30T18:53:02+00:00",
    }
    log_path = tmp_path / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(record) + "\n", encoding="utf-8")

    init_run(tmp_path, "f2_legacy_field_run", mode="inventory")
    run_inventory(tmp_path, "f2_legacy_field_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f2_legacy_field_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    rsv_rows = pq.read_table(run_dir / "tables" / "raw_source_versions.parquet").to_pylist()
    ledger_rows = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()

    assert len(ret_rows) == 1
    assert ret_rows[0]["archive_datetime"] is None
    assert ret_rows[0]["strict_source_input_eligible"] is True
    assert ret_rows[0]["evidence_locator"] == "line:1"
    assert sv_rows[0]["archive_datetime"] is None
    assert rsv_rows[0]["archive_or_revision_datetime"] is None
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows) == []

    unclassified = [r for r in ledger_rows if r["issue_type"] == "UNCLASSIFIED_ARCHIVE_OR_REVISION_DATETIME"]
    assert len(unclassified) == 1
    assert unclassified[0]["severity"] == "REVIEW"
    assert unclassified[0]["blocks_strict_input"] is False
    assert ret_rows[0]["retrieval_id"] in unclassified[0]["reason"]
    assert "logs/acquisition.jsonl" in unclassified[0]["reason"]
    assert "line:1" in unclassified[0]["reason"]

    arch_prov = [
        r for r in prov_rows
        if r["field_name"] == "archive_datetime" and r["evidence_locator"] == "line:1"
    ]
    assert len(arch_prov) == 1
    assert arch_prov[0]["recovered_value"] is None
    assert arch_prov[0]["recovery_status"] == "UNKNOWN"
    assert "UNCLASSIFIED_ARCHIVE_OR_REVISION_DATETIME" in arch_prov[0]["reason"]


def test_inventory_capture_utc_normalization_and_no_fallback_from_revision_or_publication(tmp_path, blob_writer):
    from kg_pipeline.retrieval_evidence import verify_retrieval_evidence

    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F2 UTC normalization and no-fallback fixture.")
    url_capture = "https://web.archive.org/web/20260130185302id_/https://vnexpress.net/a.html"
    url_pub_rev = "https://vnexpress.net/pub-rev-only.html"
    records = [
        {
            "event_id": "explicit-capture-plus7",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": url_capture,
            "retrieved_at_real": "2026-09-07T04:06:59+00:00",
            "archive_datetime": "2026-01-31T01:53:02+07:00",
        },
        {
            "event_id": "pub-and-revision-no-capture",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": url_pub_rev,
            "retrieved_at_real": "2026-09-07T05:00:00+00:00",
            "published_at_declared": "2026-01-20T08:00:00+07:00",
            "updated_at_declared": "2026-01-22T09:00:00+07:00",
            "revision_datetime": "2026-01-23T09:00:00+07:00",
        },
    ]
    log_path = tmp_path / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "f2_utc_norm_run", mode="inventory")
    run_inventory(tmp_path, "f2_utc_norm_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f2_utc_norm_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    rsv_rows = pq.read_table(run_dir / "tables" / "raw_source_versions.parquet").to_pylist()

    by_ret_url = {r["final_url"]: r for r in ret_rows}
    by_sv_url = {r["canonical_or_final_url"]: r for r in sv_rows}
    by_rsv_url = {r["url"]: r for r in rsv_rows}

    assert by_ret_url[url_capture]["archive_datetime"] == "2026-01-30T18:53:02+00:00"
    assert by_sv_url[url_capture]["archive_datetime"] == "2026-01-30T18:53:02+00:00"
    assert by_rsv_url[url_capture]["archive_or_revision_datetime"] == "2026-01-30T18:53:02+00:00"

    assert by_ret_url[url_pub_rev]["archive_datetime"] is None
    assert by_ret_url[url_pub_rev]["strict_source_input_eligible"] is True
    assert by_sv_url[url_pub_rev]["archive_datetime"] is None
    assert by_rsv_url[url_pub_rev]["archive_or_revision_datetime"] is None

    assert "evidence_observed_at" not in by_ret_url[url_capture]
    assert "evidence_observed_at" not in by_rsv_url[url_capture]
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows) == []


@pytest.mark.parametrize(
    "bad_capture",
    ["2026-01-30T18:53:02", "2026-01-30", "not-an-iso-timestamp", "", 12345],
)
def test_inventory_rejects_malformed_or_naive_archive_datetime_with_locator(tmp_path, blob_writer, bad_capture):
    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F2 invalid archive_datetime locator fixture.")
    records = [
        {
            "event_id": "valid-live",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/valid-live.html",
            "retrieved_at_real": "2026-09-07T04:00:00+00:00",
        },
        {
            "event_id": "bad-capture-line-2",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://web.archive.org/web/20260130185302id_/https://vnexpress.net/bad.html",
            "retrieved_at_real": "2026-09-07T05:00:00+00:00",
            "archive_datetime": bad_capture,
        },
    ]
    log_path = tmp_path / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "f2_bad_capture_run", mode="inventory")
    with pytest.raises(ContractError) as exc_info:
        run_inventory(tmp_path, "f2_bad_capture_run", verify_inputs=False)
    message = str(exc_info.value)
    assert "logs/acquisition.jsonl" in message
    assert "line:2" in message


def test_f3_excludes_inventory_migration_and_discovery_metadata_from_retrievals_and_preserves_ledger(
    tmp_path, blob_writer
):
    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F3 metadata-only fixture body. " * 6)

    manifest_path = tmp_path / "data/stage_4_4_runs/stage4_4_final_canonical_v1/raw_hash_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(
            {
                "manifest_version": "raw_hash_manifest_v1",
                "entries": [
                    {
                        "sha256": blob_hash,
                        "source_id": "vnexpress_sohoa",
                        "requested_url": "https://vnexpress.net/manifest-only.html",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    migration_path = tmp_path / "reports/migration_transfer_report.json"
    migration_path.parent.mkdir(parents=True, exist_ok=True)
    migration_path.write_text(
        json.dumps(
            {
                "files_sample": [
                    {
                        "sha256": blob_hash,
                        "source_path": "old/blob.html",
                        "dest_path": "data/raw/stage_4_4/blobs/blob.bin",
                        "status": "OK",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    discovery_path = tmp_path / "data/stage_4_3_runs/stage4_3_final_20260906T144016Z/discovery_log.jsonl"
    discovery_path.parent.mkdir(parents=True, exist_ok=True)
    discovery_path.write_text(
        json.dumps(
            {
                "event_id": "disc-1",
                "payload_sha256": blob_hash,
                "source_id": "vnexpress_sohoa",
                "url": "https://vnexpress.net/discovered.html",
                "discovered_at_real": "2026-09-06T14:24:36+00:00",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    catalog_path = tmp_path / "logs/blob_catalog.jsonl"
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_path.write_text(
        "\n".join(
            [
                json.dumps({"sha256": blob_hash, "note": "bare catalog entry"}),
                json.dumps(
                    {
                        "event_type": "ATTEMPT_STARTED",
                        "attempt_id": "att-1",
                        "payload_sha256": blob_hash,
                        "source_id": "vnexpress_sohoa",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    init_run(tmp_path, "f3_metadata_only_run", mode="inventory")
    run_inventory(tmp_path, "f3_metadata_only_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f3_metadata_only_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    inv_rows = pq.read_table(run_dir / "tables" / "raw_inventory.parquet").to_pylist()
    cov_rows = pq.read_table(run_dir / "tables" / "coverage_ledger.parquet").to_pylist()
    ledger_rows = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()

    assert ret_rows == []
    assert sv_rows == []
    assert cov_rows[0]["recovered_retrieval_count"] == 0
    assert cov_rows[0]["strict_retrieval_count"] == 0
    assert inv_rows[0]["source_provenance_status"] == "UNRESOLVED_NO_ACQUISITION_EVIDENCE"
    assert inv_rows[0]["strict_input_eligible"] is False
    assert any(r["issue_type"] == "UNRESOLVED_ACQUISITION_PROVENANCE" for r in ledger_rows)

    preserved_meta = [r for r in prov_rows if r["field_name"] == "non_fetch_blob_reference"]
    unverified_meta = [r for r in prov_rows if r["field_name"] == "unclassified_blob_reference"]
    assert len(preserved_meta) == 4
    assert {r["evidence_path"] for r in preserved_meta} == {
        "data/stage_4_4_runs/stage4_4_final_canonical_v1/raw_hash_manifest.json",
        "reports/migration_transfer_report.json",
        "data/stage_4_3_runs/stage4_3_final_20260906T144016Z/discovery_log.jsonl",
        "logs/blob_catalog.jsonl",
    }
    assert all(r["raw_blob_sha256"] == blob_hash for r in preserved_meta)
    assert all(str(r["recovery_status"]).startswith("NON_FETCH_METADATA:") for r in preserved_meta)
    assert len(unverified_meta) == 1
    assert unverified_meta[0]["evidence_path"] == "logs/blob_catalog.jsonl"
    assert unverified_meta[0]["evidence_locator"] == "line:1"
    assert unverified_meta[0]["recovery_status"] == "INSUFFICIENT_FETCH_EVIDENCE_UNVERIFIED"


def test_f3_keeps_distinct_and_incomplete_fetches_while_excluding_metadata_on_same_blob(tmp_path, blob_writer):
    from kg_pipeline.contracts import validate_foreign_keys
    from kg_pipeline.retrieval_evidence import verify_retrieval_evidence

    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F3 mixed fetch and metadata fixture body. " * 6)

    manifest_path = tmp_path / "data/stage_4_4_runs/batch_1/raw_hash_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps({"entries": [{"content_hash_sha256": blob_hash, "source_id": "vnexpress_sohoa"}]}),
        encoding="utf-8",
    )

    migration_path = tmp_path / "reports/migration_transfer_report.json"
    migration_path.parent.mkdir(parents=True, exist_ok=True)
    migration_path.write_text(
        json.dumps({"files_sample": [{"sha256": blob_hash, "dest": "blobs/x.bin"}]}),
        encoding="utf-8",
    )

    acq_path = tmp_path / "logs/acquisition.jsonl"
    acq_path.parent.mkdir(parents=True, exist_ok=True)
    fetch_records = [
        {
            "event_id": "fetch-1",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/a.html",
            "retrieved_at_real": "2026-09-07T04:00:00+00:00",
        },
        {
            "event_id": "fetch-2",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/a-mirror.html",
            "retrieved_at_real": "2026-09-07T05:00:00+00:00",
        },
        {
            "event_id": "fetch-partial-missing-time",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/a-notime.html",
        },
    ]
    acq_path.write_text("\n".join(json.dumps(r) for r in fetch_records) + "\n", encoding="utf-8")

    init_run(tmp_path, "f3_mixed_run", mode="inventory")
    run_inventory(tmp_path, "f3_mixed_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f3_mixed_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    inv_rows = pq.read_table(run_dir / "tables" / "raw_inventory.parquet").to_pylist()
    mem_rows = pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()

    assert len(ret_rows) == 3
    assert {r["evidence_path"] for r in ret_rows} == {"logs/acquisition.jsonl"}
    assert sum(r["strict_source_input_eligible"] for r in ret_rows) == 2
    partial_rows = [r for r in ret_rows if not r["strict_source_input_eligible"]]
    assert len(partial_rows) == 1
    assert partial_rows[0]["provenance_status"] == "PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN"

    assert {r["retrieval_id"] for r in sv_rows} == {r["retrieval_id"] for r in ret_rows}
    assert json.loads(mem_rows[0]["retrieval_ids_json"]) == sorted(r["retrieval_id"] for r in ret_rows) or set(
        json.loads(mem_rows[0]["retrieval_ids_json"])
    ) == {r["retrieval_id"] for r in ret_rows}
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows) == []
    assert validate_foreign_keys({"raw_inventory": inv_rows, "retrievals": ret_rows, "source_versions": sv_rows}) == []

    preserved_meta = [r for r in prov_rows if r["field_name"] == "non_fetch_blob_reference"]
    assert len(preserved_meta) == 2
    assert {r["evidence_path"] for r in preserved_meta} == {
        "data/stage_4_4_runs/batch_1/raw_hash_manifest.json",
        "reports/migration_transfer_report.json",
    }


def test_f3_excludes_discovery_timestamp_in_generic_log_while_keeping_incomplete_and_failed_fetches(
    tmp_path, blob_writer
):
    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F3 log-level classification fixture. " * 5)

    generic_path = tmp_path / "logs/events.jsonl"
    generic_path.parent.mkdir(parents=True, exist_ok=True)
    generic_path.write_text(
        json.dumps(
            {
                "event_id": "disc-in-log",
                "payload_sha256": blob_hash,
                "source_id": "vnexpress_sohoa",
                "requested_url": "https://vnexpress.net/discovered.html",
                "discovered_at_real": "2026-09-06T14:24:36+00:00",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    log_path = tmp_path / "logs/acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    records = [
        {
            "event_id": "acq-missing-time-and-final-url",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/partial-req.html",
        },
        {
            "event_id": "acq-http-503",
            "status": "FAILURE",
            "http_status": 503,
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/error.html",
            "retrieved_at_real": "2026-09-07T06:00:00+00:00",
        },
    ]
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "f3_generic_log_run", mode="inventory")
    run_inventory(tmp_path, "f3_generic_log_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f3_generic_log_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()

    assert len(ret_rows) == 2
    assert {r["provenance_status"] for r in ret_rows} == {
        "PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN",
        "acquisition_success_v3:FAILURE_OR_CONFLICT",
    }
    preserved_meta = [r for r in prov_rows if r["field_name"] == "non_fetch_blob_reference"]
    assert len(preserved_meta) == 1
    assert preserved_meta[0]["evidence_path"] == "logs/events.jsonl"
    assert preserved_meta[0]["evidence_locator"] == "line:1"
    assert preserved_meta[0]["recovery_status"] == "NON_FETCH_METADATA:DISCOVERY_METADATA"


def test_f3_review_single_generic_fields_never_promote_to_fetch_and_stay_unverified_in_ledger(
    tmp_path, blob_writer
):
    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F3-REVIEW-01 single generic fields fixture. " * 4)

    qa_path = tmp_path / "logs/quality_and_catalog.jsonl"
    qa_path.parent.mkdir(parents=True, exist_ok=True)
    qa_records = [
        {"payload_sha256": blob_hash, "status": "PASS"},
        {"payload_sha256": blob_hash, "event_id": "catalog-entry-1"},
        {"payload_sha256": blob_hash, "final_url": "https://vnexpress.net/url-only.html"},
        {"sha256": blob_hash},
    ]
    qa_path.write_text("\n".join(json.dumps(r) for r in qa_records) + "\n", encoding="utf-8")

    acq_path = tmp_path / "logs/acquisition.jsonl"
    acq_path.write_text(
        "\n".join(
            [
                json.dumps({"payload_sha256": blob_hash, "status": "PASS"}),
                json.dumps({"payload_sha256": blob_hash, "event_id": "catalog-entry-in-acq"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    init_run(tmp_path, "f3_review_generic_fields_run", mode="inventory")
    run_inventory(tmp_path, "f3_review_generic_fields_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f3_review_generic_fields_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    mem_rows = pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()

    assert ret_rows == []
    assert sv_rows == []
    assert json.loads(mem_rows[0]["retrieval_ids_json"]) == []
    unverified = [r for r in prov_rows if r["recovery_status"] == "INSUFFICIENT_FETCH_EVIDENCE_UNVERIFIED"]
    assert len(unverified) == 6
    assert all(r["raw_blob_sha256"] == blob_hash for r in unverified)


def test_f3_review_fetch_with_inventory_or_report_in_filename_not_excluded(tmp_path, blob_writer):
    from kg_pipeline.retrieval_evidence import verify_retrieval_evidence

    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F3-REVIEW-02 filename should not suppress confirmed fetch. " * 4)

    inv_named_log = tmp_path / "logs/acquisition_inventory.jsonl"
    inv_named_log.parent.mkdir(parents=True, exist_ok=True)
    inv_named_log.write_text(
        json.dumps(
            {
                "event_type": "ATTEMPT_OUTCOME",
                "attempt_id": "att-inv-name-1",
                "acquisition_event_id": "acq-inv-name-1",
                "status": "SUCCESS",
                "payload_sha256": blob_hash,
                "source_id": "vnexpress_sohoa",
                "final_url": "https://vnexpress.net/from-inv-named-log.html",
                "retrieved_at_real": "2026-09-07T04:00:00+00:00",
                "http_status": 200,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    rep_named_log = tmp_path / "reports/fetch_sync_report.json"
    rep_named_log.parent.mkdir(parents=True, exist_ok=True)
    rep_named_log.write_text(
        json.dumps(
            {
                "fetches": [
                    {
                        "event_type": "ATTEMPT_OUTCOME",
                        "attempt_id": "att-rep-name-1",
                        "acquisition_event_id": "acq-rep-name-1",
                        "status": "SUCCESS",
                        "payload_sha256": blob_hash,
                        "source_id": "vnexpress_sohoa",
                        "final_url": "https://vnexpress.net/from-report-named-log.html",
                        "retrieved_at_real": "2026-09-07T05:00:00+00:00",
                        "http_status": 200,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    init_run(tmp_path, "f3_review_filename_run", mode="inventory")
    run_inventory(tmp_path, "f3_review_filename_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f3_review_filename_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()

    assert len(ret_rows) == 2
    assert {r["evidence_path"] for r in ret_rows} == {
        "logs/acquisition_inventory.jsonl",
        "reports/fetch_sync_report.json",
    }
    assert all(r["strict_source_input_eligible"] is True for r in ret_rows)
    assert all(r["provenance_status"] == "VERIFIED_ACQUISITION_EVIDENCE" for r in ret_rows)
    assert {r["retrieval_id"] for r in sv_rows} == {r["retrieval_id"] for r in ret_rows}
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows) == []


def test_f3_review_incomplete_fetch_under_recognized_acquisition_contract_is_preserved(tmp_path, blob_writer):
    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F3-REVIEW incomplete contract fetch fixture. " * 4)

    wal_path = tmp_path / "logs/events_wal.jsonl"
    wal_path.parent.mkdir(parents=True, exist_ok=True)
    wal_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "event_type": "ATTEMPT_OUTCOME",
                        "attempt_id": "att-no-time",
                        "status": "SUCCESS",
                        "payload_sha256": blob_hash,
                        "source_id": "vnexpress_sohoa",
                        "final_url": "https://vnexpress.net/no-time.html",
                    }
                ),
                json.dumps(
                    {
                        "acquisition_event_id": "acq-hist-no-time",
                        "provenance_status": "complete",
                        "payload_sha256": blob_hash,
                        "source_id": "vnexpress_sohoa",
                        "requested_url": "https://vnexpress.net/hist-no-final.html",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    init_run(tmp_path, "f3_review_incomplete_contract_run", mode="inventory")
    run_inventory(tmp_path, "f3_review_incomplete_contract_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f3_review_incomplete_contract_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()

    assert len(ret_rows) == 2
    assert all(r["strict_source_input_eligible"] is False for r in ret_rows)
    assert all(r["provenance_status"] == "PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN" for r in ret_rows)
    assert {r["retrieval_id"] for r in sv_rows} == {r["retrieval_id"] for r in ret_rows}


def test_f3_review_conflicting_artifact_and_record_logged_for_review_with_no_downstream_orphans(
    tmp_path, blob_writer
):
    from kg_pipeline.contracts import validate_foreign_keys
    from kg_pipeline.retrieval_evidence import verify_retrieval_evidence

    _write_minimal_sources(tmp_path)
    _, blob_clean = blob_writer(tmp_path, "F3-REVIEW conflict and clean blob 1. " * 4)
    _, blob_meta_only = blob_writer(tmp_path, "F3-REVIEW metadata only blob 2. " * 4)

    # Conflicting Case A: known raw_hash_manifest.json containing a full ATTEMPT_OUTCOME fetch record.
    manifest_path = tmp_path / "data/stage_4_4_runs/batch_conflict/raw_hash_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(
            {
                "manifest_version": "raw_hash_manifest_v1",
                "entries": [
                    {
                        "event_type": "ATTEMPT_OUTCOME",
                        "attempt_id": "att-inside-manifest",
                        "status": "SUCCESS",
                        "payload_sha256": blob_clean,
                        "source_id": "vnexpress_sohoa",
                        "final_url": "https://vnexpress.net/conflict-manifest.html",
                        "retrieved_at_real": "2026-09-07T04:00:00+00:00",
                        "http_status": 200,
                    },
                    {"sha256": blob_meta_only, "source_id": "vnexpress_sohoa"},
                ],
            }
        ),
        encoding="utf-8",
    )

    # Conflicting Case B: single record mixing discovery and fetch clocks/markers.
    mixed_log = tmp_path / "logs/events.jsonl"
    mixed_log.parent.mkdir(parents=True, exist_ok=True)
    mixed_log.write_text(
        json.dumps(
            {
                "event_type": "DISCOVERY",
                "acquisition_event_id": "acq-mixed-1",
                "status": "SUCCESS",
                "payload_sha256": blob_clean,
                "source_id": "vnexpress_sohoa",
                "final_url": "https://vnexpress.net/mixed.html",
                "retrieved_at_real": "2026-09-07T04:30:00+00:00",
                "discovered_at_real": "2026-09-06T12:00:00+00:00",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # One clean genuine fetch for blob_clean.
    acq_log = tmp_path / "logs/acquisition.jsonl"
    acq_log.write_text(
        json.dumps(
            {
                "event_type": "ATTEMPT_OUTCOME",
                "attempt_id": "att-clean-1",
                "status": "SUCCESS",
                "payload_sha256": blob_clean,
                "source_id": "vnexpress_sohoa",
                "final_url": "https://vnexpress.net/clean-only.html",
                "retrieved_at_real": "2026-09-07T05:00:00+00:00",
                "http_status": 200,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    init_run(tmp_path, "f3_review_conflict_run", mode="inventory")
    run_inventory(tmp_path, "f3_review_conflict_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f3_review_conflict_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    rsv_rows = pq.read_table(run_dir / "tables" / "raw_source_versions.parquet").to_pylist()
    inv_rows = pq.read_table(run_dir / "tables" / "raw_inventory.parquet").to_pylist()
    mem_rows = pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()
    missing_rows = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()

    assert len(ret_rows) == 1
    assert ret_rows[0]["evidence_path"] == "logs/acquisition.jsonl"
    clean_rid = ret_rows[0]["retrieval_id"]
    assert {r["retrieval_id"] for r in sv_rows} == {clean_rid}
    assert len(rsv_rows) == 1 and rsv_rows[0]["url"] == "https://vnexpress.net/clean-only.html"
    mem_by_hash = {m["raw_blob_sha256"]: json.loads(m["retrieval_ids_json"]) for m in mem_rows}
    assert mem_by_hash[blob_clean] == [clean_rid]
    assert mem_by_hash[blob_meta_only] == []

    conflicts_prov = [r for r in prov_rows if r["recovery_status"] == "CONFLICTING_EVIDENCE_NEEDS_REVIEW"]
    assert len(conflicts_prov) == 2
    assert {r["evidence_path"] for r in conflicts_prov} == {
        "data/stage_4_4_runs/batch_conflict/raw_hash_manifest.json",
        "logs/events.jsonl",
    }
    conflicts_missing = [r for r in missing_rows if r["issue_type"] == "CONFLICTING_FETCH_VS_METADATA_EVIDENCE"]
    assert len(conflicts_missing) == 2
    assert all(r["severity"] == "REVIEW" and r["blocks_strict_input"] is False for r in conflicts_missing)

    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows) == []
    assert validate_foreign_keys({"raw_inventory": inv_rows, "retrievals": ret_rows, "source_versions": sv_rows}) == []


def test_f3_review_03_coexisting_discovery_or_ingestion_timestamps_do_not_turn_valid_fetch_into_conflict(
    tmp_path, blob_writer
):
    from kg_pipeline.retrieval_evidence import verify_retrieval_evidence

    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F3-REVIEW-03 coexisting clocks fixture. " * 4)

    log_path = tmp_path / "logs/acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    records = [
        {
            "event_type": "ATTEMPT_OUTCOME",
            "attempt_id": "att-with-ingested",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/fetch-plus-ingested.html",
            "retrieved_at_real": "2026-09-07T04:00:00+00:00",
            "ingested_at_real": "2026-09-07T04:01:00+00:00",
            "http_status": 200,
        },
        {
            "event_type": "ATTEMPT_OUTCOME",
            "attempt_id": "att-with-discovered",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/fetch-plus-discovered.html",
            "retrieved_at_real": "2026-09-07T05:00:00+00:00",
            "discovered_at_real": "2026-09-06T12:00:00+00:00",
            "http_status": 200,
        },
    ]
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    # Regression: metadata-only timestamp records without fetch contract stay excluded,
    # and explicit DISCOVERY + fetch-contract remains recorded as conflicting.
    events_path = tmp_path / "logs/events.jsonl"
    events_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "event_id": "ing-only-1",
                        "payload_sha256": blob_hash,
                        "source_id": "vnexpress_sohoa",
                        "ingested_at_real": "2026-09-07T04:01:00+00:00",
                    }
                ),
                json.dumps(
                    {
                        "event_id": "disc-only-1",
                        "payload_sha256": blob_hash,
                        "source_id": "vnexpress_sohoa",
                        "discovered_at_real": "2026-09-06T12:00:00+00:00",
                    }
                ),
                json.dumps(
                    {
                        "event_type": "DISCOVERY",
                        "acquisition_event_id": "acq-declared-discovery-conflict",
                        "status": "SUCCESS",
                        "payload_sha256": blob_hash,
                        "source_id": "vnexpress_sohoa",
                        "final_url": "https://vnexpress.net/explicit-conflict.html",
                        "retrieved_at_real": "2026-09-07T06:00:00+00:00",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    init_run(tmp_path, "f3_review_03_run", mode="inventory")
    run_inventory(tmp_path, "f3_review_03_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f3_review_03_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()
    missing_rows = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()

    assert len(ret_rows) == 2
    by_url = {r["final_url"]: r for r in ret_rows}
    assert set(by_url) == {
        "https://vnexpress.net/fetch-plus-ingested.html",
        "https://vnexpress.net/fetch-plus-discovered.html",
    }
    assert by_url["https://vnexpress.net/fetch-plus-ingested.html"]["retrieved_at_real"] == "2026-09-07T04:00:00+00:00"
    assert by_url["https://vnexpress.net/fetch-plus-discovered.html"]["retrieved_at_real"] == "2026-09-07T05:00:00+00:00"
    assert all(r["strict_source_input_eligible"] is True for r in ret_rows)
    assert all(r["recorded_event_time_field"] == "retrieved_at_real" for r in ret_rows)
    assert {r["retrieval_id"] for r in sv_rows} == {r["retrieval_id"] for r in ret_rows}
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows) == []

    non_fetch_meta = [r for r in prov_rows if r["field_name"] == "non_fetch_blob_reference"]
    assert len(non_fetch_meta) == 2
    assert {r["recovery_status"] for r in non_fetch_meta} == {
        "NON_FETCH_METADATA:NON_FETCH_METADATA",
        "NON_FETCH_METADATA:DISCOVERY_METADATA",
    }
    conflicts_prov = [r for r in prov_rows if r["recovery_status"] == "CONFLICTING_EVIDENCE_NEEDS_REVIEW"]
    assert len(conflicts_prov) == 1
    assert conflicts_prov[0]["evidence_locator"] == "line:3"
    conflicts_missing = [r for r in missing_rows if r["issue_type"] == "CONFLICTING_FETCH_VS_METADATA_EVIDENCE"]
    assert len(conflicts_missing) == 1


def test_f4_merges_acquisition_retrieval_log_and_wal_into_one_retrieval_with_all_refs_preserved(
    tmp_path,
):
    from kg_pipeline.acquisition import AcquisitionTarget, TransportResult, acquire_raw_targets
    from kg_pipeline.contracts import validate_foreign_keys
    from kg_pipeline.retrieval_evidence import verify_retrieval_evidence

    sources_cfg = tmp_path / "config" / "sources.yaml"
    sources_cfg.parent.mkdir(parents=True, exist_ok=True)
    sources_cfg.write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    init_run(tmp_path, "f4_merge_run", mode="inventory")

    def transport(target: AcquisitionTarget) -> TransportResult:
        return TransportResult(
            ok=True,
            final_url="https://web.archive.org/web/20260130185302id_/https://vnexpress.net/f4.html",
            payload=b"<html><body><article><p>F4 multi-log single fetch article body.</p></article></body></html>",
            retrieved_at_real="2026-09-07T04:06:59+00:00",
            archive_datetime="2026-01-31T01:53:02+07:00",
            http_status=200,
        )

    acq = acquire_raw_targets(
        tmp_path,
        "f4_merge_run",
        [AcquisitionTarget("vnexpress_sohoa", "https://vnexpress.net/f4.html")],
        transport,
    )
    assert len(acq["succeeded_now"]) == 1
    run_dir = get_run_dir(tmp_path, "f4_merge_run")

    # Retrieval log written by acquisition.py must carry explicit run_id alongside attempt_id.
    raw_log_lines = [
        json.loads(line)
        for line in (tmp_path / "logs" / "raw_acquisition_log.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(raw_log_lines) == 1
    assert raw_log_lines[0]["run_id"] == "f4_merge_run"
    assert raw_log_lines[0]["attempt_id"] == acq["succeeded_now"][0]

    # Mirror the run's WAL into logs/ so both acquisition.py outputs sit in EVIDENCE_ROOTS.
    wal_mirror = tmp_path / "logs" / "acquisition_attempts_wal.jsonl"
    wal_mirror.write_text((run_dir / "logs" / "acquisition_attempts_wal.jsonl").read_text(encoding="utf-8"), encoding="utf-8")

    run_inventory(tmp_path, "f4_merge_run", verify_inputs=False)

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()
    inv_rows = pq.read_table(run_dir / "tables" / "raw_inventory.parquet").to_pylist()
    mem_rows = pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()
    cov_rows = pq.read_table(run_dir / "tables" / "coverage_ledger.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()

    assert len(ret_rows) == 1
    assert len(sv_rows) == 1
    assert sv_rows[0]["retrieval_id"] == ret_rows[0]["retrieval_id"]
    assert json.loads(mem_rows[0]["retrieval_ids_json"]) == [ret_rows[0]["retrieval_id"]]
    assert cov_rows[0]["recovered_retrieval_count"] == 1
    assert cov_rows[0]["strict_retrieval_count"] == 1
    assert ret_rows[0]["strict_source_input_eligible"] is True
    assert ret_rows[0]["archive_datetime"] == "2026-01-30T18:53:02+00:00"

    evidence_refs = [r for r in prov_rows if r["field_name"] == "retrieval_evidence_reference"]
    assert len(evidence_refs) == 2
    assert {r["evidence_path"] for r in evidence_refs} == {
        "logs/acquisition_attempts_wal.jsonl",
        "logs/raw_acquisition_log.jsonl",
    }
    assert {r["recovery_status"] for r in evidence_refs} == {
        "RETRIEVAL_EVIDENCE_PRIMARY",
        "RETRIEVAL_EVIDENCE_CORROBORATING",
    }
    assert all(r["recovered_value"] == ret_rows[0]["retrieval_id"] for r in evidence_refs)
    assert verify_retrieval_evidence(tmp_path, ret_rows, sv_rows, provenance_recovery_ledger=prov_rows) == []
    assert validate_foreign_keys({"raw_inventory": inv_rows, "retrievals": ret_rows, "source_versions": sv_rows}) == []

    gate = evaluate_gate_a(tmp_path, "f4_merge_run")
    a_004 = next(c for c in gate["checks"] if c["check_id"] == "A-004")
    assert a_004["status"] == "PASS"


def test_f4_does_not_merge_distinct_fetches_on_same_blob_or_same_local_id_across_runs(tmp_path, blob_writer):
    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F4 isolation across distinct fetches and runs. " * 4)

    (tmp_path / "logs").mkdir(parents=True, exist_ok=True)
    # Same run_id, same blob/URL, two distinct attempt_ids -> MUST stay 2 retrievals.
    same_run_records = [
        {
            "run_id": "run_alpha",
            "attempt_id": "att-local-1",
            "event_type": "ATTEMPT_OUTCOME",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/shared.html",
            "retrieved_at_real": "2026-09-07T04:00:00+00:00",
        },
        {
            "run_id": "run_alpha",
            "attempt_id": "att-local-2",
            "event_type": "ATTEMPT_OUTCOME",
            "status": "SUCCESS",
            "payload_sha256": blob_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/shared.html",
            "retrieved_at_real": "2026-09-07T04:00:00+00:00",
        },
    ]
    (tmp_path / "logs/raw_acquisition_log.jsonl").write_text(
        "\n".join(json.dumps(r) for r in same_run_records) + "\n", encoding="utf-8"
    )

    # Different run_id, IDENTICAL local attempt_id="att-local-1" -> MUST NOT merge across runs!
    other_run_record = {
        "run_id": "run_beta",
        "attempt_id": "att-local-1",
        "event_type": "ATTEMPT_OUTCOME",
        "status": "SUCCESS",
        "payload_sha256": blob_hash,
        "source_id": "vnexpress_sohoa",
        "final_url": "https://vnexpress.net/shared.html",
        "retrieved_at_real": "2026-09-07T04:00:00+00:00",
    }
    (tmp_path / "logs/acquisition_attempts_wal.jsonl").write_text(
        json.dumps(other_run_record) + "\n", encoding="utf-8"
    )

    init_run(tmp_path, "f4_isolation_run", mode="inventory")
    run_inventory(tmp_path, "f4_isolation_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f4_isolation_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    sv_rows = pq.read_table(run_dir / "tables" / "source_versions.parquet").to_pylist()

    assert len(ret_rows) == 3
    assert len({r["retrieval_id"] for r in ret_rows}) == 3
    assert len(sv_rows) == 3


@pytest.mark.parametrize(
    "conflict_overrides",
    [
        {"use_second_blob": True},
        {"source_id": "other_source"},
        {"final_url": "https://vnexpress.net/different.html"},
        {"status": "FAILURE", "http_status": 500},
        {"retrieved_at_real": "2026-09-07T05:00:00+00:00"},
        {"archive_datetime": "2026-01-31T18:53:02+00:00"},
    ],
)
def test_f4_detects_and_blocks_conflicting_records_with_same_event_identity(
    tmp_path, blob_writer, conflict_overrides
):
    _write_minimal_sources(tmp_path)
    _, blob_1 = blob_writer(tmp_path, "F4 conflict primary blob body. " * 4)
    _, blob_2 = blob_writer(tmp_path, "F4 conflict alternate blob body. " * 4)

    overrides = dict(conflict_overrides)
    use_second_blob = overrides.pop("use_second_blob", False)

    base = {
        "run_id": "f4_conflict_run",
        "attempt_id": "att-conflict-1",
        "status": "SUCCESS",
        "payload_sha256": blob_1,
        "source_id": "vnexpress_sohoa",
        "requested_url": "https://vnexpress.net/item.html",
        "final_url": "https://vnexpress.net/item.html",
        "retrieved_at_real": "2026-09-07T04:00:00+00:00",
        "archive_datetime": "2026-01-30T18:53:02+00:00",
        "http_status": 200,
    }
    conflicting = {
        **base,
        "event_type": "ATTEMPT_OUTCOME",
        "payload_sha256": blob_2 if use_second_blob else blob_1,
        **overrides,
    }

    (tmp_path / "logs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "logs/raw_acquisition_log.jsonl").write_text(json.dumps(base) + "\n", encoding="utf-8")
    (tmp_path / "logs/acquisition_attempts_wal.jsonl").write_text(
        json.dumps(conflicting) + "\n", encoding="utf-8"
    )

    init_run(tmp_path, "f4_conflict_run", mode="inventory")
    run_inventory(tmp_path, "f4_conflict_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "f4_conflict_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    inv_rows = pq.read_table(run_dir / "tables" / "raw_inventory.parquet").to_pylist()
    rsv_rows = pq.read_table(run_dir / "tables" / "raw_source_versions.parquet").to_pylist()
    missing_rows = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()

    assert len(ret_rows) == 2
    assert all(r["strict_source_input_eligible"] is False for r in ret_rows)
    assert all(r["provenance_status"] == "acquisition_success_v3:CONFLICTING_EVENT_EVIDENCE" for r in ret_rows)
    assert all(r["strict_input_eligible"] is False for r in inv_rows)
    assert rsv_rows == []
    conflict_blockers = [r for r in missing_rows if r["issue_type"] == "CONFLICTING_EVENT_IDENTITY_EVIDENCE"]
    assert len(conflict_blockers) == 1
    assert conflict_blockers[0]["severity"] == "BLOCKER"
    assert conflict_blockers[0]["blocks_strict_input"] is True
    assert any(r["recovery_status"] == "CONFLICTING_EVENT_EVIDENCE_BLOCKED" for r in prov_rows)


def test_f4_keeps_unscoped_records_separate_with_reason_and_merges_order_independently_with_utc_equivalence(
    tmp_path, blob_writer
):
    _write_minimal_sources(tmp_path)
    _, blob_hash = blob_writer(tmp_path, "F4 unscoped and order-independent fixture body. " * 4)

    # Part A: Same local attempt_id WITHOUT run_id -> insufficient merge basis -> keep separate with reason.
    (tmp_path / "logs").mkdir(parents=True, exist_ok=True)
    unscoped = {
        "attempt_id": "att-unscoped-only",
        "event_type": "ATTEMPT_OUTCOME",
        "status": "SUCCESS",
        "payload_sha256": blob_hash,
        "source_id": "vnexpress_sohoa",
        "final_url": "https://vnexpress.net/unscoped.html",
        "retrieved_at_real": "2026-09-07T04:00:00+00:00",
    }
    (tmp_path / "logs/acquisition_a.jsonl").write_text(json.dumps(unscoped) + "\n", encoding="utf-8")
    (tmp_path / "logs/acquisition_b.jsonl").write_text(json.dumps(unscoped) + "\n", encoding="utf-8")

    init_run(tmp_path, "f4_unscoped_run", mode="inventory")
    run_inventory(tmp_path, "f4_unscoped_run", verify_inputs=False)
    unscoped_dir = get_run_dir(tmp_path, "f4_unscoped_run")
    unscoped_ret = pq.read_table(unscoped_dir / "tables" / "retrievals.parquet").to_pylist()
    unscoped_prov = pq.read_table(unscoped_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()

    assert len(unscoped_ret) == 2
    assert len({r["retrieval_id"] for r in unscoped_ret}) == 2
    kept_separate_reasons = [
        r for r in unscoped_prov if r["recovery_status"] == "EVENT_IDENTITY_INSUFFICIENT_KEPT_SEPARATE"
    ]
    assert len(kept_separate_reasons) == 2

    # Part B: Clean run-scoped multi-log with +00:00 vs +07:00 UTC equivalence & swapped log order.
    (tmp_path / "logs/acquisition_a.jsonl").unlink()
    (tmp_path / "logs/acquisition_b.jsonl").unlink()

    rec_utc = {
        "run_id": "f4_order_run",
        "attempt_id": "att-order-1",
        "status": "SUCCESS",
        "payload_sha256": blob_hash,
        "source_id": "vnexpress_sohoa",
        "requested_url": "https://vnexpress.net/order.html",
        "final_url": "https://vnexpress.net/order.html",
        "retrieved_at_real": "2026-09-07T04:00:00+00:00",
        "archive_datetime": "2026-01-30T18:53:02Z",
        "http_status": 200,
    }
    rec_plus7 = {
        "run_id": "f4_order_run",
        "attempt_id": "att-order-1",
        "event_type": "ATTEMPT_OUTCOME",
        "status": "SUCCESS",
        "content_hash_sha256": blob_hash,
        "source_id": "vnexpress_sohoa",
        "requested_url": "https://vnexpress.net/order.html",
        "final_url": "https://vnexpress.net/order.html",
        "retrieved_at_real": "2026-09-07T11:00:00+07:00",
        "archive_datetime": "2026-01-31T01:53:02+07:00",
        "http_status": 200,
    }
    (tmp_path / "logs/raw_acquisition_log.jsonl").write_text(json.dumps(rec_utc) + "\n", encoding="utf-8")
    (tmp_path / "logs/acquisition_attempts_wal.jsonl").write_text(json.dumps(rec_plus7) + "\n", encoding="utf-8")

    init_run(tmp_path, "f4_order_1", mode="inventory")
    run_inventory(tmp_path, "f4_order_1", verify_inputs=False)
    dir_1 = get_run_dir(tmp_path, "f4_order_1")
    ret_1 = pq.read_table(dir_1 / "tables" / "retrievals.parquet").to_pylist()
    sv_1 = pq.read_table(dir_1 / "tables" / "source_versions.parquet").to_pylist()

    # Swap content across the two log paths -> representative flips, retrieval_id and semantic event stay identical!
    (tmp_path / "logs/raw_acquisition_log.jsonl").write_text(json.dumps(rec_plus7) + "\n", encoding="utf-8")
    (tmp_path / "logs/acquisition_attempts_wal.jsonl").write_text(json.dumps(rec_utc) + "\n", encoding="utf-8")
    init_run(tmp_path, "f4_order_2", mode="inventory")
    run_inventory(tmp_path, "f4_order_2", verify_inputs=False)
    dir_2 = get_run_dir(tmp_path, "f4_order_2")
    ret_2 = pq.read_table(dir_2 / "tables" / "retrievals.parquet").to_pylist()
    sv_2 = pq.read_table(dir_2 / "tables" / "source_versions.parquet").to_pylist()

    assert len(ret_1) == 1 and len(ret_2) == 1
    assert ret_1[0]["retrieval_id"] == ret_2[0]["retrieval_id"]
    assert sv_1[0]["source_version_id"] == sv_2[0]["source_version_id"]
    assert ret_1[0]["strict_source_input_eligible"] is True
    assert ret_2[0]["strict_source_input_eligible"] is True


def test_vnexpress_soft404_destination_v1_blocks_pilot_and_preserves_valid_controls(tmp_path, blob_writer):
    _write_minimal_sources(tmp_path)
    _, err_blob_hash = blob_writer(
        tmp_path,
        "<html><body><div>Page Not Found Error Template HTML</div></body></html>",
    )
    _, slug_404_hash = blob_writer(
        tmp_path,
        "<html><body><article><p>" + ("Bai viet hop le co so 404 trong tieu de. " * 6) + "</p></article></body></html>",
    )
    _, other_host_hash = blob_writer(
        tmp_path,
        "<html><body><article><p>" + ("Trang khac host co duong dan 404.html hop le cho rule nay. " * 5) + "</p></article></body></html>",
    )
    _, sub_host_hash = blob_writer(
        tmp_path,
        "<html><body><article><p>" + ("Subdomain khac hostname vnexpress.net khong bi chan boi rule nay. " * 5) + "</p></article></body></html>",
    )
    _, req_404_valid_final_hash = blob_writer(
        tmp_path,
        "<html><body><article><p>" + ("Requested URL 404.html nhung final URL la bai hop le. " * 5) + "</p></article></body></html>",
    )

    pilot_log = tmp_path / "data/stage_4_4_runs/stage4_4_raw_pilot_v1/raw_acquisition_log.jsonl"
    pilot_log.parent.mkdir(parents=True, exist_ok=True)
    records = [
        # Positive case 1: exact pilot reproduction (HTTP 200, version_eligible=True, complete, final_url=/404.html)
        {
            "acquisition_event_id": "acq_pilot_soft404_exact",
            "payload_sha256": err_blob_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/bai-goc-khong-ton-tai-4993785.html",
            "final_url": "https://vnexpress.net/404.html",
            "retrieved_at_real": "2026-09-07T06:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        # Positive case 2: query/fragment and uppercase host must still block
        {
            "acquisition_event_id": "acq_pilot_soft404_query",
            "payload_sha256": err_blob_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/bai-goc-4992586.html",
            "final_url": "http://VNEXPRESS.NET/404.html?from=redirect#top",
            "retrieved_at_real": "2026-09-07T06:01:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        # Negative control 1: valid article with "404" in slug
        {
            "acquisition_event_id": "acq_valid_slug_404",
            "payload_sha256": slug_404_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/loi-404-khac-phuc-ra-sao-5000001.html",
            "final_url": "https://vnexpress.net/loi-404-khac-phuc-ra-sao-5000001.html",
            "retrieved_at_real": "2026-09-07T06:02:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        # Negative control 2: another host with /404.html path
        {
            "acquisition_event_id": "acq_valid_other_host_404",
            "payload_sha256": other_host_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://example.org/404.html",
            "final_url": "https://example.org/404.html",
            "retrieved_at_real": "2026-09-07T06:03:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        # Negative control 3: subdomain with /404.html path
        {
            "acquisition_event_id": "acq_valid_sub_host_404",
            "payload_sha256": sub_host_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://cdn.vnexpress.net/404.html",
            "final_url": "https://cdn.vnexpress.net/404.html",
            "retrieved_at_real": "2026-09-07T06:04:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        # Negative control 4: requested_url=/404.html but final_url is a valid article
        {
            "acquisition_event_id": "acq_valid_req_404_final_ok",
            "payload_sha256": req_404_valid_final_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/404.html",
            "final_url": "https://vnexpress.net/bai-viet-chinh-thuc-5000002.html",
            "retrieved_at_real": "2026-09-07T06:05:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
    ]
    pilot_log.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "soft404_dest_run", mode="inventory")
    run_inventory(tmp_path, "soft404_dest_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "soft404_dest_run")

    ret_rows = pq.read_table(run_dir / "tables" / "retrievals.parquet").to_pylist()
    inv_rows = pq.read_table(run_dir / "tables" / "raw_inventory.parquet").to_pylist()
    rsv_rows = pq.read_table(run_dir / "tables" / "raw_source_versions.parquet").to_pylist()
    dm_rows = pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()
    prov_rows = pq.read_table(run_dir / "tables" / "provenance_recovery_ledger.parquet").to_pylist()
    input_lock = read_json(run_dir / "inputs" / "input_lock.json")

    assert input_lock["eligibility_rule_version"] == "acquisition_success_v3"
    assert input_lock["soft404_destination_rule_version"] == "vnexpress_soft404_destination_v1"

    by_blob: dict[str, list[dict]] = {}
    for r in ret_rows:
        by_blob.setdefault(r["raw_blob_sha256"], []).append(r)

    blocked_pilot = by_blob[err_blob_hash]
    assert len(blocked_pilot) == 2
    assert all(r["strict_source_input_eligible"] is False for r in blocked_pilot)
    assert all(r["provenance_status"] == "acquisition_success_v3:SOFT404_VNEXPRESS_DESTINATION_V1" for r in blocked_pilot)

    for valid_hash in (slug_404_hash, other_host_hash, sub_host_hash, req_404_valid_final_hash):
        assert len(by_blob[valid_hash]) == 1
        assert by_blob[valid_hash][0]["strict_source_input_eligible"] is True
        assert by_blob[valid_hash][0]["provenance_status"] == "VERIFIED_ACQUISITION_EVIDENCE"

    assert {r["content_hash_sha256"] for r in rsv_rows} == {
        slug_404_hash,
        other_host_hash,
        sub_host_hash,
        req_404_valid_final_hash,
    }
    assert {r["raw_blob_sha256"] for r in dm_rows} == {
        slug_404_hash,
        other_host_hash,
        sub_host_hash,
        req_404_valid_final_hash,
    }
    inv_by_hash = {r["raw_blob_sha256"]: r for r in inv_rows}
    assert inv_by_hash[err_blob_hash]["strict_input_eligible"] is False
    assert any(
        p["raw_blob_sha256"] == err_blob_hash
        and p["field_name"] == "final_url"
        and "vnexpress_soft404_destination_v1" in str(p["reason"])
        for p in prov_rows
    )


def test_document_memberships_end_to_end_contract_excludes_adverse_blobs_and_preserves_multi_retrieval_provenance(
    tmp_path, blob_writer
):
    _write_minimal_sources(tmp_path)
    _, shared_hash = blob_writer(
        tmp_path,
        "<html><body><article><p>" + ("Noi dung hop le duoc thu hai lan cung blob. " * 6) + "</p></article></body></html>",
    )
    _, adverse_hash = blob_writer(
        tmp_path,
        "<html><body><div>Trang loi 404 HTML khong phai bai bao hop le.</div></body></html>",
    )

    log_path = tmp_path / "data/stage_4_4_runs/stage4_4_raw_pilot_v1/raw_acquisition_log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    records = [
        {
            "acquisition_event_id": "acq_shared_1",
            "payload_sha256": shared_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/shared-article-1.html",
            "final_url": "https://vnexpress.net/shared-article-1.html",
            "retrieved_at_real": "2026-09-07T06:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        {
            "acquisition_event_id": "acq_shared_2",
            "payload_sha256": shared_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/shared-article-1.html",
            "final_url": "https://vnexpress.net/shared-article-1.html",
            "retrieved_at_real": "2026-09-07T07:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        {
            "acquisition_event_id": "acq_adverse_only",
            "payload_sha256": adverse_hash,
            "source_id": "vnexpress_sohoa",
            "requested_url": "https://vnexpress.net/missing-page.html",
            "final_url": "https://vnexpress.net/404.html",
            "retrieved_at_real": "2026-09-07T08:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
    ]
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "doc_mem_contract_run", mode="inventory")
    run_inventory(tmp_path, "doc_mem_contract_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "doc_mem_contract_run")

    tables = {
        name: pq.read_table(run_dir / "tables" / f"{name}.parquet").to_pylist()
        for name in ("raw_inventory", "retrievals", "body_variants", "document_clusters", "document_memberships")
    }
    assert validate_foreign_keys(tables) == []
    assert validate_document_membership_provenance(tables) == []

    dm_rows = tables["document_memberships"]
    assert len(dm_rows) == 1
    assert dm_rows[0]["raw_blob_sha256"] == shared_hash
    assert dm_rows[0]["strict_input_eligible"] is True
    assert len(json.loads(dm_rows[0]["retrieval_ids_json"])) == 2
    assert {r["raw_blob_sha256"] for r in dm_rows} == {shared_hash}


def _write_raw_html_blob(repo_root: Path, html: str) -> str:
    payload = html.encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    path = repo_root / "data" / "raw" / "stage_4_4" / "blobs" / "sha256" / digest[:2] / f"{digest}.bin"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return digest


def _write_both_sources(repo_root: Path) -> None:
    sources_cfg = repo_root / "config" / "sources.yaml"
    sources_cfg.parent.mkdir(parents=True, exist_ok=True)
    sources_cfg.write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    },
                    "tuoitre_congnghe": {
                        "source_id": "tuoitre_congnghe",
                        "name": "Tuoi Tre Cong Nghe",
                        "domain": "tuoitre.vn",
                        "source_type": "news",
                        "rss": "https://tuoitre.vn/rss/nhip-song-so.rss",
                        "enabled": True,
                    },
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def test_body_parser_02_tuoitre_ignores_related_teaser_and_handles_edge_cases(tmp_path: Path):
    _write_both_sources(tmp_path)
    normal_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><head>
        <script type="application/ld+json">{"datePublished": "2026-01-13T15:31:00+07:00"}</script></head><body>
        <div class="box-category-middle"><article class="box-category-item">Teaser bài liên quan sai hoàn toàn</article></div>
        <h1 class="detail-title">Mô hình AI Việt mới</h1>
        <p class="detail-sapo">Sapo chuẩn xác.</p>
        <div data-role="content"><p>Nội dung bài viết đầy đủ.</p></div>
        </body></html>""",
    )
    missing_date_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <div class="box-category-middle"><article class="box-category-item">Teaser ngắn</article></div>
        <h1 class="detail-title">Bài thiếu datePublished</h1>
        <p class="detail-sapo">Sapo vẫn đủ.</p>
        <div data-role="content"><p>Văn bản vẫn trích bình thường.</p></div>
        </body></html>""",
    )
    missing_title_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><head><title>Tiêu đề trên tab không tự điền</title></head><body>
        <div class="box-category-middle"><article class="box-category-item">Teaser không được lấy làm tiêu đề</article></div>
        <div data-role="content"><p>Megastory đoạn một.</p><p>Megastory đoạn hai.</p></div>
        </body></html>""",
    )
    empty_body_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <article class="box-category-item">Teaser bài khác</article>
        <h1 class="detail-title">Infographic quy định mới</h1>
        <p class="detail-sapo">Sapo ngắn hơn 100 ký tự.</p>
        <div data-role="content"><figure class="VCSortableInPreviewMode"><p class="PhotoCMS_Caption">Ảnh đồ họa</p></figure></div>
        </body></html>""",
    )

    log_path = tmp_path / "data/stage_4_4_runs/stage4_4_raw_pilot_v1/raw_acquisition_log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    records = [
        {
            "acquisition_event_id": f"tt_{idx}",
            "payload_sha256": digest,
            "source_id": "tuoitre_congnghe",
            "requested_url": f"https://tuoitre.vn/bai-{idx}.htm",
            "final_url": f"https://tuoitre.vn/bai-{idx}.htm",
            "retrieved_at_real": f"2026-09-07T0{idx}:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        }
        for idx, digest in enumerate([normal_hash, missing_date_hash, missing_title_hash, empty_body_hash], start=1)
    ]
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "tt_parser02_run", mode="inventory")
    run_inventory(tmp_path, "tt_parser02_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "tt_parser02_run")

    dm_by_hash = {r["raw_blob_sha256"]: r for r in pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()}
    bv_by_id = {r["body_variant_id"]: r for r in pq.read_table(run_dir / "tables" / "body_variants.parquet").to_pylist()}
    ledger = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()
    input_lock = read_json(run_dir / "inputs" / "input_lock.json")

    assert input_lock["body_parser_version"] == "html_body_extract_v2"
    assert len(dm_by_hash) == 4
    assert all(dm["body_variant_id"] is not None for dm in dm_by_hash.values())

    def _text_and_flags(raw_sha: str) -> tuple[str, dict, list[str]]:
        bv = bv_by_id[dm_by_hash[raw_sha]["body_variant_id"]]
        txt = (run_dir / bv["body_blob_relative_path"]).read_bytes().decode("utf-8")
        return txt, bv, json.loads(bv["quality_flags_json"])

    norm_txt, norm_bv, _ = _text_and_flags(normal_hash)
    assert norm_bv["parser_version"] == "html_body_extract_v2"
    assert "Mô hình AI Việt mới" in norm_txt and "Nội dung bài viết đầy đủ." in norm_txt
    assert "Teaser bài liên quan" not in norm_txt

    nodate_txt, _, nodate_flags = _text_and_flags(missing_date_hash)
    assert "Bài thiếu datePublished" in nodate_txt and "Văn bản vẫn trích bình thường." in nodate_txt
    assert "TUOITRE_DATE_PUBLISHED_MISSING" in nodate_flags

    notitle_txt, _, notitle_flags = _text_and_flags(missing_title_hash)
    assert notitle_txt == "Megastory đoạn một.\nMegastory đoạn hai."
    assert "Teaser" not in notitle_txt and "Tiêu đề trên tab" not in notitle_txt
    assert {"MISSING_TITLE", "MISSING_SAPO", "UNVERIFIED_ARTICLE_REGION_HOLD"} <= set(notitle_flags)

    empty_txt, _, empty_flags = _text_and_flags(empty_body_hash)
    assert empty_txt == "Infographic quy định mới\nSapo ngắn hơn 100 ký tự."
    assert len(empty_txt) < 100  # Not dropped solely for < 100 chars
    assert {"MISSING_BODY_CONTENT", "TITLE_SAPO_ONLY"} <= set(empty_flags)

    comp_issues = {r["raw_blob_sha256"] for r in ledger if r["issue_type"] == "BODY_COMPONENT_MISSING"}
    assert comp_issues == {missing_title_hash, empty_body_hash}


def test_body_parser_02_vnexpress_layouts_and_node_containment_without_sentence_dedup(tmp_path: Path):
    _write_both_sources(tmp_path)
    video_short_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <div class="sidebar-1">
          <h1 class="title-detail">Trải nghiệm AI trên điện thoại mới</h1>
          <p class="description">Video giới thiệu tính năng mới vừa ra mắt sáng nay tại triển lãm công nghệ thường niên.</p>
          <article class="fck_detail"><p class="Normal">Tuấn Hưng</p></article>
        </div></body></html>""",
    )
    sidebar_repeat_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <div class="sidebar-1">
          <h1 class="title-detail">Công nghệ pin mới cho xe điện</h1>
          <p class="description">Pin mới tăng mật độ năng lượng thêm 20%.</p>
          <article class="fck_detail">
            <p class="Normal">Pin mới tăng mật độ năng lượng thêm 20%.</p>
            <p class="Normal">Đoạn phân tích chi tiết của bài.</p>
          </article>
        </div></body></html>""",
    )
    clearfix_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <main class="clearfix">
          <article class="fck_detail">
            <h1 class="title-detail">Tiêu đề nằm trong fck_detail</h1>
            <p class="description">Sapo nằm trong fck_detail.</p>
            <p class="Normal">Thân bài mở rộng.</p>
          </article>
        </main></body></html>""",
    )
    longform_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <section class="section page-detail top-detail">
          <div class="width_common longform_wrapper">
            <h1>Longform công nghệ 2026</h1>
            <p class="Normal">Nội dung longform dài đầy đủ.</p>
          </div>
        </section></body></html>""",
    )

    log_path = tmp_path / "data/stage_4_4_runs/stage4_4_raw_pilot_v1/raw_acquisition_log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    records = [
        {
            "acquisition_event_id": f"vne_{idx}",
            "payload_sha256": digest,
            "source_id": "vnexpress_sohoa",
            "requested_url": f"https://vnexpress.net/vne-{idx}.html",
            "final_url": f"https://vnexpress.net/vne-{idx}.html",
            "retrieved_at_real": f"2026-09-07T0{idx}:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        }
        for idx, digest in enumerate([video_short_hash, sidebar_repeat_hash, clearfix_hash, longform_hash], start=1)
    ]
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "vne_parser02_run", mode="inventory")
    run_inventory(tmp_path, "vne_parser02_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "vne_parser02_run")

    dm_by_hash = {r["raw_blob_sha256"]: r for r in pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()}
    bv_by_id = {r["body_variant_id"]: r for r in pq.read_table(run_dir / "tables" / "body_variants.parquet").to_pylist()}

    def _body_text(raw_sha: str) -> str:
        bv = bv_by_id[dm_by_hash[raw_sha]["body_variant_id"]]
        return (run_dir / bv["body_blob_relative_path"]).read_bytes().decode("utf-8")

    vid_txt = _body_text(video_short_hash)
    assert "Trải nghiệm AI trên điện thoại mới" in vid_txt
    assert "Video giới thiệu tính năng mới" in vid_txt
    assert "Tuấn Hưng" in vid_txt

    # Genuine repeated sentence in body is NOT deleted by string dedup.
    rep_txt = _body_text(sidebar_repeat_hash)
    assert rep_txt.count("Pin mới tăng mật độ năng lượng thêm 20%.") == 2

    # Same DOM node inside fck_detail is NOT duplicated.
    clf_txt = _body_text(clearfix_hash)
    assert clf_txt.count("Tiêu đề nằm trong fck_detail") == 1
    assert clf_txt.count("Sapo nằm trong fck_detail.") == 1

    lf_txt = _body_text(longform_hash)
    assert "Longform công nghệ 2026" in lf_txt and "Nội dung longform dài đầy đủ." in lf_txt


def test_body_parser_02_flags_unknown_and_blocks_conflicting_sources_with_source_keyed_cache(tmp_path: Path):
    _write_both_sources(tmp_path)
    conflict_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <h1 class="detail-title">Shared HTML</h1>
        <div data-role="content"><p>Content body.</p></div>
        </body></html>""",
    )
    unknown_hash = _write_raw_html_blob(
        tmp_path,
        "<!doctype html><html><body><article><p>Article from unknown publisher.</p></article></body></html>",
    )

    log_path = tmp_path / "logs/mixed_sources.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    records = [
        {
            "event_id": "conf_1",
            "status": "SUCCESS",
            "payload_sha256": conflict_hash,
            "source_id": "tuoitre_congnghe",
            "final_url": "https://tuoitre.vn/shared.htm",
            "retrieved_at_real": "2026-09-07T01:00:00+00:00",
        },
        {
            "event_id": "conf_2",
            "status": "SUCCESS",
            "payload_sha256": conflict_hash,
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/shared.html",
            "retrieved_at_real": "2026-09-07T02:00:00+00:00",
        },
        {
            "event_id": "unk_1",
            "status": "SUCCESS",
            "payload_sha256": unknown_hash,
            "source_id": "unknown_publisher_x",
            "final_url": "https://unknown.test/post.html",
            "retrieved_at_real": "2026-09-07T03:00:00+00:00",
        },
    ]
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "src_conflict_unk_run", mode="inventory")
    run_inventory(tmp_path, "src_conflict_unk_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "src_conflict_unk_run")

    dm_by_hash = {r["raw_blob_sha256"]: r for r in pq.read_table(run_dir / "tables" / "document_memberships.parquet").to_pylist()}
    bv_by_id = {r["body_variant_id"]: r for r in pq.read_table(run_dir / "tables" / "body_variants.parquet").to_pylist()}
    ledger = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()

    assert dm_by_hash[conflict_hash]["body_variant_id"] is None
    assert dm_by_hash[conflict_hash]["membership_status"] == "CONFLICTING_SOURCE_ID"
    assert any(
        r["issue_type"] == "BODY_EXTRACTION_NOT_READY"
        and r["raw_blob_sha256"] == conflict_hash
        and "CONFLICTING_SOURCE_ID" in str(r["reason"])
        for r in ledger
    )

    unk_bv = bv_by_id[dm_by_hash[unknown_hash]["body_variant_id"]]
    unk_flags = json.loads(unk_bv["quality_flags_json"])
    assert "UNREGISTERED_PARSER_SOURCE:unknown_publisher_x" in unk_flags
    assert any(
        r["issue_type"] == "UNREGISTERED_PARSER_SOURCE" and r["raw_blob_sha256"] == unknown_hash
        for r in ledger
    )


def test_s45_contract_02_inventory_exact_canonical_preserves_multi_retrieval_hold_and_title_sapo_only(tmp_path: Path):
    _write_both_sources(tmp_path)
    # Identical article text in two separate raw HTML blobs (different comments -> distinct raw_blob_sha256, same body_text)
    same_text_a = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><!-- crawl A --><body>
        <h1 class="detail-title">Bài viết chuẩn hai bản thu</h1>
        <p class="detail-sapo">Sapo giống hệt.</p>
        <div data-role="content"><p>Nội dung giống nhau hoàn toàn.</p></div>
        </body></html>""",
    )
    same_text_b = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><!-- crawl B --><body>
        <h1 class="detail-title">Bài viết chuẩn hai bản thu</h1>
        <p class="detail-sapo">Sapo giống hệt.</p>
        <div data-role="content"><p>Nội dung giống nhau hoàn toàn.</p></div>
        </body></html>""",
    )
    hold_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <div data-role="content"><p>Megastory HOLD không có h1.detail-title.</p></div>
        </body></html>""",
    )
    title_sapo_hash = _write_raw_html_blob(
        tmp_path,
        """<!doctype html><html><body>
        <h1 class="detail-title">Bài chỉ có tiêu đề và sapo</h1>
        <p class="detail-sapo">Sapo thật.</p>
        <div data-role="content"><figure class="VCSortableInPreviewMode"><p>Ảnh</p></figure></div>
        </body></html>""",
    )

    log_path = tmp_path / "data/stage_4_4_runs/stage4_4_raw_pilot_v1/raw_acquisition_log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    records = [
        # Two distinct retrievals pointing to same_text_a
        {
            "acquisition_event_id": "s45_a1",
            "payload_sha256": same_text_a,
            "source_id": "tuoitre_congnghe",
            "requested_url": "https://tuoitre.vn/a.htm",
            "final_url": "https://tuoitre.vn/a.htm",
            "retrieved_at_real": "2026-09-07T01:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        {
            "acquisition_event_id": "s45_a2",
            "payload_sha256": same_text_a,
            "source_id": "tuoitre_congnghe",
            "requested_url": "https://tuoitre.vn/a-mirror.htm",
            "final_url": "https://tuoitre.vn/a-mirror.htm",
            "retrieved_at_real": "2026-09-07T02:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        {
            "acquisition_event_id": "s45_b1",
            "payload_sha256": same_text_b,
            "source_id": "tuoitre_congnghe",
            "requested_url": "https://tuoitre.vn/b.htm",
            "final_url": "https://tuoitre.vn/b.htm",
            "retrieved_at_real": "2026-09-07T03:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        {
            "acquisition_event_id": "s45_hold",
            "payload_sha256": hold_hash,
            "source_id": "tuoitre_congnghe",
            "requested_url": "https://tuoitre.vn/hold.htm",
            "final_url": "https://tuoitre.vn/hold.htm",
            "retrieved_at_real": "2026-09-07T04:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
        {
            "acquisition_event_id": "s45_ts",
            "payload_sha256": title_sapo_hash,
            "source_id": "tuoitre_congnghe",
            "requested_url": "https://tuoitre.vn/ts.htm",
            "final_url": "https://tuoitre.vn/ts.htm",
            "retrieved_at_real": "2026-09-07T05:00:00+00:00",
            "http_status": 200,
            "version_eligible": True,
            "provenance_status": "complete",
        },
    ]
    log_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    init_run(tmp_path, "s45_contract_inv_run", mode="inventory")
    run_inventory(tmp_path, "s45_contract_inv_run", verify_inputs=False)
    run_dir = get_run_dir(tmp_path, "s45_contract_inv_run")

    tables = {
        name: pq.read_table(run_dir / "tables" / f"{name}.parquet").to_pylist()
        for name in (
            "raw_inventory", "retrievals", "source_versions", "body_variants", "document_clusters",
            "document_memberships", "near_duplicate_candidates", "lineage_edges", "missing_coverage_ledger",
        )
    }
    assert validate_foreign_keys(tables) == []
    assert validate_document_membership_provenance(tables) == []

    dm_by_hash = {r["raw_blob_sha256"]: r for r in tables["document_memberships"]}
    # Multiple retrievals preserved on member a without losing provenance, while size-2 cluster gets technical canonical.
    assert len(json.loads(dm_by_hash[same_text_a]["retrieval_ids_json"])) == 2
    assert len(json.loads(dm_by_hash[same_text_b]["retrieval_ids_json"])) == 1
    assert dm_by_hash[same_text_a]["exact_cluster_id"] == dm_by_hash[same_text_b]["exact_cluster_id"]

    cluster_by_id = {r["cluster_id"]: r for r in tables["document_clusters"]}
    shared_cluster = cluster_by_id[dm_by_hash[same_text_a]["exact_cluster_id"]]
    expected_members = sorted([dm_by_hash[same_text_a]["membership_id"], dm_by_hash[same_text_b]["membership_id"]])
    assert shared_cluster["member_count"] == 2
    assert json.loads(shared_cluster["member_ids_json"]) == expected_members
    assert shared_cluster["canonical_document_id"] == expected_members[0]
    assert shared_cluster["canonical_selection_rule"] == "MIN_LEX_MEMBERSHIP_ID_V1"
    assert shared_cluster["algorithm_version"] == "exact_body_sha256_v1"
    assert shared_cluster["dedup_score"] is None
    assert "source_lineage_group_id" not in shared_cluster

    # HOLD and title+sapo-only preserved in inventory + missing_coverage_ledger.
    assert dm_by_hash[hold_hash]["body_variant_id"] is not None
    assert dm_by_hash[title_sapo_hash]["body_variant_id"] is not None
    bv_by_id = {r["body_variant_id"]: r for r in tables["body_variants"]}
    assert "UNVERIFIED_ARTICLE_REGION_HOLD" in json.loads(bv_by_id[dm_by_hash[hold_hash]["body_variant_id"]]["quality_flags_json"])
    assert "TITLE_SAPO_ONLY" in json.loads(bv_by_id[dm_by_hash[title_sapo_hash]["body_variant_id"]]["quality_flags_json"])
    comp_hashes = {r["raw_blob_sha256"] for r in tables["missing_coverage_ledger"] if r["issue_type"] == "BODY_COMPONENT_MISSING"}
    assert comp_hashes == {hold_hash, title_sapo_hash}

    # Near-duplicate stays disabled/not merged and lineage_edges stays empty without attested copy_origin_evidence.
    near_rows = tables["near_duplicate_candidates"]
    assert len(near_rows) == 1
    assert near_rows[0]["merge_decision"] == "NOT_APPLICABLE"
    assert near_rows[0]["algorithm_version"] == "EXACT_ONLY_STAGE_A_V1"
    assert tables["lineage_edges"] == []
