"""Unified Stage 4.6 review source schema, exact span builder, and resolved/pending exporter."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .contracts import ContractError
from .stage_4_6 import _validate_review, modality_evidence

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


def build_modality_review_template(
    *,
    documents: list[dict[str, Any]],
    near_duplicate_pairs: list[dict[str, Any]],
    calibration_bvids: set[str] | None = None,
    twin_threshold: float = 0.9,
) -> list[dict[str, Any]]:
    """Build blank human modality review rows for MODALITY_CANDIDATE, TITLE_SAPO_ONLY, and their >=threshold twins."""
    cal_set = calibration_bvids or set()
    by_bvid = {d["body_variant_id"]: d for d in documents}

    # Build twin adjacency for similarity_score >= twin_threshold
    twins: dict[str, list[dict[str, Any]]] = {}
    for pair in near_duplicate_pairs:
        score = float(pair.get("similarity_score", 0.0))
        if score < twin_threshold:
            continue
        left = str(pair["left_body_variant_id"])
        right = str(pair["right_body_variant_id"])
        twins.setdefault(left, []).append({"twin_body_variant_id": right, "similarity_score": score})
        twins.setdefault(right, []).append({"twin_body_variant_id": left, "similarity_score": score})

    diagnostics: dict[str, dict[str, Any]] = {}
    triggers: dict[str, list[str]] = {}
    for bvid, doc in by_bvid.items():
        ev = modality_evidence(doc["raw_bytes"], doc.get("urls", []))
        diagnostics[bvid] = ev
        reasons: list[str] = []
        if ev.get("status") == "MODALITY_CANDIDATE":
            reasons.append("MODALITY_CANDIDATE")
        if "TITLE_SAPO_ONLY" in (doc.get("quality_flags") or []):
            reasons.append("TITLE_SAPO_ONLY")
        if reasons:
            triggers[bvid] = reasons

    # Pull in >=twin_threshold twins of any triggered body so twin pairs are attested consistently
    selected_bvids = set(triggers.keys())
    for bvid in list(selected_bvids):
        for tp in twins.get(bvid, []):
            twin_id = tp["twin_body_variant_id"]
            if twin_id in by_bvid and twin_id not in selected_bvids:
                selected_bvids.add(twin_id)
                triggers.setdefault(twin_id, []).append("TWIN_OF_CANDIDATE")

    rows: list[dict[str, Any]] = []
    for bvid in sorted(selected_bvids):
        doc = by_bvid[bvid]
        ev = diagnostics[bvid]
        twin_pairs_sorted = sorted(
            twins.get(bvid, []),
            key=lambda x: (-float(x["similarity_score"]), str(x["twin_body_variant_id"])),
        )
        rows.append(
            {
                "review_schema_version": "stage46_modality_review_v1",
                "body_variant_id": bvid,
                "raw_blob_sha256": doc["raw_blob_sha256"],
                "body_text_sha256": doc["body_text_sha256"],
                "body_file": doc.get("body_file"),
                "urls": sorted(set(doc.get("urls") or [])),
                "modality_diagnostic_status": ev.get("status"),
                "trigger_reasons": triggers[bvid],
                "content_selector": ev.get("content_selector"),
                "content_text_len": ev.get("content_text_len"),
                "substantive_p_count": ev.get("substantive_p_count"),
                "media_count": ev.get("media_count"),
                "twin_body_variant_ids": sorted({tp["twin_body_variant_id"] for tp in twin_pairs_sorted}),
                "twin_pairs": twin_pairs_sorted,
                "in_calibration_60": bvid in cal_set,
                "reviewer_id": None,
                "dom_locator": None,
                "is_non_text_primary_media": None,
                "reason": None,
                "saw_ai_proposals_before_review": None,
                "ai_exposure_scope": None,
            }
        )
    return rows


def load_workspace_modality_inputs(
    *,
    workspace: Path,
    s44_run_id: str,
    s45_run_id: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load locked Stage 4.4 raw/body records and Stage 4.5 near-duplicate pairs."""
    import pyarrow.parquet as pq

    s44_dir = workspace / "runs" / s44_run_id
    s45_dir = workspace / "runs" / s45_run_id
    mems = pq.read_table(s44_dir / "tables" / "document_memberships.parquet").to_pylist()
    bvs = {
        r["body_variant_id"]: r
        for r in pq.read_table(s44_dir / "tables" / "body_variants.parquet").to_pylist()
    }
    raw_inv = {
        r["raw_blob_sha256"]: r
        for r in pq.read_table(s44_dir / "tables" / "raw_inventory.parquet").to_pylist()
    }
    rets = {
        r["retrieval_id"]: r
        for r in pq.read_table(s44_dir / "tables" / "retrievals.parquet").to_pylist()
    }
    near_dups = pq.read_table(
        s45_dir / "tables" / "near_duplicate_candidates.parquet"
    ).to_pylist()

    grouped: dict[str, dict[str, Any]] = {}
    for m in sorted(mems, key=lambda x: x["membership_id"]):
        bvid = m["body_variant_id"]
        bv = bvs[bvid]
        ri = raw_inv[m["raw_blob_sha256"]]
        raw_rel = ri.get("relative_path") or ri.get("raw_relative_path") or ri.get("file_path")
        raw_bytes = (workspace / raw_rel).read_bytes()
        urls: list[str] = []
        for rid in json.loads(m.get("retrieval_ids_json") or "[]"):
            r = rets.get(rid)
            if not r:
                continue
            for key in ("final_url", "requested_url"):
                if r.get(key):
                    urls.append(str(r[key]))
        if bvid not in grouped:
            grouped[bvid] = {
                "body_variant_id": bvid,
                "raw_blob_sha256": m["raw_blob_sha256"],
                "raw_bytes": raw_bytes,
                "body_text_sha256": bv["body_text_sha256"],
                "body_file": f"runs/{s44_run_id}/{bv['body_blob_relative_path']}",
                "quality_flags": json.loads(bv.get("quality_flags_json") or "[]"),
                "urls": list(urls),
            }
        else:
            grouped[bvid]["urls"].extend(urls)

    return list(grouped.values()), near_dups


def check_modality_review_template(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate modality review completeness and twin consistency; report exact failing pairs."""
    by_bvid: dict[str, dict[str, Any]] = {}
    for row in rows:
        bvid = str(row["body_variant_id"])
        by_bvid[bvid] = row

    incomplete_rows: list[dict[str, Any]] = []
    for bvid in sorted(by_bvid):
        row = by_bvid[bvid]
        missing: list[str] = []
        if not isinstance(row.get("reviewer_id"), str) or not row["reviewer_id"].strip():
            missing.append("reviewer_id")
        if not isinstance(row.get("dom_locator"), str) or not row["dom_locator"].strip():
            missing.append("dom_locator")
        if type(row.get("is_non_text_primary_media")) is not bool:
            missing.append("is_non_text_primary_media")
        if not isinstance(row.get("reason"), str) or not row["reason"].strip():
            missing.append("reason")
        saw_ai = row.get("saw_ai_proposals_before_review")
        if type(saw_ai) is not bool:
            missing.append("saw_ai_proposals_before_review")
        elif saw_ai and (
            not isinstance(row.get("ai_exposure_scope"), str) or not row["ai_exposure_scope"].strip()
        ):
            missing.append("ai_exposure_scope")
        if missing:
            incomplete_rows.append({"body_variant_id": bvid, "missing_or_invalid_fields": missing})

    seen_pairs: set[tuple[str, str]] = set()
    conflicting_twin_pairs: list[dict[str, Any]] = []
    one_sided_twin_pairs: list[dict[str, Any]] = []
    for bvid in sorted(by_bvid):
        row = by_bvid[bvid]
        for twin_id in row.get("twin_body_variant_ids") or []:
            pair = (min(bvid, str(twin_id)), max(bvid, str(twin_id)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            left_row = by_bvid.get(pair[0])
            right_row = by_bvid.get(pair[1])
            left_val = left_row.get("is_non_text_primary_media") if left_row else None
            right_val = right_row.get("is_non_text_primary_media") if right_row else None
            left_is_bool = type(left_val) is bool
            right_is_bool = type(right_val) is bool
            if left_is_bool != right_is_bool:
                one_sided_twin_pairs.append(
                    {
                        "left_body_variant_id": pair[0],
                        "right_body_variant_id": pair[1],
                        "left_value": left_val,
                        "right_value": right_val,
                    }
                )
            elif left_is_bool and right_is_bool and left_val != right_val:
                conflicting_twin_pairs.append(
                    {
                        "left_body_variant_id": pair[0],
                        "right_body_variant_id": pair[1],
                        "left_value": left_val,
                        "right_value": right_val,
                    }
                )

    passed = not incomplete_rows and not conflicting_twin_pairs and not one_sided_twin_pairs
    return {
        "status": "PASS" if passed else "FAIL",
        "total_rows": len(rows),
        "incomplete_count": len(incomplete_rows),
        "conflicting_twin_count": len(conflicting_twin_pairs),
        "one_sided_twin_count": len(one_sided_twin_pairs),
        "conflicting_twin_pairs": conflicting_twin_pairs,
        "one_sided_twin_pairs": one_sided_twin_pairs,
        "incomplete_rows": incomplete_rows,
    }
