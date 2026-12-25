# ROLE48 trên Dev T01/T02 · Kiểm chứng độc lập và quyết định D10

20/12/2026 · AMEND-2026-011 · GPU.7.2 Fresh · Đối chứng âm

**Dừng theo D10.** EB theo D6 trượt rõ ở hai ô bậc ≥6. Không phương án nào có cả 24 khoảng tin cậy nằm trong dải 2–9%. Không thay đổi D6–D10, chuyển ứng viên, mở T07 hay cấp chứng nhận G3.

## Phạm vi kiểm chứng

- [Thiết kế](../research_notes/M2-ROLE48-20261220/design.json) dùng hai mốc trái, hai họ tăng trưởng và hai lần lặp A/B. Mỗi tổ hợp có 48 khối. Mỗi khối có 7 cặp × 2 đồ thị × 3 seed, tổng 16.128 lượt và 2.688 cặp. Cặp chỉ số 6 là đánh giá chính. Các vị trí khác chỉ phục vụ chẩn đoán. Các lịch ngẫu nhiên mới dùng lại đồ thị Dev nên chưa kiểm tra khả năng khái quát sang thời gian mới.
- **EXECUTED** · hoàn tất khối cuối lúc 18:18:53 UTC+7. [Đăng ký GPU](../outputs/role48_dev_20261220_gpu_fresh_v1/registration.json) có SHA-256 `3b0c42982ff0a12c992a95c0a79f3fd20e154f3442bf83aece618b1e66a32d0e`.
- **VERIFIED trong phạm vi chỉ định** · chạy riêng `role48_gpu.py verify-archive` xác nhận 770 tệp và 384 hồ sơ khối. [Phân tích](figures_c/role48_dev_20261220_gpu_fresh_v1/REPORT.md) kiểm tra lịch, mã đầu vào, dữ liệu GPU và 16.128 mã băm trọng số thực thể phân biệt. Cả 6.594 mô hình ở 157 khối T01 có đối ứng CPU khớp từng bit. Không cộng CPU vào mẫu và chưa kiểm chứng chéo CPU cho 227 khối còn lại.
- [Manifest phân tích](figures_c/role48_dev_20261220_gpu_fresh_v1/manifest.json) có SHA-256 `e66da2f1bbed9530b83cb3b50e322e7c1e43c6556baaaab2f1330d161e988ed4`. Đã đối chiếu mã băm đầu ra và tính lại độc lập từ `observations.npz` bằng NumPy, không gọi hàm thống kê của pipeline. Khớp 120 tỷ lệ và khoảng Wilson, 480 hiệu và khoảng ghép cặp, 4 p hiệu chỉnh cùng số lần hoán vị đồng thuận. Phạm vi này chưa bao gồm viết lại thuật toán huấn luyện hoặc căn chỉnh.
- Với tỷ lệ p, phương sai mẫu giữa 48 khối s² và n ID mỗi khối, dùng N = 48 × min(n, p(1−p)/s²) khi s > 10⁻¹². Hai nghiệm của N(p−q)² = 2,01174051² q(1−q) là biên Wilson. Hiệu ghép cặp dùng t với 47 bậc tự do. Không coi các ID trong cùng khối hay bảy lượt xoay là độc lập.

## Kết quả chính

| Phương pháp | Đạt | Chưa kết luận | Trượt rõ | Tỷ lệ trung bình ở bậc 0–2 | 3–5 | ≥6 |
|---|---:|---:|---:|---:|---:|---:|
| B1 | 14 | 7 | 3 | 4,93% | 5,24% | 12,77% |
| Trọng số đều theo nhóm | 13 | 10 | 1 | 4,33% | 3,93% | 9,85% |
| QR | 15 | 9 | 0 | 5,27% | 6,36% | 7,10% |
| **EB theo D6** | **4** | **18** | **2** | **5,14%** | **4,50%** | **3,28%** |
| EB theo nhóm | 4 | 20 | 0 | 4,98% | 4,96% | 4,90% |

Ba cột cuối là trung bình không trọng số qua tám tổ hợp ở vị trí chính. Quyết định dựa trên [từng ô](figures_c/role48_dev_20261220_gpu_fresh_v1/cells.csv). Ví dụ, EB theo nhóm gần 5% ở cả ba nhóm nhưng cả tám ô bậc cao đều chưa kết luận.

| Ô EB trượt rõ | Số cờ | Tỷ lệ | Khoảng 95% | Khối có cờ | Trung bình xoay 7 vị trí |
|---|---:|---:|---:|---:|---:|
| T01 degree A, ≥6 | 2/624 | 0,321% | 0,054–1,863% | 1/48 | 3,18% |
| T02 degree B, ≥6 | 6/1.104 | 0,543% | 0,224–1,310% | 5/48 | 3,69% |

Cả hai cận trên dưới 2%. EB gắn quá ít cờ theo chuẩn đã đăng ký. Chưa có can thiệp dương để suy ra mức bỏ sót drift thật. Hai ô này khác hai ô T02 random A bậc thấp và trung trong [lượt cũ](B2-2-20261220.md). Kết luận trượt lặp lại, vị trí trượt thay đổi.

## Cơ chế và độ bất định

**1. Chưa tái lập được sai lệch có hệ thống của vị trí đánh giá.** [Kiểm định chính](figures_c/role48_dev_20261220_gpu_fresh_v1/primary.csv) chuẩn hóa sáu đại lượng trong mỗi lần lặp, hoán vị chung vị trí trong từng khối 50.000 lần với seed 4820261220. Lấy p lớn hơn giữa A và B cho từng hướng rồi hiệu chỉnh tám phép thử. T01 random có p nhỏ nhất 0,8366. Ba bối cảnh còn lại có p = 1. Đáng chú ý, T02 degree có hiệu A +0,402 và B −0,341. Hai hiệu ngược hướng dù p một phía riêng lẻ đều dưới 0,007 theo hướng tương ứng. Chỉ 9/24 đối chiếu đồng dấu, p = 40.136/50.001 = 0,8027. Dữ liệu mới không củng cố tín hiệu 21/24 của [phân tích hậu nghiệm trước](B2-2-role-audit-20261220.md). Chưa thể kết luận các vị trí tương đương.

**2. Gộp nhóm giải thích một phần lỗi B1.** T01 dùng chung phân bố cho 250, 33 và 13 ID. T02 tách bậc thấp, gộp 60 và 23 ID còn lại. Khi giữ cách loại ID và chỉ chia đều trọng số giữa các nhóm cùng nguồn tham chiếu, tỷ lệ bậc cao giảm 1,84–5,36 điểm phần trăm ở cả tám tổ hợp. Tám khoảng ghép cặp đều dưới 0, cả tám khoảng tương tác với vị trí đều chứa 0. Tuy nhiên tỷ lệ xoay bậc cao vẫn trung bình 9,71%, và T02 degree A vẫn trượt rõ. Đổi trọng số đơn thuần chưa đủ. Các [đối chiếu cơ chế](figures_c/role48_dev_20261220_gpu_fresh_v1/effects.csv) có tính mô tả, chưa hiệu chỉnh đa kiểm định.

**3. EB đảo chiều lỗi ở bậc cao.** Trung bình xoay bậc cao của B1 là 12,79%, EB là 3,27%. EB giảm 7,29–12,50 điểm phần trăm so với B1 ở từng tổ hợp. Hai ô EB trượt có tỷ lệ xoay cao hơn đáng kể về độ lớn so với vị trí chính, nhưng ở T01 random cả A và B chỉ đạt khoảng 1,8% khi xoay. Do đó cần khảo sát đồng thời độ nhạy theo khối và sự phù hợp của mô hình phương sai gộp. Chưa cô lập được tác động riêng của phương sai, biến đổi log hay việc dùng sáu khoảng cách của chính ID. Không dùng trung bình xoay để thay thế quyết định chính.

**4. Độ chính xác vẫn hạn chế.** Bậc cao chỉ có 13 hoặc 23 ID mỗi khối. Tại T02 degree A, B1 có 1.104 quan sát danh nghĩa nhưng cỡ mẫu hiệu dụng xấp xỉ 180 trước điều chỉnh t. Với EB, hai lần lặp cùng bối cảnh này cho 8,15% và 0,54%. Tăng số khối giúp ước lượng độ bất định nhưng không bảo đảm tỷ lệ nằm trong dải.

## Hướng nghiên cứu sau khi dừng

Nếu được phê duyệt cho nghiên cứu mới, ưu tiên mô phỏng độc lập có cụm theo khối và phụ thuộc theo ID. Thay đổi riêng từng yếu tố gồm mức gộp phương sai, việc dùng dữ liệu của ID đích và độ dày đuôi theo bậc. Đăng ký trước tiêu chí toàn bộ 24 ô, xác suất trượt ở ít nhất một ô và độ nhạy với can thiệp dương. QR là đối chứng đáng nghiên cứu vì 15 ô đạt và không ô nào trượt rõ, nhưng 9 ô chưa kết luận vẫn ngăn tuyên bố đạt. Không dùng chính ROLE48 để chọn ngưỡng, tăng mẫu nối tiếp hay đổi ứng viên trong lượt hiện tại.
