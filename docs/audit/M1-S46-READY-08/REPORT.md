# M1-S46-READY-08 — Đóng `S46-IMPL-06`, đăng ký policy v4 & Technical Preflight PASS trên `m1_s45_parser_v3_01`

Ngày: 2026-12-04 (Asia/Bangkok). **Trạng thái: `IMPLEMENTED / TESTED` + `TECHNICAL_PREFLIGHT_PASS` (`scientific_status = BLOCKED`, `tables/` rỗng, chưa có execution approval, `network_requests = 0`).**

## 1. Đóng finding `S46-IMPL-06` (`39 passed`, Ruff PASS)

- **[`src/kg_pipeline/acceptance_runner.py`](../../../src/kg_pipeline/acceptance_runner.py):** Chấp nhận và xác minh hash cho tham chiếu `modality_reviews` trong Stage 4.6 (giữ tương thích ngược v3).
- **[`src/kg_pipeline/stage_4_6.py`](../../../src/kg_pipeline/stage_4_6.py):**
  - `_validate_modality_review()` bắt buộc thêm `reason` và `saw_ai_proposals_before_review` (cùng `ai_exposure_scope` khi `True`).
  - `_validate_modality_twin_consistency()` kiểm tra bảng `near_duplicate_candidates.parquet` của parent Stage 4.5, chặn fail-closed nếu 2 bản song sinh (`similarity_score >= 0.90`) có quyết định modality mâu thuẫn.
  - `_materials()` bắt buộc `modality_reviews` đối với policy v4; `run_stage_4_6()` truyền `modality_reviews` vào `build_filter_decisions()`.
- **[`scripts/prepare_stage46_package.py`](../../../scripts/prepare_stage46_package.py):** Đóng gói `modality_reviews.json` (`{"modality_reviews": []}`) vào `references["modality_reviews"]`.
- **Kiểm thử:** Toàn bộ 5 suite Stage 4.6 đạt **`39 passed`**; **`ruff check --no-cache .`: All checks passed!**.

## 2. Đăng ký policy v4, đồng bộ workspace LF & Technical Preflight `m1_s46_ready_08`

- **Quyết định append-only trong `decisions/decision_log.jsonl` (repo & workspace):**
  - `approve_stage46_filter_policy_v4_20261204`: `policy_sha256 = a7de05dd6d91354ebf9ffa9aa987be28f22a3f289ab1608c27c4b767eeff09fd` (`publication_content_review_v4` + `text_primary_scope_v1`, `NEW_RUN_ONLY`, không cấp execution approval).
  - `approve_config_baseline_inventory_s46_v4_lf`: cập nhật baseline LF chỉ cho `config/corpus_scope.yaml` (`1.1.0`), giữ nguyên byte baseline cũ.
- **Kết quả preflight `m1_s46_ready_08`** ([preflight.json](preflight.json), [stage_4_6_inputs_manifest.json](stage_4_6_inputs_manifest.json), [input_ref.json](input_ref.json)):
  - `parent_run_id`: `m1_s45_parser_v3_01` (`previous_stage_report = runs/m1_s45_parser_v3_01/reports/acceptance_m1_s45_parser_v3_01_v2.json`).
  - `input_manifest_sha256`: `79f1fc75f53fb683603124e7d969cf09855d3a9132bfd631f1a5281f2848b22b`.
  - **`technical_status`: `PASS`**, **`scientific_status`: `BLOCKED`** (`strict_memberships = 5.147`, `body_variants = 4.957`, `content_reviews = 0`, `execution_approval_required = true`, `producer_executed = false`, `parents_immutable = true`, `network_requests = 0`).

## 3. Điểm dừng

- Các run chuẩn bị trung gian `m1_s46_ready_04` … `m1_s46_ready_07` được giữ nguyên không xóa và ghi nhận trạng thái `SUPERSEDED` kèm lý do chi tiết tại [SUPERSEDED_RUNS.md](SUPERSEDED_RUNS.md).
- Đã dừng đúng tại **Technical Preflight PASS** cho gói chạy thử kỹ thuật `m1_s46_ready_08` (dùng `filter_policy_v4.yaml` phiên bản `4.0.0`, `a7de05dd…`) trên dữ liệu mới `m1_s45_parser_v3_01`. Phiên bản `4.1.0` (`config/filter_policy_v4_1.yaml`) bổ sung `modality_twin_similarity_threshold: 0.9` sẽ chỉ được đăng ký hash một lần duy nhất khi dựng gói cuối sau khi review hoàn tất. Các việc song song tiếp theo không phụ thuộc mã: (1) người review làm lô hiệu chuẩn 60 bài theo [calibration_review_template_v2.jsonl](../M1-S46-RUBRIC-V2-01/calibration_review_template_v2.jsonl), (2) người xác nhận modality cho ~41 bài ứng viên (gộp cặp song sinh), (3) sao lưu độc lập các run mới và bundle 671 MB, và (4) thử phương án trích xuất Stage 4.9 ở chế độ Dev.
