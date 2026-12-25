# HIER48 · Tái lập P1/P2

[Thiết kế](design.md) · [Báo cáo](../../reports/HIER48-20261220.md) · [Đăng ký](../../reports/figures_c/hier48_20261220/registration.json)

Đăng ký SHA-256 `b47a8794279d03eeca902e3d69a91b89e709b5ae6f60d78caa46ba0d8dc45d3b`. Manifest phân tích SHA-256 `3b36d3fbedb5f811ce2bfcdd0fb2ce9a3b069b9332815a0e85a5bff5a66fa3ec`. Chạy từ gốc kho với môi trường Python 3.12.16, NumPy 2.3.5, Matplotlib và các phụ thuộc QRVAR/B2.2. Các hàm nhập từ QRVAR chỉ gọi mã thống kê. Tệp dữ liệu thực duy nhất dùng để tham số hóa là mechanisms.csv. Trường manifest không áp dụng cho mô phỏng được đặt null. Cây Git có thay đổi khi đăng ký. Mã nguồn và tệp đầu vào được băm riêng.

Kiểm tra tại chỗ bằng PowerShell với Python đã cấu hình.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B research_notes/M2-HIER48-20261220/test_study.py
python -B research_notes/M2-HIER48-20261220/verify.py
```

Tái lập các mảng từ đúng đăng ký bằng bản sao riêng của kho, giữ tệp registration.json trong reports/figures_c/hier48_20261220 và dùng thư mục chưa có đầu ra khác. Đường dẫn đầu ra phân tích và chẩn đoán trong bản sao phải chưa tồn tại. Không xóa hoặc ghi đè lần chạy gốc. Không dùng lệnh register khi tái lập cùng pin. Đăng ký mới có thời gian và pin riêng.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$dir='research_notes/M2-HIER48-20261220'
python -B "$dir/study.py" b47a8794279d03eeca902e3d69a91b89e709b5ae6f60d78caa46ba0d8dc45d3b
python -B "$dir/analyze.py"
python -B "$dir/verify.py"
python -B "$dir/diagnostics.py"
```

Chạy analyze.py trực tiếp như trên. Mã cũ B2.2 cũng nhập một module tên analyze từ thư mục khác. Trình kiểm tra đọc các tệp đầu ra và không nhập module phân tích cục bộ.

Tệp sXX_rYY.npz dùng chỉ số cấu hình và lần lặp bắt đầu từ 0. Cấu hình 0–47 là lưới, 48–59 là nhánh chính, 60 là đối chứng A=0. Mảng values có 8 tổ hợp × 48 khối × 3 đại lượng × 6 phương pháp × 3 nhóm bậc. Đại lượng theo thứ tự là tỷ lệ vượt Q95, tỷ lệ sau dịch, ngưỡng log trung bình. Mảng params chứa 6 tham số sinh A, C, T, V0, V1, V2, sáu ước lượng tương ứng và ba phân vị H0, Hpair, Hfull. Không trộn các nhánh có số lần lặp khác nhau.
