# Brief Thực Thi Bước 1 (v4): Dựng `story_group_id` v4 & Khóa Khung Mẫu `frame.parquet`

> **Ngày lập:** 24/11/2026 · **Trạng thái:** `READY_FOR_EXECUTION` (chưa thực thi)
> **Giai đoạn:** Bước 1 / 7 trong [Lộ trình dữ liệu v4](../../../reports/figures/v4_data_roadmap_8k.svg) · Tiền điều kiện bắt buộc trước khi rút 24 nhóm mở ở [Brief pilot khám phá quan hệ v4](2026-11-23-v4-pilot-kham-pha-quan-he.md)
> **Quy tắc vận hành:** Chỉ chạy đọc trên kho hiện có; tuân thủ [AGENTS.md](../../../AGENTS.md) §3 (bất biến `INV-01..06`), §8.2 (chạy xong Bước 1 → báo cáo + hash → **DỪNG** chờ duyệt), và §8 của [Handoff](../../HANDOFF_20261122_DATASET_REDESIGN.md) (không đẩy toàn văn bài báo lên nhánh git công khai).

---

## 1. Mục tiêu & Vì sao bắt buộc có Bước 1

Kiểm kê Dev v4 (`outputs/v4_dev_inventory/inventory_report.md`, mức `EXECUTED — Dev Read-Only`) cho thấy kho hiện có `2.588` cụm văn bản đọc được sau sàng (`2.530` cụm `v2_exact_cluster_id` ngoài X1), nhưng:
1. **`verified_story_groups = 0`:** Kho mới chỉ khử trùng văn bản trùng khớp 100% (`v2_exact_cluster_id`). Các bảng kế thừa ở `v3.1` gồm `near_duplicate_candidates.parquet` (`1` dòng placeholder) và `lineage_edges.parquet` (`0` dòng) đều chưa có dữ liệu gom nhóm thật, còn `document_clusters.parquet` (`4.745` dòng) dính lỗi `CHROME_TEASER` của Tuổi Trẻ.
2. **Nguy cơ rò rỉ nếu rút mẫu sớm:** Nếu rút 24 nhóm trực tiếp trên `v2_exact_cluster_id`, hai bản sửa khác URL, bản đăng lại từ TTXVN giữa VnExpress và Tuổi Trẻ, hoặc bài viết cùng sự kiện với mẫu **X1 (10 Dev + 50 Gold)** có thể rơi chéo vào hai tầng hoặc lọt vào tập khám phá v4.

**Mục tiêu Bước 1:** Xây bộ gom nhóm tất định **`story_group_id` v4**, loại trừ hoàn toàn mọi nhóm giao với **cả Dev lẫn Gold của X1**, xuất danh sách ca nghi trùng vùng xám để người dùng rà tay, chọn bài đại diện cho từng nhóm và kiểm đếm lại `N_h` trên đủ 6 tầng (`2 nguồn × 3 cửa sổ`) trước khi khóa khung mẫu cho Bước 2.

---

## 2. Đầu vào đã xác minh (Chỉ đọc · Không sửa nguồn gốc)

| Đầu vào | Đường dẫn thực tế | Quy mô & Cột cốt lõi đã kiểm chứng |
|---|---|---|
| **Bảng kiểm kê blob v4** | `outputs/v4_dev_inventory/blob_inventory.parquet` (`SHA-256: a317938e...`) | `5.168` dòng, `36` cột (`raw_blob_sha256`, `source_id`, `source_version_id`, `readable_body`, `v2_text_sha256`, `v2_exact_cluster_id`, `published_at_utc`, `published_month_vn`, `r02_modified_gt_1h`, `evidence_observed_at_utc`, `evidence_observed_basis`, `pass_keyword_filter`, `filter_reason_code`, `is_x1_dev`, `is_x1_gold`, `is_x1_locked`, `cluster_overlaps_x1`) |
| **Nguồn URL & phiên bản** | `data/evolving_kg_downstream_v3_1/tables/source_versions.parquet` | `20.698` dòng (`source_version_id`, `raw_blob_sha256`, `source_id`, `canonical_or_final_url`, `archive_datetime`, `source_version_status`, `strict_source_input_eligible`) |
| **Thân bài VnExpress** | `data/evolving_kg_downstream_v3_1/tables/body_variants.parquet` | `4.745` dòng (`body_variant_id`, `body_text_sha256`, `body_blob_relative_path`, `text_char_count`, `quality_flags_json`) |
| **Raw HTML Tuổi Trẻ & VnExpress** | `data/raw/stage_4_4/` | `5.168/5.168` blob khớp SHA-256; đọc Tuổi Trẻ qua `src/ingestion/tuoitre_parser_v2.py` để lấy `title` + `body_text` chuẩn hóa NFC |
| **Khóa loại trừ X1** | `outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/sample_manifest.json` (`ab8c3fce...`) | `63` tệp xác minh (`10` Dev + `50` Gold = `60` bài ứng với `63` raw blobs) |

**Cấm tuyệt đối:** Không chạy lại `src/03b_run_tuoitre_historical_window.py` (Stage 4.3 đã khóa); không chạm `data/locked_test/`, `configs/protocol_v1.yaml`, `data/manifests/sources.lock.json`, hay các bảng `v3.1/v3.2/v3.3`.

---

## 3. Quy tắc gom nhóm `story_group_id` v4 (Tất định · 3 tầng · Mù kết quả `INV-06`)

Phạm vi gom nhóm áp dụng trên **toàn bộ bản đọc được thân bài và qua sàng (`readable_body == True` & `pass_keyword_filter == True`, gồm cả các bài X1 để bắt trùng ở cấp nhóm)** (`2.692` blobs / `2.588` cụm `v2_exact_cluster_id`), dùng thuật toán Union-Find tất định theo thứ tự cố định:

### Tầng A — Gộp cứng tất định (`AUTO_MERGE_EXACT_OR_URL`, 0 mơ hồ)
1. **Cùng văn bản sạch (`EXACT_V2_TEXT`):** Các blob có cùng `v2_text_sha256` (`v2_exact_cluster_id`).
2. **Cùng URL chuẩn hóa (`CANONICAL_URL_MATCH`):** Chuẩn hóa `canonical_or_final_url` bằng hàm `normalize_article_url()`:
   - Bóc tiền tố Wayback (`https://web.archive.org/web/<timestamp>[id_]/...`).
   - Hạ chữ thường host, bỏ `www.` / `m.` / `amp.`, chuyển `http → https`, bỏ fragment `#...` và toàn bộ query tracking (`utm_*`, `fbclid`, `gidzl`, `zarsrc`...).
   - Với `vnexpress_sohoa` và `tuoitre_congnghe`: trích **mã bài số học của nhà xuất bản** ở cuối slug (`-\d+\.html$` cho VnExpress, `-\d+\.htm$` cho Tuổi Trẻ). Hai bản cùng `(source_id, publisher_article_id)` là **các phiên bản sửa của cùng một bài báo** → bắt buộc gộp chung 1 `story_group_id` bất kể `dateModified` cách bao lâu.

### Tầng B — Gộp gần trùng & Hàng chờ rà tay vùng xám (Chỉ chạy trên văn bản chuẩn hóa Unicode NFC)
Chuẩn hóa tiêu đề và thân bài (`NFC`, hạ chữ thường, tách từ tiếng Việt/số, loại bỏ chữ ký tác giả/ngày giờ đầu dòng và đuôi bản quyền). Với mọi cặp cụm `(u, v)` có khoảng cách ngày đăng `|published_at(u) - published_at(v)| <= 14 ngày`:
- Tính 3 độ đo tất định:
  - `body_j5`: Jaccard của tập 5-gram từ trên thân bài.
  - `title_j2`: Jaccard của tập 2-gram từ trên tiêu đề.
  - `body_cos`: TF-IDF cosine trên unigram + bigram từ của thân bài.
- **Quy tắc phân loại 2 ngưỡng:**
  - **`AUTO_MERGE_NEAR_DUP` (Gộp tự động):**
    - `body_j5 >= 0.70` (bản sửa/đăng lại gần nguyên văn khác URL hoặc xuyên 2 báo), **HOẶC**
    - `|Δ ngày| <= 7 ngày` **và** `title_j2 >= 0.80` **và** `body_cos >= 0.65` (2 báo cùng đăng 1 bản tin TTXVN/thông cáo với phần mở đầu/đóng khác nhẹ).
  - **`SUSPECT_DUPLICATE` (KHÔNG tự gộp mù → đưa vào `suspect_duplicates.csv`):**
    - `0.35 <= body_j5 < 0.70`, **HOẶC**
    - `|Δ ngày| <= 7 ngày` **và** (`body_cos >= 0.55` hoặc `title_j2 >= 0.60`).
    - Mỗi dòng trong `suspect_duplicates.csv` chỉ lưu: `pair_id`, `left_cluster_id`, `right_cluster_id`, `left_source`, `right_source`, `left_date`, `right_date`, `left_title`, `right_title`, `body_j5`, `title_j2`, `body_cos`, `involves_x1`, `review_decision` (trống để người rà điền `MERGE` / `SEPARATE`), `review_note`.

### Tầng C — Cách ly X1 Fail-Closed ở cấp nhóm (`[Bắt buộc = 0]` rò rỉ)
1. **Giao trực tiếp (`X1_GROUP_OVERLAP`):** Nếu một `story_group_id` chứa **bất kỳ** blob nào có `is_x1_dev == True` hoặc `is_x1_gold == True` hoặc `cluster_overlaps_x1 == True` → gắn `split_partition = "X1_PILOT"`, `eligible_for_v4_open = False`, `reason_code = "X1_GROUP_OVERLAP"`.
2. **Nghi trùng với X1 (`X1_SUSPECT_OVERLAP`):** Nếu một nhóm ngoài X1 có mặt trong `suspect_duplicates.csv` với một nhóm thuộc `X1_PILOT` → tạm khóa `eligible_for_v4_open = False`, `reason_code = "X1_SUSPECT_OVERLAP"` cho đến khi người rà xác nhận `SEPARATE` trong file quyết định.

---

## 4. Định danh `story_group_id`, Chọn bài đại diện & Chia tầng 6 ô

1. **Định danh tất định (`INV-04`):**
   ```text
   story_group_id = "sg_" + sha256("|".join(sorted(unique(v2_text_sha256 của mọi thành viên))))[:16]
   ```
   Bảo đảm đảo thứ tự hàng đầu vào hoặc chạy lại nhiều lần luôn cho ra cùng tập `story_group_id` từng byte.
2. **Chọn bài đại diện của nhóm** (khớp [Brief pilot mở §3](2026-11-23-v4-pilot-kham-pha-quan-he.md#L41)):
   - Xét các thành viên đủ điều kiện (`readable_body == True`, `pass_keyword_filter == True`, `has_evidence_observed_at == True`, `has_published_at == True`).
   - Chọn bản có **`evidence_observed_at_utc` sớm nhất**; nếu hòa → chọn `source_version_id` nhỏ nhất theo thứ tự từ điển (rồi `raw_blob_sha256` nhỏ nhất).
3. **Phân tầng 6 ô (`source_id × window_id`) của nhóm:**
   - Gán theo `(source_id, window_id)` của **bài đại diện** (ghi riêng cờ `is_cross_source_group` nếu nhóm có bài ở cả VnExpress và Tuổi Trẻ để báo cáo minh bạch).
   - 3 cửa sổ không chồng nhau trên `published_month_vn` (ghi tách riêng với `evidence_observed_at_utc`):
     - `CW1`: `2025-03` .. `2025-08`
     - `CW2`: `2025-09` .. `2026-02`
     - `CW3`: `2026-03` .. `2026-08`
   - Các bài nằm ngoài 3 cửa sổ hoặc thiếu `published_at`/`evidence_observed_at` nhận `eligible_for_v4_open = False` kèm `reason_code` cụ thể.

---

## 5. Thiết kế Code, Kiểm thử & Hợp đồng Đầu ra

### 5.1 Tệp mã nguồn & kiểm thử cần tạo (Scope tối giản)
1. **`scripts/v4_build_story_groups.py`** *(mới, chạy đọc-chỉ, hỗ trợ `--review-decisions <csv>` tùy chọn để nạp kết quả rà tay vùng xám mà không sửa code)*:
   - Tái sử dụng `src/ingestion/tuoitre_parser_v2.py` (không viết lại parser).
   - Chạy kiểm tra toàn vẹn đầu vào (đối khớp hash `blob_inventory.parquet` với `outputs/v4_dev_inventory/output_hashes.json`).
   - Tự kiểm nội bộ cuối lượt chạy: `0` nhóm giao giữa `X1_PILOT` và `eligible_for_v4_open == True`; `100%` bài đại diện có `evidence_observed_at_utc` và `v2_text_sha256` hợp lệ; băm SHA-256 mọi đầu ra vào `output_hashes.json`.
2. **`tests/test_v4_step1_frame.py`** *(mới — viết và chạy PASS 100% trước khi xác nhận)*:
   - `test_url_normalization_strips_wayback_and_tracking`: chuẩn hóa URL Wayback/UTM/AMP và trích đúng mã bài VnExpress/Tuổi Trẻ.
   - `test_same_publisher_article_id_merges_revisions`: hai bản sửa bài khác ngày của cùng mã bài tự gộp thành 1 `story_group_id` và chọn bản có `evidence_observed_at` sớm nhất làm đại diện.
   - `test_cross_source_reprint_auto_merges`: hai bài VnExpress & Tuổi Trẻ đăng lại cùng nguồn TTXVN (`body_j5 >= 0.70`) gộp cùng `story_group_id` và bật `is_cross_source_group = True`.
   - `test_distinct_articles_same_entity_stay_separate`: hai bài khác sự kiện cùng nhắc OpenAI/GPT không bị gộp nhầm.
   - `test_x1_group_exclusion_fail_closed`: nếu 1 thành viên là X1 Dev hoặc X1 Gold (hoặc nằm trong cặp nghi trùng X1), cả nhóm bị loại khỏi `eligible_for_v4_open`.
   - `test_deterministic_group_ids_under_input_shuffle`: đảo ngẫu nhiên thứ tự dòng đầu vào vẫn sinh ra `frame.parquet` và `story_group_id` giống nhau 100%.

### 5.2 Tệp đầu ra (lưu tại `outputs/v4_step1_frame/`, đã nằm trong `.gitignore`)
- **`frame.parquet`**: 1 dòng / `source_version_id` (đủ các cột hợp đồng của [Brief pilot mở §3](2026-11-23-v4-pilot-kham-pha-quan-he.md#L53): `story_group_id`, `doc_version_id`, `source_id`, `window_id`, `raw_sha256`, `clean_text_sha256`, `evidence_observed_at`, `observed_basis`, `eligible`, `reason_code`, cộng thêm `is_representative`, `split_partition`, `is_cross_source_group`, `merge_reason`, `group_size`, `v2_exact_cluster_id`).
- **`story_groups.parquet`**: 1 dòng / `story_group_id` (đại diện, số thành viên, danh sách `source_id`, lý do gộp, `split_partition`, `eligible_for_v4_open`).
- **`suspect_duplicates.csv`**: Hàng chờ rà tay vùng xám (ưu tiên xếp các cặp `involves_x1 == True` lên đầu).
- **`frame_report.json` & `frame_report.md`**: Báo cáo kiểm đếm `N_h` trên 6 ô (`2 nguồn × 3 cửa sổ`), tổng số nhóm gộp theo từng quy tắc (A1/A2/B1), số nhóm loại do X1, số cặp nghi trùng vùng xám, xác minh tái lập 2 lần chạy, và `output_hashes.json`.

---

## 6. Điều kiện nghiệm thu & Cổng dừng Bước 1 (`AGENTS.md §8.2`)

| Tiêu chí | Loại | Điều kiện ĐẠT |
|---|---|---|
| Trùng `story_group_id` giữa `X1_PILOT` và tập đủ điều kiện v4 | `[Bắt buộc = 0]` | `0` nhóm giao trực tiếp; `0` cặp nghi trùng X1 chưa phân xử trước khi rút mẫu |
| Tái lập tất định (`INV-04`) | `[Bắt buộc = 0]` | Chạy 2 lần độc lập cho SHA-256 `frame.parquet` & `story_groups.parquet` trùng khớp 100% |
| Độ phủ 6 tầng (`2 nguồn × 3 cửa sổ`) | `[Cổng rút mẫu B2]` | Mọi ô trong 6 ô đều còn **`N_h ≥ 4` nhóm đủ điều kiện** (sau khi trừ cả `X1_GROUP_OVERLAP` lẫn `X1_SUSPECT_OVERLAP`) |
| Kiểm thử & Chất lượng mã | `[Bắt buộc = 0]` | `pytest tests/test_v4_step1_frame.py` PASS 100%; `ruff check --no-cache .` 0 lỗi |

**Hành động dừng:** Sau khi xuất `frame.parquet`, `suspect_duplicates.csv` và `frame_report.md`, **DỪNG NGAY**. Chỉ sang **Bước 2 (rút 24 nhóm mở `sample_manifest.json`)** sau khi người dùng rà xong `suspect_duplicates.csv` (đặc biệt các cặp dính X1, nếu có) và phê duyệt khóa `frame.parquet`.
