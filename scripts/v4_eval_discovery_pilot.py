"""Step 2 (v4 Relation Discovery Pilot): submission validator, 1-to-1 claim matcher, and weighted coverage calculator.

Implements rubric v1.1 validation, pre-registered versioned 1-to-1 open-claim matching & agreement,
adjudication queue export, and decoupled Horvitz-Thompson weighted ontology coverage per Brief §5.
Does NOT generate labels or modify the locked 24-article annotator package.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import canonical_json, sha256_file  # noqa: E402

VALIDATOR_VERSION = "v4_discovery_validator_v1.0"
MATCHER_VERSION = "v4_open_claim_matcher_v1.0"
COVERAGE_VERSION = "v4_discovery_ht_coverage_v1.0"
EXPECTED_RUBRIC_VERSION = "v4_open_discovery_rubric_v1.1"

ESSENTIAL_CQS: tuple[str, ...] = ("CQ-01", "CQ-02", "CQ-03", "CQ-04", "CQ-05", "CQ-06")
VALID_QUESTION_GROUPS = frozenset((*ESSENTIAL_CQS, "OTHER_RELEVANT"))
VALID_ARTICLE_STATUSES = frozenset({"CLAIMS_FOUND", "NO_ELIGIBLE_CLAIM", "NEEDS_REVIEW"})
VALID_ASSERTION_STATUSES = frozenset({"ASSERTED", "SPECULATIVE", "NEGATED", "UNRESOLVED"})
VALID_TIME_PRECISIONS = frozenset({"EXACT_DATE", "MONTH", "QUARTER", "YEAR", "RELATIVE", "CONDITIONAL", "UNKNOWN"})
VALID_IDENT_STATUSES = frozenset({"NAMED", "UNNAMED", "COREF_UNCLEAR"})
VALID_ONTOLOGY_MAPPINGS = frozenset({"EXACT", "PARTIAL", "OUTSIDE", "UNRESOLVED"})

# Pre-registered matching constants (v4_open_claim_matcher_v1.0)
MIN_MATCH_SCORE = 0.45
AMBIGUITY_MARGIN = 0.05
EXACT_MATCH_MAX_EXACT_SIZE = 10

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def _norm_text(text: str | None) -> str:
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip().lower()


def _tokens(text: str | None) -> set[str]:
    norm = _norm_text(text)
    if not norm:
        return set()
    return set(_TOKEN_RE.findall(norm))


def _jaccard(a: set[Any], b: set[Any]) -> float:
    if not a and not b:
        return 0.0
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / float(len(union))


# -----------------------------------------------------------------------------
# 1. Submission Validator & Original Hash Locker
# -----------------------------------------------------------------------------


def _validate_spans(
    spans: Any,
    *,
    field_name: str,
    article_text: str,
    reading_id: str,
    claim_idx: int,
    required_nonempty: bool,
    errors: list[str],
) -> None:
    if not isinstance(spans, list):
        errors.append(f"{reading_id} claim#{claim_idx}: {field_name} must be a list")
        return
    if required_nonempty and not spans:
        errors.append(f"{reading_id} claim#{claim_idx}: {field_name} must be non-empty")
        return
    text_len = len(article_text)
    for sp_i, sp in enumerate(spans):
        if not isinstance(sp, dict):
            errors.append(f"{reading_id} claim#{claim_idx} {field_name}[{sp_i}]: must be an object")
            continue
        start = sp.get("start")
        end = sp.get("end")
        span_text = sp.get("text")
        supports = sp.get("supports")
        if not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool):
            errors.append(f"{reading_id} claim#{claim_idx} {field_name}[{sp_i}]: start/end must be ints")
            continue
        if not isinstance(span_text, str) or not span_text:
            errors.append(f"{reading_id} claim#{claim_idx} {field_name}[{sp_i}]: text must be non-empty string")
            continue
        if not isinstance(supports, list) or not supports or not all(isinstance(x, str) and x.strip() for x in supports):
            errors.append(f"{reading_id} claim#{claim_idx} {field_name}[{sp_i}]: supports must be non-empty list[str]")
        if not (0 <= start < end <= text_len):
            errors.append(
                f"{reading_id} claim#{claim_idx} {field_name}[{sp_i}]: invalid Unicode offset [{start}, {end}) for length {text_len}"
            )
            continue
        sliced = article_text[start:end]
        if sliced != span_text:
            errors.append(
                f"{reading_id} claim#{claim_idx} {field_name}[{sp_i}]: slice mismatch "
                f"article[{start}:{end}]={sliced!r} != {span_text!r}"
            )


def validate_submission(
    submission_path: Path,
    run_dir: Path,
    *,
    expected_annotator_id: str,
    expected_rubric_version: str | None = None,
) -> dict[str, Any]:
    """Validate one annotator JSONL submission fail-closed against the locked manifest and UTF-8 articles."""
    sm_path = run_dir / "sample_manifest.json"
    if not sm_path.is_file():
        raise FileNotFoundError(f"Missing sample_manifest.json in {run_dir}")
    if not submission_path.is_file():
        raise FileNotFoundError(f"Submission file not found: {submission_path}")

    manifest = json.loads(sm_path.read_text(encoding="utf-8"))
    resolved_rubric = expected_rubric_version or str(manifest.get("rubric_version") or EXPECTED_RUBRIC_VERSION)
    expected_by_id: dict[str, dict[str, Any]] = {str(s["reading_id"]): s for s in manifest["samples"]}
    expected_count = len(expected_by_id)

    raw_text = submission_path.read_text(encoding="utf-8", errors="strict")
    submission_sha256 = sha256_file(submission_path)

    errors: list[str] = []
    records_by_id: dict[str, dict[str, Any]] = {}
    seen_ids: list[str] = []
    total_claims = 0

    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        if not raw_line.strip():
            continue
        try:
            rec = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {line_no}: invalid JSON ({exc})")
            continue
        if not isinstance(rec, dict):
            errors.append(f"line {line_no}: JSON line must be an object")
            continue

        rid = str(rec.get("reading_id") or "").strip()
        if not rid:
            errors.append(f"line {line_no}: missing reading_id")
            continue
        seen_ids.append(rid)
        if rid in records_by_id:
            errors.append(f"line {line_no}: duplicate reading_id {rid}")
            continue
        if rid not in expected_by_id:
            errors.append(f"line {line_no}: unexpected reading_id {rid} not in manifest")
            continue

        m_item = expected_by_id[rid]
        art_path = run_dir / m_item["article_relpath"]
        if not art_path.is_file():
            errors.append(f"{rid}: article file missing on disk ({art_path})")
            continue
        art_sha_disk = sha256_file(art_path)
        if art_sha_disk != m_item["delivered_text_sha256"]:
            errors.append(f"{rid}: article on disk hash {art_sha_disk} != manifest {m_item['delivered_text_sha256']}")
            continue
        article_text = art_path.read_text(encoding="utf-8", errors="strict")

        # Annotator ID, rubric version, and delivered text SHA-256
        ann_id = str(rec.get("annotator_id") or "").strip()
        if ann_id != expected_annotator_id:
            errors.append(f"{rid}: annotator_id {ann_id!r} != expected {expected_annotator_id!r}")
        rubric = str(rec.get("rubric_version") or "").strip()
        if rubric != resolved_rubric:
            errors.append(f"{rid}: rubric_version {rubric!r} != expected {resolved_rubric!r}")
        sub_sha = str(rec.get("delivered_text_sha256") or "").strip()
        if sub_sha != m_item["delivered_text_sha256"]:
            errors.append(f"{rid}: delivered_text_sha256 {sub_sha!r} != manifest {m_item['delivered_text_sha256']!r}")

        status = str(rec.get("article_status") or "").strip()
        note = str(rec.get("article_note") or "").strip()
        claims = rec.get("claims")
        if status not in VALID_ARTICLE_STATUSES:
            errors.append(f"{rid}: invalid article_status {status!r}")
        if not isinstance(claims, list):
            errors.append(f"{rid}: claims must be a list")
            claims = []
        else:
            if status == "CLAIMS_FOUND" and len(claims) == 0:
                errors.append(f"{rid}: article_status=CLAIMS_FOUND requires at least 1 claim")
            if status == "NO_ELIGIBLE_CLAIM":
                if len(claims) != 0:
                    errors.append(f"{rid}: article_status=NO_ELIGIBLE_CLAIM must have empty claims list")
                if not note:
                    errors.append(f"{rid}: article_status=NO_ELIGIBLE_CLAIM requires non-empty article_note reason")
            if status == "NEEDS_REVIEW" and not note:
                errors.append(f"{rid}: article_status=NEEDS_REVIEW requires non-empty article_note reason")

        seen_claim_indices: set[int] = set()
        for ci_pos, claim in enumerate(claims, start=1):
            if not isinstance(claim, dict):
                errors.append(f"{rid} claim pos {ci_pos}: claim must be an object")
                continue
            c_idx = claim.get("claim_index")
            if not isinstance(c_idx, int) or isinstance(c_idx, bool) or c_idx <= 0:
                errors.append(f"{rid} claim pos {ci_pos}: claim_index must be positive int")
                c_idx_use = ci_pos
            else:
                if c_idx in seen_claim_indices:
                    errors.append(f"{rid}: duplicate claim_index {c_idx}")
                seen_claim_indices.add(c_idx)
                c_idx_use = c_idx

            qg = str(claim.get("question_group") or "").strip()
            if qg not in VALID_QUESTION_GROUPS:
                errors.append(f"{rid} claim#{c_idx_use}: invalid question_group {qg!r}")
            other_reason = claim.get("other_relevant_reason")
            if qg == "OTHER_RELEVANT":
                if not isinstance(other_reason, str) or not other_reason.strip():
                    errors.append(f"{rid} claim#{c_idx_use}: OTHER_RELEVANT requires non-empty other_relevant_reason")
            elif other_reason is not None and str(other_reason).strip():
                errors.append(f"{rid} claim#{c_idx_use}: other_relevant_reason must be null when question_group={qg}")

            pred = claim.get("predicate_text")
            if not isinstance(pred, str) or not pred.strip():
                errors.append(f"{rid} claim#{c_idx_use}: predicate_text must be non-empty string")

            stage = claim.get("event_stage")
            if not isinstance(stage, str) or not stage.strip():
                errors.append(f"{rid} claim#{c_idx_use}: event_stage must be non-empty string")

            astat = str(claim.get("assertion_status") or "").strip()
            if astat not in VALID_ASSERTION_STATUSES:
                errors.append(f"{rid} claim#{c_idx_use}: invalid assertion_status {astat!r}")

            # Rubric v1.1 requires announced_at_text key explicitly (str or None)
            for tfield in ("announced_at_text", "valid_from_text", "valid_to_text"):
                if tfield not in claim:
                    errors.append(f"{rid} claim#{c_idx_use}: missing required rubric v1.1 field {tfield}")
                elif claim[tfield] is not None and not isinstance(claim[tfield], str):
                    errors.append(f"{rid} claim#{c_idx_use}: {tfield} must be string or null")

            tprec = str(claim.get("time_precision") or "").strip()
            if tprec not in VALID_TIME_PRECISIONS:
                errors.append(f"{rid} claim#{c_idx_use}: invalid time_precision {tprec!r}")

            parts = claim.get("participants")
            if not isinstance(parts, list) or not parts:
                errors.append(f"{rid} claim#{c_idx_use}: participants must be non-empty list")
            else:
                for pi, part in enumerate(parts):
                    if not isinstance(part, dict):
                        errors.append(f"{rid} claim#{c_idx_use} participant[{pi}]: must be object")
                        continue
                    if not isinstance(part.get("role"), str) or not part["role"].strip():
                        errors.append(f"{rid} claim#{c_idx_use} participant[{pi}]: role must be non-empty string")
                    if not isinstance(part.get("mention_text"), str) or not part["mention_text"].strip():
                        errors.append(f"{rid} claim#{c_idx_use} participant[{pi}]: mention_text must be non-empty string")
                    if str(part.get("identification_status") or "").strip() not in VALID_IDENT_STATUSES:
                        errors.append(
                            f"{rid} claim#{c_idx_use} participant[{pi}]: invalid identification_status {part.get('identification_status')!r}"
                        )

            _validate_spans(
                claim.get("evidence_spans"),
                field_name="evidence_spans",
                article_text=article_text,
                reading_id=rid,
                claim_idx=c_idx_use,
                required_nonempty=True,
                errors=errors,
            )
            _validate_spans(
                claim.get("time_basis_spans"),
                field_name="time_basis_spans",
                article_text=article_text,
                reading_id=rid,
                claim_idx=c_idx_use,
                required_nonempty=False,
                errors=errors,
            )
            total_claims += 1

        records_by_id[rid] = rec

    missing_ids = sorted(set(expected_by_id) - set(records_by_id))
    if missing_ids:
        errors.append(f"Missing {len(missing_ids)}/{expected_count} reading_ids: {missing_ids}")

    return {
        "validator_version": VALIDATOR_VERSION,
        "valid": len(errors) == 0,
        "annotator_id": expected_annotator_id,
        "rubric_version": resolved_rubric,
        "submission_path": str(submission_path),
        "submission_sha256": submission_sha256,
        "expected_articles": expected_count,
        "valid_article_records": len(records_by_id),
        "total_claims": total_claims,
        "errors": errors,
        "records_by_id": records_by_id,
    }


def record_submission_lock(
    *,
    out_dir: Path,
    version_tag: str,
    val_a: dict[str, Any],
    val_b: dict[str, Any],
) -> Path:
    """Write an immutable versioned lock record hashing both original submissions (refuses overwrite)."""
    if not val_a["valid"] or not val_b["valid"]:
        raise ValueError("Cannot lock submissions when validation errors exist")
    rubric_a = str(val_a.get("rubric_version") or EXPECTED_RUBRIC_VERSION)
    rubric_b = str(val_b.get("rubric_version") or EXPECTED_RUBRIC_VERSION)
    if rubric_a != rubric_b:
        raise ValueError(f"Rubric version mismatch between A ({rubric_a}) and B ({rubric_b})")
    out_dir.mkdir(parents=True, exist_ok=True)
    lock_path = out_dir / f"submissions_lock_{version_tag}.json"
    if lock_path.exists():
        raise FileExistsError(f"Submission lock version already exists (create a new version_tag): {lock_path}")
    payload = {
        "validator_version": VALIDATOR_VERSION,
        "version_tag": version_tag,
        "locked_at_utc": datetime.now(timezone.utc).isoformat(),
        "rubric_version": rubric_a,
        "annotator_a": {
            "annotator_id": val_a["annotator_id"],
            "path": val_a["submission_path"],
            "sha256": val_a["submission_sha256"],
            "articles": val_a["valid_article_records"],
            "total_claims": val_a["total_claims"],
        },
        "annotator_b": {
            "annotator_id": val_b["annotator_id"],
            "path": val_b["submission_path"],
            "sha256": val_b["submission_sha256"],
            "articles": val_b["valid_article_records"],
            "total_claims": val_b["total_claims"],
        },
    }
    lock_path.write_bytes(canonical_json(payload).encode("utf-8"))
    return lock_path


# -----------------------------------------------------------------------------
# 2. Versioned 1-to-1 Open-Claim Matcher, Agreement & Adjudication Tickets
# -----------------------------------------------------------------------------


def _span_char_set(spans: list[dict[str, Any]]) -> set[int]:
    chars: set[int] = set()
    for sp in spans:
        chars.update(range(int(sp["start"]), int(sp["end"])))
    return chars


def _span_iou(spans_a: list[dict[str, Any]], spans_b: list[dict[str, Any]]) -> float:
    return _jaccard(_span_char_set(spans_a), _span_char_set(spans_b))


def _participant_mentions(claim: dict[str, Any]) -> set[str]:
    return {_norm_text(p.get("mention_text")) for p in claim.get("participants", []) if _norm_text(p.get("mention_text"))}


def _participant_role_pairs(claim: dict[str, Any]) -> set[tuple[str, str]]:
    return {
        (_norm_text(p.get("role")), _norm_text(p.get("mention_text")))
        for p in claim.get("participants", [])
        if _norm_text(p.get("mention_text"))
    }


def score_claim_pair(claim_a: dict[str, Any], claim_b: dict[str, Any]) -> dict[str, Any]:
    """Compute pre-registered similarity score and admissibility for a candidate (claim_a, claim_b) pair."""
    qg_same = _norm_text(claim_a.get("question_group")) == _norm_text(claim_b.get("question_group"))
    stage_a = _norm_text(claim_a.get("event_stage"))
    stage_b = _norm_text(claim_b.get("event_stage"))
    stage_same = stage_a == stage_b

    mentions_a = _participant_mentions(claim_a)
    mentions_b = _participant_mentions(claim_b)
    part_j = _jaccard(mentions_a, mentions_b)
    role_pair_j = _jaccard(_participant_role_pairs(claim_a), _participant_role_pairs(claim_b))

    pred_j = _jaccard(_tokens(claim_a.get("predicate_text")), _tokens(claim_b.get("predicate_text")))
    span_iou = _span_iou(claim_a.get("evidence_spans", []), claim_b.get("evidence_spans", []))

    # Admissibility rules (v4_open_claim_matcher_v1.0):
    # - Requires shared participant anchor (part_j >= 0.50).
    # - Prevents cross-matching two distinct events in the same sentence with different question_group
    #   unless predicate & participants strongly align.
    # - Handles same-entity acquisition stages ("SIGNED" vs "COMPLETED"):
    #     * Different spans (span_iou == 0) + different stage + low predicate overlap -> distinct events (inadmissible).
    #     * Same span (span_iou >= 0.50) + same qg + shared participants -> admissible as stage-disagreement candidate.
    # - Handles same event narrated in two different paragraphs (span_iou == 0) when qg & participants & (stage or pred) align.
    admissible = False
    if part_j >= 0.50:
        if qg_same and stage_same and (pred_j >= 0.25 or span_iou >= 0.25 or role_pair_j >= 0.50):
            admissible = True
        elif qg_same and not stage_same:
            if span_iou >= 0.50:
                admissible = True
            elif pred_j >= 0.50:
                admissible = True
        elif not qg_same and stage_same and pred_j >= 0.50 and span_iou >= 0.25:
            admissible = True

    if not admissible:
        score = 0.0
    else:
        score = (
            0.35 * part_j
            + 0.20 * pred_j
            + 0.20 * (1.0 if stage_same else 0.0)
            + 0.15 * (1.0 if qg_same else 0.0)
            + 0.10 * span_iou
        )
        if score < MIN_MATCH_SCORE:
            admissible = False
            score = 0.0

    return {
        "admissible": admissible,
        "score": round(score, 6),
        "part_j": round(part_j, 6),
        "role_pair_j": round(role_pair_j, 6),
        "pred_j": round(pred_j, 6),
        "span_iou": round(span_iou, 6),
        "qg_same": qg_same,
        "stage_same": stage_same,
    }


def _enumerate_top_matchings(
    n_a: int,
    n_b: int,
    weights: dict[tuple[int, int], float],
) -> list[tuple[float, tuple[tuple[int, int], ...]]]:
    """Find top-2 maximum-weight 1-to-1 matchings (exact for typical article sizes <= 10; greedy+tie check fallback)."""
    if n_a == 0 or n_b == 0 or not weights:
        return [(0.0, ())]

    if max(n_a, n_b) <= EXACT_MATCH_MAX_EXACT_SIZE:
        adj: list[list[tuple[int, float]]] = [[] for _ in range(n_a)]
        for (i, j), w in sorted(weights.items()):
            adj[i].append((j, w))
        suffix_max = [0.0] * (n_a + 1)
        for i in range(n_a - 1, -1, -1):
            suffix_max[i] = suffix_max[i + 1] + (max((w for _, w in adj[i]), default=0.0))

        top_solutions: list[tuple[float, tuple[tuple[int, int], ...]]] = []
        used_b = [False] * n_b
        current: list[tuple[int, int]] = []

        def _record(total: float) -> None:
            sol = (round(total, 6), tuple(current))
            top_solutions.append(sol)
            top_solutions.sort(key=lambda x: (-x[0], -len(x[1]), x[1]))
            if len(top_solutions) > 2:
                top_solutions.pop()

        def _dfs(idx: int, total: float) -> None:
            if len(top_solutions) == 2 and total + suffix_max[idx] + 1e-9 < top_solutions[1][0]:
                return
            if idx == n_a:
                _record(total)
                return
            for j, w in sorted(adj[idx], key=lambda item: (-item[1], item[0])):
                if not used_b[j]:
                    used_b[j] = True
                    current.append((idx, j))
                    _dfs(idx + 1, total + w)
                    current.pop()
                    used_b[j] = False
            # Also allow leaving idx unmatched
            _dfs(idx + 1, total)

        _dfs(0, 0.0)
        return top_solutions

    # Deterministic greedy fallback for unusually large articles (> 10 claims)
    edges = sorted(weights.items(), key=lambda kv: (-kv[1], kv[0]))
    used_a: set[int] = set()
    used_b_set: set[int] = set()
    chosen: list[tuple[int, int]] = []
    total = 0.0
    for (i, j), w in edges:
        if i not in used_a and j not in used_b_set:
            used_a.add(i)
            used_b_set.add(j)
            chosen.append((i, j))
            total += w
    return [(round(total, 6), tuple(sorted(chosen)))]


def compare_matched_claims(claim_a: dict[str, Any], claim_b: dict[str, Any]) -> list[str]:
    """Return sorted list of fields where two matched claims disagree."""
    disagreements: list[str] = []
    if _norm_text(claim_a.get("question_group")) != _norm_text(claim_b.get("question_group")):
        disagreements.append("question_group")
    if _participant_role_pairs(claim_a) != _participant_role_pairs(claim_b):
        disagreements.append("participants")
    if _norm_text(claim_a.get("event_stage")) != _norm_text(claim_b.get("event_stage")):
        disagreements.append("event_stage")
    if _norm_text(claim_a.get("assertion_status")) != _norm_text(claim_b.get("assertion_status")):
        disagreements.append("assertion_status")
    if _span_char_set(claim_a.get("evidence_spans", [])) != _span_char_set(claim_b.get("evidence_spans", [])):
        disagreements.append("evidence_spans")
    if _norm_text(claim_a.get("announced_at_text")) != _norm_text(claim_b.get("announced_at_text")):
        disagreements.append("announced_at_text")
    if _norm_text(claim_a.get("valid_from_text")) != _norm_text(claim_b.get("valid_from_text")):
        disagreements.append("valid_from_text")
    if _norm_text(claim_a.get("valid_to_text")) != _norm_text(claim_b.get("valid_to_text")):
        disagreements.append("valid_to_text")
    if _norm_text(claim_a.get("time_precision")) != _norm_text(claim_b.get("time_precision")):
        disagreements.append("time_precision")
    if _norm_text(claim_a.get("speaker_text")) != _norm_text(claim_b.get("speaker_text")):
        disagreements.append("speaker_text")
    return sorted(disagreements)


def match_article_claims(
    reading_id: str,
    claims_a: list[dict[str, Any]],
    claims_b: list[dict[str, Any]],
    *,
    ambiguity_margin: float = AMBIGUITY_MARGIN,
) -> dict[str, Any]:
    """Run versioned 1-to-1 matching on one article's claims and detect multi-assignment ambiguity."""
    n_a, n_b = len(claims_a), len(claims_b)
    pair_details: dict[tuple[int, int], dict[str, Any]] = {}
    weights: dict[tuple[int, int], float] = {}

    for i, ca in enumerate(claims_a):
        for j, cb in enumerate(claims_b):
            info = score_claim_pair(ca, cb)
            pair_details[(i, j)] = info
            if info["admissible"]:
                weights[(i, j)] = info["score"]

    top_sols = _enumerate_top_matchings(n_a, n_b, weights)
    best_weight, best_pairs = top_sols[0]

    ambiguous = False
    competing_matchings: list[dict[str, Any]] = []
    if len(top_sols) >= 2 and best_weight > 0.0:
        second_weight, second_pairs = top_sols[1]
        if second_pairs != best_pairs and (best_weight - second_weight) <= ambiguity_margin:
            ambiguous = True
            for rank_idx, (w_val, p_list) in enumerate(top_sols, start=1):
                competing_matchings.append(
                    {
                        "option_rank": rank_idx,
                        "total_weight": w_val,
                        "pairs": [
                            {
                                "claim_index_a": claims_a[i]["claim_index"],
                                "claim_index_b": claims_b[j]["claim_index"],
                                "score": pair_details[(i, j)]["score"],
                            }
                            for i, j in p_list
                        ],
                    }
                )

    matched_a = {i for i, _ in best_pairs}
    matched_b = {j for _, j in best_pairs}

    matched_records: list[dict[str, Any]] = []
    for i, j in best_pairs:
        ca, cb = claims_a[i], claims_b[j]
        disag = compare_matched_claims(ca, cb)
        matched_records.append(
            {
                "reading_id": reading_id,
                "claim_index_a": ca["claim_index"],
                "claim_index_b": cb["claim_index"],
                "match_score": pair_details[(i, j)]["score"],
                "span_iou": pair_details[(i, j)]["span_iou"],
                "part_j": pair_details[(i, j)]["part_j"],
                "pred_j": pair_details[(i, j)]["pred_j"],
                "field_disagreements": disag,
                "exact_all_fields": len(disag) == 0,
                "claim_a": ca,
                "claim_b": cb,
            }
        )

    unmatched_a = [
        {"reading_id": reading_id, "claim_index_a": claims_a[i]["claim_index"], "claim_a": claims_a[i]}
        for i in range(n_a)
        if i not in matched_a
    ]
    unmatched_b = [
        {"reading_id": reading_id, "claim_index_b": claims_b[j]["claim_index"], "claim_b": claims_b[j]}
        for j in range(n_b)
        if j not in matched_b
    ]

    return {
        "reading_id": reading_id,
        "matcher_version": MATCHER_VERSION,
        "match_status": "AMBIGUOUS_MATCH_NEEDS_REVIEW" if ambiguous else "RESOLVED",
        "n_A": n_a,
        "n_B": n_b,
        "m": 0 if ambiguous else len(best_pairs),
        "m_tentative": len(best_pairs),
        "best_total_weight": best_weight,
        "ambiguous_matching": ambiguous,
        "competing_matchings": competing_matchings,
        "matched_pairs": matched_records,
        "unmatched_a": unmatched_a,
        "unmatched_b": unmatched_b,
    }


def compute_agreement_and_adjudication(
    val_a: dict[str, Any],
    val_b: dict[str, Any],
    manifest: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Aggregate 1-to-1 agreement metrics across all articles and emit adjudication tickets referencing both originals."""
    if not val_a["valid"] or not val_b["valid"]:
        raise ValueError("Both submissions must pass validation before agreement & adjudication")

    by_id = {str(s["reading_id"]): s for s in manifest["samples"]}
    total_n_a = 0
    total_n_b = 0
    total_m_confirmed = 0
    total_m_tentative = 0
    ambiguous_articles: list[str] = []
    field_disag_counts: Counter[str] = Counter()
    all_unmatched_a: list[dict[str, Any]] = []
    all_unmatched_b: list[dict[str, Any]] = []
    per_article: list[dict[str, Any]] = []
    tickets: list[dict[str, Any]] = []

    ticket_seq = 0
    for rid in sorted(by_id):
        meta = by_id[rid]
        rec_a = val_a["records_by_id"][rid]
        rec_b = val_b["records_by_id"][rid]
        res = match_article_claims(rid, rec_a["claims"], rec_b["claims"])
        per_article.append(
            {
                "reading_id": rid,
                "story_group_id": meta["story_group_id"],
                "match_status": res["match_status"],
                "n_A": res["n_A"],
                "n_B": res["n_B"],
                "m": res["m"],
                "m_tentative": res["m_tentative"],
            }
        )
        total_n_a += res["n_A"]
        total_n_b += res["n_B"]
        total_m_confirmed += res["m"]
        total_m_tentative += res["m_tentative"]

        if res["ambiguous_matching"]:
            ambiguous_articles.append(rid)
            ticket_seq += 1
            tickets.append(
                {
                    "ticket_id": f"ADJ_{ticket_seq:04d}",
                    "item_type": "AMBIGUOUS_MATCH_REVIEW",
                    "reading_id": rid,
                    "story_group_id": meta["story_group_id"],
                    "doc_version_id": meta["doc_version_id"],
                    "delivered_text_sha256": meta["delivered_text_sha256"],
                    "annotator_a_sha256": val_a["submission_sha256"],
                    "annotator_b_sha256": val_b["submission_sha256"],
                    "competing_matchings": res["competing_matchings"],
                    "claims_a": rec_a["claims"],
                    "claims_b": rec_b["claims"],
                    "adjudication_decision": "",
                    "adjudication_reason": "",
                    "selected_claim": None,
                    "ontology_mapping": "",
                    "mapping_reason": "",
                    "in_primary_denominator": None,
                    "rubric_section_ref": "",
                }
            )
            continue

        for mp in res["matched_pairs"]:
            for f in mp["field_disagreements"]:
                field_disag_counts[f] += 1
            ticket_seq += 1
            tickets.append(
                {
                    "ticket_id": f"ADJ_{ticket_seq:04d}",
                    "item_type": "MATCHED_AGREE" if mp["exact_all_fields"] else "MATCHED_DISAGREE",
                    "reading_id": rid,
                    "story_group_id": meta["story_group_id"],
                    "doc_version_id": meta["doc_version_id"],
                    "delivered_text_sha256": meta["delivered_text_sha256"],
                    "annotator_a_sha256": val_a["submission_sha256"],
                    "annotator_b_sha256": val_b["submission_sha256"],
                    "claim_ref_a": f"{rid}:A:{mp['claim_index_a']}",
                    "claim_ref_b": f"{rid}:B:{mp['claim_index_b']}",
                    "match_score": mp["match_score"],
                    "span_iou": mp["span_iou"],
                    "field_disagreements": mp["field_disagreements"],
                    "claim_a": mp["claim_a"],
                    "claim_b": mp["claim_b"],
                    "adjudication_decision": "",
                    "adjudication_reason": "",
                    "selected_claim": None,
                    "ontology_mapping": "",
                    "mapping_reason": "",
                    "in_primary_denominator": None,
                    "rubric_section_ref": "",
                }
            )

        for ua in res["unmatched_a"]:
            all_unmatched_a.append({"reading_id": rid, "claim_index_a": ua["claim_index_a"]})
            ticket_seq += 1
            tickets.append(
                {
                    "ticket_id": f"ADJ_{ticket_seq:04d}",
                    "item_type": "UNMATCHED_A",
                    "reading_id": rid,
                    "story_group_id": meta["story_group_id"],
                    "doc_version_id": meta["doc_version_id"],
                    "delivered_text_sha256": meta["delivered_text_sha256"],
                    "annotator_a_sha256": val_a["submission_sha256"],
                    "annotator_b_sha256": val_b["submission_sha256"],
                    "claim_ref_a": f"{rid}:A:{ua['claim_index_a']}",
                    "claim_ref_b": None,
                    "field_disagreements": ["unmatched_claim"],
                    "claim_a": ua["claim_a"],
                    "claim_b": None,
                    "adjudication_decision": "",
                    "adjudication_reason": "",
                    "selected_claim": None,
                    "ontology_mapping": "",
                    "mapping_reason": "",
                    "in_primary_denominator": None,
                    "rubric_section_ref": "",
                }
            )

        for ub in res["unmatched_b"]:
            all_unmatched_b.append({"reading_id": rid, "claim_index_b": ub["claim_index_b"]})
            ticket_seq += 1
            tickets.append(
                {
                    "ticket_id": f"ADJ_{ticket_seq:04d}",
                    "item_type": "UNMATCHED_B",
                    "reading_id": rid,
                    "story_group_id": meta["story_group_id"],
                    "doc_version_id": meta["doc_version_id"],
                    "delivered_text_sha256": meta["delivered_text_sha256"],
                    "annotator_a_sha256": val_a["submission_sha256"],
                    "annotator_b_sha256": val_b["submission_sha256"],
                    "claim_ref_a": None,
                    "claim_ref_b": f"{rid}:B:{ub['claim_index_b']}",
                    "field_disagreements": ["unmatched_claim"],
                    "claim_a": None,
                    "claim_b": ub["claim_b"],
                    "adjudication_decision": "",
                    "adjudication_reason": "",
                    "selected_claim": None,
                    "ontology_mapping": "",
                    "mapping_reason": "",
                    "in_primary_denominator": None,
                    "rubric_section_ref": "",
                }
            )

    denom = total_n_a + total_n_b
    agreement_score: float | str = "UNDEFINED" if denom == 0 else round((2.0 * total_m_confirmed) / float(denom), 6)
    agreement_tentative: float | str = "UNDEFINED" if denom == 0 else round((2.0 * total_m_tentative) / float(denom), 6)

    report = {
        "matcher_version": MATCHER_VERSION,
        "rubric_version": EXPECTED_RUBRIC_VERSION,
        "annotator_a_sha256": val_a["submission_sha256"],
        "annotator_b_sha256": val_b["submission_sha256"],
        "m": total_m_confirmed,
        "m_tentative_including_ambiguous": total_m_tentative,
        "n_A": total_n_a,
        "n_B": total_n_b,
        "agreement_2m_over_nA_plus_nB": agreement_score,
        "agreement_tentative": agreement_tentative,
        "ambiguous_match_articles": ambiguous_articles,
        "unmatched_a_count": len(all_unmatched_a),
        "unmatched_b_count": len(all_unmatched_b),
        "unmatched_a": all_unmatched_a,
        "unmatched_b": all_unmatched_b,
        "field_disagreement_counts": dict(sorted(field_disag_counts.items())),
        "adjudication_ticket_count": len(tickets),
        "per_article": per_article,
    }
    return report, tickets


# -----------------------------------------------------------------------------
# 3. Decoupled Horvitz-Thompson Weighted Ontology Coverage Calculator
# -----------------------------------------------------------------------------


def compute_weighted_coverage(
    manifest: dict[str, Any],
    adjudicated_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute Horvitz-Thompson weighted ontology coverage from adjudicated claims & manifest weights (Brief §5).

    Strictly decoupled from agreement measurement. Only sample_arm == 'DISCOVERY' enters primary estimates;
    OTHER_RELEVANT is always reported separately and excluded from the primary CQ denominator D_i.
    """
    discovery_by_id = {
        str(s["reading_id"]): s
        for s in manifest["samples"]
        if str(s.get("sample_arm") or "DISCOVERY") == "DISCOVERY"
    }
    adj_by_id: dict[str, dict[str, Any]] = {}
    for rec in adjudicated_records:
        rid = str(rec.get("reading_id") or "").strip()
        if not rid:
            raise ValueError("Adjudicated record missing reading_id")
        if rid in adj_by_id:
            raise ValueError(f"Duplicate reading_id in adjudicated records: {rid}")
        adj_by_id[rid] = rec

    missing = sorted(set(discovery_by_id) - set(adj_by_id))
    if missing:
        raise ValueError(f"Adjudicated file missing DISCOVERY reading_ids: {missing}")

    sum_w = 0.0
    weighted_M = 0.0
    weighted_D = 0.0
    weighted_unrep = 0.0
    raw_M = 0
    raw_D = 0
    articles_with_D_gt_0 = 0
    articles_with_unrep = 0
    no_eligible_claim_articles = 0
    story_groups_all: set[str] = set()
    story_groups_with_D: set[str] = set()

    primary_mapping_raw: Counter[str] = Counter()
    primary_mapping_weighted: dict[str, float] = {k: 0.0 for k in VALID_ONTOLOGY_MAPPINGS}

    # Separate OTHER_RELEVANT tracking
    other_raw_total = 0
    other_weighted_total = 0.0
    other_mapping_raw: Counter[str] = Counter()
    other_articles_count = 0
    other_reasons: list[dict[str, str]] = []

    # Stratified breakdowns
    by_source: dict[str, dict[str, float]] = {}
    by_window: dict[str, dict[str, float]] = {}
    by_cq: dict[str, dict[str, float]] = {cq: {"raw_M": 0, "raw_D": 0, "weighted_M": 0.0, "weighted_D": 0.0} for cq in ESSENTIAL_CQS}
    per_article_rows: list[dict[str, Any]] = []

    for rid in sorted(discovery_by_id):
        meta = discovery_by_id[rid]
        adj = adj_by_id[rid]
        w_i = float(meta["w_i"])
        src = str(meta.get("source_id") or "unknown")
        wid = str(meta.get("window_id") or "unknown")
        sg_id = str(meta["story_group_id"])
        story_groups_all.add(sg_id)
        sum_w += w_i

        for bucket_map, key in ((by_source, src), (by_window, wid)):
            if key not in bucket_map:
                bucket_map[key] = {"sum_w": 0.0, "articles": 0, "raw_M": 0, "raw_D": 0, "weighted_M": 0.0, "weighted_D": 0.0}
            bucket_map[key]["sum_w"] += w_i
            bucket_map[key]["articles"] += 1

        status = str(adj.get("article_status") or "").strip()
        if status == "NO_ELIGIBLE_CLAIM":
            no_eligible_claim_articles += 1

        d_i = 0
        m_i = 0
        other_i = 0
        for claim in adj.get("adjudicated_claims", []):
            qg = str(claim.get("question_group") or "").strip()
            mapping = str(claim.get("ontology_mapping") or "").strip()
            if mapping not in VALID_ONTOLOGY_MAPPINGS:
                raise ValueError(f"{rid}: invalid ontology_mapping {mapping!r}")
            in_denom = bool(claim.get("in_primary_denominator", True))

            if qg == "OTHER_RELEVANT":
                other_i += 1
                other_raw_total += 1
                other_weighted_total += w_i
                other_mapping_raw[mapping] += 1
                other_reasons.append(
                    {"reading_id": rid, "reason": str(claim.get("other_relevant_reason") or "").strip(), "mapping": mapping}
                )
                continue

            if qg not in ESSENTIAL_CQS:
                raise ValueError(f"{rid}: invalid question_group {qg!r}")
            if not in_denom:
                continue

            d_i += 1
            primary_mapping_raw[mapping] += 1
            primary_mapping_weighted[mapping] += w_i
            by_cq[qg]["raw_D"] += 1
            by_cq[qg]["weighted_D"] += w_i
            if mapping == "EXACT":
                m_i += 1
                by_cq[qg]["raw_M"] += 1
                by_cq[qg]["weighted_M"] += w_i

        if other_i > 0:
            other_articles_count += 1
        if d_i > 0:
            articles_with_D_gt_0 += 1
            story_groups_with_D.add(sg_id)
        if d_i > m_i:
            articles_with_unrep += 1

        raw_D += d_i
        raw_M += m_i
        weighted_D += w_i * d_i
        weighted_M += w_i * m_i
        weighted_unrep += w_i * (d_i - m_i)

        for bucket_map, key in ((by_source, src), (by_window, wid)):
            bucket_map[key]["raw_D"] += d_i
            bucket_map[key]["raw_M"] += m_i
            bucket_map[key]["weighted_D"] += w_i * d_i
            bucket_map[key]["weighted_M"] += w_i * m_i

        per_article_rows.append(
            {
                "reading_id": rid,
                "story_group_id": sg_id,
                "source_id": src,
                "window_id": wid,
                "w_i": w_i,
                "article_status": status,
                "D_i": d_i,
                "M_i": m_i,
                "unrepresented_i": d_i - m_i,
                "other_relevant_i": other_i,
            }
        )

    def _ratio(num: float, den: float) -> float | str:
        return "UNDEFINED" if den == 0 else round(num / float(den), 6)

    for bmap in (by_source, by_window):
        for stats in bmap.values():
            stats["weighted_coverage"] = _ratio(stats["weighted_M"], stats["weighted_D"])
            stats["raw_coverage"] = _ratio(stats["raw_M"], stats["raw_D"])
    for stats in by_cq.values():
        stats["weighted_coverage"] = _ratio(stats["weighted_M"], stats["weighted_D"])
        stats["raw_coverage"] = _ratio(stats["raw_M"], stats["raw_D"])

    n_articles = len(discovery_by_id)
    return {
        "coverage_version": COVERAGE_VERSION,
        "sample_arm": "DISCOVERY",
        "primary_scope": list(ESSENTIAL_CQS),
        "contributing_articles_total": n_articles,
        "contributing_articles_with_D_gt_0": articles_with_D_gt_0,
        "contributing_articles_with_unrepresented": articles_with_unrep,
        "no_eligible_claim_articles": no_eligible_claim_articles,
        "unique_story_groups_total": len(story_groups_all),
        "unique_story_groups_with_D_gt_0": len(story_groups_with_D),
        "sum_weights": round(sum_w, 6),
        "raw_numerator_M": raw_M,
        "raw_denominator_D": raw_D,
        "raw_coverage": _ratio(raw_M, raw_D),
        "weighted_numerator_wM": round(weighted_M, 6),
        "weighted_denominator_wD": round(weighted_D, 6),
        "weighted_coverage": _ratio(weighted_M, weighted_D),
        "weighted_unrepresented_numerator": round(weighted_unrep, 6),
        "weighted_unrepresented_per_article": _ratio(weighted_unrep, sum_w),
        "raw_unrepresented_per_article": _ratio(raw_D - raw_M, n_articles),
        "primary_mapping_breakdown_raw": {k: int(primary_mapping_raw.get(k, 0)) for k in sorted(VALID_ONTOLOGY_MAPPINGS)},
        "primary_mapping_breakdown_weighted": {k: round(primary_mapping_weighted[k], 6) for k in sorted(VALID_ONTOLOGY_MAPPINGS)},
        "other_relevant_separate": {
            "raw_claims": other_raw_total,
            "weighted_claims": round(other_weighted_total, 6),
            "contributing_articles": other_articles_count,
            "mapping_breakdown_raw": {k: int(other_mapping_raw.get(k, 0)) for k in sorted(VALID_ONTOLOGY_MAPPINGS)},
            "reasons": other_reasons,
        },
        "by_source": by_source,
        "by_window": by_window,
        "by_cq": by_cq,
        "per_article": per_article_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="Validate annotator_a.jsonl and/or annotator_b.jsonl against locked package")
    p_val.add_argument("--run-dir", type=Path, required=True)
    p_val.add_argument("--submission", type=Path, required=True)
    p_val.add_argument("--annotator-id", type=str, required=True, choices=["A", "B"])

    p_match = sub.add_parser("match", help="Validate, lock both originals, compute 1-to-1 agreement, and export adjudication queue")
    p_match.add_argument("--run-dir", type=Path, required=True)
    p_match.add_argument("--submission-a", type=Path, required=True)
    p_match.add_argument("--submission-b", type=Path, required=True)
    p_match.add_argument("--version-tag", type=str, default="v1")
    p_match.add_argument("--out-dir", type=Path, default=None)

    p_cov = sub.add_parser("coverage", help="Compute decoupled Horvitz-Thompson weighted coverage from adjudicated.jsonl")
    p_cov.add_argument("--run-dir", type=Path, required=True)
    p_cov.add_argument("--adjudicated", type=Path, required=True)
    p_cov.add_argument("--out", type=Path, default=None)

    args = parser.parse_args()

    if args.cmd == "validate":
        res = validate_submission(args.submission, args.run_dir, expected_annotator_id=args.annotator_id)
        summary = {k: v for k, v in res.items() if k != "records_by_id"}
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0 if res["valid"] else 1

    if args.cmd == "match":
        val_a = validate_submission(args.submission_a, args.run_dir, expected_annotator_id="A")
        val_b = validate_submission(args.submission_b, args.run_dir, expected_annotator_id="B")
        if not val_a["valid"] or not val_b["valid"]:
            print(
                json.dumps(
                    {
                        "valid_a": val_a["valid"],
                        "errors_a": val_a["errors"],
                        "valid_b": val_b["valid"],
                        "errors_b": val_b["errors"],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 1
        out_dir = args.out_dir or (args.run_dir / "reports" / f"agreement_{args.version_tag}")
        if out_dir.exists():
            raise FileExistsError(f"Output directory already exists (use a new --version-tag or --out-dir): {out_dir}")
        manifest = json.loads((args.run_dir / "sample_manifest.json").read_text(encoding="utf-8"))
        lock_path = record_submission_lock(out_dir=out_dir, version_tag=args.version_tag, val_a=val_a, val_b=val_b)
        report, tickets = compute_agreement_and_adjudication(val_a, val_b, manifest)
        report_path = out_dir / "agreement_report.json"
        report_path.write_bytes(canonical_json(report).encode("utf-8"))
        queue_path = out_dir / "adjudication_queue.jsonl"
        with queue_path.open("w", encoding="utf-8", newline="\n") as handle:
            for t in tickets:
                handle.write(json.dumps(t, ensure_ascii=False) + "\n")
        print(
            json.dumps(
                {
                    "lock_path": str(lock_path),
                    "agreement_report": str(report_path),
                    "adjudication_queue": str(queue_path),
                    "m": report["m"],
                    "n_A": report["n_A"],
                    "n_B": report["n_B"],
                    "agreement": report["agreement_2m_over_nA_plus_nB"],
                    "ambiguous_match_articles": report["ambiguous_match_articles"],
                    "ticket_count": len(tickets),
                    "agreement_report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "coverage":
        manifest = json.loads((args.run_dir / "sample_manifest.json").read_text(encoding="utf-8"))
        adj_records = [
            json.loads(ln)
            for ln in args.adjudicated.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        cov = compute_weighted_coverage(manifest, adj_records)
        if args.out is not None:
            if args.out.exists():
                raise FileExistsError(f"Coverage output already exists: {args.out}")
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_bytes(canonical_json(cov).encode("utf-8"))
        print(json.dumps({k: v for k, v in cov.items() if k != "per_article"}, ensure_ascii=False, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
