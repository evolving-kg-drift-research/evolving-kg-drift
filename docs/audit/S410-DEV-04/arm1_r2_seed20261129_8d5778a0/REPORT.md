# S410-DEV-04 — Tra cứu có giới hạn cho 36 claim VnExpress còn thiếu đoạn trích

- **Audit ID / Run ID:** `S410-DEV-04` / `arm1_r2_seed20261129_8d5778a0`
- **Trạng thái phân tầng (`AGENTS.md §5.1`):** **`EXECUTED`** (36/36 lượt dò trong ngân sách; xác minh offline). **Kết quả theo quy tắc đã khóa: 0/36 claim được phục hồi.** Kết quả này chưa phải kết luận khoa học, vì phạm vi trích xuất đã khóa không nhìn thấy tiêu đề và sapo (xem §4.3).
- **Ranh giới:** không chạy lại Stage 4.3; không đụng `data/locked_test/`; không gán nhãn lại; không mở Stage 4.11; mẫu số `319` giữ nguyên; không sửa artifact Dev gốc.

## 1. Ba số theo kế hoạch

| Chỉ số | Trước đợt | Sau đợt |
|---|---|---|
| k/36 của đợt này | — | **0/36** |
| VnExpress | 149/185 | **149/185** (`149 + 0`) |
| Toàn mẫu Dev | 276/319 (`86,52%`) | **276/319** (`276 + 0`) |

7 claim Tuổi Trẻ của R45 không thuộc đợt này và giữ nguyên cho đợt dò bù riêng.

## 2. Khóa phạm vi trước khi gửi request

- `scope_lock.json` khóa lúc `2026-11-30T13:16:37Z`, SHA-256 `ab6655134b7be84ac2b7273cdef98bcc89897350580e9d18d2808a3c148634a4`.
- 36 claim lấy từ `claim_trace.csv` của DEV-01 với lý do `PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_AND_SPAN_MISSING`, thuộc 18 URL. Mỗi URL có 2 mốc: capture DEV-02 muộn nhất cộng 7 ngày và cộng 30 ngày. Mốc muộn nhất là `2026-07-16`, trước thời điểm khóa, nên không có mốc tương lai.
- Lock băm 25 input. Script `scripts/s410_dev04_archive_probe.py`, SHA-256 `7c854fa9682ba0b81db5e928a597f652315095362a0062aafe44e2c7e465175d`.
- Ngân sách: 36 lượt chính, tối đa 1 lượt thử lại cho lỗi truyền tải, trần 54 lượt, nhịp 5 giây giữa các lượt. Chỉ dùng HTTP GET tới Wayback replay (`/web/{ts}id_/{url}`), không dùng CDX hay API tìm kiếm.

## 3. Thực thi

- 36/36 lượt trả `CAPTURE_FOUND` ngay lần đầu. Không có lượt thử lại. Đã dùng `36/54`.
- Header `Memento-Datetime` khớp timestamp trong URL ở 36/36 lượt.
- So với 33 capture DEV-02: 20 capture mới (`NEW_CAPTURE`) và 16 lượt trùng (`DUPLICATE_OF_KNOWN_CAPTURE`, gồm cả lượt trùng một capture mới vừa thấy trong đợt này).
- Lưu vết: `request_log.jsonl` (36 dòng), SHA-256 `839471a3580e6974be131ce5773ca67990e0d3c735267ee94b061bc50e9892d6`. Byte thô lưu theo hash tại `raw_responses/` (28 tệp duy nhất); HTML sau giải nén tại `decoded_html/` (28 tệp).

## 4. Xác minh và phát hiện

### 4.1 Lỗi đã gặp và đã sửa trong đợt này

1. **Nén gzip khi truyền tải.** 29/36 phản hồi là gzip, 7/36 là HTML thường. Lần verify đầu (lưu tại `superseded_verify_v1/`) không giải nén, nên thân bài rỗng và các đoạn trích bị ghi nhận sai là "vắng mặt". Đã sửa trong bước xác minh riêng [scripts/s410_dev04_verify.py](../../../../scripts/s410_dev04_verify.py). Không sửa script probe vì lock đã khóa hash của nó. Sau khi sửa, 36/36 capture có thân bài.
2. **Lỗi trong chính bài kiểm thử.** Gzip hỏng ném `zlib.error`, không phải `OSError`, nên không được ghi nhận là `GZIP_DECODE_ERROR`. Đã sửa; [tests/kg_pipeline/test_s410_dev04_probe.py](../../../../tests/kg_pipeline/test_s410_dev04_probe.py) đạt 4/4, `ruff` sạch.
3. **Tự kiểm tái trích xuất.** Hàm `kg_pipeline.inventory.extract_body` tái tạo đúng `body_text_sha256` cho **33/33** capture DEV-02 (chạy offline).
4. **Hash đoạn trích của DEV-01 không tái lập được.** Trường `span_text_hash_computed` không khớp SHA-256 của chuỗi trên `R*.txt` ở **0/319** claim, trong khi chuỗi đoạn trích khớp `R*.txt[start:end]` ở **319/319**. Đợt này băm trực tiếp chuỗi `R*.txt` (cùng định nghĩa với DEV-02). Cần rà lại DEV-01 trước khi dùng trường này.

### 4.2 Kết quả theo quy tắc đã khóa

- **36/36** claim vẫn là `TIME_BASIS_UNVERIFIED`. Lý do: `SPAN_ABSENT_IN_ALL_NEW_CAPTURES` 26 claim; `NO_NEW_CAPTURE_FOR_URL` 9 claim (mọi lượt của URL chỉ trả bản trùng); `SPAN_AMBIGUOUS_IN_NEW_CAPTURE` 1 claim (R21::c006: đoạn trích xuất hiện nhiều hơn một lần, nên không chọn ngẫu nhiên).
- Điều kiện thời gian tại Dev-T1, T2, T3: **0 claim đủ điều kiện**, vì không có bằng chứng nào được chấp nhận.

### 4.3 Chẩn đoán (không dùng để chấp nhận)

- **Phạm vi trích xuất lệch so với nội dung trang.** Quy tắc đã khóa chỉ lấy phần tử `<article>`. Với mẫu trang 2025, ví dụ R07 trong capture `2025-06-23`, tiêu đề (`h1.title-detail`) và sapo nằm **ngoài** `<article>`. Phần `<article>` bắt đầu từ "Ngày 26/5, cổng đề cử AI Awards 2025…". Bản crawl gốc (2026) lại đưa tiêu đề và sapo vào văn bản R*.txt.
- **Đoạn trích tập trung ở phần đầu bài.** 30/36 claim (83%) có đoạn trích đầu tiên nằm trong 300 ký tự đầu. Trong 149 claim DEV-02 đã phục hồi, chỉ 19 (13%) nằm trong vùng này. Quy tắc đã khóa vì vậy gần như không thể nhận bằng chứng nằm ở tiêu đề hoặc sapo.
- **Hệ quả.** Kết quả 0/36 không chứng minh rằng bằng chứng đã biến mất khỏi archive. Nó phản ánh phạm vi trích xuất đã khóa. Đợt này không đổi quy tắc sau khi đã thấy kết quả, để tránh chọn quy tắc theo kết quả.
- **Hệ quả thứ hai.** Hai mốc mỗi URL (+7 và +30 ngày) không đủ để xác định khi nào tiêu đề hoặc sapo xuất hiện. Thiết kế này cho ít thông tin nếu sapo được thêm vào sau nhiều tháng.

## 5. Những việc chưa làm

- Không chạy lại toàn bộ test repo. Chỉ chạy test mới và `ruff` cho các file mới.
- Không cập nhật `docs/PROGRESS.md`. Không commit.
- Không dò 7 claim Tuổi Trẻ của R45.

## 6. Đề xuất tiếp theo (cần phê duyệt)

1. Đăng ký trước một phạm vi trích xuất gồm tiêu đề, sapo và thân bài, rồi chạy lại 36 claim trên **28 capture đã lưu**. Không tốn ngân sách archive. Phải kiểm tái trích xuất 33/33 DEV-02 cho cả quy tắc cũ lẫn quy tắc mới.
2. Thay thiết kế +7/+30 ngày bằng dò chia đôi trong khoảng (capture không có đoạn trích, capture hiện tại hoặc capture có đoạn trích). Cần phê duyệt thêm ngân sách.
3. Rà soát trường `span_text_hash_computed` của DEV-01 (0/319 không tái lập).

## 7. Hash tham chiếu

| Tệp | SHA-256 |
|---|---|
| `scope_lock.json` | `ab6655134b7be84ac2b7273cdef98bcc89897350580e9d18d2808a3c148634a4` |
| `request_log.jsonl` | `839471a3580e6974be131ce5773ca67990e0d3c735267ee94b061bc50e9892d6` |
| `claim_trace.csv` | `1cdaeb6416a38eda878d2fb0b26b38b6fb4fc57b2bd9d80b0daab06a27311428` |
| `dev04_summary.json` | `a0852c37bab4615d46ef9a3acf1a8c158f6b8f5125124ba7ab733797fc34a143` |
| `scripts/s410_dev04_archive_probe.py` | `7c854fa9682ba0b81db5e928a597f652315095362a0062aafe44e2c7e465175d` |
| `scripts/s410_dev04_verify.py` | `49e4876e3cbe3264a0ff3f6f2990f1fbe675c3d2d5406960dc615e7dffff8129` |
| `tests/kg_pipeline/test_s410_dev04_probe.py` | `508119f87de536639e9bae10624532329f9c5292b4a5353e8ebfe21a00219341` |

## Đính chính (bổ sung trong S410-DEV-05)

Mục 4.1, điểm 4 ở trên không đúng. Trường `span_text_hash_computed` của DEV-01 không phải hash của một đoạn đơn lẻ. Đó là SHA-256 (JSON compact) của danh sách có thứ tự các hash từng đoạn, và tái lập được cho 319/319 claim theo `scripts/s410_dev04b_offline.py` (`audit_hashes`). Phép so sánh 0/319 trước đó đã so hash tổng hợp với hash đơn lẻ nên là sai cấp. Kết luận về phạm vi trích xuất và kết quả 0/36 của DEV-04 không thay đổi.
