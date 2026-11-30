"""Offline tests for the S410-DEV-05 rule and reason classification (no archive access)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import s410_dev05_verify as verify  # noqa: E402

from kg_pipeline.hashing import sha256_text  # noqa: E402


def test_evaluate_requires_every_span_exactly_once_in_one_capture() -> None:
    claim = {"spans": [
        {"text": "alpha beta", "text_sha256": sha256_text("alpha beta")},
        {"text": "gamma", "text_sha256": sha256_text("gamma")},
    ]}
    assert verify.evaluate(claim, "x alpha beta y gamma z")["pass"] is True
    repeated = verify.evaluate(claim, "alpha beta alpha beta gamma")
    assert repeated["statuses"] == ["SPAN_AMBIGUOUS", "SPAN_FOUND"] and repeated["pass"] is False
    partial = verify.evaluate(claim, "alpha beta only")
    assert partial["statuses"] == ["SPAN_FOUND", "SPAN_ABSENT"] and partial["pass"] is False


def test_no_new_capture_distinguishes_partial_and_missing_reviewed_spans() -> None:
    assert verify.classify_unverified([], ["SPAN_ABSENT", "SPAN_FOUND", "SPAN_FOUND"]) == "NO_NEW_CAPTURE+PARTIAL_MATCH_REVIEWED"
    assert verify.classify_unverified([], ["SPAN_ABSENT"]) == "NO_NEW_CAPTURE+SPAN_MISSING_REVIEWED"


def test_new_capture_reasons_follow_the_documented_precedence() -> None:
    assert verify.classify_unverified(["SPAN_AMBIGUOUS", "SPAN_ABSENT"], []) == "REPEATED_PASSAGE"
    assert verify.classify_unverified(["SPAN_FOUND", "SPAN_ABSENT"], []) == "PARTIAL_MATCH"
    assert verify.classify_unverified(["SPAN_ABSENT", "SPAN_ABSENT"], []) == "SPAN_MISSING"
