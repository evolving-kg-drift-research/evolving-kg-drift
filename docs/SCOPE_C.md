# Phạm vi C · Độ trôi biểu diễn và nhiễu huấn luyện lại

**Chốt ngày 15/12/2026** theo [AMEND-2026-008](../amendments/AMEND-2026-008.yaml). Báo cáo hiện tại tập trung vào M1 và M2. Chỉ xem xét phương án B khi đã chốt bản C và còn thời gian. Không dành trước thời gian cho B.

Tên làm việc bằng tiếng Anh là *An Empirical Study of Representation Drift and Retraining Noise in Evolving Knowledge Graphs*. Dùng [bản thảo C](../reports/REPORT_C.md) để viết tiếp. Bộ LaTeX cũ và PDF trong `reports/report_latex_final/` thuộc đề cương đầy đủ, chưa dùng để nộp C.

## Hai câu hỏi cần trả lời

1. Khi học lại cùng KG bằng các seed khác nhau, độ dịch chuyển sau căn chỉnh phân bố thế nào theo bậc thực thể?
2. Khi KG tăng trưởng, phép đo có giữ được tỷ lệ báo trên đối chứng âm trong dải đã định và định vị được thực thể bị can thiệp hay không?

## Công việc còn lại theo thứ tự

M2 dùng [runner và verifier B1 Dev](M2_B1_DEV.md) cho chặng sàng lọc liều 50%. Đây là kiểm tra có đối chứng trên Dev. Không tự động mở chặng quyết định, QA hay B2.

| Việc | Bằng chứng cần bàn giao | Điểm dừng |
|---|---|---|
| 1. M1 · Chốt chất lượng dữ liệu | Đối chiếu manifest snapshot, parity và certificate G1. Hoàn tất gán nhãn, phân xử và ghi kết luận G2 theo quy trình hiện hành. | Không mở rộng corpus hoặc ontology. Nếu G2 chưa đạt, chỉ báo cáo bằng chứng Dev trong phạm vi hợp lệ, ghi rõ giới hạn Production. |
| 2. M2 · Hoàn thiện bằng chứng A1 | Tóm tắt KG theo thời gian, nhiễu cùng snapshot theo bậc, chẩn đoán trước/sau căn chỉnh khi có dữ liệu so sánh được. Đối chiếu [A1 đã đính chính](../reports/M2-B5-1-A1-Closure-Dev.md). | Ghi rõ dữ liệu Dev, seed, số khối, CI và giới hạn. Không chạy lại lịch sử chỉ để tìm kết quả đẹp hơn. |
| 3. M2 · Một ứng viên tiếp theo là B1 | Theo [thiết kế B1](../reports/M2-B1-literature-and-design-20261215.md), chốt trước quy tắc ghép RNG, mẫu hiệu chuẩn độc lập, CI, ngân sách và điểm dừng. Kiểm thử trước khi chạy Dev. Đối chiếu A1 và B1 trên điều kiện tương thích. | Ghi đạt, trượt rõ, chưa đủ bằng chứng hoặc chưa chạy theo thực tế. Không tự chuyển B2 hay mở thêm vòng tối ưu. Nếu dừng ở A1, ghi rõ báo cáo chỉ có bằng chứng A1 và chưa so sánh B1. |
| 4. Đóng báo cáo | Hoàn chỉnh hai câu trả lời, bảng kết quả theo bậc và cơ chế tăng trưởng, chi phí, nguồn dữ liệu, lệnh tái lập và giới hạn. Kiểm tra từng số với artifact, kết xuất và rà soát bản nộp C. | Đóng khi mỗi kết luận đều có chứng cứ tương ứng, phân biệt Dev với Production và ghi rõ các kiểm tra chưa thực hiện. Kết quả âm hoặc bất định vẫn được báo cáo. |

## Ranh giới khoa học

- Giữ TransE-L2, seed 13/37/101, centered Procrustes, LTO, δ, r, SED⁺ và cờ δ > Q95. Báo riêng calibration, độ nhạy, AUROC theo bậc và tính tái lập. Giữ nguyên ngưỡng, quần thể và [protocol v1](../configs/protocol_v1.yaml).
- **B1 là thí nghiệm M2 trong C.** Ghép nguồn ngẫu nhiên và nền tăng trưởng thay đổi đại lượng tham chiếu. Chưa phê duyệt thay nền chính trong Production.
- Dữ liệu panel Dev đã có chỉ dùng cho chẩn đoán độ lặp của phép đo theo [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md), không đọc RR để chọn thước đo. Thiếu panel hoặc CI thì tiêu chí tương ứng chưa được chứng minh. Không tuyên bố qua toàn bộ D6, G3 hay H1 từ kết quả một phần.
- Đóng bản C không mở W7/W8. Giữ nguyên mọi chốt truy cập, tính bất biến và kỷ luật từng stage. Không dùng runner gộp `scripts/run_m2_m3_m4_prod.py` làm lệnh chạy C.

## Chỉ mở B sau C nếu còn thời gian

B bổ sung **QA đa bước mô tả** với Arm A (Frozen) và Arm B (Updated), dùng truy vấn lặp, universe và OOV đã đăng ký. Báo cáo MRR, Hits@K và biến thiên theo thời gian khi dữ liệu đủ điều kiện. Chỉ liên hệ với drift khi phép đo hợp lệ. Giữ bản C độc lập, lưu phần B thành phụ lục riêng. Không tự chạy stage tiếp theo.

Arm C, Path, Auditor, QLoRA, B2, kiểm định xác nhận H1/H2/H3a, TWFE, WCB và locked run nằm ngoài cả hai bản rút gọn. Giữ mã, tài liệu và artifact cũ để truy nguyên. Không coi chúng là đầu việc tồn của C.
