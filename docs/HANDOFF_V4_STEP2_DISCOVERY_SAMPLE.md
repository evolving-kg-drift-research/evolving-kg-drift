# Bàn giao Bước 2 v4 — Khóa Khung Bước 1 & Gói Mẫu `DISCOVERY` 24 Nhóm

> Trạng thái gói Bước 2: **`APPROVED_FOR_INDEPENDENT_ANNOTATION`** (`rubric_version = v4_open_discovery_rubric_v1.1`, `scientific_certification: false`)  
> Đã ghi nhận khóa khung Bước 1 (`v4_step1_frame_and_step2_cq_lock_20261124`) và phê duyệt nâng rubric `v1.1` + phân công `G = A`, `C = B`, chủ đề tài phân xử (`v4_step2_rubric_v11_and_annotator_roles_20261124`) vào [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl). Bản `v1.0` được lưu nguyên trạng tại `archive_rubric_v1_0/`, toàn bộ `24/24` tệp bài `P01..P24.txt` giữ nguyên SHA-256, thư mục `labels/` đã sẵn sàng thu bản nộp độc lập.

---

## 1. Phạm vi khóa khung, `run_id`, cấu hình rút mẫu & phân công gán nhãn

| Hạng mục | Giá trị xác minh thực tế |
|---|---|
| **Ngày thực thi** | `2026-11-24` |
| **Quyết định khóa & phân công (append-only)** | [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl) · `v4_step1_frame_and_step2_cq_lock_20261124` & `v4_step2_rubric_v11_and_annotator_roles_20261124` |
| **Phiên bản rubric phát hành** | **`v4_open_discovery_rubric_v1.1`** *(thêm `announced_at_text` + ví dụ `CQ-02` công bố/dự kiến; bản gốc `v1.0` giữ nguyên tại [`archive_rubric_v1_0/`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/archive_rubric_v1_0/ANNOTATOR_GUIDE.md))* |
| **Phân công gán nhãn v4** | **G** = mã `A` (`labels/annotator_a.jsonl`) · **C** = mã `B` (`labels/annotator_b.jsonl`) · **Chủ đề tài** = phân xử (`labels/adjudicated.jsonl` sau khi khóa cả 2 bản nộp) |
| **`run_id` chính thức** | `20261124T061307Z_seed20261124_8d5778a0` |
| **Thư mục lượt chính thức** | [`outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/verification_report.md) |
| **Thư mục kiểm chứng tái lập** | [`outputs/v4_relation_pilot_verify_repro/seed20261124_8d5778a0/`](../outputs/v4_relation_pilot_verify_repro/seed20261124_8d5778a0/verification_report.md) |
| **Thư mục bàn giao cho G & C (mù, bản `v1.1`)** | [`outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/annotator_package/`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/annotator_package/ANNOTATOR_GUIDE.md) |
| **Thư mục thu bản nộp (`labels/`)** | [`outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/labels/`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/labels/README.md) |
| **Phiên bản sampler & thuật toán** | `v4_discovery_stratified_sampler_v1.0` · `stdlib random.Random(20261124)`: sắp tăng `story_group_id` từng tầng theo thứ tự cố định 6 tầng → `rng.sample(ids, 4)` → `rng.shuffle(drawn)` để gán mã đọc trung tính `P01..P24` |
| **Seed & phạm vi nhánh** | `seed = 20261124` (dự phòng đã duyệt) · `sample_arm = DISCOVERY` (`24` nhóm = `4 × 6` tầng; `CHALLENGE` nằm ngoài lượt rút này) |
| **Phạm vi CQ đã khóa** | `CQ-01..CQ-06` giữ nguyên nội dung từ [Brief Bước 2 §1](superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md) + `OTHER_RELEVANT` kèm trường `other_relevant_reason` (báo cáo tách riêng khi phân tích) |
| **Git / Môi trường** | Branch `codex/x1-data-pilot` · `HEAD = 5a7972ff3f933249aea3e66312ac6918f55c2035` · `dirty_state = true` |

### Đối chiếu đầu vào Bước 1 trước khi rút (100% ĐẠT)
- `outputs/v4_step1_frame_reviewed/frame.parquet`: `8d5778a026bed78e363163173f83f7adc7daf5c1b9ad1dc7166bc39692dbac13` *(khớp phê duyệt & `frame_report.json`)*.
- `outputs/v4_step1_frame_reviewed/story_groups.parquet`: `92db8900461eb8401591f0d791fa03f19cc3a56e97a4d0fcd84f20b11e5c0415` *(khớp phê duyệt & `frame_report.json`)*.
- Bước 1 giữ nguyên toàn bộ đầu ra lịch sử; `gate_status = READY_FOR_LOCK_APPROVAL`, `review_decisions_applied = 3`, `unreviewed_suspect_pairs = 0`, `conflict_cases = []`, `direct_x1_overlap_in_eligible_v4 = 0`.
- Đối chiếu tổng thể **(a)** `story_groups[eligible]` với **(b)** `frame[eligible & is_representative]`: **khớp hoàn toàn `1.731 == 1.731`** (`story_group_id`, `doc_version_id`, `source_id`, `window_id` đồng nhất 100%, mỗi nhóm đúng 1 đại diện).

---

## 2. Ma trận 6 tầng (`N_h`, `n_h`, `pi_h`, `w_h`) & SHA-256 đầu vào/đầu ra

### Ma trận phân tầng `DISCOVERY` (theo đúng thứ tự 6 tầng cố định `STRATA_ORDER`)

| Thứ tự tầng | Nguồn | Cửa sổ | Khoảng tháng | `N_h` | `n_h` | `pi_i = 4/N_h` | `w_i = N_h/4` |
|---:|---|---|---|---:|---:|---:|---:|
| 1 | `tuoitre_congnghe` | `CW1` | `2025-03..2025-08` | `278` | `4` | `4/278` (`0.014388`) | `69.50` |
| 2 | `tuoitre_congnghe` | `CW2` | `2025-09..2026-02` | `307` | `4` | `4/307` (`0.013029`) | `76.75` |
| 3 | `tuoitre_congnghe` | `CW3` | `2026-03..2026-08` | `285` | `4` | `4/285` (`0.014035`) | `71.25` |
| 4 | `vnexpress_sohoa` | `CW1` | `2025-03..2025-08` | `281` | `4` | `4/281` (`0.014235`) | `70.25` |
| 5 | `vnexpress_sohoa` | `CW2` | `2025-09..2026-02` | `276` | `4` | `4/276` (`0.014493`) | `69.00` |
| 6 | `vnexpress_sohoa` | `CW3` | `2026-03..2026-08` | `304` | `4` | `4/304` (`0.013158`) | `76.00` |
| **Tổng** | **2 nguồn** | **3 cửa sổ** | **18 tháng** | **`1.731`** | **`24`** | — | **Tổng `w_i = 1.731`** |

### Bảng SHA-256 đầu vào, mã nguồn & đầu ra lượt chính thức (`v1.1` phát hành + `v1.0` lưu trữ)

| Thành phần | SHA-256 | Ghi chú |
|---|---|---|
| `sampling_content_sha256` *(24 mẫu + thứ tự + 24 hash bài)* | **`f1e08578f27a0bec5fb04f90b7ed5d20449da8a7d8294ce3c31b5ccf9187d0e3`** | **Giữ nguyên 100%** giữa `v1.0` & `v1.1` |
| [`annotator_package/annotation_manifest_blind.csv`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/annotator_package/annotation_manifest_blind.csv) | `ed3f654cac0517aa2393d93f39b2f00e228ab507b57aa01c35dc9d9a12da4d7a` | **Giữ nguyên 100%** (24 bài `P01..P24` không đổi) |
| [`reading_id_mapping.csv`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/reading_id_mapping.csv) | `f2241adf5a383189d682145c7d4a026d76c273964be2d7f2dd90444778d5dea0` | **Giữ nguyên 100%** |
| [`annotator_package/ANNOTATOR_GUIDE.md`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/annotator_package/ANNOTATOR_GUIDE.md) | `be0f5cef5766eea39ad0b89aa18ca0a0b6e7b6e1a9880fc7be57bba82ca5010d` | Bản **`v1.1`** phát cho G & C *(bản `v1.0`: `fe8dca44...` tại `archive_rubric_v1_0/`)* |
| [`annotator_package/labels_template.jsonl`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/annotator_package/labels_template.jsonl) | `da9c92f2f61755198f0c5be979efc23da22992164413b47f330f94ceed2068fc` | Bản **`v1.1`** đủ 24 dòng *(bản `v1.0`: `d634c284...` tại `archive_rubric_v1_0/`)* |
| [`sample_manifest.json`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/sample_manifest.json) | `a910962d549464e88eae8e000de243dcd57da4445ebd907242ac5581c911b61a` | Bản `v1.1` *(bản `v1.0`: `70981392...`)* |
| [`run_manifest.json`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/run_manifest.json) | `fbda99adcf5d4f23d4f5baf2144816cd0b7295ab321041c1a7f379f0eca883bd` | Bản `v1.1` *(bản `v1.0`: `45124eb7...`)* |
| [`verification_report.md`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/verification_report.md) | `1648b95869af3ffc89fbd6a9ae0f6527c05bf9b96db4e185e5e5e5c19c717f18` | Bản `v1.1` *(bản `v1.0`: `11de504a...`)* |
| [`labels/README.md`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/labels/README.md) | `5edb55c19424e4fc13729d99d079743f1eb6f4c65f99b134b7e25c89d5295ce1` | Quy ước thu bản nộp `annotator_a.jsonl` (G) & `annotator_b.jsonl` (C) |

---

## 3. Kết quả kiểm thử, tái lập độc lập & phân tầng xác minh (`AGENTS.md` §5.1)

### Kiểm tra nghiệm thu trên dữ liệu thật & tái lập
- **Tái chạy độc lập ở thư mục riêng** (`outputs/v4_relation_pilot_verify_repro/seed20261124_8d5778a0/`):
  - **Nội dung phải tái lập:** `sampling_content_sha256` (`f1e08578f27a0bec5fb04f90b7ed5d20449da8a7d8294ce3c31b5ccf9187d0e3`), danh sách/thứ tự `24` mẫu `P01..P24`, bài đại diện, tầng, `N_h/pi_i/w_i`, toàn bộ `24/24` tệp `articles/P01..P24.txt`, `reading_id_mapping.csv`, `annotation_manifest_blind.csv` và `labels_template.jsonl` **trùng 100% từng byte**.
  - **Metadata thời gian chạy tách biệt:** chỉ `run_id`, `created_at_utc`, dấu thời gian trong `run_manifest.json` và dòng mã lượt ở tiêu đề `ANNOTATOR_GUIDE.md` khác nhau giữa hai thư mục chạy.
- **Phục hồi văn bản & đối khớp hash:** `24/24` tệp mở đọc UTF-8 nghiêm ngặt, có đầy đủ dấu tiếng Việt (`min = 1.220`, `median = 3.166`, `max = 7.370` ký tự, `0` ký tự lỗi `\ufffd`, `recovery_errors = 0`). Cả `12/12` bài Tuổi Trẻ (`tuoitre_parser_v2`) và `12/12` bài VnExpress (`body_variants`, vốn đã chứa sẵn tiêu đề ở dòng đầu nên `vnexpress_prepended_titles = 0`) đều đạt **`delivered_text_sha256 == clean_text_sha256`** (`body_char_offset = 0`) và khớp `raw_sha256`.
- **An toàn mù & cô lập X1:** `0` nhóm X1 trong 24 mẫu; `annotation_manifest_blind.csv` và `labels_template.jsonl` không chứa cột nguồn, tầng, nhãn X1 hay gợi ý mô hình.

### Tệp tạo/sửa & lệnh kiểm tra
- **Tạo mới:** [`scripts/v4_sample_discovery_pilot.py`](../scripts/v4_sample_discovery_pilot.py), [`tests/test_v4_step2_sampler.py`](../tests/test_v4_step2_sampler.py), [`docs/HANDOFF_V4_STEP2_DISCOVERY_SAMPLE.md`](HANDOFF_V4_STEP2_DISCOVERY_SAMPLE.md).
- **Cập nhật:** [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl) (+1 dòng append-only), [`docs/PROGRESS.md`](PROGRESS.md).
- **Lệnh kiểm thử & lint:**
  - `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp="$env:TEMP\pytest-step2-v11-final" -q tests/test_v4_step2_sampler.py tests/test_v4_step1_frame.py` → **`16 passed`** (`0` failed, `0` skipped; gồm `8` test Bước 2 kiểm đảo thứ tự, nhóm đa phiên bản, cách ly X1, tầng thiếu mẫu, lệch tổng thể, lỗi phục hồi không thay thế, xuất gói + offset Unicode `v1.1`, và kiểm bảo toàn `archive_rubric_v1_0/` + 24 hash bài khi nâng `v1.0 → v1.1`).
  - `.\.venv\Scripts\ruff.exe check --no-cache .` → **`All checks passed!`** (`0` lỗi).

### Phân tầng xác minh trung thực
- **`IMPLEMENTED`:** Bộ rút mẫu `v4_discovery_stratified_sampler_v1.0`, cơ chế nâng rubric `v1.0 → v1.1` giữ nguyên bản lưu trữ, gói mù `annotator_package/`, thư mục `labels/`, và công cụ kiểm tra/ghép 1–1/tính độ phủ HT [`scripts/v4_eval_discovery_pilot.py`](../scripts/v4_eval_discovery_pilot.py) (`v4_discovery_validator_v1.0`, `v4_open_claim_matcher_v1.0`, `v4_discovery_ht_coverage_v1.0`).
- **`TESTED`:** `11` test kiểm tra/ghép 1–1/độ phủ tại [`tests/test_v4_step2_eval.py`](../tests/test_v4_step2_eval.py) + `8` test rút mẫu/nâng rubric tại [`tests/test_v4_step2_sampler.py`](../tests/test_v4_step2_sampler.py) + `8` test Bước 1 tại [`tests/test_v4_step1_frame.py`](../tests/test_v4_step1_frame.py) (`27 passed`, fixture tổng hợp), `ruff` `0` lỗi.
- **`EXECUTED`:** Chạy lượt rút chính thức `20261124T061307Z_seed20261124_8d5778a0` và lượt tái lập độc lập trên khung Bước 1 đã khóa (`1.731` nhóm). *(Công cụ `v4_eval_discovery_pilot.py` **chưa** chạy trên bản nộp thật — mới ở mức **`IMPLEMENTED / TESTED`** trong phạm vi công cụ.)*
- **`VERIFIED` (phạm vi rút mẫu & đóng gói Bước 2 Dev):** Đối khớp độc lập toàn bộ `24/24` ID, tầng, `N_h/pi_i/w_i`, `raw_sha256`, `clean_text_sha256`, `delivered_text_sha256`, khả năng đọc tiếng Việt và tái lập 100% giữa hai thư mục chạy.
- **Lệnh chạy khi nhận đủ `labels/annotator_a.jsonl` (G) và `labels/annotator_b.jsonl` (C):**
  ```powershell
  .\.venv\Scripts\python.exe scripts/v4_eval_discovery_pilot.py validate --run-dir outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0 --submission outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/labels/annotator_a.jsonl --annotator-id A
  .\.venv\Scripts\python.exe scripts/v4_eval_discovery_pilot.py match --run-dir outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0 --submission-a outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/labels/annotator_a.jsonl --submission-b outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/labels/annotator_b.jsonl --version-tag v1
  .\.venv\Scripts\python.exe scripts/v4_eval_discovery_pilot.py coverage --run-dir outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0 --adjudicated outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/labels/adjudicated.jsonl --out outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/reports/coverage_v1.json
  ```
- **Chưa thực hiện / ngoài phạm vi lượt này:** Gán nhãn người (A & B), phân xử, chạy công cụ trên nhãn thật, tính 4 tỷ lệ độ phủ thật, rút bộ ca khó `CHALLENGE`, lượt `X1 Gold`, trích xuất Gemini, dựng KG/snapshot, huấn luyện KGE, kiểm định H1. Trạng thái **`M1 production BLOCKED`** giữ nguyên; không truy cập `data/locked_test/`.
