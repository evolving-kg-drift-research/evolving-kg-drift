# M1-S46-REVIEW-AUDIT-01 — Review độc lập mức sẵn sàng Stage 4.6 sau gói bàn giao `M1-S46-HANDOFF-V3-02`

Ngày: 2026-12-04 (Asia/Bangkok). Vai trò: audit agent (Claude Code), chỉ đọc. `network_requests: 0`. Không sửa `src/`, config, decision log, gói bàn giao, `PROGRESS.md`; không chạy Stage 4.6; không commit. Tệp mới duy nhất ngoài báo cáo này: [verify.py](verify.py) (script kiểm chỉ đọc, chỉ dùng thư viện chuẩn).

## 1. Kết luận

- **Gói bàn giao `M1-S46-HANDOFF-V3-02` đúng về dữ liệu** (mục 3): 4 tệp khớp SHA-256 và số dòng, 4.957/4.957 body mở được và khớp hash, 3 tệp cũ còn nguyên, ngoài `body_file` không trường nào bị đổi.
- **Chưa nên giao cho người review ngay.** Mẫu điền nhãn hiện có không khớp với đầu vào của producer Stage 4.6 (S46-REV-01/02/03). Rubric chưa có ngưỡng đồng thuận khóa trước (S46-REV-06). Chưa có gói chạy Stage 4.6 trên dữ liệu mới (S46-REV-13).
- **Stage 4.6 chưa thể PASS với mã hiện tại**, kể cả khi review xong: 4 bài `TITLE_SAPO_ONLY` luôn ở trạng thái pending cho tới khi `text_primary_scope_v1` được duyệt (S46-REV-04, đã biết từ trước).
- **Bản review AI `M1-S46-AI-CALIBRATION-REVIEW-01` đúng về kỹ thuật** (mục 5): 124/124 đoạn trích khớp. Bản này cần được đăng ký đúng vai trò "AI tư vấn", và người review phải ghi rõ mình đã xem đề xuất AI hay chưa (S46-REV-12).

## 2. Bối cảnh trạng thái (đọc từ `docs/PROGRESS.md` và `docs/audit/`)

| Hạng mục | Trạng thái hiện hành |
|---|---|
| Stage 4.4 `m1_s44_parser_v3_02` | `EXECUTED / VERIFIED — PASS` (Gate A PASS; `0` thay đổi `body_text_sha256`) |
| Stage 4.5 `m1_s45_parser_v3_01` (parent `m1_s44_parser_v3_02`) | `EXECUTED / VERIFIED — PASS` |
| Mã Stage 4.6 (`src/kg_pipeline/stage_4_6.py`, policy v3, contracts, preflight) | `IMPLEMENTED / TESTED`; chưa `EXECUTED` |
| Gói chạy Stage 4.6 đã có | Chỉ có `m1_s46_ready_02` / `m1_s46_ready_03_lf`, dựng trên `m1_s45_exec_01` cũ (ID cũ, 8 bài bị chặn) |
| Gói bàn giao review `M1-S46-HANDOFF-V3-02` | PROGRESS ghi `VERIFIED` (phần tệp/locator) |
| Review AI `M1-S46-AI-CALIBRATION-REVIEW-01` | Chưa commit; AI tư vấn, `production_eligible = false` |
| Phụ thuộc ngoài mã đã biết | (1) chưa có người review: 0/60; (2) chưa sao lưu độc lập artifact ngoài Git; (3) `text_primary_scope_v1` = `PROPOSED_AWAITING_EXPLICIT_APPROVAL` |

## 3. Kết quả kiểm lại gói bàn giao (chạy `python docs/audit/M1-S46-REVIEW-AUDIT-01/verify.py .`)

| Hạng mục | Kết quả |
|---|---|
| SHA-256 và số dòng 4 tệp so với `handoff_manifest.json` | 4/4 khớp; LF |
| 3 tệp cũ trong `M1-S45-PARSER-V3-REPLAY-01` | còn nguyên (`prior_sha256` khớp) |
| Hàng đợi mới so với hàng đợi cũ | cùng ID, cùng thứ tự; ngoài `body_file`/`prior_body_file`: **0 trường khác** |
| Chia nhóm | 4.957 body không trùng: `4.952 + 1 + 4` |
| `body_file` trong workspace | 4.957/4.957 tồn tại, SHA-256 khớp `body_text_sha256`, 0 tệp chứa CR |
| Cửa sổ thời gian theo membership | eligible 5.142 trong cửa sổ; blocked 4 trong cửa sổ; out_of_window 1 (`2026-09-01`, đúng vì cửa sổ kết thúc `2026-08-31`); tổng 5.147 |
| Nhãn | 4.957/4.957 vẫn trống |
| Lô hiệu chuẩn 60 bài | 60 ID khác nhau, thuộc eligible, **trùng đúng tập** trong `calibration_batch_60_v2_to_v3_mapping.jsonl`; 4 tầng × 15; 18/18 tháng |

## 4. Các finding

Thứ tự: theo mức độ. "Đã biết" nghĩa là đã có trong hồ sơ trước đó; ghi lại ở đây để theo dõi.

### S46-REV-13 — HIGH — Chưa có gói chạy Stage 4.6 trên dữ liệu mới

- **Tệp/vị trí:** `outputs/m1_s44_parser_v3_preexec_01/workspace/` (chỉ có run `m1_s44_parser_v3_01`, `m1_s44_parser_v3_02`, `m1_s45_parser_v3_01`); `scripts/prepare_stage46_package.py`; `src/kg_pipeline/acceptance_runner.py:116`.
- **Kỳ vọng:** Stage 4.6 chạy trên run con của Stage 4.5 đã PASS và nhận review theo đúng ID của run đó.
- **Thực tế:** Chưa có `document_bundle`, `stage_4_6_inputs_manifest` hay run con Stage 4.6 trên dữ liệu mới. Gói chuẩn bị hiện có (`ready_02` / `ready_03_lf`) dùng ID cũ của `m1_s45_exec_01`, nên review theo ID mới không khớp.
- **Căn cứ:** liệt kê `runs/` và `inputs*` của workspace mới; `run_manifest.yaml` của `m1_s45_parser_v3_01` có `parent_run_id: m1_s44_parser_v3_02`.
- **Nguyên nhân:** đã xác nhận. Gói bàn giao chỉ sửa locator cho review, chưa dựng lại gói chạy.
- **Sửa tối thiểu:** dựng gói mới bằng `prepare_stage46_package.py`, với run con của `m1_s45_parser_v3_01` và run ID mới; không ghi đè `ready_02` / `ready_03_lf`. Văn bản không đổi, nên span và hash do reviewer tạo trên ID mới vẫn dùng được.
- **Test hồi quy:** preflight `evaluate_stage_4_6_readiness` trên run mới (`technical_status = PASS`, `content_reviews = 0`).
- **Còn chặn:** S46-REV-04, S46-REV-05.

### S46-REV-01 — HIGH — Có 4 dạng bản ghi review khác nhau, không dạng nào khớp với producer (gộp cả S46-REV-09)

- **Tệp:** `src/kg_pipeline/stage_4_6.py:194-232` (`_validate_review`); `docs/audit/M1-S46-CALIBRATION-PREP-04/calibration_review_rubric_v1.md`; `review_template` trong `review_queue_v3_02_eligible.jsonl` và trong `calibration_batch_60_v3_02.jsonl`; `docs/audit/M1-S46-AI-CALIBRATION-REVIEW-01/human_review_blank.jsonl`.
- **Kỳ vọng:** bản ghi do người review điền được đưa vào `content_reviews["reviews"]` mà không phải đổi ngữ nghĩa.
- **Thực tế:**

  | Nguồn | Trường quan hệ | Trường hash | Cho phép `null`? |
  |---|---|---|---|
  | Producer `_validate_review` | `relation_ids` | `body_text_sha256` | **Không** (bắt buộc `bool`) |
  | Mẫu trong hàng đợi eligible (8 trường) | `relation_ids` | không có | có |
  | Rubric v1 và mẫu trong lô 60 bài (14 trường) | `candidate_relation_ids` | `body_text_sha256_verified` | có |
  | Phiếu trống của bản AI (12 trường) | `candidate_relation_ids` | `body_hash_verified` | có |

  Một bản ghi có `null` (pending) không thành dòng pending trong sổ quyết định. Nó gây `ContractError` và **dừng cả lần chạy**. Chưa có bước chuyển từ phiếu đã điền sang `content_reviews`, và chưa quy định bài pending được lưu ở đâu.
- **Căn cứ:** `stage_4_6.py:206-213`; danh sách khóa do `verify.py` in ra.
- **Nguyên nhân:** đã xác nhận. Mỗi đợt chuẩn bị tự đặt một mẫu điền riêng.
- **Sửa tối thiểu:** chốt **một** schema review có phiên bản, khớp `_validate_review`; bài pending ghi vào một sổ riêng, không đưa vào `content_reviews`. Không nới kiểm tra trong producer để chấp nhận `null`.
- **Test hồi quy:** một bản ghi pending phải bị tách ra trước producer; producer vẫn báo lỗi nếu gặp `null`.

### S46-REV-02 — HIGH, cần chủ dự án quyết định ngữ nghĩa — Bài bị loại cũng bắt buộc có span

- **Tệp:** `src/kg_pipeline/stage_4_6.py:218-220`; rubric v1, mục 3; `tests/kg_pipeline/test_stage46_activation.py:37-49`.
- **Kỳ vọng:** quy tắc bằng chứng cho từng loại quyết định được ghi rõ trong rubric.
- **Thực tế:** producer đòi `spans` không rỗng cho **mọi** review, kể cả `OUTSIDE_DOMAIN` và `NO_RELEVANT_RELATION`. Rubric chỉ nói tới span khi có quan hệ. Fixture review duy nhất trong test là ca INCLUDE.
  - Bản AI đã ghi span cho cả 60 bài, kể cả 22 bài đề xuất loại; nhưng đó là cách làm của bản AI, chưa phải quy tắc đã duyệt.
- **Nguyên nhân / giả thuyết:** đã xác nhận có khác biệt giữa mã và rubric. Chưa biết đây là chủ ý hay sơ suất.
- **Sửa tối thiểu:** chủ dự án quyết định bài bị loại cần bằng chứng gì (ví dụ: span chứng minh trọng tâm bài, hoặc chỉ cần lý do bằng lời). Sau đó cập nhật rubric và producer cho khớp.
- **Test hồi quy:** fixture cho `OUTSIDE_DOMAIN` và `NO_RELEVANT_RELATION` theo quy tắc đã chốt.

### S46-REV-03 — HIGH — Người review không có công cụ tạo span

- **Tệp:** `stage_4_6.py:221-232`; `human_review_blank.jsonl`.
- **Kỳ vọng:** người review tạo được `start` / `end` / `text_sha256` chính xác.
- **Thực tế:** vị trí tính theo code point Python trên UTF-8 không chuẩn hóa (quy ước đã ghi trong báo cáo AI-CALIBRATION-REVIEW-01). Trình soạn thảo thường đếm theo UTF-16, và tiếng Việt có thể lệch do cách chuẩn hóa dấu. Bản AI dùng mã để tính span; phiếu trống cho người thì không kèm công cụ.
- **Sửa tối thiểu:** một CLI nhỏ: nhận `body_variant_id` và đoạn trích, kiểm đoạn xuất hiện duy nhất, trả `start` / `end` / `text_sha256`.
- **Test hồi quy:** đoạn trích có dấu tiếng Việt; đoạn xuất hiện 2 lần phải bị từ chối.

### S46-REV-04 — HIGH, đã biết — 4 bài `TITLE_SAPO_ONLY` chặn PASS

- **Tệp:** `stage_4_6.py:288-291`, `:621-629`; `docs/audit/M1-S46-CALIBRATION-EXEC-01/text_primary_scope_proposal.md`; decision log dòng 64 (`text_primary_scope_v1 remain unapproved`).
- **Thực tế:** 4 bài nhận `BODY_REVIEW_BLOCKED` và không kèm quyết định, nên luôn được tính là pending. `audit_is_accepted` lại đòi `pending == 0`.
- **Sửa tối thiểu:** chủ dự án duyệt (hoặc bác) `text_primary_scope_v1`. Nếu duyệt: thêm `filter_policy_v4` và nhánh `EXCLUDED_NON_TEXT_PRIMARY_MEDIA` như đề xuất, kèm test.

### S46-REV-05 — GOVERNANCE — Policy v3 chưa có dòng duyệt trong repo; script tự ghi tên người duyệt

- **Tệp:** `config/filter_policy_v3.yaml` (`e343a7c6…`); `decisions/decision_log.jsonl` dòng 62 (chỉ duyệt v2 `9bc19cb6…`); `scripts/prepare_stage46_package.py:72-84`.
- **Thực tế:** v3 chỉ khác v2 ở `filter_version` và `rule_version`, nhưng `rule_version` mới nghĩa là đổi parser ngày công bố, mà ngày công bố quyết định bài có nằm trong cửa sổ hay không. Dòng duyệt v3 được script **tự sinh**, với `approved_by` viết sẵn trong mã (*"project owner, explicit replies in this session"*); hiện mới chỉ ghi vào bản replay `/tmp`.
- **Sửa tối thiểu:** chủ dự án tự xác nhận một dòng duyệt cho v3, chỉ ghi nối thêm. Script nhận `approved_by` qua tham số bắt buộc, không viết sẵn.

### S46-REV-12 — GOVERNANCE — Bản review AI cần đăng ký vai trò và ghi nhận việc người review đã xem đề xuất AI

- **Tệp:** `docs/audit/M1-S46-AI-CALIBRATION-REVIEW-01/` (chưa commit); rubric v1 (*"Không dùng AI tự điền nhãn hoặc tạo reviewer thứ hai"*); AGENTS.md §9.1.
- **Thực tế:** bản này làm theo yêu cầu trực tiếp của người dùng, có ghi `reviewer_type = AI`, `reviewer_identity = "OpenAI assistant"`, `production_eligible = false`, `human_adjudication_required = true`. Cách đánh dấu như vậy là tốt. Tuy nhiên:
  1. Rubric v1 cấm AI điền nhãn, và chưa có dòng nào trong decision log đăng ký vai trò "AI tư vấn".
  2. Người dùng đã đọc bản tóm tắt AI, gồm số đếm theo tầng và đề xuất cụ thể cho các bài 07, 13, 30, 41 cùng 13 bài chờ. Vì vậy lượt review của người dùng **không còn độc lập** với AI, ít nhất ở các bài đó.
- **Hệ quả:** số đồng thuận giữa người và AI chỉ là thông tin tham khảo, không thể dùng để chứng minh AI đúng. Muốn đo đồng thuận độc lập, cần một người review chưa xem bản AI.
- **Sửa tối thiểu:** ghi một dòng vào decision log đăng ký "AI advisory, không vào production"; rubric v2 nêu rõ vai trò này. Mọi phiếu người điền phải ghi đúng `saw_ai_proposals_before_review`.

### S46-REV-06 — MEDIUM — Chưa có tiêu chí đạt khóa trước; rubric còn trỏ tới lô v2

- **Tệp:** `calibration_review_rubric_v1.md`.
- **Thực tế:** rubric cấm đặt ngưỡng sau khi xem kết quả, nhưng cũng chưa đặt ngưỡng nào. Rubric còn trỏ tới lô v2 (`6f1e8f63…`) và ghi "4.948 body".
  - Bản AI đề xuất 11/60 bài chờ vì ranh giới "liên quan trực tiếp đến AI" (bán dẫn chung, thuật toán đề xuất, sinh trắc học, robot không nêu AI). Điều này cho thấy rubric thiếu ví dụ cho các ca ranh giới; cùng ý với S46-CAL-AI-01 trong báo cáo AI.
- **Sửa tối thiểu:** phát hành rubric v2 **trước khi người review chốt nhãn**, gồm: ngưỡng đạt theo từng tiêu chí và từng tầng, ví dụ đúng/sai cho các nhóm ranh giới, trỏ tới lô `calibration_batch_60_v3_02.jsonl` (`c3149e43…`).

### S46-REV-07 — MEDIUM — Thiếu thông tin nguồn gốc của gói bàn giao; chưa commit

- **Tệp:** `docs/audit/M1-S46-HANDOFF-V3-02/handoff_manifest.json`.
- **Thực tế:**
  - Repo không có script tạo gói.
  - Manifest thiếu `git_commit`, `dirty_state`, SHA-256 của `runs/m1_s44_parser_v3_02/tables/body_variants.parquet` và hash của script tạo (AGENTS.md §3.11).
  - Thư mục bàn giao chưa được Git theo dõi; `PROGRESS.md` và `decision_log.jsonl` đang sửa dở.
- **Sửa tối thiểu:** lưu script tạo gói, ghi bổ sung các trường trên (bản manifest mới, không ghi đè), commit.

### S46-REV-08 — MEDIUM, đã biết — Dữ liệu bài chỉ có một bản, trên một máy

- `outputs/` bị `.gitignore`; chưa sao lưu độc lập (CALIBRATION-EXEC-01, PREP-04). Danh sách cần sao lưu trong `M1-S46-PREEXEC-REVIEW-01/OUT_OF_GIT_ARTIFACTS.md` phải bổ sung `m1_s44_parser_v3_02` và `m1_s45_parser_v3_01`.

### S46-REV-10 — LOW — Cờ chất lượng mâu thuẫn

- 4 bài bị chặn mang cùng lúc `BODY_EXTRACTED` và `MISSING_BODY_CONTENT`.

### S46-REV-11 — LOW, có từ trước — Decision log có dòng trống

- `decisions/decision_log.jsonl` có dòng trống ở dòng 10, 11, 30, 32. Trình đọc JSONL chặt sẽ báo lỗi. 3 dòng mới thêm vào thì đúng kiểu chỉ ghi nối thêm.

## 5. Đánh giá bản review AI `M1-S46-AI-CALIBRATION-REVIEW-01`

**Đã kiểm lại độc lập (`verify.py`), đều khớp:**
- Hash 7 tệp đầu ra và 9 tệp đầu vào khớp `verification_manifest.json`.
- Thứ tự và ID của `ai_review_draft.jsonl` và `human_review_blank.jsonl` trùng lô 60 bài.
- 60/60 body khớp hash.
- **124/124 đoạn trích** khớp văn bản, xuất hiện duy nhất, khớp SHA-256.
- Mọi quan hệ ứng viên đều thuộc `config/ontology.yaml`.
- 60/60 phiếu trống không chứa đáp án.
- Số đếm khớp: 24 giữ / 22 loại ngoài miền / 1 loại vì thiếu quan hệ / 13 chờ.

**Điểm tốt:**
- Không chọn lại mẫu; ghi rõ không suy ra tỷ lệ cho toàn corpus.
- Tách tiêu chí miền và tiêu chí quan hệ; không dùng từ khóa để quyết định (bài 30 giữ dù `kw=false`).
- Ghi rõ quy ước vị trí ký tự.
- Phiếu trống có trường `saw_ai_proposals_before_review`.

**Điểm cần lưu ý:**
- Định dạng chưa dùng thẳng được cho producer (S46-REV-01), như chính báo cáo AI đã nêu.
- Bài 36 có `ontology_relation_possible = null` nhưng vẫn có `candidate_relation_ids`. Không sao khi bài còn pending, nhưng sẽ trái quy tắc `bool(relation_ids) == ontology_relation_possible` nếu bị đưa vào producer như vậy.
- 12/24 bài đề xuất giữ chỉ được minh họa bằng `works_at` / `is_CEO_of`. Điểm này dành cho pilot Stage 4.7 lưu ý sau, chưa phải kết luận về Stage 4.6.

**Ngoài phạm vi có chủ ý:** tôi **không** đánh giá đúng/sai nội dung từng nhãn AI, để không trở thành reviewer AI thứ hai (rubric v1). Đúng/sai về ngữ nghĩa thuộc về người review.

## 6. Phần chưa kiểm được

- **Windows Application Control chặn DLL `_ctypes`**, nên không nạp được pandas/pyarrow. Tôi không tìm cách vượt chặn. Hệ quả:
  - Chưa nối trực tiếp với `body_variants.parquet`. Thay vào đó đã kiểm đường dẫn có đúng dạng địa chỉ theo SHA và băm lại tệp.
  - Chưa chạy pytest Stage 4.6.
- Chưa tính lại ngày công bố từ raw HTML cho 5 bài có `TUOITRE_DATE_PUBLISHED_MISSING` nhưng đang có `v3_publication_status = PASS`.
- Chưa kiểm chứng nội dung tin tức bằng nguồn bên ngoài.

**Mức xác minh (AGENTS.md §5.1):** audit chỉ đọc. `verify.py` đã chạy và ra kết quả như mục 3 và mục 5; `ruff check` cho `verify.py` PASS. Không có gì ở Stage 4.6 được `EXECUTED`.

## 7. Thứ tự đề xuất

1. **Chủ dự án quyết định:**
   - S46-REV-02: bằng chứng cần cho bài bị loại.
   - S46-REV-04: `text_primary_scope_v1`.
   - S46-REV-05: duyệt policy v3.
   - S46-REV-12: đăng ký vai trò AI tư vấn.
2. **Trước khi người review chốt nhãn:**
   - S46-REV-01: một schema review chung và sổ pending riêng.
   - S46-REV-03: CLI tạo span.
   - S46-REV-06: rubric v2 với ngưỡng khóa trước và ví dụ cho ca ranh giới.
3. **Song song:**
   - S46-REV-08: sao lưu.
   - S46-REV-07: commit gói bàn giao.
   - S46-REV-13: dựng gói Stage 4.6 trên `m1_s45_parser_v3_01`.
4. **Đề nghị cho `PROGRESS.md`:** giữ `VERIFIED` cho phần tệp và locator của HANDOFF-V3-02, nhưng bỏ câu "sẵn sàng cho người review thực hiện ngay" cho tới khi xong bước 2.
