# M1-DOCUMENT-CONTRACT-01 — Hoàn thiện hợp đồng `document_memberships`, chốt thiết kế `document_clusters` và danh sách đầu vào đủ điều kiện

## 1. Trạng thái & Tiêu chí dừng (`AGENTS.md §5.1`)

- **Trạng thái:** **`IMPLEMENTED / TESTED`** (hợp đồng `document_memberships`, `config/schema.yaml`, `contracts.py`, các bài test đơn vị/liên bảng) và **`VERIFIED`** đối với **kiểm hợp đồng trên `5.147` dòng `document_memberships` thật của `replay-02`** cùng tương thích đọc **`5.168` dòng `v3.1` lịch sử**.
- **Commit trước khi mở đợt:** Hồ sơ `M1-INVENTORY-REPLAY-02` và `docs/PROGRESS.md` đã được commit kiểm soát tại `9b5a4e03e15272a5c7dd1c853384be59f232b9e6`.
- **Biên dự án giữ nguyên:** Không chạy thêm Stage 4.5 production, không gán nhãn hay thêm cạnh, không scale corpus, không thay đổi `outputs/m1_inventory_replay_01/` hay `outputs/m1_inventory_replay_02/`. `Gate A`, `G1/G2`, `Stage 4.10` (`304/319` Dev), `Stage 4.11+`, `v3.1` và `data/locked_test/` giữ nguyên đóng; chưa freeze cấu hình.

## 2. Hoàn thiện hợp đồng `document_memberships`

| Tệp thay đổi | SHA-256 / Vai trò | Nội dung thay đổi tối thiểu |
|---|---|---|
| `config/schema.yaml` | `c3b047068e95d76f8c89e057b2df7fcb8f00cc974b270d59d45f1dcecc496cf9` | Khai báo đầy đủ `columns` (10 trường, `arrow_type` và `nullable: true` khớp schema PyArrow runtime để giữ tương thích đọc artifact lịch sử), `primary_key: [membership_id]`, và `foreign_keys` (`raw_blob_sha256`, `raw_candidate_id`, `body_variant_id`, `exact_cluster_id`) |
| `src/kg_pipeline/contracts.py` | `53ff45e6efcc9efdeac180624f01fc68da37e69e966efd31f93b8ab79f6f3ab0` | Bổ sung `validate_document_membership_rows()` vào `validate_rows()` (kiểm PK, boolean `strict_input_eligible`, `retrieval_ids_json` là danh sách JSON hợp lệ không trùng lặp và khác rỗng khi strict, cấm trạng thái bất lợi/ineligible ở dòng strict, kiểm ghép cặp `body_variant_id`/`exact_cluster_id`/`BODY_EXTRACTED`); mở rộng `validate_foreign_keys()` kiểm từng `retrieval_id` trong `retrieval_ids_json`; bổ sung `validate_document_membership_provenance()` kiểm liên bảng (`raw_inventory`, `retrievals`, `body_variants`, `document_clusters`, kiểm cặp `raw_candidate_id`–`raw_blob_sha256` chống `CANDIDATE_BLOB_MISMATCH` cho finding `M1-DOC-REVIEW-01`, bảo toàn đủ toàn bộ `retrieval_id` của cùng blob và không lọt blob thuần bất lợi) |
| `src/kg_pipeline/gates.py` | `d9d0def96060cdbd072eb7780510043e10cb271a78e6ea10965cc` | Nối `validate_document_membership_provenance(table_rows)` vào `evaluate_gate_a()` tại check **`A-012`** (khép `M1-DOC-REVIEW-02`), giữ nguyên các điều kiện chặn `A-001`..`A-011` khác |
| `tests/kg_pipeline/test_typed_contract_audit.py`, `test_gate_a.py` & `test_inventory.py` | Kiểm toán schema, Gate A & end-to-end | Xác nhận `document_memberships` PASS trong `audit_machine_contract`, `document_clusters` giữ nguyên `BLOCKED`, kiểm âm PK/FK/`retrieval_ids_json`/strictness/non-strict blob/rơi mất retrieval, kiểm `CANDIDATE_BLOB_MISMATCH` (`M1-DOC-REVIEW-01`), kiểm `evaluate_gate_a` + CLI `verify --gate A` bắt `A-012 FAIL` khi bỏ bớt retrieval trên blob dùng chung (`M1-DOC-REVIEW-02`), và end-to-end `run_inventory` |

- **Tương thích đọc lịch sử & kiểm chứng trực tiếp trên dữ liệu thật (đã chạy lại sau sửa `M1-DOC-REVIEW-01/02`):**
  - `v3.1` (`5.168` rows): `arrow_schema_eq=True`, `validate_rows("document_memberships")`: đạt (giữ tương thích đọc `1` dòng `EMPTY_BODY`), `validate_foreign_keys`: **`0` lỗi**, `validate_document_membership_provenance`: **`0` lỗi**.
  - `replay-02` (`5.147` rows): `arrow_schema_eq=True`, `verify_parquet_artifact` (`semantic_sha256: c201af3257a3e8b3a9457a6912525ab6f28ab6097b4d51aa74ba91aae8951aa3`), `validate_rows`: đạt, `validate_foreign_keys`: **`0` lỗi**, `validate_document_membership_provenance`: **`0` lỗi**.
  - **Phép thử giả mạo trong bộ nhớ trên dữ liệu `replay-02` thật (sau bản sửa):** thay `raw_candidate_id` sang candidate strict thuộc blob khác -> `CANDIDATE_BLOB_MISMATCH`; bỏ 1 retrieval ở membership dùng chung 2 retrieval -> FK trả `[]` còn validator provenance bắt `MISSING_BLOB_RETRIEVAL_PROVENANCE`.
- **Kết quả `audit-schema` thực tế:** **`9/20 PASS` (`status: BLOCKED`)** — `document_memberships` chuyển sang **`PASS`**, `document_clusters` giữ nguyên **`BLOCKED`** (`PYARROW_MISSING_DECLARED_FIELDS`, `PYARROW_UNDECLARED_FIELDS`, `PHYSICAL_CONTRACT_MISMATCH`).
- **Kết quả pytest sau bản sửa `M1-DOC-REVIEW-01/02` (WSL, 4 suite liên quan hợp đồng/gate/inventory):** **`77 passed in 442.66s (0:07:22)`** (`test_typed_contract_audit.py` `30`, `test_gate_a.py` `3`, `test_gate_history.py` `3`, `test_inventory.py` `41`), `0` lỗi, `0` bỏ qua. *(Đợt trước bản sửa `contracts.py`/`gates.py` đã chạy 7 suite gồm thêm các suite provenance/C6 đạt `110 passed`.)*

## 3. Tóm tắt thiết kế `document_clusters` ([`contract_mapping.md`](contract_mapping.md))

- Giữ nguyên `document_clusters` hiện tại là cụm **trùng nội dung thân bài chuẩn hóa SHA-256** (`cluster_type="EXACT_BODY"`, `dedup_method="NORMALIZED_BODY_SHA256_V1"`, `policy_status="IMPLEMENTED_EXACT_ONLY"`).
- Giải thích đầy đủ từng trường `schema.yaml` / Stage 4.5 (`document_cluster_id`, `raw_source_id`, `duplicate_cluster_id`, `canonical_document_id`, `source_lineage_group_id`, `is_syndicated_copy`, `dedup_method`, `dedup_score`, `algorithm_version`) và consumer (`extract.py`, `adjudicate.py`, `snapshot_runner.py`, `gates.py`, `support_policy.py`, `acceptance_runner.py`, `scripts/v4_*.py`).
- Tuyệt đối không tự suy ra `source_lineage_group_id` hay `is_syndicated_copy`, không điền giá trị giả, và giữ nguyên `document_clusters` ở trạng thái `BLOCKED` cho tới khi có thiết kế + bằng chứng Stage 4.5 riêng.

## 4. Danh sách dữ liệu đủ điều kiện cho thiết kế đánh giá chất lượng extraction

Trích xuất chỉ đọc từ `outputs/m1_inventory_replay_02/workspace/runs/m1_inventory_replay_02/tables/`:

- **Tệp danh sách đủ điều kiện (`5.147` dòng):** [`eligible_extraction_inputs_replay02.jsonl`](eligible_extraction_inputs_replay02.jsonl) (`SHA-256: 3c40671fe1ed8ec758dc85a4bccb103e16802292a9ba43568fd385952bf3386f`)
  - Tổng `document_memberships` strict: **`5.147`** (`vnexpress_sohoa`: **`3.618`**, `tuoitre_congnghe`: **`1.529`**; trong đó **`58`** membership chứa `2` `retrieval_id` dùng chung blob -> phủ đủ **`5.205`** retrieval strict).
  - Tổng `body_variants` duy nhất: **`4.739`** (1-1 với `4.739` `exact_cluster_id`: `4.389` cụm 1 thành viên, `300` cụm 2, `42` cụm 3, `8` cụm 4; **`0` cụm chéo nguồn** giữa VnExpress và Tuổi Trẻ).
  - Lưu ý quan trọng: `eligible_extraction_inputs_replay02.jsonl` chỉ mang nghĩa **đạt điều kiện provenance đầu vào**, chưa đồng nghĩa đủ thân bài để trích xuất quan hệ. Trong `5.147` membership hiện có **`1.556`** dòng mang `text_char_count < 100` từ parser `html_body_extract_v1` (nhỏ nhất `8` ký tự), tập trung gần như toàn bộ ở Tuổi Trẻ (**`1.522 / 1.529 = 99,54%`**, so với VnExpress **`34 / 3.618 = 0,94%`**); chẩn đoán parser được tách riêng sang `M1-BODY-QUALITY-01` (không loại bài chỉ vì dưới 100 ký tự).
- **Tệp danh sách blob bị loại khỏi tập strict (`21` dòng):** [`excluded_non_strict_blobs_replay02.jsonl`](excluded_non_strict_blobs_replay02.jsonl) (`SHA-256: 10d1a6a7771f284469d1a68b41f67195d15fa2e059da2b0d7a1e7b8f2f7b0485`), gồm `20` blob failed/mismatch + `1` blob trang lỗi `vnexpress.net/404.html` (`bb508538…`, `62.301` byte).

## 5. Blocker còn mở

- `audit-schema`: còn **`11/20` bảng `BLOCKED`** (gồm `document_clusters` thiếu ngữ nghĩa Stage 4.5 duplicate/lineage).
- `CONFIG_BASELINE`: chưa đóng băng lại sau cập nhật `schema.yaml`.
- `Stage 4.3` thiếu trong workspace cô lập (`Gate A A-001=FAIL`); `21` blob bất lợi giữ trong `raw_inventory` (`A-005=BLOCKED`); `source_revision_edges=0` cần đánh giá nghiên cứu sau; sao lưu độc lập S410 (`DeviceId 0` SSD duy nhất).
