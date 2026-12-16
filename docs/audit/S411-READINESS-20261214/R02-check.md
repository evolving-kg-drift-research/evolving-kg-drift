# R3 · Đối chiếu R02 và R01 ngày 14/12/2026

Đầu vào tại D:/Downloads, giữ nguyên hai sổ. SHA-256

- r3_blind_review_72_R02.jsonl · ce86ba77d2c97e8441fd871fadd904ad6dbb1f99a3ddad478e5080c097017c7a
- r3_blind_review_72_R01.jsonl · d068305a005457849838e8753094b782088dc3745bbb1d7da8bb15807cfceaf0
- sample.json · 10a9eeefe525afeaeeb116c36fd210f8439c2bfd61df95ee4d6dbc532589b8b3

R02 khớp chuỗi SHA-256 từng payload, previous, sequence, 72 ID duy nhất, hash mẫu và trích dẫn, quota. Thời gian tăng từ 13:00:41.989 đến 13:50:52.503 UTC+7 sau khóa D13b. Thời điểm đầu là lần ghi đầu tiên. Danh tính độc lập giữa người chấm chưa được xác nhận. [R01](R01-clock-check.md) chỉ dùng so sánh mô tả.

`python docs/audit/S411-READINESS-20261214/score_r3_d13b.py --submission D:/Downloads/r3_blind_review_72_R02.jsonl` trả BLOCKED, OPEN_REVIEW_CLAIMS:1. Chưa mở kết quả theo nhánh. Không áp dụng D13c.

Ghép theo claim_id. Hai sổ trùng 31 SUPPORTED, 29 PAST_ROLE, 9 ACTIVE_TENURE_NOT_ESTABLISHED và 1 UNSUPPORTED. Hai dòng khác nhau theo số thứ tự hiển thị

| # | works_at | R01 | R02 | Điểm cần phân xử |
|---|---|---|---|---|
| 18 | Liu Yunjie → Viện hàn lâm Kỹ thuật Trung Quốc | SUPPORTED | REVIEW | Thành viên học thuật có thuộc phạm vi liên kết D11? |
| 44 | Nick Clegg → Meta | SUPPORTED | ACTIVE_TENURE_NOT_ESTABLISHED | Phát biểu tại sự kiện tháng 10/2024 có xác lập vai trò lúc bài đăng? |

Trùng 70/72 mã. Trong 71 cặp có đủ hai phán quyết, trùng 70/71 (98,59%). Kappa mô tả không trọng số với Pe = (32×31 + 29² + 9×10 + 1)/71², κ = (70/71 − Pe)/(1 − Pe) = 0,9772. Không loại #18 khỏi mẫu số D13b. Chưa chọn sổ chính thức hay phân xử. Không thay đổi v3, không chạy R4.
