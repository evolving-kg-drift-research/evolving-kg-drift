from __future__ import annotations

from pathlib import Path
import random

import pandas as pd
import pytest

from scripts.v4_build_story_groups import (
    _count_nh_matrix,
    build_story_groups_from_records,
    extract_vnexpress_title,
    normalize_article_url,
)


def _make_rec(
    sv_id: str,
    raw_sha: str,
    *,
    source_id: str = "vnexpress_sohoa",
    url: str | None = None,
    text_sha: str | None = None,
    cluster_id: str | None = None,
    pub_at: str | None = "2025-10-10T08:00:00+07:00",
    obs_at: str | None = "2025-10-10T01:30:00+00:00",
    title: str = "Tiêu đề bài báo mẫu thử nghiệm công nghệ",
    body: str = "Nội dung bài báo mặc định về công nghệ trí tuệ nhân tạo tại Việt Nam và thế giới trong năm nay.",
    readable_body: bool = True,
    pass_keyword_filter: bool = True,
    filter_reason_code: str = "PASS",
    is_x1_dev: bool = False,
    is_x1_gold: bool = False,
    is_x1_locked: bool = False,
    cluster_overlaps_x1: bool = False,
) -> dict[str, object]:
    tsha = text_sha or (raw_sha[:64] if len(raw_sha) == 64 else f"{sv_id}_{raw_sha}".ljust(64, "0")[:64])
    cid = cluster_id or f"v2c_{sv_id}"
    pub_month = pub_at[:7] if pub_at else "UNKNOWN_PUBLISHED_AT"
    return {
        "source_version_id": sv_id,
        "raw_blob_sha256": raw_sha.ljust(64, "a")[:64],
        "source_id": source_id,
        "canonical_or_final_url": url or f"https://vnexpress.net/bai-viet-{sv_id}-4900001.html",
        "readable_body": readable_body,
        "pass_keyword_filter": pass_keyword_filter,
        "filter_reason_code": filter_reason_code,
        "v2_text_sha256": tsha,
        "v2_exact_cluster_id": cid,
        "published_at_utc": pub_at,
        "published_month_vn": pub_month,
        "evidence_observed_at_utc": obs_at,
        "evidence_observed_basis": "wayback_archive_datetime" if obs_at else None,
        "is_x1_dev": is_x1_dev,
        "is_x1_gold": is_x1_gold,
        "is_x1_locked": is_x1_locked,
        "cluster_overlaps_x1": cluster_overlaps_x1,
        "title": title,
        "body": body,
    }


def test_url_normalization_strips_wayback_and_tracking() -> None:
    url_vne = (
        "https://web.archive.org/web/20260719214327id_/"
        "http://m.vnexpress.net/nguoi-dung-openai-5097671.html?utm_source=fb&fbclid=xyz#box_comment"
    )
    canon_vne, pid_vne = normalize_article_url(url_vne, "vnexpress_sohoa")
    assert canon_vne == "https://vnexpress.net/nguoi-dung-openai-5097671.html"
    assert pid_vne == "vnexpress_sohoa:5097671"

    url_tt = "https://amp.tuoitre.vn/ra-mat-mo-hinh-ai-moi-20251015091234567.htm/?zarsrc=30&keep=1"
    canon_tt, pid_tt = normalize_article_url(url_tt, "tuoitre_congnghe")
    assert canon_tt == "https://tuoitre.vn/ra-mat-mo-hinh-ai-moi-20251015091234567.htm?keep=1"
    assert pid_tt == "tuoitre_congnghe:20251015091234567"


def test_extract_vnexpress_title_handles_missing_h1_and_suffix() -> None:
    html_h1 = '<html><body><h1 class="title-detail"> OpenAI   cập nhật GPT-5 </h1></body></html>'
    assert extract_vnexpress_title(html_h1) == "OpenAI cập nhật GPT-5"

    html_og = (
        '<html><head><meta property="og:title" '
        'content="MoMo dùng AI quét giao dịch - Báo VnExpress - Báo VnExpress "></head><body></body></html>'
    )
    assert extract_vnexpress_title(html_og) == "MoMo dùng AI quét giao dịch"


def test_same_publisher_article_id_merges_revisions_across_months_and_timezone_tiebreak() -> None:
    # Two revisions of the SAME article ID > 60 days apart (different slugs & text hashes)
    # Also test timezone-aware tie-break: 2025-10-02T01:00:00+07:00 == 2025-10-01T18:00:00+00:00 (EARLIER than 19:00Z)
    r_later_utc = _make_rec(
        "sv_b",
        "b" * 64,
        url="https://vnexpress.net/slug-moi-sau-sua-4862431.html",
        text_sha="2" * 64,
        pub_at="2025-12-20T09:00:00+07:00",
        obs_at="2025-10-01T19:00:00+00:00",
        body="Phiên bản bài viết đã chỉnh sửa nội dung sau hai tháng với nhiều chi tiết kỹ thuật mới.",
    )
    r_earlier_vn = _make_rec(
        "sv_c",
        "c" * 64,
        url="https://vnexpress.net/slug-cu-4862431.html",
        text_sha="1" * 64,
        pub_at="2025-10-02T01:00:00+07:00",
        obs_at="2025-10-02T01:00:00+07:00",
        body="Phiên bản bài viết gốc công bố vào đầu tháng mười tại Việt Nam.",
    )
    # Tie on obs_at -> lexicographically smaller source_version_id wins
    r_tie = _make_rec(
        "sv_a",
        "a" * 64,
        url="https://vnexpress.net/slug-cu-4862431.html",
        text_sha="1" * 64,
        pub_at="2025-10-02T01:00:00+07:00",
        obs_at="2025-10-01T18:00:00+00:00",
        body="Phiên bản bài viết gốc công bố vào đầu tháng mười tại Việt Nam.",
    )
    res = build_story_groups_from_records([r_later_utc, r_earlier_vn, r_tie])
    assert len(res["story_group_rows"]) == 1
    grp = res["story_group_rows"][0]
    assert grp["group_size"] == 3
    assert grp["distinct_text_count"] == 2
    assert grp["representative_source_version_id"] == "sv_a"
    assert "PUBLISHER_ARTICLE_ID_MATCH" in grp["merge_reason"]
    assert grp["eligible"] is True


def test_cross_source_reprint_auto_merges_and_distinct_events_stay_separate() -> None:
    shared_body = (
        "Sáng ngày 15 tháng 10 tập đoàn công nghệ OpenAI chính thức công bố phiên bản mô hình ngôn ngữ lớn mới "
        "hỗ trợ lập trình viên giảm mạnh độ trễ khi xử lý dữ liệu đa phương thức trên nền tảng đám mây toàn cầu "
        "đồng thời ngừng hỗ trợ phiên bản cũ trong hệ thống dịch vụ API doanh nghiệp kể từ cuối quý tư năm nay."
    )
    reprint_vne = _make_rec(
        "sv_vne",
        "1" * 64,
        source_id="vnexpress_sohoa",
        url="https://vnexpress.net/openai-cong-bo-mo-hinh-4990001.html",
        text_sha="1" * 64,
        pub_at="2025-10-15T10:00:00+07:00",
        obs_at="2025-10-15T03:00:00+00:00",
        title="OpenAI công bố mô hình mới hỗ trợ lập trình viên",
        body=shared_body,
    )
    reprint_tt = _make_rec(
        "sv_tt",
        "2" * 64,
        source_id="tuoitre_congnghe",
        url="https://tuoitre.vn/openai-cong-bo-mo-hinh-20251016100000001.htm",
        text_sha="2" * 64,
        pub_at="2025-10-16T08:00:00+07:00",
        obs_at="2025-10-16T01:00:00+00:00",
        title="OpenAI công bố mô hình mới hỗ trợ lập trình viên",
        body="TTXVN - " + shared_body + "\nTheo Tuổi Trẻ",
    )
    unrelated_same_entity = _make_rec(
        "sv_other",
        "3" * 64,
        source_id="vnexpress_sohoa",
        url="https://vnexpress.net/openai-hop-tac-vien-nghien-cuu-4990999.html",
        text_sha="3" * 64,
        pub_at="2025-10-17T09:00:00+07:00",
        obs_at="2025-10-17T02:00:00+00:00",
        title="OpenAI mở trung tâm hợp tác nghiên cứu giáo dục tại châu Á",
        body=(
            "Tại hội nghị giáo dục quốc tế ở Singapore lãnh đạo OpenAI đã ký biên bản ghi nhớ với mười trường đại học "
            "nhằm tài trợ học bổng cho sinh viên ngành khoa học máy tính và bảo mật thông tin mạng trong giai đoạn tới."
        ),
    )

    res = build_story_groups_from_records([reprint_vne, reprint_tt, unrelated_same_entity])
    assert len(res["story_group_rows"]) == 2
    by_rep = {g["representative_source_version_id"]: g for g in res["story_group_rows"]}
    cross_grp = by_rep["sv_vne"]
    assert cross_grp["group_size"] == 2
    assert cross_grp["is_cross_source_group"] is True
    assert cross_grp["eligible"] is True
    assert by_rep["sv_other"]["group_size"] == 1

    # Count N_h once per group
    nh, _, _, _ = _count_nh_matrix(pd.DataFrame(res["story_group_rows"]))
    assert nh["vnexpress_sohoa"]["CW2"] == 2
    assert nh["tuoitre_congnghe"]["CW2"] == 0


def test_x1_direct_suspect_and_out_of_filter_isolation() -> None:
    base_tokens = [f"từ{i}" for i in range(40)]
    x1_body = " ".join(base_tokens)
    # Gray-zone overlap: keep ~24 of 40 tokens + replace tail so body_j5 falls cleanly in [0.35, 0.70)
    susp_body = " ".join(base_tokens[:32] + [f"khác{i}" for i in range(8)])

    # Case A: X1 blob OUTSIDE keyword filter (NO_DOMAIN_KEYWORD) shares article URL/ID with an in-filter blob
    x1_out_filter = _make_rec(
        "sv_x1_out",
        "4" * 64,
        url="https://vnexpress.net/bai-x1-dac-biet-4950100.html",
        text_sha="4" * 64,
        readable_body=True,
        pass_keyword_filter=False,
        filter_reason_code="NO_DOMAIN_KEYWORD",
        is_x1_gold=True,
        is_x1_locked=True,
        title="Bài X1 ngoài từ khóa nhưng vẫn khóa",
        body="Nội dung gốc trước khi chỉnh sửa.",
    )
    in_filter_same_article = _make_rec(
        "sv_v4_same_x1",
        "5" * 64,
        url="https://vnexpress.net/bai-x1-dac-biet-4950100.html",
        text_sha="5" * 64,
        title="Bài cập nhật cùng mã X1",
        body="Nội dung cập nhật có nhắc tới AI và máy học.",
    )
    # Case B: X1 in-filter + non-X1 gray-zone suspect pair -> non-X1 locked with X1_SUSPECT_OVERLAP
    x1_in_filter = _make_rec(
        "sv_x1_in",
        "6" * 64,
        url="https://vnexpress.net/tin-x1-4950200.html",
        text_sha="6" * 64,
        is_x1_dev=True,
        is_x1_locked=True,
        title="Microsoft ra mắt trợ lý AI doanh nghiệp tại hội nghị",
        body=x1_body,
    )
    non_x1_suspect = _make_rec(
        "sv_non_x1_susp",
        "7" * 64,
        source_id="tuoitre_congnghe",
        url="https://tuoitre.vn/tin-tuong-tu-20251011090000001.htm",
        text_sha="7" * 64,
        pub_at="2025-10-11T09:00:00+07:00",
        obs_at="2025-10-11T02:00:00+00:00",
        title="Microsoft giới thiệu công cụ doanh nghiệp mới",
        body=susp_body,
    )

    res = build_story_groups_from_records([x1_out_filter, in_filter_same_article, x1_in_filter, non_x1_suspect])
    by_rep = {g["representative_source_version_id"]: g for g in res["story_group_rows"]}

    assert by_rep["sv_v4_same_x1"]["split_partition"] == "X1_PILOT"
    assert by_rep["sv_v4_same_x1"]["reason_code"] == "X1_GROUP_OVERLAP"
    assert by_rep["sv_v4_same_x1"]["eligible"] is False

    assert by_rep["sv_non_x1_susp"]["split_partition"] == "PENDING_REVIEW_X1_SUSPECT"
    assert by_rep["sv_non_x1_susp"]["reason_code"] == "X1_SUSPECT_OVERLAP"
    assert by_rep["sv_non_x1_susp"]["eligible"] is False
    assert res["x1_suspect_pair_count"] == 1
    assert res["suspect_rows"][0]["involves_x1"] is True


def test_review_decisions_separate_unlocks_and_conflict_blocks(tmp_path: Path) -> None:
    base = [f"token{i}" for i in range(40)]
    r_a = _make_rec(
        "sv_a",
        "1" * 64,
        text_sha="1" * 64,
        url="https://vnexpress.net/a-4951001.html",
        is_x1_gold=True,
        is_x1_locked=True,
        title="Sự kiện A",
        body=" ".join(base),
    )
    r_b = _make_rec(
        "sv_b",
        "2" * 64,
        source_id="tuoitre_congnghe",
        text_sha="2" * 64,
        url="https://tuoitre.vn/b-20251011090000001.htm",
        title="Sự kiện B",
        body=" ".join(base[:32] + [f"b{i}" for i in range(8)]),
    )
    r_c = _make_rec(
        "sv_c",
        "3" * 64,
        source_id="vnexpress_sohoa",
        text_sha="3" * 64,
        url="https://vnexpress.net/c-4951003.html",
        title="Sự kiện C",
        body=" ".join(base[:28] + [f"b{i}" for i in range(8)] + [f"c{i}" for i in range(4)]),
    )

    initial = build_story_groups_from_records([r_a, r_b, r_c])
    pairs = {(r["left_cluster_id"], r["right_cluster_id"]): r["pair_id"] for r in initial["suspect_rows"]}
    pid_ab = pairs[("v2c_sv_a", "v2c_sv_b")]

    # 1) SEPARATE unlocks non-X1 suspect sv_b into eligible
    sep_csv = tmp_path / "sep.csv"
    pd.DataFrame([{"pair_id": pid_ab, "review_decision": "SEPARATE", "review_note": "khác sự kiện"}]).to_csv(
        sep_csv, index=False
    )
    after_sep = build_story_groups_from_records([r_a, r_b, r_c], review_decisions_path=sep_csv)
    by_rep = {g["representative_source_version_id"]: g for g in after_sep["story_group_rows"]}
    assert by_rep["sv_b"]["eligible"] is True
    assert after_sep["conflict_pairs"] == []

    # 2) Contradictory review: SEPARATE(A, B) while MERGE(A, C) and MERGE(B, C) link A and B indirectly
    pid_ac = pairs[("v2c_sv_a", "v2c_sv_c")]
    pid_bc = pairs[("v2c_sv_b", "v2c_sv_c")]
    conflict_csv = tmp_path / "conflict.csv"
    pd.DataFrame(
        [
            {"pair_id": pid_ab, "review_decision": "SEPARATE", "review_note": "khác"},
            {"pair_id": pid_ac, "review_decision": "MERGE", "review_note": "trùng"},
            {"pair_id": pid_bc, "review_decision": "MERGE", "review_note": "trùng"},
        ]
    ).to_csv(conflict_csv, index=False)
    after_conflict = build_story_groups_from_records([r_a, r_b, r_c], review_decisions_path=conflict_csv)
    assert len(after_conflict["conflict_pairs"]) == 1
    assert after_conflict["conflict_pairs"][0]["pair_id"] == pid_ab

    # 3) Unknown pair_id fails closed
    bad_csv = tmp_path / "bad.csv"
    pd.DataFrame([{"pair_id": "pair_nonexistent", "review_decision": "MERGE"}]).to_csv(bad_csv, index=False)
    with pytest.raises(ValueError, match="Unknown pair_id"):
        build_story_groups_from_records([r_a, r_b, r_c], review_decisions_path=bad_csv)


def test_deterministic_story_group_ids_under_input_shuffle() -> None:
    records = [
        _make_rec("sv_1", "1" * 64, url="https://vnexpress.net/a-4900001.html", text_sha="1" * 64),
        _make_rec("sv_2", "2" * 64, url="https://vnexpress.net/a-sua-4900001.html", text_sha="2" * 64),
        _make_rec("sv_3", "3" * 64, url="https://vnexpress.net/b-4900002.html", text_sha="3" * 64, body="Hoàn toàn khác về viễn thông 6G."),
    ]
    r1 = build_story_groups_from_records(records)
    shuffled = list(records)
    random.Random(20261124).shuffle(shuffled)
    r2 = build_story_groups_from_records(shuffled)

    assert r1["story_group_rows"] == r2["story_group_rows"]
    assert r1["suspect_rows"] == r2["suspect_rows"]


def test_missing_time_and_outside_window_excluded_with_explicit_reason() -> None:
    r_no_obs = _make_rec("sv_no_obs", "1" * 64, obs_at=None, url="https://vnexpress.net/no-obs-4900101.html")
    r_outside = _make_rec("sv_out", "2" * 64, pub_at="2024-12-01T09:00:00+07:00", url="https://vnexpress.net/out-4900102.html")
    res = build_story_groups_from_records([r_no_obs, r_outside])
    by_rep = {g["representative_source_version_id"]: g for g in res["story_group_rows"]}
    assert by_rep["sv_no_obs"]["eligible"] is False
    assert by_rep["sv_no_obs"]["reason_code"] == "NO_EVIDENCE_TIME_SOURCE"
    assert by_rep["sv_out"]["eligible"] is False
    assert by_rep["sv_out"]["reason_code"] == "OUTSIDE_COMMON_WINDOWS"
