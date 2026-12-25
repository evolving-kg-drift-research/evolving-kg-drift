# Execution Runbook — R3, G2-R2 Closure, WSL2 Benchmark & Conditional W8 (25–26/12/2026)

> Mốc thời gian cứng: **Fallback `2026-12-26T12:00:00+07:00`** (nếu G2-R2 chưa đủ 54/54 `OPEN == 0` hoặc benchmark trượt ngưỡng GO/NO-GO thì **giữ W8 `BLOCKED`**, nộp **Scope C + R2–R3** trung thực).
> **Cấm** chạy GPU/WSL/benchmark/dry-run/W8 khi tiến trình `runs/p3_full168_r3/` còn đang chạy.

---

## Pha 0 — Xác nhận R3 đã kết thúc hoàn toàn (PowerShell ngoài sandbox)

```powershell
# Đảm bảo không còn tiến trình huấn luyện R3 chạy nền
Get-Process python* -ErrorAction SilentlyContinue | Select-Object Id, ProcessName, CPU, WorkingSet64
Get-Content "runs\p3_full168_r3\report.json"
```
Chỉ chuyển sang Pha 1 khi `report.json` xác nhận hoàn tất `168/168` (hoặc trạng thái cuối rõ ràng để verifier kiểm chứng).

---

## Pha 1 — Chạy bộ nghiệm thu tái lập R2–R3 (PowerShell ngoài sandbox)

```powershell
$TK    = "research_notes\M2-EXT-P3\r3_reproducibility_toolkit"
$CFG   = "$TK\config.example.json"
$STAMP = Get-Date -Format "yyyyMMdd_HHmmss"

# Bước 0: dry-run (không đọc checkpoint, không ghi đè)
python -B "$TK\verify_r2_r3.py" --config "$CFG" --dry-run --out-dir "$TK\outputs\verify_$STAMP"
python -B "$TK\post_analysis.py" --config "$CFG" --dry-run --out-dir "$TK\outputs\analysis_$STAMP"

# Bước 1: kiểm chứng toàn vẹn & đối chiếu bitwise (0=PASS, 1=FAIL, 2=INCOMPLETE, 3=NOT_VERIFIED)
python -B -X utf8 "$TK\verify_r2_r3.py" --config "$CFG" --out-dir "$TK\outputs\verify_$STAMP"

# Bước 2: hậu phân tích khoa học (chỉ chạy nếu Bước 1 đạt 168/168 hợp lệ)
$env:PYTHONPATH = ".cache\p2-deps"
python -B -X utf8 "$TK\post_analysis.py" --config "$CFG" --mode compare --out-dir "$TK\outputs\analysis_$STAMP"
Remove-Item Env:PYTHONPATH

# Bước 3: 6 biểu đồ PNG + bảng lỗi
python -B -X utf8 "$TK\visualize.py" `
  --verify-json "$TK\outputs\verify_$STAMP\verification_report.json" `
  --analysis-json "$TK\outputs\analysis_$STAMP\post_analysis_summary.json" `
  --r2-h3-csv "$TK\outputs\analysis_$STAMP\R2_h3_h5_summary.csv" `
  --r3-h3-csv "$TK\outputs\analysis_$STAMP\R3_h3_h5_summary.csv" `
  --out-dir "$TK\outputs\figures_$STAMP"

# Bước 4: kết xuất báo cáo Markdown UTF-8 (không ghi đè)
python -B -X utf8 "$TK\report_builder.py" `
  --verify-json "$TK\outputs\verify_$STAMP\verification_report.json" `
  --analysis-json "$TK\outputs\analysis_$STAMP\post_analysis_summary.json" `
  --out "$TK\outputs\R3_REPRODUCIBILITY_REPORT_$STAMP.md"
```

---

## Pha 2 — Đóng gói G2-R2 khi nhận đủ file trả về (chạy song song được, nhẹ CPU)

Đầu vào cần có (không tự bịa bất kỳ trường nào):
- `01_PHIEU_DIEN_PHAN_XU.csv` đã điền đủ 88 dòng (`DECIDED` / giữ `OPEN` nếu chưa đủ căn cứ).
- `03_F_AFTER_LOCK.csv` đã điền đủ 4 mã `05_F_007, 05_F_008, 05_F_017, 05_F_020`.
- Thông tin thật từ người chấm thứ 2: `rater_id`, `blind_independence_confirmed` (`true`/`false`), múi giờ, giờ giao/nhận từng gói.

```powershell
$WP     = "outputs\g2_annotation\G2-R2-20261218_adjudication_workpack_v1_20261225"
$MERGED = "outputs\g2_annotation\G2-R2-20261218_closed_v1_$(Get-Date -Format 'yyyyMMdd_HHmmss')"

python -B -X utf8 "$WP\merge_adjudication_return.py" `
  --returned-csv "<DUONG_DAN>\01_PHIEU_DIEN_PHAN_XU.csv" `
  --f-after-lock-csv "<DUONG_DAN>\03_F_AFTER_LOCK.csv" `
  --rater-id "<RATER_ID>" `
  --blind-independence-confirmed true `
  --timezone "+07:00" `
  --reviewer "<TEN_DIEU_PHOI>" `
  --reviewed-at "<ISO_WITH_TZ>" `
  --ab-sent-at "<ISO_WITH_TZ>" `
  --ab-received-at "<ISO_WITH_TZ>" `
  --cdef-sent-at "<ISO_WITH_TZ>" `
  --cdef-received-at "<ISO_WITH_TZ>" `
  --f-sent-at "<ISO_WITH_TZ>" `
  --f-received-at "<ISO_WITH_TZ>" `
  --out-dir "$MERGED"
```
Mã thoát: `0 = sẵn sàng cho certify_m1_s418_descriptive_g2.py` (`OPEN == 0`, F khớp 4/4, `blind_independence_confirmed=true`); `2 = chưa đủ điều kiện`.

---

## Pha 3 — Kiểm thử thật & Benchmark `1 snapshot × 1 epoch` trong WSL2 (**CHỈ SAU KHI R3 XONG**)

> Vì `.venv` trên Windows bị Application Control chặn DLL `pyarrow._compute`/`_parquet`, toàn bộ `pytest`, `verify_w7.py`, `freeze_protocol.py` và W8 chạy trong **WSL2**.

```bash
cd "/mnt/d/User/HUCE/HK1_2627/3. MLOps+/Code/evolving-kg-drift"

# 1. Chạy pytest thật với pandas thật (kiểm hồi quy các file Phase A)
pytest -q tests/test_canonical_s418_cert_and_w8.py tests/scientific/test_prod_m2_m3_m4.py tests/kg_pipeline/test_gate_cert_and_latex_export.py

# 2. Benchmark thuần Python: 1 snapshot (T10, 4.978 cạnh) x 1 epoch, seed 13
python3 -B -c "
import time
from pathlib import Path
from src.kg_pipeline.canonical_m1_adapter import load_canonical_s418_snapshots
from src.experiments.prod_m2_m3_m4 import train_transe_snapshot
ds = load_canonical_s418_snapshots(Path('outputs/m1_s418_production_20261214'), verify_hashes=True)['T10']
t0 = time.monotonic()
train_transe_snapshot(ds, seed=13, dimension=64, lr=0.01, margin=2.0, epochs=1)
dt = time.monotonic() - t0
# T10 = 4978 edges; main 30 models = 27409*3*400 = 32,890,800 triple-updates;
# positive_control (T05->T06 + T09->T10, sequential!) = (3000+4978)*3*400 = 9,573,600 updates
main_sec_1core = dt * (32_890_800 / 4978)
pos_sec_1core  = dt * (9_573_600 / 4978)
# Conservative parallel projection assuming 4-6 effective workers on main + 1 worker on positive_control + 0.5h M4/WCB overhead
proj_h_4w = (main_sec_1core / 4.0 + pos_sec_1core) / 3600.0 + 0.5
proj_h_6w = (main_sec_1core / 6.0 + pos_sec_1core) / 3600.0 + 0.5
print(f'T10_1ep={dt:.3f}s  main_1core={main_sec_1core/3600:.2f}h  pos_seq={pos_sec_1core/3600:.2f}h  proj_4w={proj_h_4w:.2f}h  proj_6w={proj_h_6w:.2f}h')
"
```

**Cổng GO/NO-GO (bắt buộc):**
- Chỉ mở W8 khi thỏa **đồng thời**:
  1. R3 hoàn tất và đã chạy Pha 1.
  2. G2-R2 đủ `54/54`, `OPEN == 0` trước `2026-12-26T12:00:00+07:00`.
  3. `projected_w8_hours <= remaining_hours_to_deadline - 2.0` (chừa tối thiểu **2,0 giờ** cho kiểm chứng + hoàn thiện báo cáo).

---

## Pha 4 — Giai đoạn B/C có điều kiện (CHỈ khi đủ cả 3 cổng cứng Pha 3)

1. Chủ dự án ký duyệt `amendments/AMEND-2026-013.yaml` (`status: APPROVED`, `approved_by`, ghi dòng mới vào `decisions/decision_log.jsonl`).
2. Dọn sạch git tree theo [GIT_CLEAN_TREE_PLAN_20261225.md](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/research_notes/M2-EXT-P3/GIT_CLEAN_TREE_PLAN_20261225.md) (KHÔNG commit `.cache/` hay `reports/figures_c/**/raw/`).
3. Trong WSL2: cấp chứng chỉ G2 mô tả:
   ```bash
   python3 -B scripts/certify_m1_s418_descriptive_g2.py \
     --m1-dir outputs/m1_s418_production_20261214 \
     --g1-cert outputs/m1_certifications/m1_s418_production_20261214/02d9e00f2d73f8f05e4dbdfd37bdd0d291a315887f477a2272898280cc565f41/G1/g1_prod_v1/certificate.json \
     --register-csv "$MERGED/REGISTER_54.csv" \
     --adjudication-csv "$MERGED/ADJUDICATION.csv" \
     --r2-submission-manifest "$MERGED/r2_submission_manifest.json" \
     --locked-register-template outputs/g2_annotation/G2-R2-20261218/REGISTER_54.csv \
     --out-json "$MERGED/m1_s418_descriptive_g2_cert.json"
   ```
   *(Phải trả `CERT_S418_STATUS=PASS_WITH_DESCRIPTIVE_G2 scientific_certified=False blockers=0`.)*
4. Resolve 14 placeholder `TO_BE_FROZEN_*` trong `configs/kge.yaml`, `configs/protocol_v1.yaml`, `configs/statistics.yaml` (đổi `protocol_version` khỏi `draft`; giữ tách bạch `qa_feasibility_panel.candidate_ids_hash = 19cfc18a...` với `m4_primary_panel_rule`).
5. Chạy `build_w7_freeze_manifest.py --m1-layout canonical_s418 --m1-dir outputs/m1_s418_production_20261214 --m2-m4-dir <DRYRUN_DIR> --out-yaml data/manifests/w7_freeze.yaml`.
6. Chạy **`python3 scripts/verify_w7.py`** (KHÔNG có `--ci`!), commit sạch `git_commit` + `dirty_state: false`, gắn tag `v0.1-source-lock` (sau `verify_w1.py`) và `protocol-v1-frozen` (qua `scripts/freeze_protocol.py` trong WSL2).
7. Chạy W8 locked run:
   ```bash
   python3 -B scripts/run_w8_locked.py \
     --m1-dir outputs/m1_s418_production_20261214 \
     --cert-path "$MERGED/m1_s418_descriptive_g2_cert.json" \
     --freeze-manifest data/manifests/w7_freeze.yaml \
     --out-dir outputs/w8_locked_s418_20261225 \
     --m1-layout canonical_s418 \
     --allow-descriptive-g2 \
     --s412-dir outputs/m1_s412_production_20261214 \
     --sensitivity-epochs 400 \
     --workers 6
   ```

---

## Pha 5 — Fallback cứng (`2026-12-26T12:00:00+07:00`)

Nếu bất kỳ cổng nào trong 3 cổng Pha 3 chưa đạt vào `12:00 26/12/2026`:
- **Giữ nguyên W8 `BLOCKED`**, không ký lùi thời điểm, không hạ điều kiện `AMEND-2026-013`.
- Chốt và nộp báo cáo chính trên **Scope C + R2–R3 + M1 Stage 4.18/G1 PASS + trạng thái thật của G2-R2**, công khai đầy đủ các mục chưa hoàn tất (`PENDING` / `BLOCKED`) và giới hạn `B1/E3 CLEAR_FAIL`.
