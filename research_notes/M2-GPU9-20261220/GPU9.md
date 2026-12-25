# GPU.9 · Đo riêng từng phần trên RTX 2050 · 20/12/2026

**Khuyến nghị giữ GPU Fresh ở 3 worker, prefetch 2 và lô 21.** Lô 42 giảm thời gian giai đoạn CUDA trong phép thử ngắn. Chưa đo mức tăng tốc toàn quy trình 400 epoch. Không thay đăng ký hay triển khai vào runner.

Nguồn dữ liệu là hai khối liền kề T01_degree_A_0 và T01_degree_A_1. Dựng lại bằng metadata Dev T01/T02 và kiểm tra hash kế hoạch từ đăng ký GPU Fresh. Mỗi khối có 7 miền, ba seed 13, 37, 101, hai nhánh base và growth. Giữ FP64, thứ tự SGD, ID và SplitStream. Các bài đo dùng mức ưu tiên Idle, mask 0xFAA tránh CPU logic 0/2/4/6 của bộ lấy mẫu đang chạy. Vẫn dùng chung phần cứng. Có thể có tranh chấp tài nguyên.

## 1. Ma trận lấy mẫu

[LabPool](lab9.py) dùng pair_windows và giao thức hàng đợi GPU.7 trong tiến trình thử nghiệm riêng. Hỗ trợ các giá trị ngoài giới hạn của runner gốc. [Số liệu](matrix.json) là trung vị ba lần sau khởi động, tính bằng giây cho 21 cặp của khối 0, 10 epoch chia 20 cửa sổ một epoch. Bao gồm ráp lô và băm lịch. Không gồm CUDA. Tất cả 27 lịch khớp từng bit với lịch tạo riêng từng nhánh theo A1.

| Worker | Prefetch 2 | Prefetch 4 | Prefetch 8 |
|---:|---:|---:|---:|
| 3 | 1,223 | 0,850 | 0,624 |
| 4 | 0,878 | 1,252 | 0,693 |
| 6 | 0,631 | 1,020 | 0,872 |

[Đo xác nhận](confirm.json) ở độ rộng 10 epoch đúng với GPU Fresh, tổng 50 epoch. Thứ tự 3×2, 3×8, 6×2 rồi đảo ngược. Sáu lịch cùng hash.

| Worker × prefetch | Lần 1 (s) | Lần 2 (s) | Trung bình (s) |
|---|---:|---:|---:|
| 3 × 2 | 2,882 | 5,352 | 4,117 |
| 3 × 8 | 3,585 | 4,325 | 3,955 |
| 6 × 2 | 5,190 | 3,018 | 4,104 |

3×8 giảm trung bình 3,9% ở độ rộng thực tế nhưng thứ hạng đảo giữa hai lần. Chưa đủ bằng chứng đổi cấu hình. So sánh chỉ phản ánh CPU, chưa mô phỏng thời gian chờ của bộ tiêu thụ CUDA.

## 2. Chuẩn bị trước một khối

[ahead9.py](ahead9.py) giới hạn một tác vụ chuẩn bị kế tiếp, tạo topology, ánh xạ, bảng khởi tạo E/R của khối 1 trong lúc lấy mẫu khối 0. Cùng pool và chi phí chuyển dữ liệu cho hai phương án. [Sáu lần đo](ahead.json) trùng hash bảng và lịch. Trung vị chờ ở ranh giới giảm từ 1,447 xuống 0,726 giây, tương đương 49,8%. Tổng cho hai khối rút gọn tăng từ 4,139 lên 4,272 giây, chậm hơn 3,2%. Chưa nên bật mặc định.

## 3. Lô CUDA 42 mô hình

[batch9.py](batch9.py) ghép hai khối theo cùng nhánh để bảo toàn kích thước. Mỗi lượt cập nhật 84 mô hình trong một epoch với lịch đã chuẩn bị. So sánh hai lần gọi cho hai khối 21 cặp với một lần gọi cho 42 cặp. Mỗi nhánh có 21 hoặc 42 mô hình chạy song song. Không gộp gradient. Gồm cả truyền và đồng bộ. Không đo thời gian chuẩn bị, ghép bảng đầu vào, tạo context hoặc lưu kết quả.

[Biên nhận](batch.json) gồm hai lượt làm nóng rồi sáu lượt đo xen kẽ. Mỗi lượt đều khớp từng bit E, R và loss của cả 84 mô hình với train_epoch Python trên cùng trạng thái đầu. Không kiểm tra lại 400 epoch ở lô 42.

| Lô | Ba lần đo (ms) | Trung vị (ms) |
|---|---|---:|
| 21 | 154,48 · 166,54 · 141,75 | 154,48 |
| 42 | 107,06 · 97,94 · 106,15 | 106,15 |

Thông lượng phần đo tăng 1,46 lần, thời gian giảm 31,3%. Số lần gọi và truyền dữ liệu cũng thay đổi. Không quy toàn bộ lợi ích cho mức dùng GPU. Bước xác nhận cần thực hiện khi GPU rảnh gồm so sánh 21 và 42 từ lấy mẫu đến ghi kết quả trên 400 epoch ở T01 lẫn T02 với cùng ngân sách CPU và kiểm tra hash từng mô hình.

## 4. Bảo toàn lượt GPU Fresh

Lần đọc log đầu sai mã hóa UTF-16 nên hết thời gian chờ trước khi gửi mẫu. Đã sửa bộ đọc riêng. Tám phép thử CUDA bắt đầu 9–57 ms sau log khối 134–141, mỗi phép kết thúc trong vòng 196 ms sau mốc. Đây là cách hạn chế tranh chấp, không phải khóa độc quyền GPU. Trung bình khối 126–133 là 25,13 giây, khối 135–142 là 26,02 giây. Chênh lệch khoảng 3,5% chưa xác định được nguyên nhân. Không cam kết không có tác động thời gian.

GPU Fresh vẫn ghi kết quả, tệp lỗi trống, đăng ký và 27 hash mã khớp. Không thay đổi PID, cấu hình hay ghi vào thư mục kết quả của GPU Fresh. Không chấm chỉ số khoa học. [Manifest](manifest.json) gắn các biên nhận và hash mã. Mỗi biên nhận liệt kê các tệp Python có mặt khi ghi. Kiểm tra theo tệp thực thi và phụ thuộc của từng phép đo vì tệp khác được phát triển đồng thời.

Chạy kiểm tra chỉ đọc từ gốc kho bằng CPython 3.12 với lệnh `python -B research_notes/M2-GPU9-20261220/verify9.py`. Để đo lại trong bản sao riêng chưa có biên nhận, dùng môi trường GPU.7 với thư mục M2-GPU12-20261220 trên PYTHONPATH rồi chạy lần lượt matrix9.py, confirm9.py, ahead9.py, batch9.py và verify9.py --create. Tệp kết quả được tạo độc quyền.
