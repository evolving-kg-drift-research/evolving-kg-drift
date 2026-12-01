# M1-RETRIEVAL-F4-01 — Gộp sự kiện thu nhận qua nhiều log và kiểm chứng đa tham chiếu (F4)

- **Ngày:** 2026-12-02
- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (`NEW_RUN_ONLY`; chưa `EXECUTED` / `VERIFIED` trên run production thật).
- **Quyết định đã ghi (`decisions/decision_log.jsonl`, dòng 54):** `m1_retrieval_f4_01_event_identity_and_multi_log_merge_20261202` (`NEW_RUN_ONLY`; bảo toàn nguyên vẹn prefix `97.034` byte SHA-256 `b18688a34c50a3ac2fd4c35857b529330e145f95be70e59c5cdc70ebb623b59a`; hash mới `976376ac44f09c5ff3af6bb5bbc0e36461ef54610cc5a4926d9e50c695ee7aaf`).
- **Quy tắc định danh sự kiện:** `RETRIEVAL_IDENTITY_RULE_VERSION = "retrieval_event_identity_v1"`.
- **Ngân sách mạng:** `0` request. **Chưa đụng:** part `v3.1` (`23d67689…`, `065a2477…`), artifact `S410` (`304/319`, `c09e99ea…`), guard `Stage 4.11`, `Gate A` / `G1` / `G2` production, `data/locked_test/`, `config/schema.yaml` (`30e72b1b…d0d2`).

## 1. Nguyên nhân gốc rễ (F4)

Trong `src/kg_pipeline/acquisition.py`, một lần fetch thành công được ghi vào cả retrieval log (`logs/raw_acquisition_log.jsonl`) và WAL (`logs/acquisition_attempts_wal.jsonl`, bản ghi `ATTEMPT_OUTCOME`). Hai bản ghi có cùng `attempt_id`, nhưng `retrieval_record` trước đây thiếu `run_id` và hai bản ghi khác cấu trúc/vị trí lưu. Trong `src/kg_pipeline/inventory.py`, `_recovery_row()` luôn băm `evidence_path`, `evidence_locator` và `evidence_record_sha256` vào `retrieval_id`, khiến cùng một lần fetch trở thành hai dòng `retrievals` và hai dòng `source_versions`.

## 2. Thiết kế triển khai theo 5 quy tắc đã chốt

1. **Hợp đồng producer hiện có (`src/kg_pipeline/acquisition.py`, `SHA-256: 87fbd967a37b8f40dd2f1dc3db1ba6ad9cfafdfcef7001f9a079c095a3109287`):**
   - Bổ sung `"run_id": run_id` vào `retrieval_record` ghi ra `logs/raw_acquisition_log.jsonl` để cả retrieval log và WAL cùng mang cặp `(run_id, attempt_id)` tường minh cho run mới.
2. **Chỉ gộp khi có căn cứ cùng sự kiện theo phạm vi run (`src/kg_pipeline/inventory.py`, `SHA-256: 3aa8f49fac36ca31984af4e5ac4148bf556927d562890bdb6d9d37bed3834d20`):**
   - `_extract_event_identity()` trích khóa `(run_scope, id_namespace, event_identifier)` từ `run_id` tường minh (hoặc thư mục `data/stage_4_4_runs/<run_dir>/` khi không có `run_id` nội dòng) và định danh sự kiện producer (`attempt_id`, `acquisition_event_id`, `retrieval_id`, `request_id`, `event_id`).
   - Không gộp chỉ vì cùng blob hash, URL hoặc timestamp; cùng `attempt_id` cục bộ ở hai `run_id` khác nhau (`run_alpha` vs `run_beta`) vẫn là hai retrieval tách biệt.
   - Bản ghi thiếu `run_scope` hoặc thiếu định danh sự kiện được giữ riêng với `retrieval_id` gắn vị trí và ghi lý do vào `provenance_recovery_ledger` (`field_name="event_identity_basis"`, `recovery_status="EVENT_IDENTITY_INSUFFICIENT_KEPT_SEPARATE"`).
3. **Kiểm tra nhất quán trước khi gộp (`_reconcile_event_candidates()`):**
   - Đối chiếu `raw_blob_sha256`, `source_id`, `requested_url`, `final_url`, `retrieved_at_real` (so theo UTC instant), `archive_datetime` (so theo UTC instant) và outcome (`strict_source_input_eligible`, `provenance_status`, `http_status`, `error`, `failure_reason`).
   - Nếu có bất kỳ sai lệch nào trong cùng khóa sự kiện: **không gộp**, không chọn bản thắng/bản đầu tiên; đánh dấu toàn bộ nhóm `strict_source_input_eligible=False` (`provenance_status="acquisition_success_v2:CONFLICTING_EVENT_EVIDENCE"`), ghi blocker `CONFLICTING_EVENT_IDENTITY_EVIDENCE` (`severity="BLOCKER"`, `blocks_strict_input=True`) vào `missing_coverage_ledger` và ghi từng bản ghi vào `provenance_recovery_ledger` (`recovery_status="CONFLICTING_EVENT_EVIDENCE_BLOCKED"`).
4. **Giữ đủ mọi bằng chứng và kiểm chứng có cấu trúc (`src/kg_pipeline/retrieval_evidence.py`, `SHA-256: da46e30e05d92172c1824bfe9ebf59b4afc706fa1fc08385dc8cec4f3ef07b98` & `src/kg_pipeline/gates.py`, `SHA-256: a076352180e23396023b0a1a348f1be782c2cc41ded2f4fc6c8318a7646a8199`):**
   - Với nhóm sự kiện nhất quán, `retrieval_id` chỉ băm `(RETRIEVAL_IDENTITY_RULE_VERSION, run_scope, id_namespace, event_identifier)` nên bất biến khi đảo thứ tự quét log; tham chiếu đại diện chọn tất định theo `(evidence_path, evidence_locator, evidence_record_sha256)` và không vá chắp trường thiếu giữa các record.
   - Mọi tham chiếu `PRIMARY` và `CORROBORATING` của retrieval đã gộp được lưu có cấu trúc trong `provenance_recovery_ledger` (`field_name="retrieval_evidence_reference"`, `recovered_value=retrieval_id`, các cột `evidence_path`, `evidence_locator`, `evidence_file_sha256`, kèm JSON chuẩn `canonical_json` chứa `evidence_record_sha256`, `event_identity_key`, `run_scope`, `id_namespace`, `event_identifier`, `rule_version`, `role` trong `reason`).
   - `verify_retrieval_evidence()` nhận thêm `provenance_recovery_ledger` (và được `Gate A A-004` truyền trực tiếp trong `gates.py`), fail-closed với `EVIDENCE_REF_INVALID_METADATA`, `EVIDENCE_REF_ORPHAN_RETRIEVAL`, `EVIDENCE_REF_BLOB_MISMATCH`, `EVIDENCE_REF_DUPLICATE_LOCATOR`, `EVIDENCE_REF_PRIMARY_MISMATCH`, cùng kiểm tra file hash, locator, record hash, blob link và nhất quán trường/UTC trên từng bản ghi bổ trợ.
   - **Bổ sung `M1-RETRIEVAL-F4-REVIEW-01` (khép finding `F4-REVIEW-01`):** `_parse_reference_metadata()`, `_load_and_check_evidence_reference()`, `_check_corroborating_ledger()` và `_load_canonical_review()` dùng chung trực tiếp logic producer (`RETRIEVAL_IDENTITY_RULE_VERSION`, `_extract_event_identity`, `outcome_block`, `_candidate_consistency_fields`, `CANONICAL_REVIEW`, `V31_REVIEW_SHA256`, `canonical_json`, `stable_id`) để:
     1. Kiểm tra `rule_version` (`EVIDENCE_REF_UNSUPPORTED_RULE_VERSION`), tính lại `event_identity_key` và `retrieval_id = stable_id("retrieval", ...)` (`EVIDENCE_REF_EVENT_IDENTITY_MISMATCH`), kiểm tra khớp `role` ↔ `recovery_status` (`EVIDENCE_REF_ROLE_MISMATCH`);
     2. Bắt buộc đúng `1` bản ghi `PRIMARY` trong mỗi nhóm `retrieval_evidence_reference` (`EVIDENCE_REF_PRIMARY_COUNT`) và khóa `(rule_version, event_identity_key, run_scope, id_namespace, event_identifier)` đồng nhất giữa các thành viên (`EVIDENCE_REF_GROUP_IDENTITY_MISMATCH`), trong khi vẫn tương thích ngược khi `provenance_recovery_ledger is None` hoặc không có dòng `retrieval_evidence_reference`;
     3. Khi `files=True` và bản ghi hợp lệ trên đĩa (ngay cả khi attacker cập nhật đúng `evidence_file_sha256` + `evidence_record_sha256`), tính lại `_extract_event_identity(ev_path, record)` để phát hiện mọi bản ghi bổ trợ lệch `attempt_id` hoặc `run_id` (`EVIDENCE_REF_EVENT_IDENTITY_MISMATCH`), kiểm tra `outcome_block()` (`EVIDENCE_REF_OUTCOME_BLOCKED`) và đối chiếu vector `outcome` qua `_candidate_consistency_fields()["outcome"]` trong cả nhóm (`EVIDENCE_REF_OUTCOME_CONFLICT`, ví dụ `status="FAILURE"`, `http_status=500`, hoặc `201` vs `200`).
5. **Downstream nhất quán:** `source_versions`, `document_memberships.retrieval_ids_json`, `raw_source_versions`, `source_revision_edges` và `coverage_ledger` dựng từ tập `retrievals` sau gộp nên số đếm phản ánh đúng số sự kiện và không có tham chiếu mồ côi.

### Tệp đã thay đổi / tạo mới
- `src/kg_pipeline/acquisition.py` (ghi thêm `run_id` vào `retrieval_record`)
- `src/kg_pipeline/inventory.py` (`RETRIEVAL_IDENTITY_RULE_VERSION`, `_extract_event_identity`, `_utc_comparable_timestamp`, `_candidate_consistency_fields`, `_reconcile_event_candidates`, cập nhật `scan_acquisition_evidence` và `run_inventory`)
- `src/kg_pipeline/retrieval_evidence.py` (`_check_evidence_reference`, `_load_and_check_evidence_reference`, `_parse_reference_metadata`, `_load_canonical_review`, `_check_corroborating_ledger`, kiểm chứng `provenance_recovery_ledger` trong `verify_retrieval_evidence` gồm cả đợt `F4-REVIEW-01`)
- `src/kg_pipeline/gates.py` (truyền `provenance_recovery_ledger` vào `verify_retrieval_evidence` ở `A-004`)
- `tests/kg_pipeline/test_inventory.py` (4 hàm test / 9 ca F4: gộp retrieval log + WAL giữ đủ 2 locator, giữ riêng fetch khác nhau trên cùng blob và cùng local ID khác run, chặn 6 loại xung đột cùng khóa, giữ riêng bản ghi thiếu `run_id` kèm lý do và kiểm tra bất biến thứ tự/UTC)
- `tests/kg_pipeline/test_retrieval_evidence_files.py` (`test_corroborating_evidence_references_are_verified_for_file_hash_record_and_consistency` + 3 test `F4-REVIEW-01`: `test_f4_review_rejects_corroborating_tamper_with_valid_hashes`, `test_f4_review_rejects_bad_identity_metadata_and_group_structure`, `test_f4_review_preserves_distinct_fetches_same_blob_and_pre_f4_compatibility`)
- `decisions/decision_log.jsonl` (nối thêm dòng 54 ở đợt `M1-RETRIEVAL-F4-01`; giữ nguyên trong `M1-RETRIEVAL-F4-REVIEW-01`)
- `docs/audit/M1-RETRIEVAL-F4-01/REPORT.md` (báo cáo này)
- `docs/PROGRESS.md` (cập nhật mục `M1-RETRIEVAL-F4-01`)

## 3. Kết quả kiểm chứng

| Kiểm tra | Môi trường | Kết quả | Ghi chú |
|---|---|---|---|
| TDD RED F4 (`test_inventory.py` + `test_retrieval_evidence_files.py -k "test_f4_ or corroborating"`) | WSL `Python 3.11.18` | `9 failed, 1 passed, 53 deselected` | 112,35s; xác nhận các ca F4 fail trước khi sửa code |
| TDD RED `F4-REVIEW-01` (`tests/kg_pipeline/test_retrieval_evidence_files.py`) | WSL `Python 3.11.18` | `3 failed, 24 passed` | Xác nhận bản ghi giả mạo `attempt_id`/`run_id`/`outcome` (đủ hash) và `rule_version` sai chưa bị chặn trước khi sửa `retrieval_evidence.py` |
| `tests/kg_pipeline/test_retrieval_evidence_files.py` sau khi sửa `retrieval_evidence.py` | WSL `Python 3.11.18` | **`27 passed`** | 136,40s; 0 fail, 0 skip (bao gồm UTC-equivalent `+00:00`/`+07:00`, `files=False` & `files=True`, pre-F4 backward compatibility) |
| Toàn bộ thư mục `tests/kg_pipeline/` sau cùng chỉnh sửa | WSL `Python 3.11.18` | **`501 passed`** | 1201,10s; 0 fail, 0 skip |
| Kiểm chỉ đọc `v3.1` qua `verify_retrieval_evidence()` | WSL `Python 3.11.18` | `5.271` strict, `0` `retrieval_evidence_reference`; `0` lỗi liên kết (`files=False`); `5.271` `EVIDENCE_FILE_MISSING` (`files=True`) | Chỉ xác minh tương thích ngược `v3.1`; chưa chứng minh run production thật |
| `audit-schema` (`audit_machine_contract`) | WSL `Python 3.11.18` | **`8/20 PASS`**, tổng thể **`BLOCKED`** | Độ phủ hợp đồng bảng (không phải % hoàn thành nghiên cứu); hash schema `30e72b1b…d0d2` |
| `ruff check --no-cache .`, `git diff --check src/kg_pipeline/retrieval_evidence.py tests/kg_pipeline/test_retrieval_evidence_files.py`, `verify_w1 --ci`, `verify_g1 --ci --code-checks`, `verify_w7 --ci`, `s410_repro_catalog.py check` | Windows sandbox | **PASS / exit `0`** | `G1` báo `[CODE_CONFORMANCE_PASS]` (`4 passed`), không chứng nhận G1 khoa học; bundle `143/143` |

## 4. Giới hạn và ưu tiên tiếp theo

1. **Chưa kiểm chứng trên dữ liệu production thật (`IMPLEMENTED / TESTED`):** Cây bằng chứng nguồn (`data/stage_4_3_runs/`, `data/stage_4_4_runs/`) vắng mặt trên checkout; part `v3.1` giữ nguyên byte chỉ chứng minh tương thích đọc lại, **chưa** xác minh producer/verifier mới trên dữ liệu thô thật.
2. **Ưu tiên sau khi khép `F4-REVIEW-01`:** Đóng gói có kiểm soát các thay đổi hiện hành và khôi phục cây bằng chứng nguồn trên đĩa để kiểm chứng offline trên dữ liệu thật (đồng thời sao lưu độc lập bundle `outputs/s410_repro_inputs/s410_repro_inputs.zip`), thay vì tiếp tục bổ sung fixture nhỏ lẻ.
3. **Các gate production giữ đóng:** Schema vẫn `8/20 PASS`, tổng thể `BLOCKED`; Dev giữ `304/319`; `Gate A`, `G1/G2` và `Stage 4.11+` giữ nguyên đóng.
