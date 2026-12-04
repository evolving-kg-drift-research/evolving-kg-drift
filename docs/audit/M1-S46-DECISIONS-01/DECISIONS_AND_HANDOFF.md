# Quyết định và bàn giao Stage 4.6 — M1-S46-DECISIONS-01

Ngày 2026-12-04 (Asia/Bangkok). Gửi nhóm dự án, người review và các agent triển khai tiếp theo.

## Thẩm quyền, phạm vi và trạng thái

Codex chốt theo yêu cầu trực tiếp “Hãy chốt lại các vấn đề tôi nêu trên” và quyền quyết định người dùng đã giao trong hội thoại. Đây là quyết định theo ủy quyền, không phải chữ ký PI độc lập hoặc khẳng định PI đã tự lựa chọn từng phương án dưới đây. Các quyết định ngữ nghĩa được đăng ký append-only trong decision log; biên nhận ghi hash và bảo toàn prefix.

**Được phép triển khai sửa hợp đồng, công cụ review, rubric và chuẩn bị/preflight gói mới. Chưa cấp quyền chạy Stage 4.6 production, Stage 4.7 hoặc tăng thu thập.** Phạm vi thực thi kỹ thuật tiếp theo hoàn toàn offline. Không sửa protocol khoa học, sources.lock, nhãn/manifest/run lịch sử. Các cấu hình runtime mới chỉ có hiệu lực sau khi triển khai và kiểm chứng, không được coi quyết định này là baseline FROZEN mới.

Đã chạy lại `docs/audit/M1-S46-REVIEW-AUDIT-01/verify.py`: 4.957 body khớp hash, nhãn bàn giao trống; lô 60 giữ nguyên, 124 span AI khớp; hash các đầu vào/đầu ra AI khớp. Đây là xác minh vật lý artifact, không phải xác nhận nội dung nhãn AI đúng.

## D1 — S46-REV-02: bằng chứng cho bài bị loại

**Chốt giữ yêu cầu span cho mọi content review đã resolved.** Không nới `_validate_review` để nhận span rỗng/giả.

- `INCLUDE`: reviewer đọc toàn văn, ghi domain rationale, ít nhất một quan hệ ứng viên thuộc ontology và span hỗ trợ. Không đòi ứng viên đã là fact được xác thực.
- `OUTSIDE_DOMAIN`: đọc toàn văn; ghi lý do ngoài miền và ít nhất một span đại diện cho nội dung thực của bài. `ontology_relation_possible` vẫn là tiêu chí riêng: bài ngoài miền vẫn có thể chứa `works_at`; không ép thành false.
- `NO_RELEVANT_RELATION`: đọc toàn văn; `relation_ids=[]`, `ontology_relation_possible=false`, lý do đã kiểm mà không tìm thấy cặp/quan hệ phù hợp; ít nhất một span đại diện cho nội dung hoặc điểm thiếu endpoint. Span này giúp truy vết, **không tự chứng minh sự vắng mặt quan hệ trong toàn bài**.
- Chưa đủ căn cứ: lưu `PENDING` và `pending_reason`, không xuất thành nhãn resolved. Không dùng span giả hoặc ép nhãn để đạt pending=0.
- Loại theo ngày/phương thức là nhánh chính sách có provenance riêng; không tạo content review của người giả để thỏa validator. Media cần căn cứ DOM/raw hash; ngoài cửa sổ cần bằng chứng publication.

## D2 — S46-REV-04: phê duyệt text_primary_scope_v1

**Duyệt phương án text-primary trong đề xuất đã đọc, NEW_RUN_ONLY.** Nghiên cứu chính xử lý phần văn bản đủ để trích xuất/kiểm chứng quan hệ. Nội dung bắt buộc đọc ảnh, infographic hoặc video mới có bằng chứng cần thiết nằm ngoài phạm vi chính hiện tại.

- Không loại chỉ vì ít ký tự, nhiều ảnh, thiếu tiêu đề/sapo hoặc cờ `TITLE_SAPO_ONLY`. Bài ngắn đủ bằng chứng và longform có body hợp lệ vẫn được review.
- Quy tắc áp dụng thống nhất mọi membership; không viết ngoại lệ theo bốn ID.
- Chỉ ghi `EXCLUDE` / reason `EXCLUDED_NON_TEXT_PRIMARY_MEDIA` khi có chứng cứ đúng phiên bản HTML, DOM locator, raw hash và kết luận phương thức có căn cứ. HTML sai bài, thiếu vùng do lỗi parser hoặc chưa rõ phương thức vẫn pending.
- Bốn ca media hiện tại là ca kiểm chứng, chưa tự động được coi đã khép finding. Giữ đủ mẫu số **4.957 body / 5.147 membership** trong ledger, không xóa nguyên liệu.
- Phát hành policy v4 kế thừa hành vi publication v3 và thêm quy tắc modality; bump corpus scope, cập nhật đặc tả và baseline mới có đối soát. Giữ nguyên policy v1/v2/v3 và các run cũ.
- Ghi giới hạn trong báo cáo nghiên cứu: kết quả áp dụng cho nguồn tin văn bản; chưa đại diện toàn bộ nội dung đa phương thức. Không mở OCR hay pipeline đa phương thức trong đợt này.

## D3 — S46-REV-05: policy v3 và cơ chế phê duyệt

**Duyệt policy v3 hiện tại để chuẩn bị gói NEW_RUN_ONLY**, gắn hash `config/filter_policy_v3.yaml` và mã `src/kg_pipeline/stage_4_6.py` trong quyết định. Không hợp thức hóa hồi tố việc thực thi, không cấp execution approval.

- Giữ cửa sổ 2025-03-01 đến 2026-08-31 theo ngày công bố có căn cứ, múi giờ +07:00. Capture/acquisition không thay ngày công bố hoặc observation time.
- Giữ từ khóa ở vai trò chẩn đoán; thiếu/mâu thuẫn ngày hoặc ownership giữ pending. Chấp thuận nhánh parser v3 đã được thu hẹp: metadata kép đồng nhất, fallback JSON-LD giới hạn như mã được hash; không mở rộng sửa lỗi cú pháp tự do.
- Policy v3 không chứa modality mới; gói mục tiêu phải dùng v4 sau triển khai D2. Không sửa YAML v3 tại chỗ hoặc chỉ đổi tên version rồi tuyên bố hành vi v4 đã có.
- **Bỏ quyền tự tạo APPROVED của script prepare.** Script đọc quyết định đã đăng ký và kiểm nội dung/hash/scope; truyền một chuỗi `approved_by` đơn thuần chưa đủ chứng minh thẩm quyền. Thiếu căn cứ thì dừng trước mọi ghi log/baseline/run.
- Không sửa các dòng quyết định cũ. Không hỏi lại hai nguyên tắc người dùng đã chọn về ngày công bố và review theo nội dung.

## D4 — S46-REV-12: vai trò AI và độc lập của người review

**Giữ và đăng ký AI advisory, không dùng làm gold, reviewer A/B hoặc nhãn production.** Việc đăng ký diễn ra hiện tại, không ghi lùi ngày và không tuyên bố đã preregister trước bản AI.

- Bảo toàn `M1-S46-AI-CALIBRATION-REVIEW-01` cùng hash. Không tự chuyển 24/22/1/13 đề xuất thành quyết định corpus; không suy chất lượng AI từ hash đúng.
- Rubric v2 ghi ngoại lệ đúng phạm vi: cho phép hồ sơ tư vấn AI đã được yêu cầu; quyết định khoa học cuối vẫn do người thực hiện và ghi căn cứ. Không cấp quyền cho hosted LLM tự lọc toàn corpus hoặc tạo người review thứ hai.
- Mỗi lượt người review có `saw_ai_proposals_before_review` và mô tả phạm vi đã xem. Lượt của người dùng sau khi đã xem tóm tắt/đề xuất được ghi là AI-assisted theo phần đã tiếp xúc; không tuyên bố độc lập khi chưa có bằng chứng nhãn đã chốt trước đó.
- Muốn đo đồng thuận độc lập: cần người chưa xem đề xuất AI/nhãn của nhau, khóa từng lượt trước khi đối chiếu. Một người độc lập với AI chưa tự tạo thành hai người review độc lập để tính inter-human agreement.
- Chưa có người độc lập thì ghi NOT_MEASURED/INCOMPLETE; có thể làm human adjudication có AI hỗ trợ nhưng không dùng số đồng thuận đó chứng nhận AI đúng. Chưa có 60 nhãn người hoàn tất.
- Manifest handoff cũ phản ánh thời điểm phát hành; giữ nguyên. Tạo biên nhận mới ghi rằng AI advisory đã được tạo sau handoff và ghi lịch sử tiếp xúc khi thu thập review.

## D5 — S46-REV-01/03/06: schema, rubric và tiêu chí nghiệm thu

Chọn **một schema nguồn review có phiên bản**, dùng tên trường hợp đồng producer (`body_variant_id`, `body_text_sha256`, `reviewer_id`, `full_body_reviewed`, `domain_relevant`, `ontology_relation_possible`, `relation_ids`, `spans`), kèm metadata trạng thái, lý do, thời điểm, thời gian thực và tiếp xúc AI. Trạng thái nháp cho phép null; resolved chỉ nhận boolean và đủ trường bắt buộc. `body_hash_verified` là cờ thao tác kiểm, không thay thế digest.

Bước export kiểm ID/hash và reviewer provenance, xuất resolved vào `content_reviews.json`; mọi pending vào sổ riêng có cùng khóa/lý do. Không bỏ bài khỏi corpus đầu vào: producer vẫn tạo dòng pending cho bài chưa có review resolved. Tổng số nguồn review phải bằng resolved + pending; không tự điền nhãn từ AI. Nhãn cũ/ID cũ chỉ dùng sau ánh xạ đã kiểm hash.

Tiện ích span nhận body ID + quote từ bytes đã khóa; tự tính Unicode code point `[start,end)` và SHA-256 UTF-8, không normalize. Quote không có hoặc lặp phải báo lỗi và yêu cầu ngữ cảnh dài hơn; không tự lấy lần đầu. Phải có kiểm tiếng Việt, ký tự ngoài BMP, quote lặp, hash sai.

Rubric v2 trỏ lô **60 bài v3_02**, không chọn lại mẫu; ghi hàng đợi **4.952 body**, nêu ví dụ ca AI trực tiếp, AI incidental, quan hệ thiếu endpoint, planned/former và scope CEO. Các bài 07/13/30/41 và 13 ca chờ là ví dụ để hiệu chuẩn, không phải đáp án đã duyệt. Không sửa ontology hoặc nhãn để tăng tỷ lệ giữ.

**Chốt tiêu chí giai đoạn này là quy trình, không đặt ngưỡng kappa/accuracy mới:**

- 60/60 phiếu có kết quả review thật (resolved hoặc pending), ID/hash và provenance hợp lệ; 0 lỗi cấu trúc/span/hash trên resolved; pending được liệt kê đầy đủ.
- Chỉ ghi calibration sẵn sàng mở review chính khi các vướng mắc rubric đã được giải quyết có căn cứ; nếu còn ca chưa thể quyết định, giữ trạng thái chưa hoàn tất. Không buộc reviewer chọn nhãn để đạt tỷ lệ.
- Nếu có hai lượt độc lập, báo ma trận bất đồng theo hai tiêu chí và bốn tầng; chưa có thiết kế reliability riêng thì không dùng một ngưỡng số để chứng nhận. Không tự đặt ngưỡng sau khi xem kết quả.
- Giữ nguyên yêu cầu audit production accepted/rejected, `audit_per_stratum=20`, `pending==0` và các guard hiện có. 60 bài hiệu chuẩn không thay thế nhãn của toàn hàng đợi.

## Việc Codex/agent tiếp theo được thực hiện

| Thứ tự | Tệp/phạm vi | Kết quả phải giao |
|---|---|---|
| 1 | `config/schema.yaml` hoặc schema review riêng theo cấu trúc repo; `src/kg_pipeline/stage_4_6.py`; `scripts/` | Hợp đồng nguồn review, export resolved/pending và công cụ span; giữ validator production fail-closed. Trước khi thêm helper phải tìm khả năng tái sử dụng. |
| 2 | Rubric v2 trong thư mục audit mới; mẫu review mới | Ghi D1/D4/D5, trỏ đúng lô/ID/hash; bảo toàn mọi phiếu cũ. |
| 3 | `config/corpus_scope.yaml`, `config/filter_policy_v4.yaml`, `docs/data_pipeline_spec.md`, nhánh lọc modality trong `stage_4_6.py` | Triển khai D2 với provenance; bảo toàn v3/historical replay; không auto-exclude chỉ từ quality flag. |
| 4 | `scripts/prepare_stage46_package.py` và bundle builder phù hợp | Parent, bundle và acceptance ref được truyền/kiểm; bỏ hardcode `m1_s45_exec_01`; kiểm đủ đầu vào/quyết định trước mutation. |
| 5 | `tests/kg_pipeline/test_stage46_*.py` và test tiện ích liên quan | Kiểm resolved+pending, loại có evidence, không xuất AI thành human, Unicode/quote lặp, media có/thiếu chứng cứ, longform/bài ngắn không bị loại nhầm, parent/hash sai, giữ publication v3. |
| 6 | Gói run mới dưới workspace mới/phạm vi đã khóa | Run con của `m1_s45_parser_v3_01`; giữ `m1_s44_parser_v3_02` và mọi run cũ. Manifest khóa đủ producer commit/fingerprint, dirty state, config, input/Parquet hashes, script hash; không tự giả định sửa EOL là vô hại. |

Tên gợi ý gói chuẩn bị: `m1_s46_ready_04`; nếu đã tồn tại phải dùng ID mới, không ghi đè. Với phiên bản mới, đối chiếu đủ **5.147 membership / 4.957 body** và 60 ID/hash đã khóa; không đổi cụm, lineage, near-duplicate do các sửa Stage4.6. Kiểm lại năm ca publication mà audit chưa kiểm từ raw nếu chúng thuộc gói, không chỉ dựa quality flag cũ.

## Điều kiện dừng và trách nhiệm còn lại

- Đợt kỹ thuật kết thúc ở code/test + **technical preflight PASS** của gói mới, `tables/` Stage4.6 rỗng. Scientific readiness vẫn BLOCKED khi review/audit chưa hoàn tất. Không ghi execution approval.
- Người review chốt nội dung bằng chứng và metadata thật; agent không tạo reviewer identity, thời gian lao động hoặc lượt độc lập giả.
- Người phụ trách dữ liệu cung cấp đích sao lưu độc lập thực sự. Sao lưu cả hai run mới, ancestors/bundle/raw phụ thuộc và kiểm restore/hash. Một thư mục khác cùng ổ hoặc bản `/tmp` không tự là sao lưu độc lập. Chưa có đích thì báo thiếu sao lưu, tiếp tục được phần mã/test không phụ thuộc; không dừng mọi việc chỉ để hỏi lại.
- Commit theo đường dẫn sau test/lint và kiểm diff; không commit outputs/Parquet/raw lớn trái quy định, không cuốn thay đổi ngoài đợt. Quyết định này chưa thực hiện commit.
- Không đánh dấu finding RESOLVED chỉ vì đã chốt phương án. D1–D5 ở mức **DECIDED / REGISTERED**; mã/test/gói thực thi phải được báo riêng theo bốn tầng AGENTS.

Không xóa dòng trống decision log lịch sử để làm sạch; chỉ append dòng mới hợp lệ và giữ prefix byte. `BODY_EXTRACTED` cùng `MISSING_BODY_CONTENT` phải diễn giải theo phạm vi cờ/thiết kế; chưa coi là lỗi dữ liệu hoặc tự sửa raw chỉ từ tên cờ.
