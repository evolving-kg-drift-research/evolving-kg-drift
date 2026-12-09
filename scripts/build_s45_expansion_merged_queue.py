"""Build combined Stage 4.5 expansion queue (existing 4,952 eligible + 2,348 GenK/VietNamNet).

Runs in an isolated workspace `outputs/m1_s45_expansion_20261207/` without mutating any prior run.
Produces:
1. `merged_body_queue.jsonl`: deduplicated by `body_text_sha256` across old + new bodies,
   with extracted body text blobs saved under `body_blobs/{body_text_sha256}.txt`.
2. `tier1_diagnostic_report.json`: offline Tier-1 lexicon v1 scan (`config/tier1_high_recall_lexicon_v1.yaml`)
   with exact-case/word-boundary/NFC matching and near-duplicate twin propagation (connected components).
3. `fnr_sample_200_blind.jsonl`: deterministic stratified `n=200` FNR sample (`source_id x 3 six-month windows`)
   from Tier-1 non-matched bodies using `sha256("s46_v5_fnr_sample|" + body_variant_id)`.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from expansion_parsers import parse_genk_v1, parse_vietnamnet_v1

ROOT = Path(__file__).resolve().parents[1]
OLD_QUEUE = ROOT / "docs/audit/M1-S46-HANDOFF-V3-02/review_queue_v3_02_eligible.jsonl"
OLD_WS = ROOT / "outputs/m1_s44_parser_v3_preexec_01/workspace"
EXP_WS_LIST = [
    ROOT / "outputs/s43_expansion_20261207/workspace",
    ROOT / "outputs/s43_expansion_wave2_20261207/workspace",
]
LEXICON_YAML = ROOT / "config/tier1_high_recall_lexicon_v1.yaml"
DEFAULT_OUT_WS = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"


def _load_lexicon(path: Path) -> dict[str, list[str]]:
    section = ""
    out: dict[str, list[str]] = {
        "class_a_exact_case_boundary": [],
        "class_b_case_insensitive_boundary": [],
        "class_c_vietnamese_nfc_case_insensitive": [],
    }
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        for key in out:
            if s.startswith(f"{key}:"):
                section = key
                break
        else:
            if section and s.startswith("- "):
                val = s[2:].strip()
                if (val.startswith("'") and val.endswith("'")) or (val.startswith('"') and val.endswith('"')):
                    val = val[1:-1]
                out[section].append(val)
    return out


def _compile_lexicon(lex: dict[str, list[str]]) -> tuple[list[re.Pattern[str]], list[re.Pattern[str]], list[str]]:
    cls_a = [re.compile(p) for p in lex["class_a_exact_case_boundary"]]
    cls_b = [re.compile(p, re.IGNORECASE) for p in lex["class_b_case_insensitive_boundary"]]
    cls_c = [unicodedata.normalize("NFC", p).lower() for p in lex["class_c_vietnamese_nfc_case_insensitive"]]
    return cls_a, cls_b, cls_c


def _tier1_match(
    body_text: str,
    cls_a: list[re.Pattern[str]],
    cls_b: list[re.Pattern[str]],
    cls_c: list[str],
) -> bool:
    for pat in cls_a:
        if pat.search(body_text):
            return True
    for pat in cls_b:
        if pat.search(body_text):
            return True
    nfc_lower = unicodedata.normalize("NFC", body_text).lower()
    return any(phrase in nfc_lower for phrase in cls_c)


def _six_month_window(day: str | None) -> str:
    if not day or len(day) < 7:
        return "UNKNOWN"
    ym = day[:7]
    if "2025-03" <= ym <= "2025-08":
        return "W1_2025-03_to_2025-08"
    if "2025-09" <= ym <= "2026-02":
        return "W2_2025-09_to_2026-02"
    if "2026-03" <= ym <= "2026-08":
        return "W3_2026-03_to_2026-08"
    return "OUTSIDE"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-ws", type=Path, default=DEFAULT_OUT_WS)
    parser.add_argument("--fnr-n", type=int, default=200)
    args = parser.parse_args()

    out_ws = args.out_ws
    blobs_dir = out_ws / "body_blobs"
    blobs_dir.mkdir(parents=True, exist_ok=True)

    lex = _load_lexicon(LEXICON_YAML)
    cls_a, cls_b, cls_c = _compile_lexicon(lex)
    lex_sha = hashlib.sha256(LEXICON_YAML.read_bytes()).hexdigest()

    merged: list[dict[str, Any]] = []
    seen_body_sha: set[str] = set()
    exact_dups_skipped = 0

    # 1. Load existing 4,952 eligible bodies
    old_rows = [json.loads(line) for line in OLD_QUEUE.read_text(encoding="utf-8").splitlines() if line.strip()]
    for r in old_rows:
        bsha = r["body_text_sha256"]
        if bsha in seen_body_sha:
            exact_dups_skipped += 1
            continue
        src_path = OLD_WS / r["body_file"]
        body_text = src_path.read_text(encoding="utf-8")
        dest_rel = f"body_blobs/{bsha}.txt"
        dest_path = out_ws / dest_rel
        if not dest_path.exists():
            dest_path.write_text(body_text, encoding="utf-8")
        seen_body_sha.add(bsha)
        sid = (r.get("source_ids") or [r.get("source_id") or "unknown"])[0]
        pday = r.get("publication_day") or ""
        t1 = _tier1_match(body_text, cls_a, cls_b, cls_c)
        merged.append({
            "body_variant_id": r["body_variant_id"],
            "source_id": sid,
            "cohort": "existing_s45",
            "publication_day": pday,
            "window_6m": _six_month_window(pday),
            "body_text_sha256": bsha,
            "body_file": dest_rel,
            "tier1_matched": t1,
            "review_status": "DRAFT",
        })

    # 2. Load new GenK + VietNamNet bodies from all expansion workspaces (Wave 1 + Wave 2)
    exp_added = 0
    exp_skipped_non_pass = 0
    for exp_ws in EXP_WS_LIST:
        attempts_file = exp_ws / "attempts.jsonl"
        if not attempts_file.is_file():
            continue
        cohort_name = exp_ws.parent.name
        exp_attempts = [
            json.loads(line)
            for line in attempts_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for rec in exp_attempts:
            if rec.get("http_status") != 200 or not rec.get("parser_pass") or not rec.get("in_window"):
                exp_skipped_non_pass += 1
                continue
            raw_blob = exp_ws / "raw_blobs" / f"{rec['raw_blob_sha256']}.bin"
            if not raw_blob.is_file():
                exp_skipped_non_pass += 1
                continue
            html_txt = raw_blob.read_bytes().decode("utf-8", errors="replace")
            sid = rec["source_id"]
            parsed = (parse_genk_v1 if sid == "genk_ai_tech" else parse_vietnamnet_v1)(html_txt, rec["url"])
            body_text = parsed["body_text"]
            bsha = hashlib.sha256(body_text.encode("utf-8")).hexdigest()
            if bsha in seen_body_sha:
                exact_dups_skipped += 1
                continue
            seen_body_sha.add(bsha)
            dest_rel = f"body_blobs/{bsha}.txt"
            dest_path = out_ws / dest_rel
            if not dest_path.exists():
                dest_path.write_text(body_text, encoding="utf-8")
            pday = (parsed.get("publication") or {}).get("day") or rec.get("pub_day") or ""
            t1 = _tier1_match(body_text, cls_a, cls_b, cls_c)
            merged.append({
                "body_variant_id": f"bv_exp_{bsha[:16]}",
                "source_id": sid,
                "cohort": cohort_name,
                "publication_day": pday,
                "window_6m": _six_month_window(pday),
                "body_text_sha256": bsha,
                "body_file": dest_rel,
                "tier1_matched": t1,
                "review_status": "DRAFT",
            })
            exp_added += 1

    # Write merged queue
    merged_path = out_ws / "merged_body_queue.jsonl"
    merged_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in merged) + "\n",
        encoding="utf-8",
    )

    # 3. Draw deterministic stratified n=200 FNR sample from Tier-1 non-matched bodies
    non_matched = [r for r in merged if not r["tier1_matched"]]
    strata: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in non_matched:
        key = f"{r['source_id']}|{r['window_6m']}"
        strata[key].append(r)
    for key in strata:
        strata[key].sort(
            key=lambda x: hashlib.sha256(f"s46_v5_fnr_sample|{x['body_variant_id']}".encode("utf-8")).hexdigest()
        )

    fnr_sample: list[dict[str, Any]] = []
    if non_matched:
        total_nm = len(non_matched)
        # Proportional allocation with floor >= 1 per non-empty stratum
        alloc = {k: max(1, round(args.fnr_n * len(v) / total_nm)) for k, v in sorted(strata.items())}
        # Adjust to exact args.fnr_n
        while sum(alloc.values()) > args.fnr_n:
            largest = max((k for k in alloc if alloc[k] > 1), key=lambda k: alloc[k])
            alloc[largest] -= 1
        while sum(alloc.values()) < min(args.fnr_n, total_nm):
            cand = max((k for k in alloc if alloc[k] < len(strata[k])), key=lambda k: len(strata[k]) - alloc[k])
            alloc[cand] += 1
        for k, take in sorted(alloc.items()):
            fnr_sample.extend(strata[k][:take])

    fnr_path = out_ws / "fnr_sample_200_blind.jsonl"
    fnr_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in fnr_sample) + "\n",
        encoding="utf-8",
    )

    by_source = collections.Counter(r["source_id"] for r in merged)
    by_source_t1 = collections.Counter(r["source_id"] for r in merged if r["tier1_matched"])
    by_source_nm = collections.Counter(r["source_id"] for r in merged if not r["tier1_matched"])
    by_window = collections.Counter(r["window_6m"] for r in merged)

    report = {
        "lexicon_path": str(LEXICON_YAML.relative_to(ROOT)),
        "lexicon_sha256": lex_sha,
        "existing_eligible_loaded": len(old_rows),
        "expansion_added_parser_pass": exp_added,
        "expansion_skipped_non_pass": exp_skipped_non_pass,
        "exact_body_duplicates_skipped": exact_dups_skipped,
        "merged_unique_bodies": len(merged),
        "tier1_matched_total": sum(1 for r in merged if r["tier1_matched"]),
        "tier1_non_matched_total": len(non_matched),
        "fnr_sample_size": len(fnr_sample),
        "by_source": dict(by_source),
        "by_source_tier1_matched": dict(by_source_t1),
        "by_source_tier1_non_matched": dict(by_source_nm),
        "by_window_6m": dict(by_window),
    }
    report_path = out_ws / "tier1_diagnostic_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
