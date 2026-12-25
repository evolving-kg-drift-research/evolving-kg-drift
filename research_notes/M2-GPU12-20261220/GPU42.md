# GPU.4.1 và GPU.4.2 · 20/12/2026

IMPLEMENTED và TESTED trên fixture. [Số liệu thô](gpu42.json) gồm cả thử nghiệm ban đầu 3 epoch đã đổi ưu tiên và CPU giữa lượt do chờ Windows. Lượt đó bị loại khỏi so sánh. Không huấn luyện trên dữ liệu dự án, không thay đổi đăng ký.

## Thiết kế

Lấy số nút và cạnh từ ba dòng T01–T03 của outputs/m1_prod_dryrun_20261210/stage_4_10_to_4_18_manifest.json. Hai cặp giả lập có kích thước (296,291) → (599,586) và (599,586) → (876,874). Tạo 8 quan hệ giả, phủ mọi nút rồi thêm cạnh tập trung vào một số đầu mối. Đồ thị mở rộng thêm thành phần rời. Mỗi cặp dùng chung hình học cho 7 miền RNG giả, mỗi miền có seed 13, 37, 101, hai nhánh, tổng 42 mô hình. Chỉ đại diện về kích thước. ROLE48 tạo phần mở rộng riêng theo miền và xáo trộn thứ tự công việc.

## Lấy mẫu và bộ nhớ

[paired.py](paired.py) dùng một luồng chọn đầu và một seed đề xuất cho cùng chỉ số vị trí tính từ đầu lượt học. Giữ hai luồng xáo trộn riêng. Mỗi đồ thị đọc lại từ đầu chuỗi số 32 bit ở vị trí đó, tự chọn số bit theo kích thước, loại số ngoài miền trước khi đếm 100 lần thử, kiểm tra riêng cạnh dương. Chỉ dùng cho ánh xạ hàng đồng nhất, seed và miền trùng nhau như train_worker. Hai nhánh có thể kết thúc epoch ở thời điểm khác nhau.

[verify_windows.py](verify_windows.py) đối chiếu 106.290 vị trí kể cả các lần lặp với cửa sổ 1, 2, 5 epoch, gồm cả đồ thị bão hòa và cạnh tự nối. Không có sai khác. Sáu lượt 10 epoch mỗi cặp đảo thứ tự cũ/mới. Trung vị thời gian lập lịch cặp nhỏ giảm 136,32 → 87,72 ms (35,7%), cặp lớn 216,33 → 132,21 ms (38,9%). Cả hai cách đều khởi tạo luồng và trả lịch đầy đủ trong phép đo riêng này.

[representative.py](representative.py) ghép 21 mô hình cùng kích thước, chuyển tối đa 2 epoch mỗi cửa sổ. Trọng số quay về RAM giữa các cửa sổ. Bộ đệm CUDA dùng lại và giữ dung lượng lớn nhất. Tính tổng các mảng E, R, lịch và loss, mỗi mảng làm tròn lên bội số 256 byte. Cấu hình lớn nhất 21 × 876 nút, 8 quan hệ, 874 cạnh. Lịch đầy đủ 400 epoch sẽ cần tổng bộ đệm 156.404.224 byte theo công thức, vượt trần 128 MiB của backend. Số cấp phát thực đo 10.239.488 byte với 2 epoch, giảm 93,45% so với dự toán. Chưa tính context, driver và RAM. Kiểm tra riêng 400 epoch trên fixture 6 cạnh chia thành cửa sổ 17 epoch gồm cửa sổ cuối ngắn. Cả hai backend khớp hash Python GPU.2.

## Thời gian thực cho 42 mô hình, 8 epoch, đơn vị giây

| Backend | Cặp nhỏ | Cặp lớn | Khởi động riêng |
|---|---|---|---:|
| Python 10 worker | 5,237 và 5,231 | 8,098 và 8,416 | 67,17 |
| Numba 2 worker | 1,740 và 1,573 | 2,330 và 2,569 | 92,52 |
| CUDA 21 mô hình mỗi lô | 2,966 và 10,639 | 4,753 và 5,040 | 0,48 |

Mỗi backend chạy theo thứ tự nhỏ, lớn, lớn, nhỏ. Đã đối chiếu số PID worker thực tế. CPU giao một cặp mỗi tác vụ. Python gọi train_epoch A1 với SplitStream nguyên bản. Numba và CUDA dùng lấy mẫu ghép cặp. Thời gian gồm tạo đồ thị giả, khởi tạo, lấy mẫu, cập nhật và hash từng mô hình. CPU tạo lại đồ thị cho mỗi tác vụ, GPU tạo một lần mỗi cặp kích thước. Loại chi phí thiết lập pool, JIT và phiên CUDA, ghi riêng ở trên. Tất cả có cùng SHA-256 theo từng cặp cho E, R và chuỗi loss. Lần CUDA chậm có 8,050 giây ở khâu gọi train gồm cả truyền, đồng bộ và thời gian chờ hệ điều hành. Chưa xác định nguyên nhân.

Windows BelowNormal, giới hạn CPU logic 0/2/4/6 chỉ cho benchmark. Máy đồng thời chạy ROLE48, số đo khởi động gồm chờ hệ điều hành. Hai lần lặp không đủ để suy ra tốc độ dài hạn. Numba dùng hai tiến trình để hạn chế RAM. Chưa đo 10 Numba worker. Không ngoại suy sang 400 epoch hoặc đề xuất đổi runner theo các số này.

## Chạy lại trên máy này

Dùng môi trường và biến PowerShell của [README](README.md). Chạy tuần tự từ gốc kho.

```powershell
& $p -B research_notes/M2-GPU12-20261220/representative.py
& $p -B research_notes/M2-GPU12-20261220/verify_windows.py
```

Ruff toàn kho đạt. Quan sát từ 30 đến 35 tệp NPZ, PID 20516 và 3476 cùng 10 worker vẫn tồn tại, đăng ký và 21 hash mã không đổi. Không có đối chứng máy rảnh để định lượng tác động tài nguyên lên ROLE48.
