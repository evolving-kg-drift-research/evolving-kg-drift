# P3 R3 · Báo cáo Nghiệm thu và Tái lập R2–R3

25/12/2026 10:19 UTC+7 · Dev · **`EXECUTED` / `VERIFIED` (phạm vi tái lập kỹ thuật P3)** · **Không gộp R2/R3 thành mẫu thống kê độc lập · Không chứng nhận G2/G3/Production**

## 1. Kết luận chính

- **R3 hoàn tất 100% không gián đoạn:** `168/168` mô hình, `4/4` block, `24/24` lô, `400` epoch/ID, `9.600` dòng `metrics.jsonl` (`67.200` loss, **`0` dòng dở/bị ngắt**), `status: FULL_COMPLETED`, `RC=0`, `stderr` rỗng ở cả 4 block.
- **Tái lập bitwise tuyệt đối với R2 (`168/168`):** Mọi mảng số học (`E`, `R`, `loss_history`, `final_loss`), `schedule_sha256`, `binding_sha256` và toàn bộ **28/29 tệp `.npy`** không chứa timestamp bên trong cả `168` tệp `.npz` đều **trùng khớp 100% từng byte / CRC32** (`0` phần tử khác bit, `max_abs = 0.0`, `mean_abs = 0.0`, `max_rel_nonzero = 0.0`, `zero_denom_diff = 0`).
- **Hiệu năng thực tế với `n=3` (3 worker):** Tổng thời gian trong 24 lô là **`6,110 giờ`** (vs R2 **`15,365 giờ`**, nhanh hơn **`2,515×`**). Tổng thời gian từ khởi chạy Block 0 (`03:50:35`) tới kết thúc Block 3 (`10:14:41`) là **`6,402 giờ`** (`384,10 phút`) — nhanh hơn **`3,25×`** so với R2 (`20 giờ 50 phút` gồm các lần gián đoạn), về đích sớm hơn hạn `26/12/2026` hơn 13,7 giờ.
- **Kết luận khoa học không đổi:** Toàn bộ đại lượng hạ nguồn tái tính trực tiếp trên R3 khớp bảng R2 v3 với sai lệch tối đa **`3,383 × 10⁻¹³`** (sai số làm tròn biểu diễn CSV). H1 trên WN18RR vẫn **chưa đủ bằng chứng** (`27,86%` v1 / `27,79%` v2, `p = 0,125`). **R2 và R3 dùng cùng seed `13/37/101`, cùng đồ thị và cùng lịch lấy mẫu nên tuyệt đối không được coi là hai mẫu thống kê độc lập (không gộp thành 8 block).**

## 2. Xác minh toàn vẹn kỹ thuật (`audit_r3_vs_r2.py`)

| Hạng mục | Kết quả kiểm trực tiếp trên `runs/p3_full168_r3` | Trạng thái |
|---|---|---|
| Git HEAD / worktree `p3-wsl-e744` | `898a39948a77e935499d665918fecc09d5f3906a`, sạch (zero diff) | PASS |
| `phase0_r3/manifest.json` | `ca3308a2578ce364821839f06db05280b0a720799920ee5527f0195fb1b38921` (khớp R2) | PASS |
| `plan_sha256` (168 mô hình) | `1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d` (khớp R2) | PASS |
| `run_pin` | `695acde51ac56067d78ca1bd8c06026704427e33f54f56100c2a72f896a47315` (khớp R2) | PASS |
| `code_hashes` & `roles`/leakage | Trùng khớp 100% giữa `registration.json` R2/R3 và kiểm tra live `check_roles_and_leakage()` | PASS |
| `native.json` (3 seed `13/37/101`) | `status=PASS`, SHA `4f39d99fc9c9bc452b1740fe5cd46a9e48090302e95e54a53c1a04eb725d2d59`, `max_abs_diff = 0.0` (12/12 trường) | PASS |
| Số lượng & phân bổ mô hình | `168` NPZ + `168` receipt; `WN18RR_7320`: `84`, `FACT_822`: `84`; seed `13/37/101`: `56` mỗi seed; `0` tệp `WN18RR_1170` | PASS |
| `commit_block_{0..3}.json` | `4/4 COMPLETED`, `42` `model_id`/block, khớp `receipt_body_sha256` | PASS |
| `runner_p3.verify_model_receipt` | `168/168 PASS` (`torch_cuda`, `parity_verified=true`, đúng `manifest`, `specs`, `code_hashes`, `run_pin`) | PASS |
| `metrics.jsonl` | `24/24` lô × `400` epoch = `9.600` dòng (`67.200` loss), `0` dòng dở, `workers=[3]`, `max_launch_s=0,564 s` (`< 1,5 s`) | PASS |
| Tổng dung lượng | R3: `2.447.565.338` byte · R2: `2.446.531.198` byte | Đã ghi nhận |

## 3. Thực thi từng block và tài nguyên (3 worker, `p3_standalone_v2`)

| Block | Thư mục log | Khung giờ UTC+7 (25/12/2026) | Thời lượng | Exit | `stderr` | Warm-up RAM 60 s (GiB) | Win RAM min (GiB) | GPU mean | VRAM max (MiB) | Temp max (°C) | WSL avail min / used max (MiB) | Swap max (MiB) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 (`approve-b0`) | `p3a_20261224_205035_block3` | `03:50:35 → 05:25:45` | `95,18 ph` | `2` | `0` | `6,876–8,556` | `4,433` | `92,0%` | `1.363` | `48,69` | `2.189 / 1.727` | `0,008` |
| 1 (`approve-b1`) | `p3a_20261224_222746_block3` | `05:27:46 → 07:02:10` | `94,40 ph` | `2` | `0` | `6,511–8,189` | `3,944` | `92,1%` | `1.040` | `48,56` | `2.199 / 1.717` | `0,012` |
| 2 (`approve-b2`) | `p3a_20261225_000345_block3` | `07:03:45 → 08:38:16` | `94,52 ph` | `2` | `0` | `6,830–8,522` | `4,480` | `91,7%` | `970` | `48,62` | `2.190 / 1.727` | `0,000` |
| 3 (`approve-b3`) | `p3a_20261225_014007_block3` | `08:40:07 → 10:14:41` | `94,57 ph` | `0` | `0` | `6,695–8,388` | `4,508` | `91,5%` | `936` | `48,22` | `2.170 / 1.747` | `0,000` |

So sánh thời gian trong 24 lô (bao gồm init từng lô):
- **WN18RR (12 lô, 4.800 epoch):** R3 `15.413,9 s` (`4,282 giờ`, `3,211 s/ep`) vs R2 `38.889,6 s` (`10,803 giờ`, `8,102 s/ep`).
- **FACT (12 lô, 4.800 epoch):** R3 `6.582,4 s` (`1,828 giờ`, `1,371 s/ep`) vs R2 `16.425,4 s` (`4,563 giờ`, `3,422 s/ep`).
- **Tổng 24 lô:** R3 **`6,110 giờ`** vs R2 **`15,365 giờ`** (**nhanh hơn `2,515×`**).
- Ghi chú vận hành: Mọi block đều qua `>= 6,0 GiB` sau WSL, giữ RAM trên xa sàn `2,0 GiB` (thấp nhất `3,944 GiB`), nhiệt độ cực mát (`<= 48,69°C`), `swap <= 0,012 MiB` (12 KiB). Một lần khởi chạy thử đầu lúc `03:47:35` (`p3a_20261224_204735_block3`) dừng trước khi tạo `p3_full168_r3` do máy thực hiện power off/wake (`User32 ID 1074`); lần chạy chính từ `03:50:35` hoàn tất sạch 4/4 block không sự cố.

## 4. Đối chiếu R2–R3 theo từng `model_id` (tách biệt số học và metadata)

### 4.1 So sánh mảng số học & định danh khoa học (`168/168` cặp)

| Trường / Mảng | Số mô hình trùng bit/CRC | Số phần tử khác bit | `max_abs` | `mean_abs` | `max_rel` (mẫu số R2 ≠ 0) | Khác tại mẫu số 0 |
|---|---:|---:|---:|---:|---:|---:|
| `E` (`float64`) | **`168/168`** | `0` | `0.0` | `0.0` | `0.0` | `0` |
| `R` (`float64`) | **`168/168`** | `0` | `0.0` | `0.0` | `0.0` | `0` |
| `loss_history` (`float64`, 67.200 giá trị) | **`168/168`** | `0` | `0.0` | `0.0` | `0.0` | `0` |
| `final_loss` (`float64`) | **`168/168`** | `0` | `0.0` | `0.0` | `0.0` | `0` |
| `schedule_sha256` | **`168/168`** | — | — | — | — | — |
| `binding_sha256` | **`168/168`** | — | — | — | — | — |
| 28/29 `.npy` không chứa timestamp bên trong `.npz` | **`168/168` CRC khớp** | — | — | — | — | — |

### 4.2 Giải thích khác biệt bao bì & metadata (không phải sai lệch khoa học)

- `checkpoint_sha256` khác ở **`168/168`** tệp `.npz`: kiểm tra trực tiếp 29 thành viên ZIP bên trong toàn bộ `168` cặp `.npz` xác nhận `names_equal = 168/168`, `date_time` ZIP đều cố định `(1980, 1, 1, 0, 0, 0)`, và **thành viên duy nhất khác CRC32 trên cả 168 mô hình là `created_at_utc.npy`**.
- Các khóa khác nhau trong `.receipt.json` (đúng 8 khóa thời gian/bao bì, cả 168/168): `checkpoint_sha256`, `created_at_utc`, `finished_utc`, `kernel_max_seconds`, `max_launch_s`, `payload_sha256`, `receipt_body_sha256`, `seconds`. Không có bất kỳ khác biệt nào ở khóa dữ liệu, seed, graph hash, code hash, manifest, backend hay mảng số học.

## 5. Tái tính các đại lượng khoa học trực tiếp trên R3 vs R2 v3

Kiểm trực tiếp `delta_r_by_pair`, `h3_h5_pair_metrics`, `h1_transitions`, `h1_same_tier_gaps`, `h1_simpson_by_block`, Kitagawa decomposition, `fact_6plus_one_by_relation` và `block_delta_edge_minus_control` từ `runs/p3_full168_r3` đối chiếu với bảng R2 v2/v3: **`MAX_DOWNSTREAM_DIFF_VS_R2_V3 = 3,383 × 10⁻¹³`**, trạng thái **`AUDIT_R3_VS_R2_ALL_PASS`**.

| KG | Đại lượng | Trung bình (R3 = R2) | CI 95% mô tả (df=3) | p chính xác (16 dấu) |
|---|---|---:|---|---:|
| WN18RR | H1 v1 (Procrustes 1 lần toàn fit) | `-0.036135` | `[-0.042694, -0.029576]` | `0.125` |
| WN18RR | H1 v2 (trung bình 5 fold 80% fit) | `-0.036148` | `[-0.042748, -0.029547]` | `0.125` |
| WN18RR | Chênh gộp G0 `d>u − d=u` (v1 / v2) | `0.157217 → 0.113424` (`27,86%`) / `0.157416 → 0.113670` (`27,79%`) | — | `0.125` |
| WN18RR | `Edge − Control` theo bậc `0–2 / 3–5 / 6+` (v2) | `-0.023265 / -0.042736 / -0.051224` | — | `0.125` |
| WN18RR | Quan hệ L2 (`ctrl / edge`) · `1 − cos` (`ctrl / edge`) | `0.208390 / 0.204933` · `0.398019 / 0.408697` | — | — |
| WN18RR | H3–H5 `M_eval` / `V_eval` (`init`, `neg`, `batch`) | `0.993969/0.993636` · `0.020804/0.024463` · `0.001652/0.002296` | — | — |
| FACT | H1 v1 / v2 (thăm dò) | `-0.000839` / `-0.000796` | `[-0.001707, +0.000028]` / `[-0.001655, +0.000063]` | `0.125` |
| FACT | `Edge − Control` theo bậc `0–2 / 3–5 / 6+` (v2) | `+0.000632 / -0.002262 / -0.000563` | — | — |
| FACT | Quan hệ L2 (`ctrl / edge`) · `1 − cos` (`ctrl / edge`) | `0.238120 / 0.233314` · `0.190775 / 0.197304` | — | — |
| FACT | H3–H5 `M_eval` / `V_eval` (`init`, `neg`, `batch`) | `0.503353/0.939749` · `0.446588/0.093552` · `0.098126/0.002966` | — | — |

*(Các kiểm tra chi tiết Simpson, chuyển tầng `d>u → d=u` và `FACT 6+/one` khớp bảng R2 v3 đến `3,383 × 10⁻¹³`, không thay đổi dấu hoặc ý nghĩa thống kê.)*

## 6. Giới hạn & việc còn lại

- R2 và R3 chạy trên cùng phần cứng (`RTX 2050`, SM 8.6, CUDA 12.8), cùng mã nguồn (`898a3994...`), cùng bộ seed — xác nhận **tính tái lập tất định của pipeline 3 worker** chứ không tăng cỡ mẫu `n=4` block hay chứng nhận khả năng khái quát.
- **Chưa đóng cổng:** **G2-R2** vẫn chờ hoàn tất 54 đơn vị chấm kép/phân xử (mốc fallback `12:00 26/12/2026`); **G3** chưa chứng nhận; **W8 / `data/locked_test/`** chưa mở; **`AMEND-2026-013.yaml`** vẫn ở trạng thái `DRAFT_PENDING_OWNER_APPROVAL` (bây giờ R3 đã hoàn tất, có thể chạy benchmark 1 snapshot × 1 epoch trong WSL2 để xét điều kiện GO/NO-GO thứ 3 của W8 nếu cần).
- **Bảo toàn dữ liệu:** Không sửa R1/R2/R3, `configs/protocol_v1.yaml`, `p3-wsl-e744`, hoặc `p3_standalone_v2`; không commit hay push Git.
