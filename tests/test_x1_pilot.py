from __future__ import annotations

import pandas as pd
import pytest

from kg_pipeline.tuoitre_parser_v2 import (
    ParseError,
    extract_tuoitre_components,
    matches_domain_keywords,
    parse_tuoitre,
)
from scripts.x1_prepare_pilot import draw, order_key

PAGE = """<html><head><script type="application/ld+json">{{"datePublished": "{date}"}}</script></head><body>
<article><a>Tin liên quan ngắn</a></article>
<h1 class="detail-title">OpenAI ra mắt GPT-5</h1>
<p class="detail-sapo">Sapo của bài.</p>
<div class="detail-content" data-role="content">
  <figure class="VCSortableInPreviewMode" type="Photo"><p class="PhotoCMS_Caption">Chú thích ảnh</p></figure>
  <p>Đoạn một nói về &#x41;I.</p>
  <div class="kbwscwl-relatedbox type-1 tuoitre"><p>Tin khác</p></div>
  <h2>Tiêu đề phụ</h2><p>Đoạn hai.</p>
</div></body></html>"""


def test_parser_reads_article_fields_and_drops_boxes() -> None:
    parsed = parse_tuoitre(PAGE.format(date="2026-01-13T15:31:00+07:00"))
    assert parsed["text"] == "OpenAI ra mắt GPT-5\nSapo của bài.\nĐoạn một nói về AI.\nTiêu đề phụ\nĐoạn hai."
    assert parsed["published_at"] == "2026-01-13T15:31:00+07:00"


@pytest.mark.parametrize("html", [PAGE.format(date="2026-01-13T15:31:00"),  # no timezone
                                  PAGE.replace("datePublished", "dateModified").format(date="2026-01-13T15:31:00+07:00"),
                                  PAGE.replace('data-role="content"', "").format(date="2026-01-13T15:31:00+07:00")])
def test_parser_fails_closed(html: str) -> None:
    with pytest.raises(ParseError):
        parse_tuoitre(html)


def test_keyword_rule_case_and_word_boundaries() -> None:
    kw = ["AI", "trí tuệ nhân tạo", "LLM"]
    assert matches_domain_keywords("Công cụ AI mới", kw) == ["AI"]
    assert matches_domain_keywords("ai cũng biết; AIDA; Trí Tuệ Nhân Tạo", kw) == ["trí tuệ nhân tạo"]
    assert matches_domain_keywords("không liên quan", kw) == []


def test_draw_is_deterministic_disjoint_and_proportional() -> None:
    ids = [f"id{i}" for i in range(90)]
    frame = pd.DataFrame({"item_id": ids, "tertile": [i % 3 for i in range(90)],
                          "order_key": [order_key(i) for i in ids]})
    gold, dev = draw(frame, 10, 4)
    gold2, dev2 = draw(frame.sample(frac=1, random_state=0), 10, 4)
    assert list(gold.item_id) == list(gold2.item_id) and list(dev.item_id) == list(dev2.item_id)
    assert len(gold) == 10 and len(dev) == 4 and not set(gold.item_id) & set(dev.item_id)
    assert sorted(gold.tertile.value_counts().tolist()) == [3, 3, 4]
    for t, group in frame.sort_values("order_key").groupby("tertile"):  # gold = lowest keys, dev = next
        g = gold[gold.tertile == t].item_id.tolist()
        assert group.item_id.tolist()[: len(g)] == g


def test_extract_tuoitre_components_separates_edge_cases_while_parse_tuoitre_stays_strict() -> None:
    missing_date_html = PAGE.replace("datePublished", "dateModified").format(date="2026-01-13T15:31:00+07:00")
    with pytest.raises(ParseError, match="TUOITRE_DATE_PUBLISHED_MISSING"):
        parse_tuoitre(missing_date_html)

    extracted = extract_tuoitre_components(missing_date_html)
    assert extracted["title"] == "OpenAI ra mắt GPT-5"
    assert extracted["sapo"] == "Sapo của bài."
    assert extracted["body"] == "Đoạn một nói về AI.\nTiêu đề phụ\nĐoạn hai."
    assert "Tin liên quan ngắn" not in extracted["text"]
    assert extracted["date_published_status"] == "MISSING"
    assert extracted["published_at"] is None

    missing_title_html = """<html><head><title>Tiêu đề HTML tag không lấy</title></head><body>
    <article class="box-category-item"><a>Widget liên quan không được lấy</a></article>
    <div data-role="content"><p>Nội dung Megastory đoạn một.</p><p>Đoạn hai.</p></div>
    </body></html>"""
    with pytest.raises(ParseError, match="TUOITRE_ARTICLE_FIELDS_MISSING"):
        parse_tuoitre(missing_title_html)
    missing_title = extract_tuoitre_components(missing_title_html)
    assert missing_title["title"] == ""
    assert missing_title["sapo"] == ""
    assert missing_title["body"] == "Nội dung Megastory đoạn một.\nĐoạn hai."
    assert "Widget liên quan" not in missing_title["text"]
    assert "MISSING_TITLE" in missing_title["missing_components"]
    assert "MISSING_SAPO" in missing_title["missing_components"]

    empty_body_html = """<html><body>
    <article class="box-category-item"><a>Teaser không lấy</a></article>
    <h1 class="detail-title">Infographic AI Việt Nam</h1>
    <p class="detail-sapo">Tóm tắt đồ họa thông tin.</p>
    <div data-role="content"><figure class="VCSortableInPreviewMode"><p>Chú thích ảnh</p></figure></div>
    </body></html>"""
    empty_body = extract_tuoitre_components(empty_body_html)
    assert empty_body["title"] == "Infographic AI Việt Nam"
    assert empty_body["sapo"] == "Tóm tắt đồ họa thông tin."
    assert empty_body["body"] == ""
    assert empty_body["text"] == "Infographic AI Việt Nam\nTóm tắt đồ họa thông tin."
    assert "MISSING_BODY_CONTENT" in empty_body["missing_components"]
