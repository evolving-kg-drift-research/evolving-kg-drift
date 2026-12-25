# P3.3 · Phân biệt cú sốc nhiễu ở cặp đánh giá với tín hiệu drift thật khi chỉ có một cặp đánh giá

Đăng ký Dev trước khi chạy, ngày 20/12/2026. Mô phỏng tổng hợp độc lập trên **NVIDIA GeForce RTX 2050** (`sm_86`, native CUDA C++ FP64 qua NVRTC `12.9`, cờ `--fmad=false --prec-div=true --prec-sqrt=true --ftz=false`, không dùng CuPy). Kế thừa cấu hình ROLE48 tổng hợp và bộ sinh của P3.1c/P3.2. Giữ nguyên **D6–D10**, **0** huấn luyện KG mới, không mở `data/locked_test/` hay `T07`, chưa chứng nhận **G3**.

---

## 1. Câu hỏi nghiên cứu

Sau P3.2 (đã dừng `EB_weight` vì tăng cờ âm và làm giảm ô đạt), bài toán cốt lõi còn lại là: **khi mỗi khối chỉ có một cặp đánh giá (`j = 6`) sau sáu cặp hiệu chuẩn (`j = 0..5`)**, liệu các bộ ước lượng định tâm cắt ngang (cross-sectional median centering) và các đặc trưng chẩn đoán cấp khối có thể phân biệt **cú sốc nhiễu ở cặp đánh giá** với **tín hiệu drift thật** hay không — và biên giới nhận diện (identifiability boundary) nằm ở đâu?

---

## 2. Thiết kế thực nghiệm đã khóa

- **Seed chủ:** `20336319`. Seed kiểm thử CPU/GPU: `20330001`.
- **Số lần lặp:** `128` lần lặp ghép cặp (`BATCH = 16`, 8 chunk cho mỗi cặp `scene × size` = 48 tệp `.npz`), 8 tổ hợp `T01/T02 × degree/random × A/B`, 48 khối/tổ hợp, cỡ nhóm bậc cao lồng nhau `13` trong `23` (`n0/n1 = 250/33` ở T01, `516/60` ở T02).
- **3 cơ chế xung (`SCENES`):** Kế thừa nguyên trạng P3.1c/P3.2 với phương sai riêng log-normal tĩnh $s_i = \exp(0.55 h_i - 0.55^2/2)$, $\rho_{\text{base}} = [0.20, 0.35, 0.70]$:
  1. `local` (`scene = 3`): xung cung `subgraph_radius` ($p = 0.08$, $\text{Beta}(1.5, 2.5)$, $p_{\text{eff}} = 0.03$).
  2. `interaction` (`scene = 4`): `subgraph_radius` + tương tác độ nhạy $\rho_i = \rho_{b_i} + 0.19\,(2\Phi(h_i) - 1)$.
  3. `global` (`scene = 5`): xung toàn nhóm ($p = 0.02$).
- **3 điều kiện xung (`ARMS`):**
  1. `C0E0`: không xung ở cả hiệu chuẩn và đánh giá.
  2. `C0E1`: không xung hiệu chuẩn, **ép xung tại cặp đánh giá `j = 6`**.
  3. `natural`: xung Bernoulli độc lập ở cả 7 cặp (`j = 0..6`), đối chiếu chính cho hiệu chuẩn D6.
- **4 bộ ước lượng (`METHODS`, không siêu tham số, FP64, LOO-6 Q95):**
  1. `EB_group`: đối chứng gộp phương sai theo nhóm bậc.
  2. `EB_smyth`: đối chứng chính Smyth (2004) thích nghi dữ liệu theo từng ID.
  3. `EB_med`: dùng cùng trung bình và độ lệch chuẩn dự báo của `EB_smyth`, nhưng định tâm phần dư chuẩn hóa của mỗi cặp $j$ bằng **trung vị cắt ngang toàn tập** $\tilde z_{ij} = z_{ij} - \text{median}_{k=1..N}(z_{kj})$. Phân vị Q95 lấy từ LOO-6 của $\tilde z_{ij}$.
  4. `EB_bmed`: định tâm phần dư chuẩn hóa của mỗi cặp $j$ bằng **trung vị cắt ngang trong từng nhóm bậc** $\tilde z^{(b)}_{ij} = z_{ij} - \text{median}_{k : b_k = b_i}(z_{kj})$. Phân vị Q95 lấy từ LOO-6 của $\tilde z^{(b)}_{ij}$.
- **5 kịch bản drift dương ($\Delta = +0.40$ cộng trước khi chặn biên `LOG_U`, chọn thực thể xác định bằng khóa Philox duy nhất $u_i + i\cdot 10^{-15}$):**
  1. `null`: $k_b = 0$.
  2. `drift_10pct`: $k_0 = \text{round}(0.10 n_0), k_1 = \text{round}(0.10 n_1), k_2 = \max(2, \text{round}(0.10 n_2))$.
  3. `drift_25pct`: $k_b = \text{round}(0.25 n_b)$.
  4. `drift_50pct`: $k_b = \text{round}(0.50 n_b)$.
  5. `drift_hub_only`: $k_0 = 0, k_1 = 0, k_2 = \text{round}(0.50 n_2)$.
- **Quy tắc chống rò rỉ:** Với `EB_med` và `EB_bmed`, trung vị cắt ngang luôn được tính lại trên **chính vector đánh giá đã cộng drift** $y^{(\text{drift})}_{i,6}$, tuyệt đối không dùng lại trung vị của bản `null`.

---

## 3. Chỉ tiêu và kiểm chứng

- **Cấp thực thể (221.184 quyết định ô Wilson 95%):** `128 × 3 cơ chế × 3 điều kiện × 2 cỡ nhóm × 4 phương pháp × 24 ô`. Kiểm tra `all_ok`, `any_fail`, `inside`, `invalid`, `MSE` hai nửa trên hub (`null`). Trên `DRIFTS 1..4`: `tpr`, `fpr`, `youden = tpr − fpr`, và `auroc_loc` (Mann–Whitney định vị thực thể có drift trong từng khối).
- **Cấp khối — khả năng phân biệt xung với drift từ một cặp đánh giá:** Từ phần dư `EB_smyth` $z_{i,6}$ không rò rỉ, ghi 6 đặc trưng `z_med_all`, `z_med_low`, `z_med_hub`, `z_tail_low` (tỷ lệ $z > 2$ ở bậc 0–2), `z_tail_hub` (tỷ lệ $z > 2$ ở bậc ≥6) và `z_hub_minus_low` (`z_med_hub − z_med_low`). Tính AUROC cấp khối ghép cặp theo 128 lần lặp phân tách `C0E1 + null` với từng kịch bản `C0E0 + {null, drift_10pct, drift_25pct, drift_50pct, drift_hub_only}`.
- **Kiểm chứng bắt buộc:** `reference.py` khớp CPU/GPU trên ≥60 khối thử trước khi đăng ký; `verify.py` xác minh lại toàn bộ SHA-256 đầu vào/PTX/chunk, tái mô phỏng đối chứng trên CPU ≥36 khối từ dữ liệu gốc, đối chiếu 221.184 quyết định Wilson bằng hai cách, và xuất `trials.csv`, `summary.csv`, `effects.csv`, `block_discrim.csv`, `manifest.json`.
