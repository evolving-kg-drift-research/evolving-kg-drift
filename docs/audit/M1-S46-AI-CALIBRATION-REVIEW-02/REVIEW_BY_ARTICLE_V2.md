# M1-S46-AI-CALIBRATION-REVIEW-02 — Review Chi Tiết 60 Bài Hiệu Chuẩn (Rubric v2 + Ontology 2.0)

> **Lưu ý quản trị:** Đây là bản **AI Advisory** (`production_eligible=false`, `counts_as_human_reviewer=false`, `reviewer_id=ai_advisory_review_v2`), đọc độc lập toàn văn 60/60 bài từ `outputs/m1_s44_parser_v3_preexec_01/workspace` để người dùng đối chứng với lượt tự review của mình. `network_requests: 0`.

## Bảng tổng quan nhanh 60 bài

| # | Stratum | Tháng | Quyết định | Domain | Relation | `relation_ids` | Chủ đề tóm tắt |
|---:|---|---|---|---|---|---|---|
| 01 | `vnexpress_sohoa|kw=True` | 2025-03 | **PENDING** | `None` | `True` | `works_at`, `developed_by` | Cuộc đua tạo cỗ máy quan trọng hàng đầu thế giới |
| 02 | `vnexpress_sohoa|kw=True` | 2025-04 | **INCLUDE** | `True` | `True` | `developed_by`, `released_by`, `succeeded_by` | Đối thủ của OpenAI ra AI tạo video 'nhất quán' đầu tiên |
| 03 | `vnexpress_sohoa|kw=True` | 2025-05 | **PENDING** | `None` | `True` | `works_at` | Chiêu lừa qua tin nhắn 'mẹ ơi' |
| 04 | `vnexpress_sohoa|kw=True` | 2025-06 | **INCLUDE** | `True` | `True` | `is_CEO_of`, `developed_by` | CEO Salesforce: 'AI đang đảm nhiệm 30% công việc của công ty' |
| 05 | `vnexpress_sohoa|kw=True` | 2025-07 | **INCLUDE** | `True` | `True` | `is_CEO_of`, `developed_by`, `works_at` | Robot hình người phản ánh tham vọng AI của Trung Quốc |
| 06 | `vnexpress_sohoa|kw=True` | 2025-08 | **INCLUDE** | `True` | `True` | `works_at` | Liên Hợp Quốc thành lập hội đồng cố vấn về AI |
| 07 | `vnexpress_sohoa|kw=True` | 2025-09 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Giải mã cơ chế hình thành sóng độc |
| 08 | `vnexpress_sohoa|kw=True` | 2025-10 | **INCLUDE** | `True` | `True` | `works_at`, `is_CEO_of`, `invested_in` | Meta tiếp tục lôi kéo các nhà sáng lập startup AI |
| 09 | `vnexpress_sohoa|kw=True` | 2025-11 | **INCLUDE** | `True` | `True` | `works_at`, `is_CEO_of` | 'Vibe coding' trở thành Từ của năm 2025 |
| 10 | `vnexpress_sohoa|kw=True` | 2025-12 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | 'Hỗ trợ Cần Thơ phát triển Trung tâm Đổi mới sáng tạo cấp vùng' |
| 11 | `vnexpress_sohoa|kw=True` | 2026-01 | **INCLUDE** | `True` | `True` | `is_CEO_of`, `partners_with`, `released_by`, `developed_by` | Mark Zuckerberg: Khó hình dung tương lai thiếu kính AI |
| 12 | `vnexpress_sohoa|kw=True` | 2026-02 | **INCLUDE** | `True` | `True` | `is_CEO_of` | Sam Altman phản bác AI ngốn năng lượng |
| 13 | `vnexpress_sohoa|kw=True` | 2026-03 | **NO_RELEVANT_RELATION** | `True` | `False` | — | Đề xuất 84 công nghệ cao ưu tiên đầu tư phát triển |
| 14 | `vnexpress_sohoa|kw=True` | 2026-04 | **INCLUDE** | `True` | `True` | `is_CEO_of`, `developed_by`, `integrated_into` | Chủ tịch Samsung SEAO: Thị trường TV cạnh tranh nhất từ trước đến nay |
| 15 | `vnexpress_sohoa|kw=True` | 2026-05 | **OUTSIDE_DOMAIN** | `False` | `True` | `is_CEO_of`, `works_at` | Siêu du thuyền của Mark Zuckerberg gây bất bình |
| 16 | `vnexpress_sohoa|kw=False` | 2025-08 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Kỳ vọng của Trung Quốc về siêu đập thủy điện ở Tây Tạng |
| 17 | `vnexpress_sohoa|kw=False` | 2025-09 | **OUTSIDE_DOMAIN** | `False` | `True` | `released_by` | Giá iPhone 17 tại Việt Nam xếp thứ bao nhiêu thế giới? |
| 18 | `vnexpress_sohoa|kw=False` | 2025-10 | **PENDING** | `None` | `True` | `developed_by`, `released_by`, `works_at` | Robot hình người có thể chịu mọi điều kiện thời tiết |
| 19 | `vnexpress_sohoa|kw=False` | 2025-11 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Bệ phóng duy nhất của Nga cho phi hành gia bị hư hại |
| 20 | `vnexpress_sohoa|kw=False` | 2025-12 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Các nhà mạng Việt Nam triển khai 5G đến đâu? |
| 21 | `vnexpress_sohoa|kw=False` | 2026-01 | **OUTSIDE_DOMAIN** | `False` | `False` | — | Rà soát các sáng kiến trọng điểm trước thềm ADGSOM 6 |
| 22 | `vnexpress_sohoa|kw=False` | 2026-02 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Vùng nước trong xanh nhất thế giới |
| 23 | `vnexpress_sohoa|kw=False` | 2026-03 | **OUTSIDE_DOMAIN** | `False` | `True` | `developed_by`, `succeeded_by`, `works_at` | Trung Quốc phát triển sợi carbon mỏng bằng 1/10 sợi tóc |
| 24 | `vnexpress_sohoa|kw=False` | 2026-04 | **OUTSIDE_DOMAIN** | `False` | `True` | `partners_with` | Gần 40 nhà khoa học thảo luận về quang tử ASEAN |
| 25 | `vnexpress_sohoa|kw=False` | 2026-05 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | 'Bốn cùng' của doanh nghiệp để kết quả nghiên cứu ra khỏi phòng thí nghiệm |
| 26 | `vnexpress_sohoa|kw=False` | 2026-06 | **OUTSIDE_DOMAIN** | `False` | `False` | — | Điều khiển quạt trần lỗi, vô hiệu hóa hàng loạt smartkey |
| 27 | `vnexpress_sohoa|kw=False` | 2026-07 | **OUTSIDE_DOMAIN** | `False` | `True` | `partners_with`, `works_at` | Ra mắt mạng lưới kết nối chuyên gia toàn cầu tư vấn chính sách Việt Nam |
| 28 | `vnexpress_sohoa|kw=False` | 2026-08 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Vụ nổ bom nguyên tử Hiroshima tạo ra hợp kim chưa từng có |
| 29 | `vnexpress_sohoa|kw=False` | 2025-03 | **OUTSIDE_DOMAIN** | `False` | `True` | `developed_by` | Apple phát triển đồng hồ màn hình gập |
| 30 | `vnexpress_sohoa|kw=False` | 2025-04 | **OUTSIDE_DOMAIN** | `False` | `True` | `developed_by`, `integrated_into` | Apple Maps hỗ trợ đầy đủ tính năng chỉ đường ở Việt Nam |
| 31 | `tuoitre_congnghe|kw=True` | 2026-01 | **PENDING** | `None` | `True` | `works_at` | Lỗ hổng nào của tổ chức, doanh nghiệp mà tin tặc nhắm tới trong năm 2026? |
| 32 | `tuoitre_congnghe|kw=True` | 2026-02 | **PENDING** | `None` | `None` | — | Viettel sắp công bố về tương lai công nghệ tại Hội nghị Di động Thế giới 2026 |
| 33 | `tuoitre_congnghe|kw=True` | 2026-03 | **INCLUDE** | `True` | `True` | `works_at` | Mỹ truy tố 3 người tuồn chip AI Nvidia hàng tỉ USD cho Trung Quốc |
| 34 | `tuoitre_congnghe|kw=True` | 2026-04 | **OUTSIDE_DOMAIN** | `False` | `False` | — | Viettel giành hai giải thưởng quốc tế về phát triển bền vững |
| 35 | `tuoitre_congnghe|kw=True` | 2026-05 | **INCLUDE** | `True` | `True` | `released_by`, `integrated_into`, `partners_with` | Google ra mắt Android 17: AI Gemini tự đặt xe, lọc tin nhắn, chống nghiện lướt mạng xã hội |
| 36 | `tuoitre_congnghe|kw=True` | 2026-06 | **PENDING** | `True` | `None` | — | Hacker 'đánh lừa' AI của Meta, chiếm quyền tài khoản Instagram |
| 37 | `tuoitre_congnghe|kw=True` | 2026-07 | **INCLUDE** | `True` | `True` | `released_by`, `developed_by`, `integrated_into`, `is_CEO_of`, `works_at` | Galaxy Z Fold8, Z Flip8 ra mắt, nhiều ưu đãi đặt trước tại Việt Nam |
| 38 | `tuoitre_congnghe|kw=True` | 2026-08 | **INCLUDE** | `True` | `True` | `developed_by`, `partners_with`, `works_at` | Apple, OpenAI đối đầu vì bí mật thiết bị mới |
| 39 | `tuoitre_congnghe|kw=True` | 2025-03 | **INCLUDE** | `True` | `True` | `works_at` | Dùng AI ghép hình ảnh nhạy cảm để tống tiền |
| 40 | `tuoitre_congnghe|kw=True` | 2025-04 | **PENDING** | `None` | `True` | `is_CEO_of`, `works_at` | Gắn chip để chặn hàng giả, hàng nhái |
| 41 | `tuoitre_congnghe|kw=True` | 2025-05 | **OUTSIDE_DOMAIN** | `False` | `True` | `partners_with` | MobiFone và Vietnam Airlines ưu đãi đặc biệt cho hội viên thân thiết |
| 42 | `tuoitre_congnghe|kw=True` | 2025-06 | **INCLUDE** | `True` | `True` | `developed_by` | AI và tương lai nghề viết: Thay thế con người hay hợp tác? |
| 43 | `tuoitre_congnghe|kw=True` | 2025-07 | **NO_RELEVANT_RELATION** | `True` | `False` | — | Trí tuệ nhân tạo cảnh báo sớm thiên tai |
| 44 | `tuoitre_congnghe|kw=True` | 2025-08 | **INCLUDE** | `True` | `True` | `is_CEO_of`, `works_at` | Kỹ sư Việt giành giải nhất cuộc thi trí tuệ nhân tạo tại Hong Kong |
| 45 | `tuoitre_congnghe|kw=True` | 2025-09 | **INCLUDE** | `True` | `True` | `works_at` | Đức tung siêu máy tính xanh, làm một tỉ tỉ phép tính mỗi giây |
| 46 | `tuoitre_congnghe|kw=False` | 2026-05 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Gần 800 cán bộ TP.HCM tập huấn chuyển đổi số theo hướng thực hành |
| 47 | `tuoitre_congnghe|kw=False` | 2026-06 | **OUTSIDE_DOMAIN** | `False` | `False` | — | Cổ phiếu SpaceX tăng gần 40% sau hai phiên, vốn hóa vượt 2.500 tỉ USD |
| 48 | `tuoitre_congnghe|kw=False` | 2026-07 | **OUTSIDE_DOMAIN** | `False` | `True` | `invested_in` | Mỹ đảo chiều, cho phép nhân viên liên bang tải TikTok trên thiết bị công vụ |
| 49 | `tuoitre_congnghe|kw=False` | 2026-08 | **OUTSIDE_DOMAIN** | `False` | `False` | — | Malaysia 'cấm cửa' người dưới 16 tuổi mở tài khoản mạng |
| 50 | `tuoitre_congnghe|kw=False` | 2025-03 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Tổng Bí thư: Phát triển dữ liệu là cơ hội lịch sử để Việt Nam bứt phá |
| 51 | `tuoitre_congnghe|kw=False` | 2025-04 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Tại sao ông Trump miễn thuế đối ứng với smartphone và loạt đồ điện tử khác? |
| 52 | `tuoitre_congnghe|kw=False` | 2025-05 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | TP.HCM lần đầu vào top 5 hệ sinh thái đổi mới sáng tạo Đông Nam Á |
| 53 | `tuoitre_congnghe|kw=False` | 2025-06 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Luật giúp 'cởi bỏ' vướng mắc cho khoa học công nghệ |
| 54 | `tuoitre_congnghe|kw=False` | 2025-07 | **PENDING** | `None` | `True` | `works_at` | TikTok lại đứng trước nguy cơ dừng hoạt động tại Mỹ |
| 55 | `tuoitre_congnghe|kw=False` | 2025-08 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | Thái Lan chấm dứt kỷ nguyên SIM rác |
| 56 | `tuoitre_congnghe|kw=False` | 2025-09 | **OUTSIDE_DOMAIN** | `False` | `False` | — | Trung Quốc phạt mạng xã hội Tiểu Hồng Thư vì nội dung 'nhảm nhí, tiêu cực' |
| 57 | `tuoitre_congnghe|kw=False` | 2025-10 | **OUTSIDE_DOMAIN** | `False` | `True` | `integrated_into` | Định danh số với ZKP: Xác thực danh tính mà không cần lộ mặt |
| 58 | `tuoitre_congnghe|kw=False` | 2025-11 | **OUTSIDE_DOMAIN** | `False` | `True` | `works_at` | GreenMap - Bản đồ Du lịch Xanh Việt Nam |
| 59 | `tuoitre_congnghe|kw=False` | 2025-12 | **OUTSIDE_DOMAIN** | `False` | `True` | `invested_in`, `works_at` | Zalo 'ép' khách cung cấp thông tin riêng tư: Nhiều câu hỏi cần được trả lời |
| 60 | `tuoitre_congnghe|kw=False` | 2026-01 | **OUTSIDE_DOMAIN** | `False` | `False` | — | Thêm loạt hãng hàng không Hàn Quốc cấm dùng sạc dự phòng trên máy bay |

## Chi tiết từng bài (01–60)

### Bài 01 — Cuộc đua tạo cỗ máy quan trọng hàng đầu thế giới
- **ID:** `bodyvariant_cd6454e9eeea13ae7773243e5b145f9a` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-03`
- **Toàn văn:** [66f1613c5f9ad54915fcea08f9b7caa71c5107c4e60ecd416b3a67b3e30563b3.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/66/66f1613c5f9ad54915fcea08f9b7caa71c5107c4e60ecd416b3a67b3e30563b3.txt) (SHA-256 verified: `66f1613c5f9ad549…`)
- **Quyết định đề xuất:** **`PENDING`** (`review_status=PENDING`)
- **`domain_relevant`:** `None` — Bài viết tập trung vào ngành sản xuất thiết bị quang khắc bán dẫn (ASML EUV, Canon NIL, Nikon, SMEE) và chỉ nhắc thoáng qua GPU huấn luyện AI ở phần mở đầu; ranh giới giữa hạ tầng bán dẫn nói chung và hạ tầng AI còn mơ hồ.
- **`ontology_relation_possible`:** `True` — Có các cặp thực thể rõ ràng cho quan hệ works_at (chuyên gia/lãnh đạo tại tổ chức) và developed_by (hệ thống quang khắc do ASML/Canon phát triển).
- **`relation_ids`:** `works_at`, `developed_by`
- **Bộ ba ứng viên:**
  - `Jeff Koch --works_at--> SemiAnalysis`
  - `Iwamoto Kazunori --works_at--> Canon`
  - `Yasin Ekinci --works_at--> Viện Paul Scherrer`
  - `High-NA EUV --developed_by--> ASML`
- **`pending_reason`:** Ranh giới domain chưa rõ: bài về máy quang khắc bán dẫn nói chung, chỉ nhắc AI mang tính bối cảnh ở một câu.
- **Lưu ý ranh giới / ngữ nghĩa:** Cần chốt tiêu chí liệu thiết bị sản xuất chip bán dẫn thượng nguồn (ASML EUV) có được tính là hạ tầng AI hay không.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[192, 343)` (`c98124d82334…`): "Hầu hết lĩnh vực liên quan đến chip xử lý cao cấp, từ CPU trong máy tính đến GPU để huấn luyện AI đều phụ thuộc vào ASML có trụ sở ở Eindhoven, Hà Lan."
  - `[1785, 1852)` (`d7ce8b5aec41…`): "chuyên gia Jeff Koch của công ty nghiên cứu SemiAnalysis nhận định."

### Bài 02 — Đối thủ của OpenAI ra AI tạo video 'nhất quán' đầu tiên
- **ID:** `bodyvariant_e388c0d415394d478c5be3dffe34a37f` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-04`
- **Toàn văn:** [30267ccdaecaa96ab159304f7f412dc127eeee2e69f74c9588d57c152d8e995e.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/30/30267ccdaecaa96ab159304f7f412dc127eeee2e69f74c9588d57c152d8e995e.txt) (SHA-256 verified: `30267ccdaecaa96a…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết nói trực tiếp về mô hình AI tạo video Gen-4 của Runway và so sánh với OpenAI Sora.
- **`ontology_relation_possible`:** `True` — Có đầy đủ quan hệ phát triển/phát hành mô hình AI (developed_by, released_by) và kế nhiệm phiên bản (succeeded_by) giữa Gen-3 Alpha và Gen-4.
- **`relation_ids`:** `developed_by`, `released_by`, `succeeded_by`
- **Bộ ba ứng viên:**
  - `Gen-4 --developed_by--> Runway`
  - `Gen-4 --released_by--> Runway`
  - `Sora --developed_by--> OpenAI`
  - `Gen-3 Alpha --succeeded_by--> Gen-4`
- **Lưu ý ranh giới / ngữ nghĩa:** Trường hợp thuộc miền AI và ontology rất rõ ràng.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[56, 178)` (`f27d0c55133d…`): "Công ty Runway cho biết Gen-4 của họ có thể tạo các cảnh và người nhất quán, điều những mô hình AI trước đó chưa làm được."
  - `[1546, 1650)` (`f25e9e7998cd…`): "Gen-4 được Runway giới thiệu sau một năm ra Gen-3 Alpha, cho phép người dùng tạo video dài hơn một phút."

### Bài 03 — Chiêu lừa qua tin nhắn 'mẹ ơi'
- **ID:** `bodyvariant_bad77db9859cf88a53f4afd60086d2fc` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-05`
- **Toàn văn:** [d15bf1d91516bd08594196d0032257d95b645c22b48f7501822a2f0c0622e6b4.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/d1/d15bf1d91516bd08594196d0032257d95b645c22b48f7501822a2f0c0622e6b4.txt) (SHA-256 verified: `d15bf1d91516bd08…`)
- **Quyết định đề xuất:** **`PENDING`** (`review_status=PENDING`)
- **`domain_relevant`:** `None` — Bài chủ yếu cảnh báo về lừa đảo qua tin nhắn và lừa đảo tình cảm (Pig Butchering), có nhắc đến AI giả giọng và AI quét hồ sơ mạng xã hội như công cụ hỗ trợ lừa đảo nhưng không đề cập mô hình hay sản phẩm AI cụ thể.
- **`ontology_relation_possible`:** `True` — Độc lập với domain, bài có các cặp thực thể Person -> Organization rõ ràng cho quan hệ works_at.
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Chris Ainsley --works_at--> Santander`
  - `Steve Grobman --works_at--> McAfee`
  - `Eder Ribeiro --works_at--> TransUnion`
- **`pending_reason`:** AI chỉ được nhắc ở mức công cụ phụ trợ trong bài cảnh báo lừa đảo tiêu dùng, cần xác định ngưỡng liên quan domain cho chủ đề an ninh mạng/lừa đảo có nhắc AI chung chung.
- **Lưu ý ranh giới / ngữ nghĩa:** Không có thực thể AI cụ thể nào xuất hiện trong các bộ ba quan hệ.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[911, 1039)` (`cc0c82c05b5d…`): "Công nghệ giả giọng AI được khai thác để tạo nội dung thoại WhatsApp và SMS, khiến trò lừa trở nên thuyết phục, khó bị phát hiện"
  - `[1696, 1820)` (`2c8c7d7159e7…`): "Steve Grobman, Giám đốc công nghệ McAfee, cho biết những câu bắt chuyện bâng quơ có thể là khởi đầu cho trò lừa đảo tình cảm"

### Bài 04 — CEO Salesforce: 'AI đang đảm nhiệm 30% công việc của công ty'
- **ID:** `bodyvariant_ef1a9de92c8a133694035fd5932b2db3` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-06`
- **Toàn văn:** [a1f3feae73c9bd90b15b86b986e262bf3ccd6721dc4ee232f08abe1d801d2543.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/a1/a1f3feae73c9bd90b15b86b986e262bf3ccd6721dc4ee232f08abe1d801d2543.txt) (SHA-256 verified: `a1f3feae73c9bd90…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết tập trung vào việc ứng dụng AI và tác nhân AI (Agent Force) tại Salesforce cùng tác động đến nhân sự trong ngành công nghệ.
- **`ontology_relation_possible`:** `True` — Có các quan hệ lãnh đạo rõ ràng (is_CEO_of) và quan hệ phát triển sản phẩm AI (developed_by) cho Agent Force của Salesforce.
- **`relation_ids`:** `is_CEO_of`, `developed_by`
- **Bộ ba ứng viên:**
  - `Marc Benioff --is_CEO_of--> Salesforce`
  - `Sebastian Siemiatkowski --is_CEO_of--> Klarna`
  - `Andy Jassy --is_CEO_of--> Amazon`
  - `Agent Force --developed_by--> Salesforce`
- **Lưu ý ranh giới / ngữ nghĩa:** Thuộc miền AI doanh nghiệp và có đủ thực thể/quan hệ hợp lệ.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[62, 201)` (`426fe32b90c2…`): "Marc Benioff, CEO của Salesforce, cho biết AI "đang đảm nhiệm 30-50% công việc tại công ty, giúp giảm nhu cầu tuyển dụng và tăng năng suất."
  - `[1365, 1512)` (`6f0b4f49a09f…`): "Salesforce đang phát triển Agent Force - tác nhân AI có thể tùy chỉnh, kết nối với dữ liệu doanh nghiệp và thực hiện tác vụ trong lĩnh vực bán hàng"

### Bài 05 — Robot hình người phản ánh tham vọng AI của Trung Quốc
- **ID:** `bodyvariant_db35bb11dafca98fa6693b4790cb82d0` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-07`
- **Toàn văn:** [31e60abf7785a266c6663771442d82c9720686ae66132f4755c2f3422c8c4057.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/31/31e60abf7785a266c6663771442d82c9720686ae66132f4755c2f3422c8c4057.txt) (SHA-256 verified: `31e60abf7785a266…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết phân tích trực tiếp về Embodied AI, học tăng cường, hội nghị WAIC 2025 và việc tích hợp các mô hình LLM (DeepSeek, Qwen, Doubao) vào robot hình người.
- **`ontology_relation_possible`:** `True` — Có nhiều quan hệ hợp lệ gồm is_CEO_of (lãnh đạo các công ty robot/AI), developed_by (mô hình AI và robot), và works_at (giáo sư đại học).
- **`relation_ids`:** `is_CEO_of`, `developed_by`, `works_at`
- **Bộ ba ứng viên:**
  - `Wang Xingxing --is_CEO_of--> Unitree Robotics`
  - `Wu Changzheng --is_CEO_of--> MagicLab`
  - `Zhang Miao --is_CEO_of--> Casbot`
  - `Qwen --developed_by--> Alibaba`
  - `Doubao --developed_by--> ByteDance`
  - `Claude Sammut --works_at--> Đại học New South Wales`
- **Lưu ý ranh giới / ngữ nghĩa:** Lưu ý: quan hệ integrated_into với DeepSeek/Qwen/Doubao chỉ nêu 'vào sản phẩm' không có tên sản phẩm cụ thể nên không đưa vào relation_ids chính.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[5495, 5621)` (`ad9e7fa56994…`): "CEO MagicLab Wu Changzheng nói, thêm rằng công ty đã tích hợp DeepSeek, Qwen của Alibaba và Doubao của ByteDance vào sản phẩm."
  - `[6694, 6834)` (`154583d92f49…`): "Hồi tháng 5, CEO Unitree Robotics, Wang Xingxing, nhận định thách thức lớn nhất mà nhà sản xuất robot hình người của Trung Quốc phải đối mặt"

### Bài 06 — Liên Hợp Quốc thành lập hội đồng cố vấn về AI
- **ID:** `bodyvariant_97f5c84c9c3d0f0b4ce25e4eef29c724` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-08`
- **Toàn văn:** [e20d07c16154798db79b88a16a721f9b0a330e11d0d20e634d56e25d58808d97.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/e2/e20d07c16154798db79b88a16a721f9b0a330e11d0d20e634d56e25d58808d97.txt) (SHA-256 verified: `e20d07c16154798d…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết nói trực tiếp về quản trị và chính sách AI toàn cầu (Liên Hợp Quốc thành lập Hội đồng Khoa học Quốc tế Độc lập về Trí tuệ nhân tạo).
- **`ontology_relation_possible`:** `True` — Có cặp thực thể Person -> Organization hợp lệ cho quan hệ works_at (Antonio Guterres là Tổng thư ký Liên Hợp Quốc).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Antonio Guterres --works_at--> Liên Hợp Quốc`
- **Lưu ý ranh giới / ngữ nghĩa:** Bài về quản trị AI (AI regulation/governance); quan hệ duy nhất khớp Ontology 2.0 là works_at.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[187, 325)` (`85ccecc925de…`): "Trong nghị quyết thông qua ngày 26/8, Đại hội đồng Liên Hợp Quốc nhất trí thành lập Hội đồng Khoa học Quốc tế Độc lập về Trí tuệ nhân tạo."
  - `[659, 764)` (`10da7578fb70…`): "Tổng thư ký LHQ Antonio Guterres sẽ lựa chọn thành viên cho cơ quan gồm 40 người này, với nhiệm kỳ 3 năm."

### Bài 07 — Giải mã cơ chế hình thành sóng độc
- **ID:** `bodyvariant_c922d609cee538b4a22cfa850d4d5928` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-09`
- **Toàn văn:** [dc6a897e813d6f84a4c711f976a66bd49e3dc04b7175ac07fed20dd17e766a28.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/dc/dc6a897e813d6f84a4c711f976a66bd49e3dc04b7175ac07fed20dd17e766a28.txt) (SHA-256 verified: `dc6a897e813d6f84…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết thuộc lĩnh vực hải dương học/vật lý đại dương về cơ chế hình thành sóng độc ở Biển Bắc; học máy chỉ được nhắc thoáng qua trong một câu cuối như công cụ phân tích dữ liệu sóng.
- **`ontology_relation_possible`:** `True` — Độc lập với domain, bài có quan hệ works_at rõ ràng giữa nhà nghiên cứu Francesco Fedele và Viện Công nghệ Georgia.
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Francesco Fedele --works_at--> Viện Công nghệ Georgia`
- **Lưu ý ranh giới / ngữ nghĩa:** Nằm ngoài miền AI/công nghệ số dù có từ khóa 'học máy' xuất hiện một lần ở cuối bài.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[915, 1059)` (`a787479ffcb8…`): "Theo Francesco Fedele, phó giáo sư ngành Kỹ thuật dân dụng và môi trường thuộc Viện Công nghệ Georgia, dữ liệu xác nhận mô tả của những thủy thủ"
  - `[3015, 3159)` (`fa35ff75f428…`): "Hiện nay, Fedele đang sử dụng học máy để rà soát dữ liệu sóng trong hàng thập kỷ, huấn luyện thuật toán nhằm phát hiện những sự kết hợp khó thấy"

### Bài 08 — Meta tiếp tục lôi kéo các nhà sáng lập startup AI
- **ID:** `bodyvariant_13a900f70d6b3866dfd28e49c4056477` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-10`
- **Toàn văn:** [9e5cbffca62f321fd4d876cfae827f6e990224af8b5c3a1175cf26d98ea71b56.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/9e/9e5cbffca62f321fd4d876cfae827f6e990224af8b5c3a1175cf26d98ea71b56.txt) (SHA-256 verified: `9e5cbffca62f321f…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết nói trực tiếp về cuộc đua nhân tài và đầu tư giữa các công ty AI (Meta, Thinking Machines Lab, OpenAI, Scale AI, Anthropic, DeepMind).
- **`ontology_relation_possible`:** `True` — Có nhiều quan hệ rõ ràng: works_at (nhà nghiên cứu/nhà sáng lập tại các công ty AI), is_CEO_of (Mark Zuckerberg, Alexandr Wang), và invested_in (Meta mua 49% cổ phần Scale AI).
- **`relation_ids`:** `works_at`, `is_CEO_of`, `invested_in`
- **Bộ ba ứng viên:**
  - `Andrew Tulloch --works_at--> Meta`
  - `Andrew Tulloch --works_at--> Thinking Machines Lab (former)`
  - `Mark Zuckerberg --is_CEO_of--> Meta`
  - `Alexandr Wang --is_CEO_of--> Scale AI`
  - `Meta --invested_in--> Scale AI (49% stake)`
- **Lưu ý ranh giới / ngữ nghĩa:** Thuộc miền công ty/nhân sự AI với nhiều thực thể và quan hệ cốt lõi. Lưu ý mua 49% cổ phần là invested_in chứ không phải acquired_by.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[50, 164)` (`484bf36f4a44…`): "Startup Thinking Machines Lab xác nhận nhà đồng sáng lập Andrew Tulloch đã rời công ty để quay về công ty cũ Meta."
  - `[1231, 1352)` (`91e051ad2292…`): "Tháng 6, công ty chi 14,3 tỷ USD mua 49% cổ phần của Scale AI và chiêu mộ thành công nhà sáng lập kiêm CEO Alexandr Wang."

### Bài 09 — 'Vibe coding' trở thành Từ của năm 2025
- **ID:** `bodyvariant_2ea7bb1f4b835a97af629e2712a74a7d` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-11`
- **Toàn văn:** [7640aa6760d771cba979b3595709453c054d0ca7f760bc4812257c73401bbaa7.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/76/7640aa6760d771cba979b3595709453c054d0ca7f760bc4812257c73401bbaa7.txt) (SHA-256 verified: `7640aa6760d771cb…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết xoay quanh thuật ngữ 'vibe coding' (lập trình với hỗ trợ AI bằng ngôn ngữ tự nhiên) và các thuật ngữ gắn với AI trong năm 2025.
- **`ontology_relation_possible`:** `True` — Có quan hệ works_at (Andrej Karpathy từng làm tại Tesla và OpenAI) và is_CEO_of (Alex Beecroft là Giám đốc điều hành Collins).
- **`relation_ids`:** `works_at`, `is_CEO_of`
- **Bộ ba ứng viên:**
  - `Andrej Karpathy --works_at--> Tesla (former)`
  - `Andrej Karpathy --works_at--> OpenAI (former)`
  - `Alex Beecroft --is_CEO_of--> Collins`
- **Lưu ý ranh giới / ngữ nghĩa:** Nội dung văn hóa - ngôn ngữ nhưng chủ đề chính là lập trình bằng AI và hệ sinh thái AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[174, 298)` (`b1c1ac88c6d3…`): "Theo định nghĩa của từ điển Collins, vibe coding là việc sử dụng AI hỗ trợ viết mã máy tính, ra lệnh bằng ngôn ngữ tự nhiên."
  - `[430, 527)` (`d8d2414be55d…`): "Thuật ngữ này do Andrej Karpathy, cựu giám đốc AI tại Tesla và kỹ sư sáng lập tại OpenAI, đặt ra."
  - `[962, 1040)` (`f096b8fdcdf2…`): "Alex Beecroft, Giám đốc điều hành Collins, cho biết trong thông báo ngày 6/11:"

### Bài 10 — 'Hỗ trợ Cần Thơ phát triển Trung tâm Đổi mới sáng tạo cấp vùng'
- **ID:** `bodyvariant_2664d6abf33f871d03d40f118835266a` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2025-12`
- **Toàn văn:** [3e21a80a57ae58704f4d8725778ad22309f59ac09cbcb32c3bdeff5b8e865f8d.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/3e/3e21a80a57ae58704f4d8725778ad22309f59ac09cbcb32c3bdeff5b8e865f8d.txt) (SHA-256 verified: `3e21a80a57ae5870…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết đưa tin về chính sách phát triển Trung tâm Đổi mới sáng tạo vùng ĐBSCL và sự kiện CASTID 2025 tại Cần Thơ; AI chỉ được liệt kê lướt qua cùng nhiều lĩnh vực khác ở hai câu cuối.
- **`ontology_relation_possible`:** `True` — Độc lập với domain, bài có các cặp thực thể Person -> Organization cho quan hệ works_at (lãnh đạo bộ và địa phương).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Phạm Đức Long --works_at--> Bộ Khoa học và Công nghệ`
  - `Trương Cảnh Tuyên --works_at--> UBND TP Cần Thơ`
- **Lưu ý ranh giới / ngữ nghĩa:** Tin hành chính - đổi mới sáng tạo địa phương, không tập trung vào AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[236, 414)` (`795605da10a9…`): "Thông tin được Thứ trưởng Khoa học và Công nghệ Phạm Đức Long nêu tại lễ khai mạc Tuần lễ Khoa học công nghệ, đổi mới sáng tạo và chuyển đổi số TP Cần Thơ năm 2025 (CASTID 2025)."
  - `[3345, 3458)` (`2d30fa25fbf6…`): "cùng các phiên thảo luận về trí tuệ nhân tạo (AI) và phát triển nguồn nhân lực khoa học công nghệ chất lượng cao."

### Bài 11 — Mark Zuckerberg: Khó hình dung tương lai thiếu kính AI
- **ID:** `bodyvariant_018af6762ece7fcb72cf3e2f88a62424` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2026-01`
- **Toàn văn:** [c9adc87c46f3d771b0ac7e50e51b7b61ce62ec8cd64aa200084d3d47dcef3e1e.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/c9/c9adc87c46f3d771b0ac7e50e51b7b61ce62ec8cd64aa200084d3d47dcef3e1e.txt) (SHA-256 verified: `c9adc87c46f3d771…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết tập trung trực tiếp vào phần cứng AI (kính tích hợp AI, thiết bị đeo AI) của Meta, Google, Apple, OpenAI và Samsung.
- **`ontology_relation_possible`:** `True` — Bài có các thực thể có tên rõ ràng cho quan hệ lãnh đạo (Mark Zuckerberg - Meta), hợp tác doanh nghiệp (Google - Warby Parker, Meta - Oakley) và phát triển/ra mắt sản phẩm (Meta Rayban - Meta).
- **`relation_ids`:** `is_CEO_of`, `partners_with`, `released_by`, `developed_by`
- **Bộ ba ứng viên:**
  - `Mark Zuckerberg --is_CEO_of--> Meta`
  - `Google --partners_with--> Warby Parker`
  - `Meta --partners_with--> Oakley`
  - `Meta Rayban --released_by--> Meta`
  - `Vision Pro --developed_by--> Apple`
- **Lưu ý ranh giới / ngữ nghĩa:** Rõ ràng thuộc miền AI (phần cứng AI) và có nhiều quan hệ hợp lệ trong Ontology 2.0.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[55, 195)` (`90107bbbffaf…`): "CEO Meta Mark Zuckerberg tin kính tích hợp AI sẽ sớm thay thế kính truyền thống, tương tự cách smartphone từng khai tử điện thoại phổ thông."
  - `[1343, 1474)` (`e4c592791cde…`): "Google dự kiến ra mắt kính thông minh mới trong năm nay sau vụ hợp tác trị giá 150 triệu USD với thương hiệu kính mắt Warby Parker."

### Bài 12 — Sam Altman phản bác AI ngốn năng lượng
- **ID:** `bodyvariant_7ec2f8090a35e0db9475fec89f4578f4` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2026-02`
- **Toàn văn:** [93bd5a01d7d4b68b486191780094463b5f5d1babe00eeb7fcc05946ccce301b7.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/93/93bd5a01d7d4b68b486191780094463b5f5d1babe00eeb7fcc05946ccce301b7.txt) (SHA-256 verified: `93bd5a01d7d4b68b…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết bàn trực tiếp về mức tiêu thụ năng lượng khi huấn luyện, suy luận mô hình AI (ChatGPT) và hạ tầng trung tâm dữ liệu cho AI tạo sinh.
- **`ontology_relation_possible`:** `True` — Bài nêu rõ chức danh CEO OpenAI của Sam Altman, thỏa mãn quan hệ is_CEO_of.
- **`relation_ids`:** `is_CEO_of`
- **Bộ ba ứng viên:**
  - `Sam Altman --is_CEO_of--> OpenAI`
- **Lưu ý ranh giới / ngữ nghĩa:** Rõ ràng thuộc miền AI và hạ tầng trung tâm dữ liệu AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[1181, 1357)` (`90d3801e233f…`): "CEO OpenAI Sam Altman. Ảnh: The Indian Express Tại sự kiện, Altman cũng nhận câu hỏi rằng mỗi truy vấn ChatGPT hiện sử dụng lượng năng lượng tương đương với 1,5 lần sạc iPhone."
  - `[2175, 2318)` (`74d124604294…`): "Thực tế, mức tiêu thụ năng lượng của các trung tâm dữ liệu đang trở thành chủ đề quan trọng những năm gần đây khi làn sóng AI tạo sinh bùng nổ."

### Bài 13 — Đề xuất 84 công nghệ cao ưu tiên đầu tư phát triển
- **ID:** `bodyvariant_63c45012c12c5dc66765f45796bca293` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2026-03`
- **Toàn văn:** [9e6b894e3de5736aa26c4fca0d4f7143021d35887970aea3e6ee8c11c16e268e.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/9e/9e6b894e3de5736aa26c4fca0d4f7143021d35887970aea3e6ee8c11c16e268e.txt) (SHA-256 verified: `9e6b894e3de5736a…`)
- **Quyết định đề xuất:** **`NO_RELEVANT_RELATION`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết về chính sách/quy định ưu tiên công nghệ cao và công nghệ chiến lược của Bộ Khoa học và Công nghệ, xếp AI, mô hình ngôn ngữ lớn tiếng Việt, trợ lý ảo và chip AI ở nhóm trọng tâm.
- **`ontology_relation_possible`:** `False` — Bài chỉ liệt kê danh mục công nghệ và sản phẩm chiến lược ở mức khái niệm chung, không có cặp thực thể cụ thể (Person/Organization/Product/AI_Model) thỏa mãn 11 quan hệ của Ontology 2.0.
- **Lưu ý ranh giới / ngữ nghĩa:** Chú thích ảnh có nhắc 'Robot VinMotion do doanh nghiệp trong nước phát triển' nhưng 'doanh nghiệp trong nước' không phải thực thể Organization định danh.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[547, 695)` (`7c31748c0a84…`): "Các công nghệ nền tảng như trí tuệ nhân tạo (AI), Internet vạn vật (IoT) dữ liệu lớn và phân tích dữ liệu được xếp ở top đầu trong danh mục dự thảo."
  - `[3706, 3854)` (`d34291e9842e…`): "Các sản phẩm công nghệ chiến lược tiêu biểu được nhắc tới gồm mô hình ngôn ngữ lớn tiếng Việt, trợ lý ảo, robot di động tự hành, chip AI và chip IoT"

### Bài 14 — Chủ tịch Samsung SEAO: Thị trường TV cạnh tranh nhất từ trước đến nay
- **ID:** `bodyvariant_a4122458194ed21ca0a45c4416e11ba0` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2026-04`
- **Toàn văn:** [fdc08e4d415942a2243ed4d4a154bd7dc9e807b8ec59f157973747c024e473a5.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/fd/fdc08e4d415942a2243ed4d4a154bd7dc9e807b8ec59f157973747c024e473a5.txt) (SHA-256 verified: `fdc08e4d415942a2…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài phỏng vấn tập trung vào chiến lược lấy AI làm trung tâm cho TV Samsung năm 2026, bao gồm nền tảng Vision AI Companion (VAC) và các tính năng AI Upscaling, AI Soccer Mode, AI Sound Controller.
- **`ontology_relation_possible`:** `True` — Bài nêu rõ chức danh CEO Samsung Electronics SEAO của ông CU Kim, Samsung phát triển các tính năng AI và tích hợp nền tảng Vision AI Companion vào dòng TV 2026.
- **`relation_ids`:** `is_CEO_of`, `developed_by`, `integrated_into`
- **Bộ ba ứng viên:**
  - `CU Kim --is_CEO_of--> Samsung Electronics SEAO (regional scope)`
  - `AI Upscaling --developed_by--> Samsung`
  - `AI Soccer Mode --developed_by--> Samsung`
  - `AI Sound Controller --developed_by--> Samsung`
  - `Vision AI Companion --integrated_into--> TV Samsung 2026 (planned/announced)`
- **Lưu ý ranh giới / ngữ nghĩa:** Nội dung giao thoa điện tử tiêu dùng và sản phẩm tích hợp AI, nhưng phần chiến lược AI và nền tảng VAC chiếm trọng tâm rõ rệt. Lưu ý phạm vi CEO là khu vực SEAO.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[238, 403)` (`77bf46462114…`): "Thông tin được ông CU Kim, Chủ tịch kiêm CEO Samsung Electronics khu vực Đông Nam Á và châu Đại Dương (SEAO), nêu trong buổi trao đổi với VnExpress dịp cuối tháng 4."
  - `[3705, 3872)` (`854f9c7c9ea5…`): "Toàn bộ sản phẩm 2026 sẽ tích hợp Vision AI Companion (VAC), nền tảng thông minh mới được thiết kế giúp TV trở nên trực quan, có khả năng tương tác và cá nhân hóa hơn."

### Bài 15 — Siêu du thuyền của Mark Zuckerberg gây bất bình
- **ID:** `bodyvariant_ba9eb366de0990d5a7fc94095f6bbb41` | **Tầng:** `vnexpress_sohoa|kw=True` | **Tháng:** `2026-05`
- **Toàn văn:** [b58801e2bbc4d123cfc307a01e1afe42fd1ef1ccc42acb953e062ad6390bf3b5.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/b5/b58801e2bbc4d123cfc307a01e1afe42fd1ef1ccc42acb953e062ad6390bf3b5.txt) (SHA-256 verified: `b58801e2bbc4d123…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết chủ yếu nói về phản ứng dư luận trước siêu du thuyền Launchpad của Mark Zuckerberg và đợt sa thải tại Meta; AI chỉ được nhắc thoáng qua một lần như bối cảnh điều chuyển nhân sự.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập về quan hệ: bài có cặp thực thể hợp lệ is_CEO_of (Mark Zuckerberg - Meta) và works_at (Lewis Kamb - NBC News/Axios/Seattle Times).
- **`relation_ids`:** `is_CEO_of`, `works_at`
- **Bộ ba ứng viên:**
  - `Mark Zuckerberg --is_CEO_of--> Meta`
  - `Lewis Kamb --works_at--> NBC News`
- **Lưu ý ranh giới / ngữ nghĩa:** Nhắc tới AI mang tính bối cảnh phụ (incidental), chủ đề chính là đời tư tỷ phú và tranh cãi sa thải.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[48, 201)` (`8f408fcf503e…`): "Việc Zuckerberg phô trương siêu du thuyền 300 triệu USD tại cảng Seattle trong bối cảnh Meta vừa cắt giảm hàng nghìn việc làm khiến một số người bức xúc."
  - `[467, 644)` (`adcefaaaed8b…`): "siêu du thuyền xuất hiện giữa lúc Meta tiến hành đợt sa thải quy mô lớn khiến hơn 8.000 người mất việc và 7.000 nhân viên khác được điều chuyển sang các vị trí liên quan đến AI."

### Bài 16 — Kỳ vọng của Trung Quốc về siêu đập thủy điện ở Tây Tạng
- **ID:** `bodyvariant_184f8e37dfd762ca91e56932462b8704` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2025-08`
- **Toàn văn:** [97d3e0b75d187e3e62e9c49ec311f2befecf8205f2b5a3ef114bc83c83f9f4b8.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/97/97d3e0b75d187e3e62e9c49ec311f2befecf8205f2b5a3ef114bc83c83f9f4b8.txt) (SHA-256 verified: `97d3e0b75d187e3e…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về hạ tầng thủy điện, năng lượng và địa chính trị tại Tây Tạng (Trung Quốc - Ấn Độ - Bangladesh), hoàn toàn không liên quan đến AI hay công nghệ số.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập về quan hệ: bài có các cặp Person -> Organization thỏa mãn works_at (Mark Giordano - Đại học Georgetown, Ruth Gamble - Đại học La Trobe, Quách Gia Côn - Bộ Ngoại giao Trung Quốc).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Mark Giordano --works_at--> Đại học Georgetown`
  - `Ruth Gamble --works_at--> Đại học La Trobe`
  - `Quách Gia Côn --works_at--> Bộ Ngoại giao Trung Quốc`
- **Lưu ý ranh giới / ngữ nghĩa:** Hoàn toàn ngoài miền AI/công nghệ số.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[56, 217)` (`4f5488a25da1…`): "Trung Quốc kỳ vọng đập thủy điện lớn nhất thế giới trên sông Nhã Lỗ Tạng Bố ở Tây Tạng có thể giúp nước này tự chủ năng lượng, song cũng đối mặt nhiều hoài nghi."
  - `[2737, 2838)` (`0fa3340554c8…`): ""Con đập không lấy nước ra khỏi sông", Mark Giordano, giáo sư địa lý tại Đại học Georgetown, cho hay."

### Bài 17 — Giá iPhone 17 tại Việt Nam xếp thứ bao nhiêu thế giới?
- **ID:** `bodyvariant_af989b9edb7217bfd233bfe6921eab9f` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2025-09`
- **Toàn văn:** [24be28cb97ec6e61f2a888ad9239b0b0d0b7f15d925c68c212f5eee79a8d6b16.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/24/24be28cb97ec6e61f2a888ad9239b0b0d0b7f15d925c68c212f5eee79a8d6b16.txt) (SHA-256 verified: `24be28cb97ec6e61…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết chỉ xếp hạng giá bán lẻ iPhone 17 và iPhone Air tại Việt Nam so với các thị trường khác, không đề cập đến AI/ML hay công nghệ AI.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập về quan hệ: bài nêu sản phẩm iPhone 17, iPhone Air và Apple Store Online do Apple công bố/ra mắt, thỏa mãn released_by.
- **`relation_ids`:** `released_by`
- **Bộ ba ứng viên:**
  - `iPhone 17 --released_by--> Apple`
  - `iPhone Air --released_by--> Apple`
  - `Apple Store Online --released_by--> Apple`
- **Lưu ý ranh giới / ngữ nghĩa:** Tin thị trường bán lẻ thiết bị tiêu dùng thuần túy, không có yếu tố AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[214, 330)` (`8fef6ac9fbd1…`): "Giá iPhone 17 và iPhone Air chính hãng được trang Nukeni xếp hạng dựa trên thông tin công bố trên website của Apple."
  - `[55, 213)` (`9f11c2a67693…`): "Trong năm thứ ba Việt Nam có Apple Store Online và lần đầu thuộc nhóm thị trường bán đợt đầu, giá iPhone 17 trong nước không chênh lệch nhiều so với thế giới."

### Bài 18 — Robot hình người có thể chịu mọi điều kiện thời tiết
- **ID:** `bodyvariant_07631ea26e71227fdb37dc2cec498287` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2025-10`
- **Toàn văn:** [c87286ab98d2c06ecd9f8e0f30e939ccbe9ae2cae673eec152dd2f591636577f.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/c8/c87286ab98d2c06ecd9f8e0f30e939ccbe9ae2cae673eec152dd2f591636577f.txt) (SHA-256 verified: `c87286ab98d2c06e…`)
- **Quyết định đề xuất:** **`PENDING`** (`review_status=PENDING`)
- **`domain_relevant`:** `None` — Vùng biên giữa robot công nghiệp/hình người nói chung và hệ thống AI: bài mô tả năng lực tính toán 275 TOPS, cảm biến LiDAR, nhận thức và điều chỉnh cử động thời gian thực nhưng không nhắc tường minh đến AI/ML.
- **`ontology_relation_possible`:** `True` — Bài có các cặp thực thể rõ ràng cho developed_by/released_by (DR02 và Jueying của Deep Robotics) và works_at (Li Chang-bo tại Deep Robotics).
- **`relation_ids`:** `developed_by`, `released_by`, `works_at`
- **Bộ ba ứng viên:**
  - `DR02 --developed_by--> Deep Robotics`
  - `DR02 --released_by--> Deep Robotics`
  - `Jueying --developed_by--> Deep Robotics`
  - `Li Chang-bo --works_at--> Deep Robotics`
- **`pending_reason`:** Bài về robot hình người công nghiệp có năng lực tính toán 275 TOPS và nhận thức thời gian thực nhưng không đề cập tường minh tới AI/ML; cần quyết định ranh giới miền cho robotics không nêu rõ AI.
- **Lưu ý ranh giới / ngữ nghĩa:** Thuộc nhóm ngoại lệ ranh giới điển hình (general robotics without explicit AI).
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[306, 447)` (`1f0574e8d1d2…`): "Interesting Engineering hôm 10/10 đưa tin công ty công nghệ Deep Robotics có trụ sở ở Hàng Châu, Trung Quốc, giới thiệu robot hình người DR02"
  - `[1266, 1442)` (`f055a00ea76c…`): "Theo Deep Robotics, DR02 có sức mạnh tính toán 275 TOPS (tức 275 nghìn tỷ phép tính mỗi giây) và trang bị bộ cảm biến cao cấp bao gồm LiDAR, cảm biến độ sâu và camera góc rộng."

### Bài 19 — Bệ phóng duy nhất của Nga cho phi hành gia bị hư hại
- **ID:** `bodyvariant_c3de65c8644736e7b391f47848805abe` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2025-11`
- **Toàn văn:** [878f773bc2baf9407c579481a4bf9dd7f1e75913036d8c9a3dfdc202b46debf4.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/87/878f773bc2baf9407c579481a4bf9dd7f1e75913036d8c9a3dfdc202b46debf4.txt) (SHA-256 verified: `878f773bc2baf940…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về sự cố kỹ thuật bệ phóng tên lửa Soyuz lên trạm ISS của Nga, thuộc lĩnh vực hàng không vũ trụ và hoàn toàn không liên quan đến AI.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập về quan hệ: bài nêu rõ các phi hành gia trực thuộc Roscosmos và NASA, thỏa mãn quan hệ works_at.
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Sergey Kud-Sverchkov --works_at--> Roscosmos`
  - `Sergei Mikaev --works_at--> Roscosmos`
  - `Chris Williams --works_at--> NASA`
- **Lưu ý ranh giới / ngữ nghĩa:** Hoàn toàn ngoài miền AI/công nghệ số.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[53, 193)` (`a6d0116d8990…`): "Cơ quan vũ trụ Nga Roscosmos xác nhận vụ phóng tàu chở người lên Trạm Vũ trụ Quốc tế (ISS) hôm 27/11 thành công nhưng khiến bệ phóng hư hại."
  - `[322, 428)` (`e9d6cf2bda66…`): "đưa ba phi hành gia Sergey Kud-Sverchkov, Sergei Mikaev (Roscosmos) và Chris Williams (NASA) lên trạm ISS."

### Bài 20 — Các nhà mạng Việt Nam triển khai 5G đến đâu?
- **ID:** `bodyvariant_d149d922ef818122e909f906046c4eca` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2025-12`
- **Toàn văn:** [3231bcacb2067619dd53a65bd00c6b5f317f5525d6aaa0cefa25d2a7621a6348.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/32/3231bcacb2067619dd53a65bd00c6b5f317f5525d6aaa0cefa25d2a7621a6348.txt) (SHA-256 verified: `3231bcacb2067619…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về tiến độ phủ sóng và thương mại hóa hạ tầng viễn thông 5G của các nhà mạng Việt Nam, không đề cập đến AI/ML hay hạ tầng AI.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập về quan hệ: bài có nhiều cặp nhân sự - tổ chức hợp lệ cho quan hệ works_at (VNPT, MobiFone, Viettel Telecom, Cục Viễn thông).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Nguyễn Quốc Khánh --works_at--> VNPT`
  - `Nguyễn Tuấn Huy --works_at--> MobiFone`
  - `Nguyễn Hà Thành --works_at--> Viettel Telecom`
  - `Nguyễn Anh Cương --works_at--> Cục Viễn thông`
- **Lưu ý ranh giới / ngữ nghĩa:** Tin hạ tầng viễn thông 5G thuần túy, không có nội dung về AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[45, 160)` (`5c669f3b95c7…`): "Sau một năm thương mại hóa 5G, Việt Nam cơ bản hình thành hạ tầng mạng lưới, giúp tốc độ Internet di động tăng vọt."
  - `[1982, 2096)` (`89e25fa70136…`): "Theo bà Nguyễn Hà Thành, Phó tổng giám đốc Viettel Telecom, thách thức triển khai 5G hiện không còn nằm ở hạ tầng."

### Bài 21 — Rà soát các sáng kiến trọng điểm trước thềm ADGSOM 6
- **ID:** `bodyvariant_bd7efb9150de4038df5f1b6acd9616ad` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2026-01`
- **Toàn văn:** [5ade72b23338be21a23b1400cfc352001f5c8184eaae86d0b6837089f8bb64ec.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/5a/5ade72b23338be21a23b1400cfc352001f5c8184eaae86d0b6837089f8bb64ec.txt) (SHA-256 verified: `5ade72b23338be21…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết đưa tin về phiên họp chuẩn bị Hội nghị Quan chức Cấp cao Số ASEAN (ADGSOM 6) và Kế hoạch Tổng thể Số ASEAN (ADM), tập trung vào hợp tác chuyển đổi số chung, không đề cập trực tiếp tới AI/ML/LLM/GenAI.
- **`ontology_relation_possible`:** `False` — Không có cặp thực thể cụ thể phù hợp với 11 quan hệ Ontology 2.0 (chỉ nêu trao đổi đa phương chung giữa Ban Thư ký ASEAN và các quốc gia thành viên).
- **Lưu ý ranh giới / ngữ nghĩa:** Nhắc đến quản trị nền tảng số và công nghệ mới nói chung nhưng không có nội dung về AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[53, 175)` (`f4fef7402581…`): "Sáng 12/1, phiên họp nhóm công tác chuẩn bị cho Hội nghị Quan chức Cấp cao Số ASEAN (ADGSOM) lần thứ 6 diễn ra tại Hà Nội."

### Bài 22 — Vùng nước trong xanh nhất thế giới
- **ID:** `bodyvariant_d1ea9aa320f35106006eb6d4eaa45a68` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2026-02`
- **Toàn văn:** [96325ee520b4823a98c30a373a4f1d0d75270dcdfedb54dfa4da15d97631ed66.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/96/96325ee520b4823a98c30a373a4f1d0d75270dcdfedb54dfa4da15d97631ed66.txt) (SHA-256 verified: `96325ee520b4823a…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài khoa học tự nhiên giải thích độ trong của hồ nước ngọt Rotomairewhenua và các vùng nước mặn trên thế giới, hoàn toàn không liên quan đến AI hay công nghệ số.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập có quan hệ works_at rõ ràng giữa các nhà khoa học (Rob Davies-Colley, Phil Novis) với tổ chức nghiên cứu (NIWA, Landcare Research).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Rob Davies-Colley --works_at--> NIWA`
  - `Phil Novis --works_at--> Landcare Research`
- **Lưu ý ranh giới / ngữ nghĩa:** Bài thuộc mảng khoa học tự nhiên trong chuyên mục Số Hóa, ngoài miền AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[35, 167)` (`8c69b67d9796…`): "Hồ Rotomairewhenua thường được coi là vùng nước ngọt trong xanh nhất, trong khi "ngôi vị số một" của vùng nước mặn khó xác định hơn."
  - `[2710, 2851)` (`281793e1dab7…`): "Theo Phil Novis, nhà khoa học cấp cao chuyên nghiên cứu tảo tại viện môi trường Landcare Research, lindavia là sinh vật xâm lấn ở New Zealand"

### Bài 23 — Trung Quốc phát triển sợi carbon mỏng bằng 1/10 sợi tóc
- **ID:** `bodyvariant_a8baca44f20de5c25003bb8e6b0760c7` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2026-03`
- **Toàn văn:** [19ee2f076d2427dc3705532c22262c99e6552e0099bdb89ecf55349ecc7aec59.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/19/19ee2f076d2427dc3705532c22262c99e6552e0099bdb89ecf55349ecc7aec59.txt) (SHA-256 verified: `19ee2f076d2427dc…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về khoa học vật liệu (sợi carbon T1200 của CNBM và ứng dụng trên tên lửa Weiguang-1), không liên quan đến AI/ML/LLM hay công nghệ số.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập có các quan hệ developed_by (T1200 -> CNBM, Weiguang-1 -> Welight Technology), succeeded_by (T1100 -> T1200) và works_at (Chen Qiufei -> Công ty Sợi Carbon Zhongfu Shenying).
- **`relation_ids`:** `developed_by`, `succeeded_by`, `works_at`
- **Bộ ba ứng viên:**
  - `Sợi carbon T1200 --developed_by--> CNBM`
  - `T1100 --succeeded_by--> T1200`
  - `Chen Qiufei --works_at--> Công ty Sợi Carbon Zhongfu Shenying`
  - `Weiguang-1 --developed_by--> Welight Technology`
- **Lưu ý ranh giới / ngữ nghĩa:** Chỉ nhắc thoáng qua 'robot hình người' như một ngành ứng dụng tiềm năng của sợi carbon, không có nội dung về AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[56, 170)` (`d547f29efc76…`): "Tập đoàn Vật liệu Xây dựng Quốc gia Trung Quốc (CNBM) chế tạo sợi carbon bền hơn thép nhưng mỏng bằng 1/10 sợi tóc"
  - `[1149, 1280)` (`5fac8959f872…`): "Chen Qiufei, trưởng bộ phận nghiên cứu và phát triển sợi carbon T1200 tại Công ty Sợi Carbon Zhongfu Shenying thuộc CNBM, cho biết."

### Bài 24 — Gần 40 nhà khoa học thảo luận về quang tử ASEAN
- **ID:** `bodyvariant_de679d17bbe408ca31e8974b25d2c27c` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2026-04`
- **Toàn văn:** [8ee723045cf5227b52fd0f41a73162b55720176e98a7bc78af8d60556978f63d.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/8e/8ee723045cf5227b52fd0f41a73162b55720176e98a7bc78af8d60556978f63d.txt) (SHA-256 verified: `8ee723045cf5227b…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về hội thảo khoa học lĩnh vực quang tử học và tương tác ánh sáng - vật chất tại ICISE, không liên quan đến AI/ML/LLM/GenAI.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập có quan hệ partners_with giữa các tổ chức phối hợp tổ chức hội thảo (ICISE, Hội Khoa học Gặp gỡ Việt Nam, École Centrale de Lyon, Trường Kỹ thuật Điện và Điện tử - NTU).
- **`relation_ids`:** `partners_with`
- **Bộ ba ứng viên:**
  - `Trung tâm Quốc tế Khoa học và Giáo dục liên ngành (ICISE) --partners_with--> École Centrale de Lyon (ECL)`
  - `Trung tâm Quốc tế Khoa học và Giáo dục liên ngành (ICISE) --partners_with--> Trường Kỹ thuật Điện và Điện tử (EEE), Đại học Công nghệ Nanyang (NTU)`
- **Lưu ý ranh giới / ngữ nghĩa:** Thuộc lĩnh vực vật lý quang tử và lượng tử cơ bản, ngoài miền AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[233, 392)` (`33295abac809…`): "Ngày 8/4, Hội Khoa học Gặp gỡ Việt Nam; Trung tâm Quốc tế Khoa học và Giáo dục liên ngành (ICISE) phối hợp với École Centrale de Lyon (ECL), Đại học Lyon, Pháp"

### Bài 25 — 'Bốn cùng' của doanh nghiệp để kết quả nghiên cứu ra khỏi phòng thí nghiệm
- **ID:** `bodyvariant_7d181af536cf5051c3ba8c1f00c86f48` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2026-05`
- **Toàn văn:** [3dd1b3fdd32ed4e6d4a2c86a3653a76721597239be5c0d182f9de1ba2c3718bf.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/3d/3dd1b3fdd32ed4e6d4a2c86a3653a76721597239be5c0d182f9de1ba2c3718bf.txt) (SHA-256 verified: `3dd1b3fdd32ed4e6…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về chính sách đổi mới sáng tạo, thương mại hóa kết quả nghiên cứu và quản trị sở hữu trí tuệ nói chung, không đề cập trực tiếp tới AI/ML/LLM/GenAI.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập có quan hệ works_at giữa các lãnh đạo cơ quan khoa học (Trần Hồng Thái, Nguyễn Hữu Cẩn) với đơn vị công tác tương ứng.
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Trần Hồng Thái --works_at--> Viện Hàn lâm Khoa học và Công nghệ Việt Nam`
  - `Nguyễn Hữu Cẩn --works_at--> Viện Sở hữu trí tuệ quốc gia`
- **Lưu ý ranh giới / ngữ nghĩa:** Đề cập rộng đến khoa học công nghệ và sở hữu trí tuệ, không có nội dung riêng về AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[375, 519)` (`55e7d83912fe…`): "GS. TS Trần Hồng Thái, Chủ tịch Viện Hàn lâm Khoa học và Công nghệ Việt Nam cho biết trong bối cảnh mới, giới khoa học và cộng đồng doanh nghiệp"
  - `[3592, 3709)` (`3e346b16da84…`): "TS Nguyễn Hữu Cẩn, quyền Viện trưởng Viện Sở hữu trí tuệ quốc gia - Bộ Khoa học và Công nghệ, nhìn nhận thời gian qua"

### Bài 26 — Điều khiển quạt trần lỗi, vô hiệu hóa hàng loạt smartkey
- **ID:** `bodyvariant_75f7a205a2f94b14af657271b3928aab` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2026-06`
- **Toàn văn:** [fc42b1cf1bf8f755ee2427138544a8a48ada689bff215ec17faf02a36a7ff336.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/fc/fc42b1cf1bf8f755ee2427138544a8a48ada689bff215ec17faf02a36a7ff336.txt) (SHA-256 verified: `fc42b1cf1bf8f755…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về sự cố nhiễu sóng vô tuyến điện tần số 433,918 MHz do điều khiển quạt trần lỗi gây ảnh hưởng smartkey xe cộ, không liên quan đến AI/ML/LLM.
- **`ontology_relation_possible`:** `False` — Không có cặp thực thể hợp lệ nào cho 11 quan hệ Ontology 2.0 (chỉ đề cập Cục Tần số vô tuyến điện xử lý thiết bị dân dụng không rõ thương hiệu).
- **Lưu ý ranh giới / ngữ nghĩa:** Tin sự cố kỹ thuật sóng vô tuyến điện, hoàn toàn ngoài miền AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[65, 226)` (`c3d48ac2e97b…`): "Một điều khiển quạt trần bị lỗi, phát tín hiệu trên tần số 433,918 MHz và gây nhiễu, khiến nhiều ôtô, xe máy dùng khóa thông minh (smartkey) không thể hoạt động."

### Bài 27 — Ra mắt mạng lưới kết nối chuyên gia toàn cầu tư vấn chính sách Việt Nam
- **ID:** `bodyvariant_5cc0ba8d098d88b6ba4ac7bb1c1685a5` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2026-07`
- **Toàn văn:** [ce3bd8e1863c933e8139a3437cd3e434c36bdd63319010ea7f2144e5c3a5e0f9.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ce/ce3bd8e1863c933e8139a3437cd3e434c36bdd63319010ea7f2144e5c3a5e0f9.txt) (SHA-256 verified: `ce3bd8e1863c933e…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về lễ ra mắt mạng lưới tư vấn chính sách VIPL (tập trung vào thể chế tài chính, thị trường vốn, kinh tế số, blockchain và đổi mới sáng tạo), không đề cập trực tiếp tới AI/ML/LLM.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập có quan hệ partners_with giữa ba tổ chức đồng sáng lập VIPL (AVSE Global, GOE Alliance, TBI) và works_at (Nguyễn Mạnh Cường -> UBND TP HCM).
- **`relation_ids`:** `partners_with`, `works_at`
- **Bộ ba ứng viên:**
  - `AVSE Global --partners_with--> GOE Alliance`
  - `AVSE Global --partners_with--> Viện Tony Blair vì Sự thay đổi toàn cầu (TBI)`
  - `Nguyễn Mạnh Cường --works_at--> UBND TP HCM`
- **Lưu ý ranh giới / ngữ nghĩa:** Nhắc đến kinh tế số, blockchain và công nghệ tương lai nói chung, không có nội dung AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[245, 412)` (`d78b20bcf70f…`): "Mạng lưới Vietnam Innovation & Policy Labs (VIPL) được AVSE Global, Liên minh Kinh tế On-Chain Toàn cầu (GOE Alliance) và Viện Tony Blair vì Sự thay đổi toàn cầu (TBI)"

### Bài 28 — Vụ nổ bom nguyên tử Hiroshima tạo ra hợp kim chưa từng có
- **ID:** `bodyvariant_a1b8fa34ff8b1d443dbafc71825e6865` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2026-08`
- **Toàn văn:** [7def314fd286bc3ac1e0f7522e6f5949b592170cec0d1eb1686333205c4ea230.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/7d/7def314fd286bc3ac1e0f7522e6f5949b592170cec0d1eb1686333205c4ea230.txt) (SHA-256 verified: `7def314fd286bc3a…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài khoa học vật liệu và địa chất về phát hiện hợp kim mới trong mảnh hiroshimaite từ vụ nổ bom nguyên tử Hiroshima năm 1945, không liên quan đến AI hay công nghệ số.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập có quan hệ works_at giữa các nhà khoa học (Luca Bindi, Angelo Onate Soto) và trường đại học tương ứng (Đại học Florence, Đại học Concepcion).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Luca Bindi --works_at--> Đại học Florence`
  - `Angelo Onate Soto --works_at--> Đại học Concepcion`
- **Lưu ý ranh giới / ngữ nghĩa:** Bài khoa học vật liệu thuần túy, ngoài miền AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[58, 193)` (`95a68ccaee9c…`): "Các nhà khoa học phát hiện điều kiện nhiệt độ, áp suất đặc biệt của vụ nổ bom nguyên tử Hiroshima năm 1945 tạo ra hợp kim phức tạp mới."
  - `[360, 487)` (`e138621748d6…`): "Luca Bindi, nhà địa chất tại Đại học Florence, cho biết sự kết hợp thành phần và cấu trúc tinh thể này chưa từng được ghi nhận."

### Bài 29 — Apple phát triển đồng hồ màn hình gập
- **ID:** `bodyvariant_b380aad3f7fff0d241b7867cc5debb90` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2025-03`
- **Toàn văn:** [5dc29c72f13ffebf8dbc6f6e0fd2986170ba577bc3905a9afb55b85b37cc044c.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/5d/5dc29c72f13ffebf8dbc6f6e0fd2986170ba577bc3905a9afb55b85b37cc044c.txt) (SHA-256 verified: `5dc29c72f13ffebf…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về bằng sáng chế phần cứng tiêu dùng (đồng hồ thông minh Apple Watch màn hình gập tích hợp camera), không đề cập tới AI/ML/LLM/GenAI.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập có quan hệ developed_by giữa sản phẩm Apple Watch (và nguyên mẫu màn hình gập) với tổ chức Apple.
- **`relation_ids`:** `developed_by`
- **Bộ ba ứng viên:**
  - `Apple Watch --developed_by--> Apple`
- **Lưu ý ranh giới / ngữ nghĩa:** Tin phần cứng thiết bị đeo tiêu dùng, ngoài miền AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[38, 145)` (`ccb934cb5700…`): "Apple nộp đơn xin cấp bằng sáng chế cho mẫu đồng hồ có màn hình gập, tiến tới hoạt động độc lập với iPhone."

### Bài 30 — Apple Maps hỗ trợ đầy đủ tính năng chỉ đường ở Việt Nam
- **ID:** `bodyvariant_f371e4a7f48fc31e636d5eeb309fd0e4` | **Tầng:** `vnexpress_sohoa|kw=False` | **Tháng:** `2025-04`
- **Toàn văn:** [00f2b2571bb8b88775f2b300f224e847b2aaa39e059e553064da4cccb8456e69.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/00/00f2b2571bb8b88775f2b300f224e847b2aaa39e059e553064da4cccb8456e69.txt) (SHA-256 verified: `00f2b2571bb8b887…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về cập nhật tính năng chỉ đường thời gian thực của ứng dụng bản đồ Apple Maps trên CarPlay tại Việt Nam, không phải nội dung về AI/ML/LLM/GenAI.
- **`ontology_relation_possible`:** `True` — Đánh giá độc lập có quan hệ developed_by (Apple Maps -> Apple) và integrated_into (Apple Maps -> CarPlay).
- **`relation_ids`:** `developed_by`, `integrated_into`
- **Bộ ba ứng viên:**
  - `Apple Maps --developed_by--> Apple`
  - `Apple Maps --integrated_into--> CarPlay`
- **Lưu ý ranh giới / ngữ nghĩa:** Có nhắc ngắn gọn đến lệnh thoại 'Hey Siri' khi tìm địa điểm, nhưng chỉ là chi tiết phụ trong bài về ứng dụng bản đồ tiêu dùng, không đề cập AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[56, 179)` (`8ea4d143aa91…`): "Apple Maps bắt đầu hỗ trợ tính năng chỉ đường thời gian thực khi kết nối iPhone với ôtô có CarPlay tại thị trường Việt Nam."
  - `[1620, 1746)` (`7c79a52e90f6…`): "Đây là một phần trong quá trình xây dựng lại hệ thống dữ liệu chi tiết cho Apple Maps từ năm 2018 của hãng trên khắp thế giới."

### Bài 31 — Lỗ hổng nào của tổ chức, doanh nghiệp mà tin tặc nhắm tới trong năm 2026?
- **ID:** `bodyvariant_328cf1310fb73e62737c922b3be5e6da` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2026-01`
- **Toàn văn:** [9daa6c9deb7d2a7c49f8249ed8ea3ff619861193e4b8c1e9ff20694643897365.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/9d/9daa6c9deb7d2a7c49f8249ed8ea3ff619861193e4b8c1e9ff20694643897365.txt) (SHA-256 verified: `9daa6c9deb7d2a7c…`)
- **Quyết định đề xuất:** **`PENDING`** (`review_status=PENDING`)
- **`domain_relevant`:** `None` — Bài viết trọng tâm là báo cáo tổng kết an ninh mạng doanh nghiệp 2025-2026 (DDoS, ransomware, APT); AI chỉ được nhắc thoáng qua như công cụ hỗ trợ tin tặc tự động hóa tấn công.
- **`ontology_relation_possible`:** `True` — Văn bản nêu rõ chức vụ của ông Vũ Ngọc Sơn tại Hiệp hội An ninh mạng quốc gia (works_at).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Vũ Ngọc Sơn --works_at--> Hiệp hội An ninh mạng quốc gia`
- **`pending_reason`:** Ranh giới miền: AI chỉ được đề cập thứ yếu (incidental mention) trong bài báo cáo an ninh mạng tổng quát, không có mô hình/sản phẩm/công ty AI cụ thể.
- **Lưu ý ranh giới / ngữ nghĩa:** Cần xác nhận bài an ninh mạng có nhắc xu hướng tin tặc dùng AI có đủ điều kiện domain_relevant hay xếp OUTSIDE_DOMAIN.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[867, 975)` (`f152df90633e…`): "Các cuộc tấn công mạng được dự báo sẽ ngày càng tinh vi, được tự động hóa mạnh mẽ nhờ trí tuệ nhân tạo (AI)."
  - `[1176, 1257)` (`4b6f444089e2…`): "Ông Vũ Ngọc Sơn, Trưởng Ban Công nghệ, Hiệp hội An ninh mạng quốc gia, nhận định:"

### Bài 32 — Viettel sắp công bố về tương lai công nghệ tại Hội nghị Di động Thế giới 2026
- **ID:** `bodyvariant_e6be2b6aca872f6625e6b45243e15c19` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2026-02`
- **Toàn văn:** [b45cdde6b7890ca7c1c8377afec1550a988b6ccfc0a5035cc340f2635436ddb4.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/b4/b45cdde6b7890ca7c1c8377afec1550a988b6ccfc0a5035cc340f2635436ddb4.txt) (SHA-256 verified: `b45cdde6b7890ca7…`)
- **Quyết định đề xuất:** **`PENDING`** (`review_status=PENDING`)
- **`domain_relevant`:** `None` — Bài chủ yếu giới thiệu gian hàng viễn thông 5G Open RAN và các khu vực trưng bày của Viettel tại MWC 2026; AI xuất hiện trong chủ đề sự kiện và kế hoạch hợp tác công nghệ.
- **`ontology_relation_possible`:** `None` — Quan hệ hợp tác giữa Viettel với Qualcomm, Intel, AMD mới ở mức 'dự kiến có các ký kết' (chưa xác lập chính thức).
- **`pending_reason`:** Ranh giới kép: (1) AI chỉ là một phần chủ đề trong bài thiên về viễn thông/5G; (2) hợp tác với Qualcomm, Intel, AMD mới là dự kiến chưa ký kết.
- **Lưu ý ranh giới / ngữ nghĩa:** Cần quyết định xem 'dự kiến có các ký kết' có đủ căn cứ gán partners_with hay không.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[704, 803)` (`cb99f4faa231…`): "Sự kiện năm nay có chủ đề "The IQ Era", tập trung vào trí tuệ nhân tạo, dữ liệu và hạ tầng kết nối."
  - `[3199, 3312)` (`d4587f620934…`): "Cũng tại sự kiện này Viettel dự kiến có các ký kết với Qualcomm, Intel, AMD về các công nghệ 5G Advanced, 6G, AI."

### Bài 33 — Mỹ truy tố 3 người tuồn chip AI Nvidia hàng tỉ USD cho Trung Quốc
- **ID:** `bodyvariant_92a42f170d89850a997ae1ef1c9f5a34` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2026-03`
- **Toàn văn:** [42fc7b21da5e3e7777a368897eddcb4a207f6fc5e9f79e4d714c86982672a1be.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/42/42fc7b21da5e3e7777a368897eddcb4a207f6fc5e9f79e4d714c86982672a1be.txt) (SHA-256 verified: `42fc7b21da5e3e77…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết trực tiếp đề cập đến hạ tầng phần cứng AI (máy chủ chứa GPU xử lý AI hiệu năng cao của Nvidia) và kiểm soát xuất khẩu công nghệ AI của Mỹ.
- **`ontology_relation_possible`:** `True` — Văn bản nêu rõ vị trí làm việc của ông Liêu Dịch Hiền và ông Trương Duệ Tăng tại Công ty Super Micro Computer (works_at).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Liêu Dịch Hiền --works_at--> Super Micro Computer`
  - `Trương Duệ Tăng --works_at--> Super Micro Computer`
- **Lưu ý ranh giới / ngữ nghĩa:** Tôn Đình Vĩ được mô tả là nhà thầu (contractor), chỉ đưa 2 nhân sự chính thức vào candidate_triples.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[193, 361)` (`53ab126c334e…`): "Theo bản cáo trạng được công bố ngày 20-3, những người này bị cáo buộc buôn lậu các máy chủ chứa bộ xử lý đồ họa (GPU) xử lý AI hiệu năng cao của Nvidia sang Trung Quốc"
  - `[1473, 1636)` (`1284183426d2…`): "ông Liêu Dịch Hiền là Phó chủ tịch cấp cao phụ trách phát triển kinh doanh và là thành viên hội đồng quản trị, ông Trương Duệ Tăng là quản lý bán hàng tại Đài Loan"

### Bài 34 — Viettel giành hai giải thưởng quốc tế về phát triển bền vững
- **ID:** `bodyvariant_7e466c6d717224a3ddf0ef7014f7461a` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2026-04`
- **Toàn văn:** [80fba58c89dfd9a2323fb400919a1c8de426215719d327a1ca106ef88784479e.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/80/80fba58c89dfd9a2323fb400919a1c8de426215719d327a1ca106ef88784479e.txt) (SHA-256 verified: `80fba58c89dfd9a2…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết nói về giải thưởng CSR & ESG cho dự án Internet Trường học và trung tâm dữ liệu bền vững của Viettel; từ 'AI' chỉ xuất hiện một lần thoáng qua trong cụm 'dịch vụ Cloud, AI'.
- **`ontology_relation_possible`:** `False` — Không có thực thể sản phẩm AI/phần mềm cụ thể hay quan hệ nhân sự/tổ chức thuộc 11 quan hệ Ontology 2.0.
- **Lưu ý ranh giới / ngữ nghĩa:** Tin PR/giải thưởng CSR & ESG, ngoài miền AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[61, 205)` (`213a5022aebf…`): "Viettel cùng lúc giành hai giải thưởng quốc tế tại Giải thưởng Trách nhiệm xã hội và Phát triển bền vững toàn cầu (Global CSR &amp; ESG Awards)."
  - `[3891, 3976)` (`e4d78c37608c…`): "đến triển khai "bình dân hóa" dịch vụ Cloud, AI để hỗ trợ doanh nghiệp chuyển đổi số."

### Bài 35 — Google ra mắt Android 17: AI Gemini tự đặt xe, lọc tin nhắn, chống nghiện lướt mạng xã hội
- **ID:** `bodyvariant_9d7de47ba98990b5cf5202ce09045228` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2026-05`
- **Toàn văn:** [caafe46c10de2c8a549133b002aa26840762d8ac7fa1f0adb63c40ad18e46bca.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ca/caafe46c10de2c8a549133b002aa26840762d8ac7fa1f0adb63c40ad18e46bca.txt) (SHA-256 verified: `caafe46c10de2c8a…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết tập trung vào việc Google ra mắt Android 17 với trọng tâm là hệ sinh thái AI Gemini (AI Agent) và các công cụ AI tích hợp.
- **`ontology_relation_possible`:** `True` — Có nhiều quan hệ tường minh: Google ra mắt Android 17 (released_by), Gemini tích hợp vào Android 17 (integrated_into), Google hợp tác với Meta và Adobe (partners_with).
- **`relation_ids`:** `released_by`, `integrated_into`, `partners_with`
- **Bộ ba ứng viên:**
  - `Android 17 --released_by--> Google (announced/introduced)`
  - `Gemini --integrated_into--> Android 17`
  - `Google --partners_with--> Meta`
  - `Google --partners_with--> Adobe`
- **Lưu ý ranh giới / ngữ nghĩa:** Rõ ràng thuộc miền AI và giàu quan hệ Ontology 2.0.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[200, 309)` (`994251b8690e…`): "Android 17 vừa được Google giới thiệu tại sự kiện Android Show 2026 với trọng tâm là hệ sinh thái AI Gemini ."
  - `[2100, 2207)` (`975403927024…`): "Google hợp tác với Meta và Adobe để đưa các công nghệ như Ultra HDR hay Night Sight trực tiếp lên Instagram"

### Bài 36 — Hacker 'đánh lừa' AI của Meta, chiếm quyền tài khoản Instagram
- **ID:** `bodyvariant_8957b71866274630302e7eb142cbdc65` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2026-06`
- **Toàn văn:** [e77bbe1165b8096c1eecc632bc3895e8293ef4d7d03c3882648803b3720ae404.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/e7/e77bbe1165b8096c1eecc632bc3895e8293ef4d7d03c3882648803b3720ae404.txt) (SHA-256 verified: `e77bbe1165b8096c…`)
- **Quyết định đề xuất:** **`PENDING`** (`review_status=PENDING`)
- **`domain_relevant`:** `True` — Bài viết tập trung vào sự cố bảo mật thao túng AI (dạng prompt injection) nhắm vào chatbot AI hỗ trợ khách hàng của Meta.
- **`ontology_relation_possible`:** `None` — Bài chỉ gọi chung là 'chatbot hỗ trợ dùng trí tuệ nhân tạo' / 'chatbot của Meta' mà không nêu tên sản phẩm/mô hình AI định danh cụ thể (unnamed product endpoint).
- **`pending_reason`:** Thực thể sản phẩm không có tên định danh cụ thể ('chatbot AI của Meta'), gây mơ hồ khi xác lập quan hệ developed_by hoặc integrated_into.
- **Lưu ý ranh giới / ngữ nghĩa:** Nếu chấp nhận thực thể mô tả chung thì có thể trích xuất developed_by/integrated_into; nếu yêu cầu tên riêng thì xếp NO_RELEVANT_RELATION.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[250, 416)` (`1495ae2ed86c…`): "Meta vừa xử lý một sự cố bảo mật liên quan đến chatbot hỗ trợ dùng trí tuệ nhân tạo, sau khi công cụ này bị hacker lợi dụng để chiếm quyền một số tài khoản Instagram."
  - `[2027, 2133)` (`29f919c2b212…`): "Các chuyên gia bảo mật gọi kiểu tấn công này là một dạng thao túng AI, gần với khái niệm prompt injection."

### Bài 37 — Galaxy Z Fold8, Z Flip8 ra mắt, nhiều ưu đãi đặt trước tại Việt Nam
- **ID:** `bodyvariant_0ccde847584f714d1ee79ceb2acde216` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2026-07`
- **Toàn văn:** [efe361b5a05e270599bc1a1b18d3f52546786895f7eb6458fad88c41522d9166.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ef/efe361b5a05e270599bc1a1b18d3f52546786895f7eb6458fad88c41522d9166.txt) (SHA-256 verified: `efe361b5a05e2705…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết giới thiệu dòng sản phẩm mới của Samsung với điểm nhấn là Galaxy AI và tích hợp dịch vụ AI từ đối tác như Gemini Intelligence.
- **`ontology_relation_possible`:** `True` — Văn bản nêu rõ Samsung Electronics ra mắt Galaxy Z Fold8 Ultra/Z Flip8 (released_by), phát triển Galaxy AI (developed_by), tích hợp Gemini Intelligence (integrated_into), cùng lãnh đạo TM Roh (is_CEO_of) và Phan Trần Thành (works_at).
- **`relation_ids`:** `released_by`, `developed_by`, `integrated_into`, `is_CEO_of`, `works_at`
- **Bộ ba ứng viên:**
  - `Galaxy Z Fold8 Ultra --released_by--> Samsung Electronics`
  - `Galaxy AI --developed_by--> Samsung Electronics`
  - `Gemini Intelligence --integrated_into--> Galaxy Z Fold8 Ultra`
  - `TM Roh --is_CEO_of--> Samsung Electronics`
  - `Phan Trần Thành --works_at--> FPT Shop`
- **Lưu ý ranh giới / ngữ nghĩa:** Phần cuối bài nói về ưu đãi bán lẻ nhưng phần đầu nhấn mạnh Galaxy AI và Gemini Intelligence.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[222, 336)` (`e3fd82ae694f…`): "Samsung Electronics vừa ra mắt Galaxy Z series mới, đánh dấu cột mốc thế hệ thứ 7 trong phân khúc điện thoại gập ."
  - `[1308, 1435)` (`8fceebbec60f…`): "Ngoài các tính năng AI do Samsung phát triển, dòng sản phẩm mới cũng tích hợp các dịch vụ AI từ đối tác như Gemini Intelligence"
  - `[1554, 1654)` (`307100c8b5a1…`): "Ông TM Roh - CEO, Chủ tịch kiêm Giám đốc Trải nghiệm thiết bị (DX) của Samsung Electronics, cho biết"

### Bài 38 — Apple, OpenAI đối đầu vì bí mật thiết bị mới
- **ID:** `bodyvariant_9b1345538cd62ae76eefffb09ce87749` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2026-08`
- **Toàn văn:** [1c85c824403f558b4c99c168f9b36c11b3dfb640782ad8b6e895c63523e41037.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/1c/1c85c824403f558b4c99c168f9b36c11b3dfb640782ad8b6e895c63523e41037.txt) (SHA-256 verified: `1c85c824403f558b…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết trực tiếp đề cập đến tranh chấp pháp lý giữa Apple và OpenAI, công ty phát triển ChatGPT, cùng việc tích hợp ChatGPT và phát triển thiết bị phần cứng AI mới.
- **`ontology_relation_possible`:** `True` — Có các quan hệ tường minh: ChatGPT do OpenAI đứng sau (developed_by), Apple và OpenAI là đối tác, OpenAI hợp tác với LoveFrom (partners_with), ông Tang Tan làm việc tại OpenAI (works_at).
- **`relation_ids`:** `developed_by`, `partners_with`, `works_at`
- **Bộ ba ứng viên:**
  - `ChatGPT --developed_by--> OpenAI`
  - `Apple --partners_with--> OpenAI`
  - `OpenAI --partners_with--> LoveFrom`
  - `Tang Tan --works_at--> OpenAI`
- **Lưu ý ranh giới / ngữ nghĩa:** Cụm 'các sản phẩm Apple' không nêu tên sản phẩm cụ thể nên không đưa integrated_into vào triple chính.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[1281, 1393)` (`9e775c87572c…`): "Dù đối đầu tại tòa, Apple và OpenAI vẫn là đối tác. ChatGPT đã được tích hợp vào các sản phẩm Apple từ năm 2024."
  - `[2037, 2144)` (`be53d343c1c0…`): "Theo thông tin rò rỉ, OpenAI đang phát triển một mẫu loa thông minh không có màn hình, hợp tác với LoveFrom"
  - `[2602, 2714)` (`bbe3c6fac610…`): "Apple cáo buộc ông Tang Tan, người phụ trách bộ phận phần cứng của OpenAI và từng là Phó chủ tịch thiết kế Apple"

### Bài 39 — Dùng AI ghép hình ảnh nhạy cảm để tống tiền
- **ID:** `bodyvariant_120738c2b80e423739814a1cf4699a0d` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2025-03`
- **Toàn văn:** [69e1c3ac2352f163f6a3bfe0866e2ce2526b9ee1126ee7a1c783b5a103ab790b.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/69/69e1c3ac2352f163f6a3bfe0866e2ce2526b9ee1126ee7a1c783b5a103ab790b.txt) (SHA-256 verified: `69e1c3ac2352f163…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết phân tích trực tiếp công nghệ AI deepfake (học sâu, mạng nơron) và tình trạng lạm dụng công cụ AI để tạo ảnh/video giả mạo tống tiền.
- **`ontology_relation_possible`:** `True` — Văn bản nêu rõ vị trí công tác của ông Nguyễn Kim Thọ tại Công ty bảo mật an ninh mạng VNetwork (works_at).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Nguyễn Kim Thọ --works_at--> VNetwork`
- **Lưu ý ranh giới / ngữ nghĩa:** Không có tên công cụ deepfake cụ thể, nhưng có quan hệ works_at hợp lệ.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[3478, 3611)` (`6a21e70f0b1b…`): "Công nghệ deepfake sử dụng các mô hình học sâu (deep learning) như mạng nơron để phân tích dữ liệu khuôn mặt, giọng nói của một người"
  - `[3236, 3355)` (`624bbb6e5614…`): "Trao đổi với Tuổi Trẻ , ông Nguyễn Kim Thọ, trưởng nhóm nghiên cứu phát triển của Công ty bảo mật an ninh mạng VNetwork"

### Bài 40 — Gắn chip để chặn hàng giả, hàng nhái
- **ID:** `bodyvariant_2b6468b6958f5f16c5bf7ef65b9d9792` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2025-04`
- **Toàn văn:** [a82f69fbd3cd4749754eab670e6aa02edcf7c17e78fa20061fea7ebeee8eea12.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/a8/a82f69fbd3cd4749754eab670e6aa02edcf7c17e78fa20061fea7ebeee8eea12.txt) (SHA-256 verified: `a82f69fbd3cd4749…`)
- **Quyết định đề xuất:** **`PENDING`** (`review_status=PENDING`)
- **`domain_relevant`:** `None` — Bài chủ yếu nói về chống hàng giả và gắn chip RFID truy xuất nguồn gốc; AI và machine learning chỉ được nhắc ở phần cuối như một thành phần kết hợp cùng RFID và blockchain.
- **`ontology_relation_possible`:** `True` — Văn bản nêu rõ chức vụ của ông Phạm Văn Thọ tại Công ty CP Công nghệ chống giả Việt Nam (Activ) (is_CEO_of, works_at) và TS Trịnh Bá Dương tại AseanHub (works_at).
- **`relation_ids`:** `is_CEO_of`, `works_at`
- **Bộ ba ứng viên:**
  - `Phạm Văn Thọ --is_CEO_of--> Công ty CP Công nghệ chống giả Việt Nam (Activ)`
  - `Trịnh Bá Dương --works_at--> AseanHub`
- **`pending_reason`:** Ranh giới miền: trọng tâm bài là chip RFID chống hàng giả; AI/học máy chỉ được đề cập thứ yếu ở 3 đoạn cuối như giải pháp kết hợp đề xuất.
- **Lưu ý ranh giới / ngữ nghĩa:** Cần xác nhận bài truy xuất nguồn gốc nhắc bộ ba RFID-blockchain-AI có đạt domain_relevant hay xếp OUTSIDE_DOMAIN.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[3069, 3171)` (`bc626db16fbc…`): "Luật sư Phạm Văn Thọ, chủ tịch HĐQT kiêm tổng giám đốc Công ty CP Công nghệ chống giả Việt Nam (Activ)"
  - `[4787, 4879)` (`a459bff17fa8…`): "Trong khi đó, AI đóng vai trò phân tích các dữ liệu thu được từ hệ thống RFID và blockchain."

### Bài 41 — MobiFone và Vietnam Airlines ưu đãi đặc biệt cho hội viên thân thiết
- **ID:** `bodyvariant_786f4324f8228e4caeab5ac2162915c0` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2025-05`
- **Toàn văn:** [ca4d3faac49ef16290f11d58d544de56529464a9ab6576263661a3d6b95d386e.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ca/ca4d3faac49ef16290f11d58d544de56529464a9ab6576263661a3d6b95d386e.txt) (SHA-256 verified: `ca4d3faac49ef162…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết quảng bá chương trình ưu đãi hội viên thân thiết giữa MobiFone và Vietnam Airlines; chỉ nhắc thoáng qua 'tổng đài thông minh tích hợp AI' mang tính phụ họa, không phải nội dung về công nghệ hay sản phẩm AI.
- **`ontology_relation_possible`:** `True` — Có quan hệ hợp tác chiến lược rõ ràng giữa hai tổ chức MobiFone và Vietnam Airlines.
- **`relation_ids`:** `partners_with`
- **Bộ ba ứng viên:**
  - `MobiFone --partners_with--> Vietnam Airlines`
- **Lưu ý ranh giới / ngữ nghĩa:** Nhắc đến AI hoàn toàn mang tính phụ trợ trong bài PR viễn thông - hàng không.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[69, 233)` (`c00021d933fd…`): "MobiFone và Vietnam Airlines triển khai chương trình ưu đãi đặc biệt dành cho hội viên liên kết giữa chương trình “Kết Nối Dài Lâu” và chương trình “Bông Sen Vàng”."
  - `[2862, 2970)` (`64a1b875cb74…`): "Các kênh chăm sóc trực tuyến như ứng dụng My MobiFone , chatbot hỗ trợ 24/7, tổng đài thông minh tích hợp AI"

### Bài 42 — AI và tương lai nghề viết: Thay thế con người hay hợp tác?
- **ID:** `bodyvariant_d58d2798a1ea2517770b747cd21152a0` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2025-06`
- **Toàn văn:** [37f00d7306164f1f9cf3c2821d52e2e3cc016d6e5ec4bbd7e027dd47e7be3141.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/37/37f00d7306164f1f9cf3c2821d52e2e3cc016d6e5ec4bbd7e027dd47e7be3141.txt) (SHA-256 verified: `37f00d7306164f1f…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết phân tích trực tiếp tác động của AI tạo sinh (LLM, công cụ tạo ảnh/video AI) đối với nghề viết và sáng tạo nội dung.
- **`ontology_relation_possible`:** `True` — Bài viết nêu rõ các mô hình/sản phẩm AI và tổ chức phát triển tương ứng (Gemini - Google, Claude - Anthropic, Copilot - Microsoft, Sora - OpenAI).
- **`relation_ids`:** `developed_by`
- **Bộ ba ứng viên:**
  - `Gemini --developed_by--> Google`
  - `Claude --developed_by--> Anthropic`
  - `Copilot --developed_by--> Microsoft`
  - `Sora --developed_by--> OpenAI`
- **Lưu ý ranh giới / ngữ nghĩa:** Cụm 'của/từ' xác định rõ quan hệ phát triển giữa sản phẩm AI và tổ chức.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[713, 864)` (`76b45161c084…`): "Những cái tên quen thuộc như ChatGPT, Gemini của Google, Claude từ Anthropic hay Copilot của Microsoft đang ngày càng phổ biến trong giới làm nội dung."
  - `[1133, 1271)` (`9a266b4efb05…`): "Các nền tảng như Sora của OpenAI, Runway, Pika đang biến việc dựng video hậu kỳ thành một quy trình gần như tự động chỉ với văn bản mô tả."

### Bài 43 — Trí tuệ nhân tạo cảnh báo sớm thiên tai
- **ID:** `bodyvariant_a20251bc23ebb52cc22726f9a434ede2` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2025-07`
- **Toàn văn:** [ab1bd641c0738963ff1092d868fb921eb27cedf57e61ed242df743d12b35c982.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/ab/ab1bd641c0738963ff1092d868fb921eb27cedf57e61ed242df743d12b35c982.txt) (SHA-256 verified: `ab1bd641c0738963…`)
- **Quyết định đề xuất:** **`NO_RELEVANT_RELATION`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết tập trung hoàn toàn vào ứng dụng AI, Machine Learning và Deep Learning trong dự báo và cảnh báo sớm thiên tai.
- **`ontology_relation_possible`:** `False` — Các hệ thống/ứng dụng AI được nhắc tới (hệ thống cảnh báo lũ của Google AI, bản đồ ngập lụt của Fathom Global, ứng dụng AI của JMA và NASA) đều không có tên định danh cụ thể và không có cặp thực thể hợp lệ cho 11 quan hệ ontology.
- **Lưu ý ranh giới / ngữ nghĩa:** Thiếu tên thực thể sản phẩm/mô hình AI cụ thể (chỉ mô tả chung chung).
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[2859, 3004)` (`44405593fedb…`): "Chẳng hạn, Google AI triển khai hệ thống cảnh báo lũ tại Ấn Độ và Bangladesh, giúp hàng chục nghìn người kịp thời sơ tán trước khi nước dâng cao."
  - `[3262, 3396)` (`618e7ba222b7…`): "Trong khi đó, Fathom Global đã phát triển bản đồ ngập lụt chi tiết đến cấp độ đường phố nhờ kết hợp sức mạnh AI và công nghệ viễn thám"

### Bài 44 — Kỹ sư Việt giành giải nhất cuộc thi trí tuệ nhân tạo tại Hong Kong
- **ID:** `bodyvariant_7299665188adcb46d559b2a049f0d5d6` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2025-08`
- **Toàn văn:** [a80eb6ac9870993677c34c042fc5e24bbe749eb79e0891be35d07180a4cbeb8f.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/a8/a80eb6ac9870993677c34c042fc5e24bbe749eb79e0891be35d07180a4cbeb8f.txt) (SHA-256 verified: `a80eb6ac98709936…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết đưa tin về nhóm kỹ sư Việt Nam giành giải nhất cuộc thi quốc tế về phát triển mô hình AI dự đoán nhu cầu làm mát tòa nhà.
- **`ontology_relation_possible`:** `True` — Bài viết nêu rõ chức danh CEO và nơi làm việc của các kỹ sư AI (Nguyễn Hoàng Vũ tại AIZ, Lương Đức Long tại Viettel, Đặng Quang Minh tại VCCorp).
- **`relation_ids`:** `is_CEO_of`, `works_at`
- **Bộ ba ứng viên:**
  - `Nguyễn Hoàng Vũ --is_CEO_of--> AIZ`
  - `Nguyễn Hoàng Vũ --works_at--> AIZ`
  - `Lương Đức Long --works_at--> Tập đoàn Viettel`
  - `Đặng Quang Minh --works_at--> Công ty VCCorp`
- **Lưu ý ranh giới / ngữ nghĩa:** Đầy đủ thực thể người và tổ chức hợp lệ cho is_CEO_of và works_at.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[1035, 1147)` (`cb80d2392322…`): "Anh Nguyễn Hoàng Vũ, kỹ sư AI kiêm CEO của Công ty start-up AIZ, cho biết theo thông tin từ ban tổ chức cuộc thi"
  - `[1810, 1959)` (`4246f0632674…`): "Kỹ sư Lương Đức Long (thuộc Tập đoàn Viettel) chia sẻ để có thể giải quyết bài toán xây dựng mô hình hỗ trợ dự đoán công suất làm mát của các tòa nhà"
  - `[2332, 2419)` (`34ae0c708fcf…`): "Kỹ sư Đặng Quang Minh (thuộc Công ty VCCorp) cho biết bên cạnh lựa chọn mô hình phù hợp"

### Bài 45 — Đức tung siêu máy tính xanh, làm một tỉ tỉ phép tính mỗi giây
- **ID:** `bodyvariant_c6457d74692bb527fbc04757866abca7` | **Tầng:** `tuoitre_congnghe|kw=True` | **Tháng:** `2025-09`
- **Toàn văn:** [0bd2ad5ada6c8d59846a41785408e116e98781e95f9e2e08e7a620428ec2c548.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/0b/0bd2ad5ada6c8d59846a41785408e116e98781e95f9e2e08e7a620428ec2c548.txt) (SHA-256 verified: `0bd2ad5ada6c8d59…`)
- **Quyết định đề xuất:** **`INCLUDE`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `True` — Bài viết về hạ tầng tính toán AI (siêu máy tính exascale Jupiter của Đức), nhấn mạnh vai trò huấn luyện các mô hình AI và năng lực cạnh tranh AI của châu Âu.
- **`ontology_relation_possible`:** `True` — Bài viết xác định rõ bà Astrid Lambrecht là Giám đốc Trung tâm nghiên cứu Jülich (works_at).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Astrid Lambrecht --works_at--> Trung tâm nghiên cứu Jülich`
- **Lưu ý ranh giới / ngữ nghĩa:** Siêu máy tính Jupiter là hạ tầng AI; chức danh Giám đốc viện nghiên cứu ánh xạ phù hợp với works_at.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[592, 796)` (`26f31a707e1a…`): "Thủ tướng Đức cho biết đây là một trong những siêu máy tính nhanh nhất thế giới, nó có thể mở ra "những khả năng hoàn toàn mới cho việc huấn luyện các mô hình trí tuệ nhân tạo hoặc các mô phỏng khoa học"."
  - `[1131, 1296)` (`cca582d60d58…`): "Giám đốc Trung tâm nghiên cứu Jülich, Astrid Lambrecht, cho biết Jupiter vận hành hoàn toàn bằng điện tái tạo và là siêu máy tính tiết kiệm năng lượng nhất thế giới."

### Bài 46 — Gần 800 cán bộ TP.HCM tập huấn chuyển đổi số theo hướng thực hành
- **ID:** `bodyvariant_fdf5112d08a6fafda7e2f62dc9ea114f` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2026-05`
- **Toàn văn:** [aa844f9fa4a343f4774534417d81b4d7d6f29ee7b4fedb522b9fd37a1f91485d.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/aa/aa844f9fa4a343f4774534417d81b4d7d6f29ee7b4fedb522b9fd37a1f91485d.txt) (SHA-256 verified: `aa844f9fa4a343f4…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết đưa tin về khóa tập huấn chuyển đổi số và công nghệ thông tin chung cho cán bộ khối Đảng và Mặt trận TP.HCM, không đề cập đến AI/ML/LLM.
- **`ontology_relation_possible`:** `True` — Bài viết nêu rõ chức vụ của bà Văn Thị Bạch Tuyết là Phó bí thư Thành ủy TP.HCM (works_at).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Văn Thị Bạch Tuyết --works_at--> Thành ủy TP.HCM`
- **Lưu ý ranh giới / ngữ nghĩa:** Chuyển đổi số hành chính công chung, ngoài phạm vi AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[797, 945)` (`400581851448…`): "Phát biểu tại lễ khai giảng, bà Văn Thị Bạch Tuyết - Phó bí thư Thành ủy TP.HCM - cho rằng chuyển đổi số không đơn thuần là sự thay đổi về công nghệ"

### Bài 47 — Cổ phiếu SpaceX tăng gần 40% sau hai phiên, vốn hóa vượt 2.500 tỉ USD
- **ID:** `bodyvariant_9a485c1cc03705e853ae79923f3446a8` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2026-06`
- **Toàn văn:** [9199896f586874cfac076791a04e2897457adcaab9d38a6bd7302445afd461be.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/91/9199896f586874cfac076791a04e2897457adcaab9d38a6bd7302445afd461be.txt) (SHA-256 verified: `9199896f586874cf…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về diễn biến cổ phiếu IPO trên sàn Nasdaq và vốn hóa của hãng hàng không vũ trụ SpaceX; chỉ nhắc thoáng qua xAI ở câu cuối cùng.
- **`ontology_relation_possible`:** `False` — Câu cuối chỉ nêu 'có mối liên kết chặt chẽ với xAI và nền tảng mạng xã hội X của ông Musk', không đủ rõ ràng để xác lập quan hệ đối tác chính thức (partners_with), đầu tư hay chức danh CEO trong văn bản.
- **Lưu ý ranh giới / ngữ nghĩa:** Tin tài chính/chứng khoán ngành vũ trụ; nhắc xAI mang tính phụ họa.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[213, 402)` (`643db0fea501…`): "Cổ phiếu của SpaceX tăng gần 20% trong phiên giao dịch ngày 15-6, nối tiếp đà tăng mạnh ngay sau khi lên sàn Nasdaq và giúp hãng công nghệ không gian này huy động số vốn kỷ lục 85,7 tỉ USD."
  - `[1334, 1436)` (`97709c203974…`): "Công ty hiện cũng được cho là có mối liên kết chặt chẽ với xAI và nền tảng mạng xã hội X của ông Musk."

### Bài 48 — Mỹ đảo chiều, cho phép nhân viên liên bang tải TikTok trên thiết bị công vụ
- **ID:** `bodyvariant_d22b1a6876294a02d58bf57a71945f29` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2026-07`
- **Toàn văn:** [1daaa4db8af8f82858c9c745e191bda5dad096049a038601b2b0366cbad3048c.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/1d/1daaa4db8af8f82858c9c745e191bda5dad096049a038601b2b0366cbad3048c.txt) (SHA-256 verified: `1daaa4db8af8f828…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về chính sách an ninh quốc gia của Mỹ đối với ứng dụng mạng xã hội TikTok và cơ cấu liên doanh TikTok USDS; chỉ nhắc đến 'thuật toán đề xuất nội dung' nói chung mà không đề cập AI.
- **`ontology_relation_possible`:** `True` — Bài viết nêu rõ Oracle là một trong ba nhà đầu tư chính của liên doanh TikTok USDS và ByteDance nắm giữ 19,9% cổ phần tại TikTok USDS (invested_in).
- **`relation_ids`:** `invested_in`
- **Bộ ba ứng viên:**
  - `Oracle --invested_in--> TikTok USDS`
  - `ByteDance --invested_in--> TikTok USDS`
- **Lưu ý ranh giới / ngữ nghĩa:** Chủ đề chính là chính sách mạng xã hội và sở hữu doanh nghiệp, không phải AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[1219, 1336)` (`572a0911a3ff…`): "Theo thỏa thuận, các nhà đầu tư Mỹ và quốc tế sẽ nắm giữ 80,1% cổ phần trong TikTok USDS, còn ByteDance sở hữu 19,9%."
  - `[1586, 1741)` (`08d7c8f3aa32…`): "Thuật toán này sẽ được bảo mật trên nền tảng đám mây của Tập đoàn công nghệ Oracle tại Mỹ. Oracle cũng là một trong ba nhà đầu tư chính của liên doanh này."

### Bài 49 — Malaysia 'cấm cửa' người dưới 16 tuổi mở tài khoản mạng
- **ID:** `bodyvariant_4b6827ef7dc824331a363a25f1b73634` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2026-08`
- **Toàn văn:** [f61b90362b535b4a968167ee0b597bcfa5786516f639def923e5ab1162a9917f.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/f6/f61b90362b535b4a968167ee0b597bcfa5786516f639def923e5ab1162a9917f.txt) (SHA-256 verified: `f61b90362b535b4a…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về quy định pháp lý của Malaysia yêu cầu xác minh độ tuổi và cấm trẻ dưới 16 tuổi mở tài khoản mạng xã hội; chỉ nhắc chung đến điều chỉnh thuật toán đề xuất nội dung, không đề cập AI.
- **`ontology_relation_possible`:** `False` — Không có cặp thực thể có tên nào trong văn bản thỏa mãn bất kỳ quan hệ nào trong 11 quan hệ của Ontology 2.0.
- **Lưu ý ranh giới / ngữ nghĩa:** Quy định an toàn trực tuyến và mạng xã hội cho trẻ em, không thuộc lĩnh vực AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[189, 366)` (`c67a4b0e5b1d…`): "Từ ngày 3-8, Malaysia bắt đầu áp dụng quy định yêu cầu xác minh độ tuổi khi đăng ký tài khoản mạng xã hội nhằm bảo vệ trẻ em dưới 16 tuổi trước các nguy cơ trên không gian mạng."
  - `[1689, 1833)` (`c1786fdf7db5…`): "Các nền tảng cũng phải điều chỉnh thuật toán, bao gồm cả hệ thống đề xuất nội dung, để giảm nguy cơ người dùng tiếp xúc với các nội dung độc hại"

### Bài 50 — Tổng Bí thư: Phát triển dữ liệu là cơ hội lịch sử để Việt Nam bứt phá
- **ID:** `bodyvariant_fdbc9547a2f3f92582ef61036146ff3d` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-03`
- **Toàn văn:** [6939b1b3501e7dc18b4f6f293e02234835e91518d828418ac42d1d37ecf115e4.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/69/6939b1b3501e7dc18b4f6f293e02234835e91518d828418ac42d1d37ecf115e4.txt) (SHA-256 verified: `6939b1b3501e7dc1…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết đưa tin về Đại hội thành lập Hiệp hội Dữ liệu quốc gia (NDA) và định hướng phát triển kinh tế số, chuyển đổi số quốc gia; không đề cập đến AI/ML/LLM.
- **`ontology_relation_possible`:** `True` — Bài viết nêu rõ Đại tướng Lương Tam Quang giữ chức Bộ trưởng Bộ Công an và được bầu làm Chủ tịch Hiệp hội Dữ liệu quốc gia (works_at).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Lương Tam Quang --works_at--> Bộ Công an`
  - `Lương Tam Quang --works_at--> Hiệp hội Dữ liệu quốc gia`
- **Lưu ý ranh giới / ngữ nghĩa:** Chính sách dữ liệu và chuyển đổi số quốc gia nói chung, không nhắc đến AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[1943, 2046)` (`f142f8379907…`): "Đại tướng Lương Tam Quang , bộ trưởng Bộ Công an, được bầu giữ chức chủ tịch Hiệp hội Dữ liệu quốc gia."

### Bài 51 — Tại sao ông Trump miễn thuế đối ứng với smartphone và loạt đồ điện tử khác?
- **ID:** `bodyvariant_c93396e71636b356b9021ecefce7166e` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-04`
- **Toàn văn:** [fa2821bd6c4215a31ffc8c248695a1b7597975161f71cc99a44a445cff546ce6.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/fa/fa2821bd6c4215a31ffc8c248695a1b7597975161f71cc99a44a445cff546ce6.txt) (SHA-256 verified: `fa2821bd6c4215a3…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết nói về chính sách miễn thuế đối ứng của Mỹ đối với smartphone, laptop và thiết bị điện tử tiêu dùng; không đề cập đến AI/ML/LLM hay sản phẩm AI.
- **`ontology_relation_possible`:** `True` — Có các quan hệ works_at rõ ràng giữa chuyên gia/quan chức và tổ chức (Dan Ives tại Wedbush Securities, Paul Ashworth tại Capital Economics).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Dan Ives --works_at--> Wedbush Securities`
  - `Paul Ashworth --works_at--> Capital Economics`
- **Lưu ý ranh giới / ngữ nghĩa:** Có nhắc tới NVIDIA, TSMC và chất bán dẫn nhưng chỉ trong bối cảnh miễn thuế hàng điện tử/thương mại Mỹ-Trung, không có ngữ cảnh AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[250, 382)` (`7a478dd6ced7…`): "Tối 12-4 (giờ Mỹ), Cơ quan Hải quan và Biên phòng Mỹ thông báo sẽ miễn áp thuế đối ứng với một số thiết bị điện tử nhập khẩu vào Mỹ."
  - `[1640, 1759)` (`ba59d12b42f4…`): "Nói với Đài CNBC, ông Dan Ives, giám đốc nghiên cứu công nghệ toàn cầu tại Công ty dịch vụ tài chính Wedbush Securities"

### Bài 52 — TP.HCM lần đầu vào top 5 hệ sinh thái đổi mới sáng tạo Đông Nam Á
- **ID:** `bodyvariant_dd766b3c2968e65d8c2d08ef26c20981` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-05`
- **Toàn văn:** [2daf69ba0ed4cb6947ce19e738d4251f98139194e050dcfdeb6644ce6ce2c8ac.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/2d/2daf69ba0ed4cb6947ce19e738d4251f98139194e050dcfdeb6644ce6ce2c8ac.txt) (SHA-256 verified: `2daf69ba0ed4cb69…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết đưa tin bảng xếp hạng hệ sinh thái khởi nghiệp StartupBlink 2025 của TP.HCM, nhấn mạnh fintech và blockchain, không liên quan đến AI.
- **`ontology_relation_possible`:** `True` — Có quan hệ works_at rõ ràng giữa ông Lâm Đình Thắng và Sở Khoa học và Công nghệ TP.HCM.
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Lâm Đình Thắng --works_at--> Sở Khoa học và Công nghệ TP.HCM`
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[790, 960)` (`9c94cde6239e…`): "Theo đánh giá, TP.HCM được xếp hạng cao nhờ tốc độ phát triển mạnh ở lĩnh vực fintech, lọt top 30 toàn cầu về blockchain và đứng thứ 2 khu vực Đông Nam Á về lĩnh vực này."
  - `[961, 1091)` (`b6bd4f6c4829…`): "Ông Lâm Đình Thắng, giám đốc Sở Khoa học và Công nghệ TP.HCM, cho biết việc thăng hạng không chỉ ghi nhận nỗ lực của toàn hệ thống"

### Bài 53 — Luật giúp 'cởi bỏ' vướng mắc cho khoa học công nghệ
- **ID:** `bodyvariant_5331d3d1dba5505e1e9b28054324207c` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-06`
- **Toàn văn:** [cf38a6208c8463d06a01b89167732e98b876020ff42824b945a611038045189d.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/cf/cf38a6208c8463d06a01b89167732e98b876020ff42824b945a611038045189d.txt) (SHA-256 verified: `cf38a6208c8463d0…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về họp báo Bộ Khoa học và Công nghệ xoay quanh việc xây dựng và thông qua các dự án luật khoa học công nghệ, chuyển đổi số nói chung; không đề cập trực tiếp tới AI.
- **`ontology_relation_possible`:** `True` — Có quan hệ works_at rõ ràng giữa Thứ trưởng Bùi Hoàng Phương và Bộ Khoa học và Công nghệ.
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Bùi Hoàng Phương --works_at--> Bộ Khoa học và Công nghệ`
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[301, 432)` (`7f839039318d…`): "Chiều 27-6, tại Hà Nội, Bộ Khoa học và Công nghệ tổ chức họp báo thường kỳ tháng 6 dưới sự chủ trì của Thứ trưởng Bùi Hoàng Phương."
  - `[1156, 1334)` (`0bba09947c59…`): "Phát biểu tại cuộc họp, Thứ trưởng Bộ Khoa học và Công nghệ Bùi Hoàng Phương chia sẻ, trong 4 tháng Bộ Khoa học và Công nghệ trình Quốc hội thông qua 5 bộ luật hết sức quan trọng"

### Bài 54 — TikTok lại đứng trước nguy cơ dừng hoạt động tại Mỹ
- **ID:** `bodyvariant_b1a08474adb6b6f7a7ce8050d1381baf` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-07`
- **Toàn văn:** [3cad8bf4738034c2bbab31056ab1a0f00c6ba04c28abeb8e46c440a9f977ecb7.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/3c/3cad8bf4738034c2bbab31056ab1a0f00c6ba04c28abeb8e46c440a9f977ecb7.txt) (SHA-256 verified: `3cad8bf4738034c2…`)
- **Quyết định đề xuất:** **`PENDING`** (`review_status=PENDING`)
- **`domain_relevant`:** `None` — Bài viết chủ yếu nói về tranh chấp pháp lý/địa chính trị buộc ByteDance bán TikTok tại Mỹ, trong đó nhấn mạnh quyền kiểm soát 'thuật toán' của TikTok nhưng không nêu rõ AI/ML.
- **`ontology_relation_possible`:** `True` — Có quan hệ works_at giữa Howard Lutnick và Bộ Thương mại Mỹ (và Pam Bondi với Bộ Tư pháp Mỹ).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Howard Lutnick --works_at--> Bộ Thương mại Mỹ`
- **`pending_reason`:** Ranh giới miền không rõ ràng: trọng tâm là tranh chấp kiểm soát 'thuật toán' TikTok nhưng không đề cập tường minh đến AI/ML.
- **Lưu ý ranh giới / ngữ nghĩa:** Thuật toán gợi ý của TikTok trên thực tế là hệ thống ML/AI, nhưng bài viết chỉ dùng từ 'thuật toán' trong bối cảnh địa chính trị và thoái vốn.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[229, 341)` (`6d2deedecd9f…`): "Theo Hãng tin Reuters, ông Lutnick cho biết Mỹ phải nắm toàn quyền kiểm soát công nghệ và thuật toán của TikTok."
  - `[52, 228)` (`8f0260c96e4d…`): "Ngày 24-7, Bộ trưởng Thương mại Mỹ Howard Lutnick tuyên bố TikTok sẽ phải ngừng hoạt động tại Mỹ nếu Công ty ByteDance (Trung Quốc) không phê duyệt thỏa thuận bán ứng dụng này."

### Bài 55 — Thái Lan chấm dứt kỷ nguyên SIM rác
- **ID:** `bodyvariant_f4228600ff32dce15796a1e54bc78819` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-08`
- **Toàn văn:** [f7219b8544c033bf87e46f262795f15d6af8ec0405d8b255f65289557af478f3.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/f7/f7219b8544c033bf87e46f262795f15d6af8ec0405d8b255f65289557af478f3.txt) (SHA-256 verified: `f7219b8544c033bf…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về quy định quản lý SIM và xác minh danh tính sinh trắc học (liveness detection/quét khuôn mặt) nhằm chống lừa đảo viễn thông tại Thái Lan, Ấn Độ, Singapore; không đề cập AI/ML.
- **`ontology_relation_possible`:** `True` — Có quan hệ works_at rõ ràng giữa ủy viên Natthorn Phaosunthon và NBTC (cùng Anukool Pruksanusak với Chính phủ Thái Lan).
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Natthorn Phaosunthon --works_at--> NBTC`
  - `Anukool Pruksanusak --works_at--> Chính phủ Thái Lan`
- **Lưu ý ranh giới / ngữ nghĩa:** Công nghệ liveness detection/quét khuôn mặt có liên quan gián tiếp đến thị giác máy tính, nhưng bài viết chỉ trình bày ở góc độ chính sách viễn thông và bảo vệ dữ liệu cá nhân, không nhắc tới AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[36, 211)` (`050d767cb0b2…`): "Kể từ ngày 18-8, Chính phủ Thái Lan chính thức áp dụng công nghệ liveness detection (phát hiện người thật) trên toàn quốc để xác minh danh tính trong quá trình đăng ký SIM mới"
  - `[2451, 2608)` (`3216f1bbedcf…`): "Biện pháp này sẽ giúp giảm thiểu nguy cơ bị tấn công mạng và các tội phạm lợi dụng số điện thoại để phạm pháp" - ủy viên NBTC Natthorn Phaosunthon khẳng định"

### Bài 56 — Trung Quốc phạt mạng xã hội Tiểu Hồng Thư vì nội dung 'nhảm nhí, tiêu cực'
- **ID:** `bodyvariant_ab7194b3afe84dca58ec08439aef6f6d` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-09`
- **Toàn văn:** [4e05a3bf449e0352b8f337c0784ef786a364846a065bd9d4f05acda63955ae66.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/4e/4e05a3bf449e0352b8f337c0784ef786a364846a065bd9d4f05acda63955ae66.txt) (SHA-256 verified: `4e05a3bf449e0352…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết về việc cơ quan quản lý không gian mạng Trung Quốc xử phạt mạng xã hội Xiaohongshu vì nội dung giải trí/đời tư tiêu cực; chỉ nhắc thoáng qua 'thuật toán gợi ý nội dung', không phải bài về AI.
- **`ontology_relation_possible`:** `False` — Không có cặp thực thể hợp lệ nào thuộc 11 quan hệ Ontology 2.0 (không nêu tên cá nhân, không nêu tổ chức phát triển Xiaohongshu, không có quan hệ hợp tác/đầu tư/mua lại).
- **Lưu ý ranh giới / ngữ nghĩa:** Có nhắc thoáng qua thuật toán gợi ý nội dung của Xiaohongshu và TikTok nhưng chỉ là mô tả nền tảng mạng xã hội, không phải nội dung AI.
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[75, 240)` (`a4105bf80073…`): "Cơ quan quản lý không gian mạng Trung Quốc đã ra lệnh 'cảnh cáo và trừng phạt nghiêm khắc' đối với ban lãnh đạo của nền tảng mạng xã hội Xiaohongshu (Tiểu Hồng Thư)."
  - `[1239, 1372)` (`a3dd6c2d59e9…`): "cả hai đều sử dụng thuật toán gợi ý nội dung dựa trên các mối quan tâm của người dùng, và các tương tác của người dùng trên nền tảng."

### Bài 57 — Định danh số với ZKP: Xác thực danh tính mà không cần lộ mặt
- **ID:** `bodyvariant_87a829222db1f1c339fd16130178f8de` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-10`
- **Toàn văn:** [3317ed9202b4608e73284926ab790f6136a241033a8bbaa454e3e5e80f1e2eaa.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/33/3317ed9202b4608e73284926ab790f6136a241033a8bbaa454e3e5e80f1e2eaa.txt) (SHA-256 verified: `3317ed9202b4608e…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết giới thiệu kỹ thuật mật mã Zero-Knowledge Proof (ZKP), blockchain và ứng dụng trong định danh số/quyền riêng tư; hoàn toàn không liên quan đến AI/ML.
- **`ontology_relation_possible`:** `True` — Có quan hệ integrated_into giữa các giao thức phần mềm mật mã (zk-SNARKs, zk-STARKs) và các nền tảng blockchain (Zcash, Polygon, Mina Protocol).
- **`relation_ids`:** `integrated_into`
- **Bộ ba ứng viên:**
  - `zk-SNARKs --integrated_into--> Zcash`
  - `zk-STARKs --integrated_into--> Polygon`
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[920, 1042)` (`d9d115a74611…`): "ZKP là kỹ thuật mật mã cho phép một bên chứng minh rằng mình sở hữu thông tin chính xác mà không cần tiết lộ thông tin đó."
  - `[1672, 1852)` (`5f29b56419df…`): "Các giao thức như zk-SNARKs và zk-STARKs đang được ứng dụng trong Zcash, Polygon hay Mina Protocol, giúp người dùng xác minh quyền sở hữu tài sản số mà không cần tiết lộ danh tính."

### Bài 58 — GreenMap - Bản đồ Du lịch Xanh Việt Nam
- **ID:** `bodyvariant_f91b3fdb205442475f2a4bf3896f8347` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-11`
- **Toàn văn:** [378f9ae3e7c2b19c469752d339cc1b809bd9f611d0c9dd5bba73fdd8f2be1d34.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/37/378f9ae3e7c2b19c469752d339cc1b809bd9f611d0c9dd5bba73fdd8f2be1d34.txt) (SHA-256 verified: `378f9ae3e7c2b19c…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết giới thiệu nền tảng bản đồ số du lịch xanh GreenMap và ứng dụng AR Eco Pass phục vụ tăng trưởng xanh; không đề cập đến AI/ML.
- **`ontology_relation_possible`:** `True` — Có quan hệ works_at rõ ràng giữa ông Hà Văn An (người sáng lập - Chủ tịch) và Công ty Cổ phần A&B Eco Green.
- **`relation_ids`:** `works_at`
- **Bộ ba ứng viên:**
  - `Hà Văn An --works_at--> Công ty Cổ phần A&B Eco Green`
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[595, 763)` (`29be86c9d3e3…`): "Theo ông Hà Văn An, người sáng lập - Chủ tịch Công ty Cổ phần A&B Eco Green: "Nếu Google Map giúp con người tìm được đường đi, thì GreenMap chỉ cho chúng ta cách sống.""
  - `[3429, 3575)` (`bf52328586a1…`): "Ứng dụng "Eco Pass" kết hợp công nghệ thực tế tăng cường (AR), cho phép người dùng tham gia thử thách trồng cây, thu gom rác hay cứu trợ cộng đồng"

### Bài 59 — Zalo 'ép' khách cung cấp thông tin riêng tư: Nhiều câu hỏi cần được trả lời
- **ID:** `bodyvariant_2d9a46c30d94025762b360786955b9b8` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2025-12`
- **Toàn văn:** [dac1b9c33d05582c9953a1e1363c03eeadcae2bf466d791525d43f7a51a392ba.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/da/dac1b9c33d05582c9953a1e1363c03eeadcae2bf466d791525d43f7a51a392ba.txt) (SHA-256 verified: `dac1b9c33d05582c…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết phân tích tranh cãi điều khoản sử dụng, quyền riêng tư dữ liệu cá nhân của ứng dụng nhắn tin Zalo và việc Ủy ban Cạnh tranh quốc gia mời VNG làm việc; không liên quan đến AI.
- **`ontology_relation_possible`:** `True` — Có quan hệ invested_in (VNG Limited nắm 47,9% vốn của VNG) và works_at (Trương Thanh Đức tại VIAC, Nguyễn Hùng Quân tại Đoàn luật sư TP.HCM).
- **`relation_ids`:** `invested_in`, `works_at`
- **Bộ ba ứng viên:**
  - `VNG Limited --invested_in--> VNG`
  - `Trương Thanh Đức --works_at--> VIAC`
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[76, 235)` (`879b58bef1e3…`): "Rất nhiều người dùng đang bối rối với việc Zalo phát đi thông báo cập nhật điều khoản sử dụng, trong đó yêu cầu người dùng phải chấp thuận toàn bộ nội dung mới"
  - `[3146, 3304)` (`abd9446cb42d…`): "Theo thông tin từ Phòng Đăng ký kinh doanh TP.HCM vào tháng 7-2025 cho thấy VNG Limited (trụ sở ở Cayman Islands) là cổ đông nước ngoài nắm 47,9% vốn của VNG."

### Bài 60 — Thêm loạt hãng hàng không Hàn Quốc cấm dùng sạc dự phòng trên máy bay
- **ID:** `bodyvariant_a325d53285ec4fabdec866c7b7a2b60c` | **Tầng:** `tuoitre_congnghe|kw=False` | **Tháng:** `2026-01`
- **Toàn văn:** [e451d8bb981808cf68a516a5a08c78ee568a3351762c40090ab02bcb76527ca3.txt](file:///D:/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift/outputs/m1_s44_parser_v3_preexec_01/workspace/runs/m1_s44_parser_v3_02/body_blobs/sha256/e4/e451d8bb981808cf68a516a5a08c78ee568a3351762c40090ab02bcb76527ca3.txt) (SHA-256 verified: `e451d8bb981808cf…`)
- **Quyết định đề xuất:** **`OUTSIDE_DOMAIN`** (`review_status=RESOLVED`)
- **`domain_relevant`:** `False` — Bài viết đưa tin các hãng hàng không Hàn Quốc cấm sử dụng pin sạc dự phòng trên máy bay vì nguy cơ cháy nổ pin lithium-ion; hoàn toàn ngoài lĩnh vực AI.
- **`ontology_relation_possible`:** `False` — Không có cặp thực thể nào phù hợp với 11 quan hệ Ontology 2.0 (chỉ nêu quan hệ công ty thành viên thuộc Tập đoàn Hanjin, không có quan hệ hợp tác/đầu tư/mua lại hay cá nhân).
- **Bằng chứng span verbatim (Unicode code point `[start, end)`):**
  - `[270, 457)` (`ed050e5f1f78…`): "đại diện các hãng hàng không thuộc Tập đoàn Hanjin (bao gồm Korean Air, Asiana Airlines, Jin Air, Air Busan và Air Seoul) thông báo sẽ chính thức cấm sử dụng pin sạc dự phòng trên máy bay"
  - `[891, 1016)` (`ba02a50ef6a5…`): "Các hãng hàng không nhấn mạnh rằng việc cất giữ sạc dự phòng trong khoang hành lý phía trên đầu cũng bị nghiêm cấm tuyệt đối."
