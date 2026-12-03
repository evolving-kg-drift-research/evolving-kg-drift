# M1-S46-PARSER-V3-INTEGRATION-01 — Tích hợp `tuoitre_parser_v3` vào `inventory.py` và kiểm thử xuyên pipeline

Ngày: 2026-12-03 (Asia/Bangkok). `network_requests: 0`. Chưa chạy lại Stage 4.4/4.5 hay Stage 4.6 production, không sửa artifact lịch sử.

## 1. Thay đổi mã & kiểm thử tích hợp

- **[`src/kg_pipeline/inventory.py`](../../../src/kg_pipeline/inventory.py):** Tích hợp `tuoitre_parser_v3` vào `_extract_tuoitre_for_inventory(..., parser_version=...)`, giữ mặc định `tuoitre_parser_v2` nguyên vẹn cho tái lập lịch sử. Khi dùng `tuoitre_parser_v3`, chỉ giải phóng `UNVERIFIED_ARTICLE_REGION_HOLD` (thay bằng `VERIFIED_EMAGAZINE_REGION`) nếu khớp bố cục `div.detail-content.contentOuter.sp-detail-content` và `article_region_verified=True`; vẫn giữ `MISSING_TITLE`/`MISSING_SAPO` minh bạch. Vùng rỗng hoặc bố cục không xác định vẫn bị giữ `UNVERIFIED_ARTICLE_REGION_HOLD`.
- **[`tests/kg_pipeline/test_tuoitre_parser_v3_and_calibration.py`](../../../tests/kg_pipeline/test_tuoitre_parser_v3_and_calibration.py):** Bổ sung kiểm thử tích hợp xuyên pipeline (`raw HTML → _extract_tuoitre_for_inventory → Stage 4.6 evaluate`):
  - Đường `v2` lịch sử giữ `UNVERIFIED_ARTICLE_REGION_HOLD`.
  - Đường `v3` trên longform hợp lệ chuyển sang chờ review nội dung (`filter_decision=None`, **không tự `INCLUDE`**), chỉ `INCLUDE` khi có content review hợp lệ.
  - Bố cục không xác định hoặc vùng rỗng vẫn bị chặn.
  - Kết quả: **`5 passed`**, **`ruff check --no-cache .`: All checks passed!**.

## 2. Đính chính phạm vi tác động & ánh xạ định danh

- **Phạm vi đã chứng minh:** Văn bản và `body_text_sha256` không đổi trên phép đối chiếu 1.529 membership Tuổi Trẻ (`text_hash_changed_count = 0`, `4` bài khớp `sp-detail-content`); ảnh hưởng tới `body_variant_id`, `membership_id`, cụm exact, near-duplicate và lineage **chưa được nghiệm thu qua pipeline Stage 4.4/4.5 tích hợp** vì đổi `parser_version` trong `inventory.py` sẽ sinh `body_variant_id` phiên bản mới ngay cả khi văn bản giống hệt.
- **Yêu cầu khi chạy lại upstream (đợt sau, khi được duyệt):** Phải chạy Stage 4.4 rồi Stage 4.5 theo từng stage trong child run mới, xuất bảng ánh xạ `old_body_variant_id -> new_body_variant_id`, kiểm FK và đối chiếu cụm/lineage đầy đủ; không ép giữ ID cũ và không sửa artifact lịch sử.
- **Đề xuất `text_primary_scope_v1`:** Tiếp tục giữ trạng thái `PROPOSED_AWAITING_EXPLICIT_APPROVAL` tại [text_primary_scope_proposal.md](../M1-S46-CALIBRATION-EXEC-01/text_primary_scope_proposal.md); chưa áp dụng vào `decisions/decision_log.jsonl` hay `config/corpus_scope.yaml`.
