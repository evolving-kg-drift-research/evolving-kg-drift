# Bản thảo Báo cáo Tổng hợp Khoa học — `evolving-kg-drift` (Cập nhật 25/12/2026)

> **Trạng thái bản thảo:** Chỉ điền dữ liệu đã được xác minh trực tiếp trên đĩa tính tới `2026-12-25T13:32+07:00`. Mọi mục chờ `R3`, benchmark `WSL2`, phê duyệt `AMEND-2026-013` hoặc `W8` đều giữ nguyên **`PENDING`**. Tuyệt đối không chèn số liệu giả định.
> **Chính sách governance đang có hiệu lực:** `AMEND-2026-008` (Scope C — M1 & M2). `AMEND-2026-013` hiện là **`DRAFT_PENDING_OWNER_APPROVAL`**, chưa kích hoạt.

---

## 1. Tóm tắt điều hành (Executive Summary)

Dự án `evolving-kg-drift` định lượng độ trôi biểu diễn thực (representation drift) vượt trên nhiễu tái huấn luyện (retraining noise) trong đồ thị tri thức tiến hóa. Tính đến sáng `25/12/2026`:

- **M1 (Tính toàn vẹn thời gian & dữ liệu):** **Stage 4.18 parity `PASS`** (`10/10` snapshot `T01..T10`, `4.686` nút, `27.409` cạnh) và **`G1` `PASS`** (`10.783` bản ghi, tái dựng thuận/nghịch trùng SHA-256). Bộ adapter `canonical_s418` đã kiểm chứng `22/22` hash gốc + ghim 2 lớp `s412/fact_versions.parquet` (`10.783` dòng, `0` thiếu `evidence_observed_at`).
- **M1 G2 (Chất lượng trích xuất — chấm kép 54 đơn vị, mô tả):** **ĐÃ ĐÓNG `54/54` (`24 AGREED + 30 ADJUDICATED`, `88/88 DECIDED`, `OPEN = 0`) lúc `2026-12-25T13:32+07:00`** (sớm ~22,5 giờ so với fallback `12:00 26/12/2026`). `R02` xác nhận độc lập, không tải bài lên AI ngoài, múi giờ `+07:00`, `03_F_AFTER_LOCK.csv` khớp `4/4`. Kiểm chứng tự động đạt **6/7 `PASS`** (chặn duy nhất do `AMEND-2026-013` còn `DRAFT_PENDING_OWNER_APPROVAL`). Công khai trung thực: người phân xử `PX_01` là `project_owner` (không độc lập với R1, đã chấm ẩn danh `X/Y` và nghiêng về R2 ở `63/88` ca); chưa có ngưỡng số PASS/FAIL (`scientific_certified: false`).
- **M2 / Scope C (`P3` R2 vs R3):** **R2 hoàn tất `168/168`** mô hình (`WN18RR_7320` chính, `FACT_822` thăm dò, `4` block, `400` epoch, native parity `0.0`). H1 ở mức **chưa đủ bằng chứng kết luận** (`Edge − Control = -0.036135` v1 / `-0.036148` v2, giảm fixed-G0 `27.86%` / `27.79% < 50%`, `p = 0.125`). **Hiệu chỉnh G3 trước đó còn trượt** (`B1 Dev: CLEAR_FAIL 7/36 ô`, `E3: 4 CLEAR_FAIL trên RELATION, 5 INCONCLUSIVE`). **R3 (`runs/p3_full168_r3/`):** **`PENDING`**.
- **W8 (Locked run trên dữ liệu tin tức sản xuất):** **`BLOCKED`** cho tới khi đồng thời thỏa 3 cổng cứng (R3 xong & đối chiếu, G2-R2 54/54 `OPEN == 0` trước `12:00 26/12/2026`, và benchmark WSL2 thỏa `projected_w8_hours <= remaining_hours - 2.0`). Kết quả W8: **`PENDING`**.

---

## 2. Dữ liệu M1, toàn vẹn thời gian (`G1`) và giới hạn nguồn gốc (`S412`)

### 2.1 Stage 4.18 & `G1` (đã xác minh)
- Thư mục chính: `outputs/m1_s418_production_20261214/` (chỉ đọc; `git.dirty_state: false`).
- Mã băm gốc:
  - `manifest.json`: `5f13695e17f75a4f47d35206a4b9524676044befe80bccd7e112bd02fcb7cc72` (khớp bit-for-bit với `G1/g1_prod_v1/certificate.json`).
  - `canonical_dataset_manifest.json` (`bindings.dataset_sha256`): `1dd4f1ed9f8b2db475766b7505942b824e83e9c95dbb1d53f2655b74824cc831`.
  - `parity_report.json`: `a1fd256e821e524d98425b6b6fc60eeefd4e34179c1aafb421a06b5d4aa384eb`.
- Quy mô đồ thị theo snapshot (rất thưa, `avg deg ≈ 2,0–2,1`):

| Snapshot | Cạnh | Nút | Snapshot | Cạnh | Nút |
|---|---:|---:|---|---:|---:|
| `T01` | 501 | 494 | `T06` | 3.000 | 2.932 |
| `T02` | 1.008 | 1.016 | `T07` | 3.484 | 3.357 |
| `T03` | 1.491 | 1.490 | `T08` | 3.988 | 3.790 |
| `T04` | 1.983 | 1.975 | `T09` | 4.484 | 4.256 |
| `T05` | 2.492 | 2.477 | `T10` | 4.978 | 4.686 |

- `G1/g1_prod_v1/certificate.json`: `status = PASS`, `evaluated_count = 10.783`, `temporal_normal_sha256 == temporal_reverse_sha256 == c6372dbfc12c7344223df54b88c0cb7a34b0c664b45800b3e0b4bf2f82a15e2e`.
- **Giới hạn đã ghi nhận trong `G1`:**
  - `dirty_stages_preserved`: `m1_s410_production_20261213`, `m1_s411_production_20261214`, `m1_s412_production_20261214`, `m1_s413_v2_result_20261214`.
  - `fixture_only_branches`: `valid_from_non_null`, `valid_to_non_null`, `correction`, `supersession`, `RETRACT`.

### 2.2 Nguồn `FactVersion` (`S412`) & tập ứng viên `W3`
- `outputs/m1_s412_production_20261214/fact_versions.parquet`:
  - `10.783` dòng, `null_evidence_observed_at = 0`, SHA-256 = `866c4d797c2f8b78904a253e50451e58672991c81c26680ff5a2c9ed04fe8ab3` (khớp `s418 bindings.facts_sha256`).
  - `s412/manifest.json`: SHA-256 = `2c45a3b8ea47fae56553bc3b3719eb14cba6fc440e10c4c576ca52420e724f1b` (khớp `s418 bindings.s412_manifest_sha256`), **`git.dirty_state: true`**.
  - Phân bố nhãn: `FIRST_ASSERTION = 5.918`, `CORROBORATION = 4.865`, `ASSERTED = 10.783`, `valid_from = 0`, `valid_to = 0`, `supersedes_version_id = 0` non-null (`corroboration_model: D15_append_only_no_supersede`). Do đó trên dữ liệu thật, M3 semantic auditor chỉ có thể sinh **`RETAIN` / `ABSTAIN`** (không có `REPLACE` / `DECAY`).
- `W3_QA_CANDIDATES/w3_prod_v1`: `candidate_ids_sha256 = 19cfc18aea19cc36bf58c927f8b98bcb8c58ca3bf6e0a56dce70594a4c686272` (`662` ứng viên: `445` 2-hop, `217` 3-hop; `663` path; `431` stem), đúng vai trò `use: feasibility_only` (`next_stage_authorized: false`).

---

## 3. Đánh giá G2-R2 (54 đơn vị chấm kép)

### 3.1 Tiếp nhận & kiểm tra kỹ thuật đầu vào (đã xác minh)
- `01_R2_AB_28_KETQUA.zip`: SHA-256 `e3a7b1c822149d826df9fb501eb39a38f4082462d0ba60d09eaa28515574e107` (`28/28` bài: `25` dương, `3` âm; `62` bộ ba; `62/62` trích dẫn khớp nguyên văn; `0` lỗi định dạng/ngày ISO).
- `02_R2_CDEF_26_KETQUA.zip`: SHA-256 `7a63bc0d2f21b9f364135ad50a76fe9fc509b6d171e6d8144aca5cda1468ae73` (`26/26` mục: `C=6, D=8, E=8, F=4`; `0` thay đổi cột chỉ đọc; `0` ô trống/`CHO_XU_LY`).
- Mốc thời gian nội bộ tệp trong ZIP (chờ xác nhận múi giờ): `2026-12-24 16:12–16:18` (A/B) → `19:24–20:08` (C/D/E/F).

### 3.2 Đồng thuận mô tả trước phân xử R1–R2 (chưa có ngưỡng số)

| Nhóm | Đơn vị | Khớp đủ mọi trường | Cần phân xử | Tóm tắt mô tả |
|---|---:|---:|---:|---|
| **A/B** | 28 | 9 (`7` tập bộ ba + `2` âm) | 19 (`1` âm/dương + `18` lệch) | R1 `103` vs R2 `62` bộ ba; `57` khóa chung, `46` chỉ R1, `5` chỉ R2; `0` ngược chiều, `0` khác quan hệ; lệch `type=7`, `temporal=1`, `quote=4`. |
| **C** | 6 | 1 | 5 | `supported 6/6`, `entity_link 6/6`, `span 6/6`; `temporal`: `1/2` cặp nhị phân khớp, `4` cặp lệch `1/NA`. |
| **D** | 8 | 2 | 6 | `entity_link 8/8`, `supported 6/8`, `temporal`: `5/6` cặp nhị phân khớp + `2` cặp `R1=1\|R2=NA`, `span 3/8`. |
| **E** | 8 | 8 | 0 | `8/8` (`5` đúng `1/1`, `3` loại oan `0/0`). |
| **F** (`copy_label`) | 4 | 4 | 0 | `4/4` `INDEPENDENT`. |
| **Tổng** | **54** | **24** | **30** (`88` ca) | Lưu ý: gói v2 bổ sung căn cứ thời gian C/D so với v1, giải thích một phần chênh lệch `NA`. |

- **Đóng gói hậu phân xử (`outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/`):**
  - `REGISTER_54.csv` (SHA-256: `6b5a53438ba25af38c15b369acaa778718da74b1fd505ecef950ef584a61db8c`): **`24 AGREED` + `30 ADJUDICATED` + `0 OPEN` = `54/54`**.
  - `ADJUDICATION.csv` (SHA-256: `ef7fa50f2d305df3a461b89e24be1ad6b2d654f492f4e4c4dab45de20510cd94`): **`88/88 DECIDED`**, **`0 OPEN`** (`AB_TRIPLE`: `KEEP=21`, `DROP=30`; `AB_ARTICLE`: `Y=10`; `AB_FIELD`: `12`; `POOL_C`: `0=1, 1=1, NA=3`; `POOL_D`: `0=6, 1=2, NA=2`).
  - `03_F_AFTER_LOCK.csv` (SHA-256: `3547995f98f594bca5d1dbb3cae89c13c74c95913baedcb548dee1b7aba0d555`): khớp **`4/4`** (`copy_classification_correct = 1`, `0` sửa cột chỉ đọc).
  - `r2_submission_manifest.json` (SHA-256: `3dfcc1a8174559b157edf7767f9c5e96a032f4c46f49effeaec2dd8ff032eab5`): `rater_id = R02`, `blind_independence_confirmed = true`, `external_ai_upload = không tải lên`, `zip_internal_timezone = +07:00`, `step3_submitted_at = 2026-12-25T13:23:00+07:00`.
  - **Công khai nguồn gốc phân xử (`PROVENANCE_ADDENDUM.json`):** `PX_01` là `project_owner` (không độc lập với `R1`/`owner_v1`, đã dùng gói ẩn danh `X/Y`, kết quả nghiêng `R2=63`, `R1=22`, `CUSTOM/BOTH=3`); `ab_sent_at`/`cdef_sent_at = UNKNOWN_NOT_RECALLED` (chỉ có `file_mtime` nhận tệp).
  - **Phát hiện dữ liệu M1 cần lưu ý:** `CASE_074` (`02_C__002`: GenK URL `20251016` vs `observed 2025-09-19`) và `CASE_081` (`03_D__014`: GenK URL `260601` vs `observed 2026-01-07`).
  - **Chứng chỉ G2 mô tả (`certify_m1_s418_descriptive_g2.py`):** 6/7 check `PASS`, còn duy nhất `AMEND_2026_013_NOT_APPROVED` (`scientific_certified: false`).
  - Ngưỡng số G2: **KHÔNG CÓ** (chỉ báo cáo mô tả; không suy rộng 54 đơn vị sang toàn corpus).

---

## 4. Kết quả thực nghiệm M2 & tái lập P3 R2–R3

### 4.1 Hồ sơ hiệu chỉnh `G3` trước đó (công khai bắt buộc)
- `B1 Dev` (`outputs/b1_dev_screen_20261215_v1/`): **`CLEAR_FAIL` (`7/36` ô hiệu chỉnh trượt)**.
- `E3`: **`4` ô `CLEAR_FAIL` trên `RELATION`**, **`5` ô `INCONCLUSIVE`**.
- Dry-run cũ (`outputs/m2_m3_m4_dryrun_20261211/`, 20 epoch trên cấu trúc đồ thị thưa 10 snapshot): `T09->T10` positive control `pooled sensitivity = 8.15%` (`184` mẫu tiêm; ngưỡng `>= 50%`) trong khi `non-injected FPR = 8.43%`, `deg >= 3 (S3)` sensitivity `= 0.0%`.

### 4.2 Kết quả P3 R2 (đã kiểm toán `v1/v2/v3`, `168/168` mô hình, `n = 4` block)
- Pin thực nghiệm: commit `898a39948a77e935499d665918fecc09d5f3906a`, manifest `ca3308a2578ce364821839f06db05280b0a720799920ee5527f0195fb1b38921`, plan `1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d`.
- **H1 (`WN18RR_7320`, chính):**
  - Procrustes toàn tập `fit` (**v1**): `Edge − Control = -0.036135` (CI `t` 95% mô tả `[-0.042694; -0.029576]`, `p = 0.125`), giảm fixed-G0 gộp **`27.86%`** (`< 50%`).
  - Procrustes 5-fold trung bình (**v2**): `Edge − Control = -0.036148` (`[-0.042748; -0.029547]`, `p = 0.125`), giảm gộp **`27.79%`** (`31.7%` bậc `0–2`, `17.6%` bậc `3–5`, `21.2%` bậc `6+`).
  - Kết luận: **Chưa đủ bằng chứng kết luận** (`n = 4` block cho `p` chính xác tối thiểu luôn bằng `0.125`).
- **Simpson (`WN18RR_7320`):** hiệu `0–2` trừ `6+` đổi dấu từ `-0.007566` (`0/4` dương) sang `+0.020393` (`4/4` dương), nhưng giảm đơn điệu nghiêm ngặt `0–2 > 3–5 > 6+` đạt **`0/4` block** (`0–2 = 0.3609 < 3–5 = 0.3647`). Không chọn tiêu chí hậu nghiệm.
- **Chuyển tầng (`WN18RR_7320`):** `d>u → d=u` (`n=2.328`) `-0.118939`; `d=u → d=u` (`n=6.261`) `-0.019134`; **`d>u → d>u` (`n=1.657`) `+0.015882`** → có tác động gián tiếp toàn đồ thị.
- **H3–H5 (`72` checkpoint, `WN18RR_7320`, `edge_keyed`; không phải tỷ trọng phương sai):**
  - `Init`: `M = 0.9940`, `V = 0.9936` (phù hợp mô tả H3).
  - `Neg`: `M = 0.0208`, `V = 0.0245` (lớn hơn `Batch` ~12,6× → chưa thỏa điều kiện bác bỏ đầy đủ H4).
  - `Batch`: `M = 0.0017`, `V = 0.0023` (phù hợp vùng bác bỏ H5 trong nhóm đã xét).
- **`FACT_822` (thăm dò, không gộp `WN18RR`):** `Init` (`M = 0.5034`, `V = 0.9397`), `Neg` (`M = 0.4466`, `V = 0.0936`), `Batch` (`M = 0.0981`, max 8 nhóm `0.1928 >= 0.10`, `V = 0.0030`) — phân kỳ mạnh giữa `M` và `V`, phi cộng tính. `6+/one` (`n=39`) thiếu kiểm định cluster-bootstrap `ego_cluster_boot_v1`.
- **Cảnh báo `Delta_r`:** chuẩn L2 **giảm** nhưng góc `1 − cosine` **tăng** trên cả `WN18RR` (`0.2084→0.2049` vs `0.3980→0.4087`) và `FACT` (`0.2381→0.2333` vs `0.1908→0.1973`). Không thay thế định nghĩa góc trong protocol bằng L2.
- *(Trích dẫn câu chữ Results & Discussion đầy đủ: [INDEPENDENT_REVIEWER_REPORT_R2.md](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/research_notes/M2-EXT-P3/r3_reproducibility_toolkit/INDEPENDENT_REVIEWER_REPORT_R2.md).)*

### 4.3 Kết quả tái lập P3 R3 & đối chiếu bitwise R2–R3
- Trạng thái `runs/p3_full168_r3/`: **`PENDING`**.
- Toàn vẹn 168/168 & bitwise diff R2–R3: **`PENDING`**.
- `raw_rng_state_snapshot`: **`NOT_VERIFIED`** (schema `p3_phase2_v1` không lưu byte trạng thái RNG).
- **Quy tắc bất biến:** KHÔNG gộp R2 và R3 thành `n = 8` block.

---

## 5. Thử nghiệm Locked Run W8 (có điều kiện)

- Benchmark tốc độ `1 snapshot × 1 epoch` trong WSL2: **`PENDING`**.
- Kết quả W8 (`H1/H2/H3a`, `M2 G3`, `M3 RETAIN/ABSTAIN`): **`PENDING` (`BLOCKED` cho tới khi đủ 3 cổng cứng trước `12:00 26/12/2026`)**.

---

## 6. Giới hạn nghiên cứu & Kết luận tạm thời

- Độ phân giải thống kê bị chặn tại `p >= 0.125` do `n = 4` block trên đồ thị cố định (*transductive*).
- Chưa có bằng chứng liều đáp ứng (`WN18RR_1170` chưa chạy GPU) và chưa có chứng nhận G2/G3 bằng ngưỡng số.
- Kết luận cuối cùng cho bản nộp 26/12/2026: **`PENDING`** (cập nhật ngay sau khi có kết quả Pha 1, Pha 2 và quyết định GO/NO-GO Pha 3).
