"""Zero-API-call Gold-50 v2.0 error taxonomy, event_stage/ER audit, and 3A-2 blind validation sampler.

Generates:
1. outputs/s49_gold50_v20_eval/pilot_error_taxonomy.csv (Strict FP / FN decomposition)
2. outputs/s49_gold50_v20_eval/gold50_stage_and_er_audit.json (event_stage + entity_map_v2 audit)
3. outputs/m1_prod_dryrun_20261210/s3a_developed_by_blind_validation_80.jsonl (n=80 blind pack)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from src.kg_pipeline.entity_map_v2 import canonical_key, entity_id_v2
from src.kg_pipeline.stage_4_10_to_4_18_prod import normalize_developed_by_stage


def _norm(s: Any) -> str:
    return " ".join(str(s or "").strip().lower().split())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--regenerate-blind",
        action="store_true",
        help="Regenerate s3a_developed_by_blind_validation_80.jsonl (off by default to preserve frozen R01 pack).",
    )
    args = ap.parse_args()

    gold_path = Path("outputs/s49_gold_v20_migration/gold50_v20_canonical.json")
    pred_path = Path("outputs/s49_gold50_v20_eval/gold50_v20_predictions_v5.jsonl")
    v5_cache_dir = Path("outputs/s49_gold50_v20_eval/cache")
    prod_claims_path = Path("outputs/m1_s49_production_v5_20261209/extracted_claims.jsonl")

    out_tax_csv = Path("outputs/s49_gold50_v20_eval/pilot_error_taxonomy.csv")
    out_audit_json = Path("outputs/s49_gold50_v20_eval/gold50_stage_and_er_audit.json")
    out_blind_jsonl = Path("outputs/m1_prod_dryrun_20261210/s3a_developed_by_blind_validation_80.jsonl")
    out_blind_jsonl.parent.mkdir(parents=True, exist_ok=True)

    gold_data = json.loads(gold_path.read_text(encoding="utf-8"))
    gold_articles = gold_data["articles"] if isinstance(gold_data, dict) and "articles" in gold_data else gold_data
    gold_by_id: dict[str, list[dict[str, Any]]] = {}
    gold_article_ids: set[str] = set()
    for art in gold_articles:
        aid = str(art.get("article_id") or art.get("gold_id") or "")
        if aid:
            gold_article_ids.add(aid)
            gold_by_id[aid] = list(art.get("facts") or art.get("claims") or [])

    # Load raw V5 cache by article_code (contains attributes.event_stage, org_role, evidence_quote)
    raw_v5_by_code: dict[str, list[dict[str, Any]]] = {}
    if v5_cache_dir.is_dir():
        for cp in sorted(v5_cache_dir.glob("G*_v5_*.json")):
            try:
                cdata = json.loads(cp.read_text(encoding="utf-8"))
                code = str(cdata.get("article_code") or cp.name.split("_")[0])
                raw_v5_by_code[code] = list(cdata.get("claims") or [])
            except Exception:
                continue

    pred_by_id: dict[str, list[dict[str, Any]]] = {}
    with pred_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            aid = str(obj.get("article_id") or obj.get("gold_id") or obj.get("code") or "")
            code = str(obj.get("code") or "")
            if aid:
                if code and code in raw_v5_by_code:
                    # Prefer rich raw V5 cache claims (preserve relation alias)
                    enriched = []
                    for rc in raw_v5_by_code[code]:
                        c_copy = dict(rc)
                        if "relation" not in c_copy and "relation_id" in c_copy:
                            c_copy["relation"] = c_copy["relation_id"]
                        enriched.append(c_copy)
                    pred_by_id[aid] = enriched
                else:
                    pred_by_id[aid] = list(obj.get("predictions") or obj.get("claims") or [])

    taxonomy_rows: list[dict[str, Any]] = []
    stage_matches_raw = 0
    stage_matches_norm = 0
    stage_total = 0
    er_resolved_count = 0
    er_total_mentions = 0

    for aid in sorted(gold_by_id):
        g_list = gold_by_id[aid]
        p_list = pred_by_id.get(aid, [])
        g_triples = {(_norm(f.get("subject")), _norm(f.get("relation")), _norm(f.get("object"))): f for f in g_list}
        p_triples = {(_norm(c.get("subject")), _norm(c.get("relation")), _norm(c.get("object"))): c for c in p_list}

        for f in g_list:
            for key in ("subject", "object"):
                er_total_mentions += 1
                raw_m = str(f.get(key) or "")
                if canonical_key(raw_m) != _norm(raw_m):
                    er_resolved_count += 1

        # Classify Strict FP
        for (ps, pr, po), c in p_triples.items():
            if (ps, pr, po) in g_triples:
                gf = g_triples[(ps, pr, po)]
                if pr == "developed_by":
                    g_stage = str((gf.get("attributes") or {}).get("event_stage") or gf.get("event_stage") or "").upper()
                    p_stage = str((c.get("attributes") or {}).get("event_stage") or c.get("event_stage") or "").upper()
                    if g_stage:
                        stage_total += 1
                        if p_stage == g_stage:
                            stage_matches_raw += 1
                        norm_stage, _, _ = normalize_developed_by_stage(
                            "developed_by", p_stage, str(c.get("evidence_quote") or "")
                        )
                        if (norm_stage or "").upper() == g_stage:
                            stage_matches_norm += 1
                continue

            if ps == po:
                cat = "SELF_LOOP"
            elif (po, pr, ps) in g_triples:
                cat = "DIRECTION_REVERSAL"
            elif any(gs == ps and go == po for (gs, _, go) in g_triples):
                cat = "RELATION_MISMATCH"
            elif any(
                (
                    entity_id_v2(canonical_key(ps)) == entity_id_v2(canonical_key(gs))
                    and entity_id_v2(canonical_key(po)) == entity_id_v2(canonical_key(go))
                    and gr == pr
                )
                for (gs, gr, go) in g_triples
            ):
                cat = "ENTITY_ALIAS_OR_BOUNDARY"
            else:
                cat = "EXTRA_OR_WRONG_CLAIM"
            taxonomy_rows.append({
                "article_id": aid,
                "error_type": "STRICT_FP",
                "category": cat,
                "subject": c.get("subject"),
                "relation": c.get("relation"),
                "object": c.get("object"),
            })

        # Classify Strict FN
        for (gs, gr, go), f in g_triples.items():
            if (gs, gr, go) in p_triples:
                continue
            if (go, gr, gs) in p_triples:
                cat = "DIRECTION_REVERSAL_FN"
            elif any(ps == gs and po == go for (ps, _, po) in p_triples):
                cat = "RELATION_MISMATCH_FN"
            else:
                cat = "MISSED_GOLD_FACT"
            taxonomy_rows.append({
                "article_id": aid,
                "error_type": "STRICT_FN",
                "category": cat,
                "subject": f.get("subject"),
                "relation": f.get("relation"),
                "object": f.get("object"),
            })

    with out_tax_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["article_id", "error_type", "category", "subject", "relation", "object"])
        writer.writeheader()
        writer.writerows(taxonomy_rows)

    cat_counts = Counter((r["error_type"], r["category"]) for r in taxonomy_rows)
    audit_payload = {
        "gold_articles": len(gold_by_id),
        "strict_fp_total": sum(1 for r in taxonomy_rows if r["error_type"] == "STRICT_FP"),
        "strict_fn_total": sum(1 for r in taxonomy_rows if r["error_type"] == "STRICT_FN"),
        "taxonomy_breakdown": {f"{et}:{cat}": cnt for (et, cat), cnt in sorted(cat_counts.items())},
        "developed_by_stage_audit_on_matched_gold": {
            "matched_count": stage_total,
            "raw_v5_exact_match": stage_matches_raw,
            "normalized_v1_exact_match": stage_matches_norm,
        },
        "entity_map_v2_gold_mention_coverage": {
            "total_mentions": er_total_mentions,
            "canonicalized_mentions": er_resolved_count,
            "rate": round(er_resolved_count / er_total_mentions, 4) if er_total_mentions else 0.0,
        },
    }
    out_audit_json.write_text(json.dumps(audit_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    blind_pack: list[dict[str, Any]] = []
    if args.regenerate_blind or not out_blind_jsonl.is_file():
        # Sample n=80 blind validation pack outside Gold-50 (50 ONGOING->COMPLETED + 30 kept ONGOING)
        flipped: list[dict[str, Any]] = []
        kept_ongoing: list[dict[str, Any]] = []
        if prod_claims_path.exists():
            with prod_claims_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    rec = json.loads(line)
                    aid = str(rec.get("body_variant_id") or rec.get("article_id") or "")
                    if aid in gold_article_ids:
                        continue
                    for idx_c, c in enumerate(rec.get("claims") or []):
                        if str(c.get("relation_id") or c.get("relation") or "") != "developed_by":
                            continue
                        attrs = c.get("attributes") if isinstance(c.get("attributes"), dict) else {}
                        raw_stage = str(attrs.get("event_stage") or c.get("event_stage") or "").upper()
                        if raw_stage != "ONGOING":
                            continue
                        quote = str(c.get("evidence_quote") or "")
                        norm_stage, _, reason = normalize_developed_by_stage("developed_by", raw_stage, quote)
                        item = {
                            "sample_id": f"{aid}__c{idx_c:03d}",
                            "article_id": aid,
                            "subject": c.get("subject"),
                            "object": c.get("object"),
                            "event_stage_raw": raw_stage,
                            "event_stage_normalized": norm_stage,
                            "stage_norm_reason": reason,
                            "evidence_quote": quote,
                            "human_label": None,
                        }
                        if norm_stage == "COMPLETED":
                            flipped.append(item)
                        else:
                            kept_ongoing.append(item)

        flipped.sort(key=lambda r: hashlib.sha256(f"blind-s3a-flip|{r['sample_id']}".encode()).hexdigest())
        kept_ongoing.sort(key=lambda r: hashlib.sha256(f"blind-s3a-keep|{r['sample_id']}".encode()).hexdigest())
        blind_pack = flipped[:50] + kept_ongoing[:30]
        with out_blind_jsonl.open("w", encoding="utf-8") as fh:
            for item in blind_pack:
                fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    print(
        f"GOLD50_AUDIT_DONE fp={audit_payload['strict_fp_total']} fn={audit_payload['strict_fn_total']} "
        f"stage_matched={stage_total} raw_match={stage_matches_raw} norm_match={stage_matches_norm} "
        f"blind_pack={len(blind_pack)}"
    )


if __name__ == "__main__":
    main()
