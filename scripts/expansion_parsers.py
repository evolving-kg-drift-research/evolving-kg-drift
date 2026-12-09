"""Dedicated, versioned HTML parsers for Stage 4.3 expansion sources (GenK & VietNamNet).

Stdlib-only (runs identically on Windows Python 3.12 and WSL Python 3.11).
Contract:
- Concatenates [title, sapo, *body_paragraphs] with "\\n\\n" into `body_text`
  (matching src/kg_pipeline/tuoitre_parser_v2.py and src/kg_pipeline/inventory.py).
- Extracts verified `datePublished` strictly from JSON-LD NewsArticle/Article
  (NEVER uses dateModified, lastmod, or retrieved_at_real).
- Excludes related-news boxes, scripts, styles, and flags VietNamNet Premium paywalls.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
from html.parser import HTMLParser
from typing import Any

WINDOW_START = "2025-03-01"
WINDOW_END = "2026-08-31"
VNN_PREMIUM_RE = re.compile(r"-pre\d+\.html$", re.IGNORECASE)
VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img",
    "input", "link", "meta", "param", "source", "track", "wbr",
})


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


def extract_jsonld_date_published(html_text: str) -> dict[str, Any]:
    blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    found_dates: list[str] = []
    for raw in blocks:
        raw_s = raw.strip()
        if not raw_s:
            continue
        parsed_ok = False
        try:
            obj = json.loads(raw_s)
            parsed_ok = True
        except json.JSONDecodeError:
            obj = None
        if parsed_ok and obj is not None:
            stack = [obj]
            while stack:
                cur = stack.pop()
                if isinstance(cur, list):
                    stack.extend(cur)
                elif isinstance(cur, dict):
                    t = cur.get("@type")
                    t_list = t if isinstance(t, list) else [t]
                    is_article = any(
                        isinstance(x, str) and x.lower() in {"newsarticle", "article", "reportagenewsarticle"}
                        for x in t_list
                    )
                    dp = cur.get("datePublished")
                    if is_article and isinstance(dp, str) and dp.strip():
                        found_dates.append(dp.strip())
                    elif "@graph" in cur and isinstance(cur["@graph"], list):
                        stack.extend(cur["@graph"])
        else:
            # Safe fallback only when JSON-LD has unescaped control chars inside an Article block
            if re.search(r'"@type"\s*:\s*"(?:NewsArticle|Article)"', raw_s, flags=re.IGNORECASE):
                for m in re.findall(r'"datePublished"\s*:\s*"([^"]+)"', raw_s, flags=re.IGNORECASE):
                    found_dates.append(m.strip())
    if not found_dates:
        return {"status": "PUBLICATION_DATE_MISSING", "datetime_raw": None, "day": None, "in_window": False}
    dt = found_dates[0]
    day_m = re.match(r"^(\d{4}-\d{2}-\d{2})", dt)
    if not day_m:
        return {"status": "PUBLICATION_DATE_INVALID", "datetime_raw": dt, "day": None, "in_window": False}
    day = day_m.group(1)
    in_window = WINDOW_START <= day <= WINDOW_END
    return {"status": "PASS", "datetime_raw": dt, "day": day, "in_window": in_window}


class _ArticleDOMExtractor(HTMLParser):
    """Lightweight DOM extractor for title, sapo, and main content paragraphs."""

    def __init__(
        self,
        *,
        sapo_classes: tuple[str, ...],
        body_ids: tuple[str, ...],
        body_classes: tuple[str, ...],
        exclude_classes: tuple[str, ...],
        exclude_types: tuple[str, ...] = (),
        capture_div_text: bool = False,
    ) -> None:
        super().__init__(convert_charrefs=True)
        self.sapo_classes = sapo_classes
        self.body_ids = body_ids
        self.body_classes = body_classes
        self.exclude_classes = exclude_classes
        self.exclude_types = exclude_types
        self.capture_div_text = capture_div_text

        self.title_parts: list[str] = []
        self.sapo_parts: list[str] = []
        self.paragraphs: list[str] = []
        self.found_body_region = False

        self._in_h1 = False
        self._h1_done = False
        self._sapo_depth = 0
        self._sapo_done = False
        self._body_depth = 0
        self._exclude_depth = 0
        self._in_p = False
        self._cur_p: list[str] = []
        self._cur_div: list[str] = []

    def _flush_div(self) -> None:
        if self._cur_div:
            txt = _clean_text("".join(self._cur_div))
            if txt and (not self.paragraphs or self.paragraphs[-1] != txt):
                self.paragraphs.append(txt)
            self._cur_div = []

    def _has_any_class(self, cls_str: str, targets: tuple[str, ...]) -> bool:
        tokens = set(cls_str.lower().split())
        return any(t.lower() in tokens for t in targets)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in VOID_TAGS:
            if t == "br" and self.capture_div_text and self._body_depth > 0 and self._exclude_depth == 0:
                self._flush_div()
            return
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        cls = attr_map.get("class", "")
        el_id = attr_map.get("id", "")
        el_type = attr_map.get("type", "")

        if t in ("script", "style", "noscript", "svg"):
            self._exclude_depth += 1
            return
        if self._exclude_depth > 0:
            self._exclude_depth += 1
            return

        if t == "h1" and not self._h1_done:
            self._in_h1 = True
            return

        if self._sapo_depth > 0:
            self._sapo_depth += 1
            return
        if not self._sapo_done and t in ("h2", "div", "p") and self._has_any_class(cls, self.sapo_classes):
            self._sapo_depth = 1
            return

        if self._body_depth > 0:
            if (
                t == "figcaption"
                or self._has_any_class(cls, self.exclude_classes)
                or (self.exclude_types and el_type in self.exclude_types)
            ):
                self._flush_div()
                self._exclude_depth = 1
                return
            self._body_depth += 1
            if t == "p":
                self._flush_div()
                self._in_p = True
                self._cur_p = []
            elif self.capture_div_text and t in ("div", "h2", "h3", "li"):
                self._flush_div()
            return

        if t in ("div", "article", "section") and (
            el_id in self.body_ids or self._has_any_class(cls, self.body_classes)
        ):
            self._body_depth = 1
            self.found_body_region = True

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if self._exclude_depth > 0:
            self._exclude_depth -= 1
            return
        if t == "h1" and self._in_h1:
            self._in_h1 = False
            self._h1_done = True
            return
        if self._sapo_depth > 0:
            self._sapo_depth -= 1
            if self._sapo_depth == 0:
                self._sapo_done = True
            return
        if self._body_depth > 0:
            if t == "p" and self._in_p:
                txt = _clean_text("".join(self._cur_p))
                if txt and (not self.paragraphs or self.paragraphs[-1] != txt):
                    self.paragraphs.append(txt)
                self._in_p = False
                self._cur_p = []
            elif self.capture_div_text and t in ("div", "h2", "h3", "li"):
                self._flush_div()
            self._body_depth -= 1
            if self._body_depth == 0:
                self._flush_div()

    def handle_data(self, data: str) -> None:
        if self._exclude_depth > 0:
            return
        if self._in_h1:
            self.title_parts.append(data)
        elif self._sapo_depth > 0:
            self.sapo_parts.append(data)
        elif self._body_depth > 0:
            if self._in_p:
                self._cur_p.append(data)
            elif self.capture_div_text:
                self._cur_div.append(data)


def _finalize_parse(
    *,
    parser_version: str,
    url: str,
    pub: dict[str, Any],
    extractor: _ArticleDOMExtractor,
    extra_flags: list[str] | None = None,
) -> dict[str, Any]:
    title = _clean_text("".join(extractor.title_parts))
    sapo = _clean_text("".join(extractor.sapo_parts))
    paragraphs = [p for p in extractor.paragraphs if len(p) >= 20]
    body_text = "\n\n".join(part for part in [title, sapo, *paragraphs] if part)

    flags: list[str] = list(extra_flags or [])
    if not title:
        flags.append("MISSING_TITLE")
    if not sapo:
        flags.append("MISSING_SAPO")
    if not extractor.found_body_region:
        flags.append("UNVERIFIED_ARTICLE_REGION_HOLD")
    if len(body_text) < 200:
        flags.append("SHORT_BODY_LT_200_CHARS")
    if pub["status"] != "PASS":
        flags.append(pub["status"])
    elif not pub["in_window"]:
        flags.append("OUTSIDE_TIME_WINDOW")

    parser_pass = (
        pub["status"] == "PASS"
        and pub["in_window"]
        and extractor.found_body_region
        and bool(title)
        and len(paragraphs) >= 2
        and len(body_text) >= 400
        and "PREMIUM_PAYWALL_HOLD" not in flags
    )
    return {
        "parser_version": parser_version,
        "url": url,
        "title": title,
        "sapo": sapo,
        "has_title": bool(title),
        "has_sapo": bool(sapo),
        "found_body_region": extractor.found_body_region,
        "body_paragraph_count": len(paragraphs),
        "body_text_chars": len(body_text),
        "body_text": body_text,
        "publication": pub,
        "quality_flags": flags,
        "parser_pass": parser_pass,
    }


def parse_genk_v1(html_text: str, url: str) -> dict[str, Any]:
    pub = extract_jsonld_date_published(html_text)
    extractor = _ArticleDOMExtractor(
        sapo_classes=("knc-sapo", "kbwc-sapo", "sapo"),
        body_ids=("ContentDetail",),
        body_classes=("knc-content", "kbwc-content", "detail-content"),
        exclude_classes=("link-content-footer", "kbwc-relate", "VCSortableInPreviewMode"),
        exclude_types=("RelatedOneNews", "RelatedNews"),
        capture_div_text=True,
    )
    extractor.feed(html_text)
    return _finalize_parse(parser_version="genk_parser_v1", url=url, pub=pub, extractor=extractor)


def parse_vietnamnet_v1(html_text: str, url: str) -> dict[str, Any]:
    pub = extract_jsonld_date_published(html_text)
    extra = ["PREMIUM_PAYWALL_HOLD"] if VNN_PREMIUM_RE.search(url) else []
    extractor = _ArticleDOMExtractor(
        sapo_classes=("content-detail-sapo", "sm-sapo-mb-0", "sapo"),
        body_ids=("maincontent",),
        body_classes=("maincontent", "main-content", "content-detail-body"),
        exclude_classes=("ck-cms-insert-neww-group", "insert-wiki-news", "article-relate", "box-relate"),
    )
    extractor.feed(html_text)
    return _finalize_parse(
        parser_version="vietnamnet_parser_v1",
        url=url,
        pub=pub,
        extractor=extractor,
        extra_flags=extra,
    )


def parse_tuoitre_wave2_v1(html_text: str, url: str) -> dict[str, Any]:
    pub = extract_jsonld_date_published(html_text)
    extractor = _ArticleDOMExtractor(
        sapo_classes=("detail-sapo", "sapo"),
        body_ids=("main-detail-body",),
        body_classes=("detail-content", "afcbc-body", "sp-detail-content"),
        exclude_classes=("VCSortableInPreviewMode", "detail-relate", "box-relate", "list-news-relate"),
        exclude_types=("RelatedOneNews", "RelatedNews"),
    )
    extractor.feed(html_text)
    return _finalize_parse(
        parser_version="tuoitre_wave2_parser_v1",
        url=url,
        pub=pub,
        extractor=extractor,
    )


def selftest() -> None:
    genk_html = """
    <html><head>
    <script type="application/ld+json">{"@type":"NewsArticle","datePublished":"2025-07-15T10:00:00+07:00"}</script>
    </head><body>
    <h1 class="kbwc-title">OpenAI ra mắt mô hình AI mới</h1>
    <h2 class="knc-sapo">Mô hình mới cải thiện suy luận đa bước đáng kể.</h2>
    <div id="ContentDetail" class="knc-content">
      <p>Đoạn văn thứ nhất giới thiệu chi tiết về kiến trúc và năng lực của mô hình mới từ OpenAI trong năm 2025.</p>
      <div class="VCSortableInPreviewMode" type="RelatedOneNews"><img src="x.jpg"><p>Tin liên quan không được phép lọt vào body_text.</p></div>
      <p>Đoạn văn thứ hai nêu rõ kế hoạch triển khai thực tế trên nền tảng doanh nghiệp và đánh giá hiệu năng chi tiết.</p>
      <p>Đoạn văn thứ ba tổng hợp phản hồi từ cộng đồng nghiên cứu trí tuệ nhân tạo quốc tế về bước tiến mới này.</p>
    </div></body></html>
    """
    g = parse_genk_v1(genk_html, "https://genk.vn/openai-ra-mat-1234567890.chn")
    assert g["parser_pass"] is True, g
    assert g["has_title"] and g["has_sapo"]
    assert "Tin liên quan" not in g["body_text"]
    assert g["body_text"].startswith("OpenAI ra mắt mô hình AI mới\n\nMô hình mới")

    genk_div_html = """
    <html><head>
    <script type="application/ld+json">{"@type":"NewsArticle","datePublished":"2025-12-05T09:18:00+07:00"}</script>
    </head><body>
    <h1 class="kbwc-title">Meta mở rộng hạ tầng AI năm 2025</h1>
    <h2 class="knc-sapo">Meta đầu tư mạnh vào trung tâm dữ liệu trí tuệ nhân tạo.</h2>
    <div id="ContentDetail" class="knc-content">
      <div>Đoạn một viết trực tiếp trong thẻ div trình bày kế hoạch xây dựng cụm máy chủ GPU thế hệ mới của Meta.</div>
      <div>Đoạn hai tiếp tục nêu rõ các đối tác cung cấp chip và lộ trình triển khai mô hình ngôn ngữ lớn trong năm tới.</div>
      <div>Đoạn ba tổng hợp nhận định của giới phân tích về tác động tới thị trường công nghệ AI toàn cầu.</div>
    </div></body></html>
    """
    gd = parse_genk_v1(genk_div_html, "https://genk.vn/meta-ha-tang-ai-165251205084333563.chn")
    assert gd["parser_pass"] is True and gd["body_paragraph_count"] >= 3, gd

    vnn_html = """
    <html><head>
    <script type="application/ld+json">{"@type":"NewsArticle","datePublished":"2026-04-10T08:30:00+07:00"}</script>
    </head><body>
    <h1 class="content-detail-title">Viettel phát triển nền tảng AI mới</h1>
    <h2 class="content-detail-sapo">Nền tảng hỗ trợ doanh nghiệp chuyển đổi số toàn diện.</h2>
    <div id="maincontent" class="maincontent">
      <p>Đoạn một trình bày chi tiết quá trình nghiên cứu và phát triển nền tảng trí tuệ nhân tạo của tập đoàn công nghệ.</p>
      <div class="ck-cms-insert-neww-group"><p>Bài chèn liên quan cần bị loại bỏ khỏi nội dung chính.</p></div>
      <p>Đoạn hai cung cấp các số liệu triển khai thực tế tại nhiều tổ chức lớn trong nước và khu vực Đông Nam Á.</p>
      <p>Đoạn ba phân tích định hướng mở rộng hạ tầng tính toán và hợp tác quốc tế trong giai đoạn tiếp theo.</p>
    </div></body></html>
    """
    v = parse_vietnamnet_v1(vnn_html, "https://vietnamnet.vn/viettel-ai-2500001.html")
    assert v["parser_pass"] is True, v
    assert v["has_title"] and v["has_sapo"]
    assert "Bài chèn liên quan" not in v["body_text"]

    v_pre = parse_vietnamnet_v1(vnn_html, "https://vietnamnet.vn/bai-premium-pre2511333.html")
    assert "PREMIUM_PAYWALL_HOLD" in v_pre["quality_flags"]
    assert v_pre["parser_pass"] is False
    print("expansion_parsers selftest OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
