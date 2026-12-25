# GPU.5 · Kiểm chứng huấn luyện TransE-L2 trên Dev T01 và T02

Ngày 20/12/2026. Đã chạy và kiểm tra đối chiếu trên đúng 2 snapshot Dev. Phạm vi xác nhận chỉ gồm 6 mô hình và môi trường ghi trong [manifest](dev5-manifest.json). Không chấm cổng khoa học, không chạy lại ROLE48.

## Kết luận

Python, Numba và CUDA có cùng SHA-256 tại 240 mốc kiểm tra của mỗi lượt, kể cả mốc 400 epoch cho cả 6 mô hình. Trên khối lượng này Numba hai worker có thời gian thực trung bình 7,45 giây so với 21,68 giây của CUDA ba mô hình cùng lúc. Chưa có đối chứng CUDA 21 mô hình thật cùng lúc hoặc runner 10 worker trên cùng điều kiện.

## Đầu vào và đối chiếu

[Chương trình](gpu5.py) kiểm tra hash manifest Dev, hash 21 tệp đăng ký, hash Parquet, hash hàng, ánh xạ và thông tin cutoff qua bộ đọc A1. T01 có 296 thực thể, 291 cạnh, 9 quan hệ. T02 có 599 thực thể, 586 cạnh, 10 quan hệ. Không dùng đồ thị tăng trưởng, dữ liệu khóa hoặc kết quả các khối ROLE48.

- Domain riêng `gpu5-independent-dev-replay-1` dùng chung cho hai snapshot. Seed 13, 37 và 101. Mỗi lượt 400 epoch × (291 + 586) cạnh × 3 seed = 1.052.400 vị trí SGD.
- Khởi tạo theo ID và cấu hình A1, 64 chiều FP64, margin 2, learning rate 0,01, batch size 1. Python gọi trực tiếp TransEModel.train_epoch với SplitStream. Hai backend tăng tốc dùng lịch ghép cặp qua [paired.py](paired.py), chia cửa sổ 10 epoch. CUDA chuyển trọng số về máy chủ sau mỗi cửa sổ. CPU xử lý lấy mẫu, khởi tạo, đóng gói và kiểm tra hash.
- Hai lần lặp trong cùng pool hoặc context với trạng thái mô hình và RNG khởi tạo lại. Tổng 36 lượt huấn luyện. Mỗi lượt benchmark ghi nhận 6 × 40 mốc. Mỗi mốc có ba SHA-256 theo byte little-endian float64 của ma trận thực thể, ma trận quan hệ và 10 loss từng epoch. Lưu một bản đầy đủ sau khi so sánh trực tiếp hai chuỗi hash, cùng hai biên nhận thời gian và hash tổng. Không so embedding tại từng bước SGD.
- [Trình kiểm tra](verify_gpu5.py) đọc riêng các tệp kết quả, kiểm tra lại đầu vào, mã nguồn, cấu hình, seed, số mốc, số worker và hash. SHA-256 chung của chuỗi kiểm tra là `7c2d34411736a9203f0e4e6f0cd78818d0e7d7fd190e15e9cc2eadee71f0846d`. Không lưu embedding thô.

## Benchmark

| Backend | Thiết lập (s) | Lần 1 (s) | Lần 2 (s) | Tổng CPU worker lần 1 / 2 (s) |
|---|---:|---:|---:|---:|
| [Python](dev5-python.json) | 0,74 | 259,87 | 58,70 | 93,98 / 82,48 |
| [Numba](dev5-numba.json) | 17,01 | 7,42 | 7,48 | 10,80 / 10,98 |
| [CUDA](dev5-cuda.json) | 1,61 | 21,72 | 21,64 | Không đo |

Thiết lập gồm tạo pool hoặc phiên CUDA, nạp và làm nóng backend. Thời gian thực từng lần gồm phân phối công việc, khởi tạo mô hình, tạo lịch, SGD, đồng bộ và băm từng mốc. Loại thời gian đọc dữ liệu ban đầu, băm tổng, ghi kết quả. Hai worker cùng xử lý ba tác vụ seed, mỗi tác vụ gồm cả hai snapshot. Tổng CPU cộng thời gian xử lý của từng tác vụ, không đồng nhất với thời gian thực. Hai lần CUDA mất 10,02 và 9,96 giây lập lịch, 11,46 và 11,44 giây cập nhật tính cả truyền dữ liệu, kiểm tra và chờ. Vùng đệm CUDA 1.287.424 byte chưa bao gồm context và driver.

Windows BelowNormal, CPU logic 0/2/4/6. Chạy tuần tự Python, Numba, CUDA khi ROLE48 tiếp tục sử dụng máy. RAM trống ban đầu khoảng 1,5 GB. Chênh lệch hai lần Python lớn, không thể tách hoàn toàn ảnh hưởng tải máy, thứ tự đo và chi phí lập lịch. Chỉ hai lần lặp, không suy ra hệ số tăng tốc áp dụng cho ROLE48. Với một lần duy nhất, thiết lập cộng lần đầu Numba khoảng 24,42 giây và CUDA 23,33 giây. Lợi thế quan sát của Numba nằm ở tái sử dụng pool. Chưa có cơ sở thay thế runner đã đăng ký.

## Tái kiểm tra

Dùng môi trường cách ly trong [README](README.md) và thư mục gốc kho. Lệnh sau chỉ đọc.

```powershell
& $p -B research_notes/M2-GPU12-20261220/verify_gpu5.py
```

Để tái thực nghiệm cần một thư mục phiên bản mới chứa các tệp nguồn cùng hash, chưa có biên nhận. Chạy gpu5.py lần lượt với đối số python, numba, cuda rồi verify_gpu5.py --create. Các tệp được mở độc quyền khi tạo. Không ghi đè bản cũ. Git ở trạng thái dirty, manifest và từng biên nhận ghi phiên bản cùng hash mã.

Quan sát 36 rồi 40 tệp NPZ của ROLE48. PID 20516 và 3476 vẫn tồn tại, đủ 10 worker, hash đăng ký và 21 tệp mã không đổi. Không thay đổi môi trường hoặc tiến trình ROLE48. Không có đối chứng để định lượng ảnh hưởng tạm thời do dùng chung máy.
