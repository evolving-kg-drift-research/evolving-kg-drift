# GPU.7.1 và GPU.7.2 · Lấy mẫu song song và chồng lấp CPU–GPU giữ trọng số trên VRAM · 20/12/2026

**Giữ nguyên runner ROLE48 đang chạy.** Đã triển khai và xác minh độc lập trên khối `T01_degree_A_0` trong các tệp mới dưới `research_notes/M2-GPU12-20261220/`, không sửa đổi bất kỳ tệp khóa nào của ROLE48 hoặc GPU.1–GPU.6.

## Thiết kế

- **GPU.7.1 (`sampling7.py`):**
  - `pair_windows` bảo toàn nguyên vẹn thứ tự gọi RNG của `SplitStream` trong `paired.windows`, thay bộ tra cứu cạnh dương 3-tuple bằng khóa số nguyên song ánh `(h * nr + r) * n + t` và ghi trực tiếp vào bộ đệm phẳng `int32` qua `memoryview`.
  - `ParallelSampler` duy trì pool `spawn` tái sử dụng được (`1..4` worker, hàng đợi `Queue(maxsize=prefetch)` tạo áp lực ngược có giới hạn). Mỗi worker tự gọi `low_priority()` (CPU logic 0/2/4/6, `BelowNormal`), không nạp `numba` hay `cuda`, tự kiểm tra miền chỉ số trước khi gửi về tiến trình chính.
- **GPU.7.2 (`resident7.py`):**
  - `ResidentSession` tái sử dụng `compile_ptx()` và `check()` từ `device.py` (giữ nguyên `transe.cu`, NVRTC `compute_86`, `--fmad=false --prec-div=true --prec-sqrt=true --ftz=false`).
  - Dùng hai stream không chặn (`copy_stream`, `compute_stream`), hai event đồng bộ và bộ đệm đôi pinned host (`cuMemHostAlloc`) + device (`cuMemAlloc`).
  - Tải trọng số `E`, `R` của cả hai nhánh (`base` và `growth`) lên VRAM **đúng 1 lần** trước vòng lặp, chỉ đẩy slot từng cửa sổ qua `cuMemcpyHtoDAsync`, chồng lấp với kernel trên `compute_stream`, và đọc lại `E`, `R`, `loss` **đúng 1 lần** sau cửa sổ cuối. Giữ nguyên chia chunk `max(1, 512 // edges)` để an toàn trước Windows WDDM TDR.

## Đối chiếu tương đương số học

| Kiểm tra | Phạm vi khớp |
|---|---:|
| `pair_windows` so với `paired.windows` và `SplitStream` + `schedule` | 106.290/106.290 slot |
| `ParallelSampler` bất biến theo `(workers, prefetch) ∈ {(1,1),(2,2),(3,2)}` | 100% khớp SHA-256 |
| `ResidentSession` trên fixture `GOLDEN` (1, 10, 100, 400 epoch gồm chunk lẻ 17), bão hòa, vector 0 | 100% khớp bit |
| End-to-end 2 nhánh GPU.7.1+7.2 so với GPU.6 `backend.train` | 100% khớp bit |
| `T01_degree_A_0` trọng số cuối `E`, `R` và `E[old]` so với Python ROLE48 | 42/42 (cả 2 lặp) |
| `T01_degree_A_0` chuỗi loss 10 epoch so với `dev6-cuda.json` và `dev6-numba.json` | 1.680/1.680 (cả 2 lặp) |
| `slots_sha256` GPU.7.1 giữa `w=1` và `w=3` trên 80 cửa sổ | Trùng khớp tuyệt đối |

- `slots_sha256`: `3d7a950b9faaea56a904255f0a59e90d5dc90ef9dfe85fc8903bac05a3e14f7d`
- `final_sha256`: `3cc367a25df111b01aedcd6a37453c9119b280ea472434306223ae8a260a6204`
- `loss_trace_sha256`: `9760e5122c407f77f723487ef31288e3bd930482c1af199661f3ff3ebe9614ff`

## Benchmark trên `T01_degree_A_0` (21 cặp × 400 epoch = 7.366.800 vị trí SGD)

### GPU.7.1 · Lấy mẫu song song thuần túy (80 cửa sổ)

| Cấu hình | Thiết lập (s) | Thời gian thực (s) | CPU worker (s) |
|---|---:|---:|---|
| `w=1, prefetch=2` | 5,02 | 73,62 | 67,13 |
| `w=3, prefetch=2` | 14,92 | 21,90 | 19,34 / 19,48 / 19,56 |

Giảm 3,36× khi tăng từ 1 lên 3 worker; giảm 6,52× so với chi phí lập lịch đơn luồng 142,84 s của GPU.6 CUDA.

### GPU.7.2 · Chồng lấp CPU + GPU giữ trọng số trên VRAM (`w=3, prefetch=2`)

| Phương án | Thiết lập (s) | Thời gian khối (s) | Ghi chú chi tiết |
|---|---:|---:|---|
| Python 10 worker (ROLE48 lịch sử) | Chưa đo | 100,97 | Biên nhận `T01_degree_A_0.json` |
| GPU.6 Numba 2 worker | 29,74 | 116,39 | [dev6-numba.json](dev6-numba.json) |
| GPU.6 CUDA 21 mô hình | 1,45 | 174,58 | 142,84 s lập lịch + 30,10 s cập nhật |
| **GPU.7.2 lần 1** | **0,64** | **23,39** | `init=0,77s`, `host_wait=10,53s`, `gpu_wait=11,65s`, `pack_submit=0,09s`, `final_dtoh=0,35s` |
| **GPU.7.2 lần 2** | *(tái dùng)* | **23,46** | `init=0,80s`, `host_wait=10,37s`, `gpu_wait=11,87s`, `pack_submit=0,09s`, `final_dtoh=0,34s` |

Số lần truyền trên mỗi lặp (42 mô hình, 80 cửa sổ):
- `weight_h2d_transfers = 4` (9.827.328 byte)
- `weight_dtoh_transfers = 4` (9.827.328 byte)
- `slot_h2d_transfers = 80` (147.336.000 byte)
- `loss_dtoh_transfers = 2` (134.400 byte)
- VRAM cấp phát: **14.884.864 byte** (~14,20 MiB); pinned host staging: **2.461.200 byte**/buffer (~2,35 MiB × 2).

## Giới hạn và không ảnh hưởng ROLE48

- Chạy trên máy chia sẻ tài nguyên với tiến trình ROLE48 (ưu tiên `BelowNormal`, giới hạn CPU logic 0/2/4/6). Không coi các số trên là hệ số tăng tốc đối chứng máy rảnh hay dự báo hoàn tất toàn bộ 384 khối.
- Môi trường đo thực tế ghi trung thực trong [dev7-manifest.json](dev7-manifest.json): **CPython 3.12.10** (khác bản 3.12.16 ghi trong manifest lịch sử GPU.5/GPU.6), NumPy 2.2.6, NVRTC 12.9.86, driver 621.14, RTX 2050.
- Đây là bằng chứng tương đương số học và đo hiệu năng trên một khối Dev, **không** chứng nhận cổng khoa học G2/G3 và không thay đổi runner ROLE48 đã khóa.
- Trong lúc chạy benchmark: `.cache/p5/role48.log` tiến bình thường từ khối **140** (`T01_random_A_43`, 5.880 lượt) lên khối **141** (`T01_random_A_44`, 5.922 lượt), `.cache/p5/role48.err` giữ nguyên **0 byte**, toàn bộ 21 tệp mã khóa ROLE48 và tất cả biên nhận GPU.5/GPU.6 giữ nguyên SHA-256.

## Kiểm tra lại

```powershell
$p = "C:\Users\ducan\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONPATH="$PWD/.cache/gpu12/deps;$PWD/src;$PWD/.cache/p2-deps;$PWD/research_notes/M2-B5-20261213/measurement;$PWD/research_notes/M2-GPU12-20261220"
$env:CUDA_PATH="$PWD\.cache\gpu12\deps\nvidia\cuda_nvrtc"
$env:PATH="$env:CUDA_PATH\bin;$env:PATH"
$env:CUDA_CACHE_DISABLE="1"
$env:OPENBLAS_NUM_THREADS="1"
$env:NUMBA_NUM_THREADS="1"
$env:OMP_NUM_THREADS="1"
& $p -B research_notes/M2-GPU12-20261220/verify_gpu7.py
```

[Manifest GPU.7](dev7-manifest.json) · [Biên nhận chi tiết](dev7-cuda.json).
