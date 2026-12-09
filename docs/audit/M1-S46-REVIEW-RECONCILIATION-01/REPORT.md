# Đối chiếu bản review người dùng — 2026-12-04

Đầu vào: `C:/Users/ducan/.codex/attachments/a09442e5-5564-4096-9b3a-f48a23b342f2/Pasted text.txt`. Đây là review quy trình/mã và quản trị, chưa phải lượt gán nhãn nội dung của người cho 60 bài. Không tính là reviewer B hoặc dùng để đo đồng thuận nhãn.

Phạm vi: đọc trạng thái hiện tại, validator và script đóng gói; chạy bốn ca nhỏ trực tiếp trên `_validate_review` qua Python WSL. Không chạy stage, không mạng, không sửa mã/config/decision log/hồ sơ cũ.

## Đối chiếu các nhận định

| Nhận định | Kết quả |
|---|---|
| S46-REV-01: tên trường lệch và null không nhập trực tiếp được | Xác nhận. Phiếu review dùng `candidate_relation_ids`, `body_text_sha256_verified`, cho phép null; producer cần `relation_ids`, `body_text_sha256`, boolean. Cần bước xuất hợp đồng, không nhất thiết nới validator production. |
| S46-REV-02: bài loại cũng cần span | Xác nhận hành vi. Chưa đủ căn cứ gọi đây là lỗi HIGH: span mô tả chủ đề ngoài miền vẫn có ích; kết luận không có quan hệ cần chứng thực đọc toàn văn, không thể chứng minh bằng một span đơn lẻ. |
| S46-REV-03: cần trợ giúp tạo span | Nhu cầu hợp lý; chưa chứng minh toàn repo không có công cụ tương đương. Các script Stage4.6 tìm được chưa cung cấp luồng reviewer chọn đoạn rồi xuất span. Không bắt reviewer tính offset/hash bằng tay. |
| S46-REV-04/08: phạm vi media và sao lưu | Vẫn là phụ thuộc đã được ghi trong PROGRESS; đợt này không kiểm lại đích sao lưu vật lý. |
| S46-REV-05: phê duyệt | Xác nhận script ghi cứng thông tin người duyệt và root log hiện tìm thấy quyết định policy v2. Người dùng đã đồng ý nguyên tắc ngày công bố và quyết định theo nội dung trong hội thoại; không được kết luận họ chưa duyệt nguyên tắc. Chưa có căn cứ đó tự bao trùm toàn bộ bytes/chi tiết parser của v3. |
| S46-REV-06: rubric/ngưỡng | Rubric trỏ v2 nhưng lô v3 có ánh xạ, không tự thành lỗi đổi mẫu. Thiếu ngưỡng chưa phải lỗi nếu hiệu chuẩn chỉ mô tả bất đồng và adjudication; chỉ cần khóa ngưỡng trước nếu dùng làm quyết định PASS. Không tự đặt kappa hoặc tỷ lệ mới. |
| S46-REV-07: đóng gói/nguồn gốc | Cần hoàn thiện đường dựng gói cho parent mới. Chưa kiểm toàn bộ trạng thái commit của mọi hồ sơ. |
| S46-REV-09/10/11 | Không đủ nội dung finding, bằng chứng và repro trong bản gửi; chưa xác nhận. |
| S46-REV-12: AI advisory | Rủi ro ảnh hưởng người review là thật; không có bằng chứng nhãn AI đã nhập production. Bản cuối `ai_review_draft.jsonl` có 60 body ID và 124 span có start/end/hash. Nhận định thiếu các trường này chỉ đúng với ghi chú trung gian, không đúng cả gói. |
| S46-REV-13: thiếu run Stage4.6 mới | Xác nhận workspace có ba run 4.4/4.5, chưa có run 4.6 mới. Có bản sao manifest lịch sử trong `workspace/docs/audit/`; vì vậy nên nói thiếu manifest hiệu lực gắn parent mới, không nói không có tệp manifest nào. |

## Finding cần xử lý trước đóng gói

### S46-RC-01 — HIGH — Thiếu ranh giới giữa phiếu nháp và nhãn nhập producer

- **Affected:** `src/kg_pipeline/stage_4_6.py:194`; `docs/audit/M1-S46-CALIBRATION-PREP-04/calibration_review_rubric_v1.md`; template trong lô HANDOFF-V3-02.
- **Expected:** Ca chưa rõ giữ pending; chỉ nhãn đã hoàn tất được nhập đúng hợp đồng producer; sai hash vẫn bị chặn.
- **Actual:** `_validate_review` đòi boolean và `relation_ids`. `build_filter_decisions` gọi validator cho từng review trước khi dựng ledger; một review null được đưa thẳng vào có thể làm dừng toàn lời gọi.
- **Evidence/reproduction:** Trên cùng review fixture có hash đúng, reviewer ID và span đúng: resolved exclusion ACCEPTED; `domain_relevant=None` → `ContractError: Content review decisions must be booleans`; đổi `relation_ids` thành `candidate_relation_ids` → `ContractError: Content review needs relation_ids`.
- **Root cause:** Hợp đồng bản nháp và bản resolved khác nhau; chưa chứng minh đây là lỗi fail-closed của validator. Thiếu đường chuyển giao rõ ràng mới là vấn đề cần xử lý.
- **Minimal fix:** Thêm hoặc tái sử dụng bước xuất review: xác minh ID/hash, chuyển tên trường, chỉ xuất bản resolved có reviewer thật; lưu riêng toàn bộ pending và lý do. Producer vẫn nhận thiếu review thành pending; không ép null thành false, không bỏ bài khỏi mẫu số. AI advisory không được tự chuyển thành human review.
- **Regression:** Một resolved + một pending không làm mất pending khỏi ledger; nhãn sai hash/offset phải lỗi; không xuất AI draft như human; kiểm mapping ID mới.
- **Remaining blockers/tier:** Chưa sửa; các hành vi đã tái hiện bằng ca nhỏ, chưa nghiệm thu production.

### S46-RC-02 — HIGH — Script chuẩn bị vẫn gắn cứng parent cũ

- **Affected:** `scripts/prepare_stage46_package.py:105`, `:121`, `:123`, `:124`.
- **Expected:** Run, bundle, acceptance report và manifest cùng truy về `m1_s45_parser_v3_01`.
- **Actual/evidence:** `init_run(... parent_run_id="m1_s45_exec_01")`; acceptance path khóa vào run cũ và một tên file cụ thể; manifest lặp parent cũ. CLI không nhận parent. Chỉ đổi run-id/workspace không giải quyết được.
- **Root cause:** Script chuyên biệt cho gói lịch sử, chưa được tổng quát hóa tối thiểu cho parent mới; bundle cũng phải tồn tại trước.
- **Reproduction:** Đọc các dòng trên và CLI cuối tệp. Không chạy script vì nó có thể ghi quyết định/baseline trước khi thất bại ở đầu vào thiếu.
- **Minimal fix:** Nhận parent/report/bundle rõ ràng, kiểm liên kết và hash trước khi ghi; dựng bundle từ artifact mới đã xác minh. Tách kiểm tra chỉ đọc khỏi thao tác phê duyệt.
- **Regression:** Parent mới xuyên suốt; old-parent report/bundle bị từ chối; thiếu input không để lại quyết định/baseline/run dở dang; historical package bất biến.
- **Remaining blockers/tier:** Xác nhận bằng đọc mã và inventory run; chưa chạy đường mới, chưa sửa.

### S46-RC-03 — GOVERNANCE — Ghi quyết định tự động cần căn cứ cụ thể

- **Affected:** `scripts/prepare_stage46_package.py:70`, `:74`, `:82`, `:95`; `decisions/decision_log.jsonl`.
- **Expected:** Mỗi bản ghi phê duyệt gắn với thẩm quyền thực sự, phạm vi và nội dung được duyệt.
- **Actual/evidence:** Nhánh `not reuse_baseline` tạo APPROVED, ghi cứng `project owner, explicit replies in this session` rồi append log. Script không nhận/kiểm căn cứ phê duyệt tương ứng cho lần gọi cụ thể.
- **Root cause:** Gộp ghi phê duyệt và chuẩn bị artifact. Không kết luận mọi quyết định cũ vô hiệu: hội thoại có chấp thuận nguyên tắc, cần đối soát từng phạm vi.
- **Reproduction:** Đọc nhánh prepare dòng 51–101; không gọi mutation để tái hiện.
- **Minimal fix:** Bước prepare tiêu thụ quyết định đã đăng ký và hash phù hợp; nếu chưa có, xuất đề xuất cần đối soát, không tự ghi APPROVED. Bảo toàn log lịch sử.
- **Regression:** Thiếu/sai căn cứ không ghi log hoặc baseline; quyết định đúng chỉ dùng trong scope đã cấp; không tái gán người duyệt.
- **Remaining blockers/tier:** Chưa sửa; cần đối soát registration v3 chính xác, không cần hỏi lại các nguyên tắc người dùng đã trả lời.

## Xử lý AI advisory và thứ tự tiếp theo

1. Giữ nguyên gói AI làm hồ sơ riêng, không dùng làm gold, reviewer A/B hoặc input production. Việc AI review được người dùng yêu cầu không tự trở thành đăng ký dùng LLM quyết định khoa học. Nếu trước đó đã hiểu yêu cầu review kỹ thuật thành đọc/gợi ý nhãn 60 bài, cần công khai phân biệt hai việc thay vì giả định người dùng đã duyệt quy trình annotation mới.
2. Ghi metadata tiếp xúc AI trong biên nhận review mới: có AI advisory cho lô; ai đã xem, khi nào, trước/sau khi chốt nhãn. Không sửa ngược manifest handoff lịch sử `ai_prelabeling_performed=false` để che trạng thái tại lúc phát hành. Không khẳng định mẫu bị nhiễm chỉ vì tồn tại tệp: cần biết reviewer thực tế đã xem gì.
3. Bài loại ngoài miền vẫn ghi đoạn nội dung đại diện + lý do; loại do không có quan hệ cần chứng thực đọc toàn văn và ghi lý do, đoạn trích chỉ hỗ trợ truy vết. Chưa nới validator để chấp nhận span giả/rỗng. Nếu muốn thay yêu cầu span phải sửa hợp đồng có căn cứ riêng.
4. Sửa ranh giới nháp/resolved và bổ sung tiện ích lấy quote → offset/hash trước khi thu thập nhãn chính thức. Người review có thể đọc/ghi nhận sơ bộ ngay; chưa có run 4.6 không tự ngăn việc đọc lô đã hash đúng.
5. Sửa script parent và căn cứ phê duyệt; dựng gói mới từ `m1_s45_parser_v3_01`, chạy preflight, dừng trước production. Rubric mới ghi rõ hai tiêu chí, ca ranh giới và cách adjudication; không tự đặt ngưỡng thống kê.
6. Hoàn thiện sao lưu độc lập, xử lý quyết định phạm vi bốn media, review người thật theo phạm vi nghiệm thu. 60 bài là hiệu chuẩn, chưa thay thế review toàn hàng đợi 4.952 body.

Chưa chạy pytest/ruff toàn repo; chưa kiểm nội dung nhãn người vì chưa được cung cấp. Không chứng nhận Stage4.6 PASS. Báo cáo này là hồ sơ mới, không sửa các artifact hoặc kết luận lịch sử.
