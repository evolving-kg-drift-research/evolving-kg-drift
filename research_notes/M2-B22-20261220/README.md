# B2.2 · Tái lập phân tích Dev và các thí nghiệm tổng hợp

[Thiết kế toán học và kết quả](../../reports/B2-2-20261220.md) · [Phụ lục mô phỏng](../../reports/B2-2-simulation-20261220.md)

Chạy tại gốc dự án, Python 3.12.16 với NumPy 2.3.5, PyArrow 26.0.1, SciPy, Matplotlib và pytest. Phiên bản nằm trong từng manifest. Không thêm src vào PYTHONPATH để tránh che thư viện chuẩn statistics. Cần các tệp B1 Dev cục bộ. Mã không gọi runner huấn luyện. Dùng tên thư mục đầu ra mới, giữ nguyên các bản cũ.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$m = 'research_notes/M2-B22-20261220'
python -B -m pytest -q -o pythonpath= "$m/test_models.py"
python -B "$m/trial.py" outputs/b22_dev_replay01
python -B "$m/verify.py" outputs/b22_dev_replay01
python -B "$m/precision.py" outputs/b22_precision_replay01
python -B "$m/simulate.py" outputs/b22_sim1_replay01
python -B "$m/paired.py" outputs/b22_sim2_replay01
python -B "$m/pilot.py" outputs/b22_sim3_replay01
python -B "$m/check_synthetic.py"
python -B "$m/figure.py" outputs/b22_figure_replay01
```

Hai lệnh cuối đọc các kết quả đã công bố dưới reports/figures_c/b22_* và không tự chuyển sang kết quả mới. So sánh bảng mới với bảng công bố bằng Get-FileHash. Manifest của lần chạy khác thời điểm và mã phiên bản thư mục. Nghiên cứu Dev gắn hash nguồn theo chuỗi sources.json → manifest B1 → 128 NPZ. Các tệp tổng hợp B1 có nhiều mốc, chỉ truy vấn khóa T01/T02. Mã phân tích dùng hàm trích xuất từ B2.0 với hai cặp giới hạn, không đọc các NPZ hay Parquet ngoài phạm vi.

## Tình trạng kiểm tra

- IMPLEMENTED và TESTED. Kiểm thử định lượng trọng số và loại ID trên fixture, kiểm tra dữ liệu thiếu và giá trị không hữu hạn. Hai test đạt khi bỏ pythonpath của pytest qua lệnh trên. Ruff toàn kho đạt.
- EXECUTED. Trial chạy trên Dev lưu sẵn, gồm một lượt dùng cache được ghim SHA-256 từ source.py và một lượt trích xuất lại trực tiếp từ NPZ. Ba CSV cùng nội dung từng byte. 72 cấu hình độ chính xác và ba lần sửa thiết kế chỉ chạy mô phỏng.
- VERIFIED trong phạm vi tính toán. verify.py đối chiếu nguồn và kết quả theo hash, tính lại CI bằng nghiệm phương trình Wilson, kiểm tra 240 ô, 432 đối chiếu và tính lại số cờ EB, EB_group từ công thức riêng trên 896 cấu hình. check_synthetic.py kiểm tra hash và tái tính 3.936 quyết định mô phỏng từ số đếm. Không tái cài đặt độc lập bộ tối ưu QR, không chứng nhận độ đúng của giả định mô phỏng hoặc G3.
- Kế hoạch gốc plan.json, simulation.json, paired.json và pilot.json tách biệt. SQLite, Neo4j, QA và tập khóa không cần thiết. Giữ nguyên phương pháp khi tái lập. Không gộp thêm khối sau khi xem CI để thay đổi kết luận.
