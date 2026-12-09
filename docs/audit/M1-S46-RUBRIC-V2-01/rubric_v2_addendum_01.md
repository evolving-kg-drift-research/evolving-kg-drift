# Bổ sung 01 cho rubric v2: quy tắc ranh giới Q1–Q13

Ngày chốt: 2026-12-05. Người chốt: chủ dự án, qua bốn câu hỏi trong phiên làm việc với Claude. `rubric_v2.md` giữ nguyên; tệp này bổ sung cho mục 3.

## Bối cảnh cần khai báo

- Quy tắc được chốt **sau khi** đã có kết quả AI cho cả 60 bài hiệu chuẩn, và chủ dự án đã được xem tóm tắt các bài lệch. Đây không phải quy tắc đặt mù.
- Phạm vi đã chốt: 60 bài hiệu chuẩn. Việc áp cho hàng đợi 4.952 bài **chưa được xác nhận**.
- Chưa ghi vào `decisions/decision_log.jsonl`.

## Câu 1: thuộc miền AI (phương án "Chặt, ca mờ để PENDING")

| Mã | Quy tắc |
|---|---|
| Q1 | AI chỉ được nhắc thoáng qua: không thuộc miền |
| Q2 | AI làm công cụ hoặc giải pháp trong chủ đề khác: chỉ tính khi bài phân tích AI thành một phần nội dung đáng kể |
| Q3 | Thuật toán gợi ý, sinh trắc học mà bài không gọi là AI/ML: không tính |
| Q4 | AI chỉ là tính năng phụ hoặc kế hoạch: không tính |
| Chung | Bài nằm đúng ranh giới: để `PENDING` kèm `pending_reason` |

## Câu 2: có thể có quan hệ

| Mã | Quy tắc |
|---|---|
| Q5 | Tính: đã công bố hoặc ra mắt, đang phát triển. Không tính: dự định hợp tác hay tích hợp, tin rò rỉ |
| Q6 | Vai trò quá khứ được bài nói rõ: tính |
| Q7 | `invested_in` chỉ khi bài nói đầu tư, nhà đầu tư hoặc mua cổ phần; chỉ ghi tỷ lệ sở hữu thì không |
| Q8 | Vật liệu, giao thức, cửa hàng không phải `Product`/`Software` |
| Q9 | Sản phẩm không có tên riêng: không tính |
| Q10 | Cụm "X của Y" hoặc "công ty đứng sau X": tính. Chỉ có tên sản phẩm, chú thích ảnh, tiêu đề bài liên quan: không tính |
| Q11 | Đã ghi `is_CEO_of` thì không ghi thêm `works_at` cho cùng cặp |
| Q12 | "Phối hợp tổ chức" một sự kiện: tính `partners_with` |
| Q13 | Phóng viên cộng tác: không tính `works_at` |

Chưa chốt: CEO của đơn vị khu vực (bài 14) ghi thế nào. Không làm đổi câu trả lời có/không của bài đó.

## Áp vào câu trả lời tư vấn của Claude

Đây là ý kiến AI (đã xem bản 01 và 02), **không phải nhãn người**. Câu trả lời gốc trong `../M1-S46-AI-ASSIST-01/responses/` được giữ nguyên; công cụ phân xử vẫn hiện bản gốc, nên đối chiếu với bảng này. Việc xếp bài nào là "đúng ranh giới" là nhận định của Claude.

| Bài | Trước | Sau | Lý do |
|---|---|---|---|
| 03 | câu 1 không | PENDING | AI là yếu tố làm tăng lừa đảo, hai đoạn (Q2) |
| 13 | câu 1 không | PENDING | AI đứng đầu danh mục công nghệ chiến lược; Q1–Q4 không phủ trường hợp này |
| 31 | câu 1 không | PENDING | AI là công cụ của tin tặc, ba đoạn (Q2) |
| 40 | câu 1 không | PENDING | Hai đoạn cuối phân tích vai trò AI (Q2) |
| 45 | câu 1 có | PENDING | Siêu máy tính đa dụng, AI là một trong các ứng dụng |
| 29 | câu 2 chưa rõ | có | "Apple Watch với màn hình gập của Apple" (Q5, Q10) |
| 57 | câu 2 chưa rõ | không | Giao thức không phải phần mềm (Q8) |

Sau khi áp:

- Câu 1: có 18, không 37, PENDING 5.
- Câu 2: có 48, không 12.
- Quyết định lọc suy ra: INCLUDE 16, OUTSIDE_DOMAIN 37, NO_RELEVANT_RELATION 2 (bài 36, 43), PENDING 5.
