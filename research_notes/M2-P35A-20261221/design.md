# P3.5a — Thiết kế đăng ký trước: Khả năng nhận diện cú sốc vs drift bằng nhiều đặc trưng trên một cặp đánh giá

> **Trạng thái:** Đăng ký trước khi thực thi (PRE-REGISTERED)
> **Ngày:** 2026-12-21
> **Phạm vi:** Mô phỏng tổng hợp độc lập (synthetic-only) trên GPU NVIDIA GeForce RTX 2050 (FP64 nghiêm ngặt).
> **Ràng buộc cứng:** 0 lần huấn luyện KG mới; không truy cập `T07` hoặc `data/locked_test/`; giữ nguyên `D6–D10`; `G3` chưa chứng nhận; ưu tiên `G2` cho Scope C.

## 1. Câu hỏi nghiên cứu

Khi chỉ quan sát **một cặp đánh giá duy nhất (`j = 6`)** trong mỗi khối hiệu chuẩn, việc kết hợp nhiều đặc trưng cắt ngang (tuyến tính và phi tuyến, kiểm định hoàn toàn ngoài mẫu trên các lần lặp độc lập) có vượt qua giới hạn phân biệt của từng đặc trưng đơn lẻ giữa **cú sốc nhiễu ở cặp đánh giá (`C0E1`, 0% drift)** và **drift dương thật (không xung)** hay không?

Đặc biệt, nghiên cứu tách bạch ba tình huống:
1. **Known-regime (`Pointwise`):** Biết trước cấu hình `(amp, pat, frac)` của drift.
2. **Unknown-regime (`Pooled_Unknown`):** Không biết trước cường độ, phân bố hay tỷ lệ drift.
3. **Cross-regime transfer (`Leave_Pattern_Out`, `Leave_Amp_Out`):** Huấn luyện trên một mẫu/biên độ và kiểm định trên mẫu/biên độ chưa từng thấy.

## 2. Thiết kế mô phỏng và khóa tham số

- **Seed chính:** `SEED = 20351256` (độc lập với P3.4b `20348256` và P3.3).
- **Seed kiểm chứng CPU/GPU:** `TEST_SEED = 20359001`.
- **Số lần lặp ghép cặp:** `REPS = 256` (`BATCH = 32`, `8` chunk), trên `8` ngữ cảnh ROLE48 × `48` khối/ngữ cảnh = `384` khối/lần lặp.
- **Chia tập huấn luyện / kiểm định nghiêm ngặt (zero leakage):**
  - **Train:** `reps 0..127` (`49,152` khối/điều kiện).
  - **Held-out Test:** `reps 128..255` (`49,152` khối/điều kiện).
  - Mọi phép chuẩn hóa trung bình/độ lệch chuẩn, chọn dấu đặc trưng tốt nhất, ước lượng tham số bộ phân loại và điểm mốc Nyström RBF chỉ được khớp trên `reps 0..127`.
- **Cỡ nhóm thực thể bậc cao:** `SIZES = (13, 23)` (thiết kế lồng nhau kế thừa từ `experiment.make_entity_batch`).
- **Cơ chế xung:** `none` (0), `local` (3), `interaction` (4), `global` (5).
- **Ma trận drift (82 cấu hình trên `none`):** `0%` null + `9` tỷ lệ (`0.05, 0.10, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60, 0.75`) × `3` biên độ (`0.10, 0.25, 0.40`) × `3` mẫu (`uniform, hub_only, low_only`).
- **Đối chứng hiệu chuẩn nền (`natural`, 0% drift):** Ghi nhận `EB_smyth` và `EB_adaptive` (`c_adaptive = min(Q50, Q25 + 0.6744897501960817)`) trên cả 4 cơ chế xung để giữ liên hệ trực tiếp với P3.4b.
- **Hồ sơ đầu vào được cấp phép:** `research_notes/M2-ROLE48-deep-20261220/mechanisms.csv` (SHA-256 `514a3ee680f0a13c918532f94d20957ce32d4b31f7a11ea54cb784e44dad5d64`).

## 3. 18 đặc trưng đơn cặp (từ `EB_smyth` `z_eval` và `log(sd_smy)`)

| Chỉ số | Tên | Công thức / Định nghĩa | Nhóm |
|---:|---|---|---|
| 0 | `z_med_all` | `Q50(z_eval)` | `F6_p34b` |
| 1 | `z_q25_all` | `Q25(z_eval)` | `F17_nocorr` |
| 2 | `z_q75_all` | `Q75(z_eval)` | `F17_nocorr` |
| 3 | `z_med_low` | `Q50(z_eval[b=0])` | `F6_p34b` |
| 4 | `z_med_mid` | `Q50(z_eval[b=1])` | `F17_nocorr` |
| 5 | `z_med_hub` | `Q50(z_eval[b=2])` | `F6_p34b` |
| 6 | `z_tail_low` | `mean(z_eval[b=0] > 2.0)` | `F6_p34b` |
| 7 | `z_tail_mid` | `mean(z_eval[b=1] > 2.0)` | `F17_nocorr` |
| 8 | `z_tail_hub` | `mean(z_eval[b=2] > 2.0)` | `F6_p34b` |
| 9 | `z_iqr_all` | `Q75(z_eval) - Q25(z_eval)` | `F17_nocorr` |
| 10 | `z_skew_bowley` | `(Q75 + Q25 - 2*Q50) / max(Q75 - Q25, 1e-12)` | `F17_nocorr` |
| 11 | `z_sd_all` | Độ lệch chuẩn tổng thể (`ddof=0`) của `z_eval` | `F17_nocorr` |
| 12 | `z_mean_all` | `mean(z_eval)` | `F17_nocorr` |
| 13 | `z_q90_all` | `Q90(z_eval)` | `F17_nocorr` |
| 14 | `z_q95_all` | `Q95(z_eval)` | `F17_nocorr` |
| 15 | `z_kurt_excess` | `mean(((z_eval - mean)/max(sd, 1e-12))^4) - 3.0` | `F17_nocorr` |
| 16 | `z_hub_minus_low` | `z_med_hub - z_med_low` | `F6_p34b` |
| 17 | `corr_z_logsd` | Tương quan Pearson giữa `z_eval` và `log(sd_smy)` | `F18_all` |

> **Lưu ý kiểm soát ngoại suy DGP:** `corr_z_logsd` có thể khai thác mối tương quan đặc thù của bộ sinh tổng hợp giữa độ lệch chuẩn `sd_smy` và cơ chế xung/drift. Vì vậy báo cáo bắt buộc tách riêng ba tập đặc trưng:
> - `F6_p34b`: `[0, 3, 5, 6, 8, 16]`
> - `F17_nocorr`: `0..16` (loại bỏ `corr_z_logsd`)
> - `F18_all`: `0..17`

## 4. Bộ phân loại tất định (thuần NumPy, không dùng thư viện ML hộp đen)

1. `BestSingle`: chọn đặc trưng đơn lẻ và dấu `±1` có AUROC cao nhất trên tập train.
2. `LogReg_L2`: hồi quy logistic chuẩn hóa L2 (`lambda = 1e-2`), giải bằng Newton-IRLS tất định.
3. `QDA_Reg`: phân tích biệt thức bậc hai có điều chuẩn (`0.95 * Sigma + 0.05 * I` trên dữ liệu đã chuẩn hóa z-score theo train).
4. `RBF_Kernel`: hồi quy logistic/ridge hạt nhân Nyström RBF (`256` điểm mốc chọn cách đều từ train, `gamma = 1/d`, `lambda = 1e-2`).

## 5. Chỉ tiêu đánh giá và quy tắc diễn giải

- Tính **AUROC ngoài mẫu (`reps 128..255`)**, **TPR tại FPR = 5%** và **MCSE ghép cặp** theo từng lần lặp độc lập.
- Đối với từng đặc trưng đơn lẻ, báo cáo cả `raw AUROC` (chỉ ra hiện tượng đảo chiều `< 0.5`) và `unsigned AUROC = max(auroc, 1 - auroc)`.
- So sánh trực tiếp:
  - `F6_p34b` vs `F17_nocorr` vs `F18_all`.
  - Tuyến tính (`LogReg_L2`) vs phi tuyến (`QDA_Reg`, `RBF_Kernel`).
  - Biết trước chế độ (`Pointwise`) vs không biết chế độ (`Pooled_Unknown`) vs chuyển miền (`Leave_Pattern_Out`, `Leave_Amp_Out`).
- **Quy tắc thận trọng:** Không kết luận "bất khả nhận diện lý thuyết". Chỉ gọi là giới hạn thực nghiệm của các đặc trưng và bộ phân loại đã khảo sát trên một cặp đánh giá (`j = 6`). Mọi trạng thái `VERIFIED` chỉ áp dụng trong phạm vi mô phỏng tổng hợp.

## 6. Yêu cầu kiểm chứng bắt buộc

1. Biên dịch NVRTC FP64 nghiêm ngặt: `--gpu-architecture=compute_86 --fmad=false --prec-div=true --prec-sqrt=true --ftz=false`.
2. Đảm bảo `<= 128` thanh ghi/thread, `33.33%` SM occupancy lý thuyết (`__launch_bounds__(256, 2)`), và thời gian launch an toàn TDR (`< 1.0s`).
3. Đối chiếu CPU/GPU (`reference.py`): `16` khối × `82` cấu hình × `18` đặc trưng (`atol <= 1e-11`, số nguyên khớp tuyệt đối).
4. Đối chiếu từng byte (`.tobytes()`) GPU–GPU giữa `batch=16` và `batch=32`, cũng như hai lần chạy lặp lại.
5. Kiểm chứng toàn bộ SHA-256 của đăng ký, file chunk raw và xuất `manifest.json` tương thích `configs/schemas/experiment_manifest.schema.yaml`.
