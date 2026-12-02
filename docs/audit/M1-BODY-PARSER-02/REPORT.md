# Báo cáo `M1-BODY-PARSER-02`: Sửa parser theo nguồn, kiểm thử TDD và chạy lại inventory trên tập đầu vào `replay-02`

- **Ngày:** `2026-12-02`
- **Nhánh:** `codex/x1-data-pilot` (commit nền `f34a7b4b6bab9775029f4a39f6af751edb55f727`)
- **Workspace cô lập:** `outputs/m1_body_parser_02/workspace` (`run_id = m1_body_parser_02`)
- **Ngân sách mạng:** `0` request mạng (`network_requests: 0`)
- **Trạng thái (`AGENTS.md §5.1`):** **`EXECUTED / VERIFIED`** trong phạm vi inventory với văn bản mới trên đúng đầu vào khóa của `replay-02`; giữ nguyên đóng `Stage 4.5` (clustering/source lineage), `Stage 4.9` (trích xuất quan hệ), `document_clusters` policy (`BLOCKED`), `Gate A` (`FAIL`), `audit-schema` (`BLOCKED`), `G1/G2`, `Stage 4.10` (`304/319` Dev), `Stage 4.11+`, `v3.1`, `replay-01`, `replay-02` và `data/locked_test/`.

---

## 1. Quyết định, khóa phạm vi & bảo toàn caller lịch sử

1. **Ghi nhận quyết định chính thức ([`decisions/decision_log.jsonl`](../../../decisions/decision_log.jsonl#L57)):**
   - Nối tiếp `m1_body_parser_02_source_aware_extraction_20261202` (dòng `57`, bảo toàn nguyên vẹn prefix `108.639` byte `SHA-256: 178bc5d71fd8e7c7ed92655b437cf67f84aba102e5e182cae46c6c860f1ed68e`; hash mới `041df5e3f97972c1b6c343dd6e66861fe33c4931a95f24d613da2c545d882864`, `113.104` byte).
2. **Khóa đầu vào, phiên bản & mẫu đối soát trước khi sửa mã ([`scope_lock.json`](scope_lock.json)):**
   - Giữ đúng `27` log (`20.983.460` byte), `5.168` blob `.bin` (`1.662.329.089` byte) và `reclassification_decisions.parquet` (`aa16f2e8…`) từ `M1-INVENTORY-REPLAY-02`.
   - Khóa trước `40` mẫu chẩn đoán từ `M1-BODY-QUALITY-01` và **chọn thêm `20` mẫu chưa từng dùng khi thiết kế parser** (`10` `tuoitre_congnghe` + `10` `vnexpress_sohoa`, loại trừ toàn bộ `40` mẫu cũ + `22` ca biên/alt-layout đã xem).
3. **Thay đổi mã & bảo toàn hành vi caller lịch sử:**
   - [`src/kg_pipeline/tuoitre_parser_v2.py`](../../../src/kg_pipeline/tuoitre_parser_v2.py): tách hàm dùng chung `extract_tuoitre_components(html)` (đọc `h1.detail-title`, `p.detail-sapo / h2.detail-sapo`, `div[data-role="content"]` đã loại `_NOISE_CLASS`, và trạng thái `datePublished`). Giữ nguyên `parse_tuoitre(html)` báo lỗi `ParseError` khi thiếu trường hoặc thiếu/lệch `datePublished` cho các caller X1/V4 (`x1_prepare_pilot.py`, `v4_build_story_groups.py`, `v4_sample_discovery_pilot.py`, `tests/test_x1_pilot.py`).
   - [`src/kg_pipeline/inventory.py`](../../../src/kg_pipeline/inventory.py):
     - Giữ nguyên hàm `extract_body(path, content_type)` (`LEGACY_PARSER_VERSION = "html_body_extract_v1"`) cho các script lịch sử (`s410_dev04b_offline.py`, `s410_dev04_archive_probe.py`, `s410_dev04_verify.py`).
     - Nâng `PARSER_VERSION = "html_body_extract_v2"`, cập nhật `_package_parser_fingerprint()` băm cả `inventory.py` và `tuoitre_parser_v2.py`, thêm `extract_body_for_source(path, content_type, *, source_id=None, conflicting_sources=())` và ghi `body_parser_version` vào `input_lock.json`.
     - Trong `run_inventory()`, khóa `extraction_cache` theo `(raw_hash, source_cache_key)`. Nguồn xung đột (`CONFLICTING_SOURCE_ID`) bị chặn không tạo `body_variant_id`; nguồn chưa đăng ký hoặc không xác định gắn cờ `UNREGISTERED_PARSER_SOURCE:<source_id>` / `UNKNOWN_SOURCE_ID` + ledger `UNREGISTERED_PARSER_SOURCE` (nếu có `source_id` chưa đăng ký).
     - Với `tuoitre_congnghe`: **tuyệt đối không** fallback về thẻ `<article>` (vì `<article class="box-category-item">` là teaser tin liên quan).
     - Với `vnexpress_sohoa` (`VNEXPRESS_PROFILE_VERSION = "vnexpress_html_v1"`): lấy `h1.title-detail`, `p.description` và `.fck_detail` (hoặc `.longform_wrapper`), kiểm tra chứa DOM node (`id(node) not in body_node_ids`) để không lặp cùng một node khi `title`/`sapo` đã nằm trong thân bài mà **không** khử trùng câu theo chuỗi văn bản; bảo vệ `title_node`/`sapo_node` khỏi `decompose("header")`.
   - [`src/kg_pipeline/extract.py`](../../../src/kg_pipeline/extract.py): kiểm tra `quality_flags_json` trên `body_variants`; mọi biến thể mang cờ `UNVERIFIED_ARTICLE_REGION_HOLD` được chuyển sang `extraction_dlq.json` với `reason="HELD_PENDING_REGION_VERIFICATION"` và **không** tự động đưa vào trích xuất quan hệ.

---

## 2. Kiểm thử TDD, kiểm tra tĩnh & gate scripts (trước khi chạy replay)

- `ruff check --no-cache .`: **All checks passed**
- `git diff --check -- decisions/decision_log.jsonl src/kg_pipeline/ tests/`: **PASS** (`0` lỗi khoảng trắng)
- `verify_w1.py --ci`: **Week-1 verification: PASS** (`protocol_v1.yaml sha256=fafd8f34…`)
- `verify_g1.py --ci --code-checks`: **4 passed in 0.24s** (`[CODE_CONFORMANCE_PASS]`)
- `verify_w7.py --ci`: **PASS** (exit `0`)
- `py_compile`: đạt trên cả `6` script lịch sử (`s410_dev04b_offline.py`, `s410_dev04_archive_probe.py`, `s410_dev04_verify.py`, `v4_build_story_groups.py`, `v4_sample_discovery_pilot.py`, `x1_prepare_pilot.py`).
- **Pytest trên WSL (`7` suite liên quan, `137 items`):** **`137 passed in 959.73s (0:15:59)`**, `0 failed`, `0 skipped`:
  - `tests/test_x1_pilot.py`: `7 passed` (gồm `test_extract_tuoitre_components_separates_edge_cases_while_parse_tuoitre_stays_strict`)
  - `tests/kg_pipeline/test_typed_contract_audit.py`: `31 passed` (gồm `test_legacy_extract_body_preserves_v1_for_historical_callers_while_v2_dispatches_by_source`)
  - `tests/kg_pipeline/test_inventory.py`: `44 passed` (gồm 3 test mới về Tuổi Trẻ teaser/edge cases, VnExpress layouts/không khử câu lặp thật, xung đột/thiếu `source_id`)
  - `tests/kg_pipeline/test_extraction_provenance.py`: `10 passed` (gồm `test_extraction_holds_unverified_missing_title_body_variants_from_relation_extraction`)
  - `tests/kg_pipeline/test_gate_a.py`: `3 passed`
  - `tests/kg_pipeline/test_retrieval_evidence_files.py`: `35 passed`
  - `tests/kg_pipeline/test_source_revision_edges.py`: `7 passed`

---

## 3. Kết quả replay inventory `m1_body_parser_02` & đối soát `replay-02` → `m1_body_parser_02`

### 3.1. Bất biến thu nhận (giữ nguyên 100% với `replay-02`)

| Bảng / Chỉ số | `replay-02` | `m1_body_parser_02` | Semantic SHA-256 khớp? |
|---|---:|---:|:---:|
| `retrievals` (tổng / strict / blocked) | `5.271` / `5.205` / `66` | **`5.271` / `5.205` / `66`** | `equal = true` (`130d6652…`) |
| `source_versions` | `5.271` | **`5.271`** | `equal = true` (`a6c67742…`) |
| `raw_source_versions` | `5.147` | **`5.147`** | `equal = true` (`1dd539f4…`) |
| `raw_inventory` (`5.147` strict + `21` non-strict) | `5.168` | **`5.168`** | `equal = true` (`a3efd220…`) |
| `raw_hash_audit` / `source_revision_edges` | `5.168` / `0` | **`5.168` / `0`** | `equal = true` (`da34b26c…` / `c772e5e5…`) |

### 3.2. Văn bản mới, `body_variants`, `document_memberships` (`5.147/5.147`) và `document_clusters`

Ánh xạ đầy đủ từng dòng cho toàn bộ `5.147` membership tại [`membership_old_to_new_mapping.jsonl`](membership_old_to_new_mapping.jsonl) và tổng hợp tại [`summary.json`](summary.json):

| Chỉ số | `replay-02` (`v1`) | `m1_body_parser_02` (`v2`) | Giải thích |
|---|---:|---:|---|
| `document_memberships` strict | `5.147` | **`5.147`** | `5.147/5.147` có `body_variant_id` (`0` bị rơi âm thầm, `missing = {}`) |
| `body_variants` duy nhất | `4.739` | **`4.957`** (`+218`) | Các bài Tuổi Trẻ trước đây dồn chung vào teaser tin liên quan nay tách về đúng nội dung từng bài |
| `document_clusters` (`EXACT_BODY`) | `4.739` | **`4.957`** (`+218`) | Tính lại theo `body_text_sha256` mới (`0` cụm chéo nguồn) |
| **Tuổi Trẻ `< 100` ký tự** | `1.522 / 1.529` | **`0 / 1.529`** | `1.522/1.522` tăng lên `>= 100`; phân bố mới: `min=167`, `p5=1.673`, `median=3.121`, `p95=5.342`, `max=12.483` (cũ: `24..104`, `median=64`) |
| **VnExpress `< 100` ký tự** | `34 / 3.618` | **`0 / 3.618`** | `34/34` tăng lên `>= 100`; phân bố mới: `min=180`, `p5=1.379`, `median=3.371`, `p95=8.498`, `max=21.039` (cũ: `8..21.039`, `median=3.286`) |

- **`SHORT_BODY_LT_200_CHARS` còn lại (không tự động loại):** chỉ còn **`5 / 5.147`** bài hợp lệ (`1` Tuổi Trẻ infographic `167` ký tự `19bc70630e25`; `4` VnExpress video/tin ngắn `180..182` ký tự gồm `45b635aac9a9` từ `8 -> 180`, `bd0a6543c779` từ `18 -> 182`, `0cc2a60bf872` `182`, `8b925d2e6843` `180`).
- **Selector phân bố:** Tuổi Trẻ: `1.521` `tuoitre_parser_v2`, `4` `tuoitre_parser_v2:content_only`, `4` `tuoitre_parser_v2:title_sapo_only`; VnExpress: `3.618/3.618` `vnexpress_html_v1:fck_detail` (gồm cả `9` bài longform `VNEXPRESS_LONGFORM_OR_ALT_LAYOUT` đạt `9.083..17.992` ký tự).

### 3.3. Xác minh các ca biên Tuổi Trẻ (`5` + `4` + `4`)

1. **`5` bài thiếu `datePublished` (`TUOITRE_DATE_PUBLISHED_MISSING`):** `5/5` (`969b4f1dd5a3`, `049d898a5396`, `9a3b2438fb95`, `18d8aaf1a57d`, `74ef7cd51154`) trích đủ `title + sapo + body` (`1.592..3.985` ký tự), gắn cờ `TUOITRE_DATE_PUBLISHED_MISSING`, **không** bịa ngày thay thế.
2. **`4` bài thiếu tiêu đề/sapo chuẩn (`94fb783e86c3`, `2048587ca328`, `8295e706b1a5`, `6f129a7a6b99`):** `4/4` giữ nguyên nội dung thật từ `div[data-role="content"]` (`6.209..7.989` ký tự, `selector="tuoitre_parser_v2:content_only"`), gắn đủ cờ `MISSING_TITLE`, `MISSING_SAPO`, `UNVERIFIED_ARTICLE_REGION_HOLD`, ghi `BODY_COMPONENT_MISSING` trong `missing_coverage_ledger`, không lấy tiêu đề từ widget/URL, và đã có guard tại `extract.py` chặn khỏi trích xuất quan hệ tự động.
3. **`4` bài thân rỗng nhưng có `title+sapo` (`3c487096d39d`, `5d4872691d54`, `e621a29ac21e`, `19bc70630e25`, tách biệt khỏi `9` ca lỗi parser trước đây):** `4/4` giữ nguyên `title + sapo` thực có (`167..264` ký tự, `selector="tuoitre_parser_v2:title_sapo_only"`), gắn cờ `MISSING_BODY_CONTENT` + `TITLE_SAPO_ONLY` và ghi `BODY_COMPONENT_MISSING` trong `missing_coverage_ledger`, không suy đoán nội dung đồ họa/video.

---

## 4. Kiểm tra trực tiếp HTML (`73` mẫu khóa), tính tất định, provenance & gate

- **Kiểm tra trực tiếp trên HTML gốc ([`sample_verification.jsonl`](sample_verification.jsonl)):**
  - `40/40` mẫu khóa từ `M1-BODY-QUALITY-01` (`3` known + `10` Tuổi Trẻ `<100` + `7` Tuổi Trẻ `>=100` + `10` VnExpress `<100` + `10` VnExpress `>=100`): **`40/40 PASS`** (toàn bộ `20/20` Tuổi Trẻ khớp `h1.detail-title` + `sapo` và **không** còn đoạn teaser cũ; `20/20` VnExpress đủ `h1.title-detail` + `p.description` + thân bài).
  - `20/20` mẫu chưa từng dùng chọn trước khi sửa parser (`10` `tuoitre_congnghe` + `10` `vnexpress_sohoa`): **`20/20 PASS`**.
  - `13/13` ca biên (`5 + 4 + 4`): **`13/13 PASS`**.
- **Tính tất định (`73/73`) & provenance:** `all_determinism_ok = true` (khớp exact `body_text_sha256` khi chạy lại `extract_body_for_source()`); `verify_retrieval_evidence(..., files=False)` = `0` lỗi; `Gate A A-004` (`files=True`) = `PASS` (`evidence_issues=0`); `validate_foreign_keys` = `0` lỗi (`A-011=PASS`); `validate_document_membership_provenance` = `0` lỗi (`A-012=PASS`).
- **Gate & blocker giữ nguyên (không nới gate):**
  - `verify --gate A` (`exit 2`, `FAIL`): `A-002/003/004/006/008/009/011/012 = PASS`; giữ nguyên **`A-001 = FAIL`** (Stage 4.3 không thuộc workspace cô lập), **`A-005 = BLOCKED`** (`21` raw path non-strict), **`A-007 = BLOCKED`** (`PROPOSED_UNFROZEN`), **`A-010 = BLOCKED`** (`input_lock = BLOCKED`).
  - `audit-schema` (`exit 2`, `BLOCKED`): **`9/20 PASS`**, `11/20 BLOCKED`.
  - **Dừng đúng ranh giới:** chưa chạy extraction quan hệ, chưa mở `document_clusters` policy hay bất kỳ gate production nào; rủi ro cần lưu ý ở chặng extraction kế tiếp là sự thay đổi toàn bộ `body_variant_id`, `exact_cluster_id` (`4.739 -> 4.957`) và độ lệch offset span so với bản chạy v1.
