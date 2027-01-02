# P3 · Phase 0 r3 · 23/12/2026

Chủ sở hữu duyệt tại item 28 (e498, e533). Bản này thay các mục tương ứng của r2, giữ nguyên các điều khoản khác theo SHA trong manifest. Nguồn ctx_e7abb752232f, sửa cuối ctx_9d465f6ce4d4, review thiết kế ctx_b4b6d73cb745. Chỉ duyệt ma trận chính. WN 1170 chỉ dựng trong RAM, dự toán mở rộng bên dưới không cấp quyền chạy. Chưa mở pilot, GPU, P5. Dùng PYTHONPATH=.cache/p2-deps.

### §2.1 H1
Giữ tiêu chí quan sát Phase 1 r2. Chỉ WN18RR chính dùng tiêu chí can thiệp r2. So sánh ghép khối δ(Edge-Base,Edge-Retrain) với δ(Base,FullRetrain) cùng seed, edge_keyed, Wilcoxon hoặc hoán vị ghép theo khối và phân rã Simpson như r2. Giảm chênh d>u so với d=u cùng bậc ≥50% hoặc xóa đảo chiều Simpson là ủng hộ mạnh, thay đổi <10% và vẫn đảo chiều là bác bỏ vai trò trực tiếp theo r2, còn lại chưa kết luận. Báo riêng tầng G0 cố định và chuyển tầng sau tái nối để thấy thay đổi thành phần. Đối chứng 1170 chỉ mô tả độ nhạy nếu được duyệt. Không dùng nó thay phép chính. Bốn khối không đủ cho tuyên bố xác nhận.

FACT là đối chiếu thăm dò tác động gộp của toàn phép tái nối trên G0 này. Báo hiệu δ ghép theo khối và bậc G0, cả dấu, độ lớn và độ ổn định. Không có tiêu chí đạt/trượt H1 nhân quả riêng cho FACT trong r2. Vì đổi đồng thời tự nối, đối xứng, liên thông và đường đi, không định danh được đóng góp riêng của từng thành phần hoặc lan truyền qua vector quan hệ. Không áp ngưỡng WN18RR hay đặt ngưỡng mới cho FACT. Không pooling, không thay P5.

### §§4.1–4.2 và 5 · Phép dựng và nghiệm thu
E3 ext_20261221_v1, FACT S1 và WN18RR. CPU Python 3.12.10 NumPy 2.5.5 PyArrow 26.0.1, -B, cấm -O. Kiểm 55343/55343 hash role, băm lại từng ID UTF-8 SHA-256 không salt, 0–7/8–b/c–f. Fit/cal/eval FACT 5192/2689/2631, WN 20213/10100/10246. Khối 0–7/8–11/12–15, không tách cặp. Xác minh 16 receipt mỗi KG, chỉ dùng hợp đích random/degree khối 12–15, bảo vệ 95/96 gồm 25/23 eval. Dùng cấu trúc và ID, không dùng kết quả. Theo thứ tự từ điển, random.Random(20261222) đặt lại từng KG.

FACT thay chỉ tiêu r2 bất khả thi bằng 429 tự nối và 377 cặp, còn nguyên 2 và 8 chạm đích. Cho phép chu trình ≥3 thay ghép cạnh thường khi 393 tự nối thuộc nhãn chỉ có tự nối. Áp dụng chu trình cho mọi nhóm ≥3 như mã, mỗi lần xáo bản sao danh sách đã sort. Singleton chọn cạnh đơn hợp lệ đầu tiên. K=2 dừng. DFS nhãn 26 trước, còn lại greedy, ưu tiên đối tác đối xứng rồi thứ tự từ điển, 4 đỉnh khác nhau. occ là đa tập dyad hiện thời, trừ cả hai cạnh tháo, cộng cả hai cạnh thêm, có thể tái dùng dyad đã hết cạnh nhưng cuối cùng mọi dyad mới phải chưa từng có ở G0. Khóa mid 432, 4 DFS và 192 greedy, gross 824, hai lượt tái dùng 122→124 và 185→193. WN giữ 585 swap cũ, loại thành phần cặp có đích hoặc lặp khác, ghép cùng nhãn và rollback cả lượt lỗi, xáo tại chỗ, 4 cạnh lẻ ghép cạnh đơn hợp lệ đầu tiên. used giữ tất cả dyad G0 và dyad mới đã nhận, kể cả khi tháo cạnh G0, chỉ hoàn tác phần thử bị hủy. Khóa thêm 3077 swap.

Mã dưới bắt buộc dừng nếu sai bất kỳ số liệu hoặc SHA. Thứ tự tuple là số cạnh đích, bộ ba gốc thay ròng, ID tác động, ID tác động eval, đích đổi tập đúng 2-hop, tự nối loại, cặp tách, ID d>u chuyển d=u, số chuyển thuộc eval.
FACT (671,822,1047,268,36,429,377,653,164)
WN đối chứng (472,1170,2340,618,12,0,1170,2340,618)
WN chính (472,7324,9258,2333,30,0,7320,9250,2328)
Cấm đổi cạnh chạm đích, sai bậc vào/ra từng quan hệ, trùng, tự nối hay đối xứng mới, va chạm dyad xuyên nhãn. Xác minh N2 là hợp láng giềng vô hướng của láng giềng trừ N1 và chính ID. Giữ N1 không loại trừ lan truyền. Hash JSON UTF-8 bộ ba sort dạng đặc, không BOM/newline. Các chốt cấu trúc không chứng nhận khoa học.

### §§4.4, 6 · Tài nguyên và dừng
Giữ 7 nhánh edge_keyed, seed 13/37/101, 400 epoch FP64 dim 64. Bốn khối × 3 × 7 × 2 KG = 168 mô hình, khoảng 3,8 giờ và 2,2 GB. Đối chứng 1170 chỉ dựng RAM. Nếu duyệt chạy thêm và dùng chung Base/FullRetrain nguyên pin, thêm 2 nhánh Edge × 4 × 3 = 24 mô hình, tổng 192. Từ 8 lô WN base 12 mô hình, 115,783 s/mô hình và 20,776 MB/mô hình cho 46,31 phút và 0,499 GB. Từ 8 lô growth 24 mô hình, 113,130 s cho 45,25 phút, 0,548 GB do có thêm ID. Dự toán khoảng 45–46 phút và 0,5 GB riêng, chưa tính CPU edge_keyed. Không đo mới.

Áp dụng đầy đủ r2 §4.4 và Gate 1 §6. Dừng ngay nếu NaN/Inf ở E, R hoặc loss, kernel ≥1,5 s, lệch bit E/R/loss fixture slot_indexed ba seed bằng nhau với engine.py, sai bậc hoặc trộn neg_mode. Dừng lượt nếu lệch hash/chốt, hết phương án hợp lệ hoặc thiếu RAM/đĩa. Lỗi hash, kiểm tra dung lượng, crash producer, parity hoặc invariant không khắc phục được trong tối đa hai vòng thì dừng và báo chủ sở hữu, không nới ngưỡng hay đổi seed. 
Trước pilot 20 epoch phải có review độc lập triển khai, kiểm tra parity, RAM, Git cô lập và đĩa trống ≥10 GB, phê duyệt riêng. Mã dựng và kiểm tra bắt buộc nằm trong graphs_p3.py.
