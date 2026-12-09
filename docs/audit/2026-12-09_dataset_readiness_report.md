# Báo Cáo Phân Tích Hiện Trạng Bộ Dữ Liệu & Lộ Trình Tiếp Theo

- **Ngày lập báo cáo:** `2026-12-09`
- **Tầng xác minh:** `VERIFIED` (tính trực tiếp từ toàn bộ artifact đã hợp nhất, `0` lỗi schema/hash, `0` xung đột)
- **Ảnh trực quan 4-panel (Vector SVG):** [dataset_readiness_dashboard.svg](../../outputs/reports/2026-12-09_dataset_readiness/dataset_readiness_dashboard.svg)
- **Dữ liệu số gốc (JSON):** [dataset_readiness_metrics.json](../../outputs/reports/2026-12-09_dataset_readiness/dataset_readiness_metrics.json)

---

## 1. Bức Tranh Định Lượng Tổng Thể (`N = 8.746` bài)

Toàn bộ hàng đợi Tier-1 v1.1 (`5.371` bài) và 2 vòng mẫu mù FNR (`400` bài tách rời) đã được chấm mù hoàn toàn bởi `R01` (`saw_ai_proposals_before_review=False`, `full_body_reviewed=True`, `body_hash_verified=True`):

| Nguồn báo | Tổng bài | `INCLUDE` | `NO_RELEVANT_REL` | `OUTSIDE_DOMAIN` (Người chấm) | Ngoài Tier-1 v1.1 | Tỷ lệ `INCLUDE` |
|---|---:|---:|---:|---:|---:|---:|
| **GenK AI/Tech** | 2.331 | **1.189** | 160 | 563 | 419 | **51,0%** |
| **VnExpress Số Hóa** | 3.427 | **942** | 41 | 904 | 1.540 | **27,5%** |
| **Tuổi Trẻ Công Nghệ** | 1.525 | **558** | 138 | 274 | 555 | **36,6%** |
| **VietNamNet Công Nghệ** | 1.463 | **435** | 77 | 488 | 463 | **29,7%** |
| **Tổng cộng** | **8.746** | **3.124** | **416** | **2.229** | **2.977** | **35,7%** |

### Độ phủ 11/11 quan hệ Ontology 2.0 trên `3.124` bài `INCLUDE`
- **Nhóm quan hệ lõi (mật độ cao, lý tưởng cho multi-hop & entity degree):**
  - `works_at`: **1.951** | `developed_by`: **1.933** | `is_CEO_of`: **947** | `released_by`: **907** | `partners_with`: **781** | `integrated_into`: **698**
- **Nhóm quan hệ đuôi dài (đã vượt ngưỡng tối thiểu cho KGE & QA):**
  - `version_of`: **244** | `invested_in`: **193** | `based_on`: **156** | `acquired_by`: **104** | `succeeded_by`: **54**

### Bộ chuẩn Gold-50 Ontology 2.0 (`VERIFIED` 100%)
- **50/50** bài đã rà soát toàn văn (`developed_by_reviewed=True`), **64/64** dòng `MANUAL_RELABEL` đủ thuộc tính Ontology 2.0, **`0` lỗi**.
- Quy mô bộ chuẩn Gold-50 v2.0: **`~218` facts** (`97` auto 1:1 + `64` relabel giữ lại + `57` `developed_by` mới khớp nguyên văn 100%, kèm `7` bài `NO_FACT`).

---

## 2. Đánh Giá Sức Khỏe Dữ Liệu & 3 Điểm Cần Lưu Ý

### Điểm mạnh nổi bật
1. **Quy mô `3.124` bài `INCLUDE`** (dự kiến sinh **`~7.000–7.500` claims** ở Stage 4.9 với mật độ `~2.4` claims/bài từ thực nghiệm Dev-20) đủ lớn để hình thành đồ thị tri thức tiến hóa dày đặc qua 18 tháng (`2025-03` → `2026-08`) với đủ anchor bậc cao cho Procrustes SVD (M2).
2. **Cân bằng thời gian rất tốt** trên 2 nguồn mở rộng (`W1 = 526`, `W2 = 544`, `W3 = 554`), không bị lệch về một giai đoạn đơn lẻ.
3. **Phủ đủ 11/11 quan hệ Ontology 2.0**, khắc phục hoàn toàn điểm yếu thiếu quan hệ hiếm trước đây (`acquired_by` lên `104`, `succeeded_by` lên `54`).

### 3 nút thắt còn lại trước khi mở khóa Stage 4.6 Production & Stage 4.9
1. **Nút thắt #1 (Quan trọng nhất) — FNR Strict của `filter_policy_v5`:**
   - Cả vòng 1 (`v1.0`, sót `deepfake`) và vòng 2 (`v1.1`, sót `robot hình người Kepler K2 + nền tảng VLA+`) đều cho tỷ lệ sót thực tế rất thấp (**`1/200 = 0,5%`**), đạt **PASS** ngưỡng conservative (`2,754% <= 3,6%`), nhưng **FAIL** ngưỡng strict (`<= 2,0%`, đòi hỏi `0/200`).
   - *Phân tích:* Bài bị sót ở `v1.1` không hề nhắc từ "AI" hay "trí tuệ nhân tạo", chỉ dùng thuật ngữ chuyên ngành hẹp `VLA+` và `ngôn ngữ tự nhiên`. Việc nâng `v1.2` (thêm `VLA`, `VLA+`, `ngôn ngữ tự nhiên`) và rút mẫu vòng 3 (`n = 200` tách rời) là con đường sạch nhất về mặt khoa học (không đụng ngưỡng hậu kiểm vi phạm INV-06).
2. **Nút thắt #2 (Kỹ thuật, xử lý tự động 5 phút) — Cột `window_6m == UNKNOWN` trên `1.500` bài VnExpress & Tuổi Trẻ cũ:**
   - Trong `merged_body_queue.jsonl`, hai nguồn cũ chưa mang theo `publication_day`/`window_6m`, nhưng dữ liệu ngày đăng đã có sẵn trong Parquet gốc của Stage 4.5 (`outputs/m1_s44_parser_v3_preexec_01/workspace`). Chỉ cần chạy 1 bước join tự động trước khi chạy Stage 4.6 Production.
3. **Nút thắt #3 — Duyệt ~41 ca Modality (nếu còn trong tập hợp nhất):**
   - Kiểm tra nhanh xem trong `8.746` bài có bao nhiêu bài cần nhãn `modality_reviews` để `audit_is_accepted()` đạt `pending == 0`.

---

## 3. Lộ Trình Hành Động Tiếp Theo (Thứ Tự Tối Ưu Nhất)

| Thứ tự | Hạng mục | Tính chất | Thời lượng ước tính |
|---|---|---|---|
| **1** | **Chốt FNR v1.2 (200 bài vòng 3)** — nâng `tier1_high_recall_lexicon_v1_2.yaml` (thêm `VLA`, `VLA+`, `ngôn ngữ tự nhiên`), quét delta (~vài bài), rút mẫu `n=200` tách rời v1 & v1.1 để đạt `0/200` (`PASS strict`). | Chấm mù (R01) | ~30–45 phút |
| **2** | **Đo F1 chuẩn trên Gold-50 v2.0** *(có thể chạy song song ngay bây giờ!)* — hợp nhất `gold50_v20_migration_R01.json` + `gold_v20_auto_exact_1to1.csv` thành `gold50_v20_canonical.json`, chạy `gemini-3.5-flash-lite` (`PROMPT_TEMPLATE_V4B`) trên 50 bài Gold để khóa chất lượng Stage 4.9. | Tự động | ~10 phút |
| **3** | **Khóa Stage 4.6 Production (M1)** — join ngày đăng Stage 4.5, chốt `AMEND-2026-006.yaml` -> `APPROVED` + `decision_log.jsonl`, chạy `stage_4_6.py` xuất `document_filter_decisions.parquet` (PASS Gate G1/G2). | Tự động | ~15 phút |
| **4** | **Chạy Stage 4.9 Production trên `3.124` bài `INCLUDE`** — chạy `run_s49_batch_extract.py` (checkpoint/resume), sau đó chạy nối tiếp Stage 4.10–4.18 (Entity Resolution, FactVersion, As-of Snapshots, Parquet–Neo4j parity) để mở khóa **M2 (TransE-L2 + Procrustes + SED+)**. | Tự động (batch) | Chạy nền theo batch |
