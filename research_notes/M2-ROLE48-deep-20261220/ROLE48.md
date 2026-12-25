# ROLE48 GPU Fresh · Kiểm chứng từ embedding và quyết định D6–D10

20/12/2026 · Dev T01/T02 · AMEND-2026-011 · [Biểu đồ tương tác 120 ô](calibration.html) · [Hồ sơ kiểm chứng](manifest.json)

**Dừng nhánh xác nhận M2 theo D10.** Tái dựng độc lập xác nhận hai ô EB trượt dưới 2% ở nhóm bậc ≥6. Chưa có ứng viên qua cả hai cổng. Có thể báo cáo phát hiện mô tả về nhiễu và giới hạn hiệu chuẩn trong Scope C. Không cấp G3, không suy ra tác động lên QA, không mở T07 hoặc thay đổi ngưỡng.

**Kết quả mới so với [bản kiểm tra trước](../../reports/ROLE48-independent-review-20261220.md).** Tính lại trực tiếp từ ma trận lưu của 384 khối cho thấy 350 khối có phương sai log trung bình trong ID thấp hơn ở bậc cao so với bậc thấp. Ngay trong dữ liệu hiệu chuẩn, đuôi vượt ngưỡng EB chung giảm từ 5,12% xuống 2,82% theo bậc. Các cờ ở nhiều ID cùng xuất hiện trong một số ít khối. Cần giải thích đồng thời khác biệt phân bố theo bậc và biến động chung trong khối.

## 1. Thiết kế và mức kiểm chứng

[Thiết kế khóa](../M2-ROLE48-20261220/design.json) và [D6–D10](../M2-B5-20261213/D6-D10.md) quy định 2 mốc trái × 2 họ tăng trưởng × 2 replica × 48 khối. Mỗi khối gồm 6 cặp hiệu chuẩn và cặp đánh giá số 6, mỗi cặp gồm hai đồ thị và ba seed 13, 37, 101. Tổng 2.688 cặp, 16.128 lượt học. Vị trí 0–5 chỉ làm đối chứng khi xoay. Đơn vị lặp độc lập theo thiết kế là khối.

| Hạng mục | Đối chiếu |
|---|---|
| Archive | SHA-256 đăng ký GPU `3b0c42982ff0a12c992a95c0a79f3fd20e154f3442bf83aece618b1e66a32d0e`. Đã băm lại 770 tệp trong manifest huấn luyện, 6 tệp kết quả phân tích, kiểm tra binding và mã nguồn |
| Thiết kế | 384 lịch khớp đăng ký, đúng thứ tự 42 công việc mỗi khối. 2.688 miền RNG không trùng. Tái tạo 2.688 đồ thị tăng trưởng, kiểm tra số nút, số cạnh theo quan hệ, không trùng, không tự vòng ở phần mới, không giao ID cũ, mỗi nút mới có cạnh |
| Trọng số | 16.128 hash thực thể phân biệt. Băm trực tiếp 8.064 ma trận base đầy đủ. 157 khối CPU đầu tiên khớp NPZ và 6.594 cặp hash thực thể/quan hệ theo nhãn và seed |
| Căn chỉnh | 2.688 × 3 × 5 = 40.320 phép Procrustes tâm hóa. Tỷ lệ hạng tối thiểu 1, sai số trực giao lớn nhất 3,59 × 10⁻¹⁶, holdout tương đối tối đa 0,605, chênh holdout−fit tối đa 0,0984. Ngưỡng tương ứng 0,90, 10⁻⁶, 1,50 và 0,65 |
| Tái lập | 8.064 trung bình khoảng cách khớp chính xác trong lần chạy, 40.320 số đếm khớp nguyên. Tính lại 120 ô Wilson, 480 hiệu ghép cặp, 4 kiểm định chính và kiểm định đồng thuận, sai số so bảng CSV dưới 10⁻¹⁰ |
| Phạm vi | Không huấn luyện lại. NPZ growth chỉ lưu hàng ID gốc, trọng số ID mới và quan hệ chỉ còn hash biên nhận. 227 khối không có đối ứng CPU. Không suy ra toàn bộ trọng số chưa lưu đều tái tạo được |

[rebuild.py](rebuild.py) dùng lại bộ đọc đầu vào và bộ sinh topology đã đăng ký. Mã tính lại fold phân tầng theo băm, SVD, khoảng cách cosine, trung vị ba seed, ngưỡng của cả năm phương pháp và cờ cho cả bảy vị trí. B1 kiểm bằng khối lượng thực nghiệm **nhỏ hơn** giá trị đánh giá sau loại ID, tương đương δ > Q95 trái. EB dùng OLS dạng đóng và phần dư để riêng từng cặp trong sáu cặp hiệu chuẩn. [audit.py](audit.py) tính thống kê riêng, không gọi hàm tổng hợp và kiểm định của pipeline gốc. Đây là đối chiếu bằng cách triển khai khác trong cùng môi trường, không phải tái lập bên ngoài trên dữ liệu mới.

## 2. Kết quả chính đã đăng ký

Sáu thành phần gồm δ trung bình và tỷ lệ cờ EB cho ba nhóm bậc, chuẩn hóa RMS sau khi trừ tâm theo bảy vị trí trong từng khối. Đối chiếu vị trí 6 với trung bình sáu vị trí khác. Mỗi hoán vị chọn một vị trí chung cho sáu thành phần trong từng khối. Dùng 50.000 lần, seed 4820261220, cộng một ở cả tử và mẫu, lấy p lớn hơn giữa A và B cho từng hướng, chọn hướng nhỏ hơn và hiệu chỉnh Bonferroni ×8.

| Mốc và họ | Hiệu A | Hiệu B | p hiệu chỉnh |
|---|---:|---:|---:|
| T01 degree | −0,2602 | +0,0290 | 1,0000 |
| T01 random | −0,1811 | −0,1758 | 0,8366 |
| T02 degree | +0,4019 | −0,3405 | 1,0000 |
| T02 random | +0,2122 | −0,1166 | 1,0000 |

**Không xác lập hiệu ứng vị trí lặp lại ở 4/4 bối cảnh.** T02 degree nổi bật vì hai hiệu riêng đều lớn nhưng trái dấu. Các p một phía ở hai hướng đối lập lần lượt 0,00692 và 0,00628, không thỏa yêu cầu cùng hướng. Chỉ 9/24 thành phần cùng dấu, 40.135/50.000 hoán vị ít nhất bằng mức này, p = 0,802704 sau cộng một. Không thể kết luận các vị trí tương đương. Kiểm định này xét bất đối xứng vai trò. Hiệu chuẩn dưới đối chứng âm là câu hỏi khác.

## 3. D6 · Hiệu chuẩn và phát hiện

Mỗi ô dùng 48 tỷ lệ theo khối. Nếu n là số ID duy nhất mỗi khối, p là trung bình và s² là phương sai mẫu của 48 tỷ lệ, cỡ mẫu hiệu dụng trước điều chỉnh bậc tự do là N = 48 × min(n, p(1−p)/s²). Khoảng Wilson điều chỉnh có hai nghiệm của N(p−q)² = 2,01174051² q(1−q). Nếu độ lệch chuẩn ≤10⁻¹² thì không kết luận. Chỉ chứng nhận khi cả khoảng nằm trong [2%, 9%]. Báo riêng số điểm ngoài dải để thể hiện quy tắc D6. “Trượt rõ” theo thiết kế ROLE48 đòi cả khoảng nằm ngoài. Các khoảng là theo từng ô, không phải đồng thời 95% cho 24 ô.

| Phương pháp | Đạt | Chưa kết luận | Trượt rõ | Điểm ngoài dải | Ô ≥6 đạt trên 8 |
|---|---:|---:|---:|---:|---:|
| B1 | 14 | 7 | 3 | 7 | 0 |
| Trọng số đều | 13 | 10 | 1 | 5 | 0 |
| QR | 15 | 9 | 0 | 2 | 4 |
| **EB theo D6** | **4** | **18** | **2** | **8** | **0** |
| EB theo bậc | 4 | 20 | 0 | 8 | 0 |

[Toàn bộ 120 ô, mẫu số, cỡ mẫu hiệu dụng và khoảng tin cậy](cells_rechecked.csv). Mỗi nhóm có 250/33/13 ID ở T01, 516/60/23 ở T02. Mẫu số 624 là 13 ID lặp qua 48 khối, không phải 624 ID độc lập.

| Sáu ô trượt rõ, đều bậc ≥6 | Cờ | Tỷ lệ | CI 95% |
|---|---:|---:|---:|
| B1 · T01 degree B | 100/624 | 16,03% | 11,21–22,39% |
| B1 · T02 degree A | 192/1.104 | 17,39% | 12,44–23,77% |
| B1 · T02 random A | 156/1.104 | 14,13% | 9,41–20,68% |
| Trọng số đều · T02 degree A | 170/1.104 | 15,40% | 10,76–21,55% |
| **EB · T01 degree A** | **2/624** | **0,321%** | **0,054–1,863%** |
| **EB · T02 degree B** | **6/1.104** | **0,543%** | **0,224–1,310%** |

Ở hai ô EB trượt, lần lượt có 2/13 ID bị gắn cờ trong 1/48 khối và 5/23 ID trong 5/48 khối. Trung bình xoay chỉ mang tính chẩn đoán, lần lượt 3,18% và 3,69%. Vị trí lỗi khác đợt [B2.2](../../reports/B2-2-20261220.md). Mức sai lệch theo từng replica thay đổi dù kết luận không đạt vẫn lặp lại. Không suy ra độ nhạy kém từ số cờ thấp trên đối chứng âm.

### Đánh giá đầy đủ cổng D6

- **Hiệu chuẩn tăng trưởng** trượt cho B1 và EB. Hai họ được kiểm riêng. Thiết kế kiểm cả 24 ô, không lấy trung bình để thay quyết định. QR còn hai điểm bậc cao vượt 9% ở T02 degree A (11,14%) và random A (10,51%) với khoảng cắt biên. Không có cơ sở nâng QR thành ứng viên đạt.
- **Điều kiện triển khai** có 3 seed, d64, 400 epoch, OLS năm fold, sáu nền độc lập và ID không giao giữa phần mới/cũ. B1 dùng LTO, EB chủ ý dùng sáu giá trị riêng ID. ROLE48 không cung cấp đối chứng d32, B=3, đối chứng đồng nhất cùng KG/cùng RNG theo δ, hoặc bất biến học độc lập within6. Khớp archive chỉ xác nhận tái tạo trọng số trong phần đã đối chiếu.
- **Phát hiện** chưa kiểm tra liều 50%, độ nhạy gộp ≥50%, bậc cao ≥30%, AUROC từng bậc ≥0,75, liều một cạnh/25%, Q95 trước–sau, SED⁺ ≥2, TPR tại FPR 5%, phân tầng lan truyền và nhóm xa khác quan hệ ≤9%. Không có positive arm trong đăng ký. Không tính đạt hoặc trượt các tiêu chí không đo.
- **Độ lặp ở panel** chưa đo ≥50% truy vấn thay đổi ở từng replica hoặc ρ_AB ≥0,80 trên phần dư FE. Tương quan các nhóm bậc dưới đây có đơn vị khối, không thay được độ tin cậy của X trên panel.

## 4. Chẩn đoán cơ chế bổ sung

Các phân tích dưới đây là hậu nghiệm. Không dùng để đổi ngưỡng hoặc kết luận đạt. [Dữ liệu chẩn đoán](mechanisms.csv) · [Tóm tắt](descriptive.json).

**Gộp nhóm làm ngưỡng B1 thiếu đại diện cho bậc cao.** T01 chỉ có 12 ID bậc cao sau khi loại đích nên phải dùng nguồn tham chiếu rộng. T02 có 22 và gộp với bậc 3–5. Khi chuyển sang chia đều khối lượng giữa các nhóm trong cùng nguồn, cả tám hiệu ghép cặp theo vị trí xoay ở bậc cao đều âm, từ −5,36 đến −1,84 điểm phần trăm. Trung bình xoay giảm từ 12,79% xuống 9,71%. T02 degree A vẫn trượt. Có bằng chứng cho vai trò của trọng số, chưa giải thích hết lỗi.

**EB dùng trung bình riêng của ID mạnh nhưng vẫn dùng phương sai chung.** Trọng số w của trung bình log riêng ID trong tâm EB đạt 0,963–0,980 khi lấy trung bình 48 khối từng tổ hợp. Công thức phương sai dự báo lại là s²_chung × (1+w/6). Vì vậy gắn nhãn “EB theo ID” không có nghĩa là mọi ID có độ bất định được cá thể hóa. Chỉ riêng nhóm 0–2 đã chiếm 84,5% và 86,1% ID. Trên dữ liệu sáu cặp hiệu chuẩn, phương sai log trung bình trong ID ở bậc cao thấp hơn bậc thấp trong 350/384 khối (91,1%). Trung bình tỷ số phương sai theo khối nằm trong 0,588–0,839 ở tám tổ hợp.

**Đuôi có điều kiện đã lệch trước khi dùng cặp đánh giá.** Tính phần dư chuẩn hóa bằng cách giữ riêng từng cặp trong sáu cặp hiệu chuẩn. Với cùng điểm cắt empirical Q95 toàn tập, trung bình không trọng số qua tám tổ hợp cho tỷ lệ vượt 5,12% ở bậc 0–2, 4,22% ở 3–5 và 2,82% ở ≥6. Tại T01 random, bậc cao chỉ 1,71% và 1,90% ở A/B, gần các tỷ lệ xoay ngoài mẫu 1,81% và 1,79%. Đây là thống kê nội bộ dùng chính tập chọn Q95, không phải ước lượng FPR độc lập. Phù hợp với giả thuyết phương sai gộp làm ngưỡng tương đối cao ở hub. Chưa tách được ảnh hưởng của hình dạng đuôi, tâm theo bậc, phương sai và phụ thuộc trong khối.

**Biến động cấp khối giải thích vì sao tỷ lệ trung bình dễ gây hiểu lầm.** T02 degree A có 90 cờ hub trong 15/48 khối, so với 6 cờ trong 5 khối ở B. Ở replica A, năm khối đứng đầu về số cờ trong nhóm bậc 0–2 cũng chứa 64/90 cờ hub (71,1%). T02 random A có 61/82 cờ hub trong năm khối tương tự. Tương quan Pearson giữa tỷ lệ cờ bậc thấp và cao trong 48 khối lần lượt 0,905 và 0,944. Cỡ mẫu hiệu dụng của hub chỉ khoảng 98/1.104 và 99/1.104. Các quan sát chịu chung biến động theo khối. Không đủ căn cứ quy riêng cho RNG, topology hay phép căn chỉnh. Năm khối được chọn hậu nghiệm cho mô tả, không loại chúng khi kiểm định.

## 5. D7–D10 và quyết định

| Tiêu chí | Đánh giá | Hệ quả |
|---|---|---|
| D7 · Đơn vị, độ tin cậy, power | **Chưa đánh giá được** | Không dùng RR hoặc panel. Chưa có SD, P90−P10, top4_share, thay đổi X sau FE, ρ_AB, β và power tại −0,02 RR/SD. Không coi 16.128 lượt học là cỡ mẫu cho H1. Không dùng đồng thuận 9/24 thay ρ_AB |
| D8 · Đường găng | **Đúng giới hạn của nhánh Dev, chưa mở stage tiếp** | [M4-B5-001](../../reports/M2-B5-3-phan-1-Dev.md) đã IMPLEMENTED/TESTED trước đây. Không đánh giá lại suy luận M4 trong ROLE48. G2 vẫn chờ phân xử theo [báo cáo C](../../reports/REPORT_C.md). Chưa khóa được ứng viên đủ D6, không chuyển B5.3 phần 2 hoặc mở thêm M1 |
| D9 · Phạm vi, căn chỉnh | **Đạt kiểm tra kỹ thuật trong phạm vi đã đọc** | T01 và T02 làm đầu trái, T03 chỉ lấy số đếm cho tăng trưởng qua bộ đọc xác minh. Chỉ dùng OLS. Không Huber, không mở T05/T07, W8, panel hay RR. Đồ thị Dev đã tiếp xúc, RNG mới không tạo ra dữ liệu thời gian mới. Không chứng nhận lịch sử truy cập ngoài các artifact kiểm tra |
| D10 · Dừng | **Nhánh D, dừng xác nhận M2. H1 BLOCKED** | A1 đã bị loại theo hồ sơ trước, B1 và B2 trượt rõ hiệu chuẩn. A2 chẩn đoán. Không chuyển QR, không ghép replica để cứu ô, không tăng mẫu hậu nghiệm. Không có bằng chứng xác nhận H1 hoặc phủ định H1. Chưa có điều kiện cho xác nhận với G1–G4 và freeze |

Phần sàng lọc 1.000 khối, size ≤0,05 + 2 MCSE và phần 2 với 5.000 hoặc 10.000 khối, coverage, MDE80 và power ≥80% thuộc thiết kế suy luận D10. Không áp trực tiếp cho 384 khối đối chứng âm và không dùng con số 384 như bằng chứng power.

## 6. Hướng nghiên cứu theo thứ tự ưu tiên

1. **Chốt báo cáo Scope C** với kết luận âm, công bố riêng kiểm định vị trí, hiệu chuẩn có điều kiện và giới hạn khái quát. Hoàn tất phân xử G2 theo quy trình hiện hành. Không cần thêm lượt học KG để báo cáo kết quả này.
2. **Nếu được duyệt nghiên cứu độc lập mới**, mô phỏng nhân tố phương sai chung/khác theo bậc × cú sốc chung theo khối có/không × đuôi nhẹ/dày. Giữ ID lặp, số 13/23 hub, 48 khối, sáu cặp nền, hai replica. Thay từng thành phần khi giữ cùng RNG mô phỏng. Đo xác suất ít nhất một ô trượt, độ bao phủ đồng thời, tần suất chưa kết luận và độ nhạy khi chèn tín hiệu. Không huấn luyện mới hoặc điều chỉnh ngưỡng trên ROLE48.
3. **Tiêu chí phân biệt cơ chế.** Nếu phương sai khác bậc đủ sinh đuôi lệch khi tắt cú sốc chung nhưng không sinh A/B phân kỳ, tách bài toán hiệu chuẩn và độ chính xác. Nếu thêm cú sốc tái tạo được cả tỷ lệ khối rỗng và sự đồng biến giữa nhóm bậc, ưu tiên mô hình phụ thuộc cấp khối. Thử QR như đối chứng thăm dò ở thiết kế mới, giữ ngưỡng gốc.
4. **Chỉ cân nhắc thu thập bằng chứng mới sau đăng ký độc lập.** Yêu cầu can thiệp dương, lan truyền, panel độ tin cậy, power và đơn vị phân tích rõ. Giữ T07 và tập khóa đóng. Không chạy tiếp cổng từ kiểm chứng này.

## Tái lập

Dùng CPython 3.12.10, NumPy 2.2.6, PyArrow 26.0.1, một luồng BLAS như GPU.10. Từ gốc kho, thêm .cache/gpu12/deps, .cache/p2-deps, research_notes/M2-B5-20261213/measurement, research_notes/M2-GPU12-20261220, research_notes/M2-GPU9-20261220 vào PYTHONPATH. Để tái tạo, sao chép các tệp Python vào thư mục mới cùng cấp rồi chạy theo thứ tự rebuild.py, audit.py, describe.py --create, figure.py với python -B. Các đầu ra tạo độc quyền. Dùng describe.py không đối số để kiểm tra chỉ đọc trên dữ liệu đã tái tạo. [Tóm tắt kiểm tra](verified.json).
