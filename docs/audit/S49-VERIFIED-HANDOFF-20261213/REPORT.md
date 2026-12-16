# Stage 4.9 · Bản bàn giao bất biến đã kiểm chứng (3.126 bài / 11.209 claim)

## 1. Tóm tắt bàn giao bất biến (`outputs/m1_s49_verified_handoff_20261213/`)

Bản bàn giao mới được biên dịch tất định từ A1 nguyên byte (`662fb525...`) và đủ 4 sổ quyết định nối tiếp (`s49_round02a_20261213.jsonl`, `s49_round02a_final3_20261213.jsonl`, `s49_struct_v1_641_20261213.jsonl`, `s49_residual_402_20261213.jsonl`), không sửa đổi A1, R2 hay bất kỳ sổ lịch sử nào (INV-03).

| Chỉ tiêu | Số lượng |
|---|---:|
| Tổng số bài đối chiếu với Stage 4.6 | 3.126 / 3.126 |
| Claim V5 giữ nguyên (bảo toàn `original_ordinal` & `claim_id`) | 10.992 |
| Claim `manual_review_a1_v1` gốc từ A1 (C1, C3) | 2 |
| Claim `manual_review_a1_v1` sửa từ 4 sổ Stage 4.9 | 215 |
| **Tổng claim trong `extracted_claims_verified.jsonl`** | **11.209** |
| Claim cách ly lưu đối chiếu trong `quarantined_claims_858.jsonl` | 858 |
| **Bảo toàn tổng claim A1 (`11.209 + 858`)** | **12.067** |
| Bài trộn `V5 + MANUAL` | 120 |
| Bài có dịch chuyển ordinal V5 khi bỏ claim cách ly | 295 |
| Claim `REVIEW_REQUIRED` còn mở | 0 |

## 2. Ba lỗi kỹ thuật đã vá & kiểm thử hồi quy (`39/39 pytest PASS`, `ruff 0 lỗi`)

1. **`M1-S49-Q7-402` (HIGH — `RESOLVED` ở mức `IMPLEMENTED / TESTED`):**
   - Sửa `src/kg_pipeline/stage_4_10_to_4_18_prod.py` bằng `evaluate_q7_s4_retraction(...)`: cấm `NEGATED` tự lấy phiên bản mới nhất để tạo `RETRACT`; chỉ cho phép `RETRACT` khi có `supersedes_version_id` tường minh cùng `LogicalFactID`, cha không sau con (`parent_obs <= child_obs`), và có căn cứ S4 (`revision_basis_ref`).
   - Toàn bộ claim `NEGATED` không đủ S4 và `HEDGED` được bảo toàn đầy đủ nguồn gốc vào `non_asserted_claims.jsonl`.
2. **`M1-S49-410-HANDOFF-001` (HIGH — `RESOLVED` ở mức `IMPLEMENTED / TESTED / VERIFIED`):**
   - Sửa `claim_lineage` trong `src/kg_pipeline/stage_4_10_to_4_18_prod.py` để hỗ trợ nguồn gốc cấp từng claim (`V5` / `MANUAL`) trong cùng bài báo và bảo toàn `original_ordinal` / `claim_id` gốc của V5.
3. **`M1-S49-410-SPAN-002` (HIGH — `RESOLVED` ở mức `IMPLEMENTED / TESTED / VERIFIED`):**
   - Sửa `ground_claim_exact_span` (`src/kg_pipeline/stage_4_10_exact_span_and_er.py`) để xác thực chặt tọa độ `[evidence_span_start, evidence_span_end)` tường minh và `evidence_text_hash` cho claim `MANUAL` (bao gồm 20 span ngoài lần khớp đầu và 92 trích dẫn lặp), đồng thời giữ chặn fail-closed với trích dẫn lặp chưa chốt tọa độ của V5 trong `src/kg_pipeline/stage410_handoff.py`.

## 3. Kiểm chứng độc lập toàn bộ 3.126 bài (`verify_handoff.py` → `PASS`)

- `3.126 / 3.126` bài khớp `body_variant_id` và `body_text_sha256` với Stage 4.6.
- `11.209 / 11.209` claim đạt đồng thời `claim_lineage`, `claim_assertion` (`ASSERTED=10.993`, `HEDGED=98`, `NEGATED=118`), `ground_claim_exact_span`, và `validate_claim_ontology_v2`.
- **`v5_anomalies = 0`** (0 trích dẫn V5 lặp nhiều vị trí, 0 lỗi `span_verified`, 0 lỗi `strict_ontology_valid`).
- **`determinism_exact_match = true`** (biên dịch lại trong bộ nhớ trùng từng byte SHA-256).

## 4. Kiểm toán chỉ đọc nhất quán `s49_works_at_affiliation_guideline_v1` (`works_at_checked_audit.json`)

- Tổng số claim `CHECKED` `works_at` trong bản bàn giao: **2.895**.
- Số ứng viên khớp mẫu từ khóa chỉ đọc (heuristic, chưa phải lỗi xác nhận): **873** (`source_attribution_only=594`, `negated_or_speculative_role=288`, `guest_or_interviewee_mention=15`).
- Không tự động cách ly hay sửa đổi bất kỳ claim `CHECKED` nào; danh sách đầy đủ lưu trong `outputs/m1_s49_verified_handoff_20261213/works_at_checked_audit.json`.

## 5. Trạng thái cổng

- **Stage 4.9 Production Handoff:** `VERIFIED` về mặt kỹ thuật & hợp đồng dữ liệu trên đủ `3.126` bài (`0` claim `REVIEW_REQUIRED` mở).
- **Stage 4.10–4.18 Production, G1–G5, W7, W8:** tiếp tục **`BLOCKED`** — chưa chạy Stage 4.10 Production cho tới khi chủ dự án phê duyệt rõ ràng theo `AGENTS.md §8.2`.
