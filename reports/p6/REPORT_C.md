# Độ trôi biểu diễn và nhiễu huấn luyện lại trên đồ thị tri thức tiến hóa

*An Empirical Study of Representation Drift and Retraining Noise in Evolving Knowledge Graphs*

**Báo cáo C · P6 · 22/12/2026 · Kết quả Dev. G2 chờ chấm kép và phân xử.** [Bản PDF](scope_c.pdf) · [Mã LaTeX](scope_c.tex) · [Bộ đối chiếu số liệu](check.py) · [Bản HTML chi tiết](../report_c_detailed.html). [Quyết định phạm vi](../../docs/SCOPE_C.md) giới hạn báo cáo ở chất lượng dữ liệu và tính hợp lệ của phép đo. Chưa đánh giá hiệu năng hỏi đáp.

## Tóm tắt

Trong cả 48 khối học lại trên ba đồ thị Dev giữ nguyên, nhóm bậc 0–2 có dịch chuyển trung bình cao nhất và nhóm bậc ≥6 (hub) thấp nhất. Tỷ số hai trung bình theo mốc là 3,19–3,96 lần. Với can thiệp ở liều 50%, độ nhạy gộp quan sát được là 18,75–48,44% ở A1 và 84,38–100% ở B1. **B1 trượt sàng lọc** vì 7 trong 36 ô hiệu chuẩn có khoảng tin cậy nằm hoàn toàn ngoài dải 2–9%. Phân tích theo bậc giải thích vì sao tỷ lệ gộp có thể che khuất sai lệch. Ở T05 tăng trưởng ngẫu nhiên, tỷ lệ báo trung bình trên nhóm tham chiếu là 4,95%, riêng hub chỉ 0,13%.

Đối chứng E3 cho thấy giới hạn của kết quả nội bộ. Thứ tự nhiễu giảm theo bậc lặp lại trong 16/16 khối FACT và 16/16 khối RELATION, nhưng 0/16 khối WN18RR. Khi áp dụng A1, chỉ FACT đạt 19/19 ô chính. G3 chưa được chứng nhận.

## Câu hỏi và nghiên cứu liên quan

**RQ1.** Khi giữ nguyên đồ thị, dịch chuyển sau căn chỉnh thay đổi thế nào theo bậc thực thể? **RQ2.** Khi đồ thị tăng trưởng, phép đo có giữ được tỷ lệ báo trên đối chứng âm trong dải định trước và định vị được thực thể bị can thiệp hay không?

[Bordes và cộng sự (2013)](https://proceedings.neurips.cc/paper_files/paper/2013/hash/1cecc7a77928ca8133fa24680a88d2f9-Abstract.html) biểu diễn quan hệ bằng phép tịnh tiến trong TransE. [Dasgupta và cộng sự (2018)](https://aclanthology.org/D18-1225/) đưa thời gian vào mô hình HyTE qua các siêu phẳng theo mốc. Scope C giữ TransE cố định để khảo sát độ lặp của phép đo qua các lần học. Căn chỉnh các không gian trước khi đo thay đổi có tiền lệ trong nghiên cứu biểu diễn từ theo thời gian của [Hamilton và cộng sự (2016)](https://aclanthology.org/P16-1141/). Ở đây, phép xoay được ước lượng ngoài phần dữ liệu chứa ID đích.

[Schumacher và cộng sự (2020)](https://arxiv.org/abs/2005.10039) ghi nhận bất ổn hình học khi học lại biểu diễn nút trên cùng đồ thị. [Méroué và cộng sự (2026)](https://arxiv.org/abs/2606.03365) cho thấy ở các mô hình nhúng KG, điểm dự đoán liên kết cao vẫn có thể đi kèm biến thiên dự đoán từng bộ ba. Chúng tôi kiểm tra trực tiếp khoảng cách theo bậc và tần suất vượt ngưỡng. Cách tách kết quả theo nhóm liên hệ với câu hỏi của [Hebert-Johnson và cộng sự (2018)](https://proceedings.mlr.press/v80/hebert-johnson18a.html) về chất lượng trong các nhóm con. Đại lượng ở đây là tỷ lệ báo trên đối chứng tăng trưởng, khác với hiệu chuẩn xác suất dự đoán nhãn.

## 1. Dữ liệu và giới hạn sử dụng

Hệ thống lưu riêng thời gian hiệu lực của sự kiện, thời điểm bằng chứng có thể quan sát và thời điểm thu thập. Snapshot chỉ nhận bằng chứng và ánh xạ thực thể có sẵn tại mốc cắt. Parquet là dữ liệu chuẩn. Neo4j phục vụ truy vấn và đối chiếu.

[Báo cáo 4.13](../../docs/audit/S413-V2-A-20261214/VERDICT.md) ghi nhận 8.851 FactVersion theo D19. [Báo cáo đối chiếu 4.18](../../outputs/m1_s418_production_20261214/parity_report.json) ghi 4.686 nút và 27.409 cạnh. [Hồ sơ G1 và G2](../../docs/PROGRESS.md) ghi G1 đạt theo chứng nhận (`evaluated_count = 10.783`). Đối với G2, bản gán nhãn đơn người chấm `owner_v1` (`99` bài Pool A/B với `426` bộ ba chuẩn + `122` mục Pool C–F; [báo cáo kiểm toán G2](../../docs/audit/G2-OWNER-V1-20261216/REPORT.md), [JSON chấm điểm](../../outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216/g2_owner_v1_score_report.json)) cho kết quả trên khung không thiên lệch Pool A (80 bài, T10 Canonical KG): Precision `57,34%`, Recall `32,93%`, F1 `41,84%` (theo trọng số Horvitz-Thompson trên `N = 2.603` bài: `P_HT = 56,61%`, `R_HT = 35,73%`, `F1_HT = 43,81%`); các pool kiểm chứng đạt `entity_link = 70/70 (100%)`, `temporal C+D = 60/63 (95,24%)`, `copy F = 19/20 (95,00%)`, `supported C = 27/30 (90,00%)`, `supported D = 33/40 (82,50%)`, và `rejection_correct E = 21/32 (65,62%)`. Trạng thái G2 hiện giữ ở `SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION` (chưa cấp chứng nhận G2 `PASS` do còn chờ phân xử kép 54 đơn vị và chưa khóa phụ lục ngưỡng số G2). Đây là trạng thái của pipeline dữ liệu Production; A1 và B1 được chạy trên dữ liệu Dev nên các kết quả M2 dưới đây chỉ áp dụng cho thí nghiệm Dev.

## 2. Phương pháp

A1 huấn luyện TransE-L2 ở 64 chiều với ba seed 13, 37 và 101, tách luồng ngẫu nhiên giữa hai lần học. Sau căn tâm và căn chỉnh Procrustes trực giao ngoài fold, lấy trung vị ba khoảng cách 1 trừ cosine. Nền tham chiếu dùng sáu cặp khác seed trong cùng snapshot ở hai đầu, phân nhóm theo bậc và loại ID đích. Điểm r bằng khoảng cách trừ trung vị nền. SED⁺ chuẩn hóa phần dương theo MAD. Cờ phát hiện yêu cầu khoảng cách lớn hơn phân vị 95% của nền.

**Đơn vị nền.** Sau khi gộp bậc liền kề nếu cần để còn ít nhất 50 ID khác và loại toàn bộ dữ liệu của đích, A1 lấy trung vị sáu khoảng cách cho từng ID rồi mới tính Q95 trên các trung vị. B1 giữ sáu giá trị của mỗi ID, mỗi giá trị là trung vị qua ba seed. Ở T01, 295 ID khác cho 295 giá trị A1 hoặc 1.770 giá trị B1. Số giá trị tăng sáu lần không làm tăng số ID độc lập. Ở T02 và T05, đích trong nhóm gộp bậc giữa và hub còn lần lượt 82 và 201 ID khác.

**Định vị.** Trong nhánh dương, so SED⁺ của từng đích trực tiếp với các ID cùng bậc ngoài cả hai tập `direct_head` và `direct_target`. AUROC là tỷ lệ thắng cộng nửa tỷ lệ hòa, tính trên các cặp đích và đối chứng. Nhóm xa khác quan hệ có chỉ số riêng. Cờ dùng bất đẳng thức nghiêm δ > Q95. [Cách dựng nền A1](../../research_notes/M2-B5-20261213/measurement/run_a1_screening.py) và [cách chấm B1](../../research_notes/M2-B5-20261213/measurement/run_b1.py) xác định hai quy tắc này.

## 3. Nhiễu khi học lại cùng đồ thị

Mỗi ô là trung bình đều của 16 giá trị `delta_mean` trong [các khối đối chứng âm](../../outputs/m2_b51_a1_screening_20261213/neg_control_blocks.csv), lọc `control=invariant_retrain`. Mỗi hàng dùng đồ thị đầu ở cả hai phía. Đơn vị là khoảng cách cosine sau căn chỉnh.

| Đồ thị giữ nguyên | Bậc 0–2 | Bậc 3–5 | Bậc ≥6 |
|---|---:|---:|---:|
| T01 | 0,2032 | 0,1143 | 0,0638 |
| T02 | 0,2855 | 0,1820 | 0,0720 |
| T05 | 0,3077 | 0,1768 | 0,0859 |

![Phân bố 16 trung bình khối và CI 95% của từng nhóm bậc trên ba đồ thị](../figures_c/p3/rq1_noise.png)

**RQ1 · Mức chênh lệch có ổn định qua các lần học lại?** Cả 16/16 khối ở từng mốc đều có thứ tự bậc 0–2 > 3–5 > ≥6 về khoảng cách trung bình. Để so sánh trên cùng lần học, lấy trung bình nhóm 0–2 trừ trung bình hub trong từng khối, rồi tính thống kê trên 16 chênh lệch. Tỷ số ở cột cuối là tỷ số hai trung bình theo mốc.

| KG | Chênh lệch trung bình | CI 95% | SD | Trung vị | IQR | Tỷ số |
|---|---:|---:|---:|---:|---:|---:|
| T01 | 0,1394 | 0,1363–0,1426 | 0,0059 | 0,1386 | 0,0094 | 3,19× |
| T02 | 0,2134 | 0,2107–0,2162 | 0,0051 | 0,2116 | 0,0059 | 3,96× |
| T05 | 0,2218 | 0,2203–0,2232 | 0,0028 | 0,2216 | 0,0040 | 3,58× |

T02 có tỷ số lớn nhất. T05 có chênh lệch tuyệt đối lớn nhất vì trung bình của cả hai nhóm đều tăng so với T02. Các khoảng trên phản ánh biến thiên giữa những lần học trên KG cố định. Chúng chưa đo được độ bất định khi chọn một KG khác.

**Cách tính.** Các CI mô tả bổ sung ở RQ1 và biểu đồ chênh lệch tại mục 5 dùng trung bình ± t₀,₉₇₅ với 15 bậc tự do × SD mẫu / √16, giả định các khối độc lập và trung bình có phân bố xấp xỉ chuẩn. IQR = Q3 − Q1. Các khoảng tính riêng từng ô, chưa điều chỉnh đa so sánh. Mỗi ID có thể lặp qua các khối. Không dùng số lượt thực thể làm cỡ mẫu độc lập. [Thống kê đầy đủ theo bậc](../figures_c/p3/rq1.csv).

## 4. Hiệu chuẩn và phát hiện thay đổi

Với A1, [bảng hiệu chuẩn](../../outputs/m2_b51_a1_screening_20261213/gate1_calibration_cis.csv) ghi nhận bốn khoảng tin cậy tách hẳn khỏi dải Dev 2–9%. Ba ô thành phần dưới đây đều ở T02→T03. Ô thứ tư là trung bình phụ thuộc của ba mốc cho nhóm hub theo cơ chế tăng trưởng thiên lệch bậc.

| Cơ chế tăng trưởng | Bậc | Tỷ lệ vượt Q95 | Khoảng tin cậy 95% |
|---|---|---:|---:|
| Ngẫu nhiên | 3–5 | 17,19% | 14,75–19,94% |
| Thiên lệch bậc | 3–5 | 21,56% | 18,87–24,52% |
| Thiên lệch bậc | ≥6 | 0,27% | 0,04–1,72% |

Trên [đối chứng dương đã đính chính](../../outputs/m2_b51_a1_closure_20261213/gate2_detection_cis.csv), độ nhạy gộp ở liều 50% trải từ 18,75% tới 48,44% qua sáu tổ hợp mốc và họ. Bốn tổ hợp có cận trên dưới 50%. Hai tổ hợp còn lại có khoảng cắt ngưỡng. Ở riêng nhóm hub T05→T06 thiên lệch bậc, 0/64 mục tiêu được phát hiện nhưng thiếu khoảng hợp lệ nên chưa thể kết luận theo quy tắc sàng lọc.

## 5. B1 · Ghép nguồn ngẫu nhiên và hiệu chuẩn trên đồ thị tăng trưởng

B1 dùng cùng bộ Dev với A1. Từng cặp huấn luyện ghép khởi tạo theo ID và các luồng ngẫu nhiên theo vị trí rút. Nền gồm sáu lần tăng trưởng độc lập, mỗi lần có hai mô hình cho từng seed. Thành phần mới tách khỏi các nút cũ, giữ số gia nút và cạnh theo quan hệ. Đối chứng dương hoán đổi đuôi cùng quan hệ, giữ bậc và chọn 12 mục tiêu mỗi khối. Liều 50% được làm tròn lên theo số cạnh. Một ID có thể xuất hiện ở nhiều khối.

Ba chuyển tiếp × hai họ tăng trưởng × hai replica × 16 khối tạo thành 192 khối. Mỗi khối gồm 45 lượt huấn luyện. [Kết quả từng khối](../../outputs/b1_dev_screen_20261215_v1/blocks.json) và [các khoảng tin cậy](../../outputs/b1_dev_screen_20261215_v1/summary.json) được lưu riêng. Các dải dưới đây là cực trị của bốn ước lượng điểm trên mỗi chuyển tiếp, gồm hai họ và hai replica. Các dải này không phải khoảng tin cậy.

| Chuyển tiếp | Độ nhạy gộp | Độ nhạy bậc ≥6 | AUROC định vị bậc ≥6 | Tỷ lệ báo trên nền bậc ≥6 |
|---|---:|---:|---:|---:|
| T01→T02 | 84,38–90,63% | 64,06–81,25% | 0,932–0,989 | 7,69–18,27% |
| T02→T03 | 91,67–94,27% | 82,81–93,75% | 0,963–0,989 | 4,89–15,49% |
| T05→T06 | 98,96–100% | 96,88–100% | 0,979–0,994 | 0,13–0,39% |

**Bảy ô trượt hiệu chuẩn.** Mỗi ô dùng 16 khối với khoảng Wilson điều chỉnh theo phương sai giữa khối. Mỗi replica được đánh giá riêng.

| Mốc đầu | Họ | Replica | Bậc | Vượt Q95 | Khoảng 95% |
|---|---|---|---|---:|---:|
| T01 | Thiên lệch bậc | A | ≥6 | 17,31% | 10,59–27,01% |
| T01 | Thiên lệch bậc | B | ≥6 | 18,27% | 11,09–28,61% |
| T02 | Ngẫu nhiên | A | 3–5 | 0,63% | 0,21–1,85% |
| T05 | Thiên lệch bậc | A | ≥6 | 0,26% | 0,06–1,04% |
| T05 | Thiên lệch bậc | B | ≥6 | 0,39% | 0,12–1,24% |
| T05 | Ngẫu nhiên | A | ≥6 | 0,13% | 0,02–0,83% |
| T05 | Ngẫu nhiên | B | ≥6 | 0,13% | 0,02–0,83% |

Trong 36 ô hiệu chuẩn, 14 ô có khoảng nằm trong dải và 15 ô chưa đủ bằng chứng. Độ nhạy gộp và độ nhạy hub đều có 11/12 ô nằm trong vùng yêu cầu. AUROC có 26/36 ô trong vùng yêu cầu. Các ô còn lại của ba chỉ tiêu đó chưa kết luận được. Cả 12 ô lan truyền xa khác quan hệ đều chưa kết luận được. Chưa đo độ tin cậy trên panel thật.

![Khoảng tin cậy hiệu chuẩn của 36 ô B1 với dải tham chiếu 2–9%](../figures_c/p3/rq2_calibration.png)

Trong hình, chấm tròn chỉ ô trong dải, hình vuông chỉ ô chưa kết luận và dấu nhân chỉ ô trượt rõ. Các thanh giữ nguyên CI Wilson điều chỉnh theo khối của B1. [Số lượt, mẫu số và CI từng ô](../figures_c/p3/rq2_calibration.csv). Ở T05 thiên lệch bậc, replica B đạt độ nhạy gộp quan sát 100% nhưng thiếu CI hợp lệ. Vẫn xếp ô này vào nhóm chưa kết luận. [Độ nhạy gộp A1 và các chỉ tiêu phát hiện B1](../figures_c/p3/rq2_detection.csv).

### 5.1. Tại sao tỷ lệ báo ở hub đổi chiều?

Nền tham chiếu phải còn ít nhất 50 ID khác sau khi loại ID đích ở cả sáu cặp hiệu chuẩn (LTO). T01 chỉ có 13 hub và 33 ID bậc 3–5, nên phải gộp cả ba bậc. T02 và T05 có lần lượt 23 và 48 hub, đủ hỗ trợ sau khi gộp với bậc 3–5. Nhóm gộp có thể có phân bố khác với riêng hub.

| Mốc · họ | Tỷ trọng hub trong nền | Phần đuôi do hub đóng góp | Báo trên nhóm gộp | Báo riêng hub |
|---|---:|---:|---:|---:|
| T01 · thiên lệch bậc | 4,39% | 13,49% | 6,11% | 17,79% |
| T01 · ngẫu nhiên | 4,39% | 9,73% | 4,97% | 9,38% |
| T02 · thiên lệch bậc | 27,71% | 57,42% | 5,31% | 10,19% |
| T02 · ngẫu nhiên | 27,71% | 52,86% | 2,67% | 5,98% |
| T05 · thiên lệch bậc | 23,76% | 1,56% | 4,38% | 0,33% |
| T05 · ngẫu nhiên | 23,76% | 1,35% | 4,95% | 0,13% |

Các hàng là trung bình đều của 32 khối thuộc hai replica, chỉ dùng mô tả. Cột đóng góp đuôi đo tỷ lệ giá trị của hub trong các giá trị vượt phân vị 95% của nền gộp trước LTO. Hai cột cuối dùng cờ sau LTO. Cả sáu tỷ lệ gộp đều nằm trong dải nếu chỉ nhìn ước lượng điểm. Kết luận sàng lọc vẫn dựa trên từng CI theo bậc và replica.

![Chênh lệch ghép cặp của phân vị, tỷ lệ báo và mức dịch chuyển sau xoay](../figures_c/p3/rq2_hub.png)

**T01 và T05.** Hình bên trái lấy P95 của riêng hub trong sáu cặp hiệu chuẩn trước LTO trừ trung bình Q95 thực tế áp dụng cho hub. Ở T01 thiên lệch bậc, chênh lệch dương trong 32/32 khối. Trung bình ở A là 0,0321 (CI 95% 0,0274–0,0368), ở B là 0,0309 (0,0227–0,0391). Tại T05, chênh lệch âm trong cả 64 khối của hai họ. Hình giữa cho thấy tỷ lệ báo hub cũng chuyển từ cao hơn sang thấp hơn tỷ lệ báo của nhóm gộp có chứa hub. P95 riêng là thống kê chẩn đoán. Chưa thử thay ngưỡng hoặc chứng minh việc tách hub sẽ khắc phục sai lệch.

**T02.** Ô trượt còn lại thuộc bậc 3–5, ngẫu nhiên A. Chỉ 6/960 lượt vượt Q95. Trung bình δ ở mẫu đánh giá là 0,0559 so với 0,0602 ở mẫu hiệu chuẩn. Tỷ lệ báo cả nhóm gộp chỉ 1,81%. Replica B báo 2,19% ở bậc 3–5 và CI còn giao dải. Khác biệt giữa mẫu và biến thiên giữa khối cần được xem xét cùng cơ chế gộp.

### 5.2. Kiểm tra các cách giải thích khác

Hình bên phải so cùng ID, seed và fold đã căn tâm trước và sau xoay. Với tăng trưởng thiên lệch bậc, δ trung bình hub tăng từ 0,1457 lên 0,1597 ở T01 nhưng giảm từ 0,0301 xuống 0,0137 ở T05. Cả 20.160 fold của bảy cặp nền và đối chứng đều đủ hạng, gap tối đa dưới 0,0921 và residual ngoài fold dưới 0,584. Chưa thấy dấu hiệu căn chỉnh suy biến. Phép xoay có thể ảnh hưởng cả δ và Q95, nên chênh lệch trên chưa cô lập tác động lên tỷ lệ báo.

Trong mô phỏng epoch đầu, tỷ lệ cùng ID âm trên cạnh chung chỉ 0–0,69% mỗi khối. Ghép luồng ngẫu nhiên theo vị trí không bảo đảm từng cạnh nhận cùng mẫu âm. Không suy rộng trace này cho cả 400 epoch. [Ba chênh lệch theo replica](../figures_c/p3/rq2_contrasts.csv) · [Phân tích P2 và kiểm tra 148.288 cờ](../M2-P2-B1-20261220.md).

## 6. Đối chứng A1 trên ba đồ thị ngoài

[Đăng ký và phạm vi E3](../../amendments/AMEND-2026-012.yaml) cho phép khảo sát tăng trưởng tổng hợp 10% số nút và số cạnh, làm tròn lên. Mỗi bộ dùng 16 khối, sáu nhánh, ba seed và liều can thiệp danh nghĩa 50%. Các số bên dưới là trung bình đều trên khối. Mỗi khoảng tin cậy cho hiệu thấp trừ hub dùng chênh lệch ghép cặp trong khối.

| Đồ thị | Bậc 0–2 | Bậc 3–5 | Bậc ≥6 | Thấp trừ hub [CI 95%] | Khối giảm dần |
|---|---:|---:|---:|---:|---:|
| WN18RR | 0,37942 | 0,40453 | 0,39525 | −0,01583 [−0,01670, −0,01495] | 0/16 |
| LKGE FACT S1 | 0,11808 | 0,01462 | 0,00992 | 0,10817 [0,10781, 0,10852] | 16/16 |
| LKGE RELATION S1 | 0,09218 | 0,00675 | 0,00160 | 0,09058 [0,08994, 0,09122] | 16/16 |

WN18RR có mức dịch chuyển lớn nhất ở nhóm giữa. Quy mô, cấu trúc, số quan hệ và phân bố bậc thay đổi đồng thời giữa các đồ thị. Chưa thể quy khác biệt cho riêng số quan hệ.

| Đồ thị | Đạt | Trượt rõ | Chưa kết luận |
|---|---:|---:|---:|
| WN18RR | 16 | 0 | 3 |
| FACT S1 | 19 | 0 | 0 |
| RELATION S1 | 13 | 4 | 2 |
| **Tổng** | **48** | **4** | **5** |

Mỗi bộ gồm chín ô hiệu chuẩn, bốn ô độ nhạy và sáu ô AUROC. Cả chín ô học lại cùng đồ thị trên ba bộ đều đạt. RELATION trượt khi tăng trưởng theo cả hai cơ chế. Tỷ lệ báo nền ở bậc 3–5 là 10,79–13,21%, ở hub là 21,60–22,83%. Bốn cận dưới vượt 9%. Hai ô độ nhạy hub có 64/64 đích được phát hiện ở mỗi cơ chế, phương sai giữa khối bằng 0 nên thiếu CI hợp lệ. Trên WN18RR, độ nhạy gộp khi tăng trưởng ngẫu nhiên là 42,71% [35,35%, 50,40%]. Khoảng này cắt 50% và hai CI AUROC bậc thấp cắt 0,75. Trên FACT, tỷ lệ báo gộp ở nhóm xa khác quan hệ vượt 9% theo ước lượng điểm trong cả hai cơ chế. Chỉ tiêu bổ sung này thiếu CI hợp lệ và nằm ngoài 57 ô.

[Báo cáo E3](../M2-EXT-E3-20261222.md) ghi nhận tổng thời gian các lô đã lưu khoảng 20 giờ 44 phút, 864 lượt học, 48 checkpoint và 10.800 fold. P6 đối chiếu [960 dòng đã tái tính](../../outputs/ext_20261221_v1/audit_e3_replay.json) với [bảng phân tích](../../outputs/ext_20261221_v1/analysis_e3/summary.json). Chưa đo chuyển tiếp tự nhiên.

## 7. Cơ chế và giới hạn của mô phỏng

ROLE48 dừng theo D10. Sự tập trung cờ trong một số khối gợi ý phụ thuộc giữa các thực thể. HIER48 và các mô phỏng P3 khảo sát giả thuyết xung chung. [P3.4b](../P34B-ROLE48-20261220.md) cho thấy định tâm có thể làm suy yếu tín hiệu trên diện rộng. [P3.5a-R](../P35AR-ROBUSTNESS-20261221.md) cho thấy khả năng nhận diện phụ thuộc hình dạng xung.

[P3.5b](../P35B-MULTIPAIR-20261221.md) phân biệt khối có xung với khối có cả xung và drift bền vững. Với 23 hub và 81 cấu hình gộp, AUROC trung bình trong miền tăng từ 0,7839–0,7900 với một cặp lên 0,8395–0,8553 với sáu cặp. Trên xung trơn, sáu cặp cho AUROC 0,8553, độ nhạy 60,46% và báo sai 5,05%. Chuyển mô hình và ngưỡng từ xung nhị phân sang xung trơn cho 0,7478, 76,81% và 42,77%. Đây là phân loại khối với 128 lần lặp để khớp mô hình và 128 lần đánh giá. P35B-NUM-01 còn mở ở kiểm tra CPU mở rộng, không ghi nhận thay đổi cờ. Mô phỏng chưa chứng minh D6 hoặc G3.

## 8. Thảo luận và các nguy cơ đối với tính hợp lệ

Nếu phân bố nền gộp là tổng có trọng số của các phân bố theo bậc, tỷ lệ vượt ngưỡng toàn nhóm cũng là trung bình có trọng số của các tỷ lệ thành phần tại cùng ngưỡng. Do vậy, tỷ lệ chung gần 5% có thể đi kèm tỷ lệ rất khác 5% trong từng bậc. LTO còn làm ngưỡng thay đổi nhẹ theo ID. Tại T05, hub đóng góp rất ít vào đuôi dù chiếm gần một phần tư nhóm. Khi triển khai giám sát, cần công bố mẫu số, thành phần nền và tỷ lệ từng bậc cùng với độ nhạy.

- **Đại lượng đo.** Thay đổi hình học của vector không tự chứng minh dữ kiện ngoài đời đã đổi. Can thiệp liều 50% làm tròn lên có thể chạm toàn bộ lân cận của một nút bậc một. Chưa đủ bằng chứng cho thay đổi nhỏ.
- **Quy nguyên nhân.** A1 và B1 thay đổi đồng thời cách ghép ngẫu nhiên, nền và đích. Ba mốc khác nhau cả về cấu trúc lẫn quy mô. Chưa có thiết kế tách riêng tác động từng yếu tố.
- **Độ bất định.** ID lặp giữa khối, hub là tập con của nhóm gộp. Các CI mô tả ghép cặp giữ quan hệ trong khối, chưa điều chỉnh đa so sánh. Không diễn giải 36 ô như các kiểm định xác nhận độc lập.
- **Suy rộng và tái lập.** G2 còn chờ chấm kép. Mẫu Dev không thay thế đánh giá vận hành. Lỗi nhánh dương lịch sử giới hạn khả năng tái lập kết quả định vị, trong khi nhánh hiệu chuẩn được đối chiếu riêng.

Nếu có phê duyệt mới, ưu tiên kiểm tra trên dữ liệu Dev độc lập đủ hỗ trợ từng bậc. Nếu sai lệch tồn tại khi không cần gộp, kiểm tra tiếp sự khác biệt giữa mẫu hiệu chuẩn và đánh giá. Thiết kế nhân tố 2 × 2 giữ chung đồ thị, mục tiêu, seed và fold có thể tách tác động của ghép RNG và loại nền. Các đề xuất này chưa được thực thi.

## 9. Kết luận và khả năng tái lập

[Demo P6](DEMO.md) dùng lệnh `python -I -B reports/p6/demo.py --self-test`. Kết quả Dev chỉ hỗ trợ kết luận theo từng đồ thị. D6–D10 giữ nguyên, G2 đang chờ chấm kép và phân xử, G3 chưa được chứng nhận.

Từ gốc kho mã, dùng `python -B scripts/report_c_p3.py outputs/p3_reproduction` với thư mục đích mới. [Manifest P3](../figures_c/p3/manifest.json) ghi phiên bản NumPy, SciPy, Matplotlib, mã băm đầu vào và đầu ra. Ba hình cũng có bản vector [RQ1](../figures_c/p3/rq1_noise.svg), [hiệu chuẩn](../figures_c/p3/rq2_calibration.svg) và [chênh lệch hub](../figures_c/p3/rq2_hub.svg).

**RQ1.** Nhiễu học lại khác nhau theo bậc ngay khi KG giữ nguyên. Chiều chênh lệch đảo ở WN18RR. **RQ2.** A1 trượt hiệu chuẩn trên RELATION trong E3. Trên đồ thị nội bộ, B1 nhận diện tốt hơn các can thiệp mạnh trong các cấu hình đã thử, nhưng tỷ lệ báo nền của hub quá cao ở T01 và quá thấp ở T05. Xếp hạng đúng mục tiêu và đặt ngưỡng báo ổn định là hai yêu cầu riêng. So sánh A1–B1 mang tính mô tả vì đồng thời đổi cách ghép ngẫu nhiên, nền và mẫu can thiệp. Chưa thể quy phần chênh lệch cho riêng CRN hay suy rộng sang thay đổi ngữ nghĩa thực.

Đợt [B1 Dev](../../outputs/b1_dev_screen_20261215_v1/manifest.json) chạy từ 18:06:31 ngày 15/12 đến 05:27:37 ngày 16/12/2026 (UTC+7), khoảng 11 giờ 21 phút với 10 worker. Verifier gốc ở tiến trình mới báo lệch hash đồ thị can thiệp vì thứ tự duyệt tập quan hệ phụ thuộc tiến trình. [Kiểm toán M2-B1-001](../../docs/audit/M2-B1-001-20261216/REPORT.md) đối chiếu 192 khối từ checkpoint và xác nhận cả 7 ô trượt hiệu chuẩn độc lập với nhánh can thiệp 6_positive. Bản vá đã qua kiểm thử đa tiến trình. Đợt chạy gốc vẫn ở mức EXECUTED, chưa chứng minh huấn luyện lại sẽ trùng từng byte. Dừng ở sàng lọc Dev với `CLEAR_FAIL`. Không chứng nhận G3, không chuyển B2 hay QA.

[Hồ sơ A1](../M2-B5-1-A1-Closure-Dev.md) ghi 894 lượt train, tổng thời gian hai phiên khoảng 1,19 giờ với phiên đầu do chủ dự án báo lại. Kiểm tra từ thư mục gốc bằng `python -B research_notes/M2-B5-20261213/measurement/verify_a1_screening.py`. Bộ kiểm chứng đọc lại artifact, không huấn luyện lại mô hình. Các tiêu chí dựa trên panel trong kết luận A1 gốc chỉ là kiểm tra lịch sử, chưa có kết luận về QA trong C.
