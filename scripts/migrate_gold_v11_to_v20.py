"""Semi-automated Ontology 1.1 -> 2.0 migration helper for the X1 50-article Gold set.

Strictly follows docs/audit/S49-DEV-HOSTED-01/ontology_v1_1_to_v2_0_mapping_v1.yaml:
- Never modifies gold_adjudicated.csv (verifies SHA-256 prefix b29f522b fail-closed)
- Auto-migrates the 7 EXACT_1_TO_1 relations + NO_FACT rows into `gold_v20_auto_exact_1to1.csv`
- Exports the 3 MANUAL_RELABEL relations (`is_CEO_of`, `released_by`, `integrated_into`)
  into `gold_v20_manual_relabel_queue.csv` with blank Ontology 2.0 required attribute columns
- Exports a 50-article checklist `gold_v20_developed_by_reread_50.jsonl` for the mandatory
  full-text `developed_by` pass (`full_text_reread_required: true`).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GOLD_CSV = ROOT / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/gold_adjudicated.csv"
DEFAULT_OUT_DIR = ROOT / "outputs/s49_gold_v20_migration"
EXPECTED_SHA_PREFIX = "b29f522b"

EXACT_1_TO_1 = {
    "acquired_by",
    "version_of",
    "succeeded_by",
    "partners_with",
    "invested_in",
    "based_on",
    "works_at",
}
MANUAL_RELABEL = {"is_CEO_of", "released_by", "integrated_into"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold-csv", type=Path, default=DEFAULT_GOLD_CSV)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    raw_bytes = args.gold_csv.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    if not sha256.startswith(EXPECTED_SHA_PREFIX):
        raise SystemExit(f"Gold SHA-256 mismatch: {sha256} does not start with {EXPECTED_SHA_PREFIX}")

    with args.gold_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    auto_rows: list[dict[str, str]] = []
    manual_rows: list[dict[str, str]] = []
    unknown_rels: set[str] = set()
    article_ids: list[str] = []

    for row in rows:
        aid = (row.get("article_id") or "").strip()
        if aid and aid not in article_ids:
            article_ids.append(aid)
        rel = (row.get("relation") or "").strip()
        if not rel or rel == "NO_FACT" or rel in EXACT_1_TO_1:
            auto_rows.append({**row, "migration_status": "AUTO_EXACT_1_TO_1" if rel in EXACT_1_TO_1 else "AUTO_NO_FACT"})
        elif rel in MANUAL_RELABEL:
            manual_rows.append({
                **row,
                "migration_status": "MANUAL_RELABEL_REQUIRED",
                "v2_role_qualifier": "",
                "v2_tenure_cycle_id": "",
                "v2_event_stage": "",
                "v2_org_role": "",
                "v2_release_edition_key": "",
                "v2_effective_asserted_verified": "",
                "relabel_decision": "",
            })
        else:
            unknown_rels.add(rel)

    if unknown_rels:
        raise SystemExit(f"Unexpected v1.1 relations not in locked mapping: {sorted(unknown_rels)}")

    args.out_dir.mkdir(parents=True, exist_ok=True)

    auto_path = args.out_dir / "gold_v20_auto_exact_1to1.csv"
    if auto_rows:
        with auto_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(auto_rows[0].keys()))
            w.writeheader()
            w.writerows(auto_rows)

    manual_path = args.out_dir / "gold_v20_manual_relabel_queue.csv"
    if manual_rows:
        with manual_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(manual_rows[0].keys()))
            w.writeheader()
            w.writerows(manual_rows)

    dev_by_path = args.out_dir / "gold_v20_developed_by_reread_50.jsonl"
    dev_by_records = [
        {
            "article_id": aid,
            "full_text_reread_required": True,
            "developed_by_reviewed": False,
            "developed_by_claims": [],
            "reviewer_id": None,
        }
        for aid in sorted(article_ids)
    ]
    dev_by_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in dev_by_records) + "\n",
        encoding="utf-8",
    )

    summary = {
        "source_gold_csv": str(args.gold_csv.relative_to(ROOT)),
        "source_gold_sha256": sha256,
        "mapping_version": "ontology_v1_1_to_v2_0_mapping_v1",
        "total_v11_rows": len(rows),
        "unique_articles": len(article_ids),
        "auto_exact_1to1_and_nofact_rows": len(auto_rows),
        "manual_relabel_rows": len(manual_rows),
        "developed_by_reread_articles": len(dev_by_records),
        "outputs": {
            "auto_exact_1to1_csv": str(auto_path.relative_to(ROOT)),
            "manual_relabel_queue_csv": str(manual_path.relative_to(ROOT)),
            "developed_by_reread_jsonl": str(dev_by_path.relative_to(ROOT)),
        },
    }
    (args.out_dir / "migration_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
