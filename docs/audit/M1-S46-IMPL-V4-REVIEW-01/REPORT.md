# M1-S46-IMPL-V4-REVIEW-01 — Quyết định sau triển khai v4

Ngày 2026-12-04. Phạm vi: đọc mã, hồ sơ đợt IMPL-V4-01 và tái hiện fixture trực tiếp. Không chạy Stage4.6 production; không sửa mã ứng dụng, config, decision log hoặc bundle. Quyết định D1–D5 vẫn giữ nguyên.

**Kết luận: chưa nghiệm thu v4, chưa khóa `m1_s46_ready_04`. Cần sửa các lỗi dưới đây trước. Không chỉ loại caption để tăng số bài bị loại.** Báo cáo 37 tests pass chưa bao phủ các ca phản ví dụ này.

## S46-V4-R01 — HIGH — Kiểm phê duyệt nhận nhầm quyết định không duyệt

- **Affected:** `scripts/prepare_stage46_package.py:29-48`, `verify_registered_policy_decision`.
- **Expected:** Chỉ nhận action phê duyệt policy phù hợp, exact policy hash/rule/version/scope; quyết định phạm vi không thay phê duyệt bytes policy v4.
- **Actual/evidence:** Gọi helper với policy v4 thực tế trả `approve_config_baseline_inventory_lf_v4`. Bản ghi này có scope kết thúc bằng `text_primary_scope_v1 remain unapproved`, không duyệt policy v4.
- **Root cause confirmed:** Tìm substring trong toàn JSON; chỉ cần thấy modality rule và action chứa `approve`. Nhánh hash/rule còn không kiểm action. Chuỗi phủ định vẫn khớp.
- **Reproduction:** `python docs/audit/M1-S46-IMPL-V4-REVIEW-01/reproduce.py`, trường `v4_approval_matched_decision`.
- **Minimal fix:** Parse các trường có kiểu; chọn decision ID cụ thể, action cho phép và exact bindings (policy path/hash/rule version/scope). Từ chối thiếu, sai hash, từ chối/phủ định, baseline approval và scope-only approval. Không dùng so khớp chuỗi toàn record. Đối soát quyết định policy v3 theo schema hiện có; policy v4 cần đăng ký hash sau khi hoàn thiện, không tự ghi APPROVED.
- **Regression:** Ca quyết định baseline thực tế ở trên phải bị từ chối; đúng tên rule nhưng hash sai phải bị từ chối; đúng binding/action/scope mới được nhận.
- **Remaining/tier:** Đã tái hiện; chưa sửa. Chặn khóa gói. Không khẳng định đã có production sử dụng phê duyệt sai.

## S46-V4-R02 — HIGH — Ngưỡng độ dài loại nhầm bài có quan hệ

- **Affected:** `src/kg_pipeline/stage_4_6.py:289-302`, `modality_evidence`.
- **Expected:** Theo D2, bài ngắn có bằng chứng quan hệ vẫn được review; ảnh minh họa không biến bài thành non-text-primary.
- **Actual/evidence:** HTML canonical hợp lệ với `<p>OpenAI released GPT-4.</p><img src="cover.jpg">` trả `NON_TEXT_PRIMARY_MEDIA`. Văn bản có quan hệ cụ thể.
- **Root cause confirmed:** Chỉ xem `<p>` dài >=40 ký tự là substantive; kết hợp tổng text <250 và ít nhất một media để quyết định loại. Chưa kiểm nội dung/kiểu phương thức; cũng bỏ qua văn bản trong li/div/cấu trúc khác.
- **Reproduction:** Script trên, trường `short_text_with_relation`.
- **Minimal fix:** Độ dài/số media chỉ tạo ứng viên kiểm tra. Chỉ EXCLUDE khi có chứng cứ khẳng định phương thức và văn bản không đủ bằng chứng theo D2; chưa rõ thì pending. Không thay 40/250 bằng ngưỡng khác để khớp số mong muốn. Không gộp mọi ảnh/iframe thành bằng chứng nội dung chính là media.
- **Regression:** Tin ngắn có quan hệ + ảnh; tin có text trong li/div; bài ngắn không ảnh; infographic có provenance; gallery có caption mang quan hệ; longform đủ text. Không có mục tiêu phải loại đúng 4 hoặc 38 bài.
- **Remaining/tier:** Đã tái hiện; chưa đọc/đánh giá từng ca trong 38 membership thực tế. Con số 38 là chẩn đoán chưa nghiệm thu, không phải 38 bài đã xác nhận phải loại.

## S46-V4-R03 — HIGH — Modality chưa xác minh vẫn có thể INCLUDE

- **Affected:** `src/kg_pipeline/stage_4_6.py:354-377`, `build_filter_decisions`.
- **Expected:** Layout/ownership/phương thức chưa đủ căn cứ phải pending, không đi qua như đã xác minh text-primary.
- **Actual/evidence:** Fixture có publication hợp lệ, text trong `<section>` không khớp selector, review hợp lệ và quality_flags trống: modality trả `MODALITY_UNVERIFIED`, nhưng row trả `INCLUDE / ALL_CONDITIONS_SUPPORTED`.
- **Root cause confirmed:** Chỉ xử lý NON_TEXT_PRIMARY_MEDIA; không có nhánh giữ pending khi modality unverified.
- **Reproduction:** Script trên, trường `unknown_modality`; body text và raw text khớp trong fixture này.
- **Minimal fix:** Xử lý trạng thái modality tường minh trước nhánh INCLUDE đối với v4; unknown không tự đi tiếp. Nếu bằng chứng người review có thể giải quyết modality thì cần hợp đồng proof riêng và hash/locator, không suy từ domain=true.
- **Regression:** Unknown layout, canonical thiếu/sai, HTML không đủ và review valid vẫn pending. Giữ hành vi replay v3.
- **Remaining/tier:** Đã tái hiện; chưa sửa. Không khẳng định số ca thực tế bị ảnh hưởng trước đối soát toàn bundle.

## S46-V4-R04 — HIGH — Exporter chưa cưỡng chế hợp đồng provenance người review

- **Affected:** `src/kg_pipeline/review_tools.py`, `_is_ai_advisory_record` và `export_stage46_reviews`.
- **Expected:** Resolved có schema đúng, provenance người, rationale và khai báo tiếp xúc theo rubric; AI advisory không xuất thành review người.
- **Actual/evidence:** Fixture có `review_schema_version=WRONG_VERSION`, `reviewer_type=AI`, reviewer ID `OpenAI assistant`, metadata lồng `production_eligible=false` vẫn xuất 1 resolved. Fixture resolved không có rationale/schema/exposure cũng xuất được 1.
- **Root cause confirmed:** Schema version và metadata không được validate; chặn AI dựa vài trường cấp ngoài/prefix tên; exporter bỏ metadata khi tạo producer record.
- **Reproduction:** Script trên, các trường `ai_wrong_schema_export_count`, `missing_rationale_exposure_export_count`. Đây là bản ghi đối kháng đã ghép trường producer, không phải tuyên bố JSONL advisory nguyên bản tự chạy được qua CLI.
- **Minimal fix:** Validate source schema và mọi trường bắt buộc; provenance có kiểu rõ, từ chối khai báo AI ở cả envelope được hỗ trợ; reviewer identity phải có căn cứ đăng ký/chứng thực thực sự. Lưu source review/metadata nguyên vẹn và hash liên kết trong export manifest dù producer chỉ nhận trường tối thiểu. Không cho rằng thêm `reviewer_type=HUMAN` tự chứng minh có người thật.
- **Regression:** Schema sai, nested AI, rationale thiếu, exposure thiếu/sai kiểu, pending không lý do, provenance hợp lệ của human-assisted phải xử lý đúng; không giả nhãn độc lập.
- **Remaining/tier:** Đã tái hiện; chưa sửa; chưa có human review thật.

## Chỉ đạo cho đợt sửa tiếp theo

1. Sửa R01–R04 và thêm test tái hiện trước. Bỏ caption chỉ được triển khai như phân loại DOM có provenance: giữ lại text/locator của caption, không xóa chúng khỏi bằng chứng quan hệ và không coi caption mặc nhiên vô nghĩa.
2. Khóa tập rà offline gồm **toàn bộ 38 membership đang bị đề xuất loại + 3 bị chặn**, ánh xạ ra số body duy nhất; rà 100% tập này, không chỉ vài mẫu. Mỗi ca có raw/body hash, URL/canonical, selector, text/caption, lý do và trạng thái. Ca thiếu căn cứ giữ pending. Không đổi body/parser upstream hoặc chọn lại 60 bài.
3. Sau sửa, chẩn đoán toàn bộ 5.147 membership / 4.957 body để tìm mọi thay đổi ngoài 41 ca. Dùng các fixture đối chứng bảo vệ bài text ngắn, longform, caption có nghĩa. Không lấy tỷ lệ loại/pending mong muốn làm mục tiêu tối ưu.
4. Giữ bundle `inputs_s46_v3/document_bundle.json` hiện có; chưa cần dựng lại nếu raw/body/provenance không đổi. Đợt này chưa băm lại hoặc nối toàn bộ bundle với Parquet; không ghi VERIFIED cho nội dung bundle chỉ từ báo cáo cũ.
5. Đồng bộ đặc tả, version chính sách/hành vi và fingerprint mới; đăng ký exact hash policy v4/baseline sau đối soát. Giữ policy v3 và hồ sơ v4 thử nghiệm cũ có hash; thay đổi không được che bằng việc ghi đè báo cáo đã khóa.
6. Chạy tests Stage4.6 liên quan + lint; chỉ khi đạt mới chuẩn bị run mới trên `m1_s45_parser_v3_01`. Kiểm toàn bộ tham chiếu parent/bundle/acceptance trước mutation, không chỉ kiểm file tồn tại. Dừng ở technical preflight, không production.

Chưa chạy lại 37 tests hoặc lint toàn repo trong đợt audit này; chưa kiểm hết CLI/export ghi đè file, mọi nhánh chuẩn bị run, backup hoặc chất lượng nhãn. Không thay thế review của người bằng kết quả fixture. Không commit.
