# M1-S45-PARSER-V3-REPLAY-01 — Thực thi & Nghiệm thu ngữ nghĩa Stage 4.5 trên `m1_s44_parser_v3_02`

Ngày: 2026-12-03 (Asia/Bangkok). **Trạng thái: `EXECUTED / VERIFIED — PASS`** (phạm vi Stage 4.5; `network_requests: 0`; dừng trước Stage 4.6 production).

## 1. Run con, gói đầu vào mới & Preflight

- **Workspace:** `outputs/m1_s44_parser_v3_preexec_01/workspace` (giữ nguyên toàn bộ gói và đầu ra Stage 4.5 lịch sử `m1_s45_exec_01`).
- **Parent:** `m1_s44_parser_v3_02` (đã tạo báo cáo bàn giao `runs/m1_s44_parser_v3_02/reports/stage_4_4_acceptance.json`).
- **Run con:** `m1_s45_parser_v3_01` (`--mode inventory --parent-run m1_s44_parser_v3_02 --scientific-locked`, `run_manifest_sha256 = 692ba752…`, `code_fingerprint_lf = befaae24…`).
- **Chuyển tham chiếu sang ID mới:** Tạo bản mới của [copy_origin_evidence.json](copy_origin_evidence.json), [near_dup_review.json](near_dup_review.json), [dedup_policy.json](dedup_policy.json) (`stage_4_5_dedup_policy_v4`: `retain_hold_variants = []`, `verified_emagazine_variants` = 4 longform, giữ nguyên 4 `TITLE_SAPO_ONLY`, giữ nguyên mọi thuật toán/ngưỡng `0.25`/`0.80`/`NO_AUTO_MERGE`) và [stage_4_5_inputs_manifest.json](stage_4_5_inputs_manifest.json) (`SHA-256: 097cd32e…`).
- **Preflight trước cấp quyết định:** `schema_status = PASS`, `gate_a_status = PASS`, `lineage_table_state = NOT_CREATED`, duy nhất blocker `STAGE_4_5_APPROVAL_DECISION_INVALID`.
- **Quyết định thực thi (append-only):** `approve_stage_4_5_m1_s45_parser_v3_01_v2` gắn đúng `bindings` (`stage=4.5`, `phase=main`, `input_manifest_sha256=097cd32e…`, `run_manifest_sha256=692ba752…`).

## 2. Kết quả thực thi & Nghiệm thu ngữ nghĩa đối chiếu `m1_s45_exec_01`

Chi tiết máy đọc tại [semantic_verification_summary.json](semantic_verification_summary.json):

| Hạng mục | `m1_s45_exec_01` (cũ) | `m1_s45_parser_v3_01` (mới) | Đối chiếu ngữ nghĩa |
|---|---:|---:|---|
| `evaluate_stage_4_5_readiness` | `PASS` | **`PASS`** (`0` blocker) | **PASS** |
| Cụm exact-body (`document_clusters.parquet`) | 4.957 | **4.957** | `cluster_membership_sets_exact_match = true` (khớp 100% tập membership sau ánh xạ) |
| Cặp near-duplicate (`near_duplicate_candidates.parquet`) | 1.608 | **1.608** | `near_dup_pairs_and_scores_exact_match = true` (khớp 100% cặp, điểm tương đồng và `NO_AUTO_MERGE`) |
| Cạnh lineage (`lineage_edges.parquet`) | 218 (`4` `ATTESTED`) | **218** (`4` `ATTESTED`) | `lineage_edges_exact_match = true` (`0` thiếu, `0` thừa khi so từng cạnh sau ánh xạ trên đủ 11 trường: nguồn, đích, `relation_type`, `evidence_status`, `is_syndicated_copy`, `upstream_origin_id`, `source_lineage_group_id`, `evidence_path`, `reason`, `rule_version`, `schema_version`) |
| Bất biến parent `m1_s44_parser_v3_02/tables/` | — | `parent_tables_immutable = true` | **PASS** |

## 3. Bàn giao hàng đợi review Stage 4.6 & ánh xạ lô hiệu chuẩn 60 bài (Chưa chạy Stage 4.6)

- [review_queue_v3_eligible.jsonl](review_queue_v3_eligible.jsonl): **`4.952` body** (tăng từ `4.948` do đưa `4` longform đã xác minh vào hàng đợi review; `SHA-256: caf3186e…`).
- [review_queue_v3_out_of_window.jsonl](review_queue_v3_out_of_window.jsonl): **`1` body** ngoài cửa sổ (`SHA-256: 67d4cca9…`).
- [review_queue_v3_blocked.jsonl](review_queue_v3_blocked.jsonl): **`4` body** (`TITLE_SAPO_ONLY` media, chưa duyệt loại; `SHA-256: 42194498…`). Tổng `4.952 + 1 + 4 = 4.957` body duy nhất.
- [calibration_batch_60_v2_to_v3_mapping.jsonl](calibration_batch_60_v2_to_v3_mapping.jsonl): Ánh xạ **đúng 60 body đã khóa** của `calibration_batch_60_v2.jsonl` (không chọn lại mẫu) sang ID mới của `m1_s44_parser_v3_02` với `60/60` khớp tuyệt đối `body_text_sha256` (`SHA-256: 563f0897…`).

## 4. Điểm dừng

Phần upstream Stage 4.4 và Stage 4.5 đã hoàn tất đồng bộ theo `tuoitre_parser_v3` (`EXECUTED / VERIFIED — PASS`). **Dừng trước Stage 4.6 production.** Ba nút thắt ngoài mã tiếp tục là: (1) nhân lực review thực tế cho lô 60 bài, (2) sao lưu độc lập các artifact ngoài Git (bổ sung cả `m1_s44_parser_v3_02` và `m1_s45_parser_v3_01`), và (3) phê duyệt chính thức `text_primary_scope_v1`.
