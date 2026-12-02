# Báo cáo `M1-S45-CONTRACT-02`: Hoàn thiện hợp đồng Stage 4.5 (trùng văn bản, gần trùng, đại diện kỹ thuật & nguồn dẫn lại)

- **Ngày:** `2026-12-02`
- **Nhánh:** `codex/x1-data-pilot` (commit nền `82b0f86b2664d94c7e83763b755ee9927a0fb74d`)
- **Ngân sách mạng:** `0` request mạng (`network_requests: 0`)
- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (hợp đồng schema, validator, producer `inventory.py`, tách gate `gates.py`, guard C6 `support_policy.py` và 153 test across 9 suite) + **`VERIFIED` chỉ đọc** về tương thích ngược artifact lịch sử (`m1_body_parser_02`, `replay-02`, `v3.1`). **Chưa chạy Stage 4.5 production**; giữ nguyên đóng `Gate A` (`FAIL`), `G1/G2`, `Stage 4.9+`, `304/319` Dev, `v3.1`, `replay-01`, `replay-02`, `m1_body_parser_02` và `data/locked_test/`.
- **Đính chính thuật ngữ:** Đã sửa cách gọi nhầm `"Stage 4.5 extraction"` thành **`Stage 4.5` (clustering/source lineage)** và **`Stage 4.9` (trích xuất quan hệ)** tại [`M1-BODY-QUALITY-01/REPORT.md`](../M1-BODY-QUALITY-01/REPORT.md#L108) và [`M1-BODY-PARSER-02/REPORT.md`](../M1-BODY-PARSER-02/REPORT.md#L7).

---

## 1. Quyết định & thay đổi hợp đồng / mã nguồn

1. **Quyết định chính thức ([`decisions/decision_log.jsonl`](../../../decisions/decision_log.jsonl#L58)):**
   - Nối tiếp `m1_s45_contract_02_stage45_contracts_20261202` (dòng `58`, bảo toàn nguyên vẹn prefix `113.104` byte `SHA-256: 041df5e3...`; hash mới `86751033d6f8a73e928a48d8dd35ccd43fe79168c863db09379b94e0e6b4205a`, `117.326` byte).
   - Bảng đối chiếu chi tiết tại [`contract_mapping.md`](contract_mapping.md).
2. **Khai báo hợp đồng máy ([`config/schema.yaml`](../../../config/schema.yaml), [`src/kg_pipeline/contracts.py`](../../../src/kg_pipeline/contracts.py)):**
   - **`document_clusters`** (PK `[cluster_id]`, FK `body_variant_id -> body_variants.body_variant_id`, `canonical_document_id -> document_memberships.membership_id`): bổ sung `canonical_document_id`, `canonical_selection_rule`, `dedup_score` (`double`, nullable), `algorithm_version`; loại bỏ `raw_source_id`, `duplicate_cluster_id`, `source_lineage_group_id`, `is_syndicated_copy` khỏi bảng cụm exact kỹ thuật.
   - **`near_duplicate_candidates`** (PK `[candidate_id]`, FK `left_body_variant_id` & `right_body_variant_id -> body_variants.body_variant_id`): khai báo đầy đủ `similarity_method`, `similarity_score`, `algorithm_version`, `merge_decision`, `basis_ref`; chặn `merge_decision="MERGED"` nếu thiếu `policy_status="STAGE_4_5_LOCKED_POLICY"`, `algorithm_version` hoặc `basis_ref`.
   - **`lineage_edges`** (PK `[lineage_edge_id]`, FK `from_source_version_id` & `to_source_version_id -> source_versions.source_version_id`): bổ sung `source_lineage_group_id`, `upstream_origin_id`, `is_syndicated_copy`, `basis_ref`, `rule_version`; bắt buộc mọi cạnh `ATTESTED` hoặc mang nhóm lineage/syndication phải có `basis_ref` và `rule_version` không rỗng, cạnh `UNKNOWN`/`UNRESOLVED` phải giữ null các trường lineage, cấm self-loop.
   - **Tương thích lịch sử:** giữ toàn bộ cột dữ liệu của 4 bảng dùng `nullable: true` ở mức PyArrow vật lý và hỗ trợ `allow_historical=True` trong `validate_document_cluster_rows` / `validate_near_duplicate_candidate_rows` / `validate_lineage_edge_rows`.
3. **Producer & Consumer ([`inventory.py`](../../../src/kg_pipeline/inventory.py), [`gates.py`](../../../src/kg_pipeline/gates.py), [`support_policy.py`](../../../src/kg_pipeline/support_policy.py)):**
   - **`inventory.py`:** sinh đủ `canonical_document_id` (`min(member_ids)` theo `MIN_LEX_MEMBERSHIP_ID_V1`), `canonical_selection_rule`, `dedup_score=None`, `algorithm_version="exact_body_sha256_v1"` trên `document_clusters`, và `algorithm_version="EXACT_ONLY_STAGE_A_V1"`, `merge_decision="NOT_APPLICABLE"` trên `near_duplicate_candidates`; giữ nguyên mọi `retrieval_ids_json`, 4 biến thể `UNVERIFIED_ARTICLE_REGION_HOLD` và 4 biến thể `TITLE_SAPO_ONLY`.
   - **`gates.py`:** giữ nguyên 100% độ nghiêm ngặt của `evaluate_gate_a()` (`A-001`, `A-005`, `A-007`, `A-010`); bổ sung `evaluate_stage_4_5_readiness(repo_root, run_id)` tách riêng `schema_status` (kiểm hợp đồng 4 bảng) khỏi `evidence_status` (kiểm `GATE_A_NOT_PASS`, `COPY_ORIGIN_EVIDENCE_MISSING`, `NEAR_DUPLICATE_POLICY_NOT_LOCKED`) và trả hướng dẫn xử lý `A-001/A-005/A-007/A-010`.
   - **`support_policy.py` (C6):** `evaluate_source_independence()` chặn trùng `exact_cluster_id` / `body_variant_id` giữa nhiều publisher không có lineage thành nhiều nguồn độc lập (`UNKNOWN: SHARED_EXACT_BODY_MISSING_LINEAGE`), và chặn bản ghi mang `lineage_evidence_status="UNKNOWN"` / `"UNRESOLVED"` hoặc `"ATTESTED"` thiếu `basis_ref` (`UNKNOWN: UNVERIFIED_LINEAGE_EVIDENCE`).

---

## 2. Kết quả kiểm nghiệm sau lần sửa mã cuối cùng

- **Kiểm thử WSL (`tests/kg_pipeline/`, 9 suite):** **`153 passed`** (`1082.15s`, `0` failed, `0` skipped) trên `test_typed_contract_audit.py`, `test_inventory.py`, `test_gate_a.py`, `test_c6_support_policy.py`, `test_gate_history.py`, `test_retrieval_evidence_files.py`, `test_source_revision_edges.py`, `test_input_contracts.py`, `test_acceptance_contract.py`.
- **Phân tích tĩnh & CI gate:**
  - `.venv\Scripts\ruff.exe check --no-cache .`: **`All checks passed!`**.
  - `.venv\Scripts\python.exe scripts\verify_w1.py --ci`: **`Week-1 verification: PASS`**.
  - `.venv\Scripts\python.exe scripts\verify_g1.py --ci --code-checks`: **`4 passed` (`CODE_CONFORMANCE_PASS`)**.
  - `.venv\Scripts\python.exe scripts\verify_w7.py --ci`: **`exit 0` (`W7 freeze tag not present`)**.
- **`audit-schema` trên repo:** **`12 / 22 PASS`** (tổng thể `BLOCKED` do 10 bảng downstream từ `corpus_filtered` đến `snapshot_exclusions`), trong đó **4/4 bảng trọng tâm Stage 4.5** (`document_memberships`, `document_clusters`, `near_duplicate_candidates`, `lineage_edges`) đều đạt **`PASS`**.
- **Kiểm chứng chỉ đọc tương thích lịch sử (không ghi vào artifact cũ):**
  - `m1_body_parser_02`: `5.147` memberships, `4.957` clusters, `1` near-dup marker, `0` lineage edges, `historical_validate_ok=true`, `prov_errs=0`, persisted Gate A `FAIL` (`A-001, A-005, A-007, A-010`).
  - `m1_inventory_replay_02`: `5.147` memberships, `4.739` clusters, `1` near-dup marker, `0` lineage edges, `historical_validate_ok=true`, `prov_errs=0`, persisted Gate A `FAIL` (`A-001, A-005, A-007, A-010`).
  - `v3.1` (`data/evolving_kg_downstream_v3_1`): `5.168` memberships, `4.745` clusters, `1` near-dup marker, `0` lineage edges, `historical_validate_ok=true`, `prov_errs=0`.

---

## 3. Phân tách rõ phần đã xong và phần còn thiếu để chạy Stage 4.5

| Hạng mục | Trạng thái | Chi tiết & Điều kiện còn thiếu |
|---|---|---|
| **Hợp đồng bảng, validator, producer exact/canonical, guard C6, test 9 suite, tương thích lịch sử** | **`IMPLEMENTED / TESTED`** (compat **`VERIFIED`**) | Đạt 4/4 bảng Stage 4.5 trên `audit-schema`; giữ nguyên `HOLD` & `TITLE_SAPO_ONLY`; không suy diễn lineage khi thiếu `basis_ref`. |
| **Chính sách Stage 4.5 đã khóa (`near-dup` + `copy_origin_evidence`)** | **`BLOCKED`** | Chưa có chính sách `STAGE_4_5_LOCKED_POLICY` (ngưỡng/thuật toán near-dup) và bộ chứng cứ/rule sinh `lineage_edges` `ATTESTED` kèm `basis_ref` + `rule_version` (`COPY_ORIGIN_EVIDENCE_MISSING`, `NEAR_DUPLICATE_POLICY_NOT_LOCKED`). |
| **`Gate A` (`A-001`, `A-005`, `A-007`, `A-010`)** | **`FAIL` / `BLOCKED`** | Giữ nguyên nghiêm ngặt không nới cổng: **`A-001`** cần phê duyệt & khóa baseline `config/protocol.yaml` / `protocol_v1.yaml`; **`A-005`** cần tập đầu vào `raw_inventory` không còn ứng viên thiếu provenance `strict`; **`A-007`** cần neo run vào manifest Stage 4.3 / production thật; **`A-010`** cần khóa `data/manifests/sources.lock.json` (`W1`). |
| **10 bảng downstream (`corpus_filtered` → `snapshot_exclusions`)** | **`BLOCKED`** | Chưa hoàn thiện schema vật lý trên `config/schema.yaml` cho Stage 4.9+ trước khi chạy downstream hay Neo4j parity. |
