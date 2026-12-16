# Stage 4.10 Production · VERIFIED · 14/12/2026

Chủ dự án phê duyệt riêng 4.10 và kiểm chứng trong phiên này. Đã nối tiếp `s410_production_newsarticle_text_crlf_v1_20261214` vào [sổ quyết định](../../../decisions/decision_log.jsonl), giữ nguyên tiền tố SHA-256 `880a854ef9b29c1e5485e7c2d4848f780c0580ffe0e3e28a4249f596bce2e1d1`. Tên thư mục giữ hậu tố 20261213 theo yêu cầu. Thời điểm ghi manifest chuẩn hóa là 00:05:13 ngày 14/12/2026 tại Bangkok. Chỉ chạy 4.10 qua WSL, không mở 4.11.

## Kết quả

[Manifest Production](../../../outputs/m1_s410_production_20261213/manifest.json) · [Manifest chuẩn hóa](../../../outputs/m1_s410_production_20261213/temporal_normalization_manifest.json) · [Báo cáo runner](../../../outputs/m1_s410_production_20261213/summary.json) · [Đối chiếu hash](replay_receipt.json)

- 3.126 bài đầu vào có đủ nguồn. 309 bài không có claim giữ lại từ 4.9. Ba đầu ra có cùng 11.209 claim ID duy nhất trên 2.817 bài. Không thêm, mất hay nhân bản claim.
- 484 bài có Wayback ưu tiên, tương ứng 2.013 claim, độ tin cậy 0,96. 2.642 bài dùng ngày công bố, tương ứng 9.196 claim, độ tin cậy 0,75. Không có claim thiếu căn cứ thời gian theo stage410_policy_v2. 40 bài có cả hai loại nguồn được chọn Wayback. 3.196 liên kết truy xuất, 3.156 proof. Bộ đọc newsarticle_text_crlf_v1 xử lý 23 bài, 87 claim.
- Q7 gồm 10.993 ASSERTED, 118 NEGATED và 98 HEDGED. Không gán valid_from hoặc valid_to từ ngày công bố. Chưa xác nhận độ đúng ngữ nghĩa hay tư cách vào KG. Giữ cảnh báo 338 bài có ít nhất một bản HTML báo chỉnh sửa sau hơn 24 giờ.
- [Bộ đọc độc lập](verify.py) kiểm tra hash, tập ID 4.9, các trường liên kết giữa hai Parquet và CSV, Q7, thời gian, cutoff cuối ngày Việt Nam, lựa chọn bản nguồn và nội dung từng proof. Đã đối chiếu source_audit với bản readiness v2. Có thể chạy lại chỉ đọc bằng `python docs/audit/S410-PRODUCTION-20261214/verify.py`.
- [Tái lập](replay.py) bằng cùng runner trong thư mục tạm với cùng đường dẫn tương đối. SHA-256 khớp từng byte trên ba tệp chuẩn, source_audit.json, summary.json và toàn bộ proof. Khớp semantic_sha256 của manifest chuẩn hóa. Không yêu cầu hash byte của manifest chứa thời gian ghi thực tế giống nhau. Hai lần chạy cùng WSL, chưa kiểm tra tái lập chéo Windows. Manifest ghi mode production, access.state dev theo quy ước chưa mở dữ liệu khóa, scientific_certification false. Cây Git đã có thay đổi trước khi chạy.

## Điểm dừng

Gói [duyệt works_at ngoại tuyến](../../../outputs/m1_works_at_review_20261214/review.html) chứa đúng 146 claim ASSERTED trên 134 bài. Đã đối chiếu hash nội dung và lát cắt, thử ghi, xuất và nhập sổ trên Chrome với dữ liệu thử tách biệt. Sổ JSONL nối tiếp, dùng SHA-256 để kiểm tra liên kết. Xuất bản sao trước khi đóng. Chưa có quyết định từ gói này. Hoàn tất kiểm toán trước 4.11. Nếu có quyết định làm thay đổi claim, phải đánh giá ảnh hưởng đến phiên bản 4.9 và 4.10. G1–G5, W7, W8 và H1 xác nhận vẫn bị chặn.
