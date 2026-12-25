# Báo cáo Nghiệm thu Tái lập R2–R3 · M2-EXT-P3

> **Phiên bản mẫu:** Toolkit `{{TOOLKIT_VERSION}}` · **Thời điểm kết xuất (UTC):** `{{REPORT_GENERATED_AT}}`
> **Lưu ý an toàn:** Mọi mục ghi **`PENDING`** chưa có dữ liệu R3 thật. Không suy diễn, không điền số giả định, không gộp R2 và R3 thành 8 block độc lập. Báo cáo này không chứng nhận G2, G3, W7/W8 hay Production.

---

## 1. Executive summary

| Hạng mục | Trạng thái |
|---|---|
| Tổng thể nghiệm thu R2–R3 | **`{{OVERALL_STATUS}}`** |
| Hồ sơ R2 tham chiếu (`p3_full168_r2`) | **`{{R2_STATUS}}`** |
| Hồ sơ R3 tái lập (`p3_full168_r3`) | **`{{R3_STATUS}}`** |
| Đối chiếu pairwise theo `model_id` | **`{{COMPARE_STATUS}}`** |

- **R2 tham chiếu (đã kiểm toán):** 168/168 mô hình, 4 block, 24 batch, 400 epoch, commit `898a39948a77e935499d665918fecc09d5f3906a`, manifest `ca3308a2578ce364821839f06db05280b0a720799920ee5527f0195fb1b38921`, plan `1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d`.
- **R2 v1 (tham chiếu):** WN18RR_7320 `Edge − Control = -0.036135`, CI 95% mô tả `[-0.042694; -0.029576]`, `p = 0.125`, giảm fixed-G0 gộp `27.86%` (< 50%). H1 chưa đủ bằng chứng kết luận.
- **R2 v2 (tham chiếu, 5-fold mean trên fit):** WN18RR_7320 `Edge − Control = -0.036148`, CI 95% mô tả `[-0.042748; -0.029547]`, `p = 0.125`, giảm fixed-G0 gộp `27.79%`.
- **Tóm tắt R3:** `{{R3_STATUS}}` (xem Mục 3–8).

---

## 2. Thiết kế và protocol

- **Phiên bản protocol khóa:** `m2-ext-p3-phase0-prereg-v3` (kế thừa các điều khoản còn hiệu lực của `r2`).
- **Phạm vi dataset:**
  - `WN18RR_7320` (**chính**, 84 mô hình): `40.559` thực thể (`fit=20.213`, `cal=10.100`, `eval=10.246`).
  - `FACT_822` (**thăm dò**, 84 mô hình): `10.512` thực thể (`fit=5.192`, `cal=2.689`, `eval=2.631`), **không** áp ngưỡng H1 nhân quả, **không** gộp với `WN18RR_7320`.
  - `WN18RR_1170`: chỉ dựng kiểm tra cấu trúc trên RAM, **bị loại khỏi ma trận 168 mô hình GPU**.
- **Thiết kế ma trận:** 4 block (`0..3`) × 3 cặp seed chồng lấn tuần hoàn `((13,37), (37,101), (101,13))` × 7 nhánh (`P3-Base`, `P3-Init`, `P3-Neg`, `P3-Batch`, `P3-FullRetrain`, `P3-Edge-Base`, `P3-Edge-Retrain`) = `168` mô hình.
- **Cấu hình khóa cứng:** `TransE-L2`, `dim=64`, `float64`, `epochs=400`, `neg_mode=edge_keyed`, backend `torch_cuda` (`--fmad=false --prec-div=true --prec-sqrt=true --ftz=false`).
- **Pin định danh:**
  - `git_commit`: `898a39948a77e935499d665918fecc09d5f3906a`
  - `manifest_sha256`: `ca3308a2578ce364821839f06db05280b0a720799920ee5527f0195fb1b38921`
  - `plan_sha256`: `1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d`
  - `protocol_sha256`: `8bf3d42125ad902ecef581ae16db3b770eb1f418422381489d607ea20465ed65`
  - `roles_sha256`: `f60c20b5f6f91e7daf0624967a07cb58a085b61bd80a33a3fd3619b2d54701eb`
  - `run_pin`: `695acde51ac56067d78ca1bd8c06026704427e33f54f56100c2a72f896a47315`
- **Cảnh báo cấu hình worker:** R2 chạy `max_workers=1`; R3 dự kiến chạy `max_workers=3` (đã qua benchmark `bench3` khớp bitwise 14/14 ở 20 epoch). Cần xác nhận `workers_seen` trong R3 thực tế.
- **Quy tắc không gộp:** R2 và R3 dùng chung đồ thị, commit và seed nên **không** là 8 mẫu độc lập. Đơn vị suy luận duy nhất trong mỗi lượt là `n = 4` block.

---

## 3. Tính đầy đủ và toàn vẹn dữ liệu

### R2 tham chiếu (`p3_full168_r2`)
- 168/168 NPZ & receipt hợp lệ, 4/4 `commit_block_*.json`, 24/24 `batch_*.json`, `report.json = FULL_COMPLETED`.
- `metrics.jsonl`: `9.954` dòng = `9.600` dòng hoàn tất (`24 × 400`, `67.200` loss) + `354` dòng gián đoạn (`247 + 76 + 31`).
- `native.json`: `PASS` 3 seed `13/37/101`, mọi `max_abs_diff = 0.0`.
- Lưu ý schema: `batch_*.json` ghi `stats.parity_verified = false` theo `torch_p3.py`; bằng chứng native nằm ở `native.json` + `registration.json["native_sha256"]` + receipt từng mô hình.

### R3 tái lập (`p3_full168_r3`)
{{R3_COMPLETENESS_BLOCK}}

---

## 4. Kết quả tái lập số học

> **Phân tách metadata biến động vs số học:** Các trường `created_at_utc`, `finished_utc`, `seconds`, `max_launch_s`, `kernel_max_seconds`, `checkpoint_sha256`, `checkpoint_size_bytes`, `payload_sha256`, `receipt_body_sha256` được phép khác giữa R2 và R3 do thời điểm chạy. Các trường `E`, `R`, `loss_history`, `final_loss`, `entity_ids`, tham số bất biến và `schedule_sha256` được kiểm tra **bitwise không hạ ngưỡng epsilon**.

{{R3_NUMERICAL_BLOCK}}

*(Hình đính kèm sau khi chạy `visualize.py`: `fig01_training_loss_r2_r3.png`, `fig05_r2_r3_discrepancy_summary.png`, `failed_models_table.csv`.)*

---

## 5. Kết quả H1–H5 và phân tích Simpson

### 5.1 H1 (`Edge − Control` trên `eval`) — Tách rõ phương pháp Procrustes v1 và v2

**R2 tham chiếu (để đối chiếu song song, không gộp):**
| KG | Phương pháp Procrustes | Edge − Control | CI 95% mô tả (t, df=3) | Exact p |
|---|---|---:|---|---:|
| WN18RR_7320 | v1 (một lần trên toàn fit) | -0.036135 | [-0.042694; -0.029576] | 0.125 |
| WN18RR_7320 | v2 (trung bình 5 fold fit) | -0.036148 | [-0.042748; -0.029547] | 0.125 |
| FACT_822 | v1 (một lần trên toàn fit) | -0.000839 | [-0.001707; +0.000028] | 0.125 |
| FACT_822 | v2 (trung bình 5 fold fit) | -0.000796 | [-0.001655; +0.000063] | 0.125 |

**R3 tái lập:**
{{R3_H1_BLOCK}}

### 5.2 Phân rã Simpson (`control_G0` vs `edge_native_rewire`)

**R3 tái lập:**
{{R3_SIMPSON_BLOCK}}

*(Cần giữ đồng thời cả hai tiêu chí `0-2 > 6+` và `0-2 > 3-5 > 6+` — không chọn tiêu chí hậu nghiệm.)*

### 5.3 H3–H5 (72 checkpoint cô lập một nguồn ngẫu nhiên)

**R3 tái lập:**
{{R3_H3_H5_BLOCK}}

*(Cảnh báo diễn giải: `M_ratio` là tỷ số biên độ dịch chuyển trung vị; `V_marginal_ratio` là tỷ số bình phương dịch chuyển biên. Không diễn giải chúng là tỷ trọng phương sai ANOVA cộng bằng 100%.)*

*(Hình đính kèm sau khi chạy `visualize.py`: `fig02_delta_cosine_by_degree_tier.png`, `fig03_simpson_before_after_rewire.png`, `fig04_h3_h5_factor_isolation.png`.)*

---

## 6. So sánh WN18RR và FACT (và tách rõ `Delta_r`)

**R3 tái lập:**
{{R3_WN_FACT_BLOCK}}

- Lưu ý bắt buộc: `Delta_r` L2 và `1 − cosine` có hướng thay đổi trái nhau trên R2 ở cả hai KG; phải luôn báo tách hai thước đo. `FACT_822` và `RELATION` trùng `8.708` ID / `8.351` bộ ba nên không phải hai đồ thị độc lập trong phân tích liên quan rộng hơn.

---

## 7. Các sai khác, điểm không thể xác minh và giới hạn nghiên cứu

### Sai khác & hạng mục chưa `PASS`
{{R3_DISCREPANCIES_BLOCK}}

### Điểm không thể xác minh từ schema hiện hành (`NOT_VERIFIED`)
- **Trạng thái nội bộ RNG (`raw_rng_state_snapshot`):** Schema `p3_phase2_v1` không lưu byte trạng thái nội bộ NumPy/PyTorch RNG; chỉ xác minh được `init_seed`, `neg_seed`, `batch_seed`, `neg_mode`, `domain` và `schedule_sha256`.
- **Chứng nhận G2 / G3:** G2 vẫn đang chờ 54 đơn vị chấm kép, phân xử và phụ lục ngưỡng được duyệt; G3 chưa được chứng nhận.

### Giới hạn phương pháp luận
- `n = 4` block khiến `exact p` tối thiểu là `0.125` (không thể `< 0.05`); CI `t` (`df = 3`) chỉ mang tính mô tả.
- Các cặp seed `(13,37), (37,101), (101,13)` chồng lấn tuần hoàn; cố định một đồ thị (`WN18RR` hoặc `FACT`).
- R2 và R3 không độc lập; không được gộp thành `n = 8`.
- Thiết kế *transductive*, dữ liệu đã quan sát ở P1–P4 (không thay thế xác nhận độc lập P5).

---

## 8. Kết luận và khuyến nghị

{{R3_CONCLUSION_BLOCK}}

### Khuyến nghị tiếp theo
1. Giữ nguyên toàn bộ artifact R1, R2, R3 và nhật ký `p3a_*_block3/` (chỉ đọc).
2. Chỉ đưa số liệu R3 vào báo cáo chính thức sau khi các mục kiểm tra bắt buộc hoàn tất và được đối chiếu chéo.
3. Chốt quy tắc diễn giải Simpson và lựa chọn phương pháp Procrustes chính (v1 vs v2 vs E3 out-of-fold) bằng quyết định có ghi log trước khi tổng hợp báo cáo nộp 26/12/2026.
4. Tiếp tục hoàn tất chấm kép 54 đơn vị G2, đo đồng thuận trước phân xử, phân xử bất đồng và khóa phụ lục ngưỡng số G2.
