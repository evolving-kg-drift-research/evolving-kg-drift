# Vấn đề cần kiểm tra trong review AI của 60 bài hiệu chuẩn

Ngày lập: 2026-12-05. Người lập: Claude (AI). Đây là ý kiến tư vấn, không phải đáp án.

**Không gửi tệp này cho các AI sẽ review mù.** Đọc tệp này là đã xem đề xuất AI cho 60 bài.

## 1. Phạm vi đối chiếu

- Bản 01 (`M1-S46-AI-CALIBRATION-REVIEW-01`) và bản 02 (`M1-S46-AI-CALIBRATION-REVIEW-02`). Không mở `M1-S46-AI-CROSSCHECK-02`.
- 241/241 đoạn trích của hai bản khớp hash với văn bản đã khóa. Hash đúng không có nghĩa kết luận đúng.
- Giống hệt nhau (câu 1, câu 2, danh sách quan hệ): 29/60 bài. Lệch: 31/60 (câu 1: 15; câu 2: 5; danh sách quan hệ: 20; một bài có thể lệch nhiều mục).

## 2. Quy tắc nên chốt trước khi điền phiếu

Các điểm này lặp lại ở nhiều bài. Chốt một lần để chấm nhất quán. Cột "Gợi ý" là ý của Claude.

| Mã | Câu hỏi | Bài | Gợi ý | Bạn chốt |
|---|---|---|---|---|
| Q1 | AI chỉ được nhắc thoáng qua trong bài chủ đề khác có thuộc miền không? | 07, 10, 15, 34, 47 | Không | |
| Q2 | AI là công cụ hoặc giải pháp phụ (lừa đảo, an ninh mạng, chống giả, chăm sóc khách hàng)? | 03, 31, 40, 41 | Chỉ khi bài phân tích AI thành một phần nội dung đáng kể | |
| Q3 | Thuật toán gợi ý, sinh trắc học không được gọi là AI/ML? | 48, 49, 54, 55, 56 | Không | |
| Q4 | Tính năng có yếu tố AI nhưng bài không nói về AI, hoặc AI chỉ nằm trong kế hoạch? | 30, 32 | Không | |
| Q5 | Dự định, thông báo, tin rò rỉ có tính là quan hệ? | 14, 32, 35, 38 | Không tính dự định và tin rò rỉ; "đã công bố/giới thiệu" cần bạn quyết | |
| Q6 | Quan hệ trong quá khứ ("từng làm", "cựu") có tính? | 08, 09 | Có, nếu bài khẳng định rõ | |
| Q7 | Nắm giữ cổ phần có tính là `invested_in`? | 48, 59 | Cần bạn quyết | |
| Q8 | Vật liệu, giao thức, cửa hàng có phải `Product`/`Software`/`Platform`? | 17, 23, 57 | Giao thức và cửa hàng: không. Vật liệu: cần bạn quyết | |
| Q9 | Sản phẩm không có tên riêng ("chatbot của Meta") có tính? | 36 | Không | |
| Q10 | Tên sản phẩm gắn hãng, không có câu nói rõ hãng phát triển/phát hành? | 17, 29 | Phải có câu trong bài làm căn cứ | |

Quy tắc mới phải được ghi lại trước khi điền phiếu. **Q1–Q13 đã chốt ngày 05/12:** xem [rubric_v2_addendum_01.md](../M1-S46-RUBRIC-V2-01/rubric_v2_addendum_01.md).

## 3. Lỗi cụ thể đã đối chiếu với văn bản gốc

- [ ] **Bài 38:** bản 02 đưa `OpenAI partners_with LoveFrom`, nhưng bài viết "Theo thông tin rò rỉ, OpenAI đang phát triển ... hợp tác với LoveFrom".
- [ ] **Bài 57:** bản 02 ghép `zk-SNARKs → Zcash` và `zk-STARKs → Polygon`. Bài chỉ viết hai giao thức "đang được ứng dụng trong Zcash, Polygon hay Mina Protocol", không nói giao thức nào vào nền tảng nào. Giao thức cũng không thuộc kiểu chủ thể của `integrated_into`.
- [ ] **Bài 17:** bản 02 đưa `Apple Store Online released_by Apple`. Cửa hàng trực tuyến không thuộc kiểu chủ thể của `released_by` (AI_Model, Product, Software). Bản 01 trả lời không có quan hệ.
- [ ] **Bài 14 (đã đính chính):** bản trước của tệp này nói bài chỉ viết "sẽ tích hợp". Điều đó **sai**. Gần cuối bài có câu "toàn bộ sản phẩm này đều được tích hợp Vision AI Companion" cho các dòng TV 2026 nêu tên, nên `integrated_into` của bản 02 có căn cứ. Còn phải cân nhắc: các dòng này mới "sẽ có mặt tại Việt Nam từ quý II". CEO ở đây là CEO khu vực Đông Nam Á và châu Đại Dương.
- [ ] **Bài 34:** bài viết Viettel "phối hợp với Bộ Giáo dục và Đào tạo triển khai từ năm 2008". Bản 01 coi là `partners_with`, bản 02 bỏ.
- [ ] **Bài 40:** bài viết Phạm Văn Thọ là "chủ tịch HĐQT kiêm tổng giám đốc". Bản 01 ghi `works_at`, bản 02 ghi `is_CEO_of`.
- [ ] **Bài 36:** bản 01 để câu 2 là "chưa rõ" nhưng vẫn liệt kê `integrated_into`.

## 4. Vấn đề của chính hai bản review

- **22 bài** của bản 02 (01–05, 08, 11, 14, 16–20, 23, 24, 27, 35, 37, 38, 42, 44, 50) có ít đoạn trích hơn số bộ ba (tổng 127 bộ ba). Kiểm tra từng quan hệ có câu làm căn cứ.
- **Bản 01 hay bỏ `developed_by`** (4 bài, bản 02 có 13): xem bài 01, 02, 05, 11, 18, 23, 30, 37, 38.
- **Bản 02 nghiêm hơn ở câu 1:** cả 15 bài lệch đều theo hướng bản 01 "có" hoặc "chưa rõ", bản 02 "không" hoặc "chưa rõ".
- Bản 02 tự ghi là đọc độc lập; hồ sơ không đủ để kiểm chứng điều đó.

## 5. Bài lệch cần đọc kỹ

Câu 1 / câu 2: C = có, K = không, ? = chưa rõ. Viết dạng bản 01 → bản 02.

| Bài | Câu 1 | Câu 2 | Quy tắc | Đã xem |
|---|---|---|---|---|
| 03 | C → ? | C → C | Q2 | [ ] |
| 07 | C → K | C → C | Q1 | [ ] |
| 10 | ? → K | C → C | Q1 | [ ] |
| 15 | ? → K | C → C | Q1 | [ ] |
| 17 | K → K | K → C | Q8, Q10 | [ ] |
| 30 | C → K | C → C | Q4 | [ ] |
| 31 | C → ? | C → C | Q2 | [ ] |
| 32 | C → ? | C → ? | Q4, Q5 | [ ] |
| 34 | ? → K | C → K | Q1 | [ ] |
| 40 | C → ? | C → C | Q2 | [ ] |
| 41 | C → K | C → C | Q2 | [ ] |
| 43 | C → C | ? → K | Q9 | [ ] |
| 47 | ? → K | K → K | Q1 | [ ] |
| 48 | ? → K | C → C | Q3, Q7 | [ ] |
| 49 | ? → K | K → K | Q3 | [ ] |
| 55 | ? → K | C → C | Q3 | [ ] |
| 56 | ? → K | K → K | Q3 | [ ] |
| 57 | K → K | K → C | Q8 | [ ] |

Hai bản cùng chưa chắc ở câu 1 (vẫn cần đọc): 01, 18, 54.

Chỉ lệch danh sách quan hệ: 01, 02, 05, 09, 11, 14, 18, 23, 27, 36, 37, 38, 59.

## 6. Lượt đọc lại thứ ba (Claude, 05/12)

Người đọc là Claude, **đã xem lý do và bộ ba của bản 01 và 02**, nên đây **không phải** đánh giá độc lập và không dùng để đo đồng thuận. Câu trả lời nằm trong `responses/claude-sonnet-5-5_da-xem-ai-01-02/`; kiểm tra máy trên [BAO_CAO.md](BAO_CAO.md) không có lỗi trích dẫn. `M1-S46-AI-CROSSCHECK-02` vẫn chưa mở.

### 6.1 Kết quả

- Câu 1: có 19, không 41. Câu 2: có 47, không 11, chưa rõ 2 (bài 29, 57). 120 quan hệ; danh sách quan hệ có thể chưa đủ.
- Nếu áp theo rubric: INCLUDE 17, OUTSIDE_DOMAIN 41, NO_RELEVANT_RELATION 2 (bài 36, 43).
- Câu 1 tôi chưa lần nào để "chưa rõ". Lý do: tôi áp các gợi ý ở mục 2 mà bạn chưa duyệt. Vì vậy 41 bài "không" chặt hơn mức bằng chứng tự quyết được; rubric cho phép `PENDING`.

### 6.2 Thứ tự nên đọc

Chỉ câu 1 và câu 2 đổi quyết định lọc. Khác danh sách quan hệ không đổi quyết định.

**Câu 1: tôi trả lời "không", ít nhất một bản trước trả lời khác (19 bài).**

| Nhóm | Bài |
|---|---|
| Cả hai bản trước "có", tôi "không" | 13 |
| Một bản trước "có" | 03, 07, 30, 31, 32, 40, 41 |
| Không bản nào "có", có bản "chưa rõ" | 01, 10, 15, 18, 34, 47, 48, 49, 54, 55, 56 |

Rubric v2 (mục 3) đã nêu bài 07, 13, 30, 41 là ví dụ ranh giới.

**Câu 2 lệch (7 bài):** 17, 29, 32, 34, 36, 43, 57. Với đáp án câu 1 của tôi, chỉ bài 36 và 43 đổi quyết định.

### 6.3 Kiểm lại các lỗi đã nêu ở mục 3

| Bài | Kết quả |
|---|---|
| 38, 57, 17, 34, 40, 36 | Đúng như đã nêu. Bài 57: việc ghép cặp là bịa; còn câu "có quan hệ nào không" thì tôi để chưa rõ |
| 14 | Nêu sai, đã đính chính ở mục 3 |

### 6.4 Phát hiện mới

- **Bài 08:** bài viết Meta "chiêu mộ thành công" Alexandr Wang. Bản 02 ghi `is_CEO_of Scale AI` như hiện tại; thiếu `works_at Meta`.
- **Cả hai bản bỏ sót:** bài 35 `Rambler integrated_into Gboard`; bài 51 Stephen Miller và Karoline Leavitt (Nhà Trắng); bài 54 Pam Bondi (Bộ Tư pháp); bài 59 Nguyễn Hùng Quân (Đoàn luật sư TP.HCM).
- **Bản 01 không nhất quán:** bài 42 cùng một câu, ghi Claude và Sora nhưng bỏ Gemini và Copilot.
- **Tôi cũng từng ghi thiếu:** 12 quan hệ ở bài 08, 09, 14, 19, 24, 27, 35, 37, đã bổ sung sau khi đối chiếu. Đừng coi danh sách quan hệ của bất kỳ bản nào là đủ.
- **Dữ liệu đầu vào có nhiễu:** cuối nhiều bài còn tiêu đề bài liên quan (lặp hai lần) và khung góp ý. Đã kiểm ở bài 01, 02, 12, 15, 20. Ví dụ bài 12: "Ông chủ ChatGPT" chỉ nằm trong tiêu đề liên quan. Không lấy phần này làm bằng chứng; nên ghi nhận cho Stage 4.9.

### 6.5 Ontology đã trả lời được gì cho Q1–Q10

Đối chiếu `config/ontology.yaml` 2.0:

| Mã | Ontology nói gì | Còn phải chốt |
|---|---|---|
| Q5 | `released_by` có giai đoạn `ANNOUNCED`; `developed_by` có `ONGOING`; `integrated_into` không đưa dự định hay quảng cáo vào snapshot; `partners_with` không có giai đoạn | Câu 2 chỉ hỏi "có thể có quan hệ", nên thông báo ra mắt nhiều khả năng được tính. Dự định hợp tác thì quy tắc gói câu hỏi không tính |
| Q6 | Chỉ ghi nhận khoảng trống cho "cựu CEO" | `works_at` trong quá khứ |
| Q7 | `invested_in` không có định nghĩa | Cổ phần |
| Q8 | Có kiểu `Product`, `Software`, `Platform` nhưng không định nghĩa | Vật liệu, giao thức, cửa hàng |
| Q9 | `integrated_into` yêu cầu hai đầu **có tên** | Đã rõ cho quan hệ này: không tính |
| Q1–Q4 | Không thuộc ontology (là phạm vi miền) | Cần bạn chốt |
| Q10 | Không có quy tắc | Cần bạn chốt |

**Khoảng trống mới:** `Platform` không nằm trong kiểu chủ thể của `developed_by` và `released_by`. TikTok, Zalo, Instagram, Xiaohongshu chỉ ghi được hai quan hệ này nếu gán kiểu `Software` hoặc `Product`. Không sửa ontology trong lượt này.

### 6.6 Quy tắc nên chốt thêm

| Mã | Câu hỏi | Bài | Bạn chốt |
|---|---|---|---|
| Q11 | Đã ghi `is_CEO_of` thì có ghi thêm `works_at` không? | 44 | |
| Q12 | Đồng tổ chức một sự kiện có tính `partners_with` không? | 24, 27 | |
| Q13 | Cộng tác viên có tính `works_at` không? | 15 | |
