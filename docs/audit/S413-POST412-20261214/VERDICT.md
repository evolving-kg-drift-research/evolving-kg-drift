# Stage 4.13 · Phán quyết Chính thức Hậu-4.12 (`S413-POST412-V1`) · `CONDITIONAL_ESCALATE`

> **Sổ quyết định:** `s413_post412_verdict_20261214` ([decision_log.jsonl](../../../decisions/decision_log.jsonl#L103)) · [s413_verdict.json](../../../outputs/m1_s413_post412_result_20261214/s413_verdict.json) · [pilot_error_taxonomy.csv](../../../outputs/m1_s413_post412_result_20261214/pilot_error_taxonomy.csv).
> **Nguồn gốc đánh giá:** Sổ gốc 1 người chấm `R01` (`s413_post412_100_R01_original.jsonl`, SHA-256 `d4b7ef12...`) + 1 phân xử của chủ dự án cho `#033` (`decisions/s413_post412_adjudication_20261214.jsonl` → `UNSUPPORTED_OR_HALLUCINATED`) nối chuỗi hợp lệ thành 101 dòng (`c0ef24ab...`).
> **Trạng thái:** **`CONDITIONAL_ESCALATE`** — **Stage 4.14 Freeze và Stage 4.15–4.18 tiếp tục `BLOCKED`** chờ chủ dự án quyết định xử lý 2 quan hệ vi phạm (`succeeded_by` và `version_of`).

---

## 1. Tổng hợp kết quả đối chiếu ngưỡng đã khóa

| Chỉ tiêu | Giá trị thực tế | Ngưỡng đã khóa (`PASS`) | Đánh giá |
|---|---:|---:|---|
| **Horvitz-Thompson precision (`P_HT`)** | **`81,39%`** (95% CI `[71,23%, 91,55%]`) | `>= 80,00%` | ✅ Đạt |
| **Unweighted precision (`68/100`)** | **`68,00%`** (95% Wilson CI `[58,34%, 76,33%]`) | `>= 75,00%` | ⚠️ Dưới ngưỡng |
| **Quan hệ lớn (`n >= 10`) dưới `60%`** | **`version_of: 3/10 (30,0%)`** | `0` | ⚠️ Vi phạm |
| **Quan hệ nhỏ (`n < 10`) suy sụp** | **`succeeded_by: 0/6 (0,0%)`** | — | 🔴 Ghi nhận nghiêm trọng |
| **Phân bố nhãn (`100` ca)** | `SUPPORTED: 68` · `WRONG_RELATION_OR_DIRECTION: 17` · `WRONG_STAGE_OR_NON_ACTIVE: 10` · `UNSUPPORTED_OR_HALLUCINATED: 5` | `0` `REVIEW` mở | **Phán quyết: `CONDITIONAL_ESCALATE`** |

## 2. Độ chính xác chi tiết theo từng quan hệ (`10` quan hệ hiệu lực)

| Quan hệ | Mẫu (`n`) | Đúng (`SUPPORTED`) | Precision | 95% Wilson CI | Quần thể (`N`) | Trọng số (`w`) |
|---|---:|---:|---:|---|---:|---:|
| `released_by` | 12 | 12 | **100,00%** | `[75,75%, 100,00%]` | 1.118 | 12,14% |
| `developed_by` | 12 | 11 | **91,67%** | `[64,61%, 98,51%]` | 3.514 | 38,15% |
| `works_at` | 12 | 9 | **75,00%** | `[46,77%, 91,11%]` | 2.718 | 29,51% |
| `based_on` | 8 | 6 | **75,00%** | `[40,93%, 92,85%]` | 68 | 0,74% |
| `acquired_by` | 10 | 7 | **70,00%** | `[39,68%, 89,22%]` | 110 | 1,19% |
| `integrated_into` | 10 | 7 | **70,00%** | `[39,68%, 89,22%]` | 418 | 4,54% |
| `partners_with` | 10 | 7 | **70,00%** | `[39,68%, 89,22%]` | 549 | 5,96% |
| `invested_in` | 10 | 6 | **60,00%** | `[31,27%, 83,18%]` | 356 | 3,86% |
| `version_of` | 10 | 3 | **30,00%** | `[10,78%, 60,32%]` | 339 | 3,68% |
| `succeeded_by` | 6 | 0 | **0,00%** | `[0,00%, 39,03%]` | 22 | 0,24% |

## 3. Nhận định & đề xuất phương án xử lý `CONDITIONAL_ESCALATE`

- **Điểm mạnh rõ rệt:** 3 quan hệ trụ cột chiếm **`79,8%`** tổng đồ thị (`developed_by` `91,7%`, `released_by` `100,0%`, `works_at` `75,0%`) đạt chất lượng tốt, kéo `P_HT` đạt **`81,39%`**.
- **Nguyên nhân tập trung:** Riêng 2 quan hệ nhỏ **`succeeded_by` (`0/6`)** và **`version_of` (`3/10`)** chỉ chiếm **`3,92%`** quần thể (`361/9.212` `FactVersion`, `291/5.376` LFID) nhưng gây ra **`13/32` (`40,6%`)** tổng số lỗi (chủ yếu là `WRONG_RELATION_OR_DIRECTION`).
- **Hai hướng quyết định cho chủ dự án:**
  1. **Phương án 1 (Khuyến nghị — Thu hẹp phạm vi chiếu cạnh theo [data_pipeline_spec.md §17](../../data_pipeline_spec.md#L1420)):** Giữ nguyên `fact_versions.parquet` bất biến (không xóa lịch sử), nhưng **loại `succeeded_by` và `version_of` khỏi tầng chiếu cạnh KG (`kg_events` Stage 4.15 & `snapshot_edges` Stage 4.17)** bằng quyết định chính thức `D19` (chỉ mất `3,92%` dữ liệu nhưng nâng 8 quan hệ còn lại lên `65/84 = 77,38%` unweighted và `P_HT ≈ 83,5%`, `0` quan hệ dưới `60%`).
  2. **Phương án 2 (Giữ nguyên 10 quan hệ):** Chấp nhận có điều kiện và công bố công khai giới hạn `succeeded_by = 0%`, `version_of = 30%`, đồng thời giữ phân tích độ nhạy loại 2 quan hệ này ở M2/M4.
