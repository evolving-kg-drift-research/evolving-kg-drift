# Báo cáo `M1-S45-INPUTS-01`: Gói đầu vào Stage 4.5 chuẩn bị từ `m1_body_parser_02`

- **Ngày:** `2026-12-02`
- **Nhánh:** `codex/x1-data-pilot` (commit nền `830f600`)
- **Trạng thái:** **`DRAFT_UNAPPROVED_NO_EXECUTION_DECISION`** (`ready_for_execution: false`, **`0` request mạng**). Chưa ghi quyết định `approve_stage_execution` vào `decisions/decision_log.jsonl`; **chưa mở chạy Stage 4.5 production**; giữ nguyên đóng `Gate A`, `G1/G2`, `Stage 4.9+`, `304/319` Dev, `v3.1`, `replay-01`, `replay-02`, `m1_body_parser_02` và `data/locked_test/`.

---

## 1. Thành phần gói đầu vào & SHA-256

| Tệp trong `docs/audit/M1-S45-INPUTS-01/` | Vai trò | Quy mô / Thống kê | SHA-256 |
|---|---|---|---|
| [`stage_4_5_inputs_manifest.json`](stage_4_5_inputs_manifest.json) | Manifest tổng hợp gắn run `m1_body_parser_02` (`c494194b…`), không có `execution_decision_id` (`null`) | `5` tham chiếu khóa hash + snapshot Gate A | `0e8a50d443e5a216d19fe7b6c195a39b456f0fd94baf260dad540eadec0717a9` |
| [`document_scope_manifest.json`](document_scope_manifest.json) | Phạm vi tài liệu & bảng upstream `m1_body_parser_02` (`run_manifest.yaml`, `input_lock.json`, `9` bảng Parquet) | `5.147` strict memberships, `4.957` body variants / clusters | `56e521f26b1b8e4e5632be5785b224f036909da5a55d2f15fb23d10995a307e9` |
| [`document_scope_memberships.jsonl`](document_scope_memberships.jsonl) | Danh sách ID đầy đủ (`membership_id`, `raw_candidate_id`, `raw_blob_sha256`, `body_variant_id`, `exact_cluster_id`, `canonical_document_id`, `source_version_ids`, `quality_flags`) | `5.147` dòng (`1.529` `tuoitre_congnghe` + `3.618` `vnexpress_sohoa`; giữ nguyên `4` `UNVERIFIED_ARTICLE_REGION_HOLD` + `4` `TITLE_SAPO_ONLY`) | `d48e93592e012dd0041a0f61913b53d9a4eee168761b2ac949904c10fb8f7a75` |
| [`dedup_policy.json`](dedup_policy.json) | Chính sách dự thảo `EXACT_BODY` (`exact_body_sha256_v1`) + ứng viên gần trùng (`shingle_5_jaccard_candidate_v1`, `auto_merge_allowed=false`, `default_merge_decision="NO_AUTO_MERGE"`) | `6` cặp chéo nguồn (`>= 0.25`) + `1.602` cặp cùng nguồn (`>= 0.80`) chỉ làm ứng viên | `5da6ad749162451493a2358cb2a56c7c9f11f5b8101272cb6c58e1c2d0b9e6d3` |
| [`copy_origin_evidence.json`](copy_origin_evidence.json) | Tổng hợp bằng chứng nguồn dẫn lại có chọn lọc (`curated_html_wire_attribution_v1`, không chứa trạng thái hoàn thành sau khi chạy) | `217` biến thể có attribution truy tới span body + HTML gốc; `4.740` giữ `UNKNOWN` | `8f0a0a71e535dcc78c60e634ffa89d8f06f676409338e01481c4ef17bc935eef` |
| [`copy_origin_candidates.jsonl`](copy_origin_candidates.jsonl) | Hồ sơ từng biến thể (`4.957` dòng) với `body_char_span`, `raw_html_char_span`, `raw_html_snippet`, `raw_blob_sha256` hoặc `evidence_status="UNKNOWN"` | `4.957` dòng (`99` `wire:reuters`, `29` `wire:afp`, `24` `wire:bloomberg`, `17` `wire:ttxvn`, `16` `media:cnbc`, `13` `media:cnn`, …) | `700f60a2ad48718c522a7760d414a3243ad5a9abf30093e71ff78deff63b4021` |
| [`gate_a_blocker_matrix.md`](gate_a_blocker_matrix.md) | Ma trận từng blocker Gate A (`A-001`, `A-005`, `A-006`, `A-007`, `A-010`) | Đối chiếu hiện có vs còn thiếu & hành động | Tệp Markdown audit |

---

## 2. Nguyên tắc bảo toàn đã áp dụng

1. **Tách cụm exact, ứng viên gần trùng và source lineage:** `6` cặp gần trùng chéo nguồn (`Jaccard 5-shingle 0,2528..0,4086` trên các chủ đề *NDAChain*, *AMD Ryzen AI 400 series*, *Giải thưởng Âu Lạc*) không có thông báo sao chép/dẫn nguồn lẫn nhau nên đều giữ `merge_decision="NO_AUTO_MERGE"`, `basis_ref=null` và `UNKNOWN`.
2. **Bằng chứng copy-origin truy vết tới HTML gốc:** chỉ `217 / 4.957` biến thể khớp nguồn dây/hãng tin hợp lệ được đối chiếu khớp đồng thời trên `body_blobs` và tệp HTML gốc `.bin` (`raw_blob_sha256`, `raw_html_char_span`); toàn bộ `4.740` biến thể còn lại giữ `UNKNOWN` (`basis_ref=null`), không suy đoán.
3. **Không điền trạng thái sau thực thi vào gói đầu vào & chưa ghi phê duyệt:** `copy_origin_evidence.json` không chứa trường hoàn thành sau khi chạy, `execution_decision_id` giữ `null`, và ma trận xử lý Gate A nằm tại [`gate_a_blocker_matrix.md`](gate_a_blocker_matrix.md).
