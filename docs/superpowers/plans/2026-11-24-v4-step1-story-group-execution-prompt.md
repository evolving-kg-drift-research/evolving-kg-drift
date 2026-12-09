# Prompt thực thi Bước 1 v4 và lưu bàn giao

Thực thi **Bước 1 của lộ trình dữ liệu v4** trong repo `evolving-kg-drift`. Dựng nhóm câu chuyện tất định, kiểm giao với X1 ở cấp nhóm, xuất khung mẫu và hàng chờ rà tay. Sau khi thực hiện và xác minh phần khả thi của Bước 1, lưu bàn giao đủ để agent khác tiếp tục từ đúng trạng thái. Dừng tại cổng Bước 1.

## 1. Đọc hồ sơ và kiểm đầu vào

Đọc `AGENTS.md` (§2, §3, §5, §8.2), `docs/PROGRESS.md`, các audit liên quan, `docs/superpowers/plans/2026-11-24-v4-step1-story-group-frame-brief.md` và §3 của `docs/superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md`. Kiểm `git status --short --branch`, `git rev-parse HEAD`, schema Parquet, CLI và môi trường Python thực tế. Giữ những thay đổi sẵn có trong working tree. Brief là nguồn cho quy tắc và ngưỡng của lượt Dev. Báo xung đột ảnh hưởng ngữ nghĩa hoặc tổng thể mẫu theo AGENTS trước khi dùng quy tắc khác.

- Kiểm SHA-256 của `outputs/v4_dev_inventory/blob_inventory.parquet` với `outputs/v4_dev_inventory/output_hashes.json`. Ghi hash thực tế của brief, các bảng nguồn và manifest X1 dùng trong lượt chạy. Thiếu đầu vào bắt buộc hoặc hash lệch thì dừng và ghi blocker.
- Đối chiếu `source_version_id`, `source_id` và raw hash với `data/evolving_kg_downstream_v3_1/tables/source_versions.parquet`. Dùng `v31_body_variant_id` để tìm thân VnExpress trong `body_variants.parquet`. Với Tuổi Trẻ, tái sử dụng `parse_tuoitre` tại **`src/kg_pipeline/tuoitre_parser_v2.py`**. Lấy tiêu đề và thân đúng phiên bản. Đừng nhân bản một doc do nhiều bản ghi retrieval hoặc dùng cụm teaser Tuổi Trẻ v3.1 làm khóa trùng.
- Kiểm mẫu X1 bằng `python scripts/x1_run_pilot.py verify-sample`. Dùng `outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/sample_manifest.json` để đối chiếu cả Dev và Gold theo ID và hash. Lúc soạn prompt, kiểm kê có **63 raw blob đánh dấu X1, gồm 2 blob VnExpress ngoài phạm vi qua sàng**. Đọc lại số đếm khi chạy. Giữ các blob X1 ngoài sàng làm đối chứng loại trừ, không cấp quyền tham gia v4. Thiếu căn cứ để đối chiếu một mẫu X1 thì ghi thiếu và giữ cổng khóa khung ở trạng thái chờ.
- Dùng raw Stage 4.4 và bảng hiện có ở chế độ đọc. Không gọi API, crawl lại Stage 4.3, mở `data/locked_test/`, sửa raw, sửa dữ liệu X1, sửa các bảng v3.x hoặc thay giao thức/khóa nguồn. Giữ toàn văn trong kho cục bộ. Repo và hồ sơ bàn giao chỉ chứa thông tin truy vết cần thiết.

## 2. Triển khai đúng ba tầng gom nhóm

Tạo `scripts/v4_build_story_groups.py`. Hỗ trợ đường dẫn đầu ra riêng để chạy kiểm tái lập và `--review-decisions <csv>` để đọc quyết định rà tay. Phạm vi ứng viên v4 là blob `readable_body` và `pass_keyword_filter`. Thêm đối chứng X1 vào phía so trùng, báo riêng mẫu số của nó.

1. **Gộp cứng.** Dùng hash văn bản v2 hoặc URL chuẩn theo brief. Bóc Wayback, loại phần tracking, chuẩn hóa host/schema và nhận dạng mã bài số theo từng nhà xuất bản. Hai bản cùng mã bài trong cùng nguồn thuộc cùng nhóm dù cách ngày xa. Lưu căn cứ từng liên kết và giữ ID từng phiên bản.
2. **So gần trùng.** Chuẩn hóa Unicode NFC và tính `body_j5`, `title_j2`, `body_cos` theo brief trên các cặp trong cửa sổ **14 ngày**. Gộp tự động khi `body_j5 >= 0.70`, hoặc khi cách tối đa **7 ngày** và đồng thời `title_j2 >= 0.80`, `body_cos >= 0.65`. Với các cặp còn lại, đưa vào hàng chờ khi `0.35 <= body_j5 < 0.70`, hoặc cách tối đa **7 ngày** và có `body_cos >= 0.55` hay `title_j2 >= 0.60`. Báo số cặp theo từng luật và xem mẫu vùng xám để phát hiện lỗi trích tiêu đề hoặc văn bản rỗng. Giữ nguyên ngưỡng trong lượt nghiệm thu trừ khi có quyết định cập nhật brief.
3. **Cách ly X1.** Sau khi giải liên kết bắc cầu, mọi nhóm chạm X1 Dev, X1 Gold hoặc `cluster_overlaps_x1` bị loại với `X1_GROUP_OVERLAP`. Khóa nhóm ngoài X1 có cặp vùng xám với nhóm X1 bằng `X1_SUSPECT_OVERLAP` cho tới khi có quyết định người rà. Ưu tiên những cặp này trong CSV. Sau khi áp dụng `MERGE` hoặc `SEPARATE`, tính lại nhóm, lan truyền cách ly X1 và đếm lại tầng. Kiểm `pair_id`, phiên bản đầu vào và quyết định trùng/xung đột. Quyết định `SEPARATE` bị mâu thuẫn bởi một chuỗi gộp gián tiếp thì báo ca xung đột, giữ cổng đóng và yêu cầu người rà phân xử.

`story_group_id` dùng `sg_` cộng 16 ký tự đầu của SHA-256 trên chuỗi hash văn bản v2 duy nhất đã sắp xếp, nối bằng `|`. Giữ khóa và đầu ra ổn định khi đảo thứ tự đầu vào. Chọn bài đại diện **trong số bản đủ điều kiện** theo `evidence_observed_at_utc` sớm nhất, rồi `source_version_id` và `raw_blob_sha256` tăng dần. Sử dụng thời gian có múi giờ để so sánh. Không suy ngày quan sát từ giờ crawl hoặc coi trạng thái đủ điều kiện Dev là xác nhận thời gian cho production.

Gán mỗi nhóm vào đúng một tầng theo nguồn và `published_month_vn` của bài đại diện. Dùng `CW1` cho `2025-03..2025-08`, `CW2` cho `2025-09..2026-02`, `CW3` cho `2026-03..2026-08`. Ghi `is_cross_source_group`. Đếm `N_h` theo **nhóm đủ điều kiện**, mỗi nhóm một lần, và báo đủ sáu ô kể cả ô bằng 0. Bản thiếu giờ, ngày hoặc ngoài cửa sổ có mã lý do riêng.

## 3. Kiểm thử và chạy Bước 1

Viết `tests/test_v4_step1_frame.py` với ít nhất sáu ca trong brief. Bao phủ chuẩn hóa URL, bản sửa chung mã bài, bài đăng lại xuyên nguồn, hai sự kiện khác nhau cùng chủ thể, cách ly trực tiếp và nghi giao X1, và đầu ra bất biến khi xáo đầu vào. Kiểm thêm tình huống X1 ngoài sàng qua một nhánh gộp hoặc quyết định rà tay mâu thuẫn nếu cách triển khai có thể bỏ sót. Dùng fixture cho test lỗi, mốc biên và tie-break. Chạy `python -m pytest -q tests/test_v4_step1_frame.py` và `ruff check --no-cache .`. Báo chính xác test qua, lỗi và skip.

Sau khi test, chạy trên dữ liệu Dev hiện có. Dùng `outputs/v4_step1_frame/` cho lượt đầu hoặc thư mục run mới nếu đã có đầu ra. Chạy lần tái lập ở thư mục riêng với cùng đầu vào, quy tắc và quyết định người rà. So SHA-256 của cả `frame.parquet` và `story_groups.parquet` giữa hai lượt. Nếu lệch thì tìm nguyên nhân, giữ cả hai run và báo trạng thái chờ. Không thay đầu vào đã khóa để giả lập xáo thứ tự.

Xuất đủ:

- **`frame.parquet`** với một hàng cho mỗi `source_version_id` trong khung đã đối chiếu. Giữ `doc_version_id`, `story_group_id`, nguồn, cửa sổ, SHA raw và text, thời gian và căn cứ quan sát, `eligible`, `reason_code`, `is_representative`, `split_partition`, `is_cross_source_group`, `merge_reason`, `group_size` và `v2_exact_cluster_id` theo brief.
- **`story_groups.parquet`** với một hàng mỗi nhóm, đại diện, tổng thành viên, nguồn, căn cứ gộp và trạng thái đủ điều kiện.
- **`suspect_duplicates.csv`** theo đúng cột trong brief, giữ `review_decision` và `review_note` trống cho ca chưa được người rà xử lý. Báo số cặp tổng, số cặp chạm X1, số nhóm bị khóa và cách dùng `--review-decisions` để chạy lượt mới.
- **`frame_report.json`, `frame_report.md`, `output_hashes.json`** với SHA-256 đầu vào/đầu ra, git commit và dirty state, phiên bản quy tắc, số theo từng tầng, kiểm giao trực tiếp, kết quả tái lập, test và blocker. `output_hashes.json` băm các tệp đầu ra còn lại.

## 4. Lưu bàn giao và dừng

Ghi kết quả vào **`docs/HANDOFF_V4_STEP1_STORY_GROUP_FRAME.md`** và thêm một mục ngắn có liên kết vào **`docs/PROGRESS.md`**. Nếu có lượt xác minh mới, ghi rõ run nào bổ sung cho run nào. Bàn giao tối thiểu gồm:

1. Ngày, run ID, commit/dirty state, input/config/review hashes và trạng thái `IMPLEMENTED`, `TESTED`, `EXECUTED`, `VERIFIED` theo bằng chứng thực tế. Phân biệt kiểm fixture, chạy dữ liệu Dev và thẩm định độc lập.
2. Tệp chỉnh sửa, câu lệnh chạy, test và Ruff. Ghi thư mục và hash đầu ra của hai lần chạy để agent sau kiểm lại.
3. Số đếm `N_h` đủ sáu ô, số chạm X1 trực tiếp, số khóa vì nghi trùng, số cặp chưa rà và ca bất nhất. Báo số giao trực tiếp giữa nhóm đủ điều kiện và X1 bằng 0 nếu đã kiểm đạt.
4. Trạng thái khóa khung. Khi còn rà tay, ghi **`PENDING_HUMAN_REVIEW`** và link CSV kèm việc người dùng cần quyết định. Khi một tầng thiếu `N_h >= 4`, ghi rõ tầng thiếu và số nhóm còn lại. Cuối cùng ghi điều kiện tiếp tục và lệnh tái chạy có file quyết định người rà.

Cổng rút mẫu chỉ mở khi **sáu tầng đều có `N_h >= 4`**, các cặp nghi trùng cần rà đã được xử lý, không có giao X1 và người dùng **phê duyệt khóa `frame.parquet`**. Sau khi lưu bàn giao, dừng. Bước 2, 24 nhóm khám phá, tập thử thách và lượt Gold X1 thuộc các lượt được phê duyệt riêng. Trả lời người dùng bằng đường dẫn bàn giao, kết quả xác minh và việc họ cần rà tiếp.
