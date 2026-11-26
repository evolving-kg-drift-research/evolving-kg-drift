"""Offline-testable X1 capture primitives for the registered sample."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
import re
import time
from typing import Any

import requests

from .gemini_capture import X1_RESPONSE_SCHEMA, _money, validate_response
from .hashing import sha256_file, sha256_json, sha256_text, utc_now_iso
from .llm_cache import get_cached_response, set_cached_response
from .rebuild_artifacts import RebuildBlocked
from .storage import exclusive_artifact_lock, read_json, write_json_immutable

MAX_ATTEMPTS = 190
HARD_CAP_USD = Decimal("10.00")


def verified_body(root: Path, split: str, row: dict[str, Any]) -> str:
    prefix = {"dev": "D", "gold": "G"}.get(split)
    relative = row.get("file")
    if prefix is None or not isinstance(relative, str) or not re.fullmatch(rf"{split}/{prefix}[0-9]{{2}}\.txt", relative):
        raise RebuildBlocked("X1_SAMPLE_SCOPE_MISMATCH")
    path = root / relative
    if path.resolve() != root.resolve() / relative:
        raise RebuildBlocked("X1_SAMPLE_SCOPE_MISMATCH")
    try:
        body = path.read_bytes()
        text = body.decode("utf-8")
    except (OSError, UnicodeError):
        raise RebuildBlocked("X1_SAMPLE_BODY_UNREADABLE") from None
    if sha256_text(text) != row.get("text_sha256"):
        raise RebuildBlocked("X1_SAMPLE_BODY_HASH_MISMATCH")
    return text


def _with_verified_span(claim: dict[str, Any], body: str) -> dict[str, Any]:
    evidence = claim["evidence_text"]
    start = body.find(evidence) if evidence.strip() else -1
    return {
        **claim,
        "model_span_start": claim["evidence_span_start"],
        "model_span_end": claim["evidence_span_end"],
        "evidence_span_start": start if start >= 0 else None,
        "evidence_span_end": start + len(evidence) if start >= 0 else None,
        "span_status": "SPAN_VERIFIED" if start >= 0 else "SPAN_UNVERIFIED",
    }


def capture(
    run: Path, purpose: str, payload: dict[str, Any], body: str, relations: list[str], *,
    transport: Callable[[dict[str, Any]], tuple[int, dict[str, Any]]],
    reserve: Callable[[dict[str, Any]], Decimal],
    sleep: Callable[[float], None] = time.sleep,
    budget_usd: Decimal = HARD_CAP_USD,
    max_attempts: int = MAX_ATTEMPTS,
    max_article_attempts: int = 3,
    expected_model_version: str | None = None,
) -> dict[str, Any]:
    """Reserve the verified upper bound before dispatch. Use a distinct purpose for intentional repeats."""
    if (not isinstance(budget_usd, Decimal) or not budget_usd.is_finite()
            or not 0 < budget_usd <= HARD_CAP_USD
            or type(max_attempts) is not int or not 0 < max_attempts <= MAX_ATTEMPTS
            or type(max_article_attempts) is not int or not 1 <= max_article_attempts <= 3):
        raise RebuildBlocked("X1_INVALID_BUDGET_LIMIT")
    fingerprints = {
        "capture_version": "x1-pilot-capture-v1",
        "purpose": purpose,
        "body_sha256": sha256_text(body),
        "relations": relations,
        "schema_sha256": sha256_json(X1_RESPONSE_SCHEMA),
        "payload_sha256": sha256_json(payload),
    }
    request_key = sha256_json(fingerprints)
    cache = run / "cache"
    attempts_dir = run / "attempts"
    with exclusive_artifact_lock(run / "x1_capture"):
        cached = get_cached_response(cache, request_key, fingerprints)
        if cached is not None:
            if expected_model_version is not None and cached["model_version"] != expected_model_version:
                raise RebuildBlocked("X1_MODEL_VERSION_CHANGED")
            results = [path for path in attempts_dir.glob(f"{request_key}_*/result.json")
                       if sha256_file(path) == cached["attempt_result_sha256"]]
            if len(results) != 1:
                raise RebuildBlocked("X1_ATTEMPT_RESULT_HASH_MISMATCH")
            return cached
        reservations = list(attempts_dir.glob("*/reservation.json"))
        spent = Decimal(0)
        versions = {expected_model_version} if expected_model_version else set()
        for path in reservations:
            entry = read_json(path)
            spent += _money(entry["reserved_usd"])
            result_path = path.with_name("result.json")
            if not result_path.is_file():
                raise RebuildBlocked("X1_INTERRUPTED_ATTEMPT_REQUIRES_REVIEW")
            if entry["request_key"] == request_key:
                raise RebuildBlocked("X1_REQUEST_ALREADY_ATTEMPTED_REQUIRES_REVIEW")
            version = read_json(result_path)["model_version"]
            if version:
                versions.add(version)
        if spent >= budget_usd or len(reservations) >= max_attempts:
            raise RebuildBlocked("X1_BUDGET_EXHAUSTED")
        cost = reserve(payload)
        if not isinstance(cost, Decimal) or not cost.is_finite() or cost <= 0:
            raise RebuildBlocked("X1_INVALID_RESERVATION")
        for number in range(1, max_article_attempts + 1):
            if spent + cost > budget_usd or len(reservations) + number > max_attempts:
                raise RebuildBlocked("X1_BUDGET_EXHAUSTED")
            attempt = attempts_dir / f"{request_key}_{number}"
            write_json_immutable(attempt / "reservation.json", {
                "request_key": request_key, "fingerprints": fingerprints, "attempt": number,
                "reserved_usd": str(cost), "created_at_real": utc_now_iso(),
            })
            spent += cost
            try:
                status, raw = transport(payload)
            except requests.RequestException:
                status, raw = None, {}
            raw = raw if isinstance(raw, dict) else {}
            version = raw.get("modelVersion") if status == 200 else None
            version = version if isinstance(version, str) and version else None
            usage = raw.get("usageMetadata") if status == 200 else None
            result_path = attempt / "result.json"
            write_json_immutable(result_path, {
                "status": status, "model_version": version, "usage": usage,
                "provider_response": raw if status == 200 else None,
                "completed_at_real": utc_now_iso(),
            })
            if version and versions and versions != {version}:
                raise RebuildBlocked("X1_MODEL_VERSION_CHANGED")
            if version:
                versions.add(version)
            candidates = raw.get("candidates")
            truncated = (status == 200 and isinstance(candidates, list) and len(candidates) == 1
                         and isinstance(candidates[0], dict) and candidates[0].get("finishReason") == "MAX_TOKENS")
            if status is None or status == 429 or 500 <= status < 600 or truncated:
                if number < max_article_attempts:
                    sleep(2 ** number)
                    continue
                error = "X1_PROVIDER_LIMIT" if status == 429 else "X1_RETRY_LIMIT"
                raise RebuildBlocked(error)
            if status != 200:
                raise RebuildBlocked(f"X1_HTTP_{status}")
            if version is None:
                raise RebuildBlocked("X1_MODEL_VERSION_UNAVAILABLE")
            validated = validate_response(raw, relations, evidence_text=True)
            saved = {
                "claims": [_with_verified_span(claim, body) for claim in validated["claims"]],
                "model_version": version, "usage": usage, "attempt_result_sha256": sha256_file(result_path),
            }
            set_cached_response(cache, request_key, saved, fingerprints)
            return saved
    raise RebuildBlocked("X1_CAPTURE_INCOMPLETE")
