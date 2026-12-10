"""Versioned, narrow contracts for Ticket A's evidence inventory."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
import json
import math
import re
from pathlib import PurePosixPath
from typing import Any

import pyarrow as pa

from .evidence import IDENTITY_NORMALIZATION_VERSION, NFC_NORMALIZATION_VERSION
from temporal.evidence_time import BASIS_UNVERIFIED, parse_aware
from temporal.schema import ASSERTION_STATUSES, derive_assertion_status

CONTRACT_VERSION = "ticket_a_v1"

S = pa.string()
INT64 = pa.int64()
B = pa.bool_()
F64 = pa.float64()


def _schema(*fields: tuple[str, pa.DataType]) -> pa.Schema:
    return pa.schema([pa.field("schema_version", S, nullable=False), *[pa.field(name, kind) for name, kind in fields]])


TABLE_SCHEMAS: dict[str, pa.Schema] = {
    "filter_decisions": _schema(
        ("membership_id", S),
        ("document_cluster_id", S),
        ("body_variant_id", S),
        ("raw_blob_sha256", S),
        ("body_text_sha256", S),
        ("source_ids_json", S),
        ("publication_datetime_utc", S),
        ("publication_day", S),
        ("review_status", S),
        ("filter_decision", S),
        ("reason_code", S),
        ("filter_version", S),
        ("policy_sha256", S),
        ("ontology_sha256", S),
        ("basis_json", S),
    ),
    "corpus_filtered": _schema(
        ("document_cluster_id", S),
        ("body_variant_id", S),
        ("eligible_membership_ids_json", S),
        ("filter_decision", S),
        ("reason_code", S),
        ("filter_version", S),
        ("policy_sha256", S),
        ("ontology_sha256", S),
    ),
    "source_registry": pa.schema([
        pa.field("schema_version", S, nullable=False),
        pa.field("source_id", S, nullable=False),
        pa.field("name", S, nullable=False),
        pa.field("domain", S, nullable=False),
        pa.field("source_type", S, nullable=False),
        pa.field("rss", S, nullable=True),
        pa.field("enabled", B, nullable=False),
        pa.field("trust_notes", S, nullable=True),
        pa.field("archive_availability", S, nullable=True),
        pa.field("robots_legal_notes", S, nullable=True),
    ]),
    "raw_inventory": _schema(
        ("inventory_row_id", S),
        ("raw_candidate_id", S),
        ("raw_kind", S),
        ("relative_path", S),
        ("raw_blob_sha256", S),
        ("filename_sha256", S),
        ("filename_hash_status", S),
        ("bytes", INT64),
        ("content_type_detected", S),
        ("content_type_basis", S),
        ("read_status", S),
        ("read_error", S),
        ("hash_computed_now", B),
        ("historical_hash_evidence_status", S),
        ("historical_hash_evidence_count", INT64),
        ("source_provenance_status", S),
        ("strict_input_eligible", B),
        ("unknown_reason", S),
    ),
    "raw_hash_audit": _schema(
        ("hash_audit_id", S),
        ("raw_candidate_id", S),
        ("relative_path", S),
        ("bytes", INT64),
        ("computed_sha256", S),
        ("hash_computed_now", B),
        ("filename_sha256", S),
        ("filename_hash_status", S),
        ("historical_hash_evidence_status", S),
        ("historical_hash_evidence_count", INT64),
        ("read_status", S),
        ("read_error", S),
    ),
    "retrievals": _schema(
        ("retrieval_id", S),
        ("raw_blob_sha256", S),
        ("source_id", S),
        ("requested_url", S),
        ("final_url", S),
        ("retrieved_at_real", S),
        ("archive_datetime", S),
        ("recorded_event_at", S),
        ("recorded_event_time_field", S),
        ("provenance_status", S),
        ("strict_source_input_eligible", B),
        ("evidence_path", S),
        ("evidence_locator", S),
        ("evidence_file_sha256", S),
        ("evidence_record_sha256", S),
    ),
    "raw_source_versions": pa.schema([
        pa.field("schema_version", S, nullable=False),
        pa.field("raw_source_id", S, nullable=False),
        pa.field("source_id", S, nullable=False),
        pa.field("url", S, nullable=False),
        pa.field("content_hash_sha256", S, nullable=False),
        pa.field("retrieved_at_real", S, nullable=False),
        pa.field("published_at_declared", S, nullable=True),
        pa.field("updated_at_declared", S, nullable=True),
        pa.field("archive_or_revision_datetime", S, nullable=True),
        pa.field("source_version_relation", S, nullable=False),
        pa.field("raw_blob_path", S, nullable=False),
    ]),
    "source_versions": _schema(
        ("source_version_id", S),
        ("raw_blob_sha256", S),
        ("retrieval_id", S),
        ("source_id", S),
        ("canonical_or_final_url", S),
        ("retrieved_at_real", S),
        ("archive_datetime", S),
        ("source_version_status", S),
        ("strict_source_input_eligible", B),
        ("evidence_path", S),
        ("evidence_locator", S),
    ),
    "provenance_recovery_ledger": _schema(
        ("ledger_id", S),
        ("raw_blob_sha256", S),
        ("field_name", S),
        ("recovered_value", S),
        ("recovery_status", S),
        ("reason", S),
        ("evidence_path", S),
        ("evidence_locator", S),
        ("evidence_file_sha256", S),
    ),
    "body_variants": pa.schema([
        pa.field("schema_version", S, nullable=False),
        pa.field("body_variant_id", S, nullable=False),
        pa.field("body_text_sha256", S, nullable=False),
        pa.field("body_blob_relative_path", S, nullable=False),
        pa.field("parser_version", S, nullable=False),
        pa.field("parser_fingerprint_sha256", S, nullable=False),
        pa.field("decoder", S, nullable=False),
        pa.field("selector", S, nullable=False),
        pa.field("text_char_count", INT64, nullable=False),
        pa.field("extraction_status", S, nullable=False),
        pa.field("quality_flags_json", S, nullable=False),
        pa.field("normalization_version", S, nullable=False),
    ]),
    "document_memberships": _schema(
        ("membership_id", S),
        ("raw_blob_sha256", S),
        ("raw_candidate_id", S),
        ("body_variant_id", S),
        ("exact_cluster_id", S),
        ("retrieval_ids_json", S),
        ("source_provenance_status", S),
        ("strict_input_eligible", B),
        ("membership_status", S),
        ("reason", S),
    ),
    "document_clusters": _schema(
        ("cluster_id", S),
        ("cluster_type", S),
        ("body_variant_id", S),
        ("canonical_document_id", S),
        ("canonical_selection_rule", S),
        ("member_count", INT64),
        ("member_ids_json", S),
        ("dedup_method", S),
        ("dedup_score", F64),
        ("algorithm_version", S),
        ("policy_status", S),
    ),
    "lineage_edges": _schema(
        ("lineage_edge_id", S),
        ("from_source_version_id", S),
        ("to_source_version_id", S),
        ("source_lineage_group_id", S),
        ("upstream_origin_id", S),
        ("relation_type", S),
        ("is_syndicated_copy", B),
        ("evidence_status", S),
        ("basis_ref", S),
        ("rule_version", S),
        ("reason", S),
        ("evidence_path", S),
    ),
    # observed_hash_change_v1: every column is always populated, so all are non-null.
    "source_revision_edges": pa.schema([
        pa.field(name, S, nullable=False)
        for name in (
            "schema_version",
            "revision_edge_id",
            "rule_version",
            "edge_type",
            "source_version_relation",
            "source_id",
            "locator_url",
            "from_raw_source_id",
            "to_raw_source_id",
            "from_content_hash_sha256",
            "to_content_hash_sha256",
            "from_retrieval_id",
            "to_retrieval_id",
            "from_retrieved_at_real",
            "to_retrieved_at_real",
        )
    ]),
    "near_duplicate_candidates": _schema(
        ("candidate_id", S),
        ("left_body_variant_id", S),
        ("right_body_variant_id", S),
        ("similarity_method", S),
        ("similarity_score", F64),
        ("algorithm_version", S),
        ("candidate_generation_status", S),
        ("merge_decision", S),
        ("basis_ref", S),
        ("reason", S),
        ("policy_status", S),
    ),
    "missing_coverage_ledger": _schema(
        ("issue_id", S),
        ("issue_type", S),
        ("raw_candidate_id", S),
        ("raw_blob_sha256", S),
        ("severity", S),
        ("blocks_strict_input", B),
        ("reason", S),
        ("recommended_next_action", S),
    ),
    "coverage_ledger": _schema(
        ("coverage_row_id", S),
        ("upstream_scope", S),
        ("upstream_observation_count", INT64),
        ("upstream_unique_url_count", INT64),
        ("raw_blob_count", INT64),
        ("recovered_retrieval_count", INT64),
        ("strict_retrieval_count", INT64),
        ("comparison_status", S),
        ("reason", S),
    ),
    "extracted_claims": _schema(
        ("claim_id", S),
        ("body_variant_id", S),
        ("source_id", S),
        ("subject_mention", S),
        ("relation_name", S),
        ("object_mention", S),
        ("evidence_span_start", INT64),
        ("evidence_span_end", INT64),
        ("evidence_text_hash", S),
        ("valid_from_extracted", S),
        ("valid_to_extracted", S),
        ("is_negative", B),
        ("is_speculative", B),
        ("assertion_status", S),
        ("event_stage", S),
        ("org_role", S),
        ("role_qualifier", S),
        ("tenure_cycle_id", S),
        ("release_edition_key", S),
        ("announced_at_extracted", S),
        ("valid_from_inferred", B),
        ("ontology_version", S),
    ),
    "claim_provenance": _schema(
        ("provenance_id", S),
        ("claim_id", S),
        ("membership_id", S),
        ("source_version_id", S),
        ("retrieval_id", S),
        ("raw_blob_sha256", S),
        ("publisher_source_id", S),
        ("source_url", S),
    ),
    "fact_versions": _schema(
        ("fact_version_id", S),
        ("supporting_claim_ids", pa.list_(S)),
        ("logical_fact_id", S),
        ("logical_fact_id_rule_version", S),
        ("subject_id", S),
        ("relation_id", S),
        ("object_id", S),
        ("valid_from", S),
        ("valid_to", S),
        ("evidence_observed_at", S),
        ("ingested_at_real", S),
        ("supersedes_version_id", S),
        ("revision_type", S),
        ("source_id", S),
        ("source_url", S),
        ("evidence_span_start", INT64),
        ("evidence_span_end", INT64),
        ("evidence_text_hash", S),
        ("extractor_version", S),
        ("entity_map_version", S),
        ("confidence", F64),
        ("adjudication_status", S),
        ("event_stage", S),
        ("org_role", S),
        ("role_qualifier", S),
        ("tenure_cycle_id", S),
        ("release_edition_key", S),
        ("announced_at", S),
        ("valid_from_inferred", B),
        ("assertion_status", S),
        ("ontology_version", S),
        ("accepted_into_kg_at", S),
        ("event_stage_raw", S),
        ("event_stage_normalized", S),
        ("has_explicit_named_attestation", B),
    ),
    "snapshot_edges": _schema(
        ("edge_id", S),
        ("subject_id", S),
        ("relation_id", S),
        ("object_id", S),
        ("snapshot_id", S),
    ),
    "snapshot_edge_support": _schema(
        ("support_id", S),
        ("provenance_id", S),
        ("edge_id", S),
        ("fact_version_id", S),
        ("claim_id", S),
        ("source_version_id", S),
        ("raw_blob_sha256", S),
    ),
    "snapshot_exclusions": _schema(
        ("exclusion_id", S),
        ("record_id", S),
        ("fact_version_id", S),
        ("reason_code", S),
        ("severity", S),
        ("stage", S),
        ("field", S),
        ("detail", S),
    ),
    "entity_mapping_versions": _schema(
        ("entity_mapping_id", S),
        ("mention", S),
        ("canonical_entity_id", S),
        ("mapping_available_at", S),
        ("entity_map_version", S),
        ("supersedes_mapping_id", S),
        ("mapping_basis", S),
        ("mapping_confidence", F64),
    ),
    "adjudication_decisions": _schema(
        ("decision_id", S),
        ("claim_id", S),
        ("fact_version_id", S),
        ("decision_type", S),
        ("rule_id", S),
        ("decider", S),
        ("evaluated_at_real", S),
        ("reason", S),
    ),
    "entity_mentions": _schema(
        ("mention_id", S),
        ("raw_source_id", S),
        ("raw_form", S),
        ("normalized_mention", S),
        ("span_start", INT64),
        ("span_end", INT64),
    ),
    "claims": _schema(
        ("claim_id", S),
        ("raw_source_id", S),
        ("subject_id", S),
        ("relation_id", S),
        ("object_id", S),
        ("object_value", S),
        ("scope", S),
        ("valid_from", S),
        ("valid_to", S),
        ("evidence_observed_at", S),
        ("evidence_time_basis", S),
        ("evidence_time_confidence", F64),
        ("evidence_span_start", INT64),
        ("evidence_span_end", INT64),
        ("evidence_text_hash", S),
        ("extraction_confidence", F64),
        ("extractor_version", S),
        ("event_stage", S),
        ("org_role", S),
        ("role_qualifier", S),
        ("tenure_cycle_id", S),
        ("release_edition_key", S),
        ("announced_at_extracted", S),
        ("valid_from_inferred", B),
        ("ontology_version", S),
        ("assertion_status", S),
    ),
    "claims_temporal": pa.schema([
        pa.field("schema_version", S, nullable=False),
        pa.field("run_id", S, nullable=False),
        pa.field("claim_id", S, nullable=False),
        pa.field("body_variant_id", S, nullable=False),
        pa.field("provenance_id", S, nullable=True),
        pa.field("source_version_id", S, nullable=True),
        pa.field("retrieval_id", S, nullable=True),
        pa.field("source_url", S, nullable=True),
        pa.field("body_sha256", S, nullable=True),
        pa.field("valid_from", S, nullable=True),
        pa.field("valid_from_inferred", B, nullable=False),
        pa.field("valid_to", S, nullable=True),
        pa.field("assertion_status", S, nullable=False),
        pa.field("evidence_observed_at", S, nullable=True),
        pa.field("evidence_time_basis", S, nullable=False),
        pa.field("evidence_time_confidence", F64, nullable=True),
        pa.field("temporal_eligible", B, nullable=False),
        pa.field("temporal_reason_code", S, nullable=False),
        pa.field("evidence_time_inferred", B, nullable=False),
        pa.field("proof_ref", S, nullable=True),
        pa.field("temporal_rule_version", S, nullable=False),
        pa.field("temporal_policy_sha256", S, nullable=False),
        pa.field("input_claims_sha256", S, nullable=False),
    ]),
    "evidence_time_provenance": pa.schema([
        pa.field("schema_version", S, nullable=False),
        pa.field("run_id", S, nullable=False),
        pa.field("claim_id", S, nullable=False),
        pa.field("winning_provenance_id", S, nullable=True),
        pa.field("source_version_id", S, nullable=True),
        pa.field("retrieval_id", S, nullable=True),
        pa.field("proof_id", S, nullable=True),
        pa.field("proof_path", S, nullable=True),
        pa.field("proof_sha256", S, nullable=True),
        pa.field("observed_at", S, nullable=True),
        pa.field("body_sha256", S, nullable=True),
        pa.field("basis", S, nullable=False),
        pa.field("confidence", F64, nullable=True),
        pa.field("temporal_eligible", B, nullable=False),
        pa.field("reason_code", S, nullable=False),
        pa.field("candidate_provenance_count", INT64, nullable=False),
        pa.field("verified_candidate_count", INT64, nullable=False),
        pa.field("rule_version", S, nullable=False),
        pa.field("policy_sha256", S, nullable=False),
        pa.field("input_claims_sha256", S, nullable=False),
    ]),
}

PRIMARY_KEYS: dict[str, list[str]] = {
    "filter_decisions": ["membership_id"],
    "corpus_filtered": ["document_cluster_id"],
    "source_registry": ["source_id"],
    "raw_inventory": ["inventory_row_id"],
    "raw_hash_audit": ["hash_audit_id"],
    "retrievals": ["retrieval_id"],
    "raw_source_versions": ["raw_source_id"],
    "source_versions": ["source_version_id"],
    "provenance_recovery_ledger": ["ledger_id"],
    "body_variants": ["body_variant_id"],
    "document_memberships": ["membership_id"],
    "document_clusters": ["cluster_id"],
    "lineage_edges": ["lineage_edge_id"],
    "source_revision_edges": ["revision_edge_id"],
    "near_duplicate_candidates": ["candidate_id"],
    "missing_coverage_ledger": ["issue_id"],
    "coverage_ledger": ["coverage_row_id"],
    "extracted_claims": ["claim_id"],
    "claim_provenance": ["provenance_id"],
    "fact_versions": ["fact_version_id"],
    "snapshot_edges": ["edge_id"],
    "snapshot_edge_support": ["support_id"],
    "snapshot_exclusions": ["exclusion_id"],
    "entity_mapping_versions": ["entity_mapping_id"],
    "adjudication_decisions": ["decision_id"],
    "entity_mentions": ["mention_id"],
    "claims": ["claim_id"],
    "claims_temporal": ["claim_id"],
    "evidence_time_provenance": ["claim_id"],
}

FOREIGN_KEYS: dict[str, dict[str, tuple[str, str]]] = {
    "filter_decisions": {"membership_id": ("document_memberships", "membership_id"), "document_cluster_id": ("document_clusters", "cluster_id"), "body_variant_id": ("body_variants", "body_variant_id")},
    "corpus_filtered": {"document_cluster_id": ("document_clusters", "cluster_id"), "body_variant_id": ("body_variants", "body_variant_id")},
    "source_registry": {},
    "raw_hash_audit": {"raw_candidate_id": ("raw_inventory", "raw_candidate_id")},
    "retrievals": {"raw_blob_sha256": ("raw_inventory", "raw_blob_sha256")},
    "raw_source_versions": {"source_id": ("source_registry", "source_id")},
    "source_versions": {
        "raw_blob_sha256": ("raw_inventory", "raw_blob_sha256"),
        "retrieval_id": ("retrievals", "retrieval_id")
    },
    "body_variants": {},
    "document_memberships": {
        "raw_blob_sha256": ("raw_inventory", "raw_blob_sha256"),
        "raw_candidate_id": ("raw_inventory", "raw_candidate_id"),
        "body_variant_id": ("body_variants", "body_variant_id"),
        "exact_cluster_id": ("document_clusters", "cluster_id"),
    },
    "document_clusters": {
        "body_variant_id": ("body_variants", "body_variant_id"),
        "canonical_document_id": ("document_memberships", "membership_id"),
    },
    "lineage_edges": {
        "from_source_version_id": ("source_versions", "source_version_id"),
        "to_source_version_id": ("source_versions", "source_version_id"),
    },
    "source_revision_edges": {
        "from_raw_source_id": ("raw_source_versions", "raw_source_id"),
        "to_raw_source_id": ("raw_source_versions", "raw_source_id"),
        "from_retrieval_id": ("retrievals", "retrieval_id"),
        "to_retrieval_id": ("retrievals", "retrieval_id"),
    },
    "near_duplicate_candidates": {
        "left_body_variant_id": ("body_variants", "body_variant_id"),
        "right_body_variant_id": ("body_variants", "body_variant_id"),
    },
    "missing_coverage_ledger": {},
    "coverage_ledger": {},
    "provenance_recovery_ledger": {"raw_blob_sha256": ("raw_inventory", "raw_blob_sha256")},
    "extracted_claims": {"body_variant_id": ("body_variants", "body_variant_id")},
    "claim_provenance": {
        "claim_id": ("extracted_claims", "claim_id"),
        "membership_id": ("document_memberships", "membership_id"),
        "source_version_id": ("source_versions", "source_version_id"),
        "retrieval_id": ("retrievals", "retrieval_id"),
    },
    "fact_versions": {},
    "snapshot_edges": {},
    "snapshot_edge_support": {
        "provenance_id": ("claim_provenance", "provenance_id"),
        "edge_id": ("snapshot_edges", "edge_id"),
        "fact_version_id": ("fact_versions", "fact_version_id"),
        "source_version_id": ("source_versions", "source_version_id"),
    },
    "snapshot_exclusions": {},
    "entity_mapping_versions": {},
    "adjudication_decisions": {
        "claim_id": ("extracted_claims", "claim_id"),
    },
    "entity_mentions": {
        "raw_source_id": ("raw_source_versions", "raw_source_id"),
    },
    "claims": {
        "raw_source_id": ("raw_source_versions", "raw_source_id"),
    },
    "claims_temporal": {},
    "evidence_time_provenance": {
        "claim_id": ("claims_temporal", "claim_id"),
    },
}

class ContractError(ValueError):
    pass


def make_row(table_name: str, **values: Any) -> dict[str, Any]:
    if table_name not in TABLE_SCHEMAS:
        raise ContractError(f"Unknown Ticket A table: {table_name}")
    allowed = set(TABLE_SCHEMAS[table_name].names)
    unexpected = set(values) - allowed
    if unexpected:
        raise ContractError(f"Unexpected fields for {table_name}: {sorted(unexpected)}")
    row: dict[str, Any] = {field: None for field in TABLE_SCHEMAS[table_name].names}
    row["schema_version"] = CONTRACT_VERSION
    row.update(values)
    if (
        table_name == "extracted_claims"
        and "assertion_status" not in values
        and type(row.get("is_negative")) is bool
        and type(row.get("is_speculative")) is bool
        and not (row["is_negative"] and row["is_speculative"])
    ):
        row["assertion_status"] = derive_assertion_status(row["is_negative"], row["is_speculative"])
    return row


def validate_rows(table_name: str, rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate fields shared by storage and tests before Parquet serialization."""

    import re

    normalized = []
    schema = TABLE_SCHEMAS[table_name]
    fields = set(schema.names)
    pks = PRIMARY_KEYS.get(table_name, [])

    seen_pks = set()

    for index, original in enumerate(rows):
        unexpected = set(original) - fields
        if unexpected:
            raise ContractError(f"{table_name}[{index}] has unexpected fields: {sorted(unexpected)}")
        row = {name: original.get(name) for name in schema.names}
        if row["schema_version"] != CONTRACT_VERSION:
            raise ContractError(f"{table_name}[{index}] schema_version must be {CONTRACT_VERSION}")

        # Check non-null for PKs
        pk_vals = []
        for pk in pks:
            val = row.get(pk)
            if val is None or val == "":
                raise ContractError(f"{table_name}[{index}] missing required primary key: {pk}")
            pk_vals.append(val)

        if pks:
            pk_tuple = tuple(pk_vals)
            if pk_tuple in seen_pks:
                raise ContractError(f"{table_name}[{index}] duplicate primary key: {pk_tuple}")
            seen_pks.add(pk_tuple)

        # Check hash formats
        for field in fields:
            if field.endswith("_sha256") and row.get(field) is not None:
                val = row[field]
                if not isinstance(val, str) or not re.fullmatch(r"[0-9a-f]{64}", val):
                    raise ContractError(f"{table_name}[{index}] invalid hash format for {field}: {val}")

        normalized.append(row)

    if table_name == "source_registry":
        validate_source_registry_rows(normalized)
    if table_name == "retrievals":
        validate_retrieval_rows(normalized)
    if table_name == "source_versions":
        validate_source_version_rows(normalized)
    if table_name == "raw_source_versions":
        validate_raw_source_version_rows(normalized)
    if table_name == "body_variants":
        validate_body_variant_rows(normalized)
    if table_name == "document_memberships":
        validate_document_membership_rows(normalized)
    if table_name == "document_clusters":
        validate_document_cluster_rows(normalized)
    if table_name == "near_duplicate_candidates":
        validate_near_duplicate_candidate_rows(normalized)
    if table_name == "lineage_edges":
        validate_lineage_edge_rows(normalized)
    if table_name == "extracted_claims":
        validate_extracted_claim_rows(normalized)
    if table_name == "fact_versions":
        validate_fact_version_rows(normalized)
    if table_name == "claims_temporal":
        validate_claims_temporal_rows(normalized)
    if table_name == "evidence_time_provenance":
        validate_evidence_time_provenance_rows(normalized)
    if table_name in {"filter_decisions", "corpus_filtered"}:
        validate_stage46_rows(table_name, normalized)
    return normalized


def _is_non_blank_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_extracted_claim_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Enforce C3 Q5(a) and Q7 guards on extracted_claims rows."""
    for index, row in enumerate(rows):
        if bool(row.get("valid_from_inferred")) and not _is_non_blank_str(row.get("valid_from_extracted")):
            raise ContractError(
                f"extracted_claims[{index}] valid_from_inferred=True requires non-null valid_from_extracted"
            )
        is_neg = row.get("is_negative")
        is_spec = row.get("is_speculative")
        astat = row.get("assertion_status")
        if is_neg is not None and type(is_neg) is not bool:
            raise ContractError(f"extracted_claims[{index}] is_negative must be boolean or null, got {is_neg!r}")
        if is_spec is not None and type(is_spec) is not bool:
            raise ContractError(f"extracted_claims[{index}] is_speculative must be boolean or null, got {is_spec!r}")
        if type(is_neg) is bool and type(is_spec) is bool:
            try:
                derive_assertion_status(
                    is_neg,
                    is_spec,
                    assertion_status=astat,
                    context=f"extracted_claims[{index}]",
                )
            except Exception as exc:
                raise ContractError(str(exc)) from exc
        elif astat is not None:
            raise ContractError(
                f"extracted_claims[{index}] cannot declare assertion_status={astat!r} when boolean flags are null"
            )


def validate_fact_version_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Enforce C3 Q5(a) and Q7 guards on fact_versions rows."""
    for index, row in enumerate(rows):
        if bool(row.get("valid_from_inferred")) and not _is_non_blank_str(row.get("valid_from")):
            raise ContractError(
                f"fact_versions[{index}] valid_from_inferred=True requires non-null valid_from"
            )
        astat = row.get("assertion_status")
        if astat is not None and (not isinstance(astat, str) or astat not in ASSERTION_STATUSES):
            raise ContractError(f"fact_versions[{index}] has invalid assertion_status={astat!r}")


def validate_body_variant_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Enforce EXTRACTED-only, non-null, and explicit normalization_version invariants."""
    required_strings = (
        "body_variant_id",
        "body_text_sha256",
        "body_blob_relative_path",
        "parser_version",
        "parser_fingerprint_sha256",
        "decoder",
        "selector",
        "quality_flags_json",
        "normalization_version",
    )
    allowed_normalizations = {IDENTITY_NORMALIZATION_VERSION, NFC_NORMALIZATION_VERSION}
    for row in rows:
        missing = [name for name in required_strings if not isinstance(row.get(name), str) or not row[name].strip()]
        if missing:
            raise ContractError(f"body_variants requires non-empty strings for {missing}")
        if row.get("extraction_status") != "EXTRACTED":
            raise ContractError(
                f"body_variants only permits extraction_status='EXTRACTED', got {row.get('extraction_status')!r}"
            )
        char_count = row.get("text_char_count")
        if type(char_count) is not int or char_count <= 0:
            raise ContractError(
                f"body_variants requires integer text_char_count > 0, got {char_count!r}"
            )
        if row["normalization_version"] not in allowed_normalizations:
            raise ContractError(
                f"body_variants.normalization_version must be one of {sorted(allowed_normalizations)}, "
                f"got {row['normalization_version']!r}"
            )


_INELIGIBLE_MEMBERSHIP_STATUSES = {
    "UNRESOLVED_NO_ACQUISITION_EVIDENCE",
    "PARTIAL_ACQUISITION_EVIDENCE",
    "ERROR_UNREADABLE_RAW",
}


def _parse_membership_retrieval_ids(raw_value: Any, *, context: str, require_non_empty: bool = False) -> list[str]:
    if not isinstance(raw_value, str) or not raw_value.strip():
        raise ContractError(f"{context} requires non-empty JSON retrieval_ids_json")
    try:
        parsed = json.loads(raw_value)
    except json.JSONDecodeError as exc:
        raise ContractError(f"{context} invalid JSON in retrieval_ids_json: {exc}") from exc
    if not isinstance(parsed, list) or any(not _is_non_blank_str(item) for item in parsed):
        raise ContractError(f"{context} retrieval_ids_json must decode to a list of retrieval IDs")
    if require_non_empty and not parsed:
        raise ContractError(f"{context} strict membership requires non-empty retrieval_ids_json")
    if len(set(parsed)) != len(parsed):
        raise ContractError(f"{context} retrieval_ids_json must not contain duplicate retrieval IDs")
    return parsed


def validate_document_membership_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Enforce document_memberships PK/provenance/eligibility invariants while keeping historical read compat."""
    for index, row in enumerate(rows):
        context = f"document_memberships[{index}]"
        for field_name in (
            "membership_id",
            "raw_blob_sha256",
            "raw_candidate_id",
            "source_provenance_status",
            "membership_status",
        ):
            if not _is_non_blank_str(row.get(field_name)):
                raise ContractError(f"{context} requires non-empty {field_name}")

        strict_flag = row.get("strict_input_eligible")
        if type(strict_flag) is not bool:
            raise ContractError(f"{context} strict_input_eligible must be boolean, got {strict_flag!r}")

        _parse_membership_retrieval_ids(
            row.get("retrieval_ids_json"),
            context=context,
            require_non_empty=strict_flag,
        )

        prov_status = str(row["source_provenance_status"])
        if strict_flag:
            if prov_status in _INELIGIBLE_MEMBERSHIP_STATUSES or prov_status.startswith("acquisition_success_v"):
                raise ContractError(
                    f"{context} strict membership cannot carry ineligible source_provenance_status={prov_status!r}"
                )
        elif prov_status == STRICT_PROVENANCE_STATUS:
            raise ContractError(
                f"{context} non-strict membership cannot carry source_provenance_status={STRICT_PROVENANCE_STATUS!r}"
            )

        body_variant_id = row.get("body_variant_id")
        exact_cluster_id = row.get("exact_cluster_id")
        membership_status = row["membership_status"]
        if body_variant_id is None:
            if exact_cluster_id is not None:
                raise ContractError(f"{context} exact_cluster_id must be null when body_variant_id is null")
            if membership_status == "BODY_EXTRACTED":
                raise ContractError(f"{context} BODY_EXTRACTED requires non-null body_variant_id")
        else:
            if not _is_non_blank_str(body_variant_id):
                raise ContractError(f"{context} body_variant_id must be a non-empty string when present")
            if membership_status == "BODY_EXTRACTED" and not _is_non_blank_str(exact_cluster_id):
                raise ContractError(f"{context} BODY_EXTRACTED requires non-empty exact_cluster_id")


def validate_document_cluster_rows(
    rows: Iterable[dict[str, Any]],
    *,
    allow_historical: bool = False,
) -> None:
    """Enforce technical exact-body clustering, deterministic canonical member, and algorithm_version."""
    for index, row in enumerate(rows):
        context = f"document_clusters[{index}]"
        for field_name in ("cluster_id", "cluster_type", "body_variant_id", "dedup_method", "policy_status"):
            if not _is_non_blank_str(row.get(field_name)):
                raise ContractError(f"{context} requires non-empty {field_name}")

        member_count = row.get("member_count")
        if type(member_count) is not int or member_count < 1:
            raise ContractError(f"{context} member_count must be positive integer, got {member_count!r}")
        raw_members = row.get("member_ids_json")
        if not _is_non_blank_str(raw_members):
            raise ContractError(f"{context} requires non-empty member_ids_json")
        try:
            member_ids = json.loads(raw_members)
        except json.JSONDecodeError as exc:
            raise ContractError(f"{context} invalid member_ids_json: {exc}") from exc
        if (
            not isinstance(member_ids, list)
            or len(member_ids) != member_count
            or len(set(member_ids)) != len(member_ids)
            or any(not _is_non_blank_str(mid) for mid in member_ids)
        ):
            raise ContractError(f"{context} member_ids_json must match member_count unique non-empty ids")

        canonical_id = row.get("canonical_document_id")
        canonical_rule = row.get("canonical_selection_rule")
        algorithm_version = row.get("algorithm_version")
        dedup_score = row.get("dedup_score")

        if not allow_historical:
            for field_name in ("canonical_document_id", "canonical_selection_rule", "algorithm_version"):
                if not _is_non_blank_str(row.get(field_name)):
                    raise ContractError(f"{context} requires non-empty {field_name}")
        else:
            if canonical_id is not None and not _is_non_blank_str(canonical_id):
                raise ContractError(f"{context} canonical_document_id must be a non-empty string when present")
            if algorithm_version is not None and not _is_non_blank_str(algorithm_version):
                raise ContractError(f"{context} algorithm_version must be a non-empty string when present")

        if _is_non_blank_str(canonical_id):
            if canonical_id not in member_ids:
                raise ContractError(
                    f"{context} canonical_document_id={canonical_id!r} must belong to member_ids_json"
                )
            if canonical_rule == "MIN_LEX_MEMBERSHIP_ID_V1" and canonical_id != min(member_ids):
                raise ContractError(
                    f"{context} canonical_document_id={canonical_id!r} violates MIN_LEX_MEMBERSHIP_ID_V1"
                )

        if dedup_score is not None:
            if type(dedup_score) is bool or not isinstance(dedup_score, (int, float)) or not math.isfinite(float(dedup_score)):
                raise ContractError(f"{context} dedup_score must be finite float or null, got {dedup_score!r}")
            if not (0.0 <= float(dedup_score) <= 1.0):
                raise ContractError(f"{context} dedup_score must be within [0.0, 1.0], got {dedup_score!r}")
            if row.get("cluster_type") == "EXACT_BODY" and row.get("dedup_method") == "NORMALIZED_BODY_SHA256_V1":
                raise ContractError(f"{context} EXACT_BODY SHA-256 cluster must leave dedup_score=null")


def validate_near_duplicate_candidate_rows(
    rows: Iterable[dict[str, Any]],
    *,
    allow_historical: bool = False,
) -> None:
    """Ensure near-duplicate similarity scores stay candidate evidence only unless locked Stage 4.5 policy + basis_ref exist."""
    allowed_decisions = {"NOT_APPLICABLE", "NO_AUTO_MERGE", "MERGED"}
    for index, row in enumerate(rows):
        context = f"near_duplicate_candidates[{index}]"
        for field_name in ("candidate_id", "candidate_generation_status", "reason", "policy_status"):
            if not _is_non_blank_str(row.get(field_name)):
                raise ContractError(f"{context} requires non-empty {field_name}")

        left_id = row.get("left_body_variant_id")
        right_id = row.get("right_body_variant_id")
        if left_id is not None and not _is_non_blank_str(left_id):
            raise ContractError(f"{context} left_body_variant_id must be non-empty or null")
        if right_id is not None and not _is_non_blank_str(right_id):
            raise ContractError(f"{context} right_body_variant_id must be non-empty or null")
        if left_id is not None and right_id is not None and left_id == right_id:
            raise ContractError(f"{context} self-comparison is forbidden for body_variant_id={left_id!r}")

        has_modern_cols = "algorithm_version" in row or "merge_decision" in row
        if not allow_historical or has_modern_cols:
            if not _is_non_blank_str(row.get("algorithm_version")):
                raise ContractError(f"{context} requires non-empty algorithm_version")
            merge_decision = row.get("merge_decision")
            if merge_decision not in allowed_decisions:
                raise ContractError(
                    f"{context} merge_decision must be one of {sorted(allowed_decisions)}, got {merge_decision!r}"
                )
        else:
            merge_decision = row.get("merge_decision")

        score = row.get("similarity_score")
        if score is not None:
            if type(score) is bool or not isinstance(score, (int, float)) or not math.isfinite(float(score)):
                raise ContractError(f"{context} similarity_score must be finite float or null, got {score!r}")
            if not (0.0 <= float(score) <= 1.0):
                raise ContractError(f"{context} similarity_score must be within [0.0, 1.0], got {score!r}")
            if not _is_non_blank_str(row.get("similarity_method")):
                raise ContractError(f"{context} requires similarity_method when similarity_score is set")

        if merge_decision == "MERGED":
            if row.get("policy_status") != "STAGE_4_5_LOCKED_POLICY":
                raise ContractError(
                    f"{context} merge_decision='MERGED' requires policy_status='STAGE_4_5_LOCKED_POLICY'"
                )
            if not _is_non_blank_str(row.get("basis_ref")) or not _is_non_blank_str(row.get("algorithm_version")):
                raise ContractError(
                    f"{context} merge_decision='MERGED' requires non-empty algorithm_version and basis_ref"
                )
            if left_id is None or right_id is None:
                raise ContractError(f"{context} merge_decision='MERGED' requires both body_variant_id endpoints")


def validate_lineage_edge_rows(
    rows: Iterable[dict[str, Any]],
    *,
    allow_historical: bool = False,
) -> None:
    """Enforce evidence-backed basis_ref on lineage/syndication assertions; unresolved edges remain UNKNOWN."""
    allowed_statuses = {"ATTESTED", "UNKNOWN", "UNRESOLVED"}
    for index, row in enumerate(rows):
        context = f"lineage_edges[{index}]"
        for field_name in ("lineage_edge_id", "from_source_version_id", "relation_type", "evidence_status", "reason"):
            if not _is_non_blank_str(row.get(field_name)):
                raise ContractError(f"{context} requires non-empty {field_name}")

        from_sv = row["from_source_version_id"]
        to_sv = row.get("to_source_version_id")
        if to_sv is not None and not _is_non_blank_str(to_sv):
            raise ContractError(f"{context} to_source_version_id must be non-empty string or null")
        if to_sv is not None and from_sv == to_sv:
            raise ContractError(f"{context} self-loop lineage edge is forbidden ({from_sv})")

        ev_status = row["evidence_status"]
        if ev_status not in allowed_statuses:
            raise ContractError(
                f"{context} evidence_status must be one of {sorted(allowed_statuses)}, got {ev_status!r}"
            )
        is_synd = row.get("is_syndicated_copy")
        if is_synd is not None and type(is_synd) is not bool:
            raise ContractError(f"{context} is_syndicated_copy must be bool or null, got {is_synd!r}")
        if ev_status in {"UNKNOWN", "UNRESOLVED"} and is_synd is not None:
            raise ContractError(
                f"{context} evidence_status={ev_status!r} must keep is_syndicated_copy=null, got {is_synd!r}"
            )

        lgroup = row.get("source_lineage_group_id")
        upstream = row.get("upstream_origin_id")
        if lgroup is not None and not _is_non_blank_str(lgroup):
            raise ContractError(f"{context} source_lineage_group_id must be non-empty or null")
        if upstream is not None and not _is_non_blank_str(upstream):
            raise ContractError(f"{context} upstream_origin_id must be non-empty or null")

        claims_lineage = (
            ev_status == "ATTESTED"
            or lgroup is not None
            or upstream is not None
            or is_synd is True
            or row["relation_type"] != "UNRESOLVED_UNKNOWN"
        )
        if claims_lineage:
            if ev_status != "ATTESTED":
                raise ContractError(
                    f"{context} lineage/syndication assertion requires evidence_status='ATTESTED', got {ev_status!r}"
                )
            if not _is_non_blank_str(row.get("basis_ref")) or not _is_non_blank_str(row.get("rule_version")):
                raise ContractError(
                    f"{context} ATTESTED lineage edge requires non-empty basis_ref and rule_version"
                )
        elif not allow_historical and not _is_non_blank_str(row.get("rule_version")):
            raise ContractError(f"{context} requires non-empty rule_version")


def validate_source_registry_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Enforce single-URL or null rss representation and required registry attributes."""
    for row in rows:
        for field_name in ("name", "domain", "source_type"):
            value = row.get(field_name)
            if not isinstance(value, str) or not value.strip():
                raise ContractError(f"source_registry.{field_name} must be a non-empty string")
        if type(row.get("enabled")) is not bool:
            raise ContractError("source_registry.enabled must be a boolean")
        rss = row.get("rss")
        if rss is not None and not isinstance(rss, str):
            raise ContractError("source_registry.rss must be a single URL string or null, not a list or other type")


def validate_raw_source_version_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Enforce non-empty acquisition provenance and never substitute published_at or mtime."""
    required = (
        "source_id",
        "url",
        "content_hash_sha256",
        "retrieved_at_real",
        "source_version_relation",
        "raw_blob_path",
    )
    for row in rows:
        missing = [name for name in required if not isinstance(row.get(name), str) or not row[name].strip()]
        if missing:
            raise ContractError(
                "raw_source_versions requires a valid timezone-aware ISO retrieved_at_real "
                "and non-empty provenance fields; do not substitute published_at_declared or file_mtime "
                f"(missing {missing})"
            )
        value = row["retrieved_at_real"]
        try:
            timestamp = datetime.fromisoformat(value)
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                raise ValueError("explicit timezone is required")
        except (TypeError, ValueError) as exc:
            raise ContractError(
                "raw_source_versions requires a valid timezone-aware ISO retrieved_at_real; "
                "do not substitute published_at_declared or file_mtime"
            ) from exc
        archive_dt = row.get("archive_or_revision_datetime")
        if archive_dt is not None:
            try:
                _validate_aware_iso_timestamp(
                    archive_dt, label="raw_source_versions.archive_or_revision_datetime"
                )
            except ContractError as exc:
                raise ContractError(
                    "raw_source_versions archive_or_revision_datetime must be a valid timezone-aware ISO timestamp when present"
                ) from exc


# M1-RETRIEVAL-01 (F7, F6): a strict row is acquisition evidence and must carry its complete evidence
# reference; a partial row is kept as metadata with its reason and is never read as verified.
# Gate A additionally checks that the referenced file, hash and record exist (retrieval_evidence.py).
STRICT_PROVENANCE_STATUS = "VERIFIED_ACQUISITION_EVIDENCE"
RETRIEVAL_STRICT_REQUIRED_FIELDS = (
    "raw_blob_sha256",
    "source_id",
    "final_url",
    "provenance_status",
    "evidence_path",
    "evidence_locator",
    "evidence_file_sha256",
    "evidence_record_sha256",
)
RETRIEVAL_PARTIAL_REQUIRED_FIELDS = ("raw_blob_sha256", "provenance_status")
SOURCE_VERSION_STRICT_REQUIRED_FIELDS = (
    "raw_blob_sha256",
    "retrieval_id",
    "source_id",
    "canonical_or_final_url",
    "source_version_status",
    "evidence_path",
    "evidence_locator",
)
SOURCE_VERSION_PARTIAL_REQUIRED_FIELDS = ("raw_blob_sha256", "retrieval_id", "source_version_status")
_EVIDENCE_LOCATOR = re.compile(r"line:[1-9][0-9]*|\$.*")


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _require_fields(table_name: str, index: int, row: dict[str, Any], names: tuple[str, ...]) -> None:
    missing = [name for name in names if _is_blank(row.get(name))]
    if missing:
        raise ContractError(f"{table_name}[{index}] requires non-empty {missing}")


def _strict_flag(table_name: str, index: int, row: dict[str, Any]) -> bool:
    flag = row.get("strict_source_input_eligible")
    if type(flag) is not bool:
        raise ContractError(f"{table_name}[{index}] strict_source_input_eligible must be boolean, got {flag!r}")
    return flag


def _require_evidence_reference(table_name: str, index: int, row: dict[str, Any]) -> None:
    path = row["evidence_path"]
    if not isinstance(path, str):
        raise ContractError(f"{table_name}[{index}] evidence_path must be a string, got {path!r}")
    pure = PurePosixPath(path)
    if "\\" in path or ":" in path or pure.is_absolute() or ".." in pure.parts:
        raise ContractError(f"{table_name}[{index}] evidence_path must be a safe relative path, got {path!r}")
    locator = row["evidence_locator"]
    if not isinstance(locator, str) or not _EVIDENCE_LOCATOR.fullmatch(locator):
        raise ContractError(
            f"{table_name}[{index}] evidence_locator must be 'line:N' or a JSON locator starting with '$', "
            f"got {locator!r}"
        )


def _validate_strict_archive_datetime(table_name: str, index: int, row: dict[str, Any]) -> None:
    archive_dt = row.get("archive_datetime")
    if archive_dt is None:
        return
    evidence_path = row.get("evidence_path")
    evidence_locator = row.get("evidence_locator")
    loc = f" at {evidence_path} ({evidence_locator})" if evidence_path or evidence_locator else ""
    if not isinstance(archive_dt, str) or not archive_dt.strip() or parse_aware(archive_dt) is None:
        raise ContractError(
            f"{table_name}[{index}] strict archive_datetime{loc} must be a valid timezone-aware ISO timestamp"
        )


def validate_retrieval_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Prevent an operational or discovery time being upgraded to retrieval evidence."""

    for index, row in enumerate(list(rows)):
        if row.get("recorded_event_time_field") in {"file_mtime", "published_at_declared", "inventory_at_real"}:
            raise ContractError("Ticket A must not use file or article metadata as acquisition evidence time")
        if not _strict_flag("retrievals", index, row):
            _require_fields("retrievals", index, row, RETRIEVAL_PARTIAL_REQUIRED_FIELDS)
            if row["provenance_status"] == STRICT_PROVENANCE_STATUS:
                raise ContractError(
                    f"retrievals[{index}] a non-strict row cannot carry provenance_status {STRICT_PROVENANCE_STATUS}"
                )
            continue
        _require_fields("retrievals", index, row, RETRIEVAL_STRICT_REQUIRED_FIELDS)
        if row["provenance_status"] != STRICT_PROVENANCE_STATUS:
            raise ContractError(
                f"retrievals[{index}] strict provenance_status must be {STRICT_PROVENANCE_STATUS}, "
                f"got {row['provenance_status']!r}"
            )
        # retrieved_at_real is checked for type and timezone here, so a missing or non-string value
        # reports the timestamp rule rather than a generic missing-field error.
        retrieved = row.get("retrieved_at_real")
        try:
            if not isinstance(retrieved, str):
                raise ValueError("timestamp must be a string")
            timestamp = datetime.fromisoformat(retrieved)
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                raise ValueError("explicit timezone is required")
        except (TypeError, ValueError) as exc:
            raise ContractError("Strict retrieved_at_real must be a valid timezone-aware ISO timestamp") from exc
        if row["recorded_event_time_field"] != "retrieved_at_real":
            raise ContractError(
                f"retrievals[{index}] strict recorded_event_time_field must be retrieved_at_real, "
                f"got {row['recorded_event_time_field']!r}"
            )
        if row["recorded_event_at"] != retrieved:
            raise ContractError(f"retrievals[{index}] strict recorded_event_at must repeat retrieved_at_real")
        _require_evidence_reference("retrievals", index, row)
        _validate_strict_archive_datetime("retrievals", index, row)


def validate_source_version_rows(rows: Iterable[dict[str, Any]]) -> None:
    """A strict source version must name its blob, retrieval, status and evidence reference."""

    for index, row in enumerate(list(rows)):
        if not _strict_flag("source_versions", index, row):
            _require_fields("source_versions", index, row, SOURCE_VERSION_PARTIAL_REQUIRED_FIELDS)
            if row["source_version_status"] == STRICT_PROVENANCE_STATUS:
                raise ContractError(
                    f"source_versions[{index}] a non-strict row cannot carry source_version_status "
                    f"{STRICT_PROVENANCE_STATUS}"
                )
            continue
        _require_fields("source_versions", index, row, SOURCE_VERSION_STRICT_REQUIRED_FIELDS)
        if row["source_version_status"] != STRICT_PROVENANCE_STATUS:
            raise ContractError(
                f"source_versions[{index}] strict source_version_status must be {STRICT_PROVENANCE_STATUS}, "
                f"got {row['source_version_status']!r}"
            )
        _require_evidence_reference("source_versions", index, row)
        _validate_strict_archive_datetime("source_versions", index, row)


def _validate_aware_iso_timestamp(value: Any, *, label: str) -> None:
    if not isinstance(value, str) or not value.strip() or parse_aware(value) is None:
        raise ContractError(f"{label} must be a valid timezone-aware ISO timestamp, got {value!r}")


def _validate_confidence_value(value: Any, *, label: str) -> None:
    if type(value) not in {int, float} or not math.isfinite(float(value)) or not (0.0 <= float(value) <= 1.0):
        raise ContractError(f"{label} must be finite float in [0.0, 1.0], got {value!r}")


def validate_claims_temporal_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Enforce C3 Q2(a), Q5(a), and Q7 invariants on Stage 4.10 claims_temporal rows."""
    for index, row in enumerate(rows):
        for req_str in (
            "run_id", "claim_id", "body_variant_id", "evidence_time_basis",
            "temporal_reason_code", "temporal_rule_version", "temporal_policy_sha256",
            "input_claims_sha256",
        ):
            if not _is_non_blank_str(row.get(req_str)):
                raise ContractError(f"claims_temporal[{index}] missing non-empty {req_str}")
        if type(row.get("valid_from_inferred")) is not bool:
            raise ContractError(f"claims_temporal[{index}] valid_from_inferred must be boolean")
        if type(row.get("evidence_time_inferred")) is not bool:
            raise ContractError(f"claims_temporal[{index}] evidence_time_inferred must be boolean")
        if type(row.get("temporal_eligible")) is not bool:
            raise ContractError(f"claims_temporal[{index}] temporal_eligible must be boolean")
        if row.get("assertion_status") not in ASSERTION_STATUSES:
            raise ContractError(f"claims_temporal[{index}] invalid assertion_status: {row.get('assertion_status')!r}")

        if row.get("valid_from") is not None:
            _validate_aware_iso_timestamp(row["valid_from"], label=f"claims_temporal[{index}].valid_from")
        elif row["valid_from_inferred"]:
            raise ContractError(f"claims_temporal[{index}] valid_from_inferred=True requires non-null valid_from")
        if row.get("valid_to") is not None:
            _validate_aware_iso_timestamp(row["valid_to"], label=f"claims_temporal[{index}].valid_to")

        basis = row["evidence_time_basis"]
        obs = row.get("evidence_observed_at")
        conf = row.get("evidence_time_confidence")
        eligible = row["temporal_eligible"]
        if basis == BASIS_UNVERIFIED:
            if obs is not None or conf is not None or eligible:
                raise ContractError(
                    f"claims_temporal[{index}] with {BASIS_UNVERIFIED} must have "
                    "evidence_observed_at=None, evidence_time_confidence=None, and temporal_eligible=False"
                )
        else:
            if not eligible:
                raise ContractError(
                    f"claims_temporal[{index}] with verified basis {basis!r} must have temporal_eligible=True"
                )
            _validate_aware_iso_timestamp(obs, label=f"claims_temporal[{index}].evidence_observed_at")
            _validate_confidence_value(conf, label=f"claims_temporal[{index}].evidence_time_confidence")
            for req_proof in ("source_version_id", "body_sha256", "proof_ref"):
                if not _is_non_blank_str(row.get(req_proof)):
                    raise ContractError(
                        f"claims_temporal[{index}] verified row missing {req_proof}"
                    )


def validate_evidence_time_provenance_rows(rows: Iterable[dict[str, Any]]) -> None:
    """Enforce C3 Q2(a) 1-1 proof integrity invariants on evidence_time_provenance rows."""
    for index, row in enumerate(rows):
        for req_str in (
            "run_id", "claim_id", "basis", "reason_code",
            "rule_version", "policy_sha256", "input_claims_sha256",
        ):
            if not _is_non_blank_str(row.get(req_str)):
                raise ContractError(f"evidence_time_provenance[{index}] missing non-empty {req_str}")
        if type(row.get("temporal_eligible")) is not bool:
            raise ContractError(f"evidence_time_provenance[{index}] temporal_eligible must be boolean")
        cand_count = row.get("candidate_provenance_count")
        ver_count = row.get("verified_candidate_count")
        if type(cand_count) is not int or type(ver_count) is not int or cand_count < 0 or ver_count < 0 or ver_count > cand_count:
            raise ContractError(f"evidence_time_provenance[{index}] invalid candidate/verified provenance counts")

        basis = row["basis"]
        eligible = row["temporal_eligible"]
        if basis == BASIS_UNVERIFIED:
            if eligible or row.get("observed_at") is not None or row.get("confidence") is not None or ver_count != 0:
                raise ContractError(
                    f"evidence_time_provenance[{index}] {BASIS_UNVERIFIED} must have "
                    "observed_at=None, confidence=None, temporal_eligible=False, verified_candidate_count=0"
                )
        else:
            if not eligible or ver_count < 1:
                raise ContractError(
                    f"evidence_time_provenance[{index}] verified basis {basis!r} requires "
                    "temporal_eligible=True and verified_candidate_count >= 1"
                )
            _validate_aware_iso_timestamp(row.get("observed_at"), label=f"evidence_time_provenance[{index}].observed_at")
            _validate_confidence_value(row.get("confidence"), label=f"evidence_time_provenance[{index}].confidence")
            for req_proof in ("source_version_id", "proof_path", "proof_sha256", "body_sha256"):
                if not _is_non_blank_str(row.get(req_proof)):
                    raise ContractError(
                        f"evidence_time_provenance[{index}] verified row missing {req_proof}"
                    )


def validate_foreign_keys(table_rows: dict[str, list[dict[str, Any]]]) -> list[str]:
    """Validate row-level foreign-key references across materialized tables."""
    fk_errors: list[str] = []
    for child_table, fks in FOREIGN_KEYS.items():
        if child_table not in table_rows:
            continue
        for child_col, (parent_table, parent_col) in fks.items():
            if parent_table not in table_rows:
                fk_errors.append(f"Missing parent table {parent_table} required by {child_table}.{child_col}")
                continue
            parent_keys = {row.get(parent_col) for row in table_rows[parent_table] if row.get(parent_col) is not None}
            for index, row in enumerate(table_rows[child_table]):
                val = row.get(child_col)
                if val is not None and val not in parent_keys:
                    fk_errors.append(f"{child_table}[{index}].{child_col}='{val}' not found in {parent_table}.{parent_col}")
    if "document_memberships" in table_rows:
        if "retrievals" not in table_rows:
            fk_errors.append("Missing parent table retrievals required by document_memberships.retrieval_ids_json")
        else:
            known_retrievals = {
                row.get("retrieval_id") for row in table_rows["retrievals"] if row.get("retrieval_id") is not None
            }
            for index, row in enumerate(table_rows["document_memberships"]):
                try:
                    rids = _parse_membership_retrieval_ids(
                        row.get("retrieval_ids_json"), context=f"document_memberships[{index}]"
                    )
                except ContractError as exc:
                    fk_errors.append(str(exc))
                    continue
                for rid in rids:
                    if rid not in known_retrievals:
                        fk_errors.append(
                            f"document_memberships[{index}].retrieval_ids_json='{rid}' not found in retrievals.retrieval_id"
                        )
    return fk_errors


def validate_document_membership_provenance(table_rows: dict[str, list[dict[str, Any]]]) -> list[str]:
    """Verify end-to-end document_memberships PK, FKs, strict eligibility, and multi-retrieval provenance."""
    errors: list[str] = []
    memberships = table_rows.get("document_memberships")
    if memberships is None:
        return ["Missing table document_memberships"]
    try:
        validate_rows("document_memberships", memberships)
    except ContractError as exc:
        errors.append(str(exc))
        return errors

    errors.extend(
        validate_foreign_keys({
            name: table_rows[name]
            for name in ("document_memberships", "raw_inventory", "retrievals", "body_variants", "document_clusters")
            if name in table_rows
        })
    )
    for req_parent in ("raw_inventory", "retrievals", "body_variants", "document_clusters"):
        if req_parent not in table_rows:
            return errors

    raw_by_cand = {row.get("raw_candidate_id"): row for row in table_rows["raw_inventory"]}
    raw_by_blob: dict[str, list[dict[str, Any]]] = {}
    for raw_row in table_rows["raw_inventory"]:
        blob = raw_row.get("raw_blob_sha256")
        if blob:
            raw_by_blob.setdefault(blob, []).append(raw_row)

    ret_by_id = {row.get("retrieval_id"): row for row in table_rows["retrievals"]}
    rets_by_blob: dict[str, set[str]] = {}
    for ret_row in table_rows["retrievals"]:
        blob = ret_row.get("raw_blob_sha256")
        rid = ret_row.get("retrieval_id")
        if blob and rid:
            rets_by_blob.setdefault(blob, set()).add(rid)
    cluster_by_id = {row.get("cluster_id"): row for row in table_rows["document_clusters"]}

    for index, row in enumerate(memberships):
        mid = row["membership_id"]
        blob = row["raw_blob_sha256"]
        rids = json.loads(row["retrieval_ids_json"])
        for rid in rids:
            ret_row = ret_by_id.get(rid)
            if ret_row is not None and ret_row.get("raw_blob_sha256") != blob:
                errors.append(f"document_memberships[{index}] ({mid}): RETRIEVAL_BLOB_MISMATCH:{rid}")

        raw_row = raw_by_cand.get(row["raw_candidate_id"])
        if raw_row is not None and raw_row.get("raw_blob_sha256") != blob:
            errors.append(
                f"document_memberships[{index}] ({mid}): CANDIDATE_BLOB_MISMATCH:{row['raw_candidate_id']}"
            )
        if row["strict_input_eligible"] is True:
            if raw_row is None or raw_row.get("strict_input_eligible") is not True or (
                raw_row.get("source_provenance_status") != STRICT_PROVENANCE_STATUS
            ):
                errors.append(f"document_memberships[{index}] ({mid}): RAW_INPUT_NOT_STRICT")
            if not any(
                (ret_by_id.get(rid) or {}).get("strict_source_input_eligible") is True
                for rid in rids
            ):
                errors.append(f"document_memberships[{index}] ({mid}): STRICT_MEMBERSHIP_REQUIRES_STRICT_RETRIEVAL")
            expected_blob_rids = rets_by_blob.get(blob, set())
            if set(rids) != expected_blob_rids:
                missing_rids = sorted(expected_blob_rids - set(rids))
                errors.append(
                    f"document_memberships[{index}] ({mid}): MISSING_BLOB_RETRIEVAL_PROVENANCE:{missing_rids}"
                )
            cid = row.get("exact_cluster_id")
            if cid is not None and cid in cluster_by_id:
                cluster_row = cluster_by_id[cid]
                if cluster_row.get("body_variant_id") != row.get("body_variant_id"):
                    errors.append(f"document_memberships[{index}] ({mid}): CLUSTER_BODY_VARIANT_MISMATCH:{cid}")
                raw_mids = cluster_row.get("member_ids_json")
                if _is_non_blank_str(raw_mids):
                    try:
                        cluster_mids = set(json.loads(raw_mids))
                    except json.JSONDecodeError:
                        cluster_mids = set()
                    if mid not in cluster_mids:
                        errors.append(f"document_memberships[{index}] ({mid}): MISSING_FROM_CLUSTER_MEMBERS:{cid}")
                    canon_id = cluster_row.get("canonical_document_id")
                    if canon_id is not None and canon_id not in cluster_mids:
                        errors.append(f"document_clusters ({cid}): CANONICAL_MEMBER_NOT_IN_CLUSTER:{canon_id}")
    return errors


def validate_stage46_rows(table_name: str, rows: list[dict[str, Any]]) -> None:
    for row in rows:
        for field in ("document_cluster_id", "body_variant_id", "reason_code", "filter_version",
                      "policy_sha256", "ontology_sha256"):
            if not _is_non_blank_str(row.get(field)):
                raise ContractError(f"Stage 4.6 missing {field}")
        if table_name == "filter_decisions":
            status, decision = row["review_status"], row["filter_decision"]
            if not ((status == "PENDING_REVIEW" and decision is None)
                    or (status == "RESOLVED" and decision in {"INCLUDE", "EXCLUDE"})):
                raise ContractError("Stage 4.6 review status/decision mismatch")
            if decision == "INCLUDE" and (not row["publication_datetime_utc"] or not row["publication_day"]):
                raise ContractError("Stage 4.6 inclusion lacks publication proof")
            for field in ("raw_blob_sha256", "body_text_sha256", "basis_json", "source_ids_json"):
                if not _is_non_blank_str(row.get(field)):
                    raise ContractError(f"Stage 4.6 missing {field}")
            if not isinstance(json.loads(row["basis_json"]), dict):
                raise ContractError("Stage 4.6 invalid basis")
        else:
            ids = json.loads(row["eligible_membership_ids_json"])
            if row["filter_decision"] != "INCLUDE" or not isinstance(ids, list) or not ids:
                raise ContractError("Filtered corpus must contain accepted memberships")
            if any(not _is_non_blank_str(mid) for mid in ids) or len(ids) != len(set(ids)):
                raise ContractError("Filtered corpus has invalid or duplicated membership")


def table_from_rows(table_name: str, rows: Iterable[dict[str, Any]]) -> pa.Table:
    if table_name not in TABLE_SCHEMAS:
        raise ContractError(f"Unknown Ticket A table: {table_name}")
    normalized = validate_rows(table_name, list(rows))
    return pa.Table.from_pylist(normalized, schema=TABLE_SCHEMAS[table_name])
