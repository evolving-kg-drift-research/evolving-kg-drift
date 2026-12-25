# P3.0 và P3.1 · Tái lập

[Thiết kế](design.md) · [Báo cáo](../../reports/P3-ROLE48-20261220.md) · [Đăng ký](../../reports/figures_c/p3shock_20261220/registration.json)

Đăng ký SHA-256 `58eaa217c4929194cf65391b814eeb3f4e9e68f3075e416e9306ab2ccfb1b60b`. Manifest phân tích SHA-256 `e90e36a6f7d3794a65d9d310c58b397e9479e677ced5e8cc1da4d57839fe6a81`.

Chạy từ gốc kho với môi trường QRVAR/HIER48, Python 3.12.16, NumPy 2.3.5, Matplotlib. Đường dẫn đầu vào tổng hợp ROLE48 được cố định trong M2-HIER48-20261220/study.py. Snapshot, ánh xạ và panel không dùng nên hash tương ứng là null. Trạng thái cây Git có thay đổi khi đăng ký. Các tệp tham gia mô phỏng được băm trong registration.json. Phần sinh dữ liệu được khóa trước khi chạy. Các chương trình lập bảng và chẩn đoán hoàn thành riêng, băm trong manifest phân tích và manifest chẩn đoán.

Kiểm tra dữ liệu có sẵn bằng PowerShell.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$dir = 'research_notes/M2-P3SHOCK-20261220'
python -B "$dir/test_p3.py"
python -B "$dir/verify_p3.py"
```

Để tái lập từ đầu, dùng bản sao riêng của kho có cùng phiên bản tệp đầu vào. Trong bản sao này thư mục reports/figures_c/p3shock_20261220 chỉ chứa registration.json gốc, các thư mục có hậu tố _analysis và _diagnostics chưa tồn tại. Không xóa hoặc ghi đè kết quả cũ. Lệnh register tạo mã băm mới theo thời gian nên không dùng cho tái lập cùng đăng ký.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$dir = 'research_notes/M2-P3SHOCK-20261220'
python -B "$dir/p3sim.py" 58eaa217c4929194cf65391b814eeb3f4e9e68f3075e416e9306ab2ccfb1b60b
python -B "$dir/summarize.py"
python -B "$dir/verify_p3.py"
python -B "$dir/diagnostics.py"
```

Tệp shockNNN.npz và idNNN.npz đại diện cho từng lần lặp ghép cặp. Hậu tố chỉ số 0–7 của khóa trong NPZ biểu thị tổ hợp theo design.md. Các mảng eb, qr, reference có trục phương án × 48 khối × 3 bậc, ghi số cờ. events ghi chỉ báo khối/cặp theo cơ chế. hub_flags và hub_u có trục phương án × 48 khối × số ID cao. q_error là sai khác ngưỡng QR với tham chiếu lý thuyết bình quân trong nhóm cao. clipped ghi số giá trị chặn biên. Chỉ số lần lặp và chỉ số tổ hợp bắt đầu từ 0.

Thư mục _analysis lưu bảng CSV ở đơn vị gốc trước khi nhân 100. g là tổ hợp, k là bậc, r là lần lặp. Các cột _se là sai số Monte Carlo. Trong _diagnostics/shock_check.csv, hậu tố 01 nghĩa là không có xung hiệu chuẩn nhưng có xung đánh giá, 10 là ngược lại. Cột tỷ lệ để trống nếu không có sự kiện tương ứng. Tương quan không xác định khi phương sai bằng 0 được ghi nan, không quy thành 0.
