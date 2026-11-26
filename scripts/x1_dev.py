"""Execute one registered X1 prompt round against the ten locked Dev articles."""

from __future__ import annotations

import argparse
from decimal import Decimal
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]

from kg_pipeline.entity_map_v2 import is_generic_mention  # noqa: E402
from kg_pipeline.gemini_capture import API_VERSION, X1_TEMPERATURE_ZERO_MODEL, request_payload  # noqa: E402
from kg_pipeline.hashing import sha256_file, sha256_json, sha256_text, utc_now_iso  # noqa: E402
from kg_pipeline.rebuild_artifacts import RebuildBlocked  # noqa: E402
from kg_pipeline.storage import exclusive_artifact_lock, read_json, write_json_immutable  # noqa: E402
from kg_pipeline.x1_capture import capture, verified_body  # noqa: E402
from scripts.x1_run_pilot import CONFIG, LOCKED_FILES, ONTOLOGY, PILOT, SAMPLE, provenance, verify_sample  # noqa: E402

MODEL = X1_TEMPERATURE_ZERO_MODEL
AMENDMENT = ROOT / "amendments/AMEND-2026-002.yaml"
DECISIONS = ROOT / "decisions/decision_log.jsonl"
RUN = PILOT / f"live_{SAMPLE.name}"
DEV_COUNT = 10
GOLD_DETERMINISM_REPEATS = 10


def _article_counts(claims: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "claims": len(claims),
        "span_verified": sum(claim["span_status"] == "SPAN_VERIFIED" for claim in claims),
        "generic_or_pronoun_mentions": sum(
            is_generic_mention(mention) or " ".join(mention.casefold().split()) in {"ông", "bà", "startup này"}
            for claim in claims for mention in (claim["subject_mention"], claim["object_mention"])
        ),
    }


def summarize_dev(batches: list[dict[str, Any]]) -> dict[str, Any]:
    counts = _article_counts([claim for batch in batches for claim in batch.get("claims", [])])
    valid = sum(batch["status"] == "OK" for batch in batches)
    rate = counts["span_verified"] / counts["claims"] if counts["claims"] else None
    passed = (valid == DEV_COUNT and counts["generic_or_pronoun_mentions"] == 0
              and rate is not None and rate >= 0.95)
    status = "PASS" if passed else "FAIL"
    if len(batches) != DEV_COUNT or any(batch.get("blocked") for batch in batches):
        status = "STOP"
    return {**counts, "status": status, "articles_attempted": len(batches), "articles_expected": DEV_COUNT,
            "valid_json_articles": valid, "valid_json_rate": valid / DEV_COUNT, "span_verified_rate": rate}


def _registration() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    sample, sample_report = verify_sample()
    if RUN.resolve() != PILOT.resolve() / RUN.name:
        raise RebuildBlocked("X1 live run escapes the fixed pilot output directory")
    amendment_sha = sha256_file(AMENDMENT)
    amendment = yaml.safe_load(AMENDMENT.read_bytes())["x1"]
    decisions = [json.loads(line) for line in DECISIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    approvals = [item for item in decisions if item["decision_id"] == amendment["decision_id"]]
    if len(approvals) != 1 or approvals[0].get("bindings", {}).get("amendment_sha256") != amendment_sha:
        raise RebuildBlocked("X1 model amendment is not bound to the decision log")
    gold = SAMPLE / "gold_adjudicated.csv"
    gold_sha = amendment["gold_sha256"]
    gold_lock = [item for item in decisions if item["decision_id"] == "x1_gold_adjudication_locked_20261122"]
    if (len(gold_lock) != 1 or gold_sha not in gold_lock[0]["change"] or sha256_file(gold) != gold_sha):
        raise RebuildBlocked("X1 adjudicated gold lock mismatch")
    probe_path = RUN / "model_probe_31" / "report.json"
    if (amendment["base_config_sha256"] != LOCKED_FILES[CONFIG] or amendment["model"] != MODEL
            or sha256_file(probe_path) != amendment["probe_report_sha256"]):
        raise RebuildBlocked("X1 Dev model verification dependencies changed")
    probe = read_json(probe_path)
    if (probe["status"] != "TEMPERATURE_RANGE_VERIFIED" or probe["model"] != MODEL
            or probe["temperature_zero"]["model_version"] != amendment["expected_model_version"]
            or probe["pricing"] != amendment["pricing"]):
        raise RebuildBlocked("X1 Dev model verification report is incompatible")
    registered = yaml.safe_load(CONFIG.read_bytes())
    sample_report.update(gold_adjudicated_sha256=gold_sha, amendment_sha256=amendment_sha)
    return sample, sample_report, amendment, registered


def _dev_attempt_limit(registration: dict[str, Any]) -> int:
    gold_primary_attempts = registration["sampling"]["gold_set_size"] * registration["extractor"]["max_attempts_per_article"]
    return registration["budget"]["planned_attempts_max"] - gold_primary_attempts


def _token_price(input_tokens: int, output_tokens: int, prices: dict[str, Any]) -> Decimal:
    return (Decimal(prices["input"]) * input_tokens + Decimal(prices["output"]) * output_tokens) / 1_000_000


def _usage_cost(usage: Any, prices: dict[str, Any]) -> Decimal | None:
    if usage is None:
        return None
    if not isinstance(usage, dict) or usage.get("serviceTier", "standard").lower() != "standard":
        raise RebuildBlocked("X1_UNEXPECTED_BILLING_TIER")
    prompt, total = usage.get("promptTokenCount"), usage.get("totalTokenCount")
    candidate, thought = usage.get("candidatesTokenCount", 0), usage.get("thoughtsTokenCount", 0)
    if any(type(value) is not int or value < 0 for value in (prompt, total, candidate, thought)) or total < prompt:
        raise RebuildBlocked("X1_INVALID_USAGE_METADATA")
    return _token_price(prompt, max(total - prompt, candidate + thought), prices)


def _attempts(prices: dict[str, Any]) -> tuple[int, Decimal, Decimal]:
    reservations = sorted((RUN / "attempts").glob("*/reservation.json"))
    reserved = measured = Decimal(0)
    for path in reservations:
        cost = Decimal(read_json(path)["reserved_usd"])
        reserved += cost
        result_path = path.with_name("result.json")
        if not result_path.is_file():
            raise RebuildBlocked("X1_INTERRUPTED_ATTEMPT_REQUIRES_REVIEW")
        usage_cost = _usage_cost(read_json(result_path)["usage"], prices)
        if usage_cost is not None and usage_cost > cost:
            raise RebuildBlocked("X1_USAGE_EXCEEDS_RESERVATION")
        measured += usage_cost or Decimal(0)
    return len(reservations), reserved, measured


def _prompt_for_round(revision: int, prompt_path: Path | None, base_prompt: str) -> str:
    if revision == 0 and prompt_path is None:
        return base_prompt
    if revision == 0 or prompt_path is None:
        raise RebuildBlocked("X1 prompt path is required only for revisions 1 and 2")
    prior = read_json(RUN / "dev" / f"v{revision}" / "report.json")
    if prior["status"] != "FAIL" or prior["articles_attempted"] != DEV_COUNT:
        raise RebuildBlocked("X1 revision requires a completed Dev round with mechanical failures")
    prompt = prompt_path.read_bytes().decode("utf-8")
    if sha256_text(prompt) == prior["prompt_template_sha256"]:
        raise RebuildBlocked("X1 revision must change the prompt")
    return prompt


def run_dev(revision: int, prompt_path: Path | None, *, preflight: bool = False) -> dict[str, Any]:
    sample, inputs, amendment, registration = _registration()
    prices = amendment["pricing"]
    probe = read_json(RUN / "model_probe_31" / "report.json")
    probe_reserved = Decimal(probe["total_reserved_usd"])
    floor = Decimal(registration["budget"]["worst_case_per_attempt_usd"])
    hard_cap = Decimal(registration["budget"]["hard_cap_usd"])
    limit = _dev_attempt_limit(registration)
    gold_primary_attempts = registration["budget"]["planned_attempts_max"] - limit
    gold_reserve = floor * (gold_primary_attempts + GOLD_DETERMINISM_REPEATS)
    budget = hard_cap - probe_reserved - gold_reserve
    relations = list(yaml.safe_load(ONTOLOGY.read_bytes())["relations"])
    extractor = registration["extractor"]
    prompt = _prompt_for_round(revision, prompt_path, extractor["prompt_template"])
    resolved = {**extractor, "prompt_template": prompt, "relations": relations, "model": MODEL}
    prompt_sha = sha256_text(prompt)
    round_dir = RUN / "dev" / f"v{revision + 1}"
    bodies = [(row, verified_body(SAMPLE, "dev", row)) for row in sample["dev"]]
    requests_to_send = [(row, body, request_payload(body, resolved, evidence_text=True)) for row, body in bodies]
    common = {
        **inputs, **provenance(), "stage": "x1_dev_prompt", "seed": None,
        "prompt_revision": revision, "prompt_template_sha256": prompt_sha,
        "resolved_config_sha256": sha256_json(resolved), "base_config_sha256": LOCKED_FILES[CONFIG],
        "model": MODEL, "expected_model_version": amendment["expected_model_version"], "temperature_requested": 0,
        "pricing": prices, "pilot_hard_cap_usd": str(hard_cap),
        "dev_generation_attempts_ceiling": limit, "dev_request_reservation_ceiling_usd": str(budget),
        "probe_reserved_usd": str(probe_reserved), "reserved_for_gold_usd": str(gold_reserve),
        "gold_primary_attempts_reserved": gold_primary_attempts,
    }
    if preflight:
        return {**common, "status": "PREFLIGHT_PASS", "dev_payloads_verified": len(requests_to_send)}
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RebuildBlocked("GEMINI_API_KEY is not configured in the process")
    endpoint = f"https://generativelanguage.googleapis.com/{API_VERSION}/models/{MODEL}"
    headers = {"x-goog-api-key": key}
    last_generation = 0.0

    def post(action: str, data: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        response = requests.post(f"{endpoint}:{action}", headers=headers, json=data, timeout=120, allow_redirects=False)
        if response.status_code != 200:
            return response.status_code, {}
        try:
            raw = response.json()
        except ValueError:
            return response.status_code, {}
        return response.status_code, raw if isinstance(raw, dict) else {}

    def transport(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        nonlocal last_generation
        time.sleep(max(0.0, 6.1 - (time.monotonic() - last_generation)))
        last_generation = time.monotonic()
        return post("generateContent", payload)

    with exclusive_artifact_lock(RUN / "dev_stage"):
        report_path = round_dir / "report.json"
        if report_path.is_file():
            existing = read_json(report_path)
            if existing["prompt_template_sha256"] != prompt_sha:
                raise RebuildBlocked("X1_DEV_ROUND_ALREADY_BOUND_TO_ANOTHER_PROMPT")
            return existing
        _attempts(prices)
        write_json_immutable(round_dir / "prompt.json", {"prompt_template": prompt, "sha256": prompt_sha})
        batches = []
        checks = []
        block = None
        for row, body, payload in requests_to_send:
            path = row["file"]
            payload_sha = sha256_json(payload)

            def reserve(request: dict[str, Any]) -> Decimal:
                try:
                    status, raw = post("countTokens", {"generateContentRequest": {"model": f"models/{MODEL}", **request}})
                except requests.RequestException:
                    raise RebuildBlocked("X1_COUNT_TOKENS_TRANSPORT_ERROR") from None
                tokens = raw.get("totalTokens")
                if status != 200 or type(tokens) is not int or tokens <= 0:
                    raise RebuildBlocked(f"X1_COUNT_TOKENS_HTTP_{status}")
                schema = request["generationConfig"]["responseJsonSchema"]
                # CountTokens can omit the response schema. Keep its serialized byte count plus envelope headroom.
                input_bound = tokens + len(json.dumps(schema, ensure_ascii=True).encode("utf-8")) + 1024
                output_bound = request["generationConfig"]["maxOutputTokens"]
                amount = max(floor, _token_price(input_bound, output_bound, prices))
                write_json_immutable(round_dir / "token_counts" / f"{payload_sha}.json", {
                    "payload_sha256": payload_sha, "counted_input_tokens": tokens,
                    "input_tokens_with_headroom": input_bound, "max_output_tokens": output_bound,
                    "reserved_usd_per_attempt": str(amount),
                })
                return amount

            captured: dict[str, Any] = {}
            status = "OK"
            try:
                captured = capture(
                    RUN, f"{path}/prompt-v{revision + 1}/{MODEL}", payload, body, relations, transport=transport,
                    reserve=reserve, budget_usd=budget, max_attempts=limit,
                    expected_model_version=amendment["expected_model_version"],
                )
            except RebuildBlocked as error:
                status = str(error)
                if not status.startswith("GEMINI_"):
                    block = status
            attempt_count, reserved, estimated = _attempts(prices)
            claims = captured.get("claims", [])
            batches.append({"status": status, "claims": claims, "blocked": block is not None})
            checks.append({
                "file": path, "item_id": row["item_id"], "text_sha256": row["text_sha256"],
                "payload_sha256": payload_sha, "status": status, **_article_counts(claims),
                "attempt_result_sha256": captured.get("attempt_result_sha256"),
            })
            if block:
                break
        report = {
            **common, **summarize_dev(batches), "blocker": block, "created_at_real": utc_now_iso(),
            "per_article": checks, "dev_attempts_cumulative": attempt_count,
            "dev_reserved_usd_cumulative": str(reserved), "dev_usage_estimated_usd_cumulative": str(estimated),
            "pilot_reserved_usd_including_probe": str(reserved + probe_reserved),
            "gold_requests": 0,
        }
        write_json_immutable(report_path, report)
        record_paths = [report_path, round_dir / "prompt.json", *sorted((round_dir / "token_counts").glob("*.json"))]
        write_json_immutable(round_dir / "run_manifest.json", {
            "stage": "x1_dev_prompt", **provenance(), "seed": None,
            "config_hash": common["resolved_config_sha256"],
            "inputs": {"sample_manifest": inputs["sample_manifest_sha256"],
                       "gold_lock": inputs["gold_adjudicated_sha256"], "amendment": inputs["amendment_sha256"],
                       **{row["file"]: row["text_sha256"] for row in sample["dev"]}},
            "outputs": {item.relative_to(RUN).as_posix(): sha256_file(item) for item in record_paths},
        })
        return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", type=int, choices=(0, 1, 2), default=0)
    parser.add_argument("--prompt-template", type=Path)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    try:
        report = run_dev(args.revision, args.prompt_template, preflight=args.preflight)
    except (OSError, RebuildBlocked, ValueError) as error:
        parser.exit(2, f"X1 Dev stopped: {error}\n")
    summary = {key: value for key, value in report.items() if key != "per_article"}
    print(json.dumps(summary, ensure_ascii=True, sort_keys=True, indent=2))
    return 0 if report["status"] in {"PASS", "PREFLIGHT_PASS"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
