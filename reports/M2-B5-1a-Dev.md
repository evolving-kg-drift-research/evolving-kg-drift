# B5.1a · Độ chính xác và chi phí kiểm tra phép đo trên Dev

**Quyết định đề xuất ngày 13/12/2026.** Giữ [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md). Đã cố định và chạy [kế hoạch mô phỏng](../research_notes/M2-B5-20261213/measurement/planning/plan.json). Chưa khóa huấn luyện. Giữ ưu tiên kiểm tra phép đo, H1 xác nhận vẫn bị chặn theo [B5.3 phần 1](M2-B5-3-phan-1-Dev.md). Không đọc kết quả quan sát, không mở T07→T08, không train KGE.

## 1. Chọn phạm vi kết luận trước khi tính ngân sách

Với mỗi bậc và họ tăng trưởng, đại lượng quan tâm là xác suất δ > Q95 khi lặp ngẫu nhiên trên KG gốc cố định. Khi làm mới cả hiệu chuẩn, xác suất lấy trung bình cả bất định hiệu chuẩn. Khi đóng băng bộ hiệu chuẩn, xác suất có điều kiện trên chính bộ đó. Chín mươi sáu khối không tạo ra thêm lân cận độc lập ngoài 13 hub của T01. Cạnh phụ tách rời vẫn dùng chung vector quan hệ, lấy mẫu âm và căn chỉnh. Nhóm xa là phép kiểm độ nhạy với can thiệp từ xa. Không mặc định nó có xác suất báo sai thuần 5%.

[12 ô B4](../outputs/m2_b51a_20261213/icc.csv) có sáu khối mỗi ô, bốn ô không có lần vượt nào nên không nhận diện được ICC theo moment. Ước lượng lớn nhất khoảng 0,0065. Không dùng nó làm chặn trên. [Mô phỏng](../research_notes/M2-B5-20261213/measurement/planning/simulate.py) có 10.000 lượt mỗi cấu hình với n = 13, 23, 48 hub. Mỗi khối có xác suất beta với trung bình p và tổng tham số 1/ICC − 1, rồi lấy số cờ nhị thức. ICC = 0 dùng p cố định. Giả định độc lập giữa khối và giữa mốc, chưa mô hình hóa khác biệt cố định từng ID hoặc phụ thuộc do dùng lại checkpoint. Khoảng t hai phía 95% trên tỷ lệ từng khối, phương sai suy biến không chứng nhận. Đây là phép thử lập kế hoạch. Xem nguyên tắc về [đơn vị phụ thuộc và số cụm nhỏ của Cameron và Miller](https://facultysites.dss.ucdavis.edu/research/Cameron_Miller_JHR_2015_February.pdf).

Chặng đầu 12 hoặc 16 khối, chỉ dừng khi một khoảng có phương sai dương nằm hẳn ngoài [2%,9%] ở một mốc hoặc trung bình đều ba mốc. Chặng sau 24, 48 hoặc 96 khối hoàn toàn mới. Không gộp dữ liệu hai chặng, không tăng dần đến khi đạt. Chưa mô phỏng công suất TPR, AUROC, độ tin cậy, các bậc khác hay đồng thời cả hai họ.

| ICC | Xác suất đạt cả ba ô hub với 16 + 24 | 16 + 48 | 16 + 96 | Độ bao phủ từng mốc với 48 khối mới |
|---:|---:|---:|---:|---:|
| 0 | 44,3% | 94,3% | 99,9% | 94,0–95,2% |
| 0,01 | 31,5% | 90,4% | 99,9% | 94,2–94,5% |
| 0,05 | 3,6% | 63,1% | 98,2% | 93,4–93,6% |
| 0,10 | 0,1% | 23,9% | 89,1% | 92,2–92,7% |
| 0,20 | 0,0% | 0,7% | 45,7% | 90,6–91,3% |

[Nguồn 950 dòng](../outputs/m2_b51a_20261213/precision.csv). Bảng dùng p thật 5% đồng đều và tính cả rơi rụng ở chặng đầu. MCSE mỗi xác suất tối đa 0,5 điểm phần trăm. Ở ICC 0,05 và 16 + 48, riêng T05 đạt 97,0% trước tính sàng lọc. Nếu yêu cầu khoảng ở T05 và trung bình đều, còn T01 và T02 chỉ xét điểm và phương sai dương, xác suất qua sau sàng lọc là 96,5%. Trung bình đều có thể che một mốc sai.

## 2. Kiểm tra riêng đề xuất nới T01

[Phân tích bổ sung sau mô phỏng chính](../outputs/m2_b51a_stress_20261213/stress.csv) dùng seed mới, 10.000 lượt mỗi dòng, ICC 0,05 và 16 + 48. Các cột nới vẫn yêu cầu khoảng nằm trọn dải cho mốc còn lại và trung bình đều. Điểm ở trong dải và khoảng chứa điểm tự động kéo theo khoảng giao dải. Điều kiện giao dải không bổ sung bảo vệ.

| Xác suất thật T01 / T02 / T05 | Giữ cả ba khoảng | Chỉ xét điểm T01 | Chỉ xét điểm T01 và T02 |
|---|---:|---:|---:|
| 5 / 5 / 5% | 64,01% | 86,76% | 96,88% |
| 1,5 / 5 / 5% | 0% | 14,57% | 15,77% |
| 10 / 5 / 5% | 0,86% | 24,10% | 26,58% |
| 5 / 10 / 5% | 0,60% | 0,81% | 20,96% |

**Không nới D6 để công bố đạt toàn Dev.** Có thể báo T05 riêng, trung bình đều là phụ, T01/T02 thiếu chính xác ghi INCONCLUSIVE. Phạm vi hẹp cần ghi riêng trước khi huấn luyện. Không lấy INCONCLUSIVE làm lý do đổi ứng viên. Mốc 16 + 48 phù hợp dự trù thử có giới hạn. Nếu cần độ chính xác cả ba mốc dưới ICC đến 0,10 thì 16 + 96 đáng xem xét. Khoảng t còn thiếu bao phủ nên chưa chứng nhận cỡ mẫu nào. Cần kiểm định lại khoảng theo khối dưới lệch đuôi, số cờ bằng không và phụ thuộc giữa mốc trước khi khóa.

## 3. Chi phí CRN ở d64

[48 cấu hình](../outputs/m2_b51a_20261213/cost.csv). Ba chuyển tiếp, hai họ, hai replica riêng, ba seed, mỗi lượt 400 epoch. Đặt N = M₁ + M₂, J số nhánh can thiệp, B số khối hiệu chuẩn. Số train bằng 36 × [2BC + (2 + J)N], với C = N nếu làm mới, C = 2 nếu lập một bộ riêng cho mỗi chặng. Một lượt đánh giá dùng chung đầu trái giữa đối chứng và can thiệp ghép cặp. Cấm dùng đầu trái hoặc phải của đánh giá cho cal. B1/B2 có thể chấm trên cùng dữ liệu trong một replica. Bảng là chi phí khi không bị loại sớm.

| M₁ + M₂ | B | J | Làm mới từng khối, lượt / giờ | Cố định trong chặng, lượt / giờ |
|---|---:|---:|---:|---:|
| 16 + 24 | 6 | 1 | 21.600 / 26,08 | 5.184 / 6,46 |
| 16 + 48 | 3 | 1 | 20.736 / 25,20 | 7.344 / 9,20 |
| 16 + 48 | 6 | 1 | 34.560 / 41,72 | 7.776 / 9,72 |
| 16 + 48 | 6 | 3 | 39.168 / 48,08 | 12.384 / 16,08 |
| 16 + 96 | 6 | 1 | 60.480 / 73,01 | 12.960 / 16,23 |

Giờ máy ngoại suy tuyến tính theo cạnh từ chênh thời gian tệp B4 khoảng 440 giây với 10 tiến trình. Chưa tính A1/A2, KG thật, d32, kiểm tra bất biến, kiểm định nội bộ, nhiều cấu hình bổ sung, lưu trữ và tranh chấp tài nguyên. Không áp xác suất qua cổng của mô phỏng khối độc lập cho phương án dùng chung cal để suy rộng qua cal. Ưu tiên sàng lọc A1 trước. Nếu cần CRN, bộ cố định chỉ trả lời câu hỏi có điều kiện. Muốn giảm chi phí bằng nhiều khối đánh giá chung một cal cần thiết kế phân cấp và tái lấy mẫu ở cấp bộ cal.

## 4. B2 và kiểm tra cơ chế

Đề xuất cho vòng kiểm tra tiếp, chưa là công thức Production. Đặt y = log(δ + 10⁻¹²) với δ không âm hữu hạn. Ước lượng xu hướng vị trí m(d), phương sai trong ID v₀(d) và phương sai giữa ID τ²(d) theo log(1+d) từ cal riêng. Cần khóa cách làm trơn và kiểm tra dự báo ngoài khối cal trước khi xem eval. Với d₀ = 6 dùng vᵢ = [d₀v₀(d) + (B−1)sᵢ²]/(d₀+B−1), wᵢ = τ²/(τ²+vᵢ/B). Ngưỡng log thử nghiệm là m + wᵢ(ȳᵢ−m) + t₀․₉₅,ν √[vᵢ(1+wᵢ/B)], ν = d₀+B−1. Chặn đầu vào thiếu, thang suy biến hoặc không đủ support. Cách co phương sai tham khảo [Smyth](https://www.math.tau.ac.il/~yekutiel/eBayes/smyth_2004.pdf). Công thức t là xấp xỉ cho dự báo lượt mới, chưa bao gồm toàn bộ bất định ước lượng xu hướng. [Armstrong, Kolesár và Plagborg-Møller](https://www.princeton.edu/~mkolesar/papers/ebci.pdf) phân tích rủi ro bao phủ của khoảng EB, không bảo đảm Q95 cho bài toán này.

[Thử nghiệm 100.000 ID giả lập mỗi cấu hình](../outputs/m2_b51a_20261213/eb.csv) giả định biết m = 0, v₀ = 1, τ² = 0,25 trên thang log. B = 6, nhiễu chuẩn, tỷ lệ vượt giảm từ 8,157% xuống 4,216%. Với nhiễu lệch phải giảm từ 12,003% xuống 6,421%, nhưng 10% ID có s² thấp nhất vẫn vượt **10,85%**. B = 3 dưới lệch phải cho 5,436% tổng thể. So sánh đồng thời đổi co phương sai và phân vị nên chưa tách được đóng góp từng thay đổi. Giữ B = 6 chính và B = 3 độ nhạy. Loại phương án cắm s² thô trực tiếp. Chưa chọn B2 trước khi kiểm phân vị phần dư chuẩn hóa ngoài khối, tính cả bất định tham số và đuôi theo bậc.

[Nguyên mẫu](../research_notes/M2-B5-20261213/measurement/planning/controls.py) và [kiểm thử](../research_notes/M2-B5-20261213/measurement/planning/test_controls.py) tách khỏi preflight cũ đã băm.

- Kiểm Δ từng quan hệ không âm, đủ phủ nút và sức chứa có hướng. Dùng tập bộ ba và duyệt tất định phần còn lại nếu hết lượt thử, đếm fallback. Nút tổng hợp cần miền ID riêng khi nối. Ràng buộc phủ nút khiến cách sinh đều cặp sau bước phủ không đồng nhất với lấy đều mọi đồ thị. Chưa xác thực kiểu ontology hay độ giống topology thật.
- Đo theo từng quan hệ có mặt ở cả hai đầu, từng seed và fold hợp lệ, dùng ‖rₜ₊₁ Q − rₜ‖₂ theo chiều [crossfit](../src/drift/crossfit.py). Vector tịnh tiến không trừ tâm thực thể. Quan hệ thiếu ghi NA. Báo cùng liều và tỷ lệ chạm, không quy nguyên nhân chỉ từ tương quan.
- ρ_cross trên ID thực thể chung ở một chuyển tiếp, chuẩn hóa riêng mỗi replica theo ba nhóm bậc gốc, báo số ID và từng nhóm. Thiếu nhóm hoặc phương sai bằng 0 thì không nhận diện. ρ_within giữ D7 trên truy vấn có ≥2 kỳ, cùng support và phép chiếu FE, báo số kỳ, số truy vấn lặp, hàng còn biến thiên, P90−P10 và top4_share. Truy vấn chỉ có một kỳ không góp thông tin within. Cổng 0,80 chỉ áp dụng within. Chưa đo hai hệ số trên KG.
- Giữ [các điều kiện tiền kiểm](M2-B5-1-tham-dinh-thiet-ke-Dev.md) về 12/22/47 đối chứng hub sau LTO, liều trùng và đếm mục tiêu khả thi. Trước khi train cần khóa khớp can thiệp thực tế, luồng RNG, cách ước lượng khoảng, hàm làm trơn, ngân sách, bộ ứng viên và mã. D4, D9 vẫn áp dụng.

## 5. Tái lập

[Manifest chính](../outputs/m2_b51a_20261213/manifest.json) · [Manifest bổ sung](../outputs/m2_b51a_stress_20261213/manifest.json). Đã tái tạo bốn CSV chính trùng byte bằng cùng runner và kiểm công thức đếm train riêng. Mức IMPLEMENTED và TESTED trên fixture và mô phỏng Dev. Chưa có xác nhận độc lập trên KG mới.

~~~bash
export PYTHONPATH=src:.
P=research_notes/M2-B5-20261213/measurement/planning
python -B "$P/verify.py"
python -B "$P/sensitivity.py" outputs/m2_b51a_stress_replay
python -B -m pytest -q "$P/test_controls.py"
~~~
