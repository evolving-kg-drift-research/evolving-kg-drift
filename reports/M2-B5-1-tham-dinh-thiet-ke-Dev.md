# Có thể khóa thiết kế đo drift lúc này không?

13/12/2026 · Rà soát trước B5.1 · **Giữ khung D6–D10, chưa khóa thiết kế thực nghiệm hoàn chỉnh.** Ưu tiên kiểm tra phép đo ở Dev ngay trong thời gian M1 tiếp tục duyệt. Chưa huấn luyện, chưa dùng T07→T08, chưa đọc điểm QA quan sát, chưa đổi protocol hoặc chọn phương pháp chính.

[Quyết định Dev](../research_notes/M2-B5-20261213/D6-D10.md) · [Thiết kế hiện tại chỉ dành cho B5.3 phần 1](../research_notes/M2-B5-20261213/design.json) · [Kiểm tra cấu trúc](../research_notes/M2-B5-20261213/measurement/preflight.py) · [Số liệu gốc](../outputs/m2_b51_preflight_20261213/feasibility.json) · [Manifest](../outputs/m2_b51_preflight_20261213/manifest.json)

## 1. Kết luận theo phạm vi

| Phạm vi | Kết luận | Giới hạn |
|---|---|---|
| Câu hỏi khoa học và trật tự ưu tiên | Giữ nguyên | A1, rồi B1, B2 khi có thất bại xác định. A2 đối chiếu. B2 dùng hiệu chuẩn riêng nên ngoài LTO hiện hành |
| Dữ liệu phát triển | Đủ để kiểm tra thiết kế | Hai cặp nhỏ và T05→T06. Không mở thêm mốc hay xem RR, H1, H2, H3a |
| Đối chứng tổng hợp | Khả thi về số lượng | Đã tạo được 24 cấu hình trong bộ nhớ, chưa chứng minh đại diện cho cơ chế gây nhiễu |
| Độ chính xác và liều | Chưa khóa | Cần quy định đơn vị lặp, khoảng bất định, cách xử lý bậc lẻ và tỷ lệ nút có thể can thiệp |
| H1, phương pháp Production, W7 | BLOCKED | Chưa có bằng chứng đạt G1–G4, độ tin cậy ngoài mẫu, power hay D5. Chưa phê duyệt thay đổi M2–M4 |

D1–D2 giữ SED⁺ là cường độ phía dương của độ dịch chuyển sau căn chỉnh vượt trung vị tham chiếu theo thang MAD. Giữ δ, r có dấu. Đánh giá cờ δ > Q95 riêng với chẩn đoán SED⁺ ≥ 2. CRN đặc tả một phép đo khác với học lại độc lập. Phải báo rõ nguồn ngẫu nhiên được ghép và phạm vi nền tăng trưởng. Không gán ý nghĩa nhân quả, thay đổi nghĩa hay suy giảm QA chỉ từ điểm đo.

## 2. Những gì đã kiểm tra độc lập

Dùng Parquet Dev ở T01, T02 và T05 làm đồ thị gốc, chỉ lấy tổng V, E và đếm cột relation_id cho vai trò mốc sau. Đối chiếu băm byte, danh mục, mốc thời gian và băm nội dung ở đồ thị gốc. T02 có hai vai trò tách riêng. Không sử dụng kết nối hay ID mốc sau để dựng phần tổng hợp. Đã kiểm tra mã đọc từ chối T07, T08 và từ chối tải đầu mút T03, T06.

| Cặp | ΔV / ΔE | Nút gốc bậc 0–2 / 3–5 / ≥6 | Đối chứng **cùng nhóm bậc cao** sau LTO | Tổng đối chứng bậc cao sau gộp hiện hành | Đủ cạnh vào cho liều 50% ở bậc cao, hai quan hệ B4 / mọi quan hệ tăng |
|---|---:|---:|---:|---:|---:|
| T01→T02 | 303 / 295 | 250 / 33 / 13 | 12 | 295 | 9 / 11 |
| T02→T03 | 277 / 288 | 516 / 60 / 23 | 22 | 82 | 13 / 18 |
| T05→T06 | 276 / 271 | 1.220 / 154 / 48 | 47 | 201 | 28 / 38 |

**Kết quả quan trọng.** Ngay cả T05 vẫn thiếu ngưỡng 50 ID khác cùng nhóm bậc cao. [Hàm gộp hiện hành](../src/drift/crossfit.py) có thể tạo nền đủ hỗ trợ, nhưng không chứng minh hiệu chuẩn riêng trên hub. T01 phải gộp toàn bộ ba dải để xây nền theo quy tắc hiện tại. Cần luôn báo kết quả theo dải gốc. Không thay quy tắc gộp sau khi xem điểm. Nếu chỉ đổi đuôi, 11/13, 18/23 và 38/48 mới là giới hạn trên về số hub có đủ cạnh vào, trước khi kiểm tra trùng, xung đột và nguồn cạnh mới. Không được suy rộng độ nhạy sang mọi hub.

**Liều can thiệp.** Nếu dùng ⌈p × bậc⌉ trên tổng số cạnh vào và ra, cả 250, 516 và 1.220 nút bậc thấp đều có cùng liều mục tiêu cho 25%, 50% và một cạnh. 201, 404 và 960 trong số đó có bậc 1, tức thay 100% khi sửa một cạnh. Trong nhóm hub có 6/13, 10/23 và 29/48 nút bậc lẻ. Không thể đạt đúng 50% bằng số cạnh nguyên trên các nút ấy. Đây là giới hạn cấu trúc trước khi xem kết quả.

**Khả thi tổng hợp.** Bốn lần dựng cho mỗi họ và mỗi cặp, phủ tất cả ID giả bằng ghép cặp ban đầu rồi thêm cạnh lấy mẫu đều hoặc theo trọng số hạng giảm lũy thừa 0,9. Không tự vòng, không trùng bộ ba, đúng số tăng từng quan hệ. Gini bậc phần mới khoảng 0,246–0,277 và 0,369–0,405. Đây chỉ là kiểm tra tồn tại với ID vô danh. Chưa kiểm tra phân bố kiểu thực thể, thành phần liên thông, tính tương đương với độ lệch bậc thật hay ghép đủ cạnh can thiệp. Chỉ biết chênh số lượng nên không xác nhận mốc sau giữ mọi cạnh cũ. Băm 24 cấu hình tái tạo trùng. Không dùng các cấu hình này làm mẫu đánh giá đã khóa.

## 3. Độ chính xác đặt giới hạn cho thiết kế

D6 bắt buộc định trước cách lập khoảng và cỡ mẫu. Với khoảng Wilson hai phía 95% cho tỷ lệ nhị thức, kiểm tra tất cả số lần vượt ngưỡng nguyên cho thấy n nhỏ nhất để **tồn tại** một khoảng nằm hoàn toàn trong [2%,9%] là 156 với 7 lần vượt. Kết quả được đối chiếu theo hai cách, đảo kiểm định điểm và trực tiếp tính hai đầu khoảng. Xem [hướng dẫn về tỷ lệ và Wilson](https://fingertips.phe.org.uk/static-reports/public-health-technical-guidance/Basic_statistics/Proportions.html).

Nếu lặp lại sáu khối đánh giá như B4 thì T01 chỉ cho 78 hàng hub, T02 cho 138. Ngay cả phép tính giả định độc lập này cũng không cho phép đạt tiêu chí khoảng. **156 không phải cỡ mẫu khuyến nghị.** Cùng ID xuất hiện lại, các nút dùng chung checkpoint, cùng phép quay và có thể chung nền. Sáu khối hiệu chuẩn B = 6 cũng không được cộng vào số khối đánh giá. Không thể khẳng định độ chính xác theo số dòng.

### Cách tiến tới khóa, chưa phê chuẩn

1. **Chọn phạm vi suy rộng.** Đề nghị cố định KG gốc, ước lượng hiệu năng qua nhiều lần dựng phần mới và huấn luyện. Mỗi khối ngoài gồm topology, tập can thiệp, dòng RNG và hai bộ mô hình. Nếu muốn suy rộng qua bất định nền, phải sinh lại cal độc lập giữa khối. Dùng lại một nền chỉ cho phép kết luận có điều kiện trên nền đó. Giữ A/B tách cả cal và checkpoint đầu trái. Dùng chung cấu hình thử giữa các ứng viên để so cặp.
2. **Tính cỡ mẫu trước khi chạy.** Mô phỏng thuần các mức tương quan trong khối và biến thiên của tỷ lệ, không sử dụng điểm B5. Đề nghị so 24, 48, 96 khối độc lập với mức nền 5% và các trường hợp ngoài dải. Khảo sát độ bao phủ, xác suất kết luận đúng, chi phí và tỷ lệ INCONCLUSIVE. Dự kiến báo khoảng 95% bằng lấy mẫu lại nguyên khối ghép cho các chỉ tiêu, kiểm tra riêng trường hợp không biến thiên hoặc quá ít ca dương. Không chấp nhận khoảng suy biến như bằng chứng chắc chắn. Chốt số khối và quy tắc trước lượt đánh giá, không tăng dần đến khi đạt. Tham khảo [Cameron và Miller](https://facultysites.dss.ucdavis.edu/research/Cameron_Miller_JHR_2015_February.pdf) và [Morris, White và Crowther](https://pubmed.ncbi.nlm.nih.gov/30652356/).
3. **Khóa can thiệp cùng B5.2.** Đề nghị giữ hoán đổi đuôi cùng quan hệ, tính liều trên tổng bậc trước can thiệp, làm tròn lên, ghi liều thực, báo cả ID không đủ điều kiện. Cùng cấu hình chỉ tính một lần cho các liều trùng. Cần kiểm tra khớp đồng thời từng nhóm trước huấn luyện, báo số mục tiêu duy nhất qua khối, tách đầu kia bị sửa và bảo đảm còn nhóm so sánh. Nếu muốn sửa cả đầu và đuôi để tăng độ bao phủ thì phải đăng ký riêng. Khóa khoảng cách trên KG gốc, cách xử lý thành phần rời và tập quan hệ trước khi gắn nhãn remote.
4. **Khóa thuật toán.** Xác định phân phối sinh đồ thị, xử lý quan hệ thiếu, kiểu và mức gắn kết, salt cho ID và các luồng RNG. Kiểm tra A1 trên bất biến và cả hai họ tăng trưởng. δ là trung vị 3 cặp theo thời gian, within6 là trung vị 6 cặp có phụ thuộc. Ngay cả khi khởi tạo độc lập cũng không mặc định hai thống kê cùng phân phối. B1/B2 dùng cal riêng và bỏ toàn bộ nhãn đánh giá khi lập nền. Nếu dùng B2 phải khóa mô hình vị trí, thang, hồi quy theo bậc, xử lý phương sai biên và phân vị dự báo cho lần đo mới. Chưa đủ căn cứ chọn EB chỉ vì cùng nhóm có ít ID.
5. **Khóa tiêu chí tin cậy và dừng.** Báo tỷ lệ biến thiên và ρ trên cùng truy vấn đủ support sau FE. Mỗi cặp đơn không nhận diện được ρ trong truy vấn. Khóa ID, điều kiện lặp, độ chồng lấp, so sánh trên panel tích lũy và đóng góp riêng của cặp mới. T07→T08 chỉ mở đúng một lần sau khi khóa cả mã, mẫu và ứng viên. Huber chỉ là đối chiếu Dev theo D9 và phải vượt kiểm tra hình học, hội tụ, trọng số. Giữ A1 khi đạt. INCONCLUSIVE không cấp quyền chọn B1/B2. Không hợp thức hóa ngưỡng bằng kết quả B5.

## 4. Thứ tự công việc

Ưu tiên M2 là tính hợp lệ phép đo trong khi M1 chờ phán quyết theo mã. Hoàn tất năm mục trên trước huấn luyện B5.1, rồi đánh giá cơ chế lan truyền B5.2 trên checkpoint đã lập đúng thiết kế. Không cần mở H1 để kiểm tính hợp lệ. [B5.3 phần 1](M2-B5-3-phan-1-Dev.md) giữ cố định hiệu ứng trên SD quan sát nên chưa lượng hóa hao hụt power của cùng hiệu ứng tiềm ẩn. Phần 2 chờ độ tin cậy, tập trung biến thiên và phạm vi thiết kế đã khóa. Không dùng lại dry-run làm đánh giá độc lập.

[Đọc lại độc lập](../research_notes/M2-B5-20261213/measurement/verify.py) kiểm tra cả [ROUND02A](../docs/audit/S49-ROUND02A-RECHECK-20261213/REPORT.md) và cấu trúc Dev. Môi trường WSL từ thư mục gốc, đích tái lập phải mới.

```bash
export PYTHONPATH=src:.
python -B research_notes/M2-B5-20261213/measurement/preflight.py outputs/m2_b51_preflight_repeat
python -B research_notes/M2-B5-20261213/measurement/verify.py
```

Mức IMPLEMENTED, TESTED cho kiểm tra cấu trúc. Chưa EXECUTED hoặc VERIFIED Production.
