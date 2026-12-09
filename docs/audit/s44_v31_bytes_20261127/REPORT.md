# Stage 4.4 · Kiểm byte toàn inventory v3.1 (phần ngoài mẫu)

Ngày 27/11/2026. **VERIFIED ở tầng byte cho 5.164/5.164 raw blob đã khóa.** Cộng với 4 blob của mẫu
[s44_v31_sample_20261127](../s44_v31_sample_20261127/REPORT.md), toàn bộ 5.168/5.168 dòng RAW_BLOB của inventory v3.1
có byte trên đĩa khớp SHA-256 và kích thước với cả ba nguồn kỳ vọng.

| Hạng mục | Giá trị |
|---|---|
| Dòng inventory / mục raw reference / dòng hash audit | 5.168 / 5.168 / 5.168 |
| Loại trừ (mẫu đã kiểm) | 4 |
| Mục khóa | 5.164 |
| Khớp | 5.164 |
| Byte khớp | 1.661.367.040 (+ 962.049 của mẫu = 1.662.329.089, đúng tổng inventory) |
| Sai lệch đầu tiên | Không có |
| SHA-256 `lock.json` | `d26719afcde7c1658931928a8125189e071c71ec8c83e75291c9f29929d85b94` |
| SHA-256 `results.json` | `fab18e7b3795c81de98731b3b355c74a60001ccb99b4a8d818e602247f299096` |

## Cách làm

[audit_bytes.py](audit_bytes.py) có hai chế độ.

- **lock** kiểm sáu tệp đầu vào của gói v3.1 với `release_manifest.json` (kích thước, SHA-256) và với sidecar
  (số dòng, hash vật lý, hash ngữ nghĩa). Nó kiểm hash của mẫu đã khóa, rồi ghi mọi dòng `raw_inventory` trừ 4 đường
  dẫn của mẫu, theo thứ tự `relative_path`. Kỳ vọng được chép nguyên văn từ `raw_inventory`, `raw_hash_audit`
  (theo `raw_candidate_id`) và `raw_blob_reference_manifest` (theo `relative_path`). Không lọc theo hệ thống tệp.
- **check** dựng lại lock và yêu cầu trùng từng byte với `lock.json`. Sau đó nó đọc từng blob trong phạm vi
  `data/raw/stage_4_4/blobs`, tính SHA-256 và kích thước, và **dừng ở sai lệch đầu tiên**: ba nguồn không thống nhất,
  đường dẫn ra ngoài phạm vi, không đọc được, hoặc lệch hash/kích thước.

Đầu ra được ghi ở chế độ `x`, không ghi đè. Raw bytes chỉ được đọc. Lock dựng lại trong một thư mục mới cho cùng hash
`d26719af…`.

## Phạm vi kết luận

- Kết luận chỉ ở **tầng byte**: tệp đang có trên đĩa khớp với hash mà inventory, hash audit và raw reference đã ghi.
  Kết luận này không chứng minh provenance acquisition. Bằng chứng đến từng dòng log hiện chỉ có cho 10 retrieval
  strict của mẫu ([s44_v31_receipts_20261127](../s44_v31_receipts_20261127/results.json)).
- 11 retrieval partial của mẫu giữ nguyên trạng thái. S44-004 vẫn thiếu WAL lịch sử.
- Không chạy production inventory hay stage nào. Gate A, G1/G2 production và Stage 4.4 production vẫn **BLOCKED**.

## Tái lập

Từ gốc repository, Python 3.11.9 và PyArrow 23.0.0, dùng một thư mục đầu ra mới:

~~~powershell
$a = 'docs/audit/s44_v31_bytes_20261127'
$out = Join-Path $env:TEMP ('s44-bytes-' + [guid]::NewGuid())
python "$a/audit_bytes.py" lock $out
python "$a/audit_bytes.py" check $out
~~~

`lock.sha256` phải bằng `d26719af…`. Thời gian chạy `check` trên máy kiểm khoảng 21 giây.
