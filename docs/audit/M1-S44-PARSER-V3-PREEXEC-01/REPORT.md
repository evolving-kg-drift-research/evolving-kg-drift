# M1-S44-PARSER-V3-PREEXEC-01 — Gói chuẩn bị & Preflight Replay Stage 4.4 (`tuoitre_parser_v3`)

Ngày: 2026-12-03 (Asia/Bangkok). `network_requests: 0`. **Đã dừng trước Stage 4.4 production; chưa chạy Stage 4.4, Stage 4.5 hay Stage 4.6.**

## 1. Kết quả thiết lập workspace sạch & Preflight

| Hạng mục | Kết quả | Chi tiết |
|---|---|---|
| Nguồn mã & EOL | **PASS (100% LF)** | Giải nén `git archive 8a1fa89` vào `outputs/m1_s44_parser_v3_preexec_01/workspace/` (`crlf: 0` trên toàn bộ mã/config). |
| Fingerprint mã LF | `befaae2484c1c59dbfe327e44f3a6b3e89e01a1fdee997a49cdffb3d20a3a2e1` | Khớp giữa `workspace/src` và `loaded_package_fingerprint()`. |
| Đầu vào Stage 4.3 & Source Lock | **PASS** | `source_lock_status = PASS`; `reconcile_stage_4_3 = PASS (5/5)`; sao chép vật lý `5.147` tệp raw strict (`3.618` VnExpress + `1.529` Tuổi Trẻ), giữ nguyên 100% workspace lịch sử. |
| Đối chiếu CLI | **PASS** | `inventory --help` xác nhận có cờ `--tuoitre-parser-version`. |
| Khởi tạo run | `m1_s44_parser_v3_01` | `run_manifest.yaml` `semantic_sha256 = a9e72dd3…`; thư mục `tables/` **rỗng** (`stage_4_4_executed = false`). |
| Baseline cấu hình (`mode="inventory"`) | **`PROPOSED_UNFROZEN` (cần khóa LF trước khi chạy `--scientific-locked`)** | `data/manifests/config_baseline.json` trong `8a1fa89` khóa hash CRLF cũ (`e599b4f6…`) của `config/schema.yaml`, trong khi bản checkout LF sạch có byte LF thuần. Không sửa hash cũ; cần phê duyệt baseline LF mới nếu chạy `--scientific-locked`. |

## 2. Hồ sơ bàn giao trong thư mục này

- [input_scope_manifest.json](input_scope_manifest.json): Khóa đường dẫn, số dòng và SHA-256 của 6 bảng tham chiếu lịch sử `m1_gate_a_run_01`, số lượng theo nguồn (`3.618` VnExpress + `1.529` Tuổi Trẻ) và hợp đồng khóa nối provenance ổn định.
- [preflight.json](preflight.json): Kết quả preflight đầy đủ trên workspace sạch.
- [execution_command.md](execution_command.md): Lệnh CLI chính xác cho Stage 4.4 (`--tuoitre-parser-version tuoitre_parser_v3`) và Gate A.
- [replay_verification_plan.md](replay_verification_plan.md): Tiêu chí nghiệm thu replay, kế hoạch ánh xạ ID toàn bộ đầu ra, kiểm FK và kiểm bất biến lịch sử.

## 3. Ba phụ thuộc ngoài mã (độc lập với replay)

1. Nhân lực review cho lô hiệu chuẩn 60 bài `calibration_batch_60_v2.jsonl`.
2. Đường dẫn ổ đĩa vật lý / kho lưu trữ độc lập cho sao lưu artifact ngoài Git.
3. Phê duyệt chính thức đề xuất `text_primary_scope_v1` (chưa áp dụng; replay Stage 4.4 không thay đổi phạm vi corpus).
