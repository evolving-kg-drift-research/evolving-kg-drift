# Báo cáo kiểm toán `M2-B1-001` — Bất định đa tiến trình (`INV-04`) trên nhánh `6_positive` của B1

Ngày ghi nhận: **16/12/2026** · Phê duyệt xử lý: **Phương án A** (chủ dự án qua chat).

## 1. Hồ sơ phát hiện (`AGENTS.md §6.1`)

- **Finding ID:** `M2-B1-001`
- **Severity:** `HIGH`
- **Affected Components/Files:**
  - `research_notes/M2-B5-20261213/measurement/run_a1_screening.py` (dòng 229, 236, 246–247, hàm `build_50pct_intervention_graph`)
  - Ảnh hưởng gián tiếp: `research_notes/M2-B5-20261213/measurement/b1_contract.py` (`plan`), `research_notes/M2-B5-20261213/measurement/verify_b1.py` (`inspect_block` dòng 60)
- **Expected Behavior / Invariant:** Theo `INV-04` (Deterministic Rebuild), gọi `b1_contract.plan(specs, key)` ở hai tiến trình Python độc lập phải sinh ra bộ đồ thị `0_base..6_positive`, `targets` và `tiers` trùng khớp từng bit.
- **Actual Behavior:** Khi chạy `verify_b1.py outputs/b1_dev_screen_20261215_v1` trong tiến trình Python mới, bộ kiểm chứng dừng ở khối đầu tiên với `ValueError: Graph/domain binding` tại `verify_b1.py:60`.
- **Evidence:**
  - Chạy `verify_b1.py` trước khi vá: `exit code 1`, `ValueError: Graph/domain binding`.
  - Đối chiếu trực tiếp trên `T01_random_A_0.npz`: 14/14 đồ thị `0_base..6_growth` khớp `True`, duy nhất `6_positive` khác `False`.
  - Tái hiện độc lập trước khi vá: cùng `PYTHONHASHSEED=0` chạy 2 lần cho `6_positive` giống nhau (`True`), khác `PYTHONHASHSEED` (`0` vs `1`) cho `6_positive` khác nhau (`2947e349...` vs `412ef957...`).
- **Root Cause (Confirmed):**
  - `growing_rels = {r for r, cnt in by_relation.items() if cnt > 0}` là `set` Python không có thứ tự cố định giữa các tiến trình (`PYTHONHASHSEED=random`).
  - Dòng 236 dựng `syn_by_rel = {r: [] for r in growing_rels}` theo thứ tự băm ngẫu nhiên của tiến trình, sau đó dòng 246–247 gọi `for r in syn_by_rel: rng.shuffle(syn_by_rel[r])`, làm dịch chuyển luồng `rng` dùng để chọn `targets` của `6_positive`.
  - Lỗi không lộ khi `run_b1.py` chạy vì `run_b1.py` gọi `inspect_block()` trong cùng tiến trình Python; cũng không lộ trong `test_b1.py` trước đây vì fixture chỉ có 1 quan hệ duy nhất (`{"r": 120}`).
- **Proposed Minimal Fix:** Đổi dòng 236 `run_a1_screening.py` thành `{r: [] for r in sorted(growing_rels)}` (giữ nguyên `verify_b1.py`, `b1_contract.py` và toàn bộ dữ liệu đầu ra lịch sử).
- **Regression Tests:** Bổ sung `test_intervention_cross_process_determinism` trong `research_notes/M2-B5-20261213/measurement/test_b1.py` (3 quan hệ `r0, r1, r2`, chạy 2 tiến trình con với `PYTHONHASHSEED=0` và `PYTHONHASHSEED=1`).
- **Remaining Blockers:**
  - Đợt chạy `outputs/b1_dev_screen_20261215_v1` giữ nguyên trạng thái `EXECUTED` (không đạt `verify_b1.py` nghiêm ngặt do `6_positive` sinh dưới `PYTHONHASHSEED` ngẫu nhiên của tiến trình cũ).
  - Trong Phạm vi C (`docs/SCOPE_C.md`), G2 vẫn chờ gán nhãn; G3, B2, QA, W7 và W8 tiếp tục bị chặn.

## 2. Kết quả kiểm toán chỉ-đọc trên `outputs/b1_dev_screen_20261215_v1` (trước khi vá)

Script kiểm toán: [audit_b1_partial_verify.py](audit_b1_partial_verify.py) · Kết quả JSON: [m2_b1_001_audit.json](../../../outputs/b1_dev_screen_20261215_v1_evidence/m2_b1_001_audit.json).

- **Provenance & toàn vẹn tệp:** `manifest.json` và `header.json` khớp `binding` tiền-vá (`000c7c03e8ce4354ffeb822d422b18e1852cd1522cbd77df5bed667fe0c7a43e`), đủ 388 tệp và khớp **387/387 SHA-256**.
- **Đồ thị tất định (`0_base..6_growth`):** Khớp **14/14 đồ thị** và toàn bộ `6_growth` coupling traces trên **192/192 khối**.
- **Ảnh hưởng của `M2-B1-001`:** `192/192` khối lệch hash `6_positive` khi tái tạo dưới `PYTHONHASHSEED` khác; cấu trúc `targets`/`tiers` đã lưu trong `.npz` vẫn hợp lệ (đủ liều `realized_dose >= 0.5`, khớp số lượng `direct_target`).
- **Tái tính độc lập toàn bộ điểm & CI:**
  - Tái tính **23.040/23.040 fold Procrustes** (`192 × 8 × 3 × 5`), toàn bộ hợp lệ và hữu hạn.
  - Tái tính LTO `oracle()` (`delta`, `r`, `sed_plus`, `q95`, `flag`) khớp **192/192 khối** (`atol = 1e-12`).
  - Tái tính `blocks.json` và `summary.json` khớp hoàn toàn (`screening = "CLEAR_FAIL"`, `panel = "NOT_EVALUATED"`, `certified = false`).
  - **Cả 7/7 ô `CLEAR_FAIL`** (`T01/degree/A/cal/2`, `T01/degree/B/cal/2`, `T02/random/A/cal/1`, `T05/degree/A/cal/2`, `T05/degree/B/cal/2`, `T05/random/A/cal/2`, `T05/random/B/cal/2`) đều nằm ở nhánh hiệu chuẩn **`cal/*` (không phụ thuộc `6_positive`)**.
- **Tổng thời gian chạy tích lũy 192 khối:** `40.583,57` giây (~11,27 giờ).

## 3. Xác minh bản vá (`IMPLEMENTED / TESTED`)

- `ruff check .`: **PASS (0 lỗi)**.
- `pytest` 6 bộ kiểm thử lõi M2/B1/INV (`-W error`): **52 passed** (bao gồm `test_intervention_cross_process_determinism`).
- Kiểm tra đa tiến trình trên dữ liệu Dev thật (`T01`, `PYTHONHASHSEED=0` vs `1`): **khớp tuyệt đối** (`6_positive` hash = `bd4069bf5da413fabea399454ea0daeb5072b6530ce715f431977ef95ba9443f`).
- `run_b1.py preflight` sau khi vá: **192 khối**, `training = false`, `binding` mới = `68494c3ac42ff2471a004ed282418f29976a52b6a17acff19b76cd8d091d9289`.
