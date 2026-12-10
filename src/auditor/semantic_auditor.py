"""Evidence-constrained semantic auditing contract (M3 Support).

Enforces docs/modules.md (src/auditor):
- Structured labels restricted strictly to {RETAIN, REPLACE, DECAY, ABSTAIN}.
- Mandatory evidence-ID grounding validation (fail-closed on fabricated/missing evidence IDs).
- Explicit abstention semantics (abstention=True iff label == 'ABSTAIN').
- Strict separation from QA ranking arms (never creates a fake Arm D when auditor does not rerank).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

DECISIVE_LABELS = frozenset({"RETAIN", "REPLACE", "DECAY"})
AUDIT_LABELS = DECISIVE_LABELS | frozenset({"ABSTAIN"})
ALLOWED_AUDITOR_MODES = frozenset({"rule_baseline", "icl", "qlora"})


@dataclass(frozen=True)
class SemanticAuditRecord:
    """Immutable evidence-grounded semantic audit judgment."""

    audit_id: str
    target_id: str
    transition_id: str
    label: str
    abstention: bool
    evidence_ids: tuple[str, ...]
    rationale: str
    auditor_mode: str = "rule_baseline"
    grounded: bool = True


def validate_audit_record(
    record: SemanticAuditRecord,
    allowed_evidence_ids: Collection[str],
) -> None:
    """Fail-closed validation of label, abstention consistency, and evidence-ID grounding."""
    if not record.audit_id.strip() or not record.target_id.strip() or not record.transition_id.strip():
        raise ValueError("audit_id, target_id, and transition_id must be non-empty")
    if record.label not in AUDIT_LABELS:
        raise ValueError(f"Invalid semantic audit label: {record.label!r}")
    if record.auditor_mode not in ALLOWED_AUDITOR_MODES:
        raise ValueError(f"Invalid auditor_mode: {record.auditor_mode!r}")
    if record.abstention != (record.label == "ABSTAIN"):
        raise ValueError(
            f"Contradictory abstention={record.abstention} for label={record.label!r}"
        )

    allowed = {str(eid).strip() for eid in allowed_evidence_ids if str(eid).strip()}
    ev_list = [str(eid).strip() for eid in record.evidence_ids]
    if any(not eid for eid in ev_list):
        raise ValueError("evidence_ids must not contain empty entries")

    ungrounded = [eid for eid in ev_list if eid not in allowed]
    if ungrounded:
        raise ValueError(f"Fabricated or ungrounded evidence_ids not in allowed context: {ungrounded}")

    if not record.abstention and not ev_list:
        raise ValueError(f"Decisive label {record.label!r} requires at least one grounded evidence_id")
    if not record.grounded:
        raise ValueError("Validated audit record cannot have grounded=False")


def rule_based_evidence_auditor(
    item: Mapping[str, Any],
    allowed_evidence_ids: Collection[str],
) -> SemanticAuditRecord:
    """Deterministic offline evidence-constrained baseline auditor (0 network calls).

    Decision precedence (strictly grounded in provided evidence_ids):
    1. Verified supersession / replacement evidence -> REPLACE.
    2. Verified expiry (valid_to <= cutoff) or retraction tombstone -> DECAY.
    3. Active supporting evidence present at cutoff -> RETAIN.
    4. No grounded evidence IDs available -> ABSTAIN.
    """
    audit_id = str(item["audit_id"])
    target_id = str(item["target_id"])
    transition_id = str(item["transition_id"])
    allowed = {str(eid).strip() for eid in allowed_evidence_ids if str(eid).strip()}

    def _filter_ids(raw: Any) -> tuple[str, ...]:
        if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
            return ()
        return tuple(sorted({str(x).strip() for x in raw if str(x).strip() in allowed}))

    replace_ev = _filter_ids(item.get("replacement_evidence_ids"))
    decay_ev = _filter_ids(item.get("decay_evidence_ids"))
    retain_ev = _filter_ids(item.get("supporting_evidence_ids"))

    if replace_ev:
        rec = SemanticAuditRecord(
            audit_id=audit_id,
            target_id=target_id,
            transition_id=transition_id,
            label="REPLACE",
            abstention=False,
            evidence_ids=replace_ev,
            rationale="Grounded supersession or replacement evidence observed by cutoff.",
            auditor_mode="rule_baseline",
            grounded=True,
        )
    elif decay_ev:
        rec = SemanticAuditRecord(
            audit_id=audit_id,
            target_id=target_id,
            transition_id=transition_id,
            label="DECAY",
            abstention=False,
            evidence_ids=decay_ev,
            rationale="Grounded expiry (valid_to <= cutoff) or retraction evidence observed.",
            auditor_mode="rule_baseline",
            grounded=True,
        )
    elif retain_ev:
        rec = SemanticAuditRecord(
            audit_id=audit_id,
            target_id=target_id,
            transition_id=transition_id,
            label="RETAIN",
            abstention=False,
            evidence_ids=retain_ev,
            rationale="Grounded active supporting evidence remains valid at cutoff.",
            auditor_mode="rule_baseline",
            grounded=True,
        )
    else:
        rec = SemanticAuditRecord(
            audit_id=audit_id,
            target_id=target_id,
            transition_id=transition_id,
            label="ABSTAIN",
            abstention=True,
            evidence_ids=(),
            rationale="Insufficient grounded evidence in allowed context; abstaining fail-closed.",
            auditor_mode="rule_baseline",
            grounded=True,
        )

    validate_audit_record(rec, allowed)
    return rec


def compute_audit_metrics(
    records: Sequence[SemanticAuditRecord],
    allowed_evidence_by_audit: Mapping[str, Collection[str]],
    gold_labels: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Validate all audit records and summarize grounding, abstention, and optional accuracy/macro-F1."""
    if not records:
        return {
            "total": 0,
            "grounding_rate": 0.0,
            "abstention_rate": 0.0,
            "decisive_coverage": 0.0,
            "label_distribution": {},
            "creates_rerank_arm": False,
        }

    grounded_ok = 0
    for rec in records:
        allowed = allowed_evidence_by_audit.get(rec.audit_id, ())
        validate_audit_record(rec, allowed)
        grounded_ok += 1

    total = len(records)
    abstained = sum(1 for r in records if r.abstention)
    decisive = total - abstained
    dist = dict(sorted(Counter(r.label for r in records).items()))

    summary: dict[str, Any] = {
        "total": total,
        "grounding_rate": grounded_ok / total,
        "abstention_rate": abstained / total,
        "decisive_coverage": decisive / total,
        "label_distribution": dist,
        "creates_rerank_arm": False,
    }

    if gold_labels is not None:
        matched_decisive = 0
        correct_decisive = 0
        matched_all = 0
        correct_all = 0
        tp: Counter[str] = Counter()
        fp: Counter[str] = Counter()
        fn: Counter[str] = Counter()
        for rec in records:
            if rec.audit_id not in gold_labels:
                continue
            gold = gold_labels[rec.audit_id]
            matched_all += 1
            if rec.label == gold:
                correct_all += 1
            if not rec.abstention:
                matched_decisive += 1
                if rec.label == gold:
                    correct_decisive += 1
                    tp[gold] += 1
                else:
                    fp[rec.label] += 1
                    fn[gold] += 1
            elif gold in DECISIVE_LABELS:
                fn[gold] += 1

        f1s = []
        for lbl in sorted(DECISIVE_LABELS):
            denom = 2 * tp[lbl] + fp[lbl] + fn[lbl]
            if denom > 0:
                f1s.append((2 * tp[lbl]) / denom)
        summary["overall_accuracy"] = correct_all / matched_all if matched_all else None
        summary["accuracy_on_decisive"] = correct_decisive / matched_decisive if matched_decisive else None
        summary["macro_f1_decisive_labels"] = sum(f1s) / len(f1s) if f1s else None

    return summary
