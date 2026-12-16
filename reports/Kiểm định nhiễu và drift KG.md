# Tách nhiễu khỏi độ trôi KG

**Việc tiếp theo là nghiệm thu đầu ra 4.9 và tách riêng bước 4.10. Chưa chạy chuỗi Production 4.10–4.18.** Bản A1 bao phủ 3.126 bài nhưng đường xử lý tiếp theo có thể ghi sai nguồn, nhận bằng chứng thiếu ngày thu thập và đưa ánh xạ tương lai vào đồ thị. Sai lệch này đi vào cả ba seed, nên phép đo nhiễu M2 không thể tự loại bỏ. Với M2, nên giữ TransE-L2, căn chỉnh trực giao có tâm và độ vượt nền theo nhóm làm thiết kế chính đang được kiểm định. **Điểm $SED^+$ đo mức dịch chuyển biểu diễn so với nền huấn luyện lại của các thực thể cùng nhóm.** Để ước lượng tỷ lệ báo động giả khi tín hiệu không đổi, cần đối chứng khớp cách ghép seed và kiểm định trên dữ liệu độc lập. Trước W7 còn phải sửa cách chọn tập QA, xử lý suy luận thống kê suy biến và ràng buộc đúng dữ liệu bằng mã băm. ([Tiến độ](../docs/PROGRESS.md#L3), [protocol](../configs/protocol_v1.yaml), [kiểm tra số](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py))

Đánh giá ngày 12/12/2026 dựa trên bản làm việc có thay đổi chưa commit, nền `bc161ff`. Báo cáo dùng ba loại bằng chứng riêng biệt. **Đọc dữ liệu** mô tả A1 hoặc manifest Dev đã có. **Kiểm thử nhỏ** tái hiện đường lỗi hoặc bác bỏ một bảo đảm toán học, chưa cho biết tần suất trong thực tế. **Đề xuất** cho biết cách sửa và điều kiện nghiệm thu. Bốn phụ lục liên kết trong từng phần ghi đường dẫn mã, nguyên nhân, cách tái hiện, kiểm thử hồi quy cần bổ sung và công việc còn mở. Chưa có bản sửa hay chứng nhận Production trong đợt đánh giá này.

## 1. Khóa đúng lịch sử ở M1 trước khi đo nhiễu

### 4.9 đã đủ bài, còn phải đối soát từng claim

Đối chiếu bản A1 với bảng quyết định 8.746 dòng cho **3.126 ID duy nhất, toàn bộ thuộc INCLUDE** và khớp mã băm văn bản lưu trong metadata. Tệp ngày trung gian vẫn để DRAFT. Phải dùng bảng quyết định có thẩm quyền. Chưa tính lại toàn bộ mã băm từ nội dung gốc. Giữ nguyên 3.125 bản ghi V5 và một bài duyệt A1. Với bài cuối, giữ C1 và C3 cùng nguồn `manual_review_a1_v1`, để C2 ở `REVIEW_REQUIRED` ngoài KG. ([Hồ sơ M1](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M1.md), [manifest A1](../outputs/m1_s49_production_v5_a1_20261212/manifest.json), [quyết định](../decisions/decision_log.jsonl))

| Cờ ở đầu ra thô của 4.9 | Ontology đạt | Ontology chưa đạt | Tổng |
|---|---:|---:|---:|
| Đoạn trích khớp | 11.266 | 584 | 11.850 |
| Đoạn trích chưa khớp | 184 | 33 | 217 |
| Tổng | 11.450 | 617 | **12.067** |

Có **801 claim** cần kiểm tra lại ít nhất một cờ, tính bằng $217+617-33$. Cờ sơ bộ chưa quyết định độ đúng ngữ nghĩa. Có 218 bài không sinh claim và 89 bài khác chưa có claim đạt đồng thời cả hai cờ. Giữ các bài này trong mẫu số, phân biệt bài không có quan hệ hợp lệ với lỗi trích xuất. Cần kiểm tra riêng 238 trong 5.643 khóa tên xuất hiện dưới nhiều kiểu thực thể, chẳng hạn Google, song song với mẫu đại diện để ước lượng sai số chung. Đánh giá riêng lỗi nhập nhầm và tách nhầm sẽ cho biết hệ thống làm biến dạng bậc nút và tập thực thể ổn định ra sao. ([Đếm A1](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M1.md), [cách tạo cờ](../scripts/run_s49_batch_extract.py#L191), [Bast, Hertel và Prange, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.411/))

**Điều kiện để bắt đầu 4.10.** Khôi phục môi trường Python 3.10/3.11 được phép chạy pytest và PyArrow. Xác nhận W1 bằng đối chiếu nguồn thật. Tạo sổ liên kết tất định từ ID bài, phiên bản, vị trí claim gốc, mã băm và cache hoặc quyết định A1. Chứng minh không mất, trùng hay đổi nguồn sau khi lọc. Tách runner để mỗi lệnh chỉ ghi một stage vào thư mục mới, yêu cầu manifest stage trước, kiểm kết quả, lập báo cáo rồi dừng. Cần có thử nghiệm từ chối thư mục đã chứa dữ liệu, kết thúc 4.10 chưa có FactVersion và chặn 4.14 nếu 4.13 trượt. ([M1-A01, M1-A02](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M1.md), [runner gộp](../src/kg_pipeline/stage_4_10_to_4_18_prod.py#L812), [quy tắc dừng](../AGENTS.md))

### 4.10–4.14 quyết định chứng cứ nào được tạo trạng thái

**4.10 — chuẩn hóa thời gian.** Tách thời gian sự việc có hiệu lực, thời điểm công chúng quan sát được bằng chứng và thời điểm hệ thống tải dữ liệu. Với mỗi claim phải có đúng một dòng ở từng tệp `claims_temporal.parquet`, `evidence_time_provenance.parquet` và `temporal_extraction_audit.csv`, kể cả dòng bị cách ly. Với đầu vào A1 hiện tại, đối chiếu 12.067 ID ở cả ba tệp, hash văn bản và phiên bản chứa đúng đoạn trích. Bản lưu Wayback khớp blob có ưu tiên. Trong phạm vi nguồn đã phê duyệt, bậc hai cần ngày xuất bản hợp lệ và bằng chứng ngày đó không muộn hơn lúc tải. Không dùng ngày sửa hoặc ngày tải làm thời điểm quan sát. Hàm hiện có thể cho qua khi thiếu ngày tải hoặc quyết định là EXCLUDE. Cần từ chối tại đây, kiểm cả ngày Việt Nam, nhiều bản của một URL, sửa sau công bố và thiếu múi giờ. Việc gán cố định nguồn Gemini ở hai nhánh FactVersion và dùng hash đoạn trích làm hash blob cũng phải sửa trước khi bàn giao. ([Đặc tả 4.10](../docs/data_pipeline_spec.md#L1227), [M1-A02, M1-A03](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M1.md), [phân loại rò rỉ thời gian của Kapoor và Narayanan](https://arxiv.org/pdf/2207.07048))

**4.11–4.12 — phân xử rồi ghi lịch sử.** Một câu phủ định chưa đủ căn cứ rút fact đang hoạt động. Runner tạo RETRACTION khi gặp phủ định và có fact hiện hành, chưa gọi điều kiện S4, rồi vẫn giữ fact trong tập đang hoạt động. Kiểm chuỗi khẳng định, phủ định hai lần, khẳng định lại. Thiếu căn cứ phải chờ duyệt, một lần rút hợp lệ chỉ tạo một sự kiện, lần khôi phục phải được phân loại đúng. Cách ly hai cờ phủ định và suy đoán cùng bật. Giữ FactVersion nối tiếp với bằng chứng và tham chiếu phiên bản bị thay. A1 có 1.425 đề xuất `is_CEO_of` thô và không có `valid_from` tường minh. Theo 3B-1, giữ lịch sử hợp lệ nhưng không ép cạnh này vào KGE bằng ngày đăng bài. Báo riêng độ phủ bị mất. ([M1-A04](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M1.md), [S4](../src/kg_pipeline/support_policy.py#L762), [AMEND-2026-007](../amendments/AMEND-2026-007.yaml))

**4.13 — dừng để kiểm định độc lập.** Gold-50 có 66 dương giả và 112 âm giả theo ghép nghiêm ngặt. Kết quả 26/26 của trường giai đoạn chỉ xét nhóm `developed_by` đã ghép đúng. Con số 13/426 là số lượt nhắc bị biến đổi. Kiểm định mù R01 có 52/75 trường hợp rõ nhãn đúng và 87% khi gán trọng số theo hai tầng của nhóm ONGOING gốc. Các mẫu số này không thể thay cho độ chính xác liên kết thực thể toàn KG. Đo trực tiếp đúng ID, quan hệ, thời gian, đoạn trích, xử lý tranh chấp và sao chép nguồn trên tham chiếu độc lập. Kiểm nội dung, phạm vi và kết quả của phụ lục thay vì chỉ kiểm tệp tồn tại. **4.14** mới khóa phiên bản ontology, quy tắc ID, extractor kèm ngoại lệ A1, mapping, bộ phân xử, snapshot builder, môi trường và cấu hình khi pilot đã đạt. ([M1-A05](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M1.md), [Gold-50](../outputs/s49_gold50_v20_eval/gold50_stage_and_er_audit.json), [R01](../docs/audit/S3A-BLIND-80-R01/REPORT.md), [điểm dừng 4.13](../docs/data_pipeline_spec.md#L1385))

### 4.15–4.18 cần kiểm lại từ lịch sử đến Parquet và Neo4j

**4.15–4.16.** Đếm thay đổi trạng thái trong `kg_events.parquet`, gộp nhiều nguồn cùng xác nhận một thay đổi. Báo thêm, rút và lặp cạnh theo quan hệ, độ dài khoảng, giao thực thể, số anchor và khả năng có câu hỏi lặp lại. Chọn mốc không tách sự kiện đồng thời, mục tiêu 10 snapshot trong khoảng 8–12. Lịch 9 snapshot cách hai tháng là phân tích độ nhạy đã đăng ký. Tuyệt đối không chọn lịch theo drift hoặc MRR. Nghiên cứu dự báo liên kết cho thấy mức lặp và loại quan hệ có thể quyết định hiệu năng. Đây là lý do kiểm sự khác biệt giữa số sự kiện và biến động đồ thị chiếu, chưa xác nhận lịch nào tốt nhất cho dự án. ([Quy tắc mốc](../src/kg_pipeline/acceptance_temporal.py#L236), [Gastinger và cộng sự, IJCAI 2024](https://www.ijcai.org/proceedings/2024/0444.pdf), [TGB 2.0, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/fda026cf2423a01fcbcf1e1e43ee9a50-Abstract-Datasets_and_Benchmarks_Track.html))

**4.17.** Bốn phản ví dụ độc lập đối với hàm chiếu ở mốc 01/01/2025 UTC cho thấy phải kiểm cả thời điểm chấp nhận, ánh xạ và chuỗi thay thế. Việc sắp theo thời điểm nhận biết rồi lấy bản mới nhất làm mất hiệu lực theo thời gian thực. Kết quả dưới đây từ hàm tách riêng, chưa biết tần suất trên corpus. ([M1-A06 và mã tái hiện](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M1.md), [quy tắc ST-01](../docs/data_pipeline_spec.md#L1548), [hàm chiếu](../src/kg_pipeline/stage_4_10_to_4_18_prod.py#L567))

| Tình huống thử | Số cạnh đúng | Hàm trả về |
|---|---:|---:|
| Chỉ chấp nhận vào KG năm 2026 | 0 | 1 |
| Chỉ biết ánh xạ năm 2026 | 0 | 1 |
| Đã biết quyết định rút nhưng đến 2026 mới có hiệu lực | 1 | 0 |
| Bản con hết hạn tại mốc, bản cha đã bị thay | 0 | 1 |

Dùng lại điều kiện trong [bộ dựng snapshot](../src/temporal/snapshot.py#L419), đối chiếu ST-01 và quy tắc ngày bắt đầu theo từng quan hệ. Dựng độc lập hai lần từ đầu vào bất biến, so mã băm đồ thị, chứng cứ hỗ trợ và bản ghi loại trừ. Chỉ so hai danh sách cạnh trong bộ nhớ chưa kiểm tra được tệp phải bàn giao.

**4.18 — rủi ro mất dữ liệu.** Mặc định ghi Neo4j đang tắt. Khi bật, [hàm ghi](../src/kg_pipeline/stage_4_10_to_4_18_prod.py#L716) xóa toàn bộ nút trong cơ sở dữ liệu được chọn, có thể lặp lại khi dọn. Chưa thấy bằng chứng mất dữ liệu. Loại lệnh xóa toàn bộ, xác minh đúng cơ sở dữ liệu trống dành riêng cho lần chạy, từ chối ghi khi có dữ liệu lạ và giữ bản Production. Đọc lại Parquet từ đĩa, so tập nút và cạnh hai chiều với Neo4j. Phép thử thay một cạnh giữ nguyên số dòng phải thất bại. **G1 và G2 chỉ được trình nghiệm thu khi có bằng chứng độc lập trên dữ liệu thật**, bao gồm cả kiểm tra thời gian, ánh xạ, dựng lại, độ đúng và khả năng tạo QA. ([M1-A07](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M1.md), [quy trình nghiệm thu](../docs/gates_and_freeze.md#L29))

## 2. M2 đo độ vượt nền của nhóm, cần lưu đủ chín phép so sánh

### Mô hình và hệ quy chiếu

Mỗi snapshot dùng TransE-L2 huấn luyện riêng, năng lượng bộ ba $E(h,r,t)=\|h+r-t\|_2$ và mất mát $[\gamma+E^+-E^-]_+$ với $[z]_+=\max(0,z)$. Cấu hình runner hiện đặt $d=64$, tốc độ học 0,01, biên 2, chuẩn hóa thực thể và 400 epoch. Với 10 mốc và ba seed 13, 37, 101 sẽ có **30 quỹ đạo huấn luyện**. Các điểm lưu 300, 400, 500 epoch của cùng quỹ đạo phụ thuộc nhau. Cần ghi hash checkpoint, mapping, cấu hình thực thi, số cập nhật bị bỏ sau khi thử lấy mẫu âm và biến động từng seed. Chiều embedding vẫn để mở trong cấu hình khoa học. ([Mô hình](../src/kge/model.py#L60), [cấu hình chạy](../configs/prod_m2_m3_m4_v1.yaml), [cấu hình KGE](../configs/kge.yaml))

[Bordes và cộng sự, NeurIPS 2013](https://proceedings.neurips.cc/paper_files/paper/2013/file/1cecc7a77928ca8133fa24680a88d2f9-Paper.pdf) cung cấp cơ sở cho mô hình dịch chuyển. [Zhu và cộng sự, Findings EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.19.pdf) ghi nhận 8–39% truy vấn dự báo liên kết có dự đoán bất đồng giữa các mô hình KGE có hiệu năng gần nhau trong thí nghiệm của họ. [Schumacher và cộng sự, GEM 2021](https://gem-ecmlpkdd.github.io/papers/GEM_1.pdf) cũng phân biệt độ ổn định của điểm tổng hợp với từng dự đoán trên node embedding. Bản thảo [Méroué, Gandon và Monnin, arXiv 2026](https://arxiv.org/abs/2606.03365) cung cấp thêm bằng chứng trực tiếp về KGE. Các kết quả này ủng hộ kiểm tra từng seed và từng thực thể. Chúng không xác lập ba seed là đủ để ước lượng một xác suất đuôi cho KG này.

Xét hai mốc liên tiếp $a,b$. Giữ thực thể có mặt ở cả hai mốc. Tính bậc tại $a$ theo cả đầu và đuôi, chia nhóm 0–2, 3–5 và từ 6 trở lên. Bên trong mỗi nhóm, sắp theo hash có định danh chuyển tiếp rồi chia vòng vào năm phần. Khi đo thực thể $e$, lấy $F$ là bốn phần còn lại để ước lượng phép căn chỉnh. Dùng đúng phân hoạch này cho thời gian và nhiễu. Nếu để $e$ góp vào phép xoay dùng để đo chính nó, phép khớp có thể hấp thụ một phần dịch chuyển cần đo. ([Runner M2](../src/experiments/prod_m2_m3_m4.py#L412), [crossfit](../src/drift/crossfit.py#L16))

Gọi $A=X_a-\bar x_{a,F}$, $B=X_b-\bar x_{b,F}$ là hai ma trận sau khi trừ trung bình riêng của tập khớp. Với vector hàng, mã đưa **b về a**. Công thức dùng cho từng cặp checkpoint là

$$
B_F^\top A_F=U\Sigma V^\top,\quad Q=UV^\top,\qquad
Q\in\arg\min_{Q^\top Q=I}\|B_FQ-A_F\|_F^2.
$$

$$
d_e=1-\operatorname{clip}\left(\frac{\langle A_e,B_eQ\rangle}{\|A_e\|_2\|B_eQ\|_2},-1,1\right)\in[0,2].
$$

Với trực giao, hai hạng bình phương chuẩn trong mục tiêu là hằng số, nên tối thiểu hóa sai số tương đương tối đa hóa vết $\operatorname{tr}(Q^\top B_F^\top A_F)$. Nghiệm SVD tối ưu sai số bình phương trên $F$. Độ đo trên phần giữ lại dùng góc, tương đương nửa bình phương khoảng cách giữa hai hướng đơn vị. Chuẩn dưới $10^{-12}$ khiến góc không xác định. Căn tâm loại dịch chuyển chung của hệ tọa độ. Một thay đổi đồng bộ của toàn bộ anchor cũng có thể bị hấp thụ, nên kết luận chỉ nói về **dịch chuyển tương đối với hệ quy chiếu**. ([Schönemann, 1966](https://web.stanford.edu/class/cs273/refs/procrustes.pdf), [mã SVD](../src/drift/crossfit.py#L39))

Nên giữ phép trực giao vì bảo toàn hình học nội bộ sau căn tâm. Tính cosine affine và L2 với nền riêng từng metric để đánh giá vai trò của gốc tọa độ và biên độ. Một ánh xạ phi tuyến linh hoạt hơn có thể làm mất biến động cần đo. Nếu cần một kiểm tra không dùng căn chỉnh, có thể đăng ký thêm độ giao lân cận top-k trên cùng tập ứng viên và quy tắc hòa điểm. Cách này đo thay đổi lân cận và nhạy với thứ hạng sát ngưỡng. [Hamilton và cộng sự, ACL 2016](https://aclanthology.org/P16-1141.pdf) là tiền lệ cho căn chỉnh theo thời gian trên từ. [Dubossarsky và cộng sự, ACL 2019](https://aclanthology.org/P19-1044/) cho thấy cần thận trọng với nhiễu căn chỉnh trong ngữ cảnh đó. Đây là lý do kiểm chéo, chưa phải bằng chứng trực tiếp cho TransE.

### G3 phải chặn lỗi trước khi lấy trung vị

Với $R_S=\|B_SQ-A_S\|_F/\|A_S\|_F$ và $H$ là phần giữ lại, nhánh hiện tại kiểm $\|Q^\top Q-I\|_F/d\le10^{-6}$, tỷ lệ hạng tối thiểu 0,90, $R_H\le1{,}50$ và $R_H-R_F\le0{,}65$. Tuy nhiên, tỷ lệ hạng đang chia cho $\min(d,|F|-1)$. Ví dụ 40 mẫu trong 64 chiều cho hạng 39 nhưng tỷ lệ báo 1. Hướng trong phần không gian chưa xác định có thể thay đổi mà mất mát trên $F$ giữ nguyên. Bắt buộc lưu hạng tuyệt đối, cả hai tỷ lệ, phổ kỳ dị, ngưỡng số học, số mẫu khớp và các sai số theo fold. Đối chiếu mẫu số, quy tắc gap và ngưỡng trực giao giữa quyết định cũ, amendment và mã. Dừng nếu suy biến hoặc thẩm quyền chưa thống nhất. ([M2-04](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2.md), [quyết định cũ](../decisions/decision_log.jsonl#L9), [amendment 2C](../amendments/AMEND-2026-007.yaml), [cách tính hạng](../src/drift/crossfit.py#L39))

**M2-01 là lỗi kỹ thuật cần sửa trước phép đo.** Mỗi chuyển tiếp cần $5\times(3+6)=45$ kết quả fold cho metric chính. Hàm căn chỉnh có thể trả giá trị thiếu khi một phép khớp thất bại, nhưng `nanmedian` ở runner bỏ qua chúng và bảng G3 tổng hợp chỉ báo fold của ba phép theo thời gian. Trên 80 thực thể giả lập, số fold đạt là `[5,5,0]` theo thời gian và `[5,5,5,5,0,0]` cho nhiễu. **80/80 thực thể vẫn có điểm hữu hạn**. Kiểm thử gọi hàm crossfit thật và tái tạo phép tổng hợp, chưa chạy toàn bộ runner. Cần kiểm đúng danh tính seed, cặp, 5/5 fold từng phép trước khi cho qua G3. Với lỗi chuẩn vector cục bộ, ghi thiếu theo thực thể và lý do, tránh tính trung vị trên phần còn lại hoặc gán 0. ([Phép thử số](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py), [tổng hợp](../src/experiments/prod_m2_m3_m4.py#L435), [G3 hiện tại](../src/experiments/prod_m2_m3_m4.py#L511))

### Từ khoảng cách đến độ trôi đã chuẩn hóa

Đặt $S=\{13,37,101\}$. So hai mốc với cùng seed để đo thời gian. Trong từng mốc, so ba cặp seed khác nhau để đo bất ổn khi học lại trên đồ thị cố định. Sau căn chỉnh riêng từng cặp, tính

$$
\delta_{e,\mathrm{time}}=\operatorname{med}_{s\in S}d_e((a,s),(b,s)),\qquad
N_{e,t,ij}=d_e((t,i),(t,j)),\qquad
u_e=\operatorname{med}_{t\in\{a,b\},\ i<j}N_{e,t,ij}.
$$

$u_e$ lấy trung bình giá trị thứ ba và thứ tư sau khi sắp sáu khoảng cách. Đó là số lưu ở `null_median`. Mỗi seed tại một mốc góp vào hai cặp. Sáu khoảng cách không độc lập. Sau khi gộp nhóm bậc thưa theo quy tắc định trước, lấy $\mathcal R_e$ là tập thực thể đủ điều kiện trong nhóm của $e$, **loại chính $e$** và yêu cầu ít nhất 50 thực thể còn lại. ([Phép ghép](../src/experiments/prod_m2_m3_m4.py#L441), [gộp nhóm và loại mục tiêu](../src/drift/crossfit.py#L180))

$$
m_e=\operatorname{med}_{j\in\mathcal R_e}u_j,\qquad
s_e=\operatorname{med}_{j\in\mathcal R_e}|u_j-m_e|,
$$

$$
r_e=\delta_{e,\mathrm{time}}-m_e,\qquad
SED_e^+=\frac{\max(0,r_e)}{1{,}4826\,s_e+10^{-4}}.
$$

Hai bước loại mục tiêu phục vụ hai việc khác nhau. Cross-fit tránh cho thực thể tự khớp khi đo khoảng cách. Leave-target-out tránh cho độ nhiễu riêng của nó kéo tâm nhóm. Các thực thể vẫn dùng chung mô hình và có thể làm anchor cho nhau. $s_e$ là độ lệch tuyệt đối trung vị giữa các **trung vị nhiễu thực thể**. Nếu thiếu hỗ trợ thì không đủ nền để tính. Nếu $s_e<10^{-12}$ thì giữ $r_e$ nếu có và đánh dấu `ZERO_MAD` cho điểm chuẩn hóa. Hệ số 1,4826 gắn với quy chuẩn Gaussian của MAD. Phân phối trung vị khoảng cách bị chặn và phụ thuộc không mặc nhiên chuẩn. **Ngưỡng 2 không suy ra p-value hay mức ý nghĩa 5%.** ([Hàm tính điểm](../src/drift/crossfit.py#L224), [Rousseeuw và Croux, JASA 1993](https://wis.kuleuven.be/stat/robust/papers/publications-1993/rousseeuwcroux-alternativestomedianad-jasa-1993.pdf))

**Ví dụ minh họa.** Khi $\delta=0{,}16$, $m_e=0{,}10$ và $s_e=0{,}02$, ta có $r=0{,}06$ và $SED^+\approx2{,}017$. Ngay cả khi $u_e=0{,}18$, điểm vẫn như vậy. Dịch chuyển theo thời gian có thể thấp hơn nhiễu riêng nhưng cao hơn nền của nhóm. Vì vậy lấy `delta_time - null_median` sẽ tái tạo sai $r$. Để tái lập cần xuất cả chín khoảng cách, phân nhóm trước và sau gộp, mã băm tập tham chiếu, $u_e,m_e,s_e$, số hỗ trợ, lý do thiếu, chẩn đoán từng fold, hash mapping, checkpoint và cấu hình hiệu lực. Từ chối khi cặp hoặc cấu hình thực chạy khác manifest. ([M2-06](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2.md), [các cột hiện xuất](../src/experiments/prod_m2_m3_m4.py#L533))

## 3. Ba cặp cùng mốc vẫn có thể cho nền sai khi tín hiệu đứng yên

### Phản ví dụ định lượng về ghép seed

Xét một mô hình đơn giản với anchor cố định, căn chỉnh hoàn hảo, hướng đo được $x_{t,i}=(\sqrt{0{,}99},0{,}1Z_{t,i})$ và sai số dấu $Z=\pm1$ đồng xác suất. Tín hiệu thật không đổi. Khoảng cách hai hướng là $0{,}01(1-ZZ')$, bằng 0 hoặc 0,02. Giả sử các seed độc lập, còn hai lần dùng cùng seed ở hai mốc có tương quan $\rho$. Khi đó

$$
\mathbb E[d_{\mathrm{time,pair}}]=0{,}01(1-\rho),\qquad
\mathbb E[d_{\mathrm{within,pair}}]=0{,}01.
$$

Với $\rho=0{,}8$, kỳ vọng mỗi cặp thời gian là 0,002, chỉ bằng một phần năm kỳ vọng nội mốc. Nếu $\rho<0$ thì chênh lệch đảo dấu. Đây là mô hình minh họa, chưa ước lượng $\rho$ trên KG. Mã thực gắn chuỗi khởi tạo với vị trí ID. Thêm một ID đứng đầu có thể đổi khởi tạo của thực thể cũ dù dùng cùng seed. Do đó cần đo độ nhạy với thay đổi đánh số. ([Dẫn giải](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2-null.md), [mapping](../src/kge/contract.py#L130), [khởi tạo](../src/kge/model.py#L60))

Ngay cả khi **cả sáu dấu độc lập**, tức phân phối từng khoảng cách khớp hoàn toàn, vẫn còn khác biệt do chia sẻ checkpoint. Có $2^6=64$ cấu hình đồng xác suất. Tại một mốc, bộ ba dấu hoặc đồng nhất, hoặc có đúng hai cặp khác dấu. Xác suất trường hợp sau là $6/8$. Với hai mốc, trung vị sáu khoảng cách dương chỉ khi cả hai đều có dấu hỗn hợp. ([Liệt kê 64 cấu hình bằng Python](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_null_pairs.py))

| Thống kê | Điều kiện trung vị dương | Xác suất chính xác trong ví dụ |
|---|---|---:|
| 3 cặp cùng seed qua hai mốc | Ít nhất hai trong ba cặp rời khác dấu | 32/64 |
| 3 cặp khác seed ở một mốc | Bộ ba dấu không đồng nhất | 48/64 |
| 6 cặp khác seed gộp hai mốc | Cả hai bộ ba không đồng nhất | 36/64 |

Đây là xác suất trung vị dương **trước** khi tính nền nhóm và MAD. Phản ví dụ bác bỏ bảo đảm rằng khớp số cặp sẽ khớp phân phối. Nó không ước lượng tỷ lệ báo động giả của $SED^+$ và không chứng minh chiều sai lệch trong dữ liệu thật. Phiên bản `matched_n3` hiện lấy đúng ba cột đầu, tức mốc $a$. Đảo thứ tự hai đầu trong ví dụ thử làm kết quả đổi từ 0,1 sang 0,3. Nên gọi đúng là nền riêng mốc đầu, báo song song mốc cuối. Xét cả 20 cách chọn ba trong sáu chỉ là phân tích độ nhạy nếu được duyệt. Các tổ hợp đó vẫn chia sẻ dữ liệu. ([M2-02](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2.md), [hàm lấy ba cột](../src/drift/crossfit.py#L371))

### Đối xứng pseudo-drift chưa loại thiên lệch do cắt dương

Đặt $p_{e,t}=\operatorname{med}_{i<j}N_{e,t,ij}$. Gọi $Z_e(x\mid y)$ là phép tính $SED^+$ dùng $x_e$ làm giá trị so sánh và $y$ làm nền nhóm đã loại $e$. Mã hiện tính

$$
P_e=\tfrac12\left[Z_e(p_a\mid p_b)+Z_e(p_b\mid p_a)\right].
$$

Phép này bất biến khi đổi mốc. Tuy nhiên, nếu hai độ vượt có dấu là $-c,+c$ và cùng mẫu số $s>0$, trung bình có dấu bằng 0 còn trung bình sau cắt dương là $|c|/(2s)$. Thử 51 thực thể, $p_a$ từ 0,100 đến 0,150 bước 0,001 và $p_b=p_a+0{,}2$. Thực thể giữa có MAD 0,013, độ vượt đối xứng có dấu 0 và **pseudo $SED^+=5{,}16161$**. Do đó nên báo riêng hai chiều, trung bình có dấu và tỷ lệ pseudo vượt 2. Chữ `fpr` trong tên trường chưa chứng minh tỷ lệ dương giả của chỉ số thời gian. Giữ đối chứng này để kiểm tra xem cùng bất ổn huấn luyện có tạo quan hệ với QA hay không. ([M2-03](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2.md), [hàm đối xứng](../src/drift/crossfit.py#L345), [kiểm thử](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py))

### Đọc đúng kết quả Dev và lựa chọn thiết kế

[Manifest Dev 400 epoch](../outputs/m2_m3_m4_dryrun_20261210/prod_m2_m3_m4_manifest.json) ghi đủ fold **thời gian** ở 9/9 chuyển tiếp. Tỷ lệ pseudo vượt 2 nằm trong khoảng 1,12–11,82%. Hai chuyển tiếp có phép can thiệp ghi nhận số liệu sau. Đây là dữ liệu chạy thử cũ, tách khỏi kết quả 40 epoch và khỏi bản A1.

| Chuyển tiếp | Nhóm được chọn can thiệp vượt 2 | Nhóm không chạm trực tiếp vượt 2 |
|---|---:|---:|
| T05 → T06 | 49/142 = 34,51% | 20/810 = 2,47% |
| T09 → T10 | 58/244 = 23,77% | 50/1.609 = 3,11% |

Cả hai tỷ lệ ở nhóm can thiệp đều thấp hơn mốc 0,50 trong [cấu hình](../configs/prod_m2_m3_m4_v1.yaml). T09 → T10 tách bậc 0–2 cho 26/208, bậc từ 3 cho 32/36. Nhưng ở nhóm bậc từ 3, 42/178 thực thể không chạm trực tiếp cũng vượt 2. Không thu hẹp mẫu sau khi thấy kết quả. [Mã can thiệp](../src/experiments/prod_m2_m3_m4.py#L555) sửa $b$ thành $b^*$ rồi so với $a$ trên nền $a,b$ cũ. Nút mới có thể trùng nút cũ, khác loại hoặc làm thay đổi lân cận gián tiếp. Cả biến động thật giữa hai mốc và hiệu ứng lan truyền còn hiện diện. Những tỷ lệ này cảnh báo độ nhạy thấp ở phép thử đang có, chưa đủ để kết luận độ nhạy hay tỷ lệ dương giả trên Production. ([M2-05](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2.md))

| Phương án | Giá trị và giới hạn | Quyết định đề xuất |
|---|---|---|
| Ba seed, sáu khoảng cách, nền nhóm và MAD | Tận dụng checkpoint sẵn có, ổn định hơn dựa duy nhất vào vài khoảng cách riêng của một thực thể khi nhóm đồng nhất. Có thể che khác biệt nội nhóm. | Giữ làm phép đo tương đối chính. Báo cả $r$, độ phủ và độ nhạy theo bậc. |
| Qn, KNN hoặc ba cặp | Cho biết độ nhạy với mẫu số, nhóm hoặc mốc. Qn hiện có thể giảm hỗ trợ xuống 2, KNN giảm k, nên nhiều yếu tố thay cùng lúc. | Cố định cùng tập tham chiếu khi so thang MAD với Qn. Báo thay đổi tập riêng. Chỉ bổ sung nhánh sau duyệt. |
| Phát lại cùng KG và cùng seed, rồi hoán vị ID có ánh xạ ngược | Phát hiện lỗi tái lập và ảnh hưởng thứ tự khởi tạo. Lần phát lại y hệt có thể luôn bằng 0. | Làm trước trên dữ liệu thử. Không lấy duy nhất phép này để ước lượng báo động giả. |
| Đối chứng cặp trên các bản sao cùng KG | Giữ ba cặp rời qua hai phía, cùng fold, LTO và xử lý thiếu. Tốn thêm huấn luyện, kết quả phụ thuộc cơ chế nhiễu được mô phỏng. | Nếu cần tuyên bố hiệu chuẩn xác suất, đăng ký trước cơ chế gây nhiễu phi ngữ nghĩa và các khối độc lập cho hiệu chuẩn, kiểm định. Mọi seed bổ sung cần phê duyệt. |
| So $b$ với $b^*$ và mốc $b$ không can thiệp | Tách can thiệp khỏi trôi lịch sử. Thay cạnh vẫn có thể lan xa qua training. | Giữ phép cũ làm thử sức chịu đựng. Đăng ký thêm liều, mẫu, quy tắc bảo toàn loại, số cạnh thực đổi và báo riêng nhóm bị tác động gián tiếp. |

Lựa chọn này bám nguyên tắc thiết kế đối chứng phản ánh cơ chế sinh dữ liệu của [Dubossarsky, Weinshall và Grossman, EMNLP 2017](https://aclanthology.org/D17-1118/), áp dụng tương tự sang KG. Chưa bài nào trong tập tài liệu xác nhận đồng thời ba seed, sáu khoảng cách, năm fold, 50 tham chiếu và ngưỡng 2 của dự án. **Chặn G3 khi thiếu một phép căn chỉnh bắt buộc hoặc chẩn đoán suy biến.** Khi đủ hình học nhưng đối chứng chưa thuyết phục, báo riêng giới hạn đo lường, trình quyết định phạm vi kết luận trước W7. Không thay null, epsilon, ngưỡng hay mẫu theo RR, H1 hoặc độ lớn drift. ([M2-01 đến M2-07](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2.md), [thiết kế đối chứng theo cặp](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M2-null.md))

## 4. Chốt đáp án và tập B trước khi so sánh M3–M4

### Kiểm định câu hỏi trước khi gắn điểm drift

Ở $a$, giả sử có đường $h\xrightarrow{r}m\xrightarrow{s}g$. Tại $b$, cạnh cuối chuyển sang $x$ còn $g$ vẫn xuất hiện ở nơi khác. Thử nghiệm cô lập xác nhận runner vẫn chấm $g$, thậm chí tập đáp án khác dùng để lọc có thể loại $x$ đúng. Phải xác minh lại đáp án, đường hỗ trợ, cạnh trực tiếp tạo lối tắt và quan hệ còn tồn tại theo từng cutoff. Cần quyết định trước cách xử lý một câu hỏi giữ nguyên nội dung nhưng thay đáp án hoặc đường hỗ trợ. Giới hạn toàn bộ mẫu vào đường ổn định sẽ đổi câu hỏi nghiên cứu. ([M4-Q01 và ví dụ](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M34.md), [runner](../src/experiments/prod_m2_m3_m4.py#L915), [Jain và cộng sự, EMNLP 2020](https://doi.org/10.18653/v1/2020.emnlp-main.305))

**Khóa bảng query × transition và điều kiện đủ cho từng giả thuyết trước khi ghép M2.** Hiện chỉ cần thay cờ khả dụng drift thành sai trong ví dụ giữ nguyên đồ thị thì số quan sát H2 và H3a đều từ 1 xuống 0. Lệnh bỏ hàng khi thiếu điểm của thực thể hỗ trợ áp tiêu chí H1 cho cả hai so sánh khác. Kiểm thử sửa lỗi phải giữ nguyên số hàng và hash A/B/C của H2, H3a khi chỉ đổi khả dụng M2. Báo số loại theo từng lý do, trước và sau lọc. ([M4-Q02](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M34.md), [điểm lọc chung](../src/experiments/prod_m2_m3_m4.py#L949), [quần thể trong protocol](../configs/protocol_v1.yaml#L59))

| Câu hỏi | Tập cần giữ | Đại lượng và kiểm tra |
|---|---|---|
| H1, drift gắn với hiệu năng thế nào | Truy vấn lặp lại, không OOV, đủ điểm của toàn bộ thực thể hỗ trợ | RR của B theo mức, trung vị ba seed. Drift là trung vị trên các thực thể hỗ trợ duy nhất. |
| H2, cập nhật giúp gì so với đóng băng tại T1 | Chính là Seen-at-T1, cùng tập ứng viên hiện hành hợp lệ đã được ánh xạ tại T1. Phụ là tập mở hiện hành. | Chênh lệch RR ghép cặp B trừ A. Tách truy vấn mới và OOV. Với A, ứng viên chưa biết có điểm $-\infty$, gold OOV nhận RR bằng 0. |
| H3a, tín hiệu đường đi giúp gì thêm | Tập B đủ điều kiện cố định, kể cả câu không có đường đi | C trừ B trên cùng gold, cutoff và ứng viên. Tập có đường hợp lệ chỉ dùng chẩn đoán. |

Cần chốt cách định danh truy vấn và số lần tái xuất hiện. Mã hiện ghép cả nút trung gian và gold vào ID, chọn lại theo chuyển tiếp, giới hạn 5 mỗi head **cho từng độ dài** nên có thể thành 10. Cờ Seen xét head và gold, chưa giải quyết quan hệ mới. Đối chiếu nguồn đã khóa trước khi quyết định quy tắc OOV quan hệ, kiểu ứng viên, nhiều đường cùng câu hỏi, mức giới hạn và cách xử lý đồng điểm. [Sun và cộng sự, ACL 2020](https://doi.org/10.18653/v1/2020.acl-main.489) cho thấy cách xử lý đồng điểm ảnh hưởng so sánh KGE. Định nghĩa Seen vẫn do giao thức dự án quyết định. ([M4-Q03](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M34.md), [kế hoạch](../sources/Research_Execution_Plan_v1.0.md#L281))

### G4 cần chứng minh khả năng ước lượng khi ít chuyển tiếp

Với câu hỏi $q$, chuyển tiếp $t$ và tập hỗ trợ duy nhất $U_{qt}$, đặt $D_{qt}=\operatorname{med}_{e\in U_{qt}}SED^+_{e,t}$. Mô hình chính là

$$
RR^B_{qt}=\alpha_q+\lambda_t+\beta_d D_{qt}+\gamma^\top X_{qt}+\varepsilon_{qt}.
$$

$\beta_d$ mô tả chênh lệch RR đi kèm tăng một đơn vị drift sau khi loại hiệu ứng cố định câu hỏi và chuyển tiếp cùng các biến đã đăng ký. Mô hình chính trong mã chưa có biến kiểm soát. Kiểm tra biến thiên còn lại của $D$ sau phép chiếu, hạng, thành phần kết nối và các cụm chi phối. Bậc nút tại $b$ có thể đã chịu ảnh hưởng của thay đổi. Nếu dùng bậc trước chuyển tiếp làm kiểm soát, cần nêu cơ sở và đăng ký. RR của B và drift dùng chung mô hình ở $b$, hai chuyển tiếp kề nhau cũng dùng chung một snapshot. Phải diễn giải theo liên hệ thống kê, kiểm pseudo trên mẫu giao có hash và công bố khác biệt mất mẫu. Nếu muốn tách seed dùng cho RR khỏi seed đo drift, cần duyệt cách tái lập nền khi số seed giảm. ([M4-G04](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M34.md), [mô hình thực thi](../src/experiments/prod_m2_m3_m4.py#L1053))

**Kiểm thử số cho hai kết luận khác nhau.** Trên panel 138 dòng và 9 cụm, cách khử trung bình và Wild Cluster Bootstrap (WCB) khớp phép chiếu trực tiếp với cùng trọng số, cùng p = 0,02 sau 199 lượt thử. Nhưng trên panel 201 câu hỏi, 4 chuyển tiếp và chỉ một câu nối hai nhóm, phép lặp dừng sau 500 vòng để lại phần dư tối đa 0,041605 cho vector lẽ ra bị loại hoàn toàn. Với 12 chênh lệch đều bằng 0,25 trong ba cụm, hàm ghép cặp trả p = 0 khi sai số chuẩn bằng 0. Cần kiểm hội tụ, trực giao với mọi hiệu ứng cố định và chặn suy luận khi hạng hoặc sai số chuẩn suy biến. Ghi số lượt bootstrap suy biến, chốt cách xử lý trước khi chạy. ([M4-FE01, M4-W01 và mã kiểm tra](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M34.md), [phép chiếu](../src/statistics/two_way_fixed_effects.py#L57), [bootstrap ghép cặp](../src/experiments/prod_m2_m3_m4.py#L761))

**Đánh giá power trên Dev.** Với 10 snapshot dự kiến chỉ có 9 cụm chuyển tiếp. Tăng số lượt WCB làm giảm nhiễu mô phỏng, không tăng số cụm. $2{,}8\times SE$ chỉ là xấp xỉ chuẩn cho hiệu ứng nhỏ nhất phát hiện được với power 80% ở kiểm định hai phía 5%. Nên mô phỏng đúng mẫu thiếu, phân bố head, tương quan nội cụm, lỗi dùng chung snapshot, RR trong $[0,1]$ và lưới hiệu ứng gồm 0 đã chốt trước. Chạy lại cùng phép ước lượng và WCB. Với $R$ bộ dữ liệu mô phỏng, báo tỷ lệ bác bỏ dưới giả thuyết không, độ bao phủ khoảng tin cậy, power, tỷ lệ suy biến và sai số Monte Carlo $\sqrt{\hat p(1-\hat p)/R}$. Hoàn thành LOTO, ΔRR trên tập ổn định, mean/max, độ vượt có dấu và một covariance đã chọn trước. Nếu thiếu thông tin, báo ước lượng mô tả cùng giới hạn phát hiện. ([MacKinnon, Nielsen và Webb, 2023](https://doi.org/10.1016/j.jeconom.2022.04.001), [Morris, White và Crowther, 2019](https://doi.org/10.1002/sim.8086), [kế hoạch khi power yếu](../sources/Research_Execution_Plan_v1.0.md#L417))

### G5 cần chứng minh C quay về đúng B và auditor chỉ dùng chứng cứ đã có

**M3-P01, M3-P02.** Điểm đường đi hiện cộng tích nghịch đảo bậc ra trên đường đơn 2–3 bước, bỏ qua nhãn khi duyệt, giới hạn 200 đường mỗi đích và chặn tổng ở 1. Vì $h+r_1+r_2$ có tính giao hoán, mô hình B cũng không phân biệt thứ tự cộng trong số học chính xác. Nên gọi C là tín hiệu kết nối cấu trúc. PCRA trong [Lin và cộng sự, EMNLP 2015](https://doi.org/10.18653/v1/D15-1082) xét chuỗi quan hệ cụ thể. [Zhu và cộng sự, EMNLP-IJCNLP 2019](https://doi.org/10.18653/v1/D19-1268) phân tích giới hạn mô hình hóa thứ tự. Nếu bổ sung nhánh khớp nhãn, cần kiểm nguy cơ tái tạo trực tiếp đáp án từ chính đường tạo gold. Khi không còn đường hợp lệ sau lọc, truyền thẳng vector điểm B gốc cho C. Kiểm bằng nhau từng byte, thứ hạng và RR. Tính lại theo thứ tự cộng khác có thể phá đồng điểm do số thực máy. ([Phân tích M3](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M34.md), [mã đường đi](../src/paths/bounded_paths.py#L139))

**M3-A01.** Auditor đang có đường bỏ qua lọc thời gian khi thiếu cutoff và cho phép trạng thái rỗng đi vào RETAIN. Cần từ chối hoặc cách ly từng dòng thiếu mốc, múi giờ, assertion hay liên kết chứng cứ. Kiểm thiếu riêng một mốc trong tập đầy đủ phần còn lại, quan sát đúng biên và sau biên. Ghi evidence ID, tỷ lệ từ chối và đánh giá nhãn độc lập trong đúng phạm vi. Nếu nhánh hỗ trợ không đạt, chốt quyết định giữ hoặc cắt theo G5, không để QLoRA trì hoãn M1, M2, M4. ([Auditor](../src/experiments/prod_m2_m3_m4.py#L838), [hợp đồng](../docs/modules.md#L264))

## 5. W7 phải khóa đúng thành viên để W8 chạy đúng thí nghiệm

**W7-01.** Protocol còn `v1-draft` và 10 chỗ `TO_BE_FROZEN`. Chốt ID kiểm khả thi và QA, chiều mô hình, số anchor khớp và giữ lại, gộp nhóm, epsilon, biến kiểm soát, đặc trưng đường đi và suy luận chính. Đồng bộ seed và số lượt WCB giữa cấu hình, manifest và tham số hiệu lực. Trước G6 phải có chứng cứ W1 và G1–G5, kiểm thử đầy đủ và chạy thử Dev cùng định dạng W8. Tệp nháp đang băm tên chính sách cộng biên thời gian cho tập ứng viên. Đổi một ứng viên giữ nguyên biên vẫn cho cùng mã. Cần băm thành viên thực với thứ tự chuẩn, mapping, tập đáp án, hỗ trợ và điều kiện lọc theo cutoff. Tách ID câu hỏi khỏi bảng đã chứa kết quả. Tính lại hash, từ chối `MISSING` và chứng nhận nhầm run. Kiểm thay thành viên cùng kích thước, tráo tệp, đảo thứ tự không đổi nghĩa. ([Bộ tạo manifest](../scripts/build_w7_freeze_manifest.py#L91), [bộ kiểm](../scripts/verify_w7.py#L50), [bằng chứng W7-01](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M34.md))

**W8-01.** Trước tag, `verify_w7.py --ci` chỉ kiểm khung. Đòi kiểm nghiêm ngặt trước freeze, cây làm việc sạch, tag bất biến `protocol-v1-frozen` và HEAD đúng tag lúc chạy khóa. Phân biệt commit mã với commit chứa manifest để tránh tự băm chính nó. Dùng một manifest cho cả xác minh và thực thi. Chặn nếu đổi cấu hình, epoch, thư mục đầu vào dù có hash phụ hợp lệ, hoặc tái dùng thư mục đầu ra. Chứng nhận M1 chỉ áp dụng cho đầu vào M1. Ghi cấu hình đã giải quyết và nhật ký truy cập trước khi tính metric. Lưu xếp hạng theo seed, tập ứng viên, đáp án, bộ lọc, OOV và fallback rồi lưu panel bất biến trước thống kê. Không truy cập dữ liệu khóa trước W8. ([Runner W8](../scripts/run_w8_locked.py#L27), [điều kiện G6](../docs/gates_and_freeze.md#L48), [phân tích W8-01](../research_notes/Kiểm%20định%20nhiễu%20và%20drift%20KG/M34.md))

Sau W8, cập nhật chương 4–6 từ bảng có mã băm truy ngược đến manifest. Tách kết quả chính, phân tích độ nhạy, kiểm tra bác bỏ và giới hạn. Báo cả trường hợp không có ý nghĩa thống kê hoặc thiếu power. Kèm sổ loại mẫu từ claim đến QA, lệnh tái lập, cấu hình, phiên bản phần mềm và so sánh độc lập các bảng chính. Mọi lần chạy lại sau khóa phải theo quy trình ghi nhận lỗi và sửa đổi đã phê duyệt. ([Kế hoạch báo cáo](../sources/Research_Execution_Plan_v1.0.md#L401), [quy tắc sau freeze](../docs/gates_and_freeze.md#L61))

## Kết luận

Trước W7, cần chốt phạm vi phát biểu khoa học. Với thiết kế hiện tại, sau khi sửa lỗi và vượt kiểm định, có thể báo **độ vượt nền theo nhóm**, độ phủ theo bậc, độ nhạy với seed và mối liên hệ với QA.

Muốn ước lượng **tỷ lệ báo động giả**, cần đăng ký thêm đối chứng có tín hiệu không đổi ($H_0$), giữ cố định quy trình và điều kiện đủ để tính điểm ($E$). Khi đó $\mathrm{FPR}=P(SED^+\ge 2\mid H_0,E)$ là tỷ lệ vượt ngưỡng trong nhóm đối chứng đủ điều kiện. Muốn suy ra xác suất hậu nghiệm $P(H_0\mid SED^+\ge 2,E)$ cho một cảnh báo, còn cần biết tỷ lệ nền của $H_0$ và phân phối điểm khi có dịch chuyển thật trong cùng quần thể.
