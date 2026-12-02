"""Tuoi Tre article parser v2 and keyword domain rule (X1 pilot, candidate).

Parser v1 used the selector ``article`` and captured a related-news teaser (45-85 chars, finding F12).
v2 reads the publisher's own article fields: headline, sapo and the paragraphs of the content block.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from bs4 import BeautifulSoup

PARSER_VERSION = "tuoitre_parser_v2"
# Boxes inside the content block that are not article text: photos/videos/related-news/author/reaction widgets.
_NOISE_CLASS = re.compile(r"VCSortableInPreviewMode|relatedbox|PhotoCMS_Caption|box-author|reactdetail|readmore")
_CASE_SENSITIVE = frozenset({"AI", "LLM"})
_SPACES = re.compile(r"\s+")


class ParseError(ValueError):
    """The page lacks a required article field; the page is excluded, never defaulted."""


def _clean(text: str) -> str:
    return _SPACES.sub(" ", text).strip()


def extract_tuoitre_components(html: str) -> dict[str, Any]:
    """Extract headline, sapo, body, and JSON-LD datePublished status without dropping missing-date or edge articles."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one("h1.detail-title")
    sapo_node = soup.select_one("p.detail-sapo, h2.detail-sapo")
    content = soup.select_one('div[data-role="content"]')

    published: str | None = None
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and isinstance(item.get("datePublished"), str):
                published = item["datePublished"]
                break
        if published:
            break

    if not published:
        date_status = "MISSING"
    else:
        try:
            date_status = "NO_TIMEZONE" if datetime.fromisoformat(published).utcoffset() is None else "VALID"
        except ValueError:
            date_status = "INVALID"

    body = ""
    if content is not None:
        for node in content.find_all(class_=_NOISE_CLASS):
            node.decompose()
        paragraphs = [_clean(p.get_text(" ")) for p in content.find_all(["p", "h2", "h3"])]
        body = "\n".join(p for p in paragraphs if p)

    title_text = _clean(title.get_text(" ")) if title is not None else ""
    sapo = _clean(sapo_node.get_text(" ")) if sapo_node is not None else ""
    text = "\n".join(part for part in (title_text, sapo, body) if part)

    missing_components: list[str] = []
    if not title_text:
        missing_components.append("MISSING_TITLE")
    if not sapo:
        missing_components.append("MISSING_SAPO")
    if content is None:
        missing_components.append("MISSING_CONTENT_NODE")
    elif not body:
        missing_components.append("MISSING_BODY_CONTENT")

    return {
        "title": title_text,
        "sapo": sapo,
        "body": body,
        "text": text,
        "published_at": published,
        "date_published_status": date_status,
        "has_title": bool(title_text),
        "has_sapo": bool(sapo),
        "has_content_node": content is not None,
        "has_body": bool(body),
        "missing_components": missing_components,
    }


def parse_tuoitre(html: str) -> dict[str, str]:
    """Return title, sapo, body, text (title + sapo + body) and published_at (ISO with offset)."""
    parts = extract_tuoitre_components(html)
    if not parts["has_title"] or not parts["has_content_node"]:
        raise ParseError("TUOITRE_ARTICLE_FIELDS_MISSING")
    date_status = parts["date_published_status"]
    if date_status == "MISSING":
        raise ParseError("TUOITRE_DATE_PUBLISHED_MISSING")
    if date_status == "NO_TIMEZONE":
        raise ParseError("TUOITRE_DATE_PUBLISHED_NO_TIMEZONE")
    published = str(parts["published_at"])
    datetime.fromisoformat(published)
    return {
        "title": str(parts["title"]),
        "sapo": str(parts["sapo"]),
        "body": str(parts["body"]),
        "text": str(parts["text"]),
        "published_at": published,
    }


def matches_domain_keywords(text: str, keywords: Iterable[str]) -> list[str]:
    """Keywords of filter_policy_v1 found as whole words; AI/LLM are case-sensitive (avoid 'ai' = 'who')."""
    hits = []
    for keyword in keywords:
        flags = 0 if keyword in _CASE_SENSITIVE else re.IGNORECASE
        if re.search(r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", text, flags):
            hits.append(keyword)
    return hits
