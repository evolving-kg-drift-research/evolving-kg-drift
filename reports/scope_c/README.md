# Báo cáo Scope C ngày 20/12/2026

## Dựng PDF

Giải nén và mở thư mục chứa scope_c.tex. Chạy hai lượt XeLaTeX để hoàn tất trích dẫn và dấu trang.

```sh
xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error scope_c.tex
xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error scope_c.tex
```

Bản gốc dùng MiKTeX XeLaTeX, Cambria và Arial. Nếu thiếu phông, mã sử dụng TeX Gyre Termes và TeX Gyre Heros. Cần kiểm tra lại ngắt trang khi thay phông. Trong kho mã, hình nằm ở reports/figures_c/p3. Gói ZIP có bản sao trong figures. Thư mục này không chứa văn bản báo gốc hay nhãn cá nhân.

## Đối chiếu trong kho mã

Chạy `python -B reports/scope_c/check.py` từ gốc kho. Chỉ cần thư viện chuẩn Python. Cần có outputs cục bộ đúng phiên bản. Không chạy bộ đối chiếu trên ZIP độc lập. Tệp sources.json ghi SHA-256 của 30 đầu vào được dùng hoặc kiểm tra. Chương trình dừng nếu bảng hoặc danh sách hash hiện hành không khớp, không sửa các phiên bản đã có.

- Bảng 1 dùng số mốc và số cạnh từ snapshot_manifest.yaml của Dev, số nút theo bậc từ P2.
- Bảng 2 dùng điểm T10 Pool A và ước lượng từ tổng có trọng số, không dùng B-only trong mẫu chính.
- Bảng 3 đối chiếu trung bình và chênh lệch A1 theo khối với P3.
- Bảng 4 đối chiếu tử số, mẫu số, tỷ lệ, CI và quyết định B1 với P2 và P3.
- Bảng 5 tính từ 576 dòng theo khối của P2. Đọc cùng reports/M2-P2-B1-20261220.md.
- Hình 1 đến 3 lấy từ bộ P3. Chi tiết các phép tính trong scripts/report_c_p3.py.

Các số liệu G2 phản ánh owner_v1. Khi có kết quả phân xử, cần lập phiên bản mới kèm dấu vết thay đổi, giữ nguyên bản báo cáo này. Chưa cấp chứng nhận G2 hay G3.
