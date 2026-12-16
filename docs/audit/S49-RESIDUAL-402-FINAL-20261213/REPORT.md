# Stage 4.9 · Đóng hàng đợi S49-RESIDUAL-402-v1

Chủ dự án xác nhận qua chat ngày 13/12/2026. [Sổ 402](../../../decisions/s49_residual_402_20261213.jsonl) có SHA-256 `e2cdbcab5c0b392813cf39a0518c4edd553e008ef1882e11120f9b5cbcd54c44`. Bản nộp gốc được lưu nguyên byte trong `outputs/m1_s49_residual_402_20261213/submission.jsonl`. Nhãn `assisted_preaudit_human_approved` ghi nhận phê duyệt theo lô. Giữ hai cảnh báo thời gian (4,93 giây/mục, cửa sổ 1.979,999 giây). Không dùng thời gian R01 để chứng minh duyệt tay độc lập.

| Nhóm | Cách ly | Sửa span | Tổng |
|---|---:|---:|---:|
| exception | 6 | 0 | 6 |
| mixed | 31 | 0 | 31 |
| repeat | 101 | 91 | 192 |
| verbatim | 53 | 120 | 173 |
| Tổng | 191 | 211 | 402 |

Chạy `python docs/audit/S49-RESIDUAL-402-FINAL-20261213/verify.py` để tái lập chỉ đọc. Đã đối chiếu chuỗi hash, từng claim A1, văn bản Stage 4.6, lát cắt, bốn sổ và tiền tố decision_log. Đủ 1.073 cặp ID và hash gốc duy nhất, 858 cách ly và 215 sửa. Sổ quyết định đã kiểm chứng. Stage 4.9 vẫn EXECUTED, chưa VERIFIED.

Hàm Production `claim_assertion` chạy riêng qua WSL cho 211 bản sửa, tất cả dùng cờ tường minh. #096/#162 (Bezos, former_1) và #348 (Holdheim) là NEGATED, giữ bằng chứng chấm dứt vai trò, không suy ra ngày kết thúc từ năm khởi kiện. Trong 208 ASSERTED có #379/#380 vì phủ định chỉ mô tả bản chất nhân vật. Không suy ra tư cách vào KG từ ASSERTED. Có 20 span khác lần khớp đầu, 1 verbatim khớp nhiều vị trí, 40 span thiếu chuỗi tên chính xác và 3 span dài hơn 500 ký tự. Các tín hiệu có thể giao nhau. Kiểm tra hash không chứng minh ngữ nghĩa từng câu.

## M1-S49-Q7-402 · HIGH · OPEN

- **Phạm vi và yêu cầu** — `docs/data_pipeline_spec.md:1331` yêu cầu cùng LogicalFactID, cha tường minh và bằng chứng S4 trước khi thu hồi. Giữ claim phủ định và nguồn.
- **Bằng chứng và tái hiện** — Đọc `src/kg_pipeline/stage_4_10_to_4_18_prod.py:1086–1161` với claim NEGATED hợp lệ theo thời gian. Khi LFID đang hoạt động, nhánh này tự lấy phiên bản mới nhất và tạo RETRACT mà không kiểm tra S4 tại nhánh. Nếu không có LFID hoạt động, chỉ tăng bộ đếm rồi bỏ qua. Đây là logic đã xác định qua đọc mã. Chưa biết ba ca có trùng LFID hoạt động trong Production hay không.
- **Sửa tối thiểu và hồi quy cần có** — Bảo toàn claim, chặn RETRACT nếu thiếu cha chỉ định, sai LFID hoặc thiếu S4. Kiểm thử cả ba ca âm, ca đủ điều kiện, không có fact trước và hai câu Youhug có cờ tường minh. Chưa sửa runner. Không bảo đảm có FactVersion, nhãn DECAY hay hai đồ thị giống nhau.
- **Chặn bàn giao** — Tạo phiên bản bàn giao mới bảo toàn ordinal V5 và quyết định riêng từng claim sửa. `claim_lineage` tại dòng 204–224 đòi nguồn đồng nhất cấp bản ghi. Kiểm chứng lại toàn bộ 3.126 bài trước khi xét mở 4.10. Chưa chạy 4.10 hay sửa A1/R2.
