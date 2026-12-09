# AMEND-2026-004 · Phiếu trình PI

> Cập nhật 2026-11-28: hai quyết định đã được PI phê duyệt trực tiếp trong phiên thực thi, ghi nhận lúc `2026-11-28T10:43:45+00:00`. Xem [amendment chính thức](../../../amendments/AMEND-2026-004.yaml) và [báo cáo kiểm chứng](../S44-004/REPORT.md). Phần PROPOSED bên dưới giữ nguyên như hồ sơ trình ngày 27/11.


**Trạng thái PROPOSED.** Đề nghị công nhận S44-004 ở mức HISTORICAL_TARGET_LEVEL cho riêng các target trong plan v3.1 gắn với archive và bảng retrieval đã khóa hash trong bản nháp YAML.

Cả 5.270 target có kết quả cuối, gồm 5.210 thành công và 60 thất bại. Có 5.271 dòng kết quả vì một target thất bại được ghi hai lần. Cả 27 log khớp plan và có header/footer. Phạm vi bằng chứng còn ba giới hạn: 14 event retry thiếu kết quả từng lần thử, run dừng trước khi ghi log có thể không quan sát được, và 7 failure HTTP 200 thiếu chi tiết lỗi.

Quy tắc acquisition_success_v2 đã đạt IMPLEMENTED / TESTED. Đối chiếu chỉ đọc giữ 5.210 retrieval thành công và chặn 61 failure. Eligibility giảm 20 blob, 45 state, 4 cạnh và 6 body variant. Số claim và FactVersion đủ điều kiện lần lượt giữ ở 1.865 và 1.803. Đây là kết quả phép nối trên artifact lịch sử; chất lượng nội dung và thời gian của các dòng cần được kiểm chứng riêng. [Báo cáo tác động](../S44-V31-002/REPORT.md) · [Kết quả từng retrieval](../S44-V31-002/comparison.json), SHA-256 d4b84eb8bd5f2b44d12c66eb25d18a7384d558416081afa55b4954501c947aaa.

**Hai quyết định đề nghị PI biểu quyết riêng**

1. **Điều kiện đầu vào khoa học cho mọi run — PROPOSED.** Duyệt quy tắc có phiên bản `acquisition_success_v2`: một retrieval đủ điều kiện strict khi có đủ provenance và có bằng chứng thu thập thành công. Outcome thất bại, thiếu hoặc mâu thuẫn phải chặn eligibility và giữ retrieval cùng lý do để kiểm toán. Quy tắc đã đạt IMPLEMENTED / TESTED. Khi PI duyệt, ghi quyết định ngữ nghĩa riêng vào `decisions/decision_log.jsonl` với phạm vi, phiên bản, căn cứ và thời điểm duyệt thực. Đối chiếu v3.1 là phép đọc lại trên artifact bất biến.
2. **S44-004 cho v3.1 — PROPOSED.** Duyệt nhãn `HISTORICAL_TARGET_LEVEL` cho riêng plan và archive v3.1 đã khóa hash, kèm ba giới hạn nêu trên. Mỗi run thu thập mới tiếp tục cần WAL theo attempt_id. Ghi kết quả biểu quyết riêng cho AMEND-2026-004. Gate A, G1/G2 và Stage 4.4 production đang BLOCKED.

Sau khi PI duyệt, ghi danh tính và thời điểm duyệt thực, hoàn tất amendment chính thức và kiểm nhánh lịch sử trên fixture: thiếu footer, thiếu hoặc thừa target, sai hash và run mới thiếu WAL đều phải chặn. Đối chiếu số target phân biệt và kết quả cuối; giữ cả hai dòng của target lặp.

[Bản nháp YAML](AMEND-2026-004_S44-004_DRAFT.yaml) · [Phụ lục giải trình](S44-004_AMENDMENT_GIAI_TRINH.md) · [Đối soát plan và log](s44_004_reconciliation.json)
