# P3.5a — Báo cáo khoa học: Nhận diện cú sốc vs drift bằng nhiều đặc trưng trên một cặp đánh giá

> **Trạng thái kiểm chứng:** `VERIFIED` **chỉ trong phạm vi mô phỏng tổng hợp độc lập** (RTX 2050, FP64 nghiêm ngặt).
> **Ngày hoàn tất:** 21/12/2026 (UTC+7)
> **Đăng ký SHA-256:** `bc267009cb5d4af7f7c7f1d938aed12a1308ac13783551c26c6b67fa0ddb3de8`
> **Ràng buộc cứng:** **0** lần huấn luyện KG mới · **Không** truy cập `T07` hoặc `data/locked_test/` · **Giữ nguyên** `D6–D10` · **Chưa** chứng nhận `G3` · Ưu tiên `G2` cho Scope C.

---

## 1. Tóm tắt kết quả chính

**Trong bộ sinh tổng hợp hiện tại, kết hợp các đặc trưng *hình dạng phân phối* (`F17_nocorr`) trên duy nhất một cặp đánh giá (`j = 6`) vượt xa giới hạn của sáu đặc trưng vị trí/đuôi (`F6_p34b`) từ P3.4b.**

- Tại vùng từng được ghi nhận suy giảm mạnh ở P3.4b (`local`, `uniform`, `Δ = 0,40`, tỷ lệ drift `40%`, `23` hub):
  - **`F6_p34b` (`BestSingle` = `z_hub_minus_low`):** `AUROC = 0,7119` (`TPR@5%FPR = 0,105`).
  - **`F6_p34b` (phi tuyến `RBF_Kernel`):** nâng lên `0,9376` (`TPR@5%FPR = 0,593`).
  - **`F17_nocorr` (`BestSingle` = `z_kurt_excess`):** đạt `0,9947` (`raw = 0,0053`, đảo chiều rất rõ) với `TPR@5%FPR = 0,979`.
  - **`F17_nocorr` (`RBF_Kernel`):** đạt **`0,9998`** (`TPR@5%FPR = 1,000`).
- **Đặc trưng nhạy cảm với mô hình tổng hợp (`corr_z_logsd`) KHÔNG phải nguyên nhân chính:** tại cùng kịch bản trên, `corr_z_logsd` chỉ đạt `AUROC = 0,5394`, và chênh lệch giữa `F17_nocorr` và `F18_all` chỉ khoảng `0,0001–0,0014` AUROC.
- **Khả năng tổng quát hóa trong cùng DGP vẫn cao:**
  - `Pooled_Unknown` (`81` cấu hình drift trộn đều, `23` hub): `F17_nocorr` đạt `0,9931–0,9964` (`local`), `0,9941–0,9977` (`interaction`), `1,0000` (`global`).
  - `Leave_Pattern_Out` (`local`, `23` hub): `F17_nocorr` đạt `0,9765–0,9933` (`hub_only`) và `0,9463–0,9949` (`low_only`).
  - `Leave_Amp_Out` (`local`, `23` hub): `F17_nocorr` đạt `0,9969–0,9976` (`Δ = 0,10`) và `0,9797–0,9968` (`Δ = 0,25`).

> **Cảnh báo khoa học bắt buộc:** Kết quả `z_kurt_excess` rất cao (`0,9947`) phản ánh **tính chất đặc thù của bộ sinh cú sốc tổng hợp** (xung `C0E1` Bernoulli thưa `p_marg = 0,03` tạo gai cực trị nhọn, kurtosis dư dương rất lớn; trong khi drift lan rộng `40%` làm phẳng/hai đỉnh phân phối). Do đó, báo cáo này **chỉ xác lập giới hạn thực nghiệm của các đặc trưng và bộ phân loại đã khảo sát trên một cặp đánh giá trong mô phỏng tổng hợp**, **không** chứng minh rằng cú sốc tái huấn luyện trên KG thật luôn phân tách được ở mức `AUROC = 0,995`.

---

## 2. Quy mô thực nghiệm và kiểm chứng

| Hạng mục | Kết quả |
|---|---:|
| GPU | NVIDIA GeForce RTX 2050 (`sm_86`, CUDA FP64) |
| Seed chính / kiểm chứng | `20351256` / `20359001` |
| Lần lặp ghép cặp | `256` (Train `0..127`: `49.152` khối; Test `128..255`: `49.152` khối) |
| Thời gian sinh dữ liệu GPU (`run.py`) | `976,07s` (~16,3 phút) |
| VRAM đỉnh | `1.042,07 MB` |
| Thanh ghi / SM occupancy (`p35a_gen_cal`) | `126 regs`, `35.048 B` shared, `56 B` local, `33,3%` occ |
| Thanh ghi / SM occupancy (`p35a_eval_amp_feats`) | `123 regs`, `10.240 B` shared, `40 B` local, `33,3%` occ |
| Thời gian launch tối đa (`g=7, size=23, batch=32`) | `cal = 0,618s`, `amp = 0,852s` (an toàn TDR `< 1,0s`) |
| Đối chiếu CPU/GPU (`reference.py`) | `16/16` khối × `82` cấu hình × `18` đặc trưng (`max_f0 = 1,24e-14`, `max_fa = 2,13e-14`) |
| Đối chiếu byte GPU–GPU (`.tobytes()`) | Khớp tuyệt đối (lặp lại & `batch=16` vs `32`) |
| Kiểm chứng SHA-256 raw chunk | `44/44` khớp |
| Tái mô phỏng kiểm chứng điểm (`analyze.py`) | `16/16` khối khớp (`max_err = 1,18e-07`, giới hạn lưu trữ `float32`) |
| Quyết định Wilson 95% (`calibration_ref.csv`) | **`98.304`** |
| Kiểm chứng `GpuRbfSession` FP64 vs CPU | `max_abs_diff = 5,35e-12` (`<= 1e-11`, `0,048s` trên `4096×18`) |
| Thời gian phân tích (`analyze.py`) | `1.701,43s` (3 CPU worker + GPU RBF song song, `5` artifact) |

---

## 3. Kết quả đặc trưng đơn lẻ (`local`, `23` hub, `uniform`, `Δ = 0,40`, `frac = 0,40`)

| Đặc trưng | `raw AUROC` | `unsigned AUROC` | Nhận xét |
|---|---:|---:|---|
| `z_kurt_excess` | `0,0053` | **`0,9947`** | Đảo chiều cực mạnh (xung gai nhọn vs drift hai đỉnh/phẳng) |
| `z_skew_bowley` | `0,8148` | `0,8148` | Phân biệt độ lệch phân phối tốt |
| `z_sd_all` | `0,2382` | `0,7618` | Độ phân tán tổng thể đảo chiều |
| `z_hub_minus_low` | `0,2881` | `0,7119` | Tốt nhất trong `F6_p34b` (khớp P3.4b `0,713`) |
| `z_q95_all` | `0,3156` | `0,6844` | Đuôi phải đảo chiều |
| `z_iqr_all` | `0,6411` | `0,6411` | Độ trải giữa |
| `z_med_hub` | `0,3702` | `0,6298` | Khớp P3.4b (`0,632`) |
| `corr_z_logsd` | `0,5394` | `0,5394` | Yếu; không gây rò rỉ quyết định ở vùng này |
| `z_med_all` | `0,4819` | `0,5181` | Gần ngẫu nhiên |
| `z_med_low` | `0,4979` | `0,5021` | Gần ngẫu nhiên |

---

## 4. Kết quả đa đặc trưng theo từng chế độ (`Pointwise`, ngoài mẫu `reps 128..255`)

### 4.1. `local`, `23` hub, `uniform`, `Δ = 0,40`

| Tỷ lệ drift | Nhóm đặc trưng | `BestSingle` | `LogReg_L2` | `QDA_Reg` | `RBF_Kernel` |
|---:|---|---:|---:|---:|---:|
| `10%` | `F6_p34b` | `0,8791` (`0,171`) | `0,8979` (`0,185`) | `0,9401` (`0,605`) | `0,9648` (`0,708`) |
| `10%` | `F17_nocorr` | `0,9603` (`0,693`) | `0,9902` (`0,958`) | `0,9864` (`0,946`) | `0,9957` (`0,988`) |
| `10%` | `F18_all` | `0,9603` (`0,693`) | `0,9908` (`0,962`) | `0,9865` (`0,950`) | `0,9965` (`0,991`) |
| `25%` | `F6_p34b` | `0,7425` (`0,080`) | `0,7770` (`0,261`) | `0,8782` (`0,404`) | `0,9298` (`0,548`) |
| `25%` | `F17_nocorr` | `0,9486` (`0,688`) | `0,9968` (`0,988`) | `0,9962` (`0,984`) | `0,9991` (`0,997`) |
| `25%` | `F18_all` | `0,9486` (`0,688`) | `0,9977` (`0,992`) | `0,9969` (`0,987`) | `0,9995` (`0,999`) |
| `40%` | `F6_p34b` | `0,7119` (`0,105`) | `0,8853` (`0,332`) | `0,9087` (`0,493`) | `0,9376` (`0,593`) |
| `40%` | `F17_nocorr` | `0,9947` (`0,979`) | `0,9993` (`0,998`) | `0,9990` (`0,997`) | `0,9998` (`1,000`) |
| `40%` | `F18_all` | `0,9947` (`0,979`) | `0,9997` (`1,000`) | `0,9993` (`0,998`) | `0,9999` (`1,000`) |
| `50%` | `F6_p34b` | `0,6811` (`0,053`) | `0,8469` (`0,263`) | `0,8889` (`0,503`) | `0,9443` (`0,714`) |
| `50%` | `F17_nocorr` | `0,9972` (`0,989`) | `0,9996` (`0,999`) | `0,9994` (`0,998`) | `0,9999` (`1,000`) |
| `50%` | `F18_all` | `0,9972` (`0,989`) | `0,9999` (`1,000`) | `0,9997` (`0,999`) | `1,0000` (`1,000`) |
| `75%` | `F6_p34b` | `0,9081` (`0,471`) | `0,9925` (`0,985`) | `0,9932` (`0,980`) | `0,9987` (`0,999`) |
| `75%` | `F17_nocorr` | `0,9789` (`0,883`) | `1,0000` (`1,000`) | `0,9998` (`0,999`) | `1,0000` (`1,000`) |
| `75%` | `F18_all` | `0,9789` (`0,883`) | `1,0000` (`1,000`) | `0,9999` (`1,000`) | `1,0000` (`1,000`) |

*Trong ngoặc là `TPR@5%FPR` ngoài mẫu.*

### 4.2. `interaction`, `23` hub, `uniform`, `Δ = 0,40`, `frac = 0,40`

| Nhóm đặc trưng | `BestSingle` | `LogReg_L2` | `QDA_Reg` | `RBF_Kernel` |
|---|---:|---:|---:|---:|
| `F6_p34b` | `0,7356 ± 0,0013` (`0,121`) | `0,9057 ± 0,0017` (`0,361`) | `0,9120 ± 0,0013` (`0,461`) | `0,9415 ± 0,0010` (`0,611`) |
| `F17_nocorr` | `0,9969 ± 0,0001` (`0,987`) | `0,9998 ± 0,0000` (`1,000`) | `0,9998 ± 0,0000` (`1,000`) | `1,0000 ± 0,0000` (`1,000`) |
| `F18_all` | `0,9969 ± 0,0001` (`0,987`) | `1,0000 ± 0,0000` (`1,000`) | `0,9999 ± 0,0000` (`1,000`) | `1,0000 ± 0,0000` (`1,000`) |

---

## 5. Tổng quát hóa không biết chế độ (`Pooled_Unknown`) và chuyển miền (`Transfer`)

### 5.1. `Pooled_Unknown` (`23` hub, `pooled_all81`)

| Cơ chế | Nhóm đặc trưng | `BestSingle` | `LogReg_L2` | `QDA_Reg` | `RBF_Kernel` |
|---|---|---:|---:|---:|---:|
| `local` | `F6_p34b` | `0,8395` (`0,515`) | `0,8906` (`0,593`) | `0,9294` (`0,746`) | `0,9700` (`0,892`) |
| `local` | `F17_nocorr` | `0,9585` (`0,783`) | `0,9931` (`0,980`) | `0,9867` (`0,949`) | `0,9964` (`0,994`) |
| `local` | `F18_all` | `0,9585` (`0,783`) | `0,9945` (`0,985`) | `0,9890` (`0,960`) | `0,9968` (`0,996`) |
| `interaction` | `F6_p34b` | `0,8400` (`0,519`) | `0,8990` (`0,601`) | `0,9400` (`0,763`) | `0,9730` (`0,902`) |
| `interaction` | `F17_nocorr` | `0,9711` (`0,819`) | `0,9962` (`0,995`) | `0,9941` (`0,989`) | `0,9977` (`0,999`) |
| `interaction` | `F18_all` | `0,9711` (`0,819`) | `0,9974` (`0,998`) | `0,9953` (`0,994`) | `0,9980` (`1,000`) |
| `global` | `F6_p34b` | `0,9999` (`1,000`) | `1,0000` (`1,000`) | `1,0000` (`1,000`) | `1,0000` (`1,000`) |
| `global` | `F17_nocorr` | `1,0000` (`1,000`) | `1,0000` (`1,000`) | `1,0000` (`1,000`) | `1,0000` (`1,000`) |
| `global` | `F18_all` | `1,0000` (`1,000`) | `1,0000` (`1,000`) | `1,0000` (`1,000`) | `1,0000` (`1,000`) |

### 5.2. Chuyển miền (`local`, `23` hub)

| Tác vụ | Tập test | Nhóm đặc trưng | `BestSingle` | `LogReg_L2` | `QDA_Reg` | `RBF_Kernel` |
|---|---|---|---:|---:|---:|---:|
| `Leave_Pattern_Out` | `hub_only` | `F6_p34b` | `0,7891` | `0,7432` | `0,7877` | `0,8524` |
| `Leave_Pattern_Out` | `hub_only` | `F17_nocorr` | `0,9933` | `0,9773` | `0,9470` | `0,9765` |
| `Leave_Pattern_Out` | `hub_only` | `F18_all` | `0,9933` | `0,9843` | `0,9520` | `0,9808` |
| `Leave_Pattern_Out` | `low_only` | `F6_p34b` | `0,9461` | `0,9362` | `0,8452` | `0,9390` |
| `Leave_Pattern_Out` | `low_only` | `F17_nocorr` | `0,9463` | `0,9949` | `0,9698` | `0,9879` |
| `Leave_Pattern_Out` | `low_only` | `F18_all` | `0,9463` | `0,9945` | `0,9699` | `0,9882` |
| `Leave_Amp_Out` | `amp_010` | `F6_p34b` | `0,9278` | `0,9497` | `0,9706` | `0,9948` |
| `Leave_Amp_Out` | `amp_010` | `F17_nocorr` | `0,9974` | `0,9969` | `0,9976` | `0,9974` |
| `Leave_Amp_Out` | `amp_010` | `F18_all` | `0,9974` | `0,9962` | `0,9971` | `0,9974` |
| `Leave_Amp_Out` | `amp_025` | `F6_p34b` | `0,8477` | `0,9082` | `0,9406` | `0,9741` |
| `Leave_Amp_Out` | `amp_025` | `F17_nocorr` | `0,9797` | `0,9952` | `0,9953` | `0,9968` |
| `Leave_Amp_Out` | `amp_025` | `F18_all` | `0,9797` | `0,9956` | `0,9959` | `0,9972` |

---

## 6. Đối chứng hiệu chuẩn nền (`calibration_ref.csv`, `23` hub)

| Cơ chế | Phương pháp | `all_ok / 256` | `any_fail / 256` | `inside_mean / 24` | `hub_fpr` | `hub_mse_pp2` |
|---|---|---:|---:|---:|---:|---:|
| `none` | `EB_smyth` | `0` | `0` | `14,12` | `0,0593` | `0,8814` |
| `none` | `EB_adaptive` | `0` | `17` | `17,23` | `0,0282` | `4,7736` |
| `local` | `EB_smyth` | `0` | `0` | `11,13` | `0,0597` | `0,9505` |
| `local` | `EB_adaptive` | `1` | `0` | `16,35` | `0,0515` | `0,0339` |
| `interaction` | `EB_smyth` | `0` | `1` | `11,64` | `0,0607` | `1,1394` |
| `interaction` | `EB_adaptive` | `0` | `1` | `16,06` | `0,0508` | `0,0031` |
| `global` | `EB_smyth` | `0` | `2` | `9,28` | `0,0638` | `1,9058` |
| `global` | `EB_adaptive` | `0` | `0` | `17,95` | `0,0532` | `0,1165` |

Kết quả này nhất quán chặt chẽ với P3.4b: `EB_adaptive` cải thiện rõ MSE và số ô đạt khi có xung, nhưng trượt dưới (`17/256`) khi không có xung (`none`).

---

## 7. Ý nghĩa đối với P3.5b và Scope C

1. **Đừng vội tin vào `kurtosis` trước khi kiểm tra độ bền:** Ở P3.5a, `z_kurt_excess` thắng tuyệt đối vì xung `C0E1` trong mô phỏng hiện tại là các gai Bernoulli rất thưa (`p_marg = 0,03`). Trước khi dùng bộ phát hiện hình dạng này trên KG thật, cần kiểm tra **cú sốc ít nhọn hơn / biên độ phân tầng / nặng đuôi kiểu Student-t** hoặc **kiểm tra trực tiếp trên nhiều cặp đánh giá độc lập (`P3.5b`)**.
2. **Mối liên hệ với `F6_p34b`:** Ngay cả khi bỏ hoàn toàn `kurtosis/skewness/SD`, bộ phân loại phi tuyến (`RBF_Kernel`) trên `F6_p34b` vẫn cải thiện mạnh so với đặc trưng đơn lẻ (`0,7119 → 0,9376` ở `40%`; `0,6811 → 0,9443` ở `50%`).
3. **Ưu tiên Scope C:** Không mở rộng huấn luyện KG mới. Giữ nguyên `D6–D10`, `G3` chưa chứng nhận, và ưu tiên hoàn tất chấm kép/phân xử `G2`.

---

## 8. Hồ sơ kiểm chứng và artifact

- Thiết kế đăng ký trước: [design.md](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/research_notes/M2-P35A-20261221/design.md)
- CUDA FP64: [p35a.cu](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/research_notes/M2-P35A-20261221/p35a.cu)
- Runner: [run.py](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/research_notes/M2-P35A-20261221/run.py)
- Kiểm chứng CPU/GPU: [reference.py](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/research_notes/M2-P35A-20261221/reference.py)
- Mã phân loại đóng băng: [classify.py](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/research_notes/M2-P35A-20261221/classify.py)
- Mã phân tích tăng tốc FP64 GPU/CPU: [analyze.py](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/research_notes/M2-P35A-20261221/analyze.py)
- Đăng ký SHA-256: [registration.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/reports/figures_c/p35a_20261221/registration.json)
- Manifest & kết quả: [manifest.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/reports/figures_c/p35a_20261221/analysis/manifest.json) · [calibration_ref.csv](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/reports/figures_c/p35a_20261221/analysis/calibration_ref.csv) · [single_feature_auroc.csv](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/reports/figures_c/p35a_20261221/analysis/single_feature_auroc.csv) · [pointwise_auroc.csv](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/reports/figures_c/p35a_20261221/analysis/pointwise_auroc.csv) · [composite_auroc.csv](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/reports/figures_c/p35a_20261221/analysis/composite_auroc.csv) · [transfer_auroc.csv](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/reports/figures_c/p35a_20261221/analysis/transfer_auroc.csv)
