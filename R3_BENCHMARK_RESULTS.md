# P3 R3 · Kết quả Benchmark Giai đoạn A và Lựa chọn Cấu hình

25/12/2026 03:13 UTC+7 · Dev · **Chọn cấu hình `n=3` (3 worker)** · R3 chính thức **chưa khởi chạy** (chặn bởi ngưỡng RAM 6 GiB sau khi khởi động WSL)

## 1. Tóm tắt quyết định

- **Cấu hình được chọn cho R3:** **3 worker (`max_workers=3`)**, giữ nguyên toàn bộ protocol đã khóa (commit `898a39948a77e935499d665918fecc09d5f3906a`, FP64 `d=64`, `edge_keyed`, seeds `13/37/101`, 7 mô hình/lô, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`).
- **Hiệu năng đo được (`bench3`):** `3,245 s/epoch` trên WN18RR (`93,00%` GPU util) và `1,429 s/epoch` trên FACT (`91,24%` GPU util). ETA ngoại suy cho 12 cặp lô (24 batch, 400 epoch) là **`6,324 giờ`** (từ tốc độ ổn định epoch 4–20 + init + commit) hoặc **`6,342 giờ`** (cộng thêm chi phí warmup thực tế của epoch 1–3), chưa tính tiền kiểm/native/xác minh mỗi block (~1,7 phút/block ≈ `0,11 giờ`). Nhanh hơn R2 thực tế trong lô (`15,365 giờ`) khoảng **2,42×**.
- **Tính tái lập bitwise:** Cả 1, 2 và 3 worker đều đạt **`PASS 14/14`** checkpoint/receipt: trùng bit `E`, `R`, `loss_history`, `final_loss`, `schedule_sha256` với `bench1`; trùng bit `loss_history[:20]` với R2 ở cả 14/14 mô hình; `native.json` đạt `PASS` với `max_abs_diff = 0.0` ở cả 3 seed `13/37/101`.
- **Trạng thái 4 worker (`bench4`):** Không đủ điều kiện tài nguyên để hoàn tất và **không cần thử lại mù**:
  - Lần 1 (`p3a_20261224_195553_bench4`, 02:55:53 UTC+7): RAM warmup 60 s đạt `4,507–4,962 GiB` (`0/60` mẫu dưới ngưỡng `3,95 GiB`). Lúc `02:56:56–02:56:59`, Windows Event Log ghi nhận **Windows Update tự cài bản cập nhật `9PLM9XGG6VKS-OpenAI.Codex`**, vô hiệu hóa/cài lại service và khởi động lại `ChatGPT`/`codex` (PID mới từ `02:57:00`). Tiến trình launcher PID `2456` bị ngắt cứng khi đang chờ `sleep 65`, nên không có `wsl_pid`, `host.csv` hay `exit` trong `finally`.
  - Lần 2 (`p3a_20261224_201041_bench4`, 03:10:41 UTC+7): Khởi động với `5,539 GiB` RAM trước WSL; sau khi Ubuntu khởi động, RAM trống 60 s rơi về **`3,803–4,191 GiB`** (mean `4,046 GiB`, **`38/60` mẫu dưới `3,95 GiB`**). Guard `gate(4, min_avail, disk)` trong `p3_stageA_v1/launch.py` chặn fail-closed với `RuntimeError("capacity")`, `exit=1`, không khởi chạy CUDA và không tạo `pilot_p3a_*`.
  - Giới hạn lợi ích lý thuyết: Ở `n=3`, thời gian chờ producer (`host_wait_s_cum`) chỉ còn **`0,135 s/epoch` (4,2%)** trên WN18RR và **`0,092 s/epoch` (6,5%)** trên FACT. Ngay cả nếu triệt tiêu 100% thời gian chờ này ở `n=4`, mức tiết kiệm tối đa tuyệt đối qua toàn bộ 4 block chỉ là `12 × 400 × (0,135 + 0,092) / 3600 ≈ 0,30 giờ` (~18 phút, ~4,8%), trong khi `n=4` đòi thêm `0,45 GiB` dự trữ RAM mỗi lô (`3,95 GiB` vs `3,50 GiB`).

## 2. Bảng so sánh đầy đủ 1 / 2 / 3 / 4 worker

Nguồn: `p3a_20261224_194059_bench1`, `p3a_20261224_194735_bench2`, `p3a_20261224_195156_bench3`, `p3a_20261224_195553_bench4`, `p3a_20261224_201041_bench4` tại `C:\Users\ducan\evolving-kg-drift-runs` và `pilot_p3a_*` tại worktree `p3-wsl-e744\outputs\m2_ext_p3`. Mỗi lô gồm 7 nhánh đồng thời, 20 epoch (`b0/p0`, cặp seed `13, 37`), đo ổn định epoch `4–20` (17 epoch).

### 2.1 WN18RR_7320 (b0/p0, 7 nhánh)

| Cấu hình | Trạng thái | Init (s) | Warmup ep 1–3 (s) | `dt` 4–20 (s/ep) | `std` ep 4–20 (s) | ep/min | model-ep/s | Wait (s/ep, %) | CUDA (s/ep) | Max launch (s) | GPU mean / P50 / P95 (%) | MemUtil (%) | Power (W) | Temp max (°C) | VRAM max (MiB) | Alloc / Res (MiB) | Host CPU (%) | Win RAM min (GiB) | WSL max (MiB) | Commit (s) | Bitwise |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 worker (`bench1`) | exit 0 | 12,738 | 28,189 | 7,965 | 0,192 | 7,533 | 0,879 | 4,603 (58,2%) | 3,308 | 0,448 | 46,95 / 20 / 100 | 6,50 | 4,99 | 41,47 | 1.102 | 343,3 / 348,0 | 23,42 | 2,415 | 1.613,4 | 7,343 | PASS 7/7 |
| 2 worker (`bench2`) | exit 0 | 12,345 | 16,004 | 4,383 | 0,201 | 13,688 | 1,597 | 1,290 (29,7%) | 3,047 | 0,439 | 71,53 / 100 / 100 | 1,57 | 7,73 | 43,62 | 1.175 | 343,3 / 348,0 | 31,91 | 3,268 | 1.688,9 | 5,975 | PASS 7/7 |
| **3 worker (`bench3`)** | **exit 0** | **11,369** | **13,141** | **3,245** | **0,058** | **18,492** | **2,157** | **0,135 (4,2%)** | **3,068** | **0,391** | **93,00 / 100 / 100** | **1,93** | **8,60** | **43,88** | **1.087** | **343,3 / 348,0** | **34,41** | **3,678** | **1.694,8** | **6,555** | **PASS 7/7** |
| 4 worker (`bench4` x2) | Chưa đo | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | Chưa chạy |

### 2.2 FACT_822 (b0/p0, 7 nhánh)

| Cấu hình | Trạng thái | Init (s) | Warmup ep 1–3 (s) | `dt` 4–20 (s/ep) | `std` ep 4–20 (s) | ep/min | model-ep/s | Wait (s/ep, %) | CUDA (s/ep) | Max launch (s) | GPU mean / P50 / P95 (%) | MemUtil (%) | Power (W) | Temp max (°C) | VRAM max (MiB) | Alloc / Res (MiB) | Host CPU (%) | Win RAM min (GiB) | WSL max (MiB) | Commit (s) | Bitwise |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 worker (`bench1`) | exit 0 | 6,095 | 12,095 | 3,796 | 0,427 | 15,807 | 1,844 | 2,237 (59,4%) | 1,528 | 0,421 | 45,15 / 7 / 100 | 2,55 | 5,78 | 42,16 | 1.086 | 91,1 / 348,0 | 35,01 | 2,864 | 1.370,3 | 3,274 | PASS 7/7 |
| 2 worker (`bench2`) | exit 0 | 5,772 | 6,591 | 1,773 | 0,022 | 33,832 | 3,947 | 0,462 (26,5%) | 1,281 | 0,323 | 68,97 / 99 / 100 | 1,83 | 7,81 | 43,38 | 1.126 | 91,1 / 348,0 | 35,01 | 3,627 | 1.386,0 | 1,950 | PASS 7/7 |
| **3 worker (`bench3`)** | **exit 0** | **7,918** | **6,219** | **1,429** | **0,042** | **42,001** | **4,900** | **0,092 (6,5%)** | **1,312** | **0,426** | **91,24 / 100 / 100** | **2,04** | **8,82** | **44,53** | **1.147** | **91,1 / 348,0** | **39,38** | **3,776** | **1.432,6** | **2,117** | **PASS 7/7** |
| 4 worker (`bench4` x2) | Chưa đo | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | Chưa chạy |

### 2.3 Bộ nhớ toàn lượt, native và ETA ngoại suy (24 batch, 400 epoch)

| Cấu hình | Warmup RAM 60 s (GiB) | Win RAM min toàn lượt (GiB) | WSL avail min (MiB) | WSL swap max (MiB) | Native 3 seed | ETA 4–20 + init + commit (giờ) | ETA gồm warmup ep 1–3 (giờ) | So với R2 trong lô (`15,365 giờ`) |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| 1 worker (`bench1`) | 4,528–4,713 | 2,415 | 2.303,4 | 0,000 | PASS (`0.0`) | 15,779 | 15,796 | 0,97× |
| 2 worker (`bench2`) | 4,302–4,503 | 3,268 | 2.227,9 | 0,000 | PASS (`0.0`) | 8,296 | 8,310 | 1,85× |
| **3 worker (`bench3`)** | **4,262–4,769** | **3,678** | **2.222,0** | **0,008** | **PASS (`0.0`)** | **6,324** | **6,342** | **2,42×** |
| 4 worker lần 1 (`195553`) | 4,507–4,962 | — | — | — | Chưa chạy | — | — | — |
| 4 worker lần 2 (`201041`) | 3,803–5,539 | — | — | — | Chưa chạy | — | — | — |

Ghi chú ETA cho `n=3`:
- Thời gian `python_total` của `bench3` là `162,23 s`, trong đó các batch+commit là `126,99 s`, nên chi phí tiền kiểm + native + verify là **`35,24 s`**. Cộng `65 s` warmup WSL của launcher cho khoảng `~100 s` mỗi lần khởi chạy block (`~6,7 phút` cho 4 block nếu chạy nối tiếp).
- Tổng ETA thực tế (không bị ngắt) cho 4 block: khoảng **`6,45–6,75 giờ`** (cộng thêm thời gian nghỉ/nghiệm thu giữa các block do vận hành).

## 3. Kiểm chứng khoa học và giới hạn phép đo

- **Đối chiếu bitwise (tự kiểm tra độc lập bằng `inspect_bench.py`):** Cả 1/2/3 worker đều đạt:
  - `WN18RR` + `FACT`: `14/14` receipt hợp lệ; `14/14` khớp từng byte `E`, `R`, `loss_history`, `final_loss` với `bench1`; `14/14` khớp `schedule_sha256`; `14/14` khớp từng byte `loss_history[:20]` của R2.
  - `workers_seen`: `[1]`, `[2]`, `[3]` đúng yêu cầu, không có hạ cấp âm thầm.
  - `native.json`: `PASS` trên cả 3 cấu hình (`max_abs_diff = 0.0` cho `E`, `R`, `loss_history`, `final_loss` ở seed `13`, `37`, `101`).
- **Giới hạn đã biết:**
  - Mỗi cấu hình chỉ chạy **1 lượt** (chưa lặp thứ tự ngược C→B→A) trên `b0/p0`, 20 epoch. Tuy nhiên `std` ổn định ở `n=3` rất nhỏ (`0,058 s` WN, `0,042 s` FACT).
  - R2 chỉ lưu `E/R` ở epoch 400 nên đối chiếu với R2 trên 20 epoch dựa trên `loss_history[:20]`; đối chiếu `E/R` sau 20 epoch thực hiện chéo giữa `bench1`, `bench2`, `bench3`.
  - `bench3` ghi nhận `swap_max = 0,008 MiB` (8 KiB, không đáng kể).

## 4. Launcher `p3_standalone_v2` và điểm chặn RAM trước khi chạy R3

- Kiểm thử an toàn `p3_standalone_v2/test_safety.py` đạt **`8/8 OK`** (`0,037 s`) với Python 3.12.10 (`psutil 7.2.2`, `numpy 2.5.5`).
- SHA-256 đã ghim của `runs/p3_standalone_v2/`:
  - `launch.py`: `e47d976f315bfc37d42b3877a6221fc6f28382744e9687a5d83dc369c079f231`
  - `worker.py`: `0a4eef07240dde1957246156a7feac8921146a1972cc6f70f661acf08ffb5c0a`
  - `block.py`: `8d01e67aef160c2194c8ce61d00157b1a1092e81789f7972208cc248b531ecf3`
  - `status.py`: `b6f4e968053e1d3024dee9b4aea68da60ab637e20192093ffde4ff6e0820a622`
  - `summarize.py`: `dd3fde5fe043a0ff3cce338fe2af51739b7325c4e90b3a50e901368fb1750291`
  - `test_safety.py`: `4adf9b05e43e8e6097bb2f5ccef749d0d68b3d8ff155ca4ae04fde82096ba60f`
  - `RUN_P3_FULL168_R3.cmd`: `4905aaecd1521806c0546e74226f9c78bd5004803278dd479c464c9ecd2aa16d`
  - `CHECK_P3_FULL168_R3.cmd`: `c80a1cf8f8fd89de8eba676a94d5da0dc6f53e125036d29f6274cbeca0386562`
- **Điểm chặn hiện tại để khởi chạy R3:** Ngưỡng đã khóa yêu cầu **`>= 6,0 GiB` RAM Windows trống sau khi khởi động WSL**. Lúc `03:12 UTC+7`, RAM Windows trống trước khi mở WSL chỉ đạt **`5,005–5,539 GiB`**, và trong `bench4` lần 2 sau khi mở WSL rơi xuống **`3,803–4,191 GiB`** (thiếu khoảng **`1,8–2,2 GiB`**).
- Nhóm tiến trình chiếm RAM lớn nhất lúc kiểm (`03:09 UTC+7`): `ChatGPT` (`1.663,6 MiB`) + `codex` (`240,9 MiB`) + dịch vụ sandbox Codex (`~68,4 MiB`) ≈ `1,93 GiB`; `agy` (`1.437,8 MiB`); `node` (`795,8 MiB`); `msedgewebview2` (`676,1 MiB`); `powershell` (`481,1 MiB`); `python` (`405,1 MiB`); `copilot` (`136,1 MiB`).
- **Không** tự tắt ứng dụng của chủ sở hữu, **không** hạ ngưỡng `6,0 GiB` và **không** đổi `.wslconfig`. Cần chủ sở hữu giải phóng RAM (đóng ChatGPT/Codex/app nền nặng và chạy ngoài Orca/CLI) để đạt `>= 6,0 GiB` sau khi mở WSL trước khi khởi chạy `block 3 approve-b0 --approved-block`.
