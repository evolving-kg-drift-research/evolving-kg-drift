# M2-B4 · Nền nhiễu, bảo toàn tín hiệu và suy luận với chín chuyển tiếp

Ngày 13/12/2026 · Dev · IMPLEMENTED và TESTED · **H1 vẫn bị chặn**

**Kết luận.** Khi khởi tạo theo ID, nền ghép tăng trưởng khôi phục được phần lớn khả năng phân biệt can thiệp trên hai đồ thị Dev. Tỷ lệ báo trên các nút không bị sửa trực tiếp còn cao và độ nhạy phụ thuộc mạnh vào bậc. Có thể giữ nền này để nghiên cứu song song với nền sáu cặp theo protocol. Chưa có cơ sở thay quy tắc chính, chọn một điểm duy nhất hay dùng chín chuyển tiếp để xác nhận H1.

[Thiết kế lưu trước khi huấn luyện](../research_notes/M2-B4-20261213/design.json) · [Nhật ký](../research_notes/M2-B4-20261213/progress.md) · [Kết quả B3](M2-B3-ket-qua-Dev.md) · [SHA-256 bốn manifest](../research_notes/M2-B4-20261213/manifests.json)

## 1. Nền nhiễu khi khởi tạo theo ID và KG tăng trưởng

### Câu hỏi đo lường

Hai lần học với seed khác nhau trên cùng snapshot thay đổi cả khởi tạo. Khi đo theo thời gian với cùng seed và khởi tạo gắn ID, vector khởi tạo của ID cũ được giữ lại. Số ứng viên âm, thứ tự cập nhật, quan hệ dùng chung và thành phần đồ thị vẫn có thể thay đổi. Hai phân phối khoảng cách này không mặc nhiên hoán đổi được. [Méroué, Gandon và Monnin, bản thảo 2026](https://arxiv.org/abs/2606.03365) phân tích các nguồn bất ổn của KGE. [Dubossarsky, Weinshall và Grossman, 2017](https://aclanthology.org/D17-1118/) dùng điều kiện đối chứng để nhận diện thiên lệch khi đo biến đổi biểu diễn từ. B4 vận dụng nguyên tắc đối chứng vào KGE. Các bài này không xác nhận công thức hoặc ngưỡng của B4.

**Đại lượng thử nghiệm** là mức dịch chuyển biểu diễn vượt trung vị của các ID so sánh khi phần mới của KG tách rời các ID cũ, dưới chính cách ghép seed và huấn luyện đang xét. Nền này bao gồm tác động toàn cục của việc tăng KG. Nó chỉ đại diện cho một cơ chế tăng trưởng. Một điểm cao chưa chứng minh thực thể thay đổi nghĩa, sự kiện ngoài đời thay đổi hay QA suy giảm.

### Đối chứng và cách tách mẫu

Dùng Parquet Dev đã xem ở B3. Đồ thị gốc giữ nguyên cutoff. Tạo hai biến thể thử nghiệm trong thư mục riêng. Nhánh **rời** thêm tất cả cạnh có cả hai đầu mới ở mốc sau. Nhánh **nối** hoán đổi đuôi giữa một cạnh cũ và một cạnh mới cùng quan hệ, 24 lần, thuộc `works_at` hoặc `developed_by`. Giữ nguyên tập ID, bậc, số cạnh, thứ tự vị trí huấn luyện và số lần mỗi đuôi xuất hiện theo quan hệ giữa hai nhánh. Có 24 đuôi cũ mục tiêu và 24 đầu cũ khác cũng bị chạm. Mỗi nhóm bậc ban đầu 0–2, 3–5, ≥6 có tám đuôi. Không dùng nhãn can thiệp để căn chỉnh.

| Cặp Dev | Gốc, nút / cạnh | Rời hoặc nối | Mốc sau đầy đủ | Nút cũ không bị sửa trực tiếp |
|---|---:|---:|---:|---:|
| T01→T02 | 296 / 291 | 527 / 460 | 599 / 586 | 248 |
| T02→T03 | 599 / 586 | 780 / 698 | 876 / 874 | 551 |

- TransE-L2, 64 chiều, 400 epoch, seed 13, 37, 101. Khởi tạo thực thể và quan hệ theo ID. Tách luồng ngẫu nhiên cho thứ tự, phía thay thế và đề xuất mẫu âm. Ghép luồng giữa các nhánh trong mỗi khối. Mỗi cặp có sáu khối hiệu chuẩn gốc–rời và sáu khối đánh giá gốc–rời–nối với miền ngẫu nhiên riêng. Tổng 180 lượt học. Mỗi cặp chỉ có một cấu hình cạnh can thiệp.
- Procrustes có tâm, năm fold tách nút đo khỏi nút dùng khớp. Đủ chín so sánh mỗi fold. 36 lần đo trong thí nghiệm cộng bốn lần đo lại ở B3 cho 1.800 fold theo cặp mô hình. δ là trung vị ba khoảng cách 1 − cosine cùng seed sau căn chỉnh.
- **within6** lấy trung vị sáu khoảng cách giữa seed khác nhau trên cùng snapshot cho từng ID, ba ở mỗi phía. Tính lại cho từng nhánh. Đối chiếu với triển khai B3. **growth** gộp δ của các ID khác thuộc cùng nhóm bậc đã gộp qua sáu khối hiệu chuẩn rời. T01 phải gộp cả ba nhóm, T02 còn hai nhóm 516 và 83 ID. **growth50** dùng 50 ID gần nhất theo khoảng cách log(1 + bậc), phá hòa theo chỉ số chuẩn. Cả hai nền tăng trưởng cố định giữa rời và nối. Luôn loại ID đang đo khỏi mọi lượt lập nền và đòi hỏi ít nhất 50 ID khác nhau.
- Với tập tham chiếu L, đặt r = δ − median(L), zMAD = r / (1,4826 × MAD(L) + 0,0001), SED⁺ = max(0, zMAD). So sánh thêm zIQR = r / (IQR(L) / 1,349 + 0,0001) và thứ hạng thực nghiệm tính nửa số hòa. Kiểm tra δ > Q95 với thống kê thứ tự ⌈0,95 × |L|⌉, độc lập với cờ SED⁺ ≥ 2. Mỗi cờ chỉ là một phép đo trong B4.

### Kết quả phát hiện

Tất cả các ô là phần trăm trung bình qua sáu khối đánh giá. Cột “mới vượt” đòi hỏi cùng ID chưa vượt khi rời và vượt khi nối. MCSE là sai số chuẩn Monte Carlo giữa khối, tính bằng điểm phần trăm, có điều kiện trên đồ thị, can thiệp và nền đã lập. Không coi các ID dùng chung mô hình là mẫu độc lập.

| Cặp | Nền | Q95 rời, toàn bộ ± MCSE | Đuôi rời | Đuôi nối | Đuôi mới vượt | Nút không chạm khi nối | Đuôi ≥6 khi nối |
|---|---|---:|---:|---:|---:|---:|---:|
| 01→02 | within6 | 0,00 ± 0,00 | 0,00 | 0,69 | 0,69 | 0,00 | 0,00 |
| 01→02 | growth | 6,08 ± 0,34 | 7,64 | 62,50 | 54,86 | 30,24 | 0,00 |
| 01→02 | growth50 | 6,02 ± 0,68 | 9,72 | 63,89 | 54,17 | 27,69 | 4,17 |
| 02→03 | within6 | 0,00 ± 0,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| 02→03 | growth | 4,23 ± 0,62 | 3,47 | 82,64 | 79,17 | 34,54 | 47,92 |
| 02→03 | growth50 | 4,76 ± 0,70 | 2,08 | 84,72 | 82,64 | 35,66 | 54,17 |

**Hiệu chuẩn theo bậc vẫn yếu.** Khi rời, ba nhóm bậc của growth lần lượt vượt Q95 ở 7,20 / 0 / 0% và 3,88 / 8,89 / 0%. Với growth50 là 5,67 / 9,60 / 3,85% và 4,88 / 5,56 / 0%. Nhóm ≥6 chỉ có 13 và 23 ID. Sửa một cạnh cho mỗi đuôi tạo liều tương đối 1/bậc. Chưa tách được ảnh hưởng của bậc khỏi liều. So sánh tăng trưởng với within6 cũng thay đổi cách gộp mẫu và việc giữ nền cố định, nên không thể quy toàn bộ cải thiện cho khởi tạo.

**Hai cờ không tương đương.** Với growth khi rời, SED⁺ ≥ 2 báo 7,66% và 1,36% so với Q95 báo 6,08% và 4,23%. Ở đuôi nối T01→T02 với within6, hai số là 15,28% và 0,69%. Dùng Q95 để kiểm tra đuôi thực nghiệm, SED⁺ để mô tả cường độ phía dương. Không suy ra p-value hoặc gộp hai cờ thành quy tắc mới.

[Bảng phát hiện](../outputs/m2_b4_20261213/scores/detection.csv) · [Theo khối](../outputs/m2_b4_20261213/scores/detection_blocks.csv) · [Các fold](../outputs/m2_b4_20261213/scores/folds.csv)


## 2. Điểm nào giữ được tín hiệu?

So sánh trên cùng 24 đuôi. Điểm thắng ghép cặp bằng tỷ lệ tăng cộng nửa tỷ lệ hòa. AUROC so sánh mọi cặp điểm nối và rời trong cùng khối với nửa trọng số khi hòa. Mỗi ô ghi T01→T02 / T02→T03. Chỉ tiêu thứ nhất trả lời một ID có tăng điểm hay không. AUROC trả lời liệu mức điểm có phân tách được hai điều kiện.

| Nền và điểm | Thắng ghép cặp | Hòa (%) | AUROC giữa hai nhánh |
|---|---:|---:|---:|
| within6, SED⁺ | 0,708 / 0,649 | 58,33 / 70,14 | 0,708 / 0,649 |
| within6, r | 0,653 / 0,931 | 0 / 0 | 0,630 / 0,895 |
| within6, zMAD | 0,861 / 0,972 | 0 / 0 | 0,747 / 0,914 |
| growth, SED⁺ | 0,924 / 0,955 | 13,89 / 9,03 | 0,799 / 0,909 |
| growth50, δ | 0,917 / 1,000 | 0 / 0 | 0,794 / 0,901 |
| growth50, r | 0,917 / 1,000 | 0 / 0 | 0,817 / 0,908 |
| growth50, zMAD | 0,917 / 1,000 | 0 / 0 | 0,821 / 0,917 |
| growth50, zIQR | 0,917 / 1,000 | 0 / 0 | 0,821 / 0,916 |
| growth50, thứ hạng | 0,913 / 1,000 | 0,69 / 0 | 0,815 / 0,914 |
| growth50, SED⁺ | 0,941 / 0,958 | 7,64 / 8,33 | 0,829 / 0,914 |

**Cách đọc.** Với nền cố định cho ID i và mẫu số sᵢ dương, Δrᵢ = Δδᵢ và Δzᵢ = Δδᵢ/sᵢ. Việc các điểm có dấu cho cùng chiều thay đổi là hệ quả đại số. Cắt phần âm biến cả tăng lẫn giảm dưới 0 thành hòa. Ví dụ ở T01→T02, growth50 cho SED⁺ thắng 0,941 nhưng chỉ khoảng 90,28% tăng nghiêm ngặt, thấp hơn 91,67% của r. Không có bằng chứng ổn định để chọn MAD hay IQR theo chênh lệch AUROC vài phần nghìn. Giữ r để diễn giải theo đơn vị khoảng cách, zMAD để theo dõi cả hai phía và SED⁺ cho câu hỏi vượt nền phía dương. Giá trị r âm chỉ cho biết khoảng cách dưới trung vị tham chiếu.

### Chẩn đoán bổ sung sau khi xem kết quả

1. **Định vị trong cùng KG.** So sánh đuôi nối với nút không chạm cùng nhóm bậc, loại 24 đầu cũ có thay đổi. AUROC của growth50 với zMAD là 0,997 / 0,912 / 0,611 theo bậc ở cặp đầu và 0,995 / 0,978 / 0,725 ở cặp sau. Với SED⁺ tương ứng 0,997 / 0,912 / 0,635 và 0,995 / 0,978 / 0,696. Với within6, SED⁺ đạt 0,500 ở cả hai nhóm bậc cao. Phát hiện can thiệp trên toàn đồ thị và định vị đúng ID là hai yêu cầu khác nhau.
2. **Độ nhạy với phép căn chỉnh.** Với growth, tỷ lệ vượt Q95 ở nút không chạm đi từ 5,71 / 4,36% khi rời lên 30,24 / 34,54% khi nối. Nếu đổi trọng số sang nhánh nối và giữ tâm cùng phép quay của nhánh rời, vẫn có 33,20 / 28,77% vượt. Nếu chỉ đổi tâm và phép quay, giữ vector rời, tỷ lệ là 55,85 / 38,08%. Hai tổ hợp chéo phụ thuộc hệ tọa độ và không cộng được thành đóng góp nhân quả. Việc khớp lại phép căn chỉnh chưa giải thích hết biến động. Các nút không chạm vẫn có thể chịu ảnh hưởng gián tiếp khi huấn luyện, do đó không được coi tỷ lệ này là tỷ lệ dương tính giả đã biết.
3. **Chuyển sang KG Dev đầy đủ.** Dùng hai bộ trọng số B3 A/B, 249 truy vấn lặp, mỗi truy vấn lấy trung vị trên các ID hỗ trợ duy nhất ở mỗi chuyển tiếp. Không đọc RR quan sát. Tỷ trọng bốn truy vấn lớn nhất tính theo tổng bình phương chênh lệch điểm giữa hai chuyển tiếp sau khi trừ trung bình. Đây là tỷ trọng biến thiên của biến giải thích trên panel hai mốc, chưa đo ảnh hưởng tới hệ số H1.

| Nền và điểm | Số hàng bằng 0 trên 498, A / B | Truy vấn đổi điểm trên 249, A / B | Tỷ trọng bốn truy vấn (%) A / B | Tương quan thay đổi A, B |
|---|---:|---:|---:|---:|
| within6, SED⁺ | 494 / 494 | 4 / 4 | 98,6 / 98,6 | ≈1,000 |
| growth, SED⁺ | 99 / 97 | 249 / 249 | 40,2 / 44,2 | 0,980 |
| growth, r | 0 / 0 | 249 / 249 | 80,1 / 80,8 | 0,978 |
| growth, zMAD | 0 / 0 | 249 / 249 | 41,9 / 45,7 | 0,979 |
| growth50, SED⁺ | 97 / 97 | 249 / 249 | 44,4 / 48,1 | 0,971 |

Tương quan gần một của within6 đi kèm chỉ bốn truy vấn thay đổi. Nền tăng trưởng giảm sự tập trung nhưng bốn truy vấn vẫn có thể chiếm trên 40% biến thiên. Nhiều điểm khác 0 chưa đủ chứng minh đo đúng hay đủ lực kiểm định. Hai bộ trọng số dùng chung đồ thị và nền hiệu chuẩn.

[So sánh điểm](../outputs/m2_b4_20261213/scores/retention.csv) · [Định vị](../outputs/m2_b4_20261213/diagnostics/localization.csv) · [Căn chỉnh chéo](../outputs/m2_b4_20261213/diagnostics/crossed.csv) · [Truy vấn](../outputs/m2_b4_20261213/diagnostics/query.csv)


## 3. Suy luận khi chỉ có chín chuyển tiếp

### Thiết kế mô phỏng

Chỉ dùng cấu trúc truy vấn × chuyển tiếp × thực thể đầu của B3, gồm 23.492 hàng, 6.294 truy vấn và chín chuyển tiếp. Mỗi khối sinh biến giải thích và RR mới. Không khớp tham số vào kết quả H1 Dev. 384 khối ngẫu nhiên dùng chung lượt rút giữa các phương pháp, năm kịch bản, bốn hiệu ứng 0 / 0,01 / 0,02 / 0,04 và bốn phép kiểm định hai phía mức 5%. Có đủ 30.720 dòng, không có dòng mất ước lượng. Mỗi ô chỉ có 384 lần lặp.

- Với các biến dấu độc lập đồng xác suất ±1, Z = (Hₕ,ₜ + Hₕ,ₜ₊₁ + √2 εᵢₜ) / 2. Hai chuyển tiếp kề nhau chia sẻ một checkpoint của cùng thực thể đầu h. Dùng X = Z hoặc X = B(1 + Z/2)/√0,115 với B Bernoulli(0,1) độc lập để tạo 90% số 0 trước khi trừ hiệu ứng cố định. Cả hai có phương sai biên bằng một.
- Sinh RR bằng 1 hoặc 0,1 với xác suất nhận 1 là 0,5 + [0,03(Qᵢ + Tₜ) + 0,025Nₕ,ₜ₊₁ + (β + 0,01Sₜ)Xᵢₜ] / 0,9. S là cú sốc hệ số theo thời gian, độc lập hoặc tổng chuẩn hóa hai hay bốn biến dấu liên tiếp. Kịch bản thưa dùng S phụ thuộc kề. Kịch bản nhiễu chung thay N độc lập bằng chính H của checkpoint sau. Khi đó X tương quan với sai số ngay cả ở β cấu trúc bằng 0. Phần này kiểm tra nguy cơ nhiễu chung, tỷ lệ bác bỏ không còn diễn giải là sai số loại I của hệ số hồi quy quan sát.
- **Webb WCB** áp đặt giả thuyết gốc, cụm theo chuyển tiếp, 399 lượt rút mỗi lần mô phỏng. Đã đối chiếu một số p-value với hàm dự án. **CV3J** bỏ lần lượt một chuyển tiếp, ước lượng lại cả hai hiệu ứng cố định, dùng phương sai 8/9 nhân tổng bình phương độ lệch của chín hệ số quanh trung bình của chúng và mốc t₈. Tham khảo [MacKinnon, Nielsen và Webb, 2023](https://arxiv.org/abs/2301.04527). Bỏ một cụm không tự khử phụ thuộc liên thời gian.
- **t ba nhóm** ước lượng riêng từng nhóm, chia trung bình ba hệ số cho sai số chuẩn giữa nhóm, dùng mốc t₂. Nhóm liên tiếp [1–3], [4–6], [7–9] còn 608 / 2.673 / 4.936 truy vấn lặp trong nhóm. Nhóm cách quãng [1–2], [4–5], [7–9] còn 249 / 1.799 / 4.936, bỏ chuyển tiếp 3 và 6. [Ibragimov và Müller, 2010](https://www.princeton.edu/~umueller/tstat.pdf) yêu cầu có cơ sở coi các ước lượng nhóm gần chuẩn, độc lập và cùng kỳ vọng dưới giả thuyết gốc. Chia nhóm theo lịch không bảo đảm điều này. Một mốc cách quãng không chặn hết MA(3). Khi hiệu ứng khác nhau theo giai đoạn, trung bình đều ba hệ số có thể khác tham số TWFE toàn panel.

### Tỷ lệ bác bỏ ở β = 0 (%)

| Kịch bản | Webb WCB | CV3J | t liên tiếp | t cách quãng |
|---|---:|---:|---:|---:|
| Cú sốc hệ số độc lập | 10,68 | 6,77 | 5,21 | 2,34 |
| Phụ thuộc kề MA(1) | 10,16 | 6,51 | 3,65 | 3,12 |
| Phụ thuộc MA(3) | 21,35 | 15,10 | 4,17 | 4,43 |
| X thưa, MA(1) | 14,32 | 11,98 | 5,73 | 3,65 |
| Nhiễu chung, MA(1), kiểm tra sức chịu đựng | 43,23 | 32,81 | 7,81 | 4,69 |

### Tỷ lệ phát hiện (%) theo hiệu ứng trên một độ lệch chuẩn biên của X giả lập

| Kịch bản | β | Webb WCB | CV3J | t liên tiếp | t cách quãng |
|---|---:|---:|---:|---:|---:|
| MA(1) | 0,02 | 90,36 | 81,25 | 30,21 | 15,89 |
| MA(1) | 0,04 | 100,00 | 100,00 | 76,04 | 48,18 |
| MA(3) | 0,02 | 86,46 | 79,69 | 29,95 | 16,67 |
| MA(3) | 0,04 | 100,00 | 100,00 | 72,40 | 48,18 |

Ở MA(3) và β = 0, MCSE lần lượt là 2,09 / 1,83 / 1,02 / 1,05 điểm phần trăm. Với β = 0,02, độ bao phủ khi kiểm định tại tham số sinh là 78,12 / 83,33 / 95,57 / 96,09%. Tỷ lệ phát hiện cao của hai phương pháp đầu đi cùng tình trạng bác bỏ quá mức. Nhóm liên tiếp có MCSE 2,34 điểm phần trăm ở mức phát hiện 29,95%. Không đủ bằng chứng để khẳng định hiệu chuẩn chính xác 5% hoặc đạt power 80%. Không chuyển các mức β giả lập thành MDE của SED⁺ thật.

**Khuyến nghị.** Duy trì TWFE toàn panel để mô tả liên hệ và chẩn đoán bỏ từng chuyển tiếp. Nghiên cứu tiếp t nhóm liên tiếp như phân tích độ nhạy, kèm cách quãng để kiểm tra phụ thuộc ngắn. Chưa chọn một trong bốn phép làm kiểm định xác nhận. Nếu không thể tăng số khoảng thời gian cung cấp thông tin độc lập, cần chấp nhận phạm vi kết luận mô tả khi điều kiện suy luận không đạt.

[Kết quả và MCSE từng ô](../outputs/m2_b4_20261213/inference_r2/summary.csv) · [Cỡ mẫu từng nhóm](../outputs/m2_b4_20261213/inference_r2/groups.csv) · [Mô hình sinh B3](../research_notes/M2-B3-20261213/simulation.json)

## 4. Quyết định và công việc tiếp theo

1. **Kiểm tra khả năng chuyển nền.** Trên bộ Dev khác, tách riêng mẫu hiệu chuẩn và đánh giá theo cả cấu hình đồ thị lẫn luồng ngẫu nhiên. Định trước tăng trưởng rời, tăng trưởng có cạnh cũ–mới và mức thay đổi quan hệ. So sánh nền với số lượt tương đương, báo theo bậc và tỷ lệ cạnh thay đổi. Đừng chọn nền theo số hàng SED⁺ khác 0.
2. **Tách cường độ khỏi định vị.** Lặp nhiều tập đầu mút, đối chiếu liều cố định theo số cạnh và theo tỷ lệ bậc. Ghi riêng nút trực tiếp, lân cận và thành phần khác. Đánh giá cả r, zMAD, SED⁺, δ và mức tập trung biến thiên. Kiểm tra độc lập nhiễu dùng chung bằng bộ trọng số tách cho đo drift và tính QA trước khi diễn giải hệ số.
3. **Trước H1.** Khóa trước đại lượng, dân số, phương pháp suy luận, mức hiệu ứng quan tâm và tiêu chuẩn đánh giá trên dữ liệu độc lập. Mô phỏng lại với cấu trúc panel đủ điều kiện, phụ thuộc dài, nhiễu chung, hiệu ứng khác nhau theo thời kỳ và mức tập trung như dữ liệu. Kiểm tra sai số loại I, độ bao phủ, power và pseudo-drift. Mọi thay đổi khoa học cần phê duyệt theo protocol. Không dùng lại hai cặp đã xem làm xác nhận cuối. Giữ nguyên các điều kiện M1, G3, G4 và freeze.

## 5. Tệp, kiểm tra và tái lập

Mã mới gồm [huấn luyện](../scripts/m2_b4_fit.py), [đo điểm](../scripts/m2_b4_scores.py), [mô phỏng](../scripts/m2_b4_inference.py), [chẩn đoán bổ sung](../scripts/m2_b4_diagnostics.py), [kiểm thử](../tests/scientific/test_m2_b4.py) và [đọc lại độc lập](../research_notes/M2-B4-20261213/verify.py). Git gốc `bc161ffd`, cây làm việc có thay đổi từ trước. Manifest lưu mã băm theo tệp. Các đường dẫn outputs trỏ vào dữ liệu cục bộ ngoài Git. Cần các artifact B3 và Parquet Dev gốc. WSL2, Python 3.11.18, NumPy 2.2.6, chạy từ thư mục gốc.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src:.
root=outputs/m2_b4_20261213
python -B research_notes/M2-B4-20261213/verify.py "$root"

# Tái chạy thí nghiệm vào thư mục mới, tuyệt đối không ghi đè
dest=outputs/m2_b4_repeat
python -B scripts/m2_b4_fit.py "$dest/fit"
python -B scripts/m2_b4_scores.py "$dest/fit" "$dest/scores"
python -B scripts/m2_b4_inference.py "$dest/inference_r2"
# Phân tích chéo tái đọc đúng hai manifest gốc đã ghi trước phân tích
python -B scripts/m2_b4_diagnostics.py "$root" "$dest/diagnostics"
```

Bộ đọc lại kiểm SHA-256 của đợt gốc, danh sách checkpoint, ràng buộc đồ thị, các fold, phép loại ID, điểm truy vấn, AUROC, tỷ lệ và MCSE mô phỏng từ từng khối. Phép đọc lại không tái huấn luyện độc lập cả 180 mô hình hay chứng nhận khả năng lặp bit cho một đợt mới. 135 kiểm thử chọn lọc đạt. Có hai cảnh báo chia khi tính t trong fixture TWFE ở `src/statistics/two_way_fixed_effects.py:168`. Ruff toàn kho đạt. Phạm vi chỉ Dev, chưa EXECUTED hay VERIFIED ở Production.
