"""Run Stage 4.9 Q6 Step 1 (1 Dev article smoke test) on Google Generative Language API (gemma-4-31b-it).

Strictly follows configs/s49_dev_hosted_extractor_pilot_gemini_v1.yaml:
- Reads GEMINI_API_KEY solely from os.environ (NEVER reads .env in code)
- Sends public article text (D01.txt) + instructions + Ontology 2.0 only (NO gold labels, NO secrets)
- Writes immutable SHA-256 cache + call_log.jsonl and stops immediately after 1 article.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ONTOLOGY = ROOT / "config/ontology.yaml"
DEFAULT_ARTICLE = ROOT / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/dev/D01.txt"
DEFAULT_OUT_DIR = ROOT / "outputs/s49_dev_hosted_pilot_gemini"
DEFAULT_MODEL = "gemma-4-31b-it"


def _parse_ontology(text: str) -> tuple[list[str], list[str]]:
    section = ""
    entity_types: list[str] = []
    relations: list[str] = []
    for line in text.splitlines():
        if re.match(r"^entity_types\s*:", line):
            section = "entity_types"
            continue
        if re.match(r"^relations\s*:", line):
            section = "relations"
            continue
        if re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*\s*:", line):
            section = ""
            continue
        if section == "entity_types":
            m_list = re.match(r"^\s*-\s*([A-Za-z_][A-Za-z0-9_]*)\s*$", line)
            if m_list:
                entity_types.append(m_list.group(1))
        elif section == "relations":
            m_map = re.match(r"^  ([a-zA-Z_][a-zA-Z0-9_]*)\s*:", line)
            if m_map:
                relations.append(m_map.group(1))
    if len(entity_types) != 6:
        raise RuntimeError(f"Expected 6 Ontology 2.0 entity_types, got {len(entity_types)}: {entity_types}")
    if len(relations) != 11:
        raise RuntimeError(f"Expected 11 Ontology 2.0 relations, got {len(relations)}: {relations}")
    return entity_types, relations


def _build_prompt(article_text: str, entity_types: list[str], relations: list[str]) -> str:
    return (
        "You are an information extraction assistant for an AI & Technology Knowledge Graph.\n"
        "Extract ONLY explicitly stated, factual (asserted) claims from the Vietnamese news article below.\n"
        f"Allowed entity types: {', '.join(entity_types)}\n"
        f"Allowed relation_id values (Ontology 2.0): {', '.join(relations)}\n"
        "Rules:\n"
        "1. Every claim MUST include an exact verbatim substring `evidence_quote` copied from the article.\n"
        "2. Do not infer or speculate. Distinguish `developed_by` from `released_by`.\n"
        "3. Return strictly a single JSON object (no markdown fences) with key `claims` "
        "(list of objects with keys: `subject`, `subject_type`, `relation_id`, `object`, `object_type`, "
        "`evidence_quote`, `attributes`).\n\n"
        "ARTICLE:\n"
        f"{article_text}"
    )


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if 0 <= start < end:
            candidate = cleaned[start : end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                repaired = re.sub(r",(\s*[}\]])", r"\1", candidate)
                try:
                    return json.loads(repaired)
                except json.JSONDecodeError:
                    # Strictly scoped repairs for known LLM closing-bracket & \uXXXX typos
                    repaired2 = re.sub(r"}\s*>\s*}\s*$", "}\n  ]\n}", repaired)
                    repaired2 = re.sub(r"\}\]\s*\?\s*\}\s*$", "}]}", repaired2)
                    repaired2 = re.sub(r"\\u(?![0-9a-fA-F]{4})", r"\\\\u", repaired2)
                    return json.loads(repaired2)
        raise


def _call_google_api(
    *,
    model_id: str,
    prompt: str,
    api_key: str,
    max_output_tokens: int = 4096,
    max_retries: int = 2,
) -> tuple[int, dict[str, Any]]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": max_output_tokens},
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 2):
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120.0) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:400]
            retryable = exc.code == 429 or 500 <= exc.code < 600
            last_err = RuntimeError(f"HTTP {exc.code} on attempt {attempt}: {err_body}")
            if not retryable or attempt > max_retries:
                raise last_err from exc
            time.sleep(min(2.0 ** (attempt - 1), 8.0))
        except Exception as exc:  # noqa: BLE001
            last_err = RuntimeError(f"{type(exc).__name__} on attempt {attempt}: {exc}")
            if attempt > max_retries:
                raise last_err from exc
            time.sleep(min(2.0 ** (attempt - 1), 8.0))
    assert last_err is not None
    raise last_err


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--ontology", type=Path, default=DEFAULT_ONTOLOGY)
    parser.add_argument("--article", type=Path, default=DEFAULT_ARTICLE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not set in os.environ (never read .env in code).")

    entity_types, relations = _parse_ontology(args.ontology.read_text(encoding="utf-8"))
    article_text = args.article.read_text(encoding="utf-8")
    prompt = _build_prompt(article_text, entity_types, relations)

    cache_key = hashlib.sha256(
        json.dumps(
            {"provider": "google_generative_language", "model": args.model, "prompt": prompt},
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()

    cache_path = args.out_dir / "cache" / f"{cache_key}.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)

    if cache_path.is_file():
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        http_status = 200
        raw_response = cached["raw_response"]
        cache_hit = True
    else:
        http_status, raw_response = _call_google_api(model_id=args.model, prompt=prompt, api_key=api_key)
        cache_hit = False
        cache_path.write_text(
            json.dumps(
                {
                    "cache_key": cache_key,
                    "model_id": args.model,
                    "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "raw_response": raw_response,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    candidates = raw_response.get("candidates") or []
    text_out = ""
    if candidates:
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text_out = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
    parsed = _extract_json_object(text_out)
    claims = parsed.get("claims") if isinstance(parsed, dict) else []
    if not isinstance(claims, list):
        claims = []
    span_verified = sum(
        1
        for c in claims
        if isinstance(c, dict)
        and isinstance(c.get("evidence_quote"), str)
        and c["evidence_quote"]
        and c["evidence_quote"] in article_text
    )
    usage = raw_response.get("usageMetadata") or {}
    call_rec = {
        "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "provider": "google_generative_language",
        "model_id": args.model,
        "is_smoke_test": True,
        "cache_key": cache_key,
        "cache_hit": cache_hit,
        "http_status": http_status,
        "usage_metadata": usage,
        "claims_count": len(claims),
        "span_verified_count": span_verified,
    }
    log_path = args.out_dir / "call_log.jsonl"
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(call_rec, ensure_ascii=False) + "\n")

    report = {
        "article_path": str(args.article.relative_to(ROOT)),
        "article_chars": len(article_text),
        "entity_types_count": len(entity_types),
        "relations_count": len(relations),
        **call_rec,
        "claims_preview": claims[:3],
    }
    report_path = args.out_dir / "step1_smoke_test_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
