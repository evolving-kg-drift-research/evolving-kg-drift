# S410-DEV-06 — Bộ bàn giao: bảng bằng chứng thời gian Dev hợp nhất (319 claim Arm 1 R2)

- **Audit ID / Run ID:** `S410-DEV-06` / `arm1_r2_seed20261129_8d5778a0`
- **Trạng thái (`AGENTS.md §5.1`):** `EXECUTED` (ngoại tuyến; 0 request mạng). Chốt **304/319 (95,30%)** làm kết quả kiểm chứng thời gian của mẫu Dev Arm 1 R2.
- **Ranh giới:** 95,30% là độ phủ bằng chứng thời gian trên mẫu 319 claim. Con số này không xác nhận chất lượng toàn corpus và không mở Gate A, G1/G2 hay Stage 4.11 production. Guard `_approved_temporal_inputs()` giữ nguyên. Không chạy thêm dò archive; ngân sách mạng tiếp theo là 0 request.

## 1. Bảng và manifest

| Tệp | Vị trí | Ghi chú |
|---|---|---|
| `claim_temporal_evidence.parquet` | `outputs/s410_dev06_handoff/arm1_r2_seed20261129_8d5778a0/` | 319 dòng, sắp theo `(reading_id, claim_index)`. Thư mục `outputs/` bị gitignore, nên bảng không commit (`AGENTS.md §6.3`). |
| `manifest.json` | cùng thư mục với bảng; bản sao trong [hồ sơ này](manifest.json) | Git commit, dirty state, phiên bản bộ hợp nhất, cutoff, hash đầu vào, hash đầu ra, số đếm nghiệm thu. |

## 2. Cách tra một claim

Mỗi claim có đúng một dòng. Khóa là `claim_key` (ví dụ `R07::c001`) hoặc cặp `(reading_id, claim_index)`.

```python
import pyarrow.parquet as pq
table = pq.read_table("outputs/s410_dev06_handoff/arm1_r2_seed20261129_8d5778a0/claim_temporal_evidence.parquet")
row = next(r for r in table.to_pylist() if r["claim_key"] == "R07::c001")
print(row["status"], row["verified_evidence_observed_at_utc"], row["eligible_dev_t1"])
print(row["trace_source"], row["locator"], row["raw_path"], row["raw_sha256"])
```

- `status`: `VERIFIED` hoặc `TIME_BASIS_UNVERIFIED`.
- `verified_evidence_observed_at_utc`: mốc capture UTC của bản đã xác minh. Với claim chưa xác minh, cột này là null.
- `verified_by`, `trace_source`, `locator`: nguồn đã xác minh và vị trí của dòng bằng chứng trong trace đó.
- `raw_path`, `raw_sha256`: byte gốc để kiểm lại. `raw_sha256_kind` ghi rõ đó là byte archive hay byte wire.
- `missing_reason_dev01`: lý do thiếu ban đầu trong DEV-01. `missing_reason_final`: lý do còn lại, có tiền tố `DEV03:` hoặc `DEV05:` cho claim chưa xác minh.
- `old_dev_evidence_observed_at_utc`: mốc Dev cũ, giữ riêng để đối chiếu.
- `eligible_dev_t1`, `eligible_dev_t2`, `eligible_dev_t3`: điều kiện thời gian tại từng cutoff, tính từ mốc capture với quy tắc `<=` (bao gồm cả mốc cắt). Với claim chưa xác minh, cả ba cờ đều `false`.
- `source_flags_agree`: cờ tính lại có khớp với cờ của trace nguồn không (kiểm tra nội bộ).

## 3. Nguồn và quy tắc hợp nhất

- **Khung:** `docs/audit/S410-DEV-01/.../sample_lock.json`, 319 claim. Mỗi nguồn được nối theo `(reading_id, claim_index)`.
- **Nguồn xác minh:**
  - DEV-02 (`recovery_trace.csv`): 149 VnExpress. Giữ `archive_member`, `log_line`, `acquisition_event_id`, hash raw. Mốc capture được đối chiếu với `sv_recovery_candidates.csv`.
  - DEV-03 (`claim_trace.csv`): 127 Tuổi Trẻ. Giữ `request_log_index` (là `primary_request_index` trong `request_log.jsonl`), URL replay, hash raw. Đã đối chiếu dòng log và raw bytes.
  - DEV-04B (`offline_trace.json`): 28 VnExpress. Lấy `verified_capture` gồm thời điểm, hash raw, hash văn bản và offset trên capture được chọn. Đã đối chiếu với `request_log.jsonl` của DEV-04.
- **Nguồn lý do:** DEV-03 (7 claim R45, `ARCHIVE_UNREACHABLE_OR_BLOCKED`) và DEV-05 (8 claim R21/R41, lý do cụ thể).
- **Dừng khi xung đột:** khóa trùng trong cùng nguồn, claim được hai nguồn xác minh, claim vừa xác minh vừa chưa xác minh, claim không có nguồn nào, hoặc hash không khớp. Lần chạy hiện tại không gặp xung đột nào.

## 4. Kết quả nghiệm thu

| Chỉ số | Kết quả |
|---|---|
| Dòng / khóa duy nhất | 319 / 319 (khớp đúng tập khóa DEV-01) |
| Đã xác minh | 304 (`DEV-02` 149, `DEV-03` 127, `DEV-04B` 28) |
| Chưa xác minh | 15 (`R21` 5, `R41` 3, `R45` 7) |
| VnExpress xác minh | 177/185 |
| Tuổi Trẻ xác minh | 127/134 |
| Đủ điều kiện tại Dev-T1 / T2 / T3 | 81 / 203 / 304 |
| R12 `c003, c006, c007, c008, c009` bị loại tại Dev-T1 | 5/5 |
| Hash raw đã kiểm trên byte thật | DEV-02 149/149, DEV-03 127/127, DEV-04B 28/28 |

Cutoff lấy từ `outputs/v4_stage7_dev_replay/20261125_v2_0_d1/replay_manifest.json` (`Dev-T1` 2025-08-31T23:59:59Z, `Dev-T2` 2026-02-28T23:59:59Z, `Dev-T3` 2026-08-31T23:59:59Z).

## 5. Kiểm nghiệm

- `tests/kg_pipeline/test_s410_dev06_consolidate.py`: **12/12 đạt** (WSL, bộ phụ thuộc khóa). Test đọc Parquet từ đĩa, truy ngược từng claim về đúng dòng và đúng byte trong trace nguồn, kiểm mọi cờ theo cutoff, kiểm 5 claim R12, và chạy hợp nhất hai lần vào hai thư mục mới để so SHA-256.
- Cộng bộ DEV-04/DEV-05: **19/19 đạt**.
- `ruff check --no-cache .` toàn repo: **đạt** (WSL, Ruff 0.15.20).

## 6. Giới hạn cần nêu khi dùng bảng

1. **Trùng mốc với DEV-02.** 14 trong 28 claim DEV-04B có mốc capture trùng với một capture DEV-02 đã biết của cùng URL. Cột `capture_origin` ghi điều này. Đây không phải bằng chứng độc lập thêm vào.
2. **Locator DEV-02 trỏ tới archive S44-004.** Log `raw_acquisition_log.jsonl` không nằm trên đĩa trong repo. DEV-02 đã đối chiếu với archive khi chạy (SHA-256 `9d72dfce…`). DEV-06 kiểm hash blob và giữ locator. Riêng `batch_016` và `batch_021` đã được xác thực trong DEV-05 bằng bản sao trong zip.
3. **R45 là chưa xác định, không phải không có bản lưu.** Lý do là lỗi kết nối trong đợt dò DEV-03.
4. **R21/R41 chưa xác định là do phạm vi bằng chứng đã dùng hết**, xem [DEV-05](../../S410-DEV-05/arm1_r2_seed20261129_8d5778a0/REPORT.md).
5. **Script DEV-05 đã khóa.** Bản làm việc đã bỏ 2 import F401; bản gốc nguyên byte nằm ở artifact (SHA-256 `8a5fee53…`). `s410_dev05_verify.py` chỉ tái lập được khi dùng artifact, vì guard so hash với bản đã khóa.

## 7. Hash tham chiếu

| Tệp | SHA-256 |
|---|---|
| `claim_temporal_evidence.parquet` | `c09e99ea468c9b563f4ccb695c8196ec155d9f84d1f99aa22b4391186abc7bc1` |
| `manifest.json` | `32015f9ad02a50c1ea8a8e685610f0e0037651b4adcf7103693a88d7a66962d1` |
| `scripts/s410_dev06_consolidate.py` | `df8a25f71cfbb6c7d90fc28c9ce2bdb4b151f4b318e40e4b00354217bf943208` |
| `tests/kg_pipeline/test_s410_dev06_consolidate.py` | `8a975a18a771900a0550a5c4354b9253bafadcb5ead6e62c5a566aaee06792f4` |
| `docs/audit/S410-DEV-05/.../artifacts/s410_dev05_offline.py.txt` (bản gốc đã khóa) | `8a5fee532d74a571a966865503e67c9995210b0d5f21c0403a13909e1e2e05cd` |
| `scripts/s410_dev05_offline.py` (bản làm việc, đã bỏ 2 import) | `1af17cc384e12f84f67f16ca233fb39c4a29de49c5af20552101001510ef123c` |
| `docs/audit/S410-DEV-02/.../recovery_trace.csv` | `f5dfc4337f448504c52b7e303833e62fb8b4998be76c03b6fdea26b4a07bfaec` |
| `docs/audit/S410-DEV-03/.../claim_trace.csv` | `36c4aeb66ee07a364c2fa8a5562739d2f1f518363a77285534e63ef495900daf` |
| `docs/audit/S410-DEV-04B/.../offline_trace.json` | `757dcccfcaf36268e8da99e65cdb794f09a577d96acefc1e4596bbb319995d46` |
| `outputs/v4_stage7_dev_replay/.../replay_manifest.json` | `e0579645aa2d38fd71ae632486e8cb8b4bb7bf40104702d6c638f75b2bd9bcbb` |
