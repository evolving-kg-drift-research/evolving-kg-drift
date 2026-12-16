"""Stage 4.10 alone, on fixture bundles only. No adjudication, mappings or graph writes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from temporal.evidence_time import BASIS_PUBLISHER, BASIS_WAYBACK, extract_publisher_published_at

from .hashing import sha256_file, sha256_json, sha256_text
from .inventory import WAYBACK_CAPTURE_ADAPTER_VERSION
from .stage_4_10_to_4_18_prod import (
    APPROVED_SOURCES, MANUAL, POLICY_VERSION_TEMPORAL, RULE_VERSION_Q7, _parse_iso_dt,
    claim_assertion, claim_lineage, ground_claim_exact_span, load_ontology_v2_rules,
    resolve_article_temporal_v2, validate_claim_ontology_v2,
)
from .storage import write_json_immutable
from .temporal_normalization import run_stage410_temporal_normalization, verify_stage410_artifacts

Row = dict[str, Any]
POLICY = {
    "rule_version": POLICY_VERSION_TEMPORAL,
    "allowed_observation_bases": [BASIS_WAYBACK, BASIS_PUBLISHER],
    "confidence_by_basis": {BASIS_WAYBACK: 0.96, BASIS_PUBLISHER: 0.75},
}


def _index(records: list[Row]) -> dict[str, Row]:
    indexed = {r["body_variant_id"]: r for r in records}
    if not indexed or not all(indexed) or len(records) != len(indexed):
        raise ValueError("Empty, missing or duplicate body_variant_id")
    return indexed


def _clock(sv: Row, decision: Row, *, publisher_parser=extract_publisher_published_at) -> Row:
    aid = sv["body_variant_id"]
    path, raw = Path(sv["raw_html_path"]), sv["raw_blob_sha256"]
    if sha256_file(path) != raw or sha256_text(sv["clean_text"]) != sv["body_sha256"]:
        raise ValueError(f"Unbound raw HTML or clean body: {aid}")
    published = publisher_parser(path.read_bytes())
    archive = _parse_iso_dt(sv.get("archive_datetime"))
    retrieved = _parse_iso_dt(sv.get("retrieved_at_real"))
    if sv.get("archive_datetime") is not None and (
        not archive or sv.get("adapter_version") != WAYBACK_CAPTURE_ADAPTER_VERSION
        or not retrieved or archive > retrieved
    ):
        raise ValueError(f"Unverified archive capture: {aid}")
    # Each source represents exactly one raw retrieval, with no cross-version minima.
    meta = {"body_variant_id": aid, "source_id": sv["source_id"], "raw_html_path": str(path),
            "published_at_declared": published[0].isoformat() if published else None}
    index = {"hashes_by_bv": {aid: [raw]}, "html_by_hash": {raw: path}, "ret_by_hash": {
        raw: {"archive_datetime": archive, "retrieved_at_real": retrieved}}}
    info = resolve_article_temporal_v2(meta, index, {aid: decision["decision"]})
    modified = _parse_iso_dt(info["date_modified_utc"])
    info.update(published_at_declared=meta["published_at_declared"],
                publisher_parser=published[2] if published else None,
                modified_after_publication=modified > published[0] if modified and published else None)
    return info


def run_stage410_fixture(bundle: Row, run_dir: Path) -> Row:
    """Bind mixed extraction rows to fixture proofs and independently read back all three outputs."""
    if bundle.get("scope") != "fixture":
        raise ValueError("Stage 4.9 Production verification is outstanding. Fixture input only.")
    if run_dir.exists():
        raise FileExistsError(run_dir)
    articles = _index(bundle["articles"])
    sources = _index(bundle["source_versions"])
    decisions = _index(bundle["decisions"])
    if articles.keys() != sources.keys() or articles.keys() != decisions.keys():
        raise ValueError("Article, source and decision sets must match")
    review = bundle.get("review") or {}
    accepted = set(review.get("accepted", []))
    if review and (review.get("status") != "APPROVED" or accepted.intersection(review["review_required"])):
        raise ValueError("Invalid manual review")
    ontology = Path(__file__).resolve().parents[2] / "config/ontology.yaml"
    rules = load_ontology_v2_rules(ontology)
    claims, provenance, proofs = [], [], []
    lineage: dict[str, Row] = {}
    clocks = {}
    for aid, article in sorted(articles.items()):
        sv, decision = sources[aid], decisions[aid]
        source, body_hash = sv["source_id"], sv["body_sha256"]
        if (decision["decision"] != "INCLUDE" or source not in APPROVED_SOURCES
                or decision["source_id"] != source or article.get("source_id", source) != source
                or not article["body_text_sha256"] == body_hash == decision["body_text_sha256"]
                or not sv["retrieval_id"] or not sv["source_version_id"] or not sv["source_url"]
                or not isinstance(article["claims"], list)):
            raise ValueError(f"Invalid Stage 4.6/4.9 handoff: {aid}")
        clock = clocks[aid] = _clock(sv, decision)
        for i, item in enumerate(article["claims"]):
            origin = claim_lineage(article, i, item)
            cid = origin["claim_id"]
            manual = origin["extractor_version"] == MANUAL
            accepted_decisions = review.get("accepted_decision_ids")
            expected_decision = accepted_decisions.get(cid) if isinstance(accepted_decisions, dict) else review.get("decision_id")
            if cid in lineage or cid in review.get("review_required", []) or (
                manual and (cid not in accepted or origin["decision_id"] != expected_decision)
            ):
                raise ValueError(f"Duplicate or unapproved claim: {cid}")
            if manual and (type(item.get("evidence_span_start")) is not int or type(item.get("evidence_span_end")) is not int):
                raise ValueError(f"Manual claim missing explicit span offsets: {cid}")
            grounded, error = ground_claim_exact_span(item, sv["clean_text"], body_hash)
            if (error or not grounded or validate_claim_ontology_v2(item, rules)
                    or item.get("span_verified") is not True or item.get("strict_ontology_valid") is not True):
                raise ValueError(f"Unresolved span or ontology: {cid}")
            if manual and grounded != {**item, "body_text_sha256": body_hash}:
                raise ValueError(f"Manual evidence changed: {cid}")
            if not manual and sv["clean_text"].find(item["evidence_quote"], grounded["evidence_span_start"] + 1) >= 0:
                raise ValueError(f"Ambiguous span requires review: {cid}")
            status, neg, spec, rule = claim_assertion(item, origin["extractor_version"])
            lineage[cid] = {**origin, "body_variant_id": aid, "ordinal": i, "claim_sha256": sha256_json(item),
                            "assertion_source": rule, "assertion_rule": "explicit" if rule == "explicit" else RULE_VERSION_Q7}
            claims.append({**grounded, **origin, "body_variant_id": aid, "source_id": source,
                           "is_negative": neg, "is_speculative": spec, "assertion_status": status,
                           "valid_from_inferred": item.get("valid_from_inferred", False)})
            provenance.append({"claim_id": cid, "provenance_id": f"prov-{cid}", "retrieval_id": sv["retrieval_id"],
                               "source_version_id": sv["source_version_id"], "source_url": sv["source_url"],
                               "raw_blob_sha256": sv["raw_blob_sha256"]})
    if {k for k, v in lineage.items() if v["extractor_version"] == MANUAL} != accepted:
        raise ValueError("Manual acceptance set mismatch")
    run_dir.mkdir(parents=True, exist_ok=False)
    for aid, clock in clocks.items():
        if not clock["temporal_eligible"]:
            continue
        sv = sources[aid]
        proof = {"source_version_id": sv["source_version_id"], "original_url": sv["source_url"],
                 "body_sha256": sv["body_sha256"], "raw_blob_sha256": sv["raw_blob_sha256"],
                 "retrieval_id": sv["retrieval_id"], "basis": clock["evidence_time_basis"],
                 "observed_at": clock["evidence_observed_at"]}
        proof_id = sha256_json(proof)
        path = run_dir / "proofs" / f"{proof_id}.json"
        write_json_immutable(path, proof)
        proofs.append({**proof, "proof_id": proof_id, "proof_path": str(path), "proof_sha256": sha256_file(path)})
    run_stage410_temporal_normalization(
        run_dir, run_id=run_dir.name, claims=claims, claim_provenance=provenance,
        source_versions=sources.values(), observation_proofs=proofs, temporal_policy=POLICY,
    )
    check = verify_stage410_artifacts(run_dir, claims=claims, source_versions=sources.values())
    handoff = {
        "scope": "fixture", "stage": "4.10", "run_id": run_dir.name, "bundle_sha256": sha256_json(bundle),
        "ontology_sha256": sha256_file(ontology), "lineage": lineage, "time_audit": clocks, "verification": check,
    }
    write_json_immutable(run_dir / "handoff.json", {**handoff, "semantic_sha256": sha256_json(handoff)})
    return check


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run_stage410_fixture(json.loads(args.fixture.read_bytes()), args.out_dir)))
