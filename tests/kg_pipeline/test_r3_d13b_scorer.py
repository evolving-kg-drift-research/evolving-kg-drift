"""Fixture-only unit tests for the R3 / D13b verifier and decision scorer."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs/audit/S411-READINESS-20261214"))

import score_r3_d13b as scorer  # noqa: E402

QUOTAS = {"2-0": 27, "2-1": 9, "0-0": 12, "0-1": 12, "0-2": 12}
SAMPLE_SHA = hashlib.sha256(b"synthetic-r3-sample").hexdigest()


def _make_sample() -> tuple[list[dict[str, Any]], dict[str, str]]:
    rows: list[dict[str, Any]] = []
    strata: dict[str, str] = {}
    idx = 0
    for st, count in QUOTAS.items():
        for _ in range(count):
            idx += 1
            cid = f"art_{idx:03d}__c000"
            qsha = hashlib.sha256(f"quote-{cid}".encode("utf-8")).hexdigest()
            rows.append({"claim_id": cid, "quote_sha256": qsha})
            strata[cid] = st
    return rows, strata


def _make_submission(
    sample_rows: list[dict[str, Any]],
    actions_by_cid: dict[str, str],
    extra_entries: list[tuple[str, str]] | None = None,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    prev: str | None = None
    seq = 0
    by_cid = {r["claim_id"]: r for r in sample_rows}
    ordered = [(r["claim_id"], actions_by_cid[r["claim_id"]]) for r in sample_rows if r["claim_id"] in actions_by_cid]
    if extra_entries:
        ordered.extend(extra_entries)
    for cid, act in ordered:
        seq += 1
        minute = seq // 60
        sec = seq % 60
        payload = {
            "sample": SAMPLE_SHA,
            "sequence": seq,
            "previous": prev,
            "claim_id": cid,
            "quote_sha256": by_cid[cid]["quote_sha256"],
            "reviewer": "fixture_reviewer",
            "action": act,
            "reason": f"Fixture rationale for {cid}",
            "time": f"2026-12-14T13:{minute:02d}:{sec:02d}.000Z",
        }
        raw = json.dumps(payload, ensure_ascii=False)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        out.append({"payload": raw, "sha256": digest})
        prev = digest
    return out


def _base_actions(strata: dict[str, str]) -> dict[str, str]:
    return {
        cid: ("PAST_ROLE" if st.startswith("2-") else "SUPPORTED")
        for cid, st in strata.items()
    }


def test_d13b_pass_boundary() -> None:
    rows, strata = _make_sample()
    actions = _base_actions(strata)
    t2 = [cid for cid, st in strata.items() if st.startswith("2-")]
    # Exactly at PASS boundary: tier2 supported=3, target=29, unsupported=4
    for cid in t2[:3]:
        actions[cid] = "SUPPORTED"
    for cid in t2[3:7]:
        actions[cid] = "UNSUPPORTED"
    # tier0 target=5 total (3 in 0-0, 2 in 0-1/0-2)
    t0_in = [cid for cid, st in strata.items() if st == "0-0"]
    t0_out = [cid for cid, st in strata.items() if st == "0-1"]
    for cid in t0_in[:3]:
        actions[cid] = "PAST_ROLE"
    for cid in t0_out[:2]:
        actions[cid] = "ACTIVE_TENURE_NOT_ESTABLISHED"

    sub = _make_submission(rows, actions)
    res = scorer.evaluate_r3_submission(
        sub, sample_rows=rows, sample_sha256=SAMPLE_SHA, strata_by_cid=strata, expected_quotas=QUOTAS
    )
    assert res["verdict"] == "PASS"
    assert res["arms"]["tier2"]["supported"]["k"] == 3
    assert res["arms"]["tier2"]["target"]["k"] == 29
    assert res["arms"]["tier2"]["unsupported_g2"]["k"] == 4
    assert res["arms"]["tier0"]["target"]["k"] == 5
    assert res["arms"]["tier0"]["outside_works_at_plus_ceo"]["k"] == 2


def test_d13b_fallback_on_tier2_supported_exceeded() -> None:
    rows, strata = _make_sample()
    actions = _base_actions(strata)
    t2 = [cid for cid, st in strata.items() if st.startswith("2-")]
    for cid in t2[:4]:
        actions[cid] = "SUPPORTED"
    sub = _make_submission(rows, actions)
    res = scorer.evaluate_r3_submission(
        sub, sample_rows=rows, sample_sha256=SAMPLE_SHA, strata_by_cid=strata, expected_quotas=QUOTAS
    )
    assert res["verdict"] == "FALLBACK_TIER1_ONLY"
    assert any("tier2_supported=4" in b for b in res["tier2_breaches"])


def test_d13b_fallback_on_tier2_target_deficit_with_concurrent_tier0_breach() -> None:
    rows, strata = _make_sample()
    actions = _base_actions(strata)
    t2 = [cid for cid, st in strata.items() if st.startswith("2-")]
    for cid in t2[:2]:
        actions[cid] = "SUPPORTED"
    for cid in t2[2:8]:
        actions[cid] = "UNSUPPORTED"
    t0_ceo = [cid for cid, st in strata.items() if st == "0-2"]
    for cid in t0_ceo[:3]:
        actions[cid] = "PAST_ROLE"
    sub = _make_submission(rows, actions)
    res = scorer.evaluate_r3_submission(
        sub, sample_rows=rows, sample_sha256=SAMPLE_SHA, strata_by_cid=strata, expected_quotas=QUOTAS
    )
    assert res["verdict"] == "FALLBACK_TIER1_ONLY"
    assert any("tier2_target=28" in b for b in res["tier2_breaches"])
    assert any("tier0_outside_plus_ceo_target=3" in b for b in res["concurrent_tier0_breaches"])


def test_d13b_escalate_on_tier0_outside_ceo_breach() -> None:
    rows, strata = _make_sample()
    actions = _base_actions(strata)
    t0_ceo = [cid for cid, st in strata.items() if st == "0-2"]
    for cid in t0_ceo[:3]:
        actions[cid] = "PAST_ROLE"
    sub = _make_submission(rows, actions)
    res = scorer.evaluate_r3_submission(
        sub, sample_rows=rows, sample_sha256=SAMPLE_SHA, strata_by_cid=strata, expected_quotas=QUOTAS
    )
    assert res["verdict"] == "ESCALATE"
    assert res["tier2_breaches"] == []
    assert any("tier0_outside_plus_ceo_target=3" in b for b in res["concurrent_tier0_breaches"])


def test_d13b_blocked_on_review_missing_or_tampered_chain() -> None:
    rows, strata = _make_sample()
    actions = _base_actions(strata)
    first_cid = rows[0]["claim_id"]

    # Open REVIEW -> BLOCKED
    actions_rev = {**actions, first_cid: "REVIEW"}
    res_rev = scorer.evaluate_r3_submission(
        _make_submission(rows, actions_rev),
        sample_rows=rows,
        sample_sha256=SAMPLE_SHA,
        strata_by_cid=strata,
        expected_quotas=QUOTAS,
    )
    assert res_rev["verdict"] == "BLOCKED"
    assert any("OPEN_REVIEW_CLAIMS:1" in r for r in res_rev["blocking_reasons"])

    # Missing 1 claim -> BLOCKED
    actions_miss = {k: v for k, v in actions.items() if k != first_cid}
    res_miss = scorer.evaluate_r3_submission(
        _make_submission(rows, actions_miss),
        sample_rows=rows,
        sample_sha256=SAMPLE_SHA,
        strata_by_cid=strata,
        expected_quotas=QUOTAS,
    )
    assert res_miss["verdict"] == "BLOCKED"
    assert any("MISSING_CLAIMS:1" in r for r in res_miss["blocking_reasons"])

    # Tampered sha256 -> BLOCKED
    sub_bad = _make_submission(rows, actions)
    sub_bad[5]["sha256"] = "0" * 64
    res_bad = scorer.evaluate_r3_submission(
        sub_bad, sample_rows=rows, sample_sha256=SAMPLE_SHA, strata_by_cid=strata, expected_quotas=QUOTAS
    )
    assert res_bad["verdict"] == "BLOCKED"
    assert any("SHA256_MISMATCH" in r for r in res_bad["blocking_reasons"])


def test_d13b_append_only_revision_uses_latest_entry() -> None:
    rows, strata = _make_sample()
    actions = _base_actions(strata)
    first_cid = rows[0]["claim_id"]
    actions[first_cid] = "REVIEW"
    sub = _make_submission(rows, actions, extra_entries=[(first_cid, "PAST_ROLE")])
    res = scorer.evaluate_r3_submission(
        sub, sample_rows=rows, sample_sha256=SAMPLE_SHA, strata_by_cid=strata, expected_quotas=QUOTAS
    )
    assert res["verdict"] == "PASS"
    assert res["rows_read"] == 73
    assert res["unique_claims"] == 72
