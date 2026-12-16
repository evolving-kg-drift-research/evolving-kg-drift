# M2 · Đo drift khi đồ thị tăng trưởng

15/12/2026 · Phân tích thứ cấp trên Dev, trước W7. Chưa thay đổi protocol hay phê duyệt thí nghiệm mới.

## Kết quả có thể đưa vào báo cáo

Trong sàng lọc A1 ở d=64, học lại độc lập với nền sáu cặp cùng snapshot cho kết quả khác nhau theo cơ chế đối chứng. Không ô nào trong 16 ô học lại trên KG bất biến có khoảng tin cậy nằm hoàn toàn ngoài dải 2–9%. Điều này chưa chứng minh tương đương. Cả bốn ô trượt rõ đều thuộc đối chứng tăng trưởng, trong đó một ô là trung bình phụ thuộc. Tại T02→T03 với tăng trưởng theo bậc, tỷ lệ vượt Q95 ở bậc 3–5 là 21,56% (18,87–24,52%), ở bậc ≥6 là 0,27% (0,04–1,72%). Gộp theo bậc có thể che hai sai lệch ngược chiều. Chưa xác định nguyên nhân riêng của từng sai lệch.

[Bảng hiệu chuẩn](../outputs/m2_b51_a1_screening_20261213/gate1_calibration_cis.csv) · [Đính chính và giới hạn kiểm chứng](M2-B5-1-A1-Closure-Dev.md). Chạy lại từ thư mục gốc bằng `python -B research_notes/M2-B5-20261213/measurement/verify_a1_screening.py` ngày 15/12 xác nhận 4 ô trượt hiệu chuẩn và 10 tiêu chí trượt ở cổng thứ hai. Cổng thứ hai bao gồm độ nhạy và độ tin cậy panel. Đây là hai cổng Dev nội bộ của M2.

### Biến thiên còn lại sau khử hiệu ứng cố định

| Điểm | Truy vấn đổi điểm A / B | Tương quan A–B sau khử FE |
|---|---:|---:|
| SED⁺ | 12,05% / 12,85% | 0,754 |
| r có dấu | 100% / 100% | 0,837 |
| z theo MAD | 100% / 100% | 0,745 |
| Hạng | 100% / 100% | 0,624 |

[Panel Dev](../outputs/m2_b51_a1_screening_20261213/real_dev_within_fe_reliability.csv) gồm 249 truy vấn lặp trên hai chuyển tiếp. Dùng số tổng hợp đã lưu, chưa tái lập từ hàng gốc. Tương quan đo khả năng tái lập thứ tự biến thiên tuyến tính giữa hai lần đo. Hai replica có thể cùng mang sai lệch. Tỷ lệ đổi điểm không đo độ lớn có ý nghĩa. Chưa có bằng chứng r vượt các điểm khác trên dữ liệu độc lập.

## Dùng từng đại lượng đúng mục đích

1. Đo dịch chuyển δ bằng trung vị qua ba seed 13, 37, 101 của 1 trừ cosine sau căn tâm và căn chỉnh trực giao ngoài fold. Chỉ dùng thực thể tồn tại ở hai mốc và đạt chẩn đoán căn chỉnh.
2. Trừ trung vị nền tham chiếu đúng nhóm bậc để lấy r. Giá trị âm nghĩa là dịch chuyển nhỏ hơn trung vị nền. Giữ r để phân tích độ nhạy liên tục. SED⁺ chuẩn hóa phần dương theo MAD theo [protocol](../configs/protocol_v1.yaml), tiếp tục là thước đo chính đã quy định. Ở cấp truy vấn lấy trung vị trên các thực thể hỗ trợ duy nhất, đủ support.
3. Kiểm định khả năng phát hiện bằng cờ δ > Q95 của cùng nền. Trừ cùng trung vị ở hai vế giữ nguyên cờ. Do đó đổi sang r không sửa được lỗi hiệu chuẩn. SED⁺ ≥ 2 chỉ là chẩn đoán riêng.

## Thí nghiệm tiếp theo theo [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md)

- Chuẩn bị B1 trước. Ghép khởi tạo theo ID và các luồng ngẫu nhiên tương ứng giữa hai mốc (CRN), so với KG tăng trưởng tổng hợp cùng cơ chế ghép, loại thực thể đích khỏi nền. Đánh giá riêng tăng trưởng ngẫu nhiên và theo bậc. KG giống hệt với cùng luồng ngẫu nhiên dùng kiểm tra bất biến. A2 chỉ để chẩn đoán. Giữ tách biệt kết quả học lại độc lập và kết quả có ghép.
- Trước khi chạy, khóa thiết kế, số khối, CI và quy tắc dừng. Áp dụng toàn bộ D6–D10, gồm dải 2–9% từng nhóm, độ nhạy ở liều 50% đạt ≥50% gộp và ≥30% ở hub, AUROC ≥0,75 từng bậc, ≥50% truy vấn đổi điểm mỗi replica và tương quan sau khử FE ≥0,80. Không kết luận trượt rõ chỉ vì thiếu CI. Không đọc RR để chọn phương pháp.
- Chỉ chuyển B2 khi B1 trượt rõ. B2 dùng hiệu chuẩn độc lập theo ID và co rút Bayes thực nghiệm trên log khoảng cách, vượt phạm vi loại đích hiện hành. Nếu chưa đủ bằng chứng thì giữ BLOCKED. Chỉ chấm T07→T08 một lần sau khóa. Nếu chỉ CRN đạt, trình amendment trước khi dùng chính thức.
- Nếu đo hợp lệ nhưng [suy luận chín chuyển tiếp](M2-B5-3-phan-1-Dev.md) chưa đủ power, báo cáo mô tả, độ nhạy và đối chứng giả theo D10. Nếu không phép đo nào đạt, báo cáo giới hạn đo lường và dừng H1 xác nhận.

## Cơ sở phương pháp

- [Dubossarsky và cộng sự, 2017](https://aclanthology.org/D17-1118/) minh họa vai trò của đối chứng tương thích trong đo biến đổi embedding từ. Việc áp dụng cho KG ở đây là suy luận phương pháp.
- [Glasserman và Yao, 1992](https://doi.org/10.1287/mnsc.38.6.884) phân tích điều kiện giảm phương sai khi ghép nguồn ngẫu nhiên. Với chênh lệch hai đại lượng vô hướng, hiệp phương sai dương làm giảm phương sai chênh lệch nếu giữ nguyên phân phối biên. Không có bảo đảm tương tự tự động cho cosine sau căn chỉnh và lấy trung vị.
- [Link Prediction or Perdition, bản thảo 2026](https://arxiv.org/abs/2606.03365) nghiên cứu bất ổn do seed trong KGE. Các ngưỡng sàng lọc trong báo cáo này đến từ D6, chưa được các tài liệu trên xác nhận cho KG của dự án.
