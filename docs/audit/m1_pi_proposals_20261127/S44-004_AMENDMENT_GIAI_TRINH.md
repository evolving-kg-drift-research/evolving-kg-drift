# S44-004 · Phụ lục chi tiết cho phiếu trình AMEND-2026-004

> Cập nhật 2026-11-28: PI đã duyệt hai quyết định riêng trong phiên thực thi. [AMEND-2026-004 chính thức](../../../amendments/AMEND-2026-004.yaml) và [báo cáo S44-004](../S44-004/REPORT.md) ghi trạng thái hiện tại. Phần đề xuất ngày 27/11 bên dưới được giữ nguyên làm hồ sơ lịch sử.


**Trạng thái: ĐỀ XUẤT, CHƯA DUYỆT.** Ngày 27/11/2026. Tài liệu trình chính là
[AMEND-2026-004_trinh_PI.md](AMEND-2026-004_trinh_PI.md). Phụ lục này giữ phần căn cứ đặc tả,
bảng số liệu, so sánh phương án và cách tái lập.
Bản máy đọc: [AMEND-2026-004_S44-004_DRAFT.yaml](AMEND-2026-004_S44-004_DRAFT.yaml).
Bằng chứng: [s44_004_reconciliation.json](s44_004_reconciliation.json)
(SHA-256 `764ad2b0f4f66f40910bd4c8bbe778d4bddef56aa0081363954e035582842da3`), sinh bởi
[s44_004_reconcile.py](s44_004_reconcile.py).

Bản nháp nằm ngoài `amendments/` có chủ đích. `scripts/check_freeze.py` coi mọi tệp
`amendments/*.yaml` trong một diff là amendment hợp lệ để phủ thay đổi vùng đóng băng, nên một bản
nháp đặt ở đó có thể bị hiểu nhầm là đã có hiệu lực.

## 1. Tóm tắt

- Đề xuất ban đầu cho rằng v3.1 "thiếu WAL nên không tái lập được các lượt thu thập thất bại".
  Kiểm lại archive cho thấy nhận định đó **không chính xác**.
- Archive `kg-data-pre-gate-a-audit-v1.tar.zst` còn đủ plan, log và bộ canonical v2 của các run
  Stage 4.4 lịch sử. Khi đối soát chỉ đọc, **5.270/5.270 target** trong plan đã khóa đều có kết quả
  cuối tường minh: 5.210 target thành công và 60 target thất bại. Số event thất bại là 61, vì một
  target thất bại hai lần (504 rồi retry vẫn 504).
- Phần thật sự không tái lập được hẹp hơn nhiều: các lượt thử HTTP trung gian bên trong 14 event,
  khả năng có run bị bỏ dở mà không để lại log, và chi tiết lỗi của 7 lượt thất bại trả HTTP 200.
- Phép đối soát cũng làm lộ ra **S44-V31-002**: 61 event thất bại từng được Ticket A tính là
  retrieval strict. Lỗi này đã được sửa bằng quy tắc `acquisition_success_v2` (IMPLEMENTED /
  TESTED, xem mục 6), nhưng quy tắc đó chưa có dòng nào trong decision log.
- Khuyến nghị: **phương án A**. Chấp nhận đối soát ở mức target cho riêng v3.1, gắn nhãn
  `HISTORICAL_TARGET_LEVEL` và kèm danh sách giới hạn. Mọi đợt thu thập mới vẫn bắt buộc có WAL
  ở mức từng lượt thử.

## 2. Đặc tả yêu cầu gì

- §8.12 yêu cầu "every attempted target has success OR explicit failure". Đây là yêu cầu ở **mức
  target**.
- §8.8 khuyến nghị "append-only WAL/JSONL" và lấy chính `raw_ingest_log.jsonl` làm ví dụ.
- Định dạng `ATTEMPT_STARTED`/`ATTEMPT_OUTCOME` theo `attempt_id` mà S44-004 đang đọc là do mã
  của dự án (`src/kg_pipeline/acquisition.py`) tự đặt ra, không phải yêu cầu của đặc tả.
- Vì vậy gate hiện trả `GAP_NO_PRODUCER` cho v3.1 là do **không đọc được định dạng lịch sử**,
  không phải do thiếu bằng chứng.

## 3. Bằng chứng đo được

Log lịch sử có cấu trúc gần với WAL ở mức run. Mỗi log có một dòng mở đầu
`stage_4_4_pilot_started` ghi `target_count`, một dòng `raw_acquisition` cho mỗi target, và một
dòng kết thúc `stage_4_4_pilot_completed` ghi `event_count`.

| Phép kiểm | Kết quả |
|---|---|
| Target trong plan đã khóa (`stage4_4_plan_v1`) | 5.270 |
| Target có ít nhất một kết quả tường minh | **5.270** |
| Target trong plan nhưng không có kết quả | 0 |
| Kết quả nằm ngoài mọi plan | 0 |
| Log có đúng một dòng mở đầu và một dòng kết thúc, `target_count` = `event_count` = số dòng kết quả = số target trong plan của run | **27/27** |
| Tổng dòng kết quả | 5.271 (một target retry: 504 rồi lại 504, cả hai là thất bại tường minh) |
| Đối chiếu với canonical v2 cho 23 batch production | Tập event và tập thất bại trùng khít với các dòng log |
| Retrieval strict của v3.1 ↔ dòng kết quả lịch sử | Song ánh 5.271 ↔ 5.271 |

Phân loại 5.271 dòng kết quả:

| Lớp kết quả | Số dòng |
|---|---:|
| Thành công (`complete`) | 5.210 |
| Lỗi archive HTTP/nội dung (chủ yếu 504) | 44 |
| Soft-404, được canonical v2 phân loại lại theo `stage4_4_soft404_rule_v1` | 9 |
| Lỗi HTTP/nội dung bản hiện hành, HTTP 200, không có chi tiết `error` | 7 |
| URL gốc của archive không khớp | 1 |

## 4. Phần không tái lập được

1. **Lượt thử trung gian.** 14 event có `request_attempts` bằng 2 hoặc 3. Log chỉ ghi kết quả
   cuối, nên các lượt thử trước đó không có dòng riêng.
2. **Run bỏ dở.** Không có sổ đăng ký run độc lập, nên không chứng minh được rằng không có run nào
   bắt đầu rồi bị bỏ mà không ghi log. Cả 27 log hiện có đều có dòng kết thúc.
3. **Chi tiết lỗi của 7 lượt thất bại trả HTTP 200.** Nhãn `current_http_or_content_failure` là
   kết quả thất bại tường minh, nhưng trường `error` để trống.

## 5. Các phương án

| | Nội dung | Ưu điểm | Hạn chế |
|---|---|---|---|
| **A (khuyến nghị)** | Chấp nhận đối soát mức target cho riêng v3.1, theo một quy tắc có phiên bản `historical_target_level_v1`. Kết quả S44-004 mang nhãn `HISTORICAL_TARGET_LEVEL`, kèm ba giới hạn ở mục 4. | Đúng với câu chữ §8.12; dựa trên artifact đã neo hash; không cần thu thập lại. | Không bao giờ được hiểu là PASS ở mức lượt thử. Cần PI xác nhận `acquisition_success_v2` trước. |
| B | Giữ S44-004 mở cho v3.1, chỉ ghi giới hạn. | Không đổi luật gate. | Gate Stage 4.4 của v3.1 bị chặn vĩnh viễn dù bằng chứng mức target đã đủ. |
| C | Thu thập lại có WAL. | Có bằng chứng đầy đủ cho đợt mới. | Không chứng nhận v3.1. `retrieved_at_real` và có thể cả byte sẽ khác, tức là một corpus khác. |

Nếu chọn A, gate chỉ PASS khi đồng thời thỏa:
1. mọi target trong plan đã khóa có ít nhất một kết quả tường minh;
2. mọi log có đúng một dòng mở đầu và một dòng kết thúc, với `target_count` = `event_count` = số
   dòng kết quả = số target của plan tương ứng;
3. các artifact plan/log, archive và bảng retrieval v3.1 khớp hash đã ghi trong báo cáo đối soát;
4. kết quả được đếm theo kết quả cuối của từng target, đồng thời giữ cả hai event của target lặp.

Đường WAL ở mức lượt thử vẫn bắt buộc với mọi run mới. Đường lịch sử không áp dụng cho run mới.

## 6. S44-V31-002 và điều kiện tiên quyết

- **Hiện trạng:** đã sửa bằng quy tắc eligibility `acquisition_success_v2`
  (`src/kg_pipeline/inventory.py`, hằng `ELIGIBILITY_RULE`), mức IMPLEMENTED / TESTED. Chi tiết
  và tái lập ở [báo cáo S44-V31-002](../S44-V31-002/REPORT.md).
- **Kết quả:** 61/61 event thất bại bị chặn khỏi tập strict. 5.210/5.210 retrieval thành công giữ
  strict với cùng ID. Tập đủ điều kiện giảm 20 blob, 45 raw source state, 4 cạnh revision và
  6 body variant. Số claim (1.865) và FactVersion (1.803) đủ điều kiện không đổi. Đây là kết quả
  phép nối trên ID lịch sử, chưa chạy lại parser, extractor hay adjudication.
- **Khoảng trống quản trị:** `acquisition_success_v2` quyết định retrieval nào được làm đầu vào
  khoa học, tức là một quy tắc ngữ nghĩa. Hiện quy tắc này chưa có dòng nào trong
  `decisions/decision_log.jsonl` (đã kiểm: 39 dòng, không dòng nào nhắc tới quy tắc hoặc
  S44-V31-002). Nên trình PI xác nhận cùng lúc với AMEND-2026-004 nhưng như một quyết định riêng,
  vì nó áp dụng cho mọi run, không chỉ v3.1.
- **Quan hệ với S44-004:** căn cứ duyệt S44-004 vẫn là plan và 27 acquisition log. Số claim và
  FactVersion giữ nguyên chỉ là kết quả đối chiếu tác động, không phải căn cứ duyệt.

## 7. Câu hỏi cho PI

1. Chọn phương án A, B hay C cho S44-004 của v3.1? (Khuyến nghị A.)
2. Xác nhận quy tắc `acquisition_success_v2` như một quyết định ngữ nghĩa riêng, kèm dòng decision
   log tương ứng.
3. 7 lượt thất bại HTTP 200 không có chi tiết lỗi: chấp nhận nhãn hiện có là đủ tường minh
   (khuyến nghị, kèm ghi giới hạn), hay coi là chưa đủ?
4. Có sửa câu chữ §8.12 để tách rõ yêu cầu mức target và yêu cầu mức lượt thử không?

## 8. Sau khi duyệt

1. Ghi danh tính và thời điểm duyệt thực. Chép bản nháp vào `amendments/AMEND-2026-004.yaml`,
   điền `approved_by` và `approved_at_real`, rồi append dòng tương ứng vào
   `decisions/decision_log.jsonl`.
2. Chỉ triển khai nhánh kiểm lịch sử S44-004 (chỉ đọc): khóa đúng hash archive và bảng retrieval
   v3.1, kiểm từng target tới kết quả cuối, giữ cả hai event của target lặp.
3. Fixture phải chặn: sai hash, thiếu dòng mở đầu hoặc kết thúc, thiếu hoặc thừa target, và run
   mới thiếu WAL theo `attempt_id`.
4. Điểm dừng là báo cáo riêng cho S44-004. Không dựng lại inventory hay chạy stage production
   trong cùng lượt.

## 9. Tái lập

Từ gốc repository, Python 3.11 và PyArrow 23.0.0, dùng một thư mục đầu ra mới:

~~~powershell
$s = 'docs/audit/m1_pi_proposals_20261127/s44_004_reconcile.py'
$out = Join-Path $env:TEMP ('s44-004-' + [guid]::NewGuid())
python $s $archive $out
Get-FileHash "$out/s44_004_reconciliation.json"
~~~

SHA-256 kỳ vọng: `764ad2b0f4f66f40910bd4c8bbe778d4bddef56aa0081363954e035582842da3`. Script
kiểm hash của archive và của `retrievals.parquet` trước khi đọc, đọc mọi member trong bộ nhớ,
không giải nén ra đĩa, và không ghi đè đầu ra.
