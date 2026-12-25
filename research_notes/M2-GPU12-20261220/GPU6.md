# GPU.6 · Đối chiếu một khối ROLE48 · 20/12/2026

**Giữ nguyên runner ROLE48 đang chạy.** Hai backend tái tạo đúng trọng số cuối của khối T01_degree_A_0. Chưa có bằng chứng về lợi ích thời gian khi chuyển giữa lượt hoặc chạy lại.

## Phạm vi kiểm chứng

Chọn trước khối đầu tiên theo thứ tự khóa trong [run.py](../M2-ROLE48-20261220/run.py). [Chương trình GPU.6](gpu6.py) kiểm tra SHA-256 đăng ký, 21 tệp mã và manifest Dev. Dùng T01 làm đồ thị nền với 296 nút và 291 cạnh, T02 để tính số nút mới và số cạnh tăng theo từng quan hệ. Tạo lại bảy đồ thị tăng trưởng thiên về bậc, mỗi đồ thị 599 nút và 586 cạnh. Từng cặp dùng chính miền RNG đã đăng ký và seed 13, 37, 101. Băm kế hoạch gồm thứ tự 42 công việc trước khi ghép theo miền và seed để tăng tốc. Hash kế hoạch khớp đăng ký.

Mỗi backend mới chạy một lần, 42 mô hình × 400 epoch, tổng cộng 7.366.800 vị trí SGD mỗi backend. TransE-L2 FP64, 64 chiều, batch SGD 1, margin 2, learning rate 0,01. Ghép 21 mô hình theo nhánh base hoặc growth trên CUDA, mỗi mô hình có một block 64 luồng. Dùng 80 cửa sổ, mỗi cửa sổ 10 epoch của một nhánh. Quy tắc lấy mẫu ghép cặp ghi trong [GPU.4.2](GPU42.md). Hai worker Numba mỗi lần nhận một cặp có chung seed và miền. Trả kết quả theo nhãn và seed, không phụ thuộc thứ tự worker hoàn thành.

| Đối chiếu | Phạm vi khớp |
|---|---:|
| Hash toàn bộ ma trận thực thể cuối với Python | 42/42 trên mỗi backend |
| Hash toàn bộ ma trận quan hệ cuối với Python | 42/42 trên mỗi backend |
| Hash thực thể ID cũ đúng thứ tự với NPZ đã lưu | 42/42 trên mỗi backend |
| Hash thực thể, quan hệ và đoạn loss 10 epoch giữa Numba và CUDA | 1.680/1.680 mốc |

Mỗi mốc băm riêng ba mảng float64 little-endian theo thứ tự C. SHA-256 chung của chuỗi kiểm tra là `c1dff44f1f66b23707f1f34f2600f270527987eeb2366d825c0058dcf1e45dec`. So sánh Python dựa trên [biên nhận gốc](../../outputs/role48_dev_20261220_v1/T01_degree_A_0.json) và ma trận lưu cuối. Python không lưu loss và trọng số trung gian. Không suy rộng sang các khối khác, phiên bản khác hoặc mọi lần khởi chạy. Không tính alignment, drift, cờ EB hay bất kỳ điểm sàng lọc nào.

## Benchmark và giới hạn

| Phương án | Thiết lập riêng (s) | Xử lý khối (s) | Nguồn |
|---|---:|---:|---|
| Python 10 worker | Chưa đo | 100,97 | Từ lúc job đầu bắt đầu đến lúc job cuối kết thúc trong biên nhận lịch sử |
| Numba 2 worker | 29,74 | 116,39 | [Đo lại](dev6-numba.json) |
| CUDA 21 mô hình đồng thời | 1,45 | 174,58 | [Đo lại](dev6-cuda.json) |

Windows BelowNormal và CPU logic 0/2/4/6 chỉ áp dụng cho hai phép đo mới. Chạy lần lượt trên máy đang huấn luyện ROLE48. Thời gian xử lý gồm khởi tạo, lập lịch, cập nhật, băm mốc và thu kết quả. Loại thời gian dựng đồ thị, xác minh trước/sau và ghi biên nhận. Python dùng lịch 10 worker và không băm mốc trung gian. Hai phép đo mới không chạy đồng thời và tải nền thay đổi. Không dùng ba số trên làm hệ số tăng tốc đối chứng hay dự báo hoàn tất.

CUDA mất 142,84 giây lập lịch và đóng gói trên máy chủ (81,8%), 30,10 giây cập nhật gồm truyền, kiểm tra, đồng bộ và chờ hệ điều hành. Vùng đệm lớn nhất 9.011.200 byte (8,59 MiB), không gồm context và driver. Numba mất tổng cộng 81,22 giây CPU của các tác vụ trên hai worker. Không cộng các khoảng thời gian thực chồng lấp của worker để suy ra thời gian khối. CUDA mất khoảng 1,50 lần thời gian xử lý của Numba trong lượt này.

## Quyết định chuyển backend

1. Tiếp tục ROLE48 như đăng ký. Runner kiểm tra binding và lịch khi resume. Thay mã hoặc môi trường làm thay đổi liên kết đã khóa. Không dùng hai biên nhận GPU.6 thay cho kết quả khối sản xuất.
2. Nếu thử chuyển tiếp ở một lần đăng ký riêng, cần lưu nguồn gốc các khối cũ, ranh giới chuyển, hash mã và môi trường từng backend, và kiểm tra cả T02, nhánh random và các replica trước khi gộp. Muốn toàn bộ lượt dùng GPU thì chạy lại riêng từ đầu. Cả hai phương án cần quyết định mới.
3. Ưu tiên thử tái sử dụng pool Numba và chuẩn bị lịch song song có giới hạn cho CUDA sau khi máy rảnh. Đo lặp trên cùng ngân sách CPU, giữ FP64, D6–D10 và kiểm tra hash. Với chi phí cập nhật giữ nguyên, để bằng 116,39 giây chỉ nhờ tối ưu lập lịch cần giảm khoảng 58,19 giây, tương đương 40,7% phần lập lịch trong phép đo này.

## Kiểm tra lại

[Manifest GPU.6](dev6-manifest.json) ghi nguồn gốc, cấu hình và hash biên nhận. Chạy [bộ kiểm tra độc lập](verify_gpu6.py) từ gốc kho với Python có NumPy trong môi trường GPU.5. Lệnh mặc định chỉ đọc.

```powershell
& $p -B research_notes/M2-GPU12-20261220/verify_gpu6.py
```

Ruff toàn kho qua. Không ghi vào thư mục đầu ra ROLE48, không thay đổi 21 tệp đã khóa hoặc tiến trình chính. Quan sát log tăng từ 41 lên 45 khối hoàn tất, PID 20516 và 3476 còn hoạt động, đủ 10 worker, tệp lỗi trống. Tác động do dùng chung tài nguyên chưa được đo riêng. Chỉ xác minh tương đương số học trong phạm vi trên, không chứng nhận cổng khoa học.
