"""Independent read-only audit; writes only a new audit result, never pipeline artifacts."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

import pyarrow.parquet as pq
import yaml

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OLD = ROOT / "outputs/m1_a005_scope_01/workspace"
NEW = ROOT / "outputs/m1_s44_parser_v3_preexec_01/workspace"
OLD_RUN = OLD / "runs/m1_s45_exec_01"
NEW_RUN = NEW / "runs/m1_s45_parser_v3_01"
PARENT = NEW / "runs/m1_s44_parser_v3_02"
AUDIT = ROOT / "docs/audit/M1-S45-PARSER-V3-REPLAY-01"
hashes: dict[str, str] = {}


def digest(path: Path) -> str:
    key = str(path)
    if key not in hashes:
        hashes[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes[key]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def table(run: Path, name: str):
    path = run / "tables" / (name + ".parquet")
    digest(path)
    return pq.read_table(path).to_pylist()


def canon(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def compare(left, right):
    a, b = Counter(map(canon, left)), Counter(map(canon, right))
    return {"equal": a == b, "old_count": sum(a.values()), "new_count": sum(b.values()),
            "missing": sum((a - b).values()), "extra": sum((b - a).values())}


def main():
    mapping_path = ROOT / "docs/audit/M1-S44-PARSER-V3-EXEC-01/old_to_new_id_mapping.jsonl"
    mapping = rows(mapping_path)
    digest(mapping_path)
    mm = {r["old_membership_id"]: r["new_membership_id"] for r in mapping}
    bm = {r["old_body_variant_id"]: r["new_body_variant_id"] for r in mapping}
    assert len(mm) == len(mapping) == len(set(mm.values())) == 5147
    assert len(bm) == len(set(bm.values())) == 4957
    assert all(bm[r["old_body_variant_id"]] == r["new_body_variant_id"] for r in mapping)
    old_clusters = table(OLD_RUN, "document_clusters")
    new_clusters = table(NEW_RUN, "document_clusters")
    def clusters(data, old):
        result = []
        for r in data:
            members = sorted(mm[x] if old else x for x in json.loads(r["member_ids_json"]))
            result.append({"members": members, "body": bm[r["body_variant_id"]] if old else r["body_variant_id"],
                           **{k: r[k] for k in ["schema_version", "cluster_type", "member_count", "dedup_method",
                                               "dedup_score", "algorithm_version", "policy_status", "canonical_selection_rule"]}})
        return result
    cluster_result = compare(clusters(old_clusters, True), clusters(new_clusters, False))
    canonical_valid = all(r["canonical_document_id"] == min(json.loads(r["member_ids_json"])) for r in new_clusters)
    def pairs(data, old):
        result = []
        for r in data:
            pair = sorted(bm[r[k]] if old else r[k] for k in ["left_body_variant_id", "right_body_variant_id"])
            result.append({"pair": pair, **{k: v for k, v in r.items()
                if k not in {"candidate_id", "left_body_variant_id", "right_body_variant_id"}}})
        return result
    near_result = compare(pairs(table(OLD_RUN, "near_duplicate_candidates"), True),
                          pairs(table(NEW_RUN, "near_duplicate_candidates"), False))
    old_edges, new_edges = table(OLD_RUN, "lineage_edges"), table(NEW_RUN, "lineage_edges")
    lineage = compare(old_edges, new_edges)
    lineage["includes_basis_ref_and_lineage_edge_id"] = True
    lineage["parquet_bytes_equal"] = digest(OLD_RUN / "tables/lineage_edges.parquet") == digest(NEW_RUN / "tables/lineage_edges.parquet")
    stage_manifest_path = NEW_RUN / "reports/stage_4_5_manifest.yaml"
    manifest = yaml.safe_load(stage_manifest_path.read_text())
    digest(stage_manifest_path)
    ref_checks = []
    for ref in manifest["input_artifacts"] + manifest["output_artifacts"]:
        path = NEW / "runs" / ref["producer_run_id"] / ref["path"]
        ref_checks.append({"path": str(path.relative_to(NEW)), "hash_ok": digest(path) == ref["physical_sha256"],
                           "rows_ok": pq.read_metadata(path).num_rows == ref["row_count"]})
    bodies = {r["body_variant_id"]: r for r in table(PARENT, "body_variants")}
    members = {r["membership_id"]: r for r in table(PARENT, "document_memberships")}
    sources = {r["source_version_id"]: r for r in table(PARENT, "source_versions")}
    evidence_path = AUDIT / "copy_origin_evidence.json"
    evidence = read_json(evidence_path)["evidence_items"]
    digest(evidence_path)
    evidence_errors = []
    hits_checked = 0
    body_cache = {}
    for key, item in evidence.items():
        bv = bodies[item["body_variant_id"]]
        body_path = PARENT / bv["body_blob_relative_path"]
        body = body_cache.setdefault(item["body_variant_id"], body_path.read_text(encoding="utf-8"))
        if digest(body_path) != bv["body_text_sha256"]:
            evidence_errors.append([key, "body_hash"])
        for mid in item.get("membership_ids", []):
            if mid not in members or members[mid]["body_variant_id"] != item["body_variant_id"]:
                evidence_errors.append([key, "membership"])
        for sv in item.get("source_version_ids", []):
            if sv not in sources:
                evidence_errors.append([key, "source_version"])
        ar = item["artifact_ref"]
        if digest(NEW / ar["path"]) != ar["sha256"]:
            evidence_errors.append([key, "artifact_hash"])
        for h in item["hits"]:
            hits_checked += 1
            s, e = h["body_char_span"]
            if body[s:e] != h["matched_text"] or h["body_text_sha256"] != bv["body_text_sha256"]:
                evidence_errors.append([key, "body_span"])
            raw_path = NEW / h["raw_html_rel_path"]
            if digest(raw_path) != h["raw_blob_sha256"]:
                evidence_errors.append([key, "raw_hash"])
            raw = raw_path.read_bytes().decode("utf-8", errors="ignore")
            s, e = h["raw_html_char_span"]
            if raw[s:e] != h["raw_html_snippet"]:
                evidence_errors.append([key, "raw_span"])
    basis_errors = [r["lineage_edge_id"] for r in new_edges if r["evidence_status"] == "ATTESTED"
                    and (r["basis_ref"] not in evidence or
                         r["from_source_version_id"] not in evidence[r["basis_ref"]]["source_version_ids"])]
    queue_results = {}
    all_queue_ids = []
    for group in ["eligible", "out_of_window", "blocked"]:
        path = AUDIT / ("review_queue_v3_" + group + ".jsonl")
        queue = rows(path)
        digest(path)
        missing, canonical_missing, mismatches, membership_errors = [], [], [], []
        for q in queue:
            bid = q["body_variant_id"]
            all_queue_ids.append(bid)
            if not (NEW / q["body_file"]).is_file():
                missing.append(bid)
            bv = bodies[bid]
            canonical_path = PARENT / bv["body_blob_relative_path"]
            if not canonical_path.is_file():
                canonical_missing.append(bid)
            elif digest(canonical_path) != q["body_text_sha256"]:
                mismatches.append(bid)
            for m in q["memberships"]:
                if m["membership_id"] not in members or members[m["membership_id"]]["body_variant_id"] != bid:
                    membership_errors.append(m["membership_id"])
        queue_results[group] = {"rows": len(queue), "body_file_missing_in_new_workspace": len(missing),
                                "canonical_body_missing": len(canonical_missing), "body_hash_mismatches": len(mismatches),
                                "membership_errors": len(membership_errors),
                                "example_queue_path": queue[0]["body_file"] if queue else None}
    calibration_path = ROOT / "docs/audit/M1-S46-CALIBRATION-PREP-04/calibration_batch_60_v2.jsonl"
    cal_map_path = AUDIT / "calibration_batch_60_v2_to_v3_mapping.jsonl"
    calibration = rows(calibration_path)
    calmap = rows(cal_map_path)
    digest(calibration_path)
    digest(cal_map_path)
    cal_by_old = {r["body_variant_id"]: r for r in calibration}
    cal_errors = []
    for r in calmap:
        if r["old_body_variant_id"] not in cal_by_old or bm[r["old_body_variant_id"]] != r["new_body_variant_id"]:
            cal_errors.append("identity")
        elif cal_by_old[r["old_body_variant_id"]]["body_text_sha256"] != bodies[r["new_body_variant_id"]]["body_text_sha256"]:
            cal_errors.append("hash")
    result = {"scope": "independent_artifact_audit_no_production_execution", "research_network_requests": 0,
              "clusters": cluster_result, "canonical_selection_valid": canonical_valid, "near_duplicates": near_result,
              "lineage_all_13_fields": lineage, "stage_manifest_refs": ref_checks,
              "copy_origin_evidence": {"items": len(evidence), "hits": hits_checked, "errors": evidence_errors,
                                       "attested_basis_errors": basis_errors},
              "queues": queue_results, "queue_partition_exact": len(all_queue_ids) == len(set(all_queue_ids)) == len(bodies)
                  and set(all_queue_ids) == set(bodies),
              "calibration": {"rows": len(calmap), "unique_old": len({r["old_body_variant_id"] for r in calmap}),
                              "unique_new": len({r["new_body_variant_id"] for r in calmap}), "errors": cal_errors},
              "artifact_hashes": {str(Path(k).relative_to(ROOT)): v for k, v in sorted(hashes.items())}}
    output = HERE / "verification.json"
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "artifact_hashes"}, ensure_ascii=True))


if __name__ == "__main__":
    main()
