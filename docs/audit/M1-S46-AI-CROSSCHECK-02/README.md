# M1-S46-AI-CROSSCHECK-02 — Bản review AI đối chứng cho lô 60 bài hiệu chuẩn

**Trạng thái:** AI advisory, `production_eligible=false`. Không phải gold, không phải reviewer A/B, không dùng làm nhãn production.

## Mục đích

Người dùng yêu cầu một lượt review AI độc lập để đối chứng với lượt review của người (R01) trên cùng 60 bài (`calibration_review_template_v2.jsonl`). Bản này chỉ dùng để lập ma trận bất đồng sau khi người review xong. Rubric §4 cho phép báo ma trận bất đồng khi có hai lượt độc lập.

## Tệp

| Tệp | Nội dung |
|---|---|
| `ai_crosscheck_review.jsonl` | 60 dòng theo schema `stage46_content_review_v1`, thêm `reviewer_type="AI_ADVISORY"`, `production_eligible=false`. SHA-256: `712164a42efead499265d3e4f1c6826d67a6ab9a80718362af09a729655adc4d` |

- Reviewer: `AI-CROSSCHECK-claude-opus-5-5`. Đã đọc toàn văn cả 60 bài từ bytes đã khóa. Hash của từng bài khớp `body_text_sha256`.
- 109 span được tính theo đúng quy tắc của `compute_exact_span`: code point Unicode, `[start, end)`, SHA-256 UTF-8. Mỗi đoạn trích đều được kiểm là xuất hiện đúng một lần trong bài.
- Căn cứ chấm: `rubric_v2.md`, `config/corpus_scope.yaml` (1.1.0), `config/ontology.yaml` (2.0).
- Khai báo tiếp xúc AI: `saw_ai_proposals_before_review=true`. Trước khi nén ngữ cảnh, cùng phiên làm việc này đã kiểm toàn vẹn gói `M1-S46-AI-CALIBRATION-REVIEW-01` và viết báo cáo `M1-S46-REVIEW-AUDIT-01`. Lúc review không tra lại đề xuất theo từng bài. Vì vậy **không tuyên bố bản này độc lập với bản AI advisory 01**.

## Quy tắc dùng (bắt buộc)

1. **Người review (R01) không mở tệp này** cho tới khi đã nộp đủ 60 phiếu và exporter báo `pending == 0`. Nếu lỡ mở, ghi `saw_ai_proposals_before_review=true` và mô tả phạm vi đã xem vào `ai_exposure_scope` trên các phiếu bị ảnh hưởng.
2. Commit tệp này **trước** khi người review bắt đầu, để khóa nội dung bằng hash.
3. So sánh trên 2 tiêu chí (`domain_relevant`, `ontology_relation_possible`) × 4 tầng (`calibration_stratum`). Báo thêm Jaccard của `relation_ids` trên các bài cả hai bên đều `INCLUDE`. Không đặt ngưỡng sau khi xem kết quả.
4. Phiếu R01 đã nộp **không được sửa** sau khi xem bản này. Nếu cần điều chỉnh, tạo một lượt adjudication riêng, ghi lý do, và giữ nguyên phiếu gốc.
5. Khi kết luận về độ tin cậy của người review, chỉ dùng bất đồng giữa người và bản này như **tín hiệu để rà lại**. Bản AI không phải đáp án đúng.
