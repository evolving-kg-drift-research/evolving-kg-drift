"""Offline-testable X1 Gold evaluation, budget enforcement, and GO/NO-GO reporting primitives.

Interrupted-attempt recovery procedure (X1_INTERRUPTED_ATTEMPT_REQUIRES_REVIEW):
If an execution is interrupted after writing ``attempts/<request_key>_<n>/reservation.json``
but before writing the sibling ``result.json``, any subsequent ``capture`` or
``run_gold_evaluation`` call halts immediately with ``X1_INTERRUPTED_ATTEMPT_REQUIRES_REVIEW``
and makes zero provider calls or retries. Never delete ``reservation.json``; the operator
must inspect provider logs and billing, reconcile the incomplete attempt explicitly, and
only then resume the run from cache.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
import yaml

from .gemini_capture import _money, request_payload
from .hashing import sha256_file, sha256_json, sha256_text
from .rebuild_artifacts import RebuildBlocked
from .storage import read_json, write_json_immutable
from .x1_capture import HARD_CAP_USD, MAX_ATTEMPTS, capture, verified_body
from .x1_scoring import Articles, _asserted, _fact, read_gold, score

DEFAULT_DECISION_RULE: dict[str, float | int] = {
    "precision_point_min": 0.85,
    "precision_ci_lower_min": 0.75,
    "recall_point_min": 0.60,
    "correct_asserted_facts_per_article_min": 2.5,
    "terminal_failure_articles_max": 2,
    "span_verified_rate_min": 0.95,
}
ARTICLE_TERMINAL_ERROR_PREFIXES = ("X1_RETRY_LIMIT", "X1_PROVIDER_LIMIT", "X1_HTTP_", "GEMINI_")
FATAL_AUTH_ERRORS = frozenset({"X1_HTTP_401", "X1_HTTP_403"})


def evaluate_go_no_go(
    metrics: dict[str, Any],
    terminal_failure_articles: int,
    decision_rule: dict[str, float | int] | None = None,
) -> dict[str, Any]:
    """Evaluate all six registered X1 GO/NO-GO decision criteria."""
    rule = {**DEFAULT_DECISION_RULE, **(decision_rule or {})}
    precision_ci = metrics["bootstrap_95"]["precision"]["interval"]
    precision_ci_lower = precision_ci[0] if precision_ci is not None else None
    precision = metrics["precision"]
    recall = metrics["recall"]
    facts_per_article = metrics["correct_asserted_facts_per_article"]
    span_rate = metrics["span_verified_rate"]
    criteria = {
        "precision_point": {
            "value": precision,
            "threshold": rule["precision_point_min"],
            "op": ">=",
            "passed": precision is not None and precision >= rule["precision_point_min"],
        },
        "precision_ci_lower": {
            "value": precision_ci_lower,
            "threshold": rule["precision_ci_lower_min"],
            "op": ">=",
            "passed": precision_ci_lower is not None and precision_ci_lower >= rule["precision_ci_lower_min"],
        },
        "recall_point": {
            "value": recall,
            "threshold": rule["recall_point_min"],
            "op": ">=",
            "passed": recall is not None and recall >= rule["recall_point_min"],
        },
        "correct_asserted_facts_per_article": {
            "value": facts_per_article,
            "threshold": rule["correct_asserted_facts_per_article_min"],
            "op": ">=",
            "passed": facts_per_article >= rule["correct_asserted_facts_per_article_min"],
        },
        "terminal_failure_articles": {
            "value": terminal_failure_articles,
            "threshold": rule["terminal_failure_articles_max"],
            "op": "<=",
            "passed": terminal_failure_articles <= rule["terminal_failure_articles_max"],
        },
        "span_verified_rate": {
            "value": span_rate,
            "threshold": rule["span_verified_rate_min"],
            "op": ">=",
            "passed": span_rate is not None and span_rate >= rule["span_verified_rate_min"],
        },
    }
    return {
        "decision": "GO" if all(item["passed"] for item in criteria.values()) else "NO-GO",
        "criteria": criteria,
    }


def build_locked_extractor_config(
    base_config_path: Path,
    prompt_path: Path,
    ontology_path: Path,
    *,
    model: str,
) -> tuple[dict[str, Any], list[str], str, str]:
    """Construct the resolved extractor config directly from locked config, prompt, and ontology."""
    registration = yaml.safe_load(base_config_path.read_bytes())
    extractor = dict(registration["extractor"])
    prompt_text = prompt_path.read_bytes().decode("utf-8")
    relations = list(yaml.safe_load(ontology_path.read_bytes())["relations"])
    resolved = {
        **extractor,
        "prompt_template": prompt_text,
        "relations": relations,
        "model": model,
    }
    return resolved, relations, sha256_text(prompt_text), sha256_json(resolved)


def _verify_locks(locked_files: dict[Path, str]) -> None:
    for path, expected in locked_files.items():
        if not path.is_file() or sha256_file(path) != expected:
            raise RebuildBlocked(f"X1_GOLD_LOCK_MISMATCH: {path.name}")


def _is_article_terminal_error(error: RebuildBlocked) -> bool:
    message = str(error)
    if message in FATAL_AUTH_ERRORS:
        return False
    return any(message.startswith(prefix) for prefix in ARTICLE_TERMINAL_ERROR_PREFIXES)


def _ledger_totals(run_dir: Path) -> tuple[int, Decimal]:
    attempts_dir = run_dir / "attempts"
    if not attempts_dir.is_dir():
        return 0, Decimal("0")
    reservations = sorted(attempts_dir.glob("*/reservation.json"))
    reserved = Decimal("0")
    for path in reservations:
        entry = read_json(path)
        reserved += _money(entry["reserved_usd"])
        if not path.with_name("result.json").is_file():
            raise RebuildBlocked("X1_INTERRUPTED_ATTEMPT_REQUIRES_REVIEW")
    return len(reservations), reserved


def determinism_jaccard(
    primary_predictions: Articles,
    repeat_predictions: Articles,
    *,
    primary_statuses: dict[str, str] | None = None,
    repeat_statuses: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Compute asserted-fact Jaccard similarity strictly on pairs where both runs succeeded."""
    if not repeat_predictions:
        return {
            "articles": 0,
            "valid_pairs": 0,
            "failed_pairs": 0,
            "failed_pair_details": {},
            "mean_jaccard": None,
            "per_article": {},
        }
    per_article: dict[str, float] = {}
    failed_pair_details: dict[str, dict[str, str]] = {}
    for article_id in sorted(repeat_predictions):
        if article_id not in primary_predictions:
            raise ValueError(f"Repeat article missing from primary predictions: {article_id}")
        p_status = "OK" if primary_statuses is None else primary_statuses.get(article_id, "MISSING")
        r_status = "OK" if repeat_statuses is None else repeat_statuses.get(article_id, "MISSING")
        if p_status != "OK" or r_status != "OK":
            failed_pair_details[article_id] = {"primary_status": p_status, "repeat_status": r_status}
            continue
        first = {fact for claim in primary_predictions[article_id] if _asserted(claim) and (fact := _fact(claim)) is not None}
        second = {fact for claim in repeat_predictions[article_id] if _asserted(claim) and (fact := _fact(claim)) is not None}
        union = first | second
        per_article[article_id] = 1.0 if not union else len(first & second) / len(union)
    return {
        "articles": len(repeat_predictions),
        "valid_pairs": len(per_article),
        "failed_pairs": len(failed_pair_details),
        "failed_pair_details": failed_pair_details,
        "mean_jaccard": (sum(per_article.values()) / len(per_article)) if per_article else None,
        "per_article": per_article,
    }


def score_v1_local_baseline(
    gold: Articles,
    v1_claims_parquet: Path,
    vne_article_ids: set[str],
) -> dict[str, Any]:
    """Score existing v1_local extracted claims on the exact VnExpress Gold article subset."""
    if not vne_article_ids or not vne_article_ids <= gold.keys():
        raise ValueError("v1_local baseline requires non-empty VnExpress Gold article IDs")
    table = pq.read_table(
        v1_claims_parquet,
        columns=[
            "source_id",
            "subject_mention",
            "relation_name",
            "object_mention",
            "is_negative",
            "is_speculative",
        ],
    )
    predictions: Articles = {article_id: [] for article_id in vne_article_ids}
    for row in table.to_pylist():
        source_id = row["source_id"]
        if source_id in vne_article_ids:
            predictions[source_id].append({
                "subject_mention": str(row["subject_mention"]),
                "relation_name": str(row["relation_name"]),
                "object_mention": str(row["object_mention"]),
                "is_negative": bool(row["is_negative"]),
                "is_speculative": bool(row["is_speculative"]),
            })
    vne_gold = {article_id: gold[article_id] for article_id in vne_article_ids}
    vne_sources = {article_id: "vnexpress" for article_id in vne_article_ids}
    return score(vne_gold, predictions, sources=vne_sources)


def _run_article_batch(
    *,
    run_dir: Path,
    sample_dir: Path,
    rows: list[dict[str, Any]],
    bodies: dict[str, str],
    relations: list[str],
    config_with_relations: dict[str, Any],
    purpose_prefix: str,
    effective_budget: Decimal,
    max_attempts_limit: int,
    max_article_attempts: int = 3,
    expected_model_version: str | None,
    transport: Callable[[dict[str, Any]], tuple[int, dict[str, Any]]],
    reserve: Callable[[dict[str, Any]], Decimal],
    sleep: Callable[[float], None],
) -> tuple[Articles, list[dict[str, Any]]]:
    predictions: Articles = {}
    per_article: list[dict[str, Any]] = []
    terminal_dir = run_dir / "terminal_failures"

    for row in rows:
        item_id = row["item_id"]
        body = bodies[item_id]
        payload = request_payload(body, config_with_relations, evidence_text=True)
        purpose = f"{purpose_prefix}/{row['file']}"
        article_key = sha256_json({
            "purpose": purpose,
            "body_sha256": sha256_text(body),
            "payload_sha256": sha256_json(payload),
        })
        terminal_path = terminal_dir / f"{article_key}.json"
        if terminal_path.is_file():
            terminal_record = read_json(terminal_path)
            if terminal_record.get("item_id") != item_id or terminal_record.get("article_key") != article_key:
                raise RebuildBlocked("X1_TERMINAL_FAILURE_RECORD_MISMATCH")
            predictions[item_id] = []
            per_article.append({
                "item_id": item_id,
                "file": row["file"],
                "source": row["source"],
                "status": terminal_record["status"],
                "claims": 0,
                "attempt_result_sha256": None,
            })
            continue

        try:
            captured = capture(
                run_dir,
                purpose,
                payload,
                body,
                relations,
                transport=transport,
                reserve=reserve,
                sleep=sleep,
                budget_usd=effective_budget,
                max_attempts=max_attempts_limit,
                max_article_attempts=max_article_attempts,
                expected_model_version=expected_model_version,
            )
        except RebuildBlocked as error:
            if not _is_article_terminal_error(error):
                raise
            status = str(error)
            write_json_immutable(terminal_path, {
                "article_key": article_key,
                "item_id": item_id,
                "file": row["file"],
                "source": row["source"],
                "status": status,
            })
            predictions[item_id] = []
            per_article.append({
                "item_id": item_id,
                "file": row["file"],
                "source": row["source"],
                "status": status,
                "claims": 0,
                "attempt_result_sha256": None,
            })
            continue

        claims = captured["claims"]
        predictions[item_id] = claims
        per_article.append({
            "item_id": item_id,
            "file": row["file"],
            "source": row["source"],
            "status": "OK",
            "claims": len(claims),
            "attempt_result_sha256": captured["attempt_result_sha256"],
        })

    return predictions, per_article


def run_gold_evaluation(
    run_dir: Path,
    sample_dir: Path,
    gold_rows: list[dict[str, Any]],
    gold_csv: Path,
    relations: list[str],
    extractor_config: dict[str, Any],
    locked_files: dict[Path, str],
    *,
    prompt_path: Path,
    expected_resolved_config_sha256: str,
    transport: Callable[[dict[str, Any]], tuple[int, dict[str, Any]]],
    reserve: Callable[[dict[str, Any]], Decimal],
    sleep: Callable[[float], None] = lambda _: None,
    hard_cap_usd: Decimal = HARD_CAP_USD,
    prior_external_reserved_usd: Decimal = Decimal("0"),
    max_attempts: int = MAX_ATTEMPTS,
    repeat_rows: list[dict[str, Any]] | None = None,
    repeat_attempts_reserved: int | None = None,
    v1_local_claims_parquet: Path | None = None,
    require_v1_local_baseline: bool = False,
    expected_model_version: str | None = None,
    decision_rule: dict[str, float | int] | None = None,
    purpose_prefix: str = "gold",
) -> dict[str, Any]:
    """Run or resume X1 Gold capture from cache and score all articles against GO/NO-GO rules."""
    if prompt_path not in locked_files:
        raise RebuildBlocked("X1_GOLD_LOCK_MISMATCH: prompt_path_not_locked")
    _verify_locks(locked_files)
    locked_prompt = prompt_path.read_bytes().decode("utf-8")
    if extractor_config.get("prompt_template") != locked_prompt:
        raise RebuildBlocked("X1_GOLD_PROMPT_MISMATCH")
    config_with_relations = {**extractor_config, "relations": relations}
    resolved_config_sha256 = sha256_json(config_with_relations)
    if (
        not isinstance(expected_resolved_config_sha256, str)
        or not expected_resolved_config_sha256.strip()
        or resolved_config_sha256 != expected_resolved_config_sha256
    ):
        raise RebuildBlocked("X1_GOLD_CONFIG_HASH_MISMATCH")

    if (
        not isinstance(prior_external_reserved_usd, Decimal)
        or not prior_external_reserved_usd.is_finite()
        or prior_external_reserved_usd < 0
        or not isinstance(hard_cap_usd, Decimal)
        or not hard_cap_usd.is_finite()
        or not 0 < hard_cap_usd <= HARD_CAP_USD
        or type(max_attempts) is not int
        or not 0 < max_attempts <= MAX_ATTEMPTS
    ):
        raise RebuildBlocked("X1_INVALID_BUDGET_LIMIT")

    reserved_repeats = len(repeat_rows) if repeat_attempts_reserved is None and repeat_rows is not None else (repeat_attempts_reserved or 0)
    if type(reserved_repeats) is not int or not 0 <= reserved_repeats < max_attempts:
        raise RebuildBlocked("X1_INVALID_BUDGET_LIMIT")

    existing_attempts, existing_reserved = _ledger_totals(run_dir)
    if prior_external_reserved_usd + existing_reserved > hard_cap_usd or existing_attempts > max_attempts:
        raise RebuildBlocked("X1_BUDGET_EXHAUSTED")

    effective_budget = hard_cap_usd - prior_external_reserved_usd
    if effective_budget <= 0:
        raise RebuildBlocked("X1_BUDGET_EXHAUSTED")

    bodies = {row["item_id"]: verified_body(sample_dir, "gold", row) for row in gold_rows}
    gold = read_gold(gold_csv, set(bodies), set(relations), bodies=bodies)
    sources = {row["item_id"]: row["source"] for row in gold_rows}

    v1_local_baseline = None
    if require_v1_local_baseline and (v1_local_claims_parquet is None or not v1_local_claims_parquet.is_file()):
        raise RebuildBlocked("X1_GOLD_BASELINE_MISSING")
    if v1_local_claims_parquet is not None:
        if not v1_local_claims_parquet.is_file():
            raise RebuildBlocked("X1_GOLD_BASELINE_MISSING")
        vne_ids = {row["item_id"] for row in gold_rows if row["source"] == "vnexpress"}
        if require_v1_local_baseline and not vne_ids:
            raise RebuildBlocked("X1_GOLD_BASELINE_MISSING")
        if vne_ids:
            v1_local_baseline = score_v1_local_baseline(gold, v1_local_claims_parquet, vne_ids)

    primary_max_attempts_ceiling = max_attempts - reserved_repeats
    predictions, per_article = _run_article_batch(
        run_dir=run_dir,
        sample_dir=sample_dir,
        rows=gold_rows,
        bodies=bodies,
        relations=relations,
        config_with_relations=config_with_relations,
        purpose_prefix=purpose_prefix,
        effective_budget=effective_budget,
        max_attempts_limit=primary_max_attempts_ceiling,
        max_article_attempts=3,
        expected_model_version=expected_model_version,
        transport=transport,
        reserve=reserve,
        sleep=sleep,
    )

    repeat_summary: dict[str, Any] = {
        "articles": 0,
        "valid_pairs": 0,
        "failed_pairs": 0,
        "failed_pair_details": {},
        "mean_jaccard": None,
        "per_article": {},
        "per_repeat": [],
    }
    if repeat_rows:
        repeat_predictions, repeat_per_article = _run_article_batch(
            run_dir=run_dir,
            sample_dir=sample_dir,
            rows=repeat_rows,
            bodies=bodies,
            relations=relations,
            config_with_relations=config_with_relations,
            purpose_prefix=f"{purpose_prefix}_repeat",
            effective_budget=effective_budget,
            max_attempts_limit=max_attempts,
            max_article_attempts=1,
            expected_model_version=expected_model_version,
            transport=transport,
            reserve=reserve,
            sleep=sleep,
        )
        repeat_summary = {
            **determinism_jaccard(
                predictions,
                repeat_predictions,
                primary_statuses={item["item_id"]: item["status"] for item in per_article},
                repeat_statuses={item["item_id"]: item["status"] for item in repeat_per_article},
            ),
            "per_repeat": repeat_per_article,
        }

    attempts_count, attempts_reserved = _ledger_totals(run_dir)
    total_reserved = prior_external_reserved_usd + attempts_reserved
    if total_reserved > hard_cap_usd or attempts_count > max_attempts:
        raise RebuildBlocked("X1_BUDGET_EXHAUSTED")

    metrics = score(gold, predictions, sources=sources)
    terminal_failure_articles = sum(item["status"] != "OK" for item in per_article)
    go_no_go = evaluate_go_no_go(metrics, terminal_failure_articles, decision_rule)

    return {
        "metrics": metrics,
        "go_no_go": go_no_go,
        "terminal_failure_articles": terminal_failure_articles,
        "per_article": per_article,
        "determinism": repeat_summary,
        "v1_local_baseline": v1_local_baseline,
        "resolved_config_sha256": resolved_config_sha256,
        "prompt_sha256": sha256_text(locked_prompt),
        "attempts_count": attempts_count,
        "attempts_reserved_usd": str(attempts_reserved),
        "prior_external_reserved_usd": str(prior_external_reserved_usd),
        "total_reserved_usd": str(total_reserved),
        "budget": {
            "hard_cap_usd": str(hard_cap_usd),
            "max_attempts": max_attempts,
            "repeat_attempts_reserved": reserved_repeats,
            "primary_max_attempts_ceiling": primary_max_attempts_ceiling,
            "attempts_count": attempts_count,
            "remaining_attempts": max_attempts - attempts_count,
            "attempts_reserved_usd": str(attempts_reserved),
            "prior_external_reserved_usd": str(prior_external_reserved_usd),
            "total_reserved_usd": str(total_reserved),
        },
    }


def preflight_gold_from_pilot(
    *,
    live_run_dir: Path,
    sample_dir: Path,
    gold_rows: list[dict[str, Any]],
    base_config_path: Path,
    ontology_path: Path,
    amendment_path: Path,
    prompt_path: Path,
    base_locked_files: dict[Path, str],
    gold_freeze_manifest_path: Path | None = None,
    allow_gold_resume: bool = False,
    v1_local_claims_parquet: Path | None = None,
    hard_cap_usd: Decimal = HARD_CAP_USD,
    max_attempts: int = MAX_ATTEMPTS,
    repeat_attempts_reserved: int = 10,
) -> dict[str, Any]:
    """Read-only offline preflight verifying locked manifests, 33-attempt ledger, and 50 Gold payloads."""
    manifest_path = live_run_dir / "experiment_manifest.json"
    probe_path = live_run_dir / "model_probe_31" / "report.json"
    gold_csv = sample_dir / "gold_adjudicated.csv"

    _verify_locks(base_locked_files)
    for required in (manifest_path, probe_path, amendment_path, prompt_path, gold_csv):
        if not required.is_file():
            raise RebuildBlocked(f"X1_GOLD_PREFLIGHT_MISSING: {required.name}")

    manifest = read_json(manifest_path)
    probe = read_json(probe_path)
    amendment = yaml.safe_load(amendment_path.read_bytes())["x1"]
    amendment_sha = sha256_file(amendment_path)
    gold_sha = sha256_file(gold_csv)

    if (
        amendment["base_config_sha256"] != base_locked_files[base_config_path]
        or amendment["gold_sha256"] != gold_sha
        or sha256_file(probe_path) != amendment["probe_report_sha256"]
        or manifest["inputs"]["amendment_sha256"] != amendment_sha
        or manifest["inputs"]["gold_lock_sha256"] != gold_sha
        or manifest["inputs"]["base_config_sha256"] != base_locked_files[base_config_path]
        or manifest["inputs"]["relation_map_hash"] != base_locked_files[ontology_path]
    ):
        raise RebuildBlocked("X1_GOLD_PREFLIGHT_LOCK_MISMATCH")

    raw_freeze = manifest.get("candidate_prompt", {}).get("formal_freeze")
    if type(raw_freeze) is not bool:
        raise RebuildBlocked("X1_GOLD_INVALID_FORMAL_FREEZE_FLAG")

    extractor_config, relations, prompt_sha, resolved_sha = build_locked_extractor_config(
        base_config_path,
        prompt_path,
        ontology_path,
        model=amendment["model"],
    )
    if (
        prompt_sha != manifest["candidate_prompt"]["sha256"]
        or resolved_sha != manifest["inputs"]["config_hash"]
    ):
        raise RebuildBlocked("X1_GOLD_CONFIG_HASH_MISMATCH")

    if gold_freeze_manifest_path is not None:
        if not gold_freeze_manifest_path.is_file():
            raise RebuildBlocked("X1_GOLD_FREEZE_MANIFEST_MISSING")
        freeze_manifest = read_json(gold_freeze_manifest_path)
        raw_gold_freeze = freeze_manifest.get("formal_freeze")
        if type(raw_gold_freeze) is not bool:
            raise RebuildBlocked("X1_GOLD_INVALID_FORMAL_FREEZE_FLAG")
        if (
            freeze_manifest.get("prompt_sha256") != prompt_sha
            or freeze_manifest.get("resolved_config_sha256") != resolved_sha
            or freeze_manifest.get("gold_adjudicated_sha256") != gold_sha
            or freeze_manifest.get("amendment_sha256") != amendment_sha
            or freeze_manifest.get("base_experiment_manifest_sha256") != sha256_file(manifest_path)
        ):
            raise RebuildBlocked("X1_GOLD_FREEZE_MANIFEST_MISMATCH")
        formal_freeze = raw_gold_freeze
    else:
        formal_freeze = raw_freeze

    expected_dev_attempts = manifest.get("budget", {}).get("generation_attempts")
    expected_prior_reserved = _money(manifest.get("budget", {}).get("reserved_including_model_probe_usd"))
    if type(expected_dev_attempts) is not int or expected_dev_attempts < 0:
        raise RebuildBlocked("X1_GOLD_LEDGER_MANIFEST_MISMATCH")
    for rel, expected_sha in manifest.get("artifacts", {}).get("hashes", {}).items():
        if rel.startswith("attempts/"):
            target = live_run_dir / rel
            if not target.is_file() or sha256_file(target) != expected_sha:
                raise RebuildBlocked("X1_GOLD_LEDGER_MANIFEST_MISMATCH")

    existing_attempts, dev_attempts_reserved = _ledger_totals(live_run_dir)
    probe_reserved = _money(probe["total_reserved_usd"])
    total_prior_reserved = probe_reserved + dev_attempts_reserved
    if allow_gold_resume:
        if existing_attempts < expected_dev_attempts or total_prior_reserved < expected_prior_reserved:
            raise RebuildBlocked("X1_GOLD_LEDGER_MANIFEST_MISMATCH")
    elif existing_attempts != expected_dev_attempts or total_prior_reserved != expected_prior_reserved:
        raise RebuildBlocked("X1_GOLD_LEDGER_MANIFEST_MISMATCH")

    primary_max_attempts_ceiling = max_attempts - repeat_attempts_reserved
    if total_prior_reserved > hard_cap_usd:
        raise RebuildBlocked("X1_BUDGET_EXHAUSTED")
    if allow_gold_resume:
        if existing_attempts > max_attempts:
            raise RebuildBlocked("X1_BUDGET_EXHAUSTED")
    elif existing_attempts >= primary_max_attempts_ceiling:
        raise RebuildBlocked("X1_BUDGET_EXHAUSTED")

    bodies = {row["item_id"]: verified_body(sample_dir, "gold", row) for row in gold_rows}
    gold = read_gold(gold_csv, set(bodies), set(relations), bodies=bodies)
    for row in gold_rows:
        request_payload(bodies[row["item_id"]], extractor_config, evidence_text=True)

    v1_local_baseline_articles: int | None = None
    v1_local_claims_parquet_sha256: str | None = None
    if v1_local_claims_parquet is not None:
        if not v1_local_claims_parquet.is_file():
            raise RebuildBlocked("X1_GOLD_BASELINE_MISSING")
        vne_ids = {row["item_id"] for row in gold_rows if row["source"] == "vnexpress"}
        if not vne_ids:
            raise RebuildBlocked("X1_GOLD_BASELINE_MISSING")
        score_v1_local_baseline(gold, v1_local_claims_parquet, vne_ids)
        v1_local_baseline_articles = len(vne_ids)
        v1_local_claims_parquet_sha256 = sha256_file(v1_local_claims_parquet)

    return {
        "status": "PREFLIGHT_PASS" if formal_freeze else "PREFLIGHT_PASS_HOLD_FORMAL_FREEZE_FALSE",
        "formal_freeze": formal_freeze,
        "model": amendment["model"],
        "expected_model_version": amendment["expected_model_version"],
        "pricing": amendment["pricing"],
        "prompt_sha256": prompt_sha,
        "resolved_config_sha256": resolved_sha,
        "gold_adjudicated_sha256": gold_sha,
        "amendment_sha256": amendment_sha,
        "gold_payloads_verified": len(gold_rows),
        "v1_local_baseline_articles": v1_local_baseline_articles,
        "v1_local_claims_parquet_sha256": v1_local_claims_parquet_sha256,
        "hard_cap_usd": str(hard_cap_usd),
        "max_attempts": max_attempts,
        "existing_attempts": existing_attempts,
        "expected_dev_attempts": expected_dev_attempts,
        "repeat_attempts_reserved": repeat_attempts_reserved,
        "primary_max_attempts_ceiling": primary_max_attempts_ceiling,
        "remaining_primary_attempts": max(0, primary_max_attempts_ceiling - existing_attempts),
        "probe_reserved_usd": str(probe_reserved),
        "dev_attempts_reserved_usd": str(dev_attempts_reserved),
        "total_prior_reserved_usd": str(total_prior_reserved),
        "remaining_budget_usd": str(hard_cap_usd - total_prior_reserved),
    }
