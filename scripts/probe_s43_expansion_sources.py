"""Read-only public HTTP probe for Stage 4.3 expansion sources (GenK & VietNamNet).

Strictly obeys AGENTS.md §9.1 (No-API): public robots.txt, sitemap.xml, and public HTML only.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

USER_AGENT = "evolving-ai-kg-research/1.0"
DELAY_SECONDS = 0.5

TARGETS = [
    {
        "source_id": "genk_ai_tech",
        "domain": "genk.vn",
        "robots_url": "https://genk.vn/robots.txt",
        "fallback_sitemap": "https://genk.vn/sitemap.xml",
        "section_urls": ["https://genk.vn/ai.chn", "https://genk.vn/tin-ict.chn"],
        "article_regex": r"https://genk\.vn/[a-z0-9-]+-\d{10,20}\.chn",
    },
    {
        "source_id": "vietnamnet_congnghe",
        "domain": "vietnamnet.vn",
        "robots_url": "https://vietnamnet.vn/robots.txt",
        "fallback_sitemap": "https://vietnamnet.vn/sitemap.xml",
        "section_urls": ["https://vietnamnet.vn/thong-tin-truyen-thong/cong-nghe", "https://vietnamnet.vn/cong-nghe"],
        "article_regex": r"https://vietnamnet\.vn/[a-z0-9-]+-\d{6,10}\.html",
    },
]


def _fetch(url: str, timeout: float = 20.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            text = raw.decode("utf-8", errors="replace")
            return {
                "url": url,
                "final_url": resp.geturl(),
                "status": resp.status,
                "content_type": resp.headers.get("Content-Type", ""),
                "bytes": len(raw),
                "text": text,
                "error": None,
            }
    except urllib.error.HTTPError as exc:
        return {
            "url": url,
            "final_url": url,
            "status": exc.code,
            "content_type": "",
            "bytes": 0,
            "text": "",
            "error": f"HTTP {exc.code}: {exc.reason}",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "url": url,
            "final_url": url,
            "status": None,
            "content_type": "",
            "bytes": 0,
            "text": "",
            "error": f"{type(exc).__name__}: {exc}",
        }


def _inspect_article_html(html: str) -> dict[str, Any]:
    jsonld_blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    date_published_matches = re.findall(
        r'"datePublished"\s*:\s*"([^"]+)"', "\n".join(jsonld_blocks), flags=re.IGNORECASE
    )
    meta_pub = re.findall(
        r'<meta[^>]+(?:property|name)=["\'](?:article:published_time|pubdate|dcterms\.created)["\'][^>]+content=["\']([^"\']+)["\']',
        html,
        flags=re.IGNORECASE,
    )
    h1_match = re.search(r"<h1[^>]*>(.*?)</h1>", html, flags=re.IGNORECASE | re.DOTALL)
    p_tags = re.findall(r"<p[^>]*>(.*?)</p>", html, flags=re.IGNORECASE | re.DOTALL)
    p_clean = [re.sub(r"<[^>]+>", "", p).strip() for p in p_tags]
    p_nonempty = [p for p in p_clean if len(p) >= 40]
    return {
        "jsonld_count": len(jsonld_blocks),
        "jsonld_date_published": date_published_matches[:3],
        "meta_published_time": meta_pub[:3],
        "has_h1": h1_match is not None,
        "h1_preview": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", h1_match.group(1))).strip()[:100]
        if h1_match
        else None,
        "long_paragraph_count": len(p_nonempty),
        "approx_body_chars": sum(len(p) for p in p_nonempty),
    }


def probe_source(cfg: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "source_id": cfg["source_id"],
        "domain": cfg["domain"],
        "robots": {},
        "sitemaps": [],
        "sections": [],
        "sample_articles": [],
    }
    robots_resp = _fetch(cfg["robots_url"])
    sitemap_urls = re.findall(r"(?im)^Sitemap:\s*(\S+)", robots_resp["text"])
    disallow_lines = re.findall(r"(?im)^Disallow:\s*(.+)$", robots_resp["text"])
    out["robots"] = {
        "status": robots_resp["status"],
        "error": robots_resp["error"],
        "sitemap_urls": sitemap_urls[:10],
        "disallow_count": len(disallow_lines),
        "disallow_sample": [d.strip() for d in disallow_lines[:10]],
    }
    time.sleep(DELAY_SECONDS)

    sm_url = sitemap_urls[0] if sitemap_urls else cfg["fallback_sitemap"]
    sm_resp = _fetch(sm_url)
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm_resp["text"], flags=re.IGNORECASE)
    out["sitemaps"].append({
        "url": sm_url,
        "status": sm_resp["status"],
        "error": sm_resp["error"],
        "loc_count": len(locs),
        "loc_sample": locs[:15],
        "has_2025_or_2026_locs": any(("2025" in u or "2026" in u) for u in locs),
    })
    time.sleep(DELAY_SECONDS)

    discovered_articles: list[str] = []
    for sec_url in cfg["section_urls"]:
        sec_resp = _fetch(sec_url)
        found = []
        if sec_resp["status"] == 200:
            raw_links = re.findall(r'href=["\']([^"\']+)["\']', sec_resp["text"], flags=re.IGNORECASE)
            for link in raw_links:
                full = urllib.parse.urljoin(sec_resp["final_url"], link)
                if re.fullmatch(cfg["article_regex"], full) and full not in found:
                    found.append(full)
        out["sections"].append({
            "url": sec_url,
            "final_url": sec_resp["final_url"],
            "status": sec_resp["status"],
            "error": sec_resp["error"],
            "matched_article_links": len(found),
            "sample_links": found[:5],
        })
        for u in found:
            if u not in discovered_articles:
                discovered_articles.append(u)
        time.sleep(DELAY_SECONDS)

    for art_url in discovered_articles[:3]:
        art_resp = _fetch(art_url)
        info = _inspect_article_html(art_resp["text"]) if art_resp["status"] == 200 else {}
        out["sample_articles"].append({
            "url": art_url,
            "status": art_resp["status"],
            "error": art_resp["error"],
            "bytes": art_resp["bytes"],
            **info,
        })
        time.sleep(DELAY_SECONDS)

    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = [probe_source(cfg) for cfg in TARGETS]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"sources": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote probe report to {args.out}")
    for src in results:
        print(
            f"- {src['domain']}: robots={src['robots']['status']} "
            f"sitemaps={len(src['robots']['sitemap_urls'])} "
            f"samples={len(src['sample_articles'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
