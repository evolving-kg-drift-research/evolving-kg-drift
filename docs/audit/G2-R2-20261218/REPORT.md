# G2 · Sổ tay điều phối và phân xử 54 đơn vị

**Nội bộ · 18/12/2026 · G2-R2-20261218.** Chỉ chuyển từng tệp theo thứ tự dưới đây. Không gửi cả thư mục, sổ tay, lịch sử trò chuyện, kết quả người thứ nhất hoặc kho mã cho người chấm độc lập.

## 1. Rà soát trước khi giao

- [Hồ sơ người thứ nhất](../G2-OWNER-V1-20261216/REPORT.md) ghi nhận một bản nộp. Mẫu trống owner_v2 gồm 99 bài và 122 mục, có hiển thị dự đoán F. Gói R2 chỉ dùng mẫu trống và các ID đã khóa, không dùng bản nộp để chọn ca. Phiên bản v2 bổ sung căn cứ thời gian C/D và thông tin dự đoán F. Ghi nhận khác biệt thông tin này khi diễn giải bất đồng với v1.
- [Manifest riêng](../../../outputs/g2_annotation/G2-R2-20261218/manifest.json) lưu SHA-256 của mẫu, khóa lấy mẫu dạng tệp và JSON chuẩn hóa, mã tạo, từng ZIP và các tệp riêng. Chọn đúng cờ `dual_adjudication=true` của A 24, B-only 4, C 6, D 8, E 8, F 4. Đây là 54 đơn vị, số dòng bộ ba có thể lớn hơn. Không cộng mẫu chấm kép như dữ liệu mới.
- Mời người chưa tham gia chấm lần đầu, chưa xem nhãn hoặc phân tích lỗi. Ghi mã người chấm, xác nhận độc lập, phiên bản hướng dẫn, mã băm gói và giờ giao nhận có múi giờ. Nếu đã lộ nhãn, ghi phạm vi, dừng phần liên quan và xin quyết định về người thay thế. Không chọn lại mẫu.
- Mức mù khác nhau theo nhiệm vụ. A/B chỉ có toàn văn, mã thay thế và biểu mẫu. C/D phải thấy ứng viên. E phải thấy quyết định và lý do. F thấy trích đoạn nguồn, chưa thấy dự đoán. Tất cả đều ẩn nhãn R1. Thứ tự A/B được trộn xác định theo hash ID. Mã thay thế chỉ phục vụ bàn giao.

## 2. Giao và khóa theo lượt

1. **Gửi [01_R2_AB_28.zip](../../../outputs/g2_annotation/G2-R2-20261218/01_R2_AB_28.zip)**. Yêu cầu giải nén và mở `00_DOC_TRUOC.html`. Nhận hai CSV. Kiểm 28 mã duy nhất, không thừa thiếu. Đối chiếu mã qua [AB_PRIVATE.csv](../../../outputs/g2_annotation/G2-R2-20261218/AB_PRIVATE.csv) trên bản làm việc. Giữ nguyên bản nộp, không yêu cầu người chấm giải mã. Kiểm tra mỗi bài có bộ ba hoặc cờ bài âm, không đồng thời cả hai. Kiểm tra kiểu, chiều, ngày ISO hợp lệ, trích dẫn nguyên văn và trùng bộ ba. Ghi riêng trường hợp chỉ khớp sau chuẩn hóa khoảng trắng.
2. **Sau khi khóa A/B, gửi [02_R2_CDEF_26.zip](../../../outputs/g2_annotation/G2-R2-20261218/02_R2_CDEF_26.zip)**. Nhận bốn CSV. So sánh từng mã và mọi cột chỉ đọc với bản phát. C/D mỗi mục có bốn đánh giá riêng, chỉ thời gian nhận NA. E có một quyết định nhị phân. F có một nhãn nguồn. Ghi rõ lý do NA hoặc thiếu căn cứ. Khóa trước khi tiết lộ dự đoán.
3. **Sau khi khóa F, gửi riêng [03_F_AFTER_LOCK.csv](../../../outputs/g2_annotation/G2-R2-20261218/03_F_AFTER_LOCK.csv)** kèm lời nhắn dưới đây. Đây là bước đối chiếu bốn mã cũ, không bổ sung mẫu. Kiểm đáp án theo nhãn đã khóa. Nếu không nhất quán, lập ca phân xử và giữ cả hai giá trị.

> Đối chiếu từng item_id với copy_label đã nộp. Giữ nguyên nhãn gốc. Với dự đoán INDEPENDENT trong phiếu này, điền copy_classification_correct bằng 1 khi nhãn độc lập là INDEPENDENT, bằng 0 khi là COPIED hoặc MIXED. Trùng cùng URL trong một báo không phải lỗi sao chép liên báo. Nếu chưa xác định được nhãn, để trống và ghi lý do. Nộp lại phiếu CSV UTF-8 cùng mã người chấm và thời điểm.

Mỗi lần nhận lưu vào thư mục mới theo mã người chấm, lượt và phiên bản, ghi SHA-256 từng tệp gốc bằng `Get-FileHash -Algorithm SHA256`, thời gian, số dòng, lỗi định dạng và tình trạng khóa. Nếu thiếu mã hoặc sai cột, chỉ yêu cầu sửa kỹ thuật trước khi lộ nhãn, lưu cả hai phiên bản. Không gửi đáp án gợi ý. Ô trống và CHO_XU_LY là chờ xử lý, không thay bằng 0, NA hay đồng thuận. Chưa mở R1 để so sánh khi còn chấm độc lập.

## 3. Đo đồng thuận trước phân xử

Dùng bản sao [REGISTER_54.csv](../../../outputs/g2_annotation/G2-R2-20261218/REGISTER_54.csv) để theo dõi từng đơn vị. Điền r1_ref và r2_ref bằng mã băm tệp kèm dòng hoặc ID. C/D ghép theo fact_version_id và kiểm claim_id, E theo claim_id, F theo logical_fact_id. Kiểm cả item_id và pool, không ghép theo số dòng. Phân biệt đơn vị có nhiều bộ ba với một ca bất đồng về một trường.

- **A/B.** Giữ hai tập bộ ba độc lập trên từng bài. Theo [mã chấm hiện hành](../../../scripts/score_g2_owner_v1.py), đối chiếu thực thể theo ánh xạ có phiên bản, đúng chiều, chỉ chuẩn hóa thứ tự partners_with. Giữ chuỗi gốc và đánh dấu ánh xạ chưa chắc chắn. Tách giao, chỉ R1, chỉ R2, sai chiều, khác quan hệ, loại, thời gian và đoạn dẫn. Bài hai bên cùng trống báo riêng. Hai trích dẫn khác nhau có thể cùng đúng, vẫn lưu bất đồng về đoạn dẫn. Không sinh tập âm giả từ mọi cặp thực thể.
- **C/D.** Lập bảng chéo theo từng trường và pool. Temporal ghi riêng cả hai NA, một bên NA, số cặp có hai nhãn 0/1 và số còn thiếu. Không cộng cặp NA vào tỷ lệ khớp nhị phân.
- **E/F.** E tách theo loại quyết định. F lập bảng chéo ba nhãn, báo riêng đối chiếu đúng/sai vì hai nhãn khác nhau có thể cùng bị tính 0. Không coi hai cột F là hai quan sát độc lập.
- Báo mô tả số khớp trên số cặp đủ điều kiện cùng số chưa xử lý, không đặt ngưỡng mới. Lưu bảng trước phân xử riêng và giữ cả những ca không có bất đồng. Không suy rộng từ 54 đơn vị sang toàn corpus.

## 4. Phân xử bất đồng

Dùng bản sao [ADJUDICATION.csv](../../../outputs/g2_annotation/G2-R2-20261218/ADJUDICATION.csv). Quy ước theo dõi nội bộ dưới đây chỉ phục vụ truy nguyên.

1. Lập một case_id cho mỗi trường hoặc bộ ba bất đồng. Gắn r2_id, khóa bộ ba hoặc tên trường, nguyên văn hai giá trị và tham chiếu hai hồ sơ. Phân biệt bộ ba vắng trong bài đã hoàn tất với ô chưa chấm. Liệt kê mọi case_id trong sổ 54 mục.
2. Người phân xử xem văn bản gốc, vị trí đoạn dẫn, hash và quy tắc trước khi xem lý giải của hai bên. Nếu có thể, ẩn danh hai bên. Kiểm tra có ghép nhầm ID, phiên bản, chiều, mốc thời gian hoặc lỗi định dạng trước khi kết luận.
3. Mỗi bên nêu câu căn cứ và quy tắc áp dụng. Đối chiếu đúng trường. Ví dụ, một bài xác nhận quan hệ ở đoạn sau nhưng đoạn được đánh dấu chỉ nêu tên. Có thể giữ supported=1 và span_semantically_supports=0. Không ép các trường còn lại đồng nhất.
4. Người phân xử được chỉ định ghi evidence_ref, rule_ref, reason, final_value, adjudicator và decided_at có múi giờ. Chỉ đặt DECIDED khi đủ căn cứ. Nếu thiếu nguồn, quy tắc chưa được duyệt hoặc cùng văn bản có hai cách hiểu chưa giải quyết được, ghi OPEN và để trống giá trị cuối. Chuyển chủ dự án xử lý, không mặc định theo R1 hay theo dự đoán. Khi sửa, thêm dòng mới với supersedes trỏ về ca cũ.
5. Trong REGISTER, dùng AGREED cho đơn vị khớp đủ, OPEN khi còn trường tồn, ADJUDICATED khi đã giải quyết mọi ca. Chốt tổng ba nhóm bằng 54. Lưu riêng gold sau phân xử, bảng khác biệt và manifest liên kết hai bản gốc, chính sách, phiên bản ánh xạ, người duyệt và hash đầu ra. Giữ cờ đơn người chấm cho phần còn lại.

## 5. Giới hạn và kiểm tra

[Thiết kế chất lượng](../m1_acceptance_design_v3/quality.md) còn ở trạng thái đề xuất. Điểm R1 đã được xem. Trước kết luận chính thức cần quyết định có căn cứ độc lập về ngưỡng, mẫu xác nhận, độ phủ, mẫu số và xử lý NA. Không ghi lùi thời điểm khóa. Không dùng scorer một người để cấp chứng nhận cho R2. G2 vẫn chờ bản nộp, phân xử và phụ lục được duyệt.

Từ gốc repo, chạy `python -B docs/audit/G2-R2-20261218/verify.py outputs/g2_annotation/G2-R2-20261218`. Bộ kiểm tra dựng lại trong bộ nhớ, đối chiếu byte, CRC, liên kết, 28 toàn văn, các ID với mẫu cũ, ô trống và dấu hiệu lộ dự đoán. Muốn xuất bản sao, dùng `python -B docs/audit/G2-R2-20261218/build.py <thu_muc_moi>`. Không xuất đè thư mục đã có.

Gói đã tạo và kiểm tra cục bộ, chưa phát cho người chấm. Ruff đạt. Bộ pytest cho scorer cũ chưa chạy được do Windows Application Control chặn DLL _socket của Python 3.11 trong .venv. Kiểm tra gói độc lập không chứng nhận chất lượng nhãn.
