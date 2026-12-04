# Kế hoạch nghiệm thu Replay Stage 4.4 (`m1_s44_parser_v3_01`)

## 1. Bảng tiêu chí nghiệm thu

| Phải giữ nguyên | Thay đổi được phép |
|---|---|
| Raw bytes (`5.147` tệp strict), `retrievals.parquet`, `source_versions.parquet` và bằng chứng Stage 4.3 (`5/5 PASS`) | `parser_version` (`html_body_extract_v2+tuoitre_parser_v3`), `parser_fingerprint_sha256` và `body_variant_id` dẫn xuất theo hợp đồng phiên bản |
| Các trục thời gian (`retrieved_at_real`, `archive_datetime`, `recorded_event_at`) và trạng thái đủ điều kiện nguồn | Bốn bài longform Tuổi Trẻ (`8da49bb2`, `a1497e15`, `e7b301be`, `fb7ec779`) chuyển từ `UNVERIFIED_ARTICLE_REGION_HOLD` sang `VERIFIED_EMAGAZINE_REGION` (giữ `MISSING_TITLE`/`MISSING_SAPO`) |
| Nội dung ngoài phạm vi sửa (`body_text_sha256` phải được kiểm chứng thực tế trên replay, không mặc nhiên kế thừa từ chẩn đoán cũ) | Cờ chất lượng có giải thích và bảng ánh xạ `old_body_variant_id -> new_body_variant_id` trên toàn bộ đầu ra |
| Bốn bài `TITLE_SAPO_ONLY` chưa được duyệt loại (giữ nguyên cờ chất lượng & trạng thái pending, không tự chuyển thành `EXCLUDE`) | Không tự thay đổi cấu trúc cụm nếu `body_text_sha256` thực tế giữ nguyên |

## 2. Quy tắc nối bản ghi cũ–mới bằng provenance ổn định

- Vì `active_parser_version` áp dụng cho **toàn bộ bộ trích xuất** (cả `3.618` VnExpress và `1.529` Tuổi Trẻ), `body_variant_id` mới sẽ đổi trên toàn bộ `4.957` biến thể.
- **Khóa nối đăng ký trước:**
  - Nối `document_memberships` cũ–mới bằng `(raw_blob_sha256, sorted(retrieval_ids), source_ids)`.
  - Nối `retrievals` cũ–mới bằng `(source_id, raw_blob_sha256, evidence_record_sha256, final_url)`.
  - **Không** dùng `body_variant_id` mới hoặc chỉ `body_text_sha256` làm khóa nối duy nhất.
- **Kiểm chứng bắt buộc sau replay:**
  1. 100% ánh xạ 1–1 giữa `5.147` membership cũ và mới (cả Tuổi Trẻ lẫn VnExpress).
  2. Kiểm chứng thực tế `body_text_sha256` trước/sau trên toàn bộ `5.147` membership.
  3. Khớp `body_variants.parser_version == inputs/input_lock.json["body_parser_version"] == "html_body_extract_v2+tuoitre_parser_v3"`.
  4. Kiểm toàn vẹn FK (`document_memberships.body_variant_id` → `body_variants.body_variant_id`) và Gate A `12/12 PASS`.
  5. Kiểm bất biến 100% đối với workspace lịch sử `outputs/m1_a005_scope_01/workspace/runs/m1_gate_a_run_01/` và `outputs/m1_s46_preexec_01/workspace/`.
