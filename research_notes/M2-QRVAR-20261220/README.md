# QRVAR · Khảo sát độc lập trên khoảng cách tổng hợp

[Thiết kế](design.md) · [Đăng ký](../../reports/figures_c/qrvar_20261220/registration.json) · [Báo cáo](../../reports/QRVAR-20261220.md)

Chạy từ gốc kho bằng Python 3.12.16 và NumPy 2.3.5 với OPENBLAS_NUM_THREADS=1. Cần môi trường có các phụ thuộc B2.2 và Matplotlib. Các hàm QR và EB được nhập trực tiếp, không gọi hàm đọc dữ liệu KG. Lệnh kiểm tra chỉ đọc đầu ra, không ghi đè.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
python -B research_notes/M2-QRVAR-20261220/simulate.py test
python -B research_notes/M2-QRVAR-20261220/verify.py
```

Trình tự đã thực thi dưới đây chỉ dành cho bản sao riêng chưa có thư mục đầu ra. Mỗi đăng ký mới có thời gian, đường dẫn và mã băm riêng. Đối chiếu mã băm nguồn tương đối và thông số với đăng ký gốc trước khi chạy. Trình kiểm chứng verify.py cố định mã đăng ký gốc và yêu cầu các đường dẫn gốc trên máy chạy. Khi di chuyển kho, cần ánh xạ lại đường dẫn tuyệt đối trong trình kiểm chứng, bảo toàn tệp đăng ký.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$pin = python -B research_notes/M2-QRVAR-20261220/simulate.py register
python -B research_notes/M2-QRVAR-20261220/simulate.py $pin
python -B research_notes/M2-QRVAR-20261220/summary.py $pin
python -B research_notes/M2-QRVAR-20261220/figure.py
```

Tệp trialNNN.npy lưu 8 tổ hợp × 48 khối × 3 đại lượng × 3 phương pháp × 3 bậc. Chỉ số NNN bằng 64 nhân chỉ số kịch bản cộng chỉ số lặp, bắt đầu từ 0. Thứ tự tổ hợp theo cỡ mẫu, tương quan và replica. Ba đại lượng là tỷ lệ cờ âm, tỷ lệ cờ sau dịch và trung bình ngưỡng log. Xem thứ tự các chiều trong registration.json. Ngưỡng, tỷ lệ và mẫu số dùng đơn vị gốc, chưa nhân 100. Trường hash cho snapshot, truy vấn và ánh xạ được ghi null vì không dùng dữ liệu đó.
