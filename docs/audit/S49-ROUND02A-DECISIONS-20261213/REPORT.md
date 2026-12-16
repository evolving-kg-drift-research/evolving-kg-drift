# Stage 4.9 · ROUND02A và gói duyệt tiếp theo · 13/12/2026

## Đối chiếu tại phiên bản sổ này

[Quyết định](../../../decisions/decision_log.jsonl) `s49_round02a_partial_20261213` liên kết [27 dòng theo claim](../../../decisions/s49_round02a_20261213.jsonl). [Trình kiểm tra](verify.py) đọc lại tiền tố sổ, SHA-256 của hàng đợi, đề xuất, bản gốc, bài khóa, vị trí và bản thay thế. Đã đối chiếu 26 QUARANTINE và 1 REPAIR_QUOTE_ONLY. [Đề xuất ban đầu](../S49-ROUND02A-20261212/REPORT.md) và [hồ sơ tái kiểm](../S49-ROUND02A-RECHECK-20261213/REPORT.md) giữ nguyên.

- 23 ca cách ly như đề xuất tái kiểm. Thêm 04, 22, 28 với lý do `INSUFFICIENT_SOURCE_EVIDENCE_IN_LOCKED_ARTICLE`. 04 thiếu chứng cứ ONGOING cho đúng thế hệ Trainium. 22 thiếu vai trò CEO hiện tại của Strategy, giữ riêng claim works_at cùng bài. 28 thiếu CO_FOUNDER và former_1. Phạm vi phán quyết là bản trích V5 trong bài đã khóa.
- 24 sửa duy nhất t thành T tại [624,692), giữ nguyên triple và thuộc tính. Bản thay thế thủ công có ID mới, qua kiểm tra span, ontology và Q7. Cache V5 giữ nguyên.
- Còn 1.046 = 1.073 − 27 trong [hàng đợi đối chiếu](../../../outputs/m1_s49_b51a_review_20261213/remaining.csv). R2 lịch sử vẫn có 1.073 dòng gắn cờ. Sau khi duyệt đủ ba mã dưới đây mới còn 1.043.

## Ba đề nghị đang chờ người duyệt

Đối chiếu quy ước trong 10.994 dòng CHECKED của A1. Tần suất chỉ hỗ trợ kiểm tra tính nhất quán. Bằng chứng từng trường hợp vẫn là văn bản gốc.

| Mã và span đề xuất | Căn cứ | Giới hạn |
|---|---|---|
| 11 [714,748) | Bài nêu CEO mới của Intel và người được thay thế. 3/3 claim Lip-Bu Tan–Intel đã qua kiểm tra dùng REGULAR/current. Trong 1.375 is_CEO_of có 1.335 dùng cặp này. | Đề nghị giữ thuộc tính. Không suy ra ngày bắt đầu nhiệm kỳ. |
| 08 [3862,3979) | Bài nói sử dụng chatbot qua tích hợp Siri với ChatGPT hiện nay. 425 integrated_into có thuộc tính rỗng, 11/11 ChatGPT → Siri dùng AI_Model → Software. | Đề nghị giữ hướng và kiểu. Ontology và kiểm tra tĩnh Stage 4.10 không bắt buộc trường ẩn. Không tự gán EFFECTIVE hay nhập thông tin về Gemini. |
| 01 [3840,3876) | “Chuyên gia Mark Gurman của Bloomberg” trực tiếp gắn vai trò và tổ chức. Có ba tiền lệ cùng người và tổ chức. Nội dung tin đồn ở mệnh đề khác. | Đề nghị nhận works_at khi văn bản xác quyết vai trò nghề nghiệp ngoài CEO gắn trực tiếp và đơn nghĩa với tổ chức. Không suy diễn hợp đồng hay thời hạn. Loại trường hợp chỉ dẫn nguồn, làm khách, sở hữu mơ hồ hoặc phủ định chính vai trò. |

Đối chiếu [ontology](../../../config/ontology.yaml), [bộ kiểm tra](../../../src/kg_pipeline/stage_4_10_to_4_16_bridge.py) và [đường dẫn Production](../../../src/kg_pipeline/stage_4_10_to_4_18_prod.py). Chưa dùng quy ước 01 để sửa corpus. Nếu duyệt quy tắc chung cần kiểm tính nhất quán cả nhóm CHECKED và REVIEW_REQUIRED, lưu phiên bản và ca biên. Trước bàn giao phải kiểm tra bảo toàn lineage từng claim trong cùng bài khi trộn bản sửa tay và V5. Không gán cache V5 cho bản sửa tay hoặc thay metadata toàn bài. Chưa tạo handoff mới hay chạy 4.10.

## Quy tắc đề nghị S49-STRUCT-v1 · Chưa áp dụng

[641 claim](../../../outputs/m1_s49_b51a_review_20261213/structural.csv) · [225 claim trong mẫu](../../../outputs/m1_s49_b51a_review_20261213/sample.csv) · [Gói HTML cục bộ](../../../outputs/m1_s49_b51a_review_20261213/review.html) · [Manifest](../../../outputs/m1_s49_b51a_review_20261213/manifest.json)

Đã đọc lại toàn bộ 1.046 claim còn mở từ payload, đối chiếu ID, hash, cờ và nguyên văn. Giữ mẫu [định trước](../S49-B5-TRIAGE-20261213/REPORT.md) theo thứ tự SHA-256 của `49131226/nhóm/ID_bài`. Mỗi nhóm lấy 59 bài, có 170 bài phân biệt. Cần người duyệt độc lập xem toàn bộ claim thuộc nhóm lấy mẫu trong từng bài.

| Nhóm | Tổng / mẫu | Chỉ đề nghị cách ly bản trích khi xác nhận |
|---|---:|---|
| domain | 459 / 82 | Kiểu hai đầu và hướng đúng như nguồn, vi phạm domain/range hiện hành. Không đảo chiều hay đổi kiểu tự động. |
| loop | 77 / 77 | Hai đề cập thực sự đồng nhất theo thông tin có sẵn đúng thời điểm và quan hệ cấm tự nối. Rà toàn bộ nhóm. |
| both | 105 / 66 | Kiểm riêng cả hai điều kiện, giữ cả hai mã lỗi. |

Nếu có nghi vấn alias, nhầm kiểu, nối sai ID, thiếu chứng cứ hoặc thiếu quyền quyết định, giữ duyệt tay. Gặp ngoại lệ trong mẫu thì dừng cả lô tương ứng, rà toàn nhóm. Giới hạn 0,95⁵⁹ ≈ 4,85% về khả năng bỏ sót khi ≥5% bài có lỗi chỉ áp dụng từng nhóm nếu thứ tự băm độc lập với lỗi. Không tái dùng mẫu sau khi điều chỉnh quy tắc. Chưa phê duyệt xử lý 416 claim ngoài mẫu. Còn 31 ca hỗn hợp, 6 ngoại lệ và 3 ca 02A tách riêng.

## Dùng gói HTML

Mở review.html ngoại tuyến trên Chrome. Có 225 ca cấu trúc và 365 ca trích dẫn. Đã đếm 405 vị trí cho 192 trích lặp, từ 2 đến 6 vị trí mỗi ca. Với 173 ca sai nguyên văn, sao chép đoạn từ toàn văn rồi chọn đúng ngữ cảnh. Nhập tên, chọn đề xuất, ghi căn cứ và bấm **Ghi vào sổ phiên** trước khi chuyển ca. Xuất JSONL trước khi đóng. Mỗi lần xuất chứa toàn bộ phiên, không ghép nối mù các bản xuất trùng. Mỗi dòng lưu chuỗi payload UTF-8 có SHA-256, mã băm dòng trước và mã băm đoạn được chọn. Chuỗi băm giúp phát hiện sai khác, không xác thực danh tính người duyệt. Gói chứa văn bản nguồn nên giữ cục bộ.

Đã thử trên Chrome với hai lựa chọn mẫu, kiểm tra chặn thiếu vị trí, chuỗi SHA và tải sổ. Không nhập thử nghiệm vào sổ thật. Trước khi nhập bất kỳ đề xuất nào cần tái kiểm nguồn, span, ontology, Q7, quyền duyệt và liên kết thay thế. Mức TESTED cho công cụ. Stage 4.9 vẫn EXECUTED, chưa VERIFIED. Không tự mở 4.10.

```bash
export PYTHONPATH=src:.
python -B docs/audit/S49-ROUND02A-DECISIONS-20261213/verify.py
python -B docs/audit/S49-ROUND02A-DECISIONS-20261213/packet.py outputs/m1_s49_b51a_review_replay
```
