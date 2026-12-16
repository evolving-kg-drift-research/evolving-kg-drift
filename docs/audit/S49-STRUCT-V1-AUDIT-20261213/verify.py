"""Independent read-only verifier for standalone S49-STRUCT-v1 audit pack."""

from __future__ import annotations

import csv
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import sha256_file, sha256_json, sha256_text  # noqa: E402

OUT = ROOT / "outputs/m1_s49_struct_v1_audit_20261213"
PRIOR_SAMPLE = ROOT / "outputs/m1_s49_b51a_review_20261213/sample.csv"


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def verify(pack_dir: Path = OUT) -> dict[str, object]:
    manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["packet_id"] == "S49-STRUCT-v1-audit-225", "Packet ID")
    require(manifest["scientific_certification"] is False, "Scope")
    for name, expected in manifest["artifacts"]["hashes"].items():
        require(sha256_file(pack_dir / name) == expected, f"Artifact hash mismatch: {name}")

    with (pack_dir / "remaining_1043.csv").open(encoding="utf-8") as f:
        rem = list(csv.DictReader(f))
    with (pack_dir / "structural_641_full.csv").open(encoding="utf-8") as f:
        struct = list(csv.DictReader(f))
    with (pack_dir / "sample_225.csv").open(encoding="utf-8") as f:
        sample = list(csv.DictReader(f))
    with PRIOR_SAMPLE.open(encoding="utf-8") as f:
        prior = list(csv.DictReader(f))
    sample_jsonl = [
        json.loads(line) for line in (pack_dir / "sample_225.jsonl").read_text(encoding="utf-8").splitlines() if line
    ]

    require(len(rem) == 1043 and sum(r["group"] == "02A" for r in rem) == 0, "Residual count")
    require(len(struct) == 641, "Structural count")
    require(len(sample) == len(sample_jsonl) == 225, "Sample count")
    require([r["claim_id"] for r in sample] == [r["claim_id"] for r in prior], "Sample drift from B5.1a")
    require(Counter(r["group"] for r in sample) == {"domain": 82, "loop": 77, "both": 66}, "Group counts")
    require(len({r["article"] for r in sample}) == 170, "Article count")
    require(sum(r["audit_scope"] == "IN_SAMPLE_225" for r in struct) == 225, "In-sample tag")
    require(sum(r["audit_scope"] == "HELD_OUT_OF_SAMPLE_416" for r in struct) == 416, "Held tag")

    html = (pack_dir / "review_struct_v1.html").read_text(encoding="utf-8")
    marker_start = '<script id="data" type="application/json">'
    marker_end = "</script>"
    s = html.index(marker_start) + len(marker_start)
    e = html.index(marker_end, s)
    embedded = json.loads(html[s:e])
    require(len(embedded["cases"]) == 225 and len(embedded["bodies"]) == 170, "HTML payload counts")
    require(set(c["group"] for c in embedded["cases"]) == {"domain", "loop", "both"}, "HTML non-structural leak")
    for c in embedded["cases"]:
        require(sha256_text(embedded["bodies"][c["article"]]) == c["body_sha256"], f"Body hash: {c['article']}")
        require(sha256_json(c["claim"]) == c["claim_sha256"], f"Claim hash: {c['claim_id']}")

    zip_path = pack_dir / "s49_struct_v1_audit_pack_20261213.zip"
    expected_zip_sha = (pack_dir / f"{zip_path.name}.sha256").read_text(encoding="utf-8").split()[0]
    require(sha256_file(zip_path) == expected_zip_sha, "ZIP SHA mismatch")
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        expected_names = {f"s49_struct_v1_audit_20261213/{n}" for n in (*manifest["artifacts"]["hashes"], "manifest.json")}
        require(names == expected_names and zf.testzip() is None, "ZIP contents/CRC mismatch")

    summary = {
        "verified_sample_claims": 225,
        "verified_articles": 170,
        "remaining_after_round02a": 1043,
        "held_out_of_sample_structural": 416,
        "zip_sha256": expected_zip_sha,
        "zip_bytes": zip_path.stat().st_size,
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return summary


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT)
