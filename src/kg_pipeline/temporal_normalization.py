"""Stage 4.10 deterministic temporal normalization and provenance verification (C3 Q2(a))."""

from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from .acceptance_contract import PublicContractError, utc_timestamp
from .acceptance_temporal import observed_at as verify_observation_clock
from .contracts import (
    CONTRACT_VERSION,
    ContractError,
    validate_foreign_keys,
    validate_rows,
)
from .hashing import sha256_file, sha256_json, sha256_text, utc_now_iso
from .rebuild_artifacts import RebuildBlocked
from .storage import write_json_immutable, write_parquet_immutable
from temporal.evidence_time import (
    BASIS_UNVERIFIED,
    STAGE_410_RULE_VERSION,
    parse_aware,
)
from temporal.schema import ASSERTION_STATUSES, try_derive_assertion_status_from_row

AUDIT_CSV_FIELDS = (
    "run_id",
    "claim_id",
    "temporal_eligible",
    "evidence_observed_at",
    "evidence_time_basis",
    "evidence_time_confidence",
    "temporal_reason_code",
    "winning_provenance_id",
    "source_version_id",
    "retrieval_id",
    "proof_id",
    "proof_path",
    "proof_sha256",
    "body_sha256",
    "candidate_provenance_count",
    "verified_candidate_count",
    "temporal_rule_version",
    "temporal_policy_sha256",
    "input_claims_sha256",
)

NON_EVIDENCE_BASES = frozenset({
    BASIS_UNVERIFIED,
    "published_at_declared",
    "event_date",
    "replay_request_time",
    "retrieved_at_real",
})

_SHA256_RE = re.compile(r"[0-9a-f]{64}")


def _non_empty_str(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def validate_temporal_policy(policy: Mapping[str, Any]) -> tuple[set[str], dict[str, float], str, str]:
    """Validate explicit Stage 4.10 temporal policy; fail closed on missing confidence rules."""
    if not isinstance(policy, Mapping):
        raise ContractError("temporal_policy must be a mapping")
    allowed = policy.get("allowed_observation_bases")
    if not isinstance(allowed, list) or not allowed or any(not _non_empty_str(b) for b in allowed):
        raise ContractError("temporal_policy.allowed_observation_bases must be a non-empty list of strings")
    allowed_set = {str(b).strip() for b in allowed}
    overlap = allowed_set & NON_EVIDENCE_BASES
    if overlap:
        raise ContractError(f"Non-evidence basis cannot be allowed in Stage 4.10 policy: {sorted(overlap)}")

    conf_map_raw = policy.get("confidence_by_basis")
    if not isinstance(conf_map_raw, Mapping):
        raise ContractError("temporal_policy.confidence_by_basis is required (no hardcoded fallback constant)")
    confidence_by_basis: dict[str, float] = {}
    for basis in sorted(allowed_set):
        val = conf_map_raw.get(basis)
        if type(val) not in {int, float} or not math.isfinite(float(val)) or not (0.0 <= float(val) <= 1.0):
            raise ContractError(
                f"temporal_policy.confidence_by_basis missing valid confidence in [0.0, 1.0] for {basis!r}"
            )
        confidence_by_basis[basis] = float(val)

    rule_version = _non_empty_str(policy.get("rule_version")) or STAGE_410_RULE_VERSION
    return allowed_set, confidence_by_basis, rule_version, sha256_json(dict(policy))


def _canonical_optional_utc(value: Any, *, field: str, claim_id: str) -> str | None:
    if value is None:
        return None
    text = _non_empty_str(value)
    if text is None:
        return None
    parsed = parse_aware(text)
    if parsed is None:
        raise ContractError(f"Claim {claim_id} field {field} requires timezone-aware ISO timestamp, got {value!r}")
    return utc_timestamp(parsed)


def _resolve_claim_assertion_status(claim: Mapping[str, Any], claim_id: str) -> str:
    astat, error = try_derive_assertion_status_from_row(dict(claim))
    if error is not None or astat not in ASSERTION_STATUSES:
        raise ContractError(f"Claim {claim_id} invalid assertion_status flags: {error or astat}")
    return astat


def _verify_proof_file_payload(
    proof: Mapping[str, Any],
    *,
    proof_path: Path,
    expected_sv_id: str,
    expected_body_sha: str,
    expected_url: str,
    expected_observed: str,
    expected_basis: str,
) -> None:
    if not proof_path.is_file():
        raise RebuildBlocked(f"Missing observation proof file: {proof_path}")
    actual_sha = sha256_file(proof_path)
    if actual_sha != proof.get("proof_sha256"):
        raise RebuildBlocked(
            f"Observation proof proof_sha256 mismatch for {proof_path}: "
            f"expected {proof.get('proof_sha256')!r}, got {actual_sha!r}"
        )
    if proof_path.suffix.lower() == ".json":
        payload = json.loads(proof_path.read_text(encoding="utf-8"))
        if not isinstance(payload, Mapping):
            raise RebuildBlocked(f"Proof JSON payload must be an object: {proof_path}")
        if payload.get("body_sha256") != expected_body_sha:
            raise RebuildBlocked(f"Proof file body_sha256 mismatch in {proof_path}")
        if payload.get("original_url") != expected_url:
            raise RebuildBlocked(f"Proof file original_url mismatch in {proof_path}")
        if payload.get("basis") != expected_basis:
            raise RebuildBlocked(f"Proof file basis mismatch in {proof_path}")
        file_sv = _non_empty_str(payload.get("source_version_id")) or _non_empty_str(payload.get("content_version_id"))
        if file_sv != expected_sv_id:
            raise RebuildBlocked(f"Proof file source/content version mismatch in {proof_path}")
        try:
            file_obs = utc_timestamp(payload.get("observed_at"))
        except Exception as exc:
            raise RebuildBlocked(f"Proof file observed_at invalid in {proof_path}: {exc}") from exc
        if file_obs != expected_observed:
            raise RebuildBlocked(f"Proof file observed_at mismatch in {proof_path}")


def _index_verified_proofs(
    observation_proofs: Iterable[Mapping[str, Any]],
    source_versions_by_id: Mapping[str, Mapping[str, Any]],
    *,
    allowed_bases: set[str],
) -> tuple[dict[str, list[dict[str, Any]]], set[str]]:
    proofs_by_sv: dict[str, list[dict[str, Any]]] = {}
    verified_urls: set[str] = set()
    clock_policy = {"observation_basis": sorted(allowed_bases)}

    for idx, raw_proof in enumerate(observation_proofs):
        proof = dict(raw_proof)
        sv_id = _non_empty_str(proof.get("source_version_id")) or _non_empty_str(proof.get("content_version_id"))
        if sv_id is None or sv_id not in source_versions_by_id:
            raise RebuildBlocked(
                f"observation_proofs[{idx}] references unknown or mismatched source_version_id {sv_id!r}"
            )
        content_vid = _non_empty_str(proof.get("content_version_id"))
        if content_vid is not None and content_vid != sv_id:
            raise RebuildBlocked(
                f"observation_proofs[{idx}] conflicting source_version_id={sv_id!r} vs content_version_id={content_vid!r}"
            )
        sv = source_versions_by_id[sv_id]
        sv_url = _non_empty_str(sv.get("source_url"))
        if sv_url is None or proof.get("original_url") != sv_url:
            raise RebuildBlocked(
                f"observation_proofs[{idx}] original_url={proof.get('original_url')!r} differs from "
                f"source_version {sv_id!r} source_url={sv_url!r}"
            )
        sv_body_sha = _non_empty_str(sv.get("body_sha256"))
        if sv_body_sha is None or not _SHA256_RE.fullmatch(sv_body_sha):
            raise RebuildBlocked(f"Source version {sv_id!r} is missing valid body_sha256")
        if proof.get("body_sha256") != sv_body_sha:
            raise RebuildBlocked(
                f"observation_proofs[{idx}] body_sha256 mismatch for URL {sv_url}: "
                f"expected {sv_body_sha!r}, got {proof.get('body_sha256')!r}"
            )
        if isinstance(sv.get("clean_text"), str) and sha256_text(sv["clean_text"]) != sv_body_sha:
            raise RebuildBlocked(f"Source version {sv_id!r} clean_text does not match body_sha256")

        proof_path_str = _non_empty_str(proof.get("proof_path")) or _non_empty_str(proof.get("proof_ref"))
        proof_sha = _non_empty_str(proof.get("proof_sha256"))
        if proof_path_str is None or proof_sha is None:
            raise RebuildBlocked(f"observation_proofs[{idx}] requires explicit proof_path/proof_ref and proof_sha256")

        proof_for_clock = {
            **proof,
            "proof_ref": proof_path_str,
            "content_version_id": sv_id,
        }
        try:
            canonical_obs = verify_observation_clock(proof_for_clock, body_sha256=sv_body_sha, policy=clock_policy)
        except PublicContractError as exc:
            raise RebuildBlocked(str(exc)) from exc
        replay_req = _non_empty_str(proof.get("replay_requested_at"))
        if replay_req is not None:
            replay_dt = parse_aware(replay_req)
            if replay_dt is None:
                raise RebuildBlocked(f"observation_proofs[{idx}] naive replay_requested_at is invalid")
            if utc_timestamp(replay_dt) == canonical_obs and proof.get("basis") not in allowed_bases:
                raise RebuildBlocked(f"observation_proofs[{idx}] replay request timestamp cannot substitute capture time")

        _verify_proof_file_payload(
            proof,
            proof_path=Path(proof_path_str),
            expected_sv_id=sv_id,
            expected_body_sha=sv_body_sha,
            expected_url=sv_url,
            expected_observed=canonical_obs,
            expected_basis=str(proof["basis"]),
        )

        normalized = {
            "proof_id": _non_empty_str(proof.get("proof_id")) or sha256_json(proof)[:16],
            "proof_path": proof_path_str,
            "proof_sha256": proof_sha,
            "source_version_id": sv_id,
            "original_url": sv_url,
            "body_sha256": sv_body_sha,
            "basis": str(proof["basis"]),
            "observed_at": canonical_obs,
        }
        proofs_by_sv.setdefault(sv_id, []).append(normalized)
        verified_urls.add(sv_url)

    return proofs_by_sv, verified_urls


def _verify_claim_presence_in_source_version(
    claim: Mapping[str, Any],
    sv: Mapping[str, Any],
    *,
    claim_id: str,
) -> tuple[bool, str | None]:
    """Require accessible verified version text, valid offsets, and exact span hash match."""
    sv_bv = _non_empty_str(sv.get("body_variant_id"))
    claim_bv = _non_empty_str(claim.get("body_variant_id"))
    if sv_bv is not None and claim_bv is not None and sv_bv != claim_bv:
        return False, "CLAIM_ABSENT_IN_VERIFIED_CAPTURE"

    clean_text = sv.get("clean_text")
    if not isinstance(clean_text, str) or not clean_text:
        return False, "CLEAN_TEXT_UNAVAILABLE"

    sv_body_sha = _non_empty_str(sv.get("body_sha256"))
    if sv_body_sha is None or not _SHA256_RE.fullmatch(sv_body_sha):
        raise RebuildBlocked(f"Source version {sv.get('source_version_id')} missing valid body_sha256")
    if sha256_text(clean_text) != sv_body_sha:
        raise RebuildBlocked(f"Source version {sv.get('source_version_id')} clean_text does not match body_sha256")

    expected_span_hash = _non_empty_str(claim.get("evidence_text_hash"))
    if expected_span_hash is None or not _SHA256_RE.fullmatch(expected_span_hash):
        return False, "MISSING_EVIDENCE_TEXT_HASH"

    start = claim.get("evidence_span_start")
    end = claim.get("evidence_span_end")
    if type(start) is not int or type(end) is not int or start < 0 or end <= start or end > len(clean_text):
        return False, "INVALID_EVIDENCE_SPAN"
    if sha256_text(clean_text[start:end]) != expected_span_hash:
        return False, "EVIDENCE_SPAN_HASH_MISMATCH"
    return True, None


def _unverified_reason_for_claim(
    claim: Mapping[str, Any],
    prov_rows: list[dict[str, Any]],
    source_versions_by_id: Mapping[str, Mapping[str, Any]],
    verified_urls: set[str],
    *,
    presence_failures: list[str] | None = None,
) -> tuple[str, dict[str, Any] | None, str | None, str | None]:
    if not prov_rows:
        return "NO_CLAIM_PROVENANCE", None, None, None
    sorted_provs = sorted(
        prov_rows,
        key=lambda r: (str(r.get("retrieval_id") or ""), str(r.get("provenance_id") or "")),
    )
    primary = sorted_provs[0]
    sv_id = _non_empty_str(primary.get("source_version_id"))
    sv = source_versions_by_id.get(sv_id) if sv_id else None
    body_sha = _non_empty_str(sv.get("body_sha256")) if sv else None
    source_url = _non_empty_str(primary.get("source_url")) or (_non_empty_str(sv.get("source_url")) if sv else None)

    if presence_failures:
        return presence_failures[0], primary, body_sha, source_url

    for prov in sorted_provs:
        url = _non_empty_str(prov.get("source_url"))
        if url is not None and url in verified_urls:
            return "CLAIM_ABSENT_IN_VERIFIED_CAPTURE", primary, body_sha, source_url

    linked_svs = [
        source_versions_by_id[str(p["source_version_id"])]
        for p in sorted_provs
        if _non_empty_str(p.get("source_version_id")) in source_versions_by_id
    ]
    if any(_non_empty_str(sv_item.get("published_at_declared")) for sv_item in linked_svs):
        return "DECLARED_DATE_ONLY_UNVERIFIED", primary, body_sha, source_url
    if any(_non_empty_str(sv_item.get("replay_requested_at")) for sv_item in linked_svs):
        return "REPLAY_REQUEST_TIME_NOT_EVIDENCE", primary, body_sha, source_url
    if _non_empty_str(claim.get("valid_from_extracted")) is not None:
        return "EVENT_DATE_ONLY_UNVERIFIED", primary, body_sha, source_url
    if any(_non_empty_str(sv_item.get("retrieved_at_real")) for sv_item in linked_svs):
        return "RETRIEVED_AT_REAL_NOT_EVIDENCE", primary, body_sha, source_url
    return "NO_OBSERVATION_PROOF", primary, body_sha, source_url


def run_stage410_temporal_normalization(
    run_dir: Path,
    *,
    run_id: str,
    claims: Iterable[Mapping[str, Any]],
    claim_provenance: Iterable[Mapping[str, Any]],
    source_versions: Iterable[Mapping[str, Any]],
    observation_proofs: Iterable[Mapping[str, Any]],
    temporal_policy: Mapping[str, Any],
) -> dict[str, Any]:
    """Normalize claims into Stage 4.10 Q2(a) Parquet + CSV artifacts fail-closed."""
    run_id_clean = _non_empty_str(run_id)
    if run_id_clean is None:
        raise ContractError("run_id must be a non-empty string")
    allowed_bases, confidence_by_basis, rule_version, policy_sha256 = validate_temporal_policy(temporal_policy)

    claims_list = sorted((dict(c) for c in claims), key=lambda r: str(r.get("claim_id") or ""))
    prov_list = sorted(
        (dict(p) for p in claim_provenance),
        key=lambda r: (str(r.get("claim_id") or ""), str(r.get("retrieval_id") or ""), str(r.get("provenance_id") or "")),
    )
    sv_list = sorted((dict(sv) for sv in source_versions), key=lambda r: str(r.get("source_version_id") or ""))

    seen_claim_ids: set[str] = set()
    for claim in claims_list:
        cid = _non_empty_str(claim.get("claim_id"))
        if cid is None or cid in seen_claim_ids:
            raise ContractError(f"Duplicate or missing claim_id in Stage 4.10 input: {cid!r}")
        seen_claim_ids.add(cid)

    source_versions_by_id: dict[str, dict[str, Any]] = {}
    for sv in sv_list:
        sv_id = _non_empty_str(sv.get("source_version_id"))
        if sv_id is None or sv_id in source_versions_by_id:
            raise ContractError(f"Duplicate or missing source_version_id: {sv_id!r}")
        source_versions_by_id[sv_id] = sv

    provenance_by_claim: dict[str, list[dict[str, Any]]] = {}
    for prov in prov_list:
        cid = _non_empty_str(prov.get("claim_id"))
        sv_id = _non_empty_str(prov.get("source_version_id"))
        if cid is None or sv_id is None:
            raise ContractError("claim_provenance row missing claim_id or source_version_id")
        if sv_id not in source_versions_by_id:
            raise ContractError(f"claim_provenance for {cid} references unknown source_version_id {sv_id!r}")
        provenance_by_claim.setdefault(cid, []).append(prov)

    proofs_by_sv, verified_urls = _index_verified_proofs(
        observation_proofs,
        source_versions_by_id,
        allowed_bases=allowed_bases,
    )

    input_claims_sha256 = sha256_json({
        "claims": claims_list,
        "claim_provenance": prov_list,
        "source_versions": sv_list,
    })

    ct_rows: list[dict[str, Any]] = []
    etp_rows: list[dict[str, Any]] = []
    reason_counts: Counter[str] = Counter()

    for claim in claims_list:
        cid = str(claim["claim_id"])
        bv_id = _non_empty_str(claim.get("body_variant_id"))
        if bv_id is None:
            raise ContractError(f"Claim {cid} missing body_variant_id")
        valid_from_inferred = claim.get("valid_from_inferred")
        if type(valid_from_inferred) is not bool:
            raise ContractError(f"Claim {cid} valid_from_inferred must be boolean")
        valid_from = _canonical_optional_utc(claim.get("valid_from_extracted"), field="valid_from_extracted", claim_id=cid)
        if valid_from_inferred and valid_from is None:
            raise ContractError(f"Claim {cid} has valid_from_inferred=True with null valid_from_extracted")
        valid_to = _canonical_optional_utc(claim.get("valid_to_extracted"), field="valid_to_extracted", claim_id=cid)
        assertion_status = _resolve_claim_assertion_status(claim, cid)

        prov_rows = provenance_by_claim.get(cid, [])
        verified_candidates: list[tuple[datetime, str, str, str, dict[str, Any], dict[str, Any]]] = []
        presence_failures: list[str] = []
        for prov in prov_rows:
            sv_id = str(prov["source_version_id"])
            sv = source_versions_by_id[sv_id]
            for proof in sorted(proofs_by_sv.get(sv_id, ()), key=lambda p: p["proof_id"]):
                present, fail_reason = _verify_claim_presence_in_source_version(claim, sv, claim_id=cid)
                if not present:
                    if fail_reason is not None:
                        presence_failures.append(fail_reason)
                    continue
                obs_dt = datetime.fromisoformat(proof["observed_at"])
                verified_candidates.append((
                    obs_dt,
                    str(prov.get("retrieval_id") or ""),
                    str(prov["provenance_id"]),
                    proof["proof_id"],
                    prov,
                    proof,
                ))

        if verified_candidates:
            verified_candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
            _, ret_id, winning_prov_id, proof_id, winning_prov, winning_proof = verified_candidates[0]
            obs_str = winning_proof["observed_at"]
            basis = winning_proof["basis"]
            conf = confidence_by_basis[basis]
            eligible = True
            reason_code = "VERIFIED_OBSERVATION_TIME"
            sv_id = winning_proof["source_version_id"]
            source_url = winning_proof["original_url"]
            body_sha = winning_proof["body_sha256"]
            proof_path = winning_proof["proof_path"]
            proof_sha = winning_proof["proof_sha256"]
        else:
            reason_code, primary_prov, primary_body_sha, primary_url = _unverified_reason_for_claim(
                claim,
                prov_rows,
                source_versions_by_id,
                verified_urls,
                presence_failures=presence_failures,
            )
            obs_str = None
            basis = BASIS_UNVERIFIED
            conf = None
            eligible = False
            winning_prov_id = str(primary_prov["provenance_id"]) if primary_prov else None
            sv_id = str(primary_prov["source_version_id"]) if primary_prov else None
            ret_id = _non_empty_str(primary_prov.get("retrieval_id")) if primary_prov else None
            source_url = primary_url
            body_sha = primary_body_sha
            proof_id = None
            proof_path = None
            proof_sha = None

        reason_counts[reason_code] += 1
        ct_rows.append({
            "schema_version": CONTRACT_VERSION,
            "run_id": run_id_clean,
            "claim_id": cid,
            "body_variant_id": bv_id,
            "provenance_id": winning_prov_id,
            "source_version_id": sv_id,
            "retrieval_id": ret_id,
            "source_url": source_url,
            "body_sha256": body_sha,
            "valid_from": valid_from,
            "valid_from_inferred": valid_from_inferred,
            "valid_to": valid_to,
            "assertion_status": assertion_status,
            "evidence_observed_at": obs_str,
            "evidence_time_basis": basis,
            "evidence_time_confidence": conf,
            "temporal_eligible": eligible,
            "temporal_reason_code": reason_code,
            "evidence_time_inferred": False,
            "proof_ref": proof_path,
            "temporal_rule_version": rule_version,
            "temporal_policy_sha256": policy_sha256,
            "input_claims_sha256": input_claims_sha256,
        })
        etp_rows.append({
            "schema_version": CONTRACT_VERSION,
            "run_id": run_id_clean,
            "claim_id": cid,
            "winning_provenance_id": winning_prov_id,
            "source_version_id": sv_id,
            "retrieval_id": ret_id,
            "proof_id": proof_id,
            "proof_path": proof_path,
            "proof_sha256": proof_sha,
            "observed_at": obs_str,
            "body_sha256": body_sha,
            "basis": basis,
            "confidence": conf,
            "temporal_eligible": eligible,
            "reason_code": reason_code,
            "candidate_provenance_count": len(prov_rows),
            "verified_candidate_count": len(verified_candidates),
            "rule_version": rule_version,
            "policy_sha256": policy_sha256,
            "input_claims_sha256": input_claims_sha256,
        })

    validate_rows("claims_temporal", ct_rows)
    validate_rows("evidence_time_provenance", etp_rows)
    fk_errors = validate_foreign_keys({
        "claims_temporal": ct_rows,
        "evidence_time_provenance": etp_rows,
    })
    if fk_errors:
        raise ContractError(f"Stage 4.10 foreign key violation: {fk_errors}")

    run_dir.mkdir(parents=True, exist_ok=True)
    ct_path = run_dir / "claims_temporal.parquet"
    etp_path = run_dir / "evidence_time_provenance.parquet"
    audit_csv_path = run_dir / "temporal_extraction_audit.csv"
    manifest_path = run_dir / "temporal_normalization_manifest.json"

    write_parquet_immutable(ct_path, "claims_temporal", ct_rows)
    write_parquet_immutable(etp_path, "evidence_time_provenance", etp_rows)

    with audit_csv_path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=AUDIT_CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for ct, etp in zip(ct_rows, etp_rows, strict=True):
            writer.writerow({
                "run_id": run_id_clean,
                "claim_id": ct["claim_id"],
                "temporal_eligible": "true" if ct["temporal_eligible"] else "false",
                "evidence_observed_at": ct["evidence_observed_at"] or "",
                "evidence_time_basis": ct["evidence_time_basis"],
                "evidence_time_confidence": "" if ct["evidence_time_confidence"] is None else f"{ct['evidence_time_confidence']:.6f}",
                "temporal_reason_code": ct["temporal_reason_code"],
                "winning_provenance_id": etp["winning_provenance_id"] or "",
                "source_version_id": etp["source_version_id"] or "",
                "retrieval_id": etp["retrieval_id"] or "",
                "proof_id": etp["proof_id"] or "",
                "proof_path": etp["proof_path"] or "",
                "proof_sha256": etp["proof_sha256"] or "",
                "body_sha256": etp["body_sha256"] or "",
                "candidate_provenance_count": str(etp["candidate_provenance_count"]),
                "verified_candidate_count": str(etp["verified_candidate_count"]),
                "temporal_rule_version": rule_version,
                "temporal_policy_sha256": policy_sha256,
                "input_claims_sha256": input_claims_sha256,
            })

    verified_count = sum(1 for row in ct_rows if row["temporal_eligible"])
    unverified_count = len(ct_rows) - verified_count
    unverified_by_reason = {
        reason: count for reason, count in sorted(reason_counts.items()) if reason != "VERIFIED_OBSERVATION_TIME"
    }
    semantic_manifest = {
        "stage": "4.10",
        "rule_version": rule_version,
        "run_id": run_id_clean,
        "temporal_policy_sha256": policy_sha256,
        "input_claims_sha256": input_claims_sha256,
        "input_claim_count": len(claims_list),
        "verified_claim_count": verified_count,
        "unverified_claim_count": unverified_count,
        "unverified_by_reason": unverified_by_reason,
        "artifacts": {
            "claims_temporal.parquet": {"sha256": sha256_file(ct_path), "row_count": len(ct_rows)},
            "evidence_time_provenance.parquet": {"sha256": sha256_file(etp_path), "row_count": len(etp_rows)},
            "temporal_extraction_audit.csv": {"sha256": sha256_file(audit_csv_path), "row_count": len(ct_rows)},
        },
    }
    manifest_payload = {
        **semantic_manifest,
        "created_at_real": utc_now_iso(),
        "semantic_sha256": sha256_json(semantic_manifest),
    }
    write_json_immutable(manifest_path, manifest_payload)
    return semantic_manifest


def verify_stage410_artifacts(
    run_dir: Path,
    *,
    claims: Iterable[Mapping[str, Any]] | None = None,
    source_versions: Iterable[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Verify hash bindings, 1-to-1 conservation, and claim-to-version proof integrity."""
    if (claims is None) != (source_versions is None):
        raise RebuildBlocked("verify_stage410_artifacts requires both claims and source_versions when auditing source bindings")
    claims_by_id: dict[str, Mapping[str, Any]] | None = None
    sv_by_id: dict[str, Mapping[str, Any]] | None = None
    if claims is not None and source_versions is not None:
        claims_by_id = {}
        for item in claims:
            item_cid = _non_empty_str(item.get("claim_id"))
            if item_cid is None or item_cid in claims_by_id:
                raise RebuildBlocked(f"Duplicate or missing claim_id in reference claims: {item_cid!r}")
            claims_by_id[item_cid] = item
        sv_by_id = {}
        for item in source_versions:
            item_sv = _non_empty_str(item.get("source_version_id"))
            if item_sv is None or item_sv in sv_by_id:
                raise RebuildBlocked(f"Duplicate or missing source_version_id in reference source_versions: {item_sv!r}")
            sv_by_id[item_sv] = item

    manifest_path = run_dir / "temporal_normalization_manifest.json"
    if not manifest_path.is_file():
        raise RebuildBlocked(f"Missing Stage 4.10 manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    semantic = {k: v for k, v in manifest.items() if k not in {"created_at_real", "semantic_sha256"}}
    if manifest.get("semantic_sha256") != sha256_json(semantic):
        raise RebuildBlocked("Stage 4.10 manifest semantic_sha256 mismatch")

    expected_artifacts = manifest.get("artifacts")
    required_files = ("claims_temporal.parquet", "evidence_time_provenance.parquet", "temporal_extraction_audit.csv")
    if not isinstance(expected_artifacts, dict) or set(expected_artifacts) != set(required_files):
        raise RebuildBlocked("Stage 4.10 manifest missing required output artifact entries")
    for fname in required_files:
        fpath = run_dir / fname
        if not fpath.is_file():
            raise RebuildBlocked(f"Missing Stage 4.10 output artifact: {fpath}")
        if sha256_file(fpath) != expected_artifacts[fname].get("sha256"):
            raise RebuildBlocked(f"Artifact SHA-256 mismatch for {fpath}")

    ct_rows = pq.read_table(run_dir / "claims_temporal.parquet").to_pylist()
    etp_rows = pq.read_table(run_dir / "evidence_time_provenance.parquet").to_pylist()
    validate_rows("claims_temporal", ct_rows)
    validate_rows("evidence_time_provenance", etp_rows)
    fk_errors = validate_foreign_keys({"claims_temporal": ct_rows, "evidence_time_provenance": etp_rows})
    if fk_errors:
        raise RebuildBlocked(f"Stage 4.10 foreign key violation: {fk_errors}")

    with (run_dir / "temporal_extraction_audit.csv").open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != AUDIT_CSV_FIELDS:
            raise RebuildBlocked("temporal_extraction_audit.csv header mismatch")
        csv_rows = list(reader)

    if not (len(ct_rows) == len(etp_rows) == len(csv_rows) == manifest.get("input_claim_count")):
        raise RebuildBlocked("Stage 4.10 1-to-1 claim count conservation violated")

    ct_by_id = {row["claim_id"]: row for row in ct_rows}
    etp_by_id = {row["claim_id"]: row for row in etp_rows}
    csv_by_id = {row["claim_id"]: row for row in csv_rows}
    if set(ct_by_id) != set(etp_by_id) or set(ct_by_id) != set(csv_by_id):
        raise RebuildBlocked("Stage 4.10 claim_id sets disagree across outputs")

    run_id = manifest["run_id"]
    policy_sha = manifest["temporal_policy_sha256"]
    input_sha = manifest["input_claims_sha256"]
    rule_ver = manifest["rule_version"]

    for cid, ct in ct_by_id.items():
        etp = etp_by_id[cid]
        csv_row = csv_by_id[cid]
        if (
            ct["run_id"] != run_id
            or etp["run_id"] != run_id
            or csv_row["run_id"] != run_id
            or ct["temporal_policy_sha256"] != policy_sha
            or etp["policy_sha256"] != policy_sha
            or csv_row["temporal_policy_sha256"] != policy_sha
            or ct["input_claims_sha256"] != input_sha
            or etp["input_claims_sha256"] != input_sha
            or csv_row["input_claims_sha256"] != input_sha
            or ct["temporal_rule_version"] != rule_ver
            or etp["rule_version"] != rule_ver
            or csv_row["temporal_rule_version"] != rule_ver
        ):
            raise RebuildBlocked(f"Binding hash/version mismatch on claim {cid}")

        if (
            ct["evidence_observed_at"] != etp["observed_at"]
            or ct["evidence_time_basis"] != etp["basis"]
            or ct["evidence_time_confidence"] != etp["confidence"]
            or ct["temporal_eligible"] != etp["temporal_eligible"]
            or ct["temporal_reason_code"] != etp["reason_code"]
            or ct["source_version_id"] != etp["source_version_id"]
            or ct["body_sha256"] != etp["body_sha256"]
            or ct["proof_ref"] != etp["proof_path"]
        ):
            raise RebuildBlocked(f"claims_temporal disagrees with evidence_time_provenance on claim {cid}")

        expected_obs = ct["evidence_observed_at"] or ""
        if csv_row["evidence_observed_at"] != expected_obs or csv_row["evidence_time_basis"] != ct["evidence_time_basis"]:
            raise RebuildBlocked(f"temporal_extraction_audit.csv disagrees with Parquet on claim {cid}")

        if ct["evidence_time_basis"] != BASIS_UNVERIFIED or ct["temporal_eligible"]:
            proof_path_val = _non_empty_str(etp.get("proof_path"))
            proof_sha_val = _non_empty_str(etp.get("proof_sha256"))
            body_sha_val = _non_empty_str(etp.get("body_sha256"))
            sv_val = _non_empty_str(etp.get("source_version_id"))
            url_val = _non_empty_str(ct.get("source_url"))
            obs_val = _non_empty_str(etp.get("observed_at"))
            if not all((proof_path_val, proof_sha_val, body_sha_val, sv_val, url_val, obs_val)):
                raise RebuildBlocked(f"Verified claim {cid} missing required proof linkage")
            _verify_proof_file_payload(
                etp,
                proof_path=Path(proof_path_val),
                expected_sv_id=sv_val,
                expected_body_sha=body_sha_val,
                expected_url=url_val,
                expected_observed=obs_val,
                expected_basis=etp["basis"],
            )
            if claims_by_id is not None and sv_by_id is not None:
                if cid not in claims_by_id or sv_val not in sv_by_id:
                    raise RebuildBlocked(
                        f"Verified claim {cid} or source_version_id={sv_val!r} missing from reference inputs"
                    )
                ref_claim = claims_by_id[cid]
                ref_sv = sv_by_id[sv_val]
                if ref_sv.get("body_sha256") != body_sha_val or ref_sv.get("source_url") != url_val:
                    raise RebuildBlocked(
                        f"Verified claim {cid} binding differs from reference source_version_id={sv_val!r}"
                    )
                present, fail_reason = _verify_claim_presence_in_source_version(
                    ref_claim,
                    ref_sv,
                    claim_id=cid,
                )
                if not present:
                    raise RebuildBlocked(
                        f"Verified claim {cid} failed independent span/content check on "
                        f"source_version_id={sv_val!r}: {fail_reason}"
                    )

    return {
        "status": "PASS",
        "run_id": run_id,
        "input_claim_count": len(ct_rows),
        "verified_claim_count": manifest["verified_claim_count"],
        "unverified_claim_count": manifest["unverified_claim_count"],
        "unverified_by_reason": manifest["unverified_by_reason"],
        "artifacts": expected_artifacts,
    }


def lookup_claim_temporal_trace(run_dir: Path, claim_id: str) -> dict[str, Any]:
    """Trace any claim_id back to its exact source version, proof, observed_at, and reason."""
    verify_stage410_artifacts(run_dir)
    ct_rows = {r["claim_id"]: r for r in pq.read_table(run_dir / "claims_temporal.parquet").to_pylist()}
    etp_rows = {r["claim_id"]: r for r in pq.read_table(run_dir / "evidence_time_provenance.parquet").to_pylist()}
    if claim_id not in ct_rows:
        raise KeyError(f"Unknown claim_id in Stage 4.10 outputs: {claim_id!r}")
    ct = ct_rows[claim_id]
    etp = etp_rows[claim_id]
    return {
        "claim_id": claim_id,
        "temporal_eligible": ct["temporal_eligible"],
        "observed_at": etp["observed_at"],
        "basis": etp["basis"],
        "confidence": etp["confidence"],
        "reason_code": etp["reason_code"],
        "winning_provenance_id": etp["winning_provenance_id"],
        "source_version_id": etp["source_version_id"],
        "retrieval_id": etp["retrieval_id"],
        "proof_id": etp["proof_id"],
        "proof_path": etp["proof_path"],
        "proof_sha256": etp["proof_sha256"],
        "body_sha256": etp["body_sha256"],
        "candidate_provenance_count": etp["candidate_provenance_count"],
        "verified_candidate_count": etp["verified_candidate_count"],
        "valid_from": ct["valid_from"],
        "valid_from_inferred": ct["valid_from_inferred"],
        "assertion_status": ct["assertion_status"],
        "rule_version": etp["rule_version"],
        "policy_sha256": etp["policy_sha256"],
        "input_claims_sha256": etp["input_claims_sha256"],
    }
