# 4.11 R0–R2 · Kiểm tra trước phân xử · 14/12/2026

**Dừng ở R2.** Chưa chạy Production 4.11, chưa mở R3. Không sửa 4.9, 4.10, cấu hình C6 hay trạng thái Q7. [Sổ quyết định](../../../decisions/decision_log.jsonl) ghi s411_d11_d13_readiness_20261214. Tệp mới được tạo khi cây Git có thay đổi.

## R0 · D11

Giữ nguyên thời gian và nguồn gốc sổ tiền kiểm toán Codex, chủ dự án phê duyệt theo lô. [Sổ bổ sung](../../../decisions/s411_d11_review14_20261214.jsonl) nối theo ID, hash đề xuất và hash trích dẫn. R01/02/03/05/07/09 chưa xác lập vai trò hiện hành. R06/08/10/14 thiếu bằng chứng. R04/11/12/13 chấp nhận liên kết học thuật. Tổng 71 SUPPORTED, 47 PAST_ROLE, 22 UNSUPPORTED, 6 ACTIVE_TENURE_NOT_ESTABLISHED. Sự kiện thành lập có thời điểm hoặc đồng sáng lập kèm cựu CEO chưa chứng minh vai trò hiện hành. Danh xưng sáng lập đồng vị không kèm dấu hiệu rời chức được tiếp tục xét. Không dùng nhãn phán quyết như danh sách ngoại lệ trong luật.

## R1–R2 · D12

[Luật](../../../src/kg_pipeline/role_scope.py) · [Kiểm thử](../../../tests/kg_pipeline/test_role_scope.py) · [Kiểm toán](audit.py) · [Lần đầu](../../../outputs/m1_s411_r2_20261214/summary.json) · [v2](../../../outputs/m1_s411_r2_20261214_v2/summary.json)

Đối chiếu ID của toàn bộ 11.209 hàng thời gian và 11 quan hệ với 4.9. Chỉ chấm thử hai quan hệ nhân sự. Chỉ áp dụng khi temporal_eligible và ASSERTED. So với tiếp tục xét C6 theo lựa chọn 1, lựa chọn 2 chuyển sang PENDING_REVIEW nếu thuộc tính former* hoặc historical, sau đó xét dấu hiệu cục bộ trong span cho các ca còn lại. Thiếu chuỗi tổ chức chỉ là cờ. Không tự đặt valid_to, tạo sự kiện hoặc thu hồi. Đơn vị là claim, không suy số cạnh KG.

| Quan hệ | Tổng | Giữ lại từ trước do Q7 | Bậc 1 | Bậc 2 | Tiếp tục xét C6 | Thiếu chuỗi tên tổ chức |
|---|---:|---:|---:|---:|---:|---:|
| works_at | 2963 | 79 | 67 | 91 | 2726 | 388 |
| is_CEO_of | 1402 | 39 | 26 | 0 | 1337 | 212 |

76 works_at có tenure quá khứ gồm 67 ASSERTED, 7 NEGATED và 2 HEDGED. 31 CEO có 26 ASSERTED và 5 NEGATED. Trong 91 ca Bậc 2 có 81 dấu hiệu vai trò quá khứ và 10 ca chưa xác lập vai trò hiện hành. Đã giữ riêng bản đầu và mã trong baseline. V2 bổ sung nhận diện danh sách tổ chức và các biến thể chức danh. 18 kiểm thử qua, Ruff sạch. IMPLEMENTED / TESTED, đã chạy chẩn đoán chỉ đọc trên dữ liệu thật.

**Giới hạn.** Trên tập phát triển, phát hiện 37/47 vai trò quá khứ (13 cấu trúc + 24 cục bộ), 2/6 ca chưa xác lập, không chặn 71 ca được hỗ trợ. Các ca chưa phát hiện gồm R02/05/07/09 và các số mẫu 20, 25, 33, 40, 56, 61, 65, 67, 69, 77. Độ dài span, viết tắt tên người, thiếu tổ chức và cấu trúc phối hợp hạn chế luật. Cả 22 UNSUPPORTED đều qua riêng bộ lọc vai trò. Không dùng kết quả này để đảo phán quyết D11, tự động nhận claim hoặc thay kiểm tra bằng chứng. Trước R4 cần định tuyến riêng các ca đã phân xử thiếu căn cứ và xử lý bất đồng. Chưa chứng minh độ chính xác ngoài mẫu.

## D13 · Thiết kế chưa lấy mẫu

72 claim V5 từ các bài ngoài 134 bài phát triển, tối đa một claim mỗi bài. Theo sổ, 36 chặn Bậc 2 và 36 tiếp tục xét, ưu tiên lấy nhánh chặn trước vì ít bài. Mỗi nhánh nhắm 12 works_at trong khung, 12 ngoài khung và 12 CEO, chia lại phần thiếu trong cùng nhánh theo thứ tự xác định. Chưa rút mẫu. Có 40/6/0 claim trong ba tầng bị chặn trên 40 bài riêng biệt, 552/1819/1232 claim ở nhánh tiếp tục. Không ước lượng được lỗi chặn nhầm Bậc 2 của CEO. Không dùng tỷ lệ thô 72 ca để suy rộng toàn corpus. Khóa phiên bản trước khi lấy mẫu, che kết quả luật khi duyệt. R4 cần đọc trực tiếp claims_temporal.parquet cho 11 quan hệ và giữ đối chứng lựa chọn 1. Chưa có phê duyệt Production.
