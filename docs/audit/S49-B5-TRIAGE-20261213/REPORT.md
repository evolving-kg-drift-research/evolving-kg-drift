# M1 · Phân nhóm ưu tiên duyệt Stage 4.9 · 13/12/2026

[Hàng đợi theo ID](../../../outputs/m1_s49_b5_triage_20261213/queue.csv) · [Manifest](../../../outputs/m1_s49_b5_triage_20261213/manifest.json) · [Mã phân nhóm](triage.py) · [30 đề xuất 02A](../S49-ROUND02A-20261212/REPORT.md)

Đây là kế hoạch hỗ trợ người duyệt. Toàn bộ 1.073 claim thuộc 692 bài còn REVIEW_REQUIRED. Không áp dụng đề xuất, sửa trích dẫn hay cách ly dữ liệu. Giữ nguyên sổ R2, nguồn A1, C2 và hai phản hồi bị chặn. Mỗi claim vào một nhóm theo ID, giữ đủ cờ gốc. Một bài có thể xuất hiện ở nhiều nhóm. 601 lỗi domain/range và 202 vòng tự nối trên toàn R2 có giao nhau. Con số 77 là vòng tự nối đơn lẻ ngoài 02A.

| Nhóm | Claim | Bài riêng trong nhóm | Claim cần xem trong phương án lấy mẫu | Hướng xử lý đề xuất |
|---|---:|---:|---:|---|
| 02A | 30 | 21 | 30 | Duyệt theo mã sẵn có trước, 21 Q7 và 11 bất đồng ontology giao nhau 6 ID, kèm 4 claim cùng bài |
| domain | 459 | 322 | 82 | Kiểm lại kiểu chủ thể, đối tượng, hướng quan hệ và ontology tại phiên bản gốc |
| loop | 77 | 59 | 77 | Xác minh ràng buộc cấm tự nối và hai ID trước/sau phân giải |
| both | 105 | 88 | 66 | Kiểm độc lập cả hai điều kiện, giữ đủ hai nguyên nhân |
| repeat | 192 | 92 | 192 | Liệt kê mọi span khớp cùng ngữ cảnh, băm thân bài và đoạn trích, xác nhận vị trí duy nhất được bằng chứng hỗ trợ |
| verbatim | 173 | 137 | 173 | Lần lại đúng văn bản gốc, đề xuất span mới chỉ khi đối chiếu được nguyên văn, không dùng khớp gần làm chứng cứ |
| mixed | 31 | 27 | 31 | Kiểm tra cả bằng chứng và cấu trúc, xử lý riêng từng claim |
| exception | 6 | 6 | 6 | Duyệt 3 quan hệ lạ, 2 thiếu thuộc tính và 1 tên rỗng |
| Tổng | 1.073 | 692 bài duy nhất | 657 | Chưa có quyết định mới |

## Trình tự áp dụng sau phê duyệt

1. Hoàn tất 02A trước. Với 641 dòng trong domain, loop và both, người phụ trách cần phê duyệt phiên bản quy tắc, ontology và hậu quả xử lý trước khi áp dụng hàng loạt. Kiểm tra tự động 100% theo payload và provenance A1. Nếu tín hiệu chỉ do nhầm kiểu, lỗi liên kết, alias hoặc thiếu bằng chứng thì chuyển duyệt thủ công. Không đồng nhất lỗi cấu trúc với sự sai lệch của sự kiện.
2. Với từng quy tắc, xếp hạng bài bằng SHA-256 của seed, nhóm và ID bài, lấy tối đa 59 bài và rà mọi claim của nhóm thuộc bài đó. Khi tỷ lệ bài có lỗi từ 5%, xác suất bỏ sót toàn bộ với 59 bài lấy ngẫu nhiên không hoàn lại có giới hạn trên 0,95⁵⁹ ≈ 4,85%. Giả định thứ tự băm độc lập với lỗi. Đây là kiểm tra theo bài của từng nhóm, không phải chứng nhận tỷ lệ sai toàn kho. Người duyệt độc lập cần giữ mẫu này ngoài lúc xây quy tắc, không điều chỉnh quy tắc theo mẫu rồi dùng lại để xác nhận. Nếu có bất đồng thì dừng lô tương ứng và rà toàn nhóm.
3. Với 416 claim ngoài mẫu, chỉ giảm rà tay khi quy tắc và kết quả kiểm tra đạt điều kiện đã duyệt. Mọi quyết định phải có sổ nối tiếp theo claim gồm ID, hash gốc, người duyệt, căn cứ, hành động, version và quan hệ thay thế. Quyết định chính sách khoa học ghi riêng vào decision_log. Không tự lấy vị trí đầu tiên cho span lặp hoặc tự gán trạng thái Q7.
4. Đối chiếu lại 12.067 claim, 3.126 ID bài, kiểm tra nhóm qua cờ và bài không sinh claim theo ROUND01. Chỉ xem xét chuyển 4.10 sau khi 4.9 VERIFIED và có yêu cầu riêng.

Tái lập từ thư mục gốc với môi trường WSL và PYTHONPATH=src:. bằng `python -B docs/audit/S49-B5-TRIAGE-20261213/triage.py outputs/m1_s49_b5_triage_repeat`. Đích phải mới. SHA-256 queue.csv của đợt này là `ced003140f23f06bc648817877058fefb45d39f102d1c0f2d23eab2558fb5bbb`.
