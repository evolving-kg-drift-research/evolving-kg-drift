"""Offline, read-only reconciliation of the 2026-12-12 Stage 4.9 A1 delivery."""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from run_s49_gemini_dev10 import DEFAULT_MODEL, ONTOLOGY_2_0_RULES, PROMPTS
from run_s49_gemini_smoke_test import _extract_json_object

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import (  # noqa: E402
    canonical_json, get_git_info, sha256_file, sha256_json, sha256_text, utc_now_iso,
)
from kg_pipeline.stage_4_10_to_4_18_prod import (  # noqa: E402
    APPROVED_SOURCES, MANUAL, RULE_VERSION_Q7, claim_assertion, claim_lineage, ground_claim_exact_span,
    load_ontology_v2_rules, validate_claim_ontology_v2,
)

S46 = ROOT / "outputs/m1_s46_production_20261209"
V5_DIR = ROOT / "outputs/m1_s49_production_v5_20261209"
A1 = ROOT / "outputs/m1_s49_production_v5_a1_20261212"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
CANDIDATES = ROOT / "docs/audit/S49-MANUAL-20261212/candidates.json"
ONTOLOGY = ROOT / "config/ontology.yaml"
Row = dict[str, Any]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def rows(path: Path) -> list[Row]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def indexed(records: list[Row], expected: int) -> dict[str, Row]:
    result = {r["body_variant_id"]: r for r in records}
    require(len(result) == len(records) == expected and all(result), "Missing or duplicate body_variant_id")
    return result


def check_inputs() -> tuple[dict[str, Row], list[Row], Row]:
    queue = S46 / "stage46_include_queue_3126.jsonl"
    decisions = S46 / "stage46_decisions_full_8746.jsonl"
    bindings = json.loads((S46 / "stage46_production_manifest.json").read_bytes())["outputs"]
    for path, key in [(queue, "include_queue_sha256"), (decisions, "decisions_full_sha256")]:
        require(sha256_file(path) == bindings[key], f"Stage 4.6 hash mismatch: {path}")
    articles = indexed(rows(queue), 3126)
    full = indexed(rows(decisions), 8746)
    require({k for k, v in full.items() if v["decision"] == "INCLUDE"} == articles.keys(), "INCLUDE mismatch")
    for aid, article in articles.items():
        require(article["source_id"] in APPROVED_SOURCES and all(
            article[k] == full[aid][k] for k in ("source_id", "body_text_sha256", "body_file")
        ), f"Queue metadata mismatch: {aid}")

    manifest = json.loads((A1 / "manifest.json").read_bytes())
    handoff = A1 / "extracted_claims.jsonl"
    require(sha256_file(handoff) == manifest["artifacts"]["hashes"][handoff.name], "A1 hash mismatch")
    original = V5_DIR / handoff.name
    require(handoff.read_bytes().startswith(original.read_bytes()) and len(rows(original)) == 3125, "V5 changed")
    records = rows(handoff)
    require(indexed(records, 3126).keys() == articles.keys(), "A1 ID mismatch")
    review = manifest["review"]
    decisions_log = rows(ROOT / "decisions/decision_log.jsonl")
    require([r for r in decisions_log if r.get("decision_id") == review["decision_id"]] == [review]
            and review["status"] == "APPROVED", "A1 decision mismatch")
    require(sha256_file(CANDIDATES) == review["candidate_sha256"], "Candidate hash mismatch")
    draft = json.loads(CANDIDATES.read_bytes())
    manual = records[-1]
    c1, c2, c3 = draft["claims"]
    require(review["depends_on"] == [draft["decision_id"]] and
            review["accepted"] == [c1["claim_id"], c3["claim_id"]] and
            review["review_required"] == [c2["claim_id"]] and
            manual["decision_id"] == review["decision_id"] and
            manual["body_variant_id"] == draft["body_variant_id"] and
            manual["source_id"] == draft["source_id"] and
            manual["claims"] == [dict(c, span_verified=True, strict_ontology_valid=True,
                                      extractor_version=MANUAL) for c in (c1, c3)], "Manual review mismatch")
    require(manifest["inputs"]["files"] == draft["input_sha256"], "A1 input set mismatch")
    blocked = []
    for name, digest in manifest["inputs"]["files"].items():
        path = ROOT / name
        require(sha256_file(path) == digest, f"Changed upstream input: {name}")
        if path.suffix == ".json":
            response = json.loads(path.read_bytes())["raw_response"]
            require(response["promptFeedback"]["blockReason"] == "OTHER" and not response.get("candidates"),
                    f"Changed blocked response: {name}")
            blocked.append(path.parent.name)
    require(sorted(blocked) == ["cache", "cache_corrupt_quarantine"], "Missing blocked responses")
    return articles, records, review


def verify_cache(record: Row, body: str) -> str:
    key = record["cache_key"]
    prompt = PROMPTS["v5"].replace("__ARTICLE__", body)
    expected = sha256_text(json.dumps({"provider": "google_generative_language", "model": DEFAULT_MODEL,
                                       "prompt": prompt}, sort_keys=True, ensure_ascii=False))
    require(key == expected, f"Prompt key mismatch: {key}")
    path = V5_DIR / "cache" / f"{key}.json"
    cache = json.loads(path.read_bytes())
    require(cache["cache_key"] == key and cache["model_id"] == DEFAULT_MODEL and
            cache["prompt_sha256"] == sha256_text(PROMPTS["v5"]), f"Cache metadata mismatch: {key}")
    parts = cache["raw_response"]["candidates"][0]["content"]["parts"]
    raw = _extract_json_object("".join(p.get("text", "") for p in parts))["claims"]
    delivered = [{k: v for k, v in c.items() if k not in {"span_verified", "strict_ontology_valid"}}
                 for c in record["claims"]]
    require(raw == delivered, f"Cache claims mismatch: {key}")
    return sha256_file(path)


def assess(record: Row, index: int, body: str, rules: Row) -> Row:
    claim = record["claims"][index]
    lineage = claim_lineage(record, index, claim)
    quote = claim.get("evidence_quote")
    span_ok = isinstance(quote, str) and bool(quote) and quote in body
    rule = ONTOLOGY_2_0_RULES.get(claim.get("relation_id"))
    attrs = claim.get("attributes") or {}
    strict_ok = bool(rule and claim.get("subject_type") in rule[0] and claim.get("object_type") in rule[1]
                     and all(attrs.get(k) for k in rule[2]))
    require(span_ok is claim["span_verified"] and strict_ok is claim["strict_ontology_valid"],
            f"Original flags disagree: {lineage['claim_id']}")
    grounded, error = ground_claim_exact_span(claim, body, record["body_text_sha256"])
    ontology_error = validate_claim_ontology_v2(claim, rules)
    reasons = [v for v in ((error or {}).get("reason"), ontology_error) if v]
    if not span_ok:
        reasons.append("SPAN_NOT_VERBATIM" if quote else "EMPTY_EVIDENCE_QUOTE")
    ambiguous = span_ok and body.find(quote, body.index(quote) + 1) >= 0
    if ambiguous:
        reasons.append("AMBIGUOUS_SPAN")
    if not strict_ok and not ontology_error:
        reasons.append("V5_ONTOLOGY_DISAGREEMENT")
    row = {**lineage, "body_variant_id": record["body_variant_id"], "ordinal": index,
           "claim_sha256": sha256_json(claim), "span_verified": span_ok, "strict_ontology_valid": strict_ok,
           "original_flagged": not (strict_ok and span_ok)}
    if span_ok:
        start = body.index(quote)
        row.update(evidence_text_hash=sha256_text(quote))
        if not ambiguous:
            row.update(evidence_span_start=start, evidence_span_end=start + len(quote))
        if lineage["extractor_version"] == MANUAL:
            require(grounded == {**claim, "body_text_sha256": record["body_text_sha256"]}, "Manual span mismatch")
    try:
        status, neg, spec, hit = claim_assertion(claim, lineage["extractor_version"])
        row.update(assertion_status=status, is_negative=neg, is_speculative=spec, q7_rule_hit=hit)
    except ValueError as exc:
        reasons.append(str(exc))
    return {**row, "reasons": sorted(set(reasons)), "disposition": "REVIEW_REQUIRED" if reasons else "CHECKED"}


def audit(out: Path) -> Row:
    if out.exists():
        raise FileExistsError(out)
    articles, records, review = check_inputs()
    rules = load_ontology_v2_rules(ONTOLOGY)
    ledger, article_ledger = [], []
    for rec in records:
        aid = rec["body_variant_id"]
        meta = articles[aid]
        path = WORKSPACE / meta["body_file"]
        body = path.read_text(encoding="utf-8")
        require(sha256_text(body) == rec["body_text_sha256"] == meta["body_text_sha256"], f"Body mismatch: {aid}")
        cache_hash = None if rec.get("extractor_version") == MANUAL else verify_cache(rec, body)
        claims = [assess(rec, i, body, rules) for i in range(len(rec["claims"]))]
        ledger.extend(claims)
        article_ledger.append({"body_variant_id": aid, "body_text_sha256": rec["body_text_sha256"],
                               "cache_sha256": cache_hash, "cache_key": rec.get("cache_key"),
                               "claim_count": len(claims), "review_count": sum(bool(r["reasons"]) for r in claims)})
    require(len({c["claim_id"] for c in ledger}) == len(ledger) == 12067, "Duplicate or missing claims")
    require(sum(bool(a["cache_sha256"]) for a in article_ledger) == 3125, "Cache count mismatch")
    require({c["claim_id"] for c in ledger if c["extractor_version"] == MANUAL} == set(review["accepted"])
            and not set(review["review_required"]).intersection(c["claim_id"] for c in ledger),
            "Unapproved manual claim in handoff")
    summary = {
        "articles": len(articles), "claims": len(ledger),
        "zero_claims": sum(not a["claim_count"] for a in article_ledger),
        "articles_with_review": sum(bool(a["review_count"]) for a in article_ledger),
        "all_review": sum(0 < a["claim_count"] == a["review_count"] for a in article_ledger),
        "original_flags_span_ontology": Counter(f'{int(c["span_verified"])}{int(c["strict_ontology_valid"])}'
                                                for c in ledger),
        "original_flagged": sum(c["original_flagged"] for c in ledger),
        "review_required": sum(bool(c["reasons"]) for c in ledger),
        "additional_review": sum(bool(c["reasons"]) and not c["original_flagged"] for c in ledger),
        "reasons": Counter(r for c in ledger for r in c["reasons"]),
        "assertion": Counter(c.get("assertion_status", "UNRESOLVED") for c in ledger),
    }
    require(summary["original_flagged"] == 801 and all(c["reasons"] or not c["original_flagged"] for c in ledger),
            "Unexpected or unexplained flag population")
    commit, dirty = get_git_info(ROOT)
    require(commit != "unknown", "Cannot identify repository revision")
    inputs = {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in (
        A1 / "manifest.json", A1 / "extracted_claims.jsonl", S46 / "stage46_production_manifest.json", CANDIDATES)}
    config = {"ontology": sha256_file(ONTOLOGY), "prompt": sha256_text(PROMPTS["v5"]), "q7": RULE_VERSION_Q7,
              "runner": sha256_file(Path(__file__)), "code": {name: sha256_file(ROOT / name) for name in (
                  "src/kg_pipeline/stage_4_10_to_4_18_prod.py", "src/kg_pipeline/stage_4_10_to_4_16_bridge.py",
                  "src/kg_pipeline/stage_4_10_exact_span_and_er.py", "src/temporal/schema.py",
                  "scripts/run_s49_gemini_dev10.py", "scripts/run_s49_gemini_smoke_test.py")}}
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, data in [("articles.jsonl", article_ledger), ("claims.jsonl", ledger)]:
        path = out / name
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            for row in data:
                stream.write(canonical_json(row) + "\n")
        hashes[name] = sha256_file(path)
        require(rows(path) == data, f"Ledger readback mismatch: {name}")
    manifest = {
        "experiment_id": out.name, "protocol_version": json.loads((A1 / "manifest.json").read_bytes())["protocol_version"],
        "git": {"commit": commit, "dirty_state": dirty}, "seed": None,
        "inputs": {"files": inputs, "data_hash": sha256_json(inputs), "config_hash": sha256_json(config),
                   "snapshot_hash": None, "query_hash": None, "entity_map_hash": None, "relation_map_hash": None},
        "environment": {"python": platform.python_version(), "os": platform.platform()},
        "hardware": {"cpu": platform.machine(), "ram": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
                     if hasattr(os, "sysconf") else None},
        "access": {"state": "dev", "timestamp": utc_now_iso(), "actor_or_runner": Path(__file__).name},
        "artifacts": {"hashes": hashes}, "config": config, "review": review, "summary": summary,
        "stage49": "EXECUTED", "stage410": "BLOCKED",
    }
    (out / "manifest.json").write_text(canonical_json(manifest) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="New directory for audit ledgers only")
    print(canonical_json(audit(parser.parse_args().out)))
