# Báo cáo `M1-A005-SCOPE-01`: Chốt và chuẩn bị tập đầu vào strict cho run mới xử lý A-005

- **Ngày:** `2026-12-02`
- **Nhánh:** `codex/x1-data-pilot` (commit nền `171a228`)
- **Workspace cô lập mới:** `outputs/m1_a005_scope_01/workspace/` (`network_requests: 0`; không sửa `replay-01`, `replay-02`, `m1_body_parser_02`, `m1_s43_recovery_01`, `v3.1`, `304/319` Dev hay `data/locked_test/`; **không** nới `raw_input_blockers()`)
- **Trạng thái (`AGENTS.md §5.1`):** **`PREPARED / VERIFIED`** ở phạm vi chuẩn bị danh sách, sao chép workspace và đối soát bảo toàn; **chưa chạy `init-run`/`inventory` và chưa tuyên bố `A-005` hoặc `Gate A` `PASS`**.

---

## 1. Quyết định & hồ sơ phạm vi ([`decisions/decision_log.jsonl`](../../../decisions/decision_log.jsonl#L59))

- Nối tiếp `m1_a005_scope_01_strict_blob_input_scope_20261202` (dòng `59`, bảo toàn nguyên vẹn prefix `117.326` byte `SHA-256: 86751033...`; hash mới `e0d2bf6779c33df19b24c517ad2348e9f2a7c3bc40260910e29e9b7eba6f02c1`, `120.641` byte).
- **Quy tắc chọn (`acquisition_strict_raw_blob_scope_v1`):** chỉ chọn blob có `raw_kind == "RAW_BLOB"` và `strict_input_eligible is True` theo bằng chứng thu nhận đã kiểm chứng (`m1_body_parser_02`), tuyệt đối không lọc theo độ dài bài, loại quan hệ hay kết quả nghiên cứu.

| Tệp trong `docs/audit/M1-A005-SCOPE-01/` | Nội dung | Số dòng | SHA-256 |
|---|---|---:|---|
| [`scope_lock.json`](scope_lock.json) | Khóa run nguồn `m1_body_parser_02`, hash 6 bảng nguồn & quy tắc chọn | — | `3906439f418f7a27a60ffe53c24d442119eee7a9a45c706600b279ebf1675ee9` |
| [`included_raw_blobs.jsonl`](included_raw_blobs.jsonl) | `5.147` blob strict kèm `raw_candidate_id`, `retrieval_ids`, `source_version_ids`, `membership_id`, `body_variant_id`, `quality_flags` & locator | `5.147` | `c19632037ddc1dcf1350590520328a4630caac3fb8f38c559ab2a2bf58443f97` |
| [`excluded_raw_blobs.jsonl`](excluded_raw_blobs.jsonl) | `21` blob bất lợi kèm `unknown_reason`, `blocking_issue_ids`, `retrieval_ids` & locator (giữ nguyên loại trừ, không nâng thành strict) | `21` | `79103d802735851617fe135ce80d4148d0b0a482c5052bc097891ae6f7132ee6` |
| [`scope_manifest.json`](scope_manifest.json) | Hash danh sách, bảng đối soát bảo toàn & kiểm tra workspace mới | — | `2f446d0be7b94a9aceeb5588708181aedcc7c2e3d647598e68a8fb1b84d68a71` |

---

## 2. Chuẩn bị workspace & kiểm chứng bảo toàn phạm vi

- **Sao chép kiểm hash vào `outputs/m1_a005_scope_01/workspace/`:**
  - `data/raw/stage_4_4/blobs/sha256/`: sao chép đúng **`5.147 / 5.147`** blob strict (`0` blob trong `21` blob loại trừ có mặt ở raw root), `5.147/5.147` khớp SHA-256 & kích thước byte sau sao chép.
  - `data/stage_4_4_runs/`: sao chép nguyên bản **`28 / 28`** tệp (`27` `raw_acquisition_log.jsonl` + `reclassification_decisions.parquet`), **không cắt sửa log để che lần thu nhận thất bại**, `28/28` khớp SHA-256.
  - `data/stage_4_3_runs/stage4_3_final_20260906T144016Z/`: sao chép nguyên vẹn **`9 / 9`** tệp Stage 4.3 đã khôi phục từ `M1-S43-RECOVERY-01`, `9/9` khớp SHA-256.
- **Đối soát bảo toàn & provenance (`conservation_checks = all true`):**
  - `5.147 included + 21 excluded = 5.168` blob nguồn (`disjoint = true`, `0` blob bị sót).
  - `5.205` retrieval thuộc nhóm `5.147` strict (gồm **`58`** blob nhiều retrieval giữ nguyên toàn bộ lịch sử) + `66` retrieval thuộc `21` blob loại trừ = `5.271` retrieval nguồn.
  - Quét lịch sử pha trộn hợp lệ + thất bại trên cùng blob: `0 / 5.168` (`mixed_valid_and_failed = 0`), quy tắc bảo toàn đủ toàn bộ `retrieval_ids` nếu phát sinh.
  - Đủ **`4 / 4`** blob `UNVERIFIED_ARTICLE_REGION_HOLD` và **`4 / 4`** blob `TITLE_SAPO_ONLY` đều nằm trong `included_raw_blobs.jsonl` và hiện diện khớp SHA-256 trong `outputs/m1_a005_scope_01/workspace/`.

---

## 3. Điểm dừng & bước kế tiếp

- **Đã xong:** Gói phạm vi `M1-A005-SCOPE-01` và workspace cô lập sẵn sàng cho bước tiếp theo.
- **Chưa làm:** Chưa chạy `inventory`, chưa tuyên bố `A-005` hoặc `Gate A` `PASS`, chưa sửa `A-007`, chưa chạy `Stage 4.5`. *(Lưu ý: do giữ nguyên bản `27` log thu nhận gồm cả `66` sự kiện của `21` blob đã loại, bước kiểm `Gate A` / `A-005` trên run mới sẽ xác minh trực tiếp hành xử thực tế của `inventory` và `raw_input_blockers()` khi đối chiếu log nguyên bản với tập `5.147` blob.)*
- **Bước kế tiếp:** **`A-007`** — rà từng file và phê duyệt baseline cấu hình phù hợp (không duyệt đồng loạt 13 file chỉ để khớp hash, không tạo config LLM giả); sau khi phạm vi và baseline cùng hoàn tất mới khởi tạo run chính thức để kiểm `A-001`, `A-005`, `A-007`, `A-010` và toàn bộ `Gate A`.
