# Hỏi đáp bảo vệ P7

Dùng cùng [bài trình bày](Defense_P7.pptx) và [báo cáo](report_p7.pdf). Các câu trả lời dưới đây tách kết quả W8 khỏi chẩn đoán sau khóa.

## I. Đo lường và độ nhạy theo bậc • Slide 2–5

### 1. Đóng góp chính của đề tài là gì?

Nhóm đo xem dịch chuyển embedding vượt nhiễu học lại đến đâu khi đồ thị thay đổi. Đối chứng có nhãn cho thấy ngưỡng phát hiện bỏ sót nhiều mục tiêu bậc thấp. Đối chứng giả trôi cho thấy ngay cả một hệ số ổn định cũng có thể thiếu tính đặc hiệu với thay đổi theo thời gian.

### 2. Tại sao dùng TransE-L2?

Giữ một kiến trúc, số chiều và lịch huấn luyện cố định cho phép so sánh cách đo dưới cùng điều kiện. Kết luận giới hạn ở TransE-L2 64 chiều, 400 epoch và ba seed 13, 37, 101. Chưa kiểm tra kiến trúc khác.

### 3. Vì sao phải căn chỉnh nếu chỉ đo khoảng cách cosine?

Hai lần học có thể biểu diễn cùng hình học trong hai hệ tọa độ khác nhau. Nhóm căn tâm và tìm phép biến đổi trực giao trên bốn phần neo, chấm phần giữ lại rồi luân phiên. Mỗi thực thể nhận điểm ngoài mẫu. Đủ năm phần hợp lệ chứng minh bước căn chỉnh chạy đúng điều kiện, chưa chứng minh phát hiện tốt.

### 4. Sáu cặp seed độc lập đến mức nào?

Ba seed tạo ba cặp ở mỗi mốc. Mỗi seed có mặt trong nhiều cặp. Trung vị sáu khoảng cách cho một giá trị nền mỗi thực thể. Không nhân số đơn vị độc lập lên sáu lần. Khi chấm một thực thể, nhóm loại nó khỏi nền cùng bậc và yêu cầu hỗ trợ ít nhất 50.

### 5. Vì sao G3 FAIL dù FPR gộp thấp?

Trên các nút không chạm, FPR là 24/1.494 (1,61%) và 80/2.759 (2,90%). Tuy vậy, TPR chỉ đạt 68/248 (27,42%) và 126/426 (29,58%), đều thấp hơn 50%. Nếu tính tất cả nút ngoài mục tiêu, tỷ lệ báo lần lượt là 284/2.229 (12,74%) và 535/3.830 (13,97%). Hai mẫu số phản ánh hai phạm vi tác động khác nhau. Ngoài ra, trên **đối chứng âm** cùng mốc (`pseudo_drift_sym_sed ≥ 2`), cực đại tại T01 → T02 đạt 57/494 (11,54%) so với 0,89%–2,75% ở tám chuyển tiếp còn lại; cơ chế này chưa được kiểm định và không áp ngưỡng FPR của đối chứng dương lên đối chứng âm.

### 6. Có thể chỉ áp dụng cho bậc từ 3 trở lên không?

Đó sẽ là lựa chọn quần thể sau khi xem kết quả. Trong nhóm này, TPR đạt 85,71% và 78,33%, nhưng FPR lần lượt 12,80% và 20,55%. Chưa có bằng chứng đạt cả hai yêu cầu. Nhóm không bỏ các mục tiêu bậc thấp để thay kết luận W8.

### 7. Nhiễu của nhóm bậc thấp luôn cao hơn sao?

Không. Thứ tự giảm theo bậc xuất hiện trong 16/16 khối ở FACT và RELATION, nhưng 0/16 ở WN18RR. Trên WN18RR, tách theo tình trạng láng giềng lặp làm thứ tự thay đổi. Đây là phân tích hậu nghiệm về thành phần nhóm.

### 8. Vì sao không dùng luôn Q95 thay cho SED⁺?

Ở nhánh học lại, tỷ lệ vượt Q95 trên ba bộ nằm trong 5,08–5,44%. Khi RELATION tăng trưởng, chỉ số lên tới 16,60% hoặc 15,33%. Hiệu chuẩn trên đồ thị cố định chưa bảo đảm hiệu chuẩn dưới tăng trưởng. Không chọn lại quy tắc cho W8.

## II. H1 và phép kiểm đối chứng • Slide 6–9

### 9. H1 có dự đoán sự sụt giảm RR tương lai không?

H1 ước lượng liên hệ giữa SED⁺ trung vị và mức RR của B, sau khi loại hiệu ứng cố định của truy vấn và chuyển tiếp. Mẫu gồm 56.462 dòng của 16.153 ID lặp. Hệ số +0,01445, p = 0,6599. Chưa đủ bằng chứng về liên hệ trên phép đo chính.

### 10. Trung vị bị cắt về 0 có giải thích hết H1 không?

93,14% dòng có SED⁺ trung vị bằng 0 trước khi khử hiệu ứng. Dùng trung bình hoặc cực đại làm tỷ lệ này giảm còn 70,61% và tăng tỷ lệ ID có biến thiên từ 12,16% lên 41,94%. Dù vậy p vẫn là 0,4979 và 0,4715. H1 dùng điểm liên tục, không lọc theo ngưỡng 2.

### 11. Vì sao không chuyển sang r khi p = 0,0064?

r là phân tích độ nhạy. Nó giữ phần âm và đơn vị gốc. Trong 13 nhánh W8, chỉ dòng này có p danh nghĩa dưới 0,05. Nếu coi cả 13 nhánh như một họ để tham khảo Bonferroni thì p điều chỉnh là 0,0832. Đối chứng có dấu còn cho liên hệ cùng chiều. H1 chính giữ nguyên.

### 12. Đâu là kết quả khóa và đâu là phân tích mới?

W8 lưu SED⁺ chính, giả trôi SED⁺ và 13 nhánh độ nhạy, kể cả r. Bước A dùng lại Parquet để kiểm tra r có kiểm soát bậc, giả trôi có dấu, r trên Seen-at-T1 và chín lượt bỏ chuyển tiếp. Những phép tính bổ sung không thuộc kiểm định xác nhận W8.

### 13. Đối chứng giả trôi có dấu được dựng thế nào?

Tại từng mốc, nhóm lấy trung vị ba khoảng cách khác seed. Từ giá trị của thực thể ở mốc đầu, trừ trung vị nhóm tham chiếu mốc cuối sau loại đích. Đảo hai mốc, tính lần nữa rồi lấy trung bình hai chiều. Cuối cùng lấy trung vị trên các thực thể hỗ trợ phân biệt của truy vấn. Không dùng khoảng cách cùng seed giữa hai mốc trong tử số này.

### 14. Tương quan 0,7950 có chứng minh nhiễu chi phối 79,5% không?

Không. Đây là tương quan Pearson giữa hai phần dư cấp truy vấn sau khi khử hai hiệu ứng cố định. Hai biến cùng dùng thông tin nền theo bậc. Trung vị của sáu khoảng cách không nhất thiết bằng trung bình hai trung vị. Cấu trúc ít ràng buộc có thể cùng làm tăng bất ổn và giảm RR, nhưng đó là giả thuyết cần kiểm tra độc lập.

### 15. Hai p gần nhau có chứng minh hai hệ số bằng nhau?

Không. Mỗi p kiểm tra một hệ số so với 0. Hệ số của r là −0,43692 còn của giả trôi có dấu là −0,51386. Chưa có kiểm định chênh lệch hoặc biên tương đương. Điều quan trọng là đối chứng không dùng khoảng cách theo thời gian mà vẫn cho liên hệ âm.

### 16. Kiểm soát bậc và bỏ từng mốc có giải quyết được nhiễu không?

Biến kiểm soát là trung bình log(1 + bậc đích) trên các nút hỗ trợ. Hệ số r còn −0,42376, p = 0,0067. Chín lượt bỏ mốc giữ dấu âm. Hai kiểm tra đó chưa loại trừ biến thiên trong nhóm bậc hoặc yếu tố chung xuyên suốt các mốc. Đối chứng có dấu được ước lượng riêng, không có biến kiểm soát bậc đi kèm.

### 17. Vì sao chỉ có 9 cụm dù hơn 56 nghìn dòng?

Mỗi chuyển tiếp có thể tạo cú sốc chung cho nhiều truy vấn. Giao thức phân cụm theo chuyển tiếp, dùng WCB hạn chế dưới giả thuyết không, trọng số Webb sáu điểm, 9.999 lượt và seed 101. Nhiều dòng không tạo thêm mốc độc lập. Phân tích bỏ mốc chỉ là chẩn đoán độ ổn định.

## III. Thí nghiệm Dev • Slide 10–11

### 18. QR-M3 khác mô-đun M3 chỗ nào?

QR-M3 là quy tắc đo thử nghiệm trên Dev. Nó lấy ngưỡng cao hơn giữa phân vị có điều kiện theo bậc của nền tăng trưởng và của nút không chạm trong hiệu chuẩn có nối lại cạnh. Mô-đun M3 của W8 phụ trách đường đi và kiểm toán ngữ nghĩa.

### 19. Vì sao chênh lệch FPR là 45,08 điểm khi 50,87 trừ 5,80 cho 45,07?

Bảng ghép cặp tính chênh lệch trước làm tròn. Giá trị gốc của QR-M3 trừ QR-M2 là −45,0754 điểm phần trăm, làm tròn thành −45,08. Nếu trừ hai số đã làm tròn trong bảng, kết quả sẽ lệch 0,01 điểm phần trăm.

### 20. Tỷ lệ báo 0,04% tại sao bị đánh trượt?

Đối chứng chỉ tăng trưởng yêu cầu cả khoảng tin cậy nằm trong dải 2–9% cho từng ô. Bốn ô nằm hẳn dưới ngưỡng, hai mươi ô chưa kết luận. Quy tắc có thể quá bảo thủ. Khi đổi đuôi 50%, độ nhạy chung giảm 15,95 điểm phần trăm so với QR-M2.

### 21. Tại sao 77/137 lượt phát hiện lại cho 52,70%?

Chia tổng cho 56,20%. Đại lượng đã đăng ký lấy trung bình tỷ lệ theo khối có mẫu rồi trung bình đều tám tổ hợp. Chỉ 89/128 khối có mục tiêu bậc 2. Ước lượng 52,70% có khoảng 95% từ 43,74% đến 61,58%.

## IV. Xếp hạng và vận hành • Slide 12–14

### 22. Vì sao B thua trên tập đã biết nhưng hơn trên tập mở?

A xếp hạng tốt hơn **về RR trung bình** trên 8.898 dòng có cả hai đầu đã biết và tập ứng viên giao T1 (0,21818 so với 0,16548; B − A = −0,05270, p = 0,0054). Phân rã thắng–hòa–thua (chẩn đoán mô tả hậu nghiệm) cho thấy B thắng ở 4.930/8.898 dòng (55,41%, ΔRR TB +0,08297), A thắng ở 3.353 dòng (37,68%, ΔRR TB −0,26185), hòa 615 dòng (6,91%); A đạt RR = 1 ở 1.351 dòng so với 512 dòng của B. Mở toàn bộ tập làm xuất hiện 56.946 dòng có đầu hoặc đáp án chưa có ở T1, A phải nhận RR bằng 0 nên chênh lệch tập mở đảo thành +0,08966. Kết luận chính H2 về RR trung bình không đổi.

### 23. A có lợi thế cơ học khi mở tập ứng viên không?

Có, trên những dòng mà cả hai đầu đã biết. Ứng viên mới nhận điểm −∞ ở A nên không vượt được đáp án. RR của A không đổi trên 8.898 dòng. Với B, 8.238 dòng giảm và 660 giữ nguyên. Quy mô tối đa tăng từ 494 lên 4.686. Chưa có thí nghiệm chứng minh nguyên nhân do dung lượng embedding.

### 24. Đường đi còn nguyên thì tại sao không truy vấn trực tiếp theo đúng nhãn quan hệ?

H3a đo giá trị tăng thêm của cấu trúc đối với xếp hạng embedding. PCRA khai thác khả năng tiếp cận qua đường đi đơn dài 2–3 bước và không khớp chuỗi nhãn của câu hỏi. Nghiên cứu chưa so với truy vấn chính xác theo chuỗi quan hệ trên KG đầy đủ. Không kết luận C tốt hơn phương pháp đó.

### 25. C có dùng đáp án khi tạo đặc trưng không? Vì sao RR chỉ là 0,19495?

Bộ duyệt bắt đầu từ thực thể đầu và tính cho tất cả ứng viên có đường hợp lệ. Nó loại nối tắt trực tiếp. Điểm nền dùng tổng vector quan hệ nên không phân biệt thứ tự. C cộng 0,25 lần PCRA, giữ điểm B cho ứng viên thiếu đường. Nhiều ứng viên cùng nhận thưởng, không có quy tắc đưa đáp án lên đầu. Khâu chấm thứ hạng vẫn cần nhãn đúng.

### 26. Có thể suy rộng H3a sang dự báo cạnh bị ẩn không?

Cả 65.844 đường đi nguồn đều còn tại mốc đích. C tăng RR ở 46.968 dòng, giữ nguyên 15.437 và giảm ở 3.439. Kết luận chỉ áp dụng cho xếp hạng lại trên KG tích lũy. Tỷ lệ quay về B khoảng 0,01% không đo tỷ lệ đúng.

## V. Truy nguyên và giới hạn • Slide 15–16

### 27. G2 hoàn thành có đồng nghĩa dữ liệu đạt chuẩn khoa học?

G2-R2 đóng 54/54 đơn vị và 88/88 quyết định. Chứng chỉ PASS_WITH_DESCRIPTIVE_G2 ghi scientific_certified=false. PX_01 là chủ dự án, hai thời điểm gửi không nhớ rõ và hai trường hợp GenK CASE_074, CASE_081 còn sai khác ngày URL. Không dùng F1 của owner_v1 như F1 sau phân xử.

### 28. Vì sao 507/507 RETAIN chưa đủ chứng nhận mô-đun kiểm toán?

s412 lưu dirty_state=true và không có đủ sự kiện rút lại hay thay thế trong dữ liệu thật. Mô-đun chỉ có thể RETAIN hoặc ABSTAIN trên tập này. Kết quả chưa kiểm tra năng lực REPLACE và DECAY.

### 29. Khớp từng bit nhưng vì sao SHA-256 khác?

Tất cả 168 cặp khớp ở E, R, loss_history và final_loss. Thành phần created_at_utc.npy khác nên 0/168 cặp tệp .npz trùng hash. R2 và R3 cùng đồ thị và seed, vẫn chỉ có bốn khối. Tổng lượt học là khối lượng tính toán, không đại diện cỡ mẫu độc lập.

### 30. Những điểm quản trị nào còn mở?

P3-08 còn các lựa chọn diễn giải giữa căn chỉnh toàn mẫu và năm phần. P35B-NUM-01 có flags_changed=0, reps_changed=1. Trong `statistics.sensitivity` của giao thức, `delta_RR_stable_subset` chưa có bằng chứng thực thi hoặc miễn trừ (`NOT_FOUND`), và `one_pre_specified_covariance` đang ánh xạ sang `control_log_degree` nhưng chưa có amendment đăng ký chính thức (`PARTIAL_UNCONFIRMED`). G3 FAIL và chưa tự cấp G4/G5. Bản P7 chỉ đối chiếu kết quả đã lưu. Có thể kiểm tra lại bằng [demo chỉ đọc](DEMO_P7.md).

## VI. Câu hỏi phản biện bổ sung (kiểm toán P7)

### 31. Tại sao H1 dùng độ trôi trên các thực thể hỗ trợ bao gồm cả đáp án?

H1 là phân tích liên hệ hồi cứu trên các truy vấn đường đi đã biết trước chuyển tiếp, đo xem độ trôi biểu diễn của tập thực thể hỗ trợ dọc đường đi có gắn với mức RR của mô hình cập nhật hay không. Điều này khác với dự báo trước đáp án hay rò rỉ nhãn trong thuật toán xếp hạng (khi xếp hạng, mô hình không đọc nhãn gold để cộng điểm). Tuy nhiên, việc tập hỗ trợ chứa thực thể đáp án vẫn là giới hạn đối với mọi diễn giải dự báo hay nhân quả.

### 32. Vì sao B thắng trên 55,41% số dòng Seen-at-T1 nhưng báo cáo vẫn nói A có RR trung bình cao hơn?

Tỷ lệ thắng đếm dấu của B − A mà không xét độ lớn bước nhảy RR. Trên 8.898 dòng Seen-at-T1, khi B thắng (4.930 dòng, 55,41%), mức tăng trung bình chỉ là +0,08297; khi A thắng (3.353 dòng, 37,68%), B giảm trung bình tới −0,26185; hòa 615 dòng (6,91%). Mô hình A đạt RR = 1 trên 1.351 dòng (916 dòng có B < 1), gấp hơn 2,6 lần B (512 dòng, 77 dòng có A < 1). Trung bình có trọng số khôi phục chính xác −0,052699. Phân rã này là chẩn đoán mô tả hậu nghiệm, không thay thế estimand chính đã đăng ký.

### 33. 65.844 dòng đường đi × chuyển tiếp khác gì 35.308 tổ hợp `(transition, head, rel-seq)` trong H3a?

Panel H3a lưu theo đơn vị đường đi đơn × chuyển tiếp (65.844 dòng). Nếu gộp theo `(chuyển tiếp, đầu, chuỗi quan hệ)`, có 35.308 tổ hợp phân biệt; thêm đáp án `gold` thì có 65.668 tổ hợp (350 dòng thuộc 174 nhóm trùng cả bốn trường nhưng khác đường trung gian). Có 5.094 dòng chỉ có 1 đáp án hợp lệ (7,74%) và 60.750 dòng có nhiều đáp án hợp lệ (92,26%, cực đại 123 đáp án); `gold` thuộc tập đáp án hợp lệ trên cả 65.844/65.844 dòng. Hai thao tác hoàn toàn tách biệt: `path_answers()` lọc các đáp án đúng khác để tính filtered RR, còn phần thưởng PCRA không khớp chuỗi nhãn quan hệ. Suy luận H3a phân cụm theo 9 chuyển tiếp, không coi 65.844 dòng là độc lập. Trên 53 dòng có nối tắt trực tiếp mới tại đích, ΔRR trung bình C − B là −0,09153 (chẩn đoán hậu nghiệm mô tả).

### 34. Khi toàn bộ đường đi nguồn vẫn còn nguyên, vì sao vẫn cần embedding + PCRA mà không dùng truy vấn quan hệ chính xác?

H3a được thiết kế để đo giá trị tăng thêm của đặc trưng cấu trúc đơn giản (PCRA) khi xếp hạng lại trên mô hình embedding TransE-L2, không phải để khẳng định vượt trội trước thuật toán tra cứu đúng chuỗi quan hệ trên KG đầy đủ. Nghiên cứu chưa đăng ký và chưa chạy baseline truy vấn quan hệ chính xác độc lập. Nhóm không tự chạy thêm phân tích hậu nghiệm để lấp khoảng trống này và giữ nguyên giới hạn suy rộng của H3a.

### 35. Vì sao cùng dùng ngưỡng SED⁺ ≥ 2 nhưng FPR không chạm ở W8 chỉ 1,61–2,90% còn QR-M0 trên Dev128 lên tới 46,89%?

Hai thí nghiệm cùng dùng công thức chuẩn hóa SED⁺ nhưng khác cách xây dựng phân phối nền và cơ chế huấn luyện: W8 so khoảng cách cùng seed giữa hai snapshot thực trên nền trung vị sáu cặp khác seed cùng snapshot, còn QR-M0 dùng trọng số B1 khởi tạo theo ID kèm sáu lượt hiệu chuẩn tăng trưởng mô phỏng ghép cặp. Chẩn đoán hậu nghiệm trực tiếp trên 128 khối Dev128 (38.877 lượt thực thể–khối không chạm đối chiếu với cùng ngưỡng QR-M0 của từng nút) cho thấy tỷ lệ báo chỉ là 4,31% trên toàn bộ nút cũ khi tăng trưởng thuần túy và 4,25% trên riêng nhóm nút không chạm, nhưng nhảy lên 46,89% (+42,64 điểm phần trăm) khi nối lại cạnh; mức tăng xảy ra ở cả 128/128 khối và trung bình 98,45% nút không chạm có khoảng cách dịch chuyển lớn hơn dưới nối lại cạnh. Như vậy, chênh lệch không chỉ đến từ mẫu số MAD mà phản ánh ảnh hưởng lan truyền thực sự của can thiệp đồ thị sang các nút không bị sửa cạnh trực tiếp (chưa tách riêng đóng góp của vector quan hệ dùng chung, lấy mẫu âm hay căn chỉnh neo). QR-M3 bổ sung phân vị hiệu chuẩn cho ảnh hưởng này nên kéo FPR về 5,80%, đổi lại giảm độ nhạy khi can thiệp nhẹ.

### 36. Tại sao đối chứng âm giả trôi đầu kỳ T01 → T02 đạt 11,54% và phép tính này dùng mấy snapshot?

Theo `symmetrized_pseudo_drift()`, giả trôi SED⁺ là trung bình đối xứng hai chiều $a \to b$ và $b \to a$, trong đó mỗi chiều đối chiếu trung vị khoảng cách khác seed bên trong một snapshot với phân phối nền theo nhóm bậc tại snapshot đối diện (tức là đối chứng âm không có dịch chuyển thời gian cùng seed, nhưng sử dụng thông tin của cả hai mốc chuyển tiếp). Tỷ lệ 57/494 (11,54%) ở T01 → T02 so với 0,89%–2,75% ở tám chuyển tiếp sau là bằng chứng thực nghiệm cho thấy hệ số 1,4826 × MAD chỉ tương đương độ lệch chuẩn dưới giả định phân phối chuẩn và không bảo đảm xác suất vượt ngưỡng cố định (tương tự E3 khi chỉ học lại: WN18RR 0,24%, FACT 30,45%, RELATION 20,72%). Mốc đầu kỳ có quy mô nhỏ và cần gộp nhóm bậc để đủ ngưỡng hỗ trợ 50, nhưng nhóm chưa tách định lượng đóng góp nhân quả riêng của từng yếu tố.

### 37. Vì sao không đưa đồng thời r và giả trôi có dấu vào cùng một phương trình hồi quy TWFE để tách phần trôi thực?

Về mặt đại số, tương quan phần dư 0,7950 sau khi khử hai hiệu ứng cố định tương ứng hệ số phóng đại phương sai $\text{VIF} = (1 - 0,79496649^2)^{-1} \approx 2,72$, nên mô hình đồng thời hoàn toàn có thể ước lượng được chứ không suy biến, cũng chưa có bằng chứng khẳng định chắc chắn collider bias hay attenuation bias. Tuy nhiên, nhóm không dùng mô hình gộp để tuyên bố tác động nhân quả vì ba lý do: (i) đặc tả gộp chưa được đăng ký trong giao thức khóa W8, (ii) giả trôi hiện tại là đối chứng âm chứ chưa được chứng minh là thống kê đủ đo trọn vẹn thành phần nhiễu trong $r$, và (iii) suy luận thống kê vẫn chỉ dựa trên 9 cụm chuyển tiếp. Do đó, kết luận đúng mực ở P7 là liên hệ âm của $r$ với RR chưa chứng minh được tính đặc hiệu riêng đối với sự tiến hóa theo thời gian của đồ thị.

### 38. Việc `delta_RR_stable_subset` ở trạng thái `NOT_FOUND` có làm mất tính hợp lệ của lượt khóa W8 không?

Cần phân biệt khoảng trống thực thi ma trận độ nhạy với tính toàn vẹn của lượt chạy khóa. Lượt khóa W8 mở dữ liệu đúng một lần, thực thi nguyên vẹn các kiểm định chính (G3, H1, H2, H3a) và ba trong năm nhóm độ nhạy đã đăng ký (`LOTO`, `mean_max_query_drift`, `signed_raw_excess`). Tuy nhiên, nhóm thừa nhận ma trận `statistics.sensitivity` chưa được thực thi đầy đủ: `delta_RR_stable_subset` chưa được cài đặt (`NOT_FOUND`) và `one_pre_specified_covariance` ánh xạ sang `control_log_degree` nhưng thiếu văn bản amendment xác nhận (`PARTIAL_UNCONFIRMED`), nên Bảng C1 công khai nguyên trạng thay vì che giấu. Việc tự định nghĩa tập truy vấn ổn định sau khi đã quan sát kết quả W8 sẽ tạo thêm bậc tự do hậu nghiệm cho người phân tích; nếu thực hiện sau này, phân tích đó phải được đóng dấu hậu nghiệm tách biệt với kết quả khóa.

### 39. Trong H2, mức mở rộng tập ứng viên 9,49 lần và tỷ lệ thắng 55,41% của B cần được giới hạn diễn giải như thế nào?

Con số 9,49 lần (4.686 so với 494 thực thể) là tỷ lệ mở rộng tập ứng viên cực đại tại mốc cuối T10, không phải hệ số đồng nhất trên mọi chuyển tiếp T02..T10. Trên 8.898 dòng Seen-at-T1 với tập ứng viên giao T1, B thắng về dấu ở 4.930 dòng (55,41%) với mức tăng trung bình +0,08297, nhưng thua ở 3.353 dòng (37,68%) với mức sụt trung bình −0,26185 (lớn gấp khoảng 3,16 lần độ lớn khi thắng; hòa 615 dòng), nên trung bình có trọng số khôi phục đúng B − A = −0,05270. Phân rã này giải thích trực tiếp nghịch lý giữa tỷ lệ thắng theo dấu và trung bình RR mà không cần suy đoán thêm về phân bố đuôi dài hay dung lượng biểu diễn 64 chiều khi chưa có kiểm định phân tầng thứ hạng độc lập.

### 40. Dưới quy tắc filtered RR, một baseline truy vấn ký hiệu khớp đúng chuỗi quan hệ sẽ đạt mức nào khi 65.844/65.844 đường đi còn nguyên?

Trong `reciprocal_rank_path()`, quy tắc filtered RR loại bỏ toàn bộ các đáp án hợp lệ khác thuộc `path_answers()` khỏi tập ứng viên cạnh tranh trước khi tính hạng của `gold`. Vì cả 65.844/65.844 đường đi nguồn đều còn nguyên tại snapshot đích (`gold` luôn thuộc tập đáp án hợp lệ), về mặt logic một bộ chấm ký hiệu duyệt đúng chuỗi quan hệ có hướng và xếp mọi đáp án hợp lệ cao hơn ứng viên không hợp lệ sẽ đưa `gold` lên hạng 1 sau lọc (filtered RR = 1,00000) trên toàn bộ 65.844 dòng, bao gồm cả 60.750 dòng đa đáp án (92,26%). Ngoài ra, mức tăng +0,07581 của C so với B được ước lượng trên toàn mẫu 65.844 dòng, không phải ước lượng riêng của nhóm đa đáp án. Vì vậy, H3a chỉ chứng minh lợi ích xếp hạng lại của đặc trưng đường đi không khớp nhãn (PCRA) bên trong họ mô hình embedding TransE-L2 trên đồ thị tích lũy, không chứng minh ưu thế trước truy vấn ký hiệu hay khả năng suy luận khi mất cạnh.

### 41. Khi G2 ở chế độ mô tả, G3 FAIL và H1 chính không có ý nghĩa thống kê, ba đóng góp khoa học và MLOps cốt lõi của đồ án là gì?

Thứ nhất, xây dựng hệ thống thực nghiệm KGE tiến hóa có truy nguyên đầu–cuối: 10.783 FactVersion bất biến theo mốc quan sát, 10 snapshot kiểm chứng parity Parquet–Neo4j, hai lượt W7 Dev khớp từng byte, R2–R3 khớp bit trên 168/168 bộ mảng số học, lượt khóa W8 chạy một lần có nhật ký kiểm toán và trình kiểm chứng tự động khóa chéo 23 bảng số liệu với mã nguồn. Thứ hai, xác lập bằng chứng thực nghiệm về giới hạn của phép đo độ trôi biểu diễn dưới nhiễu học lại: độ nhạy phụ thuộc mạnh vào bậc thực thể và cấu trúc đồ thị, chuẩn hóa MAD không giữ mức báo động đồng đều qua các chế độ, và can thiệp cục bộ gây dịch chuyển lan truyền sang các nút không chạm (4,24574% lên 46,89040% trên 128/128 khối Dev128). Thứ ba, minh họa giá trị của kiểm định đối chứng chống kết luận sai: dù phần vượt nền có dấu $r$ đạt $p = 0,0064$ và giữ dấu âm qua cả 9/9 lượt bỏ chuyển tiếp, đối chứng giả trôi có dấu chỉ dựa trên nhiễu học lại vẫn tái hiện liên hệ âm tương tự ($p = 0,0065$, tương quan phần dư 0,7950), ngăn việc quy kết nhầm tín hiệu thống kê cho riêng sự tiến hóa theo thời gian của đồ thị.

### 42. Có 8 nhãn và bản đồ quan hệ ổn định qua 10 mốc s418 thì có chứng minh được ontology bất biến không? Topology khác gì ontology?

Không. Ổn định danh mục 8 nhãn và bảng ánh xạ quan hệ từ T01 đến T10 chỉ xác nhận không đổi tập ký hiệu quan hệ được lưu, không chứng minh nghĩa ngữ dụng của từng quan hệ hay ontology trong thế giới thực là bất biến. Ngược lại, **topology** mô tả cấu trúc đồ thị quan sát được: bậc trung bình thay đổi không đơn điệu (T01: 494 nút, 501 cạnh, bậc TB 2,0283; T02: 1.016/1.008/1,9843 thấp hơn T01; T10: 4.686/4.978/2,1246), tỷ trọng cạnh dồn mạnh vào `works_at` (1.722) và `developed_by` (1.518) chiếm 65,1% ở T10, và trên WN18RR nghịch lý Simpson (toàn bộ 0/16 khối giảm, tách `d = u` và `d > u` mỗi tầng giảm 16/16) cho thấy `cardinality`/lặp láng giềng có thể ảnh hưởng đồng thời tử lẫn mẫu của SED⁺ dù chưa chứng minh nhân quả.

### 43. Tại sao không thể chỉ dùng tỷ lệ phát hiện SED⁺ ≥ 2 ở nhánh đích để đánh giá phép đo mà phải tách khỏi báo nền retrain và Q95?

Vì ngưỡng SED⁺ ≥ 2 không giữ cùng phân vị báo nền giữa các đồ thị. Khi chỉ học lại cùng KG trên E3 (tách biệt với tăng trưởng), Q95 giữ gần 5% (WN18RR 5,4402%, FACT 5,1441%, RELATION 5,0797%) còn SED⁺ dao động từ 0,2393% (WN18RR) đến 30,4545% (FACT) và 20,7190% (RELATION). Trên 192 lượt đích mỗi nhánh E3 (Bảng 3b), WN18RR random chỉ đạt 18/192 = 9,375% với SED⁺ ≥ 2 nhưng tăng lên 82/192 với δ > Q95 và 86/192 với TPR@5 (chỉ mô tả cùng mẫu, loại `direct_target`/`direct_head`, FPR thực ≤5% do hòa). Một phép đo có tỷ lệ bắt mục tiêu 192/192 trên FACT hoặc RELATION nhưng báo nền retrain 20,72%–30,45% không thể xem là hiệu chuẩn tốt.

### 44. Tại sao hiệu giữa lan truyền xa chung quan hệ (`shared_relation_far`) và xa khác quan hệ (`far_isolated`) lại đổi dấu trên E3?

Trên 16 khối IV của E3 (cờ δ > Q95, ngoài 2 bước trên KG gốc), chênh lệch `shared_relation_far − far_isolated` dương ở WN18RR (+4,651 và +4,576 đpt), âm ở FACT S1 (−6,985 và −7,307 đpt), và đổi dấu ngay giữa hai nhánh RELATION S1 (+3,759 đpt ở random vs −1,497 đpt ở degree). Hiện tượng đổi dấu cho thấy mức độ lan truyền xa phụ thuộc đồng thời vào cả cấu trúc KG lẫn cách chọn can thiệp, không đủ bằng chứng suy ra một cơ chế đơn lẻ hay ý nghĩa thống kê. Tương tự trên Dev128 ghép cặp (38.877 lượt nút–khối không chạm), mức tăng từ 4,24574% (tăng trưởng thuần túy) lên 46,89040% (nối lại cạnh; +42,64466 đpt, 128/128 khối tăng) cảnh báo rằng phát hiện dịch chuyển embedding không đồng nghĩa định vị chính xác cạnh bị sửa, và không nên gọi mọi cảnh báo ngoài đích là báo giả thuần túy.

### 45. Các thiết kế đối chứng O0–O5 và đặc trưng tiền chuyển tiếp như entropy có làm thay đổi kết luận W8 hiện tại không?

Không. O0–O5 (tách biệt có kiểm soát nhiễu học lại, tăng trưởng, chia sẻ vector quan hệ và can thiệp cục bộ) cùng các đặc trưng tiền chuyển tiếp như entropy quan hệ chỉ là hướng nghiên cứu tiếp theo (**Future Work**). Bản P7 v4 không chạy thêm thực nghiệm hay bịa số liệu giả định cho O0–O5, và giữ nguyên toàn bộ kết luận đã khóa: `G3 FAIL`, `H1` chưa kết luận, `QR-M3` chỉ mang tính thăm dò trên Dev, và hai mục `C1` (`delta_RR_stable_subset`, `one_pre_specified_covariance`) vẫn còn mở.
