# Kế hoạch đối chứng M2 trên WN18RR và FB15k-237

**Trạng thái đề xuất, chưa đăng ký và chưa chạy.** Đây là nghiên cứu Dev độc lập cần được phê duyệt riêng theo [Scope C](SCOPE_C.md) và [AMEND-2026-008](../amendments/AMEND-2026-008.yaml). Giữ nguyên protocol, source lock, D6–D10, dữ liệu nội bộ và kết luận B1 Dev. Quyền chạy ROLE48 theo AMEND-2026-011 chỉ áp dụng cho lần chạy đã đăng ký.

## 1. Câu hỏi và quyết định thiết kế

Ưu tiên công thức A1 với nền cùng snapshot. Dùng dữ liệu của LKGE để huấn luyện lại TransE từ đầu. Giữ nguyên mô hình giữa các bộ dữ liệu. B1, EB, QA, T07 và tập khóa nằm ngoài kế hoạch.

| Câu hỏi | Dữ liệu và phép thử | Kết quả cần báo |
|---|---|---|
| Nhiễu khi học lại có còn lớn hơn ở nút bậc thấp? | Cùng KG, hai lần học độc lập trên WN18RR, FACT S1, RELATION S1 | Phân phối δ, chênh lệch ghép cặp giữa nhóm bậc, độ ổn định qua khối |
| Phép đo có báo quá nhiều hoặc quá ít, có định vị đúng can thiệp? | Tăng trưởng tổng hợp tách rời và hoán đổi đuôi có nhãn trên cùng ba KG gốc | Hiệu chuẩn, độ nhạy, AUROC, lan truyền theo từng nhóm và họ tăng trưởng |
| Khi các quan hệ mới xuất hiện, điểm số biến động ra sao? | Dữ liệu train tích lũy gốc của FACT và RELATION, mỗi chuỗi có bốn chuyển tiếp | δ, r, SED⁺, tỷ lệ cờ và thay đổi cấu trúc. Không có nhãn drift để tính báo giả hay độ nhạy |

**Ưu tiên phần có đối chứng.** Hai chuỗi LKGE được dựng từ cùng FB15k-237. Chúng đồng thời khác về số cạnh, thực thể, bậc và quan hệ. So sánh giữa chúng là mô tả, chưa cô lập tác động nhân quả của số quan hệ. WN18RR có 11 loại quan hệ, còn Dev T01 và T02 thực tế có 9 và 10 theo [T01](../outputs/m2_b2_20261212/fit/T01.json) và [T02](../outputs/m2_b2_20261212/fit/T02.json). Không ép các KG có cùng số nhãn.

## 2. Khóa dữ liệu trước khi huấn luyện

| Nguồn | Dữ liệu dùng | Quy mô dự toán |
|---|---|---|
| [WN18RR của ConvE](https://github.com/TimDettmers/ConvE), [thống kê Table 2](https://aclanthology.org/N18-2053.pdf) | Chỉ train của WN18RR, một snapshot tĩnh | 86.835 bộ ba train. Toàn bộ benchmark có 40.943 thực thể, 11 quan hệ |
| [LKGE dataset.zip](https://github.com/nju-websoft/LKGE), [§4 và Table 1](https://arxiv.org/pdf/2211.15845#page=5) | FACT, năm đợt train | Số quan hệ tích lũy công bố 237 ở cả năm mốc |
| Cùng bản LKGE | RELATION, năm đợt train | Số quan hệ tích lũy công bố 48 → 96 → 143 → 190 → 237 |

1. Xác nhận nguồn, phiên bản, quyền sử dụng và đường đưa bản phát hành vào dự án theo quy tắc thu thập dữ liệu. Lưu archive bất biến, URL, commit, SHA-256, thời điểm nhận thực tế, hash từng tệp dùng. Không gọi API nghiên cứu. Không dùng valid/test để lấy ID, chọn cấu hình hoặc tính ngưỡng.
2. Kiểm tra thứ tự cột, mã hóa, ID, bản ghi trống, trùng trong và giữa các đợt, tự vòng và kiểu phân phối tệp theo đợt hay tích lũy. Sai định dạng, thiếu đợt, trùng chưa giải thích hoặc không xác định được ngữ nghĩa thì dừng. Không thêm cạnh nghịch đảo, không tự lọc hub, quan hệ hiếm hay tự vòng gốc.
3. Với dữ liệu theo đợt, dựng Gₖ = hợp các tập train từ đợt 1 đến k. Nếu tệp đã tích lũy, kiểm tra tính lồng nhau trước khi dùng trực tiếp. ID chỉ xuất hiện từ đợt có bằng chứng train đầu tiên. Dùng namespace riêng cho từng bộ. Mỗi snapshot có Parquet chuẩn, từ điển ID, manifest và hash riêng. Chỉ số đợt mô phỏng không phải ngày công khai bằng chứng.
4. Báo số nút, cạnh, quan hệ thực có, tỷ trọng hai quan hệ lớn nhất, tỷ lệ nút bậc 0–2, 3–5, ≥6, số ID chung, độ phủ cạnh vào, số quan hệ mới và tỷ trọng gia số thuộc quan hệ mới. Đối chiếu số công bố có tính cả ba split với số train thực tế. Không dùng chênh lệch để tự ý sửa tập dữ liệu.
5. Đóng băng quy tắc, seed, lịch RNG, cấu hình, danh sách đồ thị và giới hạn tài nguyên trước khi đọc điểm. Ghi Git commit, dirty state, môi trường, hash mã, cấu hình, đầu vào và đầu ra theo [schema manifest](../configs/schemas/experiment_manifest.schema.yaml). Mỗi lượt có run ID mới. Chỉ tiếp tục khối còn thiếu khi hash khớp, giữ nguyên khối cũ.

## 3. Phần A · Đối chứng có nhãn

**Thiết kế mới cần đăng ký.** Dùng toàn bộ train WN18RR, train FACT S1 và train RELATION S1. Chọn S1 vì đây là mốc đầu tiên ở cả hai chuỗi. Dùng một mức tăng trưởng tương đối chung để đối chiếu. Phép thử này không tái tạo nguyên trạng gia số của Dev hay LKGE.

### 3.1. Tạo đồ thị

- Với từng KG có V thực thể và E cạnh, đề xuất thêm ceil(0,10 × V) thực thể và ceil(0,10 × E) cạnh. Phân bổ số cạnh theo tỷ trọng từng quan hệ gốc bằng phương pháp phần dư lớn nhất, phá hòa theo ID chuẩn tăng dần. Mức 10% là lựa chọn thiết kế trước kết quả, chưa phải tham số đã được duyệt.
- Tạo hai họ Growth-Random và Growth-Degree theo [bộ sinh hiện có](../research_notes/M2-B5-20261213/measurement/planning/controls.py). Mọi cạnh mới nằm giữa các ID mới. Giữ nguyên KG cũ, không tạo cạnh trùng hay tự vòng, mọi nút mới có cạnh. Kiểm tra ΔV ≥ 2, 2ΔE ≥ ΔV, từng ΔEᵣ ≤ ΔV(ΔV−1) và khớp số đếm chính xác.
- Với mỗi họ, tạo nhánh dương từ chính đồ thị tăng trưởng âm. Chọn 4 đích cũ mỗi nhóm bậc theo thứ tự và điều kiện của [A1](../research_notes/M2-B5-20261213/measurement/run_a1_screening.py). Với đích t bậc d, đổi ceil(d/2) đuôi theo cặp (h,r,t), (u,r,v) thành (h,r,v), (u,r,t). Kiểm tra bảo toàn bậc mọi ID, số cạnh theo quan hệ, tập ID, liều thực, không trùng cạnh và không dùng lại cạnh. Báo riêng nút bậc 1 nhận liều thực 100%.
- Dựng và kiểm tra trước đủ 16 khối của cả hai họ, gồm tập so sánh AUROC. Nếu thiếu đích, thiếu đối tác cùng quan hệ hoặc sai bảo toàn, đánh dấu INFEASIBLE cho thiết kế bị ảnh hưởng và dừng trước huấn luyện. Không đổi seed, liều hay nhóm sau khi xem điểm.

**Vì sao tách khỏi chuỗi gốc?** Với RELATION, nếu toàn bộ gia số nằm ở quan hệ mới, không có cặp cạnh cũ và mới cùng nhãn để đổi đuôi. Đo và báo độ giao giữa nhãn cũ và nhãn tăng ở từng chuyển tiếp. Giữ nguyên sự thiếu giao nếu có. Phần A kiểm tra định vị khi các quan hệ đã tồn tại. Phần B quan sát sự xuất hiện quan hệ mới.

### 3.2. Lịch học và đo

Mỗi KG có 16 khối độc lập. Mỗi khối học 6 đồ thị × 3 seed, gồm gốc trái, gốc phải học lại, hai tăng trưởng âm và hai can thiệp dương. Gốc trái dùng chung trong khối. Tách RNG khởi tạo theo ID, shuffle và lấy mẫu âm theo bộ, khối, nhánh, seed như A1. Không dùng lịch RNG ghép cặp B1. Tổng **3 × 16 × 6 × 3 = 864 lượt**. Trong đó 288 lượt gốc đủ cho câu hỏi nhiễu, đã tính trong 864.

- TransE-L2, d = 64, FP64, 400 epoch, SGD batch 1, margin 2, learning rate 0,01, seed 13/37/101. Không warm-start hoặc dừng sớm. Ghép nhiều mô hình độc lập trên GPU chỉ thay đổi lịch thực thi.
- Đánh giá trên ID cũ còn hiện diện, bậc tính ở đầu trái bằng tổng số lần xuất hiện ở hai đầu cạnh. Chia 5 fold theo bậc và hash. Mỗi phép so sánh dùng trung bình và phép xoay Procrustes từ bốn fold còn lại. Kiểm tra toàn bộ 9 cặp × 5 fold cho mỗi nhánh so với gốc trái.
- δ là trung vị ba khoảng cách 1 − cosine đã căn tâm, căn chỉnh giữa hai phía cùng seed. Tại mỗi ID, lấy trung vị sáu khoảng cách khác seed trong cùng snapshot, ba cặp mỗi phía. Nền N của đích lấy **một trung vị trên mỗi ID nền**, loại toàn bộ ID đích, tối thiểu 50 ID khác sau gộp theo [crossfit](../src/drift/crossfit.py). Chỉ gộp để lập nền. Báo kết quả theo ba nhóm bậc gốc.
- r = δ − median(N). **SED⁺ = max(0,r) / (1,4826 × MAD(N) + 0,0001)** với MAD thô. Q95 là phần tử thứ ceil(0,95 × |N|) từ 1. Chỉ gắn cờ nếu δ > Q95. Kiểm tra chéo với [biên bản P5](audit/M2-P5-20261220/REPORT.md). Không chọn ngưỡng theo AUROC.

## 4. Phần B · Hai chuỗi LKGE gốc

Chạy riêng sau báo cáo phần A và quyết định mở phần B. Mỗi chuỗi học lại từ đầu trên 5 snapshot train tích lũy × 16 khối × 3 seed. Trong mỗi khối, dùng cùng checkpoint S2 cho S1→S2 và S2→S3, tương tự S3 và S4. Tách RNG theo snapshot. Không dùng lại checkpoint phần A. Tổng **480 lượt**, đánh giá 8 chuyển tiếp. Các chuyển tiếp chung checkpoint có phụ thuộc.

Giữ cách đo A1 và điều kiện hợp lệ trên ID chung từng cặp. Báo các ID mới, mất, độ phủ và thay đổi bậc riêng. Với mỗi chuyển tiếp, báo phân phối δ, r, SED⁺, tỷ lệ vượt Q95, tỷ trọng cạnh mới thuộc nhãn mới, tỷ lệ nút cũ chạm các cạnh đó. Trình bày FACT cạnh RELATION theo số thứ tự đợt kèm quy mô thực. Không dùng tỷ lệ cờ ở đây để xét dải 2–9% hoặc gọi một ID là drift thật.

## 5. Đọc kết quả và điểm dừng

Áp dụng [D6–D10](../research_notes/M2-B5-20261213/D6-D10.md) trong phạm vi các chỉ tiêu được đo. Khóa cách tính trước chạy. Mỗi bộ, họ và nhóm bậc có kết luận riêng.

| Kiểm tra | Quy tắc |
|---|---|
| Hợp lệ số học | Đủ seed, đủ fold, mọi giá trị hữu hạn, sai số trực giao ≤ 10⁻⁶, tỷ lệ hạng ≥ 0,90, gap Frobenius tương đối ≤ 0,65, residual holdout ≤ 1,50, MAD ≥ 10⁻¹². Dừng khi suy biến hoặc vi phạm guard. Không điền điểm 0 |
| Nhiễu học lại | Báo trung bình δ mỗi khối, trung vị, IQR, chênh lệch ghép cặp nhóm thấp trừ hub và CI t 95% trên 16 chênh lệch. Đếm số khối có thứ tự thấp > giữa > hub. Đây là mô tả, không đặt thêm ngưỡng đạt |
| Hiệu chuẩn âm | Cùng KG học độc lập, Growth-Random và Growth-Degree, từng nhóm bậc. Tỷ lệ δ > Q95 trong [2%, 9%]. Tổng 27 ô chính |
| Độ nhạy ở liều 50% | Tỷ lệ đích bị gắn cờ ≥ 50% gộp, ≥ 30% ở bậc ≥ 6, riêng từng họ và KG. Tổng 12 ô |
| Định vị | AUROC của SED⁺ ≥ 0,75 từng nhóm, từng họ và KG. Đích so với ID cùng nhóm trừ direct_head và direct_target, hòa tính ½. Tổng 18 ô |
| Lan truyền | Tách đích và đầu trực tiếp, 1–2 bước, xa chung quan hệ, xa khác quan hệ theo thứ tự ưu tiên. Tỷ lệ cờ xa khác quan hệ ≤ 9% là kiểm tra bổ sung. Thiếu nhóm thì chưa kết luận |
| Chẩn đoán bổ sung | Số ID duy nhất, số lần lặp, liều thực, Q95 trước và sau, SED⁺ ≥ 2, TPR tại FPR 5%. Không dùng để thay điều kiện chính |

Đơn vị độc lập là **khối**, không phải từng ID hoặc seed. Dùng trung bình đều theo khối, CI 95% Korn–Graubard Wilson với DEFF tối thiểu 1 cho tỷ lệ, CI t theo khối cho AUROC như A1. Kiểm tra mẫu số, độ biến thiên và nhận diện. Thiếu nhóm, CI không hợp lệ hoặc CI cắt biên thì INCONCLUSIVE. Báo riêng điểm ngoài ngưỡng. Chỉ ghi đạt một ô khi toàn bộ CI nằm trong miền yêu cầu, CLEAR_FAIL khi CI tách hẳn khỏi miền đó. Không coi các ô là kiểm định độc lập hay dùng trung bình chung để che ô trượt.

Ghi kết luận sàng lọc riêng cho từng KG. Chỉ tuyên bố đạt các chỉ tiêu đã đo khi mọi ô bắt buộc tương ứng đều đạt. Giữ kết quả âm hoặc bất định. Không tăng số khối theo kết quả, không tự chuyển B1/B2. Chưa kiểm tra liều một cạnh, 25%, panel lặp và các điều kiện khác nên không chứng nhận trọn D6 hoặc G3.

## 6. Dự toán RTX 2050 4 GiB

### Căn cứ và phép tính

[GPU.10](../research_notes/M2-GPU10-20261220/GPU10.md) và [comparison.json](../research_notes/M2-GPU10-20261220/comparison.json) đo 84 mô hình mỗi lần, 42 mô hình mỗi phía, 400 epoch. T01 mất 38,367 giây cho 42 × (291 + 586) × 400 vị trí cạnh, tương đương 384 nghìn vị trí/giây. T02 mất 58,982 giây cho 42 × (586 + 874) × 400, tương đương 416 nghìn. Có lấy mẫu, truyền, học, băm và ghi checkpoint. Chưa gồm phân tích khoa học và kiểm chứng. Benchmark P3.4a chỉ đo mô phỏng thống kê.

Đây là ngoại suy từ đồ thị rất nhỏ và backend ghép cặp. Chưa biết thông lượng A1 tách RNG trên dữ liệu lớn. Ba kịch bản 400 nghìn, 300 nghìn và 150 nghìn vị trí/giây là giả định lập ngân sách, không phải CI hay giới hạn thời gian.

- LKGE chia ngẫu nhiên số cạnh mới theo 3:1:1. Dự toán Eₖ bằng 60% tổng cạnh tích lũy công bố, làm tròn gần nhất. FACT khoảng 37.214 / 74.428 / 111.642 / 148.856 / 186.070. RELATION khoảng 59.291 / 115.412 / 155.094 / 173.113 / 186.070. Thay bằng số train thật sau kiểm kê.
- Phần A trên một KG dùng 16 × 3 × 400 × (6E + 4 × ceil(E/10)) vị trí. Phần B mỗi chuỗi dùng 16 × 3 × 400 × tổng Eₖ. Giờ học = số vị trí / thông lượng / 3.600.

| Hạng mục | Lượt học | 400k, giờ | 300k, giờ | 150k, giờ |
|---|---:|---:|---:|---:|
| A · WN18RR | 288 | 7,41 | 9,88 | 19,76 |
| A · FACT S1 | 288 | 3,18 | 4,23 | 8,47 |
| A · RELATION S1 | 288 | 5,06 | 6,75 | 13,49 |
| **A tổng** | **864** | **15,65** | **20,86** | **41,72** |
| B · FACT | 240 | 7,44 | 9,92 | 19,85 |
| B · RELATION | 240 | 9,19 | 12,25 | 24,50 |
| **B tổng** | **480** | **16,63** | **22,17** | **44,34** |
| **A + B** | **1.344** | **32,27** | **43,03** | **86,06** |

Tạm cộng 25% cho căn chỉnh, LTO, tổng hợp và kiểm chứng. Dự trù **26 giờ cho A**, **28 giờ cho B**, cộng lại **54 giờ** theo kịch bản giữa, khoảng **40–108 giờ** theo các giả định trên. Chưa tính chuẩn bị dữ liệu, phát triển, đo thử, chờ duyệt hay chạy lại do lỗi. LTO hiện sắp xếp lại nền theo từng ID, chi phí có thể vượt 25% trên WN18RR. Phải đo riêng trước khi chốt lịch. Nếu ngân sách rất ngắn, riêng 288 lượt học lại cùng KG trên ba bộ cần khoảng 6,52 giờ học ở 300k, chỉ trả lời câu hỏi nhiễu.

### Kiểm tra máy trước khi chốt thời gian

1. Đối chiếu [GPU.7](../research_notes/M2-GPU12-20261220/GPU7.md) và [GPU.10](../research_notes/M2-GPU10-20261220/GPU10.md). Cần bộ lập lịch A1 tách RNG. Kiểm tra bằng fixture CPU/GPU tại 1, 10, 100, 400 epoch, khớp lịch, trọng số và loss từng bit. Kiểm tra hash khi đổi kích thước lô, chạy lại ở tiến trình mới, khôi phục sau ngắt. Không dùng trực tiếp runner đang giới hạn ID Dev.
2. Đo thử kỹ thuật riêng, không tính vào 16 khối. Chạy 2 khối × 20 epoch trên mỗi cấu hình A và 36 mô hình × 20 epoch cho mỗi S5. Lặp hai lần với lịch cố định sau làm nóng. Tổng khoảng 817,5 triệu vị trí, tương đương 34–91 phút học theo kịch bản. Dành 2–4 giờ ban đầu gồm kiểm tra, đo LTO và lưu trữ. Không dùng điểm pilot để chọn KG, cutoffs, ngưỡng hay seed.
3. Bắt đầu lô nhỏ, đệm đôi theo cửa sổ 1 epoch, tăng tới 18–36 mô hình độc lập nếu vừa bộ nhớ. Theo [hợp đồng GPU](../research_notes/M2-GPU12-20261220/README.md), lịch cần 20 byte/cạnh/epoch/mô hình. Chỉ riêng hai đệm ở S5, 42 mô hình × 10 epoch đã cần khoảng 2,91 GiB. Đo cả trọng số, bộ nhớ tạm, GPU dùng cho màn hình và thời gian kernel. Nếu một epoch quá dài cho Windows TDR, chia theo bước SGD giữ thứ tự và kiểm chứng lại. Không tắt bảo vệ.
4. Ghi giây từng pha, thông lượng hiệu dụng theo cỡ đồ thị, VRAM đỉnh, RAM, đĩa, nhiệt và lỗi. Dự kiến khoảng 12,4 GiB chỉ cho ma trận E và R FP64 của 1.344 lượt theo số nút công bố. Đề xuất dành 25 GiB trống, đo lại theo checkpoint thực. Không lưu toàn bộ lịch RNG thô. Giữ seed, phiên bản và hash lịch có thể tái tạo.
5. Cập nhật dự toán bằng tổng số vị trí từng cấu hình chia thông lượng đo riêng, cộng thời gian phân tích và xác minh đo riêng. Nếu sai bit, vượt bộ nhớ, kernel không an toàn hoặc vượt ngân sách đã duyệt, dừng và báo cáo trước khi chạy đủ. Không giảm epoch, seed hay đổi FP64 để vừa ngân sách.

## 7. Thứ tự bàn giao

| Chặng | Dự trù | Bàn giao và điểm dừng |
|---|---|---|
| 0 · Duyệt thiết kế và nguồn | Trước thực thi | Khóa phạm vi ngoài, mức tăng 10%, 16 khối, tiêu chí, tập đầu vào và ngân sách. Không sửa protocol hoặc nguồn nội bộ |
| 1 · Kiểm kê và triển khai | Ước 2–4 ngày công | Manifest dữ liệu, bảng cấu trúc, kiểm tra can thiệp, adapter và test. Chạy fixture, test bất biến, kiểm tra centered cosine, crossfit và Ruff. Dừng nếu không khả thi |
| 2 · Đo thử | 2–4 giờ dự trù | Bảng CPU/GPU, khớp bit, VRAM, dung lượng, dự toán cập nhật và biên bản quyết định |
| 3 · Phần A | Khoảng 26 giờ máy | WN18RR, FACT S1, RELATION S1. Ghi từng khối, kiểm tra độc lập từng bộ, báo cáo 27 ô hiệu chuẩn và 30 ô phát hiện cùng lan truyền. Dừng |
| 4 · Phần B | Khoảng 28 giờ máy | Khi được mở riêng, báo 8 chuyển tiếp, bảng cấu trúc và đồ thị điểm số. Dừng |
| 5 · Tổng hợp | Ước 0,5–1 ngày công | Đối chiếu dữ liệu Dev đã có, báo giới hạn, sai khác thiết kế, chi phí thực và phạm vi kết luận |

Mỗi chặng thực thi cần báo cáo và quyết định riêng trước khi chuyển tiếp. Đối chiếu độc lập từ checkpoint bằng cách dựng lại tập ID, kiểm tra bảo toàn, tính lại fold, δ, LTO, r, SED⁺, Q95, nhãn, AUROC và CI. Tách rõ kiểm chứng phép tính từ checkpoint với khả năng huấn luyện lại. Ghi riêng IMPLEMENTED, TESTED, EXECUTED, VERIFIED theo bằng chứng thực tế. Tài liệu này chỉ là kế hoạch.
