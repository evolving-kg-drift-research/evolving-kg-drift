# M1-A007-BASELINE-01 — Rà Cấu Hình và Khóa Baseline Phạm Vi `inventory`

> Ngày: 2026-12-02  
> Trạng thái (`AGENTS.md §5.1`): **`IMPLEMENTED / TESTED`** (khóa baseline `inventory` và kiểm chứng logic trên fixture + trạng thái repo thật; `0` request mạng; **chưa khởi tạo run mới trên `outputs/m1_a005_scope_01/workspace/`, chưa chạy `inventory`, chưa chạy `Gate A`, chưa mở Stage 4.5 production**).  
> Tài liệu đối chiếu 17 tệp: [config_review.md](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-A007-BASELINE-01/config_review.md)  
> Baseline cũ được bảo toàn: [config_baseline_ticket_a_v1.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-A007-BASELINE-01/config_baseline_ticket_a_v1.json) (`SHA-256: 03a5af08fcca9a215408ff0e47a6b26032f792e1acafee6695f85ba0040347ec`)

---

## 1. Kết Quả Rà 17 Tệp Trong `CONFIG_CANDIDATES`

Chi tiết đối chiếu từng tệp nằm trong [config_review.md](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-A007-BASELINE-01/config_review.md):

- **12 tệp đủ căn cứ đưa vào baseline `inventory`:**
  - Khớp hash tuyệt đối với baseline cũ (`3`): `config/stage_4_3.yaml`, `configs/protocol_v1.yaml`, `configs/data.yaml`.
  - Chỉ đổi CRLF → LF hoặc thêm ghi chú A30 / đồng bộ pin hạ tầng (`6`): `config/sources.yaml`, `config/filter_policy_v1.yaml`, `config/corpus_scope.yaml` (bắt đầu từ `c909f1b`), `config/protocol.yaml` (thêm 4 dòng ghi chú A30), `requirements.lock.txt`, `pyproject.toml` (`a715a21`, khớp `validate_dependency_lock()`).
  - Có quyết định / tu chính được phê duyệt (`3`): `data/manifests/sources.lock.json` (`AMEND-2026-001`, `decision_log#L7`), `config/ontology.yaml` (`AMEND-2026-003`, `decision_log#L34`), `config/schema.yaml` (`decision_log#L35..39, L51..58` khóa 12/22 bảng Stage 4.4–4.5; 10 bảng Stage 4.9+ vẫn chưa khóa).
- **1 tệp tùy chọn chưa cấu hình (`null`):** `config/llm_adapter.yaml` không tồn tại trên đĩa; giữ nguyên `null`, **không tạo config giả**.
- **4 tệp loại khỏi baseline `inventory` (không phê duyệt đồng loạt):**
  - `config/snapshot_cutoffs.yaml`: sửa nháp `v1-draft` ở `494f7f3` (`SNAP_2025_03..SNAP_2025_12`, thiếu `2026-01..08`), **không có quyết định phê duyệt** — cần xử lý trước Stage 4.16.
  - `config/entity_catalog.yaml`: thêm ở `494f7f3`, **không có quyết định phê duyệt** và chứa 5 thực thể fixture (`John Doe`, `Acme Corp`, `Beta LLC`, `Jane Smith`, `TechCorp` tại dòng 28–32) — cần làm sạch & phê duyệt trước Stage 4.8+.
  - `configs/kge.yaml` & `configs/statistics.yaml`: còn placeholder `TO_BE_FROZEN_W2/W4/W7` từ `3e867d0` cho M2/M4.

Không sửa `configs/protocol_v1.yaml` hay `data/manifests/sources.lock.json`.

---

## 2. Cơ Chế Phạm Vi Baseline `inventory` và Lỗi Schema Phát Hiện Khi Kiểm Chứng

- **`src/kg_pipeline/baseline.py`:**
  - `inspect_config_approval(..., *, mode: str | None = None)` giữ nguyên tương thích 100% cho `baseline_scope="full"` (mặc định), đồng thời hỗ trợ `baseline_scope="inventory"`:
    - Chỉ chấp nhận `allowed_modes == ["inventory"]`; chặn mọi mode khác (`extraction`, `adjudication`, `snapshot`, `kge`, `drift`) bằng `PROPOSED_UNFROZEN`.
    - Bắt buộc khai báo `unconfigured_optional_files` chứa `"config/llm_adapter.yaml"` với hash `null`, và **tự động mất `FROZEN`** (`PROPOSED_UNFROZEN`) ngay khi `config/llm_adapter.yaml` xuất hiện trên đĩa hoặc khác `null`.
    - Bắt buộc khai báo `excluded_downstream_unapproved_files` không giao với `files` và không bỏ sót ứng viên nào trong `CONFIG_CANDIDATES`.
    - Sửa lỗi đọc schema thực tế của `config/corpus_scope.yaml`: chấp nhận `historical_window.start` & `historical_window.end` (kết hợp giữ kiểm top-level `start_date`/`end_date` cho fixture cũ) thay vì từ chối nhầm `config/corpus_scope.yaml` thật.
- **`src/kg_pipeline/run.py` & `src/kg_pipeline/gates.py`:** Truyền `mode` nhất quán vào `inspect_config_approval()` tại `_bundle_payload()`, `init_run()`, `load_run_manifest()`, và `evaluate_gate_a()` (`A-007`).
- **`data/manifests/config_baseline.json` & `decisions/decision_log.jsonl`:**
  - Khóa `baseline_id = "config_baseline_inventory_v2"`, `baseline_scope = "inventory"`, `allowed_modes = ["inventory"]`, `decision_id = "approve_config_baseline_inventory_v2"`, `baseline_sha256 = f12883c7de5d18e6fd225fa034321367d02c4f05ea87ee770618eca1f4e6ca03`, `approval_file_sha256 = 4f515c752e7fa9ec7fed9f6fec4bc6abb4b8677ff148662cee8858272b806d58`, ghi rõ `prior_baseline` của `config_baseline_ticket_a_v1` (`03a5af08...`).
  - Nối tiếp dòng `60` vào [`decisions/decision_log.jsonl`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/decisions/decision_log.jsonl#L60); `120.641` byte đầu (`L1..L59`, `SHA-256: e0d2bf6779c33df19b24c517ad2348e9f2a7c3bc40260910e29e9b7eba6f02c1`) giữ nguyên từng byte.

---

## 3. Kiểm Nghiệm & Bằng Chứng Sau Bản Sửa Cuối

| Kiểm tra | Kết quả | Chi tiết |
|---|---|---|
| Kiểm chứng mode trên workspace thật (`inspect_config_approval`) | **PASS** | `inventory -> FROZEN`; `extraction`, `adjudication`, `snapshot`, `kge`, `drift` -> `PROPOSED_UNFROZEN` (`"Inventory-scoped baseline cannot authorize mode=..."`) |
| `inspect_source_lock` & `validate_dependency_lock` | **PASS** | `source_lock=PASS`, `dependency_lock=PASS` |
| TDD pytest (`tests/kg_pipeline/test_baseline.py`, `test_locked_mode.py`, `test_run_fingerprints.py`, `test_gate_a.py`, `test_gate_history.py`, `test_input_contracts.py` — WSL) | **47 passed** (`121,75s`) | TDD RED (`3 failed, 32 passed`) → `35 passed` → `47 passed` (sau khóa `config_baseline_inventory_v2` chỉ chạy đối chiếu chế độ/khóa Python và test này chạy trên mã/test hiện tại, không sửa code sau lần chạy pytest này) |
| `ruff check --no-cache .` | **PASS** (`All checks passed!`) | Chạy sau mọi chỉnh sửa code/test và baseline |
| `verify_w1.py --ci`, `verify_g1.py --ci --code-checks`, `verify_w7.py --ci` | **PASS** | `Week-1 verification: PASS`, `4 passed` (`[CODE_CONFORMANCE_PASS]`), `W7` info sạch |

## 4. Phần Còn Mở (Không Thực Hiện Trong Đợt Này)

- Chưa khởi tạo run mới trên `outputs/m1_a005_scope_01/workspace/`, chưa chạy `inventory`, chưa chấm `A-005`/`A-007`/`A-010`/`Gate A`.
- Trước Stage 4.8+/4.16 phải dọn fixture và phê duyệt riêng `config/entity_catalog.yaml`, hoàn thiện `config/snapshot_cutoffs.yaml` (`2025-03..2026-08`) và cấu hình `config/llm_adapter.yaml` kèm baseline mới cho `extraction`.
