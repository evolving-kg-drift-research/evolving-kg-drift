# Ghi chú các run chuẩn bị Stage 4.6 bị thay thế (`SUPERSEDED`)

Ngày: 2026-12-04. Không xóa bất kỳ run hay thư mục đầu vào lịch sử nào trong `outputs/m1_s44_parser_v3_preexec_01/workspace/runs/`.

| Run ID | Trạng thái | Nguyên nhân bị bỏ / thay thế | Run thay thế |
|---|---|---|---|
| `m1_s46_ready_04` | `SUPERSEDED_FAILED_PREFLIGHT` | Chạy `scripts/prepare_stage46_package.py` từ repo root làm nạp `src/` CRLF thay vì `WS/src` LF (`ArtifactConflict: Loaded Python code differs from the initialized run`). | `m1_s46_ready_08` |
| `m1_s46_ready_05` | `SUPERSEDED_FAILED_PREPARE` | Trùng thư mục audit bất biến `docs/audit/M1-S46-READY-04/stage_4_6_inputs_manifest.json` (`Refusing to overwrite immutable artifact`). | `m1_s46_ready_08` |
| `m1_s46_ready_06` | `SUPERSEDED_BLOCKED_PREFLIGHT` | Trỏ `previous_stage_report` tới `stage_4_5_execution.json` thay vì báo cáo nghiệm thu `acceptance_*.json` (`Previous stage was not independently validated PASS`). | `m1_s46_ready_08` |
| `m1_s46_ready_07` | `SUPERSEDED_BLOCKED_PREFLIGHT` | `acceptance_m1_s45_parser_v3_01.json` thiếu trường bắt buộc `scope: "artifact_backed_stage"` (`Previous stage was not independently validated PASS`). | `m1_s46_ready_08` |

**Lưu ý vận hành:** `m1_s46_ready_08` là gói chạy thử kỹ thuật (`TECHNICAL_PREFLIGHT_PASS`, `tables/` rỗng). Chỉ dựng **đúng một gói cuối** khi toàn bộ review người (`content_reviews` + `modality_reviews`) và `acceptance_audit` đã hoàn tất.
