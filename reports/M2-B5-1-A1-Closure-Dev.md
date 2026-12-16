# M2-B5.1 · Kết thúc sàng lọc A1 trên Dev · 13/12/2026

**Dừng A1 ở d=64. CLEAR_FAIL_BOTH_GATE1_AND_GATE2.** D10 cho phép chuẩn bị CRN. Chưa chạy Stage 2, d=32, CRN hoặc T07→T08. Không sử dụng RR hay kiểm định H1. Không suy rộng sang mọi khởi tạo độc lập hoặc Production.

[Phụ lục](../outputs/m2_b51_a1_closure_20261213/addendum.json) · [Gate 2 đính chính](../outputs/m2_b51_a1_closure_20261213/gate2_detection_cis.csv) · [Manifest](../outputs/m2_b51_a1_closure_20261213/manifest.json) · [Kết quả gốc](../outputs/m2_b51_a1_screening_20261213/verdict_summary.json)

## Đối chiếu độc lập

Chạy `python research_notes/M2-B5-20261213/measurement/verify_a1_screening.py` để đọc lại. Bộ kiểm chứng không import runner hoặc hàm CI của runner. Kiểm tra hash thiết kế, manifest gốc và artifact. So khớp 48 checkpoint khối với 576 dòng âm, 384 dòng dương và 240 dòng chẩn đoán. Tính lại 48 khoảng Gate 1, 24 khoảng độ nhạy và 24 khoảng AUROC. Mỗi ô có 16 khối. Wilson dùng cỡ mẫu hiệu dụng min(16n,16p(1−p)/s²) và t₁₅ thay z sau rút gọn. AUROC dùng khoảng t theo khối. Tính theo quy ước trung bình đều ba chuyển tiếp của runner. Bốn lỗi Gate 1 có một dòng tổng hợp phụ thuộc các dòng thành phần.

| Cổng | Kết quả sau đối chiếu |
|---|---|
| 1 | 4 khoảng tách khỏi [2%,9%]. Bậc 3–5 ở T02→T03 đạt 17,19% và 21,56%. Hub growth_degree đạt 0,27% và trung bình ba cặp đạt 0,09%. |
| 2 | 4 lỗi độ nhạy gộp, 3 lỗi độ nhạy hub, 2 lỗi tỷ lệ truy vấn thay đổi và 1 lỗi tương quan within-FE. Tổng 10. |
| Chưa xác định | T05→T06, degree, hub. 0/64 lượt mục tiêu, phương sai giữa khối bằng 0 nên không có CI hợp lệ. Không tính là đạt hoặc lỗi rõ. |

Bảng panel chỉ lưu số tổng hợp. Bộ kiểm chứng áp lại ngưỡng trên hai dòng SED⁺, chưa tái tạo từ 498 hàng gốc. 10.800 fold suy ra từ 240 tổ hợp × 45 fold theo kiểm tra của runner. Đã kiểm tra lại các cực đại theo tổ hợp, chưa tái dựng từng SVD. Không có lượt train mới.

## Đính chính và hồi quy

- **M2-B51-001 · HIGH.** Trong [runner](../research_notes/M2-B5-20261213/measurement/run_a1_screening.py), nhánh dùng điểm khi CI không hợp lệ đã gây lỗi thứ 11. Tái hiện bằng dòng T05 degree bucket_2 trong [CSV cũ](../outputs/m2_b51_a1_screening_20261213/gate2_detection_cis.csv). Thiết kế yêu cầu cận trên hợp lệ thấp hơn ngưỡng. Đã bỏ nhánh này cho độ nhạy và AUROC, chặn rho thiếu. Không ghi đè CSV lịch sử.
- **M2-B51-002 · MEDIUM.** Bộ đọc cũ chỉ kiểm tra hash, kích thước, biên chẩn đoán và tên phán quyết rồi lấy số lỗi từ verdict. [Bộ đọc mới](../research_notes/M2-B5-20261213/measurement/verify_a1_screening.py) tính lại từ khối và kiểm tra D10, chỉ cho phép đúng sai khác lịch sử nêu trên. [Hồi quy](../research_notes/M2-B5-20261213/measurement/test_a1_closure.py) gồm khối thiếu, số liệu thay đổi, độ lệch chuẩn bằng 0 và cận bằng ngưỡng. IMPLEMENTED/TESTED và kiểm chứng trên artifact Dev. Không chứng nhận Production.

## Thời gian và diễn giải

864 lượt đầu mất 4.125,20 giây theo thông tin chủ dự án cung cấp. Phiên tiếp tục từ 48 checkpoint ghi 156,74 giây cho 30 lượt cuối và xử lý kết quả. Tổng 4.281,94 giây, 1,1894 giờ, cao hơn khoảng 6,2% so với dự toán làm tròn 1,12 giờ. Manifest gốc chỉ ghi phiên cuối. Dự toán 41,72 giờ CRN chưa được đo thực tế.

Hub T01 random có AUROC SED⁺ 0,810, TPR@FPR5% 51,56% và độ nhạy Q95 4,69%. Có tín hiệu xếp hạng dù ngưỡng hoạt động kém. Ba con số chưa cô lập nguyên nhân. Trên panel hai chuyển tiếp, r có dấu thay đổi ở 100% truy vấn và ρ=0,8374, SED⁺ đạt 12,05% / 12,85% và ρ=0,7544. Đây là bằng chứng về độ tái lập trên Dev. Giữ riêng câu hỏi về tính hợp lệ. Khi có cấu trúc KG Production, so sánh A2−A1, B1−A2, B2−B1 theo D6–D10. H1 xác nhận vẫn bị chặn.
