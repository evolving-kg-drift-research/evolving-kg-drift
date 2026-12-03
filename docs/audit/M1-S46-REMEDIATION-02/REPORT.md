# M1-S46-REMEDIATION-02 — Nâng cấp parser v3, kiểm chứng DOM longform và chuẩn bị hàng đợi review

Ngày: 2026-12-03 (Asia/Bangkok). `network_requests: 0`. Không chạy Stage 4.6 production, không sửa gói `m1_s46_ready_02`, không tự điền nhãn review nội dung.

## 1. Bước A — Hoàn thiện hồ sơ & tính tái lập

- **Bổ sung `source_id` có liên kết bảng cha (0 null):** [reconciliation_records_v2.json](reconciliation_records_v2.json) (`SHA-256: cae5f032bdcfa624e23a4ccbe16b35efdacd2a72fb947a4c572068747cf322ce`) nối đủ `source_id` / `source_ids` / `retrieval_ids` từ `runs/m1_gate_a_run_01/tables/{document_memberships,retrievals}.parquet`, giữ nguyên bản v1 lịch sử tại `docs/audit/M1-S46-EVIDENCE-RECONCILIATION-01/reconciliation_records.json` (`prior_version_sha256` được ghi nhận) và `24/24` khớp `raw_blob_sha256` với bảng cha.
- **Phân biệt nơi khôi phục artifact ngoài Git:**
  - `D:\Downloads\evolving-kg-drift.zip` chỉ chứa dữ liệu lịch sử upstream Stage 4.3/raw — **không** chứa 3 bảng Parquet Stage 4.5 và `document_bundle.json` (670 MB) của Stage 4.6.
  - Ba bảng Parquet Stage 4.5 và `document_bundle.json` hiện chỉ tồn tại cục bộ trong `outputs/m1_s46_preexec_01/workspace/` (và bản gốc Stage 4.5 trong `outputs/m1_a005_scope_01/workspace/`). Để tái lập trên máy khác cần sao lưu riêng các artifact này ngoài Git kèm danh mục SHA-256 tại [OUT_OF_GIT_ARTIFACTS.md](../M1-S46-PREEXEC-REVIEW-01/OUT_OF_GIT_ARTIFACTS.md).
- **Tính tái lập LF & gói `ready_02`:** Không sửa bất kỳ hash nào trong `m1_s46_ready_02`. Fingerprint mã nguồn mới sau khi thêm `publication_content_review_v3`: `672d9ae21384c36c25e9d957a6d7584a1edabea4a983f5fd9cf8284e3f64338b`. Khi tạo gói Stage 4.6 kế tiếp (sau khi có review nội dung), cần tạo từ bản checkout LF chuẩn theo `.gitattributes` để đảm bảo tái lập byte-for-byte.
- **Cập nhật `docs/PROGRESS.md`:** Đã phản ánh hai commit đã tồn tại (`87ce410`, `a88ec09`) và đợt `M1-S46-REMEDIATION-02`.

## 2. Bước B — Nâng cấp parser ngày công bố (`publication_content_review_v3`)

- **Mã & cấu hình:** `src/kg_pipeline/stage_4_6.py` (`RULE_VERSION = "publication_content_review_v3"`), `config/filter_policy_v3.yaml` (giữ nguyên `filter_policy_v2.yaml`).
  - **Tuổi Trẻ:** Cho phép dùng `<meta property="article:published_time">` hợp lệ khi xác minh ownership qua `<link rel="canonical">`. JSON-LD hỏng do ký tự điều khiển được ghi nhận (`jsonld_invalid: true`), không sửa JSON và không dùng regex đọc JSON hỏng; JSON-LD trùng khóa (`Duplicate JSON-LD key`) vẫn bị chặn ngay lập tức.
  - **VnExpress:** Hỗ trợ `<meta itemprop="datePublished" name="pubdate">` và đối chiếu `<meta name="its_publication">` bằng thời điểm thực sau chuyển đổi múi giờ về UTC. Mâu thuẫn giữa hai trường hoặc sai canonical → `PUBLICATION_CONFLICT` / `PUBLICATION_IDENTITY_CONFLICT` (giữ pending). Không dùng `dateModified` / `lastmod`.
- **Kiểm thử hồi quy & ca âm:** `tests/kg_pipeline/test_stage46_review_regressions.py` bổ sung 7 test mới (Tuổi Trẻ JSON-LD hỏng có/không canonical, VnExpress `pubdate` khớp/xung đột `its_publication`, meta trùng khác giá trị, chỉ có `lastmod`, 4 mốc ranh giới cửa sổ UTC+07). Kết quả: **`31 passed in 42.82s`**, **`ruff check --no-cache .`: All checks passed!**.
- **Chẩn đoán chỉ đọc trước/sau trên toàn bộ 5.147 membership** ([parser_before_after_5147.json](parser_before_after_5147.json)):
  - Trước (`v2`): `5.131 PASS`, `16 PENDING` (`5` invalid JSON-LD, `11` missing/unowned).
  - Sau (`v3`): **`5.147 PASS`** (`5.146` trong cửa sổ `2025-03-01`–`2026-08-31`, `1` ngoài cửa sổ tháng 09/2026).
  - **Thay đổi trong 16 ca mục tiêu:** `16/16` chuyển sang `PASS` (nhất quán metadata trong cùng trang, có xác minh canonical).
  - **Thay đổi ngoài 16 ca:** **`0`** (không làm lệch bất kỳ ca nào trong 5.131 membership còn lại).

## 3. Bước C — Kiểm chứng 4 vùng longform (`UNVERIFIED_ARTICLE_REGION_HOLD`)

Hồ sơ DOM chi tiết: [longform_dom_audit.json](longform_dom_audit.json).

- **Cả 4/4 ca HOLD** (`8da49bb2`, `a1497e15`, `e7b301be`, `fb7ec779`) đều dùng chung một bố cục eMagazine/Longform của Tuổi Trẻ: container thân bài `div.detail-content.contentOuter.sp-detail-content` (`21`–`36` đoạn `<p>` nội dung bài sạch; `header` nằm ngoài container; không lẫn `.box-related`, `.detail-related`, `.ads`, `.banner`).
- Toàn bộ 5.143 membership còn lại có **`0` bài** dùng `sp-detail-content`.
- Cả 4 bài đều có `h1 = null`, `sapo = null` vì tiêu đề và sapo hiển thị trong ảnh cover eMagazine.
- **Kết luận & biện pháp:** **Tiếp tục giữ `HOLD / PENDING`**, không giải phóng HOLD trong Stage 4.6 và không sửa bảng cha/bundle. Nếu muốn mở khóa 4 bài này ở đợt sau, cần nâng cấp `tuoitre_parser_v2.py` → `v3` theo quy tắc bố cục `div.detail-content.contentOuter.sp-detail-content`, chạy lại Stage 4.4/4.5 trong child run mới và giữ bảng ánh xạ `body_variant_id` cũ–mới.
- **4 ca `TITLE_SAPO_ONLY`:** Tiếp tục giữ `PENDING` (thiếu văn bản để đánh giá, không tự loại và chưa mở OCR/video).

## 4. Bước D — Hàng đợi review nội dung thực tế

Đã tách từ `docs/audit/M1-S46-PREEXEC-01/review_queue.jsonl` (`4.957` body variants) theo kết quả chẩn đoán v3 và cờ chất lượng body (giữ nguyên toàn bộ `2.354` body không khớp từ khóa, **không tự điền nhãn hay giả tên reviewer**):

- **[review_eligible_queue.jsonl](review_eligible_queue.jsonl): `4.949` body variants** đủ điều kiện đưa vào review nội dung (kèm `body_file`, `body_text_sha256`, danh sách `memberships` với `source_ids` + ngày v3 riêng từng membership, và khung `review_template` để người review điền `reviewer_id`, `domain_relevant`, `ontology_relation_possible`, `relation_ids`, `spans`, `pending_reason`).
- **[review_blocked_evidence_queue.jsonl](review_blocked_evidence_queue.jsonl): `8` body variants** còn bị chặn bởi bằng chứng body (`4` HOLD longform + `4` `TITLE_SAPO_ONLY`).

## 5. Điểm dừng

Đã dừng trước Stage 4.6 production, `network_requests: 0`, chưa tăng thu thập dữ liệu. Công việc còn lại để mở Stage 4.6 production là thực hiện review nội dung có kiểm chứng trên `review_eligible_queue.jsonl` (hoặc phê duyệt một phương án hỗ trợ review được đăng ký chính thức) rồi đóng gói từ checkout LF sạch.
