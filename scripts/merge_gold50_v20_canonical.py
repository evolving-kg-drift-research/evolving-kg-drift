"""Merge Gold-50 Ontology 1.1 auto-migrated rows + R01 v2.0 relabel + developed_by reread into canonical Gold-50 v2.0."""

from __future__ import annotations

import collections
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
X1_DIR = REPO_ROOT / "outputs" / "x1_reextraction_pilot" / "20261118T054022Z_c4f94cf0"
MANIFEST_PATH = X1_DIR / "sample_manifest.json"
MIG_DIR = REPO_ROOT / "outputs" / "s49_gold_v20_migration"
AUTO_CSV = MIG_DIR / "gold_v20_auto_exact_1to1.csv"
R01_JSON = MIG_DIR / "gold50_v20_exports_R01_20261209" / "extracted" / "gold50_v20_migration_R01.json"

ALLOWED_RELATIONS_V20 = {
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


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _triple_key(article_id: str, subject: str, relation: str, obj: str) -> tuple[str, str, str, str]:
    return (article_id.strip(), subject.strip().casefold(), relation.strip(), obj.strip().casefold())


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    gold_items = manifest["gold"]
    if len(gold_items) != 50:
        raise RuntimeError(f"Expected 50 gold articles, got {len(gold_items)}")

    r01 = json.loads(R01_JSON.read_text(encoding="utf-8"))
    if r01.get("schema") != "s49_gold50_v20_migration_html_v1":
        raise RuntimeError(f"Unexpected schema: {r01.get('schema')}")

    with AUTO_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        auto_rows = list(csv.DictReader(fh))

    facts_by_article: dict[str, list[dict[str, Any]]] = {str(it["item_id"]): [] for it in gold_items}
    seen_keys: set[tuple[str, str, str, str]] = set()
    dedup_skipped = 0

    def _add_fact(
        article_id: str,
        subject: str,
        relation: str,
        obj: str,
        evidence_text: str,
        source_origin: str,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        nonlocal dedup_skipped
        if relation not in ALLOWED_RELATIONS_V20:
            raise ValueError(f"Invalid Ontology 2.0 relation: {relation}")
        key = _triple_key(article_id, subject, relation, obj)
        if key in seen_keys:
            dedup_skipped += 1
            return
        seen_keys.add(key)
        facts_by_article[article_id].append({
            "subject": subject.strip(),
            "relation": relation.strip(),
            "object": obj.strip(),
            "evidence_text": evidence_text.strip(),
            "attributes": attributes or {},
            "source_origin": source_origin,
        })

    # 1. Auto exact 1-to-1 rows
    for row in auto_rows:
        if row.get("migration_status") == "AUTO_EXACT_1_TO_1":
            _add_fact(
                str(row["article_id"]),
                str(row["subject"]),
                str(row["relation"]),
                str(row["object"]),
                str(row.get("evidence_text", "")),
                "AUTO_EXACT_1_TO_1",
            )

    # 2. Manual relabel rows (64)
    for row in r01["manual_relabel_rows"]:
        aid = str(row["article_id"])
        rel = str(row["relation"])
        dec = str(row["relabel_decision"])
        subj = str(row["subject"])
        obj = str(row["object"])
        ev = str(row.get("evidence_text", ""))

        if rel == "is_CEO_of" and dec == "KEEP_V20":
            _add_fact(
                aid,
                subj,
                "is_CEO_of",
                obj,
                ev,
                "MANUAL_RELABEL_KEEP_V20",
                {
                    "role_qualifier": row.get("v2_role_qualifier", ""),
                    "tenure_cycle_id": str(row.get("v2_tenure_cycle_id", "")),
                },
            )
        elif rel == "integrated_into" and dec == "KEEP_EFFECTIVE_ASSERTED":
            _add_fact(
                aid,
                subj,
                "integrated_into",
                obj,
                ev,
                "MANUAL_RELABEL_KEEP_EFFECTIVE_ASSERTED",
                {"effective_asserted_verified": bool(row.get("v2_effective_asserted_verified"))},
            )
        elif rel == "released_by":
            rel_attrs = {
                "event_stage": row.get("v2_event_stage", ""),
                "org_role": row.get("v2_org_role", ""),
                "release_edition_key": str(row.get("v2_release_edition_key", "")),
            }
            if dec in ("KEEP_RELEASED_BY", "BOTH_RELEASED_AND_DEVELOPED"):
                _add_fact(aid, subj, "released_by", obj, ev, f"MANUAL_RELABEL_{dec}", rel_attrs)
            if dec in ("BOTH_RELEASED_AND_DEVELOPED", "MOVE_TO_DEVELOPED_BY"):
                _add_fact(
                    aid,
                    subj,
                    "developed_by",
                    obj,
                    ev,
                    f"MANUAL_RELABEL_{dec}",
                    {"event_stage": "COMPLETED"},
                )

    # 3. Full-text developed_by reread claims (57)
    for item in r01["developed_by_reread"]:
        aid = str(item["article_id"])
        if not item.get("developed_by_reviewed"):
            raise RuntimeError(f"Article not reviewed for developed_by: {aid}")
        for claim in item.get("developed_by_claims") or []:
            _add_fact(
                aid,
                str(claim["subject"]),
                "developed_by",
                str(claim["object"]),
                str(claim.get("evidence_text", "")),
                "FULL_TEXT_DEVELOPED_BY_REREAD",
                {"event_stage": str(claim.get("event_stage", "COMPLETED"))},
            )

    # 4. Assemble canonical output
    articles_out: list[dict[str, Any]] = []
    rel_counts: collections.Counter[str] = collections.Counter()
    no_fact_articles = 0
    for it in gold_items:
        aid = str(it["item_id"])
        facts = facts_by_article[aid]
        if not facts:
            no_fact_articles += 1
        for f in facts:
            rel_counts[f["relation"]] += 1
        articles_out.append({
            "code": Path(str(it["file"])).stem,
            "article_id": aid,
            "source": it.get("source", ""),
            "published_at": it.get("published_at", ""),
            "text_sha256": it.get("text_sha256", ""),
            "file": it.get("file", ""),
            "fact_count": len(facts),
            "facts": facts,
        })

    canonical = {
        "schema": "s49_gold50_ontology_v2_0_canonical_v1",
        "ontology_version": "2.0",
        "reviewer_id": r01.get("reviewer_id", "R01"),
        "source_inputs": {
            "auto_csv": str(AUTO_CSV.relative_to(REPO_ROOT)),
            "auto_csv_sha256": _sha256_file(AUTO_CSV),
            "r01_migration_json": str(R01_JSON.relative_to(REPO_ROOT)),
            "r01_migration_json_sha256": _sha256_file(R01_JSON),
        },
        "articles": articles_out,
    }
    out_canonical = MIG_DIR / "gold50_v20_canonical.json"
    out_canonical.write_text(json.dumps(canonical, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary = {
        "canonical_path": str(out_canonical.relative_to(REPO_ROOT)),
        "canonical_sha256": _sha256_file(out_canonical),
        "total_articles": len(articles_out),
        "articles_with_facts": len(articles_out) - no_fact_articles,
        "no_fact_articles": no_fact_articles,
        "total_canonical_facts": sum(rel_counts.values()),
        "dedup_skipped": dedup_skipped,
        "relations_covered": len(rel_counts),
        "relation_distribution": dict(rel_counts.most_common()),
    }
    out_summary = MIG_DIR / "gold50_v20_canonical_summary.json"
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
