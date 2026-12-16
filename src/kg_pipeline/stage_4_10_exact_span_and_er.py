"""Stage 4.10 Exact-Span Grounding, As-of Entity Resolution (INV-02), and Atomic Calendar Snapshot Assignment.

Prevents historical M1 defects:
- ACC-V2-002 / M1-V31-002: exact UTF-8 code-point slice hashing (never whole-body hash).
- M1-04: versioned as-of entity resolution respecting `mapping_available_at <= snapshot_cutoff` (never `v1_mock`).
- M1-05 / ACC-V2-005: fixed outcome-blind calendar cutoffs with atomic timestamp groups.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

ER_RULE_VERSION = "er_rule_v1"

ALLOWED_RELATIONS_V20 = frozenset({
    "is_CEO_of",
    "works_at",
    "developed_by",
    "released_by",
    "integrated_into",
    "acquired_by",
    "version_of",
    "succeeded_by",
    "partners_with",
    "invested_in",
    "based_on",
})

CALENDAR_SCHEDULES: dict[str, list[tuple[str, str, str]]] = {
    "quarterly_6": [
        ("T01", "2025-03-01", "2025-05-31"),
        ("T02", "2025-06-01", "2025-08-31"),
        ("T03", "2025-09-01", "2025-11-30"),
        ("T04", "2025-12-01", "2026-02-28"),
        ("T05", "2026-03-01", "2026-05-31"),
        ("T06", "2026-06-01", "2026-08-31"),
    ],
    "bimonthly_9": [
        ("T01", "2025-03-01", "2025-04-30"),
        ("T02", "2025-05-01", "2025-06-30"),
        ("T03", "2025-07-01", "2025-08-31"),
        ("T04", "2025-09-01", "2025-10-31"),
        ("T05", "2025-11-01", "2025-12-31"),
        ("T06", "2026-01-01", "2026-02-28"),
        ("T07", "2026-03-01", "2026-04-30"),
        ("T08", "2026-05-01", "2026-06-30"),
        ("T09", "2026-07-01", "2026-08-31"),
    ],
}

_STRIP_PREFIXES = (
    "công ty ",
    "tập đoàn ",
    "hãng ",
    "startup ",
    "ông ",
    "bà ",
    "ts. ",
    "gs. ",
)


@dataclass(frozen=True)
class AliasRule:
    surface_norm: str
    canonical_name: str
    entity_type: str
    mapping_available_at: str  # ISO date YYYY-MM-DD (INV-02)
    basis: str


def normalize_surface(name: str) -> str:
    s = unicodedata.normalize("NFC", (name or "").strip())
    s = re.sub(r"\s+", " ", s)
    low = s.casefold()
    for pref in _STRIP_PREFIXES:
        if low.startswith(pref) and len(s) > len(pref) + 1:
            s = s[len(pref) :].strip()
            low = s.casefold()
            break
    return low


def ground_claim_exact_span(
    claim: dict[str, Any],
    body_text: str,
    body_text_sha256: str,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Validate and compute exact Unicode code-point span [start, end) and exact-slice SHA-256."""
    rel = str(claim.get("relation_id") or "").strip()
    subj = str(claim.get("subject") or "").strip()
    obj = str(claim.get("object") or "").strip()
    quote = str(claim.get("evidence_quote") or "")

    if rel not in ALLOWED_RELATIONS_V20:
        return None, {"reason": "INVALID_ONTOLOGY_RELATION", "claim": claim}
    if not subj or not obj:
        return None, {"reason": "EMPTY_ENTITY_NAME", "claim": claim}
    if normalize_surface(subj) == normalize_surface(obj):
        return None, {"reason": "SELF_LOOP_FORBIDDEN", "claim": claim}
    if not quote:
        return None, {"reason": "EMPTY_EVIDENCE_QUOTE", "claim": claim}

    explicit_start = claim.get("evidence_span_start")
    explicit_end = claim.get("evidence_span_end")
    if explicit_start is not None or explicit_end is not None:
        if (
            type(explicit_start) is not int
            or type(explicit_end) is not int
            or explicit_start < 0
            or explicit_end <= explicit_start
            or explicit_end > len(body_text)
        ):
            return None, {"reason": "INVALID_EXPLICIT_SPAN", "claim": claim}
        start, end = explicit_start, explicit_end
        exact_slice = body_text[start:end]
        if exact_slice != quote:
            return None, {"reason": "EXPLICIT_SPAN_TEXT_MISMATCH", "claim": claim}
        exact_hash = hashlib.sha256(exact_slice.encode("utf-8")).hexdigest()
        if claim.get("evidence_text_hash") is not None and claim["evidence_text_hash"] != exact_hash:
            return None, {"reason": "EXPLICIT_SPAN_HASH_MISMATCH", "claim": claim}
    else:
        start = body_text.find(quote)
        if start < 0:
            return None, {"reason": "SPAN_NOT_VERBATIM", "claim": claim}
        end = start + len(quote)
        exact_slice = body_text[start:end]
        exact_hash = hashlib.sha256(exact_slice.encode("utf-8")).hexdigest()
    if exact_hash == body_text_sha256 and len(exact_slice) < len(body_text):
        raise RuntimeError("Hash collision between proper slice and whole body")

    return {
        **claim,
        "evidence_span_start": start,
        "evidence_span_end": end,
        "evidence_text_hash": exact_hash,
        "body_text_sha256": body_text_sha256,
    }, None


def resolve_entity_as_of(
    surface_name: str,
    entity_type: str,
    snapshot_cutoff_day: str,
    alias_registry: list[AliasRule],
) -> dict[str, str]:
    """Resolve an entity deterministically using only alias rules with mapping_available_at <= cutoff (INV-02)."""
    norm = normalize_surface(surface_name)
    for rule in alias_registry:
        if (
            rule.surface_norm == norm
            and rule.entity_type == entity_type
            and rule.mapping_available_at <= snapshot_cutoff_day
        ):
            eid = "ent_" + hashlib.sha256(
                f"{entity_type}|{rule.canonical_name.casefold()}".encode("utf-8")
            ).hexdigest()[:16]
            return {
                "entity_id": eid,
                "canonical_name": rule.canonical_name,
                "entity_type": entity_type,
                "entity_map_version": ER_RULE_VERSION,
                "mapping_basis": rule.basis,
                "mapping_available_at": rule.mapping_available_at,
            }

    canonical = re.sub(r"\s+", " ", unicodedata.normalize("NFC", surface_name.strip()))
    eid = "ent_" + hashlib.sha256(f"{entity_type}|{norm}".encode("utf-8")).hexdigest()[:16]
    return {
        "entity_id": eid,
        "canonical_name": canonical,
        "entity_type": entity_type,
        "entity_map_version": ER_RULE_VERSION,
        "mapping_basis": "deterministic_surface_norm_v1",
        "mapping_available_at": snapshot_cutoff_day,
    }


def assign_calendar_snapshot(
    evidence_observed_day: str,
    schedule_name: str = "quarterly_6",
) -> tuple[str, str] | None:
    """Assign an atomic calendar snapshot (snapshot_id, cutoff_day) strictly within the registered window."""
    if schedule_name not in CALENDAR_SCHEDULES:
        raise ValueError(f"Unknown schedule: {schedule_name}")
    day = (evidence_observed_day or "").strip()[:10]
    if len(day) < 10:
        return None
    for snap_id, start, end in CALENDAR_SCHEDULES[schedule_name]:
        if start <= day <= end:
            return snap_id, end
    return None
