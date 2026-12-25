# P3.5a-R · Một cặp đánh giá có đủ khi cơ chế xung thay đổi?

21/12/2026 · [Thiết kế](../research_notes/M2-P35AR-20261221/design.md) · [Đăng ký](figures_c/p35ar_20261221/registration.json) · [Manifest](figures_c/p35ar_20261221/analysis/manifest.json) · [Kết quả đầy đủ](figures_c/p35ar_20261221/analysis/metrics.csv) · [Chênh lệch ghép cặp](figures_c/p35ar_20261221/analysis/contrasts.csv)

**Mô hình F17 của P3.5a giữ được khả năng xếp hạng khi drift mạnh, đã biết cấu hình và xuất hiện riêng với xung. Ngưỡng báo động cũ kém ổn định hơn.** Khi chưa biết cấu hình drift và drift xuất hiện cùng xung, AUROC của mô hình nguồn chỉ còn 0,4662–0,6032 trên bốn miền với 23 ID bậc cao. Khớp lại bộ phân loại trên dữ liệu tổng hợp cùng miền đưa AUROC lên 0,7835–0,7891. Chưa có căn cứ dùng bộ phân loại đóng băng để loại khối hoặc điều chỉnh phép đo trên KG.

## Phát hiện chính

1. **Tái hiện điểm mốc.** Ở 23 ID bậc cao, drift đồng đều 40%, Δ = 0,40, F17 nguồn đạt AUROC 0,9998 trên seed mới với luật sinh cũ. Khi hai lớp dùng cùng nền, AUROC còn 0,9983 ở xung nhị phân và 0,9846–0,9953 ở ba phép thử độ bền khác nếu xung và drift tách riêng. Tuy vậy, FPR của ngưỡng cũ tăng từ 4,91% lên 16,13% ở xung Gaussian trơn.
2. **Đổi hình dạng xung làm thay đổi cả xếp hạng lẫn báo giả.** Với hỗn hợp 81 cấu hình và 23 ID bậc cao, khi tách riêng xung và drift, AUROC nguồn giảm từ 0,9965 xuống 0,7645 với xung Gaussian trơn (chênh −0,2320 ± 0,0013). Cùng ngưỡng huấn luyện cũ, 56,44% khối chỉ có xung bị báo là có drift. Dùng ba mức biên độ cho FPR 36,35%. Lớp âm được giữ nguyên giữa hai bài toán trong từng miền, nên FPR nguồn cũng giống nhau.
3. **Khi xung và drift cùng xuất hiện, biết cấu hình drift có lợi lớn.** Với xung Gaussian trơn và 23 ID bậc cao, sau khớp lại, AUROC là 0,9977 ở điểm mốc nhưng chỉ 0,7889 trên hỗn hợp. Trên hỗn hợp, TPR sau khớp lại là 44,31% tại FPR 5,08%. Mô hình nguồn cho TPR 52,46% tại FPR 56,44%. Hai TPR này ứng với mức báo giả rất khác nhau. Với 13 ID, AUROC nguồn và khớp lại tương ứng là 0,4547 và 0,7761 trên hỗn hợp cùng xung Gaussian trơn.
4. **Kurtosis không giải thích toàn bộ kết quả.** Trên hỗn hợp với 23 ID, nhiễu Student-t₅ và hai lớp tách riêng, kurtosis đơn theo dấu học từ nguồn đạt 0,5349. F6 đạt 0,9364, F17 đạt 0,9485 và F16 bỏ kurtosis đạt 0,9689 (F17−F16 = −0,0203 ± 0,0006). Khi drift đi cùng xung Gaussian trơn, cả F6, F16 và F17 nguồn đều dưới 0,5. Bỏ riêng kurtosis chưa giải quyết được vấn đề chuyển miền.

## Cách đọc

- **Nguồn** là bộ phân loại khớp một lần cho từng cỡ, tập đặc trưng và bài toán drift bằng các hàng train đã lưu của P3.5a. Giữ nguyên chuẩn hóa, 256 mốc RBF, hệ số và ngưỡng khi chuyển miền. **Khớp lại** dùng 128 lần lặp đầu của chính miền đích. Cả hai chấm trên cùng 128 lần lặp mới còn lại. Không chọn mô hình theo kết quả test.
- **Tách riêng** so sánh drift đơn thuần (dương) với xung đơn thuần (âm). **Cùng khối** so sánh drift cộng xung với chính xung đó khi không có drift. Mỗi hàng chỉ quan sát một cặp đánh giá sau sáu cặp hiệu chuẩn. Mô hình không nhận hai hàng ghép cặp cùng lúc.
- Đối chứng P3.5a dùng nền `none` ở lớp dương và `local` ở lớp âm. Các miền mới giữ cùng nền cho cả hai lớp. Xung Gaussian trơn thay mặt nạ nhị phân bằng hàm Gaussian theo khoảng cách với biên độ nửa chuẩn. Nhánh ba mức giữ cung và thay biên độ. Cả hai giữ moment bậc hai của phần xung trước chặn. Nhánh Student-t₅ thay nhiễu riêng ở cả bảy cặp, giữ phương sai bằng 1.
- Mỗi cỡ và mỗi lớp có 49.152 khối test. Số 13 và 23 là số ID bậc cao lồng nhau. Hỗn hợp phân một trong 81 cấu hình dương cho mỗi khối, 606–607 khối mỗi cấu hình trong mỗi nửa. Đây là kiểm tra tổng hợp, không phải 81 ước lượng riêng. Đặc trưng dương lưu từ P3.5a có độ chính xác FP32, được chuyển sang FP64 trước khi học. Đặc trưng mới, mô phỏng và phép tính phân loại dùng FP64.
- Bảng ghi trung bình AUROC theo 128 lần test. Δ là khớp lại trừ nguồn, kèm một sai số Monte Carlo ghép cặp (MCSE), có điều kiện trên mô hình đã học. TPR và FPR dùng ngưỡng phân vị 95% lớp âm **train**. FPR test có thể khác 5%. AUROC gần 0,5 thể hiện khả năng xếp hạng yếu của mô hình đã thử trong miền đó. Không đảo dấu sau khi xem test.

## Kết quả F17_nocorr với RBF

### Drift đồng đều 40%, Δ = 0,40

| Miền | Drift và xung | Nguồn 13 | Nguồn 23 | Khớp lại 23 | Δ AUROC ± MCSE, 23 | TPR / FPR nguồn, 23 |
|---|---|---:|---:|---:|---:|---:|
| P3.5a, seed mới | Tách riêng | 0,9996 | 0,9998 | 0,9998 | +0,0000 ± 0,0000 | 99,94% / 4,91% |
| Cung nhị phân | Tách riêng | 0,9970 | 0,9983 | 0,9990 | +0,0008 ± 0,0001 | 99,37% / 4,91% |
| Cung nhị phân | Cùng khối | 0,7993 | 0,7634 | 0,9958 | +0,2324 ± 0,0015 | 25,36% / 4,91% |
| Gaussian trơn | Tách riêng | 0,9919 | 0,9947 | 0,9996 | +0,0049 ± 0,0002 | 99,37% / 16,13% |
| Gaussian trơn | Cùng khối | 0,7625 | 0,7443 | 0,9977 | +0,2534 ± 0,0014 | 59,86% / 16,13% |
| Ba mức biên độ | Tách riêng | 0,9935 | 0,9953 | 0,9995 | +0,0043 ± 0,0002 | 99,37% / 15,07% |
| Ba mức biên độ | Cùng khối | 0,7140 | 0,6965 | 0,9964 | +0,2999 ± 0,0015 | 43,56% / 15,07% |
| Nhiễu Student-t₅ | Tách riêng | 0,9801 | 0,9846 | 0,9977 | +0,0131 ± 0,0004 | 95,39% / 4,50% |
| Nhiễu Student-t₅ | Cùng khối | 0,7987 | 0,7471 | 0,9953 | +0,2482 ± 0,0017 | 20,61% / 4,50% |

### Hỗn hợp 81 cấu hình drift

| Miền | Drift và xung | Nguồn 13 | Nguồn 23 | Khớp lại 23 | Δ AUROC ± MCSE, 23 | TPR / FPR nguồn, 23 |
|---|---|---:|---:|---:|---:|---:|
| P3.5a, seed mới | Tách riêng | 0,9954 | 0,9965 | 0,9966 | +0,0001 ± 0,0000 | 99,37% / 5,01% |
| Cung nhị phân | Tách riêng | 0,9827 | 0,9868 | 0,9905 | +0,0037 ± 0,0001 | 95,34% / 5,01% |
| Cung nhị phân | Cùng khối | 0,5762 | 0,6032 | 0,7867 | +0,1835 ± 0,0013 | 9,96% / 5,01% |
| Gaussian trơn | Tách riêng | 0,7491 | 0,7645 | 0,9314 | +0,1669 ± 0,0013 | 95,34% / 56,44% |
| Gaussian trơn | Cùng khối | 0,4547 | 0,4662 | 0,7889 | +0,3227 ± 0,0014 | 52,46% / 56,44% |
| Ba mức biên độ | Tách riêng | 0,8617 | 0,8772 | 0,9606 | +0,0834 ± 0,0010 | 95,34% / 36,35% |
| Ba mức biên độ | Cùng khối | 0,4830 | 0,5005 | 0,7835 | +0,2830 ± 0,0014 | 34,83% / 36,35% |
| Nhiễu Student-t₅ | Tách riêng | 0,9431 | 0,9485 | 0,9824 | +0,0339 ± 0,0006 | 78,57% / 3,18% |
| Nhiễu Student-t₅ | Cùng khối | 0,5571 | 0,5815 | 0,7891 | +0,2075 ± 0,0014 | 6,39% / 3,18% |

Các số được làm tròn. [metrics.csv](figures_c/p35ar_20261221/analysis/metrics.csv) lưu cả hai cỡ, ngưỡng riêng, AUROC theo lần lặp, AUROC gộp và sai số Monte Carlo. [contrasts.csv](figures_c/p35ar_20261221/analysis/contrasts.csv) dùng cùng mẫu test để tính chênh lệch. F6 gồm sáu đặc trưng vị trí và đuôi. F16 dùng F17 bỏ kurtosis. Cả ba đều không dùng tương quan với log độ lệch chuẩn.

## Kiểm chứng độc lập

- **IMPLEMENTED / TESTED.** Kernel CUDA C++ FP64 với Philox, sáu cặp hiệu chuẩn và đặc trưng EB_smyth kế thừa P3.5a. Trên seed thử, 16 khối đối chiếu NumPy có sai số tuyệt đối tối đa 1,18 × 10⁻¹⁴ (làm tròn lên), batch 8 và 16 giống từng byte. Kiểm thử điểm hòa hoàn toàn cho AUROC 0,5.
- **EXECUTED.** RTX 2050 sm_86, NVRTC 12.9, driver 621.14, NumPy 2.2.6 và Python 3.12.10. Lượt sinh và trích đặc trưng trên GPU mất 95,98 giây, kể cả ghi 16 tệp, sau bước kiểm tra đăng ký và biên dịch. Mức VRAM toàn thiết bị cao nhất lấy mẫu là 893,18 MB. Phân tích bằng NumPy FP64 trên CPU mất 268,65 giây theo manifest. Hai thời gian này không bao gồm toàn bộ bước kiểm chứng.
- **VERIFIED trên mô phỏng.** Đối chiếu SHA-256 của 44 đầu vào và 27 tệp đầu ra, gồm 16 tệp thô. [Tái tạo NumPy](figures_c/p35ar_20261221/replay.json) khớp 256 khối lấy mẫu, mỗi khối 18 trường hợp × 18 đặc trưng, sai số tuyệt đối tối đa 4,27 × 10⁻¹⁴ (làm tròn lên). Đối chiếu nhánh gốc với mã tham chiếu P3.5a. Hai cách tính AUROC khớp trên mọi lần test. Đã tính lại 288 dòng kết quả và 416 dòng chênh lệch từ số liệu theo lần lặp. Kiểm tra bổ sung bằng bộ phân loại gốc và so từng cặp điểm cho Gaussian trơn ở 23 ID, điểm mốc 40%, khớp AUROC nguồn 0,99472454 và 0,74427801.

## Giới hạn và quyết định

Xung được ép ở lớp âm. Kết quả không ước lượng tần suất xung trên KG. Xung trơn đổi cả hình dạng lẫn phân bố biên độ. Không thể quy toàn bộ mức giảm cho một đặc trưng hay cho riêng hình dạng. Nhiễu Student-t₅ chỉ thay thành phần riêng, không thay nhiễu chung. Mức tăng sau khớp lại giả định có dữ liệu gán nhãn từ miền đích. Kết quả chưa xác lập giới hạn nhận diện lý thuyết. Dừng tại P3.5a-R, ưu tiên hoàn tất G2. Nếu P3.5b được phê duyệt riêng, nên giữ bài toán xung và drift đồng thời, kèm hỗn hợp cấu hình, để đo giá trị tăng thêm của nhiều cặp đánh giá.

## Tái lập và phạm vi

[Mã CUDA](../research_notes/M2-P35AR-20261221/stress.cu) · [Runner](../research_notes/M2-P35AR-20261221/stress_run.py) · [Đối chiếu CPU](../research_notes/M2-P35AR-20261221/audit.py) · [Phân loại và chấm điểm](../research_notes/M2-P35AR-20261221/score.py) · [Biên nhận từng tệp](figures_c/p35ar_20261221/raw/receipts.jsonl)

Đăng ký cục bộ lúc 12:32:38 UTC+7 ngày 21/12/2026, bắt đầu lúc 12:33:03. SHA-256 đăng ký `9d8dc6c664b793103118ddb81368fd4c51b5a57e5d8158d1ba6f1fbe34819ba5`. Commit `c67cf45506764fc2a6d5036a80546eeeaca71dc7`, cây làm việc có thay đổi. Dùng đúng các tệp theo hash đăng ký. Chạy PowerShell từ gốc bản sao riêng có sẵn các phụ thuộc của P3.5a và chưa có thư mục đầu ra P3.5a-R. Dùng mã đăng ký mới trong bản sao, giữ nguyên lần chạy gốc.

```powershell
$env:PYTHONPATH="$PWD\.cache\gpu12\deps;$PWD\.cache\p3-deps;$PWD\.cache\p2-deps;$PWD\research_notes\M2-P3SHOCK-20261220;$PWD\research_notes\M2-P3C-20261220;$PWD\research_notes\M2-P35A-20261221"
$env:CUDA_PATH="$PWD\.cache\gpu12\deps\nvidia\cuda_nvrtc"
$env:PATH="$env:CUDA_PATH\bin;$env:PATH"
$env:OPENBLAS_NUM_THREADS="1"
$env:CUDA_CACHE_DISABLE="1"
$env:PYTHONPATH="$PWD\research_notes/M2-P35AR-20261221;$env:PYTHONPATH"
$dir="research_notes/M2-P35AR-20261221"
python -B "$dir/audit.py" test
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
$token = python -B "$dir/stress_run.py" register
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
python -B "$dir/stress_run.py" run $token
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
python -B "$dir/audit.py" $token
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
python -B "$dir/score.py" $token
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
```

Dữ liệu và mô hình đều thuộc phạm vi mô phỏng. Kết quả phân loại cấp khối không đánh giá độ chính xác định vị từng thực thể, không thay CI Wilson theo D6 và không chứng nhận G3. Không huấn luyện KG, không mở T07 hay tập khóa, không thay D6–D10. G2 vẫn chờ chấm kép và phân xử.
