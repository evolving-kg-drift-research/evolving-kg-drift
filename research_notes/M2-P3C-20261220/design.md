# P3c · Thiết kế đăng ký trước khi chạy (mô phỏng độc lập tăng tốc GPU RTX 2050)

Seed chủ: `20314863` (tách nhánh, lần lặp, tổ hợp và phương án). Dùng thống kê tổng hợp ROLE48 từ `research_notes/M2-ROLE48-deep-20261220/mechanisms.csv` (SHA-256 `514a3ee680f0a13c918532f94d20957ce32d4b31f7a11ea54cb784e44dad5d64`) qua `M2-HIER48-20261220/study.py`. Giữ nguyên trật tự 8 tổ hợp `T01/T02 × degree/random × A/B`, 48 khối, 6 cặp hiệu chuẩn (`j = 0..5`) và 1 cặp đánh giá (`j = 6`), ID cố định qua toàn bộ 48 khối. Cỡ nhóm `N = [250, 33, 13]` ở T01 (296 ID) và `[516, 60, 23]` ở T02 (599 ID). Quy tắc âm áp dụng từng ô bậc gốc (24 ô mỗi lần lặp), cờ khi vượt nghiêm ngặt `Q95` (`test > q95`). Khoảng tin cậy Wilson 95% kiểu Korn-Graubard điều chỉnh theo 48 khối, dải đích `[2%, 9%]`, thiếu phương sai ghi chưa kết luận. Không thay đổi D6–D10, không huấn luyện KG mới, không đọc `data/locked_test/` hay `T07`, không loại lần lặp hoặc chỉnh cấu hình sau khi xem kết quả.

Tăng tốc tính toán trên NVIDIA GeForce RTX 2050 (`compute_86`, 4 GB VRAM) bằng native CUDA C++ qua NVRTC với cờ FP64 nghiêm ngặt (`--gpu-architecture=compute_86 --fmad=false --prec-div=true --prec-sqrt=true --ftz=false`), PRNG counter-based Philox4x32-10 khớp từng bit với CPU NumPy, và parallel bitonic sort trong shared memory (32 KB) để chọn chính xác phân vị LOO-6 `rank = ceil(0.95 * (M + 1)) - 1`. Không sử dụng CuPy.

---

## 1. P3.0c · Mô phỏng cú sốc lan truyền cục bộ (`2.048` lần lặp ghép cặp × 8 cơ chế)

Mô hình tổng quát bảo toàn chính xác phương sai biên $v_i$ cho từng thực thể:
$$Y_{ibj} = \mu(d_i) + u_i + a_b + \sqrt{v_i \rho_i}\left(\sqrt{0.2}\,c^{\text{bg}}_{bj} + \sqrt{0.8}\,Z_{ibj}\right) + \sqrt{v_i(1-\rho_i)}\,\varepsilon_{ibj}$$
trong đó $\rho_{\text{base}} = [0.20, 0.35, 0.70]$ theo 3 nhóm bậc, $a_b \sim \mathcal{N}(0, 0.1 v_0)$, $c^{\text{bg}}_{bj}, \varepsilon_{ibj} \stackrel{\text{i.i.d.}}{\sim} \mathcal{N}(0,1)$, chặn biên $[L, U] = \ln([10^{-6}, 2 + 10^{-6}])$. Mỗi cơ chế chuẩn hóa $Z_{ibj} = (R_{ibj} - \mathbb{E}[R]) / \sqrt{\text{Var}(R)}$ về đúng kỳ vọng 0 và phương sai 1 theo công thức giải tích trước khi chạy:

1. `global_p02` (đối chứng P3.0b): $R_{ibj} = S_{bj} \sim \text{Bern}(0.02)$, $M \equiv 1$.
2. `bernoulli_cov75`: $S_{bj} \sim \text{Bern}(0.04)$, $M_{ibj} \sim \text{Bern}(0.75)$ độc lập $\Rightarrow p_{\text{eff}} = 0.03$.
3. `community_indep`: 4 cộng đồng ẩn cố định ($k_i = i \bmod 4$ trong từng nhóm bậc), mỗi cộng đồng chịu xung độc lập $S_{bj,k} \sim \text{Bern}(0.04) \Rightarrow p_{\text{eff}} = 0.04$.
4. `subgraph_radius`: Vị trí vòng tròn ẩn cố định $\theta_i \sim \text{Unif}[0,1)$; sự kiện xung $E_{bj} \sim \text{Bern}(0.08)$ tại tâm $\phi_{bj} \sim \text{Unif}[0,1)$ với độ dài cung $q_{bj} \sim \text{Beta}(1.5, 2.5)$ (sinh từ $G_1/(G_1+G_2)$); $M_{ibj} = \mathbb{I}[\Delta_{\text{circ}}(\theta_i, \phi_{bj}) \le q_{bj}/2] \Rightarrow p_{\text{eff}} = 0.08 \times 0.375 = 0.03$.
5. `graded_magnitude`: $E_{bj} \sim \text{Bern}(0.10)$, biên độ $A_{bj} \sim \text{Exp}(1)$, bao phủ độc lập $M_{ibj} \sim \text{Bern}(0.75)$, $R_{ibj} = E_{bj} M_{ibj} A_{bj} \Rightarrow \mathbb{E}[R] = 0.075, \text{Var}(R) = 0.144375$.
6. `distance_decay`: Vị trí ẩn $\theta_i \sim \text{Unif}[0,1)$, sự kiện $E_{bj} \sim \text{Bern}(0.08)$ tại $\phi_{bj} \sim \text{Unif}[0,1)$, suy giảm liên tục $M_{ibj} = \exp(-\Delta_{\text{circ}} / 0.12)$ với $\mathbb{E}[M] = 0.24(1 - e^{-0.5/0.12}), \mathbb{E}[M^2] = 0.12(1 - e^{-1/0.12})$.
7. `hetero_local`: Cùng cú sốc $Z_{ibj}$ với `graded_magnitude`, bổ sung độ nhạy cố định theo ID $\rho_i = \rho_{b_i} + 0.19\,(2\Phi(h_i) - 1)$ (giữ kỳ vọng 0 và bảo toàn tổng phương sai $v_i$).
8. `two_regime`: Hỗn hợp xung rộng hiếm ($p_1 = 0.025, q_1 = 0.75 \Rightarrow p_{\text{eff},1} = 0.01875$, chuẩn hóa $Z^{(1)}$) và xung cục bộ thường xuyên ($p_2 = 0.12, q_2 = 0.25 \Rightarrow p_{\text{eff},2} = 0.03$, chuẩn hóa $Z^{(2)}$): $Z_{ibj} = \sqrt{0.6}\,Z^{(1)}_{ibj} + \sqrt{0.4}\,Z^{(2)}_{ibj}$.

Tất cả dùng bộ hiệu chuẩn `EB_orig` LOO-6 (393.216 quyết định ô). Đối chiếu với dấu vân tay thực tế của ROLE48 (`g=4`, T02 degree A: `T01A=2`, `T02A=90`, `T02B=6`, `active_T02A=15`, `active_T02B=5`, `max_T02A=18`, `top5_hi_T02A=66`, `hi_in_top5_lo_T02A=64`, `corr_lo_hi_T02A=0.905`). Chỉ tiêu đăng ký: `two`, `target`, `exact`, `gap`, `joint`, `triple`, `focus`, `sparse`, `no_sweep` (`max_T02A <= 20`), `corr80` (`corr_lo_hi_T02A >= 0.80`), `combined`, `full_footprint` (`combined & no_sweep & corr80`), cùng các biến liên tục `T01A`, `T02A`, `T02B`, `active_T02A`, `active_T02B`, `max_T02A`, `top5_hi_T02A`, `hi_in_top5_lo_T02A`, `corr_lo_hi_T02A`, `clip`.

---

## 2. P3.1c · Độ bền và khả năng phát hiện tín hiệu dương của hiệu chuẩn theo ID (`256` lần lặp ghép cặp × 6 kịch bản × 6 phương pháp × 2 cỡ nhóm lồng nhau)

Cỡ nhóm bậc cao lồng nhau: `13` và `23` (13 ID đầu giữ nguyên toàn bộ đặc trưng, phương sai và cờ `oracle` khi mở rộng lên 23 ID). Tổng 442.368 quyết định ô.

### 6 kịch bản kiểm tra sức chịu đựng ($\mathbb{E}[s_{ibj}] = 1$)
1. `binary_static`: Gaussian ($\rho = 0.35$), phương sai cố định theo ID $s_i \in \{0.5, 1.5\}$ xác suất đều (kết nối P3.1b).
2. `continuous_static`: Gaussian ($\rho = 0.35$), phương sai liên tục log-normal $s_i = \exp(0.55 h_i - 0.55^2/2)$ ($\text{SD} \approx 0.60$).
3. `time_varying_drift`: Gaussian ($\rho = 0.35$), phương sai biến đổi theo thời gian qua chuỗi AR(1) theo khối ($\phi = 0.70$) cho pha hiệu chuẩn $\eta_{i,b,\text{cal}}$ và trôi nội khối sang pha đánh giá $\eta_{i,b,\text{eval}} = 0.60\,\eta_{i,b,\text{cal}} + 0.80\,\zeta_{i,b}$; $s = \exp(0.55\eta - 0.55^2/2)$. Ghi chú: do khối 23 và 24 liền kề trong AR(1), phân tích hậu kiểm báo cả sai số bình phương hai nửa chuẩn (`0..23 vs 24..47`) lẫn hai nửa tách đệm (`0..19 vs 28..47`).
4. `cont_plus_local_shock`: `continuous_static` + xung cục bộ `subgraph_radius` ($p = 0.08$, $\text{Beta}(1.5, 2.5)$, $\rho_{\text{base}} = [0.20, 0.35, 0.70]$).
5. `id_shock_interaction`: `continuous_static` + xung cục bộ `subgraph_radius` có tương tác dương giữa phương sai ID và độ nhạy xung $\rho_i = \rho_{b_i} + 0.19\,(2\Phi(h_i) - 1)$.
6. `global_pulse_stress`: `continuous_static` + xung toàn nhóm hiếm `global_p02` ($p = 0.02$, $\rho_{\text{base}} = [0.20, 0.35, 0.70]$).

### 6 phương pháp hiệu chuẩn (LOO-6 empirical Q95 trừ `oracle`)
1. `EB_orig`: Phương sai gộp toàn tập (đối chứng D6).
2. `EB_group`: Phương sai gộp riêng trong từng nhóm bậc ($d_0 = \infty$).
3. `EB_shrink10`: Empirical Bayes co phương sai ID về phương sai nhóm bậc với bậc tự do tiên nghiệm cố định $d_0 = 10$ (trọng số riêng $5/15$ khi dự báo, $4/14$ khi loại cặp).
4. `EB_shrink5`: Co mạnh hơn với $d_0 = 5$ (trọng số riêng $5/10$ khi dự báo, $4/9$ khi loại cặp).
5. `EB_smyth`: Empirical Bayes Smyth (2004) thích nghi dữ liệu — ước lượng $\hat d_0$ toàn cục từ độ phân tán vượt trội của $\ln(s_i^2 / \hat V_{b_i}) - \psi(\frac{k-1}{2}) + \ln(\frac{k-1}{2})$ qua giải phương trình đơn điệu $\psi_1(d_0/2) = \text{excess}$ (tự động quy về `EB_group` nếu `excess <= 1e-9`), sau đó co $s_i^2$ về $\hat V_{b_i}$ theo $\hat d_0$.
6. `oracle`: Tham chiếu chẩn đoán biết $\mu_i$, $a_b$ và $\sqrt{v_i s_{i,b,\text{eval}}}$ thật, không biết cú sốc cặp mới. Không thể triển khai thực tế.

### Chỉ tiêu âm và dương
- **Null ($\Delta = 0$):** `any_fail`, `all_ok`, `inside`, `hub_fail`, `hub_rate`, sai số bình phương theo ID hai nửa độc lập (điểm % bình phương, không cắt âm), tỷ lệ theo nửa phương sai (`low_var_rate`, `high_var_rate`), tứ phân vị (`q1..q4`), `top_id_share`, `flagged_id_frac`, và tách trạng thái nhiễm xung (`cal_shocked_eval_clean`, `cal_clean_eval_clean`, `eval_shocked`).
- **Tín hiệu dương ($\Delta \in \{0.25, 0.40\}$ cộng vào cặp đánh giá trước khi chặn biên `U`):** `sens_pooled`, `sens_hub`, `sens_low`, `sens_high`, `auroc_hub` (Mann-Whitney chính xác theo khối), và chênh lệch Youden `sens_hub - hub_rate`.
