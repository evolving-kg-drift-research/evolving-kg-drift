# Kiểm toán độc lập M1 Stage 4.11 → 4.18 (Preflight Audit · 14/12/2026)

> **Phạm vi:** Kiểm toán chỉ đọc mã nguồn, hợp đồng dữ liệu, cấu hình chính sách và cổng chứng nhận từ Stage 4.11 đến Stage 4.18 + W7 trong khi chủ dự án chấm mù mẫu R3 (`72` claim).
> **Bất biến bảo toàn:** Không truy cập nhãn R3, không sửa `role_scope_local_v3` / `D13b`, không sửa Stage 4.9 / Stage 4.10 đã `VERIFIED`, không chạy Stage 4.11 Production hoặc huấn luyện CRN.

---

## 1. Bảng tổng hợp 9 phát hiện đã xác minh

| Finding ID | Mức độ | Giai đoạn | Tệp ảnh hưởng | Tóm tắt |
|---|---|---|---|---|
| **M1-S411-001** | `HIGH` | 4.11 | `src/kg_pipeline/adjudicate.py:140-147,321`<br>`src/kg_pipeline/support_policy.py:77-107` | `adjudicate.py` chặn cứng thời gian 4.10 và gắn cứng C6 v1; `load_c6_support_policy()` báo lỗi `ContractError` khi nạp `c6_support_policy_v2.yaml`. |
| **M1-S411-002** | `MEDIUM` | 4.10→4.11 | `outputs/m1_s410_production_20261213/claims_temporal.parquet`<br>`outputs/m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl` | Parquet 4.10 chỉ lưu thời gian/provenance; runner 4.11 phải nối 1–1 fail-closed theo `claim_id` (`11.209/11.209`) để giữ ngữ nghĩa + `decision_id` của `217` claim manual. |
| **M1-S417-003** | `CRITICAL` | 4.12→4.17 | `src/kg_pipeline/stage_4_10_to_4_18_prod.py:794-803` | `snapshot_edge_support` gán `source_id` vào `source_version_id`, gán `evidence_text_hash` (hash trích dẫn) vào `raw_blob_sha256` và tạo chuỗi giả `prov__{cid}` thay vì nối provenance thật từ Stage 4.10. |
| **M1-S412-004** | `MEDIUM` | 4.11→4.12 | `src/kg_pipeline/stage_4_10_to_4_18_prod.py:1189-1213`<br>`src/kg_pipeline/support_policy.py:820-851` | Khác biệt mô hình hóa `CORROBORATION` (tạo `FactVersion` nối tiếp vs ghi `source_support_events`); cần khóa hợp đồng duy nhất trước 4.12 Production. |
| **M1-S414-005** | `MEDIUM` | 4.11/4.14 | `src/kg_pipeline/entity_map_v2.py`<br>`src/kg_pipeline/adjudicate.py:294`<br>`src/kg_pipeline/snapshot_runner.py:134` | `entity_map_v2` thỏa INV-02 theo cấu trúc (chỉ phụ thuộc chuỗi mention), nhưng chưa xuất bảng `entity_mapping_versions.parquet` kèm `mapping_available_at`. |
| **M1-S417-006** | `HIGH` | 4.17→4.18 | `scripts/certify_m1_production_gates.py:60,147,165`<br>`src/kg_pipeline/stage_4_10_to_4_18_prod.py:830,883` | Xung đột trực tiếp: `certify_m1_production_gates.py` đòi manifest gộp `stage_4_10_to_4_18_manifest.json` và `cleaned_up_after_dryrun=False`, trong khi nhánh Dev cấm `mode="production"` và cấm `cleanup_after=False`. |
| **M1-S418-007** | `MEDIUM` | 4.18 | `src/kg_pipeline/parity.py:87` | `verify_neo4j_parity()` gọi `f.valid_from.isoformat()` không kiểm tra `None` (vi phạm Q5(a)). `neo4j_materializer.py` an toàn nhờ dùng `verify_snapshot_set_parity()`, nhưng hàm cũ là bẫy tiềm ẩn. |
| **M1-S415-008** | `MEDIUM` | 4.15→4.17 | `src/kg_pipeline/stage_4_10_to_4_18_prod.py:762-774,1230` | `kg_events.parquet` ghi không qua `TABLE_SCHEMAS`; `1.402/1.402` `is_CEO_of` có `valid_from=None` nên chiếu `0` cạnh theo `3B-1` (khớp `G1-STRICT-3B1-CEO-ZERO`), toàn bộ cạnh KGE đến từ 10 quan hệ còn lại. |
| **M1-S410-SENS-009** | `LOW` | 4.10→4.17 | `outputs/m1_s410_production_20261213/source_audit.json` | Cần bảo toàn cờ `silent_edit_gt_24h` (`338` bài / `340` liên kết) sang bảng phân tích độ nhạy thời gian ở 4.17/M2 mà không thay đổi tập chính. |

---

## 2. Chi tiết từng phát hiện (theo chuẩn `AGENTS.md §6.1`)

### `M1-S411-001` · `HIGH` · `OPEN`
- **Affected Components/Files:** `src/kg_pipeline/adjudicate.py:140-147,321`, `src/kg_pipeline/support_policy.py:77-107`, `configs/c6_support_policy_v2.yaml`.
- **Expected Behavior / Invariant:** Runner Stage 4.11 Production phải đọc `claims_temporal.parquet` đã `VERIFIED` từ Stage 4.10 và áp dụng đúng chính sách `c6_support_policy_v2.yaml` (`AMEND-2026-007`) kết hợp kết quả `D12`/`D13b`.
- **Actual Behavior:** `_approved_temporal_inputs()` ném `ContractError` vô điều kiện; `adjudicate.py:321` gắn cứng `configs/c6_support_policy.yaml` (v1), còn `load_c6_support_policy()` từ chối `c6_support_policy_v2.yaml` vì v2 không có các khóa v1 (`policy_id`, `relation_policies`, `independence_rule`, `acceptance_modes`).
- **Evidence:** Kiểm tra phân bố `event_stage` trên toàn bộ `11.209` claim sạch trong `outputs/m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl`:
  - `acquired_by`: `116/116` `None`; `integrated_into`: `438/438` `None`.
  - `developed_by`: `419 COMPLETED`, `3.286 ONGOING`.
  - `released_by`: `1.181 COMPLETED`, `46 ANNOUNCED` (`PUBLISHER=1.170`, `ANNOUNCER=57`).
  - `is_CEO_of`: `1.402/1.402` `valid_from=None`, `event_stage=None`.
  - `works_at`: `2.963/2.963` `event_stage=None`.
- **Root Cause:** C6 v1 (`c6_support_policy.yaml`) đòi `acquired_by` ∈ `[COMPLETED, CLOSED, EFFECTIVE]` và `integrated_into` ∈ `[EFFECTIVE]`; chạy mù C6 v1 trên dữ liệu V5 sẽ loại bỏ `100%` hai quan hệ này.
- **Proposed Minimal Fix:** Xây dựng runner Stage 4.11 Production tách lập (`stage411_production.py` tương tự `stage410_production.py`) đọc trực tiếp `c6_support_policy_v2.yaml` + `claims_temporal.parquet` + `role_scope_local_v3` (sau khi có phán quyết `D13b`).
- **Regression Tests:** Kiểm thử hợp đồng nạp C6 v2, bảo toàn `acquired_by`/`integrated_into` khi `event_stage=None`, chuẩn hóa `developed_by_stage_norm_v1`, loại `released_by` `ANNOUNCER`/`ANNOUNCED`, và đối chứng Lựa chọn 1 vs Lựa chọn 2.
- **Remaining Blockers:** Chờ phán quyết `D13b` trên mẫu mù R3.

### `M1-S411-002` · `MEDIUM` · `OPEN`
- **Affected Components/Files:** `outputs/m1_s410_production_20261213/claims_temporal.parquet`, `outputs/m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl`.
- **Expected Behavior / Invariant:** Ánh xạ 1–1 không mất mát giữa dữ liệu thời gian 4.10 và dữ liệu ngữ nghĩa/provenance 4.9 (`11.209/11.209` `claim_id`).
- **Actual Behavior:** Parquet 4.10 không chứa `subject`, `object`, `relation_id`, `attributes`, `decision_id`, `cache_key`.
- **Proposed Minimal Fix:** Thực hiện phép nối fail-closed theo `claim_id` trong runner 4.11 Production, đối chiếu SHA-256 của cả hai đầu vào, bảo toàn `extractor_version`, `cache_key` (`10.992` V5) và `decision_id` (`217` manual).
- **Regression Tests:** Test nối 1–1, chặn fail-closed khi thiếu hoặc trùng `claim_id` hoặc lệch `evidence_text_hash`.

### `M1-S417-003` · `CRITICAL` · `OPEN`
- **Affected Components/Files:** `src/kg_pipeline/stage_4_10_to_4_18_prod.py:794-803`.
- **Expected Behavior / Invariant:** `snapshot_edge_support.parquet` phải truy vết trực tiếp về `winning_provenance_id`, `source_version_id` thật và HTML `raw_blob_sha256` đã xác minh từ Stage 4.10 (`evidence_time_provenance.parquet`), kèm nguồn gốc `decision_id`/`cache_key` của từng claim.
- **Actual Behavior:** Nhánh Dev tạo chuỗi giả `"provenance_id": f"prov__{cid}"`, ghi `source_id` (`"vnexpress_sohoa"`) vào cột `source_version_id`, và ghi `evidence_text_hash` (hash trích dẫn) vào cột `raw_blob_sha256`.
- **Evidence:** Đọc trực tiếp `src/kg_pipeline/stage_4_10_to_4_18_prod.py:797-802`.
- **Root Cause:** Nhánh Dev hợp nhất không đọc `evidence_time_provenance.parquet` từ Stage 4.10.
- **Proposed Minimal Fix:** Trong đường Production 4.11→4.17 tách lập, truyền thẳng `winning_provenance_id`, `source_version_id`, `raw_blob_sha256` (HTML), `retrieval_id` từ Stage 4.10 vào `FactVersion` / `snapshot_edge_support`, đồng thời lưu bảng `claim_lineage` có `decision_id`/`cache_key` cho `217` claim manual.
- **Regression Tests:** Kiểm thử khẳng định `raw_blob_sha256 != evidence_text_hash` và khớp `evidence_time_provenance.parquet` 100%.

### `M1-S412-004` · `MEDIUM` · `OPEN`
- **Affected Components/Files:** `src/kg_pipeline/stage_4_10_to_4_18_prod.py:1189-1213`, `src/kg_pipeline/support_policy.py:820-851`.
- **Expected Behavior / Invariant:** Chính sách `corroboration_policy` (`c6_support_policy_v2.yaml:112-117`) yêu cầu corroboration không phát sinh `kg_event` mới và bảo toàn provenance append-only.
- **Actual Behavior:** Hai nhánh cài đặt khác nhau (`FactVersion` nối tiếp với `revision_type="CORROBORATION"` vs `source_support_events`).
- **Proposed Minimal Fix:** Khóa một chuẩn duy nhất cho Stage 4.11–4.12 Production tương thích `TABLE_SCHEMAS["fact_versions"]` và `snapshot_edge_support`, xác nhận `emit_kg_event_on_corroboration = false`.

### `M1-S414-005` · `MEDIUM` · `OPEN`
- **Affected Components/Files:** `src/kg_pipeline/entity_map_v2.py`, `src/kg_pipeline/adjudicate.py:294`, `src/kg_pipeline/snapshot_runner.py:134`.
- **Expected Behavior / Invariant:** INV-02 (`mapping_available_at <= snapshot_cutoff`) và bảng `entity_mapping_versions.parquet` đầy đủ.
- **Actual Behavior:** `entity_map_v2.py` thuần hàm theo từng chuỗi mention (không rò rỉ tương lai theo bản chất), nhưng nhánh Dev chưa xuất `entity_mapping_versions.parquet`.
- **Proposed Minimal Fix:** Xuất `entity_mapping_versions.parquet` từ Stage 4.11/4.14 Production với `entity_map_version="entity_map_v2"` và `mapping_available_at` bằng thời điểm quan sát sớm nhất của mention (hoặc mốc phát hành quy tắc tất định).

### `M1-S417-006` · `HIGH` · `OPEN`
- **Affected Components/Files:** `scripts/certify_m1_production_gates.py:60,147,165`, `src/kg_pipeline/stage_4_10_to_4_18_prod.py:830,883`, `src/kg_pipeline/neo4j_materializer.py`.
- **Expected Behavior / Invariant:** Chứng nhận cổng G1/G2 Production từ chuỗi artifact tách lập từng stage (`4.10 → 4.18`), bảo toàn `articles_processed = 3.126` (gồm `309` bài không có claim sau 4.9) và Neo4j parity 10/10 thật (`INV-05`).
- **Actual Behavior:** `certify_m1_production_gates.py` đòi manifest gộp `stage_4_10_to_4_18_manifest.json` và `cleaned_up_after_dryrun == False`, xung đột trực tiếp với khóa chặn `mode="production"` và `cleanup_after=False` của nhánh Dev.
- **Proposed Minimal Fix:** Stage 4.18 Production dùng `src/kg_pipeline/neo4j_materializer.py` (`KGMaterializationOwner` + `verify_snapshot_set_parity`); cập nhật `certify_m1_production_gates.py` đọc manifest chuỗi stage tách lập.

### `M1-S418-007` · `MEDIUM` · `OPEN`
- **Affected Components/Files:** `src/kg_pipeline/parity.py:87`.
- **Expected Behavior / Invariant:** Q5(a) cho phép `valid_from = None`.
- **Actual Behavior:** `f.valid_from.isoformat()` ném `AttributeError` khi `valid_from is None`. (`neo4j_materializer.py` không gọi hàm này nên an toàn, nhưng cần vá tránh lỗi tiềm ẩn.)
- **Proposed Minimal Fix:** Sửa thành `f.valid_from.isoformat() if f.valid_from else None` kèm unit test.

### `M1-S415-008` · `MEDIUM` · `OPEN`
- **Affected Components/Files:** `src/kg_pipeline/stage_4_10_to_4_18_prod.py:762-774,1230`.
- **Expected Behavior / Invariant:** Mọi bảng Parquet đều đối chiếu `TABLE_SCHEMAS`; `3B-1` loại `is_CEO_of` thiếu `valid_from` (`1.402/1.402`).
- **Actual Behavior:** `kg_events.parquet` ghi không qua schema rõ ràng; cần kiểm tra số lượng sự kiện trên 10 quan hệ còn lại đủ điều kiện chia `event_balanced_10` ở Stage 4.15.

### `M1-S410-SENS-009` · `LOW` · `OPEN`
- **Affected Components/Files:** `outputs/m1_s410_production_20261213/source_audit.json`.
- **Expected Behavior / Invariant:** Giữ nguyên tập chính, nhưng chuyển tiếp cờ `silent_edit_gt_24h` (`338` bài / `340` liên kết) sang bảng nhạy cảm ở Stage 4.17/M2.

---

## 3. Kiểm toán nhanh điều kiện mở G1–G5 & W7

- **W7 (`scripts/verify_w7.py`):** `configs/protocol_v1.yaml` vẫn ở `v1-draft` (chưa khóa `TO_BE_FROZEN`), cây Git hiện đang `dirty` (cần commit sạch trước khi gắn tag `protocol-v1-frozen`).
- **M2 CRN (`B1/B2`):** Ngân sách đầy đủ `~41,72 giờ` tiếp tục **tạm hoãn** cho đến khi Stage 4.11–4.17 Production cho thấy cấu trúc tăng trưởng KG thật trên `3.126` bài.
- **Trạng thái cổng:** Stage 4.9 `VERIFIED`, Stage 4.10 `VERIFIED`; Stage 4.11–4.18, G1–G5, W7, W8 tiếp tục **`BLOCKED`**.
