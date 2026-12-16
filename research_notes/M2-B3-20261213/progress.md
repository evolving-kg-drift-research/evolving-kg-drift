# Nhật ký M2-B3 ngày 13/12/2026

Các bước dưới đây thuộc nghiên cứu Dev. Không thay protocol, không cấp chứng nhận, không mở tập khóa. Mã nền bc161ff đã có các thay đổi chưa commit trước phiên này. Lưu kết quả mới riêng trong outputs/m2_b3_20261213.

## B3.0 · IMPLEMENTED, TESTED

Đã tái hiện 11 kiểm thử thất bại trước sửa. Runner kiểm tra ba seed, danh sách cặp, năm fold duy nhất, dữ liệu hữu hạn và chặn phép không đầy đủ trước trung vị. Đã ghi số fold theo chín nhãn. Chế độ nghiêm ngặt dừng cả lần gọi nếu có phép lỗi, không ghi điểm từ tập rút gọn. Mẫu 80 nút có một fold lỗi HOLDOUT_RESIDUAL được giữ làm kiểm thử âm. Đối chiếu trung vị cũ trên dữ liệu đầy đủ. 32 kiểm thử đạt, hai cảnh báo chia cho sai số chuẩn bằng 0 trong fixture TWFE được ghi nhận. Không sửa ước lượng TWFE. Chưa chạy Production.

## B3.1 · IMPLEMENTED, TESTED trên Dev

Giữ nguyên 296/296 thực thể và 9/9 quan hệ ở cả ba seed, so với 1/296 và 0/9 khi khởi tạo theo hàng. Đạt bất biến chèn đầu, giữa, cuối, đảo thứ tự lưu trữ qua hai epoch, tách miền entity và relation, tách lượt thử lại và phép quay, tịnh tiến. Xem identity/manifest.json. Không suy ra bất biến sau khi đồ thị tăng.

## B3.2 · IMPLEMENTED, TESTED trên Dev

48 lượt huấn luyện, 16 so sánh và 720 fold đã đo, kiểm lại các bảng từ chín khoảng cách. Mốc theo hàng tái lập đúng sáu ma trận gốc B2 sau 400 epoch. Tăng trưởng tách rời cho δ trung bình 0,20470 theo hàng và 0,01789 theo ID. T01 sang T02 có 19 và 1 cờ Q95. Không coi đây là bằng chứng độ nhạy. Bổ sung cho B3.3 một đối chiếu thăm dò theo ID, luồng gốc, cùng các mục tiêu và hai mức can thiệp đã định, tách khỏi phân tích chính B2.

## B3.3 · IMPLEMENTED, TESTED trên Dev

Lần đầu dừng do bộ ba từ JSON có dạng list. Đã chuyển sang tuple trước khi kiểm trùng. Hai plan.json có băm trùng nhau. dose_r2 đo đủ 630 fold, đối chiếu 264 dòng mục tiêu. 29/30 và 53/58 đạt liều yêu cầu. Với nền ghép, bậc ≥ 6, tăng liều cho SED⁺ tăng ở 8/9 và 14/15, không có cờ Q95 ở cả hai mức. Không chọn ngưỡng từ dữ liệu này.

## B3.4 · IMPLEMENTED, TESTED trên Dev và mô phỏng

240 lượt huấn luyện T01 trong 4 khối thí điểm và 12 khối đánh giá tách biệt. Đã tính lại các tỷ lệ và sai số Monte Carlo cho 2.160 fold đồ thị và 34.560 fold mô phỏng. Trên 12 khối, Q95 đồ thị giữ nguyên cho 6,22% và 5,72%, phát hiện trên đuôi được can thiệp là 30,28% và 28,06% theo thứ tự sáu cặp và ghép. Không chọn nền mới. Đã bỏ một import Row không sử dụng sau chạy fit và mô phỏng. Trình kiểm tra tái dựng đúng dòng import cũ khi kiểm băm hai manifest này.

## B3.5 · IMPLEMENTED, TESTED trên Dev và mô phỏng

249 truy vấn lặp, 498 hàng, chỉ 4 truy vấn thay đổi điểm gốc ở mỗi bộ mô hình. Đã so hiệp phương sai dùng chung và ghép chéo, kiểm tra panel cũ 23.492 hàng và chín lần bỏ một chuyển tiếp. Có 1.440 ô cấp khối và hiệu ứng. WCB gốc tái lập 288/288 giá trị p tại 399 lượt. Kiểm tra 9.999 lượt có 13, 16 và 43 trên 96 lần bác bỏ tại hiệu ứng tạo dữ liệu bằng 0. Kịch bản cuối có nhiễu chung nên không phải phép đo sai số loại I thuần. Không mở H1.

## Đối chiếu cuối · TESTED, không chứng nhận Production

Đã chạy lại riêng runner M2 400 epoch trên T01 và T02 Dev. Ép BLAS một luồng sai khác δ tối đa 1,11 × 10⁻¹⁵ với bản cũ. Dùng cấu hình luồng mặc định cho kết quả trùng cả 296 hàng × 18 cột, 45 fold hợp lệ. Kiểm đối chứng dương T01 tới T02 cho 29/30 và cờ ở 51/205 thực thể không bị chạm trực tiếp. Đây là thử nghiệm hai mốc. Không cấp G3. 126 kiểm thử chọn lọc đạt, có hai cảnh báo trên fixture TWFE. Ruff toàn kho đạt.
