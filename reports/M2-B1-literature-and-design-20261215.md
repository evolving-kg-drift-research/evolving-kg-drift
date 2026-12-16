# B1 · Đối chứng tăng trưởng khi đo dịch chuyển TransE

**Phần đã triển khai** được mô tả ở [hướng dẫn B1 Dev](../docs/M2_B1_DEV.md). Tài liệu dưới đây bao gồm cả đề xuất cho các chặng sau. Runner hiện tại giới hạn ở 16 khối, d64, liều 50%, B=6, không chấm panel thật.

15/12/2026 · Đề xuất Dev để thẩm định trước khi khóa thiết kế. [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md) chi phối sàng lọc. [Protocol](../configs/protocol_v1.yaml) vẫn quy định nền cùng snapshot, SED⁺ và phân tích độ nhạy bằng r.

## 1. Câu hỏi B1 thực sự trả lời

Khi ghép các nguồn ngẫu nhiên của việc học lại, một ID cũ dịch chuyển bao nhiêu so với các ID cùng nhóm bậc trong tình huống chỉ thêm một thành phần rời có quy mô và số cạnh từng quan hệ tương ứng?

Thành phần rời vẫn tác động qua vector quan hệ dùng chung, tập ứng viên âm và thứ tự tối ưu. Đó chính là các tác động toàn cục cần đưa vào nền. Nền này không đại diện đầy đủ cho tăng trưởng có liên kết vào hub cũ, xóa cạnh hay đổi ontology. Một điểm cao không tự xác định nguyên nhân. B1 thay cả cơ chế ghép và phân phối tham chiếu so với A1. Dùng A2 với cùng phép ghép và nền within6 để phân biệt hai thay đổi trong chẩn đoán. Không tuyên bố phân rã nhân quả.

## 2. Bằng chứng và giới hạn chuyển giao

| Nghiên cứu | Kết quả liên quan | Quyết định thiết kế |
|---|---|---|
| [Méroué, Gandon & Monnin, 2026, §§4–5](https://arxiv.org/pdf/2606.03365) | Trên bài toán dự đoán liên kết, TransE tương đối ổn định ở một số chỉ tiêu. Thay riêng khởi tạo, thứ tự triple hoặc lấy mẫu âm vẫn gây bất ổn. MRR tốt không bảo đảm dự đoán từng triple ổn định. | Giữ TransE-L2, ghi mức ghép thực tế từng luồng. Không dùng MRR chọn phép đo. Bài báo không kiểm định nền tăng trưởng. |
| [Schumacher và cộng sự, 2020](https://arxiv.org/abs/2005.10039) | Với năm thuật toán node embedding, độ chính xác phân loại tổng thể có thể ổn định dù nhãn dự đoán cho từng nút thay đổi. | Kiểm tra định vị theo ID và độ tin cậy trên cùng hàng truy vấn. Các mô hình trong bài khác TransE. |
| [Gallagher, Jones & Rubin-Delanchy, 2021](https://arxiv.org/abs/2106.01282) | Phân biệt sự ổn định giữa các nút tại một thời điểm và sự ổn định dọc thời gian của một nút dưới mô hình mạng động. | Đặt đối chứng dọc thời gian giữ các cạnh cũ. Bảo đảm lý thuyết về embedding phổ không chuyển trực tiếp sang TransE. |
| [Dubossarsky, Weinshall & Grossman, 2017](https://aclanthology.org/D17-1118/) | Đối chứng không có thay đổi ngữ nghĩa có thể tái hiện mẫu hình tưởng là thay đổi thực. | Ghép quy mô và số cạnh theo quan hệ, thay đổi cơ chế sinh topology để thử tính bền. Đây là phép vận dụng từ ngôn ngữ học. |
| [Glasserman & Yao, 1992](https://doi.org/10.1287/mnsc.38.6.884) | Hiệu quả của CRN phụ thuộc cách đồng bộ và đặc tính hệ thống. Với hai đầu ra vô hướng có phân phối biên cố định, phương sai hiệu giảm khi hiệp phương sai tăng. | Kiểm tra cả độ nhạy. Ép hai biểu diễn gần nhau có thể làm mất tín hiệu. Không có định lý đảm bảo cải thiện cho trung vị cosine sau Procrustes. |
| [Distribution-free inference with hierarchical data](https://arxiv.org/abs/2306.06342) | Dữ liệu lồng nhóm có thể vi phạm tính hoán đổi thông thường. | Coi những đánh giá dùng chung bộ hiệu chuẩn là cùng cụm. Q95 thực nghiệm của B1 chưa có bảo đảm 5% cho từng ID. Bài báo không xác nhận CI Wilson của dự án. |

## 3. Hai phép thử có khả năng bác bỏ B1

**Hiệu chuẩn.** [A1](../outputs/m2_b51_a1_screening_20261213/gate1_calibration_cis.csv) ở T02→T03 growth-degree ghi 21,56% tại bậc 3–5 và 0,27% ở hub. Dùng đúng họ tăng trưởng cho cả hiệu chuẩn và đánh giá, sinh độc lập. Báo riêng hai họ. Không chọn họ tốt hơn hậu nghiệm.

**Định vị.** [B4](M2-B4-ket-qua-Dev.md) với growth50 và SED⁺ cho AUROC định vị hub 0,635 và 0,696 trên hai chuyển tiếp, dưới mốc Dev 0,75 của D6. B4 dùng can thiệp khác B1 nên các số này chỉ cảnh báo rủi ro. Đánh giá ID bị can thiệp với ID không chạm cùng bậc trên cùng KG. Không thay bằng AUROC phân biệt hai KG. [Kết quả EB-log](M2-B5-1b-hoan-thien-thiet-ke-Dev.md) thuộc nhánh B2 thăm dò.

## 4. Thiết kế triển khai đề xuất

1. Viết runner Dev riêng, giữ nguyên A1. Tái sử dụng kiểm tra snapshot và hàm tạo phần mở rộng trong [runner A1](../research_notes/M2-B5-20261213/measurement/run_a1_screening.py#L177), kiểm tra [extension](../research_notes/M2-B5-20261213/measurement/planning/controls.py) với tổng hợp được phép. T01→T02, T02→T03 phát triển, T05→T06 kiểm tra quy mô. Không đọc topology tương lai để sinh đối chứng. Nếu số gia không khả thi trả INFEASIBLE. Không đổi dấu hoặc cắt số gia âm về 0.
2. Khóa trước danh sách miền RNG theo phiên bản, chuyển tiếp, họ, replica, khối độc lập, vai trò cal/eval, chỉ số mẫu và seed. Chỉ hai vế của cùng cặp ghép dùng chung miền học. Miền sinh topology riêng. Băm ID chuẩn, không ghép theo chỉ số hàng. Không dùng checkpoint của cal cho eval. Ghi hash đồ thị, mã, cấu hình, miền, checkpoint, fold và kết quả cùng provenance.
3. Chốt rõ mức ghép. [SplitStream](../scripts/m2_b3.py#L94) ghép luồng theo vị trí rút. [train_epoch](../src/kge/model.py#L123) xáo danh sách có độ dài khác nhau và lọc mẫu âm. Cùng seed không bảo đảm cạnh chung nhận cùng phía corruption hay cùng ID âm. Đề xuất đầu tiên là giữ cơ chế luồng đã có và đo tỷ lệ trùng phía, trùng ID âm được chấp nhận, thứ tự tương đối cạnh chung và số lần phải rút lại trên fixture. Gọi đúng là ghép luồng. Nếu muốn ghép từng triple, cần thiết kế riêng theo khóa epoch, triple, lần rút và kiểm tra phân phối biên. Không đổi cơ chế sau khi xem kết quả.
4. Từng mẫu hiệu chuẩn gồm một cặp base và growth độc lập với các mẫu khác, ba seed 13/37/101, d64, 400 epoch. Căn chỉnh OLS năm fold trên ID cũ, giữ mọi guard. Tính δ bằng trung vị ba khoảng cách cosine đã căn tâm. Chỉ tái sử dụng phần cross-time trong [align_and_score_within6](../research_notes/M2-B5-20261213/measurement/run_a1_screening.py#L403). Sáu cặp cross-seed của A1 không phải sáu mẫu tăng trưởng B1.
5. Lập ma trận Δ kích thước 6 × số ID cũ cho một họ và một khối. Với i, lấy toàn bộ Δ[b,j] trong nhóm bậc gốc tương ứng sau quy tắc gộp đã khóa, loại i ở mọi b. Kiểm tra số ID phân biệt, không nhân số ID lên sáu lần. Tham khảo [peer_sets và score](../scripts/m2_b4_scores.py#L24), đối chiếu chính sách gộp và epsilon trước khi dùng. B=3 chỉ phân tích độ nhạy. Tính r = δ − median, z = r/(hệ số MAD × MAD + ε), SED⁺ = max(0,z). Cờ phát hiện dùng δ > Q95, hòa không gắn cờ. Khóa quy ước phân vị trước chạy.
6. Trên eval, giữ cùng nền và đầu trái cho cặp rời và can thiệp. [Hàm can thiệp A1](../research_notes/M2-B5-20261213/measurement/run_a1_screening.py#L216) chỉ hỗ trợ liều 50%. Bổ sung liều một cạnh và 25% cho đối chiếu đầy đủ, khử trùng can thiệp sau làm tròn. Tách ID chạm trực tiếp, gần và xa theo D6. Lưu điểm từng ID và hàng panel đã băm, đủ để tính lại chỉ tiêu, không đưa RR vào runner.
7. Panel thật dùng hai replica có cal riêng và cùng support. Báo riêng kết quả mỗi họ. Trước khi chấm nội bộ phải khóa quy tắc tạo một biến giải thích cho KG thật nếu hai họ cho hai điểm. Không tự trung bình, không chọn theo H1. T07→T08 chỉ chấm một lần theo D9.

## 5. Kiểm thử trước huấn luyện

| Fixture | Điều kiện |
|---|---|
| KG giống hệt, toàn bộ RNG trùng | δ bằng 0 trong dung sai, không cờ. Không dùng phân phối toàn 0 để chuẩn hóa. |
| Hoán vị hàng đầu vào, thêm ID đứng trước ID cũ | Vector khởi tạo ID cũ giữ nguyên, báo mức ghép sau shuffle và lọc âm. |
| Growth-Random và Growth-Degree | Kiểm tra V, E, số cạnh từng quan hệ, không cạnh cũ bị đổi, không loop, trùng hay nút cô lập. |
| Cố ý dùng lại checkpoint hoặc miền giữa cal và eval | Dừng trước chấm. Phân biệt trùng nguồn ngẫu nhiên với hai topology tình cờ giống nhau. |
| Đổi riêng sáu giá trị của ID đích trong cal | Nền LTO của chính ID đó bất biến. Thiếu ID, MAD suy biến, fold lỗi đều không cho điểm. |
| Hai điểm hòa Q95 và trên Q95 | Chỉ điểm thứ hai được gắn cờ. CI thiếu không được dùng để chuyển B2. |
| Tái lập từ hàng thô | Khớp từng ô, số mục tiêu, CI, support, ρ sau khử FE và hash khi chạy lại. |

## 6. Ngân sách và quyết định

Theo [B5.1a](M2-B5-1a-Dev.md), với 3 chuyển tiếp × 2 họ × 2 replica × 3 seed, B=6 và một nhánh liều chính, mỗi khối ngoài cần 36 × (12 + 3) = 540 lượt. Chặng đầu 16 khối cần 8.640 lượt, khoảng 10,43 giờ ngoại suy. Nếu chặng quyết định dùng 48 khối mới thì thêm 25.920 lượt, 31,29 giờ. Cả hai chặng với ba nhánh liều ước 39.168 lượt, 48,08 giờ. Chưa gồm panel thật, d32, kiểm tra bất biến và chấm nội bộ.

Ưu tiên khóa trước phương án 16 + 48 độc lập nếu đủ tài nguyên. [Mô phỏng B5.1b](M2-B5-1b-hoan-thien-thiet-ke-Dev.md) tại ICC cal và eval cùng 0,025 cho thấy 24×2 giảm chặng hai xuống 18,90 giờ nhưng xác suất đồng thời đạt ba mốc trong kịch bản mô phỏng giảm từ 65,74% xuống 41,16%. Đây không phải xác suất thành công của B1 trên KG thật. Không đổi phương án lấy mẫu sau khi nhìn CI.

Áp dụng trọn D6–D10, khóa trước CI và quy tắc dừng riêng cho B1. Chặng đầu chỉ sàng lọc. Từng họ và bậc phải qua hiệu chuẩn 2–9%, độ nhạy liều 50% gộp ≥50%, hub ≥30%, AUROC từng bậc ≥0,75, nhóm xa khác quan hệ ≤9%, truy vấn đổi điểm ≥50% mỗi replica và ρ sau khử FE ≥0,80. Trượt rõ mới chuyển B2. Bất định cắt biên giữ INCONCLUSIVE. B1 đủ điều kiện mới trình amendment trước Production. Power và falsification là các điều kiện riêng cho H1.
