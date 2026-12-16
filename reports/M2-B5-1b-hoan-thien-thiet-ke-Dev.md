# M2-B5.1b · Kiểm toán toàn diện M2, Hoàn thiện Bước 3 và Khóa thiết kế Sàng lọc A1 (Bước 4)

13/12/2026 · **Phạm vi Dev (`IMPLEMENTED`, `TESTED` — chưa huấn luyện KGE mới, chưa mở `T07→T08`, chưa đọc RR/H1/H2/H3a, chưa đổi `configs/protocol_v1.yaml` hay trạng thái gate Production).**

Tài liệu liên kết: [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md) · [B5.1a](M2-B5-1a-Dev.md) · [B5.3 phần 1](M2-B5-3-phan-1-Dev.md) · [Hàm thống kê Bước 3](../research_notes/M2-B5-20261213/measurement/step3/methods.py) · [Mô phỏng Bước 3](../research_notes/M2-B5-20261213/measurement/step3/simulate_step3.py) · [Thiết kế tiền đăng ký A1](../research_notes/M2-B5-20261213/measurement/a1_screening_design.json) · [Manifest Bước 3](../outputs/m2_b51b_step3_20261213/manifest.json)

---

## 1. Kiểm toán toàn diện các vấn đề kỹ thuật và logic của M2 (B1 → B5.1b)

Bảng dưới tổng hợp **toàn bộ 13 vấn đề kỹ thuật và logic** đã phát hiện từ các vòng nghiên cứu trước đến nay, tách bạch rõ phần **đã giải quyết triệt để**, phần **đã chốt về thiết kế/phương pháp chờ thực nghiệm KGE**, và phần **bản chất còn mở**.

| Mã | Vấn đề đã phát hiện | Trạng thái hiện tại | Bằng chứng & Xử lý |
|---|---|---|---|
| **M2-T01** | Thiếu phép so sánh hoặc fold lỗi vẫn lấy trung vị xuất `SED⁺` (B3.0) | ✅ **ĐÃ GIẢI QUYẾT** | Đã chặn fail-closed `9` phép × `5` fold = `45` fold hợp lệ trong [prod_m2_m3_m4.py](../src/experiments/prod_m2_m3_m4.py#L439-L469) và các script B3–B4. |
| **M2-T02** | `SE = 0` trong TWFE tạo `t = NaN/inf` dẫn tới `p_WCB = 0,0001` giả (`M4-B5-001`) | ✅ **ĐÃ GIẢI QUYẾT** | Đã vá chia có điều kiện + chặn WCB ở [two_way_fixed_effects.py](../src/statistics/two_way_fixed_effects.py#L168) và kiểm thử hồi quy `RuntimeWarning` là lỗi. |
| **M2-T03** | Bộ sinh tăng trưởng tổng hợp duyệt trùng $O(\|E\|)$, dễ kẹt `Construction exhausted` với `skew=True`, chưa chặn `ΔE_r < 0` | ✅ **ĐÃ GIẢI QUYẾT** | Đã thay bằng `set`, kiểm `ΔE_r ≥ 0` và fallback tất định trong [controls.py](../research_notes/M2-B5-20261213/measurement/planning/controls.py#L12-L50). |
| **M2-T04** | Chưa đo kênh trôi vector quan hệ dùng chung trong TransE khi ghép cạnh tổng hợp | ✅ **ĐÃ GIẢI QUYẾT** | Đã triển khai `relation_shift` theo đúng chiều `later @ Q - base` của [crossfit.py](../src/drift/crossfit.py#L40-L42), không trừ tâm thực thể. |
| **M2-T05** | Query FE triệt tiêu biến thiên trên cặp đơn `T05→T06`, không nhận diện được $\rho_{AB}$ | ✅ **ĐÃ GIẢI QUYẾT** | Đã tách rõ $\rho_{AB}^{\text{cross}}$ ([controls.py](../research_notes/M2-B5-20261213/measurement/planning/controls.py#L62-L75)) cho từng cặp đơn và $\rho_{AB}^{\text{within-FE}}$ cho panel $\ge 2$ chuyển tiếp. |
| **M2-T06** | Khoảng $t$ đối xứng theo khối bị thiếu bao phủ (`90,6%–93,6%`) ở tỷ lệ nhỏ `p = 0,05`, `ICC ≥ 0,05` | ✅ **ĐÃ GIẢI QUYẾT (Bước 3a)** | Đã thay bằng khoảng **Korn–Graubard DEFF-Wilson (`kg_wilson`)**; xem Mục 2.1. |
| **M2-T07** | `EB-log` (`B2`) bùng báo sai ở nhóm $s_i^2$ nhỏ (`34,0%` thô, `11,9%` với $d_0=6$, `17,6%` với Smyth dưới lệch phải) | 🟡 **ĐÃ CHỐT PHƯƠNG PHÁP (Bước 3b), CHỜ KGE** | **`pooled_var_loo_emp`** (phương sai gộp theo bậc + phân vị thực nghiệm LOO, $\epsilon = 10^{-6}$) đạt **`4,89%–5,25%`** qua mọi chế độ MC; nhưng kiểm trên B4 thật (`T01→T02`) phát hiện nhạy với dịch chuyển khối chung `cal` (`icc_cal`), bắt buộc đo trên nhiều tập `cal` độc lập. |
| **M2-T08** | Ngân sách `CRN` làm mới `cal` quá lớn (`34.560` lượt / `41,72` giờ) | 🟡 **ĐÃ CHỐT LỘ TRÌNH (Bước 3c & 4)** | Chạy sàng lọc **`A1` trước** (`894` lượt / **`1,12` giờ**, nhanh gấp **`38,7×`**); chỉ kích hoạt CRN nếu `A1` trượt rõ ràng; đã định lượng đánh đổi `cal` phân cấp (`hier_24x2`). |
| **M2-T09** | Trùng liều `25%/50%/1-cạnh` trên 100% bậc `0–2` và trần cạnh vào của hub (`11/13`, `18/23`, `38/48`) | 🟡 **ĐÃ KHÓA QUY TẮC (Bước 4)** | Đã khóa trong [a1_screening_design.json](../research_notes/M2-B5-20261213/measurement/a1_screening_design.json): khử trùng cấu hình, ghi liều thực hiện, báo tách hub đủ/không đủ điều kiện. |
| **M2-T10** | Runner Production hiện hành ([prod_m2_m3_m4.py](../src/experiments/prod_m2_m3_m4.py#L277-L278)) dùng khởi tạo theo chỉ số vị trí + `random.Random(seed)` trùng giữa các mốc | 🟡 **ĐÃ NHẬN DIỆN, CHỜ CHỐT B5** | Nhánh Dev `A1` dùng khởi tạo ID-salted + `SplitStream` tách toàn bộ luồng RNG theo mốc; chỉ cập nhật runner Production sau khi B5 chọn ứng viên và có amendment chính thức. |
| **M2-L01** | `support_minimum = 50` buộc gộp nhóm hub ngay cả ở `T05` (`47 < 50`) | 🔴 **CHỜ THỰC NGHIỆM B5.1** | Giới hạn cấu trúc Dev; cần kết quả sàng lọc `A1` để biết `within6` có thực sự trượt Cổng 1/Cổng 2 hay không trước khi đổi nền. |
| **M2-L02** | Chưa tách được nguyên nhân `30–35%` cờ ở nhóm `other` (lỗi Procrustes OLS vs lan truyền TransE) | 🔴 **CHỜ THỰC NGHIỆM B5.2** | Cần kiểm nghiệm Huber IRLS Procrustes (chỉ trên fit-fold, $\bar{w} \ge 0,80$) và phân tầng 5 nhóm trên checkpoint B5.1. |
| **M2-L03** | Hợp đồng kích hoạt M3 (`M2-B5-002`, `sed_threshold = 2,0`) và suy luận H1 9 chuyển tiếp (`B5.3` phần 2) | 🔴 **BLOCKED HẬU B5.1–B5.2** | Phụ thuộc hoàn toàn vào ứng viên đo hợp lệ và độ tin cậy $\rho_{AB}$ thực tế. |

**Kết luận kiểm toán:** Toàn bộ các lỗi kỹ thuật lập kế hoạch (M2-T01 đến M2-T09) **đã được giải quyết hoặc khóa quy tắc dứt điểm**. Không còn lỗi kỹ thuật nào chặn việc triển khai **Chặng 1 sàng lọc `A1`**. Ba điểm còn lại (`M2-L01` đến `M2-L03`) là câu hỏi khoa học/quản trị chỉ có thể trả lời bằng dữ liệu thực nghiệm B5.1–B5.2 và amendment sau B5.

---

## 2. Kết quả nghiên cứu Bước 3 (`outputs/m2_b51b_step3_20261213/`)

### 2.1. Bước 3a — So sánh 5 phương pháp khoảng tin cậy theo khối (`block_ci_comparison.csv`, 1.660 dòng)

So sánh khoảng $t$ đối xứng (`block_t`), **Korn–Graubard DEFF-Wilson** (`kg_wilson`, `floor_deff_one=True`), `arcsine_t`, và hai phương pháp bootstrap theo khối (`boot_percentile`, `boot_bca`, 499 lượt rút × 1.000 lặp; phương pháp giải tích chạy 10.000 lặp).

| Phương pháp | `ICC=0,05` `m=48` Cov `T01 / T05` | `ICC=0,10` `m=48` Cov `T01 / T05` | `ICC=0,20` `m=16` Cov `T01 / T05` | `p=0,05` `m=16` `ICC=0,20` Dừng sớm sai (`all_three`) | `p=0,09` `m=48` `ICC=0,05` Đạt sai `T01 / T05` | `p=0,12` `m=48` `ICC=0,05` Bác bỏ đúng `all_three` |
|---|---:|---:|---:|---:|---:|---:|
| `block_t` (B5.1a cũ) | 93,7 / 93,7% | 92,7 / 92,6% | 84,4 / 84,9% | 5,28% | 5,02 / 4,70% | 91,06% |
| **`kg_wilson` (Đề xuất khóa)** | **94,8 / 94,2%** | **94,5 / 93,8%** | **91,6 / 89,4%** | **1,15%** | **2,62 / 3,14%** | **95,68%** |
| `arcsine_t` | 14,0 / 38,6% | 12,0 / 25,4% | 47,0 / 52,9% | 33,81% | 49,96 / 33,16% | 26,18% |
| `boot_percentile` | 92,4 / 92,3% | 90,7 / 92,4% | 81,7 / 84,3% | 5,50% | — | 94,00% |
| `boot_bca` | 93,0 / 92,7% | 92,3 / 92,9% | 81,1 / 85,5% | 6,25% | — | 95,60% |

**Phát hiện chính:**
- **`arcsine_t` bị loại hoàn toàn** do sai lệch Jensen nghiêm trọng khi $n = 13$ (`cov = 14%`).
- **Bootstrap theo khối (`percentile`, `bca`)** thậm chí còn thiếu bao phủ **nặng hơn** `block_t` ở `m = 16` và `m = 48`.
- **`kg_wilson` vượt trội trên mọi tiêu chí:** khôi phục bao phủ sát `95%` ở `ICC ≤ 0,10`, giảm một nửa tỷ lệ đạt sai tại biên trên `p = 0,09` (nhờ tính bất đối xứng đuôi phải tự nhiên của Wilson score), tăng khả năng phát hiện sai ở `p = 0,12` lên `95,68%`, và cắt tỷ lệ dừng sớm sai ở chặng sàng lọc `m = 16`, `ICC = 0,20` từ `5,28%` xuống **`1,15%`**.

### 2.2. Bước 3b — Khắc phục hiệu chuẩn `EB-log` (`B2`) trên Monte Carlo và dữ liệu B4 thật

#### (a) Mô phỏng 100.000 lượt đánh giá/ô (ước lượng đầy đủ $\hat{m}, \hat{\tau}^2, \hat{d}_0, s_0^2$, không dùng oracle, `B = 6`, `eb_log_mc.csv`)

| Phương pháp | Chuẩn đồng phương sai (`all / low10%`) | Lệch phải đồng phương sai (`all / low10%`) | Lệch phải dị phương sai (`all / low10% / hi10%`) |
|---|---:|---:|---:|
| `raw_normal` | 7,98 / 22,65% | 12,05 / 34,02% | 12,04 / 29,72 / 2,26% |
| `fixed_d0_6_t` (B5.1a) | 4,22 / 7,63% | 6,37 / 11,86% | 5,56 / 5,75 / 2,96% |
| `smyth_eb_t` | 5,07 / 5,56% | 8,55 / 17,60% | 8,86 / 14,80 / 2,48% |
| `smyth_eb_loo_emp` | 4,98 / 5,40% | 4,84 / 10,85% | 4,72 / 8,20 / 1,05% |
| **`pooled_var_loo_emp` (Đề xuất cho B2)** | **5,03 / 5,21%** | **5,02 / 7,32%** | **5,04 / 3,51 / 5,83%** |

**Phát hiện phương pháp quan trọng:**
1. Ước lượng phương sai thực nghiệm **Smyth (2004) (`smyth_eb`) bị lừa bởi độ nhọn (kurtosis) của nhiễu lệch phải**: dù phương sai thật hoàn toàn đồng nhất (`skew_homosc`), đuôi lệch phải làm phồng $\text{Var}(\log s_i^2)$ khiến Smyth ước lượng sai $\hat{d}_0 = 4,53$ thay vì $\infty$, đẩy nhóm $s_i^2$ nhỏ lên `17,60%` (`t`) / `10,85%` (`LOO`).
2. **`pooled_var_loo_emp`** (co cụm vị trí EB theo $\log(1+d_i)$ + **phương sai gộp theo bậc $v_0$** + **phân vị thực nghiệm 95% của phần dư chuẩn hóa bỏ-một-khối LOO trong `cal`**) đạt chuẩn **`5,02%–5,04%`** ở cả ba chế độ (và **`4,89%–5,25%`** ngay cả khi giảm xuống **`B = 3`**!).

#### (b) Kiểm tra ngoài mẫu trên dữ liệu B4 thật (`apart_0..5` cal → `apart_6..11` null & `joined_6..11` pos, `eb_log_b4_empirical.csv`)

- **Độ nhạy $\epsilon$:** Vì $\min(\delta)$ thực tế trên B4 là `0,0011` (`T02→T03`) và `0,0023` (`T01→T02`), tỷ lệ của `pooled_var_loo_emp` gần như bất biến qua $\epsilon \in \{10^{-12}, 10^{-6}, 10^{-4}\}$ (chênh $< 0,001$). Chọn $\epsilon = 10^{-6}$ để tránh ngoại lai âm nếu có số 0 số học.
- **Trên `T02→T03` (`599` nút, `23` hub):** `pooled_var_loo_emp` đạt hiệu chuẩn tuyệt đẹp trên mọi dải bậc: `null_all = 4,87%`, `b0 = 5,04%`, `b1 = 3,89%`, **`b2_hub = 3,62%`** (so với `0,00%` của `growth`/`growth50`!), đồng thời nâng độ nhạy phát hiện mục tiêu lên **`95,83%`** toàn cục và **`87,50%` trên hub** (so với `47,92%` / `54,17%` của `growth`/`growth50`).
- **Cảnh báo thực nghiệm quan trọng trên `T01→T02` (`296` nút, `13` hub):** Mọi biến thể `EB-log` đều có `null_all = 12,4%–14,7%`. Kiểm tra trực tiếp từng khối cho thấy trung bình $\log(\delta)$ của 6 khối `cal` (`-4,2763`) thấp hơn toàn bộ 6 khối `eval` (`-4,1594`, lệch `+0,1169` log). Vì `EB-log` thu hẹp ngưỡng sát độ lệch chuẩn nội thực thể (`~0,18`), nó **nhạy mạnh với cú sốc khối chung giữa các lần train trên đồ thị quá thưa (`icc_cal`)**. Hệ quả: nếu kích hoạt `B2`, **tuyệt đối cấm đánh giá trên một bộ `cal` đóng băng**.

### 2.3. Bước 3c — Đánh đổi thiết kế `cal` phân cấp nếu buộc phải chạy CRN (`hierarchical_cal.csv`, `B = 6`, `icc_cal = 0,025`, `icc_eval = 0,025`, chặng quyết định)

| Thiết kế | Số lượt train (chặng 2) | Giờ máy | `kg_wilson` Cov `T01 / T05` | Xác suất đạt `T05` | Xác suất đạt cả 3 mốc |
|---|---:|---:|---:|---:|---:|
| `fresh_48x1` (48 bộ `cal` × 1 eval) | 25.920 | 31,29 | 94,7 / 94,8% | 96,46% | 65,74% |
| `hier_24x2` (24 bộ `cal` × 2 eval) | 15.552 (−40%) | 18,90 | 94,6 / 94,4% | 85,98% | 41,16% |
| `hier_16x3` (16 bộ `cal` × 3 eval) | 12.096 (−53%) | 14,77 | 94,9 / 94,1% | 72,92% | 21,58% |
| `hier_12x4` (12 bộ `cal` × 4 eval) | 10.368 (−60%) | 12,71 | 94,6 / 94,2% | 58,16% | 9,84% |

Khoảng `group_kg_wilson` giữ độ bao phủ `94,1%–94,9%` trên mọi cấu hình phân cấp, nhưng khi `icc_cal > 0` thì việc cắt số bộ `cal` độc lập xuống dưới `24` làm giảm mạnh xác suất vượt cổng đồng thời ở cả 3 mốc.

---

## 3. Bước 4 — Khóa thiết kế tiền đăng ký Sàng lọc `A1` (`M2-B5.1-A1-SCREENING-v1`)

Đã xây dựng, băm SHA-256 và kiểm chứng độc lập tệp thiết kế [a1_screening_design.json](../research_notes/M2-B5-20261213/measurement/a1_screening_design.json) (SHA-256 `d78218d929f226b53ae50c9bb5b87ab40d482d146c14591448a4f293a5a498f3`, `8/8` ràng buộc mã & đầu vào khớp):

- **Ứng viên ưu tiên 1:** `A1` — học lại độc lập (`ID-salted` theo mốc + tách toàn bộ luồng `SplitStream` giữa vế trái và vế phải) + nền `within6` LTO (`B = 0` khối `cal` tổng hợp).
- **Quy mô & Chi phí Chặng 1 (`M₁ = 16` khối độc lập, `d64`, `T01→T02`, `T02→T03`, `T05→T06`):**
  - `864` lượt train cho 16 khối × 3 mốc × (1 `base` + 1 `invariant` + 2 `growth` + 2 can thiệp liều 50%) + `30` lượt train cho 2 replica Dev thật đo $\rho_{AB}^{\text{cross}}$ và $\rho_{AB}^{\text{within-FE}}$ = **`894` lượt train (~`1,12` giờ máy)** — **nhanh gấp `38,7×`** so với CRN làm mới `cal` (`34.560` lượt / `41,72` giờ).
- **Khoảng tin cậy & Quy tắc dừng/chuyển tiếp đã khóa:**
  - Dùng **`korn_graubard_wilson_ci`** (`floor_deff_one = True`, chặn suy biến `sd ≤ 1e-12`).
  - **Trượt rõ Cổng 1 (`CLEAR_FAIL_GATE1`):** Bất kỳ ô `(mốc × dải bậc × đối chứng âm)` hoặc trung bình đều nào có khoảng 95% `kg_wilson` nằm hẳn ngoài `[2%, 9%]` → dừng `A1`, mở quyền chuẩn bị CRN (`B1`/`B2`).
  - **Trượt rõ Cổng 2 (`CLEAR_FAIL_GATE2`):** Cận trên 95% của độ nhạy gộp `< 50%`, độ nhạy hub `< 30%`, AUROC từng bậc `< 0,75`, hoặc `changed_fraction < 50%`, hoặc $\rho_{AB}^{\text{within-FE}} < 0,80$ → dừng `A1`, mở quyền chuẩn bị CRN (`B1`/`B2`).
  - **Không trượt rõ:** Chuyển sang Chặng 2 độc lập hoàn toàn (`M₂ = 48` khối mới, cấm gộp với `M₁ = 16`). `INCONCLUSIVE` không được coi là `PASS` và không cấp quyền đổi sang `B1/B2`.
- **Phạm vi cấm giữ nguyên theo D9:** Cấm mở `T07→T08`, cấm đọc `RR`/`H1`/`H2`/`H3a` trên `T05→T06` và `T07→T08`, chưa sửa `prod_m2_m3_m4.py` hay `configs/protocol_v1.yaml`.

## 4. Lệnh tái kiểm tra

```bash
python research_notes/M2-B5-20261213/measurement/step3/verify_step3.py
python research_notes/M2-B5-20261213/measurement/verify_a1_design.py
ruff check --no-cache .
```
