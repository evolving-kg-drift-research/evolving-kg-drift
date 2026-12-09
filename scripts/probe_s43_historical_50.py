"""Historical 2025-2026 sitemap probe & 50-article parser smoke test for GenK & VietNamNet.

Strictly obeys AGENTS.md §9.1 (No-API): public sitemap.xml and public HTML only, 0.5s delay per domain.
Tests title + sapo + body concatenation contract and JSON-LD datePublished in 2025-03-01..2026-08-31.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

USER_AGENT = "evolving-ai-kg-research/1.0"
DELAY_SECONDS = 0.5

AI_SLUG_RE = re.compile(
    r"(?:^|-)(?:ai|tri-tue-nhan-tao|openai|chatgpt|gpt|claude|anthropic|gemini|deepseek|"
    r"grok|copilot|sora|perplexity|qwen|llama|llm|nvidia|chip-ai|robot|hoc-may|hoc-sau)(?:-|\.|$)",
    re.IGNORECASE,
)

GENK_SLICES = ["2025-04", "2025-08", "2025-12", "2026-04", "2026-07"]
VNN_SLICES = ["04-2025", "08-2025", "12-2025", "04-2026", "07-2026"]


def _fetch(url: str, timeout: float = 20.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return {
                "url": url,
                "final_url": resp.geturl(),
                "status": resp.status,
                "bytes": len(raw),
                "text": raw.decode("utf-8", errors="replace"),
                "error": None,
            }
    except urllib.error.HTTPError as exc:
        return {"url": url, "final_url": url, "status": exc.code, "bytes": 0, "text": "", "error": f"HTTP {exc.code}"}
    except Exception as exc:  # noqa: BLE001
        return {"url": url, "final_url": url, "status": None, "bytes": 0, "text": "", "error": f"{type(exc).__name__}: {exc}"}


def _strip_tags(s: str) -> str:
    s = re.sub(r"<script[^>]*>.*?</script>", " ", s, flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r"<style[^>]*>.*?</style>", " ", s, flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html_lib.unescape(s)).strip()


def _parse_article(html_text: str) -> dict[str, Any]:
    jsonld_blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    pub_dates = re.findall(r'"datePublished"\s*:\s*"([^"]+)"', "\n".join(jsonld_blocks), flags=re.IGNORECASE)
    pub_day = pub_dates[0][:10] if pub_dates else None
    in_window = bool(pub_day and "2025-03-01" <= pub_day <= "2026-08-31")

    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", html_text, flags=re.IGNORECASE | re.DOTALL)
    title = _strip_tags(h1_m.group(1)) if h1_m else ""

    sapo_m = re.search(
        r'<h2[^>]+class=["\'][^"\']*(?:sapo|lead|knc-sapo|content-detail-sapo)[^"\']*["\'][^>]*>(.*?)</h2>',
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    sapo = _strip_tags(sapo_m.group(1)) if sapo_m else ""

    p_clean = [_strip_tags(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", html_text, flags=re.IGNORECASE | re.DOTALL)]
    p_long = [p for p in p_clean if len(p) >= 40]
    body_text = "\n\n".join(part for part in [title, sapo, *p_long] if part)

    return {
        "has_title": bool(title),
        "has_sapo": bool(sapo),
        "jsonld_date_published": pub_dates[0] if pub_dates else None,
        "pub_day": pub_day,
        "in_window_2025_03_to_2026_08": in_window,
        "long_paragraph_count": len(p_long),
        "body_text_chars": len(body_text),
        "parser_pass": bool(title and in_window and len(p_long) >= 3 and len(body_text) >= 400),
    }


def probe_vietnamnet_narrow_sections() -> dict[str, Any]:
    cat_resp = _fetch("https://vietnamnet.vn/sitemap-categories.xml")
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", cat_resp["text"], flags=re.IGNORECASE)
    tech_cats = [
        u
        for u in locs
        if any(k in u.lower() for k in ("cong-nghe", "chuyen-doi-so", "tri-tue-nhan-tao", "/ai", "khoa-hoc"))
    ]
    time.sleep(DELAY_SECONDS)
    checks = []
    for url in [
        "https://vietnamnet.vn/cong-nghe/ai",
        "https://vietnamnet.vn/cong-nghe/chuyen-doi-so",
        "https://vietnamnet.vn/cong-nghe/tri-tue-nhan-tao",
        "https://vietnamnet.vn/thong-tin-truyen-thong/cong-nghe",
    ]:
        r = _fetch(url)
        checks.append({"url": url, "final_url": r["final_url"], "status": r["status"], "error": r["error"]})
        time.sleep(DELAY_SECONDS)
    return {
        "sitemap_categories_status": cat_resp["status"],
        "tech_ai_category_urls": tech_cats[:25],
        "narrow_section_checks": checks,
    }


def sample_from_sitemaps(
    sitemap_index_url: str,
    slices: list[str],
    per_slice: int = 5,
    prefer_ai_slug: bool = True,
) -> dict[str, Any]:
    idx = _fetch(sitemap_index_url)
    all_child = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", idx["text"], flags=re.IGNORECASE)
    time.sleep(DELAY_SECONDS)

    articles_out: list[dict[str, Any]] = []
    slice_summary: list[dict[str, Any]] = []

    for sl in slices:
        matching_sitemaps = [u for u in all_child if sl in u]
        chosen_sm = matching_sitemaps[0] if matching_sitemaps else None
        if not chosen_sm:
            slice_summary.append({"slice": sl, "sitemap": None, "sampled": 0})
            continue
        sm_resp = _fetch(chosen_sm)
        urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm_resp["text"], flags=re.IGNORECASE)
        ai_urls = [u for u in urls if AI_SLUG_RE.search(u)]
        selected = (ai_urls[:per_slice] if (prefer_ai_slug and len(ai_urls) >= per_slice) else (ai_urls + urls)[:per_slice])
        # deduplicate preserving order
        deduped: list[str] = []
        for u in selected:
            if u not in deduped:
                deduped.append(u)
        selected = deduped[:per_slice]
        slice_summary.append({
            "slice": sl,
            "sitemap": chosen_sm,
            "total_urls_in_sitemap": len(urls),
            "ai_slug_urls_in_sitemap": len(ai_urls),
            "sampled": len(selected),
        })
        time.sleep(DELAY_SECONDS)

        for art_url in selected:
            r = _fetch(art_url)
            parsed = _parse_article(r["text"]) if r["status"] == 200 else {"parser_pass": False}
            articles_out.append({
                "slice": sl,
                "url": art_url,
                "status": r["status"],
                "error": r["error"],
                **parsed,
            })
            time.sleep(DELAY_SECONDS)

    passed = sum(1 for a in articles_out if a.get("parser_pass"))
    in_win = sum(1 for a in articles_out if a.get("in_window_2025_03_to_2026_08"))
    return {
        "sitemap_index_url": sitemap_index_url,
        "slice_summary": slice_summary,
        "sampled_count": len(articles_out),
        "http_200_count": sum(1 for a in articles_out if a.get("status") == 200),
        "in_window_count": in_win,
        "parser_pass_count": passed,
        "articles": articles_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    vnn_sections = probe_vietnamnet_narrow_sections()
    genk_25 = sample_from_sitemaps("https://genk.vn/sitemap.xml", GENK_SLICES, per_slice=5, prefer_ai_slug=True)
    vnn_25 = sample_from_sitemaps("https://vietnamnet.vn/sitemap.xml", VNN_SLICES, per_slice=5, prefer_ai_slug=True)

    report = {
        "vietnamnet_narrow_sections": vnn_sections,
        "genk_historical_25": genk_25,
        "vietnamnet_historical_25": vnn_25,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {args.out}")
    print(f"- GenK 25: http200={genk_25['http_200_count']}/25 in_window={genk_25['in_window_count']}/25 pass={genk_25['parser_pass_count']}/25")
    print(f"- VietNamNet 25: http200={vnn_25['http_200_count']}/25 in_window={vnn_25['in_window_count']}/25 pass={vnn_25['parser_pass_count']}/25")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
