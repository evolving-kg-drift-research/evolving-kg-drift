# M1-CAPTURE-01 — Tách capture khỏi revision và chuẩn hóa `archive_datetime` (F2)

- **Ngày:** 2026-12-01
- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (chưa `EXECUTED` / `VERIFIED` trên run production thật).
- **Quyết định đã ghi (`decisions/decision_log.jsonl`, dòng 51):** `m1_capture_01_f2_capture_revision_separation_20261201` (`NEW_RUN_ONLY`; bảo toàn nguyên vẹn prefix `86.764` byte SHA-256 `0fac9884ae79a04fdab7347cff52a5883fc0525552664605908f26e0153474f6`; hash mới `300ea4cd5fa0ec20ae80fc1db8bcd50abe83428ebd41adad2b5f4ec9a43b6c25`).
- **Ngân sách mạng:** `0` request. **Chưa đụng:** part `v3.1`, artifact `S410` (`304/319`), guard `Stage 4.11`, `Gate A`, `G1/G2`, `data/locked_test/`.

## 1. Nguyên nhân gốc rễ (F2)

Tại điểm đọc bằng chứng dùng chung [`_recovery_row()`](../../../src/kg_pipeline/inventory.py) trong `src/kg_pipeline/inventory.py`, mã trước đây dùng fallback vô điều kiện:

```python
archive_datetime, _ = _first_string(record, "archive_datetime", "archive_or_revision_datetime")
```

Do đó một trường mang nghĩa *"capture hoặc revision"* (`archive_or_revision_datetime`) chưa được phân loại có thể bị nâng thành `archive_datetime` trên `retrievals`, `source_versions` và `raw_source_versions`. Đồng thời, `_recovery_row()` và validator `contracts.py` chưa chuẩn hóa `archive_datetime` về UTC hoặc chặn kèm locator khi giá trị capture khai báo sai định dạng / thiếu múi giờ.

## 2. Quyết định ngữ nghĩa và phạm vi thay đổi

- **Đối chiếu trước khi sửa và khép kín `M1-CAPTURE-REVIEW-01`:** Đã đọc đối chiếu `src/kg_pipeline/acquisition.py` (đã chuẩn hóa `archive_datetime` sang UTC qua `_parse_aware_utc` khi ghi log mới; không cần sửa thêm), `docs/data_pipeline_spec.md` (§8.4, §8.9, §14), và `src/kg_pipeline/retrieval_evidence.py`. Ở lần đối chiếu ban đầu, `retrieval_evidence.py` tương thích với producer mới nhưng chưa kiểm chứng đầy đủ tính nhất quán của `archive_datetime` (`M1-CAPTURE-REVIEW-01`, mức `MEDIUM`): `_check_retrieval()` mới đối chiếu `source_id`, `final_url`, `retrieved_at_real` với record gốc, và `_check_version()` chưa đối chiếu `archive_datetime` với retrieval tham chiếu. Trong đợt khép kín F2 bổ sung, `retrieval_evidence.py` đã được cập nhật để:
  - Đối chiếu `retrievals.archive_datetime` với trường `archive_datetime` tường minh trong record gốc theo cùng thời điểm UTC (không so chuỗi nguyên văn; record chỉ có trường legacy `archive_or_revision_datetime` thì giá trị capture dự kiến vẫn là `null`).
  - Đối chiếu `source_versions.archive_datetime` với `retrieval.archive_datetime` theo cùng thời điểm UTC.
  - Không thêm fallback, không thay đổi schema hoặc dữ liệu lịch sử; giữ nguyên quyết định ngữ nghĩa đã ghi (`m1_capture_01_f2_capture_revision_separation_20261201`).
- **Giữ nguyên schema vật lý:** `config/schema.yaml` không đổi (`schema_physical_sha256 = 30e72b1bfa29119c861882c471abd242b152e7f37a263aad65d33e0f9467d0d2`).
- **Quy tắc F2 đã triển khai:**
  1. **Crawl trực tiếp, không có capture:** giữ `archive_datetime = null`; vẫn đủ điều kiện `strict` nếu đạt đủ bằng chứng thu nhận (`source_id`, `final_url`, `retrieved_at_real` có múi giờ, outcome hợp lệ).
  2. **Có `archive_datetime` tường minh:** kiểm tra chuỗi ISO-8601 có múi giờ và chuẩn hóa về UTC (`+00:00`) bằng `_parse_aware_utc()` trong `inventory.py`; giữ nguyên liên kết tới record gốc (`evidence_path`, `evidence_locator`, `evidence_file_sha256`, `evidence_record_sha256`). Việc đọc trường này không tự chứng nhận `evidence_observed_at` của Stage 4.10.
  3. **Chỉ có `archive_or_revision_datetime`:** không chuyển sang `archive_datetime` (`archive_datetime = null`); giữ nguyên record gốc và ghi nhận thiếu căn cứ phân loại bằng `UNCLASSIFIED_ARCHIVE_OR_REVISION_DATETIME` (`severity="REVIEW"`, `blocks_strict_input=False`) trong `missing_coverage_ledger` và `provenance_recovery_ledger`. Không xây adapter suy diễn heuristic cho trường legacy trong đợt này.
  4. **Thời điểm sửa bài, xuất bản hoặc thu nhận:** không bao giờ dùng để lấp `archive_datetime`.
  5. **Timestamp capture khai báo sai định dạng, rỗng, sai kiểu hoặc thiếu múi giờ:** fail-closed với `ContractError` nêu rõ `evidence_path` và `evidence_locator` (cả ở `_recovery_row()` lẫn `validate_retrieval_rows()` / `validate_source_version_rows()`, và kiểm múi giờ cho `archive_or_revision_datetime` ở `validate_raw_source_version_rows()`).
  6. **Cùng thời điểm UTC với offset khác nhau (ví dụ `+00:00` và `+07:00`):** chuẩn hóa thành cùng một mốc UTC.
  7. **Các giá trị capture xung đột theo hợp đồng hiện hành:** giữ nguyên cơ chế chặn `CONFLICTING_ARCHIVE_DATETIME` trong `build_raw_source_version_rows()` và báo lỗi `S44-005`, không chọn sớm nhất hay muộn nhất.

### Tệp đã thay đổi
- `src/kg_pipeline/inventory.py` (`_normalize_capture_datetime`, `_has_unclassified_archive_or_revision`, cập nhật `_recovery_row`, tham số tùy chọn `unclassified_archive_records` ở `scan_acquisition_evidence`, và ghi ledger thiếu căn cứ trong `run_inventory`)
- `src/kg_pipeline/contracts.py` (`_validate_strict_archive_datetime` cho strict `retrievals` & `source_versions`, kiểm múi giờ cho `raw_source_versions.archive_or_revision_datetime`)
- `src/kg_pipeline/retrieval_evidence.py` (`_parse_capture_instant`, `_capture_instants_match`; đối chiếu `archive_datetime` theo mốc UTC trong `_check_retrieval()` và `_check_version()` cho `M1-CAPTURE-REVIEW-01`)
- `tests/kg_pipeline/test_inventory.py` (3 hàm test / 7 ca cho F2, chuẩn hóa UTC, không fallback, và báo lỗi kèm locator)
- `tests/kg_pipeline/test_retrieval_timestamps.py` (3 hàm test / 8 ca cho strict `archive_datetime`, `_recovery_row`, và `raw_source_versions`)
- `tests/kg_pipeline/test_retrieval_evidence_files.py` (5 hàm test / 8 ca bổ sung cho `M1-CAPTURE-REVIEW-01`: capture bịa trên live/legacy, sai lệch record↔retrieval, sai lệch retrieval↔source_version, khớp khác offset, và live/legacy `null`)
- `decisions/decision_log.jsonl` (nối thêm dòng 51)
- `docs/audit/M1-CAPTURE-01/REPORT.md` (báo cáo này)
- `docs/PROGRESS.md` (cập nhật mục `M1-CAPTURE-01`)

## 3. Kết quả kiểm chứng

Chạy trên môi trường WSL (`Python 3.11.18`, `~/.venv-evolving-kg`) do Windows `.venv` bị Application Control chặn `pyarrow.parquet`:

| Kiểm tra | Kết quả | Ghi chú |
|---|---|---|
| TDD RED đợt đầu (`test_retrieval_timestamps.py` + các ca F2 trong `test_inventory.py`) | `14 failed, 1 passed, 23 deselected` | Trước khi sửa `inventory.py` / `contracts.py` |
| 6 suite yêu cầu đợt đầu (`test_inventory.py`, `test_recovery_inventory.py`, `test_retrieval_timestamps.py`, `test_retrieval_strict_contract.py`, `test_retrieval_evidence_files.py`, `test_acquisition_attempts.py`) + hồi quy (`test_typed_contract_audit.py`, `test_source_revision_edges.py`) | **`101 passed`** + **`35 passed`** | Kết quả trước khi sửa bổ sung `retrieval_evidence.py`; giữ phạm vi không chạy lại suite dài |
| TDD RED `M1-CAPTURE-REVIEW-01` (`test_retrieval_evidence_files.py`) | `6 failed, 17 passed` | 6 ca sai lệch `archive_datetime` fail trước khi sửa `retrieval_evidence.py` |
| Nhóm liên quan sau khi sửa `retrieval_evidence.py` (`test_retrieval_evidence_files.py`, `test_retrieval_timestamps.py`, `test_retrieval_strict_contract.py`) | **`71 passed`** | Toàn bộ 6 ca RED chuyển sang PASS cùng các ca khác offset và `null` |
| Nhóm F2/UTC trong `test_inventory.py` (`-k "f2 or utc"`) sau khi sửa `retrieval_evidence.py` | **`4 passed, 18 deselected`** | Xác nhận `verify_retrieval_evidence` trên fixture `run_inventory` |
| Kiểm chỉ đọc trên `v3.1` (`docs/audit/M1-RETRIEVAL-01/v31_read_only_check.py.txt`) sau khi sửa `retrieval_evidence.py` | `20.698` dòng/bảng (`5.271` strict/bảng); `0` lỗi liên kết (`files=False`); `5.271` `EVIDENCE_FILE_MISSING` (`files=True`) | Tương thích đọc bảng `v3.1`; `5.271` `EVIDENCE_FILE_MISSING` là lỗi tham chiếu chưa kiểm được, không phải `5.271` file riêng biệt hay `5.271` dòng chắc chắn sai |
| `audit-schema` (`PYTHONPATH=src python -m kg_pipeline --repo-root . audit-schema`) | **`8/20 PASS`**, tổng thể **`BLOCKED`**, exit `2` | Phản ánh độ phủ hợp đồng bảng (không phải % hoàn thành nghiên cứu); `schema_physical_sha256` giữ nguyên `30e72b1b…` |
| `ruff check --no-cache .` & `git diff --check` | **All checks passed**, exit `0` | Chạy sau khi hoàn tất chỉnh sửa code và test |

## 4. Giới hạn kiểm chứng dữ liệu thật và bước tiếp theo

1. **Chưa đo được số dòng lịch sử chịu ảnh hưởng F2:** Trong checkout hiện tại chưa có đủ cây bằng chứng nguồn (`data/stage_4_3_runs/`, `data/stage_4_4_runs/` vắng mặt; kiểm tra `v3.1` với `files=True` ghi nhận `5.271` lỗi tham chiếu `EVIDENCE_FILE_MISSING` do thiếu cây file nguồn, không phải `5.271` file riêng biệt hay `5.271` dòng chắc chắn sai), nên chưa xác định được bao nhiêu bản ghi thu thập lịch sử từng đi qua nhánh fallback `archive_or_revision_datetime` hay có sai lệch `archive_datetime` thực tế.
2. **Ý nghĩa của kiểm tra lại hai part `v3.1`:** Việc đọc lại `retrievals.parquet` và `source_versions.parquet` của `v3.1` đạt kiểm tra tương thích chỉ chứng minh các part lịch sử vẫn đọc và liên kết được dưới hợp đồng hiện hành; **nó không chứng minh producer mới đã tạo ra đúng dữ liệu thật**.
3. **Các giữ nguyên và rủi ro còn tồn tại:** Giữ nguyên kết quả Dev `304/319` (`S410-DEV-06`), guard `_approved_temporal_inputs()` của Stage 4.11, và trạng thái `BLOCKED` của `Gate A`, `G1/G2` production. Rủi ro chính vẫn là thiếu file bằng chứng nguồn trên đĩa để xác minh dữ liệu thật và việc bundle `outputs/s410_repro_inputs/s410_repro_inputs.zip` chưa có bản lưu độc lập.
4. **Bước kế tiếp:** `M1-CAPTURE-01` (F2, gồm `M1-CAPTURE-REVIEW-01`) đã khép lại ở mức `IMPLEMENTED / TESTED`; bước kế tiếp là chuyển sang **F3** (phân biệt sự kiện thu nhận thật với metadata chỉ tham chiếu blob trong `retrievals`), chưa gộp **F4** trong cùng đợt.
