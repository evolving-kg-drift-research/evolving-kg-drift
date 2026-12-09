# Kế Hoạch Thực Hiện Song Song 3 Luồng Tối Ưu: Mở Rộng (+2.350 Bài) & Tăng Tốc Xác Thực Dữ Liệu Nghiên Cứu

- **Ngày lập:** `2026-12-07`
- **Trạng thái:** `V3 — LOCKED_FOR_EXECUTION (2026-12-07)` — Đã chốt đủ 4 quyết định và 5 điểm đối chiếu trực tiếp mã nguồn (`stage_4_6.py`, `acceptance_runner.py`, `inventory.py`, `tuoitre_parser_v2.py`, `stage46_adjudication_html.py`; `network_requests: 0`)
- **Baseline tham chiếu:** Nhánh `codex/x1-data-pilot`, commit `677d006` (đối chiếu [`docs/PROGRESS.md`](../../PROGRESS.md) ngày `2026-12-05`)
- **Mục tiêu:** Triển khai song song **3 luồng tối ưu** để mở rộng bộ dữ liệu nghiên cứu thêm **+2.350 bài mới** và gỡ các nút thắt xác thực (Stage 4.4–4.6 & Stage 4.9), đồng thời bảo toàn tuyệt đối các bất biến khoa học (`INV-01`–`INV-06`, No-API cho thu thập dữ liệu, append-only provenance, outcome blindness).

---

## 1. Phân Tích Hiện Trạng, Điểm Nghẽn & Ước Lượng Tác Động Mở Rộng Dữ Liệu

### 1.1 Hiện trạng kho dữ liệu & hạ tầng (tính đến `677d006`)

| Hạng mục | Trạng thái hiện tại | Điểm nghẽn / Ghi chú vận hành |
|---|---|---|
| **Stage 4.3 (Thu thập gốc)** | Đã khóa (`108` blocks Tuổi Trẻ) | **Cấm chạy lại `src/03b_run_tuoitre_historical_window.py`**. Mọi mở rộng phải là đợt thu thập mới (`append-only`). |
| **Stage 4.4 (`m1_s44_parser_v3_02`) & Gate A** | `EXECUTED / VERIFIED — PASS` | `5.147` strict memberships (`3.618` VnExpress Số Hóa + `1.529` Tuổi Trẻ Công Nghệ), `5.205` retrievals, `4.957` body variants. |
| **Stage 4.5 (`m1_s45_parser_v3_01`)** | `EXECUTED / VERIFIED — PASS` | `4.957` cụm, `1.608` cặp near-dup (`NO_AUTO_MERGE`), `218` cạnh lineage (`4` `ATTESTED`, `214` `UNKNOWN`). |
| **Stage 4.6 (`m1_s46_ready_08`, policy v4)** | `TECHNICAL_PREFLIGHT_PASS`, `scientific_status=BLOCKED` | Hàng đợi **`4.952` body đủ điều kiện** (`2.598` `kw=True` + `4` longform + `2.350` `kw=False`), cộng `1` bài ngoài cửa sổ `09/2026` và `4` `TITLE_SAPO_ONLY`. Hiện `content_reviews = 0`, chưa xong **60 bài hiệu chuẩn** và **~41 ca modality**. |
| **Stage 4.9 (`S49-DEV-HOSTED-01`)** | `REGISTERED / IMPLEMENTED / TESTED (offline)` | Đã có `MetaResponsesAdapter` (`muse-spark-1.3-contributor`, trần `30 USD`), chờ nạp `META_LLM_API_KEY` để chạy Smoke test 1 bài Dev và chờ chuyển tập gold 50 bài X1 (`b29f522b…`) sang Ontology 2.0 (`GOLD_ONTOLOGY_PENDING`). |
| **Hạ tầng kiểm thử & sao lưu** | Có rủi ro cần xử lý sớm | `pytest` trên Windows đang bị Windows Application Control chặn DLL `select` → **mọi bước test & xác thực phải chạy trong WSL (Python 3.11)**. Các artifact ngoài Git trong `outputs/` (run mới + bundle ~671 MB) **chưa có bản sao lưu độc lập**. |

### 1.2 Ước lượng số bài, triple, tổng thực thể và thực thể bậc cao (tại snapshot cuối T10)

Mốc thực đo của dự án trên `v3.3` ([`HANDOFF_20261122_DATASET_REDESIGN.md`](../../HANDOFF_20261122_DATASET_REDESIGN.md), [`configs/n1_h1_deg3_v33.yaml`](../../../configs/n1_h1_deg3_v33.yaml)):
- `1.621` bài cũ (extractor recall thấp, ~`0,68` triple/bài) → **`1.098` triple**, **`1.286` thực thể tại T10**, trong đó **`129` thực thể bậc ≥ 3** (~10–11%) và **`~20–28` thực thể bậc ≥ 6** (~1,5–2%).
- Gold X1 (50 bài) đo thực tế **`3,18` asserted claims/bài**; ngưỡng GO khóa cứng của Stage 4.9 là **`>= 2,5` fact đúng/bài** (sau khử trùng cạnh kỳ vọng `~2,1–2,6` triple unique/bài `INCLUDE`; số thực thể tăng dưới tuyến tính theo định luật Heaps $|V| \propto |E|^{\alpha}$ với $\alpha \approx 0,65 - 0,72$).

| Kịch bản (với Stage 4.9 đạt ngưỡng GO) | Số bài `INCLUDE` | Triple unique ước tính (T10) | Tổng số thực thể ước tính | Thực thể bậc cao (`deg >= 3`) | Thực thể rất cao (`deg >= 6`) |
|---|---:|---:|---:|---:|---:|
| **Mốc cũ `v3.3` (thực đo)** | `1.621` *(extractor cũ)* | `1.098` | `1.286` | `129` (~10–11%) | `~20–28` (~1,5–2%) |
| **KB1: Giữ nguyên `4.952` bài hiện có** | `~1.500 – 1.750` | `~3.200 – 4.500` | `~2.500 – 3.400` | **`~450 – 700`** (~18–22%) | **`~120 – 220`** (~5–7%) |
| **KB2: Hiện có + `2.350` bài mới thô** *(~55% `INCLUDE`)* | `~2.800 – 3.050` | `~6.000 – 7.800` | `~3.800 – 5.000` | **`~850 – 1.250`** (~22–26%) | **`~250 – 420`** (~7–9%) |
| **KB3: Hiện có + `2.350` bài mới đã lọc** *(100% `INCLUDE`)* | `~3.850 – 4.100` | `~8.200 – 10.500` | `~4.700 – 6.200` | **`~1.150 – 1.700`** (~25–28%) | **`~380 – 620`** (~8–10%) |

### 1.3 Phân tích đòn bẩy cốt lõi
1. **Rủi ro phình hàng đợi Stage 4.6:** Nếu crawl thêm `2.350` bài mà giữ nguyên quy trình đọc thủ công 100%, hàng đợi Stage 4.6 sẽ tăng từ `4.952` lên **`~7.302` bài**. Do đó **Luồng 1 (crawl mở rộng) bắt buộc phải chạy song song với Luồng 2 (UI review cục bộ + Amendment lọc 2 tầng `kw=False`)**.
2. **Đòn bẩy thực thể bậc cao:** Để `2.350` bài mới thực sự kéo mạnh số lượng thực thể `deg >= 3` và `deg >= 6`, nguồn mới phải tập trung đúng **chuyên mục hẹp về AI/Công nghệ lõi** (tăng tỷ lệ gắn vào thực thể cũ `p_attach`) kết hợp với **Stage 4.9 đạt ngưỡng GO** (Luồng 3) và **Entity Resolution** gộp alias.

---

## 2. Kiến Trúc Điều Phối 3 Luồng Song Song

```mermaid
flowchart LR
    subgraph L1["Luồng 1: Mở rộng +2.350 bài & S4.4/4.5"]
        L1_1["1.1 Chọn 1-2 nguồn sạch\n(robots.txt + sitemap + No-API)"]
        L1_2["1.2 Viết parser &\nSmoke test 50 bài thật"]
        L1_3["1.3 Cập nhật sources.yaml,\nstage_4_3.yaml & decision_log"]
        L1_4["1.4 Crawl song song theo domain\n(append-only + WAL)"]
        L1_5["1.5 Run mới S4.4 -> Gate A\n-> S4.5 (dedup + lineage C6)"]
        L1_1 --> L1_2 --> L1_3 --> L1_4 --> L1_5
    end

    subgraph L2["Luồng 2: Gỡ nút thắt Stage 4.6"]
        L2_1["2.1 Dựng UI review cục bộ\n(bọc review_tools.py)"]
        L2_2["2.2 Chốt ~41 ca modality &\n60 bài hiệu chuẩn (Rubric v2)"]
        L2_3["2.3 Amendment filter_policy_v5\n(lọc 2 tầng kw=False có kiểm chứng)"]
        L2_4["2.4 Chia lô review song song\ntrên nhánh kw=True"]
        L2_1 --> L2_2 --> L2_3 --> L2_4
    end

    subgraph L3["Luồng 3: Sẵn sàng Stage 4.9"]
        L3_1["3.1 Nạp META_LLM_API_KEY\nQ6 B1: Smoke test 1 bài Dev"]
        L3_2["3.2 Q6 B2: 10 bài Dev\n(khóa prompt Ontology 2.0)"]
        L3_3["3.3 Chuyển 50 bài Gold X1\nsang Ontology 2.0"]
        L3_4["3.4 Q6 B3: Chấm Gold 1 lần\n(GO / NO-GO)"]
        L3_1 --> L3_2 --> L3_4
        L3_3 --> L3_4
    end

    SYNC["Điểm hội tụ\n(Backup độc lập + Preflight PASS)"]
    S46_PROD["Stage 4.6 Production\n(pending == 0, audit PASS)"]
    S49_PROD["Stage 4.9 Production\n(Cache bất biến / Batch API)"]
    DOWN["Snapshot -> G1/G2 -> M2/M4"]

    L1_5 --> SYNC
    L2_4 --> SYNC
    L3_4 --> SYNC
    SYNC --> S46_PROD --> S49_PROD --> DOWN
```

---

## 3. Kế Hoạch Chi Tiết Luồng 1 — Mở Rộng +2.350 Bài & Xác Thực Stage 4.4–4.5

### Bước 1.1 — Khảo sát & chọn nguồn mới đã chốt: GenK & VietNamNet (+ rà bổ sung VnExpress)
- **Nguồn đã chốt:**
  - **2 nguồn mới chủ lực:** **GenK (`genk.vn`)** và **VietNamNet (`vietnamnet.vn`, chuyên mục Công nghệ / Thông tin & Truyền thông)**.
  - **VnExpress (`vnexpress.net`):** Đã có sẵn `3.618` memberships (`so-hoa` + `khoa-hoc-cong-nghe`); chỉ rà xem còn nhánh/chuyên mục AI bổ sung nào chưa nằm trong đợt trước để tránh crawl trùng URL cũ.
- **Ràng buộc phạm vi:** Giữ nguyên cửa sổ thời gian **`2025-03-01` → `2026-08-31`** trong [`config/corpus_scope.yaml`](../../../config/corpus_scope.yaml) để đồng nhất 10 snapshot.
- **Tiêu chí kiểm tra trước khi crawl:**
  1. `robots.txt` công khai cho phép thu thập HTML/sitemap.
  2. Có `sitemap.xml` tĩnh phân theo tháng/ngày hoặc trang chuyên mục HTML công khai ổn định.
  3. Ưu tiên chuyên mục/tag hẹp về AI / Trí tuệ nhân tạo / Công nghệ lõi (nâng tỷ lệ `INCLUDE` lên ~60–75% mà vẫn tuân thủ `INV-06` vì chỉ dựa trên cấu trúc chuyên mục công khai).
  4. Có `JSON-LD datePublished` + meta tags ngày công bố đồng nhất theo `UTC+7`.
- **Cấm tuyệt đối (`AGENTS.md §9.1`):** Không dùng `/api/...`, search API, API phân trang hay hosted data API. Không chạy lại `src/03b_run_tuoitre_historical_window.py`.

### Bước 1.2 — Viết parser & Fail-fast smoke test trên 50 bài thật
- Viết parser tách thân bài + ngày công bố cho nguồn mới (`genk.vn`, `vietnamnet.vn`), tách biệt theo phiên bản parser rõ ràng.
- **Hợp đồng `body_text` bắt buộc:** Parser của mọi nguồn mới **bắt buộc nối đủ `title + sapo + body` vào `body_text`** (đồng nhất với [`src/kg_pipeline/tuoitre_parser_v2.py:67-69`](../../../src/kg_pipeline/tuoitre_parser_v2.py#L67-L69) và [`src/kg_pipeline/inventory.py:801-824`](../../../src/kg_pipeline/inventory.py#L801-L824), vì `document_bundle` của Stage 4.6 chỉ truyền `body_text`).
- **Quy tắc ngày công bố bắt buộc:** Chỉ nhận ngày công bố có căn cứ từ JSON-LD/meta tags sở hữu bởi bài báo; tuyệt đối không lấy `dateModified`/`lastmod` hay `retrieved_at_real`.
- **Fail-fast gate:** Tải và kiểm chứng trên **50 bài thật** của nguồn mới. Chỉ chuyển sang bước 1.3 khi **100% (50/50)** bài trích được thân bài sạch (không dính khung tin liên quan, không mất nội dung chính) và có ngày công bố hợp lệ trong cửa sổ.

### Bước 1.3 — Đăng ký cấu hình & khóa quyết định (append-only)
- Cập nhật [`config/sources.yaml`](../../../config/sources.yaml): tăng `source_registry_version`, thêm thông tin nguồn mới.
- Cập nhật [`config/stage_4_3.yaml`](../../../config/stage_4_3.yaml): thêm cấu hình nguồn mới, **giữ nguyên 100% block `tuoitre_locked` (`108` blocks, `aggregate_sha256: 95d01d7e…`)**.
- Append 1 dòng quyết định mở rộng nguồn vào `decisions/decision_log.jsonl` (bảo toàn prefix byte) và cập nhật baseline cấu hình LF mới.

### Bước 1.4 — Crawl append-only song song theo từng domain
- Chạy song song theo domain (mỗi domain 1 worker độc lập, tuân thủ `request_delay_seconds: 0.5`/domain theo [`config/stage_4_3.yaml`](../../../config/stage_4_3.yaml)). Với 2 domain, tải `2.350` trang HTML mất ~10–15 phút.
- Lưu toàn bộ raw HTML `.bin`, `raw_blob_sha256`, WAL log (`attempt_id`, HTTP status, `retrieved_at_real`) và metadata Wayback (nếu dùng) vào thư mục đợt thu thập mới. **Không chạm vào `5.147` raw blobs cũ.**

### Bước 1.5 — Hợp nhất Stage 4.4 → Gate A → Stage 4.5 (run mới trong WSL Python 3.11)
- Khởi tạo run mới (giữ nguyên bất biến `m1_s44_parser_v3_02` và `m1_s45_parser_v3_01`).
- Chạy `inventory --verify-inputs` với đa luồng tất định (`--workers N`, tái sử dụng kết quả parse/hash của `5.147` bài cũ, chỉ parse mới `2.350` bài) → tổng hợp nhất `~7.497` memberships / `~7.307` body variants.
- Chạy `verify --gate A` (yêu cầu **`12/12 PASS`**, 0 lỗi FK).
- Chạy Stage 4.5 (`exact_body_sha256_v1` + `shingle_5_jaccard_candidate_v1` + `lineage_edges`): đặc biệt kiểm tra trùng lặp **chéo nguồn** (các báo Việt Nam dịch lại cùng nguồn Reuters/Bloomberg/TechCrunch) và giữ chặt guard C6 (`is_syndicated_copy=null` khi thiếu chứng cứ).

---

## 4. Kế Hoạch Chi Tiết Luồng 2 — Gỡ Nút Thắt Stage 4.6

### Bước 2.1 — Nâng cấp & sửa 3 điểm bắt buộc ở công cụ review sẵn có trong repo
- **Tái sử dụng có kiểm soát:** Repo đã có sẵn [`scripts/stage46_adjudication_html.py`](../../../scripts/stage46_adjudication_html.py) (phiếu HTML offline, stdlib-only tránh lỗi DLL Windows) và [`scripts/review_stage46_interactive.py`](../../../scripts/review_stage46_interactive.py) (dùng cùng quy tắc `exact_span()` với `review_tools.compute_exact_span`).
- **3 điểm bắt buộc phải sửa ở [`scripts/stage46_adjudication_html.py:86-198`](../../../scripts/stage46_adjudication_html.py#L86-L198) trước khi dùng cho hàng đợi chung hoặc mẫu mù FNR `n = 200`:**
  1. `collect()` (dòng `86–145`) đang hardcode lô 60 bài và tra ý kiến AI theo thứ tự `1..60` (`mine[n]`, `v1[h]`, `v2[h]`) → nạp tập bài khác sẽ lỗi `KeyError`.
  2. `to_row()` (dòng `197`) đang hardcode `saw_ai_proposals_before_review=True` + chuỗi tiếp xúc AI của đợt 60 bài → nếu dùng cho mẫu mù FNR 200 bài hoặc reviewer mới (R02/R03) sẽ ghi sai trạng thái độc lập (vi phạm D4).
  3. Bổ sung chế độ `--mode queue --blind`: không nhúng `opinions`, ghi `saw_ai_proposals_before_review=false`, chia file HTML theo lô `50–100` bài để trình duyệt không bị nặng khi mở hàng nghìn bài; giữ nguyên chế độ cũ cho hồ sơ 60 bài.

### Bước 2.2 — Commit bản chấm 60/60 hiệu chuẩn & chốt ~41 ca modality
- **Lô hiệu chuẩn 60 bài:** Bản chấm `60/60` tại `docs/audit/M1-S46-RUBRIC-V2-01/calibration_review_template_v2.jsonl` hiện mới nằm cục bộ (chưa commit) → kiểm tra hợp lệ theo [`rubric_v2.md`](../../audit/M1-S46-RUBRIC-V2-01/rubric_v2.md) và **commit ngay** để khóa audit trail.
- **Modality (~41 bài):** Hoàn tất `docs/audit/M1-S46-RUBRIC-V2-01/modality_review_template_v1.jsonl` (ưu tiên xử lý theo cặp song sinh `similarity >= 0.90`), sau đó chạy:
  ```bash
  python scripts/export_stage46_reviews.py check-modality
  ```
  Yêu cầu: 0 dòng thiếu, 0 cặp song sinh mâu thuẫn.

### Bước 2.3 — Đặc tả cứng hóa Amendment lọc 2 tầng có kiểm chứng (`filter_policy_v5` / `AMEND-2026-006`)
Áp dụng **4 điều kiện bắt buộc** đã đối chiếu trực tiếp mã nguồn:

1. **Điều kiện 1 — Tầng 1 High-Recall Offline (`tier1_high_recall_lexicon_v1`):**
   - **Cấm dùng nguyên bộ 16 từ khóa v1** để loại thẳng `kw=False` (vì kiểm tra thực tế cho thấy `kw=False` vẫn sót bài AI rõ rệt như ChatGPT / OpenAI / GPT-5.6).
   - `stage_4_6.py` chỉ quét trên `body_text` (vì `body_text` đã nối sẵn `title + sapo + body` theo hợp đồng parser ở Bước 1.2).
   - Dùng **bộ từ điển/regex tất định có phiên bản + SHA-256** chạy 100% offline (cấm hosted LLM cho Stage 4.6 theo `data_pipeline_spec.md §23`), nhất quán dùng biên `(?<!\w)...(?!\w)` như `matches_domain_keywords()`:
     - *Lớp A (exact-case + word-boundary):* `(?<!\w)AI(?!\w)`, `(?<!\w)A\.I\.(?!\w)`, `(?<!\w)LLM(?!\w)`, `(?<!\w)GPT-?(?:\d|o\d)(?!\w)` (bắt đủ `GPT4`, `GPT4o`, `GPT-o1`, `GPT-o3`), `(?<!\w)NPU(?!\w)`, `(?<!\w)AGI(?!\w)`, `(?<!\w)RAG(?!\w)`.
     - *Lớp B (case-insensitive):* `GenAI`, `AI-powered`, `OpenAI`, `ChatGPT`, `Claude`, `Anthropic`, `Gemini`, `DeepSeek`, `Grok`, `Copilot`, `Sora`, `Perplexity`, `Qwen`, `Llama`, `Midjourney`, `Mistral`, `Cohere`, `xAI`, `Hugging Face`, ...
     - *Lớp C (cụm từ tiếng Việt đầy đủ dấu):* `trí tuệ nhân tạo`, `học sâu`, `học máy`, `mạng nơ-ron`, `mô hình ngôn ngữ lớn`, `trợ lý ảo`, `thị giác máy tính`, `tạo sinh`, `chip ai`, `trung tâm dữ liệu ai`, ... — **đối chiếu trên bản sao chuẩn hóa Unicode NFC** (chỉ để khớp regex Tầng 1, tuyệt đối không sửa `body_text` gốc làm lệch chỉ số span).
   - **Lan truyền cặp song sinh (`similarity >= 0.90`):** Truyền danh sách cặp từ `near_duplicate_candidates.parquet` vào `build_filter_decisions()` (fail-closed nếu thiếu bảng khi chạy v5) và **khóa quy tắc lan truyền theo thành phần liên thông (connected components)** để đảm bảo đối xứng, bắc cầu và bất biến theo thứ tự cặp (`INV-04`).

2. **Điều kiện 2 — Kiểm chứng FNR trên mẫu `n = 200` (khóa trước theo `INV-06`):**
   - **Thời điểm rút mẫu:** Chạy **sau khi Luồng 1 hợp nhất xong GenK + VietNamNet**, phân tầng đủ `source_id × 3 cửa sổ 6 tháng` bằng seed hash tất định khóa trước (`sha256("s46_v5_fnr_sample|" + body_variant_id)`).
   - **Cận trên CI 95% Clopper–Pearson (2 phía) với `n = 200`:** `0/200 → 1,83%`, `1/200 → 2,75%`, `2/200 → 3,57%`.
   - **Ngưỡng PASS khóa cứng trước khi mở mẫu:**
     - Cận trên 95% trên *strict* (`INCLUDE` only) **`<= 2,0%` (`0/200`)**.
     - Cận trên 95% trên *conservative* (`INCLUDE + PENDING` theo Q1–Q13) **`<= 3,6%` (`<= 2/200`)**.
   - **Xử lý `PENDING` khi vào Production:** Giữ nguyên nhãn `PENDING` trong báo cáo FNR gốc (bất biến), nhưng mọi ca `PENDING` phát sinh trong mẫu 200 bài phải được phân xử xong trước khi đóng gói `content_reviews.json` Production để thỏa `audit_is_accepted()` (`audit["pending"] == 0`, [`src/kg_pipeline/stage_4_6.py:823`](../../../src/kg_pipeline/stage_4_6.py#L823)).
   - **Quy tắc NO-GO bắt buộc:** Nếu mẫu 200 bài trượt ngưỡng FNR, **cấm chỉnh từ điển rồi chấm lại trên cùng 200 bài đó** — phải nâng từ điển lên `v1.1` và rút một mẫu `200` bài mới tách rời hoàn toàn.

3. **Điều kiện 3 — 3 điểm sửa bắt buộc trong `stage_4_6.py` & `acceptance_runner.py` (cấm giả nhãn/span):**
   - **Thứ tự ưu tiên ([`src/kg_pipeline/stage_4_6.py:440-478`](../../../src/kg_pipeline/stage_4_6.py#L440-L478)):** Nhánh `OUTSIDE_DOMAIN_TIER1_VERIFIED` bắt buộc đặt **SAU** `BODY_REVIEW_BLOCKED` (dòng `459–462`) và `MODALITY_REVIEW_REQUIRED` (dòng `463–469`), ngay **TRƯỚC** `CONTENT_REVIEW_REQUIRED` (dòng `470–471`), và **chỉ khi `review is None`** — tránh loại oan bài `TITLE_SAPO_ONLY` bị khuyết thân bài và không bao giờ ghi đè nhãn người.
   - **Whitelist tham chiếu ([`src/kg_pipeline/acceptance_runner.py:104-108`](../../../src/kg_pipeline/acceptance_runner.py#L104-L108) & `scripts/prepare_stage46_package.py`):** Mở `allowed_req_sets` riêng cho v5 bổ sung `tier1_filter_spec` và `fnr_validation_report` (giữ nguyên v3/v4).
   - **Tách 3 tầng hậu kiểm ([`src/kg_pipeline/stage_4_6.py:528-537`](../../../src/kg_pipeline/stage_4_6.py#L528-L537)) & khóa mẫu FNR:** Nâng `audit_version` thành `stage46_membership_audit_v2` tách đủ 3 tầng `INCLUDE (>= 20)`, `EXCLUDE_HUMAN (>= 20)`, `OUTSIDE_DOMAIN_TIER1_VERIFIED (>= 20)`; xác minh fail-closed `tier1_filter_sha256`, `fnr_validation_report_sha256` (`status == "PASS"`, `sample_size >= 200`), tính lại tất định `tier1_matched == False`, ghi đủ 2 hash vào `basis_json`, và **bắt buộc mọi `body_variant_id` trong danh sách mẫu `fnr_validation_report` phải có human review tương ứng** (không được rơi vào `review is None`).

4. **Điều kiện 4 — Cơ chế văn bản (`AMEND-2026-006.yaml` + `decision_log.jsonl`) & thời điểm áp dụng:**
   - Mở bản ghi chuẩn hóa `amendments/AMEND-2026-006.yaml` (không đụng `configs/protocol_v1.yaml` đang ở `v1-draft`) + append `decisions/decision_log.jsonl`.
   - Đồng thời ghi nhận chính thức bộ quy tắc ranh giới **Q1–Q13** của [`rubric_v2_addendum_01.md`](../../audit/M1-S46-RUBRIC-V2-01/rubric_v2_addendum_01.md) vào `decisions/decision_log.jsonl` cho toàn hàng đợi (kèm khai báo trung thực rằng Q1–Q13 được chốt sau khi xem AI trên 60 bài hiệu chuẩn).
   - Áp `filter_policy_v5` **một lần duy nhất trên tập hợp nhất (`~7.302` bài)** sau khi Luồng 1 hoàn tất Stage 4.5.

### Bước 2.4 — Chia lô review song song & chuẩn bị bàn giao Stage 4.6
- Sau khi xong 60 bài hiệu chuẩn và chốt policy v5, chia nhánh `kw=True` (cũ + mới) thành các lô theo tháng/nguồn cho 2–3 người review song song trên UI cục bộ.
- Export `content_reviews.json` + `pending_reviews.json` (đảm bảo `pending == 0` cho tập production) → chạy `acceptance_audit` → trình phê duyệt `execution_approval`.

---

## 5. Kế Hoạch Chi Tiết Luồng 3 — Sẵn Sàng Stage 4.9 (Hosted LLM & Gold Ontology 2.0)

Thực hiện nghiêm ngặt theo cấu hình đã đăng ký tại [`configs/s49_dev_hosted_extractor_pilot_v1.yaml`](../../../configs/s49_dev_hosted_extractor_pilot_v1.yaml) và [`S49-DEV-HOSTED-01/REGISTRATION.md`](../../audit/S49-DEV-HOSTED-01/REGISTRATION.md).

### Bước 3.1 — Q6 Bước 1: Smoke test 1 bài Dev (`muse-spark-1.3-contributor`)
- Nạp `META_LLM_API_KEY` vào biến môi trường shell (tuyệt đối không sửa adapter để đọc `.env`).
- Chạy 1 bài Dev (`is_smoke_test: true`, tính vào trần `30.0 USD`), kiểm tra:
  1. Output JSON khớp schema Ontology 2.0 và span verbatim.
  2. Trường `usage` thực tế (`input`, `cached`, `output`, `reasoning` tokens) và đối chiếu giá USD.
  3. Xác nhận Meta API có hỗ trợ **Batch API** và **prompt caching** (`$0.002/1M` cached input) hay không.
- **DỪNG và báo cáo** sau Bước 1.

### Bước 3.2 — Q6 Bước 2: Tinh chỉnh & khóa prompt trên 10 bài Dev
- Chạy thử trên 10 bài Dev, tinh chỉnh prompt cho đủ 11 quan hệ Ontology 2.0 (đặc biệt phân biệt `developed_by` vs `released_by`, và các thuộc tính bắt buộc của `is_CEO_of`, `released_by`, `integrated_into`).
- Đo chi phí USD/bài thực tế, xác minh cache bất biến `llm_cache.py` (replay 0 network requests), khóa SHA-256 của prompt.
- **DỪNG và báo cáo** sau Bước 2.

### Bước 3.3 — Chuyển tập Gold 50 bài X1 (`b29f522b…`) sang Ontology 2.0
Thực hiện chính xác theo bảng ánh xạ đã khóa tại [`ontology_v1_1_to_v2_0_mapping_v1.yaml`](../../audit/S49-DEV-HOSTED-01/ontology_v1_1_to_v2_0_mapping_v1.yaml):

| Nhóm ánh xạ | Quan hệ | Cách thực hiện |
|---|---|---|
| **`EXACT_1_TO_1`** (7 quan hệ) | `acquired_by`, `version_of`, `succeeded_by`, `partners_with`, `invested_in`, `based_on`, `works_at` | Viết script chuyển tự động 1–1 giữ nguyên provenance & span. |
| **`MANUAL_RELABEL`** (3 quan hệ) | `is_CEO_of` (`role_qualifier`, `tenure_cycle_id`), `released_by` (`event_stage`, `org_role`, `release_edition_key`), `integrated_into` (chỉ giữ EFFECTIVE & ASSERTED giữa thực thể có tên) | Người gán nhãn lại từng dòng dựa trên văn bản gốc của 50 bài gold. |
| **`NEW_IN_V2_0`** (1 quan hệ) | `developed_by` (`full_text_reread_required: true`) | **Bắt buộc người đọc lại toàn văn cả 50 bài gold** để gán `developed_by` và tách bạch với `released_by` (không suy từ nhãn cũ). |

- Khóa tệp Gold Ontology 2.0 mới bằng SHA-256, ghi nhận vào decision log và gỡ trạng thái `GOLD_ONTOLOGY_PENDING`.

### Bước 3.4 — Q6 Bước 3: Chấm Gold 1 lần duy nhất
- Chỉ chạy sau khi prompt đã khóa và `GOLD_ONTOLOGY_PENDING` đã được gỡ.
- **Ràng buộc Contributor mode:** Chỉ gửi nội dung bài báo công khai + hướng dẫn + ontology/schema; **cấm gửi nhãn gold, nhãn review, `data/locked_test/`, API key**. Chấm điểm hoàn toàn cục bộ.
- **Ngưỡng GO bất biến:** `precision >= 0.85`, `precision_ci_lower >= 0.75`, `recall >= 0.60`, `>= 2.5` fact đúng/bài, `span_verified >= 0.95`, `<= 2/50` bài lỗi đầu cuối.
- **Nếu `NO-GO`:** Không thử model khác trên cùng bộ gold; thực hiện đúng thứ tự dự phòng: `(i)` dùng `muse-spark-1.3-contributor` đề xuất claim + người xác nhận từng claim (`data_pipeline_spec.md §23`), hoặc `(ii)` mở amendment mới kèm bộ gold mới.

---

## 6. Điểm Hội Tụ, Timeline Dự Kiến, Kiểm Chứng & Ma Trận Rủi Ro

### 6.1 Timeline song song dự kiến (5–7 ngày)

| Thời gian | Luồng 1 (Mở rộng +2.350 bài) | Luồng 2 (Stage 4.6) | Luồng 3 (Stage 4.9) |
|---|---|---|---|
| **Ngày 1** | Khảo sát `robots.txt` + `sitemap.xml` 1–2 nguồn mới; viết parser | Dựng `scripts/stage46_review_ui.py` + unit test offline | Nạp `META_LLM_API_KEY`; chạy Q6 Bước 1 (1 bài Dev) & báo cáo |
| **Ngày 2** | Smoke test 50 bài thật (100% PASS); đăng ký config & `decision_log` | Chốt ~41 ca modality (`check-modality` PASS); bắt đầu 60 bài hiệu chuẩn | Chạy Q6 Bước 2 (10 bài Dev); viết script chuyển 7 quan hệ `EXACT_1_TO_1` |
| **Ngày 3** | Crawl song song +2.350 bài (append-only + WAL); chạy Stage 4.4 → Gate A | Hoàn tất 60 bài hiệu chuẩn; soạn & đăng ký Amendment `filter_policy_v5` (`kw=False`) | Khóa prompt 2.0; người relabel 3 quan hệ + đọc lại 50 bài cho `developed_by` |
| **Ngày 4** | Chạy Stage 4.5 (dedup + lineage C6) trên `~7.307` body; **Backup độc lập** | Chạy kiểm chứng mẫu `kw=False` (v5); chia lô review `kw=True` song song | Hoàn tất & khóa Gold 2.0; chạy Q6 Bước 3 (chấm Gold 1 lần) |
| **Ngày 5–7** | Đóng băng gói đầu vào Stage 4.6 hợp nhất | Hoàn tất review lô `kw=True`, `pending == 0`, `acceptance_audit` → Stage 4.6 Production | Chạy Stage 4.9 Production (Batch API / cache) trên tập `INCLUDE` → Snapshot |

### 6.2 Sao lưu độc lập & Sao lưu Git local bắt buộc trước khi chạy Production
Trước khi mở Stage 4.6/4.9 Production, bắt buộc thực hiện đồng bộ 2 việc:
1. **Commit & sao lưu Git:** Kiểm tra và commit bản chấm `60/60` của `docs/audit/M1-S46-RUBRIC-V2-01/calibration_review_template_v2.jsonl`, sau đó **push nhánh `codex/x1-data-pilot` lên remote hoặc xuất Git bundle** (hiện các commit gần đây mới chỉ nằm cục bộ theo [`docs/PROGRESS.md:26-27`](../../PROGRESS.md#L26-L27)).
2. **Sao lưu artifact `outputs/`:** Sao lưu toàn bộ `outputs/` (gồm `m1_s44_parser_v3_02`, `m1_s45_parser_v3_01`, bundle ~671 MB và run mở rộng mới) sang **đích lưu trữ độc lập ngoài ổ cục bộ** (ổ ngoài/cloud) kèm đối chiếu `SHA256SUMS`.

### 6.3 Bộ lệnh kiểm chứng chuẩn (chạy trong WSL Python 3.11)
```bash
# 1. Static analysis toàn repo
python -m ruff check --no-cache .

# 2. Kiểm thử đơn vị & hợp đồng (WSL Python 3.11)
pytest tests/kg_pipeline/ tests/temporal/

# 3. Kiểm tra các cổng khoa học & bất biến mã nguồn
python scripts/verify_w1.py --ci
python scripts/verify_g1.py --ci --code-checks
python scripts/verify_w7.py --ci

# 4. Kiểm tra modality Stage 4.6 (sau Bước 2.2)
python scripts/export_stage46_reviews.py check-modality
```

### 6.4 Ma trận rủi ro & kiểm soát bất biến

| Rủi ro | Bất biến liên quan | Biện pháp phòng ngừa |
|---|---|---|
| Nguồn mới dùng `/api/...` hoặc thiếu ngày công bố chuẩn | `INV-01`, `AGENTS.md §9.1` | Chỉ chấp nhận `sitemap.xml`/HTML công khai + fail-fast smoke test 50 bài trước khi crawl 2.350 bài. |
| Bài mới trùng nguồn dịch (Reuters/Bloomberg) bị đếm thành nguồn độc lập | Guard `C6`, Stage 4.5 | Chạy lại Stage 4.5 trên toàn tập hợp nhất `~7.307` body; giữ `is_syndicated_copy=null` nếu thiếu chứng cứ HTML. |
| Hàng đợi `~7.302` bài quá tải nhân lực review | Stage 4.6 `pending == 0` | Dựng UI review cục bộ (Bước 2.1) + Amendment `filter_policy_v5` lọc 2 tầng `kw=False` có kiểm chứng (Bước 2.3). |
| Lộ nhãn gold / `data/locked_test/` sang Meta Contributor mode | `S49-DEV-HOSTED-01` Q2 | Adapter chỉ nhận bài báo công khai + prompt/schema; chấm gold hoàn toàn cục bộ trên đĩa. |
| `pytest` bị chặn DLL `select` trên Windows | Hạ tầng kiểm thử | Chạy toàn bộ `pytest` và producer Stage 4.4/4.5/4.6 trong môi trường WSL Python 3.11. |

---

## 7. Quyết Định Đã Chốt & Batch Thực Thi Đầu Tiên

### 7.1 Tổng hợp 4 quyết định đã chốt (2026-12-07)
1. **Luồng 1 (Nguồn mở rộng +2.350 bài):** Chọn **GenK (`genk.vn`)** và **VietNamNet (`vietnamnet.vn`)** làm 2 nguồn mới chủ lực, kèm rà bổ sung nhánh chưa có của **VnExpress**.
2. **Luồng 2 (Stage 4.6):** **ĐỒNG Ý CÓ ĐIỀU KIỆN** mở `filter_policy_v5` (`AMEND-2026-006.yaml`) với đủ 4 điều kiện đã cứng hóa ở Bước 2.3 + ghi nhận Q1–Q13 vào `decisions/decision_log.jsonl` + tái sử dụng `scripts/stage46_adjudication_html.py`.
3. **Luồng 3 (Stage 4.9):** Đã nạp sẵn `META_LLM_API_KEY` trong `.env` và sẵn sàng chạy Q6 Bước 1 → Bước 2 → Gold 2.0 → Bước 3 *(khi chạy sẽ export vào biến môi trường shell, không sửa code adapter đọc `.env`)*.
4. **Cô lập & sao lưu:** Dùng **thư mục workspace mới độc lập** để chạy các bước tiếp theo, đồng thời **commit bản chấm `60/60` (`calibration_review_template_v2.jsonl`) + sao lưu Git bundle / push nhánh `codex/x1-data-pilot`** cùng lúc với sao lưu `outputs/` ra ổ ngoài/cloud kèm `SHA256SUMS`.

### 7.2 Batch Thực Thi Đầu Tiên (3 việc chạy song song ngay khi xác nhận)
1. **Luồng 1:** Khảo sát `robots.txt`, `sitemap.xml` và cấu trúc HTML/JSON-LD của `genk.vn` và `vietnamnet.vn` (+ kiểm nhánh bổ sung `vnexpress.net`).
2. **Luồng 3:** Chạy **Q6 Bước 1 — Smoke test 1 bài Dev** trên `muse-spark-1.3-contributor` (`configs/s49_dev_hosted_extractor_pilot_v1.yaml`), kiểm tra schema, `usage` tokens, chi phí USD và khả năng Batch API / prompt caching → **DỪNG & báo cáo**.
3. **Luồng 2:** Soạn `tier1_high_recall_lexicon_v1` + dự thảo `amendments/AMEND-2026-006.yaml` và nâng cấp [`scripts/stage46_adjudication_html.py`](../../../scripts/stage46_adjudication_html.py) để hỗ trợ toàn hàng đợi & mẫu FNR 200 bài.
