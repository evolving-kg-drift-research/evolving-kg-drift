# M1-S45-PREEXEC-01 — Kiến Trúc Run Con Bất Biến, Khóa Mã Đang Nạp và Chuẩn Bị Tiền Thực Thi Stage 4.5

> Ngày: 2026-12-03  
> Trạng thái (`AGENTS.md §5.1`): **`IMPLEMENTED / TESTED` + `PREFLIGHT_VERIFIED_AWAITING_EXECUTION_DECISION`** (`0` request mạng; **chưa cấp `approve_stage_execution` và chưa chạy Stage 4.5 production**; giữ nguyên tuyệt đối `m1_gate_a_run_01`, `docs/audit/M1-S45-ACTIVATION-01/`, `docs/audit/M1-S45-INPUTS-01/`, `Stage 4.6+`, `G1/G2` và `data/locked_test/`).  
> Commit mã & kiểm thử: `31cbe9f2bd88d69560efc041bb1bb270a4b68535`  
> Manifest đầu vào Stage 4.5 (`SHA-256: c74ad6b5f2b8492ccbf4d95731b15c5d81e257373e3c56cdbedc1fc0bbea33d4`): [stage_4_5_inputs_manifest.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-PREEXEC-01/stage_4_5_inputs_manifest.json)

---

## 1. Thiết Kế Run Cha–Con Bảo Toàn Bất Biến Lịch Sử

1. **Run cha `m1_gate_a_run_01` bất biến hoàn toàn (INV-03):**
   - Trong [`stage_4_5.py`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/stage_4_5.py), bỏ toàn bộ cơ chế ghi đè / `unlink()` / `superseded/`. `run_stage_4_5()` bắt buộc run mục tiêu phải là **run con** khai báo `parent_run_id` hợp lệ qua `verified_run_ancestry()` và `require_gate_a()`.
   - Run con đọc đầu vào Stage 4.4 (`body_variants`, `document_memberships`, `source_versions`, `retrievals` + `body_blobs/`) qua `resolve_run_table_path()` từ run cha, còn `document_clusters.parquet`, `near_duplicate_candidates.parquet`, `lineage_edges.parquet`, `stage_4_5_manifest.yaml` (`create_stage_manifest()`), `stage_4_5_execution.json` và `.ref.json` chỉ được ghi trong `runs/m1_s45_exec_01/`.
   - Trong [`acceptance_runner.py`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/acceptance_runner.py), `previous_stage_report_ref` được đối chiếu với `parent_run_id` thuộc cùng chuỗi `verified_run_ancestry()`.
   - Trong [`gates.py`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/gates.py), `_verify_stage_4_5_tables()` **không** fallback về bảng placeholder của run cha đối với 3 bảng đầu ra Stage 4.5 khi kiểm run con (`lineage_table_state="NOT_CREATED"` trước khi chạy).
2. **Đối chứng bất biến `m1_gate_a_run_01` trên đĩa:** Toàn bộ **`5.000` tệp** dưới `outputs/m1_a005_scope_01/workspace/runs/m1_gate_a_run_01/` giữ nguyên SHA-256 (`exact_match=True`, `manifest_sha256=45b9636e6d9b84108a71f4f7812a9d2a6dcab31a521e60cf99c1ef1bacc4e7ea`) trước và sau khởi tạo `m1_s45_exec_01` cùng kiểm thử preflight.

---

## 2. Khóa Đúng Phiên Bản Mã Đang Thực Thi (`loaded_package_fingerprint`)

- Trong [`run.py`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/run.py), bổ sung `package_fingerprint_for_src_root()` và `loaded_package_fingerprint()` để tính hash chính xác cây mã đang được Python import thực tế (khắc phục khoảng hở `--repo-root workspace` nhưng nạp `src` khác).
- `load_run_manifest(..., check_workspace=True)`, `create_stage_manifest()`, `verify_stage_manifest()` (ghi/kiểm `loaded_code_fingerprint_sha256`), `run_stage_4_5()`, `acceptance_runner.py` và `evaluate_stage_4_5_readiness()` đều đối chiếu `producer_code_fingerprint_sha256 == loaded_package_fingerprint()`.
- Workspace `outputs/m1_a005_scope_01/workspace/src/` đã đồng bộ sạch `68` tệp từ commit `31cbe9f2bd88d69560efc041bb1bb270a4b68535` (không chỉnh `m1_gate_a_run_01`); khi chạy với `PYTHONPATH=outputs/m1_a005_scope_01/workspace/src`, cả `package_fingerprint(ws)` và `loaded_package_fingerprint()` khớp tuyệt đối: `a3e2e56cb8d587cefb92b22114c86eab00191f1c04827a4e983c793f9efc3086`.
- Đã khởi tạo run con `m1_s45_exec_01` (`--mode inventory --parent-run m1_gate_a_run_01 --scientific-locked`): `run_manifest.yaml` `semantic_sha256 = e07130f70153e3b765c3c8a6674edcf90ea88940f38acfe3712b629800e53af6`, `config_approval.status = FROZEN` (`config_baseline_inventory_v2`).

---

## 3. Siết Quyền Sở Hữu Chứng Cứ, `is_syndicated_copy = null` và Làm Mềm Diễn Giải Near-Dup

1. **Ngữ nghĩa `is_syndicated_copy=null` ([`contracts.py`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/contracts.py), [`support_policy.py`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/support_policy.py), [`stage_4_5.py`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/stage_4_5.py)):**
   - `validate_lineage_edge_rows()` chặn mọi dòng `evidence_status in {"UNKNOWN", "UNRESOLVED"}` mang `is_syndicated_copy` khác `None`.
   - `stage_4_5.py` xuất `is_syndicated_copy=None` cho toàn bộ cạnh `PHOTO_OR_VISUAL_CREDIT`, `INLINE_FACT_OR_QUOTE_CITATION` (`UNKNOWN`) và `END_OF_ARTICLE_ATTRIBUTION` (`ATTESTED`, trừ khi có bằng chứng syndication riêng).
   - `evaluate_source_independence()` giữ `UNKNOWN` (`reason="SYNDICATION_STATUS_UNKNOWN"`) khi `is_syndicated_copy=None` và không có `upstream_origin_id` / `source_lineage_group_id` / `story_group_id` được duyệt.
2. **Kiểm chuỗi sở hữu đầy đủ `source_version -> retrieval -> raw_blob -> membership -> body_variant -> excerpt`:**
   - `_build_lineage_edges()` và `gates.py` kiểm khớp từng `sv_id` với đúng `raw_blob_sha256` có thật trong `hits`.
   - Trong gói mới `curated_html_wire_attribution_v3`, tách biến thể đa raw-blob `bodyvariant_095ba022d313bd2d53154b9c004cbf97` thành **2 mục bằng chứng riêng** cho `c0b8e3c7f431` (`membership_a2257bf46f516f6e3c2468f28cd62d23`) và `c43fedfceb8f` (`membership_a9d5d69c1fd853618c50b34a5a14e20e`), nâng tổng mục bằng chứng đã xác minh theo từng raw blob lên **`218`** mục trên `217` biến thể.
3. **Làm mềm diễn giải `near_dup_review.json`:** Toàn bộ `6/6` cặp chéo nguồn đổi wording thành *"Insufficient evidence to merge as copies across distinct publishers; keep NO_AUTO_MERGE."* (không khẳng định viết độc lập khi chỉ có Jaccard shingle).

---

## 4. Danh Mục Artifact Gói `M1-S45-PREEXEC-01`

| Tệp trong `docs/audit/M1-S45-PREEXEC-01/` | Vai trò & Ràng buộc | SHA-256 |
|---|---|---|
| [stage_4_5_inputs_manifest.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-PREEXEC-01/stage_4_5_inputs_manifest.json) | Manifest khóa đầu vào (`run_id=m1_s45_exec_01`, `parent_run_id=m1_gate_a_run_01`, `producer_code_fingerprint_sha256=a3e2e56c…`, `execution_decision_id=approve_stage_4_5_m1_s45_exec_01`, `previous_stage_report_ref` → `stage_4_4_acceptance.json` `e9da8de2…`) | `c74ad6b5f2b8492ccbf4d95731b15c5d81e257373e3c56cdbedc1fc0bbea33d4` |
| [dedup_policy.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-PREEXEC-01/dedup_policy.json) | `stage_4_5_dedup_policy_v3` gắn `m1_s45_exec_01` (`e07130f7…`), `auto_merge_allowed=false`, `NO_AUTO_MERGE`, trỏ `near_dup_review.json` mới | `d3ba49895703262fd4d565cc099cd498f50fa4b913d9886e8dea07317f90b377` |
| [copy_origin_evidence.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-PREEXEC-01/copy_origin_evidence.json) | `curated_html_wire_attribution_v3`: `218` mục xác minh theo từng raw blob (`multi_raw_blob_variants_split=1`), toàn bộ `is_syndicated_copy=null` | `2bce36a02d64a3db4617db3c7f8ae3a4651f93512303c01ec18924a94647af99` |
| [copy_origin_candidates.jsonl](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-PREEXEC-01/copy_origin_candidates.jsonl) | `4.957` biến thể gắn `m1_s45_exec_01`, `rule_version=curated_html_wire_attribution_v3`, `attests_syndicated_copy=null` | `e9eefb15e53d0eb319aea71060a302beb19b2ca6a8342b924789a0df63057e9d` |
| [near_dup_review.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-PREEXEC-01/near_dup_review.json) | Rà `6/6` cặp chéo nguồn (`0` auto-merge, wording thận trọng *"insufficient copy evidence; keep NO_AUTO_MERGE"*) | `7a31968873ced8f82c3c6ff02f30893c0c62070d0f51bcf7b805c104737eeeb1` |
| [document_scope_manifest.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-PREEXEC-01/document_scope_manifest.json) | Phạm vi `5.147` strict memberships / `4.957` body variants gắn `target_child_run_id=m1_s45_exec_01` | `8b93baa533f93319ffa8607b5869fa23170220d53c4dfc5dcebdb5e90c32de56` |
| [document_scope_memberships.jsonl](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-S45-PREEXEC-01/document_scope_memberships.jsonl) | Danh sách `5.147` strict memberships giữ nguyên từ `m1_gate_a_run_01` | `64fe679da8d13fa9caae11c5c8e459d25a0fcc4fa506c55f1f90980abbe8f5c9` |

---

## 5. Kết Quả Kiểm Chứng

- **Pytest WSL (`--basetemp=/tmp/pytest-kg`, `9` suite):** `test_stage45_activation.py`, `test_acceptance_runner.py`, `test_c6_support_policy.py`, `test_gate_a.py`, `test_gate_history.py`, `test_typed_contract_audit.py`, `test_input_contracts.py`, `test_run_fingerprints.py`, `test_locked_mode.py` đạt **`92 passed`** (`65.78s`).
- **Tĩnh & gate hợp đồng:** `ruff check --no-cache .`, `verify_w1.py --ci`, `verify_g1.py --ci --code-checks` (`4 passed`), `verify_w7.py --ci`, `git diff --check`: đều đạt.
- **Preflight `evaluate_stage_4_5_readiness(ws, "m1_s45_exec_01")`:** `schema_status="PASS"` (`4/4` bảng Stage 4.5), `gate_a_status="PASS"`, `failing_gate_a_checks=[]`, `lineage_table_state="NOT_CREATED"`, `zero_attested_edges_implies_independence=false`, `strict_membership_count=5147`, `evidence_blockers=["STAGE_4_5_APPROVAL_DECISION_INVALID"]`, `execution_blockers=["INPUT_READINESS_BLOCKED"]`.
- **Dry-run chỉ đọc `_build_lineage_edges` + `validate_lineage_edge_rows` trên toàn bộ `218` mục bằng chứng:** `218` cạnh (`4` `ATTESTED`, `214` `UNKNOWN`, `0` dòng mang `is_syndicated_copy != null`), `child_tables_exist=[]`.
- **Preflight CLI `run-stage --repo-root outputs/m1_a005_scope_01/workspace --run m1_s45_exec_01 --stage 4.5 --phase main --inputs docs/audit/M1-S45-PREEXEC-01/stage_4_5_inputs_manifest.json --inputs-sha256 c74ad6b5f2b8492ccbf4d95731b15c5d81e257373e3c56cdbedc1fc0bbea33d4`:** dừng an toàn ở đúng `"Exactly one referenced approval decision required"` (`status="BLOCKED"`, `scope="stage_preflight"`, `next_stage_executed=false`).
