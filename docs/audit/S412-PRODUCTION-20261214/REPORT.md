# Stage 4.12 Production · VERIFIED · 14/12/2026

> **Phê duyệt:** `s412_production_execution_approval_20261214` ([decision_log.jsonl](../../../decisions/decision_log.jsonl#L101), bảo toàn `prior_log_sha256 = 7d0ed1d9eb7e07aa9d7aef45134b08cd11ef0a75634a45c3c3462cb602c96292`).
> **Thư mục Production:** `outputs/m1_s412_production_20261214/` · [manifest.json](../../../outputs/m1_s412_production_20261214/manifest.json) · [fact_store_manifest.json](../../../outputs/m1_s412_production_20261214/fact_store_manifest.json) · [summary.json](../../../outputs/m1_s412_production_20261214/summary.json) · [replay_receipt.json](replay_receipt.json) · [verify.py](verify.py).
> **Trạng thái:** **`VERIFIED`** (dừng nghiêm ngặt trước Stage 4.13/4.14 và Stage 4.15 — `0` `kg_events.parquet`, `0` `snapshots/`, `0` ghi Neo4j).

---

## 1. Kết quả kho `FactVersion` & `EntityMappingVersion`

| Bảng Production | Số dòng | SHA-256 Production | Khớp byte khi khác `ingested_at_real` | Khớp byte khi cố định `ingested_at_real` |
|---|---:|---|---:|---:|
| [fact_versions.parquet](../../../outputs/m1_s412_production_20261214/fact_versions.parquet) | `10.783` | `866c4d797c2f8b78904a253e50451e58672991c81c26680ff5a2c9ed04fe8ab3` | Khớp `semantic_sha256` (`e124e9d2...`) | ✅ Trùng khớp |
| [fact_version_lineage.parquet](../../../outputs/m1_s412_production_20261214/fact_version_lineage.parquet) | `10.783` | `fde720ce3db8f0e9f449b99bb75709280be1ab3e2c8a88cd8b6da6f10057302d` | ✅ Trùng khớp | ✅ Trùng khớp |
| [entity_mapping_versions.parquet](../../../outputs/m1_s412_production_20261214/entity_mapping_versions.parquet) | `5.315` | `cb5c1199b0de4d103ee71976d3900b225ff54f46791361430c8de926b2db1cd9` | ✅ Trùng khớp | ✅ Trùng khớp |

- **`overall_semantic_sha256` khớp tuyệt đối** giữa Production, Replay A (khác `ingested_at_real`), Replay B (cố định `ingested_at_real`) và tái tính độc lập trong `verify.py`: `a2a741f1430c23396c25afb1f70414f975224936585d770fa41fff9d61023b2a` (chạy trên WSL2 Linux Python 3.11; chưa kiểm chứng tái lập chéo Windows).
- **Thành phần chi tiết:** `5.918` `FIRST_ASSERTION` + `4.865` `CORROBORATION` (`0` `supersedes_version_id != None` theo D15); `211` manual giữ `decision_id` + `10.572` V5 giữ `cache_key`; `1.203` dòng gắn cờ `silent_edit_gt_24h`.

## 2. Kiểm chứng độc lập (`verify.py` & chất lượng mã)

- `python docs/audit/S412-PRODUCTION-20261214/verify.py`: **`PASS`** (exit `0`):
  - Khớp 100% hash trong `manifest.json` và `fact_store_manifest.json`; toàn bộ đầu vào Stage 4.11 & Stage 4.9 nguyên vẹn.
  - Khớp tuyệt đối 3 schema PyArrow (`TABLE_SCHEMAS["fact_versions"]`, `FACT_VERSION_LINEAGE_SCHEMA`, `TABLE_SCHEMAS["entity_mapping_versions"]`, `0` cột `pa.null()`).
  - Xác thực toàn bộ `10.783/10.783` `FactVersion`, `5.315/5.315` `EntityMappingVersion` (`0` lỗi mơ hồ `INV-02`), và chiếu thử qua `build_snapshot_edges_and_support()`: **`5.269` cạnh**, **`9.212` dòng support** (`M1-S417-003` `PASS`), `1.571` exclusions (`9.212 + 1.571 = 10.783`), `0` cạnh `is_CEO_of`.
- `ruff check .`: **`All checks passed!`** (`0` lỗi).

## 3. Điểm dừng & hạng mục mang sang các stage sau

- **Đã dừng nghiêm ngặt trước Stage 4.13/4.14** (Quality Gate & Freeze Bundle theo D17). Stage 4.13–4.18, `G1–G5`, `W7`, `W8`, và `H1` tiếp tục **`BLOCKED`**.
- **Ghi nhận mang theo:** `33` cặp `partners_with` xuất hiện đủ 2 chiều `(A, B)`/`(B, A)` (xác nhận quy ước chuẩn hóa cạnh đối xứng trước Stage 4.17), `M1-S417-007` (dùng thẳng `snapshot.py`), và `1.203` `FactVersion` có cờ `silent_edit_gt_24h` cho phân tích độ nhạy thời gian.
