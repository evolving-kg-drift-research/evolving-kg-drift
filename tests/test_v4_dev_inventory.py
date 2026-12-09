from __future__ import annotations

import pandas as pd

from scripts.v4_dev_inventory import (
    STATUS_MISSING_END,
    STATUS_MISSING_START,
    STATUS_UNRESOLVED,
    STATUS_VERIFIED,
    build_source_coverage_monthly,
    evaluate_24_group_feasibility,
    extract_lifecycle_candidates_from_text,
    resolve_candidate_statuses,
)


def test_build_source_coverage_monthly_separates_axes_and_x1() -> None:
    df = pd.DataFrame(
        [
            {
                "raw_blob_sha256": "a" * 64,
                "source_id": "tuoitre_congnghe",
                "published_month_vn": "2025-10",
                "readable_body": True,
                "has_published_at": True,
                "has_evidence_observed_at": True,
                "pass_keyword_filter": True,
                "v31_filter_decision": "exclude",
                "v31_exact_cluster_id": "teaser_cluster_1",
                "v2_exact_cluster_id": "v2c_1",
                "is_x1_locked": False,
                "cluster_overlaps_x1": False,
                "r02_modified_gt_1h": False,
                "filter_reason_code": "PASS",
            },
            {
                "raw_blob_sha256": "b" * 64,
                "source_id": "tuoitre_congnghe",
                "published_month_vn": "2025-10",
                "readable_body": True,
                "has_published_at": True,
                "has_evidence_observed_at": True,
                "pass_keyword_filter": True,
                "v31_filter_decision": "exclude",
                "v31_exact_cluster_id": "teaser_cluster_1",
                "v2_exact_cluster_id": "v2c_2",
                "is_x1_locked": True,
                "cluster_overlaps_x1": True,
                "r02_modified_gt_1h": True,
                "filter_reason_code": "PASS",
            },
            {
                "raw_blob_sha256": "c" * 64,
                "source_id": "tuoitre_congnghe",
                "published_month_vn": "2025-10",
                "readable_body": True,
                "has_published_at": True,
                "has_evidence_observed_at": True,
                "pass_keyword_filter": False,
                "v31_filter_decision": "exclude",
                "v31_exact_cluster_id": "teaser_cluster_2",
                "v2_exact_cluster_id": "v2c_3",
                "is_x1_locked": False,
                "cluster_overlaps_x1": False,
                "r02_modified_gt_1h": False,
                "filter_reason_code": "NO_DOMAIN_KEYWORD",
            },
        ]
    )
    monthly = build_source_coverage_monthly(df)
    assert len(monthly) == 1
    row = monthly.iloc[0]
    assert row["raw_blobs"] == 3
    assert row["pass_keyword_filter"] == 2
    assert row["distinct_v31_exact_cluster_id_all"] == 2
    assert row["distinct_v2_clusters_all_readable"] == 3
    assert row["distinct_v2_clusters_eligible"] == 2
    assert row["eligible_non_x1_v2_clusters"] == 1
    assert row["verified_story_groups"] == 0
    assert row["r02_modified_gt_1h_count"] == 1
    assert '"NO_DOMAIN_KEYWORD": 1' in row["exclusions_by_reason_json"]


def test_lifecycle_same_scope_swap_counts_once_and_rejects_cross_scope() -> None:
    text_open = "Microsoft chính thức phát hành Windows 10 cho người dùng cá nhân với hỗ trợ tiêu chuẩn."
    text_close = "Microsoft thông báo ngừng hỗ trợ tiêu chuẩn đối với Windows 10 từ tháng 10."
    text_spec = "Intel dự kiến bổ nhiệm CEO mới trong quý tới nếu hội đồng phê duyệt."
    text_no_time = "OpenAI bổ nhiệm CEO mới để điều hành tổ chức."

    rows = []
    rows.extend(
        extract_lifecycle_candidates_from_text(
            text_open,
            source_id="vnexpress_sohoa",
            source_version_id="sv_1",
            raw_blob_sha256="1" * 64,
            exact_cluster_id="c1",
            period="2025-05",
            published_at="2025-05-01T10:00:00+07:00",
            evidence_observed_at="2025-05-01T03:00:00+00:00",
            evidence_observed_basis="publisher_declared_published_at",
            is_x1_locked=False,
        )
    )
    rows.extend(
        extract_lifecycle_candidates_from_text(
            text_close,
            source_id="tuoitre_congnghe",
            source_version_id="sv_2",
            raw_blob_sha256="2" * 64,
            exact_cluster_id="c2",
            period="2025-10",
            published_at="2025-10-14T10:00:00+07:00",
            evidence_observed_at="2025-10-14T03:00:00+00:00",
            evidence_observed_basis="publisher_declared_published_at",
            is_x1_locked=False,
        )
    )
    # Second article repeating same close should NOT double-count state_swap
    rows.extend(
        extract_lifecycle_candidates_from_text(
            text_close,
            source_id="vnexpress_sohoa",
            source_version_id="sv_3",
            raw_blob_sha256="3" * 64,
            exact_cluster_id="c3",
            period="2025-10",
            published_at="2025-10-15T10:00:00+07:00",
            evidence_observed_at="2025-10-15T03:00:00+00:00",
            evidence_observed_basis="publisher_declared_published_at",
            is_x1_locked=False,
        )
    )
    # Speculative cue -> chưa phân giải
    rows.extend(
        extract_lifecycle_candidates_from_text(
            text_spec,
            source_id="vnexpress_sohoa",
            source_version_id="sv_4",
            raw_blob_sha256="4" * 64,
            exact_cluster_id="c4",
            period="2025-06",
            published_at="2025-06-01T10:00:00+07:00",
            evidence_observed_at="2025-06-01T03:00:00+00:00",
            evidence_observed_basis="publisher_declared_published_at",
            is_x1_locked=False,
        )
    )
    # Missing evidence_observed_at -> chưa phân giải
    rows.extend(
        extract_lifecycle_candidates_from_text(
            text_no_time,
            source_id="vnexpress_sohoa",
            source_version_id="sv_5",
            raw_blob_sha256="5" * 64,
            exact_cluster_id="c5",
            period="UNKNOWN_PUBLISHED_AT",
            published_at=None,
            evidence_observed_at=None,
            evidence_observed_basis=None,
            is_x1_locked=False,
        )
    )

    resolved, episodes = resolve_candidate_statuses(rows)
    by_subj = {(e["product_line_or_subject"], e["state_scope"]): e for e in episodes}
    win_ep = by_subj[("Windows 10", "standard_support")]
    assert win_ep["episode_status"] == STATUS_VERIFIED
    assert win_ep["state_swap_count"] == 1
    assert win_ep["n_candidate_rows"] == 3

    assert by_subj[("Intel", "ceo_role")]["episode_status"] == STATUS_UNRESOLVED
    assert by_subj[("OpenAI", "ceo_role")]["episode_status"] == STATUS_UNRESOLVED

    # Cross-scope check: start in standard_support + end in esu_or_extended_support must stay missing_end / missing_start
    cross_rows = []
    cross_rows.extend(
        extract_lifecycle_candidates_from_text(
            "Ubuntu chính thức hỗ trợ tiêu chuẩn phiên bản 20.04 LTS.",
            source_id="vnexpress_sohoa",
            source_version_id="sv_6",
            raw_blob_sha256="6" * 64,
            exact_cluster_id="c6",
            period="2025-04",
            published_at="2025-04-01T00:00:00+07:00",
            evidence_observed_at="2025-04-01T00:00:00+00:00",
            evidence_observed_basis="wayback_archive_datetime",
            is_x1_locked=False,
        )
    )
    cross_rows.extend(
        extract_lifecycle_candidates_from_text(
            "Ubuntu ngừng cung cấp gói hỗ trợ mở rộng ESU cho bản cũ.",
            source_id="tuoitre_congnghe",
            source_version_id="sv_7",
            raw_blob_sha256="7" * 64,
            exact_cluster_id="c7",
            period="2026-04",
            published_at="2026-04-01T00:00:00+07:00",
            evidence_observed_at="2026-04-01T00:00:00+00:00",
            evidence_observed_basis="publisher_declared_published_at",
            is_x1_locked=False,
        )
    )
    _, cross_eps = resolve_candidate_statuses(cross_rows)
    cross_map = {(e["product_line_or_subject"], e["state_scope"]): e for e in cross_eps}
    assert cross_map[("Ubuntu", "standard_support")]["episode_status"] == STATUS_MISSING_END
    assert cross_map[("Ubuntu", "esu_or_extended_support")]["episode_status"] == STATUS_MISSING_START
    assert sum(e["state_swap_count"] for e in cross_eps) == 0


def test_leadership_noise_and_question_speculative_cues() -> None:
    noise_rows = extract_lifecycle_candidates_from_text(
        "CEO OpenAI Sam Altman cho biết AI sẽ thay thế con người trong nhiều công việc.",
        source_id="vnexpress_sohoa",
        source_version_id="sv_8",
        raw_blob_sha256="8" * 64,
        exact_cluster_id="c8",
        period="2025-07",
        published_at="2025-07-01T10:00:00+07:00",
        evidence_observed_at="2025-07-01T03:00:00+00:00",
        evidence_observed_basis="publisher_declared_published_at",
        is_x1_locked=False,
    )
    assert noise_rows == []

    # Regression: false-positive cues from real Stage 4.4 articles must NOT trigger verified swaps
    fp_texts = [
        "CEO Microsoft: AI đảm nhiệm 30% việc viết mã lập trình.",
        "Tuy nhiên, nhóm quyết định Murati sẽ nói với Microsoft trước khi tin tức sa thải CEO được đăng trên trang web của OpenAI.",
        "Irregular thành lập năm 2023 bởi Dan Lahav, hiện giữ chức CEO; cùng cựu nhân viên Google Omer Nevo.",
        "Người dùng Trung Quốc đã chờ đợi một sản phẩm kế nhiệm từ DeepSeek với sự hồi hộp.",
        "Bản cập nhật có dung lượng khoảng 19,51 GB khi nâng cấp từ iOS 26 trên iPhone 17.",
        "Điểm đáng chú ý là ChatGPT không mặc định tự gửi tin nhắn vừa soạn.",
        "Hồi tháng 2, xAI ra mắt mô hình Grok-3 để cạnh tranh với DeepSeek và OpenAI.",
    ]
    for idx, txt in enumerate(fp_texts):
        extracted = extract_lifecycle_candidates_from_text(
            txt,
            source_id="vnexpress_sohoa",
            source_version_id=f"sv_fp_{idx}",
            raw_blob_sha256=f"{idx:064d}",
            exact_cluster_id=f"c_fp_{idx}",
            period="2025-07",
            published_at="2025-07-01T10:00:00+07:00",
            evidence_observed_at="2025-07-01T03:00:00+00:00",
            evidence_observed_basis="publisher_declared_published_at",
            is_x1_locked=False,
        )
        assert all(r["evidence_role"] != "both_open_close" for r in extracted), f"Unexpected swap in: {txt}"
        if idx in {0, 2, 4, 5}:
            assert extracted == [], f"Unexpected candidate in: {txt} -> {extracted}"
        if idx == 1:
            assert all(r["product_line_or_subject"] != "Microsoft" for r in extracted)
        if idx == 6:
            assert all(r["product_line_or_subject"] != "DeepSeek" for r in extracted)

    # Genuine same-sentence replacement with predecessor must still be captured as both_open_close
    intel_rows = extract_lifecycle_candidates_from_text(
        "Intel bổ nhiệm ông Tan vào vị trí CEO từ tháng 3 thay cho người tiền nhiệm Pat Gelsinger.",
        source_id="vnexpress_sohoa",
        source_version_id="sv_intel",
        raw_blob_sha256="a" * 64,
        exact_cluster_id="c_intel",
        period="2025-07",
        published_at="2025-07-01T10:00:00+07:00",
        evidence_observed_at="2025-07-01T03:00:00+00:00",
        evidence_observed_basis="publisher_declared_published_at",
        is_x1_locked=False,
    )
    assert len(intel_rows) == 1
    assert intel_rows[0]["product_line_or_subject"] == "Intel"
    assert intel_rows[0]["evidence_role"] == "both_open_close"

    q_rows = extract_lifecycle_candidates_from_text(
        "Apple sẽ ra mắt gì trước khi Tim Cook rời ghế CEO?",
        source_id="tuoitre_congnghe",
        source_version_id="sv_9",
        raw_blob_sha256="9" * 64,
        exact_cluster_id="c9",
        period="2026-06",
        published_at="2026-06-01T10:00:00+07:00",
        evidence_observed_at="2026-06-01T03:00:00+00:00",
        evidence_observed_basis="publisher_declared_published_at",
        is_x1_locked=False,
    )
    assert len(q_rows) == 1
    resolved_q, _ = resolve_candidate_statuses(q_rows)
    assert resolved_q[0]["status"] == STATUS_UNRESOLVED


def test_evaluate_24_group_feasibility_detects_shortfall_and_pass() -> None:
    rows = []
    months = ["2025-04", "2025-10", "2026-04"]
    for src in ("tuoitre_congnghe", "vnexpress_sohoa"):
        for m in months:
            count = 3 if (src == "tuoitre_congnghe" and m == "2025-04") else 5
            for i in range(count):
                rows.append(
                    {
                        "source_id": src,
                        "published_month_vn": m,
                        "pass_keyword_filter": True,
                        "cluster_overlaps_x1": False,
                        "v2_exact_cluster_id": f"{src}_{m}_{i}",
                    }
                )
    res_fail = evaluate_24_group_feasibility(pd.DataFrame(rows))
    assert res_fail["policy_6m_windows"]["all_strata_ge_4"] is False
    assert res_fail["policy_6m_windows"]["min_cell"] == 3

    rows.append(
        {
            "source_id": "tuoitre_congnghe",
            "published_month_vn": "2025-04",
            "pass_keyword_filter": True,
            "cluster_overlaps_x1": False,
            "v2_exact_cluster_id": "tuoitre_congnghe_2025-04_extra",
        }
    )
    res_pass = evaluate_24_group_feasibility(pd.DataFrame(rows))
    assert res_pass["policy_6m_windows"]["all_strata_ge_4"] is True
    assert res_pass["policy_6m_windows"]["min_cell"] == 4
