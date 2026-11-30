# DEV-04B — Replay ngoại tuyến trên mẫu Arm 1 R2

Ngày 30/11/2026. Đợt Dev đã thực hiện (`EXECUTED`). Chuỗi raw capture → văn bản → mọi span được đối chiếu lại cho 28 claim đạt (`VERIFIED` trong phạm vi Dev). Có 0 request mạng.

## Phạm vi và kết quả

[Quy tắc khóa trước replay](scope_lock.json) dùng tiêu đề `h1.title-detail`, sapo `p.description` và phần article cũ, giữ chuẩn hóa whitespace/NFC. Chỉ ghép tiêu đề/sapo bên ngoài article; nhiều ứng viên bên ngoài cho một trường khiến bản trích xuất đó không đủ điều kiện. Tất cả span của một claim phải khớp nguyên văn, đơn trị trong cùng capture và đúng hash. Khóa được lập sau khi biết chẩn đoán của DEV-04. Đây là kiểm tra hồi cứu trên Dev.

| Kết quả | Tử số / mẫu số |
|---|---:|
| DEV-04 theo quy tắc gốc, chỉ xét capture mới | 0/36 |
| DEV-04B theo quy tắc đã khóa, xét 28 capture lưu trên đĩa | 28/36 |
| VnExpress sau replay | 177/185 |
| Toàn mẫu Dev (gồm 127/134 Tuổi Trẻ) | 304/319 |

Trong 28 claim đạt, 14 claim có mốc đạt sớm nhất trong tập kiểm trùng mốc của cùng URL trong DEV-02. DEV-04B thay đổi cả phạm vi văn bản và việc cho xét lại bản trùng, nên chênh lệch 28 claim không ước lượng riêng tác động của selector. Xét riêng điều kiện thời gian trên 28 claim mới, số đạt lần lượt là 7, 23 và 28 tại Dev-T1, T2, T3. Đây là mốc sớm nhất đủ chứng cứ trong tập đã xét.

## Kiểm tra

- 33/33 phiên bản đối chứng DEV-02 khớp hash raw và hash body gốc. Với từng bản, parser mở rộng giữ nguyên phần body chuẩn hóa ở cuối và tái lập cùng hash văn bản mở rộng qua hai lượt.
- Giải nén gzip theo magic bytes; kiểm raw hash, decoded bytes, original URL, Memento time và timestamp trên final URL. Hai lượt offline đảo thứ tự cho cùng kết quả. Đối chiếu riêng bằng cách đọc lại raw, dựng lại văn bản với BeautifulSoup, lấy span từ offset gốc trên R*.txt và tái tính offset/hash trên capture cho cùng kết quả ở toàn bộ ứng viên.
- [Trace theo claim và capture](offline_trace.json) có SHA-256 `757dcccfcaf36268e8da99e65cdb794f09a577d96acefc1e4596bbb319995d46`. Tái lập từ repo root bằng `python scripts/s410_dev04b_offline.py` trong môi trường dự án. Hai suite DEV-04 probe và Stage 4.10 đạt 22 test trên WSL; Ruff toàn repo đạt.

## Đính chính DEV-01

435/435 lát cắt nguồn khớp văn bản phân xử. Với mỗi claim, tạo danh sách SHA-256 của từng lát cắt UTF-8 theo thứ tự adjudication, serialize danh sách bằng JSON compact rồi băm UTF-8 một lần nữa (`sha256_json(ordered_hashes)`). Kết quả khớp `span_text_hash_computed` cho **319/319**. So sánh trực tiếp trường tổng hợp với các hash đơn lẻ trong script DEV-04 là sai cấp tổng hợp. DEV-04 đã khóa hash script cũ; đính chính này và bảng `hash_audit` trong trace giải thích kết quả lịch sử.

## Phần còn mở

R21 còn c002/c004/c006/c007/c008; R41 còn c006/c007/c009. R21::c006 có ứng viên chứa span lặp. Hai claim R41::c006 và c009 chỉ khớp một phần trên các ứng viên. Cả 8 claim tiếp tục thiếu capture đạt đầy đủ điều kiện. Bảy claim Tuổi Trẻ R45 vẫn ở trạng thái cũ.

Ưu tiên xét offline các phiên bản DEV-02 chưa nằm trong 28 capture của đợt này, áp dụng cùng selector và tiêu chí đơn trị. Có thể rà lại mốc cho cả claim đã phục hồi nếu có bản sớm hơn. Tạm hoãn ngân sách mạng. Sự có mặt của span có thể đổi nhiều lần giữa các revision, nên tìm kiếm nhị phân không chứng minh được thời điểm xuất hiện đầu tiên. Guard Stage 4.10 và các gate production vẫn đóng.
