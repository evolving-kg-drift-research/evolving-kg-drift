# R3 · Phán quyết chính thức D13b (`ESCALATE`) · 14/12/2026

> **Quyết định nối tiếp:** `s411_r3_d13b_verdict_20261214` trong [decision_log.jsonl](../../../decisions/decision_log.jsonl) · [Sổ phân xử 2 ca](../../../decisions/s411_r3_adjudication_20261214.jsonl)
> **Độc lập liên đánh giá viên:** Chủ dự án xác nhận **2 người chấm độc lập** (R02 chính thức, R01 đối chiếu độ nhạy; đồng thuận `70/71 = 98,59%`, Cohen's $\kappa = 0{,}9772$; giữ nguyên lưu ý đồng hồ của R01).
> **Bất biến bảo toàn:** Giữ nguyên từng byte R02/R01 gốc, không vẽ lại R3, không tạo `v4`, không sửa `role_scope_local_v3`, Stage 4.9 hoặc Stage 4.10. Stage 4.11 Production tiếp tục **`BLOCKED`**.

---

## 1. Kết quả chính thức theo ngưỡng tiền đăng ký `D13b`

| Nhánh / Chỉ số | Kết quả R02 (chính thức) | 95% Wilson CI (mô tả) | Ngưỡng `D13b` | Đạt ngưỡng? |
|---|---:|---:|---:|---|
| **Bậc 2 — Chặn nhầm `SUPPORTED` (FBR)** | **1 / 36 (2,78%)** | `[0,49%, 14,17%]` | `≤ 3/36` | ✅ **PASS** |
| **Bậc 2 — Đúng mục tiêu (`PAST_ROLE + ATNE`)** | **34 / 36 (94,44%)** | `[81,86%, 98,46%]` | `≥ 29/36` | ✅ **PASS** |
| **Bậc 2 — `UNSUPPORTED` (G2 báo riêng)** | 1 / 36 (2,78%) | `[0,49%, 14,17%]` | Báo riêng | — |
| **Tiếp tục C6 — Tổng bỏ sót (`PAST_ROLE + ATNE`)** | **5 / 36 (13,89%)** | `[6,08%, 28,66%]` | `≤ 5/36` | ✅ **PASS** (sát biên) |
| **Tiếp tục C6 — Ngoài khung `works_at` + `is_CEO_of`** | **3 / 24 (12,50%)** | `[4,34%, 31,00%]` | `≤ 2/24` | ⚠️ **VƯỢT 1 CA (`3 > 2`)** |
| **Tiếp tục C6 — `UNSUPPORTED` (G2 báo riêng)** | 0 / 36 (0,00%) | `[0,00%, 9,64%]` | Báo riêng | — |

- **Phán quyết chính thức (R02 + phân xử `#18 = SUPPORTED`, `#44 = ATNE`):** **`ESCALATE`** (`tier2_breaches = []`, `concurrent_tier0_breaches = ["tier0_outside_plus_ceo_target=3 > 2"]`).
- **Đối chiếu độ nhạy (R01 nguyên bản):** **`ESCALATE`** (đồng nhất 100% về phán quyết).

---

## 2. Phân bố chi tiết theo 5 tầng mẫu (`n = 72`)

| Tầng | `n` | `SUPPORTED` | `PAST_ROLE` | `ATNE` | `TARGET` (`PAST+ATNE`) | `UNSUPPORTED` (G2) |
|---|---:|---:|---:|---:|---:|---:|
| `2-0` (Bậc 2, trong khung `works_at`) | 27 | 0 | 26 | 0 | **26** | 1 |
| `2-1` (Bậc 2, ngoài khung `works_at`) | 9 | 1 | 1 | 7 | **8** | 0 |
| `0-0` (Tiếp tục, trong khung `works_at`) | 12 | 10 | 1 | 1 | **2** | 0 |
| `0-1` (Tiếp tục, ngoài khung `works_at`) | 12 | 10 | 1 | 1 | **2** | 0 |
| `0-2` (Tiếp tục, `is_CEO_of`) | 12 | 11 | 0 | 1 | **1** | 0 |

---

## 3. Phân tích 3 ca gây `ESCALATE` trên nhóm `0-1 + 0-2` (`3 / 24`)

Cả 3 ca đều thuộc **giới hạn tự nhiên của lọc đơn câu** (không phải lỗi kỹ thuật của `role_scope_local_v3`):
1. **`#4` (`0-1`, `Gordon Moore → Intel`, `ATNE`):** Chỉ nêu *"đồng sáng lập Intel"* trong ngữ cảnh lịch sử định luật Moore (không thể chặn bằng từ khóa mà không xung đột với quy tắc D11 giữ danh xưng đồng sáng lập hiện hành).
2. **`#39` (`0-1`, `Mustafa Suleyman → Inflection`, `PAST_ROLE`):** Trích dẫn nêu *"đồng sáng lập và lãnh đạo Inflection từ 2022"*, còn thông tin Microsoft tuyển dụng nằm ở **câu tiếp theo ngoài span**.
3. **`#55` (`0-2`, `Jonathan Ross → Groq`, `is_CEO_of`, `ATNE`):** Bài đưa tin Nvidia đạt thỏa thuận tuyển CEO Groq sang Nvidia; lưu ý riêng `is_CEO_of` có `valid_from = None` (`1.402/1.402`) nên sẽ **chiếu `0` cạnh KGE** ở Stage 4.17 theo quy tắc `3B-1`.

---

## 4. Ý nghĩa quyết định cho `4.11-R4`

- **Bậc 2 (`role_scope_local_v3`) đã chứng minh độ chính xác rất cao ngoài mẫu (`34/36 = 94,44%` đúng mục tiêu, chỉ `1/36 = 2,78%` chặn nhầm `SUPPORTED`).**
- Phán quyết **`ESCALATE`** yêu cầu chủ dự án **xác nhận rõ trước khi mở `4.11-R4`**: chấp nhận giữ nguyên `role_scope_local_v3` (Bậc 1 + Bậc 2) cho Stage 4.11 Production và **ghi nhận minh bạch tỷ lệ bỏ sót còn lại trên nhóm ngoài khung (`3/24 = 12,50%`, CI `[4,34%, 31,00%]`, trong đó `1/12` thuộc `is_CEO_of` chiếu `0` cạnh KGE)** như một giới hạn đo lường đã kiểm chứng của lọc đơn câu (không vẽ lại R3, không tạo `v4`).
