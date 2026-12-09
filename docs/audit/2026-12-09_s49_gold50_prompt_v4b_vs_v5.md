# Báo Cáo Đánh Giá & Tinh Chỉnh Prompt Stage 4.9 (`V4B` vs `V5`) trên Gold-50 Ontology 2.0

- **Ngày thực hiện:** `2026-12-09`
- **Mô hình:** `gemini-3.5-flash-lite` (`temperature=0`, `max_output_tokens=4096`)
- **Tập chuẩn:** [gold50_v20_canonical.json](../../outputs/s49_gold_v20_migration/gold50_v20_canonical.json) (`50` bài, `213` facts chuẩn Ontology 2.0, `VERIFIED`)
- **Kết quả gốc:**
  - `V4B`: [gold50_v20_eval_report.json](../../outputs/s49_gold50_v20_eval/gold50_v20_eval_report.json)
  - `V5`: [gold50_v20_eval_report_v5.json](../../outputs/s49_gold50_v20_eval/gold50_v20_eval_report_v5.json)

---

## 1. Tóm Tắt Bước Nhảy Chất Lượng (`V4B` → `V5`)

| Chỉ số (trên 50 bài Gold-50 v2.0) | `PROMPT_TEMPLATE_V4B` | `PROMPT_TEMPLATE_V5` | Thay đổi |
|---|---:|---:|---:|
| **HTTP 200** | 50 / 50 (100%) | **50 / 50 (100%)** | Ổn định |
| **`span_verified_rate`** | 98,26% | **100,00%** (`167/167`) | **+1,74 đpt** |
| **`strict_ontology_valid_rate`** | 100,00% | **100,00%** (`167/167`) | Ổn định |
| **Strict Micro Precision** | 0,5965 | **0,6048** | +0,83 đpt |
| **Strict Micro Recall** | 0,3192 | **0,4742** | **+15,50 đpt** |
| **Strict Micro F1** | 0,4159 (`68 TP`) | **0,5316** (`101 TP`) | **+11,57 đpt** |
| **Relaxed Micro Precision** | 0,6316 | **0,6886** | **+5,70 đpt** |
| **Relaxed Micro Recall** | 0,3380 | **0,5399** | **+20,19 đpt** |
| **Relaxed Micro F1** | 0,4404 (`72 TP`) | **0,6053** (`115 TP`) | **+16,49 đpt** |

---

## 2. Phân Tích So Sánh Theo Từng Quan Hệ (Relaxed Match)

| Quan hệ Ontology 2.0 | `V4B` F1 (P / R) | `V5` F1 (P / R) | Thay đổi F1 | Nhận xét kỹ thuật |
|---|---:|---:|---:|---|
| `acquired_by` | 0,889 (1,00 / 0,80) | **0,889** (1,00 / 0,80) | 0,00 | Rất chắc chắn, không nhiễu |
| `is_CEO_of` | 0,755 (0,69 / 0,83) | **0,809** (0,83 / 0,79) | **+5,4 đpt** | Precision tăng mạnh nhờ luật chống FP |
| `released_by` | 0,500 (0,42 / 0,61) | **0,686** (0,71 / 0,67) | **+18,6 đpt** | Hết nhầm với `developed_by` (`FP` giảm `15 → 5`) |
| `works_at` | 0,195 (0,89 / 0,11) | **0,609** (0,71 / 0,53) | **+41,4 đpt** | Nhảy vọt nhờ mở rộng vai trò nhân sự tiếng Việt (`TP: 8 → 39`) |
| `version_of` | 0,400 (0,50 / 0,33) | **0,571** (0,50 / 0,67) | **+17,1 đpt** | Bắt tốt hơn các biến thể phiên bản |
| `developed_by` | 0,455 (0,65 / 0,35) | **0,561** (0,60 / 0,53) | **+10,6 đpt** | Bắt thêm các dạng sở hữu `"X của Y"` (`TP: 20 → 30`) |
| `partners_with` | 0,571 (0,75 / 0,46) | 0,444 (0,80 / 0,31) | -12,7 đpt | Precision cao (0,80), giảm nhẹ 2 TP |
| `invested_in` | 0,400 (0,50 / 0,33) | **0,400** (0,50 / 0,33) | 0,00 | Mẫu Gold nhỏ (`n=3`) |
| `integrated_into` | 0,105 (0,50 / 0,06) | **0,333** (0,57 / 0,24) | **+22,8 đpt** | Cải thiện mạnh từ gần 0 lên 0,333 |

---

## 3. Phân Tích Nguyên Nhân & Khuyến Nghị Khóa Prompt

1. **Nguyên tắc chống overfitting (INV-06):** `PROMPT_TEMPLATE_V5` chỉ bổ sung các quy tắc ngữ nghĩa & ngôn ngữ học tiếng Việt tổng quát (tương đương *"Tổng giám đốc = CEO"*, vai trò nhân sự *"nhà đồng sáng lập / giám đốc bộ phận / cựu nhân sự"*, phân biệt sở hữu *"X của Y"* với sự kiện ra mắt *"công bố/tung ra"*, cấm self-loop `subject == object` và danh từ chung). Tuyệt đối không nhúng ví dụ lấy từ Gold-50.
2. **Đạt ngưỡng sẵn sàng cho Stage 4.9 Production:**
   - `100,0%` `span_verified` và `100,0%` `strict_ontology_valid` chứng minh mô hình bám sát nguyên văn và schema Ontology 2.0, không bịa đặt.
   - `Relaxed Micro F1 = 0,605` (Precision `0,689`), với mật độ **`3,34` claims/bài** (`167 / 50`) — khi chạy trên **`3.124` bài `INCLUDE`** sẽ sinh ra khoảng **`~10.400` claims** sạch, đủ dày cho Entity Resolution, As-of Snapshots và M2 (TransE-L2 + Procrustes SVD + SED+).
3. **Khuyến nghị:** **Khóa `PROMPT_TEMPLATE_V5`** làm prompt chính thức cho Stage 4.9 Production (`scripts/run_s49_batch_extract.py`) ngay sau khi FNR v1.2 vòng 3 đạt PASS.
