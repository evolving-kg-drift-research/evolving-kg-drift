"""Offline, evidence-reviewed corpus filtering; never substitutes observation time."""

from __future__ import annotations

from collections import Counter
import base64
from pathlib import Path

import pyarrow.parquet as pq
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import json
from typing import Any
from urllib.parse import urldefrag

from bs4 import BeautifulSoup

from temporal.evidence_time import parse_aware
from .contracts import CONTRACT_VERSION, ContractError
from .hashing import sha256_json
from .inventory import _extract_wayback_replay, _normalize_wayback_original_url

RULE_VERSION = "publication_content_review_v3"
AUDIT_VERSION = "stage46_membership_audit_v1"
_VN = timezone(timedelta(hours=7))


def default_policy() -> dict[str, Any]:
    return {
        "filter_version": "3.0.0",
        "rule_version": RULE_VERSION,
        "time_window": {"start": "2025-03-01", "end": "2026-08-31"},
        "publication_timezone": "+07:00",
        "keyword_role": "DIAGNOSTIC_ONLY",
        "unknown_action": "PENDING_REVIEW",
        "audit_per_stratum": 20,
        "audit_version": AUDIT_VERSION,
    }


def _url(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    replay = _extract_wayback_replay(value)
    original = replay[1] if replay is not None else value
    return (_normalize_wayback_original_url(original) or urldefrag(original)[0]).rstrip("/")


def _articles(value: Any) -> list[dict[str, Any]]:
    result = []
    if isinstance(value, dict):
        kind = value.get("@type", [])
        kinds = [kind] if isinstance(kind, str) else kind
        if isinstance(kinds, list) and any(str(k).endswith("Article") for k in kinds):
            result.append(value)
        for item in value.values():
            result.extend(_articles(item))
    elif isinstance(value, list):
        for item in value:
            result.extend(_articles(item))
    return result


def _unique_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON-LD key")
        result[key] = value
    return result


def _document_raw(doc: dict[str, Any]) -> bytes:
    return gzip.decompress(doc["raw_bytes"]) if doc.get("transport_encoding") == "gzip" else doc["raw_bytes"]


def _parse_epoch_utc(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or not text.isdigit():
        return None
    try:
        return datetime.fromtimestamp(int(text), tz=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def publication_evidence(raw: bytes, urls: list[str]) -> dict[str, Any]:
    """Only owned publication declarations; never dates of related articles."""
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    soup = BeautifulSoup(raw, "html.parser")
    expected = {_url(u) for u in urls if _url(u)}
    canonicals = {_url(x.get("href")) for x in soup.select('link[rel="canonical"]')}
    canonical_matches = bool(canonicals) and canonicals <= expected
    unknown: dict[str, Any] = {
        "rule_version": RULE_VERSION,
        "declarations": [],
        "datetime_utc": None,
        "day": None,
        "jsonld_invalid": False,
    }
    if canonicals and not canonical_matches:
        return {**unknown, "status": "PUBLICATION_IDENTITY_CONFLICT"}
    articles = []
    jsonld_invalid = False
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            articles.extend(_articles(json.loads(script.get_text(), object_pairs_hook=_unique_json_pairs)))
        except json.JSONDecodeError as exc:
            if "Invalid control character" not in exc.msg:
                return {**unknown, "jsonld_invalid": True, "status": "PUBLICATION_INVALID_JSONLD"}
            jsonld_invalid = True
        except (ValueError, TypeError):
            return {**unknown, "jsonld_invalid": True, "status": "PUBLICATION_INVALID_JSONLD"}
    declarations = []
    owned = False
    for article in articles:
        main = article.get("mainEntityOfPage")
        identity = (
            {article.get("url")} if isinstance(article.get("url"), str) else set()
        )
        if isinstance(article.get("@id"), str):
            identity.add(article["@id"])
        if isinstance(main, str):
            identity.add(main)
        elif isinstance(main, dict) and isinstance(main.get("@id"), str):
            identity.add(main["@id"])
        identity = {_url(x) for x in identity}
        belongs = bool(identity & expected) and identity <= expected
        if not identity and len(articles) == 1 and canonical_matches:
            belongs = True
        if belongs:
            owned = True
            if "datePublished" in article:
                declarations.append(
                    {
                        "field": "Article.datePublished",
                        "value": article["datePublished"],
                    }
                )
    if canonical_matches or owned:
        pubdate_decls = []
        its_pub_decls = []
        for meta in soup.find_all("meta"):
            prop = meta.get("property")
            name = meta.get("name")
            itemprop = meta.get("itemprop")
            if prop == "article:published_time" or name == "article:published_time":
                declarations.append(
                    {"field": "article:published_time", "value": meta.get("content")}
                )
            elif itemprop == "datePublished" or name == "pubdate":
                pubdate_decls.append(
                    {"field": "meta.pubdate", "value": meta.get("content")}
                )
            elif name == "its_publication":
                its_pub_decls.append(
                    {"field": "meta.its_publication", "value": meta.get("content")}
                )
        if pubdate_decls and its_pub_decls:
            declarations.extend(pubdate_decls)
            declarations.extend(its_pub_decls)
    proof: dict[str, Any] = {
        "rule_version": RULE_VERSION,
        "declarations": declarations,
        "datetime_utc": None,
        "day": None,
        "jsonld_invalid": jsonld_invalid,
    }
    if not declarations:
        status = "PUBLICATION_INVALID_JSONLD" if jsonld_invalid else "PUBLICATION_MISSING_OR_UNOWNED"
        return {**proof, "status": status}
    parsed = [
        _parse_epoch_utc(d["value"]) if d["field"] == "meta.its_publication" else parse_aware(d["value"])
        for d in declarations
    ]
    if any(x is None for x in parsed):
        return {**proof, "status": "PUBLICATION_INVALID"}
    utc_instants = {x.astimezone(timezone.utc) for x in parsed if x is not None}
    if len(utc_instants) != 1:
        return {**proof, "status": "PUBLICATION_CONFLICT"}
    stamp = next(iter(utc_instants))
    return {
        **proof,
        "status": "PASS",
        "datetime_utc": stamp.isoformat(),
        "day": stamp.astimezone(_VN).date().isoformat(),
    }


def _validate_review(
    review: dict[str, Any], doc: dict[str, Any], relations: set[str]
) -> None:
    if review.get("body_text_sha256") != doc["body_text_sha256"]:
        raise ContractError("Content review body hash mismatch")
    if (
        not isinstance(review.get("reviewer_id"), str)
        or not review["reviewer_id"].strip()
    ):
        raise ContractError("Content review needs reviewer identity")
    if review.get("full_body_reviewed") is not True:
        raise ContractError("Content review must attest full body")
    for key in ("domain_relevant", "ontology_relation_possible"):
        if type(review.get(key)) is not bool:
            raise ContractError("Content review decisions must be booleans")
    relation_ids = review.get("relation_ids")
    if not isinstance(relation_ids, list) or any(
        not isinstance(r, str) for r in relation_ids
    ):
        raise ContractError("Content review needs relation_ids")
    if not set(relation_ids) <= relations:
        raise ContractError("Unknown ontology relation")
    if bool(relation_ids) != review["ontology_relation_possible"]:
        raise ContractError("Relation evidence contradicts relation decision")
    spans = review.get("spans")
    if not isinstance(spans, list) or not spans:
        raise ContractError("Content review needs exact evidence spans")
    for span in spans:
        start, end = span.get("start"), span.get("end")
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(doc["body_text"])
        ):
            raise ContractError("Invalid content span")
        if hashlib.sha256(doc["body_text"][start:end].encode()).hexdigest() != span.get(
            "text_sha256"
        ):
            raise ContractError("Content span hash mismatch")


def build_filter_decisions(
    documents: list[dict[str, Any]],
    reviews: list[dict[str, Any]],
    policy: dict[str, Any],
    ontology: dict[str, Any],
    allowed_sources: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Pure preview/producer engine. Missing evidence yields a pending ledger row."""
    if policy != default_policy():
        raise ContractError("Unsupported or changed Stage 4.6 policy")
    relations = set(ontology.get("relations", {}))
    if not relations or not allowed_sources:
        raise ContractError("Ontology and source policy must not be empty")
    if len({d["membership_id"] for d in documents}) != len(documents):
        raise ContractError("Duplicate membership")
    by_body: dict[str, dict[str, Any]] = {}
    for doc in documents:
        if hashlib.sha256(_document_raw(doc)).hexdigest() != doc["raw_blob_sha256"]:
            raise ContractError("Raw blob hash mismatch")
        if (
            hashlib.sha256(doc["body_text"].encode()).hexdigest()
            != doc["body_text_sha256"]
        ):
            raise ContractError("Body text hash mismatch")
        previous = by_body.setdefault(doc["body_variant_id"], doc)
        if any(
            previous[k] != doc[k] for k in ("body_text_sha256", "document_cluster_id")
        ):
            raise ContractError("Conflicting body identity")
    by_review = {}
    for review in reviews:
        bvid = review.get("body_variant_id")
        if bvid not in by_body or bvid in by_review:
            raise ContractError("Unknown or duplicated content review")
        _validate_review(review, by_body[bvid], relations)
        by_review[bvid] = review
    policy_sha, ontology_sha = sha256_json(policy), sha256_json(ontology)
    rows = []
    for doc in sorted(documents, key=lambda d: d["membership_id"]):
        pub = publication_evidence(_document_raw(doc), doc["urls"])
        review = by_review.get(doc["body_variant_id"])
        decision = None
        reason = pub["status"]
        if pub["status"] == "PASS":
            day = date.fromisoformat(pub["day"])
            if (
                not date.fromisoformat(policy["time_window"]["start"])
                <= day
                <= date.fromisoformat(policy["time_window"]["end"])
            ):
                decision, reason = "EXCLUDE", "OUTSIDE_TIME_WINDOW"
            elif not doc["source_ids"] or not set(doc["source_ids"]) <= allowed_sources:
                decision, reason = "EXCLUDE", "SOURCE_NOT_ALLOWED"
            elif {"UNVERIFIED_ARTICLE_REGION_HOLD", "TITLE_SAPO_ONLY"} & set(
                doc["quality_flags"]
            ):
                reason = "BODY_REVIEW_BLOCKED"
            elif review is None:
                reason = "CONTENT_REVIEW_REQUIRED"
            elif not review["domain_relevant"]:
                decision, reason = "EXCLUDE", "OUTSIDE_DOMAIN"
            elif not review["ontology_relation_possible"]:
                decision, reason = "EXCLUDE", "NO_RELEVANT_RELATION"
            else:
                decision, reason = "INCLUDE", "ALL_CONDITIONS_SUPPORTED"
        rows.append(
            {
                "schema_version": CONTRACT_VERSION,
                "membership_id": doc["membership_id"],
                "document_cluster_id": doc["document_cluster_id"],
                "body_variant_id": doc["body_variant_id"],
                "raw_blob_sha256": doc["raw_blob_sha256"],
                "body_text_sha256": doc["body_text_sha256"],
                "source_ids_json": json.dumps(sorted(set(doc["source_ids"]))),
                "publication_datetime_utc": pub["datetime_utc"],
                "publication_day": pub["day"],
                "review_status": "RESOLVED" if decision else "PENDING_REVIEW",
                "filter_decision": decision,
                "reason_code": reason,
                "filter_version": policy["filter_version"],
                "policy_sha256": policy_sha,
                "ontology_sha256": ontology_sha,
                "basis_json": json.dumps(
                    {
                        "publication": pub,
                        "content_review": review,
                        "raw_blob_path": doc.get("raw_blob_path"),
                    },
                    sort_keys=True,
                    ensure_ascii=False,
                ),
            }
        )
    included: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if row["filter_decision"] == "INCLUDE":
            included.setdefault(row["document_cluster_id"], []).append(row)
    corpus = [
        {
            "schema_version": CONTRACT_VERSION,
            "document_cluster_id": cid,
            "body_variant_id": group[0]["body_variant_id"],
            "eligible_membership_ids_json": json.dumps(
                sorted(r["membership_id"] for r in group)
            ),
            "filter_decision": "INCLUDE",
            "reason_code": "ALL_CONDITIONS_SUPPORTED",
            "filter_version": policy["filter_version"],
            "policy_sha256": policy_sha,
            "ontology_sha256": ontology_sha,
        }
        for cid, group in sorted(included.items())
    ]
    audit_ids = []
    for decision in ("INCLUDE", "EXCLUDE"):
        ids = [r["membership_id"] for r in rows if r["filter_decision"] == decision]
        ids.sort(
            key=lambda mid: hashlib.sha256(
                (AUDIT_VERSION + ":" + mid).encode()
            ).hexdigest()
        )
        audit_ids.extend(ids[: policy["audit_per_stratum"]])
    counts = Counter(r["filter_decision"] for r in rows)
    audit = {
        "membership_count": len(rows),
        "included": counts["INCLUDE"],
        "excluded": counts["EXCLUDE"],
        "pending": counts[None],
        "accepted_clusters": len(corpus),
        "reason_counts": dict(sorted(Counter(r["reason_code"] for r in rows).items())),
        "decision_sha256": sha256_json(rows),
        "audit_membership_ids": sorted(audit_ids),
        "audit_version": AUDIT_VERSION,
        "network_requests": 0,
    }
    return rows, corpus, audit


STAGE_4_6_REQUIRED_SCHEMA_TABLES = (
    "document_clusters",
    "document_memberships",
    "body_variants",
    "raw_source_versions",
    "retrievals",
    "source_registry",
    "filter_decisions",
    "corpus_filtered",
)


def load_stage46_documents(
    root: Path, run_id: str, bundle: dict[str, Any]
) -> tuple[list[dict[str, Any]], set[str]]:
    from .run import load_run_manifest, resolve_run_table_path

    manifest = load_run_manifest(root, run_id)
    if bundle.get("parent_run_id") != manifest.get("parent_run_id"):
        raise ContractError("Document bundle parent binding mismatch")
    tables = {}
    for name in STAGE_4_6_REQUIRED_SCHEMA_TABLES:
        if name not in {"filter_decisions", "corpus_filtered"}:
            tables[name] = pq.read_table(
                resolve_run_table_path(root, run_id, name)
            ).to_pylist()
    members = {
        r["membership_id"]: r
        for r in tables["document_memberships"]
        if r["strict_input_eligible"] is True
    }
    bodies = {r["body_variant_id"]: r for r in tables["body_variants"]}
    raw = {r["content_hash_sha256"]: r for r in tables["raw_source_versions"]}
    retrievals = {r["retrieval_id"]: r for r in tables["retrievals"]}
    cluster_by_member = {}
    for c in tables["document_clusters"]:
        for mid in json.loads(c["member_ids_json"]):
            if mid in cluster_by_member:
                raise ContractError("Duplicated cluster membership")
            cluster_by_member[mid] = c
    if set(cluster_by_member) != set(members):
        raise ContractError("Cluster/membership population mismatch")
    payloads = bundle.get("documents")
    if not isinstance(payloads, list) or len(payloads) != len(members):
        raise ContractError("Document bundle coverage mismatch")
    seen = set()
    documents = []
    for payload in payloads:
        mid = payload["membership_id"]
        if mid not in members or mid in seen:
            raise ContractError("Unknown or duplicated bundled membership")
        seen.add(mid)
        m = members[mid]
        bv = bodies[m["body_variant_id"]]
        c = cluster_by_member[mid]
        if c["body_variant_id"] != m["body_variant_id"]:
            raise ContractError("Cluster body mismatch")
        raw_row = raw[m["raw_blob_sha256"]]
        hits = [retrievals[rid] for rid in json.loads(m["retrieval_ids_json"])]
        if not hits or any(r["raw_blob_sha256"] != m["raw_blob_sha256"] for r in hits):
            raise ContractError("Retrieval ownership mismatch")
        raw_bytes = base64.b64decode(payload["raw_base64"], validate=True)
        encoding = payload.get("transport_encoding", "identity")
        if encoding not in {"identity", "gzip"}:
            raise ContractError("Unsupported bundle transport")
        original_raw = gzip.decompress(raw_bytes) if encoding == "gzip" else raw_bytes
        body_text = payload["body_text"]
        if hashlib.sha256(original_raw).hexdigest() != m["raw_blob_sha256"]:
            raise ContractError("Bundled raw hash mismatch")
        if hashlib.sha256(body_text.encode()).hexdigest() != bv["body_text_sha256"]:
            raise ContractError("Bundled body hash mismatch")
        documents.append(
            {
                "membership_id": mid,
                "document_cluster_id": c["cluster_id"],
                "body_variant_id": m["body_variant_id"],
                "body_text": body_text,
                "body_text_sha256": bv["body_text_sha256"],
                "raw_bytes": raw_bytes,
                "transport_encoding": encoding,
                "raw_blob_sha256": m["raw_blob_sha256"],
                "raw_blob_path": raw_row["raw_blob_path"],
                "source_ids": sorted({r["source_id"] for r in hits}),
                "urls": sorted(
                    {
                        u
                        for r in hits
                        for u in (r["requested_url"], r["final_url"], raw_row["url"])
                        if u
                    }
                ),
                "quality_flags": json.loads(bv["quality_flags_json"] or "[]"),
            }
        )
    allowed = {
        r["source_id"] for r in tables["source_registry"] if r["enabled"] is True
    }
    return documents, allowed


def _materials(
    root: Path, run_id: str, inputs: dict[str, Any]
) -> tuple[list[dict[str, Any]], set[str]]:
    if inputs["filter_policy"] != default_policy():
        raise ContractError("Unsupported Stage 4.6 policy")
    window = inputs["corpus_scope"].get("historical_window", {})
    if {key: window.get(key) for key in ("start", "end")} != inputs["filter_policy"]["time_window"]:
        raise ContractError("Corpus historical window conflicts with policy")
    documents, allowed = load_stage46_documents(root, run_id, inputs["document_bundle"])
    by_body = {d["body_variant_id"]: d for d in documents}
    seen = set()
    relations = set(inputs["ontology"].get("relations", {}))
    if not relations or not allowed:
        raise ContractError("Missing ontology/source policy")
    for review in inputs["content_reviews"]["reviews"]:
        bvid = review.get("body_variant_id")
        if bvid not in by_body or bvid in seen:
            raise ContractError("Unknown or duplicate review")
        seen.add(bvid)
        _validate_review(review, by_body[bvid], relations)
    return documents, allowed


def evaluate_stage_4_6_readiness(
    root: Path, run_id: str, inputs_ref: dict[str, Any]
) -> dict[str, Any]:
    """Read-only preparation: no filtering decisions, stage outputs or execution approval."""
    from .acceptance_runner import _stage_inputs

    try:
        _, inputs = _stage_inputs(
            root, run_id, "4.6", "main", inputs_ref, require_approval=False
        )
        documents, _ = _materials(root, run_id, inputs)
        return {
            "technical_status": "PASS",
            "scientific_status": "NOT_EVALUATED_BEFORE_EXECUTION"
            if inputs["acceptance_audit"]
            else "BLOCKED",
            "strict_memberships": len(documents),
            "body_variants": len({d["body_variant_id"] for d in documents}),
            "content_reviews": len(inputs["content_reviews"]["reviews"]),
            "execution_approval_required": True,
            "producer_executed": False,
            "network_requests": 0,
        }
    except (ValueError, OSError, KeyError, TypeError) as exc:
        return {
            "technical_status": "BLOCKED",
            "scientific_status": "BLOCKED",
            "reason": str(exc),
            "producer_executed": False,
            "network_requests": 0,
        }


def run_stage_4_6(
    root: Path,
    run_id: str,
    *,
    phase: str,
    manifest: dict[str, Any],
    inputs: dict[str, Any],
    inputs_ref: dict[str, Any],
) -> dict[str, Any]:
    from .run import create_stage_manifest, get_run_dir, resolve_run_table_path
    from .storage import write_json_immutable, write_parquet_immutable
    from .hashing import sha256_file

    documents, allowed = _materials(root, run_id, inputs)
    rows, corpus, audit = build_filter_decisions(
        documents,
        inputs["content_reviews"]["reviews"],
        inputs["filter_policy"],
        inputs["ontology"],
        allowed,
    )
    run_dir = get_run_dir(root, run_id)
    refs = []
    for name, data in (("filter_decisions", rows), ("corpus_filtered", corpus)):
        path = run_dir / "tables" / (name + ".parquet")
        write_parquet_immutable(path, name, data)
        refs.append(
            {"path": path.relative_to(root).as_posix(), "sha256": sha256_file(path)}
        )
    accepted = audit_is_accepted(audit, inputs["acceptance_audit"])
    record = {
        "manifest_version": "stage_4_6_execution_v1",
        "run_id": run_id,
        "run_manifest_sha256": manifest["semantic_sha256"],
        "input_manifest_sha256": inputs_ref["sha256"],
        "audit": audit,
        "scientific_acceptance": "PASS" if accepted else "BLOCKED",
        "output_refs": refs,
    }
    audit_text = ("# Stage 4.6 filter audit\n\n"
                  + "Scientific acceptance: " + record["scientific_acceptance"]
                  + "\n\n" + json.dumps(audit, ensure_ascii=False, indent=2)
                  + "\n\nPending rows are not exclusions; keyword hits are not acceptance.\n")
    audit_path = run_dir / "reports/filter_audit_report.md"
    audit_bytes = audit_text.encode("utf-8")
    if audit_path.exists():
        if audit_path.read_bytes() != audit_bytes:
            raise ContractError("Immutable filter audit report conflict")
    else:
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        with audit_path.open("xb") as stream:
            stream.write(audit_bytes)
    record["filter_audit_report_sha256"] = hashlib.sha256(audit_bytes).hexdigest()
    record["semantic_sha256"] = sha256_json(record)
    report = run_dir / "reports/stage_4_6_execution.json"
    write_json_immutable(report, record)
    create_stage_manifest(
        root,
        run_id,
        "stage_4_6",
        input_artifacts=[
            {"table": n, "path": str(resolve_run_table_path(root, run_id, n))}
            for n in STAGE_4_6_REQUIRED_SCHEMA_TABLES
            if n not in {"filter_decisions", "corpus_filtered"}
        ],
        output_artifacts=[
            {
                "table": n,
                "path": str(run_dir / "tables" / (n + ".parquet")),
                "count": len(data),
            }
            for n, data in (("filter_decisions", rows), ("corpus_filtered", corpus))
        ],
        output_manifests=[
            {"path": str(report), "contract_version": "stage_4_6_execution_v1"}
        ],
        parent_run_id=manifest["parent_run_id"],
        conservation_metrics=audit,
    )
    return {
        "stage": "4.6",
        "phase": phase,
        "run_id": run_id,
        "status": "PASS" if accepted else "BLOCKED",
        "scope": "artifact_backed_stage",
        "reason": None if accepted else "CONTENT_OR_ACCEPTANCE_REVIEW_PENDING",
        "audit": audit,
        "output_refs": refs,
        "next_stage_executed": False,
    }


def audit_is_accepted(audit: dict[str, Any], attestation: dict[str, Any]) -> bool:
    return bool(
        audit["pending"] == 0
        and audit["accepted_clusters"] > 0
        and isinstance(attestation.get("reviewer_id"), str)
        and attestation["reviewer_id"].strip()
        and attestation.get("decision_sha256") == audit["decision_sha256"]
        and attestation.get("reviewed_membership_ids") == audit["audit_membership_ids"]
        and attestation.get("disagreements") == []
    )
