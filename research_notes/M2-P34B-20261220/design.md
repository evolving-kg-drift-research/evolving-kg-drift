# P3.4b · Giới hạn nhận diện và khả năng chống tự triệt tiêu tín hiệu drift của hiệu chuẩn thích nghi

Đăng ký Dev trước khi chạy, ngày 21/12/2026. **Phương án C — `256` lần lặp ghép cặp toàn ma trận** trên **NVIDIA GeForce RTX 2050** (`sm_86`, native CUDA C++ FP64 qua NVRTC `12.9`, kế thừa `V2_ranksum_regcap` với `__launch_bounds__(256, 2)`, cờ `--fmad=false --prec-div=true --prec-sqrt=true --ftz=false`, không dùng CuPy). Giữ nguyên **D6–D10**, **0** huấn luyện KG mới, không mở `data/locked_test/` hay `T07`, chưa chứng nhận **G3**.

---

## 1. Câu hỏi nghiên cứu

Liệu có thể giữ lợi ích hiệu chuẩn của `EB_med` khi drift thưa, đồng thời bảo toàn độ nhạy khi drift lan rộng (`5%–75%`) — kể cả khi nhóm bậc thấp cũng bị drift — hay vẫn tồn tại một biên giới nhận diện không thể vượt qua khi chỉ có một cặp đánh giá?

---

## 2. Công thức khóa trước của `EB_adaptive`

$$c_{\text{adaptive},j} = \min\!\big(Q_{50}(z_{\cdot,j}),\; Q_{25}(z_{\cdot,j}) + 0.6744897501960817\big), \qquad \tilde z^{\text{adapt}}_{ij} = z_{ij} - c_{\text{adaptive},j}$$

Trong đó $Q_{25}, Q_{50}$ là phân vị cắt ngang toàn tập (nội suy tuyến tính khớp `np.quantile(..., method="linear")`) của phần dư chuẩn hóa `EB_smyth`. Ba quy tắc bắt buộc:
1. Áp dụng cùng công thức cho cả **sáu lượt LOO hiệu chuẩn** (`j = 0..5`) và **cặp đánh giá** (`j = 6`).
2. Tính lại $Q_{25}, Q_{50}$ **sau khi cộng drift** (tuyệt đối không dùng lại phân vị bản `null`).
3. Giữ `EB_group`, `EB_smyth`, `EB_med`, `EB_bmed`, `EB_lowmed` làm đối chứng độc lập.

*Giới hạn dự kiến:* Công thức vẫn bất biến trước dịch chuyển đồng đều toàn tập sau định tâm; vì vậy không mặc định nó giải quyết hoàn toàn drift lan rộng hoặc mọi cú sốc.

---

## 3. Thiết kế ma trận toàn phần (Phương án C)

- **Seed chủ:** `20348256`. Seed kiểm thử CPU/GPU: `20349001`.
- **Số lần lặp:** **`256` lần lặp ghép cặp** (`BATCH = 32` sau kiểm tra TDR `< 1,2s`/launch trong `reference.py`; `8` tổ hợp `T01/T02 × degree/random × A/B`, `48` khối/tổ hợp, cỡ nhóm bậc cao lồng nhau `13` trong `23`). MCSE cực đại của một tỷ lệ nhị phân là **`3,13` điểm %**.
- **4 cơ chế xung (`SCENES`, phương sai log-normal tĩnh $s_i = \exp(0.55 h_i - 0.55^2/2)$, $\rho_{\text{base}} = [0.20, 0.35, 0.70]$):**
  1. `none` (`scene_id = 0`): không có xung hiếm (Gaussian thuần túy).
  2. `local` (`scene_id = 3`): xung cung `subgraph_radius` ($p = 0.08$, $\text{Beta}(1.5, 2.5)$, $p_{\text{eff}} = 0.03$).
  3. `interaction` (`scene_id = 4`): `subgraph_radius` + tương tác độ nhạy $\rho_i = \rho_{b_i} + 0.19\,(2\Phi(h_i) - 1)$.
  4. `global` (`scene_id = 5`): xung toàn nhóm ($p = 0.02$).
  - Bổ sung một lượt `C0E1` tại `0%` drift cho `local`, `interaction`, `global` để đo AUROC phân tách xung–drift cấp khối đối chiếu với toàn bộ 82 cấu hình drift của `none`.
- **6 phương pháp (`METHODS`, FP64, LOO-6 Q95):** `EB_group`, `EB_smyth`, `EB_med`, `EB_bmed`, `EB_lowmed` (neo trung vị nhóm bậc 0), `EB_adaptive`.
- **82 cấu hình drift/khối (cộng trước khi chặn `LOG_U`, chọn thực thể xác định bằng khóa Philox $u_i + i\cdot 10^{-15}$):**
  - Cấu hình `0`: `0%` drift (`null`).
  - Cấu hình `1..81`: **`9` tỷ lệ** `(5%, 10%, 20%, 25%, 30%, 40%, 50%, 60%, 75%)` × **`3` biên độ** `(0,10; 0,25; 0,40)` × **`3` phân bố không gian** `("uniform", "hub_only", "low_only")`.
  - Số thực thể bị drift mỗi nhóm hoạt động: `k_b = max(1, round(frac * n_b))`; nhóm không hoạt động: `0`.

| Nhóm | Tỷ lệ | 5% | 10% | 20% | 25% | 30% | 40% | 50% | 60% | 75% |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T01 bậc 0–2 | `n0=250` | 12 | 25 | 50 | 62 | 75 | 100 | 125 | 150 | 188 |
| T01 bậc 3–5 | `n1=33` | 2 | 3 | 7 | 8 | 10 | 13 | 16 | 20 | 25 |
| T01 hub ≥6 | `n2=13` | 1 | 1 | 3 | 3 | 4 | 5 | 6 | 8 | 10 |
| T02 bậc 0–2 | `n0=516` | 26 | 52 | 103 | 129 | 155 | 206 | 258 | 310 | 387 |
| T02 bậc 3–5 | `n1=60` | 3 | 6 | 12 | 15 | 18 | 24 | 30 | 36 | 45 |
| T02 hub ≥6 | `n2=23` | 1 | 2 | 5 | 6 | 7 | 9 | 12 | 14 | 17 |

---

## 4. Chỉ tiêu đánh giá và kiểm chứng

- **Hiệu chuẩn nền (`0%`):** **`294.912`** quyết định ô Wilson 95% (`256 × 4 × 2 × 6 × 24`); báo riêng `all_ok`, `any_fail`, `inside`, `invalid`, `null_low/mid/hub`, và `MSE` hai nửa trên hub.
- **Khả năng chống tự triệt tiêu (`81` cấu hình):** `tpr`, `fpr`, `youden = tpr − fpr`, và `auroc_loc` (Mann–Whitney tổng hạng chính xác quy tắc hòa `0,5`) theo từng bậc. Trên `low_only`, `fpr` ở hub đo trực tiếp **hiệu ứng lan sai** khi bậc thấp bị drift.
- **Phân biệt xung–drift cấp khối:** 7 đặc trưng từ phần dư `EB_smyth` (`z_med_all`, `z_med_low`, `z_med_hub`, `z_tail_low`, `z_tail_hub`, `z_hub_minus_low`, `c_adaptive`). Tính AUROC cấp khối ghép cặp theo 256 lần lặp tách `C0E1 + null` khỏi `none + config` cho cả 82 cấu hình.
- **Kiểm chứng bắt buộc:**
  - `GPU–GPU`: kiểm tra đồng nhất **chuỗi byte trực tiếp (`.tobytes()`)** giữa `batch = 16` và `batch = 32` và hai lượt chạy lặp lại.
  - `CPU–GPU`: khớp chính xác số đếm/cờ và `atol = 1e-11` cho các đại lượng số thực trên cả 82 cấu hình.
  - Sau chạy (`verify.py`): đối chiếu lại SHA-256 toàn bộ đầu vào/PTX/chunk, tái mô phỏng **48 khối trên CPU**, kiểm tra 294.912 quyết định Wilson bằng hai cách độc lập, xuất đầy đủ CSV và `manifest.json`.
