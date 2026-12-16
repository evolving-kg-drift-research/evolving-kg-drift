# Hiệu chuẩn nền nhiễu và đối chứng của M2 B3

## 1. Đọc lại B2 cho biết gì về δ, SED⁺ và độ nhạy?

### Takeaway

Giữ nguyên trọng số B2 và chỉ đọc lại cặp Dev đã xem. Ở nhóm đuôi bậc cao có dấu hiệu dịch chuyển liên tục, nhiều mức tăng bị cắt ở 0 khi chuyển sang SED⁺. Không thể quy nguyên nhân cho riêng thao tác gộp nhóm hoặc cho cường độ can thiệp. [Thiết kế B2](../M2-B2-20261212/design.json) và [dữ liệu đo](../../outputs/m2_b2_20261212/measure/manifest.json).

### Cited Findings

- Chẩn đoán bổ sung sau khi xem dữ liệu, ở 400 epoch, mức gần 10% cạnh, `paired3`. Mỗi đuôi mất một cạnh gốc và nhận một cạnh mới. Gọi d là số cạnh liên đới gốc, liều tương đối là 1/d. Điểm x là δ ở placebo, y là δ sau can thiệp. Với nền ghép cố định, y − x cũng là chênh lệch r, **chỉ đúng vì trung vị nền không đổi**. Số vượt Q95 là số sau can thiệp, không phải số cờ mới. [Đổi cạnh](../../scripts/m2_dev_pairs.py#L84), [ghép hai cặp so sánh](../../scripts/m2_dev_measure.py#L127), [công thức](../../scripts/m2_calibration_study.py#L60), [đầu vào đã đối chiếu](../../outputs/m2_b2_20261212/fit/manifest.json), [ma trận 9 cột và từng nhóm](../../outputs/m2_b2_20261212/measure/manifest.json).

| Snapshot, bậc | N | Trung vị 1/d | Trung vị y−x | δ tăng | SED⁺ tăng | SED⁺ bằng 0 ở cả hai | Vượt Q95 trước → sau |
|---|---:|---:|---:|---:|---:|---:|---:|
| T01 0–2 | 11 | 100% | 0,3433 | 7 | 7 | 0 | 2 → 9 |
| T01 3–5 | 10 | 33,33% | 0,0439 | 8 | 6 | 2 | 0 → 0 |
| T01 ≥6 | 9 | 10,00% | 0,0083 | 9 | 3 | 6 | 0 → 0 |
| T02 0–2 | 23 | 100% | 0,1935 | 22 | 22 | 0 | 1 → 10 |
| T02 3–5 | 20 | 25,00% | 0,0563 | 19 | 17 | 2 | 2 → 4 |
| T02 ≥6 | 15 | 7,69% | 0,0133 | 13 | 5 | 10 | 0 → 0 |

- T01 có 6/9 và T02 có 8/15 mục tiêu bậc ≥6 tăng δ mà vẫn nhận SED⁺ = 0 cả hai lần. Trung vị SED⁺ ở các đuôi bậc cao bằng 0 cả trước và sau ở hai snapshot. Tại ngưỡng 2, số cờ của nhóm này từ 0 lên 1 ở T01 và từ 0 đến 0 ở T02. Trung vị δ sau can thiệp tương ứng 0,0564 và 0,0800. Trung vị Q95 LTO của cả nhóm bậc cao tương ứng 0,4405 và 0,4464. [Ma trận đã lưu](../../outputs/m2_b2_20261212/measure/manifest.json), [cờ theo nhóm](../../outputs/m2_b2_20261212/measure/rates.csv).
- T01 gộp cả ba nhóm, 15 giá trị nền ghép lớn nhất đều là bậc 0–2. T02 gộp bậc ≥3, năm giá trị nền lớn nhất trong nhóm đó đều thuộc bậc 3–5. Các tập lớn nhất này được đếm trước LTO để mô tả thành phần đuôi, các ngưỡng và cờ tính sau LTO từng nút. [Nhóm, khoảng cách và kết quả](../../outputs/m2_b2_20261212/measure/manifest.json), [quy tắc gộp nhóm](../../src/drift/crossfit.py).
- Mẫu số rất quan trọng. T01 và T02 ở mức cao có 9/30 và 14/58 đuôi vượt Q95 sau can thiệp. Trước can thiệp có 2/30 và 3/58, có 7 và 11 cảnh báo mới và không mất cờ trên đuôi. Tỷ lệ phát hiện sau can thiệp, tỷ lệ báo mới trên toàn bộ mục tiêu và xác suất báo mới trong số chưa báo trước đó lần lượt dùng các tử/mẫu số khác nhau. Ví dụ T01 là 9/30, 7/30 và 7/28. Không gọi bất kỳ tỷ lệ nào là độ nhạy đổi nghĩa. [Bảng gốc](../../outputs/m2_b2_20261212/measure/rates.csv), [logic phân nhóm](../../scripts/m2_dev_measure.py#L53).

### Inferences

- Số cờ bằng 0 không cho biết mức đáp ứng của δ. Với hệ số chuẩn hóa dương và nền cố định, giá trị tăng ở vùng dưới trung vị nền bị mất khi lấy phần dương. Đây là tính chất của công thức. Sự tăng của δ tự nó không phân biệt tín hiệu với nhiễu học lại. B3 cần đo đồng thời δ, r, phân phối SED⁺, khối lượng tại 0, tỷ lệ đồng hạng và biến thiên trong nhóm bậc, không điều chỉnh điểm H1 dựa vào kết quả. Trên truy vấn đủ hỗ trợ và trung vị thông thường, nếu hơn một nửa số thực thể hỗ trợ duy nhất nhận 0 thì trung vị của dãy không âm bằng 0. Cần kiểm tra riêng ở M4 khi được phép, trước khi xem RR. [Protocol](../../configs/protocol_v1.yaml#L51), [công thức B2](../../scripts/m2_calibration_study.py#L76).

### Gaps

- Mỗi snapshot chỉ có một cặp hoán vị đánh giá, các nút dùng chung mô hình và phép căn chỉnh. Chưa biết liều tương đối tăng hay gộp nhóm khác sẽ thay đổi kết quả thế nào. Chưa thể suy ra tỷ lệ truy vấn mất biến thiên hoặc ảnh hưởng thực tế đến H1 từ các đuôi can thiệp. [B2](../../reports/M2-B2-doi-chung-ghep-cap.md).

### Tái lập chẩn đoán

Lệnh Python dưới đây chạy từ gốc dự án, dùng NumPy trong môi trường B2. Không phát sinh tệp dữ liệu mới. [Manifest fit](../../outputs/m2_b2_20261212/fit/manifest.json) và [manifest đo](../../outputs/m2_b2_20261212/measure/manifest.json) lưu commit `bc161ff`, cây làm việc có thay đổi, seed 13, 37, 101 và config hash `091be9e3838a552c0cddf89cbea33fefca090be5c1c471bf44e14ac962baecc0`. Lệnh kiểm băm từng artifact và tính lại bằng thống kê thứ tự, không huấn luyện.

```python
import numpy as np, hashlib, json, pathlib, math
root=pathlib.Path("outputs/m2_b2_20261212")
for d,expected in zip(("fit","measure"),("a56fc814b1e316301b10510afef10f68a7a70b143d1f81a07ec04dc0ba697659","548964ba36519308fbb953e026ce63105eda7540089edb0d335f5692c3d1526f")):
 p=root/d/"manifest.json"
 assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
 for name,h in json.loads(p.read_bytes())["artifacts"]["hashes"].items():
  assert hashlib.sha256((p.parent/name).read_bytes()).hexdigest()==h
for sid in ("T01","T02"):
 g=json.loads((root/"fit"/(sid+".json")).read_bytes())
 with np.load(root/"measure"/(sid+"_measurements.npz")) as a:
  D=lambda arm:np.median(a["400_"+arm][:,:3],axis=1)
  null,x,y=D("calibrate"),D("placebo"),D("paired10")
  b,z=a["buckets"],a["groups"]
  degree=np.array(g["degree"])
  target=np.isin(g["entities"],[t for (_,_,t),(_,_,s) in zip(g["triples"],g["high"]) if s!=t])
  ref=lambda i: null[(z==z[i]) & (np.arange(len(z))!=i)]
  q=np.array([np.sort(ref(i))[math.ceil(.95*len(ref(i)))-1] for i in range(len(z))])
  for k in range(3):
   group=b==k
   m=target&group
   print(sid,k,"placebo",(x[group]>q[group]).sum(),group.sum(),"median by group null,x,q",np.round([np.median(u[group]) for u in [null,x,q]],4),"n,up,before,after",m.sum(),(y[m]>x[m]).sum(),(x[m]>q[m]).sum(),(y[m]>q[m]).sum(),"d_med,frac_med,med_delta_diff,med_margin",np.round([np.median(degree[m]),np.median(1/degree[m]),np.median((y-x)[m]),np.median((y-q)[m])],4))
  for j in np.unique(z):
   t=z==j
   print(sid,"merged",j,"top",np.bincount(b[t][np.argsort(null[t])[-math.ceil(.05*t.sum()):]],minlength=3),"qrange",q[t].min(),q[t].max())
  m0=np.array([np.median(ref(i)) for i in range(len(z))])
  scale=np.array([1.4826*np.median(np.abs(ref(i)-m0[i]))+1e-4 for i in range(len(z))])
  sx,sy=np.maximum(x-m0,0)/scale,np.maximum(y-m0,0)/scale
  for k in range(3):
   m=target&(b==k)
   print(sid,k,"sed+,=,-",sum(sy[m]>sx[m]),sum(sy[m]==sx[m]),sum(sy[m]<sx[m]),"zeros both",sum((sy[m]==0)&(sx[m]==0)),"flags before,after",sum(sx[m]>=2),sum(sy[m]>=2),"sed medians before,after,med delta",np.round([np.median(v[m]) for v in (sx,sy,sy-sx)],3),"delta+ and still zero",sum((x[m]<y[m])&(sy[m]==0)))
   print("Qbefore after placebo other direction",sum(x[m]>q[m]),sum(y[m]>q[m]),"med delta,after raw",np.round([np.median(v[m]) for v in (x,y)],4))
```

## 2. Q95 có kiểm soát báo sai ở 5% không?

### Takeaway

Chưa. Cần tách sai khác do hạng hữu hạn, sự khác nhau giữa thống kê cần đo và thống kê nền, cùng tính không đồng nhất theo bậc. Báo sai chung cũng không bảo đảm báo sai trong từng nhóm. [Romano, Patterson và Candès, 2019, Định lý 1](https://arxiv.org/pdf/1905.03222), [Barber và cộng sự, 2021](https://arxiv.org/pdf/1903.04684).

### Cited Findings

- Với n điểm tham chiếu và điểm thử cùng có thể hoán đổi vị trí theo phân phối chung, không đồng hạng, hạng điểm thử đều trên 1 tới n+1. Nếu dùng Q95 theo B2, k = ⌈0,95n⌉, sự kiện điểm thử lớn hơn giá trị tham chiếu thứ k có xác suất (n+1−k)/(n+1). Đây là phép suy ra từ đối xứng hạng. Với n = 295, 515 và 82 của B2, xác suất lý tưởng tương ứng 15/296 = 5,07%, 26/516 = 5,04% và 5/83 = 6,02%. Nhóm gộp T02 bậc ≥3 có 6/83 = 7,23% cờ placebo, gồm 6/60 bậc 3–5 và 0/23 bậc ≥6. Chênh lệch với ví dụ lý tưởng tương ứng một cờ trên nhóm gộp, chưa đủ để kết luận lệch có hệ thống. [Q95 trong mã](../../scripts/m2_calibration_study.py#L73), [kết quả Dev](../../outputs/m2_b2_20261212/measure/rates.csv), [lập luận theo hạng và hiệu chỉnh hữu hạn mẫu](https://arxiv.org/pdf/1905.03222).
- Phương pháp conformal tách mẫu dùng mức phân vị có điều chỉnh theo n+1 dưới điều kiện trao đổi được. Bảo đảm đó ở mức biên, không tự động áp dụng từng giá trị biến đồng hành. Ở B2, điều kiện trao đổi được giữa điểm thử và các điểm tham chiếu **chưa được chứng minh**. Phụ thuộc không tự bác bỏ tính trao đổi, nhưng không được giả định các phép đo độc lập. [Romano và cộng sự](https://arxiv.org/pdf/1905.03222), [Barber và cộng sự](https://arxiv.org/pdf/1903.04684).
- Sáu khoảng cách khác seed dùng lại ba mô hình ở mỗi mốc. Chúng khác cấu trúc phụ thuộc và khác phép tổng hợp so với ba cặp cùng seed. Trung vị sáu khoảng cách không nhất thiết có cùng đuôi với trung vị ba khoảng cách, ngay cả khi từng khoảng cách có cùng phân phối biên. Nền ghép B2 khớp cách lấy trung vị, nhưng thực thể, bậc, hình học, quá trình học và phép fit có thể làm các điểm không trao đổi được. LTO chỉ loại điểm đích ra khỏi danh sách tham chiếu, không loại hết ảnh hưởng qua huấn luyện và các fold. [Bộ so sánh](../../scripts/m2_calibration_study.py#L25), [mô phỏng B](../../reports/M2-B-kiem-dinh-nen-nhieu.md), [thiết kế B2](../M2-B2-20261212/design.json).

### Inferences

- Trước khi đề xuất đổi ngưỡng, cần đánh giá trực tiếp tỷ lệ báo sai trên các đối chứng mới khớp đúng cơ chế nhiễu. Nếu khảo sát hạng hiệu chỉnh hoặc p-value từ khối lặp, chỉ làm đối chiếu phụ trên Dev. Điều chỉnh công thức hạng không sửa được sai cơ chế nền. Cũng không thể nhận tỷ lệ báo sai theo nút là xác suất có ít nhất một báo sai trên toàn đồ thị hoặc tỷ lệ phát hiện sai trong số cờ. [Phân biệt biên và có điều kiện](https://arxiv.org/pdf/1903.04684), [D2](../../docs/audit/ROUND01_S49_A1_20261212.md).

### Gaps

- Không có định lý trong các nguồn trên xác nhận 5% báo sai cho quy trình KGE của dự án. Cần biết chính xác mục tiêu là mức trung bình trên các nút, trên chuyển tiếp hay theo bậc, trước khi quyết định cách tổng hợp. [Protocol](../../configs/protocol_v1.yaml#L50).

## 3. Thí nghiệm nào cần ưu tiên?

### Takeaway

Đề xuất B3 tách nhiễu của phần mềm, nhiễu học lại, phản ứng của bộ đo và độ khó can thiệp thành các phép thử có thể bác bỏ riêng. Chưa thay nền hay ngưỡng chính. [Protocol](../../configs/protocol_v1.yaml#L35), [B2](../../reports/M2-B2-doi-chung-ghep-cap.md).

### Cited Findings

- Hai mức “10%” khác nghĩa. B2 sửa xấp xỉ 10% **cạnh** trên một mốc, giữ nguyên số cạnh liên đới theo quan hệ, mỗi đuôi bị sửa một cạnh. Runner chính chọn xấp xỉ 10% **thực thể chung**, sửa cạnh liên đới ở mốc B, so A với B đã sửa và dùng lại nền gốc. Runner khử trùng bộ ba nên số sửa thực tế phải đo lại. Phép thử đó bao gồm cả biến thiên lịch sử và can thiệp. Không so hai tỷ lệ như cùng một thước đo. [B2](../../scripts/m2_dev_pairs.py#L84), [runner](../../src/experiments/prod_m2_m3_m4.py#L555), [cấu hình](../../configs/prod_m2_m3_m4_v1.yaml#L36).
- Đối chứng phù hợp có thể phát hiện hiệu ứng vốn xuất hiện cả khi không có biến đổi thực. Nghiên cứu về embedding từ cung cấp nguyên tắc thiết kế, không xác nhận tham số cho KGE. [Dubossarsky, Weinshall và Grossman, 2017](https://aclanthology.org/D17-1118/). Tích vô hướng từng cặp là cách đối chiếu hình học không cần fit phép quay. [Yin và Shen, 2018, định nghĩa 1–2](https://proceedings.neurips.cc/paper/2018/file/b534ba68236ba543ae44b22bd110a1d6-Paper.pdf).
- Thiết kế mô phỏng nên xác định đại lượng, cơ chế sinh, cách đo hiệu năng và sai số Monte Carlo. Khi các phương pháp chạy cùng khối, so sánh từng cặp trong khối. [Morris, White và Crowther, 2019, mục 5–6](https://onlinelibrary.wiley.com/doi/full/10.1002/sim.8086).

### Inferences

1. **Không cần huấn luyện mới trước khi kiểm thử hình học.** Trên fixture có nghiệm biết trước, quay trực giao và tịnh tiến toàn bộ, sau đó dịch chuyển có chọn lọc một nhóm. So kết quả sau căn chỉnh với sai khác khoảng cách Euclid từng cặp trên một tập tham chiếu cố định từ trước. Khoảng cách này bất biến trước quay và tịnh tiến chung. Ma trận tích vô hướng thô chỉ bất biến trước quay, cần định tâm nếu muốn so cả tịnh tiến. Phép đối chiếu phụ có thể nhận thay đổi của chính điểm tham chiếu, không tự định vị được nút gây thay đổi. Nếu biến đổi cứng toàn cục tạo sai khác vượt dung sai số đã định hoặc thiếu một trong chín phép, dừng việc phát hành điểm. [Kiểm thử hiện có](../../tests/scientific/test_centered_cosine_estimand.py), [trực giác hình học](https://proceedings.neurips.cc/paper/2018/file/b534ba68236ba543ae44b22bd110a1d6-Paper.pdf).
2. **Tách sham khỏi đối chứng âm ngẫu nhiên.** Sham bất biến theo đánh số kiểm tra phần mềm, không phải phép ước lượng báo sai trong học lại. Ở mỗi kịch bản đã định, dành các khối khác nhau cho hiệu chuẩn và đánh giá. Mỗi khối lặp dùng một lần rút biến nhiễu đã công bố trước, cùng ba seed và đầu vào cho các phương pháp so sánh. Không lặp cùng seed, dữ liệu và thứ tự rồi đếm các bản giống nhau như lần lặp mới. Dùng placebo nguyên cạnh để đo tỷ lệ báo sai theo bậc và theo vai trò mục tiêu, không gọi nhóm không kề trực tiếp là âm tuyệt đối. [B2](../../reports/M2-B2-doi-chung-ghep-cap.md), [đối chứng phù hợp](https://aclanthology.org/D17-1118/).
3. **Đối chứng dương hai trục.** Trên cùng tập mục tiêu và cùng snapshot B, đối chiếu thay một cạnh với thay một tỷ lệ liên đới định trước trên từng đỉnh. Giữ cố định quy tắc xác định tập được can thiệp. Ghi liều đạt được, trùng, vô hiệu, vai trò và bậc trước khi tính điểm. Nút bậc 1 không thể nhận liều phân số bằng phép sửa một cạnh, cần báo phần không khả thi thay vì bỏ hậu nghiệm. Phân biệt B với B′ cùng mốc và phép so A–B′ có biến thiên lịch sử, dùng A–B trên cùng nút làm đối chứng. Với mọi kịch bản, tính đồng thời nền cũ và nền thử trên cùng khoảng cách để tách tác động chuẩn hóa khỏi liều. Không thay quy tắc chính trong khi đo. [Thiết kế B2](../M2-B2-20261212/design.json), [runner](../../src/experiments/prod_m2_m3_m4.py#L597).
4. **Độ chính xác trước khi mở rộng.** Tính tỷ lệ mỗi khối, báo riêng từng snapshot. Với R khối độc lập có cùng cơ chế, MCSE cho chênh lệch trung bình là độ lệch chuẩn của R chênh lệch ghép chia căn R. Có thể ước lượng độ lệch chuẩn s từ một pilot tách biệt và ấn định R ≈ ⌈(s/ε)²⌉ trước phép đánh giá mới, ε là độ chính xác MCSE mong muốn. Ví dụ minh họa s = 0,05 và ε = 0,01 cho 25 khối, s = 0,10 cần 100. Các con số không phải ngưỡng đã duyệt. Chỉ một cặp hoán vị B2 chưa cho phép ước lượng s thực trên Dev. MCSE chỉ thể hiện biến thiên do cơ chế rút lại trên đồ thị cố định, không đại diện cho bất định trên corpus mới. [Thiết kế và độ chính xác mô phỏng](https://onlinelibrary.wiley.com/doi/full/10.1002/sim.8086).
5. **So sánh tại cùng báo sai.** Nếu ước lượng ngưỡng phụ trên khối hiệu chuẩn thì khóa trước khối đánh giá và báo cả FPR lẫn độ nhạy thực đạt trên khối đánh giá. Không ép FPR trên chính tập đánh giá rồi diễn giải như xác nhận. Báo không đủ bằng chứng khi thiếu hỗ trợ, thiếu khối hoặc độ chính xác không đạt. Trước khi chuyển sang H1, đối chứng và biến liên tục cần đáp ứng tiêu chí đăng ký riêng. Quy tắc dự phòng chỉ được mô tả, không chọn ngưỡng hoặc mẫu theo kết quả đã xem. [B2, phân tích ROC hậu nghiệm](../../reports/M2-B2-doi-chung-ghep-cap.md), [D1–D5](../../docs/audit/ROUND01_S49_A1_20261212.md).

### Gaps

- Chưa thực hiện các thí nghiệm B3, chưa đo A1, H1 hoặc xác nhận G3. Chỉ đọc dữ liệu Dev B2 và tính thêm thống kê mô tả. Các lựa chọn mức can thiệp, ngưỡng chấp nhận, cơ chế hiệu chuẩn và thay đổi runner còn cần quyết định riêng theo [protocol](../../configs/protocol_v1.yaml) và [trạng thái dự án](../../docs/PROGRESS.md).
