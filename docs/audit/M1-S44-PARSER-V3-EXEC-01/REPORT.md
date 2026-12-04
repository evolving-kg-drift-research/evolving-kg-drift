# M1-S44-PARSER-V3-EXEC-01 — Thực thi & Nghiệm thu độc lập Stage 4.4 (`m1_s44_parser_v3_02`)

Ngày: 2026-12-03 (Asia/Bangkok). **Trạng thái: `EXECUTED / VERIFIED — PASS`** (phạm vi Stage 4.4 & Gate A; `network_requests: 0`; chưa chạy Stage 4.5, Stage 4.6 hay mở gate downstream).

## 1. Đăng ký Baseline LF & Khởi tạo run khóa khoa học

- **Baseline mới:** `config_baseline_inventory_lf_v4` (`decision_id: approve_config_baseline_inventory_lf_v4`, [baseline_decision.json](baseline_decision.json)).
  - Lưu nguyên byte baseline cũ tại [prior_config_baseline.json](prior_config_baseline.json).
  - Xác minh chỉ duy nhất `config/schema.yaml` khác hash (`0d3c5de9…` LF), và khi chuyển LF → CRLF khớp tuyệt đối `e599b4f6af5ac15053355a09da4bd1e31f4ec8055763365f2013c813b11f1fe4`.
  - Append vào `decisions/decision_log.jsonl` của cả repo và workspace (giữ nguyên 100% prefix byte lịch sử). Không mở mode downstream, không phê duyệt `text_primary_scope_v1`.
- **Run mới:** `m1_s44_parser_v3_02` trong `outputs/m1_s44_parser_v3_preexec_01/workspace/` (giữ nguyên `m1_s44_parser_v3_01` làm hồ sơ preflight chưa khóa).
  - Trước thực thi ([pre_exec_gates.json](pre_exec_gates.json)): `scientific_locked = true`, `config_approval_status = FROZEN`, `source_lock_status = PASS`, `stage_4_3_status = PASS`, `code_fingerprint_lf = befaae24…`, `tables/` rỗng.

## 2. Kết quả thực thi Stage 4.4 & Gate A

- Lệnh đã chạy: `inventory --run m1_s44_parser_v3_02 --verify-inputs --tuoitre-parser-version tuoitre_parser_v3` → **`exit 0`**.
- Kiểm Gate A: `verify --run m1_s44_parser_v3_02 --gate A` → **`PASS`** ([gate_a_report.json](gate_a_report.json)).

## 3. Nghiệm thu độc lập 9 hạng mục (đối chiếu `m1_gate_a_run_01`)

Chi tiết máy đọc tại [verification_summary.json](verification_summary.json) và ánh xạ đầy đủ 5.147 dòng tại [old_to_new_id_mapping.jsonl](old_to_new_id_mapping.jsonl):

| # | Hạng mục | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| 1 | Khóa nối provenance ổn định (`raw_blob_sha256`, `sorted(retrieval_ids)`, `source_ids`) | Duy nhất 100% ở cả run cũ và mới (`join_key_unique_old = true`, `join_key_unique_new = true`) | **PASS** |
| 2 | Membership | `5.147` cũ == `5.147` mới (`missing_in_new = 0`, `extra_in_new = 0`) | **PASS** |
| 3 | Retrieval & nguồn | `5.205` cũ == `5.205` mới, khớp tuyệt đối `retrieval_id`, `0` sai khác trên `source_id`, `raw_blob_sha256`, các trục thời gian và `strict_source_input_eligible` | **PASS** |
| 4 | Văn bản (`body_text_sha256`) | **`0` thay đổi** trên toàn bộ `5.147` membership (`3.618` VnExpress + `1.529` Tuổi Trẻ) | **PASS** |
| 5 | Phiên bản (`body_variants` vs `input_lock.json`) | Cùng ghi `html_body_extract_v2+tuoitre_parser_v3` (`version_parity_ok = true`) | **PASS** |
| 6 | Bốn ca longform (`HOLD`) | Duy nhất `4` ca đổi cờ chất lượng (`flag_changes_count = 4`, `remaining_hold_count = 0`, `hold_4_all_verified = true`: bỏ `HOLD`, thêm `VERIFIED_EMAGAZINE_REGION`, giữ `MISSING_TITLE`/`MISSING_SAPO`) | **PASS** |
| 7 | Bốn ca media (`TITLE_SAPO_ONLY`) | `4/4` giữ nguyên cờ chất lượng & trạng thái chưa duyệt loại (`media_4_all_kept_pending = true`) | **PASS** |
| 8 | Ánh xạ ID & FK toàn đầu ra | Đổi `body_variant_id` theo hợp đồng phiên bản trên đủ `3.618` VnExpress + `1.529` Tuổi Trẻ; `fk_missing_count = 0` | **PASS** |
| 9 | Bảo toàn lịch sử (`m1_gate_a_run_01`) | `6/6` bảng Parquet tham chiếu giữ nguyên SHA-256 (`historical_tables_all_unchanged = true`) | **PASS** |

## 4. Điểm dừng

Đã dừng đúng sau nghiệm thu Stage 4.4 (`EXECUTED / VERIFIED — PASS`). Chưa chạy Stage 4.5, chưa chạy Stage 4.6, chưa thu thập mạng. Bước kỹ thuật kế tiếp khi bạn duyệt là lập gói bàn giao Stage 4.5 trên run mới `m1_s44_parser_v3_02`.
