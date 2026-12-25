# Độ trôi biểu diễn và nhiễu huấn luyện lại trên đồ thị tri thức tiến hóa

*An Empirical Study of Representation Drift and Retraining Noise in Evolving Knowledge Graphs*

**Báo cáo C · Phiên bản tổng hợp P6 · 22/12/2026 · Bằng chứng Dev nội bộ và đối chứng ngoài E3; G2 chờ chấm kép.** [Bản PDF](scope_c/scope_c.pdf) · [Mã LaTeX](scope_c/scope_c.tex) · [Bộ đối chiếu P4](scope_c/check.py) · [Slide](defense/Scope_C.pptx) · [Phản biện](defense/QA.md) · [Demo chỉ đọc](defense/DEMO.md). [Quyết định phạm vi](../docs/SCOPE_C.md) giới hạn báo cáo ở M1 và M2 (chưa đánh giá QA/panel; G3 chưa được chứng nhận).

## Tóm tắt

Trên đồ thị tin tức nội bộ (Dev, 48/48 khối học lại giữ nguyên đồ thị), nhóm bậc 0–2 luôn có khoảng cách cosine trung bình cao nhất và nhóm bậc ≥6 (hub) thấp nhất, với tỷ số 3,19–3,96 lần. Trên đối chứng ngoài E3 (864/864 mô hình, 48 checkpoint, tăng trưởng tổng hợp 10%), thứ tự giảm theo bậc lặp lại ở **FACT S1 (16/16 khối)** và **RELATION S1 (16/16 khối)**, nhưng **đảo chiều ở WN18RR (0/16 khối)**. Phân tích hậu nghiệm trên WN18RR cho thấy khi tách tầng theo số láng giềng phân biệt (`d = u` và `d > u`), thứ tự giảm theo bậc xuất hiện trong **16/16 khối ở cả hai tầng** (nghịch lý Simpson).

Về hiệu chuẩn và phát hiện (RQ2), B1 nội bộ giữ trạng thái **`CLEAR_FAIL`** (14 trong dải, 15 chưa kết luận, 7 trượt rõ trên 36 ô hiệu chuẩn). Trên E3 (57 ô chính: **48 PASS / 4 CLEAR_FAIL / 5 INCONCLUSIVE**), chỉ **FACT S1** đạt đủ 19/19 ô chính (tuy vậy tỷ lệ báo xa khác quan hệ vượt 9% theo ước lượng điểm, chưa có CI hợp lệ). **RELATION S1** trượt hiệu chuẩn cả bốn ô bậc 3–5 và ≥6 (10,79%–22,83%) do dịch chuyển δ khi tăng trưởng tăng mạnh hơn Q95 của nền học lại hẹp. **WN18RR** đạt 9/9 ô hiệu chuẩn nhưng có 3 ô phát hiện chưa kết luận. Mọi chẩn đoán hậu nghiệm không mang ý nghĩa nhân quả.

---

## Chương 1. Giới thiệu

Khi một hệ thống cập nhật đồ thị tri thức (KG) theo thời gian, các mô hình nhúng (KGE) thường phải huấn luyện lại. Quá trình này có thể làm dịch chuyển biểu diễn của cả những thực thể không hề thay đổi cạnh liên quan. Nếu chỉ đo khoảng cách giữa hai vector ở hai thời điểm, người vận hành dễ nhầm lẫn giữa biến động tối ưu/đổi hệ tọa độ với thay đổi thực sự trong dữ liệu.

Phạm vi C (`AMEND-2026-008`) tập trung trả lời hai câu hỏi nghiên cứu cốt lõi trên dữ liệu Dev, đồng thời kiểm tra chất lượng dữ liệu Production ở tầng M1:

- **RQ1 (Nhiễu huấn luyện lại theo bậc):** Khi học lại cùng một KG với các seed khác nhau, độ dịch chuyển biểu diễn sau căn chỉnh phân bố thế nào theo bậc thực thể?
- **RQ2 (Hiệu chuẩn và định vị khi tăng trưởng):** Khi KG tăng trưởng, phép đo có giữ được tỷ lệ báo trên đối chứng âm trong dải 2–9% và định vị được thực thể bị can thiệp hay không?

---

## Chương 2. Nghiên cứu liên quan

- **Mô hình nhúng và thời gian.** [Bordes và cộng sự (2013)](https://proceedings.neurips.cc/paper_files/paper/2013/hash/1cecc7a77928ca8133fa24680a88d2f9-Abstract.html) đề xuất TransE, biểu diễn quan hệ như phép tịnh tiến `h + r ≈ t`. [Dasgupta và cộng sự (2018)](https://aclanthology.org/D18-1225/) mở rộng theo thời gian với HyTE qua các siêu phẳng theo mốc. Nghiên cứu này giữ TransE-L2 cố định để cô lập độ lặp lại của phép đo mà không đổi kiến trúc.
- **Căn chỉnh và tính bất ổn do ngẫu nhiên.** [Hamilton và cộng sự (2016)](https://aclanthology.org/P16-1141/) căn chỉnh không gian nhúng từ theo thời kỳ bằng phép xoay trực giao. Ở đây chúng tôi áp dụng căn chỉnh ngoài mẫu (5-fold cross-fitting) trên các thực thể neo. [Schumacher và cộng sự (2020)](https://arxiv.org/abs/2005.10039) ghi nhận bất ổn hình học khi học lại nhúng nút; [Méroué và cộng sự (2026)](https://arxiv.org/abs/2606.03365) cho thấy chất lượng dự đoán liên kết cao vẫn đi kèm biến thiên ở từng bộ ba.
- **Đánh giá phân tầng theo nhóm.** [Hebert-Johnson và cộng sự (2018)](https://proceedings.mlr.press/v80/hebert-johnson18a.html) đặt vấn đề liệu chất lượng gộp có duy trì trong từng nhóm con. Chúng tôi áp dụng góc nhìn này cho tần suất vượt ngưỡng Q95 trên đối chứng âm tăng trưởng (khác với hiệu chuẩn xác suất dự đoán nhãn).

---

## Chương 3. Dữ liệu

### 3.1. Bộ dữ liệu Dev nội bộ (M2)

Ba chuyển tiếp Dev dùng đồ thị đầu làm gốc và mức tăng nút/cạnh theo quan hệ từ mốc kế tiếp (phần tăng trưởng mô phỏng tách rời khỏi nút cũ):

| Mốc đầu | Ngày cắt UTC | Nút | Cạnh | Bậc 0–2 | Bậc 3–5 | Bậc ≥6 |
|---|---|---:|---:|---:|---:|---:|
| T01 | 31/03/2025 | 296 | 291 | 250 | 33 | 13 |
| T02 | 29/04/2025 | 599 | 586 | 516 | 60 | 23 |
| T05 | 30/09/2025 | 1.422 | 1.456 | 1.220 | 154 | 48 |

### 3.2. Bộ dữ liệu Production (M1)

Hệ thống tách riêng ba trục thời gian: hiệu lực thực tế, quan sát bằng chứng và thu thập. Parquet là nguồn chuẩn; đối chiếu Neo4j bước 4.18 (`parity_report.json`) đạt **PASS** với **4.686 nút và 27.409 cạnh**. Chứng nhận toàn vẹn thời gian **G1** đạt **PASS** trên **10.783 mục**.

Đối với **G2**, báo cáo chấm đơn người chấm `owner_v1` trên mẫu chính không thiên lệch Pool A (80 bài, T10 Canonical KG) ghi nhận:

| Chỉ số | Thô (%) | Có trọng số HT (%) | CI bootstrap 95% (%) |
|---|---:|---:|---:|
| Precision | 57,34 | 56,61 | 45,00 – 68,51 |
| Recall | 32,93 | 35,73 | 27,63 – 43,96 |
| F1 | 41,84 | 43,81 | 34,95 – 52,46 |

Trạng thái G2 giữ nguyên **`SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION`** (chờ chấm độc lập 54 đơn vị, đo đồng thuận, phân xử và khóa phụ lục ngưỡng số G2).

### 3.3. Ba đồ thị đối chứng ngoài (E3)

Để kiểm tra xem các hiện tượng nội bộ có phụ thuộc riêng vào đồ thị tin tức hay không, E3 áp dụng giao thức A1 với mức tăng trưởng tổng hợp 10% (làm tròn lên) trên ba đồ thị công khai:

| Bộ dữ liệu | Thực thể | Quan hệ | Cạnh | Số khối | Số mô hình | Checkpoint |
|---|---:|---:|---:|---:|---:|---:|
| WN18RR | 40.559 | 11 | 86.835 | 16 | 288 | 16 |
| FACT S1 | 10.512 | 237 | 37.214 | 16 | 288 | 16 |
| RELATION S1 | 11.557 | 49 | 59.291 | 16 | 288 | 16 |
| **Tổng E3** | | | | **48** | **864** | **48** |

---

## Chương 4. Phương pháp

### 4.1. Huấn luyện và căn chỉnh ngoài mẫu

TransE-L2 dùng khoảng cách `‖h + r − t‖₂`, 64 chiều, 400 epoch, ba seed cố định `13, 37, 101`. Tập thực thể chung được chia thành 5 phần (fold) phân tầng theo bậc. Khi đánh giá phần `k`, bốn phần còn lại đóng vai trò tập neo để căn tâm (`X_c`, `Y_c`) và giải Procrustes trực giao qua SVD của `Y_cᵀ X_c = U Σ Vᵀ`, đặt `R_{s,k} = U Vᵀ`. Khoảng cách chính của mỗi thực thể `e` là trung vị qua ba seed:

`δ_e = median_s { 1 − cos(x_{e,s}, y_{e,s} R_{s,k}) }`.

### 4.2. Đơn vị mẫu nền (null) A1/B1 và đối tượng so sánh AUROC (P5-02)

Để bảo đảm khả năng tái lập chính xác (khắc phục phát hiện **P5-02**), hai cơ chế nền được định nghĩa tường minh như sau:

- **Nền A1 (cả nội bộ và E3):** Với mỗi thực thể `e`, tính **6 khoảng cách khác seed trong cùng đồ thị** (3 cặp bên trái, 3 cặp bên phải), sau đó lấy **trung vị trước** để thu được một giá trị nền `null_e` duy nhất cho mỗi ID. Khi tính ngưỡng cho ID đích `e`, loại `e` khỏi nhóm bậc tham chiếu (nếu nhóm thiếu 50 ID khác sau loại đích thì gộp nhóm liền kề). Do đó tại T01 (nơi cả ba nhóm phải gộp), mỗi ID đích có đúng **295 giá trị nền** (tương ứng 295 ID khác).
- **Nền B1 (Dev nội bộ):** Sử dụng **6 cặp tăng trưởng độc lập** (khác luồng cặp thứ 7 dùng để đánh giá). Với từng ID, mỗi cặp tăng trưởng tạo một khoảng cách đã lấy trung vị qua ba seed. Khi loại ID đích `e`, **giữ nguyên cả 6 giá trị của mỗi ID tham chiếu còn lại** trước khi lấy phân vị. Vì vậy tại T01, mỗi ID đích có **295 × 6 = 1.770 giá trị nền** (không phải 1.770 mẫu độc lập).
- **Ngưỡng và điểm chuẩn hóa:** Từ tập nền sau loại đích `N_e`, đặt `m_e = median(N_e)`, `a_e = MAD(N_e)`, `r_e = δ_e − m_e`, `SED⁺_e = max(0, r_e) / (1,4826 · a_e + 10⁻⁴)`, và cờ nhị phân `F_e = 1{δ_e > Q95(N_e)}`. Giá trị `δ_e = Q95` không bật cờ. B1 dùng `inverted_cdf` (phần tử thứ `ceil(0,95 · |N_e|)`); yêu cầu `MAD ≥ 10⁻¹²`.
- **Đối tượng so sánh AUROC:** Trong nhánh can thiệp dương (hoán đổi đuôi cùng quan hệ, liều danh nghĩa 50% làm tròn lên), **AUROC** so điểm `SED⁺` của các thực thể mục tiêu (`direct_target`) với các **ID cùng nhóm bậc không thuộc `direct_head` hay `direct_target`** (ở T02/T05 nhóm gộp tạo lần lượt 82 và 201 ID tham chiếu khác). Đồng hạng tính 0,5 điểm: `AUROC = P(thắng) + ½ P(hòa)`.

### 4.3. Quy tắc đánh giá và khoảng tin cậy

Đơn vị tính CI là khối (16 khối mỗi ô). Tỷ lệ dùng khoảng tin cậy **Wilson điều chỉnh Korn–Graubard** theo phương sai giữa khối (DEFF tối thiểu 1). AUROC dùng CI `t` hai phía (`df = 15`). Nếu độ lệch chuẩn `≤ 10⁻¹²` hoặc mẫu số không đồng nhất, không cấp CI. Tiêu chí: hiệu chuẩn trong `[2%, 9%]`, độ nhạy gộp `≥ 50%`, độ nhạy hub `≥ 30%`, AUROC từng bậc `≥ 0,75`. CI nằm trọn miền yêu cầu → `PASS`; tách hẳn ngoài miền → `CLEAR_FAIL`; cắt biên hoặc thiếu CI → `INCONCLUSIVE`.

---

## Chương 5. Kết quả RQ1: Nhiễu học lại theo bậc trên bốn nhóm đồ thị

Trên đồ thị tin tức nội bộ (A1 giữ nguyên KG), cả **48/48 khối** đều có thứ tự `δ(0–2) > δ(3–5) > δ(≥6)`. Trên đối chứng ngoài E3, **FACT S1** và **RELATION S1** lặp lại thứ tự ở **16/16 khối**, trong khi **WN18RR** là phản ví dụ với **0/16 khối** và chênh lệch âm có ý nghĩa mô tả:

| Đồ thị | δ bậc 0–2 | δ bậc 3–5 | δ bậc ≥6 (hub) | Hiệu thấp − hub | CI 95% của hiệu | Số khối giảm |
|---|---:|---:|---:|---:|---:|---:|
| T01 (nội bộ) | 0,2032 | 0,1143 | 0,0638 | +0,1394 | 0,1363 – 0,1426 | 16/16 |
| T02 (nội bộ) | 0,2855 | 0,1820 | 0,0720 | +0,2134 | 0,2107 – 0,2162 | 16/16 |
| T05 (nội bộ) | 0,3077 | 0,1768 | 0,0859 | +0,2218 | 0,2203 – 0,2232 | 16/16 |
| FACT S1 | 0,11808 | 0,01462 | 0,00992 | +0,10817 | 0,10781 – 0,10852 | 16/16 |
| RELATION S1 | 0,09218 | 0,00675 | 0,00160 | +0,09058 | 0,08994 – 0,09122 | 16/16 |
| WN18RR *(gộp)* | 0,37942 | 0,40453 | 0,39525 | −0,01583 | −0,01670 – −0,01495 | **0/16** |

![So sánh nhiễu học lại theo bậc trên đồ thị nội bộ và ba đồ thị E3](figures_c/p6/e3_noise_4graphs.png)

> **Lưu ý hậu nghiệm về WN18RR (Simpson-stratified).** Khi tách hậu nghiệm các thực thể theo số láng giềng phân biệt `u` (không phân biệt hướng/nhãn), tầng `d = u` giảm `0,37273 → 0,25742 → 0,24247` (**16/16 khối**), tầng `d > u` giảm `0,57004 → 0,51092 → 0,43598` (**16/16 khối**). Chi tiết ở Chương 7. Kết luận chính thức của RQ1 vẫn báo WN18RR gộp là phản ví dụ 0/16.

---

## Chương 6. Kết quả RQ2: Hiệu chuẩn, độ nhạy và AUROC

### 6.1. B1 trên Dev nội bộ (`CLEAR_FAIL`)

Trong **36 ô hiệu chuẩn** B1 (`3 mốc × 2 cơ chế × 2 replica × 3 bậc`), có **14 ô trong dải**, **15 ô chưa kết luận** và **7 ô trượt rõ**:

| Mốc đầu | Cơ chế | Replica | Bậc | Lượt báo | Tỷ lệ (%) | CI 95% (%) |
|---|---|---|---|---:|---:|---:|
| T01 | Thiên lệch bậc | A | ≥6 | 36/208 | 17,31 | 10,59 – 27,01 |
| T01 | Thiên lệch bậc | B | ≥6 | 38/208 | 18,27 | 11,09 – 28,61 |
| T02 | Ngẫu nhiên | A | 3–5 | 6/960 | 0,63 | 0,21 – 1,85 |
| T05 | Thiên lệch bậc | A | ≥6 | 2/768 | 0,26 | 0,06 – 1,04 |
| T05 | Thiên lệch bậc | B | ≥6 | 3/768 | 0,39 | 0,12 – 1,24 |
| T05 | Ngẫu nhiên | A | ≥6 | 1/768 | 0,13 | 0,02 – 0,83 |
| T05 | Ngẫu nhiên | B | ≥6 | 1/768 | 0,13 | 0,02 – 0,83 |

Độ nhạy gộp B1 đạt 84,38–100% (11/12 ô đạt; T05 degree B đạt 100% nhưng thiếu CI), độ nhạy hub đạt 64,06–100% (11/12 ô đạt), và AUROC bậc đạt 26/36 ô PASS. Ở A1 nội bộ, độ nhạy gộp chỉ đạt 18,75–48,44% và T02→T03 có ba ô hiệu chuẩn thành phần tách khỏi dải (17,19% và 21,56% ở bậc 3–5; 0,27% ở hub).

### 6.2. So sánh hiệu chuẩn, độ nhạy và AUROC trên ba đồ thị E3

Trên E3 (864/864 mô hình, 57 ô chính = **48 PASS / 4 CLEAR_FAIL / 5 INCONCLUSIVE**):

| Bộ dữ liệu | Hiệu chuẩn (9 ô) | Độ nhạy (4 ô) | AUROC (6 ô) | Tổng (19 ô) |
|---|---:|---:|---:|---:|
| WN18RR | 9 PASS | 3 PASS, 1 INC | 4 PASS, 2 INC | 16 PASS / 0 FAIL / 3 INC |
| FACT S1 | 9 PASS | 4 PASS | 6 PASS | **19 PASS / 0 FAIL / 0 INC** |
| RELATION S1 | 5 PASS, **4 CLEAR_FAIL** | 2 PASS, 2 INC | 6 PASS | 13 PASS / 4 FAIL / 2 INC |

![27 ô hiệu chuẩn A1 trên WN18RR, FACT S1 và RELATION S1](figures_c/p6/e3_calibration_comparison.png)

Cả **9/9 ô học lại cùng đồ thị** đều đạt. Khi tăng trưởng 10%, **bốn ô trượt rõ duy nhất** đều thuộc RELATION S1:

- `random`, bậc 3–5: **13,21%** (`[12,23%, 14,25%]`, `CLEAR_FAIL`)
- `random`, bậc ≥6: **22,83%** (`[21,68%, 24,01%]`, `CLEAR_FAIL`)
- `degree`, bậc 3–5: **10,79%** (`[9,93%, 11,70%]`, `CLEAR_FAIL`)
- `degree`, bậc ≥6: **21,60%** (`[20,48%, 22,76%]`, `CLEAR_FAIL`)

Đáng chú ý, hai ô độ nhạy hub của RELATION đều đạt **64/64 (100,00%)**, nhưng phương sai giữa khối bằng 0 nên CI không hợp lệ (`INCONCLUSIVE`). Trong khi đó AUROC của RELATION đạt 0,9211–0,9936 (6/6 PASS). Ở WN18RR, độ nhạy gộp khi tăng trưởng ngẫu nhiên là **42,71%** (`[35,35%, 50,40%]`), hai AUROC bậc thấp là **0,7016** và **0,7537** (cả ba cắt ngưỡng → `INCONCLUSIVE`).

---

## Chương 7. Phân tích cơ chế (Hậu nghiệm, không suy luận nhân quả)

Mọi phân tích dưới đây được thực hiện **hậu nghiệm** trên checkpoint đã lưu nhằm hình thành giả thuyết cho thí nghiệm xác nhận tương lai; chúng **không** chứng minh quan hệ nhân quả và **không** thay đổi quyết định của D6–D10.

### 7.1. Vì sao B1 nội bộ đổi chiều sai lệch ở hub?

Khi gộp bậc để đạt tối thiểu 50 ID khác sau LTO, ngưỡng hỗn hợp `Q95` bị nhóm có đuôi dày chi phối:

- Tại **T01 thiên lệch bậc**, hub chỉ chiếm **4,39%** nhóm nền nhưng đóng góp **13,49%** giá trị vượt P95 → tỷ lệ báo hub lên tới **17,79%** trong khi báo gộp là **6,11%**.
- Tại **T05 ngẫu nhiên**, hub chiếm **23,76%** nhóm nền nhưng chỉ đóng góp **1,35%** đuôi → tỷ lệ báo hub chỉ **0,13%** trong khi báo gộp là **4,95%**.
- Riêng **T02 ngẫu nhiên A bậc 3–5** (6/960 = 0,63%) cho thấy trung bình `δ` đánh giá (0,0559) thấp hơn hiệu chuẩn (0,0602), nên gộp nhóm chưa giải thích hết chênh lệch giữa replica A và B.

### 7.2. RELATION S1: `δ` tăng trưởng tăng mạnh hơn nhiều so với `Q95` nền

![Phân rã hậu nghiệm: tỷ số delta/Q95 ở FACT và RELATION và nghịch lý Simpson ở WN18RR](figures_c/p6/e3_mechanism_decomp.png)

Trên các đối chứng âm đã lưu (`diagnostics_20261222/blocks.json`), ở **RELATION bậc ≥6 tăng trưởng ngẫu nhiên**:
- `δ` trung bình tăng từ `0,00160` (học lại) lên `0,00739` (**4,61×**), trong khi `Q95` giảm nhẹ từ `0,00464` xuống `0,00437` (**0,94×**).
- `δ` của RELATION ≥6 thậm chí còn **nhỏ hơn FACT ≥6** (`0,00739` so với `0,01366`), nhưng `Q95` của RELATION thấp hơn FACT **~12,6 lần** (`0,00437` so với `0,05487`).
- Khi giữ cố định `Q95` của nhánh học lại và thay `δ` sang nhánh tăng trưởng, tỷ lệ báo của RELATION ≥6 ngẫu nhiên nhảy từ **5,06%** lên **21,74%**; trong khi giữ `δ` học lại và thay `Q95` tăng trưởng chỉ đổi lên **5,20%**. Phân rã đối xứng hai thứ tự cho thấy **17,15 / 17,77 điểm phần trăm** đến từ dịch chuyển `δ`, chỉ **0,62 điểm** từ `Q95`.

Chỉ số chênh lệch ma trận Gram của vector quan hệ (trọng số `p_i p_j` theo cạnh gốc) tăng từ `0,0675` (học lại) lên `0,3457` (ngẫu nhiên) và `0,3396` (theo bậc) ở RELATION, so với `0,0753 → 0,1680 / 0,1785` ở FACT. Điều này gợi ý hình học quan hệ dùng chung có thể truyền nhiễu từ phần đồ thị mới tách rời sang thực thể cũ, nhưng chưa cô lập được cơ chế nhân quả.

### 7.3. WN18RR: Nghịch lý Simpson khi gộp `d = u` và `d > u`

Đặt `d` là số đầu mút cạnh và `u` là số láng giềng phân biệt (bỏ hướng và nhãn). Ở WN18RR, tỷ trọng nút có cạnh lặp hoặc tự nối (`d > u`) tăng mạnh theo bậc: **3,39%** (0–2) → **58,03%** (3–5) → **78,95%** (≥6).

| Đại lượng | Bậc 0–2 | Bậc 3–5 | Bậc ≥6 | Số khối giảm |
|---|---:|---:|---:|---:|
| `δ` toàn bộ (gộp) | 0,37942 | 0,40453 | 0,39525 | 0/16 |
| Tỷ trọng `d > u` | 3,39% | 58,03% | 78,95% | — |
| `δ` khi `d = u` | 0,37273 | 0,25742 | 0,24247 | **16/16** |
| `δ` khi `d > u` | 0,57004 | 0,51092 | 0,43598 | **16/16** |

Phân rã đối xứng chênh lệch thấp − cao (`−0,01583`) cho thấy **+0,13182** đến từ chênh lệch trong từng tầng và **−0,14765** đến từ khác biệt cơ cấu tỷ trọng giữa các bậc.

---

## Chương 8. Độ giá trị bên ngoài (External Validity)

Các phát hiện trên E3 chỉ rõ **giới hạn khái quát hóa** của một phương pháp đo trên KG tiến hóa:

1. **Thứ tự nhiễu theo bậc không bất biến trên mọi KG:** Mặc dù nhất quán trên 48/48 khối nội bộ, 16/16 FACT và 16/16 RELATION, kết quả WN18RR gộp (0/16) cho thấy định nghĩa bậc thô có thể bị nhiễu bởi cơ cấu láng giềng lặp.
2. **Hiệu chuẩn không chỉ hỏng vì gộp nhóm:** Ở nội bộ, T01 và T05 bị chi phối bởi gộp nhóm bậc. Tuy nhiên trên E3 (cả ba nhóm đều đủ > 50 ID nên không phải gộp), RELATION vẫn trượt nặng cả 4 ô tăng trưởng (10,79%–22,83%).
3. **AUROC cao không bảo chứng cho ngưỡng cờ:** Trên RELATION, AUROC đạt 0,9211–0,9936 nhưng tỷ lệ báo nền vượt 22%. Do đó luôn phải báo cáo đồng thời hiệu chuẩn, độ nhạy và AUROC.
4. **Cảnh báo lan truyền ở FACT:** Dù FACT S1 đạt 19/19 ô chính, tỷ lệ báo xa khác quan hệ sau can thiệp đạt **11,33%** (random) và **11,87%** (degree), vượt mốc bổ sung 9% theo ước lượng điểm (mẫu số đổi giữa khối nên chưa có CI hợp lệ).
5. **Không quy kết cho riêng số quan hệ:** Ba đồ thị E3 khác nhau đồng thời về số nút, số cạnh, số quan hệ (11, 49, 237) và phân bố bậc; E3 là tăng trưởng tổng hợp 10%, chưa kiểm tra tiến hóa tự nhiên hay liều nhỏ.

---

## Chương 9. Các nguy cơ đối với tính hợp lệ (Threats to Validity)

- **G2 đang chờ chấm kép (`SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION`):** Chất lượng trích xuất T10 mới dựa trên một người chấm (`owner_v1`), còn 54 đơn vị chờ R2 độc lập, đo đồng thuận, phân xử và khóa phụ lục ngưỡng số. Mọi kết quả M2 chỉ áp dụng cho Dev, không suy rộng thành chứng nhận chất lượng Production.
- **Tính chất hậu nghiệm của chẩn đoán:** Phân rã `δ`/`Q95`, chỉ số Gram và phân tầng Simpson `d = u` / `d > u` được tính sau khi xem E3 trên cùng bộ checkpoint. Chúng mang tính thăm dò, không phải kiểm định xác nhận hay bằng chứng nhân quả.
- **Giới hạn tái lập lịch sử B1 (`M2-B1-001`):** Lượt chạy B1 Dev ngày 15/12/2026 (`outputs/b1_dev_screen_20261215_v1`) có thứ tự duyệt `set` quan hệ không xác định trên nhánh dương `6_positive` khi đổi `PYTHONHASHSEED`. Đã vá bằng `sorted(growing_rels)` và kiểm thử đa tiến trình. Cả 7 ô `CLEAR_FAIL` nằm ở nhánh `cal/*` độc lập với `6_positive`.
- **Ghi chú số học FP64 mô phỏng (`P35B-NUM-01`):** Trong kiểm tra CPU mở rộng của mô phỏng P3.5b (64 mô hình), có 473/15.728.640 điểm vượt dung sai `10⁻⁸` (tối đa `2,09 × 10⁻⁸`), không làm đổi bất kỳ cờ quyết định nào (sai khác AUROC tối đa `5,30 × 10⁻⁸`). Đây là lưu ý của phụ lục mô phỏng, tách biệt với E3.
- **Phụ thuộc và đa so sánh:** Các khối lặp lại ID thực thể; các ô sàng lọc (36 ô B1, 57 ô E3) không có hiệu chỉnh đa so sánh toàn họ (FWER). Không diễn giải số ô như số kiểm định độc lập.
- **Định danh đại lượng đo và tiến hóa tự nhiên:** Tăng trưởng tách rời chỉ mô phỏng biến đổi toàn cục; can thiệp hoán đổi đuôi liều 50% làm tròn lên không đo được thay đổi ngữ nghĩa nhỏ hay tiến hóa thực tế. Panel QA chưa được đánh giá và **G3 chưa được chứng nhận**.

---

## Chương 10. Kết luận và khả năng tái lập

- **RQ1:** Nhiễu học lại giảm theo bậc trên 48/48 khối Dev nội bộ, 16/16 FACT và 16/16 RELATION, nhưng không giữ trên WN18RR gộp (0/16; hậu nghiệm đảo chiều bởi cơ cấu `d = u` / `d > u`).
- **RQ2:** Cả B1 nội bộ (`CLEAR_FAIL`, 7/36 trượt) và RELATION E3 (`4/57` trượt) cho thấy độ nhạy/AUROC cao không đồng nghĩa với ngưỡng Q95 ổn định. FACT đạt 19/19 ô chính ở tăng trưởng 10% nhưng vẫn cần theo dõi lan truyền xa khác quan hệ (11,33%–11,87%).
- **Quyết định:** Giữ nguyên D6–D10, dừng ở bằng chứng Dev/E3. Không mở E4, không chứng nhận G3, không truy cập T07 hay `data/locked_test/`. Bước ưu tiên tiếp theo là hoàn tất chấm kép và phân xử **G2**.

**Kiểm tra tái lập chỉ đọc (không huấn luyện lại):**
- `python -B reports/scope_c/check.py` (đã tách kiểm tra khỏi ghi tệp — P5-01).
- `python -B scripts/verify_p6_consistency.py` (kiểm tra chéo số liệu Markdown/LaTeX/Slide/JSON, D6–D10 và 242/242 SHA-256 của E3).
- `python -I -B reports/p6/demo.py --self-test` (phát lại B1 nội bộ và E3 từ artifact lưu sẵn).

---

## Phụ lục A. Benchmark hiệu năng CUDA/VRAM (RTX 2050)

Các thử nghiệm tối ưu FP64 chỉ phục vụ mô phỏng độc lập P3.3–P3.5b, **không** thay đổi huấn luyện TransE-L2 của M2:

| Hạng mục | Cấu hình | Thời gian / Thông lượng | VRAM đỉnh | Ghi chú kiểm chứng |
|---|---|---|---:|---|
| Benchmark P3.3 | `batch = 16` (tối ưu Pareto) | 430,2 ms/launch | 91,73 MB buffer | GPU 100% compute, `MEM = 1,0%`, 152 regs/thread |
| P3.4a `V2_ranksum_regcap` | `batch = 32`, `__launch_bounds__(256, 2)` | T02: 1.791,40 → 743,19 ms (**2,410×**); T01: 767,59 → 399,08 ms (**1,923×**) | 128 regs/thread (33,3% occ) | `EXACT_BIT_MATCH` với `V0_p33` trên 3.072 khối |
| P3.4b (256 reps) | `batch = 32` | 968,36 s | 1.054,66 MB | 86/86 SHA-256, khớp byte GPU–GPU |
| P3.5a (single-pair) | FP64 + RBF | 976,07 s (phân tích 1.701,43 s) | 1.042,07 MB | 44/44 SHA-256, 98.304 quyết định |
| P3.5a-R (robustness) | FP64 | 95,98 s (phân tích CPU 268,65 s) | — | 44/44 SHA-256, 288 dòng kết quả |
| P3.5b (multi-pair) | FP64, 256 reps | 232,41 s (phân tích 72,03 s) | — | `P35B-NUM-01` mở ở kiểm tra CPU mở rộng |

---

## Phụ lục B. Ma trận mô phỏng chi tiết (Tách biệt khỏi thí nghiệm KG)

Các báo cáo mô phỏng bổ sung phục vụ thăm dò phương pháp, không dùng để chứng nhận KG hay sửa D6–D10:

| Nghiên cứu | Quy mô | Kết quả chính | Tệp báo cáo |
|---|---|---|---|
| HIER48 | 888 reps, 127.872 quyết định | `Hfull` đạt đủ 24 ô 95 lần so với `H0` 94 và `EB_var` 74 | [HIER48](HIER48-20261220.md) |
| QRVAR | 256 reps, 98.304 khối | EB theo nhóm: 0/256 trượt, 3/256 đạt đủ; QR: 1/256 trượt | [QRVAR](QRVAR-20261220.md) |
| P3c (P3.0c / P3.1c) | 835.584 quyết định | `full_footprint = 0/2.048` mỗi cơ chế; `EB_smyth` giảm MSE nhưng chưa đạt đủ | [P3c](P3c-ROLE48-20261220.md) |
| P3.2 (`EB_weight`) | 276.480 quyết định | Dừng: ép xung kép đẩy cờ âm hub 0,65% → 85,11% | [P3.2](P32-ROLE48-20261220.md) |
| P3.3 (`EB_med`) | 221.184 quyết định | Tăng ô đạt D6 (17,16–17,96/24), đổi lại mất nhạy drift rộng 50% | [P3.3](P33-ROLE48-20261220.md) |
| P3.4b (`EB_adaptive`) | 294.912 quyết định | Giảm tự triệt tiêu ở `Δ=0,40` vùng 50–75%; trượt dưới khi không có xung | [P3.4b](P34B-ROLE48-20261220.md) |
| P3.5a | 98.304 quyết định | `F17_nocorr + RBF`: AUROC 0,9998 (trên DGP xung Bernoulli thưa) | [P3.5a](P35A-IDENTIFIABILITY-20261221.md) |
| P3.5a-R | 288 dòng kết quả | Xung Gaussian trơn đẩy FPR 5,01% → 56,44%; khớp lại theo miền: 0,7835–0,7891 | [P3.5a-R](P35AR-ROBUSTNESS-20261221.md) |
| P3.5b | 160 dòng, 220 chênh lệch | 6 cặp + Gaussian trơn (từ nhị phân): FPR → 42,77%; `P35B-NUM-01` mở (`over_tolerance=473`, `flags_changed=0`, `reps_changed=1`) | [P3.5b](P35B-MULTIPAIR-20261221.md) |

## Bổ sung 25/12/2026 · M2-EXT-P3 (R2 & R3) và kiểm toán sau R3

Phần bổ sung này giữ nguyên toàn bộ kết quả P6 (`22/12/2026`) phía trên. **Lưu ý:** `scope_c.pdf`, `scope_c.tex` và `Scope_C.pptx` vẫn phản ánh bản chụp `22/12/2026` (và `report_c_detailed.html` bản `20/12/2026`); cần kết xuất lại nếu nộp PDF/slide có tích hợp P3.

- **Tái lập P3 R2 ↔ R3 (`EXECUTED` / `VERIFIED` phạm vi kỹ thuật, không phải chứng nhận G2/G3):** Cả hai lượt hoàn tất `168/168` mô hình (4 block × 3 cặp seed chồng lấn `13→37, 37→101, 101→13` × 2 KG `WN18RR_7320`/`FACT_822` × 7 nhánh, 400 epoch, FP64 `d=64`, `edge_keyed`, commit `898a3994...`). Bản R3 chạy 3 worker (`p3_standalone_v2`) đạt `6,110 giờ` trong lô (**`2,515×`** R2 `15,365 giờ`) và `6,402 giờ` tổng (**`3,25×`** R2), `0` lỗi `stderr`, `0` dòng dở. Gói kiểm toán chính thức [p3_full168_r3_audit_20261225](../runs/p3_full168_r3_audit_20261225/manifest.json) (`MANIFEST_SHA256=5d9af182...08d9`) xác nhận **`168/168` trùng bit `E`, `R`, `loss_history`, `final_loss`, `schedule_sha256`, `binding_sha256`** (`max_abs=0.0`, `diffs=0`) và 28/29 `.npy` trong `.npz` trùng CRC32 (chỉ khác `created_at_utc.npy`).
- **Kết quả khoa học trên R2 = R3 (tái tính khớp `3,383e-13`):**
  - **H1 (WN18RR eval):** chưa đủ bằng chứng — `v1` toàn fit `−0,036135` (`[−0,042694, −0,029576]`, giảm gộp `27,86%`), `v2` 5-fold `−0,036148` (`[−0,042748, −0,029547]`, giảm gộp `27,79%`), cùng bậc `31,7% / 17,6% / 21,2%`, `p = 0,125` (4 block, 16 hoán vị dấu). **Không gộp R2 và R3 thành 8 block độc lập.**
  - **Simpson & quan hệ:** đổi thứ tự 2 đầu `4/4` block (`−0,007566 → +0,020393`), giảm đều `0/4`; khoảng cách quan hệ `L2` (`0,208390 → 0,204933` WN) và `1 − cos` (`0,398019 → 0,408697` WN) có hướng ngược nhau — phải báo tách bạch.
  - **H3–H5 (WN18RR eval):** `M_eval` / `V_eval` của `init` (`0,993969/0,993636`), `neg` (`0,020804/0,024463`), `batch` (`0,001652/0,002296`).
- **Kiểm toán mở & cổng trước W8:** Xem chi tiết `PROD-001`..`PROD-009` (trong `src/experiments/prod_m2_m3_m4.py` / `scripts/run_w8_locked.py`, **chưa chạy benchmark W8**), trạng thái `G2-R2` (`verify.py` PASS nhưng chưa phát/nộp 54 đơn vị), giới hạn `s412` (`dirty_state: true`, chỉ `RETAIN/ABSTAIN`) và các mục vệ sinh môi trường tại [POST_R3_SCIENTIFIC_AND_ENV_AUDIT_20261225.md](../docs/audit/POST_R3_SCIENTIFIC_AND_ENV_AUDIT_20261225.md) cùng [R3_REPRODUCIBILITY_REPORT.md](../R3_REPRODUCIBILITY_REPORT.md).
