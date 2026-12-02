# M1-GATE-A-RUN-01 — Khởi tạo Run `m1_gate_a_run_01` và Kiểm Chứng Toàn Bộ Gate A

> Ngày: 2026-12-02  
> Trạng thái (`AGENTS.md §5.1`): **`EXECUTED / VERIFIED`** trong phạm vi **`inventory` và Gate A (`12/12 PASS`, `input_lock=READY`)** trên workspace `outputs/m1_a005_scope_01/workspace/` (**`0` request mạng**; **chưa mở Stage 4.5 production, `G1/G2`, `extraction`, `Stage 4.9+` hay `data/locked_test/`**).  
> Khóa phạm vi: [scope_lock.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-GATE-A-RUN-01/scope_lock.json)  
> Tóm tắt đối soát: [summary.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-GATE-A-RUN-01/summary.json)  
> Kết quả Gate A: [gate_a_report.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-GATE-A-RUN-01/gate_a_report.json)  
> Manifest & Input Lock: [run_manifest.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-GATE-A-RUN-01/run_manifest.json), [input_lock.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-GATE-A-RUN-01/input_lock.json), [stage_4_3_reconciliation.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-GATE-A-RUN-01/stage_4_3_reconciliation.json)  
> Ánh xạ 5.147 ID cũ–mới: [old_to_new_id_mapping.jsonl](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-GATE-A-RUN-01/old_to_new_id_mapping.jsonl)

---

## 1. Thiết Lập Workspace Đích và Kiểm Trước Run

- Workspace chạy: `outputs/m1_a005_scope_01/workspace/` (giữ nguyên `data/raw/`, `data/stage_4_4_runs/`, `data/stage_4_3_runs/` đã chuẩn bị từ `M1-A005-SCOPE-01` và `M1-S43-RECOVERY-01`, không ghi đè artifact lịch sử).
- Mã thực thi nạp trực tiếp từ commit `bc2969a8eebb8e6c8ed26125162394c6d604f666` (`67` tệp trong `src/{kg_pipeline,temporal,kge,drift}`, **`code_fingerprint_sha256 = f571cc53ccb569affb19b25c2f34b3646913e08638ab7b93475af66ed67da457`**; loại bỏ các tệp untracked ngoài commit).
- Cấu hình & bằng chứng gốc nạp vào workspace: `12` tệp cấu hình đã duyệt + `config_baseline.json` (`baseline_id="config_baseline_inventory_v2"`, `baseline_sha256="f12883c7de5d18e6fd225fa034321367d02c4f05ea87ee770618eca1f4e6ca03"`, `approval_file_sha256="4f515c752e7fa9ec7fed9f6fec4bc6abb4b8677ff148662cee8858272b806d58"`) + `decisions/decision_log.jsonl` (`60` dòng) + `3` tài liệu nguồn của `data/manifests/sources.lock.json`.
- **Giữ nguyên không đưa vào workspace/phê duyệt:** `config/llm_adapter.yaml` không tồn tại (`null`), và `4` cấu hình downstream chưa khóa (`config/snapshot_cutoffs.yaml`, `config/entity_catalog.yaml`, `configs/kge.yaml`, `configs/statistics.yaml`) tiếp tục vắng mặt.
- Kiểm tra ngay tại workspace đích trong WSL (`/home/ducan/.venv-evolving-kg/bin/python`, Python `3.11.18`, `pyarrow 23.0.0`, `pandas 2.3.3`, `beautifulsoup4 4.14.3`, `PyYAML 6.0.3`, `requests 2.32.5`, `neo4j 5.28.2`, `validate_dependency_lock = PASS`):
  - `mode="inventory"` → **`FROZEN`**;
  - `extraction`, `adjudication`, `snapshot`, `kge`, `drift` → **`PROPOSED_UNFROZEN`** (`Inventory-scoped baseline cannot authorize mode=...`);
  - `inspect_source_lock` → **`PASS` (`3/3 MATCH`)**.

---

## 2. Kết Quả Thực Thi CLI Tuần Tự (`0` Lỗi, `0` Bypass)

| Bước | Lệnh CLI (trong WSL, `PYTHONPATH=outputs/m1_a005_scope_01/workspace/src`) | Kết quả & Hash ngữ nghĩa |
|---|---|---|
| 1 | `python -m kg_pipeline --repo-root outputs/m1_a005_scope_01/workspace init-run --run m1_gate_a_run_01 --mode inventory --scientific-locked` | `CREATED` (`manifest_semantic_sha256 = bb5b4b1db3b2462ed6cec63c82cbdec3c9e8cf72171805f590cbf65d05557f9d`, `bundle_semantic_sha256 = fe75e553987b0a38c0dcaaa7eb988a3cf3e2ee81c06884681adb2092c2cfdc09`, `source_lock_status = PASS`, `llm_adapter = null`) |
| 2 | `python -m kg_pipeline --repo-root outputs/m1_a005_scope_01/workspace inventory --run m1_gate_a_run_01 --verify-inputs` | `stage_4_3_status = PASS` (`58063078…`), `input_lock_status = READY` (`4f1cf8b7…`), `15/15` bảng Parquet `CREATED` |
| 3 | `python -m kg_pipeline --repo-root outputs/m1_a005_scope_01/workspace verify --run m1_gate_a_run_01 --gate A` | **`PASS` (`12/12` checks)** (`gate_a_semantic_sha256 = 16776c38bad88bfb9c797587d7fc6e1deed74f12ecd447e57b4a42fb3bbe10cb`, `exit 0`) |

### Chi tiết Gate A (`12/12 PASS`)

- `A-001` = **PASS**: `Stage 4.3 reconciliation=PASS` (`A-4.3-001..A-4.3-005` `PASS`, `4692` discovered rows / `3344` unique URLs / `108` Tuổi Trẻ blocks / `245928` valid JSONL lines).
- `A-002` = **PASS**: toàn bộ bảng Ticket A đọc được và khớp hợp đồng.
- `A-003` = **PASS**: `read_errors=0; filename_hash_mismatches=0`.
- `A-004` = **PASS**: `retrieval_records=5205; unique_retrieval_ids=5205; evidence_issues=0`.
- `A-005` = **PASS**: `strict_raw_paths=5147; unresolved_raw_paths=0`.
- `A-006` = **PASS**: `source lock satisfied`.
- `A-007` = **PASS**: `config bundle status=FROZEN` (khớp `config_baseline_inventory_v2`).
- `A-008` = **PASS**: `near-duplicate policy is versioned`.
- `A-009` = **PASS**: `new run consumes the declared raw root only; legacy decision artifacts are excluded`.
- `A-010` = **PASS**: `input lock status=READY`.
- `A-011` = **PASS**: `all foreign keys resolve`.
- `A-012` = **PASS**: `document_memberships provenance and strict eligibility verified`.

*(Ghi chú bổ sung: `audit-schema` trên workspace vẫn trả `BLOCKED` ở `12/22 PASS` vì `10` bảng Stage 4.9+ chưa khóa — đúng phạm vi tách biệt của `inventory`.)*

---

## 3. Đối Soát Độc Lập Theo Tiêu Chí Nghiệm Thu

| Nội dung | Kết quả đối soát | Giải trình chi tiết |
|---|---|---|
| Stage 4.3 | **Đạt (`5/5 PASS`)** | Xác minh trực tiếp trong `runs/m1_gate_a_run_01/reports/stage_4_3_reconciliation.json`. |
| Phạm vi raw (`5.147` / `21`) | **Khớp tuyệt đối (`5.147/5.147`, `0` lọt)** | Tập `raw_blob_sha256` trong `raw_inventory.parquet` (`5.147` dòng) trùng 1-1 với [included_raw_blobs.jsonl](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-A005-SCOPE-01/included_raw_blobs.jsonl); `0/21` blob từ [excluded_raw_blobs.jsonl](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-A005-SCOPE-01/excluded_raw_blobs.jsonl) lọt vào bất kỳ bảng nào, và **`21/21`** blob loại trừ vẫn truy ngược được trong `data/stage_4_4_runs/` logs/manifests của workspace. |
| Retrieval (`5.205` / `5.271`) | **Khớp 100% (`5.205` strict)** | `5.205/5.205` `retrieval_id` và `(evidence_record_sha256, raw_blob_sha256)` trùng khít danh sách strict của `A-005` và nhóm strict của `m1_body_parser_02`; `66` bản ghi blocked còn lại (`5.271 - 5.205`) đều thuộc nhóm `21` blob bị loại (`0` blocked trên `5.147` blob chọn). |
| Văn bản (`5.147` mem / `4.957` bv) | **Khớp nội dung 100% (`0` sai lệch byte)** | `5.147/5.147` membership (`raw_source_versions=5.147`, `source_versions=5.205`, `body_variants=4.957`, `document_clusters=4.957`): **`body_text_sha256` khớp `5.147/5.147`**, **`text_char_count` khớp `5.147/5.147`**, kiểm tệp `body_blobs/*.txt` trên đĩa **`0` lỗi**. Bảo toàn đủ **`4` `UNVERIFIED_ARTICLE_REGION_HOLD`** và **`4` `TITLE_SAPO_ONLY`**. |
| Giải thích đổi `body_variant_id` & `membership_id` | **Đã giải trình theo mã** | `_package_parser_fingerprint()` (`inventory.py:81-89`) băm `{"inventory.py", "tuoitre_parser_v2.py"}`. Sau các cập nhật hợp đồng Stage 4.5 (`88e2fd7`..`bc2969a`), `parser_fingerprint_sha256` đổi từ `da552388…` sang `f153b4b1…`, khiến `5.147/5.147` `body_variant_id` và `membership_id` xoay tất định theo công thức `stable_id()` dù văn bản `body_text_sha256` không đổi. Ánh xạ đầy đủ nằm tại [old_to_new_id_mapping.jsonl](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-GATE-A-RUN-01/old_to_new_id_mapping.jsonl). |
| Cấu hình & Gate | **Đạt (`FROZEN` / `READY` / `PASS`)** | `scientific_locked=true`, `baseline_id="config_baseline_inventory_v2"`, `baseline_scope="inventory"`, `llm_adapter=null`, `input_lock=READY`, `Gate A = PASS (12/12)`. |

---

## 4. Điểm Dừng

Đã dừng đúng ranh giới sau kiểm chứng Gate A: chưa mở Stage 4.5 production, chưa cập nhật/chạy gói `stage_4_5_inputs` cho `m1_gate_a_run_01`, chưa chạy `G1/G2`, `extraction` hay đụng chạm `data/locked_test/`.
