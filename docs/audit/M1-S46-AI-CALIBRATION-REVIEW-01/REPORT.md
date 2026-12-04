# M1-S46-AI-CALIBRATION-REVIEW-01 — Review nội dung 60 bài

Ngày 2026-12-04, Asia/Bangkok. Phạm vi: review hỗ trợ bằng AI theo yêu cầu trực tiếp của người dùng; người dùng sẽ cung cấp phần tự review để đối chiếu. `network_requests: 0`.

## Kết quả và giới hạn nghiệm thu

Đã đọc toàn văn **60/60 body** trong lô `calibration_batch_60_v3_02.jsonl`, đối chiếu hash **60/60**, và kiểm **124/124 đoạn trích** khớp duy nhất với văn bản. Không chọn lại mẫu. Đây là đề xuất của AI, **chưa phải nhãn người review và chưa phải nghiệm thu khoa học Stage 4.6**.

| Đề xuất | Số bài | Diễn giải |
|---|---:|---|
| Giữ để xem xét tiếp | 24 | Có nội dung AI và ít nhất một quan hệ ứng viên |
| Loại vì ngoài miền AI | 22 | Đã đọc toàn văn; không dựa riêng vào việc thiếu từ khóa |
| Loại vì chưa thấy quan hệ phù hợp | 1 | Bài 13: chính sách AI nhưng chưa có cặp thực thể đủ căn cứ cho ontology |
| Chờ làm rõ | 13 | 11 ca ranh giới miền; 2 ca định danh/kiểu thực thể |
| **Tổng** | **60** | Giữ nguyên mẫu số và thứ tự lô |

| Tầng mẫu | Giữ | Loại ngoài miền | Loại thiếu quan hệ | Chờ | Tổng |
|---|---:|---:|---:|---:|---:|
| VnExpress, keyword=true | 11 | 0 | 1 | 3 | 15 |
| VnExpress, keyword=false | 1 | 13 | 0 | 1 | 15 |
| Tuổi Trẻ, keyword=true | 12 | 0 | 0 | 3 | 15 |
| Tuổi Trẻ, keyword=false | 0 | 9 | 0 | 6 | 15 |

**Không dùng 24/60 để suy tỷ lệ phù hợp của 4.952 body, chất lượng toàn corpus hoặc nhu cầu tăng thu thập.** Đây là mẫu hiệu chuẩn lấy đều bốn tầng, phủ 18 tháng. Chưa có nhãn người review để tính đồng thuận, độ chính xác hoặc thời gian lao động.

## Hồ sơ để đọc và đối chiếu

- [REVIEW_BY_ARTICLE.md](REVIEW_BY_ARTICLE.md): đủ 60 bài, mỗi bài có liên kết toàn văn gốc, quyết định đề xuất, lý do, quan hệ ứng viên, đoạn trích, vị trí và hash, cùng lưu ý ngữ nghĩa/thời gian.
- [ai_review_draft.jsonl](ai_review_draft.jsonl): 60 bản ghi máy đọc được; đề xuất nằm trong `proposal`, khai rõ `reviewer_type=AI`, `production_eligible=false`, `human_adjudication_required=true`. Không mang định dạng `content_reviews["reviews"]` dùng trực tiếp bởi runner.
- [human_review_blank.jsonl](human_review_blank.jsonl): 60 phiếu trống theo đúng ID/hash, không chứa đáp án AI; để người dùng lưu lượt review của mình trong tệp mới.
- [working_notes.jsonl](working_notes.jsonl): ghi chú đọc của AI trước khi gắn offsets; [input_receipt.json](input_receipt.json): biên nhận phạm vi và hash đầu vào; [summary.json](summary.json): số đếm.
- [verification_manifest.json](verification_manifest.json): kiểm lại đầu vào, offsets, hash và danh sách hash đầu ra sau cùng.

Mọi offset tính theo **Unicode code point của bytes UTF-8 giải mã, không chuẩn hóa**, bắt đầu từ 0, kết thúc loại trừ. Không dùng UTF-16 hoặc vị trí byte. Đoạn ngắn ở bài 12 xuất hiện hai lần đã được mở rộng theo ngữ cảnh trước khi xuất hồ sơ cuối; cả 124 đoạn cuối đều đơn trị. Các tên là mention, chưa có canonical entity ID: **không thể báo tăng bao nhiêu thực thể từ đợt này**.

## Những điểm cần người dùng ưu tiên review

| Bài | Vấn đề cần chốt | Đề xuất xử lý hiện tại |
|---|---|---|
| 01 | Máy quang khắc đa dụng, AI chỉ là một đầu ra sử dụng chip | Giữ chờ ranh giới hạ tầng AI với bán dẫn chung |
| 10 | Sự kiện đổi mới sáng tạo nhiều chủ đề, AI ở danh sách hoạt động | Giữ chờ mức liên quan trực tiếp |
| 15 | Du thuyền lãnh đạo Meta, bối cảnh điều chuyển nhân sự sang AI | Giữ chờ; không suy miền từ tên lãnh đạo/công ty |
| 18 | Robot có cảm biến, nhận thức và tự điều chỉnh, không nêu AI/ML | Giữ chờ; không loại chỉ vì keyword=false và không tự suy mọi robot là AI |
| 34 | ESG/hạ tầng, có một mục dịch vụ Cloud/AI | Giữ chờ; đối chiếu với các bài có ứng dụng cụ thể hơn |
| 36 | Chatbot hỗ trợ tài khoản Meta không có định danh sản phẩm | Giữ chờ endpoint; không tự đặt tên Meta AI |
| 43 | Hệ thống cảnh báo lũ/bản đồ không có tên hoặc kiểu thực thể rõ | Giữ chờ; không tự thêm Flood Hub hoặc coi dữ liệu là Software |
| 47 | Tài chính SpaceX, xAI chỉ được nhắc qua mối liên kết chung | Giữ chờ phạm vi; không đổi liên kết mơ hồ thành partners_with |
| 48, 49, 54, 56 | Quản trị nền tảng/thuật toán đề xuất, không nêu phương thức AI | Chốt một quy tắc chung cho cả nhóm, không quyết định theo bài riêng |
| 55 | Sinh trắc/liveness detection không nêu AI/ML | Giữ chờ ranh giới thị giác máy tính và xác minh danh tính |

Ngoài 13 ca chờ, nên đối chiếu **07, 30, 41**: AI ở phần phụ nhưng có ứng dụng cụ thể. Bài **30 (Apple Maps/Siri)** được đề xuất giữ dù keyword=false. Bài **13** có nội dung AI rõ nhưng thiếu cặp thực thể phù hợp. Những ca này kiểm xem rubric có đang nhầm miền, từ khóa và khả năng chứa quan hệ hay không.

Các ví dụ ngữ nghĩa cần giữ nguyên khi chuyển sang extraction: bài **08** phân biệt mua 49% cổ phần với mua lại, nhân sự cũ với hiện tại; **14** giới hạn chức CEO ở SEAO; **32** là kế hoạch ký kết; **35, 37** phân biệt giới thiệu/đặt trước với phát hành hoàn tất; **38** không tự đóng quan hệ đối tác vì có tranh chấp; **59** phân biệt VNG Limited và VNG.

Có **64 ví dụ quan hệ ứng viên** trong cả lô, gồm cả bài đề xuất loại, nhằm tách hai tiêu chí miền và quan hệ. Đây không phải kết quả trích xuất đầy đủ. Trong 24 bài đề xuất giữ, **12 bài hiện được minh họa chỉ bằng `works_at`/`is_CEO_of`**. Điều này cần lưu ý khi thiết kế pilot sau này, nhưng chưa chứng minh những bài đó không còn quan hệ khác hoặc KG thiếu quan hệ kỹ thuật.

## Ghi nhận có cấu trúc

### S46-CAL-AI-01 — GOVERNANCE — Ranh giới miền cần hiệu chuẩn

- **Affected files:** `config/corpus_scope.yaml`; `docs/audit/M1-S46-CALIBRATION-PREP-04/calibration_review_rubric_v1.md`; `ai_review_draft.jsonl` trong đợt này.
- **Expected:** Quyết định theo nội dung liên quan trực tiếp AI; trường hợp chưa rõ giữ chờ; không quyết định bằng keyword.
- **Actual / evidence:** 11 đề xuất `domain_relevant=null`; các số bài và đoạn căn cứ được liệt kê ở trên và trong bản review chi tiết.
- **Root cause vs hypothesis:** Đã xác nhận mô tả phạm vi hiện có không nêu cách áp dụng cho từng ca ranh giới này. Chưa kết luận rubric sai hoặc reviewer khác sẽ bất đồng.
- **Reproduction:** Đọc các dòng có `proposal.domain_relevant == null`, mở `body_file`, kiểm đoạn `[start:end]` và SHA-256.
- **Minimal remedy:** Người review trả lời từng ca bằng lý do; nếu cần làm rõ rubric, ghi phiên bản mới có ví dụ dương/âm, rồi rà lại toàn bộ bài bị ảnh hưởng. Chưa sửa scope/config/decision log.
- **Regression / remaining blockers:** Chưa có regression code vì chưa đổi hành vi. Khi rubric được duyệt, giữ các ca này làm ví dụ kiểm tra nhất quán; kết quả người review còn thiếu.

### S46-CAL-AI-02 — GOVERNANCE — Phân biệt lựa chọn bài và xác thực fact

- **Affected files:** `config/ontology.yaml`; `ai_review_draft.jsonl` (bài 36, 43 và các qualification ở quan hệ ứng viên).
- **Expected:** Chọn bài có thể chứa quan hệ không đồng nghĩa đủ căn cứ tạo FactVersion; không bịa endpoint, loại thực thể, event_stage hay ngày.
- **Actual / evidence:** Bài 36/43 có AI rõ nhưng endpoint/kiểu chưa giải quyết. Bài 42 nêu xuất xứ model bằng “của/từ”, chưa đủ để tự xác thực developed_by COMPLETED. Bài 32/35 có ngữ cảnh dự kiến.
- **Root cause vs hypothesis:** Mức cụ thể của văn bản nguồn là căn cứ đã thấy; chưa kết luận lỗi extractor vì chưa chạy extraction.
- **Reproduction:** Đối chiếu các đoạn trích và `qualification` với subject/object và quy tắc trạng thái của ontology 2.0.
- **Minimal remedy:** Giữ 36/43 chờ người quyết định; dùng các quan hệ còn lại làm ứng viên, không chèn vào fact store. Không bổ sung entity ngoài bài để đạt tiêu chí.
- **Regression / remaining blockers:** Sau này extraction cần kiểm trạng thái planned/former, scope CEO và endpoint; đợt này không sửa mã hay viết fixture để hợp thức hóa đề xuất AI.

## Quyết định công việc tiếp theo

1. **Dùng gói này làm bản review AI để đối chiếu, không nhập production.** Người dùng có thể trả lời theo số bài 01–60 hoặc điền bản sao của `human_review_blank.jsonl`. Không cần chọn lại 60 bài.
2. **Ưu tiên 13 ca chờ và 4 ca hiệu chuẩn 07/13/30/41**, sau đó xác nhận hoặc sửa những đề xuất còn lại. Nếu muốn đo đồng thuận độc lập, người review phải đọc và ghi nhận trước khi xem đáp án AI; nếu đã xem, ghi đúng đó là review có AI hỗ trợ. Không tạo reviewer B hoặc giờ công giả.
3. **Đối chiếu theo hai tiêu chí riêng** và từng tầng khi có lượt người review; lưu bất đồng/giải quyết trong tệp phiên bản mới. Không đặt ngưỡng đồng thuận sau khi xem kết quả để tuyên bố đạt.
4. **Chưa suy nhu cầu tăng dữ liệu từ lô này.** Sau khi chốt rubric, cần hoàn thành review theo phạm vi Stage 4.6, giải quyết 4 media đang chặn và phạm vi text-primary, bảo đảm artifact được lưu độc lập, rồi mới đánh giá nghiệm thu stage. Việc đo số thực thể/quan hệ, thiếu hụt theo quan hệ và nhu cầu bổ sung thuộc pilot/extraction tiếp theo theo hợp đồng của dự án.

Đợt này chỉ tạo hồ sơ mới trong thư mục audit hiện tại. Không sửa `src/`, config, decision log, batch/handoff lịch sử hoặc `PROGRESS.md`; không commit. Mức xác minh đạt là **đối chiếu vật lý body/đoạn trích cho bản AI review**, không phải production `EXECUTED / VERIFIED` của Stage 4.6.

Chưa kiểm chứng sự thật từng tin bằng nguồn bên ngoài, chưa chạy pytest/ruff vì không đổi mã, chưa có lượt human review. Khả năng có thiên lệch/lỗi ngữ nghĩa của AI vẫn cần người dùng đối chiếu; không coi việc hash đúng là chứng nhận nhãn đúng.
