# Bàn giao Bước 1 v4 — Dựng `story_group_id`, Cô lập X1 và Khóa `frame.parquet`

> Trạng thái cổng Bước 1: **`READY_FOR_LOCK_APPROVAL`** (`scientific_certification: false`)  
> Cả `3` cặp xám đã được người dùng phê duyệt **`MERGE`** và áp dụng tất định; lượt sau duyệt giữ nguyên hồ sơ trước duyệt để truy vết và chờ chủ đề tài xác nhận chốt khóa `frame.parquet` trước khi mở Bước 2 (rút 24 nhóm mở / trích xuất diện rộng / chạy X1 Gold).

---

## 1. Siêu dữ liệu chạy, nguồn vào & trạng thái xác minh theo tầng

| Hạng mục | Lượt trước rà tay (`v4_step1_frame`) | Lượt sau rà tay (`v4_step1_frame_reviewed`) |
|---|---|---|
| **Ngày thực thi** | `2026-11-24` | `2026-11-24` |
| **Nhánh Git / Commit / Dirty** | `codex/x1-data-pilot` · `HEAD = 5a7972ff3f933249aea3e66312ac6918f55c2035` · `dirty = true` | `codex/x1-data-pilot` · `HEAD = 5a7972ff3f933249aea3e66312ac6918f55c2035` · `dirty = true` |
| **Phiên bản quy tắc & parser** | `v4_step1_story_group_v1.0` · `tuoitre_parser_v2` | `v4_step1_story_group_v1.0` · `tuoitre_parser_v2` |
| **Thư mục chạy chính (`--workers 8`)** | [`outputs/v4_step1_frame/`](../outputs/v4_step1_frame/frame_report.md) | [`outputs/v4_step1_frame_reviewed/`](../outputs/v4_step1_frame_reviewed/frame_report.md) |
| **Thư mục tái lập (`--workers 1`)** | [`outputs/v4_step1_frame_repro/`](../outputs/v4_step1_frame_repro/frame_report.json) | [`outputs/v4_step1_frame_reviewed_repro/`](../outputs/v4_step1_frame_reviewed_repro/frame_report.json) |
| **Lệnh kiểm X1 đầu vào** | `.\.venv\Scripts\python.exe scripts/x1_run_pilot.py verify-sample` → `63` tệp (`dev: 10`, `gold: 50`, `sample_run: 20261118T054022Z_c4f94cf0`) | Giữ nguyên kết quả đối khớp `63` tệp X1 |
| **Tệp quyết định rà tay (`--review-decisions`)** | `None` (`review_decisions_applied = 0`, `unreviewed = 3`) | [`outputs/v4_step1_review_decisions_v1.csv`](../outputs/v4_step1_review_decisions_v1.csv) (`review_decisions_applied = 3`, `unreviewed = 0`) |
| **Trạng thái cổng (`gate_status`)** | `PENDING_HUMAN_REVIEW` | **`READY_FOR_LOCK_APPROVAL`** |

### SHA-256 đầu vào, brief, manifest & tệp quyết định rà tay

| Thành phần | SHA-256 thực tế |
|---|---|
| `outputs/v4_dev_inventory/blob_inventory.parquet` | `a317938eb47be1ba5b3d721435570edb01b1ee27b26232e40695e0ec8cc721ef` *(khớp `output_hashes.json`)* |
| `outputs/v4_dev_inventory/output_hashes.json` | `0d21b20f4c4a69d54838d702ff086c02b36ff1e9f0a7daba16d71037fc388205` |
| `data/evolving_kg_downstream_v3_1/tables/source_versions.parquet` | `065a2477292145f428359e9c250d320b7f4663643b7897220579ec5c8edf02fb` |
| `data/evolving_kg_downstream_v3_1/tables/body_variants.parquet` | `c789ba3321d8e4c409f18eba4f7263327c4e4c116df11130cad7962db20107b2` |
| `data/evolving_kg_downstream_v3_1/tables/raw_inventory.parquet` | `2f1bec90c38e22348d7db6238d2914f6b0e6c011185fdf1c3cd8c7fc3095d611` |
| [`docs/superpowers/plans/2026-11-24-v4-step1-story-group-frame-brief.md`](superpowers/plans/2026-11-24-v4-step1-story-group-frame-brief.md) | `5fbcc4c5e42d47aef74c2a10b7bd3b3d83e5fd6d1fdedda08891bdc9a82d07b2` |
| [`docs/superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md`](superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md) | `5c46471d38e5622fc5ea7ee42e0cb911cf135266c15eccd221ea18c4d8928120` |
| `outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/run_manifest.json` (`x1/run_manifest.json`) | `426c6fb29d2e632b28a33e914469f6a6969e7e11dda4b1991ffa8c41c15639d9` |
| [`outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/sample_manifest.json`](../outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/sample_manifest.json) (`x1/sample_manifest.json`) | `ab8c3fce2789afd90c6147ac69aed64a0dd8f94e482f44691c6cc39430a88cf1` |
| [`outputs/v4_step1_review_decisions_v1.csv`](../outputs/v4_step1_review_decisions_v1.csv) (`review_decisions_csv`) | `0871ddfefe3e0b09237d813a58b1bc6d81d18819cddcad3590470d389277c22b` |

### Trạng thái xác minh phân tầng (`AGENTS.md` §5.1)

| Tầng | Phạm vi | Trạng thái | Ghi chú trung thực |
|---|---|---|---|
| `IMPLEMENTED` | Bộ dựng nhóm 3 lớp, cô lập X1 Dev+Gold, hàng chờ cặp xám & nạp quyết định rà tay | **ĐẠT** | Tại [`scripts/v4_build_story_groups.py`](../scripts/v4_build_story_groups.py), tái sử dụng `parse_tuoitre` từ [`src/kg_pipeline/tuoitre_parser_v2.py`](../src/kg_pipeline/tuoitre_parser_v2.py) |
| `TESTED` | Bộ test đơn vị & hồi quy tổng hợp/fixture | **ĐẠT** (`8 passed`) | [`tests/test_v4_step1_frame.py`](../tests/test_v4_step1_frame.py) kiểm chuẩn hóa URL, trích tiêu đề VnExpress, mã bài báo + hòa giải múi giờ, tái đăng chéo nguồn vs cùng thực thể khác sự kiện, cô lập X1, `--review-decisions` (`MERGE`/`SEPARATE`/xung đột), bất biến xáo trộn, loại thiếu giờ/ngoài cửa sổ; `ruff check --no-cache .` đạt `0` lỗi |
| `EXECUTED` | Thực thi Dev trên toàn bộ `5.168` blob Stage 4.4 (cả trước & sau rà tay) | **ĐẠT** | Đã chạy đủ `--workers 8` và `--workers 1` cho cả lượt trước duyệt (`v4_step1_frame`) và lượt sau duyệt (`v4_step1_frame_reviewed`) |
| `VERIFIED` | Tái lập từng byte & kiểm tra cổng khóa khung Bước 1 | **ĐẠT (Dev Step 1)** | Tái lập SHA-256 `--workers 8` vs `--workers 1` **trùng 100%** trên cả `frame.parquet`, `story_groups.parquet`, `suspect_duplicates.csv` sau rà tay; `0` cặp chưa rà, `0` xung đột, `0` giao X1; đang chờ xác nhận khóa khung để mở Bước 2. Không chứng nhận G1/G2 production M1 (M1 production vẫn `BLOCKED` do lệch schema 9/17 bảng) |

---

## 2. Tệp đã tạo/sửa, lệnh thực thi, kiểm thử & tái lập SHA-256

### Tệp mã nguồn, đầu vào rà tay & tài liệu
- **Mã nguồn & test giữ nguyên từ lượt đầu Bước 1:** [`scripts/v4_build_story_groups.py`](../scripts/v4_build_story_groups.py), [`tests/test_v4_step1_frame.py`](../tests/test_v4_step1_frame.py).
- **Tạo mới (gitignored, trong `outputs/`):** [`outputs/v4_step1_review_decisions_v1.csv`](../outputs/v4_step1_review_decisions_v1.csv) — chốt `review_decision = MERGE` và `review_note` cho cả `3` cặp (giữ nguyên [`outputs/v4_step1_frame/suspect_duplicates.csv`](../outputs/v4_step1_frame/suspect_duplicates.csv) không ghi đè để bảo toàn bản chụp trước duyệt).
- **Cập nhật tài liệu:** [`docs/HANDOFF_V4_STEP1_STORY_GROUP_FRAME.md`](HANDOFF_V4_STEP1_STORY_GROUP_FRAME.md) và [`docs/PROGRESS.md`](PROGRESS.md).
- *(Không sửa Stage 4.3 `src/03b_run_tuoitre_historical_window.py`, `data/locked_test/`, `configs/protocol_v1.yaml`, `data/manifests/sources.lock.json`, raw blobs, mẫu/nhãn X1 hay các bảng `v3.x`.)*

### Lệnh đã chạy (lượt sau rà tay & kiểm thử)
```powershell
.\.venv\Scripts\python.exe scripts/v4_build_story_groups.py --out-dir outputs/v4_step1_frame_reviewed --review-decisions outputs/v4_step1_review_decisions_v1.csv --workers 8
.\.venv\Scripts\python.exe scripts/v4_build_story_groups.py --out-dir outputs/v4_step1_frame_reviewed_repro --review-decisions outputs/v4_step1_review_decisions_v1.csv --workers 1
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp="$env:TEMP\pytest-step1-postmerge" -q tests/test_v4_step1_frame.py
.\.venv\Scripts\ruff.exe check --no-cache .
```
- **Lưu ý môi trường Windows sandbox:** Chế độ sandbox chặn tạo thư mục con mới dưới `outputs/` (`WinError 5`), nên hai lệnh `v4_build_story_groups.py` cần chạy ngoài sandbox (`BypassSandbox: true`); `pytest` và `ruff` chạy trong sandbox.

### Bảng đối chiếu SHA-256 hai lần chạy (lượt sau rà tay — `READY_FOR_LOCK_APPROVAL`)

| Tệp đầu ra (gitignored) | Run chính (`outputs/v4_step1_frame_reviewed`, `--workers 8`) | Run tái lập (`outputs/v4_step1_frame_reviewed_repro`, `--workers 1`) | Khớp từng byte |
|---|---|---|---|
| [`frame.parquet`](../outputs/v4_step1_frame_reviewed/frame.parquet) | `8d5778a026bed78e363163173f83f7adc7daf5c1b9ad1dc7166bc39692dbac13` | `8d5778a026bed78e363163173f83f7adc7daf5c1b9ad1dc7166bc39692dbac13` | **TRÙNG 100%** |
| [`story_groups.parquet`](../outputs/v4_step1_frame_reviewed/story_groups.parquet) | `92db8900461eb8401591f0d791fa03f19cc3a56e97a4d0fcd84f20b11e5c0415` | `92db8900461eb8401591f0d791fa03f19cc3a56e97a4d0fcd84f20b11e5c0415` | **TRÙNG 100%** |
| [`suspect_duplicates.csv`](../outputs/v4_step1_frame_reviewed/suspect_duplicates.csv) | `177cd63ebe390e9b9eafe9f2745af106d266c7482447b0c18fef6e488c0aba14` | `177cd63ebe390e9b9eafe9f2745af106d266c7482447b0c18fef6e488c0aba14` | **TRÙNG 100%** |
| [`frame_report.json`](../outputs/v4_step1_frame_reviewed/frame_report.json) | `74975164c9f2de8858c133bafb7589ef3d14031f2e18894d3eb9bd08679a578b` | `393b3ef67af7e6b313d9ea2b0f4eb8dd60444b656f1de0ccd6464689242537b6` | Khác duy nhất trường `out_dir` |
| [`frame_report.md`](../outputs/v4_step1_frame_reviewed/frame_report.md) | `8983d821cb14c81659ab6aec69d0964353d31702c35bee20b2dc9353f7b3f4d4` | `2d9989d9b010a34db200e53555d33d7259daa47068c4e34df34db6ca7f0267e8` | Khác dòng đường dẫn đầu ra |

<details>
<summary>Bản chụp trước rà tay (đã giữ nguyên tại <code>outputs/v4_step1_frame/</code> và <code>outputs/v4_step1_frame_repro/</code>)</summary>

- `frame.parquet`: `7efb7331670526e84f2a226c8ea3853eadfe55b0de57994b620f8dcf55826788` (`--workers 8` = `--workers 1`)
- `story_groups.parquet`: `2ae365ac4b4e24a284cd2df5805a4dab4101913c2e5a6764958d9284519ac5a0` (`--workers 8` = `--workers 1`)
- `suspect_duplicates.csv`: `c234d8642c73308dbbe5755900fb540d4cf9812c631305363fd64e6df76198f7` (`--workers 8` = `--workers 1`)
- Kết quả trước duyệt: `1.793` nhóm tổng (`1.734` `V4_OPEN_CANDIDATE`, `59` `X1_PILOT`), `gate_status = PENDING_HUMAN_REVIEW`.

</details>

---

## 3. Tóm tắt số liệu `N_h`, cô lập X1 & kết quả sau duyệt `MERGE` cả 3 cặp

### Toàn cảnh kho & các lớp gộp (lượt sau rà tay)
- **Tổng `source_version_id` đã xác minh trong `blob_inventory.parquet`:** `5.168` (`2.694` blobs vào pool so sánh = `2.692` đạt lọc miền + `2` blobs X1 ngoài lọc của VnExpress; `2.474` blobs loại ngoài pool). `empty_title_count = 0`, `short_title_lt10_count = 0`, `empty_body_count = 0`.
- **Tổng số `story_group_id` trong vùng so trùng:** **`1.790`** (`cross_source_groups = 3`).
- **Liên kết gộp đã áp dụng theo luật (`904` liên kết nối):**
  - `CANONICAL_URL_MATCH`: `795`
  - `EXACT_V2_TEXT`: `104`
  - `HUMAN_REVIEW_MERGE`: **`3`** *(cả 3 cặp vùng xám đã duyệt)*
  - `PUBLISHER_ARTICLE_ID_MATCH`: `2`

### Cô lập X1 (`Dev + Gold`) — Fail-closed
- **`X1_PILOT`:** **`59` nhóm** (`102` blobs thành viên = `63` blobs bị khóa + `39` phiên bản sửa/lấy lại cùng URL hoặc article ID).
- **`direct_x1_overlap_in_eligible_v4 = 0`** (`0` giao trực tiếp giữa `X1_PILOT` và `V4_OPEN_CANDIDATE`).
- **`x1_suspect_pairs = 0`**, **`groups_locked_by_x1_suspect = 0`**, **`conflict_cases = []`**, **`unreviewed_suspect_pairs = 0`**.

### Ma trận quy mô đủ điều kiện 6 tầng `N_h` (`V4_OPEN_CANDIDATE`, sau rà tay)
Tổng nhóm đủ điều kiện sau duyệt `MERGE` cả 3 cặp: **`1.731` nhóm** (`2.592` blobs; giảm đúng `3` nhóm đơn nguồn do ghép chéo `vnexpress_sohoa` ↔ `tuoitre_congnghe`). **`min_cell_nh = 276`** (`all_strata_ge_4 = true`, `shortfall_strata = []`):

| Nguồn | `CW1` (`2025-03..2025-08`) | `CW2` (`2025-09..2026-02`) | `CW3` (`2026-03..2026-08`) | Tổng theo nguồn |
|---|---:|---:|---:|---:|
| `tuoitre_congnghe` | `278` | `307` *(giảm 1 sau gộp cặp Âu Lạc)* | `285` | **`870`** |
| `vnexpress_sohoa` | `281` | `276` *(giảm 1 sau gộp cặp Asus)* | `304` *(giảm 1 sau gộp cặp robot)* | **`861`** |
| **Tổng** | **`559`** | **`583`** | **`589`** | **`1.731`** |

### Chi tiết `3` nhóm xuyên nguồn sau khi áp dụng `MERGE`

| `pair_id` | Quyết định | `story_group_id` sau gộp (`group_size`) | Đại diện giữ lại (`evidence_observed_at` sớm nhất) | Tầng gán `(nguồn × cửa sổ)` | Căn cứ sự kiện đã duyệt |
|---|---|---|---|---|---|
| `pair_b32f4b4497407de0f9e28d84378ca321` | `MERGE` (`same_final_group = True`) | `sg_2b09429ca76169f5` (`3` blobs) | `sourceversion_82afdf279570aa1f12ec1a9dabcde706` (`2026-01-30T01:00:00+00:00`) | `tuoitre_congnghe × CW2` | Cùng đợt Asus ra mắt laptop Ryzen AI 400 tại VN ngày `30/01/2026` (Zenbook 14 UM3406GA, Vivobook S14 M3407GA) |
| `pair_e0c9bced54b276196daca2115101eb61` | `MERGE` (`same_final_group = True`) | `sg_0d41469a17f5e241` (`3` blobs) | `sourceversion_d01bbd4368c942368bf39ce5d51728af` (`2026-01-12T09:30:00+00:00`) | `vnexpress_sohoa × CW2` | Cùng tường thuật lễ công bố giải thưởng AI Âu Lạc 1 triệu USD tại Hà Nội ngày `12/01/2026` |
| `pair_3e7444f5341ab03127615d3479d0c5b1` | `MERGE` (`same_final_group = True`) | `sg_ebb650fafc06b062` (`3` blobs) | `sourceversion_b073a571ea3dd0d2bc7136892f45d42f` (`2026-05-25T12:59:00+00:00`) | `tuoitre_congnghe × CW3` | Cùng dẫn SCMP về nền tảng HEIS cấp mã `2–4–6–17` chữ số cho hơn `28.000` robot hình người |

---

## 4. Trạng thái cổng Bước 1 & điều kiện mở Bước 2

- **Trạng thái hiện tại:** **`READY_FOR_LOCK_APPROVAL`**. Toàn bộ điều kiện kỹ thuật của Bước 1 đã thỏa (`unreviewed_suspect_pairs == 0`, `conflict_cases == []`, `direct_x1_overlap_in_eligible_v4 == 0`, `all_strata_ge_4 == true` với `min_cell_nh = 276`, SHA-256 hai lần chạy trùng 100%).
- **Khung ứng viên sẵn sàng khóa cho Bước 2:** [`outputs/v4_step1_frame_reviewed/frame.parquet`](../outputs/v4_step1_frame_reviewed/frame.parquet) (`SHA-256: 8d5778a026bed78e363163173f83f7adc7daf5c1b9ad1dc7166bc39692dbac13`) và [`outputs/v4_step1_frame_reviewed/story_groups.parquet`](../outputs/v4_step1_frame_reviewed/story_groups.parquet) (`SHA-256: 92db8900461eb8401591f0d791fa03f19cc3a56e97a4d0fcd84f20b11e5c0415`).
- **Bước tiếp theo (chỉ chạy khi có lệnh riêng của chủ đề tài):** Xác nhận chốt khung [`outputs/v4_step1_frame_reviewed/frame.parquet`](../outputs/v4_step1_frame_reviewed/frame.parquet) và mở **Bước 2** (rút 24 nhóm khám phá trên 6 tầng + chốt scope câu hỏi thiết yếu theo [Brief pilot khám phá quan hệ v4](superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md)). Tách biệt hoàn toàn với trạng thái `BLOCKED` của M1 production và lượt chạy X1 Gold.
