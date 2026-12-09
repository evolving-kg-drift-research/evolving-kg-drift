"""Run from repository root: python audit.py lock|check OUTPUT_DIRECTORY."""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path.cwd().resolve()
PACKAGE = ROOT / "data/evolving_kg_downstream_v3_1"
OUT = Path(sys.argv[2])
OUT.mkdir(exist_ok=True, parents=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def write(name, data):
    with (OUT / name).open("xb") as f:
        f.write(data)


def semantic(obj):
    return digest(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def groups(rows, key):
    result = defaultdict(list)
    for row in rows:
        result[row[key]].append(row)
    return result


def locator(row):
    return row["source_id"], row["final_url"]


def select():
    inputs = {}
    def read(path):
        data = (PACKAGE / path).read_bytes()
        inputs[path] = dict(bytes=len(data), sha256=digest(data))
        return data
    release = json.loads(read("release_manifest.json"))
    artifacts = groups(release["artifacts"], "path")
    refs = json.loads(read("inputs/raw_blob_reference_manifest.json"))
    assert refs["release_id"] == release["release_id"] and not refs["embedded_in_release"]
    assert refs["root_relative_to_repository"] == "data/raw"
    tables = {}
    for name in ("raw_inventory", "raw_hash_audit", "retrievals"):
        path = f"tables/{name}.parquet"
        side = json.loads(read(path + ".manifest.json"))
        import io
        rows = pq.read_table(io.BytesIO(read(path))).to_pylist()
        assert side["table_name"] == name and side["row_count"] == len(rows), name
        assert side["physical_sha256_computed_at_real"] == inputs[path]["sha256"], path
        assert side["semantic_sha256"] == semantic(dict(table_name=name, contract_version=side["contract_version"], rows=rows)), path
        tables[name] = rows
    for path, expected in inputs.items():
        if path != "release_manifest.json":
            entry, = artifacts[path]
            assert all(entry[k] == v for k, v in expected.items()), path
    inv = groups(tables["raw_inventory"], "raw_blob_sha256")
    audits = groups(tables["raw_hash_audit"], "raw_candidate_id")
    by_path = groups(refs["entries"], "relative_path")
    retrievals = groups(tables["retrievals"], "raw_blob_sha256")
    strict = [r for r in tables["retrievals"] if r["strict_source_input_eligible"]]
    by_hash = groups(strict, "raw_blob_sha256")
    by_loc = defaultdict(list)
    for r in strict:
        by_loc[locator(r)].append(r)
    chosen = defaultdict(list)
    for source in sorted({r["source_id"] for r in strict}):
        chosen[min(r["raw_blob_sha256"] for r in strict if r["source_id"] == source)].append(source)
    missing = sorted(h for h, rows in inv.items() if all(not r["strict_input_eligible"] for r in rows) and not by_hash.get(h))
    if missing:
        chosen[missing[0]].append("without_strict")
    _, key = min((len(rows), key) for key, rows in by_loc.items() if len({r["retrieved_at_real"] for r in rows}) > 1)
    for h in sorted({r["raw_blob_sha256"] for r in by_loc[key]}):
        chosen[h].append("repeated_locator")
    shared = [(len(rows), h) for h, rows in by_hash.items() if len({locator(r) for r in rows}) > 1]
    if shared:
        chosen[min(shared)[1]].append("shared_hash")
    items = []
    for h, reasons in sorted(chosen.items()):
        for row in sorted(inv[h], key=lambda r: r["relative_path"]):
            items.append(dict(reasons=reasons, inventory=row, audit=audits[row["raw_candidate_id"]],
                              reference=by_path[row["relative_path"]], retrievals=sorted(retrievals[h], key=lambda r:r["retrieval_id"])))
    return dict(inputs=inputs, rule="Minimum hash per strict source and minimum no-strict hash. Repeated (source_id,final_url): distinct retrieval times; minimum (row count, locator), include every hash. Shared hash: minimum (strict row count, hash) across distinct locators. Include every matching inventory, audit, reference and retrieval row. No filesystem filter.",
                inventory_hashes=len(inv), no_strict_candidates=len(missing), repeat_locator=key, shared_hash_candidates=len(shared), items=items)


def check(item):
    row = item["inventory"]
    rel = row["relative_path"]
    path = (ROOT / rel).resolve()
    assert path.is_relative_to(ROOT / "data/raw")
    result = dict(path=rel, resolved_path=str(path), candidate=row["raw_candidate_id"], reasons=item["reasons"])
    try:
        data = path.read_bytes()
    except OSError as exc:
        result.update(byte_status="UNAVAILABLE", error=str(exc))
    else:
        h, size = digest(data), len(data)
        matches = {"inventory": (h, size) == (row["raw_blob_sha256"], row["bytes"]),
                   "hash_audit": len(item["audit"]) == 1 and all((h, size, rel) == (a["computed_sha256"], a["bytes"], a["relative_path"]) for a in item["audit"]),
                   "reference": len(item["reference"]) == 1 and all((h, size) == (a["sha256"], a["bytes"]) for a in item["reference"])}
        result.update(byte_status="MATCH" if all(matches.values()) else "MISMATCH", sha256=h, bytes=size, matches=matches)
    traced = []
    for r in item["retrievals"]:
        if not r["strict_source_input_eligible"]:
            continue
        time = datetime.fromisoformat(r["retrieved_at_real"])
        assert time.utcoffset() is not None
        traced.append(dict(retrieval_id=r["retrieval_id"], source_id=r["source_id"], final_url=r["final_url"],
                           utc=time.astimezone(timezone.utc).isoformat(), sha256=r["raw_blob_sha256"],
                           byte_hash_match=result.get("sha256") == r["raw_blob_sha256"] if "sha256" in result else None,
                           evidence_path=r["evidence_path"], evidence_locator=r["evidence_locator"],
                           acquisition_file_present=(ROOT / r["evidence_path"]).is_file()))
    result.update(strict_table_rows=traced, provenance_status=row["source_provenance_status"], unknown_reason=row["unknown_reason"])
    return result


if __name__ == "__main__":
    lock = dump(select())
    if sys.argv[1] == "lock":
        write("sample.json", lock)
        write("sample.sha256", (digest(lock) + "\n").encode())
    elif sys.argv[1] == "check":
        assert digest(lock) == (OUT / "sample.sha256").read_text().strip()
        assert lock == (OUT / "sample.json").read_bytes()
        write("results.json", dump([check(i) for i in json.loads(lock)["items"]]))
    else:
        raise ValueError("expected lock or check")

