# 24 câu phản biện Scope C

Mỗi câu mở đầu bằng câu trả lời có thể nói trực tiếp. Khi hội đồng hỏi sâu, dùng [biên bản đối chiếu](../../docs/audit/M2-P5-20261220/REPORT.md) và [bảng số](../scope_c/tables.tex).

## Đóng góp và dữ liệu

**1. B1 thất bại thì đóng góp khoa học nằm ở đâu?**  
Chúng tôi lượng hóa được mức nhiễu khi KG giữ nguyên và xác định tình huống ngưỡng gộp cho kết quả sai lệch theo bậc. Ví dụ tỷ lệ gộp 6,11% che khuất 17,79% ở hub. Đây là kết quả về tính hợp lệ của phép đo trong ba đồ thị Dev. Chưa có kết luận về độ trôi thực tế.

**2. G1 đã đạt, vì sao còn phải chờ G2?**  
G1 kiểm tra tính toàn vẹn thời gian trên 10.783 mục. Một bộ ba có thể xuất hiện đúng thời điểm nhưng gán sai thực thể. G2 kiểm tra bằng chứng và chất lượng nhãn. Parity chỉ cho biết hai cách lưu có dữ liệu tương ứng.

**3. Có dùng G1 của bộ vận hành để bảo chứng cho M2 không?**  
Không. A1 và B1 dùng chung các tệp snapshot Dev có hash đối chiếu được. Chứng nhận G1 thuộc lần chạy production khác. Nếu thay dữ liệu, phải đánh giá lại khả năng áp dụng kết quả.

**4. F1 thấp như vậy còn tin được gì?**  
Ở T10, mẫu A có 82 TP, 61 FP và 167 FN. F1 thô bằng 164/392, tức 41,84%. F1 từ các tổng có trọng số là 43,81%. Cả hai còn dựa trên một người chấm. Sai sót trích xuất có thể thay đổi bậc và thành phần đồ thị. Đối chứng trên một KG cố định vẫn đo được biến thiên khi học lại chính KG ấy.

**5. Chấm thêm 54 đơn vị có tự động đóng G2?**  
Không. Cần lưu độc lập kết quả người thứ hai, đo bất đồng trước phân xử, ghi bằng chứng và lý do cho từng quyết định, áp dụng tiêu chí được phê duyệt. Không cộng 54 vào 80 bài như một mẫu độc lập mới. Không trộn 19 bài nhắm đích của mẫu B vào ước lượng chính.

## Công thức và thiết kế

**6. Vì sao phải căn chỉnh trước khi so sánh hai embedding?**  
Hai hệ tọa độ có thể khác nhau dù hình học tương đối tương tự. Trên bốn phần neo, lấy SVD của tích Y đã trừ tâm chuyển vị nhân X đã trừ tâm. Nhân Y bên phải với UVᵀ. Ma trận trực giao có thể gồm phản xạ. Phép này không loại mọi biến dạng do học lại.

**7. Nút đang xét có tự kéo ngưỡng về phía nó không?**  
Nút ở phần giữ lại không tham gia ước lượng tâm hay phép căn chỉnh cho chính nó. Khi tính Q95, loại mọi lượt của ID đích khỏi nền. Hai cơ chế này xử lý hai nguồn tự ảnh hưởng khác nhau. Nút vẫn thuộc đồ thị huấn luyện.

**8. A1 và B1 đều có sáu cặp, vậy khác nhau ở đâu?**  
A1 lấy trung vị sáu khoảng cách khác seed theo từng ID rồi tính phân vị qua ID. B1 giữ sáu khoảng cách tăng trưởng của mỗi ID khác, mỗi khoảng cách là trung vị ba seed. Cặp thứ bảy dành cho đánh giá. Tại T01 có 295 ID khác, tương ứng 295 và 1.770 giá trị. Số giá trị không phải cỡ mẫu độc lập.

**9. Vì sao không dùng SED⁺ ≥ 2 để bật cờ?**  
Cờ đã định nghĩa bằng δ > Q95. Bằng ngưỡng thì không bật. SED⁺ dùng trung vị và MAD để chuẩn hóa phần dương, phục vụ xếp hạng. Thống kê sed2 trong tệp khối là chỉ báo riêng. Đổi tiêu chí sau khi xem kết quả sẽ làm mất giá trị đánh giá ban đầu.

**10. Đồ thị tăng trưởng tách rời mà embedding nút cũ vẫn đổi, có hợp lý không?**  
Có. Các thành phần dùng chung tham số quan hệ và tập ứng viên lấy mẫu âm. Ghép luồng rút ngẫu nhiên theo vị trí chưa bảo đảm cùng ID được rút khi tập ứng viên thay đổi. “Báo sai” ở đây được định nghĩa theo đối chứng không đổi lân cận cũ.

## Thống kê và diễn giải

**11. 48/48 có chứng minh quy luật chung không?**  
Có 16 khối cho mỗi mốc, cùng sử dụng lại một đồ thị tại mốc đó. CI của hiệu dùng 16 hiệu ghép cặp. Không thể coi đây là 48 KG độc lập hoặc suy ra tăng bậc sẽ làm giảm nhiễu theo quan hệ nhân quả.

**12. Tại sao dưới 2% cũng trượt khi ít báo sai thường là tốt?**  
Mục tiêu hiệu chuẩn có hai biên quanh mức danh nghĩa 5%. Tại T05 random A, 1/768 lượt hub vượt ngưỡng, CI 0,02–0,83% nằm dưới 2%. Nếu mục tiêu vận hành chỉ tối thiểu hóa báo sai thì cần một tiêu chí khác được xác lập trước.

**13. Vì sao không gộp hai lần A/B hoặc đếm 208 lượt là 208 mẫu độc lập?**  
Tại T01, 13 hub được đánh giá lại trong 16 khối. Quy tắc dùng biến thiên tỷ lệ giữa khối và giới hạn cỡ mẫu hiệu dụng. A và B được xét riêng. Dùng 32 khối để minh họa phân bố không thay đổi quyết định từng ô.

**14. Có 36 ô, sai số nhiều so sánh được xử lý thế nào?**  
Đây là quy tắc sàng lọc theo từng CI, không có bảo đảm đồng thời 95% cho cả họ. Các ô dùng chung KG và có phụ thuộc. Không diễn giải bảy ô thành bảy phát hiện kiểm định độc lập. Thiết kế xác nhận sau này cần đăng ký cách kiểm soát sai số toàn họ.

**15. Độ nhạy 100% sao lại chưa đạt?**  
Tại T05 degree B, cả 16 tỷ lệ gộp đều bằng 1. Bộ tính CI trả về thiếu khoảng khi độ lệch chuẩn không vượt 10⁻¹². Không có cận dưới hợp lệ để kết luận theo quy tắc hiện tại.

**16. AUROC cao có mâu thuẫn với thất bại của Q95?**  
AUROC so SED⁺ của mục tiêu với ID cùng nhóm không phải đầu hay đích trực tiếp, đồng hạng tính nửa điểm. Q95 lại đánh giá tỷ lệ vượt một ngưỡng trên đối chứng âm. Có thể xếp mục tiêu cao nhưng đặt ngưỡng quá cao hoặc quá thấp cho một nhóm.

**17. Có chắc gộp bậc là nguyên nhân duy nhất?**  
Chưa. Ở T02 random A, P95 nền nhóm giữa là 0,1020, Q95 áp dụng 0,1066, trong khi trung bình đánh giá 0,0559 thấp hơn hiệu chuẩn 0,0602. Lần B cùng hướng nhưng chưa kết luận. Nên kiểm tra riêng tác động của ngưỡng gộp và sự khác biệt giữa hai mẫu trên dữ liệu độc lập.

**18. Vì sao không chỉnh B1 rồi chạy lại ngay?**  
Đổi ngưỡng hoặc nhóm theo kết quả vừa thấy sẽ dùng đầu ra để chọn thiết kế đầu vào. Cần giữ nguyên lần chạy cũ, đăng ký giả thuyết và tiêu chí mới, được phê duyệt rồi đánh giá độc lập. Kiểm tra hash chỉ xác nhận tệp đã lưu, chưa chứng minh mọi lần huấn luyện sẽ tái tạo từng byte.

## Đối chứng ngoài và giới hạn của mô phỏng

**19. Vậy nhiễu có luôn giảm theo bậc?**

WN18RR cho phản ví dụ. Cả 16 khối đều không theo thứ tự giảm nghiêm ngặt. Hiệu thấp trừ hub là −0,01583, với cả hai cận âm. FACT và RELATION giữ thứ tự quan sát trên đồ thị tin tức.

**20. Vì sao không giải thích bằng số quan hệ?**

Các bộ khác nhau cả về quy mô, cấu trúc và phân bố bậc. Thiết kế E3 chưa cô lập ảnh hưởng của số quan hệ.

**21. FACT đạt 19/19 thì có thể dùng A1 ngay không?**

Kết luận chỉ áp dụng cho các ô chính với tăng trưởng tổng hợp 10% trên S1. Tỷ lệ báo tại nhóm xa khác quan hệ vượt 9% theo ước lượng điểm nhưng thiếu CI hợp lệ. Panel và G3 vẫn chưa được xác nhận.

**22. Vì sao 64/64 vẫn chưa đủ?**

Hai nhánh dương của RELATION đều phát hiện đủ 64 đích hub. Phương sai giữa 16 khối bằng 0 khiến khoảng tin cậy theo quy tắc đã khóa không hợp lệ. Bốn ô trượt rõ thuộc phép kiểm khác, tức hiệu chuẩn khi tăng trưởng.

**23. Tại sao cần báo riêng AUROC và tỷ lệ báo?**

AUROC đo thứ hạng tương đối, còn cờ dựa vào vị trí của Q95. Trên RELATION, tỷ lệ báo nền ở hub lên tới 22,83% dù nhánh dương phát hiện đủ mục tiêu.

**24. Nhiều cặp mô phỏng có giải quyết được chuyển miền?**

Ở sáu cặp, trên miền xung trơn, tỷ lệ báo sai tăng từ 5,05% lên 42,77% khi dùng mô hình và ngưỡng từ miền nhị phân. Kết quả phụ thuộc cơ chế sinh dữ liệu. Chưa có căn cứ thay đổi D6–D10.

Nguồn đối chiếu gồm [E3](../M2-EXT-E3-20261222.md) và [P3.5b](../P35B-MULTIPAIR-20261221.md).
