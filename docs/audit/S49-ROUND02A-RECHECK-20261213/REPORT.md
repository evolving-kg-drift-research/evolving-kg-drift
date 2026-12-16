# Stage 4.9 · Tái thẩm định ROUND02A · 13/12/2026

**Đã đối chiếu toàn bộ 30 claim trên 21 văn bản. Chưa có phán quyết của người duyệt cho từng nhóm.** Đây là đề xuất phân xử lần hai. Giữ 1.073 claim ở REVIEW_REQUIRED, trong đó 1.043 ngoài 02A. Chưa cấp quyền chuyển Stage 4.10.

[Trích dẫn từng mã và liên kết văn bản gốc](../S49-ROUND02A-20261212/REPORT.md) · [Đề xuất gốc](../S49-ROUND02A-20261212/proposals.jsonl) · [30 bản ghi kiểm tra](../../../outputs/m1_s49_round02a_recheck_20261213/checks.jsonl) · [Manifest](../../../outputs/m1_s49_round02a_recheck_20261213/manifest.json)

## Phán quyết đề nghị

| Mã 02A | Xử lý đề nghị | Căn cứ |
|---|---|---|
| **24** | Chấp nhận sửa trích dẫn sau duyệt | Bài gọi Amanda Askell là nhân viên tại Anthropic. Cấu trúc “không chỉ” nhấn mạnh vai trò. Tại [624,692) chỉ thay t đầu câu thành T, 67 ký tự sau giữ nguyên. Không sửa hai đầu quan hệ, kiểu hay thuộc tính. |
| **01** | Chờ xác nhận affiliation | “Chuyên gia Mark Gurman của Bloomberg” đủ xác lập liên hệ, còn cách đồng nhất liên hệ này với works_at cần người duyệt xác nhận. Cờ phủ định và tin đồn trong câu dài nằm ngoài mệnh đề quan hệ. |
| **08** | Chờ xác nhận chiều, kiểu và hiệu lực | Câu đầy đủ cho biết có thể dùng ChatGPT thông qua Siri. Cần phân xử liệu cụm “tích hợp của Siri với ChatGPT” có đủ cho chiều ChatGPT → Siri và kiểu AI_Model ở đúng độ chi tiết. Không suy ra phiên bản hay tự gán EFFECTIVE. |
| **11** | Chờ xác nhận thuộc tính nhiệm kỳ | Văn bản chỉ rõ Lip-Bu Tan là CEO mới của Intel. Kiểm riêng cách mã hóa REGULAR và current, tránh suy diễn ngày bắt đầu chức vụ. |
| **04** | Giữ chờ bằng chứng | Công bố Trainium và kế hoạch thế hệ sau không đủ cho ONGOING của đúng sản phẩm. Cấm tự chuyển stage thành COMPLETED để hợp thức hóa claim. |
| **22** | Giữ chờ bằng chứng | Đã kiểm c001 cùng bài. Đó là works_at, dẫn câu thành lập công ty năm 1989. Cụm “vị CEO” không đủ xác nhận CEO của Strategy, REGULAR và current. Hai lần nhắc CEO trong tên chương trình phỏng vấn cũng không xác lập chức vụ. |
| **28** | Giữ chờ bằng chứng | Rời ghế chủ tịch không đủ xác định CO_FOUNDER, former_1 hoặc kết thúc tất cả quan hệ công việc. Giữ cờ xung đột Q7. |
| 02, 03, 06, 07, 17, 18, 19, 20, 25, 26, 29 | Đề xuất cách ly 11 claim | Kiểu đối số ngoài ontology hoặc tự nối. Không đảo chiều, tự tách hai ID trùng tên hay đổi Person thành Organization. |
| 05, 09, 10, 12, 13, 14, 21, 23, 27, 30 | Đề xuất cách ly 10 claim | Toàn văn thiếu chuỗi tên đối tượng và đoạn dẫn không hỗ trợ bên phát triển. Tìm chuỗi không giải quyết bí danh. Riêng 13 và 14 trích đúng câu so sánh hiệu năng nhưng quan hệ không được xác lập. |
| 15, 16 | Đề xuất cách ly 2 claim | Sự xuất hiện của Anthropic trong bài về Claude Code hoặc việc giám đốc Nvidia dùng Perplexity không đủ xác lập quan hệ developed_by ở các đoạn dẫn. |

Không ca nào trong 11 bất đồng V5 và YAML chỉ cần điền event_stage. Bốn đoạn đề xuất 01, 08, 11 và 24 đều có đúng một vị trí nguyên văn, qua kiểm tra cấu trúc ontology và Q7 trả ASSERTED. Bốn kết quả máy này không xác nhận ngữ nghĩa. Với 26 mã khác, toàn bộ đoạn lưu lại chỉ có vai trò CONTEXT_ONLY.

## Cách ghi sau phán quyết

Chỉ chấp nhận bản ghi nối tiếp từ người duyệt có phạm vi mã cụ thể theo [quy định bằng chứng](../../data_pipeline_spec.md#L1175) và [D8](../../../research_notes/M2-B5-20261213/D6-D10.md). Giữ decision ID, thời gian thực, mã người duyệt, claim_id, original_sha256, băm đề xuất, căn cứ và liên kết phiên bản thay thế. Nếu duyệt 24, cần tạo phiên bản thủ công mới có đủ hai cờ Q7 tường minh, span, provenance và băm bằng chứng rồi kiểm tra lại. Không ghi đè cờ V5. Phê duyệt cách ly chỉ loại bản trích khỏi bàn giao theo quyết định, không phủ nhận sự kiện ngoài đời.

Nếu duyệt đúng phương án, sau khi ghi và kiểm chứng 23 quyết định cách ly cùng một bản sửa sẽ còn 1.049 claim mở, gồm 6 mã 02A. Đây là **dự báo**, số hiện tại vẫn là 1.073. Không thay A1, C2, hai phản hồi bị chặn, R2, đề xuất gốc hay sổ phê duyệt.

## Tái kiểm tra

Chạy từ gốc với PYTHONPATH=src:. trong môi trường dự án. Đã chạy verifier 02A gốc, đối chiếu lại theo ID và hash với R2, bản A1 và văn bản gốc, kiểm tra chéo bằng [bộ đọc độc lập](../../../research_notes/M2-B5-20261213/measurement/verify.py). Lặp [recheck.py](recheck.py) cho cùng 30 dòng JSONL với SHA-256 `ec99b68b9b09fa01024b86b43115f36a7241637d5ebde2a3e87fdb7557c2b800`. So sánh ở dạng JSON chuẩn giữ tuple Q7 dưới dạng mảng. Chỉ kiểm tra hồ sơ, chưa VERIFIED toàn Stage 4.9.

```bash
python -B docs/audit/S49-ROUND02A-20261212/verify.py
python -B docs/audit/S49-ROUND02A-RECHECK-20261213/recheck.py outputs/m1_s49_round02a_recheck_repeat
python -B research_notes/M2-B5-20261213/measurement/verify.py
```
