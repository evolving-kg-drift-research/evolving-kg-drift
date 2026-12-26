# Demo P7 · Năm phút đối chiếu kết quả

Mở [bản trình chiếu](Defense_P7.pptx) ở chế độ người thuyết trình. Chuẩn bị [báo cáo](report_p7.pdf) và [45 câu hỏi](QA_P7.md). Khi chỉ có gói nộp hoặc máy trình chiếu chặn nạp DLL, dùng các trang tương ứng bên dưới (hoặc bản kết xuất `--tables-json` đã lưu) và nói rõ đang trình bày kết quả đã lưu. Kiểm tra trực tiếp cần kho dự án, lịch sử Git chứa `git.commit`, đầy đủ **67 nguồn trực tiếp** (39 tệp theo dõi trong Git tại `git.commit` + 28 artifact nghiên cứu cục bộ tại `outputs/`, `runs/`), và **128 tệp NPZ gián tiếp của Dev128** ghim qua manifest.

## Tiền kiểm trước khi chạy

Trước khi chạy trình kiểm chứng, xác nhận các điều kiện chỉ đọc sau (không sửa dữ liệu, không chạy lại W8, không dựng lại P6, không truy cập `data/locked_test/`):

1. **Môi trường Python:** Trên máy Windows có Application Control chặn DLL `_parquet`, dùng `/home/ducan/.venv-evolving-kg/bin/python -B` trong Ubuntu WSL (`PYTHONUTF8=1`, `OPENBLAS_NUM_THREADS=1`). Trên máy Windows không bị chặn, dùng `.\.venv\Scripts\python.exe -B`.
2. **Lịch sử Git:** Kho phải có `.git` và commit `009bfa820ba33e6ae637f74aa552e65ae0bb5579` (`git.commit` trong [manifest](submission_manifest.json)) phải truy xuất được bằng `git cat-file -e 009bfa820ba33e6ae637f74aa552e65ae0bb5579^{commit}` (không dùng shallow clone bị cắt mất commit nguồn). Trình kiểm P7-R01 đối chiếu 39 blob theo đúng `git.commit`, độc lập với `HEAD`, `GIT_INDEX_FILE` và `dirty_state`.
3. **Thuộc tính xuống dòng:** Các tệp văn bản P7 (`REPORT_P7.md`, `report_p7.tex`, `p7_tables.tex`, `QA_P7.md`, `DEMO_P7.md`, `submission_manifest.json`, `scripts/verify_p7_consistency.py`) phải là LF thuần. Hai tệp lịch sử `reports/p6/submission_manifest.json` và `reports/M2-EXT-E3-20261222.md` (`eol=lf`) chấp nhận đúng cặp byte LF/CRLF đã xác thực. Ba tệp CSV dưới `reports/sedqr_dev128_20261225_v1/` giữ nguyên thuộc tính `-text` (CRLF gốc).
4. **Hồ sơ ngoài phạm vi phụ thuộc:** P7 v4 **không** dùng `outputs/ext_20261221_v1/diagnostics_20261222/blocks.json` và **không** phụ thuộc `outputs/ext_20261221_v1/diagnostics_20261222/manifest.json` (tệp lịch sử ghi hash `9f047fa4…` cho bản thảo `REPORT_C.md` chưa commit lúc 22/12 05:18; P7 dùng bản `reports/REPORT_C.md` đã commit `6f9a83ea…`). Simpson trên WN18RR được tái tính độc lập từ `outputs/ext_20261221_v1/diagnostics_20261222/WN18RR.npy` và `outputs/ext_20261221_v1/e1`.

```powershell
# Tiền kiểm nhanh Git (chỉ đọc)
git rev-parse --show-toplevel
git cat-file -e 009bfa820ba33e6ae637f74aa552e65ae0bb5579^{commit}
git status --short
```

## 0:00–0:45 · Bắt đầu kiểm tra

Ở thư mục gốc dự án, chạy trình kiểm chứng chỉ đọc (thời gian thực thi khoảng 25–35 giây do đọc trực tiếp Parquet W8 và tái tính TWFE kèm 9.999 lượt Wild Cluster Bootstrap). Trong lúc lệnh chạy, giải thích bằng slide 2 vì sao học lại trên cùng một đồ thị vẫn có thể làm vector dịch chuyển.

```powershell
# Phương án chuẩn trên máy dự án (Ubuntu WSL Python 3.11 + PyArrow + PyMuPDF)
wsl.exe -e env PYTHONUTF8=1 OPENBLAS_NUM_THREADS=1 /home/ducan/.venv-evolving-kg/bin/python -B scripts/verify_p7_consistency.py
if ($LASTEXITCODE -ne 0) { throw 'Dừng demo kiểm chứng và ghi lại lỗi đầu tiên.' }
```

```powershell
# Phương án Windows PowerShell gốc (khi chính sách hệ thống cho phép nạp pyarrow._parquet)
$env:PYTHONUTF8 = '1'
$env:OPENBLAS_NUM_THREADS = '1'
& .\.venv\Scripts\python.exe -B scripts/verify_p7_consistency.py
if ($LASTEXITCODE -ne 0) { throw 'Dừng demo kiểm chứng và ghi lại lỗi đầu tiên.' }
```

Kết quả mong đợi

```text
PASS | 23 tables (103 data rows) | 17 slides (11 tbl, 5 charts, 5 xlsx, 17 notes) | 16 PDF pages (Ethiopic=0) | 45 QA | P7 8 hashes | P6 18/18 | W7/W8 6/6 | 45 sources
```

Tám mã P7 bao gồm bảy tài liệu và chính trình kiểm. Manifest lưu các mã và không tự băm. Lệnh dựng lại bảng trong bộ nhớ từ kết quả có sẵn. Nếu thiếu tệp hoặc sai mã, dừng phần xác minh. Giữ nguyên bằng chứng, không tạo lại manifest để bỏ qua lỗi.

## 0:45–1:35 · Đổi mẫu số, kết luận nào thay đổi?

**Slide 3–5, trang 3–4.** Ở T06, phát hiện 68/248 mục tiêu. Chỉ 24/1.494 nút ngoài đích không chạm bị báo sai. Nếu tính cả những nút ngoài đích có cạnh bị tác động, số này là 284/2.229. Chỉ lần lượt hai cột của cùng một hàng. Ở nhóm bậc ≥3, độ nhạy cao nhưng FPR không chạm vẫn vượt 10% ở cả hai chuyển tiếp. G3 FAIL.

Mở bảng E3. Khi chỉ học lại, Q95 báo khoảng 5% trên cả ba đồ thị. Khi RELATION tăng trưởng, tỷ lệ vượt 15% ở cả hai cách chọn. Phân biệt báo động trong tăng trưởng với báo sai trên nút không chạm.

## 1:35–2:50 · Đối chiếu H1 và thử bác bỏ diễn giải

**Slide 6–9, trang 5–6.** Đọc trực tiếp kết quả chính W8.

```powershell
$w8 = Get-Content -Raw -Encoding UTF8 outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json | ConvertFrom-Json
$w8.m4_summary.H1_primary_sed_plus | Format-List n_obs,n_queries,n_clusters,beta,p_wcb
```

Chỉ 56.462 dòng, 16.153 truy vấn và 9 cụm. SED⁺ có p = 0,6599. Chuyển sang r trong bảng độ nhạy đã khóa, hệ số −0,43692 với p = 0,0064. Mở trang 6 và nhấn mạnh mốc **hậu nghiệm**. Giả trôi có dấu cũng cho hệ số âm −0,51386 với p danh nghĩa 0,0065. Tương quan sau khử hiệu ứng cố định là 0,7950. Dấu âm giữ qua 9/9 lần bỏ một chuyển tiếp, nhưng chưa thể quy liên hệ này cho riêng trôi thời gian. Phụ lục A và B ghi đủ các lượt.

## 2:50–3:35 · Đối chiếu quy tắc trên Dev

**Slide 10–11, trang 7–8.** Trích ba dòng gộp của QR-M3 từ nghiên cứu 128 khối.

```powershell
Import-Csv reports/sedqr_dev128_20261225_v1/estimates.csv |
    Where-Object { $_.snapshot -eq 'pooled' -and $_.group -eq 'all' -and $_.method -eq 'M3' } |
    Format-Table arm,tpr_rate,fpr_rate
```

Các tỷ lệ trong CSV nằm trên thang 0–1. QR-M3 đạt TPR 98,96% khi nối lại cạnh và 71,81% khi hoán đổi nhẹ. Tăng trưởng đơn thuần có tỷ lệ báo 0,04% và không có mục tiêu để tính TPR. Đây là kết quả thăm dò trên Dev. Giữ nguyên kết luận G3 của W8.

## 3:35–4:30 · Vì sao thứ hạng thay đổi?

**Slide 12–14, trang 9–10.** Trên 8.898 dòng đã biết, khi mở tập ứng viên, RR của A giữ nguyên toàn bộ. RR của B giảm ở 8.238 dòng và giữ nguyên ở 660 dòng. Mở bảng bốn hàng để tách ảnh hưởng của ứng viên mới khỏi việc có thêm truy vấn ngoài T1.

Với H3a, C tăng RR trung bình 0,07581 so với B. Cộng điểm đường đi giúp xếp lại ứng viên trên KG tích lũy. Cả 65.844 đường hỗ trợ vẫn tồn tại. Phép thử chưa cho biết điều gì xảy ra khi đường bị mất. Nếu được hỏi về thứ tự quan hệ, trình bày giới hạn của tổng vector và phần thưởng PCRA theo [hỏi đáp](QA_P7.md).

## 4:30–5:00 · Kết thúc

**Slide 15–17, trang 11–13.** G2 hoàn thành 54/54 theo chế độ mô tả, chưa có chứng nhận khoa học. H1 chính chưa cho thấy liên hệ rõ. Đối chứng có dấu cho thấy vì sao một hệ số ổn định vẫn chưa đủ để xác định nguồn biến thiên. Slide 17 tổng hợp hai đối chiếu mới trên biểu đồ chỉnh sửa được: nền học lại SED⁺ so với Q95 trên E3 (0,24–30,45% so với ~5%) và QR-M0 ghép cặp trên 38.877 lượt nút–khối không chạm của Dev128 (4,25% lên 46,89%, +42,64 đpt, 128/128 khối tăng). Việc khớp mã tệp xác nhận phạm vi kiểm tra tính nhất quán của bộ nộp.

## Danh mục nguồn đầy đủ cho kiểm chứng trực tiếp

Danh mục dưới đây khớp chính xác với hai tập chuẩn `CANONICAL_GIT_SOURCES` (39) và `CANONICAL_LOCAL_ONLY_ARTIFACTS` (28) trong `scripts/verify_p7_consistency.py` cùng 128 NPZ gián tiếp của Dev128. (Lưu ý: hai tệp `reports/p6/submission_manifest.json` và `reports/W8-LOCKED-S418-20261225.md` là mốc truy nguyên gốc của 24 hash lịch sử; 22 hash còn lại nằm trong 67 nguồn trực tiếp dưới đây.)

### 39 nguồn theo dõi trong Git (kiểm tra blob tại `git.commit` = `009bfa820ba33e6ae637f74aa552e65ae0bb5579`)

- `amendments/AMEND-2026-013.yaml`
- `amendments/AMEND-2026-014.yaml`
- `configs/prod_m2_m3_m4_v1.yaml`
- `configs/protocol_v1.yaml`
- `configs/statistics.yaml`
- `data/manifests/sources.lock.json`
- `data/manifests/w7_freeze.yaml`
- `reports/M2-EXT-E3-20261222.md` *(cặp EOL LF/CRLF xác thực)*
- `reports/REPORT_C.md` *(bản commit `6f9a83ea…`)*
- `reports/W8-LOCKED-S418-20261225.md`
- `reports/defense/DEMO.md`
- `reports/defense/QA.md`
- `reports/defense/Scope_C.pptx`
- `reports/figures_c/p35b_20261221/extended_cpu/receipt.json`
- `reports/figures_c/p6/e3_calibration_comparison.png`
- `reports/figures_c/p6/e3_mechanism_decomp.png`
- `reports/figures_c/p6/e3_noise_4graphs.png`
- `reports/p6/demo.py`
- `reports/p6/submission_manifest.json` *(cặp EOL LF/CRLF xác thực)*
- `reports/scope_c/check.py`
- `reports/scope_c/e3_tables.tex`
- `reports/scope_c/scope_c.pdf`
- `reports/scope_c/scope_c.tex`
- `reports/scope_c/sources.json`
- `reports/scope_c/tables.tex`
- `reports/sedqr_dev128_20261225_v1/README.md`
- `reports/sedqr_dev128_20261225_v1/blocks.csv` *(`-text`, CRLF gốc)*
- `reports/sedqr_dev128_20261225_v1/estimates.csv` *(`-text`, CRLF gốc)*
- `reports/sedqr_dev128_20261225_v1/manifest.json` *(ghim SHA-256 của 128 NPZ Dev128 gián tiếp)*
- `reports/sedqr_dev128_20261225_v1/paired.csv` *(`-text`, CRLF gốc)*
- `scripts/build_p6_assets.py`
- `scripts/update_scope_c_slides.py`
- `scripts/verify_p6_consistency.py`
- `src/drift/crossfit.py`
- `src/evaluation/n1_panel.py`
- `src/experiments/prod_m2_m3_m4.py`
- `src/paths/bounded_paths.py`
- `src/statistics/two_way_fixed_effects.py`
- `tests/test_scope_c_check_refs.py`

### 28 artifact nghiên cứu cục bộ (không đẩy thô lên GitHub, kiểm tra trực tiếp trên đĩa)

- `outputs/b1_dev_screen_20261215_v1/manifest.json`
- `outputs/ext_20261221_v1/analysis_e3/rows.json`
- `outputs/ext_20261221_v1/analysis_e3/summary.json`
- `outputs/ext_20261221_v1/e3_status.json`
- `outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/ADJUDICATION.csv`
- `outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/PROVENANCE_ADDENDUM.json`
- `outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/REGISTER_54.csv`
- `outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/m1_s418_descriptive_g2_cert.json`
- `outputs/m1_s418_production_20261214/canonical/T01/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T02/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T03/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T04/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T05/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T06/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T07/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T08/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T09/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/canonical/T10/snapshot_edges.parquet`
- `outputs/m1_s418_production_20261214/parity_report.json`
- `outputs/m2_b51_a1_screening_20261213/manifest.json`
- `outputs/role48_dev_20261220_gpu_fresh_v1/manifest.json`
- `outputs/sedqr_dev128_20261225_v1/manifest.json`
- `outputs/w8_locked_s418_20261225/m2_entity_drift.parquet`
- `outputs/w8_locked_s418_20261225/m4_qa_panel.parquet`
- `outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json`
- `outputs/w8_locked_s418_20261225/w8_access_log.jsonl`
- `outputs/w8_locked_s418_20261225_audit/SHA256SUMS`
- `runs/p3_full168_r3_audit_20261225/audit.log`

### 128 tệp NPZ gián tiếp (Dev128, Bảng 9b)

- Thư mục: `outputs/sedqr_dev128_20261225_v1_scores/*.npz` (128 tệp khối, không đẩy thô lên GitHub).
- Manifest ghim hash: `reports/sedqr_dev128_20261225_v1/manifest.json` (khóa `artifacts.hashes`, 128 mục có tiền tố `outputs/sedqr_dev128_20261225_v1_scores/` và hậu tố `.npz`).
- Mục đích: trình kiểm đọc từng tệp, xác minh SHA-256 theo manifest đã ghim, rồi tái tính Bảng 9b (`DevPaired`, `masks[6] == 0`, 38.877 lượt nút–khối, 128/128 khối tăng).

## Phạm vi gói ZIP nộp P7

- **Bên trong gói ZIP P7 v4** (chỉ 10 tệp nộp/kiểm thử): 8 tệp trong `reports/p7/` (`REPORT_P7.md`, `report_p7.tex`, `p7_tables.tex`, `report_p7.pdf`, `Defense_P7.pptx`, `QA_P7.md`, `DEMO_P7.md`, `submission_manifest.json`), `scripts/verify_p7_consistency.py` và `tests/test_verify_p7_consistency.py`.
- **Không đóng gói vào ZIP P7:** 28 artifact cục bộ dưới `outputs/` và `runs/`, 128 tệp NPZ Dev128, dữ liệu thô/trung gian, `data/locked_test/`, bộ P6 lịch sử, và các gói ZIP v1–v3 cũ (được bảo toàn nguyên trạng).
- Vì thế, **chỉ giải nén ZIP** chỉ đủ để đọc báo cáo, xem slide và đối chiếu 8 mã P7; muốn chạy lại `verify_p7_consistency.py` hoặc `pytest` đầy đủ cần đặt trong kho dự án có đủ lịch sử Git (`git.commit`), 28 artifact cục bộ và 128 NPZ Dev128 nêu trên.

### Khi hội đồng cần kiểm tra sâu

Để in 23 bảng dưới dạng JSON, dùng thêm `--tables-json` sau tên trình kiểm. Chế độ này chỉ xuất bảng ra màn hình. Dùng lệnh mặc định ở đầu để kiểm tra trọn gói. Nguồn soạn thảo gồm [Markdown](REPORT_P7.md), [XeLaTeX](report_p7.tex) và [bảng tự sinh](p7_tables.tex). Nếu cần biên dịch thử, sao chép hai tệp TeX sang thư mục tạm và chạy XeLaTeX hai lượt trên `report_p7.tex` ở đó. Giữ nguyên PDF đã nộp.
