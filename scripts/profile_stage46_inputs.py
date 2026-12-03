"""Offline scope diagnostics, never a Stage 4.6 filter execution."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import hashlib
import gzip
import json
from pathlib import Path
import sys

import pyarrow.parquet as pq
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kg_pipeline.stage_4_6 import publication_evidence  # noqa: E402
from kg_pipeline.tuoitre_parser_v2 import matches_domain_keywords  # noqa: E402


def profile(workspace: Path, output: Path) -> dict:
    parent = workspace / "runs/m1_gate_a_run_01"
    def rows(name):
        return pq.read_table(parent / "tables" / (name + ".parquet")).to_pylist()
    members = {r["membership_id"]: r for r in rows("document_memberships")}
    bodies = {r["body_variant_id"]: r for r in rows("body_variants")}
    retrievals = rows("retrievals")
    by_retrieval = {r["retrieval_id"]: r for r in retrievals}
    raw = {r["content_hash_sha256"]: r for r in rows("raw_source_versions")}
    bundle_path = workspace / "inputs_s46/document_bundle.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    keywords = yaml.safe_load((workspace / "config/filter_policy_v1.yaml").read_text())["domain_keywords"]
    statuses, source_counts, months, flags = Counter(), Counter(), Counter(), Counter()
    keyword_bodies, seen_bodies, urls, seen_members = set(), set(), set(), set()
    source_urls = {}
    per_member = []
    for item in bundle["documents"]:
        mid = item["membership_id"]
        assert mid in members and mid not in seen_members
        seen_members.add(mid)
        m = members[mid]
        b = bodies[m["body_variant_id"]]
        raw_bytes = base64.b64decode(item["raw_base64"], validate=True)
        if item.get("transport_encoding") == "gzip":
            raw_bytes = gzip.decompress(raw_bytes)
        assert hashlib.sha256(raw_bytes).hexdigest() == m["raw_blob_sha256"]
        assert hashlib.sha256(item["body_text"].encode()).hexdigest() == b["body_text_sha256"]
        hits = [by_retrieval[rid] for rid in json.loads(m["retrieval_ids_json"])]
        sources = sorted({r["source_id"] for r in hits})
        known_urls = sorted({u for h in hits for u in (h["requested_url"], h["final_url"], raw[m["raw_blob_sha256"]]["url"]) if u})
        proof = publication_evidence(raw_bytes, known_urls)
        statuses[proof["status"]] += 1
        for source in sources:
            source_counts[source] += 1
            source_urls.setdefault(source, set()).update(known_urls)
        urls.update(known_urls)
        if proof["day"]:
            months[proof["day"][:7]] += 1
        bvid = m["body_variant_id"]
        if bvid not in seen_bodies:
            seen_bodies.add(bvid)
            flags.update(json.loads(b["quality_flags_json"] or "[]"))
            if matches_domain_keywords(item["body_text"], keywords):
                keyword_bodies.add(bvid)
        per_member.append({"membership_id": mid, "body_variant_id": bvid, "sources": sources,
                           "publication_status": proof["status"], "publication_day": proof["day"],
                           "publication_evidence": proof})
    assert len(seen_members) == len(members) == sum(statuses.values())
    result = {
        "scope": "offline_input_diagnostics_not_filter_decisions",
        "memberships": len(members), "body_variants": len(bodies),
        "source_memberships": dict(source_counts),
        "unique_url_strings": len(urls), "source_unique_url_strings": {k: len(v) for k, v in source_urls.items()},
        "publication_evidence_status": dict(statuses), "publication_month_memberships": dict(sorted(months.items())),
        "body_quality_flag_counts": dict(flags), "keyword_hit_body_variants": len(keyword_bodies),
        "keyword_miss_body_variants": len(seen_bodies - keyword_bodies),
        "keyword_miss_is_exclusion": False,
        "retrievals": len(retrievals),
        "retrievals_with_archive_datetime": sum(bool(r["archive_datetime"]) for r in retrievals),
        "archive_metadata_is_claim_time_certification": False,
        "content_reviews_completed_in_package": 0,
        "relation_coverage": "NOT_MEASURED", "multi_hop_feasibility": "NOT_MEASURED",
        "independent_origin_coverage": "NOT_CERTIFIED",
        "document_bundle_sha256": hashlib.sha256(bundle_path.read_bytes()).hexdigest(),
        "network_requests": 0, "stage_4_6_executed": False,
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, payload in (("data_profile.json", result), ("publication_diagnostics.json", per_member)):
        with (output / name).open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(profile(args.workspace.resolve(), args.output.resolve()), ensure_ascii=False))
