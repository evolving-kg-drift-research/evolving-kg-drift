# S44-V31-002 · Eligibility của retrieval v3.1

**Cập nhật 2026-11-28:** PI đã phê duyệt riêng `acquisition_success_v2` trong phiên này, ghi nhận tại `2026-11-28T10:43:45+00:00` trong decision log. AMEND-2026-004 đã được duyệt cho S44-004 ở mức lịch sử có giới hạn; xem [báo cáo hoàn tất](../S44-004/REPORT.md). Nội dung bên dưới giữ bằng chứng và trạng thái khi lập hồ sơ ngày 27/11.


**HIGH · Bản sửa IMPLEMENTED / TESTED.** Đối chiếu chỉ đọc trên archive và Parquet lịch sử. Phiên bản quy tắc là acquisition_success_v2. Cả 61/61 retrieval strict có outcome thất bại bị chặn, 5.210/5.210 retrieval có outcome thành công giữ strict với cùng ID. Gate A, G1/G2 và Stage 4.4 production vẫn BLOCKED.

## Nguyên nhân và bản sửa

src/kg_pipeline/inventory.py trước đây cấp strict khi có nguồn, URL cuối và thời điểm acquisition có múi giờ. Một payload lỗi có đủ ba trường đó vẫn thành đầu vào. Hàm _recovery_row nay kiểm thêm outcome. Thành công cần provenance_status=complete theo log lịch sử hoặc status=SUCCESS. Nhãn thất bại, lỗi, HTTP mâu thuẫn, thiếu outcome và event bị canonical v2 phân loại lại đều chặn. Với đường dẫn batch lịch sử, thiếu bảng quyết định đúng checksum cũng chặn. Lý do nằm trên dòng retrieval, phiên bản quy tắc nằm trong manifest. src/kg_pipeline/acquisition.py ghi nhãn thành công ở nhánh transport thành công. Raw source state theo bộ (source_id, hash, final_url) chỉ dùng retrieval đủ điều kiện. Tại locator có quan sát đã bị chặn, chuỗi cạnh dừng. Byte và retrieval vẫn có mặt trong inventory và bảng retrieval.

## Khóa trước sửa và tái lập

lock.json được ghi trước thay đổi mã từ lock strict 9e3f21742f0ce8f8a3f9194e6bf0b54355bed1f97027c1363f4419afe6165034 và reconciliation 764ad2b0f4f66f40910bd4c8bbe778d4bddef56aa0081363954e035582842da3. Mỗi dòng giữ ID, path, line locator, SHA-256 bản ghi, nhãn strict cũ và outcome. Hash tập khóa là 94f156fc8c69f35db01f728afcceef85994dce9b99678013078d42ddbae5b7a4. [Kết quả từng ID](comparison.json) · [Số liệu tổng hợp](impact.json).

Từ gốc repo, đặt $archive thành đường dẫn kg-data-pre-gate-a-audit-v1.tar.zst đã khóa. Script xác nhận checksum archive, lock và từng Parquet dùng trong phép nối.

~~~powershell
$env:PYTHONPATH='src'
$out=Join-Path $env:TEMP ([guid]::NewGuid())
.\.venv\Scripts\python docs/audit/S44-V31-002/impact.py $archive $out
.\.venv\Scripts\python -m pytest -q tests/kg_pipeline
~~~

## Tác động chỉ đọc

| Đơn vị có bằng chứng đủ điều kiện | Trước | Sau | Mất | Thêm |
|---|---:|---:|---:|---:|
| Retrieval strict | 5.271 | 5.210 | 61 | 0 |
| Hash blob | 5.168 | 5.148 | 20 | 0 |
| Raw source state | 5.193 | 5.148 | 45 | 0 |
| Cạnh revision | 4 | 0 | 4 | 0 |
| Body variant | 4.745 | 4.739 | 6 | 0 |
| Claim chính thức | 1.865 | 1.865 | 0 | 0 |
| FactVersion | 1.803 | 1.803 | 0 | 0 |

Raw state và cạnh là kết quả áp cùng hàm dựng state/cạnh lên hai tập nhãn trong bộ nhớ. Đếm body, claim và FactVersion bằng phép nối trên ID lịch sử. Đây là thay đổi phạm vi hỗ trợ theo quy tắc mới, chưa chạy lại parser, extractor hay adjudication. 61 event bị chặn gồm 44 historical archive HTTP/content failure, 9 soft-404 canonical v2, 7 current HTTP/content failure và 1 archive original mismatch.

Có 21 blob gắn với ít nhất một retrieval thất bại, gồm một blob có cả thành công. Trong 21 blob đó, 20 blob có membership nối được tới body_variants, cho 6 body_variant_id phân biệt. Nối các ID này với extracted_claims.source_id và fact_versions.source_id được 0 claim và 0 FactVersion. Tất cả source_id trong hai bảng chính thức đều tồn tại trong body_variants. Hai con số 20 (blob mất strict và blob có body trong tập có failure) được tính bằng hai phép chọn riêng.

## Hồi quy và giới hạn

tests/kg_pipeline/test_source_revision_edges.py gọi run_inventory trên fixture rồi đọc lại ba bảng Parquet. Sáu retrieval gồm thành công, failure đủ metadata nằm giữa A và C, cùng hash failure thành công ở locator khác, soft-404 HTTP 200 và thiếu outcome. Kết quả giữ 6 retrieval, đúng 3 state và 0 cạnh. Các fixture thành công hiện khai báo outcome trong conftest.py, test_inventory.py, test_raw_hash_manifest.py và test_source_revision_edges.py. test_typed_contract_audit.py cập nhật lời gọi helper. Bộ tests/kg_pipeline đạt 322 test, ruff check . đạt.

Chọn phương án A để trình PI: HISTORICAL_TARGET_LEVEL riêng cho v3.1. Còn 14 event retry thiếu outcome từng lần thử, khả năng có run dừng trước khi ghi log, và 7 HTTP 200 đã ghi failure nhưng thiếu chi tiết. Amendment AMEND-2026-004 vẫn là DRAFT. Kiểm này dừng ở S44-V31-002. Thay đổi schema claims/fact_versions cần quyết định dựa trên ontology và artifact thời gian của Stage 4.10.
