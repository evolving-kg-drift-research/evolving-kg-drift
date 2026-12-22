# Hướng dẫn demo chỉ đọc Scope C (Bản P6 · có E3)

Demo chạy hoàn toàn **chỉ đọc** bằng thư viện chuẩn Python 3.10+, **không** huấn luyện lại, **không** mở `T07` hay `data/locked_test/`, và **không** tạo hoặc sửa tệp tham chiếu.

## 1. Kiểm tra hồi quy P5-01 (`reports/scope_c/check.py`)

```powershell
python -B reports/scope_c/check.py
.venv\Scripts\python.exe -m pytest tests/test_scope_c_check_refs.py -q
```

Mặc định `check.py` từ chối chạy với lỗi `FileNotFoundError` nếu thiếu `tables.tex` hoặc `sources.json` (chỉ tạo khi truyền tường minh `--write-references`).

## 2. Demo tổng hợp chỉ đọc (nội bộ A1/B1 + đối chứng ngoài E3)

```powershell
python -I -B reports/p6/demo.py --self-test
```

Lệnh kiểm tra:
- 30 tệp đầu vào P4 và bảng tham chiếu đã ghim SHA-256.
- 387 tệp của B1 Dev nội bộ, tái tính khối A1/B1 và 36 ô hiệu chuẩn.
- Hash `D6-D10.md` không thay đổi.
- **242/242 SHA-256** trong `outputs/ext_20261221_v1/analysis_e3/manifest.json`.
- **960 dòng replay** và **57 quyết định chính** của E3 (WN18RR: 16/0/3, FACT: 19/0/0, RELATION: 13/4/2).
- Hai phép tự kiểm (`--self-test`) sửa dữ liệu trong bộ nhớ và xác nhận bộ kiểm tra từ chối đúng khóa.

## 3. Kiểm tra chéo tính nhất quán số liệu P6 và manifest bàn giao

```powershell
python -B scripts/verify_p6_consistency.py
```

Kiểm tra số liệu khớp nhau giữa `REPORT_C.md`, `scope_c.tex`, `e3_tables.tex`, `QA.md`, artifact JSON của E3, D6–D10, và xuất `reports/p6/submission_manifest.json` (SHA-256 các tệp bàn giao).

## 4. Lưu ý trình bày với hội đồng

- Trạng thái G2: `SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION` (chờ 54 đơn vị chấm kép).
- Trạng thái G3: **chưa được chứng nhận**.
- Mọi chẩn đoán hậu nghiệm (RELATION `δ` vs `Q95`, Gram quan hệ, WN18RR Simpson `d = u` / `d > u`) phải nêu rõ là **phân tích hậu nghiệm, không suy luận nhân quả**.
