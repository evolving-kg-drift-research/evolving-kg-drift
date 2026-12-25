# P3.0 và P3.1 · Kế hoạch trước khi chạy

Ngày 20/12/2026. Mô phỏng cơ chế, giữ nguyên D6–D10 và quyết định dừng. Không huấn luyện KG hoặc dùng tập khóa. Dữ liệu tổng hợp có điều kiện trên thống kê ROLE48 đã công bố. Chỉ đọc mechanisms.csv để lấy bốn hồ sơ như HIER48. Chỉ tiêu so khớp dưới đây dùng kết quả lịch sử đã biết nên không phải kiểm định xác nhận. Không khớp lại tham số, đổi seed, loại khối, tăng mẫu hay chọn ứng viên sau khi xem kết quả.

## Thiết kế chung

Hai luồng độc lập [312202648, nhánh, lần lặp, tổ hợp]. Nhánh 0 là P3.0, nhánh 1 là P3.1. Các phương án trong cùng lần dùng cùng số ngẫu nhiên cơ sở. Đơn vị Monte Carlo là lần lặp đủ 8 tổ hợp × 48 khối. Mỗi khối có 6 cặp hiệu chuẩn và 1 cặp đánh giá cùng quy luật. Hai replica độc lập, 2 cỡ và 2 họ mô phỏng theo thống kê tổng hợp, không sinh topology. Thứ tự tổ hợp T01 degree A/B, T01 random A/B, T02 degree A/B, T02 random A/B. Nhóm 0–2, 3–5, ≥6 có 250/33/13 hoặc 516/60/23 ID, bậc lấy đều trong 1–2, 3–5, 6–20, cố định qua khối.

Mô hình HIER48 trên Y = log(δ+10⁻⁶), chặn về δ trong [0,2]. Trung bình −3 + 0,15 log(1+d). T và Vg từ hồ sơ, T là phương sai ID quy đổi từ trọng số EB. Phương sai dịch chung của khối A = 0,1 V thấp. Phương sai chung của cặp C = 0,35 min(Vg) và phương sai riêng Vg−C, trừ đối chứng ghi rõ. Biến chuẩn độc lập trước biến đổi, hiệu ứng ID bền qua khối nếu không chỉ định khác. So sánh cờ δ > Q95 nghiêm ngặt. Dùng Wilson điều chỉnh 48 khối, t47, phương sai suy biến thì chưa kết luận. Trọn khoảng trong 2–9% là đạt, rời dải là trượt rõ. Báo đủ 24 ô và có ít nhất một trượt theo từng lần. Không chấm cổng dương, panel hay G3.

## P3.0 · EB gốc, 512 lần ghép cặp mỗi phương án

- normal dùng mô hình chuẩn. offset thay dịch chuyển khối chung cho cả bảy vị trí bằng Bernoulli 5% chuẩn hóa cùng phương sai. Đây là đối chứng bất biến tịnh tiến.
- volatility thay độ lệch chuẩn cú sốc chung của cặp theo khối. 5% khối nhân 4, mọi khối chia √1,75. student thay nhiễu chung của cặp bằng t4 chia √2.
- pulse dùng Z = √0,2 N + √0,8 (I−0,02)/√(0,02×0,98) cho thành phần chung của cặp. I độc lập xác suất 2% tại mỗi vị trí. cluster giữ phân bố biên nhưng I chỉ xuất hiện trong 10% khối hoạt động, với xác suất 20% mỗi vị trí trong khối đó. Phụ thuộc giữa vị trí là thử thách cố ý.
- scale nhân cả cú sốc chung và nhiễu riêng của từng cặp với 4 khi I xuất hiện độc lập 2%, sau đó chia √1,30.
- hub dùng pulse với tỷ phần phương sai chung lần lượt 0,20/0,35/0,70 theo nhóm, giữ tổng Vg và cùng Z. strong tăng C lên 0,70 min(Vg) cho mô hình chuẩn. strong_pulse dùng C này với pulse. Mọi biến đổi giữ phương sai biên trước chặn. Đây là giả định thử nghiệm, không phải tham số ước lượng từ cờ KG.
- Chính là tần suất ít nhất hai ô bậc cao trượt dưới 2%, trượt đúng hai ô ROLE48 (T01 degree A và T02 degree B bậc cao, không thêm ô trượt), và chênh lệch tuyệt đối T02 degree A/B bậc cao ≥84/1.104. Báo riêng chênh có hướng A−B ≥84/1.104. Đối chiếu từng cực trị T01 A ≤2, T02 A ≥90, T02 B ≤6 và đồng thời cả ba, tất cả thuộc degree bậc cao. Cực trị đếm khác với quyết định Wilson.
- Phụ gồm số khối có cờ, mức tập trung trong 5 khối có nhiều cờ bậc thấp nhất theo thứ tự giảm dần (hòa ưu tiên chỉ số nhỏ), tỷ lệ ≥64/90 khi tổng dương, tương quan Pearson giữa số cờ thấp/cao, số khối T02 degree B có cờ ≤5. Ghi mẫu số hợp lệ. Báo cờ theo có/không xung ở khâu hiệu chuẩn và đánh giá cho nhánh xung. Báo sai số Monte Carlo ghép cặp với normal và độ ổn định giữa hai nửa. Phân tích mô tả, không điều chỉnh D6.

## P3.1 · QR loại fold ID, 96 lần ghép cặp

Hiệu ứng ID khối b là √T (√λ Uᵢ + √(1−λ) Wᵢᵦ). U và W độc lập chuẩn, chung qua bảy vị trí trong khối. λ = 0, 0,5, 0,9, 1 tương ứng fresh, half, persistent, fixed. Tổng phương sai biên giữ nguyên. Dùng mã QR B2.2 gốc, cùng d, fold theo ID, mức phạt và mọi nhiễu khác trên bốn phương án. Hiệu ứng không dùng để khớp QR.
- shuffle hoán vị U trong từng nhóm bậc mỗi khối, bảo toàn tập giá trị nhóm nhưng thay liên hệ với ID, bậc chi tiết và fold. weak cố định λ=1, SD ID 0,18. none đặt T=0. Hai đối chứng cường độ này thay phương sai biên. Tất cả dùng chung nhiễu còn lại.
- Chính là thay đổi rủi ro có ô QR trượt rõ, số ô đạt, tỷ lệ cờ bậc cao và độ phân tán của tỷ lệ bậc cao qua lần lặp theo tổ hợp. So sánh ghép cặp với fresh, riêng shuffle/weak/none so với fixed. Chẩn đoán theo 13 và 23 ID, tỷ trọng cờ lớn nhất một ID, số ID có cờ, tương quan số cờ theo ID giữa hai nửa 24 khối, liên hệ giữa phần đuôi hiệu ứng ID và tỷ lệ cờ. Tương quan chỉ tính khi cả hai biến có phương sai dương.
- Đối chứng EB và phân vị biên lý thuyết khi biết tham số sinh, điều kiện trên dịch chung khối, tích phân hiệu ứng ID, cặp và nhiễu riêng. Tham chiếu lý thuyết chỉ dùng chẩn đoán sai số QR và ảnh hưởng lấy mẫu hữu hạn, không phải ứng viên hoặc ngưỡng thay thế. Không phân loại lại ROLE48.

## Bất định và truy xuất

Lưu số cờ và chẩn đoán theo khối. Mỗi nhánh chỉ tổng hợp sau đủ tệp và biên nhận SHA-256. MCSE cho chênh lệch là SD chênh lệch trong cặp chia căn số lần lặp. Báo cận trên nhị thức chính xác một phía 95% khi không gặp sự kiện. Các khoảng Monte Carlo không thể hiện sai số chuyển từ mô phỏng sang KG. Các đối chiếu bổ sung sau khóa được ghi riêng.
