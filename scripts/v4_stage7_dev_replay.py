"""Step 5B — Stage 7 Dev 3-Snapshot Temporal Replay (Option D1, Ontology v2.0).

TECHNICAL_TEMPORAL_REPLAY_VERIFICATION_ONLY:
- Uses ONLY locked real adjudicated facts with observed timestamps from DISCOVERY (P01..P24)
  and Arm 1 Round 2 (R01..R60).
- Zero Arm 2 data, zero recomputation of Arm 1 coverage, zero consumption of the 1,557 pool,
  zero access to data/locked_test/, zero modification of M1 production BLOCKED status.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from kg_pipeline.acceptance_temporal import snapshot_triples  # noqa: E402
from temporal.schema import EntityMappingVersion, FactVersion  # noqa: E402
from temporal.snapshot import (  # noqa: E402
    build_snapshot_edges_and_support,
    create_snapshot_manifest,
    query_q1_provenance,
    query_q2_active_incumbency_at_cutoff,
    query_q3_start_date,
)

UTC = timezone.utc
PURPOSE = "TECHNICAL_TEMPORAL_REPLAY_VERIFICATION_ONLY"

ARM1_R2_DIR = REPO_ROOT / "outputs/v4_confirmation_arm1_r2/arm1_r2_seed20261129_8d5778a0"
DISCOVERY_DIR = REPO_ROOT / "outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0"
ONTOLOGY_V2_PATH = REPO_ROOT / "config/ontology.yaml"
OUTPUT_DIR = REPO_ROOT / "outputs/v4_stage7_dev_replay/20261125_v2_0_d1"

CUTOFFS: list[tuple[str, str, datetime]] = [
    ("Dev-T1", "CW1", datetime(2025, 8, 31, 23, 59, 59, tzinfo=UTC)),
    ("Dev-T2", "CW2", datetime(2026, 2, 28, 23, 59, 59, tzinfo=UTC)),
    ("Dev-T3", "CW3", datetime(2026, 8, 31, 23, 59, 59, tzinfo=UTC)),
]

PARITY_REASON_MAP: dict[str, str] = {
    "FUTURE_EVIDENCE_OBSERVED_AT": "FUTURE_EVIDENCE",
    "FUTURE_KG_ACCEPTANCE": "NOT_ACCEPTED_AS_OF",
    "FUTURE_WORLD_VALIDITY": "NOT_WORLD_VALID_AS_OF",
    "EXPIRED_WORLD_VALIDITY": "NOT_WORLD_VALID_AS_OF",
    "RETRACTION_TOMBSTONE": "TOMBSTONE",
    "MISSING_ENTITY_MAPPING": "FUTURE_MAPPING",
}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _write_lf_text(path: Path, text: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    raw = normalized.encode("utf-8")
    path.write_bytes(raw)
    assert b"\r" not in raw, f"Non-LF byte found in {path}"
    return _sha256_bytes(raw)


def _slug(text: str) -> str:
    cleaned = re.sub(r"\s+", "_", text.strip().lower())
    cleaned = re.sub(r"[^0-9a-zA-Z_\u00C0-\u024F\u1E00-\u1EFF]+", "_", cleaned)
    return cleaned.strip("_") or "unknown"


def _strip_entity_type(arg: str) -> str:
    s = arg.strip()
    m = re.match(r"^(.*?)\s*\[[^\]]+\]\s*$", s)
    return m.group(1).strip() if m else s


def _split_top_level_calls(expr: str) -> list[str]:
    calls: list[str] = []
    depth = 0
    in_quote = False
    start = 0
    for idx, ch in enumerate(expr):
        if ch == "'" and (idx == 0 or expr[idx - 1] != "\\"):
            in_quote = not in_quote
        elif not in_quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    calls.append(expr[start : idx + 1].strip())
                    start = idx + 1
                    while start < len(expr) and expr[start] in ", \t\n":
                        start += 1
    return calls


def _split_args(inner: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    in_quote = False
    start = 0
    for idx, ch in enumerate(inner):
        if ch == "'" and (idx == 0 or inner[idx - 1] != "\\"):
            in_quote = not in_quote
        elif not in_quote:
            if ch in "([":
                depth += 1
            elif ch in ")]":
                depth -= 1
            elif ch == "," and depth == 0:
                parts.append(inner[start:idx].strip())
                start = idx + 1
    tail = inner[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_v3_call(call_str: str) -> dict[str, Any]:
    m = re.match(r"^([a-zA-Z0-9_]+)\((.*)\)$", call_str.strip())
    if not m:
        raise ValueError(f"Unparseable v3 relation expression: {call_str!r}")
    rel_id = m.group(1)
    args = _split_args(m.group(2))
    if len(args) < 2:
        raise ValueError(f"Expected >= 2 args in {call_str!r}")
    subj = _strip_entity_type(args[0])
    obj = _strip_entity_type(args[1])
    kv: dict[str, str] = {}
    positional_tail: list[str] = []
    for raw in args[2:]:
        if "=" in raw:
            k, v = raw.split("=", 1)
            kv[k.strip()] = v.strip().strip("'\"")
        else:
            positional_tail.append(raw.strip())
    return {
        "relation_id": rel_id,
        "subject_id": subj,
        "object_id": obj,
        "kv": kv,
        "positional_tail": positional_tail,
    }


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _build_arm1_r2_records() -> list[dict[str, Any]]:
    sm = {
        s["reading_id"]: s
        for s in _load_json(ARM1_R2_DIR / "sample_manifest.json")["samples"]
    }
    adj_claims: dict[str, dict[str, Any]] = {}
    for art in _load_jsonl(ARM1_R2_DIR / "labels/adjudicated.jsonl"):
        rid = art["reading_id"]
        for c in art["claims"]:
            adj_claims[f"{rid}:{c['source_ticket_id']}"] = c

    rows: list[dict[str, Any]] = []
    for map_row in _load_jsonl(ARM1_R2_DIR / "reports/paired_mapping_ont11_vs_v2cand3_v1.jsonl"):
        if map_row.get("ontology_v3_mapping") != "EXACT":
            continue
        cid = map_row["claim_id"]
        rid = map_row["reading_id"]
        sample = sm[rid]
        adj = adj_claims[cid]
        spans = adj.get("evidence_spans") or []
        span_start = int(spans[0]["start"]) if spans else 0
        span_end = int(spans[0]["end"]) if spans else 1
        if span_end <= span_start:
            span_end = span_start + 1
        span_text = " ".join(sp["text"] for sp in spans) or cid
        obs_at = datetime.fromisoformat(sample["evidence_observed_at"])

        calls = _split_top_level_calls(map_row["ontology_v3_candidate_relation"])
        if not calls:
            raise ValueError(f"Empty v3 relation calls for {cid}")
        for idx, call_str in enumerate(calls, start=1):
            parsed = _parse_v3_call(call_str)
            rel = parsed["relation_id"]
            kv = parsed["kv"]
            raw_stage = kv.get("event_stage") or (
                parsed["positional_tail"][0] if parsed["positional_tail"] else map_row["event_stage"]
            )
            org_role = kv.get("org_role")
            role_qual = kv.get("role_qualifier")
            edition_key = None
            tenure_id = None
            if rel == "released_by":
                org_role = org_role or ("ANNOUNCER" if raw_stage == "ANNOUNCED" else "PUBLISHER")
                edition_key = f"{_slug(parsed['subject_id'])}__ed_{_slug(raw_stage)}"
            elif rel == "is_CEO_of":
                role_qual = role_qual or "REGULAR"
                tenure_id = f"{_slug(parsed['object_id'])}__{_slug(parsed['subject_id'])}__undated"
            elif rel == "developed_by":
                raw_stage = raw_stage or map_row["event_stage"]

            rows.append(
                {
                    "arm": "ARM1_R2",
                    "reading_id": rid,
                    "window_id": sample["window_id"],
                    "claim_id": f"{cid}#{idx}" if len(calls) > 1 else cid,
                    "source_claim_id": cid,
                    "source_id": sample["source_version_id"],
                    "source_url": f"corpus://{sample['source_id']}/{sample['source_version_id']}",
                    "evidence_observed_at": obs_at,
                    "span_start": span_start,
                    "span_end": span_end,
                    "evidence_text_hash": _sha256_text(span_text),
                    "subject_id": parsed["subject_id"],
                    "relation_id": rel,
                    "object_id": parsed["object_id"],
                    "event_stage": raw_stage,
                    "org_role": org_role,
                    "role_qualifier": role_qual,
                    "tenure_cycle_id": tenure_id,
                    "release_edition_key": edition_key,
                    "valid_from": None,  # No full ISO start date stated; never extrapolate.
                    "valid_from_inferred": False,
                    "raw_valid_from_text": map_row.get("valid_from_text"),
                    "raw_announced_at_text": map_row.get("announced_at_text"),
                }
            )
    return rows


def _build_discovery_v2_records() -> list[dict[str, Any]]:
    sm = {
        s["reading_id"]: s
        for s in _load_json(DISCOVERY_DIR / "sample_manifest.json")["samples"]
    }
    map_by_cid = {
        r["claim_id"]: r
        for r in _load_jsonl(DISCOVERY_DIR / "reports/ontology_1_1_mapping_v1.jsonl")
    }
    rows: list[dict[str, Any]] = []
    for art in _load_jsonl(DISCOVERY_DIR / "labels/adjudicated.jsonl"):
        rid = art["reading_id"]
        sample = sm[rid]
        obs_at = datetime.fromisoformat(sample["evidence_observed_at"])
        for c in art["adjudicated_claims"]:
            if not c.get("in_primary_denominator"):
                continue
            cid = c["claim_id"]
            if c["question_group"] == "CQ-02":
                continue  # Confirmed OUTSIDE Ontology 2.0 (DIAG-CQ02 = 0/10 PASS).
            spans = c.get("evidence_spans") or []
            span_start = int(spans[0]["start"]) if spans else 0
            span_end = int(spans[0]["end"]) if spans else 1
            if span_end <= span_start:
                span_end = span_start + 1
            span_text = " ".join(sp["text"] for sp in spans) or cid
            by_role = {p["role"]: p["mention_text"] for p in c["participants"]}

            rel: str
            subj: str
            obj: str
            stage: str
            org_role: str | None = None
            role_qual: str | None = None
            tenure_id: str | None = None
            edition_key: str | None = None

            if c["question_group"] == "CQ-06":
                m11 = map_by_cid[cid]
                if m11.get("ontology_mapping") != "EXACT":
                    continue
                parsed = _parse_v3_call(m11["candidate_ontology_1_1_relation"])
                rel = parsed["relation_id"]
                subj = parsed["subject_id"]
                obj = parsed["object_id"]
                stage = c["event_stage"]
            elif c["question_group"] == "CQ-01":
                rel = "is_CEO_of"
                subj = by_role["person"]
                obj = by_role["organization"]
                stage = "EFFECTIVE" if c["event_stage"] in ("ONGOING", "EFFECTIVE") else c["event_stage"]
                role_qual = "REGULAR"
                tenure_id = f"{_slug(obj)}__{_slug(subj)}__undated"
            elif c["question_group"] == "CQ-03":
                prod = by_role["product"]
                if "developer" in by_role:
                    rel = "developed_by"
                    subj = prod
                    obj = by_role["developer"]
                    stage = c["event_stage"]
                elif "publisher" in by_role:
                    rel = "released_by"
                    subj = prod
                    obj = by_role["publisher"]
                    stage = c["event_stage"]
                    org_role = "ANNOUNCER" if stage == "ANNOUNCED" else "PUBLISHER"
                    edition_key = f"{_slug(subj)}__ed_{_slug(stage)}"
                else:
                    continue
            else:
                continue

            rows.append(
                {
                    "arm": "DISCOVERY",
                    "reading_id": rid,
                    "window_id": sample["window_id"],
                    "claim_id": cid,
                    "source_claim_id": cid,
                    "source_id": sample["source_version_id"],
                    "source_url": f"corpus://{sample['source_id']}/{sample['source_version_id']}",
                    "evidence_observed_at": obs_at,
                    "span_start": span_start,
                    "span_end": span_end,
                    "evidence_text_hash": _sha256_text(span_text),
                    "subject_id": subj,
                    "relation_id": rel,
                    "object_id": obj,
                    "event_stage": stage,
                    "org_role": org_role,
                    "role_qualifier": role_qual,
                    "tenure_cycle_id": tenure_id,
                    "release_edition_key": edition_key,
                    "valid_from": None,
                    "valid_from_inferred": False,
                    "raw_valid_from_text": c.get("valid_from_text"),
                    "raw_announced_at_text": c.get("announced_at_text"),
                }
            )
    return rows


def _logical_key_for_record(rec: dict[str, Any]) -> tuple[str, str, str, str | None, str | None]:
    rel = rec["relation_id"]
    return (
        rec["subject_id"],
        rel,
        rec["object_id"],
        rec["tenure_cycle_id"] if rel == "is_CEO_of" else None,
        rec["release_edition_key"] if rel == "released_by" else None,
    )


def _logical_fact_id(rec: dict[str, Any]) -> str:
    rel = rec["relation_id"]
    parts = [rec["subject_id"], rel, rec["object_id"]]
    if rel == "is_CEO_of":
        parts.append(str(rec["tenure_cycle_id"]))
    elif rel == "released_by":
        parts.append(str(rec["release_edition_key"]))
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]
    return f"lf_v2_{digest}"


def _build_canonical_inputs() -> tuple[
    list[dict[str, Any]],
    list[FactVersion],
    list[dict[str, Any]],
    list[EntityMappingVersion],
    list[dict[str, Any]],
    str,
]:
    raw_records = _build_discovery_v2_records() + _build_arm1_r2_records()
    raw_records.sort(key=lambda r: (r["evidence_observed_at"], r["claim_id"]))

    # Track earliest observed timestamp per canonical entity for as-of EntityMappingVersion.
    earliest_by_entity: dict[str, tuple[datetime, str]] = {}
    for rec in raw_records:
        for ent in (rec["subject_id"], rec["object_id"]):
            prev = earliest_by_entity.get(ent)
            if prev is None or rec["evidence_observed_at"] < prev[0]:
                earliest_by_entity[ent] = (rec["evidence_observed_at"], rec["claim_id"])

    mappings: list[EntityMappingVersion] = []
    acc_mappings: list[dict[str, Any]] = []
    mapping_id_by_ent: dict[str, str] = {}
    for ent in sorted(earliest_by_entity):
        avail_dt, ref_cid = earliest_by_entity[ent]
        mid = f"map_v2_{hashlib.sha256(ent.encode('utf-8')).hexdigest()[:12]}"
        mapping_id_by_ent[ent] = mid
        mappings.append(
            EntityMappingVersion(
                entity_mapping_id=mid,
                mention=ent,
                canonical_entity_id=ent,
                mapping_available_at=avail_dt,
                entity_map_version="v2.0-d1",
                mapping_basis=f"first_observed:{ref_cid}",
            )
        )
        acc_mappings.append(
            {
                "entity_mapping_id": mid,
                "canonical_entity_id": ent,
                "mapping_available_at": avail_dt.isoformat(),
                "availability_basis_ref": f"first_observed:{ref_cid}",
            }
        )

    # Monotonic revision chain when the exact same LogicalFactID recurs at a later observation.
    prev_fv_by_lkey: dict[tuple[str, str, str, str | None, str | None], str] = {}
    fact_versions: list[FactVersion] = []
    acc_facts: list[dict[str, Any]] = []

    for idx, rec in enumerate(raw_records, start=1):
        lkey = _logical_key_for_record(rec)
        lid = _logical_fact_id(rec)
        supersedes = prev_fv_by_lkey.get(lkey)
        rev_type = "revision" if supersedes is not None else "creation"
        fid = f"fv_d1_{idx:03d}_{_slug(rec['claim_id'])[:24]}"
        prev_fv_by_lkey[lkey] = fid

        obs_dt = rec["evidence_observed_at"]
        fv = FactVersion(
            fact_version_id=fid,
            logical_fact_id=lid,
            subject_id=rec["subject_id"],
            relation_id=rec["relation_id"],
            object_id=rec["object_id"],
            valid_from=None,
            valid_to=None,
            evidence_observed_at=obs_dt,
            ingested_at_real=obs_dt,
            supersedes_version_id=supersedes,
            revision_type=rev_type,
            source_id=rec["source_id"],
            source_url=rec["source_url"],
            evidence_span_start=rec["span_start"],
            evidence_span_end=rec["span_end"],
            evidence_text_hash=rec["evidence_text_hash"],
            extractor_version="v4_adjudicated_replay_v1",
            entity_map_version="v2.0-d1",
            confidence=1.0,
            adjudication_status="adjudicated",
            supporting_claim_ids=(rec["claim_id"],),
            event_stage=rec["event_stage"],
            org_role=rec["org_role"],
            role_qualifier=rec["role_qualifier"],
            tenure_cycle_id=rec["tenure_cycle_id"],
            release_edition_key=rec["release_edition_key"],
            announced_at=None,
            valid_from_inferred=False,
            ontology_version="2.0",
        )
        fact_versions.append(fv)
        acc_facts.append(
            {
                "FactVersionID": fid,
                "LogicalFactID": lid,
                "subject_id": rec["subject_id"],
                "relation_id": rec["relation_id"],
                "object_id": rec["object_id"],
                "subject_mapping_id": mapping_id_by_ent[rec["subject_id"]],
                "object_mapping_id": mapping_id_by_ent[rec["object_id"]],
                "valid_from": None,
                "valid_to": None,
                "evidence_observed_at": obs_dt.isoformat(),
                "accepted_into_kg_at": obs_dt.isoformat(),
                "supersedes_version_id": supersedes,
                "revision_type": rev_type,
                "event_stage": rec["event_stage"],
                "org_role": rec["org_role"],
                "role_qualifier": rec["role_qualifier"],
                "tenure_cycle_id": rec["tenure_cycle_id"],
                "release_edition_key": rec["release_edition_key"],
                "announced_at": None,
                "valid_from_inferred": False,
                "ontology_version": "2.0",
            }
        )

    mapping_hash_payload = json.dumps(acc_mappings, sort_keys=True, ensure_ascii=False)
    return raw_records, fact_versions, acc_facts, mappings, acc_mappings, _sha256_text(mapping_hash_payload)


def main() -> int:
    ont_sha256 = _sha256_file(ONTOLOGY_V2_PATH)
    git_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True
    ).strip()

    raw_records, fact_versions, acc_facts, mappings, acc_mappings, entity_mapping_hash = (
        _build_canonical_inputs()
    )
    fv_by_id = {f.fact_version_id: f for f in fact_versions}
    rec_by_fv_id = {fact_versions[i].fact_version_id: raw_records[i] for i in range(len(raw_records))}
    map_by_ent = {m.canonical_entity_id: m for m in mappings}

    resolved_config_hash = ont_sha256
    code_fingerprint = _sha256_file(Path(__file__))
    boundary_hash = _sha256_text(
        json.dumps([{"label": lbl, "cutoff": dt.isoformat()} for lbl, _, dt in CUTOFFS], sort_keys=True)
    )
    clocks = {f.fact_version_id: f.evidence_observed_at for f in fact_versions}
    acc_policy = {
        "ontology_version": "2.0",
        "revision_types": ["creation", "revision", "retraction"],
        "tombstone_types": ["retraction"],
    }

    snapshot_summaries: list[dict[str, Any]] = []
    report_lines: list[str] = [
        "# Stage 7 Dev Temporal Replay Report (Option D1 — Ontology 2.0)",
        "",
        f"- **Purpose:** `{PURPOSE}`",
        f"- **Ontology v2.0 SHA-256:** `{ont_sha256}`",
        f"- **Git HEAD:** `{git_commit}`",
        "- **M1 Production Schema Status:** `BLOCKED` (9/17 historical tables uncertified; unchanged)",
        f"- **Total Canonical FactVersions Loaded:** `{len(fact_versions)}` "
        f"(DISCOVERY=`{sum(1 for r in raw_records if r['arm'] == 'DISCOVERY')}`, "
        f"ARM1_R2=`{sum(1 for r in raw_records if r['arm'] == 'ARM1_R2')}`)",
        "",
    ]

    for label, window_tag, cutoff in CUTOFFS:
        # Run 1 (canonical order) vs Run 2 (reversed order) for determinism check.
        edges1, supp1, excl1 = build_snapshot_edges_and_support(
            fact_versions,
            cutoff=cutoff,
            snapshot_id=label,
            entity_mappings=mappings,
            accepted_at_by_fact_id=clocks,
            require_accepted_clock=True,
            ontology_version="2.0",
        )
        m1 = create_snapshot_manifest(
            label,
            cutoff,
            edges1,
            supp1,
            excl1,
            fact_versions=fact_versions,
            entity_mapping_hash=entity_mapping_hash,
            resolved_config_hash=resolved_config_hash,
            code_fingerprint=code_fingerprint,
            boundary_hash=boundary_hash,
            accepted_at_by_fact_id=clocks,
        )

        edges2, supp2, excl2 = build_snapshot_edges_and_support(
            list(reversed(fact_versions)),
            cutoff=cutoff,
            snapshot_id=label,
            entity_mappings=list(reversed(mappings)),
            accepted_at_by_fact_id=clocks,
            require_accepted_clock=True,
            ontology_version="2.0",
        )
        m2 = create_snapshot_manifest(
            label,
            cutoff,
            edges2,
            supp2,
            excl2,
            fact_versions=list(reversed(fact_versions)),
            entity_mapping_hash=entity_mapping_hash,
            resolved_config_hash=resolved_config_hash,
            code_fingerprint=code_fingerprint,
            boundary_hash=boundary_hash,
            accepted_at_by_fact_id=clocks,
        )

        det_ok = (
            m1.graph_semantic_hash == m2.graph_semantic_hash
            and m1.support_semantic_hash == m2.support_semantic_hash
            and m1.exclusion_semantic_hash == m2.exclusion_semantic_hash
            and m1.snapshot_manifest_hash == m2.snapshot_manifest_hash
        )
        assert det_ok, f"Determinism failure at {label}"

        # Independent G1 oracle: acceptance_temporal.snapshot_triples
        acc_triples, acc_exclusions = snapshot_triples(
            acc_facts,
            acc_mappings,
            cutoff.isoformat(),
            policy=acc_policy,
        )
        snap_triple_set = {(e.subject_id, e.relation_id, e.object_id) for e in edges1}
        acc_triple_set = set(acc_triples)
        superseded_excls = {
            ex.fact_version_id for ex in excl1 if ex.reason_code == "SUPERSEDED_BY_REVISION"
        }
        expected_superseded = {
            fv.supersedes_version_id
            for fv in fact_versions
            if fv.supersedes_version_id is not None and fv.evidence_observed_at <= cutoff
        }
        snap_excl_set = {
            (ex.fact_version_id, PARITY_REASON_MAP.get(ex.reason_code, ex.reason_code))
            for ex in excl1
            if ex.reason_code != "SUPERSEDED_BY_REVISION"
        }
        acc_excl_set = {(ex["FactVersionID"], ex["reason_code"]) for ex in acc_exclusions}
        parity_triples_ok = snap_triple_set == acc_triple_set
        parity_excl_ok = snap_excl_set == acc_excl_set and superseded_excls == expected_superseded
        assert parity_triples_ok, f"Triple parity mismatch at {label}"
        assert parity_excl_ok, f"Exclusion parity mismatch at {label}"

        # INV-01 / INV-02 strict checks on every projected support record.
        inv01_violations = [
            sr.fact_version_id
            for sr in supp1
            if fv_by_id[sr.fact_version_id].evidence_observed_at > cutoff
        ]
        inv02_violations = [
            sr.fact_version_id
            for sr in supp1
            if map_by_ent[fv_by_id[sr.fact_version_id].subject_id].mapping_available_at > cutoff
            or map_by_ent[fv_by_id[sr.fact_version_id].object_id].mapping_available_at > cutoff
        ]
        assert not inv01_violations, f"INV-01 violation at {label}: {inv01_violations}"
        assert not inv02_violations, f"INV-02 violation at {label}: {inv02_violations}"

        # Live v2.0 Q1 / Q2 / Q3 checks on observed undated is_CEO_of claims at cutoff.
        observed_ceo_facts = [
            fv for fv in fact_versions if fv.relation_id == "is_CEO_of" and fv.evidence_observed_at <= cutoff
        ]
        ceo_orgs = sorted({fv.object_id for fv in observed_ceo_facts})
        q_results: list[dict[str, Any]] = []
        for org in ceo_orgs:
            q1_rows = query_q1_provenance(
                fact_versions, cutoff, relation_id="is_CEO_of", object_id=org
            )
            q2_res = query_q2_active_incumbency_at_cutoff(
                fact_versions, cutoff, org, entity_mappings=mappings, ontology_version="2.0"
            )
            # Latest observed CEO fact for this org at cutoff:
            latest_fv = sorted(
                [fv for fv in observed_ceo_facts if fv.object_id == org],
                key=lambda x: (x.evidence_observed_at, x.fact_version_id),
            )[-1]
            q3_res = query_q3_start_date(fact_versions, cutoff, latest_fv.logical_fact_id)

            assert q1_rows, f"Q1 provenance empty for {org} at {label}"
            assert all(
                datetime.fromisoformat(row["evidence_observed_at"]) <= cutoff for row in q1_rows
            )
            assert q2_res["status"] == "UNKNOWN" and q2_res["holders"] == []
            assert all(
                ex.reason_code == "INSUFFICIENT_EVIDENCE_FOR_INCUMBENCY_AT_CUTOFF"
                for ex in q2_res["exclusions"]
            ) and len(q2_res["exclusions"]) >= 1
            assert q3_res["status"] == "UNKNOWN"
            q3_excl = q3_res["exclusion"]
            assert q3_excl is not None
            assert q3_excl.reason_code == "MISSING_VALID_FROM_FOR_START_DATE_QUERY"

            q_results.append(
                {
                    "organization_id": org,
                    "q1_recorded_persons": sorted({row["subject_id"] for row in q1_rows}),
                    "q1_latest_observed_at": q1_rows[-1]["evidence_observed_at"],
                    "q2_status": q2_res["status"],
                    "q2_exclusion_codes": [ex.reason_code for ex in q2_res["exclusions"]],
                    "q3_status": q3_res["status"],
                    "q3_reason_code": q3_excl.reason_code,
                }
            )

        # Verify ANNOUNCED/ANNOUNCER released_by vs COMPLETED/PUBLISHER released_by & developed_by.
        announced_excluded = sorted(
            rec_by_fv_id[ex.fact_version_id]["claim_id"]
            for ex in excl1
            if ex.reason_code == "STAGE_NOT_EFFECTIVE_AT_CUTOFF"
            and fv_by_id[ex.fact_version_id].relation_id == "released_by"
        )
        assert announced_excluded, f"Expected ANNOUNCED released_by exclusions at {label}"

        rel_edge_counts = dict(sorted(Counter(e.relation_id for e in edges1).items()))
        excl_reason_counts = dict(sorted(Counter(ex.reason_code for ex in excl1).items()))
        # Confirm 0 is_CEO_of edges projected when all undated.
        assert rel_edge_counts.get("is_CEO_of", 0) == 0

        snapshot_payload = {
            "purpose": PURPOSE,
            "m1_production_status": "BLOCKED",
            "snapshot_id": label,
            "window_through": window_tag,
            "cutoff_utc": cutoff.isoformat(),
            "ontology_version": "2.0",
            "ontology_yaml_sha256": ont_sha256,
            "checks": {
                "inv01_future_evidence_violations": len(inv01_violations),
                "inv02_future_mapping_violations": len(inv02_violations),
                "parity_snapshot_vs_acceptance_triples": parity_triples_ok,
                "parity_snapshot_vs_acceptance_exclusions": parity_excl_ok,
                "determinism_2runs_identical_hashes": det_ok,
                "ceo_undated_projected_edges": rel_edge_counts.get("is_CEO_of", 0),
                "announced_released_by_excluded_count": len(announced_excluded),
            },
            "hashes": {
                "graph_semantic_hash": m1.graph_semantic_hash,
                "support_semantic_hash": m1.support_semantic_hash,
                "exclusion_semantic_hash": m1.exclusion_semantic_hash,
                "snapshot_manifest_hash": m1.snapshot_manifest_hash,
                "entity_mapping_hash": m1.entity_mapping_hash,
            },
            "counts": {
                "projected_edges_total": len(edges1),
                "projected_edges_by_relation": rel_edge_counts,
                "support_records_total": len(supp1),
                "exclusions_total": len(excl1),
                "exclusions_by_reason": excl_reason_counts,
            },
            "announced_released_by_excluded_claims": announced_excluded,
            "q1_q2_q3_ceo_checks": q_results,
            "projected_triples": sorted(
                (
                    {"subject_id": e.subject_id, "relation_id": e.relation_id, "object_id": e.object_id}
                    for e in edges1
                ),
                key=lambda d: (d["subject_id"], d["relation_id"], d["object_id"]),
            ),
        }
        snap_file = OUTPUT_DIR / f"snapshots/{label}_manifest.json"
        snap_sha = _write_lf_text(
            snap_file, json.dumps(snapshot_payload, indent=2, ensure_ascii=False)
        )
        snapshot_summaries.append(
            {
                "snapshot_id": label,
                "cutoff_utc": cutoff.isoformat(),
                "manifest_relpath": snap_file.relative_to(REPO_ROOT).as_posix(),
                "manifest_file_sha256": snap_sha,
                **snapshot_payload["hashes"],
                **snapshot_payload["counts"],
                "checks": snapshot_payload["checks"],
            }
        )

        report_lines.extend(
            [
                f"## {label} (`cutoff = {cutoff.isoformat()}`, qua `{window_tag}`)",
                "- **INV-01 / INV-02:** `0` vi phạm | **Parity (`snapshot.py` ↔ `acceptance_temporal.py`):** `100% PASS` | **Determinism (2 runs):** `100% IDENTICAL SHA-256`",
                f"- **`graph_semantic_hash`:** `{m1.graph_semantic_hash}`",
                f"- **`exclusion_semantic_hash`:** `{m1.exclusion_semantic_hash}`",
                f"- **`snapshot_manifest_hash`:** `{m1.snapshot_manifest_hash}`",
                f"- **Projected edges (`{len(edges1)}`):** `{rel_edge_counts}`",
                f"- **Exclusions (`{len(excl1)}`):** `{excl_reason_counts}`",
                f"- **ANNOUNCED `released_by` bị chặn (`STAGE_NOT_EFFECTIVE_AT_CUTOFF`):** `{announced_excluded}`",
                f"- **Q1 / Q2 / Q3 (`{len(q_results)}` tổ chức `is_CEO_of` thiếu `valid_from`):** toàn bộ `Q1=provenance`, `Q2=UNKNOWN (INSUFFICIENT_EVIDENCE_FOR_INCUMBENCY_AT_CUTOFF)`, `Q3=UNKNOWN (MISSING_VALID_FROM_FOR_START_DATE_QUERY)`.",
                "",
            ]
        )

    report_path = OUTPUT_DIR / "stage7_dev_replay_report.md"
    report_sha = _write_lf_text(report_path, "\n".join(report_lines))

    replay_manifest = {
        "purpose": PURPOSE,
        "m1_production_status": "BLOCKED",
        "git_commit": git_commit,
        "ontology_version": "2.0",
        "ontology_yaml_sha256": ont_sha256,
        "inputs": {
            "arm1_r2_paired_mapping_sha256": _sha256_file(
                ARM1_R2_DIR / "reports/paired_mapping_ont11_vs_v2cand3_v1.jsonl"
            ),
            "arm1_r2_adjudicated_sha256": _sha256_file(ARM1_R2_DIR / "labels/adjudicated.jsonl"),
            "arm1_r2_sample_manifest_sha256": _sha256_file(ARM1_R2_DIR / "sample_manifest.json"),
            "discovery_adjudicated_sha256": _sha256_file(DISCOVERY_DIR / "labels/adjudicated.jsonl"),
            "discovery_sample_manifest_sha256": _sha256_file(DISCOVERY_DIR / "sample_manifest.json"),
            "discovery_v11_mapping_sha256": _sha256_file(
                DISCOVERY_DIR / "reports/ontology_1_1_mapping_v1.jsonl"
            ),
        },
        "total_fact_versions": len(fact_versions),
        "total_entity_mappings": len(mappings),
        "isolation": {
            "arm2_included": False,
            "locked_test_accessed": False,
            "unused_pool_1557_consumed": False,
            "arm1_coverage_recomputed": False,
        },
        "snapshots": snapshot_summaries,
        "report_relpath": report_path.relative_to(REPO_ROOT).as_posix(),
        "report_sha256": report_sha,
    }
    replay_manifest_path = OUTPUT_DIR / "replay_manifest.json"
    replay_manifest_sha = _write_lf_text(
        replay_manifest_path, json.dumps(replay_manifest, indent=2, ensure_ascii=False)
    )

    print(f"STAGE7_DEV_REPLAY_PASS ({PURPOSE})")
    print(f"replay_manifest.json sha256={replay_manifest_sha}")
    print(f"stage7_dev_replay_report.md sha256={report_sha}")
    for snap in snapshot_summaries:
        print(
            f"{snap['snapshot_id']}: edges={snap['projected_edges_total']} "
            f"exclusions={snap['exclusions_total']} "
            f"graph_hash={snap['graph_semantic_hash'][:16]}... "
            f"excl_hash={snap['exclusion_semantic_hash'][:16]}... "
            f"manifest_hash={snap['snapshot_manifest_hash'][:16]}..."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
