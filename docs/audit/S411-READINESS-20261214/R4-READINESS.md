# Stage 4.11 · Báo cáo hoàn tất 4.11-R4 (`R4.1–R4.5`) · 14/12/2026

> **Quyết định nền:** `s411_d14_escalate_r4_approval_20261214` ([decision_log.jsonl](../../../decisions/decision_log.jsonl))
> **Trạng thái:** Runner tách lập [stage411_production.py](../../../src/kg_pipeline/stage411_production.py) đạt `IMPLEMENTED / TESTED` và đã chạy kiểm tra readiness chỉ đọc trên đủ `11.209` claim tại `outputs/m1_s411_readiness_20261214/`. **Chưa chạy Stage 4.11 Production** (dừng trước 4.11 Production và trước 4.12 `FactVersion`).

---

## 1. Kết quả kiểm tra readiness trên `3.126` bài / `11.209` claim

| Chỉ tiêu | Option 2 (Chính — D12/D14) | Option 1 (Đối chứng độ nhạy) |
|---|---:|---:|
| Bài báo đầu vào (`có claim` / `0 claim`) | `3.126` (`2.817` / `309`) | `3.126` (`2.817` / `309`) |
| Tổng claim nối 1–1 (`4.9 ↔ 4.10`) | **11.209** | **11.209** |
| `POLICY_AUTO_ACCEPT` | **10.783** | 10.973 |
| Số `LogicalFactID` duy nhất được chấp nhận | **5.918** | 6.006 |
| `PENDING_REVIEW` (`role_scope_local_v3`: Bậc 1 `93` + Bậc 2 `97`) | **190** | 0 |
| `NON_ASSERTED_NEGATED` (bảo toàn, `0` auto-retract) | 118 | 118 |
| `NON_ASSERTED_HEDGED` (bảo toàn) | 98 | 98 |
| `QUARANTINED` (`s410_structural_guards_v1` / generic) | 20 | 20 |

## 2. Kết quả xử lý 5 gói `R4.1–R4.5`

- **R4.1 (`M1-S411-001`):** `load_c6_support_policy_v2()` kiểm tra chặt `configs/c6_support_policy_v2.yaml` (`policy_sha256 = f2749e16...`, đủ 11 quan hệ không chồng lấn, từ chối YAML v1 và bản chưa `APPROVED`).
- **R4.2 (`M1-S411-002`):** `join_stage49_stage410()` nối 1–1 fail-closed `11.209/11.209` claim, khóa SHA-256 đầu vào 4.9/4.10/`role_scope.py`/`ontology.yaml`, bảo toàn đủ `10.992` `cache_key` V5 và `217` `decision_id` manual.
- **R4.3:** Tích hợp `c6_support_policy_v2` + Q7 (0 auto-retract) + `role_scope_local_v3` đóng băng + `developed_by_stage_norm_v1` + `named_attestation_v1` + đối chứng Option 1.
- **R4.4:** Runner tách lập chỉ xuất bảng Stage 4.11 (`adjudication_decisions.parquet` khớp `TABLE_SCHEMAS`, `stage411_claim_adjudication_enriched.parquet`, `non_asserted_claims.jsonl`, `pending_review_claims.jsonl`), từ chối ghi đè và dừng nghiêm ngặt trước Stage 4.12 (`0` `fact_versions.parquet`, `0` `kg_events.parquet`).
- **R4.5 (`M1-S417-003` & `M1-S417-007`):**
  - `M1-S417-003`: **`PASS`** trên `11.209/11.209` dòng (`0` `raw_blob_sha256 == quote_hash`, `0` `source_version_id == source_id`, `0` `prov__` giả).
  - `M1-S417-007`: Trên toàn bộ `1.402` claim `is_CEO_of` (`1.402/1.402` `valid_from = None`), **`1.402/1.402`** có `evidence_observed_at < atomic_vn_day_cutoff` và **`0`** ca bằng đúng cutoff (hai nhánh `<` và `<=` cho cùng kết quả trên dữ liệu hiện tại, vẫn cần đồng bộ mã trước Stage 4.17).

## 3. Điều kiện chạy Stage 4.11 Production

Mặc định `python -m kg_pipeline.stage411_production --out-dir <thư_mục_mới>` chỉ chạy readiness. Đường Production yêu cầu cờ `--execute-approved-stage411` sau phê duyệt rõ ràng của chủ dự án theo `AGENTS.md §8.2`.
