# M2-B3 · Kết quả thực nghiệm Dev

Ngày 13/12/2026. [Thiết kế](../research_notes/M2-B3-20261213/design.json) và [nhật ký](../research_notes/M2-B3-20261213/progress.md) tiếp nối [đánh giá ưu tiên](Ưu%20tiên%20nghiên%20cứu%20M2%20B3.md) và [B2](M2-B2-doi-chung-ghep-cap.md). Bằng chứng dưới đây ở mức **IMPLEMENTED và TESTED**, gồm kiểm thử, mô phỏng và chạy nghiên cứu trên Dev đã xem. Không có chứng nhận EXECUTED hoặc VERIFIED cho Production.

**Quyết định sau B3.5.** Giữ bản sửa kiểm tra đủ phép. Chưa đưa khởi tạo theo ID hay nền ghép sang Production. Hai nhánh ID có 494/498 hàng truy vấn bằng 0 và mô phỏng cho thấy nguy cơ bác bỏ quá mức với chín chuyển tiếp. H1 xác nhận vẫn bị chặn.

## B3.0 · Chặn kết quả thiếu phép so sánh

[Runner M2](../src/experiments/prod_m2_m3_m4.py#L349) từng bỏ giá trị thiếu khi lấy trung vị và chỉ ghi điều kiện fold cho ba phép thời gian. Phép tái hiện trước đây cho 80/80 điểm hữu hạn khi mất 3/9 phép. Trong lần này, 11 kiểm thử mới thất bại trước khi sửa. Chưa có bằng chứng lỗi đã ảnh hưởng một kết quả Production.

Giữ ba seed 13, 37, 101 và đúng ba cặp 13–37, 13–101, 37–101 tại mỗi mốc. Mỗi phép kiểm tra năm chỉ số fold duy nhất, cờ hợp lệ, chiều và tính hữu hạn của vector khoảng cách. Mỗi chuyển tiếp ghi chín nhãn và số fold hợp lệ tương ứng. Thiếu phép trong chế độ nghiêm ngặt sẽ dừng lần gọi và nêu lý do, ngăn xuất kết quả một phần. Kiểm tra cả phép đo độ nhạy và nhánh đối chứng dương. Chế độ fixture cho phép fold không đạt vẫn dùng trung vị đủ cột, hàng thiếu không được rút ngắn trung vị chính. Việc dừng cả lần gọi là lựa chọn kỹ thuật bảo thủ. Chưa quy định lại quần thể H1 hay cho phép thay thế đại lượng đo.

[Kiểm thử hồi quy](../tests/scientific/test_b3_completeness.py) bao gồm một trường hợp thực sự vượt giới hạn residual trên dữ liệu kiểm thử. Giữ trường hợp này làm phép thử âm. Trên đầu vào đầy đủ, trung vị và SED⁺ khớp cách tính cũ. Số fold hợp lệ là điều kiện cần. Nó không xác nhận chất lượng đối chứng hay khả năng kiểm định H1.

**Đối chiếu cuối sau B3.5.** [Chạy lại runner](../research_notes/M2-B3-20261213/replay.py) với T01 và T02, 400 epoch, ba seed và đối chứng dương. Lần ép BLAS một luồng có 202/296 giá trị δ khác bản lưu, mức lệch tuyệt đối lớn nhất 1,11 × 10⁻¹⁵. Dùng lại trọng số B3.2 với thiết lập luồng mặc định tái tạo đúng δ. Huấn luyện lại bằng thiết lập mặc định cho **296/296 dòng trùng giá trị trên cả 18 cột**, đủ 45 fold. So sánh giá trị cột không phải so sánh băm tệp Parquet. Cần ghi và cố định môi trường đại số tuyến tính khi yêu cầu tái lập tuyệt đối. Phiên bản Dev cũ chưa ghi đủ thiết lập luồng để quy mọi chênh lệch cho một nguyên nhân.

Trong [lần chạy lại hai mốc](../outputs/m2_b3_20261213/runner_replay_default/comparison.json), SED⁺ ≥ 2 phát hiện 29/30 thực thể bị can thiệp, đồng thời 51/205 thực thể không bị chạm trực tiếp cũng vượt ngưỡng (24,88%). Mức sau cao hơn mốc 10% của cấu hình. So sánh qua thời gian vẫn bao gồm tăng trưởng KG và tác động gián tiếp. Đây là tỷ lệ trên nhóm mà runner gọi là không bị chạm, chưa phải FPR với nhãn âm đã biết. T01 → T02 là phép thử hồi quy hai mốc, không thay thế đối chứng chính trên toàn bộ chuỗi.

## B3.1 · Khởi tạo theo danh tính

[Kiểm tra bất biến](../scripts/m2_b31_identity.py) dùng hai snapshot Dev đã xem. Tại mỗi cutoff, vector được tạo từ phiên bản, seed, miền ngẫu nhiên, loại đối tượng và ID hiện diện. Phân phối khởi tạo, chuẩn hóa, 64 chiều, TransE-L2 và ba seed giữ như cấu hình. Không đưa danh mục thực thể mốc sau vào mốc trước.

| So T01 với T02 trước huấn luyện, mỗi seed | Khởi tạo theo hàng | Khởi tạo theo ID |
|---|---:|---:|
| Thực thể chung giữ vector | 1/296 | 296/296 |
| Quan hệ chung giữ vector | 0/9 | 9/9 |

Chèn đầu, giữa, cuối danh sách đều giữ nguyên vector cũ. Đảo đồng thời bảng thực thể và quan hệ trên cùng KG với luồng lấy mẫu đã bù theo ID cho ma trận giống hệt sau hai epoch. Lặp lại đề xuất âm không làm lệch lượt sau khi tách luồng. Phép quay trực giao và tịnh tiến cho khoảng cách sau căn chỉnh nhỏ hơn 10⁻¹². Kiểm tra dịch riêng một điểm nhận ra thay đổi ở cả ba seed. [Bảng đối chiếu](../outputs/m2_b3_20261213/identity/identity.csv).

## B3.2 · Tăng trưởng và nối cạnh

[Thử nghiệm](../scripts/m2_b32_growth.py) gồm 4 phương án × 4 đồ thị × 3 seed, 400 epoch. T01 có 296 nút và 291 cạnh. Chỉ dùng các cạnh T02 giữa những thực thể mới để mở rộng T01 thành 527 nút, 460 cạnh. Sau đó đổi đuôi 12 cặp cạnh cùng quan hệ để nối hai phần, giữ bậc, vị trí dòng và tập ID. Đồ thị T02 quan sát có 599 nút, 586 cạnh. Cố định tập đánh giá, bậc và fold ở T01. Trọng số thực thể nhánh gốc trùng từng phần tử với sáu checkpoint B2. Toàn bộ 720 fold đạt điều kiện căn chỉnh.

Bảng ghi trung bình δ của 296 nút cũ và số vượt Q95 dùng nền sáu cặp. Ký hiệu trong mỗi ô là **δ / số cờ**.

| Khởi tạo và luồng lấy mẫu | T01 tới phần mở rộng tách rời | T01 tới phần mở rộng đã nối | Tách rời tới đã nối | T01 tới T02 quan sát |
|---|---:|---:|---:|---:|
| Hàng, luồng gốc | 0,20470 / 14 | 0,23864 / 25 | 0,05045 / 7 | 0,21316 / 19 |
| ID, luồng gốc | 0,01789 / 0 | 0,06021 / 10 | 0,04906 / 10 | 0,07297 / 1 |
| Hàng, tách luồng | 0,20722 / 14 | 0,24025 / 26 | 0,04582 / 4 | 0,21062 / 20 |
| ID, tách luồng | 0,01831 / 0 | 0,06030 / 10 | 0,04539 / 10 | 0,07171 / 1 |

Đổi cơ chế khởi tạo làm giảm mạnh dịch chuyển khi tăng quy mô. Tách riêng luồng xáo trộn, chọn phía và lấy mẫu âm cho từng lượt có tác động nhỏ hơn trên đồ thị này. Các lượt tương ứng theo vị trí sau xáo trộn có thể rơi vào các cạnh khác nhau khi số cạnh tăng. Việc ghép không ép cùng ứng viên ở hai tập có kích thước khác nhau. Phần mở rộng tách rời vẫn dùng chung quan hệ và miền lấy mẫu âm, nên các cờ ở đây không phải phép đo FPR tuyệt đối.

Với khởi tạo ID và luồng gốc, có tới 246/296 điểm SED⁺ bằng 0 trên T01 tới T02. Cùng seed trở nên gần nhau hơn, còn nền khác seed vẫn còn lớn. Giảm số cờ có thể đi cùng mất khả năng phát hiện. Chỉ nên coi nhánh ID là đối chứng nghiên cứu cho tới khi hiệu chuẩn đúng cơ chế. [Kết quả theo nhóm](../outputs/m2_b3_20261213/growth/rates.csv).

## B3.3 · Thay đổi tỷ lệ cạnh trên từng đỉnh

[Thí nghiệm](../scripts/m2_b33_dose.py) giữ toàn bộ 30 và 58 đuôi mục tiêu B2. Từ phép đổi một cạnh trên mỗi đuôi, bổ sung hoán đổi cùng quan hệ để đạt một nửa bậc gốc, làm tròn lên. Không lặp vị trí, không tạo cạnh trùng, giữ bậc vào và ra. Đạt yêu cầu ở 29/30 và 53/58, vẫn giữ sáu trường hợp thiếu liều. Tổng số cạnh gốc bị thay tăng từ 30 lên 134 ở T01 và từ 58 lên 260 ở T02. Do tổng mức can thiệp toàn đồ thị cũng tăng, chưa thể quy mọi chênh lệch cho riêng mức thay đổi tại từng đỉnh.

Với nền ghép cố định, đuôi bậc ≥ 6 có kết quả như sau. [Chi tiết từng đuôi](../outputs/m2_b3_20261213/dose_r2/details.csv) đã được đối chiếu từ khoảng cách lưu gốc.

| Đại lượng, một cạnh → liều cao | T01, n = 9 | T02, n = 15 |
|---|---:|---:|
| Trung vị tỷ lệ cạnh bị thay | 10% → 51,61% | 7,69% → 50% |
| Trung bình δ | 0,1054 → 0,2244 | 0,0972 → 0,2319 |
| Trung bình SED⁺ | 0,3251 → 0,9619 | 0,2978 → 1,1824 |
| Số điểm SED⁺ bằng 0 | 6 → 0 | 10 → 0 |
| Số vượt Q95 | 0 → 0 | 0 → 0 |

SED⁺ tăng ở 8/9 và 14/15 đuôi bậc cao. Khi tăng liều, đại lượng liên tục có phản ứng rõ, còn Q95 của nền ghép vẫn bỏ qua toàn bộ nhóm này. Với nền sáu cặp và hoán vị, cờ ở liều cao là 0/9 và 3/15. Đối chiếu bổ sung sau B3.2 dùng khởi tạo ID với luồng gốc và nền sáu cặp cho 0/9 và 1/15. Đây là độ nhạy đối với can thiệp cấu trúc cụ thể, chưa chứng minh thay đổi ngữ nghĩa. Đơn vị và mẫu số khác với đối chứng sửa 10% thực thể của runner chính. [Bảng đủ ba nhóm](../outputs/m2_b3_20261213/dose_r2/rates.csv).


## B3.4 · Hiệu chuẩn theo khối

Dùng [240 lượt huấn luyện trên T01](../scripts/m2_b34_fit.py), gồm 16 khối × 5 nhánh × 3 seed × 400 epoch. Mỗi khối giữ nguyên KG gốc, cùng 30 đuôi mục tiêu của B2 và cùng ba seed. Hai hoán vị toàn bộ riêng dùng tạo nền ghép. Hai hoán vị khác dùng đánh giá. Nhánh cuối giữ hoán vị đánh giá bên phải và thay 30/291 cạnh. Bốn khối đầu phục vụ thí điểm, 12 khối sau để ước lượng. Đây là các lần rút hoán vị mới có điều kiện trên cùng một đồ thị, không đại diện 12 KG độc lập. Nhánh ID chưa có nền ghép đã hiệu chuẩn riêng.

[Trình đo](../scripts/m2_b34_calibrate.py) tính lại Q95 dạng nghịch đảo phân phối thực nghiệm sau khi bỏ mục tiêu, dùng dấu >. SED⁺ ≥ 2 được báo riêng. Mỗi khối cho một tỷ lệ trên nhóm cố định. MCSE của chênh lệch bằng độ lệch chuẩn mẫu của 12 hiệu chia √12. Bảng ghi phần trăm, chênh lệch và MCSE tính theo điểm phần trăm, làm tròn sau phép tính.

| Đại lượng ở 12 khối đánh giá | Sáu cặp | Ghép ba cặp | Ghép trừ sáu | MCSE |
|---|---:|---:|---:|---:|
| Q95, giữ nguyên KG, toàn bộ | 6,22 | 5,72 | −0,51 | 0,46 |
| SED⁺ ≥ 2, giữ nguyên KG, toàn bộ | 15,37 | 16,78 | +1,41 | 1,09 |
| Q95, giữ nguyên KG, riêng mục tiêu | 7,50 | 7,22 | −0,28 | 0,28 |
| Q95, đã sửa cạnh, riêng mục tiêu | 30,28 | 28,06 | −2,22 | 0,75 |
| Q95, cờ mới trên tất cả mục tiêu | 22,78 | 20,83 | −1,94 | 0,64 |
| SED⁺ ≥ 2, đã sửa cạnh, riêng mục tiêu | 36,67 | 34,72 | −1,94 | 0,96 |

Không có khối thiếu trong 2.160 fold đánh giá và thí điểm. [Kết quả từng khối](../outputs/m2_b3_20261213/calibration/blocks.csv) và [tổng hợp](../outputs/m2_b3_20261213/calibration/summary.csv) cho thấy Q95 sau can thiệp trên nhóm bậc thấp đạt 71,97% và 69,70%, nhóm giữa 8,33% và 7,50%, nhóm cao 3,70% và 0%. Khi giữ nguyên KG, cả hai phương pháp chỉ báo ở nhóm bậc thấp. Tỷ lệ gộp gần 5% che khuất khác biệt này. Nhóm ngoài mục tiêu gồm cả các chủ thể bị sửa cạnh, nên không dùng tỷ lệ của nhóm đó làm báo sai. Chênh lệch giữa hai phương pháp ở ngưỡng cố định cũng chưa phải so sánh ở cùng xác suất báo sai.

Mức chính xác mong muốn 1 điểm phần trăm cho **chênh lệch Q95 gộp và theo mục tiêu** đạt trong mẫu đánh giá, riêng độ nhạy nhóm bậc cao có MCSE 1,58 điểm. Ước lượng số khối từ bốn khối thí điểm dễ bất ổn, đặc biệt khi cả bốn hiệu bằng 0. Không lấy kết quả bằng 0 làm căn cứ bỏ đánh giá.

### Mô phỏng có đáp án biết trước

Lấy 96 khối mới cho mỗi ρ, tách khỏi các khối B2. Cùng 240 điểm, 192 điểm fit mỗi fold, 24 điểm được chỉ định dịch chuyển, nhiễu Gaussian, góc 0, 0,2 và 0,5 radian. Bốn cặp trong mỗi khối gồm một cặp hiệu chuẩn và ba mức dịch chuyển. Đã kiểm tra 34.560 fold. [Bảng đầy đủ](../outputs/m2_b3_20261213/simulation/summary.csv).

| ρ | Tỷ lệ vượt Q95 | Sáu cặp | Ghép ba cặp |
|---|---|---:|---:|
| 0 | Không dịch chuyển | 8,75% | 4,96% |
| 0,8 | Không dịch chuyển | 0% | 5,14% |
| 0,8 | Mục tiêu dịch 0,2 radian | 0% | 99,09% |
| 0,8 | Mục tiêu dịch 0,5 radian | 62,46% | 100% |
| 0,8 | Nhóm đứng yên khi 10% dịch 0,5 radian | 0% | 28,94% |

Khi biết đúng cơ chế nhiễu, nền ghép có thể tái lập tỷ lệ gần 5% trong điều kiện tất cả đứng yên. Khi một số điểm dịch chuyển, ước lượng hệ tọa độ dùng chung có thể ảnh hưởng đến các điểm còn lại. Thực nghiệm này chưa đo riêng từng nguyên nhân. Chưa có cơ sở thay quy tắc chính hoặc suy diễn FPR 5% từ tên Q95.

## B3.5 · Kiểm tra khả năng nhận diện H1

### Đối chiếu dùng chung và ghép chéo trọng số

Tạo [hai bộ huấn luyện](../scripts/m2_b35_replicas.py) trên T01, T02, T03 Dev đã xem. Mỗi bộ đủ ba seed và ba snapshot, tổng 18 lượt. Hai bộ dùng miền số ngẫu nhiên tách biệt cho khởi tạo theo ID và lấy mẫu, ghép theo ID qua thời gian trong mỗi bộ. Dùng [249 câu hỏi lặp đủ hỗ trợ](../scripts/m2_b35_panel.py), hai chuyển tiếp, cùng 498 hàng. Kiểm tra hỗ trợ trước tính RR. Dùng trung vị SED⁺ của thực thể hỗ trợ duy nhất, xếp hạng lọc đáp án khác trên toàn bộ ứng viên hiện diện, RR của B lấy trung vị ba seed.

**Cả hai bộ có 494/498 hàng bằng 0 và cùng bốn câu hỏi có SED⁺ thay đổi.** Các hàng dương đều thuộc T01 → T02. [Số truy vấn thay đổi trước khử hiệu ứng cố định](../outputs/m2_b3_20261213/recheck/raw_support.csv) khác với cột `queries_varying` trong [bảng hỗ trợ](../outputs/m2_b3_20261213/panel/support_before_rr.csv). Cột đó đếm truy vấn có phần dư sau khi khử cả hiệu ứng thời gian, có thể khác 0 chỉ vì trung bình chuyển tiếp thay đổi.

Đặt X là drift và Y là RR sau khử hiệu ứng truy vấn và chuyển tiếp. Chênh lệch hiệp phương sai giữa dùng chung và ghép chéo bằng trung bình của (X₁ − X₂)(Y₁ − Y₂)/2. [Kết quả](../outputs/m2_b3_20261213/panel/covariance.csv) cho SED⁺ là 0,00227883 so với 0,00227964, chênh −0,000000815. Với pseudo-drift, chênh −0,00004551. Hai bộ trên cùng KG, chỉ hai chuyển tiếp và tín hiệu tập trung ở bốn câu hỏi không đủ để loại trừ nhiễu chung hay suy ra tác động nhân quả.

### Độ nhạy trên panel Dev cũ

Trên bộ huấn luyện cũ, 23.492 hàng, 6.294 câu hỏi và 9 chuyển tiếp có cùng mẫu giữa H1 và đối chứng. 90,71% hàng có SED⁺ trung vị bằng 0. Sau khử hiệu ứng cố định, tương quan với pseudo-drift là 0,6252. Hệ số trên một độ lệch chuẩn trong mẫu là −0,002428 và −0,003934 RR. [Bỏ lần lượt một chuyển tiếp và lọc lại điều kiện lặp](../outputs/m2_b3_20261213/panel/loto.csv) cho chênh lệch hai hệ số chuẩn hóa từ −0,000224 tới +0,003025. Thứ tự hai hệ số có thể đổi. Không dùng dấu hoặc độ lớn để điều chỉnh mẫu, neo hay tiêu chí kiểm định.


### Mô phỏng kiểm định với chín chuyển tiếp

[Thiết kế mô phỏng](../research_notes/M2-B3-20261213/simulation.json) giữ cấu trúc lặp câu hỏi, ID đầu đường đi và chuyển tiếp của 23.492 hàng. Dùng tín hiệu mô phỏng có phương sai biên bằng 1, dùng chung thành phần theo thực thể đầu và checkpoint kề nhau. RR chỉ nhận 1 hoặc 0,1 tương ứng hạng 1 hoặc 10. Nhiễu và độ lớn tác động được đặt để thử phương pháp. Chưa ước lượng chúng từ corpus mới. Mô phỏng không tái tạo chính xác phân phối nhiều số 0 của SED⁺, mọi đường đi chồng lấn hoặc độ khó QA thực.

Mỗi kịch bản có 96 khối. [Kiểm định WCB](../scripts/m2_b35_inference.py) dùng trọng số Webb theo chuyển tiếp, ngưỡng chẩn đoán 5%, 399 lượt trong mỗi ô. Cùng lượt ngẫu nhiên giữa các mức hiệu ứng trong một khối. Cột bao phủ là tỷ lệ không bác bỏ giá trị tạo dữ liệu khi đảo kiểm định, dưới đây xét giá trị 0. Các cột hiệu ứng cho tỷ lệ bác bỏ giả thuyết hệ số bằng 0.

| Cơ chế | β = 0 | MCSE tại 0 | Bao phủ tại 0 | 0,005 | 0,010 | 0,020 | 0,040 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hệ số ngẫu nhiên theo chuyển tiếp độc lập | 13,54% | 3,51 đpt | 86,46% | 15,63% | 47,92% | 91,67% | 100% |
| Hệ số tương quan giữa hai chuyển tiếp kề | 15,63% | 3,73 đpt | 84,38% | 18,75% | 39,58% | 90,63% | 100% |
| Tương quan kề và nhiễu chung giữa X, Y | 44,79% | 5,10 đpt | 55,21% | 77,08% | 92,71% | 100% | 100% |

Trong kịch bản thứ ba, hiệu ứng cấu trúc bằng 0 vẫn có thể tạo liên hệ quan sát khác 0 do nhiễu chung. 44,79% đo rủi ro kết luận nhầm về hiệu ứng cấu trúc. Không diễn giải đó là sai số loại I thuần túy của kiểm định liên hệ quan sát. Trong hai kịch bản đầu, tỷ lệ bác bỏ dưới giả thuyết không vượt xa 5% ở thiết kế mô phỏng này. Các tỷ lệ có sai số Monte Carlo đáng kể. [Xem số liệu cả 15 ô](../outputs/m2_b3_20261213/inference/summary.csv).

Giá trị đầu tiên trên lưới vượt tỷ lệ bác bỏ 80% là 0,020 trong hai kịch bản đầu. **Chưa thể công bố MDE80 đã hiệu chuẩn** do tỷ lệ bác bỏ tại 0 còn cao, đơn vị X là đơn vị mô phỏng và mức tác động RR có ý nghĩa thực tế chưa khóa.

**Đối chiếu bổ sung sau khi xem mô phỏng.** Chạy [hàm WCB gốc](../src/statistics/two_way_fixed_effects.py) trực tiếp trên cả 288 bộ dữ liệu có hiệu ứng cấu trúc bằng 0. Cả 288 giá trị p ở 399 lượt trùng khớp với triển khai tính theo ma trận. Tăng lên 9.999 lượt với cùng seed trong từng khối cho 13, 16 và 43 lần bác bỏ trên 96, so với 13, 15 và 43 trước đó. Tăng số lượt rút không giải quyết vấn đề trên các dữ liệu này. [Từng lần chạy](../outputs/m2_b3_20261213/recheck/replay.csv).

[Đối chiếu ghép cặp trên Dev cũ](../scripts/m2_b35_recheck.py) dùng cùng 9.999 vector trọng số Webb cho đóng góp tuyến tính của từng cụm vào hai hệ số chuẩn hóa. Độ lệch chuẩn của chênh lệch được lấy mẫu lại là 0,001864 RR, tương ứng chênh quan sát 0,001506. Đây chỉ là mô tả độ bất ổn. Chưa đăng ký biên tương đương hay kiểm định xác nhận chênh lệch.


## Kết luận và giới hạn áp dụng

1. Giữ kiểm tra đủ phép trong mã chính. Không định nghĩa lại drift, thay seed, thay ngưỡng hay dùng nhãn can thiệp để chọn neo.
2. Dùng nhánh ID như một đối chứng để nhận diện nhiễu. Trước khi chọn làm phương án chính, cần một nghiên cứu hiệu chuẩn **ghép đúng khởi tạo ID khi miền lấy mẫu tăng**, trên nhiều đồ thị chưa dùng để thiết kế. Nền hoán vị B3.4 được đánh giá đúng trong điều kiện hoán vị toàn bộ, không thể chuyển nguyên xi sang nhánh ID.
3. Kiểm tra phân phối SED⁺ bằng 0 và số truy vấn thực sự đóng góp biến thiên trước khi nhìn RR mới. Theo dõi thêm r có dấu để hiểu ảnh hưởng của cắt phần âm. Chưa đổi biến H1. Nếu đối chứng dương bắt buộc không đạt, chỉ báo kết quả mô tả và chẩn đoán.
4. Cần kiểm soát sai số loại I dưới cấu trúc cụm thực tế trước diễn giải power. Đăng ký trước giả định phụ thuộc giữa các chuyển tiếp, mức thay đổi RR có ý nghĩa và cách đối chiếu pseudo-drift. Hai cặp snapshot trong thí nghiệm ghép chéo chưa đủ cho suy luận theo thời gian.
5. Tất cả dữ liệu và kết quả ở đây thuộc Dev đã xem, gồm cả T03 và panel cũ. M1 vẫn cần xác minh 4.9, hoàn thành các stage sau theo thứ tự và kiểm Parquet–Neo4j. Đánh giá xác nhận cần kiểm giao nhau nguồn, thời gian, QA, support và mô hình, khóa đầu vào và nhật ký truy cập. Không mở G3, H1 xác nhận, W7 hoặc W8 từ báo cáo này.

## Tái lập

Từ gốc dự án trong WSL Ubuntu, Python 3.11.18 và NumPy 2.2.6. Dùng biến môi trường bên dưới. Các thư mục đầu ra con mới được tạo độc quyền. Tất cả kết quả trong [thư mục Dev](../outputs/m2_b3_20261213/) chỉ nằm cục bộ và được Git bỏ qua. [Trình kiểm tra chỉ đọc](../research_notes/M2-B3-20261213/verify.py) đối chiếu nguồn, manifest, điểm số, nhóm can thiệp, chênh lệch theo khối, panel và tóm tắt WCB của lần chạy gốc.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src:.
python -B research_notes/M2-B3-20261213/verify.py outputs/m2_b3_20261213
python -B -m pytest -q -p no:cacheprovider tests/scientific/ tests/test_drift_crossfit.py tests/test_hard_invariants.py tests/kg_pipeline/test_stage_4_10_to_4_18_prod.py
ruff check --no-cache .
```

Lệnh tái chạy dưới đây cần các đầu vào Dev gốc. Một số phép đối chiếu sử dụng phiên bản cha đã băm cố định để bảo đảm cùng điều kiện. B3.3 đọc lại checkpoint ID gốc của B3.2. Kiểm tra WCB bổ sung dùng thư mục gốc cho hai manifest cha B3.5. Không ghi đè bản gốc hoặc tự động chấp nhận manifest cha khác.

```bash
dest=outputs/m2_b3_repeat
python -B scripts/m2_b31_identity.py "$dest/identity"
python -B scripts/m2_b32_growth.py "$dest/growth"
python -B scripts/m2_b33_dose.py "$dest/dose_r2"
python -B scripts/m2_b34_fit.py "$dest/calibration_fit"
python -B scripts/m2_b34_calibrate.py "$dest/calibration_fit" "$dest/calibration"
python -B scripts/m2_b34_calibrate.py simulate "$dest/simulation"
python -B scripts/m2_b35_replicas.py "$dest/replicas"
python -B scripts/m2_b35_panel.py "$dest/replicas" "$dest/panel"
python -B scripts/m2_b35_inference.py "$dest/inference"
python -B scripts/m2_b35_recheck.py outputs/m2_b3_20261213 "$dest/recheck"
env -u OPENBLAS_NUM_THREADS -u MKL_NUM_THREADS -u OMP_NUM_THREADS python -B research_notes/M2-B3-20261213/replay.py "$dest/runner_replay_default"
```

Mã dùng chung ở [m2_b3.py](../scripts/m2_b3.py). [Kiểm thử nghiên cứu](../tests/scientific/test_b3_research.py) bao phủ bất biến theo ID, lấy mẫu lại, mức can thiệp không đạt, ghép khối, đồng nhất mẫu và đối chiếu WCB. Đầu vào nguồn đăng ký trong [B2](../research_notes/M2-B2-20261212/design.json) và [B3](../research_notes/M2-B3-20261213/design.json). Mã lần chạy nền là bc161ff với cây làm việc có sẵn thay đổi. Các manifest ghi băm của chính tệp đã dùng. Khi kiểm hai manifest được tạo trước lần bỏ import Row không dùng, trình đọc tái dựng đúng dòng cũ và so lại SHA-256. Không thay đổi thuật toán huấn luyện.
