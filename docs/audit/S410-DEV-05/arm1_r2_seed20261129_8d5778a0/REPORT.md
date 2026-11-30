# S410-DEV-05 — Đối chiếu ngoại tuyến 8 claim VnExpress còn thiếu (R21, R41)

- **Audit ID / Run ID:** `S410-DEV-05` / `arm1_r2_seed20261129_8d5778a0`
- **Trạng thái (`AGENTS.md §5.1`):** `EXECUTED` (Dev, ngoại tuyến). Mạng: **0 request**. Kết quả: **0/8 claim đạt**; giữ nguyên `304/319`.
- **Ranh giới:** không gán nhãn lại; không mở Stage 4.11; không đụng `data/locked_test/`; không sửa artifact Dev gốc, lịch sử S44-004, DEV-04 hay DEV-04B; không chạm 7 claim Tuổi Trẻ của R45.

## 1. Ba số theo kế hoạch

| Chỉ số | Trước đợt | Sau đợt |
|---|---|---|
| k/8 của đợt này | — | **0/8** |
| VnExpress | 177/185 | **177/185** (`177 + 0`) |
| Toàn mẫu Dev | 304/319 (95,30%) | **304/319** (`304 + 0`) |

Số nền 304/319 đã được kiểm lại từ `offline_trace.json` của DEV-04B: 28 claim đạt trên 36 claim VnExpress của DEV-04 (`276 + 28 = 304`, `149 + 28 = 177`).

## 2. Khóa trước khi đọc nội dung capture

- `scope_lock.json` khóa lúc `2026-11-30T13:50:39Z`, băm 14 đầu vào. Khóa gồm 8 claim (R21: c002, c004, c006, c007, c008; R41: c006, c007, c009), spans kèm hash và toàn bộ ứng viên theo URL.
- Hai log chứng cứ DEV-02 được xác thực trước khi dùng: `stage4_4_prod_batch_016_historical_vnexpress_v1` (locator R21, dòng 84) và `stage4_4_prod_batch_021_historical_vnexpress_v1` (locator R41, dòng 96). SHA-256 của cả hai khớp với giá trị đã khóa trong `s44_004_reconciliation.json`.

| Ứng viên | URL | Mốc UTC | Phân loại |
|---|---|---|---|
| `DEV02-470c052cfe0b` | R21 | 2025-03-28T11:04:18 | **MỚI**, chưa xét trong DEV-04B |
| `DEV02-65ca6ea5de17` | R41 | 2026-03-28T07:09:40 | Trùng mốc với DEV-04; byte **giống hệt** DEV-04 |
| `DEV04-27`, `DEV04-28` | R21 | 2025-04-03T18:28:33 | Đã xét trong DEV-04B (hai lượt dò trả cùng một bản) |
| DEV-04 cùng mốc | R41 | 2026-03-28T07:09:40 | Đã xét trong DEV-04B |

R41 không còn ứng viên mới. R21 còn một ứng viên mới, nên điều kiện dừng sớm (cả hai URL đều không còn ứng viên mới) không áp dụng. Đợt tiếp tục.

## 3. Kiểm tra

- **Locator** (cả hai ứng viên DEV-02): `acquisition_event_id` khớp, URL khớp, mốc UTC khớp, timestamp trong `final_url` khớp, HTTP 200, `content_hash_sha256` bằng hash blob. Đạt 2/2.
- **Kiểm soát body hợp pháp**: hash văn bản body của cả hai blob khớp `body_text_sha256` từ DEV-02. Đạt 2/2.
- **Đối chiếu byte R41**: blob DEV-02 và bản giải nén gzip của phản hồi DEV-04 cùng mốc khớp tuyệt đối. Không có sai lệch.
- **Tái lập DEV-04B**: đánh giá lại các capture DEV-04 đã xét cho ra đúng trạng thái span đã ghi trong trace DEV-04B.
- **Hai lượt đảo thứ tự**: mốc sớm nhất đạt được chọn giống nhau ở cả hai lượt.
- **Quy tắc**: parser `vne-title-sapo-article-v1` (tái sử dụng `extract_page` của DEV-04B); mọi span phải khớp nguyên văn, đúng hash và đúng một lần trong cùng một capture; không ghép bằng chứng giữa hai revision.

## 4. Kết quả theo claim

| Claim | Kết quả | Lý do | Span thiếu hoặc lệch |
|---|---|---|---|
| R21::c002 | `TIME_BASIS_UNVERIFIED` | SPAN_MISSING | s1 vắng (tiêu đề + sapo) |
| R21::c004 | `TIME_BASIS_UNVERIFIED` | SPAN_MISSING | s1, s2 vắng (thân bài) |
| R21::c006 | `TIME_BASIS_UNVERIFIED` | REPEATED_PASSAGE | s1 xuất hiện **2 lần** trong thân bài; s2 vắng |
| R21::c007 | `TIME_BASIS_UNVERIFIED` | SPAN_MISSING | s1 vắng (thân bài); s2 vắng (tiêu đề + sapo) |
| R21::c008 | `TIME_BASIS_UNVERIFIED` | SPAN_MISSING | s1 vắng (thân bài) |
| R41::c006 | `TIME_BASIS_UNVERIFIED` | NO_NEW_CAPTURE + PARTIAL_MATCH_REVIEWED | s1 vắng (tiêu đề + sapo); s2, s3 khớp |
| R41::c007 | `TIME_BASIS_UNVERIFIED` | NO_NEW_CAPTURE + SPAN_MISSING_REVIEWED | s1 vắng (tiêu đề + sapo) |
| R41::c009 | `TIME_BASIS_UNVERIFIED` | NO_NEW_CAPTURE + PARTIAL_MATCH_REVIEWED | s1 vắng (tiêu đề + sapo); s2, s3 khớp |

"Vắng" nghĩa là không khớp kể cả khi bỏ dấu câu và khoảng trắng. Đây là khác biệt nội dung, không phải khác định dạng. Không claim nào có điều kiện thời gian đạt tại Dev-T1, T2 hoặc T3.

## 5. Mắt xích còn thiếu theo từng bài

**R21 (tineco-s9-artist-may-hut-bui-lau-nha-co-luc-hut-manh-nhat).** Có hai capture: 2025-03-28 (DEV-02, mới) và 2025-04-03 (DEV-04, đã xét). Cả hai đều thiếu lời hiện tại của tiêu đề, sapo và các câu thân bài được trích. Bản 2025-03-28 có tiêu đề và sapo (200 ký tự) nhưng khác với bản văn gốc. Mắt xích còn thiếu là một revision có tiêu đề/sapo và câu thân bài hiện tại. Bằng chứng địa phương không có bản nào như vậy.
- R21::c006 là vấn đề phương pháp, không phải thiếu bằng chứng: câu được trích xuất hiện hai lần trong thân bài của bản 2025-03-28, và cũng hai lần trong `R21.txt` gốc. Quy tắc đơn trị không thể chọn vị trí, nên claim này không đạt theo quy tắc đã khóa.

**R41 (loat-tinh-nang-moi-tren-ios-26-4).** Chỉ có một capture, 2026-03-28. DEV-02 và DEV-04 cho byte giống hệt nhau. Tiêu đề và sapo hiện tại ("Loạt tính năng mới trên iOS 26.4 …", 224 ký tự) không có trong capture. Phần thân bài khớp đầy đủ ở c006 và c009 trừ một đoạn, còn c007 chỉ có một span là tiêu đề + sapo. Mắt xích còn thiếu là một revision có tiêu đề/sapo hiện tại.

**Suy luận về mật độ capture (không phải bằng chứng trực tiếp).** Lượt dò +30 ngày của DEV-04 (mốc đích cách capture 24 ngày với R21 và 30 ngày với R41) đều trả về đúng capture đó. Nếu Wayback trả capture gần nhất như đã quan sát, thì R21 không có capture nào trong khoảng (2025-04-03, khoảng 2025-05-21) và R41 không có capture nào trong khoảng (2026-03-28, khoảng 2026-05-27). Suy luận này cần xác nhận bằng ngân sách riêng.

## 6. Bằng chứng địa phương đã dùng hết chưa?

Đã quét metadata của 27 log S44 trong `evolving-kg-drift.zip` cho hai URL. Ngoài các sự kiện đã nêu, chỉ còn bản crawl trực tiếp hiện tại (`batch_014` cho R21, `batch_011` cho R41). Đây là bản nguồn của `R*.txt`, không có thời điểm lưu trữ, nên không dùng làm bằng chứng thời gian. Kết luận: bằng chứng địa phương cho hai URL này đã dùng hết.

## 7. Quyết định cần bạn (không được tự chốt)

1. Chấp nhận `304/319` làm kết quả của giai đoạn này và giữ 8 claim ở `TIME_BASIS_UNVERIFIED`.
2. Nếu muốn dò tiếp: cấp ngân sách riêng và đăng ký trước thiết kế dò, nhắm vào các khoảng suy luận ở §5. Kết quả DEV-05 là điều kiện để đề xuất việc này.
3. Với R21::c006 (câu lặp hai lần trong nguồn): chọn quy tắc riêng, ví dụ theo chỉ số lần xuất hiện, và đăng ký trước khi áp dụng. Quy tắc hiện tại không cho phép chọn.
4. Lint: `scripts/s410_dev05_offline.py` (đã khóa) có 2 import không dùng, tại dòng 27 (`s410_dev04b_offline`) và dòng 28 (`s410_dev04_verify.decode_wire`). Không sửa, vì sẽ làm lệch hash khóa. Cần quyết định: khóa lại bản đã sửa, hoặc chấp nhận ngoại lệ.

## 8. Kiểm tra và môi trường

- `pytest` trong WSL với bộ phụ thuộc khóa: **7/7 đạt** (3 test DEV-05 và 4 test DEV-04 probe).
- `ruff` (WSL, 0.15.20): `s410_dev05_verify.py` và `test_s410_dev05_offline.py` sạch. `s410_dev05_offline.py` còn 2 lỗi F401 như mục 7.4. Chưa chạy `ruff` toàn repo.
- Môi trường: Windows `.venv` không nạp được `pyarrow` (chính sách Application Control chặn `_parquet`). DEV-05 chạy trong WSL với venv `~/.venv-evolving-kg` cài từ `requirements.lock.txt`, nằm ngoài repo. Đây là thay đổi môi trường cần ghi nhận.

## 9. Hash tham chiếu

| Tệp | SHA-256 |
|---|---|
| `scope_lock.json` | `853c254f297061424870ac1e49c5df8bfc28e84ad610f6bc5deb4d1bf32429ac` |
| `claim_trace.csv` | `64d64fa404c9f3947cdb536bddf28f387d5ca46d488a2ba563162fb754269b7f` |
| `dev05_summary.json` | `9c85b088b9866165b245774488599e3da5c84acbaa3fc87f799e0c533fb7b1f8` |
| `scripts/s410_dev05_offline.py` (đã khóa) | `8a5fee532d74a571a966865503e67c9995210b0d5f21c0403a13909e1e2e05cd` |
| `scripts/s410_dev05_verify.py` | `935ba7cd2ee673cfda5487bfaf84a736e43a456bc7e23a85a5ee641c61f42e9d` |
| `tests/kg_pipeline/test_s410_dev05_offline.py` | `42cf4ad3c72fed3543c0b3f08e983d5d01c3696bccf7383bebdab9db1c663fed` |
