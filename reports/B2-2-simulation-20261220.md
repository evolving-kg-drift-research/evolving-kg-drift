# B2.2 · Thử nghiệm thiết kế sửa đổi trên mô phỏng độc lập

Đọc cùng [kết quả và công thức Dev](B2-2-20261220.md). Mục đích là tìm điều kiện cần cho việc đầu tư thử nghiệm KG mới. Không đưa kết quả mô phỏng vào số ô đạt trên KG. Tất cả mô phỏng dùng seed tách biệt với huấn luyện, không đọc embedding để khớp.

## 1. Giới hạn độ chính xác

Trong trường hợp thuận lợi nhất $N_e=Mn$, đảo bất đẳng thức Wilson ở hai biên $L=.02,U=.09$ cho điều kiện cần với số cờ $H$:

$$
\lceil MnL+t\sqrt{MnL(1-L)}\rceil\le H\le
\lfloor MnU-t\sqrt{MnU(1-U)}\rfloor .
$$

Với T01 hub có 13 ID × 16 khối, hai đầu đều bằng 9. Ngay cả 9/208 cũng có thể chưa đạt nếu biến thiên giữa khối lớn. Ở 48 khối, miền cần là 20–41 trên 624.

[Mô phỏng độ chính xác](figures_c/b22_precision_v1/precision.csv) dùng 20.000 lần mỗi cấu hình ở tỷ lệ thật 5%. Xác suất cờ trong từng khối có phân bố Beta với $\alpha=.05(1/\rho-1)$ và $\beta=.95(1/\rho-1)$, rồi lấy mẫu nhị thức. Khi $\rho=0$ dùng xác suất cố định. Các cỡ khối dùng chung tiền tố để giảm nhiễu so sánh.

| Tương quan nội khối | 16 khối | 48 khối | 96 khối |
|---|---:|---:|---:|
| 0 | 8,51% | 94,43% | 99,98% |
| 0,025 | 4,93% | 86,19% | 99,70% |
| 0,10 | 0,97% | 54,89% | 92,92% |
| 0,20 | 0,15% | 24,70% | 73,59% |

Mỗi ô là xác suất CI nằm trọn dải cho **một** nhóm 13 ID trong mô hình giả định. Sai số chuẩn Monte Carlo tối đa khoảng 0,36 điểm phần trăm. Không suy ra xác suất đạt đồng thời 24 ô. 16 khối phù hợp phát hiện lỗi lớn hơn là xác nhận đủ chính xác. Tăng khối không sửa sai lệch hệ thống.

## 2. Cơ chế sinh và quy tắc đánh giá

Dùng hai kích thước giả lập với số ID theo bậc (250,33,13) và (516,60,23). Không dùng topology thật. Bậc được lặp tuần tự trong 1–2, 3–5 và 6–23. Nhãn random và degree chỉ khác hệ số thang 0,13 và 0,18. Có hai replica độc lập, 24 ô mỗi lượt. Mô phỏng trên thang log liên tục, không áp giới hạn hình học của khoảng cách cosine. Đây là kiểm tra thống kê, không mô phỏng đầy đủ TransE.

V1 và V3 dùng $Y_{ij}=-3+0.16x_i+0.28\sin(2x_i)+0.12\cos(i)+s_i\epsilon_{ij}$ với $x_i=\log(1+d_i)$. Nhánh chuẩn dùng nhiễu chuẩn tắc và thang cố định. Nhánh không đồng nhất nhân thang với $(1,1.25,0.65)$ theo nhóm và $1+0.3\sin(i)$ theo ID. Nhánh lệch phải biến đổi chuẩn thành lognormal hệ số 0,45 rồi chuẩn hóa về trung bình 0, phương sai 1. Thêm sốc chuẩn chung $U_j$ cho cả cặp theo $\sqrt{1-0.45^2}\epsilon_{ij}+0.45U_j$. Kịch bản dịch chuyển trừ thêm 0,5 đơn vị nhiễu chuẩn hóa ở cặp thứ bảy. Các hệ số là giả định kiểm tra sức chịu đựng, không phải tham số ước lượng từ KG.

Với 6 lượt nền độc lập của cùng ID, dùng thống kê dự báo

$$T_i=\frac{Y_{i6}-\bar Y_{i,0:5}}{s_{i,0:5}\sqrt{1+1/6}}.$$

Ở đây mẫu số dùng SD mẫu của sáu lượt. Nếu các lượt chuẩn độc lập cùng trung bình và phương sai theo ID, T có phân bố Student 5 bậc tự do. Nhánh student dùng phân vị một phía 95% của phân bố này. Nhánh bank dùng thống kê T của 96 khối tham chiếu riêng cho từng quy mô, cơ chế, replica và nhóm. Với $N=96n_g$, lấy hạng $\lceil .95(N+1)\rceil$. Cờ bật khi T lớn hơn ngưỡng, tương đương so log khoảng cách với phân vị dự báo riêng ID. Không tính bảy lượt như bảy khối độc lập. Không dùng dữ liệu đánh giá để ước lượng ngưỡng.

Mọi kết luận trong các bảng dưới dùng Wilson điều chỉnh theo khối, CI 95% nằm trọn 2–9%. Những mô phỏng này chỉ kiểm tra nhánh âm. Không có độ nhạy, AUROC, far hoặc panel của mô hình mới.

## 3. V1 · Dùng phân bố phần dư từ khối độc lập

[Kế hoạch](../research_notes/M2-B22-20261220/simulation.json) · [Bảng ô](figures_c/b22_sim_v1/cells.csv) · [Số đếm](figures_c/b22_sim_v1/blocks.csv)

Seed 22022026. Tách 96 khối tham chiếu, 48 khối phát triển và 96 khối đánh giá theo miền RNG. Các phương án dùng chung khối đánh giá. Bảng ghi số ô có CI đạt trên 24 ô đánh giá.

| Điều kiện | EB chính | Student | Bank |
|---|---:|---:|---:|
| Chuẩn đồng nhất | 24 | 24 | 24 |
| Phương sai khác nhau | 16 | 24 | 24 |
| Lệch phải và sốc chung | 16 | 13 | 24 |
| Dịch chuyển khi đánh giá | 14 | 24 | 13 |

Bank xử lý được đuôi lệch trong lần đánh giá này nhưng phụ thuộc vào tính tương đồng giữa hai mẫu. Student đạt khi có dịch chuyển âm dù trước đó báo nhiều trên mẫu lệch phải. Khả năng hai sai lệch bù nhau cần được xem xét, không chọn Student theo riêng hàng cuối.

## 4. V2 · Ghép một đối chứng riêng cho mỗi ID và cặp

[Kế hoạch](../research_notes/M2-B22-20261220/paired.json) · [Kết quả](figures_c/b22_sim_v2/cells.csv) · [Số đếm](figures_c/b22_sim_v2/counts.csv)

Seed 22022027, năm lần mô phỏng độc lập. Mỗi lần có 96 khối tham chiếu và 96 khối đánh giá. Sinh hai chuỗi cho mỗi ID với sai số riêng độc lập, trung tâm riêng chuẩn có trung bình −3 và SD 0,3, cùng thang theo ID. Trong các kịch bản sốc, chuỗi đích nhận $U$ và đối chứng nhận $\lambda U$ kể cả phần dịch chuyển. Áp dụng thống kê T cho hiệu hai chuỗi. Khi $\lambda=1$, thành phần chung triệt tiêu theo thiết kế. Khi $\lambda=0$, đối chứng chỉ thêm nhiễu riêng. Không có giả định rằng KG thực có sẵn chuỗi này.

| Kịch bản | Bank không ghép | Bank ghép | Student ghép |
|---|---:|---:|---:|
| Chuẩn | 120 | 120 | 120 |
| Không đồng nhất | 120 | 120 | 120 |
| Lệch phải, cùng sốc | 119 | 120 | 120 |
| Dịch chuyển, ghép hoàn toàn | 73 | 119 | 120 |
| Dịch chuyển, ghép một nửa | 72 | 116 | 120 |
| Dịch chuyển, không chung sốc | 77 | 87 | 105 |

Mẫu số mỗi cột là 5 × 24. Đây là các quyết định riêng, không gộp để xét đạt. Hiệu hai chuỗi có thể làm tăng phương sai và che tín hiệu thật. Trước khi áp dụng cần chứng minh đối chứng không bị can thiệp và kiểm tra lại độ nhạy. Không dùng các nút được chọn theo cờ đầu ra làm đối chứng.

## 5. V3 · Tái tạo đúng vai trò đánh giá trong một đợt thí điểm riêng

[Kế hoạch](../research_notes/M2-B22-20261220/pilot.json) · [Kết quả](figures_c/b22_sim_v3/cells.csv) · [Số đếm](figures_c/b22_sim_v3/counts.csv)

Seed 22022028. Năm lần lặp độc lập. Mỗi lần có hai nguồn tham chiếu 96 khối độc lập và 96 khối đánh giá chung. Baseline lấy cặp dự báo từ cùng cơ chế với 6 cặp nền. Role-matched dành cặp thứ bảy của mỗi khối thí điểm cho đúng quy trình dự kiến khi đánh giá. Tính T trên cặp này, khóa phân vị từ thí điểm trước khi lấy mẫu đánh giá. Trong shift_stress, mô phỏng chủ động cho thí điểm chịu cùng độ lệch −0,5 như đánh giá. Đây là giả định về khả năng vận chuyển phân bố, không phải thuật toán tự phát hiện dịch chuyển. Trong new_shift, cả hai nguồn tham chiếu không chịu độ lệch mới.

| Điều kiện | Baseline đạt /120 | Đúng vai trò đạt /120 | Đạt theo từng lần /24 | Tỷ lệ cờ trung bình của phương án mới |
|---|---:|---:|---|---:|
| Chuẩn | 120 | 120 | 24, 24, 24, 24, 24 | 4,98% |
| Không đồng nhất | 120 | 120 | 24, 24, 24, 24, 24 | 4,94% |
| Lệch phải, sốc chung | 118 | 119 | 24, 24, 24, 23, 24 | 4,99% |
| Dịch chuyển lặp lại được | 81 | 119 | 24, 24, 24, 23, 24 | 5,09% |
| Dịch chuyển chỉ ở đánh giá | 77 | 70 | 10, 16, 14, 18, 12 | 2,64% |

Hai ô chưa kết luận trong bốn hàng đầu đều ở lần thứ tư, S1 degree B hub. Tỷ lệ 7,29% có CI 5,44–9,71% và 7,77% có CI 6,10–9,86%. Không bỏ lần này. Ở hàng cuối cả hai nhánh đều học từ nền không dịch chuyển, khác nhau do lấy mẫu. Không kết luận phương án mới tệ hơn từ chênh lệch 70 và 77. Không thay ngưỡng hay chạy lại để tìm seed thuận lợi.

## 6. Quyết định nghiên cứu

- Có thể đạt mục tiêu trong mô phỏng với một số cơ chế xác định. Chưa có bằng chứng phương án nào đáp ứng tất cả điều kiện. Không thể nhận diện một dịch chuyển chỉ xuất hiện tương lai từ sáu lượt nền giống nhau giữa hai thế giới giả định. Nếu $F_0$ và $F_1$ khác nhau tại cùng ngưỡng q thì $1-F_0(q)$ và $1-F_1(q)$ không cùng bằng 5%. Kết luận này không loại trừ khả năng cả hai nằm trong một dải dung sai rộng.
- Ưu tiên kiểm tra tính ổn định của vai trò cặp qua các đợt độc lập trước khi đề xuất V3. Nếu không có dấu hiệu tính lặp, không có cơ sở dùng hiệu chỉnh theo vai trò. Nếu có, cần đăng ký và phê duyệt riêng thiết kế dùng thí điểm, không dùng T07 làm nguồn thí điểm.
- Với 8 tổ hợp và 3 seed, một khối đầy đủ 6 cặp nền cùng 1 cặp dự báo âm cần 42 lượt học. Thí điểm 96 khối × 8 và đánh giá độc lập 96 khối × 8 có nhánh dương 50% sẽ cần 96 × 8 × (42 + 45) = 66.816 lượt nếu không tái sử dụng. Đây là ngoại suy chi phí, chưa phải ngân sách được duyệt. Chưa gồm các liều khác. Không đề nghị chạy toàn bộ khi chưa xác định được cơ chế dịch chuyển.
