"""Verify only the locked sample's strict receipts. Run from repository root."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

archive, output = map(Path, sys.argv[1:])
sample = Path("docs/audit/s44_v31_sample_20261127/sample.json")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


archive_hash = digest(archive.read_bytes())
sample_hash = digest(sample.read_bytes())
if archive_hash != "9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184":
    raise ValueError("Archive checksum mismatch")
if sample_hash != "d9b82dd8c707552ad5348bbea629ed0e07c447f547cda75e7616275db9093cd8":
    raise ValueError("Sample checksum mismatch")
rows = [r for item in json.loads(sample.read_bytes())["items"]
        for r in item["retrievals"] if r["strict_source_input_eligible"]]
logs = {}
checks = []
for r in rows:
    path = r["evidence_path"]
    if path not in logs:
        logs[path] = subprocess.check_output(["tar", "-xOf", str(archive), path])
    payload = logs[path]
    locator = r["evidence_locator"]
    prefix, number = locator.split(":")
    if prefix != "line" or int(number) < 1:
        raise ValueError(locator)
    record = json.loads(payload.splitlines()[int(number) - 1])
    record_hash = digest(json.dumps(record, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")).encode())
    fields = {k: record.get(k) == r[k] for k in
              ("source_id", "requested_url", "final_url", "retrieved_at_real")}
    archive_field = "archive_datetime" if record.get("archive_datetime") else "archive_or_revision_datetime"
    fields["archive_datetime"] = record.get(archive_field) == r["archive_datetime"]
    fields["blob_sha256"] = record.get("content_hash_sha256") == r["raw_blob_sha256"]
    fields["record_sha256"] = record_hash == r["evidence_record_sha256"]
    fields["file_sha256"] = digest(payload) == r["evidence_file_sha256"]
    checks.append(dict(retrieval_id=r["retrieval_id"], path=path, locator=locator,
                       archive_field=archive_field if record.get(archive_field) else None,
                       file_sha256=digest(payload), record_sha256=record_hash, checks=fields))
passed = sum(all(entry["checks"].values()) for entry in checks)
report = dict(sample_sha256=sample_hash, archive_sha256=archive_hash, logs=len(logs),
              passed=passed, checked=len(checks), receipts=checks)
with output.open("x", encoding="utf-8") as stream:
    json.dump(report, stream, indent=2)
    stream.write("\n")
print(f"{passed}/{len(checks)} receipts matched across {len(logs)} logs")
if passed != 10 or len(logs) != 6 or len(checks) != 10:
    raise SystemExit(1)

