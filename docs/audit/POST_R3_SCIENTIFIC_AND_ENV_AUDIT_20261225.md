# Kiểm toán Sau R3: `prod_m2_m3_m4.py`, Tồn đọng Khoa học & Vệ sinh Môi trường

25/12/2026 · UTC+7 · Cập nhật sau vá `PROD-001`–`PROD-009`, đóng sổ `G2-R2 54/54` và hoàn tất benchmark Gate 3 trên WSL2 · Chỉ đọc trên R1/R2/R3, M1 thật (`s418`/`s412`) và `p3-wsl-e744` · **`AMEND-2026-013.yaml` vẫn `DRAFT_PENDING_OWNER_APPROVAL`, chưa chạy W8 chính thức.**

---

## 1. Kiểm toán & trạng thái vá mã `src/experiments/prod_m2_m3_m4.py` & `scripts/run_w8_locked.py`

> **Trạng thái 25/12/2026 13:42 UTC+7:** Đã vá trọn vẹn `PROD-001`–`PROD-009` (`IMPLEMENTED` + `TESTED` bằng `ruff` PASS và **`pytest` thật trên WSL2: `33 passed, 12 subtests passed in 27.01s`**). Chưa `EXECUTED`/`VERIFIED` toàn bộ W8 400-epoch.

| Finding ID | Mức | Tệp / Dòng | Lỗi ban đầu | Bản vá đã áp dụng | Trạng thái |
|---|---|---|---|---|---|
| **PROD-001** | `HIGH` | `src/experiments/prod_m2_m3_m4.py`; `scripts/run_w8_locked.py` | Với `m1_layout='canonical_s418'`, thiếu `--s412-dir` âm thầm trả `fv_path=None` → M3 `100% ABSTAIN`. | Fail-closed: `PermissionError` (`production_certified` & `assert_w8_locked_prerequisites`) / `ValueError` (`dev_dryrun`) nếu `canonical_s418` thiếu `s412_dir`. | `TESTED` (`test_prod001_canonical_s418_requires_s412_dir`) |
| **PROD-002** | `HIGH` | `src/experiments/prod_m2_m3_m4.py` | `run_m3_auditor` bỏ qua lọc INV-01 âm thầm khi thiếu/lỗi parse cutoff một snapshot nhưng vẫn báo `inv01_cutoff_enforced=True`. | Khi `cutoffs_by_snapshot` được bật: parse tất cả giá trị, bắt buộc mọi `snap_b` trong `drift_df["transition"]` có mặt & hợp lệ ISO, báo lỗi `ValueError` nếu rỗng/thiếu/hỏng; báo trung thực `inv01_cutoff_enforced=bool(parsed_cutoffs)`. | `TESTED` (`test_prod002_m3_auditor_fails_closed_on_missing_or_bad_cutoff`) |
| **PROD-003** | `HIGH` | `src/experiments/prod_m2_m3_m4.py`; `scripts/run_w8_locked.py` | `out_dir.mkdir(exist_ok=True)` ghi đè trực tiếp `m2_entity_drift.parquet`, `m4_qa_panel*.parquet`, `prod_m2_m3_m4_manifest.json`. | Thêm `_check_output_dir_clean(out_dir)` gọi ngay đầu `run_prod_m2_m3_m4` và trước khi ghi `W8_LOCKED_RUN_START` trong `run_w8_locked.py`; raise `FileExistsError` nếu đã có artifact mục tiêu. | `TESTED` (`test_prod003_refuses_to_overwrite_existing_outputs`) |
| **PROD-004** | `MEDIUM-HIGH` | `src/experiments/prod_m2_m3_m4.py` | `positive_control` chỉ kiểm `rewired_set` (không kiểm `b_triples_set`, có thể co đồ thị), đánh dấu `touched_non_injected` cả khi không đổi cạnh, và hardcode `0.10`/`101`. | Kiểm `forbidden = b_triples_set | rewired_set`, chỉ đánh dấu `touched_non_injected` khi `rewired=True`, đọc `pos_ctrl_injected_fraction`/`pos_ctrl_seed` từ `cfg["controls"]["positive"]` (giữ mặc định `0.10`/`101` không sửa YAML), ghi `original_edge_count`, `rewired_edge_count`, `rewired_edges`, `collisions_unrewired`. | `TESTED` (`test_prod004_positive_control_preserves_edge_count_and_uses_params`) |
| **PROD-005** | `MEDIUM` | `src/experiments/prod_m2_m3_m4.py`; `scripts/run_w8_locked.py`; `configs/prod_m2_m3_m4_v1.yaml` | Đường dẫn mặc định tương đối theo CWD thay vì `repo_root`. YAML vẫn ghi `AMEND-2026-007` và `[300, 400, 500]`; `--workers 8` mặc định. | Thêm `_resolve_repo_path(repo_root, path)` ưu tiên `repo_root` cho `config_path` và `--freeze-manifest`. **Giữ nguyên `configs/prod_m2_m3_m4_v1.yaml`** (bảo toàn hash lịch sử; truyền `--sensitivity-epochs 400` và `--workers 3` khi chạy W8). | `TESTED` (`test_prod005_resolve_repo_path_prefers_repo_root`) |
| **PROD-006** | `MEDIUM` | `src/experiments/prod_m2_m3_m4.py` | `_entity_scores_qn` không dùng `merged_groups`, nhảy toàn cục và hạ ngưỡng `max(5, n_avail - 1)` thay vì fail-closed `NaN`. | Nhập và dùng `merged_groups` từ `drift.crossfit`, giữ đúng điều kiện LTO `len(members) >= support`, thiếu hỗ trợ trả `NaN`. | `TESTED` (`test_prod006_entity_scores_qn_merges_groups_and_fails_closed`) |
| **PROD-007** | `MEDIUM` | `src/experiments/prod_m2_m3_m4.py` | `m4_qa_panel.parquet` trộn universe (`rr_arm_a` = `Seen-at-T1`, `rr_arm_b` = `Open-World`). | Thêm `rr_arm_b_open`, đồng nhất `rr_arm_a = rr_arm_a_open` khớp `rr_arm_b` (`Open-World E(T_b)`), giữ `rr_arm_a_seen_t1`/`rr_arm_b_seen_t1` (`E(T_b) ∩ E(T_1)`), ghi `panel_universe_note` trong manifest. | `TESTED` (`test_prod007_and_prod008_panel_universe_and_matrix_cache`) |
| **PROD-008** | `MEDIUM` | `src/experiments/prod_m2_m3_m4.py` | Chuyển `list[list[float]]` → `np.ndarray` mỗi query × seed × arm (tới 12 lần/query) và dùng `iterrows()`. | Cache `(ent_mat, rel_mat)` theo `(sid, seed)` trong `run_m4_eval_and_stats`, thêm tham số keyword-only tùy chọn `ent_mat`/`rel_mat` (tương thích ngược `test_hard_invariants.py`), thay `iterrows()` ở M3/M4 bằng `to_dict("records")`. | `TESTED` (`test_prod007_and_prod008_panel_universe_and_matrix_cache`) |
| **PROD-009** | `LOW` | `src/experiments/prod_m2_m3_m4.py`; `scripts/run_w8_locked.py` | `_git_commit`/`_git_dirty_state` thiếu `cwd=repo_root`; `run_w8_locked.py` gọi `verify_w7.py` thiếu `-B`. | Truyền `cwd=repo_root` (mặc định `None` tương thích mock), gọi `_git_commit(repo_root)` 1 lần, thêm `-B` khi gọi `verify_w7.py` và cập nhật assertion tương ứng trong `tests/test_canonical_s418_cert_and_w8.py`. | `TESTED` (`test_prod009_git_helpers_pass_cwd`) |

*Kiểm tra tích cực đã xác nhận:* `_clean_json` giữ đúng thứ tự `bool` trước `int`; Arm C dùng single-source BFS từ `head` (không đọc `gold_tail`, giữ `fallback_used` chính xác); `fit_two_way_fe` và `wild_cluster_bootstrap` truyền đúng `query_indices` và dùng restricted Webb-6; `_paired_cluster_bootstrap` cài đúng CRV1 restricted under `H0`.

---

## 2. Benchmark Gate 3 trên WSL2 (25/12/2026 13:40–13:42 UTC+7)

Môi trường: Ubuntu WSL2, `/home/ducan/.venv-evolving-kg/bin/python` (Python `3.11.18`, `numpy 2.2.6`, `pandas 2.3.3`, `pyarrow 23.0.0`, `pytest 9.0.2`, `12` CPU logic, RAM `3.916,8 MiB`). Chỉ đọc `outputs/m1_s418_production_20261214` (`10` snapshot `T01..T10`, `27.409` cạnh) và `outputs/m1_s412_production_20261214` (`10.783` dòng, `s412_dirty_state=True`).

- **M2 TransE-L2 training (`30` chính + `6` positive control `T06`/`T10` = `42.464.400` triple-epochs, 400 epoch, `d=64`, `batch_size=1`):**
  - `T10 × 1 epoch × 1 seed`: `0,3316 s` (`4.978` cạnh, `66,61 µs/cạnh`, RSS `178,2 MiB`).
  - `workers=1`: `0,9679 s` / 3 seed (`15.429,7 step/s`) → **`0,7645 h` (`45,9 ph`)** (`main_only=0,5921 h`).
  - `workers=2`: `0,8159 s` / 3 seed (`18.304,0 step/s`) → **`0,6444 h` (`38,7 ph`)** (`rss_child=142,2 MiB`, `mem_after=3.161,0 MiB`).
  - `workers=3`: `0,4590 s` / 3 seed (`32.534,3 step/s`) → **`0,3626 h` (`21,8 ph`)** (`main_only=0,2808 h`, `rss_child=146,2 MiB`, `mem_after=3.125,0 MiB`). *(Đã gồm spawn overhead của phép đo 1-epoch; chạy thật 400 epoch sẽ nhanh hơn.)*
- **Chi phí ngoài huấn luyện (đo trực tiếp, không ước đoán):**
  - **M2 Procrustes crossfit + `entity_scores` (4×) + `sym_neg` + `knn`:** `T09->T10` (`4.256` nút bền vững, bucket `{0: 3715, 1: 395, 2: 146}`): crossfit `0,1707 s`/lần (`~4,61 s`/chuyển tiếp), `entity_scores` `6,209 s`, `sym_neg` `11,894 s`, `knn` `0,635 s`, `n3` `0,001 s` → tổng 9 chuyển tiếp (hệ số bậc 2 `3,635×`) `~0,053 h` (`~3,2 ph`).
  - **M2 `_entity_scores_qn` (điểm nghẽn ẩn $O(\sum_b n_b^3)$):** `T09->T10` ước lượng `488,2 s` (`0,1313 s`/thực thể ở bucket 0 `3.714` phần tử); tổng 9 chuyển tiếp **`1.403,6 s` (`0,390 h` / `23,4 ph`)**, `mem_after=3.234,7 MiB`.
  - **M3 auditor (`s412` thật):** `1.000` dòng trong `0,298 s` (`100% RETAIN`, `inv01_cutoff_enforced=True`) → `< 0,002 h`.
  - **M4 scoring (`65.844` truy vấn, `eligible_paths` mất `1,20 s`):** mẫu `100` truy vấn `T09->T10` (`3` seed × `5` phép chấm + `path_answers` + `Arm C BFS`, đã có cache `PROD-008`) mất `2,182 s` → cận trên tuyến tính **`1.436,9 s` (`0,399 h` / `23,9 ph`)**, `mem_after=3.208,1 MiB`.
  - **TWFE + WCB 9999 (`65.844` dòng × `24` hồi quy):** `fit=0,155 s + wcb=0,474 s` → **`~15,1 s` (`0,004 h`)**.
- **Tổng dự phóng W8 (cận trên bảo thủ, `sensitivity_epochs=[400]`):**
  - **`workers=3`: `~1,211 h` (`~73 ph`)** · `workers=1`: `~1,613 h` (`~97 ph`).
  - So với mốc `2026-12-26T00:00+07:00` (còn `~10,3 h`, ngân sách `rem − 2,0 h = ~8,3 h`): **`PASS` (dư `~7,1 h`)**.
  - So với mốc `2026-12-26T12:00+07:00` (còn `~22,3 h`, ngân sách `rem − 2,0 h = ~20,3 h`): **`PASS` (dư `~19,1 h`)**.
  - *Lưu ý khoa học:* Benchmark không xác minh `G3` (`require_all_folds_valid=True`, `max_gap=0,65`, `max_relative_holdout_residual=1,50`) hay `positive_control` trên dữ liệu thật `T01..T10`; nếu chạy W8 thật, G3 vẫn có thể `FAIL`/`INCONCLUSIVE`.

---

## 3. Kiểm tra các tồn đọng khoa học

| Hạng mục | Bằng chứng kiểm trực tiếp (25/12/2026) | Mức / Trạng thái |
|---|---|---|
| **M1 · G2-R2 (`54` đơn vị)** | **ĐÃ ĐÓNG SỔ 54/54 (`OPEN=0`) lúc `13:32 25/12/2026`:** `outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/` — `REGISTER_54.csv` (`6b5a5343...db8c`, `24 AGREED + 30 ADJUDICATED + 0 OPEN`), `ADJUDICATION.csv` (`ef7fa50f...cd94`, `88/88 DECIDED`), `r2_submission_manifest.json` (`3dfcc1a8...eab5`, `R02`, `blind_independence_confirmed=true`, `f_after_lock=4/4 "1"`, `scientific_certified=false`). Đã chạy độc lập `certify_m1_s418_descriptive_g2.py` trên WSL2 → **`6/7 PASS`**, blocker duy nhất: **`AMEND_2026_013_NOT_APPROVED`**. **Công khai bắt buộc:** `PX_01 = project_owner` (`independent_from_r1_owner_v1=false`, chấm ẩn danh X/Y, nghiêng `R2=63 / R1=22 / CUSTOM_OR_BOTH=3`), `ab_sent_at`/`cdef_sent_at = UNKNOWN_NOT_RECALLED`, và 2 chênh lệch ngày URL GenK (`CASE_074`, `CASE_081`). | **Mô tả ĐÃ ĐÓNG** (`scientific_certified=false`; chờ ký `AMEND-2026-013`) |
| **M1 · `s412` provenance** | `s412/manifest.json` có `git.dirty_state: true` và `corroboration_model: D15_append_only_no_supersede` (`0` RETRACT/SUPERSEDE/NEGATED/`valid_to`/`supersedes_version_id`). M3 trên dữ liệu thật chỉ sinh `RETAIN/ABSTAIN`, không có `REPLACE/DECAY`. | `GOVERNANCE` (đã ghi rõ trong `AMEND-2026-013` và manifest) |
| **M2 · `P35B-NUM-01`** | `reports/figures_c/p35b_20261221/extended_cpu/receipt.json`: `64` mô hình, `15.728.640` điểm, `over_tolerance: 473`, `max_score_error: 2,0933e-08`, `flags_changed: 0`, **`reps_changed: 1`**, `max_mean_auc_error: 5,298e-08`, `max_pooled_auc_error: 1,656e-09`. *(Lưu ý: các tóm tắt trước nêu `flags_changed=0` nhưng chưa nhấn mạnh `reps_changed=1` — cần công khai đủ khi báo cáo P3.5b.)* | `LOW / OPEN` |
| **M2 · `P3 Phase 1` & `E3`** | `outputs/m2_ext_p3/phase1_20261222/checks.json` → `status: PASS`, `fit_cal_invariance: PASS`, `fixtures: PASS`, `power_csv: PASS`, `max_abs_p4: 0.0` (3 dataset × 572 cluster checks). `outputs/ext_20261221_v1/e3_status.json` → `864` mô hình, `48 PASS / 4 CLEAR_FAIL / 5 INCONCLUSIVE`, `certification: false`. `B1` (`demo.py --self-test`): `INSIDE: 14, INCONCLUSIVE: 15, CLEAR_FAIL: 7`. | `VERIFIED` (Dev, chưa đạt G3) |
| **M2 · P3 R2/R3 (`P3-08`)** | R3 `168/168` trùng bit 100% với R2 (khác duy nhất `created_at_utc.npy` trong `.npz`). Vẫn cần chủ sở hữu chốt: (a) báo cáo chính dùng Procrustes v1 (toàn fit) hay v2 (5-fold), (b) định nghĩa tiêu chí "xóa đảo chiều" Simpson (2 đầu vs giảm đều), (c) tách bạch `L2` vs `1 − cos` quan hệ, (d) chưa có biên tương đương thống kê giữa `E3 slot_indexed` và `R2/R3 edge_keyed`, và (e) chưa tái kiểm độc lập toàn bộ tương quan Spearman. **R2/R3 không phải mẫu độc lập.** | `GOVERNANCE / OPEN` |
| **Cổng P6 (`demo.py --self-test`)** | `PASS` (P4 30 paths, B1 387 files, E3 242/242, 960 replay rows, 57 decisions, chặn cả 2 phép sửa giả trong RAM). `G2 pending`, `G3 uncertified`. | `VERIFIED` (Scope C snapshot `22/12`) |

---

## 3. Vệ sinh mã & môi trường

| Hạng mục | Kết quả kiểm trực tiếp | Hành động đã làm / Khuyến nghị |
|---|---|---|
| **Static analysis (`ruff`)** | `.venv\Scripts\ruff.exe check src scripts tests` (`ruff 0.15.20`) → **`All checks passed!` (`RC=0`)**. | Đạt sạch |
| **Cổng CI (`W1`, `G1`, `W7`)** | `verify_w1.py --ci`: `PASS` (chỉ scaffold; chưa có W1 tag). `verify_g1.py --ci --code-checks`: `CODE_CONFORMANCE_PASS` (`4 passed`). `verify_w7.py --ci`: `PASS` (chưa có W7 tag). | Đúng trạng thái pre-freeze |
| **Bí mật `.env`** | `.gitignore:94` chứa `.env`; `git ls-files .env` rỗng (không bị track). | An toàn |
| **`.gitattributes` & 9 tệp `.bin`** | `git diff .gitattributes` thêm dòng `docs/audit/S410-DEV-03/.../raw_responses/*.bin binary -eol` để giữ byte CRLF gốc của wire response. | **Chủ đích đúng** — không revert; xử lý riêng khi làm sạch repo trước tag W7 |
| **5 launcher cũ ở gốc `runs/`** | Đã thêm `C:\Users\ducan\evolving-kg-drift-runs\DEPRECATED_DO_NOT_USE.md` đánh dấu lỗi thời (không xóa tệp lịch sử). | `IMPLEMENTED` |
| **Thư mục tạm `.pytest-tmp*`** | Tồn tại 7 thư mục cũ (`.pytest-tmp`, `.pytest-tmp-s44-*`, `.pytest_cache`), trong đó `.pytest-tmp-s44-red-linux` có ký tự điều khiển NTFS cuối tên (`\uf00d`). | Chỉ báo cáo, không tự xóa (cần người sở hữu duyệt nếu dọn) |
| **Môi trường Python Windows vs WSL2** | `.venv` Windows (Python 3.11) bị Application Control chặn DLL `_socket`/`pyarrow`; system Python 3.12 chạy tốt `numpy`/`pyarrow`/`psutil`; **Ubuntu WSL2** (`Stopped`) cần dùng cho `pytest` thật có `pandas` + benchmark W8. `MiKTeX xelatex.exe` có sẵn trên Windows. | Dùng WSL2 cho `pytest` thật & W8 |
| **Git tree, Worktree & Backup** | `main`: `123` dòng `git status --short` (17 sửa + 106 untracked); `8` worktree (`p3-wsl-e744` sạch ở `898a399`); chỉ có 1 tag `data/pre-gate-a-audit-v1`. `C:` trống `~151 GiB`, `D:` trống `~14,4 GiB`. R1/R2/R3 (~5 GB) chỉ có 1 bản trên `C:`. | Bảo toàn `p3-wsl-e744`; lập bản backup checksum ngoài ổ `C:` nếu có ổ rời |
| **Độ ổn định hệ thống Windows** | Đã ghi nhận Windows Update tự cài `OpenAI.Codex` ngắt `bench4` lần 1 (`02:56:56`) và power off/wake (`User32 ID 1074`, `03:47:58`). | Tạm dừng Windows Update & giữ AC trước mọi lượt chạy dài |
