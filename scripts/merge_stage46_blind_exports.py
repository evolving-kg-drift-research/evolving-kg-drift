"""Merge multiple blind HTML JSON exports from reviewers into Stage 4.6 content_reviews.json & pending_reviews.json.

Verifies body_text_sha256, flags reviewer conflicts, enforces D4 blind provenance
(saw_ai_proposals_before_review=False, ai_exposure_scope=None), and never modifies source queues.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from typing import Any

from stage46_adjudication_html import SCHEMA_QUEUE_BLIND, to_row


def merge_exports(
    queue_path: Path,
    workspace: Path,
    exports_dir: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    queue_rows = [
        json.loads(line)
        for line in queue_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_sha = {r["body_text_sha256"]: r for r in queue_rows}

    resolved: dict[str, dict[str, Any]] = {}
    pending: dict[str, dict[str, Any]] = {}
    conflicts: list[dict[str, Any]] = []
    errors: list[str] = []

    for exp_path in sorted(exports_dir.glob("*.json")):
        data = json.loads(exp_path.read_text(encoding="utf-8"))
        if data.get("schema") != SCHEMA_QUEUE_BLIND:
            errors.append(f"{exp_path.name}: unsupported schema {data.get('schema')!r}")
            continue
        reviewer = str(data.get("reviewer") or "").strip()
        if not reviewer:
            errors.append(f"{exp_path.name}: missing reviewer_id")
            continue
        for key, ans in (data.get("answers") or {}).items():
            if not isinstance(ans, dict) or not ans.get("done"):
                continue
            sha = ans.get("sha")
            row = by_sha.get(sha)
            if row is None:
                errors.append(f"{exp_path.name} #{key}: unknown sha {sha}")
                continue
            bvid = row["body_variant_id"]
            if bvid in resolved or bvid in pending:
                conflicts.append({"body_variant_id": bvid, "file": exp_path.name, "reviewer": reviewer})
                continue
            body_text = (workspace / row["body_file"]).read_text(encoding="utf-8")
            try:
                converted = to_row(row, ans, body_text, reviewer, blind=True)
            except (ValueError, KeyError) as exc:
                errors.append(f"{exp_path.name} #{key} ({bvid}): {exc}")
                continue
            if converted["review_status"] == "RESOLVED":
                resolved[bvid] = converted
            else:
                pending[bvid] = converted

    report = {
        "queue_total": len(queue_rows),
        "resolved_count": len(resolved),
        "pending_count": len(pending),
        "conflicts_count": len(conflicts),
        "errors_count": len(errors),
        "conflicts": conflicts[:50],
        "errors": errors[:50],
    }
    return list(resolved.values()), list(pending.values()), report


def selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp)
        body = "OpenAI ra mắt GPT-4o mới năm 2025."
        sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
        (ws / "b1.txt").write_text(body, encoding="utf-8")
        q = ws / "queue.jsonl"
        q.write_text(
            json.dumps({"body_variant_id": "bv1", "body_file": "b1.txt", "body_text_sha256": sha, "review_status": "DRAFT"})
            + "\n",
            encoding="utf-8",
        )
        exp_dir = ws / "exports"
        exp_dir.mkdir()
        (exp_dir / "batch_001.json").write_text(
            json.dumps({
                "schema": SCHEMA_QUEUE_BLIND,
                "reviewer": "R02",
                "answers": {
                    "1": {
                        "sha": sha,
                        "read": True,
                        "done": True,
                        "saved_at": "2026-12-08T00:00:00Z",
                        "seconds": 12,
                        "domain": "yes",
                        "relation": "yes",
                        "ids": ["released_by"],
                        "domain_rationale": "AI model launch",
                        "relation_rationale": "OpenAI released GPT-4o",
                        "quotes": ["OpenAI ra mắt GPT-4o"],
                    }
                },
            }),
            encoding="utf-8",
        )
        res, pend, rep = merge_exports(q, ws, exp_dir)
        assert rep["resolved_count"] == 1 and rep["errors_count"] == 0 and len(pend) == 0
        assert res[0]["saw_ai_proposals_before_review"] is False and res[0]["ai_exposure_scope"] is None
    print("merge_stage46_blind_exports selftest OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--queue", type=Path)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--exports-dir", type=Path)
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args()

    if args.selftest:
        selftest()
        return 0
    if not (args.queue and args.workspace and args.exports_dir and args.out_dir):
        parser.error("Provide --queue, --workspace, --exports-dir, --out-dir (or --selftest)")

    resolved, pending, report = merge_exports(args.queue, args.workspace, args.exports_dir)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "content_reviews.json").write_text(
        json.dumps({"content_reviews": resolved}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (args.out_dir / "pending_reviews.json").write_text(
        json.dumps({"pending_reviews": pending}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (args.out_dir / "merge_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
