# M1-S46-HANDOFF-V3-02 — Đóng finding `S46-HANDOFF-01` (sửa locator bàn giao hàng đợi review Stage 4.6)

Ngày: 2026-12-04 (Asia/Bangkok). `network_requests: 0`. Không sửa parser, không chạy lại Stage 4.4/4.5, không chạy Stage 4.6, không chọn lại mẫu 60 bài, không tự điền nhãn review.

## 1. Xử lý finding `S46-HANDOFF-01`

- **Nguyên nhân:** Ba tệp hàng đợi trong `docs/audit/M1-S45-PARSER-V3-REPLAY-01/` giữ nguyên `body_file` trỏ tới `runs/m1_gate_a_run_01/body_blobs/...` (không tồn tại trong workspace mới `outputs/m1_s44_parser_v3_preexec_01/workspace`).
- **Khắc phục có phiên bản (giữ nguyên 3 tệp cũ):** Phát hành gói bàn giao mới tại `docs/audit/M1-S46-HANDOFF-V3-02/` bằng cách nối từng `body_variant_id` với `body_variants.parquet` của `m1_s44_parser_v3_02` và gán `body_file = runs/m1_s44_parser_v3_02/<body_blob_relative_path>`.
- **Khai báo workspace & producer ([handoff_manifest.json](handoff_manifest.json)):**
  - `workspace_root`: `outputs/m1_s44_parser_v3_preexec_01/workspace`
  - `producer_run_id`: `m1_s44_parser_v3_02`
  - `stage_4_5_run_id`: `m1_s45_parser_v3_01`
  - `supersedes_dir`: `docs/audit/M1-S45-PARSER-V3-REPLAY-01` (`prior_files_untouched = true`)

## 2. Kết quả kiểm chứng trên đĩa

| Tệp bàn giao mới | Số dòng | SHA-256 | Kiểm mở tệp & SHA-256 trên đĩa trong `workspace` mới |
|---|---:|---|---|
| [review_queue_v3_02_eligible.jsonl](review_queue_v3_02_eligible.jsonl) | 4.952 | `96e0a2db…` | **4.952/4.952 PASS** |
| [review_queue_v3_02_out_of_window.jsonl](review_queue_v3_02_out_of_window.jsonl) | 1 | `942db1b1…` | **1/1 PASS** |
| [review_queue_v3_02_blocked.jsonl](review_queue_v3_02_blocked.jsonl) | 4 | `2de57128…` | **4/4 PASS** |
| **Tổng hàng đợi** | **4.957** | — | **4.957/4.957 PASS** (giữ nguyên partition `4.952 + 1 + 4`, nhãn trống) |
| [calibration_batch_60_v3_02.jsonl](calibration_batch_60_v3_02.jsonl) | 60 | `c3149e43…` | **60/60 PASS** (đúng 60 bài đã khóa, `resampled = false`, khớp `body_text_sha256`) |
