"""Prepare Stage 4.6 Tier-1 cleanup (27 articles), v1.1 lexicon delta, and disjoint FNR v1.1 sample (n=200)."""

from __future__ import annotations

import collections
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
EXP_ROOT = REPO_ROOT / "outputs" / "m1_s45_expansion_full_20261208"
WORKSPACE = EXP_ROOT / "workspace"
MERGED_QUEUE = WORKSPACE / "merged_body_queue.jsonl"
TWIN_PAIRS = WORKSPACE / "twin_pairs_ge_090.jsonl"
FNR_V1_SAMPLE = WORKSPACE / "fnr_sample_200_blind.jsonl"
LEXICON_V1_1 = REPO_ROOT / "config" / "tier1_high_recall_lexicon_v1_1.yaml"

PENDING_SOURCES = [
    EXP_ROOT / "tier1_vnexpress_exports_R01_20261209_full" / "merged" / "pending_reviews.json",
    EXP_ROOT / "tier1_tuoitre_exports_R01" / "merged" / "pending_reviews.json",
    EXP_ROOT / "tier1_genk_exports_R01_20261209" / "merged" / "pending_reviews.json",
    EXP_ROOT / "tier1_vietnamnet_exports_R01_20261209_v2" / "merged" / "pending_reviews.json",
]
SPAN_ERROR_IDS = ["bodyvariant_8ef027f38b3630c86023d1f116c6f30b"]


def _parse_lexicon_yaml(path: Path) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {
        "class_a_exact_case_boundary": [],
        "class_b_case_insensitive_boundary": [],
        "class_c_vietnamese_nfc_case_insensitive": [],
    }
    current: str | None = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.endswith(":") and line[:-1] in sections:
            current = line[:-1]
            continue
        if current and line.startswith("- "):
            item = line[2:].strip()
            if (item.startswith("'") and item.endswith("'")) or (
                item.startswith('"') and item.endswith('"')
            ):
                item = item[1:-1]
            sections[current].append(item)
        elif not line.startswith("- ") and ":" in line:
            current = None
    for key, vals in sections.items():
        if not vals:
            raise ValueError(f"Empty lexicon section: {key} in {path}")
    return sections


def _compile_lexicon(
    sections: dict[str, list[str]],
) -> tuple[list[tuple[str, re.Pattern[str]]], list[tuple[str, re.Pattern[str]]], list[str]]:
    class_a = [(p, re.compile(p)) for p in sections["class_a_exact_case_boundary"]]
    class_b = [
        (p, re.compile(p, re.IGNORECASE)) for p in sections["class_b_case_insensitive_boundary"]
    ]
    class_c = [
        unicodedata.normalize("NFC", p).casefold()
        for p in sections["class_c_vietnamese_nfc_case_insensitive"]
    ]
    return class_a, class_b, class_c


def _match_text(
    text: str,
    class_a: list[tuple[str, re.Pattern[str]]],
    class_b: list[tuple[str, re.Pattern[str]]],
    class_c: list[str],
) -> list[str]:
    hits: list[str] = []
    for pat_str, pat in class_a:
        if pat.search(text):
            hits.append(f"A:{pat_str}")
    for pat_str, pat in class_b:
        if pat.search(text):
            hits.append(f"B:{pat_str}")
    nfc_cf = unicodedata.normalize("NFC", text).casefold()
    for phrase in class_c:
        if phrase in nfc_cf:
            hits.append(f"C:{phrase}")
    return hits


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else ""),
        encoding="utf-8",
    )


def _connected_components(ids: list[str], pairs_path: Path) -> dict[str, set[str]]:
    parent: dict[str, str] = {i: i for i in ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for row in _load_jsonl(pairs_path):
        a = row.get("body_variant_id_a") or row.get("id_a") or row.get("left_id")
        b = row.get("body_variant_id_b") or row.get("id_b") or row.get("right_id")
        if a in parent and b in parent:
            union(a, b)

    comps: dict[str, set[str]] = collections.defaultdict(set)
    for i in ids:
        comps[find(i)].add(i)
    return {i: comps[find(i)] for i in ids}


def _fnr_sort_key(body_variant_id: str) -> str:
    return hashlib.sha256(f"s46_v5_fnr_sample_v1_1|{body_variant_id}".encode("utf-8")).hexdigest()


def _stratified_sample(
    candidates: list[dict[str, Any]], target_n: int
) -> list[dict[str, Any]]:
    if len(candidates) < target_n:
        raise ValueError(f"Not enough candidates ({len(candidates)}) for target_n={target_n}")
    strata: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for row in candidates:
        key = (str(row.get("source_id", "UNKNOWN")), str(row.get("window_6m", "UNKNOWN")))
        strata[key].append(row)
    for key in strata:
        strata[key].sort(key=lambda r: _fnr_sort_key(str(r["body_variant_id"])))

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
    if len(selected) != target_n:
        raise RuntimeError(f"Expected {target_n} sampled rows, got {len(selected)}")
    selected.sort(key=lambda r: _fnr_sort_key(str(r["body_variant_id"])))
    return selected


def main() -> None:
    all_rows = _load_jsonl(MERGED_QUEUE)
    by_id = {str(r["body_variant_id"]): r for r in all_rows}
    if len(by_id) != len(all_rows):
        raise ValueError("Duplicate body_variant_id in merged_body_queue.jsonl")

    # 1. Cleanup 27 articles
    cleanup_ids: list[str] = []
    seen_cleanup: set[str] = set()
    for p in PENDING_SOURCES:
        data = json.loads(p.read_text(encoding="utf-8"))
        pen_rows = next(iter(data.values())) if isinstance(data, dict) else data
        for item in pen_rows:
            bvid = str(item["body_variant_id"])
            if bvid not in seen_cleanup:
                seen_cleanup.add(bvid)
                cleanup_ids.append(bvid)
    for bvid in SPAN_ERROR_IDS:
        if bvid not in seen_cleanup:
            seen_cleanup.add(bvid)
            cleanup_ids.append(bvid)

    cleanup_rows = [by_id[bvid] for bvid in cleanup_ids]
    if len(cleanup_rows) != 27:
        raise RuntimeError(f"Expected 27 cleanup rows, got {len(cleanup_rows)}")
    _write_jsonl(WORKSPACE / "queue_tier1_cleanup_27.jsonl", cleanup_rows)

    # 2. Scan lexicon v1.1 + twin connected components
    sections = _parse_lexicon_yaml(LEXICON_V1_1)
    class_a, class_b, class_c = _compile_lexicon(sections)

    direct_hits: dict[str, list[str]] = {}
    for row in all_rows:
        bvid = str(row["body_variant_id"])
        body_path = WORKSPACE / str(row["body_file"])
        text = body_path.read_text(encoding="utf-8")
        hits = _match_text(text, class_a, class_b, class_c)
        if hits:
            direct_hits[bvid] = hits

    comps = _connected_components(list(by_id.keys()), TWIN_PAIRS)
    matched_v1_1: set[str] = set(direct_hits.keys())
    twin_propagated: set[str] = set()
    for bvid in list(direct_hits.keys()):
        for member in comps[bvid]:
            if member not in matched_v1_1:
                matched_v1_1.add(member)
                twin_propagated.add(member)

    # Load FNR v1 sample & resolved reviews
    fnr_v1_rows = _load_jsonl(FNR_V1_SAMPLE)
    fnr_v1_ids = {str(r["body_variant_id"]) for r in fnr_v1_rows}
    fnr_v1_review_files = list((EXP_ROOT / "fnr_200_exports_R01").rglob("content_reviews.json"))
    if len(fnr_v1_review_files) != 1:
        raise RuntimeError(f"Expected 1 FNR v1 content_reviews.json, found {len(fnr_v1_review_files)}")
    fnr_v1_resolved = {
        str(r["body_variant_id"])
        for r in json.loads(fnr_v1_review_files[0].read_text(encoding="utf-8"))["content_reviews"]
    }

    delta_all: list[dict[str, Any]] = []
    delta_unreviewed: list[dict[str, Any]] = []
    delta_hit_counts: collections.Counter[str] = collections.Counter()
    for row in all_rows:
        bvid = str(row["body_variant_id"])
        if not row.get("tier1_matched") and bvid in matched_v1_1:
            delta_all.append(row)
            for h in direct_hits.get(bvid, ["TWIN_PROPAGATED"]):
                delta_hit_counts[h] += 1
            if bvid not in fnr_v1_resolved:
                delta_unreviewed.append(row)

    _write_jsonl(WORKSPACE / "queue_tier1_v1_1_delta_unreviewed.jsonl", delta_unreviewed)

    # 3. Stratified disjoint FNR v1.1 sample (n=200)
    fnr_pool = [
        row
        for row in all_rows
        if str(row["body_variant_id"]) not in matched_v1_1
        and str(row["body_variant_id"]) not in fnr_v1_ids
    ]
    fnr_v1_1_sample = _stratified_sample(fnr_pool, 200)
    fnr_v1_1_ids = {str(r["body_variant_id"]) for r in fnr_v1_1_sample}
    overlap = fnr_v1_ids & fnr_v1_1_ids
    if overlap:
        raise RuntimeError(f"FNR v1.1 sample overlaps with v1: {len(overlap)}")
    _write_jsonl(WORKSPACE / "fnr_sample_200_v1_1_blind.jsonl", fnr_v1_1_sample)

    strata_counts = collections.Counter(
        f"{r.get('source_id')}|{r.get('window_6m')}" for r in fnr_v1_1_sample
    )
    report = {
        "lexicon_version": "1.1.0",
        "total_corpus": len(all_rows),
        "cleanup_count": len(cleanup_rows),
        "tier1_v1_matched": sum(1 for r in all_rows if r.get("tier1_matched")),
        "tier1_v1_1_matched": len(matched_v1_1),
        "tier1_v1_1_non_matched": len(all_rows) - len(matched_v1_1),
        "tier1_v1_1_twin_propagated": len(twin_propagated),
        "delta_new_matched_total": len(delta_all),
        "delta_already_reviewed_in_fnr_v1": len(delta_all) - len(delta_unreviewed),
        "delta_unreviewed_to_pack": len(delta_unreviewed),
        "delta_top_hits": dict(delta_hit_counts.most_common(20)),
        "fnr_v1_1_pool_size": len(fnr_pool),
        "fnr_v1_1_sample_size": len(fnr_v1_1_sample),
        "fnr_v1_overlap_count": len(overlap),
        "fnr_v1_1_strata": dict(sorted(strata_counts.items())),
    }
    (WORKSPACE / "tier1_v1_1_diagnostic_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
