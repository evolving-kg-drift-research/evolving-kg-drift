# Đối chiếu retrieval strict v3.1 với acquisition log

**VERIFIED trong phạm vi provenance của 5.271 retrieval strict.** Đã mở đúng dòng cho 3.742 retrieval VnExpress và 1.529 retrieval Tuổi Trẻ trong 27/27 log. Thiếu log hoặc dòng: 0. Sai hash hoặc trường dữ liệu: 0. Quần thể khóa gồm cả 10 retrieval từng kiểm. Các so sánh bao gồm hash toàn tệp, hash JSON chuẩn hóa của dòng, hash blob, nguồn, requested_url, final_url, retrieved_at_real và archive_datetime với các alias mà inventory chấp nhận.

Checkpoint cục bộ 1232c4e734e4f898e3f56925986a28531060bb6a chỉ chứa verify.py, lập trước khi đọc bảng thật. Cây làm việc còn thay đổi riêng. Mã kiểm chỉ dùng thư viện chuẩn và PyArrow. Kết quả từng retrieval và đường dẫn log nằm trong results.json. lock.json chứa đầy đủ dòng kỳ vọng theo retrieval_id. Đã đối chiếu lại toàn bộ ID, đường dẫn và số dòng giữa hai tệp. Fixture kiểm năm tên trường hash, thiếu log, sai locator và sai blob hash. Ruff đạt.

| Tệp | SHA-256 |
|---|---|
| retrievals.parquet | 23d67689080d7c10dfd4db32d409698459c048baa1ed6d281fc74b8cab29e5da |
| kg-data-pre-gate-a-audit-v1.tar.zst | 9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184 |
| lock.json | 9e3f21742f0ce8f8a3f9194e6bf0b54355bed1f97027c1363f4419afe6165034 |
| results.json | bb052dca9efae38d150f7e19132778966a015ae393b0a69778a906dcb7c2739b |

Tái lập từ gốc repo với archive đã tải, Python 3.11 và PyArrow. Đặt $archive thành đường dẫn archive.

~~~powershell
$v = 'docs/audit/s44_v31_all_receipts/verify.py'
$out = Join-Path $env:TEMP ([guid]::NewGuid())
python $v lock $out
python $v check $out $archive
Get-FileHash "$out/results.json"
~~~

## Quyết định đề xuất

S44-004 tiếp tục thiếu WAL lịch sử. Đề nghị PI duyệt amendment ghi giới hạn v3.1 đối với các attempt thất bại. Một đợt thu thập mới có WAL chỉ cung cấp bằng chứng cho đợt mới. Với C3, ưu tiên hợp đồng claims và fact_versions cùng liên kết evidence, ID và ba trục thời gian. Các quyết định semantic cần PI phê duyệt trước khi sửa schema. Chưa thực thi Gate A hoặc G1/G2.

ST-02 và ST-03 đã được 965e114 xử lý. Cả hai tệp kế hoạch ở Git HEAD khớp SHA-256 trong sources.lock.json. ST-01 còn thay đổi spec/test chưa commit và cần quyết định về thứ tự lọc valid_to. Manifest nêu ở ST-04 vẫn thiếu trên máy này. ST-05 còn hiện .serena/ ở trạng thái untracked. Kiểm lại các mục này dựa trên Git và filesystem, chưa chạy lại test ST-04 hoặc audit schema toàn bộ.
