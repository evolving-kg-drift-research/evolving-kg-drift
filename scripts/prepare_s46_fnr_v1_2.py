"""Prepare Tier-1 v1.2 delta and disjoint FNR v1.2 round-3 blind sample (n=200)."""

from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path
from typing import Any

from prepare_s46_cleanup_and_fnr_v1_1 import (
    EXP_ROOT,
    REPO_ROOT,
    TWIN_PAIRS,
    WORKSPACE,
    _compile_lexicon,
    _connected_components,
    _load_jsonl,
    _match_text,
    _parse_lexicon_yaml,
    _write_jsonl,
)

MERGED_QUEUE = WORKSPACE / "merged_body_queue.jsonl"
LEXICON_V1_1 = REPO_ROOT / "config" / "tier1_high_recall_lexicon_v1_1.yaml"
LEXICON_V1_2 = REPO_ROOT / "config" / "tier1_high_recall_lexicon_v1_2.yaml"
FNR_V1_SAMPLE = WORKSPACE / "fnr_sample_200_blind.jsonl"
FNR_V1_1_SAMPLE = WORKSPACE / "fnr_sample_200_v1_1_blind.jsonl"


def _fnr_v1_2_sort_key(body_variant_id: str) -> str:
    return hashlib.sha256(f"s46_v5_fnr_sample_v1_2|{body_variant_id}".encode("utf-8")).hexdigest()


def _stratified_sample_v1_2(candidates: list[dict[str, Any]], target_n: int) -> list[dict[str, Any]]:
    if len(candidates) < target_n:
        raise ValueError(f"Not enough candidates ({len(candidates)}) for target_n={target_n}")
    strata: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for row in candidates:
        key = (str(row.get("source_id", "UNKNOWN")), str(row.get("window_6m", "UNKNOWN")))
        strata[key].append(row)
    for key in strata:
        strata[key].sort(key=lambda r: _fnr_v1_2_sort_key(str(r["body_variant_id"])))
    sorted_keys = sorted(strata.keys())
    selected: list[dict[str, Any]] = []
    idx = {k: 0 for k in sorted_keys}
    while len(selected) < target_n:
        progressed = False
        for k in sorted_keys:
            if len(selected) >= target_n:
                break
            if idx[k] < len(strata[k]):
                selected.append(strata[k][idx[k]])
                idx[k] += 1
                progressed = True
        if not progressed:
            break
    selected.sort(key=lambda r: _fnr_v1_2_sort_key(str(r["body_variant_id"])))
    return selected


def _scan_lexicon(all_rows: list[dict[str, Any]], lexicon_path: Path, comps: dict[str, set[str]]) -> tuple[set[str], dict[str, list[str]]]:
    sections = _parse_lexicon_yaml(lexicon_path)
    ca, cb, cc = _compile_lexicon(sections)
    direct_hits: dict[str, list[str]] = {}
    for row in all_rows:
        bvid = str(row["body_variant_id"])
        text = (WORKSPACE / str(row["body_file"])).read_text(encoding="utf-8")
        hits = _match_text(text, ca, cb, cc)
        if hits:
            direct_hits[bvid] = hits
    matched = set(direct_hits.keys())
    for bvid in list(direct_hits.keys()):
        matched.update(comps[bvid])
    return matched, direct_hits


def main() -> None:
    all_rows = _load_jsonl(MERGED_QUEUE)
    by_id = {str(r["body_variant_id"]): r for r in all_rows}
    comps = _connected_components(list(by_id.keys()), TWIN_PAIRS)

    matched_v1_1, _ = _scan_lexicon(all_rows, LEXICON_V1_1, comps)
    matched_v1_2, hits_v1_2 = _scan_lexicon(all_rows, LEXICON_V1_2, comps)

    fnr_v1_ids = {str(r["body_variant_id"]) for r in _load_jsonl(FNR_V1_SAMPLE)}
    fnr_v1_1_ids = {str(r["body_variant_id"]) for r in _load_jsonl(FNR_V1_1_SAMPLE)}
    prior_fnr_ids = fnr_v1_ids | fnr_v1_1_ids

    # Load already-reviewed IDs from FNR v1 and v1.1
    fnr_v1_rev_files = list((EXP_ROOT / "fnr_200_exports_R01").rglob("content_reviews.json"))
    reviewed_prior = {
        str(r["body_variant_id"])
        for r in json.loads(fnr_v1_rev_files[0].read_text(encoding="utf-8"))["content_reviews"]
    } | {
        str(r["body_variant_id"])
        for r in json.loads(
            (EXP_ROOT / "cleanup_27_delta_4_fnr_200_R01" / "merged_fnr_200_v1_1" / "content_reviews.json").read_text(encoding="utf-8")
        )["content_reviews"]
    }

    delta_all: list[dict[str, Any]] = []
    delta_unreviewed: list[dict[str, Any]] = []
    delta_hits: collections.Counter[str] = collections.Counter()
    for row in all_rows:
        bvid = str(row["body_variant_id"])
        if bvid not in matched_v1_1 and bvid in matched_v1_2:
            delta_all.append(row)
            for h in hits_v1_2.get(bvid, ["TWIN_PROPAGATED"]):
                delta_hits[h] += 1
            if bvid not in reviewed_prior:
                delta_unreviewed.append(row)

    _write_jsonl(WORKSPACE / "queue_tier1_v1_2_delta_unreviewed.jsonl", delta_unreviewed)

    fnr_pool = [
        row
        for row in all_rows
        if str(row["body_variant_id"]) not in matched_v1_2
        and str(row["body_variant_id"]) not in prior_fnr_ids
    ]
    sample = _stratified_sample_v1_2(fnr_pool, 200)
    sample_ids = {str(r["body_variant_id"]) for r in sample}
    if sample_ids & fnr_v1_ids or sample_ids & fnr_v1_1_ids:
        raise RuntimeError("Overlap detected with prior FNR samples!")
    _write_jsonl(WORKSPACE / "fnr_sample_200_v1_2_blind.jsonl", sample)

    strata_counts = collections.Counter(f"{r.get('source_id')}|{r.get('window_6m')}" for r in sample)
    report = {
        "lexicon_version": "1.2.0",
        "total_corpus": len(all_rows),
        "tier1_v1_1_matched": len(matched_v1_1),
        "tier1_v1_2_matched": len(matched_v1_2),
        "tier1_v1_2_non_matched": len(all_rows) - len(matched_v1_2),
        "delta_new_matched_total": len(delta_all),
        "delta_already_reviewed_in_prior_fnr": len(delta_all) - len(delta_unreviewed),
        "delta_unreviewed_to_pack": len(delta_unreviewed),
        "delta_top_hits": dict(delta_hits.most_common(20)),
        "fnr_v1_2_pool_size": len(fnr_pool),
        "fnr_v1_2_sample_size": len(sample),
        "overlap_with_v1": len(sample_ids & fnr_v1_ids),
        "overlap_with_v1_1": len(sample_ids & fnr_v1_1_ids),
        "fnr_v1_2_strata": dict(sorted(strata_counts.items())),
    }
    (WORKSPACE / "tier1_v1_2_diagnostic_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
