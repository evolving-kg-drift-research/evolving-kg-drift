# Tiến độ pipeline

## 25/12/2026 · SED⁺-QR hai phân bố · Dev độc lập

[Quyết định 014](../amendments/AMEND-2026-014.yaml) · [Kết quả M0–M3](../reports/sedqr_dev128_20261225_v1/README.md) · [Bảng chi tiết 648 dòng](../reports/sedqr_dev128_20261225_v1/ket-qua.html)

- **IMPLEMENTED / TESTED** tại `19d22e7` và `07a3475`. Ruff sạch, 45 kiểm thử liên quan đạt. **EXECUTED** 128 khối mới, 8.448 lượt huấn luyện, 3 seed. **VERIFIED trong phạm vi artifact** gồm 388 tệp theo manifest, 9.216 dòng đếm, 648 ước lượng, 90 chênh lệch ghép cặp. Huấn luyện có Git sạch, manifest chấm ghi dirty vì có CSV mới.
- M3 qua tiêu chí chính nối lại cạnh cho bậc 0–2 và toàn bộ trong 8/8 tổ hợp. Trên toàn bộ, chênh lệch M3 trừ M2 là −45,08 điểm phần trăm FPR và −0,51 điểm độ nhạy. M3 trượt hiệu chuẩn tăng trưởng 2–9%. Độ nhạy bậc 2 khi đổi đuôi 50% là 52,70% [43,74–61,58]. Không chứng nhận G3, không chuyển giai đoạn hay thay đổi W7/W8.

## 25/12/2026 · 20:02 UTC+7 · W7 PASS, W8 kết thúc, G3 FAIL

[Nghiệm thu và hash](../reports/W8-LOCKED-S418-20261225.md) · [W7](../data/manifests/w7_freeze.yaml) · [Log W8](../outputs/w8_locked_s418_20261225/w8_access_log.jsonl) · [Manifest W8](../outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json)

- **IMPLEMENTED / TESTED** tại `49dc9f6`. Tách kiểm thử ST-04 theo phê duyệt của chủ dự án, giữ nguyên ứng viên lịch sử bị chặn. Kiểm thử W7 và W8 khóa query cap 5 tách khỏi Parquet Dev cap 1. Ruff đạt, pytest 1.421 test và 12 subtest đạt, 0 bỏ qua trong cả ba lượt đầy đủ cuối.
- **W7 PASS**. Giữ lần Dev ở `1aec025` ghi nhận junction `runs` trong WSL. Lần `_v2` ở `49dc9f6` sạch, hai Parquet trùng từng byte với lần đầu. Đã kiểm W1 và W7 nghiêm ngặt, gắn hai tag local `v0.1-source-lock` và `protocol-v1-frozen` tại `3fed57b`. Không push.
- **W8 EXECUTED / VERIFIED trong phạm vi artifact**. Từ 18:57 đến 20:02, một sự kiện truy cập, 21.787 dòng drift và 65.844 dòng QA khớp khóa. Tính lại SED+ và 5 phép kiểm thống kê khớp. G2 mô tả, M3 có 507 RETAIN. G3 trượt độ nhạy T06/T10 (27,42% và 29,58%). H1 chưa đủ bằng chứng. Không tự cấp chứng nhận G4/G5 hoặc chạy lại W8.

## 25/12/2026 · M2-EXT-P3 (R2 & R3 hoàn tất 168/168 trùng bit), G2-R2 đóng sổ, ký AMEND-2026-013 & tạm dừng sạch trước W7 dry-run

[Báo cáo tái lập R2–R3](../R3_REPRODUCIBILITY_REPORT.md) · [Benchmark Stage A](../R3_BENCHMARK_RESULTS.md) · [Gói kiểm toán R3 chính thức](../runs/p3_full168_r3_audit_20261225/manifest.json) · [Kiểm toán sau R3 (PROD-001..009 & tồn đọng)](audit/POST_R3_SCIENTIFIC_AND_ENV_AUDIT_20261225.md)

- **P3 R2 & R3 (`EXECUTED` / `VERIFIED` phạm vi tái lập kỹ thuật, không phải chứng nhận G2/G3/Production):** R2 (`168/168`, `15,365 giờ` trong lô) và R3 với `n=3` worker qua launcher `runs/p3_standalone_v2/` (`8/8` test OK; `6,110 giờ` trong lô — **`2,515×`** R2, `6,402 giờ` tổng — **`3,25×`** R2, `0` lỗi `stderr`, `0` dòng dở) đều hoàn tất `FULL_COMPLETED`. Gói kiểm toán chính thức `runs/p3_full168_r3_audit_20261225/` (`50` đầu vào / `3` đầu ra, `manifest.json` SHA-256 `5d9af1827b7dd2952190ef59aa34a18e99c829d779d9fa38ee224fe9915e08d9`) xác nhận `168/168` receipt/commit/native (`0.0`)/roles/leakage PASS; **`E`, `R`, `loss_history`, `final_loss`, `schedule_sha256`, `binding_sha256` trùng bit tuyệt đối `168/168` (`max_abs=0.0`, `diffs=0`)**; 28/29 `.npy` trong `.npz` trùng CRC32 (chỉ khác `created_at_utc.npy`). Đại lượng hạ nguồn tái tính khớp R2 v3 (`max_diff = 3,383e-13`). H1 trên WN18RR vẫn chưa đủ bằng chứng (`−0,036135` v1 / `−0,036148` v2, giảm gộp `27,86%` / `27,79%`, `p=0,125`). **R2 và R3 dùng cùng seed `13/37/101`, không được gộp thành 8 block độc lập.**
- **Benchmark Stage A:** `n=1/2/3` PASS bitwise `14/14` và `native=0.0`; `n=4` dừng lần 1 do Windows Update tự cài `9PLM9XGG6VKS-OpenAI.Codex` (`02:56:56`), lần 2 bị `gate(4)` chặn (`3,803–4,191 GiB < 3,95 GiB`). 5 launcher cũ ở gốc `runs/` đã dán nhãn `runs/DEPRECATED_DO_NOT_USE.md`.
- **Giai đoạn A.3, vá `PROD-001`–`PROD-009` & Gate 3 benchmark (25/12 13:42 UTC+7):** Đã vá trọn vẹn `PROD-001`–`PROD-009` trong `src/experiments/prod_m2_m3_m4.py` và `scripts/run_w8_locked.py` (`TESTED`: `ruff check src scripts tests` PASS; `pytest` thật trên WSL2 Python `3.11.18` với `pandas 2.3.3`/`pyarrow 23.0.0` đạt **`33 passed, 12 subtests passed in 27.01s`**). Benchmark Gate 3 trên WSL2 (chỉ đọc `s418`/`s412`, `42.464.400` triple-epochs gồm `T06`/`T10` positive control): training `workers=3` `0,363 h` (`workers=1`: `0,765 h`, `rss_child=146,2 MiB`), alignment/scores `~0,053 h`, **`_entity_scores_qn` `0,390 h`**, M3 `< 0,002 h`, M4 (`65.844` truy vấn, cận trên `T09->T10`) `0,399 h`, TWFE+WCB `9999` `15,1 s` → tổng bảo thủ **`~1,211 h` (`~73 ph`, `workers=3`)** / `~1,613 h` (`workers=1`), **PASS** cả mốc `00:00 26/12` (ngân sách `~8,3 h`) lẫn `12:00 26/12` (ngân sách `~20,3 h`).
- **Ký `AMEND-2026-013`, cấp chứng chỉ G2 mô tả & tạm dừng sạch (25/12 14:04–14:12 UTC+7):** Chủ dự án đã duyệt (`amend_2026_013_post_scope_c_w8_approval_20261225`, `AMEND-2026-013.yaml` `status: APPROVED`, `amend_sha256=3e2dd5fd...4050`). **`G2-R2` đóng sổ `54/54` (`OPEN=0`) lúc `13:32`** (`outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/`, `24 AGREED + 30 ADJUDICATED`, `88/88 DECIDED`) và đã cấp [m1_s418_descriptive_g2_cert.json](../outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/m1_s418_descriptive_g2_cert.json) → **`PASS_WITH_DESCRIPTIVE_G2`, `scientific_certified=False`, `blockers=0`**. Đã dọn sạch & commit local 6 lô (`f9723cb`, `8a18cf9`, `b4815cd`, `32cfd90`, `42b9389`, `a150963`; chưa push; loại `.cache/` và `~5,13 GB` file raw `.npz`; đã resolve `configs/{kge,statistics,protocol_v1}.yaml` sang `v1.0-frozen`, `wcb: {seed: 101, draws: 9999}`). **Điểm dừng sạch để tắt máy:** đã hủy `task-531` (W7 `dev_dryrun`, mới chạy `~3 ph`, `outputs/m2_m3_m4_s418_w7_dryrun_20261225` rỗng `0` tệp, không còn tiến trình Python dự án trong WSL2). Chưa tạo tag W1/W7, chưa chạm `data/locked_test/`, chưa chạy W8. *Công khai giữ nguyên:* `PX_01 = project_owner` (`independent_from_r1_owner_v1=false`), `ab_sent_at`/`cdef_sent_at = UNKNOWN_NOT_RECALLED`, 2 chênh lệch ngày URL GenK (`CASE_074`, `CASE_081`), `s412_dirty_state=true` (`RETAIN/ABSTAIN`), `P35B-NUM-01` `reps_changed=1`, và `scope_c.pdf`/`Scope_C.pptx`/`report_c_detailed.html` còn ở mốc `22/12` / `20/12`.

## 22/12/2026 · P6 · Tổng hợp Scope C (tích hợp E3, vá P5-01/02, PDF, slide, demo)

[Báo cáo C](../reports/REPORT_C.md) · [PDF 16 trang](../reports/scope_c/scope_c.pdf) · [Slide 14 trang](../reports/defense/Scope_C.pptx) · [26 câu phản biện](../reports/defense/QA.md) · [Demo chỉ đọc](../reports/defense/DEMO.md) · [Manifest bàn giao](../reports/p6/submission_manifest.json)

- **E3 & chẩn đoán hậu nghiệm:** Đã tích hợp đầy đủ kết quả E3 (`864/864` mô hình, `48` checkpoint, `57` ô chính = **48 PASS / 4 CLEAR_FAIL / 5 INCONCLUSIVE**; WN18RR `16/0/3`, FACT S1 `19/0/0`, RELATION S1 `13/4/2`). Đã đưa phân tích hậu nghiệm (RELATION `δ` tăng mạnh hơn `Q95` nền; Gram quan hệ; nghịch lý Simpson `d = u` vs `d > u` 16/16 ở WN18RR) vào chương riêng và nêu rõ **không suy luận nhân quả**.
- **P5-01 (MEDIUM — Đã vá & kiểm thử):** Đã tách việc sinh bảng khỏi kiểm tra tham chiếu trong [reports/scope_c/check.py](../reports/scope_c/check.py) (mặc định chỉ đọc, lỗi `FileNotFoundError` nếu thiếu tệp, chỉ tạo khi truyền `--write-references`). Đã thêm kiểm thử hồi quy [tests/test_scope_c_check_refs.py](../tests/test_scope_c_check_refs.py) (`4 passed`).
- **P5-02 (LOW — Đã bổ sung):** Đã bổ sung định nghĩa tường minh về đơn vị mẫu nền A1 (`295` trung vị ID tại T01) / B1 (`1.770` giá trị phụ thuộc của `295` ID tại T01) và đối tượng so sánh AUROC vào cả `REPORT_C.md` và `scope_c.tex`/`scope_c.pdf`.
- **Cấu trúc báo cáo 10 chương + phụ lục:** Sắp xếp lại `REPORT_C.md` và `scope_c.tex` theo 10 chương (Giới thiệu, Nghiên cứu liên quan, Dữ liệu, Phương pháp, RQ1, RQ2, Phân tích cơ chế, Độ giá trị bên ngoài, Nguy cơ hợp lệ, Kết luận); chuyển benchmark CUDA/VRAM sang Phụ lục A và ma trận mô phỏng sang Phụ lục B. Biên dịch `scope_c.pdf` 16 trang bằng XeLaTeX (0 lỗi).
- **Đối chiếu & giới hạn:** Đã xác minh lại `242/242` SHA-256 của E3, `6/6` của chẩn đoán, `0` sai lệch trong `scripts/verify_p6_consistency.py`, và chạy `python -I -B reports/p6/demo.py --self-test` PASS. Giữ nguyên **D6–D10** (SHA-256 trước/sau trùng khớp). Không huấn luyện KG mới, không mở `T07` hay `data/locked_test/`. **G2 vẫn chặn** (`SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION`, chờ 54 đơn vị chấm kép). **G3 chưa được chứng nhận.** P3.5c chưa bắt đầu (tùy chọn).

## 22/12/2026 · E3 hoàn tất lúc 05:01 giờ Việt Nam

[Báo cáo 57 ô](../reports/M2-EXT-E3-20261222.md) · [Trạng thái](../outputs/ext_20261221_v1/e3_status.json) · [Kết quả](../outputs/ext_20261221_v1/analysis_e3/summary.json) · [Tái tính từ checkpoint](../outputs/ext_20261221_v1/audit_e3_replay.json)

**EXECUTED** trên RTX 2050. Đã tiếp tục đúng 60 mô hình RELATION và hoàn tất 864/864 mô hình. **VERIFIED** trong phạm vi 48 checkpoint, 10.800 fold, 960 dòng đối chiếu và 57 quyết định. Đã sao chép và kiểm tra bản đầy đủ trong kho. Mốc tạm dừng 804 mô hình bên dưới chỉ còn giá trị lịch sử.

| Bộ | Đạt | Trượt rõ | Chưa kết luận | Kết quả |
|---|---:|---:|---:|---|
| WN18RR | 16 | 0 | 3 | Chưa kết luận về độ nhạy gộp khi tăng trưởng ngẫu nhiên và hai AUROC bậc thấp |
| LKGE FACT S1 | 19 | 0 | 0 | Đạt 19 ô chính. Tỷ lệ báo xa khác quan hệ vượt 9% theo ước lượng điểm, chưa có CI hợp lệ |
| LKGE RELATION S1 | 13 | 4 | 2 | Trượt hiệu chuẩn ở bậc 3–5 và ≥6 trong cả hai họ tăng trưởng |

Thứ tự nhiễu giảm theo bậc xuất hiện ở 16/16 khối FACT, 16/16 RELATION và 0/16 WN18RR. Không quy kết khác biệt cho riêng số quan hệ. Giữ D6–D10, không mở E4, không chứng nhận G3. G2 vẫn chờ chấm kép và phân xử.

## 22/12/2026 · Tổng hợp Scope C và điểm dừng E3

**Ưu tiên hiện tại là hoàn tất G2.** [Scope C](SCOPE_C.md) tập trung vào M1 và M2. E3 là đối chứng Dev độc lập. Tỷ lệ 93,06% dưới đây chỉ tính số mô hình E3 đã lưu.

| Hạng mục | Bằng chứng và trạng thái |
|---|---|
| M1 · 4.18 và G1 | [Parity](../outputs/m1_s418_production_20261214/parity_report.json) PASS với 4.686 nút và 27.409 cạnh. [Chứng nhận G1](../outputs/m1_certifications/m1_s418_production_20261214/02d9e00f2d73f8f05e4dbdfd37bdd0d291a315887f477a2272898280cc565f41/G1/g1_prod_v1/certificate.json) PASS trên 10.783 mục. |
| M1 · G2 | Đã có điểm của một người chấm. [Gói R2](audit/G2-R2-20261218/REPORT.md) gồm 54 đơn vị. Chưa có bài nộp R2 trong kho. Còn chấm độc lập, đo đồng thuận, phân xử và khóa phụ lục ngưỡng. |
| M2 · RQ1 | [Báo cáo C](../reports/REPORT_C.md) ghi nhận cùng thứ tự nhiễu theo bậc ở 48/48 khối Dev. Dịch chuyển trung bình nhóm bậc 0–2 gấp 3,19–3,96 lần nhóm ≥6. |
| M2 · RQ2 | A1 trượt hiệu chuẩn và độ nhạy. [B1](../reports/M2-P2-B1-20261220.md) vẫn CLEAR_FAIL, 7/36 ô trượt hiệu chuẩn. [Kiểm toán P5](audit/M2-P5-20261220/REPORT.md) tái tính từ vector đã lưu. Panel chưa đánh giá, G3 chưa được chứng nhận. |
| Thử nghiệm bổ sung | ROLE48 dừng theo D10. HIER48 và [P3.5b](../reports/P35B-MULTIPAIR-20261221.md) là mô phỏng. P35B-NUM-01 còn mở ở kiểm tra CPU mở rộng. Giữ nguyên công thức và D6–D10. |
| Báo cáo và bảo vệ | Đã có [PDF](../reports/scope_c/scope_c.pdf), [slide](../reports/defense/Scope_C.pptx), [18 câu phản biện](../reports/defense/QA.md) và [demo](../reports/defense/DEMO.md). Cần cập nhật sau G2 và khi có kết quả E3. |

### Đối chứng ngoài với tăng trưởng 10%

[E0–E2](../reports/M2-EXT-E0-E2-20261221.md) hoàn tất, [phiếu E2](../outputs/ext_20261221_v1/e2/e2_review.json) ghi `ready=true`. E3 tạm dừng theo yêu cầu lúc 22:50 ngày 21/12, giờ Việt Nam. Kiểm tra lại ngày 22/12 xác nhận SHA-256 khớp cho 45 cặp tệp dữ liệu và siêu dữ liệu theo biên nhận.

| Bộ dữ liệu | Mô hình đã lưu | Checkpoint |
|---|---:|---:|
| WN18RR | 288/288 | 16/16 |
| LKGE FACT S1 | 288/288 | 16/16 |
| LKGE RELATION S1 | 228/288 | 13/16 |
| **Tổng E3** | **804/864** | **45/48** |

**Điểm tiếp tục.** Trên máy RTX 2050, dùng thư mục hiện có `%USERPROFILE%/evolving-kg-drift-e3/2dbe01e3ab19/e3` và đối chiếu [đăng ký gốc](../outputs/ext_20261221_v1/e3/registration.json). Bản trong kho chỉ có 24 checkpoint. Lệnh khởi tạo lần tiếp tục đầu tiên tạo thư mục mới nên không dùng lại nguyên lệnh đó. [Nhật ký](../outputs/ext_20261221_v1/e3.resume.stdout.log) ghi lô cuối hoàn tất là `RELATION-12_base-0`. Khi được yêu cầu tiếp tục, chạy lại `12_growth` rồi `14_base` và `14_growth`. Còn 60 mô hình, kiểm tra manifest và chấm 57 ô. Chưa có kết luận đối chứng E3.

M3/M4 và QA tiếp tục hoãn. Chưa mở G3–G5, W7/W8 hoặc tập khóa.

## 21/12/2026 · P3.5b · Nhiều cặp đánh giá khi drift và xung cùng xuất hiện

[Báo cáo](../reports/P35B-MULTIPAIR-20261221.md) · [Thiết kế](../research_notes/M2-P35B-20261221/design.md) · [Đăng ký](../reports/figures_c/p35b_20261221/registration.json) · [Chênh lệch](../reports/figures_c/p35b_20261221/analysis/contrasts.csv) · [Manifest](../reports/figures_c/p35b_20261221/analysis/manifest.json) · [Kiểm tra CPU mở rộng](../reports/figures_c/p35b_20261221/extended_cpu/receipt.json)

**Kết quả.** Trên hỗn hợp 81 cấu hình, khi học riêng theo số cặp và cơ chế xung, AUROC tăng qua cả bốn mức K ở cả hai cỡ nhóm. Với 23 ID bậc cao, K = 1, 2, 3, 6 lần lượt đạt 0,7839–0,7900, 0,7950–0,8113, 0,8102–0,8281 và 0,8395–0,8553. Tăng từ 3 lên 6 cặp thêm 0,0272–0,0294 AUROC. Ở 6 cặp, TPR 57,00–60,46% tại FPR 4,90–5,27%. Mang nguyên mô hình và ngưỡng từ xung cung nhị phân sang Gaussian trơn khiến FPR lên 42,77%. Các cặp độc lập có điều kiện trên nền, hiệu chuẩn và drift chung.

**Kiểm chứng.** Đăng ký lúc 12:52:37 UTC+7, bắt đầu lúc 12:53:00. `TESTED` và `EXECUTED` trên RTX 2050 FP64, 256 lần lặp, 232,41 giây sinh đặc trưng và 72,03 giây phân tích. `VERIFIED` trong phạm vi mô phỏng đã đăng ký với 41/41 đầu vào, 27/27 tệp đầu ra, 256 khối × 6 cặp tái tạo CPU, 160 dòng kết quả và 220 chênh lệch. Mẫu RBF đăng ký đạt dung sai 10⁻⁸. **P35B-NUM-01** còn mở ở kiểm tra mở rộng 64 mô hình. Có 473/15.728.640 điểm vượt dung sai, tối đa 2,09 × 10⁻⁸. Không cờ nào đổi, sai khác AUROC trung bình tối đa 5,30 × 10⁻⁸. Giữ D6–D10, không huấn luyện KG, không mở T07 hay tập khóa. G3 chưa được chứng nhận. Dừng ở P3.5b, ưu tiên [chấm kép và phân xử G2](audit/G2-R2-20261218/REPORT.md).

## 21/12/2026 · P3.5a-R hoàn tất · Độ bền khi đổi cơ chế xung

[Báo cáo](../reports/P35AR-ROBUSTNESS-20261221.md) · [Thiết kế](../research_notes/M2-P35AR-20261221/design.md) · [Đăng ký](../reports/figures_c/p35ar_20261221/registration.json) · [Kết quả](../reports/figures_c/p35ar_20261221/analysis/metrics.csv) · [Manifest](../reports/figures_c/p35ar_20261221/analysis/manifest.json)

**Kết quả.** F17_nocorr + RBF khớp từ dữ liệu train P3.5a tái hiện AUROC 0,9998 ở điểm mốc 23 ID bậc cao, drift đồng đều 40%, Δ = 0,40. Khi trộn 81 cấu hình, xung Gaussian trơn làm FPR của ngưỡng cũ tăng từ 5,01% lên 56,44%. Nếu drift đi cùng xung, AUROC nguồn chỉ còn 0,4662–0,6032 trên bốn miền ở 23 ID. Khớp lại bộ phân loại trên từng miền đưa AUROC lên 0,7835–0,7891. Với Gaussian trơn, TPR sau khớp lại là 44,31% tại FPR 5,08%. Đây là phân loại cấp khối trên mô phỏng, chưa đủ căn cứ chuyển sang KG.

**Kiểm chứng.** Đăng ký lúc 12:32:38 UTC+7, bắt đầu lúc 12:33:03. `EXECUTED` trên RTX 2050 FP64 trong 95,98 giây cho bước sinh và trích đặc trưng, phân tích NumPy trên CPU 268,65 giây. 256 lần lặp, 128 học và 128 test mới, cỡ 13 và 23 lồng nhau. `VERIFIED` trên mô phỏng với 44/44 đầu vào, 27/27 tệp đầu ra, 256 khối tái tạo CPU, 288 dòng kết quả và 416 dòng chênh lệch. Không đổi D6–D10, không huấn luyện KG, không mở T07 hay tập khóa. G3 chưa được chứng nhận. Dừng tại P3.5a-R, ưu tiên [chấm kép và phân xử G2](audit/G2-R2-20261218/REPORT.md).

## 21/12/2026 · P3.5a hoàn tất trên RTX 2050 · Nhận diện đa đặc trưng trên một cặp đánh giá

[Báo cáo P3.5a](../reports/P35A-IDENTIFIABILITY-20261221.md) · [Thiết kế](../research_notes/M2-P35A-20261221/design.md) · [Đăng ký](../reports/figures_c/p35a_20261221/registration.json) · [Manifest](../reports/figures_c/p35a_20261221/analysis/manifest.json). `EXECUTED` trong **`976,07s`** (VRAM đỉnh `1.042,07 MB`, `126/123 regs`, `33,3% occ`, `cal = 0,618s`, `amp = 0,852s`) và phân tích FP64 song song (`1.701,43s`, `GpuRbfSession` khớp CPU `5,35e-12`). `VERIFIED` trong phạm vi mô phỏng tổng hợp: `44/44` SHA-256 raw chunk, `16/16` khối × `82` cấu hình × `18` đặc trưng (`max_f0 = 1,24e-14`, `max_fa = 2,13e-14`), khớp byte `.tobytes()` GPU–GPU, `16/16` tái mô phỏng gốc và **`98.304`** quyết định Wilson 95%. Tại `local uniform Δ = 0,40, 40%, 23 hub`: `F6_p34b` (`BestSingle` = `z_hub_minus_low` **`0,7119`**) nâng lên **`0,9376`** với `RBF_Kernel`; **`F17_nocorr`** (đặc trưng hình dạng, bỏ `corr_z_logsd`) đạt **`0,9947`** (`z_kurt_excess`, `raw = 0,0053`) và **`0,9998`** (`RBF_Kernel`, `TPR@5%FPR = 1,000`). `corr_z_logsd` chỉ đạt `0,5394`, không phải nguyên nhân chính. `Pooled_Unknown` (`F17_nocorr`): `0,9931–0,9964` (`local`), `0,9941–0,9977` (`interaction`); `Leave_Pattern_Out`: `0,9463–0,9949`. Lưu ý thận trọng: kurtosis cao xuất phát từ xung gai Bernoulli thưa (`p_marg = 0,03`) trong DGP tổng hợp, chưa khẳng định khả năng tách trên KG thật. Giữ nguyên D6–D10, **0** huấn luyện KG mới, không mở `T07` hay tập khóa, chưa chứng nhận G3; ưu tiên chấm kép/phân xử G2.

## 21/12/2026 · P3.4b (Phương án C — 256 reps full) hoàn tất trên RTX 2050

[Báo cáo P3.4b](../reports/P34B-ROLE48-20261220.md) · [Thiết kế](../research_notes/M2-P34B-20261220/design.md) · [Đăng ký](../reports/figures_c/p34b_20261220/registration.json) · [Manifest](../reports/figures_c/p34b_20261220/analysis/manifest.json). `EXECUTED` trong **`968,36s`** (~16,1 phút, VRAM đỉnh `1.054,66 MB`, `cal = 0,297s`, `amp = 0,477s` tại `batch = 32`). `VERIFIED` trong phạm vi mô phỏng: `86/86` SHA-256 raw chunk, `16/16` khối × `82` cấu hình khớp CPU (`max_ds = 0,00e+00`, `max_bf = 7,33e-15`), **khớp byte `.tobytes()` GPU–GPU** và **`294.912`** quyết định Wilson 95%. **`EB_adaptive = min(Q50, Q25 + 0,6745)`** giảm mạnh tự triệt tiêu so với `EB_med` ở `uniform Δ = 0,40` vùng `50%–75%` (`+6,90` đến `+25,93 pp`), giữ MSE hub thấp nhất khi có xung (`local: 3,15`, `interaction: 1,36`, `global: 5,30`), và ít lan sai nhất khi bậc thấp drift. Giới hạn âm: khi **không có xung (`none`)**, cả 4 phương pháp định tâm đều trượt dưới ở hub (`9–238/256` vs `1/256` của `EB_smyth`/`EB_group`), và thua `EB_smyth` ở biên độ nhỏ `Δ = 0,10` cũng như drift lan cực rộng `75%`. Biên giới nhận diện xung cục bộ–drift cắt ngang `0,50` tại `35%–45%`. Giữ nguyên D6–D10, **0** huấn luyện KG mới, không mở `T07` hay tập khóa, chưa chứng nhận G3.

## 21/12/2026 · P3.4a tối ưu CUDA FP64 trên RTX 2050 hoàn tất (`2,41×` speedup, khớp từng bit)

[Báo cáo P3.4a](../reports/P34A-CUDA-OPT-RTX2050-20261220.md) · [CUDA](../research_notes/M2-P34A-20261220/p34a.cu) · [Manifest](../reports/figures_c/p34a_20261220/manifest.json). Thay `compute_auroc_loc_par` $O(N^2)$ bằng Mann–Whitney tổng hạng song song (`ranksum_auroc`) và áp `__launch_bounds__(256, 2)` hạ thanh ghi từ `152` xuống `128 regs/thread` (nâng SM occupancy từ `16,7%` lên `33,3%`). **`V2_ranksum_regcap`** tăng tốc **`2,410×` trên T02** (`1.791,40 → 743,19 ms`, `4.134 blk/s`) và **`1,923×` trên T01** (`767,59 → 399,08 ms`, `7.698 blk/s`), nhanh hơn `V3_split3` (`2,351×` / `1,881×`). `6/6` kiểm thử hòa, **`EXACT_BIT_MATCH`** với `V0_p33` trên toàn bộ `3.072` khối (cả `T01` và `T02`) và giữa mọi batch `8/16/32/64`, `12/12` khối khớp CPU NumPy. Khuyến nghị dùng `V2_ranksum_regcap` tại `batch = 32` cho P3.4b. Giữ nguyên D6–D10, **0** huấn luyện KG mới, không mở `T07` hay tập khóa, chưa chứng nhận G3.

## 20/12/2026 · Benchmark hiệu năng GPU RTX 2050 cho P3.3 hoàn tất

[Báo cáo benchmark](../reports/GPUBENCH-P33-RTX2050-20261220.md) · [Dữ liệu JSON](../reports/figures_c/gpubench_p33_20261220/results.json) · [Manifest](../reports/figures_c/gpubench_p33_20261220/manifest.json). GPU đã bão hòa **100%** compute (`MEM = 1,0%`, `11,25–12,17 W`); tăng batch từ `8` lên `32/64` chỉ tăng thông lượng `0,9%–1,8%` trong khi `batch = 64` ở T02 bị cảnh vệ TDR chặn (`~1.713 ms`). **`batch = 16`** là tối ưu Pareto (`430,2 ms`/launch, `91,73 MB` buffer trực tiếp). Điểm nghẽn chính: **`55,0%`** thời gian nằm ở `compute_auroc_loc_par` bậc $O(N^2)$ và **`152` regs/thread** (`80 B` local frame) khóa SM occupancy ở `1 block/SM (16,67%)`. Khớp từng bit giữa mọi batch và `12/12` khối đối chiếu CPU. Giữ nguyên D6–D10, **0** huấn luyện KG mới, chưa chứng nhận G3.

## 20/12/2026 · P3.3 hoàn tất trên RTX 2050 · Xác lập biên giới nhận diện xung–drift

[Báo cáo P3.3](../reports/P33-ROLE48-20261220.md) · [Thiết kế](../research_notes/M2-P33-20261220/design.md) · [Đăng ký](../reports/figures_c/p33_20261220/registration.json) · [Manifest](../reports/figures_c/p33_20261220/analysis/manifest.json). `EXECUTED` trong `435,85s` (VRAM đỉnh `924,63 MB`, `0,502s`/launch sau song song hóa AUROC). `VERIFIED` trong phạm vi mô phỏng: `72/72` khối đối chiếu CPU/GPU (`reference.py`), `36/36` khối tái mô phỏng gốc và `221.184` quyết định Wilson 95% (`verify.py`). Từ một cặp đánh giá duy nhất, xung `global` tách hoàn toàn khỏi drift (`AUROC = 1,000`), xung `local`/`interaction` tách tốt khỏi `null` (`0,986–0,988`), drift thưa `10%` (`0,880–0,885`) và `drift_hub_only` (`0,986–0,988`), nhưng mất khả năng phân biệt ở vùng `25%–50%` (`0,582–0,691` rồi đảo chiều `0,192–0,326`). `EB_med` tăng số ô đạt D6 từ `8,74–11,75` lên `17,16–17,96 / 24`, giữ `0/128` trượt rõ, giảm `21,2%–56,2%` MSE hub và tăng độ nhạy drift thưa `10%` (`+3,86` đến `+5,96 pp`), đổi lại giảm `10,1–13,1 pp` độ nhạy ở drift lan rộng `50%`. `EB_bmed` tự triệt tiêu mạnh ở `d50`/`dhub` (`37,4%–44,8%`). Giữ nguyên D6–D10, **0** huấn luyện KG mới, không mở `T07` hay tập khóa, chưa chứng nhận G3.

## 20/12/2026 · P3.2 hoàn tất trên RTX 2050 · Dừng biến thể giảm trọng số

[Báo cáo P3.2](../reports/P32-ROLE48-20261220.md) · [Thiết kế](../research_notes/M2-P32-20261220/design.md) · [Đăng ký](../reports/figures_c/p32_20261220/registration.json) · [Manifest](../reports/figures_c/p32_20261220/analysis/manifest.json) · [Bảng kết quả](../reports/figures_c/p32_20261220/analysis/summary.csv)

**Kết quả chính.** Với tần suất xung gốc, `EB_weight` giảm trung bình 0,52–2,20 ô đạt so với `EB_smyth` ở cả sáu tổ hợp cơ chế và cỡ nhóm. Cả hai đều đạt đủ 24 ô 0/128 lần trong từng tổ hợp. Ở 23 ID bậc cao, độ nhạy tại Δ = 0,25 tăng 0,21–4,74 điểm phần trăm nhưng cờ âm tăng 0,15–0,39 điểm phần trăm và MSE theo ID tăng. Khi **ép** xung toàn nhóm ở cả hai phía, tỷ lệ cờ âm bậc cao tăng từ 0,65% lên 85,11%. Với tần suất gốc, hai tỷ lệ tương ứng là 6,38% và 6,53%.

**Kiểm chứng mô phỏng.** Đăng ký lúc 23:17:32 UTC+7, bắt đầu lúc 23:17:48. `EXECUTED` trong 166,26 giây. `VERIFIED` trong phạm vi 23/23 đầu vào, 31/31 tệp kết quả, 240 khối CPU/GPU lấy mẫu và 276.480 quyết định Wilson. Đã kiểm tra thêm toàn bộ 384 khối của lần lặp 0 ở điều kiện ép xung kép toàn nhóm, cỡ 23 ID.

**Điểm dừng.** Không chọn `EB_weight` để chuyển sang KG. Giữ D6–D10, B1 Dev `CLEAR_FAIL`, ROLE48 dừng, G3 chưa được chứng nhận. Không huấn luyện KG mới, không mở T07 hay tập khóa. Scope C ưu tiên [chấm kép và phân xử G2](audit/G2-R2-20261218/REPORT.md). Chưa mở thí nghiệm tiếp theo.

## 20/12/2026 · P3.0c và P3.1c hoàn tất trên GPU RTX 2050 (mô phỏng độc lập)

[Báo cáo P3c](../reports/P3c-ROLE48-20261220.md) · [Thiết kế](../research_notes/M2-P3C-20261220/design.md) · [Đăng ký](../reports/figures_c/p3c_20261220/registration.json) · [Manifest](../reports/figures_c/p3c_20261220_analysis/manifest.json)

**Trạng thái dự án.** [Scope C](SCOPE_C.md) ưu tiên hoàn tất G2. B1 Dev giữ `CLEAR_FAIL` (14/36 ô trong dải, 15 chưa kết luận, 7 trượt rõ). [ROLE48](../reports/ROLE48-independent-review-20261220.md) dừng theo D10 (4/24 đạt, 18 chưa kết luận, 2 trượt rõ). P3c là nghiên cứu tổng hợp riêng. Giữ nguyên [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md), không huấn luyện KG mới, không mở T07 hay tập khóa. G3 chưa được chứng nhận.

**Kiểm chứng.** `EXECUTED` trên CUDA FP64 trong 527,6 giây, VRAM đỉnh 977,1 MB. Manifest ghi 835.584 quyết định ô Wilson 95% và 12 đối chiếu CPU mỗi nghiên cứu. `VERIFIED` ở phạm vi đối chiếu SHA-256 (17/17 đầu vào, 54/54 tệp kết quả) và tổng hợp lại từ 34.816 dòng CSV × 24 ô. Không chạy lại GPU khi cập nhật tiến độ.

**P3.0c · Xung cục bộ chỉ tái hiện một phần ROLE48.** Trong các lần có `T02A ≥ 60`, `graded_magnitude` và `hetero_local` cho trung bình 18,80–18,87 cờ ở khối cao nhất và 66,17–66,29 cờ ở năm khối cao nhất, gần mức 18 và 66 của ROLE48. Tuy nhiên, chỉ 8,69–9,27 khối có cờ so với 15. Trên toàn bộ 2.048 lần mỗi cơ chế, số lần cả T01A và T02B cùng trượt về phía dưới là 19 với `graded_magnitude`, 21 với `hetero_local` và 224 với `global_p02`. Cả tám cơ chế đều có [`full_footprint`](../reports/figures_c/p3c_20261220_analysis/p30c_trials.csv) bằng 0/2.048, cận trên 95% một phía 0,146% **cho từng cơ chế**.

**P3.1c · Không trượt rõ vẫn có thể chưa đủ bằng chứng.** Đếm riêng số lần có ít nhất một ô trượt rõ (`any_fail`) và số lần đạt đủ 24 ô hiệu chuẩn (`all_ok`) trong 256 lần ghép cặp mỗi kịch bản. Hai cỡ nhóm [13 ID](../reports/figures_c/p3c_20261220_analysis/p31c_trials13.csv) và [23 ID](../reports/figures_c/p3c_20261220_analysis/p31c_trials23.csv) lồng nhau.

| Kịch bản | ID bậc cao | `EB_smyth` trượt rõ | `EB_smyth` đạt đủ | `EB_group` trượt rõ | `EB_group` đạt đủ |
|---|---:|---:|---:|---:|---:|
| Phương sai tĩnh nhị phân | 13 | 0 | 0 | 0 | 1 |
| Phương sai tĩnh nhị phân | 23 | 0 | 1 | 0 | 3 |
| Phương sai tĩnh liên tục | 13 | 0 | 0 | 0 | 1 |
| Phương sai tĩnh liên tục | 23 | 0 | 3 | 0 | 5 |
| Phương sai trôi AR(1) | 13 | 1 | 0 | 0 | 0 |
| Phương sai trôi AR(1) | 23 | 0 | 1 | 0 | 3 |
| Mỗi kịch bản có xung | 13 | 0 | 0 | 0 | 0 |
| Xung cục bộ hoặc tương tác ID–xung (mỗi kịch bản) | 23 | 0 | 0 | 0 | 0 |
| Xung toàn nhóm | 23 | 0 | 0 | 1 | 0 |

Ở nhóm 23 ID, MSE theo ID của `EB_smyth` thấp hơn `EB_group` 29,2%–50,4% ở hai kịch bản tĩnh và ba kịch bản có xung. Riêng AR(1), MSE tách đệm **tăng** từ 0,19 lên 0,45 điểm phần trăm bình phương. Trên sáu kịch bản, độ nhạy bậc cao tại Δ = 0,25 tăng 0,45–2,55 điểm phần trăm, AUROC giảm 0,0066–0,0432 và số ô đạt trung bình giảm 0,11–1,19. Tín hiệu cộng tổng hợp chưa kiểm tra khả năng định vị can thiệp trên KG theo D6.

### Ưu tiên tại thời điểm kết thúc P3c (đề xuất mô phỏng đã thực hiện ở P3.2)

1. **Hoàn tất Scope C.** Theo [sổ tay G2](audit/G2-R2-20261218/REPORT.md), hoàn thành chấm độc lập 54 đơn vị, đo đồng thuận trước phân xử, xử lý bất đồng và trình duyệt phụ lục ngưỡng. Trong lúc chờ, xử lý [P5-01 và P5-02](audit/M2-P5-20261220/REPORT.md) về kiểm tra mốc tham chiếu, đơn vị nền và đối tượng AUROC. Giữ kết luận Dev về A1/B1 trong báo cáo C.
2. **Đề xuất mô phỏng riêng, chưa đăng ký hay thực thi.** Với 23 ID, ba phương pháp `EB_orig`, `EB_group` và `EB_smyth` chỉ gắn cờ 0,00%–0,01% khi hiệu chuẩn có xung và đánh giá sạch, nhưng gắn cờ 85,09%–90,44% khi đánh giá có xung. Đề xuất ghép cặp bốn điều kiện có/không xung ở mỗi phía, giữ cùng ID và nhiễu nền. So sánh hai đối chứng `EB_group`, `EB_smyth` với một biến thể giảm trọng số cặp bất thường chỉ từ sáu cặp hiệu chuẩn. Nhãn xung chỉ dùng để phân tích sau chấm. Kiểm tra cả nguy cơ tăng báo giả khi đánh giá có xung và mất độ nhạy với tín hiệu dương đã cài vào mô phỏng.
3. **Điểm dừng.** Khóa trước công thức, seed mới, số lần lặp và cách tính bất định ghép cặp. Báo riêng `all_ok`, `any_fail`, số ô đạt, tỷ lệ gắn cờ trên đối chứng âm, độ nhạy và AUROC theo bậc ở cả hai cỡ nhóm. Nếu chỉ giảm MSE mà hiệu chuẩn còn bất định, giữ trạng thái dừng theo D10. Chưa có căn cứ tăng ngân sách KG hoặc mở lại sàng lọc.

## 20/12/2026 · P3.0b và P3.1b hoàn tất trên mô phỏng độc lập

[Báo cáo P3b](../reports/P3b-ROLE48-20261220.md) ghi nhận các trường hợp khớp hai ô đích và chênh A/B đều dồn 92 cờ vào bốn khối. EB co phương sai ID giảm khoảng 42% sai số bình phương theo ID so với EB nhóm nhưng chưa tăng số ô đạt. Giữ D6–D10, không huấn luyện KG mới.

## 20/12/2026 · P3.0 và P3.1 hoàn tất trên mô phỏng độc lập

[P3.0 và P3.1](../reports/P3-ROLE48-20261220.md) đã kiểm tra 171.264 quyết định theo ô. Với xung phụ thuộc bậc, 5/512 lần trượt đúng hai ô EB như ROLE48 nhưng chưa tái hiện đồng thời hai ô đích trượt và chênh lệch T02 degree A/B ít nhất 84 cờ. Với QR, cố định hiệu ứng ID thay vì sinh mới từng khối làm số lần có ô trượt tăng từ 42 lên 70 trong 96 lần ghép cặp. Chưa đủ căn cứ dự toán cỡ mẫu KG. Giữ nguyên D6–D10, không huấn luyện KG mới.

## 20/12/2026 · P1/P2 HIER48 hoàn tất trên dữ liệu tổng hợp

[HIER48](../reports/HIER48-20261220.md) đã chạy 888 lần lặp, kiểm tra 127.872 quyết định theo ô. Trong 288 lần dùng hồ sơ ROLE48, EB trượt rõ 8 lần và chưa tái hiện đồng thời hai ô trượt bậc cao. Hfull đạt đủ 24 ô trong 95 lần so với H0 cùng ngân sách hiệu chuẩn 94 lần và EB_var chỉ dùng sáu cặp 74 lần. Chưa đủ cơ sở chuyển mô hình sang KG. Không đổi D6–D10, không huấn luyện KG mới.

## 20/12/2026 · QRVAR hoàn tất trên mô phỏng độc lập

[QRVAR](../reports/QRVAR-20261220.md) đã kiểm tra 256 lần lặp, 98.304 khối tổng hợp và 18.432 quyết định theo ô. EB phương sai theo nhóm bậc có 0/256 bộ trượt rõ nhưng chỉ 3/256 bộ đạt đủ 24 ô. QR có 1/256 bộ trượt rõ và 0/256 bộ đạt đủ. Không huấn luyện KG mới, không thay đổi D6–D10, chưa mở lại sàng lọc.

## 20/12/2026 · ROLE48 GPU Fresh hoàn tất

[AMEND-2026-011](../amendments/AMEND-2026-011.yaml) thay lượt CPU bằng lượt GPU độc lập. [Đối chiếu](../reports/ROLE48-independent-review-20261220.md) xác nhận 384 khối GPU, 16.128 lượt huấn luyện và 6.594 mô hình khớp từng bit trên 157 khối CPU đã lưu. EB theo D6 đạt 4 ô, 18 ô chưa kết luận, 2 ô trượt rõ. Dừng theo D10.

## 20/12/2026 · ROLE48 CPU — đăng ký ban đầu, đã dừng

[AMEND-2026-010](../amendments/AMEND-2026-010.yaml) cho phép thử nghiệm âm độc lập Dev T01/T02. [Thiết kế](../research_notes/M2-ROLE48-20261220/design.json) và [đăng ký](../outputs/role48_dev_20261220_v1/registration.json) đã khóa trước khi chạy lúc 08:24:23 UTC+7. SHA-256 đăng ký là `46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c`. 384 khối × 42 lượt học. Chỉ chấm sau manifest hoàn tất. Không đổi D6–D10 hoặc mở tập khóa. [Hướng dẫn](../research_notes/M2-ROLE48-20261220/README.md).

## 20/12/2026 · B2.2 — kiểm tra độ nhạy của đề cương thử nghiệm âm

[Mô phỏng thiết kế](../reports/B2-2-role-power-20261220.md) cho thấy đếm dấu có thể bỏ sót sai lệch chỉ xuất hiện ở một tổ hợp. Với giả định dịch chuyển 0,5 SD và tương quan 0,5, xác suất nhận diện đúng tổ hợp theo quy tắc đòi bằng chứng cả A và B là 22,16% ở 16 khối và 91,31% ở 48 khối. Chưa quyết định cỡ mẫu thực tế, chưa huấn luyện mới hay thay tiêu chí.

## 20/12/2026 · B2.2 — tính lặp lại của chênh lệch theo vị trí

[Kiểm tra hậu nghiệm](../reports/B2-2-role-audit-20261220.md) xác nhận 896 miền ngẫu nhiên khác nhau. A/B cùng hướng 21/24 đối chiếu. Có 831/50.000 hoán vị đạt mức đồng thuận này hoặc cao hơn. Chưa có ô riêng lẻ đủ bằng chứng lặp lại ở cả A và B. Đề cương kiểm tra độc lập chưa thực thi. Không thay đổi ngưỡng hay trạng thái B2.

## 20/12/2026 · B2.2 — nhánh Dev độc lập với Scope C

[Thử nghiệm T01/T02](../reports/B2-2-20261220.md) theo AMEND-2026-009 đã đối chiếu 128 khối và 896 lượt xoay. B2 EB có 3/24 ô đạt, 19 chưa kết luận, 2 trượt rõ. QR có 5/24 đạt và 19 chưa kết luận. Cả ba CSV tái lập từng byte. [Mô phỏng độc lập](../reports/B2-2-simulation-20261220.md) cho thấy thí điểm đúng vai trò có thể giảm sai lệch lặp lại, nhưng không bảo vệ trước dịch chuyển mới. Dừng ở bằng chứng âm trên KG. Không huấn luyện mới, không đổi B1, không mở T07 hoặc tập khóa. G2 và G3 vẫn chưa đóng.

## 20/12/2026 · B2.0–B2.1 — phân tích thăm dò từ B1 Dev

[Báo cáo](../reports/B2-0-1-20261220.md) và [bảng chênh lệch](../reports/figures_c/b20_21/cells.csv) giữ nguyên ngưỡng B1. Đã đối chiếu 192 khối, 220 hồ sơ bậc và 3.080 phân vị. Sáu ô hub trượt có sai lệch ngay trên nền. T02 random A bậc 3–5 giảm từ 3,42% trên nền xuống 0,625% khi đánh giá. Dấu hiệu lệch mẫu chưa lặp lại nhất quán ở B. Đề xuất xem xét hồi quy phân vị có điều chuẩn và kiểm tra vai trò của cặp đánh giá trong thiết kế độc lập. Chưa khớp B2, chưa mở thí nghiệm mới. B1 giữ CLEAR_FAIL, G2 và G3 chưa đóng.

## 20/12/2026 · P5 — phản biện và diễn tập Scope C

[Biên bản kiểm toán](audit/M2-P5-20261220/REPORT.md) đối chiếu 48 khối A1 và 192 khối B1. Tính từ vector lưu sẵn cho 23.040 lần căn chỉnh, 296.576 cờ khớp tuyệt đối và 252 ô tổng hợp B1 khớp cả quyết định. Có hai lưu ý khi dùng bộ kiểm tra P4 và mô tả đơn vị nền. Đã chuẩn bị [11 slide](../reports/defense/Scope_C.pptx), [18 câu phản biện](../reports/defense/QA.md) và [demo chỉ đọc](../reports/defense/DEMO.md). B1 vẫn CLEAR_FAIL, G2 chờ chấm kép, phân xử và phụ lục ngưỡng, G3 chưa được chứng nhận. Không chạy lại huấn luyện hay mở thử nghiệm mới.

## 20/12/2026 · P4 — báo cáo khoa học Scope C trong lúc chờ G2

Đã biên dịch [PDF 12 trang](../reports/scope_c/scope_c.pdf) từ [LaTeX](../reports/scope_c/scope_c.tex), cập nhật [bản Markdown](../reports/REPORT_C.md) và bổ sung sáu nguồn nghiên cứu, phần thảo luận, giới hạn và hướng kiểm tra tiếp theo. [Bộ đối chiếu](../reports/scope_c/check.py) đọc 30 tệp đầu vào, đối chiếu 48 khối A1, 192 khối B1, 36 ô hiệu chuẩn và 66 dòng phát hiện. Đây là kiểm tra báo cáo trên artifact đã lưu, không huấn luyện lại hoặc cấp chứng nhận mới. G2 còn chờ 54 đơn vị và phụ lục ngưỡng. B1 giữ CLEAR_FAIL, G3 chưa được chứng nhận.

## 20/12/2026 · P3 — hoàn thành phân tích RQ1, RQ2 và cập nhật báo cáo C

[Bản thảo](../reports/REPORT_C.md) · [HTML](../reports/report_c_detailed.html) · [Manifest P3](../reports/figures_c/p3/manifest.json). EXECUTED trên thống kê Dev đã lưu. RQ1 có 48/48 khối theo thứ tự nhiễu trung bình bậc 0–2 > 3–5 > ≥6. Chênh lệch ghép cặp thấp trừ hub là 0,1394, 0,2134 và 0,2218 tại T01, T02 và T05. RQ2 giữ nguyên 14 ô trong dải, 15 chưa kết luận và 7 trượt rõ. Đã bổ sung CI t mô tả theo khối, 3 hình PNG/SVG và 4 bảng CSV. Hai lần xuất có 10/10 hash trùng nhau. Không chạy huấn luyện mới, không thay đổi gate, G2 vẫn chờ phân xử.

## 20/12/2026 · P2 — đã tái tính hiệu chuẩn B1 trên Dev, giữ CLEAR_FAIL

[Phân tích P2](../reports/M2-P2-B1-20261220.md) · [Manifest](../outputs/m2_p2_20261220_v1/manifest.json). EXECUTED trên checkpoint Dev, khớp 192 khối, 20.160 fold hợp lệ của nhánh nền và đối chứng, 148.288 cờ và 36 tỷ lệ. Nền gộp che sai lệch theo bậc. Ở T01 degree, hub chiếm 4,39% nhóm nhưng đóng góp 13,49% đuôi trên. T05, hub chiếm 23,76% nhưng chỉ đóng góp 1,35–1,56%. T02 random/A còn có chênh lệch giữa hiệu chuẩn và đánh giá. Chưa tách được nguyên nhân nhân quả. Giữ 7 ô trượt, 15 chưa kết luận, 14 trong dải. Không huấn luyện lại, không mở chặng tiếp, không thay đổi G2/G3.

## 18/12/2026 · P0 — đã chuẩn bị gói chấm độc lập G2 cho R2

Đã kiểm tra đúng 54 đơn vị theo khóa lấy mẫu, gồm A 24, B-only 4, C 6, D 8, E 8 và F 4. [Sổ tay điều phối và phân xử](audit/G2-R2-20261218/REPORT.md) dẫn tới hai ZIP, phiếu đối chiếu F sau khóa, bảng mã nội bộ và sổ bất đồng. Chỉ giao ZIP A/B trước. Chưa gửi gói, chưa nhận nhãn R2, chưa phân xử hoặc khóa phụ lục ngưỡng. G2 vẫn ở trạng thái `SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION`.

## 18/12/2026 · Scope C — ưu tiên phân xử G2, dừng B1 ở sàng lọc Dev

Đối chiếu chỉ đọc tại `c67cf45` theo [Scope C](SCOPE_C.md) và AMEND-2026-008. Bằng chứng mới nhất trong kho đến 16/12. Không chạy lại pipeline hay cấp chứng nhận mới.

| Hạng mục | Bằng chứng hiện có | Giới hạn kết luận |
|---|---|---|
| M1 · 4.18 và G1 | [Parity](../outputs/m1_s418_production_20261214/parity_report.json) PASS, 4.686 nút và 27.409 cạnh. [G1](../outputs/m1_certifications/m1_s418_production_20261214/02d9e00f2d73f8f05e4dbdfd37bdd0d291a315887f477a2272898280cc565f41/G1/g1_prod_v1/certificate.json) PASS, 10.783 mục được đánh giá. | VERIFIED theo hồ sơ của run này. G1 không xác nhận độ đúng và độ phủ của bộ ba. |
| M1 · G2 | [Điểm owner_v1](../outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216/g2_owner_v1_score_report.json) EXECUTED, một người chấm. Pool A có F1 thô 41,84%, F1 có trọng số 43,81%. | Chờ chấm kép và phụ lục ngưỡng. Chưa thể kết luận PASS hay FAIL chính thức. |
| M2 · A1 | [Kết luận Dev](../reports/M2-B5-1-A1-Closure-Dev.md) ghi nhận trượt hiệu chuẩn và độ nhạy. | Dùng đối chứng học lại cùng KG để trả lời RQ1. |
| M2 · B1 | [Sàng lọc Dev](../outputs/b1_dev_screen_20261215_v1/summary.json) EXECUTED, CLEAR_FAIL. [Bản vá M2-B1-001](audit/M2-B1-001-20261216/REPORT.md) IMPLEMENTED / TESTED. | Run cũ chưa VERIFIED toàn bộ. Panel NOT_EVALUATED, G3 chưa được chứng nhận. |

### 1. M1 · Hoàn tất bằng chứng G2

1. **Tách quyết định về ngưỡng khỏi việc chấm.** [Thiết kế chất lượng](audit/m1_acceptance_design_v3/quality.md) vẫn là đề xuất. Điểm owner_v1 đã được xem. Chủ dự án và reviewer cần ghi rõ căn cứ độc lập, mẫu được phép dùng để xác nhận, mẫu số, xử lý NA, độ phủ tối thiểu, ngưỡng và hash của phụ lục. Ghi nhận thời điểm phê duyệt thực tế. Nếu chưa chứng minh được tính độc lập, giữ kết quả mô tả và để G2 chờ quyết định.
2. **Chấm độc lập đúng 54 đơn vị đã chọn** gồm 28 A/B, 6 C, 8 D, 8 E và 4 F. Người thứ hai dùng gói mù, chưa xem nhãn hoặc phân tích lỗi của owner_v1. Lưu bản nộp riêng, đối chiếu ID, hash và số lượng từng pool trước khi ghép. Không thay mẫu khó hoặc ghi đè bản đầu.
3. **Phân xử có thể truy nguyên.** Ghi mức đồng thuận trước phân xử theo trường, số trường đủ điều kiện và NA. Lưu hai nhãn gốc, bằng chứng, lý do, người phân xử và nhãn cuối cho từng bất đồng. Đánh dấu rõ phần chỉ có một người chấm. Nếu còn thiếu quyết định, ghi số mục tồn và dừng chứng nhận.
4. **Chấm lại theo phiên bản.** Bàn giao gold, nhật ký phân xử, hash đầu vào, chính sách và mã chấm. Báo Pool A thô và có trọng số kèm khoảng tin cậy, tách B-only và từng kiểm tra C–F. So sánh với owner_v1 trên cùng mẫu để phân biệt thay đổi do nhãn với thay đổi do pipeline. Chỉ xét gate khi hồ sơ đủ và quy trình được phê duyệt.

#### Ưu tiên truy nguyên sau khi đã khóa nhãn độc lập

Từ `pool_a_primary` trong JSON chấm điểm, so sánh `per_relation` của S412 và T10 trên cùng 80 bài. Đây là số đếm thô theo người chấm đầu tiên.

| Dấu hiệu | Kiểm tra tiếp theo |
|---|---|
| `works_at` chiếm 92/167 FN (55,1%). TP giảm từ 51 xuống 33, chiếm 18/21 TP mất qua phép chiếu. | Đối chiếu từng ID với bằng chứng, điều kiện nhận vào T10 và lý do loại. Tách 74 FN đã có ở S412 khỏi phần mất thêm. |
| `integrated_into` có 0 TP, 22 FN và 3 FP ở cả hai đầu. | Lần ngược từ gold đến span, ứng viên, hướng quan hệ và ánh xạ hai đầu. Số đếm bằng nhau chưa chứng minh các bản ghi giống nhau. |
| `developed_by` chiếm 39/61 FP (63,9%) ở T10. | Kiểm tra cặp thực thể và quan hệ được văn bản khẳng định. Tách lỗi gán quan hệ khỏi lỗi sai một đầu thực thể. |

Ngay cả khi khôi phục đúng 21 TP mất qua phép chiếu và giữ nguyên gold, recall chỉ tăng từ 82/249 lên 103/249 (41,37%). Vẫn còn 146 FN. Vì vậy cần truy nguyên phần thiếu trước phép chiếu. Đây là phép tính giới hạn cho riêng 21 trường hợp, không đề xuất nới bộ lọc. Kiểm tra riêng 7/8 ca phủ định bị loại sai ở Pool E, không ngoại suy tỷ lệ này ra toàn corpus.

### 2. M2 · Trả lời hai câu hỏi nghiên cứu bằng dữ liệu hiện có

**RQ1 — Nhiễu học lại theo bậc.** Từ [CSV A1](../outputs/m2_b51_a1_screening_20261213/neg_control_blocks.csv), lọc `invariant_retrain`, lấy trung bình đều `delta_mean` của 16 khối mỗi ô. Tỷ số giữa trung bình bậc 0–2 và bậc ≥6 lần lượt là 3,19 lần (T01), 3,96 lần (T02) và 3,58 lần (T05). Đây là mô tả sau căn chỉnh. Muốn lượng hóa mức cải thiện do căn chỉnh cần cặp trước/sau trên cùng thực thể, seed và fold. Nếu thiếu cặp, ghi rõ chưa đo được mức cải thiện.

**RQ2 — Hiệu chuẩn khi KG tăng trưởng.** Đếm các khóa `cal/0..2` trong `summary.json` theo nhãn khoảng tin cậy đã có, loại `cal/-1` mô tả gộp. Mỗi hàng có 3 chuyển tiếp × 2 cơ chế × 2 replica.

| Bậc | Trong dải 2–9% | Chưa kết luận | Trượt rõ |
|---|---:|---:|---:|
| 0–2 | 9 | 3 | 0 |
| 3–5 | 4 | 7 | 1 |
| ≥6 | 1 | 5 | 6 |
| Tổng | 14 | 15 | 7 |

Ở bậc ≥6, hai replica T01 thiên lệch bậc báo quá nhiều (17,31–18,27%), cả bốn ô T05 báo quá ít (0,13–0,39%). Gộp các mốc sẽ che hai sai lệch ngược chiều. AUROC cao phản ánh thứ tự xếp hạng, còn tỷ lệ vượt Q95 kiểm tra ngưỡng trên đối chứng âm. Độ nhạy ở liều 50% chưa cho biết khả năng phát hiện thay đổi nhỏ.

**Kiểm tra theo khối.** Trong [blocks.json](../outputs/b1_dev_screen_20261215_v1/blocks.json), mỗi cặp `cal/2` ghi tỷ lệ và mẫu số. Với cơ chế thiên lệch bậc, T01 có 13 thực thể mỗi khối, tổng số lượt vượt ngưỡng ở A và B lần lượt là 36/208 và 38/208. T05 có 48 thực thể mỗi khối nhưng chỉ 2/768 và 3/768 lượt vượt ngưỡng. Tại T05, số khối không có lượt vượt nào là 14/16 và 13/16, với cơ chế ngẫu nhiên là 15/16 ở mỗi replica. Hiện tượng báo quá ít xuất hiện trên phần lớn khối. Các lượt lặp có thể dùng lại thực thể, nên giữ CI theo khối đã đăng ký.

**Chẩn đoán tiếp theo trên artifact Dev có sẵn.** Đối chiếu từng khối theo mốc, cơ chế, replica và bậc. Nếu có đủ dữ liệu, đặt phân bố δ của đối chứng âm cạnh Q95 sau LTO, số thực thể đủ điều kiện và chẩn đoán căn chỉnh. Kiểm tra xem sai lệch đi cùng thay đổi của δ, Q95 hay thành phần nhóm. Ghi thiếu dữ liệu nếu không tách được các khả năng này. Không suy nguyên nhân từ ba mốc hoặc điều chỉnh ngưỡng theo kết quả.

### 3. Điểm dừng và bàn giao

- Cả 7 ô trượt thuộc nhánh hiệu chuẩn độc lập với `6_positive`. Bản vá thứ tự duyệt quan hệ không làm thay đổi quyết định dừng. Giữ số liệu nhánh can thiệp ở mức mô tả lịch sử. Không mở chặng 48 khối, B2, QA, W7/W8 hay chạy lại Production.
- Có thể hoàn thiện [bản C](../reports/REPORT_C.md) với kết quả âm trên Dev trong lúc G2 chờ xử lý. Trước khi nộp, đối chiếu bảng và hình với artifact, ghi mẫu số, CI, chi phí, lệnh tái lập và giới hạn. Tách kết quả Dev khỏi chất lượng Production, tránh quy chênh lệch A1–B1 cho riêng cách ghép RNG.

## 16/12/2026 · G2 đơn người chấm (`owner_v1`) — EXECUTED / TESTED (`SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION`)

- **Lưu trữ bất biến & kiểm toán (`INV-03` / `INV-04`):** Đã lưu bất biến gói `g2_std_v1_owner_v1_csv_only.zip` (`sha256 = 8bbfec628ea05b4d5952c455962f1dbed8d3c893f538ef15f44c2d702bf80d72`) vào [submission_manifest.json](../outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216/submission_manifest.json), giữ nguyên mẫu trống `outputs/g2_annotation/g2_std_v1_owner_v1/` (0 lệch hash). Bộ chấm [score_g2_owner_v1.py](../scripts/score_g2_owner_v1.py) đạt `4 passed` (`pytest -W error`) và chạy 2 lượt trùng khớp `semantic_sha256 = ad57c995f800a5701a9330e0f6a7045c438405846e21621a64f2e5f7964f7fec`. Hồ sơ chi tiết tại [REPORT.md](audit/G2-OWNER-V1-20261216/REPORT.md) và [g2_owner_v1_score_report.json](../outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216/g2_owner_v1_score_report.json).
- **Kết quả Pool A (80 bài, khung chính không thiên lệch) & Pool B-only (19 bài, chẩn đoán `based_on` tách riêng):** Trên T10 Canonical KG, Pool A không trọng số đạt **Precision `57,34%`**, **Recall `32,93%`**, **F1 `41,84%`** (`82 TP / 61 FP / 167 FN`); theo trọng số Horvitz-Thompson (`N = 2.603`) đạt **`P_HT = 56,61%`** (`[45,00%, 68,51%]`), **`R_HT = 35,73%`** (`[27,63%, 43,96%]`), **`F1_HT = 43,81%`** (`[34,95%, 52,46%]`). So sánh với toàn bộ S412 `core_8rel` (`103 TP`, `P = 61,31%`, `R = 41,37%`) cho thấy bộ lọc 3B-1 loại `21` bộ ba đúng. Pool B-only (19 bài) đạt `P = 78,35%`, `R = 42,94%`, `F1 = 55,47%`.
- **Kết quả Pools C–F (122 mục):** Pool C (`released_by` G07, `n=30`): `supported = 27/30 (90,0%)`, `entity_link = 30/30 (100%)`, `temporal = 27/27 (100%, 3 NA)`, `span = 23/30 (76,7%)`. Pool D (sibling ngoài khung, `n=40`): `supported = 33/40 (82,5%)`, `entity_link = 40/40 (100%)`, `temporal = 33/36 (91,7%, 4 NA)`, `span = 33/40 (82,5%)` *(gộp C+D `temporal = 60/63 = 95,24%`, đạt `n >= 45`)*. Pool E (`n=32`): `rejection_correct = 21/32 (65,62%)` (`11` ca loại sai, tập trung `7/8` ở `NON_ASSERTED_NEGATED`). Pool F (`n=20 >= 15`): `copy_classification_correct = 19/20 (95,0%)` (`19 INDEPENDENT / 1 MIXED`).
- **Điểm chặn chứng nhận G2 chính thức:** Chưa cấp chứng nhận G2 `PASS` (`scientific_certified = false`) do còn **54 đơn vị chờ phân xử kép** (`28` A/B + `6` C + `8` D + `8` E + `4` F) và **chưa khóa phụ lục ngưỡng số G2** trong `decisions/decision_log.jsonl`.

## 16/12/2026 · B1 Dev sàng lọc (8.640 lượt) — EXECUTED · Phát hiện & vá M2-B1-001 (INV-04)

- **Trạng thái đợt chạy (`outputs/b1_dev_screen_20261215_v1/`):** Đã hoàn tất 192/192 khối (8.640 lượt, tổng `40.583,57` giây / ~11,27 giờ, đóng [manifest.json](../outputs/b1_dev_screen_20261215_v1/manifest.json) lúc 05:27:37 UTC+7). Trạng thái giữ ở **`EXECUTED`** (chưa đạt `verify_b1.py` nghiêm ngặt do lỗi `M2-B1-001`, `panel = NOT_EVALUATED`, `certified = false`).
- **Phát hiện & kiểm toán độc lập chỉ-đọc ([REPORT.md](audit/M2-B1-001-20261216/REPORT.md) · [m2_b1_001_audit.json](../outputs/b1_dev_screen_20261215_v1_evidence/m2_b1_001_audit.json)):** `verify_b1.py` bắt được lỗi `M2-B1-001` (`HIGH`, `INV-04`): `build_50pct_intervention_graph` trong `run_a1_screening.py:236` duyệt `set` `growing_rels` không sắp xếp làm `6_positive` phụ thuộc `PYTHONHASHSEED`. Kiểm toán chỉ-đọc độc lập xác nhận PASS toàn bộ phần còn lại: **387/387 SHA-256**, **14/14 đồ thị `0_base..6_growth`** và `6_growth` coupling trên 192/192 khối, tái tính **23.040/23.040 fold Procrustes**, LTO `oracle()`, `blocks.json` và [summary.json](../outputs/b1_dev_screen_20261215_v1/summary.json).
- **Kết quả sàng lọc B1 Dev (`screening = CLEAR_FAIL`):** Độ nhạy gộp `sens/-1` đạt **84,38%–100%**, độ nhạy hub `sens/2` đạt **64,06%–100%**, AUROC từng bậc `auc/0..2` đạt **0,930–0,996** (0 lỗi độ nhạy/AUROC); tuy nhiên có **7 ô `CLEAR_FAIL` ở hiệu chuẩn `cal/*`** (`T01/degree` hub `17,31%` & `18,27%`; `T02/random/A` bậc 3–5 `0,63%`; cả 4 tổ hợp `T05` hub `0,26%`/`0,39%` và `0,13%`/`0,13%`). Toàn bộ 7 ô `CLEAR_FAIL` này đều nằm trên nhánh `cal/*` độc lập hoàn toàn với `6_positive`.
- **Vá lỗi `M2-B1-001` (`IMPLEMENTED / TESTED`):** Đã vá `sorted(growing_rels)` tại `run_a1_screening.py:236` và bổ sung kiểm thử đa tiến trình trong `test_b1.py`. `ruff check .` 0 lỗi, `52 passed` (`-W error`), `run_b1.py preflight` sau vá đạt 192 khối với `binding = 68494c3ac42ff2471a004ed282418f29976a52b6a17acff19b76cd8d091d9289`. Theo Phạm vi C, không mở chặng 48 khối, B2, QA, chứng nhận G3 hay W7/W8; G2 vẫn chờ gán nhãn.

## 15/12/2026 · B1 Dev đang chạy theo phạm vi C

Đã chốt [cấu hình](../outputs/b1_dev_screen_20261215_v1/header.json) và bắt đầu lúc 18:06:31 UTC+7 với 10 worker. Theo dõi [các khối đã đối chiếu](../outputs/b1_dev_screen_20261215_v1_evidence/progress.log) trên tổng 192 khối × 45 lượt. Chờ manifest và kiểm chứng toàn đợt trước khi kết luận. Không mở panel thật hoặc chặng tiếp theo.

## 15/12/2026 · M2 B1 đã kiểm thử chặng sàng lọc Dev

[Runner, verifier và quy trình kiểm tra](M2_B1_DEV.md) · **IMPLEMENTED / TESTED**. 51 kiểm thử đạt, Ruff sạch. Đã kiểm tra đầu vào và dựng 192 tổ hợp đối chứng, không huấn luyện B1 trên dữ liệu nghiên cứu. Thí nghiệm 8.640 lượt chưa chạy. Chưa có phán quyết B1 hoặc G3. G2 vẫn chờ đánh giá. Chưa mở QA, chặng quyết định, B2 hoặc W8.

## 15/12/2026 · Đã chốt C — M1 và M2

[Phạm vi và điều kiện đóng C](SCOPE_C.md) · [Quyết định](../amendments/AMEND-2026-008.yaml) · [Bản thảo hiện hành](../reports/REPORT_C.md).

Tiếp tục G2 và tổng hợp bằng chứng đo nhiễu A1. QA mô tả thuộc phương án B, chỉ xem xét sau khi C hoàn tất và còn thời gian. Không mở M3, suy luận xác nhận, B2 hoặc W7/W8 trong C. Các mục cũ bên dưới giữ nguyên theo thời điểm ghi nhận.

## 15/12/2026 · Đã có kết quả Stage 4.18 và G1, đang chờ G2

- [Parity Stage 4.18](../outputs/m1_s418_production_20261214/parity_report.json) ghi PASS trên 4.686 nút và 27.409 cạnh. [Chứng nhận G1](../outputs/m1_certifications/m1_s418_production_20261214/02d9e00f2d73f8f05e4dbdfd37bdd0d291a315887f477a2272898280cc565f41/G1/g1_prod_v1/certificate.json) ghi PASS, evaluated_count = 10.783. Bản cập nhật này chỉ đối chiếu hồ sơ, chưa kiểm chứng độc lập lại dữ liệu.
- [Gói gán nhãn G2](../outputs/g2_annotation/g2_std_v1_owner_v1/README_HUONG_DAN_GAN_NHAN.md) có 99 bài A/B, trong đó 28 bài cần phân xử kép. Bản xuất chưa đánh dấu bài nào hoàn tất. [Đã khóa ứng viên QA W3](../outputs/m1_certifications/m1_s418_production_20261214/02d9e00f2d73f8f05e4dbdfd37bdd0d291a315887f477a2272898280cc565f41/W3_QA_CANDIDATES/w3_prod_v1/candidate_lock.json). Chưa có kết luận G2 hoặc G4 từ các tệp này.
- [M2 B5.1 A1 trên Dev](../outputs/m2_b51_a1_closure_20261213/addendum.json) không đạt cả hai kiểm tra hiệu chuẩn và độ nhạy. Cần đánh giá trên bộ dữ liệu hiện hành trước khi kết luận về G3. G2–G5, W7 và W8 vẫn chưa được xác nhận hoàn tất.

## 14/12/2026 · Stage 4.13 PASS theo D19-core_8rel-v1 · Dừng trước Stage 4.14

- [Quyết định dòng 105](../decisions/decision_log.jsonl#L105) · [Báo cáo đóng](audit/S413-V2-A-20261214/VERDICT.md) · [Manifest](../outputs/m1_s413_v2_result_20261214/manifest.json) · [Kiểm chứng](audit/S413-V2-A-20261214/verify.py).
- S413-09 MEDIUM. Bảo toàn R01 và V1. Nối 4 quyết định vào sổ V2, giữ #9, đổi #17, #41, #56 thành WRONG_STAGE_OR_NON_ACTIVE. HT 80,16% trên 7.052 dòng tươi, không trọng số 69/86 (80,23%), thấp nhất released_by 8/12. 84 pytest đạt, Ruff sạch.
- Stage 4.14 Freeze và 4.15–4.18 tiếp tục BLOCKED chờ phê duyệt riêng. Chưa chứng nhận các gate Production.

## 14/12/2026 · Stage 4.13 D19 đã khóa, S413-V2-A chờ chấm 86 ca

- [Quyết định dòng 104](../decisions/decision_log.jsonl#L104) · [Báo cáo](audit/S413-V2-A-20261214/REPORT.md) · [Mở gói chấm](../outputs/m1_s413_v2_blind_20261214/review.html) · [Receipt](../outputs/m1_s413_v2_blind_20261214/receipt.json).
- D19 core_8rel sau 3B-1 giữ 8.851 FactVersion. Khung 7.052, loại 396 URL đã dùng, rút 86 FactVersion trên 83 URL. 84 kiểm thử đạt, ruff sạch. V1 giữ CONDITIONAL_ESCALATE. Chờ sổ V2 và xem xét hai nhãn event_stage G07 (S413-09) trước khi xét PASS. Stage 4.14–4.18 tiếp tục BLOCKED.

## 14/12/2026 · Stage 4.13 Phán quyết chính thức `S413-POST412-V1` — `CONDITIONAL_ESCALATE`

- **Quyết định & hồ sơ:** `s413_post412_verdict_20261214` ([decision_log.jsonl](../decisions/decision_log.jsonl#L103)) · [VERDICT.md](audit/S413-POST412-20261214/VERDICT.md) · [s413_verdict.json](../outputs/m1_s413_post412_result_20261214/s413_verdict.json) · [pilot_error_taxonomy.csv](../outputs/m1_s413_post412_result_20261214/pilot_error_taxonomy.csv).
- **Kết quả (`100` `FactVersion` hiệu lực, `R01` + phân xử `#033 = UNSUPPORTED_OR_HALLUCINATED`):** **`P_HT = 81,39%`** (`95% CI [71,23%, 91,55%]`, `>= 80%` PASS), unweighted **`68,00%`** (`68/100`, `< 75%`). 3 quan hệ trụ cột đạt cao (`released_by 12/12 = 100%`, `developed_by 11/12 = 91,7%`, `works_at 9/12 = 75%`); 2 quan hệ nhỏ suy sụp (`succeeded_by 0/6 = 0%`, `version_of 3/10 = 30%` — chiếm `3,92%` quần thể nhưng gây `13/32` lỗi). **Stage 4.14 Freeze và Stage 4.15–4.18 tiếp tục `BLOCKED` chờ chủ dự án quyết định xử lý `CONDITIONAL_ESCALATE`.**

## 14/12/2026 · Stage 4.13 Kiểm toán chỉ đọc hoàn tất & mở gói chấm mù hậu-4.12 (`S413-POST412-V1` · `100` ca)

- **Khóa thiết kế & hồ sơ:** `s413_post412_audit_design_lock_20261214` ([decision_log.jsonl](../decisions/decision_log.jsonl#L102)) · [REPORT.md](audit/S413-POST412-20261214/REPORT.md) · [stage413_audit.py](../src/kg_pipeline/stage413_audit.py) (`70/70 pytest PASS`, `verify_g1.py --ci --code-checks` `4/4 PASS`, `audit-schema 23/23 PASS`, `ruff` `0` lỗi).
- **Kiểm toán chỉ đọc (`outputs/m1_s413_readiness_20261214/`):** `44/44` cụm gộp `entity_map_v2` (`0` gộp sai, giữ nguyên đóng băng; ghi nhận `84` cặp ứng viên tách alias trên top thực thể); `source_copying_audit` xác nhận `0` sao chép chéo báo, `366/366` cặp twin Stage 4.12 là cùng `source_url` trên `vnexpress_sohoa` (`922/1.388` LFID có ≥ 2 `source_url`, `696/1.388` có ≥ 2 `source_id`).
- **Gói chấm mù 100 `FactVersion`:** [review.html](../outputs/m1_s413_post412_blind_20261214/review.html) (`100` URL tươi độc lập, `0` trùng Gold-50/Dev134/R3, khóa ngưỡng `P_HT >= 0,80`). **Stage 4.13 `PASS`, Stage 4.14 Freeze, Stage 4.15–4.18, G1–G5, W7, W8 tiếp tục `BLOCKED` chờ sổ JSONL chấm mù 100 ca.**

## 14/12/2026 · Stage 4.12 Production VERIFIED, dừng trước Stage 4.13/4.14

- **Phê duyệt & hồ sơ:** `s412_production_execution_approval_20261214` ([decision_log.jsonl](../decisions/decision_log.jsonl#L101)) · [REPORT.md](audit/S412-PRODUCTION-20261214/REPORT.md) · [replay_receipt.json](audit/S412-PRODUCTION-20261214/replay_receipt.json) · [verify.py](audit/S412-PRODUCTION-20261214/verify.py) (`outputs/m1_s412_production_20261214/`).
- **Kết quả (`VERIFIED`):** `fact_versions.parquet` (`10.783` dòng = `5.918` `FIRST_ASSERTION` + `4.865` `CORROBORATION`, `0` `supersedes_version_id` theo D15, `ontology_version = "2.0"`), `fact_version_lineage.parquet` (`10.783` dòng = `211` manual + `10.572` V5, `1.203` cờ `silent_edit_gt_24h`), `entity_mapping_versions.parquet` (`5.315` dòng, `0` lỗi mơ hồ `INV-02`). `verify.py` `PASS` (chiếu thử `build_snapshot_edges_and_support()`: `5.269` cạnh, `9.212` support, `1.571` exclusions, `0` `is_CEO_of`, `M1-S417-003` `PASS`). Hai lần replay `INV-04` trên WSL2 khớp `overall_semantic_sha256 = a2a741f1430c23396c25afb1f70414f975224936585d770fa41fff9d61023b2a` (`4/4` tệp bất biến khớp byte khi khác dấu thời gian, `6/6` tệp khớp byte khi cố định `ingested_at_real`). `ruff` `0` lỗi. **Đã dừng nghiêm ngặt trước Stage 4.13/4.14; Stage 4.13–4.18, G1–G5, W7, W8 và H1 tiếp tục `BLOCKED`.**

## 14/12/2026 · Khóa D15–D18 & Stage 4.12 Readiness PASS — Sẵn sàng phê duyệt Stage 4.12 Production

- **Quyết định & hồ sơ:** `s412_d15_d18_architecture_approval_20261214` ([decision_log.jsonl](../decisions/decision_log.jsonl#L100)) · [REPORT.md](audit/S412-READINESS-20261214/REPORT.md) · [stage412_production.py](../src/kg_pipeline/stage412_production.py) · [test_stage412_production.py](../tests/kg_pipeline/test_stage412_production.py) (`35/35 pytest PASS`, `ruff` `0` lỗi).
- **Readiness (`outputs/m1_s412_readiness_20261214/`):** `10.783` `FactVersion` (`5.918` `FIRST_ASSERTION` + `4.865` `CORROBORATION`, `0` `supersedes_version_id` theo D15), `10.783` `fact_version_lineage` (`211` manual + `10.572` V5, `1.203` cờ `silent_edit_gt_24h`), `5.315` `EntityMappingVersion` (`0` lỗi mơ hồ `INV-02`), `0` cột `pa.null()`. Chiếu thử `build_snapshot_edges_and_support()` trong bộ nhớ: `9.212` support + `1.571` exclusions = `10.783`, `5.269` cạnh (`5.376 - 140 + 33`), `0` cạnh `is_CEO_of`, `M1-S417-003` `PASS`. Replay khác dấu thời gian khớp `overall_semantic_sha256 = a2a741f1430c23396c25afb1f70414f975224936585d770fa41fff9d61023b2a`. **Chưa chạy Stage 4.12 Production (chờ phê duyệt); Stage 4.12–4.18, G1–G5, W7, W8 tiếp tục `BLOCKED`.**

## 14/12/2026 · Stage 4.11 Production VERIFIED, dừng trước Stage 4.12

- **Phê duyệt & hồ sơ:** `s411_production_execution_approval_20261214` ([decision_log.jsonl](../decisions/decision_log.jsonl#L99)) · [REPORT.md](audit/S411-PRODUCTION-20261214/REPORT.md) · [replay_receipt.json](audit/S411-PRODUCTION-20261214/replay_receipt.json) · [verify.py](audit/S411-PRODUCTION-20261214/verify.py) (`outputs/m1_s411_production_20261214/`).
- **Kết quả (`VERIFIED`):** Đủ `3.126` bài / `11.209` claim nối 1–1; Option 2 (chính): `10.783` `POLICY_AUTO_ACCEPT` (`5.918` LFID), `190` `PENDING_REVIEW` (`93` Bậc 1 + `97` Bậc 2), `118` `NEGATED` (`0` auto-retract), `98` `HEDGED`, `20` `QUARANTINED`; đối chứng Option 1: `10.973` `POLICY_AUTO_ACCEPT` (`6.006` LFID). `verify.py` kiểm chứng toàn diện `11.209/11.209` span trên `body_workspace`, `M1-S417-003` `PASS`, `0` cột `pa.null()`. Hai lần replay `INV-04` khớp `overall_semantic_sha256 = 716e5c55cad9c3eb359777b5f8bc76f8eff0d2eaa01fc83f9353bdb7e8e798fd` (khớp từng byte `7/7` tệp bất biến khi khác dấu thời gian, `8/8` tệp khi cố định `evaluated_at_real`; chạy trên WSL2). `ruff` `0` lỗi. **Đã dừng nghiêm ngặt trước Stage 4.12; Stage 4.12–4.18, G1–G5, W7, W8 và H1 tiếp tục `BLOCKED`.**

## 14/12/2026 · Stage 4.11 Readiness v2 PASS (đóng `M1-S411-PROD-001/002/003/004`) — Sẵn sàng phê duyệt Stage 4.11 Production

- **Hồ sơ:** [R4-READINESS-V2.md](audit/S411-READINESS-20261214/R4-READINESS-V2.md) · [stage411_production.py](../src/kg_pipeline/stage411_production.py) · [test_stage411_production.py](../tests/kg_pipeline/test_stage411_production.py) (`36/36 pytest PASS`, `ruff` 0 lỗi).
- **Readiness v2 (`outputs/m1_s411_readiness_20261214_v2/`):** `span_and_schema_contract = PASS` (`11.209/11.209` span khớp verbatim, `0` null span, `0` cột `pa.null()`, schema khớp tường minh), `M1-S417-003 = PASS`, phân bổ giữ nguyên tuyệt đối (`10.783 / 190 / 118 / 98 / 20`, `5.918` LFID Option 2 vs `6.006` Option 1), đối chiếu replay khác dấu thời gian khớp `overall_semantic_sha256 = 716e5c55cad9c3eb359777b5f8bc76f8eff0d2eaa01fc83f9353bdb7e8e798fd`. **Chưa chạy Stage 4.11 Production (chờ phê duyệt chính thức); Stage 4.11–4.18, G1–G5, W7, W8 tiếp tục `BLOCKED`.**

## 14/12/2026 · D14 & hoàn tất 4.11-R4 (`R4.1–R4.5`) — Sẵn sàng Stage 4.11 Production

- **Quyết định & báo cáo:** `s411_d14_escalate_r4_approval_20261214` ([decision_log.jsonl](../decisions/decision_log.jsonl)) · [R4-READINESS.md](audit/S411-READINESS-20261214/R4-READINESS.md) · [stage411_production.py](../src/kg_pipeline/stage411_production.py) (`IMPLEMENTED / TESTED`, `ruff` 0 lỗi).
- **Readiness trên `11.209` claim (`outputs/m1_s411_readiness_20261214/`):** Nối 1–1 `11.209/11.209` (`3.126` bài), `M1-S417-003` provenance `PASS` 100% (`217` manual giữ `decision_id`, `10.992` V5 giữ `cache_key`), `M1-S417-007` xác nhận `1.402/1.402` `is_CEO_of` có `obs < atomic_cutoff` (`0` ca bằng biên). Option 2 (chính): `10.783` `POLICY_AUTO_ACCEPT` (`5.918` LFID), `190` `PENDING_REVIEW`, `216` `NON_ASSERTED` bảo toàn (`0` auto-retract), `20` `QUARANTINED`; đối chứng Option 1: `10.973` `POLICY_AUTO_ACCEPT` (`6.006` LFID). **Stage 4.11 Production, 4.12–4.18, G1–G5, W7, W8 tiếp tục `BLOCKED` chờ phê duyệt chạy Stage 4.11 Production.**

## 14/12/2026 · R3 mở kết quả D13b — Phán quyết chính thức `ESCALATE` (Bậc 2 PASS xuất sắc)

- **Quyết định & báo cáo:** `s411_r3_d13b_verdict_20261214` ([decision_log.jsonl](../decisions/decision_log.jsonl)) · [D13B-VERDICT.md](audit/S411-READINESS-20261214/D13B-VERDICT.md) · [Sổ phân xử 2 ca](../decisions/s411_r3_adjudication_20261214.jsonl). Hai đánh giá viên độc lập (`70/71 = 98,59%`, $\kappa = 0{,}9772$).
- **Kết quả R02 chính thức (và R01 độ nhạy đều trả `ESCALATE`):** Bậc 2 đạt **`1/36` (`2,78%`)** chặn nhầm `SUPPORTED` (`≤ 3/36` PASS) và **`34/36` (`94,44%`)** đúng mục tiêu (`≥ 29/36` PASS); nhánh tiếp tục đạt tổng bỏ sót **`5/36` (`13,89%`, `≤ 5/36`)**, riêng nhóm ngoài khung `works_at` + `is_CEO_of` là **`3/24` (`12,50%`, vượt ngưỡng `2/24` đúng 1 ca)** do 3 ca giới hạn đơn câu (`Gordon Moore → Intel`, `Mustafa Suleyman → Inflection`, `Jonathan Ross → Groq` thuộc `is_CEO_of` chiếu 0 cạnh theo `3B-1`). Chờ chủ dự án phê duyệt xử lý `ESCALATE` trước khi mở `4.11-R4`. Stage 4.11–4.18, G1–G5, W7, W8 vẫn **`BLOCKED`**.

## 14/12/2026 · R3 R02 còn một ca REVIEW

[Đối chiếu R02](audit/S411-READINESS-20261214/R02-check.md) · 72/72 khớp mẫu. D13b BLOCKED tại #18. Chờ xác nhận nguồn chấm và phân xử. R01 chỉ đối chiếu mô tả. R4 và 4.11 Production vẫn chặn.

## 14/12/2026 · R3 R01 chờ xác minh thời gian

[M1-S411-R3-001](audit/S411-READINESS-20261214/R01-time.md) · 72 ID và chuỗi hash khớp. 55 mốc trước khóa mẫu, 61 trước D13b. Chưa mở điểm theo nhánh. R4 và 4.11 Production vẫn bị chặn.

## 14/12/2026 · Kiểm toán độc lập M1 Stage 4.11–4.18 & bộ chấm R3/D13b (độc lập R3)

- **Báo cáo kiểm toán 4.11–4.18:** [REPORT.md](audit/M1-S411-S418-PREFLIGHT-AUDIT-20261214/REPORT.md) ghi nhận `9` phát hiện cấu trúc (`1 CRITICAL`, `2 HIGH`, `5 MEDIUM`, `1 LOW`), nổi bật là `M1-S417-003` (`snapshot_edge_support` nhánh Dev ghi nhầm `source_id`/`evidence_text_hash` vào `source_version_id`/`raw_blob_sha256`), `M1-S411-001` (`adjudicate.py` gắn cứng C6 v1), và `M1-S417-006` (xung đột `certify_m1_production_gates.py` với runner Dev).
- **Bộ chấm R3/D13b sẵn sàng (`IMPLEMENTED / TESTED` bằng fixture):** [score_r3_d13b.py](audit/S411-READINESS-20261214/score_r3_d13b.py) · [test_r3_d13b_scorer.py](../tests/kg_pipeline/test_r3_d13b_scorer.py) (`28/28 pytest PASS`, `ruff` 0 lỗi). Không truy cập nhãn R3, không sửa `role_scope_local_v3`/`D13b`/4.9/4.10. Stage 4.11–4.18, G1–G5, W7, W8 vẫn `BLOCKED`.

## 14/12/2026 · Đã khóa D13b trước khi mở nhãn R3

[Quyết định D13b](../decisions/decision_log.jsonl#L96) bổ sung ngưỡng cho mẫu đã rút. Chờ sổ duyệt mù 72 ca. R4 và 4.11 Production vẫn bị chặn.

## 14/12/2026 · Đã khóa v3 và rút R3 một lần

[Hồ sơ](audit/S411-READINESS-20261214/V3-R3.md) · [Duyệt mù 72 claim](../outputs/m1_s411_r3_blind_20261214/review.html). R3 chưa được chấm. Chưa duyệt ngưỡng đạt. Giữ chặn R4 và 4.11 Production.

## 14/12/2026 · D11–D13 và 4.11 R0–R2

[Báo cáo](audit/S411-READINESS-20261214/REPORT.md) · Đã ghi 14 phán quyết, kiểm tra chỉ đọc 4.365 claim nhân sự. V2 đề xuất giữ thêm 184 claim chờ phân xử. Còn bỏ sót 10/47 vai trò cũ và 4/6 ca chưa xác lập trong mẫu phát triển. R3 đã đăng ký 72 ca, chưa lấy mẫu. R4 và Production 4.11 chưa chạy. Giữ nguyên 4.9 và 4.10 VERIFIED.

## 14/12/2026 · Stage 4.10 Production VERIFIED, dừng trước 4.11

[Báo cáo](audit/S410-PRODUCTION-20261214/REPORT.md) · [Đối chiếu hash](audit/S410-PRODUCTION-20261214/replay_receipt.json). Đủ 3.126 bài nguồn, 11.209/11.209 claim đối chiếu 1–1 trên ba tệp, 2.013 dùng Wayback và 9.196 dùng ngày công bố. Đọc lại độc lập đạt yêu cầu. Chạy lại trong thư mục tạm khớp SHA-256 cả ba tệp chuẩn và 3.156 proof. Giữ tên run m1_s410_production_20261213 theo phê duyệt. [Gói works_at](../outputs/m1_works_at_review_20261214/review.html) có 146 claim để duyệt trước 4.11. Chưa chạy 4.11–4.18 hoặc CRN. G1–G5, W7, W8 và H1 xác nhận vẫn BLOCKED.

## 13/12/2026 · P0-A đóng A1 và P0-B kiểm tra sẵn sàng 4.10

- [Đính chính A1](../reports/M2-B5-1-A1-Closure-Dev.md) thay số lỗi Gate 2 ở mục lịch sử bên dưới từ 11 thành **10**. Gate 1 vẫn 4. Một ô hub không có CI hợp lệ chuyển thành INCONCLUSIVE. A1 vẫn trượt cả hai cổng. Tổng hai phiên 4.281,94 giây, không huấn luyện mới. CRN hoãn, T07→T08 chưa mở.
- [Readiness 4.10](audit/S410-READINESS-20261213/REPORT.md) đối chiếu đủ 3.126 bài, 11.209 claim. Bộ đọc v2 khôi phục ngày công bố của 23 bài từ HTML. Đã bốc 146/819 claim works_at ASSERTED trong khung 873 để duyệt trước 4.11. Runner 4.10 IMPLEMENTED / TESTED. Chưa chạy 4.10 Production, chờ phê duyệt. 4.11–4.18, G1–G5, W7/W8 và H1 xác nhận vẫn BLOCKED.

## 13/12/2026 · M2-B5.1 Stage 1 A1 Screening (`894` lượt train) — `CLEAR_FAIL_BOTH_GATE1_AND_GATE2`

- **Kết quả (`IMPLEMENTED / TESTED / EXECUTED` trên Dev, `verify_a1_screening.py` PASS, `ruff` 0 lỗi):** [verdict_summary.json](../outputs/m2_b51_a1_screening_20261213/verdict_summary.json) · [manifest.json](../outputs/m2_b51_a1_screening_20261213/manifest.json) (`894` lượt TransE-L2, `10.800` fold căn chỉnh đạt ngưỡng G3, chưa mở `T07→T08`, chưa đọc RR/H1).
  - **Gate 1 (hiệu chuẩn nền, `4` lỗi rõ):** `T02→T03` `bucket_1` vượt mạnh (`17,19%` ở `growth_random`, `21,56%` ở `growth_degree`), trong khi `bucket_2` (hub) sụp xuống `0,27%` (`equal_3pair_avg = 0,09%`, dưới dải `2–9%`).
  - **Gate 2 (độ nhạy đối chứng dương & bảo toàn tín hiệu, `11` lỗi rõ):** trên `T01→T02` và `T05→T06`, `pooled_sens_q95` chỉ đạt `18,75%–36,46%`, còn `hub_sens_q95` sụp xuống `0,00%–6,25%` (`0,00%` ở `T05→T06 degree`). Trên panel 2 chuyển tiếp Dev thật (`249` truy vấn lặp / `498` hàng), `SED+` có `450/498` (Rep A) và `453/498` (Rep B) hàng bằng 0, `changed_fraction = 12,05% / 12,85%` (`< 50%`), `rho_within_fe = 0,7544` (`< 0,80`), trong khi `r` có dấu đạt `changed_fraction = 100%` và `rho_within_fe = 0,8374`.
  - **Quyết định theo D10:** Loại phương án A1 (`ID-salted + within6`) ngay ở Stage 1; **đủ căn cứ khoa học mở nhánh CRN (`B1` / `B2`)** (`crn_b1_b2_authorized_by_d10 = true`). Protocol gốc, G3, H1, W7, W8 tiếp tục giữ nguyên trạng thái `BLOCKED`.

## 13/12/2026 · Chặng 1c — Vá Q7/Handoff/Span và kiểm chứng bản bàn giao Stage 4.9 (`3.126` bài / `11.209` claim)

- **Vá lỗi kỹ thuật (`IMPLEMENTED / TESTED`):** Đóng `M1-S49-Q7-402` (chặn auto-`RETRACT` thiếu cha tường minh cùng `LogicalFactID` hoặc thiếu căn cứ S4, bảo toàn claim `NEGATED`/`HEDGED` vào `non_asserted_claims.jsonl`), `M1-S49-410-HANDOFF-001` (nguồn gốc cấp từng claim cho 120 bài trộn `V5+MANUAL` và bảo toàn `original_ordinal` cho 295 bài), và `M1-S49-410-SPAN-002` (xác thực chặt tọa độ `[start, end)` tường minh cho 20 span ngoài lần khớp đầu và 92 trích dẫn lặp). Kiểm thử hồi quy `39/39 pytest PASS`, `verify_g1.py --ci --code-checks` `4/4 PASS`, `ruff check --no-cache .` `0` lỗi.
- **Bản bàn giao Stage 4.9 bất biến (`VERIFIED` về hợp đồng kỹ thuật trên `3.126` bài):** [REPORT.md](audit/S49-VERIFIED-HANDOFF-20261213/REPORT.md) · `outputs/m1_s49_verified_handoff_20261213/` (`11.209` claim sạch + `858` claim cách ly = `12.067` claim A1 gốc; `verify_handoff.py` `PASS` 100%, `v5_anomalies = 0`, `determinism_exact_match = true`, A1/R2/4 sổ nguyên byte). Kiểm toán chỉ đọc `s49_works_at_affiliation_guideline_v1` ghi nhận `873/2.895` ứng viên khớp từ khóa heuristic trong `works_at_checked_audit.json` (chưa tự ý sửa claim `CHECKED`).
- **Trạng thái cổng:** Chưa chạy Stage 4.10 Production (chờ phê duyệt chủ dự án theo `AGENTS.md §8.2`). Stage 4.10–4.18, G1–G5, W7, W8 vẫn **`BLOCKED`**.

## 13/12/2026 · Đã đóng 1.073/1.073 quyết định Stage 4.9

[Lô cuối 402](audit/S49-RESIDUAL-402-FINAL-20261213/REPORT.md) gồm 191 cách ly và 211 sửa span (208 ASSERTED, 3 NEGATED). Tổng cộng 858 cách ly, 215 sửa, còn 0 claim chờ quyết định. Đã kiểm chứng sổ và nguồn. Stage 4.9 vẫn EXECUTED, chưa VERIFIED. Cần kiểm chứng bàn giao mới theo từng claim và xử lý M1-S49-Q7-402 trước 4.10. G1–G5, W7 và W8 vẫn BLOCKED.

## 13/12/2026 · Đóng lô cấu trúc S49-STRUCT-v1 (641/641), còn 402 claim Stage 4.9 mở

- **M1 4.9 (`S49-STRUCT-v1` đóng 641/641, cộng dồn 671/1.073):** Ghi nối tiếp quyết định `s49_struct_v1_641_20261213` vào [decision_log.jsonl](../decisions/decision_log.jsonl) và 641 bản ghi `QUARANTINE` vào sổ [s49_struct_v1_641_20261213.jsonl](../decisions/s49_struct_v1_641_20261213.jsonl) (SHA-256 `38e2ff39517fd1b996c90ec031e5b78d8722aa307eff601acc87c7ebe86c032b`), giữ nguyên từng byte A1, R2 và hai sổ `ROUND02A`; [báo cáo đóng S49-STRUCT-v1](audit/S49-STRUCT-V1-FINAL-20261213/REPORT.md). Theo phê duyệt Q1–Q3 của chủ dự án: (Q1) khai báo trung thực nguồn gốc hồ sơ đối chiếu 225 ca mẫu `08-45-00` (`assisted_serialized_preaudit_human_policy_approved`, loại bỏ tệp rải lại thời gian `09-01-19` theo `AGENTS.md §4.6`), kết hợp kiểm tra xác định 100% trên cả 641 claim; (Q2) cách ly `459` `domain` + `105` `both` (kèm đính chính chú thích range `Organization` cho `#199/#206/#208`); (Q3) cách ly `77` `loop` theo L1 tinh chỉnh (`62` `QUARANTINE_SELF_LOOP_V5_ERROR` + `15` `QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY`, giữ nguyên `entity_map_v2` không phân kiểu). Hàng đợi mở giảm từ `1.043` xuống **`402`** claim (`repeat=192`, `verbatim=173`, `mixed=31`, `exception=6` tại `outputs/m1_s49_struct_v1_final_20261213/remaining_402.csv`). Stage 4.9 vẫn ở mức **`EXECUTED`** (chưa `VERIFIED`); Stage 4.10 Production và G1–G5, W7, W8 vẫn **`BLOCKED`**.

## 13/12/2026 · Đóng ROUND02A 30/30, gói kiểm toán S49-STRUCT-v1, hoàn thiện M2 Bước 3–4 và đóng gói dự án

- **M1 4.9 (ROUND02A đóng 30/30 & gói kiểm toán S49-STRUCT-v1):** Ghi nối tiếp quyết định `s49_round02a_final_20261213` vào [decision_log.jsonl](../decisions/decision_log.jsonl) và 3 ca cuối (`02A-01`, `02A-08`, `02A-11`) vào sổ bổ sung [s49_round02a_final3_20261213.jsonl](../decisions/s49_round02a_final3_20261213.jsonl) (giữ nguyên từng byte sổ 27 ca lịch sử và A1/R2); [báo cáo đóng ROUND02A](audit/S49-ROUND02A-FINAL-20261213/REPORT.md). Hàng đợi mở giảm còn **1.043** claim (`0` ca `02A`). Đã đóng gói riêng lô kiểm toán **S49-STRUCT-v1** (225 ca mẫu cấu trúc: `domain=82`, `loop=77`, `both=66` trên 170 bài, tách khỏi 365 ca span; giữ nguyên 416 ca cấu trúc ngoài mẫu) tại `outputs/m1_s49_struct_v1_audit_20261213/` kèm giao diện `review_struct_v1.html` và tệp ZIP di động (`SHA-256` đã đối chiếu). Stage 4.9 vẫn `EXECUTED` (chưa `VERIFIED`), Stage 4.10 và G1–G5/W7/W8 vẫn `BLOCKED`.
- **M2 (Kiểm toán toàn diện & Bước 3–4):** Hoàn thiện [M2-B5-1b-hoan-thien-thiet-ke-Dev.md](../reports/M2-B5-1b-hoan-thien-thiet-ke-Dev.md) đối chiếu 13 vấn đề kỹ thuật/logic của M2. Mô phỏng Bước 3 (`outputs/m2_b51b_step3_20261213/`) chứng minh **Korn–Graubard DEFF-Wilson (`kg_wilson`)** khắc phục thiếu bao phủ khoảng theo khối (`94,2–96,4%` ở `ICC ≤ 0,05`, giảm false-stop chặng 1 từ `5,28%` xuống `1,15%` ở `ICC = 0,20`) và **`EB-log` phương sai gộp theo bậc + phân vị thực nghiệm LOO (`pooled_var_loo_emp`, $\epsilon = 10^{-6}$)** đạt chuẩn `4,89–5,25%` xuyên suốt cả 3 chế độ MC (đồng thời phát hiện độ nhạy cú sốc khối `cal` trên `T01→T02` B4 thật). Đã khóa thiết kế tiền đăng ký **Sàng lọc A1 (`M2-B5.1-A1-SCREENING-v1`)** tại [a1_screening_design.json](../research_notes/M2-B5-20261213/measurement/a1_screening_design.json) (`894` lượt train / ~`1,12` giờ máy — nhanh gấp `38,7×` CRN; chưa huấn luyện KGE, chưa mở `T07→T08`, chưa đọc RR/H1/H2/H3a). Trạng thái `IMPLEMENTED` / `TESTED`.
- **Đóng gói dự án:** Xuất gói sao lưu đầy đủ có kiểm tra toàn vẹn (`git bundle` + cây mã nguồn làm việc + gói kết quả kiểm toán/thiết kế trọng yếu + `SHA256SUMS.txt`, ngoại trừ bí mật `.env`, `.venv`, `data/raw` và `data/locked_test/*`) tại `outputs/backups/evolving-kg-drift_20261213/` bằng [package_project_bundle.py](../scripts/package_project_bundle.py).

## 13/12/2026 · Phán quyết ROUND02A một phần và mô phỏng B5.1a

- **M1 4.9** · [Sổ và kết quả đối chiếu](audit/S49-ROUND02A-DECISIONS-20261213/REPORT.md) gồm 26 cách ly và sửa riêng chữ hoa 24. Còn 1.046 claim sau đối chiếu, gồm 01, 08, 11 chờ duyệt. [Gói duyệt cục bộ](../outputs/m1_s49_b51a_review_20261213/review.html) có 225 claim mẫu cấu trúc và 365 claim cần đối chiếu trích dẫn. Chưa áp dụng hàng loạt. Giữ A1 và R2. Stage 4.9 EXECUTED, chưa VERIFIED. Chưa mở 4.10.
- **M2** · [B5.1a](../reports/M2-B5-1a-Dev.md) đã chạy mô phỏng cỡ mẫu, chi phí và phương sai B2, kiểm tra riêng rủi ro nới T01. Giữ D6. Chưa khóa huấn luyện, chưa đo độ tin cậy mới hoặc mở T07→T08. H1 xác nhận, Production G1–G5, W7 và W8 vẫn bị chặn.

## 13/12/2026 · Tái thẩm định ROUND02A và khả năng khóa B5.1

- **M1 4.9** · [Đối chiếu lần hai](audit/S49-ROUND02A-RECHECK-20261213/REPORT.md) đủ 21 văn bản và 30 mã, tái tạo trùng SHA-256. Đề nghị cách ly 23, giữ 04/22/28 chờ bằng chứng, trình duyệt sửa chữ hoa 24, phân xử riêng 01/08/11. Chưa ghi quyết định thay người duyệt. Cả 1.073 claim còn REVIEW_REQUIRED. Giữ A1 và R2 nguyên trạng. 4.9 EXECUTED, chưa VERIFIED. Chưa mở 4.10.
- **M2** · [Thẩm định trước B5.1](../reports/M2-B5-1-tham-dinh-thiet-ke-Dev.md). Giữ D6–D10, ưu tiên xác định tính hợp lệ phép đo. Chưa khóa chi tiết thực nghiệm. Đã dựng 24 cấu hình phụ đúng số lượng trên ba cặp Dev. T01/T02/T05 chỉ có 12/22/47 đối chứng cùng nhóm bậc cao sau LTO. Liều làm tròn 25% và 50% trùng nhau trên toàn bộ nhóm bậc thấp. Chưa đo drift, chưa train, chưa mở T07→T08.
- **Bước tiếp** · Phân xử hồ sơ theo mã. Chốt đơn vị lặp, độ chính xác, khớp can thiệp, cơ chế sinh nền và đánh giá độ tin cậy trước khi khóa B5.1. [Bộ đọc lại](../research_notes/M2-B5-20261213/measurement/verify.py) chỉ kiểm hồ sơ và cấu trúc. Các kiểm tra mới ở mức IMPLEMENTED/TESTED. H1 và gate Production vẫn bị chặn.

## M2 · B5.3 phần 1 và M1 4.9 · 13/12/2026 · Dev, chưa mở H1

- [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md) ghi nối tiếp trong sổ quyết định ở phạm vi thiết kế Dev. [Thiết kế](../research_notes/M2-B5-20261213/design.json) và [kết quả](../reports/M2-B5-3-phan-1-Dev.md). Chưa thay protocol hoặc gate.
- M4-B5-001 HIGH đã tái hiện p = 0,0001 giả trên hai ca SE = 0. Đã chặn WCB và kiểm thử hồi quy. 157 kiểm thử đạt với RuntimeWarning là lỗi, Ruff đạt. Mã TWFE thay đổi nên khi đối chiếu B3/B4 phải dùng phiên bản mã tương ứng manifest cũ.
- B5.3 phần 1 hoàn tất 1.000 khối, 720 ô, không thiếu thống kê. MA(1) có nhiễu checkpoint cho β trung bình ở 0 từ +0,0037 cùng bộ về −0,0001 chéo bộ. IM-4 chéo bộ có size / power 5,6 / 55,1% ở MA(1) và 9,0 / 54,1% ở MA(3). Chưa có phương án đồng thời đạt yêu cầu dưới phụ thuộc. Chưa kết luận MDE80 hoặc D10.
- [Phân nhóm M1](audit/S49-B5-TRIAGE-20261213/REPORT.md) đối chiếu đủ 1.073 ID, giữ 30 đề xuất 02A. Có 641 claim thuộc ba nhóm cấu trúc để xem xét quy tắc. Chưa áp dụng quyết định. Stage 4.9 vẫn EXECUTED, chưa VERIFIED. 4.10 Production, G1–G5, G6/W7 và W8 vẫn BLOCKED.
- Tiếp theo là duyệt 02A, khóa chi tiết B5.1 trước huấn luyện, B5.2 và đánh giá nội bộ một lần, rồi B5.3 phần 2 bằng khối độc lập. Không đọc kết quả QA quan sát trên T05→T06 và T07→T08. [Kiểm tra chỉ đọc](../research_notes/M2-B5-20261213/verify.py). Phạm vi công việc mới chỉ IMPLEMENTED và TESTED.

## M2 · B4 · 13/12/2026 · Hoàn tất ba thí nghiệm Dev, H1 vẫn bị chặn

- [Báo cáo và phương án tiếp theo](../reports/M2-B4-ket-qua-Dev.md), [nhật ký](../research_notes/M2-B4-20261213/progress.md), [thiết kế](../research_notes/M2-B4-20261213/design.json) và [bộ kiểm tra](../research_notes/M2-B4-20261213/verify.py). IMPLEMENTED và TESTED. 135 kiểm thử đạt, hai cảnh báo TWFE trên fixture. Ruff đạt.
- **B4.1.** 180 lượt huấn luyện, 1.800 fold. Với khởi tạo theo ID và nền tăng trưởng rời, 6,08% và 4,23% nút vượt Q95 trước can thiệp. Sau nối, tỷ lệ ở đuôi mục tiêu là 62,50% và 82,64%, ở nút không bị sửa trực tiếp là 30,24% và 34,54%. Chưa xác nhận hiệu chuẩn theo bậc.
- **B4.2.** Trên hai bộ trọng số B3, số hàng SED⁺ bằng 0 giảm từ 494/498 ở cả hai bộ xuống 99/498 và 97/498. Bốn truy vấn vẫn chiếm 40–44% biến thiên. Theo dõi thêm r và zMAD có dấu. Chưa chọn thay nền sáu cặp.
- **B4.3.** 384 khối mô phỏng, 30.720 dòng. Với MA(3) ở β = 0, WCB bác bỏ 21,35%, CV3J 15,10%, t ba nhóm liên tiếp 4,17%. Phép t này chỉ phát hiện 29,95% ở β = 0,02. Chỉ dùng làm phân tích độ nhạy.
- **Tiếp theo.** Kiểm tra trên nhiều cấu hình KG độc lập, tách bậc khỏi liều can thiệp, kiểm tra nhiễu chung và sức mạnh thống kê trước H1. Không thay protocol, quyết định M1 hoặc trạng thái gate Production. G1–G5, G6/W7 và W8 vẫn bị chặn.

## M2 · B3.0–B3.5 · 13/12/2026 · Hoàn tất nghiên cứu Dev, chưa mở H1

- [Báo cáo chi tiết](../reports/M2-B3-ket-qua-Dev.md), [nhật ký từng bước](../research_notes/M2-B3-20261213/progress.md) và [bộ kiểm tra chỉ đọc](../research_notes/M2-B3-20261213/verify.py). Phạm vi IMPLEMENTED và TESTED. 126 kiểm thử chọn lọc đạt, hai cảnh báo TWFE trên fixture. Ruff đạt.
- **B3.0–B3.2.** Runner kiểm tra đủ chín phép × năm fold trước khi lấy trung vị. Trong nhánh nghiên cứu, khởi tạo theo ID giữ vector cũ cho 296/296 thực thể và 9/9 quan hệ ở ba seed. Với phần mở rộng tách rời, δ trung bình giảm từ 0,20470 còn 0,01789. Giữ khởi tạo ID ở Dev.
- **B3.3–B3.4.** Khi tăng tỷ lệ cạnh bị sửa, SED⁺ nền ghép tăng trên 8/9 và 14/15 mục tiêu bậc cao nhưng Q95 vẫn không báo. Qua 12 khối đánh giá T01 tách khỏi bốn khối thí điểm, Q95 báo 6,22% và 5,72% trên KG nguyên vẹn, 30,28% và 28,06% trên đuôi bị sửa, theo thứ tự sáu cặp và ghép. Chưa chọn nền mới.
- **B3.5.** Hai bộ huấn luyện theo ID có cùng 494/498 hàng SED⁺ bằng 0. Chỉ bốn câu hỏi thay đổi điểm gốc. Trong mô phỏng chín chuyển tiếp, WCB 9.999 lượt bác bỏ 13/96 và 16/96 ở hiệu ứng 0 trong hai kịch bản không có nhiễu đo chung. Chưa xác nhận sai số loại I, MDE80 hoặc power trên Production.
- **Tiếp theo.** Cần hiệu chuẩn nền ghép đúng cơ chế ID và tăng trưởng, đồng thời kiểm tra suy luận khi các chuyển tiếp dùng chung checkpoint. Không đổi ngưỡng, protocol, corpus hoặc quyết định M1. G1–G5, G6/W7 và W8 vẫn bị chặn.

## M2 · Hướng B2 · 13/12/2026 · Đối chứng trên hai snapshot Dev

- [Báo cáo B2 và mã tái lập](../reports/M2-B2-doi-chung-ghep-cap.md). Khi bù đúng khởi tạo và mẫu âm theo thực thể, hoán vị chỉ số giữ nguyên 12/12 ma trận đối chiếu. Chỉ gán lại vector khởi tạo đã làm 17/296 và 21/599 thực thể vượt Q95 của nền sáu cặp ở 400 epoch dù cạnh giữ nguyên.
- Với nền ghép ba cặp, ở 400 epoch, đối chứng đổi chỉ số báo 20/296 và 38/599. Can thiệp khoảng 10% cạnh tạo thêm 7/30 và 11/58 cảnh báo ở đuôi mục tiêu. Chưa có ưu thế nhất quán tại cùng mức báo sai. Trong mô phỏng ρ = 0,8 và góc 0,5 rad, mở rộng tập fit giảm báo sai ở nhóm đứng yên từ 29,68% xuống 9,12%.
- 107 kiểm thử chọn lọc và Ruff đạt. Đối chiếu 1.980 fold Dev, 69.120 fold mô phỏng và bốn tệp kết quả đo lại trùng SHA-256. Chưa thay quy tắc chính hay runner Production. G3 và H1 vẫn bị chặn. Bước nghiên cứu tiếp theo là kiểm tra khởi tạo theo ID tại cutoff và lặp độc lập khi tập thực thể mở rộng.

## M2 · Hướng B · 12/12/2026 · Đã chạy nghiên cứu Dev, G3 vẫn bị chặn

- [Báo cáo M2-B, số liệu và mã tái lập](../reports/M2-B-kiem-dinh-nen-nhieu.md). Đã hoàn thành 96 khối mô phỏng cho mỗi kịch bản trong 5 kịch bản nhiễu, 3 mức dịch chuyển và 4 cách tạo nền. Khi nhiễu độc lập và không có dịch chuyển, Q95 của nền sáu cặp báo sai 9,22%, SED⁺ ≥ 2 báo 6,82%. Nền ghép theo đúng cơ chế mô phỏng cho Q95 báo sai 5,14%, nhưng còn hiện tượng báo nhầm ở nhóm đứng yên khi một phần quần thể đổi hướng. Chưa thay nền chính.
- Trên KG tổng hợp ở 40 epoch, đổi chỉ số lưu trữ mà giữ nguyên cạnh làm Q95 báo 24/180. Khi thay 72 cạnh có kiểm soát, cả hai quy tắc bỏ sót 18/18 mục tiêu. Ở 400 epoch, 135/135 fold của 3 nhánh không đạt điều kiện hạng. Không phát hành điểm ở mốc này.
- Đã kiểm tra băm giữa hai lần mô phỏng và tính lại tỷ lệ từ khoảng cách gốc. 102 kiểm thử chọn lọc và Ruff qua. Kiểm tra đủ 9 phép so sánh mới áp dụng trong nhánh nghiên cứu. Runner chính còn rủi ro bỏ qua phép lỗi khi lấy trung vị.
- Tiếp theo cần kiểm tra cơ chế ghép seed, ảnh hưởng của mapping và đối chứng cùng snapshot trên Dev có nguồn gốc đầy đủ. Giữ nguyên M1, ngưỡng và protocol. Chưa đủ điều kiện kiểm định H1 Production.

## Trạng thái khoa học M1–M4 · 12/12/2026 · Sau đối chiếu Vòng 02A

**Chưa đủ căn cứ kiểm định H1 trên corpus Production mới.** [D1–D5](audit/ROUND01_S49_A1_20261212.md#truy-vết-năm-quyết-định-khoa-học) được duyệt về hướng thiết kế. [Protocol](../configs/protocol_v1.yaml) vẫn là `v1-draft`, còn 10 trường chờ khóa.

- **M1.** Chạy lại [kiểm tra 02A](audit/S49-ROUND02A-20261212/verify.py) khớp 21 bài và 30 hồ sơ. Chưa áp dụng quyết định nào. Vẫn còn 1.073 claim cần duyệt. Stage 4.9 ở mức `EXECUTED`, chưa `VERIFIED`. Chưa chuyển sang 4.10 Production.
- **M2.** SED⁺ đo phần dịch chuyển vượt trung vị nhiễu nhóm sau chuẩn hóa, chưa chứng minh thay đổi ngữ nghĩa. Hướng đề xuất dùng SED⁺ liên tục cho H1, δ_time > Q95 cho cờ drift và SED⁺ ≥ 2 cho chẩn đoán. Cần kiểm chứng nền nhiễu, ngưỡng và điều kiện dự phòng trên thiết kế đã đăng ký.
- **Bằng chứng Dev.** Đã đối chiếu [manifest 400 epoch](../outputs/m2_m3_m4_dryrun_20261210/prod_m2_m3_m4_manifest.json) với băm của ba tệp Parquet và [cấu hình](../configs/prod_m2_m3_m4_v1.yaml). Có đủ fold căn chỉnh theo thời gian ở 9/9 chuyển tiếp. Độ nhạy gộp tại SED⁺ ≥ 2 chỉ đạt 49/142 (34,51%) ở T05 → T06 và 58/244 (23,77%) ở T09 → T10, đều dưới mốc 50%. Đây là phép thử Dev cũ, chưa đánh giá A1. Không dùng kết quả này để chỉnh ngưỡng hoặc thu hẹp mẫu.
- **M3–M4.** Chưa chứng nhận G5 cho Arm C và kiểm toán ngữ nghĩa. Ở cùng lần Dev, H1 có β = −0,0314 (p WCB = 0,296), pseudo-drift có β = −0,0842 (p WCB = 0,106). Mã `OK` chỉ cho biết mô hình ước lượng được. Cần kiểm tra khả năng phân biệt tín hiệu với nhiễu, power và tính độc lập của tập QA trước đánh giá xác nhận. G1–G5, G6/W7 và W8 vẫn `BLOCKED`.

## Vòng 02A · 12/12/2026 · Stage 4.9 chờ duyệt 30 claim

- [Báo cáo và từng đoạn trích](audit/S49-ROUND02A-20261212/REPORT.md) đối chiếu 21 bài. Có 21 claim chưa xác định Q7 và 11 claim lệch quy tắc V5 về `event_stage`, trùng 6 claim. Cộng 4 claim khác bị gắn cờ trong cùng các bài được 30 dòng duy nhất.
- [Sổ đề xuất](audit/S49-ROUND02A-20261212/proposals.jsonl) gồm 4 đoạn thay thế để xem xét, 3 claim cần thêm bằng chứng và 23 claim đề xuất cách ly. [Kiểm tra chỉ đọc](audit/S49-ROUND02A-20261212/verify.py) đã đối chiếu A1, R2, 21 văn bản, 21 phản hồi cache và 30 đoạn trích. Bốn đoạn đề xuất qua kiểm tra vị trí, ontology và Q7. 26 đoạn còn lại chỉ cung cấp ngữ cảnh.
- Chưa áp dụng quyết định nào. Vẫn còn 1.073 claim cần duyệt, trong đó 1.043 claim thuộc 671 bài ngoài đợt này. Bước kế tiếp là người duyệt xem xét 30 đề xuất theo mã 02A và ghi quyết định mới. Giữ nguyên A1, C2 ngoài bàn giao và cả hai phản hồi bị chặn. Stage 4.9 vẫn `EXECUTED`, chưa `VERIFIED`. 4.10 Production, G1–G5, G6/W7 và W8 vẫn `BLOCKED`.

## Vòng 01 · 12/12/2026 · Giữ Stage 4.9 ở EXECUTED

- [Báo cáo kiểm toán và bảng truy vết D1–D5](audit/ROUND01_S49_A1_20261212.md) ghi kết quả mới nhất. W1 đã đối chiếu thành công ba tệp nguồn thật. Chưa tạo tag. Quyết định `approve_round1_d1_d5_in_principle_20261212` chỉ ghi nhận hướng nghiên cứu. Protocol, nguồn khóa và ngưỡng giữ nguyên.
- Đã đối chiếu 3.126 bài, 3.125 phản hồi V5 và 12.067 claim với sổ `outputs/m1_s49_a1_audit_20261212_r2/`. C1 và C3 giữ nguồn thủ công. C2 ở ngoài A1. Đủ ID và băm, còn 1.073 claim cần rà soát, gồm 801 bị gắn cờ gốc và 272 phát hiện thêm. Chưa xác nhận độ đúng ngữ nghĩa của 10.994 dòng còn lại.
- Đã sửa gán cứng V5, chặn chạy Production gộp và thay xóa Neo4j bằng kiểm tra đích trống cùng rollback. Runner riêng `src/kg_pipeline/stage410_handoff.py` chỉ dành cho fixture. 93 kiểm thử qua, kiểm tra mã G1 qua và Ruff không báo lỗi. Chưa có kiểm chứng nguồn xuyên suốt đến 4.17 hoặc đối chiếu Neo4j thật.
- Bước kế tiếp là duyệt các trường hợp chưa rõ ở 4.9, ưu tiên 21 dòng Q7 và 11 dòng `developed_by` thiếu `event_stage`. Chưa VERIFIED toàn stage. Chưa chạy 4.10 Production. G1–G5, G6/W7 và W8 vẫn BLOCKED.

## Stage 4.9 — 2026-12-12 — EXECUTED, đủ 3.126 ID

- Chủ dự án duyệt A1. Bản bàn giao `outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl` giữ nguyên từng byte của 3.125 dòng cũ và bổ sung một dòng nguồn `manual_review_a1_v1` với C1 và C3. C2 giữ trạng thái REVIEW_REQUIRED trong quyết định `approve_s49_a1_1dc9bfd490621504_20261212`.
- Đã đối chiếu 3.126 ID duy nhất và hash văn bản với hàng đợi, kiểm tra span và ontology bài cuối. Chưa VERIFIED toàn Stage. G1–G5 Production, W7 và W8 vẫn BLOCKED.
- Tại thời điểm lập A1, hai nhánh FactVersion gán cố định Gemini V5. Xem cập nhật Vòng 01 phía trên về phần đã sửa và phạm vi cần kiểm chứng tiếp.

### Đối chiếu bản Gemini V5 gốc trước A1

- **Đối chiếu chỉ đọc** giữa `outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl` và `outputs/m1_s49_production_v5_20261209/extracted_claims.jsonl`. Có 3.125/3.126 ID duy nhất, không dư hoặc trùng. Cả 3.125 dòng đều khớp `body_text_sha256` với hàng đợi và có tệp cache tương ứng.
- **Bài thiếu** `bv_exp_1dc9bfd490621504`. Đã kiểm tra SHA-256 văn bản và tính lại khóa từ prompt V5 với `gemini-3.5-flash-lite`. Cả `cache/` và `cache_corrupt_quarantine/` chứa `d8ea52031447f02d11129c36c38fbc7df5c0b1c4f45a854fb122b6fba437f402.json` với `promptFeedback.blockReason=OTHER`, không có candidates. Chưa rõ lý do cụ thể. Không tính là bài có 0 claim.

## M1-AMEND-007-B1A-B2-B1B-20261210 — Chốt `AMEND-2026-007`, Vá `B1a-Hotfix`, Dựng Runner `Làn B2` & Di cư Schema `v2.0.0` (`Làn B1b-Core`) (2026-12-10)

- **Trạng thái (`AGENTS.md §5.1`):**
  - **Quản trị & Lý thuyết (`AMEND-2026-007`, `configs/c6_support_policy_v2.yaml`, `02_theoretical_foundations.tex`, `src/drift/crossfit.py`):** `IMPLEMENTED / TESTED` — chốt 8 quyết định (`2A-1` Centered Cosine Primary, `2B` `event_balanced_10` trên `kg_events.parquet`, `2C` 5-fold Cross-Fit `valid_folds==5/5` + Gap đơn vị relative Frobenius `<= 0.65` & `R_hold <= 1.50` + `symmetrized_pseudo_drift`, `2D` Gold-50 v2.0 `pilot_error_taxonomy.csv` + guards, `3A-2` `developed_by_stage_norm_v1` giữ `event_stage_raw` + gói mù `n=80`, `3B-1` Strict `is_CEO_of`, `3C` 2-tier Wayback/Publisher + `dateModified` audit, `C6-A`).
  - **Stage 4.10–4.18 & Neo4j (`B1a-Hotfix`, `src/kg_pipeline/stage_4_10_to_4_18_prod.py`, `docker-compose.neo4j.yml` db `kg-parity-s418`):** `IMPLEMENTED / TESTED` (`10 passed`) + `EXECUTED (Dev Dry-Run)` trên **`1.196` bài thật**: `TIME_BASIS_UNVERIFIED = 0` (`wayback_archive_datetime = 1.594`, `publisher_declared_published_at = 2.643`), `review_status = {'INCLUDE': 1.196}` (`DRAFT = 0`), `html_files_scanned = 1.196`, `pub_vs_retr = 1.196`, **Neo4j Parity `10/10 PASS`**, `post_cleanup_nodes = 0`.
  - **Runner hợp nhất `M2 → M3 → M4` (`Làn B2`, `configs/prod_m2_m3_m4_v1.yaml`, `src/experiments/prod_m2_m3_m4.py`, `scripts/run_m2_m3_m4_prod.py`):** `IMPLEMENTED / TESTED` (`4 passed`) + `EXECUTED (Dev Dry-Run)` trên gói sạch `1.196` bài (`40` epoch, `999` WCB draws): **`G3` đạt `9/9` chuyển tiếp `valid_folds = [5,5,5]`**, `symmetrized_pseudo_drift` FPR **`0,00%–0,34%`**, `M4` `9.441` quan sát (`complete_support_only`, đóng `M4-AUD-001/002/003`), `H1 status=OK`, `H2 delta=+0.103`, `H3a delta=+0.184`.
  - **Di cư Schema M1 `2.0.0` (`Làn B1b-Core`, `config/schema.yaml`, `contracts.py`, `FactVersion`):** `IMPLEMENTED / TESTED` — **`audit-schema` đạt `23/23 PASS` (exit code `0`)**, `pytest` 8 bộ test lõi **`104 passed, 10 skipped, 0 failed`**, `ruff check --no-cache .` **PASS (`0` lỗi)**, `verify_w1/g1/w7 --ci` **PASS**.
  - **Stage 4.9 Production chạy nền (`task-124`, xoay vòng 3 key):** `EXECUTED` (đang chạy tiếp — đạt **`1.391 / 3.126` bài (`44,5%`)**, còn `1.735` bài).
  - **Cổng Production (`B1b-GateCert`, `G1`, `G2`, `G3`, `G4`, `G5`, `W7`):** giữ nguyên **`BLOCKED`** cho đến khi Stage 4.9 hoàn tất `3.126 / 3.126` bài.

## M1-S49-WAVE3-AND-M2M3M4-HARDENING-20261210 — Stage 4.9 Đợt 3 (847/3.126 bài), Gia cố M2/M3/M4, Kiểm toán hậu M1 & Chuẩn hóa báo cáo LaTeX (2026-12-10)

- **Trạng thái (`AGENTS.md §5.1`):**
  - **Stage 4.9 Production (`outputs/m1_s49_production_v5_20261209/extracted_claims.jsonl`):** `EXECUTED` (đang chạy tiếp — cộng dồn Đợt 1–3 đạt **`847 / 3.126` bài (`27,10%`)**, còn **`2.279` bài**; `3.220` claims (`3,80`/bài), `span_verified = 3.171/3.220 (98,48%)`, `strict_ontology_valid = 3.054/3.220 (94,84%)`; 3 bài cached JSON lỗi cú pháp bỏ qua sạch khi resume; dừng sạch do chạm trần miễn phí `500 RPD` của Google API).
  - **Stage 4.10–4.16 Bridge (`src/kg_pipeline/stage_4_10_to_4_16_bridge.py`):** `IMPLEMENTED / TESTED` (`6 passed`) + `EXECUTED (Dev Dry-Run)` trên 367 bài thật (`1.274/1.373` claims vào `FactVersion`, `95` quarantined, `determinism_exact_match = true`, `local_parity_status = PASS`). Kiểm tra mật độ 2-hop/3-hop trên 374 bài thật (12% corpus) cho thấy ngay cả quy tắc chặt của `snapshot.py` đã tạo `87` thực thể `deg>=3`, `215` đường đi 2-hop và `402` đường đi 3-hop ở `S3`.
  - **Gia cố kỹ thuật M2 (`src/drift/crossfit.py`, `src/kge/minibatch.py`, `scripts/s3_backbone.py`, `scripts/s5_drift.py`, `scripts/n1_drift_s3.py`):** `IMPLEMENTED / TESTED` — bổ sung fail-closed `ZERO_MAD`, thống nhất chuẩn Frobenius eq. (24) `||Q^T Q - I||_F / d`, `norm_floor=1e-12`, nhánh nhạy cảm `cosine_estimand` (`centered`/`affine`), `distance_metric="euclidean_l2"`, `rouss_qn_scale()` ($Q_n$), `entity_scores_knn()` theo $\log(1+\text{deg})$, tùy chọn `sparse_adam=True`, sửa lỗi double coin-flip ở `s3_backbone.py` và giao thực thể bền vững rõ ràng ở `s5_drift.py`/`n1_drift_s3.py`.
  - **Mô-đun hỗ trợ M3 (`src/paths/bounded_paths.py`, `src/auditor/semantic_auditor.py`, `tests/test_m3_paths_and_auditor.py`):** `IMPLEMENTED / TESTED` (`7 passed`) — đường đi đơn có hướng 2--3 bước (PCRA) có fallback chính xác về Arm B và bộ kiểm toán ngữ nghĩa ràng buộc bằng chứng (`RETAIN/REPLACE/DECAY/ABSTAIN`).
  - **Sửa lỗi toán học M4 & Đồng bộ báo cáo LaTeX (`src/statistics/two_way_fixed_effects.py`, `reports/report_latex_final/`):** `IMPLEMENTED / TESTED` — tái chiếu chính xác $M_{\text{FE}}$ cho WCR-t bootstrap (Roodman et al. 2019), bậc tự do CRV1 cho nested FE, kiểm chứng chéo với brute-force dummy OLS; bổ sung bảng tách bạch Primary vs Sensitivity (`02_theoretical_foundations.tex`), đối chiếu 4 dòng nghiên cứu quốc tế (`05_discussion_and_defense.tex`) và 11 trích dẫn đã xác minh (`references.bib`).
  - **Kiểm toán hậu M1 ([`docs/audit/2026-12-10_post_m1_full_audit.md`](audit/2026-12-10_post_m1_full_audit.md)):** đã ghi nhận đầy đủ các finding cần xử lý trước khi dựng runner Production cho M4 (`M4-AUD-001/002/003`, `M1-M2-HANDOFF-001`) và danh sách tham số `TO_BE_FROZEN`.
  - **Cổng sản xuất `G1`, `G2`, `G3`, `G4`, `G5`, `W7`:** giữ nguyên `BLOCKED` cho tới khi hoàn tất Stage 4.9 (`3.126/3.126`) và chạy Stage 4.10–4.18 Production.

## M1-S46-PROD-AND-S49-W1-20261210 — Chốt Stage 4.6 Production (3.126 bài INCLUDE), Prompt V5 & chạy Stage 4.9 Production (2026-12-09/10)

- **Trạng thái (`AGENTS.md §5.1`):**
  - **Stage 4.6 Production (`filter_policy_v5` / `AMEND-2026-006`):** `EXECUTED / VERIFIED — PASS` (`5.374/5.374` Tầng 1 v1.2 RESOLVED 100%, `0` PENDING; FNR v1.2 **PASS** `0/200`, cận trên CI 95% Clopper–Pearson `1,8275% <= 2,0%`; đóng băng **`3.126` bài `INCLUDE`**).
  - **Ánh xạ ngày công bố `published_at` (`stage46_include_3126_with_dates.jsonl`):** `EXECUTED / VERIFIED — PASS` (**`3.126/3.126`** resolved, `0` `UNKNOWN`, `0` `OUTSIDE_WINDOW`).
  - **Gold-50 Ontology 2.0 & `PROMPT_TEMPLATE_V5`:** `EXECUTED / VERIFIED` (`50/50` bài, `213` fact chuẩn; `PROMPT_TEMPLATE_V5` đạt `100,0%` `span_verified`, `100,0%` `strict_ontology_valid`, Strict F1 `0.5316`, Relaxed F1 `0.6053`).
  - **Stage 4.9 Production (`outputs/m1_s49_production_v5_20261209/`):** `EXECUTED` (đang chạy dở — đã xử lý cộng dồn **`367 / 3.126` bài (11,74%)**, còn **`2.759` bài**, dừng sạch do chạm trần miễn phí `500 RPD` của Google API).
  - **Stage 4.10 khung mã (`src/kg_pipeline/stage_4_10_exact_span_and_er.py`):** `IMPLEMENTED / TESTED` (`4 passed`, chưa chạy Production).
  - **Cổng `G1`, `G2`, `G3`, `G4`, `W7`:** vẫn `BLOCKED` chờ hoàn tất Stage 4.9 (`3.126/3.126`) và thực thi Stage 4.10–4.18.
- **Đóng băng Stage 4.6 Production (`outputs/m1_s46_production_20261209/`):**
  - Đã duyệt [`amendments/AMEND-2026-006.yaml`](../amendments/AMEND-2026-006.yaml) (`APPROVED`, quyết định `approve_amend_2026_006_s46_v5_and_s49_v5_20261209` trong [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)), cập nhật [`config/tier1_high_recall_lexicon_v1_2.yaml`](../config/tier1_high_recall_lexicon_v1_2.yaml) (`sha256: 96b6655c…`) và báo cáo FNR v1.2 (`sha256: cb83ea7d…`).
  - Manifest [`stage46_production_manifest.json`](../outputs/m1_s46_production_20261209/stage46_production_manifest.json): `8.746` bài (`3.126` `INCLUDED_HUMAN_VERIFIED`, `2.429` `OUTSIDE_DOMAIN`, `416` `NO_RELEVANT_RELATION`, `2.775` `OUTSIDE_DOMAIN_TIER1_VERIFIED`, hậu kiểm 3 tầng `20/20/20`, `decisions_full_sha256: af17a18e…`, `include_queue_sha256: 86ca04a3…`).
- **Phân bố thời gian 100% (`outputs/m1_s46_production_20261209/stage46_include_temporal_profile.json`):**
  - Đã sửa [`scripts/resolve_s46_include_dates_100pct.py`](../scripts/resolve_s46_include_dates_100pct.py) (đọc đủ `retrievals.parquet`, fallback đường dẫn blob, khớp đúng khóa `status == "PASS"` & `day` của `publication_evidence()`): **`3.126/3.126`** resolved (`0` `UNKNOWN`, `0` `OUTSIDE_WINDOW`).
  - Phân bố 3 cửa sổ 6 tháng: `W1 = 984`, `W2 = 1.066`, `W3 = 1.076`.
  - Phân bố 6 quý (`Q1–Q6`): `447 / 537 / 511 / 555 / 521 / 555`.
  - Phân bố 9 kỳ 2 tháng (`B1–B9`): `292 / 356 / 336 / 324 / 369 / 373 / 307 / 402 / 367`.
- **Stage 4.9 Production (`gemini-3.5-flash-lite` + `PROMPT_TEMPLATE_V5`, `prompt_sha256: 3b871e83…`):**
  - Tổng cộng dồn trên [`extracted_claims.jsonl`](../outputs/m1_s49_production_v5_20261209/extracted_claims.jsonl): **`367 / 3.126` bài**, **`1.373` claims** (`3,74` claims/bài), `span_verified = 1.352/1.373 (98,47%)`, `strict_ontology_valid = 1.308/1.373 (95,27%)`.
  - Đã gia cố nhẹ `_extract_json_object` trong [`scripts/run_s49_gemini_smoke_test.py`](../scripts/run_s49_gemini_smoke_test.py) (không đổi prompt/cache_key); `ruff check` PASS.
- **Sao lưu GitHub:** Đã đẩy nhánh `codex/x1-data-pilot` lên `origin/codex/x1-data-pilot` tại commit `773cf5c` (loại trừ `outputs/`, `.env*`, `.venv/`, `data/raw/`, `data/locked_test/`).

## M1-EXPANSION-AND-S49-20261208 — Mở rộng kho dữ liệu (+3.848 bài), triển khai `filter_policy_v5` & chốt prompt S49 `v4b` (2026-12-07/08)

- **Trạng thái (`AGENTS.md §5.1`):**
  - **Luồng 1 (Mở rộng thu thập `GenK` + `VietNamNet`):** `EXECUTED / VERIFIED` (trong workspace độc lập mới, tuân thủ No-API, giữ nguyên bất biến `5.147` raw blobs cũ và `108` blocks `tuoitre_locked`).
  - **Luồng 2 (`filter_policy_v5` / `AMEND-2026-006` + công cụ chấm mù):** `IMPLEMENTED / TESTED` (`AMEND-2026-006.yaml` ở trạng thái `DRAFT_PROPOSED`; chưa chạy Stage 4.6 production; `scientific_status = BLOCKED` chờ kết quả chấm mù FNR `n = 200` và hàng đợi Tầng 1).
  - **Luồng 3 (S49 Dev `gemini-3.5-flash-lite` + Gold-50 Ontology 2.0):** `EXECUTED (Dev)` trên 20 bài Dev; chấm Gold-50 giữ `GOLD_ONTOLOGY_PENDING`.
- **Luồng 1 — Kết quả mở rộng dữ liệu & hợp nhất (`outputs/m1_s45_expansion_full_20261208/`):**
  - Cập nhật [`config/sources.yaml`](../config/sources.yaml) (`1.1.0`) và [`config/stage_4_3.yaml`](../config/stage_4_3.yaml) (`1.1.0`, giữ nguyên `tuoitre_locked`); đăng ký quyết định `approve_s43_expansion_crawl_genk_vietnamnet_v1_20261207` và `approve_s43_expansion_wave2_2000_20261207`.
  - Đợt 1 (`outputs/s43_expansion_20261207/`): `2.348/2.350` HTTP 200 (`2.314` PASS parser). Đợt 2 (`outputs/s43_expansion_wave2_20261207/`): `1.500/1.500` HTTP 200 (`0` lỗi, `1.480` PASS parser).
  - Hợp nhất toàn kho ([`tier1_diagnostic_report.json`](../outputs/m1_s45_expansion_full_20261208/workspace/tier1_diagnostic_report.json)): **`8.746` body duy nhất** (`0` trùng exact-body; `3.427` VnExpress + `1.525` Tuổi Trẻ + `2.331` GenK + `1.463` VietNamNet), gồm **`5.365` bài khớp Tầng 1** và **`3.381` bài ngoài Tầng 1**. Đã tính sẵn **`1.576` cặp song sinh `shingle_5_jaccard >= 0.90`** (`0` chéo nguồn) trong `twin_pairs_ge_090.jsonl`.
- **Luồng 2 — Triển khai `filter_policy_v5` & đóng gói chấm mù:**
  - Tạo [`config/tier1_high_recall_lexicon_v1.yaml`](../config/tier1_high_recall_lexicon_v1.yaml), [`config/filter_policy_v5.yaml`](../config/filter_policy_v5.yaml), dự thảo [`amendments/AMEND-2026-006.yaml`](../amendments/AMEND-2026-006.yaml); cập nhật [`src/kg_pipeline/stage_4_6.py`](../src/kg_pipeline/stage_4_6.py) (`OUTSIDE_DOMAIN_TIER1_VERIFIED`, `connected_components`, `stage46_membership_audit_v2`) và [`src/kg_pipeline/acceptance_runner.py`](../src/kg_pipeline/acceptance_runner.py).
  - Nâng cấp [`scripts/stage46_adjudication_html.py`](../scripts/stage46_adjudication_html.py) (`--mode queue --blind`), viết [`scripts/evaluate_s46_fnr_200.py`](../scripts/evaluate_s46_fnr_200.py) & [`scripts/merge_stage46_blind_exports.py`](../scripts/merge_stage46_blind_exports.py), và đóng gói **6 gói ZIP chấm mù** (`~10,1 MB`) tại `outputs/review_packs_20261208/`.
- **Luồng 3 — S49 Dev (`gemini-3.5-flash-lite`) & Gold-50:**
  - Đăng ký nhánh Google Generative Language (`register_s49_hosted_llm_gemini_35_flash_lite_v1_20261207`); `prompt_dev10_v4b` (`SHA-256: 9e8a1dbe…`) trên 20 bài Dev đạt **`20/20` HTTP 200**, **`2,4` claims/bài**, **`97,9%` span_verified**, **`95,8%` strict_ontology_valid**, phủ **`8/11` loại quan hệ**.
  - Đã tạo [`scripts/migrate_gold_v11_to_v20.py`](../scripts/migrate_gold_v11_to_v20.py) (`104` dòng auto `EXACT_1_TO_1` + `NO_FACT`, `64` dòng `MANUAL_RELABEL`, `50` bài `developed_by`) và [`scripts/run_s49_batch_extract.py`](../scripts/run_s49_batch_extract.py).
- **Kiểm chứng WSL (`/home/ducan/.venv-evolving-kg/bin/python`) & Sao lưu:**
  - `pytest tests/kg_pipeline/test_stage46_*.py`: **`44 passed`** (`42` cũ + `2` mới cho v5); `pytest tests/scientific/`: **`51 passed`**; `verify_w1 --ci`: **PASS**; `verify_g1 --ci --code-checks`: **`4 passed`**; `verify_w7 --ci`: **PASS**; `ruff check`: **PASS**.
  - Đã xuất Git bundle di động `outputs/backups/evolving-kg-drift_20261208.bundle` (`SHA-256: 729EBBD6…`).

## M1-STATUS-20261205 — Trạng thái hiện tại (đối chiếu repo ngày 2026-12-05)

Mục này tổng hợp hồ sơ đã có, không chạy stage nào và không đổi quyết định hay gate. Nhánh `codex/x1-data-pilot`, commit `7a7bfcf`.

| Hạng mục | Trạng thái | Còn thiếu |
|---|---|---|
| Stage 4.3 | Đã khóa, không chạy lại | — |
| Stage 4.4 + Gate A (`m1_s44_parser_v3_02`) | `EXECUTED / VERIFIED` PASS | — |
| Stage 4.5 (`m1_s45_parser_v3_01`) | `EXECUTED / VERIFIED` PASS | — |
| Stage 4.6 (`m1_s46_ready_08`, policy v4) | `TECHNICAL_PREFLIGHT_PASS`, `scientific_status=BLOCKED`, chưa chạy producer | Review nội dung của người (`content_reviews = 0`), xác nhận modality (~41 bài), `acceptance_audit`, execution approval |
| Stage 4.9 pilot hosted LLM (S49) | Đã đăng ký, adapter đã viết, chưa gọi API thật | Smoke test 1 bài; chuyển gold sang Ontology 2.0 (`GOLD_ONTOLOGY_PENDING`; bảng ánh xạ 1.1→2.0 đã khóa ở `968e0ac`) |
| G1, G2, M2/M4 production | `BLOCKED` | Phụ thuộc M1 |

**Việc sau mục S49 ngày 04/12 chưa được ghi ở các mục dưới:**

- [M1-S46-READY-08](audit/M1-S46-READY-08/REPORT.md): đóng `S46-IMPL-06`, đăng ký policy v4, preflight kỹ thuật; `ready_04`–`07` bị thay thế. Báo cáo ghi `39 passed` và Ruff PASS tại thời điểm đó.
- Rubric v2 và hai mẫu phiếu (content, modality) ở [M1-S46-RUBRIC-V2-01](audit/M1-S46-RUBRIC-V2-01/rubric_v2.md); commit `7a7bfcf` thêm CLI span / verify-hash / check-modality.
- Hai bản AI advisory cho 60 bài: [CALIBRATION-REVIEW-02](audit/M1-S46-AI-CALIBRATION-REVIEW-02/SUMMARY_V2.md) và [CROSSCHECK-02](audit/M1-S46-AI-CROSSCHECK-02/README.md). Không phải nhãn người, không dùng cho production.
- Gói review cho R01 đã đóng: `outputs/m1_s46_r01_review_pack/m1_s46_r01_calibration_60.zip` (04/12 23:52). Chưa thấy phiếu nộp lại trong `outputs/` hoặc `data/`.

**Rủi ro cần xử lý:**

1. `CROSSCHECK-02` yêu cầu commit bản AI **trước** khi người review bắt đầu: đã khóa ở commit `2545426` (cùng `CALIBRATION-REVIEW-02`), khi template còn `0/60` phiếu.
2. Các commit của nhánh (48 trước đợt này) chỉ có ở máy cục bộ; nhánh hiện tại chưa có trên remote. Artifact ngoài Git trong `outputs/` chưa thấy ghi nhận sao lưu độc lập.
3. 60 bài hiệu chuẩn không thay cho review toàn hàng đợi `4.952` body.

**Kiểm chứng ngày 05/12:** `python -m ruff check --no-cache .` PASS (Python 3.11.9). `pytest` **không chạy được**: Windows Application Control chặn DLL của module `select`.

## M1-S49-HOSTED-PILOT-REG-01 — Đăng ký pilot S49 (Meta Muse Spark 1.3 Contributor) & `MetaResponsesAdapter` — 2026-12-04

- **Trạng thái: REGISTERED / IMPLEMENTED / TESTED (offline); chưa gọi API thật (`network_requests: 0`).**
- **Đăng ký:** Đã nối thêm `register_s49_hosted_llm_muse_spark_v1_20261204` vào [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl) (`depends_on`: `approve_hosted_llm_claim_proposer_v1_20261204`, `clarify_hosted_llm_provider_agnostic_v1_20261204`); đổi tên & cập nhật [`configs/s49_dev_hosted_extractor_pilot_v1.yaml`](../configs/s49_dev_hosted_extractor_pilot_v1.yaml) và [`docs/audit/S49-DEV-HOSTED-01/REGISTRATION.md`](audit/S49-DEV-HOSTED-01/REGISTRATION.md).
- **Ràng buộc khóa cứng:** Chỉ 1 model `muse-spark-1.3-contributor` (`https://api.meta.ai/v1/responses`), chế độ Contributor (chỉ gửi bài công khai/hướng dẫn/ontology/schema; cấm gửi nhãn gold, nhãn review, `data/locked_test/`, secret), trần `30 USD` (cảnh báo `80%`, dừng `100%`), `max_output_tokens: 4096`, `max_retries: 2`, không dựa `temperature`, phương án `NO-GO` theo thứ tự (i) Muse đề xuất + người xác nhận / (ii) amendment + gold mới.
- **Adapter & test offline:** Triển khai `MetaResponsesAdapter` (`src/kg_pipeline/meta_responses_adapter.py`) đọc `META_LLM_API_KEY` từ biến môi trường (không đọc `.env`), cache bất biến có hash, log `usage` + `usd_cost`, unit test offline (`tests/kg_pipeline/test_meta_responses_adapter.py`, `network_requests: 0`).
- **Điểm chặn tiếp theo:** Chờ người dùng nạp `META_LLM_API_KEY` vào `.env` để chạy **Q6 Bước 1 (smoke test 1 bài Dev)**; bước chấm gold giữ trạng thái **`GOLD_ONTOLOGY_PENDING`** cho tới khi chuyển nhãn gold X1 sang Ontology 2.0.

## M1-S49-HOSTED-LLM-DECISION-01 — Cho phép hosted LLM qua API với vai trò "đề xuất claim" (Stage 4.9) — 2026-12-04

- **Trạng thái: DECIDED / REGISTERED; chưa triển khai, chưa gọi API, chưa chạy pilot S49.** Quyết định `approve_hosted_llm_claim_proposer_v1_20261204` (append-only; giữ prefix 133.097 byte / SHA-256 `5da5297b…`); sửa [`data_pipeline_spec.md` §23](data_pipeline_spec.md) (SHA-256 LF `c5d7dfc0…`). `network_requests: 0`.
- **Không giới hạn nhà cung cấp/model:** quyết định làm rõ `clarify_hosted_llm_provider_agnostic_v1_20261204` (prefix 135.185 byte / `23a59023…`; §23 SHA-256 LF `2dc3b272…`) duyệt theo vai trò + điều kiện, không theo tên model; mỗi lần chạy vẫn phải ghi provider + model ID chính xác trước khi gọi.
- **Phạm vi:** hosted LLM chỉ đề xuất candidate claim + evidence span từ body đã khóa hash. Không dùng cho thu thập, lọc corpus Stage 4.6, phân giải thực thể, chuẩn hóa thời gian, phân xử, gán gold hoặc quyết định gate. Quy tắc no-API cho thu thập (§2) giữ nguyên.
- **Điều kiện:** đăng ký trước khi gọi (model ID chính xác, prompt, schema, cấu hình giải mã, trần ngân sách); cache request/response bất biến có hash và rebuild chỉ từ cache; không dựa vào `temperature = 0`; claim chỉ vào FactVersion khi extractor đã qua Stage 4.13 trên gold độc lập hoặc có người xác nhận từng claim; chọn model chỉ trên Dev, gold chấm một lần cho mỗi arm đã đóng băng; chỉ gửi nội dung bài công khai; API key chỉ trong `.env`.
- **Còn mở:** chuyển gold sang Ontology 2.0 (`GOLD_ONTOLOGY_PENDING`); review 60 bài hiệu chuẩn; sao lưu độc lập. (Đăng ký pilot đã cập nhật sang [`configs/s49_dev_hosted_extractor_pilot_v1.yaml`](../configs/s49_dev_hosted_extractor_pilot_v1.yaml) ở mục `M1-S49-HOSTED-PILOT-REG-01`).

## M1-S46-DECISIONS-01 — Chốt hợp đồng review, text-primary, policy v3 và AI advisory — 2026-12-04

- **Trạng thái: DECIDED / REGISTERED; chưa triển khai các sửa mới, chưa chạy Stage 4.6.** [Quyết định và bàn giao](audit/M1-S46-DECISIONS-01/DECISIONS_AND_HANDOFF.md), [Bốn quyết định](audit/M1-S46-DECISIONS-01/decisions.json), [Biên nhận append](audit/M1-S46-DECISIONS-01/registration_receipt.json).
- **Đã chốt theo ủy quyền người dùng:** resolved content review (kể cả bài loại) cần đọc toàn văn, lý do và span thật; duyệt text_primary_scope_v1 cho run mới với bằng chứng DOM/raw (không tự loại bốn ID); duyệt policy v3 theo hash cho chuẩn bị; AI chỉ tư vấn, không thành gold/reviewer người/nhãn production. Rubric v2 dùng tiêu chí hoàn tất quy trình; không tự thêm ngưỡng kappa/accuracy.
- **Kiểm chứng:** chạy lại script audit do người dùng cung cấp: 4.957 body khớp hash, 60 bài giữ nguyên, 124 span AI khớp; append 4 dòng quyết định, bảo toàn prefix 125.711 byte / SHA-256 `21d2d38f71a7501f6c2278a3e395816b820fc0c0c1400f3cd457a320ad1c48c9`. `network_requests: 0`.
- **Agent tiếp theo:** triển khai schema review/export resolved–pending và công cụ span; rubric v2; policy v4 cho modality; sửa prepare bỏ parent/approval hardcode; test và dựng gói mới trên `m1_s45_parser_v3_01`, dừng tại technical preflight. Runtime config/baseline vẫn chưa cập nhật theo quyết định mới; không coi finding đã RESOLVED.
- **Còn mở:** người review thật và lịch sử tiếp xúc AI; nghiệm thu bốn media theo quy tắc chung; đích sao lưu độc lập; audit accepted/rejected và execution approval. Tệp/locator HANDOFF-V3-02 vẫn VERIFIED trong phạm vi vật lý. 60 bài hiệu chuẩn chưa thay review toàn hàng đợi 4.952 body.

## M1-S46-HANDOFF-V3-02 — Đóng finding `S46-HANDOFF-01` (sửa locator bàn giao hàng đợi review Stage 4.6) — 2026-12-04

- **Trạng thái:** **`VERIFIED` (`4.957/4.957` body và `60/60` bài hiệu chuẩn mở được trực tiếp và khớp SHA-256 trong `outputs/m1_s44_parser_v3_preexec_01/workspace`; `network_requests: 0`; chưa chạy Stage 4.6).** [Báo cáo](audit/M1-S46-HANDOFF-V3-02/REPORT.md), [Manifest bàn giao](audit/M1-S46-HANDOFF-V3-02/handoff_manifest.json), [Lô hiệu chuẩn 60 bài v3_02](audit/M1-S46-HANDOFF-V3-02/calibration_batch_60_v3_02.jsonl).
- **Khắc phục:** Giữ nguyên 3 tệp cũ ở `M1-S45-PARSER-V3-REPLAY-01`, phát hành phiên bản mới với `body_file = runs/m1_s44_parser_v3_02/<body_blob_relative_path>` từ `body_variants.parquet`; giữ nguyên partition `4.952` eligible + `1` ngoài cửa sổ + `4` blocked = `4.957` body và đúng `60` bài hiệu chuẩn (không chọn lại mẫu, nhãn trống).

## M1-S45-PARSER-V3-REPLAY-01 — Thực thi & Nghiệm thu ngữ nghĩa Stage 4.5 trên `m1_s44_parser_v3_02` — 2026-12-03

- **Trạng thái:** **`EXECUTED / VERIFIED — PASS` (Stage 4.5; `network_requests: 0`; dừng trước Stage 4.6 production).** [Báo cáo](audit/M1-S45-PARSER-V3-REPLAY-01/REPORT.md), [Nghiệm thu ngữ nghĩa](audit/M1-S45-PARSER-V3-REPLAY-01/semantic_verification_summary.json), [Ánh xạ lô 60 bài](audit/M1-S45-PARSER-V3-REPLAY-01/calibration_batch_60_v2_to_v3_mapping.jsonl).
- **Thực thi & đối chiếu `m1_s45_exec_01`:** Run con `m1_s45_parser_v3_01` (parent `m1_s44_parser_v3_02`, `stage_4_5_dedup_policy_v4`, quyết định `approve_stage_4_5_m1_s45_parser_v3_01_v2`): `evaluate_stage_4_5_readiness = PASS` (`0` blocker), **`4.957` cụm** (`cluster_membership_sets_exact_match = true`), **`1.608` cặp near-dup** (`near_dup_pairs_and_scores_exact_match = true`), **`218` cạnh lineage** (`4` `ATTESTED`, `0` `is_syndicated_copy` khác null), `parent_tables_immutable = true`.
- **Bàn giao hàng đợi review Stage 4.6 (chưa chạy 4.6):** `4.952` eligible (`4.948` + `4` longform đã xác minh) + `1` ngoài cửa sổ + `4` `TITLE_SAPO_ONLY` blocked = `4.957` body; ánh xạ đủ `60/60` bài của lô hiệu chuẩn v2 sang ID mới (không chọn lại mẫu).

## M1-S44-PARSER-V3-EXEC-01 — Thực thi & Nghiệm thu độc lập Stage 4.4 (`m1_s44_parser_v3_02`) — 2026-12-03

- **Trạng thái:** **`EXECUTED / VERIFIED — PASS` (Stage 4.4 & Gate A; `network_requests: 0`; dừng trước Stage 4.5/4.6).** [Báo cáo](audit/M1-S44-PARSER-V3-EXEC-01/REPORT.md), [Nghiệm thu 9 hạng mục](audit/M1-S44-PARSER-V3-EXEC-01/verification_summary.json), [Gate A](audit/M1-S44-PARSER-V3-EXEC-01/gate_a_report.json), [Ánh xạ 5.147 ID](audit/M1-S44-PARSER-V3-EXEC-01/old_to_new_id_mapping.jsonl).
- **Baseline LF & run khóa khoa học:** Đăng ký `config_baseline_inventory_lf_v4` (`approve_config_baseline_inventory_lf_v4`, chỉ `config/schema.yaml` CRLF→LF khớp nội dung 100%); khởi tạo `m1_s44_parser_v3_02` (`scientific_locked = true`, `FROZEN`, `17c8674f…`; giữ nguyên `m1_s44_parser_v3_01`).
- **Kết quả thực thi & đối chiếu `m1_gate_a_run_01`:** `inventory --verify-inputs --tuoitre-parser-version tuoitre_parser_v3` đạt exit 0; Gate A **`PASS`**; `5.147/5.147` membership ánh xạ 1–1 (`join_key` duy nhất); `5.205/5.205` retrieval giữ nguyên (`0` sai khác); `0` thay đổi `body_text_sha256`; khớp phiên bản `html_body_extract_v2+tuoitre_parser_v3` giữa Parquet và `input_lock.json`; duy nhất `4` ca longform chuyển sang `VERIFIED_EMAGAZINE_REGION` (`remaining_hold_count = 0`, giữ `MISSING_TITLE`/`MISSING_SAPO`); `4` ca `TITLE_SAPO_ONLY` giữ nguyên; `0` lỗi FK; `6/6` bảng lịch sử `m1_gate_a_run_01` bất biến.

## M1-S44-PARSER-V3-PREEXEC-01 — Gói chuẩn bị & Preflight Replay Stage 4.4 (`tuoitre_parser_v3`) — 2026-12-03

- **Trạng thái:** **`PREPARED_PREFLIGHT_COMPLETE` (dừng trước Stage 4.4 production; `network_requests: 0`; chưa chạy Stage 4.4/4.5/4.6).** [Báo cáo](audit/M1-S44-PARSER-V3-PREEXEC-01/REPORT.md), [Manifest phạm vi](audit/M1-S44-PARSER-V3-PREEXEC-01/input_scope_manifest.json), [Preflight](audit/M1-S44-PARSER-V3-PREEXEC-01/preflight.json), [Lệnh thực thi](audit/M1-S44-PARSER-V3-PREEXEC-01/execution_command.md), [Kế hoạch nghiệm thu](audit/M1-S44-PARSER-V3-PREEXEC-01/replay_verification_plan.md).
- **Workspace sạch từ `8a1fa89` (`outputs/m1_s44_parser_v3_preexec_01/workspace/`):** 100% LF (`crlf: 0`), `code_fingerprint_lf = befaae24…`, `source_lock = PASS`, `reconcile_stage_4_3 = PASS (5/5)`, `5.147` tệp raw strict (`3.618` VnExpress + `1.529` Tuổi Trẻ), CLI có cờ `--tuoitre-parser-version`, run `m1_s44_parser_v3_01` đã khởi tạo (`a9e72dd3…`), `tables/` rỗng.
- **Lưu ý chặn khóa khoa học (`--scientific-locked`):** `config_approval_inventory = PROPOSED_UNFROZEN` trên checkout LF sạch vì `config_baseline.json` trong `8a1fa89` khóa hash CRLF cũ của `config/schema.yaml`; cần phê duyệt baseline LF mới trước khi chạy `--scientific-locked`.

## M1-S46-PARSER-V3-INTEGRATION-01 — Tích hợp `tuoitre_parser_v3` vào `inventory.py` và kiểm thử xuyên pipeline — 2026-12-03

- **Trạng thái:** **`IMPLEMENTED / TESTED` (`52 passed`: 46 `test_inventory.py` + 6 `test_tuoitre_parser_v3_and_calibration.py`, `ruff check` PASS; chưa chạy lại Stage 4.4/4.5 hay Stage 4.6 production; `network_requests: 0`).** [Báo cáo tích hợp](audit/M1-S46-PARSER-V3-INTEGRATION-01/REPORT.md), [Báo cáo EXEC-01](audit/M1-S46-CALIBRATION-EXEC-01/REPORT.md), [Đề xuất phạm vi văn bản](audit/M1-S46-CALIBRATION-EXEC-01/text_primary_scope_proposal.md).
- **Tích hợp & kiểm thử artifact thực tế:** Đã nối `tuoitre_parser_version` từ `cli.py` (`--tuoitre-parser-version`, mặc định `tuoitre_parser_v2`) → `run_inventory()` → `extraction_cache` (3-tuple) → `extract_body_for_source()` → `_extract_tuoitre_for_inventory()` → `body_variant_id`, `body_variants.parser_version` và `inputs/input_lock.json["body_parser_version"]`; từ chối fail-closed phiên bản không hỗ trợ. Test chạy thực tế `run_inventory` và CLI đọc Parquet + `input_lock.json` xác nhận khớp phiên bản, khớp FK, giữ HOLD ở v2 và giải phóng HOLD kèm `VERIFIED_EMAGAZINE_REGION` + `MISSING_TITLE`/`MISSING_SAPO` ở v3. Lưu ý: `active_parser_version` áp dụng toàn bộ bộ trích xuất nên replay Stage 4.4/4.5 phải đối soát ánh xạ ID trên toàn bộ đầu ra.
- **Đính chính tác động:** Văn bản và `body_text_sha256` không đổi trên phép đối chiếu 1.529 membership Tuổi Trẻ (`4` ca khớp `sp-detail-content`); ảnh hưởng tới `body_variant_id`, cụm, near-duplicate và lineage chưa được nghiệm thu qua pipeline Stage 4.4/4.5 tích hợp.
- **Phụ thuộc ngoài mã đang chờ:** (1) Người review thứ nhất/thứ hai cho 60 bài v2; (2) Đường dẫn ổ đĩa/kho sao lưu độc lập; (3) Phê duyệt chính thức `text_primary_scope_v1`.

## M1-S46-CALIBRATION-PREP-04 — Lô hiệu chuẩn v2 đủ 18 tháng, đường xử lý 8 ca body và commit hồ sơ — 2026-12-03

- **Trạng thái:** **`PREPARED_AWAITING_HUMAN_REVIEW_AND_BACKUP` (`network_requests: 0`, chưa chạy Stage 4.4/4.5/4.6 production, chưa tăng thu thập dữ liệu).** [Báo cáo](audit/M1-S46-CALIBRATION-PREP-04/REPORT.md), [Lô v2 đủ 18 tháng](audit/M1-S46-CALIBRATION-PREP-04/calibration_batch_60_v2_manifest.json), [Rubric v1](audit/M1-S46-CALIBRATION-PREP-04/calibration_review_rubric_v1.md), [Phương án 8 ca body](audit/M1-S46-CALIBRATION-PREP-04/eight_body_cases_plan.md).
- **Lô hiệu chuẩn v2 (`60` body):** Phủ đủ **`18/18` tháng (`2025-03`–`2026-08`)**, `15` body × `4` tầng (`source × keyword_matched`), `SHA-256: 6f1e8f63…`. Nhân lực review: **`0/60`** (`NOT_STARTED_AWAITING_HUMAN_REVIEWERS`, không tự điền nhãn/reviewer bằng AI; chưa có số đo thời gian thực tế).
- **8 ca body chặn `audit["pending"] == 0`:** 4 longform có phương án `tuoitre_parser_v3` ở upstream (`sp-detail-content`, giữ `title/sapo = null`); 4 `TITLE_SAPO_ONLY` xác nhận 4/4 là `NON_TEXT_PRIMARY_MEDIA` (`5`–`238` ký tự + `1`–`6` ảnh, [title_sapo_4_html_audit.json](audit/M1-S46-CALIBRATION-PREP-04/title_sapo_4_html_audit.json)), cần quyết định phạm vi nghiên cứu riêng.
- **Tình trạng sao lưu:** Toàn bộ hồ sơ audit đã được commit có kiểm soát; artifact ngoài Git (`runs/m1_gate_a_run_01`, `runs/m1_s45_exec_01`, `document_bundle.json`) hiện mới nằm cục bộ trong `outputs/` và **chưa có bản sao lưu độc lập ngoài thư mục làm việc**.

## M1-S46-REVIEW-READINESS-03 — Thu hẹp parser v3, chứng minh tái lập checkout LF sạch và khóa lô hiệu chuẩn 60 body — 2026-12-03

- **Trạng thái:** **`IMPLEMENTED / TESTED` + `CLEAN_LF_CHECKOUT_PREFLIGHT_VERIFIED` (chưa EXECUTED Stage 4.6 production; `network_requests: 0`; chưa tăng thu thập dữ liệu).** Commit mã/test/policy: `c50c08b`, `c689e10`. [Báo cáo](audit/M1-S46-REVIEW-READINESS-03/REPORT.md), [Biên nhận checkout LF sạch](audit/M1-S46-REVIEW-READINESS-03/clean_lf_checkout_receipt.json), [Lô hiệu chuẩn 60 body](audit/M1-S46-REVIEW-READINESS-03/calibration_batch_60_manifest.json).
- **Thu hẹp parser v3 & đồng bộ đóng gói:** Nhánh VnExpress bắt buộc đủ cặp `meta.pubdate` + `meta.its_publication` khớp UTC; nhánh JSON-LD chỉ fallback khi lỗi `"Invalid control character"` và canonical khớp; `prepare_stage46_package.py` xác minh `filter_policy_v3.yaml == default_policy()` và chặn mismatch. **`33 passed` (`35.89s`)**, **`ruff check --no-cache .` PASS**; chẩn đoán chỉ đọc trên 5.147 membership: `5.147 PASS` (`16/16` ca mục tiêu, `0` thay đổi ngoài 16 ca).
- **Tái lập checkout LF sạch (`m1_s46_ready_03_lf`):** Giải nén `git archive c689e10` (`crlf: 0`), khôi phục bản sao vật lý artifact ngoài Git, preflight đạt `technical_status=PASS`, `scientific_status=BLOCKED` (`producer_code_fingerprint_sha256_lf = d7720d89…`, `input_manifest_sha256_lf = 0bd9cd5e…`), giữ nguyên `m1_s46_ready_02`.
- **Hàng đợi 3 nhánh & lô hiệu chuẩn 60 body:** `4.948` eligible (`2.598` kw=true, `2.350` kw=false, `0` null) + `1` ngoài cửa sổ + `8` blocked = `4.957` body. Khóa lô hiệu chuẩn 60 body (`SHA-256: 861ca5fe…`, 4 tầng × 15 body, không AI prelabel). **Phụ thuộc còn lại:** nhân lực review thực tế và 8 ca body pending chặn `audit["pending"] == 0`.

## M1-S46-REMEDIATION-02 — Parser ngày công bố v3, kiểm chứng DOM 4 ca longform và hàng đợi review nội dung — 2026-12-03

- **Trạng thái:** **`IMPLEMENTED / TESTED` (chưa EXECUTED Stage 4.6 production; `network_requests: 0`; chưa tăng thu thập dữ liệu).** Đã có hai commit từ đợt trước (`87ce410` mã/test/config, `a88ec09` hồ sơ audit). Không sửa hash trong gói `m1_s46_ready_02`; fingerprint mã mới `672d9ae2…`. [Báo cáo](audit/M1-S46-REMEDIATION-02/REPORT.md), [Đối soát v2 (0 null `source_id`)](audit/M1-S46-REMEDIATION-02/reconciliation_records_v2.json), [Trước/sau 5.147 membership](audit/M1-S46-REMEDIATION-02/parser_before_after_5147.json).
- **Parser `publication_content_review_v3` (`src/kg_pipeline/stage_4_6.py`, `config/filter_policy_v3.yaml`):** Hỗ trợ `<meta property="article:published_time">` (Tuổi Trẻ khi JSON-LD lỗi ký tự điều khiển và canonical khớp; vẫn chặn JSON-LD trùng khóa) và `<meta itemprop="datePublished" name="pubdate">` đối chiếu thời điểm thực UTC với `<meta name="its_publication">` (VnExpress); không dùng `dateModified`/`lastmod`. Kết quả: **`31 passed` (`42.82s`)**, **`ruff check --no-cache .` PASS**; chẩn đoán chỉ đọc trên 5.147 membership đạt **`5.147 PASS`** (`5.146` trong cửa sổ, `1` ngoài cửa sổ tháng 09/2026; **`16/16` ca mục tiêu giải quyết**, **`0` thay đổi ngoài 16 ca**).
- **4 ca longform (`UNVERIFIED_ARTICLE_REGION_HOLD`) & 4 ca `TITLE_SAPO_ONLY`:** Cả 4/4 longform dùng cùng container `div.detail-content.contentOuter.sp-detail-content` (`21`–`36` `<p>` sạch, `0` bài khác dùng bố cục này; `h1`/`sapo` nằm ở ảnh cover). Tiếp tục giữ `HOLD / PENDING` cho đến khi có phương án nâng parser upstream; 4 ca `TITLE_SAPO_ONLY` tiếp tục `PENDING`. [Hồ sơ DOM](audit/M1-S46-REMEDIATION-02/longform_dom_audit.json).
- **Hàng đợi review nội dung thực tế:** Tách 4.957 body variants thành **`4.949` đủ điều kiện review** ([review_eligible_queue.jsonl](audit/M1-S46-REMEDIATION-02/review_eligible_queue.jsonl), giữ nguyên toàn bộ `2.354` ca không khớp từ khóa) và **`8` ca còn bị chặn bằng chứng body** ([review_blocked_evidence_queue.jsonl](audit/M1-S46-REMEDIATION-02/review_blocked_evidence_queue.jsonl)); không tự điền nhãn khoa học hay giả tên reviewer.

## M1-S46-PREEXEC-01 — Stage 4.6 đã chuẩn bị, dừng trước thực thi theo chỉ đạo — 2026-12-03

- **IMPLEMENTED / TESTED + TECHNICAL_PREFLIGHT_PASS; chưa EXECUTED/VERIFIED production Stage 4.6.** Run hiện hành `m1_s46_ready_02`, workspace `outputs/m1_s46_preexec_01/workspace`; input SHA-256 `f821f42e…`, code fingerprint `5cea5286…`. Preflight trên 5.147 membership / 4.957 body variants PASS kỹ thuật; **scientific readiness BLOCKED** vì có 0 review nội dung hoàn tất và chưa audit accepted/rejected. Không cấp execution approval, thư mục output tables rỗng, 0 request mạng. [Báo cáo](audit/M1-S46-PREEXEC-01/REPORT.md), [Preflight](audit/M1-S46-PREEXEC-01/ready_02/preflight.json), [Review queue](audit/M1-S46-PREEXEC-01/review_queue.jsonl).
- **Quy tắc đã chốt trực tiếp:** ngày công bố có căn cứ theo cửa sổ 01/03/2025–31/08/2026; từ khóa chỉ hỗ trợ; quyết định domain/relation dựa bằng chứng nội dung; thiếu/mâu thuẫn giữ pending. Thêm policy v2, typed contracts, producer và preflight chỉ đọc; kiểm ownership ngày/Article, URL replay Wayback, review hash/span, parent output refs và audit. Bộ hồi quy cuối **91 passed**; Ruff toàn repo PASS; W1 PASS scaffold, G1 4 code tests PASS (không certified scientific G1), W7 exit 0/chưa freeze tag. Schema **14/23 PASS**, 9 bảng downstream BLOCKED.
- **Chẩn đoán dữ liệu hiện hành:** 3.618 VnExpress + 1.529 Tuổi Trẻ; publication 5.131 có căn cứ, 16 pending (5 JSON-LD invalid + 11 missing/unowned), 1 bản ngoài cửa sổ; 2.603 body khớp từ khóa và 2.354 không khớp (không tự loại); 4 HOLD + 4 title/sapo; 1.882/5.205 retrieval có archive metadata, không coi là chứng nhận claim time. Chưa đo relation/entity/path/QA coverage. Ưu tiên làm giàu bằng chứng và review, chưa scale thu thập đại trà. [Profile đã sửa](audit/M1-S46-PREEXEC-01/reviewed_profile/data_profile.json).
- **Bảo toàn:** workspace Stage 4.5 cũ vẫn fingerprint `a3e2e56c…` và giữ output hash; baseline cũ được lưu nguyên byte trước cập nhật baseline phạm vi inventory; decision log append-only. Lưu preflight/profile ban đầu và source zip để đối soát, dùng `ready_02`/`reviewed_profile` làm kết quả mới nhất. Chưa commit; chưa chạy toàn bộ pytest, chưa chứng nhận replay từ clone sạch cho đợt mới. **Đã tạm dừng; không tự chạy Stage 4.6/4.7 hoặc mở G1/G2/Stage 4.11+.**

## M1-S45-EXEC-01 / M1-S46-READINESS-01 — Thực thi Stage 4.5 và kiểm tra khả năng chạy Stage 4.6 — 2026-12-03

- **Stage 4.5: EXECUTED / VERIFIED — PASS** trên run con `m1_s45_exec_01`; đã nối quyết định `approve_stage_4_5_m1_s45_exec_01` cho đúng input manifest `c74ad6b5…` / run manifest `e07130f7…`. Prefix `121744` byte của cả hai decision log giữ nguyên, mỗi tệp chỉ thêm `714` byte. Producer và kiểm độc lập đều PASS: `5.147` membership, `4.957` cụm, `1.608` near-duplicate candidates (`6` chéo nguồn, `1.602` cùng nguồn; tất cả `NO_AUTO_MERGE`), `218` lineage (`4 ATTESTED`, `214 UNKNOWN`, syndication đều null). Parent `5.000/5.000` tệp giữ nguyên hash; schema/input/execution/Gate A PASS trong phạm vi Stage 4.5. [Báo cáo nghiệm thu](audit/M1-S45-EXEC-01/REPORT.md), [Tóm tắt](audit/M1-S45-EXEC-01/execution_summary.json).
- **Stage 4.6:** chưa thực thi; kiểm tra mã tĩnh xác nhận thiếu producer, typed output contracts và rubric lọc vận hành đầy đủ. Đã lập [hồ sơ blocker và phạm vi sửa](audit/M1-S46-READINESS-01/REPORT.md). Không cần request mạng cho bước lọc dữ liệu đã lưu; không mở G1/G2, Stage 4.11 hoặc locked test.

## M1-S45-PREEXEC-01 — Run con bất biến `m1_s45_exec_01`, khóa mã đang nạp và preflight Stage 4.5 — 2026-12-03

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED` + `PREFLIGHT_VERIFIED_AWAITING_EXECUTION_DECISION`** (`0` request mạng; chưa cấp `approve_stage_execution` và chưa chạy Stage 4.5 production; giữ nguyên `m1_gate_a_run_01` (`5.000` tệp khớp SHA-256 `45b9636e…`), `docs/audit/M1-S45-ACTIVATION-01/`, `docs/audit/M1-S45-INPUTS-01/`, `Stage 4.6+`, `G1/G2` và `data/locked_test/`). Commit mã/test: `31cbe9f2bd88d69560efc041bb1bb270a4b68535`. [Báo cáo M1-S45-PREEXEC-01](audit/M1-S45-PREEXEC-01/REPORT.md), [Manifest đầu vào](audit/M1-S45-PREEXEC-01/stage_4_5_inputs_manifest.json), [Chính sách v3](audit/M1-S45-PREEXEC-01/dedup_policy.json), [Rà 6 cặp near-dup](audit/M1-S45-PREEXEC-01/near_dup_review.json).
- **Run con & khóa mã đang nạp ([`run.py`](../src/kg_pipeline/run.py), [`stage_4_5.py`](../src/kg_pipeline/stage_4_5.py), [`acceptance_runner.py`](../src/kg_pipeline/acceptance_runner.py), [`gates.py`](../src/kg_pipeline/gates.py)):** Bỏ hoàn toàn `unlink()`/`superseded/`; Stage 4.5 bắt buộc chạy trong run con (`parent_run_id` qua `verified_run_ancestry()` + `require_gate_a()`) và xuất `stage_4_5_manifest.yaml` riêng; không cho run con fallback về placeholder của run cha. Thêm `loaded_package_fingerprint()` khóa đúng cây mã đang import (`a3e2e56c…`); đồng bộ `68` tệp workspace `src/` từ `31cbe9f` và khởi tạo `m1_s45_exec_01` (`--mode inventory --parent-run m1_gate_a_run_01 --scientific-locked`, `run_manifest.yaml` `e07130f7…`, `FROZEN inventory`).
- **Quyền sở hữu chứng cứ, `is_syndicated_copy=null` & preflight:** Siết [`contracts.py`](../src/kg_pipeline/contracts.py) và [`support_policy.py`](../src/kg_pipeline/support_policy.py) bắt buộc `is_syndicated_copy=null` trên `UNKNOWN`/`UNRESOLVED` và attribution chưa chứng minh syndication; kiểm đủ chuỗi `sv -> retrieval -> raw_blob -> membership -> body_variant -> excerpt`; tách `bodyvariant_095ba022…` thành `2` mục theo từng raw blob (`c0b8e3c7f431`, `c43fedfceb8f`) trong `curated_html_wire_attribution_v3` (`218` mục); làm mềm wording `6/6` cặp chéo nguồn ở `near_dup_review.json` (*"Insufficient evidence to merge as copies across distinct publishers; keep NO_AUTO_MERGE."*). Kết quả kiểm chứng: `9` suite pytest WSL đạt **`92 passed`** (`65,78s`); `ruff`, `verify_w1/g1/w7`: đạt; `evaluate_stage_4_5_readiness(ws, "m1_s45_exec_01")` đạt `schema_status=PASS`, `gate_a_status=PASS`, `lineage_table_state=NOT_CREATED`, chỉ còn blocker `STAGE_4_5_APPROVAL_DECISION_INVALID`; dry-run chỉ đọc `218` mục cho `218` cạnh (`4` `ATTESTED`, `214` `UNKNOWN`, `0` cờ syndication khác `null`); CLI `run-stage` dừng an toàn ở `"Exactly one referenced approval decision required"` (`next_stage_executed=false`).

## M1-S45-ACTIVATION-01 — Chuẩn bị gói đầu vào cho `m1_gate_a_run_01`, chốt chính sách và kích hoạt producer Stage 4.5 — 2026-12-03

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED` (chờ quyết định `approve_stage_execution`)** (`0` request mạng; chưa ghi `approve_stage_execution`, chưa chạy Stage 4.5 production trên `m1_gate_a_run_01`, giữ nguyên đóng `Stage 4.6+`, `G1/G2`, `M1-S45-INPUTS-01` và `data/locked_test/`). [Báo cáo M1-S45-ACTIVATION-01](audit/M1-S45-ACTIVATION-01/REPORT.md), [Manifest đầu vào](audit/M1-S45-ACTIVATION-01/stage_4_5_inputs_manifest.json), [Bàn giao Stage 4.4](audit/M1-S45-ACTIVATION-01/stage_4_4_acceptance.json), [Rà 6 cặp near-dup](audit/M1-S45-ACTIVATION-01/near_dup_review.json).
- **Gói đầu vào `M1-S45-ACTIVATION-01` (`469e346f…`) & chốt chính sách:** Chuyển đủ `5.147` strict memberships / `4.957` body_variants (`4` `HOLD` + `4` `TITLE_SAPO_ONLY`) sang `run_id=m1_gate_a_run_01` (`bb5b4b1d…`), xác minh `244/244` HTML+body span theo byte HTML gốc; chốt `dedup_policy.json` (`STAGE_4_5_LOCKED_POLICY`, `exact_body_sha256_v1` + `shingle_5_jaccard_candidate_v1`, `auto_merge_allowed=false`, `NO_AUTO_MERGE` trên đủ `6/6` cặp chéo nguồn & `1.602` cặp cùng nguồn); phân tách `curated_html_wire_attribution_v2` cho `217` attribution (`9` ảnh + `204` trích dẫn đơn lẻ → `UNKNOWN` không gộp nhóm; `4` dẫn cuối bài `(theo CNBC/Tom's Hardware)` → `ATTESTED` phi-syndicated trên từng `source_version` riêng).
- **Producer, bàn giao Stage 4.4 & kiểm nghiệm ([`stage_4_5.py`](../src/kg_pipeline/stage_4_5.py), [`acceptance_runner.py`](../src/kg_pipeline/acceptance_runner.py), [`gates.py`](../src/kg_pipeline/gates.py)):** Cài đặt `build_stage_4_4_acceptance_report()` (tạo `runs/m1_gate_a_run_01/reports/stage_4_4_acceptance.json` `e9da8de2…` từ `Gate A PASS` + `Stage 4.3 PASS` + `input_lock READY` + `7` Parquet xác minh), `run_stage_4_5()` kèm lưu trữ superseded, kiểm schema phạm vi `STAGE_4_5_REQUIRED_SCHEMA_TABLES` cho Stage 4.5, và kiểm phủ `document_clusters`/FK ở `gates.py`. `6` suite pytest WSL (`52 passed`), `ruff check --no-cache .`, `verify_w1/g1/w7`: đạt; preflight CLI `run-stage --stage 4.5 --phase main` dừng đúng ở `"Exactly one referenced approval decision required"` (`next_stage_executed=false`).

## M1-GATE-A-RUN-01 — Chạy `m1_gate_a_run_01` trên workspace A-005 và kiểm chứng Gate A (`12/12 PASS`) — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`EXECUTED / VERIFIED`** trong phạm vi **`inventory` và Gate A** trên workspace cô lập `outputs/m1_a005_scope_01/workspace/runs/m1_gate_a_run_01` (**`0` request mạng**; **chưa mở Stage 4.5 production, `G1/G2`, `extraction`, `Stage 4.9+` hay `data/locked_test/`**). [Báo cáo M1-GATE-A-RUN-01](audit/M1-GATE-A-RUN-01/REPORT.md), [Khóa phạm vi](audit/M1-GATE-A-RUN-01/scope_lock.json), [Tóm tắt đối soát](audit/M1-GATE-A-RUN-01/summary.json), [Kết quả Gate A](audit/M1-GATE-A-RUN-01/gate_a_report.json), [Ánh xạ 5.147 ID cũ–mới](audit/M1-GATE-A-RUN-01/old_to_new_id_mapping.jsonl).
- **Thiết lập & thực thi CLI (`--scientific-locked` từ commit `bc2969a8…`, `code_fingerprint_sha256 = f571cc53…`, WSL Python `3.11.18` khớp `requirements.lock.txt`):** Nạp `12` cấu hình đã duyệt + `config_baseline_inventory_v2` (`FROZEN` cho `inventory`, `PROPOSED_UNFROZEN` cho `5` mode downstream) + `decision_log.jsonl` + `sources.lock` (`PASS`); giữ `config/llm_adapter.yaml` không cấu hình và loại trừ `4` cấu hình downstream chưa khóa. Chạy tuần tự `init-run` (`bb5b4b1d…`) → `inventory --verify-inputs` (`15/15` bảng Parquet `CREATED`, `input_lock = READY` `4f1cf8b7…`) → `verify --gate A` (`16776c38…`): **`PASS` (`A-001..A-012`: `12/12 PASS`)**; `audit-schema` vẫn `12/22 PASS` (`BLOCKED` ở `10` bảng Stage 4.9+).
- **Đối soát `A-005` & `m1_body_parser_02`:** `stage_4_3_reconciliation` **`PASS` (`5/5`)**; `raw_inventory=5.147` trùng 1-1 `included_raw_blobs.jsonl`, `0/21` blob loại trừ lọt vào bảng (`21/21` vẫn truy được trong log workspace); `retrievals=5.205` trùng `100%` tập strict (`66` blocked thuộc `21` blob bị loại trong lịch sử `5.271`); `document_memberships=5.147`, `body_variants=4.957`, `document_clusters=4.957`, **`body_text_sha256` & `text_char_count` & kiểm tệp trên đĩa sai khác `0`**, bảo toàn đủ **`4` `UNVERIFIED_ARTICLE_REGION_HOLD`** + **`4` `TITLE_SAPO_ONLY`** (ID xoay tất định do `parser_fingerprint_sha256` đổi từ `da552388…` → `f153b4b1…` theo `inventory.py` tại `bc2969a`). Điểm dừng: sẵn sàng chuẩn bị/phê duyệt gói thực thi Stage 4.5 gắn `run_id = m1_gate_a_run_01`.

## M1-A007-BASELINE-01 — Rà toàn bộ cấu hình và khóa baseline phạm vi `inventory` — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (`0` request mạng; không sửa `configs/protocol_v1.yaml` hay `data/manifests/sources.lock.json`; không tạo `config/llm_adapter.yaml` giả; **chưa khởi tạo run mới trên `outputs/m1_a005_scope_01/workspace/`, chưa chạy `inventory`, `Gate A` hay Stage 4.5 production**). [Báo cáo M1-A007-BASELINE-01](audit/M1-A007-BASELINE-01/REPORT.md), [Đối chiếu 17 cấu hình](audit/M1-A007-BASELINE-01/config_review.md), [Lưu baseline cũ](audit/M1-A007-BASELINE-01/config_baseline_ticket_a_v1.json).
- **Đối chiếu 17 tệp `CONFIG_CANDIDATES` & bảo toàn baseline cũ (`03a5af08…`):**
  - Đưa **`12`** tệp đã xác minh vào baseline `inventory`: `3` khớp hash cũ (`stage_4_3.yaml`, `configs/protocol_v1.yaml`, `configs/data.yaml`), `6` chỉ đổi LF/comment A30/lockfile (`sources.yaml`, `filter_policy_v1.yaml`, `corpus_scope.yaml`, `protocol.yaml`, `requirements.lock.txt`, `pyproject.toml`), `3` có tu chính/quyết định (`sources.lock.json` theo `AMEND-2026-001` & `L7`, `ontology.yaml` theo `AMEND-2026-003` & `L34`, `schema.yaml` khóa `12/22` bảng Stage 4.4–4.5). Ghi nhận `config/llm_adapter.yaml: null` trong `unconfigured_optional_files`.
  - **Không phê duyệt đồng loạt `4` tệp downstream còn thiếu quyết định / chứa fixture / placeholder** (`excluded_downstream_unapproved_files`): `config/snapshot_cutoffs.yaml` (`v1-draft`, thiếu cutoffs `2026-01..08`, không có decision), `config/entity_catalog.yaml` (chứa fixture `John Doe`/`Acme Corp` ở dòng `28..32`, không có decision), `configs/kge.yaml` (`TO_BE_FROZEN_W2/W4`) và `configs/statistics.yaml` (`TO_BE_FROZEN_W7`).
- **Tách phạm vi baseline & khóa mới ([`baseline.py`](../src/kg_pipeline/baseline.py), [`run.py`](../src/kg_pipeline/run.py), [`gates.py`](../src/kg_pipeline/gates.py), [`config_baseline.json`](../data/manifests/config_baseline.json), [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl#L60)):**
  - Khóa `config_baseline_inventory_v2` (`baseline_scope="inventory"`, `allowed_modes=["inventory"]`, `baseline_sha256="f12883c7…"`, `approval_file_sha256="4f515c75…"`) kèm dòng `60` `approve_config_baseline_inventory_v2` (giữ nguyên `120.641` byte đầu `e0d2bf67…`). Sửa kiểm `corpus_scope.yaml` hỗ trợ `historical_window.start/end`; thêm `config/llm_adapter.yaml` sẽ tự làm mất `FROZEN` cho tới khi kiểm chứng lại; mọi mode khác `inventory` (`extraction`, `adjudication`, `snapshot`, `kge`, `drift`) trả `PROPOSED_UNFROZEN`.
  - Kiểm chứng: `6` suite pytest WSL (`test_baseline.py`, `test_locked_mode.py`, `test_run_fingerprints.py`, `test_gate_a.py`, `test_gate_history.py`, `test_input_contracts.py`) đạt **`47 passed`** (`121,75s`); `ruff check --no-cache .`, `verify_w1 --ci`, `verify_g1 --ci --code-checks` (`4 passed`), `verify_w7 --ci`, `inspect_source_lock()`, `validate_dependency_lock()`: đạt.

## M1-A005-SCOPE-01 — Chốt tập đầu vào strict (`5.147` / `21`) và chuẩn bị workspace cho A-005 — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`PREPARED / VERIFIED`** trong phạm vi lập hồ sơ chọn phạm vi, sao chép workspace cô lập `outputs/m1_a005_scope_01/workspace/` và đối soát bảo toàn (`0` request mạng; không nới `raw_input_blockers()`; không sửa `replay-01`, `replay-02`, `m1_body_parser_02`, `m1_s43_recovery_01`, `v3.1`, `304/319` Dev hay `data/locked_test/`; **chưa chạy `inventory` và chưa tuyên bố `A-005` hoặc `Gate A` `PASS`**). [Báo cáo M1-A005-SCOPE-01](audit/M1-A005-SCOPE-01/REPORT.md), [Khóa phạm vi](audit/M1-A005-SCOPE-01/scope_lock.json), [Manifest phạm vi](audit/M1-A005-SCOPE-01/scope_manifest.json).
- **Quyết định & danh sách ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl#L59)):** Nối tiếp `m1_a005_scope_01_strict_blob_input_scope_20261202` (dòng `59`, prefix `117.326` byte `86751033…`, hash mới `e0d2bf67…`, `120.641` byte). Xuất [`included_raw_blobs.jsonl`](audit/M1-A005-SCOPE-01/included_raw_blobs.jsonl) (`c1963203…`, `5.147` blob strict) và [`excluded_raw_blobs.jsonl`](audit/M1-A005-SCOPE-01/excluded_raw_blobs.jsonl) (`79103d80…`, `21` blob bất lợi giữ trong hồ sơ loại trừ, không nâng thành `strict`).
- **Bảo toàn & workspace:** `5.147 + 21 = 5.168` blob nguồn (`disjoint`, `0` sót), `5.205 + 66 = 5.271` retrieval (gồm `58` blob strict nhiều retrieval, `0` blob pha trộn lịch sử hợp lệ/thất bại), bảo toàn đủ `4` blob `UNVERIFIED_ARTICLE_REGION_HOLD` + `4` blob `TITLE_SAPO_ONLY`; sao chép khớp SHA-256 `5.147/5.147` blob strict, `28/28` tệp log/`reclassification_decisions.parquet` nguyên bản (không cắt sửa log) và `9/9` tệp Stage 4.3 đã khôi phục. Bước kế tiếp: rà và phê duyệt baseline cho `A-007` trước khi khởi tạo run chính thức kiểm `Gate A`.

## M1-S43-RECOVERY-01 — Khôi phục và đối soát Stage 4.3 (`reconcile_stage_4_3()`) trong workspace cô lập mới — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`EXECUTED / VERIFIED`** trong phạm vi **khôi phục và đối soát Stage 4.3** (`0` request mạng; không chạy lại `src/03b_run_tuoitre_historical_window.py`; không sửa `replay-01`, `replay-02`, `m1_body_parser_02`, `304/319` Dev, `v3.1` hay `data/locked_test/`; **không đồng nghĩa Gate A toàn bộ đạt** và Stage 4.5 production vẫn đóng). [Báo cáo M1-S43-RECOVERY-01](audit/M1-S43-RECOVERY-01/REPORT.md), [Khóa phạm vi](audit/M1-S43-RECOVERY-01/scope_lock.json), [Danh mục artifact](audit/M1-S43-RECOVERY-01/artifact_catalog.json).
- **Khôi phục từ `D:/Downloads/evolving-kg-drift.zip` (`0daf5b1f…`):** Giải nén chọn lọc giữ nguyên byte **`9 / 9`** tệp của `stage4_3_final_20260906T144016Z/` vào `outputs/m1_s43_recovery_01/workspace/data/stage_4_3_runs/stage4_3_final_20260906T144016Z/` (`all_hashes_match=true`, `0` sai lệch).
- **Kết quả `reconcile_stage_4_3()` (`reports/stage_4_3_reconciliation.json`, `SHA-256: 2aee6774…`):** **`PASS` (`5/5` checks)**: `A-4.3-001` (`manifest=PASS; validation=PASS/PASS`), `A-4.3-002` (`8/8` `outputs_sha256` khớp), `A-4.3-003` (`discovered_rows=4692; unique_urls=3344; archive_rows=72`), `A-4.3-004` (`valid_jsonl_lines=245928; invalid_jsonl_lines=0`), `A-4.3-005` (`Tuoi Tre historical block_count=108`).
- **Phần còn lại cho Gate A:** Đã gỡ vướng bằng chứng cho `A-001`; thứ tự kế tiếp là chốt phạm vi xử lý `21` blob bất lợi cho `A-005` → rà và phê duyệt baseline cấu hình cho `A-007` → tạo run mới để xác minh `A-010` và toàn bộ Gate A (trên nền gói dự thảo `M1-S45-INPUTS-01`).

## M1-S45-INPUTS-01 — Chuẩn bị gói đầu vào Stage 4.5 từ `m1_body_parser_02` và ma trận xử lý blocker Gate A — 2026-12-02

- **Trạng thái:** **`DRAFT_UNAPPROVED_NO_EXECUTION_DECISION`** (`ready_for_execution: false`; `0` request mạng; chưa ghi `approve_stage_execution` vào `decisions/decision_log.jsonl`; giữ nguyên đóng `Stage 4.5` production, `Gate A`, `G1/G2`, `Stage 4.9+`, `304/319` Dev, `v3.1`, `replay-01`, `replay-02`, `m1_body_parser_02` và `data/locked_test/`). [Báo cáo M1-S45-INPUTS-01](audit/M1-S45-INPUTS-01/REPORT.md), [Ma trận Gate A](audit/M1-S45-INPUTS-01/gate_a_blocker_matrix.md), [Manifest đầu vào](audit/M1-S45-INPUTS-01/stage_4_5_inputs_manifest.json).
- **Phạm vi & chính sách dự thảo:** Khóa tham chiếu phạm vi **`5.147`** strict memberships (`1.529` `tuoitre_congnghe` + `3.618` `vnexpress_sohoa`; `4.957` `body_variants` / cụm `EXACT_BODY`; bảo toàn `4` `UNVERIFIED_ARTICLE_REGION_HOLD` + `4` `TITLE_SAPO_ONLY`; loại trừ `21` blob bất lợi). Chính sách dự thảo [`dedup_policy.json`](audit/M1-S45-INPUTS-01/dedup_policy.json) (`5da6ad74…`, `auto_merge_allowed=false`, `default_merge_decision="NO_AUTO_MERGE"`) ghi nhận `6` cặp gần trùng chéo nguồn (`Jaccard >= 0,25`) và `1.602` cặp cùng nguồn (`>= 0,80`) chỉ là ứng viên.
- **Hồ sơ copy-origin & Gate A:** Quét chỉ đọc toàn bộ `4.957` biến thể + HTML gốc `.bin` xác nhận **`217`** biến thể có attribution dây/hãng tin (`wire:reuters=99`, `wire:afp=29`, `wire:bloomberg=24`, `wire:ttxvn=17`, …) kèm `body_char_span`, `raw_html_char_span` và `raw_blob_sha256`; **`4.740`** biến thể còn lại giữ `UNKNOWN`. Lập ma trận chi tiết từng blocker `A-001`, `A-005` (`21` blob thu nhận thất bại không biến thành `strict`), `A-006` (`PASS` trên `sources.lock.json`), `A-007` (`config/llm_adapter.yaml` thiếu + `13` config lệch/chưa có trong `config_baseline.json`) và `A-010` (`input_lock.json` `BLOCKED`).

## M1-S45-CONTRACT-02 — Hoàn thiện hợp đồng Stage 4.5 (`document_clusters`, `near_duplicate_candidates`, `lineage_edges`), guard C6 và tách readiness — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (`0` request mạng; `VERIFIED` chỉ đọc tương thích lịch sử trên `m1_body_parser_02`, `replay-02` và `v3.1`; **chưa chạy Stage 4.5 production**; giữ nguyên đóng `Gate A`, `G1/G2`, `Stage 4.9+`, `304/319` Dev, `v3.1`, `replay-01`, `replay-02`, `m1_body_parser_02` và `data/locked_test/`). [Báo cáo M1-S45-CONTRACT-02](audit/M1-S45-CONTRACT-02/REPORT.md), [Đối chiếu hợp đồng Stage 4.5](audit/M1-S45-CONTRACT-02/contract_mapping.md).
- **Quyết định & cập nhật hợp đồng ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl#L58), [`config/schema.yaml`](../config/schema.yaml), [`contracts.py`](../src/kg_pipeline/contracts.py)):**
  - Nối tiếp `m1_s45_contract_02_stage45_contracts_20261202` (dòng `58`, hash `86751033…` trên prefix `113.104` byte `041df5e3…`). Đính chính thuật ngữ tại báo cáo `M1-BODY-QUALITY-01` & `M1-BODY-PARSER-02`: **Stage 4.5 là duplicate clustering + source lineage; claim extraction là Stage 4.9**.
  - Khai báo đầy đủ `document_clusters` (bỏ `raw_source_id`/`duplicate_cluster_id`/`source_lineage_group_id`/`is_syndicated_copy`; bổ sung `canonical_document_id -> document_memberships.membership_id`, `canonical_selection_rule`, `dedup_score`, `algorithm_version`), `near_duplicate_candidates` (chặn `merge_decision="MERGED"` nếu thiếu `STAGE_4_5_LOCKED_POLICY` + `algorithm_version` + `basis_ref`) và `lineage_edges` (mọi cạnh `ATTESTED` / mang nhóm lineage hoặc syndication bắt buộc có `basis_ref` + `rule_version`; thiếu căn cứ giữ `UNKNOWN` + null các cờ lineage). Giữ `nullable: true` ở tầng PyArrow và `allow_historical=True` để đọc nguyên vẹn artifact cũ.
- **Consumer & phân tách Gate A / readiness ([`inventory.py`](../src/kg_pipeline/inventory.py), [`gates.py`](../src/kg_pipeline/gates.py), [`support_policy.py`](../src/kg_pipeline/support_policy.py)):**
  - `inventory.py` phát sinh `canonical_document_id` tất định (`MIN_LEX_MEMBERSHIP_ID_V1`), `dedup_score=None`, `algorithm_version="exact_body_sha256_v1"` và giữ nguyên mọi retrieval, `4` biến thể `UNVERIFIED_ARTICLE_REGION_HOLD`, `4` biến thể `TITLE_SAPO_ONLY`.
  - `support_policy.py` (C6) chặn trùng `exact_cluster_id` / `body_variant_id` giữa nhiều publisher không có lineage thành nhiều nguồn độc lập (`UNKNOWN: SHARED_EXACT_BODY_MISSING_LINEAGE`), và chặn `lineage_evidence_status="UNKNOWN"` / `"ATTESTED"` thiếu `basis_ref` (`UNKNOWN: UNVERIFIED_LINEAGE_EVIDENCE`).
  - `gates.py` giữ nguyên độ nghiêm ngặt của `evaluate_gate_a()` và sửa bảng hướng dẫn blocker theo đúng mã kiểm thực tế (**`M1-S45-REVIEW-01`**: `A-001` = đối soát Stage 4.3 `stage_4_3_reconciliation.json`, `A-005` = `raw_input_blockers()` và không biến blob lỗi đã biết thành `strict`, `A-006` = `inspect_source_lock()` trên `sources.lock.json`, `A-007` = phê duyệt baseline khớp `proposed_config_bundle.yaml`, `A-010` = `input_lock.json` `READY`; không sửa `protocol_v1.yaml` hay `sources.lock.json`). Khắc phục **`M1-S45-REVIEW-02`** (kèm bản vá nghiệm thu thực thi): `evaluate_stage_4_5_readiness()` xác minh manifest khóa `stage_4_5_inputs`, `require_decision("approve_stage_execution")`, `dedup_policy`, `copy_origin_evidence` và hash SHA-256/`run_id` qua `read_verified()`/`verified_path()`, kiểm toàn bộ dòng bảng, chỉ cấp `execution_verification_status="PASS"` từ hồ sơ thực thi riêng `stage_4_5_execution` gắn `run_id`/`run_manifest_sha256`/`input_manifest_sha256` kèm xác minh hash 3 bảng đầu ra và đối chiếu đủ tập `evaluated_membership_ids == strict_membership_ids` (không đọc hoàn thành từ đầu vào, phân biệt `NOT_CREATED` với `EXISTS_EMPTY`), và khẳng định **`0` cạnh được xác nhận không có nghĩa các nguồn độc lập** (`zero_attested_edges_implies_independence=False`).
- **Kiểm nghiệm:**
  - Nền hợp đồng (`88e2fd7`): `9` suite pytest WSL đạt **`153 passed`** (`1082,15s`); `audit-schema` **`12/22 PASS`** (**4/4** bảng Stage 4.5 `PASS`); kiểm chỉ đọc artifact cũ đạt `0` lỗi provenance trên `m1_body_parser_02` (`5.147`/`4.957`), `replay-02` (`5.147`/`4.739`) và `v3.1` (`5.168`/`4.745`).
  - Đợt sửa `M1-S45-REVIEW-01/02` (sau bản vá nghiệm thu thực thi, chưa chạy lại `inventory` hay toàn bộ `153` test): `3` suite chịu ảnh hưởng (`test_gate_a.py`, `test_gate_history.py`, `test_typed_contract_audit.py`) đạt **`40 passed`** (`135,25s`, WSL); `ruff check --no-cache .`, `verify_w1 --ci`, `verify_g1 --ci --code-checks` (`4 passed`), `verify_w7 --ci`: đạt.

## M1-BODY-PARSER-02 — Sửa parser theo nguồn (`html_body_extract_v2`), kiểm thử TDD và đối soát replay trên đầu vào `replay-02` — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`EXECUTED / VERIFIED`** trong phạm vi inventory với văn bản mới trên workspace cô lập `outputs/m1_body_parser_02/workspace/` (**`0` request mạng**; chưa chạy extraction quan hệ, chưa mở `Stage 4.5+`, `Gate A`, `G1/G2`, `v3.1`, `304/319` Dev, `replay-01`, `replay-02` hay `data/locked_test/`). [Báo cáo M1-BODY-PARSER-02](audit/M1-BODY-PARSER-02/REPORT.md), [Khóa phạm vi](audit/M1-BODY-PARSER-02/scope_lock.json), [Ánh xạ 5.147 membership](audit/M1-BODY-PARSER-02/membership_old_to_new_mapping.jsonl), [Kiểm 73 mẫu HTML](audit/M1-BODY-PARSER-02/sample_verification.jsonl).
- **Quyết định & thay đổi mã ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl#L57), [`tuoitre_parser_v2.py`](../src/kg_pipeline/tuoitre_parser_v2.py), [`inventory.py`](../src/kg_pipeline/inventory.py), [`extract.py`](../src/kg_pipeline/extract.py)):**
  - Nối tiếp `m1_body_parser_02_source_aware_extraction_20261202` (dòng `57`, hash `041df5e3…`). Giữ nguyên hành vi lịch sử của `extract_body()` 2 tham số (`LEGACY_PARSER_VERSION = "html_body_extract_v1"` cho `s410_dev04*`) và `parse_tuoitre()` (`ParseError` khi thiếu trường / thiếu `datePublished` cho `x1_prepare_pilot.py`, `v4_*`, `tests/test_x1_pilot.py`).
  - Nâng `PARSER_VERSION = "html_body_extract_v2"` với `extract_body_for_source()` điều phối theo `source_id`, khóa `extraction_cache` theo `(raw_hash, source_cache_key)`, chặn `CONFLICTING_SOURCE_ID`, gắn cờ + ledger `UNREGISTERED_PARSER_SOURCE` với nguồn ngoài danh sách; Tuổi Trẻ dùng `extract_tuoitre_components()` (không fallback `<article>`), VnExpress dùng `h1.title-detail` + `p.description` + `.fck_detail`/`.longform_wrapper` kiểm chứa DOM node (không khử câu lặp thật); `extract.py` chuyển biến thể mang `UNVERIFIED_ARTICLE_REGION_HOLD` sang DLQ `HELD_PENDING_REGION_VERIFICATION`.
- **Kiểm thử & gate tĩnh:** `ruff check --no-cache .`, scoped `git diff --check`, `verify_w1 --ci`, `verify_g1 --ci --code-checks` (`4 passed`), `verify_w7 --ci`, `py_compile` `6` caller lịch sử: đạt; `7` suite pytest trên WSL (`test_x1_pilot.py`, `test_typed_contract_audit.py`, `test_inventory.py`, `test_extraction_provenance.py`, `test_gate_a.py`, `test_retrieval_evidence_files.py`, `test_source_revision_edges.py`): **`137 passed`** (`959,73s`).
- **Kết quả replay & đối soát `replay-02 -> m1_body_parser_02` ([`summary.json`](audit/M1-BODY-PARSER-02/summary.json)):**
  - Thu nhận giữ nguyên `100%`: `retrievals=5.271` (`strict=5.205`, `blocked=66`), `source_versions=5.271`, `raw_source_versions=5.147`, `raw_inventory=5.168` (`equal=true` toàn bộ semantic hash); `ev_false=0`, `A-004` (`files=True`) `evidence_issues=0`, `fk_errs=0`, `prov_errs=0`.
  - Đối soát đủ **`5.147/5.147`** strict membership (`0` thiếu văn bản): `body_variants` và `document_clusters` (`EXACT_BODY`) tính lại từ `4.739` lên **`4.957`** (`0` cụm chéo nguồn). Nhóm `< 100` ký tự giảm từ `1.522` Tuổi Trẻ + `34` VnExpress xuống **`0 / 5.147`** (`5` bài `SHORT_BODY_LT_200_CHARS` `167..182` ký tự vẫn được giữ): Tuổi Trẻ `min=167, p5=1.673, median=3.121, max=12.483`; VnExpress `min=180, p5=1.379, median=3.371, max=21.039`.
  - Ca biên Tuổi Trẻ: `5/5` thiếu `datePublished` trích bình thường (`TUOITRE_DATE_PUBLISHED_MISSING`); `4/4` thiếu `h1.detail-title`/sapo giữ `div[data-role="content"]` + cờ `MISSING_TITLE`/`MISSING_SAPO`/`UNVERIFIED_ARTICLE_REGION_HOLD` + ledger `BODY_COMPONENT_MISSING`; `4/4` thân rỗng giữ `title+sapo` (`167..264` ký tự) + cờ `MISSING_BODY_CONTENT`/`TITLE_SAPO_ONLY` + ledger `BODY_COMPONENT_MISSING`.
  - Kiểm trực tiếp `73/73` mẫu HTML (`40` mẫu khóa + `20` mẫu chưa dùng chọn trước + `13` ca biên) đạt **`73/73 PASS`** và `all_determinism_ok=true`. Blocker giữ nguyên: `Gate A=FAIL` (`A-001=FAIL`, `A-005/007/010=BLOCKED`, `A-002/003/004/006/008/009/011/012=PASS`), `audit-schema=BLOCKED` (`9/20 PASS`).

## M1-BODY-QUALITY-01 — Chẩn đoán ngoại tuyến chất lượng trích xuất `body_blobs` trên `replay-02` — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`EXECUTED / VERIFIED` trong phạm vi chẩn đoán chỉ đọc** (`0` request mạng; không sửa mã parser, `replay-01`, `replay-02`, `v3.1`, `304/319` Dev, `Stage 4.10+`, `Gate A`, `G1/G2` hay `data/locked_test/`). [Báo cáo M1-BODY-QUALITY-01](audit/M1-BODY-QUALITY-01/REPORT.md), [Khóa phạm vi](audit/M1-BODY-QUALITY-01/scope_lock.json), [Mẫu kiểm tra chi tiết](audit/M1-BODY-QUALITY-01/sample_audit.jsonl).
- **Thiết kế khóa mẫu & độ phủ kiểm tra:** Khóa trước hash `replay-02` + `inventory.py` (`daf9f332…`) + `tuoitre_parser_v2.py` (`d5b23a2b…`); kiểm tra chi tiết **`40` mẫu** (`3` mẫu Tuổi Trẻ đã biết `59..76` ký tự + `10` Tuổi Trẻ `< 100` + `7/7` Tuổi Trẻ `>= 100` + `10` VnExpress `< 100` + `10` VnExpress `>= 100`) và quét chỉ đọc toàn bộ **`1.529/1.529`** blob Tuổi Trẻ cùng **`34/34`** blob VnExpress `< 100` ký tự.
- **Kết luận nguyên nhân gốc:**
  - **Tuổi Trẻ (`1.529` memberships, `99,54% < 100` ký tự):** `inventory.py:extract_body()` (`PARSER_VERSION = "html_body_extract_v1"`) không nhận `source_id` và chọn node `"article"` đầu tiên sau `decompose()`, nên ở **`20/20`** mẫu Tuổi Trẻ (kể cả **`7/7`** mẫu `>= 100` dài `100..104` ký tự) đều chộp nhầm widget tin liên quan `<article class="box-category-item">` (khác hoàn toàn bài gốc `h1.detail-title`), bỏ lọt `div[data-role="content"]`. Kho đã có sẵn [`src/kg_pipeline/tuoitre_parser_v2.py`](../src/kg_pipeline/tuoitre_parser_v2.py) (`PARSER_VERSION = "tuoitre_parser_v2"`) nhưng chưa nối vào `inventory.py`. Thử `parse_tuoitre()` trên toàn bộ **`1.529` blob Tuổi Trẻ**: **`1.520/1.529` (`99,41%`) OK** (`text` `min = 167`, `p5 = 1.674`, `median = 3.119`, `max = 12.483` ký tự); `9` ca lỗi gồm `5` bài đủ `h1/sapo/content` nhưng thiếu JSON-LD `datePublished` và `4` bài thiếu `h1.detail-title` nhưng vẫn có `div[data-role="content"]` (`1.529/1.529` đều có `div[data-role="content"]`).
  - **VnExpress (`34 < 100` + `3.584 >= 100`):** `article.fck_detail` khớp đúng bài (`34/34` `< 100` đều có `h1.title-detail`, `p.description`, `article.fck_detail`; `29/34` video, `3/34` slide, `0` trang lỗi; `10/10` mẫu `>= 100` dài `1.925..9.762` ký tự). Tuy nhiên layout `sidebar-1` (`10/10` `< 100` và `6/10` `>= 100`) đặt `h1.title-detail` và `p.description` (`91..178` ký tự) ngoài `article.fck_detail`, nên bài video ngắn chỉ còn `35..80` ký tự caption/byline và bài chuẩn thiếu sapo/title ở đầu `body_blobs`.
- **Phạm vi sửa parser tối thiểu đề xuất (chưa thực hiện):** Truyền `source_id` (và khóa cache theo `(raw_hash, source_id)`), nâng `PARSER_VERSION` mới, nối logic trích xuất `tuoitre_parser_v2` cho `tuoitre_congnghe` (tách khỏi kiểm tra `datePublished` bắt buộc và xử lý rõ `9` ca biên), ghép `h1.title-detail` + `p.description` + `article.fck_detail` cho `vnexpress_sohoa`, và **không** tự động loại bài chỉ vì `< 100` ký tự.

## M1-DOCUMENT-CONTRACT-01 — Hoàn thiện hợp đồng `document_memberships` và chốt thiết kế `document_clusters` — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (hợp đồng `document_memberships`, `config/schema.yaml`, `contracts.py`, `gates.py` `A-012`, tests; đã khép thêm `M1-DOC-REVIEW-01` và `M1-DOC-REVIEW-02`) và **`VERIFIED`** trên **`5.147` dòng thật `replay-02`** cùng tương thích đọc **`5.168` dòng `v3.1`**. Đã commit hồ sơ `M1-INVENTORY-REPLAY-02` tại `9b5a4e03e15272a5c7dd1c853384be59f232b9e6`. Giữ nguyên đóng Stage 4.5, `Gate A`, `G1/G2`, `Stage 4.10` (`304/319` Dev), `Stage 4.11+`, `v3.1` và `data/locked_test/`. [Báo cáo M1-DOCUMENT-CONTRACT-01](audit/M1-DOCUMENT-CONTRACT-01/REPORT.md), [Đối chiếu `document_clusters`](audit/M1-DOCUMENT-CONTRACT-01/contract_mapping.md).
- **Hợp đồng `document_memberships` ([`config/schema.yaml`](../config/schema.yaml), [`contracts.py`](../src/kg_pipeline/contracts.py), [`gates.py`](../src/kg_pipeline/gates.py)):** Bổ sung `columns` (giữ `nullable: true` khớp schema PyArrow runtime để đọc nguyên vẹn artifact lịch sử), `primary_key: [membership_id]`, `foreign_keys`, `validate_document_membership_rows()`, kiểm từng `retrieval_id` trong `retrieval_ids_json` ở `validate_foreign_keys()`, và `validate_document_membership_provenance()` (kiểm cặp `raw_candidate_id`–`raw_blob_sha256` cho `M1-DOC-REVIEW-01`, chống lọt blob bất lợi, bảo toàn đủ multi-retrieval provenance) nối vào `evaluate_gate_a()` tại **`A-012`** (`M1-DOC-REVIEW-02`). Kết quả: `audit-schema` đạt **`9/20 PASS`** (`document_memberships=PASS`, `document_clusters=BLOCKED`); kiểm trực tiếp **`5.147/5.147` `replay-02`** và **`5.168/5.168` `v3.1`** (`arrow_schema_eq=True`, `fk_errs=0`, `prov_errs=0`) cùng 2 phép thử giả mạo trong bộ nhớ đều bị phát hiện; sau bản sửa `M1-DOC-REVIEW-01/02`: `4` suite (`test_typed_contract_audit.py`, `test_gate_a.py`, `test_gate_history.py`, `test_inventory.py`): **`77 passed`** (`442,66s`, WSL; đợt trước bản sửa review 7 suite đạt `110 passed`); `ruff`, `verify_w1/g1/w7`: đạt.
- **Thiết kế `document_clusters` & danh sách đạt điều kiện provenance đầu vào:** Chốt giữ exact-body clustering hiện có như lớp kỹ thuật (`EXACT_BODY`, `4.739` cụm từ `5.147` memberships, `0` cụm chéo nguồn), không tự suy ra `source_lineage_group_id`/`is_syndicated_copy` (consumer nhạy cảm: `support_policy.py` cho C6), và giữ `document_clusters` ở trạng thái `BLOCKED`. Xuất danh sách đạt điều kiện provenance [`eligible_extraction_inputs_replay02.jsonl`](audit/M1-DOCUMENT-CONTRACT-01/eligible_extraction_inputs_replay02.jsonl) (`5.147` memberships: `3.618` `vnexpress_sohoa` + `1.529` `tuoitre_congnghe`; `4.739` `body_variants`; ghi nhận bất thường độ dài `< 100` ký tự tập trung ở Tuổi Trẻ **`1.522/1.529 = 99,54%`** so với VnExpress **`34/3.618 = 0,94%`** và mở `M1-BODY-QUALITY-01` chẩn đoán parser) cùng [`excluded_non_strict_blobs_replay02.jsonl`](audit/M1-DOCUMENT-CONTRACT-01/excluded_non_strict_blobs_replay02.jsonl) (`21` blob bị loại).

## M1-INVENTORY-REPLAY-02 — Sửa `M1-REPLAY-FINDING-01` (`vnexpress_soft404_destination_v1`) và chạy lại đối soát trên dữ liệu thật — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`EXECUTED / VERIFIED`** (trong phạm vi `NEW_RUN_ONLY` trên workspace cô lập `outputs/m1_inventory_replay_02/workspace/`, **`0` request mạng**; **khép kín `M1-REPLAY-FINDING-01` trên dữ liệu thật**; giữ nguyên `outputs/m1_inventory_replay_01/`, `Stage 4.10` (`304/319` Dev), `Stage 4.11+`, `v3.1`, `Gate A` (`FAIL`), `G1/G2` và `data/locked_test/`). [Báo cáo M1-INVENTORY-REPLAY-02](audit/M1-INVENTORY-REPLAY-02/REPORT.md).
- **Quyết định & bản sửa có phiên bản (`38a3814094b4921a409343c7cb5084356f04ae33`):** Nối tiếp `m1_vnexpress_soft404_destination_v1_20261202` vào [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl) (dòng `56`, hash mới `178bc5d7…`). Trong [`inventory.py`](../src/kg_pipeline/inventory.py) và [`retrieval_evidence.py`](../src/kg_pipeline/retrieval_evidence.py), nâng `ELIGIBILITY_RULE = "acquisition_success_v3"`, triển khai `SOFT404_DESTINATION_RULE_VERSION = "vnexpress_soft404_destination_v1"` chỉ kiểm `final_url` thực tế (`http(s)://vnexpress.net/404.html`, bỏ qua query/fragment), giữ nguyên `reclassification_decisions.parquet` (`9` dòng, `aa16f2e8…`), bảo toàn record/blob/provenance, và ép verifier `files=True` dùng chung quy tắc (TDD `93` test across 5 suites `kg_pipeline`: `82 passed` + `11 passed`; `ruff`, `verify_w1/g1/w7`: đạt).
- **Kết quả CLI & đối soát `replay-01 -> replay-02` ([`summary.json`](audit/M1-INVENTORY-REPLAY-02/summary.json), [`comparison.jsonl`](audit/M1-INVENTORY-REPLAY-02/comparison.jsonl)):** Trên cùng đầu vào (`27` log, `5.168` blob, `reclassification_decisions.parquet` `aa16f2e8…`), toàn bộ chỉ số khớp dự kiến: `retrievals=5.271`, `strict=5.205` (`-5`), `blocked=66` (`+5`: `52` `FAILURE_OR_CONFLICT` + `9` `SOFT404_CANONICAL_V2` + `5` `SOFT404_VNEXPRESS_DESTINATION_V1`), `Wayback promoted=1.882` (`1.882/1.882` tính lại khớp), `live strict=3.323` (`-5`), `raw_source_versions=5.147` (`-1`), `document_memberships=5.147` (`0` null `body_variant_id`), `body_variants=4.739`, `verify_retrieval_evidence(files=True)` đạt **`0` issue** (giả mạo `strict=True` trên bản ghi pilot thật bị chặn ngay). Payload HTML trang lỗi `bb508538…` (**62.301 byte**, đính chính cách gọi "blob rỗng") nay là `PARTIAL_ACQUISITION_EVIDENCE` (`0` dòng trong `raw_source_versions` và `document_memberships`), `58` URL strict có `"404"` hợp lệ không bị chặn nhầm.
- **Blocker giữ nguyên (không nới gate):** Stage 4.3 thiếu trong workspace cô lập (`A-001=FAIL`), `21` blob thuần bất lợi (`A-005=BLOCKED`), `CONFIG_BASELINE` (`A-007=BLOCKED`), `audit-schema` (`8/20 PASS`), `source_revision_edges=0` cần đánh giá nghiên cứu sau, và sao lưu S410 (`DeviceId 0`).

## M1-INVENTORY-REPLAY-01 — Đối soát inventory CLI trên dữ liệu thật trong workspace cô lập — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`EXECUTED / VERIFIED`** (trong phạm vi đối soát ngoại tuyến trên tập khóa cô lập `outputs/m1_inventory_replay_01/workspace/`, **`0` request mạng**; phát hiện thêm **1 finding mới `M1-REPLAY-FINDING-01`** và giữ nguyên artifact replay không vá nóng; giữ nguyên đóng `Stage 4.11+`, `Gate A` (`FAIL`), `G1/G2`, `304/319` Dev, `v3.1`, và `data/locked_test/`). [Báo cáo M1-INVENTORY-REPLAY-01](audit/M1-INVENTORY-REPLAY-01/REPORT.md).
- **Đóng gói kiểm soát trước replay (`codex/x1-data-pilot`):** Đã commit mã & test adapter tại `0144965043a77bc3e2c6ca0fc1948ee701c20482` (`4` tệp) và hồ sơ audit/tiến độ trước đó tại `f96e110ee0f73dfede63c95ebd7ee55457cddb78` (`14` tệp).
- **Khóa đầu vào & chạy CLI thật ([`scope_lock.json`](audit/M1-INVENTORY-REPLAY-01/scope_lock.json), [`input_manifest.json`](audit/M1-INVENTORY-REPLAY-01/input_manifest.json)):** Khóa đúng `27/27` log (`20.983.460` byte), `5.168/5.168` blob `.bin` (`1.662.329.089` byte) và `reclassification_decisions.parquet` (`aa16f2e8…`, `9` dòng), `0` tệp chứng cứ dư (`30` tệp tổng). Chạy CLI thật: `init-run` (`exit 0`), `inventory --verify-inputs` (`exit 0`, tạo đủ `15/15` bảng Parquet), `verify --gate A` (`exit 2`, `A-002/003/004/006/008/009/011=PASS`, `A-005/007/010=BLOCKED`, `A-001=FAIL` do Stage 4.3 không thuộc tập cô lập), `audit-schema` (`exit 2`, `8/20 PASS`, `BLOCKED`).
- **Kiểm chứng & đối soát `5.271` bản ghi `v3.1` ([`summary.json`](audit/M1-INVENTORY-REPLAY-01/summary.json), [`comparison.jsonl`](audit/M1-INVENTORY-REPLAY-01/comparison.jsonl)):** `verify_retrieval_evidence(..., files=True)` đạt **`0` issue** theo mã hiện hành; `source_versions` khớp `100%` (`5.271`); `0` orphan FK. Tất cả `5.271/5.271` dòng `v3.1` ánh xạ 1-1 sang `m1_inventory_replay_01` với `retrieval_id` mới theo `retrieval_event_identity_v1`: **`1.882` Wayback promoted** (đều có ledger `RECOVERED_BY_ADAPTER` và `1.882/1.882` tính lại khớp), **`3.328` live `archive_datetime=None`**, và **`61` bản ghi bị chặn** (`45` historical adverse + `9` soft-404 + `7` current HTTP/content failure). Về phía blob: `5.210` retrieval strict trỏ tới `5.148` blob duy nhất (`59` blob được chia sẻ hợp lệ bởi `62` sự kiện thu nhận riêng, không gộp nhầm theo blob); `20` blob thuần bất lợi bị loại hoàn toàn khỏi `raw_source_versions` (`5.148`) và `document_memberships` strict (`5.148` dòng, `4.739` `body_variants`).
- **Finding mới (`M1-REPLAY-FINDING-01`, `HIGH`) & blocker còn mở:** `5` bản ghi từ `stage4_4_raw_pilot_v1` (dòng `11, 12, 14, 15, 16`) cùng trỏ về `final_url="https://vnexpress.net/404.html"` trên blob rỗng `bb508538…` (`http_status=200`, `version_eligible=True`), nhưng không có mặt trong `reclassification_decisions.parquet` (`9` dòng `prod_batch`), nên lọt qua thành `strict=True` và kéo blob rỗng `bb5085…` vào `raw_source_versions` & `document_memberships` (`body_variant_id=None`, `BODY_EXTRACTION_NOT_READY`). Cần quyết định bổ sung rule chặn URL đích soft-404 trước khi khép toàn bộ `M1` hoặc chạy lại production; giữ nguyên blocker sao lưu S410 (`DeviceId 0`), `audit-schema` (`8/20 PASS`), `CONFIG_BASELINE` và Stage 4.3.

## M1-WAYBACK-CAPTURE-ADAPTER-01 — Adapter Wayback có phiên bản, kiểm outcome toàn diện và đối soát `16` current bất lợi — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (`NEW_RUN_ONLY`; chưa chạy inventory production mới hay KGE; `0` request mạng; giữ nguyên `v3.1`, `304/319` Dev, `Stage 4.10`, `Stage 4.11+`, `Gate A`, `G1/G2` và `data/locked_test/`). [Báo cáo M1-WAYBACK-CAPTURE-ADAPTER-01](audit/M1-WAYBACK-CAPTURE-ADAPTER-01/REPORT.md).
- **Quyết định đã nối tiếp ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)):** `m1_wayback_capture_adapter_and_outcome_guard_20261202` (dòng `55`, bảo toàn nguyên vẹn prefix `101.303` byte SHA-256 `976376ac…`; hash mới `a0c04c74…`).
- **Thay đổi ([`inventory.py`](../src/kg_pipeline/inventory.py), [`retrieval_evidence.py`](../src/kg_pipeline/retrieval_evidence.py)):** Triển khai `WAYBACK_CAPTURE_ADAPTER_VERSION="historical_wayback_memento_capture_v1"` (`evaluate_wayback_memento_capture()`, `_normalize_wayback_original_url()`, `_extract_wayback_replay()`, `_extract_memento_header_utc()`) chỉ thăng cấp `archive_datetime` khi xác minh hợp đồng `historical_wayback_article`, outcome hợp lệ (gồm chặn `version_eligible=False` trong `outcome_block()`), URL mục tiêu chuẩn hóa khớp URL nhúng trong replay `final_url`, HTTP `Memento-Datetime` khớp timestamp replay `final_url` (tuyệt đối không lấy `requested_url`/`probe_target_datetime`), và `archive_or_revision_datetime` (nếu có) không mâu thuẫn; không cấm trùng ngày đăng/cập nhật; ghi nhận `RECOVERED_BY_ADAPTER` + JSON metadata vào `provenance_recovery_ledger`. Trong `retrieval_evidence.py`, áp dụng `outcome_block()` cho mọi strict retrieval dưới `files=True` không phụ thuộc ledger F4 (`EVIDENCE_OUTCOME_BLOCKED`) và tính lại độc lập adapter + kiểm ledger `RECOVERED_BY_ADAPTER` (`EVIDENCE_CAPTURE_ADAPTER_PROVENANCE_MISMATCH`).
- **Kiểm nghiệm & đối soát `16` current bất lợi:** TDD RED (`2 failed, 5 passed, 27 deselected`) → `test_retrieval_evidence_files.py`: **`34 passed`** (`116,99s`) → toàn bộ `tests/kg_pipeline/`: **`508 passed`** (`825,33s`, WSL). `ruff check --no-cache .`, `verify_w1 --ci`, `verify_g1 --ci --code-checks` (`4 passed`), `verify_w7 --ci`: đạt; `audit-schema`: **`8/20 PASS` (`BLOCKED`)**. Dry-run trên `5.271` bản ghi khôi phục + `reclassification_decisions.parquet`: `1.882` `PROMOTED`, `3.328` live `None`, `61` bị chặn (`45` hist + `7` current + `9` soft-404). Kiểm downstream `16` current (`cur_16_downstream.jsonl`): `16` `source_versions`, `16` `document_memberships`, `2` `body_variant_id` (nhóm `7` failure), **`0` `extracted_claims` và `0` `fact_versions`**.

## M1-V31-TEMPORAL-RECONCILIATION-01 — Khôi phục 27 log từ ZIP và đối soát 1.927 sai khác `v3.1` — 2026-12-02

- **Trạng thái:** **`EXECUTED / VERIFIED`** (trong phạm vi đối soát ngoại tuyến `v3.1`; `0` request mạng; giữ nguyên F2–F4 & `F4-REVIEW-01` ở **`IMPLEMENTED / TESTED`**; giữ nguyên `v3.1`, `304/319` Dev, `Gate A`, `G1/G2`, `Stage 4.11+`, `data/locked_test/` và lịch sử `docs/audit/M1-EVIDENCE-RECOVERY-01/`). [Báo cáo M1-V31-TEMPORAL-RECONCILIATION-01](audit/M1-V31-TEMPORAL-RECONCILIATION-01/REPORT.md).
- **Khôi phục từ `D:\Downloads\evolving-kg-drift.zip` (`1.435.032.759` byte, `SHA-256: 0daf5b1f…`):** Trích chọn lọc **`27 / 27`** tệp `raw_acquisition_log.jsonl` (`20.983.460` byte, toàn bộ khớp SHA-256) vào `outputs/m1_v31_temporal_reconciliation_01/evidence_root/` mà không chạy mã/config trong ZIP; đọc chỉ đọc thêm 1 member tham chiếu (`stage4_4_final_canonical_v2/reclassification_decisions.parquet`, `SHA-256: aa16f2e8…`, khớp `V31_REVIEW_SHA256`, `9` dòng).
- **Kiểm chứng `verify_retrieval_evidence(..., files=True)` (`5.271` strict retrievals):** `0` lỗi hash tệp/record/blob, `0` thiếu locator; **`3.344` khớp capture** (`current_article`, bảng & record `archive_datetime=None`, gồm `3.328` `complete`, `9` `current_soft_404_failure` theo `canonical_v2`, và `7` `current_http_or_content_failure`); **`1.927` lỗi `EVIDENCE_FIELD_MISMATCH:archive_datetime`**:
  - **`1.882` bản ghi `complete`:** `100%` (`1.882/1.882`) mang `acquisition_mode="historical_wayback_article"`, `http_status=200`, `version_eligible=True`, `archive_original_matches_url=True`, `x-archive-src`, `http_headers_json["memento-datetime"]` và timestamp Wayback trên `final_url` khớp chính xác `archive_or_revision_datetime` & bảng `archive_datetime`, không trùng `published_at_declared`/`updated_at_declared` — **chứng minh đây thực sự là thời điểm capture Wayback**, chỉ thiếu trường `archive_datetime` tường minh trên log gốc (đề xuất adapter có phiên bản cho run mới, chưa triển khai).
  - **`45` bản ghi bất lợi (`44` `historical_archive_http_or_content_failure`: `13` HTTP 404, `25` HTTP 406, `6` HTTP 504; `1` `historical_archive_original_mismatch` HTTP 200):** `45/45` có `version_eligible=False`, `raw_source_id=None`, nằm trong `v31_strict_on_failure_outcomes` của `S44-004`, `0/45` ở `reclassification_decisions.parquet`, `45/45` bị `S44-V31-002` chặn dưới `acquisition_success_v2`, `45` `source_versions` / `45` `document_memberships` (`4` `body_variant_id`), **`0` `extracted_claims` và `0` `fact_versions`** — đề xuất giữ chặn strict ở run mới.
- **Phần còn chờ quyết định:** Chưa triển khai adapter hay dựng lại corpus/KGE; giữ nguyên blocker sao lưu độc lập bundle S410 (`DeviceId 0` SSD duy nhất).

## M1-EVIDENCE-RECOVERY-01 — Đóng gói kiểm soát, kiểm kê nguồn `v3.1`, thử khôi phục cách ly và sao lưu S410 — 2026-12-02

- **Trạng thái:** **`BLOCKED`** tại khâu nguồn bằng chứng (`0/27` tệp log nguồn cục bộ) và đích sao lưu độc lập S410 (`BLOCKED_NO_INDEPENDENT_STORAGE_TARGET`); ngân sách mạng `0` request; giữ nguyên đóng `Stage 4.11+`, `Gate A`, `G1/G2`, `data/locked_test/`, `304/319` Dev và part `v3.1`. [Báo cáo M1-EVIDENCE-RECOVERY-01](audit/M1-EVIDENCE-RECOVERY-01/REPORT.md).
- **Đóng gói có kiểm soát (`codex/x1-data-pilot`):** Không dùng `git add .`; đã commit mã/schema/test F2–F4 & `F4-REVIEW-01` tại `74de5465c55d59b3cadee2810ead9b1997c7eb78` (`59` tệp) và hồ sơ audit/tiến độ tại `b796e10f5c7246880ef91874b1caf6dd0353a9de` (`30` tệp), giữ ngoài commit các `.parquet`, raw capture `.bin`/`.html` của `S410-DEV-*` và nhánh thay đổi ngoài phạm vi.
- **Kiểm kê & khôi phục (`docs/audit/M1-EVIDENCE-RECOVERY-01/`):** Nhóm `5.271` tham chiếu strict của `v3.1` thành đúng **`27` tệp `raw_acquisition_log.jsonl`** trong `required_evidence.jsonl`. Đã kiểm xác nhận `5.168/5.168` blob `.bin` tham chiếu hiện diện khớp SHA-256 dưới `data/raw/stage_4_4/blobs/sha256/`, nhưng quét toàn máy Windows và WSL xác nhận **không tồn tại cục bộ** `kg-data-pre-gate-a-audit-v1.tar.zst` (`9d72dfce…`), `outputs/upstream_recovery_release_20261014/` hay bất kỳ tệp nào trong `27` log (`0/27` khôi phục).
- **Kiểm chứng trên cây cách ly (`outputs/m1_evidence_recovery/isolated_tree/`, `files=True`):** `0` lỗi liên kết (`files=False`), **`5.271/5.271` `EVIDENCE_FILE_MISSING`** (file chưa tìm thấy: `5.271`; sai hash file: `0`; sai locator/record: `0`; sai blob/timestamp/định danh/outcome: `0`; xác minh đầy đủ: **`0/5.271`**).
- **Sao lưu độc lập bundle S410 (`outputs/s410_repro_inputs/s410_repro_inputs.zip`, `SHA-256: dcd4918a…`, `15.043.980` byte, `143/143`):** Máy chỉ có **1 ổ SSD vật lý duy nhất** (`DeviceId 0`: `SAMSUNG MZAL4512HBLU-00BL2`, chia `C:`/`D:`), không có ổ rời hay chia sẻ mạng (`net use` rỗng) nên chưa có đích lưu trữ độc lập hợp lệ.

## M1-RETRIEVAL-F4-01 — Gộp sự kiện thu nhận qua nhiều log và kiểm chứng đa tham chiếu (F4 & F4-REVIEW-01) — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (đã khép `F4-REVIEW-01`; `NEW_RUN_ONLY`; chưa `EXECUTED` / `VERIFIED` trên run production thật; giữ nguyên đóng `_approved_temporal_inputs()`, `Gate A`, `G1/G2`, `Stage 4.11+` và `data/locked_test/`; ngân sách mạng `0` request; giữ nguyên `304/319` Dev, part `v3.1` và `config/schema.yaml`). [Báo cáo M1-RETRIEVAL-F4-01](audit/M1-RETRIEVAL-F4-01/REPORT.md).
- **Quyết định đã nối tiếp ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)):** `m1_retrieval_f4_01_event_identity_and_multi_log_merge_20261202` (dòng `54`, giữ nguyên vẹn prefix `97.034` byte SHA-256 `b18688a3…`; hash `976376ac…`).
- **Thay đổi ([`acquisition.py`](../src/kg_pipeline/acquisition.py), [`inventory.py`](../src/kg_pipeline/inventory.py), [`retrieval_evidence.py`](../src/kg_pipeline/retrieval_evidence.py), [`gates.py`](../src/kg_pipeline/gates.py)):** Bổ sung `run_id` vào `retrieval_record` của `acquisition.py`; tách định danh sự kiện có phiên bản (`RETRIEVAL_IDENTITY_RULE_VERSION="retrieval_event_identity_v1"`) khỏi vị trí bằng chứng; chỉ gộp khi cùng `(run_scope, id_namespace, event_identifier)` và nhất quán blob/source/URL/outcome/UTC (`_reconcile_event_candidates`); giữ riêng nhóm thiếu căn cứ (`EVENT_IDENTITY_INSUFFICIENT_KEPT_SEPARATE`) và chặn cả nhóm khi có xung đột (`CONFLICTING_EVENT_IDENTITY_EVIDENCE` BLOCKER + `CONFLICTING_EVENT_EVIDENCE_BLOCKED`); giữ đủ mọi locator `PRIMARY`/`CORROBORATING` kèm JSON `evidence_record_sha256` trong `provenance_recovery_ledger`. Đợt `M1-RETRIEVAL-F4-REVIEW-01` (`retrieval_evidence.py`, SHA-256 `da46e30e…`) bổ sung kiểm chứng `rule_version`, tính lại `event_identity_key` + `retrieval_id`, bắt buộc đúng `1 PRIMARY` và khớp `role`/`recovery_status`/`group identity` (kể cả khi `files=False`), đồng thời với `files=True` tính lại `_extract_event_identity()` và dùng chung `outcome_block()` + `_candidate_consistency_fields()["outcome"]` để phát hiện bản ghi bổ trợ lệch `attempt_id`, `run_id` hoặc outcome (`FAILURE`, `http_status` mâu thuẫn) ngay cả khi hash tệp và hash record khớp.
- **Kiểm nghiệm:** TDD RED `F4-REVIEW-01` (`3 failed, 24 passed` trong `test_retrieval_evidence_files.py`) → TDD GREEN `test_retrieval_evidence_files.py` (`27 passed`, `136,40s`, WSL) → toàn bộ thư mục `tests/kg_pipeline/`: **`501 passed`** (`1201,10s`, WSL; 0 lỗi, 0 bỏ qua). `v3.1` chỉ đọc (`5.271` strict, `0` lỗi liên kết `files=False`; `5.271` `EVIDENCE_FILE_MISSING` `files=True`), `audit-schema`: **`8/20 PASS`** (`BLOCKED`, độ phủ hợp đồng bảng), `ruff check --no-cache .`, `git diff --check`, `verify_w1 --ci`, `verify_g1 --ci --code-checks` (`4 passed`), `verify_w7 --ci`, `s410_repro_catalog.py check` (`143/143`): đạt.
- **Giới hạn & ưu tiên kế tiếp:** Thiếu cây bằng chứng nguồn trên checkout và bundle `s410_repro_inputs.zip` chưa có bản lưu độc lập; chưa chạy/đo trên dữ liệu production thật. Ưu tiên tiếp theo là đóng gói có kiểm soát các thay đổi và khôi phục cây bằng chứng nguồn để kiểm chứng offline trên dữ liệu thật.

## M1-RETRIEVAL-F3-01 — Tách sự kiện thu nhận thật khỏi metadata tham chiếu blob (F3 & F3-REVIEW-01..03) — 2026-12-02

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (`NEW_RUN_ONLY`; đã khép cả ba finding `F3-REVIEW-01`, `F3-REVIEW-02` và `F3-REVIEW-03`; chưa `EXECUTED` / `VERIFIED` trên run production thật; giữ nguyên đóng `_approved_temporal_inputs()`, `Gate A`, `G1/G2`, `Stage 4.11+` và `data/locked_test/`; ngân sách mạng `0` request; giữ nguyên `304/319` Dev, part `v3.1` và `config/schema.yaml`). [Báo cáo M1-RETRIEVAL-F3-01](audit/M1-RETRIEVAL-F3-01/REPORT.md).
- **Quyết định đã nối tiếp ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)):** `m1_retrieval_f3_01_fetch_vs_metadata_separation_20261201` (dòng `52`) và `m1_retrieval_f3_review_01_classification_refinement_20261201` (dòng `53`, hash `b18688a3…`).
- **Thay đổi ([`inventory.py`](../src/kg_pipeline/inventory.py)):** Tinh chỉnh `_artifact_contract_role()` và `_classify_evidence_record()`: bỏ loại trừ theo chuỗi tên tệp rộng (`"inventory"`, `"report"`), không nâng `status="PASS"` / `event_id` / `final_url` / hash đứng riêng thành fetch, giữ fetch thiếu timestamp nếu có hợp đồng acquisition xác định, không coi việc record fetch hợp lệ mang thêm `ingested_at_real` / `discovered_at_real` là xung đột (`F3-REVIEW-03`, giữ nguyên `retrieved_at_real`), và ghi ba trạng thái tách biệt trong `provenance_recovery_ledger` (`NON_FETCH_METADATA:*`, `INSUFFICIENT_FETCH_EVIDENCE_UNVERIFIED`, và `CONFLICTING_EVIDENCE_NEEDS_REVIEW` kèm `CONFLICTING_FETCH_VS_METADATA_EVIDENCE` trong `missing_coverage_ledger`). Downstream (`source_versions`, `document_memberships`, `coverage_ledger`) không chứa tham chiếu mồ côi; F4 chưa xử lý.
- **Kiểm nghiệm:** TDD RED `F3-REVIEW-03` (`1 failed, 29 deselected`) → TDD GREEN F3 + review (`8 passed, 22 deselected`, WSL) → 11 suite `kg_pipeline`: **`169 passed`** (480,40s; 0 lỗi, 0 bỏ qua). `v3.1` chỉ đọc (`0` lỗi liên kết `files=False`; `5.271` `EVIDENCE_FILE_MISSING` `files=True`), `audit-schema`: **`8/20 PASS`** (`BLOCKED`, độ phủ hợp đồng bảng), `ruff check --no-cache .`, `git diff --check`, `verify_w1 --ci`, `verify_g1 --ci --code-checks` (`4 passed`), `verify_w7 --ci`, `s410_repro_catalog.py check` (`143/143`): đạt.
- **Giới hạn & bước kế tiếp:** Thiếu cây bằng chứng nguồn trên checkout và bundle `s410_repro_inputs.zip` chưa có bản lưu độc lập; chưa chạy/đo trên dữ liệu production thật. Bước kế tiếp: **F4** (cùng một sự kiện thu nhận ở nhiều log).

## M1-CAPTURE-01 — Tách capture khỏi revision và chuẩn hóa `archive_datetime` (F2) — 2026-12-01

- **Trạng thái (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (`NEW_RUN_ONLY`; chưa `EXECUTED` / `VERIFIED` trên run production thật; giữ nguyên đóng `_approved_temporal_inputs()`, `Gate A`, `G1/G2`, `Stage 4.11+` và `data/locked_test/`; ngân sách mạng `0` request; giữ nguyên `304/319` Dev, part `v3.1` và `config/schema.yaml`). [Báo cáo M1-CAPTURE-01](audit/M1-CAPTURE-01/REPORT.md).
- **Quyết định đã nối tiếp ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)):** `m1_capture_01_f2_capture_revision_separation_20261201` (dòng `51`, giữ nguyên vẹn prefix `86.764` byte SHA-256 `0fac9884…`; hash mới `300ea4cd…`).
- **Thay đổi ([`inventory.py`](../src/kg_pipeline/inventory.py), [`contracts.py`](../src/kg_pipeline/contracts.py), [`retrieval_evidence.py`](../src/kg_pipeline/retrieval_evidence.py)):** Bỏ fallback vô điều kiện `archive_or_revision_datetime -> archive_datetime` trong `_recovery_row()`; chỉ nhận `archive_datetime` có múi giờ và chuẩn hóa UTC qua `_parse_aware_utc()`; giữ nguyên record gốc và ghi `UNCLASSIFIED_ARCHIVE_OR_REVISION_DATETIME` (`severity="REVIEW"`, `blocks_strict_input=False`) vào `missing_coverage_ledger` và `provenance_recovery_ledger` khi chỉ có `archive_or_revision_datetime`; fail-closed với `ContractError` kèm locator khi `archive_datetime` sai định dạng/thiếu múi giờ; không lấy `retrieved_at_real`, ngày xuất bản hay ngày sửa bài thay capture; giữ nguyên cơ chế chặn `CONFLICTING_ARCHIVE_DATETIME`. Khép kín `M1-CAPTURE-REVIEW-01`: bổ sung vào `retrieval_evidence.py` bước đối chiếu `archive_datetime` theo mốc UTC giữa record gốc ↔ `retrievals` ↔ `source_versions` (trường legacy cho kết quả dự kiến `null`). Không sửa `acquisition.py`.
- **Kiểm nghiệm (WSL Python 3.11.18):** Đợt đầu F2 (`inventory.py` + `contracts.py`): TDD RED (`14 failed, 1 passed, 23 deselected`) → 6 suite yêu cầu **`101 passed`** (`86` nền + `15` mới) + 2 suite hồi quy **`35 passed`**. Đợt bổ sung `M1-CAPTURE-REVIEW-01` (`retrieval_evidence.py`, +5 test / 8 ca trong `test_retrieval_evidence_files.py`): TDD RED (`6 failed, 17 passed`) → nhóm liên quan (`test_retrieval_evidence_files.py`, `test_retrieval_timestamps.py`, `test_retrieval_strict_contract.py`) **`71 passed`**, `test_inventory.py -k "f2 or utc"` **`4 passed, 18 deselected`**. Kiểm chỉ đọc `v3.1`: `20.698` dòng/bảng, `0` lỗi liên kết (`files=False`), `5.271` `EVIDENCE_FILE_MISSING` (`files=True`, lỗi tham chiếu chưa kiểm được, không phải `5.271` file riêng hay `5.271` dòng chắc chắn sai). `audit-schema`: **`8/20 PASS`** (độ phủ hợp đồng bảng), tổng thể **`BLOCKED`** (`30e72b1b…`). `ruff check --no-cache .`: đạt.
- **Giới hạn & bước kế tiếp:** Chưa đo được số dòng lịch sử chịu ảnh hưởng F2 do thiếu cây bằng chứng nguồn trên checkout; kiểm chỉ đọc `v3.1` chỉ xác minh tính tương thích đọc, không chứng minh producer mới đã tạo đúng dữ liệu thật. Rủi ro thiếu file bằng chứng nguồn và bundle `s410_repro_inputs.zip` chưa có bản lưu độc lập vẫn còn. Bước kế tiếp: chuyển sang **F3** (phân biệt sự kiện thu nhận thật với metadata chỉ tham chiếu blob trong `retrievals`), chưa gộp F4.

## M1-RETRIEVAL-01 — Ràng buộc strict và bằng chứng thu nhận — 2026-12-01

- **IMPLEMENTED / TESTED** cho F7/F6. Strict rows cần trạng thái xác minh, đồng hồ thu nhận và tham chiếu bằng chứng đầy đủ; Gate A-004 kiểm thêm file/hash/record và liên kết source version → retrieval. [Báo cáo](audit/M1-RETRIEVAL-01/REPORT.md).
- Suite ảnh hưởng đã kết thúc: **582 passed, 10 skipped, 1 failed** trong 2.814,24 giây. Lỗi X1 `X1_GOLD_LEDGER_MANIFEST_MISMATCH` đã có trong baseline M1-SCHEMA-01. Bộ test mới trước đó đạt 47/47. Lượt hoàn tất tài liệu không chạy lại pytest.
- V3.1 kiểm chỉ đọc: 20.698 dòng mỗi bảng qua hợp đồng; 5.271 dòng strict mỗi bảng, 0 lỗi liên kết. Kiểm file có **5.271 `EVIDENCE_FILE_MISSING`**; chứng cứ nguồn còn thiếu tại checkout, nên chưa kiểm chứng đầy đủ provenance.
- Audit cuối **8/20 PASS, tổng thể BLOCKED**, cùng trạng thái bảng trước khi sửa comment schema; hash cuối `30e72b1bfa29119c861882c471abd242b152e7f37a263aad65d33e0f9467d0d2`. Ruff toàn repo đạt. F2/F3/F4, Gate A và production còn mở; chưa commit.

## S410-REPRO-01 — Tái lập bảng DEV-06 từ Git và bộ artifact bàn giao — 2026-11-30

- **Trạng thái (`AGENTS.md §5.1`):** `EXECUTED` trong checkout sạch trên máy này (WSL, clone `0fc1420`). Ngân sách archive: **0 request**. Bảng tái tạo đúng SHA-256 `c09e99ea…`, đủ 319 khóa, 304 xác minh, 15 mốc null và 5 claim R12 bị loại tại Dev-T1. Chốt 304/319 giữ nguyên; Stage 4.11 production và các gate production giữ đóng.
- **Nguyên nhân đã xác định:** `* text=auto eol=lf` chuẩn hóa CRLF thành LF trong Git cho ba đầu vào của manifest; SHA-256 của `request_log.jsonl` được nhúng trong locator DEV-06. Đối chứng tại `7bf97eb` cho Parquet `fe972267…` (sai).
- **Đã sửa:** `59bb7b4` (`-text` cho đúng ba đường dẫn, blob khớp manifest), `5ce9a12` (script `s410_repro_catalog.py`), `0fc1420` (catalogue 143 mục). Chi tiết: [REPORT](audit/S410-REPRO-01/REPORT.md) · [artifact_catalog.json](audit/S410-REPRO-01/artifact_catalog.json).
- **Còn mở:** bundle `outputs/s410_repro_inputs/s410_repro_inputs.zip` (SHA-256 `dcd4918a…`, gitignored) chưa có kho chung; người khác chưa thể tái tạo từ bộ artifact bàn giao cho đến khi bundle được đưa lên kho chia sẻ. Archive S44-004 không có trên máy, không cần cho bảng DEV-06.

## S410-DEV-06 — Bộ bàn giao: bảng bằng chứng thời gian Dev hợp nhất (319 claim Arm 1 R2) — 2026-11-30

- **Trạng thái (`AGENTS.md §5.1`):** `EXECUTED` (ngoại tuyến, 0 request mạng). Chốt **304/319 (95,30%)** làm kết quả kiểm chứng thời gian của mẫu Dev Arm 1 R2. 15 claim giữ `TIME_BASIS_UNVERIFIED` trong mẫu số 319 (R21: 5, R41: 3, R45: 7).
- **Bảng:** [claim_temporal_evidence.parquet](../outputs/s410_dev06_handoff/arm1_r2_seed20261129_8d5778a0/claim_temporal_evidence.parquet) (thư mục `outputs/`, không commit; SHA-256 `c09e99ea468c9b563f4ccb695c8196ec155d9f84d1f99aa22b4391186abc7bc1`). **Manifest:** [manifest.json](audit/S410-DEV-06/arm1_r2_seed20261129_8d5778a0/manifest.json) (bản sao trong hồ sơ audit; bản gốc nằm cạnh bảng trong `outputs/`). **Báo cáo:** [REPORT.md](audit/S410-DEV-06/arm1_r2_seed20261129_8d5778a0/REPORT.md).
- **Nguồn:** DEV-02 149 VnExpress; DEV-03 127 Tuổi Trẻ (7 claim R45 có lỗi kết nối, giữ là chưa xác định); DEV-04B 28 VnExpress; DEV-05 cung cấp lý do cho 8 claim R21/R41 và không bổ sung claim xác minh nào. Khóa DEV-01 `sample_lock.json` được giữ nguyên làm khung, khớp đúng 319 khóa `(reading_id, claim_index)`.
- **Kiểm nghiệm:** 12/12 test DEV-06 đọc lại Parquet từ đĩa (khóa, số đếm, truy ngược về trace và raw bytes, cờ tính lại từ cutoff trong replay manifest, 5 claim R12 bị loại tại Dev-T1, hai lần hợp nhất vào thư mục mới cho Parquet giống hệt byte). Cộng 7 test DEV-04/DEV-05: **19/19 đạt** (WSL, bộ phụ thuộc khóa). `ruff check --no-cache .` toàn repo: **đạt**.
- **Script DEV-05 đã khóa:** bản gốc nguyên byte nằm tại `docs/audit/S410-DEV-05/arm1_r2_seed20261129_8d5778a0/artifacts/s410_dev05_offline.py.txt` (SHA-256 `8a5fee532d74a571a966865503e67c9995210b0d5f21c0403a13909e1e2e05cd`). Bản làm việc đã bỏ 2 import không dùng, nên `s410_dev05_verify.py` từ chối chạy trên bản làm việc vì hash khác. Đây là hành vi đúng của guard; tái lập dùng artifact.
- **Ranh giới:** 95,30% là độ phủ bằng chứng thời gian trên mẫu 319 claim. Con số này không xác nhận chất lượng toàn corpus và không mở Gate A, G1/G2 hay Stage 4.11 production. Guard `_approved_temporal_inputs()` giữ nguyên.

## S410-DEV-05 — Đối chiếu ngoại tuyến 8 claim VnExpress còn thiếu (R21, R41) — 2026-11-30

- [Báo cáo DEV-05](audit/S410-DEV-05/arm1_r2_seed20261129_8d5778a0/REPORT.md) · khóa [scope_lock.json](audit/S410-DEV-05/arm1_r2_seed20261129_8d5778a0/scope_lock.json) · trace [claim_trace.csv](audit/S410-DEV-05/arm1_r2_seed20261129_8d5778a0/claim_trace.csv) · tóm tắt [dev05_summary.json](audit/S410-DEV-05/arm1_r2_seed20261129_8d5778a0/dev05_summary.json).
- **Trạng thái (`AGENTS.md §5.1`):** `EXECUTED` (Dev, ngoại tuyến, 0 request mạng). **Kết quả: 0/8 claim đạt.** Giữ nguyên **177/185** VnExpress và **304/319** toàn mẫu Dev.
- **Mắt xích còn thiếu:** R21 (5 claim) thiếu tiêu đề/sapo hoặc câu thân bài trong cả hai capture đã biết (2025-03-28 và 2025-04-03); c006 có một câu lặp hai lần trong nguồn. R41 (3 claim) không còn capture mới vì bản DEV-02 trùng byte với DEV-04; tiêu đề/sapo hiện tại vắng ở bản 2026-03-28.
- Bằng chứng địa phương cho hai URL đã dùng hết. Mọi dò archive tiếp cần ngân sách riêng và đăng ký trước.
- Lint: 2 F401 đã bỏ ở bản làm việc `scripts/s410_dev05_offline.py`; bản gốc giữ nguyên byte làm artifact (SHA-256 `8a5fee53…`, xem S410-DEV-06). Môi trường xác minh: WSL với `requirements.lock.txt`, vì Windows `.venv` bị Application Control chặn `pyarrow`.
- Guard Stage 4.10/4.11, Gate A, G1/G2 và `data/locked_test/` không đổi. Chưa commit.

## S410-DEV-04 và DEV-04B — kiểm chứng revision VnExpress — 2026-11-30

- [DEV-04](audit/S410-DEV-04/arm1_r2_seed20261129_8d5778a0/REPORT.md) đã chạy 36 lượt dò, thu 20 capture mới và 16 lượt trùng; 0/36 claim đạt theo quy tắc article-only và chỉ xét capture mới.
- [DEV-04B](audit/S410-DEV-04B/arm1_r2_seed20261129_8d5778a0/REPORT.md) đã chạy offline theo khóa riêng: 28/36 claim đạt khi xét tiêu đề, sapo và article trên 28 capture đã lưu. Độ phủ Dev hiện tại **304/319** (VnExpress 177/185, Tuổi Trẻ 127/134); còn 8 claim ở R21/R41 và 7 claim ở R45. Phạm vi xác minh chỉ ở mẫu Dev, guard và gate production tiếp tục đóng.
- Đính chính DEV-01: tái lập đúng hash tổng hợp danh sách span cho **319/319** claim và đối chiếu đủ 435 span. Kết quả 0/319 từng nêu trong DEV-04 dùng phép so sánh khác định nghĩa. 22 test mục tiêu và Ruff toàn repo đạt.

## S410-DEV-03 — Tra cứu & xác minh bản lưu công khai cho 30 URL Tuổi Trẻ — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** **`EXECUTED`** trong ngân sách `60 / 60` lượt dò HTTP GET công khai tới Wayback/Memento ([`scope_lock.json`](audit/S410-DEV-03/arm1_r2_seed20261129_8d5778a0/scope_lock.json), [`request_log.jsonl`](audit/S410-DEV-03/arm1_r2_seed20261129_8d5778a0/request_log.jsonl), [`claim_trace.csv`](audit/S410-DEV-03/arm1_r2_seed20261129_8d5778a0/claim_trace.csv), [`REPORT.md`](audit/S410-DEV-03/arm1_r2_seed20261129_8d5778a0/REPORT.md)); **`29 / 30` URL** truy cập được và **`127 / 134` claim Tuổi Trẻ (`94.78%`)** xác minh độc lập đủ hai lượt (`0` lỗi parser, `0` capture thiếu đoạn, `0` HTTP 404, `0` vi phạm toàn vẹn).
- **Độ phủ thời gian mới trên toàn mẫu Dev đã khóa (`319` claim):** **`276 / 319` (`86.52%`)** (`149 / 185` VnExpress từ `S410-DEV-02` + `127 / 134` Tuổi Trẻ từ `S410-DEV-03`); còn lại **`43 / 319` (`13.48%`)** ở `TIME_BASIS_UNVERIFIED` gồm `7` claim Tuổi Trẻ (`R45`, `ARCHIVE_UNREACHABLE_OR_BLOCKED` do `Connection refused` lúc nhịp 1s trước khi chuyển sang 5s) và `36` claim VnExpress (`18` bài có bản Wayback thiếu đoạn trích).
- **Cutoff & Guard:** `0 / 127` claim Tuổi Trẻ đổi trạng thái tại `Dev-T1 / Dev-T2 / Dev-T3` (độ trễ min `+0.0041`, median `+0.0532`, max `+4.8836` ngày); giữ nguyên `5` claim bài `R12` bị loại tại `Dev-T1` từ `S410-DEV-02`. Giữ [`_approved_temporal_inputs()`](../src/kg_pipeline/adjudicate.py#L130), `Gate A`, `G1/G2` và `Stage 4.11` production **đóng / BLOCKED**.

## S410-DEV-02 — Phục hồi & kiểm độc lập 149 claim VnExpress từ archive S44-004 — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** **`EXECUTED`** trên dữ liệu Dev + archive `S44-004` (`9d72dfce...`); xác minh độc lập đủ chuỗi **log → capture → raw bytes → văn bản → đoạn trích** đạt **`149 / 149`** (`100.00%`) nhóm phục hồi VnExpress, tức **`149 / 319`** (`46.71%`) mẫu Dev đã khóa (`170 / 319` giữ `TIME_BASIS_UNVERIFIED`: `134` Tuổi Trẻ + `36` VnExpress thiếu đoạn trích; `0` vi phạm toàn vẹn). Giữ nguyên cây lịch sử `data/stage_4_4_runs/`, giữ nguyên artifact Dev gốc và giữ [`_approved_temporal_inputs()`](../src/kg_pipeline/adjudicate.py#L130), Gate A, Stage 4.11 **đóng / BLOCKED**.
- **Chi tiết đối soát ([`scope_lock.json`](audit/S410-DEV-02/arm1_r2_seed20261129_8d5778a0/scope_lock.json) · [`sv_recovery_candidates.csv`](audit/S410-DEV-02/arm1_r2_seed20261129_8d5778a0/sv_recovery_candidates.csv) · [`recovery_trace.csv`](audit/S410-DEV-02/arm1_r2_seed20261129_8d5778a0/recovery_trace.csv) · [`REPORT.md`](audit/S410-DEV-02/arm1_r2_seed20261129_8d5778a0/REPORT.md)):**
  - `9 / 9` log `raw_acquisition_log.jsonl` khớp `evidence_file_sha256`; `33 / 33` phiên bản Wayback (`source_version_id`) khớp `archived_original_url`, `final_url`, header HTTP `memento-datetime`, URL timestamp `/web/<ts>id_/` và raw `.bin` (`0` sai lệch).
  - `149 / 149` claim đều có `probe_target_datetime` khác `archive_or_revision_datetime` (đã loại bỏ rủi ro thay nhầm `probe_target_datetime`). `104 / 149` claim có offset `[wb_start, wb_end)` trên bản Wayback dịch chuyển so với `R*.txt`; SHA-256 đoạn trích được tính trong lượt audit từ `R*.txt[start:end]` và khớp nguyên văn trên bản Wayback; `12` claim đạt trên `>= 2` bản lưu đã chọn bản sớm nhất.
  - Độ trễ `(verified_observed_at - old_dev_observed_at)`: min `+0.0219`, median `+1.0900`, max `+55.7186` ngày. Tại `Dev-T1` (`2025-08-31T23:59:59+00:00`), **`5` claim ở bài `R12` (`R12::c003, c006, c007, c008, c009`) chuyển từ `ELIGIBLE` sang `EXCLUDED`** vì capture Wayback xảy ra ngày `2025-09-09T08:32:06+00:00` (sau cutoff `Dev-T1`).
- **Bước kế tiếp cho `170` claim còn lại:** (1) xét đợt tra cứu archive công khai có giới hạn cho `134` claim Tuổi Trẻ; (2) tìm revision khác có chứa đoạn trích cho `36` claim VnExpress (trong `18` bài hỗn hợp).

## S410-DEV-01 — Đối soát chỉ đọc mẫu Dev `arm1_r2_seed20261129_8d5778a0` — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** Cuộc audit Dev **`EXECUTED`** ([`REPORT.md`](audit/S410-DEV-01/arm1_r2_seed20261129_8d5778a0/REPORT.md), [`sample_lock.json`](audit/S410-DEV-01/arm1_r2_seed20261129_8d5778a0/sample_lock.json), [`claim_trace.csv`](audit/S410-DEV-01/arm1_r2_seed20261129_8d5778a0/claim_trace.csv)); kết quả truy vết đủ độc lập theo `S410-01`: **`0 / 319` `VERIFIED`** (**`319 / 319` `MISSING_EVIDENCE`**, **`0 / 319` `INTEGRITY_VIOLATION`**, **`0 / 319` chưa kiểm**). Giữ [`_approved_temporal_inputs()`](../src/kg_pipeline/adjudicate.py#L130) đóng, giữ nguyên artifact Dev gốc, `Gate A`, `G1/G2` và `Stage 4.4 / 4.11+` production **BLOCKED**.
- **Khóa mẫu & kiểm tra khung (`sample_lock.json` `SHA-256: 64fab37a...`, `sample_list_sha256: a931e90e...`):** `60` nhóm tin, `60 / 60` bài có claim (`0` bài 0 claim), `319` claim khóa theo `(reading_id, claim_index)` (`0` thiếu ID, `0` trùng ID ghép, `0` thiếu mapping/source_version_id; `1` `source_ticket_id` tách `ADJ_0297`).
- **Kết quả hai lượt truy vết & đối soát (`claim_trace.csv` `SHA-256: 7bd2065b...`):**
  - Toàn bộ bytes/hash/offset hiện có trên disk khớp `100%` (`60 / 60` primary raw_blob, `60 / 60` `R*.txt`, `435 / 435` spans, `33 / 33` alt Wayback raw/body blobs).
  - Nguyên nhân thiếu chính (tổng `319`): `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_FILE_MISSING`: **`149`** (`vnexpress_sohoa`; bản chính live crawl + `publisher_declared_published_at`, bản Wayback thay thế trong `story_group_id` chứa khớp đoạn trích nhưng file proof `data/stage_4_4_runs/.../raw_acquisition_log.jsonl` thiếu trên disk), `PRIMARY_LIVE_CRAWL_NO_ARCHIVE_CAPTURE`: **`134`** (`tuoitre_congnghe`; hoàn toàn không có archive capture trong `v3_1`), `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_AND_SPAN_MISSING`: **`36`** (`vnexpress_sohoa`; bản Wayback thay thế thiếu log trên disk và không chứa đoạn trích).
  - Trên `30 / 30` bài `vnexpress_sohoa` có `archive_datetime` ở `sv` thay thế, `alt_earliest_archive_at` luôn muộn hơn `evidence_observed_at` cũ (`min +0.0219`, `median +1.0900`, `max +55.7186` ngày).
- **Quyết định tiếp theo:** Đánh giá khả năng **phục hồi provenance / capture lịch sử** (bắt đầu từ khôi phục `raw_acquisition_log.jsonl` cho nhóm `149` claim `vnexpress_sohoa`, sau đó đánh giá capture cho `134` claim `tuoitre_congnghe` và `36` claim còn lại); chưa gán nhãn lại hay thu thêm bài.

## S410-01 — Bắt buộc xác minh văn bản & đoạn trích trên capture — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** (`HIGH`, phạm vi Stage 4.10 `NEW_RUN_ONLY`; giữ nguyên đóng [`_approved_temporal_inputs()`](../src/kg_pipeline/adjudicate.py#L130) và chặn bàn giao Stage 4.11 tới khi đối chiếu mẫu Dev; chưa `EXECUTED / VERIFIED` trên production).
- **Khắc phục lỗ hổng ở [`temporal_normalization.py`](../src/kg_pipeline/temporal_normalization.py):**
  - [`_verify_claim_presence_in_source_version()`](../src/kg_pipeline/temporal_normalization.py#L252) nay từ chối fail-closed mọi capture thiếu hoặc rỗng `clean_text` (`CLEAN_TEXT_UNAVAILABLE`), thiếu hoặc sai định dạng 64-hex `evidence_text_hash` (`MISSING_EVIDENCE_TEXT_HASH`), offset ngoài biên (`INVALID_EVIDENCE_SPAN`), hoặc `sha256_text(clean_text[start:end]) != evidence_text_hash` (`EVIDENCE_SPAN_HASH_MISMATCH`); đồng thời [`_index_verified_proofs()`](../src/kg_pipeline/temporal_normalization.py#L189) dừng `RebuildBlocked` nếu `clean_text` bị sửa sai `body_sha256` hoặc sai `proof_sha256`.
  - Khi capture sớm hơn (`01/03`) thiếu căn cứ đoạn trích, caller tiếp tục xét capture muộn hơn; nếu mọi capture đều không đủ căn cứ đoạn trích, giữ claim ở `evidence_observed_at = null`, `TIME_BASIS_UNVERIFIED`, `temporal_eligible = false` kèm lý do cụ thể.
  - Bộ kiểm độc lập [`verify_stage410_artifacts()`](../src/kg_pipeline/temporal_normalization.py#L583) hỗ trợ đối chiếu `claims` và `source_versions` tham chiếu để re-check `body_sha256`, `source_url` và đoạn trích của từng claim đã xác minh — bắt `RebuildBlocked` ngay nếu đầu ra gắn nhầm claim vào capture tháng 3 thiếu bằng chứng đoạn trích.
- **Kiểm chứng & tính tất định ([`test_stage410_temporal_normalization.py`](../tests/kg_pipeline/test_stage410_temporal_normalization.py)):**
  - Tái lập RED trước khi sửa (`4 failed`: thiếu `clean_text` / thiếu `evidence_text_hash` từng đạt `verified=1`, và ca 2 phiên bản `01/03`–`01/04` nhận nhầm `01/03`).
  - Sau sửa: ca thiếu `clean_text` (`CLEAN_TEXT_UNAVAILABLE`) và giữ `clean_text` nhưng thiếu `evidence_text_hash` (`MISSING_EVIDENCE_TEXT_HASH`) đều đọc lại từ Parquet với `evidence_observed_at = null`, `TIME_BASIS_UNVERIFIED`, `temporal_eligible = false`; ca cùng URL `01/03` và `01/04` chọn đúng `01/04`, bị snapshot `15/03` loại bằng `FUTURE_EVIDENCE_OBSERVED_AT`, verifier độc lập bắt `RebuildBlocked` khi đầu ra bị gắn nhầm `sv_mar01`, và chạy 2 lượt hoán vị cho `SHA-256` trùng khớp trên cả 3 artifact (`claims_temporal.parquet`, `evidence_time_provenance.parquet`, `temporal_extraction_audit.csv`).
  - Chạy **20 suite** Stage 4.10 / `evidence_time` / `v4_step1` / C6 / C3 / contracts / extraction / adjudication / snapshot / scientific qua WSL Python 3.11.18: **236 passed, 0 failed** (`test_stage410_temporal_normalization.py`: `18 passed`); `ruff check --no-cache .`, `verify_w1.py --ci`, `verify_w7.py --ci` và `verify_g1.py --ci --code-checks` đạt.
- **Bước kế tiếp theo chỉ đạo:** Đối chiếu chỉ đọc trên một mẫu Dev có sẵn (chọn mẫu trước khi xem kết quả) để đo khả năng truy từ `claim_id` về phiên bản, đoạn trích và thời điểm capture thực tế cùng đếm từng lý do thiếu.

## Stage 4.10 — Chuẩn hóa bằng chứng thời gian (`Q2(a)`) — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** trong phạm vi hợp đồng artifact và kiểm thử fixture (`NEW_RUN_ONLY`; **chưa `EXECUTED / VERIFIED` trên production**; giữ nguyên đóng [`_approved_temporal_inputs()`](../src/kg_pipeline/adjudicate.py#L130), giữ nguyên bất biến `data/evolving_kg_downstream_v3_1/`, [`m1_acceptance_design_v2/`](audit/m1_acceptance_design_v2/manifest.json), [`m1_acceptance_design_v3/`](audit/m1_acceptance_design_v3/manifest.json), `config/ontology.yaml`, `data/manifests/sources.lock.json` và `data/locked_test/`; `Gate A`, `G1/G2` và `Stage 4.4 / 4.11+` production tiếp tục **BLOCKED**).
- **Quyết định nối tiếp & hợp đồng ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)):**
  - Ghi nối tiếp `c3_q2_stage410_temporal_evidence_approval_20261130` ở dòng `49` (tổng `85.899` byte, `49` dòng / `45` bản ghi JSON; bảo toàn nguyên vẹn **81.698 byte prefix** 48 dòng trước đó `SHA-256: a5038eb5a7d802ffb187c7df84c75a0bce2ef7716b03abcbe055f5900c4da59d`; log mới `SHA-256: 48d59d5d1f5667bfce3e88fbb37fe1e46b19812aa5ace2a69413d7098ae900bb`).
  - Cập nhật [`§Q2`](audit/m1_pi_proposals_20261127/C3_claims_fact_versions_mapping_DRAFT.md#L221-L256), [`docs/data_pipeline_spec.md`](data_pipeline_spec.md#L525-L530) (`§4.10` & `§14`), [`config/schema.yaml`](../config/schema.yaml) (`claims_temporal`, `evidence_time_provenance`), [`contracts.py`](../src/kg_pipeline/contracts.py) (schema PyArrow, PK/FK và validator hai chiều `Q2(a)`), [`acceptance_runner.py`](../src/kg_pipeline/acceptance_runner.py#L33) (`STAGES["4.10"]` gồm 3 đầu ra), [`evidence_time.py`](../src/temporal/evidence_time.py) (`BASIS_UNVERIFIED`, `STAGE_410_RULE_VERSION`) và [`prepare_m1_acceptance_package.py`](../scripts/prepare_m1_acceptance_package.py) (chỉ đưa vào `m1-acceptance-design-v4`, khóa bất biến `v2`/`v3`).
- **Triển khai Stage 4.10 ([`temporal_normalization.py`](../src/kg_pipeline/temporal_normalization.py)):**
  - Bảo toàn `1-1` mọi claim đầu vào theo `claim_id` sang cả 3 đầu ra (`claims_temporal.parquet`, `evidence_time_provenance.parquet`, `temporal_extraction_audit.csv`), cùng gắn `run_id`, `input_claims_sha256`, `temporal_policy_sha256` và `temporal_rule_version` trong `temporal_normalization_manifest.json`.
  - Chỉ cấp `evidence_observed_at` có múi giờ khi có bản lưu/bản sửa đổi công khai khớp `original_url`, `source_version_id`, `body_sha256`, file proof hợp lệ (`proof_sha256`), và vùng span/text chứa claim trên đúng phiên bản đó; confidence suy từ phân bậc `confidence_by_basis` trong policy (thiếu rule trong policy bị chặn fail-closed, không thay bằng `0.9`).
  - Claim chỉ có ngày bài báo tự khai, ngày sự kiện `valid_from`, replay request time hoặc `retrieved_at_real`, hoặc chỉ xuất hiện ở bản sửa mới chưa có capture: được giữ nguyên với `evidence_observed_at = null`, `evidence_time_basis = TIME_BASIS_UNVERIFIED`, `evidence_time_confidence = null`, `temporal_eligible = false` và `temporal_reason_code` tường minh.
  - Truy vết đa đường provenance (`winning_provenance_id`, `source_version_id`, `retrieval_id`, `proof_id`, `proof_path`, `body_sha256`) và dừng xác thực fail-closed (`RebuildBlocked`) nếu naive timestamp, sai `body_sha256`/`proof_sha256`, thiếu file proof hoặc trỏ sai URL/phiên bản bài.
- **Kết quả kiểm thử & fixture ([`test_stage410_temporal_normalization.py`](../tests/kg_pipeline/test_stage410_temporal_normalization.py)):**
  - Tái lập RED trước khi cài đặt (`ModuleNotFoundError: No module named 'kg_pipeline.temporal_normalization'`).
  - Trong fixture tổng hợp **7 claim đầu vào**: **2 claim xác minh hợp lệ** (`c1_ceo_0101` bản lưu `01/03`, loại ở snapshot `28/02` bằng `FUTURE_EVIDENCE_OBSERVED_AT` và mở ở `02/03`; `c7_multipath` truy vết nhánh sớm hơn `sv_m1` ngày `05/03`), **5 claim chưa xác minh được giữ đủ** với 5 lý do riêng (`CLAIM_ABSENT_IN_VERIFIED_CAPTURE`: 1, `DECLARED_DATE_ONLY_UNVERIFIED`: 1, `EVENT_DATE_ONLY_UNVERIFIED`: 1, `REPLAY_REQUEST_TIME_NOT_EVIDENCE`: 1, `RETRIEVED_AT_REAL_NOT_EVIDENCE`: 1); kiểm tra tái tạo 2 lần cho SHA-256 trùng khớp byte-for-byte trên cả 3 file đầu ra và `verify_stage410_artifacts` báo `PASS` (đồng thời bắt sai `proof_sha256` bằng `RebuildBlocked`).
  - Chạy **20 suite** Stage 4.10 / C3 / C6 / temporal / contracts / extraction / adjudication / snapshot / scientific qua WSL Python 3.11.18: **231 passed, 0 failed**; `audit_machine_contract(ROOT, ["claims_temporal", "evidence_time_provenance"])` đạt `PASS`; `ruff check --no-cache .`, `verify_w1.py --ci`, `verify_w7.py --ci` và `verify_g1.py --ci --code-checks` đạt.

## C3–Q7 (`assertion_status`) — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** trong phạm vi hợp đồng, luồng đọc/ghi `claims → C6 → fact_versions → snapshot`, và kiểm thử fixture/Parquet (`NEW_RUN_ONLY`; **chưa `EXECUTED / VERIFIED` trên production**; giữ nguyên bất biến [`m1_acceptance_design_v2/`](audit/m1_acceptance_design_v2/manifest.json), [`m1_acceptance_design_v3/`](audit/m1_acceptance_design_v3/manifest.json) và `data/evolving_kg_downstream_v3_1/`; guard [`_approved_temporal_inputs()`](../src/kg_pipeline/adjudicate.py#L130) của Stage 4.10, `Gate A`, `G1/G2` và `Stage 4.4 / 4.11+` production tiếp tục **BLOCKED**).
- **Quyết định nối tiếp ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)):** Ghi `c3_q7_assertion_status_approval_20261130` ở dòng `48` (bảo toàn nguyên vẹn **78.519 byte prefix** 47 dòng trước đó `SHA-256: bf34e59584e195b5a800669f48c9a549e3202dcf7080039ae661b0bfb77cfcc3`); đồng bộ [`§Q7`](audit/m1_pi_proposals_20261127/C3_claims_fact_versions_mapping_DRAFT.md) và [`docs/data_pipeline_spec.md`](data_pipeline_spec.md).
- **Chuẩn hóa một quy tắc duy nhất (`derive_assertion_status` / `try_derive_assertion_status_from_row` trong [`src/temporal/schema.py`](../src/temporal/schema.py)):**
  - Duyệt ba giá trị `ASSERTED`, `NEGATED`, `HEDGED` từ hai cờ Boolean tường minh (`(False, False)->ASSERTED`, `(True, False)->NEGATED`, `(False, True)->HEDGED`, `(True, True)` bị chặn mâu thuẫn; không dùng `bool(...)`, không tự điền `False`; chuỗi `"false"`, `null`, thiếu cờ bị chặn fail-closed với lý do `MISSING_OR_INVALID_ASSERTION_FLAGS` và không thể qua reader vào `POLICY_AUTO_ACCEPT`; nếu đầu vào có sẵn `assertion_status` thì phải khớp hai cờ).
  - Đồng bộ [`support_policy.py`](../src/kg_pipeline/support_policy.py), [`contracts.py`](../src/kg_pipeline/contracts.py), [`adjudicate.py`](../src/kg_pipeline/adjudicate.py) (reader & serializer), [`extract.py`](../src/kg_pipeline/extract.py), [`snapshot_runner.py`](../src/kg_pipeline/snapshot_runner.py), [`snapshot.py`](../src/temporal/snapshot.py) & [`acceptance_temporal.py`](../src/kg_pipeline/acceptance_temporal.py) (loại `NEGATED`/`HEDGED` bằng `ASSERTION_NOT_ASSERTED`, giữ `ASSERTED` + `ANNOUNCED` ở `FactVersion` theo luật `released_by`), [`config/schema.yaml`](../config/schema.yaml) và [`prepare_m1_acceptance_package.py`](../scripts/prepare_m1_acceptance_package.py) (hỗ trợ gói ứng viên `m1-acceptance-design-v4` chứa Q7 trong khi khóa bất biến `v2` & `v3`).
- **Kiểm thử & cổng xác minh sau hoàn thiện Q7:**
  - Tái lập RED trước khi sửa ở [`test_c6_support_policy.py`](../tests/kg_pipeline/test_c6_support_policy.py) (`2 failed`: thiếu cờ được `bool(...)`/`row.get(..., False)` biến thành `ASSERTED`).
  - Sau sửa, **17 suite** C6/C3/hợp đồng/adjudication/extraction/snapshot/temporal/scientific (`test_c6_support_policy.py`, `test_c3_contract_temporal.py`, `test_typed_contract_audit.py`, `test_adjudication_provenance.py`, `test_adjudication.py`, `test_acceptance_temporal.py`, `test_acceptance_runner.py`, `test_acceptance_contract.py`, `test_input_contracts.py`, `test_extraction_provenance.py`, `test_snapshot_provenance.py`, `test_snapshot_runner_fail_closed.py`, `test_vertical_slice_m1.py`, `tests/temporal/test_snapshot.py`, `tests/temporal/test_ontology_v2_projection.py`, `tests/scientific/test_claim_provenance_chain.py`, `tests/scientific/test_temporal_axis_separation.py`) qua WSL Python 3.11.18: **197 passed, 0 failed, 0 skipped** (gồm round-trip Parquet `ASSERTED`/`NEGATED`/`HEDGED`, reader thật chặn thiếu cờ/null/`"false"`/`(True,True)`, và projection loại `HEDGED`/`NEGATED`, giữ `ASSERTED` + `ANNOUNCED` khỏi `snapshot_edges`).
  - `ruff check --no-cache .`: **All checks passed**; `verify_w1.py --ci`: **PASS**; `verify_g1.py --ci --code-checks` (qua WSL): **4 passed (`CODE_CONFORMANCE_PASS`)**; `verify_w7.py --ci`: exit **0**.
- **Giai đoạn kế tiếp:** Hợp đồng artifact thời gian **Stage 4.10** (mỗi claim truy được `evidence_observed_at`, `evidence_time_basis` và bằng chứng đi kèm); giữ `_approved_temporal_inputs()` đóng tới khi kiểm chứng xong.

## C6-SUPPORT-01 — Chốt S1, S2=A1, S3, S4 & kiểm thử — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** **`IMPLEMENTED / TESTED`** trong phạm vi chính sách, cấu hình, engine và fixture (`NEW_RUN_ONLY`; **chưa `EXECUTED / VERIFIED` trên production**; `Q7` `assertion_status` và Stage 4.10 vẫn là phụ thuộc bắt buộc trên dữ liệu thật; guard [`_approved_temporal_inputs()`](../src/kg_pipeline/adjudicate.py#L130), `Gate A`, `G1/G2` và `Stage 4.4 / 4.11+` production giữ **BLOCKED**).
- **Quyết định nối tiếp ([`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)):** Ghi `c6_support_01_approval_20261130` (bảo toàn nguyên vẹn **74.289 byte prefix** 46 dòng trước đó SHA-256 `f463f8b1873f0199c1e60f23e752deedada4afe953d0f0b6a61a36c692d5b3ce`):
  - **S1:** Cùng đầu báo nhiều URL/crawl tối đa `1` origin; hai báo cùng dẫn SCMP/thông cáo gộp về `1` origin giữ đủ `claim_provenance`; chỉ tính `>= 2` origin khi có `origin_basis_ref` chứng minh độc lập; `story_group_id` chỉ gộp khi có căn cứ copy/tái đăng/thượng nguồn được duyệt; thiếu căn cứ giữ `UNKNOWN`.
  - **S2 (`A1`):** 6 quan hệ sản phẩm/kỹ thuật nhận từ `1` origin đăng ký hợp lệ + `ASSERTED` + span + thuộc tính đủ + không xung đột (giữ nguyên quy tắc chiếu lên snapshot); 5 quan hệ tổ chức/nhân sự/giao dịch đòi chứng cứ trực tiếp (hồ sơ/tuyên bố chính thức/phát ngôn nêu chủ thể xác định) — tin đồn, `acquired_by` đang đàm phán (`NEGOTIATING`), `is_CEO_of` `"cựu CEO"` hoặc 2 `REGULAR` CEO chồng nhiệm kỳ đều đi vào `PENDING_REVIEW`. Lưu ý từ PI: tỷ lệ `3/1.790` ở cấp nhóm tin không cho phép suy diễn `> 99%` claim pending; tỷ lệ pending cần đo sau theo từng quan hệ với mẫu số là claim.
  - **S3:** Thay quyền quyết định của `WHITELIST_SOURCES` ở [`adjudicate.py`](../src/kg_pipeline/adjudicate.py) bằng [`configs/c6_support_policy.yaml`](../configs/c6_support_policy.yaml) (`c6_support_policy_v1`, file SHA-256 `4ee1d0ee...`, semantic SHA-256 `1428a6cc...`) và `source_registry`; ghi phiên bản/hash policy, `basis_ref`, `sufficient_support_claim_ids`, và bằng chứng thời gian vào mọi quyết định.
  - **S4:** Support đồng thuận ghi append-only `source_support_events` (không sửa `FactVersion` cũ, không tăng `snapshot_edges`); `correction`/`closure`/`retraction` phải có `supersedes_version_id` cùng `LogicalFactID` và căn cứ tường minh; thiếu căn cứ giữ `PENDING_REVIEW`.
- **Kiểm thử & lint (`AGENTS.md §5.2`):** [`tests/kg_pipeline/test_c6_support_policy.py`](../tests/kg_pipeline/test_c6_support_policy.py) cùng các suite hồi quy và `ruff` được chạy xác minh sau lần sửa cuối.

## C3-Q4-01 — Bước 3 theo ủy quyền — 2026-11-30

- Quyết định `c3_q4_01_mapping_late_support_selection_20261130` áp dụng cho hợp đồng và fixture trong run mới. Bản ghi mới đính chính bằng tham chiếu hash temporal của quyết định Q3/Q4/Q14 cũ. Prefix cũ có SHA-256 `53af10b170c7d1a232abb395180d4fb0cc5c5025b3f12ba650698691ee232147`.
- `IMPLEMENTED / TESTED`. Trong tập claim đủ điều kiện, chọn nguồn muộn nhất, hòa theo retrieval_id rồi provenance_id. Kiểm tra thời điểm nhận fact dựa trên nguồn và mapping bắt buộc. Fixture nguồn ngày 01/05, mapping ngày 03/05 giữ nguyên hai mốc và loại fact tại cutoff 02/05.
- WSL Python 3.11: tái lập RED (1 failed); sau sửa, 110 passed trong 7 file test C3, hợp đồng, adjudication, provenance, temporal, snapshot và ontology. Ruff toàn repo đạt. Chưa chạy full suite hoặc production. Guard Stage 4.10, Gate A, G1/G2 và Stage 4.4 / 4.11+ production vẫn BLOCKED.

## C3-Q4-01 — Fixture TDD và đề xuất Q4 hẹp — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** Bước 1 (test TDD RED) và Bước 2 (đề xuất PI) ở mức `IMPLEMENTED / TESTED` trong phạm vi fixture và tài liệu (**chưa sửa `src/`**, **chưa `EXECUTED / VERIFIED` trên production**; `Q5` giữ ở `IMPLEMENTED / TESTED`; `Gate A`, `G1/G2` và `Stage 4.4 / Stage 4.11+` production tiếp tục **BLOCKED**).
- **Bước 1 (TDD RED — [`tests/kg_pipeline/test_c3_contract_temporal.py`](../tests/kg_pipeline/test_c3_contract_temporal.py#L635-L880)):**
  - Bổ sung `test_c3_q4_01_mapping_arrives_after_all_sources_keeps_source_date_and_acceptance_clock` cho kịch bản nguồn quan sát `2025-05-01`, ánh xạ thực thể bắt buộc khả dụng `2025-05-03`, không có nguồn mới ngày `03/05`.
  - Xác nhận đúng hành vi ở `resolve_entity_mapping_at_cutoff`, `adjudicate_claims` (`UNRESOLVED_ENTITY`), `acceptance_at` (`2025-05-03`, chặn lùi về `2025-05-01`), `build_snapshot_edges_and_support` (`FUTURE_KG_ACCEPTANCE` ở `02/05`, mở edge ở `03/05`), `snapshot_triples` (`NOT_ACCEPTED_AS_OF` / `FUTURE_MAPPING` ở `02/05`), và round-trip Parquet `fact_versions` giữ nguyên `evidence_observed_at = 01/05`.
  - Tại dòng `872`, lời gọi `select_decisive_fact_support(supports, acceptance_time=accepted_time)` hiện **FAIL có chủ đích (TDD RED)** với `ContractError` tại [`src/kg_pipeline/adjudication.py`](../src/kg_pipeline/adjudication.py#L99-L103) vì hàm đang đòi `evidence_observed_at == acceptance_time`.
- **Bước 2 (Đề xuất Q4/Q14 hẹp chờ PI duyệt — [`C3_claims_fact_versions_mapping_DRAFT.md`](audit/m1_pi_proposals_20261127/C3_claims_fact_versions_mapping_DRAFT.md#L257-L306)):**
  - Ghi đề xuất `C3-Q4-01 · HIGH` tại `§Q4`, `§Q14` và `§9`: giới hạn miền chọn trong tập bằng chứng thực sự cần (`sufficient_support_claim_ids`), chọn `max(evidence_observed_at)` hòa lấy `retrieval_id` nhỏ nhất (rồi `provenance_id`), giữ nguyên mốc nguồn thực (`01/05`) trên `fact_versions`, tách khỏi `accepted_into_kg_at` (`03/05`), và bắt buộc fail-closed khi thiếu mapping hợp lệ giải trình `accepted_into_kg_at > max(evidence_observed_at)`.
  - Bổ sung ghi chú căn cứ phê duyệt tại `§Q3`, `§Q4`, `§Q5`, `§Q9`, `§Q14`.
- **Đối soát [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl) (không thêm mục mới cho `C3-Q4-01`, giữ nguyên 45 dòng / 41 bản ghi JSONL hợp lệ; prefix 42 dòng đầu 64.551 byte SHA-256 `f224fecf89533c00...`):**
  - Các hash binding khớp 64 ký tự hex trên disk: `support_revision.md` (`afd0a082...`), `config/ontology.yaml` (`51bb40fb...`) và `identity.md` (`e235c951...`).
  - Sai khác ghi nhận ở dòng `44` (`c3_q3_q4_q14_provenance_and_acceptance_rule_20261130`): trường `bindings.temporal_sha256` ghi `b2a31898f0f0a7048e40948bae976f25fea55c97ee86abdcc321aa762f73b2` (**62 ký tự hex**), không khớp SHA-256 thật của [`temporal.md`](audit/m1_acceptance_design_v2/temporal.md) trên disk và [`manifest.json`](audit/m1_acceptance_design_v2/manifest.json) (`b2a31898f0f0a3e7606299e718507ea04d639fbe5b3f54460628ac12d965bd4a`).
  - Giới hạn xác minh độc lập: các bản ghi ngày `2026-11-30` (dòng 43–45) đều căn cứ *"PI phê duyệt trực tiếp trong phiên"*, chưa có bằng chứng ký/duyệt độc lập ngoài phiên.
- **Kiểm thử & cổng kiểm tra sau cập nhật:**
  - `tests/kg_pipeline/test_c3_contract_temporal.py` (Python 3.11.18 WSL): **14 passed, 1 failed** (duy nhất ca TDD RED `C3-Q4-01`).
  - Bộ 7 file C3 + temporal (`test_c3_contract_temporal.py`, `test_typed_contract_audit.py`, `test_adjudication.py`, `test_acceptance_temporal.py`, `test_acceptance_runner.py`, `test_acceptance_contract.py`, `tests/temporal/test_snapshot.py`): **113 passed, 1 failed** (6 file còn lại đạt **99 passed, 0 failed**).
  - `.venv\Scripts\python.exe -m ruff check --no-cache .`: **All checks passed**; `verify_w1.py --ci`: **PASS**; `verify_g1.py --ci --code-checks`: **4 passed (`CODE_CONFORMANCE_PASS`)**; `verify_w7.py --ci`: exit **0**.
- **Chặn bước tiếp theo:** Chưa sửa `src/kg_pipeline/adjudication.py` và giữ nguyên guard [`_approved_temporal_inputs()`](../src/kg_pipeline/adjudicate.py#L130) cho tới khi PI phê duyệt phương án `C3-Q4-01`.

## C3 Q5(a), Q3/Q4+Q14 & Q9 (`logical_fact_id_v2`) — 2026-11-30

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** `IMPLEMENTED / TESTED` trong phạm vi fixture, hợp đồng Parquet và unit/projection tests (**chưa `EXECUTED / VERIFIED` trên production**; `Gate A`, `G1/G2` và `Stage 4.4 / Stage 4.11+` production tiếp tục **BLOCKED**; chỉ áp dụng `NEW_RUN_ONLY`, giữ nguyên bất biến toàn bộ `data/evolving_kg_downstream_v3_1/`, `docs/audit/m1_acceptance_design_v2/`, `config/ontology.yaml`, `data/manifests/sources.lock.json` và `data/locked_test/`).
- **Ghi nhận quyết định nối tiếp trong [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl)** (bảo toàn nguyên vẹn **64.551 byte prefix** cũ; tổng **41** dòng hợp lệ từ `38` quyết định trước):
  - **`c3_q5_valid_from_nullable_approval_20261130`** (Q5(a), phạm vi `claims → fact_versions`, dẫn Ontology 2.0 / [`AMEND-2026-003`](../amendments/AMEND-2026-003.yaml)): `valid_from` là nullable ở cả `claims` và `fact_versions` (phân biệt đầu vào `valid_from_extracted` trên `extracted_claims` với đầu ra `valid_from`); thiếu ngày bắt đầu giữ `evidence_observed_at` + dẫn chứng, đặt `valid_from = null`, `valid_from_inferred = false`, không lấy `evidence_observed_at` / ngày đăng bài thay thế; truy vấn nhiệm kỳ trả `UNKNOWN`; `valid_from_inferred = true` khi thiếu `valid_from` bị chặn fail-closed. Đồng bộ gói ứng viên mới [`docs/audit/m1_acceptance_design_v3/`](audit/m1_acceptance_design_v3/manifest.json) (`package_version = m1-acceptance-design-v3`, `runtime_apply_allowed = false`, bổ sung các cột Ontology 2.0, chưa thêm `assertion_status` chờ Q7) trong khi giữ nguyên bất biến từng byte gói [`m1_acceptance_design_v2/`](audit/m1_acceptance_design_v2/manifest.json); [`acceptance_runner.py`](../src/kg_pipeline/acceptance_runner.py) đọc đúng phiên bản `v3`. Chặn `valid_from_inferred=True` thiếu ngày tại [`contracts.py`](../src/kg_pipeline/contracts.py), [`acceptance_contract.py`](../src/kg_pipeline/acceptance_contract.py), [`src/temporal/schema.py`](../src/temporal/schema.py), [`adjudication.py`](../src/kg_pipeline/adjudication.py) và [`adjudicate.py`](../src/kg_pipeline/adjudicate.py) (`_fact_version_from_row` + [`snapshot_runner.py`](../src/kg_pipeline/snapshot_runner.py)).
  - **`c3_q3_q4_q14_provenance_and_acceptance_rule_20261130`** (Q3(a) + Q4(b) + Q14, đối chiếu [`support_revision.md`](audit/m1_acceptance_design_v2/support_revision.md) `afd0a082...` và [`temporal.md`](audit/m1_acceptance_design_v2/temporal.md) `b2a31898...`): giữ toàn bộ đường dẫn nguồn qua `claim_provenance` (Q3(a)); bổ sung `select_decisive_fact_support()` trong [`adjudication.py`](../src/kg_pipeline/adjudication.py) chọn support quyết định thời điểm `accepted_into_kg_at` theo C3-TEMPORAL-01 §4 (hòa theo `retrieval_id` nhỏ nhất, Q4(b)); **tiếp tục giữ fail-closed ở [`adjudicate.py`](../src/kg_pipeline/adjudicate.py) (`_approved_temporal_inputs`)** chặn sinh `accepted_into_kg_at` cho tới khi chốt luật `C6-SUPPORT-01` theo từng quan hệ và có đầu ra Stage 4.10.
  - **`c3_q9_logical_fact_id_rule_v2_approval_20261130`** (Q9, dùng [`config/ontology.yaml`](../config/ontology.yaml) `v2.0` SHA-256 `51bb40fb...` và [`identity.md`](audit/m1_acceptance_design_v2/identity.md) `e235c951...`): nâng [`compute_logical_fact_id()`](../src/temporal/snapshot.py) lên `LOGICAL_FACT_ID_RULE_VERSION = "logical_fact_id_v2"` (`{rule_version}__{sha256[:24]}`), chuẩn hóa đối xứng cặp `(subject, object)` cho `symmetric: true` (`partners_with`), bảo toàn thứ tự `logical_key` và thêm cột `logical_fact_id_rule_version` vào `fact_versions` ([`config/schema.yaml`](../config/schema.yaml), [`contracts.py`](../src/kg_pipeline/contracts.py), [`src/temporal/schema.py`](../src/temporal/schema.py), [`adjudication.py`](../src/kg_pipeline/adjudication.py), [`adjudicate.py`](../src/kg_pipeline/adjudicate.py), [`snapshot_runner.py`](../src/kg_pipeline/snapshot_runner.py)).
- **Kiểm thử đã chạy (CPython 3.11.18 Ubuntu WSL cho các suite dùng `pyarrow.parquet` và `.venv` cho lint/cổng kiểm tra):**
  - Bộ 5 suite Q5 + contract/runner (`test_c3_contract_temporal.py`, `test_typed_contract_audit.py`, `test_adjudication.py`, `test_snapshot.py`, `test_acceptance_temporal.py`, `test_acceptance_runner.py`, `test_acceptance_contract.py`) + mở rộng 13 file Part 1/Part 2: **137 passed, 0 failed**.
  - Toàn bộ kho (`pytest` qua WSL): **945 passed, 10 skipped, 2 failed** (giữ nguyên 2 lỗi có sẵn ngoài phạm vi: `test_m2_measurement_v2.py` thiếu `experiment_manifest.json` của `outputs/m2_backbone/20261014T034042Z_65c464ba` và `test_x1_execution.py` `X1_GOLD_LEDGER_MANIFEST_MISMATCH`).
  - `ruff check --no-cache .`: **All checks passed**; `verify_w1.py --ci`: **PASS**; `verify_g1.py --ci --code-checks`: **4 passed (`CODE_CONFORMANCE_PASS`)**; `verify_w7.py --ci`: exit **0**.
- **Còn mở trước khi bỏ chặn M1:** `config/schema.yaml` `physical_contract` vẫn `BLOCKED` cho các bảng còn lại (đặc biệt `accepted_into_kg_at`, `raw_source_id` ở `claims`, `Q6`, `Q7` `assertion_status`, `Q8`, `Q10`–`Q13`, luật `C6-SUPPORT-01` per-relation, đầu ra Stage 4.10 và gói ứng viên `v4` sau khi chốt nốt phần C3).


## ST-01 — phê duyệt thứ tự supersession / valid_to — 2026-11-28

- **IMPLEMENTED:** PI đã duyệt đúng năm bước; append một quyết định `st_01_supersession_before_valid_to_approval_20261128` lúc `2026-11-28T12:03:55+00:00`, giữ nguyên 61.520 byte prefix, 37 → 38 mục. [AMEND-2026-005](../amendments/AMEND-2026-005.yaml) đăng ký `supersession_before_valid_to_v1`; §4.17 dẫn căn cứ và tách rõ supersession → tombstone → expiration.
- **TESTED:** **56 passed** cho `tests/temporal/test_snapshot.py` và `tests/kg_pipeline/test_acceptance_temporal.py`, Python 3.11.18 WSL; `ruff check .` đạt. Hồi quy bản đóng hết hạn vẫn supersede bản mở đã có đầy đủ ở builder và bộ tái dựng độc lập, nên giữ nguyên mã/test, không thêm ca trùng.
- **Chưa EXECUTED / VERIFIED production.** Gate A, G1/G2 và Stage 4.4 production vẫn BLOCKED. Không chạy lại full suite hoặc xử lý hai lỗi M2/X1 ngoài phạm vi.
- **C3 còn chờ:** quy tắc `valid_from = null`, Q4, Q14 và C6-SUPPORT-01 chưa được duyệt; không sửa schema, mapping C3, enum revision hoặc producer acceptance clock. [Báo cáo ST-01](audit/ST-01/REPORT.md). Dừng tại đây để trình hợp đồng claims → fact_versions riêng.


## S44-004 — phê duyệt và kiểm chứng lịch sử — 2026-11-28

- **IMPLEMENTED:** append riêng hai quyết định PI (`acquisition_success_v2` cho mọi run và `historical_target_level_v1` chỉ v3.1), ghi nhận thực tế `2026-11-28T10:43:45+00:00`; giữ nguyên 57.505 byte decision-log prefix, không đặt tên cá nhân người duyệt. [AMEND-2026-004](../amendments/AMEND-2026-004.yaml) đã APPROVED; adapter lịch sử dùng chung CLI/gate, run mới vẫn cần WAL theo `attempt_id`.
- **TESTED:** lịch sử + WAL **20 passed**; sau bổ sung 2 ca, bộ lịch sử cuối **15 passed**; `ruff check .` đạt. Static review độc lập không có finding. Diff tracked thuộc S44-004 đạt; `git diff --check` toàn cây còn whitespace có sẵn ở `.gitignore` và `docs/index.html`, hai file được giữ nguyên.
- **EXECUTED / VERIFIED — HISTORICAL_TARGET_LEVEL:** đối soát chỉ đọc archive đúng hash và kiểm độc lập **59 member, 27 log, 5.270/5.270 target, 5.271 outcome**, final **5.210 success / 60 failure**, giữ cả hai dòng target lặp. Reconciliation tái tạo trùng từng byte hash khóa `764ad2b0f4f66f40910bd4c8bbe778d4bddef56aa0081363954e035582842da3`. Eligibility impact chạy lại chặn 61 failure, giữ 5.210 success; comparison trùng hash `d4b84eb8bd5f2b44d12c66eb25d18a7384d558416081afa55b4954501c947aaa`.
- **Runtime:** Python Windows tồn tại nhưng bị hạn chế truy cập/chặn DLL (`select`, rồi Parquet); không phải runtime bị mất. Kiểm chứng thực hiện bằng CPython **3.11.18 trên Ubuntu WSL**, dependency theo lock; không sửa Application Control. Kết nối và archive đã có, không còn blocker của S44-004.
- **Hồi quy mở rộng chưa hoàn tất:** dừng lượt toàn repo sau **926 pass, 10 skip, 2 fail** (thiếu manifest M2 và `X1_GOLD_LEDGER_MANIFEST_MISMATCH`), không công bố full-suite PASS. Không sửa hai vấn đề ngoài phạm vi này.
- **Ranh giới:** ba giới hạn lịch sử vẫn còn (14 retry thiếu outcome từng try, không loại trừ run chưa ghi log, 7 failure HTTP 200 thiếu chi tiết). Đây không phải attempt-level WAL PASS; **Gate A, G1/G2 và Stage 4.4 production vẫn BLOCKED**. Không acquisition, sửa artifact lịch sử/source lock/protocol hoặc chuyển stage. [Báo cáo và bằng chứng](audit/S44-004/REPORT.md).


## Đóng hồ sơ Pilot X1 Gold v1.1 — NO-GO — 2026-11-27

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** **`EXECUTED` · `NO-GO`** *(chưa thực hiện chấm lại độc lập từ cache, nên giữ mức `EXECUTED`, chưa nâng lên `VERIFIED`)*.
- **Ngữ cảnh thực thi:** `commit=bd9be962c04fc044a293eb4eab58ca7e23aa2def` (`bd9be96`), `dirty_state=true`, model `gemini-3.1-flash-lite` (`temperature=0`), manifest phê duyệt [`gold_freeze_bd9be96.json`](../outputs/x1_reextraction_pilot/live_20261118T054022Z_c4f94cf0/gold_freeze_bd9be96.json), Ontology 1.1 (`1ec42b00688541b8dbb3a4a1609f109f18760f2ce990421ef2e74784e1c92a61`), Prompt v3 (`19a02ec5500138f5d43cde778fd915c1fb0b82126f6c1062faa924fb4648ba7d`).
- **Báo cáo gốc:** [`outputs/x1_reextraction_pilot/live_20261118T054022Z_c4f94cf0/gold/report.json`](../outputs/x1_reextraction_pilot/live_20261118T054022Z_c4f94cf0/gold/report.json) (`SHA-256: 1b31a2a096c209c7a6d4dc8edc08bea2ee64efcb0ebbf95476d404ce0a29b325`).
- **Sáu tiêu chí GO/NO-GO (hoàn tất `50/50` bài Gold; `TP=84`, `FP=59`, `FN=75`, `F1=0,5563`):**
  - `precision_point`: **`0,5874`** (`84/143 < 0,85` → **FAIL**).
  - `precision_ci_lower`: **`0,4759`** (95% bootstrap CI `[0,4759; 0,7020] < 0,75` → **FAIL**).
  - `recall_point`: **`0,5283`** (`84/159 < 0,60` → **FAIL**; 95% CI `[0,4286; 0,6382]`).
  - `correct_asserted_facts_per_article`: **`1,68`** (`84/50 < 2,5` → **FAIL**).
  - `terminal_failure_articles`: **`0`** (`<= 2` → **PASS**).
  - `span_verified_rate`: **`1,0000`** (`144/144 >= 0,95` → **PASS**).
- **Baseline `v1_local` (trên đúng `40` bài VnExpress):** `TP=29`, `FP=13`, `FN=118`, Precision `0,6905`, Recall `0,1973`, F1 `0,3069`, `0,725` fact đúng/bài (trên cùng 40 bài VnExpress, Gemini đạt `TP=74`, `FP=50`, `FN=73`, Precision `0,5968`, Recall `0,5034`, F1 `0,5461`, `1,85` fact đúng/bài).
- **Chẩn đoán lặp (`10/10` bài lặp):** `valid_pairs=10`, `failed_pairs=0`, **`mean_jaccard=1,0`**.
- **Sổ lượt & ngân sách:** `95/190` lượt đặt chỗ (`33` Dev + `50` Gold chính + `10` lặp + `2` retry); **`4,615896 USD`** là tổng tiền đặt chỗ (ceiling) cho toàn pilot trong trần `10,00 USD`.
- **Quyết định & bước tiếp theo:** dừng phương án X1 hiện tại trước bước tái trích xuất toàn tập. Giữ nguyên báo cáo và tập Gold 50 bài (`b29f522b47f72df9ddca4ad2d76de4a4285c17ac067714961057c53a45471aef`) để đối chiếu; mọi thử nghiệm prompt/model mới phải mở đăng ký mới và mẫu Gold mới ([`configs/x1_reextraction_pilot_v34.yaml`](../configs/x1_reextraction_pilot_v34.yaml#L123-L124)). Ưu tiên quay lại M1: đối chiếu 9/17 bảng lệch schema, chọn một sai lệch chặn Gate A và tái lập bằng kiểm thử nhỏ trong khi các cổng production vẫn **BLOCKED**.

## Kiểm chứng lại trạng thái & lộ trình tới W8 — 2026-11-25

- **Phạm vi:** chỉ đọc mã và chạy lại kiểm thử trên HEAD `239b794` (cùng các tệp chưa commit). Không chạy stage production, không commit, chưa chạm `data/locked_test/`. Bản đầy đủ: Phần 7 của [`docs/index.html`](index.html#trang-thai).
- **Kết quả chạy lại:** `ruff check .` 0 lỗi · `verify_w1.py --ci` PASS (scaffold) · `audit_machine_contract()` **BLOCKED** (schema `1.0.0`, 17 bảng, `physical_contract` BLOCKED) · toàn bộ `pytest`: **855 pass, 10 skip, 1 fail** trên 866 test (con số `356/356` ở mục Bước 5A chỉ là tập con). `verify_g1.py` chưa chạy lại.
- **Vấn đề mới (chặn Pha 0):**
  - `ST-01` (HIGH): HEAD đã có quy tắc lọc `valid_to` *sau* supersession trong [`snapshot.py`](../src/temporal/snapshot.py), nhưng đoạn spec trong [`data_pipeline_spec.md`](data_pipeline_spec.md) và 2 test đi kèm chưa commit; không có mục decision_log/amendment cho quyết định này.
  - `ST-02` (HIGH): [`AMEND-2026-002.yaml`](../amendments/AMEND-2026-002.yaml) chưa có trong Git; phải commit trước khi chạy X1 Gold.
  - `ST-03` (HIGH): ở HEAD, `sources/Research_Execution_Plan_v1.0.md` và `v1.1_Patch.md` (LF) lệch SHA-256 với `sources.lock.json`; bản CRLF trong thư mục làm việc khớp. Phải commit bản này, không được trả lại.
  - `ST-04` (MEDIUM): `test_current_candidate_reports_remaining_registration_without_execution` fail vì thiếu `outputs/m2_backbone/20261014T034042Z_65c464ba/experiment_manifest.json` (thư mục bị gitignore).
  - `ST-05` (LOW): `.serena/` chưa nằm trong `.gitignore`.
- **Chờ PI quyết:** S1–S4 (đề xuất và điều kiện ở Phần 7 của `docs/index.html`); quy tắc snapshot ở `ST-01`; cách xử lý `ST-04`; có commit `docs/superpowers/`, `research_notes/`, `scripts/build_gold_adjudicated.py`, `scripts/verify_gold_deep.py` hay không.

## Bước 5A + 5B · Đồng bộ mã nguồn Ontology 2.0 & Stage 7 Dev Replay (D1) — 2026-11-25

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** `IMPLEMENTED / TESTED` cho Bước 5A + vá lọc `Q2`, và `EXECUTED / VERIFIED` ở phạm vi kỹ thuật nội bộ (`TECHNICAL_TEMPORAL_REPLAY_VERIFICATION_ONLY`) cho Stage 7 Dev Replay (Phương án D1). **Lưu ý ranh giới:** M1 production (`Gate A`, `G1/G2` toàn tập) vẫn **BLOCKED** (lệch schema 9/17 bảng lịch sử); `data/locked_test/` chưa chạm tới, không trộn `Arm 2`, không tiêu tốn khung `1.557` nhóm còn dư và không tính lại độ phủ `Arm 1`.
- **Bước 5A — Đồng bộ mã nguồn & lược đồ `Ontology 2.0` (`IMPLEMENTED / TESTED`):**
  - Bổ sung 7 thuộc tính `v2.0` (`event_stage`, `org_role`, `role_qualifier`, `tenure_cycle_id`, `release_edition_key`, `announced_at`, `valid_from_inferred`) đồng bộ trên [`config/schema.yaml`](../config/schema.yaml), [`contracts.py`](../src/kg_pipeline/contracts.py), [`src/temporal/schema.py`](../src/temporal/schema.py), [`adjudicate.py`](../src/kg_pipeline/adjudicate.py), [`adjudication.py`](../src/kg_pipeline/adjudication.py), [`snapshot_runner.py`](../src/kg_pipeline/snapshot_runner.py), [`snapshot.py`](../src/temporal/snapshot.py) và [`acceptance_temporal.py`](../src/kg_pipeline/acceptance_temporal.py); triển khai luật `v2.0` (`LogicalFactID` fail-closed cho `tenure_cycle_id`/`release_edition_key`, tách `ANNOUNCED` vs `COMPLETED`, đơn trị `REGULAR` + `CO_CEO`, tắt ngoại suy `freshness-window`, tách `Q1`/`Q2`/`Q3`).
  - Triển khai Phương án A trong [`qa_questions.py`](../src/evaluation/qa_questions.py) (`RELATION_TEMPLATES_1HOP_V2`, `RELATION_TEMPLATES_2HOP_V2`, mặc định `ontology_version="1.1"`). Kiểm thử: **`356/356 passed`**, `verify_w1.py --ci` PASS, `verify_g1.py --ci --code-checks` `CODE_CONFORMANCE_PASS`, `ruff check . --no-cache` 0 lỗi.
- **Bước 5B — Vá `Q2` đa tổ chức & Stage 7 Dev Replay 3 snapshot (`EXECUTED / VERIFIED — TECHNICAL_TEMPORAL_REPLAY_VERIFICATION_ONLY`):**
  - Vá [`query_q2_active_incumbency_at_cutoff()`](../src/temporal/snapshot.py#L976-L1011) lọc `rel_exclusions` theo đúng `organization_id` sau phân giải as-of và bổ sung test đa tổ chức trong [`test_ontology_v2_projection.py`](../tests/temporal/test_ontology_v2_projection.py) (**`66/66 passed`**, `ruff` 0 lỗi).
  - Chạy [`v4_stage7_dev_replay.py`](../scripts/v4_stage7_dev_replay.py) trên `97` `FactVersion` thật (`20` `DISCOVERY` + `77` `Arm 1 R2`, `136` `EntityMappingVersion`, giữ `valid_from = None` / `valid_from_inferred = False` khi thiếu mốc ISO):
    - `Dev-T1` (`2025-08-31T23:59:59+00:00`, `CW1`): **`20`** cạnh chiếu / **`77`** loại trừ (`graph=8afbe6c7...`, `manifest=8eb73b51...`), chặn `3` `ANNOUNCED` `released_by`, `8/8` tổ chức `is_CEO_of` thiếu `valid_from` trả `Q1=provenance`, `Q2=UNKNOWN`, `Q3=UNKNOWN` (`0` cạnh chiếu).
    - `Dev-T2` (`2026-02-28T23:59:59+00:00`, `CW2`): **`46`** cạnh chiếu / **`51`** loại trừ (`graph=cb9a9253...`, `manifest=cc906a0e...`), chặn `7` `ANNOUNCED` `released_by`, `11/11` tổ chức `is_CEO_of` giữ `0` cạnh chiếu.
    - `Dev-T3` (`2026-08-31T23:59:59+00:00`, `CW3`): **`66`** cạnh chiếu / **`31`** loại trừ (`graph=8d15895f...`, `manifest=74860111...`), chặn `9` `ANNOUNCED` `released_by`, `15/15` tổ chức `is_CEO_of` giữ `0` cạnh chiếu.
    - Toàn bộ 3 mốc đạt **`0` vi phạm INV-01 / INV-02**, đối khớp **100%** `snapshot.py` ↔ `acceptance_temporal.py` (kể cả kiểm toán `SUPERSEDED_BY_REVISION` `{2, 4, 7}`), và trùng **100% SHA-256** qua 2 lượt chạy.
- **Bảng hash cốt lõi (thuần LF, `cr=0`):**
  - [`config/schema.yaml`](../config/schema.yaml): `6dd89c438cd6d1ab82fa59c3aa9e93175ac5e873b9a178bf1d36f945b65d58a6`
  - [`src/temporal/snapshot.py`](../src/temporal/snapshot.py): `94f40091864464b9177e40948bae976f25fea55c97ee86abdcc321aa762f73b2`
  - [`tests/temporal/test_ontology_v2_projection.py`](../tests/temporal/test_ontology_v2_projection.py): `4b402fc43f69c6cb9c2600824784fe4801cb4df2f8d7737e92ec5f5bc0f6914f`
  - [`scripts/v4_stage7_dev_replay.py`](../scripts/v4_stage7_dev_replay.py): `a86841b86ee472c9cf87adc4ad3427f6311ba5287286df1d083a2a0de823a859`
  - [`replay_manifest.json`](../outputs/v4_stage7_dev_replay/20261125_v2_0_d1/replay_manifest.json): `e0579645aa2d38fd71ae632486e8cb8b4bb7bf40104702d6c638f75b2bd9bcbb`
  - [`stage7_dev_replay_report.md`](../outputs/v4_stage7_dev_replay/20261125_v2_0_d1/stage7_dev_replay_report.md): `dc22cc724150078db83b7b721bf0cadd3e42b85b19f050ad186a11b39c533a00`

## Xác nhận độc lập v4 (Arm 1 + Arm 2) & Chốt chính thức Ontology 2.0 — 2026-11-25

- **Trạng thái phân tầng (`AGENTS.md §5.1`):** `VERIFIED` cho mốc xác nhận độc lập v4 & khóa chính thức [`config/ontology.yaml`](../config/ontology.yaml) `v2.0`. **Lưu ý ranh giới:** M1 production (`Gate A`, `G1/G2` toàn tập) vẫn **BLOCKED** do lệch schema 9/17 bảng lịch sử; `data/locked_test/` chưa chạm tới.
- **Arm 1 Lượt 2 — Xác nhận xác suất trên khung 1.617 nhóm (`R01..R60`, `seed = 20261129`, `PASS 4/4`):**
  - `84` mệnh đề mẫu số chính $D_i$ ($\sum w_i D_i = 2.283{,}40$) trên `30/60` bài; đồng thuận trước phân xử `CQ-01..06` đạt **81,71%** ($\ge 70\%$).
  - `2.0-candidate-v3` đạt **88,00%** (95% stratified cluster bootstrap CI **`80,65%–94,25%`**, `B = 10.000`, `zd = 0`), `CQ-03 = 81,13%` ($\ge 80\%$), vượt ghép cặp Ontology 1.1 (**62,03%**) **+25,96 đpt** (`[+16,94; +37,45]`). Hồ sơ: `paired_mapping_ont11_vs_v2cand3_v1.jsonl` (`84bc7447...`), `coverage_paired_ont11_vs_v2cand3_v1.json` (`996b63cd...`).
- **Arm 2 — Chẩn đoán mục tiêu hiếm (`30/30` câu chuyện, `FAIL 3/3 < 8/10`):**
  - `DIAG-CQ02-CORP-CEO`: **0/10 PASS** (`10` dương tính giả bộ lọc) → giữ `leadership_appointment`, `succeeded_in_role` ở `CONDITIONAL / DEFERRED`.
  - `DIAG-CQ05-MA-STAGES`: **3/10 PASS** *(chặt: `2/10`; `2 FAIL`, `5` dương tính giả; `0/10` bài có giai đoạn `NEGOTIATING`/`SIGNED`/`CANCELLED` khẳng định)* → giữ `acquired_by` ở baseline `v1.1`.
  - `DIAG-C1A-USES-PRODUCT`: **0/10 PASS** *(nới lỏng: `1/10`; `1 FAIL` tại `D3_08`, `9` dương tính giả)* → giữ `uses_product (C1a)` ở `DEFERRED`.
  - Hồ sơ: `arm2_diagnostic_verdicts_v1.json` (`6e0d9742...`), `Phan_xu_Arm2_246_dong_verdicts_v1.xlsx` (`21f460c2...`).
- **Khóa chính thức Ontology 2.0 (thuần LF, `VERIFIED`):**
  - [`config/ontology.yaml`](../config/ontology.yaml) (`v2.0`, 11 quan hệ = lõi PASS Arm 1): `51bb40fbaa29cc8ab76acd4e52787914bccf7c1eea703a9bce0ec171c5f1e9dd`
  - [`config/ontology_v1_1.yaml`](../config/ontology_v1_1.yaml) (lưu trữ nguyên trạng `v1.1`): `1ec42b00688541b8dbb3a4a1609f109f18760f2ce990421ef2e74784e1c92a61`
  - [`amendments/AMEND-2026-003.yaml`](../amendments/AMEND-2026-003.yaml): `03af764ed3756bc8dbc19f23adf0a66e0951508e4f7b675fb25bef2afbbdd054`
  - [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl) (nối thêm mục `ontology_v2_0_approval_post_arm1_pass_arm2_defer_20261125`, giữ nguyên dòng 1–33): `8b1e06511708811602765100bf46fd44d6853e782c051e77af1f16791bb85711`

## Khung v4, Vá Replay Snapshot & Kiểm kê Dev v4 — 2026-11-24

- **Sửa lỗi Replay Bitemporal & Đối chứng G1 (`IMPLEMENTED / TESTED`):** Đã tái lập và sửa lỗi lọc `valid_to <= cutoff` trước bước giải chuỗi `supersedes_version_id` (làm bản mở `A0` hồi sinh) và lỗi đứt chuỗi thay thế bắc cầu qua phiên bản trung gian chưa đến ngày hiệu lực tại [src/temporal/snapshot.py](../src/temporal/snapshot.py) và [src/kg_pipeline/acceptance_temporal.py](../src/kg_pipeline/acceptance_temporal.py). Kiểm thử hồi quy tại `tests/temporal/test_snapshot.py` và `tests/kg_pipeline/test_acceptance_temporal.py` đạt **56/56 PASS**, `verify_g1.py --ci --code-checks` đạt `CODE_CONFORMANCE_PASS`, `ruff check --no-cache .` đạt 0 lỗi. *(Chưa chạy trên dữ liệu M1 production hay kiểm parity với Neo4j thật; Gate A và G1/G2 production vẫn **BLOCKED** do lệch schema.)*
- **Kiểm kê Dev v4 chỉ đọc (`EXECUTED — Dev Read-Only Inventory`):** Chạy [scripts/v4_dev_inventory.py](../scripts/v4_dev_inventory.py) (`tests/test_v4_dev_inventory.py` PASS, tái lập `--workers 1` vs `--workers 8` trùng từng byte) trên toàn bộ `5.168` raw blobs Stage 4.4 (đối khớp `5.168/5.168` SHA-256 & `VERIFIED_ACQUISITION_EVIDENCE`) và bảng `v3.1`:
  - Tuổi Trẻ (`tuoitre_parser_v2`): `1.529` raw → `883` qua sàng → **`871` cụm `v2` ngoài X1** (`278 / 308 / 285` trên 3 cửa sổ 6 tháng).
  - VnExpress: `3.639` raw → `1.809` qua sàng (`1.705` cụm `v2`) → **`1.659` cụm `v2` ngoài X1** (`558 / 556 / 545`).
  - Bảng sàng từ vựng vòng đời: `269` dòng trên `21` cặp `(chủ thể × phạm vi)` (`3` cặp có cả tín hiệu mở+đóng, `15` thiếu đóng, `1` thiếu đầu, `2` chưa phân giải — mới là sàng sơ bộ, chưa phải kết luận độ phủ cuối). `verified_story_groups = 0`. Đầu ra (gitignored): `outputs/v4_dev_inventory/inventory_report.md` (`SHA-256: 0bac81ab...`).
- **Tài liệu & Trực quan hóa đồng bộ (`DRAFT_PROPOSED`):**
  - Khung hợp nhất v4.5: [docs/EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v4.md](EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v4.md) (tích hợp [Chuẩn dữ liệu nghiên cứu v4](../reports/Chuẩn%20dữ%20liệu%20nghiên%20cứu%20v4.md) và [Thiết kế v4 theo trạng thái](../reports/Thiết%20kế%20v4%20theo%20trạng%20thái.md)).
  - Sơ đồ kiến trúc & lộ trình 8K: [v4_data_framework_overview.png](../reports/figures/v4_data_framework_overview.png) · [v4_data_roadmap_8k.svg](../reports/figures/v4_data_roadmap_8k.svg) · [v4_data_roadmap_8k.png](../reports/figures/v4_data_roadmap_8k.png).
  - **Bước kế tiếp đã lập brief chi tiết:** [Bước 1 — Dựng `story_group_id` v4 & Khóa `frame.parquet`](superpowers/plans/2026-11-24-v4-step1-story-group-frame-brief.md) (chờ lệnh thực thi; chỉ rút 24 nhóm mở khi mọi ô trong 6 tầng còn $\ge 4$ nhóm đã xác minh và đã loại trùng cả Dev lẫn Gold X1).
- **Bước 1 v4 · `story_group_id` & Khóa `frame.parquet` (`EXECUTED — READY_FOR_LOCK_APPROVAL`):**
  - Chạy [scripts/v4_build_story_groups.py](../scripts/v4_build_story_groups.py) trên `5.168` blobs `blob_inventory.parquet` (đối khớp SHA-256 + `verify-sample` `63` tệp X1), kiểm định [`tests/test_v4_step1_frame.py`](../tests/test_v4_step1_frame.py) (`8 passed`) và `ruff check --no-cache .` (`0` lỗi). Giữ nguyên lượt trước duyệt (`outputs/v4_step1_frame/`, `1.734` nhóm `V4_OPEN_CANDIDATE`, `PENDING_HUMAN_REVIEW`).
  - Đã áp dụng quyết định người dùng **`MERGE` cả 3 cặp xám** tại [`outputs/v4_step1_review_decisions_v1.csv`](../outputs/v4_step1_review_decisions_v1.csv) (`SHA-256: 0871ddfe...`) qua `--review-decisions`, chạy cả `--workers 8` ([`outputs/v4_step1_frame_reviewed/`](../outputs/v4_step1_frame_reviewed/frame_report.md)) và `--workers 1` (`outputs/v4_step1_frame_reviewed_repro/`): **`frame.parquet`** (`8d5778a0...`), **`story_groups.parquet`** (`92db8900...`), **`suspect_duplicates.csv`** (`177cd63e...`) **trùng SHA-256 từng byte**. Kết quả sau duyệt: `1.790` nhóm (`59` `X1_PILOT`, **`1.731` `V4_OPEN_CANDIDATE`** gồm `3` nhóm xuyên nguồn, `min_cell_nh = 276`), `0` cặp chưa rà, `0` xung đột, `0` giao X1, cổng đạt **`READY_FOR_LOCK_APPROVAL`**. Chi tiết: [docs/HANDOFF_V4_STEP1_STORY_GROUP_FRAME.md](HANDOFF_V4_STEP1_STORY_GROUP_FRAME.md).
- **Khóa Khung Bước 1 & Bước 2 v4 · Rút 24 Nhóm `DISCOVERY` & Chốt Rubric `v1.1` (`VERIFIED — APPROVED_FOR_INDEPENDENT_ANNOTATION`):**
  - Ghi nhận khóa khung Bước 1 (`frame.parquet` `8d5778a0...`, `story_groups.parquet` `92db8900...`, `CQ-01..CQ-06` + `OTHER_RELEVANT`, `seed = 20261124`) và phê duyệt nâng rubric **`v4_open_discovery_rubric_v1.1`** + phân công **`G = A`**, **`C = B`**, chủ đề tài phân xử vào [`decisions/decision_log.jsonl`](../decisions/decision_log.jsonl) (`v4_step1_frame_and_step2_cq_lock_20261124`, `v4_step2_rubric_v11_and_annotator_roles_20261124`).
  - Chạy [scripts/v4_sample_discovery_pilot.py](../scripts/v4_sample_discovery_pilot.py) (`tests/test_v4_step2_sampler.py` + `tests/test_v4_step1_frame.py`: **`16 passed`**, `ruff check --no-cache .`: `0` lỗi) trên lượt chính thức `20261124T061307Z_seed20261124_8d5778a0` ([`verification_report.md`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/verification_report.md)): giữ nguyên `24/24` tệp bài `P01..P24.txt` (`sampling_content_sha256 = f1e08578...`), lưu bản gốc `v1.0` tại `archive_rubric_v1_0/`, cập nhật đồng bộ `ANNOTATOR_GUIDE.md` (`be0f5cef...`) & `labels_template.jsonl` (`da9c92f2...`) sang `v1.1`, và tạo [`labels/`](../outputs/v4_relation_pilot/20261124T061307Z_seed20261124_8d5778a0/labels/README.md) chờ thu `annotator_a.jsonl` (G) và `annotator_b.jsonl` (C). Chi tiết bàn giao: [docs/HANDOFF_V4_STEP2_DISCOVERY_SAMPLE.md](HANDOFF_V4_STEP2_DISCOVERY_SAMPLE.md).
  - **Công cụ kiểm tra bản nộp, ghép 1–1 & độ phủ HT (`IMPLEMENTED / TESTED` — chỉ trên fixture giả lập):** tạo [scripts/v4_eval_discovery_pilot.py](../scripts/v4_eval_discovery_pilot.py) (`v4_discovery_validator_v1.0`, `v4_open_claim_matcher_v1.0`, `v4_discovery_ht_coverage_v1.0`) và [`tests/test_v4_step2_eval.py`](../tests/test_v4_step2_eval.py) (`11 passed`; tổng suite Bước 1–2 đạt **`27 passed`**, `ruff` `0` lỗi); gói 24 bài đã phát giữ nguyên không thay đổi, chờ thu đủ `annotator_a.jsonl` và `annotator_b.jsonl`.

## Pilot X1 · Giai đoạn 2, Bước 1 (Dev prompt) — 2026-11-23

- **Trạng thái** `IMPLEMENTED / TESTED / EXECUTED / VERIFIED (Dev)`. Prompt v3 đạt cả ba tiêu chí cơ học trên đúng 10 bài Dev. Bộ kiểm thử X1 và tương thích Gemini đạt 36/36, Ruff toàn repo đạt.
- **Mô hình** `gemini-3.1-flash-lite`, `temperature = 0`. API chấp nhận 0 và từ chối 3 trong phép kiểm giả lập. Đổi model theo [AMEND-2026-002](../amendments/AMEND-2026-002.yaml) trước lượt Dev đầu tiên vì 3.8 Flash bỏ qua temperature tùy chỉnh.
- **Ba vòng Dev** V1 đạt JSON 10/10, span 47/47 và có 1 mention chung chung. V2 đạt JSON 10/10, span 37/37 và có 1 mention chung chung. Sau lần sửa thứ hai, v3 đạt JSON 10/10, span 31/31 và có 0 mention chung chung hoặc đại từ. Hai vòng đầu trượt ở cụm “doanh nghiệp trong nước” của D05.
- **Hồ sơ** `outputs/x1_reextraction_pilot/live_20261118T054022Z_c4f94cf0/experiment_manifest.json`. Prompt ứng viên `dev/prompt_v3.txt` có SHA-256 `19a02ec5500138f5d43cde778fd915c1fb0b82126f6c1062faa924fb4648ba7d`.
- **Ngân sách** 33 lượt trích xuất Dev gồm 3 retry HTTP 503. Usage Dev ước tính 0,04218825 USD. Dự phòng đã ghi, gồm kiểm model, là 2,073896 USD trong trần 10 USD. Giữ 6,560 USD và 150 lượt tối đa cho 50 bài Gold chính. Lượt lặp chẩn đoán dùng số lượt còn trong tổng 190 sau Gold chính.
- **Điểm dừng** Prompt v3 sẵn sàng cho bước khóa chính thức. Số lượt Gold là 0. Hash Gold đã phân xử vẫn là `b29f522b47f72df9ddca4ad2d76de4a4285c17ac067714961057c53a45471aef`.

## Mốc hoàn thành Giai đoạn 1 Pilot X1 (Phân xử & Khóa tập Gold) — 2026-11-23

- **Dữ liệu đầu vào**: Nhận 2 bản gán nhãn độc lập theo quy trình mù X1:
  - `gold_annotator_1.csv` (207 dòng, 5 bài `NO_FACT`, SHA-256 `f09e4c21...`)
  - `X1_labels_2_independent_20261122.csv` (166 dòng, 7 bài `NO_FACT`, SHA-256 `759c5380...`)
- **Độ thỏa thuận liên gán nhãn (Inter-Annotator Agreement)**:
  - $F_1 = 0.7395 \ge 0.70$ (Đạt tiêu chuẩn dừng và nghiệm thu phân xử).
- **Phân xử bất đồng (Adjudication)**:
  - Phân xử chi tiết 18 bài bất đồng qua `scripts/build_gold_adjudicated.py` bám sát Ontology v1.1 và Guideline X1 v1.
  - Loại bỏ các mô hình AI/sản phẩm chỉ nêu ở biểu đồ benchmark so sánh; giữ các thực thể ra mắt chính.
  - Phân tích 29 trường hợp đồng tham chiếu (Anaphora resolution) có note minh bạch.
- **Tập Gold bất biến (Ground Truth Lock)**:
  - File: `outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/gold_adjudicated.csv`
  - Quy mô: 50 bài báo, 168 dòng (7 bài `NO_FACT`, 159 asserted claims, 2 speculative claims).
  - SHA-256 khóa cứng: `b29f522b47f72df9ddca4ad2d76de4a4285c17ac067714961057c53a45471aef`.
- **Nhật ký quyết định & Thẩm định**:
  - Đã ghi nhận quyết định khóa tại `decisions/decision_log.jsonl` (`x1_gold_adjudication_locked_20261122`).
  - Đã thẩm định độc lập qua `DeepInvestigator` (/boost) đạt **VERIFIED (Đủ điều kiện khóa)**.
  - Kiểm thử `tests/test_x1_execution.py` và `tests/test_x1_pilot.py` đạt **15/15 PASS (100%)**.
- **Kỹ năng khoa học**:
  - Đã cài đặt plugin `scientific-agent-skills` (177 skills) vào `C:\Users\ducan\.gemini\config\plugins\scientific-agent-skills`.

## Mốc bàn giao X1 và thiết kế v4 — 2026-11-22

Baseline `5a7972f` trên `codex/x1-data-pilot`. Đã đối chiếu 63/63 file của mẫu X1
`20261118T054022Z_c4f94cf0` gồm 50 gold, 10 dev và ba file phụ. Đầu ra N1 v3.3
giữ trạng thái **EXECUTED (Dev), H1 NOT_TESTABLE**. Gate A, G1/G2 và bàn giao M1
production vẫn **BLOCKED**. PDF LaTeX hiện hành đã biên dịch.
[Handoff](HANDOFF_20261122_DATASET_REDESIGN.md) · [Brief và trạng thái các bước](superpowers/plans/2026-11-22-x1-va-dot-du-lieu-moi.md)

## Trạng thái hiện hành — baseline môi trường và rà soát — 2026-11-17

Mục này là trạng thái hiện hành; các mục bên dưới giữ nguyên làm lịch sử.

**Môi trường:** `.venv` Python 3.11.9 dựng bằng `uv` từ `requirements.lock.txt`
(+ `pip install --no-deps -e .`). Ruff toàn repo PASS. Pytest **651 passed,
1 failed, 10 skipped**; test fail
`test_m2_measurement_v2.py::test_current_candidate_reports_remaining_registration_without_execution`
do thiếu `outputs/m2_backbone/20261014T034042Z_65c464ba/` (fail-closed đúng, giữ nguyên).
`verify_w1 --ci` PASS (chỉ scaffold); `verify_g1 --ci --code-checks` CODE_CONFORMANCE_PASS
(không phải scientific G1); W7 chưa active.

**Phân loại lại trạng thái (theo AGENTS.md §5.1):**
- M2 null/drift v2 và M4 (28/10): chỉ **EXECUTED (Dev)**, không VERIFIED — M1 chưa
  PASS (mục 14/10 bên dưới) và các run dir được dẫn chiếu (`outputs/m2_*_v2/`,
  `outputs/m4_*/20261028T065503Z_740d4fcc/`) không có trong checkout này.
- M1 Gate A/G1/G2: **BLOCKED** (không có remediation sau 14/10). M3: chưa triển khai.

**Cập nhật cùng ngày — data v3.1 đã nạp:** ZIP khớp SHA-256; giải nén vào
`data/evolving_kg_downstream_v3_1/` (4.871/4.871 file khớp release manifest;
`inspect_package` = `PACKAGE_TECHNICAL_CHECKS_PASS`). W1 strict **PASS**: nguyên
nhân lệch là `.gitattributes` chuẩn hóa LF; đã thêm `sources/*.md -text` và khôi
phục byte CRLF từ gói (khớp lock, nội dung không đổi). Outputs cũ không còn — sẽ
chạy lại theo [kế hoạch](RESEARCH_REEXECUTION_PLAN_20261117.md).

**S1 — snapshot v3.2 CANDIDATE: IMPLEMENTED/TESTED/EXECUTED (Dev), chưa certified — 2026-11-18.**
Raw HTML (từ `evolving-kg-drift.zip`) đã đưa vào `data/raw/stage_4_4/` (5.168/5.168 blob khớp
manifest, gitignored). `scripts/build_snapshots_v3_2.py` + `src/temporal/evidence_time.py`
dựng `data/evolving_kg_downstream_v3_2/` (gitignored; v3.1 không đổi): thời điểm bằng chứng =
Wayback `archive_datetime` (880 fact) hoặc ngày đăng JSON-LD của nhà xuất bản (871 fact), mỗi
dòng có basis/confidence/flags; 52 fact (45 event) là tiêu đề tin liên quan của Tuổi Trẻ → quarantine.
Kết quả: 10 snapshot dài 37–76 ngày (v3.1: 0,01 ngày ở T09–T10), cutoff 2025-04-27 → 2026-08-15,
1.160 triple ở T10 (v3.1: 1.205), 0/9 ranh giới cắt nhóm timestamp. Kiểm: 13 test mới; kiểm tra
độc lập `scripts/verify_snapshots_v3_2.py` PASS (thử giả mạo → FAIL đúng); dựng 2 lần cho 14 Parquet
trùng từng byte. Entity map vẫn `v1_mock` (S2). Chi tiết: [kế hoạch §6](RESEARCH_REEXECUTION_PLAN_20261117.md).
Q1–Q3 đã duyệt và ghi `decisions/decision_log.jsonl` (2026-11-18).

**S2 — entity map v2 + gói v3.3 CANDIDATE: IMPLEMENTED/TESTED/EXECUTED (Dev), chưa certified — 2026-11-18.**
`src/kg_pipeline/entity_map_v2.py` (quy tắc thuần theo từng mention, INV-02), `scripts/build_entity_map_v2.py`,
`scripts/report_graph_sufficiency.py`; `scripts/build_snapshots_v3_2.py` nhận `--entity-map`. Kết quả:
1.389 → 1.334 entity (22 chặn, 33 gộp); v3.3 có 1.098 triple ở T10. 702 test pass (1 fail cũ), verifier độc lập
PASS và FAIL đúng khi giả mạo, tái lập từng byte, v3.2 tương thích ngược. Ngưỡng loại ≤ 5% theo
từng nguyên nhân đã duyệt, với 3,7% và 3,3% đều đạt. Tổng 7,1% là số liệu báo cáo. Mapping v2 đã
được duyệt. **F11:** bucket bậc ≥ 6 chỉ 3–28 anchor/transition.
Chi tiết: [kế hoạch §7](RESEARCH_REEXECUTION_PLAN_20261117.md). Q4–Q6 đã duyệt (decision log).

**S3 — backbone TransE: IMPLEMENTED/TESTED, `search` EXECUTED (Dev), `train` CHƯA CHẠY — 2026-11-18.**
Đăng ký `configs/s3_backbone_v33.yaml` trước khi chạy; `search` chọn d=64, lr=0,01, margin=2,0 (MRR lọc 0,3495).
**Quy tắc chọn số epoch không thỏa**: cổng hội tụ do mình đăng ký có hai khiếm khuyết (ngưỡng giảm 75% mâu thuẫn
margin 2,0; dung sai plateau 0,002 nhỏ hơn nhiễu SGD). Người dùng duyệt A: gate v2 (plateau có xét nhiễu), ghi decision log
(sửa hậu nghiệm) + điều kiện kích hoạt C. **Gate v2 cũng không đạt** (E=400: 8/9; lr=0,01 hội tụ chậm hơn ngân sách 400 epoch)
→ T1 kích hoạt. Người dùng duyệt C1–C3; đã **đăng ký trước** rồi chạy: **C1, C2, C3 đều không chọn được** (C3 mini-batch Adam
còn kém SGD: MRR 0,330 vs 0,3495) → **S3 dừng theo quy tắc dừng, `train` chưa chạy**. Nhiễu giữa seed cao (0,44–0,67) chủ yếu do
dữ liệu thưa. Người dùng duyệt R1 (ngân sách cố định E=400, độ nhạy E ∈ {300,400,500}).

**R1 train + S4–S6: EXECUTED (Dev), chưa certified — 2026-11-18.** Train PASS 3 cổng ràng buộc (chất lượng 10/10, ổn định, tái lập).
S4–S6 (đăng ký trước `configs/s5_drift_v33.yaml`): drift **không khác đối chứng âm** (excess>0 0,509 vs 0,518; SED⁺≥2 1,1% vs 1,1%);
**đối chứng dương không đạt** (độ nhạy 0,10–0,15 ở strength 1,0, cả 3 mức E) → **H1 = NOT_TESTABLE** theo quy tắc đăng ký. Thăm dò: nhóm bậc ≥ 3
phát hiện được drift bơm (độ nhạy ~0,95, n=21), nhóm bậc < 3 (90%) thì không (0,01–0,04). Chi tiết: [kế hoạch §9](RESEARCH_REEXECUTION_PLAN_20261117.md).

**N1 (H1 trên nhóm bậc ≥ 3): EXECUTED (Dev), chưa certified — 2026-11-18.** Người dùng duyệt N1; đăng ký trước (`configs/n1_h1_deg3_v33.yaml`, decision
`n1_h1_degree3_stratum_preregistration_20261118`), Codex viết `src/evaluation/n1_panel.py` + test. Đối chứng dương nhóm bậc ≥ 3: độ nhạy 0,81 / 0,99 / 0,99 ở strength 1,0
(E=300/400/500) nhưng FPR 0,043 / 0,090 / **0,170** → `testable_large` trượt ở E=500. Panel: 590 dòng, 259 query (404 dòng thông tin, 127 query, 7 cụm). β (RR_B ~ median SED⁺) =
+0,025 / −0,242 / −0,329 (p_WCB 0,86 / 0,13 / 0,062), MDE₈₀ 0,36–0,57 → **H1 = NOT_TESTABLE** (không E-robust). Kết luận chính là phương pháp: nhiễu lấn át drift trên KG thưa.
Chi tiết: [kế hoạch §10](RESEARCH_REEXECUTION_PLAN_20261117.md). 769 test pass (1 fail cũ). Chưa chạy H2/Arm A/OOV/H3a.

**K1 — báo cáo LaTeX viết lại (2026-11-18).** Tóm tắt và chương 4–6 viết lại thành kết luận phương pháp; chương 1–3 sửa các mô tả/số liệu cũ (kể cả lỗi mô tả
"Adam, 50 epoch"); bảng và hình sinh tự động từ artifact (`scripts/make_report_assets.py`, nguồn ở `generated/SOURCES.txt`). **Kết quả 28/10/2026 đã rút lại**:
hình cũ ở `figures/superseded_20261028/`, PDF cũ đổi tên `main_SUPERSEDED_20261028.pdf`. Bản
[PDF hiện hành](../reports/report_latex_final/main.pdf) đã biên dịch ngày 18/11/2026.
Chi tiết: [kế hoạch §11](RESEARCH_REEXECUTION_PLAN_20261117.md).
Cập nhật cùng ngày: tóm tắt và chương 4–6 viết lại hoàn toàn bằng tiếng Việt dễ hiểu (mỗi bước có khung "Nói đơn giản"), chỉ giữ tên gọi khoa học
(TransE-L2, SED⁺, MRR, RR, TWFE, Procrustes, MDE₈₀…); nhãn bảng/hình đổi sang tiếng Việt; thêm 2 hình trực quan (`fig_evidence_chain.png`,
`fig_detect_by_degree.png`) sinh từ kết quả. Chương 1–3 cũng được viết lại bằng tiếng Việt dễ hiểu (Codex viết lại lời văn; đối chiếu độc lập xác nhận 378 vùng công thức, nhãn, tham chiếu,
trích dẫn, cấu trúc và con số được giữ nguyên); sửa hai giá trị cũ trong chương 2 ($\gamma = 1{,}0 	o 2{,}0$, $B = 999 	o 9999$).

**Blockers mở:**
- ~~F1 CRITICAL, F2 HIGH~~ → giải quyết trong **candidate** v3.2; còn thiếu decision/amendment ghi
  nhận quy tắc basis thời gian (spec §8.4/Stage 4.10 đòi basis + confidence + cờ fallback).
- **F10 HIGH (mới):** 48 tài liệu Tuổi Trẻ là tiêu đề tin liên quan (khung trang), không có căn cứ
  thời điểm công khai → quarantine 52 fact/45 event trong v3.2.
- **F6/F7 HIGH (phân tích lần 2):** embedding run cũ (50 epoch) chưa hội tụ — val MRR
  0,18 ≈ baseline 0,16; nhiễu giữa seed ≈ 88–94% mốc ngẫu nhiên. Kết quả M2/M4 28/10
  không dùng làm kết luận.
- **F4 HIGH:** entity_id = hash chuỗi viết thường; ≥ 31 nhóm alias; "ông" là hub bậc 17.
- Chi tiết F1–F9 và quyết định D1–D9: xem kế hoạch (bản 2).
- `scripts/update_entity_names.py` ghi trực tiếp `SET e.name` vào Neo4j không qua
  Parquet canonical — trái nguyên tắc Parquet-as-truth/INV-05; chưa xử lý.

**Dọn dẹp:** không di chuyển script. Các script `legacy_t01` đang được
`run_m2_backbone.py`/`run_m2_pilot.py` import và là producer source có hash trong
audit M2; di chuyển sẽ phá import và chuỗi hash.

## M4 Evaluation & Statistics (Stage 8 & Stage 9) — lịch sử Dev, đã thay thế — 2026-10-28

Đã hoàn thành Stage 8 (Recurring QA Panel Evaluation) và Stage 9 (Two-Way Fixed Effects Estimation):
- QA Panel: 147 queries bền vững (121 1-hop + 26 2-hop) từ snapshot T01, theo dõi qua 9 transitions (1.323 quan sát).
- Đánh giá Arm A (Frozen T01) vs Arm B (Updated Tt) trên 2 candidate universes: Seen-at-T1 và Open-World.
- Kết nối đo lường trôi dạt SED+ từ M2 Parquet theo cơ chế median support entities.
- Mô hình Two-Way Fixed Effects H1: beta_d = -0.003665 (SE = 0.007168, t = -0.5113), WCB p-value = 0.574 (999 draws).
- Falsification test với D_pseudo: beta_pseudo = -0.012246 (SE = 0.014866, t = -0.8238), WCB p-value = 0.438 (PASS: không có hiệu ứng giả từ nhiễu).
- Contrast H2: Delta MRR Seen-at-T1 = -0.1384 vs Open-World = -0.1654 (OOV gap = -0.0270).
Artifacts: `outputs/m4_eval/20261028T065503Z_740d4fcc/` và `outputs/m4_stats/20261028T065503Z_740d4fcc/`.

## M2 Data 3.1, Null v2 và Drift v2 — lịch sử Dev, đã thay thế — 2026-10-28

- Phê duyệt AMEND-2026-001 (D-SOURCE), chốt D-COS = Affine, thu thập Pilot căn chỉnh 81 comparisons.
- Chốt ngưỡng G3 (D-DIAG): rank_fraction=0.90, orth_err=1e-6, max_holdout_residual=1.50, max_gap=0.65.
- Stage Null v2: 6.897 entity observations qua 9 transitions, 100% available sau LTO >= 50.
- Stage Drift v2: 6.897 entity observations, 100% available, median positive drift rate = 47.6%, Max SED+ = 7.32.
Artifacts: `outputs/m2_null_v2/20261027T190109Z_e6d40655/` và `outputs/m2_drift_v2/20261027T190838Z_ea66c2af/`.


## M2 data 3.1 - pilot plan PREPARED, raw collector IMPLEMENTED/TESTED - 2026-10-21

Candidate/inventory đủ30 checkpoint,81 comparisons (27 cross-time/54 same-snapshot),
9 transitions và9 saved anchor plans fit101/holdout66. Run:
`outputs/m2_alignment_pilot_plan/20261021T072021Z_e4934444/`.
Rehash176 backbone +269 alignment artifacts; canonical3.1 khớp frozen inputs.
Không chọn jobs theo outcomes/old availability, không train/refit/collection thật.

Đã tách raw geometry khỏi gate settings; giữ spectrum/norms/signed+absolute gap,
rank null nếu tolerance thiếu. Gate wrapper tiếp tục dùng explicit policy.
20 cases mới; targeted158 passed, full **639 passed, 10 skipped**; Ruff/diff PASS.
Sources: PDF khớp; hai MD originals vẫn thiếu. Kiểm18/26 encoding/newline variants
không khớp baseline; package MDs là CRLF variants của Git, không là locked originals.
Chưa resolve được originals trong các tệp đã lưu; không thay lock/protocol/ADR0007.

[Hồ sơ pilot và giới hạn](audit/M2_ALIGNMENT_PILOT_PREPARATION_20261021.md).
IMPLEMENTED/TESTED engineering; EXECUTED/VERIFIED chỉ inventory/source/hash scope.
**Pilot thật chưa chạy, chưa scientific registration/G3.** Cần originals/amendment,
anchor-frequency design và pilot decision rule; không cần residual/gap acceptance
values để thu raw statistics. M1-PASS vẫn là tiền đề. Kết thúc preparation stage.

## M2 data 3.1 - measurement v2 integration IMPLEMENTED/TESTED - 2026-10-21

Đã thêm geometry/diagnostics v2, nối saved checkpoints/alignments vào entity-null
v2 và calibration; runner tách stage null/drift, có input hash/sidecar/canonical
checks và independent NumPy verifier. Config candidate mới để null các trường
chưa đăng ký; không thay defaults/runner v1 hoặc scientific protocol.

45 cases mới; targeted **138 passed**, full **619 passed, 10 skipped**; Ruff/diff
PASS. File-backed fixture đã chạy hai stage riêng. Lỗi physical-vs-content hash
trong implementation đầu được regression test phát hiện và sửa; giữ hai loại
hash riêng. Invalid alignment không tạo SED+, không drop population; raw temporal
được giữ khi chỉ null alignment lỗi.

Preflight thực `outputs/m2_measurement_v2_readiness/20261021T064255Z_677b20b7/`
trả BLOCKED/exit2 đúng thiết kế:15 reasons về sources/registration/plan. Không
chạy measurement/pilot thật, không G3. M1-PASS vẫn là tiền đề người dùng.
IMPLEMENTED/TESTED phần integration; EXECUTED/VERIFIED chỉ readiness/hash scope.
[Báo cáo stage và giới hạn](audit/M2_MEASUREMENT_V2_INTEGRATION_20261021.md).
Kết thúc stage; cần hoàn tất scientific registration trước activation.

## M2 data 3.1 - candidate config và checkpoint reuse VERIFIED trong phạm vi kỹ thuật - 2026-10-21

Đã review phần chuẩn bị và thêm cấu hình ứng viên v2 (chưa active), reuse
inspector cùng20 regression cases. M1-PASS là tiền đề theo chỉ đạo người dùng.
Run `outputs/m2_reuse_readiness/20261021T060328Z_96561ac8/` xác minh10 canonical
snapshots khớp frozen training inputs,30/30 checkpoint configurations với
60 saved checkpoint files/sidecars,30 per-seed manifests và176 artifact hashes.
18 archived/current producer source files và runtime khớp;43 protected inputs
giữ nguyên. Không có training mới; không chứng nhận Q/raw-distance reuse.

Targeted37 passed; full suite **574 passed, 10 skipped**; Ruff/diff PASS.
IMPLEMENTED/TESTED công cụ/config; EXECUTED/VERIFIED chỉ technical reuse trên
real artifacts, không scientific measurement/G3. Candidate đề xuất affine cosine,
entity-level median/LTO, support50 và normalized diagnostics; các choices chưa
đăng ký vẫn ghi rõ, không freeze Dev defaults. Hai original source MD còn thiếu;
Git blobs tìm được không đúng baseline hash nên không restore substitutes.

[Báo cáo kết quả, bằng chứng và blockers](audit/M2_V3_1_CONFIG_AND_REUSE_20261021.md).
Scientific runner chưa kích hoạt: còn source readiness, conditioning/merge và
operating range cần registration. Giữ protocol/source lock/decision log, data
và lịch sử runs; branch chưa đổi, chưa commit/push. Kết thúc stage inspection.

## M2 data 3.1 - entity-level null v2 IMPLEMENTED/TESTED - 2026-10-21

Theo yêu cầu tiếp tục, đã thực hiện phần A/B có định nghĩa rõ: thêm reducer
median-six/entity rồi entity-level LTO, count contract/schema v2, calibration
ba seed IDs, verifier NumPy độc lập và strict v2 Parquet guards. Giữ provenance
sáu distances, kiểm missing/duplicate pairs và conflicting checkpoint/alignment
hashes. V1 vẫn phục vụ historical Dev; chưa đổi default scientific runner.

Targeted93 passed; full regression **554 passed, 10 skipped** trên Python3.11.9.
Ruff toàn repo/diff PASS. Tests kiểm support49/50 chỉ là fixtures, không freeze
ngưỡng. Chưa đổi cosine, merge policy, diagnostics, protocol/source lock hay
historical artifacts. M1-PASS tiếp tục là tiền đề người dùng, không đánh giá lại.

Chi tiết files/tests/diff/remaining scope:
[implementation report](audit/M2_ENTITY_NULL_V2_IMPLEMENTATION_20261021.md).
IMPLEMENTED/TESTED phần engine/schema/verifier; chưa EXECUTED/VERIFIED production,
chưa G3. Cần chốt scientific choices trong hồ sơ giai đoạn1 trước runner activation
và rerun null/drift data3.1. Branch chưa đổi, chưa commit/push.

## M2 data 3.1 - hồ sơ hòa giải đặc tả - 2026-10-21

Người dùng thống nhất ba nhóm A (đúng đặc tả), B (kiểm chứng), C (độ bền vững)
và chỉ đạo lấy M1 đã PASS với data3.1 làm tiền đề M2. Đã lập
[hồ sơ giai đoạn1](M2_SPEC_RECONCILIATION_V3_1.md): đối chiếu PDF/protocol/code,
dự thảo ba count fields, danh sách consumers/verifiers phải sửa và impact/reuse plan.
Giữ toàn bộ các báo cáo/gate lịch sử; không nghiệm thu lại M1 trong scope này.

Run `outputs/m2_spec_reconciliation/20261021T050958Z_b8d8b9c9/` kiểm lại source
hashes, 10 canonical snapshot hashes/mapping records và sáu numerical fixture probes.
PDF khớp lock; hai MD trong package khác hash của baseline repository, hai originals
ở root chưa có. Entity-level estimator là hướng đã thống nhất; cosine, support/
conditioning/merge và diagnostics cần quyết định cụ thể, không tự freeze giá trị Dev.
Đề cương đã nêu Q0.95 và m3/m5 pilot; phải ánh xạ từng yêu cầu thay vì gọi toàn bộ
seed/quantile checks là tùy chọn mới hoặc tự thêm cả nhóm C vào G3.

IMPLEMENTED hồ sơ/bằng chứng; TESTED/VERIFIED chỉ phạm vi sources, metadata và
fixtures theo completion manifest. Chưa sửa production code, chưa rerun M2 stage,
chưa xác nhận hòa giải hoàn tất hoặc cấp G3; không ghi decision/amendment giả.
Nhánh vẫn `codex/m2-drift-workflow`; chưa commit/push. Dừng ở hồ sơ giai đoạn1
theo AGENTS.md mục2.2/8.2, chờ giải quyết các lựa chọn khoa học trong hồ sơ.

## M1 — review data theo tiêu chí v2 và kiểm tra certified handoff — 2026-10-14

User yêu cầu đối chiếu bộ tiêu chí Downloads v2 với data hiện tại, chỉ pass M2
nếu đủ điều kiện. Checkout thực tế `codex/m2-drift-workflow@abeb425`, dirty;
giữ nguyên work M2 và lịch sử v3. Không checkout/reprocess/acquisition/API/DB
write/train hoặc mở locked_test.

Read-only audit toàn phạm vi v3, bốn-file package và audit/gates bundle:
128 metadata files/43 Parquet được kiểm kê; 5.168/5.168 referenced raw và
4.745/4.745 body hashes khớp; 5.271 strict receipts khớp hashes/raw/URLs/clock;
38/38 sidecars v3 có sẵn đạt. 10 canonical snapshots unique và khớp legacy
fact-clock graph sets; đây là structural checks, không scientific certification.

FAIL thực tế: 1.788/1.803 fact span hashes và 1.849/1.865 claim span hashes
không khớp exact slices; field contract drift còn 9/17 và physical declarations
17/17 thiếu. Boundary indices chia timestamp groups ở T01/T02/T04/T05/T06,
interval event counts T01–T07 lệch cutoff counts. Window hiện hành kết thúc
31/08 nhưng T07–T10 và 952 facts observed trong tháng 9. Identity chưa được
chứng nhận: tất cả facts ghi v1_mock/AUTO_ACCEPTED. Bundle có thêm source/
config/freeze/window approvals khác active ledger; chưa đủ original bytes/
hash/amendment/run bindings để giải quyết authority.

Hai reports bundle trùng bytes reports v3; parity vẫn DB_READ_BACK_PERFORMED=false,
chỉ CSV. Gói bốn file cũng là copy v3, không phải rebuild đã sửa lỗi. Gold/
approved threshold annex/mapping decisions/accepted clock/producer manifest/
real DB read-back/receiver evidence còn thiếu. G1/G2 thực gọi BLOCKED với
evaluated_count=0; public M2 certified loader từ chối vì thiếu
runs/production_v3/run_manifest.yaml.

**Không nghiệm thu M1 hoặc bàn giao scientific M2.** M2 Dev runs riêng không
thay đổi gates M1. [Review đủ 16 tiêu chí và 9 findings](audit/M1_CRITERIA_V2_DATA_REVIEW_20261014.md)
ghi rõ FAIL/BLOCKED, phần kiểm được và dependency G1↔Stage 4.18 cần làm rõ.
Evidence: outputs/m1_criteria_v2_review_20261014/; rehash 128 inputs/protected
locks không đổi. Chỉ thêm audit/docs, không remediation production. Bước ưu
tiên: authority/approval reconciliation và historical eligibility trước pilot/
new run. Ruff toàn repo và git diff --check PASS; không thay production code.

## M2 — rà soát tài liệu lý thuyết và scientific conformance — 2026-10-14

User yêu cầu rà soát tính chính xác của tài liệu lý thuyết dựa trên commit
`cc411c628ea561b5f0a76e185a6c31a79ec13710`; không yêu cầu sửa code.
Đã đối chiếu raw attachment, code/config và PDF nguồn có hash khớp lock.
PDF §3.2.4 (27)–(28) yêu cầu median-six per entity rồi entity-level LTO
reference; Dev helper hiện pooling pairwise observations. Sai khác này
CONFIRMED đối với nguồn PDF đang có, còn hai original source MD thiếu.

PDF còn nêu sparse support dưới50 entity-level observations; Dev guard là
5 pairwise observations. Inventory hiện có355 LTO rows dưới50 reference
entities. Đã ghi thêm divergence diagnostic normalization và unresolved
centered-vs-affine cosine registration; không tự quyết scientific semantics.
Toy checks/evidence và [review chi tiết](audit/M2_THEORY_REVIEW_20261014.md)
ghi8 findings, phần đúng và wording cần sửa. Không patch/rerun/overwrite
outputs, không đổi source lock/protocol, không mở locked_test.

Numerical/lineage verification của các Dev runs trước giữ đúng phạm vi;
không chứng nhận source conformance hoặc G3. Lượt trước đã bỏ sót đối chiếu
null estimator với nguồn scientific PDF. Scientific use tiếp tục chưa đủ
điều kiện; source reconciliation và remediation cần được xử lý trước
scientific downstream inference, trong task/stage được yêu cầu riêng.

## M2 — báo cáo toàn bộ quy trình và trực quan hóa — 2026-10-14

Theo yêu cầu người dùng, đã viết lại báo cáo xuyên suốt preflight/pilot/
backbone/alignment/null/LTO/drift và Dev handoff từ artifacts đã lưu.
Run báo cáo `outputs/m2_report/20261014T061101Z_a624c271/`: HTML tự chứa,
Markdown, 10 biểu đồ PNG/SVG, 1.500 epoch loss log rows và 6.897 drift log
rows có đầy đủ ba seed values. Giao diện chọn snapshot/seed, lọc transition/
bucket/entity, phân trang và tải log. Không train lại hoặc đổi phép đo.

Independent report verifier kiểm 716 source hashes/32 artifact hashes,
đối chiếu mọi exported log/HTML data/quantiles/support với checkpoint/Parquet
PASS; 10 hình đã kiểm bố cục. Browser filters/downloads/navigation PASS,
không console errors. Ruff/diff PASS. Full scientific regression 505 passed/
10 skipped là kết quả của stage M2 trước, không chạy lại để viết báo cáo.
[Báo cáo toàn bộ M2](audit/M2_FULL_WORKFLOW_REPORT_20261014.md).

M2 Dev đã EXECUTED/VERIFIED; M3 chỉ scaffold, M4 chưa thực hiện. Report giữ
M1/G3 uncertified, low-support T01 high bucket và giới hạn log (chỉ loss theo
epoch, embeddings cuối training; không có embedding trajectories theo epoch).
Giữ mọi historical reports/runs; các bản report draft trước được bảo toàn,
run cuối ở trên là bản bàn giao, không auto-advance scientific stage.

## M2 — longitudinal drift và Dev handoff — 2026-10-14

User yêu cầu bước tiếp theo sau null/LTO verified; stage config
`configs/m2_drift_v1.yaml` bind approved config/null manifest/receipt hashes.
Saved cross-time Q/fit means cho 3 parallel seeds 13/37/101; median delta_time,
signed r giữ âm và SED+ theo đúng LTO MAD/epsilon đã duyệt. Không re-align,
retrain hoặc chọn lại population/anchors/buckets.

Run `outputs/m2_drift/20261014T044648Z_ae9f0401/` hoàn tất 20.691 temporal
observations và 6.897 entity×transition drift rows; 6.897/6.897 available,
3.640 r>0 (mô tả, không significance/H1). 9/9 JSON replays exact bytes,
2/2 deterministic Parquet files. Independent verifier recompute toàn bộ
temporal/calibrated rows, kiểm 549 input/57 artifact hashes, 9 manifests và
Dev handoff PASS. Full suite 505 passed/10 existing skipped; Ruff/diff PASS.
[Báo cáo drift](audit/M2_DRIFT_REPORT_20261014.md).

IMPLEMENTED/TESTED + EXECUTED/VERIFIED phạm vi M2 drift Dev trên artifacts
thật; không scientific M1/G3 certification. M1 G1/G2/official handoff vẫn
BLOCKED/uncertified. T01 high-bucket LTO chỉ 1 reference entity/6 correlated
observations, giữ nguyên support counts và limitation. Dừng sau Stage Report;
chưa M4/QA/MRR/H1. Next stage M4 readiness cần user yêu cầu tiếp.
Không đổi upstream artifacts/locks/protocol, không đọc locked_test.

## M2 — empirical null 6 cặp và Leave-Target-Out — 2026-10-14

User yêu cầu bước tiếp theo sau alignment; stage config `configs/m2_null_v1.yaml`
bind approved config/alignment manifest/independent receipt hashes. Saved Q và
fit means dùng cho 6 endpoint seed pairs, pretransition-degree bins 3/6,
pooled adjacent merge và LTO bỏ toàn bộ 6 target observations; không re-align.

Run `outputs/m2_null/20261014T042450Z_43e91590/` hoàn tất 41.382 noise rows
và 6.897 entity×transition LTO stats, 6.897/6.897 available theo approved
guards, 9/9 null JSON replays exact bytes, 2 Parquet serializations deterministic.
Không có sparse merge thực tế. T01 high bucket chỉ 1 reference entity mỗi LTO
(6 correlated pair observations); lưu support counts, không tự đổi thresholds.

Independent verifier recompute 41.382 noise/6.897 LTO values, kiểm 491 input/
55 artifact hashes và 9 manifests PASS. Targeted 23 passed; full suite 479
passed/10 skipped, Ruff/diff PASS, Python 3.11.9.
[Báo cáo null/LTO](audit/M2_NULL_REPORT_20261014.md).

IMPLEMENTED/TESTED + EXECUTED/VERIFIED trong phạm vi null Dev trên artifacts
thật; không scientific G3/M1 certification. Dừng sau stage; chưa delta_time/
signed excess/SED+ hoặc M4. Không sửa upstream artifacts/locks/protocol,
không retrain backbone, không đọc locked_test.

## M2 — fixed-anchor alignment cho 9 transitions — 2026-10-14

User yêu cầu thực hiện alignment; stage config `configs/m2_alignment_v1.yaml`
bind approved config/backbone hashes, không đổi inputs cũ. Đã lưu outcome-blind
anchor plans trước SVD: persistent IDs, exact pretransition-degree quotas,
fixed 101 fit/66 holdout, cùng split cho cả 9 comparisons của mỗi transition.

Run `outputs/m2_alignment/20261014T040001Z_96d9ccbc/` hoàn tất 81 comparisons
× 2 repeats = 162 SVD executions. 81/81 available, 9/9 transitions đạt approved
diagnostics; mọi numerical rank 64, max holdout RMSE 1.404725, max gap 0.580387,
max orthogonality 2.198345e-14. 81/81 replays byte-identical.

Independent verifier reconstruct 9 anchor plans và recompute 81 SVD results,
kiểm 219 input/269 artifact hashes và 81 manifests PASS. Full suite 462
passed/10 skipped, targeted 23 passed, Ruff/diff PASS, Python 3.11.9.
[Báo cáo alignment](audit/M2_ALIGNMENT_REPORT_20261014.md).

IMPLEMENTED/TESTED + EXECUTED/VERIFIED trong phạm vi alignment Dev trên
checkpoints thật; không scientific G3/M1 certification. Dừng sau stage;
chưa empirical null/LTO/SED+ hoặc M4, không retrain backbone, không sửa locks/
protocol/historical data hoặc mở locked_test.

## Review toàn bộ Docs và hướng M1 — 2026-10-14

Đọc/kiểm kê 94 Docs files lúc đầu, bổ sung ba Docs M2 mới thành 97 files
(không tính report mới của lượt này);
báo cáo [M1 direction review](audit/M1_DIRECTION_REVIEW_20261014.md) có 12
findings và dependency/artifact roadmap. Giữ hướng rebuild chọn lọc, ưu tiên
historical-proof eligibility trước pilot costs. Metadata v3: 5.271 retrieval
clocks đều tháng 9 sau window; 1.930 archive rows trong window nối 1.840 raw
hashes/1.770 bodies, chưa chứng nhận content-version proof/eligibility.
Candidate contract không cho pending/reject có acceptance null; còn thiếu
domains/per-stage contracts/ontology semantics và gold/coverage integration.
47 targeted tests PASS; probes chỉ fixture/component scope. Không thay source,
schema/protocol/lock/decision log hoặc historical data; không production M1,
Gemini/Neo4j/training/certification. Checkout chung chuyển sang M2 workflow cùng
HEAD trong khi review, work M2 giữ nguyên. Dev M2 không chứng nhận M1; final
G1/G2 và official handoff vẫn BLOCKED. Không commit/push/merge trong lượt này.

## M2 — chốt cấu hình và backbone toàn bộ snapshots — 2026-10-14

User xác nhận thực hiện kế hoạch sau pilot; đã lưu approved Dev configuration
`configs/m2_external_dev_v1.yaml` hash-bind proposal, giữ protocol/source lock.
Stage backbone trên `codex/m2-drift-workflow` hoàn tất T01–T10, TransE-L2
64 chiều/50 epochs/lr 0.01, seeds 13/37/101: 30 configurations × 2 repeats =
60 training executions, 30/30 exact checkpoint byte replays.

Run `outputs/m2_backbone/20261014T034042Z_65c464ba/`: independent verifier
đạt 41 input/176 artifact hashes, 30 seed manifests, full mapping/config/git/
snapshot/loss provenance; 6 T01/T02 checkpoints còn khớp exact bytes với pilot.
Targeted tests 55 passed; full suite 444 passed/10 skipped, Ruff/diff PASS,
Python 3.11.9. [Báo cáo backbone](audit/M2_BACKBONE_REPORT_20261014.md).

IMPLEMENTED/TESTED + EXECUTED/VERIFIED trong phạm vi backbone **Dev trên data
thật**; không production scientific certification/G3/M1 PASS. Dừng sau Stage
Report theo kế hoạch; chưa execute fixed-count alignment 9 transitions,
null/LTO/SED+ hoặc M4. Không sửa scientific protocol, input artifacts, gate
status lịch sử; không đọc locked_test, không rerun acquisition.

## M2 Dev pilot trên dữ liệu được user chỉ định — 2026-10-14

Đã tạo `codex/m2-drift-workflow` từ `2860235`, giữ thay đổi M1 đang mở.
User yêu cầu bỏ tiêu chí nghiệm thu M1 cho công việc M2 này và xác nhận pilot
chọn dimension qua validation/alignment. Đã lưu
[kế hoạch từng bước](M2_EXECUTION_PLAN.md) và
[báo cáo pilot](audit/M2_PILOT_REPORT_20261014.md).

Input preflight 10 snapshots/9 transitions đạt technical hash/count/structure
checks. Pilot T01/T02: dimensions 32/64, seeds 13/37/101, 101 train/20 validation,
18 configurations replay hai lần = 36 training executions. 18/18 checkpoint
replays byte-identical; 240 rankings và 18 alignments được tính lại độc lập.
Mean validation MRR 0.110916/0.122906; cả hai đạt 9/9 alignment checks, đề xuất
64 chiều theo rule đã lưu trước training. Targeted suite 86 passed; full suite
427 passed/10 skipped trên Python 3.11.9; Ruff/diff PASS.

Đây là IMPLEMENTED/TESTED và EXECUTED/VERIFIED trong phạm vi **Dev pilot trên
artifacts thật**, không chứng nhận M1/G3 hoặc full M2 measurement. Proposal
`configs/m2_run_proposal.yaml` còn REVIEW_REQUIRED, không activate defaults
null/epsilon hoặc đổi scientific protocol. Dừng sau pilot; chưa train T03–T10,
chưa pooled null/LTO/SED+, chưa chạy M4, không sửa data/source lock/protocol.

## Review toàn bộ các nhánh M1 sau đồng bộ remote — 2026-10-14

Fetch/prune và remote-tip verification thành công; remote không có commit mới.
Pull fast-forward-only từ legacy vào acceptance trả Already up to date, giữ
HEAD `2860235` và ba commit local chưa push. Review 8 remote M1 branches và
acceptance local bằng fixed code snapshots; full current regression **408
passed, 10 skipped**, Ruff toàn repo PASS. Findings/report:
[M1 all-branch review](audit/M1_ALL_BRANCH_REVIEW_20261014.md).
Phát hiện mới BR-M1-001: quality component chưa bind nội dung gold được chấm
với nội dung adjudication; fixture mismatch vẫn component PASS, final gates
vẫn BLOCKED. Các nhánh pipeline cũ còn clock/mapping/evidence/quality/parity
defects; không merge wholesale. Không production execution/certification,
không sửa source code, protocol/source lock hoặc historical artifacts.

## M1 acceptance rebuild foundations — 2026-10-14

Đã tạo `codex/m1-acceptance-rebuild` từ `684dc6b`, lưu
[kế hoạch](M1_REMEDIATION_PLAN.md) và [runbook](M1_ACCEPTANCE_RUNBOOK.md).
Engineering mới: typed public-contract engine/candidate package 25 tables,
exact artifact/decision guards, Gemini capture/replay/budget fixtures,
independent quality metrics, temporal/boundary helpers và one-stage preflight.
Public schema/locks/protocol chưa thay; production backends và final
certification vẫn chưa activate. Component PASS không mở scientific gate.

Bounded recovery audit đạt **5.168/5.168 referenced raw hashes**, 1,662 GB;
35-commit source search không tìm exact execution-plan/patch originals.
V3 113 files unchanged. Full suite **408 passed, 10 skipped** trong isolated
Python 3.11; Ruff/dependency checks PASS. Python 3.10 package metadata compatible
và CI matrix đã thêm, local 3.10 chưa chạy. Không gửi Gemini requests hoặc chạy
production/Neo4j thật. Gate A/G1/G2 và M2 handoff vẫn BLOCKED.
Chi tiết và phần engineering chưa hoàn tất:
[implementation report](audit/M1_ACCEPTANCE_IMPLEMENTATION_20261014.md).

## Đóng gói audit/recovery và cleanup theo yêu cầu commit/push — 2026-10-14

Nhánh đích: `codex/transe-legacy-exploration`. Commit audit/recovery:
`fc46402`; commit cleanup: `80897d2`. Hai commit legacy trước đó `08c352b`
và `d97325e` cùng tài liệu cập nhật được đưa vào đợt publish này. Dữ liệu,
checkpoints, recovery archives, backups và proposal PDF không được stage.
Validation trước commit: Ruff/diff PASS; fixture suite đã đạt 345 passed,
10 skipped và 5 default-temp checks. Decision table vẫn REVIEW REQUIRED,
production gates vẫn BLOCKED. Trạng thái GitHub được xác minh từ remote tip
sau push, không suy ra từ local commits.

## Bảng quyết định và repository cleanup — 2026-10-14

Đã lập [11 mục quyết định](audit/V3_DECISION_TABLE_20261014.md), status REVIEW
REQUIRED, không tự apply scientific choices. Proposal hash check 7/8 exact;
contract matrix lệch manifest (CRLF hypothesis matches), giữ cả hashes để review.
Archive 30 temp/cache directories và diff.txt rỗng vào backups riêng; không
xóa data/experiment outputs. Ignore rules/lint exclusions/default pytest temp
đã dọn; v3 113 files và locked proposal hash giữ nguyên. Full suite 345 passed,
10 skipped; default tmp fixture smoke 5 passed. Ruff/diff PASS. Quy trình đầy
đủ ở [mục 14](QUY_TRINH_THU_TRANSE_LEGACY_T01.md#14-bảng-quyết-định-và-dọn-repository--đã-thực-hiện).
Gates còn BLOCKED; phần cleanup được đóng gói trong đợt commit/push ở trên.

## Producer diagnostics và phạm vi remediation v3 — 2026-10-14

Đối chiếu 32 commits/13 config inputs: 6 exact blob hashes, cả 13 tương thích
với CRLF/LF hypotheses ở sáu producer-family commits; chưa verified actual
v3 commit. Toàn bộ 1.803 facts khớp claim-ID suffix, metadata và legacy
lowercase-mention hash IDs. Tạo diagnostic mention links cho 1.389 IDs,
không registered mapping/availability. 7 tests extractor boundary/producer/
span PASS, Ruff không lỗi lint; current extractor đã bind exact span/both
roles nên không patch production. Phạm vi stage/dependency review tại
[V3 remediation scope](audit/V3_REMEDIATION_SCOPE_20261014.md), trạng thái
REVIEW REQUIRED; chưa reprocess, không thay lock/protocol/gates.

## Khôi phục release upstream và kiểm evidence v3 — 2026-10-14

Đã lấy audit-only release `data/pre-gate-a-audit-v1`, archive SHA-256 khớp;
restore có chọn lọc vào outputs riêng. 4.745 body hashes khớp v3, 5.271 strict
receipt references khớp file/record/raw hash/URL/retrieval time, 30 sample raw
blobs khớp bytes. Mapping manifest vẫn rỗng, chưa phải producer run v3.
Finding V3-REC-001: toàn bộ 1.803 evidence hashes bind body, chỉ 15 exact spans
khớp (mẫu 1/30); không sửa historical facts/hashes. 2 regression tests PASS,
Ruff không lỗi lint. Gates/semantic quality tiếp tục BLOCKED. Chi tiết từng
bước ở [mục 12 của quy trình](QUY_TRINH_THU_TRANSE_LEGACY_T01.md#12-khôi-phục-upstream-từ-github-release-và-kiểm-lại-evidence--đã-thực-hiện).

## Content/mapping readiness v3 — 2026-10-14

Read-only inventory toàn bộ hai repository roots đã biết (loại locked_test,
hidden/reparse paths và model outputs) không tìm thêm mapping/body/acquisition
artifacts. Plan 30 facts (3/relation) được lưu trước content review, không dùng
outcomes. 22 sample facts khớp một claim; 8 khớp nhiều cặp mention. Cả 30 thiếu
body/evidence payload nên chưa đánh giá correctness hoặc as-of mapping.
Metadata/integrity kiểm độc lập đạt, 5 tests PASS, package giữ nguyên; G2 và
semantic quality tiếp tục BLOCKED_NOT_VERIFIED. Quy trình, finding và bundle
cần bổ sung tại [mục 11](QUY_TRINH_THU_TRANSE_LEGACY_T01.md#11-kiểm-tra-chất-lượng-nội-dung-và-mapping-v3--đã-thực-hiện-phần-khả-dụng).

## Replay training 101 triples với logging — 2026-10-14

Đã quan sát training hiện có qua read-only tracing, không thay RNG/calculations.
Ba checkpoint bytes khớp reference 101/20. Trên 15.150 lượt triple, 0 skip,
14.996 active updates, 86 self-loop negatives (tất cả active); cuối training
relation norms 0.7601–1.2568. Kiểm lại 15.150 saved samples/losses/norms và hashes
đạt. 25 tests observer/ranking/split/mechanics PASS; Ruff không lỗi lint.
Không chấm lại held-out/tuning, không sửa production code hoặc mở gates.
Quy trình từng bước, số liệu và diễn giải tại
[mục 10 của quy trình T01](QUY_TRINH_THU_TRANSE_LEGACY_T01.md#10-chẩn-đoán-training-101-triples-bằng-logging--đã-thực-hiện).

## Tổng hợp quy trình và kiểm tra cơ chế TransE — 2026-10-14

Đã tổng hợp toàn bộ tiến trình legacy trong
[quy trình T01](QUY_TRINH_THU_TRANSE_LEGACY_T01.md). Thêm fixture checks cho
numerical gradients (head/tail, shared indices, self-loops), sampler rejection,
saturated-side skip, inactive hinge, projection và evaluation không sửa weights.
Suite cơ chế/sampling/ranking cuối: **20 passed**, Ruff mục tiêu PASS. Có thêm
retry-budget fixtures xác nhận skip có thể xảy ra dù tồn tại negative hợp lệ;
chưa đo xác suất trên dữ liệu thật và không sửa sampling semantics. Chưa thấy
lỗi triển khai trong phạm vi này; không đổi production code/candidate policy,
không training lại T01. Self-loop behavior đúng công thức nhưng nguyên nhân
chất lượng prediction chưa được chứng minh. Gates tiếp tục BLOCKED.

## Phân tích lỗi legacy T01 — 2026-10-14

Phân tích saved ranks: lợi thế aggregate so với baseline tập trung ở 4
seen-pair triples; cả ba seeds dưới baseline trên 16 unseen-pair triples.
Self-loop top-1 lần lượt 36/34/39 trong 40 queries, đã đối chiếu score trực
tiếp từ checkpoint. Chưa sửa candidate policy, không tuning/training lại,
không thay input/gates. Chi tiết:
[T01 error analysis](audit/legacy_t01_error_analysis_20261014.md).

## Đánh giá legacy T01 101/20 được user chốt — 2026-10-14

Đã lưu design/split hash trước khi train lại từ đầu trên 101 triples. Chấm
20 held-out theo head/tail, 167 candidates, filtered ranking và average ties.
MRR seeds 13/37/101 lần lượt 0.104897/0.084878/0.093864, baseline tần suất
0.056464; Hits@1 đều 0. Kiểm lại độc lập 160 ranking rows từ saved artifacts
đạt; 8 tests PASS, Ruff không lỗi lint. Chỉ là kết quả legacy, không tuning
hoặc mở scientific gates. Chi tiết:
[T01 evaluation](audit/legacy_t01_evaluation_20261014.md). Dừng sau báo cáo.

## Kiểm tra khả năng chia T01 legacy — 2026-10-13

Audit chỉ đọc cho thấy hash split 20% tạo 98 train/23 held-out, nhưng 20/23
held-out có entity không xuất hiện trong train. Coverage-preserving witness
theo hash cố định tạo 101 train/20 held-out, giữ đủ 167 entities/10 relations
trong train; held-out chỉ phủ 7 relations và có 4 cặp entity đã có cạnh khác
trong train. Chưa khóa split, chưa training mới/MRR. 4 tests PASS; báo cáo:
[T01 split feasibility](audit/legacy_t01_split_feasibility_20261013.md).
Production gates và các blocker v3 giữ nguyên.

## Thử TransE legacy T01 theo phạm vi user chốt — 2026-10-13

Đã chạy độc lập T01 canonical của bộ v3: 121 triples/167 entities/10 relations,
TransE-L2 dimension 32, 50 epochs, seeds 13/37/101. Mỗi seed chạy hai lần,
checkpoint byte-identical trong cùng môi trường; embeddings/loss hữu hạn,
mapping/serialization/hash đã kiểm tra. Đây là thử legacy được user chốt,
không phải M2 production hoặc scientific gate PASS. Không đổi loader guards,
protocol, source lock hoặc dữ liệu. Gate A/G1/G2 và M2 production vẫn BLOCKED.
9 tests mục tiêu PASS; chưa xác thực Python 3.10/3.11. Báo cáo và giới hạn:
[legacy T01](audit/legacy_transe_t01_20261013.md). Dừng tại T01, không tự mở rộng.

## Kiểm tra trước commit remediation — 2026-10-13

Kiểm tra working tree trên Python 3.12.10: `python -m pytest -q
--basetemp=.pytest_cache/commit_verified_20261013 --tb=short` đạt **303 passed,
10 skipped**, một cảnh báo deprecation pytz. Lượt sandbox ban đầu bị lỗi quyền
thư mục tạm; lượt chạy lại với quyền phù hợp hoàn tất thành công.
`python scripts/verify_g1.py --ci --code-checks` đạt **4 passed**; chỉ là
CODE_CONFORMANCE_PASS, không chứng nhận scientific G1. `python -m ruff check .`
không có lỗi lint, nhưng báo ba warning quyền đọc thư mục; chưa kiểm tra lại
trên Python 3.10/3.11 trong lượt này.

Phạm vi: đóng gói code/tests, CI và hồ sơ audit đang mở trên nhánh remediation.
Không đưa dữ liệu nguồn hoặc bản sao `preexisting.patch` vào commit. Mức xác
nhận là **IMPLEMENTED + TESTED** (fixtures/code); không chạy production,
Neo4j thật hoặc huấn luyện trên dữ liệu thật. Gate A/G1/G2 và M2 production
tiếp tục **BLOCKED** theo hồ sơ hiện hành. Không thay protocol/source lock.

## Đánh giá lại nhánh Hương và hướng M1 → M2 — 2026-10-04

Đã fetch tất cả remote; tip Hương vẫn `e19fe25`, không có commit mới so với
review 03/10. ZIP `data/evolving_kg_downstream_v2.zip` được người dùng xác nhận,
hash không đổi. Kiểm lại 10 snapshots: export/replay/hash nhất quán; temporal
future-effective fixture và zero-gold quality PASS trên producer Hương vẫn lỗi.
Schema checkout vẫn BLOCKED 9/17, hai source Markdown gốc thiếu, raw chỉ có
`.gitkeep`, không có local `runs/` hoặc approved baseline file.

Audit cấu trúc bổ sung: T01 có 121 triples/167 entities/24 chuỗi 2-hop có hướng;
T10 có 1.205 triples/1.389 entities/313 weak components, 1.040 entities chỉ có
một láng giềng. Chín transitions chỉ thêm triples; chưa chứng minh QA/anchor
feasibility hay correction/retraction production. Khuyến nghị giữ nhánh
remediation làm nền, khôi phục upstream và sửa M1 có chọn lọc trước M2 production.
Chưa merge nhánh Hương vì xung đột locked source baseline chưa giải quyết.

Focused checkout regressions: **43 passed**; G1 code checks: **4 passed**,
không cấp scientific PASS. Ruff `src tests scripts` PASS; whole-repo Ruff FAIL
15 lỗi từ pytest fixture directories cũ; diff check báo whitespace sẵn có
trong AGENTS.md. Không chạy production/Neo4j/training hay sửa locked inputs.
Gate A/G1/G2 và M2 handoff tiếp tục BLOCKED. Kết luận, structured findings,
bằng chứng và lộ trình từng stage ở [báo cáo 04/10](audit/m1_final_direction_20261004.md).

## Nhánh khắc phục sau review Thu Hương — 2026-10-03

Đã tạo `codex/m1-thu-huong-remediation` từ `6000f38`, giữ các thay đổi đang mở.
Sửa `src/temporal/snapshot.py` để cả hai snapshot paths lọc validity trước
revision; kiểm tra revision graph và dừng khi thiếu parent, sai LogicalFactID,
cycle hoặc hai revision hiệu lực cạnh tranh. Future-effective correction không
còn loại fact cũ trước cutoff. Regression snapshot/provenance: **35 passed**;
Ruff đạt. Bước này **IMPLEMENTED + TESTED** ở fixture tier; chưa chạy production.

Chi tiết finding, bằng chứng regression và blocker: [báo cáo snapshot](audit/m1_snapshot_revision_guard_20261003.md).

Kế hoạch tích hợp chọn lọc C3–C9 và stage production, blocker/chứng cứ cần có,
và tiêu chí nghiệm thu ở [đây](audit/m1_thu_huong_remediation_plan_20261003.md).
C3 và policy identity/conflict/normalization chưa duyệt; Gate A/G1/G2, các
production stages và M2 vẫn **BLOCKED**.
Review tĩnh bổ sung phát hiện source-lock hash mismatch, helper có thể ghi
placeholder/ghi lại lock, đường rerun 108-block Stage 4.3, wrapper tự chạy
nhiều bước, copy helper có thể ghi đè và hosted model mode trên nhánh Thu
Hương. Xem [phụ lục](audit/m1_thu_huong_branch_safety_supplement_20261003.md).

### Đối chiếu input readiness read-only — 2026-10-03

Đã khôi phục đúng proposal PDF từ blob ở commit `6779bf4` vì SHA-256 khớp
source-lock; `inspect_source_lock` hiện báo proposal `MATCH`. Hai Markdown gốc
vẫn `MISSING`; bản trong Git history lệch hash nên không dùng. Raw chỉ có
`.gitkeep`, không có `runs/` hoặc artifact Stage 4.3. ZIP downstream không đổi,
không có upstream provenance/gate evidence. Xem [báo cáo input readiness](audit/m1_input_readiness_recovery_20261003.md).
W1 `--ci` chỉ đạt scaffold/contracts; strict W1 verifier vẫn FAIL vì hai
Markdown gốc thiếu. Không nhầm scaffold PASS với source-lock PASS.
Checkout phụ cũng chỉ có hai `inventory` pilot runs, config
`PROPOSED_UNFROZEN`, source lock và recorded Gate A đều `BLOCKED`.
Không mở `data/locked_test/`,
không rerun Stage 4.3, không sửa source-lock hay raw; Gate A vẫn **BLOCKED**.

## Review gói dữ liệu Thu Hương — 2026-10-03

Đã đối chiếu read-only `data/evolving_kg_downstream_v2.zip` với nhánh
`fix/data-pipeline-compliance-cont` tại `e19fe25`. Cả 10 snapshot khớp hash,
replay rows/semantic hash bằng hàm producer và CSV node/edge sets cùng metadata.
10 cutoff có timestamp khác nhau; T07–T10 vượt historical window hiện tại.
Đây là xác minh tính nhất quán file export, chưa là Neo4j database parity hay
scientific PASS. Temporal future-effective regression vẫn FAIL; evaluator
quality trả PASS khi evaluated_count=0. Package thiếu upstream provenance,
mapping as-of, gold, freeze/gate certificates và verified handoff manifests.

Gate A/G1/G2, production và M2 tiếp tục **BLOCKED**. Không chạy production
stage, không sửa raw/source-lock, không merge nhánh Thu Hương. ZIP/guide đã
được ignore. Xem [review chi tiết và bằng chứng](audit/m1_thu_huong_package_review_20261003.md).

## C4 — mapping theo cutoff, runner fixtures — 2026-10-03

Thêm regression fixtures gọi trực tiếp `run_adjudication` và `run_snapshot`:
mapping alias chỉ có sau `evidence_observed_at` không tạo FactVersion; snapshot
trước ngày supersession giữ mapping cũ và snapshot sau ngày đó dùng mapping mới.
Bộ test tập trung đạt **48 passed**, Ruff đạt. Đây là **IMPLEMENTED + TESTED**
ở fixture tier; Gate A/schema/artifact I/O được cô lập trong test, không phải
`EXECUTED` hay `VERIFIED` production.

C4 vẫn **PARTIAL/BLOCKED**: schema audit còn 9/17 bảng lệch; runtime chưa nối
stable `MentionID` và `MappingDecisionID` xuyên Claim → FactVersion → snapshot;
identity policy và mapping-catalog fingerprint/binding chưa được chứng minh.
Không chạy production. Xem [báo cáo C4](audit/m1_c4_runner_regression_20261003.md).

## C5 — text/evidence provenance và locked extraction cache — 2026-10-03

Extraction giờ từ chối body variant thiếu `normalization_version`, và chỉ dùng
identity normalization hiện tại; NFC chưa được bật khi chưa có quyết định được
duyệt. Helper extraction yêu cầu version tường minh và text đúng với version.
Locked replay bind hash input, parser, dependency lock, model/tokenizer,
normalization, prompt/schema/decoding, endpoint, runtime và nền tảng; replay
thiếu cache hoặc fingerprint thì dừng. Stage Manifest kiểm physical và
semantic hash cho `extractor_manifest.json`, nơi body variant nối clean-text
hash/version với claim span.

Focused tests: **52 passed**, một cảnh báo deprecation pytz hiện hữu; Ruff đạt.
Đây là **IMPLEMENTED + TESTED** trên fixtures, không phải extraction
EXECUTED/VERIFIED production. C5 còn **BLOCKED** cho production: schema hiện
không có `body_variants.normalization_version`, C3 còn 9/17 bảng lệch, chưa có
duyệt NFC, và local runtime fingerprint chưa được attest độc lập. Xem [báo cáo
C5](audit/m1_c5_text_provenance_20261003.md).

## C6 — source claims và append-only revisions — 2026-10-03

`run_adjudication` ghi `source_claims-v1` JSON theo provenance path và
đăng ký artifact đó trong output manifests để stage chain kiểm tra hash. Nếu
run con khai báo parent nhưng FactVersion store đã xác minh không có, runner
giờ dừng thay vì khởi động lịch sử rỗng. Support xuyên run không tạo version
mới; conflict, correction và retraction tiếp tục pending khi chưa có policy.
Focused adjudication/provenance/artifact-chain suite: **25 passed**; toàn bộ
`tests/kg_pipeline/`: **176 passed**, một cảnh báo deprecation pytz hiện hữu.
Ruff đạt, dù lượt toàn repo có warning quyền đọc thư mục pytest cũ. Đây là
**IMPLEMENTED + TESTED** fixtures;
chưa có production `EXECUTED` hoặc độc lập `VERIFIED`.

C6 còn **PARTIAL/BLOCKED**: chưa có contract schema cho SourceClaim/support
aggregation, chưa xác định nhóm nguồn độc lập, conflict/revision policy chưa
được duyệt, Stage 4.10 và Gate A vẫn chặn production. Xem [báo cáo C6]
(audit/m1_c6_claim_revision_20261003.md).

## C7 — snapshot certification và bàn giao M2 — 2026-10-03

Snapshot manifest `v2` bind semantic hash của exclusions; per-snapshot YAML
manifest được đăng ký làm output của snapshot producer stage. M2 kiểm tra
ArtifactRef chain, hash config/code/mapping/boundary, support/exclusion lineage
tới fact và claim provenance, Gate A hiện hành, cùng G1/G2 certificate đã lưu
và gắn đúng run/hash. Public single-snapshot loader cũng bắt buộc run context
và chuyển qua verified-run loader, đóng đường đọc Parquet trực tiếp bỏ qua
stage/gates. Bộ `tests/kg_pipeline/`, temporal snapshot và M2 adapter đạt
**204 passed**; Ruff mục tiêu đạt. Đây chỉ là **IMPLEMENTED + TESTED** trên
fixture, không phải production execution hay certification.

C7 còn **PARTIAL/BLOCKED**: `accepted_into_kg_at` chưa có trong contract có
thẩm quyền, schema audit vẫn lệch 9/17 bảng, boundary/identity policy chưa được
duyệt, Gate A/G1/G2 và production artifacts vẫn thiếu. Không có production
snapshot hoặc M2 handoff nào được chạy/xác minh. Xem [báo cáo C7]
(audit/m1_c7_snapshot_certification_20261003.md).

## C8 — Neo4j materialization và read-back parity — 2026-10-03

Thêm adapter chỉ materialize sau khi M2 verified-run loader chấp nhận snapshot;
đọc cạnh/support/fact trực tiếp từ canonical Parquet, giữ temporal support theo
FactVersion, ghi Neo4j bằng thao tác append-only và so sánh read-back toàn bộ
node/edge sets cùng thời gian. Parity key bắt cả lệch metadata khi counts bằng
nhau. Bộ `tests/kg_pipeline/`, temporal snapshot và M2 adapter đạt **210
passed**; Ruff mục tiêu đạt. Các test dùng driver double.

C8 **PARTIAL/BLOCKED**: không có Neo4j driver hoặc Docker daemon trong môi
trường; Gate A/G1/G2 và artifact runner production vẫn blocked. Stage 4.10
thiếu approved temporal evidence và runtime contract thiếu
`accepted_into_kg_at`, nên không thể chạy vertical slice qua snapshot runner mà
không bypass policy. Chưa có Neo4j database read-back hoặc hai production-runner
semantic hashes. Xem [báo cáo C8](audit/m1_c8_neo4j_readback_20261003.md).

## C9 — locked mode và phạm vi CI — 2026-10-03

Locked initialization kiểm tra exact pin cho dependency runtime và build;
config run chỉ lấy protocol có thẩm quyền từ `configs/protocol_v1.yaml`, không
dùng `config/protocol.yaml` làm fallback. CI mặc định chỉ chạy code checks và
G1 code conformance, không gọi verifier để cấp scientific PASS; regression
khóa ranh giới này. C9-focused tests đạt **82 passed**; full suite đạt **278
passed, 10 skipped**. Mười skip là các placeholder M2/M3/M4 và locked-test
workflow trong `tests/test_hard_invariants.py`. Ruff và diff check đạt.

C9 **IMPLEMENTED + TESTED** ở fixture/code tier; chưa có locked production
`EXECUTED` hoặc `VERIFIED`. Baseline config chưa được duyệt, `openai>=1.0.0`
chưa có exact pin trong lock, Gate A/G1/G2 và production artifacts vẫn
BLOCKED; C8 cũng chưa có Neo4j read-back thật. Xem [báo cáo C9](audit/m1_c9_locked_ci_20261003.md).
Chưa commit.

Audit machine schema chạy lại read-only sau C9: vẫn **BLOCKED 9/17** với
schema version `1.0.0`, hash
`48ad42f86088ae0e9ca8b8cbb158017bf8ec14e0d450fdeff523bf59e6902840`.
Chi tiết field mismatch được lưu tại
[JSON audit](audit/m1_c3_contract_diff_20261003.json); chưa đổi schema vì các
clock/version/reprocess choices cần approval.

## M1 C3 — 2026-09-28: machine contract và các clock

Đã thêm audit đọc `config/schema.yaml`, chặn đường production khi PyArrow hoặc
dataclass không tương thích; run lưu version/hash schema. Đã bỏ fallback 2020,
việc dùng retrieval thay ingestion và suy diễn UTC cho thời gian thiếu timezone.
Adjudication dừng khi chưa có artifact thời gian Stage 4.10 được duyệt.

Audit thực tế: **BLOCKED, 9/17 bảng lệch contract**. Code/fixture tests: toàn bộ
194 passed, 10 skipped; bộ C3 cuối cùng 9 passed; Ruff đạt. Đây không phải
scientific PASS. Cần quyết định schema migration, nguồn clock và đánh giá
reprocess trước khi triển khai phần còn lại của C3. Xem [báo cáo C3](audit/m1_c3_contract_time.md).

Đối chiếu đọc lại tại `922e319` ngày 2026-09-28 xác nhận audit còn BLOCKED ở 9/17
bảng (schema version `1.0.0`, SHA-256
`48ad42f86088ae0e9ca8b8cbb158017bf8ec14e0d450fdeff523bf59e6902840`). Hồ sơ
quyết định C3 đã được lập để xin duyệt tên/kiểu contract, căn cứ clock và phạm
vi reprocess; đây chưa phải quyết định được duyệt và chưa được ghi vào decision
log. Xem [hồ sơ quyết định C3](audit/m1_c3_decision_package.md). C3 tiếp tục
BLOCKED; không mở production adjudication hoặc snapshot.


## M1 C4–C9 — 2026-09-28: code remediation, production vẫn BLOCKED

Đã triển khai guard và fixture coverage cho mapping as-of, text/extraction
provenance, cache replay bất biến, SourceClaim/conflict handling, parent
FactVersion lineage, snapshot dependency hashes, M2 handoff, exact-set parity,
và scientific locked mode. **C4–C9 chỉ hoàn tất một phần ở mức code**; từng
checkpoint chưa đạt production certification. Ma trận M1-001–M1-020 đã được
cập nhật riêng [tại đây](audit/m1_c4_c9_finding_matrix.md), với bốn trạng thái
IMPLEMENTED, TESTED, EXECUTED và VERIFIED.

Regression cuối: **230 passed, 10 skipped**; Ruff và `git diff --check` đạt.
Đây là kiểm tra code/fixture, không phải scientific PASS. Schema machine audit
vẫn **BLOCKED: 9/17 bảng**; Gate A, G1/G2, production stages và M2 vẫn BLOCKED.
Không chạy production runner, không materialize Neo4j, không rerun hoặc sửa
Stage 4.3/raw/source-lock, không ghi decision log và chưa commit.

Sau lần regression trên, đã harden thêm C9: cấu hình local adapter nằm tại
`config/llm_adapter.yaml` và được đưa vào run fingerprint; locked extraction
từ chối thiếu adapter local/pins/decoding fields, ontology thiếu hoặc adapter
mock. Locked init đối chiếu direct dependencies với exact pins trong lock và
hiện chặn `openai>=1.0.0` vì không có exact pin tương ứng trong lock.
Extraction runner không tự chọn ontology mẫu hay mock; helper cũng cần adapter,
ontology và cache directory tường minh. Kiểm thử tập trung mới nhất:
**25 passed, 4 deselected**; Ruff và `git diff --check` đạt. Chưa chạy lại toàn
regression sau patch C9: pytest bị môi trường Windows từ chối truy cập thư mục
temporary (`WinError 5`), nên số 230/10 ở trên chỉ thuộc revision ngay trước
patch này. Xem [báo cáo C9](audit/m1_c9_locked_ci.md).

- C4: [mapping theo cutoff](audit/m1_c4_mapping.md) — còn thiếu stable mention ID và identity policy.
- C5: [text và extraction provenance](audit/m1_c5_text_extraction.md) — normalization mới chưa được phê duyệt.
- C6: [claims và revisions](audit/m1_c6_claims_revisions.md), cập nhật fixture
  ngày 2026-10-03 tại [đây](audit/m1_c6_claim_revision_20261003.md) — source
  paths đã được persist/bind; policy support/conflict và production vẫn BLOCKED.
- C7: [snapshot và bàn giao M2](audit/m1_c7_snapshots_m2.md) — acceptance clock, boundaries và G1/G2 còn thiếu.
- C8: [Neo4j parity](audit/m1_c8_neo4j_parity.md) — chưa có materialization/read-back thật.
- C9: [locked mode và CI](audit/m1_c9_locked_ci.md) — CI chưa thể cấp chứng nhận artifact-backed.


## M1 C2 — 2026-09-28: chuỗi artifact và bàn giao M2

Đã triển khai ArtifactRef và xác minh đệ quy run/stage lineage cho canonical
Parquet. Các runner bind input/output và Gate A; M2 yêu cầu snapshot manifest,
producer hoàn tất, Gate A hợp lệ và đúng snapshot được yêu cầu. Kiểm thử toàn bộ:
187 passed, 10 skipped; bổ sung ca vòng stage: bộ test chuỗi 11 passed. Đây là
kết quả code/fixture, không phải production hay G1/G2 PASS. Gate A vẫn BLOCKED.
Chi tiết và phần dependency chưa khóa: [báo cáo C2](audit/m1_c2_artifact_chain.md).


## M1 C1 — 2026-09-28: chặn scientific PASS sai

Đã triển khai và kiểm thử guard G1/G2: yêu cầu run rõ ràng, bỏ synthetic fallback,
chọn run theo mtime và miễn kiểm chứng G1 bằng tag. Kiểm tra cấu trúc/fixture được
tách khỏi chứng nhận khoa học. Chẩn đoán quality không PASS khi không có bản ghi
được đánh giá hoặc thiếu coverage của gold.

Regression: 174 passed, 10 skipped; bộ guard cuối cùng: 16 passed; Ruff và diff
check đạt. Đây chỉ là bằng chứng kỹ thuật. G1/G2 vẫn BLOCKED do chưa có evaluator
khoa học đầy đủ; Gate A và production không được mở. C2–C9 chưa hoàn thành.
Chi tiết: [báo cáo C1](audit/m1_c1_gate_guards.md).

## Checkpoint khắc phục 0 — 2026-09-20

Nhánh sửa: `fix/data-pipeline-compliance`, từ `origin/feature/data_try` tại `4c24da2`.
Đã lập ma trận 24 bước (`data_pipeline_compliance.md`) và ADR 0007 theo lựa chọn
của người dùng: giữ ba original với hash baseline, không placeholder hoặc đổi hash.
Source lock/protocol và artifact lịch sử không thay đổi. Chưa sửa runtime Ticket A.

Trạng thái checkpoint: **VALIDATION INCOMPLETE**, không phải PASS. Các lệnh kiểm
JSONL, historical-prefix và `git diff --check` chưa chạy được do bộ kiểm tra quyền
công cụ tạm thời không khả dụng. Tìm file ở checkout hiện tại chỉ thấy
`sources/README.md` trong `sources/` và `.gitkeep` trong `data/raw/`; chưa có bằng
chứng local để kiểm lại dữ liệu production. Xem `checkpoint_0_report.md`.

Các kết quả PASS/test/count bên dưới là báo cáo lịch sử ngày 2026-09-16, không
phải kết quả chạy lại trong checkpoint này. Không rerun acquisition hoặc tự mở
stage downstream để khắc phục thiếu dữ liệu.

## Checkpoint R1 — Baseline and Execution Guards — 2026-09-20

Các guard về baseline và fingerprint đã được triển khai đầy đủ cho R1.

- Source lock kiểm tra đúng ba role gốc, không cho qua bằng placeholder.
- Fingerprint bao gồm cấu trúc, code, file nguồn, ontology, protocol và corpus scope.
- Trạng thái cấu hình được kiểm tra sự đồng thuận (`APPROVED`) ở config_baseline, được lưu vào `config_approval` trong manifest thay vì cứng ngắc là FROZEN. Cập nhật này ngăn run chạy tiếp nếu có thay đổi ngoài lề.
- Các bài kiểm tra validation (hợp lệ schema của cấu hình, resumption rollback khi approval thay đổi) đã được bổ sung.
- Không giả mạo bất kỳ nguồn hoặc quyết định phê duyệt nào. Do thiếu tài liệu và gói data production, pipeline hiện tại vẫn đang **BLOCKED** ở input readiness.
- **Retest hoàn tất**: Toàn bộ hệ thống (gồm validate config_approval, shell commands) đã vượt qua regression tests. R1 đã hoàn thành phần code, Gate A từ chối chính xác khi config bị unfrozen.

## Checkpoint R2 — Acquisition Trust and Identity — 2026-09-20

Tiếp nối R1, hệ thống đã triển khai các cấu trúc định danh và trust:
- Bổ sung định nghĩa PK/FK ở `contracts.py` và check bắt buộc trong Gate A (`A-011`). 
- Chỉnh sửa `_recovery_row` để đánh giá strict timestamp tại thời điểm scan. Bằng chứng sai định dạng ngày tháng hay thiếu timezone giờ sẽ hạ xuống mức không strict (giữ lại làm ledger) thay vì làm nổ cả quá trình inventory.
- Viết test coverage (`test_inventory.py`) cho nhiều luồng (dup event, multiple publishers cho cùng 1 byte, strict vs partial timestamps).
- Việc test đã hoàn tất thành công. Xem chi tiết tại `checkpoint_r2_progress.md`.

## Checkpoint R3 — Storage and Reproducibility — 2026-09-20

Hệ thống lưu trữ và toàn vẹn dữ liệu được cải thiện ở R3:
- Cài đặt `exclusive_artifact_lock` dùng `os.mkdir` (atomic OS-level) để đảm bảo đồng bộ khóa đa tiến trình trên cả Windows và Linux. Khóa bao phủ trọn vẹn quy trình check-verify-publish.
- Xử lý Crash recovery: Nếu một table parquet và sidecar bị can thiệp nhưng nội dung khóa học (`semantic_sha256`) lệch với `input_lock` đang chạy, `ArtifactConflict` sẽ ném ra, chặn không cho tái sử dụng (hoặc ghi đè). Đã có test coverage `test_tampered_table_and_manifest_rejected_during_write`.
- Đã loại bỏ các `run_id` bị lọt vào `semantic_sha256` bằng cách chỉ lưu đường dẫn tương đối (relative to run_dir). Đảm bảo tính cross-run reproducibility độc lập.
- Chi tiết xem tại `checkpoint_r3_progress.md`.

## Checkpoint R4 — Gates and Integration — 2026-09-20

Việc định danh và đánh giá Gate A được củng cố ở R4:
- `latest_gate_a_report` đã chuyển sang sắp xếp báo cáo dựa trên metadata thực `evaluated_at_real` chứa trong file thay vì dùng UUID lexicographical sort.
- Ngăn chặn stale PASS: `evaluate_gate_a` gọi `load_run_manifest` và tự động fail nếu cấu hình (config fingerprints) bị trôi lệch sau khi init run. Đã thêm test `test_input_mutation_invalidates_gate` để chứng minh báo cáo PASS giả bị bác bỏ nếu input thực tế không khớp.
- Khôi phục `.gitignore` strict cho thư mục `data/locked_test/*`, bảo vệ tính vô hình của tệp held-out. Thêm bài test `test_locked_test_payload_ignored` dùng `git check-ignore` xác thực điều này.
- `cli.py` đã đảm bảo trả mã exit hợp lệ (`0` khi `PASS`, `2` khi bị block/fail hoặc crash).
- Xem chi tiết tại `checkpoint_r4_progress.md`. 
Lưu ý: Môi trường hiện tại là Python 3.12, cần xác thực lại trên CI với Python 3.11.

## Báo cáo lịch sử — giữ nguyên

Lần đối chiếu gần nhất: 2026-09-16 (Asia/Saigon)

## Điểm dừng hiện tại

Ticket A đã hoàn tất phần triển khai và báo cáo inventory trong run mới
`llm_rebuild_v2_audit_01`. Gate A đang **BLOCKED**, không phải PASS. Chưa chạy
ticket sau, LLM, pilot, full-corpus inference, network refetch hoặc ghi Neo4j.

## Stage 4.3 - PASS trong phạm vi đã chứng minh

Bằng chứng được đọc và đối chiếu độc lập từ
`data/stage_4_3_runs/stage4_3_final_20260906T144016Z/` sang
`runs/llm_rebuild_v2_audit_01/reports/stage_4_3_reconciliation.json`.

- Final manifest và validation report: PASS/PASS.
- Tất cả hash output trong final manifest đều khớp.
- `discovered_urls.parquet`: 4,692 observation và 3,344 unique URL.
- `archive_candidates.parquet`: 72 dòng.
- `discovery_log.jsonl`: 245,928 record hợp lệ, không rỗng; 0 record lỗi.
- Tuoi Tre historical blocks: 108.

Không chạy lại `src/03b_run_tuoitre_historical_window.py`. Trạng thái trong
`docs/data_pipeline_spec.md` chỉ được đối chiếu từ bằng chứng đã kiểm chứng này.
Điều này không chứng nhận Stage 4.4 hoặc scientific readiness của Ticket A.

## Ticket A - triển khai xong; scientific input readiness BLOCKED

Artifact của run: `runs/llm_rebuild_v2_audit_01/`.

Kết quả inventory thực tế:

- 5,168 raw path / 5,168 giá trị SHA-256 hiện tại khác nhau; 0 lỗi đọc và
  0 filename-hash mismatch.
- 5,167 raw path được nhận diện là HTML và 1 path là text/plain.
- 4,745 body variant, 5,168 source membership và 4,745 exact-body cluster;
  352 cluster có nhiều hơn một membership. Exact clustering giữ toàn bộ
  membership; không suy luận near-duplicate/copy/lineage.
- 20 recovery record nối bằng exact hash và 20 source-version row trỏ tới 18
  blob. Tất cả đều partial: 0 strict retrieval. Thiết kế này cố ý giữ nhiều
  retrieval riêng biệt thay vì gộp chúng.
- 5,150 blob không có direct acquisition evidence; 18 blob có partial evidence
  nhưng thiếu field acquisition bắt buộc. Hash blob hiện tại được ghi là
  computed-now evidence, không phải historical proof.
- Một raw item sinh body rỗng để review. Bốn JSON manifest rỗng có sẵn được ghi
  là evidence-scan review issue không chặn.
- Discovery observation, URL, retrieval record và raw blob là các đơn vị không
  so sánh trực tiếp; không ép số lượng của đơn vị này khớp đơn vị khác.

Bằng chứng gate: `runs/llm_rebuild_v2_audit_01/gates/gate_A.json`.

| Gate check | Kết quả |
| --- | --- |
| Stage 4.3 reconciliation, table/schema readability, raw hash/read audit, giữ retrieval ID, loại legacy decision input | PASS |
| Strict raw provenance | BLOCKED: 0 strict raw path; 5,150 unresolved |
| Source lock | BLOCKED: thiếu cả ba locked original đúng hash |
| Config baseline | BLOCKED: `PROPOSED_UNFROZEN` |
| Near-duplicate/copy/lineage policy | BLOCKED: chưa có semantic policy được duyệt |
| Tổng thể Gate A | **BLOCKED**; lệnh verify thoát đúng với code 2 |

## Kiểm chứng đã chạy

- `python -m ruff check --no-cache src/kg_pipeline tests/kg_pipeline`: PASS.
- `python -m pytest -q`: **63 passed, 14 skipped**. (Python 3.12).
- `git diff --check`: PASS; không báo lỗi whitespace.

## Cần có trước khi Gate A PASS theo khoa học

1. Cung cấp hoặc chính thức thay thế, với thẩm quyền khoa học, các locked
   original đang thiếu mà không sửa `data/manifests/sources.lock.json` để khớp
   một file khác.
2. Khôi phục hoặc quản trị có chủ đích raw acquisition provenance: exact blob
   hash, source/URL/final URL và thời điểm retrieval thật. Không dùng mtime hoặc
   page metadata làm evidence thay thế.
3. Duyệt baseline cho configuration/ontology/time field, bao gồm mâu thuẫn
   10-versus-11 relation và phân biệt `retrieved_at_real` với
   `ingested_at_real`.
4. Duyệt near-duplicate/copy/lineage policy có version nếu cần suy luận vượt ra
   ngoài exact body hash.

Stage tiếp theo cần chỉ đạo rõ từ user sau khi gate liên quan và các quyết định
khoa học thật sự được giải quyết.
