# Độ trôi biểu diễn và nhiễu huấn luyện lại trên đồ thị tri thức tiến hóa

*An Empirical Study of Representation Drift and Retraining Noise in Evolving Knowledge Graphs*

**Bản thảo C · 16/12/2026 · Kết quả Dev.** [Quyết định phạm vi](../docs/SCOPE_C.md) giới hạn báo cáo ở chất lượng dữ liệu và tính hợp lệ của phép đo. Chưa đánh giá hiệu năng hỏi đáp.

## Tóm tắt

Trên ba đồ thị Dev, khi học lại cùng dữ liệu, dịch chuyển trung bình ở bậc 0–2 lớn hơn ba lần nhóm bậc ≥6. Với can thiệp ở liều 50%, độ nhạy gộp quan sát được là 18,75–48,44% ở A1 và 84,38–100% ở B1. Tuy vậy, **B1 trượt sàng lọc** vì 7 trong 36 ô hiệu chuẩn có khoảng tin cậy nằm hoàn toàn ngoài dải 2–9%. Sáu ô thuộc nhóm bậc ≥6. Cả hai phương pháp đều chưa đủ bằng chứng để dùng ngưỡng phát hiện chung cho mọi nhóm bậc và quy mô đã thử.

## 1. Dữ liệu và giới hạn sử dụng

Hệ thống lưu riêng thời gian hiệu lực của sự kiện, thời điểm bằng chứng có thể quan sát và thời điểm thu thập. Snapshot chỉ nhận bằng chứng và ánh xạ thực thể có sẵn tại mốc cắt. Parquet là dữ liệu chuẩn. Neo4j phục vụ truy vấn và đối chiếu.

[Báo cáo 4.13](../docs/audit/S413-V2-A-20261214/VERDICT.md) ghi nhận 8.851 FactVersion theo D19. [Báo cáo đối chiếu 4.18](../outputs/m1_s418_production_20261214/parity_report.json) ghi 4.686 nút và 27.409 cạnh. [Hồ sơ G1 và G2](../docs/PROGRESS.md) ghi G1 đạt theo chứng nhận (`evaluated_count = 10.783`). Đối với G2, bản gán nhãn đơn người chấm `owner_v1` (`99` bài Pool A/B với `426` bộ ba chuẩn + `122` mục Pool C–F; [báo cáo kiểm toán G2](../docs/audit/G2-OWNER-V1-20261216/REPORT.md), [JSON chấm điểm](../outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216/g2_owner_v1_score_report.json)) cho kết quả trên khung không thiên lệch Pool A (80 bài, T10 Canonical KG): Precision `57,34%`, Recall `32,93%`, F1 `41,84%` (theo trọng số Horvitz-Thompson trên `N = 2.603` bài: `P_HT = 56,61%`, `R_HT = 35,73%`, `F1_HT = 43,81%`); các pool kiểm chứng đạt `entity_link = 70/70 (100%)`, `temporal C+D = 60/63 (95,24%)`, `copy F = 19/20 (95,00%)`, `supported C = 27/30 (90,00%)`, `supported D = 33/40 (82,50%)`, và `rejection_correct E = 21/32 (65,62%)`. Trạng thái G2 hiện giữ ở `SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION` (chưa cấp chứng nhận G2 `PASS` do còn chờ phân xử kép 54 đơn vị và chưa khóa phụ lục ngưỡng số G2). Đây là trạng thái của pipeline dữ liệu Production; A1 và B1 được chạy trên dữ liệu Dev nên các kết quả M2 dưới đây chỉ áp dụng cho thí nghiệm Dev.

## 2. Phương pháp

A1 huấn luyện TransE-L2 ở 64 chiều với ba seed 13, 37 và 101, tách luồng ngẫu nhiên giữa hai lần học. Sau căn tâm và căn chỉnh Procrustes trực giao ngoài fold, lấy trung vị ba khoảng cách 1 trừ cosine. Nền tham chiếu dùng sáu cặp khác seed trong cùng snapshot ở hai đầu, phân nhóm theo bậc và loại ID đích. Điểm r bằng khoảng cách trừ trung vị nền. SED⁺ chuẩn hóa phần dương theo MAD. Cờ phát hiện yêu cầu khoảng cách lớn hơn phân vị 95% của nền.

## 3. Nhiễu khi học lại cùng đồ thị

Mỗi ô là trung bình đều của 16 giá trị `delta_mean` trong [các khối đối chứng âm](../outputs/m2_b51_a1_screening_20261213/neg_control_blocks.csv), lọc `control=invariant_retrain`. Mỗi hàng dùng đồ thị đầu ở cả hai phía. Đơn vị là khoảng cách cosine sau căn chỉnh.

| Đồ thị giữ nguyên | Bậc 0–2 | Bậc 3–5 | Bậc ≥6 |
|---|---:|---:|---:|
| T01 | 0,2032 | 0,1143 | 0,0638 |
| T02 | 0,2855 | 0,1820 | 0,0720 |
| T05 | 0,3077 | 0,1768 | 0,0859 |

Ở cả ba mốc, trung bình nhóm bậc 0–2 lớn hơn ba lần trung bình nhóm bậc ≥6. Chênh lệch mô tả này cho thấy một ngưỡng khoảng cách chung có thể gây sai lệch theo bậc. Chưa thể quy nguyên nhân cho riêng số cạnh của thực thể.

## 4. Hiệu chuẩn và phát hiện thay đổi

Với A1, [bảng hiệu chuẩn](../outputs/m2_b51_a1_screening_20261213/gate1_calibration_cis.csv) ghi nhận bốn khoảng tin cậy tách hẳn khỏi dải Dev 2–9%. Ba ô thành phần dưới đây đều ở T02→T03. Ô thứ tư là trung bình phụ thuộc của ba mốc cho nhóm hub theo cơ chế tăng trưởng thiên lệch bậc.

| Cơ chế tăng trưởng | Bậc | Tỷ lệ vượt Q95 | Khoảng tin cậy 95% |
|---|---|---:|---:|
| Ngẫu nhiên | 3–5 | 17,19% | 14,75–19,94% |
| Thiên lệch bậc | 3–5 | 21,56% | 18,87–24,52% |
| Thiên lệch bậc | ≥6 | 0,27% | 0,04–1,72% |

Trên [đối chứng dương đã đính chính](../outputs/m2_b51_a1_closure_20261213/gate2_detection_cis.csv), độ nhạy gộp ở liều 50% trải từ 18,75% tới 48,44% qua sáu tổ hợp mốc và họ. Bốn tổ hợp có cận trên dưới 50%. Hai tổ hợp còn lại có khoảng cắt ngưỡng. Ở riêng nhóm hub T05→T06 thiên lệch bậc, 0/64 mục tiêu được phát hiện nhưng thiếu khoảng hợp lệ nên chưa thể kết luận theo quy tắc sàng lọc.

## 5. B1 · Ghép nguồn ngẫu nhiên và hiệu chuẩn trên đồ thị tăng trưởng

B1 dùng cùng bộ Dev với A1. Từng cặp huấn luyện ghép khởi tạo theo ID và các luồng ngẫu nhiên theo vị trí rút. Nền gồm sáu lần tăng trưởng độc lập, mỗi lần có hai mô hình cho từng seed. Thành phần mới tách khỏi các nút cũ, giữ số gia nút và cạnh theo quan hệ. Đối chứng dương hoán đổi đuôi cùng quan hệ, giữ bậc và chọn 12 mục tiêu mỗi khối. Liều 50% được làm tròn lên theo số cạnh. Một ID có thể xuất hiện ở nhiều khối.

Ba chuyển tiếp × hai họ tăng trưởng × hai replica × 16 khối tạo thành 192 khối. Mỗi khối gồm 45 lượt huấn luyện. [Kết quả từng khối](../outputs/b1_dev_screen_20261215_v1/blocks.json) và [các khoảng tin cậy](../outputs/b1_dev_screen_20261215_v1/summary.json) được lưu riêng. Các dải dưới đây là cực trị của bốn ước lượng điểm trên mỗi chuyển tiếp, gồm hai họ và hai replica. Các dải này không phải khoảng tin cậy.

| Chuyển tiếp | Độ nhạy gộp | Độ nhạy bậc ≥6 | AUROC định vị bậc ≥6 | Tỷ lệ báo trên nền bậc ≥6 |
|---|---:|---:|---:|---:|
| T01→T02 | 84,38–90,63% | 64,06–81,25% | 0,932–0,989 | 7,69–18,27% |
| T02→T03 | 91,67–94,27% | 82,81–93,75% | 0,963–0,989 | 4,89–15,49% |
| T05→T06 | 98,96–100% | 96,88–100% | 0,979–0,994 | 0,13–0,39% |

**Bảy ô trượt hiệu chuẩn.** Mỗi ô dùng 16 khối với khoảng Wilson điều chỉnh theo phương sai giữa khối. Mỗi replica được đánh giá riêng.

| Mốc đầu | Họ | Replica | Bậc | Vượt Q95 | Khoảng 95% |
|---|---|---|---|---:|---:|
| T01 | Thiên lệch bậc | A | ≥6 | 17,31% | 10,59–27,01% |
| T01 | Thiên lệch bậc | B | ≥6 | 18,27% | 11,09–28,61% |
| T02 | Ngẫu nhiên | A | 3–5 | 0,63% | 0,21–1,85% |
| T05 | Thiên lệch bậc | A | ≥6 | 0,26% | 0,06–1,04% |
| T05 | Thiên lệch bậc | B | ≥6 | 0,39% | 0,12–1,24% |
| T05 | Ngẫu nhiên | A | ≥6 | 0,13% | 0,02–0,83% |
| T05 | Ngẫu nhiên | B | ≥6 | 0,13% | 0,02–0,83% |

Trong 36 ô hiệu chuẩn, 14 ô có khoảng nằm trong dải và 15 ô chưa đủ bằng chứng. Độ nhạy gộp và độ nhạy hub đều có 11/12 ô nằm trong vùng yêu cầu. AUROC có 26/36 ô trong vùng yêu cầu. Các ô còn lại của ba chỉ tiêu đó chưa kết luận được. Cả 12 ô lan truyền xa khác quan hệ đều chưa kết luận được. Chưa đo độ tin cậy trên panel thật.

## 6. Kết luận và khả năng tái lập

**RQ1.** Nhiễu học lại khác nhau theo bậc ngay khi KG giữ nguyên. **RQ2.** B1 nhận diện tốt hơn các can thiệp mạnh trong các cấu hình đã thử, nhưng tỷ lệ báo nền của hub quá cao ở T01 và quá thấp ở T05. Xếp hạng đúng mục tiêu và đặt ngưỡng báo ổn định là hai yêu cầu riêng. So sánh A1–B1 mang tính mô tả vì đồng thời đổi cách ghép ngẫu nhiên, nền và mẫu can thiệp. Chưa thể quy phần chênh lệch cho riêng CRN hay suy rộng sang thay đổi ngữ nghĩa thực.

Đợt [B1 Dev](../outputs/b1_dev_screen_20261215_v1/manifest.json) chạy từ 18:06:31 ngày 15/12 đến 05:27:37 ngày 16/12/2026 (UTC+7), khoảng 11 giờ 21 phút với 10 worker. Verifier gốc ở tiến trình mới báo lệch hash đồ thị can thiệp vì thứ tự duyệt tập quan hệ phụ thuộc tiến trình. [Hồ sơ kiểm chứng](../docs/audit/M2-B1-20261216/REPORT.md) ghi cách khôi phục thứ tự và đối chiếu toàn bộ 192 khối. Đây là kiểm chứng từ checkpoint, chưa chứng minh huấn luyện lại sẽ trùng từng byte. Dừng ở sàng lọc Dev với `CLEAR_FAIL`. Không chứng nhận G3, không chuyển B2 hay QA.

[Hồ sơ A1](M2-B5-1-A1-Closure-Dev.md) ghi 894 lượt train, tổng thời gian hai phiên khoảng 1,19 giờ với phiên đầu do chủ dự án báo lại. Kiểm tra từ thư mục gốc bằng `python -B research_notes/M2-B5-20261213/measurement/verify_a1_screening.py`. Bộ kiểm chứng đọc lại artifact, không huấn luyện lại mô hình. Các tiêu chí dựa trên panel trong kết luận A1 gốc chỉ là kiểm tra lịch sử, chưa có kết luận về QA trong C.
