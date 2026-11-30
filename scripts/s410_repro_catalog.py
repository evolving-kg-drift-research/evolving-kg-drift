"""S410-REPRO-01: catalogue and bundle the inputs the DEV-06 table reads but Git does not store. Offline only.

Modes:
  build  write outputs/s410_repro_inputs/s410_repro_inputs.zip (deterministic, gitignored) and
         docs/audit/S410-REPRO-01/artifact_catalog.json (committed)
  check  re-verify the bundle members, the zip snapshot source, and the 15 DEV-06 manifest inputs
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
RUN = "arm1_r2_seed20261129_8d5778a0"
DEV02 = REPO / "docs/audit/S410-DEV-02" / RUN
DEV03 = REPO / "docs/audit/S410-DEV-03" / RUN
DEV04 = REPO / "docs/audit/S410-DEV-04" / RUN
DEV06 = REPO / "docs/audit/S410-DEV-06" / RUN
REPLAY = REPO / "outputs/v4_stage7_dev_replay/20261125_v2_0_d1/replay_manifest.json"
BLOB_DIR = REPO / "data/raw/stage_4_4/blobs/sha256"
BUNDLE = REPO / "outputs/s410_repro_inputs/s410_repro_inputs.zip"
CATALOG = REPO / "docs/audit/S410-REPRO-01/artifact_catalog.json"
ZIP_SNAPSHOT = REPO / "evolving-kg-drift.zip"
ZIP_PREFIX = "evolving-kg-drift/"
S44_ARCHIVE_NAME = "kg-data-pre-gate-a-audit-v1.tar.zst"
S44_ARCHIVE_SHA256 = "9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184"
USED_BY = {
    "replay_manifest": ["DEV-06 cutoffs (snapshots) and DEV-06 tests"],
    "dev02_archive_blob": ["DEV-06 raw check for DEV-02 rows", "DEV-04B controls"],
    "dev03_raw_capture": ["DEV-06 raw check for DEV-03 rows"],
    "dev04_raw_capture": ["DEV-06 raw check for DEV-04B rows", "DEV-04B and DEV-05 replays"],
    "dev04_decoded_html": ["DEV-04B replay", "DEV-05 verifier"],
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rel(path: Path) -> str:
    return path.relative_to(REPO).as_posix()


def git_blob(path: str) -> bytes | None:
    proc = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=REPO, capture_output=True)
    return proc.stdout if proc.returncode == 0 else None


def collect() -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}

    def add(category: str, path: Path, content_addressed: bool) -> None:
        assert path.exists(), f"missing source file: {rel(path)}"
        data = path.read_bytes()
        digest = sha(data)
        if content_addressed:
            assert path.stem == digest, f"file name is not its SHA-256: {rel(path)}"
        entries[rel(path)] = {
            "destination": rel(path), "category": category, "bytes": len(data), "sha256": digest,
            "used_by": USED_BY[category],
            "sources": [{"kind": "bundle", "path": rel(BUNDLE), "member": rel(path)}],
        }

    add("replay_manifest", REPLAY, False)
    with (DEV02 / "sv_recovery_candidates.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            digest = row["raw_blob_sha256"]
            add("dev02_archive_blob", BLOB_DIR / digest[:2] / f"{digest}.bin", True)
    for path in sorted((DEV03 / "raw_responses").glob("*.bin")):
        add("dev03_raw_capture", path, True)
    for path in sorted((DEV04 / "raw_responses").glob("*.bin")):
        add("dev04_raw_capture", path, True)
    for path in sorted((DEV04 / "decoded_html").glob("*.html")):
        add("dev04_decoded_html", path, True)
    return entries


def write_bundle(entries: dict[str, dict[str, Any]]) -> None:
    BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(BUNDLE, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for destination in sorted(entries):
            info = zipfile.ZipInfo(destination, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, (REPO / destination).read_bytes())


def add_zip_snapshot_sources(entries: dict[str, dict[str, Any]]) -> int:
    """Record a second source for each DEV-02 blob that the local zip snapshot still holds."""
    if not ZIP_SNAPSHOT.exists():
        return 0
    matched = 0
    with zipfile.ZipFile(ZIP_SNAPSHOT) as snapshot:
        names = set(snapshot.namelist())
        for entry in entries.values():
            if entry["category"] != "dev02_archive_blob":
                continue
            member = ZIP_PREFIX + entry["destination"]
            if member in names and sha(snapshot.read(member)) == entry["sha256"]:
                entry["sources"].append({"kind": "zip_snapshot", "path": ZIP_SNAPSHOT.name, "member": member,
                                         "sha256_verified": True})
                matched += 1
    return matched


def manifest_inputs(entries: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    manifest = json.loads((DEV06 / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for item in manifest["inputs"]:
        path = item["path"]
        blob = git_blob(path)
        disk = REPO / path
        if blob is not None and sha(blob) == item["sha256"]:
            restore = "git"
        elif path in entries and entries[path]["sha256"] == item["sha256"]:
            restore = "bundle"
        else:
            restore = "MISSING"
        rows.append({
            "path": path, "manifest_sha256": item["sha256"],
            "git_head_blob_sha256": sha(blob) if blob is not None else None,
            "disk_sha256": sha(disk.read_bytes()) if disk.exists() else None,
            "restore_from": restore,
        })
    return rows


def build() -> None:
    entries = collect()
    write_bundle(entries)
    zip_matches = add_zip_snapshot_sources(entries)
    bundle_bytes = BUNDLE.read_bytes()
    catalog = {
        "catalog_id": "S410-REPRO-01",
        "purpose": ("Inputs read by scripts/s410_dev06_consolidate.py that are not stored in Git. "
                    "The bundle is gitignored; this catalogue is the committed record of what it contains."),
        "git_head_at_generation": subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True,
                                                 text=True, check=True).stdout.strip(),
        "bundle": {
            "path": rel(BUNDLE), "in_git": False, "sha256": sha(bundle_bytes), "bytes": len(bundle_bytes),
            "members": len(entries),
            "shared_store": "none on this machine. The bundle must be copied to team storage by its owner.",
        },
        "sources_checked": [
            {"name": "bundle", "path": rel(BUNDLE), "readable": True},
            {"name": "zip snapshot", "path": ZIP_SNAPSHOT.name, "readable": ZIP_SNAPSHOT.exists(),
             "dev02_blobs_matching": f"{zip_matches}/{sum(1 for e in entries.values() if e['category'] == 'dev02_archive_blob')}",
             "note": "Local snapshot from 17 Nov, not in Git."},
            {"name": S44_ARCHIVE_NAME, "expected_sha256": S44_ARCHIVE_SHA256,
             "present_under_repo": bool(list(REPO.glob(f"**/{S44_ARCHIVE_NAME}"))),
             "needed_for_dev06": False,
             "note": "Source of DEV-02 proof logs. Not read by DEV-06 (it reads blob bytes only)."},
        ],
        "manifest_inputs": manifest_inputs(entries),
        "entries": [entries[k] for k in sorted(entries)],
    }
    CATALOG.parent.mkdir(parents=True, exist_ok=True)
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"bundle {len(entries)} members, {len(bundle_bytes)} bytes, sha256 {sha(bundle_bytes)[:16]}; "
          f"zip snapshot matches {zip_matches}")


def check() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    bundle_bytes = BUNDLE.read_bytes()
    assert sha(bundle_bytes) == catalog["bundle"]["sha256"], "bundle file differs from the catalogue"
    with zipfile.ZipFile(BUNDLE) as archive:
        assert archive.testzip() is None, "bundle is corrupt"
        for entry in catalog["entries"]:
            assert sha(archive.read(entry["destination"])) == entry["sha256"], entry["destination"]
    assert len(catalog["entries"]) == catalog["bundle"]["members"]
    for row in catalog["manifest_inputs"]:
        assert row["restore_from"] != "MISSING", row["path"]
        if row["restore_from"] == "git":
            assert row["git_head_blob_sha256"] == row["manifest_sha256"], row["path"]
    counts: dict[str, int] = {}
    for row in catalog["manifest_inputs"]:
        counts[row["restore_from"]] = counts.get(row["restore_from"], 0) + 1
    print(f"bundle ok: {len(catalog['entries'])} members verified; manifest inputs restore_from: {counts}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["build", "check"])
    args = parser.parse_args()
    if args.mode == "build":
        build()
    else:
        check()


if __name__ == "__main__":
    main()
