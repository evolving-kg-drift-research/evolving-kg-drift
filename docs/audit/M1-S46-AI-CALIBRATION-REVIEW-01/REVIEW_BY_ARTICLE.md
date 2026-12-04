# Review chi tiết 60 bài Stage 4.6 — AI advisory draft

Ngày 2026-12-04 (Asia/Bangkok). Đọc đúng 60 body của lô HANDOFF-V3-02, không chọn lại mẫu.

Đây là nhận xét của AI theo yêu cầu người dùng, chưa phải nhãn người review. Các đề xuất giữ/loại/chờ cần người quyết định. Quan hệ là ứng viên minh họa, chưa phải FactVersion hoặc cạnh KG. Các tên là mention trong bài, chưa có canonical entity ID; không đếm thành thực thể mới.

Đã đọc toàn bộ văn bản lưu: tiêu đề, sapo, thân bài, chú thích và phần cuối nếu có. Không dùng bài liên quan/khối góp ý làm bằng chứng claim. 124 đoạn trích đều khớp duy nhất; chỉ số là Unicode code point, bắt đầu từ 0, kết thúc loại trừ (không phải byte UTF-8 hay UTF-16). Hash đoạn trích lấy trên UTF-8, không chuẩn hóa xuống dòng.

Dùng corpus_scope v1.0.0 và ontology 2.0. Từ khóa không là quy tắc quyết định. Không tuyên bố review mù: metadata và tầng mẫu đã hiển thị trong quá trình làm việc. Hash khớp chứng minh đúng văn bản đã khóa, chưa chứng minh mọi nội dung báo là đúng.

Nếu muốn lượt người review độc lập, hãy đọc body gốc và điền human_review_blank.jsonl trước khi xem đề xuất dưới đây. Nếu đã xem, ghi saw_ai_proposals_before_review=true; đây là rà soát có AI hỗ trợ, không giả định độc lập.

## 01. Cuộc đua tạo cỗ máy quan trọng hàng đầu thế giới

**Chờ người review làm rõ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-03; keyword: True.

Body: `bodyvariant_cd6454e9eeea13ae7773243e5b145f9a`; SHA-256: `66f1613c5f9ad54915fcea08f9b7caa71c5107c4e60ecd416b3a67b3e30563b3`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/66/66f1613c5f9ad54915fcea08f9b7caa71c5107c4e60ecd416b3a67b3e30563b3.txt).

**Lý do:** Trọng tâm là máy quang khắc/bán dẫn đa dụng; AI chỉ là một ứng dụng của GPU ở mở bài. Chưa có ranh giới đã chốt giữa hạ tầng bán dẫn chung và sự kiện liên quan trực tiếp AI.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Jeff Koch` -> `works_at` -> `SemiAnalysis`. Căn cứ `A01-S01`. Ứng viên quan hệ nghề nghiệp, không tự chứng minh bài thuộc miền AI.

**Đoạn trích đối chiếu:**

- `A01-S01` - [start=1785, end=1841); SHA-256 `84176fe6d1e3007f0a783508dbcca66f4ab6382e4b1e0e7ed3988c35ad1e37e0`:
  > chuyên gia Jeff Koch của công ty nghiên cứu SemiAnalysis

- `A01-S02` - [start=192, end=312); SHA-256 `9c79c8265a99b188a5960c86e1e81d6ea1b4036a7d55db25f260f8df3d5a7c23`:
  > Hầu hết lĩnh vực liên quan đến chip xử lý cao cấp, từ CPU trong máy tính đến GPU để huấn luyện AI đều phụ thuộc vào ASML

**Lưu ý:** Có danh sách bài liên quan lặp ở cuối; không dùng làm căn cứ. Không suy developed_by với Person; không dùng suy luận OIST phát triển thay cho nhóm nghiên cứu.

**Cần xử lý:** `DOMAIN_BOUNDARY_GENERAL_SEMICONDUCTOR`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 02. Đối thủ của OpenAI ra AI tạo video 'nhất quán' đầu tiên

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-04; keyword: True.

Body: `bodyvariant_e388c0d415394d478c5be3dffe34a37f`; SHA-256: `30267ccdaecaa96ab159304f7f412dc127eeee2e69f74c9588d57c152d8e995e`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/30/30267ccdaecaa96ab159304f7f412dc127eeee2e69f74c9588d57c152d8e995e.txt).

**Lý do:** Bài trực tiếp mô tả phát hành và khả năng của mô hình AI Gen-4.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Gen-4` -> `released_by` -> `Runway`. Căn cứ `A02-S01`. Đoạn triển khai cho người dùng trả phí hỗ trợ trạng thái phát hành. Không suy succeeded_by/version_of chỉ từ thứ tự tên.

**Đoạn trích đối chiếu:**

- `A02-S01` - [start=1546, end=1601); SHA-256 `0d65d3a2285835a5de38dfd3a6457f0ee40102fc9c32ad70d13d1b19ca7fdfdf`:
  > Gen-4 được Runway giới thiệu sau một năm ra Gen-3 Alpha

- `A02-S02` - [start=946, end=1012); SHA-256 `e043450edc5ad503115bf3a2b31d6d68c8118b99b33c7fa2655717554f3e2506`:
  > Gen-4 hiện được triển khai cho người dùng trả phí và doanh nghiệp.

**Lưu ý:** Tuyên bố chất lượng/nhất quán là phát biểu nguồn, không phải nghiệm chứng độc lập.

## 03. Chiêu lừa qua tin nhắn 'mẹ ơi'

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-05; keyword: True.

Body: `bodyvariant_bad77db9859cf88a53f4afd60086d2fc`; SHA-256: `d15bf1d91516bd08594196d0032257d95b645c22b48f7501822a2f0c0622e6b4`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/d1/d15bf1d91516bd08594196d0032257d95b645c22b48f7501822a2f0c0622e6b4.txt).

**Lý do:** Có nội dung cụ thể về giả giọng AI và AI hỗ trợ lừa đảo, không chỉ một từ khóa.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Chris Ainsley` -> `works_at` -> `Santander`. Căn cứ `A03-S01`. Chức danh không phải CEO; chỉ works_at.
- `Steve Grobman` -> `works_at` -> `McAfee`. Căn cứ `A03-S02`. Không chuyển CTO thành is_CEO_of.

**Đoạn trích đối chiếu:**

- `A03-S01` - [start=808, end=889); SHA-256 `67f087fce6f09ba73fc84ca55ad8cfedf7f5b6a57638a5fa283da58c9c81f518`:
  > Chris Ainsley, Giám đốc phụ trách quản lý rủi ro gian lận của ngân hàng Santander

- `A03-S02` - [start=1696, end=1736); SHA-256 `feeef88b706afc021dad807cce6ddbe3cc9300cb3ee1bc72ae5728a069073446`:
  > Steve Grobman, Giám đốc công nghệ McAfee

- `A03-S03` - [start=911, end=986); SHA-256 `5ee1c435646d04457fbdc07aaf6798c05328ef93441f03fef2652a9af979dfe1`:
  > Công nghệ giả giọng AI được khai thác để tạo nội dung thoại WhatsApp và SMS

**Lưu ý:** Không suy integrated_into WhatsApp/SMS: tội phạm tạo nội dung rồi gửi không phải tích hợp sản phẩm.

## 04. CEO Salesforce: 'AI đang đảm nhiệm 30% công việc của công ty'

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-06; keyword: True.

Body: `bodyvariant_ef1a9de92c8a133694035fd5932b2db3`; SHA-256: `a1f3feae73c9bd90b15b86b986e262bf3ccd6721dc4ee232f08abe1d801d2543`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/a1/a1f3feae73c9bd90b15b86b986e262bf3ccd6721dc4ee232f08abe1d801d2543.txt).

**Lý do:** AI tác nhân và thay đổi lực lượng lao động là nội dung chính; có người/tổ chức và sản phẩm rõ tên.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Marc Benioff` -> `is_CEO_of` -> `Salesforce`. Căn cứ `A04-S01`. Chỉ chứng minh cách bài mô tả chức vụ, không tự đặt ngày bắt đầu nhiệm kỳ.
- `Agent Force` -> `developed_by` -> `Salesforce`. Căn cứ `A04-S02`. ONGOING theo câu; không tự đổi thành COMPLETED.

**Đoạn trích đối chiếu:**

- `A04-S01` - [start=62, end=94); SHA-256 `4132dcfd1ba626f8c754fbc877b9956dc4924178bf40b8ec97ecf7654f289387`:
  > Marc Benioff, CEO của Salesforce

- `A04-S02` - [start=1365, end=1403); SHA-256 `e81e5e34cc95463e21fce62602ec59375e9de7ab30cbbb20c979d37c892f4c0e`:
  > Salesforce đang phát triển Agent Force

- `A04-S03` - [start=1716, end=1767); SHA-256 `da65d2fc9017205428e72cce86a2be4562c333a49fd5d37ac1527a24d038b735`:
  > hiện đã có hơn 5.000 khách hàng sử dụng Agent Force

**Lưu ý:** Giữ cách viết Agent Force trong bài; chuẩn hóa thực thể ở bước sau. Các tỷ lệ do CEO công bố chưa được kiểm độc lập.

## 05. Robot hình người phản ánh tham vọng AI của Trung Quốc

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-07; keyword: True.

Body: `bodyvariant_db35bb11dafca98fa6693b4790cb82d0`; SHA-256: `31e60abf7785a266c6663771442d82c9720686ae66132f4755c2f3422c8c4057`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/31/31e60abf7785a266c6663771442d82c9720686ae66132f4755c2f3422c8c4057.txt).

**Lý do:** Nội dung trực tiếp về AI hiện thân, dữ liệu huấn luyện và mô hình điều khiển robot.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Zhang Miao` -> `is_CEO_of` -> `Casbot`. Căn cứ `A05-S01`. Không suy thời điểm bắt đầu nhiệm kỳ.
- `Wang Xingxing` -> `is_CEO_of` -> `Unitree Robotics`. Căn cứ `A05-S02`. Bài dẫn phát biểu hồi tháng 5; cần tách thời điểm sự kiện và publication.

**Đoạn trích đối chiếu:**

- `A05-S01` - [start=3664, end=3697); SHA-256 `8c9db022ebad29e8266962dedbfd457b82982f7fa7e8f884abc2a41342c41131`:
  > Zhang Miao, CEO Casbot ở Bắc Kinh

- `A05-S02` - [start=6707, end=6742); SHA-256 `520435a243eedbf1ab51de9aa07c645c1f1d172e54fb18e3c29bf17173af0f44`:
  > CEO Unitree Robotics, Wang Xingxing

- `A05-S03` - [start=5537, end=5620); SHA-256 `685c943519d1debbf5fab3a4a7ec1ff253f8b0a24cb65786b1c2139d6057afa5`:
  > công ty đã tích hợp DeepSeek, Qwen của Alibaba và Doubao của ByteDance vào sản phẩm

**Lưu ý:** Đoạn tích hợp không chỉ rõ mẫu robot đích; không tự tạo triple integrated_into tới MagicLab (Organization). Các con số thị trường là dự báo.

## 06. Liên Hợp Quốc thành lập hội đồng cố vấn về AI

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-08; keyword: True.

Body: `bodyvariant_97f5c84c9c3d0f0b4ce25e4eef29c724`; SHA-256: `e20d07c16154798db79b88a16a721f9b0a330e11d0d20e634d56e25d58808d97`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/e2/e20d07c16154798db79b88a16a721f9b0a330e11d0d20e634d56e25d58808d97.txt).

**Lý do:** Quản trị AI là chủ đề chính; có tổ chức và chức danh cá nhân cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Antonio Guterres` -> `works_at` -> `Liên Hợp Quốc`. Căn cứ `A06-S01`. LHQ cần ánh xạ alias có căn cứ; Tổng thư ký không phải CEO.

**Đoạn trích đối chiếu:**

- `A06-S01` - [start=659, end=691); SHA-256 `fb669203ebec2017730ba1fb7e077d0a86b25253c067b1b966c82d41aa0c4421`:
  > Tổng thư ký LHQ Antonio Guterres

- `A06-S02` - [start=501, end=563); SHA-256 `25e09d4db4962d27fd5f030f8103f9d084531ee911d49404b8eb613713504083`:
  > Hội đồng sẽ ban hành các đánh giá khoa học dựa trên bằng chứng

**Lưu ý:** Thành lập hội đồng và đối thoại dự kiến không phải developed_by/partners_with. Không tự gán đại sứ cho một Organization nếu chỉ nêu quốc gia.

## 07. Giải mã cơ chế hình thành sóng độc

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-09; keyword: True.

Body: `bodyvariant_c922d609cee538b4a22cfa850d4d5928`; SHA-256: `dc6a897e813d6f84a4c711f976a66bd49e3dc04b7175ac07fed20dd17e766a28`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/dc/dc6a897e813d6f84a4c711f976a66bd49e3dc04b7175ac07fed20dd17e766a28.txt).

**Lý do:** Phần cuối mô tả cụ thể sử dụng học máy để huấn luyện thuật toán dự đoán; liên quan AI có căn cứ dù phần lớn bài nói về vật lý.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Francesco Fedele` -> `works_at` -> `Viện Công nghệ Georgia`. Căn cứ `A07-S01`. Không suy mô hình của cá nhân thành developed_by tổ chức.

**Đoạn trích đối chiếu:**

- `A07-S01` - [start=920, end=1016); SHA-256 `fd09eef81f5f8971ce284b494206b2536a383413aa1c9352ce245c142e4204a8`:
  > Francesco Fedele, phó giáo sư ngành Kỹ thuật dân dụng và môi trường thuộc Viện Công nghệ Georgia

- `A07-S02` - [start=3015, end=3118); SHA-256 `b8fd041c94aa267b7ddef5d004a7314a666da6625930fecccd405210686161ca`:
  > Hiện nay, Fedele đang sử dụng học máy để rà soát dữ liệu sóng trong hàng thập kỷ, huấn luyện thuật toán

**Lưu ý:** Đây là ca cần đối chiếu mức độ liên quan AI ở phần phụ; đề xuất giữ vì có mô tả nghiên cứu AI cụ thể, không chỉ từ khóa.

## 08. Meta tiếp tục lôi kéo các nhà sáng lập startup AI

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-10; keyword: True.

Body: `bodyvariant_13a900f70d6b3866dfd28e49c4056477`; SHA-256: `9e5cbffca62f321fd4d876cfae827f6e990224af8b5c3a1175cf26d98ea71b56`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/9e/9e5cbffca62f321fd4d876cfae827f6e990224af8b5c3a1175cf26d98ea71b56.txt).

**Lý do:** Bài về nhân sự và đầu tư của các doanh nghiệp AI, có quan hệ trực tiếp.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Andrew Tulloch` -> `works_at` -> `Meta`. Căn cứ `A08-S01`. Chuyển việc được xác nhận trong bài; quan hệ cũ phải giữ lịch sử.
- `Meta` -> `invested_in` -> `Scale AI`. Căn cứ `A08-S02`. Chủ thể công ty nối về Meta ở câu trước; 49% không tự tương đương acquired_by.
- `Mark Zuckerberg` -> `is_CEO_of` -> `Meta`. Căn cứ `A08-S03`. Không tự gán ngày nhiệm kỳ.

**Đoạn trích đối chiếu:**

- `A08-S01` - [start=107, end=163); SHA-256 `a3db3be53bc929389db0d81c1537f48474645cc31bf5ee54f1b64b352f007edd`:
  > Andrew Tulloch đã rời công ty để quay về công ty cũ Meta

- `A08-S02` - [start=1240, end=1292); SHA-256 `6977664c955e820da4e6c12aecb373d637e6886c2b90f786b85c2d8b2e229da6`:
  > công ty chi 14,3 tỷ USD mua 49% cổ phần của Scale AI

- `A08-S03` - [start=923, end=948); SHA-256 `55cbf4b27263ad6cd72be0b5ffa17e2609b2cd1ff02644e7cd57fe8febe05775`:
  > Mark Zuckerberg, CEO Meta

- `A08-S04` - [start=989, end=1037); SHA-256 `c0985d24e4ae220f8a1fae1424a6e52e2fb24e1444d5eaac1ea04f1f1c0d9075`:
  > Dù thất bại, Zuckerberg cố gắng chiêu mộ Tulloch

**Lưu ý:** Đề nghị mua Thinking Machines Lab thất bại không phải acquisition; Nat Friedman là cựu CEO, gói lương có thông tin bị phủ nhận.

## 09. 'Vibe coding' trở thành Từ của năm 2025

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-11; keyword: True.

Body: `bodyvariant_2ea7bb1f4b835a97af629e2712a74a7d`; SHA-256: `7640aa6760d771cba979b3595709453c054d0ca7f760bc4812257c73401bbaa7`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/76/7640aa6760d771cba979b3595709453c054d0ca7f760bc4812257c73401bbaa7.txt).

**Lý do:** Giải thích phương thức lập trình bằng AI và tác động đến phát triển phần mềm.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Andrej Karpathy` -> `works_at` -> `Tesla`. Căn cứ `A09-S01`. HISTORICAL/FORMER, không phải quan hệ việc làm hiện tại.
- `Alex Beecroft` -> `works_at` -> `Collins`. Căn cứ `A09-S02`. Chọn works_at bảo thủ; chức danh CEO cần chuẩn hóa vai trò tại extraction.

**Đoạn trích đối chiếu:**

- `A09-S01` - [start=447, end=489); SHA-256 `fdc99592742e831ebd2655dac513e61ffb140980fcd3953a14130f37693196c9`:
  > Andrej Karpathy, cựu giám đốc AI tại Tesla

- `A09-S02` - [start=962, end=1003); SHA-256 `ad13285a798f9c558184d33a1bf262ddb37fe6d8a5794c91fe82e397ebc9d3dc`:
  > Alex Beecroft, Giám đốc điều hành Collins

- `A09-S03` - [start=211, end=265); SHA-256 `2ed3a02321c0f218d33f6b867dd191e1734febabd817bd68f5755df86640d985`:
  > vibe coding là việc sử dụng AI hỗ trợ viết mã máy tính

**Lưu ý:** Không xem vibe coding là Software có tên định danh; ảnh Google Gemini không tự chứng minh quan hệ phát triển.

## 10. 'Hỗ trợ Cần Thơ phát triển Trung tâm Đổi mới sáng tạo cấp vùng'

**Chờ người review làm rõ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-12; keyword: True.

Body: `bodyvariant_2664d6abf33f871d03d40f118835266a`; SHA-256: `3e21a80a57ae58704f4d8725778ad22309f59ac09cbcb32c3bdeff5b8e865f8d`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/3e/3e21a80a57ae58704f4d8725778ad22309f59ac09cbcb32c3bdeff5b8e865f8d.txt).

**Lý do:** Bài về chính sách đổi mới sáng tạo chung; AI xuất hiện trong danh sách phiên thảo luận và lĩnh vực trưng bày. Chưa đủ rõ mức liên quan trực tiếp theo phạm vi.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Phạm Đức Long` -> `works_at` -> `Bộ Khoa học và Công nghệ`. Căn cứ `A10-S01`. Tên Bộ được nêu trong các câu còn lại; không chuyển vai trò thành CEO.

**Đoạn trích đối chiếu:**

- `A10-S01` - [start=251, end=297); SHA-256 `6e443b4505da01dfb0bca211c2c24ef48333d17fdc53eb9d2d346c3cd6c56994`:
  > Thứ trưởng Khoa học và Công nghệ Phạm Đức Long

- `A10-S02` - [start=3345, end=3457); SHA-256 `06b79ad85068381519edb55db89095664264bc5eac5635b5c0aea54ec06e92c1`:
  > cùng các phiên thảo luận về trí tuệ nhân tạo (AI) và phát triển nguồn nhân lực khoa học công nghệ chất lượng cao

**Lưu ý:** Không gán partners_with giữa Bộ và địa danh Cần Thơ từ lời cam kết. Cần quyết định chung cho bài sự kiện nhiều chủ đề.

**Cần xử lý:** `DOMAIN_BOUNDARY_MIXED_TECH_EVENT`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 11. Mark Zuckerberg: Khó hình dung tương lai thiếu kính AI

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-01; keyword: True.

Body: `bodyvariant_018af6762ece7fcb72cf3e2f88a62424`; SHA-256: `c9adc87c46f3d771b0ac7e50e51b7b61ce62ec8cd64aa200084d3d47dcef3e1e`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/c9/c9adc87c46f3d771b0ac7e50e51b7b61ce62ec8cd64aa200084d3d47dcef3e1e.txt).

**Lý do:** Nội dung trực tiếp về sản phẩm kính tích hợp AI và hợp tác phát triển.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Mark Zuckerberg` -> `is_CEO_of` -> `Meta`. Căn cứ `A11-S01`. Vai trò được nêu trực tiếp.
- `Google` -> `partners_with` -> `Warby Parker`. Căn cứ `A11-S02`. Hợp tác được thuật lại; ra mắt sản phẩm vẫn là dự kiến.

**Đoạn trích đối chiếu:**

- `A11-S01` - [start=55, end=79); SHA-256 `5c75eaa7f50bc90083ea1ca2a974dd6e89ed92326fbf20746d4c926b2bbad6da`:
  > CEO Meta Mark Zuckerberg

- `A11-S02` - [start=1343, end=1473); SHA-256 `c2681b01abdc845a0d5585725ea9076251f5d2f1b4fa6008f7c8eaffccfb3d93`:
  > Google dự kiến ra mắt kính thông minh mới trong năm nay sau vụ hợp tác trị giá 150 triệu USD với thương hiệu kính mắt Warby Parker

**Lưu ý:** Không tạo released_by COMPLETED cho sản phẩm Google/Samsung/OpenAI đang dự kiến. Không suy acquired_by từ việc tách công ty con.

## 12. Sam Altman phản bác AI ngốn năng lượng

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-02; keyword: True.

Body: `bodyvariant_7ec2f8090a35e0db9475fec89f4578f4`; SHA-256: `93bd5a01d7d4b68b486191780094463b5f5d1babe00eeb7fcc05946ccce301b7`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/93/93bd5a01d7d4b68b486191780094463b5f5d1babe00eeb7fcc05946ccce301b7.txt).

**Lý do:** Tranh luận trực tiếp về huấn luyện/suy luận AI và năng lượng trung tâm dữ liệu.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Sam Altman` -> `is_CEO_of` -> `OpenAI`. Căn cứ `A12-S01`. Chức vụ trực tiếp; không định nghĩa valid_from từ ngày bài.

**Đoạn trích đối chiếu:**

- `A12-S01` - [start=39, end=85); SHA-256 `25caeec4689f24577afdfc2be9a29c712ea813fd4074e126d60c45f7cfbb0ff8`:
  > CEO OpenAI Sam Altman phản bác ý kiến cho rằng

- `A12-S02` - [start=88, end=131); SHA-256 `501dab302f26b5ea700e751d896cc047bbeb7ec5e9efbbff2c1f6f0918685bb4`:
  > các AI như ChatGPT tiêu thụ nhiều điện năng

**Lưu ý:** Phát biểu phản bác và ước tính năng lượng không phải kết quả đo được kiểm chứng; danh sách liên quan ở cuối không là evidence.

## 13. Đề xuất 84 công nghệ cao ưu tiên đầu tư phát triển

**Đề xuất loại: chưa thấy quan hệ phù hợp (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-03; keyword: True.

Body: `bodyvariant_63c45012c12c5dc66765f45796bca293`; SHA-256: `9e6b894e3de5736aa26c4fca0d4f7143021d35887970aea3e6ee8c11c16e268e`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/9e/9e6b894e3de5736aa26c4fca0d4f7143021d35887970aea3e6ee8c11c16e268e.txt).

**Lý do:** Chính sách nêu cụ thể AI, mô hình tiếng Việt, trợ lý ảo và chip AI; có liên quan trực tiếp dù nhiều lĩnh vực cùng xuất hiện.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A13-S01` - [start=3706, end=3854); SHA-256 `d34291e9842e361ec06709674719c209314b49cef8898eca0533e398d54e1d39`:
  > Các sản phẩm công nghệ chiến lược tiêu biểu được nhắc tới gồm mô hình ngôn ngữ lớn tiếng Việt, trợ lý ảo, robot di động tự hành, chip AI và chip IoT

- `A13-S02` - [start=3182, end=3235); SHA-256 `4b6258f8a7f510438e0aed65181b904dcba7c22c81f535c294f48b3b2a03873e`:
  > Robot VinMotion do doanh nghiệp trong nước phát triển

**Lưu ý:** Toàn văn không xác định tổ chức phát triển VinMotion; các danh mục/chính sách không thuộc 11 quan hệ. Đề xuất loại vì không tìm thấy quan hệ đủ endpoint, không phải vì thiếu từ khóa.

## 14. Chủ tịch Samsung SEAO: Thị trường TV cạnh tranh nhất từ trước đến nay

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-04; keyword: True.

Body: `bodyvariant_a4122458194ed21ca0a45c4416e11ba0`; SHA-256: `fdc08e4d415942a2243ed4d4a154bd7dc9e807b8ec59f157973747c024e473a5`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/fd/fdc08e4d415942a2243ed4d4a154bd7dc9e807b8ec59f157973747c024e473a5.txt).

**Lý do:** Nội dung AI trên TV, Vision AI Companion và các tính năng cụ thể chiếm phần lớn bài.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `CU Kim` -> `is_CEO_of` -> `Samsung Electronics khu vực Đông Nam Á và châu Đại Dương (SEAO)`. Căn cứ `A14-S01`. SCOPE=SEAO; tuyệt đối không nâng thành CEO toàn Samsung Electronics. Cần định danh đơn vị vùng.
- `AI Upscaling` -> `developed_by` -> `Samsung`. Căn cứ `A14-S02`. Ứng viên tính năng phần mềm, cần chốt granularity entity; không tự gán COMPLETED.

**Đoạn trích đối chiếu:**

- `A14-S01` - [start=257, end=346); SHA-256 `93e3541828e50f3ac7789c25f795a45056e1d2a2aa35f506de46ca0f48b9ac54`:
  > CU Kim, Chủ tịch kiêm CEO Samsung Electronics khu vực Đông Nam Á và châu Đại Dương (SEAO)

- `A14-S02` - [start=4995, end=5075); SHA-256 `0f378c292e45152db5d61a494ea83d4aabe8afc9fc6617a2b072d869c4ba15f0`:
  > Samsung phát triển nhiều tính năng như AI Upscaling nâng cấp chất lượng nội dung

- `A14-S03` - [start=3705, end=3764); SHA-256 `7c5ff15fc1b36cbf353888150f2a7680f2b356746045bad38c629d1e42fb8c6c`:
  > Toàn bộ sản phẩm 2026 sẽ tích hợp Vision AI Companion (VAC)

**Lưu ý:** Tích hợp phần đầu ở tương lai; phần cuối nói đều tích hợp nhưng chưa định danh model cụ thể. Không dùng để suy trạng thái từng TV. Có lỗi đánh máy Dordeaux/Bordeaux.

## 15. Siêu du thuyền của Mark Zuckerberg gây bất bình

**Chờ người review làm rõ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-05; keyword: True.

Body: `bodyvariant_ba9eb366de0990d5a7fc94095f6bbb41`; SHA-256: `b58801e2bbc4d123cfc307a01e1afe42fd1ef1ccc42acb953e062ad6390bf3b5`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/b5/b58801e2bbc4d123cfc307a01e1afe42fd1ef1ccc42acb953e062ad6390bf3b5.txt).

**Lý do:** Trọng tâm đời sống/du thuyền và phản ứng với sa thải; có chi tiết tái bố trí 7.000 nhân sự sang AI. Cần thống nhất liệu sự kiện đời tư gắn bối cảnh AI có thuộc miền trực tiếp.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Mark Zuckerberg` -> `is_CEO_of` -> `Meta`. Căn cứ `A15-S01`. Tên Zuckerberg được nêu câu trước; hedging về hiện diện trên tàu không phải về chức vụ.

**Đoạn trích đối chiếu:**

- `A15-S01` - [start=358, end=412); SHA-256 `03dff4c7a40a4c182b5039137fec3e911e87018cfa89c219be4ca0ebfc4c3d09`:
  > Tuy nhiên, CEO Meta được cho là không có mặt trên tàu.

- `A15-S02` - [start=573, end=643); SHA-256 `374561abed8abed82d6eebe8ec0eed58ce0f470b3b74cdc8208e38e0f7777d81`:
  > 7.000 nhân viên khác được điều chuyển sang các vị trí liên quan đến AI

**Lưu ý:** Không suy miền AI từ việc đối tượng là lãnh đạo Meta; không tự mở Product sang du thuyền để tăng số quan hệ.

**Cần xử lý:** `DOMAIN_BOUNDARY_AI_CONTEXT_PERSONAL_NEWS`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 16. Kỳ vọng của Trung Quốc về siêu đập thủy điện ở Tây Tạng

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-08; keyword: False.

Body: `bodyvariant_184f8e37dfd762ca91e56932462b8704`; SHA-256: `97d3e0b75d187e3e62e9c49ec311f2befecf8205f2b5a3ef114bc83c83f9f4b8`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/97/97d3e0b75d187e3e62e9c49ec311f2befecf8205f2b5a3ef114bc83c83f9f4b8.txt).

**Lý do:** Toàn văn về công trình thủy điện, địa chính trị và môi trường; không có ứng dụng hay nghiên cứu AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Mark Giordano` -> `works_at` -> `Đại học Georgetown`. Căn cứ `A16-S01`. Quan hệ có cấu trúc hợp lệ nhưng bài vẫn ngoài miền AI.

**Đoạn trích đối chiếu:**

- `A16-S01` - [start=2776, end=2828); SHA-256 `299b85972b1b15dcecd04ce86c5037fa53c34ec4f07f6221aade788eec30d834`:
  > Mark Giordano, giáo sư địa lý tại Đại học Georgetown

- `A16-S02` - [start=218, end=317); SHA-256 `8204eca6c862f025b45ef47e809462fc0e47fcdf915a55d630be707bc6939f2f`:
  > Trung Quốc tháng trước khởi công xây dựng dự án thủy điện khổng lồ tại vùng rìa cao nguyên Tây Tạng

**Lưu ý:** Không suy AI từ các chữ mô hình/kỹ thuật/thông minh.

## 17. Giá iPhone 17 tại Việt Nam xếp thứ bao nhiêu thế giới?

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-09; keyword: False.

Body: `bodyvariant_af989b9edb7217bfd233bfe6921eab9f`; SHA-256: `24be28cb97ec6e61f2a888ad9239b0b0d0b7f15d925c68c212f5eee79a8d6b16`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/24/24be28cb97ec6e61f2a888ad9239b0b0d0b7f15d925c68c212f5eee79a8d6b16.txt).

**Lý do:** Toàn văn so sánh giá và lịch bán điện thoại; không nói đến AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A17-S01` - [start=214, end=330); SHA-256 `8fef6ac9fbd15bde2ba63aee07c2f591da4aeb3e5d7e72042ea9dd70959ab4be`:
  > Giá iPhone 17 và iPhone Air chính hãng được trang Nukeni xếp hạng dựa trên thông tin công bố trên website của Apple.

**Lưu ý:** Có tên sản phẩm và hãng nhưng không gán released_by chỉ vì website bán hàng. Cửa hàng trực tuyến cần định danh/kiểu thực thể trước khi trích quan hệ; không cần mở quyết định đó để loại ngoài miền.

## 18. Robot hình người có thể chịu mọi điều kiện thời tiết

**Chờ người review làm rõ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-10; keyword: False.

Body: `bodyvariant_07631ea26e71227fdb37dc2cec498287`; SHA-256: `c87286ab98d2c06ecd9f8e0f30e939ccbe9ae2cae673eec152dd2f591636577f`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/c8/c87286ab98d2c06ecd9f8e0f30e939ccbe9ae2cae673eec152dd2f591636577f.txt).

**Lý do:** Mô tả nhận thức tự động, lập bản đồ và điều chỉnh chuyển động, nhưng không xác định AI/học máy; robot tự động không mặc nhiên là sản phẩm AI. Giữ chờ thay vì loại vì không có từ khóa.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `DR02` -> `released_by` -> `Deep Robotics`. Căn cứ `A18-S01`. Giới thiệu/ANNOUNCED; phân biệt sẵn sàng thương mại.

**Đoạn trích đối chiếu:**

- `A18-S01` - [start=348, end=447); SHA-256 `50f88be00f4b370905fde97904da03c8b263c1c1254e22d9b9d057735a7e126e`:
  > công ty công nghệ Deep Robotics có trụ sở ở Hàng Châu, Trung Quốc, giới thiệu robot hình người DR02

- `A18-S02` - [start=1443, end=1581); SHA-256 `08b8113ce15479aaef74bd85fea83e765bf02663a031bf0fdee14317ab79ee23`:
  > Hệ thống tích hợp này cho phép robot phát hiện chướng ngại vật, tạo ra bản đồ chi tiết và chủ động điều chỉnh cử động theo thời gian thực.

**Lưu ý:** 275 TOPS và cảm biến không tự chứng minh ML. Đây là ca âm từ khóa cần người rà phạm vi AI hiện thân.

**Cần xử lý:** `DOMAIN_BOUNDARY_AUTONOMOUS_ROBOT_WITHOUT_EXPLICIT_AI`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 19. Bệ phóng duy nhất của Nga cho phi hành gia bị hư hại

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-11; keyword: False.

Body: `bodyvariant_c3de65c8644736e7b391f47848805abe`; SHA-256: `878f773bc2baf9407c579481a4bf9dd7f1e75913036d8c9a3dfdc202b46debf4`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/87/878f773bc2baf9407c579481a4bf9dd7f1e75913036d8c9a3dfdc202b46debf4.txt).

**Lý do:** Bài về phóng tàu vũ trụ và hư hại hạ tầng, không có AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Chris Williams` -> `works_at` -> `NASA`. Căn cứ `A19-S01`. Ứng viên affiliation trong danh sách phi hành gia; ngoài miền.

**Đoạn trích đối chiếu:**

- `A19-S01` - [start=393, end=414); SHA-256 `df7f368ee0a76f045d8dd113704696a35be73675106be39e6e39070ca5f9b164`:
  > Chris Williams (NASA)

- `A19-S02` - [start=53, end=193); SHA-256 `a6d0116d89906312f0d878c713cf4599ec075a5dfc8fe6c843998972e71a1dae`:
  > Cơ quan vũ trụ Nga Roscosmos xác nhận vụ phóng tàu chở người lên Trạm Vũ trụ Quốc tế (ISS) hôm 27/11 thành công nhưng khiến bệ phóng hư hại.

**Lưu ý:** Phóng tên lửa không tương đương released_by trong ontology chỉ vì cùng từ 'launch'.

## 20. Các nhà mạng Việt Nam triển khai 5G đến đâu?

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-12; keyword: False.

Body: `bodyvariant_d149d922ef818122e909f906046c4eca`; SHA-256: `3231bcacb2067619dd53a65bd00c6b5f317f5525d6aaa0cefa25d2a7621a6348`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/32/3231bcacb2067619dd53a65bd00c6b5f317f5525d6aaa0cefa25d2a7621a6348.txt).

**Lý do:** Phủ sóng, cước, hạ tầng viễn thông và đô thị thông minh; không có ứng dụng AI cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Nguyễn Tuấn Huy` -> `works_at` -> `MobiFone`. Căn cứ `A20-S01`. Không phải CEO.

**Đoạn trích đối chiếu:**

- `A20-S01` - [start=722, end=765); SHA-256 `bf26ec681452a1abbe26a5d667ab7aac3f3401e4b6d959bfc46b8c50339dd6f9`:
  > Nguyễn Tuấn Huy, Phó ban Công nghệ MobiFone

- `A20-S02` - [start=1062, end=1134); SHA-256 `f2ef4a7f16eb04ab903d239755e2b9878b68824cb04ff55c3159cc30c43b37e3`:
  > lợi thế của 5G nằm ở độ trễ thấp và khả năng hỗ trợ số lượng lớn kết nối

**Lưu ý:** Không suy AI từ 'thông minh'. Cuối văn bản có khối Góp ý kiến tạo, không dùng làm evidence quan hệ.

## 21. Rà soát các sáng kiến trọng điểm trước thềm ADGSOM 6

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-01; keyword: False.

Body: `bodyvariant_bd7efb9150de4038df5f1b6acd9616ad`; SHA-256: `5ade72b23338be21a23b1400cfc352001f5c8184eaae86d0b6837089f8bb64ec`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/5a/5ade72b23338be21a23b1400cfc352001f5c8184eaae86d0b6837089f8bb64ec.txt).

**Lý do:** Hợp tác số/chính sách chung không nêu AI hoặc ứng dụng AI cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A21-S01` - [start=1236, end=1360); SHA-256 `b05a845001233a343a8a9ef176810b47cc45d1ee2402858b1c58cd6cfc2a8fa0`:
  > Phiên họp cũng trao đổi về các sáng kiến liên quan đến phát triển nguồn nhân lực số, chuẩn hóa kỹ năng cho các công nghệ mới

**Lưu ý:** Các quốc gia/hội nghị không tự trở thành cặp Organization partners_with. Không dùng related links/khối góp ý cuối bài.

## 22. Vùng nước trong xanh nhất thế giới

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-02; keyword: False.

Body: `bodyvariant_d1ea9aa320f35106006eb6d4eaa45a68`; SHA-256: `96325ee520b4823a98c30a373a4f1d0d75270dcdfedb54dfa4da15d97631ed66`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/96/96325ee520b4823a98c30a373a4f1d0d75270dcdfedb54dfa4da15d97631ed66.txt).

**Lý do:** Khoa học nước, sinh thái và du lịch; dữ liệu vệ tinh không được mô tả là AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Phil Novis` -> `works_at` -> `Landcare Research`. Căn cứ `A22-S01`. Ngoài miền dù có affiliation.

**Đoạn trích đối chiếu:**

- `A22-S01` - [start=2715, end=2807); SHA-256 `f3900d03dbd1828b4fd7cd6a6f6679e979443b8c1728786f353e5980ecd0c15c`:
  > Phil Novis, nhà khoa học cấp cao chuyên nghiên cứu tảo tại viện môi trường Landcare Research

- `A22-S02` - [start=35, end=103); SHA-256 `81ff5daa9f51d872a4e5edbcbf46235f4c1d5e9c26ec0b1f1179f31a7d69f2f5`:
  > Hồ Rotomairewhenua thường được coi là vùng nước ngọt trong xanh nhất

**Lưu ý:** Không coi mọi phân tích dữ liệu/vệ tinh là học máy.

## 23. Trung Quốc phát triển sợi carbon mỏng bằng 1/10 sợi tóc

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-03; keyword: False.

Body: `bodyvariant_a8baca44f20de5c25003bb8e6b0760c7`; SHA-256: `19ee2f076d2427dc3705532c22262c99e6552e0099bdb89ecf55349ecc7aec59`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/19/19ee2f076d2427dc3705532c22262c99e6552e0099bdb89ecf55349ecc7aec59.txt).

**Lý do:** Vật liệu carbon và hàng không vũ trụ là nội dung chính; robot chỉ là ứng dụng triển vọng, không có AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Chen Qiufei` -> `works_at` -> `Công ty Sợi Carbon Zhongfu Shenying`. Căn cứ `A23-S01`. Không suy quan hệ acquired_by từ 'thuộc'.

**Đoạn trích đối chiếu:**

- `A23-S01` - [start=1149, end=1269); SHA-256 `d00f5e7e159de5f1f6e0dffa6d97f423bd0d00bd1ede58c4153979160a2a6892`:
  > Chen Qiufei, trưởng bộ phận nghiên cứu và phát triển sợi carbon T1200 tại Công ty Sợi Carbon Zhongfu Shenying thuộc CNBM

- `A23-S02` - [start=992, end=1146); SHA-256 `ce2dfab9140268d5f9540ad5103149a4f903251bd388d5d63e48e72228e9b7e3`:
  > Nó có triển vọng ứng dụng rộng rãi trong những ngành công nghiệp chiến lược mới nổi như hàng không vũ trụ thương mại, kinh tế tầm thấp và robot hình người

**Lưu ý:** Không mở Product sang vật liệu hoặc gán succeeded_by từ tên T1100/T1200 để giữ bài.

## 24. Gần 40 nhà khoa học thảo luận về quang tử ASEAN

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-04; keyword: False.

Body: `bodyvariant_de679d17bbe408ca31e8974b25d2c27c`; SHA-256: `8ee723045cf5227b52fd0f41a73162b55720176e98a7bc78af8d60556978f63d`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/8e/8ee723045cf5227b52fd0f41a73162b55720176e98a7bc78af8d60556978f63d.txt).

**Lý do:** Quang tử học, vật liệu và hợp tác học thuật; toàn văn không chỉ ra AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `ICISE` -> `partners_with` -> `École Centrale de Lyon`. Căn cứ `A24-S01`. Ứng viên hợp tác tổ chức hội thảo, scope theo sự kiện; không suy hợp tác dài hạn.

**Đoạn trích đối chiếu:**

- `A24-S01` - [start=273, end=372); SHA-256 `cfb711e0c91e3d55e938f5a9364a348253b8c044c3ef09f23ae37cf0b6e04ef8`:
  > Trung tâm Quốc tế Khoa học và Giáo dục liên ngành (ICISE) phối hợp với École Centrale de Lyon (ECL)

- `A24-S02` - [start=1917, end=1999); SHA-256 `c6a577e256157a2dce0a4d7af09975f17cb6120a3b7aef0c873c5b12acb91be2`:
  > các chủ đề như quang tử nano, quang tử topo, quang học lượng tử, quang tử tích hợp

**Lưu ý:** Địa danh/tên trường cần mapping riêng; không lấy lĩnh vực lượng tử làm chứng cứ AI.

## 25. 'Bốn cùng' của doanh nghiệp để kết quả nghiên cứu ra khỏi phòng thí nghiệm

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-05; keyword: False.

Body: `bodyvariant_7d181af536cf5051c3ba8c1f00c86f48`; SHA-256: `3dd1b3fdd32ed4e6d4a2c86a3653a76721597239be5c0d182f9de1ba2c3718bf`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/3d/3dd1b3fdd32ed4e6d4a2c86a3653a76721597239be5c0d182f9de1ba2c3718bf.txt).

**Lý do:** Chuyển giao công nghệ và sở hữu trí tuệ chung; không nêu ứng dụng AI cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Trần Hồng Thái` -> `works_at` -> `Viện Hàn lâm Khoa học và Công nghệ Việt Nam`. Căn cứ `A25-S01`. Chủ tịch không tự đồng nghĩa CEO.

**Đoạn trích đối chiếu:**

- `A25-S01` - [start=382, end=450); SHA-256 `1cf9eba25293648996f057441529a7680c9c1629419be0140f5a20a5108ed220`:
  > Trần Hồng Thái, Chủ tịch Viện Hàn lâm Khoa học và Công nghệ Việt Nam

- `A25-S02` - [start=1431, end=1544); SHA-256 `5da0590e31ab79bc188e958e882785bce059662e062883c4dc08d1abe39bb9c0`:
  > Viện hiện sở hữu nhiều công nghệ tiềm năng trong các lĩnh vực như nông nghiệp, thủy sản, môi trường, vật liệu mới

**Lưu ý:** Lời kêu gọi doanh nghiệp cùng đầu tư chưa chứng minh invested_in hay partners_with với tổ chức cụ thể.

## 26. Điều khiển quạt trần lỗi, vô hiệu hóa hàng loạt smartkey

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-06; keyword: False.

Body: `bodyvariant_75f7a205a2f94b14af657271b3928aab`; SHA-256: `fc42b1cf1bf8f755ee2427138544a8a48ada689bff215ec17faf02a36a7ff336`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/fc/fc42b1cf1bf8f755ee2427138544a8a48ada689bff215ec17faf02a36a7ff336.txt).

**Lý do:** Nhiễu sóng vô tuyến và thiết bị khóa, không có AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A26-S01` - [start=735, end=803); SHA-256 `39570608116d244ff51d11e915bbf112e625ebb8acef4168bf3d3f813601875d`:
  > Thiết bị này bị lỗi, phát tín hiệu liên tục trên tần số 433,918 MHz.

**Lưu ý:** 'Khóa thông minh' không là AI. Phối hợp hai bộ phận nội bộ không tự tạo quan hệ đối tác giữa hai tổ chức độc lập; không có tên nhà sản xuất thiết bị.

## 27. Ra mắt mạng lưới kết nối chuyên gia toàn cầu tư vấn chính sách Việt Nam

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-07; keyword: False.

Body: `bodyvariant_5cc0ba8d098d88b6ba4ac7bb1c1685a5`; SHA-256: `ce3bd8e1863c933e8139a3437cd3e434c36bdd63319010ea7f2144e5c3a5e0f9`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ce/ce3bd8e1863c933e8139a3437cd3e434c36bdd63319010ea7f2144e5c3a5e0f9.txt).

**Lý do:** Mạng lưới chính sách, tài chính và blockchain; không có nội dung AI cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `AVSE Global` -> `partners_with` -> `GOE Alliance`. Căn cứ `A27-S01`. Ứng viên hợp tác theo sự kiện VIPL; ba bên không mặc nhiên tạo mọi quan hệ ngoài sự kiện.

**Đoạn trích đối chiếu:**

- `A27-S01` - [start=295, end=435); SHA-256 `d47f3b11230b4945cc0534b3a8126aaed80bc21e45c56637174f669db48fc533`:
  > được AVSE Global, Liên minh Kinh tế On-Chain Toàn cầu (GOE Alliance) và Viện Tony Blair vì Sự thay đổi toàn cầu (TBI) tuyên bố đồng sáng lập

- `A27-S02` - [start=1439, end=1598); SHA-256 `bfcc8f3d8b5a7b855f5106e838f9f5eb607a36705c8d555cf08361396726de22`:
  > Ba lĩnh vực ưu tiên của VIPL gồm thể chế tài chính và thị trường vốn; kinh tế số, tài sản mới và đổi mới sáng tạo; hội nhập và các chuẩn mực tài chính quốc tế.

**Lưu ý:** VIPL là mạng lưới/tổ chức, không phải Software released_by chỉ vì 'ra mắt'. Google APAC là nơi tổ chức mùa trước, không phải bằng chứng đối tác năm nay.

## 28. Vụ nổ bom nguyên tử Hiroshima tạo ra hợp kim chưa từng có

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2026-08; keyword: False.

Body: `bodyvariant_a1b8fa34ff8b1d443dbafc71825e6865`; SHA-256: `7def314fd286bc3ac1e0f7522e6f5949b592170cec0d1eb1686333205c4ea230`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/7d/7def314fd286bc3ac1e0f7522e6f5949b592170cec0d1eb1686333205c4ea230.txt).

**Lý do:** Nghiên cứu vật liệu/địa chất và lịch sử hạt nhân, không có AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Luca Bindi` -> `works_at` -> `Đại học Florence`. Căn cứ `A28-S01`. Affiliation ngoài miền AI.

**Đoạn trích đối chiếu:**

- `A28-S01` - [start=360, end=405); SHA-256 `10a9b23883a012408dc3a6e9c6f0234c31b76104c04eeaaaa601f38cbc7f9bfd`:
  > Luca Bindi, nhà địa chất tại Đại học Florence

- `A28-S02` - [start=1064, end=1178); SHA-256 `715e36192d56e161a3af2629b90700c51f469881d9596fbb481517b04c16f8c8`:
  > Nhóm nghiên cứu tách nó ra và dùng phương pháp nhiễu xạ tia X đơn tinh thể để nhận diện hợp kim đa thành phần mới.

**Lưu ý:** Không suy AI từ phân tích hóa học và không coi vụ nổ là tổ chức phát triển sản phẩm.

## 29. Apple phát triển đồng hồ màn hình gập

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-03; keyword: False.

Body: `bodyvariant_b380aad3f7fff0d241b7867cc5debb90`; SHA-256: `5dc29c72f13ffebf8dbc6f6e0fd2986170ba577bc3905a9afb55b85b37cc044c`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/5d/5dc29c72f13ffebf8dbc6f6e0fd2986170ba577bc3905a9afb55b85b37cc044c.txt).

**Lý do:** Bằng sáng chế cơ khí/màn hình đồng hồ; không mô tả AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Apple Watch màn hình gập` -> `developed_by` -> `Apple`. Căn cứ `A29-S01`. Ứng viên giai đoạn ý tưởng/patent; không chứng minh sản phẩm đã hoàn thành hay ra mắt.

**Đoạn trích đối chiếu:**

- `A29-S01` - [start=38, end=105); SHA-256 `10c39fac0d7174a302f9ae027ef243e083230c66187821591bdefae1f8b750c4`:
  > Apple nộp đơn xin cấp bằng sáng chế cho mẫu đồng hồ có màn hình gập

- `A29-S02` - [start=1308, end=1390); SHA-256 `cede1a0364528e9c04566a56d6fa489ae912d917b846101cdaef52b437ac1987`:
  > Nếu sản phẩm ra mắt, nó có thể trở thành mẫu Apple Watch đắt nhất từ trước đến nay

**Lưu ý:** Giữ dự kiến/tin đồn riêng, không suy released_by COMPLETED hoặc version_of chỉ từ tên.

## 30. Apple Maps hỗ trợ đầy đủ tính năng chỉ đường ở Việt Nam

**Đề xuất giữ (AI draft).** Nguồn: vnexpress_sohoa; Tháng hiệu chuẩn: 2025-04; keyword: False.

Body: `bodyvariant_f371e4a7f48fc31e636d5eeb309fd0e4`; SHA-256: `00f2b2571bb8b88775f2b300f224e847b2aaa39e059e553064da4cccb8456e69`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/00/00f2b2571bb8b88775f2b300f224e847b2aaa39e059e553064da4cccb8456e69.txt).

**Lý do:** Có mô tả chức năng trợ lý Siri nhận lệnh giọng nói/tìm địa điểm và đánh giá lỗi nhận diện, là liên quan AI trong nội dung dù không có từ khóa AI.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Apple Maps` -> `integrated_into` -> `CarPlay`. Căn cứ `A30-S01`. Chú thích ảnh được củng cố bằng mở bài và trải nghiệm kết nối; không gán CarPlay cho Organization.

**Đoạn trích đối chiếu:**

- `A30-S01` - [start=516, end=564); SHA-256 `3dae34050377780552cc3d63467ac91db364dd29d5c4a5ea0be41ca57a27b833`:
  > Giao diện chỉ đường của Apple Maps trên CarPlay.

- `A30-S02` - [start=1070, end=1195); SHA-256 `33169078470aa06fc07793e7b9d360c33ef983a872c67feecdf45ed08fd7a0c3`:
  > Phần mềm của Apple cũng hỗ trợ ra lệnh bằng giọng nói để tìm kiếm địa điểm cần đến, có thể kích hoạt bằng câu lệnh "Hey Siri"

- `A30-S03` - [start=1400, end=1480); SHA-256 `c78d071a28308b7088779c9d37ae4174e3ddd0f57d3b077eb0efffa48c7a1ef8`:
  > hệ thống nhận diện câu lệnh gọi một số tên đường chưa chính xác bằng Google Maps

**Lưu ý:** Ca âm từ khóa quan trọng để người review đối chiếu; nếu rubric giới hạn phải gọi tên AI/ML thì cần thảo luận chung, không loại tự động. Ngày thêm chức năng không là ngày phát hành toàn Apple Maps.

## 31. Lỗ hổng nào của tổ chức, doanh nghiệp mà tin tặc nhắm tới trong năm 2026?

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-01; keyword: True.

Body: `bodyvariant_328cf1310fb73e62737c922b3be5e6da`; SHA-256: `9daa6c9deb7d2a7c49f8249ed8ea3ff619861193e4b8c1e9ff20694643897365`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/9d/9daa6c9deb7d2a7c49f8249ed8ea3ff619861193e4b8c1e9ff20694643897365.txt).

**Lý do:** Nêu cụ thể AI tạo công cụ rà quét, khai thác lỗ hổng và biến thể mã độc; có affiliation rõ.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Vũ Ngọc Sơn` -> `works_at` -> `Hiệp hội An ninh mạng quốc gia`. Căn cứ `A31-S01`. Chức danh không phải CEO.

**Đoạn trích đối chiếu:**

- `A31-S01` - [start=1176, end=1245); SHA-256 `fd0e85e529c8d81ac9145c314b2210857b24f3804d83a4dc43b94e670edadb5f`:
  > Ông Vũ Ngọc Sơn, Trưởng Ban Công nghệ, Hiệp hội An ninh mạng quốc gia

- `A31-S02` - [start=976, end=1070); SHA-256 `d42eea56ceb01ebe0594cb4d3f934b566bc2b20f2d0fd773da7c893df33462c3`:
  > Tin tặc có thể sử dụng AI để nhanh chóng tạo ra các công cụ tự động rà quét, khai thác lỗ hổng

**Lưu ý:** Các nguy cơ 2026 là dự báo; không chuyển thành quan hệ tích hợp sản phẩm hay số sự kiện đã diễn ra.

## 32. Viettel sắp công bố về tương lai công nghệ tại Hội nghị Di động Thế giới 2026

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-02; keyword: True.

Body: `bodyvariant_e6be2b6aca872f6625e6b45243e15c19`; SHA-256: `b45cdde6b7890ca7c1c8377afec1550a988b6ccfc0a5035cc340f2635436ddb4`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/b4/b45cdde6b7890ca7c1c8377afec1550a988b6ccfc0a5035cc340f2635436ddb4.txt).

**Lý do:** Có kế hoạch hợp tác AI cụ thể giữa các tổ chức được gọi tên.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Viettel` -> `partners_with` -> `Qualcomm`. Căn cứ `A32-S01`. PLANNED/HEDGED; không chấp nhận như hợp tác đã ký. Các bên khác cũng là ứng viên, không tạo clique đối tác.

**Đoạn trích đối chiếu:**

- `A32-S01` - [start=3220, end=3311); SHA-256 `42dd2cdc207f84d6282d9a96361fdc9a5d25fd86816fe1bfaa6fffc586514e1c`:
  > Viettel dự kiến có các ký kết với Qualcomm, Intel, AMD về các công nghệ 5G Advanced, 6G, AI

- `A32-S02` - [start=704, end=803); SHA-256 `cb99f4faa23137fca4c8161fa576e350d972d5a947c9eb05c050aac68130aeef`:
  > Sự kiện năm nay có chủ đề "The IQ Era", tập trung vào trí tuệ nhân tạo, dữ liệu và hạ tầng kết nối.

**Lưu ý:** Stage4.6 chọn khả năng chứa quan hệ; chưa xét đủ bằng chứng/assertion cho fact. Gian hàng/zone không tự là Product developed_by.

## 33. Mỹ truy tố 3 người tuồn chip AI Nvidia hàng tỉ USD cho Trung Quốc

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-03; keyword: True.

Body: `bodyvariant_92a42f170d89850a997ae1ef1c9f5a34`; SHA-256: `42fc7b21da5e3e7777a368897eddcb4a207f6fc5e9f79e4d714c86982672a1be`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/42/42fc7b21da5e3e7777a368897eddcb4a207f6fc5e9f79e4d714c86982672a1be.txt).

**Lý do:** Kiểm soát xuất khẩu chip AI là chủ đề chính; có nhân sự và doanh nghiệp cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Liêu Dịch Hiền` -> `works_at` -> `Super Micro Computer`. Căn cứ `A33-S01`. Đoạn sau xác nhận chức Phó chủ tịch; chỉ gán works_at cho nhân sự phù hợp, không tự biến nhà thầu Tôn Đình Vĩ thành nhân viên.

**Đoạn trích đối chiếu:**

- `A33-S01` - [start=417, end=612); SHA-256 `e5a75b81aa18fd853e4316b00219cd7959ac1533f12b1db8d0f7a002de7777b3`:
  > Những người bị truy tố gồm Liêu Dịch Hiền (71 tuổi, sống tại Thung lũng Silicon, Mỹ), Trương Duệ Tăng (53 tuổi, ở Đài Loan) và Tôn Đình Vĩ (44 tuổi, ở Đài Loan) thuộc Công ty Super Micro Computer

- `A33-S02` - [start=277, end=345); SHA-256 `73ff2426ebeb4c21ab1d732174598c7748fdf5b14c844d76f2a135830355e62a`:
  > máy chủ chứa bộ xử lý đồ họa (GPU) xử lý AI hiệu năng cao của Nvidia

**Lưu ý:** Truy tố/cáo buộc không phải kết luận phạm tội. Chip Nvidia không có model cụ thể; không suy developed_by mọi chip được nhắc.

## 34. Viettel giành hai giải thưởng quốc tế về phát triển bền vững

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-04; keyword: True.

Body: `bodyvariant_7e466c6d717224a3ddf0ef7014f7461a`; SHA-256: `80fba58c89dfd9a2323fb400919a1c8de426215719d327a1ca106ef88784479e`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/80/80fba58c89dfd9a2323fb400919a1c8de426215719d327a1ca106ef88784479e.txt).

**Lý do:** Chủ đề ESG và Internet trường học; AI chỉ nằm trong một mục dịch vụ ở phần phụ. Cần đối chiếu ranh giới hạ tầng chung với dịch vụ AI.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Viettel` -> `partners_with` -> `Bộ Giáo dục và Đào tạo`. Căn cứ `A34-S01`. Hợp tác dự án Internet Trường học có căn cứ; chưa phải hợp tác AI.

**Đoạn trích đối chiếu:**

- `A34-S01` - [start=1480, end=1551); SHA-256 `2fe019b4f69d4b3a902dda7d79373899040cad4b2e93a9c980c163996edb8e45`:
  > được Viettel phối hợp với Bộ Giáo dục và Đào tạo triển khai từ năm 2008

- `A34-S02` - [start=3895, end=3975); SHA-256 `347ed842e7613a4fc79ec517ff50a1a8244285127d5a8909b5a2397f1ac6efee`:
  > triển khai "bình dân hóa" dịch vụ Cloud, AI để hỗ trợ doanh nghiệp chuyển đổi số

**Lưu ý:** Không gán AI cho toàn bộ trung tâm dữ liệu; nhận giải không thuộc 11 quan hệ.

**Cần xử lý:** `DOMAIN_BOUNDARY_ESG_GENERIC_AI_SERVICE`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 35. Google ra mắt Android 17: AI Gemini tự đặt xe, lọc tin nhắn, chống nghiện lướt mạng xã hội

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-05; keyword: True.

Body: `bodyvariant_9d7de47ba98990b5cf5202ce09045228`; SHA-256: `caafe46c10de2c8a549133b002aa26840762d8ac7fa1f0adb63c40ad18e46bca`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ca/caafe46c10de2c8a549133b002aa26840762d8ac7fa1f0adb63c40ad18e46bca.txt).

**Lý do:** Mô tả chi tiết tác nhân Gemini và các tính năng AI tích hợp Android.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Gemini` -> `integrated_into` -> `Android 17`. Căn cứ `A35-S01`. Nội dung giới thiệu trước phát hành rộng rãi; cần release_edition/event_stage, không mặc nhiên EFFECTIVE.
- `Android 17` -> `released_by` -> `Google`. Căn cứ `A35-S02`. ANNOUNCED; phần cuối nói phát hành rộng rãi trong tương lai.
- `Google` -> `partners_with` -> `Meta`. Căn cứ `A35-S03`. Đối tác được nêu; không suy Meta hợp tác Adobe ngoài câu.

**Đoạn trích đối chiếu:**

- `A35-S01` - [start=91, end=124); SHA-256 `00e29ffcc285d67f9b9fc1f42d9c68f2d3d443e22919dc3ad11939df532b5bf1`:
  > Android 17 tích hợp sâu AI Gemini

- `A35-S02` - [start=200, end=267); SHA-256 `1b85dab486cf06299973980757d8ba8a1150ae3c43e15b15a38e9e57bc0e111e`:
  > Android 17 vừa được Google giới thiệu tại sự kiện Android Show 2026

- `A35-S03` - [start=2100, end=2207); SHA-256 `975403927024be123fdd997d3f21d5c8e4ce927f1673cb784519b6c49c6f4b75`:
  > Google hợp tác với Meta và Adobe để đưa các công nghệ như Ultra HDR hay Night Sight trực tiếp lên Instagram

**Lưu ý:** Tiêu đề 'ra mắt' cần đọc cùng phần cuối 'dự kiến công bố/phát hành'. Không suy version_of chỉ từ số 17.

## 36. Hacker 'đánh lừa' AI của Meta, chiếm quyền tài khoản Instagram

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-06; keyword: True.

Body: `bodyvariant_8957b71866274630302e7eb142cbdc65`; SHA-256: `e77bbe1165b8096c1eecc632bc3895e8293ef4d7d03c3882648803b3720ae404`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/e7/e77bbe1165b8096c1eecc632bc3895e8293ef4d7d03c3882648803b3720ae404.txt).

**Lý do:** Sự cố AI trong khôi phục tài khoản được mô tả trực tiếp, nhưng chatbot chỉ được gọi theo chức năng và không rõ định danh sản phẩm.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `null`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `chatbot hỗ trợ của Meta (chưa định danh)` -> `integrated_into` -> `Instagram`. Căn cứ `A36-S01`. Chỉ là hướng kiểm tra endpoint; cần xác định chatbot/hệ thống khôi phục cụ thể trước khi chốt quan hệ. Không tự đặt tên Meta AI.

**Đoạn trích đối chiếu:**

- `A36-S01` - [start=78, end=173); SHA-256 `fc58347c1ff17bcf168ff58a58081d52702a71d7d77478342af7b50da87139f6`:
  > sự cố chatbot AI hỗ trợ người dùng bị hacker lợi dụng để chiếm quyền một số tài khoản Instagram

- `A36-S02` - [start=781, end=918); SHA-256 `0ace293980d42a6ed7ab865d0c3fa1945b431dadefe3cff6d5ba1a664f3ec9b3`:
  > đặc biệt khi chatbot được kết nối với các thao tác nhạy cảm như xác minh danh tính, đổi thông tin khôi phục hoặc hỗ trợ lấy lại tài khoản

**Lưu ý:** Nhiều mô tả là 'được cho là'/nguồn công nghệ quốc tế không nêu tên; không tự chứng nhận sự cố hoặc kiến trúc tích hợp.

**Cần xử lý:** `ONTOLOGY_ENDPOINT_UNRESOLVED_SUPPORT_CHATBOT`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 37. Galaxy Z Fold8, Z Flip8 ra mắt, nhiều ưu đãi đặt trước tại Việt Nam

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-07; keyword: True.

Body: `bodyvariant_0ccde847584f714d1ee79ceb2acde216`; SHA-256: `efe361b5a05e270599bc1a1b18d3f52546786895f7eb6458fad88c41522d9166`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ef/efe361b5a05e270599bc1a1b18d3f52546786895f7eb6458fad88c41522d9166.txt).

**Lý do:** Mô tả Galaxy AI, Gemini và tính năng theo thiết bị, không chỉ bài khuyến mại.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Galaxy Z Flip8` -> `released_by` -> `Samsung`. Căn cứ `A37-S01`. ANNOUNCED/đặt trước; chưa mặc nhiên đã giao hàng.
- `Galaxy AI` -> `integrated_into` -> `Galaxy Z Flip8`. Căn cứ `A37-S02`. Phân biệt tên dòng, model và edition; không tự tạo hợp tác với Google chỉ từ Gemini.

**Đoạn trích đối chiếu:**

- `A37-S01` - [start=635, end=721); SHA-256 `ac39a787c1b922646941fc81d66da80e00b80ed52c06e5d36974254513b1f149`:
  > Galaxy Z Flip8 được Samsung giới thiệu là mẫu Galaxy Z Flip mỏng nhất từ trước đến nay

- `A37-S02` - [start=68, end=132); SHA-256 `9e386c3bbfe28b766c115c6aeedcca38fee99c689ff66c51a7cb635a9112bf11`:
  > Samsung trình làng Galaxy Z Fold8 Ultra và Z Flip8 với Galaxy AI

- `A37-S03` - [start=1155, end=1211); SHA-256 `002477860e3c7608ef1e5bffc39f6565bdf9b32fff48820a54ffa5724ea2bc68`:
  > Galaxy Z Flip8 tích hợp AI ngay trên màn hình FlexWindow

**Lưu ý:** Bài dùng lẫn Fold8/Fold8 Ultra và 'thế hệ thứ 7'; cần extraction giữ nguyên mention, không tự sửa sản phẩm từ hiểu biết ngoài bài. TM Roh có vai trò DX cần scope.

## 38. Apple, OpenAI đối đầu vì bí mật thiết bị mới

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-08; keyword: True.

Body: `bodyvariant_9b1345538cd62ae76eefffb09ce87749`; SHA-256: `1c85c824403f558b4c99c168f9b36c11b3dfb640782ad8b6e895c63523e41037`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/1c/1c85c824403f558b4c99c168f9b36c11b3dfb640782ad8b6e895c63523e41037.txt).

**Lý do:** AI doanh nghiệp, sản phẩm và quan hệ Apple–OpenAI là chủ đề trực tiếp.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Apple` -> `partners_with` -> `OpenAI`. Căn cứ `A38-S01`. Tranh chấp không tự đóng quan hệ đối tác.
- `Tang Tan` -> `works_at` -> `OpenAI`. Căn cứ `A38-S02`. OpenAI hiện tại, Apple lịch sử; cáo buộc hành vi không phải kết luận của tòa.

**Đoạn trích đối chiếu:**

- `A38-S01` - [start=1281, end=1332); SHA-256 `87e0a164ba4574fe172d59fe8e814a8312a660751dd99f966626b4b21a4baa62`:
  > Dù đối đầu tại tòa, Apple và OpenAI vẫn là đối tác.

- `A38-S02` - [start=2617, end=2714); SHA-256 `97dd55bef6b594237e4fdbed11c116da92d2aeeddcc62206cd9545701bebb095`:
  > ông Tang Tan, người phụ trách bộ phận phần cứng của OpenAI và từng là Phó chủ tịch thiết kế Apple

- `A38-S03` - [start=2382, end=2417); SHA-256 `b0c8eebacd2dd87d27070575553c43c1aadeed8a3bdc7e070e870652a8796c5c`:
  > OpenAI chưa xác nhận thông tin này.

**Lưu ý:** Thiết bị loa và hợp tác LoveFrom được trình bày theo rò rỉ; không tạo released_by đã hoàn thành. ChatGPT tích hợp 'các sản phẩm Apple' chưa có endpoint cụ thể.

## 39. Dùng AI ghép hình ảnh nhạy cảm để tống tiền

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-03; keyword: True.

Body: `bodyvariant_120738c2b80e423739814a1cf4699a0d`; SHA-256: `69e1c3ac2352f163f6a3bfe0866e2ce2526b9ee1126ee7a1c783b5a103ab790b`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/69/69e1c3ac2352f163f6a3bfe0866e2ce2526b9ee1126ee7a1c783b5a103ab790b.txt).

**Lý do:** Bài trực tiếp về deepfake và tác hại; có chuyên gia và tổ chức cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Nguyễn Kim Thọ` -> `works_at` -> `VNetwork`. Căn cứ `A39-S01`. Giữ vai trò trưởng nhóm, không CEO.

**Đoạn trích đối chiếu:**

- `A39-S01` - [start=3260, end=3355); SHA-256 `f61910731f8bbedd41d16f6fa6fac78039b6823f6977e2e1c61639e8674f7ad5`:
  > ông Nguyễn Kim Thọ, trưởng nhóm nghiên cứu phát triển của Công ty bảo mật an ninh mạng VNetwork

- `A39-S02` - [start=3478, end=3540); SHA-256 `5da89f1dbeb224da026e094995455ae983611999cfe83742c13ed8d7e3bbc9ff`:
  > Công nghệ deepfake sử dụng các mô hình học sâu (deep learning)

**Lưu ý:** Không định danh nạn nhân viết tắt hoặc dựng sản phẩm từ công cụ không tên; chỉ dùng đoạn nghề nghiệp và giải thích công nghệ làm evidence cần thiết.

## 40. Gắn chip để chặn hàng giả, hàng nhái

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-04; keyword: True.

Body: `bodyvariant_2b6468b6958f5f16c5bf7ef65b9d9792`; SHA-256: `a82f69fbd3cd4749754eab670e6aa02edcf7c17e78fa20061fea7ebeee8eea12`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/a8/a82f69fbd3cd4749754eab670e6aa02edcf7c17e78fa20061fea7ebeee8eea12.txt).

**Lý do:** Giải thích cụ thể AI/học máy phân tích dữ liệu truy xuất và phát hiện bất thường.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Phạm Văn Thọ` -> `works_at` -> `Công ty CP Công nghệ chống giả Việt Nam (Activ)`. Căn cứ `A40-S01`. Affiliation trực tiếp; nếu trích is_CEO_of phải chuẩn hóa vai trò tổng giám đốc và không suy ngày nhiệm kỳ.

**Đoạn trích đối chiếu:**

- `A40-S01` - [start=3077, end=3171); SHA-256 `3058e58a6e6cdd5e9352071ee8d225eec3148e873b48971baa094a05f690b716`:
  > Phạm Văn Thọ, chủ tịch HĐQT kiêm tổng giám đốc Công ty CP Công nghệ chống giả Việt Nam (Activ)

- `A40-S02` - [start=4801, end=4879); SHA-256 `cbf2784cfaa851ef29c6fbdac79202c4737c5569d3ae14ffa82aa21dec22a21b`:
  > AI đóng vai trò phân tích các dữ liệu thu được từ hệ thống RFID và blockchain.

**Lưu ý:** RFID/blockchain/AI là công nghệ tổng quát, không tự tạo ba entity sản phẩm rồi integrated_into. Lời nhận định hiệu quả chưa là nghiệm chứng.

## 41. MobiFone và Vietnam Airlines ưu đãi đặc biệt cho hội viên thân thiết

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-05; keyword: True.

Body: `bodyvariant_786f4324f8228e4caeab5ac2162915c0`; SHA-256: `ca4d3faac49ef16290f11d58d544de56529464a9ab6576263661a3d6b95d386e`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ca/ca4d3faac49ef16290f11d58d544de56529464a9ab6576263661a3d6b95d386e.txt).

**Lý do:** Ngoài chương trình ưu đãi, có phần mô tả chatbot/tổng đài AI và quy trình chăm sóc khách hàng cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `MobiFone` -> `partners_with` -> `Vietnam Airlines`. Căn cứ `A41-S01`. Hợp tác chương trình hội viên được nêu; không suy hợp tác phát triển AI giữa hai bên.

**Đoạn trích đối chiếu:**

- `A41-S01` - [start=694, end=732); SHA-256 `34d267682a72f69edfd3ed4b8361325aded912e612037be6b7c8fdf8efdec2b8`:
  > MobiFone kết hợp cùng Vietnam Airlines

- `A41-S02` - [start=2918, end=2970); SHA-256 `41e08eb016d0401a759b300e195377058a3ca574adc1016a574a5b8497319ec5`:
  > chatbot hỗ trợ 24/7, tổng đài thông minh tích hợp AI

**Lưu ý:** Bài thương mại không tự bị loại; cần đối chiếu tiêu chí AI ở phần phụ nhất quán với bài 7/30/34. Không tạo integrated_into giữa hai chương trình loyalty nếu chưa chốt entity type.

## 42. AI và tương lai nghề viết: Thay thế con người hay hợp tác?

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-06; keyword: True.

Body: `bodyvariant_d58d2798a1ea2517770b747cd21152a0`; SHA-256: `37f00d7306164f1f9cf3c2821d52e2e3cc016d6e5ec4bbd7e027dd47e7be3141`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/37/37f00d7306164f1f9cf3c2821d52e2e3cc016d6e5ec4bbd7e027dd47e7be3141.txt).

**Lý do:** Toàn văn nói về AI tạo nội dung; có model/sản phẩm và tổ chức rõ tên.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Claude` -> `developed_by` -> `Anthropic`. Căn cứ `A42-S01`. Ứng viên từ mô tả xuất xứ sản phẩm, chưa là chứng cứ tường minh phát triển/COMPLETED; extraction cần kiểm lại.
- `Sora` -> `developed_by` -> `OpenAI`. Căn cứ `A42-S02`. Sở hữu/nguồn gốc không tự đủ cho fact developed_by; chỉ khả năng quan hệ ở bước lọc.

**Đoạn trích đối chiếu:**

- `A42-S01` - [start=770, end=789); SHA-256 `cb93b3dd8dcfcdb786becfce31946b0b1dfa76fdee4d4241130e82b662dc5574`:
  > Claude từ Anthropic

- `A42-S02` - [start=1150, end=1165); SHA-256 `45b5f869e36f65bdde80b67abe1c9268241aecf289c69fe2564236aec532baad`:
  > Sora của OpenAI

- `A42-S03` - [start=713, end=815); SHA-256 `ba8f223cd54f4372f1e2df339315ab026f9f40b799473fbc484c050982338695`:
  > Những cái tên quen thuộc như ChatGPT, Gemini của Google, Claude từ Anthropic hay Copilot của Microsoft

**Lưu ý:** Không coi nhận định tương lai nghề viết là kết quả thực nghiệm; tên Runway có thể chỉ công ty hoặc sản phẩm, không tự resolve.

## 43. Trí tuệ nhân tạo cảnh báo sớm thiên tai

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-07; keyword: True.

Body: `bodyvariant_a20251bc23ebb52cc22726f9a434ede2`; SHA-256: `ab1bd641c0738963ff1092d868fb921eb27cedf57e61ed242df743d12b35c982`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ab/ab1bd641c0738963ff1092d868fb921eb27cedf57e61ed242df743d12b35c982.txt).

**Lý do:** Mô tả học máy và ứng dụng AI rõ, nhưng các hệ thống/mô hình không có tên cụ thể và phần lớn câu là tổ chức sử dụng công nghệ.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `null`.

**Đoạn trích đối chiếu:**

- `A43-S01` - [start=2870, end=2935); SHA-256 `f9519b35b4e1a67dc8698093f6ac0d55da52b9882c58ba1fc7e1b6b9846215a6`:
  > Google AI triển khai hệ thống cảnh báo lũ tại Ấn Độ và Bangladesh

- `A43-S02` - [start=3276, end=3349); SHA-256 `c6247ef407b77fc63298a077041a5f5e399dd00919ce621f5163833220c2be93`:
  > Fathom Global đã phát triển bản đồ ngập lụt chi tiết đến cấp độ đường phố

**Lưu ý:** Không tự đặt tên Flood Hub; sử dụng AI không thuộc uses_product trong ontology; bản đồ/dữ liệu không mặc nhiên là Software. Giữ pending để người review chốt khả năng định danh endpoint.

**Cần xử lý:** `ONTOLOGY_ENDPOINT_OR_TYPE_UNRESOLVED_DISASTER_SYSTEM`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 44. Kỹ sư Việt giành giải nhất cuộc thi trí tuệ nhân tạo tại Hong Kong

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-08; keyword: True.

Body: `bodyvariant_7299665188adcb46d559b2a049f0d5d6`; SHA-256: `a80eb6ac9870993677c34c042fc5e24bbe749eb79e0891be35d07180a4cbeb8f`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/a8/a80eb6ac9870993677c34c042fc5e24bbe749eb79e0891be35d07180a4cbeb8f.txt).

**Lý do:** Nghiên cứu mô hình AI dự đoán nhu cầu làm mát; có tác giả và đơn vị cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Nguyễn Hoàng Vũ` -> `is_CEO_of` -> `AIZ`. Căn cứ `A44-S01`. Không tự tạo quan hệ developed_by giữa mô hình không tên và AIZ.
- `Lương Đức Long` -> `works_at` -> `Tập đoàn Viettel`. Căn cứ `A44-S02`. Affiliation trực tiếp.

**Đoạn trích đối chiếu:**

- `A44-S01` - [start=1035, end=1098); SHA-256 `a8b87aaf1a038505040302fe5a8811770bc2cea40e99c06d21e6ee1530ba03ca`:
  > Anh Nguyễn Hoàng Vũ, kỹ sư AI kiêm CEO của Công ty start-up AIZ

- `A44-S02` - [start=1810, end=1855); SHA-256 `07c32e4236ab914a2b3cd4e3d8d0dfc0677384fcbca3a77492e747695a3820a7`:
  > Kỹ sư Lương Đức Long (thuộc Tập đoàn Viettel)

**Lưu ý:** Nhóm kỹ sư từ nhiều công ty không chứng minh các công ty partners_with; giải thưởng và lời tự thuật không là benchmark đã tái lập.

## 45. Đức tung siêu máy tính xanh, làm một tỉ tỉ phép tính mỗi giây

**Đề xuất giữ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-09; keyword: True.

Body: `bodyvariant_c6457d74692bb527fbc04757866abca7`; SHA-256: `0bd2ad5ada6c8d59846a41785408e116e98781e95f9e2e08e7a620428ec2c548`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/0b/0bd2ad5ada6c8d59846a41785408e116e98781e95f9e2e08e7a620428ec2c548.txt).

**Lý do:** Jupiter được mô tả cụ thể phục vụ huấn luyện mô hình AI và tiết kiệm năng lượng cho AI.

**Hai tiêu chí đề xuất:** domain_relevant = `true`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Astrid Lambrecht` -> `works_at` -> `Trung tâm nghiên cứu Jülich`. Căn cứ `A45-S01`. Giám đốc cơ quan nghiên cứu không tự đổi thành CEO.

**Đoạn trích đối chiếu:**

- `A45-S01` - [start=1131, end=1185); SHA-256 `69df1ba1fb3e1214aa1c5fcaa6acf1929ab1bf8295058a53ec22169e4424bc66`:
  > Giám đốc Trung tâm nghiên cứu Jülich, Astrid Lambrecht

- `A45-S02` - [start=690, end=767); SHA-256 `ba45befb8521bcace9c23a3169fce9c3976d7b4ca3cf88dca1ecac67d61251e9`:
  > những khả năng hoàn toàn mới cho việc huấn luyện các mô hình trí tuệ nhân tạo

**Lưu ý:** Các cơ quan tài trợ dự án không tự là invested_in Jupiter vì object phải Organization. Bài có hai mức một tỉ tỉ/một nghìn tỉ; không tự sửa thông số và không kiểm khoa học con số trong review này.

## 46. Gần 800 cán bộ TP.HCM tập huấn chuyển đổi số theo hướng thực hành

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-05; keyword: False.

Body: `bodyvariant_fdf5112d08a6fafda7e2f62dc9ea114f`; SHA-256: `aa844f9fa4a343f4774534417d81b4d7d6f29ee7b4fedb522b9fd37a1f91485d`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/aa/aa844f9fa4a343f4774534417d81b4d7d6f29ee7b4fedb522b9fd37a1f91485d.txt).

**Lý do:** Đào tạo CNTT và chuyển đổi số chung; toàn văn không nêu AI/học máy hay sản phẩm AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Văn Thị Bạch Tuyết` -> `works_at` -> `Thành ủy TP.HCM`. Căn cứ `A46-S01`. Không phải CEO; tổ chức và thành phố phải phân biệt.

**Đoạn trích đối chiếu:**

- `A46-S01` - [start=826, end=876); SHA-256 `73bb05b8733d59610662500d1766c74e5966eab9169e64814df3ad52e8140fb9`:
  > bà Văn Thị Bạch Tuyết - Phó bí thư Thành ủy TP.HCM

- `A46-S02` - [start=2332, end=2434); SHA-256 `4c5bc1d3d2fbc9e6163dfe381d91319bc0c1fd3f45f6205cb0dfaf97a8fef973`:
  > Chương trình tập huấn lần này nhằm trang bị kiến thức nền tảng về công nghệ thông tin và chuyển đổi số

**Lưu ý:** Không dùng từ chuyển đổi số để tự giữ trong miền AI.

## 47. Cổ phiếu SpaceX tăng gần 40% sau hai phiên, vốn hóa vượt 2.500 tỉ USD

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-06; keyword: False.

Body: `bodyvariant_9a485c1cc03705e853ae79923f3446a8`; SHA-256: `9199896f586874cfac076791a04e2897457adcaab9d38a6bd7302445afd461be`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/91/9199896f586874cfac076791a04e2897457adcaab9d38a6bd7302445afd461be.txt).

**Lý do:** Bài về tài chính SpaceX; xAI và trung tâm dữ liệu không gian chỉ là bối cảnh, không xác định vai trò AI hay sự kiện quan hệ cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A47-S01` - [start=1334, end=1436); SHA-256 `97709c203974ee05046144fa301d3a953a87c2d916bf14b30de16bbb5e691003`:
  > Công ty hiện cũng được cho là có mối liên kết chặt chẽ với xAI và nền tảng mạng xã hội X của ông Musk.

**Lưu ý:** 'Mối liên kết chặt chẽ' không tự là partners_with/acquired_by. Không định danh nhà đầu tư từ nhóm chung. Chưa kiểm sự thật giao dịch chứng khoán bên ngoài văn bản.

**Cần xử lý:** `DOMAIN_BOUNDARY_SPACE_FINANCE_XAI_MENTION`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 48. Mỹ đảo chiều, cho phép nhân viên liên bang tải TikTok trên thiết bị công vụ

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-07; keyword: False.

Body: `bodyvariant_d22b1a6876294a02d58bf57a71945f29`; SHA-256: `1daaa4db8af8f82858c9c745e191bda5dad096049a038601b2b0366cbad3048c`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/1d/1daaa4db8af8f82858c9c745e191bda5dad096049a038601b2b0366cbad3048c.txt).

**Lý do:** Chính sách dữ liệu và quyền kiểm soát TikTok; có thuật toán đề xuất được cập nhật nhưng không nêu AI/ML. Cần ranh giới nhất quán cho quản trị thuật toán đề xuất.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Oracle` -> `invested_in` -> `TikTok USDS`. Căn cứ `A48-S01`. Liên doanh này được định danh TikTok USDS ở câu trước; không suy acquisition toàn TikTok.

**Đoạn trích đối chiếu:**

- `A48-S01` - [start=1677, end=1741); SHA-256 `4214f3cc4e65e40d364c71aceb190cc91e0cb8ff24e8f1062599f22733f91951`:
  > Oracle cũng là một trong ba nhà đầu tư chính của liên doanh này.

- `A48-S02` - [start=1484, end=1585); SHA-256 `d581186b2a493aa98b105cbbe11c08cb47cc73ec40e14949e10c31f4533fc135`:
  > TikTok USDS sẽ cho thử nghiệm và cập nhật thuật toán đề xuất nội dung dựa trên dữ liệu người dùng Mỹ.

**Lưu ý:** Nguồn nói chuyển quyền vận hành/dữ liệu; không tự kết luận ByteDance bán toàn công ty. Trạng thái luật/tin chỉ đọc từ bản lưu, không tư vấn pháp lý.

**Cần xử lý:** `DOMAIN_BOUNDARY_RECOMMENDER_GOVERNANCE`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 49. Malaysia 'cấm cửa' người dưới 16 tuổi mở tài khoản mạng

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-08; keyword: False.

Body: `bodyvariant_4b6827ef7dc824331a363a25f1b73634`; SHA-256: `f61b90362b535b4a968167ee0b597bcfa5786516f639def923e5ab1162a9917f`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/f6/f61b90362b535b4a968167ee0b597bcfa5786516f639def923e5ab1162a9917f.txt).

**Lý do:** An toàn mạng và xác minh độ tuổi; có điều chỉnh hệ thống đề xuất nhưng không gọi tên AI hay phương thức ML. Cùng ranh giới quản trị thuật toán như bài 48.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A49-S01` - [start=1689, end=1771); SHA-256 `875876a7c0f80d341e49b918c394ded15e2929185db8a3a4f04e5a6e21ea6fe8`:
  > Các nền tảng cũng phải điều chỉnh thuật toán, bao gồm cả hệ thống đề xuất nội dung

**Lưu ý:** MCMC ban hành quy định không thuộc 11 quan hệ. Có MyKad/MyDigital ID nhưng không nêu tổ chức phát triển; không bịa quan hệ từ chính sách.

**Cần xử lý:** `DOMAIN_BOUNDARY_RECOMMENDER_GOVERNANCE`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 50. Tổng Bí thư: Phát triển dữ liệu là cơ hội lịch sử để Việt Nam bứt phá

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-03; keyword: False.

Body: `bodyvariant_fdbc9547a2f3f92582ef61036146ff3d`; SHA-256: `6939b1b3501e7dc18b4f6f293e02234835e91518d828418ac42d1d37ecf115e4`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/69/6939b1b3501e7dc18b4f6f293e02234835e91518d828418ac42d1d37ecf115e4.txt).

**Lý do:** Chính sách dữ liệu, thành lập hiệp hội và chuyển đổi số; không có AI cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Lương Tam Quang` -> `works_at` -> `Bộ Công an`. Căn cứ `A50-S01`. Chức bộ trưởng không là CEO. Chủ tịch NDA là vai trò khác, không gộp thành CEO.

**Đoạn trích đối chiếu:**

- `A50-S01` - [start=1943, end=1991); SHA-256 `d950e272213f3a7f775a09073931b5b427a23c7a24e82f28360990d14e0e56bd`:
  > Đại tướng Lương Tam Quang , bộ trưởng Bộ Công an

- `A50-S02` - [start=1078, end=1150); SHA-256 `df3ba869bf276217863c6946601fed7982ac8b97e64c1447b5425af7b87a851d`:
  > Chuyển đổi số, phát triển dữ liệu là cơ hội lịch sử để Việt Nam bứt phá.

**Lưu ý:** Không tự coi mọi dữ liệu là dữ liệu AI; quan hệ thành lập hiệp hội không thuộc developed_by.

## 51. Tại sao ông Trump miễn thuế đối ứng với smartphone và loạt đồ điện tử khác?

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-04; keyword: False.

Body: `bodyvariant_c93396e71636b356b9021ecefce7166e`; SHA-256: `fa2821bd6c4215a31ffc8c248695a1b7597975161f71cc99a44a445cff546ce6`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/fa/fa2821bd6c4215a31ffc8c248695a1b7597975161f71cc99a44a445cff546ce6.txt).

**Lý do:** Thuế hàng điện tử/bán dẫn chung; không mô tả AI trực tiếp dù có Nvidia.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Dan Ives` -> `works_at` -> `Wedbush Securities`. Căn cứ `A51-S01`. Không CEO; scope chức danh toàn cầu không đổi tổ chức.

**Đoạn trích đối chiếu:**

- `A51-S01` - [start=1658, end=1759); SHA-256 `2ba37378c62d15a3be54dadbf61ea27b18953e359839a225b7ba911f2aedb8fa`:
  > ông Dan Ives, giám đốc nghiên cứu công nghệ toàn cầu tại Công ty dịch vụ tài chính Wedbush Securities

- `A51-S02` - [start=383, end=558); SHA-256 `53ba5706b7896b3f862a09f9e1c8d1aa0ffd772f79c6662a9006f2c40dc48d52`:
  > Danh sách 20 mặt hàng cũng được nêu cụ thể, bao gồm điện thoại thông minh, máy tính xách tay, ổ cứng, màn hình máy tính và máy móc được sử dụng để sản xuất chất bán dẫn, chip.

**Lưu ý:** Tên công ty AI không đủ để mọi sự kiện thuế thuộc miền; không suy invested_in từ cam kết đầu tư tại quốc gia.

## 52. TP.HCM lần đầu vào top 5 hệ sinh thái đổi mới sáng tạo Đông Nam Á

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-05; keyword: False.

Body: `bodyvariant_dd766b3c2968e65d8c2d08ef26c20981`; SHA-256: `2daf69ba0ed4cb6947ce19e738d4251f98139194e050dcfdeb6644ce6ce2c8ac`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/2d/2daf69ba0ed4cb6947ce19e738d4251f98139194e050dcfdeb6644ce6ce2c8ac.txt).

**Lý do:** Xếp hạng khởi nghiệp/fintech/blockchain và chính sách chung; không có AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Lâm Đình Thắng` -> `works_at` -> `Sở Khoa học và Công nghệ TP.HCM`. Căn cứ `A52-S01`. Không tự gán is_CEO_of cho giám đốc cơ quan.

**Đoạn trích đối chiếu:**

- `A52-S01` - [start=961, end=1021); SHA-256 `0b8ffc4305bd0345a8f494601f06b492d1c8d84be23ef0ea3fa82cca6a0982d3`:
  > Ông Lâm Đình Thắng, giám đốc Sở Khoa học và Công nghệ TP.HCM

- `A52-S02` - [start=805, end=875); SHA-256 `a8fde54e912e471c3b4689718aa85a85db379f79ea66da2cc48790ff1fbafc34`:
  > TP.HCM được xếp hạng cao nhờ tốc độ phát triển mạnh ở lĩnh vực fintech

**Lưu ý:** Xếp hạng/thành phố không thuộc quan hệ ontology; không dùng thứ hạng để điều chỉnh quần thể.

## 53. Luật giúp 'cởi bỏ' vướng mắc cho khoa học công nghệ

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-06; keyword: False.

Body: `bodyvariant_5331d3d1dba5505e1e9b28054324207c`; SHA-256: `cf38a6208c8463d06a01b89167732e98b876020ff42824b945a611038045189d`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/cf/cf38a6208c8463d06a01b89167732e98b876020ff42824b945a611038045189d.txt).

**Lý do:** Hoàn thiện pháp luật khoa học/công nghệ chung; không nêu AI hoặc ứng dụng AI cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Bùi Hoàng Phương` -> `works_at` -> `Bộ Khoa học và Công nghệ`. Căn cứ `A53-S01`. Chức thứ trưởng không là CEO.

**Đoạn trích đối chiếu:**

- `A53-S01` - [start=1180, end=1232); SHA-256 `33c4c79f7b067e18b31cc1de67c38a15de93e0afc2aba9acd2b1f2c02f8b8eb9`:
  > Thứ trưởng Bộ Khoa học và Công nghệ Bùi Hoàng Phương

- `A53-S02` - [start=1893, end=1951); SHA-256 `57b4b59f6838ddcabcbb1fa0add56215e93ad9959907bfb4526563edf01324dc`:
  > Bộ Khoa học và Công nghệ tiếp tục tham mưu xây dựng 4 luật

**Lưu ý:** Không suy AI từ tên Luật Công nghiệp công nghệ số; không tự cập nhật trạng thái luật ngoài bản lưu.

## 54. TikTok lại đứng trước nguy cơ dừng hoạt động tại Mỹ

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-07; keyword: False.

Body: `bodyvariant_b1a08474adb6b6f7a7ce8050d1381baf`; SHA-256: `3cad8bf4738034c2bbab31056ab1a0f00c6ba04c28abeb8e46c440a9f977ecb7`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/3c/3cad8bf4738034c2bbab31056ab1a0f00c6ba04c28abeb8e46c440a9f977ecb7.txt).

**Lý do:** Bán/kiểm soát nền tảng và thuật toán; không xác định AI nhưng liên quan ranh giới quản trị thuật toán đang cần chốt cùng bài 48/49/56.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Howard Lutnick` -> `works_at` -> `Bộ Thương mại Mỹ`. Căn cứ `A54-S01`. Chức bộ trưởng không là CEO.

**Đoạn trích đối chiếu:**

- `A54-S01` - [start=63, end=101); SHA-256 `c025bc315a5db7d0be173dd5b03c9f7b9b855879f8b2a645c278d675f9fe5c5d`:
  > Bộ trưởng Thương mại Mỹ Howard Lutnick

- `A54-S02` - [start=273, end=340); SHA-256 `4f8d76d5bb33b90d72b2efc8523e2e03c3ce73080724093424bfd7bc82696090`:
  > Mỹ phải nắm toàn quyền kiểm soát công nghệ và thuật toán của TikTok

**Lưu ý:** Bán ứng dụng là điều kiện/đàm phán, chưa là acquired_by; 'người Mỹ' không phải Organization endpoint. Không hợp nhất với sự kiện ở bài 48 dựa vào tên TikTok.

**Cần xử lý:** `DOMAIN_BOUNDARY_RECOMMENDER_GOVERNANCE`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 55. Thái Lan chấm dứt kỷ nguyên SIM rác

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-08; keyword: False.

Body: `bodyvariant_f4228600ff32dce15796a1e54bc78819`; SHA-256: `f7219b8544c033bf87e46f262795f15d6af8ec0405d8b255f65289557af478f3`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/f7/f7219b8544c033bf87e46f262795f15d6af8ec0405d8b255f65289557af478f3.txt).

**Lý do:** Có mô tả nhận diện khuôn mặt và liveness detection, nhưng không nêu mô hình/AI/ML. Giữ chờ xác định phạm vi thị giác máy tính thay vì tự suy mọi xác minh sinh trắc là AI.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Natthorn Phaosunthon` -> `works_at` -> `NBTC`. Căn cứ `A55-S01`. Affiliation trực tiếp; không CEO.

**Đoạn trích đối chiếu:**

- `A55-S01` - [start=2564, end=2597); SHA-256 `cd5cceb0a6d2a56d9b6db7a15904843b1612bb72f0532f6976ded0c264688585`:
  > ủy viên NBTC Natthorn Phaosunthon

- `A55-S02` - [start=673, end=805); SHA-256 `d010a143269d1cedd5d76362b5dfd173f3c05d82bd6a79a50036606cdd60582c`:
  > Hệ thống này hoạt động tương tự như tính năng quét khuôn mặt trong các ứng dụng ngân hàng khi xác minh danh tính theo thời gian thực

**Lưu ý:** Không tự đặt tên mô hình nhận diện hoặc nhà cung cấp; UIDAI cấp mã không phải released_by sản phẩm.

**Cần xử lý:** `DOMAIN_BOUNDARY_BIOMETRIC_WITHOUT_EXPLICIT_AI`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 56. Trung Quốc phạt mạng xã hội Tiểu Hồng Thư vì nội dung 'nhảm nhí, tiêu cực'

**Chờ người review làm rõ (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-09; keyword: False.

Body: `bodyvariant_ab7194b3afe84dca58ec08439aef6f6d`; SHA-256: `4e05a3bf449e0352b8f337c0784ef786a364846a065bd9d4f05acda63955ae66`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/4e/4e05a3bf449e0352b8f337c0784ef786a364846a065bd9d4f05acda63955ae66.txt).

**Lý do:** Bài quản lý nội dung có mô tả gợi ý theo tương tác; chưa nêu AI/ML, cần quy tắc chung về recommender.

**Hai tiêu chí đề xuất:** domain_relevant = `null`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A56-S01` - [start=1239, end=1372); SHA-256 `a3dd6c2d59e95ea2bad10edd68f296e8b476b0f3614c733451cebc63cf02aa83`:
  > cả hai đều sử dụng thuật toán gợi ý nội dung dựa trên các mối quan tâm của người dùng, và các tương tác của người dùng trên nền tảng.

**Lưu ý:** So sánh tính năng Xiaohongshu/TikTok không chứng minh based_on hoặc partners_with; ra mắt tại Thượng Hải thiếu tổ chức phát hành.

**Cần xử lý:** `DOMAIN_BOUNDARY_RECOMMENDER_GOVERNANCE`. Giữ chờ người review, chưa đưa vào đầu vào production.

## 57. Định danh số với ZKP: Xác thực danh tính mà không cần lộ mặt

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-10; keyword: False.

Body: `bodyvariant_87a829222db1f1c339fd16130178f8de`; SHA-256: `3317ed9202b4608e73284926ab790f6136a241033a8bbaa454e3e5e80f1e2eaa`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/33/3317ed9202b4608e73284926ab790f6136a241033a8bbaa454e3e5e80f1e2eaa.txt).

**Lý do:** Mật mã, định danh và blockchain; không có AI/học máy hoặc sản phẩm AI được mô tả.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A57-S01` - [start=920, end=1042); SHA-256 `d9d115a74611ebcc6288544b020b94739c6f142887a8b621d6fdcb1a6fbb6b5c`:
  > ZKP là kỹ thuật mật mã cho phép một bên chứng minh rằng mình sở hữu thông tin chính xác mà không cần tiết lộ thông tin đó.

**Lưu ý:** Danh sách zk-SNARKs/zk-STARKs và Zcash/Polygon/Mina không tự chứng minh mọi cặp integrated_into. Mô tả sinh trắc không đủ để coi bài mật mã là AI. Không xác nhận tính đúng của giải thích kỹ thuật trong bài.

## 58. GreenMap - Bản đồ Du lịch Xanh Việt Nam

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-11; keyword: False.

Body: `bodyvariant_f91b3fdb205442475f2a4bf3896f8347`; SHA-256: `378f9ae3e7c2b19c469752d339cc1b809bd9f611d0c9dd5bba73fdd8f2be1d34`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/37/378f9ae3e7c2b19c469752d339cc1b809bd9f611d0c9dd5bba73fdd8f2be1d34.txt).

**Lý do:** Du lịch xanh, dữ liệu và AR; không có AI. AR/số hóa không tự thuộc AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `Hà Văn An` -> `works_at` -> `Công ty Cổ phần A&B Eco Green`. Căn cứ `A58-S01`. Chủ tịch/sáng lập không tự là CEO.

**Đoạn trích đối chiếu:**

- `A58-S01` - [start=600, end=670); SHA-256 `376183e5c56846571f98b22c5e3188981a97d628bb0c34fa358d6982fd9e9bfa`:
  > ông Hà Văn An, người sáng lập - Chủ tịch Công ty Cổ phần A&B Eco Green

- `A58-S02` - [start=3429, end=3490); SHA-256 `8dd5202fc8853615bfa62eb31074f708b74e1e223dbb0ccef5db08850f2c5378`:
  > Ứng dụng "Eco Pass" kết hợp công nghệ thực tế tăng cường (AR)

**Lưu ý:** Không suy developed_by GreenMap từ việc người sáng lập công ty phát biểu về dự án; các mục tiêu 2030 là kế hoạch.

## 59. Zalo 'ép' khách cung cấp thông tin riêng tư: Nhiều câu hỏi cần được trả lời

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2025-12; keyword: False.

Body: `bodyvariant_2d9a46c30d94025762b360786955b9b8`; SHA-256: `dac1b9c33d05582c9953a1e1363c03eeadcae2bf466d791525d43f7a51a392ba`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/da/dac1b9c33d05582c9953a1e1363c03eeadcae2bf466d791525d43f7a51a392ba.txt).

**Lý do:** Quyền riêng tư, điều khoản và dữ liệu thương mại; không có AI cụ thể.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `true`.

**Quan hệ ứng viên minh họa (không phải danh sách claim đầy đủ):**

- `VNG Limited` -> `invested_in` -> `VNG`. Căn cứ `A59-S01`. Phân biệt hai pháp nhân; đây là trạng thái cổ phần theo thông tin tháng 7-2025, không suy ngày rót vốn hay acquired_by.

**Đoạn trích đối chiếu:**

- `A59-S01` - [start=3222, end=3303); SHA-256 `43692b7c5149ebf003f93f02c37926bdf2cde110bd60a0f8a9f3fa85b84185e6`:
  > VNG Limited (trụ sở ở Cayman Islands) là cổ đông nước ngoài nắm 47,9% vốn của VNG

- `A59-S02` - [start=1233, end=1329); SHA-256 `e013f78464c5ffdd6ae9e4de09f54182ea8f14c5a6262d203834873559ac2546`:
  > dữ liệu người dùng Zalo có thể được chia sẻ, phân tích, khai thác nội bộ trong hệ sinh thái này?

**Lưu ý:** Câu hỏi không chứng minh chia sẻ đã diễn ra. Trọng tài viên/đoàn luật sư là affiliation chưa chắc employment; không chọn làm works_at. Không diễn giải pháp luật ngoài nội dung nguồn.

## 60. Thêm loạt hãng hàng không Hàn Quốc cấm dùng sạc dự phòng trên máy bay

**Đề xuất loại: ngoài miền AI (AI draft).** Nguồn: tuoitre_congnghe; Tháng hiệu chuẩn: 2026-01; keyword: False.

Body: `bodyvariant_a325d53285ec4fabdec866c7b7a2b60c`; SHA-256: `e451d8bb981808cf68a516a5a08c78ee568a3351762c40090ab02bcb76527ca3`.

[Mở toàn văn đã khóa](../../../outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/e4/e451d8bb981808cf68a516a5a08c78ee568a3351762c40090ab02bcb76527ca3.txt).

**Lý do:** An toàn pin/hàng không, không có AI.

**Hai tiêu chí đề xuất:** domain_relevant = `false`; ontology_relation_possible = `false`.

**Đoạn trích đối chiếu:**

- `A60-S01` - [start=475, end=517); SHA-256 `195d08e080b78cc7ea0a9cf42eef1eba0c42ca1a699cebfd061f2477768fd200`:
  > do lo ngại nguy cơ cháy nổ pin lithium-ion

**Lưu ý:** Các hãng thuộc Hanjin không chứng minh acquisition event; cùng áp dụng quy định không tự là partners_with. Không suy relation phát hành từ thông báo chính sách.
