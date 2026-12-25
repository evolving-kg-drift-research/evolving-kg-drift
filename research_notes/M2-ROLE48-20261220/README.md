# ROLE48 · Kiểm tra độc lập hiệu ứng vị trí trên Dev

Đăng ký [thiết kế](design.json) theo [AMEND-2026-010](../../amendments/AMEND-2026-010.yaml). Mã đăng ký SHA-256 trong decisions/decision_log.jsonl. Lần chạy gốc tại outputs/role48_dev_20261220_v1. Chỉ xét hai mốc đầu Dev T01, T02 và dùng T03 cho tổng gia số. Bằng chứng độc lập về miền ngẫu nhiên và đồ thị tăng trưởng, vẫn dùng lại hai đồ thị gốc. Không gọi là kiểm thử trên quần thể mới.

## Phạm vi đã khóa

Mỗi họ random và degree có A và B riêng cho từng mốc, mỗi replica có 48 khối × 7 cặp × 2 đồ thị × 3 seed. Tổng 16.128 lượt 400 epoch. Seed 13/37/101, TransE-L2 d64. Giữ mã huấn luyện A1, ghép RNG và tăng trưởng như B1 với namespace ROLE48-DEV-1. Sắp thứ tự job theo hash độc lập với vai trò. Một khối lưu 14 ma trận ba seed cho ID cũ, meta và biên nhận chứa dấu thời gian, PID, seed và SHA-256 trọng số đầy đủ. Lệnh register chỉ lập lịch. Execute xác minh mã đăng ký và binding, không cho chạy đè. Hai đường chấm B1 và B2 cùng dùng δ trung vị qua seed sau căn chỉnh 5 fold.

Chỉ số chính lấy sáu đại lượng gồm trung bình δ và tỷ lệ cờ EB cho ba bậc. Trong mỗi khối trừ trung bình 7 vị trí. Chia từng đại lượng cho căn trung bình bình phương của 48 × 7 giá trị đã trừ tâm trong cùng replica, rồi lấy trung bình sáu đại lượng. Tính hiệu vị trí 6 trừ trung bình sáu vị trí khác. Đây là thống kê hoán vị, không tham gia vào xây dựng nền hoặc ngưỡng. Với từng vị trí giữ lại phải khớp lại mô hình trên đúng sáu vị trí kia. Dùng chung vị trí giả lập cho tất cả chỉ số trong khối, 50.000 lần hoán vị. Mỗi hướng lấy p lớn hơn giữa A và B, sau đó lấy hướng nhỏ hơn và nhân 8, chặn tại 1. Mốc 0,05 chỉ áp dụng cho kiểm tra cơ chế. Không đủ bằng chứng không đồng nghĩa tương đương. Số dấu trùng, chênh lệch theo bậc và tương tác là mô tả phụ.

Hiệu chuẩn dùng riêng vị trí 6, Wilson điều chỉnh với t47, 2–9% từng ô. Đối chiếu vị trí, trọng số, tương tác dùng CI t ghép cặp giữa 48 khối. Không được suy ra G3 hoặc đủ D6 từ thử nghiệm âm này. Không có nhánh can thiệp dương, panel hoặc RR. Không mở thêm khối khi CI cắt biên.

## Vận hành và kiểm chứng

Chạy từ gốc kho. Ghi môi trường trong đăng ký. Dùng Python 3.12.16 vì Windows App Control chặn PyArrow Parquet trong .venv 3.11.9 của B1. Không giả định đồng nhất bit giữa hai phiên bản Python. Đặt OPENBLAS_NUM_THREADS=1 và không thêm src vào PYTHONPATH trước khi khởi động. Không sửa tệp đã gắn hash xuyên suốt lượt chạy.

- Dùng `python -B -m pytest -o pythonpath= -q research_notes/M2-ROLE48-20261220` để kiểm thử. Kiểm tra lịch, hỗ trợ, trùng miền, biên nhận lỗi và thống kê trên fixture.
- Theo dõi log tại .cache/p5/role48.log và role48.err. Mỗi dòng hoàn tất tương ứng một khối 42 lượt. Không chạy lại khi PID còn sống. Không tính lượt chưa có biên nhận.
- Nếu quá trình dừng, kiểm tra log, mã băm và nguyên nhân trước. Chỉ sau khi xác minh không có tiến trình nào còn chạy và không có cặp tệp khuyết, dùng run.py resume kèm mã SHA-256 đăng ký trong cùng môi trường. Không tự động khởi động lại hoặc bỏ tệp hỏng. Lượt đang dở chưa lưu có thể phát sinh chi phí lặp nếu tiếp tục, cần ghi nhận riêng.
- after_training.py chờ đúng handle của tiến trình huấn luyện. Chỉ khi có manifest, analysis.py xác minh hash, kế hoạch, 16.128 biên nhận công việc và trọng số, kiểm tra fold, tính chỉ số rồi ghi vào reports/figures_c/role48_dev_20261220_v1. Log riêng role48-analysis.log và role48-analysis.err. Nếu cần tái lập sau hoàn tất, gọi analysis.py với thư mục mới.
- observations.npz lưu means theo thứ tự tổ hợp, khối, vị trí, bậc và hits thêm trục phương pháp ngay trước bậc. Tổ hợp theo tích Descartes của pairs, families, replicas trong design.json. Thứ tự phương pháp B1, equal_mass, QR, EB, EB_group. Bậc 0, 1, 2 tương ứng 0–2, 3–5, ≥6.
