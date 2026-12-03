"""Tuoi Tre article parser v3: adds explicit eMagazine/longform container support.

Preserves tuoitre_parser_v2 untouched for historical reproducibility.
Recognizes ``div.detail-content.contentOuter.sp-detail-content`` by layout rule,
keeps missing title/sapo transparent (never fabricated), and strips non-article noise.
"""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from .tuoitre_parser_v2 import _NOISE_CLASS, _clean, extract_tuoitre_components

PARSER_VERSION = "tuoitre_parser_v3"
EMAGAZINE_SELECTOR = "div.detail-content.contentOuter.sp-detail-content"


def extract_tuoitre_components_v3(html: str) -> dict[str, Any]:
    """Extract Tuoi Tre components with explicit eMagazine/longform layout verification."""
    base = extract_tuoitre_components(html)
    soup = BeautifulSoup(html, "html.parser")
    emag = soup.select_one(EMAGAZINE_SELECTOR)
    if emag is None:
        return {
            **base,
            "parser_version": PARSER_VERSION,
            "layout_kind": "standard_detail",
            "article_region_verified": bool(base["has_title"] and base["has_content_node"] and base["has_body"]),
        }

    for node in emag.find_all(class_=_NOISE_CLASS):
        node.decompose()
    paragraphs = [_clean(p.get_text(" ")) for p in emag.find_all(["p", "h2", "h3"])]
    body = "\n".join(p for p in paragraphs if p)
    title_text = base["title"]
    sapo = base["sapo"]
    text = "\n".join(part for part in (title_text, sapo, body) if part)

    missing_components: list[str] = []
    if not title_text:
        missing_components.append("MISSING_TITLE")
    if not sapo:
        missing_components.append("MISSING_SAPO")
    if not body:
        missing_components.append("MISSING_BODY_CONTENT")

    return {
        **base,
        "parser_version": PARSER_VERSION,
        "layout_kind": "emagazine_sp_detail_content",
        "body": body,
        "text": text,
        "has_content_node": True,
        "has_body": bool(body),
        "missing_components": missing_components,
        "article_region_verified": bool(body),
    }
