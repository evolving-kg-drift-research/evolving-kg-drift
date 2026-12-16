# B1 · Sàng lọc Dev cho báo cáo C

Ngày 15/12/2026 · **IMPLEMENTED / TESTED**. Đã kiểm tra đầu vào, chưa huấn luyện B1 trên dữ liệu nghiên cứu. Không có kết luận G3 hoặc kết luận về QA.

## Phạm vi một lần chạy

Theo [phạm vi C](SCOPE_C.md), [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md) và [đề xuất B1](../reports/M2-B1-literature-and-design-20261215.md), chặng đầu kiểm tra đối chứng âm và can thiệp 50% theo bậc. Chỉ sử dụng bộ Dev của A1 trong `outputs/m1_prod_dryrun_20261210`. Các cặp T01→T02, T02→T03 và T05→T06 dùng KG đầu và số gia nút, cạnh theo quan hệ từ mốc sau. Không lấy cạnh thật ở mốc sau để nối vào đồ thị giả lập.

| Thành phần | Quy ước |
|---|---|
| Thiết kế | 3 chuyển tiếp × 2 họ random/degree × 2 replica A/B × 16 khối độc lập = 192 khối |
| Một khối | 6 cặp hiệu chuẩn độc lập, 1 KG gốc để đánh giá, 1 đối chứng tăng trưởng, 1 can thiệp cùng bậc. 15 KG × 3 seed = 45 lượt |
| Ngân sách | 8.640 lượt TransE-L2, 64 chiều, 400 epoch, seed 13/37/101. Ước lượng cũ 10,43 giờ ở 10 worker, chưa đo thời gian chạy thực tế |
| Ghép ngẫu nhiên | Khởi tạo theo ID, dùng chung luồng shuffle, phía và đề xuất âm theo vị trí trong cặp. Lưu chẩn đoán mô phỏng lượt rút epoch đầu của nhánh đánh giá. Không giả định từng cạnh nhận cùng mẫu âm |
| Đo | Procrustes căn tâm 5 fold trên ID cũ. Trung vị khoảng cách qua 3 seed. Các nhóm bậc thưa gộp theo crossfit, loại ID đích ở cả 6 cặp, tối thiểu 50 ID khác. MAD ≥ 10⁻¹², ε = 10⁻⁴. Cờ δ > Q95, hòa không gắn cờ |

Mốc quyết định 48 khối, liều một cạnh và 25%, B=3, d32, panel thật, T07→T08 và B2 đều ngoài lệnh này. Không sửa protocol và không dùng mô hình trên dữ liệu khóa.

## Kiểm tra không huấn luyện

Chạy trong PowerShell tại gốc repo. CLI mới mặc định là `preflight`. Runner A1 cũ nhận tham số vị trí làm thư mục đầu ra, nên không gọi A1 với `--help`.

```powershell
$m = 'research_notes/M2-B5-20261213/measurement'
$p = '.\.venv\Scripts\python.exe'
$env:PYTHONPATH = 'src;.'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
.\.venv\Scripts\ruff.exe check .
& $p -B -m pytest -q -p no:cacheprovider "$m/test_b1.py" "$m/test_a1_closure.py" "$m/planning/test_controls.py" tests/scientific/test_centered_cosine_estimand.py tests/test_drift_crossfit.py tests/test_hard_invariants.py -W error
& $p -B "$m/run_b1.py" preflight
```

Kết quả ngày 15/12 là 51 kiểm thử đạt và Ruff sạch. Preflight đọc lại manifest, kiểm tra hash năm snapshot và dựng đủ 192 phương án đồ thị, không gọi trainer. Mã băm khi kiểm tra là `000c7c03e8ce4354ffeb822d422b18e1852cd1522cbd77df5bed667fe0c7a43e`. Đối chiếu lại sau thay đổi mã, cấu hình hoặc dữ liệu. Hash này nhận diện phiên bản, không thay cho quyết định khoa học.

## Khi thực hiện đợt Dev riêng

Chỉ chạy sau khi chốt thiết kế và ngân sách. Đặt `$id` là mã lần chạy mới bắt đầu bằng `b1_dev_`, `$binding` là hash đã đối chiếu. Không sử dụng runner gộp M2–M4.

```powershell
& $p -B "$m/run_b1.py" execute --binding $binding --run-id $id --workers 10
if ($LASTEXITCODE -eq 0) { & $p -B "$m/verify_b1.py" "outputs/$id" }
```

Nếu tiến trình dừng giữa các khối, dùng `resume` thay `execute` với cùng tham số. Từng khối đã ghi phải có NPZ và biên nhận SHA-256 khớp, đúng miền RNG và đúng cấu hình. Khi checkpoint thiếu biên nhận, tệp hỏng, cấu hình thay đổi hoặc đã có summary, giữ nguyên thư mục và dùng mã mới nếu cần chạy lại. Không ghi đè hoặc xóa thủ công dữ liệu.

## Đọc kết quả

- `header.json` và `manifest.json` ghi đầu vào, mã, Git, môi trường và hash đầu ra. Không có truy vấn trong phép thử này. Seed ghi theo danh sách trong config.
- Mỗi NPZ chứa ma trận embedding trên các ID cũ theo thứ tự chuẩn của snapshot, trước căn chỉnh, metadata và hai bảng điểm với cột δ, r, SED⁺, Q95, cờ. `meta` lưu ID đích, liều thực hiện, phân tầng lan truyền, miền ghép và chẩn đoán RNG. Có thể tái tạo thứ tự ID từ snapshot đã băm.
- `blocks.json` lưu điểm và cỡ mẫu từng khối. `summary.json` tách chuyển tiếp, họ và replica. Chỉ số -1 chỉ nhóm gộp. Với 16 khối, dùng Wilson điều chỉnh theo khối cho tỷ lệ và khoảng t cho AUROC. Thiếu nhóm xa, mẫu số thay đổi hoặc phương sai suy biến thì không cấp khoảng xác nhận.
- Kiểm tra calibration 2–9% từng bậc, độ nhạy gộp ≥50%, hub ≥30%, AUROC ≥0,75 từng bậc và nhóm xa khác quan hệ ≤9%. Khoảng nằm hẳn ngoài ngưỡng cho kết quả `CLEAR_FAIL`. Nếu chưa thấy lỗi rõ, tổng kết vẫn là `INCONCLUSIVE` do chưa đánh giá panel. Không tự chuyển chặng hoặc B2.
- Verifier đọc lại checkpoint, dựng lại đồ thị và căn chỉnh, tính lại LTO, Q95, AUROC, tỷ lệ và CI bằng phép tính đối chiếu. Hai phía dùng chung bộ sinh đối chứng, Procrustes và quy tắc phân loại khoảng. Verifier không huấn luyện lại và không xác thực được lịch sử tối ưu chỉ từ trọng số cuối.

## Mã và kiểm thử

[Hợp đồng đầu vào](../research_notes/M2-B5-20261213/measurement/b1_contract.py) · [Runner](../research_notes/M2-B5-20261213/measurement/run_b1.py) · [Verifier](../research_notes/M2-B5-20261213/measurement/verify_b1.py) · [Kiểm thử](../research_notes/M2-B5-20261213/measurement/test_b1.py).

Fixture thực hiện một khối 45 lượt một epoch trên KG tổng hợp và kiểm tra tái lập một seed. Kiểm thử gián đoạn, tiếp tục và đóng manifest dùng dữ liệu giả lập riêng. Chưa kiểm thử tải dài hạn với 10 worker.
