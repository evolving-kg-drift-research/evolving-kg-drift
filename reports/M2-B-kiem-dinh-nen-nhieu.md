# M2 · Khi nào SED⁺ phân biệt được dịch chuyển với nhiễu?

**12/12/2026 · Hướng B · Nghiên cứu Dev độc lập với M1 · G3 và H1 Production vẫn bị chặn**

**Kết luận.** Nền sáu cặp vẫn hữu ích để mô tả mức vượt nhiễu của nhóm. Trong thí nghiệm này, nó không tái tạo được phân phối của chuyển dịch ba cặp cùng seed ngay cả khi tín hiệu đứng yên. Chỉ đổi ngưỡng từ SED⁺ ≥ 2 sang Q95 không giải quyết được sai lệch. Nên giữ khoảng cách thô, độ vượt nền có dấu và SED⁺, tách việc hiệu chuẩn quyết định phát hiện thành phép kiểm riêng. Chưa có căn cứ thay phương pháp chính hoặc mở kiểm định H1.

## 1. Bằng chứng nào mới?

| Thí nghiệm | Đã làm | Kết luận cho phép |
|---|---|---|
| Mô phỏng hướng vector | 96 khối lặp, mỗi khối có 240 thực thể, 5 kịch bản và 3 mức dịch chuyển. Thêm một lần tạo dữ liệu đối chứng độc lập trong mỗi khối và kịch bản. | Biết chính xác nhóm đổi hướng và nhóm đứng yên. Đo được báo động sai, độ nhạy và nhiễu lan sang nhóm đứng yên trong cơ chế mô phỏng. |
| TransE-L2 | 180 thực thể, 360 cạnh, 3 seed, 4 nhánh, mốc 40 và 400 epoch. Có 12 lượt huấn luyện, mỗi lượt giữ cả hai mốc. | Biết chính xác cạnh và chỉ số nào bị thay. Đo được phản ứng của mô hình với can thiệp cấu trúc. Chưa có nhãn đổi nghĩa tự nhiên. |
| Kiểm tra kỹ thuật | Tính lại tỷ lệ từ khoảng cách gốc, đối chiếu từng fold, kiểm tra hành vi khi mất seed, thiếu hỗ trợ hoặc MAD bằng 0. | Xác minh được kết quả trên fixture. Chưa xác minh nhánh Production hay dữ liệu báo chí. |

Thiết kế ghi trong [design.json](../research_notes/M2-B-20261212/design.json) trước khi chạy, SHA-256 `6dc36200ee1a186173028155af47b225d698a41828c2a98bb0c9003cdb37a62d`. Đây là hồ sơ nội bộ, chưa phải đăng ký tiền nghiệm độc lập hay sửa đổi protocol. Các mức nhiễu, tương quan, góc và cấu trúc đồ thị là lựa chọn để thử độ bền của phương pháp. Chúng không phải thông số ước lượng từ A1.

## 2. Phép đo và giả định cần kiểm tra

Với mỗi thực thể còn hiện diện ở cả hai mốc, mỗi phép so sánh dùng Procrustes trực giao sau khi trừ trung bình của tập fit. Mỗi thực thể được đánh giá ở fold mà nó không tham gia fit. Khoảng cách là 1 − cosine. Gọi ba seed là 13, 37, 101. Gọi $T_i$ là trung vị của ba khoảng cách cùng seed qua hai mốc. Gọi $N_i$ là trung vị của sáu khoảng cách khác seed bên trong từng mốc, mỗi mốc ba cặp.

Với $B_i$ là nhóm tham chiếu đã bỏ thực thể $i$, đặt

$$m_i = \operatorname{median}_{j\in B_i} N_j,\qquad
a_i = \operatorname{median}_{j\in B_i}|N_j-m_i|.$$

$$r_i=T_i-m_i,\qquad SED_i^+=\frac{\max(0,r_i)}{1.4826a_i+10^{-4}}.$$

- **Đại lượng đo.** SED⁺ đo phần dương của dịch chuyển góc vượt trung vị của nhóm theo thang MAD. Điểm 0 bao gồm cả trường hợp $T_i$ dương nhưng dưới nền. Giữ $T_i$ và $r_i$ để phân biệt hai trường hợp. Không diễn giải SED⁺ là xác suất, thay đổi ngữ nghĩa hoặc tác động nhân quả.
- **Hai quy tắc.** So sánh SED⁺ ≥ 2 với quy tắc $T_i > Q_{0.95}(N_{B_i})$ của [đề cương, công thức (30)](../sources/huce_evolving_kg_modular_proposal(8).pdf). Q95 lấy phần tử thứ $\lceil 0.95m\rceil$ sau khi sắp tăng, với $m$ là số tham chiếu. Bằng đúng ngưỡng không bị gắn cờ. Phân vị áp dụng trên khoảng cách, không áp dụng vào SED⁺.
- **Vì sao Q95 có thể sai?** Nếu điểm đích và 79 tham chiếu hoán đổi được, không trùng giá trị, hạng của đích đều trên 80 vị trí. Vượt phần tử thứ 76 của 79 tham chiếu có xác suất 4/80. Điều kiện này chưa được bảo đảm khi một bên là trung vị ba cặp theo thời gian, bên kia là trung vị sáu cặp tạo thành hai tam giác dùng chung seed. Việc bỏ đích khỏi nhóm không xóa phụ thuộc qua phép căn chỉnh.
- **Phản ví dụ.** Trong [mô hình dấu hai điểm](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2-null.md), kỳ vọng khoảng cách một cặp theo thời gian là $0.01(1-\rho)$, còn cặp nội mốc là $0.01$. Khi sáu dấu độc lập, xác suất trung vị dương tương ứng với 3 cặp thời gian, 3 cặp tại một mốc và 6 cặp nội mốc là 32/64, 48/64 và 36/64. Đây là phản ví dụ về phân phối trung vị, chưa phải tỷ lệ báo động sai của SED⁺.

### Bốn nền được so sánh trên cùng một phép đo đích

| Tên trong mã | Cách tạo giá trị trên từng thực thể tham chiếu | Vai trò |
|---|---|---|
| `within6` | Trung vị cả sáu khoảng cách nội mốc | Mốc so sánh hiện hành |
| `left3` | Trung vị tam giác ở mốc đầu | Đúng ba cột đầu mà hàm matched n=3 hiện dùng |
| `right3` | Trung vị tam giác ở mốc sau | Xác định độ nhạy với lựa chọn đầu mút |
| `paired3` | Trung vị ba cặp cùng seed trên bản sao độc lập không dịch chuyển, biết đúng cơ chế nhiễu và tương quan của mô phỏng | Đo lợi ích tiềm năng nếu tạo được đối chứng khớp. Không thể mặc nhiên có bản sao này trên dữ liệu thật. |

Cả bốn dùng cùng phép đo đích, nhóm, fold, điều kiện hỗ trợ và quy tắc ngưỡng. Giữ [cấu hình M2](../configs/prod_m2_m3_m4_v1.yaml) với 64 chiều, đủ cả 5 fold mỗi phép, rank fraction ≥ 0,90, lỗi trực giao ≤ 10⁻⁶, chênh lệch phần dư ≤ 0,65, phần dư giữ lại ≤ 1,50. Bỏ đích xong phải còn ít nhất 50 tham chiếu, MAD ≥ 10⁻¹². Các nhóm có đủ hỗ trợ, chưa kiểm tra tình huống gộp nhóm nhỏ trên A1.

## 3. Báo động sai khi không có thực thể nào đổi hướng

Tạo hướng đơn vị 64 chiều, cộng nhiễu rồi chuẩn hóa. Ba nhóm 80 thực thể có hệ số nhiễu 0,40, 0,30 và 0,20 chia cho căn bậc hai của số chiều trên từng tọa độ. Mỗi không gian có phép quay riêng. Đối với cùng seed, nhiễu ở mốc sau theo công thức $\sigma_b(\rho X+\sqrt{1-\rho^2}Y)$, với $X,Y$ độc lập, phương sai đơn vị. Mốc đầu dùng $\sigma_a X$. Giá trị $\rho$ áp dụng trước chuẩn hóa và căn chỉnh. Kịch bản đuôi dày dùng Student t với 4 bậc tự do, chuẩn hóa phương sai. Kịch bản lệch mức dùng $\sigma_b=1.6\sigma_a$. Những thành phần còn lại giữ như kịch bản độc lập.

Mỗi ô là **tỷ lệ phần trăm trung bình**. Giá trị trong ngoặc là sai số chuẩn Monte Carlo theo điểm phần trăm, tính từ độ lệch chuẩn của 96 tỷ lệ cấp khối chia cho $\sqrt{96}$. Không coi các thực thể, cặp seed hoặc fold là lần lặp độc lập. Các kịch bản dùng chung biến ngẫu nhiên trong cùng khối để so sánh theo cặp.

| Kịch bản | 6 cặp, SED⁺ ≥ 2 | 6 cặp, Q95 | 3 cặp ghép, Q95 | Pseudo đối xứng ≥ 2 |
|---|---:|---:|---:|---:|
| Gaussian độc lập | 6,82 (0,22) | 9,22 (0,27) | 5,14 (0,20) | 0,96 |
| Tương quan +0,8 | 0,00 (0,00) | 0,00 (0,00) | 5,02 (0,19) | 2,60 |
| Tương quan −0,5 | 96,11 (0,16) | 97,17 (0,15) | 5,28 (0,24) | 1,26 |
| Nhiễu mốc sau ×1,6 | 12,23 (0,31) | 15,46 (0,30) | 4,94 (0,18) | 99,40 |
| Đuôi dày | 7,04 (0,20) | 7,01 (0,17) | 4,80 (0,19) | 4,37 |

**Kết quả chính.** Khi nhiễu độc lập, chênh lệch theo cặp của Q95 giữa nền ghép và nền sáu cặp là −4,08 điểm phần trăm, sai số chuẩn 0,31. Khi nhiễu hai mốc lệch nhau, Q95 dùng riêng mốc đầu báo 98,03%, dùng riêng mốc sau báo 0,00%. Do đó lấy ba cột đầu để khớp số cặp vẫn giữ thiên lệch lựa chọn mốc. Kết quả 0% chỉ cho biết chưa quan sát lần vượt ngưỡng trong mô phỏng hữu hạn này.

**Pseudo-drift cần báo riêng.** So sánh tỷ lệ 99,40% ở cột pseudo với 12,23% của SED⁺ trong cùng kịch bản. Cắt phần âm trước khi lấy trung bình không triệt tiêu sai lệch do khác mức nhiễu. [Ví dụ tái hiện](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py) có pseudo có dấu bằng 0 và pseudo SED⁺ bằng 5,16161. Nên dùng pseudo làm phép bác bỏ bổ sung và ghi cả hai chiều. Không lấy tỷ lệ pseudo vượt 2 làm ước lượng trực tiếp FPR theo thời gian.

## 4. Độ nhạy và ảnh hưởng lên thực thể không đổi

Mỗi nhóm có 8/80 thực thể mục tiêu xác định trước. Cùng một khối dùng lại hướng gốc, hướng tiếp tuyến, nhiễu và phép quay cho góc 0, 0,2 và 0,5 radian. Tại mục tiêu, thay hướng $u$ bằng $u\cos\theta+v\sin\theta$ với $v$ là tiếp tuyến đơn vị vuông góc. Dịch chuyển thật trước khi thêm nhiễu là $1-\cos\theta$, tương ứng khoảng 0,0199 và 0,1224.

| Kịch bản | Độ nhạy Q95 tại 0,2 rad, 6 cặp / ghép | Độ nhạy Q95 tại 0,5 rad, 6 cặp / ghép | Tỷ lệ báo ở thực thể không đổi tại 0,5 rad, 6 cặp / ghép |
|---|---:|---:|---:|
| Gaussian độc lập | 58,72% / 47,22% | 99,87% / 99,83% | 14,51% / 8,57% |
| Tương quan +0,8 | 0,00% / 98,74% | 62,28% / 100,00% | 0,00% / 29,07% |
| Tương quan −0,5 | 99,87% / 31,21% | 100,00% / 98,70% | 98,15% / 7,80% |
| Nhiễu mốc sau ×1,6 | 47,92% / 26,22% | 99,13% / 95,70% | 19,87% / 7,19% |
| Đuôi dày | 41,93% / 32,55% | 99,74% / 99,22% | 10,02% / 6,99% |

Ba điểm quyết định cách sử dụng kết quả:

1. Không xếp hạng phương pháp theo độ nhạy khi hai FPR khác nhau. Ví dụ tương quan −0,5 cho độ nhạy 99,87% nhưng chỉ tăng 2,21 điểm phần trăm so với cùng nhóm mục tiêu chưa can thiệp, sai số chuẩn 0,31.
2. Đối chứng ghép vẫn có thể báo nhầm khi một phần quần thể thay đổi. Với tương quan +0,8, tỷ lệ báo trên nhóm đứng yên tăng 24,19 điểm phần trăm so với chính nhóm này ở góc 0, sai số chuẩn 0,43. Vector đầu vào của nhóm đứng yên và nền ghép được giữ cố định. Khi fit lại, các thực thể đã dịch chuyển ở các fold khác vẫn tham gia ước lượng tâm và phép quay. Cross-fit chỉ loại fold của đích. Đối chứng ghép chưa đủ để thay phương pháp chính.
3. Trong kịch bản độc lập ở 0,2 rad, độ nhạy Q95 của nền sáu cặp lần lượt là 33,33%, 56,90%, 85,94% theo ba tầng nhiễu. Đây là tầng mô phỏng. Chưa thể suy ra độ nhạy thực của từng nhóm bậc trong KG báo chí.

## 5. Đối chứng TransE trên cùng một KG

Dùng [worker huấn luyện của dự án](../src/experiments/prod_m2_m3_m4.py) với seed 13, 37, 101, TransE-L2 64 chiều, margin 2 và tốc độ học 0,01. Đồ thị hai phía dùng một quan hệ `developed_by`, 90 sản phẩm và 90 tổ chức, số bậc 2, 4 và 6. Đây là fixture có tính đối xứng cao. Mọi nhánh dùng cùng số dòng, vị trí bộ ba khi huấn luyện và trật tự thực thể chuẩn khi đánh giá.

| Nhánh so với đồ thị gốc, 40 epoch | Kết quả |
|---|---|
| Chạy lại cùng dữ liệu và ánh xạ | Trọng số thực thể trùng từng bit với cả ba seed ở cả hai mốc epoch. Khoảng cách thời gian lớn nhất tại 40 epoch là 4,44 × 10⁻¹⁶. Cả hai quy tắc báo 0/180. |
| Chỉ hoán vị chỉ số lưu trữ rồi ánh xạ ngược bằng ID | KG giữ nguyên. SED⁺ ≥ 2 báo 12/180. Q95 báo 24/180. Cùng số seed không bảo đảm cùng khởi tạo và mẫu âm gắn với từng thực thể. |
| Đổi cạnh, giữ bậc và kiểu | 18 đầu mục tiêu, 72 cạnh bị thay, 72 cạnh mới, 66 đích liên đới và 96 thực thể không chạm trực tiếp. Kiểm tra không trùng cạnh, không đổi kiểu hay bậc. Hai quy tắc đều báo 0/18 mục tiêu. |

Ở nhánh đổi cạnh, $T_i$ trung bình lần lượt là 0,13350, 0,03478 và 0,00696 cho ba nhóm mục tiêu, liên đới và không chạm trực tiếp. Trong khi đó trung bình $r_i$ ở nhóm mục tiêu là −0,39354. Có phản ứng ở khoảng cách thô nhưng nền khác seed quá cao trong fixture này. Không dùng phân tích sau khi thấy kết quả để đổi ngưỡng. Không diễn giải nhóm không chạm trực tiếp như nhóm chắc chắn không đổi biểu diễn, vì các thực thể được huấn luyện chung.

**Ở 400 epoch, cả ba nhánh đều không đo được.** Toàn bộ 135/135 phép kiểm fold ở mốc này không đạt điều kiện hạng, tỷ lệ hạng từ 25/64 đến 27/64. Không phát hành SED⁺, Q95 hoặc tỷ lệ 0 thay thế. Dữ liệu ở 40 epoch có đủ 135/135 fold và là mốc đã chọn trước. Kết quả trên đồ thị nhỏ này không chứng minh corpus Production cũng suy biến ở 400 epoch.

## 6. Khuyến nghị cho D1–D5 và điều kiện chuyển H1

| Vấn đề | Hướng nghiên cứu được ưu tiên | Điều kiện còn thiếu |
|---|---|---|
| D1 · Phép đo | Giữ $T$, $r$, SED⁺ và thông tin về nhóm tham chiếu. Kiểm tra độ phân tán của cả ba thay vì chỉ đếm cờ. | Chứng minh trên Dev rằng sự thay đổi của $r$ không bị chi phối bởi thứ tự ID, phụ thuộc seed hoặc thay đổi mức nhiễu. |
| D2 · Phát hiện | Giữ SED⁺ liên tục cho giả thuyết H1. Báo riêng cờ Q95 và chẩn đoán ≥ 2. Ưu tiên thí điểm nền ghép thay vì lấy ba cột đầu. | Đăng ký trước cơ chế tạo bản sao không đổi trên KG thật, sai số hiệu chuẩn chấp nhận được, mức tác động tối thiểu và độ nhạy theo tầng. Chưa có xác nhận mức báo sai 5%. |
| D3 · Kiểm định | G3 phải kiểm cả ba phép thời gian, sáu phép nội mốc, 5/5 fold mỗi phép, danh tính seed, tính hữu hạn, LTO, hỗ trợ và MAD. Kiểm đối chứng âm, dương, lan truyền và độ lặp lại riêng. | M1 phải đạt G1/G2. G4 phải có panel recurring non-OOV đủ support, đủ biến thiên sau khử hiệu ứng cố định và mô phỏng power/MDE theo số cụm thực. Đăng ký WCB, LOTO và biên so sánh pseudo trước khi xem hệ số. |
| D4 · Fallback | Nếu lỗi hình học, dừng trước khi tính điểm. Chỉ thử d32 và Relative Landmark theo quy tắc được phê duyệt từ trước, hiệu chuẩn lại đầy đủ. | Khi hình học đạt nhưng độ nhạy thấp, điều tra nền và can thiệp. Không đổi anchor, loại nhóm bậc thấp hay chọn epoch theo số liệu vừa xem. |
| D5 · Độc lập | Đánh dấu toàn bộ M2-B là dữ liệu đã xem. Lần xác nhận sau dùng khối chưa tiếp xúc, chia nhóm QA và kiểm tra thời gian riêng. | Khóa danh sách thành viên, nguồn dùng chung, mapping, mã, quy tắc thiếu, nhật ký truy cập và toàn bộ quyết định trước W7. |

Hai mốc 0,50 về độ nhạy và 0,10 về báo sai nằm trong cấu hình đối chứng hiện hành. Không dùng chúng để chứng nhận mô phỏng hoặc tự quyết định điều kiện mới. Khi đối chứng dương thất bại, không chuyển sang kết luận xác nhận H1. Nếu drift không vượt qua phép bác bỏ hoặc thiếu lực thống kê, báo kết quả mô tả cùng bất định. Kết quả này chưa bác bỏ H1.

### Thí điểm tiếp theo khi M1 cho phép

1. Chọn các snapshot Dev theo quy tắc độc lập với kết quả. Giữ cố định ID chuẩn, thứ tự và các biến ngẫu nhiên theo thực thể. So sánh chạy lại, thay vị trí ID và chỉnh thứ tự bản ghi nhưng không đổi cạnh. Tách ảnh hưởng khởi tạo khỏi lấy mẫu âm.
2. Tạo nhánh đối chứng và nhánh can thiệp từ **cùng** snapshot. Tính lại đủ sáu cặp nội mốc ở đúng hai nhánh. Ghi chênh lệch cạnh thực, bộ ba trùng, thực thể mục tiêu, liên đới và vùng ngoài can thiệp. Dùng thêm một phép thay đổi giả không sửa cạnh. Không lấy chênh lệch giữa hai snapshot thật làm tác động riêng của can thiệp.
3. Định trước cách dựng nền ghép từ các lần lặp độc lập với nhánh kiểm tra. Kiểm cả khi có và không có thay đổi cục bộ, báo độ nhạy tại mức báo sai tương đương. Thử độ ổn định của phép căn chỉnh với các tập fit xác định trước bằng thông tin quá khứ. Chưa được dùng nhãn thay đổi để chọn anchor.
4. Đưa quy tắc đủ chín phép vào runner chính sau rà soát triển khai. [Mã hiện hành](../src/experiments/prod_m2_m3_m4.py) vẫn dùng `nanmedian` nên có thể che phép bị lỗi. [Ví dụ độc lập](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py) tái hiện 80/80 điểm hữu hạn dù mất một phép thời gian và hai phép nội mốc. Chỉ nhánh nghiên cứu này đã chặn trường hợp đó. Chưa thay đổi mã Production.

## 7. Cơ sở phương pháp và khả năng tái lập

Thiết kế mô phỏng và cách báo sai số Monte Carlo tham khảo [Morris, White và Crowther, 2019](https://pubmed.ncbi.nlm.nih.gov/30652356/). Việc tách nhánh đối chứng khớp và giữ nguyên tín hiệu vận dụng nguyên tắc của [Dubossarsky, Weinshall và Grossman, 2017](https://aclanthology.org/D17-1118/) từ nghiên cứu embedding từ. [Zhu và cộng sự, 2024](https://arxiv.org/abs/2408.08226) cho thấy các mô hình KGE có hiệu năng gần nhau vẫn có thể dự đoán khác nhau. Các công trình này hỗ trợ lựa chọn cách kiểm tra. Các tỷ lệ trên được đo riêng trong thí nghiệm M2-B.

- [Mã tạo đồ thị và huấn luyện](../scripts/m2_graph_controls.py), [đo và mô phỏng](../scripts/m2_calibration_study.py), [kiểm thử](../tests/scientific/test_m2_calibration.py), [bộ đọc kiểm tra độc lập](../research_notes/M2-B-20261212/verify.py).
- [Manifest đồ thị](../outputs/m2_method_b_20261212/graph/manifest.json) có SHA-256 `1616a9c95e28ae34107f9da5071ae3c2170127464d31c0968b89b6a30a13476d`. [Manifest kết quả](../outputs/m2_method_b_20261212/study_r2/manifest.json) có SHA-256 `dbf297e209e12a3974aec6cdfdff7c9a23a83fc7c1839233e05eefac86e13996`.
- [540 dòng tổng hợp](../outputs/m2_method_b_20261212/study_r2/simulation.csv), [từng khối](../outputs/m2_method_b_20261212/study_r2/blocks.csv), [kết quả TransE](../outputs/m2_method_b_20261212/study_r2/graph.csv) và [270 fold TransE](../outputs/m2_method_b_20261212/study_r2/graph_folds.csv) nằm trong thư mục outputs cục bộ, được Git bỏ qua. Mỗi tệp mô phỏng NPZ giữ lần lượt bản đối chứng riêng, góc 0, 0,2, 0,5 trong mỗi khối. Chín cột theo thứ tự 3 cặp thời gian, 3 cặp mốc đầu, 3 cặp mốc sau. Các cặp nội mốc theo thứ tự 13/37, 13/101, 37/101.
- Lần đầu ở `study/` hoàn tất mô phỏng rồi dừng ở lỗi hạng 400 epoch. Lần hai ở `study_r2/` ghi riêng tình trạng không đo được cùng lý do từng fold. Không thay thiết kế hoặc ngưỡng. Năm tệp khoảng cách và hai CSV mô phỏng trùng SHA-256 giữa hai lần. Đã kiểm tra lại 86.400 fold mô phỏng, 360 cặp tỷ lệ và sai số chuẩn cùng 270 fold đồ thị. Bản kiểm tra dùng thống kê thứ tự riêng, chứ không huấn luyện lại. Kết quả kiểm thử chọn lọc 102/102 và Ruff qua.
- Cây làm việc nền `bc161ff` có thay đổi từ trước. Dùng WSL Ubuntu, Python 3.11.18 và NumPy 2.2.6. Từ gốc dự án, dùng thư mục mới cho từng lần chạy.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src:.
python -B scripts/m2_graph_controls.py outputs/m2_b_repeat/graph
python -B scripts/m2_calibration_study.py outputs/m2_b_repeat/study outputs/m2_b_repeat/graph
python -B research_notes/M2-B-20261212/verify.py outputs/m2_b_repeat/study
python -B -m pytest -q tests/scientific/ tests/test_drift_crossfit.py tests/test_hard_invariants.py tests/kg_pipeline/test_stage_4_10_to_4_18_prod.py
ruff check --no-cache .
```
