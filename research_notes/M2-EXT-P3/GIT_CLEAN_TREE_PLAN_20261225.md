# Kế hoạch Dọn sạch Git Tree (CHƯA stage, CHƯA commit, CHƯA tag)

> Cập nhật `2026-12-25` | Tổng `git status --porcelain`: **`122` mục** (`17` modified + `105` untracked).
> **Phát hiện quan trọng:** Thư mục `reports/figures_c/` nặng **`~5.17 GB`** (gồm các tệp `chunk*.npz` **121,52 MB/tệp** trong `p35b_20261221/raw/`, vượt giới hạn 100 MB của GitHub!), trong khi tệp phi nhị phân (`.png`, `.json`, `.csv`, `.md`, `.html`) chỉ **`36,15 MB`**! `outputs/` đã được ignore sẵn (`.gitignore:40:/outputs/`).

---

## 1. Bổ sung `.gitignore` đề xuất (bắt buộc làm TRƯỚC khi stage `reports/`)

```gitignore
# Local python dependency cache (never commit)
.cache/

# Heavy raw binary experiment dumps inside reports/figures_c/ (>5 GB, >100 MB/file)
reports/figures_c/**/raw/
reports/figures_c/**/*.npz
reports/figures_c/**/*.npy
reports/figures_c/**/*.pt
reports/figures_c/**/*.parquet
```

*(Trước khi áp dụng: sao lưu bản nén/băm SHA-256 các thư mục `raw/` ra ổ lưu trữ ngoài nếu cần giữ lâu dài — không xóa qua junction `runs/`.)*

---

## 2. Phân lô commit sạch (122 mục)

| Lô | Commit message đề xuất | Số mục | Nội dung | Kiểm chứng / Rủi ro |
|---|---|---:|---|---|
| **0** | `chore(gitignore): exclude .cache and heavy figure raw binaries` | 1 | `.gitignore` | Ngăn nổ repo **5,17 GB** và lỗi 100 MB. |
| **1** | `chore(governance): record approved AMEND-009..012, decisions 107-111, and S410-DEV-03 bin attr` | 15 | `decisions/decision_log.jsonl`, `amendments/AMEND-2026-009..012.yaml`, `.gitattributes`, 9 tệp `.bin` trong `docs/audit/S410-DEV-03/arm1_r2_seed20261129_8d5778a0/raw_responses/` | **Đã kiểm:** `0 mismatch` SHA-256 trên toàn bộ `.bin`; dòng 107–111 đều `APPROVED`; `AMEND-009..012` đều `APPROVED`. KHÔNG discard `.bin`. |
| **2** | `feat(w8): add canonical_s418 adapter, S412 double-hash pin, descriptive G2 certifier, and strict W7/W8 guards` | 6 | `src/kg_pipeline/canonical_m1_adapter.py`, `scripts/certify_m1_s418_descriptive_g2.py`, `src/experiments/prod_m2_m3_m4.py`, `scripts/run_w8_locked.py`, `scripts/build_w7_freeze_manifest.py`, `tests/test_canonical_s418_cert_and_w8.py` | **Đã kiểm:** `ruff check` 0 lỗi, `11/11` unit test OK, `REAL_S418_OK 10 22 27409`, `REAL_S412_OK 10783 rows`. |
| **3** | *(GIỮ CHƯA COMMIT tới khi ký)* `chore(amend): approve AMEND-2026-013` | 1 | `amendments/AMEND-2026-013.yaml` | Hiện **`DRAFT_PENDING_OWNER_APPROVAL`**. Chỉ stage & commit sau khi bạn ký duyệt và ghi thêm dòng vào `decisions/decision_log.jsonl`. |
| **4** | `chore(reports): add Scope C and P3 HTML report scripts` | 2 | `scripts/build_report_c_html.py`, `scripts/report_c_p3.py` | Nên chạy `ruff check` nhanh trước khi commit. |
| **5** | `docs(scope-c-r3): add R3 guides, audit logs, research notes, toolkit, and non-binary report figures` | 97 (sau khi lọc binary) | `HANDOFF.md`, `PROJECT_STATUS.md`, `R3_*.md`, `docs/M2_EXTERNAL_BENCHMARK_PLAN.md`, `docs/audit/{G2-R2-20261218,M2-B20-21-20261220,M2-P2-20261220,M2-P5-20261220}/`, `research_notes/` (<10 MB), `reports/` (**chỉ file phi nhị phân**, `Scope_C_P5.zip` = `1.0 MB`, `scope_c_latex.zip` = `0.48 MB`) | Kiểm lại `git diff --cached --stat` không lọt file nào `> 5 MB` (và không lọt `AB_PRIVATE.csv` hay thông tin riêng tư ngoài phạm vi mong muốn). |
| **Loại trừ** | *(KHÔNG commit)* | 1 | `.cache/` + `reports/figures_c/**/*.npz` (`~5.13 GB`) | Giữ ngoài git. |

Tổng kiểm soát trước khi lọc binary: `15 + 6 + 1 + 2 + 97 + 1 = 122`.

---

## 3. Lệnh staging xem trước (**chỉ chạy khi bạn phê duyệt commit**)

```powershell
# Lô 1 — Governance
git add .gitattributes decisions/decision_log.jsonl amendments/AMEND-2026-009.yaml amendments/AMEND-2026-010.yaml amendments/AMEND-2026-011.yaml amendments/AMEND-2026-012.yaml docs/audit/S410-DEV-03/
git diff --cached --stat

# Lô 2 — Phase A code & tests
git add src/kg_pipeline/canonical_m1_adapter.py scripts/certify_m1_s418_descriptive_g2.py src/experiments/prod_m2_m3_m4.py scripts/run_w8_locked.py scripts/build_w7_freeze_manifest.py tests/test_canonical_s418_cert_and_w8.py
git diff --cached --stat

# Lô 4 — Report scripts
git add scripts/build_report_c_html.py scripts/report_c_p3.py

# Lô 5 — Chỉ chạy SAU KHI đã thêm .gitignore ở mục 1!
git add HANDOFF.md PROJECT_STATUS.md R3_BENCHMARK_RESULTS.md R3_EXECUTION_GUIDE.md R3_OPTIMIZATION_PLAN.md docs/M2_EXTERNAL_BENCHMARK_PLAN.md docs/audit/G2-R2-20261218/ docs/audit/M2-B20-21-20261220/ docs/audit/M2-P2-20261220/ docs/audit/M2-P5-20261220/ research_notes/ reports/
# Kiểm tra kích thước mọi tệp đã stage (phải rỗng nếu không có tệp >= 10 MB!)
git ls-files -s | ForEach-Object { $p = ($_ -split "`t")[1]; if ((Test-Path $p) -and (Get-Item $p).Length -ge 10MB) { "$((Get-Item $p).Length/1MB) MB  $p" } }
```

*(Tệp hướng dẫn này chỉ lập kế hoạch; không chạy `git add`, `git commit`, `git tag`, hay `git push`.)*
