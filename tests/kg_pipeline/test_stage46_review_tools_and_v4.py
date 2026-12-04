from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import pytest

from kg_pipeline.contracts import ContractError
from kg_pipeline.review_tools import (
    build_modality_review_template,
    compute_exact_span,
    export_stage46_reviews,
)
from kg_pipeline.stage_4_6 import _materials, build_filter_decisions, modality_evidence, policy_v4
from test_stage46_activation import document, review


def test_compute_exact_span_vietnamese_non_bmp_and_rejects_missing_or_duplicate():
    body = "Trí tuệ nhân tạo 🚀 giúp xử lý dữ liệu. Trí tuệ nhân tạo phát triển nhanh."
    span = compute_exact_span(body, "Trí tuệ nhân tạo 🚀 giúp")
    assert body[span["start"]:span["end"]] == "Trí tuệ nhân tạo 🚀 giúp"
    assert span["text_sha256"] == hashlib.sha256("Trí tuệ nhân tạo 🚀 giúp".encode("utf-8")).hexdigest()

    with pytest.raises(ValueError, match="not found"):
        compute_exact_span(body, "không tồn tại")
    with pytest.raises(ValueError, match="multiple times"):
        compute_exact_span(body, "Trí tuệ nhân tạo")


def test_export_stage46_reviews_enforces_rubric_v2_metadata_and_blocks_ai_advisory():
    d = document()
    body_index = {d["body_variant_id"]: d}
    relations = set(review(d)["relation_ids"]) | {"develops", "partners_with"}

    # Resolved OUTSIDE_DOMAIN requires domain_rationale + saw_ai_proposals_before_review + span
    good_resolved = {
        **review(d),
        "review_status": "RESOLVED",
        "domain_relevant": False,
        "domain_rationale": "Consumer gadget spec sheet without AI focus.",
        "saw_ai_proposals_before_review": True,
        "ai_exposure_scope": "Read summary for calibration batch",
    }
    resolved, pending = export_stage46_reviews([good_resolved], body_index, relations)
    assert len(resolved) == 1 and len(pending) == 0
    assert resolved[0]["saw_ai_proposals_before_review"] is True
    assert resolved[0]["ai_exposure_scope"] == "Read summary for calibration batch"

    # Missing saw_ai_proposals_before_review or domain_rationale must fail
    missing_ai_flag = {**review(d), "review_status": "RESOLVED"}
    with pytest.raises(ContractError, match="saw_ai_proposals_before_review"):
        export_stage46_reviews([missing_ai_flag], body_index, relations)

    missing_rationale = {**review(d), "review_status": "RESOLVED", "domain_relevant": False, "saw_ai_proposals_before_review": False}
    with pytest.raises(ContractError, match="domain_rationale"):
        export_stage46_reviews([missing_rationale], body_index, relations)

    # Pending record requires non-empty pending_reason
    pending_rec = {
        "body_variant_id": d["body_variant_id"],
        "body_text_sha256": d["body_text_sha256"],
        "review_status": "PENDING",
        "pending_reason": "AI_INCIDENTAL_BORDERLINE",
    }
    resolved2, pending2 = export_stage46_reviews([pending_rec], body_index, relations)
    assert len(resolved2) == 0 and len(pending2) == 1

    with pytest.raises(ContractError, match="pending_reason"):
        export_stage46_reviews([{**pending_rec, "pending_reason": ""}], body_index, relations)

    # AI advisory record MUST be rejected if marked RESOLVED
    ai_rec = {**good_resolved, "scope": "AI_ADVISORY_CONTENT_REVIEW_ONLY"}
    with pytest.raises(ContractError, match="AI advisory"):
        export_stage46_reviews([ai_rec], body_index, relations)


def test_modality_diagnostic_never_auto_excludes_and_requires_human_attestation():
    media_html = (
        b'<html><head>'
        b'<link rel="canonical" href="https://tuoitre.vn/infographic-1.htm"/>'
        b'<meta property="article:published_time" content="2025-11-01T08:00:00+07:00"/>'
        b'</head><body>'
        b'<div class="detail-content"><p>Infographic</p><img src="a.jpg"/><img src="b.jpg"/></div>'
        b'</body></html>'
    )
    mod = modality_evidence(media_html, ["https://tuoitre.vn/infographic-1.htm"])
    assert mod["status"] == "MODALITY_CANDIDATE"

    d = document()
    d.update({
        "urls": ["https://tuoitre.vn/infographic-1.htm"],
        "raw_bytes": media_html,
        "raw_blob_sha256": hashlib.sha256(media_html).hexdigest(),
        "quality_flags": ["BODY_EXTRACTED"],
    })
    # 1. Without human modality review -> MUST NOT auto-exclude; yields MODALITY_REVIEW_REQUIRED (pending)
    rows, corpus, _ = build_filter_decisions([d], [], policy_v4(), {"relations": {"develops": {}}}, set(d["source_ids"]))
    assert rows[0]["filter_decision"] is None
    assert rows[0]["reason_code"] == "MODALITY_REVIEW_REQUIRED"
    assert not corpus

    # 2. With verified human modality attestation -> EXCLUDED_NON_TEXT_PRIMARY_MEDIA
    mrev = {
        "body_variant_id": d["body_variant_id"],
        "raw_blob_sha256": d["raw_blob_sha256"],
        "reviewer_id": "human_reviewer_a",
        "dom_locator": "div.detail-content",
        "is_non_text_primary_media": True,
        "reason": "Verified infographic-only page with no article body text.",
        "saw_ai_proposals_before_review": False,
    }
    rows2, _, _ = build_filter_decisions(
        [d], [], policy_v4(), {"relations": {"develops": {}}}, set(d["source_ids"]), modality_reviews=[mrev]
    )
    assert rows2[0]["filter_decision"] == "EXCLUDE"
    assert rows2[0]["reason_code"] == "EXCLUDED_NON_TEXT_PRIMARY_MEDIA"

    # 3. Conflict between human modality review (EXCLUDE) and human content review (INCLUDE) -> MODALITY_CONTENT_CONFLICT (pending)
    rows3, _, _ = build_filter_decisions(
        [d], [review(d)], policy_v4(), {"relations": {r: {} for r in review(d)["relation_ids"]}}, set(d["source_ids"]), modality_reviews=[mrev]
    )
    assert rows3[0]["filter_decision"] is None
    assert rows3[0]["reason_code"] == "MODALITY_CONTENT_CONFLICT"


def test_materials_validates_policy_v4_and_corpus_modality_scope(tmp_path):
    bad_inputs = {
        "filter_policy": policy_v4(),
        "corpus_scope": {"historical_window": {"start": "2025-03-01", "end": "2026-08-31"}},
    }
    with pytest.raises(ContractError, match="modality_scope conflicts"):
        _materials(tmp_path, "run_x", bad_inputs)


def test_prepare_stage46_package_exact_field_decision_check_rejects_unapproved_substring(tmp_path):
    repo = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("prepare_stage46_package", repo / "scripts/prepare_stage46_package.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    (tmp_path / "decisions").mkdir()
    # Decision mentioning text_primary_scope_v1 as UNAPPROVED must be rejected!
    unapproved_line = json.dumps({
        "decision_id": "approve_config_baseline_inventory_lf_v4",
        "action": "approve_config_baseline",
        "scope": "Inventory LF only; text_primary_scope_v1 remain unapproved",
    })
    (tmp_path / "decisions" / "decision_log.jsonl").write_text(unapproved_line + "\n", encoding="utf-8")
    pol = repo / "config/filter_policy_v4.yaml"
    with pytest.raises(ValueError, match="refusing to self-approve"):
        mod.verify_registered_policy_decision(tmp_path, pol, policy_v4())

    # Exact action + policy_sha256 match succeeds
    pol_sha = hashlib.sha256(pol.read_bytes()).hexdigest()
    approved_line = json.dumps({
        "decision_id": "approve_filter_policy_v4_test",
        "action": "approve_operational_filter_policy",
        "policy_sha256": pol_sha,
        "rule_version": "publication_content_review_v4",
        "scope": "NEW_RUN_ONLY",
    })
    (tmp_path / "decisions" / "decision_log.jsonl").write_text(unapproved_line + "\n" + approved_line + "\n", encoding="utf-8")
    matched = mod.verify_registered_policy_decision(tmp_path, pol, policy_v4())
    assert matched["decision_id"] == "approve_filter_policy_v4_test"


def test_modality_twin_conflict_rejected_fail_closed(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq
    from kg_pipeline.stage_4_6 import _validate_modality_twin_consistency

    # 1. Missing near_duplicate_candidates.parquet MUST fail closed
    with pytest.raises(ContractError, match="Missing near_duplicate_candidates.parquet"):
        _validate_modality_twin_consistency(tmp_path, "r_missing", {"bv1": {"is_non_text_primary_media": True}})

    run_dir = tmp_path / "runs" / "r1" / "tables"
    run_dir.mkdir(parents=True)
    nd_tbl = pa.table({
        "left_body_variant_id": ["bv1"],
        "right_body_variant_id": ["bv2"],
        "similarity_score": [0.98],
    })
    pq.write_table(nd_tbl, run_dir / "near_duplicate_candidates.parquet")

    # 2. Conflicting twin decisions MUST fail closed
    by_modality = {
        "bv1": {"is_non_text_primary_media": True},
        "bv2": {"is_non_text_primary_media": False},
    }
    with pytest.raises(ContractError, match="Conflicting modality reviews on near-duplicate twin"):
        _validate_modality_twin_consistency(tmp_path, "r1", by_modality, threshold=0.9)

    # 3. One-sided media decision on a twin pair MUST fail closed
    with pytest.raises(ContractError, match="Incomplete modality review on near-duplicate twin"):
        _validate_modality_twin_consistency(tmp_path, "r1", {"bv1": {"is_non_text_primary_media": True}}, threshold=0.9)


def test_cli_span_and_verify_hash_by_body_variant_id(tmp_path, capsys):
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "export_stage46_reviews.py"
    spec = importlib.util.spec_from_file_location("export_stage46_reviews", script_path)
    assert spec and spec.loader
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)

    ws = tmp_path / "ws"
    body_rel = "runs/r1/body_blobs/b1.txt"
    body_path = ws / body_rel
    body_path.parent.mkdir(parents=True)
    body_text = "OpenAI phát hành GPT-5. OpenAI công bố thêm công cụ mới."
    body_path.write_text(body_text, encoding="utf-8")
    body_sha = hashlib.sha256(body_text.encode("utf-8")).hexdigest()

    tpl = tmp_path / "template.jsonl"
    tpl.write_text(
        json.dumps(
            {
                "body_variant_id": "bv_test_1",
                "body_file": body_rel,
                "body_text_sha256": body_sha,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    # 1. verify-hash PASS
    rc = cli.main(["verify-hash", "--body-variant-id", "bv_test_1", "--template", str(tpl), "--workspace", str(ws)])
    assert rc == 0
    out_vh = json.loads(capsys.readouterr().out)
    assert out_vh["body_hash_verified"] is True
    assert out_vh["actual_sha256"] == body_sha

    # 2. span exact match PASS
    rc = cli.main(
        [
            "span",
            "--body-variant-id",
            "bv_test_1",
            "--template",
            str(tpl),
            "--workspace",
            str(ws),
            "--quote",
            "OpenAI phát hành GPT-5",
        ]
    )
    assert rc == 0
    out_sp = json.loads(capsys.readouterr().out)
    assert body_text[out_sp["start"] : out_sp["end"]] == "OpenAI phát hành GPT-5"
    assert out_sp["text_sha256"] == hashlib.sha256("OpenAI phát hành GPT-5".encode("utf-8")).hexdigest()

    # 3. span missing or duplicate quote -> SystemExit
    with pytest.raises(SystemExit, match="not found"):
        cli.main(["span", "--body-variant-id", "bv_test_1", "--template", str(tpl), "--workspace", str(ws), "--quote", "không có"])
    with pytest.raises(SystemExit, match="multiple times"):
        cli.main(["span", "--body-variant-id", "bv_test_1", "--template", str(tpl), "--workspace", str(ws), "--quote", "OpenAI"])

    # 4. verify-hash mismatch -> SystemExit
    body_path.write_text(body_text + " tampered", encoding="utf-8")
    with pytest.raises(SystemExit, match="SHA-256 mismatch"):
        cli.main(["verify-hash", "--body-variant-id", "bv_test_1", "--template", str(tpl), "--workspace", str(ws)])


def test_build_modality_review_template_prefills_hashes_and_twins():
    media_html = (
        b'<html><head><link rel="canonical" href="https://tuoitre.vn/m1.htm"/></head>'
        b'<body><div class="detail-content"><p>Infographic</p><img src="a.jpg"/></div></body></html>'
    )
    text_html = (
        b'<html><head><link rel="canonical" href="https://tuoitre.vn/t1.htm"/></head>'
        b'<body><div class="detail-content"><p>' + (b"Noi dung bai viet dai hon bon muoi ky tu. " * 10) + b'</p></div></body></html>'
    )
    docs = [
        {
            "body_variant_id": "bv_media",
            "raw_blob_sha256": hashlib.sha256(media_html).hexdigest(),
            "raw_bytes": media_html,
            "body_text_sha256": "a" * 64,
            "body_file": "runs/r1/m1.txt",
            "quality_flags": ["BODY_EXTRACTED"],
            "urls": ["https://tuoitre.vn/m1.htm"],
        },
        {
            "body_variant_id": "bv_twin",
            "raw_blob_sha256": hashlib.sha256(text_html).hexdigest(),
            "raw_bytes": text_html,
            "body_text_sha256": "b" * 64,
            "body_file": "runs/r1/t1.txt",
            "quality_flags": ["BODY_EXTRACTED"],
            "urls": ["https://tuoitre.vn/t1.htm"],
        },
    ]
    near_dups = [
        {"left_body_variant_id": "bv_media", "right_body_variant_id": "bv_twin", "similarity_score": 0.95}
    ]
    rows = build_modality_review_template(
        documents=docs,
        near_duplicate_pairs=near_dups,
        calibration_bvids={"bv_media"},
        twin_threshold=0.9,
    )
    by_id = {r["body_variant_id"]: r for r in rows}
    assert set(by_id) == {"bv_media", "bv_twin"}
    assert by_id["bv_media"]["raw_blob_sha256"] == hashlib.sha256(media_html).hexdigest()
    assert by_id["bv_media"]["twin_body_variant_ids"] == ["bv_twin"]
    assert by_id["bv_media"]["in_calibration_60"] is True
    assert by_id["bv_media"]["is_non_text_primary_media"] is None
    assert by_id["bv_media"]["dom_locator"] is None
    assert "TWIN_OF_CANDIDATE" in by_id["bv_twin"]["trigger_reasons"]
    assert by_id["bv_twin"]["twin_body_variant_ids"] == ["bv_media"]


def test_cli_check_modality_reports_conflicting_and_one_sided_twins(tmp_path, capsys):
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "export_stage46_reviews.py"
    spec = importlib.util.spec_from_file_location("export_stage46_reviews", script_path)
    assert spec and spec.loader
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)

    def _row(bvid: str, twin: str, is_media: bool | None) -> dict:
        return {
            "body_variant_id": bvid,
            "raw_blob_sha256": "a" * 64,
            "twin_body_variant_ids": [twin],
            "reviewer_id": "R01" if is_media is not None else None,
            "dom_locator": "div.detail-content" if is_media is not None else None,
            "is_non_text_primary_media": is_media,
            "reason": "Checked raw HTML" if is_media is not None else None,
            "saw_ai_proposals_before_review": False if is_media is not None else None,
            "ai_exposure_scope": None,
        }

    tpl = tmp_path / "modality.jsonl"

    # 1. PASS when both sides agree and all required fields filled
    tpl.write_text(
        "\n".join(json.dumps(r) for r in [_row("bv1", "bv2", True), _row("bv2", "bv1", True)]) + "\n",
        encoding="utf-8",
    )
    assert cli.main(["check-modality", "--template", str(tpl)]) == 0
    out_pass = json.loads(capsys.readouterr().out)
    assert out_pass["status"] == "PASS"
    assert out_pass["conflicting_twin_count"] == 0
    assert out_pass["one_sided_twin_count"] == 0

    # 2. FAIL reporting exact conflicting pair
    tpl.write_text(
        "\n".join(json.dumps(r) for r in [_row("bv1", "bv2", True), _row("bv2", "bv1", False)]) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc1:
        cli.main(["check-modality", "--template", str(tpl)])
    assert exc1.value.code == 1
    out_conflict = json.loads(capsys.readouterr().out)
    assert out_conflict["status"] == "FAIL"
    assert out_conflict["conflicting_twin_pairs"] == [
        {"left_body_variant_id": "bv1", "right_body_variant_id": "bv2", "left_value": True, "right_value": False}
    ]

    # 3. FAIL reporting exact one-sided pair
    tpl.write_text(
        "\n".join(json.dumps(r) for r in [_row("bv1", "bv2", True), _row("bv2", "bv1", None)]) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc2:
        cli.main(["check-modality", "--template", str(tpl)])
    assert exc2.value.code == 1
    out_one_sided = json.loads(capsys.readouterr().out)
    assert out_one_sided["status"] == "FAIL"
    assert out_one_sided["one_sided_twin_pairs"] == [
        {"left_body_variant_id": "bv1", "right_body_variant_id": "bv2", "left_value": True, "right_value": None}
    ]
