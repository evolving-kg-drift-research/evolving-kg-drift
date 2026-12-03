# M1-S46-PREEXEC-REVIEW-01 — Kiểm chứng độc lập gói `m1_s46_ready_02`

Ngày: 2026-12-03 (Asia/Bangkok). Phạm vi: kiểm chứng độc lập, chỉ đọc (`network_requests: 0`, không sửa gói đã khóa, không chạy Stage 4.6 production).

## 1. Kết luận tổng hợp

- **Trạng thái kiểm chứng gói hiện hành (`m1_s46_ready_02`):** **PASS (mức kỹ thuật & toàn vẹn artifact cục bộ)**; **BLOCKED (mức nghiệm thu khoa học)** theo đúng thiết kế do chưa có review nội dung và chưa có quyết định thực thi.
- **Không phát hiện lỗi ảnh hưởng tính đúng hoặc provenance** trong workspace `outputs/m1_s46_preexec_01/workspace`.
- **Phát hiện 1 rủi ro tái lập từ clone sạch (EOL normalization — MEDIUM):** ghi nhận chi tiết ở Mục 4; không sửa hash trong manifest `m1_s46_ready_02`.

## 2. Kết quả đối chiếu hash & provenance

| Thành phần | Giá trị kỳ vọng / khóa | Kết quả kiểm chứng độc lập | Trạng thái |
|---|---|---|---|
| `stage_4_6_inputs_manifest.json` (audit vs workspace vs `input_ref.json`) | `f821f42e74ebfdd91b2bb0c3c11b38369a82a0d29cd60b01e6a7be3827665e53` | Khớp tuyệt đối cả 3 bản | **PASS** |
| 6 tham chiếu trong `references` (`acceptance_audit`, `content_reviews`, `corpus_scope`, `document_bundle`, `filter_policy`, `ontology`) | Khóa trong `stage_4_6_inputs_manifest.json` (gồm `document_bundle.json` = `b485d23d2ad22cbbd7217b31e6e55aac412c9ed0549c9948464e29999955696a`) | 6/6 khớp SHA-256 thực tế trong workspace | **PASS** |
| `previous_stage_report_ref` (`runs/m1_s45_exec_01/reports/acceptance_c858c06688eb4f6d88c11a380632d08d.json`) | `dad4ef9acad12679055c5b33f575c65ffdd225b52f0eeda0b9c414539a877f59` | Khớp SHA-256 thực tế | **PASS** |
| Parent Stage 4.5 Parquet (`m1_s45_exec_01/tables/`) | `document_clusters.parquet`, `near_duplicate_candidates.parquet`, `lineage_edges.parquet` | Đủ 3 tệp (`9c4feeb9…`, `6d74df96…`, `7b8b0b62…`) | **PASS** |
| Fingerprint mã nguồn (`package_fingerprint_for_src_root`) | `5cea528672d3bea94fa51fdd73a843cd4539d7da0ec81cc5c7db2bf1e853e212` | Khớp giữa `repo/src`, `workspace/src` và `loaded_package_fingerprint()` | **PASS** |
| 11 tệp mã/config/test trong `verification_receipt.json` | 11 SHA-256 trong `source_hashes` | 11/11 khớp tuyệt đối (mã không đổi sau khi chạy 91 test) | **PASS** |
| Đối chiếu config repo vs workspace (`config_baseline.json`, `ontology.yaml`, `filter_policy_v2.yaml`) | `d492163e…`, `51bb40fb…`, `9bc19cb6…` | 3/3 khớp giữa repo và workspace | **PASS** |

## 3. Kiểm chứng preflight & guard trực tiếp

Chạy trực tiếp `evaluate_stage_4_6_readiness(WS, "m1_s46_ready_02", inputs_ref)` (chỉ đọc):

- `technical_status`: **`PASS`**
- `scientific_status`: **`BLOCKED`**
- `strict_memberships`: `5147`, `body_variants`: `4957`
- `content_reviews`: **`0`**
- `execution_approval_required`: `true`; `approve_stage_4_6_m1_s46_ready_02_NOT_GRANTED` **không tồn tại** trong cả `decisions/decision_log.jsonl` của repo và workspace.
- `producer_executed`: `false`; `runs/m1_s46_ready_02/tables/` **rỗng** (`[]`).
- `network_requests`: `0`.
- **Kiểm thử hồi quy:** Toàn bộ 11 tệp nguồn/test trong `verification_receipt.json` giữ nguyên SHA-256 so với thời điểm chạy 91 test hồi quy + Ruff + W1/G1/W7, nên không cần chạy lại bộ test ở bước này.

## 4. Đánh giá rủi ro chuẩn hóa EOL của Git

Kiểm tra `.gitattributes` (`* text=auto eol=lf`), `git config core.autocrlf` (`true` trên Windows) và `git ls-files --eol`:

- Các tệp JSON/JSONL khóa trong `docs/audit/M1-S46-PREEXEC-01/` (`stage_4_6_inputs_manifest.json`, `reconciliation_scope.json`, `verification_receipt.json`), `config/filter_policy_v2.yaml`, `config/ontology.yaml`, và `data/manifests/config_baseline.json` hiện đều là **LF thuần** (`crlf: 0`) — **không bị lệch byte khi commit/clone**.
- Ngược lại, `config/schema.yaml` (`1081 CRLF`), `src/kg_pipeline/stage_4_6.py` (`586 CRLF`), `src/kg_pipeline/contracts.py` (`1400 CRLF`), `src/kg_pipeline/acceptance_runner.py` (`197 CRLF`) đang có CRLF trên đĩa (`w/crlf`) trong khi Git index lưu LF (`i/lf`, `attr/text=auto eol=lf`); `decisions/decision_log.jsonl` có `1 CRLF / 62 LF`.
- **Tác động:** Không ảnh hưởng workspace cục bộ hiện tại (`outputs/m1_s46_preexec_01/workspace`), nhưng trên **clone sạch** từ Git, các tệp này sẽ được checkout với LF nên SHA-256 của `config/schema.yaml` và `producer_code_fingerprint_sha256` sẽ khác với bản CRLF đã khóa trong `m1_s46_ready_02`.
- **Biện pháp:** Không sửa hash trong manifest `m1_s46_ready_02`. Khi lập gói Stage 4.6 tiếp theo (sau đối soát 24 ca và review nội dung), cần tạo từ bản checkout LF chuẩn để đảm bảo tái lập byte-for-byte từ clone sạch.
