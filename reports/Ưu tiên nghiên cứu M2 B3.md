# B3 cần kiểm tra gì trước?

**Việc đầu tiên là ngăn M2 xuất điểm khi thiếu phép so sánh.** Một kiểm thử đã tái hiện việc mất ba trong chín phép mà cả 80 thực thể vẫn nhận điểm hữu hạn. Sau khi chặn lỗi này, nên thử khởi tạo theo ID cho **cả thực thể lẫn quan hệ**, rồi kiểm tra liệu SED⁺ còn phân biệt được các mức thay đổi trên nút bậc cao. Đây là hai vấn đề riêng, một nằm ở cách học embedding, một nằm ở cách chuyển khoảng cách thành điểm. Chưa đủ căn cứ đổi nền sáu cặp, chỉnh ngưỡng hay mở kiểm định H1. Các kết quả dưới đây là chẩn đoán bổ sung trên Dev đã xem và dữ liệu kiểm thử, chưa chạy thí nghiệm B3 hoặc Production ([hồ sơ kiểm tra](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/03_inference.md), [trạng thái ngày 13/12/2026](../docs/PROGRESS.md)).

## Chặn điểm thiếu trước khi huấn luyện thêm

Với ba seed 13, 37, 101, mỗi chuyển tiếp cần ba so sánh cùng seed giữa hai mốc và sáu so sánh khác seed trong từng mốc. Mỗi phép căn chỉnh Procrustes cần năm fold hợp lệ, tức **45 kết quả kiểm tra đúng danh tính**. Mã chính dùng `nanmedian` để bỏ qua giá trị thiếu khi lấy trung vị và chỉ đếm fold của ba phép thời gian trong `all_folds_valid`. Thử lại đúng biểu thức gộp với số fold hợp lệ lần lượt là 5, 5, 0, 5, 5, 5, 5, 0, 0 vẫn cho 80/80 điểm. Đây là lỗi có thể tái hiện ở bước gộp. Chưa có bằng chứng lần chạy Dev trước gặp lỗi này ([mã chính](../src/experiments/prod_m2_m3_m4.py#L433), [kiểm thử tái hiện](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py#L17)).

Sau đây là ba phép thử có thể làm trên Dev ngay khi triển khai. Chúng dùng dữ liệu kiểm thử có đáp án biết trước, chưa cần đợi M1.

| Phép thử tối thiểu | Kết quả cần thấy trước khi đi tiếp |
|---|---|
| Lần lượt làm mất một phép thời gian, một phép nền, lặp seed và tạo một hàng không hữu hạn ngay trong mã chính | Dừng phép đo bị ảnh hưởng, ghi lý do và chặn điểm thiếu đi vào H1. Dữ liệu đầy đủ phải tái tạo điểm cũ. |
| Quay và tịnh tiến toàn bộ embedding, sau đó dịch riêng vài điểm | Phép biến đổi cứng giữ nguyên khoảng cách giữa từng cặp. Nếu điểm sau căn chỉnh vượt sai số số học định trước, kiểm tra phép trừ tâm, hạng tuyệt đối và tập dùng để khớp phép quay. |
| Làm mất một giá trị đối chứng trong câu hỏi chỉ lặp hai lần | Phát hiện ngay khi tập hàng H1 và đối chứng lệch nhau. Báo mẫu giao riêng, giữ nguyên định nghĩa mẫu chính. |

Cần quyết định trước phạm vi dừng khi một vector lỗi, ở cấp thực thể hay cả chuyển tiếp. Khi hình học không nhận diện được, chỉ xét phương án 32 chiều rồi Relative Landmark nếu đã đăng ký điều kiện và hiệu chuẩn lại. Nếu hình học đạt nhưng đối chứng dương bắt buộc thất bại, giới hạn kết luận ở mô tả và chẩn đoán. Không đổi neo hoặc ngưỡng theo kết quả ([D1–D4](../docs/audit/ROUND01_S49_A1_20261212.md#L75), [phát hiện và kiểm thử đề xuất](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/03_inference.md)).

## Cùng seed vẫn làm đổi cả chín quan hệ

Khi đi từ T01 sang T02, đồ thị Dev giữ cả 296 thực thể và 291 cạnh cũ, tổng số thực thể tăng lên 599. Trong 253 thực thể giữ nguyên các cạnh kề, **252 đổi chỉ số**. Trên toàn bộ thực thể cũ, 295/296 đổi vector ban đầu. Chỉ 2/9 quan hệ chung đổi chỉ số nhưng cả 9 đổi vector ở từng seed. Bộ khởi tạo sinh toàn bộ vector thực thể rồi mới sinh vector quan hệ trên cùng dòng số ngẫu nhiên. Chín vector quan hệ ban đầu của T01 trùng chính xác chín hàng thực thể 296–304 của T02, tính từ 0. Phép kiểm này diễn ra trước khi học và chưa đo đóng góp vào drift sau huấn luyện ([mã khởi tạo](../src/kge/model.py#L60), [đối chiếu và lệnh tái lập](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/01_training.md)).

Miền lấy mẫu âm cũng thay đổi. Xét cùng bộ ba và cùng phía cần thay, ngay cả cách ghép tốt nhất vẫn có xác suất chọn ID khác nhau **ít nhất 50,76% tính trung bình** trên 582 trường hợp nếu bảo toàn phân phối đều trên các ứng viên hợp lệ của từng mốc. Đây là cận lý thuyết có điều kiện lấy mẫu thành công. Ép mọi mẫu âm trùng nhau sẽ làm sai phân phối ở ít nhất một phía ([phép tính từ tập ứng viên](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/01_training.md#tai-lap)).

**Thử trước khi chạy tối ưu.** Đảo thứ tự hàng của cả hai loại ID trên cùng đồ thị, rồi thử thêm ID ở đầu, giữa và cuối danh sách. Nhánh mới sinh vector theo phiên bản, seed, loại đối tượng và ID đã có tại thời điểm chốt. Các ID cũ phải giữ vector khởi tạo. Chỉ yêu cầu trọng số sau học trùng hoàn toàn khi đồ thị và mọi lượt rút theo ID đều giữ nguyên. Khi đồ thị tăng, thay đổi biểu diễn vẫn có thể lan qua quan hệ và mẫu âm.

**Sau đó thử bốn tổ hợp.** Ghép hai cách khởi tạo, theo hàng hoặc theo ID, với hai cách sinh số ngẫu nhiên khi học, dùng luồng hiện tại hoặc tách xáo trộn, chọn phía và từng lần thử mẫu âm. Giữ phân phối, ba seed và giới hạn lấy mẫu hiện hành. Dùng ba tình huống gồm đồ thị nguyên vẹn, thêm một thành phần tách rời, rồi nối thành phần đó với mục tiêu ở cùng quy mô. Tình huống thứ hai đo ảnh hưởng tăng trưởng chung. Nó vẫn có thể tác động lên nút cũ. Duy trì cách huấn luyện hiện tại làm mốc vì ghép chặt hơn làm thay đổi hiệp phương sai giữa hai lần học và có thể thay đổi chính đại lượng cần đo ([Méroué và cộng sự, bản thảo KGE](https://arxiv.org/abs/2606.03365), [Glasserman và Yao](https://business.columbia.edu/sites/default/files-efs/pubfiles/4261/glasserman_yao_guidelines.pdf)).

## Nút bậc cao nhận can thiệp yếu hơn và thường giữ điểm 0

Phép đọc lại ở 400 epoch dùng nền ghép ba cặp cố định, so từng đuôi mục tiêu trước và sau khi sửa gần 10% cạnh trong cùng snapshot. Mỗi đuôi mất một cạnh gốc. Với bậc ban đầu d, tỷ lệ cạnh bị thay là 1/d. δ là trung vị khoảng cách 1 − cosine đã căn chỉnh của ba seed ([thiết kế](../research_notes/M2-B2-20261212/design.json), [tính lại từ khoảng cách đã lưu](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/02_calibration.md)).

| Nhóm đuôi | Trung vị tỷ lệ cạnh bị thay | δ tăng | SED⁺ tăng | Vượt Q95 sau can thiệp |
|---|---:|---:|---:|---:|
| T01, bậc 0–2 | 100% | 7/11 | 7/11 | 9/11 |
| T01, bậc 3–5 | 33,33% | 8/10 | 6/10 | 0/10 |
| T01, bậc ≥ 6 | 10% | 9/9 | 3/9 | 0/9 |
| T02, bậc 0–2 | 100% | 22/23 | 22/23 | 10/23 |
| T02, bậc 3–5 | 25% | 19/20 | 17/20 | 4/20 |
| T02, bậc ≥ 6 | 7,69% | 13/15 | 5/15 | 0/15 |

Với trung vị nền m, phần vượt có dấu là r = δ − m. SED⁺ chuẩn hóa phần dương của r theo độ lệch tuyệt đối trung vị. Nếu δ tăng nhưng vẫn thấp hơn m thì điểm vẫn bằng 0. Điều này xảy ra ở **6/9 và 8/15** đuôi bậc cao. Ngoài ra, ở T01, cả 15 giá trị lớn nhất của nền gộp thuộc nhóm bậc thấp. Quan sát này gợi ý kiểm tra ảnh hưởng của gộp nhóm. Chưa thể kết luận mọi mức tăng δ là thay đổi ngữ nghĩa hoặc quy toàn bộ mất tín hiệu cho một nguyên nhân ([phân tích theo bậc](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/02_calibration.md)).

**Phép thử phân biệt hai nguyên nhân** là giữ nguyên mục tiêu, so thay một cạnh với thay tỷ lệ cạnh trên từng nút đã định trước. Ghi mức thực đạt sau loại trùng, kể cả trường hợp bất khả thi. Với từng mức, so hai nền trên cùng khoảng cách, theo dõi δ, r, tỷ lệ SED⁺ bằng 0 và cờ mới hoặc mất. Nếu δ đáp ứng khi tăng tỷ lệ can thiệp mà SED⁺ vẫn bằng 0, ưu tiên xem xét chuẩn hóa. Nếu δ cũng không đáp ứng, quay lại kiểm tra huấn luyện và căn chỉnh. Mã chính chọn gần 10% **thực thể chung** rồi so hai mốc sau khi sửa mốc sau. Cần báo riêng phép này, so với chuyển tiếp nguyên vẹn trên cùng mục tiêu và với can thiệp trong cùng mốc ([mã đối chứng](../src/experiments/prod_m2_m3_m4.py#L555)).

## Q95 cần kiểm tra trên các lần lặp riêng

Ngay cả khi điểm thử và n tham chiếu có thể hoán đổi theo phân phối và không đồng hạng, xác suất vượt giá trị thứ k bằng (n + 1 − k)/(n + 1). Với n = 82 và k = ⌈0,95n⌉ = 78, kết quả là **5/83 = 6,02%**. Điều kiện hoán đổi còn chưa được chứng minh cho các nút dùng chung mô hình và tập căn chỉnh. Do đó nên giữ δ > Q95 là cờ đang khảo sát, SED⁺ ≥ 2 là chẩn đoán riêng, và đánh giá SED⁺ liên tục cho H1 ([phép tính](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/02_calibration.md), [Romano và cộng sự](https://arxiv.org/abs/1905.03222), [Barber và cộng sự](https://arxiv.org/abs/1903.04684)).

Dành các lần rút nhiễu riêng cho hiệu chuẩn và đánh giá. Khóa cách tính trước đánh giá, báo cả tỷ lệ báo sai và độ nhạy thực đạt theo bậc, cùng số trường hợp không đo được. Ước lượng độ lệch chuẩn s của chênh lệch giữa hai phương pháp từ đợt thử riêng để chọn số khối độc lập xấp xỉ ⌈(s/ε)²⌉ với ε là sai số chuẩn Monte Carlo mong muốn. Một lần hoán vị của B2 chưa đủ ước lượng s. Chạy lại y hệt chỉ kiểm tra tái lập ([Morris và cộng sự](https://arxiv.org/abs/1712.03198)).

## H1 cần tách nhiễu chung giữa drift và thứ hạng

H1 xét liên hệ giữa trung vị SED⁺ trên các thực thể hỗ trợ duy nhất, đầy đủ và nghịch đảo thứ hạng đáp án của mô hình cập nhật (RR). Hai biến dùng chung trọng số ở mốc sau. Trên **23.492 hàng, 6.294 câu hỏi và 9 chuyển tiếp** Dev đã xem, sau khi khử hiệu ứng cố định câu hỏi và chuyển tiếp, SED⁺ và đối chứng giả có tương quan 0,625. Hệ số trên một độ lệch chuẩn lần lượt là −0,00243 và −0,00393 RR. Chưa kiểm định chênh lệch. Hai hệ số cùng chiều chưa xác định được nguyên nhân ([tái lập từ panel](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/03_inference.md), [sai số đo tương quan](https://arxiv.org/abs/1811.10147)).

Trước khi xem RR mới, kiểm tra tỷ lệ trung vị hỗ trợ bằng 0 và biến thiên sau khử hiệu ứng cố định. Nếu biến giải thích không còn biến thiên, báo không ước lượng được. Để kiểm tra nhiễu chung, đề xuất hai bộ huấn luyện độc lập có điều kiện trên cùng KG, mỗi bộ đủ ba seed. Trên cùng hàng, so hiệp phương sai giữa SED⁺ và RR khi lấy cùng bộ với khi ghép chéo. Chỉ diễn giải chênh lệch theo nhiễu dùng chung khi hai bộ cùng phân phối và độc lập có điều kiện. Giữ phép này ở vai trò chẩn đoán ([thiết kế và giả định](../research_notes/Ưu%20tiên%20nghiên%20cứu%20M2%20B3/03_inference.md)).

Trước xác nhận, mô phỏng sai số loại I, độ bao phủ và lực kiểm định với câu hỏi lặp, cụm không đều và trọng số mô hình dùng lại giữa hai chuyển tiếp kề nhau. Đăng ký trước mức thay đổi RR có ý nghĩa và so H1 với đối chứng trên cùng hàng, cùng lượt lấy mẫu lại. Tăng lượt bootstrap không tạo thêm chuyển tiếp. Ghi danh mục Dev đã xem, kiểm tra trùng câu hỏi, đáp án, đường đi, nguồn, thời gian và mô hình tại ranh giới. Khóa danh sách, mã, băm và nhật ký truy cập trước đánh giá ([D3–D5](../docs/audit/ROUND01_S49_A1_20261212.md#L77), [Dwork và cộng sự](https://arxiv.org/abs/1506.02629)).

## Quyết định triển khai

**Trong lúc M1 tiếp tục duyệt 1.073 claim tại 4.9, ưu tiên bộ kiểm thử chặn điểm thiếu và kiểm thử khởi tạo theo ID trên Dev.** Trước khi triển khai khoa học cần duyệt quy tắc xử lý thiếu, cách ghép ngẫu nhiên, mẫu số đối chứng và tiêu chí chuyển H1. Các mốc độ nhạy 0,50 và báo sai 0,10 trong cấu hình chỉ áp dụng đúng đối chứng đã định nghĩa. Chưa chuyển các mốc đó sang B2 ([cấu hình](../configs/prod_m2_m3_m4_v1.yaml#L37), [protocol dự thảo](../configs/protocol_v1.yaml#L28)).

Lượt rà soát này kiểm tra băm, tính lại thống kê mô tả và tái hiện lỗi trên dữ liệu kiểm thử. Chưa sửa mã, thay protocol hay chạy Production. M1 còn cần xác minh 4.9, hoàn thành các bước sau theo thứ tự và đối chiếu Parquet–Neo4j. **G1–G5, G6/W7 và W8 vẫn bị chặn** ([tiến độ](../docs/PROGRESS.md)).
