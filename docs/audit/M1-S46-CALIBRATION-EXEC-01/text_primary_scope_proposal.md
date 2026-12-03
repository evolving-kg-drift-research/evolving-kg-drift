# Đề xuất thay đổi phạm vi khoa học — Tiêu chí nội dung văn bản (Text-Primary Scope v1)

**Trạng thái:** `PROPOSED_AWAITING_EXPLICIT_APPROVAL` (chưa ghi vào `decisions/decision_log.jsonl`, chưa sửa `config/corpus_scope.yaml` hay `docs/data_pipeline_spec.md`, chưa chuyển 4 bài media thành `EXCLUDE`).

## 1. Quy tắc phạm vi đề xuất

> Corpus dùng cho phân tích chính của nghiên cứu chỉ bao gồm các bài viết có **nội dung văn bản đủ để thực hiện trích xuất và kiểm chứng quan hệ** (text-primary articles). Các bài mà thông tin chính nằm trong ảnh, infographic hoặc video (bắt buộc phải đọc phương thức phi văn bản mới hiểu nội dung) nằm ngoài phạm vi xử lý hiện tại.

- **Không dùng ngưỡng số ký tự hoặc sự thiếu tiêu đề HTML làm tiêu chí loại duy nhất** (bài ngắn vẫn có thể chứa bằng chứng quan hệ rõ; bài longform thiếu `<h1>` vẫn có thân bài đầy đủ).
- Áp dụng thống nhất cho toàn corpus theo bằng chứng HTML gốc, **không lập ngoại lệ theo 4 ID**.
- Mọi bài bị loại theo tiêu chí phương thức vẫn được giữ trong ledger `filter_decisions` kèm lý do `EXCLUDED_NON_TEXT_PRIMARY_MEDIA` và bằng chứng DOM/hash.
- **Giới hạn khoa học bắt buộc báo cáo:** Kết quả nghiên cứu phản ánh tri thức từ bài báo văn bản; không đại diện cho toàn bộ nội dung tin tức đa phương thức (infographic/video).

## 2. Dự thảo thay đổi khi được phê duyệt

1. **`config/corpus_scope.yaml`:** Thêm mục `modality_scope: {primary_modality: "text", exclude_non_text_primary_media: true, rule_version: "text_primary_scope_v1"}`.
2. **`config/filter_policy_v4.yaml`:** Tham chiếu `text_primary_scope_v1` (giữ nguyên `v1`/`v2`/`v3`).
3. **`docs/data_pipeline_spec.md` (Stage 4.6):** Bổ sung mục tiêu chí loại theo phương thức nội dung phi văn bản và nghĩa vụ lưu ledger + báo cáo giới hạn.
4. **Mẫu bản ghi `decisions/decision_log.jsonl` (chỉ append sau khi duyệt):**
   ```json
   {
     "decision_id": "approve_text_primary_corpus_scope_v1",
     "action": "approve_scientific_scope_amendment",
     "scope": "Stage 4.6 corpus filtering — all memberships",
     "rule_version": "text_primary_scope_v1",
     "change": "Limit primary KG corpus to text-primary articles; exclude non-text-primary media (infographic/video) with ledger evidence and report modality limitation.",
     "protocol_parameters_changed": true
   }
   ```
