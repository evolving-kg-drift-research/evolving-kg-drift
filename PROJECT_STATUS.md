# Trạng thái sau SED⁺-QR Dev · 25/12/2026

[Thí điểm M2](reports/sedqr_dev128_20261225_v1/README.md) đã chạy và đối chiếu artifact 128 khối. Trên nhánh nối lại cạnh, M3 đạt độ nhạy 98,86% [98,54–99,17] và FPR 5,75% [5,11–6,43] ở bậc 0–2. Toàn bộ đạt 98,96% [98,67–99,23] và 5,80% [5,19–6,46]. Trung bình chia đều tám tổ hợp, CI 95% từng chỉ số. Tiêu chí chính đạt 8/8, đối chứng tăng trưởng CLEAR_FAIL với 4/24 ô trượt rõ, 20/24 chưa kết luận. Chưa đạt đầy đủ điều kiện Dev, không sửa G3.

## Trạng thái sau W8 · 25/12/2026 20:02 UTC+7

**W7 PASS, W8 đã chạy một lần và đã kiểm chứng artifact. G3 FAIL về độ nhạy.** [Báo cáo và giới hạn](reports/W8-LOCKED-S418-20261225.md) · [Manifest W7](data/manifests/w7_freeze.yaml) · [Manifest W8](outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json). Git sạch khi chạy tại `3fed57b`, hai tag chỉ ở local. G2 mô tả, không chứng nhận khoa học. H1 chưa đủ bằng chứng (p = 0,6599). H2 chính B − A = −0,05270 trên Seen-at-T1, H2 phụ = +0,08966 trên tập mở. H3a C − B = +0,07581. Không tự mở giai đoạn tiếp theo.

## Lịch sử trước W7 · 25/12/2026 14:12 UTC+7

Các bước khởi chạy bên dưới là bản ghi lịch sử. Không lặp lại W8.

**ĐÃ TẠM DỪNG SẠCH ĐỂ TẮT MÁY — `AMEND-2026-013.yaml` ĐÃ KÝ (`APPROVED`), chứng chỉ G2 mô tả ĐÃ CẤP (`PASS_WITH_DESCRIPTIVE_G2`, `scientific_certified=False`, `blockers=0`), git sạch tại `a150963` (chưa push).** Đã hủy gọn `task-531` (W7 `dev_dryrun`, mới chạy `~3 ph`), không còn tiến trình dự án nào trong WSL2, chưa gắn tag W1/W7, chưa chạm `data/locked_test/`, chưa chạy W8. Không gộp R2/R3 thành mẫu độc lập. Xem [R3_REPRODUCIBILITY_REPORT.md](R3_REPRODUCIBILITY_REPORT.md), [POST_R3_SCIENTIFIC_AND_ENV_AUDIT_20261225.md](docs/audit/POST_R3_SCIENTIFIC_AND_ENV_AUDIT_20261225.md) và [HANDOFF.md](HANDOFF.md).

| Mốc giờ Việt Nam | Trạng thái và bằng chứng | Quyết định tiếp theo |
|---|---|---|
| 24/12 21:04:51 | R2 EXECUTED, FULL_COMPLETED (`168/168`, `15,365 giờ` trong lô, `20 giờ 50 phút` tổng) | Bảo toàn nguyên trạng |
| 25/12 02:40–03:13 | Benchmark Stage A (`n=1/2/3` PASS bitwise, `n=4` dừng do Windows Update + thiếu RAM). Chốt **`n=3`**, launcher `p3_standalone_v2` đạt `8/8` test | Hoàn tất [R3_BENCHMARK_RESULTS.md](R3_BENCHMARK_RESULTS.md) |
| 25/12 03:50:35–10:14:41 | **R3 (`n=3`) `FULL_COMPLETED`:** 4 block (`95,18 / 94,40 / 94,52 / 94,57 ph`), `exit 2/2/2/0`, `0` lỗi `stderr`, `0` dòng dở (`9.600` dòng / `67.200` loss), `6,110 giờ` trong lô (**`2,515×` R2**), **`6,402 giờ` tổng** (**`3,25×` R2**). Warm-up RAM `>= 6,51 GiB`, min chạy `3,944 GiB`, temp `<= 48,69°C`, swap `<= 0,012 MiB` | Đã kiểm chứng xong cả 4 block |
| 25/12 10:16–10:19 | **Nghiệm thu độc lập R2–R3 (`audit_r3_vs_r2.py`):** `168/168` receipt/commit/native (`0.0`)/roles/leakage PASS; `E/R/loss_history/final_loss/schedule/binding` **`168/168` trùng bit (`max_abs=0.0`, `diffs=0`)**; đại lượng hạ nguồn khớp R2 v3 (`max_diff = 3,383e-13`). Khác biệt duy nhất: `created_at_utc.npy` trong `.npz` | Hoàn tất [R3_REPRODUCIBILITY_REPORT.md](R3_REPRODUCIBILITY_REPORT.md). Không chứng nhận G2/G3 |
| 25/12 12:54–12:59 | **Đóng gói kiểm toán R3:** [p3_full168_r3_audit_20261225](runs/p3_full168_r3_audit_20261225/manifest.json) (`50` input / `3` output, SHA-256 `5d9af1827b7dd2952190ef59aa34a18e99c829d779d9fa38ee224fe9915e08d9`), dán nhãn `runs/DEPRECATED_DO_NOT_USE.md`. Phát hiện `PROD-001`..`009` | Đã vá ở mốc 13:35–13:42 |
| 25/12 13:32 | **Cổng 2 · `G2-R2` đóng sổ `54/54` (`OPEN=0`):** [closed_v1_20261225](outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/) (`24 AGREED + 30 ADJUDICATED`, `88/88 DECIDED`, `R02` blind confirmed, `f_after_lock=4/4 "1"`). *Công khai:* `PX_01=project_owner` (`independent_from_r1_owner_v1=false`), `scientific_certified=false`, 2 chênh lệch URL GenK (`CASE_074`, `CASE_081`) | Đã cấp chứng chỉ mô tả ở mốc 14:06 |
| 25/12 13:35–13:42 | **Vá `PROD-001`–`PROD-009` & Cổng 3 · WSL2 Benchmark:** `ruff` PASS; `pytest` thật trên WSL2 (`pandas 2.3.3`/`pyarrow 23.0.0`): **`33 passed, 12 subtests passed in 27.01s`**. Benchmark `T10`/`T01..T10` trên WSL2 dự phóng W8 bảo thủ **`~1,211 h` (`~73 ph`, `workers=3`)** / `~1,613 h` (`workers=1`) | **PASS** cả mốc `00:00 26/12` (ngân sách `~8,3 h`) lẫn `12:00 26/12` (ngân sách `~20,3 h`) |
| 25/12 14:04–14:12 | **Mở Giai đoạn B/C & tạm dừng sạch:** Ký [AMEND-2026-013.yaml](amendments/AMEND-2026-013.yaml) (`APPROVED`, `decision_id=amend_2026_013_post_scope_c_w8_approval_20261225`, `amend_sha256=3e2dd5fd...4050`). Cấp [m1_s418_descriptive_g2_cert.json](outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/m1_s418_descriptive_g2_cert.json) (**`PASS_WITH_DESCRIPTIVE_G2`, `scientific_certified=False`, `blockers=0`**). Commit local `f9723cb` → `a150963` (chưa push; `configs/` sang `v1.0-frozen`, `wcb: {seed: 101, draws: 9999}`). Hủy `task-531` (thư mục dry-run rỗng `0` tệp, WSL2 không còn tiến trình dự án) | **Tắt máy an toàn.** Khi bật lại: chạy lại W7 `dev_dryrun` → `w7_freeze.yaml` → tag W1/W7 → W8 (`~1h40–2h`) |

**Điểm tiếp tục khi bật máy lại:** (1) W7 `dev_dryrun` trên `s418 + s412` (`epochs=20`, `cap=1`, `wcb_draws=9999`, `workers=3`, `~28–32 ph`); (2) xây `data/manifests/w7_freeze.yaml`, commit sạch, kiểm `verify_w1/w7` + full `pytest`, gắn tag local `v0.1-source-lock` & `protocol-v1-frozen` (`~3–5 ph`); (3) chạy W8 locked (`workers=3`, `--sensitivity-epochs 400`, `~65–75 ph`, công khai trung thực nếu `G3` `FAIL`/`INCONCLUSIVE` và M3 chỉ có `RETAIN/ABSTAIN`). Sau W8 mới xét tái xuất `scope_c.pdf`/`Scope_C.pptx`/`report_c_detailed.html`. **G3** chưa chứng nhận, **không** gộp R2/R3 thành 8 block.

---

## Lịch sử đến 03:13 · chỉ để truy nguyên

# Trạng thái hiện hành · 25/12/2026 03:13 UTC+7

**Đã chốt cấu hình benchmark `n=3` (3 worker) cho R3. R3 chính thức chưa khởi chạy do RAM Windows chưa đạt ngưỡng `6,0 GiB` sau khi khởi động WSL.** Không dùng launcher cũ tại gốc `runs\`; chỉ dùng `runs\p3_standalone_v2\RUN_P3_FULL168_R3.cmd`. Xem [kết quả benchmark](R3_BENCHMARK_RESULTS.md), [bàn giao mới](HANDOFF.md), [kế hoạch tối ưu](R3_OPTIMIZATION_PLAN.md) và [hướng dẫn vận hành](R3_EXECUTION_GUIDE.md). Hạn 26/12/2026.

| Mốc giờ Việt Nam | Trạng thái và bằng chứng | Quyết định tiếp theo |
|---|---|---|
| 24/12 21:04:51 | R2 EXECUTED, FULL_COMPLETED. WN18RR_7320 chính, FACT_822 thăm dò. Commit 898a399, FP64 d64, edge_keyed, 13/37/101, 400 epoch | Bảo toàn R1 và R2 |
| 25/12 02:24–02:32 | [R2 v3](runs/p3_full168_r2_analysis_20261225_v3/BAO_CAO_PHAN_TICH_R2_V3.md) UTF-8 và [đối chiếu E3](runs/p3_full168_r2_analysis_20261225_v3/DOI_CHIEU_E3.md). H1 vẫn chưa đủ bằng chứng (giảm 27,86% v1 / 27,79% v2, p=0,125) | Không gộp R2/R3 thành mẫu độc lập |
| 25/12 02:40–02:55 | Benchmark 1/2/3 worker (`p3a_*_bench1/2/3`) hoàn tất `exit=0`, `native=PASS (0.0)`, `14/14` bitwise khớp `bench1` và `R2[:20]`. `n=3`: WN `3,245 s/ep` (GPU `93,0%`), FACT `1,429 s/ep` (GPU `91,2%`), wait `4,2%/6,5%`, ETA `6,324 giờ` (`6,342 giờ` gồm warmup ep 1–3) | Đã chọn **`n=3`** làm cấu hình R3 |
| 25/12 02:55–03:11 | `bench4` lần 1 bị ngắt cứng lúc `02:56:56` khi Windows Update tự cài `9PLM9XGG6VKS-OpenAI.Codex` và restart `ChatGPT`/`codex` (warmup RAM `4,507–4,962 GiB`). `bench4` lần 2 bị guard `gate(4)` chặn fail-closed (`3,803–4,191 GiB`, `38/60` mẫu `< 3,95 GiB`, `exit=1`) | Không thử lại `n=4`; lợi ích tối đa `< 0,30 giờ` (~4,8%) |
| 25/12 03:09–03:13 | Launcher `runs/p3_standalone_v2/` vượt `8/8` test an toàn (Python 3.12.10). `p3_full168_r3` chưa tồn tại. Worktree `p3-wsl-e744` sạch, Ubuntu/Docker `Stopped`, AC cắm sạc (99%). Đã lưu [R3_BENCHMARK_RESULTS.md](R3_BENCHMARK_RESULTS.md) | **Điểm chặn:** RAM trống hiện `5,005–5,539 GiB` trước WSL (~`3,8–4,2 GiB` sau WSL), thiếu `~1,8–2,2 GiB` so với ngưỡng `6,0 GiB`. Chờ chủ sở hữu giải phóng RAM và tạm dừng Windows Update trước khi chạy Block 0 |

---

## Lịch sử đến 02:32 · chỉ để truy nguyên

# Trạng thái hiện hành · 25/12/2026 02:32 UTC+7

**R2 đã đối chiếu CPU. R3 chưa chạy và chưa được duyệt. Không mở RUN_P3_FULL168_R3.cmd hiện tại.** Các hướng dẫn chạy ở phần lịch sử đã được thay bằng [bàn giao mới](HANDOFF.md), [kế hoạch tối ưu](R3_OPTIMIZATION_PLAN.md) và [hướng dẫn vận hành](R3_EXECUTION_GUIDE.md). Hạn 26/12/2026.

| Mốc giờ Việt Nam | Trạng thái và bằng chứng | Quyết định tiếp theo |
|---|---|---|
| 24/12 21:04:51 | R2 EXECUTED, FULL_COMPLETED. WN18RR_7320 chính, FACT_822 thăm dò. Commit 898a399, FP64 d64, edge_keyed, 13/37/101, 400 epoch | Bảo toàn R1 và R2 |
| 25/12 02:18–02:20 | Worktree p3-wsl-e744 sạch. Đã xác minh plan và 168/168 NPZ, receipt, 4 commit, 24 lô, 9.600/9.954 dòng dùng được, 67.200 loss. Native lưu PASS, kiểm role và leakage đạt theo phạm vi hồ sơ | 354 dòng dở giữ nguyên. Không tính như mẫu độc lập |
| 02:19–02:23 | Dry-run không mở GPU, Windows chỉ còn 2,231 GiB sau WSL. Một worker mất 15 giờ 22 phút trong lô, 57,96% chờ producer. R2 từng dừng ở 1,488 GiB | Chưa đủ dự trữ 6–8 GiB. Chờ duyệt sửa launcher và benchmark 1/2/3 worker |
| 02:24–02:32 | [R2 v3](runs/p3_full168_r2_analysis_20261225_v3/BAO_CAO_PHAN_TICH_R2_V3.md) và renderer UTF-8 mới, [đối chiếu E3](runs/p3_full168_r2_analysis_20261225_v3/DOI_CHIEU_E3.md). 8/8 test cũ đạt. Replay log khớp, render trùng byte, chặn ghi đè. Kiểm 401 hash đầu vào và 5 đầu ra | VERIFIED phép tính đã nêu. Không chứng nhận cổng khoa học |
| 02:32 | Không có thư mục R3 hoặc benchmark mới. Chưa sửa trainer, launcher hay hệ thống. Không commit hoặc push | Duyệt gói chuẩn bị riêng, rồi xét cấu hình theo ETA, tài nguyên và bitwise. Không tự nối block |

**H1 P3 chưa đủ bằng chứng.** V1 khớp toàn fit cho −0,036135, CI 95% mô tả [−0,042694, −0,029576]. V2 trung bình năm phép khớp cho −0,036148 [−0,042748, −0,029547]. Cả hai p=0,125 theo bốn block. Gộp fixed-G0 v1 giảm 27,86%. Cùng bậc v2 giảm 31,7%, 17,6% và 21,2%. Simpson đổi thứ tự hai đầu 4/4 nhưng giảm đều 0/4. Tách L2 khỏi Δr góc. Chưa chốt cách diễn giải Simpson hoặc quy tắc fold để xuất bản. G2 chưa có chứng cứ đóng, G3 chưa chứng nhận.

---

## Lịch sử đến 02:13 · chỉ để truy nguyên, không thực thi các bước cũ

# Trạng thái dự án ngày 25/12/2026

Cập nhật 25/12/2026 02:04 (UTC+7) · [Hướng dẫn bàn giao](HANDOFF.md)

R3 chưa khởi chạy tại thời điểm ghi. Thư mục `runs\` trong dự án là junction tới ổ C. Bản phân tích R2 v2 đã qua 4/4 kiểm thử theo worker, còn chờ xác nhận lượt tính lại CPU và nghiệm thu chéo.


## R2 đã nghiệm thu kỹ thuật

Đã hoàn thành 4 block, 24 lô, 168/168 checkpoint và biên nhận, 400 epoch. Commit thực nghiệm `898a399`, seed 13/37/101. Kiểm tra phân chia dữ liệu, rò rỉ và đối chiếu native đạt.

Kết quả nằm tại `C:\Users\ducan\evolving-kg-drift-runs\p3_full168_r2`. Báo cáo bàn giao và kiểm toán độc lập được đính kèm thẻ M2-EXT-P3 trong Orca.

## Phân tích khoa học

Kiểm toán độc lập xác nhận số học các bảng ban đầu. WN18RR có mức giảm chênh lệch 27,9% so với ngưỡng 50%, p chính xác 0,125 trên 4 block. Chưa đủ bằng chứng cho H1. FACT chỉ dùng thăm dò.

Bản bổ sung `p3_full168_r2_analysis_20261225_v2` cùng thư mục runs cần kiểm tra lại theo bậc, Simpson, dấu FACT và H3–H5. Chưa nghiệm thu chéo bản v2. G2 chưa xác nhận hoàn tất. Chưa mở production.

## R3 do chủ sở hữu chạy ngoài Orca

1. Mở `C:\Users\ducan\evolving-kg-drift-runs`. Đảm bảo không có phiên huấn luyện trùng, cắm sạc và thoát Orca. Nên có ít nhất 5 GiB RAM trống sau khi mở WSL.
2. Mở `RUN_P3_FULL168_R3.cmd` một lần. Xem tiến độ bằng `CHECK_P3_FULL168_R3.cmd`. Giữ riêng đầu ra `p3_full168_r3` và giữ nguyên R2.
3. Khi mở lại Orca, kiểm tra tiến trình và log trước khi chạy thêm. Xác minh 168 ID, hash, seed, parity và leakage, đối chiếu từng ID với R2. Không tính lượt tái lập thành mẫu độc lập. Tiếp tục nghiệm thu bản phân tích v2.

Cập nhật 02:13 ngày 25/12/2026. Worker CPU đã kết thúc, Ubuntu đã dừng. Bảng v2 đã lưu, 4/4 kiểm thử đạt. [Báo cáo v2](runs/p3_full168_r2_analysis_20261225_v2/BAO_CAO_PHAN_TICH_R2_V2.md) còn lỗi mã hóa tiếng Việt trong nội dung và thiếu khoảng tin cậy, giá trị p của H1. Khi mở lại Orca, kiểm tra R3 trước, sau đó sửa trình tạo báo cáo và nghiệm thu chéo v2. Giữ nguyên 168 checkpoint R2.
