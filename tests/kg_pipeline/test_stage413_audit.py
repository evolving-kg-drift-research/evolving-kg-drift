"""Unit and contract tests for Stage 4.13 technical audit suite and S413-POST412-V1 scorer."""

from __future__ import annotations

import json
from typing import Any

from kg_pipeline import stage413_audit as s413
from kg_pipeline.hashing import sha256_json, sha256_text


def _make_ledger(sample_rows: list[dict[str, Any]], sample_hash: str, actions: dict[str, str], ts: str = "2026-12-14T10:30:00+00:00") -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    prev: str | None = None
    for idx, r in enumerate(sample_rows, start=1):
        p = {
            "sample": sample_hash,
            "sequence": idx,
            "previous": prev,
            "fact_version_id": r["fact_version_id"],
            "claim_id": r["claim_id"],
            "quote_sha256": r["quote_sha256"],
            "reviewer": "owner",
            "action": actions[r["fact_version_id"]],
            "reason": "verified in context",
            "time": ts,
        }
        payload = json.dumps(p)
        digest = sha256_text(payload)
        lines.append({"payload": payload, "sha256": digest})
        prev = digest
    return lines


def test_audit_entity_linking_and_source_copying() -> None:
    em = [
        {"canonical_entity_id": "e1", "mention": "Apple", "mapping_available_at": "2025-05-01T00:00:00+00:00"},
        {"canonical_entity_id": "e1", "mention": "Apple Inc.", "mapping_available_at": "2025-05-02T00:00:00+00:00"},
        {"canonical_entity_id": "e2", "mention": "Meta", "mapping_available_at": "2025-05-01T00:00:00+00:00"},
        {"canonical_entity_id": "e3", "mention": "Meta Platforms", "mapping_available_at": "2025-05-01T00:00:00+00:00"},
    ]
    fv = [{"subject_id": "e2", "object_id": "e3", "relation_id": "partners_with"} for _ in range(12)]
    merges, frag = s413.audit_entity_linking(em, fv)
    assert len(merges) == 1 and merges[0]["canonical_entity_id"] == "e1"
    assert frag["candidate_fragmentation_pairs_top_entities"] == 1

    lin = [
        {"body_variant_id": "bv1", "logical_fact_id": "lf1", "source_id": "vnexpress_sohoa", "source_url": "https://vnexpress.net/1"},
        {"body_variant_id": "bv2", "logical_fact_id": "lf1", "source_id": "vnexpress_sohoa", "source_url": "https://vnexpress.net/1"},
    ]
    twins = [{"left_body_variant_id": "bv1", "right_body_variant_id": "bv2", "left_source_id": "vnexpress_sohoa", "cross_source": False}]
    rep = s413.audit_source_copying(lin, twins)
    assert rep["active_twin_pairs_in_s412"] == 1
    assert rep["same_url_twins_in_s412"] == 1
    assert rep["unique_lfids_corroborated_by_twins"] == 1
    assert rep["multi_source_url_lfids"] == 0


def test_draw_s413_blind_sample_distinct_urls_and_exclusions() -> None:
    body_ok = "OpenAI ra mắt GPT-5."
    body_ex = "OpenAI ra mắt GPT-4."
    fv = [
        {"fact_version_id": "fv1", "relation_id": "released_by", "source_id": "genk", "evidence_span_start": 0, "evidence_span_end": len(body_ok), "evidence_text_hash": sha256_text(body_ok), "event_stage": "COMPLETED", "org_role": "PUBLISHER"},
        {"fact_version_id": "fv2", "relation_id": "released_by", "source_id": "genk", "evidence_span_start": 0, "evidence_span_end": len(body_ok), "evidence_text_hash": sha256_text(body_ok), "event_stage": "COMPLETED", "org_role": "PUBLISHER"},
        {"fact_version_id": "fv3", "relation_id": "released_by", "source_id": "genk", "evidence_span_start": 0, "evidence_span_end": len(body_ex), "evidence_text_hash": sha256_text(body_ex), "event_stage": "COMPLETED", "org_role": "PUBLISHER"},
    ]
    lin = [
        {"fact_version_id": "fv1", "claim_id": "c1", "body_variant_id": "bv1", "body_sha256": sha256_text(body_ok), "source_url": "https://a/1", "is_effective_3b1_projectable": True},
        {"fact_version_id": "fv2", "claim_id": "c2", "body_variant_id": "bv2", "body_sha256": sha256_text(body_ok), "source_url": "https://a/1", "is_effective_3b1_projectable": True},
        {"fact_version_id": "fv3", "claim_id": "c3", "body_variant_id": "bv3", "body_sha256": sha256_text(body_ex), "source_url": "https://a/3", "is_effective_3b1_projectable": True},
    ]
    rows, texts, rec = s413.draw_s413_blind_sample(
        fv_rows=fv,
        lin_rows=lin,
        mentions_by_cid={"c1": ("GPT-5", "OpenAI"), "c2": ("GPT-5", "OpenAI"), "c3": ("GPT-4", "OpenAI")},
        body_by_aid={"bv1": body_ok, "bv2": body_ok, "bv3": body_ex},
        excluded_shas={sha256_text(body_ex)},
        excluded_bvs=set(),
        allocation={"released_by": 1},
    )
    assert len(rows) == 1 and rec["distinct_urls"] == 1 and len(texts) == 1
    assert rows[0]["fact_version_id"] in {"fv1", "fv2"}


def test_score_s413_ledger_pass_escalate_fail_and_blocked() -> None:
    sample = [
        {"fact_version_id": f"fv_{i}", "claim_id": f"c_{i}", "relation": "developed_by" if i < 10 else "works_at", "quote_sha256": sha256_text(f"q{i}")}
        for i in range(20)
    ]
    sh = sha256_json(sample)
    totals = {"developed_by": 1000, "works_at": 1000}
    lock_ts = "2026-12-14T10:00:00+00:00"

    # PASS (18/20 = 0.90)
    acts_pass = {r["fact_version_id"]: ("SUPPORTED" if idx < 18 else "UNSUPPORTED_OR_HALLUCINATED") for idx, r in enumerate(sample)}
    out_pass = s413.score_s413_ledger(sample_rows=sample, stratum_totals=totals, ledger_lines=_make_ledger(sample, sh, acts_pass), sample_hash=sh, lock_timestamp_iso=lock_ts)
    assert out_pass["status"] == "PASS" and out_pass["horvitz_thompson_precision"] == 0.9

    # CONDITIONAL_ESCALATE (developed_by 5/10 < 0.60 even though overall 15/20 = 0.75)
    acts_esc = {r["fact_version_id"]: ("SUPPORTED" if (idx < 5 or idx >= 10) else "WRONG_STAGE_OR_NON_ACTIVE") for idx, r in enumerate(sample)}
    out_esc = s413.score_s413_ledger(sample_rows=sample, stratum_totals=totals, ledger_lines=_make_ledger(sample, sh, acts_esc), sample_hash=sh, lock_timestamp_iso=lock_ts)
    assert out_esc["status"] == "CONDITIONAL_ESCALATE" and out_esc["major_relation_breaches"]

    # BLOCKED on open REVIEW
    acts_rev = dict(acts_pass)
    acts_rev["fv_0"] = "REVIEW"
    out_blk = s413.score_s413_ledger(sample_rows=sample, stratum_totals=totals, ledger_lines=_make_ledger(sample, sh, acts_rev), sample_hash=sh, lock_timestamp_iso=lock_ts)
    assert out_blk["status"] == "BLOCKED" and "OPEN_REVIEW_ITEMS" in out_blk["reason"]

    # BLOCKED on pre-lock timestamp
    out_pre = s413.score_s413_ledger(sample_rows=sample, stratum_totals=totals, ledger_lines=_make_ledger(sample, sh, acts_pass, ts="2026-12-14T09:00:00+00:00"), sample_hash=sh, lock_timestamp_iso=lock_ts)
    assert out_pre["status"] == "BLOCKED" and "TIMESTAMP_PRECEDES_LOCK" in out_pre["reason"]
