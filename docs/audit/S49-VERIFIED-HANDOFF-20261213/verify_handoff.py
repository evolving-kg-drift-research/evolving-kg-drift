"""Independent read-only verifier for the Stage 4.9 Verified Handoff across all 3,126 articles.

Run via WSL2 venv (pyarrow is imported by stage_4_10_to_4_18_prod):
  wsl -e env PYTHONPATH=src:. /home/ducan/.venv-evolving-kg/bin/python docs/audit/S49-VERIFIED-HANDOFF-20261213/verify_handoff.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_handoff as bh  # noqa: E402
from kg_pipeline.stage_4_10_exact_span_and_er import ground_claim_exact_span  # noqa: E402
from kg_pipeline.stage_4_10_to_4_16_bridge import load_ontology_v2_rules, validate_claim_ontology_v2  # noqa: E402
from kg_pipeline.stage_4_10_to_4_18_prod import MANUAL, V5, claim_assertion, claim_lineage  # noqa: E402


def main() -> None:
    manifest_path = bh.OUT_DIR / "handoff_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing handoff manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # 1. Verify pinned inputs unchanged (INV-03) and output files match manifest SHA-256
    for label, (rel, expected_sha) in bh.PINNED_SHA256.items():
        actual = bh.sha256_file(ROOT / rel)
        if actual != expected_sha:
            raise ValueError(f"Input integrity violation on {label}: {actual} != {expected_sha}")
    for fname, expected_sha in manifest["outputs"].items():
        actual = bh.sha256_file(bh.OUT_DIR / fname)
        if actual != expected_sha:
            raise ValueError(f"Output SHA-256 mismatch on {fname}: {actual} != {expected_sha}")

    # 2. Determinism check: rebuild in memory and verify exact byte-level SHA-256 match
    re_verified, re_quar, _, re_summary = bh.compile_handoff()
    re_ver_sha = bh.sha256_bytes(b"".join(bh.canonical_bytes(r) + b"\n" for r in re_verified))
    re_quar_sha = bh.sha256_bytes(b"".join(bh.canonical_bytes(r) + b"\n" for r in re_quar))
    if re_ver_sha != manifest["outputs"]["extracted_claims_verified.jsonl"]:
        raise ValueError("Determinism check FAILED for extracted_claims_verified.jsonl")
    if re_quar_sha != manifest["outputs"]["quarantined_claims_858.jsonl"]:
        raise ValueError("Determinism check FAILED for quarantined_claims_858.jsonl")

    # 3. Full-corpus production contract verification across all 3,126 articles
    s46_rows = {r["body_variant_id"]: r for r in bh.load_jsonl(bh.S46_QUEUE)}
    verified_records = bh.load_jsonl(bh.OUT_DIR / "extracted_claims_verified.jsonl")
    if len(verified_records) != 3126:
        raise ValueError(f"Expected 3126 articles, got {len(verified_records)}")
    if {r["body_variant_id"] for r in verified_records} != set(s46_rows):
        raise ValueError("Verified handoff body_variant_id set does not match Stage 4.6 queue")

    ontology_rules = load_ontology_v2_rules(ROOT / "config/ontology.yaml")
    seen_cids: set[str] = set()
    counts: Counter[str] = Counter()
    assertion_counts: Counter[str] = Counter()
    v5_anomalies: list[dict[str, object]] = []

    for rec in verified_records:
        aid = rec["body_variant_id"]
        s46 = s46_rows[aid]
        body_text = (bh.WORKSPACE / s46["body_file"]).read_text(encoding="utf-8")
        actual_body_sha = bh.sha256_bytes(body_text.encode("utf-8"))
        if actual_body_sha != rec["body_text_sha256"] or actual_body_sha != s46["body_text_sha256"]:
            raise ValueError(f"Body SHA-256 mismatch on {aid}")

        for idx, claim in enumerate(rec["claims"]):
            lineage = claim_lineage(rec, idx, claim)
            cid = lineage["claim_id"]
            if cid in seen_cids:
                raise ValueError(f"Duplicate claim_id: {cid}")
            seen_cids.add(cid)
            counts[lineage["extractor_version"]] += 1

            status, _, _, _ = claim_assertion(claim, lineage["extractor_version"])
            assertion_counts[status] += 1

            grounded, err = ground_claim_exact_span(claim, body_text, actual_body_sha)
            if err is not None or grounded is None:
                raise ValueError(f"Span grounding failed on {cid}: {err}")
            if lineage["extractor_version"] == MANUAL:
                if grounded != {**claim, "body_text_sha256": actual_body_sha}:
                    raise ValueError(f"Manual span/hash mismatch on {cid}")
            else:
                if body_text.find(claim["evidence_quote"], grounded["evidence_span_start"] + 1) >= 0:
                    v5_anomalies.append({"claim_id": cid, "issue": "V5_MULTI_OCCURRENCE_QUOTE"})
                if claim.get("span_verified") is not True:
                    v5_anomalies.append({"claim_id": cid, "issue": "V5_SPAN_VERIFIED_NOT_TRUE"})
                if claim.get("strict_ontology_valid") is not True:
                    v5_anomalies.append({"claim_id": cid, "issue": "V5_STRICT_ONTOLOGY_NOT_TRUE"})

            ont_err = validate_claim_ontology_v2(grounded, ontology_rules)
            if ont_err is not None:
                raise ValueError(f"Ontology validation failed on {cid}: {ont_err}")

    if v5_anomalies:
        raise ValueError(f"Found {len(v5_anomalies)} kept V5 anomalies (sample: {v5_anomalies[:5]})")

    if len(seen_cids) != 11209 or counts[V5] != 10992 or counts[MANUAL] != 217:
        raise ValueError(f"Unexpected claim counts: total={len(seen_cids)}, by_version={dict(counts)}")

    result = {
        "status": "PASS",
        "articles_verified": len(verified_records),
        "claims_verified": len(seen_cids),
        "by_extractor_version": dict(counts),
        "by_assertion_status": dict(assertion_counts),
        "v5_anomalies": 0,
        "determinism_exact_match": True,
        "summary": re_summary,
    }
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
