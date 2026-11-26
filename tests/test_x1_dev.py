from __future__ import annotations

from decimal import Decimal

import pytest

from kg_pipeline.gemini_capture import request_payload, validate_response
from kg_pipeline.rebuild_artifacts import RebuildBlocked
from kg_pipeline.x1_capture import capture


def test_verify_flash_lite_payload_is_x1_only() -> None:
    config = {
        "model": "gemini-3.1-flash-lite", "api_version": "v1beta", "phase": "pilot",
        "temperature": 0, "max_output_tokens": 8192, "max_input_chars": 30_000,
        "prompt_template": "Relations: {relations}\n{text}", "relations": ["partners_with"],
        "payload_policy": "approved_public_clean_text_only",
    }
    payload = request_payload("article", config, evidence_text=True)
    assert payload["generationConfig"]["temperature"] == 0
    schema = payload["generationConfig"]["responseJsonSchema"]
    assert "evidence_text" in schema["properties"]["claims"]["items"]["required"]
    with pytest.raises(RebuildBlocked, match="Explicit registered Gemini"):
        request_payload("article", config)
    with pytest.raises(RebuildBlocked, match="Explicit registered Gemini"):
        request_payload("article", {**config, "phase": "main"}, evidence_text=True)


def test_x1_accepts_signed_json_but_rejects_non_text_parts() -> None:
    part = {"text": '{"claims": []}', "thoughtSignature": "opaque"}
    candidate = {"finishReason": "STOP", "content": {"parts": [part]}}
    response = {"candidates": [candidate]}
    assert validate_response(response, ["partners_with"], evidence_text=True) == {"claims": []}
    with pytest.raises(RebuildBlocked, match="GEMINI_NON_TEXT_RESPONSE"):
        validate_response(response, ["partners_with"])
    part["thought"] = True
    with pytest.raises(RebuildBlocked, match="GEMINI_NON_TEXT_RESPONSE"):
        validate_response(response, ["partners_with"], evidence_text=True)


@pytest.mark.parametrize(("budget_usd", "max_attempts"), [(Decimal("0.07"), 2), (Decimal("1.00"), 1)])
def test_x1_holds_deferred_allocation_across_retries(tmp_path, budget_usd, max_attempts) -> None:
    dispatched = []

    def send(payload):
        dispatched.append(payload)
        return 429, {}

    with pytest.raises(RebuildBlocked, match="X1_BUDGET_EXHAUSTED"):
        capture(tmp_path, "dev/D01", {}, "article", ["partners_with"], transport=send,
                reserve=lambda _: Decimal("0.04"), sleep=lambda _: None,
                budget_usd=budget_usd, max_attempts=max_attempts)
    assert len(dispatched) == 1


def test_x1_dev_requires_ten_json_outputs_and_nonempty_exact_evidence() -> None:
    from scripts.x1_dev import summarize_dev

    claim = {"subject_mention": "Alpha Labs", "object_mention": "Beta Labs", "span_status": "SPAN_VERIFIED"}
    batches = [{"status": "OK", "claims": [claim, claim]} for _ in range(10)]
    batches[0]["claims"] = [claim, {**claim, "span_status": "SPAN_UNVERIFIED"}]
    assert summarize_dev(batches)["status"] == "PASS"
    assert summarize_dev(batches)["span_verified_rate"] == 0.95
    assert summarize_dev(batches[:-1])["status"] == "STOP"
    batches[0]["claims"] = [{**claim, "object_mention": "Startup này"}]
    report = summarize_dev(batches)
    assert report["status"] == "FAIL"
    assert report["generic_or_pronoun_mentions"] == 1
    assert summarize_dev([{"status": "OK", "claims": []}] * 10)["status"] == "FAIL"


def test_dev_can_run_final_round_after_retry_and_preserve_gold_primary_capacity() -> None:
    from scripts.x1_dev import _dev_attempt_limit

    registration = {
        "sampling": {"gold_set_size": 50},
        "extractor": {"max_attempts_per_article": 3},
        "budget": {"planned_attempts_max": 190},
    }
    limit = _dev_attempt_limit(registration)
    assert limit - 21 >= 10
    assert registration["budget"]["planned_attempts_max"] - limit == 150
