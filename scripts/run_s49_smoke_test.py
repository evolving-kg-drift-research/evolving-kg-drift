"""Run Stage 4.9 Q6 Step 1 (1 Dev article smoke test) on Meta Responses API.

Strictly follows configs/s49_dev_hosted_extractor_pilot_v1.yaml:
- Single model: muse-spark-1.3-contributor
- Reads META_LLM_API_KEY solely from os.environ (NEVER reads .env in code)
- Sends public article text + instructions + Ontology 2.0 only (NO gold labels, NO secrets)
- Marks is_smoke_test=True and stops immediately after 1 article.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.llm_adapter import (  # noqa: E402
    MetaPricing,
    MetaResponsesAdapter,
)

DEFAULT_CONFIG = ROOT / "configs/s49_dev_hosted_extractor_pilot_v1.yaml"
DEFAULT_ONTOLOGY = ROOT / "config/ontology.yaml"
DEFAULT_ARTICLE = ROOT / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/dev/D01.txt"
DEFAULT_REPORT = ROOT / "outputs/s49_dev_hosted_pilot/step1_smoke_test_report.json"


def _extract_ontology_lists(ontology: dict) -> tuple[list[str], list[str]]:
    raw_entities = ontology.get("entity_types") or []
    entity_types = (
        list(raw_entities.keys()) if isinstance(raw_entities, dict) else [str(x) for x in raw_entities]
    )
    raw_relations = ontology.get("relations") or {}
    relations = (
        list(raw_relations.keys()) if isinstance(raw_relations, dict) else [str(x) for x in raw_relations]
    )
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
        "3. Return strictly a single JSON object with key `claims` (a list of objects with keys: "
        "`subject`, `subject_type`, `relation_id`, `object`, `object_type`, `evidence_quote`, `attributes`).\n\n"
        "ARTICLE:\n"
        f"{article_text}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--ontology", type=Path, default=DEFAULT_ONTOLOGY)
    parser.add_argument("--article", type=Path, default=DEFAULT_ARTICLE)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    ontology = yaml.safe_load(args.ontology.read_text(encoding="utf-8"))
    entity_types, relations = _extract_ontology_lists(ontology)
    article_text = args.article.read_text(encoding="utf-8")
    prompt = _build_prompt(article_text, entity_types, relations)

    out_dir = ROOT / cfg.get("outputs_dir", "outputs/s49_dev_hosted_pilot/")
    pricing_cfg = cfg["pricing"]
    adapter = MetaResponsesAdapter(
        model=cfg["model"]["model_id"],
        endpoint=cfg["model"]["endpoint"],
        max_output_tokens=int(cfg["execution_config"]["max_output_tokens"]),
        reasoning_effort=cfg["execution_config"].get("reasoning_effort"),
        prompt_version="s49-smoke-v1",
        ontology_version=str(cfg["ontology"]["version"]),
        pricing=MetaPricing(
            input_usd_per_1m=float(pricing_cfg["input_tokens"]),
            cached_input_usd_per_1m=float(pricing_cfg["cached_input_tokens"]),
            output_usd_per_1m=float(pricing_cfg["output_tokens"]),
            as_of_date=str(pricing_cfg["as_of_date"]),
            source=str(pricing_cfg["source"]),
        ),
        budget_cap_usd=float(cfg["budget"]["hard_cap_usd"]),
        budget_warning_ratio=float(cfg["budget"]["warning_threshold_ratio"]),
        max_retries=int(cfg["execution_config"]["max_retries"]),
        cache_dir=out_dir / "cache",
        call_log_path=out_dir / "call_log.jsonl",
        is_smoke_test=True,
        api_key_env_var=cfg["model"]["api_key_env_var"],
    )

    parsed = adapter(prompt)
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
    rec = adapter.last_call_record or {}
    report = {
        "article_path": str(args.article.relative_to(ROOT)),
        "article_chars": len(article_text),
        "entity_types_count": len(entity_types),
        "relations_count": len(relations),
        "is_smoke_test": True,
        "model_id": cfg["model"]["model_id"],
        "http_status": rec.get("http_status"),
        "cache_hit": rec.get("cache_hit"),
        "cache_key": rec.get("cache_key"),
        "usage": rec.get("usage"),
        "usd_cost": rec.get("usd_cost"),
        "cumulative_usd_cost": rec.get("cumulative_usd_cost"),
        "budget_cap_usd": rec.get("budget_cap_usd"),
        "claims_count": len(claims),
        "span_verified_count": span_verified,
        "parsed_keys": sorted(parsed.keys()) if isinstance(parsed, dict) else [],
        "claims_preview": claims[:3],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
