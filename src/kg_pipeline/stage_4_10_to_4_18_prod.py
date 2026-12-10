"""Production-ready Stage 4.10 -> 4.18 M1 pipeline engine (AMEND-2026-007 + B1a-Hotfix).

Implements:
- Stage 4.10: 2-tier temporal resolution (stage410_policy_v2: Wayback archive_datetime 0.96 >
  publisher_declared_published_at 0.75 with published_at <= retrieved_at_real, atomic VN day
  cutoff < (D+1) 00:00:00+07:00, HTML dateModified > datePublished silent-edit audit, and
  Stage 4.6 review_status sync from stage46_decisions_full_8746.jsonl).
- Stage 4.10 locked M1 scientific guards: exact UTF-8 span grounding (ground_claim_exact_span),
  Ontology 2.0 validation (validate_claim_ontology_v2), is_generic_mention(), APPROVED_SOURCES
  enforcement, compute_logical_fact_id() (c3_q9), and s410_structural_guards_v1 (self-loop +
  same-article opposite-direction contradiction on asymmetric relations).
- Stage 4.10/4.11: Q7 deterministic quote classifier (q7_quote_classifier_v1),
  developed_by_stage_norm_v1 (preserving event_stage_raw per INV-03), and
  c6_support_policy_v2 adjudication (Group-2 C6-A POLICY_AUTO_ACCEPT + named_attestation_v1 flag).
- Stage 4.12 & 4.15: Append-only fact_versions.parquet + kg_events.parquet (KG state transitions
  only; corroborations do not emit KG events) and unified snapshot boundaries via
  src/kg_pipeline/acceptance_temporal.py:event_boundaries(target=10, allowed=(8, 12)).
- Stage 4.17: Deterministic as-of snapshots T01..T10 with strict 3B-1 Ontology 2.0 projection
  (is_CEO_of with valid_from=None excluded when evidence_observed_at < cutoff) and rebuild
  SHA-256 determinism verification.
- Stage 4.18: Optional live Neo4j materialization + read-back verify_snapshot_set_parity()
  against isolated database (e.g. kg-parity-s418) with optional dry-run cleanup.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from temporal.snapshot import LOGICAL_FACT_ID_RULE_VERSION, compute_logical_fact_id

from .acceptance_temporal import event_boundaries
from .entity_map_v2 import canonical_key, entity_id_v2, is_generic_mention
from .hashing import sha256_json, utc_now_iso
from .parity import verify_snapshot_set_parity
from .stage_4_10_exact_span_and_er import ground_claim_exact_span
from .stage_4_10_to_4_16_bridge import load_ontology_v2_rules, validate_claim_ontology_v2

VN_TZ = timezone(timedelta(hours=7))

POLICY_VERSION_TEMPORAL = "stage410_policy_v2"
POLICY_VERSION_C6 = "c6_support_policy_v2"
RULE_VERSION_Q7 = "q7_quote_classifier_v1"
RULE_VERSION_STAGE_NORM = "developed_by_stage_norm_v1"
RULE_VERSION_GUARDS = "s410_structural_guards_v1"
RULE_VERSION_ATTESTATION = "named_attestation_v1"

APPROVED_SOURCES = frozenset({
    "vnexpress_sohoa",
    "tuoitre_congnghe",
    "genk_ai_tech",
    "vietnamnet_congnghe",
})
SYMMETRIC_RELATIONS = frozenset({"partners_with"})
ASYMMETRIC_RELATIONS = frozenset({
    "developed_by",
    "released_by",
    "integrated_into",
    "version_of",
    "based_on",
    "succeeded_by",
    "is_CEO_of",
    "works_at",
    "acquired_by",
    "invested_in",
})
GROUP1_RELATIONS = frozenset({
    "developed_by",
    "released_by",
    "integrated_into",
    "version_of",
    "based_on",
    "succeeded_by",
})
GROUP2_RELATIONS = frozenset({
    "is_CEO_of",
    "works_at",
    "partners_with",
    "acquired_by",
    "invested_in",
})
DISALLOWED_GROUP2_STAGES = frozenset({"RUMORED", "SPECULATIVE", "DENIED", "CANCELLED"})

Q7_NEGATED_PATTERNS = (
    "không phải",
    "không còn",
    "phủ nhận",
    "bác bỏ",
    "chấm dứt",
    "hủy bỏ",
    "rút lui",
    "ngừng hợp tác",
    "không đầu tư",
    "không mua lại",
    "rời ghế",
    "từ chức",
    "bị sa thải",
    "denied",
    "no longer",
    "canceled",
    "cancelled",
)
Q7_SPECULATIVE_PATTERNS = (
    "tin đồn",
    "đồn đoán",
    "rò rỉ",
    "được cho là",
    "có thể sẽ",
    "dự kiến sẽ",
    "đang đàm phán",
    "đang cân nhắc",
    "khả năng cao",
    "nguồn tin tiết lộ",
    "theo nguồn tin",
    "rumored",
    "rumoured",
    "reportedly",
    "allegedly",
    "may acquire",
    "might",
)

RD_ONGOING_LEXICON = (
    "đang phát triển",
    "đang nghiên cứu",
    "đang thử nghiệm",
    "thử nghiệm nội bộ",
    "đang xây dựng",
    "đang huấn luyện",
    "đang hoàn thiện",
    "chưa ra mắt",
    "chưa phát hành",
    "sẽ ra mắt",
    "sắp ra mắt",
    "sắp trình làng",
    "dự án",
    "dự kiến",
    "kế hoạch",
    "dự định",
    "lộ trình",
    "nguyên mẫu",
    "prototype",
    "rò rỉ",
    "tin đồn",
    "được cho là đang",
    "âm thầm phát triển",
    "chuẩn bị ra mắt",
    "in development",
    "under development",
    "rumored",
    "unreleased",
)

NAMED_ATTESTATION_KEYWORDS = (
    "tuyên bố",
    "công bố",
    "xác nhận",
    "thông báo",
    "cho biết",
    "khẳng định",
    "phát biểu",
    "theo thông cáo",
    "hồ sơ",
    "báo cáo tài chính",
    "sec",
    "announced",
    "confirmed",
    "stated",
    "filing",
)

_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def classify_q7_assertion(quote: str) -> tuple[str, bool, bool, str]:
    """Deterministic Q7 assertion_status classifier (q7_quote_classifier_v1)."""
    q_low = (quote or "").lower()
    neg_hit = next((p for p in Q7_NEGATED_PATTERNS if p in q_low), "")
    spec_hit = next((p for p in Q7_SPECULATIVE_PATTERNS if p in q_low), "")
    is_neg = bool(neg_hit)
    is_spec = bool(spec_hit)
    if is_neg and not is_spec:
        return "NEGATED", True, False, f"neg:{neg_hit}"
    if is_spec and not is_neg:
        return "HEDGED", False, True, f"spec:{spec_hit}"
    if is_neg and is_spec:
        return "HEDGED", True, True, f"both:{neg_hit}|{spec_hit}"
    return "ASSERTED", False, False, "asserted_default"


def normalize_developed_by_stage(
    relation: str,
    raw_stage: str | None,
    quote: str,
    has_completed_release_same_article: bool = False,
) -> tuple[str | None, str, str]:
    """Normalize developed_by:ONGOING -> COMPLETED unless Vietnamese/English R&D lexicon matches.

    Preserves raw_stage untouched in caller (INV-03).
    """
    if relation != "developed_by":
        return raw_stage, RULE_VERSION_STAGE_NORM, "NON_DEVELOPED_BY_PASSTHROUGH"
    raw_up = (raw_stage or "").strip().upper()
    if raw_up != "ONGOING":
        return (raw_up or None), RULE_VERSION_STAGE_NORM, "RAW_NOT_ONGOING"
    if has_completed_release_same_article:
        return "COMPLETED", RULE_VERSION_STAGE_NORM, "CROSS_CLAIM_RELEASED_BY_COMPLETED"
    q_low = (quote or "").lower()
    hit = next((kw for kw in RD_ONGOING_LEXICON if kw in q_low), "")
    if hit:
        return "ONGOING", RULE_VERSION_STAGE_NORM, f"RD_LEXICON_MATCH:{hit}"
    return "COMPLETED", RULE_VERSION_STAGE_NORM, "NORMALIZED_ONGOING_TO_COMPLETED"


def detect_named_attestation(quote: str) -> bool:
    """Deterministic named/official attestation flag for Group-2 sensitivity analysis."""
    q_low = (quote or "").lower()
    return any(kw in q_low for kw in NAMED_ATTESTATION_KEYWORDS)


def apply_s410_structural_guards(
    claims: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic outcome-blind structural guards (s410_structural_guards_v1).

    Filters self-loops and same-article opposite-direction contradictions on asymmetric relations.
    """
    per_article_pairs: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    for c in claims:
        rel = str(c.get("relation") or "")
        if rel in ASYMMETRIC_RELATIONS:
            s_id = str(c.get("subject_id") or "")
            o_id = str(c.get("object_id") or "")
            art_id = str(c.get("article_id") or "")
            if s_id and o_id and s_id != o_id:
                per_article_pairs[(art_id, rel)].add((s_id, o_id))

    kept: list[dict[str, Any]] = []
    quarantined: list[dict[str, Any]] = []
    for c in claims:
        s_id = str(c.get("subject_id") or "")
        o_id = str(c.get("object_id") or "")
        rel = str(c.get("relation") or "")
        art_id = str(c.get("article_id") or "")
        if not s_id or not o_id or s_id == o_id:
            quarantined.append({**c, "guard_reason": "SELF_LOOP_OR_EMPTY_ENTITY"})
            continue
        if rel in ASYMMETRIC_RELATIONS and (o_id, s_id) in per_article_pairs[(art_id, rel)]:
            quarantined.append({**c, "guard_reason": "SAME_ARTICLE_OPPOSITE_DIRECTION_CONTRADICTION"})
            continue
        kept.append(c)
    return kept, quarantined


def _parse_iso_dt(value: Any, *, allow_date_only: bool = False) -> datetime | None:
    """Parse timezone-aware ISO datetime; optionally accept YYYY-MM-DD as 00:00:00+07:00.

    Naive datetimes with a time component (e.g. '2025-05-01T10:00:00') always fail closed -> None.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if allow_date_only and _DATE_ONLY_RE.match(text):
        y, m, d = (int(p) for p in text.split("-"))
        return datetime(y, m, d, 0, 0, 0, tzinfo=VN_TZ)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        return None
    return dt


def atomic_vn_day_cutoff(dt: datetime) -> str:
    """Return atomic end-of-Vietnam-day ISO timestamp (< (D+1) 00:00:00+07:00)."""
    vn_dt = dt.astimezone(VN_TZ)
    end_of_day = vn_dt.replace(hour=23, minute=59, second=59, microsecond=999999)
    return end_of_day.astimezone(timezone.utc).isoformat()


def _extract_html_date_modified(html_path: Path) -> datetime | None:
    if not html_path.is_file():
        return None
    try:
        text = html_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    m = re.search(r'"dateModified"\s*:\s*"([^"]+)"', text)
    if not m:
        m = re.search(r'article:modified_time["\']\s+content=["\']([^"\']+)["\']', text)
    if not m:
        return None
    return _parse_iso_dt(m.group(1), allow_date_only=True)


def load_s44_provenance_index(
    s44_tables_dir: Path | None,
    s44_workspace_dir: Path | None = None,
) -> dict[str, Any]:
    """Load fail-closed Stage 4.4 provenance maps (body_variant_id -> hashes -> Wayback/retrieved/HTML)."""
    if s44_tables_dir is None:
        return {"hashes_by_bv": {}, "ret_by_hash": {}, "html_by_hash": {}}
    ret_path = s44_tables_dir / "retrievals.parquet"
    dm_path = s44_tables_dir / "document_memberships.parquet"
    rsv_path = s44_tables_dir / "raw_source_versions.parquet"
    for req in (ret_path, dm_path, rsv_path):
        if not req.is_file():
            raise FileNotFoundError(f"Required Stage 4.4 provenance table missing (fail-closed): {req}")

    hashes_by_bv: dict[str, list[str]] = defaultdict(list)
    for row in pq.read_table(dm_path).to_pylist():
        bvid = str(row.get("body_variant_id") or "").strip()
        sha = str(row.get("raw_blob_sha256") or "").strip()
        if bvid and sha and sha not in hashes_by_bv[bvid]:
            hashes_by_bv[bvid].append(sha)

    ret_table = pq.read_table(ret_path)
    ret_cols = set(ret_table.column_names)
    ret_by_hash: dict[str, dict[str, Any]] = {}
    for row in ret_table.to_pylist():
        sha = str(row.get("raw_blob_sha256") or "").strip()
        if not sha:
            continue
        arch = _parse_iso_dt(row.get("archive_datetime")) if "archive_datetime" in ret_cols else None
        retr = _parse_iso_dt(row.get("retrieved_at_real")) if "retrieved_at_real" in ret_cols else None
        cur = ret_by_hash.get(sha)
        if cur is None:
            ret_by_hash[sha] = {
                "archive_datetime": arch,
                "retrieved_at_real": retr,
                "retrieval_id": str(row.get("retrieval_id") or ""),
            }
        else:
            if arch is not None and (cur["archive_datetime"] is None or arch < cur["archive_datetime"]):
                cur["archive_datetime"] = arch
                cur["retrieval_id"] = str(row.get("retrieval_id") or cur["retrieval_id"])
            if retr is not None and (cur["retrieved_at_real"] is None or retr < cur["retrieved_at_real"]):
                cur["retrieved_at_real"] = retr

    html_by_hash: dict[str, Path] = {}
    repo_root = Path.cwd()
    for row in pq.read_table(rsv_path).to_pylist():
        sha = str(row.get("content_hash_sha256") or "").strip()
        raw_p = str(row.get("raw_blob_path") or "").strip()
        if not sha or not raw_p or sha in html_by_hash:
            continue
        p = Path(raw_p)
        cands = [p] if p.is_absolute() else []
        if s44_workspace_dir is not None:
            cands.append(s44_workspace_dir / raw_p)
        cands.append(repo_root / raw_p)
        for cand in cands:
            if cand.is_file():
                html_by_hash[sha] = cand
                break

    return {"hashes_by_bv": dict(hashes_by_bv), "ret_by_hash": ret_by_hash, "html_by_hash": html_by_hash}


def load_expansion_provenance_index(
    expansion_workspaces: list[Path] | None,
) -> dict[str, dict[str, Any]]:
    """Load body_text_sha256 -> {retrieved_at_real, raw_blob_sha256, raw_html_path} from expansion attempts.jsonl."""
    if not expansion_workspaces:
        return {}
    out: dict[str, dict[str, Any]] = {}
    for ws in expansion_workspaces:
        att_path = ws / "attempts.jsonl"
        if not att_path.is_file():
            raise FileNotFoundError(f"Expansion attempts.jsonl missing (fail-closed): {att_path}")
        with att_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                bsha = str(obj.get("body_text_sha256") or "").strip()
                rsha = str(obj.get("raw_blob_sha256") or "").strip()
                retr = _parse_iso_dt(obj.get("retrieved_at_real"))
                if not bsha:
                    continue
                blob_p = ws / "raw_blobs" / f"{rsha}.bin" if rsha else None
                html_path = blob_p if (blob_p is not None and blob_p.is_file()) else None
                cur = out.get(bsha)
                if cur is None or (
                    retr is not None and (cur["retrieved_at_real"] is None or retr < cur["retrieved_at_real"])
                ):
                    out[bsha] = {
                        "retrieved_at_real": retr,
                        "raw_blob_sha256": rsha or None,
                        "raw_html_path": html_path,
                    }
    return out


def load_s46_status_map(s46_decisions_jsonl: Path | None) -> dict[str, str]:
    """Load body_variant_id -> authoritative review_status from stage46_decisions_full_8746.jsonl."""
    if s46_decisions_jsonl is None:
        return {}
    if not s46_decisions_jsonl.is_file():
        raise FileNotFoundError(f"Stage 4.6 decisions JSONL missing (fail-closed): {s46_decisions_jsonl}")
    out: dict[str, str] = {}
    with s46_decisions_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            aid = str(obj.get("body_variant_id") or obj.get("article_id") or obj.get("doc_id") or "")
            status = str(obj.get("decision") or obj.get("review_status") or "")
            if aid and status:
                out[aid] = status
    return out


def resolve_article_temporal_v2(
    article_meta: dict[str, Any],
    s44_idx: dict[str, Any],
    s46_status_map: dict[str, str],
    exp_idx: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Resolve 2-tier evidence_observed_at per AMEND-2026-007 (stage410_policy_v2)."""
    bvid = str(article_meta.get("body_variant_id") or article_meta.get("article_id") or "")
    bsha = str(article_meta.get("body_text_sha256") or "")

    # Gather candidate raw_blob_sha256s from S44 document_memberships or direct metadata
    hashes_by_bv = s44_idx.get("hashes_by_bv", {})
    ret_by_hash = s44_idx.get("ret_by_hash", {})
    html_by_hash = s44_idx.get("html_by_hash", {})

    cand_hashes: list[str] = list(hashes_by_bv.get(bvid, []))
    direct_sha = str(article_meta.get("raw_blob_sha256") or "").strip()
    if direct_sha and direct_sha not in cand_hashes:
        cand_hashes.append(direct_sha)

    arch_dt: datetime | None = None
    retr_dt: datetime | None = _parse_iso_dt(article_meta.get("retrieved_at_real"))
    html_path: Path | None = None
    direct_html = article_meta.get("raw_html_path")
    if direct_html:
        p = Path(str(direct_html))
        if p.is_file():
            html_path = p

    for sha in cand_hashes:
        wb = ret_by_hash.get(sha, {})
        a = wb.get("archive_datetime")
        r = wb.get("retrieved_at_real")
        if a is not None and (arch_dt is None or a < arch_dt):
            arch_dt = a
        if r is not None and (retr_dt is None or r < retr_dt):
            retr_dt = r
        if html_path is None and sha in html_by_hash:
            html_path = html_by_hash[sha]

    if exp_idx and bsha in exp_idx:
        exp = exp_idx[bsha]
        r = exp.get("retrieved_at_real")
        if r is not None and (retr_dt is None or r < retr_dt):
            retr_dt = r
        if html_path is None and exp.get("raw_html_path") is not None:
            html_path = exp["raw_html_path"]

    pub_dt: datetime | None = _parse_iso_dt(
        article_meta.get("evidence_observed_at")
        or article_meta.get("publication_day")
        or article_meta.get("published_at")
        or article_meta.get("published_at_declared"),
        allow_date_only=True,
    )
    synced_status = s46_status_map.get(bvid) or str(article_meta.get("review_status") or "UNKNOWN")

    html_scanned = False
    silent_edit_flag = False
    date_modified_iso: str | None = None
    if html_path is not None and html_path.is_file():
        html_scanned = True
        mod_dt = _extract_html_date_modified(html_path)
        if mod_dt is not None:
            date_modified_iso = mod_dt.astimezone(timezone.utc).isoformat()
            if pub_dt is not None and (mod_dt - pub_dt).total_seconds() > 86400:
                silent_edit_flag = True

    pub_vs_retr_checked = pub_dt is not None and retr_dt is not None

    if arch_dt is not None:
        obs_iso = arch_dt.astimezone(timezone.utc).isoformat()
        return {
            "article_id": bvid,
            "evidence_observed_at": obs_iso,
            "evidence_time_basis": "wayback_archive_datetime",
            "evidence_time_confidence": 0.96,
            "temporal_eligible": True,
            "temporal_reason_code": "TIER1_WAYBACK_VERIFIED",
            "atomic_cutoff_utc": atomic_vn_day_cutoff(arch_dt),
            "review_status_synced": synced_status,
            "html_scanned": html_scanned,
            "date_modified_utc": date_modified_iso,
            "silent_edit_gt_24h": silent_edit_flag,
            "published_vs_retrieved_checked": pub_vs_retr_checked,
        }

    if pub_dt is not None:
        if retr_dt is not None and pub_dt > retr_dt:
            return {
                "article_id": bvid,
                "evidence_observed_at": None,
                "evidence_time_basis": "TIME_BASIS_UNVERIFIED",
                "evidence_time_confidence": None,
                "temporal_eligible": False,
                "temporal_reason_code": "PUBLISHED_AFTER_RETRIEVED_FAIL_CLOSED",
                "atomic_cutoff_utc": None,
                "review_status_synced": synced_status,
                "html_scanned": html_scanned,
                "date_modified_utc": date_modified_iso,
                "silent_edit_gt_24h": silent_edit_flag,
                "published_vs_retrieved_checked": pub_vs_retr_checked,
            }
        obs_iso = pub_dt.astimezone(timezone.utc).isoformat()
        return {
            "article_id": bvid,
            "evidence_observed_at": obs_iso,
            "evidence_time_basis": "publisher_declared_published_at",
            "evidence_time_confidence": 0.75,
            "temporal_eligible": True,
            "temporal_reason_code": "TIER2_PUBLISHER_DECLARED_AMEND_2026_007",
            "atomic_cutoff_utc": atomic_vn_day_cutoff(pub_dt),
            "review_status_synced": synced_status,
            "html_scanned": html_scanned,
            "date_modified_utc": date_modified_iso,
            "silent_edit_gt_24h": silent_edit_flag,
            "published_vs_retrieved_checked": pub_vs_retr_checked,
        }

    return {
        "article_id": bvid,
        "evidence_observed_at": None,
        "evidence_time_basis": "TIME_BASIS_UNVERIFIED",
        "evidence_time_confidence": None,
        "temporal_eligible": False,
        "temporal_reason_code": "MISSING_OBSERVED_AND_PUBLISHED_TIME",
        "atomic_cutoff_utc": None,
        "review_status_synced": synced_status,
        "html_scanned": html_scanned,
        "date_modified_utc": date_modified_iso,
        "silent_edit_gt_24h": silent_edit_flag,
        "published_vs_retrieved_checked": pub_vs_retr_checked,
    }


def project_snapshot_edges_strict_3b1(
    fact_versions: list[dict[str, Any]],
    cutoff_iso: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Project canonical KGE snapshot edges at cutoff_iso with strict 3B-1 Ontology 2.0 rules."""
    cutoff_dt = _parse_iso_dt(cutoff_iso)
    assert cutoff_dt is not None
    edges_map: dict[tuple[str, str, str], dict[str, Any]] = {}
    exclusions: list[dict[str, Any]] = []

    for fv in fact_versions:
        obs_dt = _parse_iso_dt(fv.get("evidence_observed_at"))
        if obs_dt is None or obs_dt > cutoff_dt:
            continue
        rel = str(fv["relation"])
        stage = str(fv.get("event_stage_normalized") or "").upper()
        org_role = str(fv.get("org_role") or "").upper()
        valid_from = fv.get("valid_from")

        if rel == "is_CEO_of" and valid_from is None and obs_dt < cutoff_dt:
            exclusions.append({
                "fact_version_id": fv["fact_version_id"],
                "relation": rel,
                "reason_code": "IS_CEO_OF_MISSING_VALID_FROM_STRICT_3B1",
            })
            continue
        if rel == "developed_by" and stage == "ONGOING":
            exclusions.append({
                "fact_version_id": fv["fact_version_id"],
                "relation": rel,
                "reason_code": "DEVELOPED_BY_ONGOING_EXCLUDED",
            })
            continue
        if rel == "released_by" and (stage != "COMPLETED" or org_role == "ANNOUNCER"):
            exclusions.append({
                "fact_version_id": fv["fact_version_id"],
                "relation": rel,
                "reason_code": "RELEASED_BY_NON_COMPLETED_OR_ANNOUNCER",
            })
            continue

        s_id = str(fv["subject_id"])
        o_id = str(fv["object_id"])
        if rel in SYMMETRIC_RELATIONS:
            s_id, o_id = sorted((s_id, o_id))
        key = (s_id, rel, o_id)
        if key not in edges_map:
            edges_map[key] = {
                "subject_id": s_id,
                "relation_id": rel,
                "object_id": o_id,
                "edge_id": hashlib.sha256(f"{s_id}|{rel}|{o_id}".encode("utf-8")).hexdigest()[:24],
                "first_observed_at": fv["evidence_observed_at"],
                "support_count": 1,
            }
        else:
            edges_map[key]["support_count"] += 1

    edges = sorted(edges_map.values(), key=lambda r: (r["subject_id"], r["relation_id"], r["object_id"]))
    return edges, exclusions


def _materialize_and_verify_neo4j(
    snapshots: dict[str, list[dict[str, Any]]],
    *,
    uri: str,
    user: str,
    password: str,
    database: str,
    cleanup_after: bool,
) -> dict[str, Any]:
    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(uri, auth=(user, password))
    parity_results: dict[str, Any] = {}
    try:
        with driver.session(database=database) as session:
            session.run("MATCH (n) DETACH DELETE n").consume()
            for snap_id, edges in snapshots.items():
                nodes = sorted({e["subject_id"] for e in edges} | {e["object_id"] for e in edges})
                node_rows = [{"entity_id": eid, "snapshot_id": snap_id} for eid in nodes]
                edge_rows = [
                    {
                        "subject_id": e["subject_id"],
                        "relation_id": e["relation_id"],
                        "object_id": e["object_id"],
                        "snapshot_id": snap_id,
                        "edge_id": e["edge_id"],
                    }
                    for e in edges
                ]
                session.run(
                    """
                    UNWIND $rows AS row
                    MERGE (n:KGEntity {entity_id: row.entity_id})
                    ON CREATE SET n.snapshot_ids = [row.snapshot_id]
                    ON MATCH SET n.snapshot_ids = CASE
                        WHEN row.snapshot_id IN coalesce(n.snapshot_ids, []) THEN n.snapshot_ids
                        ELSE coalesce(n.snapshot_ids, []) + [row.snapshot_id]
                    END
                    """,
                    rows=node_rows,
                ).consume()
                session.run(
                    """
                    UNWIND $rows AS row
                    MATCH (s:KGEntity {entity_id: row.subject_id})
                    MATCH (o:KGEntity {entity_id: row.object_id})
                    MERGE (s)-[e:KG_EDGE {snapshot_id: row.snapshot_id, edge_id: row.edge_id}]->(o)
                    ON CREATE SET e.relation_id = row.relation_id
                    """,
                    rows=edge_rows,
                ).consume()

                read_nodes = [
                    {"entity_id": r["entity_id"]}
                    for r in session.run(
                        "MATCH (n:KGEntity) WHERE $sid IN coalesce(n.snapshot_ids, []) RETURN n.entity_id AS entity_id",
                        sid=snap_id,
                    )
                ]
                read_edges = [
                    {
                        "subject_id": r["subject_id"],
                        "relation_id": r["relation_id"],
                        "object_id": r["object_id"],
                        "snapshot_id": snap_id,
                    }
                    for r in session.run(
                        """
                        MATCH (s:KGEntity)-[e:KG_EDGE {snapshot_id: $sid}]->(o:KGEntity)
                        RETURN s.entity_id AS subject_id, e.relation_id AS relation_id, o.entity_id AS object_id
                        """,
                        sid=snap_id,
                    )
                ]
                parquet_nodes = [{"entity_id": eid} for eid in nodes]
                parquet_edges = [
                    {
                        "subject_id": e["subject_id"],
                        "relation_id": e["relation_id"],
                        "object_id": e["object_id"],
                        "snapshot_id": snap_id,
                    }
                    for e in edges
                ]
                parity_results[snap_id] = verify_snapshot_set_parity(
                    canonical_nodes=parquet_nodes,
                    canonical_edges=parquet_edges,
                    materialized_nodes=read_nodes,
                    materialized_edges=read_edges,
                )

            post_cleanup_nodes = None
            if cleanup_after:
                session.run("MATCH (n) DETACH DELETE n").consume()
                rec = session.run("MATCH (n) RETURN count(n) AS c").single()
                post_cleanup_nodes = int(rec["c"]) if rec else -1
    finally:
        driver.close()

    all_passed = all(v.get("status") == "PASS" for v in parity_results.values())
    return {
        "database": database,
        "uri": uri,
        "snapshots_verified": len(parity_results),
        "all_parity_passed": all_passed,
        "cleaned_up_after_dryrun": cleanup_after,
        "post_cleanup_node_count": post_cleanup_nodes,
        "per_snapshot": parity_results,
    }


def run_stage_4_10_to_4_18(
    *,
    claims_jsonl: Path,
    s46_dates_jsonl: Path,
    s46_decisions_jsonl: Path | None,
    s44_tables_dir: Path | None,
    s44_workspace_dir: Path | None,
    body_workspace_dir: Path,
    expansion_workspaces: list[Path] | None,
    ontology_yaml: Path,
    out_dir: Path,
    target_snapshots: int = 10,
    mode: str = "dev_dryrun",
    materialize_neo4j: bool = False,
    cleanup_neo4j_after_dryrun: bool = True,
    neo4j_uri: str = "bolt://127.0.0.1:7687",
    neo4j_user: str = "neo4j",
    neo4j_password: str = "",
    neo4j_database: str = "kg-parity-s418",
) -> dict[str, Any]:
    if not body_workspace_dir.is_dir():
        raise FileNotFoundError(f"Body workspace directory missing (fail-closed): {body_workspace_dir}")
    if not ontology_yaml.is_file():
        raise FileNotFoundError(f"Ontology YAML missing (fail-closed): {ontology_yaml}")

    out_dir.mkdir(parents=True, exist_ok=True)
    s44_idx = load_s44_provenance_index(s44_tables_dir, s44_workspace_dir)
    exp_idx = load_expansion_provenance_index(expansion_workspaces)
    s46_status_map = load_s46_status_map(s46_decisions_jsonl)
    ontology_rules = load_ontology_v2_rules(ontology_yaml)

    article_meta_map: dict[str, dict[str, Any]] = {}
    with s46_dates_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            aid = str(obj.get("body_variant_id") or obj.get("article_id") or "")
            if aid:
                article_meta_map[aid] = obj

    raw_claims: list[dict[str, Any]] = []
    pre_guard_quarantine: list[dict[str, Any]] = []
    articles_seen: set[str] = set()
    article_temporal_cache: dict[str, dict[str, Any]] = {}
    completed_releases_by_article: dict[str, set[tuple[str, str]]] = defaultdict(set)

    with claims_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            aid = str(rec.get("body_variant_id") or rec.get("article_id") or "")
            if not aid:
                continue
            if aid not in article_meta_map:
                raise ValueError(f"Missing Stage 4.6 date metadata for body_variant_id={aid!r}")
            articles_seen.add(aid)
            meta = article_meta_map[aid]
            source_id = str(rec.get("source_id") or meta.get("source_id") or "")
            if aid not in article_temporal_cache:
                article_temporal_cache[aid] = resolve_article_temporal_v2(
                    meta, s44_idx, s46_status_map, exp_idx=exp_idx
                )

            body_file_rel = str(meta.get("body_file") or "")
            body_path = body_workspace_dir / body_file_rel
            if not body_file_rel or not body_path.is_file():
                raise FileNotFoundError(f"Body text file missing for {aid}: {body_path}")
            body_text = body_path.read_text(encoding="utf-8")
            expected_sha = str(rec.get("body_text_sha256") or meta.get("body_text_sha256") or "")
            actual_sha = hashlib.sha256(body_text.encode("utf-8")).hexdigest()
            if expected_sha and actual_sha != expected_sha:
                raise ValueError(f"body_text_sha256 mismatch for {aid}: expected {expected_sha}, got {actual_sha}")

            for idx_c, c in enumerate(rec.get("claims") or []):
                if source_id not in APPROVED_SOURCES:
                    pre_guard_quarantine.append({
                        "article_id": aid,
                        "guard_reason": "UNAPPROVED_SOURCE_ID",
                        "source_id": source_id,
                    })
                    continue
                claim_dict = dict(c)
                if "relation_id" not in claim_dict and "relation" in claim_dict:
                    claim_dict["relation_id"] = claim_dict["relation"]

                grounded, q_span = ground_claim_exact_span(claim_dict, body_text, actual_sha)
                if q_span is not None or grounded is None:
                    pre_guard_quarantine.append({
                        "article_id": aid,
                        "guard_reason": str((q_span or {}).get("reason") or "SPAN_GROUNDING_FAILED"),
                    })
                    continue

                ont_err = validate_claim_ontology_v2(grounded, ontology_rules)
                if ont_err is not None:
                    pre_guard_quarantine.append({
                        "article_id": aid,
                        "guard_reason": ont_err,
                    })
                    continue

                subj_raw = str(grounded.get("subject") or "").strip()
                obj_raw = str(grounded.get("object") or "").strip()
                if is_generic_mention(subj_raw) or is_generic_mention(obj_raw):
                    pre_guard_quarantine.append({
                        "article_id": aid,
                        "guard_reason": "GENERIC_MENTION_EXCLUDED",
                    })
                    continue

                s_key = canonical_key(subj_raw)
                o_key = canonical_key(obj_raw)
                if not s_key or not o_key or s_key == o_key:
                    pre_guard_quarantine.append({
                        "article_id": aid,
                        "guard_reason": "SELF_LOOP_OR_EMPTY_ENTITY",
                    })
                    continue

                s_id = entity_id_v2(s_key)
                o_id = entity_id_v2(o_key)
                rel = str(grounded.get("relation_id") or "").strip()
                attrs = grounded.get("attributes") if isinstance(grounded.get("attributes"), dict) else {}
                raw_stage = attrs.get("event_stage") or grounded.get("event_stage")
                org_role = attrs.get("org_role") or grounded.get("org_role")
                quote = str(grounded.get("evidence_quote") or "")
                if rel == "released_by" and str(raw_stage or "").upper() == "COMPLETED":
                    completed_releases_by_article[aid].add((s_id, o_id))

                raw_claims.append({
                    "claim_id": f"{aid}__c{idx_c:03d}",
                    "article_id": aid,
                    "source_id": source_id,
                    "subject_raw": subj_raw,
                    "object_raw": obj_raw,
                    "subject_id": s_id,
                    "object_id": o_id,
                    "relation": rel,
                    "attributes": attrs,
                    "event_stage_raw": str(raw_stage) if raw_stage is not None else None,
                    "org_role": str(org_role) if org_role is not None else None,
                    "valid_from": grounded.get("valid_from"),
                    "evidence_quote": quote,
                    "evidence_span_start": grounded["evidence_span_start"],
                    "evidence_span_end": grounded["evidence_span_end"],
                    "evidence_text_hash": grounded["evidence_text_hash"],
                    "body_text_sha256": actual_sha,
                })

    # Stage 4.10 structural guards (opposite-direction contradiction on asymmetric relations)
    guarded_claims, struct_quarantined = apply_s410_structural_guards(raw_claims)
    all_quarantined = pre_guard_quarantine + struct_quarantined

    # Stage 4.10/4.11 enrichment & C6-v2 adjudication
    fact_versions: list[dict[str, Any]] = []
    kg_events: list[dict[str, Any]] = []
    active_logical_facts: set[str] = set()
    adjudication_counts: Counter[str] = Counter()
    stage_norm_counts: Counter[str] = Counter()
    temporal_basis_counts: Counter[str] = Counter()
    group2_attestation_counts: Counter[str] = Counter()

    enriched_claims: list[dict[str, Any]] = []
    for c in guarded_claims:
        tinfo = article_temporal_cache[c["article_id"]]
        temporal_basis_counts[str(tinfo["evidence_time_basis"])] += 1
        assertion_status, is_neg, is_spec, q7_rule = classify_q7_assertion(c["evidence_quote"])
        has_rel_comp = (c["subject_id"], c["object_id"]) in completed_releases_by_article[c["article_id"]]
        stage_norm, stage_rule_ver, stage_reason = normalize_developed_by_stage(
            c["relation"], c["event_stage_raw"], c["evidence_quote"], has_rel_comp
        )
        stage_norm_counts[stage_reason] += 1
        has_attest = detect_named_attestation(c["evidence_quote"])
        enriched_claims.append({
            **c,
            **tinfo,
            "assertion_status": assertion_status,
            "is_negative": is_neg,
            "is_speculative": is_spec,
            "q7_rule_hit": q7_rule,
            "event_stage_normalized": stage_norm,
            "stage_norm_rule_version": stage_rule_ver,
            "stage_norm_reason": stage_reason,
            "has_explicit_named_attestation": has_attest,
        })

    enriched_claims.sort(key=lambda r: (str(r.get("evidence_observed_at") or "9999"), r["claim_id"]))

    for c in enriched_claims:
        if not c["temporal_eligible"]:
            adjudication_counts["BLOCKED_TEMPORAL_UNVERIFIED"] += 1
            continue
        if c["assertion_status"] != "ASSERTED":
            adjudication_counts[f"NON_ASSERTED_{c['assertion_status']}"] += 1
            continue
        rel = c["relation"]
        if rel in GROUP2_RELATIONS:
            stage_up = str(c.get("event_stage_normalized") or "").upper()
            if stage_up in DISALLOWED_GROUP2_STAGES:
                adjudication_counts["BLOCKED_GROUP2_DISALLOWED_STAGE"] += 1
                continue
            group2_attestation_counts["attested" if c["has_explicit_named_attestation"] else "unattested"] += 1
        elif rel not in GROUP1_RELATIONS:
            adjudication_counts["BLOCKED_UNKNOWN_RELATION"] += 1
            continue

        lfid = compute_logical_fact_id(
            c["subject_id"],
            rel,
            c["object_id"],
            ontology_rules=dict(ontology_rules),
            key_attributes=c["attributes"],
            rule_version=LOGICAL_FACT_ID_RULE_VERSION,
        )
        fvid = f"fv__{hashlib.sha256((lfid + '|' + c['claim_id']).encode('utf-8')).hexdigest()[:20]}"
        is_new_fact = lfid not in active_logical_facts
        adjudication_counts["POLICY_AUTO_ACCEPT_NEW" if is_new_fact else "CORROBORATION"] += 1
        fact_versions.append({
            "fact_version_id": fvid,
            "logical_fact_id": lfid,
            "logical_fact_id_rule_version": LOGICAL_FACT_ID_RULE_VERSION,
            "claim_id": c["claim_id"],
            "article_id": c["article_id"],
            "source_id": c["source_id"],
            "subject_id": c["subject_id"],
            "relation": rel,
            "object_id": c["object_id"],
            "event_stage_raw": c["event_stage_raw"],
            "event_stage_normalized": c["event_stage_normalized"],
            "org_role": c["org_role"],
            "valid_from": c["valid_from"],
            "assertion_status": c["assertion_status"],
            "has_explicit_named_attestation": c["has_explicit_named_attestation"],
            "evidence_span_start": c["evidence_span_start"],
            "evidence_span_end": c["evidence_span_end"],
            "evidence_text_hash": c["evidence_text_hash"],
            "body_text_sha256": c["body_text_sha256"],
            "evidence_observed_at": c["evidence_observed_at"],
            "evidence_time_basis": c["evidence_time_basis"],
            "evidence_time_confidence": c["evidence_time_confidence"],
            "atomic_cutoff_utc": c["atomic_cutoff_utc"],
            "is_corroboration": not is_new_fact,
            "c6_policy_version": POLICY_VERSION_C6,
        })
        if is_new_fact:
            active_logical_facts.add(lfid)
            kg_events.append({
                "event_id": f"evt__{fvid}",
                "logical_fact_id": lfid,
                "fact_version_id": fvid,
                "graph_effective_at": c["atomic_cutoff_utc"],
                "time_basis_ref": f"{POLICY_VERSION_TEMPORAL}:{c['evidence_time_basis']}",
                "event_type": "FIRST_ASSERTION",
            })

    pq.write_table(pa.Table.from_pylist(fact_versions), out_dir / "fact_versions.parquet")
    pq.write_table(pa.Table.from_pylist(kg_events), out_dir / "kg_events.parquet")

    boundaries = event_boundaries(kg_events, target=target_snapshots, allowed=(8, 12))
    cutoffs: list[str] = list(boundaries["cutoffs"])
    (out_dir / "snapshot_boundaries.json").write_text(
        json.dumps(boundaries, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    snapshots_dir = out_dir / "snapshots"
    snapshots_dir.mkdir(exist_ok=True)
    snapshots_edges: dict[str, list[dict[str, Any]]] = {}
    snapshot_summary: list[dict[str, Any]] = []
    exclusion_counts: Counter[str] = Counter()

    for idx_s, cutoff_iso in enumerate(cutoffs, start=1):
        snap_id = f"T{idx_s:02d}"
        edges_a, excl_a = project_snapshot_edges_strict_3b1(fact_versions, cutoff_iso)
        edges_b, _ = project_snapshot_edges_strict_3b1(fact_versions, cutoff_iso)
        sha_a = sha256_json(edges_a)
        sha_b = sha256_json(edges_b)
        if sha_a != sha_b:
            raise RuntimeError(f"Determinism check failed for {snap_id}")
        snapshots_edges[snap_id] = edges_a
        for ex in excl_a:
            exclusion_counts[ex["reason_code"]] += 1
        pq.write_table(pa.Table.from_pylist(edges_a), snapshots_dir / f"{snap_id}_edges.parquet")
        snap_sub = snapshots_dir / snap_id
        snap_sub.mkdir(exist_ok=True)
        pq.write_table(pa.Table.from_pylist(edges_a), snap_sub / "snapshot_edges.parquet")
        pq.write_table(
            pa.Table.from_pylist(excl_a) if excl_a else pa.table({"fact_version_id": pa.array([], type=pa.string()), "relation": pa.array([], type=pa.string()), "reason_code": pa.array([], type=pa.string())}),
            snap_sub / "snapshot_exclusions.parquet",
        )
        (snap_sub / "snapshot_manifest.yaml").write_text(
            json.dumps(
                {
                    "snapshot_id": snap_id,
                    "schema_version": "2.0.0",
                    "cutoff_utc": cutoff_iso,
                    "edge_count": len(edges_a),
                    "exclusion_count": len(excl_a),
                    "edges_sha256": sha_a,
                    "boundary_sha256": boundaries["boundary_sha256"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        rel_dist = Counter(e["relation_id"] for e in edges_a)
        nodes = {e["subject_id"] for e in edges_a} | {e["object_id"] for e in edges_a}
        snapshot_summary.append({
            "snapshot_id": snap_id,
            "cutoff_utc": cutoff_iso,
            "nodes": len(nodes),
            "edges": len(edges_a),
            "distinct_relations": len(rel_dist),
            "is_CEO_of_edges": rel_dist.get("is_CEO_of", 0),
            "developed_by_edges": rel_dist.get("developed_by", 0),
            "edges_sha256": sha_a,
        })

    neo4j_report: dict[str, Any] | None = None
    if materialize_neo4j:
        neo4j_report = _materialize_and_verify_neo4j(
            snapshots_edges,
            uri=neo4j_uri,
            user=neo4j_user,
            password=neo4j_password,
            database=neo4j_database,
            cleanup_after=cleanup_neo4j_after_dryrun,
        )

    html_scanned_cnt = sum(1 for v in article_temporal_cache.values() if v.get("html_scanned"))
    date_mod_found_cnt = sum(1 for v in article_temporal_cache.values() if v.get("date_modified_utc"))
    silent_edits = sum(1 for v in article_temporal_cache.values() if v.get("silent_edit_gt_24h"))
    pub_vs_retr_cnt = sum(1 for v in article_temporal_cache.values() if v.get("published_vs_retrieved_checked"))
    review_status_dist = Counter(v.get("review_status_synced") for v in article_temporal_cache.values())

    manifest = {
        "mode": mode,
        "generated_at_utc": utc_now_iso(),
        "policy_versions": {
            "temporal": POLICY_VERSION_TEMPORAL,
            "c6": POLICY_VERSION_C6,
            "q7": RULE_VERSION_Q7,
            "stage_norm": RULE_VERSION_STAGE_NORM,
            "guards": RULE_VERSION_GUARDS,
            "attestation": RULE_VERSION_ATTESTATION,
            "logical_fact_id": LOGICAL_FACT_ID_RULE_VERSION,
        },
        "articles_processed": len(articles_seen),
        "raw_claims_after_span_ontology": len(raw_claims),
        "guarded_claims": len(guarded_claims),
        "quarantined_claims": len(all_quarantined),
        "quarantine_breakdown": dict(Counter(q["guard_reason"] for q in all_quarantined)),
        "temporal_basis_counts": dict(temporal_basis_counts),
        "html_files_scanned": html_scanned_cnt,
        "date_modified_found_articles": date_mod_found_cnt,
        "silent_edit_gt_24h_articles": silent_edits,
        "published_vs_retrieved_checked_count": pub_vs_retr_cnt,
        "review_status_synced_counts": dict(review_status_dist),
        "stage_norm_counts": dict(stage_norm_counts),
        "adjudication_counts": dict(adjudication_counts),
        "group2_attestation_counts": dict(group2_attestation_counts),
        "fact_versions_count": len(fact_versions),
        "kg_events_count": len(kg_events),
        "boundary_sha256": boundaries["boundary_sha256"],
        "snapshot_exclusion_counts": dict(exclusion_counts),
        "snapshots": snapshot_summary,
        "neo4j_stage418_parity": neo4j_report,
    }
    (out_dir / "stage_4_10_to_4_18_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 4.10-4.18 Production Engine (AMEND-2026-007 + B1a-Hotfix)")
    parser.add_argument("--claims-jsonl", type=Path, required=True)
    parser.add_argument("--s46-dates-jsonl", type=Path, required=True)
    parser.add_argument("--s46-decisions-jsonl", type=Path, default=None)
    parser.add_argument(
        "--s44-tables-dir",
        type=Path,
        default=Path("outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/tables"),
    )
    parser.add_argument(
        "--s44-workspace-dir",
        type=Path,
        default=Path("outputs/m1_s44_parser_v3_preexec_01/workspace"),
    )
    parser.add_argument(
        "--body-workspace-dir",
        type=Path,
        default=Path("outputs/m1_s45_expansion_full_20261208/workspace"),
    )
    parser.add_argument(
        "--expansion-workspaces",
        type=Path,
        nargs="*",
        default=[
            Path("outputs/s43_expansion_20261207/workspace"),
            Path("outputs/s43_expansion_wave2_20261207/workspace"),
        ],
    )
    parser.add_argument("--ontology-yaml", type=Path, default=Path("config/ontology.yaml"))
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--target-snapshots", type=int, default=10)
    parser.add_argument("--mode", choices=["dev_dryrun", "production"], default="dev_dryrun")
    parser.add_argument("--materialize-neo4j", action="store_true")
    parser.add_argument("--cleanup-neo4j-after-dryrun", action="store_true")
    parser.add_argument("--neo4j-uri", default=os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687"))
    parser.add_argument("--neo4j-user", default=os.environ.get("NEO4J_USERNAME", "neo4j"))
    parser.add_argument("--neo4j-password", default=os.environ.get("NEO4J_PASSWORD", ""))
    parser.add_argument("--neo4j-database", default=os.environ.get("NEO4J_DATABASE", "kg-parity-s418"))
    args = parser.parse_args()

    manifest = run_stage_4_10_to_4_18(
        claims_jsonl=args.claims_jsonl,
        s46_dates_jsonl=args.s46_dates_jsonl,
        s46_decisions_jsonl=args.s46_decisions_jsonl,
        s44_tables_dir=args.s44_tables_dir,
        s44_workspace_dir=args.s44_workspace_dir,
        body_workspace_dir=args.body_workspace_dir,
        expansion_workspaces=args.expansion_workspaces,
        ontology_yaml=args.ontology_yaml,
        out_dir=args.out_dir,
        target_snapshots=args.target_snapshots,
        mode=args.mode,
        materialize_neo4j=args.materialize_neo4j,
        cleanup_neo4j_after_dryrun=args.cleanup_neo4j_after_dryrun,
        neo4j_uri=args.neo4j_uri,
        neo4j_user=args.neo4j_user,
        neo4j_password=args.neo4j_password,
        neo4j_database=args.neo4j_database,
    )
    print(
        f"STAGE_4_10_TO_4_18_DONE mode={manifest['mode']} articles={manifest['articles_processed']} "
        f"fact_versions={manifest['fact_versions_count']} kg_events={manifest['kg_events_count']} "
        f"snapshots={len(manifest['snapshots'])} boundary_sha={manifest['boundary_sha256'][:12]}"
    )
    print(
        f"AUDIT_COUNTS tb={manifest['temporal_basis_counts']} rev={manifest['review_status_synced_counts']} "
        f"html_scanned={manifest['html_files_scanned']} pub_vs_retr={manifest['published_vs_retrieved_checked_count']}"
    )
    if manifest["neo4j_stage418_parity"]:
        n = manifest["neo4j_stage418_parity"]
        print(
            f"NEO4J_PARITY db={n['database']} verified={n['snapshots_verified']} "
            f"all_passed={n['all_parity_passed']} post_cleanup_nodes={n['post_cleanup_node_count']}"
        )


if __name__ == "__main__":
    main()
