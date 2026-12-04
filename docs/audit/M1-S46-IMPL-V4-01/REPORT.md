# M1-S46-IMPL-V4-01 — Triển khai D1–D5, tạo bundle trên `m1_s45_parser_v3_01` và chẩn đoán policy v4

Ngày: 2026-12-04 (Asia/Bangkok). `network_requests: 0`. **Chưa chạy Stage 4.6 production, chưa commit, chưa ghi execution approval.**

## 1. Hạng mục kỹ thuật đã triển khai & kiểm thử (`37 passed in 28.98s`, Ruff PASS)

1. **Schema review thống nhất, công cụ span & exporter (`S46-REV-01/02/03`):**
   - [`src/kg_pipeline/review_tools.py`](../../../src/kg_pipeline/review_tools.py) & [`scripts/export_stage46_reviews.py`](../../../scripts/export_stage46_reviews.py): `compute_exact_span()` tính `[start, end)` Unicode code point và UTF-8 SHA-256 (từ chối quote rỗng, không tồn tại hoặc lặp); `export_stage46_reviews()` tách `RESOLVED` (kiểm `_validate_review()` fail-closed, giữ yêu cầu span cho cả `OUTSIDE_DOMAIN` và `NO_RELEVANT_RELATION`) và `PENDING`/`DRAFT` (chặn tuyệt đối bản ghi `AI_ADVISORY_CONTENT_REVIEW_ONLY` xuất thành review người).
2. **Rubric v2, mẫu 60 bài thống nhất & biên nhận AI advisory (`S46-REV-06/12`):**
   - [rubric_v2.md](../M1-S46-RUBRIC-V2-01/rubric_v2.md), [calibration_review_template_v2.jsonl](../M1-S46-RUBRIC-V2-01/calibration_review_template_v2.jsonl) (`60` dòng theo schema `stage46_content_review_v1`, nhãn trống, có `saw_ai_proposals_before_review`), [ai_advisory_receipt.json](../M1-S46-RUBRIC-V2-01/ai_advisory_receipt.json).
3. **Triển khai `text_primary_scope_v1` (`S46-REV-04`):**
   - [`config/filter_policy_v4.yaml`](../../../config/filter_policy_v4.yaml) (giữ nguyên `v1`/`v2`/`v3`), [`config/corpus_scope.yaml`](../../../config/corpus_scope.yaml) (`scope_version: 1.1.0`), `modality_evidence()` và nhánh policy v4 trong [`src/kg_pipeline/stage_4_6.py`](../../../src/kg_pipeline/stage_4_6.py).
4. **Siết quản trị `scripts/prepare_stage46_package.py` (`S46-REV-05/13`):**
   - Bỏ hoàn toàn cơ chế tự ghi `APPROVED` vào `decision_log.jsonl` / `config_baseline.json`; thêm `verify_registered_policy_decision()` kiểm quyết định đã đăng ký trước mọi mutation; tham số hóa `--parent-run-id`, `--previous-stage-report`, `--bundle`, `--policy`.
5. **Kiểm thử hồi quy:** [`tests/kg_pipeline/test_stage46_review_tools_and_v4.py`](../../../tests/kg_pipeline/test_stage46_review_tools_and_v4.py) cùng toàn bộ 4 suite Stage 4.6 cũ đạt **`37 passed in 28.98s`**; **`ruff check --no-cache .`: All checks passed!**.

## 2. Bundle mới trên `m1_s45_parser_v3_01` & Phát hiện chẩn đoán thực tế trên 5.147 membership

- **Bundle mới:** `outputs/m1_s44_parser_v3_preexec_01/workspace/inputs_s46_v3/document_bundle.json` (`670.970.680` byte, `SHA-256: 07e21fc0cb437afeadf9504aed2e41ec814ad3a13326d20ae9d3e41cc0f454b3`, `5.147` membership / `4.957` body từ `m1_s44_parser_v3_02` + `m1_s45_parser_v3_01`).
- **Kết quả chẩn đoán chỉ đọc policy v4 (`0` content reviews, [v4_diagnostic_5147.json](v4_diagnostic_5147.json)):**
  - `CONTENT_REVIEW_REQUIRED`: **`5.105`**
  - `EXCLUDED_NON_TEXT_PRIMARY_MEDIA`: **`38`** (gồm 1 ca trong 4 ca `TITLE_SAPO_ONLY` + 37 bài gallery/media ngắn khác trên toàn corpus)
  - `BODY_REVIEW_BLOCKED`: **`3`** (3 ca `TITLE_SAPO_ONLY` còn lại có chú thích ảnh `<p>` dài `>= 40` ký tự trong `div.detail-content` nên chưa bị loại tự động)
  - `OUTSIDE_TIME_WINDOW`: **`1`**
- **Điểm dừng để rà soát trước khi khóa `m1_s46_ready_04`:** Cần kiểm tra mẫu 38 ca `EXCLUDED_NON_TEXT_PRIMARY_MEDIA` và 3 ca `BODY_REVIEW_BLOCKED` (chẳng hạn loại `.PhotoCMS_Caption`/`figcaption` khi đếm đoạn văn bản trong `modality_evidence()`) và đồng bộ `docs/data_pipeline_spec.md` + baseline LF mới cho `corpus_scope.yaml 1.1.0` trước khi chạy `prepare_stage46_package.py` cho `m1_s46_ready_04`.

## 3. Phụ lục khắc phục 5 finding kiểm toán (`S46-IMPL-01` .. `S46-IMPL-05`)

- **`S46-IMPL-01` (FIXED / TESTED):** `_materials()` trong `src/kg_pipeline/stage_4_6.py` nay chấp nhận `supported_policies()` (gồm v3 và v4) và bắt buộc `corpus_scope.modality_scope.rule_version == policy.modality_rule_version`.
- **`S46-IMPL-02` (FIXED / TESTED):** `verify_registered_policy_decision()` trong `scripts/prepare_stage46_package.py` chuyển sang so khớp tuyệt đối theo trường (`action` thuộc tập phê duyệt, `policy_sha256 == sha`, `rule_version` khớp, từ chối mọi bản ghi có `"unapproved"`/`"rejected"`). Có test tái hiện dòng `"text_primary_scope_v1 remain unapproved"` bị từ chối.
- **`S46-IMPL-03` (FIXED / TESTED — đổi sang đánh dấu ứng viên + người xác nhận):** `modality_evidence()` **không còn tự động loại** theo ngưỡng ký tự/ảnh (trả `"MODALITY_CANDIDATE"` → `MODALITY_REVIEW_REQUIRED` / pending). Chỉ ghi `EXCLUDED_NON_TEXT_PRIMARY_MEDIA` khi có `modality_reviews` do người xác nhận kèm `raw_blob_sha256`, `reviewer_id`, `dom_locator`; nếu xung đột với content review `INCLUDE` → giữ pending `MODALITY_CONTENT_CONFLICT`.
- **`S46-IMPL-04` (FIXED / TESTED):** `export_stage46_reviews()` trong `src/kg_pipeline/review_tools.py` bắt buộc `saw_ai_proposals_before_review` (bool), `ai_exposure_scope` (khi có tiếp xúc AI), `domain_rationale` (khi `OUTSIDE_DOMAIN`), `relation_rationale` (khi `NO_RELEVANT_RELATION`), `pending_reason` (khi `PENDING`), và giữ lại thông tin tiếp xúc AI trong bản ghi xuất cho producer (`basis_json`).
- **`S46-IMPL-05` (PARTIAL / CODE DONE):** Đã lưu [`scripts/build_stage46_bundle.py`](../../../scripts/build_stage46_bundle.py) và bổ sung `git_commit`, `dirty_state`, `prepare_script_sha256` vào manifest của `scripts/prepare_stage46_package.py`. Toàn bộ 5 suite Stage 4.6 đạt **`38 passed in 37.30s`**, **`ruff check --no-cache .`: All checks passed!**. Chưa chạy `prepare_stage46_package.py` cho `m1_s46_ready_04` vì `filter_policy_v4.yaml` SHA-256 và baseline mới cho `corpus_scope.yaml 1.1.0` cần được đăng ký quyết định chính thức trước.
