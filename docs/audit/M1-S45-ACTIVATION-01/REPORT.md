# M1-S45-ACTIVATION-01 — Chuyển Gói Đầu Vào Sang `m1_gate_a_run_01`, Chốt Chính Sách và Kích Hoạt Producer Stage 4.5

> Ngày: 2026-12-03  
> Trạng thái (`AGENTS.md §5.1`): **`IMPLEMENTED / TESTED` (chờ phê duyệt quyết định `approve_stage_execution`)** — đã hoàn tất gói đầu vào ánh xạ sang `m1_gate_a_run_01`, báo cáo bàn giao Stage 4.4 từ artifact thật, producer Stage 4.5, test TDD và chạy thử tiền điều kiện CLI; **`0` request mạng**; **chưa ghi `approve_stage_execution` và chưa chạy Stage 4.5 production trên `m1_gate_a_run_01`**, không đụng `M1-S45-INPUTS-01`, `Stage 4.6+`, `G1/G2` hay `data/locked_test/`.  
> Manifest đầu vào Stage 4.5 (`SHA-256: 469e346fa556bf4bb63d7da610c76832c7c06465e8cbb20001715e1767b3cc7a`): [stage_4_5_inputs_manifest.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/stage_4_5_inputs_manifest.json)

---

## 1. Chuyển Gói Đầu Vào Sang `m1_gate_a_run_01`

| Tệp trong `docs/audit/M1-S45-ACTIVATION-01/` | Vai trò & Đối soát | SHA-256 |
|---|---|---|
| [stage_4_5_inputs_manifest.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/stage_4_5_inputs_manifest.json) | Manifest hợp đồng Stage 4.5 (`run_id=m1_gate_a_run_01`, `phase=main`, `run_manifest_sha256=bb5b4b1db3b2462ed6cec63c82cbdec3c9e8cf72171805f590cbf65d05557f9d`, đúng `2` khóa `references`: `dedup_policy` & `copy_origin_evidence`) | `469e346fa556bf4bb63d7da610c76832c7c06465e8cbb20001715e1767b3cc7a` |
| [stage_4_4_acceptance.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/stage_4_4_acceptance.json) | Bản lưu báo cáo bàn giao Stage 4.4 từ `runs/m1_gate_a_run_01/reports/stage_4_4_acceptance.json` (`scope=artifact_backed_stage`, `status=PASS`, `7` `output_refs` xác minh Parquet) | `e9da8de275b695fe6deb20abed4bade8c97eac891e0991dffa079fafbe392fa0` |
| [dedup_policy.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/dedup_policy.json) | Chính sách Stage 4.5 (`STAGE_4_5_LOCKED_POLICY`, `shingle_5_jaccard_candidate_v1`, `auto_merge_allowed=false`, `NO_AUTO_MERGE`, giữ `4` HOLD + `4` `TITLE_SAPO_ONLY`) | `5cdb25922c9aea3354d4f0a3c0cdcd00949a52f17b4fb5777ff5b7152c6d6a8c` |
| [near_dup_review.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/near_dup_review.json) | Kiểm trực tiếp `6/6` cặp chéo nguồn (`SHINGLE_5_JACCARD_V1` / `NFC_LOWER_ALNUM_TOKENS_V1`): đều là viết độc lập về cùng sự kiện/sản phẩm → `NO_AUTO_MERGE` | `fbdfc2591d91795b3402974c955274e8374c9e3b5070c4925919473795980967` |
| [copy_origin_evidence.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/copy_origin_evidence.json) | `curated_html_wire_attribution_v2`: `217` biến thể có attribution (`9` ảnh + `204` trích dẫn đơn lẻ + `4` dẫn cuối bài `(theo CNBC/Tom's Hardware)`), `244/244` span HTML & body khớp 100% | `3e37c839288ffe01e12811589c1b8426b19ecd8acba4282da5130c4bad11a33c` |
| [copy_origin_candidates.jsonl](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/copy_origin_candidates.jsonl) | Hồ sơ `4.957` biến thể ánh xạ đủ sang `m1_gate_a_run_01` (`4.740` giữ `UNKNOWN`) | `ae06fa211618d2abd4d8d3d2ef28d280fdbcdf0d8f5c01851ed99c5616b1ea22` |
| [document_scope_manifest.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/document_scope_manifest.json) | Phạm vi `5.147` strict memberships (`1.529` Tuổi Trẻ + `3.618` VnExpress), `4.957` body variants / exact clusters | `2b9a7164862936d50d446fc9260231bf0404fd092827cc510ac042e0c7fcdc9c` |
| [document_scope_memberships.jsonl](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-ACTIVATION-01/document_scope_memberships.jsonl) | Danh sách `5.147` membership ID mới, `raw_blob_sha256`, `body_variant_id`, `body_text_sha256`, `source_version_ids`, `quality_flags` | `64fe679da8d13fa9caae11c5c8e459d25a0fcc4fa506c55f1f90980abbe8f5c9` |

*(Ghi chú HTML span: khi đối chiếu 244 `raw_html_char_span` với tệp `.bin` trên đĩa phải dùng `read_bytes().decode("utf-8", errors="ignore")` thay vì `read_text()` để không làm mất ký tự `\r` và lệch offset; `244/244` span HTML & body khớp tuyệt đối sau ánh xạ. Bộ `M1-S45-INPUTS-01` gốc giữ nguyên không sửa đổi.)*

---

## 2. Chốt Chính Sách Stage 4.5

1. **Exact duplicate (`exact_body_sha256_v1`):** Gom theo `body_variant_id` (văn bản chuẩn hóa `NFC` + SHA-256), `canonical_selection_rule="MIN_LEX_MEMBERSHIP_ID_V1"`, `dedup_score=null`, bảo toàn đủ `5.147` membership và mọi retrieval (`0` bỏ sót).
2. **Near-duplicate (`shingle_5_jaccard_candidate_v1`, `NFC_LOWER_ALNUM_TOKENS_V1` / `k=5`):** Ngưỡng ứng viên `0.25` (chéo nguồn) và `0.80` (cùng nguồn); bắt buộc `auto_merge_allowed=false`, `default_merge_decision="NO_AUTO_MERGE"`. Kiểm trực tiếp cho thấy trên tập thật tạo đúng `1.602` cặp cùng nguồn (`>=0.80`) + `6` cặp chéo nguồn (`>=0.25`: *Âu Lạc Grand Prize*, *Laptop AI AMD Ryzen AI 400 Series*, *Nền tảng NDAChain* — `0/6` là sao chép).
3. **Phân loại phạm vi `217` attribution (`curated_html_wire_attribution_v2`):**
   - `PHOTO_OR_VISUAL_CREDIT` (`9` biến thể, e.g. `Ảnh: .../TTXVN`, `Ảnh: The Verge`) và `INLINE_FACT_OR_QUOTE_CITATION` (`204` biến thể, `231` hit e.g. `theo Reuters`, `Theo CNN`): giữ `evidence_status="UNKNOWN"`, `relation_type="UNRESOLVED_UNKNOWN"`, `is_syndicated_copy=false`, `upstream_origin_id=null`, `source_lineage_group_id=null` — tuyệt đối không quy đồng tất cả bài có chữ `Reuters` thành một lineage hay `SYNDICATED_COPY`.
   - `END_OF_ARTICLE_ATTRIBUTION` (`4` biến thể: `Huy Đức (theo CNBC)` và `Huy Đức (theo Tom's Hardware)`): ghi `evidence_status="ATTESTED"`, `relation_type="WHOLE_ARTICLE_EXTERNAL_ATTRIBUTION"`, `is_syndicated_copy=false`, `source_lineage_group_id=null`, chỉ gắn riêng trên từng `source_version` với `basis_ref` xác minh về `.bin`.

---

## 3. Kích Hoạt Mã, Đường Bàn Giao và Kiểm Thử

- **`src/kg_pipeline/stage_4_5.py`:**
  - `build_stage_4_4_acceptance_report()`: chỉ tạo `stage_4_4_acceptance.json` (`status=PASS`, `scope="artifact_backed_stage"`) khi xác minh đồng thời run khóa, `FROZEN inventory` baseline, `source_lock=PASS`, schema `STAGE_4_4_CONTRACT_TABLES` (`PASS`), `stage_4_3_reconciliation=PASS`, `input_lock=READY`, `evaluate_gate_a=PASS (12/12)`, và đủ `7` bảng Parquet Stage 4.4 qua `verify_parquet_artifact()`.
  - `run_stage_4_5()`: xác minh `body_blobs` từng byte, tạo `document_clusters.parquet`, `near_duplicate_candidates.parquet`, `lineage_edges.parquet` có kiểm hợp đồng và bảo tồn bảng placeholder tiền Stage 4.5 vào `superseded/stage_4_4_pre_4_5/` + ledger `stage_4_5_supersession.json`, ghi `stage_4_5_execution.json`/`.ref.json`, tự chạy `evaluate_stage_4_5_readiness()`, trả `next_stage_executed=False`.
- **`src/kg_pipeline/acceptance_runner.py` & `src/kg_pipeline/gates.py`:**
  - `_stage_inputs()` dùng `audit_machine_contract(root, list(STAGE_4_5_REQUIRED_SCHEMA_TABLES))` riêng cho `stage="4.5"` (10 bảng Stage 4.4–4.5), giữ nguyên chặn toàn phần cho stage khác và chặn `run_id`/`run_manifest_sha256` lệch ở `previous_stage_report_ref`; `run_one_stage()` nối `stage="4.5"` và giữ `Stage 4.6+` `BLOCKED`.
  - `_verify_stage_4_5_tables()` bổ sung kiểm đủ tập `strict_membership_ids` trong `document_clusters`, FK `body_variants` cho `document_clusters`/`near_duplicate_candidates`, FK `source_versions` cho `lineage_edges`, và đối chiếu `source_version_ids`/`upstream_origins` của `basis_ref`.
- **Lưu ý thực thi trên `m1_gate_a_run_01`:** `outputs/m1_a005_scope_01/workspace/src/` hiện vẫn giữ nguyên commit `bc2969a` (`code_fingerprint_sha256=f571cc53…`) để khớp `m1_gate_a_run_01/run_manifest.yaml`; khi chạy `run-stage` bằng `PYTHONPATH=src` với `--repo-root outputs/m1_a005_scope_01/workspace`, mọi kiểm chứng `load_run_manifest` và tiền điều kiện đều chạy trơn tru (hoặc nếu đồng bộ `workspace/src/`, cần `init-run` mới gắn hash mới).

---

## 4. Kết Quả Kiểm Chứng Sau Bản Sửa Cuối

| Kiểm tra | Kết quả | Chi tiết |
|---|---|---|
| Pytest WSL (`test_acceptance_runner.py`, `test_stage45_activation.py`, `test_gate_a.py`, `test_gate_history.py`, `test_typed_contract_audit.py`, `test_input_contracts.py`) | **52 passed** (`173,70s`) | TDD RED (`4 failed, 4 passed`) → `52 passed`; phủ bàn giao giả mạo, thiếu dữ liệu, sai span/hash, cấm `auto_merge`, mất membership, tính tất định, phân loại attribution và không tự chạy Stage 4.6 |
| `evaluate_stage_4_5_readiness` trên `m1_gate_a_run_01` | **Tiền điều kiện đầu vào sạch, chỉ chờ decision** | `schema_status=PASS`, `gate_a_status=PASS`, `evidence_blockers=['STAGE_4_5_APPROVAL_DECISION_INVALID']` |
| CLI preflight `run-stage --stage 4.5 --phase main` trên `m1_gate_a_run_01` | **Dừng đúng cổng decision** | `{"stage": "4.5", "phase": "main", "status": "BLOCKED", "scope": "stage_preflight", "reason": "Exactly one referenced approval decision required", "next_stage_executed": false}` |
| `ruff check --no-cache .`, `verify_w1.py --ci`, `verify_g1.py --ci --code-checks`, `verify_w7.py --ci` | **PASS** | `All checks passed!`, `Week-1 verification: PASS`, `4 passed` (`[CODE_CONFORMANCE_PASS]`) |

**Điểm dừng:** Gói đầu vào `M1-S45-ACTIVATION-01` (`469e346fa556bf4bb63d7da610c76832c7c06465e8cbb20001715e1767b3cc7a`), đường bàn giao `stage_4_4_acceptance.json`, producer `stage_4_5.py` và preflight CLI đã sẵn sàng để người dùng xét cấp quyết định `approve_stage_execution` gắn `run_id=m1_gate_a_run_01` (`bb5b4b1db3b2462ed6cec63c82cbdec3c9e8cf72171805f590cbf65d05557f9d`) và chạy Stage 4.5 ở đợt tiếp theo.
