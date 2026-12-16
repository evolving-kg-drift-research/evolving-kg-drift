# Stage 4.11 · Báo cáo Readiness v2 (Đóng `M1-S411-PROD-001/002/003/004`) · 14/12/2026

> **Phạm vi:** Phương án 1 — Vá 3 lỗi hợp đồng kỹ thuật + 1 gia cố phòng thủ Q7 trong [stage411_production.py](../../../src/kg_pipeline/stage411_production.py), chạy kiểm thử hồi quy, chạy Readiness v2 chỉ đọc tại `outputs/m1_s411_readiness_20261214_v2/` + đối chiếu replay `semantic_sha256`, và **dừng nghiêm ngặt trước Stage 4.11 Production**.
> **Bảo toàn lịch sử:** Giữ nguyên `outputs/m1_s411_readiness_20261214/`, [R4-READINESS.md](R4-READINESS.md), `role_scope.py` (`role_scope_local_v3`), `configs/c6_support_policy_v2.yaml`, `decisions/decision_log.jsonl`, và toàn bộ artifact Stage 4.9/4.10 đã `VERIFIED`.

---

## 1. Các lỗi kỹ thuật đã đóng

| Mã phát hiện | Mức độ | Khắc phục đã triển khai & kiểm chứng |
|---|---|---|
| `M1-S411-PROD-001` | `HIGH` | Khóa SHA-256 `stage46_include_queue_3126.jsonl` (`86ca04a3...`), nạp đủ `3.126` văn bản từ `body_workspace`, chạy `ground_claim_exact_span()` cho đủ `11.209/11.209` claim (`0` null span), và bổ sung `subject`, `object`, `evidence_span_start`, `evidence_span_end`, `evidence_quote` vào `non_asserted_claims.jsonl` và `pending_review_claims.jsonl`. |
| `M1-S411-PROD-002` | `HIGH` | Khai báo tường minh `STAGE411_ENRICHED_SCHEMA` (47 cột, `valid_from`/`valid_to` kiểu `pa.string()` nullable, `evidence_span_start`/`end` kiểu `pa.int64()` non-null), ép schema khi ghi và kiểm tra khớp tuyệt đối trong cả readiness lẫn `verify_stage411_outputs()` (`0` cột `pa.null()`). |
| `M1-S411-PROD-003` | `MEDIUM` | Bổ sung `compute_stage411_semantic_hashes()` (loại `evaluated_at_real` khỏi hash ngữ nghĩa `adjudication_decisions`) ghi vào `summary.json` và `manifest.json`, cùng cờ CLI `--evaluated-at-real` phục vụ đối chiếu replay `INV-04`. |
| `M1-S411-PROD-004` | `LOW` | Thu hẹp `apply_s410_structural_guards()` (mâu thuẫn ngược chiều cùng bài) về riêng nhóm `ASSERTED` và đối chiếu khóa `named_attestation_keywords == NAMED_ATTESTATION_KEYWORDS`. |

## 2. Kết quả kiểm chứng (`IMPLEMENTED / TESTED`)

- **Kiểm thử hồi quy & tĩnh:**
  - `pytest tests/kg_pipeline/test_stage411_production.py tests/kg_pipeline/test_role_scope.py tests/kg_pipeline/test_r3_d13b_scorer.py`: **`36/36 PASS`** (`0` failed, `0` skipped).
  - `ruff check .`: **`All checks passed!`** (`0` lỗi).
- **Readiness v2 trên toàn bộ `3.126` bài / `11.209` claim (`outputs/m1_s411_readiness_20261214_v2/`):**
  - `mode`: `"readiness"` (`0` tệp `.parquet`/`.jsonl` Production được ghi).
  - `counts_option2_primary`: `POLICY_AUTO_ACCEPT = 10.783` (`5.918` LFID), `PENDING_REVIEW = 190`, `NON_ASSERTED_NEGATED = 118`, `NON_ASSERTED_HEDGED = 98`, `QUARANTINED = 20` (**giữ nguyên tuyệt đối** so với Readiness v1).
  - `counts_option1_comparator`: `POLICY_AUTO_ACCEPT = 10.973` (`6.006` LFID), `NON_ASSERTED_NEGATED = 118`, `NON_ASSERTED_HEDGED = 98`, `QUARANTINED = 20`.
  - `provenance_contract_m1_s417_003`: **`PASS`** (`217` manual giữ `decision_id`, `10.992` V5 giữ `cache_key`, `0` lỗi provenance).
  - `span_and_schema_contract`: **`PASS`** (`11.209/11.209` span hợp lệ, `0` null span, `0` cột `pa.null()`, `schema_exact_match = true`).
- **Đối chiếu replay độc lập `INV-04` (2 lần chạy khác `evaluated_at_real`):**
  - `overall_semantic_sha256` trùng khớp tuyệt đối: `716e5c55cad9c3eb359777b5f8bc76f8eff0d2eaa01fc83f9353bdb7e8e798fd`.

## 3. Trạng thái phê duyệt

Stage 4.11 đã **sẵn sàng đầy đủ về cả khoa học lẫn hợp đồng kỹ thuật** để chạy Production (`--execute-approved-stage411`). Hiện vẫn **dừng chờ phê duyệt chính thức của chủ dự án** theo `AGENTS.md §8.2`; Stage 4.11–4.18, G1–G5, W7, W8 tiếp tục giữ trạng thái `BLOCKED`.
