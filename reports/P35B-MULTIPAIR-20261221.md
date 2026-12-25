# P3.5b · Phát hiện drift khi mọi cặp đánh giá đều có xung

21/12/2026 · [Thiết kế](../research_notes/M2-P35B-20261221/design.md) · [Đăng ký](figures_c/p35b_20261221/registration.json) · [Manifest](figures_c/p35b_20261221/analysis/manifest.json) · [Kết quả](figures_c/p35b_20261221/analysis/metrics.csv) · [Chênh lệch](figures_c/p35b_20261221/analysis/contrasts.csv)

**Kết luận chính.** Khi học riêng bộ phân loại cho từng số cặp và cơ chế xung, AUROC trung bình tăng qua từng bước 1 → 2 → 3 → 6 ở cả tám tổ hợp cỡ nhóm và cơ chế trong hỗn hợp 81 cấu hình. Với 23 ID bậc cao, tăng từ 3 lên 6 cặp đem lại thêm 0,0272–0,0294 AUROC. Ở 6 cặp, độ nhạy đạt 57,00–60,46% tại tỷ lệ báo sai 4,90–5,27%. Vẫn còn khoảng 4 trên 10 khối có drift bị bỏ sót.

**Giới hạn chuyển miền.** Khi chuyển cả mô hình và ngưỡng từ xung cung nhị phân sang Gaussian trơn, tỷ lệ báo sai ở 6 cặp lên tới 42,77%. Nhiều cặp giúp nhận diện drift trong miền đã học nhưng chưa bảo đảm hiệu chuẩn khi cơ chế xung thay đổi.

## Thiết kế và cách đọc

Mỗi khối có sáu cặp hiệu chuẩn sạch và sáu cặp đánh giá. Cặp đánh giá thứ nhất làm mốc. K = 2, 3, 6 dùng đúng K cặp đầu. Ở mỗi cặp, lớp âm chỉ có xung. Lớp dương có cùng xung và được cộng thêm drift. Bộ phân loại chỉ thấy đặc trưng của chính lớp đang xét. Nó không được trừ hai lớp cho nhau.

Các ID, tham số phương sai, hiệu ứng khối, hiệu chuẩn, liều và ID chịu drift được giữ cố định trong từng khối. Từng cặp có nhiễu riêng và nhiễu chung mới, tâm xung, độ rộng cung và hệ số biên độ mới theo miền. Các cặp **độc lập có điều kiện** trên phần cố định. Do dùng chung hiệu chuẩn và hiệu ứng khối, sáu cặp không phải sáu lần lặp độc lập để tính sai số.

- **Dữ liệu.** Seed 20352617, 256 lần lặp × 8 ngữ cảnh × 48 khối, cỡ 13 ID bậc cao lồng trong 23 ID. Dùng 128 lần đầu học và 128 lần cuối chấm, mỗi nửa có 49.152 khối mỗi lớp và mỗi cỡ. Hỗn hợp gồm 81 cấu hình dương, mỗi cấu hình xuất hiện 606–607 lần mỗi nửa. Một khối chỉ nhận một cấu hình trong hỗn hợp.
- **Đặc trưng.** Lấy trung bình từng thành phần của F17_nocorr qua K cặp, sau đó chuẩn hóa theo train. Không ghép ID qua cặp để tính đặc trưng. Dùng RBF Nyström ridge 256 mốc, γ = 1/17 và λ = 0,01. Chỉ học ngưỡng từ phân vị 95% điểm lớp âm train. TPR và FPR trên test được tính tại ngưỡng này. Do đó FPR test không bắt buộc bằng 5%.
- **Bất định.** AUROC là trung bình của 128 lần test, hòa tính 1/2. Δ là chênh ghép cặp tính trong từng lần trước khi lấy trung bình. Sau dấu ± là một sai số Monte Carlo (MCSE), có điều kiện trên mô hình đã học. Cột `pooled_auc` trong CSV là AUROC gộp trên toàn bộ hàng test. Các bảng làm tròn sau khi tính chênh lệch.


## Kết quả chính trên hỗn hợp 81 cấu hình

Mỗi hàng dùng một miền xung và một cỡ nhóm. Cột ID là số ID bậc cao. Ba miền đầu thay đổi hình dạng hoặc mức xung. Miền Student-t₅ giữ xung cung và thay nhiễu riêng ở cả hiệu chuẩn lẫn đánh giá. Cả hai lớp đều được áp xung ở mỗi cặp, kể cả những lần xung yếu hoặc không trúng ID nào.

| ID | Miền | K = 1 | K = 2 | K = 3 | K = 6 | Δ 6−1 ± MCSE | Δ 6−3 ± MCSE |
|---:|---|---:|---:|---:|---:|---:|---:|
| 13 | Cung nhị phân | 0,7772 | 0,7989 | 0,8158 | 0,8461 | +0,0689 ± 0,0010 | +0,0303 ± 0,0007 |
| 13 | Gaussian trơn | 0,7753 | 0,7985 | 0,8166 | 0,8471 | +0,0718 ± 0,0009 | +0,0305 ± 0,0007 |
| 13 | Ba mức biên độ | 0,7705 | 0,7856 | 0,8015 | 0,8343 | +0,0638 ± 0,0010 | +0,0328 ± 0,0008 |
| 13 | Student-t₅ | 0,7783 | 0,7997 | 0,8169 | 0,8462 | +0,0679 ± 0,0011 | +0,0292 ± 0,0007 |
| 23 | Cung nhị phân | 0,7881 | 0,8084 | 0,8235 | 0,8528 | +0,0647 ± 0,0010 | +0,0293 ± 0,0007 |
| 23 | Gaussian trơn | 0,7894 | 0,8113 | 0,8281 | 0,8553 | +0,0659 ± 0,0009 | +0,0272 ± 0,0007 |
| 23 | Ba mức biên độ | 0,7839 | 0,7950 | 0,8102 | 0,8395 | +0,0556 ± 0,0010 | +0,0294 ± 0,0008 |
| 23 | Student-t₅ | 0,7900 | 0,8087 | 0,8237 | 0,8518 | +0,0619 ± 0,0011 | +0,0282 ± 0,0007 |

### Lợi ích của cặp thứ hai và thứ ba ở 23 ID bậc cao

Hai cột Δ đo AUROC. TPR là tỷ lệ phát hiện drift trong lớp có cả drift và xung. FPR là tỷ lệ báo nhầm drift khi chỉ có xung.

| Miền | Δ 2−1 ± MCSE | Δ 3−2 ± MCSE | TPR / FPR, K = 1 | TPR / FPR, K = 3 | TPR / FPR, K = 6 |
|---|---:|---:|---:|---:|---:|
| Cung nhị phân | +0,0202 ± 0,0008 | +0,0151 ± 0,0006 | 44,90% / 4,90% | 53,08% / 4,85% | 60,31% / 4,90% |
| Gaussian trơn | +0,0219 ± 0,0007 | +0,0168 ± 0,0006 | 43,99% / 4,79% | 54,11% / 5,08% | 60,46% / 5,05% |
| Ba mức biên độ | +0,0110 ± 0,0008 | +0,0152 ± 0,0006 | 42,54% / 5,04% | 49,05% / 5,03% | 57,00% / 5,27% |
| Student-t₅ | +0,0187 ± 0,0009 | +0,0150 ± 0,0006 | 44,77% / 5,12% | 52,98% / 4,85% | 60,10% / 4,92% |

### Giữ mô hình một cặp hoặc chuyển miền ở 23 ID bậc cao

“Giữ K = 1” dùng nguyên chuẩn hóa, mô hình và ngưỡng học ở một cặp trên cùng miền. “Chuyển miền” dùng toàn bộ các tham số đã học với xung cung nhị phân ở cùng K. Bảng ghi AUROC theo K và tỷ lệ tại ngưỡng học.

| Miền | Mô hình | K = 1 | K = 2 | K = 3 | K = 6 | TPR / FPR, K = 6 |
|---|---|---:|---:|---:|---:|---:|
| Cung nhị phân | Giữ K = 1 | 0,7881 | 0,7770 | 0,7850 | 0,8055 | 44,37% / 2,75% |
| Gaussian trơn | Giữ K = 1 | 0,7894 | 0,7885 | 0,7888 | 0,7901 | 34,54% / 0,14% |
| Gaussian trơn | Chuyển miền | 0,6496 | 0,7061 | 0,7246 | 0,7478 | 76,81% / 42,77% |
| Ba mức biên độ | Giữ K = 1 | 0,7839 | 0,7800 | 0,7937 | 0,8214 | 54,70% / 5,26% |
| Ba mức biên độ | Chuyển miền | 0,6631 | 0,7425 | 0,7769 | 0,8146 | 68,07% / 19,35% |
| Student-t₅ | Giữ K = 1 | 0,7900 | 0,7786 | 0,7865 | 0,8072 | 45,78% / 3,05% |
| Student-t₅ | Chuyển miền | 0,7738 | 0,7970 | 0,8117 | 0,8385 | 60,74% / 7,81% |

Ví dụ với Gaussian trơn, giữ mô hình một cặp khi tăng lên sáu cặp làm FPR giảm còn 0,14% và TPR giảm còn 34,54%. Cùng đầu vào sáu cặp, học riêng cho Gaussian trơn cho TPR 60,46% và FPR 5,05%. Chuyển từ cung nhị phân cho TPR cao hơn nhưng đánh đổi bằng mức báo sai lớn. Không dùng các ngưỡng này cho D6.

## Đối chiếu với drift đồng đều 40%, Δ = 0,40

Ở cấu hình mạnh này, AUROC đã đạt ít nhất 0,9953 với một cặp. Khi xung có ba mức biên độ, AUROC ở hai cặp giảm nhẹ so với một cặp ở cả hai cỡ. Lợi ích tăng đều theo K của hỗn hợp không áp dụng cho mọi cấu hình riêng. Các giá trị 1,0000 và 0,0000 đều đã làm tròn.

| ID | Miền | K = 1 | K = 2 | K = 3 | K = 6 | Δ 6−1 ± MCSE | Δ 6−3 ± MCSE |
|---:|---|---:|---:|---:|---:|---:|---:|
| 13 | Cung nhị phân | 0,9955 | 0,9993 | 0,9998 | 1,0000 | +0,0045 ± 0,0001 | +0,0001 ± 0,0000 |
| 13 | Gaussian trơn | 0,9961 | 0,9993 | 0,9998 | 1,0000 | +0,0038 ± 0,0001 | +0,0002 ± 0,0000 |
| 13 | Ba mức biên độ | 0,9957 | 0,9942 | 0,9971 | 0,9997 | +0,0040 ± 0,0001 | +0,0026 ± 0,0001 |
| 13 | Student-t₅ | 0,9953 | 0,9991 | 0,9997 | 1,0000 | +0,0047 ± 0,0001 | +0,0002 ± 0,0000 |
| 23 | Cung nhị phân | 0,9958 | 0,9994 | 0,9999 | 1,0000 | +0,0042 ± 0,0001 | +0,0001 ± 0,0000 |
| 23 | Gaussian trơn | 0,9970 | 0,9994 | 0,9998 | 1,0000 | +0,0029 ± 0,0001 | +0,0002 ± 0,0000 |
| 23 | Ba mức biên độ | 0,9963 | 0,9955 | 0,9981 | 0,9998 | +0,0035 ± 0,0001 | +0,0017 ± 0,0001 |
| 23 | Student-t₅ | 0,9955 | 0,9991 | 0,9997 | 1,0000 | +0,0045 ± 0,0001 | +0,0002 ± 0,0000 |

## Thực thi và kiểm chứng

- **TESTED.** Seed thử 913517, 16 khối đối chiếu CPU, sai số đặc trưng lớn nhất 1,95 × 10⁻¹⁴. Batch 8 và 16 khớp byte. Sai số điểm RBF trên mẫu thử 5,35 × 10⁻¹².
- **EXECUTED.** RTX 2050 sm_86, CUDA C++ FP64 qua NVRTC 12.9, batch 16. [Sinh và trích đặc trưng](figures_c/p35b_20261221/raw/end.json) 232,41 giây, mức VRAM cao nhất ghi nhận trong bước này 899,47 MB. Phân tích RBF kết hợp GPU và CPU 72,03 giây. Hai số đo không bao gồm toàn bộ thời gian kiểm chứng.
- **VERIFIED trong phạm vi mô phỏng đã đăng ký.** Khớp SHA-256 cho 41/41 đầu vào và 27/27 tệp đầu ra trong manifest, gồm 16 tệp dữ liệu thô. [Đối chiếu CPU](figures_c/p35b_20261221/replay.json) 256 khối × 6 cặp, sai số đặc trưng lớn nhất 5,33 × 10⁻¹⁴ so với dung sai 10⁻¹⁰. Đã so cặp đầu với P3.5a-R và kiểm tra lịch, luồng ngẫu nhiên, giá trị hữu hạn. Mẫu RBF đã định trong mã dùng mỗi hàng thứ 997 từ hàng 0 ở hai lượt khớp cung nhị phân, 23 ID, pooled81, K = 1 và 6. Sai số tối đa 8,87 × 10⁻⁹, dưới 10⁻⁸.
- **Tính lại từ điểm đã lưu.** So sánh trực tiếp mọi cặp điểm dương và âm trong mỗi lần test cho 20.480 AUROC. Kiểm tra lại AUROC gộp bằng tìm hạng, TPR, FPR, cách dùng lại ngưỡng và MCSE. Khớp 160 dòng kết quả và 220 dòng chênh lệch ghép cặp.

### P35B-NUM-01 · LOW · Sai số điểm RBF khi kiểm tra mở rộng

**Phạm vi và kỳ vọng.** Mẫu đăng ký đạt yêu cầu. Kiểm tra bổ sung sau khi có kết quả thử áp cùng dung sai tuyệt đối 10⁻⁸ cho toàn bộ điểm test. [Mã CPU](../research_notes/M2-P35B-20261221/extended_check.py) dựng lại đặc trưng trung bình từ dữ liệu thô, khớp lại 64 mô hình bằng NumPy và tính ngưỡng từ lớp âm train cho từng mô hình. Kiểm tra này mất 193,95 giây và lưu riêng [biên nhận](figures_c/p35b_20261221/extended_cpu/receipt.json) cùng [bảng sai số](figures_c/p35b_20261221/extended_cpu/cpu_vs_gpu.csv).

**Bằng chứng.** Có 473/15.728.640 điểm vượt 10⁻⁸ ở 37/160 trường hợp. Sai số lớn nhất 2,0933 × 10⁻⁸ ở chuyển miền sang Gaussian trơn, 23 ID, pooled81, K = 6. Không có cờ nào đổi khi dùng ngưỡng tương ứng của mỗi bản. Chỉ 1/20.480 AUROC theo lần lặp thay đổi, ở Student-t₅, 13 ID, pooled81, cùng miền, K = 2. Chênh tuyệt đối là 6,78 × 10⁻⁶ trong lần lặp đó và 5,30 × 10⁻⁸ ở trung bình. Không có thay đổi ở bốn chữ số thập phân cho 160 AUROC trung bình và 220 chênh lệch.

**Nguyên nhân và giới hạn.** [Bước tính điểm](../research_notes/M2-P35B-20261221/measure.py) dùng [RBF GPU](../research_notes/M2-P35A-20261221/analyze.py) và đối chiếu với [NumPy](../research_notes/M2-P35A-20261221/classify.py). Hai cách tính khoảng cách bình phương và thứ tự cộng tích khác nhau. Sai số tích lũy qua hệ phương trình có số điều kiện lớn là giả thuyết, chưa cô lập được nguyên nhân. Chưa đạt tương đương điểm trên toàn tập ở 10⁻⁸. Giữ nguyên mã, ngưỡng và kết quả đã đăng ký. Nếu cần bảo đảm này ở phiên bản sau, thử cộng theo khối cố định rồi chạy lại kiểm tra đầy đủ trước khi chấp nhận.

**Tái kiểm tra.** Dùng hai lệnh cuối trong quy trình dưới đây trên bản sao mới. Trên hồ sơ hiện có chỉ cần chạy [kiểm tra chỉ đọc](../research_notes/M2-P35B-20261221/verify_metrics.py) với mã đăng ký và SHA-256 manifest `41f02bd44cbcc6172973a1d72f13d94b73e34b5f3c8757421f507a03e83288b5` để kiểm tra mã băm, tính lại các chỉ tiêu và đối chiếu biên nhận CPU.

## Phạm vi quyết định

Kết quả đo giá trị của việc thêm cặp khi drift bền qua các cặp và xung được rút mới. Chưa đo xung kéo dài qua nhiều lần học lại, độ nhất quán theo ID hay hiệu quả trên KG thật. Chưa có căn cứ chọn số cặp triển khai thực tế. Giữ D6–D10, 0 lượt huấn luyện KG, không truy cập T07 hay tập khóa. G3 chưa được chứng nhận. Dừng ở P3.5b. Ưu tiên của Scope C vẫn là chấm kép và phân xử G2.

## Hồ sơ tái lập

[Mã CUDA](../research_notes/M2-P35B-20261221/pairs.cu) · [Runner](../research_notes/M2-P35B-20261221/pairs_run.py) · [Đối chiếu NumPy](../research_notes/M2-P35B-20261221/replay.py) · [Phân loại](../research_notes/M2-P35B-20261221/measure.py) · [Biên nhận](figures_c/p35b_20261221/raw/receipts.jsonl)

Đăng ký cục bộ lúc 12:52:37 UTC+7 ngày 21/12/2026. [Lượt chạy](figures_c/p35b_20261221/raw/start.json) bắt đầu lúc 12:53:00. SHA-256 đăng ký `b31475e620dc37c89267640044e1329d092631d92670d11946f243b1cd2f74a4`. Commit `c67cf45506764fc2a6d5036a80546eeeaca71dc7`, cây làm việc có thay đổi. Dùng đúng 41 đầu vào theo mã băm đăng ký cùng môi trường đã ghi. Các tệp `scores_*.npz` trong thư mục analysis lưu điểm test theo mô hình, miền và K. 49.152 điểm đầu là lớp dương, tiếp theo là lớp âm, theo thứ tự lần lặp, ngữ cảnh và khối.

Chạy PowerShell từ gốc **bản sao riêng** có sẵn phụ thuộc và chưa có thư mục `reports/figures_c/p35b_20261221`. Mã băm đăng ký của bản sao sẽ khác theo thời gian đăng ký. Không ghi đè lần gốc.

```powershell
$env:PYTHONPATH="$PWD\.cache\gpu12\deps;$PWD\.cache\p3-deps;$PWD\.cache\p2-deps;$PWD\research_notes\M2-P3SHOCK-20261220;$PWD\research_notes\M2-P3C-20261220;$PWD\research_notes\M2-P35A-20261221"
$env:CUDA_PATH="$PWD\.cache\gpu12\deps\nvidia\cuda_nvrtc"
$env:PATH="$env:CUDA_PATH\bin;$env:PATH"
$env:OPENBLAS_NUM_THREADS="1"
$env:CUDA_CACHE_DISABLE="1"
$env:PYTHONPATH="$PWD\research_notes/M2-P35AR-20261221;$env:PYTHONPATH"
$env:PYTHONPATH="$PWD\research_notes\M2-P35B-20261221;$env:PYTHONPATH"
$dir="research_notes/M2-P35B-20261221"
python -B "$dir/replay.py" test
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
$token = python -B "$dir/pairs_run.py" register
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
python -B "$dir/pairs_run.py" run $token
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
python -B "$dir/replay.py" $token
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
python -B "$dir/measure.py" $token
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
$manifest = (Get-FileHash -LiteralPath 'reports/figures_c/p35b_20261221/analysis/manifest.json' -Algorithm SHA256).Hash.ToLowerInvariant()
python -B "$dir/extended_check.py" $manifest
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
python -B "$dir/verify_metrics.py" $token $manifest
```
