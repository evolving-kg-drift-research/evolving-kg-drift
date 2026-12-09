"""Wave 2 append-only, resumable WAL crawler (+1,000 GenK + 500 VietNamNet + 500 Tuoi Tre).

Strictly obeys AGENTS.md §8.2 & §9.1:
- NEVER touches data/discovery/pilot/ (tuoitre_locked 108 blocks) or prior workspaces
- Public sitemap.xml and public HTML GET only, 0.5s polite delay per domain (3 parallel domain workers)
- Excludes ALL previously collected URLs (Wave 1 + prior Stage 4.5 eligible URLs)
- Stratified across all 18 months (2025-03 .. 2026-08), prioritizing AI-slug URLs.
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

from expansion_parsers import (
    VNN_PREMIUM_RE,
    parse_genk_v1,
    parse_tuoitre_wave2_v1,
    parse_vietnamnet_v1,
)

ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "evolving-ai-kg-research/1.0"
DELAY_SECONDS = 0.5

AI_SLUG_RE = re.compile(
    r"(?:^|-)(?:ai|tri-tue-nhan-tao|openai|chatgpt|gpt|claude|anthropic|gemini|deepseek|"
    r"grok|copilot|sora|perplexity|qwen|llama|llm|nvidia|chip-ai|robot|hoc-may|hoc-sau|"
    r"meta-ai|apple-intelligence|galaxy-ai|neural|tro-ly-ao|tao-sinh|cong-nghe|ban-dan|chip)(?:-|\.|$)",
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


def _load_excluded_urls() -> set[str]:
    excluded: set[str] = set()
    wave1 = ROOT / "outputs/s43_expansion_20261207/workspace/discovered_urls.jsonl"
    if wave1.is_file():
        for line in wave1.read_text(encoding="utf-8").splitlines():
            if line.strip():
                excluded.add(json.loads(line)["url"])
    old_q = ROOT / "docs/audit/M1-S46-HANDOFF-V3-02/review_queue_v3_02_eligible.jsonl"
    if old_q.is_file():
        for line in old_q.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            for u in r.get("urls") or []:
                if isinstance(u, str):
                    excluded.add(u)
            if isinstance(r.get("url"), str):
                excluded.add(r["url"])
    return excluded


def _discover_source_urls(
    *,
    source_id: str,
    sitemap_index_url: str,
    month_patterns: list[tuple[str, list[str]]],
    target_total: int,
    excluded_urls: set[str],
    skip_vnn_premium: bool = False,
) -> list[dict[str, Any]]:
    status, raw, err = _fetch_bytes(sitemap_index_url)
    if status != 200:
        print(f"WARN: Failed sitemap index {sitemap_index_url}: {err}", flush=True)
        return []
    all_child = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", raw.decode("utf-8", errors="replace"), flags=re.IGNORECASE)
    time.sleep(DELAY_SECONDS)

    per_month_quota = max(1, (target_total + len(month_patterns) - 1) // len(month_patterns))
    selected: list[dict[str, Any]] = []
    seen_urls: set[str] = set(excluded_urls)

    for month_label, patterns in month_patterns:
        month_sitemaps = [u for u in all_child if any(pat in u for pat in patterns)]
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
    parser.add_argument("--target-genk", type=int, default=1000)
    parser.add_argument("--target-vnn", type=int, default=500)
    parser.add_argument("--target-tuoitre", type=int, default=500)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()

    ws = args.workspace
    raw_dir = ws / "raw_blobs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    discovered_path = ws / "discovered_urls.jsonl"
    attempts_path = ws / "attempts.jsonl"

    if discovered_path.is_file():
        discovered = [json.loads(line) for line in discovered_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        print(f"Resuming Wave 2 with existing {len(discovered)} URLs from {discovered_path}", flush=True)
    else:
        excluded = _load_excluded_urls()
        print(f"Loaded {len(excluded)} excluded prior URLs. Discovering Wave 2 URLs across 3 domains...", flush=True)
        genk_pats = [(f"{y:04d}-{m:02d}", [f"sitemaps-{y}-{m}-"]) for y, m in MONTHS_18]
        vnn_pats = [(f"{y:04d}-{m:02d}", [f"sitemap-article-{m:02d}-{y:04d}-"]) for y, m in MONTHS_18]
        tt_pats = [(f"{y:04d}-{m:02d}", [f"sitemaps-{y}-{m}-", f"sitemaps-{y}-{m:02d}-", f"{y}-{m:02d}"]) for y, m in MONTHS_18]

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_genk = pool.submit(
                _discover_source_urls,
                source_id="genk_ai_tech",
                sitemap_index_url="https://genk.vn/sitemap.xml",
                month_patterns=genk_pats,
                target_total=args.target_genk,
                excluded_urls=excluded,
                skip_vnn_premium=False,
            )
            f_vnn = pool.submit(
                _discover_source_urls,
                source_id="vietnamnet_congnghe",
                sitemap_index_url="https://vietnamnet.vn/sitemap.xml",
                month_patterns=vnn_pats,
                target_total=args.target_vnn,
                excluded_urls=excluded,
                skip_vnn_premium=True,
            )
            f_tt = pool.submit(
                _discover_source_urls,
                source_id="tuoitre_congnghe",
                sitemap_index_url="https://tuoitre.vn/sitemap.xml",
                month_patterns=tt_pats,
                target_total=args.target_tuoitre,
                excluded_urls=excluded,
                skip_vnn_premium=False,
            )
            genk_u = f_genk.result()
            vnn_u = f_vnn.result()
            tt_u = f_tt.result()

        discovered = genk_u + vnn_u + tt_u
        discovered_path.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in discovered) + "\n",
            encoding="utf-8",
        )
        print(
            f"Discovered Wave 2: total={len(discovered)} (genk={len(genk_u)}, vnn={len(vnn_u)}, tuoitre={len(tt_u)}, "
            f"ai_slug={sum(1 for r in discovered if r['ai_slug_matched'])})",
            flush=True,
        )

    done_urls: set[str] = set()
    if attempts_path.is_file():
        for line in attempts_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if rec.get("http_status") == 200:
                    done_urls.add(rec["url"])

    by_source: dict[str, list[dict[str, Any]]] = {
        "genk_ai_tech": [],
        "vietnamnet_congnghe": [],
        "tuoitre_congnghe": [],
    }
    for item in discovered:
        if item["url"] not in done_urls:
            by_source.setdefault(item["source_id"], []).append(item)

    lock = threading.Lock()
    stats = {"fetched": 0, "http_200": 0, "parser_pass": 0, "in_window": 0, "errors": 0}

    def _worker(source_id: str, items: list[dict[str, Any]]) -> None:
        parser_map = {
            "genk_ai_tech": parse_genk_v1,
            "vietnamnet_congnghe": parse_vietnamnet_v1,
            "tuoitre_congnghe": parse_tuoitre_wave2_v1,
        }
        parser_fn = parser_map[source_id]
        for item in items:
            url = item["url"]
            attempt_id = f"att_w2_{uuid.uuid4().hex[:14]}"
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
                    print(f"Wave 2 Progress: {stats}", flush=True)
            time.sleep(DELAY_SECONDS)

    with ThreadPoolExecutor(max_workers=3) as pool:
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
    print("WAVE 2 CRAWL COMPLETE:", json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
