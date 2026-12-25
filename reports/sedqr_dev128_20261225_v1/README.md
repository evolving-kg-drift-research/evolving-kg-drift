# SED⁺-QR hai phân bố · Nghiệm thu 128 khối Dev

**25/12/2026 · M2 · Đã chạy và kiểm tra artifact · Chưa chứng nhận G3**

[Tất cả 648 dòng kết quả, lọc theo tổ hợp](ket-qua.html) · [Ước lượng và CI](estimates.csv) · [So sánh ghép cặp](paired.csv) · [Từng khối](blocks.csv) · [Manifest](manifest.json)

## Kết luận

**M3 đạt mục tiêu chính của thí điểm.** Cả tám tổ hợp đều đạt đồng thời cận dưới độ nhạy ≥50% và cận trên FPR ≤10% ở bậc 0–2 và toàn bộ trong mô phỏng nối lại cạnh. Ở bậc thấp, độ nhạy là **98,86% [98,54–99,17]** và FPR **5,75% [5,11–6,43]**. Không có thực thể bậc 0. Khi xét riêng bậc 1 và 2, độ nhạy lần lượt là 98,79% và 99,38%.

**M3 không đạt đầy đủ điều kiện Dev.** Trong đồ thị chỉ tăng trưởng, M3 gần như không báo ở các nhóm bậc thấp và trung bình. Điều này vi phạm yêu cầu hiệu chuẩn hai phía 2–9%. Ở liều đổi đuôi 50%, độ nhạy bậc 2 giảm còn 52,70% [43,74–61,58]. Bằng chứng chưa đủ để khẳng định đạt 50% cho nhóm này khi can thiệp yếu hơn.

**Giữ M3 là ứng viên nghiên cứu.** Không thay SED⁺ đã khóa. W7 vẫn PASS. W8 đã kết thúc một lần, G3 vẫn FAIL. Không dùng kết quả ở đây để hiệu chỉnh hồi tố, chứng minh độ trôi ngữ nghĩa tự nhiên hoặc suy ra tác động lên QA.

## 1. Phạm vi và quy tắc

[AMEND-2026-014](../../amendments/AMEND-2026-014.yaml) · [Thiết kế đã cố định](../../research_notes/SED-QR-Dev-v1/plan.json) · [Ghi chú tái lập](../../research_notes/SED-QR-Dev-v1/README.md) · [D6–D10](../../research_notes/M2-B5-20261213/D6-D10.md)

T01 biểu thị T01→T02, T02 biểu thị T02→T03. Mỗi chuyển tiếp có hai họ tăng trưởng random và degree, mỗi họ có hai replica A/B, mỗi tổ hợp có 16 khối mới. Chỉ dùng KG đầu và số gia nút, cạnh theo quan hệ trên bộ Dev lịch sử. Các snapshot đã từng được nghiên cứu. Khối mô phỏng mới không làm các snapshot trở thành dữ liệu chưa tiếp xúc.

Mỗi khối có sáu bộ ba hiệu chuẩn độc lập và bốn đồ thị đánh giá tách miền ngẫu nhiên với hiệu chuẩn. Mỗi đồ thị dùng TransE-L2 64 chiều, 400 epoch, ba seed 13/37/101. Tổng 128 × 22 × 3 = **8.448** lượt. Bốn cách chấm cùng dùng trọng số B1, khoảng cách trung vị sau Procrustes căn tâm ngoài mẫu năm phần và bậc trước chuyển tiếp.

| Cách đo | Quy tắc báo |
|---|---|
| M0 | SED⁺ trên nền B1 ≥ 2 |
| M1 | δ vượt phân vị thực nghiệm 95% của B1 sau khi loại ID đích |
| M2 | δ vượt QR95 theo bậc của đồ thị chỉ tăng trưởng, ký hiệu q₀ |
| M3 | δ vượt max(q₀, qᵤ), với qᵤ học từ nút không chạm trong mô phỏng hiệu chuẩn có nối lại cạnh |

QR loại toàn bộ quan sát của phần ID đang dự báo, chỉ dùng bậc ban đầu làm đặc trưng. Quy tắc M3 tương đương điểm [δ − m]₊ / [max(q₀, qᵤ) − m] > 1 khi mẫu số dương, với m là trung vị nền B1 sau loại ID. Nhãn can thiệp đánh giá chỉ dùng tính chỉ số. Cả bốn phương pháp có cùng mẫu. Không coi M0 là bản chạy lại W8.

Trong mô phỏng nối lại cạnh, chọn 10% ID cũ và đổi đầu đối diện của mọi cạnh liên quan, giữ ánh xạ ID. Trong đổi đuôi, chọn các đuôi đủ điều kiện để hoán đổi cùng quan hệ, giữ bậc, làm tròn liều 50% lên số cạnh nguyên. Độ nhạy tính trên mục tiêu. FPR dùng các ID cũ ngoài mục tiêu, loại mọi đầu mút bị thay đổi. Đó là đại lượng vận hành trên mô phỏng. Nút không chạm vẫn có thể chịu thay đổi gián tiếp. Trong tăng trưởng âm, tỷ lệ báo tính trên tất cả ID cũ, không có độ nhạy.

## 2. Kết quả chính khi nối lại cạnh

Các số đều là % [CI 95%]. Dấu † chỉ cận Hoeffding bổ sung khi CI chính suy biến. Cận này không đủ để kết luận PASS. Tỷ lệ trong bảng là trung bình khối rồi trung bình đều tám tổ hợp.

| Bậc | Cách đo | Độ nhạy % [CI 95%] | FPR % [CI 95%] |
|---|---|---:|---:|
| 0–2 | M0 | 99,31 [99,02–99,57] | 48,18 [46,36–50,03] |
| 0–2 | M1 | 99,36 [99,10–99,61] | 50,43 [48,55–52,33] |
| 0–2 | M2 | 99,36 [99,10–99,61] | 51,56 [49,68–53,47] |
| 0–2 | M3 | 98,86 [98,54–99,17] | 5,75 [5,11–6,43] |
| 1 | M0 | 99,27 [98,94–99,57] | 48,88 [47,00–50,78] |
| 1 | M1 | 99,35 [99,05–99,62] | 51,16 [49,24–53,11] |
| 1 | M2 | 99,35 [99,05–99,62] | 52,90 [50,96–54,85] |
| 1 | M3 | 98,79 [98,43–99,14] | 5,66 [5,02–6,34] |
| 2 | M0 | 99,68 [99,14–100,00] | 45,36 [43,40–47,39] |
| 2 | M1 | 99,68 [99,14–100,00] | 47,49 [45,44–49,58] |
| 2 | M2 | 99,68 [99,14–100,00] | 46,25 [44,20–48,35] |
| 2 | M3 | 99,38 [98,80–99,84] | 6,14 [5,34–7,00] |
| 3–5 | M0 | 100,00 [87,89–100,00]† | 35,56 [33,31–37,93] |
| 3–5 | M1 | 100,00 [87,89–100,00]† | 44,02 [41,71–46,37] |
| 3–5 | M2 | 100,00 [87,89–100,00]† | 46,19 [43,98–48,44] |
| 3–5 | M3 | 99,28 [98,31–100,00] | 5,93 [4,96–7,00] |
| ≥6 | M0 | 100,00 [86,49–100,00]† | 34,71 [30,50–39,05] |
| ≥6 | M1 | 100,00 [86,49–100,00]† | 44,54 [40,33–48,89] |
| ≥6 | M2 | 100,00 [86,49–100,00]† | 39,91 [35,93–44,02] |
| ≥6 | M3 | 99,79 [99,32–100,00] | 7,29 [5,20–9,55] |
| Toàn bộ | M0 | 99,41 [99,17–99,64] | 46,89 [45,07–48,73] |
| Toàn bộ | M1 | 99,47 [99,24–99,67] | 49,79 [47,90–51,68] |
| Toàn bộ | M2 | 99,47 [99,24–99,67] | 50,87 [49,00–52,75] |
| Toàn bộ | M3 | 98,96 [98,67–99,23] | 5,80 [5,19–6,46] |

### M3 theo từng tổ hợp

| Tổ hợp | TPR 0–2 | FPR 0–2 | TPR toàn bộ | FPR toàn bộ |
|---|---:|---:|---:|---:|
| T01 · random · A | 97,69 [96,18–99,02] | 3,91 [2,33–5,73] | 98,12 [96,29–99,06] | 4,07 [2,56–5,80] |
| T01 · random · B | 99,06 [97,85–100,00] | 5,43 [3,47–7,66] | 99,17 [97,36–99,74] | 5,63 [3,75–7,78] |
| T01 · degree · A | 98,32 [97,14–99,31] | 6,12 [4,50–8,08] | 98,33 [96,46–99,22] | 6,04 [4,45–7,94] |
| T01 · degree · B | 99,49 [98,73–100,00] | 7,09 [4,73–9,93] | 99,38 [98,02–99,80] | 7,17 [4,89–9,96] |
| T02 · random · A | 99,16 [98,56–99,65] | 6,76 [5,27–8,24] | 99,17 [98,22–99,61] | 6,58 [5,16–8,02] |
| T02 · random · B | 99,16 [98,56–99,65] | 6,32 [4,63–8,03] | 99,27 [98,41–99,67] | 6,28 [4,69–7,89] |
| T02 · degree · A | 99,15 [98,42–99,76] | 5,51 [3,72–7,61] | 99,27 [98,28–99,69] | 5,58 [3,80–7,64] |
| T02 · degree · B | 98,90 [98,30–99,50] | 4,84 [3,85–5,88] | 98,96 [97,99–99,46] | 5,05 [4,04–6,14] |

Tổ hợp sát biên nhất là T01 degree B với cận trên FPR 9,93% ở bậc 0–2 và 9,96% toàn bộ. Các khoảng là từng chỉ số riêng lẻ, không đảm bảo độ bao phủ đồng thời 95% cho tất cả tổ hợp.

| Đối chiếu theo CI từng tổ hợp | PASS | CLEAR_FAIL | INCONCLUSIVE |
|---|---:|---:|---:|
| M3 bậc 0–2, tiêu chí chính | 8 | 0 | 0 |
| M3 toàn bộ, tiêu chí chính | 8 | 0 | 0 |
| M0, M1 hay M2 xét riêng từng phương pháp ở 0–2 hoặc toàn bộ | 0 | 8 | 0 |
| M3 bậc 3–5, tham khảo cùng ngưỡng | 3 | 0 | 5 |
| M3 bậc ≥6, tham khảo cùng ngưỡng | 0 | 0 | 8 |

Nhóm ≥6 chỉ có 23 ID mục tiêu khác nhau qua các khối. FPR điểm vượt 10% ở T01 random B, 13,85% [5,83–22,60] và T02 random B, 11,02% [5,58–17,01]. Hai khoảng đều cắt biên. Trong tám tổ hợp, chỉ hai có cận trên FPR nhóm này ≤10%. Ở bậc 3–5, T01 degree B có cận trên FPR 13,29%. Một số ô không ước lượng được CI chính cho độ nhạy do không có biến thiên.

### Chi phí của ngưỡng thứ hai

| M3 trừ M2, điểm phần trăm [CI 95%] | Độ nhạy | FPR |
|---|---:|---:|
| Nối lại cạnh, bậc 0–2 | −0,50 [−0,69 đến −0,33] | −45,81 [−47,37 đến −44,25] |
| Nối lại cạnh, toàn bộ | −0,51 [−0,69 đến −0,34] | −45,08 [−46,60 đến −43,54] |
| Đổi đuôi 50%, bậc 0–2 | −7,81 [−9,96 đến −5,66] | −12,45 [−13,22 đến −11,71] |
| Đổi đuôi 50%, toàn bộ | −15,95 [−17,77 đến −14,19] | −11,57 [−12,33 đến −10,85] |

qᵤ cao hơn q₀ ở 57.131/57.280 lượt ID cũ, gồm toàn bộ 49.024 lượt bậc thấp. Trên cùng khoảng cách, M3 chỉ có thể giữ hoặc bỏ cờ của M2. Lợi ích quan sát được là giảm báo sai với mức mất độ nhạy nhỏ ở can thiệp mạnh. Không có nhánh cô lập ảnh hưởng riêng của khởi tạo theo ID, ghép ngẫu nhiên, căn chỉnh hay từng cơ chế lan truyền.

## 3. Đối chứng chỉ tăng trưởng

D6 yêu cầu CI nằm trọn trong dải 2–9% cho từng nhóm bậc gốc và từng tổ hợp. CI hoàn toàn ngoài dải là CLEAR_FAIL. CI cắt biên hoặc suy biến là INCONCLUSIVE. Không dùng số gộp để thay kết quả từng ô.

| Phương pháp | PASS | CLEAR_FAIL | INCONCLUSIVE |
|---|---:|---:|---:|
| M0 | 3 | 2 | 19 |
| M1 | 5 | 1 | 18 |
| M2 | 7 | 0 | 17 |
| M3 | 0 | 4 | 20 |

M3 có bốn ô chắc chắn dưới ngưỡng tối thiểu, gồm bậc 0–2 tại T01 degree A/B và bậc ≥6 tại T02 degree A/B. Toàn bộ 8 ô bậc 3–5 đều không có cờ. Các ô đó thiếu CI chính vì phương sai bằng 0. M3 **CLEAR_FAIL** về hiệu chuẩn, dù FPR thấp đáp ứng trần trên trong đối chứng chính.

| Bậc | Cách đo | Độ nhạy % [CI 95%] | Tỷ lệ báo % [CI 95%] |
|---|---|---:|---:|
| 0–2 | M0 | — | 4,42 [3,67–5,26] |
| 0–2 | M1 | — | 5,19 [4,32–6,16] |
| 0–2 | M2 | — | 5,62 [4,69–6,63] |
| 0–2 | M3 | — | 0,02 [0,00–0,03] |
| 1 | M0 | — | 4,04 [3,35–4,81] |
| 1 | M1 | — | 4,76 [3,96–5,67] |
| 1 | M2 | — | 5,54 [4,64–6,54] |
| 1 | M3 | — | 0,02 [0,00–0,03] |
| 2 | M0 | — | 5,80 [4,71–6,98] |
| 2 | M1 | — | 6,74 [5,54–8,05] |
| 2 | M2 | — | 5,91 [4,82–7,06] |
| 2 | M3 | — | 0,00 [0,00–12,00]† |
| 3–5 | M0 | — | 2,88 [1,93–3,93] |
| 3–5 | M1 | — | 6,01 [4,67–7,46] |
| 3–5 | M2 | — | 6,81 [5,46–8,29] |
| 3–5 | M3 | — | 0,00 [0,00–12,00]† |
| ≥6 | M0 | — | 5,11 [3,33–7,12] |
| ≥6 | M1 | — | 12,37 [9,72–15,14] |
| ≥6 | M2 | — | 7,11 [5,28–9,10] |
| ≥6 | M3 | — | 0,61 [0,15–1,28] |
| Toàn bộ | M0 | — | 4,31 [3,54–5,18] |
| Toàn bộ | M1 | — | 5,59 [4,62–6,64] |
| Toàn bộ | M2 | — | 5,81 [4,82–6,88] |
| Toàn bộ | M3 | — | 0,04 [0,01–0,08] |

## 4. Đổi đuôi cùng quan hệ, liều danh nghĩa 50%

Ở bậc 1, một cạnh là toàn bộ liên kết. Ở bậc 2, một cạnh là một nửa. M3 phát hiện 375/375 lượt bậc 1 nhưng CI chính suy biến. Ở bậc 2, 77/137 lượt được phát hiện, trung bình khối 52,70% [43,74–61,58], giảm 30,23 điểm phần trăm [−38,73 đến −22,21] so với M2. Chỉ 89/128 khối có mục tiêu bậc 2. Sự khác biệt liều thực hiện và tiêu chí chọn đuôi hạn chế so sánh giữa hai nhóm.

Theo D6, cận dưới độ nhạy toàn bộ ≥50% đạt 8/8 tổ hợp cho từng M0–M3. Với yêu cầu ≥30% ở bậc ≥6, M0–M2 đạt 8/8. M3 đạt 7/8, còn T01 degree B ở 39,06% [24,27–56,18] là INCONCLUSIVE. Mốc 50% riêng bậc 2 trên nhánh này chỉ là đối chiếu bổ sung.

| Bậc | Cách đo | Độ nhạy % [CI 95%] | FPR % [CI 95%] |
|---|---|---:|---:|
| 0–2 | M0 | 95,70 [93,95–97,27] | 12,87 [12,16–13,61] |
| 0–2 | M1 | 96,09 [94,34–97,66] | 14,41 [13,57–15,26] |
| 0–2 | M2 | 96,09 [94,34–97,66] | 14,97 [14,14–15,82] |
| 0–2 | M3 | 88,28 [85,74–90,62] | 2,52 [2,28–2,75] |
| 1 | M0 | 100,00 [87,95–100,00]† | 13,49 [12,74–14,26] |
| 1 | M1 | 100,00 [87,95–100,00]† | 15,09 [14,22–15,98] |
| 1 | M2 | 100,00 [87,95–100,00]† | 15,86 [14,99–16,76] |
| 1 | M3 | 100,00 [87,95–100,00]† | 2,51 [2,26–2,76] |
| 2 | M0 | 80,76 [72,92–87,84] | 10,02 [9,15–10,92] |
| 2 | M1 | 82,93 [75,67–89,64] | 11,29 [10,28–12,33] |
| 2 | M2 | 82,93 [75,67–89,64] | 11,02 [10,07–12,01] |
| 2 | M3 | 52,70 [43,74–61,58] | 2,55 [2,18–2,94] |
| 3–5 | M0 | 89,84 [87,50–92,19] | 4,86 [4,07–5,70] |
| 3–5 | M1 | 91,41 [89,26–93,55] | 6,66 [5,59–7,80] |
| 3–5 | M2 | 91,02 [88,67–93,16] | 7,14 [6,02–8,34] |
| 3–5 | M3 | 72,66 [68,55–76,56] | 1,29 [0,97–1,63] |
| ≥6 | M0 | 76,17 [72,46–79,69] | 1,94 [1,22–2,75] |
| ≥6 | M1 | 82,03 [78,71–85,35] | 3,87 [2,73–5,19] |
| ≥6 | M2 | 76,17 [72,66–79,69] | 3,29 [2,30–4,42] |
| ≥6 | M3 | 54,49 [50,00–58,98] | 0,30 [0,04–0,62] |
| Toàn bộ | M0 | 87,24 [85,74–88,74] | 11,82 [11,15–12,51] |
| Toàn bộ | M1 | 89,84 [88,41–91,28] | 13,39 [12,58–14,24] |
| Toàn bộ | M2 | 87,76 [86,33–89,19] | 13,91 [13,10–14,75] |
| Toàn bộ | M3 | 71,81 [69,79–73,83] | 2,34 [2,13–2,55] |

## 5. Mẫu số, độ bất định và phạm vi nghiệm thu

| M3 nối lại cạnh | Lượt phát hiện / mục tiêu | Khối có mục tiêu | Lượt báo / nút không chạm | TPR và FPR nếu chia tổng |
|---|---:|---:|---:|---:|
| 0–2 | 4.845/4.897 | 128 | 1.947/34.751 | 98,94% và 5,60% |
| 1 | 3.844/3.889 | 128 | 1.544/27.859 | 98,84% và 5,54% |
| 2 | 1.001/1.008 | 128 | 403/6.892 | 99,31% và 5,85% |
| 3–5 | 618/621 | 126 | 193/3.458 | 99,52% và 5,58% |
| ≥6 | 241/242 | 108 | 50/668 | 99,59% và 7,49% |
| Toàn bộ | 5.704/5.760 | 128 | 2.190/38.877 | 99,03% và 5,63% |

**Cách đọc.** Các số đếm trên là lượt, có ID lặp. Tỷ số của hai tổng cho trọng số lớn hơn cho khối có nhiều ID. Ước lượng đã đăng ký lấy trung bình tỷ lệ ở các khối có mẫu rồi trung bình đều tám tổ hợp. Vì thế 5.704/5.760 = 99,03% khác TPR chính 98,96%. Khối không có mẫu không tính là 0%. Các nhóm bậc 1 và 2 là phân rã của 0–2.

**Khoảng tin cậy.** Trong từng tổ hợp, dùng Wilson điều chỉnh Korn–Graubard của B1 khi đủ 16 mẫu số dương cố định và có biến thiên. Khi mẫu số thay đổi, dùng bootstrap phân vị theo khối. Bảng tổng hợp và chênh lệch dùng 19.999 mẫu bootstrap ghép cặp, lấy lại nguyên khối trong từng tổ hợp, seed 25012026. Trong nhóm ≥6 nối lại cạnh có một lượt bootstrap không xác định độ nhạy toàn bộ tám tổ hợp, loại lượt đó. Các cột undefined_draws ghi số lượt này. Khi CI chính suy biến, cận bổ sung † dùng bất đẳng thức Hoeffding trên tỷ lệ khối độc lập bị chặn trong [0,1], có tính trọng số tổ hợp. Đây là mô tả bổ sung. Không tính cận bổ sung là PASS. Chưa có kiểm tra độ bao phủ bằng mô phỏng riêng.

**Nghiệm thu kỹ thuật.** Đã triển khai và kiểm thử trên WSL. Ruff sạch, 45 kiểm thử liên quan đạt, gồm đối chiếu trọng số từng bit với B1 trên fixture. Lượt huấn luyện chạy trên cây sạch tại `19d22e7`, từ 21:52:32 đến 21:57:52 UTC+7. [Manifest huấn luyện](../../outputs/sedqr_dev128_20261225_v1/manifest.json) lưu cấu hình, kế hoạch và hash. Bước chấm tại `07a3475` ghi `dirty_state=true` vì CSV mới đã được ghi trước lúc lấy Git status. Giữ cờ đó nguyên trạng. Đã đối chiếu mã với hash, dựng lại đồ thị, kiểm tra vai trò đầu mút, tính lại nền B1 và giải lại hai mô hình QR. [Kiểm tra độc lập](../../research_notes/SED-QR-Dev-v1/review.py) xác nhận 388 tệp theo hai manifest, 896 miền RNG, 9.216 dòng theo khối, 648 ước lượng và 90 chênh lệch ghép cặp. Không huấn luyện lại để kiểm tra.

**Ngoài phạm vi.** Chưa nghiệm thu riêng AUROC theo D6, nhóm xa khác quan hệ, liều 25%, một cạnh, độ tin cậy panel hay quy mô T05. Không mở T07, tập khóa, QA hoặc H1. Không đổi protocol v1, W7, W8 hay tag. SHA-256 W7 giữ ở `2ccfa8d7c11eab21ac0c1b50f1e64bb765db1aba865907affad4899e717c16e1` và manifest W8 giữ ở `b0032c107cf0d1ca26cee4971d3e5474e858a99085d99bdfcd5e65b8a93039f0`.

**Hướng nghiên cứu sau này.** Nếu có nghiên cứu mới được duyệt, có thể kiểm tra độ bền của hiệu chuẩn khi cường độ can thiệp khác mức mô phỏng huấn luyện. Không chọn lại ngưỡng, sửa phương pháp hay bổ sung khối từ kết quả này.
