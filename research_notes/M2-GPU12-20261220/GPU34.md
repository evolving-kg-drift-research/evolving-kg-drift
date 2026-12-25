# GPU.3 và GPU.4 · RTX 2050 · 20/12/2026

IMPLEMENTED và TESTED trên fixture. Chưa chạy dữ liệu thật. [Số đo thô và hash](gpu34.json) ghi hai tiến trình độc lập. Dùng môi trường trong [README](README.md), chạy benchmark.py với ưu tiên BelowNormal, một luồng Numba và BLAS. CPU đang chia sẻ với 10 worker ROLE48. Thời gian thực có nhiễu và không đo được mức ảnh hưởng đến ROLE48 khi thiếu đối chứng máy rảnh.

## Phương pháp

42 mô hình riêng biệt thuộc 14 miền RNG × seed 13, 37, 101. Mỗi đồ thị có 6 cạnh, 6 thực thể, 2 quan hệ và 64 chiều. Dùng FP64, SGD tuần tự trong từng mô hình. Lô CUDA là số mô hình độc lập, không thay batch size của SGD. Một phiên CUDA giữ context, module và vùng cấp phát căn chỉnh 256 byte, tự tăng theo nhu cầu đến giới hạn 128 MiB. Lần đo lớn nhất yêu cầu 2.322.432 byte vùng đệm, chưa tính context. Chỉ dùng một luồng điều phối trên cùng context. Dùng session() trong khối with và truyền workspace vào train. Phiên đã đóng sẽ từ chối tác vụ.

Số đo tổng từ khởi tạo qua lấy mẫu đến trả E, R và mọi loss về RAM. Bao gồm kiểm tra, sao chép, đồng bộ và ghép lô. Loại thời gian import, hash, ghi file và lần biên dịch đầu được đo riêng với một mô hình một epoch. Python lấy mẫu trong train_epoch. Numba và CUDA tạo lịch trước. Cột cập nhật gồm truyền dữ liệu và thu kết quả, không phải thời gian thuần kernel.

## 20 epoch, trung vị 10 lượt mỗi phương án, ms

Mỗi tiến trình chạy 5 vòng xoay thứ tự. Trung vị từng cột được tính riêng.

| Backend và lô | Lập lịch và đóng gói | Cập nhật và trả kết quả | Tổng |
|---|---:|---:|---:|
| Python đơn tiến trình | gộp | 640,15 | 672,11 |
| Numba | 83,45 | 11,21 | 129,33 |
| CUDA 1 | 88,47 | 222,49 | 333,78 |
| CUDA 3 | 81,98 | 73,75 | 198,86 |
| CUDA 7 | 82,54 | 31,14 | 160,78 |
| CUDA 14 | 82,91 | 16,53 | 142,99 |
| CUDA 21 | 86,01 | 15,36 | 135,38 |
| CUDA 42 | 94,19 | 11,21 | 138,63 |

Lô 42 giảm phần cập nhật 19,85 lần so với lô 1 trong cùng phiên, toàn quy trình 2,41 lần. Lô 21 và 42 gần nhau về tổng thời gian. Chưa tách riêng lợi ích tái sử dụng context. Không suy ra lô tối ưu cho mọi đồ thị.

## 400 epoch, 100.800 vị trí SGD mỗi lượt

| Backend | Số lần có thời gian | Trung vị tổng, giây | Khoảng đo, giây |
|---|---:|---:|---:|
| Python đơn tiến trình | 1 | 14,841 | 14,841 |
| Numba | 3 | 1,954 | 1,941–2,167 |
| CUDA 7 | 1 | 2,131 | 2,131 |
| CUDA 14 | 2 | 2,345 | 2,159–2,530 |
| CUDA 42 | 4 | 2,207 | 1,879–2,400 |

Lượt đầu dùng Python 400 epoch làm chuẩn nhưng chưa lưu thời gian. Lượt sau bổ sung thời gian Python và đổi danh sách đo dài từ Numba/42/7/42 sang Numba/14/42/42/14/Numba. Hash mã benchmark trong JSON thuộc phiên bản thứ hai. Hai lượt khớp SHA-256 trên E, R, loss ở cả 20 và 400 epoch. Mốc 400 có hash 04abdc331b225b782bf504da58b209fab1a75f374aaf4217d825c7cf281c856b. Bộ verify_fixture.py qua 4/4 sau tối ưu. Ruff toàn kho qua.

Tỷ trọng trung vị lịch và đóng gói của CUDA 42 là 83,8%. Ưu tiên nghiên cứu tạo lịch theo cửa sổ và chồng lấp chuẩn bị CPU với cập nhật GPU, giữ đúng SplitStream. Ở 400 epoch riêng lịch đầy đủ cần 336.000 byte cho mỗi cạnh nếu cả 42 mô hình có cùng số cạnh. Cần chia cửa sổ trước khi áp dụng vào đồ thị lớn, nhóm mô hình theo kích thước, kiểm chứng hash và đo với đối chứng 10 worker trên cùng máy.

## ROLE48

Runner đã đăng ký dùng A1 và lưu hash mã, môi trường, số worker. Không thay đổi runner, đăng ký, artifact hoặc phân công công việc. Quan sát 27 rồi 29 tệp NPZ, 10 worker còn hoạt động và 21 hash mã khớp. Không coi số tệp là kiểm định kết quả. Muốn toàn bộ lượt học dùng CUDA cần đăng ký lượt riêng từ đầu, ghi lại môi trường GPU và dùng thư mục đầu ra mới. Chưa có bằng chứng để ước tính tốc độ của lượt đó.
