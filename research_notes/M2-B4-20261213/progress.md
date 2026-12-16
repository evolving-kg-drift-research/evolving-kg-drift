# Nhật ký M2-B4 · 13/12/2026

Đã ghi [thiết kế Dev](design.json) trước huấn luyện. Chỉ dùng đồ thị và cấu trúc panel Dev đã tiếp xúc. Giữ nguyên protocol, quy tắc chính và các gate. Mức cao nhất của thử nghiệm này là TESTED. Hai chuyển tiếp có 169 và 112 cạnh nối các ID mới với nhau. Không sử dụng kết quả drift hoặc QA để chọn thực thể, nhóm bậc hoặc thời điểm.


## B4.1 · Thiết kế tăng trưởng

Hai cặp T01–T02 và T02–T03 có 24 mục tiêu mỗi cặp, tám cho mỗi nhóm bậc. Dùng 6 khối lập nền và 6 khối đánh giá cho mỗi cặp, miền ngẫu nhiên riêng. Từng thực thể bị loại khỏi mọi lần lặp dùng làm nền cho chính nó. Một mức can thiệp đổi đúng một cạnh ở mỗi đuôi. Cả hai đầu cũ đều được đánh dấu. Khả năng khái quát sang cả snapshot mới được kiểm tra riêng, không coi đây là hai mốc không đổi.

## B4.3 · Quy định thêm trước mô phỏng

Dùng cấu trúc panel đã thấy và công thức sinh RR của [B3](../M2-B3-20261213/simulation.json) với miền hạt giống mới. Trường hợp phụ thuộc dài dùng tổng bốn biến Rademacher liên tiếp chia 2. Trường hợp thưa dùng hệ số tương quan kề, X = B(1 + Z/2)/√0,115, B là Bernoulli 0,1 độc lập với các biến khác. X và Z có cùng phương sai biên, kỳ vọng khác nhau. Dùng cùng lượt rút trong mỗi khối. Khi kiểm định hai phía 5%, lấy mốc t với 8 hoặc 2 bậc tự do cho CV3J và t nhóm. Tái ước lượng hiệu ứng cố định riêng trên từng mẫu con. Nhóm cách quãng dùng chuyển tiếp 1–2, 4–5, 7–9. Số lần bác bỏ được báo cùng sai số Monte Carlo và tỷ lệ không ước lượng được. Không coi các ước lượng trong nhóm hay chín mốc là độc lập nếu giả định không đứng vững.


## B4.1–B4.2 · Kết quả ban đầu

Hoàn thành 180 lượt huấn luyện 400 epoch, 1.800 fold. Cả 24 khối đều đủ. Nền ghép tăng trưởng cho tỷ lệ vượt Q95 khi chỉ thêm phần rời là 6,08% và 4,23%. Nối 24 cặp cạnh cho 62,50% và 82,64% ở đuôi mục tiêu nhưng 30,24% và 34,54% ở nút cũ không chạm trực tiếp. Số truy vấn thay đổi điểm tăng trong phép chuyển sang dữ liệu thật, chưa chứng minh tăng khả năng đo đúng.

## Phân tích bổ sung sau khi xem kết quả

Giữ nguyên nhãn, fold, ngưỡng, ID, thứ tự và bộ trọng số. Kiểm tra mức lan khi giữ cố định phép căn chỉnh, AUROC định vị mục tiêu so với nút không chạm trực tiếp trong từng nhóm bậc và mức tập trung biến thiên giữa hai bộ huấn luyện. Chỉ diễn giải mô tả. Không sử dụng các kết quả để chọn quy tắc chính.


## B4.3 · Mô phỏng và kiểm tra cuối

- Lần chạy đầu dừng trước khi ghi kết quả do lấy chỉ số truy vấn cao nhất khi nó vắng trong mẫu con. Giữ thư mục inference trống. Sửa kích thước mảng đếm theo toàn danh mục, bổ sung kiểm thử hồi quy và chạy lại vào inference_r2. Đủ 384 khối, 80 ô, 30.720 dòng, không mất phép ước lượng.
- Với MA(3), tỷ lệ bác bỏ tại β = 0 của WCB / CV3J / t nhóm liên tiếp / t cách quãng là 21,35 / 15,10 / 4,17 / 4,43%. Ở β = 0,02, t nhóm liên tiếp phát hiện 29,95%. Giữ H1 bị chặn.
- Chẩn đoán bổ sung ghi nhận 33,20% và 28,77% nút không chạm vẫn vượt Q95 khi cố định phép căn chỉnh. Kết quả chỉ hỗ trợ mô tả.
- Kiểm tra bằng `python -B research_notes/M2-B4-20261213/verify.py outputs/m2_b4_20261213`, `ruff check --no-cache .` và `python -B -m pytest -q -p no:cacheprovider --tb=short tests/scientific/ tests/test_drift_crossfit.py tests/test_hard_invariants.py tests/kg_pipeline/test_stage_4_10_to_4_18_prod.py`. 135 kiểm thử đạt, còn hai cảnh báo chia trong fixture TWFE. [Báo cáo](../../reports/M2-B4-ket-qua-Dev.md) và [mã băm manifest](manifests.json) đã lưu. Chỉ IMPLEMENTED và TESTED, không thay đổi gate Production.
