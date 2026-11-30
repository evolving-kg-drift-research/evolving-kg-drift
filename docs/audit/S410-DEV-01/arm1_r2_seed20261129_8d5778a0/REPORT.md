# S410-DEV-01 — Báo cáo đối soát chỉ đọc mẫu Dev `arm1_r2_seed20261129_8d5778a0`

- **Audit ID / Run ID:** `S410-DEV-01` / `arm1_r2_seed20261129_8d5778a0`
- **Trạng thái phân tầng (`AGENTS.md §5.1`):**
  - Cuộc đối soát Dev (`S410-DEV-01`): **`EXECUTED`** (chạy chỉ đọc toàn khung đã khóa; giữ nguyên không sửa mọi artifact Dev gốc, không crawl, không gọi API, không chấm Gold, không mở `data/locked_test/`).
  - Kết quả truy vết đủ độc lập theo quy tắc Stage 4.10 (`S410-01`): **`0 / 319` `VERIFIED`** (`319 / 319` thiếu bằng chứng capture/proof lịch sử; `0 / 319` vi phạm toàn vẹn bytes/hash; `0 / 319` chưa kiểm).
  - Guard [`_approved_temporal_inputs()`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/adjudicate.py#L130), `Gate A`, `G1/G2` và `Stage 4.4 / 4.11+` production **tiếp tục đóng / BLOCKED**.
- **Ràng buộc phạm vi:** Toàn bộ tỷ lệ dưới đây mô tả **riêng các claim trong mẫu Arm 1 R2 (`arm1_r2_seed20261129_8d5778a0`)**. Chưa có căn cứ ngoại suy tỷ lệ này cho toàn corpus.

---

## 1. Khóa mẫu & Định danh trước khi đọc capture (`INV-06`)

- **Bản khóa:** [sample_lock.json](sample_lock.json) (`SHA-256: 64fab37a2d7c6f8dae8af521bbaf6b3d05f3b861384a932841e5abe9a3533fb3`)
- **Hash danh sách 319 claim đã sắp xếp (`sample_list_sha256`):** `a931e90e868eac373a07578e61d0550a980fb1f3bb936c71d2cd18a241a0dc94`
- **Đầu vào đã khóa hash:**
  - `outputs/v4_confirmation_arm1_r2/arm1_r2_seed20261129_8d5778a0/labels/adjudicated.jsonl`
  - `outputs/v4_confirmation_arm1_r2/arm1_r2_seed20261129_8d5778a0/reading_id_mapping.csv` (chỉ đọc trường nối `story_group_id`, `source_id`, `window_id`, `source_version_id`, `doc_version_id`, `delivered_text_sha256`; không dùng `evidence_observed_at` làm proof hay điều kiện chọn mẫu).
- **Quy tắc định danh claim:** `adjudicated.jsonl` dùng khóa cặp `(reading_id, claim_index)` (chưa có key `claim_id` riêng); khóa ghép `claim_id = f"{reading_id}::c{claim_index:03d}"` đạt đơn trị `319 / 319`, còn `source_ticket_id` có `1` phiếu tách (`ADJ_0297`) nên không có ID mơ hồ.
- **Số liệu khung mẫu:**
  - Số nhóm tin (`story_group_id`): **`60`**
  - Số bài (`reading_id`) có claim: **`60 / 60`** (bài có `0` claim: **`0`**)
  - Claim thiếu ID ghép / trùng ID ghép / thiếu `reading_id_mapping` / thiếu `source_version_id`: **`0 / 0 / 0 / 0`**

---

## 2. Tổng hợp kết quả hai lượt đối soát (Tử số / Mẫu số)

| Hạng mục | Tử số | Mẫu số | Tỷ lệ |
|---|---:|---:|---:|
| Nhóm tin đã khóa (`story_group_id`) | 60 | 60 | 100.00% |
| Bài có claim (`reading_id`) | 60 | 60 | 100.00% |
| Tổng claim đã khóa (`locked_claim_count`) | 319 | 319 | 100.00% |
| Số claim đã kiểm (`inspected_claim_count`) | 319 | 319 | 100.00% |
| **Truy vết đủ (`VERIFIED_TRACE`)** | **0** | **319** | **0.00%** |
| **Thiếu bằng chứng (`MISSING_EVIDENCE`)** | **319** | **319** | **100.00%** |
| Vi phạm toàn vẹn (`INTEGRITY_VIOLATION`) | 0 | 319 | 0.00% |
| Chưa kiểm (`uninspected_count`) | 0 | 319 | 0.00% |

### Kiểm tra bytes, hash & đoạn trích hiện có trên disk
- `raw_blob` trên disk khớp `raw_sha256`: **`60 / 60`** bài chính và **`33 / 33`** bản lưu Wayback thay thế (`0` sai hash).
- `annotator_package/articles/R*.txt` khớp `delivered_text_sha256` & `clean_text_sha256`: **`60 / 60`** bài (`0` sai hash).
- Toàn bộ **`435`** span trong `319 / 319` claim có `[start, end)` hợp lệ và khớp nguyên văn chuỗi con trên `R*.txt` (`0` ngoài biên, `0` lệch chữ).
- Lượt truy vết và Lượt đối soát độc lập khớp **100% (`319 / 319`)**; không phát hiện tệp nào bị sửa bytes hay sai hash (`0` vi phạm toàn vẹn).

---

## 3. Thống kê mắt xích thiếu chính (cộng khít `319 / 319`)

Tất cả `319 / 319` claim đều đi thông chặng `claim_id → reading_id → source_version_id → provenance/retrieval → raw_blob/R*.txt + span`, và đứt ngay tại chặng **chứng minh `capture thực`** vì `60 / 60` `source_version_id` chính của `Arm 1 R2` chỉ là lần crawl trực tiếp hiện tại (`recorded_event_time_field = retrieved_at_real`, `archive_datetime = null`, `sample_manifest.observed_basis = publisher_declared_published_at`) và file log bằng chứng `data/stage_4_4_runs/.../raw_acquisition_log.jsonl` không có trên disk.

| Lý do thiếu chính (`primary_missing_reason`) | Số claim | Tỷ trọng trên 319 | Giải thích mắt xích thiếu đầu tiên |
|---|---:|---:|---|
| `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_FILE_MISSING` | **149** | 46.71% | Bản chính live crawl (`publisher_declared_published_at`). Cùng `story_group_id` có bản Wayback thay thế (`vnexpress_sohoa`) với `raw_blob` & `body_blob` khớp hash và **có chứa đoạn trích**, nhưng file proof `data/stage_4_4_runs/.../raw_acquisition_log.jsonl` không tồn tại trên disk (`0 / 33`). |
| `PRIMARY_LIVE_CRAWL_NO_ARCHIVE_CAPTURE` | **134** | 42.01% | Bản chính live crawl (`publisher_declared_published_at`); **không có bất kỳ capture lịch sử (`archive_datetime`) nào** trong `v3_1` cho cùng `story_group_id`/URL; `raw_acquisition_log.jsonl` cũng thiếu trên disk. (Ngoài ra `v3_1 body_variants` khác bản `tuoitre_parser_v2` và `adjudicated.jsonl` chưa lưu cột `evidence_text_hash` riêng). |
| `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_AND_SPAN_MISSING` | **36** | 11.29% | Bản chính live crawl (`publisher_declared_published_at`). Bản Wayback thay thế trong cùng `story_group_id` (`vnexpress_sohoa`) vừa thiếu `raw_acquisition_log.jsonl` trên disk **vừa không chứa đoạn trích** của claim trong `body_variant`. |
| **Tổng cộng** | **319** | **100.00%** | `149 + 134 + 36 = 319` |

### Tách theo nguồn báo (`source_id`, mẫu số riêng từng báo)

| `source_id` | Mẫu số claim | `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_FILE_MISSING` | `PRIMARY_LIVE_CRAWL_NO_ARCHIVE_CAPTURE` | `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_AND_SPAN_MISSING` |
|---|---:|---:|---:|---:|
| `vnexpress_sohoa` (`30` bài) | **185** | 149 | 0 | 36 |
| `tuoitre_congnghe` (`30` bài) | **134** | 0 | 134 | 0 |
| Tổng | **319** | 149 | 134 | 36 |

### Tách theo cửa sổ thời gian (`window_id`, mẫu số riêng từng cửa sổ)

| `window_id` | Mẫu số claim | `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_FILE_MISSING` | `PRIMARY_LIVE_CRAWL_NO_ARCHIVE_CAPTURE` | `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_AND_SPAN_MISSING` |
|---|---:|---:|---:|---:|
| `CW1` | **97** | 41 | 38 | 18 |
| `CW2` | **118** | 43 | 65 | 10 |
| `CW3` | **104** | 65 | 31 | 8 |
| Tổng | **319** | 149 | 134 | 36 |

---

## 4. Phát hiện nghiên cứu về mốc thời gian Dev cũ vs bản lưu Wayback thay thế

- Trên cả **`30 / 30`** bài `vnexpress_sohoa` có `archive_datetime` ở `source_version_id` khác trong cùng `story_group_id`, mốc capture Wayback sớm nhất **luôn muộn hơn nghiêm ngặt** mốc `evidence_observed_at` cũ (`publisher_declared_published_at`) ghi trong `reading_id_mapping.csv`:
  - Độ trễ `(alt_earliest_archive_at - old_dev_evidence_observed_at)`: min = **`+0.0219` ngày** (~31.6 phút), median = **`+1.0900` ngày**, max = **`+55.7186` ngày**.
- Artifact Dev gốc (`reading_id_mapping.csv`, `sample_manifest.json`) được **giữ nguyên hoàn toàn**, không sửa.

---

## 5. Quyết định sau báo cáo (Bước 4)

1. **Chốt nguyên nhân thiếu phổ biến nhất:** **Thiếu chứng cứ capture lịch sử hợp lệ trên đường dẫn provenance** (`319 / 319` đứt ở chặng capture thực: `149` claim đã có blob Wayback chứa đoạn trích nhưng thiếu file log `data/stage_4_4_runs/.../raw_acquisition_log.jsonl` trên disk; `134` claim `tuoitre_congnghe` hoàn toàn chưa có archive capture; `36` claim chưa có đoạn trích trong bản Wayback thay thế).
2. **Hành động tiếp theo:** **Đánh giá khả năng phục hồi provenance / capture lịch sử** (trước hết kiểm tra khả năng truy xuất/khôi phục các bản `raw_acquisition_log.jsonl` của `stage4_4_prod_batch_016..023_historical_vnexpress_v1` + `raw_pilot_v1` cho `149` claim `vnexpress_sohoa`, rồi đánh giá phương án tìm bản lưu công khai cho `134` claim `tuoitre_congnghe` và `36` claim `vnexpress_sohoa` còn thiếu). Không mặc định gán nhãn lại hay thu thêm bài; tiếp tục giữ [`_approved_temporal_inputs()`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/adjudicate.py#L130) đóng và dừng trước Stage 4.11.

### Artifact đính kèm của cuộc audit
- [sample_lock.json](sample_lock.json) (`SHA-256: 64fab37a2d7c6f8dae8af521bbaf6b3d05f3b861384a932841e5abe9a3533fb3`)
- [claim_trace.csv](claim_trace.csv) (`319` dòng, `SHA-256: 7bd2065b590a402bbd7c7e0f185d3dd34903212c533cbb18494274135c43de04`)
- [audit_summary.json](audit_summary.json)
