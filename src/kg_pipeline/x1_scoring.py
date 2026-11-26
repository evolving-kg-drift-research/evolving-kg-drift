"""Article-level matching and bootstrap for X1 annotation and candidate claims."""

from __future__ import annotations

from collections import Counter
import csv
from pathlib import Path
from random import Random
from typing import Any

from .entity_map_v2 import canonical_key, is_generic_mention

BOOTSTRAP_SEED = 20261118
BOOTSTRAP_RESAMPLES = 10_000

Fact = tuple[str, str, str]
Counts = tuple[int, int, int]
Articles = dict[str, list[dict[str, Any]]]


def _flag(value: str | None, article: str) -> bool:
    if value is None or value.strip().lower() not in {"true", "false"}:
        raise ValueError(f"{article}: use true/false for annotation flags")
    return value.strip().lower() == "true"


def read_gold(
    path: Path, article_ids: set[str], relations: set[str], *, bodies: dict[str, str] | None = None,
) -> Articles:
    gold: Articles = {}
    no_fact = set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = ("subject", "relation", "object", "evidence_text", "is_speculative", "is_negative")
        required = {*fields, "article_id", "note"}
        if not required <= set(reader.fieldnames or []):
            raise ValueError("X1 annotation CSV is missing required columns")
        for row in reader:
            article = row["article_id"]
            if article not in article_ids:
                raise ValueError("X1 annotation CSV contains an out-of-sample article")
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{article}: malformed annotation row")
            if row["note"].strip() == "NO_FACT":
                if article in gold or any(row[field].strip() for field in fields):
                    raise ValueError(f"{article}: NO_FACT must be the only row and have empty fact fields")
                gold[article] = []
                no_fact.add(article)
                continue
            if article in no_fact or any(not row[field].strip() for field in fields):
                raise ValueError(f"{article}: provide a complete fact or a single explicit NO_FACT row")
            if row["relation"] not in relations:
                raise ValueError(f"{article}: annotation relation is outside the ontology")
            if any(is_generic_mention(row[field]) or not canonical_key(row[field]) for field in ("subject", "object")):
                raise ValueError(f"{article}: annotation contains an invalid entity mention")
            if bodies is not None and any(row[field] not in bodies[article]
                                          for field in ("subject", "object", "evidence_text")):
                raise ValueError(f"{article}: annotation mention or evidence is absent from the locked text")
            gold.setdefault(article, []).append({
                "subject_mention": row["subject"], "relation_name": row["relation"],
                "object_mention": row["object"], "evidence_text": row["evidence_text"],
                "is_speculative": _flag(row["is_speculative"], article),
                "is_negative": _flag(row["is_negative"], article),
            })
    if gold.keys() != article_ids:
        raise ValueError("X1 annotations must cover every sample article, including explicit NO_FACT rows")
    return gold


def _asserted(claim: dict[str, Any]) -> bool:
    return claim["is_negative"] is False and claim["is_speculative"] is False


def _fact(claim: dict[str, Any]) -> Fact | None:
    relation = claim["relation_name"]
    mentions = (claim["subject_mention"], claim["object_mention"])
    subject, object_ = (canonical_key(mention) for mention in mentions)
    if not subject or not object_ or any(is_generic_mention(mention) for mention in mentions):
        return None
    if relation == "partners_with" and subject > object_:
        subject, object_ = object_, subject
    return subject, relation, object_


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _metrics(tp: int, fp: int, fn: int) -> dict[str, int | float | None]:
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": _ratio(tp, tp + fp), "recall": _ratio(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
    }


def _totals(rows: list[Counts]) -> Counts:
    return sum(row[0] for row in rows), sum(row[1] for row in rows), sum(row[2] for row in rows)


def _bootstrap(rows: list[Counts]) -> dict[str, Any]:
    random = Random(BOOTSTRAP_SEED)
    estimates: dict[str, list[float]] = {"precision": [], "recall": [], "f1": []}
    for _ in range(BOOTSTRAP_RESAMPLES):
        metrics = _metrics(*_totals(random.choices(rows, k=len(rows))))
        for key, values in estimates.items():
            if metrics[key] is not None:
                values.append(float(metrics[key]))
    result = {}
    for key, values in estimates.items():
        values.sort()
        last = len(values) - 1
        result[key] = {
            "interval": [values[int(last * 0.025)], values[int(last * 0.975)]] if values else None,
            "defined_resamples": len(values),
        }
    return result


def score(gold: Articles, predictions: Articles, *, sources: dict[str, str] | None = None) -> dict[str, Any]:
    """Score asserted facts one-to-one without dropping unverified evidence claims."""
    if not gold or gold.keys() != predictions.keys() or (sources is not None and sources.keys() != gold.keys()):
        raise ValueError("X1 scoring requires matching article sets")
    per_article = {}
    by_relation: dict[str, list[Counts]] = {}
    by_source: dict[str, list[Counts]] = {}
    all_predictions = []
    for article in sorted(gold):
        expected = Counter(_fact(claim) for claim in gold[article] if _asserted(claim))
        if None in expected or any(count > 1 for count in expected.values()):
            raise ValueError(f"{article}: gold has a generic or duplicate asserted fact")
        actual = Counter()
        generic: Counter[str] = Counter()
        for claim in predictions[article]:
            all_predictions.append(claim)
            if _asserted(claim):
                fact = _fact(claim)
                if fact is None:
                    generic[claim["relation_name"]] += 1
                else:
                    actual[fact] += 1
        matched = actual & expected
        tp = matched.total()
        counts = tp, actual.total() + generic.total() - tp, expected.total() - tp
        per_article[article] = counts
        if sources is not None:
            by_source.setdefault(sources[article], []).append(counts)
        relation_matches = Counter()
        relation_gold = Counter()
        relation_predicted = generic.copy()
        for counter, grouped in ((matched, relation_matches), (expected, relation_gold), (actual, relation_predicted)):
            for (_, relation, _), count in counter.items():
                grouped[relation] += count
        for relation in sorted(relation_gold.keys() | relation_predicted.keys()):
            correct = relation_matches[relation]
            by_relation.setdefault(relation, []).append(
                (correct, relation_predicted[relation] - correct, relation_gold[relation] - correct),
            )
    rows = list(per_article.values())
    tp, fp, fn = _totals(rows)
    span_verified = sum(claim.get("span_status") == "SPAN_VERIFIED" for claim in all_predictions)
    span_unverified = sum(claim.get("span_status") == "SPAN_UNVERIFIED" for claim in all_predictions)
    return {
        **_metrics(tp, fp, fn),
        "bootstrap_95": _bootstrap(rows),
        "articles": len(rows),
        "correct_asserted_facts_per_article": tp / len(rows),
        "predicted_asserted_facts_per_article": (tp + fp) / len(rows),
        "zero_predicted_asserted_fact_rate": sum(a + b == 0 for a, b, _ in rows) / len(rows),
        "span_verified": span_verified, "span_unverified": span_unverified, "span_returned_claims": len(all_predictions),
        "span_verified_rate": _ratio(span_verified, len(all_predictions)) if span_verified + span_unverified else None,
        "by_relation": {key: _metrics(*_totals(values)) for key, values in sorted(by_relation.items())},
        "by_source": {key: _metrics(*_totals(values)) for key, values in sorted(by_source.items())},
    }
