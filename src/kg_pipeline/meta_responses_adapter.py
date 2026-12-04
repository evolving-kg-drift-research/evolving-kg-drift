"""Hosted Meta Responses API adapter for Stage 4.9 claim proposal (Q1-Q5)."""

from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .hashing import canonical_json, sha256_text
from .llm_adapter import LLMAdapter
from .llm_cache import (
    CacheIntegrityError,
    get_cache_key,
    get_cached_response,
    set_cached_response,
)

logger = logging.getLogger(__name__)

TransportCallable = Callable[
    [str, dict[str, str], bytes, float],
    tuple[int, dict[str, str], bytes],
]

DEFAULT_META_ENDPOINT = "https://api.meta.ai/v1/responses"
DEFAULT_META_MODEL = "muse-spark-1.3-contributor"
DEFAULT_API_KEY_ENV_VAR = "META_LLM_API_KEY"
DEFAULT_PRICING_AS_OF_DATE = "2026-12-04"
DEFAULT_PRICING_SOURCE = (
    "Meta Model API pricing for muse-spark-1.3-contributor "
    "(meta.ai / OpenRouter listing checked 2026-12-04; verify against smoke-test usage)"
)


class MetaAPIError(RuntimeError):
    """Terminal failure from the Meta Responses API (4xx, 429, 5xx, network, or parse error)."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        attempts: int = 1,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.attempts = attempts
        self.retryable = retryable


class BudgetExceededError(RuntimeError):
    """Raised before a live network call when cumulative spend reaches the hard budget cap."""

    def __init__(self, cumulative_usd: float, budget_cap_usd: float) -> None:
        super().__init__(
            f"S49 budget cap reached: cumulative spend ${cumulative_usd:.6f} "
            f">= hard cap ${budget_cap_usd:.2f}. Refusing live API call."
        )
        self.cumulative_usd = cumulative_usd
        self.budget_cap_usd = budget_cap_usd


@dataclass(frozen=True)
class MetaPricing:
    """Per-1M-token USD pricing table with explicit date and source provenance."""

    input_usd_per_1m: float = 0.10
    cached_input_usd_per_1m: float = 0.002
    output_usd_per_1m: float = 0.20
    as_of_date: str = DEFAULT_PRICING_AS_OF_DATE
    source: str = DEFAULT_PRICING_SOURCE

    def compute_usd_cost(
        self,
        *,
        input_tokens: int,
        cached_input_tokens: int,
        output_tokens: int,
    ) -> float:
        """Compute USD cost; cached_input_tokens is treated as a subset of input_tokens."""
        uncached_input = max(0, input_tokens - cached_input_tokens)
        cached_input = max(0, cached_input_tokens)
        output = max(0, output_tokens)
        cost = (
            (uncached_input / 1_000_000.0) * self.input_usd_per_1m
            + (cached_input / 1_000_000.0) * self.cached_input_usd_per_1m
            + (output / 1_000_000.0) * self.output_usd_per_1m
        )
        return round(cost, 10)


def _default_urllib_transport(
    url: str,
    headers: dict[str, str],
    body: bytes,
    timeout_seconds: float,
) -> tuple[int, dict[str, str], bytes]:
    """Stdlib HTTP POST transport using urllib.request."""
    req = urllib.request.Request(url=url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            status = int(resp.getcode() or 200)
            resp_headers = dict(resp.headers.items())
            resp_body = resp.read()
            return status, resp_headers, resp_body
    except urllib.error.HTTPError as exc:
        err_body = exc.read() if exc.fp is not None else b""
        err_headers = dict(exc.headers.items()) if exc.headers is not None else {}
        return int(exc.code), err_headers, err_body


class MetaResponsesAdapter(LLMAdapter):
    """Adapter for Meta Model API `POST /v1/responses` (not Chat Completions).

    Reads API key strictly from the `META_LLM_API_KEY` environment variable (never `.env`).
    Enforces immutable hash-locked cache replay, bounded retries, per-call usage/cost
    logging, and hard USD budget caps.
    """

    def __init__(
        self,
        *,
        model: str = DEFAULT_META_MODEL,
        endpoint: str = DEFAULT_META_ENDPOINT,
        max_output_tokens: int = 4096,
        reasoning_effort: str | None = "medium",
        json_schema: dict[str, Any] | None = None,
        prompt_version: str = "s49-prompt-v1",
        ontology_version: str = "2.0",
        pricing: MetaPricing | None = None,
        budget_cap_usd: float = 30.0,
        budget_warning_ratio: float = 0.80,
        max_retries: int = 2,
        timeout_seconds: float = 120.0,
        cache_dir: Path | None = None,
        call_log_path: Path | None = None,
        offline_replay: bool = False,
        is_smoke_test: bool = False,
        api_key_env_var: str = DEFAULT_API_KEY_ENV_VAR,
        transport: TransportCallable | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be a positive integer.")
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0.")
        if budget_cap_usd <= 0:
            raise ValueError("budget_cap_usd must be > 0.")
        if not (0.0 < budget_warning_ratio <= 1.0):
            raise ValueError("budget_warning_ratio must be in (0, 1].")

        # Do not rely on temperature for reproducibility; set base attribute to 0.0 for interface compatibility.
        super().__init__(model=model, temperature=0.0)
        self.endpoint = endpoint
        self.max_output_tokens = max_output_tokens
        self.reasoning_effort = reasoning_effort
        self.json_schema = json_schema
        self.prompt_version = prompt_version
        self.ontology_version = ontology_version
        self.pricing = pricing or MetaPricing()
        self.budget_cap_usd = float(budget_cap_usd)
        self.budget_warning_ratio = float(budget_warning_ratio)
        self.max_retries = int(max_retries)
        self.timeout_seconds = float(timeout_seconds)
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.call_log_path = Path(call_log_path) if call_log_path is not None else None
        self.offline_replay = bool(offline_replay)
        self.is_smoke_test = bool(is_smoke_test)
        self.api_key_env_var = api_key_env_var
        self._transport: TransportCallable = transport or _default_urllib_transport
        self._sleep = sleep_fn

        self.model_revision = f"meta-responses:{model}"
        self.tokenizer_revision = "provider-managed-v1"
        self.runtime_fingerprint = hashlib.sha256(
            f"meta-responses-adapter-v1|{endpoint}|{model}".encode("utf-8")
        ).hexdigest()

        self.last_call_record: dict[str, Any] | None = None
        self._cumulative_usd_cost: float = self._load_prior_spend()

    def _load_prior_spend(self) -> float:
        if self.call_log_path is None or not self.call_log_path.is_file():
            return 0.0
        total = 0.0
        for line in self.call_log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if isinstance(record, dict) and record.get("network_request_made") is True:
                total += float(record.get("usd_cost", 0.0))
        return round(total, 10)

    def cache_metadata(self) -> dict[str, Any]:
        """Return frozen request identity for immutable replay caches (no temperature reliance)."""
        metadata = super().cache_metadata()
        metadata["provider"] = "meta"
        metadata["endpoint_sha256"] = sha256_text(self.endpoint)
        metadata["prompt_version"] = self.prompt_version
        metadata["ontology_version"] = self.ontology_version
        metadata["decoding_config"] = {
            "max_output_tokens": self.max_output_tokens,
            "reasoning_effort": self.reasoning_effort,
            "rely_on_temperature": False,
            "text_format": "json_schema" if self.json_schema is not None else "json_object_prompted",
            "json_schema_sha256": (
                sha256_text(canonical_json(self.json_schema))
                if self.json_schema is not None
                else None
            ),
        }
        return metadata

    def _build_request_body(self, prompt: str) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "input": prompt,
            "max_output_tokens": self.max_output_tokens,
        }
        if self.reasoning_effort is not None:
            body["reasoning"] = {"effort": self.reasoning_effort}
        if self.json_schema is not None:
            body["text"] = {
                "format": {
                    "type": "json_schema",
                    "json_schema": self.json_schema,
                }
            }
        return body

    @staticmethod
    def _extract_output_text(raw_response: dict[str, Any]) -> str:
        output_text = raw_response.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text.strip()

        output_items = raw_response.get("output")
        if isinstance(output_items, list):
            parts: list[str] = []
            for item in output_items:
                if not isinstance(item, dict):
                    continue
                content = item.get("content")
                if not isinstance(content, list):
                    continue
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") in {"output_text", "text"} and isinstance(
                        block.get("text"), str
                    ):
                        parts.append(block["text"])
            combined = "".join(parts).strip()
            if combined:
                return combined

        raise MetaAPIError("Meta Responses API payload did not contain output text.", attempts=1)

    @staticmethod
    def _extract_usage(raw_response: dict[str, Any]) -> dict[str, int]:
        usage = raw_response.get("usage")
        if not isinstance(usage, dict):
            return {
                "input_tokens": 0,
                "cached_input_tokens": 0,
                "output_tokens": 0,
                "reasoning_tokens": 0,
            }
        input_details = usage.get("input_tokens_details")
        cached_input = 0
        if isinstance(input_details, dict) and isinstance(input_details.get("cached_tokens"), int):
            cached_input = int(input_details["cached_tokens"])
        elif isinstance(usage.get("cached_input_tokens"), int):
            cached_input = int(usage["cached_input_tokens"])

        output_details = usage.get("output_tokens_details")
        reasoning_tokens = 0
        if isinstance(output_details, dict) and isinstance(
            output_details.get("reasoning_tokens"), int
        ):
            reasoning_tokens = int(output_details["reasoning_tokens"])
        elif isinstance(usage.get("reasoning_tokens"), int):
            reasoning_tokens = int(usage["reasoning_tokens"])

        return {
            "input_tokens": int(usage.get("input_tokens") or 0),
            "cached_input_tokens": cached_input,
            "output_tokens": int(usage.get("output_tokens") or 0),
            "reasoning_tokens": reasoning_tokens,
        }

    def _append_call_log(self, record: dict[str, Any]) -> None:
        self.last_call_record = record
        if self.call_log_path is None:
            return
        self.call_log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.call_log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _read_api_key_from_env(self) -> str:
        """Read API key strictly from os.environ; never read .env files."""
        api_key = os.environ.get(self.api_key_env_var, "").strip()
        if not api_key:
            raise MetaAPIError(
                f"Environment variable '{self.api_key_env_var}' is not set or empty. "
                "Set it in the environment (adapter never reads .env directly).",
                attempts=0,
                retryable=False,
            )
        return api_key

    def __call__(self, prompt: str) -> dict[str, Any]:
        request_body = self._build_request_body(prompt)
        request_bytes = canonical_json(request_body).encode("utf-8")
        request_sha256 = hashlib.sha256(request_bytes).hexdigest()

        adapter_metadata = self.cache_metadata()
        request_fingerprints = {
            "adapter": adapter_metadata,
            "request_sha256": request_sha256,
            "prompt_version": self.prompt_version,
            "ontology_version": self.ontology_version,
        }
        cache_key = get_cache_key(
            prompt=prompt,
            model=self.model,
            config=adapter_metadata["decoding_config"],
            request_fingerprints=request_fingerprints,
        )

        # 1. Immutable hash-locked cache replay (0 network requests, no API key required).
        if self.cache_dir is not None:
            cached = get_cached_response(self.cache_dir, cache_key, request_fingerprints)
            if cached is not None:
                record = {
                    "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "provider": "meta",
                    "endpoint": self.endpoint,
                    "model_id": self.model,
                    "prompt_version": self.prompt_version,
                    "ontology_version": self.ontology_version,
                    "is_smoke_test": self.is_smoke_test,
                    "cache_key": cache_key,
                    "cache_hit": True,
                    "network_request_made": False,
                    "request_sha256": request_sha256,
                    "parsed_response_sha256": sha256_text(canonical_json(cached)),
                    "usage": {
                        "input_tokens": 0,
                        "cached_input_tokens": 0,
                        "output_tokens": 0,
                        "reasoning_tokens": 0,
                    },
                    "usd_cost": 0.0,
                    "cumulative_usd_cost": self._cumulative_usd_cost,
                    "budget_cap_usd": self.budget_cap_usd,
                    "budget_warning_triggered": (
                        self._cumulative_usd_cost
                        >= self.budget_cap_usd * self.budget_warning_ratio
                    ),
                    "http_status": None,
                    "attempts": 0,
                }
                self._append_call_log(record)
                return cached

        if self.offline_replay:
            raise CacheIntegrityError(
                f"Offline replay enabled and no immutable cached response exists for {cache_key}."
            )

        # 2. Enforce hard budget cap before any network call.
        if self._cumulative_usd_cost >= self.budget_cap_usd:
            raise BudgetExceededError(self._cumulative_usd_cost, self.budget_cap_usd)

        # 3. Read API key strictly from environment.
        api_key = self._read_api_key_from_env()
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        # 4. Bounded retry loop: 4xx (except 429) fails immediately; 429/5xx/network retries <= max_retries.
        total_attempts = self.max_retries + 1
        last_error: MetaAPIError | None = None
        for attempt in range(1, total_attempts + 1):
            try:
                status_code, _resp_headers, resp_bytes = self._transport(
                    self.endpoint,
                    headers,
                    request_bytes,
                    self.timeout_seconds,
                )
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = MetaAPIError(
                    f"Network error calling Meta Responses API on attempt {attempt}/{total_attempts}: {exc}",
                    status_code=None,
                    attempts=attempt,
                    retryable=True,
                )
                if attempt < total_attempts:
                    self._sleep(min(2.0 ** (attempt - 1), 8.0))
                    continue
                raise last_error from exc

            if status_code == 200:
                raw_response_sha256 = hashlib.sha256(resp_bytes).hexdigest()
                try:
                    raw_response = json.loads(resp_bytes.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise MetaAPIError(
                        f"Meta Responses API returned invalid JSON body: {exc}",
                        status_code=status_code,
                        attempts=attempt,
                        retryable=False,
                    ) from exc
                if not isinstance(raw_response, dict):
                    raise MetaAPIError(
                        "Meta Responses API top-level JSON payload must be an object.",
                        status_code=status_code,
                        attempts=attempt,
                        retryable=False,
                    )

                output_text = self._extract_output_text(raw_response)
                try:
                    parsed_output = json.loads(output_text)
                except json.JSONDecodeError as exc:
                    raise MetaAPIError(
                        f"Meta Responses API output_text is not valid JSON: {exc}",
                        status_code=status_code,
                        attempts=attempt,
                        retryable=False,
                    ) from exc
                if not isinstance(parsed_output, dict):
                    raise MetaAPIError(
                        "Meta Responses API parsed output_text must be a JSON object.",
                        status_code=status_code,
                        attempts=attempt,
                        retryable=False,
                    )

                usage = self._extract_usage(raw_response)
                usd_cost = self.pricing.compute_usd_cost(
                    input_tokens=usage["input_tokens"],
                    cached_input_tokens=usage["cached_input_tokens"],
                    output_tokens=usage["output_tokens"],
                )
                self._cumulative_usd_cost = round(self._cumulative_usd_cost + usd_cost, 10)
                warning_triggered = (
                    self._cumulative_usd_cost >= self.budget_cap_usd * self.budget_warning_ratio
                )
                if warning_triggered:
                    logger.warning(
                        "S49 budget warning: cumulative spend $%.6f >= %.0f%% of $%.2f cap.",
                        self._cumulative_usd_cost,
                        self.budget_warning_ratio * 100.0,
                        self.budget_cap_usd,
                    )

                if self.cache_dir is not None:
                    set_cached_response(
                        self.cache_dir,
                        cache_key,
                        parsed_output,
                        request_fingerprints,
                    )

                record = {
                    "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "provider": "meta",
                    "endpoint": self.endpoint,
                    "model_id": self.model,
                    "prompt_version": self.prompt_version,
                    "ontology_version": self.ontology_version,
                    "is_smoke_test": self.is_smoke_test,
                    "cache_key": cache_key,
                    "cache_hit": False,
                    "network_request_made": True,
                    "request_sha256": request_sha256,
                    "raw_response_sha256": raw_response_sha256,
                    "parsed_response_sha256": sha256_text(canonical_json(parsed_output)),
                    "usage": usage,
                    "pricing_as_of_date": self.pricing.as_of_date,
                    "usd_cost": usd_cost,
                    "cumulative_usd_cost": self._cumulative_usd_cost,
                    "budget_cap_usd": self.budget_cap_usd,
                    "budget_warning_triggered": warning_triggered,
                    "http_status": status_code,
                    "attempts": attempt,
                }
                self._append_call_log(record)
                return parsed_output

            # Non-200 HTTP status
            err_snippet = resp_bytes.decode("utf-8", errors="replace")[:300]
            retryable = status_code == 429 or 500 <= status_code < 600
            last_error = MetaAPIError(
                f"Meta Responses API HTTP {status_code} on attempt {attempt}/{total_attempts}: {err_snippet}",
                status_code=status_code,
                attempts=attempt,
                retryable=retryable,
            )
            if not retryable or attempt >= total_attempts:
                raise last_error
            self._sleep(min(2.0 ** (attempt - 1), 8.0))

        assert last_error is not None
        raise last_error
