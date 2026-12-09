"""Fixture unit tests for Step 2 v4 DISCOVERY validator, 1-to-1 claim matcher, and weighted HT coverage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.v4_eval_discovery_pilot import (
    EXPECTED_RUBRIC_VERSION,
    MATCHER_VERSION,
    compute_agreement_and_adjudication,
    compute_weighted_coverage,
    match_article_claims,
    record_submission_lock,
    validate_submission,
)
from src.kg_pipeline.hashing import canonical_json, sha256_text


def _span(text: str, sub: str, supports: list[str]) -> dict[str, Any]:
    start = text.index(sub)
    return {"start": start, "end": start + len(sub), "text": sub, "supports": supports}


def _make_claim(
    *,
    claim_index: int,
    question_group: str = "CQ-05",
    other_reason: str | None = None,
    predicate_text: str = "ký thỏa thuận mua",
    event_stage: str = "SIGNED",
    assertion_status: str = "ASSERTED",
    speaker_text: str | None = None,
    participants: list[dict[str, str]] | None = None,
    evidence_spans: list[dict[str, Any]] | None = None,
    announced_at_text: str | None = None,
    valid_from_text: str | None = None,
    valid_to_text: str | None = None,
    time_precision: str = "UNKNOWN",
    time_basis_spans: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "claim_index": claim_index,
        "question_group": question_group,
        "other_relevant_reason": other_reason,
        "predicate_text": predicate_text,
        "event_stage": event_stage,
        "assertion_status": assertion_status,
        "speaker_text": speaker_text,
        "participants": participants
        or [
            {"role": "buyer", "mention_text": "Atlas", "identification_status": "NAMED"},
            {"role": "target", "mention_text": "Mira", "identification_status": "NAMED"},
        ],
        "evidence_spans": evidence_spans or [{"start": 0, "end": 5, "text": "Atlas", "supports": ["predicate"]}],
        "announced_at_text": announced_at_text,
        "valid_from_text": valid_from_text,
        "valid_to_text": valid_to_text,
        "time_precision": time_precision,
        "time_basis_spans": time_basis_spans if time_basis_spans is not None else [],
    }


def _build_24_article_fixture(tmp_path: Path) -> tuple[Path, dict[str, Any], dict[str, str]]:
    """Build a synthetic 24-article Step 2 package in tmp_path (never touches real outputs/)."""
    run_dir = tmp_path / "run_fixture"
    art_dir = run_dir / "annotator_package/articles"
    art_dir.mkdir(parents=True, exist_ok=True)

    texts: dict[str, str] = {}
    samples: list[dict[str, Any]] = []
    strata = [
        ("tuoitre_congnghe", "CW1", 278),
        ("tuoitre_congnghe", "CW2", 307),
        ("tuoitre_congnghe", "CW3", 285),
        ("vnexpress_sohoa", "CW1", 281),
        ("vnexpress_sohoa", "CW2", 276),
        ("vnexpress_sohoa", "CW3", 304),
    ]
    for idx in range(1, 25):
        rid = f"P{idx:02d}"
        src, wid, n_h = strata[(idx - 1) // 4]
        if idx == 1:
            txt = (
                "Đoạn 1: Ngày 10/4, công ty Atlas thông báo bà B dự kiến thay ông A từ tháng 6.\n"
                "Đoạn 2: Atlas ký thỏa thuận mua Mira và hoàn tất thương vụ mua Mira ngay cuối quý.\n"
                "Đoạn 3: Trong thông cáo cuối bài, Atlas xác nhận bà B sẽ kế nhiệm ông A từ tháng 6."
            )
        else:
            txt = f"Bài thử {rid}: Công ty công nghệ Việt Nam công bố kế hoạch cập nhật phiên bản phần mềm mới."
        rel = f"annotator_package/articles/{rid}.txt"
        (run_dir / rel).write_bytes(txt.encode("utf-8"))
        texts[rid] = txt
        samples.append(
            {
                "reading_id": rid,
                "sample_arm": "DISCOVERY",
                "story_group_id": f"sg_fix_{idx:04d}",
                "doc_version_id": f"sv_fix_{idx:04d}",
                "source_id": src,
                "window_id": wid,
                "N_h": n_h,
                "n_h": 4,
                "pi_i": 4.0 / n_h,
                "w_i": n_h / 4.0,
                "delivered_text_sha256": sha256_text(txt),
                "article_relpath": rel,
            }
        )

    manifest = {"run_id": "fixture_run", "rubric_version": EXPECTED_RUBRIC_VERSION, "samples": samples}
    (run_dir / "sample_manifest.json").write_bytes(canonical_json(manifest).encode("utf-8"))
    return run_dir, manifest, texts


def _write_submission(path: Path, rows: list[dict[str, Any]]) -> Path:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path


def _default_24_rows(manifest: dict[str, Any], annotator_id: str, overrides: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows = []
    ov = overrides or {}
    for s in manifest["samples"]:
        rid = s["reading_id"]
        base = {
            "reading_id": rid,
            "delivered_text_sha256": s["delivered_text_sha256"],
            "annotator_id": annotator_id,
            "rubric_version": EXPECTED_RUBRIC_VERSION,
            "article_status": "NO_ELIGIBLE_CLAIM",
            "article_note": "Bài tin tổng hợp, không có mệnh đề thuộc CQ-01..06.",
            "claims": [],
        }
        if rid in ov:
            base.update(ov[rid])
        rows.append(base)
    return rows


# -----------------------------------------------------------------------------
# 1. Validator & Locking Tests
# -----------------------------------------------------------------------------


def test_validator_passes_valid_24_submission_with_vietnamese_unicode_offsets_and_locks(tmp_path: Path) -> None:
    run_dir, manifest, texts = _build_24_article_fixture(tmp_path)
    t1 = texts["P01"]
    claim_cq2 = _make_claim(
        claim_index=1,
        question_group="CQ-02",
        predicate_text="dự kiến thay",
        event_stage="ANNOUNCED",
        assertion_status="SPECULATIVE",
        speaker_text="công ty Atlas",
        participants=[
            {"role": "incoming_person", "mention_text": "bà B", "identification_status": "NAMED"},
            {"role": "outgoing_person", "mention_text": "ông A", "identification_status": "NAMED"},
            {"role": "organization", "mention_text": "Atlas", "identification_status": "NAMED"},
        ],
        evidence_spans=[
            _span(t1, "Ngày 10/4, công ty Atlas thông báo bà B dự kiến thay ông A từ tháng 6.", ["predicate", "incoming_person", "outgoing_person"])
        ],
        announced_at_text="Ngày 10/4",
        valid_from_text="từ tháng 6",
        time_precision="MONTH",
        time_basis_spans=[
            _span(t1, "Ngày 10/4", ["announced_at_text"]),
            _span(t1, "từ tháng 6", ["valid_from_text"]),
        ],
    )
    claim_other = _make_claim(
        claim_index=2,
        question_group="OTHER_RELEVANT",
        other_reason="Nêu chi tiết tiến độ tích hợp nội bộ có ích cho câu hỏi bổ sung.",
        predicate_text="xác nhận",
        event_stage="ANNOUNCED",
        evidence_spans=[_span(t1, "Atlas xác nhận bà B sẽ kế nhiệm ông A từ tháng 6.", ["predicate"])],
    )

    sub_a = _write_submission(
        tmp_path / "annotator_a.jsonl",
        _default_24_rows(manifest, "A", {"P01": {"article_status": "CLAIMS_FOUND", "article_note": "", "claims": [claim_cq2, claim_other]}}),
    )
    sub_b = _write_submission(tmp_path / "annotator_b.jsonl", _default_24_rows(manifest, "B"))

    va = validate_submission(sub_a, run_dir, expected_annotator_id="A")
    vb = validate_submission(sub_b, run_dir, expected_annotator_id="B")
    assert va["valid"] is True and va["total_claims"] == 2
    assert vb["valid"] is True and vb["total_claims"] == 0

    lock_v1 = record_submission_lock(out_dir=tmp_path / "locks", version_tag="v1", val_a=va, val_b=vb)
    assert lock_v1.is_file()
    # Refuses overwrite for same version_tag (revisions must use a new version tag)
    with pytest.raises(FileExistsError):
        record_submission_lock(out_dir=tmp_path / "locks", version_tag="v1", val_a=va, val_b=vb)


def test_validator_rejects_bad_rubric_hash_missing_id_other_reason_and_unicode_offset(tmp_path: Path) -> None:
    run_dir, manifest, texts = _build_24_article_fixture(tmp_path)
    t1 = texts["P01"]
    bad_claim = _make_claim(
        claim_index=1,
        question_group="OTHER_RELEVANT",
        other_reason="",  # missing required reason
        evidence_spans=[{"start": 0, "end": 5, "text": "SAI!!", "supports": ["predicate"]}],  # wrong slice
    )
    del bad_claim["announced_at_text"]  # missing v1.1 field

    rows = _default_24_rows(
        manifest,
        "A",
        {
            "P01": {
                "rubric_version": "v4_open_discovery_rubric_v1.0",  # outdated rubric
                "delivered_text_sha256": "0" * 64,  # wrong hash
                "annotator_id": "B",  # wrong annotator
                "article_status": "CLAIMS_FOUND",
                "article_note": "",
                "claims": [bad_claim],
            },
            "P02": {
                "article_status": "NO_ELIGIBLE_CLAIM",
                "article_note": "",  # missing required reason
                "claims": [],
            },
        },
    )
    rows.pop()  # drop P24 -> missing reading_id
    sub_bad = _write_submission(tmp_path / "bad_a.jsonl", rows)
    res = validate_submission(sub_bad, run_dir, expected_annotator_id="A")
    assert res["valid"] is False
    joined = "\n".join(res["errors"])
    assert "rubric_version" in joined
    assert "delivered_text_sha256" in joined
    assert "annotator_id" in joined
    assert "OTHER_RELEVANT requires non-empty other_relevant_reason" in joined
    assert "missing required rubric v1.1 field announced_at_text" in joined
    assert "slice mismatch" in joined
    assert "Missing 1/24 reading_ids" in joined
    assert len(t1) > 0


# -----------------------------------------------------------------------------
# 2. 1-to-1 Claim Matching Tests (3 Required Edge Cases + Undefined Denominator)
# -----------------------------------------------------------------------------


def test_matcher_case1_same_event_across_two_different_paragraphs() -> None:
    txt = (
        "Đoạn 1: Ngày 10/4, công ty Atlas thông báo bà B dự kiến thay ông A từ tháng 6.\n"
        "Đoạn 3: Trong thông cáo cuối bài, Atlas xác nhận bà B sẽ kế nhiệm ông A từ tháng 6."
    )
    ca = _make_claim(
        claim_index=1,
        question_group="CQ-02",
        predicate_text="dự kiến thay",
        event_stage="ANNOUNCED",
        assertion_status="SPECULATIVE",
        participants=[
            {"role": "incoming_person", "mention_text": "bà B", "identification_status": "NAMED"},
            {"role": "outgoing_person", "mention_text": "ông A", "identification_status": "NAMED"},
            {"role": "organization", "mention_text": "Atlas", "identification_status": "NAMED"},
        ],
        evidence_spans=[_span(txt, "Ngày 10/4, công ty Atlas thông báo bà B dự kiến thay ông A từ tháng 6.", ["predicate"])],
        announced_at_text="Ngày 10/4",
        valid_from_text="từ tháng 6",
        time_precision="MONTH",
    )
    cb = _make_claim(
        claim_index=1,
        question_group="CQ-02",
        predicate_text="sẽ kế nhiệm",
        event_stage="ANNOUNCED",
        assertion_status="SPECULATIVE",
        participants=[
            {"role": "incoming_person", "mention_text": "bà B", "identification_status": "NAMED"},
            {"role": "outgoing_person", "mention_text": "ông A", "identification_status": "NAMED"},
            {"role": "organization", "mention_text": "Atlas", "identification_status": "NAMED"},
        ],
        evidence_spans=[_span(txt, "Atlas xác nhận bà B sẽ kế nhiệm ông A từ tháng 6.", ["predicate"])],
        announced_at_text=None,
        valid_from_text="từ tháng 6",
        time_precision="MONTH",
    )
    res = match_article_claims("P01", [ca], [cb])
    assert res["matcher_version"] == MATCHER_VERSION
    assert res["match_status"] == "RESOLVED"
    assert res["m"] == 1 and res["n_A"] == 1 and res["n_B"] == 1
    assert res["matched_pairs"][0]["span_iou"] == 0.0
    assert "evidence_spans" in res["matched_pairs"][0]["field_disagreements"]
    assert "announced_at_text" in res["matched_pairs"][0]["field_disagreements"]


def test_matcher_case2_two_events_in_same_sentence_matched_cleanly_by_stage() -> None:
    sent = "Atlas ký thỏa thuận mua Mira và hoàn tất thương vụ mua Mira trong quý 2."
    a_signed = _make_claim(
        claim_index=1,
        question_group="CQ-05",
        predicate_text="ký thỏa thuận mua",
        event_stage="SIGNED",
        evidence_spans=[_span(sent, sent, ["predicate", "buyer", "target"])],
    )
    a_done = _make_claim(
        claim_index=2,
        question_group="CQ-05",
        predicate_text="hoàn tất thương vụ mua",
        event_stage="COMPLETED",
        evidence_spans=[_span(sent, sent, ["predicate", "buyer", "target"])],
    )
    b_done = _make_claim(
        claim_index=1,
        question_group="CQ-05",
        predicate_text="hoàn tất thương vụ mua",
        event_stage="COMPLETED",
        evidence_spans=[_span(sent, sent, ["predicate", "buyer", "target"])],
    )
    b_signed = _make_claim(
        claim_index=2,
        question_group="CQ-05",
        predicate_text="ký thỏa thuận mua",
        event_stage="SIGNED",
        evidence_spans=[_span(sent, sent, ["predicate", "buyer", "target"])],
    )

    res = match_article_claims("P01", [a_signed, a_done], [b_done, b_signed])
    assert res["match_status"] == "RESOLVED"
    assert res["m"] == 2
    paired = {(p["claim_index_a"], p["claim_index_b"]) for p in res["matched_pairs"]}
    # SIGNED(1) must pair with SIGNED(2), COMPLETED(2) with COMPLETED(1)
    assert paired == {(1, 2), (2, 1)}
    assert all(p["exact_all_fields"] for p in res["matched_pairs"])


def test_matcher_case2b_signed_vs_completed_on_different_spans_stay_separate() -> None:
    txt = "Tháng 1, Atlas ký thỏa thuận mua Mira.\nTháng 6, thương vụ mua Mira của Atlas hoàn tất."
    ca = _make_claim(
        claim_index=1,
        question_group="CQ-05",
        predicate_text="ký thỏa thuận mua",
        event_stage="SIGNED",
        evidence_spans=[_span(txt, "Tháng 1, Atlas ký thỏa thuận mua Mira.", ["predicate"])],
    )
    cb = _make_claim(
        claim_index=1,
        question_group="CQ-05",
        predicate_text="hoàn tất",
        event_stage="COMPLETED",
        evidence_spans=[_span(txt, "Tháng 6, thương vụ mua Mira của Atlas hoàn tất.", ["predicate"])],
    )
    res = match_article_claims("P01", [ca], [cb])
    assert res["match_status"] == "RESOLVED"
    assert res["m"] == 0 and len(res["unmatched_a"]) == 1 and len(res["unmatched_b"]) == 1


def test_matcher_case3_ambiguous_plausible_matchings_flagged_for_human_review() -> None:
    txt = "Đợt 1: Atlas phát hành bản mẫu sản phẩm Nova.\nĐợt 2: Atlas phát hành bản mẫu sản phẩm Nova."
    parts = [
        {"role": "publisher", "mention_text": "Atlas", "identification_status": "NAMED"},
        {"role": "product", "mention_text": "Nova", "identification_status": "NAMED"},
    ]
    # Two symmetrical mentions where (A1-B1, A2-B2) and (A1-B2, A2-B1) have nearly identical weights
    a1 = _make_claim(
        claim_index=1,
        question_group="CQ-03",
        predicate_text="phát hành bản mẫu",
        event_stage="EFFECTIVE",
        participants=parts,
        evidence_spans=[_span(txt, "Đợt 1: Atlas phát hành bản mẫu sản phẩm Nova.", ["predicate"])],
    )
    a2 = _make_claim(
        claim_index=2,
        question_group="CQ-03",
        predicate_text="phát hành bản mẫu",
        event_stage="EFFECTIVE",
        participants=parts,
        evidence_spans=[_span(txt, "Đợt 2: Atlas phát hành bản mẫu sản phẩm Nova.", ["predicate"])],
    )
    # B cites the full combined text for both claims -> identical score to a1 and a2 -> exact tie!
    b1 = _make_claim(
        claim_index=1,
        question_group="CQ-03",
        predicate_text="phát hành bản mẫu",
        event_stage="EFFECTIVE",
        participants=parts,
        evidence_spans=[_span(txt, txt, ["predicate"])],
    )
    b2 = _make_claim(
        claim_index=2,
        question_group="CQ-03",
        predicate_text="phát hành bản mẫu",
        event_stage="EFFECTIVE",
        participants=parts,
        evidence_spans=[_span(txt, txt, ["predicate"])],
    )

    res = match_article_claims("P01", [a1, a2], [b1, b2])
    assert res["match_status"] == "AMBIGUOUS_MATCH_NEEDS_REVIEW"
    assert res["ambiguous_matching"] is True
    assert res["m"] == 0 and res["m_tentative"] == 2
    assert len(res["competing_matchings"]) == 2


def test_agreement_zero_denominator_returns_undefined_and_emits_tickets(tmp_path: Path) -> None:
    run_dir, manifest, _ = _build_24_article_fixture(tmp_path)
    sub_a = _write_submission(tmp_path / "empty_a.jsonl", _default_24_rows(manifest, "A"))
    sub_b = _write_submission(tmp_path / "empty_b.jsonl", _default_24_rows(manifest, "B"))
    va = validate_submission(sub_a, run_dir, expected_annotator_id="A")
    vb = validate_submission(sub_b, run_dir, expected_annotator_id="B")

    rep, tickets = compute_agreement_and_adjudication(va, vb, manifest)
    assert rep["n_A"] == 0 and rep["n_B"] == 0 and rep["m"] == 0
    assert rep["agreement_2m_over_nA_plus_nB"] == "UNDEFINED"
    assert tickets == []


def test_agreement_and_adjudication_tickets_reference_both_originals(tmp_path: Path) -> None:
    run_dir, manifest, texts = _build_24_article_fixture(tmp_path)
    t1 = texts["P01"]
    s_ceo1 = "Ngày 10/4, công ty Atlas thông báo bà B dự kiến thay ông A từ tháng 6."
    s_ceo3 = "Atlas xác nhận bà B sẽ kế nhiệm ông A từ tháng 6."
    s_acq = "Atlas ký thỏa thuận mua Mira và hoàn tất thương vụ mua Mira ngay cuối quý."
    parts_ceo = [
        {"role": "incoming_person", "mention_text": "bà B", "identification_status": "NAMED"},
        {"role": "outgoing_person", "mention_text": "ông A", "identification_status": "NAMED"},
        {"role": "organization", "mention_text": "Atlas", "identification_status": "NAMED"},
    ]
    a_claims = [
        _make_claim(
            claim_index=1,
            question_group="CQ-02",
            predicate_text="dự kiến thay",
            event_stage="ANNOUNCED",
            assertion_status="SPECULATIVE",
            participants=parts_ceo,
            evidence_spans=[_span(t1, s_ceo1, ["predicate"])],
            announced_at_text="Ngày 10/4",
            valid_from_text="từ tháng 6",
            time_precision="MONTH",
        ),
        _make_claim(
            claim_index=2,
            question_group="CQ-05",
            predicate_text="ký thỏa thuận mua",
            event_stage="SIGNED",
            evidence_spans=[_span(t1, s_acq, ["predicate"])],
        ),
    ]
    b_claims = [
        _make_claim(
            claim_index=1,
            question_group="CQ-02",
            predicate_text="sẽ kế nhiệm",
            event_stage="ANNOUNCED",
            assertion_status="SPECULATIVE",
            participants=parts_ceo,
            evidence_spans=[_span(t1, s_ceo3, ["predicate"])],
            announced_at_text=None,
            valid_from_text="từ tháng 6",
            time_precision="MONTH",
        ),
        _make_claim(
            claim_index=2,
            question_group="CQ-05",
            predicate_text="hoàn tất thương vụ mua",
            event_stage="COMPLETED",
            evidence_spans=[_span(t1, s_acq, ["predicate"])],
        ),
    ]
    # Add an extra unmatched claim for B on P02
    t2 = texts["P02"]
    b_p02 = [
        _make_claim(
            claim_index=1,
            question_group="OTHER_RELEVANT",
            other_reason="Bổ sung lộ trình cập nhật phần mềm.",
            predicate_text="công bố kế hoạch cập nhật",
            event_stage="ANNOUNCED",
            participants=[{"role": "organization", "mention_text": "Công ty công nghệ Việt Nam", "identification_status": "UNNAMED"}],
            evidence_spans=[_span(t2, t2, ["predicate"])],
        )
    ]

    sub_a = _write_submission(
        tmp_path / "a.jsonl",
        _default_24_rows(manifest, "A", {"P01": {"article_status": "CLAIMS_FOUND", "article_note": "", "claims": a_claims}}),
    )
    sub_b = _write_submission(
        tmp_path / "b.jsonl",
        _default_24_rows(
            manifest,
            "B",
            {
                "P01": {"article_status": "CLAIMS_FOUND", "article_note": "", "claims": b_claims},
                "P02": {"article_status": "CLAIMS_FOUND", "article_note": "", "claims": b_p02},
            },
        ),
    )
    va = validate_submission(sub_a, run_dir, expected_annotator_id="A")
    vb = validate_submission(sub_b, run_dir, expected_annotator_id="B")
    assert va["valid"] and vb["valid"]

    rep, tickets = compute_agreement_and_adjudication(va, vb, manifest)
    assert rep["n_A"] == 2 and rep["n_B"] == 3 and rep["m"] == 2
    assert rep["agreement_2m_over_nA_plus_nB"] == pytest.approx(4.0 / 5.0, abs=1e-6)
    assert rep["unmatched_b_count"] == 1
    assert rep["field_disagreement_counts"]["event_stage"] == 1
    assert rep["field_disagreement_counts"]["announced_at_text"] == 1
    assert len(tickets) == 3
    assert all(t["annotator_a_sha256"] == va["submission_sha256"] and t["annotator_b_sha256"] == vb["submission_sha256"] for t in tickets)
    types = {t["item_type"] for t in tickets}
    assert types == {"MATCHED_DISAGREE", "UNMATCHED_B"}


# -----------------------------------------------------------------------------
# 3. Decoupled Horvitz-Thompson Weighted Coverage Tests (Brief §5)
# -----------------------------------------------------------------------------


def test_coverage_brief_section5_hand_calculation_0_60() -> None:
    """Reproduce exact hand-calculated check in Brief §5 line 109: (20+10)/(40+10) = 0.60."""
    manifest = {
        "samples": [
            {"reading_id": "P01", "sample_arm": "DISCOVERY", "story_group_id": "sg_1", "source_id": "tuoitre_congnghe", "window_id": "CW1", "w_i": 20.0},
            {"reading_id": "P02", "sample_arm": "DISCOVERY", "story_group_id": "sg_2", "source_id": "vnexpress_sohoa", "window_id": "CW2", "w_i": 10.0},
        ]
    }
    adjudicated = [
        {
            "reading_id": "P01",
            "article_status": "CLAIMS_FOUND",
            "adjudicated_claims": [
                {"question_group": "CQ-01", "in_primary_denominator": True, "ontology_mapping": "EXACT"},
                {"question_group": "CQ-03", "in_primary_denominator": True, "ontology_mapping": "PARTIAL"},
            ],
        },
        {
            "reading_id": "P02",
            "article_status": "CLAIMS_FOUND",
            "adjudicated_claims": [
                {"question_group": "CQ-05", "in_primary_denominator": True, "ontology_mapping": "EXACT"},
            ],
        },
    ]
    cov = compute_weighted_coverage(manifest, adjudicated)
    assert cov["weighted_numerator_wM"] == 30.0
    assert cov["weighted_denominator_wD"] == 50.0
    assert cov["weighted_coverage"] == pytest.approx(0.60, abs=1e-9)
    assert cov["raw_numerator_M"] == 2 and cov["raw_denominator_D"] == 3
    assert cov["contributing_articles_total"] == 2
    assert cov["contributing_articles_with_D_gt_0"] == 2
    assert cov["weighted_unrepresented_per_article"] == pytest.approx(20.0 / 30.0, abs=1e-6)


def test_coverage_partial_no_eligible_claim_and_other_relevant_separation() -> None:
    manifest = {
        "samples": [
            {"reading_id": "P01", "sample_arm": "DISCOVERY", "story_group_id": "sg_1", "source_id": "tuoitre_congnghe", "window_id": "CW1", "w_i": 20.0},
            {"reading_id": "P02", "sample_arm": "DISCOVERY", "story_group_id": "sg_2", "source_id": "vnexpress_sohoa", "window_id": "CW2", "w_i": 10.0},
            {"reading_id": "P03", "sample_arm": "DISCOVERY", "story_group_id": "sg_3", "source_id": "vnexpress_sohoa", "window_id": "CW3", "w_i": 30.0},
        ]
    }
    adjudicated = [
        {
            "reading_id": "P01",
            "article_status": "CLAIMS_FOUND",
            "adjudicated_claims": [
                {"question_group": "CQ-03", "in_primary_denominator": True, "ontology_mapping": "PARTIAL"},
                {"question_group": "CQ-05", "in_primary_denominator": True, "ontology_mapping": "EXACT"},
                {
                    "question_group": "OTHER_RELEVANT",
                    "other_relevant_reason": "Hợp tác cấp phép dữ liệu huấn luyện",
                    "in_primary_denominator": True,
                    "ontology_mapping": "OUTSIDE",
                },
            ],
        },
        {
            "reading_id": "P02",
            "article_status": "NO_ELIGIBLE_CLAIM",
            "adjudicated_claims": [],
        },
        {
            "reading_id": "P03",
            "article_status": "CLAIMS_FOUND",
            "adjudicated_claims": [
                {
                    "question_group": "OTHER_RELEVANT",
                    "other_relevant_reason": "Công bố quy định pháp lý AI",
                    "in_primary_denominator": True,
                    "ontology_mapping": "OUTSIDE",
                }
            ],
        },
    ]
    cov = compute_weighted_coverage(manifest, adjudicated)
    # Primary D only counts P01's CQ-03 (PARTIAL -> 0 to M) and CQ-05 (EXACT -> 1 to M); OTHER_RELEVANT excluded!
    assert cov["raw_denominator_D"] == 2 and cov["raw_numerator_M"] == 1
    assert cov["weighted_denominator_wD"] == 40.0 and cov["weighted_numerator_wM"] == 20.0
    assert cov["weighted_coverage"] == pytest.approx(0.50, abs=1e-9)
    # Empty NO_ELIGIBLE_CLAIM article P02 and OTHER_RELEVANT-only P03 still contribute w_i to sum_weights = 60.0
    assert cov["sum_weights"] == 60.0
    assert cov["no_eligible_claim_articles"] == 1
    assert cov["contributing_articles_total"] == 3
    assert cov["contributing_articles_with_D_gt_0"] == 1
    assert cov["weighted_unrepresented_per_article"] == pytest.approx(20.0 / 60.0, abs=1e-6)
    assert cov["primary_mapping_breakdown_raw"]["PARTIAL"] == 1
    assert cov["primary_mapping_breakdown_raw"]["EXACT"] == 1
    assert cov["other_relevant_separate"]["raw_claims"] == 2
    assert cov["other_relevant_separate"]["weighted_claims"] == 50.0
    assert cov["other_relevant_separate"]["contributing_articles"] == 2


def test_coverage_all_D_zero_returns_undefined() -> None:
    manifest = {
        "samples": [
            {"reading_id": "P01", "sample_arm": "DISCOVERY", "story_group_id": "sg_1", "source_id": "tuoitre_congnghe", "window_id": "CW1", "w_i": 69.5},
            {"reading_id": "P02", "sample_arm": "DISCOVERY", "story_group_id": "sg_2", "source_id": "vnexpress_sohoa", "window_id": "CW2", "w_i": 69.0},
        ]
    }
    adjudicated = [
        {"reading_id": "P01", "article_status": "NO_ELIGIBLE_CLAIM", "adjudicated_claims": []},
        {
            "reading_id": "P02",
            "article_status": "CLAIMS_FOUND",
            "adjudicated_claims": [
                {"question_group": "OTHER_RELEVANT", "other_relevant_reason": "Ngoài CQ-01..06", "ontology_mapping": "OUTSIDE"}
            ],
        },
    ]
    cov = compute_weighted_coverage(manifest, adjudicated)
    assert cov["raw_denominator_D"] == 0
    assert cov["weighted_denominator_wD"] == 0.0
    assert cov["weighted_coverage"] == "UNDEFINED"
    assert cov["raw_coverage"] == "UNDEFINED"
    assert cov["weighted_unrepresented_per_article"] == 0.0
    assert cov["contributing_articles_total"] == 2
    assert cov["contributing_articles_with_D_gt_0"] == 0
    assert cov["other_relevant_separate"]["raw_claims"] == 1
