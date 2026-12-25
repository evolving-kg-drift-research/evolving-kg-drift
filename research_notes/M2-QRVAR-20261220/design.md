# QRVAR · Thiết kế khảo sát mô phỏng trước khi chạy

Chỉ dùng khoảng cách tổng hợp. Không thay đổi D6–D10, không tiếp tục vòng chọn ứng viên, không đọc kết quả KG làm đầu vào. Seed 731202620 cùng chỉ số kịch bản, lần lặp, tổ hợp và khối tạo luồng độc lập. Mọi phương pháp dùng cùng khối. Không bỏ khối lỗi hoặc thử seed khác.

64 lần lặp độc lập cho mỗi kịch bản. Mỗi lần có 2 cỡ mẫu (250/33/13 và 516/60/23), 2 mức tương quan nhiễu trong cùng cặp (0 và 0,35), hai replica độc lập và 48 khối mỗi tổ hợp. Hai mức tương quan chỉ mô tả nhiễu chung, không đại diện cho họ đồ thị thật. Bậc nguyên đều 1–2, 3–5 và 6–20. Mỗi khối sinh lại ID và bậc. Không mô phỏng ID cô lập. Mỗi ID có 6 giá trị hiệu chuẩn và một giá trị đánh giá, độc lập có điều kiện trên bậc và hiệu ứng ID.

Log khoảng cách cộng epsilon 10⁻⁶ có trung bình −3 + 0,15 log(1+d) + hiệu ứng ID chuẩn SD 0,18. Nhiễu chuẩn chung nhân căn rho cộng nhiễu riêng nhân căn (1−rho), rồi nhân SD nhóm. SD lần lượt là (0,24/0,24/0,24), (0,30/0,22/0,14), (0,14/0,22/0,30) và lặp kịch bản giảm với nhiễu riêng t4 chia căn 2. Chặn về miền khoảng cách [0,2]. Tham số là giả định thử sức chịu đựng. Trung bình tuyến tính thuận lợi cho EB. Các mức phương sai trùng biên nhóm thuận lợi cho EB_var.

QR dùng nguyên hàm B2.2 loại fold ID. EB dùng nguyên pooled/loo_empirical. EB_var chỉ thay phương sai trong ID bằng trung bình phương sai mẫu từng nhóm ở mỗi lần khớp kể cả loại từng cặp, giữ chung xu hướng, phương sai giữa ID và phân vị phần dư. Cờ khi lớn hơn nghiêm ngặt Q95.

Chính là tỷ lệ lần có ít nhất một ô trượt rõ và tỷ lệ đủ 24 ô trong dải 2–9% theo Wilson điều chỉnh 48 khối. So sánh rủi ro ghép cặp với EB và sai số Monte Carlo theo lần lặp. Báo cả số ô chưa kết luận, tỷ lệ theo nhóm, theo mức tương quan. Phụ là tỷ lệ vượt ngưỡng khi cộng 0,4 đơn vị log cho cùng giá trị đánh giá, chặn biên trên. Đây là tín hiệu giả định, không tương đương can thiệp 50% số cạnh. Không suy luận về panel, AUROC định vị, G3, H1, power hoặc D10 phần 2.
