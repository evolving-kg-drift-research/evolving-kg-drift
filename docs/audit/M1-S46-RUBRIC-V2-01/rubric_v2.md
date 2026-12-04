# Rubric hiệu chuẩn review nội dung Stage 4.6 — Phiên bản v2

- **Lô hiệu chuẩn áp dụng:** [calibration_batch_60_v3_02.jsonl](../M1-S46-HANDOFF-V3-02/calibration_batch_60_v3_02.jsonl) (`60` body khóa, không chọn lại mẫu, `SHA-256: c3149e43…`, mở trực tiếp từ `outputs/m1_s44_parser_v3_preexec_01/workspace`).
- **Hàng đợi review hiện hành:** `4.952` body đủ điều kiện ([review_queue_v3_02_eligible.jsonl](../M1-S46-HANDOFF-V3-02/review_queue_v3_02_eligible.jsonl)).
- **Schema nguồn thống nhất:** `stage46_content_review_v1` ([calibration_review_template_v2.jsonl](calibration_review_template_v2.jsonl)), xuất qua `scripts/export_stage46_reviews.py`.

## 1. Quy tắc quyết định & bằng chứng span (D1 — S46-REV-02)

Giữ yêu cầu span verbatim từ bytes đã khóa cho **mọi** review đã `RESOLVED` (dùng `scripts/export_stage46_reviews.py span` để tính `[start, end)` Unicode code point và UTF-8 SHA-256):

- **`INCLUDE`:** `full_body_reviewed=true`, `domain_relevant=true`, `ontology_relation_possible=true`, ít nhất 1 `relation_id` trong `config/ontology.yaml` và span hỗ trợ (chưa đòi hỏi xác thực fact đầy đủ).
- **`OUTSIDE_DOMAIN`:** `full_body_reviewed=true`, `domain_relevant=false`, ghi `domain_rationale` và ít nhất 1 span đại diện nội dung thực của bài. `ontology_relation_possible` xét độc lập (bài ngoài miền vẫn có thể chứa `works_at`, không ép `false`).
- **`NO_RELEVANT_RELATION`:** `full_body_reviewed=true`, `domain_relevant=true`, `ontology_relation_possible=false`, `relation_ids=[]`, ghi `relation_rationale` và ít nhất 1 span đại diện nội dung/điểm thiếu endpoint. Span giúp truy vết, **không tự chứng minh vắng mặt quan hệ trên toàn bài**.
- **`PENDING`:** Chưa đủ căn cứ → giữ `review_status="PENDING"` và ghi `pending_reason`; không xuất vào `content_reviews.json`, không dùng span giả.

## 2. Ngoại lệ AI Advisory & Khai báo tiếp xúc (D4 — S46-REV-12)

- Hồ sơ `docs/audit/M1-S46-AI-CALIBRATION-REVIEW-01/` được đăng ký từ 2026-12-04 là **AI advisory** (`production_eligible=false`), **không** dùng làm gold, reviewer A/B hay nhãn production.
- Mọi phiếu người review bắt buộc ghi `saw_ai_proposals_before_review` (`true`/`false`) và `ai_exposure_scope`. Lượt có tiếp xúc đề xuất AI là AI-assisted, không được tuyên bố độc lập với AI.

## 3. Ví dụ biên để hiệu chuẩn (không phải đáp án đã duyệt)

- **AI trực tiếp vs AI incidental:** Bài nói về sản phẩm/mô hình/công ty AI là trực tiếp; bài chỉ nhắc "tích hợp AI" một câu trong tin điện thoại/gia dụng thông thường cần ghi nhận rõ ranh giới (xem các bài 07, 13, 30, 41 và 13 ca chờ trong đợt hiệu chuẩn như ví dụ thảo luận).
- **Quan hệ thiếu endpoint / planned / former / CEO scope:** Cần phân biệt rõ dự định chưa xảy ra vs sự kiện đã công bố, và vai trò lãnh đạo có đủ 2 thực thể rõ ràng hay không.

## 4. Tiêu chí nghiệm thu giai đoạn hiệu chuẩn (D5 — quy trình, chưa đặt ngưỡng kappa/accuracy)

- `60/60` phiếu có kết quả người review thật (`RESOLVED` hoặc `PENDING`), `0` lỗi cấu trúc/span/hash trên `RESOLVED`, mọi `PENDING` có lý do rõ ràng.
- Nếu có hai lượt độc lập, báo ma trận bất đồng theo 2 tiêu chí × 4 tầng; không đặt ngưỡng số hậu nghiệm sau khi xem kết quả.
