"""Read-only byte pass over the v3.1 raw inventory minus the locked sample.

Run from repository root:  python audit_bytes.py lock|check OUTPUT_DIRECTORY
lock  : pins every remaining RAW_BLOB row (relative_path + expected sha256/bytes from inventory,
        hash audit and raw reference manifest) after verifying the inputs against release_manifest.
check : rebuilds the lock, requires byte equality with the stored lock, then reads each blob in lock
        order and stops at the first deviation (unreadable, size/hash mismatch, or source disagreement).
Outputs are created with mode "x" and never overwritten. Raw bytes are only read.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path.cwd().resolve()
PACKAGE = ROOT / "data/evolving_kg_downstream_v3_1"
BLOB_SCOPE = ROOT / "data/raw/stage_4_4/blobs"
SAMPLE = ROOT / "docs/audit/s44_v31_sample_20261127/sample.json"
SAMPLE_SHA256 = "d9b82dd8c707552ad5348bbea629ed0e07c447f547cda75e7616275db9093cd8"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dump(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def semantic(obj) -> str:
    return digest(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def build_lock() -> dict:
    inputs: dict[str, dict] = {}

    def read(path: str) -> bytes:
        data = (PACKAGE / path).read_bytes()
        inputs[path] = {"bytes": len(data), "sha256": digest(data)}
        return data

    release = json.loads(read("release_manifest.json"))
    artifacts = defaultdict(list)
    for entry in release["artifacts"]:
        artifacts[entry["path"]].append(entry)
    refs = json.loads(read("inputs/raw_blob_reference_manifest.json"))
    assert refs["release_id"] == release["release_id"] and not refs["embedded_in_release"]
    assert refs["root_relative_to_repository"] == "data/raw"
    tables = {}
    for name in ("raw_inventory", "raw_hash_audit"):
        path = f"tables/{name}.parquet"
        side = json.loads(read(path + ".manifest.json"))
        rows = pq.read_table(io.BytesIO(read(path))).to_pylist()
        assert side["table_name"] == name and side["row_count"] == len(rows), name
        assert side["physical_sha256_computed_at_real"] == inputs[path]["sha256"], path
        assert side["semantic_sha256"] == semantic(
            {"table_name": name, "contract_version": side["contract_version"], "rows": rows}
        ), path
        tables[name] = rows
    for path, expected in inputs.items():
        if path != "release_manifest.json":
            (entry,) = artifacts[path]
            assert all(entry[k] == v for k, v in expected.items()), path

    sample_bytes = SAMPLE.read_bytes()
    assert digest(sample_bytes) == SAMPLE_SHA256, "locked sample changed"
    excluded = sorted({item["inventory"]["relative_path"] for item in json.loads(sample_bytes)["items"]})

    audits = defaultdict(list)
    for row in tables["raw_hash_audit"]:
        audits[row["raw_candidate_id"]].append(row)
    references = defaultdict(list)
    for entry in refs["entries"]:
        references[entry["relative_path"]].append(entry)
    seen_paths: set[str] = set()
    items = []
    for row in sorted(tables["raw_inventory"], key=lambda r: r["relative_path"]):
        assert row["raw_kind"] == "RAW_BLOB", row["relative_path"]
        rel = row["relative_path"]
        assert rel not in seen_paths, f"duplicate inventory path {rel}"
        seen_paths.add(rel)
        if rel in excluded:
            continue
        items.append({
            "relative_path": rel,
            "raw_candidate_id": row["raw_candidate_id"],
            "inventory": {"sha256": row["raw_blob_sha256"], "bytes": row["bytes"], "read_status": row["read_status"]},
            "hash_audit": [{"sha256": a["computed_sha256"], "bytes": a["bytes"], "relative_path": a["relative_path"]}
                           for a in audits[row["raw_candidate_id"]]],
            "reference": [{"sha256": r["sha256"], "bytes": r["bytes"]} for r in references[rel]],
        })
    assert set(excluded) <= seen_paths, "sample path missing from inventory"
    return {
        "inputs": inputs,
        "sample_sha256": SAMPLE_SHA256,
        "excluded_sample_paths": excluded,
        "rule": "Every raw_inventory row (all RAW_BLOB) except the 4 paths of the locked sample, ordered by "
                "relative_path. Expected values copied verbatim from raw_inventory, raw_hash_audit (by "
                "raw_candidate_id) and raw_blob_reference_manifest (by relative_path). No filesystem filter.",
        "inventory_rows": len(tables["raw_inventory"]),
        "reference_entries": len(refs["entries"]),
        "locked_items": len(items),
        "items": items,
    }


def check_item(item: dict) -> dict:
    rel = item["relative_path"]
    expected = (item["inventory"]["sha256"], item["inventory"]["bytes"])
    sources_agree = (
        len(item["hash_audit"]) == 1 and len(item["reference"]) == 1
        and (item["hash_audit"][0]["sha256"], item["hash_audit"][0]["bytes"]) == expected
        and item["hash_audit"][0]["relative_path"] == rel
        and (item["reference"][0]["sha256"], item["reference"][0]["bytes"]) == expected
    )
    result = {"relative_path": rel}
    if not sources_agree:
        return {**result, "status": "SOURCE_DISAGREEMENT"}
    path = (ROOT / rel).resolve()
    if not path.is_relative_to(BLOB_SCOPE):
        return {**result, "status": "PATH_ESCAPES_SCOPE"}
    try:
        data = path.read_bytes()
    except OSError as exc:
        return {**result, "status": "UNAVAILABLE", "error": f"{type(exc).__name__}: {exc}"}
    actual = (digest(data), len(data))
    if actual != expected:
        return {**result, "status": "MISMATCH", "sha256": actual[0], "bytes": actual[1]}
    return {**result, "status": "MATCH"}


def write_new(path: Path, data: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(data)


def main() -> None:
    mode, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    lock = dump(build_lock())
    if mode == "lock":
        write_new(out / "lock.json", lock)
        write_new(out / "lock.sha256", (digest(lock) + "\n").encode())
        print(f"locked {json.loads(lock)['locked_items']} items, sha256 {digest(lock)}")
        return
    if mode != "check":
        raise ValueError("expected lock or check")
    assert digest(lock) == (out / "lock.sha256").read_text().strip(), "inputs changed since lock"
    assert lock == (out / "lock.json").read_bytes(), "stored lock differs"
    items = json.loads(lock)["items"]
    checked, bytes_read, first_deviation = [], 0, None
    for item in items:
        outcome = check_item(item)
        checked.append(outcome)
        if outcome["status"] != "MATCH":
            first_deviation = outcome
            break
        bytes_read += item["inventory"]["bytes"]
    report = {
        "lock_sha256": digest(lock),
        "locked_items": len(items),
        "checked_items": len(checked),
        "matched_items": sum(o["status"] == "MATCH" for o in checked),
        "matched_bytes": bytes_read,
        "stopped_at_first_deviation": first_deviation is not None,
        "first_deviation": first_deviation,
        "results": checked,
    }
    write_new(out / "results.json", dump(report))
    print(f"{report['matched_items']}/{len(items)} matched; first deviation: {first_deviation}")


if __name__ == "__main__":
    main()
