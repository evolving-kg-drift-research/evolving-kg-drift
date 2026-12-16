# Điều kiện khoa học từ M2 đến H1

## Nút thắt nào cần xử lý trước B3?

### Takeaway

Ưu tiên kiểm tra đủ chín phép, tách các nguồn biến thiên của đối chứng và xác nhận điều kiện được phép suy luận. Chưa chuyển phương pháp chính sang nền ghép, chưa thay ngưỡng và chưa chạy chuỗi Production.

### Cited Findings

- [Trạng thái M1–M4](../../docs/PROGRESS.md#L16) còn 1.073 claim cần duyệt tại 4.9, trong đó 30 đề xuất 02A chưa được áp dụng. 4.9 đang EXECUTED, chưa VERIFIED. Chỉ tiếp tục duyệt và đối chiếu 4.9 theo [hồ sơ A1](../../docs/audit/ROUND01_S49_A1_20261212.md#L83). Không tự chuyển 4.10.
- [Protocol v1-draft](../../configs/protocol_v1.yaml#L28) ghi ba seed 13, 37, 101, nền cùng snapshot khác seed có điều kiện, chuẩn hóa phần dương, báo r có dấu, trung vị trên support duy nhất và đầy đủ. H1 xét mức RR của KGE cập nhật, trên câu hỏi lặp non-OOV có đủ support, FE theo query và transition. [D1–D5](../../docs/audit/ROUND01_S49_A1_20261212.md#L71) đang được duyệt về hướng, 10 trường protocol chờ khóa. [Cấu hình triển khai](../../configs/prod_m2_m3_m4_v1.yaml#L37) ghi độ nhạy tối thiểu 0,50 và FPR tối đa 0,10 cho đối chứng dương. Không gán hai mốc này cho bất kỳ phép ROC hay can thiệp khác của B2. Không mặc định Q95 là ngưỡng chính thức hoặc bảo đảm 5%.
- **M2-B3-01 · HIGH**. Phạm vi [src/experiments/prod_m2_m3_m4.py, dòng 433–465 và 505–530](../../src/experiments/prod_m2_m3_m4.py#L433) và [src/drift/crossfit.py, dòng 175](../../src/drift/crossfit.py#L175). Kỳ vọng theo [D1](../../docs/audit/ROUND01_S49_A1_20261212.md#L75) đủ 3+6 phép, mỗi phép đủ 5 fold. Thực tế từng phép lỗi trả NaN nhưng nanmedian vẫn có thể phát điểm từ phần còn lại. all_folds_valid chỉ đếm ba phép thời gian. Nguyên nhân xác nhận ở phép gộp, chưa có bằng chứng Dev hay Production đã bị sai. Tái hiện từ gốc kho bằng `python -B "research_notes/Kiểm định nhiễu và drift KG/m2_checks.py"`. Đã chạy lại [fixture dòng 17–39](../Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py#L17) và thu [5,5,0,5,5,5,5,0,0] fold hợp lệ nhưng 80/80 SED hữu hạn. Fixture dùng đúng biểu thức gộp, chưa chạy trọn runner. Đề xuất buộc đủ danh tính seed và cặp, chín ma trận khoảng cách, 45 chẩn đoán, chuẩn và độ hữu hạn trước gộp, lưu trạng thái thiếu và không để hàng thiếu lọt H1. Phải quy định phạm vi loại thực thể hay dừng cả chuyển tiếp khi chỉ một vector thiếu. Kiểm thử cần thêm ở chính runner cho mất riêng một phép thời gian, mất một phép nền, lặp seed, một hàng NaN, mọi phép hợp lệ. Kiểm thử [trung vị hiện có](../../tests/scientific/test_temporal_three_seed_median.py#L7) nhắm hàm khác. Chưa triển khai sửa, chưa xác nhận gate.
- **M2-B3-02 · HIGH**. Phạm vi [đối chứng dương dòng 555–633](../../src/experiments/prod_m2_m3_m4.py#L555) và [điều phối dòng 1244–1281](../../src/experiments/prod_m2_m3_m4.py#L1244). Kỳ vọng phân biệt khả năng phát hiện can thiệp với biến thiên nền và chặn kết luận xác nhận theo [D3–D4](../../docs/audit/ROUND01_S49_A1_20261212.md#L77). Tái hiện bằng `rg -n "rewired_triples|delta_rw|sc_rw|run_m4_eval_and_stats|detectable_sensitivity_min|detectable_fpr_max" src/experiments/prod_m2_m3_m4.py configs/prod_m2_m3_m4_v1.yaml`. Thực tế so a với b đã đổi cạnh nhưng tái dùng nền a,b nguyên gốc và đếm cảnh báo trên nút được chỉ định có điểm hữu hạn. Đích thật sự bị đổi chưa được chứng minh bằng sai khác tập cạnh. Nhóm không kề trực tiếp chưa chắc có biến thiên bằng 0. Mã gọi tiếp M3/M4, chưa có kiểm điều kiện 0,50/0,10 tại chỗ này. Chưa đánh giá mọi lớp gọi bên ngoài. Nguyên nhân là thiết kế so sánh gộp biến thiên thời gian và can thiệp. Dùng [B2 mục 3](../../reports/M2-B2-doi-chung-ghep-cap.md) làm đối chứng bổ sung Dev cùng snapshot, phân biệt đích chỉ định/thực đổi/không đo được/tăng mới/mất cờ. Với nền sáu cặp tính lại theo đúng hai nhánh. Nếu cố định nền phải ghi estimand riêng. Tách chạy Dev chẩn đoán khỏi quyền xác nhận. Đề xuất kiểm thử có can thiệp vô hiệu, mất seed, thiếu điểm và kiểm thử không cho phát hành H1 khi đối chứng bắt buộc thất bại. Chờ duyệt định nghĩa mẫu số, tiêu chí phối hợp các mốc và cách xử lý thiếu. Chưa sửa hoặc xác nhận Production.
- **M2-B3-03 · MEDIUM**. Phạm vi [src/drift/crossfit.py dòng 345 đến cuối](../../src/drift/crossfit.py#L345), [caller dòng 456–466](../../src/experiments/prod_m2_m3_m4.py#L456). Kỳ vọng ghi rõ đối chứng nào có thể hoán đổi hai mốc. Tái hiện bằng cùng [fixture dòng 41–54](../Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py#L41). r giả đối xứng ở phần tử giữa bằng 0, SED giả đối xứng bằng 5,16161 vì cắt phần dương và chuẩn hóa từng hướng trước lấy trung bình. `matched_sample_null_median` chọn ba cột đầu, tương ứng chỉ mốc a, kết quả 0,1 thành 0,3 khi đảo mốc. Đây là cơ chế đã xác nhận, chưa chứng minh vi phạm nếu estimand cố ý bất đối xứng. Không nhầm với paired3 của B2. Đề xuất ghi rõ định nghĩa, báo từng hướng và thêm kiểm thử dịch vị trí nền, đảo mốc. Mọi thay đổi cách gộp cần đăng ký. Chưa sửa, chưa biết mức ảnh hưởng thực.
- [Cùng fixture dòng 55–58](../Kiểm%20định%20nhiễu%20và%20drift%20KG/m2_checks.py#L55) đo hạng 39/64 với 40 hàng fit nhưng rank_fraction đạt 1 do mẫu số của [phép tính](../../src/drift/crossfit.py#L39) là hạng khả dĩ. Đây là lý do yêu cầu kiểm riêng số hàng và hạng tuyệt đối khi mô phỏng tập nhỏ, không dùng tỷ lệ này để khẳng định phép quay 64 chiều duy nhất. [B2](../../scripts/m2_calibration_study.py#L40) đã chặn số hàng fit không vượt chiều.

### Inferences

- Nếu hình học lỗi, dừng phép đo. Chỉ xem xét d32 rồi Relative Landmark khi đúng điều kiện đã đăng ký trước freeze, và hiệu chuẩn lại. Nếu hình học đạt nhưng đối chứng dương đã đăng ký thất bại, không được cứu bằng hạ ngưỡng hoặc chọn nhóm bậc. H1 liên tục và cờ nhị phân trả lời hai câu hỏi khác nhau. Cờ yếu không chứng minh hệ số liên tục bằng 0. Cờ đạt cũng không đủ để khẳng định biến giải thích liên tục đáng tin. Cần đo lặp mức ổn định của độ lớn, thứ hạng, tỷ lệ 0 và biến thiên sau FE của trung vị support.
- Trước khi huấn luyện nhiều, thử lỗi trên fixture ở cả hai đầu M2 → M4. Đóng băng trước cách ghi hàng mất và đối chứng, sau đó nghiên cứu trên Dev tách biệt. Không dùng tác động QA để điều chỉnh M2.

### Gaps

- Các phát hiện trên là rà soát mã và tái hiện fixture, chưa thực thi sửa. Không đọc locked, chưa có đánh giá độc lập trên corpus mới. Cần quyết định trước về biên âm tính thực tế, định nghĩa đối chứng chính, mức thay đổi RR có ý nghĩa và tiêu chí power.

## Làm sao tách quan hệ H1 khỏi nhiễu dùng chung và đánh giá độc lập?

### Takeaway

Trước khi chạy H1 xác nhận, kiểm tra liệu cùng một dao động ngẫu nhiên ở checkpoint b có thể tạo cả thay đổi SED⁺ lẫn thay đổi RR. Bổ sung chẩn đoán ghép giữa các lần huấn luyện độc lập có điều kiện trên cùng KG. Tuyệt đối không thay estimand ba seed bằng hai seed.

### Cited Findings

- [Mã tạo panel](../../src/experiments/prod_m2_m3_m4.py#L935) dùng đường đi ở a, head và gold còn hiện diện tại b, đủ SED trên support. [Hàm rank](../../src/evaluation/n1_panel.py#L69) cho thấy support gồm cả head và gold, RR phụ thuộc vector head, quan hệ, gold và các ứng viên. [RR_B và SED⁺](../../src/experiments/prod_m2_m3_m4.py#L975) tái dùng checkpoint b của ba seed. Việc cùng mô hình là một phần của đại lượng mô tả. Nếu diễn giải theo tín hiệu KG tiềm ẩn, cần xét nhiễu tương quan giữa biến giải thích và kết quả, vấn đề được phân tích trong [Shaw, He và Shepherd](https://arxiv.org/abs/1811.10147). Bài này không chứng minh có sai lệch hoặc cho phép áp thẳng hiệu chỉnh hồi quy vào KGE.
- [Đối chứng âm](https://pmc.ncbi.nlm.nih.gov/articles/PMC3053408/) chỉ phát hiện một số cấu trúc sai lệch theo giả định. [Gelman và Stern](https://sites.stat.columbia.edu/gelman/surveys.course/GelmanStern2006.pdf) chỉ rõ khác biệt giữa hai quyết định ý nghĩa thống kê không thay thế kiểm định hiệu. [MacKinnon, Nielsen và Webb, mục 7](https://pure.au.dk/ws/portalfiles/portal/391370322/1-s2.0-S0304407622000781-main.pdf#page=21) khuyến nghị báo đòn bẩy theo cụm, ảnh hưởng và độ nhạy. Ước lượng theo cụm cần biện minh sự phụ thuộc giữa cụm. [Morris, White và Crowther](https://arxiv.org/abs/1712.03198) hướng dẫn mô phỏng với tham số thật đã biết và sai số Monte Carlo. [Dwork và cộng sự](https://arxiv.org/abs/1506.02629) mô tả nguy cơ khi dùng lại tập đánh giá thích ứng.
- **M4-B3-01 · HIGH**. Phạm vi [src/experiments/prod_m2_m3_m4.py dòng 1055–1098](../../src/experiments/prod_m2_m3_m4.py#L1055). Kỳ vọng so trên cùng hàng và đủ power theo [D3](../../docs/audit/ROUND01_S49_A1_20261212.md#L77). Thực tế hai hồi quy dropna rồi lọc recurring riêng, `mde80` là 2,8 × SE. Rủi ro khác hàng nếu chỉ pseudo bị thiếu, chưa xảy ra ở mẫu Dev dưới đây. Tái hiện bằng `rg -n "dropna|q_counts|mde80|h1_res|h1_falsif" src/experiments/prod_m2_m3_m4.py`. Đề xuất đối chiếu hash khóa hàng của H1 và đối chứng, báo riêng mẫu giao chẩn đoán nếu lệch, không âm thầm đổi mẫu H1. Ghi là MDE xấp xỉ tới khi mô phỏng theo panel thực. Kiểm thử cần thêm một pseudo thiếu làm mất cả query lặp, thiếu cụm, không còn biến thiên trong FE, báo rõ sai lệch hai mẫu và từ chối chứng nhận power bằng 2,8 × SE. Chờ khóa controls, biên, tiêu chí kiểm định, phương án WCB. Chưa sửa, chưa kiểm chứng Production.

#### Đọc lại Dev đã xem, không tái chạy pipeline

Nguồn [manifest Dev 400 epoch](../../outputs/m2_m3_m4_dryrun_20261210/prod_m2_m3_m4_manifest.json) và [panel](../../outputs/m2_m3_m4_dryrun_20261210/m4_qa_panel.parquet). Tại Git `bc161ffd7dd2e6c80464b3db1658b2e44bb4e318`, cây có thay đổi, SHA-256 runner được đọc là `34adce242037a28f6a0c6a65c2ea4cd9c2bcaa0e163f4d8a7257fd60095ceae0`. Băm runner hiện tại không chứng minh trùng mã tạo bộ Dev. Manifest và panel được kiểm tra trước khi đọc. Đoạn dưới chạy trong bộ nhớ từ gốc kho qua Python WSL với một luồng BLAS. Không tạo artifact phân tích mới.

Từ 26.706 hàng có đủ cả ba cột, giữ 23.492 hàng của 6.294 query xuất hiện ít nhất hai lần và 9 chuyển tiếp. Khử FE độc lập trên panel không cân bằng bằng cách trừ lần lượt trung bình query và transition cho tới hội tụ. Hệ số tái tạo khớp manifest. Dưới đây là kết quả của phép tính tái lập, không có kiểm định mới.

| Biến giải thích | SD sau FE | β | β × SD sau FE, đơn vị RR | Khoảng tỷ trọng tổng bình phương sau FE của các chuyển tiếp |
|---|---:|---:|---:|---:|
| SED⁺ | 0,077313 | −0,031403 | −0,002428 | 4,37%–23,58% |
| Pseudo | 0,046691 | −0,084247 | −0,003934 | 3,24%–19,22% |

Tương quan hai biến giải thích sau khử FE là 0,625216. Hàng theo cụm từ 249 đến 4.937. Hai hệ số trên mỗi SD cùng chiều, trị tuyệt đối của pseudo lớn hơn về mặt mô tả. Chưa kiểm định độ chênh. [Dev](../../outputs/m2_m3_m4_dryrun_20261210/prod_m2_m3_m4_manifest.json) dùng 999 lượt WCB, p lần lượt 0,296 và 0,106. Không suy ra hai tác động bằng nhau hay cả hai bằng 0. Tỷ trọng cụm là tổng bình phương biến đã khử FE trong cụm chia tổng toàn mẫu. Chỉ số nghịch đảo tổng bình phương các tỷ trọng là 7,27 và 7,53, đơn thuần phản ánh mức tập trung. Không dùng làm bậc tự do hoặc bằng chứng độc lập.

```python
import hashlib, json, pyarrow.parquet as pq
from pathlib import Path
d=Path("outputs/m2_m3_m4_dryrun_20261210")
m=d/"prod_m2_m3_m4_manifest.json"
assert hashlib.sha256(m.read_bytes()).hexdigest()=="f54c66a22b0d8e4348bb78c671a1c38721ff6a465c020f4d1b321e27ab420161"
meta=json.loads(m.read_bytes())
assert meta["mode"]=="dev_dryrun" and not meta["scientific_certification"]
f=d/"m4_qa_panel.parquet"
assert hashlib.sha256(f.read_bytes()).hexdigest()==meta["artifacts"]["hashes"][f.name]
t=pq.read_table(f)
import numpy as np
from collections import Counter
qt = t["query_id"].to_pylist()
tt = t["transition"].to_pylist()
z = np.column_stack([t[k].to_numpy() for k in ("sed_plus_median","pseudo_drift_sym_sed","rr_arm_b")])
assert np.isfinite(z).all() and len(set(zip(qt,tt)))==len(qt)
counts = Counter(qt)
keep = np.array([counts[q]>1 for q in qt])
pairs = [(q.split("|"),a) for q,a in zip(qt,tt) if counts[q]>1]
key = [(a,p[0],tuple(p[1::2]),p[-1]) for p,a in pairs]
print("rows, unique endpoint keys",sum(keep),len(set(key)))
qval, q = np.unique(np.array(qt)[keep],return_inverse=True)
tval, g = np.unique(np.array(tt)[keep],return_inverse=True)
x = z[keep].copy()
for j in range(500):
 prev=x.copy()
 for group in (q,g):
  x -= np.stack([np.bincount(group,weights=c)/np.bincount(group) for c in x.T],axis=1)[group]
 if np.max(abs(x-prev))<1e-13: break
assert j<499
print("iterations",j,"row counts",np.bincount(g))
for c in x.T[:2]:
 s = np.bincount(g, weights=c*c)/(c@c)
 b = (c@x[:,-1])/(c@c)
 print("within sd, beta, beta*sd",c.std(),b,b*c.std(),"shares %",np.round(100*s,3),"effective",1/(s@s))
print(np.corrcoef(x.T))
```

### Inferences

1. Giữ cố định đồ thị, đường đi, support, ứng viên, bộ lọc, cutoff và lịch trình. Trong Dev, tạo hai bộ huấn luyện A và B với ba nhãn seed 13, 37, 101 mỗi bộ. Mỗi bộ cần dòng ngẫu nhiên tách biệt theo mã lần lặp đã định trước, vẫn giữ cách ghép theo thời gian nội bộ. Chạy lại với đúng cùng trạng thái ngẫu nhiên chỉ đo tính tái lập. Dùng chung mốc b trong hai chuyển tiếp kề nhau như thiết kế thật. Thiết kế dòng ngẫu nhiên mới là đề xuất nghiên cứu cần phê duyệt trước triển khai khoa học.
2. Tính X_A, X_B là SED⁺ ba seed đầy đủ và Y_A, Y_B là RR ba seed. Trước hết kiểm tra trên KG không đổi với nhiễu đã biết. Với X và Y đã khử FE trên cùng khóa hàng, đối chiếu trung bình liên hệ cùng bộ (X_A,Y_A), (X_B,Y_B) với liên hệ chéo (X_A,Y_B), (X_B,Y_A). Hiệu hiệp phương sai cùng trừ chéo bằng ½ trung bình tích (X_A−X_B)(Y_A−Y_B), triệt thành phần giống hệt giữa hai bộ nếu cố định hàng và phép chiếu. Chỉ diễn giải là nhiễu chung khi dòng ngẫu nhiên độc lập có điều kiện và cùng phân phối. Lặp theo nhiều khối, báo độ bất định. Nếu KG không đổi cho X toàn 0, báo không nhận diện được hồi quy, không điền β = 0. Giữ ước lượng H1 gốc, không thay bằng hệ số chéo. Lặp lại phép chẩn đoán với pseudo.
3. Định trước tương phản có dấu cùng thang RR, chẳng hạn chênh lệch hệ số trên một SD sau FE giữa H1 và pseudo. Nếu kỳ vọng H1 âm hơn pseudo thì định trước hướng và biên có ý nghĩa. Đánh giá hai ước lượng trên cùng hàng, cùng trọng số tái lấy mẫu theo cụm để giữ hiệp phương sai. Chỉ dùng suy luận đó nếu mô phỏng đã kiểm sai số loại I và bao phủ. Không so p riêng lẻ, không lấy biên từ số Dev. Pseudo không có ý nghĩa thống kê không chứng minh tương đương 0.
4. Mô phỏng dưới giả thuyết không và các hiệu ứng có ý nghĩa đăng ký trước, giữ số chuyển tiếp, kích thước lệch, sự lặp query, support chung, checkpoint b dùng lại và RR bị chặn theo hạng. So hai cơ chế có và không có nhiễu chung. Báo sai số loại I, bao phủ, power, tỷ lệ không ước lượng được và sai số Monte Carlo. Khi xác định MDE80, dùng lưới hiệu ứng trên thang hệ số đạt power 80%, không chọn theo β đã xem. Tăng số lượt WCB không tăng số cụm. Thử LOTO theo đăng ký và phương sai thay thế duy nhất đã khóa. Dấu hiệu mất hiệu chuẩn hoặc thiếu power dẫn đến giới hạn mô tả theo D3.
5. Lập sổ mọi Dev đã dùng bao gồm B, B2, 300/400 epoch và lần đọc lại. Khóa quy tắc chia QA theo nhóm trước khi tính điểm, kiểm tra trùng đường đi, head + chuỗi quan hệ + gold, support, nguồn và thời gian. Hai đường khác nhau vẫn có thể dùng cùng bài toán xếp hạng. Định trước cách tránh giao nhau giữa tuning và đánh giá, kể cả checkpoint ở ranh giới. Ghi băm thành viên, snapshot, mapping, ứng viên, code, cấu hình, lần truy cập và người chịu trách nhiệm trước W7. Không mở W8 trước khi đủ điều kiện. Nếu corpus tích lũy dùng chung lịch sử, chỉ phát biểu độc lập về quyết định và mẫu đã kiểm, không tuyên bố hai KG độc lập.

### Gaps

Chưa có chuẩn chân lý của drift ngữ nghĩa, bộ huấn luyện tách dòng độc lập hay panel Production chưa tiếp xúc. Chưa thể kết luận độ lớn của sai lệch, power, tương đương hoặc nhân quả. Đây là đề xuất đánh giá, không tự bổ sung điều kiện chính thức vào protocol.
