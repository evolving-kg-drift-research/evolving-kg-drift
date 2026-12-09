# Đối chiếu bản review "AI ngoài 01"

Ngày: 2026-12-05. Nguồn: văn bản do chủ dự án dán vào phiên Claude, lưu nguyên văn ở [ai_ngoai_01_raw.md](ai_ngoai_01_raw.md) (SHA-256, 16 ký tự đầu: `d9cf1571abf1e248`). Chủ dự án xác nhận ngày 05/12: AI này review độc lập, **không đọc được dự án** (đây là lời khai, không kiểm chứng được từ hồ sơ). Tên mô hình **chưa ghi**. Gói câu hỏi không chứa quy tắc Q1–Q13. Chỉ là tư vấn; không phải nhãn người.

## Kiểm tra máy

- 60/60 dòng, đúng thứ tự, `sha8` khớp.
- 107 đoạn trong ngoặc kép: 106 khớp nguyên văn. Đoạn còn lại (bài 12) chỉ khác ký tự ẩn có trong bản gốc. Không thấy trích dẫn bịa.
- Ba gạch đầu dòng không kèm trích dẫn riêng: bài 02, 14, 20.
- Số đếm thật: câu 1 có 18, không 42; câu 2 có 48, không 10, chưa rõ 2. Phần tổng kết của bản này ghi "17 bài true" là sai.

## So với bản Claude

Khi chưa áp quy tắc: câu 1 giống 59/60 (chỉ lệch bài 37); câu 2 lệch bài 17, 29, 54. Hai AI giống nhau không chứng minh là đúng.

Sau khi áp [quy tắc đã chốt](../../M1-S46-RUBRIC-V2-01/rubric_v2_addendum_01.md):

| Bài | Claude | AI ngoài 01 | Ảnh hưởng quyết định lọc |
|---|---|---|---|
| 03, 31, 40 | PENDING | không (tự ghi là ca biên) | Có |
| 13 | PENDING | không | Có |
| 45 | PENDING | có | Có |
| 37 | có | không (ca biên) | Có: INCLUDE hay OUTSIDE_DOMAIN |
| 54 (câu 2) | có | chưa rõ | Không, vì bài ngoài miền |

- Bài 17: bản này ghi `Apple Store Online released_by Apple`. Theo Q8, cửa hàng không phải sản phẩm: bỏ, câu 2 thành "không".
- Bài 57: bản này để chưa rõ. Theo Q8: "không".
- Bài 48 (`ByteDance invested_in`) và bài 59 (`VNG Limited invested_in`): theo Q7 không tính. Câu 2 của hai bài vẫn "có" nhờ quan hệ khác.
- Bài 37: hai AI lệch nhau và đều thấy là ranh giới. Theo quy tắc "ca mờ để PENDING", Claude đề nghị chuyển sang `PENDING`.

## Hai điểm bản này nêu ra

- **`works_at` với cơ quan nhà nước, Liên Hợp Quốc:** ontology chỉ yêu cầu `Organization`, không giới hạn loại tổ chức, nên tính. Trong nhóm bản này liệt kê, chỉ bài 06 thuộc miền, nên chỉ bài 06 phụ thuộc vào điểm này.
- **Bài 54:** "Bộ trưởng Thương mại Mỹ" có đủ để ghi tổ chức "Bộ Thương mại Mỹ" không. Quy tắc hiện tại chưa phủ.

## Quan hệ bản Claude còn thiếu

Đã kiểm trong văn bản gốc. Không đổi câu trả lời có/không. Không sửa vào câu trả lời của Claude để giữ rõ nguồn.

- Bài 02: `Gen-3 Alpha released_by Runway`.
- Bài 14: Bordeaux TV, The Serif, The Frame, TV Micro RGB `released_by Samsung`.
- Bài 15: `Launchpad developed_by Feadship` (du thuyền; cần cân nhắc có phải `Product` trong ontology này).
- Bài 08: cả hai bản đều chưa ghi `Nat Friedman is_CEO_of GitHub`; bài viết "cựu CEO GitHub", theo Q6 là tính.

## So với bản 01 và 02

Câu 1 / câu 2, số bài giống nhau trên 60:

| | Bản 01 | Bản 02 |
|---|---|---|
| AI ngoài 01 (không xem dự án) | 40 / 54 | 51 / 55 |
| Claude, trước khi áp quy tắc (đã xem 01, 02) | 41 / 55 | 52 / 54 |

Ở câu 1, bài 01, 03, 13, 18, 31, 32, 40, 54: AI ngoài 01 và Claude giống nhau, khác cả bản 01 lẫn bản 02. Phần lớn là do hai bản trước để "chưa rõ" hoặc bản 01 rộng hơn; riêng bài 13 cả hai bản trước nói "có".

Giới hạn: đây vẫn là AI tư vấn. Theo D4, không dùng làm nhãn người, gold hay reviewer thứ hai. Các mô hình có thể sai giống nhau.
