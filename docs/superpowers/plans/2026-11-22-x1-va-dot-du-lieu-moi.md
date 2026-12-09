# Brief triển khai X1 và đợt dữ liệu mới

**Trạng thái** Đã bắt đầu bước 1–4 ngày 22/11/2026. Phạm vi brief từ chuẩn bị pilot X1 đến bàn giao M1 và đánh giá drift/QA. Mốc đối chiếu là nhánh `codex/x1-data-pilot`, commit `5a7972f`.

**Mục tiêu** Đo xem Gemini có cải thiện trích xuất trên kho bài hiện có, xác định dữ liệu có đủ tín hiệu quanh thực thể cũ, rồi mới quyết định dựng ứng viên mới. Mỗi bước có artifact, tiêu chí nghiệm thu và điểm dừng riêng.

**Căn cứ** [Protocol](../../../configs/protocol_v1.yaml) chi phối phép đo và quần thể. [Đặc tả M1](../../data_pipeline_spec.md) chi phối Stage 4.3–4.18. [Đăng ký X1](../../../configs/x1_reextraction_pilot_v34.yaml) chi phối pilot. [Khung v1.1-draft](../../EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v1.md) dùng để lập kế hoạch. G1 mô phỏng của khung mới và Gate G1 về toàn vẹn thời gian của M1 là hai phép kiểm riêng.

Ghi quyết định khoa học vào decision log theo phạm vi đã duyệt. Với bước nghiệp vụ, theo trình tự kiểm tra đầu vào → thực hiện → kiểm bằng chứng → báo cáo → dừng để duyệt bước sau. Báo riêng `IMPLEMENTED`, `TESTED`, `EXECUTED` và `VERIFIED`. Bảo toàn raw, FactVersion, bộ mẫu X1 và các phiên bản v3.1–v3.3. Dùng run ID mới cho đầu ra mới. Stage 4.3 đã khóa. [Quy tắc vận hành](../../../AGENTS.md)

Mỗi run ghi commit, dirty state, phiên bản và hash cấu hình, hash đầu vào/đầu ra và seed theo hợp đồng manifest. Phần code triển khai giữ tương thích Python 3.10/3.11, có test theo phạm vi sửa và đạt `ruff check .`. [Hợp đồng manifest](../../../configs/schemas/experiment_manifest.schema.yaml)

### Trạng thái thực hiện 22/11/2026

| Bước | Bằng chứng và phạm vi |
|---|---|
| 1. Mốc bàn giao | Đã kiểm hash 63/63 file mẫu X1. Manifest mẫu SHA-256 `ab8c3fce2789afd90c6147ac69aed64a0dd8f94e482f44691c6cc39430a88cf1`. N1 `20261117T201007Z_19ea4bcf` có báo cáo SHA-256 `ac436f09d9fbe1237a2c28419077f2aceff34b21d2bf06c2f87561799a627cfb`, H1 `NOT_TESTABLE`. Báo cáo M1 v3.3 có `scientific_certification: false`. PDF hiện hành SHA-256 `4f3e3075b4a34c376bdd474c1975338ac73e0f79fbf348bc1ec9ebe3061f4429`. Đã cập nhật nhãn Dev lịch sử. |
| 2. G0 v4 | Người dùng chọn **trạng thái tại T**. SESOI **0,05 RR/IQR** có điều kiện, lấy RR làm thước đo chính và theo dõi thêm Staleness Rate. Bản dự thảo bên dưới ghi cách kiểm các điều kiện trước khi khóa ngưỡng. |
| 3. X1 ngoại tuyến | `IMPLEMENTED / TESTED`. Runner, cache, sổ dự phòng và scorer chạy fixture. Run `fixture_20261122_offline` dùng đúng payload X1 trên bài Dev đầu tiên và phản hồi giả. Có kiểm sửa artifact cache, retry, span và ngân sách. |
| 4. X1 thật | `SAMPLE_VERIFIED / ANNOTATION_READY`. G và C gán nhãn độc lập, chủ dự án phân xử. Hai CSV đã tạo từ template trong `outputs/x1_reextraction_pilot/annotation_20261122_gc/`. Gemini metadata HTTP 200, số lượt sinh nội dung 0. Chờ hai bản nhãn thực, F1 và gold đã phân xử theo thứ tự bên dưới. |

## 1. Xác lập mốc bàn giao

- **Đầu vào** Handoff 22/11, `PROGRESS.md`, manifest X1, source lock, báo cáo N1 và báo cáo M1 hiện có.
- **Việc làm** Chốt danh sách artifact và làm rõ nhãn lịch sử trong `HANDOFF`, `PROGRESS` và các điểm vào dashboard. Ghi rõ v3.3 ở mức `EXECUTED (Dev)`, `H1 = NOT_TESTABLE`, M1 production `BLOCKED` và PDF hiện hành đã biên dịch. Ghi sai khác giữa phép đo Dev và quyết định chính thức để người đọc biết phạm vi từng kết quả.
- **Đầu ra** Mốc Git, run ID, hash, tình trạng và vai trò của từng bộ. Giữ bản đã bị thay thế để tái lập. Khi chuẩn bị W1 hoặc bàn giao M1, đối chiếu SHA-256 của ba nguồn khóa trên checkout sạch. Rà soát trước đó xác nhận hai Markdown local khớp khóa trong khi blob `HEAD` khác byte.
- **Nghiệm thu** Người nhận xác định được artifact nào là đầu vào X1, artifact nào là bằng chứng Dev và cổng nào còn chặn. Kiểm SHA-256 mẫu và dùng `python scripts/verify_w1.py` khi nghiệm thu nguồn W1.

[Handoff](../../HANDOFF_20261122_DATASET_REDESIGN.md) · [Tiến độ](../../PROGRESS.md) · [Hướng dẫn source lock](../../../data/manifests/README.md)

## 2. Chốt mục tiêu đo của v4 — G0 trong draft

- **Đầu vào** Protocol, giới hạn đã quan sát trên v3.3 và các phạm vi nguồn có thể tiếp cận.
- **Việc làm** Xác định hiệu ứng nhỏ nhất đáng quan tâm (SESOI) và mục tiêu MDE₈₀ trên cùng thang RR đã chuẩn hóa. MDE N1 `0,36–0,57` có đơn vị RR trên mỗi đơn vị phơi nhiễm SED⁺ cấp câu hỏi. Chốt ngữ nghĩa snapshot tích lũy *đã được đưa tin đến T* hoặc một biến thể *đúng tại T* với luật hiệu lực, thay thế và rút lại được duyệt. Ghi tiêu chí chuyển từ kho báo hiện có sang nguồn bổ sung hoặc benchmark.
- **Đầu ra** Brief thiết kế đã duyệt, với estimand, quần thể, đơn vị, SESOI/MDE, quy tắc rẽ nhánh và các mục còn cần amendment.
- **Điều kiện đi tiếp** Các quyết định trên mở bước thiết kế mô phỏng. Phát triển và kiểm fixture X1 có thể thực hiện trong phạm vi đăng ký X1 đã có.

[Thiết kế G0](../../EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v1.md) · [Cách tính MDE trong N1](../../../scripts/n1_h1.py)

### Thiết kế G0 sau trao đổi ngày 22/11

- **Trạng thái tại T.** V4 dùng `valid_at=T, known_at=T`. Chỉ xét bằng chứng, phiên bản fact được duyệt và mapping đã có thể dùng tại T. Fact trạng thái phải có hiệu lực tại T theo hợp đồng thời gian. Ví dụ, A từng là CEO, B nhậm chức tháng 4 và việc thay thế đã được công bố, thẩm định trước cutoff tháng 5. Đáp án của câu hỏi CEO hiện tại ở tháng 5 là B. A vẫn ở lịch sử FactVersion. Nếu tháng 6 mới có bằng chứng, snapshot tháng 5 giữ đúng thông tin có thể biết ở tháng 5. Quy tắc cho ngày hiệu lực thiếu hoặc mâu thuẫn, khóa chức vụ và quan hệ được thay thế còn cần đăng ký cho v4 trước khi ghi dữ liệu.
- **H1 và thang đo.** Đơn vị là câu hỏi × transition đủ support. Đại lượng chính là liên hệ có điều kiện giữa `RR_B` và median SED⁺ cấp câu hỏi, trên một IQR của phơi nhiễm, với hiệu ứng cố định câu hỏi và transition. Ước lượng IQR trên tập hiệu chuẩn Dev đã đăng ký trước rồi giữ cố định khi đánh giá. IQR bằng 0 làm thang đo chưa xác định. MDE₈₀ của N1 ở thang SED⁺ gốc cần IQR tương ứng để quy đổi trước khi so sánh.
- **SESOI và power.** Giữ **0,05 điểm RR trên một IQR** làm dự thảo khi baseline MRR **QA đa bước** dự kiến ≥ 0,60, mục tiêu là tác động rõ đến ứng dụng và quần thể khoảng vài trăm đến 1.000 câu. Ví dụ nếu các câu còn lại đứng yên, 10% câu tụt từ hạng 1 xuống hạng 2 làm RR trung bình giảm 0,05. Nếu 5% câu hạng 1 có RR từ 1 xuống 0, mức giảm cũng là 0,05. Rơi khỏi top-`k` chỉ có giá trị 0 trong ví dụ thứ hai nếu dùng RR@k hoặc hệ thống chấm lượt đó là không trả được đáp án hợp lệ. Xem xét 0,025–0,03 nếu ứng dụng có yêu cầu Top‑1 cao hoặc baseline MRR < 0,45 và mô phỏng cho thấy đủ power. Các trường hợp giữa hai dải chờ quyết định trước khi khóa. Khi chốt SESOI, mục tiêu là MDE₈₀ ≤ SESOI trên cùng thang đo.
- **Chẩn đoán Staleness Rate.** Trên câu hỏi trạng thái có đáp án cũ đã được chứng minh hết hiệu lực và đáp án hiện hành xác định được tại T, đếm tỷ lệ Top‑1 trả về một đáp án cũ. Báo tử số, mẫu số, độ phủ và Hits@1 song song với RR. Dùng cùng danh sách xếp hạng và quy tắc lọc đã đăng ký. Kiểm khả năng ứng viên cũ xuất hiện trong danh sách để diễn giải tỷ lệ thấp. Chỉ số này xác định dạng lỗi quan sát được, chưa đủ để quy nguyên nhân cho drift.
- **Cổng ra.** Chốt nguồn tham chiếu baseline MRR của QA đa bước, quy tắc chọn dải SESOI, ngữ nghĩa cho từng quan hệ trạng thái và các cổng mô phỏng trước khi khóa G0. Chỉ dùng chất lượng X1 và điều kiện cấu trúc/power đã đăng ký để xét phương án kho cũ, thêm nguồn hoặc chuyển benchmark. Các kết quả H1/RR khóa không dùng để thay những quy tắc này. [Bitemporal snapshot 4.17](../../data_pipeline_spec.md)

## 3. Hoàn thiện X1 bằng fixture

- **Đầu vào** Config X1, guideline gán nhãn, manifest mẫu 50 gold và 10 dev. Gemini `gemini-3.8-flash` và trần 10 USD đã được chọn.
- **Capture Dev** Tạo điểm vào riêng cho run X1. Kiểm hash mẫu khi nạp bài. Nhận output theo schema X1 có `evidence_text`, tìm lại span trong đúng văn bản đầu vào và gắn `SPAN_UNVERIFIED` khi không tìm được. Tái dùng primitive payload, hash và cache hiện có ở những phần tương thích. Giữ guard Gate A và frozen run của đường capture production.
- **Sổ ngân sách** Dự phòng chi phí trước từng request, gồm retry, vòng sửa prompt và lượt gọi lặp kiểm độ ổn định. Kịch bản 190 lượt trong config chưa tính đủ mọi vòng sửa dev. Nếu dùng đủ ba vòng dev, mỗi bài tối đa ba lượt, cộng gold và 10 lượt gọi lặp, tổng là 250 lượt. Ở mức dự phòng 0,041 USD/lượt, số đó là 10,25 USD. Chốt cách áp dụng số lượt và khoản dành cho gold trước capture. Xác minh cách ước lượng token và giá tại thời điểm chạy. Tách lỗi hạn mức nhà cung cấp khỏi trần X1. Khi đổi khóa, tiếp tục cùng sổ chi phí.
- **Scorer** Dùng so khớp một-một theo từng bài, cùng khóa canonical trên gold và prediction. Xử lý `partners_with` đối xứng, mention chung chung là false positive, và dùng fact khẳng định cho metric chính. Báo precision, recall, F1 micro, bootstrap theo bài, phân tổ theo nguồn và quan hệ. Chốt cách xử lý score khi mẫu số bằng 0 và mẫu số của tỷ lệ span trước khi chấm.
- **Đầu ra** Runner Dev chạy được với transport giả, bộ chấm offline, test và artifact thử trong run riêng. Khi vào giai đoạn capture thật, lưu manifest, fingerprint cấu hình/prompt, cache, usage và sổ dự phòng trong `outputs/x1_reextraction_pilot/<run_id>/`.
- **Nghiệm thu** Fixture kiểm JSON sai, body sai hash, span lệch, gold rỗng, quan hệ đảo chiều, claim lặp, replay và retry. Ca ngân sách phải chứng minh request tiếp theo bị chặn trước transport khi khoản dự phòng làm vượt 10 USD. Lượt gọi lặp có chủ đích phải là request riêng và được tính vào cùng sổ. Kiểm lại môi trường Python trước khi chạy `python -m pytest -q tests/test_x1_pilot.py tests/kg_pipeline/test_gemini_capture.py` và các test X1 bổ sung. Lần chạy trước dừng khi import DLL PyArrow.

[Đăng ký và ngân sách X1](../../../configs/x1_reextraction_pilot_v34.yaml) · [Gemini helper](../../../src/kg_pipeline/gemini_capture.py) · [Cache hiện có](../../../src/kg_pipeline/llm_cache.py) · [Chuẩn hóa mention](../../../src/kg_pipeline/entity_map_v2.py)

## 4. Hoàn tất pilot X1 — G6a trong draft

1. **Chốt đầu vào.** Xác nhận O3 với hai người gán độc lập và một người phân xử. Xác minh `GEMINI_API_KEY` có quyền dùng đúng model. Giữ ID và hash của mẫu hiện có. Nếu bổ sung chỉ số fact ngoài ontology hoặc kết nối tới thực thể cũ, đăng ký phần bổ sung trước khi khóa hướng dẫn gán nhãn. Chỉ số kết nối theo thời gian còn cần giải quyết 40 bài VnExpress gold thiếu `published_at` trong manifest mẫu.
2. **Gán và khóa gold.** Hai người gán độc lập với đầu ra mô hình. Nếu F1 giữa hai người dưới 0,70, dừng để rà guideline. Giữ nhãn gốc, bản đã phân xử và SHA-256 của bản dùng chấm.
3. **Thử prompt trên dev.** Dùng đúng 10 bài dev, tối đa hai lần sửa prompt theo đăng ký. Kiểm JSON, mention và câu bằng chứng. Khóa prompt trước lượt capture gold.
4. **Capture và chấm gold.** Chạy theo luật retry và ngân sách đã kiểm. Áp dụng đồng thời precision ≥ 0,85, cận dưới CI95 ≥ 0,75, recall ≥ 0,60, ≥ 2,5 fact đúng/bài, ≤ 2/50 bài lỗi cuối và ≥ 95% câu bằng chứng khớp nguyên văn.
5. **Báo và dừng.** Xuất báo cáo GO/NO-GO, số liệu từng nguồn, lỗi và chi phí. Nếu NO-GO và muốn thay prompt hoặc model, đăng ký lại với gold mới theo quy tắc X1. Đổi khóa được báo riêng khi nhà cung cấp hết hạn mức. Chạm trần X1 cần quyết định ngân sách mới trước khi tiếp tục.

[Guideline gold](../../x1_gold_annotation_guideline_v1.md) · [Đăng ký X1](../../../configs/x1_reextraction_pilot_v34.yaml)

Hai người gán dùng riêng `labels_G.csv` và `labels_C.csv`, đọc cùng 50 file trong thư mục `gold/` của mẫu đã khóa và làm việc độc lập. Ghi `true` hoặc `false` cho từng cờ trên dòng có fact, hoặc ghi một dòng `NO_FACT` cho bài không có fact. Khi cả hai nộp, dùng lệnh `python scripts/x1_run_pilot.py agreement <labels_G.csv> <labels_C.csv>`. Cần F1 ≥ 0,70 để đi đến phân xử. Chỉ số kết nối theo thời gian vẫn thiếu ngày đăng cho 40 bài gold VnExpress và không cản trở việc gán fact từ nội dung bài.

## 5. Mô phỏng khả thi và quyết định đầu tư — G1 trong draft

- **Đầu vào** Kết quả X1, SESOI/MDE đã duyệt và các dải tham số đồ thị. Nếu thay backend huấn luyện để tăng tốc, kiểm tương đương trên fixture và mốc Dev trước khi dùng cho thiết kế.
- **Việc làm** Tách tỷ lệ đầu cạnh cũ khỏi tỷ lệ fact có ít nhất một đầu cũ. Dùng tỷ lệ theo fact để dự báo sản lượng, rồi kiểm có bao nhiêu anchor lõi khác nhau thực sự đổi theo transition. Xây đồ thị tổng hợp với phân bố bậc đuôi dài. Chạy đối chứng thêm cạnh hợp lệ và mô phỏng sức mạnh TWFE/WCB ở các kịch bản về số transition và số câu hỏi. Đăng ký trước cách sinh RR mô phỏng trong miền hợp lệ và cách xử lý khi phơi nhiễm không có biến thiên. Dùng dữ liệu giả cho thiết kế power.
- **Đầu ra** Báo cáo độ nhạy và dương giả theo bậc, vùng khả thi và tiêu chí cấu trúc theo transition, gồm bậc lõi `k*`, số anchor lõi `N_core`, số anchor đổi `M`, kích thước snapshot đầu, số transition và số câu hỏi.
- **Cổng quyết định** Nếu kho hiện có đáp ứng vùng khả thi, trình phương án trích xuất lại. Nếu chỉ đạt khi thêm nguồn, trình đánh giá nguồn mới. Nếu nhánh tin tức vẫn ngoài vùng khả thi, trình benchmark dày với ngữ nghĩa thời gian đăng ký riêng. Kết quả GO của X1 và kết quả mô phỏng cùng là căn cứ đầu tư.

[Mô phỏng và cổng đầu tư](../../EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v1.md) · [Báo cáo cấu trúc hiện có](../../../scripts/report_graph_sufficiency.py)

## 6. Khóa nguồn, ontology và luật thời gian — G2/G3 và G6b khi cần

- **Đầu vào** Phương án đầu tư được duyệt, danh mục nguồn và kho raw sẵn có.
- **Việc làm** Phiên bản hóa source registry, phạm vi corpus, chính sách lọc, parser, ontology, LogicalFactID, rules adjudication và cutoff. Registry nguồn báo thuộc `config/sources.yaml` và manifest đầu vào. Khóa byte tài liệu W1 thuộc `data/manifests/sources.lock.json`. Chốt cách căn cứ thời gian được dùng cho batch mới và cách xử lý bài sửa sau xuất bản. Wayback và ngày JSON-LD có múi giờ là cơ sở đã ghi cho các candidate S1 hiện có. Giữ timestamp crawl trên trục thu thập.
- **Đầu ra** Baseline được duyệt, có versions, hash và phạm vi. Nếu đổi nguồn hoặc ontology so với pilot, lập brief G6b với gold mới cho phần thay đổi. Xác minh độ phủ kho có sẵn trước khi đề nghị thu thập bổ sung.
- **Điều kiện đi tiếp** Xử lý toàn kho và mọi thay đổi khoa học chỉ bắt đầu sau phê duyệt tương ứng. Nếu ngữ nghĩa hiệu lực, thay thế hoặc căn cứ thời gian giữa các nguồn thẩm quyền mâu thuẫn, ghi lại và dừng ở quyết định đó.

[Registry](../../../config/sources.yaml) · [Ontology](../../../config/ontology.yaml) · [Decision log](../../../decisions/decision_log.jsonl)

## 7. Dựng bộ ứng viên M1 — Stage 4.4 đến 4.18

Đặc tả vận hành quyết định thứ tự. Các hàng dưới đây nhóm các bước có cùng sản phẩm để review. Mỗi stage thật vẫn có báo cáo và điểm dừng riêng.

| Stage | Việc thực hiện | Artifact và điều kiện nghiệm thu |
|---|---|---|
| **4.4–4.7** | Dùng raw HTML đã được xác minh. Kiểm hash, lineage, sửa parser và lọc theo nguồn. Chuẩn bị hồ sơ pilot và contract ontology theo đặc tả. | `raw_hash_manifest`, cụm trùng, quyết định lọc, hồ sơ ontology/pilot và smoke test. Có ca kiểm thân bài bị lẫn teaser và nguồn bị thiếu độ phủ. |
| **4.8–4.10** | Ánh xạ thực thể theo phiên bản. Trích claim và exact evidence span. Chuẩn hóa thời gian bằng chứng, hiệu lực và thu thập thành ba trục. | Mapping có `mapping_available_at`, span khớp đúng phiên bản văn bản và trường thời gian có căn cứ. Fixture bao phủ alias xuất hiện muộn, ngày thiếu hoặc có sai offset và bài sửa sau xuất bản. |
| **4.11–4.12** | Phân xử theo cutoff, giữ conflict pending và ghi các phiên bản fact theo thứ tự. | Accepted claims, conflict ledger và FactVersion append-only. Kiểm exact span, chuỗi supersession, rút lại và quy tắc `accepted_into_kg_at` theo hợp đồng được duyệt. |
| **4.13** | Chấm chất lượng M1 trên phạm vi pilot theo đặc tả. | Báo cáo gate có bằng chứng entity linking, thời gian, span, copy/conflict và snapshot nhỏ. GO của X1 được đính kèm theo phạm vi trích xuất. |
| **4.14** | Sau PASS 4.13 và phê duyệt, chạy chính sách đã khóa trên corpus đã chọn. | Run mới có manifest pipeline, artifact và loại trừ có nguyên nhân. |
| **4.15–4.17** | Dựng sự kiện, kiểm khả thi QA/anchor, chọn cutoff cân bằng sự kiện và dựng snapshot theo ba trục thời gian. | `kg_events`, `snapshot_boundaries`, snapshot và hash. Giữ khung 8–12 snapshot, mục tiêu 10 theo protocol. Kiểm không cắt nhóm đồng timestamp theo rule đã duyệt, no-future-evidence, no-future-mapping và deterministic rebuild. |
| **4.18** | Từ Parquet canonical, materialize Neo4j, đọc lại và so tập node/edge theo snapshot. | Parity report gắn với đúng hash. Gate A/G1/G2 và hồ sơ 4.18 có bằng chứng của chính run bàn giao. |

Hai đầu ra cần phân biệt. **Chứng nhận M1** dùng schema, evidence, temporal integrity và actual parity. **G12 của draft** dùng thống kê cấu trúc đã duyệt để quyết định có huấn luyện KGE trên bộ này. G12 đo bậc trước transition, số anchor lõi, số anchor có cạnh mới, số anchor theo bucket và độ liên thông. Dùng Parquet canonical và kết quả thật của run mới cho cả hai phạm vi.

**Điểm chặn hiện tại** Audit M1 ghi 9/17 bảng lệch hợp đồng trong phạm vi đã rà. Gate code còn trạng thái `FINAL_CERTIFICATION_INCOMPLETE`. Kế hoạch thực thi phải hòa giải schema và xác minh đường chứng nhận bằng artifact-backed checks. `verify_g1.py --ci --code-checks` xác nhận code conformance trong phạm vi fixture.

[Stage 4.4–4.18](../../data_pipeline_spec.md) · [Hồ sơ bàn giao](../../M1_HANDOFF_REQUIREMENTS.md) · [Gate hiện tại](../../../src/kg_pipeline/gates.py)

## 8. Hòa giải M2 rồi huấn luyện và hiệu chuẩn — G13–G16 trong draft

- **Đầu vào** M1 bàn giao được chứng nhận, G12 đạt theo profile đã duyệt, cấu hình KGE và phép đo đăng ký.
- **Việc làm** Đối chiếu affine cosine và chẩn đoán D-DIAG đã ghi với centered cosine và chẩn đoán cross-fit của S5/N1 Dev. Chốt phép chiếu, đại lượng sai số trực giao, residual, độ chênh fit/holdout và null ghép cặp trước khi phân loại drift. Dùng TransE-L2 và seed `13/37/101`. Kiểm anchor theo bậc trước transition, Leave-Target-Out, fallback bucket và dữ liệu thiếu. Chạy đối chứng âm cùng snapshot và đối chứng dương trên phạm vi đã đăng ký. Coi đối chứng thêm cạnh trong draft là thay đổi cần chốt.
- **Đầu ra** Checkpoint/manifest, chẩn đoán alignment, null, drift, đối chứng và báo cáo hiệu chuẩn. Giữ dấu và phạm vi SED⁺ theo protocol hiện hành.
- **Nghiệm thu** Fixture có dịch tâm phải tái hiện khác biệt affine/centered. Có test sai số alignment vượt ngưỡng đã duyệt và quy tắc null không đủ support. Kiểm chứng chỉ và báo cáo của run mới khi kết luận. Nếu phép đo thiếu độ nhạy theo rule, báo `H1 NOT_TESTABLE` và kết quả mô tả.

[Decision log](../../../decisions/decision_log.jsonl) · [Code cross-fit Dev](../../../src/drift/crossfit.py) · [Adapter bàn giao M2](../../../src/kge/adapter.py) · [Config S5 Dev](../../../configs/s5_drift_v33.yaml)

## 9. Chuẩn bị QA, phân tích Dev và đánh giá đã khóa — G17–G19, W7/W8

- **Đầu vào** Snapshot, mapping và artifact drift được kiểm cho đúng run. Mục tiêu power và quần thể được duyệt.
- **Việc làm** Dựng recurring multi-hop QA, kiểm shortcut, test quần thể theo cutoff và support đầy đủ. Giữ Seen-at-T1 làm H2 primary và open-world theo phạm vi secondary của protocol. H3a là phần hỗ trợ, dùng exact-B fallback nếu không có path. Tái dùng `n1_panel.py` và phần tổng hợp support/tiêu thụ pseudo-drift thực nghiệm từ `n1_h1.py` ở phần tương thích. H1 có đơn vị quan sát query × transition, hiệu ứng cố định query và transition, suy luận WCB theo protocol. Đưa quy trình Dev qua dry-run với cùng runner và schema artifact định dùng ở W8.
- **Đầu ra** Panel, QA audit và phân bố theo transition, báo cáo Dev, datasheet, manifest freeze và sau đó là kết quả W8.
- **Nghiệm thu** Fixture kiểm support thiếu, answer OOV đúng phạm vi, path fallback và pseudo-drift lấy từ lần huấn luyện cùng snapshot. Cập nhật artifact lineage và chạy kiểm W7 trong phạm vi được duyệt. W8 bắt đầu sau freeze W7 và phê duyệt run đã khóa. Báo kết quả theo phạm vi Dev hoặc locked tương ứng.

[Protocol H1/H2/H3a](../../../configs/protocol_v1.yaml) · [Panel N1](../../../src/evaluation/n1_panel.py) · [Thống kê N1](../../../scripts/n1_h1.py) · [W7/W8](../../gates_and_freeze.md)

## Các quyết định cần chuẩn bị trước khi mở bước tương ứng

| Cần chốt | Trước bước |
|---|---|
| O3, quyền Gemini, cách áp dụng giới hạn lượt gọi và phần ngân sách dành cho gold | Gán nhãn hoặc capture X1 |
| Đo fact ngoài ontology và tỷ lệ kết nối thực thể cũ nếu muốn đưa vào X1 | Khóa hướng dẫn gán nhãn và mẫu số chẩn đoán |
| SESOI, thang MDE, chỉ tiêu cấu trúc và kiểu đồ thị | Mô phỏng và cổng đầu tư |
| Nguồn, ontology, contract schema, thời gian và xử lý quan hệ trạng thái | Phát hành baseline và dựng ứng viên M1 |
| Affine/centered, chẩn đoán G3, định danh null và PC thêm cạnh | M2 chính thức |
| Quần thể/panel, kiểm power, manifest freeze và quyền truy cập | W7/W8 |

**Bước nên mở đầu** Chuẩn bị runner và scorer X1 ngoại tuyến với một kiểm thử trần ngân sách. Trình kết quả fixture trước phần capture tính phí. Các đánh giá ở giai đoạn sau dựa trên artifact và quyết định của bước trước.
