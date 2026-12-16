# Stage 4.11 Production · VERIFIED · 14/12/2026

> **Phê duyệt:** `s411_production_execution_approval_20261214` ([decision_log.jsonl](../../../decisions/decision_log.jsonl#L99), bảo toàn `prior_log_sha256 = f7540d9feca051939c33ca141a33ecdccd8587e81f07782ec4891363d4697d71`).
> **Thư mục Production:** `outputs/m1_s411_production_20261214/` · [manifest.json](../../../outputs/m1_s411_production_20261214/manifest.json) · [summary.json](../../../outputs/m1_s411_production_20261214/summary.json) · [replay_receipt.json](replay_receipt.json) · [verify.py](verify.py).
> **Trạng thái:** **`VERIFIED`** (dừng nghiêm ngặt trước Stage 4.12 — `0` `fact_versions.parquet`, `0` `kg_events.parquet`, `0` ghi Neo4j).

---

## 1. Kết quả phân xử trên toàn bộ `3.126` bài / `11.209` claim

| Chỉ tiêu | Option 2 (Chính — D12/D14) | Option 1 (Đối chứng độ nhạy) |
|---|---:|---:|
| Bài báo đầu vào (`có claim` / `0 claim`) | `3.126` (`2.817` / `309`) | `3.126` (`2.817` / `309`) |
| Tổng claim nối 1–1 (`4.9 ↔ 4.10`) | **11.209** | **11.209** |
| `POLICY_AUTO_ACCEPT` | **10.783** | 10.973 |
| Số `LogicalFactID` duy nhất được chấp nhận | **5.918** | 6.006 |
| `PENDING_REVIEW` (`role_scope_local_v3`: Bậc 1 `93` + Bậc 2 `97`) | **190** | 0 |
| `NON_ASSERTED_NEGATED` (bảo toàn, `0` auto-retract) | 118 | 118 |
| `NON_ASSERTED_HEDGED` (bảo toàn) | 98 | 98 |
| `QUARANTINED` (`14` generic + `6` ngược chiều `ASSERTED`) | 20 | 20 |

## 2. Artifact Production & kiểm chứng tái lập `INV-04`

| Artifact | Số dòng | SHA-256 Production | Khớp byte khi khác `evaluated_at_real` | Khớp byte khi cố định `evaluated_at_real` |
|---|---:|---|---:|---:|
| [adjudication_decisions.parquet](../../../outputs/m1_s411_production_20261214/adjudication_decisions.parquet) | `11.209` | `bc73ecf3ba86f590e945cb76f99636d6b2dac7194af6d9f9f22ccd6352284600` | Khớp `semantic_sha256` (`1d764a26...`) | ✅ Trùng khớp |
| [stage411_claim_adjudication_enriched.parquet](../../../outputs/m1_s411_production_20261214/stage411_claim_adjudication_enriched.parquet) | `11.209` | `8b99157f9b47080c73719a84bdde09ca32630274c4b96e03ba64a8ebf256b4f2` | ✅ Trùng khớp | ✅ Trùng khớp |
| [non_asserted_claims.jsonl](../../../outputs/m1_s411_production_20261214/non_asserted_claims.jsonl) | `216` | `eb0ac86e7b9d672dfe19fd028a6d51c3273e5c8ada91ec8ace38d4286ba7f16f` | ✅ Trùng khớp | ✅ Trùng khớp |
| [pending_review_claims.jsonl](../../../outputs/m1_s411_production_20261214/pending_review_claims.jsonl) | `190` | `ab6bb9b3ca44875b57cfb96e36b5d47001d770a4c8b01b251d8eaca2094ca87a` | ✅ Trùng khớp | ✅ Trùng khớp |

- **`overall_semantic_sha256` trùng khớp tuyệt đối** giữa Production, Replay A (khác `evaluated_at_real`), Replay B (cố định `evaluated_at_real`), và tái tính độc lập trong `verify.py`: `716e5c55cad9c3eb359777b5f8bc76f8eff0d2eaa01fc83f9353bdb7e8e798fd`.
- Lưu ý môi trường: cả Production và hai lần replay đều chạy trên WSL2 Linux Python 3.11; chưa kiểm chứng tái lập chéo Windows.

## 3. Kiểm chứng độc lập (`verify.py` & chất lượng mã)

- Chạy `python docs/audit/S411-PRODUCTION-20261214/verify.py`: **`PASS`** (exit `0`):
  - Đối chiếu toàn bộ hash artifact trong `manifest.json` và `7` tệp đầu vào thượng nguồn (Stage 4.6, 4.9, 4.10, `role_scope.py`, `ontology.yaml`) nguyên vẹn.
  - Khớp tuyệt đối schema `TABLE_SCHEMAS["adjudication_decisions"]` và `STAGE411_ENRICHED_SCHEMA` (`0` cột `pa.null()`, `valid_from`/`valid_to` kiểu `string`, span kiểu `int64` không null).
  - Kiểm chứng toàn diện **`11.209 / 11.209` tọa độ span** trực tiếp trên `3.126` văn bản `body_workspace` (`0` sai lệch lát cắt hoặc hash).
  - `M1-S417-003` `PASS` (`217` manual giữ `decision_id`, `10.992` V5 giữ `cache_key`, `0` `raw_blob == quote_hash`, `0` `source_version_id == source_id`, `0` `prov__` giả).
- `ruff check .`: **`All checks passed!`** (`0` lỗi).

## 4. Điểm dừng & hạng mục mang sang các stage sau

- **Đã dừng nghiêm ngặt trước Stage 4.12** (`FactVersion`). Stage 4.12–4.18, `G1–G5`, `W7`, `W8`, và `H1` Production tiếp tục **`BLOCKED`**.
- **Ghi nhận mang theo:**
  - `M1-S417-007`: đồng bộ điều kiện biên `<` vs `<=` cho `is_CEO_of` (`valid_from = None`) trước Stage 4.17 (`0` ca nằm đúng biên trên dữ liệu hiện tại).
  - Bảo toàn cờ `silent_edit_gt_24h` (`338` bài) và cột đối chứng Option 1 (`190` claim `PENDING_REVIEW`) cho phân tích độ nhạy.
