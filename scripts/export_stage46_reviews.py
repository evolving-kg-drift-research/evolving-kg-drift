"""CLI utility to compute exact Stage 4.6 spans and export resolved/pending reviews."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kg_pipeline.review_tools import compute_exact_span, export_stage46_reviews  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 4.6 span builder and review exporter")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("span", help="Compute exact [start, end) and SHA-256 from a locked body file")
    sp.add_argument("--body-file", type=Path, required=True)
    sp.add_argument("--expected-body-sha256", required=True)
    sp.add_argument("--quote", required=True)

    ex = sub.add_parser("export", help="Export unified source reviews into content_reviews.json and pending_reviews.json")
    ex.add_argument("--source", type=Path, required=True)
    ex.add_argument("--workspace", type=Path, required=True)
    ex.add_argument("--ontology", type=Path, default=Path("config/ontology.yaml"))
    ex.add_argument("--out-resolved", type=Path, required=True)
    ex.add_argument("--out-pending", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.cmd == "span":
        text = args.body_file.read_text(encoding="utf-8")
        actual_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if actual_sha != args.expected_body_sha256:
            raise SystemExit(f"Body SHA-256 mismatch: {actual_sha} != {args.expected_body_sha256}")
        print(json.dumps(compute_exact_span(text, args.quote), ensure_ascii=False))
        return 0

    source_records = [
        json.loads(line)
        for line in args.source.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    body_index: dict[str, dict] = {}
    for rec in source_records:
        bfile = args.workspace / rec["body_file"]
        text = bfile.read_text(encoding="utf-8")
        body_index[rec["body_variant_id"]] = {
            "body_variant_id": rec["body_variant_id"],
            "body_text": text,
            "body_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        }
    relations = set(yaml.safe_load(args.ontology.read_text(encoding="utf-8")).get("relations", {}))
    resolved, pending = export_stage46_reviews(source_records, body_index, relations)
    args.out_resolved.write_text(json.dumps({"reviews": resolved}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.out_pending.write_text(json.dumps({"pending": pending}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"resolved": len(resolved), "pending": len(pending), "total": len(source_records)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
