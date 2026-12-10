"""Run Development-Mode offline dry-run of Stage 4.10 -> 4.16 bridge on the 367 real Stage 4.9 Wave 1-2 articles.

Strictly Development Mode (NOT Production):
- Reads outputs/m1_s49_production_v5_20261209/extracted_claims.jsonl
- Reads outputs/m1_s46_production_20261209/stage46_include_3126_with_dates.jsonl
- Writes diagnostic report only to outputs/m1_s410_dev_dryrun_367_20261210/dryrun_diagnostic_report.json
"""

from __future__ import annotations

import collections
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from kg_pipeline.stage_4_10_to_4_16_bridge import (  # noqa: E402
    build_calendar_snapshot_series,
    build_fact_versions_from_s49,
    load_ontology_v2_rules,
)

S49_CLAIMS = REPO_ROOT / "outputs" / "m1_s49_production_v5_20261209" / "extracted_claims.jsonl"
S46_DATES = REPO_ROOT / "outputs" / "m1_s46_production_20261209" / "stage46_include_3126_with_dates.jsonl"
WORKSPACE = REPO_ROOT / "outputs" / "m1_s45_expansion_full_20261208" / "workspace"
ONTOLOGY = REPO_ROOT / "config" / "ontology.yaml"
OUT_DIR = REPO_ROOT / "outputs" / "m1_s410_dev_dryrun_367_20261210"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ontology_rules = load_ontology_v2_rules(ONTOLOGY)
    date_index: dict[str, dict[str, Any]] = {}
    for line in S46_DATES.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            date_index[str(row["body_variant_id"])] = row

    extracted_records = [
        json.loads(line)
        for line in S49_CLAIMS.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    def load_body(_bvid: str, meta: dict[str, Any]) -> str:
        return (WORKSPACE / str(meta["body_file"])).read_text(encoding="utf-8")

    fixed_ingested = datetime(2026, 12, 10, 0, 0, 0, tzinfo=timezone.utc)
    cfg_hash = hashlib.sha256(ONTOLOGY.read_bytes()).hexdigest()
    code_fp = hashlib.sha256(
        (REPO_ROOT / "src" / "kg_pipeline" / "stage_4_10_to_4_16_bridge.py").read_bytes()
    ).hexdigest()

    built_1 = build_fact_versions_from_s49(
        extracted_records,
        date_index,
        load_body,
        ontology_rules,
        extractor_version="gemini-3.5-flash-lite@prompt_v5",
        ingested_at_real=fixed_ingested,
    )
    built_2 = build_fact_versions_from_s49(
        list(reversed(extracted_records)),
        date_index,
        load_body,
        ontology_rules,
        extractor_version="gemini-3.5-flash-lite@prompt_v5",
        ingested_at_real=fixed_ingested,
    )

    fv_rel_counts = dict(
        sorted(collections.Counter(f.relation_id for f in built_1["fact_versions"]).items())
    )
    fv_stage_counts = dict(
        sorted(
            collections.Counter(
                f"{f.relation_id}:{f.event_stage or 'NONE'}" for f in built_1["fact_versions"]
            ).items()
        )
    )

    schedules: dict[str, Any] = {}
    determinism_ok = True
    for sched in ("quarterly_6", "bimonthly_9"):
        s1 = build_calendar_snapshot_series(
            built_1["fact_versions"],
            built_1["entity_mappings"],
            built_1["provenance_map"],
            ontology_rules,
            schedule_name=sched,
            resolved_config_hash=cfg_hash,
            code_fingerprint=code_fp,
            entity_display_name=built_1["entity_display_name"],
        )
        s2 = build_calendar_snapshot_series(
            built_2["fact_versions"],
            built_2["entity_mappings"],
            built_2["provenance_map"],
            ontology_rules,
            schedule_name=sched,
            resolved_config_hash=cfg_hash,
            code_fingerprint=code_fp,
            entity_display_name=built_2["entity_display_name"],
        )
        h1 = [s["graph_semantic_hash"] for s in s1["snapshots"]]
        h2 = [s["graph_semantic_hash"] for s in s2["snapshots"]]
        if h1 != h2:
            determinism_ok = False
        schedules[sched] = s1

    report = {
        "mode": "DEV_DRYRUN_PARTIAL_367_NOT_PRODUCTION",
        "articles_processed": len(extracted_records),
        "total_claims": built_1["total_claims"],
        "accepted_fact_versions": built_1["accepted_fact_versions"],
        "duplicate_facts_collapsed": built_1["duplicate_facts_collapsed"],
        "quarantined_claims": built_1["quarantined_claims"],
        "quarantine_reason_counts": built_1["quarantine_reason_counts"],
        "unique_entity_mappings": len(built_1["entity_mappings"]),
        "fact_version_relation_counts": fv_rel_counts,
        "fact_version_relation_stage_counts": fv_stage_counts,
        "determinism_exact_match": determinism_ok,
        "schedules": schedules,
    }
    out_path = OUT_DIR / "dryrun_diagnostic_report.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(
        {
            "mode": report["mode"],
            "articles_processed": report["articles_processed"],
            "total_claims": report["total_claims"],
            "accepted_fact_versions": report["accepted_fact_versions"],
            "quarantined_claims": report["quarantined_claims"],
            "quarantine_reason_counts": report["quarantine_reason_counts"],
            "fact_version_relation_stage_counts": report["fact_version_relation_stage_counts"],
            "determinism_exact_match": report["determinism_exact_match"],
            "quarterly_6_summary": [
                {
                    "id": s["snapshot_id"],
                    "nodes": s["node_count"],
                    "edges": s["edge_count"],
                    "deg>=5": s["degree_ge_5"],
                    "deg>=10": s["degree_ge_10"],
                    "exclusions": s["exclusion_reason_counts"],
                }
                for s in schedules["quarterly_6"]["snapshots"]
            ],
            "quarterly_6_transitions": schedules["quarterly_6"]["transitions"],
            "bimonthly_9_summary": [
                {
                    "id": s["snapshot_id"],
                    "nodes": s["node_count"],
                    "edges": s["edge_count"],
                    "deg>=5": s["degree_ge_5"],
                    "deg>=10": s["degree_ge_10"],
                }
                for s in schedules["bimonthly_9"]["snapshots"]
            ],
            "bimonthly_9_transitions": schedules["bimonthly_9"]["transitions"],
        },
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
