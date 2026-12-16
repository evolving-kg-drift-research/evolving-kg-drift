# Kịch bản trình bày (khoảng 11 phút)

> [Phạm vi C từ 15/12/2026](SCOPE_C.md) chỉ gồm M1 và M2. Tài liệu này giữ lại thiết kế đầy đủ để tham chiếu. QA mô tả thuộc phương án B sau khi đóng C nếu còn thời gian.

Dùng cùng báo cáo [index.html](index.html). Số liệu theo trang, tính đến 25/11/2026.
Mỗi phần gồm: **Mở** (chỗ cần chỉ trên trang), **Nói** (lời trình bày) và **Giải thích** (dùng khi người nghe hỏi từ khó).

**Thông điệp chính:** Dữ liệu đã đúng ngày và mô hình học được. Phép đo hiện chưa tách được độ trôi khỏi nhiễu, nên chưa trả lời được độ trôi có làm mô hình trả lời kém đi hay không.

---

## 0. Mở đầu · 1,5 phút
**Mở:** đầu trang, cảnh báo "kết quả thử", bốn thẻ và sơ đồ bốn câu hỏi.

**Nói:**
> Đề tài dựng đồ thị tri thức từ tin công nghệ trên VnExpress và Tuổi Trẻ, rồi chụp lại ở 10 thời điểm. Câu hỏi chính là: khi biểu diễn của các thực thể thay đổi nhiều hơn mức nhiễu, mô hình có trả lời câu hỏi nhiều bước kém đi không?
> Có một điều cần nói trước: đây là kết quả thử trên dữ liệu phát triển, chưa phải kết quả chính thức.
> Tôi đi theo bốn câu hỏi nối tiếp: dữ liệu đúng ngày chưa, mô hình học được chưa, phép đo có tách được độ trôi không, và độ trôi có hại không.

**Giải thích:**
- **Lát cắt:** đồ thị tại một mốc thời gian.
- **Độ trôi:** mức vector của một thực thể dịch chuyển giữa hai lát cắt liền nhau.
- **Nhiễu:** mức dịch chuyển khi chỉ học lại trên cùng dữ liệu.

## 1. Dữ liệu · 1 phút
**Mở:** Phần 1, biểu đồ độ dài lát cắt.

**Nói:**
> Bản cũ lấy ngày máy tải trang làm ngày biết tin cho 952 trên 1.803 mệnh đề, nên ba lát cắt cuối mỗi lát chưa tới một ngày. Bản sửa dùng ngày lưu trữ hoặc ngày đăng của tòa soạn. Mỗi lát cắt giờ dài 37 đến 86 ngày, và 11 trên 11 kiểm tra dữ liệu của lần chạy này đạt.
> Điểm yếu còn lại: đồ thị rất thưa. Ở lát cắt cuối, trung bình mỗi thực thể chỉ có khoảng 1,7 cạnh.

**Giải thích:** Đối chiếu bằng một cách xác định ngày khác trên bài VnExpress cho độ lệch trung vị 8,0 ngày, dưới ngưỡng 15 ngày.

## 2. Huấn luyện · 1 phút
**Mở:** Phần 2, biểu đồ chất lượng theo lát cắt.

**Nói:**
> Mô hình là TransE. Ở cả 30 lần huấn luyện, loss cuối còn 31 đến 35% so với vòng đầu. Trên dữ liệu giấu đi, MRR đạt 0,31 đến 0,44, so với 0,09 đến 0,13 khi đoán theo tần suất. Cả 10 lát cắt đều hơn mốc này.
> Tiêu chí dừng đặt trước không đạt, các phương án dự phòng cũng vậy. Vì thế số vòng được cố định là 400 và kiểm lại ở 300 và 500.

**Giải thích:**
- **TransE:** thực thể là một điểm, loại quan hệ là một mũi tên; chủ thể cộng mũi tên phải gần khách thể.
- **MRR:** trung bình của 1 chia cho thứ hạng đáp án đúng. Càng cao càng tốt.

## 3. Đo độ trôi · 2,5 phút (phần quan trọng nhất)
**Mở:** Phần 3, biểu đồ nhiễu, bảng đối chứng trên toàn bộ thực thể, rồi hai biểu đồ đối chứng của nhóm bậc ≥ 3.

**Nói:**
> Mỗi lần học lại, vị trí vector có thể khác đi dù dữ liệu không đổi. Vì vậy tôi căn các không gian về cùng hệ trục, rồi so độ trôi với nhiễu. Với đa số thực thể, vốn chỉ có một hoặc hai quan hệ, nhiễu lớn ngang hoặc hơn độ trôi.
> Tôi thử hai phép kiểm.
> Thứ nhất, **đối chứng âm**: đo ở nơi chắc chắn không có gì thay đổi. Trên toàn bộ thực thể, tỷ lệ bị coi là trôi là 1,1% ở cả dữ liệu thật lẫn đối chứng. Ở nhóm có từ 3 quan hệ là 6,2% so với 5,8%. Hai bên gần như nhau.
> Thứ hai, **đối chứng dương**: cố ý thay quan hệ rồi xem phép đo có nhận ra không. Trên toàn bộ thực thể, thay hết quan hệ cũng chỉ nhận ra 10 đến 13%, trong khi yêu cầu ít nhất 50%.
> Ở nhóm bậc ≥ 3 phép đo nhạy hơn nhiều. Nhưng ở 500 vòng, báo nhầm lên 17%, vượt ngưỡng 10%, nên quy tắc cho nhóm này cũng không đạt.

**Giải thích:**
- **SED⁺:** phần độ trôi vượt mức nhiễu, chia cho độ dao động của nhiễu. Từ 2 trở lên được coi là phát hiện.
- **Bậc:** số cạnh nối vào thực thể.
- **Ví dụ dễ nhớ:** cân dao động 5 kg thì không cân được vật 1 kg.

**Lưu ý khi chỉ bảng:** bảng trên toàn đồ thị và biểu đồ của nhóm bậc ≥ 3 là hai phép thử khác thiết kế. Không so trực tiếp con số của chúng.

## 4. Câu hỏi nhiều bước và H₁ · 2 phút
**Mở:** Phần 4, ô ghi chú phạm vi, biểu đồ hồi quy và ô "hạn chế lớn".

**Nói:**
> Mỗi câu hỏi đi qua 2 hoặc 3 bước và giấu thực thể ở giữa. Mô hình hiếm khi xếp đúng đáp án ở hạng nhất: khoảng 2% với câu 2 bước và dưới 1% với câu 3 bước.
> Để kiểm H₁, tôi so cùng một câu hỏi qua các thời điểm, với 404 dòng, 127 câu và 7 chuyển tiếp. Phạm vi này hẹp: chỉ gồm câu hỏi mà mọi thực thể trên đường đi có bậc ≥ 3, và hướng này được chọn sau khi đã thấy kết quả trên toàn bộ.
> Hệ số β lần lượt là +0,03, −0,24 và −0,33 ở 300, 400 và 500 vòng. Phép hồi quy chính không đạt ngưỡng p < 0,05 ở mức nào, và dấu còn đổi. Biến độ trôi bằng 0 ở 90,6% số dòng. Dữ liệu chỉ đủ nhạy với tác động rất lớn.
> Kết luận là **không kiểm định được**. Điều này không có nghĩa là độ trôi không có tác động.

**Giải thích:**
- **RR:** 1 chia cho thứ hạng đáp án đúng.
- **TWFE:** trừ đi phần do câu hỏi dễ hay khó, và phần chung của từng thời điểm.
- **β âm:** độ trôi cao đi kèm RR thấp.
- **MDE₈₀:** tác động nhỏ nhất mà dữ liệu có 80% khả năng phát hiện. Ở 400 vòng là 0,36, khoảng 3,4 lần RR trung bình của 404 dòng.

## 5. Kết luận v3.3 · 0,5 phút
**Mở:** bốn thẻ ở Phần 5.

**Nói:**
> Các bước đã chạy được, và có bộ đối chứng để biết khi nào không nên tin phép đo. Phép đo hiện chưa đủ nhạy. Đồ thị thưa là một nguyên nhân khả dĩ, nhưng chưa được chứng minh là nguyên nhân duy nhất.

## 6–7. Việc đã làm tiếp và hướng đi · 1,5 phút
**Mở:** bảng kiểm định bộ quan hệ ở Phần 6, bốn thẻ và lộ trình ở Phần 7. Bỏ qua Phần 8.

**Nói:**
> Sau đó tôi thiết kế lại bộ loại quan hệ. Lần kiểm định đầu phải dừng vì hai người chỉ đồng thuận 56%, dưới mức 70%. Sau khi sửa hướng dẫn và rút 60 bài mới, đồng thuận đạt 82%. Bộ mới biểu diễn được 88% mệnh đề, so với 62% của bộ cũ trên cùng mẫu. Con số này không phải độ đúng của máy trích xuất. Ba loại quan hệ hiếm không đạt nên được hoãn.
> Khi dựng thử đồ thị, không cạnh CEO nào lên được vì thiếu ngày bắt đầu. Phần trích xuất bằng Gemini chưa chạy trên 50 bài chuẩn.
> Dữ liệu chính thức còn bị chặn vì 9 trên 17 bảng chưa khớp tài liệu quy định. Bước tiếp theo là dọn kho mã, rồi đi dần qua lộ trình sáu bước.

**Câu chốt:**
> Kết quả đáng tin nhất hiện nay là về phương pháp: trước khi nói độ trôi gây ra điều gì, phải chứng minh phép đo phân biệt được nó với nhiễu. Với dữ liệu hiện tại, phép đo chưa làm được điều đó.

---

## Câu hỏi có thể gặp

| Câu hỏi | Trả lời ngắn |
|---|---|
| Vậy độ trôi có làm mô hình kém đi không? | Chưa biết. Phép đo và dữ liệu chưa đủ để kiểm. |
| β âm ở 400 và 500 vòng, sao không coi là phát hiện? | p là 0,13 và 0,06, dấu đổi so với 300 vòng, và quy tắc đặt trước cho phép đo không đạt. |
| Có phân tích cho p dưới 0,05 mà? | Phương án dùng phần vượt nhiễu có dấu cho p khoảng 0,05; 0,05 và 0,016. Đây là phân tích phụ trong 24 mô hình, chưa có phép kiểm bằng độ trôi giả riêng. |
| Độ trôi giả có giải thích hết β không? | Không. β giả chỉ lớn hơn β thật ở 300 vòng. Nó cho thấy riêng nhiễu có thể tạo hệ số lớn, nhưng không chứng minh β ở 400 và 500 vòng chỉ là nhiễu. |
| Sao chọn 400 vòng? | Chất lượng gần như đi ngang từ khoảng 200 vòng. Đây là phương án duyệt sau khi các tiêu chí đặt trước không đạt. |
| Làm đồ thị dày hơn là xong? | Chưa chắc. Còn thiếu chuyển tiếp: hiện có 7, lộ trình cho nhiều nhất 11, và chưa tính được cần bao nhiêu. |
| H₂ và H₃a thế nào? | Chưa chạy. |

## Không nên nói
- "Độ trôi không ảnh hưởng đến suy luận."
- "Quy trình đo đã được chứng minh là đúng."
- "Đồ thị thưa là nguyên nhân." Hãy nói đó là nguyên nhân khả dĩ.
- "Ontology đúng 88%." Hãy nói bộ quan hệ biểu diễn được 88% mệnh đề.
- "Phần lớn biến động RR là do nhiễu học lại." Trang có câu này, nhưng chỉ dựa trên một câu hỏi ví dụ.
- "RR giảm 10–20% là mức tác động hợp lý ngoài đời." Trang chưa nêu cơ sở cho con số này.

## Nếu chỉ có 5 phút
Nói phần 0 (rút còn 45 giây), phần 3 (2 phút), kết luận của phần 4 (1 phút), rồi phần 5 và câu chốt (1 phút).
