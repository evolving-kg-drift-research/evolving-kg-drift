from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


class ContractError(Exception):
    pass


ASSERTION_STATUSES = ("ASSERTED", "NEGATED", "HEDGED")
_ALLOWED_ASSERTION_SET = frozenset(ASSERTION_STATUSES)


def derive_assertion_status(
    is_negative: Any,
    is_speculative: Any,
    *,
    assertion_status: Any = None,
    context: str = "claim",
) -> str:
    """Deterministically derive Q7 assertion_status from strict Boolean flags."""
    if type(is_negative) is not bool or type(is_speculative) is not bool:
        raise ContractError(
            f"{context} requires strict boolean is_negative and is_speculative flags; "
            f"got is_negative={is_negative!r}, is_speculative={is_speculative!r}."
        )
    if is_negative and is_speculative:
        raise ContractError(f"{context} sets both is_negative=True and is_speculative=True.")
    derived = "NEGATED" if is_negative else ("HEDGED" if is_speculative else "ASSERTED")
    if assertion_status is not None:
        if not isinstance(assertion_status, str) or assertion_status not in _ALLOWED_ASSERTION_SET:
            raise ContractError(f"{context} has invalid assertion_status={assertion_status!r}.")
        if assertion_status != derived:
            raise ContractError(
                f"{context} has contradictory assertion_status={assertion_status!r} for flags "
                f"(is_negative={is_negative}, is_speculative={is_speculative})."
            )
    return derived


def try_derive_assertion_status_from_row(row: dict[str, Any]) -> tuple[str | None, str | None]:
    """Validate Q7 flags on a raw row without coercing missing/null/string values to False."""
    if "is_negative" not in row or "is_speculative" not in row:
        return None, "MISSING_OR_INVALID_ASSERTION_FLAGS"
    is_neg = row["is_negative"]
    is_spec = row["is_speculative"]
    if type(is_neg) is not bool or type(is_spec) is not bool:
        return None, "MISSING_OR_INVALID_ASSERTION_FLAGS"
    explicit = row["assertion_status"] if "assertion_status" in row else None
    try:
        return derive_assertion_status(is_neg, is_spec, assertion_status=explicit), None
    except ContractError:
        return None, "CONTRADICTORY_ASSERTION_STATUS"


@dataclass(frozen=True, init=False)
class ClaimCandidate:
    """A claim candidate proposed by extraction on a specific body variant."""
    claim_id: str
    body_variant_id: str
    subject_mention: str
    relation_name: str
    object_mention: str
    evidence_span_start: int
    evidence_span_end: int
    evidence_text_hash: str
    valid_from_extracted: Optional[str]
    valid_to_extracted: Optional[str]
    is_negative: bool
    is_speculative: bool
    event_stage: Optional[str] = None
    org_role: Optional[str] = None
    role_qualifier: Optional[str] = None
    tenure_cycle_id: Optional[str] = None
    release_edition_key: Optional[str] = None
    announced_at_extracted: Optional[str] = None
    valid_from_inferred: bool = False
    ontology_version: str = ""
    assertion_status: Optional[str] = None

    def __init__(
        self,
        claim_id: str,
        body_variant_id: str = "",
        subject_mention: str = "",
        relation_name: str = "",
        object_mention: str = "",
        evidence_span_start: int = 0,
        evidence_span_end: int = 0,
        evidence_text_hash: str = "",
        valid_from_extracted: Optional[str] = None,
        valid_to_extracted: Optional[str] = None,
        is_negative: bool = False,
        is_speculative: bool = False,
        source_id: Optional[str] = None,
        event_stage: Optional[str] = None,
        org_role: Optional[str] = None,
        role_qualifier: Optional[str] = None,
        tenure_cycle_id: Optional[str] = None,
        release_edition_key: Optional[str] = None,
        announced_at_extracted: Optional[str] = None,
        valid_from_inferred: bool = False,
        ontology_version: str = "",
        assertion_status: Optional[str] = None,
    ):
        bv_id = body_variant_id or source_id or ""
        resolved_assertion = derive_assertion_status(
            is_negative,
            is_speculative,
            assertion_status=assertion_status,
            context=f"ClaimCandidate {claim_id}",
        )
        object.__setattr__(self, "claim_id", claim_id)
        object.__setattr__(self, "body_variant_id", bv_id)
        object.__setattr__(self, "subject_mention", subject_mention)
        object.__setattr__(self, "relation_name", relation_name)
        object.__setattr__(self, "object_mention", object_mention)
        object.__setattr__(self, "evidence_span_start", evidence_span_start)
        object.__setattr__(self, "evidence_span_end", evidence_span_end)
        object.__setattr__(self, "evidence_text_hash", evidence_text_hash)
        object.__setattr__(self, "valid_from_extracted", valid_from_extracted)
        object.__setattr__(self, "valid_to_extracted", valid_to_extracted)
        object.__setattr__(self, "is_negative", is_negative)
        object.__setattr__(self, "is_speculative", is_speculative)
        object.__setattr__(self, "event_stage", event_stage)
        object.__setattr__(self, "org_role", org_role)
        object.__setattr__(self, "role_qualifier", role_qualifier)
        object.__setattr__(self, "tenure_cycle_id", tenure_cycle_id)
        object.__setattr__(self, "release_edition_key", release_edition_key)
        object.__setattr__(self, "announced_at_extracted", announced_at_extracted)
        object.__setattr__(self, "valid_from_inferred", valid_from_inferred)
        object.__setattr__(self, "ontology_version", ontology_version)
        object.__setattr__(self, "assertion_status", resolved_assertion)

        if self.evidence_span_start is None or self.evidence_span_end is None:
            raise ContractError("Evidence span offsets are mandatory to prevent hallucinations.")
        if self.evidence_span_start >= self.evidence_span_end:
            raise ContractError("Evidence span start must be strictly less than end.")
        if not self.evidence_text_hash:
            raise ContractError("Evidence text hash is mandatory.")
        if bool(self.valid_from_inferred) and (
            self.valid_from_extracted is None
            or (isinstance(self.valid_from_extracted, str) and not self.valid_from_extracted.strip())
        ):
            raise ContractError(
                "ClaimCandidate rejects valid_from_inferred=True when valid_from_extracted is missing."
            )

    @property
    def source_id(self) -> str:
        """Deprecated alias: returns body_variant_id for backwards compatibility."""
        return self.body_variant_id


# Backwards compatibility alias
Claim = ClaimCandidate


@dataclass(frozen=True)
class ClaimProvenance:
    """Multi-hop provenance linking a ClaimCandidate to its true source version and retrieval."""
    claim_id: str
    membership_id: str
    source_version_id: str
    retrieval_id: str
    raw_blob_sha256: str
    publisher_source_id: str
    source_url: str


@dataclass(frozen=True)
class FactVersion:
    fact_version_id: str
    logical_fact_id: str

    subject_id: str
    relation_id: str
    object_id: str

    valid_from: Optional[datetime]
    valid_to: Optional[datetime]

    evidence_observed_at: datetime
    ingested_at_real: datetime

    supersedes_version_id: Optional[str]
    revision_type: str

    source_id: str
    source_url: str

    evidence_span_start: int
    evidence_span_end: int
    evidence_text_hash: str

    extractor_version: str = ""
    entity_map_version: str = ""

    confidence: Optional[float] = None
    adjudication_status: Optional[str] = None
    supporting_claim_ids: tuple[str, ...] = ()
    temporal_status: str = "VALID"
    evidence_time_basis: str = ""
    evidence_time_confidence: Optional[float] = None
    evidence_time_source: str = ""
    event_stage: Optional[str] = None
    org_role: Optional[str] = None
    role_qualifier: Optional[str] = None
    tenure_cycle_id: Optional[str] = None
    release_edition_key: Optional[str] = None
    announced_at: Optional[datetime] = None
    valid_from_inferred: bool = False
    ontology_version: str = ""
    logical_fact_id_rule_version: str = "logical_fact_id_v2"
    assertion_status: Optional[str] = None
    accepted_into_kg_at: Optional[datetime] = None
    event_stage_raw: Optional[str] = None
    event_stage_normalized: Optional[str] = None
    has_explicit_named_attestation: Optional[bool] = None

    def __post_init__(self):
        if self.assertion_status is not None and (
            not isinstance(self.assertion_status, str) or self.assertion_status not in _ALLOWED_ASSERTION_SET
        ):
            raise ContractError(f"FactVersion has invalid assertion_status={self.assertion_status!r}.")
        if self.valid_from is not None and (self.valid_from.tzinfo is None or self.valid_from.utcoffset() is None):
            raise ContractError("valid_from must be timezone-aware.")
        if self.valid_to is not None and (self.valid_to.tzinfo is None or self.valid_to.utcoffset() is None):
            raise ContractError("valid_to must be timezone-aware.")
        if self.announced_at is not None and (self.announced_at.tzinfo is None or self.announced_at.utcoffset() is None):
            raise ContractError("announced_at must be timezone-aware.")
        if self.evidence_span_start is None or self.evidence_span_end is None:
            raise ContractError("FactVersion requires evidence span offsets.")
        if self.valid_from is not None and self.valid_to is not None and self.valid_from >= self.valid_to:
            raise ContractError("valid_from must be strictly before valid_to if valid_to is set.")
        if self.evidence_observed_at.tzinfo is None or self.evidence_observed_at.utcoffset() is None:
            raise ContractError("evidence_observed_at must be timezone-aware.")
        if self.ingested_at_real.tzinfo is None or self.ingested_at_real.utcoffset() is None:
            raise ContractError("ingested_at_real must be timezone-aware.")
        if self.evidence_text_hash in ("placeholder_hash", "placeholder", ""):
            raise ContractError("FactVersion rejects fabricated placeholder evidence text hash.")
        if self.evidence_span_start == 0 and self.evidence_span_end == 1 and "placeholder" in self.evidence_text_hash:
            raise ContractError("FactVersion rejects fabricated dummy span [0, 1).")
        if self.valid_from_inferred and self.valid_from is None:
            raise ContractError("FactVersion rejects valid_from_inferred=True when valid_from is None.")


@dataclass(frozen=True)
class EntityMappingVersion:
    """Versioned point-in-time entity resolution mapping."""
    entity_mapping_id: str
    mention: str
    canonical_entity_id: str
    mapping_available_at: datetime
    entity_map_version: str = "v1"
    supersedes_mapping_id: Optional[str] = None
    mapping_basis: str = "catalog"
    mapping_confidence: float = 1.0

    def __post_init__(self):
        if not self.entity_mapping_id.strip():
            raise ContractError("entity_mapping_id must be non-empty.")
        if not self.mention.strip():
            raise ContractError("Entity mapping mention must be non-empty.")
        if not self.canonical_entity_id.strip():
            raise ContractError("canonical_entity_id must be non-empty.")
        if self.mapping_available_at.tzinfo is None or self.mapping_available_at.utcoffset() is None:
            raise ContractError("mapping_available_at must be timezone-aware.")
        if not 0.0 <= self.mapping_confidence <= 1.0:
            raise ContractError("mapping_confidence must be between 0 and 1.")
