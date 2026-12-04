"""Unified Stage 4.6 review source schema, exact span builder, and resolved/pending exporter."""

from __future__ import annotations

import hashlib
from typing import Any

from .contracts import ContractError
from .stage_4_6 import _validate_review

REVIEW_SCHEMA_VERSION = "stage46_content_review_v1"
PRODUCER_REVIEW_FIELDS = (
    "body_variant_id",
    "body_text_sha256",
    "reviewer_id",
    "full_body_reviewed",
    "domain_relevant",
    "ontology_relation_possible",
    "relation_ids",
    "spans",
)
_FORBIDDEN_AI_PREFIXES = ("ai_", "llm_", "advisory_", "model_", "bot_")


def compute_exact_span(body_text: str, quote: str) -> dict[str, Any]:
    """Compute exact Unicode code point [start, end) and UTF-8 SHA-256 without normalization."""
    if not isinstance(quote, str) or not quote:
        raise ValueError("Quote must be a non-empty string")
    first = body_text.find(quote)
    if first < 0:
        raise ValueError("Quote not found verbatim in body_text")
    second = body_text.find(quote, first + 1)
    if second >= 0:
        raise ValueError("Quote appears multiple times in body_text; provide longer context")
    end = first + len(quote)
    return {
        "start": first,
        "end": end,
        "text_sha256": hashlib.sha256(body_text[first:end].encode("utf-8")).hexdigest(),
    }


def _is_ai_advisory_record(record: dict[str, Any]) -> bool:
    if record.get("scope") == "AI_ADVISORY_CONTENT_REVIEW_ONLY":
        return True
    if record.get("production_eligible") is False:
        return True
    reviewer = str(record.get("reviewer_id") or "").strip().lower()
    return any(reviewer.startswith(prefix) for prefix in _FORBIDDEN_AI_PREFIXES)


def export_stage46_reviews(
    source_records: list[dict[str, Any]],
    body_index: dict[str, dict[str, Any]],
    relations: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split unified source reviews into validated producer reviews and pending ledger."""
    resolved: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    seen_bvids: set[str] = set()

    for record in source_records:
        bvid = record.get("body_variant_id")
        if not isinstance(bvid, str) or bvid not in body_index:
            raise ContractError(f"Unknown body_variant_id in review source: {bvid!r}")
        if bvid in seen_bvids:
            raise ContractError(f"Duplicate body_variant_id in review source: {bvid}")
        seen_bvids.add(bvid)

        doc = body_index[bvid]
        if record.get("body_text_sha256") != doc["body_text_sha256"]:
            raise ContractError(f"body_text_sha256 mismatch for {bvid}")

        status = str(record.get("review_status") or "DRAFT").strip().upper()
        if status == "RESOLVED":
            if _is_ai_advisory_record(record):
                raise ContractError(f"AI advisory record cannot be exported as human resolved review: {bvid}")
            saw_ai = record.get("saw_ai_proposals_before_review")
            if type(saw_ai) is not bool:
                raise ContractError(f"Resolved review requires boolean saw_ai_proposals_before_review: {bvid}")
            exposure = record.get("ai_exposure_scope")
            if saw_ai and (not isinstance(exposure, str) or not exposure.strip()):
                raise ContractError(f"Resolved review with AI exposure requires ai_exposure_scope: {bvid}")
            if record.get("domain_relevant") is False:
                dr = record.get("domain_rationale")
                if not isinstance(dr, str) or not dr.strip():
                    raise ContractError(f"OUTSIDE_DOMAIN review requires domain_rationale: {bvid}")
            if record.get("ontology_relation_possible") is False:
                rr = record.get("relation_rationale")
                if not isinstance(rr, str) or not rr.strip():
                    raise ContractError(f"NO_RELEVANT_RELATION review requires relation_rationale: {bvid}")
            producer_rec = {k: record.get(k) for k in PRODUCER_REVIEW_FIELDS}
            producer_rec["saw_ai_proposals_before_review"] = saw_ai
            producer_rec["ai_exposure_scope"] = exposure
            _validate_review(producer_rec, doc, relations)
            resolved.append(producer_rec)
        elif status in {"DRAFT", "PENDING", "UNREVIEWED"}:
            if status == "PENDING":
                pr = record.get("pending_reason")
                if not isinstance(pr, str) or not pr.strip():
                    raise ContractError(f"PENDING review requires non-empty pending_reason: {bvid}")
            pending.append(
                {
                    "review_schema_version": REVIEW_SCHEMA_VERSION,
                    "body_variant_id": bvid,
                    "body_text_sha256": record["body_text_sha256"],
                    "review_status": status,
                    "pending_reason": record.get("pending_reason"),
                    "reviewer_id": record.get("reviewer_id"),
                    "saw_ai_proposals_before_review": record.get("saw_ai_proposals_before_review"),
                }
            )
        else:
            raise ContractError(f"Unsupported review_status {status!r} for {bvid}")

    assert len(resolved) + len(pending) == len(source_records)
    return resolved, pending
