# Stage 4.12 · Báo cáo Readiness (`FactVersion` Store + `EntityMappingVersion`) · 14/12/2026

> **Quyết định nền:** `s412_d15_d18_architecture_approval_20261214` ([decision_log.jsonl](../../../decisions/decision_log.jsonl#L100), bảo toàn `prior_log_sha256 = 9607e46f244081446bb866031cbf0315d155934ee16b6e6247db1e15f16e3b79`).
> **Trạng thái:** Runner tách lập [stage412_production.py](../../../src/kg_pipeline/stage412_production.py) đạt `IMPLEMENTED / TESTED` (`35/35 pytest PASS`, `ruff` `0` lỗi) và hoàn tất kiểm tra Readiness chỉ đọc tại `outputs/m1_s412_readiness_20261214/` (`0` tệp `.parquet` Production được ghi). **Chưa chạy Stage 4.12 Production** (dừng chờ phê duyệt chủ dự án theo `AGENTS.md §8.2`).

---

## 1. Kết quả Readiness trên toàn bộ `10.783` claim đã chấp nhận (Option 2)

| Chỉ tiêu | Giá trị thực tế |
|---|---:|
| Tổng claim đầu vào Stage 4.11 (`stage411_claim_adjudication_enriched.parquet`) | `11.209` |
| `fact_versions` (`POLICY_AUTO_ACCEPT`, `ontology_version = "2.0"`) | **`10.783`** (`5.918` `FIRST_ASSERTION` + `4.865` `CORROBORATION`) |
| `supersedes_version_id != None` (quy tắc D15) | **`0`** |
| `fact_version_lineage` (`211` manual giữ `decision_id` + `10.572` V5 giữ `cache_key`) | **`10.783`** (`1.203` dòng gắn cờ `silent_edit_gt_24h`) |
| `entity_mapping_versions` (`entity_map_v2`, gom theo `casefold()`, `INV-02`) | **`5.315`** (`0` lỗi xung đột/mơ hồ `resolve_entity_mapping_at_cutoff`) |
| Cột kiểu `pa.null()` trên cả 3 schema | **`0`** |
| Xác thực trực tiếp dataclass `FactVersion` & `EntityMappingVersion` | **`10.783/10.783`** & **`5.315/5.315`** `PASS` |

## 2. Kết quả chiếu thử trong bộ nhớ qua `temporal.snapshot.build_snapshot_edges_and_support()`

Tại mốc `smoke_cutoff_utc = 2026-08-30T17:00:00.999999+00:00` (`require_accepted_clock = True`, `ontology_version = "2.0"`, dùng `provenance_map` thật từ `fact_version_lineage`):

- **Bảo toàn dòng tuyệt đối:** `9.212` `projected_support_rows` + `1.571` `exclusions` = **`10.783`** (`0` lỗi D15; toàn bộ `20` cạnh `developed_by`/`released_by` có bài củng cố sau chưa hiệu lực đều được bảo toàn).
- **Đối chiếu số cạnh chiếu được (`5.269`):**
  $$\mathbf{5.376} \text{ (`effective\_3b1\_unique\_lfids`)} \;-\; \mathbf{140} \text{ (`released\_by` nhiều `release\_edition\_key` gộp về 78 bộ ba)} \;+\; \mathbf{33} \text{ (`partners\_with` xuất hiện đủ 2 chiều `(A,B)` và `(B,A)`)} \;=\; \mathbf{5.269}$$
- **`is_CEO_of` projected edges:** **`0`** (đúng `3B-1`).
- **`M1-S417-003` provenance trên `SnapshotEdgeSupport`:** **`PASS`** (`0` `raw_blob == quote_hash`, `0` `source_version_id == source_id`, `0` `prov__` giả).
- **Ghi nhận mang sang Stage 4.17:** Có `33` cặp `partners_with` (quan hệ đối xứng) xuất hiện đủ cả hai chiều `(A, B)` và `(B, A)` trong văn bản gốc; cần xác nhận quy ước chuẩn hóa cạnh đối xứng trước Stage 4.17 Production (ở Stage 4.12, `FactVersion` giữ nguyên chiều trích xuất gốc và `logical_fact_id` đã chuẩn hóa đối xứng theo Q9).

## 3. Kiểm chứng tái lập `INV-04` & điều kiện chạy Production

- Đối chiếu replay với `ingested_at_real` khác nhau khớp tuyệt đối: `overall_semantic_sha256 = a2a741f1430c23396c25afb1f70414f975224936585d770fa41fff9d61023b2a`.
- Đường Production yêu cầu cờ `--execute-approved-stage412` sau phê duyệt rõ ràng của chủ dự án (`outputs/m1_s412_production_20261214`). Stage 4.12–4.18, `G1–G5`, `W7`, `W8`, và `H1` tiếp tục `BLOCKED`.
