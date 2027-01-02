# Đối chiếu báo cáo IEEE v3.3

Từ thư mục gốc, dùng Python 3.11 trong môi trường đã cài `requirements.lock.txt` rồi chạy

```sh
python scripts/verify_ieee33.py
```

Lệnh này đọc [377 tệp có SHA-256](SHA256SUMS), đối chiếu các manifest và kiểm tra một số kết quả dưới đây. Không cần tải bài báo, mở tập khóa hay huấn luyện lại.

| Bảng | Dữ liệu và cách đọc |
| --- | --- |
| II | [Mười ảnh chụp](snapshots.json) trích từ trường `snapshots` của báo cáo đối chiếu Parquet và Neo4j. `source_sha256` nhận diện báo cáo gốc. T10 có 4.978 cạnh. |
| III | [Manifest W8](../w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json), mục `m2_positive_control_by_transition`. Phát hiện 68/248 và 126/426 nút can thiệp. Mẫu số tính báo động giả ở nhóm không bị tác động trực tiếp khác với mẫu số toàn bộ nút ngoài mục tiêu. |
| IV | [E3](../ext_20261221_v1/analysis_e3/rows.json) dùng `bucket = -1`, lấy trung bình không trọng số của 16 khối trên từng đồ thị. So sánh `sed2` với `rate` (Q95) trong cùng chế độ học lại. [864 mô hình](../ext_20261221_v1/e3_status.json) cho 48 tiêu chí đạt, 4 trượt, 5 chưa kết luận. |
| V | [SED-QR Dev](../../reports/sedqr_dev128_20261225_v1/README.md) gồm [128 khối điểm](../sedqr_dev128_20261225_v1_scores/) và [manifest huấn luyện](../sedqr_dev128_20261225_v1/manifest.json). M3 so với M2 giảm 45,08 điểm phần trăm báo động giả khi nối lại cạnh. Khi đổi đích giữ bậc, độ nhạy giảm 15,95 điểm. |
| VI | W8, mục `m4_summary`. H1 có 56.462 quan sát lặp, 16.153 truy vấn, 9 cụm. Hệ số SED+ là 0,014450 (p = 0,6599), đối chứng giả trôi là 0,014211 (p = 0,4232). Phân tích chênh lệch có dấu là hậu nghiệm. |
| VII–IX | [QA theo kỳ](qa.json) đếm thắng, hòa và thua theo dấu chênh lệch RR. Trung bình có trọng số theo số lượt cho B − A bằng −0,05270 trên 8.898 lượt Seen-at-T1 và +0,08966 trên 65.844 lượt tập mở. C − B trên tập mở bằng +0,07581. |

## Giới hạn tái lập

W8 dùng [cấu hình TransE-L2](../../configs/prod_m2_m3_m4_v1.yaml) với seed 13, 37, 101 và 400 epoch. Bootstrap dùng seed 101 và 9.999 lượt. [W8 kết thúc với G3 FAIL](../../reports/W8-LOCKED-S418-20261225.md). QA chỉ có giá trị mô tả. E3 và SED-QR là thí nghiệm Dev độc lập. Manifest phân tích E3 và chấm điểm SED-QR ghi cây Git có thay đổi cục bộ.

Người có quyền dùng bản gốc `outputs/w8_locked_s418_20261225/m4_qa_panel.parquet` có thể chạy `python scripts/replay_ieee33_qa.py` từ thư mục gốc. Lệnh kiểm tra SHA-256, tính lại H1, H2 và H3a, rồi in nội dung để so với `qa.json`. Bảng tổng hợp công khai không đủ để ước lượng lại hiệu ứng cố định từng truy vấn.

Gói này không chứa văn bản nguồn, đồ thị bên thứ ba, ánh xạ thực thể, hàng QA riêng lẻ, trọng số huấn luyện hay nhật ký truy cập. Các hash của đầu vào và mô hình riêng trong manifest gốc chỉ dùng để đối chiếu khi đã có quyền truy cập. Mã P3 trong `research_notes/M2-EXT-P3` là nghiên cứu riêng. Kế hoạch 168 mô hình của P3 không đóng góp vào 864 mô hình E3.
