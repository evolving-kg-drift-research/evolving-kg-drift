"""Compute exact 5-shingle Jaccard >= 0.90 twin pairs across the merged 8,746-body expansion queue.

Uses deterministic 64-perm MinHash LSH (16 bands x 4 rows) for fast candidate generation,
followed by exact 5-word-shingle Jaccard verification (>= 0.90) for zero false positives.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WS = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
TOKEN_RE = re.compile(r"\w+", re.UNICODE)
MASK64 = (1 << 64) - 1

# Deterministic 64 hash salts (a, b) for MinHash
SALTS = [
    (
        int.from_bytes(hashlib.sha256(f"mh_a_{i}".encode()).digest()[:8], "big") | 1,
        int.from_bytes(hashlib.sha256(f"mh_b_{i}".encode()).digest()[:8], "big"),
    )
    for i in range(64)
]


def _shingles_5(text: str) -> set[int]:
    toks = TOKEN_RE.findall(text.lower())
    if len(toks) < 5:
        return set()
    return {
        int.from_bytes(hashlib.blake2b(" ".join(toks[i : i + 5]).encode("utf-8"), digest_size=8).digest(), "big")
        for i in range(len(toks) - 4)
    }


def _minhash_sig(shingles: set[int]) -> list[int]:
    if not shingles:
        return [0] * 64
    return [min(((a * x + b) & MASK64) for x in shingles) for a, b in SALTS]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=DEFAULT_WS)
    parser.add_argument("--threshold", type=float, default=0.90)
    args = parser.parse_args()

    ws = args.workspace
    rows = [
        json.loads(line)
        for line in (ws / "merged_body_queue.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    shingle_map: dict[str, set[int]] = {}
    source_map: dict[str, str] = {}
    buckets: dict[tuple[int, tuple[int, ...]], list[str]] = collections.defaultdict(list)

    for r in rows:
        bvid = r["body_variant_id"]
        source_map[bvid] = r["source_id"]
        text = (ws / r["body_file"]).read_text(encoding="utf-8")
        sh = _shingles_5(text)
        shingle_map[bvid] = sh
        if not sh:
            continue
        sig = _minhash_sig(sh)
        for band in range(16):
            key = (band, tuple(sig[band * 4 : (band + 1) * 4]))
            buckets[key].append(bvid)

    cand_pairs: set[tuple[str, str]] = set()
    for members in buckets.values():
        if len(members) < 2 or len(members) > 50:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                if a > b:
                    a, b = b, a
                cand_pairs.add((a, b))

    twins: list[dict[str, object]] = []
    cross_source = 0
    for a, b in sorted(cand_pairs):
        sa, sb = shingle_map[a], shingle_map[b]
        if not sa or not sb:
            continue
        inter = len(sa & sb)
        union = len(sa | sb)
        jac = inter / union if union else 0.0
        if jac >= args.threshold:
            is_cross = source_map[a] != source_map[b]
            if is_cross:
                cross_source += 1
            twins.append({
                "left_body_variant_id": a,
                "right_body_variant_id": b,
                "left_source_id": source_map[a],
                "right_source_id": source_map[b],
                "cross_source": is_cross,
                "similarity_score": round(jac, 6),
                "algorithm_version": "shingle_5_jaccard_candidate_v1",
            })

    out_path = ws / "twin_pairs_ge_090.jsonl"
    out_path.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in twins) + ("\n" if twins else ""), encoding="utf-8")
    summary = {
        "total_bodies": len(rows),
        "candidate_pairs_checked": len(cand_pairs),
        "twin_pairs_ge_threshold": len(twins),
        "cross_source_twins": cross_source,
        "within_source_twins": len(twins) - cross_source,
        "threshold": args.threshold,
        "output_path": str(out_path.relative_to(ROOT)),
    }
    (ws / "twins_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
