"""50-article historical smoke test (25 GenK + 25 VietNamNet) for genk_parser_v1 & vietnamnet_parser_v1.

Strictly obeys AGENTS.md §9.1 (No-API): public sitemap.xml and public HTML GET only, 0.5s delay/domain.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from expansion_parsers import VNN_PREMIUM_RE, parse_genk_v1, parse_vietnamnet_v1

USER_AGENT = "evolving-ai-kg-research/1.0"
DELAY_SECONDS = 0.5

AI_SLUG_RE = re.compile(
    r"(?:^|-)(?:ai|tri-tue-nhan-tao|openai|chatgpt|gpt|claude|anthropic|gemini|deepseek|"
    r"grok|copilot|sora|perplexity|qwen|llama|llm|nvidia|chip-ai|robot|hoc-may|hoc-sau)(?:-|\.|$)",
    re.IGNORECASE,
)

# GenK uses non-zero-padded months for 1..9 (e.g. sitemaps-2025-4-1-5.xml)
GENK_SLICES = ["sitemaps-2025-4-", "sitemaps-2025-8-", "sitemaps-2025-12-", "sitemaps-2026-4-", "sitemaps-2026-7-"]
VNN_SLICES = ["04-2025", "08-2025", "12-2025", "04-2026", "07-2026"]


def _fetch(url: str, timeout: float = 20.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return {"url": url, "status": resp.status, "text": raw.decode("utf-8", errors="replace"), "error": None}
    except urllib.error.HTTPError as exc:
        return {"url": url, "status": exc.code, "text": "", "error": f"HTTP {exc.code}"}
    except Exception as exc:  # noqa: BLE001
        return {"url": url, "status": None, "text": "", "error": f"{type(exc).__name__}: {exc}"}


def run_source_smoke(
    *,
    sitemap_index_url: str,
    slices: list[str],
    parser_fn: Any,
    skip_vnn_premium: bool = False,
    per_slice: int = 5,
) -> dict[str, Any]:
    idx = _fetch(sitemap_index_url)
    all_child = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", idx["text"], flags=re.IGNORECASE)
    time.sleep(DELAY_SECONDS)

    articles_out: list[dict[str, Any]] = []
    slice_summary: list[dict[str, Any]] = []
    skipped_premium = 0

    for sl in slices:
        matches = [u for u in all_child if sl in u]
        chosen_sm = matches[0] if matches else None
        if not chosen_sm:
            slice_summary.append({"slice": sl, "sitemap": None, "sampled": 0})
            continue
        sm_resp = _fetch(chosen_sm)
        urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm_resp["text"], flags=re.IGNORECASE)
        if skip_vnn_premium:
            non_pre = []
            for u in urls:
                if VNN_PREMIUM_RE.search(u):
                    skipped_premium += 1
                else:
                    non_pre.append(u)
            urls = non_pre
        ai_urls = [u for u in urls if AI_SLUG_RE.search(u)]
        selected: list[str] = []
        for u in ai_urls + urls:
            if u not in selected:
                selected.append(u)
            if len(selected) >= per_slice:
                break
        slice_summary.append({
            "slice": sl,
            "sitemap": chosen_sm,
            "total_urls": len(urls),
            "ai_slug_urls": len(ai_urls),
            "sampled": len(selected),
        })
        time.sleep(DELAY_SECONDS)

        for art_url in selected:
            r = _fetch(art_url)
            if r["status"] == 200:
                parsed = parser_fn(r["text"], art_url)
                parsed.pop("body_text", None)
            else:
                parsed = {"url": art_url, "parser_pass": False, "quality_flags": ["FETCH_FAILED"]}
            articles_out.append({"slice": sl, "status": r["status"], "error": r["error"], **parsed})
            time.sleep(DELAY_SECONDS)

    return {
        "sitemap_index_url": sitemap_index_url,
        "skipped_premium_urls": skipped_premium,
        "slice_summary": slice_summary,
        "sampled_count": len(articles_out),
        "http_200_count": sum(1 for a in articles_out if a.get("status") == 200),
        "has_title_count": sum(1 for a in articles_out if a.get("has_title")),
        "has_sapo_count": sum(1 for a in articles_out if a.get("has_sapo")),
        "in_window_count": sum(1 for a in articles_out if (a.get("publication") or {}).get("in_window")),
        "parser_pass_count": sum(1 for a in articles_out if a.get("parser_pass")),
        "articles": articles_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    genk = run_source_smoke(
        sitemap_index_url="https://genk.vn/sitemap.xml",
        slices=GENK_SLICES,
        parser_fn=parse_genk_v1,
        skip_vnn_premium=False,
        per_slice=5,
    )
    vnn = run_source_smoke(
        sitemap_index_url="https://vietnamnet.vn/sitemap.xml",
        slices=VNN_SLICES,
        parser_fn=parse_vietnamnet_v1,
        skip_vnn_premium=True,
        per_slice=5,
    )
    report = {"genk_parser_v1_25": genk, "vietnamnet_parser_v1_25": vnn}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {args.out}")
    print(
        f"- genk_parser_v1: pass={genk['parser_pass_count']}/{genk['sampled_count']} "
        f"(title={genk['has_title_count']}, sapo={genk['has_sapo_count']}, in_window={genk['in_window_count']})"
    )
    print(
        f"- vietnamnet_parser_v1: pass={vnn['parser_pass_count']}/{vnn['sampled_count']} "
        f"(title={vnn['has_title_count']}, sapo={vnn['has_sapo_count']}, in_window={vnn['in_window_count']}, "
        f"skipped_pre={vnn['skipped_premium_urls']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
