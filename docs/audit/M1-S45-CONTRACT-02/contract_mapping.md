# M1-S45-CONTRACT-02 — Đối chiếu hợp đồng Stage 4.5: Trùng văn bản, Cùng tài liệu & Nguồn dẫn lại

> Kế thừa [`M1-DOCUMENT-CONTRACT-01/contract_mapping.md`](../M1-DOCUMENT-CONTRACT-01/contract_mapping.md). Chốt rõ đơn vị của từng bảng (`1 dòng = gì`), khóa chính/khóa ngoại, cách nối thành viên, tách biệt hoàn toàn **cụm `EXACT_BODY` kỹ thuật** khỏi **hợp đồng source lineage / syndication**, và tách biệt **khớp schema (`audit-schema`)** khỏi **đủ bằng chứng thực thi Stage 4.5**. Không tự suy diễn, không điền giả các trường còn thiếu.

---

## 1. Phân biệt ba khái niệm cốt lõi

| Khái niệm | Bản chất & Bằng chứng bắt buộc | Đại diện trong hợp đồng | Suy luận bị CẤM |
|---|---|---|---|
| **Trùng văn bản (`EXACT_BODY`)** | Hai bản ghi thu nhận có cùng chuỗi văn bản chuẩn hóa (`body_text_sha256` giống nhau sau `parser_version` + `normalization_version` xác định) | `body_variants` (`body_variant_id`), `document_memberships.exact_cluster_id -> document_clusters.cluster_id` | Không suy ra độc lập nguồn khi khác URL hay cùng/khác publisher; không thay đổi chỉ vì sửa parser rồi coi là drift theo thời gian |
| **Cùng tài liệu / Gần trùng (`NEAR_DUPLICATE`)** | Cặp `body_variant_id` có điểm tương đồng `similarity_score` theo `similarity_method` | `near_duplicate_candidates` (`merge_decision="NO_AUTO_MERGE"` hoặc `"NOT_APPLICABLE"` khi chưa khóa quy tắc) | Điểm tương đồng **chỉ là bằng chứng ứng viên**; tuyệt đối không tự gộp cụm khi chưa có `algorithm_version` và `basis_ref` của chính sách đã khóa |
| **Cùng nguồn dẫn lại / Sao chép (`SOURCE_LINEAGE` / `SYNDICATION`)** | Hai `source_versions` (hoặc `source_version` tới `upstream_origin_id`) có bằng chứng dẫn nguồn / đăng lại có truy vết (`basis_ref` + `rule_version`) | `lineage_edges` (`evidence_status="ATTESTED"` khi đủ `basis_ref`; `"UNKNOWN"` khi thiếu), kết hợp `support_policy.py` ở lớp C6 | Không suy `source_lineage_group_id` / `is_syndicated_copy` từ `exact_cluster_id`, từ cùng chủ đề/story hay từ khác văn bản; thiếu `basis_ref` bắt buộc giữ `UNKNOWN` |

---

## 2. Đơn vị dòng, Khóa chính / Khóa ngoại & Quy tắc từng bảng

### 2.1. Bảng tổng hợp 4 bảng trọng tâm

| Bảng | 1 dòng đại diện cho | Khóa chính (PK) | Khóa ngoại (FK) | Cách nối thành viên / provenance |
|---|---|---|---|---|
| `document_memberships` | **1 ứng viên tệp thô (`raw_candidate_id`)** trong `raw_inventory` cùng liên kết tới biến thể văn bản (`body_variant_id`), cụm exact kỹ thuật (`exact_cluster_id`) và toàn bộ danh sách `retrieval_id` của blob đó | `[membership_id]` | `raw_blob_sha256 -> raw_inventory.raw_blob_sha256`<br>`raw_candidate_id -> raw_inventory.raw_candidate_id`<br>`body_variant_id -> body_variants.body_variant_id`<br>`exact_cluster_id -> document_clusters.cluster_id`<br>`retrieval_ids_json[*] -> retrievals.retrieval_id` | Nối **N-1** vào `document_clusters` qua `exact_cluster_id`; nối **1-N** vào `retrievals` & `source_versions` qua `retrieval_ids_json` (không bao giờ đánh mất retrieval) |
| `document_clusters` | **1 cụm trùng văn bản kỹ thuật (`EXACT_BODY`)** (hoặc cụm Stage 4.5 khi có chính sách đã khóa) | `[cluster_id]` | `body_variant_id -> body_variants.body_variant_id`<br>`canonical_document_id -> document_memberships.membership_id` | Không chứa `raw_source_id` scalar (tránh sai lực lượng 1-N). Nối tới tất cả thành viên thông qua `document_memberships.exact_cluster_id == document_clusters.cluster_id` và kiểm chéo `member_ids_json` |
| `near_duplicate_candidates` | **1 cặp ứng viên `(left_body_variant_id, right_body_variant_id)`** kèm phương pháp/điểm tương đồng (hoặc 1 dòng đánh dấu trạng thái `NOT_RUN_BY_FROZEN_STAGE_A_POLICY`) | `[candidate_id]` | `left_body_variant_id -> body_variants.body_variant_id`<br>`right_body_variant_id -> body_variants.body_variant_id` | Nối tới `document_memberships` qua `body_variant_id`. Điểm `similarity_score` không tự hợp nhất cluster (`merge_decision="NO_AUTO_MERGE"` khi chưa có chính sách Stage 4.5 đã khóa) |
| `lineage_edges` | **1 cạnh quan hệ dẫn nguồn / sao chép / wire-origin** xuất phát từ `from_source_version_id` tới `to_source_version_id` (nếu nằm trong `source_versions`) hoặc tới `upstream_origin_id` | `[lineage_edge_id]` | `from_source_version_id -> source_versions.source_version_id`<br>`to_source_version_id -> source_versions.source_version_id` (nullable khi nối wire/ngoài corpus) | Nối với thành viên qua `source_versions.retrieval_id -> retrievals.retrieval_id` và `document_memberships.retrieval_ids_json`. Mọi cạnh `ATTESTED` bắt buộc có `basis_ref` và `rule_version` |

### 2.2. Hợp đồng chi tiết từng bảng & thay đổi từ `M1-DOCUMENT-CONTRACT-01`

1. **`document_clusters` (Tách cụm kỹ thuật khỏi lineage):**
   - **Bổ sung chuẩn hóa trên schema (`config/schema.yaml` + `contracts.py` + `inventory.py`):**
     - Giữ PK `[cluster_id]` và `cluster_type`, `body_variant_id`, `member_count`, `member_ids_json`, `dedup_method`, `policy_status` (tránh phá vỡ FK `document_memberships.exact_cluster_id -> document_clusters.cluster_id` và artifact lịch sử).
     - Bổ sung tường minh:
       - `canonical_document_id` (`string`, FK -> `document_memberships.membership_id`): đại diện kỹ thuật tất định (`min` theo thứ tự từ điển trong `member_ids_json` khi dùng `MIN_LEX_MEMBERSHIP_ID_V1`). **Bất biến:** chỉ dùng để định danh/chọn đại diện kỹ thuật; **không** thay `retrieved_at_real`, `archive_datetime`, `evidence_path`, hay tập `retrieval_id` của từng thành viên.
       - `canonical_selection_rule` (`string`): `"MIN_LEX_MEMBERSHIP_ID_V1"`.
       - `dedup_score` (`double`, nullable): `null` đối với `EXACT_BODY_SHA256_V1` (vì băm nhị phân SHA-256 không phải điểm tương đồng liên tục); `[0.0, 1.0]` khi có bộ tính điểm tương đồng.
       - `algorithm_version` (`string`): `"exact_body_sha256_v1"` (đáp ứng yêu cầu Stage 4.5 §9: *"Mỗi cluster decision có algorithm_version"*).
     - **Loại bỏ khỏi `document_clusters` trong `config/schema.yaml`:** `raw_source_id` (lỗi lực lượng `1-N` khi cụm có nhiều thành viên), `duplicate_cluster_id` (trùng lặp với `cluster_id`/`near_duplicate_candidates`), `source_lineage_group_id` và `is_syndicated_copy` (thuộc lớp lineage `lineage_edges` & C6, không đặt trên bảng cụm exact để tránh điền giả khi chưa có bằng chứng).
2. **`near_duplicate_candidates` (Bằng chứng ứng viên có kiểm soát):**
   - Khai báo đầy đủ trong `config/schema.yaml` + `contracts.py`: `candidate_id`, `left_body_variant_id`, `right_body_variant_id`, `similarity_method`, `similarity_score`, `algorithm_version`, `candidate_generation_status`, `merge_decision`, `basis_ref`, `reason`, `policy_status`.
   - Ràng buộc cứng trong validator:
     - `left_body_variant_id != right_body_variant_id` khi cả hai khác `null`.
     - `similarity_score` nằm trong `[0.0, 1.0]` khi có giá trị.
     - `merge_decision == "MERGED"` bị **chặn** (`ContractError`) nếu thiếu `policy_status == "STAGE_4_5_LOCKED_POLICY"`, thiếu `algorithm_version`, hoặc thiếu `basis_ref` không rỗng.
3. **`lineage_edges` (Bằng chứng dẫn nguồn / sao chép phải truy về `basis_ref`):**
   - Khai báo đầy đủ trong `config/schema.yaml` + `contracts.py`: `lineage_edge_id`, `from_source_version_id`, `to_source_version_id`, `source_lineage_group_id`, `upstream_origin_id`, `relation_type`, `is_syndicated_copy`, `evidence_status`, `basis_ref`, `rule_version`, `reason`, `evidence_path`.
   - Ràng buộc cứng trong validator:
     - Mọi cạnh khẳng định nguồn dẫn (`evidence_status == "ATTESTED"`, hoặc có `source_lineage_group_id`, hoặc có `upstream_origin_id`, hoặc `is_syndicated_copy is True`, hoặc `relation_type != "UNRESOLVED_UNKNOWN"`) **bắt buộc** có `basis_ref` và `rule_version` không rỗng; thiếu sẽ raise `ContractError`.
     - Cạnh chưa đủ căn cứ (`evidence_status in {"UNKNOWN", "UNRESOLVED"}`) bắt buộc giữ `source_lineage_group_id = null`, `upstream_origin_id = null`, `is_syndicated_copy = null`.
     - Cấm self-loop (`from_source_version_id == to_source_version_id`).
4. **Hành vi bảo toàn cho 4 bài HOLD & bài `title+sapo` ngắn (`M1-BODY-PARSER-02`):**
   - `4` bài thiếu `h1.detail-title`/sapo (`MISSING_TITLE`, `MISSING_SAPO`, `UNVERIFIED_ARTICLE_REGION_HOLD`) tiếp tục nằm trong `body_variants` + `document_memberships` (`exact_cluster_id` hợp lệ) và `missing_coverage_ledger` (`BODY_COMPONENT_MISSING`), và bị `extract.py` chuyển sang DLQ (`HELD_PENDING_REGION_VERIFICATION`) khi trích xuất quan hệ Stage 4.9.
   - `4` bài `title+sapo` thân rỗng tiếp tục giữ văn bản thực có kèm cờ `MISSING_BODY_CONTENT`, `TITLE_SAPO_ONLY`, không suy đoán nội dung video/đồ họa.

---

## 3. Tương thích đọc lịch sử & Tách biệt "Khớp Schema" vs "Đủ Bằng chứng Stage 4.5"

1. **Tương thích đọc artifact lịch sử (`v3.1`, `replay-01`, `replay-02`, `m1_body_parser_02`):**
   - Toàn bộ cột trên `config/schema.yaml` và `contracts.py` cho `document_memberships`, `document_clusters`, `near_duplicate_candidates`, `lineage_edges` dùng `nullable: true` ở mức PyArrow physical contract (`_schema(...)`), giúp `pq.read_table()` đọc nguyên vẹn file Parquet cũ; đồng thời `validate_document_cluster_rows(..., allow_historical=True)` và `validate_near_duplicate_candidate_rows(..., allow_historical=True)` cho phép đọc bảng lịch sử thiếu cột mới, còn mọi run mới (`validate_rows()`) bắt buộc tuân thủ đầy đủ hợp đồng mới.
2. **Tách trạng thái Schema Match khỏi Stage 4.5 Evidence Readiness:**
   - **`audit_machine_contract` (`audit-schema`):** chỉ trả lời **"schema có khớp `config/schema.yaml` không?"** (`schema_status = "PASS"` cho 4 bảng `document_memberships`, `document_clusters`, `near_duplicate_candidates`, `lineage_edges`).
   - **`evaluate_stage_4_5_readiness(repo_root, run_id, *, stage_inputs_ref=None, stage_execution_ref=None)` trong `gates.py`:** tách rành mạch `input_readiness_status` (sẵn sàng chạy: `Gate A == PASS`, `schema_status == PASS`, xác minh `stage_4_5_inputs` + quyết định `approve_stage_execution` + `dedup_policy` đã khóa + `copy_origin_evidence` có `run_id`/`run_manifest_sha256` & hash SHA-256 từng bằng chứng qua `verified_path`, và không có nhãn/dòng vi phạm) khỏi `execution_verification_status` (chỉ `PASS` từ hồ sơ thực thi riêng `stage_4_5_execution` gắn `run_id`, `run_manifest_sha256`, `input_manifest_sha256`, xác minh SHA-256 toàn bộ bảng đầu ra `document_clusters`/`near_duplicate_candidates`/`lineage_edges`, và đối chiếu đủ tập `evaluated_membership_ids == strict_membership_ids` — không bao giờ đọc trạng thái hoàn thành từ gói đầu vào). Phân biệt rõ `lineage_table_state` (`NOT_CREATED` khi chưa tạo bảng vs `EXISTS_EMPTY` khi bảng tồn tại rỗng hợp lệ), không coi chuỗi `basis_ref` hay nhãn `STAGE_4_5_LOCKED_POLICY` tự đứng là chứng nhận, không bắt buộc đầu ra `lineage_edges` phải có sẵn trước khi chạy, và **0 cạnh `ATTESTED` không bao giờ đồng nghĩa các nguồn độc lập** (`zero_attested_edges_implies_independence = False`).

---

## 4. Consumer thực sự bị ảnh hưởng

| Consumer | Trường / hàm liên quan | Cập nhật trong `M1-S45-CONTRACT-02` |
|---|---|---|
| `src/kg_pipeline/inventory.py` | `document_clusters`, `near_duplicate_candidates` | Phát sinh đầy đủ `canonical_document_id`, `canonical_selection_rule`, `dedup_score=None`, `algorithm_version`, `similarity_method=None`, `similarity_score=None`, `merge_decision="NOT_APPLICABLE"`, `basis_ref=None`; bảo toàn mọi retrieval & HOLD/`title+sapo` |
| `src/kg_pipeline/contracts.py` | `TABLE_SCHEMAS`, `FOREIGN_KEYS`, `validate_rows`, `validate_document_membership_provenance` | Thêm `validate_document_cluster_rows`, `validate_near_duplicate_candidate_rows`, `validate_lineage_edge_rows`, kiểm FK `canonical_document_id -> document_memberships.membership_id`, kiểm nhất quán thành viên-cụm-canonical |
| `src/kg_pipeline/gates.py` | `evaluate_gate_a`, `evaluate_stage_4_5_readiness` | Giữ nguyên toàn bộ kiểm tra `A-001/A-005/A-006/A-007/A-010`; đính chính hướng dẫn blocker theo đúng mã kiểm thực tế; xác minh manifest khóa, hash SHA-256, `run_id` và toàn bộ dòng bảng; tách `input_readiness_status` khỏi `execution_verification_status` |
| `src/kg_pipeline/support_policy.py` | `evaluate_source_independence` (C6) | Chặn trùng `exact_cluster_id` / `body_variant_id` giữa nhiều publisher không có lineage thành nhiều nguồn độc lập (`UNKNOWN: SHARED_EXACT_BODY_MISSING_LINEAGE`); chặn `lineage_evidence_status="UNKNOWN"` hoặc `"ATTESTED"` thiếu `basis_ref` |
| `src/kg_pipeline/extract.py`, `adjudicate.py`, `snapshot_runner.py` | Đọc `document_memberships` / `body_variants` | Không phụ thuộc trực tiếp vào cột cũ bị bỏ trên `document_clusters`; giữ nguyên nhánh HOLD trong `extract.py` |
