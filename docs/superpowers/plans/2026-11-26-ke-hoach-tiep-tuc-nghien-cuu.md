# Kế hoạch tiếp tục nghiên cứu KG tiến hóa · 26/11/2026

**Mục tiêu** là xác định liệu độ trôi biểu diễn vượt nhiễu huấn luyện có liên hệ với chất lượng trả lời câu hỏi đa bước hay không. Trước khi đầu tư trích xuất diện rộng, nhóm cần ước lượng lực kiểm định H1 và hoàn thiện hợp đồng M1. Pilot X1 cung cấp thêm căn cứ để chọn cách trích xuất.

Bản kế hoạch sử dụng nhánh `codex/x1-data-pilot`, HEAD `239b794` và các thay đổi đang có trong thư mục làm việc. Phân công và lịch theo phiên bên dưới là đề xuất. Quyết định về quần thể, thời gian, ngưỡng và phép đo thuộc protocol, nguồn đã khóa và các sửa đổi đã được phê duyệt. [Protocol](../../../configs/protocol_v1.yaml) · [Nhật ký quyết định](../../../decisions/decision_log.jsonl)

## 1. Hiện trạng và ý nghĩa đối với nghiên cứu

| Phạm vi | Bằng chứng đến 26/11 | Hệ quả |
|---|---|---|
| Ontology 2.0 | Đã khóa lõi 11 quan hệ. Arm 1 lượt 2 đạt 4/4 tiêu chí. Trong 60 nhóm lấy mẫu có 84 mệnh đề đủ điều kiện từ 30 nhóm. Độ phủ có trọng số 88,00%, KTC 95% 80,65–94,25%, tăng 25,96 điểm phần trăm so với v1.1. Arm 2 có ba nhánh mục tiêu đều dưới ngưỡng. | Có căn cứ dùng lõi v2.0. Chất lượng bộ trích xuất tự động trên v2.0 vẫn cần được chấm riêng. [Sửa đổi Ontology 2.0](../../../amendments/AMEND-2026-003.yaml) · [Kết quả Arm 1](../../../outputs/v4_confirmation_arm1_r2/arm1_r2_seed20261129_8d5778a0/reports/coverage_paired_ont11_vs_v2cand3_v1.json) |
| Replay thời gian | `EXECUTED / VERIFIED` trong phạm vi kỹ thuật dev. Từ 97 FactVersion và 136 ánh xạ, ba cutoff cho 20, 46 và 66 cạnh. Báo cáo ghi nhận hai lượt dựng trùng hash, 0 vi phạm INV-01/02. Ở cutoff cuối, 15/15 tổ chức được kiểm tra thiếu bằng chứng ngày bắt đầu nhiệm kỳ. | Quy tắc trả về `UNKNOWN` hoạt động trên mẫu. Khả năng trả lời câu hỏi “ai đương nhiệm tại thời điểm T?” phụ thuộc bằng chứng hiệu lực thực sự. [Replay dev](../../../outputs/v4_stage7_dev_replay/20261125_v2_0_d1/stage7_dev_replay_report.md) |
| X1 theo Ontology 1.1 | Gold 50 bài đã khóa. Dev v3 có 10/10 JSON hợp lệ và 31/31 span khớp. Manifest ghi `formal_freeze=false`, `gold_requests=0`. Runner hiện dừng vì hash ontology. Thử dùng bản lưu v1.1 trong bộ nhớ đã xác minh đủ 63/63 tệp. | Có thể gỡ lỗi bằng thay đổi đường dẫn hẹp. Độ chính xác và độ bao phủ của máy trên Gold vẫn là hai số chưa biết. [Runner](../../../scripts/x1_run_pilot.py) · [Manifest X1](../../../outputs/x1_reextraction_pilot/live_20261118T054022Z_c4f94cf0/experiment_manifest.json) |
| M1 production | `audit_machine_contract` báo 9/17 bảng có sai khác tên trường hoặc thiếu schema PyArrow, 17/17 thiếu khai báo vật lý. Gói thiết kế ứng viên có 25 bảng, 8/8 tệp liệt kê khớp hash, trạng thái `NOT_APPROVED_NOT_APPLIED`. Gate A, G1/G2 và bàn giao M2 vẫn `BLOCKED`. | Dùng gói ứng viên để rà soát từng trường và đối chiếu với Ontology 2.0. Việc thông qua còn phụ thuộc ý nghĩa dữ liệu, khả năng đọc ngược và bằng chứng trên run thật. [Gói thiết kế](../../audit/m1_acceptance_design_v2/manifest.json) · [Điều kiện bàn giao](../../M1_HANDOFF_REQUIREMENTS.md) |
| M2/M4 trên v3.3 | `EXECUTED` trên dev. Trong phân tích N1 ở 400 epoch, 404 quan sát hữu ích thuộc 127 câu và 7 cụm chuyển tiếp. MDE₈₀ mô tả là 0,36 điểm RR trên một đơn vị phơi nhiễm của mô hình chính. Đối chứng dương thiếu ổn định qua 300/400/500 epoch. H1 được phân loại `NOT_TESTABLE`. | Cần xử lý riêng độ nhạy của thước đo và lực kiểm định của panel. Thêm câu vào cùng bảy cụm chỉ xử lý được một phần bài toán. [Báo cáo N1](../../../outputs/n1_h1_v33/20261117T201007Z_19ea4bcf/h1/n1_h1_report.json) |

Về khả năng tái lập, Ruff và W1 strict đã đạt trong thư mục làm việc. Bốn test G1 đạt `CODE_CONFORMANCE_PASS`. Hai tài liệu nguồn ở bản Git HEAD lệch hash đã khóa. Toàn bộ suite ngày 25/11 ghi 855 đạt, 10 bỏ qua, 1 lỗi. Lỗi thiếu manifest M2 cũ đã được tái lập riêng. [Nhật ký tiến độ và ST-01…05](../../PROGRESS.md)

Ngày 26/11, chạy lại bảy tệp test về X1, hợp đồng M1 và snapshot cho kết quả **98/98 đạt** với thư mục tạm ngắn, riêng cho lượt chạy. Lần thử dùng thư mục tạm dài của sandbox Windows phát sinh lỗi tạo tệp và thư mục. X1 vẫn cần test qua CLI với đúng đường dẫn ontology, còn M1 cần kiểm schema production trực tiếp.

## 2. Các gói việc có thể bắt đầu ngay

### A. Khôi phục baseline và X1 (kỹ sư M1/X1)

- [ ] **X1-01, ưu tiên đầu tiên.** Tái lập bằng `python scripts/x1_run_pilot.py verify-sample`. Trong `scripts/x1_run_pilot.py`, cho riêng X1 đọc `config/ontology_v1_1.yaml` theo SHA-256 đã đăng ký. Kiểm tra `scripts/x1_dev.py` và bước loại trùng X1 trong `scripts/v4_build_story_groups.py`, vì cả hai dùng chung hàm xác minh. Kiểm thử cả trường hợp ontology mặc định là 2.0 và trường hợp hash của bản lưu bị sai. Runner phải dừng ở trường hợp sai hash. **Hoàn thành khi** CLI với bản lưu đúng báo 63 tệp, 50 Gold, 10 dev. [Bản ontology lưu trữ](../../../config/ontology_v1_1.yaml)
- [ ] **ST-02/03.** Lưu đúng phiên bản runner, scorer, test và `AMEND-2026-002` vào Git. Đối chiếu hash hai tài liệu nguồn ở cả thư mục làm việc lẫn nội dung Git đã ghi. Chạy W1 strict trên bản có thể bàn giao. **Hoàn thành khi** người khác lấy đúng commit có thể tái lập khóa nguồn và khóa X1. [Sửa đổi X1](../../../amendments/AMEND-2026-002.yaml) · [Khóa nguồn](../../../data/manifests/sources.lock.json)
- [ ] **ST-01.** Trình PI trường hợp bản cũ có thể xuất hiện lại sau khi bản thay thế hết hiệu lực. Đối chiếu thứ tự xử lý supersession và `valid_to` giữa đặc tả, mã dựng snapshot và bộ kiểm độc lập. Ghi quyết định ngữ nghĩa, lưu đặc tả và hai bộ test tương ứng. **Hoàn thành khi** ví dụ chuỗi nhiều phiên bản cho cùng kết quả trong cả hai đường thực thi. [Đặc tả M1](../../data_pipeline_spec.md)
- [ ] **ST-04/05.** Truy manifest gốc của run `20261014T034042Z_65c464ba` và xác minh hash đăng ký. Nếu thiếu bản gốc, tách kiểm thử logic trên fixture khỏi kiểm tích hợp cần artifact, tiếp tục ghi rõ tình trạng run lịch sử. Quyết định cách bỏ qua `.serena/` là việc vệ sinh kho có thể xếp sau. **Hoàn thành khi** báo cáo phân biệt lỗi phần mềm, test bị bỏ qua và artifact chưa phục hồi. [Test đang lỗi](../../../tests/test_m2_measurement_v2.py)

### B. Chuẩn bị và chấm X1 Gold (nhóm trích xuất và người kiểm định độc lập)

- [ ] Hoàn thành A/X1-01 và ST-02/03. Khóa hash prompt v3, model/version theo amendment, ontology 1.1, Gold và tập bài. Đối chiếu ngân sách còn lại với sổ lần gọi, tính cả retry và 10 lượt lặp chẩn đoán trong trần 10 USD đã đăng ký.
- [ ] Hoàn thiện đường chạy Gold trước khi gửi bài thật. CLI X1 hiện có `verify-sample`, `fixture-dev`, `agreement`. Tái dùng capture và scorer hiện có. Trên fixture, kiểm khóa sai, thao tác dừng/tiếp tục giữa chừng, cache hỏng, trần ngân sách, đủ dòng cho bài lỗi và khả năng chấm lại từ cache mà không phát sinh lần gọi. Bàn giao manifest khóa, nhật ký chi phí và báo cáo fixture tái lập. [Capture](../../../src/kg_pipeline/x1_capture.py) · [Scorer](../../../src/kg_pipeline/x1_scoring.py)
- [ ] Trong phạm vi pilot đã đăng ký, thực hiện một lượt đánh giá chính trên 50 bài. Báo từng nguồn, baseline cùng quy tắc, CI bootstrap theo bài và chẩn đoán lặp riêng. **GO đòi hỏi đồng thời** precision ≥ 0,85, cận dưới CI của precision ≥ 0,75, recall ≥ 0,60, ≥ 2,5 fact khẳng định đúng/bài, ≤ 2 bài lỗi cuối cùng, ≥ 95% span xác minh được. Nếu NO-GO, ghi nguyên kết quả. Muốn sửa prompt/model thì đăng ký mới và dùng Gold mới. Kết luận của lượt này áp dụng cho X1 trên v1.1. [Đăng ký và quy tắc chấm](../../../configs/x1_reextraction_pilot_v34.yaml)

### C. Gỡ hợp đồng M1 (M1 và người phụ trách bộ đọc M2)

- [ ] Lập ma trận từ schema hiện hành, gói ứng viên, PyArrow, dataclass, writer và reader. Năm bảng thiếu schema PyArrow là `source_registry`, `raw_source_versions`, `corpus_filtered`, `entity_mentions`, `claims`. Bốn bảng còn lệch trường là `document_clusters`, `entity_mapping_versions`, `adjudication_decisions`, `fact_versions`. Kiểm kiểu và khả năng nhận `null` trên cả 17 bảng. Bao gồm bảy trường Ontology 2.0 trong phần so sánh. [Audit trường](../../audit/m1_c3_contract_time.md) · [Thiết kế hợp đồng ứng viên](../../audit/m1_acceptance_design_v2/contract.md)
- [ ] Trình PI các lựa chọn về bảng công khai và bảng phụ, khóa chính/ngoại, ánh xạ ID, căn cứ xác lập `evidence_observed_at`, nơi ghi nhận `accepted_into_kg_at` và cách biểu diễn thiếu thời gian hiệu lực. Với mỗi trường thời gian, nêu nguồn bằng chứng, trường hợp chấp nhận và lý do quarantine. [Gói quyết định C3](../../audit/m1_c3_decision_package.md)
- [ ] Sau duyệt, cập nhật schema, serializer, bộ ghi/đọc và adapter M2 trong cùng đợt thay đổi. Kiểm round-trip bản ghi cũ/mới, offset và hash bằng chứng, nhiều phiên bản của cùng fact, ánh xạ thực thể đến muộn, và lỗi phải quarantine. **Hoàn thành phần kỹ thuật khi** audit hợp đồng và kiểm thử handoff đạt. Việc chứng nhận Gate A và G1/G2 cần run riêng ở bước E.

### D. Đo tính khả thi trước khi mở rộng (M4, PI và M1)

- [ ] **Chốt câu hỏi về lực kiểm định.** PI xác định mức thay đổi RR nhỏ nhất có ý nghĩa nghiên cứu (SESOI), đơn vị phơi nhiễm, mục tiêu power và quy tắc dừng trước khi xem kết quả mô phỏng. Nếu dùng một khoảng tứ phân vị drift, quy đổi cả SESOI và MDE về cùng đơn vị. MDE lịch sử của N1 được báo trên một đơn vị phơi nhiễm. [Định nghĩa H1](../../../configs/protocol_v1.yaml) · [Các quyết định còn mở](../../EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v4.md)
- [ ] **Mô phỏng trên dev.** So sánh các thiết kế 8, 10, 12 snapshot với số chuyển tiếp *thực sự có thông tin*, số câu lặp lại, tỷ lệ đủ thực thể hỗ trợ và OOV khác nhau. Giữ cấu trúc câu × chuyển tiếp và phụ thuộc trong cụm. Báo tỷ lệ sai dương dưới hiệu ứng bằng 0, power tại SESOI, MDE₈₀ và độ nhạy khi bỏ từng chuyển tiếp. Ghi điều kiện mô phỏng, seed, số lần lặp và sai số Monte Carlo để người khác chạy lại.
- [ ] **Kiểm bằng chứng trên khung dev hiện có.** Đếm theo nguồn × cửa sổ số thực thể xuất hiện lặp lại, số ánh xạ có sẵn trước cutoff, số đường hai/ba bước có bằng chứng và số quan hệ có mốc bắt đầu/kết thúc tường minh. Tách bài công bố khỏi sự kiện đã có hiệu lực. Với đề xuất bổ sung nguồn, khảo sát phạm vi công khai và ngôn ngữ trước khi đề nghị sửa source lock.
- [ ] **Quyết định đầu tư.** Kết hợp khả năng tách tín hiệu khỏi nhiễu, độ sẵn có của bằng chứng thời gian và power dự kiến. Chỉ tiến tới tập Gold v2.0 mới khi câu hỏi, cách rút mẫu, cỡ mẫu, độ chính xác mong muốn và nguồn đã được duyệt. Mức 120–150 nhóm trong lộ trình là phương án tính nguồn lực. Nếu thiết kế khả thi vẫn thiếu lực, ưu tiên công bố bộ dữ liệu, benchmark và giới hạn đo lường. Chỉ dùng bộ dữ liệu công khai dày hơn làm đối chứng theo điều kiện đã đăng ký trước, với miền và đại lượng cần ước lượng được báo riêng.

## 3. Các mốc sau quyết định đầu tư

| Mốc | Việc và đầu ra | Điều kiện đi tiếp |
|---|---|---|
| **E · M1 trên dữ liệu thật** | Đăng ký mẫu đánh giá v2.0 độc lập theo nhóm câu chuyện, loại trùng với dev và X1, có hai người gán nhãn và phân xử. Khóa nguồn, tiêu chí chất lượng và phiên bản thành phần. Dựng FactVersion append-only, mapping as-of và snapshot Parquet theo cutoff đã đăng ký. | Gate A khóa đúng run/input trước các stage phụ thuộc. G1/G2 kiểm trên artifact thật, truy được fact đến đúng span, không có evidence/mapping tương lai, hai lượt dựng cùng đầu vào trùng hash. Stage 4.18 đối soát tập node **và** tập cạnh với Neo4j. Có gói bàn giao snapshot, mapping và manifest cho M2. [Checklist M1 → M2](../../M1_HANDOFF_REQUIREMENTS.md) |
| **F · M2, kiểm độ nhạy** | Chạy TransE-L2 với seed 13, 37, 101 trên cùng snapshot chuẩn. Trước khi đo, đối chiếu phạm vi áp dụng cosine affine/centered và ngưỡng trực giao giữa quyết định đã ghi, config và mã đang chạy. Khóa anchor bền vững, tách fit/holdout, căn chỉnh Procrustes và ước lượng null sáu cặp cùng snapshot theo bucket với leave-target-out. Xuất drift thô, excess có dấu và SED⁺ cùng chẩn đoán. | G3 đạt theo đăng ký. Kiểm nhiễu bằng pseudo-drift và kiểm độ nhạy bằng đối chứng dương. Nếu căn chỉnh suy biến hoặc phép đo thiếu độ nhạy, ghi phạm vi chưa đo được và dừng suy luận phụ thuộc vào phép đo đó. [Quy tắc M2 và các điểm cần đối chiếu](../../EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v4.md) |
| **G · M4 và đóng băng** | Khóa panel câu lặp lại và universe ứng viên. H1 dùng recurring, non-OOV, complete support. H2 dùng Seen-at-T1 cho phân tích chính và báo open-world riêng. Arm C dùng exact-B khi không có đường đi. Chuẩn bị TWFE theo câu và chuyển tiếp, wild cluster bootstrap theo chuyển tiếp và falsification. | G4 đạt về panel và power, xử lý G5 cho mô-đun hỗ trợ. G6/W7 yêu cầu cấu hình, seed, manifest và dry-run hợp lệ. Chỉ sau khi khóa thiết kế và có yêu cầu thực thi mới mở W8 một lần. Diễn giải H1 là liên hệ quan sát. [Quy trình gate/freeze](../../gates_and_freeze.md) |

Mỗi stage thật tạo run mới, ghi commit, dirty state, hash cấu hình, hash đầu vào/đầu ra và seed theo manifest. Sau từng stage phải xác minh độc lập, lập Stage Report rồi dừng ở mốc đó. Stage 4.3 với 108 block đã khóa. Việc lựa chọn corpus, cutoff, anchor và bucket phải mù với SED⁺, RR/MRR và hệ số H1. [Quy tắc vận hành](../../../AGENTS.md)

## 4. Bảng giao việc từ 27/11 đến 03/12/2026

Lịch đề xuất gồm năm ngày làm việc, giả định có một đầu mối cho mỗi module và PI (chủ nhiệm nghiên cứu) có thể duyệt ngày 01/12. M3 hỗ trợ làm bản vá X1 trong lúc M1 tập trung hợp đồng dữ liệu. M1 nghiệm thu X1 và M4 điều phối kiểm tra khả năng tái lập. [Phân công gốc](../../../sources/Research_Execution_Plan_v1.0.md) · [Các điểm bàn giao liên module](../../team_handoff.md)

### 4.1. Giao ngay ngày 27/11

| Phiếu | Người làm → người nhận | Thao tác và đầu ra phải giao | Cách người nhận nghiệm thu |
|---|---|---|---|
| **01 · X1-01** | M3 hỗ trợ trích xuất → M1 | Tái lập lỗi khóa, thêm test hồi quy, sửa tham chiếu trong runner sang bản lưu v1.1 có đúng hash. Giao bản vá, kết quả CLI và test cho cả trường hợp hash đúng lẫn sai. | M1 chạy CLI với đúng dữ liệu mẫu từ commit bàn giao. Kết quả phải là **63 tệp, 50 Gold, 10 dev**. Thay một byte trong bản sao fixture phải khiến bộ xác minh từ chối. [Runner](../../../scripts/x1_run_pilot.py) · [Test X1](../../../tests/test_x1_execution.py) |
| **02 · Hợp đồng và thời gian M1** | M1 → M2 rà bộ đọc, PI duyệt ngữ nghĩa | Giao ma trận 17 bảng, đánh dấu 9 bảng lệch trường và các khai báo vật lý còn thiếu. Mỗi dòng gồm trường chuẩn, trường đang ghi/đọc, kiểu, khả năng nhận null, nguồn bằng chứng và xử lý khi thiếu. Làm mẫu từ `fact_versions.accepted_into_kg_at`. Kèm ví dụ ST-01 có phiên bản thay thế đã hết hiệu lực. | M2 lần theo một bản ghi từ writer đến snapshot và bộ đọc KGE. PI xác định được sự kiện nào xác lập thời điểm chấp nhận fact và phiên bản nào được chiếu ở cutoff trong ví dụ ST-01. [Ma trận ứng viên](../../audit/m1_acceptance_design_v2/contract_field_matrix_v2.yaml) · [Bộ đọc M2](../../../src/kge/adapter.py) |
| **03 · Nguồn khóa và manifest cũ** | M2 → M4 kiểm tái lập, M1 nhận kết quả | So byte của hai tài liệu nguồn với lock tại thư mục làm việc và tại commit bàn giao (ST-03). Truy manifest gốc của run M2 theo đường dẫn và hash đăng ký (ST-04). M1 ghép amendment X1 cùng đúng phiên bản runner/test (ST-02). | M4 tái lập W1 strict từ commit bàn giao. Với ST-04, giao manifest khớp hoặc biên bản ghi artifact còn thiếu, nơi đã tìm và phạm vi bị ảnh hưởng. Báo riêng hai kết quả để M1/M4 tiếp tục các việc độc lập. [Blocker và bằng chứng](../../PROGRESS.md) |
| **04 · Thiết kế kiểm định H1** | M4 → PI duyệt, M2 rà đơn vị drift | Giao bảng kịch bản 8/10/12 snapshot. Mỗi kịch bản ghi số chuyển tiếp hữu ích, số câu lặp, tỷ lệ đủ support, OOV, giả định tương quan nội cụm và đơn vị hiệu ứng. Ghi cách ước lượng lực kiểm định (power), sai dương và MDE₈₀, cùng quy tắc dừng đề nghị. | PI chốt mức thay đổi RR nhỏ nhất có ý nghĩa (SESOI) và đơn vị trước lượt mô phỏng. M2 xác minh MDE và SESOI cùng thang. N1 E400 là mốc tham khảo với 404 dòng, 127 câu, 7 cụm và MDE₈₀ khoảng 0,362 RR/đơn vị phơi nhiễm. [Ước lượng N1](../../../outputs/n1_h1_v33/20261117T201007Z_19ea4bcf/h1/n1_h1_report.json) |

### 4.2. Việc kế tiếp và điều kiện nhận việc

| Phiếu | Bắt đầu khi | Người làm → người nhận | Bàn giao và điểm dừng |
|---|---|---|---|
| **05 · Bằng chứng cho QA** | M3 đã bàn giao bản vá 01 | M3 → M4, M1 rà chứng cứ | Trên replay dev đã có, giao mẫu số theo cutoff, số đường 2/3 bước, số câu lặp còn đủ support, lý do hao hụt và ví dụ truy được đến span. Dùng `eligible_paths` và `support_entities` để tìm đường và thực thể, rồi kiểm liên kết đến bằng chứng. Báo `UNKNOWN` khi thiếu ngày hiệu lực. M4 dùng kết quả cho kịch bản độ nhạy trên dev. [Mã panel](../../../src/evaluation/n1_panel.py) · [Replay nguồn](../../../outputs/v4_stage7_dev_replay/20261125_v2_0_d1/replay_manifest.json) |
| **06 · Quyết định của PI** | Có hồ sơ 02 hoặc 04, duyệt từng phần | PI → M1, M2 và M4 | Ghi lựa chọn, căn cứ và phạm vi áp dụng cho thời gian/supersession, hợp đồng, SESOI và mục tiêu power. Nếu còn xung đột, ghi câu hỏi cần thêm bằng chứng và người trả lời. Decision log tiếp nhận các quyết định khoa học PI thực sự đã chốt. |
| **07 · Kiểm hợp đồng qua bộ đọc** | PI đã duyệt phần M1 của 06 | M1 triển khai → M2 kiểm độc lập | Bàn giao diff schema/serializer và kết quả round-trip bản ghi cũ/mới. M2 chạy test adapter với snapshot manifest và thử đầu vào thiếu chứng nhận. Giao kết quả `audit-schema` từng bảng. Nếu còn lệch, giữ M1 production ở `BLOCKED`. [Test adapter](../../../tests/scientific/test_snapshot_manifest_and_adapter.py) · [Test chứng nhận snapshot](../../../tests/kg_pipeline/test_m2_snapshot_certification.py) |
| **08 · Mô phỏng lực kiểm định** | PI đã duyệt phần M4 của 06 | M4 → PI, M2 rà phép đo | Tái dùng TWFE/WCB sau khi đối chiếu đặc tả. Giao bảng power tại SESOI, tỷ lệ sai dương dưới H0, MDE₈₀, sai số Monte Carlo, kết quả bỏ từng chuyển tiếp, seed và số lượt lặp. Nêu tác dụng của tăng số cụm và tăng số câu trong cùng cụm. [Mã TWFE/WCB](../../../src/statistics/two_way_fixed_effects.py) |
| **09 · X1 Gold v1.1** | 01 đạt, ST-02/03 đạt, prompt và đầu vào đã khóa | M1/X1 → người kiểm định độc lập | Trước hết giao fixture kiểm cache, retry, tiếp tục sau gián đoạn và trần 10 USD. Dừng để rà manifest trước lượt gọi thật. Gold là một lượt đánh giá riêng theo đăng ký và phạm vi thực thi đã được cho phép. Giao báo cáo đủ sáu tiêu chí ở mục B, kể cả khi NO-GO. [Đăng ký X1](../../../configs/x1_reextraction_pilot_v34.yaml) |

### 4.3. Các mốc điều phối

- **Thứ Sáu 27/11.** Các chủ phiếu 01–04 nhận đầu vào và bắt đầu. X1 dùng bộ 63 tệp đã có. M1 dùng audit hiện hành. M4 dùng số cụm hữu ích làm biến thiết kế.
- **Thứ Hai 30/11.** M1 nhận bản vá X1 để chạy lại. M2/M4 rà bằng chứng W1 và manifest. M1 và M4 nộp bản đầu của ma trận hợp đồng và bảng kịch bản để PI xem trước. M3 chuyển sang 05.
- **Thứ Ba 01/12.** PI xử lý 06 theo từng câu hỏi. Phần được duyệt mở đường cho 07 hoặc 08 tương ứng. Với phần còn thiếu căn cứ, PI chỉ rõ người bổ sung bằng chứng.
- **Thứ Tư 02/12.** M1 và M2 thử round-trip trên phần hợp đồng đã duyệt. M4 mô phỏng nếu đủ tiền đề. M3 giao mẫu số và lý do hao hụt cho M4. X1 làm fixture Gold nếu đủ điều kiện.
- **Thứ Năm 03/12.** PI và các chủ module rà kết quả. Nếu thiết kế đạt tiêu chí khả thi và đủ bằng chứng thời gian, lập đăng ký mẫu v2.0 và dự toán. Nếu thiếu lực hoặc đối chứng thiếu độ nhạy, giữ H1 ở `NOT_TESTABLE` và ưu tiên bộ dữ liệu, benchmark và báo cáo giới hạn đo lường. Khi thiếu đầu ra, ấn định ngày rà lại cùng người chịu trách nhiệm.

Mỗi lần bàn giao, người làm ghi mã phiếu, commit/run hoặc đường dẫn artifact, lệnh kiểm tra, kết quả, tầng xác minh và phần còn chờ. Người nhận ghi đã tái lập được gì. M1 chịu trách nhiệm Gate A/G1/G2, M2 chịu trách nhiệm G3, M4 chịu trách nhiệm G4 và điều phối G6/W7. M3 bàn giao Arm C cho M4 với exact-B fallback ở G5. Các điều kiện chuyển stage production và W8 nằm ở mục 3.

### 4.4. Lệnh kiểm tra cho đợt đầu

Các lệnh dưới đây chạy từ gốc repo trong môi trường Python 3.11 của dự án. Đây là phép kiểm kỹ thuật cho các đầu việc gần nhất.

```powershell
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe scripts/x1_run_pilot.py verify-sample
.\.venv\Scripts\python.exe -m pytest -q tests/test_x1_pilot.py tests/test_x1_execution.py tests/test_x1_dev.py
.\.venv\Scripts\python.exe scripts/verify_w1.py
.\.venv\Scripts\python.exe -m kg_pipeline audit-schema
.\.venv\Scripts\python.exe -m pytest -q tests/kg_pipeline/test_c3_contract_temporal.py tests/kg_pipeline/test_acceptance_contract.py tests/temporal/test_snapshot.py tests/kg_pipeline/test_acceptance_temporal.py
.\.venv\Scripts\python.exe scripts/verify_g1.py --ci --code-checks
.\.venv\Scripts\ruff.exe check . --no-cache
```

**Đến mốc báo cáo kế tiếp,** CLI X1 xác minh được đúng 63 tệp từ một commit tái lập được, phía M1 trình được các lựa chọn schema/thời gian có dẫn chứng, và phía M4 nêu được tiêu chí nào sẽ khiến nhóm mở rộng hoặc dừng đầu tư dữ liệu. Ba đầu ra này có thể đánh giá trước bất kỳ lượt huấn luyện mới nào.
