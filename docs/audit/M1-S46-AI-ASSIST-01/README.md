# M1-S46-AI-ASSIST-01: review 60 bài hiệu chuẩn có AI hỗ trợ

Ngày lập: 2026-12-05. Trạng thái: công cụ `IMPLEMENTED`; có một bộ câu trả lời của Claude **đã xem bản 01 và 02** (không độc lập, xem mục 6 của [VAN_DE_CAN_KIEM_TRA.md](VAN_DE_CAN_KIEM_TRA.md)); có một bản AI ngoài không đọc được dự án (theo chủ dự án, xem [DOI_CHIEU_ai_ngoai_01.md](external/DOI_CHIEU_ai_ngoai_01.md); không ở định dạng của công cụ); chưa có phiếu người.

## Phê duyệt và phạm vi

- Yêu cầu của chủ dự án trong hội thoại ngày 05/12: "Tôi muốn AI hỗ trợ trong quá trình review (...) tôi sẽ đọc và phân xử hoặc đồng ý quyết định. (...) Tôi là người phê duyệt Hãy thực hiện".
- Căn cứ: D4 trong [DECISIONS_AND_HANDOFF.md](../M1-S46-DECISIONS-01/DECISIONS_AND_HANDOFF.md) cho phép người phân xử có AI hỗ trợ. Không thêm dòng vào decision log, không đổi quyết định nào.
- Chỉ áp dụng cho 60 bài hiệu chuẩn. AI chỉ tư vấn; người đọc toàn văn và quyết định. Gửi thủ công, không qua API; chỉ gửi nội dung bài công khai.
- Không dùng cho hàng đợi 4.952 bài. Không dùng làm gold, reviewer thứ hai hay số đo đồng thuận độc lập.
- Mọi phiếu làm theo cách này ghi `saw_ai_proposals_before_review=true` và tên các AI đã xem.

## Các bước

1. Dựng gói: `python scripts/stage46_ai_assist.py build` (ra 6 tệp trong `outputs/m1_s46_ai_assist_01/`).
2. Với mỗi AI: mở cuộc trò chuyện mới cho từng tệp, đính kèm tệp, nhắn "Làm đúng theo tệp đính kèm".
3. Lưu nguyên văn câu trả lời vào `responses/<tên model>/batch_01.txt` ... `batch_06.txt` trong thư mục này.
4. Tạo báo cáo: `python scripts/stage46_ai_assist.py report` (ra `BAO_CAO.md`).
5. Phân xử: `python scripts/review_stage46_interactive.py --limit 10 --proposals docs/audit/M1-S46-AI-ASSIST-01/responses`

Giữ kín `M1-S46-AI-CROSSCHECK-02` cho tới khi đủ 60 phiếu.

Ngày 05/12, theo yêu cầu của chủ dự án, bản 01 và 02 đã được đối chiếu thành [VAN_DE_CAN_KIEM_TRA.md](VAN_DE_CAN_KIEM_TRA.md). Người đã đọc tệp đó phải khai tiếp xúc cho cả 60 bài:

```powershell
python scripts/review_stage46_interactive.py --limit 10 --proposals docs/audit/M1-S46-AI-ASSIST-01/responses --exposed ((1..60) -join ",") --exposure-scope "Đã đọc đối chiếu AI bản 01, 02, lượt đọc lại của Claude (VAN_DE_CAN_KIEM_TRA.md) và AI ngoài 01"
```

Lệnh này thay lệnh ở bước 5. Khi chưa có câu trả lời mới trong `responses/` thì bỏ phần `--proposals ...`.

## Phiếu HTML (thay cho dòng lệnh phân xử)

1. `python scripts/stage46_adjudication_html.py build`, rồi mở `outputs/m1_s46_adjudication/phieu_phan_xu.html` bằng trình duyệt. Tệp chứa toàn văn bài báo nên chỉ để trên máy.
2. Mỗi bài: đọc, đánh dấu đã đọc, trả lời, bôi đen câu làm trích dẫn, bấm "Chốt bài này". Phiếu tự lưu trong trình duyệt; thỉnh thoảng bấm "Xuất kết quả (JSON)" để có bản sao.
3. Kiểm tra: `python scripts/stage46_adjudication_html.py import <tệp.json>` (không ghi gì).
4. Ghi vào phiếu: thêm `--apply`. Chỉ ghi các bài còn `DRAFT`; có một bài lỗi thì không ghi bài nào.

Mọi bài nhập từ phiếu này được ghi `saw_ai_proposals_before_review=true`.

Xem lại các bài xung đột: `python scripts/stage46_adjudication_html.py review <tệp.json>` đọc `xung_dot.json` cạnh tệp xuất và ghi `phieu_xem_lai.html` cùng chỗ. Tệp xuất từ trang này (`phan_xu_s46_v2.json`) có đủ 60 bài; nhập bằng lệnh `import` ở trên, phạm vi tiếp xúc ghi thêm là đã xem đối chiếu phiếu của Claude.

## Hash gói câu hỏi (SHA-256, 16 ký tự đầu)

| Tệp | Bài | Hash |
|---|---|---|
| batch_01.md | 01–10 | `8550a07ecc8278cf` |
| batch_02.md | 11–20 | `debb3b091a802ae8` |
| batch_03.md | 21–30 | `dcc7883a0f931246` |
| batch_04.md | 31–40 | `921abe76ae671761` |
| batch_05.md | 41–50 | `286fc388ab4cd47d` |
| batch_06.md | 51–60 | `dafac6c2634ca0f0` |
