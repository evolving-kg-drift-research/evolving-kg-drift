# Báo cáo `M1-S43-RECOVERY-01`: Khôi phục và đối soát Stage 4.3 từ bản lưu cục bộ trong `evolving-kg-drift.zip`

- **Ngày:** `2026-12-02`
- **Nhánh:** `codex/x1-data-pilot` (commit nền `daa5575`)
- **Nguồn khóa:** `D:/Downloads/evolving-kg-drift.zip` (`1.435.032.759` byte, `SHA-256: 0daf5b1ffa85950af6c8b504265dc6dfd38aab2bd434bd1bfeeb6066b6af9622`) — [`scope_lock.json`](scope_lock.json)
- **Workspace cô lập mới:** `outputs/m1_s43_recovery_01/workspace/` (`network_requests: 0`; không ghi vào `replay-01`, `replay-02`, `m1_body_parser_02`, `304/319` Dev, `v3.1` hay `data/locked_test/`; không chạy lại `src/03b_run_tuoitre_historical_window.py`)
- **Trạng thái (`AGENTS.md §5.1`):** **`EXECUTED / VERIFIED`** trong phạm vi **khôi phục và đối soát Stage 4.3 (`reconcile_stage_4_3() = PASS`)** trên workspace cô lập mới. **Không đồng nghĩa Gate A toàn bộ đã đạt**: `Gate A` vẫn còn `A-005`, `A-007`, `A-010` và Stage 4.5 production tiếp tục đóng.

---

## 1. Khôi phục giữ nguyên byte (`9 / 9` tệp Stage 4.3)

Toàn bộ `9` tệp dưới `evolving-kg-drift/data/stage_4_3_runs/stage4_3_final_20260906T144016Z/` được giải nén chọn lọc vào `outputs/m1_s43_recovery_01/workspace/data/stage_4_3_runs/stage4_3_final_20260906T144016Z/` và kiểm tra lại SHA-256 + kích thước byte sau giải nén (`9/9` khớp `100%`, chi tiết trong [`artifact_catalog.json`](artifact_catalog.json)):

| Tệp | Kích thước (byte) | SHA-256 |
|---|---:|---|
| `STAGE_4_3_REPORT.md` | `2.538` | `a52a443e758d755779ab5abb2d777db479b36aaa339d9ed40a36bd62a14ee114` |
| `archive_candidates.parquet` | `26.877` | `de21244f3cfa9b7dbc952109e1a717f04894cd1e93923696cb8cbe68b414724b` |
| `archive_candidates_all.parquet` | `38.529` | `1471e5475159810e168d02ba30007b60a1b5276563ac5b488c340c56d1728743` |
| `consolidation_audit.json` | `1.778` | `58e276e70204673bdfaff17881ebe95cb98adf2d2af3f9375cccab24adcb5185` |
| `discovered_observations_all.parquet` | `12.697.749` | `be1eb231e14dfdd4c96d59406c23a39a6195b0627457af1bb665f6075ff60eed` |
| `discovered_urls.parquet` | `434.748` | `a16480447726045b530b46fe7129c667f99f8d9a1cde5bd94bbfef201ea06ae0` |
| `discovery_log.jsonl` | `148.906.989` | `b03bda6d84ceff511c7275c2e6de793233c17fbb7501ed2b9e8d69ec557c9897` |
| `run_manifest.json` | `1.385` | `26307c5d2bbdb81c7610d2ef5fff9523f64fe7515c4fc08bc4f22fb4d7909e7b` |
| `stage_4_3_validation_report.json` | `15.649` | `55a1c78129573e818b534d4519852a9d964131aa6944a501a7143f8a3b5574ae` |

---

## 2. Kết quả chạy `reconcile_stage_4_3()` trên workspace mới

Hàm [`reconcile_stage_4_3()`](../../../src/kg_pipeline/reconcile.py#L22) ghi báo cáo bất biến tại `outputs/m1_s43_recovery_01/workspace/runs/m1_s43_recovery_01/reports/stage_4_3_reconciliation.json` (`SHA-256: 2aee6774ae926f8a391e0e4fb3b85f775bece5842bd033aa833dbc8a02fb70c9`, `semantic_sha256: 580630784b045356d21ce79d70e23b95f5ac55c490f7621e74862b92aa0f2b67`):

- **`status = PASS`** (`source_run_id = stage4_3_final_20260906T144016Z`; **`5/5` checks PASS**):
  - `A-4.3-001` (`PASS`): `manifest=PASS; validation=PASS/PASS`
  - `A-4.3-002` (`PASS`): `all manifest output hashes match` (`8/8` tệp trong `outputs_sha256`)
  - `A-4.3-003` (`PASS`): `discovered_rows=4692; unique_urls=3344; archive_rows=72`
  - `A-4.3-004` (`PASS`): `valid_jsonl_lines=245928; invalid_jsonl_lines=0`
  - `A-4.3-005` (`PASS`): `Tuoi Tre historical block_count=108`

---

## 3. Phân tách trạng thái Gate A & bước kế tiếp

| Hạng mục | Trạng thái sau `M1-S43-RECOVERY-01` | Ghi chú |
|---|---|---|
| **Stage 4.3 reconciliation (`A-001` evidence path)** | **`PASS`** (trên `outputs/m1_s43_recovery_01/workspace`) | Chứng minh bản lưu Stage 4.3 gốc trong ZIP nguyên vẹn và vượt qua `5/5` kiểm tra của `reconcile_stage_4_3()` mà không cần chạy lại thu thập lịch sử. |
| **`Gate A` tổng thể & `Stage 4.5` production** | **Vẫn `BLOCKED` / Đóng** | Không chạy inventory hoặc Gate A lại trên các workspace cũ. Còn lại theo đúng thứ tự: **(1)** chốt phạm vi xử lý `21` blob bất lợi cho **`A-005`** (không biến blob lỗi đã biết thành `strict`), **(2)** rà và phê duyệt baseline cấu hình cho **`A-007`**, **(3)** khởi tạo run mới để xác minh **`A-010`** (`input_lock.json = READY`) và toàn bộ Gate A, rồi mới xem xét gói đầu vào Stage 4.5 (`M1-S45-INPUTS-01`). |
