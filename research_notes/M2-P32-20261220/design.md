# P3.2 · Xung ở cặp hiệu chuẩn và cặp đánh giá

Đăng ký Dev trước chạy, ngày 20/12/2026. Mô phỏng độc lập với KG. Giữ D6–D10 và trạng thái dừng của ROLE48. Không truy cập T07, tập khóa, QA hay huấn luyện. Chỉ kế thừa hồ sơ thống kê tổng hợp T01/T02 từ P3.1c. Mục tiêu là kiểm tra liệu giảm trọng số ở đuôi phân phối hiệu chuẩn có khắc phục việc bỏ sót mà vẫn kiểm soát cờ âm.

## Mẫu và can thiệp

- Seed mới 20325217. 128 lần lặp ghép cặp, cố định trước (MCSE lớn nhất của một tỷ lệ nhị phân là 4,42 điểm %, độ chính xác thăm dò). Mỗi lần có 8 tổ hợp T01/T02 × degree/random × A/B, 48 khối độc lập mỗi tổ hợp, sáu cặp hiệu chuẩn và một đánh giá. Ba bậc 0–2, 3–5, ≥6. Giữ 250/33 hoặc 516/60 ID hai bậc đầu, bậc cao lồng 13 trong 23. Không coi cỡ nhóm hay các nhánh ghép cặp là mẫu độc lập.
- Kế thừa hàm sinh ID, phân phối và chặn biên log của P3.1c (xem ../M2-P3C-20261220/design.md). Ba cơ chế local (cung Beta, p=0,08), interaction (cùng cung, độ nhạy theo h), global (p=0,02). Phương sai log-normal tĩnh. Dùng chung ID, h, cung, nhiễu nền và biến ngẫu nhiên Philox giữa phương pháp, cỡ nhóm và điều kiện. Giữ hệ số chuẩn hóa theo xác suất biên gốc 0,03 hoặc 0,02 ở mọi điều kiện.
- 2 × 2 trong từng khối. C0 không xung hiệu chuẩn, C1 ép đúng một trong sáu cặp (vị trí ngẫu nhiên đều). E0 không xung đánh giá, E1 ép xung đánh giá. Xung cục bộ chỉ tác động lên ID thuộc cung. Không chọn lại nếu cung rỗng. Đây là stress có kiểm soát, không suy tần suất ngoài thực tế từ bốn nhánh này. Nhánh thứ năm natural dùng Bernoulli độc lập như P3.1c, là đối chiếu chính cho hiệu chuẩn. Không dùng nhãn xung lúc ước lượng.
- 128 × 3 cơ chế × 5 điều kiện × 2 cỡ × 3 phương pháp × 24 ô = 276.480 quyết định. Không dừng sớm, chọn seed, bỏ lần lặp hay chỉnh tham số sau xem kết quả.

## Ước lượng đã khóa

EB_group và EB_smyth giữ nguyên P3.1c. EB_weight dùng cùng dự báo toàn bộ sáu cặp với EB_smyth, chỉ thay phân vị thực nghiệm của phần dư chuẩn hóa bỏ từng cặp (LOO). Với mỗi cặp j, nếu trên 20% ID có z_ij > 2 thì w_j = 1/4, còn lại w_j = 1. Đặt trước quy tắc này để giảm ảnh hưởng của dịch chuyển dương diện rộng, không loại cặp, không dùng dữ liệu đánh giá. Lấy z nhỏ nhất có tổng trọng số tích lũy ≥ 0,95 × (1 + tổng trọng số), với mỗi ID của cặp nhận cùng trọng số. Khi không giảm trọng số, khôi phục đúng rank ceil(0,95 × (6N + 1)). Đây là biến thể thực nghiệm, không giả định bảo đảm bao phủ. Hòa không gắn cờ.

## Phân tích và điểm dừng

- Cờ âm theo từng ô và CI Wilson Korn–Graubard 95% trên 48 khối như P3.1c, dải 2–9%. Thiếu phương sai ghi bất định. Báo all_ok, any_fail, inside, invalid riêng. Báo tỷ lệ cờ âm, độ nhạy Δ=0,25 và 0,40 (cộng vào log đánh giá đã chặn, chặn lại ở U), AUROC theo bậc (Mann–Whitney trên biên y−Q95 trong từng khối, hòa 1/2). Tính trung bình đều qua khối và tổ hợp. MSE bậc cao là trung bình tích (tỷ lệ cờ ID nửa đầu − 0,05) × (nửa sau − 0,05) × 10.000, không cắt âm.
- Chính là chênh EB_weight trừ EB_smyth về inside và any_fail ở natural, kèm all_ok, đối chiếu cả EB_group. Chẩn đoán cờ âm bậc cao C1E0−C0E0, C0E1−C0E0, tương tác C1E1−C1E0−C0E1+C0E0 và chênh các hiệu ứng giữa phương pháp. Ghi mức giảm trọng số. Báo trung bình và 1 MCSE (SD mẫu của chênh theo lần lặp / √128). Không kiểm định xác nhận hoặc gộp kịch bản để chọn phương pháp.
- Trước chạy kiểm thử bằng seed riêng. Lưu đăng ký chứa SHA-256 đầu vào và mã. Từ chối chạy khi sai hash hoặc đã có đầu ra. Kiểm tra lại từng chunk, mọi quyết định Wilson bằng hai cách, CPU độc lập tối thiểu một khối mỗi cơ chế × điều kiện × cỡ nhóm. Nếu sai dừng, giữ nguyên bằng chứng. Không coi kết quả mô phỏng là đạt D6, không chuyển KG hay cấp G3.
