# Bộ Công cụ Nghiệm thu Tái lập R2–R3 (`r3_reproducibility_toolkit`)

Phiên bản: **`1.0.0`** · Vị trí: `research_notes/M2-EXT-P3/r3_reproducibility_toolkit/`

Bộ công cụ độc lập, **chỉ đọc hoàn toàn** với các thư mục kết quả R1/R2/R3/`runs/`, **không ghi đè** kết quả cũ, **không cần GPU** và **không gộp R2 với R3 thành mẫu độc lập**. Phục vụ nghiệm thu nhanh ngay sau khi R3 (`p3_full168_r3`) hoàn tất 4 block.

## 1. Cấu trúc tệp

| Tệp | Chức năng |
|---|---|
| `toolkit_common.py` | Hằng số pin khóa (`898a399`, `ca3308a2`, `1ae5f4bf`), danh sách metadata biến động vs số học, guard cấm ghi vào `runs/`/R1/R2/R3/`locked_test`, xuất JSON/CSV độc quyền |
| `verify_r2_r3.py` | **Chế độ kiểm chứng** (tách khỏi tạo báo cáo): kiểm 168 ID, receipt/NPZ/commit/batch/native/leakage, phân đoạn `metrics.jsonl` theo `epoch == 1`, đối chiếu bitwise R2–R3 ghép theo `model_id`, xuất JSON + CSV (`PASS`/`FAIL`/`INCOMPLETE`/`NOT_VERIFIED`) |
| `post_analysis.py` | **Chế độ hậu phân tích khoa học**: tách Procrustes v1/v2, H1, phân tầng `0–2`/`3–5`/`6+`, Simpson Kitagawa, chuyển tầng `d>u→d=u`, H3–H5 (`M`/`V`/`Gamma_int`, không gọi là variance share), `FACT_822` & `6+/one` độc lập, tách `Delta_r` L2 vs `1 − cos`, so sánh R3−R2 không gộp |
| `visualize.py` | **Chế độ trực quan hóa** (matplotlib Agg, Okabe-Ito): sinh 6 biểu đồ PNG + `failed_models_table.csv` (tự đóng dấu `PENDING` khi thiếu R3) |
| `report_builder.py` | **Chế độ kết xuất báo cáo** (tách khỏi verifier): đổ kết quả JSON đã kiểm chứng vào mẫu báo cáo UTF-8, giữ nguyên `PENDING` nếu thiếu R3 |
| `R3_REPRODUCIBILITY_REPORT_TEMPLATE.md` | Mẫu báo cáo tái lập 8 mục chuẩn |
| `PROTOCOL_VERIFICATION_MATRIX.md` / `protocol_matrix.json` | Ma trận đối chiếu từng yêu cầu của protocol `r3`/`r2` với check ID và test |
| `INDEPENDENT_REVIEWER_REPORT_R2.md` | Báo cáo phản biện khoa học độc lập cho R2 (so chiếu v1/v2/v3, CI/p, H1–H5, Simpson, FACT, câu chữ *Results & Discussion*) |
| `G2_EVIDENCE_AUDIT.md` | Rà soát bằng chứng G2 (54 đơn vị chấm kép, đồng thuận, phân xử, phụ lục ngưỡng) |
| `fixtures/generate_fixtures.py` & `test_toolkit.py` | Bộ fixture tổng hợp nhỏ (168 model giả, shape `(2,64)`, `epochs=4`) và test hồi quy stdlib `unittest` |
| `config.example.json` | Mẫu cấu hình đường dẫn & pin |
| `TOOLKIT_VERSION.json` / `MANIFEST.json` | Phiên bản toolkit & SHA-256 toàn bộ tệp |

## 2. Quy trình chạy sau khi R3 hoàn tất

> **Quan trọng:** Chạy từ **PowerShell độc lập ngoài sandbox** (để đọc trực tiếp `C:\Users\ducan\evolving-kg-drift-runs\`) sau khi đã xác nhận không còn tiến trình `torch_pilot.py` đang chạy.

Đặt biến thư mục (tạo thư mục đầu ra mới chưa tồn tại để tránh bị guard chống ghi đè chặn):

```powershell
$TK   = "research_notes\M2-EXT-P3\r3_reproducibility_toolkit"
$CFG  = "$TK\config.example.json"
$STAMP = Get-Date -Format "yyyyMMdd_HHmmss"
```

### Bước 0 — Kiểm tra cấu hình (`--dry-run`, không đọc checkpoint, không ghi tệp)
```powershell
python -B "$TK\verify_r2_r3.py" --config "$CFG" --dry-run --out-dir "$TK\outputs\verify_$STAMP"
python -B "$TK\post_analysis.py" --config "$CFG" --dry-run --out-dir "$TK\outputs\analysis_$STAMP"
```

### Bước 1 — Kiểm chứng toàn vẹn & đối chiếu bitwise R2–R3
```powershell
python -B -X utf8 "$TK\verify_r2_r3.py" --config "$CFG" --out-dir "$TK\outputs\verify_$STAMP"
```
Mã thoát: `0 = PASS`, `1 = FAIL`, `2 = INCOMPLETE`, `3 = NOT_VERIFIED`.
Đầu ra:
- `verification_report.json`
- `verification_checks.csv`
- `pairwise_model_diff.csv`
- `failed_or_unverified_models.csv`

*(Thêm `--strict-all-checks` nếu muốn cả `raw_rng_state_snapshot` — vốn không được schema `p3_phase2_v1` lưu — chặn `PASS` tổng thể. Thêm `--mode single --run-dir ... --label R3` để kiểm riêng một lượt.)*

### Bước 2 — Hậu phân tích khoa học (chỉ chạy sau khi Bước 1 đủ 168/168 hợp lệ)
```powershell
$env:PYTHONPATH = ".cache\p2-deps"
python -B -X utf8 "$TK\post_analysis.py" --config "$CFG" --mode compare --out-dir "$TK\outputs\analysis_$STAMP"
Remove-Item Env:PYTHONPATH
```
*(Bắt buộc `PYTHONPATH=.cache/p2-deps` để nạp `pyarrow 26.0.1` cho `graphs_p3.py` dựng lại đúng `WN18RR_7320` và `FACT_822`.)*

### Bước 3 — Trực quan hóa 6 biểu đồ
```powershell
python -B -X utf8 "$TK\visualize.py" `
  --verify-json "$TK\outputs\verify_$STAMP\verification_report.json" `
  --analysis-json "$TK\outputs\analysis_$STAMP\post_analysis_summary.json" `
  --r2-h3-csv "$TK\outputs\analysis_$STAMP\R2_h3_h5_summary.csv" `
  --r3-h3-csv "$TK\outputs\analysis_$STAMP\R3_h3_h5_summary.csv" `
  --out-dir "$TK\outputs\figures_$STAMP"
```
*(Nếu muốn vẽ `fig01_training_loss_r2_r3.png` với đường loss thật, truyền thêm `--r2-losses-npz` và `--r3-losses-npz` chứa dict `{model_id: loss_history}` trích riêng từ các NPZ.)*

### Bước 4 — Kết xuất báo cáo tái lập Markdown (UTF-8, độc quyền)
```powershell
python -B -X utf8 "$TK\report_builder.py" `
  --verify-json "$TK\outputs\verify_$STAMP\verification_report.json" `
  --analysis-json "$TK\outputs\analysis_$STAMP\post_analysis_summary.json" `
  --out "$TK\outputs\R3_REPRODUCIBILITY_REPORT_$STAMP.md"
```

## 3. Chạy lại bộ kiểm thử fixture tổng hợp (nhẹ, không cần GPU/R3)
```powershell
python -B -X utf8 "$TK\test_toolkit.py"
```

## 4. Lưu ý xử lý ngoại lệ & giới hạn
- Nếu `verify_r2_r3.py` trả `FAIL` hoặc `INCOMPLETE`, **không** tự đặt epsilon bỏ sai khác và **không** xóa hay sửa dữ liệu trong `runs/p3_full168_r3`. Lưu nguyên báo cáo JSON/CSV và đối chiếu với `p3a_*_block3\events.jsonl`, `host.csv`, `linux.jsonl`.
- `raw_rng_state_snapshot` luôn trả `NOT_VERIFIED` do schema `p3_phase2_v1` không lưu byte trạng thái nội bộ RNG.
- Bộ công cụ này **không** thay thế phê duyệt khoa học, **không** gộp R2+R3 thành `n=8` block và **không** tự chứng nhận cổng G2 hay G3.
