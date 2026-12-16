"""Read-only check of the 30 pending proposals against A1, the R2 ledger and source text."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_s49_a1_handoff as audit  # noqa: E402

R2 = ROOT / "outputs/m1_s49_a1_audit_20261212_r2"


def main() -> None:
    manifest = json.loads((HERE / "manifest.json").read_bytes())
    inputs = manifest["inputs"]
    audit.require(audit.sha256_json(inputs["files"]) == inputs["data_hash"], "Input list changed")
    audit.require(audit.sha256_json(manifest["config"]) == inputs["config_hash"], "Config changed")
    for name, digest in (inputs["files"] | manifest["config"]["files"]).items():
        audit.require(audit.sha256_file(ROOT / name) == digest, f"Changed input: {name}")
    for name in ("proposals.jsonl", "REPORT.md"):
        audit.require(audit.sha256_file(HERE / name) == manifest["artifacts"]["hashes"][name], name)

    queue, records, _ = audit.check_inputs()
    a1 = audit.indexed(records, 3126)
    articles = audit.indexed(audit.rows(R2 / "articles.jsonl"), 3126)
    flagged = [c for c in audit.rows(R2 / "claims.jsonl") if c["disposition"] == "REVIEW_REQUIRED"]
    q7 = {c["claim_id"] for c in flagged if not c.get("assertion_status")}
    v5 = {c["claim_id"] for c in flagged if "V5_ONTOLOGY_DISAGREEMENT" in c["reasons"]}
    ids = {c["body_variant_id"] for c in flagged if c["claim_id"] in q7 | v5}
    expected = {c["claim_id"]: c for c in flagged if c["body_variant_id"] in ids}
    counts = len(flagged), len(q7), len(v5), len(q7 & v5), len(ids), len(expected)
    audit.require(counts == (1073, 21, 11, 6, 21, 30), f"Selection changed: {counts}")

    proposals = audit.rows(HERE / "proposals.jsonl")
    audit.require([p["claim_id"] for p in proposals] == sorted(expected), "Missing, extra or duplicate ID")
    totals = Counter(p["recommendation"] for p in proposals)
    audit.require(totals == {"REVIEW_SPAN": 4, "NEED_EVIDENCE": 3, "QUARANTINE": 23}, "Wrong counts")
    rules = audit.load_ontology_v2_rules(audit.ONTOLOGY)
    bodies = {}
    for n, p in enumerate(proposals, 1):
        key = p["claim_id"]
        c = expected[key]
        aid = c["body_variant_id"]
        record, meta = a1[aid], queue[aid]
        if aid not in bodies:
            bodies[aid] = (audit.WORKSPACE / meta["body_file"]).read_text(encoding="utf-8")
            audit.require(audit.verify_cache(record, bodies[aid]) == articles[aid]["cache_sha256"], aid)
        body = bodies[aid]
        audit.require(audit.sha256_text(body) == record["body_text_sha256"] == meta["body_text_sha256"]
                      == p["body_text_sha256"] and meta["source_id"] == p["source_id"], key)
        claim = record["claims"][c["ordinal"]]
        audit.require(p["case_id"] == f"02A-{n:02d}" and p["review_status"] == "PENDING_HUMAN_REVIEW", key)
        audit.require(p["original_claim"] == claim and p["r2"] == c == audit.assess(record, c["ordinal"], body, rules), key)
        excerpt = p["excerpt"]
        start, end, text = excerpt["start"], excerpt["end"], excerpt["text"]
        audit.require(0 <= start < end <= len(body) and body[start:end] == text
                      and body.find(text) == start and body.find(text, start + 1) == -1
                      and audit.sha256_text(text) == excerpt["sha256"], key)
        if p["recommendation"] == "REVIEW_SPAN":
            audit.require(excerpt["role"] == "PROPOSED_SPAN", key)
            candidate = dict(claim, evidence_quote=text)
            grounded, error = audit.ground_claim_exact_span(candidate, body, p["body_text_sha256"])
            audit.require(not error and grounded and grounded["evidence_text_hash"] == excerpt["sha256"], key)
            audit.require(not audit.validate_claim_ontology_v2(candidate, rules), key)
            audit.require(audit.claim_assertion(candidate, c["extractor_version"])[:3] == ("ASSERTED", False, False), key)
        else:
            audit.require(excerpt["role"] == "CONTEXT_ONLY", key)
    print(f"{len(bodies)} bodies, {len(proposals)} records, {dict(totals)}. No decisions applied.")


if __name__ == "__main__":
    main()
