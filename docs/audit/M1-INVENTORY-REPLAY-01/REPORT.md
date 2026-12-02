# M1-INVENTORY-REPLAY-01 — Đối soát inventory có giới hạn trên dữ liệu thật trong workspace cách ly

## 1. Trạng thái & Phạm vi thực thi (`AGENTS.md §5.1`)

- **Trạng thái thực thi (`EXECUTED`):** Đã chạy **CLI thật** (`python -m kg_pipeline --repo-root outputs/m1_inventory_replay_01/workspace ...`) ngoại tuyến (**`0` request mạng**) trên tập đầu vào đã khóa trong workspace cô lập (`outputs/m1_inventory_replay_01/workspace/`).
- **Trạng thái kiểm chứng (`VERIFIED`):** Đã kiểm chứng toàn diện **15 bảng Parquet** (`runs/m1_inventory_replay_01/tables/*.parquet`), tính nhất quán với `source_versions`, tính toán lại độc lập adapter Wayback (`1.882/1.882`), cơ chế chặn `61` outcome bất lợi, quy tắc F4 / không gộp nhầm theo blob, và `verify_retrieval_evidence(..., files=True)` đạt **`0` issue** theo mã hiện hành — đồng thời **phát hiện 1 finding dữ liệu thật mới (`M1-REPLAY-FINDING-01`)** cần xử lý ở đợt sau trước khi coi toàn bộ soft-404 đã khép kín.
- **Trạng thái biên dự án:** Giữ nguyên **BLOCKED** đối với `Gate A` (`FAIL` do không đưa Stage 4.3 vào tập khóa cô lập và `BLOCKED` ở `A-005/A-007/A-010`), `audit-schema` (`8/20 PASS`, `BLOCKED`), `G1/G2`, `Stage 4.10` (`304/319` Dev), `data/evolving_kg_downstream_v3_1/`, và `data/locked_test/`. Không tự động mở production extraction, adjudication, snapshot hay KGE, và **không vá code giữa chừng** khi phát hiện `M1-REPLAY-FINDING-01`.

## 2. Đóng gói Git & Khóa đầu vào

| Thành phần | Giá trị / SHA-256 |
|---|---|
| Nhánh Git | `codex/x1-data-pilot` |
| Commit mã & test adapter (`Commit A`) | `0144965043a77bc3e2c6ca0fc1948ee701c20482` (`decisions/decision_log.jsonl`, `src/kg_pipeline/inventory.py`, `src/kg_pipeline/retrieval_evidence.py`, `tests/kg_pipeline/test_retrieval_evidence_files.py`) |
| Commit hồ sơ audit & tiến độ (`Commit B`) | `f96e110ee0f73dfede63c95ebd7ee55457cddb78` (`docs/PROGRESS.md` + `docs/audit/M1-EVIDENCE-RECOVERY-01/`, `M1-V31-TEMPORAL-RECONCILIATION-01/`, `M1-WAYBACK-CAPTURE-ADAPTER-01/`) |
| Adapter / Identity / Eligibility | `historical_wayback_memento_capture_v1` / `retrieval_event_identity_v1` / `acquisition_success_v2` |
| `src/kg_pipeline/inventory.py` | `f4862d1d30f0bcf3c0bab6a58ac268f9a63fc0d0f7ba1b2407ff39f476902df4` |
| `src/kg_pipeline/retrieval_evidence.py` | `9f75384fdc3818f5f1d7ea843df9840cbd41b2e13e60c54f46dd30251e723a11` |
| `config/schema.yaml` | `30e72b1bfa29119c861882c471abd242b152e7f37a263aad65d33e0f9467d0d2` |
| `decisions/decision_log.jsonl` | `a0c04c74d4ddfd3c9fce246016f77ac1dde6255bc7bf2f3b0cdeed8cb8cd209f` |
| `requirements.lock.txt` | `7eb50097473de7a25f851307432bf7d4de9e765a38966d01f436fef1a44638d4` |
| `27` log thu nhận (`required_evidence.jsonl`) | `27/27` khớp SHA-256 (`20.983.460` byte) |
| `5.168` blob `.bin` (`data/raw/stage_4_4/blobs/sha256/`) | `5.168/5.168` khớp SHA-256 (`1.662.329.089` byte) |
| `reclassification_decisions.parquet` | `aa16f2e83acd7cae4ae1b6d8f035a3e78f732ea93d98a68c20201631b58c3e27` (`9` dòng) |
| Tệp chứng cứ / manifest trong workspace cô lập | Đúng `30` tệp (`27` log + `reclassification_decisions.parquet` + `config_baseline.json` + `sources.lock.json`), `0` tệp dư |

Chi tiết khóa nằm tại [`scope_lock.json`](scope_lock.json) và [`input_manifest.json`](input_manifest.json).

## 3. Kết quả chạy CLI thực tế (`outputs/m1_inventory_replay_01/cli_logs/`)

| Lệnh CLI (`--repo-root outputs/m1_inventory_replay_01/workspace`) | Exit code | Kết quả chính |
|---|---:|---|
| `init-run --run m1_inventory_replay_01 --mode inventory` | `0` | `manifest=CREATED` (`08570373…`), `proposed_bundle=CREATED` (`6b45b3d7…`), `source_lock_status=PASS` |
| `inventory --run m1_inventory_replay_01 --verify-inputs` | `0` | Tạo đủ `15/15` bảng Parquet (`CREATED`), `retrieval_records=5271`, `strict_raw_paths=5148`, `read_error_paths=0`, `unresolved_raw_paths=0`, `stage_4_3_status=FAIL`, `input_lock_status=BLOCKED` |
| `verify --run m1_inventory_replay_01 --gate A` | `2` | `status=FAIL` (`A-002/A-003/A-004/A-006/A-008/A-009/A-011` = `PASS`; `A-005/A-007/A-010` = `BLOCKED`; `A-001` = `FAIL` vì Stage 4.3 không nạp vào workspace giới hạn) |
| `audit-schema` | `2` | `status=BLOCKED` (`8` bảng `PASS`, `12` bảng `BLOCKED`) |

## 4. Kết quả đối soát & kiểm chứng độc lập ([`summary.json`](summary.json), [`comparison.jsonl`](comparison.jsonl))

### 4.1. Phân rã `5.271` bản ghi thu nhận so với benchmark `v3.1`

Tất cả **`5.271 / 5.271`** bản ghi `strict_source_input_eligible=True` của `v3.1` đều ánh xạ **1-1** sang run mới theo bộ ba `(evidence_path, evidence_locator, raw_blob_sha256)`, **`0` bản ghi mất**, **`0` bản ghi dư**. Toàn bộ `5.271` `retrieval_id` đổi sang ID ổn định mới theo quy tắc F4 `retrieval_event_identity_v1` (không còn dùng ID phụ thuộc vị trí log của `v3.1`).

| Nhóm đối soát (`v3.1` → `m1_inventory_replay_01`) | Số lượng | Diễn giải thực tế |
|---|---:|---|
| `STRICT_WAYBACK_CAPTURE_PROMOTED` | **1.882** | Đạt `strict=True`, được `historical_wayback_memento_capture_v1` thăng cấp `archive_datetime`, có `1.882/1.882` dòng `RECOVERED_BY_ADAPTER` trong ledger và **`1.882/1.882` khớp khi tính lại độc lập** |
| `STRICT_LIVE_UNCHANGED_NULL` | **3.328** | Đạt `strict=True`, crawl trực tiếp giữ `archive_datetime=None` (không bịa timestamp), **nhưng gồm `5` bản ghi pilot trỏ tới `vnexpress.net/404.html` — xem Mục 5 (`M1-REPLAY-FINDING-01`)** |
| `BLOCKED_ADVERSE_HISTORICAL` | **45** | Bị guard `acquisition_success_v2:FAILURE_OR_CONFLICT` chặn (`25` HTTP 406, `13` HTTP 404, `6` HTTP 504, `1` HTTP 200 historical original mismatch) |
| `BLOCKED_ADVERSE_CURRENT_SOFT404` | **9** | Bị guard `acquisition_success_v2:SOFT404_CANONICAL_V2` chặn theo `reclassification_decisions.parquet` |
| `BLOCKED_ADVERSE_CURRENT_FAILURE` | **7** | Bị guard `acquisition_success_v2:FAILURE_OR_CONFLICT` chặn (`version_eligible=False` trên 7 bản ghi current HTTP 200) |
| **Tổng cộng** | **5.271** | **`5.210` `strict=True` + `61` `strict=False` (`BLOCKED`) = `5.271`** |

### 4.2. Kiểm chứng downstream, F4 & `verify_retrieval_evidence(files=True)`

- **`verify_retrieval_evidence(..., files=True)`** trên dữ liệu run mới (`5.271` `retrievals`, `5.271` `source_versions`, `31.523` `provenance_recovery_ledger`): **`0` issue** (tính `files=False` cũng **`0` issue**).
- **`source_versions` (`5.271` dòng):** `0` sai lệch `archive_datetime`, `retrieved_at_real`, hoặc `strict_source_input_eligible` so với `retrievals`.
- **Bảo toàn F4 & chống gộp nhầm theo blob:** `5.210` retrieval strict trỏ tới **`5.148` blob `.bin` duy nhất** (`59` blob được chia sẻ bởi `62` sự kiện retrieval strict tăng thêm: `5.148 + 62 = 5.210`). Toàn bộ giữ riêng `retrieval_id`, không bị gộp nhầm theo `raw_blob_sha256`. Trong 27 log JSONL đơn lẻ này có `0` dòng `corroborating_evidence_locator`.
- **Downstream & cách ly `20` blob thuần bất lợi:**
  - Trong `61` bản ghi bị chặn có `21` blob `.bin` duy nhất: **`20` blob chỉ thuộc các bản ghi bị chặn** bị đánh dấu `PARTIAL_ACQUISITION_EVIDENCE` (`strict_input_eligible=False`) trong `raw_inventory` (và ghi `20` dòng `PARTIAL_ACQUISITION_PROVENANCE` trong `missing_coverage_ledger`), **`0/20` đi vào `raw_source_versions` (`5.148`) hay `document_memberships` strict (`5.148`)**.
  - `1` blob còn lại là `bb5085387d4ae2edfd40ba89211fbf9db5127d988518adc4d5e96629de151be9` (`EMPTY_BODY`), được chia sẻ bởi `9` bản ghi soft-404 bị chặn và **`5` bản ghi pilot chưa bị chặn** (xem Mục 5).
  - Trong `5.148` `document_memberships`: `5.147` dòng có `body_variant_id` (tương ứng `4.739` `body_variants` / `document_clusters` duy nhất — `350` nhóm trùng văn bản trích xuất giữa `408` blob bổ sung), `1` dòng của blob `bb5085…` có `body_variant_id=None` (`BODY_EXTRACTION_NOT_READY`), và **`0` orphan FK** trên `source_versions`, `raw_source_versions`, `document_memberships`, `source_revision_edges`.

## 5. Finding dữ liệu thật phát hiện trong replay — `M1-REPLAY-FINDING-01` (Không vá nóng giữa chừng)

- **Finding ID:** `M1-REPLAY-FINDING-01`
- **Mức độ:** `HIGH`
- **Thành phần bị ảnh hưởng:** `src/kg_pipeline/inventory.py` (`outcome_block()`), `src/kg_pipeline/retrieval_evidence.py`
- **Hiện tượng thực tế:** Replay phát hiện **5 bản ghi thu nhận từ tập pilot** (`data/stage_4_4_runs/stage4_4_raw_pilot_v1/raw_acquisition_log.jsonl`, các dòng `11, 12, 14, 15, 16`, toàn bộ chuyển hướng tới `final_url = "https://vnexpress.net/404.html"` cùng blob rỗng `bb5085387d4ae2edfd40ba89211fbf9db5127d988518adc4d5e96629de151be9`, `http_status = 200`, `version_eligible = True`):
  1. `retrieval_fbbe35c4cc4e424b913e736c32712e4f` (`line:11`, `acq_262255feb1a757409f7293023371165c36e890d658d5f4697ff436e4dd8aa93c`)
  2. `retrieval_91c67d1e6e8f2cdb314572aa518b49fb` (`line:12`, `acq_b30e56a864c6691deb1db97caa41e0f732851851692d67be7bfa2c015d697322`)
  3. `retrieval_942f679d4eb547e9151ec10b456b1b59` (`line:14`, `acq_6a1d284567c2551f323f54b4dbc6abe67c0e05804605d9240d526ab1b4ca0bfc`)
  4. `retrieval_6d29de85db9a6cfcafaa59fb2b24b46d` (`line:15`, `acq_71593f02f0686f6eb8f25d9bed86a05615b676ec52a9cdaec7aa99ac83905db5`)
  5. `retrieval_187621add05a7360624e248570605651` (`line:16`, `acq_362be1bf2cf4bf73f5ef5dd9b58c1c63e43b04df29d5ce36d1980eee0783cbf8`)
- **Nguyên nhân gốc đã xác minh:** `reclassification_decisions.parquet` (`aa16f2e8…`, `9` dòng) chỉ chứa các bản ghi `prod_batch` đã tái phân loại ở `canonical_v2`, không chứa 5 bản ghi từ `stage4_4_raw_pilot_v1`. Vì `outcome_block()` hiện mới kiểm `SOFT404` qua `acquisition_event_id in reclassified` mà chưa có quy tắc phát hiện URL đích `/404.html` (`final_url`), 5 bản ghi pilot này vẫn đi qua thành `strict_source_input_eligible=True`, vào `raw_source_versions`, và kéo blob rỗng `bb5085…` vào `1` dòng `document_memberships` strict (`body_variant_id=None`).
- **Xử lý theo quy trình:** Artifact của `m1_inventory_replay_01` được giữ nguyên vẹn làm bằng chứng thực thi; không sửa code hay vá nóng giữa chừng. Đề xuất mở một quyết định nhỏ tiếp theo (`decision_log` + rule URL soft-404 có phiên bản) trước khi chạy lại hoặc chuyển sang bước kế tiếp.

## 6. Blocker còn mở

1. **`M1-REPLAY-FINDING-01`:** 5 bản ghi pilot `https://vnexpress.net/404.html` vẫn `strict=True` (nếu chặn thêm ở đợt sau, tập strict dự kiến còn `5.205` thay vì `5.210`, và số blob `raw_source_versions` strict từ `5.148` giảm `1` blob rỗng `bb5085…` thành `5.147`).
2. **Blocker hạ tầng & quản trị hiện hữu:** Sao lưu độc lập S410 (`DeviceId 0` SSD vật lý duy nhất); `audit-schema` còn `8/20 PASS` (`12` bảng `BLOCKED`); `CONFIG_BASELINE` chưa đóng băng lại sau cập nhật `schema.yaml`; Stage 4.3 chưa đối soát trong run production chính thức (`Gate A = FAIL`).
