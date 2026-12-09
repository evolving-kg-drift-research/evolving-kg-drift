"""Build deterministic v4 story_group_id clusters, isolate X1 overlaps, and emit frame.parquet.

Read-only on Stage 4.4 raw HTML, v3.1 tables, v4 Dev Inventory, and locked X1 sample.
Does NOT modify raw data, Stage 4.3, v3.x tables, protocol, or locked X1 artifacts.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from bs4 import BeautifulSoup
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import canonical_json, get_git_info, sha256_file, sha256_text, stable_id  # noqa: E402
from kg_pipeline.tuoitre_parser_v2 import PARSER_VERSION as TUOITRE_PARSER_VERSION, parse_tuoitre  # noqa: E402
from temporal.evidence_time import parse_aware  # noqa: E402

STEP1_RULE_VERSION = "v4_step1_story_group_v1.0"
VN_TZ = timezone(timedelta(hours=7))

WINDOWS: tuple[tuple[str, str, str], ...] = (
    ("CW1", "2025-03", "2025-08"),
    ("CW2", "2025-09", "2026-02"),
    ("CW3", "2026-03", "2026-08"),
)
SOURCES: tuple[str, ...] = ("tuoitre_congnghe", "vnexpress_sohoa")

# Thresholds locked to docs/superpowers/plans/2026-11-24-v4-step1-story-group-frame-brief.md
MAX_WINDOW_DAYS = 14.0
SHORT_WINDOW_DAYS = 7.0
AUTO_J5_THRESHOLD = 0.70
AUTO_TITLE_J2_THRESHOLD = 0.80
AUTO_BODY_COS_THRESHOLD = 0.65
SUSPECT_J5_LOW = 0.35
SUSPECT_COS_LOW = 0.55
SUSPECT_TITLE_J2_LOW = 0.60

_WAYBACK_RE = re.compile(r"^https?://web\.archive\.org/web/\d+(?:[a-z_]+)?/", re.I)
_HOST_PREFIX_RE = re.compile(r"^(?:www|m|amp)\.")
_TRACKING_PARAM_RE = re.compile(r"^(?:utm_.*|fbclid|gidzl|zarsrc|gclid|yclid|mc_cid|mc_eid|ref|source)$", re.I)
_PUB_ID_RE = re.compile(r"-(\d+)\.html?$")
_VNE_SUFFIX_RE = re.compile(r"(?:\s*-\s*(?:Báo )?VnExpress.*)$", re.I)
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_DATELINE_RE = re.compile(
    r"^\s*(?:(?:TTXVN|Reuters|AP|AFP|VnExpress|Tuổi Trẻ)\s*[-–—:]\s*|"
    r"[\w\s]+,\s*ngày\s+\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*[-–—:]\s*)",
    re.I | re.UNICODE,
)
_FOOTER_LINE_RE = re.compile(
    r"^\s*(?:\((?:Theo\s+[^)]+|tổng\s+hợp)\)|Theo\s+[\w\s,./-]+|Nguồn\s*:\s*[\w\s,./-]+)\s*$",
    re.I | re.UNICODE,
)


class _UnionFind:
    """Deterministic union-find with lexicographically smallest root preference or index order."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if ra < rb:
            self.parent[rb] = ra
        else:
            self.parent[ra] = rb
        return True


def normalize_article_url(url: str | None, source_id: str) -> tuple[str | None, str | None]:
    """Strip Wayback wrappers, tracking parameters, host prefixes, and extract publisher article ID."""
    if not url or not isinstance(url, str) or not url.strip():
        return None, None
    cleaned = _WAYBACK_RE.sub("", url.strip())
    sp = urlsplit(cleaned)
    host = _HOST_PREFIX_RE.sub("", sp.netloc.lower())
    path = sp.path.rstrip("/") or "/"
    kept_query = sorted(
        (k, v)
        for k, v in parse_qsl(sp.query, keep_blank_values=True)
        if not _TRACKING_PARAM_RE.match(k)
    )
    canonical = urlunsplit(("https", host, path, urlencode(kept_query), ""))
    match = _PUB_ID_RE.search(path)
    pub_id = f"{source_id}:{match.group(1)}" if match else None
    return canonical, pub_id


def extract_vnexpress_title(html: str) -> str:
    """Extract clean headline from raw VnExpress HTML without site chrome suffixes."""
    soup = BeautifulSoup(html, "html.parser")
    for sel in ("h1.title-detail", "h1.title_news_detail", "h1", "h2.title"):
        node = soup.select_one(sel)
        if node is not None:
            txt = re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()
            if txt:
                return txt
    og = soup.find("meta", attrs={"property": "og:title"})
    if og is not None and isinstance(og.get("content"), str):
        txt = _VNE_SUFFIX_RE.sub("", og["content"].strip()).strip()
        if txt:
            return txt
    if soup.title is not None:
        txt = _VNE_SUFFIX_RE.sub("", soup.title.get_text(" ", strip=True)).strip()
        if txt:
            return txt
    return ""


def normalize_tokens(text: str, *, is_body: bool = True) -> list[str]:
    """Normalize text with Unicode NFC, strip standard boilerplate if body, and tokenize."""
    nfc = unicodedata.normalize("NFC", text or "").strip()
    if not nfc:
        return []
    if is_body:
        lines = [ln.strip() for ln in nfc.splitlines() if ln.strip()]
        if lines:
            lines[0] = _DATELINE_RE.sub("", lines[0]).strip()
        while len(lines) >= 3 and len(lines[-1]) <= 60 and _FOOTER_LINE_RE.match(lines[-1]):
            lines.pop()
        nfc = "\n".join(ln for ln in lines if ln)
    return _TOKEN_RE.findall(nfc.lower())


def ngram_set(tokens: list[str], n: int) -> set[tuple[str, ...]]:
    """Build set of token n-grams."""
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def jaccard_sim(a: set[Any], b: set[Any]) -> float:
    """Compute Jaccard similarity over two sets; returns 0.0 when either set is empty."""
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / float(len(a | b))


def _window_for_month(month: str | None) -> str:
    if not month or not isinstance(month, str):
        return "UNKNOWN_PUBLISHED_AT"
    for w_id, start_m, end_m in WINDOWS:
        if start_m <= month <= end_m:
            return w_id
    return "OUTSIDE_WINDOWS"


def _parse_blob_text_worker(args: tuple[str, str, str, str | None, str | None, str | None]) -> dict[str, Any]:
    """Read raw HTML (verify SHA-256) and extract title + body for one blob."""
    raw_sha, source_id, raw_abs, body_abs, expected_text_sha, sv_id = args
    raw_bytes = Path(raw_abs).read_bytes()
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    if actual_sha != raw_sha:
        raise ValueError(f"Raw blob SHA-256 mismatch for {raw_abs}: expected {raw_sha}, got {actual_sha}")
    html_str = raw_bytes.decode("utf-8", errors="strict" if source_id == "tuoitre_congnghe" else "replace")

    if source_id == "tuoitre_congnghe":
        parsed = parse_tuoitre(html_str)
        if expected_text_sha and sha256_text(parsed["text"]) != expected_text_sha:
            raise ValueError(f"Tuoi Tre v2 text SHA-256 mismatch for {sv_id} ({raw_sha})")
        title = parsed["title"]
        body = parsed["body"]
    else:
        title = extract_vnexpress_title(html_str)
        if not body_abs or not Path(body_abs).is_file():
            raise FileNotFoundError(f"Missing VnExpress body_variant file for {sv_id}: {body_abs}")
        body = Path(body_abs).read_text(encoding="utf-8")
        if expected_text_sha and sha256_text(body) != expected_text_sha:
            raise ValueError(f"VnExpress body_variant SHA-256 mismatch for {sv_id} ({raw_sha})")

    return {"raw_blob_sha256": raw_sha, "title": title, "body": body}


@dataclass(frozen=True)
class TextUnit:
    """Unique normalized article version unit for similarity comparison."""

    unit_idx: int
    comp_idx: int
    text_sha256: str
    cluster_id: str
    source_id: str
    pub_dt: datetime
    pub_date_str: str
    title: str
    title_2grams: frozenset[tuple[str, ...]]
    body_5grams: frozenset[tuple[str, ...]]
    tfidf_terms: Counter[str]
    is_x1: bool


def _verify_locked_x1(root: Path, bi: pd.DataFrame) -> dict[str, Any]:
    """Verify locked X1 manifests and ensure every registered Dev/Gold article maps into blob_inventory."""
    sample_dir = root / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0"
    run_manifest_path = sample_dir / "run_manifest.json"
    sample_manifest_path = sample_dir / "sample_manifest.json"
    if not run_manifest_path.is_file() or not sample_manifest_path.is_file():
        raise FileNotFoundError(f"Missing X1 manifests in {sample_dir}")

    if root.resolve() == ROOT.resolve():
        from scripts.x1_run_pilot import verify_sample

        sample_manifest, verify_report = verify_sample()
    else:
        run_manifest = json.loads(run_manifest_path.read_text(encoding="utf-8"))
        for rel, expected_sha in run_manifest["outputs"].items():
            fpath = sample_dir / rel
            if not fpath.is_file() or sha256_file(fpath) != expected_sha:
                raise ValueError(f"X1 locked file hash mismatch: {rel}")
        sample_manifest = json.loads(sample_manifest_path.read_text(encoding="utf-8"))
        verify_report = {
            "sample_run": sample_dir.name,
            "verified_files": len(run_manifest["outputs"]),
            "dev": len(sample_manifest["dev"]),
            "gold": len(sample_manifest["gold"]),
            "sample_manifest_sha256": run_manifest["outputs"]["sample_manifest.json"],
        }

    inv_raws = set(bi["raw_blob_sha256"].dropna().astype(str))
    inv_bvs = set(bi["v31_body_variant_id"].dropna().astype(str))
    inv_txts = set(bi["v2_text_sha256"].dropna().astype(str))
    missing_items: list[str] = []
    for split in ("dev", "gold"):
        for row in sample_manifest[split]:
            item_id = str(row["item_id"])
            txt_sha = str(row["text_sha256"])
            matched = txt_sha in inv_txts
            if item_id.startswith("tuoitre_v2:"):
                matched = matched and (item_id.split(":", 1)[1] in inv_raws)
            elif item_id.startswith("bodyvariant_"):
                matched = matched and (item_id in inv_bvs)
            if not matched:
                missing_items.append(f"{split}:{item_id}")
    if missing_items:
        raise ValueError(f"Missing X1 reference matches in blob_inventory: {missing_items[:5]}")

    return {
        "verify_report": verify_report,
        "run_manifest_sha256": sha256_file(run_manifest_path),
        "sample_manifest_sha256": sha256_file(sample_manifest_path),
        "dev_articles": len(sample_manifest["dev"]),
        "gold_articles": len(sample_manifest["gold"]),
    }


def _load_review_decisions(
    review_path: Path | None,
    valid_pairs: dict[str, tuple[str, str]],
) -> dict[str, tuple[str, str]]:
    """Load and validate human review decisions (MERGE / SEPARATE) keyed by pair_id."""
    if review_path is None:
        return {}
    if not review_path.is_file():
        raise FileNotFoundError(f"Review decisions CSV not found: {review_path}")
    df = pd.read_csv(review_path, dtype=str, keep_default_na=False)
    required = {"pair_id", "review_decision"}
    if not required.issubset(df.columns):
        raise ValueError(f"Review CSV missing required columns {sorted(required)}: {review_path}")

    decisions: dict[str, tuple[str, str]] = {}
    for row in df.itertuples(index=False):
        pid = str(row.pair_id).strip()
        dec = str(row.review_decision).strip().upper()
        note = str(getattr(row, "review_note", "") or "").strip()
        if not dec:
            continue
        if pid not in valid_pairs:
            raise ValueError(f"Unknown pair_id in review CSV: {pid}")
        if dec not in {"MERGE", "SEPARATE"}:
            raise ValueError(f"Invalid review_decision {dec!r} for {pid}; expected MERGE or SEPARATE")
        if hasattr(row, "left_cluster_id") and hasattr(row, "right_cluster_id"):
            lc = str(row.left_cluster_id).strip()
            rc = str(row.right_cluster_id).strip()
            if (lc, rc) != valid_pairs[pid]:
                raise ValueError(f"Pair endpoint mismatch for {pid}: CSV ({lc}, {rc}) != {valid_pairs[pid]}")
        if pid in decisions and decisions[pid][0] != dec:
            raise ValueError(f"Conflicting duplicate decisions for {pid} in {review_path}")
        decisions[pid] = (dec, note)
    return decisions


def build_story_groups_from_records(
    pool_records: list[dict[str, Any]],
    *,
    review_decisions_path: Path | None = None,
) -> dict[str, Any]:
    """Run the 3-layer deterministic grouping, near-dup check, and X1 isolation on pool records.

    Separated from disk I/O so unit tests can directly exercise fixtures, edge cases, and
    shuffle invariance without duplicating production logic.
    """
    # Canonical deterministic sort regardless of incoming record order
    recs = sorted(pool_records, key=lambda r: (str(r["source_version_id"]), str(r["raw_blob_sha256"])))
    n = len(recs)
    uf_l1 = _UnionFind(n)
    merge_links: list[dict[str, str]] = []
    comp_rules: dict[int, set[str]] = defaultdict(set)

    # Layer 1: Hard deterministic merges (exact v2 text, canonical URL, publisher article ID)
    by_text: dict[str, list[int]] = defaultdict(list)
    by_url: dict[str, list[int]] = defaultdict(list)
    by_pub_id: dict[str, list[int]] = defaultdict(list)

    for idx, rec in enumerate(recs):
        if rec.get("v2_text_sha256"):
            by_text[str(rec["v2_text_sha256"])].append(idx)
        canon_url, pub_id = normalize_article_url(rec.get("canonical_or_final_url"), str(rec["source_id"]))
        rec["canonical_url"] = canon_url
        rec["publisher_article_id"] = pub_id
        if canon_url:
            by_url[canon_url].append(idx)
        if pub_id:
            by_pub_id[pub_id].append(idx)

    for rule_name, buckets in (
        ("EXACT_V2_TEXT", by_text),
        ("CANONICAL_URL_MATCH", by_url),
        ("PUBLISHER_ARTICLE_ID_MATCH", by_pub_id),
    ):
        for key_val, members in sorted(buckets.items()):
            if len(members) < 2:
                continue
            anchor = members[0]
            for other in members[1:]:
                merged = uf_l1.union(anchor, other)
                comp_rules[uf_l1.find(anchor)].add(rule_name)
                if merged:
                    merge_links.append(
                        {
                            "rule": rule_name,
                            "key": key_val,
                            "left_sv": str(recs[anchor]["source_version_id"]),
                            "right_sv": str(recs[other]["source_version_id"]),
                        }
                    )

    # Collapse Layer-1 components
    l1_groups: dict[int, list[int]] = defaultdict(list)
    for idx in range(n):
        l1_groups[uf_l1.find(idx)].append(idx)

    # Assign stable canonical cluster ID per Layer-1 component and extract unique TextUnits
    comp_ids = sorted(l1_groups)
    comp_canon_cluster: dict[int, str] = {}
    text_units: list[TextUnit] = []
    df_counts: Counter[str] = Counter()
    unit_counter = 0

    for cid in comp_ids:
        members = l1_groups[cid]
        member_clusters = sorted(
            str(recs[i]["v2_exact_cluster_id"])
            for i in members
            if recs[i].get("v2_exact_cluster_id")
        )
        comp_canon_cluster[cid] = member_clusters[0] if member_clusters else str(recs[members[0]]["source_version_id"])

        # Deduplicate text units inside Layer-1 component by (v2_text_sha256, title)
        seen_unit_keys: dict[tuple[str, str], dict[str, Any]] = {}
        comp_is_x1 = any(
            bool(recs[i]["is_x1_dev"] or recs[i]["is_x1_gold"] or recs[i]["is_x1_locked"] or recs[i]["cluster_overlaps_x1"])
            for i in members
        )
        for i in members:
            rec = recs[i]
            pub_dt = parse_aware(str(rec["published_at_utc"])) if rec.get("published_at_utc") else None
            if pub_dt is None:
                continue
            tsha = str(rec.get("v2_text_sha256") or "")
            title = str(rec.get("title") or "")
            ukey = (tsha, title)
            existing = seen_unit_keys.get(ukey)
            if existing is None or pub_dt < existing["pub_dt"]:
                seen_unit_keys[ukey] = {
                    "rec": rec,
                    "pub_dt": pub_dt,
                    "tsha": tsha,
                    "title": title,
                    "cluster_id": str(rec.get("v2_exact_cluster_id") or comp_canon_cluster[cid]),
                }

        for ukey in sorted(seen_unit_keys):
            info = seen_unit_keys[ukey]
            rec = info["rec"]
            title_toks = normalize_tokens(info["title"], is_body=False)
            body_toks = normalize_tokens(str(rec.get("body") or ""), is_body=True)
            unigrams = body_toks
            bigrams = [f"{a}_{b}" for a, b in zip(body_toks, body_toks[1:])]
            tf = Counter(unigrams + bigrams)
            for term in tf:
                df_counts[term] += 1
            text_units.append(
                TextUnit(
                    unit_idx=unit_counter,
                    comp_idx=cid,
                    text_sha256=info["tsha"],
                    cluster_id=info["cluster_id"],
                    source_id=str(rec["source_id"]),
                    pub_dt=info["pub_dt"],
                    pub_date_str=info["pub_dt"].astimezone(VN_TZ).strftime("%Y-%m-%d"),
                    title=info["title"],
                    title_2grams=frozenset(ngram_set(title_toks, 2)),
                    body_5grams=frozenset(ngram_set(body_toks, 5)),
                    tfidf_terms=tf,
                    is_x1=comp_is_x1,
                )
            )
            unit_counter += 1

    # Precompute L2-normalized TF-IDF dicts and inverted index over unique TextUnits
    n_units = len(text_units)
    idf: dict[str, float] = {
        term: math.log((1.0 + n_units) / (1.0 + df)) + 1.0
        for term, df in df_counts.items()
    }
    tfidf_vecs: list[dict[str, float]] = []
    posting: dict[str, list[tuple[int, float]]] = defaultdict(list)

    for u in text_units:
        raw_w = {term: (1.0 + math.log(cnt)) * idf[term] for term, cnt in u.tfidf_terms.items()}
        norm = math.sqrt(sum(v * v for v in raw_w.values()))
        vec = {term: val / norm for term, val in raw_w.items()} if norm > 0.0 else {}
        tfidf_vecs.append(vec)
        for term, val in vec.items():
            posting[term].append((u.unit_idx, val))

    # Layer 2: Compare pairs within 14-day window via sliding sort + sparse cosine + Jaccard
    units_by_time = sorted(text_units, key=lambda u: (u.pub_dt, u.text_sha256, u.unit_idx))
    max_sec = MAX_WINDOW_DAYS * 86400.0
    comp_best_pair: dict[tuple[int, int], dict[str, Any]] = {}
    rule_hit_counts: Counter[str] = Counter()

    for pos_i, u in enumerate(units_by_time):
        vec_u = tfidf_vecs[u.unit_idx]
        for pos_j in range(pos_i + 1, len(units_by_time)):
            v = units_by_time[pos_j]
            delta_sec = (v.pub_dt - u.pub_dt).total_seconds()
            if delta_sec > max_sec:
                break
            if u.comp_idx == v.comp_idx:
                continue
            delta_days = delta_sec / 86400.0
            b_j5 = jaccard_sim(u.body_5grams, v.body_5grams)
            t_j2 = jaccard_sim(u.title_2grams, v.title_2grams)
            # Quick dot product over smaller dict
            vec_v = tfidf_vecs[v.unit_idx]
            if len(vec_u) > len(vec_v):
                b_cos = sum(val * vec_u.get(term, 0.0) for term, val in vec_v.items())
            else:
                b_cos = sum(val * vec_v.get(term, 0.0) for term, val in vec_u.items())

            is_auto_j5 = b_j5 >= AUTO_J5_THRESHOLD
            is_auto_tc = delta_days <= SHORT_WINDOW_DAYS and t_j2 >= AUTO_TITLE_J2_THRESHOLD and b_cos >= AUTO_BODY_COS_THRESHOLD
            is_susp_j5 = SUSPECT_J5_LOW <= b_j5 < AUTO_J5_THRESHOLD
            is_susp_ct = delta_days <= SHORT_WINDOW_DAYS and (b_cos >= SUSPECT_COS_LOW or t_j2 >= SUSPECT_TITLE_J2_LOW)

            if not (is_auto_j5 or is_auto_tc or is_susp_j5 or is_susp_ct):
                continue

            if is_auto_j5 and is_auto_tc:
                tier = 2
                matched_rule = "AUTO_J5+AUTO_TITLE_COS"
            elif is_auto_j5:
                tier = 2
                matched_rule = "AUTO_J5"
            elif is_auto_tc:
                tier = 2
                matched_rule = "AUTO_TITLE_COS"
            elif is_susp_j5 and is_susp_ct:
                tier = 1
                matched_rule = "SUSPECT_J5+SUSPECT_COS_TITLE"
            elif is_susp_j5:
                tier = 1
                matched_rule = "SUSPECT_J5"
            else:
                tier = 1
                matched_rule = "SUSPECT_COS_TITLE"

            c_left, c_right = (u.comp_idx, v.comp_idx) if comp_canon_cluster[u.comp_idx] < comp_canon_cluster[v.comp_idx] else (v.comp_idx, u.comp_idx)
            lu, ru = (u, v) if c_left == u.comp_idx else (v, u)
            score_key = (tier, b_j5, b_cos, t_j2, -delta_days)
            prev = comp_best_pair.get((c_left, c_right))
            if prev is None or score_key > prev["score_key"]:
                comp_best_pair[(c_left, c_right)] = {
                    "score_key": score_key,
                    "c_left": c_left,
                    "c_right": c_right,
                    "left_unit": lu,
                    "right_unit": ru,
                    "body_j5": round(b_j5, 6),
                    "title_j2": round(t_j2, 6),
                    "body_cos": round(b_cos, 6),
                    "delta_days": round(delta_days, 3),
                    "matched_rule": matched_rule,
                    "tier": tier,
                    "is_auto_j5": is_auto_j5,
                    "is_auto_tc": is_auto_tc,
                    "is_susp_j5": is_susp_j5,
                    "is_susp_ct": is_susp_ct,
                }

    # Count pair rule hits across unique Layer-1 component pairs
    for entry in comp_best_pair.values():
        if entry["is_auto_j5"]:
            rule_hit_counts["AUTO_J5"] += 1
        if entry["is_auto_tc"]:
            rule_hit_counts["AUTO_TITLE_COS"] += 1
        if entry["tier"] == 1 and entry["is_susp_j5"]:
            rule_hit_counts["SUSPECT_J5"] += 1
        if entry["tier"] == 1 and entry["is_susp_ct"]:
            rule_hit_counts["SUSPECT_COS_TITLE"] += 1

    # Build final Union-Find starting from Layer-1 merges, then applying Layer-2 auto-merges
    uf_final = _UnionFind(n)
    uf_final.parent = list(uf_l1.parent)
    for pair_key in sorted(comp_best_pair):
        entry = comp_best_pair[pair_key]
        if entry["tier"] == 2:
            c_left, c_right = entry["c_left"], entry["c_right"]
            uf_final.union(c_left, c_right)
            comp_rules[c_left].add(entry["matched_rule"])
            comp_rules[c_right].add(entry["matched_rule"])
            merge_links.append(
                {
                    "rule": entry["matched_rule"],
                    "key": f"{comp_canon_cluster[c_left]}|{comp_canon_cluster[c_right]}",
                    "left_sv": str(recs[c_left]["source_version_id"]),
                    "right_sv": str(recs[c_right]["source_version_id"]),
                }
            )

    # Filter gray-zone suspect pairs NOT already merged by transitive auto-merges before human review
    pre_review_suspects: dict[str, dict[str, Any]] = {}
    valid_pairs_meta: dict[str, tuple[str, str]] = {}
    for pair_key in sorted(comp_best_pair):
        entry = comp_best_pair[pair_key]
        if entry["tier"] != 1:
            continue
        c_left, c_right = entry["c_left"], entry["c_right"]
        if uf_final.find(c_left) == uf_final.find(c_right):
            rule_hit_counts["SUSPECT_RESOLVED_BY_AUTO_TRANSITIVE"] += 1
            continue
        lc = comp_canon_cluster[c_left]
        rc = comp_canon_cluster[c_right]
        pid = stable_id("pair", {"left": lc, "right": rc})
        valid_pairs_meta[pid] = (lc, rc)
        lu, ru = entry["left_unit"], entry["right_unit"]
        pre_review_suspects[pid] = {
            "pair_id": pid,
            "c_left": c_left,
            "c_right": c_right,
            "left_cluster_id": lc,
            "right_cluster_id": rc,
            "left_source": lu.source_id,
            "right_source": ru.source_id,
            "left_date": lu.pub_date_str,
            "right_date": ru.pub_date_str,
            "left_title": lu.title,
            "right_title": ru.title,
            "body_j5": entry["body_j5"],
            "title_j2": entry["title_j2"],
            "body_cos": entry["body_cos"],
            "delta_days": entry["delta_days"],
            "matched_rule": entry["matched_rule"],
        }

    # Apply human review decisions if provided
    review_decisions = _load_review_decisions(review_decisions_path, valid_pairs_meta)
    for pid, (dec, _) in sorted(review_decisions.items()):
        if dec == "MERGE":
            item = pre_review_suspects[pid]
            uf_final.union(item["c_left"], item["c_right"])
            comp_rules[item["c_left"]].add("HUMAN_REVIEW_MERGE")
            comp_rules[item["c_right"]].add("HUMAN_REVIEW_MERGE")
            merge_links.append(
                {
                    "rule": "HUMAN_REVIEW_MERGE",
                    "key": pid,
                    "left_sv": str(recs[item["c_left"]]["source_version_id"]),
                    "right_sv": str(recs[item["c_right"]]["source_version_id"]),
                }
            )

    # Detect SEPARATE decisions contradicted by indirect/transitive merges
    conflict_pairs: list[dict[str, str]] = []
    conflict_pair_ids: set[str] = set()
    for pid, (dec, _) in sorted(review_decisions.items()):
        if dec == "SEPARATE":
            item = pre_review_suspects[pid]
            if uf_final.find(item["c_left"]) == uf_final.find(item["c_right"]):
                conflict_pair_ids.add(pid)
                conflict_pairs.append(
                    {
                        "pair_id": pid,
                        "left_cluster_id": item["left_cluster_id"],
                        "right_cluster_id": item["right_cluster_id"],
                        "reason": "SEPARATE_CONTRADICTED_BY_TRANSITIVE_MERGE",
                    }
                )

    # Finalize connected components -> story_group_id
    final_groups: dict[int, list[int]] = defaultdict(list)
    for idx in range(n):
        final_groups[uf_final.find(idx)].append(idx)

    root_to_sg_id: dict[int, str] = {}
    root_to_rules: dict[int, list[str]] = {}
    root_x1_flags: dict[int, tuple[bool, bool, bool]] = {}

    for root_idx, members in sorted(final_groups.items()):
        text_shas = sorted({str(recs[i]["v2_text_sha256"]) for i in members if recs[i].get("v2_text_sha256")})
        digest = hashlib.sha256("|".join(text_shas).encode("utf-8")).hexdigest()[:16]
        root_to_sg_id[root_idx] = f"sg_{digest}"

        rules: set[str] = set()
        for i in members:
            rules.update(comp_rules.get(uf_l1.find(i), set()))
            rules.update(comp_rules.get(i, set()))
        if not rules:
            rules.add("SINGLETON")
        root_to_rules[root_idx] = sorted(rules)

        t_dev = any(bool(recs[i]["is_x1_dev"]) for i in members)
        t_gold = any(bool(recs[i]["is_x1_gold"]) for i in members)
        t_ovl = any(bool(recs[i]["is_x1_locked"] or recs[i]["cluster_overlaps_x1"]) for i in members)
        root_x1_flags[root_idx] = (t_dev, t_gold, t_dev or t_gold or t_ovl)

    # Evaluate suspect pairs for X1 locking and build final suspect CSV rows
    suspect_rows: list[dict[str, Any]] = []
    locked_by_x1_suspect: set[int] = set()
    x1_suspect_pair_count = 0
    unreviewed_pair_count = 0

    for pid, item in pre_review_suspects.items():
        rl = uf_final.find(item["c_left"])
        rr = uf_final.find(item["c_right"])
        l_is_x1 = root_x1_flags[rl][2]
        r_is_x1 = root_x1_flags[rr][2]
        involves_x1 = l_is_x1 or r_is_x1
        dec, note = review_decisions.get(pid, ("", ""))
        same_final = rl == rr
        is_conflict = pid in conflict_pair_ids

        if involves_x1:
            x1_suspect_pair_count += 1
        if not dec and not same_final:
            unreviewed_pair_count += 1
        # Lock non-X1 group if linked to an X1 group via gray-zone pair not explicitly separated
        if l_is_x1 != r_is_x1 and dec != "SEPARATE":
            non_x1_root = rr if l_is_x1 else rl
            locked_by_x1_suspect.add(non_x1_root)

        suspect_rows.append(
            {
                "pair_id": pid,
                "left_cluster_id": item["left_cluster_id"],
                "right_cluster_id": item["right_cluster_id"],
                "left_source": item["left_source"],
                "right_source": item["right_source"],
                "left_date": item["left_date"],
                "right_date": item["right_date"],
                "left_title": item["left_title"],
                "right_title": item["right_title"],
                "body_j5": item["body_j5"],
                "title_j2": item["title_j2"],
                "body_cos": item["body_cos"],
                "delta_days": item["delta_days"],
                "matched_rule": item["matched_rule"],
                "involves_x1": involves_x1,
                "same_final_group": same_final,
                "conflict_flag": is_conflict,
                "review_decision": dec,
                "review_note": note,
            }
        )

    suspect_rows.sort(
        key=lambda r: (
            0 if r["involves_x1"] else 1,
            0 if not r["review_decision"] else 1,
            -float(r["body_j5"]),
            -float(r["body_cos"]),
            str(r["pair_id"]),
        )
    )

    # Choose representative & finalize group eligibility and partition
    story_group_rows: list[dict[str, Any]] = []
    member_meta: dict[int, dict[str, Any]] = {}

    for root_idx, members in sorted(final_groups.items(), key=lambda kv: root_to_sg_id[kv[0]]):
        sg_id = root_to_sg_id[root_idx]
        t_dev, t_gold, touches_x1 = root_x1_flags[root_idx]
        is_x1_susp = root_idx in locked_by_x1_suspect
        sources = sorted({str(recs[i]["source_id"]) for i in members})
        is_cross_source = len(sources) > 1
        rules_list = root_to_rules[root_idx]
        merge_reason = "SINGLETON" if rules_list == ["SINGLETON"] else "+".join(r for r in rules_list if r != "SINGLETON")

        # Determine eligible member candidates (readable + keyword filter + aware obs time + inside CW1..CW3)
        def _member_window_and_reason(rec: dict[str, Any]) -> tuple[str, str | None]:
            if not rec.get("readable_body") or not rec.get("pass_keyword_filter"):
                return _window_for_month(rec.get("published_month_vn")), str(rec.get("filter_reason_code") or "OUT_OF_FILTER")
            obs = parse_aware(str(rec["evidence_observed_at_utc"])) if rec.get("evidence_observed_at_utc") else None
            if obs is None:
                return _window_for_month(rec.get("published_month_vn")), "NO_EVIDENCE_TIME_SOURCE"
            pub = parse_aware(str(rec["published_at_utc"])) if rec.get("published_at_utc") else None
            if pub is None:
                return "UNKNOWN_PUBLISHED_AT", "NO_PUBLISHED_AT"
            wid = _window_for_month(rec.get("published_month_vn"))
            if wid not in {"CW1", "CW2", "CW3"}:
                return wid, "OUTSIDE_COMMON_WINDOWS"
            return wid, None

        eligible_members: list[tuple[datetime, str, str, int, str]] = []
        fallback_members: list[tuple[int, datetime, str, str, int, str]] = []
        for i in members:
            rec = recs[i]
            wid, m_err = _member_window_and_reason(rec)
            obs_dt = parse_aware(str(rec["evidence_observed_at_utc"])) if rec.get("evidence_observed_at_utc") else None
            sort_dt = obs_dt if obs_dt is not None else datetime.max.replace(tzinfo=timezone.utc)
            if m_err is None:
                eligible_members.append((sort_dt, str(rec["source_version_id"]), str(rec["raw_blob_sha256"]), i, wid))
            else:
                fallback_members.append(
                    (0 if obs_dt is not None else 1, sort_dt, str(rec["source_version_id"]), str(rec["raw_blob_sha256"]), i, wid)
                )

        if eligible_members:
            eligible_members.sort(key=lambda item: (item[0], item[1], item[2]))
            rep_idx = eligible_members[0][3]
            rep_wid = eligible_members[0][4]
        else:
            fallback_members.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
            rep_idx = fallback_members[0][4]
            rep_wid = fallback_members[0][5]

        rep = recs[rep_idx]
        _, rep_err = _member_window_and_reason(rep)

        if touches_x1:
            split_partition = "X1_PILOT"
            grp_eligible = False
            grp_reason = "X1_GROUP_OVERLAP"
        elif is_x1_susp:
            split_partition = "PENDING_REVIEW_X1_SUSPECT"
            grp_eligible = False
            grp_reason = "X1_SUSPECT_OVERLAP"
        elif rep_err is not None:
            split_partition = "EXCLUDED_TEMPORAL_OR_WINDOW"
            grp_eligible = False
            grp_reason = rep_err
        else:
            split_partition = "V4_OPEN_CANDIDATE"
            grp_eligible = True
            grp_reason = "ELIGIBLE"

        distinct_texts = len({str(recs[i]["v2_text_sha256"]) for i in members if recs[i].get("v2_text_sha256")})
        story_group_rows.append(
            {
                "story_group_id": sg_id,
                "representative_source_version_id": str(rep["source_version_id"]),
                "representative_doc_version_id": str(rep["source_version_id"]),
                "representative_source_id": str(rep["source_id"]),
                "representative_window_id": rep_wid,
                "representative_published_month_vn": str(rep.get("published_month_vn") or ""),
                "representative_evidence_observed_at": rep.get("evidence_observed_at_utc"),
                "group_size": len(members),
                "distinct_text_count": distinct_texts,
                "sources_json": json.dumps(sources, ensure_ascii=False),
                "is_cross_source_group": is_cross_source,
                "merge_reason": merge_reason,
                "merge_rules_json": json.dumps(rules_list, ensure_ascii=False),
                "split_partition": split_partition,
                "eligible": grp_eligible,
                "reason_code": grp_reason,
                "touches_x1_dev": t_dev,
                "touches_x1_gold": t_gold,
                "touches_x1_locked": touches_x1,
                "locked_by_x1_suspect": is_x1_susp,
            }
        )
        for i in members:
            member_meta[i] = {
                "story_group_id": sg_id,
                "is_representative": i == rep_idx,
                "split_partition": split_partition,
                "is_cross_source_group": is_cross_source,
                "merge_reason": merge_reason,
                "group_size": len(members),
                "eligible": grp_eligible and (_member_window_and_reason(recs[i])[1] is None),
                "reason_code": grp_reason if grp_reason != "ELIGIBLE" else (_member_window_and_reason(recs[i])[1] or "ELIGIBLE"),
                "window_id": _member_window_and_reason(recs[i])[0],
            }

    return {
        "recs": recs,
        "member_meta": member_meta,
        "story_group_rows": story_group_rows,
        "suspect_rows": suspect_rows,
        "merge_links": merge_links,
        "rule_hit_counts": dict(sorted(rule_hit_counts.items())),
        "x1_suspect_pair_count": x1_suspect_pair_count,
        "unreviewed_pair_count": unreviewed_pair_count,
        "conflict_pairs": conflict_pairs,
        "review_decisions_applied": len(review_decisions),
    }


def _count_nh_matrix(story_df: pd.DataFrame) -> tuple[dict[str, dict[str, int]], int, bool, list[str]]:
    """Count verified non-X1 eligible story_group_id across all 6 (source x CW1..CW3) cells."""
    elig = story_df[story_df["eligible"]]
    matrix: dict[str, dict[str, int]] = {}
    min_cell: int | None = None
    shortfalls: list[str] = []
    for src in SOURCES:
        matrix[src] = {}
        sub_src = elig[elig["representative_source_id"] == src]
        for w_id, _, _ in WINDOWS:
            cnt = int((sub_src["representative_window_id"] == w_id).sum())
            matrix[src][w_id] = cnt
            min_cell = cnt if min_cell is None else min(min_cell, cnt)
            if cnt < 4:
                shortfalls.append(f"{src}:{w_id}={cnt}")
    return matrix, (min_cell or 0), not shortfalls, shortfalls


def run_step1_frame(
    *,
    root: Path = ROOT,
    out_dir: Path | None = None,
    review_decisions_path: Path | None = None,
    workers: int = 8,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Execute Step 1 on verified inputs and write frame.parquet, story_groups, suspect CSV, and reports."""
    inv_dir = root / "outputs/v4_dev_inventory"
    inv_hashes_path = inv_dir / "output_hashes.json"
    inv_path = inv_dir / "blob_inventory.parquet"
    v31_dir = root / "data/evolving_kg_downstream_v3_1/tables"
    brief_step1 = root / "docs/superpowers/plans/2026-11-24-v4-step1-story-group-frame-brief.md"
    brief_open = root / "docs/superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md"

    for req in (inv_hashes_path, inv_path, brief_step1, brief_open):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required Step 1 input: {req}")

    inv_hashes = json.loads(inv_hashes_path.read_text(encoding="utf-8"))
    actual_inv_sha = sha256_file(inv_path)
    if actual_inv_sha != inv_hashes.get("blob_inventory.parquet"):
        raise ValueError(
            f"blob_inventory.parquet SHA-256 mismatch: expected {inv_hashes.get('blob_inventory.parquet')}, got {actual_inv_sha}"
        )

    sv_path = v31_dir / "source_versions.parquet"
    bv_path = v31_dir / "body_variants.parquet"
    ri_path = v31_dir / "raw_inventory.parquet"
    for req in (sv_path, bv_path, ri_path):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required v3.1 table: {req}")

    bi = pq.read_table(inv_path).to_pandas()
    sv = pq.read_table(sv_path).to_pandas()
    bv = pq.read_table(bv_path).to_pandas()
    ri = pq.read_table(ri_path).to_pandas()

    x1_check = _verify_locked_x1(root, bi)

    # Cross-check blob_inventory source_version_id, source_id, raw_blob_sha256, and body_variants
    sv_idx = sv.set_index("source_version_id")
    ri_idx = ri.set_index("raw_blob_sha256")
    bv_idx = bv.set_index("body_variant_id")

    sv_urls: dict[str, str | None] = {}
    raw_rel_paths: dict[str, str] = {}
    body_abs_paths: dict[str, str | None] = {}

    for row in bi.itertuples(index=False):
        sv_id = str(row.source_version_id)
        raw_sha = str(row.raw_blob_sha256)
        src_id = str(row.source_id)
        if sv_id not in sv_idx.index:
            raise ValueError(f"source_version_id {sv_id} missing from source_versions.parquet")
        sv_row = sv_idx.loc[sv_id]
        if str(sv_row["raw_blob_sha256"]) != raw_sha or str(sv_row["source_id"]) != src_id:
            raise ValueError(f"Mismatch between blob_inventory and source_versions for {sv_id}")
        if raw_sha not in ri_idx.index:
            raise ValueError(f"raw_blob_sha256 {raw_sha} missing from raw_inventory.parquet")
        raw_rel_paths[raw_sha] = str(ri_idx.loc[raw_sha, "relative_path"])
        url_val = sv_row["canonical_or_final_url"]
        sv_urls[sv_id] = str(url_val) if isinstance(url_val, str) else None

        bv_id = row.v31_body_variant_id if isinstance(row.v31_body_variant_id, str) else None
        if bv_id is not None:
            if bv_id not in bv_idx.index:
                raise ValueError(f"v31_body_variant_id {bv_id} missing from body_variants.parquet")
            b_rel = bv_idx.loc[bv_id, "body_blob_relative_path"]
            body_abs_paths[sv_id] = str(root / "data/evolving_kg_downstream_v3_1" / str(b_rel)) if isinstance(b_rel, str) else None
        else:
            body_abs_paths[sv_id] = None

    # Build comparison pool (readable & pass_keyword_filter) + out-of-filter locked X1 blobs
    pool_mask = (bi["readable_body"] & bi["pass_keyword_filter"]) | bi["is_x1_locked"]
    pool_df = bi[pool_mask].copy()
    x1_out_of_filter_df = bi[bi["is_x1_locked"] & (~(bi["readable_body"] & bi["pass_keyword_filter"]))]

    tasks: list[tuple[str, str, str, str | None, str | None, str | None]] = []
    for row in pool_df.itertuples(index=False):
        raw_sha = str(row.raw_blob_sha256)
        sv_id = str(row.source_version_id)
        tasks.append(
            (
                raw_sha,
                str(row.source_id),
                str(root / raw_rel_paths[raw_sha]),
                body_abs_paths[sv_id],
                str(row.v2_text_sha256) if isinstance(row.v2_text_sha256, str) else None,
                sv_id,
            )
        )
    tasks.sort(key=lambda t: t[0])

    parsed_texts: dict[str, dict[str, Any]] = {}
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for res in pool.map(_parse_blob_text_worker, tasks, chunksize=64):
                parsed_texts[res["raw_blob_sha256"]] = res
    else:
        for t in tasks:
            res = _parse_blob_text_worker(t)
            parsed_texts[res["raw_blob_sha256"]] = res

    pool_records: list[dict[str, Any]] = []
    empty_title_count = 0
    short_title_count = 0
    empty_body_count = 0

    for row in pool_df.itertuples(index=False):
        raw_sha = str(row.raw_blob_sha256)
        sv_id = str(row.source_version_id)
        txt_info = parsed_texts[raw_sha]
        title = str(txt_info["title"])
        body = str(txt_info["body"])
        if not title.strip():
            empty_title_count += 1
        elif len(title.strip()) < 10:
            short_title_count += 1
        if not body.strip():
            empty_body_count += 1

        pool_records.append(
            {
                "source_version_id": sv_id,
                "raw_blob_sha256": raw_sha,
                "source_id": str(row.source_id),
                "canonical_or_final_url": sv_urls[sv_id],
                "readable_body": bool(row.readable_body),
                "pass_keyword_filter": bool(row.pass_keyword_filter),
                "filter_reason_code": str(row.filter_reason_code),
                "v2_text_sha256": str(row.v2_text_sha256) if isinstance(row.v2_text_sha256, str) else None,
                "v2_exact_cluster_id": str(row.v2_exact_cluster_id) if isinstance(row.v2_exact_cluster_id, str) else None,
                "published_at_utc": str(row.published_at_utc) if isinstance(row.published_at_utc, str) else None,
                "published_month_vn": str(row.published_month_vn),
                "evidence_observed_at_utc": str(row.evidence_observed_at_utc) if isinstance(row.evidence_observed_at_utc, str) else None,
                "evidence_observed_basis": str(row.evidence_observed_basis) if isinstance(row.evidence_observed_basis, str) else None,
                "is_x1_dev": bool(row.is_x1_dev),
                "is_x1_gold": bool(row.is_x1_gold),
                "is_x1_locked": bool(row.is_x1_locked),
                "cluster_overlaps_x1": bool(row.cluster_overlaps_x1),
                "title": title,
                "body": body,
            }
        )

    grouped = build_story_groups_from_records(pool_records, review_decisions_path=review_decisions_path)
    pool_meta_by_sv = {
        str(grouped["recs"][i]["source_version_id"]): {
            **grouped["member_meta"][i],
            "canonical_url": grouped["recs"][i].get("canonical_url"),
            "publisher_article_id": grouped["recs"][i].get("publisher_article_id"),
        }
        for i in range(len(grouped["recs"]))
    }

    # Construct frame.parquet with 1 row per verified source_version_id in blob_inventory
    frame_rows: list[dict[str, Any]] = []
    for row in bi.sort_values(["source_id", "source_version_id", "raw_blob_sha256"]).itertuples(index=False):
        sv_id = str(row.source_version_id)
        pmeta = pool_meta_by_sv.get(sv_id)
        if pmeta is not None:
            sg_id = pmeta["story_group_id"]
            wid = pmeta["window_id"]
            elig = bool(pmeta["eligible"])
            rcode = str(pmeta["reason_code"])
            is_rep = bool(pmeta["is_representative"])
            part = str(pmeta["split_partition"])
            cross_src = bool(pmeta["is_cross_source_group"])
            m_reason = str(pmeta["merge_reason"])
            g_size = int(pmeta["group_size"])
            canon_url = pmeta["canonical_url"]
            pub_art_id = pmeta["publisher_article_id"]
        else:
            canon_url, pub_art_id = normalize_article_url(sv_urls[sv_id], str(row.source_id))
            sg_id = None
            wid = _window_for_month(str(row.published_month_vn))
            elig = False
            rcode = str(row.filter_reason_code)
            is_rep = False
            part = "EXCLUDED_FILTER"
            cross_src = False
            m_reason = "NOT_GROUPED"
            g_size = 0

        frame_rows.append(
            {
                "source_version_id": sv_id,
                "doc_version_id": sv_id,
                "story_group_id": sg_id,
                "source_id": str(row.source_id),
                "window_id": wid,
                "published_month_vn": str(row.published_month_vn),
                "raw_sha256": str(row.raw_blob_sha256),
                "clean_text_sha256": str(row.v2_text_sha256) if isinstance(row.v2_text_sha256, str) else None,
                "evidence_observed_at": str(row.evidence_observed_at_utc) if isinstance(row.evidence_observed_at_utc, str) else None,
                "observed_basis": str(row.evidence_observed_basis) if isinstance(row.evidence_observed_basis, str) else None,
                "eligible": elig,
                "reason_code": rcode,
                "is_representative": is_rep,
                "split_partition": part,
                "is_cross_source_group": cross_src,
                "merge_reason": m_reason,
                "group_size": g_size,
                "v2_exact_cluster_id": str(row.v2_exact_cluster_id) if isinstance(row.v2_exact_cluster_id, str) else None,
                "canonical_url": canon_url,
                "publisher_article_id": pub_art_id,
                "is_x1_dev": bool(row.is_x1_dev),
                "is_x1_gold": bool(row.is_x1_gold),
                "is_x1_locked": bool(row.is_x1_locked),
            }
        )

    frame_df = pd.DataFrame(frame_rows).sort_values(["source_id", "source_version_id"]).reset_index(drop=True)
    story_df = pd.DataFrame(grouped["story_group_rows"]).sort_values("story_group_id").reset_index(drop=True)
    suspect_df = pd.DataFrame(
        grouped["suspect_rows"],
        columns=[
            "pair_id",
            "left_cluster_id",
            "right_cluster_id",
            "left_source",
            "right_source",
            "left_date",
            "right_date",
            "left_title",
            "right_title",
            "body_j5",
            "title_j2",
            "body_cos",
            "delta_days",
            "matched_rule",
            "involves_x1",
            "same_final_group",
            "conflict_flag",
            "review_decision",
            "review_note",
        ],
    )

    # Hard self-checks before writing outputs
    assert len(frame_df) == len(bi), "frame.parquet row count mismatch"
    assert frame_df["source_version_id"].is_unique, "Duplicate source_version_id in frame.parquet"
    direct_x1_overlap_count = int((frame_df["eligible"] & (frame_df["is_x1_locked"] | (frame_df["split_partition"] == "X1_PILOT"))).sum())
    assert direct_x1_overlap_count == 0, "Direct X1 overlap found inside eligible v4 rows!"

    nh_matrix, min_cell, all_strata_ge_4, shortfalls = _count_nh_matrix(story_df)
    conflicts = grouped["conflict_pairs"]
    unreviewed_count = int(grouped["unreviewed_pair_count"])

    if conflicts:
        gate_status = "BLOCKED_CONFLICT"
    elif not all_strata_ge_4:
        gate_status = "BLOCKED_STRATUM_SHORTFALL"
    elif unreviewed_count > 0:
        gate_status = "PENDING_HUMAN_REVIEW"
    else:
        gate_status = "READY_FOR_LOCK_APPROVAL"

    out_path = out_dir or (root / "outputs/v4_step1_frame")
    if out_path.exists() and not overwrite:
        raise FileExistsError(f"Output directory exists (pass --overwrite or a new --out-dir): {out_path}")
    out_path.mkdir(parents=True, exist_ok=True)

    output_hashes: dict[str, str] = {}
    pq.write_table(pa.Table.from_pandas(frame_df, preserve_index=False), out_path / "frame.parquet", compression="snappy")
    output_hashes["frame.parquet"] = sha256_file(out_path / "frame.parquet")

    pq.write_table(
        pa.Table.from_pandas(story_df, preserve_index=False),
        out_path / "story_groups.parquet",
        compression="snappy",
    )
    output_hashes["story_groups.parquet"] = sha256_file(out_path / "story_groups.parquet")

    suspect_df.to_csv(out_path / "suspect_duplicates.csv", index=False, encoding="utf-8", lineterminator="\n")
    output_hashes["suspect_duplicates.csv"] = sha256_file(out_path / "suspect_duplicates.csv")

    git_commit, git_dirty = get_git_info(root)
    input_hashes: dict[str, Any] = {
        "outputs/v4_dev_inventory/blob_inventory.parquet": actual_inv_sha,
        "outputs/v4_dev_inventory/output_hashes.json": sha256_file(inv_hashes_path),
        "data/evolving_kg_downstream_v3_1/tables/source_versions.parquet": sha256_file(sv_path),
        "data/evolving_kg_downstream_v3_1/tables/body_variants.parquet": sha256_file(bv_path),
        "data/evolving_kg_downstream_v3_1/tables/raw_inventory.parquet": sha256_file(ri_path),
        "docs/superpowers/plans/2026-11-24-v4-step1-story-group-frame-brief.md": sha256_file(brief_step1),
        "docs/superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md": sha256_file(brief_open),
        "x1/run_manifest.json": x1_check["run_manifest_sha256"],
        "x1/sample_manifest.json": x1_check["sample_manifest_sha256"],
    }
    if review_decisions_path is not None:
        input_hashes["review_decisions_csv"] = sha256_file(review_decisions_path)

    group_partition_counts = {str(k): int(v) for k, v in story_df["split_partition"].value_counts().sort_index().items()}
    group_reason_counts = {str(k): int(v) for k, v in story_df["reason_code"].value_counts().sort_index().items()}
    merge_rule_counts = dict(sorted(Counter(link["rule"] for link in grouped["merge_links"]).items()))

    report: dict[str, Any] = {
        "rule_version": STEP1_RULE_VERSION,
        "tuoitre_parser_version": TUOITRE_PARSER_VERSION,
        "out_dir": str(out_path),
        "git": {"commit": git_commit, "dirty": git_dirty},
        "scientific_certification": False,
        "verification_tier": "EXECUTED (Dev Step 1 Frame Construction; pending human review & lock)",
        "input_hashes": input_hashes,
        "x1_verification": {
            "verify_sample": x1_check["verify_report"],
            "x1_locked_blobs_in_inventory": int(bi["is_x1_locked"].sum()),
            "x1_dev_blobs": int(bi["is_x1_dev"].sum()),
            "x1_gold_blobs": int(bi["is_x1_gold"].sum()),
            "x1_out_of_filter_blobs": int(len(x1_out_of_filter_df)),
            "x1_out_of_filter_blob_shas": sorted(x1_out_of_filter_df["raw_blob_sha256"].astype(str).tolist()),
        },
        "pool_summary": {
            "total_verified_blobs": int(len(frame_df)),
            "v4_in_filter_candidate_blobs": int((bi["readable_body"] & bi["pass_keyword_filter"]).sum()),
            "comparison_pool_blobs": int(len(pool_df)),
            "excluded_non_pool_blobs": int(len(frame_df) - len(pool_df)),
            "empty_title_count": empty_title_count,
            "short_title_lt10_count": short_title_count,
            "empty_body_count": empty_body_count,
        },
        "grouping_summary": {
            "story_groups_total": int(len(story_df)),
            "cross_source_groups": int(story_df["is_cross_source_group"].sum()),
            "merge_links_applied_by_rule": merge_rule_counts,
            "near_dup_pair_hits_by_rule": grouped["rule_hit_counts"],
            "group_counts_by_partition": group_partition_counts,
            "group_counts_by_reason": group_reason_counts,
            "direct_x1_overlap_in_eligible_v4": direct_x1_overlap_count,
        },
        "nh_eligible_matrix": nh_matrix,
        "min_cell_nh": min_cell,
        "all_strata_ge_4": all_strata_ge_4,
        "shortfall_strata": shortfalls,
        "suspect_review_summary": {
            "total_suspect_pairs": int(len(suspect_df)),
            "x1_suspect_pairs": int(grouped["x1_suspect_pair_count"]),
            "groups_locked_by_x1_suspect": int(story_df["locked_by_x1_suspect"].sum()),
            "unreviewed_suspect_pairs": unreviewed_count,
            "review_decisions_applied": int(grouped["review_decisions_applied"]),
            "conflict_cases": conflicts,
        },
        "gate_status": gate_status,
        "output_hashes": output_hashes,
    }

    report_path = out_path / "frame_report.json"
    report_bytes = canonical_json(report).encode("utf-8")
    report_path.write_bytes(report_bytes)
    output_hashes["frame_report.json"] = hashlib.sha256(report_bytes).hexdigest()

    md_lines = _render_frame_report_md(report, suspect_df)
    md_path = out_path / "frame_report.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    output_hashes["frame_report.md"] = sha256_file(md_path)

    (out_path / "output_hashes.json").write_text(
        json.dumps(output_hashes, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return report


def _render_frame_report_md(report: dict[str, Any], suspect_df: pd.DataFrame) -> list[str]:
    lines = [
        "# Báo cáo Bước 1 (v4): Dựng `story_group_id` & Khung Mẫu `frame.parquet`",
        "",
        f"- **Phiên bản quy tắc:** `{report['rule_version']}` · **Parser Tuổi Trẻ:** `{report['tuoitre_parser_version']}`",
        f"- **Git:** `{report['git']['commit']}` (dirty=`{report['git']['dirty']}`)",
        f"- **Trạng thái cổng khóa khung:** **`{report['gate_status']}`**",
        "",
        "## 1. Quy mô đầu vào & Kiểm giao X1",
        f"- Tổng số `source_version_id` đối chiếu: `{report['pool_summary']['total_verified_blobs']}`",
        f"- Ứng viên v4 trong sàng (`readable_body & pass_keyword_filter`): `{report['pool_summary']['v4_in_filter_candidate_blobs']}`",
        f"- Đối chứng X1 ngoài sàng giữ lại để so trùng: `{report['x1_verification']['x1_out_of_filter_blobs']}`",
        f"- Tổng vùng so trùng: `{report['pool_summary']['comparison_pool_blobs']}` (`empty_title={report['pool_summary']['empty_title_count']}`, `empty_body={report['pool_summary']['empty_body_count']}`)",
        "",
        "## 2. Kết quả gom nhóm 3 tầng",
        f"- Tổng số `story_group_id` trong vùng so trùng: `{report['grouping_summary']['story_groups_total']}` (xuyên nguồn: `{report['grouping_summary']['cross_source_groups']}`)",
        f"- Liên kết gộp đã áp dụng theo luật: `{json.dumps(report['grouping_summary']['merge_links_applied_by_rule'], ensure_ascii=False)}`",
        f"- Số cặp gần trùng/vùng xám theo luật: `{json.dumps(report['grouping_summary']['near_dup_pair_hits_by_rule'], ensure_ascii=False)}`",
        f"- Phân bố nhóm theo vùng: `{json.dumps(report['grouping_summary']['group_counts_by_partition'], ensure_ascii=False)}`",
        f"- **Giao trực tiếp giữa nhóm đủ điều kiện v4 và X1:** `{report['grouping_summary']['direct_x1_overlap_in_eligible_v4']}`",
        "",
        "## 3. Bảng đếm `N_h` trên 6 tầng (`2 nguồn × 3 cửa sổ`)",
        "",
        "| Nguồn | `CW1` (`2025-03..08`) | `CW2` (`2025-09..2026-02`) | `CW3` (`2026-03..08`) |",
        "|---|---:|---:|---:|",
    ]
    for src in SOURCES:
        row = report["nh_eligible_matrix"][src]
        lines.append(f"| `{src}` | {row['CW1']} | {row['CW2']} | {row['CW3']} |")
    lines.extend(
        [
            "",
            f"- `min_cell_nh = {report['min_cell_nh']}` · `all_strata_ge_4 = {report['all_strata_ge_4']}`",
            "",
            "## 4. Hàng chờ rà tay (`suspect_duplicates.csv`)",
            f"- Tổng cặp vùng xám: `{report['suspect_review_summary']['total_suspect_pairs']}`",
            f"- Cặp dính X1 (`involves_x1`): `{report['suspect_review_summary']['x1_suspect_pairs']}` (khóa `{report['suspect_review_summary']['groups_locked_by_x1_suspect']}` nhóm ngoài X1)",
            f"- Cặp chưa rà (`review_decision` trống): `{report['suspect_review_summary']['unreviewed_suspect_pairs']}`",
            f"- Ca mâu thuẫn (`SEPARATE` bị nối gián tiếp): `{len(report['suspect_review_summary']['conflict_cases'])}`",
            "",
            "## 5. Hash đầu ra (SHA-256)",
        ]
    )
    for name, digest in sorted(report["output_hashes"].items()):
        lines.append(f"- `{name}`: `{digest}`")
    if not suspect_df.empty:
        lines.extend(["", "## 6. Mẫu đầu hàng chờ rà tay (chỉ tiêu đề, tối đa 10 dòng)"])
        lines.append("| `pair_id` | Nguồn trái / phải | Ngày | `body_j5` | `body_cos` | `title_j2` | `involves_x1` | Tiêu đề trái vs phải |")
        lines.append("|---|---|---|---:|---:|---:|---|---|")
        for r in suspect_df.head(10).itertuples(index=False):
            lt = str(r.left_title).replace("|", "/")[:60]
            rt = str(r.right_title).replace("|", "/")[:60]
            lines.append(
                f"| `{r.pair_id}` | `{r.left_source}` / `{r.right_source}` | `{r.left_date}` / `{r.right_date}` | "
                f"{r.body_j5:.3f} | {r.body_cos:.3f} | {r.title_j2:.3f} | `{r.involves_x1}` | {lt} ‖ {rt} |"
            )
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "outputs/v4_step1_frame")
    parser.add_argument("--review-decisions", type=Path, default=None)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    report = run_step1_frame(
        root=ROOT,
        out_dir=args.out_dir,
        review_decisions_path=args.review_decisions,
        workers=args.workers,
        overwrite=args.overwrite,
    )
    print(
        json.dumps(
            {
                "out_dir": report["out_dir"],
                "gate_status": report["gate_status"],
                "story_groups_total": report["grouping_summary"]["story_groups_total"],
                "nh_eligible_matrix": report["nh_eligible_matrix"],
                "suspect_review_summary": report["suspect_review_summary"],
                "output_hashes": report["output_hashes"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
