from __future__ import annotations

import importlib.util
from pathlib import Path

from kg_pipeline.tuoitre_parser_v2 import extract_tuoitre_components
from kg_pipeline.tuoitre_parser_v3 import PARSER_VERSION, extract_tuoitre_components_v3


def test_tuoitre_parser_v3_verifies_emagazine_layout_without_fabricating_title_or_sapo():
    html = """
    <html><head><title>Cover Title</title></head><body>
      <header><p>Navigation item</p></header>
      <div class="detail-content contentOuter sp-detail-content">
        <p>First paragraph of longform article.</p>
        <div class="relatedbox"><p>Related teaser noise</p></div>
        <p>Second paragraph of longform article.</p>
      </div>
      <footer><p>Footer noise</p></footer>
    </body></html>
    """
    v3 = extract_tuoitre_components_v3(html)
    assert v3["parser_version"] == PARSER_VERSION
    assert v3["layout_kind"] == "emagazine_sp_detail_content"
    assert v3["article_region_verified"] is True
    assert v3["title"] == ""
    assert v3["sapo"] == ""
    assert "MISSING_TITLE" in v3["missing_components"]
    assert "MISSING_SAPO" in v3["missing_components"]
    assert v3["body"] == "First paragraph of longform article.\nSecond paragraph of longform article."
    assert "Navigation item" not in v3["body"]
    assert "Related teaser noise" not in v3["body"]
    assert "Footer noise" not in v3["body"]


def test_tuoitre_parser_v3_preserves_standard_layout_parity_with_v2():
    html = """
    <html><body>
      <h1 class="detail-title">Standard Title</h1>
      <h2 class="detail-sapo">Standard Sapo</h2>
      <div data-role="content"><p>Body paragraph one.</p></div>
    </body></html>
    """
    v2 = extract_tuoitre_components(html)
    v3 = extract_tuoitre_components_v3(html)
    assert v3["layout_kind"] == "standard_detail"
    assert v3["article_region_verified"] is True
    for key in ("title", "sapo", "body", "text", "missing_components"):
        assert v3[key] == v2[key]


def test_calibration_batch_v2_script_reproduces_locked_sha256():
    repo = Path(__file__).resolve().parents[2]
    queue = repo / "docs/audit/M1-S46-REVIEW-READINESS-03/review_eligible_queue.jsonl"
    spec = importlib.util.spec_from_file_location(
        "build_stage46_calibration_batch_v2",
        repo / "scripts/build_stage46_calibration_batch_v2.py",
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    rows, manifest = mod.build_calibration_batch_v2(queue)
    assert len(rows) == 60
    assert manifest["months_covered_count"] == 18
    assert manifest["missing_months"] == []
    assert manifest["batch_sha256"] == "6f1e8f63c7b725bafed99840de879c46d3373fe38b54b675ecd33f818877e3fe"


def test_integration_inventory_v3_to_stage46_longform_awaits_review_and_never_auto_includes():
    import hashlib
    from kg_pipeline.inventory import _extract_tuoitre_for_inventory
    from test_stage46_activation import document, evaluate, review

    emag_html = (
        '<html><head>'
        '<link rel="canonical" href="https://tuoitre.vn/longform-1.htm"/>'
        '<meta property="article:published_time" content="2025-11-24T11:15:00+07:00"/>'
        '</head><body>'
        '<div class="detail-content contentOuter sp-detail-content" data-role="content">'
        '<p>Viettel AI develops Vietnamese LLM for enterprise search.</p>'
        '</div></body></html>'
    )
    # Historical v2 path MUST still apply UNVERIFIED_ARTICLE_REGION_HOLD
    inv_v2 = _extract_tuoitre_for_inventory(emag_html, "utf-8", [], parser_version="tuoitre_parser_v2")
    assert "UNVERIFIED_ARTICLE_REGION_HOLD" in inv_v2["quality_flags"]

    # v3 path releases HOLD only for verified sp-detail-content layout, keeping MISSING_TITLE/MISSING_SAPO transparent
    inv_v3 = _extract_tuoitre_for_inventory(emag_html, "utf-8", [], parser_version="tuoitre_parser_v3")
    assert "UNVERIFIED_ARTICLE_REGION_HOLD" not in inv_v3["quality_flags"]
    assert "VERIFIED_EMAGAZINE_REGION" in inv_v3["quality_flags"]
    assert "MISSING_TITLE" in inv_v3["quality_flags"]

    raw_bytes = emag_html.encode("utf-8")
    body_text = inv_v3["body_text"]
    doc = document()
    doc.update({
        "urls": ["https://tuoitre.vn/longform-1.htm"],
        "raw_bytes": raw_bytes,
        "raw_blob_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "body_text": body_text,
        "body_text_sha256": hashlib.sha256(body_text.encode("utf-8")).hexdigest(),
        "quality_flags": inv_v3["quality_flags"],
    })
    # Without content review -> MUST remain pending (filter_decision is None), NEVER auto-INCLUDE!
    rows_unreviewed, corpus_unreviewed, _ = evaluate([doc], [])
    assert rows_unreviewed[0]["filter_decision"] is None
    assert not corpus_unreviewed

    # With valid content review -> allowed to INCLUDE
    rows_reviewed, corpus_reviewed, _ = evaluate([doc], [review(doc)])
    assert rows_reviewed[0]["filter_decision"] == "INCLUDE"
    assert len(corpus_reviewed) == 1


def test_integration_inventory_v3_still_holds_unverified_or_empty_region():
    from kg_pipeline.inventory import _extract_tuoitre_for_inventory

    unknown_layout = '<html><body><div data-role="content"><p>Body without title or sp-detail-content.</p></div></body></html>'
    inv_unknown = _extract_tuoitre_for_inventory(unknown_layout, "utf-8", [], parser_version="tuoitre_parser_v3")
    assert "UNVERIFIED_ARTICLE_REGION_HOLD" in inv_unknown["quality_flags"]

    empty_emag = '<html><body><div class="detail-content contentOuter sp-detail-content"></div></body></html>'
    inv_empty = _extract_tuoitre_for_inventory(empty_emag, "utf-8", [], parser_version="tuoitre_parser_v3")
    assert inv_empty["extraction_status"] != "EXTRACTED" or "UNVERIFIED_ARTICLE_REGION_HOLD" in inv_empty["quality_flags"]


def test_public_extract_body_for_source_and_run_inventory_entry_point(tmp_path):
    import pytest
    from kg_pipeline.inventory import extract_body_for_source, run_inventory

    html_file = tmp_path / "longform.html"
    emag_html = (
        '<html><head>'
        '<link rel="canonical" href="https://tuoitre.vn/longform-1.htm"/>'
        '<meta property="article:published_time" content="2025-11-24T11:15:00+07:00"/>'
        '</head><body>'
        '<div class="detail-content contentOuter sp-detail-content" data-role="content">'
        '<p>Viettel AI develops Vietnamese LLM for enterprise search.</p>'
        '</div></body></html>'
    )
    html_file.write_text(emag_html, encoding="utf-8")

    # 1. Public extract_body_for_source default (v2) keeps HOLD
    res_v2 = extract_body_for_source(html_file, "text/html", source_id="tuoitre_congnghe")
    assert "UNVERIFIED_ARTICLE_REGION_HOLD" in res_v2["quality_flags"]

    # 2. Public extract_body_for_source with explicit v3 releases HOLD for verified sp-detail-content
    res_v3 = extract_body_for_source(
        html_file, "text/html", source_id="tuoitre_congnghe", tuoitre_parser_version="tuoitre_parser_v3"
    )
    assert "UNVERIFIED_ARTICLE_REGION_HOLD" not in res_v3["quality_flags"]
    assert "VERIFIED_EMAGAZINE_REGION" in res_v3["quality_flags"]

    # 3. Unsupported version is rejected fail-closed at BOTH extract_body_for_source and run_inventory
    with pytest.raises(ValueError, match="Unsupported Tuoi Tre parser version"):
        extract_body_for_source(
            html_file, "text/html", source_id="tuoitre_congnghe", tuoitre_parser_version="tuoitre_parser_v999"
        )
    with pytest.raises(ValueError, match="Unsupported Tuoi Tre parser version"):
        run_inventory(tmp_path, "run_bad", verify_inputs=False, tuoitre_parser_version="tuoitre_parser_v999")
