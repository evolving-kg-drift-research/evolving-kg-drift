# M1-RETRIEVAL-F3-01 — Tách sự kiện thu nhận thật khỏi metadata tham chiếu blob (F3 & F3-REVIEW-01..03)

- **Ngày:** 2026-12-01 / 2026-12-02
- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (`NEW_RUN_ONLY`; đã khép cả ba finding review `F3-REVIEW-01`, `F3-REVIEW-02`, `F3-REVIEW-03` sau kiểm thử; chưa `EXECUTED` / `VERIFIED` trên run production thật).
- **Quyết định đã ghi (`decisions/decision_log.jsonl`):**
  - Dòng 52: `m1_retrieval_f3_01_fetch_vs_metadata_separation_20261201` (`NEW_RUN_ONLY`).
  - Dòng 53: `m1_retrieval_f3_review_01_classification_refinement_20261201` (`b18688a34c50a3ac2fd4c35857b529330e145f95be70e59c5cdc70ebb623b59a`; lịch sử log giữ nguyên vẹn).
- **Ngân sách mạng:** `0` request. **Chưa đụng:** part `v3.1`, artifact `S410` (`304/319`, `c09e99ea…`), guard `Stage 4.11`, `Gate A`, `G1/G2`, `data/locked_test/`, `config/schema.yaml` (`30e72b1b…d0d2`).

## 1. Nguyên nhân gốc rễ (F3 và ba finding review)

1. **F3 ban đầu:** [`scan_acquisition_evidence()`](../../../src/kg_pipeline/inventory.py) từng coi mọi object có khóa hash thuộc `HASH_FIELDS` là một dòng `retrievals`, khiến manifest kiểm kê (`raw_hash_manifest.json`), báo cáo migration (`migration_transfer_report.json`) và log discovery (`discovery_log.jsonl`) đi vào `retrievals` và `source_versions`.
2. **`F3-REVIEW-01` (MEDIUM — dấu hiệu fetch quá rộng):** Phiên bản đầu chấp nhận `status="PASS"`, `provenance_status` hoặc `event_id` đứng riêng là `FETCH_EVENT`.
3. **`F3-REVIEW-02` (MEDIUM — tên file lấn át nội dung):** Chuỗi tên file rộng `"inventory"` / `"report"` chạy trước đánh giá nội dung làm loại nhầm record fetch hợp lệ trong `logs/acquisition_inventory.jsonl`.
4. **`F3-REVIEW-03` (MEDIUM — đồng hồ metadata đi kèm làm fetch hợp lệ bị gắn conflict):** `has_non_fetch_marker` từng gộp cả `non_fetch_time_field` (`ingested_at_real`, `discovered_at_real`, v.v.) vào kiểm tra xung đột với `has_fetch_contract`, khiến record fetch hợp lệ (`ATTEMPT_OUTCOME`, `SUCCESS`, HTTP 200, `retrieved_at_real`) mang thêm `ingested_at_real` hoặc `discovered_at_real` bị loại nhầm thành `CONFLICTING_EVIDENCE`.

## 2. Quy tắc F3 và thiết kế phân loại hai trục

Không thay đổi schema (`config/schema.yaml`, `TABLE_SCHEMAS` giữ nguyên) và không thêm bảng mới. Trong `src/kg_pipeline/inventory.py` (`SHA-256: 664e2f7b9137f66e3286bddcacbc9fa7911d1afe47235500dc54d8543a66f308`), `_artifact_contract_role()` và `_classify_evidence_record()` tách biệt:

- **Trục 1 — Hợp đồng artifact hẹp (không dùng substring rộng `"inventory"` / `"report"`):**
  - `NON_FETCH_ARTIFACT` chỉ áp dụng cho hợp đồng metadata đã biết (`raw_hash_manifest*`, `raw_hash_audit*`, `raw_inventory.json`, payload `raw_hash_manifest_v1` / `entry_scope_rule`+`raw_blob_scope`, `migration_transfer_report*`, `stage_4_3_*_report.json`, `input_readiness_report.json`, `attempt_reconciliation.json`, `discovery_log*`, `discovered_urls*`, `archive_candidates*`, hoặc tệp non-acquisition dưới `data/stage_4_3_runs/`).
  - `ACQUISITION_ARTIFACT` cho tệp hợp đồng acquisition (`acquisition*.json*`, `raw_acquisition*.jsonl`, `acquisition_attempts_wal.jsonl`), nên `logs/acquisition_inventory.jsonl` không bị loại theo tên.
- **Trục 2 — Bằng chứng record & phân loại 4 đầu ra:**
  1. **`FETCH_EVENT` (vào `retrievals` & `source_versions`):** yêu cầu hợp đồng producer nhận diện (`ATTEMPT_OUTCOME`/fetch `event_type`, `acquisition_event_id`/`retrieval_id`, `provenance_status` acquisition) hoặc cấu trúc acquisition tương quan (`retrieved_at_real` kèm ngữ cảnh fetch; `SUCCESS`/`FAILURE`/HTTP kèm `source_id`+URL; hoặc `ACQUISITION_ARTIFACT` có `source_id`+URL+ID). `status="PASS"`, `event_id`, `final_url` hay hash đứng riêng **không** tự thành fetch.
     - **`F3-REVIEW-03`:** Record đã có căn cứ fetch hợp lệ **không** bị chuyển thành conflict khi mang thêm `ingested_at_real`, `discovered_at_real` hay timestamp metadata khác; `_recovery_row()` vẫn giữ `retrieved_at_real` và **không** thay thế bằng mốc ingestion/discovery.
     - Sự kiện fetch thật thiếu timestamp vẫn giữ với `PARTIAL_ACQUISITION_EVIDENCE_TIME_UNKNOWN` (`strict=False`); hai lần fetch khác nhau cùng blob vẫn là hai sự kiện; **F4** chưa gộp trong đợt này.
  2. **`CONFIRMED_NON_FETCH` (loại khỏi `retrievals`/`source_versions`, giữ trong `provenance_recovery_ledger`):** bản ghi có khai báo loại non-fetch (`has_explicit_non_fetch_type`), bản ghi **chỉ** có timestamp metadata mà thiếu căn cứ fetch (`has_non_fetch_time_only`), hoặc thuộc `NON_FETCH_ARTIFACT` sạch → `field_name="non_fetch_blob_reference"`, `recovery_status="NON_FETCH_METADATA:<category>"`.
  3. **`UNVERIFIED_INSUFFICIENT_BASIS` (loại khỏi `retrievals`/`source_versions`, giữ trong `provenance_recovery_ledger`):** bản ghi thiếu căn cứ xác nhận fetch (`status="PASS"`, `event_id` chung, `final_url` đứng riêng, catalog trơn) → `field_name="unclassified_blob_reference"`, `recovery_status="INSUFFICIENT_FETCH_EVIDENCE_UNVERIFIED"`.
  4. **`CONFLICTING_EVIDENCE` (loại khỏi `retrievals`/`source_versions`, ghi nhận cần xem xét ở cả hai ledger):** chỉ kích hoạt khi mâu thuẫn tường minh về loại sự kiện (`has_explicit_non_fetch_type` như `event_type="DISCOVERY"` hoặc `status="DISCOVERED"` đi kèm `has_fetch_contract`) hoặc mâu thuẫn hợp đồng artifact (`NON_FETCH_ARTIFACT` chứa record fetch, hoặc `ACQUISITION_ARTIFACT` chứa loại sự kiện non-fetch ngoài `ATTEMPT_STARTED` trong WAL) → `provenance_recovery_ledger` (`field_name="conflicting_blob_reference"`, `recovery_status="CONFLICTING_EVIDENCE_NEEDS_REVIEW"`) và `missing_coverage_ledger` (`issue_type="CONFLICTING_FETCH_VS_METADATA_EVIDENCE"`, `severity="REVIEW"`, `blocks_strict_input=False`).
- **Downstream:** `source_versions`, `document_memberships.retrieval_ids_json`, `raw_source_versions`, `source_revision_edges` và `coverage_ledger` dựng từ `recovery_rows` sau phân loại nên không có tham chiếu mồ côi. Khi blob không có sự kiện fetch thật nào khác, `raw_inventory` giữ `UNRESOLVED_NO_ACQUISITION_EVIDENCE` và `missing_coverage_ledger` ghi `UNRESOLVED_ACQUISITION_PROVENANCE` (`blocks_strict_input=True`).

### Tệp đã thay đổi
- `src/kg_pipeline/inventory.py` (`_artifact_contract_role`, `_classify_evidence_record`: tách `has_explicit_non_fetch_type` khỏi `has_non_fetch_time_only`, `scan_acquisition_evidence`, `run_inventory`)
- `tests/kg_pipeline/test_inventory.py` (3 test F3 + 5 test `F3-REVIEW-01..03`, gồm ca fetch hợp lệ có thêm `ingested_at_real` / `discovered_at_real` và hồi quy metadata-only / conflict tường minh)
- `decisions/decision_log.jsonl` (dòng 52 và 53; không sửa thêm trong đợt `F3-REVIEW-03`)
- `docs/audit/M1-RETRIEVAL-F3-01/REPORT.md` (báo cáo này)
- `docs/PROGRESS.md` (cập nhật mục `M1-RETRIEVAL-F3-01`)

## 3. Kết quả kiểm chứng

| Kiểm tra | Môi trường | Kết quả | Ghi chú |
|---|---|---|---|
| TDD RED `F3-REVIEW-03` (`pytest tests/kg_pipeline/test_inventory.py -k "test_f3_review_03"`) | WSL `Python 3.11.18` | `1 failed, 29 deselected` | Xác nhận 2 fetch kèm `ingested_at_real` / `discovered_at_real` bị loại (`0 == 2`) trước sửa |
| TDD GREEN F3 + review (`pytest tests/kg_pipeline/test_inventory.py -k "test_f3_"`) | WSL `Python 3.11.18` | **`8 passed, 22 deselected`** | 83,93s sau sửa `inventory.py` |
| 11 suite `kg_pipeline` (`test_inventory`, `test_recovery_inventory`, `test_retrieval_timestamps`, `test_retrieval_strict_contract`, `test_retrieval_evidence_files`, `test_acquisition_attempts`, `test_gate_a`, `test_gate_history`, `test_source_revision_edges`, `test_typed_contract_audit`, `test_run_fingerprints`) | WSL `Python 3.11.18` | **`169 passed`** | 480,40s; chạy tuần tự sau cùng chỉnh sửa code, 0 fail, 0 skip |
| Kiểm chỉ đọc `v3.1` (`docs/audit/M1-RETRIEVAL-01/v31_read_only_check.py.txt`) | WSL `Python 3.11.18` | `20.698` dòng/bảng (`5.271` strict); `0` lỗi liên kết (`files=False`); `5.271` `EVIDENCE_FILE_MISSING` (`files=True`) | Chỉ xác minh tương thích đọc `v3.1`; `5.271` là lỗi tham chiếu chưa kiểm được do thiếu file nguồn |
| `audit-schema` (`python -m kg_pipeline --repo-root . audit-schema`) | WSL `Python 3.11.18` | **`8/20 PASS`**, tổng thể **`BLOCKED`**, exit `2` | Độ phủ hợp đồng bảng (không phải % hoàn thành nghiên cứu); hash schema `30e72b1b…d0d2` |
| `ruff check --no-cache .`, `git diff --check`, `verify_w1 --ci`, `verify_g1 --ci --code-checks`, `verify_w7 --ci`, `s410_repro_catalog.py check` | Windows sandbox | **PASS / exit `0`** | `G1` báo `[CODE_CONFORMANCE_PASS]` (`4 passed`), không chứng nhận G1 khoa học; bundle `143/143` |

## 4. Giới hạn và bước tiếp theo

1. **Chưa kiểm chứng trên dữ liệu production thật:** Cây bằng chứng nguồn (`data/stage_4_3_runs/`, `data/stage_4_4_runs/`) vắng mặt trên checkout, nên chưa chạy được producer mới trên dữ liệu thô thật và chưa đo tác động định lượng trên corpus gốc.
2. **Ý nghĩa kiểm tra `v3.1`:** Hai part `v3.1` giữ nguyên byte (`retrievals.parquet`: `23d67689…`, `source_versions.parquet`: `065a2477…`); kết quả chỉ xác minh tương thích đọc lại dưới hợp đồng hiện hành.
3. **Rủi ro còn mở:** Thiếu cây bằng chứng nguồn trên đĩa và bundle `outputs/s410_repro_inputs/s410_repro_inputs.zip` chưa có bản lưu độc lập.
4. **Bước kế tiếp:** Chuyển sang **F4** — xử lý một lần fetch xuất hiện trong nhiều tệp log (chỉ gộp theo căn cứ cùng sự kiện trong phạm vi định danh producer/run, giữ đủ mọi locator, phát hiện mâu thuẫn nội dung cùng định danh, phiên bản hóa quy tắc ID và áp dụng `NEW_RUN_ONLY`).
