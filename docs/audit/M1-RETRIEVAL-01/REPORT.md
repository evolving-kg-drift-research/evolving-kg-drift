# M1-RETRIEVAL-01 — Ràng buộc strict và liên kết bằng chứng

Ngày 01/12/2026. Mã ở mức IMPLEMENTED / TESTED. Việc đọc v3.1 trong đợt này kiểm tra hợp đồng dòng và liên kết giữa hai bảng. Kiểm chứng file bằng chứng nguồn còn bị chặn do thiếu file trong checkout.

## Hành vi hiện tại

- `contracts.py` yêu cầu trạng thái, cờ Boolean và các trường bắt buộc theo strict/partial. Dòng strict cần `VERIFIED_ACQUISITION_EVIDENCE`, thời điểm thu nhận có múi giờ và tham chiếu bằng chứng đầy đủ. Strict `recorded_event_time_field` phải là `retrieved_at_real`, cùng giá trị `recorded_event_at`. Dòng partial giữ trạng thái giải trình.
- `retrieval_evidence.py` kiểm file, hash file, locator, hash record, liên kết blob và các trường nguồn/URL/thời điểm. Kiểm source version tham chiếu retrieval strict với các trường liên quan khớp nhau.
- Gate A-004 gọi bộ kiểm bằng chứng với kiểm file bật mặc định. Tùy chọn `files=False` trong script kiểm v3.1 chỉ phục vụ đối chiếu liên kết khi thiếu cây bằng chứng.
- Comment trong `config/schema.yaml` đã đồng bộ với quy tắc F7/F6. Các khai báo vật lý được giữ đúng nullability hiện hành.

## Bằng chứng kiểm thử

| Kiểm tra | Kết quả | Hồ sơ |
|---|---|---|
| TDD RED | 27 failed, 5 passed, 1 error | `red_run.log` |
| Bộ mới sau sửa | 47 passed | `green_run_1.log` |
| Suite ảnh hưởng đã chạy nền | 582 passed, 10 skipped, 1 failed; 2.814,24 giây | `affected_run.log`, `affected_command.sh.txt` |
| Audit cuối sau sửa comment | 8/20 PASS, tổng thể BLOCKED | `audit_schema_final.json` |
| Ruff cuối toàn repo | All checks passed, exit 0 | `ruff_final.txt` |

Lỗi của suite ảnh hưởng là `tests/test_x1_execution.py::test_gold_preflight_reads_live_33_dev_ledger_read_only`, báo `X1_GOLD_LEDGER_MANIFEST_MISMATCH`. Cùng lỗi đã xuất hiện trong baseline M1-SCHEMA-01. Suite này không bao gồm test M2 đang lỗi trong baseline toàn repo.

Log suite ảnh hưởng được thu hồi nguyên byte từ tiến trình trước, SHA-256 `5412b0770b0370074ee0f68d22e481b407bf5efe2d806887334d9e4231273acd`. Khi tiếp tục công việc, log đã có dòng exit và WSL đã hết tiến trình pytest. Sau đó chỉ sửa comment schema, lưu log và hoàn tất báo cáo. Audit trước/sau comment cho cùng toàn bộ kết quả bảng.

Hash schema cuối là `30e72b1bfa29119c861882c471abd242b152e7f37a263aad65d33e0f9467d0d2`; hash trước cập nhật comment là `eece8cd14ede3df657fbfa78b60dd79a28ce6bf25848eee38140271d713eb491`. Bản `audit_schema_after.json` giữ kết quả trước sửa comment.

## Đối chiếu v3.1 chỉ đọc

Script được giữ ở `v31_read_only_check.py.txt`; chạy bằng Python WSL của dự án. Đầu ra ở `v31_read_only_final.txt`.

- `retrievals` và `source_versions` đều qua `verify_parquet_artifact`, 20.698 dòng mỗi bảng.
- Mỗi bảng có 5.271 dòng strict. Đối chiếu liên kết với `files=False` có 0 issue.
- Với `files=True`, có 5.271 issue `EVIDENCE_FILE_MISSING`. Đây là 5.271 dòng tham chiếu file thiếu; số file thiếu duy nhất cần đếm riêng nếu lập kế hoạch khôi phục.

Kết quả xác nhận khả năng đọc và hợp đồng trên các Parquet hiện có. Việc file nguồn chưa có khiến căn cứ thu nhận từng dòng strict chưa được kiểm chứng đầy đủ tại checkout này. Gate A và production vẫn BLOCKED.

## Phạm vi hoàn tất và bước tiếp theo

Đã hoàn tất ghi nhận kiểm thử F7/F6, đối chiếu v3.1, comment schema và nhật ký tiến độ. Các chỉnh sửa producer về F2 (capture/revision), F3 (metadata và sự kiện fetch), F4 (sự kiện lặp qua nhiều log) còn mở. Đợt tiếp theo cần khóa quy tắc ngữ nghĩa cho run mới trước khi sửa producer.

Đợt tiếp tục này không chạy lại pytest toàn repo, không commit và không chạy stage production. Suite đã có kết quả nên không cần chạy lại chỉ vì cập nhật comment/tài liệu. Kiểm file nguồn đầy đủ phụ thuộc vào việc khôi phục cây bằng chứng đúng hash.
