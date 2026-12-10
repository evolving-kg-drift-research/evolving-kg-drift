"""Unit tests for Stage 4.10 -> 4.16 bridge (INV-01, INV-02, INV-04, Ontology 2.0 projection, parity)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pytest

from kg_pipeline.stage_4_10_to_4_16_bridge import (
    build_calendar_snapshot_series,
    build_fact_versions_from_s49,
    load_ontology_v2_rules,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ONTOLOGY_PATH = REPO_ROOT / "config" / "ontology.yaml"
INGESTED_AT = datetime(2026, 12, 10, 0, 0, 0, tzinfo=timezone.utc)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_grounding_and_quarantine_reasons() -> None:
    rules = load_ontology_v2_rules(ONTOLOGY_PATH)
    body = (
        "Meta công bố Muse Spark 1.1 và OpenAI hợp tác với công ty này. "
        "Tập đoàn OpenAI phát triển OpenAI."
    )
    bsha = _sha(body)
    records = [
        {
            "body_variant_id": "bv_1",
            "body_text_sha256": bsha,
            "claims": [
                {
                    "subject": "Muse Spark 1.1",
                    "subject_type": "AI_Model",
                    "relation_id": "released_by",
                    "object": "Meta",
                    "object_type": "Organization",
                    "evidence_quote": "không tồn tại trong bài",
                    "attributes": {
                        "event_stage": "COMPLETED",
                        "org_role": "PUBLISHER",
                        "release_edition_key": "v1_1",
                    },
                },
                {
                    "subject": "Meta",
                    "subject_type": "Organization",
                    "relation_id": "released_by",
                    "object": "Muse Spark 1.1",
                    "object_type": "AI_Model",
                    "evidence_quote": "Meta công bố Muse Spark 1.1",
                    "attributes": {
                        "event_stage": "COMPLETED",
                        "org_role": "PUBLISHER",
                        "release_edition_key": "v1_1",
                    },
                },
                {
                    "subject": "Muse Spark 1.1",
                    "subject_type": "AI_Model",
                    "relation_id": "released_by",
                    "object": "Meta",
                    "object_type": "Organization",
                    "evidence_quote": "Meta công bố Muse Spark 1.1",
                    "attributes": {"event_stage": "COMPLETED"},
                },
                {
                    "subject": "OpenAI",
                    "subject_type": "Organization",
                    "relation_id": "partners_with",
                    "object": "công ty này",
                    "object_type": "Organization",
                    "evidence_quote": "OpenAI hợp tác với công ty này",
                    "attributes": {},
                },
                {
                    "subject": "Tập đoàn OpenAI",
                    "subject_type": "Organization",
                    "relation_id": "partners_with",
                    "object": "OpenAI Inc.",
                    "object_type": "Organization",
                    "evidence_quote": "Tập đoàn OpenAI phát triển OpenAI.",
                    "attributes": {},
                },
            ],
        }
    ]
    date_index = {
        "bv_1": {
            "source_id": "vnexpress_sohoa",
            "publication_day": "2025-04-10",
            "evidence_observed_at": "2025-04-10",
        }
    }
    res = build_fact_versions_from_s49(
        records,
        date_index,
        lambda _bvid, _meta: body,
        rules,
        extractor_version="gemini-3.5-flash-lite@v5",
        ingested_at_real=INGESTED_AT,
    )
    assert res["accepted_fact_versions"] == 0
    assert res["quarantine_reason_counts"] == {
        "GENERIC_MENTION_EXCLUDED": 1,
        "MISSING_REQUIRED_ATTRIBUTE": 1,
        "ONTOLOGY_DOMAIN_RANGE_MISMATCH": 1,
        "SELF_LOOP_AFTER_NORMALIZATION": 1,
        "SPAN_NOT_VERBATIM": 1,
    }


def test_inv01_no_future_evidence_leakage() -> None:
    rules = load_ontology_v2_rules(ONTOLOGY_PATH)
    body = "OpenAI hợp tác với Microsoft trong mảng AI."
    bsha = _sha(body)
    records = [
        {
            "body_variant_id": "bv_future",
            "body_text_sha256": bsha,
            "claims": [
                {
                    "subject": "OpenAI",
                    "subject_type": "Organization",
                    "relation_id": "partners_with",
                    "object": "Microsoft",
                    "object_type": "Organization",
                    "evidence_quote": body,
                    "attributes": {},
                }
            ],
        }
    ]
    date_index = {
        "bv_future": {
            "source_id": "genk_ai_tech",
            "publication_day": "2025-07-10",
            "evidence_observed_at": "2025-07-10",
        }
    }
    built = build_fact_versions_from_s49(
        records,
        date_index,
        lambda _bvid, _meta: body,
        rules,
        extractor_version="gemini-3.5-flash-lite@v5",
        ingested_at_real=INGESTED_AT,
    )
    series = build_calendar_snapshot_series(
        built["fact_versions"],
        built["entity_mappings"],
        built["provenance_map"],
        rules,
        schedule_name="quarterly_6",
        resolved_config_hash="0" * 64,
        code_fingerprint="1" * 64,
        entity_display_name=built["entity_display_name"],
    )
    t01 = series["snapshots"][0]
    t02 = series["snapshots"][1]
    assert t01["snapshot_id"] == "T01"
    assert t01["edge_count"] == 0
    assert t01["exclusion_reason_counts"].get("FUTURE_EVIDENCE_OBSERVED_AT") == 1
    assert t02["snapshot_id"] == "T02"
    assert t02["edge_count"] == 1


def test_inv02_deterministic_entity_mapping_v2() -> None:
    rules = load_ontology_v2_rules(ONTOLOGY_PATH)
    b1 = "Tập đoàn OpenAI hợp tác với Nvidia."
    b2 = "OpenAI Inc. đầu tư vào Figure AI."
    bodies = {"bv_1": b1, "bv_2": b2}
    records = [
        {
            "body_variant_id": "bv_1",
            "body_text_sha256": _sha(b1),
            "claims": [
                {
                    "subject": "Tập đoàn OpenAI",
                    "subject_type": "Organization",
                    "relation_id": "partners_with",
                    "object": "Nvidia",
                    "object_type": "Organization",
                    "evidence_quote": b1,
                    "attributes": {},
                }
            ],
        },
        {
            "body_variant_id": "bv_2",
            "body_text_sha256": _sha(b2),
            "claims": [
                {
                    "subject": "OpenAI Inc.",
                    "subject_type": "Organization",
                    "relation_id": "invested_in",
                    "object": "Figure AI",
                    "object_type": "Organization",
                    "evidence_quote": b2,
                    "attributes": {},
                }
            ],
        },
    ]
    date_index = {
        "bv_1": {"source_id": "genk_ai_tech", "publication_day": "2025-04-01", "evidence_observed_at": "2025-04-01"},
        "bv_2": {"source_id": "genk_ai_tech", "publication_day": "2025-07-01", "evidence_observed_at": "2025-07-01"},
    }
    built = build_fact_versions_from_s49(
        records,
        date_index,
        lambda bvid, _meta: bodies[bvid],
        rules,
        extractor_version="gemini-3.5-flash-lite@v5",
        ingested_at_real=INGESTED_AT,
    )
    fvs = built["fact_versions"]
    assert len(fvs) == 2
    assert fvs[0].subject_id == fvs[1].subject_id
    for m in built["entity_mappings"]:
        assert m.entity_map_version == "entity_map_v2"
        assert m.mapping_available_at <= fvs[1].evidence_observed_at


def test_ontology_v2_projection_rules_and_no_valid_from_fabrication() -> None:
    rules = load_ontology_v2_rules(ONTOLOGY_PATH)
    body = (
        "OpenAI đang phát triển GPT-6 và đã hoàn thiện GPT-5. "
        "OpenAI công bố GPT-5 và phát hành GPT-5. "
        "Sam Altman là CEO của OpenAI."
    )
    records = [
        {
            "body_variant_id": "bv_v2",
            "body_text_sha256": _sha(body),
            "claims": [
                {
                    "subject": "GPT-6",
                    "subject_type": "AI_Model",
                    "relation_id": "developed_by",
                    "object": "OpenAI",
                    "object_type": "Organization",
                    "evidence_quote": "OpenAI đang phát triển GPT-6",
                    "attributes": {"event_stage": "ONGOING"},
                },
                {
                    "subject": "GPT-5",
                    "subject_type": "AI_Model",
                    "relation_id": "developed_by",
                    "object": "OpenAI",
                    "object_type": "Organization",
                    "evidence_quote": "đã hoàn thiện GPT-5",
                    "attributes": {"event_stage": "COMPLETED"},
                },
                {
                    "subject": "GPT-5",
                    "subject_type": "AI_Model",
                    "relation_id": "released_by",
                    "object": "OpenAI",
                    "object_type": "Organization",
                    "evidence_quote": "OpenAI công bố GPT-5",
                    "attributes": {
                        "event_stage": "ANNOUNCED",
                        "org_role": "ANNOUNCER",
                        "release_edition_key": "gpt5_ann",
                    },
                },
                {
                    "subject": "GPT-5",
                    "subject_type": "AI_Model",
                    "relation_id": "released_by",
                    "object": "OpenAI",
                    "object_type": "Organization",
                    "evidence_quote": "phát hành GPT-5",
                    "attributes": {
                        "event_stage": "COMPLETED",
                        "org_role": "PUBLISHER",
                        "release_edition_key": "gpt5_ga",
                    },
                },
                {
                    "subject": "Sam Altman",
                    "subject_type": "Person",
                    "relation_id": "is_CEO_of",
                    "object": "OpenAI",
                    "object_type": "Organization",
                    "evidence_quote": "Sam Altman là CEO của OpenAI.",
                    "attributes": {"role_qualifier": "REGULAR", "tenure_cycle_id": "current"},
                },
            ],
        }
    ]
    date_index = {
        "bv_v2": {"source_id": "vnexpress_sohoa", "publication_day": "2025-04-15", "evidence_observed_at": "2025-04-15"}
    }
    built = build_fact_versions_from_s49(
        records,
        date_index,
        lambda _bvid, _meta: body,
        rules,
        extractor_version="gemini-3.5-flash-lite@v5",
        ingested_at_real=INGESTED_AT,
    )
    assert built["accepted_fact_versions"] == 5
    for fv in built["fact_versions"]:
        assert fv.valid_from is None
        assert fv.valid_from_inferred is False

    series = build_calendar_snapshot_series(
        built["fact_versions"],
        built["entity_mappings"],
        built["provenance_map"],
        rules,
        schedule_name="quarterly_6",
        resolved_config_hash="0" * 64,
        code_fingerprint="1" * 64,
    )
    t01 = series["snapshots"][0]
    assert t01["edge_count"] == 2
    assert t01["relation_counts"] == {"developed_by": 1, "released_by": 1}
    assert t01["exclusion_reason_counts"]["STAGE_NOT_EFFECTIVE_AT_CUTOFF"] == 2
    assert t01["exclusion_reason_counts"]["INSUFFICIENT_EVIDENCE_FOR_INCUMBENCY_AT_CUTOFF"] == 1


def test_inv04_deterministic_rebuild_and_parity() -> None:
    rules = load_ontology_v2_rules(ONTOLOGY_PATH)
    b1 = "OpenAI hợp tác với Microsoft."
    b2 = "Google đầu tư vào Anthropic."
    bodies = {"bv_1": b1, "bv_2": b2}
    recs = [
        {
            "body_variant_id": "bv_1",
            "body_text_sha256": _sha(b1),
            "claims": [
                {
                    "subject": "OpenAI",
                    "subject_type": "Organization",
                    "relation_id": "partners_with",
                    "object": "Microsoft",
                    "object_type": "Organization",
                    "evidence_quote": b1,
                    "attributes": {},
                }
            ],
        },
        {
            "body_variant_id": "bv_2",
            "body_text_sha256": _sha(b2),
            "claims": [
                {
                    "subject": "Google",
                    "subject_type": "Organization",
                    "relation_id": "invested_in",
                    "object": "Anthropic",
                    "object_type": "Organization",
                    "evidence_quote": b2,
                    "attributes": {},
                }
            ],
        },
    ]
    date_index = {
        "bv_1": {"source_id": "genk_ai_tech", "publication_day": "2025-04-01", "evidence_observed_at": "2025-04-01"},
        "bv_2": {"source_id": "genk_ai_tech", "publication_day": "2025-06-15", "evidence_observed_at": "2025-06-15"},
    }
    b_fwd = build_fact_versions_from_s49(
        recs, date_index, lambda k, _: bodies[k], rules, extractor_version="v5", ingested_at_real=INGESTED_AT
    )
    b_rev = build_fact_versions_from_s49(
        list(reversed(recs)),
        date_index,
        lambda k, _: bodies[k],
        rules,
        extractor_version="v5",
        ingested_at_real=INGESTED_AT,
    )
    s_fwd = build_calendar_snapshot_series(
        b_fwd["fact_versions"],
        b_fwd["entity_mappings"],
        b_fwd["provenance_map"],
        rules,
        schedule_name="quarterly_6",
        resolved_config_hash="a" * 64,
        code_fingerprint="b" * 64,
    )
    s_rev = build_calendar_snapshot_series(
        b_rev["fact_versions"],
        b_rev["entity_mappings"],
        b_rev["provenance_map"],
        rules,
        schedule_name="quarterly_6",
        resolved_config_hash="a" * 64,
        code_fingerprint="b" * 64,
    )
    assert [s["graph_semantic_hash"] for s in s_fwd["snapshots"]] == [
        s["graph_semantic_hash"] for s in s_rev["snapshots"]
    ]
    assert [s["fact_store_hash"] for s in s_fwd["snapshots"]] == [
        s["fact_store_hash"] for s in s_rev["snapshots"]
    ]
    assert all(s["local_parity_status"] == "PASS" for s in s_fwd["snapshots"])


def test_fail_closed_on_body_hash_mismatch() -> None:
    rules = load_ontology_v2_rules(ONTOLOGY_PATH)
    records = [
        {
            "body_variant_id": "bv_bad",
            "body_text_sha256": "0" * 64,
            "claims": [],
        }
    ]
    date_index = {
        "bv_bad": {"source_id": "genk_ai_tech", "publication_day": "2025-04-01", "evidence_observed_at": "2025-04-01"}
    }
    with pytest.raises(ValueError, match="body_text_sha256 mismatch"):
        build_fact_versions_from_s49(
            records,
            date_index,
            lambda _k, _m: "actual body text",
            rules,
            extractor_version="v5",
            ingested_at_real=INGESTED_AT,
        )
