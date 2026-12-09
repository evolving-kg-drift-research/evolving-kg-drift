"""Evaluate Stage 4.9 extraction (gemini-3.5-flash-lite + PROMPT_TEMPLATE_V4B) on canonical Gold-50 Ontology 2.0.

Reads GEMINI_API_KEY solely from os.environ (NEVER reads .env in Python code).
Uses immutable per-article SHA-256 cache under outputs/s49_gold50_v20_eval/cache/.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_s49_gemini_dev10 import PROMPTS  # noqa: E402
from run_s49_gemini_smoke_test import _call_google_api, _extract_json_object  # noqa: E402

REPO_ROOT = SCRIPT_DIR.parent
X1_DIR = REPO_ROOT / "outputs" / "x1_reextraction_pilot" / "20261118T054022Z_c4f94cf0"
GOLD_CANONICAL = REPO_ROOT / "outputs" / "s49_gold_v20_migration" / "gold50_v20_canonical.json"
OUT_DIR = REPO_ROOT / "outputs" / "s49_gold50_v20_eval"
CACHE_DIR = OUT_DIR / "cache"
MODEL_NAME = "gemini-3.5-flash-lite"

ALLOWED_ENTITY_TYPES = {"Organization", "AI_Model", "Product", "Software", "Platform", "Person"}
ALLOWED_RELATIONS = {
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
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).casefold()


def _ent_relaxed_match(a: str, b: str) -> bool:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return False
    if na == nb or na in nb or nb in na:
        return True
    ta, tb = set(na.split()), set(nb.split())
    inter = len(ta & tb)
    denom = min(len(ta), len(tb))
    return denom > 0 and (inter / denom) >= 0.5


def _score_counts(tp: int, fp: int, fn: int) -> dict[str, Any]:
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * p * r / (p + r) if (p + r) else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(p, 4),
        "recall": round(r, 4),
        "f1": round(f1, 4),
    }


def _call_with_cache(
    article_code: str, article_text: str, api_key: str, prompt_version: str
) -> dict[str, Any]:
    template = PROMPTS[prompt_version]
    prompt = template.replace("__ARTICLE__", article_text)
    cache_key = hashlib.sha256(f"{MODEL_NAME}|{prompt_version}|{prompt}".encode("utf-8")).hexdigest()
    cache_path = CACHE_DIR / f"{article_code}_{prompt_version}_{cache_key[:16]}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    last_err = ""
    for attempt in range(4):
        try:
            status, raw_response = _call_google_api(
                model_id=MODEL_NAME,
                prompt=prompt,
                api_key=api_key,
                max_output_tokens=4096,
                max_retries=1,
            )
        except RuntimeError as exc:
            last_err = str(exc)[:240]
            time.sleep(15.0 * (attempt + 1))
            continue
        if status == 200 and isinstance(raw_response, dict):
            candidates = raw_response.get("candidates") or []
            raw_text = ""
            if candidates:
                parts = (candidates[0].get("content") or {}).get("parts") or []
                raw_text = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
            parsed = _extract_json_object(raw_text) if raw_text else {}
            result = {
                "article_code": article_code,
                "model": MODEL_NAME,
                "prompt_version": prompt_version,
                "http_status": 200,
                "claims": parsed.get("claims", []) if isinstance(parsed, dict) else [],
                "cache_key": cache_key,
            }
            cache_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            time.sleep(4.2)
            return result
        last_err = f"HTTP {status}: {str(raw_response)[:200]}"
        if status in (429, 500, 503):
            time.sleep(15.0 * (attempt + 1))
        else:
            break
    return {
        "article_code": article_code,
        "model": MODEL_NAME,
        "prompt_version": prompt_version,
        "http_status": -1,
        "error": last_err,
        "claims": [],
        "cache_key": cache_key,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt-version", default="v4b", choices=sorted(PROMPTS.keys()))
    args = parser.parse_args()
    prompt_version: str = args.prompt_version

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("Missing GEMINI_API_KEY in environment")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    gold_data = json.loads(GOLD_CANONICAL.read_text(encoding="utf-8"))
    articles = gold_data["articles"]

    http_ok = 0
    http_errors: list[str] = []
    total_pred_claims = 0
    span_verified = 0
    strict_onto_valid = 0

    strict_tp = strict_fp = strict_fn = 0
    relax_tp = relax_fp = relax_fn = 0
    per_rel_strict: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    per_rel_relax: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    preds_jsonl_lines: list[str] = []

    for art in articles:
        code = str(art["code"])
        aid = str(art["article_id"])
        body_text = (X1_DIR / str(art["file"])).read_text(encoding="utf-8")
        res = _call_with_cache(code, body_text, api_key, prompt_version)
        if res.get("http_status") == 200:
            http_ok += 1
        else:
            http_errors.append(f"{code}: {res.get('error', 'unknown')}")

        raw_claims = res.get("claims") or []
        dedup_preds: list[dict[str, Any]] = []
        seen_p: set[tuple[str, str, str]] = set()
        for c in raw_claims:
            if not isinstance(c, dict):
                continue
            total_pred_claims += 1
            ev = str(c.get("evidence_quote") or "").strip()
            if ev and ev in body_text:
                span_verified += 1
            rel = str(c.get("relation_id") or "").strip()
            st = str(c.get("subject_type") or "").strip()
            ot = str(c.get("object_type") or "").strip()
            if rel in ALLOWED_RELATIONS and st in ALLOWED_ENTITY_TYPES and ot in ALLOWED_ENTITY_TYPES:
                strict_onto_valid += 1
            subj = str(c.get("subject") or "").strip()
            obj = str(c.get("object") or "").strip()
            pk = (_norm(subj), rel, _norm(obj))
            if pk not in seen_p and rel in ALLOWED_RELATIONS and subj and obj:
                seen_p.add(pk)
                dedup_preds.append({"subject": subj, "relation": rel, "object": obj})

        preds_jsonl_lines.append(
            json.dumps({"code": code, "article_id": aid, "http_status": res.get("http_status"), "predictions": dedup_preds}, ensure_ascii=False)
        )

        gold_facts = [
            {"subject": str(f["subject"]), "relation": str(f["relation"]), "object": str(f["object"])}
            for f in art["facts"]
        ]

        # Strict exact match
        g_set = {(_norm(f["subject"]), f["relation"], _norm(f["object"])) for f in gold_facts}
        p_set = {(_norm(f["subject"]), f["relation"], _norm(f["object"])) for f in dedup_preds}
        for k in g_set & p_set:
            strict_tp += 1
            per_rel_strict[k[1]]["tp"] += 1
        for k in p_set - g_set:
            strict_fp += 1
            per_rel_strict[k[1]]["fp"] += 1
        for k in g_set - p_set:
            strict_fn += 1
            per_rel_strict[k[1]]["fn"] += 1

        # Relaxed containment match (1-to-1 greedy)
        matched_g: set[int] = set()
        matched_p: set[int] = set()
        for pi, pf in enumerate(dedup_preds):
            for gi, gf in enumerate(gold_facts):
                if gi in matched_g:
                    continue
                if (
                    pf["relation"] == gf["relation"]
                    and _ent_relaxed_match(pf["subject"], gf["subject"])
                    and _ent_relaxed_match(pf["object"], gf["object"])
                ):
                    matched_g.add(gi)
                    matched_p.add(pi)
                    relax_tp += 1
                    per_rel_relax[gf["relation"]]["tp"] += 1
                    break
        for pi, pf in enumerate(dedup_preds):
            if pi not in matched_p:
                relax_fp += 1
                per_rel_relax[pf["relation"]]["fp"] += 1
        for gi, gf in enumerate(gold_facts):
            if gi not in matched_g:
                relax_fn += 1
                per_rel_relax[gf["relation"]]["fn"] += 1

    suffix = "" if prompt_version == "v4b" else f"_{prompt_version}"
    (OUT_DIR / f"gold50_v20_predictions{suffix}.jsonl").write_text("\n".join(preds_jsonl_lines) + "\n", encoding="utf-8")

    report = {
        "model": MODEL_NAME,
        "prompt_version": prompt_version,
        "articles_total": len(articles),
        "http_200_count": http_ok,
        "http_errors": http_errors,
        "total_pred_claims_raw": total_pred_claims,
        "span_verified_rate": round(span_verified / total_pred_claims, 4) if total_pred_claims else 0.0,
        "strict_ontology_valid_rate": round(strict_onto_valid / total_pred_claims, 4) if total_pred_claims else 0.0,
        "strict_micro": _score_counts(strict_tp, strict_fp, strict_fn),
        "relaxed_micro": _score_counts(relax_tp, relax_fp, relax_fn),
        "per_relation_strict": {
            rel: _score_counts(c["tp"], c["fp"], c["fn"]) for rel, c in sorted(per_rel_strict.items())
        },
        "per_relation_relaxed": {
            rel: _score_counts(c["tp"], c["fp"], c["fn"]) for rel, c in sorted(per_rel_relax.items())
        },
    }
    (OUT_DIR / f"gold50_v20_eval_report{suffix}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
