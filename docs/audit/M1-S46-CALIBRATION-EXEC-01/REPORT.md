# M1-S46-CALIBRATION-EXEC-01 — Trạng thái kỹ thuật, nhân lực review và sao lưu

Ngày: 2026-12-03 (Asia/Bangkok). `network_requests: 0`. Chưa chạy lại Stage 4.4/4.5, chưa mở Stage 4.6 production, không tạo tệp review giả.

## 1. Hạng mục kỹ thuật đã hoàn thành và kiểm chứng

- **Tái lập thuật toán chọn mẫu 60 bài v2:** Lưu tại [`scripts/build_stage46_calibration_batch_v2.py`](../../../scripts/build_stage46_calibration_batch_v2.py). Test [`test_tuoitre_parser_v3_and_calibration.py`](../../../tests/kg_pipeline/test_tuoitre_parser_v3_and_calibration.py) chứng minh tái tạo khớp tuyệt đối `SHA-256: 6f1e8f63c7b725bafed99840de879c46d3373fe38b54b675ecd33f818877e3fe` (`60` body, `18/18` tháng, không chọn lại mẫu).
- **Triển khai & kiểm chứng `tuoitre_parser_v3` ([`tuoitre_parser_v3.py`](../../../src/kg_pipeline/tuoitre_parser_v3.py)):** Giữ nguyên `tuoitre_parser_v2.py` lịch sử; nhận diện `div.detail-content.contentOuter.sp-detail-content` theo bố cục, giữ `title=""`/`sapo=""` (`MISSING_TITLE`/`MISSING_SAPO` minh bạch, không suy đoán), loại noise ngoài bài. Test: **`3 passed in 1.60s`**, **`ruff check --no-cache .`: All checks passed!**.
- **Đối chiếu tác động thực tế trên toàn bộ 1.529 membership Tuổi Trẻ ([tuoitre_parser_v3_impact_1529.json](tuoitre_parser_v3_impact_1529.json)):**
  - `tuoitre_memberships_checked`: **`1.529`**
  - `emagazine_layout_matched_count`: **`4`** (khớp chính xác 4 ca `HOLD`: `8da49bb2`, `a1497e15`, `e7b301be`, `fb7ec779`; `0` dương tính giả trên 1.525 bài còn lại).
  - `text_hash_changed_count`: **`0`** (nội dung `text` và SHA-256 giữ nguyên 100%, chỉ nâng trạng thái xác minh vùng bài; chưa tự chạy lại Stage 4.4/4.5).
- **Cụ thể hóa đề xuất phạm vi văn bản (`text_primary_scope_v1`):** [text_primary_scope_proposal.md](text_primary_scope_proposal.md) (chờ phê duyệt chính thức trước khi ghi vào `decisions/decision_log.jsonl`, `config/corpus_scope.yaml` và `docs/data_pipeline_spec.md`).

## 2. Hai phụ thuộc thực tế đang chờ bố trí (nhân lực & hạ tầng)

1. **Người review thứ nhất & thứ hai cho lô 60 bài (`calibration_batch_60_v2.jsonl`):** Chưa có người review thực hiện nên **chưa tạo** `reviews_reviewer_a.jsonl`, `reviews_reviewer_b.jsonl`, `adjudication.jsonl` và chưa có số đo thời gian thực tế cho `4.888` bài còn lại.
2. **Ổ đĩa vật lý / kho lưu trữ độc lập cho sao lưu artifact ngoài Git:** Cần đường dẫn đích ngoài thư mục làm việc (ổ vật lý khác hoặc kho độc lập) để sao chép và đối chiếu SHA-256 cho `runs/m1_gate_a_run_01`, `runs/m1_s45_exec_01` và `inputs_s46/document_bundle.json`.
