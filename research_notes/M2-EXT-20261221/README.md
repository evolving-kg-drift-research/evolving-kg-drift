# Đối chứng A1 trên WN18RR và LKGE

[Thiết kế](../../docs/M2_EXTERNAL_BENCHMARK_PLAN.md) · [Phê duyệt E0](../../amendments/AMEND-2026-012.yaml) · [D6–D10](../M2-B5-20261213/D6-D10.md)

Các lệnh dưới đây chạy ở gốc kho trên Windows. Dùng CPython 3.12 cho đối chiếu từng bit với backend GPU.7, không đổi môi trường 3.11 của dự án. Không có bước nào gọi runner Production hoặc đọc valid/test. Các archive công khai lấy theo URL đã khóa, nằm trong `outputs/ext_20261221_v1/archives`. Mỗi archive có tệp `<tên>.json` kèm URL, thời điểm nhận và SHA-256. Không thay thế tệp cũ khi chạy lại.

## Môi trường đã dùng

```powershell
$dir = 'research_notes/M2-EXT-20261221'
$env:PYTHONPATH = "$PWD/.cache/gpu12/deps;$PWD/src;$PWD/.cache/p2-deps;$PWD/research_notes/M2-B5-20261213/measurement;$PWD/research_notes/M2-GPU12-20261220"
$env:CUDA_PATH = "$PWD\.cache\gpu12\deps\nvidia\cuda_nvrtc"
$env:PATH = "$env:CUDA_PATH\bin;$env:PATH"
$env:CUDA_CACHE_DISABLE = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:NUMBA_NUM_THREADS = '1'
python -B "$dir/test_ext.py"
python -B "$dir/test_evaluate.py"
python -B "$dir/verify_gpu.py"
```

Các thư viện CUDA và NumPy theo [GPU.1–2](../M2-GPU12-20261220/README.md). Dùng PyArrow 26.0.1 cho Parquet trong môi trường này. `verify_gpu.py` chạy fixture độc lập. Tệp này kiểm tra lịch lấy mẫu, ma trận thực thể, quan hệ và loss. Chạy lại bằng tiến trình mới để so digest. Test tích hợp dùng thêm các thư mục chỉ dành cho test.

```powershell
$env:PYTHONPATH += ";$PWD/.cache/ext-deps;$PWD/.cache/p5/deps;$PWD/.cache/p3-deps"
python -B -m pytest -q -p no:cacheprovider tests/scientific/test_centered_cosine_estimand.py tests/test_drift_crossfit.py tests/test_hard_invariants.py "$dir/test_ext.py" "$dir/test_evaluate.py" research_notes/M2-B5-20261213/measurement/planning/test_controls.py research_notes/M2-B5-20261213/measurement/test_a1_closure.py
.venv/Scripts/ruff.exe check research_notes/M2-EXT-20261221
```

## Trình tự và điểm dừng

1. **E1, chỉ tạo lần đầu**. `prepare.py` xác minh hai archive, tạo Parquet và từ điển ID, tính số gia Hamilton nguyên, dựng hai họ tổng hợp và kiểm tra đủ 4 đích mỗi bậc trước khi học. Tệp `catalog.json` lưu hash cho từng khối. Giá trị chuẩn E1 được ghim trong `execute.py`. `execute.py E1 e1` ghi biên nhận sau kiểm kê. Không tự cập nhật hash nếu tái tạo khác kết quả.
2. **E2, đo thử**. Chạy `execute.py E2 <run_id_mới>` để đăng ký. Kiểm tra SHA-256 của `registration.json` và lưu riêng trước khi gọi `execute.py run <run_id> --pin <sha256>`. Lưu theo từng lô gồm hai khối. Nếu dừng giữa các lô, cùng lệnh sẽ đối chiếu hash trước khi dùng lại lô cũ. Nếu tệp chưa hoàn tất, giữ nguyên toàn bộ thư mục và đăng ký lần mới. Không nối vào lượt đã có manifest hoàn tất.
3. **Đối chiếu E2**. `evaluate.py <run_id> <analysis_id_mới> <sha256>` xác minh nguồn, hash hai lần chạy, lịch, 45 fold cho từng so sánh và tính lại LTO trên mẫu cố định. Lưu thời gian, không xuất chỉ số hiệu quả drift từ pilot. `bench_lto.py <id_mới>` so với hàm chuẩn trên dữ liệu giả lập, dùng cỡ nhóm từ E1. Đánh giá thời gian cho E3 chỉ gồm WN18RR, FACT S1 và RELATION S1. S5 chỉ đo tài nguyên.
4. **E3 là lệnh riêng**. Không có cơ chế tự chuyển sau E2. Bản duyệt E2 phải chỉ rõ `ready`, hash `catalog`, `sources` và hash `manifest` của E2. Sau quyết định mở E3, đăng ký bằng `execute.py E3 <run_id_mới> --review <đường_dẫn_bản_duyệt>`. Dùng pin của E3 để chạy và phân tích. Giữ 16 khối × 6 nhánh × 3 seed cho từng bộ, 400 epoch. Chấm riêng 57 ô chính, kèm các chỉ tiêu mô tả và điều kiện thiếu bằng chứng. Không tự mở E4, B1 hoặc panel.

## Phân biệt thay đổi kỹ thuật và khoa học

- **EXT-001**. Mỗi mô hình có miền RNG gồm chặng, bộ, khối và nhánh. Dùng các luồng từ A1 và một seed gốc trong 13/37/101. Lặp lại pilot dùng cùng lịch, còn E3 có miền độc lập.
- **EXT-002**. Một cửa sổ bằng một epoch, giới hạn lô theo bộ nhớ trống, chừa 768 MiB, trần vùng làm việc 2 GiB. CPU chuẩn bị epoch tiếp theo qua pipe khi GPU cập nhật. Mỗi kernel chạy tối đa 4.096 bước liên tiếp, mang tổng loss FP64 qua các lần gọi trong epoch, không đổi thứ tự SGD. Dừng khi một lần gọi kèm đồng bộ đạt 1,5 giây. Không thay cấu hình WDDM. Dung lượng workspace tính từ các cấp phát, không gồm driver hay ứng dụng khác.
- **EXT-003**. Với mẫu bỏ một ID, trung vị còn lại chỉ có tối đa ba giá trị. Tính vector thống kê thứ tự sau loại trừ cho mỗi trung vị riêng, gồm trung vị độ lệch tuyệt đối. Giữ quy tắc Q95, MAD thô, 1,4826 và ε. Chi phí mỗi nhóm từ sắp xếp lặp lại theo từng ID xuống O(n log n).
- **EXT-004**. Kiểm tra đủ 12 đích, liều làm tròn lên, sự bảo toàn bậc theo từng hướng và nhãn, số cạnh bị đổi, đối tác AUROC. Nếu thiếu, trả lỗi trước khi học.
- **EXT-005**. Tách đăng ký, chạy và phân tích. Mỗi checkpoint gắn với pin, bộ, nhánh lô và lượt qua hash, ghi độc quyền. Kiểm tra lại trước phân tích. Số liệu kỹ thuật và thí nghiệm ngoài được giữ tách biệt khỏi các artifact Dev cũ.
