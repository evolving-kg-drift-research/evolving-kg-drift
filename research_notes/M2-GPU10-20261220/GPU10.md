# GPU.10 · So sánh 21 và 42 mô hình song song trên Dev

Ngày 20/12/2026, RTX 2050. **Lô 42 giảm 13,82% thời gian toàn quy trình đo được và tăng thông lượng 16,03%.** Cả 168 mô hình độc lập cho trọng số cuối khớp từng bit với archive GPU Fresh. Khuyến nghị dùng lô 42 cho các lượt mới có thể ghép hai khối cùng kích thước, sau khi đăng ký cấu hình. Không cần chạy lại ROLE48 để hưởng lợi từ phép đo này.

## Thứ tự thực hiện và nguồn gốc

ROLE48 GPU Fresh hoàn tất 384 khối, 16.128 lượt lúc 18:18:53 UTC+7. Trước đó GPU.10 chỉ kiểm tra đầu vào và chuẩn bị mã. Bộ chờ theo dõi PID 7712 đến khi thoát. [Runner](gpu10.py) kiểm tra manifest hoàn tất, đăng ký, mã và hash các khối cần dùng trước khi tạo phiên CUDA. Benchmark chạy 18:19:15–18:26:20, tổng 424,43 giây kể cả kiểm tra và làm nóng. Không ghi vào archive. Tiến trình phân tích sau huấn luyện của GPU Fresh có chạy đồng thời trong một phần thời gian và có thể chia sẻ CPU.

Thiết kế dùng để thực thi là [design-v1.json](design-v1.json), SHA-256 `d05e54a0ff21e0827dcc353ca30f1e5e4f6febf6522aca715ca835c9e020171c`. Bản design.json trước đó là bản chuẩn bị, được thay thế trước khi đo để kiểm tra ba biến giới hạn số luồng. [Manifest](manifest.json) ghi hash tệp, môi trường và Git dirty. [Summary](summary.json) liên kết tám biên nhận với thiết kế và manifest nguồn. Mỗi lần kiểm tra lại dùng mã băm gốc. Không chấm thống kê ROLE48 trong GPU.10.

## Phương pháp

- Chọn trước degree, replica A, khối 0 và 1 cho từng T01 và T02. Dùng số đếm T03 theo quy tắc tăng trưởng T02. Mỗi khối có 7 miền × 3 seed (13, 37, 101) × 2 nhánh. Mỗi phép đo xử lý 84 mô hình với 400 epoch, TransE-L2 FP64, 64 chiều, learning rate 0,01, margin 2, batch SGD 1.
- Lô 21 xử lý hai khối liên tiếp. Lô 42 ghép cùng nhánh của hai khối, mỗi mô hình có trọng số và luồng RNG riêng. Cùng ba worker, prefetch 2, cửa sổ 10 epoch và cùng phiên CUDA. Làm nóng và khởi tạo pool mất 3,39 giây, tính riêng. Thứ tự đo 21–42–42–21 để cân bằng thứ tự. Tám lượt tương ứng 672 lượt huấn luyện đủ 400 epoch.
- Đồng hồ bắt đầu trước khi dựng kế hoạch khối. Bao gồm khởi tạo, lấy mẫu, đóng gói, truyền, tính toán, băm, ghi NPZ và biên nhận vào thư mục tạm cùng ổ đĩa. Đọc lại biên nhận, đối chiếu archive, dọn thư mục tạm và nạp snapshot chung nằm ngoài phép đo. Biên nhận GPU.10 lưu thêm hash loss. Thời gian này đo quy trình tái hiện trên Dev, không bao gồm phân tích khoa học sau huấn luyện.

## Kết quả

| Cặp khối | 21 lần đầu / cuối (s) | 42 lần 1 / 2 (s) | Trung bình 21 → 42 (s) | Giảm thời gian | Tăng thông lượng |
|---|---:|---:|---:|---:|---:|
| T01 | 43,610 / 43,578 | 38,364 / 38,369 | 43,594 → 38,367 | 11,99% | 13,62% |
| T02 | 69,515 / 69,209 | 59,111 / 58,854 | 69,362 → 58,982 | 14,96% | 17,60% |
| Tổng của hai trung bình | | | 112,956 → 97,349 | 13,82% | 16,03% |

Cùng 168 mô hình tiết kiệm 15,607 giây. Hệ số tăng tốc bằng tổng thời gian trung bình lô 21 chia tổng thời gian trung bình lô 42. Tỷ lệ thời gian tiết kiệm bằng chênh lệch chia cho tổng thời gian trung bình lô 21. Xem [số liệu](comparison.json).

## Vì sao mức giảm thấp hơn phép đo ngắn GPU.9

| Chỉ báo trung bình cho 84 mô hình | T01 × 21 | T01 × 42 | T02 × 21 | T02 × 42 |
|---|---:|---:|---:|---:|
| Lấy mẫu và cập nhật chồng lấp (s) | 41,51 | 36,43 | 65,89 | 55,49 |
| Chờ lấy dữ liệu từ bộ lấy mẫu (s) | 18,68 | 35,83 | 14,51 | 54,61 |
| Chờ sự kiện CUDA để dùng lại bộ đệm (s) | 21,99 | 0,015 | 50,18 | 0,002 |
| Vùng nhớ thiết bị cần cho lô (MiB) | 14,20 | 28,39 | 22,46 | 44,92 |

Các khoảng chờ đã nằm trong dòng đầu. Chúng đo thời gian phía máy chủ, không đo trực tiếp mức bận GPU. Lô 42 giảm số lượt gửi cửa sổ từ 160 xuống 80 cho hai khối. Tổng byte truyền lịch giữ nguyên (294.672.000 với T01 và 490.560.000 với T02). Khi ghép lô, phía điều phối ít phải chờ bộ đệm CUDA và phần lớn thời gian chuyển sang chờ dữ liệu lấy mẫu. GPU.9 chỉ đo CUDA một epoch với dữ liệu chuẩn bị sẵn. Tối ưu tiếp theo đáng thử là tăng thông lượng lấy mẫu khi lô 42 đang hoạt động.

## Kiểm chứng và giới hạn

[verify10.py](verify10.py) đối chiếu độc lập tám biên nhận. Mỗi mô hình có hash ma trận thực thể đầy đủ, quan hệ và hàng ID cũ. Tất cả 16 lần xuất NPZ khớp byte với bốn NPZ tương ứng trong archive GPU Fresh. Hai cấu hình và hai lần lặp đều khớp hash 40 đoạn loss mỗi mô hình (6.720 đoạn độc lập bao phủ 67.200 giá trị loss). Archive gốc không lưu chuỗi loss nên đối chiếu này chỉ áp dụng giữa các lượt GPU.10. Không suy ra tương đương trọng số ở từng bước SGD.

Tính tương đương được xác nhận trong phạm vi bốn khối đã chọn. Mỗi cấu hình chỉ lặp hai lần trong cùng phiên, chưa khảo sát random, replica B hoặc máy khác. Không ngoại suy thành cam kết thời gian cho toàn bộ 384 khối. Không thay đổi D6–D10 hay trạng thái cổng khoa học.

Kiểm tra lại từ gốc kho bằng CPython 3.12 với NumPy, thêm thư mục M2-GPU9-20261220 vào PYTHONPATH để nạp lab9. Lệnh này chỉ đọc.

```powershell
$env:PYTHONPATH="$PWD/research_notes/M2-GPU9-20261220;$PWD/.cache/gpu12/deps;$env:PYTHONPATH"
python -B research_notes/M2-GPU10-20261220/verify10.py
```
