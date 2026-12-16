"""Build the immutable Stage 4.9 Verified Handoff from A1 + all 4 append-only Stage 4.9 ledgers.

Read-only with respect to A1, R2, Stage 4.6 queue, and all decision ledgers (INV-03).
Refuses to overwrite an existing output directory.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
A1_PATH = ROOT / "outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl"
S46_QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
R2_QUEUE = ROOT / "outputs/m1_s49_b5_triage_20261213/queue.csv"
OUT_DIR = ROOT / "outputs/m1_s49_verified_handoff_20261213"

PINNED_SHA256 = {
    "a1": ("outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl", "662fb525ffdaa2bc8f46eda351c7015e64ffce51c4ad69c04950a95dc8ec9465"),
    "round02a": ("decisions/s49_round02a_20261213.jsonl", "cb5c91e144ac7616f74fcfc0e6043411cedc4a472b1869847904da71076b61fb"),
    "round02a_final3": ("decisions/s49_round02a_final3_20261213.jsonl", "2338766a825ffe404ae58bf63ea4a8c5d61e7b9ffba1a33e62b5a882300fbb45"),
    "struct_v1_641": ("decisions/s49_struct_v1_641_20261213.jsonl", "38e2ff39517fd1b996c90ec031e5b78d8722aa307eff601acc87c7ebe86c032b"),
    "residual_402": ("decisions/s49_residual_402_20261213.jsonl", "e2cdbcab5c0b392813cf39a0518c4edd553e008ef1882e11120f9b5cbcd54c44"),
}

WORKS_AT_AUDIT_PATTERNS: dict[str, tuple[str, ...]] = {
    "source_attribution_only": ("theo ", "cho biết", "chia sẻ với", "trả lời phỏng vấn", "nguồn tin"),
    "guest_or_interviewee_mention": ("khách mời", "diễn giả", "phỏng vấn"),
    "negated_or_speculative_role": ("cựu ", "từng là", "không còn", "rời khỏi", "từ chức", "được cho là", "tin đồn"),
}


def canonical_bytes(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def git_info() -> dict[str, Any]:
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip())
        return {"git_commit": commit, "dirty_state": dirty}
    except Exception:
        return {"git_commit": "unknown", "dirty_state": True}


def compile_handoff() -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Compile verified records, quarantined records, works_at audit, and summary stats in memory."""
    for label, (rel, expected_sha) in PINNED_SHA256.items():
        actual = sha256_file(ROOT / rel)
        if actual != expected_sha:
            raise ValueError(f"Pinned SHA-256 mismatch for {label} ({rel}): expected {expected_sha}, got {actual}")

    with R2_QUEUE.open(encoding="utf-8-sig") as fh:
        r2_expected = Counter((r["claim_id"], r["claim_sha256"]) for r in csv.DictReader(fh))
    if len(r2_expected) != 1073:
        raise ValueError(f"Expected 1073 R2 queue entries, got {len(r2_expected)}")

    dispositions: dict[str, tuple[str, dict[str, Any]]] = {}
    for key in ("round02a", "round02a_final3", "struct_v1_641", "residual_402"):
        rel = PINNED_SHA256[key][0]
        for row in load_jsonl(ROOT / rel):
            cid = str(row["claim_id"])
            if cid in dispositions:
                raise ValueError(f"Duplicate disposition for {cid}")
            dispositions[cid] = (rel, row)

    got_pairs = Counter((cid, row["original_sha256"]) for cid, (_, row) in dispositions.items())
    if got_pairs != r2_expected:
        raise ValueError("Disposition set does not exactly match R2 1073 queue")

    a1_records = load_jsonl(A1_PATH)
    if len(a1_records) != 3126:
        raise ValueError(f"Expected 3126 A1 articles, got {len(a1_records)}")

    verified_records: list[dict[str, Any]] = []
    quarantined_rows: list[dict[str, Any]] = []
    works_at_checked_total = 0
    works_at_flagged: list[dict[str, Any]] = []
    works_at_flag_counts: Counter[str] = Counter()

    stats = Counter[str]()
    mixed_articles = 0
    shifted_v5_articles = 0

    for rec in a1_records:
        aid = str(rec["body_variant_id"])
        is_a1_manual = rec.get("extractor_version") == "manual_review_a1_v1"
        if is_a1_manual:
            verified_records.append(rec)
            stats["a1_manual_claims"] += len(rec.get("claims") or [])
            continue

        new_claims: list[dict[str, Any]] = []
        kept_v5_ordinals: list[int] = []
        quar_ordinals: list[int] = []
        has_manual_repair = False

        for i, claim in enumerate(rec.get("claims") or []):
            orig_cid = f"{aid}__c{i:03d}"
            orig_sha = sha256_bytes(canonical_bytes(claim))
            disp = dispositions.get(orig_cid)
            if disp is not None:
                ledger_rel, row = disp
                if row["original_sha256"] != orig_sha or int(row["ordinal"]) != i:
                    raise ValueError(f"A1 claim hash/ordinal mismatch on {orig_cid}")
                if row["action"] == "QUARANTINE":
                    quar_ordinals.append(i)
                    stats["quarantined_claims"] += 1
                    quarantined_rows.append({
                        "claim_id": orig_cid,
                        "body_variant_id": aid,
                        "original_ordinal": i,
                        "original_sha256": orig_sha,
                        "action": "QUARANTINE",
                        "decision_id": row["decision_id"],
                        "review_id": row["review_id"],
                        "ledger": ledger_rel,
                        "rationale": row.get("rationale"),
                        "reason": row.get("reason"),
                    })
                elif row["action"] in ("REPAIR_SPAN", "REPAIR_QUOTE_ONLY"):
                    rep = row["replacement"]
                    rep_claim = dict(rep["claims"][0])
                    rep_claim["decision_id"] = row["decision_id"]
                    rep_claim["original_claim_id"] = orig_cid
                    rep_claim["original_ordinal"] = i
                    new_claims.append(rep_claim)
                    has_manual_repair = True
                    stats["manual_repaired_claims"] += 1
                else:
                    raise ValueError(f"Unexpected action {row['action']!r} on {orig_cid}")
            else:
                kept_claim = dict(claim)
                kept_claim["original_ordinal"] = i
                kept_claim["claim_id"] = orig_cid
                new_claims.append(kept_claim)
                kept_v5_ordinals.append(i)
                stats["kept_v5_claims"] += 1

                if kept_claim.get("relation_id") == "works_at":
                    works_at_checked_total += 1
                    q_low = str(kept_claim.get("evidence_quote") or "").casefold()
                    hits = [
                        cat
                        for cat, pats in WORKS_AT_AUDIT_PATTERNS.items()
                        if any(p in q_low for p in pats)
                    ]
                    if hits:
                        for h in hits:
                            works_at_flag_counts[h] += 1
                        works_at_flagged.append({
                            "claim_id": orig_cid,
                            "body_variant_id": aid,
                            "subject": kept_claim.get("subject"),
                            "object": kept_claim.get("object"),
                            "categories": hits,
                            "evidence_quote": kept_claim.get("evidence_quote"),
                        })

        if kept_v5_ordinals and has_manual_repair:
            mixed_articles += 1
        if kept_v5_ordinals and any(q < max(kept_v5_ordinals) for q in quar_ordinals):
            shifted_v5_articles += 1

        verified_records.append({
            "body_variant_id": aid,
            "body_text_sha256": rec["body_text_sha256"],
            "cache_key": rec["cache_key"],
            "claims": new_claims,
        })

    works_at_audit = {
        "guideline_id": "s49_works_at_affiliation_guideline_v1",
        "mode": "read_only_heuristic_consistency_audit",
        "checked_works_at_total": works_at_checked_total,
        "flagged_candidate_count": len(works_at_flagged),
        "flagged_category_counts": dict(works_at_flag_counts),
        "flagged_candidates": works_at_flagged,
    }
    summary = {
        "articles_total": len(verified_records),
        "kept_v5_claims": stats["kept_v5_claims"],
        "a1_manual_claims": stats["a1_manual_claims"],
        "manual_repaired_claims": stats["manual_repaired_claims"],
        "verified_claims_total": stats["kept_v5_claims"] + stats["a1_manual_claims"] + stats["manual_repaired_claims"],
        "quarantined_claims_total": stats["quarantined_claims"],
        "original_a1_claims_total": stats["kept_v5_claims"] + stats["a1_manual_claims"] + stats["manual_repaired_claims"] + stats["quarantined_claims"],
        "mixed_v5_manual_articles": mixed_articles,
        "shifted_v5_ordinal_articles": shifted_v5_articles,
        "remaining_review_required": 0,
    }
    return verified_records, quarantined_rows, works_at_audit, summary


def main() -> None:
    if OUT_DIR.exists():
        raise FileExistsError(f"Immutable output directory already exists: {OUT_DIR}")

    verified_records, quarantined_rows, works_at_audit, summary = compile_handoff()
    OUT_DIR.mkdir(parents=True, exist_ok=False)

    verified_bytes = b"".join(canonical_bytes(r) + b"\n" for r in verified_records)
    quarantined_bytes = b"".join(canonical_bytes(r) + b"\n" for r in quarantined_rows)
    works_at_bytes = (json.dumps(works_at_audit, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")

    (OUT_DIR / "extracted_claims_verified.jsonl").write_bytes(verified_bytes)
    (OUT_DIR / "quarantined_claims_858.jsonl").write_bytes(quarantined_bytes)
    (OUT_DIR / "works_at_checked_audit.json").write_bytes(works_at_bytes)

    manifest = {
        "handoff_id": "m1_s49_verified_handoff_20261213",
        "scope": "Stage 4.9 immutable compiled handoff (A1 + 4 append-only decision ledgers). Stage 4.10 not executed.",
        **git_info(),
        "inputs": {
            **{k: {"path": rel, "sha256": sha} for k, (rel, sha) in PINNED_SHA256.items()},
            "s46_queue": {"path": S46_QUEUE.relative_to(ROOT).as_posix(), "sha256": sha256_file(S46_QUEUE)},
            "r2_queue": {"path": R2_QUEUE.relative_to(ROOT).as_posix(), "sha256": sha256_file(R2_QUEUE)},
        },
        "outputs": {
            "extracted_claims_verified.jsonl": sha256_bytes(verified_bytes),
            "quarantined_claims_858.jsonl": sha256_bytes(quarantined_bytes),
            "works_at_checked_audit.json": sha256_bytes(works_at_bytes),
        },
        "summary": summary,
        "works_at_audit_summary": {
            "checked_works_at_total": works_at_audit["checked_works_at_total"],
            "flagged_candidate_count": works_at_audit["flagged_candidate_count"],
            "flagged_category_counts": works_at_audit["flagged_category_counts"],
        },
    }
    (OUT_DIR / "handoff_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
