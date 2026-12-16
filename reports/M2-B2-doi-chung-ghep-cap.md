# M2-B2 · Đổi chỉ số thực thể có tạo ra drift khi đồ thị giữ nguyên?

**Kết quả Dev ngày 13/12/2026 · Thiết kế ngày 12/12/2026 · G3 và H1 Production vẫn bị chặn**

**Có, nếu việc đổi chỉ số làm đổi vector khởi tạo gắn với từng thực thể.** Ở 400 epoch, riêng thay đổi này đủ làm 17/296 thực thể ở T01 và 21/599 ở T02 vượt Q95 của nền sáu cặp. Khi giữ cả vector ban đầu lẫn danh tính ứng viên âm, đổi chỗ lưu trữ cho ma trận embedding trùng từng phần tử trong 12/12 lần đối chiếu.

**Chưa có cơ sở thay nền chính bằng nền ghép ba cặp.** Với đồ thị giữ nguyên và hai cách đánh số khác nhau, sau 400 epoch, tỷ lệ vượt Q95 của nền ghép đạt 6,76% và 6,34%. Khi can thiệp khoảng 10% cạnh, nền này chỉ phát sinh 7/30 và 11/58 cảnh báo mới ở các đối tượng bị thay cạnh. Mở rộng tập căn chỉnh trong mô phỏng giảm đáng kể cảnh báo lan sang nhóm đứng yên nhưng vẫn còn sai lệch.

## 1. Câu hỏi, đối chứng và thước đo

[Thiết kế B2](../research_notes/M2-B2-20261212/design.json) tiếp nối [M2-B](M2-B-kiem-dinh-nen-nhieu.md). Hai snapshot đầu theo thời gian của [lần chạy Dev đã xem](../outputs/m1_prod_dryrun_20261210/stage_4_10_to_4_18_manifest.json) được phân tích riêng. T01 có 296 thực thể và 291 cạnh, T02 có 599 thực thể và 586 cạnh. Mọi so sánh đều **trong cùng snapshot**. Chưa đo trôi dạt T01 → T02, chưa dùng corpus A1.

Dùng TransE-L2 64 chiều, biên 2, tốc độ học 0,01, seed 13, 37, 101 theo [cấu hình chạy](../configs/prod_m2_m3_m4_v1.yaml). Hai mốc 40 và 400 epoch lấy trên cùng 78 lần huấn luyện, gồm 13 nhánh × 3 seed × 2 snapshot. Mốc 40 dùng để kiểm tra diễn biến sớm. Các nhánh giữ tập quan hệ cố định.

- Với mỗi thực thể, $δ$ là trung vị ba khoảng cách $1-\cos$ giữa hai nhánh cùng seed. Procrustes trực giao dùng tâm của tập fit, chia 5 fold theo bậc. Thực thể được đo ở fold mà nó không tham gia fit.
- **Nền sáu cặp** (`within6`) lấy trung vị ba cặp khác seed ở mỗi nhánh trên tổng cộng sáu khoảng cách. Tính lại cả sáu cho từng so sánh.
- **Nền ghép** (`paired3`) lấy trung vị ba cặp cùng seed giữa hai hoán vị chỉ số trên đồ thị nguyên vẹn (`cal0`, `cal1`). Hai hoán vị này tách khỏi cặp đánh giá (`eval0`, `both`). Chỉ áp dụng cho so sánh có cùng cơ chế hoán vị toàn bộ. Các nhánh vẫn dùng chung đồ thị và bộ seed.
- Với mỗi nền, loại chính thực thể khỏi nhóm tham chiếu trước khi tính trung vị $m$, MAD và Q95. Cần ít nhất 50 thực thể khác, MAD ≥ 10⁻¹². T01 phải gộp cả ba nhóm bậc, còn 295 tham chiếu. T02 tách nhóm 0–2 và gộp hai nhóm còn lại, còn 515 và 82 tham chiếu.
- $r=δ-m$ và $SED^+=\max(0,r)/(1{,}4826\,MAD+10^{-4})$. Cờ Q95 yêu cầu $δ$ **lớn hơn** giá trị thứ $\lceil0{,}95n\rceil$ trong dãy tham chiếu tăng dần. Báo riêng $SED^+\ge 2$. Cả hai là quy tắc đang khảo sát. SED⁺ không phải xác suất, p-value hay bằng chứng đổi nghĩa.

Không chấm điểm nếu thiếu một trong chín so sánh bắt buộc hoặc fold căn chỉnh không đạt. Lần này 1.980/1.980 fold Dev đạt điều kiện kỹ thuật, hạng đầy đủ, chênh lệch residual tối đa 0,3355 và residual kiểm tra tối đa 1,3633. [Bảng chi tiết](../outputs/m2_b2_20261212/measure/rates.csv) có 490 dòng đo được và 6 dòng nhóm rỗng, đều thuộc nhóm chủ thể bậc ≥ 6 ở T01 mức 5%. Nhóm rỗng không được tính là 0 cảnh báo.

## 2. Nhiễu do huấn luyện trên cùng đồ thị

Bảng ghi **trung bình δ / số vượt Q95** với nền sáu cặp. Mỗi hàng thay đúng yếu tố được nêu so với nhánh gốc. Đảo thứ tự là đảo đầu vào trước bước xáo trộn.

| Yếu tố thay đổi | T01 · 40 | T01 · 400 | T02 · 40 | T02 · 400 |
|---|---:|---:|---:|---:|
| Đổi vị trí lưu trữ, bù cả hai cơ chế | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Chỉ gán lại vector khởi tạo | 0,8486 / 26 | 0,1749 / 17 | 0,8904 / 60 | 0,2662 / 21 |
| Chỉ đổi danh tính ứng viên âm | 0,0048 / 0 | 0,0069 / 0 | 0,0043 / 0 | 0,0072 / 0 |
| Đổi cả hai | 0,8548 / 29 | 0,1824 / 20 | 0,8957 / 60 | 0,2718 / 24 |
| Đảo thứ tự bộ ba | 0,0041 / 0 | 0,0070 / 0 | 0,0036 / 0 | 0,0068 / 0 |

Khởi tạo có ảnh hưởng lớn nhất trong phép thử này. Đổi lấy mẫu âm hoặc thứ tự vẫn làm δ khác 0. Khi ứng viên âm trùng cạnh dương, việc lấy lại mẫu có thể làm thay đổi cả dòng số ngẫu nhiên về sau. Không phân rã các chênh lệch thành các tỷ lệ đóng góp cộng được. Hoán vị toàn bộ cũng không mô phỏng chính xác việc thêm vài ID mới theo thời gian.

### Đối chứng giữ nguyên cạnh, đổi cả hai bảng chỉ số

Dùng cùng cặp đánh giá `eval0` và `both` để so hai nền. Hàng này khác phép đổi từ chỉ số gốc ở bảng trên. Mỗi ô là **số vượt Q95 / số đạt SED⁺ ≥ 2** trên cùng mẫu.

| Snapshot | N | Epoch | Sáu cặp | Ghép ba cặp |
|---|---:|---:|---:|---:|
| T01 | 296 | 40 | 27 / 13 | 23 / 3 |
| T01 | 296 | 400 | 17 / 64 | 20 / 56 |
| T02 | 599 | 40 | 69 / 39 | 45 / 18 |
| T02 | 599 | 400 | 37 / 26 | 38 / 28 |

Ở 400 epoch, tỷ lệ Q95 của sáu cặp là 5,74% và 6,18%. SED⁺ ≥ 2 lên đến 21,62% ở T01 nhưng chỉ 4,34% ở T02. Đây là lý do cần báo riêng hai quy tắc. Tại T01 cả 20 cảnh báo Q95 của nền ghép đều thuộc nhóm bậc 0–2 (20/250). Tại T02 ba nhóm lần lượt có 32/516, 6/60 và 0/23. Tỷ lệ chung khó phản ánh hiệu chuẩn ở từng nhóm. Chỉ có một cặp hoán vị đánh giá mỗi snapshot, các thực thể có chung phép fit và nền nên không thể coi chúng là các phép lặp độc lập.

## 3. Thay cạnh trong cùng snapshot

Hoán đổi hai đuôi trong cùng quan hệ `works_at` hoặc `developed_by`. Giữ vị trí dòng, đầu cạnh, quan hệ và bậc vào/ra theo quan hệ. Không tạo cạnh tự nối, cạnh trùng hay phép đổi vô hiệu. Mức thấp là tập con của mức cao. Mỗi đuôi mục tiêu mất và nhận đúng một cạnh. Vì vậy 5% và 10% mô tả **tỷ lệ cạnh bị can thiệp trên đồ thị**, không biểu thị mức dịch chuyển gấp đôi của từng thực thể.

Bảng ghi số cảnh báo Q95 ở 400 epoch trên **cùng các đuôi mục tiêu** trước và sau can thiệp. Cột cố định giữ nguyên bảng chỉ số so với gốc, dùng nền sáu cặp. Hai cột cuối đổi chỉ số ở cả hai phía, dùng cặp đối chứng ở mục 2 làm mốc. Dạng “trước → sau (+mới)” được dùng vì không mất cảnh báo nào ở các nhóm mục tiêu này.

| Snapshot | Cạnh đổi | Số mục tiêu | Cố định | Đổi chỉ số, sáu cặp | Đổi chỉ số, ghép ba cặp |
|---|---:|---:|---:|---:|---:|
| T01 | 14/291 | 14 | 0 → 4 | 1 → 6 (+5) | 1 → 5 (+4) |
| T01 | 30/291 | 30 | 0 → 7 | 2 → 10 (+8) | 2 → 9 (+7) |
| T02 | 30/586 | 30 | 0 → 1 | 1 → 6 (+5) | 1 → 6 (+5) |
| T02 | 58/586 | 58 | 0 → 2 | 3 → 14 (+11) | 3 → 14 (+11) |

Ở 40 epoch, nhánh cố định không báo mục tiêu nào trong cả bốn kịch bản. Với nền ghép, số **mới** cùng thứ tự bảng là 0, 1, 0 và 4. Không nên cộng hai mốc epoch hay hai mức can thiệp thành các lần lặp độc lập.

### Ảnh hưởng của bậc và vị trí trên cạnh

Với mức gần 10% ở 400 epoch, tỷ lệ cảnh báo Q95 **mới trên tất cả mục tiêu** theo bậc như sau.

| Snapshot và nhánh | Bậc 0–2 | Bậc 3–5 | Bậc ≥ 6 |
|---|---:|---:|---:|
| T01 cố định, sáu cặp | 7/11 | 0/10 | 0/9 |
| T01 đổi chỉ số, ghép ba cặp | 7/11 | 0/10 | 0/9 |
| T02 cố định, sáu cặp | 2/23 | 0/20 | 0/15 |
| T02 đổi chỉ số, ghép ba cặp | 9/23 | 2/20 | 0/15 |

Mỗi thay đổi chiếm tỷ trọng nhỏ hơn trong tập cạnh của nút bậc cao. Đây là một giải thích cần thử nghiệm, chưa tách được khỏi tác động của gộp nhóm nền. Với chỉ số cố định, δ trung bình theo ba nhóm là 0,518 / 0,148 / 0,059 ở T01 và 0,509 / 0,127 / 0,032 ở T02. Không được loại nhóm khó phát hiện sau khi xem kết quả.

Hai đầu cạnh không tương đương. Với nền ghép, nhóm chủ thể có 18/29 và 23/58 cảnh báo mới. Ở nhóm không kề trực tiếp cạnh bị sửa, T01 có 9 cảnh báo mới và mất 4 trong 237 thực thể, T02 có 2 mới và mất 8 trong 483 thực thể. **Không dùng nhóm này làm nhãn âm tuyệt đối** vì thay đổi có thể tác động gián tiếp qua huấn luyện chung. Phép đếm phát hiện can thiệp cấu trúc cũng chưa phải độ nhạy đối với thay đổi ngữ nghĩa.

### So sánh ở cùng mức báo sai

Phân tích ROC này được bổ sung **sau khi xem kết quả**, chỉ có giá trị mô tả. Dùng đúng các đuôi mục tiêu trên đồ thị nguyên vẹn làm đối chứng âm và trên đồ thị đã sửa làm mẫu dương. Với từng điểm liên tục, nội suy theo hạng ở 5% báo sai trong nhóm đối chứng, chia đều trọng số nếu trùng hạng. Mỗi ô ghi phần trăm phát hiện **sáu cặp / ghép ba cặp** ở 400 epoch. Cột đầu dùng khoảng cách tới Q95 của từng thực thể, cột sau dùng SED⁺ liên tục. Đây là điểm trên đường ROC, khác số cờ theo quy tắc cố định ở trên.

| Snapshot · tỷ lệ cạnh | N mỗi phía | δ − Q95 | SED⁺ |
|---|---:|---:|---:|
| T01 · 5% | 14 | 21,43 / 14,29 | 28,57 / 14,29 |
| T01 · 10% | 30 | 16,67 / 13,33 | 10,00 / 13,33 |
| T02 · 5% | 30 | 26,67 / 40,00 | 13,33 / 13,33 |
| T02 · 10% | 58 | 22,41 / 22,41 | 15,52 / 8,62 |

Nền ghép không cải thiện nhất quán. Ở N = 14, một thực thể đã chiếm 7,14 điểm phần trăm. Phép nội suy trong mẫu không bảo đảm 5% báo sai ở mẫu mới. Không lấy bất kỳ giá trị cắt nào từ phép này đưa vào Production.

## 4. Tách ảnh hưởng của tập căn chỉnh bằng mô phỏng

Mỗi điều kiện có 96 khối, dùng cùng 240 thực thể để chấm điểm, cùng nhóm tham chiếu, cùng fold và cùng nhiễu trong từng khối ghép. Tăng quần thể có thể tham gia căn chỉnh từ 240 lên 960, tương ứng 192 và 768 thực thể fit mỗi fold. Nhiễu Gaussian ở ba nhóm có thang 0,4 / 0,3 / 0,2. Khi có can thiệp, 10% thực thể ở mỗi nhóm đổi hướng, kể cả trong 720 thực thể bổ sung. Ký hiệu ρ chỉ tương quan nhiễu cùng seed giữa hai nhánh. Tập chấm có 24 thực thể được chỉ định và 216 thực thể còn lại.

Bảng ghi tỷ lệ vượt Q95 **với nền ghép**. MCSE là sai số chuẩn Monte Carlo của chênh lệch theo 96 cặp, tính bằng điểm phần trăm.

| ρ | Góc (rad) | Nhóm | 192 fit | 768 fit | Chênh lệch | MCSE |
|---|---:|---|---:|---:|---:|---:|
| 0 | 0 | Toàn bộ | 5,03% | 5,00% | −0,04 | 0,23 |
| 0 | 0,2 | Dịch chuyển | 45,53% | 55,21% | +9,68 | 1,01 |
| 0 | 0,5 | Đứng yên | 8,74% | 5,85% | −2,89 | 0,32 |
| 0,8 | 0 | Toàn bộ | 5,12% | 4,96% | −0,16 | 0,21 |
| 0,8 | 0,2 | Đứng yên | 7,73% | 5,53% | −2,20 | 0,26 |
| 0,8 | 0,5 | Đứng yên | 29,68% | 9,12% | −20,56 | 0,45 |
| 0,8 | 0,5 | Dịch chuyển | 100% | 100% | 0 | 0 |

Khi ρ = 0,8 và góc 0,5, chỉ thay cỡ tập fit đã giảm đáng kể báo sai ở nhóm đứng yên. Mức 9,12% vẫn cao hơn 4,96% khi không có dịch chuyển. Ngược lại, ở ρ = 0,8 và góc 0,2, nền sáu cặp không phát hiện mục tiêu nào ở cả hai cỡ fit, trong khi nền ghép phát hiện 99,09% và 99,52%. Mức báo sai rất thấp có thể đi cùng mất độ nhạy. [Toàn bộ 72 dòng](../outputs/m2_b2_20261212/pool/anchor_summary.csv) bao gồm cả hai nền và hai quy tắc. Chưa có căn cứ áp dụng cỡ 960 hay một giá trị ρ cụ thể cho KG thật.

## 5. Quyết định cho nghiên cứu tiếp theo

1. **Tách nhiễu có thể tránh khỏi nhiễu cần ước lượng.** Trên Dev, thử sinh khởi tạo theo cặp (seed, ID đã biết tại cutoff), giữ luồng lấy mẫu và xáo trộn tách biệt. Kiểm thử bất biến khi đổi số thứ tự, khi thêm ID mới và khi đổi thứ tự quan hệ. Không dùng danh mục thực thể tương lai. B2 mới kiểm tra hoán vị thực thể trên tập đóng.
2. **Kiểm tra khả năng khái quát của nền ghép.** Định trước nhiều khối hoán vị, tách khối hiệu chuẩn và khối đánh giá, giữ ba seed. Đối chiếu nhiễu khác chỉ số với nhiễu khi mở rộng tập ứng viên. Báo sai số giữa khối, tỷ lệ không đo được và độ nhạy tại cùng mức báo sai, tách theo bậc và tỷ lệ cạnh bị đổi trên từng đỉnh. Không dùng cờ drift để chọn neo, ranh giới nhóm hay mức can thiệp.
3. **Giữ nguyên giới hạn kết luận.** Duy trì δ, r và SED⁺ liên tục để nghiên cứu. Chưa xác nhận cờ phát hiện chính thức. Khi mất phép căn chỉnh thì không xuất điểm cho phép so sánh đó. Nếu đối chứng dương không đạt trên thiết kế đã khóa thì chỉ báo mô tả và chẩn đoán, không mở H1 xác nhận bằng cách đổi metric hay thu hẹp mẫu. [Runner chính](../src/experiments/prod_m2_m3_m4.py#L465) vẫn cần kiểm tra đủ chín phép trước khi lấy trung vị.
4. **Tách xác nhận khỏi Dev.** Đánh dấu cả hai snapshot, các can thiệp và ROC này là đã xem. Lần xác nhận cần ghi trước mẫu, thời điểm, ánh xạ, kiểm soát trùng lặp, đối chứng, quy tắc thiếu, mức chấp nhận, phiên bản mã và băm đầu vào. M1 phải hoàn thành G1/G2 cùng đối chiếu Parquet–Neo4j. Sau đó cần đủ bằng chứng G3, G4, G5 và khóa G6/W7 trước W8. B2 không thay đổi trạng thái gate nào.

### Căn cứ phương pháp

[Méroué, Gandon và Monnin, bản thảo 2026](https://arxiv.org/abs/2606.03365) tách các yếu tố ngẫu nhiên khi học KGE, gồm khởi tạo, thứ tự bộ ba và lấy mẫu âm. B2 kiểm tra riêng ba cơ chế này trong TransE của dự án. Mức ảnh hưởng tương đối đo được ở đây chỉ áp dụng cho thiết kế này. [Antoniak và Mimno (2018)](https://aclanthology.org/Q18-1008/) nghiên cứu bất ổn của độ tương tự trên embedding từ với corpus nhỏ. [Room to Glo (2019)](https://aclanthology.org/D19-1007/) cho thấy kết quả đo thay đổi phụ thuộc vào mốc tham chiếu. Hai bài sau gợi ý cách thiết kế đối chứng, không xác lập công thức SED⁺ hoặc ngưỡng của KG này.

## 6. Kiểm tra và tái lập

**Phạm vi IMPLEMENTED và TESTED.** Đã chạy thực nghiệm Dev và mô phỏng. Chưa đạt EXECUTED hoặc VERIFIED ở Production. Cây làm việc tại `bc161ff` có thay đổi chưa commit. Manifest ghi băm mã, cấu hình, dữ liệu, seed và đầu ra. Các tệp dưới `outputs/` nằm cục bộ, Git bỏ qua.

| Bước | Mã | SHA-256 của manifest |
|---|---|---|
| [Huấn luyện](../outputs/m2_b2_20261212/fit/manifest.json) | [m2_dev_pairs.py](../scripts/m2_dev_pairs.py) | `a56fc814b1e316301b10510afef10f68a7a70b143d1f81a07ec04dc0ba697659` |
| [Đo](../outputs/m2_b2_20261212/measure/manifest.json) | [m2_dev_measure.py](../scripts/m2_dev_measure.py) | `548964ba36519308fbb953e026ce63105eda7540089edb0d335f5692c3d1526f` |
| [Mô phỏng](../outputs/m2_b2_20261212/pool/manifest.json) | [m2_anchor_pool.py](../scripts/m2_anchor_pool.py) | `49529481bda0a0b79ea2cbf2d58035abf7262dd23f4d44513f046a1cce91eff8` |

[Bộ kiểm tra riêng](../research_notes/M2-B2-20261212/verify.py) tính lại khoảng cách bằng cách đảo chiều Procrustes từ trọng số đã lưu, tính lại các điểm, cờ, cảnh báo mới/mất theo từng nhóm và in so sánh ROC. Đã kiểm tra [1.980 fold đồ thị](../outputs/m2_b2_20261212/measure/folds.csv), 69.120 fold mô phỏng và 72 dòng tổng hợp. [Lần đo lại](../outputs/m2_b2_20261212/measure_replay/manifest.json) từ cùng checkpoint cho SHA-256 trùng ở cả hai NPZ và hai CSV. Chưa lặp toàn bộ huấn luyện hoặc sinh lại mô phỏng. [Năm kiểm thử mới](../tests/scientific/test_m2_dev_pairs.py) thuộc bộ 107 kiểm thử chọn lọc đã đạt. Ruff toàn kho đạt.

Dùng WSL Ubuntu, Python 3.11.18 và NumPy 2.2.6. Từ gốc kho mã, dùng thư mục mới cho mỗi lần chạy. Để chỉ đọc lại kết quả hiện có, chạy lệnh kiểm tra với đối số `outputs/m2_b2_20261212`.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src:.
python -B scripts/m2_dev_pairs.py outputs/m2_b2_repeat/fit
python -B scripts/m2_dev_measure.py outputs/m2_b2_repeat/fit outputs/m2_b2_repeat/measure
python -B scripts/m2_anchor_pool.py outputs/m2_b2_repeat/pool
python -B research_notes/M2-B2-20261212/verify.py outputs/m2_b2_repeat
python -B -m pytest -q tests/scientific/ tests/test_drift_crossfit.py tests/test_hard_invariants.py tests/kg_pipeline/test_stage_4_10_to_4_18_prod.py
ruff check --no-cache .
```
