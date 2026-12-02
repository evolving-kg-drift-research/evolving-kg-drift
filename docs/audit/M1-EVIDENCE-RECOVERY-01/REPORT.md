# M1-EVIDENCE-RECOVERY-01 — Đóng gói có kiểm soát, kiểm kê nguồn bằng chứng `v3.1`, thử khôi phục cách ly và sao lưu S410

- **Ngày:** 2026-12-02
- **Ngân sách mạng:** `0` request.
- **Trạng thái nghiệm thu dữ liệu:** Không đổi — mã/test F2–F4 & `F4-REVIEW-01` giữ **`IMPLEMENTED / TESTED`**; `v3.1` giữ nguyên byte; Dev giữ **`304/319`**; `Gate A`, `G1/G2`, `Stage 4.11+` và `data/locked_test/` giữ đóng.

## 1. Đóng gói thay đổi có kiểm soát trước khôi phục

Không dùng `git add .`; staged tường minh theo từng đường dẫn (loại trừ hoàn toàn `.parquet`, raw capture `.bin`/`.html` của `S410-DEV-*`, `v4_*`, `reports/`, `.serena/`, `.env.example`, `.gitignore`) thành 2 commit trên nhánh `codex/x1-data-pilot`:

1. **Commit mã, schema, hợp đồng và test (`74de5465c55d59b3cadee2810ead9b1997c7eb78`, 59 tệp):**
   `config/schema.yaml`, `decisions/decision_log.jsonl`, `amendments/AMEND-2026-004.yaml`, `amendments/AMEND-2026-005.yaml`, `configs/c6_support_policy.yaml`, `docs/HANDOFF_20261122_DATASET_REDESIGN.md`, `docs/audit/m1_c3_decision_package.md`, `docs/audit/m1_acceptance_design_v2/*`, `docs/audit/m1_acceptance_design_v3/*`, `scripts/prepare_m1_acceptance_package.py`, `src/temporal/{evidence_time,schema,snapshot}.py`, `src/kg_pipeline/{acceptance_*,acquisition,adjudicate,adjudication,contracts,evidence,extract,gates,historical_acquisition,inventory,retrieval_evidence,snapshot_runner,storage,support_policy}.py`, cùng các suite test liên quan trong `tests/kg_pipeline/` và `tests/temporal/`.
2. **Commit hồ sơ audit & tiến độ (`b796e10f5c7246880ef91874b1caf6dd0353a9de`, 30 tệp):**
   `docs/PROGRESS.md`, `docs/data_pipeline_spec.md`, và toàn bộ hồ sơ audit `docs/audit/M1-SCHEMA-01/`, `docs/audit/M1-RETRIEVAL-01/`, `docs/audit/M1-CAPTURE-01/`, `docs/audit/M1-RETRIEVAL-F3-01/`, `docs/audit/M1-RETRIEVAL-F4-01/` (đã kiểm xác nhận `0` tệp `.parquet` hay raw capture).

- **Commit dùng cho đợt khôi phục (ghi trong `scope_lock.json`):** `b796e10f5c7246880ef91874b1caf6dd0353a9de` (trên đỉnh commit code `74de5465c55d59b3cadee2810ead9b1997c7eb78`).
- **Hash verifier `src/kg_pipeline/retrieval_evidence.py`:** `da46e30e05d92172c1824bfe9ebf59b4afc706fa1fc08385dc8cec4f3ef07b98`.

## 2. Danh sách bằng chứng thực tế cần khôi phục từ `v3.1`

Khóa đầu vào trong [scope_lock.json](scope_lock.json):
- `data/evolving_kg_downstream_v3_1/tables/retrievals.parquet` (`SHA-256: 23d67689080d7c10dfd4db32d409698459c048baa1ed6d281fc74b8cab29e5da`, `20.698` dòng, `5.271` strict).
- `data/evolving_kg_downstream_v3_1/tables/source_versions.parquet` (`SHA-256: 065a2477292145f428359e9c250d320b7f4663643b7897220579ec5c8edf02fb`, `20.698` dòng, `5.271` strict).
- `data/evolving_kg_downstream_v3_1/tables/provenance_recovery_ledger.parquet` (`SHA-256: 952dae89990acf8e75780dc6539be5264f5a0bcf1d6351b0cdb0a13232dcdaa2`, `108.658` dòng, `0` dòng `retrieval_evidence_reference`).

Khi nhóm `5.271` tham chiếu strict theo `(evidence_path, evidence_file_sha256)` trong [required_evidence.jsonl](required_evidence.jsonl):
- **Số tệp nguồn duy nhất cần khôi phục:** **`27` tệp `raw_acquisition_log.jsonl`** (gồm `23` tệp `data/stage_4_4_runs/stage4_4_prod_batch_001..023_*/raw_acquisition_log.jsonl` cho `5.230` tham chiếu và `4` tệp `stage4_4_raw_*` cho `41` tham chiếu), **không phải `5.271` tệp**.
- **Quan sát thêm về raw payload (`.bin`):** `5.168 / 5.168` blob duy nhất mà `5.271` dòng strict của `v3.1` trỏ tới **đã hiện diện và khớp nguyên vẹn SHA-256** dưới `data/raw/stage_4_4/blobs/sha256/<prefix>/<sha>.bin`. Phần thiếu cục bộ nằm ở **27 tệp log `raw_acquisition_log.jsonl`**.

## 3. Tìm kiếm nguồn cục bộ và kết quả khôi phục

Đã quét chỉ đọc (0 mạng, tránh `data/locked_test/`):
- Checkout hiện tại: vắng `data/stage_4_3_runs/`, `data/stage_4_4_runs/`, `outputs/upstream_recovery_release_20261014/`.
- Đầu mối `kg-data-pre-gate-a-audit-v1.tar.zst` (SHA-256 kỳ vọng `9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184`, `AUDIT_ONLY`): **không tìm thấy** trên toàn bộ ổ `D:\` (`Apps`, `Downloads`, `User`, `Zalo Data`), `C:\Users\ducan\` (`Desktop`, `Downloads`, `Documents`, `OneDrive`, `AppData\Local\Temp`, `.codex`, `.claude`, `.gemini`, `.agy-profiles`), và WSL (`/`, `/tmp`, `/var/tmp`, `/opt`, `/home/ducan`). Thư mục `C:\Users\ducan\AppData\Local\Temp\s44-receipts-5a11679a74a8436f8e000cb3431458a4\` chỉ còn vỏ rỗng (`0` tệp).
- Hai bản sao WSL (`/home/ducan/s410_clean_0fc1420`, `/home/ducan/s410_prefix_7bf97eb`) chỉ có `data/raw/stage_4_4/blobs/`, không có `stage_4_4_runs/` hay `.tar.zst`.
- Git tag cục bộ `data/pre-gate-a-audit-v1` trỏ tới commit `c909f1b8d64cacee75177e5ce38ebbab1b2a48ee` (chỉ có mã nguồn và cấu hình).
- Kết quả ghi nhận trong [recovery_manifest.json](recovery_manifest.json): **`0 / 27` tệp** khôi phục được cục bộ (`27` tệp ở trạng thái `MISSING_LOCAL_SOURCE`).

## 4. Kiểm chứng trên cây thư mục cách ly (`files=True`)

Đã dựng cây thử nghiệm cách ly tại `outputs/m1_evidence_recovery/isolated_tree/` (không ghi đè `data/`, không tạo file giả) và chạy `verify_retrieval_evidence()` (`WSL Python 3.11.18`, kết quả lưu tại [verification_classification.json](verification_classification.json)):

- Với `files=False`: `0` lỗi liên kết.
- Với `files=True` trên `5.271` strict retrieval references:

| Nhóm phân loại | Số lượng reference | Ghi chú |
|---|---|---|
| File chưa tìm thấy (`EVIDENCE_FILE_MISSING`) | **`5.271`** | Thuộc đúng `27` tệp `raw_acquisition_log.jsonl` bị thiếu |
| File tìm thấy nhưng sai hash | `0` | Chưa có tệp nào khôi phục được để kiểm hash |
| Locator không tồn tại hoặc record sai hash | `0` | Chưa thể đọc bản ghi vì thiếu `27` tệp log |
| Record không khớp blob, timestamp, định danh hoặc outcome | `0` | Chưa thể kiểm nội dung record vì thiếu `27` tệp log |
| Lỗi liên kết / khác | `0` | `0` lỗi liên kết |
| References đã xác minh đầy đủ (`files=True`) | **`0 / 5.271`** | Chờ khôi phục ngoại tuyến `kg-data-pre-gate-a-audit-v1.tar.zst` hoặc `27` tệp log |

## 5. Kiểm tra sao lưu độc lập bundle S410 (`outputs/s410_repro_inputs/s410_repro_inputs.zip`)

- Thông tin bundle khóa trong `scope_lock.json`: `SHA-256: dcd4918a9cb98535909002367c17a99d7d30264232d375c7d9a9188f462fef9e`, kích thước `15.043.980` byte, `s410_repro_catalog.py check` đạt `143/143` thành viên.
- Kiểm tra phần cứng và điểm gắn cục bộ (`Get-PhysicalDisk`, `Get-Volume`, `net use`):
  - Máy chỉ có **một ổ đĩa vật lý duy nhất**: `DeviceId 0` — `SAMSUNG MZAL4512HBLU-00BL2` (`NVMe SSD`, `512.110.190.592` byte), chia thành 2 phân vùng `C:` (`Windows`) và `D:` (`New Volume`).
  - Không có ổ mạng (`net use` rỗng), không có ổ đĩa vật lý thứ hai hay thiết bị lưu trữ rời nào đang gắn. `OneDrive` nằm tại thư mục cục bộ trên phân vùng `C:` (cùng ổ SSD vật lý `DeviceId 0` và phạm vi hiện tại cấm gửi dữ liệu qua mạng).
- **Trạng thái sao lưu S410:** **`BLOCKED_NO_INDEPENDENT_STORAGE_TARGET`** (cần người vận hành cấp/gắn thiết bị vật lý rời hoặc kho lưu trữ độc lập ngoài ổ SSD duy nhất `DeviceId 0`, rồi chép và kiểm lại `SHA-256: dcd4918a9cb98535909002367c17a99d7d30264232d375c7d9a9188f462fef9e`).

## 6. Blocker còn mở

1. **Thiếu nguồn `kg-data-pre-gate-a-audit-v1.tar.zst` (SHA-256 `9d72dfce…`) hoặc 27 tệp `raw_acquisition_log.jsonl`:** cần người dùng cung cấp/đưa bản sao ngoại tuyến hợp lệ (hoặc cho phép tải có kiểm soát từ release đã lưu trữ ở bước riêng) vào đường dẫn local để trích xuất vào `outputs/m1_evidence_recovery/` và chạy lại bước kiểm chứng `files=True`.
2. **Thiếu đích lưu trữ độc lập cho bundle S410:** chỉ có 1 ổ SSD vật lý (`C:`/`D:` dùng chung `DeviceId 0`).
