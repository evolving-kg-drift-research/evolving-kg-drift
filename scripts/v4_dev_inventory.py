"""Read-only Dev v4 Inventory across Stage 4.4 raw blobs, v3.1 tables, and locked X1 sample.

Does NOT modify any raw data, Stage 4.3 artifacts, v3.1 tables, protocol, or locked X1 files.
Outputs deterministic inventory tables (Table 1: source x month; Table 2: product_line_or_subject
x period x open/close evidence) and an 8-item audit report under outputs/v4_dev_inventory/.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import canonical_json, sha256_file, sha256_text, stable_id  # noqa: E402
from kg_pipeline.tuoitre_parser_v2 import (  # noqa: E402
    PARSER_VERSION as TUOITRE_PARSER_VERSION,
    ParseError as TuoitreParseError,
    matches_domain_keywords,
    parse_tuoitre,
)
from temporal.evidence_time import (  # noqa: E402
    extract_publisher_published_at,
    parse_aware,
    resolve_document_time,
    tuoitre_url_published_at,
)

VN_TZ = timezone(timedelta(hours=7))
CHROME_FLAG = "SHORT_BODY_LT_200_CHARS"
MIN_BODY_CHARS = 200
MAX_SNIPPET_CHARS = 240
V4_INVENTORY_VERSION = "v4_dev_inventory_1.0"

STATUS_VERIFIED = "đã xác minh"
STATUS_MISSING_START = "thiếu đầu"
STATUS_MISSING_END = "thiếu cuối"
STATUS_UNRESOLVED = "chưa phân giải"

_DATE_MODIFIED_RE = re.compile(r'"dateModified"\s*:\s*"([^"]+)"')
_TITLE_TAG_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?。\n])\s+|\n+")

# Deterministic candidate subject/product-line registry for Table 2 pre-annotation inventory.
# Format: (canonical_subject, category, default_scope, regex_pattern)
LIFECYCLE_SUBJECT_SPECS: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
    ("Windows 10", "product_platform", "os_support_lifecycle", re.compile(r"\bWindows\s*10\b", re.I)),
    ("Windows 11", "product_platform", "os_support_lifecycle", re.compile(r"\bWindows\s*11\b", re.I)),
    ("iOS", "product_platform", "os_release_lifecycle", re.compile(r"\biOS(?:\s*\d+(?:\.\d+)?)?\b")),
    ("Android", "product_platform", "os_release_lifecycle", re.compile(r"\bAndroid(?:\s*\d+(?:\.\d+)?)?\b")),
    ("macOS", "product_platform", "os_release_lifecycle", re.compile(r"\bmacOS(?:\s*\d+(?:\.\d+)?)?\b", re.I)),
    ("Ubuntu", "product_platform", "os_support_lifecycle", re.compile(r"\bUbuntu(?:\s*\d+\.\d+)?\b", re.I)),
    ("Kubernetes", "product_platform", "platform_api_lifecycle", re.compile(r"\bKubernetes\b", re.I)),
    ("ChatGPT / GPT", "ai_service_model", "model_service_lifecycle", re.compile(r"\b(?:ChatGPT|GPT-4o?|GPT-4\.5|GPT-5|o1(?:-pro)?|o3(?:-mini)?)\b", re.I)),
    ("Google Gemini", "ai_service_model", "model_service_lifecycle", re.compile(r"\bGemini(?:\s*\d+(?:\.\d+)?)?(?:\s*(?:Pro|Flash|Ultra))?\b")),
    ("Anthropic Claude", "ai_service_model", "model_service_lifecycle", re.compile(r"\bClaude(?:\s*\d+(?:\.\d+)?)?(?:\s*(?:Sonnet|Opus|Haiku))?\b")),
    ("Microsoft Copilot", "ai_service_model", "service_lifecycle", re.compile(r"\bCopilot\b", re.I)),
    ("xAI Grok", "ai_service_model", "model_service_lifecycle", re.compile(r"\bGrok(?:\s*\d+(?:\.\d+)?)?\b")),
    ("DeepSeek", "ai_service_model", "model_service_lifecycle", re.compile(r"\bDeepSeek(?:-R1|-V\d+)?\b", re.I)),
    ("Meta Llama", "ai_service_model", "model_service_lifecycle", re.compile(r"\bLlama\s*\d+(?:\.\d+)?\b", re.I)),
    ("OpenAI", "org_leadership", "ceo_role", re.compile(r"\bOpenAI\b")),
    ("Intel", "org_leadership", "ceo_role", re.compile(r"\bIntel\b")),
    ("Apple", "org_leadership", "ceo_role", re.compile(r"\bApple\b")),
    ("Microsoft", "org_leadership", "ceo_role", re.compile(r"\bMicrosoft\b")),
    ("Google", "org_leadership", "ceo_role", re.compile(r"\bGoogle\b")),
    ("Meta", "org_leadership", "ceo_role", re.compile(r"\bMeta\b")),
    ("Nvidia", "org_leadership", "ceo_role", re.compile(r"\bNvidia\b", re.I)),
    ("Samsung", "org_leadership", "ceo_role", re.compile(r"\bSamsung(?:\s+Electronics)?\b", re.I)),
    ("FPT", "org_leadership", "ceo_role", re.compile(r"\bFPT\b")),
    ("Viettel", "org_leadership", "ceo_role", re.compile(r"\bViettel\b", re.I)),
    ("VNPT", "org_leadership", "ceo_role", re.compile(r"\bVNPT\b")),
)

_LEADERSHIP_ROLE_RE = re.compile(
    r"\b(?:CEO|tổng giám đốc|giám đốc điều hành|quyền CEO|đồng CEO|co-CEO)\b",
    re.I,
)
_LEADERSHIP_OPEN_CUE_RE = re.compile(
    r"\b(?:bổ\s+nhiệm|nhậm\s+chức|giữ\s+chức|tiếp\s+quản\s+(?:ghế|vị\s+trí)|"
    r"kế\s+nhiệm\s+(?:chức|ghế|vị\s+trí)|được\s+chọn\s+làm\s+(?:CEO|tổng\s+giám\s+đốc))\b",
    re.I,
)
_LEADERSHIP_CLOSE_CUE_RE = re.compile(
    r"\b(?:từ\s+chức|nghỉ\s+hưu|rời\s+ghế|rời\s+vị\s+trí\s+(?:CEO|tổng\s+giám\s+đốc)|"
    r"miễn\s+nhiệm|bãi\s+nhiệm|sa\s+thải\s+(?:CEO|tổng\s+giám\s+đốc)|thay\s+cho\s+người\s+tiền\s+nhiệm)\b",
    re.I,
)
_OPEN_CUE_RE = re.compile(
    r"\b(?:ra\s+mắt|phát\s+hành|trình\s+làng|chính\s+thức\s+(?:ra\s+mắt|phát\s+hành|triển\s+khai|hoạt\s+động|hỗ\s+trợ)|"
    r"tích\s+hợp\s+vào|trở\s+thành\s+(?:lựa\s+chọn\s+|phiên\s+bản\s+)?mặc\s+định)\b",
    re.I,
)
_CLOSE_CUE_RE = re.compile(
    r"\b(?:ngừng\s+hỗ\s+trợ|kết\s+thúc\s+hỗ\s+trợ|khai\s+tử|ngừng\s+cung\s+cấp|ngừng\s+hoạt\s+động|"
    r"chấm\s+dứt\s+hỗ\s+trợ|ngừng\s+phục\s+vụ|ngừng\s+bán|ngừng\s+phát\s+hành|gỡ\s+bỏ|thu\s+hồi|hết\s+hiệu\s+lực)\b",
    re.I,
)
_SWAP_CUE_RE = re.compile(
    r"\b(?:thay\s+cho\s+người\s+tiền\s+nhiệm|thay\s+thế\s+(?:CEO|tổng\s+giám\s+đốc|người\s+tiền\s+nhiệm))\b",
    re.I,
)
_SPECULATIVE_CUE_RE = re.compile(
    r"\b(?:dự\s+kiến|có\s+thể|được\s+cho\s+là|tin\s+đồn|đồn\s+đoán|sắp\s+(?:ra\s+mắt|ngừng|thay)|"
    r"kế\s+hoạch|xem\s+xét|đang\s+đàm\s+phán|nhiều\s+khả\s+năng|nếu|chờ\s+đợi)\b",
    re.I,
)
_DIGEST_BYLINE_RE = re.compile(r"^\s*[\w\s\-]+(?:\(theo\s+[^)]+\)|tổng\s+hợp)\b", re.I)
_COMPETITOR_MENTION_RE = re.compile(
    r"(?:cạnh\s+tranh\s+với|đối\s+đầu\s+với|so\s+với|vượt\s+qua(?:\s+các\s+đối\s+thủ\s+như)?)\s+[^.!?;]*$",
    re.I,
)
_SUPPORT_SCOPE_RE = re.compile(r"\b(?:ESU|hỗ\s+trợ\s+mở\s+rộng|hỗ\s+trợ\s+tiêu\s+chuẩn|bảo\s+mật|standard\s+support)\b", re.I)
_VERSION_SCOPE_RE = re.compile(r"\b(?:mặc\s+định|default|phiên\s+bản|API|kênh\s+ổn\s+định|beta)\b", re.I)
_GENERIC_SUBJECT_ONLY_RE = re.compile(r"^\s*(?:ông|bà|công ty này|hãng này|người này)\s*$", re.I)


@dataclass(frozen=True)
class X1LockedReference:
    """Locked X1 Gold + Dev article identifiers for overlap exclusion."""

    sample_dir: Path
    config_sha256: str
    sample_manifest_sha256: str
    gold_adjudicated_sha256: str | None
    verified_file_count: int
    dev_item_ids: frozenset[str]
    gold_item_ids: frozenset[str]
    dev_text_shas: frozenset[str]
    gold_text_shas: frozenset[str]
    dev_raw_shas: frozenset[str]
    gold_raw_shas: frozenset[str]
    dev_body_variant_ids: frozenset[str]
    gold_body_variant_ids: frozenset[str]


def _load_x1_locked_reference(root: Path) -> X1LockedReference:
    sample_dir = root / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0"
    run_manifest_path = sample_dir / "run_manifest.json"
    sample_manifest_path = sample_dir / "sample_manifest.json"
    if not run_manifest_path.is_file() or not sample_manifest_path.is_file():
        raise FileNotFoundError(f"Missing locked X1 sample manifests in {sample_dir}")
    run_manifest = json.loads(run_manifest_path.read_text(encoding="utf-8"))
    sample_manifest = json.loads(sample_manifest_path.read_text(encoding="utf-8"))
    for rel, expected in run_manifest["outputs"].items():
        fpath = sample_dir / rel
        if not fpath.is_file() or sha256_file(fpath) != expected:
            raise ValueError(f"X1 locked file hash mismatch: {rel}")

    def extract_split(rows: list[dict[str, Any]]) -> tuple[frozenset[str], frozenset[str], frozenset[str], frozenset[str]]:
        item_ids = frozenset(r["item_id"] for r in rows)
        text_shas = frozenset(r["text_sha256"] for r in rows)
        raw_shas = frozenset(
            r["item_id"].split(":", 1)[1]
            for r in rows
            if r["item_id"].startswith("tuoitre_v2:")
        )
        bv_ids = frozenset(
            r["item_id"]
            for r in rows
            if r["item_id"].startswith("bodyvariant_")
        )
        return item_ids, text_shas, raw_shas, bv_ids

    dev_ids, dev_txt, dev_raw, dev_bv = extract_split(sample_manifest["dev"])
    gold_ids, gold_txt, gold_raw, gold_bv = extract_split(sample_manifest["gold"])
    gold_adj = sample_dir / "gold_adjudicated.csv"
    return X1LockedReference(
        sample_dir=sample_dir,
        config_sha256=sample_manifest["config_sha256"],
        sample_manifest_sha256=run_manifest["outputs"]["sample_manifest.json"],
        gold_adjudicated_sha256=sha256_file(gold_adj) if gold_adj.is_file() else None,
        verified_file_count=len(run_manifest["outputs"]),
        dev_item_ids=dev_ids,
        gold_item_ids=gold_ids,
        dev_text_shas=dev_txt,
        gold_text_shas=gold_txt,
        dev_raw_shas=dev_raw,
        gold_raw_shas=gold_raw,
        dev_body_variant_ids=dev_bv,
        gold_body_variant_ids=gold_bv,
    )


def _extract_date_modified(html_bytes: bytes) -> datetime | None:
    text = html_bytes.decode("utf-8", errors="replace")
    match = _DATE_MODIFIED_RE.search(text)
    if not match:
        return None
    return parse_aware(match.group(1))


def _is_error_or_redirect_page(url: str | None, html_bytes: bytes, body_text: str | None) -> str | None:
    url_str = url or ""
    if url_str and ("esportsfan.net" in url_str or ("vnexpress.net" not in url_str and "tuoitre.vn" not in url_str)):
        return "SOURCE_NOT_ALLOWED_EXTERNAL_REDIRECT"
    if url_str.endswith("/404.html") or "/404" in url_str:
        return "HTTP_404_PAGE"
    head = html_bytes[:8192].decode("utf-8", errors="replace")
    title_match = _TITLE_TAG_RE.search(head)
    title = title_match.group(1).strip().lower() if title_match else ""
    if "504 gateway" in title or "406 not acceptable" in head.lower():
        return "HTTP_ERROR_PAGE"
    if "wayback machine" in title and (not body_text or len(body_text) < MIN_BODY_CHARS):
        return "WAYBACK_INTERSTITIAL_ERROR"
    return None


def _parse_tuoitre_blob_worker(args: tuple[str, str, str | None]) -> dict[str, Any]:
    raw_sha, blob_abs_path, canonical_url = args
    raw_bytes = Path(blob_abs_path).read_bytes()
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    if actual_sha != raw_sha:
        raise ValueError(f"Raw blob SHA-256 mismatch for {blob_abs_path}: expected {raw_sha}, got {actual_sha}")
    modified_dt = _extract_date_modified(raw_bytes)
    url_dt = tuoitre_url_published_at(canonical_url)
    try:
        parsed = parse_tuoitre(raw_bytes.decode("utf-8", errors="strict"))
        pub_dt = parse_aware(parsed["published_at"])
        text = parsed["text"]
        text_sha = sha256_text(text)
        return {
            "raw_blob_sha256": raw_sha,
            "raw_sha_verified": True,
            "parse_error": None,
            "published_at_utc": pub_dt.isoformat() if pub_dt else None,
            "published_raw": parsed["published_at"],
            "date_modified_utc": modified_dt.isoformat() if modified_dt else None,
            "url_published_at_utc": url_dt.isoformat() if url_dt else None,
            "title": parsed["title"],
            "text": text,
            "text_chars": len(text),
            "text_sha256": text_sha,
        }
    except TuoitreParseError as exc:
        pub_info = extract_publisher_published_at(raw_bytes)
        return {
            "raw_blob_sha256": raw_sha,
            "raw_sha_verified": True,
            "parse_error": str(exc),
            "published_at_utc": pub_info[0].isoformat() if pub_info else None,
            "published_raw": pub_info[1] if pub_info else None,
            "date_modified_utc": modified_dt.isoformat() if modified_dt else None,
            "url_published_at_utc": url_dt.isoformat() if url_dt else None,
            "title": None,
            "text": None,
            "text_chars": 0,
            "text_sha256": None,
        }
    except UnicodeDecodeError:
        return {
            "raw_blob_sha256": raw_sha,
            "raw_sha_verified": True,
            "parse_error": "UNICODE_DECODE_ERROR",
            "published_at_utc": None,
            "published_raw": None,
            "date_modified_utc": modified_dt.isoformat() if modified_dt else None,
            "url_published_at_utc": url_dt.isoformat() if url_dt else None,
            "title": None,
            "text": None,
            "text_chars": 0,
            "text_sha256": None,
        }


def _parse_vnexpress_blob_worker(args: tuple[str, str, str | None, str | None]) -> dict[str, Any]:
    raw_sha, blob_abs_path, canonical_url, body_abs_path = args
    raw_bytes = Path(blob_abs_path).read_bytes()
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    if actual_sha != raw_sha:
        raise ValueError(f"Raw blob SHA-256 mismatch for {blob_abs_path}: expected {raw_sha}, got {actual_sha}")
    pub_info = extract_publisher_published_at(raw_bytes)
    modified_dt = _extract_date_modified(raw_bytes)
    body_text: str | None = None
    if body_abs_path and Path(body_abs_path).is_file():
        body_text = Path(body_abs_path).read_text(encoding="utf-8")
    error_flag = _is_error_or_redirect_page(canonical_url, raw_bytes, body_text)
    return {
        "raw_blob_sha256": raw_sha,
        "raw_sha_verified": True,
        "error_page_flag": error_flag,
        "published_at_utc": pub_info[0].isoformat() if pub_info else None,
        "published_raw": pub_info[1] if pub_info else None,
        "published_source": pub_info[2] if pub_info else None,
        "date_modified_utc": modified_dt.isoformat() if modified_dt else None,
        "text": body_text,
        "text_chars": len(body_text) if body_text is not None else 0,
        "text_sha256": sha256_text(body_text) if body_text is not None else None,
    }


def _bounded_snippet(sentence: str, max_chars: int = MAX_SNIPPET_CHARS) -> str:
    clean = re.sub(r"\s+", " ", sentence).strip()
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 3].rstrip() + "..."


def _classify_scope(sentence: str, category: str, default_scope: str) -> str:
    if category == "org_leadership":
        return "ceo_role"
    if _SUPPORT_SCOPE_RE.search(sentence):
        return "esu_or_extended_support" if re.search(r"\bESU|mở rộng\b", sentence, re.I) else "standard_support"
    if _VERSION_SCOPE_RE.search(sentence):
        return "default_or_api_version"
    return default_scope


def _leadership_bound_to_subject(clean: str, subj_pattern: re.Pattern[str]) -> bool:
    """Verify the leadership role + action is syntactically tied to the target organization."""
    subj_src = subj_pattern.pattern
    role_src = _LEADERSHIP_ROLE_RE.pattern
    act_src = f"(?:{_LEADERSHIP_OPEN_CUE_RE.pattern}|{_LEADERSHIP_CLOSE_CUE_RE.pattern}|{_SWAP_CUE_RE.pattern})"
    patterns = (
        re.compile(rf"(?:{subj_src})[^.;:!?]{{0,65}}(?:{act_src})[^.;:!?]{{0,45}}(?:{role_src})", re.I),
        re.compile(rf"(?:{subj_src})[^.;:!?]{{0,45}}(?:{role_src})[^.;:!?]{{0,45}}(?:{act_src})", re.I),
        re.compile(rf"(?:{act_src})[^.;:!?]{{0,45}}(?:{role_src})\s+(?:của\s+)?(?:{subj_src})", re.I),
        re.compile(rf"(?:{role_src})\s+(?:của\s+)?(?:{subj_src})[^.;:!?]{{0,45}}(?:{act_src})", re.I),
    )
    return any(p.search(clean) for p in patterns)


def _subject_in_competitor_tail(clean: str, subj_match: re.Match[str]) -> bool:
    """Reject subjects that only appear inside a comparison/competitor clause ('cạnh tranh với X')."""
    prefix = clean[: subj_match.start()]
    return bool(_COMPETITOR_MENTION_RE.search(prefix))


def extract_lifecycle_candidates_from_text(
    text: str,
    *,
    source_id: str,
    source_version_id: str,
    raw_blob_sha256: str,
    exact_cluster_id: str | None,
    v31_exact_cluster_id: str | None = None,
    period: str,
    published_at: str | None,
    evidence_observed_at: str | None,
    evidence_observed_basis: str | None,
    is_x1_locked: bool,
) -> list[dict[str, Any]]:
    """Deterministically extract candidate product-line / leadership open/close evidence rows."""
    candidates: list[dict[str, Any]] = []
    sentences = _SENTENCE_SPLIT_RE.split(text)
    seen_keys: set[tuple[str, str, str]] = set()
    for sentence in sentences:
        clean = re.sub(r"\s+", " ", sentence).strip()
        if len(clean) < 25:
            continue
        # Skip multi-article digest/sidebar link dumps concatenated into a single unpunctuated block
        if _DIGEST_BYLINE_RE.match(clean) and len(clean) > 200 and clean.count(":") >= 2:
            continue
        prod_open = bool(_OPEN_CUE_RE.search(clean))
        prod_close = bool(_CLOSE_CUE_RE.search(clean))
        lead_open = bool(_LEADERSHIP_OPEN_CUE_RE.search(clean))
        lead_close = bool(_LEADERSHIP_CLOSE_CUE_RE.search(clean))
        has_swap = bool(_SWAP_CUE_RE.search(clean))
        if not (prod_open or prod_close or lead_open or lead_close or has_swap):
            continue
        is_speculative = bool(_SPECULATIVE_CUE_RE.search(clean)) or clean.endswith("?")
        for subj, category, default_scope, pattern in LIFECYCLE_SUBJECT_SPECS:
            subj_match = pattern.search(clean)
            if not subj_match:
                continue
            if _subject_in_competitor_tail(clean, subj_match):
                continue
            if category == "org_leadership":
                if not _LEADERSHIP_ROLE_RE.search(clean):
                    continue
                if not _leadership_bound_to_subject(clean, pattern):
                    continue
                subj_open = lead_open
                subj_close = lead_close
                if not (subj_open or subj_close or has_swap):
                    continue
            else:
                subj_open = prod_open
                subj_close = prod_close
                if not (subj_open or subj_close or has_swap):
                    continue
            scope = _classify_scope(clean, category, default_scope)
            if (subj_open and subj_close) or (has_swap and (subj_open or subj_close)):
                role = "both_open_close"
            elif subj_open:
                role = "start_open"
            elif subj_close:
                role = "end_close"
            else:
                role = "ambiguous_cue"
            dedup_key = (subj, scope, role)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            if evidence_observed_at is None:
                prelim_reason = "MISSING_EVIDENCE_OBSERVED_AT"
            elif is_speculative:
                prelim_reason = "SPECULATIVE_OR_PLANNED_CUE"
            elif role == "ambiguous_cue":
                prelim_reason = "AMBIGUOUS_LIFECYCLE_CUE"
            else:
                prelim_reason = "VALID_EVIDENCE_CUE"
            snippet = _bounded_snippet(clean)
            row_id = stable_id(
                "cand",
                {
                    "raw_blob_sha256": raw_blob_sha256,
                    "subject": subj,
                    "scope": scope,
                    "role": role,
                    "snippet_sha256": sha256_text(snippet),
                },
            )
            candidates.append(
                {
                    "candidate_row_id": row_id,
                    "product_line_or_subject": subj,
                    "subject_category": category,
                    "period": period,
                    "state_scope": scope,
                    "evidence_role": role,
                    "is_speculative_cue": is_speculative,
                    "source_id": source_id,
                    "source_version_id": source_version_id,
                    "raw_blob_sha256": raw_blob_sha256,
                    "exact_cluster_id": exact_cluster_id,
                    "v31_exact_cluster_id": v31_exact_cluster_id,
                    "published_at": published_at,
                    "evidence_observed_at": evidence_observed_at,
                    "evidence_observed_basis": evidence_observed_basis,
                    "is_x1_locked": is_x1_locked,
                    "evidence_snippet": snippet,
                    "preliminary_reason": prelim_reason,
                }
            )
    return candidates


def resolve_candidate_statuses(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Assign 4-state status and count same-(subject, state_scope) replacements once per episode.

    Statuses: ``đã xác minh``, ``thiếu đầu``, ``thiếu cuối``, ``chưa phân giải``.
    """
    valid_roles_by_episode: dict[tuple[str, str], set[str]] = defaultdict(set)
    all_rows_by_episode: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    for row in rows:
        key = (row["product_line_or_subject"], row["state_scope"])
        all_rows_by_episode[key].append(row)
        if (
            row["evidence_observed_at"] is not None
            and not row["is_speculative_cue"]
            and not _GENERIC_SUBJECT_ONLY_RE.match(row["product_line_or_subject"])
            and row["evidence_role"] in {"start_open", "end_close", "both_open_close"}
        ):
            valid_roles_by_episode[key].add(row["evidence_role"])

    resolved_rows: list[dict[str, Any]] = []
    for row in rows:
        key = (row["product_line_or_subject"], row["state_scope"])
        ep_roles = valid_roles_by_episode.get(key, set())
        has_valid_start = "start_open" in ep_roles or "both_open_close" in ep_roles
        has_valid_end = "end_close" in ep_roles or "both_open_close" in ep_roles
        same_scope_swap = has_valid_start and has_valid_end

        if row["evidence_observed_at"] is None or row["is_speculative_cue"] or row["evidence_role"] == "ambiguous_cue":
            status = STATUS_UNRESOLVED
            status_reason = row["preliminary_reason"]
            swap_key = None
        elif same_scope_swap:
            status = STATUS_VERIFIED
            status_reason = "BOTH_START_AND_END_IN_SAME_SUBJECT_AND_SCOPE"
            swap_key = f"{row['product_line_or_subject']}|{row['state_scope']}"
        elif row["evidence_role"] == "start_open":
            status = STATUS_MISSING_END
            status_reason = "START_EVIDENCE_ONLY_NO_CLOSE_IN_SAME_SCOPE"
            swap_key = None
        elif row["evidence_role"] == "end_close":
            status = STATUS_MISSING_START
            status_reason = "END_EVIDENCE_ONLY_NO_OPEN_IN_SAME_SCOPE"
            swap_key = None
        else:
            status = STATUS_UNRESOLVED
            status_reason = "UNRESOLVED_EPISODE_STATE"
            swap_key = None

        resolved_rows.append(
            {
                **row,
                "status": status,
                "status_reason": status_reason,
                "same_scope_swap_eligible": same_scope_swap,
                "swap_episode_key": swap_key,
            }
        )

    episode_rows: list[dict[str, Any]] = []
    for (subj, scope), ep_list in sorted(all_rows_by_episode.items()):
        ep_roles = valid_roles_by_episode.get((subj, scope), set())
        has_valid_start = "start_open" in ep_roles or "both_open_close" in ep_roles
        has_valid_end = "end_close" in ep_roles or "both_open_close" in ep_roles
        if has_valid_start and has_valid_end:
            ep_status = STATUS_VERIFIED
            swap_count = 1  # Count at most ONCE per (product_line_or_subject, state_scope)
        elif has_valid_start:
            ep_status = STATUS_MISSING_END
            swap_count = 0
        elif has_valid_end:
            ep_status = STATUS_MISSING_START
            swap_count = 0
        else:
            ep_status = STATUS_UNRESOLVED
            swap_count = 0

        periods = sorted({r["period"] for r in ep_list})
        sources = sorted({r["source_id"] for r in ep_list})
        episode_rows.append(
            {
                "product_line_or_subject": subj,
                "subject_category": ep_list[0]["subject_category"],
                "state_scope": scope,
                "episode_status": ep_status,
                "state_swap_count": swap_count,
                "n_candidate_rows": len(ep_list),
                "n_distinct_blobs": len({r["raw_blob_sha256"] for r in ep_list}),
                "n_distinct_clusters": len({r["exact_cluster_id"] for r in ep_list if r["exact_cluster_id"]}),
                "periods_covered": ",".join(periods),
                "sources": ",".join(sources),
                "has_valid_start": has_valid_start,
                "has_valid_end": has_valid_end,
            }
        )
    return resolved_rows, episode_rows


def build_source_coverage_monthly(blob_df: pd.DataFrame) -> pd.DataFrame:
    """Build Table 1: source x published_month_vn coverage and exclusion ledger."""
    rows: list[dict[str, Any]] = []
    grouped = blob_df.groupby(["source_id", "published_month_vn"], sort=True, dropna=False)
    for (source_id, month), grp in grouped:
        reasons = Counter(r for r in grp["filter_reason_code"] if r != "PASS")
        elig = grp[grp["pass_keyword_filter"]]
        elig_non_x1 = elig[~elig["cluster_overlaps_x1"]]
        rows.append(
            {
                "source_id": str(source_id),
                "published_month_vn": str(month),
                "raw_blobs": int(len(grp)),
                "readable_body": int(grp["readable_body"].sum()),
                "has_published_at": int(grp["has_published_at"].sum()),
                "has_evidence_observed_at": int(grp["has_evidence_observed_at"].sum()),
                "pass_keyword_filter": int(len(elig)),
                "pass_v31_include": int((grp["v31_filter_decision"] == "include").sum()),
                "distinct_v31_exact_cluster_id_all": int(grp["v31_exact_cluster_id"].dropna().nunique()),
                "distinct_v2_clusters_all_readable": int(grp[grp["readable_body"]]["v2_exact_cluster_id"].dropna().nunique()),
                "distinct_v2_clusters_eligible": int(elig["v2_exact_cluster_id"].dropna().nunique()),
                "x1_locked_blobs_in_cell": int(grp["is_x1_locked"].sum()),
                "x1_locked_v2_clusters_eligible": int(elig[elig["cluster_overlaps_x1"]]["v2_exact_cluster_id"].dropna().nunique()),
                "eligible_non_x1_blobs": int(len(elig_non_x1)),
                "eligible_non_x1_v2_clusters": int(elig_non_x1["v2_exact_cluster_id"].dropna().nunique()),
                "verified_story_groups": 0,  # Repo does not yet have v4 story_group_id
                "r02_modified_gt_1h_count": int(grp["r02_modified_gt_1h"].sum()),
                "exclusions_by_reason_json": json.dumps(dict(sorted(reasons.items())), ensure_ascii=False, sort_keys=True),
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(["source_id", "published_month_vn"]).reset_index(drop=True)
    return df


def evaluate_24_group_feasibility(blob_df: pd.DataFrame) -> dict[str, Any]:
    """Check whether 2 sources x 3 common windows x 4 non-X1 groups is feasible."""
    elig_non_x1 = blob_df[blob_df["pass_keyword_filter"] & (~blob_df["cluster_overlaps_x1"])].copy()
    # Canonical 3 equal 6-month windows spanning filter_policy_v1 time_window (2025-03..2026-08)
    windows_6m = (
        ("W1_2025-03_to_2025-08", "2025-03", "2025-08"),
        ("W2_2025-09_to_2026-02", "2025-09", "2026-02"),
        ("W3_2026-03_to_2026-08", "2026-03", "2026-08"),
    )

    def check_windows(windows: tuple[tuple[str, str, str], ...]) -> dict[str, Any]:
        matrix: dict[str, dict[str, int]] = {}
        min_cell = None
        all_ge_4 = True
        for src in ("tuoitre_congnghe", "vnexpress_sohoa"):
            matrix[src] = {}
            sub_src = elig_non_x1[elig_non_x1["source_id"] == src]
            for wname, start_m, end_m in windows:
                sub_w = sub_src[(sub_src["published_month_vn"] >= start_m) & (sub_src["published_month_vn"] <= end_m)]
                cnt = int(sub_w["v2_exact_cluster_id"].dropna().nunique())
                matrix[src][wname] = cnt
                min_cell = cnt if min_cell is None else min(min_cell, cnt)
                if cnt < 4:
                    all_ge_4 = False
        return {"matrix_non_x1_v2_clusters": matrix, "min_cell": min_cell or 0, "all_strata_ge_4": all_ge_4}

    res_6m = check_windows(windows_6m)

    # Also check common months where BOTH sources have >= 1 eligible non-X1 cluster
    src_months = {
        src: set(elig_non_x1[elig_non_x1["source_id"] == src]["published_month_vn"].unique())
        for src in ("tuoitre_congnghe", "vnexpress_sohoa")
    }
    common_months = sorted(src_months["tuoitre_congnghe"] & src_months["vnexpress_sohoa"])
    res_common: dict[str, Any] | None = None
    if len(common_months) >= 3:
        m_min, m_max = common_months[0], common_months[-1]
        # Split common months into 3 balanced non-overlapping contiguous windows
        n = len(common_months)
        k1 = max(1, n // 3)
        k2 = max(k1 + 1, (2 * n) // 3)
        if k2 < n:
            w_common = (
                (f"CW1_{common_months[0]}_to_{common_months[k1 - 1]}", common_months[0], common_months[k1 - 1]),
                (f"CW2_{common_months[k1]}_to_{common_months[k2 - 1]}", common_months[k1], common_months[k2 - 1]),
                (f"CW3_{common_months[k2]}_to_{common_months[-1]}", common_months[k2], common_months[-1]),
            )
            res_common = {
                "common_month_range": [m_min, m_max],
                "common_months": common_months,
                **check_windows(w_common),
            }

    return {
        "policy_6m_windows": res_6m,
        "common_overlap_windows": res_common,
        "story_group_id_verified": False,
        "note": (
            "Counts use v2_exact_cluster_id (normalized body SHA-256 dedup after excluding X1 Dev+Gold clusters); "
            "verified v4 story_group_id (linking reprints/revisions across URLs/sources) is not yet built."
        ),
    }


def _write_parquet_deterministic(path: Path, df: pd.DataFrame) -> str:
    table = pa.Table.from_pandas(df, preserve_index=False)
    pq.write_table(table, path, compression="snappy")
    return sha256_file(path)


def _write_csv_deterministic(path: Path, df: pd.DataFrame) -> str:
    df.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")
    return sha256_file(path)


def run_inventory(
    *,
    root: Path = ROOT,
    out_dir: Path | None = None,
    workers: int = 8,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Execute the complete read-only Dev v4 Inventory and write deterministic outputs."""
    package_dir = root / "data/evolving_kg_downstream_v3_1"
    raw_dir = root / "data/raw/stage_4_4"
    policy_path = root / "config/filter_policy_v1.yaml"
    out_path = out_dir or (root / "outputs/v4_dev_inventory")

    if out_path.exists() and not overwrite:
        raise FileExistsError(f"Output directory already exists (pass --overwrite to replace): {out_path}")
    out_path.mkdir(parents=True, exist_ok=True)

    policy = yaml.safe_load(policy_path.read_bytes())
    keywords: list[str] = list(policy["domain_keywords"])
    win_start = date.fromisoformat(policy["time_window"]["start"])
    win_end = date.fromisoformat(policy["time_window"]["end"])

    x1_ref = _load_x1_locked_reference(root)

    # Load v3.1 tables (read-only) and record SHA-256 hashes
    table_names = (
        "raw_inventory",
        "source_versions",
        "retrievals",
        "document_memberships",
        "document_clusters",
        "body_variants",
        "filter_decisions",
        "extracted_claims",
        "fact_versions",
    )
    input_hashes: dict[str, str] = {
        "config/filter_policy_v1.yaml": sha256_file(policy_path),
        "x1/sample_manifest.json": x1_ref.sample_manifest_sha256,
        "x1/config_sha256": x1_ref.config_sha256,
    }
    tables: dict[str, pd.DataFrame] = {}
    for tname in table_names:
        tpath = package_dir / "tables" / f"{tname}.parquet"
        input_hashes[f"data/evolving_kg_downstream_v3_1/tables/{tname}.parquet"] = sha256_file(tpath)
        tables[tname] = pq.read_table(tpath).to_pandas()

    ri = tables["raw_inventory"].set_index("raw_blob_sha256")
    disk_files = {p.relative_to(root).as_posix() for p in raw_dir.rglob("*") if p.is_file()}
    inv_files = set(ri["relative_path"].astype(str))
    if disk_files != inv_files:
        raise ValueError(
            f"Stage 4.4 disk vs raw_inventory mismatch: extra_on_disk={len(disk_files - inv_files)}, "
            f"missing_on_disk={len(inv_files - disk_files)}"
        )
    sv = tables["source_versions"].dropna(subset=["source_id"]).copy()
    ret = tables["retrievals"].dropna(subset=["source_id"]).copy()
    dm = tables["document_memberships"].set_index("raw_blob_sha256")
    bv = tables["body_variants"].set_index("body_variant_id")
    fd = tables["filter_decisions"].set_index("body_variant_id")

    # Deterministic per-blob provenance aggregation prioritizing VERIFIED_ACQUISITION_EVIDENCE
    sv["_is_verified"] = sv["source_version_status"] == "VERIFIED_ACQUISITION_EVIDENCE"
    sv["_is_strict"] = sv["strict_source_input_eligible"].fillna(False).astype(bool)
    sv["_has_ret"] = sv["retrieved_at_real"].notna()
    sv_sorted = sv.sort_values(
        ["raw_blob_sha256", "_is_verified", "_is_strict", "_has_ret", "source_version_id"],
        ascending=[True, False, False, False, True],
    )
    sv_first = sv_sorted.drop_duplicates("raw_blob_sha256", keep="first").set_index("raw_blob_sha256")
    sv_counts = sv_sorted.groupby("raw_blob_sha256")["source_version_id"].nunique().to_dict()

    ret_agg: dict[str, dict[str, Any]] = {}
    for sha_val, grp in ret.groupby("raw_blob_sha256"):
        archives = sorted(t for t in (parse_aware(x) for x in grp["archive_datetime"].dropna()) if t is not None)
        retrieveds = sorted(t for t in (parse_aware(x) for x in grp["retrieved_at_real"].dropna()) if t is not None)
        ret_agg[str(sha_val)] = {
            "n_retrievals": int(len(grp)),
            "archive_min": archives[0] if archives else None,
            "retrieved_min": retrieveds[0] if retrieveds else None,
        }

    # Partition blobs by source_id
    tt_tasks: list[tuple[str, str, str | None]] = []
    vne_tasks: list[tuple[str, str, str | None, str | None]] = []
    blob_meta: dict[str, dict[str, Any]] = {}

    for raw_sha, sv_row in sv_first.iterrows():
        sha_str = str(raw_sha)
        ri_row = ri.loc[sha_str]
        dm_row = dm.loc[sha_str]
        bv_id = dm_row["body_variant_id"] if isinstance(dm_row["body_variant_id"], str) else None
        bv_row = bv.loc[bv_id] if bv_id and bv_id in bv.index else None
        fd_row = fd.loc[bv_id] if bv_id and bv_id in fd.index else None

        rel_blob = str(ri_row["relative_path"])
        abs_blob = str(root / rel_blob)
        canonical_url = str(sv_row["canonical_or_final_url"]) if isinstance(sv_row["canonical_or_final_url"], str) else None
        abs_body: str | None = None
        if bv_row is not None and isinstance(bv_row["body_blob_relative_path"], str):
            abs_body = str(package_dir / bv_row["body_blob_relative_path"])

        qflags = json.loads(bv_row["quality_flags_json"]) if bv_row is not None else []
        rinfo = ret_agg.get(sha_str, {"n_retrievals": 0, "archive_min": None, "retrieved_min": None})
        blob_meta[sha_str] = {
            "raw_blob_sha256": sha_str,
            "source_id": str(sv_row["source_id"]),
            "source_version_id": str(sv_row["source_version_id"]),
            "source_version_status": str(sv_row["source_version_status"]),
            "n_source_versions": int(sv_counts.get(sha_str, 1)),
            "n_retrievals": int(rinfo["n_retrievals"]),
            "canonical_or_final_url": canonical_url,
            "raw_relative_path": rel_blob,
            "raw_bytes": int(ri_row["bytes"]),
            "archive_min": rinfo["archive_min"],
            "retrieved_min": rinfo["retrieved_min"],
            "v31_body_variant_id": bv_id,
            "v31_exact_cluster_id": str(dm_row["exact_cluster_id"]) if isinstance(dm_row["exact_cluster_id"], str) else None,
            "v31_membership_status": str(dm_row["membership_status"]),
            "v31_text_chars": int(bv_row["text_char_count"]) if bv_row is not None else 0,
            "v31_quality_flags": qflags,
            "v31_filter_decision": str(fd_row["decision"]) if fd_row is not None else None,
            "v31_filter_reason_code": str(fd_row["reason_code"]) if fd_row is not None else None,
        }
        if sv_row["source_id"] == "tuoitre_congnghe":
            tt_tasks.append((sha_str, abs_blob, canonical_url))
        else:
            vne_tasks.append((sha_str, abs_blob, canonical_url, abs_body))

    tt_tasks.sort(key=lambda item: item[0])
    vne_tasks.sort(key=lambda item: item[0])

    parsed_results: dict[str, dict[str, Any]] = {}
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for res in pool.map(_parse_tuoitre_blob_worker, tt_tasks, chunksize=32):
                parsed_results[res["raw_blob_sha256"]] = res
            for res in pool.map(_parse_vnexpress_blob_worker, vne_tasks, chunksize=64):
                parsed_results[res["raw_blob_sha256"]] = res
    else:
        for task in tt_tasks:
            res = _parse_tuoitre_blob_worker(task)
            parsed_results[res["raw_blob_sha256"]] = res
        for task in vne_tasks:
            res = _parse_vnexpress_blob_worker(task)
            parsed_results[res["raw_blob_sha256"]] = res

    # Assemble per-blob inventory + candidate lifecycle rows
    blob_rows: list[dict[str, Any]] = []
    lifecycle_rows: list[dict[str, Any]] = []

    for sha_str in sorted(blob_meta):
        meta = blob_meta[sha_str]
        pres = parsed_results[sha_str]
        src = meta["source_id"]

        pub_dt = parse_aware(pres["published_at_utc"]) if pres["published_at_utc"] else None
        mod_dt = parse_aware(pres["date_modified_utc"]) if pres["date_modified_utc"] else None
        has_published_at = pub_dt is not None
        pub_month_vn = pub_dt.astimezone(VN_TZ).strftime("%Y-%m") if pub_dt else "UNKNOWN_PUBLISHED_AT"
        pub_date_vn = pub_dt.astimezone(VN_TZ).date() if pub_dt else None
        r02_modified_gt_1h = bool(pub_dt and mod_dt and (mod_dt - pub_dt).total_seconds() > 3600)

        if src == "tuoitre_congnghe":
            parse_err = pres["parse_error"]
            text = pres["text"]
            text_chars = pres["text_chars"]
            text_sha = pres["text_sha256"]
            readable_body = parse_err is None and text is not None and text_chars >= MIN_BODY_CHARS
            v31_is_chrome_teaser = CHROME_FLAG in meta["v31_quality_flags"]
            chrome_only_for_v2 = False
            resolved_time = resolve_document_time(
                meta["archive_min"],
                pub_dt,
                meta["retrieved_min"],
                chrome_text_only=chrome_only_for_v2,
            )
        else:
            parse_err = pres["error_page_flag"]
            text = pres["text"]
            text_chars = pres["text_chars"]
            text_sha = pres["text_sha256"]
            readable_body = (
                parse_err is None
                and text is not None
                and text_chars >= MIN_BODY_CHARS
                and meta["v31_membership_status"] == "BODY_EXTRACTED"
            )
            v31_is_chrome_teaser = CHROME_FLAG in meta["v31_quality_flags"]
            resolved_time = resolve_document_time(
                meta["archive_min"],
                pub_dt,
                meta["retrieved_min"],
                chrome_text_only=v31_is_chrome_teaser,
            )

        has_evidence_observed_at = resolved_time.observed_at is not None
        kw_hits = matches_domain_keywords(text, keywords) if (readable_body and text is not None) else []

        # Unified fail-closed filter_policy_v1 decision & explicit exclusion reason code
        if src not in {"tuoitre_congnghe", "vnexpress_sohoa"}:
            reason_code = "SOURCE_NOT_ALLOWED"
        elif parse_err is not None:
            reason_code = parse_err
        elif not text or text_chars == 0:
            reason_code = "EMPTY_BODY"
        elif text_chars < MIN_BODY_CHARS:
            reason_code = "SHORT_BODY_LT_200_CHARS"
        elif not has_published_at or pub_date_vn is None:
            reason_code = "NO_PUBLISHED_AT"
        elif not (win_start <= pub_date_vn <= win_end):
            reason_code = "OUTSIDE_TIME_WINDOW"
        elif not has_evidence_observed_at:
            reason_code = resolved_time.exclusion_reason or "NO_EVIDENCE_TIME_SOURCE"
        elif not kw_hits:
            reason_code = "NO_DOMAIN_KEYWORD"
        else:
            reason_code = "PASS"

        pass_filter = reason_code == "PASS"
        v2_cluster_id = (
            stable_id("v2cluster", {"source_id": src, "text_sha256": text_sha})
            if text_sha
            else None
        )

        # Match against locked X1 Dev (10) & Gold (50)
        bv_id = meta["v31_body_variant_id"]
        is_x1_dev = (
            sha_str in x1_ref.dev_raw_shas
            or (bv_id is not None and bv_id in x1_ref.dev_body_variant_ids)
            or (text_sha is not None and text_sha in x1_ref.dev_text_shas)
        )
        is_x1_gold = (
            sha_str in x1_ref.gold_raw_shas
            or (bv_id is not None and bv_id in x1_ref.gold_body_variant_ids)
            or (text_sha is not None and text_sha in x1_ref.gold_text_shas)
        )
        is_x1_locked = is_x1_dev or is_x1_gold

        obs_iso = resolved_time.observed_at.isoformat() if resolved_time.observed_at else None
        blob_rows.append(
            {
                "raw_blob_sha256": sha_str,
                "source_id": src,
                "source_version_id": meta["source_version_id"],
                "source_version_status": meta["source_version_status"],
                "raw_sha_verified": bool(pres["raw_sha_verified"]),
                "n_source_versions": meta["n_source_versions"],
                "n_retrievals": meta["n_retrievals"],
                "raw_bytes": meta["raw_bytes"],
                "parser_version": TUOITRE_PARSER_VERSION if src == "tuoitre_congnghe" else "html_body_extract_v1",
                "v31_body_variant_id": bv_id,
                "v31_exact_cluster_id": meta["v31_exact_cluster_id"],
                "v31_is_short_or_teaser": v31_is_chrome_teaser,
                "v31_filter_decision": meta["v31_filter_decision"],
                "v31_filter_reason_code": meta["v31_filter_reason_code"],
                "readable_body": readable_body,
                "v2_text_chars": text_chars,
                "v2_text_sha256": text_sha,
                "v2_exact_cluster_id": v2_cluster_id,
                "has_published_at": has_published_at,
                "published_at_utc": pub_dt.isoformat() if pub_dt else None,
                "published_month_vn": pub_month_vn,
                "date_modified_utc": mod_dt.isoformat() if mod_dt else None,
                "r02_modified_gt_1h": r02_modified_gt_1h,
                "has_evidence_observed_at": has_evidence_observed_at,
                "evidence_observed_at_utc": obs_iso,
                "evidence_observed_basis": resolved_time.basis,
                "evidence_observed_confidence": resolved_time.confidence,
                "accepted_into_kg_at": None,  # Unverified: Stage 4.17 historical acceptance rule pending
                "keyword_hit_count": len(kw_hits),
                "pass_keyword_filter": pass_filter,
                "filter_reason_code": reason_code,
                "is_x1_dev": is_x1_dev,
                "is_x1_gold": is_x1_gold,
                "is_x1_locked": is_x1_locked,
                "verified_story_group_id": None,  # Repo does not yet have v4 story_group_id
            }
        )

        if pass_filter and text is not None:
            lifecycle_rows.extend(
                extract_lifecycle_candidates_from_text(
                    text,
                    source_id=src,
                    source_version_id=meta["source_version_id"],
                    raw_blob_sha256=sha_str,
                    exact_cluster_id=v2_cluster_id,
                    v31_exact_cluster_id=meta["v31_exact_cluster_id"],
                    period=pub_month_vn,
                    published_at=pub_dt.isoformat() if pub_dt else None,
                    evidence_observed_at=obs_iso,
                    evidence_observed_basis=resolved_time.basis,
                    is_x1_locked=is_x1_locked,
                )
            )

    blob_df = pd.DataFrame(blob_rows).sort_values(["source_id", "raw_blob_sha256"]).reset_index(drop=True)
    x1_v2_clusters = set(blob_df[blob_df["is_x1_locked"]]["v2_exact_cluster_id"].dropna())
    x1_v31_vne_clusters = set(
        blob_df[blob_df["is_x1_locked"] & (blob_df["source_id"] == "vnexpress_sohoa")]["v31_exact_cluster_id"].dropna()
    )
    blob_df["cluster_overlaps_x1"] = (
        blob_df["is_x1_locked"]
        | blob_df["v2_exact_cluster_id"].isin(x1_v2_clusters)
        | (
            (blob_df["source_id"] == "vnexpress_sohoa")
            & blob_df["v31_exact_cluster_id"].isin(x1_v31_vne_clusters)
        )
    )

    monthly_df = build_source_coverage_monthly(blob_df)
    resolved_lc_rows, episode_rows = resolve_candidate_statuses(lifecycle_rows)
    lc_df = (
        pd.DataFrame(resolved_lc_rows)
        .sort_values(["product_line_or_subject", "state_scope", "period", "raw_blob_sha256"])
        .reset_index(drop=True)
        if resolved_lc_rows
        else pd.DataFrame()
    )
    ep_df = (
        pd.DataFrame(episode_rows)
        .sort_values(["episode_status", "product_line_or_subject", "state_scope"])
        .reset_index(drop=True)
        if episode_rows
        else pd.DataFrame()
    )

    feasibility = evaluate_24_group_feasibility(blob_df)

    # Write deterministic output tables
    output_hashes: dict[str, str] = {}
    output_hashes["blob_inventory.parquet"] = _write_parquet_deterministic(out_path / "blob_inventory.parquet", blob_df)
    output_hashes["source_coverage_monthly.parquet"] = _write_parquet_deterministic(
        out_path / "source_coverage_monthly.parquet", monthly_df
    )
    output_hashes["source_coverage_monthly.csv"] = _write_csv_deterministic(
        out_path / "source_coverage_monthly.csv", monthly_df
    )
    if not lc_df.empty:
        output_hashes["lifecycle_candidates.parquet"] = _write_parquet_deterministic(
            out_path / "lifecycle_candidates.parquet", lc_df
        )
        output_hashes["lifecycle_candidates.csv"] = _write_csv_deterministic(
            out_path / "lifecycle_candidates.csv", lc_df
        )
    if not ep_df.empty:
        output_hashes["lifecycle_episode_summary.csv"] = _write_csv_deterministic(
            out_path / "lifecycle_episode_summary.csv", ep_df
        )

    # Summary statistics across sources
    source_totals: dict[str, dict[str, Any]] = {}
    for src, grp in blob_df.groupby("source_id", sort=True):
        elig = grp[grp["pass_keyword_filter"]]
        elig_non_x1 = elig[~elig["cluster_overlaps_x1"]]
        reasons = Counter(r for r in grp["filter_reason_code"] if r != "PASS")
        source_totals[str(src)] = {
            "raw_blobs": int(len(grp)),
            "readable_body": int(grp["readable_body"].sum()),
            "has_published_at": int(grp["has_published_at"].sum()),
            "has_evidence_observed_at": int(grp["has_evidence_observed_at"].sum()),
            "pass_keyword_filter": int(len(elig)),
            "pass_v31_include": int((grp["v31_filter_decision"] == "include").sum()),
            "distinct_v31_exact_cluster_id_all": int(grp["v31_exact_cluster_id"].dropna().nunique()),
            "distinct_v2_clusters_all_readable": int(grp[grp["readable_body"]]["v2_exact_cluster_id"].dropna().nunique()),
            "distinct_v2_clusters_eligible": int(elig["v2_exact_cluster_id"].dropna().nunique()),
            "x1_locked_blobs": int(grp["is_x1_locked"].sum()),
            "eligible_non_x1_blobs": int(len(elig_non_x1)),
            "eligible_non_x1_v2_clusters": int(elig_non_x1["v2_exact_cluster_id"].dropna().nunique()),
            "verified_story_groups": 0,
            "r02_modified_gt_1h_count": int(grp["r02_modified_gt_1h"].sum()),
            "exclusions_by_reason": dict(sorted(reasons.items())),
        }

    lc_status_counts = dict(Counter(lc_df["status"])) if not lc_df.empty else {}
    ep_status_counts = dict(Counter(ep_df["episode_status"])) if not ep_df.empty else {}
    total_state_swaps = int(ep_df["state_swap_count"].sum()) if not ep_df.empty else 0

    no_pub_vne = source_totals.get("vnexpress_sohoa", {}).get("exclusions_by_reason", {}).get("NO_PUBLISHED_AT", 0)
    raw_sha_verified_count = int(blob_df["raw_sha_verified"].sum())
    verified_sv_count = int((blob_df["source_version_status"] == "VERIFIED_ACQUISITION_EVIDENCE").sum())

    report: dict[str, Any] = {
        "inventory_version": V4_INVENTORY_VERSION,
        "read_only": True,
        "scientific_certification": False,
        "verification_tier": "EXECUTED (Dev Read-Only Inventory; not M1/G1/G2 certified)",
        "item_1_inputs": {
            "raw_stage_4_4_dir": str(raw_dir.relative_to(root).as_posix()),
            "v3_1_package_dir": str(package_dir.relative_to(root).as_posix()),
            "raw_blobs_total": int(len(blob_df)),
            "raw_sha256_verified_blobs": raw_sha_verified_count,
            "verified_source_version_blobs": verified_sv_count,
            "v31_extracted_claims_rows": int(len(tables["extracted_claims"])),
            "v31_fact_versions_rows": int(len(tables["fact_versions"])),
            "x1_verified_files": x1_ref.verified_file_count,
            "x1_dev_plus_gold_articles": len(x1_ref.dev_item_ids) + len(x1_ref.gold_item_ids),
            "input_hashes": input_hashes,
        },
        "item_2_filtering_rules": {
            "tuoitre_parser": TUOITRE_PARSER_VERSION,
            "vnexpress_parser": "html_body_extract_v1 (v3.1 body_variants) + error/redirect HTML check",
            "filter_policy_file": "config/filter_policy_v1.yaml",
            "filter_policy_version": str(policy["filter_version"]),
            "time_window": {"start": policy["time_window"]["start"], "end": policy["time_window"]["end"]},
            "min_body_chars": MIN_BODY_CHARS,
            "domain_keywords_count": len(keywords),
        },
        "item_3_temporal_axes": {
            "month_bucketing_axis": "published_at (Asia/Ho_Chi_Minh +07:00 from JSON-LD datePublished / meta article:published_time)",
            "snapshot_eligibility_axis": (
                "evidence_observed_at (Wayback archive_datetime [confidence=high] -> fallback publisher_declared_published_at "
                "[confidence=medium] if <= retrieved_at_real; retrieved_at_real is NEVER evidence time)"
            ),
            "accepted_into_kg_at": "NULL / UNVERIFIED in Dev v4 inventory (pending Stage 4.17 historical acceptance rule registration)",
            "r02_modified_gt_1h_by_source": {s: d["r02_modified_gt_1h_count"] for s, d in source_totals.items()},
        },
        "item_4_stratified_counts": {
            "by_source": source_totals,
            "table1_rows": int(len(monthly_df)),
            "table2_candidate_rows": int(len(lc_df)),
            "table2_candidate_status_counts": lc_status_counts,
            "table2_episode_count": int(len(ep_df)),
            "table2_episode_status_counts": ep_status_counts,
            "table2_unique_same_scope_state_swaps": total_state_swaps,
        },
        "item_5_unverified_items": [
            "story_group_id v4 is NOT yet built (exact_cluster_id exists, but cross-URL/reprint/revision/cross-source story grouping is unverified).",
            "v3.1 exact_cluster_id for tuoitre_congnghe (1,312 clusters) was built on v1 CHROME_TEASER bodies (<=104 chars); v2_exact_cluster_id from tuoitre_parser_v2 must be used instead.",
            "accepted_into_kg_at historical acceptance lag rule is NOT yet frozen in config.",
            "Table 2 lifecycle_candidates statuses are deterministic lexical/temporal pre-annotation candidates, NOT human-adjudicated Ontology v2.0 gold episodes.",
            "Wayback vs publisher_declared_published_at unified basis (P vs W, L27) remains an open protocol amendment.",
        ],
        "item_6_output_hashes": output_hashes,
        "item_7_24_group_feasibility": feasibility,
        "item_8_limitations": [
            "Read-only inventory on existing Stage 4.4 / v3.1 artifacts; Stage 4.3 discovery logs (366 files) were not re-crawled and upstream missing URL denominators remain external to raw blobs.",
            f"vnexpress_sohoa uses v3.1 html_body_extract_v1 body_variants (not re-parsed with a new VnExpress parser v2); {no_pub_vne} real VnExpress articles lack JSON-LD datePublished / article:published_time and fail closed into NO_PUBLISHED_AT.",
            "Table 2 lifecycle candidate extraction uses deterministic regex cues over the 25-subject registry and requires human open-discovery annotation (24 groups) to measure true precision/recall and out-of-lexicon lifecycles.",
        ],
    }

    report_bytes = canonical_json(report).encode("utf-8")
    report_path = out_path / "inventory_report.json"
    report_path.write_bytes(report_bytes)
    output_hashes["inventory_report.json"] = hashlib.sha256(report_bytes).hexdigest()
    # Persist final self-consistent report with its own companion hash file
    (out_path / "output_hashes.json").write_text(
        json.dumps(output_hashes, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    md_lines = _render_markdown_report(report, monthly_df, ep_df)
    md_path = out_path / "inventory_report.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    output_hashes["inventory_report.md"] = sha256_file(md_path)
    (out_path / "output_hashes.json").write_text(
        json.dumps(output_hashes, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return report


def _render_markdown_report(
    report: dict[str, Any],
    monthly_df: pd.DataFrame,
    ep_df: pd.DataFrame,
) -> list[str]:
    lines = [
        "# Báo cáo Kiểm kê Dev v4 (Read-Only Inventory)",
        "",
        f"- **Phiên bản:** `{report['inventory_version']}` · **Mức xác nhận:** `{report['verification_tier']}`",
        "",
        "## 1. Đầu vào",
        f"- Kho raw: `{report['item_1_inputs']['raw_stage_4_4_dir']}` (`{report['item_1_inputs']['raw_blobs_total']}` raw blobs)",
        f"- Gói bảng v3.1: `{report['item_1_inputs']['v3_1_package_dir']}` (`{report['item_1_inputs']['v31_extracted_claims_rows']}` claims, `{report['item_1_inputs']['v31_fact_versions_rows']}` fact_versions)",
        f"- X1 đã khóa loại trùng: `{report['item_1_inputs']['x1_verified_files']}` tệp xác minh (`{report['item_1_inputs']['x1_dev_plus_gold_articles']}` bài Dev+Gold)",
        "",
        "## 2. Quy tắc sàng",
        f"- Tuổi Trẻ: `{report['item_2_filtering_rules']['tuoitre_parser']}` · VnExpress: `{report['item_2_filtering_rules']['vnexpress_parser']}`",
        f"- Chính sách lọc: `{report['item_2_filtering_rules']['filter_policy_file']}` (`v{report['item_2_filtering_rules']['filter_policy_version']}`), cửa sổ `{report['item_2_filtering_rules']['time_window']['start']}..{report['item_2_filtering_rules']['time_window']['end']}`, tối thiểu `{report['item_2_filtering_rules']['min_body_chars']}` ký tự, `{report['item_2_filtering_rules']['domain_keywords_count']}` từ khóa.",
        "",
        "## 3. Căn cứ thời gian",
        f"- Chia tháng: `{report['item_3_temporal_axes']['month_bucketing_axis']}`",
        f"- Đủ điều kiện snapshot: `{report['item_3_temporal_axes']['snapshot_eligibility_axis']}`",
        f"- `accepted_into_kg_at`: `{report['item_3_temporal_axes']['accepted_into_kg_at']}`",
        "",
        "## 4. Số đếm theo tầng (Bảng 1 & Bảng 2)",
        "",
        "| Nguồn | Raw | Thân đọc được | Có ngày đăng | Có `evidence_observed_at` | Qua sàng từ khóa | `v3.1 exact_cluster_id` | Cụm v2 qua sàng | Đủ chuẩn ngoài X1 (cụm v2) | Nhóm chuyện xác minh |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for src, st in sorted(report["item_4_stratified_counts"]["by_source"].items()):
        lines.append(
            f"| `{src}` | {st['raw_blobs']} | {st['readable_body']} | {st['has_published_at']} | "
            f"{st['has_evidence_observed_at']} | {st['pass_keyword_filter']} | {st['distinct_v31_exact_cluster_id_all']} | "
            f"{st['distinct_v2_clusters_eligible']} | {st['eligible_non_x1_v2_clusters']} | {st['verified_story_groups']} |"
        )
    lines.extend(
        [
            "",
            f"- Bảng 1 (`source_coverage_monthly.csv`): `{len(monthly_df)}` dòng `nguồn × tháng`.",
            f"- Bảng 2 (`lifecycle_candidates.csv`): `{report['item_4_stratified_counts']['table2_candidate_rows']}` dòng ứng viên, `{report['item_4_stratified_counts']['table2_episode_count']}` cặp `(chủ thể × phạm vi)`, `{report['item_4_stratified_counts']['table2_unique_same_scope_state_swaps']}` thay thế cùng phạm vi được đếm 1 lần/cặp.",
            f"- Phân bố trạng thái Bảng 2 (cấp dòng): `{json.dumps(report['item_4_stratified_counts']['table2_candidate_status_counts'], ensure_ascii=False)}`",
            f"- Phân bố trạng thái Bảng 2 (cấp episode): `{json.dumps(report['item_4_stratified_counts']['table2_episode_status_counts'], ensure_ascii=False)}`",
            "",
            "## 5. Phần chưa xác minh",
        ]
    )
    lines.extend(f"- {item}" for item in report["item_5_unverified_items"])
    lines.extend(["", "## 6. Hash đầu ra (SHA-256)"])
    for name, digest in sorted(report["item_6_output_hashes"].items()):
        lines.append(f"- `{name}`: `{digest}`")
    lines.extend(
        [
            "",
            "## 7. Khả năng lấy đủ 24 nhóm (2 nguồn × 3 cửa sổ × 4 nhóm ngoài X1)",
            f"- Theo 3 cửa sổ 6 tháng (`2025-03..2026-08`): `all_strata_ge_4 = {report['item_7_24_group_feasibility']['policy_6m_windows']['all_strata_ge_4']}`, `min_cell = {report['item_7_24_group_feasibility']['policy_6m_windows']['min_cell']}`",
            f"  - Ma trận: `{json.dumps(report['item_7_24_group_feasibility']['policy_6m_windows']['matrix_non_x1_v2_clusters'], ensure_ascii=False)}`",
        ]
    )
    if report["item_7_24_group_feasibility"]["common_overlap_windows"]:
        cw = report["item_7_24_group_feasibility"]["common_overlap_windows"]
        lines.append(
            f"- Theo 3 cửa sổ giao chung ({cw['common_month_range'][0]}..{cw['common_month_range'][1]}): "
            f"`all_strata_ge_4 = {cw['all_strata_ge_4']}`, `min_cell = {cw['min_cell']}`"
        )
        lines.append(f"  - Ma trận: `{json.dumps(cw['matrix_non_x1_v2_clusters'], ensure_ascii=False)}`")
    lines.extend(["", "## 8. Giới hạn của lượt chạy"])
    lines.extend(f"- {item}" for item in report["item_8_limitations"])
    if not ep_df.empty:
        lines.extend(["", "### Top 15 cặp `(chủ thể × phạm vi)` trong Bảng 2 (Tóm tắt)"])
        lines.append("| Chủ thể | Phạm vi | Trạng thái | Thay thế cùng phạm vi | Số dòng | Số cụm | Nguồn |")
        lines.append("|---|---|---|---:|---:|---:|---|")
        for r in ep_df.head(15).itertuples(index=False):
            lines.append(
                f"| `{r.product_line_or_subject}` | `{r.state_scope}` | `{r.episode_status}` | "
                f"{r.state_swap_count} | {r.n_candidate_rows} | {r.n_distinct_clusters} | `{r.sources}` |"
            )
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "outputs/v4_dev_inventory")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    report = run_inventory(root=ROOT, out_dir=args.out_dir, workers=args.workers, overwrite=args.overwrite)
    print(json.dumps(
        {
            "out_dir": str(args.out_dir),
            "by_source": report["item_4_stratified_counts"]["by_source"],
            "feasibility": report["item_7_24_group_feasibility"],
            "output_hashes": report["item_6_output_hashes"],
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
