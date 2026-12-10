# Báo cáo Rà soát Toàn diện Sau M1 (`M2 → M3 → M4` & Gates/Freeze)

- **Ngày kiểm toán:** `2026-12-10` (nhánh `codex/x1-data-pilot`, sau commit `398f036`).
- **Phạm vi:** Rà soát sức khỏe mã nguồn, khớp nối end-to-end `M1 → M2 → M3 → M4`, tác động thực nghiệm của quy tắc chiếu Ontology 2.0 lên mật độ đồ thị (trên `374` bài thật đầu tiên của Stage 4.9), và bảng kiểm tham số `TO_BE_FROZEN` của `configs/protocol_v1.yaml`.
- **Trạng thái 4 bậc (`AGENTS.md §5.1`):** `TESTED` (code & synthetic E2E) + `EXECUTED (Dev Dry-Run)` trên 374 bài thật; **chưa** cấp chứng nhận khoa học cho cổng `G1–G6 / W7`.

---

## 1. Sức khỏe Toàn Kho Mã Nguồn & Gates

| Kiểm tra | Lệnh | Kết quả | Ghi chú |
|---|---|---|---|
| **Ruff Lint toàn repo** | `ruff check --no-cache .` | **PASS** (`0` lỗi) | Sạch toàn bộ `src/`, `scripts/`, `tests/`. |
| **W1 Source/Contracts** | `python scripts/verify_w1.py --ci` | **PASS** | `protocol_v1.yaml` sha256 `fafd8f34…`. |
| **G1 Code Conformance** | `python scripts/verify_g1.py --ci --code-checks` | **PASS** (`4 passed`) | Scientific G1 vẫn `BLOCKED` chờ Production M1. |
| **W7 Freeze Check** | `python scripts/verify_w7.py --ci` | **PASS** (chưa freeze) | Chờ resolve toàn bộ `TO_BE_FROZEN_*`. |
| **Synthetic E2E (`M1→M2→M3→M4`)** | In-memory smoke check (60 orgs, 3 seeds) | **PASS** | `valid_folds=5/5`, `sed_available=60/60`, `arm_c_rank=1.0`, `auditor=RETAIN`, `p_wcb` hữu hạn. |
| **Targeted `pytest -q` (M1-bridge, M2, M3, M4, Scientific, Hard Invariants)** | `pytest` 10 bộ test lõi (WSL Python 3.11) | **PASS** (`110 passed, 10 skipped, 0 failed` trong 49,7s) | 10 skipped là các test `test_config_consistency.py` chờ W7 freeze. |

---

## 2. Phát hiện Kiểm toán Khớp nối Sau M1 (Structured Findings)

### `M4-AUD-001` — `HIGH` — Điền mặc định `0.0` khi thiếu support drift trong `scripts/run_m4_evaluation_and_stats.py`
- **File:** `scripts/run_m4_evaluation_and_stats.py:139-140`
- **Expected / Invariant:** `configs/protocol_v1.yaml:57` (`missing_support_primary: complete_support_only`) và `h1.population: recurring_nonOOV_complete_support` yêu cầu chỉ giữ câu hỏi có đủ drift của mọi thực thể hỗ trợ; tuyệt đối không điền giá trị mặc định `0.0` (vi phạm `AGENTS.md §4.5`).
- **Actual:** `q_sed = float(np.median(valid_seds)) if valid_seds else 0.0` và `q_excess = ... else 0.0`.
- **Proposed Minimal Fix:** Khi tạo runner M4 mới cho bộ `3.126` bài, bắt buộc kiểm tra `len(valid_seds) == len(support)` mới đưa vào `H1_primary` (như `scripts/n1_h1.py` đã làm với `dropna`), và ghi log số câu hỏi bị loại vào báo cáo `missing_support`.

### `M4-AUD-002` — `HIGH` — `pseudo_drift` trong `scripts/run_m4_evaluation_and_stats.py` dùng nhiễu Gauss thay vì `same_snapshot_pseudo_drift`
- **File:** `scripts/run_m4_evaluation_and_stats.py:144-146`
- **Expected / Invariant:** `configs/protocol_v1.yaml:83` (`falsification: same_snapshot_pseudo_drift`).
- **Actual:** Sinh `pseudo_drift` từ `rng.normal(0, mad_val)` với fallback cứng `0.05`.
- **Proposed Minimal Fix:** Dùng `same_snapshot_pseudo_drift` thực nghiệm (`median(at_a)` hiệu chuẩn theo `median(at_b)`) giống `scripts/n1_drift_s3.py:135-137`.

### `M4-AUD-003` — `MEDIUM` — `src/evaluation/qa_panel.py` thiếu filtered ranking & chưa nối Arm C
- **File:** `src/evaluation/qa_panel.py:88-129`
- **Expected:** Filtered ranking (loại các đáp án đúng khác `others`, như `src/evaluation/n1_panel.py:104-109` đã triển khai) và nối `paths.bounded_paths.rerank_arm_c` cho Arm C với exact-B fallback.
- **Proposed Minimal Fix:** Trong runner M4 Production cho bộ `3.126` bài, ưu tiên dùng `n1_panel.reciprocal_rank_path` + `paths.bounded_paths.rerank_arm_c` (không sửa script lịch sử v3.1).

### `M1-M2-HANDOFF-001` — `MEDIUM` — `src/kge/adapter.py` đòi hỏi gói run chuẩn có chứng chỉ G1/G2 artifact-backed
- **File:** `src/kge/adapter.py:89-116`
- **Observation:** `load_snapshots_from_run()` khóa rất chặt (bắt buộc có `snapshots/<sid>/snapshot_edges.parquet`, `run_manifest`, và chứng chỉ `gates/G1/*.json`, `gates/G2/*.json` hợp lệ). Khi chạy Stage 4.10–4.18 Production trên `3.126` bài, cần xuất đúng cấu trúc thư mục run này để M2 nạp trực tiếp qua `load_snapshots_from_run()` mà không cần đường vòng.

---

## 3. Đánh giá Tác động `developed_by:ONGOING` & `is_CEO_of:valid_from=None` lên M2 & M4

Chạy chẩn đoán trực tiếp trên **`374` bài thật** đầu tiên của Stage 4.9 (`12,0%` tổng số `3.126` bài) tại cutoff cuối `2026-08-31`:

| Chỉ số đồ thị (trên `374` bài thật) | Kịch bản A · Strict `snapshot.py` (hiện hành) | Kịch bản B · Ceiling (giữ toàn bộ `FactVersion`) | Chênh lệch |
|---|---:|---:|---:|
| Số nút (thực thể duy nhất) | **769** | 1.013 | +31,7% |
| Số cạnh duy nhất | **674** | 996 | +47,8% |
| Thực thể bậc `>= 3` (`S3`) | **87** | 139 | +59,8% |
| Thực thể bậc `>= 5` | **33** | 44 | +33,3% |
| Đường đi 2-hop (toàn đồ thị, không shortcut) | **1.190** | 1.978 | +66,2% |
| Đường đi 3-hop (toàn đồ thị, không shortcut) | **1.955** | 3.534 | +80,8% |
| Đường đi 2-hop trong tầng `deg >= 3` (`S3`) | **215** | 399 | +85,6% |
| Đường đi 3-hop trong tầng `deg >= 3` (`S3`) | **402** | 811 | +101,7% |

**Kết luận định lượng:**
- Ngay cả khi **giữ nguyên 100% quy tắc Strict của `snapshot.py` (Kịch bản A)**, chỉ với `12%` corpus (`374` bài) đã có `87` thực thể `deg >= 3`, `215` đường đi 2-hop và `402` đường đi 3-hop trên `S3`.
- Khi đủ **`3.126` bài (`×8,4`)**, Kịch bản A hoàn toàn **đủ mật độ cho cả M2 (`N_ref >= 50` mỗi bucket) lẫn M4 (`G4 QA power`)** mà **không cần nới lỏng Ontology 2.0** (bảo toàn 100% kỷ luật khoa học của `config/ontology.yaml`).

---

## 4. Bảng kiểm Tham số `TO_BE_FROZEN` cần chốt trước W7 (`configs/protocol_v1.yaml`)

| Tham số trong `protocol_v1.yaml` / `kge.yaml` / `statistics.yaml` | Giá trị đề xuất chốt | Căn cứ kỹ thuật |
|---|---|---|
| `snapshots.schedule` (chốt lịch snapshot) | **`bimonthly_9`** (`T01..T09`, `G = 8` chuyển tiếp) | `stage46_include_temporal_profile.json` phủ đều `292–402` bài/kỳ; cho `G = 8` cụm WCB (tốt hơn hẳn `quarterly_6` chỉ có `G = 5`). |
| `kge.dimension` | **`64`** (chọn trên Dev `search` mù kết quả) | Khớp `s3_backbone_v33.yaml`; cân bằng biểu diễn & ổn định Procrustes. |
| `alignment.method` & `cosine_estimand` | **5-fold Cross-Fit Procrustes**, Primary **`centered`**, Sensitivity **`affine` + Euclidean `L2`** | Loại bỏ 100% in-sample shrinkage bias; `crossfit.py` đã hỗ trợ cả hai. |
| `drift.bucket_merge_policy` & `mad_epsilon` | **`support >= 50`**, **`mad_epsilon = 1e-4`**, **`mad_threshold = 1e-12`** + Sensitivity **`entity_scores_knn(k=50)` & `Q_n`** | Tránh bước nhảy bucket cứng cho hub bậc cao trên đồ thị `3.126` bài. |
| `h3a.path_features` | **`pcra_score`** (bounded, `max_hops=3`, `exact_B_ranking_fallback`) | `src/paths/bounded_paths.py` giảm hub dominance (Lin et al. 2015). |
| `statistics.primary_inference` & `wcb` | **Transition-cluster WCR-t Webb-6**, `draws = 9999`, `seed = 101` | Đã sửa lỗi chiếu lại $M_{\text{FE}}$ (Roodman et al. 2019) & `df_adjust` nested FE. |
| `statistics.falsification` | **`same_snapshot_pseudo_drift`** (thực nghiệm hai chiều `at_a <-> at_b`) | Đúng `protocol_v1.yaml:83`, mạnh hơn nhiễu Gauss. |
