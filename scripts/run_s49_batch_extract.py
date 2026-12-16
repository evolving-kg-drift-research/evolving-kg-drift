"""Resumable Stage 4.9 batch claim extractor for gemini-3.5-flash-lite + frozen prompt_dev10_v4b.

Features:
- Reads GEMINI_API_KEY solely from os.environ (NEVER reads .env in code)
- Immutable SHA-256 cache per (model, prompt_sha256, body_text_sha256)
- Circuit-breaker: stops cleanly after N consecutive HTTP 429/503 errors
- Validates every claim against Ontology 2.0 strict domain/range + required_attributes + verbatim span.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import time
from typing import Any

from run_s49_gemini_dev10 import ONTOLOGY_2_0_RULES, PROMPTS
from run_s49_gemini_smoke_test import _call_google_api, _extract_json_object

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-queue", type=Path, required=True, help="JSONL of INCLUDE articles")
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--prompt-version", default="v5", choices=sorted(PROMPTS.keys()))
    parser.add_argument("--max-consecutive-errors", type=int, default=5)
    parser.add_argument("--delay-seconds", type=float, default=4.2)
    parser.add_argument("--limit", type=int, default=0, help="0 = process all")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--retry-corrupt-cache",
        action="store_true",
        help="Quarantine unparseable cached responses to cache_corrupt_quarantine/ (INV-03) and re-fetch",
    )
    args = parser.parse_args()

    prompt_template = PROMPTS[args.prompt_version]
    rows = [
        json.loads(line)
        for line in args.input_queue.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if args.limit > 0:
        rows = rows[: args.limit]

    prompt_sha = hashlib.sha256(prompt_template.encode("utf-8")).hexdigest()
    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "model_id": args.model,
                    "prompt_version": args.prompt_version,
                    "prompt_sha256": prompt_sha,
                    "articles_queued": len(rows),
                },
                indent=2,
            )
        )
        return 0

    raw_keys = os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GEMINI_API_KEYS", "").strip()
    api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
    if not api_keys:
        raise SystemExit("GEMINI_API_KEY is not set in os.environ (never read .env in code).")

    key_idx = 0
    exhausted_keys: set[int] = set()
    print(f"Loaded {len(api_keys)} API key(s) from environment; starting with key slot 1/{len(api_keys)}.", flush=True)

    cache_dir = args.out_dir / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_claims_path = args.out_dir / "extracted_claims.jsonl"

    already_written: set[str] = set()
    if out_claims_path.is_file():
        for line in out_claims_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                already_written.add(str(json.loads(line)["body_variant_id"]))

    consecutive_errors = 0
    stats = {
        "prompt_version": args.prompt_version,
        "prompt_sha256": prompt_sha,
        "key_pool_size": len(api_keys),
        "active_key_slot": key_idx + 1,
        "skipped_already_written": 0,
        "processed": 0,
        "cache_hits": 0,
        "claims": 0,
        "span_ok": 0,
        "strict_ok": 0,
        "errors": 0,
    }

    for row in rows:
        bvid = row["body_variant_id"]
        if bvid in already_written:
            stats["skipped_already_written"] += 1
            continue
        body_text = (args.workspace / row["body_file"]).read_text(encoding="utf-8")
        prompt = prompt_template.replace("__ARTICLE__", body_text)
        cache_key = hashlib.sha256(
            json.dumps(
                {"provider": "google_generative_language", "model": args.model, "prompt": prompt},
                sort_keys=True,
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()
        cache_path = cache_dir / f"{cache_key}.json"

        try:
            use_cache = cache_path.is_file()
            if use_cache:
                raw_response = json.loads(cache_path.read_text(encoding="utf-8"))["raw_response"]
                parts = ((raw_response.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                text_out = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
                try:
                    parsed = _extract_json_object(text_out)
                    stats["cache_hits"] += 1
                except json.JSONDecodeError:
                    if not args.retry_corrupt_cache:
                        raise
                    q_dir = args.out_dir / "cache_corrupt_quarantine"
                    q_dir.mkdir(parents=True, exist_ok=True)
                    cache_path.replace(q_dir / cache_path.name)
                    use_cache = False
            if not use_cache:
                raw_response = None
                while True:
                    if len(exhausted_keys) >= len(api_keys):
                        raise RuntimeError("ALL_API_KEYS_EXHAUSTED")
                    while key_idx in exhausted_keys:
                        key_idx = (key_idx + 1) % len(api_keys)
                    stats["active_key_slot"] = key_idx + 1
                    try:
                        _, raw_response = _call_google_api(
                            model_id=args.model,
                            prompt=prompt,
                            api_key=api_keys[key_idx],
                        )
                        break
                    except Exception as api_exc:  # noqa: BLE001
                        msg = str(api_exc)
                        is_quota = (
                            "HTTP 429" in msg
                            or "RESOURCE_EXHAUSTED" in msg
                            or "quota" in msg.lower()
                        )
                        if is_quota and len(api_keys) > 1:
                            exhausted_keys.add(key_idx)
                            print(
                                f"Key slot {key_idx + 1}/{len(api_keys)} hit quota/429; "
                                f"exhausted={len(exhausted_keys)}/{len(api_keys)}.",
                                flush=True,
                            )
                            if len(exhausted_keys) >= len(api_keys):
                                raise RuntimeError("ALL_API_KEYS_EXHAUSTED") from api_exc
                            key_idx = (key_idx + 1) % len(api_keys)
                            print(f"Rotating to key slot {key_idx + 1}/{len(api_keys)}.", flush=True)
                            continue
                        raise
                assert raw_response is not None
                cache_path.write_text(
                    json.dumps(
                        {
                            "cache_key": cache_key,
                            "model_id": args.model,
                            "prompt_sha256": prompt_sha,
                            "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                            "raw_response": raw_response,
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                time.sleep(args.delay_seconds)
                parts = ((raw_response.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                text_out = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
                parsed = _extract_json_object(text_out)

            consecutive_errors = 0
            claims: list[dict[str, Any]] = parsed.get("claims") if isinstance(parsed, dict) else []
            if not isinstance(claims, list):
                claims = []

            valid_claims = []
            for c in claims:
                if not isinstance(c, dict):
                    continue
                q = c.get("evidence_quote")
                span_ok = isinstance(q, str) and bool(q) and q in body_text
                rel = c.get("relation_id")
                st, ot = c.get("subject_type"), c.get("object_type")
                attrs = c.get("attributes") if isinstance(c.get("attributes"), dict) else {}
                strict_ok = False
                if rel in ONTOLOGY_2_0_RULES:
                    s_ok, o_ok, req_attrs = ONTOLOGY_2_0_RULES[rel]
                    strict_ok = st in s_ok and ot in o_ok and all(bool(attrs.get(k)) for k in req_attrs)
                stats["claims"] += 1
                if span_ok:
                    stats["span_ok"] += 1
                if strict_ok:
                    stats["strict_ok"] += 1
                valid_claims.append({**c, "span_verified": span_ok, "strict_ontology_valid": strict_ok})

            with out_claims_path.open("a", encoding="utf-8") as fh:
                fh.write(
                    json.dumps(
                        {
                            "body_variant_id": bvid,
                            "body_text_sha256": row["body_text_sha256"],
                            "cache_key": cache_key,
                            "claims": valid_claims,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
            stats["processed"] += 1
        except Exception as exc:  # noqa: BLE001
            stats["errors"] += 1
            if str(exc) == "ALL_API_KEYS_EXHAUSTED":
                print("Circuit breaker triggered; all API keys exhausted (safe to resume).", flush=True)
                break
            consecutive_errors += 1
            print(f"ERROR on {bvid}: {exc}", flush=True)
            if consecutive_errors >= args.max_consecutive_errors:
                print("Circuit breaker triggered; stopping cleanly (safe to resume).", flush=True)
                break
            time.sleep(15.0)

    (args.out_dir / "batch_summary.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
