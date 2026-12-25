# Bàn giao sau SED⁺-QR Dev · 25/12/2026

Đã hoàn tất 128/128 khối và 8.448 lượt huấn luyện theo [AMEND-2026-014](amendments/AMEND-2026-014.yaml). [Báo cáo](reports/sedqr_dev128_20261225_v1/README.md) · [Tra cứu theo tổ hợp](reports/sedqr_dev128_20261225_v1/ket-qua.html). Không chạy lại. M3 đạt yêu cầu chính ở cả 8 tổ hợp nối lại cạnh nhưng trượt hiệu chuẩn đối chứng tăng trưởng. Ở nhánh đổi đuôi 50%, độ nhạy bậc 2 có CI 95% từ 43,74% đến 61,58%. Chưa đưa M3 vào production. Kết luận W8 giữ nguyên.

## Bàn giao sau W8 · 25/12/2026 20:02 UTC+7

**Đã kết thúc W8. Không chạy lại các lệnh cũ bên dưới.** [Báo cáo nghiệm thu](reports/W8-LOCKED-S418-20261225.md) · [Manifest W8](outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json). Hai tag local cùng ở `3fed57b`, chưa push. W7 PASS, G2 mô tả, **G3 FAIL** vì độ nhạy 27,42% và 29,58% dưới ngưỡng 50%. H1 chưa đủ bằng chứng. Giữ nguyên đầu ra và nhật ký.

Việc ngoài đợt chạy này còn gồm tái xuất PDF/PPTX/HTML, sao lưu R1/R2/R3 ngoài C: và khép lại P3-08. Giữ công khai P35B-NUM-01 (`reps_changed=1`). Không gộp R2 và R3 thành mẫu độc lập.

## Lịch sử trước khi khởi động lại · 25/12/2026 14:12 UTC+7

**ĐÃ TẠM DỪNG SẠCH — BẠN CÓ THỂ TẮT MÁY AN TOÀN.** `AMEND-2026-013.yaml` đã ký (`APPROVED`), chứng chỉ G2 mô tả đã cấp (`PASS_WITH_DESCRIPTIVE_G2`, `scientific_certified=False`, `blockers=0`), toàn bộ code/docs/configs (`v1.0-frozen`) đã commit local sạch (tới `a150963`, chưa push). Đã hủy `task-531` (W7 `dev_dryrun`, mới chạy `~3 ph`), không còn tiến trình Python dự án trong WSL2, `outputs/m2_m3_m4_s418_w7_dryrun_20261225` rỗng (`0` tệp), chưa gắn tag W1/W7, chưa chạm `data/locked_test/`, chưa chạy W8. **Tuyệt đối không chạy lại R3, không xóa/sửa R1, R2, R3, `p3-wsl-e744` (`898a3994...`), `p3_standalone_v2`, `outputs/m1_s418_production_20261214/` hay `outputs/m1_s412_production_20261214/`.**

## Trạng thái đã khóa trên đĩa

- **Cổng 1 · R3 (`runs/p3_full168_r3` & `runs/p3_full168_r3_audit_20261225/`):** `168/168` trùng bit với R2 (`E`, `R`, `loss_history`, `final_loss`, `schedule_sha256`, `binding_sha256`, 28/29 `.npy` — chỉ khác `created_at_utc.npy`), `6,110 h` trong lô (**`2,515×` R2**), `6,402 h` tổng (**`3,25×` R2**), `manifest.json` SHA-256 `5d9af1827b7dd2952190ef59aa34a18e99c829d779d9fa38ee224fe9915e08d9`. **Không gộp R2/R3 thành 8 block độc lập.**
- **Cổng 2 · `G2-R2` đóng sổ mô tả (`outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/`):** `24 AGREED + 30 ADJUDICATED + 0 OPEN = 54/54`, `88/88 DECIDED`, `R02` blind confirmed, `f_after_lock=4/4 "1"`. Chứng chỉ đã cấp: [m1_s418_descriptive_g2_cert.json](outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/m1_s418_descriptive_g2_cert.json) (**`PASS_WITH_DESCRIPTIVE_G2`, `scientific_certified=False`, `blockers=0`**). Công khai: `PX_01 = project_owner` (`independent_from_r1_owner_v1=false`, nghiêng `R2=63 / R1=22 / CUSTOM_OR_BOTH=3`), `ab_sent_at`/`cdef_sent_at = UNKNOWN_NOT_RECALLED`, 2 chênh lệch ngày URL GenK (`CASE_074`, `CASE_081`).
- **Cổng 3 · Vá `PROD-001`–`PROD-009` & Benchmark WSL2:** `ruff` PASS; `pytest` thật trên WSL2 (`/home/ducan/.venv-evolving-kg/bin/python`): **`33 passed, 12 subtests passed in 27.01s`**. Dự phóng W8 bảo thủ (`sensitivity_epochs=[400]`, gồm `T06`/`T10` positive control): **`~1,211 h` (`~73 ph`, `workers=3`)** / `~1,613 h` (`workers=1`) — **PASS** cả `00:00 26/12` lẫn `12:00 26/12`. *(Ghi chú: `_entity_scores_qn` `~23,4 ph`, `M4 65.844q` cận trên `~23,9 ph`, `s412` `dirty_state=true` nên M3 chỉ sinh `RETAIN/ABSTAIN`.)*
- **Chuỗi commit local sạch (chưa push):**
  - `f9723cb` — `.gitignore` (loại `.cache/` và `~5,13 GB` file raw `.npz` trong `reports/figures_c/`)
  - `8a18cf9` — governance, `AMEND-2026-009..013` (`AMEND-2026-013.yaml` đã `APPROVED`, `amend_sha256=3e2dd5fd...4050`), `decisions/decision_log.jsonl` (`amend_2026_013_post_scope_c_w8_approval_20261225`), `.gitattributes` + `.bin`
  - `b4815cd` — `canonical_s418`, pin `s412`, descriptive G2 certifier, bản vá `PROD-001`–`PROD-009` + test
  - `32cfd90` — script báo cáo HTML
  - `42b9389` — tài liệu, research notes, biểu đồ phi nhị phân (`446` tệp, `46,56 MB`, `0` tệp `>= 5 MB`)
  - `a150963` — `configs/{kge,statistics,protocol_v1}.yaml` (`v1.0-frozen`, `wcb: {seed: 101, draws: 9999}`)

## Các bước tiếp tục khi bật máy lại (tổng `~1 giờ 40 – 2 giờ`)

1. **Chạy lại W7 `dev_dryrun` trên WSL2 (`~28–32 ph`):** `mode='dev_dryrun'`, `m1_layout='canonical_s418'`, `dryrun_dir=outputs/m1_s418_production_20261214`, `s412_dir=outputs/m1_s412_production_20261214`, `out_dir=outputs/m2_m3_m4_s418_w7_dryrun_20261225`, `epochs=20`, `sensitivity_epochs=(20,)`, `max_queries_per_head=1`, `wcb_draws=9999`, `workers=3`. *(Thư mục đầu ra hiện rỗng `0` tệp, an toàn chạy lại ngay.)*
2. **Xây `data/manifests/w7_freeze.yaml`, kiểm tra & gắn tag local (`~3–5 ph`):**
   - `build_w7_freeze_manifest.py --m1-layout canonical_s418 --m1-dir outputs/m1_s418_production_20261214 --m2-m4-dir outputs/m2_m3_m4_s418_w7_dryrun_20261225 --out-yaml data/manifests/w7_freeze.yaml`
   - Commit sạch `data/manifests/w7_freeze.yaml` (không push).
   - Chạy `scripts/verify_w1.py`, `scripts/verify_w7.py` (không `--ci`), full `pytest -q` trong WSL2, rồi gắn tag local `v0.1-source-lock` (`freeze_w1.py`) và `protocol-v1-frozen` (`freeze_protocol.py`).
3. **Chạy W8 locked run trong WSL2 (`~65–75 ph`):**
   - `scripts/run_w8_locked.py --m1-dir outputs/m1_s418_production_20261214 --cert-path outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/m1_s418_descriptive_g2_cert.json --freeze-manifest data/manifests/w7_freeze.yaml --out-dir outputs/w8_locked_s418_20261225 --m1-layout canonical_s418 --allow-descriptive-g2 --s412-dir outputs/m1_s412_production_20261214 --sensitivity-epochs 400 --workers 3`
   - Nghiệm thu artifact, báo cáo trung thực `G3` (kể cả `FAIL`/`INCONCLUSIVE`) và `M3` (`RETAIN/ABSTAIN`). Sau W8 mới xét tái xuất `scope_c.pdf`/`Scope_C.pptx`/`report_c_detailed.html` (mốc `22/12` / `20/12`), sao lưu R1/R2/R3 (~5 GB) ra ngoài ổ `C:`, và công khai `reps_changed=1` ở `P35B-NUM-01`. Xem [POST_R3_SCIENTIFIC_AND_ENV_AUDIT_20261225.md](docs/audit/POST_R3_SCIENTIFIC_AND_ENV_AUDIT_20261225.md).

---

## Lịch sử đến 03:13 · chỉ để truy nguyên

# Bàn giao hiện hành · 25/12/2026 03:13 UTC+7

**R3 chính thức chưa khởi chạy. Đã chọn `n=3` (3 worker) và hoàn tất [R3_BENCHMARK_RESULTS.md](R3_BENCHMARK_RESULTS.md).** Điểm chặn duy nhất trước khi chạy Block 0 là RAM Windows trống hiện **`5,005–5,539 GiB` trước WSL** (`3,803–4,191 GiB` sau khi mở WSL trong `bench4` lần 2), **chưa đạt ngưỡng bắt buộc `>= 6,0 GiB` sau khi khởi động WSL**. Giữ nguyên worktree `p3-wsl-e744`, venv `.venv-p3-e729`, R1, R2 và junction `runs\`. **Chỉ dùng `runs\p3_standalone_v2\RUN_P3_FULL168_R3.cmd`, tuyệt đối không dùng launcher cũ ở gốc `runs\`.**

## Điểm chặn cần chủ sở hữu thao tác trước khi chạy R3

1. Đóng các ứng dụng nền nặng không cần thiết để giải phóng ít nhất `2,5–3,0 GiB` RAM trước khi chạy (lúc `03:09 UTC+7`: `ChatGPT` `1.664 MiB`, `codex` `241 MiB`, `agy` `1.438 MiB`, `node` `796 MiB`, `msedgewebview2` `676 MiB`, `copilot` `136 MiB`, `Orca` `87 MiB`). Lưu ý `bench4` lần 1 bị ngắt do Windows Update tự cài `9PLM9XGG6VKS-OpenAI.Codex` lúc `02:56:56` — nên tạm hoãn cập nhật tự động của Windows/Microsoft Store trong khung ~7 giờ chạy R3.
2. Cắm sạc AC (lúc kiểm: `BatteryStatus=2`, 99%), không sleep/đóng nắp máy, không chạy `wsl --shutdown`. Mở **PowerShell/CMD độc lập ngoài Orca/CLI**.
3. Chạy tuần tự **từng block** với `n=3` (launcher tự kiểm khóa chống trùng, warmup WSL 60 s, bắt buộc `min(avail) >= 6,0 GiB`, disk `>= 15 GiB`, sàn RAM chạy `2,0 GiB`, sleep guard, `OMP/MKL/OPENBLAS_NUM_THREADS=1`, tự dừng sau 1 block và xác minh receipt/commit/native):
   - Block 0: `"C:\Users\ducan\evolving-kg-drift-runs\p3_standalone_v2\RUN_P3_FULL168_R3.cmd" block 3 approve-b0 --approved-block` (kỳ vọng `exit 2`, `FULL_PARTIAL`, `42/168`)
   - Block 1 (chỉ sau khi xác minh Block 0): thay `approve-b0` bằng `approve-b1` (kỳ vọng `exit 2`, `84/168`)
   - Block 2 (chỉ sau khi xác minh Block 1): `approve-b2` (kỳ vọng `exit 2`, `126/168`)
   - Block 3 (chỉ sau khi xác minh Block 2): `approve-b3` (kỳ vọng `exit 0`, `FULL_COMPLETED`, `168/168`)
4. Theo dõi tiến độ bằng `"C:\Users\ducan\evolving-kg-drift-runs\p3_standalone_v2\CHECK_P3_FULL168_R3.cmd"`. Log mỗi lần gọi lưu riêng tại `runs\p3a_<UTC>_block3\`; đầu ra R3 duy nhất tại `runs\p3_full168_r3\`.
5. Lưu ý guard: `launch.py` tự chặn theo RAM (6 GiB đầu, 2 GiB sàn), đĩa (`15 GiB` C), lỗi `nvidia-smi` và sleep; `worker.py`/`torch_p3.py` chặn trùng lock, sai pin/git, đĩa (`11 GiB` D), VRAM `min(2048, free-768) MiB` và launch `>= 1,5 s`. **Nguồn AC và nhiệt độ GPU được ghi log (`host.csv`) nhưng không tự ngắt trong `launch.py`** — chủ sở hữu kiểm tra AC trước khi chạy (nhiệt max `bench3`: `44,53°C`).

## Khi tiếp quản sau R3 (hoặc nếu gián đoạn)

1. Kiểm tra tiến trình Windows/WSL, `p3_full168_r3`, `p3a_*_block3\events.jsonl`, `stdout.log`, `stderr.log`, `host.csv`, `linux.jsonl`, `exit` code. Tuyệt đối không chạy trùng.
2. Sau khi đủ `168/168` model và `4/4` commit: kiểm chứng độc lập hash, `native.json`, leakage, 400 epoch, 67.200 loss; so sánh R2–R3 theo từng `model_id` (E/R arrays, loss, schedule, Procrustes v1/v2, H1, Simpson, H3–H5, FACT) và lưu `R3_REPRODUCIBILITY_REPORT.md`. Không xem R2/R3 cùng seed là mẫu độc lập.

### Bằng chứng mới

- [R3_BENCHMARK_RESULTS.md](R3_BENCHMARK_RESULTS.md): so sánh 1/2/3/4 worker, nguyên nhân dừng `bench4`, SHA-256 `p3_standalone_v2` (8/8 test OK), chi tiết ETA `6,324 giờ` (`6,342 giờ` gồm warmup ep 1–3).
- [R2 v3](runs/p3_full168_r2_analysis_20261225_v3/BAO_CAO_PHAN_TICH_R2_V3.md) và [đối chiếu E3 §4.2](runs/p3_full168_r2_analysis_20261225_v3/DOI_CHIEU_E3.md).

---

## Lịch sử đến 02:32 · chỉ để truy nguyên

# Bàn giao hiện hành · 25/12/2026 02:32 UTC+7

**Có thể thoát Orca sau khi lưu công việc. Chưa chạy R3.** Giữ nguyên worktree p3-wsl-e744 và venv .venv-p3-e729. Không xóa junction runs hoặc dữ liệu bên dưới. Không nhấp RUN hiện tại. Lệnh kiểm tra chỉ đọc nằm ở [hướng dẫn vận hành](R3_EXECUTION_GUIDE.md).

1. Khi tiếp quản, kiểm tra PID Windows/WSL, thư mục R3, log mới, registration và receipt trước mọi thao tác. Ubuntu đã tự dừng sau dry-run. Nếu đã có job, chỉ theo dõi. Không dựa vào số dòng JSONL để tính tiến độ.
2. Đọc [trạng thái](PROJECT_STATUS.md) và [kế hoạch](R3_OPTIMIZATION_PLAN.md). Mã huấn luyện phải ở commit 898a39948a77e935499d665918fecc09d5f3906a sạch. Main cf06129 đang có thay đổi của chủ sở hữu. Đối chiếu toàn bộ pin trong hướng dẫn.
3. **Chờ duyệt** phiên bản launcher có khóa chống trùng, bảo toàn chứng cứ mỗi lần, kiểm RAM và chống sleep, dừng sau một block. Cần trình đo riêng vì pilot hiện không nhận giới hạn 1/2 worker. Chưa cấp phép benchmark hay huấn luyện. Không dùng drop_caches hoặc cờ bỏ qua dự trữ.
4. Chỉ sau khi có số đo A/B/C trên cả hai KG mới lập báo cáo benchmark, chọn cấu hình và xin duyệt chạy R3. Giữ WN18RR_1170 ngoài GPU. Mỗi block 42 mô hình, 6 lô, 3 cặp seed 13→37, 37→101, 101→13. Dừng để kiểm chứng và báo cáo. Không cộng R2 và R3 thành tám mẫu.
5. Sau khi đủ R3 mới tạo báo cáo tái lập. So E/R, loss từng epoch, lịch, SHA, phép xoay, H1, Simpson, H3–H5 theo từng model_id. Phân biệt khác biệt metadata và số học. Nếu thiếu dữ liệu, không thay đổi ngưỡng.

### Bằng chứng đã đóng gói

- [Báo cáo R2 v3](runs/p3_full168_r2_analysis_20261225_v3/BAO_CAO_PHAN_TICH_R2_V3.md) và [phụ lục đối chiếu E3 §4.2](runs/p3_full168_r2_analysis_20261225_v3/DOI_CHIEU_E3.md). Đã sửa trình tạo báo cáo bằng bản độc lập. Bản v2 còn nguyên để truy vết.
- [Kiểm toán CPU](runs/p3_full168_r2_analysis_20261225_v3/audit_cpu.py), [log](runs/p3_full168_r2_analysis_20261225_v3/audit.log), [renderer](runs/p3_full168_r2_analysis_20261225_v3/render_report_v3.py), [manifest](runs/p3_full168_r2_analysis_20261225_v3/manifest.json) có SHA-256 70538b7c412e75bf8af65a1f4ae3868c7d0f98dfa6f6bff32f6ead31c049b639.
- Tồn đọng khoa học gồm nghĩa của tiêu chí Simpson, cách dùng fold, phạm vi tương quan phần dư D và xác nhận G2. Không tự chọn dựa trên hiệu ứng R2. Chưa mở production.

---

## Lịch sử đến 02:13 · chỉ để truy nguyên, không thực thi các bước cũ

# Bàn giao dự án evolving-kg-drift

[Trạng thái dự án](PROJECT_STATUS.md) · Hạn nghiên cứu 26/12/2026

## Điểm tiếp tục ngày 25/12/2026

R2 đã hoàn tất. Chủ sở hữu sẽ tự chạy R3 ngoài Orca. Khi mở lại phiên, kiểm tra tiến trình và kết quả R3 trước khi khởi chạy bất kỳ lượt nào. Không tự chạy thêm GPU.

## Hồ sơ R2

- [Bàn giao huấn luyện](runs/p3_full168_r2_handoff_20261224.md) và [kết quả 4 block](runs/p3_full168_r2/report.json).
- [Phân tích ban đầu](runs/p3_full168_r2_analysis_20261225/BAO_CAO_PHAN_TICH_R2.md) và [bản v2 đang kiểm tra](runs/p3_full168_r2_analysis_20261225_v2/BAO_CAO_PHAN_TICH_R2.md).
- Commit thực nghiệm `898a39948a77e935499d665918fecc09d5f3906a`. Manifest SHA-256 `ca3308a2578ce364821839f06db05280b0a720799920ee5527f0195fb1b38921`.
- WN18RR_7320 và FACT_822 có 84 mô hình mỗi bộ. Ba seed 13/37/101 có 56 mô hình mỗi seed. Trong 9.954 dòng metrics có 354 dòng từ các lượt bị ngắt. Dùng 9.600 dòng thuộc 24 lô hoàn tất, tránh đếm trùng.

## Chạy R3 ngoài Orca

1. Mở thư mục `runs\` trong dự án chính. Junction trỏ tới `C:\Users\ducan\evolving-kg-drift-runs`. Xóa tệp qua junction sẽ xóa bản gốc trên ổ C.
2. Kiểm tra tác vụ CPU v2 trước khi thoát Orca vì việc thoát có thể ngắt phân tích. Cắm sạc, đóng ứng dụng nặng và kiểm tra RAM sau khi WSL khởi động. Nên có ít nhất 5 GiB trống. R2 từng dừng khi RAM xuống dưới 2 GiB.
3. Nếu chưa có phiên huấn luyện, mở `RUN_P3_FULL168_R3.cmd` đúng một lần. Theo dõi bằng `CHECK_P3_FULL168_R3.cmd`. Nếu lỗi, giữ log, mã thoát và failure.json để chẩn đoán.
4. Khi hoàn tất, đối chiếu `p3_full168_r3_summary.json` với report, 4 block và 168 cặp checkpoint/biên nhận. Kiểm tra seed, hash, parity, leakage và so sánh từng ID với R2. Không cộng lượt lặp thành mẫu độc lập.

## Việc còn lại

- Xác minh lượt chạy lại CPU v2 và nghiệm thu chéo các bảng theo bậc, Simpson, FACT, nhóm chuyển tầng và 72 checkpoint H3–H5. Kiểm tra tình trạng tệp sau khi thoát Orca trước khi dùng số liệu.
- G2 còn chờ xác nhận chấm độc lập 54 đơn vị, đồng thuận, phân xử và phụ lục ngưỡng được duyệt. Chưa mở production.

Cập nhật 02:13 ngày 25/12/2026. Worker CPU đã kết thúc, Ubuntu đã dừng. Bảng v2 đã lưu, 4/4 kiểm thử đạt. [Báo cáo v2](runs/p3_full168_r2_analysis_20261225_v2/BAO_CAO_PHAN_TICH_R2_V2.md) còn lỗi mã hóa tiếng Việt trong nội dung và thiếu khoảng tin cậy, giá trị p của H1. Khi mở lại Orca, kiểm tra R3 trước, sau đó sửa trình tạo báo cáo và nghiệm thu chéo v2. Giữ nguyên 168 checkpoint R2.
