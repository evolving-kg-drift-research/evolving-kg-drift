# Tính bất biến theo ID của huấn luyện M2

## Tăng quy mô có phá ghép cùng seed trước khi học không?

### Takeaway

Có. T01 → T02 của Dev làm đổi vector ban đầu của 295/296 thực thể chung và 9/9 quan hệ chung ở cả ba seed. Chỉ sửa khởi tạo thực thể sẽ bỏ sót luồng khởi tạo quan hệ và cách sinh ứng viên âm. [Thiết kế B2](../M2-B2-20261212/design.json) · [Bảng T01](../../outputs/m2_b2_20261212/fit/T01.json) · [Bảng T02](../../outputs/m2_b2_20261212/fit/T02.json) · [Phép tái lập bên dưới](#tai-lap)

### Cited Findings

- [Runner](../../src/experiments/prod_m2_m3_m4.py#L375) lấy ánh xạ ở từng snapshot riêng và sắp bộ ba, [SnapshotDataset](../../src/kge/contract.py#L122) xếp ID theo thứ tự từ điển. Tính xác định trong một snapshot không bảo đảm giữ thứ hạng giữa hai mốc. [Worker](../../src/experiments/prod_m2_m3_m4.py#L261) dùng [TransE-L2 d64, seed 13, 37, 101](../../configs/prod_m2_m3_m4_v1.yaml#L6). [Hàm khởi tạo](../../src/kge/model.py#L60) dùng một luồng số ngẫu nhiên sinh toàn bộ vector thực thể trước, rồi sinh quan hệ. Cả hai loại được chuẩn hóa L2.
- Đối chiếu [T01](../../outputs/m2_b2_20261212/fit/T01.json) và [T02](../../outputs/m2_b2_20261212/fit/T02.json) bằng [phép tái lập](#tai-lap) cho thấy 296 → 599 thực thể, 9 → 10 quan hệ và 291 → 586 bộ ba. Giữ nguyên 296 ID và 291 bộ ba cũ. 253 ID giữ nguyên toàn bộ bộ ba kề theo hướng và nhãn, trong đó 252 đổi chỉ số. Tập này chỉ là nhóm mô tả sau đối chiếu, không dùng làm neo hoặc nhãn âm. Không chứng minh thực thể không bị tác động gián tiếp.
- [Phép khởi tạo thực tế](#tai-lap) chưa chạy SGD. 296 vector cũ trùng nguyên 296 hàng đầu của T02. Chỉ một hàng giữ cùng ID, 139 chuyển sang ID cũ khác, 156 chuyển sang ID mới. Trong 9 quan hệ, chỉ 2 đổi chỉ số nhưng cả 9 đổi vector. Vector quan hệ có chỉ số j ở T01 dùng chính đoạn RNG tại hàng 296 + j của T02. Kiểm tra thấy cả 9 trùng chính xác các vector thực thể tại hàng 296–304 của T02, gồm 4 ID cũ và 5 ID mới, với từng seed. Đây là sự dùng lại các lượt rút ngẫu nhiên giữa hai lần khởi tạo, không phải sao chép trọng số đã học hoặc dùng dữ liệu tương lai.
- [Worker](../../src/experiments/prod_m2_m3_m4.py#L277) khởi động lại RNG huấn luyện với cùng seed. [train_epoch](../../src/kge/model.py#L123) dùng chung luồng huấn luyện để xáo trộn, chọn phía đầu/đuôi với xác suất 1/2 và lấy ứng viên đều có hoàn lại. Thử tối đa 100 lần trên phía đã chọn, loại ID gốc và mọi bộ ba dương. Hết lượt thì bỏ bộ ba. Số lần rút phụ thuộc đồ thị, có thể làm lệch luồng của cả các bước sau. Tách hai bộ sinh có cùng seed không tự tạo độc lập thống kê.
- [Tính trực tiếp từ các tập ứng viên](#tai-lap). Trước lọc, khoảng cách biến thiên toàn phần TV giữa hai phân phối đề xuất đều là 1 − 296/599 = 50,58%. Sau lọc, xét riêng mỗi bộ ba chung và cùng phía, gọi A và B là hai tập ID hợp lệ. Với các lượt rút đều độc lập, có điều kiện tìm được mẫu trong 100 lần thì ID được chọn phân bố đều trên tập hợp lệ, do mọi ID hợp lệ có cùng xác suất ở mỗi lần thử. Xác suất bỏ ở một mốc bằng (1 − số ID hợp lệ / số ID toàn mốc)^100, tối đa khoảng 1,92 × 10⁻¹²⁷ trên các ô đã xét. Với mọi phép ghép bảo toàn hai phân phối đều có điều kiện, xác suất trùng ID không vượt tổng theo ID của xác suất nhỏ hơn ở hai phía. Do đó P(khác ID) ≥ TV = 1 − |A ∩ B| / max(|A|,|B|). Trung bình đều qua 291 × 2 = 582 ô, TV là 50,76%, khoảng 50,25–51,72%. Đây là cận lý thuyết cho ghép hai phân phối đã chấp nhận của cùng cạnh, cùng phía. Đây không phải tỷ lệ bất đồng ghi được từ trace SGD, tỷ lệ mẫu bị loại, hay tỷ lệ báo sai.

### Inferences

- Cùng seed có thể đồng thời làm đổi khởi tạo trên ID đúng và ghép nhầm vector với ID khác. Đây là một cơ chế có thật trước SGD. Mức truyền sang δ, SED⁺ và hồi quy chưa xác định. Không thể bắt tất cả mẫu âm trùng qua hai KG mà vẫn giữ phân phối hợp lệ từng mốc.
- [B2](../../reports/M2-B2-doi-chung-ghep-cap.md) hoán vị chỉ số trong tập đóng. Cần một đối chứng cho tăng trưởng có thay đổi số hạng, gồm cả số thực thể và quan hệ. Ngay cả thực thể giữ nguyên tập cạnh kề vẫn chịu ảnh hưởng chung qua quan hệ, mẫu âm, số bước và căn chỉnh.

### Gaps

- Chỉ hai snapshot đã xem, không có dữ liệu Production hoặc bằng chứng độc lập cho H1. Chưa suy ra cường độ ảnh hưởng sau huấn luyện. Không suy từ hai mốc sang mọi giai đoạn hay kết luận lỗi ngữ nghĩa.

<a id="tai-lap"></a>
**Tái lập chỉ đọc** trong WSL Ubuntu, Python 3.11.18, thư mục gốc kho. Nguồn [manifest fit](../../outputs/m2_b2_20261212/fit/manifest.json) tại Git `bc161ffd7dd2e6c80464b3db1658b2e44bb4e318`, cây làm việc có thay đổi. Đoạn dưới kiểm băm manifest, hai JSON được tạo từ [Parquet có kiểm tra băm của B2](../../scripts/m2_dev_pairs.py#L62), cấu hình, mã huấn luyện và phiên bản runner tại thời điểm rà soát. Không gọi runner, không ghi artifact hoặc truy cập QA.

```bash
PYTHONPATH=src:. /home/ducan/.venv-evolving-kg/bin/python -B - <<'PY'
import hashlib,json,sys
from pathlib import Path
from kge.model import TransEModel, TransEConfig
from kge.contract import SnapshotDataset
p=Path("outputs/m2_b2_20261212/fit")
sha=lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
m=json.loads((p/"manifest.json").read_bytes())
assert sha(p/"manifest.json")=="a56fc814b1e316301b10510afef10f68a7a70b143d1f81a07ec04dc0ba697659"
assert all(sha(Path(f))==h for f,h in m["code"].items())
assert sha(Path("configs/prod_m2_m3_m4_v1.yaml"))==m["inputs"]["backbone_config_sha256"]
assert sha(Path("src/experiments/prod_m2_m3_m4.py"))=="34adce242037a28f6a0c6a65c2ea4cd9c2bcaa0e163f4d8a7257fd60095ceae0"
print(sys.version,sha(Path("src/kge/model.py")),sha(Path("src/kge/contract.py")))
def read(s):
    assert sha(p/s)==m["artifacts"]["hashes"][s]
    x=json.loads((p/s).read_bytes())
    t=set(map(tuple,x["triples"]))
    assert len(t)==len(x["triples"])
    ds=SnapshotDataset.create(x["sid"],sorted(t))
    e,r=ds.get_entity_mapping(),ds.get_relation_mapping()
    assert list(e)==x["entities"] and r==x["relations"]
    return e,r,t
a,r,g=read("T01.json")
b,s,h=read("T02.json")
common=a.keys()&b.keys()
adj=lambda G,i:{t for t in G if i in (t[0],t[2])}
fixed={i for i in common if adj(g,i)==adj(h,i)}
print("nodes",len(a),len(b),len(common),len(fixed),sum(a[i]!=b[i] for i in common),sum(a[i]!=b[i] for i in fixed))
print("rels",len(r),len(s),len(r.keys()&s.keys()),sum(r[i]!=s[i] for i in r.keys()&s.keys()))
print("edges",len(g),len(h),len(g&h),len(g-h),len(h-g))
print("old-other, old-new",sum(i in a and a[i]!=b[i] for i in list(b)[:len(a)]),sum(i not in a for i in list(b)[:len(a)]))
print("old relation rows landing on persistent IDs in T02",sum(i in a for i in list(b)[len(a):len(a)+len(r)]))
for seed in (13,37,101):
    cfg=TransEConfig(dimension=64,seed=seed,norm=2,margin=2.,learning_rate=.01,epochs=400,batch_size=1,normalize_entities=True)
    u,v=TransEModel(a,r,cfg),TransEModel(b,s,cfg)
    assert u.entity_embeddings==v.entity_embeddings[:len(a)]
    assert len(set(map(tuple,v.entity_embeddings+v.relation_embeddings)))==len(b)+len(s)
    print(seed,sum(u.get_entity_embedding(i)==v.get_entity_embedding(i) for i in common),
          sum(u.get_relation_embedding(i)==v.get_relation_embedding(i) for i in r.keys()&s.keys()),
          u.relation_embeddings==v.entity_embeddings[len(a):len(a)+len(r)])
def allowed(E,G,x):
    i,j,k=x
    return (set(E)-{p for p,q,t in G if (q,t)==(j,k)},set(E)-{t for p,q,t in G if (p,q)==(i,j)})
tv=[]
skip=[]
for t in sorted(g&h):
    for A,B in zip(allowed(a,g,t),allowed(b,h,t)):
        skip.extend([(1-len(A)/len(a))**100,(1-len(B)/len(b))**100])
        tv.append(1-len(A&B)/max(len(A),len(B)))
print("TV",len(tv),min(tv),sum(tv)/len(tv),max(tv))
print("proposal TV",1-len(common)/max(len(a),len(b)), "max P(skip)",max(skip))
PY
```

## Thử nghiệm tối thiểu nào cần ưu tiên?

### Takeaway

Định nghĩa trước nghiên cứu muốn đo độ nhạy khi điều khiển cùng nguồn ngẫu nhiên hay độ khác nhau giữa hai lần tái huấn luyện theo quy trình triển khai. Phân biệt bằng đối chứng cùng đồ thị và tăng trưởng có kiểm soát. [Protocol hiện hành](../../configs/protocol_v1.yaml#L28) vẫn đặt nền cùng snapshot khác seed.

### Cited Findings

- [Méroué, Gandon và Monnin, 2026, bản thảo](https://arxiv.org/pdf/2606.03365) phân tách khởi tạo, thứ tự bộ ba, lấy mẫu âm và các nguồn bất ổn khác trong KGE. Kết quả của họ không cho phép chuyển một tỷ lệ đóng góp sang TransE này.
- [Glasserman và Yao, 1992, mục 1–2](https://business.columbia.edu/sites/default/files-efs/pubfiles/4261/glasserman_yao_guidelines.pdf) chỉ ra tác động của số ngẫu nhiên chung lên hiệp phương sai và điều kiện để giảm phương sai. [Salmon về Random123](https://random123.com/) cho thấy có thể truy cập lượt rút theo bộ đếm mà không phụ thuộc vào những lượt trước. Đây là cơ sở kỹ thuật cho thử nghiệm, không bảo đảm hiệu chuẩn.
- [Goyal và cộng sự, DynGEM](https://arxiv.org/pdf/1805.11273) tận dụng biểu diễn thời điểm trước để huấn luyện tiếp khi đồ thị tăng trưởng. Đây là câu hỏi khác với [huấn luyện lại có kiểm soát trong dự án](../../docs/modules.md#L138). Không biến nhánh ghép RNG thành nạp checkpoint cũ.

### Inferences

1. Ghi trước hai chế độ. Giữ thuật toán hiện tại làm mốc. Đặt nhánh phụ khởi tạo theo (phiên bản, seed, loại entity/relation, ID đang có ở cutoff, tọa độ), không dùng danh mục tương lai, không nạp trọng số cũ. Đổi đồng biến đầu vào có thể đổi cả kỳ vọng khoảng cách phi tuyến dù mỗi biên cùng luật. Với X, Y là hai tọa độ, E[(X−Y)²] = Var X + Var Y − 2Cov(X,Y) + (EX−EY)². Vì vậy cùng seed chặt hơn không mặc nhiên là ít chệch hơn.
2. Trước SGD dùng kiểm thử biến hình. Hoán vị đồng thời hàng entity và relation trên cùng tập, đảo thứ tự đầu vào trước sắp chuẩn, kiểm sau giải ánh xạ. Thêm ID ở đầu, giữa, cuối thứ tự chuẩn trên fixture. Các vector khởi tạo của ID cũ phải giữ nguyên trong nhánh theo ID, ID mới có vector hợp lệ, ánh xạ đúng từng cutoff. Chỉ yêu cầu checkpoint trùng từng phần tử khi đồ thị và mọi nguồn ngẫu nhiên theo ID không thay đổi. Không buộc trùng khi KG thực sự tăng.
3. Trên Dev, thiết kế 2 × 2 giữa khởi tạo (theo hàng hoặc theo ID cho cả hai loại) và luồng SGD (hiện tại hoặc theo từng sự kiện). Luồng tách dùng khóa riêng cho thứ tự theo epoch và bộ ba, phía thay thế, lượt thử mẫu âm. Chọn trong danh sách ID chuẩn **của chính mốc đó**, bảo toàn luật đều, miền và giới hạn 100 lần, ghi số lần loại và bỏ. Dùng cùng seed 13, 37, 101, cùng số epoch và các lần lặp ngoài bằng khối can thiệp định trước. Đo lại cả nền của mỗi nhánh. Đây là so sánh hai nhóm cơ chế, chưa tách riêng được từng thành tố SGD. Nếu cần tách quan hệ, thêm một nhánh chỉ đổi khởi tạo entity.
4. Đối chứng từ cùng một snapshot Dev. (i) Không đổi cạnh, đổi số thứ tự lưu trữ. (ii) Thêm thành phần không kề gồm các ID fixture mới và cạnh theo thiết kế, vẫn cho phép chúng làm mẫu âm. (iii) Cùng số thực thể, quan hệ, số cạnh và bước cập nhật như (ii), đổi một phần kết nối tới mục tiêu theo bậc và tỷ lệ cạnh bị sửa, kiểm đối chiếu cùng đối tượng. Bảo toàn kiểu và kiểm trùng. Nhánh (ii) đo ảnh hưởng tăng trưởng toàn cục, không phải âm tuyệt đối cho embedding. Nếu muốn tách riêng mở rộng miền âm, dùng phép thử sampler trên cùng danh sách bộ ba dương, chỉ thay tập ứng viên bằng ID giả lập có sẵn ở mốc thí nghiệm. Tất cả chỉ là fixture hoặc dẫn xuất Dev, không thêm KG giả vào pipeline.
5. Dừng khi sai lineage, lộ ID tương lai, thất bại bất biến, lệch luật chọn mẫu, thiếu seed hoặc phép đo căn chỉnh không hợp lệ. Định trước so sánh ở cùng tỷ lệ báo sai trên khối độc lập, báo độ nhạy theo bậc và liều trên từng đỉnh, tính cả trường hợp không chấm được. Không dùng kết quả để chọn neo, thu hẹp nhóm hay chỉnh ngưỡng. Thay chính sách RNG, phân phối âm, định nghĩa nền hay H1 chính phải có phê duyệt khoa học và phiên bản tương ứng trước khi áp dụng, theo [protocol](../../configs/protocol_v1.yaml#L28) và [giới hạn D1–D5](../../docs/audit/ROUND01_S49_A1_20261212.md).

### Gaps

- Chưa chạy các nhánh đề xuất. Chưa biết mức đồng biến phù hợp với cách tái huấn luyện dự kiến, chưa hỗ trợ thay quy trình chính hoặc mở G3. G1/G2 và trạng thái M1 theo [tiến độ](../../docs/PROGRESS.md).
