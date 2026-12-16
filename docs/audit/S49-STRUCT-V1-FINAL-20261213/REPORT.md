# Stage 4.9 · Hoàn tất phân xử lô cấu trúc S49-STRUCT-v1 (641/641) · 13/12/2026

## Tóm tắt kết quả

- **Quyết định nối tiếp:** `s49_struct_v1_641_20261213` trong [decision_log.jsonl](../../../decisions/decision_log.jsonl) (`status: APPROVED_S49_STRUCT_V1_COMPLETE`, `depends_on: ["s49_round02a_partial_20261213", "s49_round02a_final_20261213"]`, bảo toàn từng byte tiền tố SHA-256 `e03c51a47a8a92c8339af76d7f54e41c91cf2f459900435bb630282569469843`).
- **Sổ 641 ca cấu trúc (append-only):** [s49_struct_v1_641_20261213.jsonl](../../../decisions/s49_struct_v1_641_20261213.jsonl) (SHA-256 `38e2ff39517fd1b996c90ec031e5b78d8722aa307eff601acc87c7ebe86c032b`). Toàn bộ A1, R2 và hai sổ `ROUND02A` giữ nguyên bất biến.
- **Minh bạch nguồn gốc (Q1 — Con đường A):**
  - Hồ sơ đối chiếu toàn văn 225 ca mẫu `s49-struct-v1-audit-2026-12-13T08-45-00-000Z.jsonl` (SHA-256 `11a944f1d1808a6bfb0e41af34a256c90b8f583d2dab377f5cef9d230ac6c159`, lưu bản xác minh tại [assisted_preaudit_225_verified.json](../../../outputs/m1_s49_struct_v1_final_20261213/assisted_preaudit_225_verified.json)) được khai báo trung thực là `assisted_serialized_preaudit_human_policy_approved` (không tuyên bố là nhật ký bấm tay trình duyệt), kết hợp kiểm tra xác định 100% trên toàn bộ `641/641` claim và phê duyệt chính sách trực tiếp của chủ dự án.
  - Tệp rải lại dấu thời gian `09-01-19-617Z.jsonl` (`75e53049...`) bị loại bỏ tường minh theo `AGENTS.md §4.6`.
- **Phân rã 641 phán quyết `QUARANTINE` (Q2 + Q3):**
  - `domain` (`459`): `QUARANTINE_ONTOLOGY_DOMAIN_RANGE_MISMATCH` (`459/459` vi phạm chặt Ontology v2.0; không tự đảo chiều/đổi kiểu).
  - `both` (`105`): `QUARANTINE_ONTOLOGY_AND_SELF_LOOP` (`105/105` vi phạm cả Ontology v2.0 lẫn self-loop; ghi đính chính chú thích range `Organization` cho `#199`, `#206`, `#208`).
  - `loop` (`77`, 100% trong mẫu): tách **`62`** `QUARANTINE_SELF_LOOP_V5_ERROR` (`58` ca gốc + `4` ca lỗi quote/thực thể `#092`, `#107`, `#125`, `#134`) và **`15`** `QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY` (giữ nguyên `entity_map_v2` không phân kiểu theo `AMEND-2026-007` để bảo toàn `237` thực thể đa nhãn / `34,7%` lượt nhắc A1).
- **Trạng thái hàng đợi Stage 4.9:** Đã đóng cộng dồn **`671 / 1.073`** (`30` `ROUND02A` + `641` `S49-STRUCT-v1`). Còn lại **`402`** claim mở tại [remaining_402.csv](../../../outputs/m1_s49_struct_v1_final_20261213/remaining_402.csv) (`repeat=192`, `verbatim=173`, `mixed=31`, `exception=6`). Stage 4.9 vẫn ở mức **`EXECUTED`** (chưa `VERIFIED`); Stage 4.10 Production và G1–G5, W7, W8 giữ nguyên **`BLOCKED`**.

## Tái kiểm tra chỉ đọc

```bash
.\.venv\Scripts\python.exe docs/audit/S49-STRUCT-V1-FINAL-20261213/verify.py
```
