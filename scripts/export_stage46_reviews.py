"""CLI utility for Stage 4.6 span building, body hash verification, modality template, and review export."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kg_pipeline.review_tools import (  # noqa: E402
    build_modality_review_template,
    check_modality_review_template,
    compute_exact_span,
    export_stage46_reviews,
    load_workspace_modality_inputs,
)

DEFAULT_CALIBRATION_TEMPLATE = Path(
    "docs/audit/M1-S46-RUBRIC-V2-01/calibration_review_template_v2.jsonl"
)
DEFAULT_MODALITY_TEMPLATE = Path(
    "docs/audit/M1-S46-RUBRIC-V2-01/modality_review_template_v1.jsonl"
)
DEFAULT_WORKSPACE = Path("outputs/m1_s44_parser_v3_preexec_01/workspace")


def _resolve_body_from_template(
    body_variant_id: str, template_path: Path, workspace: Path
) -> tuple[Path, str]:
    for line in template_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("body_variant_id") == body_variant_id:
            return workspace / rec["body_file"], str(rec["body_text_sha256"])
    raise SystemExit(
        f"body_variant_id {body_variant_id!r} not found in template {template_path}"
    )


def _resolve_body_target(args: argparse.Namespace) -> tuple[Path, str, str | None]:
    if args.body_variant_id:
        body_path, expected_sha = _resolve_body_from_template(
            args.body_variant_id, args.template, args.workspace
        )
        return body_path, expected_sha, args.body_variant_id
    if args.body_file and args.expected_body_sha256:
        return args.body_file, args.expected_body_sha256, None
    raise SystemExit(
        "Provide either --body-variant-id OR both --body-file and --expected-body-sha256"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Stage 4.6 span builder, hash verifier, modality template, and review exporter"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser(
        "span", help="Compute exact [start, end) and SHA-256 from a locked body file"
    )
    sp.add_argument("--body-variant-id", help="Lookup body_file & sha256 from --template")
    sp.add_argument("--template", type=Path, default=DEFAULT_CALIBRATION_TEMPLATE)
    sp.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE)
    sp.add_argument("--body-file", type=Path)
    sp.add_argument("--expected-body-sha256")
    sp.add_argument("--quote", required=True)

    vh = sub.add_parser(
        "verify-hash", help="Verify body file UTF-8 SHA-256 before setting body_hash_verified: true"
    )
    vh.add_argument("--body-variant-id", help="Lookup body_file & sha256 from --template")
    vh.add_argument("--template", type=Path, default=DEFAULT_CALIBRATION_TEMPLATE)
    vh.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE)
    vh.add_argument("--body-file", type=Path)
    vh.add_argument("--expected-body-sha256")

    mt = sub.add_parser(
        "modality-template",
        help="Generate blank modality review template for MODALITY_CANDIDATE, TITLE_SAPO_ONLY, and >=0.9 twins",
    )
    mt.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE)
    mt.add_argument("--s44-run-id", default="m1_s44_parser_v3_02")
    mt.add_argument("--s45-run-id", default="m1_s45_parser_v3_01")
    mt.add_argument("--calibration-template", type=Path, default=DEFAULT_CALIBRATION_TEMPLATE)
    mt.add_argument("--twin-threshold", type=float, default=0.9)
    mt.add_argument("--out", type=Path, required=True)

    cm = sub.add_parser(
        "check-modality",
        help="Check modality review template for incomplete rows, conflicting twins, or one-sided twins",
    )
    cm.add_argument("--template", type=Path, default=DEFAULT_MODALITY_TEMPLATE)

    ex = sub.add_parser(
        "export",
        help="Export unified source reviews into content_reviews.json and pending_reviews.json",
    )
    ex.add_argument("--source", type=Path, required=True)
    ex.add_argument("--workspace", type=Path, required=True)
    ex.add_argument("--ontology", type=Path, default=Path("config/ontology.yaml"))
    ex.add_argument("--out-resolved", type=Path, required=True)
    ex.add_argument("--out-pending", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.cmd == "span":
        body_path, expected_sha, _ = _resolve_body_target(args)
        text = body_path.read_text(encoding="utf-8")
        actual_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if actual_sha != expected_sha:
            raise SystemExit(f"Body SHA-256 mismatch: {actual_sha} != {expected_sha}")
        try:
            span = compute_exact_span(text, args.quote)
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc
        print(json.dumps(span, ensure_ascii=False))
        return 0

    if args.cmd == "verify-hash":
        body_path, expected_sha, bvid = _resolve_body_target(args)
        text = body_path.read_text(encoding="utf-8")
        actual_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if actual_sha != expected_sha:
            raise SystemExit(f"Body SHA-256 mismatch: {actual_sha} != {expected_sha}")
        print(
            json.dumps(
                {
                    "body_variant_id": bvid,
                    "body_file": str(body_path),
                    "expected_sha256": expected_sha,
                    "actual_sha256": actual_sha,
                    "body_hash_verified": True,
                },
                ensure_ascii=False,
            )
        )
        return 0

    if args.cmd == "modality-template":
        cal_bvids: set[str] = set()
        if args.calibration_template and args.calibration_template.is_file():
            for line in args.calibration_template.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    cal_bvids.add(str(json.loads(line)["body_variant_id"]))
        docs, near_dups = load_workspace_modality_inputs(
            workspace=args.workspace,
            s44_run_id=args.s44_run_id,
            s45_run_id=args.s45_run_id,
        )
        rows = build_modality_review_template(
            documents=docs,
            near_duplicate_pairs=near_dups,
            calibration_bvids=cal_bvids,
            twin_threshold=args.twin_threshold,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
            encoding="utf-8",
            newline="\n",
        )
        summary = {
            "total_rows": len(rows),
            "modality_candidates": sum(1 for r in rows if "MODALITY_CANDIDATE" in r["trigger_reasons"]),
            "title_sapo_only": sum(1 for r in rows if "TITLE_SAPO_ONLY" in r["trigger_reasons"]),
            "twin_pulled_in": sum(1 for r in rows if "TWIN_OF_CANDIDATE" in r["trigger_reasons"]),
            "rows_with_twins": sum(1 for r in rows if r["twin_body_variant_ids"]),
            "in_calibration_60": sum(1 for r in rows if r["in_calibration_60"]),
            "out": str(args.out),
        }
        print(json.dumps(summary, ensure_ascii=False))
        return 0

    if args.cmd == "check-modality":
        rows = [
            json.loads(line)
            for line in args.template.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        report = check_modality_review_template(rows)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        if report["status"] != "PASS":
            raise SystemExit(1)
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
    args.out_resolved.write_text(
        json.dumps({"reviews": resolved}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    args.out_pending.write_text(
        json.dumps({"pending": pending}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({"resolved": len(resolved), "pending": len(pending), "total": len(source_records)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
