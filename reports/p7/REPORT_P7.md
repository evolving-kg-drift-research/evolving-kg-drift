# Độ trôi biểu diễn và nhiễu huấn luyện lại trên đồ thị tri thức tiến hóa

**HUCE / MLOps+ / Báo cáo P7 v4 / 26.12.2026**

## Tóm tắt

Một thực thể có thể dịch chuyển trong không gian nhúng ngay cả khi đồ thị không đổi. Nghiên cứu ước lượng nhiễu học lại từ ba seed, căn chỉnh ngoài mẫu và kiểm tra khả năng tách thay đổi theo thời gian khỏi nhiễu trên đồ thị tin tức tích lũy.

Trong lượt W8 đã khóa, SED⁺ phát hiện 27,42% và 29,58% mục tiêu can thiệp. Hai kết quả đều dưới ngưỡng 50%. Phép đo chính chưa cho thấy liên hệ rõ với thứ hạng đáp án. Phần vượt nền có dấu liên hệ âm với mức RR, nhưng đối chứng giả trôi cũng cho kết quả tương tự.

Thí nghiệm Dev giảm báo sai khi nối lại cạnh nhưng trượt hiệu chuẩn khi chỉ tăng trưởng. Trong hỏi đáp đa bước, mô hình học lại có lợi thế về độ bao phủ. Bổ sung đặc trưng đường đi giúp xếp hạng trên đồ thị còn giữ nguyên đường truy vấn.

[PDF](report_p7.pdf) · [Slide](Defense_P7.pptx) · [Hỏi đáp](QA_P7.md) · [Demo](DEMO_P7.md) · [Manifest](submission_manifest.json)

## 01 / PHƯƠNG PHÁP · Độ trôi nào vượt quá nhiễu học lại?

**Khi cùng một đồ thị cho ra hai bộ vector khác nhau, khoảng cách giữa hai lần học chưa đủ để xác định thực thể nào đã thay đổi.**

### Thiết kế so sánh

Trên đồ thị tri thức (KG) xây từ tin tức, mỗi cạnh nối hai thực thể bằng một quan hệ có hướng. Với TransE, vector đầu cộng vector quan hệ xấp xỉ vector đuôi [1]. Nghiên cứu giữ nguyên TransE-L2, 64 chiều, 400 epoch và các seed 13, 37, 101. Câu hỏi là độ tin cậy của phép đo khi phải học lại mô hình.

Một phép quay hệ tọa độ có thể giữ nguyên khoảng cách giữa các vector. Theo cách tiếp cận căn chỉnh trực giao [2], mã `src/drift/crossfit.py` trừ tâm riêng trên tập khớp (fit), căn chỉnh ma trận holdout đã trừ tâm $B_c Q$ với $A_c$ rồi chuẩn hóa đơn vị khi tính centered cosine. Với hai vector đã chuẩn hóa đơn vị, $1 - \cos$ bằng đúng nửa khoảng cách Euclid bình phương. Mỗi lượt dùng bốn phần thực thể tồn tại ở cả hai mốc để khớp và đánh giá phần thứ năm. Bậc trước chuyển tiếp quyết định phân tầng. Kết quả QA và độ trôi không tham gia chọn neo.

### Từ vector đến điểm phát hiện

Với một thực thể e, δ là trung vị của ba khoảng cách 1 trừ cosine sau căn chỉnh giữa hai mốc cùng seed. Mỗi mốc có ba cặp seed khác nhau. Trung vị sáu khoảng cách cùng mốc cho một giá trị nền của mỗi thực thể. Khi chấm e, loại e khỏi nhóm bậc tham chiếu, gộp nhóm kề nếu cần để còn ít nhất 50 thực thể.

$$
r_e=\delta_{\mathrm{time},e}-m_{-e},\qquad \mathrm{SED}^{+}_e=\frac{\max(0,r_e)}{1{,}4826\,\mathrm{MAD}_{-e}+10^{-4}}
$$

m là trung vị nhóm sau loại đích. MAD là trung vị độ lệch tuyệt đối quanh m. Phần vượt nền r giữ dấu và đơn vị khoảng cách. SED⁺ chỉ giữ phần dương rồi chuẩn hóa. Ngưỡng phát hiện là 2; khi mẫu hợp lệ (đủ hỗ trợ và MAD đạt ngưỡng tối thiểu), điều kiện $\mathrm{SED}^{+}_e \ge 2$ tương đương $\delta_{\mathrm{time},e} \ge m_{-e} + 2(1{,}4826\,\mathrm{MAD}_{-e} + 0{,}0001)$. Điểm 0 có nghĩa δ không vượt m, kể cả khi vector đã dịch chuyển.

### Ba nguồn bằng chứng

W8 là lượt khóa trên 10 ảnh chụp dữ liệu s418 từ ngày 15/04/2025 đến 30/08/2026. E3 dùng đồ thị ngoài có tăng trưởng mô phỏng. Thí điểm 128 khối sau W8 dùng lại các mốc Dev với mô phỏng mới. Hai nghiên cứu Dev giúp khảo sát giới hạn của phép đo và giữ nguyên quyết định trên W8.

> Giao thức v1, AMEND-2026-013 và AMEND-2026-014. Xem phụ lục C để truy nguyên bảng số liệu.

## 01 / ĐỘ NHẠY THEO BẬC · SED⁺ bỏ sót phần lớn mục tiêu ở bậc thấp

**Trong hai đối chứng dương, độ nhạy gộp chỉ đạt 27,42% và 29,58%. Cả hai đều dưới mức tối thiểu 50% nên G3 FAIL.**

### Đối chứng dương của lượt khóa W8

Ở hai chuyển tiếp kết thúc tại T06 và T10, bộ kiểm tra chọn xấp xỉ 10% thực thể tồn tại ở cả hai mốc và nối lại cạnh. Tỷ lệ phát hiện đúng (TPR) tính trên các mục tiêu. Tỷ lệ báo sai (FPR) chính tính trên các nút ngoài mục tiêu không chạm cạnh bị sửa. Cột cuối mở rộng mẫu số cho cả các đầu mút khác của cạnh bị sửa.

**Bảng 1. Số lượt báo trên số thực thể của từng nhóm khi SED⁺ ≥ 2**

| Đích | Bậc | TPR | FPR không chạm | Mọi nút ngoài đích |
| --- | ---: | ---: | ---: | ---: |
| T06 | 0–2 | 38/213 (17,84%) | 8/1.369 (0,58%) | 223/1.958 (11,39%) |
| T06 | ≥3 | 30/35 (85,71%) | 16/125 (12,80%) | 61/271 (22,51%) |
| T06 | Gộp | 68/248 (27,42%) | 24/1.494 (1,61%) | 284/2.229 (12,74%) |
| T10 | 0–2 | 79/366 (21,58%) | 28/2.506 (1,12%) | 422/3.349 (12,60%) |
| T10 | ≥3 | 47/60 (78,33%) | 52/253 (20,55%) | 113/481 (23,49%) |
| T10 | Gộp | 126/426 (29,58%) | 80/2.759 (2,90%) | 535/3.830 (13,97%) |

### Vì sao kết quả gộp thấp?

Có 213/248 và 366/426 mục tiêu ở bậc 0–2. Nhóm này chiếm gần 86% ở cả hai mốc, nên độ nhạy thấp của nhóm chi phối trung bình gộp. Nhóm bậc ≥3 đạt độ nhạy cao hơn nhưng FPR trên nút không chạm lên tới 12,80% và 20,55%, vượt mức 10% dùng làm đối chiếu.

Trên dữ liệu gốc, trung vị nhiễu nhóm 0–2 gấp 4,66 và 4,98 lần nhóm ≥6 tại hai chuyển tiếp. Nhóm ≥6 hẹp hơn nhóm ≥3 trong bảng. Điều này phù hợp với giả thuyết nhiễu lớn che khuất can thiệp, song chưa tách riêng được ảnh hưởng của số cạnh thay đổi.

### Đối chứng âm cùng mốc trên đủ 9 chuyển tiếp

Phép kiểm dưới đây đo tỷ lệ `pseudo_drift_sym_sed ≥ 2` trên **đối chứng âm** (cùng ảnh chụp, khác seed) ở cả 9 chuyển tiếp của `m2_entity_drift.parquet`. Đây là **đối chứng âm**, tách biệt với FPR của đối chứng dương ở Bảng 1; không áp đặt ngưỡng FPR của đối chứng dương lên chỉ số này.

**Bảng 1b. Tỷ lệ báo giả trôi (pseudo_drift_sym_sed ≥ 2) trên 9 chuyển tiếp**

| Chuyển tiếp | Báo giả trôi | Thực thể | Tỷ lệ |
| --- | ---: | ---: | ---: |
| T01 → T02 | 57 | 494 | 11,54% |
| T02 → T03 | 22 | 1.016 | 2,17% |
| T03 → T04 | 20 | 1.490 | 1,34% |
| T04 → T05 | 18 | 1.975 | 0,91% |
| T05 → T06 | 22 | 2.477 | 0,89% |
| T06 → T07 | 53 | 2.932 | 1,81% |
| T07 → T08 | 54 | 3.357 | 1,61% |
| T08 → T09 | 95 | 3.790 | 2,51% |
| T09 → T10 | 117 | 4.256 | 2,75% |
| Gộp 9 chuyển tiếp | 458 | 21.787 | 2,10% |

Cực đại đối chứng âm xuất hiện tại T01 → T02 (57/494 = 11,54%), cao rõ rệt so với tám chuyển tiếp còn lại (0,89%–2,75%). Cơ chế khiến T01 → T02 khác biệt **chưa được kiểm định** trong lượt khóa W8 và cần ghi nhận như giới hạn đo lường riêng.

> W8, mục m2_positive_control_by_transition và m2_entity_drift.parquet. Cả 9 chuyển tiếp có đủ 5 phần căn chỉnh hợp lệ cho từng phép so sánh. Điều đó chỉ xác nhận bước căn chỉnh.

## 01 / ĐỐI CHỨNG NGOÀI · Nhiễu theo bậc còn phụ thuộc đồ thị

**FACT và RELATION có nhiễu giảm dần theo bậc trong cả 16 khối. WN18RR không có khối nào giữ trọn thứ tự này.**

### Kiểm tra khả năng khái quát

E3 dùng 864 lượt học trên ba đồ thị ngoài, mỗi đồ thị có 16 khối. Các nhánh tăng trưởng bổ sung riêng 10% nút và cạnh bằng cách lấy mẫu ngẫu nhiên hoặc theo bậc. Đây là các thay đổi do mô phỏng. Trên bộ Dev tin tức nội bộ, cả 48 khối học lại có nhiễu giảm dần theo bậc.

**Bảng 2. Khoảng cách cosine trung bình khi học lại cùng KG**

| Đồ thị | Bậc 0–2 | Bậc 3–5 | Bậc ≥6 | Khối giảm dần |
| --- | ---: | ---: | ---: | ---: |
| WN18RR | 0,37942 | 0,40453 | 0,39525 | 0/16 |
| FACT S1 | 0,11808 | 0,01462 | 0,00992 | 16/16 |
| RELATION S1 | 0,09218 | 0,00675 | 0,00160 | 16/16 |

Trên WN18RR, phân tích hậu nghiệm tách thực thể có số cạnh bằng số láng giềng phân biệt ($d = u$) và thực thể có láng giềng lặp ($d > u$); toàn bộ gộp giảm nghiêm ngặt 0/16 khối, trong khi mỗi tầng $d = u$ và $d > u$ đều giảm 16/16 khối. Khoảng cách δ học lại bậc ≥6 trên WN18RR cao gấp 246,63 lần RELATION S1 (0,39524891 so với 0,00160258). Thành phần nhóm bậc có thể làm đảo thứ tự khi gộp.

### Học lại, tăng trưởng và lan truyền xa trên E3

**Bảng 3. Tỷ lệ báo trên toàn bộ thực thể, trung bình đều 16 khối**

| Đồ thị | Học lại Q95 | Học lại SED⁺ | Ngẫu nhiên Q95 | Theo bậc Q95 |
| --- | ---: | ---: | ---: | ---: |
| WN18RR | 5,44% | 0,24% | 5,71% | 6,41% |
| FACT S1 | 5,14% | 30,45% | 5,86% | 6,01% |
| RELATION S1 | 5,08% | 20,72% | 16,60% | 15,33% |

Hai cột đầu đối chiếu cờ δ > Q95 của nền tham chiếu với ngưỡng SED⁺ ≥ 2. Khi chỉ học lại (retrain, tách biệt với tăng trưởng), Q95 giữ tỷ lệ quanh 5% (WN18RR 5,4402%, FACT 5,1441%, RELATION 5,0797%) còn SED⁺ dao động mạnh (0,2393%, 30,4545%, 20,7190%). Khi tăng trưởng, Q95 trên RELATION vượt 15% ở cả hai nhánh. Quy tắc dựa trên MAD không bảo đảm cùng phân vị ở các phân phối khác nhau.

**Bảng 3b. Lan truyền xa (δ > Q95) và số đích phát hiện trên 192 lượt mỗi nhánh E3**

| KG / nhánh | Xa chung | Xa khác | SED⁺ ≥ 2 | δ > Q95 | TPR@5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| WN18RR random | 5,964% | 1,313% | 18/192 | 82/192 | 86/192 |
| WN18RR degree | 6,888% | 2,312% | 48/192 | 111/192 | 102/192 |
| FACT S1 random | 4,349% | 11,334% | 192/192 | 155/192 | 116/192 |
| FACT S1 degree | 4,562% | 11,869% | 190/192 | 137/192 | 105/192 |
| RELATION S1 random | 25,322% | 21,563% | 192/192 | 164/192 | 148/192 |
| RELATION S1 degree | 20,622% | 22,119% | 192/192 | 160/192 | 149/192 |

Hai cột xa báo trung bình đều 16 tỷ lệ theo khối (`propagation.shared_relation_far` và `far_isolated`, nằm ngoài 2 bước trên KG gốc, cờ δ > Q95). Chênh lệch giữa hai tỷ lệ xa chung và xa khác đổi dấu theo KG và nhánh (WN18RR dương, FACT âm, RELATION đổi dấu giữa random và degree) nên không suy cơ chế hay ý nghĩa thống kê. Ở nhánh đích, WN18RR random chỉ đạt 18/192 = 9,375% với SED⁺ ≥ 2 nhưng tăng lên 82/192 (δ > Q95) và 86/192 (TPR@5). TPR@5 dùng SED⁺ lớn hơn phân vị âm trong chính khối IV sau khi loại `direct_target` và `direct_head`; FPR thực ≤5% do hòa và chỉ có tính mô tả cùng mẫu.

### Kết quả theo tiêu chí đã đăng ký

Trong 57 ô chính gồm hiệu chuẩn, độ nhạy và diện tích dưới đường cong ROC, 48 đạt, 4 trượt rõ và 5 chưa kết luận. FACT đạt 19/19, WN18RR đạt 16/19 và RELATION đạt 13/19. Bốn ô trượt đều thuộc hiệu chuẩn tăng trưởng của RELATION ở bậc 3–5 và ≥6. Một thứ hạng tốt vẫn có thể đi kèm quá nhiều cảnh báo.

> E3 theo giao thức riêng (rows.json bucket = −1, summary.json, M2-EXT-E3-20261222.md:114–136, REPORT_C.md:105–111,184–188). Ở Dev nội bộ, B1 từng trượt rõ 7/36 ô hiệu chuẩn. Kết quả ngoài không thay thế G3.

## 02 / W8 VÀ H1 · Điểm trôi liên hệ thế nào với thứ hạng?

**H1 chưa đủ bằng chứng về liên hệ giữa SED⁺ và mức nghịch đảo thứ hạng của mô hình học lại. Phần vượt nền có dấu cho kết quả khác.**

### Đơn vị phân tích

Mỗi dòng ứng với một truy vấn đường đi và một chuyển tiếp. RR là nghịch đảo thứ hạng của đáp án, lấy trung vị qua ba seed trước khi tổng hợp. H1 dùng truy vấn lặp, đủ thực thể hỗ trợ và nằm trong từ vựng ở đích. Biến giải thích chính là trung vị SED⁺ trên các thực thể phân biệt dọc đường đi.

$$
\mathrm{RR}^{B}_{qt}=\alpha_q+\lambda_t+\beta\,\mathrm{median}_{e\in S_q}\left(\mathrm{SED}^{+}_{et}\right)+\varepsilon_{qt}
$$

Hiệu ứng cố định truy vấn hấp thụ khác biệt bất biến giữa các truy vấn. Hiệu ứng chuyển tiếp hấp thụ dịch chuyển chung theo mốc. Biến phụ thuộc là mức RR của B. Sai số chuẩn (SE) phân cụm theo 9 chuyển tiếp. Kiểm định wild cluster bootstrap (WCB) dùng giả thuyết hệ số bằng 0, trọng số Webb sáu điểm, 9.999 lượt và seed 101.

**Bảng 4. Kết quả trong manifest W8, cùng mẫu truy vấn lặp**

| Biến hoặc mẫu | Dòng | ID | Hệ số | SE | p WCB |
| --- | ---: | ---: | ---: | ---: | ---: |
| SED⁺ chính | 56.462 | 16.153 | +0,01445 | 0,03008 | 0,6599 |
| Giả trôi SED⁺ | 56.462 | 16.153 | +0,01421 | 0,01865 | 0,4232 |
| r có dấu | 56.462 | 16.153 | −0,43692 | 0,10171 | 0,0064 |

**Bảng 5. Mức biến thiên trước khi khử hiệu ứng cố định**

| Tổng hợp | Dòng bằng 0 | Tỷ lệ | ID biến thiên | Tỷ lệ ID |
| --- | ---: | ---: | ---: | ---: |
| SED⁺ trung vị | 52.589 | 93,14% | 1.964 | 12,16% |
| SED⁺ trung bình | 39.870 | 70,61% | 6.775 | 41,94% |
| SED⁺ cực đại | 39.870 | 70,61% | 6.775 | 41,94% |
| r trung vị | 0 | 0,00% | 16.153 | 100,00% |

### Thông tin mất đi khi cắt phần âm

Chỉ 12,16% ID có trung vị SED⁺ thay đổi theo thời gian. Trung bình và cực đại tăng tỷ lệ này lên 41,94%, nhưng vẫn cho p = 0,4979 và 0,4715. Việc lấy trung vị chưa giải thích được toàn bộ kết quả H1. Hồi quy dùng điểm liên tục, không chọn mẫu bằng ngưỡng phát hiện 2.

Hệ số của r mang đơn vị khoảng cách gốc. So với SED⁺, cách tính r đồng thời giữ phần âm và bỏ chuẩn hóa theo MAD. Không thể suy ra tác dụng riêng của từng thay đổi từ chênh lệch hai hệ số.

> W8, mục m4_summary. Dòng r thuộc phân tích độ nhạy. Phụ lục A chứa đủ 13 nhánh.

## 02 / ĐỐI CHỨNG HẬU NGHIỆM · Giả trôi có dấu cũng liên hệ âm với RR

**Tính ổn định qua các mẫu con chưa đủ để quy liên hệ âm cho độ trôi theo thời gian.**

### Cách tạo đối chứng có dấu

Gọi ν(a) và ν(b) là trung vị ba khoảng cách khác seed tại từng mốc. Gọi ν(6) là trung vị của cả sáu khoảng cách, M là phép lấy trung vị trên nhóm bậc đã loại e. Mọi khoảng cách dùng cùng quy tắc căn chỉnh ngoài mẫu.

$$
\begin{aligned}r(e)&=\delta_{\mathrm{time}}(e)-M_{-e}(\nu_6),\\ r_{\mathrm{pseudo}}(e)&=\frac{\nu_a(e)+\nu_b(e)}{2}-\frac{M_{-e}(\nu_a)+M_{-e}(\nu_b)}{2}.\end{aligned}
$$

Đối chứng lấy trung bình hai chiều của phần vượt nền từ các cặp cùng snapshot. Hai biểu thức cùng phụ thuộc nhóm tham chiếu. Trung vị sáu cặp nhìn chung khác trung bình hai trung vị. Đại số không buộc r và giả trôi cùng dấu hay ấn định tương quan giữa chúng.

**Bảng 6. Bước A sau W8, ba mô hình bổ sung với p danh nghĩa**

| Biến hoặc mẫu | Dòng | ID | Hệ số | SE | p WCB |
| --- | ---: | ---: | ---: | ---: | ---: |
| r và bậc đích | 56.462 | 16.153 | −0,42376 | 0,09972 | 0,0067 |
| Giả trôi có dấu | 56.462 | 16.153 | −0,51386 | 0,15023 | 0,0065 |
| r trên Seen-at-T1 | 7.922 | 2.038 | −0,77567 | 0,16836 | 0,0169 |

**Bảng 7. Dòng đầu thuộc W8, hai dòng cuối thuộc bước A**

| Đại lượng | Giá trị |
| --- | ---: |
| Khoảng p của 12 nhánh còn lại | 0,2963 đến 0,8447 |
| Tương quan sau khi khử hai hiệu ứng | 0,7950 |
| Lượt bỏ một chuyển tiếp có hệ số âm | 9/9 |

Dòng đầu bảng 7 tóm tắt các nhánh W8 ngoài r. Hai dòng sau là chẩn đoán mới. Tương quan Pearson 0,7950 tính trên phần dư của hai trung vị cấp truy vấn sau khi khử cả hai hiệu ứng. Giả trôi có dấu cho p = 0,0065, gần p = 0,0064 của r. Hai giá trị p này không kiểm định sự bằng nhau của hai hệ số.

### Một cơ chế có thể kiểm tra tiếp

Ngay trong cùng nhóm bậc, những thực thể ít ràng buộc về cấu trúc có thể vừa kém ổn định qua seed vừa khó xếp hạng. Đây là giả thuyết hậu nghiệm. Biến kiểm soát chỉ lấy trung bình log(1 + bậc đích), chưa cô lập bậc đầu kỳ, chuyển nhóm hoặc cấu trúc láng giềng. Chưa có căn cứ diễn giải nhân quả.

> Đối chứng SED⁺ nằm trong W8. Đối chứng có dấu cấp truy vấn, kiểm soát bậc cho r, Seen-at-T1 cho r và 9 lượt bỏ chuyển tiếp đều thuộc bước A sau khóa.

## 03 / THĂM DÒ DEV SAU W8 · Đặt hai ngưỡng làm giảm báo sai đến đâu?

**QR-M3 giảm mạnh báo sai khi nối lại cạnh nhưng chỉ báo 0,04% trên đồ thị tăng trưởng thuần túy. Quy tắc này trượt yêu cầu hiệu chuẩn hai phía.**

### Thiết kế 128 khối

Thí điểm dùng T01 và T02 của Dev, hai họ tăng trưởng và hai bản lặp A/B. Tám tổ hợp có 16 khối mới mỗi tổ hợp. Mỗi khối dùng 22 đồ thị với ba seed, tổng 8.448 lượt học. Đồ thị đánh giá tách nguồn ngẫu nhiên khỏi hiệu chuẩn. Các mốc gốc đã từng được khảo sát. T01 Dev có 296 nút, khác T01 s418 có 494 nút.

Bốn quy tắc dùng chung trọng số B1. QR-M0 dùng SED⁺ ≥ 2. QR-M1 dùng Q95 thực nghiệm loại đích. QR-M2 dùng hồi quy phân vị 95% theo bậc trên nền chỉ tăng trưởng, với ngưỡng q(0). QR-M3 lấy giá trị lớn hơn giữa q(0) và ngưỡng học từ nút không chạm dưới can thiệp mạnh. Tiền tố QR phân biệt các quy tắc với mô-đun kiểm toán M3 của W8.

**Bảng 8. Kết quả toàn mẫu theo chế độ và cách chấm**

| Quy tắc | Nối TPR | Nối FPR | Tăng trưởng | Đổi TPR | Đổi FPR |
| --- | ---: | ---: | ---: | ---: | ---: |
| QR-M0 | 99,41% | 46,89% | 4,31% | 87,24% | 11,82% |
| QR-M1 | 99,47% | 49,79% | 5,59% | 89,84% | 13,39% |
| QR-M2 | 99,47% | 50,87% | 5,81% | 87,76% | 13,91% |
| QR-M3 | 98,96% | 5,80% | 0,04% | 71,81% | 2,34% |

Phép nối lại cạnh thay đầu đối diện của các cạnh liên quan đến mục tiêu. Đổi đuôi hoán đổi trong cùng quan hệ ở liều danh nghĩa 50%. Tăng trưởng thuần túy không có mục tiêu can thiệp nên chỉ báo tỷ lệ vượt ngưỡng. FPR ở hai nhánh dương dùng các nút không chạm.

**Bảng 9. Chênh lệch ghép cặp, đơn vị điểm phần trăm**

| QR-M3 trừ QR-M2 | Độ nhạy | FPR |
| --- | ---: | ---: |
| Nối lại cạnh | −0,51 | −45,08 |
| Đổi đuôi 50% | −15,95 | −11,57 |

**Bảng 9b. QR-M0 ghép cặp trên cùng 38.877 lượt thực thể–khối không chạm (`masks[6] == 0`)**

| Chế độ QR-M0 (nút không chạm) | TB 128 khối | Lượt nút–khối | Số khối tăng |
| --- | ---: | ---: | ---: |
| Tăng trưởng thuần túy | 4,24574% | 38.877 | — |
| Nối lại cạnh (không chạm) | 46,89040% | 38.877 | — |
| Chênh lệch (nối lại − tăng trưởng) | +42,64466 đpt | 38.877 | 128/128 |

Bảng 9b tính trung bình đều qua 128 khối từ `outputs/sedqr_dev128_20261225_v1_scores/*.npz` đã ghim SHA-256 trong `reports/sedqr_dev128_20261225_v1/manifest.json`. Đây là so sánh **tăng trưởng thuần túy** (không phải retrain) với **nối lại cạnh** trên cùng tập nút không chạm (không chia gộp, không lấy growth toàn nút từ `blocks.csv`, và không gọi mọi cảnh báo là báo giả).

> AMEND-2026-014. Chênh lệch tính từ các tỷ lệ chưa làm tròn. Cả bốn phương án chỉ dùng trên Dev. QR-M0 không tái hiện lượt khóa W8.

## 03 / ĐỘ BẤT ĐỊNH TRÊN DEV · Can thiệp nhẹ làm lộ giới hạn độ nhạy

**Khi đổi đuôi ở bậc 2, khoảng tin cậy của QR-M3 trải từ 43,74% đến 61,58%. Dữ liệu chưa phân biệt được độ nhạy thật nằm phía nào của mức 50%.**

**Bảng 10. Khoảng tin cậy 95% theo khối của QR-M3**

| QR-M3 | Ước lượng | CI 95% | Khối có mẫu |
| --- | ---: | ---: | ---: |
| Nối cạnh, độ nhạy | 98,96% | 98,67% đến 99,23% | 128 |
| Nối cạnh, báo sai | 5,80% | 5,19% đến 6,46% | 128 |
| Tăng trưởng, tỷ lệ báo | 0,04% | 0,01% đến 0,08% | 128 |
| Đổi đuôi, độ nhạy bậc 2 | 52,70% | 43,74% đến 61,58% | 89 |

### Một quy tắc, ba kết quả

Khi nối lại cạnh, cả 8/8 tổ hợp đạt đồng thời cận dưới TPR ≥50% và cận trên FPR ≤10% ở nhóm 0–2 và toàn bộ. Cận trên FPR toàn bộ sát nhất là 9,96%. Các khoảng tin cậy riêng lẻ không bảo đảm mức bao phủ đồng thời 95% cho mọi tổ hợp.

Khi chỉ tăng trưởng, tiêu chí yêu cầu cả khoảng nằm trong dải 2–9%. Trong 24 ô theo bậc và tổ hợp, không ô nào đạt, 4 ô trượt rõ dưới mức tối thiểu và 20 ô chưa kết luận. Một quy tắc hầu như im lặng trên đối chứng âm có thể quá bảo thủ khi cần phát hiện thay đổi nhẹ.

Khi đổi đuôi 50%, độ nhạy chung giảm từ 87,76% xuống 71,81%. Với thực thể bậc 1, thay một cạnh là thay toàn bộ liên kết. Với bậc 2, cùng thao tác chỉ thay một nửa. Mốc 50% ở riêng bậc 2 là đối chiếu bổ sung, không phải tiêu chí quyết định độc lập đã khóa.

### Vì sao 77/137 khác 52,70%?

Chỉ 89 trong 128 khối có mục tiêu bậc 2. Chia tổng lượt phát hiện cho tổng lượt mục tiêu cho 56,20%, đặt trọng số cao hơn lên khối nhiều đích. Ước lượng đã đăng ký tính tỷ lệ trong khối có mẫu, lấy trung bình trong tổ hợp rồi chia đều cho tám tổ hợp. Khối trống không mang giá trị 0.

Các khoảng tổng hợp và chênh lệch dùng 19.999 lần lấy mẫu lại nguyên khối trong từng tổ hợp, seed 25012026. So sánh QR-M3 với QR-M2 ghép theo khối. Bản tổng hợp đọc khoảng đã lưu và không chọn lại ngưỡng theo kết quả.

> Nghiên cứu giới hạn ở hai mốc Dev. Chưa có căn cứ để triển khai QR-M3 trên s418 hoặc thay phán quyết G3.

## 04 / XẾP HẠNG TRUY VẤN · Lợi thế của học lại phụ thuộc tập ứng viên

**Mô hình đóng băng xếp hạng tốt hơn khi giới hạn ở các ứng viên đã biết. Mô hình học lại có lợi thế về độ bao phủ trên tập mở.**

### Hai phép so sánh của H2

A giữ trọng số T01. B học lại tại mốc đích. Một dòng thuộc Seen-at-T1 nếu cả thực thể đầu và đáp án đều có ở T01. Phép so sánh chính xếp hạng cả hai mô hình trên giao của tập đích với T01. Phép so sánh phụ mở toàn bộ ứng viên ở mốc đích, trước bước lọc các đáp án đúng khác.

**Bảng 11. Quy mô s418 và tỷ lệ dòng có ít nhất một đầu ngoài T1**

| Thực thể T01 | Thực thể T10 | Tỷ số | Ngoài T1 | Tổng lượt cạnh | Bộ ba T10 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 494 | 4.686 | 9,49× | 86,49% | 27.409 | 4.978 |

**Bảng 12. RR trung bình trên từng quần thể của H2**

| Mẫu và ứng viên | Dòng | RR của A | RR của B | B − A | p WCB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Đã biết, giao T1 | 8.898 | 0,21818 | 0,16548 | −0,05270 | 0,0054 |
| Đã biết, mở | 8.898 | 0,21818 | 0,09774 | −0,12044 | — |
| Ngoài T1, mở | 56.946 | 0,00000 | 0,12249 | +0,12249 | — |
| Toàn bộ, mở | 65.844 | 0,02948 | 0,11914 | +0,08966 | 0,0006 |

Dòng đầu và cuối là hai phép kiểm đã khóa. Hai dòng giữa phân rã mô tả cùng tập mở. Ở 56.946 dòng ngoài T1, có 22.217 dòng chỉ thiếu thực thể đầu, 8.602 chỉ thiếu đáp án, 26.127 thiếu cả hai. A nhận RR bằng 0 ở toàn bộ nhóm này.

### Cùng danh sách, khác số đối thủ có điểm hữu hạn

**Bảng 13. Đổi từ giao T1 sang tập mở trên cùng 8.898 dòng**

| So sánh RR | Tăng | Giữ nguyên | Giảm |
| --- | ---: | ---: | ---: |
| A khi mở rộng | 0 | 8.898 | 0 |
| B khi mở rộng | 0 | 660 | 8.238 |

Tập giao giữ 494 ứng viên. Tập mở tăng từ 1.016 tại T02 lên 4.686 tại T10. A gán điểm −∞ cho ứng viên chưa có ở T01. Chúng không thể vượt đáp án đã biết. B có thể xếp các thực thể mới cao hơn đáp án, nên RR giảm ở 8.238 dòng. Đây là hệ quả của quy tắc chấm và tập cạnh tranh.

Trên tập mở, nhóm ngoài T1 đóng góp +0,10594 vào chênh lệch RR bình quân. Nhóm đã biết đóng góp −0,01628. Tổng bằng +0,08966. H2 không đo độ ổn định vector và chưa kiểm tra giả thuyết dung lượng mô hình.

### Chẩn đoán hậu nghiệm mô tả: thắng–hòa–thua trên Seen-at-T1

**Bảng 13b. Phân rã dấu của B − A trên 8.898 dòng Seen-at-T1 (chẩn đoán hậu nghiệm mô tả)**

| Nhóm (B − A, Seen-at-T1) | Số dòng | Tỷ lệ | ΔRR TB trong nhóm |
| --- | ---: | ---: | ---: |
| B tốt hơn A (B > A) | 4.930 | 55,41% | +0,08297 |
| A tốt hơn B (A > B) | 3.353 | 37,68% | −0,26185 |
| Hòa (B = A) | 615 | 6,91% | 0,00000 |
| Tổng hợp có trọng số | 8.898 | 100,00% | −0,05270 |

Dù B thắng trên 55,41% số dòng (4.930/8.898), mức tăng trung bình khi B thắng (+0,08297) nhỏ hơn nhiều so với mức giảm trung bình khi B thua (−0,26185). Mô hình A đạt RR = 1 trên 1.351 dòng (916 trong số đó có B < 1), so với 512 dòng của B (77 trong số đó có A < 1). Trung bình có trọng số khôi phục chính xác −0,052699. Đây là **chẩn đoán mô tả hậu nghiệm**, không phải estimand xác nhận đăng ký trước; kết luận chính H2 về **RR trung bình** không đổi.

> W8, bảng QA gồm 25.535 ID và 65.844 cặp truy vấn với chuyển tiếp. Các kiểm định H2 dùng chênh lệch ghép cặp theo dòng, phân cụm theo chuyển tiếp.

## 04 / ĐƯỜNG ĐI TRÊN KG TÍCH LŨY · Đặc trưng đường đi cải thiện thứ hạng

**Khi thêm đặc trưng cấu trúc vào B, RR trung bình tăng 0,07581. Cả chín chuyển tiếp đều có chênh lệch trung bình dương.**

### Truy vấn và mô hình C

Truy vấn xuất phát từ đường đi đơn ở đầu chuyển tiếp, dài hai hoặc ba bước. Bộ chọn giữ tối đa năm truy vấn cho mỗi đầu và độ dài theo thứ tự băm cố định. Đầu và đáp án phải tồn tại ở đích. Mẫu có 32.158 dòng hai bước và 33.686 dòng ba bước. Các thực thể hỗ trợ đều đủ điểm.

$$
s_C(c)=-\left\|e_h+\sum_k r_k-e_c\right\|_2+0{,}25\,\mathrm{PCRA}(h,c)
$$

Điểm nền B dùng tổng vector quan hệ, nên không phân biệt hai thứ tự của cùng tập quan hệ qua phép cộng. Thành phần PCRA duyệt theo hướng cạnh từ h qua đường đơn dài 2–3 bước, chia trọng số cho bậc ra và loại ứng viên có nối tắt trực tiếp. Điểm này không so chuỗi nhãn với câu hỏi. Mỗi ứng viên nhận tổng trọng số tối đa 1 trên tối đa 200 đường.

**Bảng 14. H3a trên toàn bộ mẫu đủ điều kiện của B**

| RR của B | RR của C | C − B | p WCB | Đường đi còn nguyên |
| --- | ---: | ---: | ---: | ---: |
| 0,11914 | 0,19495 | +0,07581 | 0,0001 | 65.844/65.844 |

**Bảng 15. Biến động RR của từng dòng sau khi cộng thưởng**

| So sánh RR | Tăng | Giữ nguyên | Giảm |
| --- | ---: | ---: | ---: |
| C so với B | 46.968 | 15.437 | 3.439 |

Ứng viên không có đường hợp lệ giữ điểm B. Khi không ứng viên hữu hạn nào có đường phù hợp, C trả đúng thứ hạng B. Tỷ lệ quay về B trong nhật ký xấp xỉ 0,01% sau làm tròn. Nhiều dòng giữ nguyên RR ngay cả khi hệ thống có cộng thưởng.

### Vì sao RR không bằng 1?

Cả 65.844 đường đi nguồn vẫn còn đủ bộ ba có hướng tại mốc đích. Tuy nhiên, nhiều ứng viên có thể cùng tiếp cận được từ một đầu. Phần thưởng không chỉ ra duy nhất đáp án và có thể không đảo được thứ tự ban đầu. Cần phân biệt hai thao tác khác nhau: (a) `path_answers()` trong `src/evaluation/n1_panel.py` lần theo đúng chuỗi quan hệ có hướng để **lọc các đáp án đúng khác** khi tính filtered RR; (b) phần thưởng PCRA duyệt đường đơn 2–3 bước từ h và **không khớp chuỗi nhãn quan hệ**.

**Bảng 15b. Cấu trúc đường đi, tổ hợp câu hỏi và đa đáp án trong H3a**

| Đại lượng cấu trúc H3a | Giá trị |
| --- | ---: |
| Dòng đường đi × chuyển tiếp | 65.844 |
| Tổ hợp (chuyển tiếp, đầu, chuỗi quan hệ) | 35.308 |
| Tổ hợp trên kèm đáp án phân biệt | 65.668 |
| Dòng trùng đích nhưng khác đường trung gian | 350 |
| Dòng có đúng 1 đáp án hợp lệ | 5.094 (7,74%) |
| Dòng có >1 đáp án hợp lệ | 60.750 (92,26%) |
| Số đáp án hợp lệ cực đại trên một dòng | 123 |
| Gold thuộc tập đáp án hợp lệ | 65.844/65.844 |
| Dòng có nối tắt trực tiếp mới tại đích (ΔRR C − B) | 53 (−0,09153) |

350 dòng thuộc 174 nhóm trùng `(chuyển tiếp, đầu, chuỗi quan hệ, gold)` nhưng khác đường đi trung gian. Ở 53 dòng phát sinh nối tắt trực tiếp mới giữa `head` và `gold` tại mốc đích, chênh lệch RR trung bình C − B là −0,09153 (43 dòng thuận h→gold đạt −0,11278; 10 dòng ngược gold→h đạt −0,00015). Đây là **chẩn đoán hậu nghiệm mô tả**, chưa khẳng định quan hệ nhân quả. H3a đo lợi ích xếp hạng lại trên KG tích lũy và chưa có baseline truy vấn quan hệ chính xác đăng ký độc lập.

> W8, H3a. Kết quả xếp hạng không cấp chứng nhận G4 hoặc G5. Mô-đun M3 ở đây tách biệt với QR-M3.

## 05 / DỮ LIỆU VÀ TÁI LẬP · Điều gì đã được kiểm chứng?

**G1 và W7 đạt yêu cầu kỹ thuật. G2 đã phân xử xong ở mức mô tả. G3 vẫn trượt độ nhạy trên lượt W8 duy nhất.**

### Thời gian và chất lượng trích xuất

Mỗi phiên bản sự kiện lưu riêng thời gian hiệu lực, thời điểm bằng chứng công khai và thời gian thu thập. Tại mỗi mốc cắt, chỉ dùng bằng chứng và ánh xạ thực thể đã sẵn có. Parquet là bản chuẩn. Stage 4.18 ghi nhận khớp với Neo4j. G1 PASS trên 10.783 FactVersion. Các trường hợp rút lại và thay thế chỉ có kiểm thử bằng dữ liệu dựng sẵn.

G2-R2 đóng 54/54 đơn vị, gồm 24 đồng thuận và 30 qua phân xử. Có 88/88 quyết định, không còn ca mở. Chứng chỉ PASS_WITH_DESCRIPTIVE_G2 ghi scientific_certified=false vì chưa có ngưỡng chứng nhận số. F1 thô 41,84% và F1 có trọng số 43,81% thuộc Pool A của owner_v1.

PX_01 là chủ dự án, không độc lập với lượt owner_v1. Nhóm ghi UNKNOWN_NOT_RECALLED cho thời điểm gửi hai gói AB và CDEF. Hai sai khác ngày URL GenK là CASE_074 và CASE_081. Nguồn s412 giữ dirty_state=true, s418 sạch. Mô-đun M3 kiểm tra mốc cắt và trả 507/507 RETAIN. Dữ liệu thật chỉ hỗ trợ RETAIN hoặc ABSTAIN nên chưa đánh giá được REPLACE và DECAY.

### Khóa thí nghiệm và tái lập kỹ thuật

W1 và W7 PASS. Hai lượt Dev W7 khớp byte ở cả hai bảng Parquet. Hai tag cục bộ v0.1-source-lock và protocol-v1-frozen cùng trỏ tới 3fed57b. Nhật ký W8 có một sự kiện mở ngày 25/12/2026. Quy tắc chọn truy vấn chính dùng giới hạn 5, khác giới hạn 1 của lượt Dev.

R2 và R3 khớp bit ở 168/168 bộ mảng E, R, loss_history và final_loss. Chỉ 0/168 cặp tệp .npz có SHA-256 giống nhau vì created_at_utc.npy khác. Thời gian trong lô cải thiện 2,515 lần. Cùng đồ thị, seed và lịch lấy mẫu nên vẫn chỉ có bốn khối. Tổng 35.310 lượt theo hồ sơ A1, B1, ROLE48, E3, R2/R3 và Dev128 phản ánh khối lượng tính toán.

> P3-08 còn mở. P35B-NUM-01 ghi flags_changed=0 và reps_changed=1. Xem phạm vi kiểm chứng và giới hạn số học ở phụ lục C.

## THẢO LUẬN · Cấu trúc nhóm tham chiếu, hiệu chuẩn và định vị thay đổi

**Đọc đồng thời W8, E3 và Dev128 cho thấy ba mắt xích gắn chặt: cấu trúc nhóm tham chiếu, đánh đổi hiệu chuẩn–độ nhạy, và ranh giới giữa phát hiện dịch chuyển với định vị thay đổi.**

### 1. Cấu trúc nhóm tham chiếu: ontology khác với topology

Trên s418 (`parity_report.json` và 10 snapshot chuẩn), quy mô tăng từ T01 (494 nút, 501 cạnh, bậc TB 2,0283) lên T10 (4.686 nút, 4.978 cạnh, bậc TB 2,1246); lưu ý T02 có bậc TB thấp hơn T01 (1,9843) nên không dùng hai đầu làm cực trị min/max. Dù 8 nhãn và bản đồ quan hệ giữ nguyên qua cả 10 mốc, điều đó không chứng minh ontology bất biến về ngữ nghĩa. Tại T10, hai quan hệ `works_at` (1.722) và `developed_by` (1.518) đã chiếm 65,1% tổng số cạnh.

Các đặc trưng topology như lặp láng giềng (`d > u`), cardinality hay chia sẻ vector quan hệ có thể đồng thời tác động tới cả tử số lẫn mẫu số của SED⁺, nhưng chưa có bằng chứng nhân quả trực tiếp. Trên W8, tổng lượt đích bậc 0–2 của T06 và T10 là 579/674 = 85,91% (đây là cơ cấu mẫu, không phải TPR và không suy nhân quả). Trên E3, nghịch lý Simpson của WN18RR (toàn bộ 0/16 khối giảm, nhưng tách `d = u` và `d > u` mỗi nhóm giảm 16/16) và tỷ số bậc ≥6 WN18RR/RELATION = 246,63 lần cùng xác nhận rằng bậc thô chưa đủ định nghĩa một nhóm tham chiếu đồng nhất.

### 2. Hiệu chuẩn và độ nhạy: tách nền retrain khỏi can thiệp

Khi chỉ học lại cùng đồ thị trên E3, Q95 giữ quanh 5% (WN18RR 5,4402%, FACT 5,1441%, RELATION 5,0797%) trong khi SED⁺ dao động từ 0,2393% tới 30,4545%. Khi xét mục tiêu ở Bảng 3b, SED⁺ ≥ 2 chỉ bắt được 18/192 (9,375%) ở WN18RR random, nhưng tăng mạnh dưới δ > Q95 (82/192) và TPR@5 mô tả cùng mẫu (86/192). Độ nhạy thấp do đó phản ánh cả ngưỡng MAD thiếu ổn định phân vị lẫn nhiễu nền lớn; ngược lại, hạ ngưỡng để tăng độ nhạy dễ đẩy báo nền tăng cao trên đồ thị như FACT hay RELATION.

### 3. Phát hiện dịch chuyển so với định vị thay đổi

Một nút ngoài phạm vi sửa cạnh vẫn có thể dịch chuyển trong không gian nhúng toàn cục. Trên Dev128 ghép cặp (Bảng 9b), cùng ngưỡng QR-M0 và cùng 38.877 lượt nút–khối không chạm, tỷ lệ gắn cờ nhảy từ 4,24574% dưới tăng trưởng thuần túy lên 46,89040% dưới nối lại cạnh (+42,64466 đpt, tăng ở 128/128 khối). Trên E3 (Bảng 3b), chênh lệch giữa hai tỷ lệ lan truyền xa `shared_relation_far` và `far_isolated` đổi dấu giữa WN18RR, FACT và các nhánh RELATION. Do đó, gắn cờ dịch chuyển embedding khác về bản chất với định vị chính xác nút hay cạnh vừa bị chỉnh sửa trong đồ thị; không nên xem mọi cảnh báo ngoài đích là báo giả thuần túy, cũng chưa có bằng chứng nhân quả để quy toàn bộ cho một cơ chế đơn lẻ.

### Hướng nghiên cứu tiếp theo (Future Work)

Các thiết kế đối chứng tách biệt O0–O5 (tách nhiễu học lại, tăng trưởng cấu trúc, chia sẻ quan hệ và can thiệp có kiểm soát) cùng đặc trưng tiền chuyển tiếp như entropy phân bố quan hệ hoặc chỉ số lặp láng giềng chỉ thuộc hướng nghiên cứu tiếp theo (Future Work), không được dùng để diễn giải ngược hay thay thế phán quyết đã khóa của W8 (`G3 FAIL`, `H1` chưa kết luận, `QR-M3` chỉ Dev, hai mục C1 còn mở).

> Tổng hợp đối chiếu từ E3 (Bảng 2, 3, 3b), Dev128 (Bảng 8–10, 9b), s418 (10 snapshot) và W8 (Bảng 1, 1b).

## KẾT LUẬN · Độ ổn định của một hệ số chưa đủ để xác định nguồn biến thiên

**Kiểm định đối chứng cho phép đặt câu hỏi trực tiếp. Liệu tín hiệu vẫn xuất hiện khi chỉ so các seed học trên cùng một đồ thị?**

### Giới hạn đo lường

Các phép đo nhạy với cả bậc và cấu trúc KG. W8 phát hiện ít hơn ba trên mười mục tiêu ở cả hai can thiệp. Các thực thể bậc thấp chiếm đa số mục tiêu. Nhóm bậc cao hơn có độ nhạy tốt hơn song báo sai nhiều hơn. Q95 gần 5% khi học lại trên ba KG ngoài nhưng vượt 15% khi RELATION tăng trưởng.

### Kết quả trung tâm về phần vượt nền

Phân tích độ nhạy sử dụng phần vượt nền có dấu cho thấy liên hệ âm với mức RR, duy trì sau khi kiểm soát bậc đích và khi lần lượt loại từng chuyển tiếp. Tuy nhiên, đối chứng giả trôi có dấu cũng cho liên hệ âm tương tự, đồng thời hai đại lượng có tương quan cao sau khi khử hiệu ứng cố định. Kết quả này hạn chế khả năng quy kết liên hệ quan sát được cho riêng sự tiến hóa của đồ thị và nhấn mạnh vai trò của việc phân biệt drift thực với nhiễu huấn luyện lại.

### Hệ quả khi triển khai

QR-M3 có thể giảm đáng kể báo sai khi nối lại nhiều cạnh. Mức giảm độ nhạy ở liều nhẹ hơn và thất bại trên nền tăng trưởng cho thấy cần đánh giá theo loại thay đổi trước khi chọn ngưỡng cho nghiên cứu tiếp theo. Không thay phép đo đã khóa bằng ứng viên này.

Trong QA, cần công bố tập ứng viên trước khi so sánh đóng băng với học lại. Phần thưởng đường đi có giá trị trên đồ thị tích lũy. Phép thử tiếp theo có thể so trực tiếp với truy vấn chính xác theo quan hệ và khảo sát đường bị che trong một thiết kế mới, tách khỏi dữ liệu W8.

### Giới hạn suy rộng

Chỉ có chín cụm chuyển tiếp, một kiến trúc và hai đối chứng dương trong lượt khóa. Chất lượng trích xuất còn hạn chế. Khớp byte giúp truy nguyên kết quả, song chưa giải quyết được bất định của phép đo hoặc tính đại diện của KG tin tức. Kết luận âm của G3 và giới hạn H1 được giữ nguyên.

> Phụ lục A trình bày toàn bộ nhánh độ nhạy. Phụ lục B kiểm tra độ ổn định của r. Phụ lục C ghi nguồn và cách đối chiếu.

## PHỤ LỤC A / KẾT QUẢ KHÓA · Toàn bộ 13 nhánh độ nhạy H1

**Trong 13 nhánh lưu trong manifest W8, chỉ r có p danh nghĩa dưới 0,05. Không nhánh nào thay thế biến giải thích chính.**

**Bảng A1. Hệ số của biến đang xét trên mức RR, cụm theo 9 chuyển tiếp**

| Biến hoặc mẫu | Dòng | ID | Hệ số | SE | p WCB |
| --- | ---: | ---: | ---: | ---: | ---: |
| sed_plus_mean | 56.462 | 16.153 | −0,00954 | 0,01318 | 0,4979 |
| sed_plus_max | 56.462 | 16.153 | −0,00323 | 0,00415 | 0,4715 |
| signed_excess_median | 56.462 | 16.153 | −0,43692 | 0,10171 | 0,0064 |
| sed_plus_knn_median | 56.462 | 16.153 | +0,03440 | 0,03342 | 0,3591 |
| sed_plus_matched_n3_median | 56.462 | 16.153 | +0,02116 | 0,03383 | 0,5653 |
| sed_plus_qn_median | 56.462 | 16.153 | +0,01077 | 0,02367 | 0,6709 |
| sed_plus_affine_median | 56.462 | 16.153 | +0,01227 | 0,03453 | 0,7246 |
| sed_plus_l2_median | 56.462 | 16.153 | +0,03118 | 0,05024 | 0,5809 |
| control_log_degree | 56.462 | 16.153 | +0,01043 | 0,03057 | 0,7509 |
| deg_ge_3_S3 | 6.780 | 2.110 | +0,00320 | 0,01823 | 0,8447 |
| hop2_only | 29.186 | 7.636 | +0,00696 | 0,03323 | 0,8420 |
| hop3_only | 27.276 | 8.517 | +0,03614 | 0,02878 | 0,2963 |
| seen_t1_outcome | 7.922 | 2.038 | −0,03434 | 0,03079 | 0,3386 |

### Cách đọc

Tên biến giữ nguyên theo manifest để tiện đối chiếu. Dòng control_log_degree báo hệ số SED⁺ sau khi thêm biến kiểm soát. Dòng deg_ge_3_S3 chỉ lấy truy vấn có bậc thấp nhất trong nhóm hỗ trợ từ 3 trở lên. Dòng seen_t1_outcome dùng RR của B trên tập giao T1. Các dòng hop2 và hop3 tách độ dài đường đi.

Các nhánh dùng những mẫu có phần giao lớn. Nếu xem cả 13 dòng như một họ kiểm định để tham khảo Bonferroni, 0,05/13 xấp xỉ 0,003846 và p hiệu chỉnh của r là 0,0832. Đây là phép đối chiếu hậu nghiệm. Không thay ngưỡng đã khóa hay kết luận rằng 12 hệ số còn lại bằng 0.

Khi lần lượt bỏ một chuyển tiếp khỏi H1 chính, hệ số SED⁺ thay đổi từ −0,00356 đến +0,03027. Phụ lục B dùng cùng cách bỏ mốc cho r trong một phân tích riêng sau khóa.

> Nguồn là H1_sensitivity và H1_LOTO trong manifest W8. ID là số truy vấn phân biệt, dòng là số cặp truy vấn và chuyển tiếp.

## PHỤ LỤC B / BƯỚC A · Độ ổn định của r khi bỏ từng chuyển tiếp

**Chín lần bỏ mốc đều giữ dấu âm. Các mẫu chồng lấn đáng kể nên không thể xem là chín lần xác nhận độc lập.**

**Bảng B1. Hồi quy mức RR theo r trung vị trên mẫu còn lại, mỗi lượt có 8 cụm**

| Bỏ chuyển tiếp | Dòng | ID | Hệ số | SE | p WCB |
| --- | ---: | ---: | ---: | ---: | ---: |
| T01 → T02 | 55.760 | 16.020 | −0,41742 | 0,10572 | 0,0142 |
| T02 → T03 | 54.193 | 15.729 | −0,44738 | 0,10648 | 0,0118 |
| T03 → T04 | 52.316 | 15.308 | −0,49528 | 0,08452 | 0,0037 |
| T04 → T05 | 50.718 | 15.140 | −0,36386 | 0,10223 | 0,0109 |
| T05 → T06 | 49.152 | 15.286 | −0,42723 | 0,13691 | 0,0117 |
| T06 → T07 | 46.802 | 15.071 | −0,44471 | 0,11112 | 0,0143 |
| T07 → T08 | 45.480 | 15.090 | −0,45713 | 0,11118 | 0,0200 |
| T08 → T09 | 41.693 | 12.637 | −0,48362 | 0,11308 | 0,0198 |
| T09 → T10 | 43.514 | 13.028 | −0,40475 | 0,11260 | 0,0227 |

### Quy tắc tái tính

Loại một chuyển tiếp, sau đó giữ lại ID có ít nhất hai quan sát trong phần còn lại. Vì thế số dòng còn lại phụ thuộc cả số dòng bị bỏ trực tiếp và số truy vấn mất tính lặp. Giữ nguyên hiệu ứng cố định, cách tính SE và cấu hình WCB của lượt khóa.

Các trường hợp kiểm soát bậc cho r, đối chứng có dấu và r trên Seen-at-T1 ở bảng 6 cùng với chín lượt ở đây tạo thành 12 chẩn đoán hậu nghiệm. Phép chiếu độc lập theo truy vấn rồi khử chỉ báo chuyển tiếp cho cùng kết quả trong dung sai số học của bước A.

### Điều chưa phân biệt được

Bỏ một mốc giúp nhận diện sự phụ thuộc vào một chuyển tiếp đơn lẻ. Thao tác này không phá vỡ thành phần nhiễu có thể tồn tại ở mọi mốc. Đối chứng có dấu ở bảng 6 trực tiếp kiểm tra giới hạn ấy. Chưa có kiểm định về sự tương đương giữa hai hệ số.

> Để tái tính, chạy trình kiểm tra P7 từ thư mục gốc theo hướng dẫn demo. Dữ liệu đầu vào là hai Parquet W8 và các kết quả đã lưu.

## PHỤ LỤC C / NGUỒN · Tài liệu và phạm vi đối chiếu

### Cơ sở phương pháp

[1] Bordes và cộng sự (2013). Translating Embeddings for Modeling Multi-relational Data. NeurIPS 26. Mô hình nền TransE.

[2] Hamilton, Leskovec và Jurafsky (2016). Diachronic Word Embeddings Reveal Statistical Laws of Semantic Change. ACL, P16-1141. Căn chỉnh trực giao giữa các không gian theo thời kỳ.

[3] Giao thức v1.0-frozen. AMEND-2026-013 mở lại M2, M3 giới hạn và M4 sau Scope C. AMEND-2026-014 chỉ cho phép thí điểm Dev. Hai quyết định thuộc các phạm vi khác nhau.

### Dữ liệu và phép kiểm

Bảng 1 và 4 đến 7, 11 đến 15, A1 và B1 dùng thư mục w8_locked_s418_20261225 trong outputs. Báo cáo W8-LOCKED-S418-20261225.md ghi 6 mã băm lịch sử. Bảng 2, 3 và 3b lấy từ analysis_e3 trong ext_20261221_v1 (đối chiếu M2-EXT-E3-20261222.md:114–136 và REPORT_C.md:105–111,184–188). Bảng 8 đến 10 lấy từ estimates.csv và paired.csv; Bảng 9b tính từ 128 tệp `.npz` đã ghim hash qua `reports/sedqr_dev128_20261225_v1/manifest.json`. Bản P7 v4 không dùng `diagnostics_20261222/blocks.json` và không phụ thuộc vào `outputs/ext_20261221_v1/diagnostics_20261222/manifest.json`.

**Lưu ý truy nguyên `REPORT_C.md` (`9f047fa4`).** Tệp `outputs/ext_20261221_v1/diagnostics_20261222/manifest.json` (ghi lúc 22/12/2026 05:18:00 +0700 trên commit `c67cf455`, `dirty_state=true`) liệt kê `reports\REPORT_C.md` = `9f047fa472416d8efd99525eb0d3774d0176080690507a3b3112e4c6f20270c9`. Hash này không khớp bất kỳ bản `reports/REPORT_C.md` nào trong lịch sử Git hoặc cây làm việc (cả LF lẫn CRLF: `c67cf455` = `c0b64955…`, `d2e13cdef` lúc 07:04:07 +0700 = `f0a6dc54…`, `42b9389c` = `6f9a83ea…`; `diagnostics_20261222/inputs.json` cũng không liệt kê `REPORT_C.md`), nên đây là bản thảo làm việc chưa commit và không còn truy xuất được từ nguồn hợp lệ của dự án. Nhóm giữ nguyên tệp lịch sử, không sửa hash hay dựng lại lịch sử. Bản `reports/REPORT_C.md` dùng trong P7 là bản đã commit `6f9a83ea…` (khớp `git.commit` `009bfa82…`). Nghịch lý Simpson trên WN18RR được tái tính độc lập từ `outputs/ext_20261221_v1/diagnostics_20261222/WN18RR.npy` (`a322776a…`) và đồ thị E1 (`outputs/ext_20261221_v1/e1`), khớp 6/6 chỉ tiêu (`all`: 0,37942 / 0,40453 / 0,39525, 0/16 khối giảm; `d = u`: 0,37273 / 0,25742 / 0,24247, 16/16; `d > u`: 0,57004 / 0,51092 / 0,43598, 16/16; tỷ trọng `d > u`: 3,39% / 58,03% / 78,95%).

Chứng chỉ G2-R2, báo cáo parity s418, audit.log của R3 và biên nhận CPU mở rộng P3.5b cung cấp bằng chứng quản trị. P3-08 còn mở về cách tổng hợp kết quả P3. Trên WN18RR, hai cách căn chỉnh toàn mẫu và năm phần cho mức giảm gộp 27,86% và 27,79%, p = 0,125. Đây là phép thử riêng của P3, khác H1 về QA ở W8.

P35B-NUM-01 ghi 473/15.728.640 điểm vượt dung sai, sai số lớn nhất khoảng 0,0000000209. Số cờ thay đổi bằng 0, số lần lặp thay đổi bằng 1. Lượt huấn luyện Dev128 có cây Git sạch, bước chấm ghi dirty_state=true sau khi ghi CSV. Giữ nguyên dấu vết này.

### Ma trận đối chiếu độ nhạy theo giao thức

`configs/protocol_v1.yaml` và `configs/statistics.yaml` cùng liệt kê 5 nhóm phân tích trong `statistics.sensitivity`. Kiểm tra toàn bộ `amendments/` và `decisions/` hiện có chưa tìm thấy văn bản miễn trừ hay ánh xạ chính thức cho `delta_RR_stable_subset` và `one_pre_specified_covariance`. Không tự chạy bổ sung phân tích hoặc tự giả định miễn trừ.

**Bảng C1. Đối chiếu 5 nhóm `statistics.sensitivity` giữa giao thức và manifest W8**

| Mục giao thức | Trạng thái | Bằng chứng | Ghi chú |
| --- | ---: | ---: | ---: |
| LOTO | EXECUTED | m4_summary.H1_LOTO (9/9 lượt bỏ mốc) | Đã chạy cho SED⁺ chính (W8) và r hậu nghiệm (Bảng B1) |
| delta_RR_stable_subset | NOT_FOUND | Chưa có trong prod_m2_m3_m4.py và H1_sensitivity | Khoảng trống quản trị còn mở; chưa thấy amendment miễn trừ |
| mean_max_query_drift | EXECUTED | m4_summary.H1_sensitivity.sed_plus_mean, sed_plus_max | p WCB lần lượt 0,4979 và 0,4715 (Bảng A1) |
| signed_raw_excess | EXECUTED | m4_summary.H1_sensitivity.signed_excess_median | Hệ số −0,43692, p WCB 0,0064 (Bảng 4, A1) |
| one_pre_specified_covariance | PARTIAL_UNCONFIRMED | m4_summary.H1_sensitivity.control_log_degree | Ánh xạ sang log(1 + bậc đích) nhưng chưa có amendment đăng ký chính thức (RV-06 nêu biến bất ổn nền) |

### Tái lập bộ nộp

Từ gốc kho, chạy python -B scripts/verify_p7_consistency.py. Tệp submission_manifest.json liệt kê đường dẫn và SHA-256 (chuẩn LF cho mọi tệp văn bản P7). Trình kiểm đối chiếu 18 tệp P6 (chấp nhận đúng cặp hash CRLF/LF đã xác thực của P6 mà không sửa tệp P6 lịch sử), 6 bằng chứng W7/W8, chuỗi nguồn chuẩn cố định gồm 67 đường dẫn (39 nguồn Git kiểm tra trực tiếp tại `git.commit` khai báo và 28 artifact cục bộ, bao gồm `M2-EXT-E3-20261222.md`, `PROVENANCE_ADDENDUM.json`, `n1_panel.py`, `blocks.csv`, 128 NPZ Dev128 qua manifest đã ghim và các manifest tạo nên 35.310 lượt: 894 + 8.640 + 16.128 + 864 + 168 + 168 + 8.448), kiểm tra Unicode PDF (0 ký tự Ethiopic) và đối chiếu 23 bảng (103 hàng dữ liệu). Xem DEMO_P7.md để kiểm từng phần.

> Phạm vi VERIFIED giới hạn ở dữ liệu đã lưu và các phép tính nêu trên. Không học lại mô hình, dựng lại mọi xếp hạng theo seed hoặc chạy lại cổng khoa học.

