# M2-B5.3 · Phần 1 · Sàng lọc suy luận trên panel chín chuyển tiếp

13/12/2026 · **Dev, IMPLEMENTED và TESTED. H1 xác nhận vẫn BLOCKED.**

[Quyết định D6–D10](../research_notes/M2-B5-20261213/D6-D10.md) · [Thiết kế đã lưu trước chạy](../research_notes/M2-B5-20261213/design.json) · [Mã mô phỏng](../scripts/m2_b5_inference.py) · [720 ô kết quả](../outputs/m2_b5_20261213/screen/summary.csv) · [Manifest](../outputs/m2_b5_20261213/screen/manifest.json) · [Hàng đợi M1](../docs/audit/S49-B5-TRIAGE-20261213/REPORT.md)

## Phán quyết tạm thời

Trong mô phỏng có phụ thuộc thời gian, chưa có phương pháp cho hệ số chéo bộ đồng thời đạt tỷ lệ bác bỏ ở 0 ≤ 5% + 2 MCSE và phát hiện ≥80% ở −0,02 RR. Ở kịch bản cú sốc hệ số độc lập, CV3J đạt 6,2% / 98,3% và lọt qua tiêu chí sàng lọc có dung sai Monte Carlo. Kết quả này không chứng minh size thực ≤5%. Không được chọn giả định độc lập theo kết quả thuận lợi. Không suy ra trần power lý thuyết từ các phương pháp đã thử.

### 1. Thiên lệch theo nguồn nhiễu

Mỗi số là trung bình 1.000 hệ số ước lượng, hiệu ứng cấu trúc đặt bằng 0. AA dùng điểm và RR mô phỏng cùng bộ. Chéo bộ dùng (AB + BA)/2. Pseudo dùng sai số checkpoint mô phỏng U thay cho X, ghép chéo. Đây là đại lượng thay thế trong mô phỏng, chưa tái tạo bộ pseudo-drift hình học của Production.

| Cơ chế MA(1) | AA | Chéo bộ | Pseudo chéo |
|---|---:|---:|---:|
| Tách nhiễu checkpoint ngay từ đầu | −0,0001 | −0,0001 | +0,0001 |
| Chung checkpoint trong mỗi bộ | +0,0037 | −0,0001 | +0,0002 |
| Chung checkpoint, ρ ≈ 0,50 | +0,0060 | ≈0,0000 | +0,0002 |
| Thêm nhiễu chung theo D ở cấp đồ thị | +0,0110 | +0,0072 | +0,0001 |

Trong kịch bản cuối, pseudo gần 0 vẫn đi cùng hệ số chéo +0,0072. Đối chứng chỉ mang U không phát hiện được thành phần chung theo D. Cần kiểm tra đối chứng chia sẻ đúng cơ chế nhiễu đang nghi ngờ. Không trừ pseudo mặc định. Xem nguyên lý [đối chứng âm của Lipsitch và cộng sự](https://pmc.ncbi.nlm.nih.gov/articles/PMC3053408/).

Cùng checkpoint với MA(1), tỷ lệ bác bỏ Webb ở 0 của AA là 21,1%, chéo bộ 19,1%, và chéo bộ ở kịch bản sạch 17,9%. Thiên lệch hệ số giảm nhưng kích thước kiểm định vẫn sai. Không đối chiếu 21,1% trực tiếp với 43,23% của B4 vì mô hình sinh, thang X và mức nhiễu đã đổi.

### 2. Sai số loại I và khả năng phát hiện

Mỗi ô ghi **tỷ lệ bác bỏ ở 0 / tỷ lệ phát hiện ở −0,02**, đơn vị %. Ước lượng chéo bộ, trọng số đều từng hàng. Các cột đòn bẩy cao có trung bình 44,9% biến thiên X ở bốn truy vấn, so với 0,5% ở hai cột đầu. ρ trung bình xấp xỉ 0,80. P90–P10 của phần dư X lần lượt là 2,594 và 1,913 đơn vị SD.

| Phương pháp | MA(1) | MA(3) | Đòn bẩy cao MA(1) | Đòn bẩy cao MA(3) |
|---|---:|---:|---:|---:|
| CV3J | 14,3 / 95,7 | 27,8 / 92,9 | 12,5 / 96,8 | 26,2 / 93,6 |
| IM-3 | 6,3 / 47,2 | 8,8 / 46,1 | 5,6 / 35,0 | 7,8 / 36,1 |
| IM-4 | 5,6 / 55,1 | 9,0 / 54,1 | 6,1 / 52,8 | 9,3 / 52,4 |
| Webb | 19,1 / 98,5 | 32,2 / 96,1 | 15,4 / 98,7 | 29,2 / 95,0 |
| Fixed-b L1 | 24,0 / 99,0 | 39,3 / 96,3 | 18,6 / 98,2 | 31,9 / 95,2 |
| DWB L1 | 15,6 / 93,4 | 26,4 / 91,6 | 11,7 / 95,3 | 22,9 / 91,6 |
| Fixed-b L2 | 23,1 / 97,5 | 36,1 / 94,2 | 16,5 / 96,7 | 28,7 / 91,7 |
| DWB L2 | 9,8 / 71,8 | 16,6 / 68,9 | 9,3 / 77,2 | 16,0 / 73,1 |

IM-4 có MCSE khoảng 0,73 điểm phần trăm ở mức 5,6% và 1,57 điểm ở mức 55,1%. Độ bao phủ tham chiếu ở −0,02 là 94,3% với MA(1), 91,8% với MA(3). IM-4 là ứng viên độ nhạy. DWB L2 ở MA(1) vẫn bác bỏ quá mức. Cả nhóm MA(3) lẫn nhóm thưa MA(1) chưa cho cơ sở mở H1.

**Trọng số đều theo thời gian.** IM-4 ở MA(1) cho 5,6 / 55,2%, ở MA(3) cho 8,9 / 53,8%. Trong kịch bản đòn bẩy cao MA(1), hệ số chéo trung bình chuyển từ −0,0199 lên −0,0155 khi đổi trọng số. Cần xem đây là phép phân tích độ nhạy vì hai cách lấy trung bình có thể đổi đại lượng dưới dị biệt hoặc phi tuyến.

### 3. Phạm vi mô phỏng

- Dùng đúng ba mảng query, time, head đã băm từ B3, gồm 23.492 hàng, 6.294 truy vấn. Không đọc điểm QA thật, RR, H1/H2/H3a hoặc chạy KGE. T05→T06 và T07→T08 vẫn bị cấm truy cập kết quả. Mọi RR là hỗn hợp hạng 1 và 10 do mô phỏng sinh.
- Có 1.000 khối với chín kịch bản, năm cách ghép, hai hiệu ứng và tám phương pháp. 720.000 dòng kết quả logic, mỗi dòng có kiểm định tại 0 và tại tham chiếu. Không có thống kê thiếu. Chỉ có 1.000 lượt độc lập mỗi ô. Các phương pháp trong cùng khối dùng chung số ngẫu nhiên. Các tỷ lệ ở AA có nhiễu chung hoặc kịch bản graph không phải size tại hệ số quan sát bằng 0.
- X được chuẩn hóa RMS sau FE từ √ρ D + √(1−ρ) U. D tiềm ẩn và U từng bộ độc lập trong cơ chế sai số cổ điển. Thành phần đáp ứng dùng D cắt tại ±3 để giữ xác suất hợp lệ, chuẩn hóa theo hiệp phương sai với √ρ D. Hệ số mục tiêu theo SD **quan sát** được giữ cố định theo thiết kế. Vì thế kịch bản ρ thấp không đo trực tiếp mức mất power của cùng một hiệu ứng tiềm ẩn. Với giả định cổ điển, −0,02 trên SD tiềm ẩn tương ứng khoảng −0,0179 và −0,0141 trên SD quan sát khi ρ bằng 0,8 và 0,5. Phần 2 cần kiểm tra cả hai đơn vị. Không ngoại suy công thức này cho rank, cắt ngọn hay nhiễu tương quan nếu chưa kiểm tra.
- MA(1), MA(3) là giả định thử sức chịu đựng. Chưa ước lượng ACF thật từ chín mốc. Các mảng incidence không chứa pseudo-drift. Không mở panel QA để tìm ACF. Chưa có MDE80, kết quả thực tế cho A1/B1/B2 hay phán quyết cuối D10.
- Webb và DWB dùng 399 lượt rút, cùng vector trọng số giữa hai hướng. Tái khử FE trong phép nhân cụm bằng đồng nhất thức chiếu tuyến tính. Kiểm định chéo hạn chế cả hai hệ số thành phần ở cùng giá trị theo giả định đối xứng. Hiệu chéo trừ pseudo dùng bootstrap đã định tâm không áp đặt ràng buộc đồng thời. CV3J và IM khớp lại cả hai hướng trên cùng mẫu con. IM-3 dùng [1–3,4–6,7–9], IM-4 dùng [1–2,3–4,5–6,7–9]. [Ibragimov–Müller](https://www.princeton.edu/~umueller/BehrensFisher.pdf) đòi hỏi căn cứ độc lập giữa các nhóm.
- DWB dùng Kᵢⱼ = max(0,1−|i−j|/(L+1)) cho cả hiệp phương sai trọng số Gaussian và phương sai của tổng điểm theo thời gian. [Shao 2010](https://www.tandfonline.com/doi/abs/10.1198/jasa.2009.tm08744) là cơ sở cho thử nghiệm. Fixed-b HAC dùng cùng kernel với b = (L+1)/9. Mô phỏng giới hạn cầu Brown 60.000 lần trên lưới 900 cho mốc hai phía 2,6051 và 2,9294 theo [Kiefer–Vogelsang](https://www.ssc.wisc.edu/~bhansen/718/KieferVogelsang.pdf). Đây là xấp xỉ tiệm cận, chưa có bảo đảm hữu hạn chín mốc.

### 4. M4-B5-001 · HIGH · IMPLEMENTED và TESTED

Tại [TWFE](../src/statistics/two_way_fixed_effects.py#L168), thống kê gốc không xác định phải dừng WCB. Trước sửa, mô hình khớp tuyệt đối với hệ số 0 và 1 trả t lần lượt NaN, +∞ và cùng p = 0,0001 ở 9.999 lượt rút. Nguyên nhân xác định là phép chia SE bằng 0 rồi so sánh với t gốc không hữu hạn. [Kiểm thử tái hiện](../tests/test_m4_two_way_fe.py) có sáu ca thất bại trước sửa. Bản vá chia có điều kiện, từ chối SE không hữu hạn hoặc ≤10⁻¹² và t không hữu hạn trước rút. Runner hiện có bắt ValueError thành DEGENERATE. Không thay quy ước mẫu bootstrap bên trong runner cũ. Chưa xác định ảnh hưởng lên các kết quả lịch sử và không sửa chúng.

Mã TWFE cũ tại Git bc161ffd có SHA-256 `c560edc820505cc8e7604ceb8d3578b47e05756cc5386fcd6c492a03d0c43e22`. Các verifier B3/B4 so mã làm việc với phiên bản cũ sẽ phát hiện thay đổi. Để tái lập phải dùng mã đã ghi trong từng manifest ở bản sao riêng. Không sửa băm cũ.

### 5. Tái lập và kiểm tra

WSL2, Python 3.11.18, NumPy 2.2.6. Chạy trong thư mục gốc. Tệp outputs được giữ cục bộ. Bộ đọc lại chỉ kiểm đợt gốc đã băm. Lượt chạy mới phải dùng đích mới.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src:.
python -B research_notes/M2-B5-20261213/verify.py outputs/m2_b5_20261213/screen outputs/m1_s49_b5_triage_20261213
python -B scripts/m2_b5_inference.py outputs/m2_b5_repeat/screen
python -B -m pytest -p no:cacheprovider -q --tb=short -W error::RuntimeWarning tests/scientific/ tests/test_m4_two_way_fe.py tests/test_h1_stats_calibration.py tests/test_drift_crossfit.py tests/test_hard_invariants.py tests/kg_pipeline/test_stage_4_10_to_4_18_prod.py --basetemp=/tmp/m2b5-verification-1312
ruff check --no-cache .
```

[Kiểm thử B5](../tests/scientific/test_m2_b5.py) so với hồi quy biến giả có trọng số, khớp lại từng nhóm, Webb chuẩn và DWB tính trực tiếp hai hướng. 157 kiểm thử chọn lọc đạt với RuntimeWarning là lỗi. Ruff toàn kho đạt. [Bộ đọc lại](../research_notes/M2-B5-20261213/verify.py) kiểm tra sổ quyết định, băm, 720 ô, hệ số đối chiếu và hàng đợi M1. Mốc fixed-b và 10 khối đầu tái chạy trùng từng byte. Chưa lặp độc lập toàn bộ 1.000 khối.
