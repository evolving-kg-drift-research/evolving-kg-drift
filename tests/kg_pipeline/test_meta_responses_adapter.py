"""Offline unit tests for MetaResponsesAdapter (zero real API calls)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from kg_pipeline.claims import extract_claims
from kg_pipeline.evidence import IDENTITY_NORMALIZATION_VERSION
from kg_pipeline.llm_adapter import (
    BudgetExceededError,
    LLMAdapter,
    MetaAPIError,
    MetaPricing,
    MetaResponsesAdapter,
)
from kg_pipeline.llm_cache import CacheIntegrityError


def _fake_meta_response_bytes(
    parsed_payload: dict[str, Any],
    *,
    input_tokens: int = 5000,
    cached_tokens: int = 3000,
    output_tokens: int = 1500,
    reasoning_tokens: int = 800,
) -> bytes:
    raw = {
        "id": "resp_fake_001",
        "object": "response",
        "model": "muse-spark-1.3-contributor",
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "content": [
                    {
                        "type": "output_text",
                        "text": json.dumps(parsed_payload, ensure_ascii=False),
                    }
                ],
            }
        ],
        "usage": {
            "input_tokens": input_tokens,
            "input_tokens_details": {"cached_tokens": cached_tokens},
            "output_tokens": output_tokens,
            "output_tokens_details": {"reasoning_tokens": reasoning_tokens},
        },
    }
    return json.dumps(raw, ensure_ascii=False).encode("utf-8")


def test_reads_api_key_from_env_only_ignores_dotenv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Create a .env file in working directory; adapter must NEVER read it.
    (tmp_path / ".env").write_text("META_LLM_API_KEY=dotenv-secret-should-be-ignored\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("META_LLM_API_KEY", raising=False)

    captured_headers: list[dict[str, str]] = []

    def transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        captured_headers.append(headers)
        return 200, {}, _fake_meta_response_bytes({"claims": []})

    adapter = MetaResponsesAdapter(transport=transport, sleep_fn=lambda _: None)
    assert isinstance(adapter, LLMAdapter)

    with pytest.raises(MetaAPIError, match="META_LLM_API_KEY"):
        adapter("Extract claims.")
    assert captured_headers == []

    monkeypatch.setenv("META_LLM_API_KEY", "env-test-key-123")
    result = adapter("Extract claims.")
    assert result == {"claims": []}
    assert captured_headers[0]["Authorization"] == "Bearer env-test-key-123"


def test_request_payload_uses_meta_responses_format_without_temperature(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("META_LLM_API_KEY", "env-test-key-123")
    captured: list[tuple[str, dict[str, Any]]] = []

    def transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        captured.append((url, json.loads(body.decode("utf-8"))))
        return 200, {}, _fake_meta_response_bytes({"claims": []})

    schema = {
        "name": "ClaimList",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {"claims": {"type": "array"}},
            "required": ["claims"],
            "additionalProperties": False,
        },
    }
    adapter = MetaResponsesAdapter(
        max_output_tokens=4096,
        reasoning_effort="medium",
        json_schema=schema,
        transport=transport,
        sleep_fn=lambda _: None,
    )
    adapter("Public Vietnamese article text.")

    url, payload = captured[0]
    assert url == "https://api.meta.ai/v1/responses"
    assert payload["model"] == "muse-spark-1.3-contributor"
    assert payload["input"] == "Public Vietnamese article text."
    assert payload["max_output_tokens"] == 4096
    assert payload["reasoning"] == {"effort": "medium"}
    assert payload["text"] == {"format": {"type": "json_schema", "json_schema": schema}}
    assert "temperature" not in payload
    assert "messages" not in payload
    assert adapter.cache_metadata()["decoding_config"]["rely_on_temperature"] is False


def test_usage_cost_calculation_immutable_cache_and_call_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("META_LLM_API_KEY", "env-test-key-123")
    cache_dir = tmp_path / "cache"
    call_log = tmp_path / "calls.jsonl"

    def transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        return 200, {}, _fake_meta_response_bytes(
            {"claims": []},
            input_tokens=10_000,
            cached_tokens=4_000,
            output_tokens=2_000,
            reasoning_tokens=1_200,
        )

    adapter = MetaResponsesAdapter(
        cache_dir=cache_dir,
        call_log_path=call_log,
        is_smoke_test=True,
        pricing=MetaPricing(input_usd_per_1m=0.10, cached_input_usd_per_1m=0.002, output_usd_per_1m=0.20),
        transport=transport,
        sleep_fn=lambda _: None,
    )
    out = adapter("Smoke test prompt")
    assert out == {"claims": []}

    # Expected cost: 6,000 uncached input * 0.10/1M + 4,000 cached * 0.002/1M + 2,000 output * 0.20/1M
    expected_cost = round(0.0006 + 0.000008 + 0.0004, 10)
    rec = adapter.last_call_record
    assert rec is not None
    assert rec["is_smoke_test"] is True
    assert rec["cache_hit"] is False
    assert rec["network_request_made"] is True
    assert rec["usage"] == {
        "input_tokens": 10_000,
        "cached_input_tokens": 4_000,
        "output_tokens": 2_000,
        "reasoning_tokens": 1_200,
    }
    assert rec["usd_cost"] == pytest.approx(expected_cost)
    assert len(rec["request_sha256"]) == 64
    assert len(rec["raw_response_sha256"]) == 64
    assert len(rec["parsed_response_sha256"]) == 64

    lines = [json.loads(line) for line in call_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0]["usd_cost"] == pytest.approx(expected_cost)


def test_cache_replay_zero_network_requests_and_no_api_key_required(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache_dir = tmp_path / "cache"
    call_log = tmp_path / "calls.jsonl"
    network_calls = 0

    def live_transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        nonlocal network_calls
        network_calls += 1
        return 200, {}, _fake_meta_response_bytes({"claims": [{"subject_mention": "A"}]})

    monkeypatch.setenv("META_LLM_API_KEY", "env-test-key-123")
    adapter_live = MetaResponsesAdapter(
        cache_dir=cache_dir,
        call_log_path=call_log,
        transport=live_transport,
        sleep_fn=lambda _: None,
    )
    first = adapter_live("Deterministic prompt")
    assert first == {"claims": [{"subject_mention": "A"}]}
    assert network_calls == 1

    # Replay without API key and with a transport that fails if invoked -> 0 network requests!
    monkeypatch.delenv("META_LLM_API_KEY", raising=False)

    def forbidden_transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        raise AssertionError("Cache replay must not make any network requests!")

    adapter_replay = MetaResponsesAdapter(
        cache_dir=cache_dir,
        call_log_path=call_log,
        offline_replay=True,
        transport=forbidden_transport,
        sleep_fn=lambda _: None,
    )
    second = adapter_replay("Deterministic prompt")
    assert second == first
    assert network_calls == 1
    assert adapter_replay.last_call_record is not None
    assert adapter_replay.last_call_record["cache_hit"] is True
    assert adapter_replay.last_call_record["network_request_made"] is False
    assert adapter_replay.last_call_record["usd_cost"] == 0.0

    # Cache miss under offline_replay=True must fail closed with CacheIntegrityError.
    with pytest.raises(CacheIntegrityError, match="Offline replay enabled"):
        adapter_replay("Unseen prompt")


@pytest.mark.parametrize("status_code", [400, 401, 403])
def test_4xx_fails_immediately_without_retry(
    status_code: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("META_LLM_API_KEY", "env-test-key-123")
    calls = 0

    def transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        nonlocal calls
        calls += 1
        return status_code, {}, b'{"error": "client error"}'

    adapter = MetaResponsesAdapter(max_retries=2, transport=transport, sleep_fn=lambda _: None)
    with pytest.raises(MetaAPIError) as exc_info:
        adapter("Prompt")
    assert calls == 1
    assert exc_info.value.status_code == status_code
    assert exc_info.value.attempts == 1
    assert exc_info.value.retryable is False


@pytest.mark.parametrize("status_code", [429, 500, 503])
def test_429_and_5xx_retry_bounded_then_fail(
    status_code: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("META_LLM_API_KEY", "env-test-key-123")
    calls = 0

    def transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        nonlocal calls
        calls += 1
        return status_code, {}, b'{"error": "transient or quota"}'

    adapter = MetaResponsesAdapter(max_retries=2, transport=transport, sleep_fn=lambda _: None)
    with pytest.raises(MetaAPIError) as exc_info:
        adapter("Prompt")
    assert calls == 3  # 1 initial + 2 retries
    assert exc_info.value.status_code == status_code
    assert exc_info.value.attempts == 3
    assert exc_info.value.retryable is True


def test_budget_warning_at_80_percent_and_hard_stop_at_100_percent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("META_LLM_API_KEY", "env-test-key-123")
    call_log = tmp_path / "calls.jsonl"
    network_calls = 0

    # Set pricing so each call costs $12.00 -> call 1: $12 (40%), call 2: $24 (80% warning),
    # call 3: $36 (over $30), call 4: blocked before network call!
    pricing = MetaPricing(input_usd_per_1m=12.0, cached_input_usd_per_1m=0.0, output_usd_per_1m=0.0)

    def transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        nonlocal network_calls
        network_calls += 1
        return 200, {}, _fake_meta_response_bytes(
            {"claims": []}, input_tokens=1_000_000, cached_tokens=0, output_tokens=0, reasoning_tokens=0
        )

    adapter = MetaResponsesAdapter(
        pricing=pricing,
        budget_cap_usd=30.0,
        budget_warning_ratio=0.80,
        call_log_path=call_log,
        transport=transport,
        sleep_fn=lambda _: None,
    )
    adapter("p1")
    assert adapter.last_call_record is not None
    assert adapter.last_call_record["budget_warning_triggered"] is False

    adapter("p2")
    assert adapter.last_call_record["budget_warning_triggered"] is True
    assert adapter.last_call_record["cumulative_usd_cost"] == pytest.approx(24.0)

    adapter("p3")
    assert adapter.last_call_record["cumulative_usd_cost"] == pytest.approx(36.0)
    assert network_calls == 3

    # New adapter instance reading persisted call_log must refuse live call before hitting transport.
    adapter_restarted = MetaResponsesAdapter(
        pricing=pricing,
        budget_cap_usd=30.0,
        budget_warning_ratio=0.80,
        call_log_path=call_log,
        transport=transport,
        sleep_fn=lambda _: None,
    )
    with pytest.raises(BudgetExceededError, match="budget cap reached"):
        adapter_restarted("p4")
    assert network_calls == 3


def test_integration_with_extract_claims_and_locked_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = "Here is a text about Company A's CEO Person B."
    cache_dir = tmp_path / "claims_cache"
    network_calls = 0

    def live_transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        nonlocal network_calls
        network_calls += 1
        return 200, {}, _fake_meta_response_bytes(
            {
                "claims": [
                    {
                        "subject_mention": "Company A",
                        "relation_name": "CEO",
                        "object_mention": "Person B",
                        "evidence_span_start": 10,
                        "evidence_span_end": 45,
                        "is_speculative": False,
                    }
                ]
            }
        )

    monkeypatch.setenv("META_LLM_API_KEY", "env-test-key-123")
    adapter_live = MetaResponsesAdapter(transport=live_transport, sleep_fn=lambda _: None)
    claims_1, dlq_1 = extract_claims(
        text=text,
        body_variant_id="bv-1",
        cache_dir=cache_dir,
        ontology=["CEO"],
        adapter=adapter_live,
        locked_replay=False,
        body_parser_version="tuoitre_parser_v3",
        body_parser_fingerprint="a" * 64,
        normalization_version=IDENTITY_NORMALIZATION_VERSION,
        dependency_lock_sha256="b" * 64,
    )
    assert len(claims_1) == 1
    assert dlq_1 == []
    assert network_calls == 1

    # Locked replay must hit extract_claims cache with 0 network calls and no API key.
    monkeypatch.delenv("META_LLM_API_KEY", raising=False)

    def forbidden_transport(
        url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, dict[str, str], bytes]:
        raise AssertionError("locked_replay must not call network")

    adapter_locked = MetaResponsesAdapter(transport=forbidden_transport, sleep_fn=lambda _: None)
    claims_2, dlq_2 = extract_claims(
        text=text,
        body_variant_id="bv-1",
        cache_dir=cache_dir,
        ontology=["CEO"],
        adapter=adapter_locked,
        locked_replay=True,
        body_parser_version="tuoitre_parser_v3",
        body_parser_fingerprint="a" * 64,
        normalization_version=IDENTITY_NORMALIZATION_VERSION,
        dependency_lock_sha256="b" * 64,
    )
    assert len(claims_2) == 1
    assert claims_2[0].subject_mention == "Company A"
    assert dlq_2 == []
    assert network_calls == 1
