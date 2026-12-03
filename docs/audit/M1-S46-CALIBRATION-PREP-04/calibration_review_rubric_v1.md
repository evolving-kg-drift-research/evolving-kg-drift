# Rubric hiệu chuẩn review nội dung Stage 4.6 (v1)

- **Lô áp dụng:** [calibration_batch_60_v2.jsonl](calibration_batch_60_v2.jsonl) (`60` body, phủ đủ `18/18` tháng `2025-03`–`2026-08`, `15` body × `4` tầng `source × keyword_matched`, `SHA-256: 6f1e8f63c7b725bafed99840de879c46d3373fe38b54b675ecd33f818877e3fe`).
- **Giới hạn diễn giải:** Đây là lô hiệu chuẩn rubric và công cụ Stage 4.6 — **không phải pilot Stage 4.7**, **không dùng để suy ra tỷ lệ bài phù hợp của toàn corpus** (vì 4 tầng lấy bằng nhau 15/15/15/15 trong khi quy mô thật khác nhau).
- **Quy định nhân lực:** Phải do người review thật thực hiện. Không dùng AI tự điền nhãn hoặc tạo reviewer thứ hai. Nếu chưa có lượt rà độc lập, giữ `independent_review_status = "NOT_STARTED"` / `"INCOMPLETE"`.

## Trường bắt buộc cho mỗi bản ghi

1. `body_text_sha256_verified`, `full_body_reviewed = true`, `reviewed_text_scope` (ghi rõ đã đọc toàn bộ phần văn bản nào).
2. `domain_relevant` (`true`/`false`/`null`) + `domain_rationale` (căn cứ văn bản).
3. `ontology_relation_possible` (`true`/`false`/`null`) + `candidate_relation_ids` (chỉ từ `config/ontology.yaml`) + `spans` (`start`, `end`, `text_sha256`). **Lưu ý:** "có khả năng chứa quan hệ" ở Stage 4.6 **chưa phải** xác thực fact.
4. `pending_reason` (bắt buộc nếu còn chưa rõ; không ép quyết định khi thiếu căn cứ).
5. `review_duration_seconds` (đo thời gian thực tế để ước tính nhân lực cho `4.948` body).

## Quy tắc đối soát độc lập

- Báo cáo bảng bất đồng theo từng tiêu chí (`domain_relevant`, `ontology_relation_possible`, `pending`) và từng tầng (`4` tầng).
- Không đặt ngưỡng đồng thuận sau khi nhìn thấy kết quả để tuyên bố đạt.
- Bất đồng được giải quyết bằng căn cứ nội dung; thiếu căn cứ giữ `pending`.
- Nếu rubric thay đổi sau hiệu chuẩn, phát hành phiên bản mới (`v2`) và rà lại các bài chịu ảnh hưởng.
