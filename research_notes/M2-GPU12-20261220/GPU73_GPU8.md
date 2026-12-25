# GPU.7.3 và GPU.8 · Kiểm chứng 8/8 tổ hợp, đối chiếu Python 3.12 và chuẩn bị chuyển ROLE48 sang GPU · 20/12/2026

**Không ảnh hưởng tiến trình ROLE48 đang chạy.** Toàn bộ mã mới nằm dưới `research_notes/M2-GPU12-20261220/`. Không ghi vào `outputs/`, không sửa 21 tệp khóa ROLE48, không sửa các tệp GPU.1–GPU.7.2, không sửa `decisions/decision_log.jsonl` hay `amendments/`.

## 1. GPU.7.3 · Tương đương từng bit trên 8/8 tổ hợp ROLE48

Tổ hợp `T01_degree_A_0` đã xác minh trong [GPU7.md](GPU7.md). [gpu73.py](gpu73.py) chạy nốt **7 tổ hợp còn lại** trong cùng một `ParallelSampler(workers=3, prefetch=2)` và một `resident_session()` duy nhất (tự mở rộng bộ đệm VRAM từ ~14,20 MiB ở T01 lên ~22,46 MiB ở T02 mà không lỗi).

| Khối | VRAM (byte) | Pinned (byte) | CUDA wall (s) | Đối chiếu | Kết quả |
|---|---:|---:|---:|---|---|
| `T01_degree_A_0` *(GPU.7.2)* | 14.884.864 | 2.461.200 | 23,39 / 23,46 | ROLE48 `3.12.16` + GPU.6/Numba | 42/42 trọng số, 1.680/1.680 loss |
| `T01_degree_B_0` | 14.884.864 | 2.461.200 | 23,20 | ROLE48 `3.12.16` | 42/42 trọng số |
| `T01_random_A_0` | 14.884.864 | 2.461.200 | 22,94 | ROLE48 `3.12.16` | 42/42 trọng số |
| `T01_random_B_0` | 14.884.864 | 2.461.200 | 22,80 | ROLE48 `3.12.16` | 42/42 trọng số |
| `T02_degree_A_0` | 23.550.976 | 3.670.800 | 35,59 | Numba (68,33 s) + Python `a.train_worker` | 42/42, 1.680/1.680 loss, 2/2 Python |
| `T02_degree_B_0` | 23.550.976 | 3.670.800 | 43,08 | Numba (69,33 s) + Python `a.train_worker` | 42/42, 1.680/1.680 loss, 2/2 Python |
| `T02_random_A_0` | 23.550.976 | 3.670.800 | 40,74 | Numba (58,19 s) + Python `a.train_worker` | 42/42, 1.680/1.680 loss, 2/2 Python |
| `T02_random_B_0` | 23.550.976 | 3.670.800 | 37,62 | Numba (64,60 s) + Python `a.train_worker` | 42/42, 1.680/1.680 loss, 2/2 Python |

Mỗi khối đều đạt bất biến giữ trọng số trên VRAM: `weight_h2d = 4`, `weight_dtoh = 4`, `slot_h2d = 80`, `loss_dtoh = 2`, 3 worker lấy mẫu độc lập.

## 2. Đối chiếu hai phiên bản Python (`3.12.10` ↔ `3.12.14` ↔ archive `3.12.16`)

Trên máy hiện tại có hai bản CPython 3.12 chạy trực tiếp:
- `C:\Users\ducan\AppData\Local\Programs\Python\Python312\python.exe` → **CPython 3.12.10**
- `C:\Users\ducan\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe` → **CPython 3.12.14**
- Bản ghi lịch sử trong `outputs/role48_dev_20261220_v1/` được tạo bằng **CPython 3.12.16** *(không có tệp thực thi 3.12.16 ở các đường dẫn chuẩn nên đối chiếu trực tiếp qua 4 archive block-0 đã khóa).*

| Hạng mục đối chiếu | `3.12.10` | `3.12.14` | Archive `3.12.16` |
|---|---|---|---|
| Fixture `GOLDEN` (1, 10, 100, 400 epoch; Python/Numba/CUDA) | 4/4 khớp | 4/4 khớp | 4/4 khớp |
| Lịch khóa 8/8 tổ hợp (`registration.json["schedule"]`) | 8/8 khớp | 8/8 khớp | 8/8 khớp |
| Hash khởi tạo `_id_vector` (`T01_random_A_0`, `T02_degree_A_0`) | khớp | khớp | — |
| 4 mô hình Python thuần `a.train_worker` (400 epoch) | 4/4 khớp | 4/4 khớp | — |
| `T01_random_A_0` CUDA (42 mô hình + 1.680 mốc loss) | `a37d82197e662ba5...` (27,70 s) | `a37d82197e662ba5...` (30,73 s) | **42/42 khớp** |
| `T02_degree_A_0` CUDA (42 mô hình + 1.680 mốc loss) | `d51158ec10ea9b70...` (49,43 s) | `d51158ec10ea9b70...` (36,89 s) | khớp `dev73-cuda.json` |

## 3. GPU.8 · Bộ đăng ký chuyển ROLE48 sang GPU.7.2

Đã triển khai [role48_gpu.py](role48_gpu.py), [verify_gpu8.py](verify_gpu8.py), bản nháp [AMEND-2026-011-DRAFT.yaml](AMEND-2026-011-DRAFT.yaml) (`DRAFT_PENDING_OWNER_APPROVAL`) và hướng dẫn [ROLE48_GPU_REGISTRATION_PLAN.md](ROLE48_GPU_REGISTRATION_PLAN.md).

Kết quả preflight cô lập trong `.cache/gpu12/preflight_gpu8_tmp/` (tự dọn sạch sau khi chạy):
- **384/384 lịch khóa** giống hệt `outputs/role48_dev_20261220_v1/registration.json`.
- **4/4 chốt an toàn** đạt: chặn ghi vào `outputs/role48_dev_20261220_v1`, chặn `preflight` trong `outputs/`, chặn ghi đè thư mục tồn tại, chặn sai `--pin`.
- **`fresh` preflight:** `T01_degree_A_0` (25,50 s) và `T02_degree_A_0` (38,85 s) khớp 42/42 trọng số và đúng bộ đếm `4/4/80/2`.
- **`handoff` preflight (`boundary=1`):** mang `T01_degree_A_0.npz` khớp từng byte với bản gốc CPU, huấn luyện `T01_degree_B_0` trên GPU (22,68 s) khớp 42/42 trọng số ROLE48.

## 4. Giới hạn và trạng thái chứng nhận

- Mọi phép đo GPU.7.3 và GPU.8 chạy với `BelowNormal` và CPU logic 0/2/4/6 trên máy đang chia sẻ tài nguyên với ROLE48. Chưa có số liệu máy rảnh.
- **Chưa** đăng ký chính thức, **chưa** ghi `decision_log.jsonl`, **chưa** tạo thư mục `outputs/role48_gpu_*`, **chưa** dừng hay đổi tiến trình ROLE48 đang chạy.
- Tương đương số học trên 8/8 tổ hợp không thay thế cho việc chạy đủ 384 khối hoặc chứng nhận cổng khoa học G2/G3.

## 5. Manifest và kiểm tra lại

- [dev73-manifest.json](dev73-manifest.json) · [dev73-cuda.json](dev73-cuda.json) · [dev73-py31210.json](dev73-py31210.json) · [dev73-py31214.json](dev73-py31214.json)
- [dev8-manifest.json](dev8-manifest.json) · [dev8-preflight.json](dev8-preflight.json)
- Kiểm tra chỉ đọc: `verify_gpu73.py` và `verify_gpu8.py --audit-only`.
