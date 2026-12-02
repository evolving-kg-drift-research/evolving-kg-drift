from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml

from kg_pipeline.contract_authority import audit_machine_contract
from kg_pipeline.contracts import (
    CONTRACT_VERSION,
    FOREIGN_KEYS,
    PRIMARY_KEYS,
    TABLE_SCHEMAS,
    ContractError,
    make_row,
    table_from_rows,
    validate_document_cluster_rows,
    validate_document_membership_provenance,
    validate_foreign_keys,
    validate_lineage_edge_rows,
    validate_near_duplicate_candidate_rows,
)
from kg_pipeline.evidence import (
    IDENTITY_NORMALIZATION_VERSION,
    NFC_NORMALIZATION_VERSION,
    certify_body_variant_span,
    normalize_clean_text,
)
from kg_pipeline.hashing import sha256_text
from kg_pipeline.inventory import (
    LEGACY_PARSER_VERSION,
    PARSER_VERSION,
    _recovery_row,
    extract_body,
    extract_body_for_source,
)
from kg_pipeline.run import init_run, load_run_manifest
from kg_pipeline.storage import ArtifactConflict, verify_parquet_artifact, write_parquet_immutable
from temporal.schema import ContractError as TemporalContractError


def _contract(root: Path) -> tuple[Path, dict]:
    schema = TABLE_SCHEMAS["retrievals"]
    fields = [field for field in schema if field.name != "schema_version"]
    document = {"schema_version": "fixture-typed-v1", "retrievals": {
        "fields": [field.name for field in fields],
        "columns": {field.name: {"arrow_type": str(field.type), "nullable": field.nullable} for field in fields},
        "primary_key": PRIMARY_KEYS["retrievals"],
        "foreign_keys": {field: list(target) for field, target in FOREIGN_KEYS.get("retrievals", {}).items()},
    }}
    path = root / "config/schema.yaml"
    path.parent.mkdir()
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    return path, document


@pytest.mark.parametrize("mutation", ["type", "nullable", "missing", "primary", "foreign"])
def test_declared_physical_contract_is_not_ignored(tmp_path: Path, mutation: str):
    path, document = _contract(tmp_path)
    declaration = document["retrievals"]
    if mutation == "type":
        declaration["columns"]["retrieval_id"]["arrow_type"] = "int64"
    elif mutation == "nullable":
        declaration["columns"]["retrieval_id"]["nullable"] = not TABLE_SCHEMAS["retrievals"].field("retrieval_id").nullable
    elif mutation == "missing":
        del declaration["columns"]["retrieval_id"]
    elif mutation == "primary":
        declaration["primary_key"] = ["raw_blob_sha256"]
    else:
        declaration["foreign_keys"] = {"source_id": ["missing_table", "missing_id"]}
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    result = audit_machine_contract(tmp_path)
    assert result["status"] == "BLOCKED"


def test_matching_typed_contract_and_legacy_scope_are_distinguished(tmp_path: Path):
    path, document = _contract(tmp_path)
    result = audit_machine_contract(tmp_path)
    assert result["status"] == "PASS"
    assert result["tables"][0]["physical_contract"]["status"] == "PASS"
    del document["retrievals"]["columns"]
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    assert audit_machine_contract(tmp_path)["tables"][0]["physical_contract"]["status"] == "UNDECLARED"


def test_raw_source_versions_typed_physical_contract_audit(tmp_path: Path):
    # Independent literal declaration (does not mirror runtime FOREIGN_KEYS or PRIMARY_KEYS).
    document = {
        "schema_version": "fixture-typed-v1",
        "source_registry": {
            "fields": [
                "source_id",
                "name",
                "domain",
                "source_type",
                "rss",
                "enabled",
                "trust_notes",
                "archive_availability",
                "robots_legal_notes",
            ],
            "columns": {
                "source_id": {"arrow_type": "string", "nullable": False},
                "name": {"arrow_type": "string", "nullable": False},
                "domain": {"arrow_type": "string", "nullable": False},
                "source_type": {"arrow_type": "string", "nullable": False},
                "rss": {"arrow_type": "string", "nullable": True},
                "enabled": {"arrow_type": "bool", "nullable": False},
                "trust_notes": {"arrow_type": "string", "nullable": True},
                "archive_availability": {"arrow_type": "string", "nullable": True},
                "robots_legal_notes": {"arrow_type": "string", "nullable": True},
            },
            "primary_key": ["source_id"],
            "foreign_keys": {},
        },
        "raw_source_versions": {
            "fields": [
                "raw_source_id",
                "source_id",
                "url",
                "content_hash_sha256",
                "retrieved_at_real",
                "published_at_declared",
                "updated_at_declared",
                "archive_or_revision_datetime",
                "source_version_relation",
                "raw_blob_path",
            ],
            "columns": {
                "raw_source_id": {"arrow_type": "string", "nullable": False},
                "source_id": {"arrow_type": "string", "nullable": False},
                "url": {"arrow_type": "string", "nullable": False},
                "content_hash_sha256": {"arrow_type": "string", "nullable": False},
                "retrieved_at_real": {"arrow_type": "string", "nullable": False},
                "published_at_declared": {"arrow_type": "string", "nullable": True},
                "updated_at_declared": {"arrow_type": "string", "nullable": True},
                "archive_or_revision_datetime": {"arrow_type": "string", "nullable": True},
                "source_version_relation": {"arrow_type": "string", "nullable": False},
                "raw_blob_path": {"arrow_type": "string", "nullable": False},
            },
            "primary_key": ["raw_source_id"],
            "foreign_keys": {"source_id": ["source_registry", "source_id"]},
        },
    }
    path = tmp_path / "config/schema.yaml"
    path.parent.mkdir()
    path.write_text(yaml.safe_dump(document), encoding="utf-8")

    passing = audit_machine_contract(tmp_path, ["source_registry", "raw_source_versions"])
    assert passing["status"] == "PASS"
    assert all(entry["physical_contract"]["status"] == "PASS" for entry in passing["tables"])

    document["raw_source_versions"]["foreign_keys"] = {}
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    fk_blocked = audit_machine_contract(tmp_path, ["source_registry", "raw_source_versions"])
    assert fk_blocked["status"] == "BLOCKED"
    assert "FOREIGN_KEYS_MISMATCH_OR_UNDECLARED" in fk_blocked["tables"][1]["physical_contract"]["issues"]

    document["raw_source_versions"]["foreign_keys"] = {"source_id": ["source_registry", "source_id"]}
    document["raw_source_versions"]["columns"]["retrieved_at_real"]["nullable"] = True
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    null_blocked = audit_machine_contract(tmp_path, ["source_registry", "raw_source_versions"])
    assert null_blocked["status"] == "BLOCKED"
    assert "NULLABILITY_MISMATCH:retrieved_at_real" in null_blocked["tables"][1]["physical_contract"]["issues"]


def test_raw_source_versions_foreign_key_data_validation():
    registry_row = make_row(
        "source_registry",
        source_id="vnexpress_sohoa",
        name="VnExpress So Hoa",
        domain="vnexpress.net",
        source_type="news",
        rss="https://vnexpress.net/rss/so-hoa.rss",
        enabled=True,
        trust_notes="Tech news",
        archive_availability="unknown",
        robots_legal_notes="check_before_crawl",
    )
    valid_raw_row = make_row(
        "raw_source_versions",
        raw_source_id="rawsrc_valid",
        source_id="vnexpress_sohoa",
        url="https://vnexpress.net/ai-sample.html",
        content_hash_sha256="a" * 64,
        retrieved_at_real="2025-10-01T09:00:00+00:00",
        published_at_declared="2025-10-01T08:00:00+07:00",
        updated_at_declared=None,
        archive_or_revision_datetime=None,
        source_version_relation="unknown",
        raw_blob_path="data/raw/blobs/aa.html",
    )
    orphan_raw_row = {
        **valid_raw_row,
        "raw_source_id": "rawsrc_orphan",
        "source_id": "unregistered_blog",
    }

    registry_table = table_from_rows("source_registry", [registry_row])
    valid_raw_table = table_from_rows("raw_source_versions", [valid_raw_row])
    orphan_raw_table = table_from_rows("raw_source_versions", [orphan_raw_row])

    assert validate_foreign_keys({
        "source_registry": registry_table.to_pylist(),
        "raw_source_versions": valid_raw_table.to_pylist(),
    }) == []

    orphan_errors = validate_foreign_keys({
        "source_registry": registry_table.to_pylist(),
        "raw_source_versions": orphan_raw_table.to_pylist(),
    })
    assert orphan_errors == [
        "raw_source_versions[0].source_id='unregistered_blog' not found in source_registry.source_id"
    ]

    missing_parent_errors = validate_foreign_keys({
        "raw_source_versions": valid_raw_table.to_pylist(),
    })
    assert missing_parent_errors == [
        "Missing parent table source_registry required by raw_source_versions.source_id"
    ]


def test_raw_source_versions_missing_retrieved_at_real_never_substitutes_published_or_mtime():
    blob_hash = "a" * 64
    recovery = _recovery_row(
        blob_hash,
        {
            "source_id": "vnexpress_sohoa",
            "final_url": "https://vnexpress.net/ai-sample.html",
            "published_at_declared": "2025-10-01T08:00:00+07:00",
            "file_mtime": "2025-10-02T00:00:00+00:00",
        },
        "data/raw/sample_log.jsonl",
        "line:1",
        "b" * 64,
        set(),
        False,
    )
    assert recovery["provenance_status"] == "PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN"
    assert recovery["strict_source_input_eligible"] is False
    assert recovery["retrieved_at_real"] is None

    base = make_row(
        "raw_source_versions",
        raw_source_id="rawsrc_1",
        source_id="vnexpress_sohoa",
        url="https://vnexpress.net/ai-sample.html",
        content_hash_sha256=blob_hash,
        retrieved_at_real=None,
        published_at_declared="2025-10-01T08:00:00+07:00",
        updated_at_declared=None,
        archive_or_revision_datetime=None,
        source_version_relation="unknown",
        raw_blob_path="data/raw/blobs/aa.html",
    )
    with pytest.raises(ContractError, match="retrieved_at_real"):
        table_from_rows("raw_source_versions", [base])

    naive = {**base, "retrieved_at_real": "2025-10-01T08:00:00"}
    with pytest.raises(ContractError, match="retrieved_at_real"):
        table_from_rows("raw_source_versions", [naive])

    valid = {**base, "retrieved_at_real": "2025-10-01T09:00:00+00:00"}
    table = table_from_rows("raw_source_versions", [valid])
    assert table.num_rows == 1
    assert table.schema.names == [
        "schema_version",
        "raw_source_id",
        "source_id",
        "url",
        "content_hash_sha256",
        "retrieved_at_real",
        "published_at_declared",
        "updated_at_declared",
        "archive_or_revision_datetime",
        "source_version_relation",
        "raw_blob_path",
    ]
    assert table.to_pylist()[0]["schema_version"] == CONTRACT_VERSION


def test_source_registry_rss_write_path_accepts_string_or_null_and_rejects_list():
    base = make_row(
        "source_registry",
        source_id="vnexpress_sohoa",
        name="VnExpress So Hoa",
        domain="vnexpress.net",
        source_type="news",
        rss="https://vnexpress.net/rss/so-hoa.rss",
        enabled=True,
        trust_notes="Tech news",
        archive_availability="unknown",
        robots_legal_notes="check_before_crawl",
    )
    single_url_table = table_from_rows("source_registry", [base])
    assert single_url_table.schema.field("rss").type == "string"
    assert single_url_table.schema.field("rss").nullable is True
    assert single_url_table.to_pylist()[0]["rss"] == "https://vnexpress.net/rss/so-hoa.rss"

    null_rss_table = table_from_rows("source_registry", [{**base, "rss": None}])
    assert null_rss_table.to_pylist()[0]["rss"] is None

    with pytest.raises(ContractError, match="rss"):
        table_from_rows("source_registry", [{**base, "rss": ["https://vnexpress.net/rss/so-hoa.rss"]}])

    candidate_path = Path(__file__).resolve().parents[2] / "docs/audit/m1_acceptance_design_v2/schema_1_1_candidate.yaml"
    candidate = yaml.safe_load(candidate_path.read_text(encoding="utf-8"))
    assert candidate["source_registry"]["columns"]["rss"] == {"arrow_type": "string", "nullable": True}
    assert candidate["raw_source_versions"]["foreign_keys"] == {"source_id": ["source_registry", "source_id"]}


def _body_variants_v11_schema() -> pa.Schema:
    return pa.schema(
        [
            pa.field("schema_version", pa.string(), nullable=False),
            pa.field("body_variant_id", pa.string(), nullable=False),
            pa.field("body_text_sha256", pa.string(), nullable=False),
            pa.field("body_blob_relative_path", pa.string(), nullable=False),
            pa.field("parser_version", pa.string(), nullable=False),
            pa.field("parser_fingerprint_sha256", pa.string(), nullable=False),
            pa.field("decoder", pa.string(), nullable=False),
            pa.field("selector", pa.string(), nullable=False),
            pa.field("text_char_count", pa.int64(), nullable=False),
            pa.field("extraction_status", pa.string(), nullable=False),
            pa.field("quality_flags_json", pa.string(), nullable=False),
            pa.field("normalization_version", pa.string(), nullable=False),
        ]
    )


def _write_body_variant_fixture(
    run_dir: Path,
    body_variant_id: str,
    clean_text: str,
    *,
    normalization_version: str | None,
) -> dict:
    body_hash = sha256_text(clean_text)
    rel_path = f"body_blobs/sha256/{body_hash[:2]}/{body_hash}.txt"
    blob_path = run_dir / rel_path
    blob_path.parent.mkdir(parents=True, exist_ok=True)
    blob_path.write_bytes(clean_text.encode("utf-8"))
    row = {
        "schema_version": CONTRACT_VERSION,
        "body_variant_id": body_variant_id,
        "body_text_sha256": body_hash,
        "body_blob_relative_path": rel_path,
        "parser_version": "html_body_extract_v1",
        "parser_fingerprint_sha256": "a" * 64,
        "decoder": "utf-8",
        "selector": "article",
        "text_char_count": len(clean_text),
        "extraction_status": "EXTRACTED",
        "quality_flags_json": '["BODY_EXTRACTED"]',
    }
    if normalization_version is not None:
        row["normalization_version"] = normalization_version
    return row


def test_body_variants_parquet_roundtrip_explicit_normalization_version(tmp_path: Path):
    run_dir = tmp_path / "run_explicit"
    text = "Vingroup appointed a new CEO in Hanoi."
    row = _write_body_variant_fixture(
        run_dir,
        "bv_explicit_1",
        text,
        normalization_version=IDENTITY_NORMALIZATION_VERSION,
    )
    parquet_path = run_dir / "tables" / "body_variants.parquet"
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist([row], schema=_body_variants_v11_schema()), parquet_path)

    loaded_table = pq.read_table(parquet_path)
    assert loaded_table.schema.field("normalization_version").nullable is False
    loaded_row = loaded_table.to_pylist()[0]
    loaded_text = (run_dir / loaded_row["body_blob_relative_path"]).read_bytes().decode("utf-8")

    span = certify_body_variant_span(loaded_row, loaded_text, 0, 8)
    assert loaded_row["normalization_version"] == IDENTITY_NORMALIZATION_VERSION
    assert span.clean_text_sha256 == loaded_row["body_text_sha256"]
    assert span.text_sha256 == sha256_text("Vingroup")
    assert loaded_text[span.start : span.end] == "Vingroup"


def test_body_variants_historical_missing_normalization_blocks_span_certification(tmp_path: Path):
    legacy_dir = tmp_path / "run_legacy_10col"
    text = "Legacy extracted body without normalization evidence."
    legacy_row = _write_body_variant_fixture(
        legacy_dir,
        "bv_legacy_1",
        text,
        normalization_version=None,
    )
    legacy_parquet = legacy_dir / "tables" / "body_variants.parquet"
    legacy_parquet.parent.mkdir(parents=True, exist_ok=True)
    legacy_schema = pa.schema([f for f in _body_variants_v11_schema() if f.name != "normalization_version"])
    pq.write_table(pa.Table.from_pylist([legacy_row], schema=legacy_schema), legacy_parquet)

    loaded_legacy = pq.read_table(legacy_parquet).to_pylist()[0]
    assert "normalization_version" not in loaded_legacy
    loaded_legacy_text = (legacy_dir / loaded_legacy["body_blob_relative_path"]).read_bytes().decode("utf-8")
    with pytest.raises(TemporalContractError, match="body_variants.normalization_version"):
        certify_body_variant_span(loaded_legacy, loaded_legacy_text, 0, 6)

    null_norm_dir = tmp_path / "run_null_norm"
    null_row = _write_body_variant_fixture(
        null_norm_dir,
        "bv_null_norm_1",
        text,
        normalization_version=None,
    )
    null_row["normalization_version"] = None
    nullable_schema = pa.schema(
        [
            pa.field(f.name, f.type, nullable=True if f.name == "normalization_version" else False)
            for f in _body_variants_v11_schema()
        ]
    )
    null_parquet = null_norm_dir / "tables" / "body_variants.parquet"
    null_parquet.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist([null_row], schema=nullable_schema), null_parquet)

    loaded_null = pq.read_table(null_parquet).to_pylist()[0]
    loaded_null_text = (null_norm_dir / loaded_null["body_blob_relative_path"]).read_bytes().decode("utf-8")
    with pytest.raises(TemporalContractError, match="body_variants.normalization_version"):
        certify_body_variant_span(loaded_null, loaded_null_text, 0, 6)


def test_body_variants_unicode_offset_parquet_roundtrip(tmp_path: Path):
    run_dir = tmp_path / "run_unicode"
    nfd_text = "Cafe\u0301 hired Zo\u00eb."
    nfc_text = normalize_clean_text(nfd_text, NFC_NORMALIZATION_VERSION)
    assert len(nfd_text) == 16
    assert len(nfc_text) == 15

    nfd_row = _write_body_variant_fixture(
        run_dir,
        "bv_nfd",
        nfd_text,
        normalization_version=IDENTITY_NORMALIZATION_VERSION,
    )
    nfc_row = _write_body_variant_fixture(
        run_dir,
        "bv_nfc",
        nfc_text,
        normalization_version=NFC_NORMALIZATION_VERSION,
    )
    parquet_path = run_dir / "tables" / "body_variants.parquet"
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist([nfd_row, nfc_row], schema=_body_variants_v11_schema()), parquet_path)

    rows_by_id = {row["body_variant_id"]: row for row in pq.read_table(parquet_path).to_pylist()}
    loaded_nfd_text = (run_dir / rows_by_id["bv_nfd"]["body_blob_relative_path"]).read_bytes().decode("utf-8")
    loaded_nfc_text = (run_dir / rows_by_id["bv_nfc"]["body_blob_relative_path"]).read_bytes().decode("utf-8")

    span_nfd = certify_body_variant_span(rows_by_id["bv_nfd"], loaded_nfd_text, 12, 15)
    span_nfc = certify_body_variant_span(rows_by_id["bv_nfc"], loaded_nfc_text, 11, 14)
    assert loaded_nfd_text[span_nfd.start : span_nfd.end] == "Zo\u00eb"
    assert loaded_nfc_text[span_nfc.start : span_nfc.end] == "Zo\u00eb"
    assert span_nfd.start != span_nfc.start
    assert span_nfd.clean_text_sha256 != span_nfc.clean_text_sha256

    mismatched_row = {**rows_by_id["bv_nfd"], "normalization_version": NFC_NORMALIZATION_VERSION}
    with pytest.raises(TemporalContractError, match="does not match its declared normalization version"):
        certify_body_variant_span(mismatched_row, loaded_nfd_text, 12, 15)


def test_extract_body_statuses_and_nullable_fields(tmp_path: Path):
    pdf_path = tmp_path / "doc.bin"
    pdf_path.write_bytes(b"%PDF-1.4")
    non_text = extract_body(pdf_path, "application/pdf")
    assert non_text["extraction_status"] == "NOT_APPLICABLE_NON_TEXT"
    assert non_text["body_text"] is None
    assert non_text["decoder"] is None
    assert non_text["selector"] is None

    no_node_path = tmp_path / "no_node.html"
    no_node_path.write_text("<div>standalone</div>", encoding="utf-8")
    no_node = extract_body(no_node_path, "text/html")
    assert no_node["extraction_status"] == "PARSER_NO_BODY_NODE"
    assert no_node["body_text"] is None
    assert no_node["decoder"] == "utf-8"
    assert no_node["selector"] is None

    empty_path = tmp_path / "empty.html"
    empty_path.write_text("<html><body><article>   </article></body></html>", encoding="utf-8")
    empty = extract_body(empty_path, "text/html")
    assert empty["extraction_status"] == "EMPTY_BODY"
    assert empty["body_text"] is None
    assert empty["decoder"] == "utf-8"
    assert empty["selector"] == "article"

    ok_path = tmp_path / "ok.html"
    ok_path.write_text("<html><body><article>Cafe\u0301 test</article></body></html>", encoding="utf-8")
    ok = extract_body(ok_path, "text/html")
    assert ok["extraction_status"] == "EXTRACTED"
    assert ok["body_text"] == "Cafe\u0301 test"
    assert ok["decoder"] == "utf-8"
    assert ok["selector"] == "article"


def test_legacy_extract_body_preserves_v1_for_historical_callers_while_v2_dispatches_by_source(tmp_path: Path):
    assert LEGACY_PARSER_VERSION == "html_body_extract_v1"
    assert PARSER_VERSION == "html_body_extract_v2"

    tt_html = tmp_path / "tt.html"
    tt_html.write_text(
        """<html><body>
        <div class="box-category-middle"><article class="box-category-item">Teaser bài liên quan</article></div>
        <h1 class="detail-title">Bài viết chính thức</h1>
        <p class="detail-sapo">Sapo chính thức.</p>
        <div data-role="content"><p>Nội dung thân bài thật.</p></div>
        </body></html>""",
        encoding="utf-8",
    )
    # Legacy 2-arg extract_body preserves exact v1 behavior for historical scripts (s410_dev04*).
    legacy = extract_body(tt_html, "text/html")
    assert legacy["selector"] == "article"
    assert legacy["body_text"] == "Teaser bài liên quan"

    # New source-aware extractor recovers authentic article and preserves v2 metadata.
    v2_tt = extract_body_for_source(tt_html, "text/html", source_id="tuoitre_congnghe")
    assert v2_tt["extraction_status"] == "EXTRACTED"
    assert "Bài viết chính thức" in (v2_tt["body_text"] or "")
    assert "Nội dung thân bài thật." in (v2_tt["body_text"] or "")
    assert "Teaser bài liên quan" not in (v2_tt["body_text"] or "")

    # Same HTML bytes dispatched under another registered source yields source-specific output (cache-key separation).
    v2_vne_on_same = extract_body_for_source(tt_html, "text/html", source_id="vnexpress_sohoa")
    assert v2_vne_on_same["body_text"] != v2_tt["body_text"]
    assert "VNEXPRESS_GENERIC_FALLBACK" in v2_vne_on_same["quality_flags"]


def test_stage_4_4_three_tables_pass_official_schema_audit():
    repo_root = Path(__file__).resolve().parents[2]
    audit = audit_machine_contract(
        repo_root, ["source_registry", "raw_source_versions", "body_variants"]
    )
    assert audit["status"] == "PASS"
    assert audit["physical_contract_status"] == "PASS"
    assert [entry["table"] for entry in audit["tables"]] == [
        "source_registry",
        "raw_source_versions",
        "body_variants",
    ]
    assert all(entry["physical_contract"]["status"] == "PASS" for entry in audit["tables"])


def test_schema_hash_distinguishes_old_and_new_contract_under_same_schema_version(tmp_path: Path):
    repo_root = Path(__file__).resolve().parents[2]
    current_text = (repo_root / "config/schema.yaml").read_text(encoding="utf-8")
    current_doc = yaml.safe_load(current_text)

    old_doc = yaml.safe_load(current_text)
    for table_name in ("source_registry", "raw_source_versions"):
        for key in ("columns", "primary_key", "foreign_keys"):
            old_doc[table_name].pop(key, None)

    target = tmp_path / "config/schema.yaml"
    target.parent.mkdir(parents=True)
    target.write_text(yaml.safe_dump(old_doc, sort_keys=False), encoding="utf-8")

    init_run(tmp_path, "run_old_schema", mode="inventory")
    old_manifest = load_run_manifest(tmp_path, "run_old_schema")
    assert old_manifest["machine_schema"]["schema_version"] == "1.0.0"

    target.write_text(yaml.safe_dump(current_doc, sort_keys=False), encoding="utf-8")
    init_run(tmp_path, "run_new_schema", mode="inventory")
    new_manifest = load_run_manifest(tmp_path, "run_new_schema")

    assert new_manifest["machine_schema"]["schema_version"] == "1.0.0"
    assert old_manifest["machine_schema"]["physical_sha256"] != new_manifest["machine_schema"]["physical_sha256"]

    with pytest.raises(ArtifactConflict, match="Configuration differs"):
        load_run_manifest(tmp_path, "run_old_schema")


def test_q5_parquet_roundtrip_and_inferred_guard_on_extracted_claims_and_fact_versions(tmp_path: Path):
    assert TABLE_SCHEMAS["extracted_claims"].field("valid_from_extracted").nullable is True
    assert TABLE_SCHEMAS["fact_versions"].field("valid_from").nullable is True

    base_claim = make_row(
        "extracted_claims",
        claim_id="claim_null_vf",
        body_variant_id="bv_1",
        source_id="trusted_registry_1",
        subject_mention="Person A",
        relation_name="is_CEO_of",
        object_mention="Org B",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="a" * 64,
        valid_from_extracted=None,
        valid_from_inferred=False,
        ontology_version="2.0",
    )
    claim_parquet = tmp_path / "extracted_claims.parquet"
    pq.write_table(table_from_rows("extracted_claims", [base_claim]), claim_parquet)
    loaded_claim = pq.read_table(claim_parquet).to_pylist()[0]
    assert loaded_claim["valid_from_extracted"] is None
    assert loaded_claim["valid_from_inferred"] is False

    base_fact = make_row(
        "fact_versions",
        fact_version_id="fv_null_vf",
        supporting_claim_ids=["claim_null_vf"],
        logical_fact_id="lf_1",
        subject_id="ent_a",
        relation_id="is_CEO_of",
        object_id="ent_b",
        valid_from=None,
        evidence_observed_at="2025-08-15T00:00:00+00:00",
        ingested_at_real="2025-08-16T00:00:00+00:00",
        revision_type="creation",
        source_id="trusted_registry_1",
        source_url="https://example.test/1",
        evidence_span_start=0,
        evidence_span_end=10,
        evidence_text_hash="a" * 64,
        valid_from_inferred=False,
    )
    fact_parquet = tmp_path / "fact_versions.parquet"
    pq.write_table(table_from_rows("fact_versions", [base_fact]), fact_parquet)
    loaded_fact = pq.read_table(fact_parquet).to_pylist()[0]
    assert loaded_fact["valid_from"] is None
    assert loaded_fact["valid_from_inferred"] is False

    with pytest.raises(ContractError, match="valid_from_inferred"):
        table_from_rows("extracted_claims", [{**base_claim, "valid_from_extracted": None, "valid_from_inferred": True}])
    with pytest.raises(ContractError, match="valid_from_inferred"):
        table_from_rows("extracted_claims", [{**base_claim, "valid_from_extracted": "  ", "valid_from_inferred": True}])
    with pytest.raises(ContractError, match="valid_from_inferred"):
        table_from_rows("fact_versions", [{**base_fact, "valid_from": None, "valid_from_inferred": True}])
    with pytest.raises(ContractError, match="valid_from_inferred"):
        table_from_rows("fact_versions", [{**base_fact, "valid_from": "", "valid_from_inferred": True}])

    valid_fact = {**base_fact, "valid_from": "2025-05-01T00:00:00+07:00", "valid_from_inferred": True}
    valid_fact_parquet = tmp_path / "fact_versions_valid.parquet"
    pq.write_table(table_from_rows("fact_versions", [valid_fact]), valid_fact_parquet)
    loaded_valid_fact = pq.read_table(valid_fact_parquet).to_pylist()[0]
    assert loaded_valid_fact["valid_from"] == "2025-05-01T00:00:00+07:00"
    assert loaded_valid_fact["valid_from_inferred"] is True


def test_q5_candidate_v3_and_runner_sync_preserves_immutable_v2():
    from kg_pipeline.acceptance_runner import readiness
    from kg_pipeline.hashing import sha256_file

    repo_root = Path(__file__).resolve().parents[2]
    v2_dir = repo_root / "docs/audit/m1_acceptance_design_v2"
    v2_manifest = yaml.safe_load((v2_dir / "manifest.json").read_text(encoding="utf-8"))
    assert v2_manifest["package_version"] == "m1-acceptance-design-v2"
    for name, expected in v2_manifest["files_sha256"].items():
        assert sha256_file(v2_dir / name) == expected
    v2_schema = yaml.safe_load((v2_dir / "schema_1_1_candidate.yaml").read_text(encoding="utf-8"))
    assert v2_schema["claims"]["columns"]["valid_from"]["nullable"] is False
    assert v2_schema["fact_versions"]["columns"]["valid_from"]["nullable"] is False

    v3_dir = repo_root / "docs/audit/m1_acceptance_design_v3"
    assert (v3_dir / "manifest.json").is_file()
    v3_manifest = yaml.safe_load((v3_dir / "manifest.json").read_text(encoding="utf-8"))
    assert v3_manifest["package_version"] == "m1-acceptance-design-v3"
    assert v3_manifest["runtime_apply_allowed"] is False
    assert v3_manifest["supersedes_package_manifest_sha256"] == sha256_file(v2_dir / "manifest.json")
    for name, expected in v3_manifest["files_sha256"].items():
        assert sha256_file(v3_dir / name) == expected

    v3_schema = yaml.safe_load((v3_dir / "schema_1_1_candidate.yaml").read_text(encoding="utf-8"))
    assert v3_schema["claims"]["columns"]["valid_from"] == {"arrow_type": "string", "nullable": True}
    assert v3_schema["claims"]["columns"]["valid_from_inferred"] == {"arrow_type": "bool", "nullable": False}
    for col in ("event_stage", "org_role", "role_qualifier", "tenure_cycle_id", "release_edition_key", "announced_at_extracted"):
        assert v3_schema["claims"]["columns"][col] == {"arrow_type": "string", "nullable": True}
    assert "assertion_status" not in v3_schema["claims"]["columns"]

    assert v3_schema["fact_versions"]["columns"]["valid_from"] == {"arrow_type": "string", "nullable": True}
    assert v3_schema["fact_versions"]["columns"]["valid_from_inferred"] == {"arrow_type": "bool", "nullable": False}
    for col in ("event_stage", "org_role", "role_qualifier", "tenure_cycle_id", "release_edition_key", "announced_at"):
        assert v3_schema["fact_versions"]["columns"][col] == {"arrow_type": "string", "nullable": True}
    assert v3_schema["fact_versions"]["domains"]["announced_at"] == "utc_timestamp"
    assert "assertion_status" not in v3_schema["fact_versions"]["columns"]

    report = readiness(repo_root)
    assert report["status"] == "BLOCKED"
    assert report["candidate_package_version"] == "m1-acceptance-design-v3"
    assert report["candidate_table_count"] == 25
    assert all(c["status"] == "PASS" for c in report["candidate_hash_checks"])


RUN_LOG = "data/stage_4_4_runs/fixture/raw_acquisition_log.jsonl"


def _retrieval(**overrides):
    """A live-crawl retrieval: no archive copy, so archive_datetime is None."""
    values = {
        "retrieval_id": "retrieval_live", "raw_blob_sha256": "a" * 64, "source_id": "vnexpress_sohoa",
        "requested_url": "https://vnexpress.net/live.html", "final_url": "https://vnexpress.net/live.html",
        "retrieved_at_real": "2026-09-07T06:00:00+00:00", "archive_datetime": None,
        "recorded_event_at": "2026-09-07T06:00:00+00:00", "recorded_event_time_field": "retrieved_at_real",
        "provenance_status": "VERIFIED_ACQUISITION_EVIDENCE", "strict_source_input_eligible": True,
        "evidence_path": RUN_LOG, "evidence_locator": "line:7",
        "evidence_file_sha256": "b" * 64, "evidence_record_sha256": "c" * 64,
    }
    values.update(overrides)
    return make_row("retrievals", **values)


def _source_version(retrieval, **overrides):
    values = {
        "source_version_id": f"sv_{retrieval['retrieval_id']}", "raw_blob_sha256": retrieval["raw_blob_sha256"],
        "retrieval_id": retrieval["retrieval_id"], "source_id": retrieval["source_id"],
        "canonical_or_final_url": retrieval["final_url"], "retrieved_at_real": retrieval["retrieved_at_real"],
        "archive_datetime": retrieval["archive_datetime"], "source_version_status": retrieval["provenance_status"],
        "strict_source_input_eligible": retrieval["strict_source_input_eligible"],
        "evidence_path": retrieval["evidence_path"], "evidence_locator": retrieval["evidence_locator"],
    }
    values.update(overrides)
    return make_row("source_versions", **values)


def test_live_crawl_without_archive_datetime_is_valid_and_persists(tmp_path: Path):
    row = _retrieval()
    assert row["archive_datetime"] is None
    assert table_from_rows("retrievals", [row]).to_pylist() == [row]
    path = tmp_path / "retrievals.parquet"
    write_parquet_immutable(path, "retrievals", [row])
    assert verify_parquet_artifact(path, "retrievals")["row_count"] == 1


def test_two_acquisitions_of_one_blob_stay_two_rows(tmp_path: Path):
    first = _retrieval(retrieval_id="retrieval_line7", evidence_locator="line:7")
    second = _retrieval(
        retrieval_id="retrieval_line200", evidence_locator="line:200",
        retrieved_at_real="2026-09-07T06:05:00+00:00", recorded_event_at="2026-09-07T06:05:00+00:00",
    )
    assert first["raw_blob_sha256"] == second["raw_blob_sha256"]
    assert len(table_from_rows("retrievals", [first, second]).to_pylist()) == 2
    versions = table_from_rows("source_versions", [_source_version(first), _source_version(second)])
    assert len(versions.to_pylist()) == 2
    path = tmp_path / "retrievals.parquet"
    write_parquet_immutable(path, "retrievals", [first, second])
    assert verify_parquet_artifact(path, "retrievals")["row_count"] == 2


def test_repeated_retrieval_id_is_refused():
    row = _retrieval()
    with pytest.raises(ContractError, match="duplicate primary key"):
        table_from_rows("retrievals", [row, dict(row)])


@pytest.mark.parametrize("value", [None, ""])
def test_retrieval_without_raw_blob_sha256_is_refused(value):
    row = _retrieval(raw_blob_sha256=value)
    with pytest.raises(ContractError, match="raw_blob_sha256"):
        table_from_rows("retrievals", [row])


def test_retrieval_strict_flag_must_be_boolean():
    row = _retrieval(strict_source_input_eligible=None)
    with pytest.raises(ContractError, match="strict_source_input_eligible must be boolean"):
        table_from_rows("retrievals", [row])


@pytest.mark.parametrize("field", ["raw_blob_sha256", "retrieval_id"])
def test_source_version_without_required_field_is_refused(field: str):
    version = _source_version(_retrieval(), **{field: None})
    with pytest.raises(ContractError, match=field):
        table_from_rows("source_versions", [version])


def test_source_version_strict_flag_must_be_boolean():
    version = _source_version(_retrieval(), strict_source_input_eligible=None)
    with pytest.raises(ContractError, match="strict_source_input_eligible must be boolean"):
        table_from_rows("source_versions", [version])


def test_retrieval_and_source_version_literal_declaration_passes_then_nullability_drift_blocks(tmp_path: Path):
    retrieval_names = [
        "retrieval_id", "raw_blob_sha256", "source_id", "requested_url", "final_url", "retrieved_at_real",
        "archive_datetime", "recorded_event_at", "recorded_event_time_field", "provenance_status",
        "strict_source_input_eligible", "evidence_path", "evidence_locator", "evidence_file_sha256",
        "evidence_record_sha256",
    ]
    version_names = [
        "source_version_id", "raw_blob_sha256", "retrieval_id", "source_id", "canonical_or_final_url",
        "retrieved_at_real", "archive_datetime", "source_version_status", "strict_source_input_eligible",
        "evidence_path", "evidence_locator",
    ]

    def columns(names):
        return {
            name: {"arrow_type": "bool" if name.startswith("strict_") else "string", "nullable": True}
            for name in names
        }

    document = {
        "schema_version": "fixture-typed-m1-schema-01",
        "retrievals": {
            "fields": retrieval_names,
            "columns": columns(retrieval_names),
            "primary_key": ["retrieval_id"],
            "foreign_keys": {"raw_blob_sha256": ["raw_inventory", "raw_blob_sha256"]},
        },
        "source_versions": {
            "fields": version_names,
            "columns": columns(version_names),
            "primary_key": ["source_version_id"],
            "foreign_keys": {
                "raw_blob_sha256": ["raw_inventory", "raw_blob_sha256"],
                "retrieval_id": ["retrievals", "retrieval_id"],
            },
        },
    }
    path = tmp_path / "config/schema.yaml"
    path.parent.mkdir()
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    assert audit_machine_contract(tmp_path, ["retrievals", "source_versions"])["status"] == "PASS"

    document["retrievals"]["columns"]["retrieval_id"]["nullable"] = False
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    blocked = audit_machine_contract(tmp_path, ["retrievals", "source_versions"])
    assert blocked["status"] == "BLOCKED"
    assert "NULLABILITY_MISMATCH:retrieval_id" in blocked["tables"][0]["physical_contract"]["issues"]


def test_repo_stage_4_5_schema_audit_passes_for_four_contract_tables():
    repo_root = Path(__file__).resolve().parents[2]
    audit = audit_machine_contract(
        repo_root,
        ["document_memberships", "document_clusters", "near_duplicate_candidates", "lineage_edges"],
    )
    assert audit["status"] == "PASS"
    assert audit["physical_contract_status"] == "PASS"
    by_table = {entry["table"]: entry for entry in audit["tables"]}
    for table_name in ("document_memberships", "document_clusters", "near_duplicate_candidates", "lineage_edges"):
        assert by_table[table_name]["status"] == "PASS"
        assert by_table[table_name]["physical_contract"]["status"] == "PASS"


def test_document_memberships_contract_checks_pk_fks_strictness_and_multi_retrieval_provenance():
    import json

    blob_hash = "d" * 64
    raw_ok = make_row(
        "raw_inventory",
        inventory_row_id="inv_ok",
        raw_candidate_id="raw_ok",
        raw_kind="RAW_BLOB",
        relative_path=f"data/raw/stage_4_4/blobs/sha256/{blob_hash[:2]}/{blob_hash}.bin",
        raw_blob_sha256=blob_hash,
        filename_sha256=blob_hash,
        filename_hash_status="MATCH",
        bytes=120,
        content_type_detected="text/html",
        content_type_basis="test",
        read_status="OK",
        read_error=None,
        hash_computed_now=True,
        historical_hash_evidence_status="VERIFIED_AGAINST_ACQUISITION_EVIDENCE",
        historical_hash_evidence_count=2,
        source_provenance_status="VERIFIED_ACQUISITION_EVIDENCE",
        strict_input_eligible=True,
        unknown_reason=None,
    )
    ret_1 = _retrieval(
        retrieval_id="ret_shared_1",
        raw_blob_sha256=blob_hash,
        evidence_locator="line:1",
    )
    ret_2 = _retrieval(
        retrieval_id="ret_shared_2",
        raw_blob_sha256=blob_hash,
        evidence_locator="line:2",
        retrieved_at_real="2026-09-07T06:05:00+00:00",
        recorded_event_at="2026-09-07T06:05:00+00:00",
    )
    bv_row = make_row(
        "body_variants",
        body_variant_id="bv_shared",
        body_text_sha256="e" * 64,
        body_blob_relative_path="body_blobs/e.txt",
        parser_version="html_body_extract_v1",
        parser_fingerprint_sha256="f" * 64,
        decoder="html",
        selector="article",
        text_char_count=120,
        extraction_status="EXTRACTED",
        quality_flags_json="[]",
        normalization_version=IDENTITY_NORMALIZATION_VERSION,
    )
    cluster_row = make_row(
        "document_clusters",
        cluster_id="cluster_shared",
        cluster_type="EXACT_BODY",
        body_variant_id="bv_shared",
        canonical_document_id="mem_shared",
        canonical_selection_rule="MIN_LEX_MEMBERSHIP_ID_V1",
        member_count=1,
        member_ids_json=json.dumps(["mem_shared"]),
        dedup_method="NORMALIZED_BODY_SHA256_V1",
        dedup_score=None,
        algorithm_version="exact_body_sha256_v1",
        policy_status="IMPLEMENTED_EXACT_ONLY",
    )
    mem_row = make_row(
        "document_memberships",
        membership_id="mem_shared",
        raw_blob_sha256=blob_hash,
        raw_candidate_id="raw_ok",
        body_variant_id="bv_shared",
        exact_cluster_id="cluster_shared",
        retrieval_ids_json=json.dumps(["ret_shared_1", "ret_shared_2"]),
        source_provenance_status="VERIFIED_ACQUISITION_EVIDENCE",
        strict_input_eligible=True,
        membership_status="BODY_EXTRACTED",
        reason="No content scope/filter decision was made in Ticket A.",
    )
    valid_tables = {
        "raw_inventory": [raw_ok],
        "retrievals": [ret_1, ret_2],
        "body_variants": [bv_row],
        "document_clusters": [cluster_row],
        "document_memberships": [mem_row],
    }

    # Valid multi-retrieval strict membership passes row, FK, and cross-table provenance checks.
    assert len(table_from_rows("document_memberships", [mem_row]).to_pylist()) == 1
    assert validate_foreign_keys(valid_tables) == []
    assert validate_document_membership_provenance(valid_tables) == []

    # Primary key uniqueness enforced.
    with pytest.raises(ContractError, match="duplicate primary key"):
        table_from_rows("document_memberships", [mem_row, dict(mem_row)])

    # Strict membership cannot carry ineligible provenance status.
    with pytest.raises(ContractError, match="source_provenance_status"):
        table_from_rows(
            "document_memberships",
            [{**mem_row, "source_provenance_status": "PARTIAL_ACQUISITION_EVIDENCE"}],
        )

    # Non-empty unique JSON list required for strict memberships; unresolved non-strict allows [].
    for bad_rids in ("[]", "not-json", json.dumps(["ret_shared_1", "ret_shared_1"])):
        with pytest.raises(ContractError, match="retrieval_ids_json"):
            table_from_rows("document_memberships", [{**mem_row, "retrieval_ids_json": bad_rids}])

    non_strict_unresolved = {
        **mem_row,
        "membership_id": "mem_unresolved",
        "strict_input_eligible": False,
        "source_provenance_status": "UNRESOLVED_NO_ACQUISITION_EVIDENCE",
        "retrieval_ids_json": "[]",
    }
    assert len(table_from_rows("document_memberships", [non_strict_unresolved]).to_pylist()) == 1

    # BODY_EXTRACTED requires non-null body_variant_id and exact_cluster_id.
    with pytest.raises(ContractError, match="body_variant_id"):
        table_from_rows("document_memberships", [{**mem_row, "body_variant_id": None, "exact_cluster_id": None}])

    # FK check catches orphan retrieval ID inside retrieval_ids_json.
    orphan_rids_tables = {
        **valid_tables,
        "document_memberships": [{**mem_row, "retrieval_ids_json": json.dumps(["ret_shared_1", "ret_missing"])}],
    }
    assert any("retrieval_ids_json" in err and "ret_missing" in err for err in validate_foreign_keys(orphan_rids_tables))

    # Cross-table provenance catches dropped multi-retrieval provenance and non-strict raw input.
    dropped_ret_tables = {
        **valid_tables,
        "document_memberships": [{**mem_row, "retrieval_ids_json": json.dumps(["ret_shared_1"])}],
    }
    assert any("MISSING_BLOB_RETRIEVAL_PROVENANCE" in err for err in validate_document_membership_provenance(dropped_ret_tables))

    adverse_raw_tables = {
        **valid_tables,
        "raw_inventory": [{**raw_ok, "strict_input_eligible": False, "source_provenance_status": "PARTIAL_ACQUISITION_EVIDENCE"}],
    }
    assert any("RAW_INPUT_NOT_STRICT" in err for err in validate_document_membership_provenance(adverse_raw_tables))

    # M1-DOC-REVIEW-01: swapping raw_candidate_id to a strict candidate from a DIFFERENT blob must be rejected.
    other_blob_hash = "9" * 64
    raw_other_strict = {
        **raw_ok,
        "inventory_row_id": "inv_other",
        "raw_candidate_id": "raw_other_strict",
        "relative_path": f"data/raw/stage_4_4/blobs/sha256/{other_blob_hash[:2]}/{other_blob_hash}.bin",
        "raw_blob_sha256": other_blob_hash,
        "filename_sha256": other_blob_hash,
    }
    candidate_mismatch_tables = {
        **valid_tables,
        "raw_inventory": [raw_ok, raw_other_strict],
        "document_memberships": [{**mem_row, "raw_candidate_id": "raw_other_strict"}],
    }
    assert any("CANDIDATE_BLOB_MISMATCH" in err for err in validate_document_membership_provenance(candidate_mismatch_tables))


def test_stage_4_5_contracts_separate_exact_near_dup_canonical_and_lineage_with_historical_compat():
    # 1. Historical document_clusters & near_duplicate_candidates remain readable under allow_historical=True.
    legacy_cluster = {
        "schema_version": CONTRACT_VERSION,
        "cluster_id": "cluster_hist_1",
        "cluster_type": "EXACT_BODY",
        "body_variant_id": "bv_hist_1",
        "member_count": 1,
        "member_ids_json": '["mem_hist_1"]',
        "dedup_method": "NORMALIZED_BODY_SHA256_V1",
        "policy_status": "IMPLEMENTED_EXACT_ONLY",
    }
    validate_document_cluster_rows([legacy_cluster], allow_historical=True)
    with pytest.raises(ContractError, match="canonical_document_id|algorithm_version"):
        validate_document_cluster_rows([legacy_cluster], allow_historical=False)

    legacy_near_dup = {
        "schema_version": CONTRACT_VERSION,
        "candidate_id": "nearcand_hist_1",
        "left_body_variant_id": None,
        "right_body_variant_id": None,
        "candidate_generation_status": "NOT_RUN_BY_FROZEN_STAGE_A_POLICY",
        "reason": "Legacy exact-only marker",
        "policy_status": "VERSIONED_EXACT_ONLY_STAGE_A",
    }
    validate_near_duplicate_candidate_rows([legacy_near_dup], allow_historical=True)

    # 2. Canonical member must belong to member_ids_json on new clusters.
    bad_canon = make_row(
        "document_clusters",
        cluster_id="cluster_new_1",
        cluster_type="EXACT_BODY",
        body_variant_id="bv_1",
        canonical_document_id="mem_other",
        canonical_selection_rule="MIN_LEX_MEMBERSHIP_ID_V1",
        member_count=1,
        member_ids_json='["mem_1"]',
        dedup_method="NORMALIZED_BODY_SHA256_V1",
        dedup_score=None,
        algorithm_version="exact_body_sha256_v1",
        policy_status="IMPLEMENTED_EXACT_ONLY",
    )
    with pytest.raises(ContractError, match="canonical_document_id"):
        validate_document_cluster_rows([bad_canon])

    # 3. Near-duplicate score is candidate evidence only; cannot auto-merge without locked policy + basis_ref.
    cand_unmerged = make_row(
        "near_duplicate_candidates",
        candidate_id="cand_score_only",
        left_body_variant_id="bv_a",
        right_body_variant_id="bv_b",
        similarity_method="MINHASH_V1",
        similarity_score=0.96,
        algorithm_version="minhash_candidate_v1",
        candidate_generation_status="CANDIDATE_SCORED_NOT_MERGED",
        merge_decision="NO_AUTO_MERGE",
        basis_ref=None,
        reason="Candidate similarity scored only; no cluster auto-merge without locked Stage 4.5 policy.",
        policy_status="VERSIONED_EXACT_ONLY_STAGE_A",
    )
    validate_near_duplicate_candidate_rows([cand_unmerged])

    cand_illegal_merge = {
        **cand_unmerged,
        "candidate_id": "cand_illegal_merge",
        "merge_decision": "MERGED",
    }
    with pytest.raises(ContractError, match="STAGE_4_5_LOCKED_POLICY|basis_ref"):
        validate_near_duplicate_candidate_rows([cand_illegal_merge])

    # 4. Lineage edges require basis_ref for attested claims; missing basis stays UNKNOWN with null lineage flags.
    unknown_edge = make_row(
        "lineage_edges",
        lineage_edge_id="lin_unk_1",
        from_source_version_id="sv_1",
        to_source_version_id="sv_2",
        source_lineage_group_id=None,
        upstream_origin_id=None,
        relation_type="UNRESOLVED_UNKNOWN",
        is_syndicated_copy=None,
        evidence_status="UNKNOWN",
        basis_ref=None,
        rule_version="lineage_evidence_v1",
        reason="No copy/syndication basis_ref available.",
        evidence_path=None,
    )
    validate_lineage_edge_rows([unknown_edge])

    unattested_synd = {
        **unknown_edge,
        "lineage_edge_id": "lin_bad_synd",
        "relation_type": "SYNDICATED_COPY",
        "is_syndicated_copy": True,
        "evidence_status": "ATTESTED",
        "source_lineage_group_id": "lg_1",
        "basis_ref": None,
    }
    with pytest.raises(ContractError, match="basis_ref"):
        validate_lineage_edge_rows([unattested_synd])

    attested_edge = {
        **unattested_synd,
        "lineage_edge_id": "lin_ok_synd",
        "basis_ref": "byline_reprint_notice:sv_1:line_12",
    }
    validate_lineage_edge_rows([attested_edge])
