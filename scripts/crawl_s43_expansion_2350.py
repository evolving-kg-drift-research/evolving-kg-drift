"""Append-only, resumable WAL crawler for +2,350 expansion articles (GenK & VietNamNet).

Strictly obeys AGENTS.md §9.1 (No-API):
- Public sitemap.xml and public HTML GET only
- 0.5s polite delay per domain (2 parallel domain workers)
- Stratified across all 18 months (2025-03 .. 2026-08), prioritizing AI-slug URLs
- Skips VietNamNet Premium (-pre\\d+\\.html) URLs
- Writes raw HTML bytes append-only to raw_blobs/{sha256}.bin + WAL attempts.jsonl
- Never touches existing 5,147 raw blobs or tuoitre_locked (108 blocks).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime
import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from expansion_parsers import VNN_PREMIUM_RE, parse_genk_v1, parse_vietnamnet_v1

USER_AGENT = "evolving-ai-kg-research/1.0"
DELAY_SECONDS = 0.5

AI_SLUG_RE = re.compile(
    r"(?:^|-)(?:ai|tri-tue-nhan-tao|openai|chatgpt|gpt|claude|anthropic|gemini|deepseek|"
    r"grok|copilot|sora|perplexity|qwen|llama|llm|nvidia|chip-ai|robot|hoc-may|hoc-sau|"
    r"meta-ai|apple-intelligence|galaxy-ai|neural|tro-ly-ao|tao-sinh)(?:-|\.|$)",
    re.IGNORECASE,
)

MONTHS_18 = [
    (2025, 3), (2025, 4), (2025, 5), (2025, 6), (2025, 7), (2025, 8),
    (2025, 9), (2025, 10), (2025, 11), (2025, 12),
    (2026, 1), (2026, 2), (2026, 3), (2026, 4), (2026, 5), (2026, 6), (2026, 7), (2026, 8),
]


def _fetch_bytes(url: str, timeout: float = 25.0, max_retries: int = 2) -> tuple[int | None, bytes, str | None]:
    last_err: str | None = None
    for attempt in range(1, max_retries + 2):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.read(), None
        except urllib.error.HTTPError as exc:
            last_err = f"HTTP {exc.code}"
            if exc.code not in (429, 500, 502, 503, 504) or attempt > max_retries:
                return exc.code, b"", last_err
        except Exception as exc:  # noqa: BLE001
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt > max_retries:
                return None, b"", last_err
        time.sleep(min(1.5 * attempt, 5.0))
    return None, b"", last_err


def _discover_source_urls(
    *,
    source_id: str,
    sitemap_index_url: str,
    month_patterns: list[tuple[str, str]],
    target_total: int,
    skip_vnn_premium: bool = False,
) -> list[dict[str, str]]:
    status, raw, err = _fetch_bytes(sitemap_index_url)
    if status != 200:
        raise RuntimeError(f"Failed to fetch sitemap index {sitemap_index_url}: {err}")
    all_child = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", raw.decode("utf-8", errors="replace"), flags=re.IGNORECASE)
    time.sleep(DELAY_SECONDS)

    per_month_quota = max(1, (target_total + len(month_patterns) - 1) // len(month_patterns))
    selected: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for month_label, pattern in month_patterns:
        month_sitemaps = [u for u in all_child if pattern in u]
        month_ai: list[str] = []
        month_other: list[str] = []
        for sm_url in month_sitemaps:
            st, sm_raw, _ = _fetch_bytes(sm_url)
            time.sleep(DELAY_SECONDS)
            if st != 200:
                continue
            locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm_raw.decode("utf-8", errors="replace"), flags=re.IGNORECASE)
            for u in locs:
                if u in seen_urls:
                    continue
                if skip_vnn_premium and VNN_PREMIUM_RE.search(u):
                    continue
                if AI_SLUG_RE.search(u):
                    month_ai.append(u)
                else:
                    month_other.append(u)
            if len(month_ai) >= per_month_quota:
                break

        picked = 0
        for u in month_ai + month_other:
            if u in seen_urls:
                continue
            seen_urls.add(u)
            selected.append({
                "source_id": source_id,
                "target_month": month_label,
                "url": u,
                "ai_slug_matched": bool(AI_SLUG_RE.search(u)),
            })
            picked += 1
            if picked >= per_month_quota or len(selected) >= target_total:
                break
        if len(selected) >= target_total:
            break

    return selected[:target_total]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-genk", type=int, default=1350)
    parser.add_argument("--target-vnn", type=int, default=1000)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()

    ws = args.workspace
    raw_dir = ws / "raw_blobs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    discovered_path = ws / "discovered_urls.jsonl"
    attempts_path = ws / "attempts.jsonl"

    if discovered_path.is_file():
        discovered = [json.loads(line) for line in discovered_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        print(f"Resuming with existing {len(discovered)} discovered URLs from {discovered_path}", flush=True)
    else:
        genk_patterns = [(f"{y:04d}-{m:02d}", f"sitemaps-{y}-{m}-") for y, m in MONTHS_18]
        vnn_patterns = [(f"{y:04d}-{m:02d}", f"sitemap-article-{m:02d}-{y:04d}-") for y, m in MONTHS_18]
        print("Discovering GenK & VietNamNet URLs across 18 months (2025-03..2026-08)...", flush=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_genk = pool.submit(
                _discover_source_urls,
                source_id="genk_ai_tech",
                sitemap_index_url="https://genk.vn/sitemap.xml",
                month_patterns=genk_patterns,
                target_total=args.target_genk,
                skip_vnn_premium=False,
            )
            f_vnn = pool.submit(
                _discover_source_urls,
                source_id="vietnamnet_congnghe",
                sitemap_index_url="https://vietnamnet.vn/sitemap.xml",
                month_patterns=vnn_patterns,
                target_total=args.target_vnn,
                skip_vnn_premium=True,
            )
            genk_urls = f_genk.result()
            vnn_urls = f_vnn.result()
        discovered = genk_urls + vnn_urls
        discovered_path.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in discovered) + "\n",
            encoding="utf-8",
        )
        print(
            f"Discovered {len(discovered)} URLs (genk={len(genk_urls)}, vnn={len(vnn_urls)}, "
            f"ai_slug={sum(1 for r in discovered if r['ai_slug_matched'])})",
            flush=True,
        )

    done_urls: set[str] = set()
    if attempts_path.is_file():
        for line in attempts_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("http_status") == 200:
                done_urls.add(rec["url"])

    by_source: dict[str, list[dict[str, Any]]] = {"genk_ai_tech": [], "vietnamnet_congnghe": []}
    for item in discovered:
        if item["url"] not in done_urls:
            by_source.setdefault(item["source_id"], []).append(item)

    lock = threading.Lock()
    stats = {"fetched": 0, "http_200": 0, "parser_pass": 0, "in_window": 0, "errors": 0}

    def _worker(source_id: str, items: list[dict[str, Any]]) -> None:
        parser_fn = parse_genk_v1 if source_id == "genk_ai_tech" else parse_vietnamnet_v1
        for item in items:
            url = item["url"]
            attempt_id = f"att_{uuid.uuid4().hex[:16]}"
            retrieved_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
            status, raw_bytes, err = _fetch_bytes(url)
            raw_sha = hashlib.sha256(raw_bytes).hexdigest() if raw_bytes else None
            if status == 200 and raw_sha:
                blob_path = raw_dir / f"{raw_sha}.bin"
                if not blob_path.exists():
                    blob_path.write_bytes(raw_bytes)
                parsed = parser_fn(raw_bytes.decode("utf-8", errors="replace"), url)
                body_sha = hashlib.sha256(parsed["body_text"].encode("utf-8")).hexdigest()
                pub_day = (parsed.get("publication") or {}).get("day")
                in_win = bool((parsed.get("publication") or {}).get("in_window"))
                p_pass = bool(parsed.get("parser_pass"))
                flags = parsed.get("quality_flags") or []
            else:
                body_sha, pub_day, in_win, p_pass, flags = None, None, False, False, ["FETCH_FAILED"]

            rec = {
                "attempt_id": attempt_id,
                "source_id": source_id,
                "target_month": item.get("target_month"),
                "url": url,
                "retrieved_at_real": retrieved_at,
                "http_status": status,
                "error": err,
                "raw_bytes": len(raw_bytes),
                "raw_blob_sha256": raw_sha,
                "body_text_sha256": body_sha,
                "pub_day": pub_day,
                "in_window": in_win,
                "parser_pass": p_pass,
                "quality_flags": flags,
            }
            with lock:
                with attempts_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                stats["fetched"] += 1
                if status == 200:
                    stats["http_200"] += 1
                else:
                    stats["errors"] += 1
                if p_pass:
                    stats["parser_pass"] += 1
                if in_win:
                    stats["in_window"] += 1
                if stats["fetched"] % 100 == 0:
                    print(f"Progress: {stats}", flush=True)
            time.sleep(DELAY_SECONDS)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = [pool.submit(_worker, sid, items) for sid, items in by_source.items() if items]
        for f in futs:
            f.result()

    summary = {
        "completed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "workspace": str(ws),
        "discovered_total": len(discovered),
        "already_done_before_run": len(done_urls),
        "run_stats": stats,
    }
    (ws / "crawl_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("CRAWL COMPLETE:", json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
