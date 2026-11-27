"""From repo root: verify.py lock OUT, then verify.py check OUT ARCHIVE."""
from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import tarfile
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ARCHIVE = "9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184"
TABLE = "23d67689080d7c10dfd4db32d409698459c048baa1ed6d281fc74b8cab29e5da"
HASH_FIELDS = {"payload_sha256", "raw_payload_sha256", "content_hash_sha256", "blob_sha256", "sha256"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def check_row(row, log):
    if log is None:
        return ["missing_log"]
    file_hash, lines = log
    errors = [] if file_hash == row["evidence_file_sha256"] else ["file_hash"]
    match = re.fullmatch(r"line:([1-9][0-9]*)", row["evidence_locator"] or "")
    if not match or int(match[1]) > len(lines):
        return errors + ["locator"]
    try:
        record = json.loads(lines[int(match[1]) - 1])
    except (ValueError, UnicodeError):
        return errors + ["invalid_record"]
    if not isinstance(record, dict):
        return errors + ["invalid_record"]
    if sha(encode(record)) != row["evidence_record_sha256"]:
        errors.append("record_hash")
    hashes = {v.lower() for k, v in record.items() if k.lower() in HASH_FIELDS and isinstance(v, str)}
    if row["raw_blob_sha256"] not in hashes:
        errors.append("blob_hash")
    for field, names in {
        "source_id": ["source_id"], "final_url": ["final_url"],
        "retrieved_at_real": ["retrieved_at_real"],
        "requested_url": ["requested_url", "url", "archive_uri"],
        "archive_datetime": ["archive_datetime", "archive_or_revision_datetime"],
    }.items():
        value = next((record[n].strip() for n in names if isinstance(record.get(n), str) and record[n].strip()), None)
        if value != row[field]:
            errors.append(field)
    return errors


def main():
    mode, output = sys.argv[1:3]
    out = Path(output)
    out.mkdir(exist_ok=True)
    payload = Path("data/evolving_kg_downstream_v3_1/tables/retrievals.parquet").read_bytes()
    if sha(payload) != TABLE:
        raise ValueError("retrievals.parquet checksum")
    rows = sorted((r for r in pq.read_table(io.BytesIO(payload)).to_pylist() if r["strict_source_input_eligible"] is True),
                  key=lambda r: r["retrieval_id"])
    if len(rows) != len({r["retrieval_id"] for r in rows}):
        raise ValueError("duplicate retrieval_id")
    lock = encode(dict(table_sha256=TABLE, archive_sha256=ARCHIVE, rows=rows))
    path = out / "lock.json"
    if mode == "lock":
        with path.open("xb") as f:
            f.write(lock)
        print(len(rows), sha(lock))
        return
    if mode != "check" or path.read_bytes() != lock:
        raise ValueError("lock mismatch")
    archive = Path(sys.argv[3]).read_bytes()
    if sha(archive) != ARCHIVE:
        raise ValueError("archive checksum")
    wanted = {r["evidence_path"] for r in rows}
    logs = {}
    duplicates = set()
    with pa.CompressedInputStream(pa.BufferReader(archive), "zstd") as stream, tarfile.open(fileobj=stream, mode="r|") as tar:
        for member in tar:
            if member.name in wanted and member.isfile():
                if member.name in logs:
                    duplicates.add(member.name)
                data = tar.extractfile(member).read()
                logs[member.name] = sha(data), data.splitlines()
    results = []
    for r in rows:
        name = r["evidence_path"]
        errors = ["duplicate_member"] if name in duplicates else check_row(r, logs.get(name))
        results.append(dict(retrieval_id=r["retrieval_id"], path=name, locator=r["evidence_locator"], errors=errors))
    with (out / "results.json").open("xb") as f:
        f.write(encode(dict(lock_sha256=sha(lock), results=results)))
    print("rows, matched, logs found/expected, failures:", len(rows), sum(not r["errors"] for r in results),
          len(logs), len(wanted), Counter(e for r in results for e in r["errors"]))


if __name__ == "__main__":
    main()
