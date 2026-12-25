# GPU.1 và GPU.2 · TransE-L2 trên fixture

Ngày 20/12/2026 · IMPLEMENTED và TESTED trên Windows x64. Chưa EXECUTED hay VERIFIED trên dữ liệu Dev. Không thay đổi runner hoặc đăng ký ROLE48.

## GPU.1 · Hợp đồng tính toán

`backend.train(E, R, slots)` mặc định dùng CUDA và báo lỗi nếu CUDA thất bại. Chỉ dùng Numba CPU khi truyền rõ `backend="numba"`. E và R là float64 liên tục theo chiều cuối, kích thước (số mô hình, số hàng, 64). Hàm sao chép đầu vào và trả về E, R và loss trung bình từng epoch. Mỗi mô hình có trạng thái riêng. Dùng `schedule` cho từng seed rồi ghép bằng np.stack. Không đưa lịch lấy mẫu chưa kiểm tra vào kernel.

- CPU khởi tạo theo ID và tạo lịch từ SplitStream của A1. Thứ tự mỗi epoch xuất phát từ danh sách cạnh gốc. Tối đa 100 lần thử cho mỗi vị trí. Mã −1 giữ vị trí trong mẫu số khi không tìm thấy cạnh âm.
- CUDA dùng một block 64 luồng cho một mô hình. Mỗi luồng cập nhật một tọa độ. Các bước SGD giữ nguyên thứ tự, batch size 1, margin 2, learning rate 0,01. Trọng số nằm trên GPU qua các lần gọi kernel. Cập nhật quan hệ, thực thể, chuẩn hóa và cộng loss đều trên GPU.
- Một luồng cộng bù theo thứ tự 64 tọa độ như CPython 3.12. Tắt FMA và fast math. Giữ từng phép cộng trừ khi hai chỉ số cùng trỏ đến một hàng.
- Đích NVRTC compute_86. Thiết kế ưu tiên đối chiếu chính xác. Lịch đầy đủ tốn 20 byte mỗi cạnh mỗi epoch mỗi mô hình, chưa tính bản sao và trọng số. Với đồ thị lớn cần đánh giá VRAM và thời gian mỗi kernel trên Windows trước khi dùng.

## GPU.2 · Chạy lại

Mở PowerShell riêng ở thư mục gốc. Dùng CPython 3.12.16 x64 qua biến $p trỏ đến python.exe. Máy kiểm thử dùng thư mục .cache/p2-deps có sẵn PyArrow 26.0.1 để import A1. Nếu chưa có, cài đúng bản vào cùng thư mục deps riêng. Chỉ chạy dòng uv khi cần tạo môi trường mới.

```powershell
uv pip install --python "$p" --target .cache/gpu12/deps numba==0.61.2 numpy==2.2.6 llvmlite==0.44.0 nvidia-cuda-nvrtc-cu12==12.9.86 cuda-bindings==12.9.4 cuda-pathfinder==1.10.1
$env:PYTHONPATH="$PWD/.cache/gpu12/deps;$PWD/src;$PWD/.cache/p2-deps;$PWD/research_notes/M2-B5-20261213/measurement"
$env:CUDA_PATH="$PWD\.cache\gpu12\deps\nvidia\cuda_nvrtc"
$env:PATH="$env:CUDA_PATH\bin;$env:PATH"
$env:CUDA_CACHE_DISABLE="1"
$env:OPENBLAS_NUM_THREADS="1"
$env:NUMBA_NUM_THREADS="1"
$env:OMP_NUM_THREADS="1"
& $p -B research_notes/M2-GPU12-20261220/verify_fixture.py
```

RTX 2050, driver 621.14. Hai tiến trình Python chạy lần lượt đều qua 4/4 bài kiểm tra. Mỗi backend chạy hai lần mỗi fixture. So từng bit của E, R và chuỗi loss với TransEModel.train_epoch dùng list Python. Ba seed 13, 37, 101. Fixture chính có 6 thực thể, 2 quan hệ, 6 cạnh gồm cạnh tự nối. Kiểm tra thêm đồ thị bão hòa, vector 0, dữ liệu lỗi và tính bất biến đầu vào.

Các hash chuẩn trong verify_fixture.py lấy từ Python ở 1, 10, 100, 400 epoch. SHA-256 ghép byte E, R, loss theo thứ tự C và thứ tự seed trên. Mốc 400 là `b1db3aee51f7fad2835d40835219bf03859dfc6e0b5282602bead20f77a86863`. Khi lệch cần điều tra lần cập nhật đầu tiên gây sai khác. Không tự thay hash.

## Trước khi chuyển lượt huấn luyện mới sang GPU

Đo riêng chi phí tạo lịch, biên dịch, truyền bộ nhớ và huấn luyện. So thông lượng toàn quy trình với CPU đa tiến trình trên cùng khối lượng, đo cả lần đầu và khi đã biên dịch. Thử các lô mô hình độc lập vừa VRAM. Xác minh lặp lại trên đồ thị đại diện trong lượt riêng được phép, ghi phiên bản driver, mã kernel, tùy chọn biên dịch, thiết bị, seed và hash đầu ra. Giữ nguyên D6–D10 và tách biệt artifact CPU hiện tại. Chưa có số liệu tăng tốc hoặc bằng chứng tương đương trên toàn bộ ROLE48.
