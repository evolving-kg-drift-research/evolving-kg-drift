# Vì sao A1 cho kết quả khác nhau giữa FACT, RELATION và WN18RR?

**22/12/2026 · Phân tích hậu nghiệm trên Dev, sau E3**

FACT S1 đạt đủ 19 ô vì nền học lại vẫn bao phủ phần lớn dịch chuyển khi đồ thị tăng trưởng, đồng thời các đích can thiệp nổi bật. RELATION S1 có nền rất hẹp ở nhóm bậc cao. Tăng trưởng làm khoảng cách giữa hai đồ thị lớn lên nhiều hơn nhiễu học lại trong từng đồ thị. Ở WN18RR, cách đếm bậc gộp các thực thể có cấu trúc láng giềng rất khác nhau. Khi tách theo sự lặp lại của láng giềng, thứ tự nhiễu giảm theo bậc xuất hiện trong cả 16 khối ở từng nhóm.

[Kết quả E3 và 57 khoảng tin cậy](M2-EXT-E3-20261222.md) · [Kế hoạch](../docs/M2_EXTERNAL_BENCHMARK_PLAN.md) · [KG nội bộ](REPORT_C.md)

## 1. Hai câu hỏi cần phân biệt

Thứ tự nhiễu theo bậc là kết quả mô tả. 19 ô mỗi bộ gồm 9 ô hiệu chuẩn âm, 4 ô độ nhạy và 6 ô AUROC. Không có ô nào yêu cầu thứ tự nhiễu giảm theo bậc. WN18RR đạt 9/9 ô hiệu chuẩn mặc dù không tái hiện thứ tự. RELATION giữ thứ tự ở 16/16 khối nhưng trượt 4 ô hiệu chuẩn.

Với mỗi ID cũ, δ là trung vị ba khoảng cách giữa hai lần huấn luyện theo seed tương ứng. Nền lấy trung vị sáu khoảng cách giữa các seed trong cùng đồ thị, ba ở mỗi phía. Q95 là phân vị 95% của nền trong nhóm tham chiếu sau khi loại chính ID đó. Cờ phát hiện là δ > Q95. AUROC đo khả năng xếp hạng bằng SED⁺, nên AUROC cao vẫn có thể đi kèm nhiều cờ trên đối chứng âm.

## 2. FACT và RELATION khác nhau ở đâu?

Các số dưới đây là trung bình đều trên 16 khối. P95(δ) là phân vị thực nghiệm giữa các ID của một khối. Q95 là trung bình các ngưỡng loại từng ID. Bảng chỉ dùng đối chứng âm. Hai cột phân vị giúp đọc độ lệch của đuôi phân bố, còn tỷ lệ báo được đếm trực tiếp từng ID.

| Bộ và bậc | Nhánh | δ trung bình | P95(δ) | Q95 | Tỷ lệ báo |
|---|---|---:|---:|---:|---:|
| FACT 3–5 | Học lại | 0,01462 | 0,08002 | 0,07804 | 5,11% |
| | Ngẫu nhiên | 0,01621 | 0,09313 | 0,07633 | 5,77% |
| | Theo bậc | 0,01673 | 0,09800 | 0,07511 | 5,92% |
| FACT ≥6 | Học lại | 0,00992 | 0,05400 | 0,05258 | 5,10% |
| | Ngẫu nhiên | 0,01366 | 0,07409 | 0,05487 | 6,16% |
| | Theo bậc | 0,01455 | 0,08139 | 0,05622 | 6,33% |
| RELATION 3–5 | Học lại | 0,00675 | 0,02009 | 0,01990 | 5,10% |
| | Ngẫu nhiên | 0,01356 | 0,06166 | 0,02166 | 13,21% |
| | Theo bậc | 0,01258 | 0,05731 | 0,02198 | 10,79% |
| RELATION ≥6 | Học lại | 0,00160 | 0,00476 | 0,00464 | 5,06% |
| | Ngẫu nhiên | 0,00739 | 0,03049 | 0,00437 | 22,83% |
| | Theo bậc | 0,00692 | 0,03058 | 0,00443 | 21,60% |

Điểm dễ bỏ sót là **δ trung bình của RELATION ≥6 khi tăng trưởng ngẫu nhiên còn nhỏ hơn FACT**, trong khi Q95 của RELATION thấp hơn khoảng 12,6 lần. So với học lại, δ nhóm này tăng 4,61 lần ở RELATION và 1,38 lần ở FACT. Trên RELATION, khoảng cách trung bình giữa các seed trong từng phía chỉ khoảng 0,00174 và 0,00195. Mỗi đồ thị có biểu diễn ổn định khi học lại nhưng hai đồ thị không còn giống nhau sau căn chỉnh. Cả bốn ô trượt đều vượt 9% trong từng khối của 16/16 khối. Nhóm 0–2 vẫn đạt ở cả ba nhánh.

### Tách thay đổi khoảng cách khỏi thay đổi ngưỡng

Trong từng khối và trên đúng cùng ID, giữ Q95 của nhánh học lại để đếm lại cờ của nhánh tăng trưởng. Sau đó làm ngược lại. Đây là phép phân rã hậu nghiệm, không dùng để chấm lại E3 hoặc chọn ngưỡng mới.

| Bộ, bậc, tăng trưởng | δ học lại và Q95 học lại | δ tăng trưởng và Q95 học lại | δ học lại và Q95 tăng trưởng | Cả hai từ tăng trưởng |
|---|---:|---:|---:|---:|
| FACT ≥6 ngẫu nhiên | 5,10% | 6,26% | 4,95% | 6,16% |
| FACT ≥6 theo bậc | 5,10% | 6,55% | 4,73% | 6,33% |
| RELATION 3–5 ngẫu nhiên | 5,10% | 14,43% | 4,78% | 13,21% |
| RELATION 3–5 theo bậc | 5,10% | 11,88% | 4,67% | 10,79% |
| RELATION ≥6 ngẫu nhiên | 5,06% | 21,74% | 5,20% | 22,83% |
| RELATION ≥6 theo bậc | 5,06% | 20,80% | 5,17% | 21,60% |

Giữ Q95 cũ vẫn cho tỷ lệ cao ở cả bốn ô RELATION. Riêng nhóm 3–5, ngưỡng mới thậm chí làm tỷ lệ thấp đi. Với nhóm ≥6 ngẫu nhiên, lấy trung bình hai thứ tự thay thế cho thấy 17,15 điểm phần trăm trong mức tăng 17,77 điểm đến từ thay đổi δ, khoảng 0,62 điểm đến từ thay đổi Q95. Đây là phân rã số học, chưa xác định yếu tố nào trong huấn luyện gây dịch chuyển.

### Đối chiếu cùng thực thể và cùng bậc

Hai bản S1 có 8.708 ID chung. Giữ các ID có cùng số đầu mút cạnh ở cả hai bộ, dùng cờ từ nền đầy đủ ban đầu. Không tính lại Q95 trên tập con.

| Bậc | ID khớp | FACT học lại / ngẫu nhiên / theo bậc | RELATION học lại / ngẫu nhiên / theo bậc |
|---|---:|---:|---:|
| 0–2 | 234 | 5,42 / 6,09 / 5,98% | 5,61 / 5,88 / 5,72% |
| 3–5 | 298 | 2,68 / 2,75 / 3,00% | 5,01 / 16,84 / 12,79% |
| ≥6 | 258 | 0,65 / 1,09 / 1,14% | 5,91 / 18,44 / 17,54% |

Chênh lệch vẫn hiện diện khi giữ cùng ID và bậc. Việc ghép này chưa cân bằng quan hệ, láng giềng, ngưỡng riêng từng KG hoặc mức nhiễu ban đầu. Ở RELATION, 1.119/6.045 ID bậc ≥6 bị gắn cờ ít nhất 12/16 khối trong **cả hai** họ tăng trưởng. FACT có 275/4.840. Mốc 12 dùng để mô tả sự lặp lại, không phải tiêu chí mới.

### Vì sao phần đồ thị tách rời vẫn ảnh hưởng ID cũ?

[Bộ dựng](../research_notes/M2-B5-20261213/measurement/run_a1_screening.py) chỉ nối nút mới với nút mới trong hai nhánh tăng trưởng âm. Tuy nhiên, [bộ huấn luyện](../research_notes/M2-EXT-20261221/engine.py) dùng chung vector quan hệ, lấy mẫu âm trên toàn bộ tập ID của từng đồ thị và xáo trộn các cạnh. [Runner](../research_notes/M2-EXT-20261221/execute.py) tách miền ngẫu nhiên theo nhánh. Cùng số seed không bảo đảm cùng khởi tạo và cùng lịch. Vì vậy, đối chứng giữ nguyên cạnh cũ nhưng vẫn thay đổi bài toán tối ưu.

| Dấu hiệu cấu trúc | FACT | RELATION | WN18RR |
|---|---:|---:|---:|
| Số quan hệ quan sát | 237 | 49 | 11 |
| Số quan hệ hiệu dụng, 1/Σp² theo tỷ trọng cạnh | 81,74 | 13,94 | 3,44 |
| Tỷ trọng đầu mút của 1% ID bậc cao nhất, làm tròn xuống số ID | 15,66% | 27,31% | 11,98% |
| Bậc trung vị của nhóm ≥6 | 9 | 9 | 8 |
| Trung vị của bậc láng giềng trung vị, nhóm 3–5 | 11 | 199,5 | 7 |

Để kiểm tra quan hệ có thay đổi ngoài phép quay chung hay không, tính chênh lệch hai ma trận tích vô hướng của vector quan hệ. Lấy căn trung bình bình phương có trọng số pᵢpⱼ theo tỷ trọng cạnh gốc, trung vị ba seed rồi trung bình 16 khối. Từ học lại sang tăng trưởng ngẫu nhiên, chỉ số tăng từ 0,0753 lên 0,1680 ở FACT và từ 0,0675 lên 0,3457 ở RELATION. Với tăng trưởng theo bậc, hai giá trị lần lượt là 0,1785 và 0,3396. Chỉ số nhạy với độ dài vector. Nó hỗ trợ giả thuyết hình học quan hệ thay đổi, chưa chứng minh kênh này gây ra các cờ. WN18RR có độ tập trung quan hệ còn cao hơn nhưng vẫn đạt hiệu chuẩn.

**Vì sao FACT đạt cả 19 ô?** Ngoài 9 ô hiệu chuẩn, độ nhạy gộp đạt 80,73% và 71,35%, độ nhạy nhóm ≥6 đạt 85,94% và 71,88%, sáu AUROC đạt 0,8851–0,9819. Các CI đều đạt yêu cầu. Tuy vậy tỷ lệ báo xa khác quan hệ sau can thiệp là 11,33% và 11,87%. Mẫu số thay đổi nên tiêu chí bổ sung chưa kết luận. Đây là giới hạn của nhận định 19/19.

## 3. WN18RR và sự đảo chiều khi gộp nhóm

Đặt d là số đầu mút cạnh của ID và u là số láng giềng phân biệt, bỏ hướng và nhãn khi đếm u. Nhiều cạnh giữa cùng hai ID hoặc một cạnh tự nối có thể làm d lớn hơn u. Phân tầng dưới đây chỉ dùng để mô tả δ đã tính sẵn, không đổi nhóm tham chiếu.

| Đại lượng | Bậc 0–2 | Bậc 3–5 | Bậc ≥6 | Số khối giảm nghiêm ngặt |
|---|---:|---:|---:|---:|
| δ toàn bộ | 0,37942 | 0,40453 | 0,39525 | 0/16 |
| Tỷ trọng d > u | 3,39% | 58,03% | 78,95% | — |
| δ khi d = u | 0,37273 | 0,25742 | 0,24247 | 16/16 |
| δ khi d > u | 0,57004 | 0,51092 | 0,43598 | 16/16 |

Đây là sự đảo chiều khi trộn nhóm, thường gọi là nghịch lý Simpson. Tầng có nhiễu cao chiếm tỷ trọng lớn hơn nhiều ở bậc cao. Phân rã đối xứng chênh lệch thấp trừ cao cho kết quả **+0,13182** do chênh lệch trong tầng và **−0,14765** do khác tỷ trọng, tổng **−0,01583**. Cụ thể, với từng tầng, nhân chênh lệch δ với tỷ trọng trung bình của hai nhóm bậc để tính phần trong tầng. Nhân chênh lệch tỷ trọng với δ trung bình của hai nhóm bậc để tính phần cơ cấu. Cộng qua hai tầng cho mỗi phần.

Hai kiểm tra bổ sung cùng hướng. Sau khi bỏ các ID có cạnh tự nối, từng tầng vẫn giảm ở 16/16 khối. Ở từng bậc chính xác từ 2 đến 10, tầng d > u có δ cao hơn tầng d = u từ 0,189 đến 0,281. Riêng bậc 2, nhóm có trung vị bậc láng giềng trên 50 đạt δ = 0,1305, nhóm có trung vị không quá 10 đạt 0,4503. Hai mốc này mang tính thăm dò. Các chênh lệch không chứng minh cạnh lặp gây nhiễu. Loại quan hệ và hướng cũng có thể liên quan.

WN18RR còn có ba ô phát hiện chưa kết luận. Độ nhạy gộp ngẫu nhiên là 42,71% với CI 35,35–50,40%. Hai AUROC bậc thấp là 0,7016 và 0,7537, CI đều cắt 0,75. Không thể quy ba ô này cho sự đảo chiều trên nếu chưa đối chiếu can thiệp theo tầng.

## 4. Đối chiếu A1 trên KG nội bộ

Đối chiếu với A1 Dev cùng họ phép đo. B1 thay cách ghép nguồn ngẫu nhiên và hiệu chuẩn nên không gộp vào bảng. Không dùng đồ thị Production 4.686 nút làm mẫu so sánh thay cho các snapshot Dev.

| Mốc Dev | Quan hệ xuất hiện | ID theo bậc thấp / giữa / cao | Tăng nút / cạnh | Nền của nhóm cao | δ thấp / giữa / cao |
|---|---:|---|---|---|---|
| T01 | 9 | 250 / 33 / 13 | 102,36% / 101,37% | Cả ba nhóm | 0,2032 / 0,1143 / 0,0638 |
| T02 | 10 | 516 / 60 / 23 | 46,24% / 49,15% | Giữa và cao | 0,2855 / 0,1820 / 0,0720 |
| T05 | 10 | 1.220 / 154 / 48 | 19,41% / 18,61% | Giữa và cao | 0,3077 / 0,1768 / 0,0859 |

Các lượng tăng nội bộ lấy theo chênh lệch hai mốc kế tiếp được phép. E3 tăng 10% làm tròn lên và cả ba nhóm đủ 50 ID còn lại sau loại đích. Ontology có 11 quan hệ nhưng các mốc nội bộ thực dùng 9 hoặc 10. Không thể cô lập tác động số quan hệ bằng cách so hai bộ này.

T02 tăng trưởng theo bậc có tỷ lệ báo 21,56% ở nhóm giữa và 0,27% ở nhóm cao. Dùng chung nền khi hai nhóm có nhiễu khác nhau phù hợp với hướng lệch trái ngược đó. RELATION lại có hai nền riêng và báo cao ở cả hai nhóm. Vì thế thay riêng quy tắc gộp nhóm chưa giải quyết được vấn đề RELATION. [Kết quả A1 nội bộ](../outputs/m2_b51_a1_screening_20261213/gate1_calibration_cis.csv) · [Quy tắc gộp nhóm](../src/drift/crossfit.py)

## 5. Thứ tự kiểm tra tiếp theo

1. **Kiểm tra lại hiệu ứng cơ cấu bằng dữ liệu độc lập.** Đăng ký trước phân tầng d = u và d > u, đối chiếu thêm hướng, nhãn, số láng giềng. Báo cả tỷ lệ báo âm, độ nhạy và độ bao phủ ở từng tầng. Giữ nhóm bậc gốc làm chuẩn. Nếu không lặp lại, giữ đây là mô tả riêng của WN18RR.
2. **Tách kênh truyền của tăng trưởng.** Trên Dev mới, ghép cùng khởi tạo và lịch cho cạnh cũ. Lần lượt kiểm soát tập lấy mẫu âm và việc cập nhật vector quan hệ chung bởi cạnh mới, có nhánh phối hợp để kiểm tra tương tác. Giữ quy mô và ngân sách cập nhật tương đương. So chênh lệch δ, Q95, hình học quan hệ và tỷ lệ báo trong từng khối. Nhánh tách quan hệ là phép thử cơ chế, không dùng làm mô hình thay thế trực tiếp.
3. **Chỉ sau khi xác định kênh**, thử một nền đối chứng âm có cùng mức tăng và cấu trúc với dữ liệu đánh giá, hiệu chuẩn và đánh giá trên các khối độc lập. Với KG nhỏ, thử ước lượng phân tầng có chia sẻ thông tin thay cho gộp cứng khi thiếu mẫu. Đánh giá cả mất độ nhạy lẫn báo thừa, đặc biệt trên FACT và các thực thể ở xa. Không chọn ngưỡng bằng 57 ô hiện tại.

## 6. Phạm vi xác minh

Đã xác minh hash manifest huấn luyện và phân tích. Tái tính 3 bộ × 16 khối × 3 nhánh âm × 3 nhóm bậc. Cả 432 dòng khớp tỷ lệ cờ đã lưu, δ trung bình và Q95 trung bình sai dưới 10⁻¹². Các phép ghép ID, phân rã và chia tầng là phân tích hậu nghiệm trên cùng checkpoint. Không thay công thức, D6–D10, bộ chấm hoặc kết quả E3. Chưa chạy thí nghiệm can thiệp cơ chế hoặc kiểm chứng ngoài mẫu.

[Số liệu theo khối](../outputs/ext_20261221_v1/diagnostics_20261222/blocks.json) · [Hash đầu vào và đầu ra](../outputs/ext_20261221_v1/diagnostics_20261222/inputs.json) · [Các đoạn lệnh tái lập](../outputs/ext_20261221_v1/diagnostics_20261222/reproduction.json). Dùng môi trường [E3](../research_notes/M2-EXT-20261221/README.md) với thư mục M2-EXT-20261221 trong PYTHONPATH. Khóa `diag` tạo dữ liệu trong thư mục mới, các khóa khác đọc lại để đối chiếu. Mảng theo thứ tự khối, nhánh học lại / ngẫu nhiên / theo bậc, chỉ số δ / Q95 / nền sáu cặp / nền trái / nền phải / cờ, ID gốc.
