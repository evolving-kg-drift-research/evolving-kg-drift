# Hướng xử lý có căn cứ cho 8 ca body đang chặn `audit["pending"] == 0`

Ngày: 2026-12-03. `network_requests: 0`. Chưa chạy lại Stage 4.4/4.5/4.6, chưa mở OCR/tải media, không bỏ điều kiện `audit["pending"] == 0`.

## 1. Nhóm 1 — Bốn bài Longform (`UNVERIFIED_ARTICLE_REGION_HOLD`)

- **Phạm vi:** `membership_8da49bb26e0fb184537422885cad6daa`, `membership_a1497e158316a5510f9769becfdeeff8`, `membership_e7b301be2749b69ea0df9fdb205b4299`, `membership_fb7ec77981994b87efbb84f031a19123`.
- **Bằng chứng DOM ([longform_dom_audit.json](../M1-S46-REMEDIATION-02/longform_dom_audit.json)):** 4/4 dùng container `div.detail-content.contentOuter.sp-detail-content` (`21`–`36` `<p>` sạch, `header` ngoài container, không lẫn bài liên quan/quảng cáo; `0` bài khác trong corpus dùng bố cục này). `h1` và `sapo` bằng `null` vì nằm trong ảnh cover eMagazine.
- **Phương án upstream (chưa thực thi):**
  1. Tạo phiên bản mới `tuoitre_parser_v3` hỗ trợ quy tắc bố cục `div.detail-content.contentOuter.sp-detail-content` (không ngoại lệ theo ID).
  2. Ghi nhận minh bạch `title_in_html = null`, `sapo_in_html = null` (tuyệt đối không tự bịa title/sapo từ suy đoán).
  3. Sinh `body_variant_id` phiên bản mới trong child run Stage 4.4 mới, lưu bảng ánh xạ `old_body_variant_id -> new_body_variant_id`, kiểm tra lại ảnh hưởng cụm/near-dup/lineage ở Stage 4.5 (chỉ 4 body này đổi cờ chất lượng, không ảnh hưởng 4.953 body còn lại).

## 2. Nhóm 2 — Bốn bài `TITLE_SAPO_ONLY`

- **Phạm vi:** `membership_1ed3d7c39c05bb7f862d0eb836c3654e`, `membership_31648bbdd964d278a056c866d1e9b473`, `membership_99239d0a9557942e8aaece16f8fc6771`, `membership_9e9712902a6c5f218bfcc3d6fb9208e8`.
- **Bằng chứng HTML ([title_sapo_4_html_audit.json](title_sapo_4_html_audit.json)):** **4/4 được xác nhận là `NON_TEXT_PRIMARY_MEDIA`** (không phải parser bỏ sót văn bản): `div.detail-content` chỉ chứa `5`–`238` ký tự chú thích kèm `1`–`6` thẻ `<img>` infographic/ảnh.
- **Đề xuất quyết định phạm vi nghiên cứu riêng:**
  - Vì thông tin chính nằm trong ảnh/infographic, cần một quyết định phạm vi nghiên cứu chính thức trong `decisions/decision_log.jsonl`: **(a)** giới hạn corpus Stage 4.6 theo tiêu chí bài có thân bài văn bản (text-primary articles) được đăng ký rõ trong policy, **hoặc (b)** bổ sung quy trình xử lý đa phương thức có kiểm chứng ở đợt riêng.
  - Hiện tại tiếp tục giữ `PENDING`; không đổi thành `EXCLUDE` chỉ để đạt PASS.
