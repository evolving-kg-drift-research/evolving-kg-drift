"""Read-only fixture probes for the v4 readiness review; no production execution."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    sys.path[:0] = [str(root / "src"), str(root / "tests/kg_pipeline")]
    from kg_pipeline.review_tools import export_stage46_reviews
    from kg_pipeline.stage_4_6 import (
        build_filter_decisions,
        modality_evidence,
        policy_v4,
    )
    from test_stage46_activation import document, review

    result = {}
    url = "https://tuoitre.vn/fixture.htm"
    raw = (
        f'<link rel="canonical" href="{url}">'
        '<div class="detail-content"><p>OpenAI released GPT-4.</p>'
        '<img src="cover.jpg"></div>'
    ).encode()
    result["short_text_with_relation"] = modality_evidence(raw, [url])

    spec = importlib.util.spec_from_file_location(
        "prepare_review_probe", root / "scripts/prepare_stage46_package.py"
    )
    assert spec and spec.loader
    prep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prep)
    decision = prep.verify_registered_policy_decision(
        root, root / "config/filter_policy_v4.yaml", policy_v4()
    )
    result["v4_approval_matched_decision"] = decision

    d = document()
    ai = {
        **review(d),
        "review_status": "RESOLVED",
        "review_schema_version": "WRONG_VERSION",
        "reviewer_type": "AI",
        "reviewer_id": "OpenAI assistant",
        "review_provenance": {"reviewer_type": "AI", "production_eligible": False},
    }
    exported, _ = export_stage46_reviews(
        [ai], {d["body_variant_id"]: d}, {"developed_by"}
    )
    result["ai_wrong_schema_export_count"] = len(exported)
    no_metadata = {**review(d), "review_status": "RESOLVED"}
    exported, _ = export_stage46_reviews(
        [no_metadata], {d["body_variant_id"]: d}, {"developed_by"}
    )
    result["missing_rationale_exposure_export_count"] = len(exported)

    url = "https://example.test/a"
    raw = (
        f'<link rel="canonical" href="{url}">'
        '<meta property="article:published_time" content="2025-03-15T08:00:00+07:00">'
        f'<section>{d["body_text"]}</section>'
    ).encode()
    d.update(
        raw_bytes=raw,
        raw_blob_sha256=hashlib.sha256(raw).hexdigest(),
        urls=[url],
        quality_flags=[],
    )
    rows, _, _ = build_filter_decisions(
        [d], [review(d)], policy_v4(), {"relations": {"developed_by": {}}}, {"news"}
    )
    result["unknown_modality"] = {
        "status": modality_evidence(raw, [url])["status"],
        "decision": rows[0]["filter_decision"],
        "reason": rows[0]["reason_code"],
    }
    result["network_requests"] = 0
    result["production_stage_executed"] = False
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
