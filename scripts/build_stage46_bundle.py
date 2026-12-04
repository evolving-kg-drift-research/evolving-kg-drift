"""Reproducible builder for Stage 4.6 document_bundle.json from locked Stage 4.4 and 4.5 runs."""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import pyarrow.parquet as pq


def build_bundle(workspace: Path, s44_run_id: str, s45_run_id: str, out_path: Path) -> dict:
    s44_dir = workspace / "runs" / s44_run_id
    mems = pq.read_table(s44_dir / "tables" / "document_memberships.parquet").to_pylist()
    bvs = {r["body_variant_id"]: r for r in pq.read_table(s44_dir / "tables" / "body_variants.parquet").to_pylist()}
    raw_inv = {r["raw_blob_sha256"]: r for r in pq.read_table(s44_dir / "tables" / "raw_inventory.parquet").to_pylist()}

    bundle_docs = []
    for m in sorted(mems, key=lambda x: x["membership_id"]):
        bvid = m["body_variant_id"]
        bv = bvs[bvid]
        ri = raw_inv[m["raw_blob_sha256"]]
        raw_rel = ri.get("raw_relative_path") or ri.get("relative_path") or ri.get("file_path") or ri.get("path")
        raw_bytes = (workspace / raw_rel).read_bytes()
        if hashlib.sha256(raw_bytes).hexdigest() != m["raw_blob_sha256"]:
            raise ValueError(f"Raw SHA-256 mismatch for {m['membership_id']}")
        body_text = (s44_dir / bv["body_blob_relative_path"]).read_text(encoding="utf-8")
        if hashlib.sha256(body_text.encode("utf-8")).hexdigest() != bv["body_text_sha256"]:
            raise ValueError(f"Body SHA-256 mismatch for {bvid}")
        gz = gzip.compress(raw_bytes, compresslevel=6)
        bundle_docs.append(
            {
                "membership_id": m["membership_id"],
                "transport_encoding": "gzip",
                "raw_base64": base64.b64encode(gz).decode("ascii"),
                "body_text": body_text,
            }
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps({"parent_run_id": s45_run_id, "documents": bundle_docs}, ensure_ascii=False),
        encoding="utf-8",
    )
    return {
        "parent_run_id": s45_run_id,
        "s44_run_id": s44_run_id,
        "documents": len(bundle_docs),
        "bytes": out_path.stat().st_size,
        "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--s44-run-id", required=True)
    parser.add_argument("--s45-run-id", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build_bundle(args.workspace.resolve(), args.s44_run_id, args.s45_run_id, args.out.resolve()), indent=2))
