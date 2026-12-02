# Báo cáo `M1-BODY-QUALITY-01`: Chẩn đoán ngoại tuyến chất lượng trích xuất `body_blobs` trên `replay-02`

- **Ngày:** `2026-12-02`
- **Commit nền:** `f34a7b4b6bab9775029f4a39f6af751edb55f727` (`codex/x1-data-pilot`)
- **Ngân sách mạng:** `0` request mạng (`network_requests: 0`)
- **Phạm vi tuân thủ:** Chỉ đọc dữ liệu `replay-02` và mã nguồn hiện có; **không** sửa `src/kg_pipeline/inventory.py`, **không** sửa `src/kg_pipeline/tuoitre_parser_v2.py`, **không** chạm `replay-01`, `replay-02`, `v3.1`, `304/319` Dev, `Stage 4.10+`, `Gate A`, `G1/G2` hay `data/locked_test/`; **không** loại bài chỉ vì `< 100` ký tự.

---

## 1. Khóa đầu vào & thiết kế mẫu trước khi đọc HTML gốc

Trước khi đọc nội dung `.bin` HTML gốc, đã khóa toàn bộ hash đầu vào và danh sách mẫu tất định tại [`scope_lock.json`](scope_lock.json) (`sample_audit.jsonl`: `40` bản ghi chi tiết tại [`sample_audit.jsonl`](sample_audit.jsonl)):

| Tệp / nguồn đầu vào được khóa | SHA-256 |
|---|---|
| `document_memberships.parquet` (`replay-02`) | `1e59a7a6722e7ae8555a038cef08d8e28bf6b7d7cd3e9f5dcf8f6f6247081f71` |
| `body_variants.parquet` (`replay-02`) | `36dafb58507e97126572dfebb05567cdff431a07cad7cb05991acfa9a26c08a6` |
| `retrievals.parquet` (`replay-02`) | `a7358ee79cdd13d1a73ac849aa4314dc4091e52a112a206fcff916e2839d6bc3` |
| `raw_inventory.parquet` (`replay-02`) | `339a595a25b55135fc4cc85687e8c64f31e7fbfeaa73d51cf8661f62b5cebbb6` |
| `eligible_extraction_inputs_replay02.jsonl` | `3c40671fe1ed8ec758dc85a4bccb103e16802292a9ba43568fd385952bf3386f` |
| `src/kg_pipeline/inventory.py` | `daf9f3323b8c48385022c55c17450ed06b809cd748099728fdf9251cc92588b8` |
| `src/kg_pipeline/tuoitre_parser_v2.py` | `d5b23a2b50da8705321a19347a4e4b5314fdeb074532759db0b56322ed33213d` |

Phân bố mẫu tất định (`max 10` blob phân biệt mỗi nhóm theo cặp `nguồn × (<100 / >=100)` + ghi riêng `3` mẫu chẩn đoán đã xem trước đó):

| Nhóm | Tổng membership (`distinct_blobs`) | Số mẫu đã chọn & kiểm tra | Ghi chú |
|---|---:|---:|---|
| `known_diagnostic_samples` (Tuổi Trẻ `59..76` ký tự) | `3` | `3` | `e5f75db4…` (`76`), `b696cecb…` (`59`), `a28a699d…` (`61`) |
| `tuoitre_congnghe__lt_100` | `1.522` (`1.522`) | `10` | Đại diện nhóm `< 100` ký tự (`99,54%` Tuổi Trẻ) |
| `tuoitre_congnghe__ge_100` | `7` (`7`) | `7` | Toàn bộ `100%` nhóm `>= 100` của Tuổi Trẻ (`100..104` ký tự) |
| `vnexpress_sohoa__lt_100` | `34` (`34`) | `10` | Đại diện nhóm `< 100` ký tự (`0,94%` VnExpress) |
| `vnexpress_sohoa__ge_100` | `3.584` (`3.584`) | `10` | Đại diện nhóm `>= 100` ký tự của VnExpress |
| **Tổng mẫu chẩn đoán chi tiết** | **5.147** | **40** | Lưu từng mẫu tại [`sample_audit.jsonl`](sample_audit.jsonl) |

Ngoài `40` mẫu trong [`sample_audit.jsonl`](sample_audit.jsonl), đã chạy probe chỉ đọc bổ sung trên **toàn bộ `1.529` blob Tuổi Trẻ** và **toàn bộ `34` blob VnExpress `< 100` ký tự** của `replay-02` để đo độ phủ chính xác mà không suy đoán ngoài dữ liệu quan sát được.

---

## 2. Kết quả đối chiếu HTML gốc với `body_blobs` theo từng nhóm

### Bảng trả lời 4 câu hỏi chẩn đoán

| Nhóm | 1. Đúng bài viết? | 2. Đủ thân bài? | 3. Mất tiêu đề / sapo? | 4. Dính tin liên quan hay thông báo lỗi? |
|---|---|---|---|---|
| **Tuổi Trẻ `< 100`** (`3` known + `10` mẫu) | **KHÔNG** (`0/13` mẫu) | **KHÔNG** (`50..83` ký tự) | **Mất cả 3** (tiêu đề, sapo, thân bài) | **Dính 100% tin liên quan** (`article.box-category-item`), `0` trang lỗi |
| **Tuổi Trẻ `>= 100`** (`7/7` mẫu) | **KHÔNG** (`0/7` mẫu) | **KHÔNG** (`100..104` ký tự) | **Mất cả 3** (tiêu đề, sapo, thân bài) | **Dính 100% tin liên quan** (`article.box-category-item`), `0` trang lỗi |
| **VnExpress `< 100`** (`10` mẫu; quét `34/34`) | **ĐÚNG BÀI** (`10/10`; `34/34` có `fck_detail`) | **Bài video/slide tự thân ngắn** (`35..80` ký tự caption/byline; `29/34` có video, `3/34` có slide) | **Mất `p.description` (`100..173` ký tự) và thường thiếu `h1.title-detail` chuẩn** vì nằm ngoài `article.fck_detail` | **Không dính tin liên quan, `0` trang lỗi** |
| **VnExpress `>= 100`** (`10` mẫu) | **ĐÚNG BÀI** (`10/10`) | **ĐỦ** (`1.925..9.762` ký tự, `7..34` đoạn trong `article.fck_detail`) | **Mất một phần theo layout:** `6/10` (`sidebar-1`) thiếu `h1.title-detail` & `p.description` (`91..178` ký tự); `4/10` (`main.clearfix`) giữ cả title & sapo | **Không dính tin liên quan, `0` trang lỗi** |

### Bằng chứng cụ thể

1. **Tuổi Trẻ (`20/20` mẫu chi tiết + `1.529/1.529` quét toàn tập):**
   - Trong toàn bộ `20/20` mẫu Tuổi Trẻ (`3` known `59..76` ký tự + `10` `< 100` `50..83` ký tự + `7` `>= 100` `100..104` ký tự), `extract_body()` chọn selector `"article"`, gặp từ `2` đến `3` thẻ `<article>` sau `decompose()`, và lấy đúng phần tử đầu tiên: `<article class="box-category-item">` nằm trong `<div class="box-category-middle">`.
   - Ví dụ điển hình từ mẫu đã khóa `e5f75db4…`: `h1` của bài gốc là *"Công bố mô hình AI có thể 'nhìn thấy' bệnh tật của bạn trước cả chục năm"*, trong khi `body_blobs` thu được lại là *"Máy X-quang AI tầm soát 95 biểu hiện bất thường của người bệnh tại trạm y tế"* (`76` ký tự) — hoàn toàn là một bài tin liên quan khác.
   - Khi chạy thử `tuoitre_parser_v2.parse_tuoitre(html)` trên `20/20` mẫu chi tiết: **`20/20 OK`**, tổng độ dài `text` đạt `1.239..4.592` ký tự.
   - Khi quét chỉ đọc toàn bộ **`1.529` blob Tuổi Trẻ** trong `replay-02`:
     - **`1.520 / 1.529` (`99,41%`)** parse thành công bằng `tuoitre_parser_v2`: `text` (`title + sapo + body`) đạt `min = 167`, `p5 = 1.674`, `median = 3.119`, `max = 12.483` ký tự (`1` bài `text < 200`); riêng `body` đạt `p5 = 1.455`, `median = 2.889`, `max = 12.264` ký tự (`4` bài `body` rỗng nhưng vẫn có `title + sapo >= 167`).
     - **`9 / 1.529` (`0,59%`)** lỗi ở `parse_tuoitre`:
       - `5` blob lỗi `TUOITRE_DATE_PUBLISHED_MISSING`: tất cả `5/5` đều có đủ `h1.detail-title`, `detail-sapo` và `div[data-role="content"]`, chỉ thiếu `datePublished` trong JSON-LD.
       - `4` blob lỗi `TUOITRE_ARTICLE_FIELDS_MISSING`: tất cả `4/4` đều **vẫn có `div[data-role="content"]`**, chỉ thiếu `h1.detail-title` và `detail-sapo` (layout bài đặc biệt, ví dụ `94fb783e86c3`, `2048587ca328`, `8295e706b1a5`, `6f129a7a6b99`).
     - Như vậy `div[data-role="content"]` hiện diện trong **`1.529 / 1.529` (`100%`)** blob Tuổi Trẻ.

2. **VnExpress `< 100` (`10` mẫu đọc chi tiết + `34/34` quét toàn nhóm):**
   - Trong `10/10` mẫu kiểm tra chi tiết (`35..80` ký tự), `extract_body()` chọn đúng `article.fck_detail` (`article_count_after_decompose = 1`), tất cả đều có `has_title_detail=true`, `has_description=true` (`100..173` ký tự), `fck_para_count = 1`, và `has_video_player=true`. Nội dung trong `article.fck_detail` là đoạn mô tả ngắn cạnh trình phát video hoặc dòng tên tác giả/nguồn (ví dụ `8e89802f…`: `35` ký tự *"Toàn cảnh Tech Awards 2025 Văn Ngọc"*; `f99496a1…`: `50` ký tự *"Mạng lưới ngầm nuôi dưỡng rừng cây Video: NOVA PBS"*), trong khi sapo thực sự ở `p.description` (`171` và `123` ký tự) nằm bên ngoài `<article class="fck_detail">`.
   - Quét đủ **`34 / 34`** blob VnExpress `< 100` ký tự xác nhận: `34/34` có `h1.title-detail`, `34/34` có `p.description`, `34/34` có `article.fck_detail`, `29/34` có thành phần video và `3/34` có thành phần slide ảnh; `0` trường hợp mất `article.fck_detail` hay trang lỗi.

3. **VnExpress `>= 100` (`10` mẫu đọc chi tiết):**
   - `10/10` mẫu chọn đúng `article.fck_detail` (`1.925..9.762` ký tự, `7..34` đoạn), `has_video_player=false`.
   - Phân hóa rõ 2 cấu trúc DOM:
     - `6/10` mẫu chuẩn (`parent_tag="div"`, `parent_classes=["sidebar-1"]`, như `00158935…`, `19a54c5e…`, `3488fed1…`, `b37ba50d…`, `ccaf8cb6…`, `e5b03cab…`): `body_blobs` đi thẳng vào đoạn mở đầu thân bài, bỏ sót `h1.title-detail` và `p.description` (`143..178` ký tự); đáng chú ý ở `19a54c5e…`, bước `decompose()` của `extract_body()` làm `h1_text` rỗng `""` dù `h1.title-detail` tồn tại trong HTML gốc.
     - `4/10` mẫu layout mở rộng (`parent_tag="main"`, `parent_classes=["clearfix"]`, như `4ee127c3…`, `689713cd…`, `832f5b50…`, `9a7702e3…`): `article.fck_detail` đã chứa sẵn tiêu đề và sapo (`p.description` `91..155` ký tự) ở phần đầu.

---

## 3. Phân tích nguyên nhân gốc tại `inventory.py:537` và đối chiếu parser sẵn có

1. **Hàm hiện tại ([`src/kg_pipeline/inventory.py#L537-L605`](../../src/kg_pipeline/inventory.py#L537-L605), `PARSER_VERSION = "html_body_extract_v1"` tại [`inventory.py#L60`](../../src/kg_pipeline/inventory.py#L60)):**
   - Điểm gọi tại [`inventory.py#L1676`](../../src/kg_pipeline/inventory.py#L1676) truyền đúng hai tham số `(info["path"], info["content_type_detected"])`, hoàn toàn **không biết `source_id`**. Cache `extraction_cache` tại [`inventory.py#L1665-L1677`](../../src/kg_pipeline/inventory.py#L1665-L1677) cũng chỉ khóa theo `raw_hash`.
   - Sau khi `soup(["script", "style", "noscript", "template", "svg", "iframe", "form", "button", "nav", "footer", "aside", "header"]).decompose()` chạy, `extract_body()` duyệt tuần tự danh sách selector chung:
     - `("article", "article")`
     - `("article_body", "[class*='article-body'], [class*='article__body'], [class*='content-detail']")`
     - `("main", "main")`
     - `("body", "body")`
   - Vì `"article"` đứng đầu và chỉ lấy **node đầu tiên (`soup.select_one(selector)`)**, nên mọi trang Tuổi Trẻ có card tin liên quan `<article class="box-category-item">` đứng trước nội dung bài đều bị cắt nhầm sang teaser `50..104` ký tự. Ngoài ra `decompose()` xóa mọi thẻ `<header>`, dẫn tới mất `h1` trên một số mẫu HTML đặt tiêu đề trong `<header>`.
2. **Parser sẵn có ([`src/kg_pipeline/tuoitre_parser_v2.py`](../../src/kg_pipeline/tuoitre_parser_v2.py), `PARSER_VERSION = "tuoitre_parser_v2"`):**
   - Trong repo đã tồn tại sẵn `parse_tuoitre(html)` (chú thích đầu tệp đã ghi nhận lỗi `article` `45-85 chars, finding F12`), dùng `h1.detail-title`, `p.detail-sapo, h2.detail-sapo` và `div[data-role="content"]` (đã loại `_NOISE_CLASS`), trả về `title`, `sapo`, `body`, `text`, `published_at`.
   - Kiểm tra toàn bộ `src/` xác nhận chưa có parser HTML riêng nào khác ngoài `tuoitre_parser_v2.py` (`vnexpress` chưa có file parser riêng).

---

## 4. Phạm vi đề xuất cho bản sửa parser tối thiểu (chưa triển khai trong wave này)

1. **Điều phối theo `source_id` + nâng `PARSER_VERSION` trong `inventory.py`:**
   - Truyền `source_id` (lấy từ tập retrieval/inventory của blob; khóa `extraction_cache` theo `(raw_hash, source_id)` hoặc cấu hình nguồn) vào `extract_body()` và nâng `PARSER_VERSION` (ví dụ `html_body_extract_v2`) để `body_variant_id` tại [`inventory.py#L1685-L1693`](../../src/kg_pipeline/inventory.py#L1685-L1693) tách biệt hoàn toàn với run `html_body_extract_v1`.
2. **Nối `tuoitre_parser_v2` cho nguồn `tuoitre_congnghe`:**
   - Tái sử dụng logic `h1.detail-title`, `p.detail-sapo / h2.detail-sapo` và `div[data-role="content"]` (loại `_NOISE_CLASS`) từ `tuoitre_parser_v2.py` thay cho `soup.select_one("article")`.
   - Lưu ý xử lý rõ `9 / 1.529` trường hợp biên trước khi nối production: tách kiểm tra JSON-LD `datePublished` khỏi bước trích xuất thân bài để không loại oan `5` bài có đủ `h1/sapo/content`; định nghĩa cách xử lý tường minh cho `4` bài có `div[data-role="content"]` nhưng thiếu `h1.detail-title` (fallback tìm `h1` bài viết hoặc gắn cờ cấu trúc) và `4` bài `body` rỗng nhưng còn `title + sapo`.
3. **Bổ sung rule trích xuất cho `vnexpress_sohoa`:**
   - Trước khi `decompose("header")` chạy hoặc bằng selector tường minh cho `vnexpress_sohoa`, lấy `h1.title-detail`, `p.description` (khi chưa nằm trong `article.fck_detail`), và `article.fck_detail` (tránh trùng lặp title nếu dòng đầu `fck_detail` đã lặp lại chính xác `title`). Cách này vừa khôi phục sapo/title cho layout `sidebar-1`, vừa giữ đủ `title + sapo` (`~150–250+` ký tự) cho `34` bài video/photo ngắn mà không ảnh hưởng đến bài `main.clearfix`.
4. **Quy tắc giữ nguyên độ dài `< 100` ký tự:**
   - Tuyệt đối không thêm bộ lọc loại bỏ tự động bài `< 100` ký tự. Chỉ gắn cờ mô tả (ví dụ `SHORT_BODY_LT_200_CHARS` / thông số thành phần) sau khi parser đúng theo nguồn đã chạy.

---

## 5. Trạng thái các gate & artifact giữ nguyên

- **Trạng thái nghiệm thu `M1-BODY-QUALITY-01`:** Hoàn tất chẩn đoán ngoại tuyến trên `replay-02` (`40` mẫu khóa + quét chỉ đọc `1.529` blob Tuổi Trẻ & `34` blob VnExpress `< 100`); xác định nguyên nhân gốc và phạm vi sửa parser tối thiểu.
- **Chưa thực hiện (giữ nguyên chặn):** Chưa sửa parser trong `inventory.py` / `tuoitre_parser_v2.py`, chưa chạy lại `inventory` mới, chưa mở `Stage 4.5` (clustering/source lineage), `Stage 4.9` (trích xuất quan hệ), `document_clusters`, `Gate A`, `G1/G2`, `Stage 4.10+`, `v3.1`, `304/319` Dev hay `data/locked_test/`.
