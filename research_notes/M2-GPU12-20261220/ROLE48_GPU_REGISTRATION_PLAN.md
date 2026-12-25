# GPU.8 · Kế hoạch đăng ký chuyển ROLE48 sang GPU.7.2

> Trạng thái: **CHUẨN BỊ SẴN — CHỜ PHÊ DUYỆT**. Không sửa `outputs/role48_dev_20261220_v1`, `amendments/`, `decisions/decision_log.jsonl` hoặc tiến trình ROLE48 đang chạy.

## 1. So sánh ba phương án

| Phương án | Hành động | Bảo toàn lịch sử | Rủi ro | Ghi chú thực thi |
|---|---|---|---|---|
| **A · `handoff`** *(khuyến nghị nếu muốn tiết kiệm thời gian ngay)* | Dừng CPU sạch tại ranh giới khối liên tiếp `N` đã lưu đủ `.npz/.json`, chép bất biến `[0..N-1]` với provenance kép, chạy `[N..383]` bằng GPU.7.2 vào thư mục mới | Giữ nguyên bản gốc CPU chỉ đọc | Thấp (đã preflight byte-exact ở `boundary=1`) | Cần ghi rõ `source_registration_sha256`, `boundary_index`, cả hai môi trường Python/GPU |
| **B · `fresh`** | Chạy mới đủ 384 khối bằng GPU.7.2 vào thư mục mới `outputs/role48_dev_20261220_gpu_fresh_v1` | Giữ trọn hai archive độc lập | Rất thấp (một backend duy nhất) | Chỉ nên chạy khi máy rảnh hoặc đã dừng CPU để không tranh CPU/RAM |
| **C · Giữ nguyên CPU** | Tiếp tục chạy `outputs/role48_dev_20261220_v1` theo AMEND-2026-010 | Đã khóa | Bằng 0 | Không phát sinh sửa đổi hồ sơ |

## 2. Căn cứ tương đương trước đăng ký

- **GPU.7.1 + GPU.7.2:** khớp từng bit trên `T01_degree_A_0` (`42/42` ROLE48, `1.680/1.680` loss GPU.6/Numba).
- **GPU.7.3:** kiểm chứng nốt 7 tổ hợp còn lại (`T01_degree_B_0`, `T01_random_A/B_0`, `T02_degree_A/B_0`, `T02_random_A/B_0`) đạt **8/8** tổ hợp ROLE48.
- **Đa phiên bản Python:** đối chiếu chéo `CPython 3.12.10` ↔ `CPython 3.12.14` ↔ archive ROLE48 `CPython 3.12.16` (xem [GPU73_GPU8.md](GPU73_GPU8.md)).
- **GPU.8 Preflight:** khớp **384/384** lịch khóa với `registration.json`, 4 chốt an toàn chặn ghi đè, chạy thử cả `fresh` và `handoff` ngoài `outputs/` (xem [dev8-preflight.json](dev8-preflight.json)).

## 3. Lệnh đăng ký và thực thi sau khi được phê duyệt

### Môi trường chung

```powershell
$p = "C:\Users\ducan\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONPATH="$PWD/.cache/gpu12/deps;$PWD/src;$PWD/.cache/p2-deps;$PWD/research_notes/M2-B5-20261213/measurement;$PWD/research_notes/M2-GPU12-20261220"
$env:CUDA_PATH="$PWD\.cache\gpu12\deps\nvidia\cuda_nvrtc"
$env:PATH="$env:CUDA_PATH\bin;$env:PATH"
$env:CUDA_CACHE_DISABLE="1"
$env:OPENBLAS_NUM_THREADS="1"
$env:NUMBA_NUM_THREADS="1"
$env:OMP_NUM_THREADS="1"
```

### Phương án A · Handoff tại ranh giới `N` (chỉ sau khi dừng CPU sạch)

```powershell
& $p -B research_notes/M2-GPU12-20261220/role48_gpu.py register `
  --out outputs/role48_dev_20261220_gpu_handoff_v1 `
  --mode handoff `
  --source outputs/role48_dev_20261220_v1
# Ghi registration_sha256 in ra vào decisions/decision_log.jsonl trước khi execute:
& $p -B research_notes/M2-GPU12-20261220/role48_gpu.py execute `
  --out outputs/role48_dev_20261220_gpu_handoff_v1 `
  --pin <REGISTRATION_SHA256> `
  --normal-priority
```

### Phương án B · Fresh 384 khối

```powershell
& $p -B research_notes/M2-GPU12-20261220/role48_gpu.py register `
  --out outputs/role48_dev_20261220_gpu_fresh_v1 `
  --mode fresh
# Ghi registration_sha256 in ra vào decisions/decision_log.jsonl trước khi execute:
& $p -B research_notes/M2-GPU12-20261220/role48_gpu.py execute `
  --out outputs/role48_dev_20261220_gpu_fresh_v1 `
  --pin <REGISTRATION_SHA256> `
  --normal-priority
```

## 4. Mẫu bản ghi `decisions/decision_log.jsonl` (chỉ ghi sau khi chủ dự án duyệt)

```json
{"decision_id":"role48_gpu_migration_20261220","depends_on":["role48_dev_20261220"],"approved_by":"project_owner_via_chat","recorded_at_real":"<ISO_UTC+7>","prior_log_sha256":"<SHA256_OF_PREVIOUS_LINE>","scope":"pre_W7_independent_negative_Dev_T01_T02_gpu_backend","status":"APPROVED","amendment":"amendments/AMEND-2026-011.yaml","mode":"<handoff|fresh>","source_registration_sha256":"46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c","boundary_index":"<N_or_null>","registration":"<NEW_REGISTRATION_PATH>","registration_sha256":"<NEW_PIN>","decision":"Migrate ROLE48 execution backend to verified GPU.7.2 keeping all 384 schedules and D6-D10 unchanged."}
```
