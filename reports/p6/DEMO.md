# Bảo vệ Scope C, bản P6

Mở [slide](Scope_C.pptx) và [báo cáo](scope_c.pdf). Trước buổi trình bày, kiểm tra [hồ sơ phát hành](manifest.json) và chạy thử từ gốc kho có đủ artifact. Các lệnh trình diễn chỉ dùng thư viện chuẩn Python 3.10 trở lên. Không dùng bản kiểm tra P4 để tạo lại tham chiếu.

## Kịch bản trình bày

1. **Slide 1–5.** Hỏi điều gì xảy ra nếu cùng một đồ thị được học hai lần. Chỉ vào 48 khối của đồ thị tin tức và giới hạn kết luận trong ba mốc Dev.
2. **Slide 6–9.** Giải thích 295 ID tại T01. A1 tính Q95 sau khi lấy trung vị từng ID, B1 dùng 1.770 giá trị phụ thuộc. Phân biệt cờ vượt Q95 và thứ hạng SED⁺. Ở T01 thiên lệch bậc lần A, 36/208 lượt hub có cờ. Cận dưới 10,59% vượt 9%.
3. **Slide 10–12.** WN18RR đảo dấu chênh lệch thấp trừ hub. Bốn ô trượt E3 thuộc RELATION. Hai ô 64/64 thiếu CI hợp lệ. Phân biệt thí nghiệm A1 trên đồ thị ngoài với mô phỏng P3.5b ở cấp khối.
4. **Slide 13.** Chạy lệnh bên dưới. Đọc tổng hợp B1, ba dòng từng đồ thị và hai dòng SELF-TEST. Nếu có lỗi, giữ nguyên các tệp, ghi lại thông báo và dùng [bản ghi trước buổi trình bày](replay.txt) có ghi rõ là kết quả đã lưu.
5. **Slide 14.** Khép lại bằng giới hạn G2, panel và G3. Tham khảo [24 câu phản biện](QA.md).

```powershell
python -I -B reports/p6/demo.py --self-test
```

Bỏ `--self-test` để chỉ đối chiếu kết quả. Lệnh kiểm tra 30 đầu vào đã ghim, bảng P4 đóng băng, 387 tệp B1 và 242 tệp phân tích E3. Tính lại các chỉ số từ khối A1/B1 và từ 960 dòng của hồ sơ tái tính E3. Đối chiếu tỷ lệ, trung bình, CI và quyết định. Mức sai số tuyệt đối 10⁻¹⁰ chỉ dùng khi so sánh số thực đã lưu. So khớp chính xác trạng thái từng ô.

Hai phép thử thay đổi một ước lượng B1 và một trạng thái E3 trong bộ nhớ. Kết quả đúng phải từ chối cả hai. Kiểm tra hồi quy P5-01 dùng bản sao tạm, lần lượt bỏ và làm sai từng tệp tham chiếu. Không xóa tệp trong kho để diễn tập.

```powershell
python -I -B reports/p6/test_references.py
```

## Tái tạo tài liệu

Giải nén gói bàn giao, chuyển tới thư mục chứa `scope_c.tex` cùng `tables.tex` và thư mục `figures`. Dùng XeLaTeX hai lượt. Trong kho, tệp hình dùng đường dẫn tương đối đến P3. Gói không chứa dữ liệu nguồn, nhãn, vector hay checkpoint. Demo đầy đủ cần chạy trong kho.

```powershell
xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error scope_c.tex
xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error scope_c.tex
```

P6 chỉ kiểm chứng trên bằng chứng đã lưu. G2 còn chờ người chấm thứ hai, đo đồng thuận, phân xử và phụ lục ngưỡng. Chưa đánh giá panel và chưa chứng nhận G3.
