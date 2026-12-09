"""Read-only historical comparison. Run from repo root with archive and fresh output directory."""
from __future__ import annotations

import io
import json
import sys
import tarfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from kg_pipeline.inventory import _recovery_row, build_raw_source_version_rows, derive_source_revision_edges

out = Path(sys.argv[2])
out.mkdir(exist_ok=True)
lock = Path(__file__).with_name("lock.json").read_bytes()
assert sha256(lock).hexdigest() == "94f156fc8c69f35db01f728afcceef85994dce9b99678013078d42ddbae5b7a4"
expected = {r["retrieval_id"]: r for r in json.loads(lock)}
archive = Path(sys.argv[1]).read_bytes()
assert sha256(archive).hexdigest() == "9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184"
logs = {}
with pa.CompressedInputStream(pa.BufferReader(archive), "zstd") as stream, tarfile.open(fileobj=stream, mode="r|") as tar:
    for member in tar:
        if member.name.endswith("/raw_acquisition_log.jsonl"):
            logs[member.name] = tar.extractfile(member).read().splitlines()
        if member.name.endswith("/stage4_4_final_canonical_v2/reclassification_decisions.parquet"):
            review = set(pq.read_table(io.BytesIO(tar.extractfile(member).read())).column("acquisition_event_id").to_pylist())
package = Path("data/evolving_kg_downstream_v3_1")
manifest = {r["path"]: r for r in json.loads((package/"release_manifest.json").read_bytes())["artifacts"]}


def table(name):
    key = f"tables/{name}.parquet"
    data = (package/key).read_bytes()
    assert sha256(data).hexdigest() == manifest[key]["sha256"]
    return pq.read_table(io.BytesIO(data)).to_pylist()


old = [r for r in table("retrievals") if r["strict_source_input_eligible"]]
new = []
comparison = []
for r in old:
    path, loc = r["evidence_path"], r["evidence_locator"]
    record = json.loads(logs[path][int(loc.split(":")[1])-1])
    n = _recovery_row(r["raw_blob_sha256"], record, path, loc, r["evidence_file_sha256"], review, False)
    ref = expected[n["retrieval_id"]]
    assert (path,loc,n["evidence_record_sha256"]) == (ref["evidence_path"],ref["evidence_locator"],ref["evidence_record_sha256"])
    assert n["strict_source_input_eligible"] == (ref["outcome"] == "SUCCESS")
    new.append(n)
    comparison.append(dict(**ref, new_strict=n["strict_source_input_eligible"], reason=n["provenance_status"]))
assert len(new) == len(expected) == len({r["retrieval_id"] for r in new})
inventory = table("raw_inventory")
registry = [{"source_id": s} for s in ("tuoitre_congnghe","vnexpress_sohoa")]
membership = table("document_memberships")
variants = {r["body_variant_id"] for r in table("body_variants")}
claims, facts = table("extracted_claims"), table("fact_versions")


def populations(rows):
    states, issues = build_raw_source_version_rows(rows, inventory, registry)
    edges, order = derive_source_revision_edges(rows, states)
    good = [r for r in rows if r["strict_source_input_eligible"]]
    blobs = {r["raw_blob_sha256"] for r in good}
    bodies = {m["body_variant_id"] for m in membership if m["raw_blob_sha256"] in blobs} & variants
    return dict(events={r["retrieval_id"] for r in good}, blobs=blobs, states={s["raw_source_id"] for s in states},
                edges={e["revision_edge_id"] for e in edges}, bodies=bodies,
                claims={c["claim_id"] for c in claims if c["source_id"] in bodies},
                facts={f["fact_version_id"] for f in facts if f["source_id"] in bodies},
                unresolved={i["issue_id"] for i in issues+order})


before, after = populations(old), populations(new)
lost = before["blobs"] - after["blobs"]
failed = {r["raw_blob_sha256"] for r in new if not r["strict_source_input_eligible"]}
linked = {m["body_variant_id"] for m in membership if m["raw_blob_sha256"] in failed} & variants
summary = dict(counts={k: [len(v), len(after[k]), len(v-after[k]), len(after[k]-v)] for k,v in before.items()},
               failure_blob_count=len(failed), mixed=len(failed-lost),
               failure_blobs_with_body=len({m["raw_blob_sha256"] for m in membership if m["raw_blob_sha256"] in failed and m["body_variant_id"] in variants}),
               linked_bodies=len(linked), linked_claims=sum(c["source_id"] in linked for c in claims),
               linked_facts=sum(f["source_id"] in linked for f in facts),outcomes=Counter(r["outcome"] for r in comparison))
for name, data in [("comparison",comparison),("impact",summary)]:
    with (out/f"{name}.json").open("x", encoding="utf8") as f:
        json.dump(data,f,sort_keys=True)
print(summary)
