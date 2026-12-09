# Brief triển khai pilot khám phá quan hệ v4

**Ngày** 23/11/2026 *(cập nhật liên kết 24/11/2026)* · **Trạng thái** `DRAFT_FOR_REVIEW` · **Phạm vi** Khảo sát độ phủ ontology trên kho tin lịch sử và xác định điều kiện để xây dữ liệu v4.

> **Cập nhật điều kiện tiên quyết (24/11/2026):** Kiểm kê Dev v4 (`outputs/v4_dev_inventory/inventory_report.md`) đã xác nhận `2.530` cụm văn bản `v2` ngoài X1 (`min_cell = 278`), nhưng `verified_story_groups = 0`. Bước dựng `story_group_id` v4, rà trùng vùng xám và loại trùng X1 ở cấp nhóm được đặc tả chi tiết tại **[Brief Bước 1: `story_group_id` & `frame.parquet`](2026-11-24-v4-step1-story-group-frame-brief.md)** — chỉ rút mẫu 24 nhóm của brief này sau khi Bước 1 qua cổng (`≥ 4` nhóm/ô trên đủ 6 tầng). Mẫu 24 nhóm chủ yếu phục vụ **khám phá độ phủ ontology**; độ phủ trích xuất, thời gian và QA được đo tách riêng ở các bước sau (xem [Khung v4.5](../../EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v4.md) và [Lộ trình 7 bước 8K](../../../reports/figures/v4_data_roadmap_8k.svg)).

**Quyết định cần hỗ trợ.** Quan hệ nào trong Ontology 1.1 đủ dùng cho các câu hỏi v4, quan hệ nào cần tách, gộp hoặc bổ sung, và dữ liệu hiện có có đủ căn cứ để thử dựng KG theo trạng thái tại T hay không.

**Đầu ra đợt đầu.** Khung mẫu có thể tái lập, hai bản gán mệnh đề độc lập, bản phân xử, bảng tính độ phủ theo nhóm câu hỏi và hồ sơ từng quan hệ đề xuất. Việc dựng snapshot Dev, gán Gold xác nhận và chạy G1/G12 có điều kiện vào riêng.

**Căn cứ.** X1 đã kiểm prompt trên Dev, Gold 50 bài đã khóa và chưa có lượt trích Gold. X1 chấm khả năng trích xuất trong bộ 10 nhãn của Ontology 1.1. Pilot mở cung cấp dữ liệu về mệnh đề trong phạm vi v4 mà bộ 10 có thể bỏ sót. Định hướng đã ghi trong decision log là `valid_at = known_at = T` cho v4. Các ngưỡng xác nhận và luật thời gian theo từng quan hệ trong brief này là đề xuất. [Tiến độ](../../PROGRESS.md) · [Đăng ký X1](../../../configs/x1_reextraction_pilot_v34.yaml) · [Decision log](../../../decisions/decision_log.jsonl) · [Báo cáo đối chiếu nghiên cứu](<../../../reports/Thiết kế lại dữ liệu KG.md>)

## 1. Phạm vi và câu hỏi KG phải trả lời

Pilot tập trung vào tổ chức, người giữ vai trò và vòng đời sản phẩm trong miền AI và công nghệ số. Một mệnh đề thuộc phạm vi khi có liên hệ với ít nhất một nhóm câu hỏi dưới đây và có đoạn văn hỗ trợ. Phiếu mở cho phép ghi quan hệ chưa có mã, thiếu tên một bên, thông tin mâu thuẫn và sự kiện mới ở giai đoạn dự kiến. Các trạng thái này có chỗ ghi riêng trong dữ liệu chú giải.

| ID | Câu hỏi năng lực dùng để thiết kế ontology | Dữ liệu cần để trả lời |
|---|---|---|
| CQ-01 | Ai giữ chức CEO của tổ chức A tại T? | Chủ thể, tổ chức, tên vai trò, khoảng hiệu lực, đồng CEO hoặc tạm quyền nếu có bằng chứng. |
| CQ-02 | Tại T đã xác lập được B sẽ thay A hay B đã chính thức nhận chức? | Phát ngôn hoặc sự kiện bổ nhiệm, ngày công bố, ngày hiệu lực và căn cứ xác nhận. |
| CQ-03 | Ai phát triển sản phẩm X và ai phát hành bản X.2? | Hai vai trò thực hiện, đúng định danh sản phẩm hoặc bản phát hành, mốc sự kiện nếu được nêu. |
| CQ-04 | Tại T, ai là CEO của tổ chức đã phát hành bản kế nhiệm của X? | Đường 3 bước qua bằng chứng kế nhiệm, phát hành và chức vụ. Từng cạnh và mapping phải hợp lệ ở cùng cutoff. |
| CQ-05 | Tại T, thương vụ mua lại B đang đàm phán, đã ký, đã hoàn tất hay đã hủy? | Hai bên, đối tượng mua, khả năng định danh cùng thương vụ, giai đoạn và bằng chứng về mốc tương ứng. |
| CQ-06 | Tại T, công nghệ X đã được tích hợp vào nền tảng Y hay mới được công bố kế hoạch? | Chiều thành phần → nền tảng, trạng thái, phiên bản liên quan và bằng chứng đủ để phân biệt sử dụng, tương thích và tích hợp. |

CQ-01–06 là bộ câu thử ban đầu. Trước khi khóa khung mẫu, nhóm cần duyệt câu nào **thiết yếu**. Mệnh đề trong miền và có ích cho một câu hỏi bổ sung được ghi với `question_group = OTHER_RELEVANT` và lý do. Tỷ lệ của nhóm này là chẩn đoán riêng. Chỉ tiêu độ phủ chính dùng đúng phạm vi câu hỏi đã duyệt trước.

## 2. Quy tắc dữ liệu và nguồn

- Dùng kho công khai đã lưu và bảng lineage hiện có ở `data/evolving_kg_downstream_v3_1/tables/`. Đầu vào kiểm kê gồm `source_versions.parquet`, `raw_inventory.parquet`, `document_memberships.parquet` và `body_variants.parquet`. Đối chiếu manifest đầu vào của từng bảng. Văn bản Tuổi Trẻ có thể nằm ở bản raw cần parse lại bằng parser đã ghi phiên bản, trong run Dev riêng.
- Stage 4.3 và các bản phát hành lịch sử là đầu vào chỉ đọc. Kết quả pilot ghi vào run mới. Giữ raw, văn bản đã làm sạch, provenance và mọi phiên bản đã gán để tái lập.
- Thu thập mẫu v4 theo miền và phạm vi đã duyệt. `filter_decisions.parquet` có thể dùng để đối chiếu chênh lệch với kho cũ. Nhãn X1, khả năng chứa một trong 10 quan hệ, số claim cũ, drift, RR và kết quả H1 nằm ngoài điều kiện chọn mẫu v4.
- Lập danh sách loại trừ từ manifest của cả 10 Dev và 50 Gold X1. Dùng ID, hash văn bản, raw hash và lineage để loại phiên bản trùng hoặc nhóm cùng câu chuyện khỏi pilot mở. Báo riêng ca nghi trùng chưa xác minh để xử lý trước khi khóa mẫu.
- `evidence_observed_at` thuộc phiên bản có đoạn chứng cứ. Mốc lưu trữ được gắn với đúng bản lưu. Ngày đăng khai báo được xét theo căn cứ phiên bản và chính sách v4 đã duyệt. Mốc tải hoặc nhập hệ thống thuộc trục kỹ thuật. Ca thiếu thời gian có căn cứ được ghi mã loại trừ hoặc đưa vào bộ ca khó có nhãn riêng.
- Pilot mở dùng gán nhãn người và xử lý cục bộ. Khi phát sinh đề xuất dùng dịch vụ trích xuất, phải đăng ký phạm vi và ngân sách theo quy định dự án trước lượt gọi.

[Quy tắc vận hành](../../../AGENTS.md) · [Đặc tả M1](../../data_pipeline_spec.md) · [Khung v4 G2/G6](../../EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v1.md)

## 3. Thiết kế mẫu khám phá

**Đơn vị lấy mẫu đề xuất** là một phiên bản bài đại diện cho một nhóm câu chuyện hoặc lineage. Gộp các bản sửa, bài đăng lại và bài gần trùng có bằng chứng cùng sự kiện trước khi chia tập. Nếu một bài bao quát nhiều sự kiện, gán nhóm lineage theo quy tắc đã duyệt, ghi các event khác trong phiếu. Nhóm liên kết chéo giữa các bài phải nằm trong cùng tập. Đối chiếu X1 ở cấp nhóm trước khi tính khung còn đủ điều kiện.

**Bài đại diện và tầng.** Trong mỗi nhóm, chọn bản đủ điều kiện có `evidence_observed_at` sớm nhất. Nếu hòa, dùng thứ tự tăng của ID phiên bản. Tầng của nhóm là nguồn và cửa sổ thời gian của bài đại diện. Do cách chọn này, kết quả suy rộng tới các bài đại diện theo nhóm trong khung được kiểm kê. Độ phủ của toàn bộ phiên bản và số lần đăng lại cần phép đo khác.

**Phương án 24 bài.** Dùng VnExpress Số hóa và Tuổi Trẻ Công nghệ nếu có phần giao thời gian đủ bằng chứng. Chốt ba cửa sổ lịch không chồng nhau trước khi gán. Thử lấy bốn nhóm mỗi tầng nguồn × cửa sổ, tổng (2 × 3 × 4 = 24). Chọn ngẫu nhiên không hoàn lại trên danh sách ID nhóm đã sắp xếp, với seed và phiên bản sampler ghi trong manifest. Mỗi tầng lưu `N_h` số nhóm đủ điều kiện, `n_h` số nhóm lấy và xác suất `pi = n_h/N_h`. Phương án 24 bài dùng để thử rubric và ước thời gian gán. Cỡ mẫu xác nhận tính riêng.

**Tầng thiếu mẫu.** Nếu một ô có ít hơn bốn nhóm đủ điều kiện, xuất số thiếu cùng lý do và đề xuất lại cửa sổ hoặc phân bổ bằng số liệu khung, trước khi mở nhãn. Mọi phân bổ được duyệt cần tính lại xác suất chọn. Giữ nguyên các quyết định và hash khung cũ trong hồ sơ run.

**Bộ ca khó.** Chọn chủ đích ca bài sửa muộn, hai người cùng vị trí, ngày mơ hồ, thương vụ ký nhưng chưa hoàn tất, hai tổ chức giữ các vai trò phát triển và phát hành, nguồn rút bài, hoặc thực thể thiếu tên. Ghi `sample_arm = CHALLENGE` và lý do chọn. Mẫu xác suất nhận `sample_arm = DISCOVERY`. Bộ ca khó dùng để thử luật và phân tích lỗi. Ước lượng độ phủ dùng các dòng `DISCOVERY` có xác suất chọn đã khóa. Tập xác nhận sau này lấy nhóm mới, có khóa tách nhóm trước khi đánh giá ontology đã chọn.

### Hợp đồng danh mục đầu vào

| Tệp dự kiến | Cột lõi và tiêu chí nghiệm thu |
|---|---|
| `frame.parquet` | `story_group_id`, `doc_version_id`, `source_id`, `window_id`, `raw_sha256`, `clean_text_sha256`, `evidence_observed_at`, `observed_basis`, `eligible`, `reason_code`. Khóa duy nhất ở cấp phiên bản, hash và đường dẫn cố định theo hồ sơ nguồn. |
| `sample_manifest.json` | Cửa sổ, danh mục nhóm và phiên bản đại diện, `sample_arm`, `N_h`, `n_h`, `pi`, seed, hash sampler, hash khung và hash của mọi tệp gán. Chạy lại cùng đầu vào cho cùng danh sách và thứ tự. |
| `frame_report.json` | Đếm hồ sơ đủ và thiếu theo nguồn, cửa sổ và lý do. Ghi riêng thiếu mốc, không phục hồi được đúng bản, trùng lineage, nghi trùng và loại trừ do X1. |

## 4. Phiếu gán mệnh đề mở

Mỗi người nhận bộ văn bản đúng hash và hướng dẫn chung. Hai người đọc toàn bài, ghi mệnh đề bằng từ ngữ của bài và nộp riêng. Mã quan hệ X1 và đầu ra Gemini được giữ kín đến khi cả hai bản nộp đã khóa. Phiếu cho phép nhiều đoạn chứng cứ khi cần giải đồng tham chiếu. Người gán ghi rõ đoạn nào hỗ trợ hành động, vai trò hoặc thời gian.

| Nhóm trường | Trường và cách điền |
|---|---|
| Định danh và căn cứ | `story_group_id`, `doc_version_id`, `annotator_id`, `annotation_id`, `rubric_version`. Mã bài và văn bản tra từ manifest. |
| Phạm vi và nghĩa | `question_group`, `predicate_text`, `event_stage`, `assertion_status`, `speaker_text`. Ghi cụm vị từ theo bài. Trạng thái khẳng định gồm `ASSERTED`, `SPECULATIVE`, `NEGATED` hoặc `UNRESOLVED`. Một sự kiện ký có thể được khẳng định trong khi mốc hoàn tất còn chưa rõ. |
| Thành phần mệnh đề | `participants` là danh sách `role`, `mention_text` và `identification_status`. Dùng vai trò cụ thể như bên mua, đối tượng mua, tổ chức phát triển hoặc tổ chức phát hành. Ghi thiếu tên hoặc đồng tham chiếu không rõ để phân xử. |
| Đoạn chứng cứ | `evidence_spans[]` gồm `start`, `end`, `text`, `supports`. Offset nửa mở `[start,end)` tính theo ký tự Unicode trên đúng bản văn bản đã băm. `supports` chỉ rõ đoạn hỗ trợ hành động, vai trò hoặc mốc. |
| Hiệu lực và độ chính xác | `valid_from_text`, `valid_to_text`, `time_precision`, `time_basis_spans`. Giữ nguyên “tháng 5”, “từ tuần tới” hoặc điều kiện hiệu lực như bài viết. Người chuẩn hóa quyết định cách xử lý sau khi duyệt chính sách. |
| Kết quả đọc bài | Nộp một bản ghi hoàn tất cho mỗi bài với `CLAIMS_FOUND`, `NO_ELIGIBLE_CLAIM` hoặc `NEEDS_REVIEW`. Ca thiếu bằng chứng thời gian vẫn giữ phần mệnh đề đọc được và lý do. |

### Ví dụ giả lập

Văn bản `Atlas ký thỏa thuận mua Mira.` có 29 ký tự Unicode. Bằng chứng đủ để gán sự kiện **ký thỏa thuận mua**. Hồ sơ hoàn tất thương vụ cần bằng chứng xác nhận mốc đó.

```json
{
  "question_group": "CQ-05",
  "predicate_text": "ký thỏa thuận mua",
  "event_stage": "SIGNED",
  "assertion_status": "ASSERTED",
  "participants": [
    {"role": "buyer", "mention_text": "Atlas", "identification_status": "NAMED"},
    {"role": "target", "mention_text": "Mira", "identification_status": "NAMED"}
  ],
  "evidence_spans": [
    {"start": 0, "end": 29, "text": "Atlas ký thỏa thuận mua Mira.", "supports": ["predicate", "buyer", "target"]}
  ],
  "valid_from_text": null,
  "valid_to_text": null,
  "time_precision": "UNKNOWN"
}
```

## 5. Phân xử và đo độ phủ

1. **Kiểm trước phân xử.** Xác minh mỗi bài có hai bản nộp, cùng hash văn bản. Kiểm `body[start:end] == text` và offset theo Unicode. Khóa hash từng bản để giữ dấu vết khác biệt.
2. **Đo đồng thuận trên bản gốc.** Ghép mệnh đề một-một trong cùng bản bài dựa trên vai trò, đối số, mốc và nghĩa. Dùng một hướng dẫn ghép đã khóa, rồi báo số khớp `m`, số mệnh đề của mỗi người `n_A, n_B` và `2m/(n_A+n_B)`. Nếu mẫu số bằng 0 thì báo chưa xác định. Với các mệnh đề đã ghép, báo riêng bất đồng về vai trò, giai đoạn sự kiện, khẳng định, câu bằng chứng và thời gian.
3. **Phân xử có dấu vết.** Giữ hai bản gốc. Bản phân xử ghi ID cả hai dòng, quyết định chấp nhận hoặc loại, lý do, span được chọn và mục rubric liên quan. Giữ mã `UNRESOLVED` khi thiếu căn cứ, cùng trường điều kiện cần để giải quyết.
4. **Ánh xạ sau khi đã khóa nhãn mở.** Với từng mệnh đề, so Ontology 1.1 và ghi `EXACT`, `PARTIAL`, `OUTSIDE` hoặc `UNRESOLVED`. Giữ cụm nghĩa gốc. `EXACT` đòi biểu diễn đủ vai trò, chiều và thuộc tính cần để trả lời câu hỏi đã chọn. Chẳng hạn một nhãn gộp phát triển với phát hành có thể là `PARTIAL` khi làm mất vai trò cần cho CQ-03.

**Mẫu số chính.** Trên bài đại diện `i`, `D_i` là số mệnh đề khẳng định thuộc phạm vi câu hỏi chính, có bằng chứng đủ về nghĩa và thành phần thiết yếu, đã gộp lặp trong bài. Một mệnh đề đủ bằng chứng vẫn được tính vào `D_i` khi schema chưa biểu diễn được. Ca chưa giải được danh tính, thiếu chứng cứ về vai trò hoặc còn tranh chấp về nghĩa được đếm riêng cùng lý do loại khỏi mẫu số. `M_i` là số mệnh đề trong `D_i` có ánh xạ `EXACT`. Các ca `PARTIAL`, `OUTSIDE` hoặc chưa quyết định ánh xạ đóng góp 0 vào `M_i`. Với bài có xác suất được chọn `pi_i`, đặt `w_i = 1/pi_i`.

```text
Độ phủ ontology = Σ(w_i × M_i) / Σ(w_i × D_i)
Số mệnh đề thiếu biểu diễn/bài = Σ(w_i × (D_i − M_i)) / Σ(w_i)
```

Ca tính tay để kiểm phép tổng hợp gồm một bài có `w=20, D=2, M=1` và một bài có `w=10, D=1, M=1`. Độ phủ có trọng số bằng `(20+10)/(40+10) = 0,60`. Bài rỗng có `D=M=0` vẫn đóng góp trọng số vào mẫu số của chỉ số *mệnh đề thiếu biểu diễn trên mỗi bài*. Khi `Σ(w_i × D_i) = 0`, độ phủ là `UNDEFINED`.

Báo riêng ba khoảng trống gồm thiếu biểu diễn trong ontology, thiếu bằng chứng để gán mệnh đề và thiếu căn cứ thời gian để dùng tại T. Một sự kiện ký có thể đã được biểu diễn đúng dù bài chưa cho biết ngày ký. Bảng chính có tổng và phân tổ theo nguồn, thời kỳ, nhóm câu hỏi. Báo tử số và mẫu số gốc lẫn có trọng số, số nhóm câu chuyện độc lập và tỷ lệ bài có mệnh đề thiếu biểu diễn. Mẫu 24 bài ưu tiên báo hỗ trợ quan sát được và độ bất định. Cỡ mẫu xác nhận và cách tính CI theo tầng và nhóm câu chuyện phải được ghi trước khi xem kết quả xác nhận.

## 6. Ra quyết định cho từng quan hệ

Mỗi đề xuất đi kèm ID mệnh đề và chứng cứ, số nhóm câu chuyện độc lập, nguồn và cửa sổ có hỗ trợ, mức bất đồng giữa hai người và câu hỏi năng lực bị ảnh hưởng. Dùng cùng một mẫu hồ sơ cho `KEEP`, `SPLIT`, `MERGE`, `ADD` và `DEFER`.

| Quyết định | Căn cứ cần ghi |
|---|---|
| `KEEP` | Nhãn có nghĩa và chiều rõ, biểu diễn đủ câu hỏi thiết yếu và hai người áp dụng nhất quán. |
| `SPLIT` | Nhãn gộp nhiều vai trò hoặc giai đoạn khiến câu trả lời khác nhau. Có cặp ví dụ đối chiếu và bằng chứng lặp ở các câu chuyện độc lập. So tách thành hai nhãn với giữ vai trò hoặc qualifier trên một sự kiện. |
| `MERGE` | Hai nhãn trùng nghĩa trong phạm vi đã duyệt và phép gộp bảo toàn vai trò, thời gian và đáp án. Giữ bảng ánh xạ từ nhãn cũ. |
| `ADD` | Có nhóm mệnh đề ngoài ontology ảnh hưởng câu hỏi thiết yếu và có căn cứ gán độc lập. Ghi bảng biểu diễn ứng viên cùng phạm vi chấm mới. |
| `DEFER` | Hiếm, khó phân biệt hoặc thiếu căn cứ thời gian. Giữ mệnh đề và lý do trong báo cáo. Đưa vào danh sách cần thêm bằng chứng hoặc xác nhận. |

Với mỗi nhãn ứng viên, viết hồ sơ gồm kiểu hai đầu, chiều, tính đối xứng, quan hệ dễ nhầm, số liên kết có thể cùng tồn tại, khóa logic, sự kiện hay trạng thái, điều kiện bắt đầu/kết thúc/thay thế, trường ngày thiếu và ví dụ đúng/sai. Kiểm trước các giả thuyết `released_by` gộp phát triển với phát hành, `acquired_by` gộp các mốc thương vụ, `partners_with` gộp việc đồng tổ chức với hợp tác đang còn hiệu lực, và `works_at` gộp vai trò hiện tại với vai trò cũ.

Đầu ra là danh sách thay đổi đề xuất và phiên bản ứng viên. Khi nội dung ngữ nghĩa được duyệt, dùng version và hash mới. Nếu đổi ontology hoặc nguồn, đăng ký G6b với Gold mới, nhóm chuyện độc lập và quy tắc chấm chốt trước. Khảo sát khám phá cung cấp giả thuyết, còn tập xác nhận cung cấp ước lượng cho ontology đã khóa. [Khung G2/G6b](../../EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v1.md)

## 7. Ba snapshot Dev và phép kiểm khả thi

### Kiểm đúng trạng thái tại T

Chỉ mở bước dựng ba snapshot Dev khi có hồ sơ luật thời gian của ứng viên. Dùng `valid_at = known_at = T`. Xét bằng chứng và quyết định chấp nhận đã có hiệu lực tại T, lọc khoảng hiệu lực `[valid_from, valid_to)`, giải chuỗi phiên bản/rút lại, rồi áp dụng mapping có sẵn tại T. Tách `accepted_into_kg_at` theo quy tắc được duyệt khỏi thời gian thao tác phân xử thực tế. Ngày thiếu hoặc độ chính xác quá thô đi qua luật được duyệt hoặc vào danh sách loại trừ có nguyên nhân. Mỗi snapshot có Parquet canonical, manifest, hash và log loại trừ. [Stage 4.17](../../data_pipeline_spec.md)

| Ca thử | Kết quả kỳ vọng |
|---|---|
| Nhậm chức tương lai | Quyết định đã được công bố, thời điểm hiệu lực sau cutoff. Câu hỏi vai trò hiện tại chỉ lấy trạng thái có hiệu lực tại T. |
| Sửa nguồn muộn | B hiệu lực 20/05, phiên bản bổ sung công khai 23/05 và quyết định chấp nhận có hiệu lực 25/05. Giả định A vẫn được biết là đương nhiệm theo hồ sơ trước đó. Snapshot 21/05 và 24/05 giữ A. Snapshot 25/05 sau thời điểm chấp nhận dùng B. Snapshot đã tạo trước khi biết bản sửa giữ hash cũ. |
| Rút lại và đồng CEO | Rút lại có hiệu lực sau khi xử lý chuỗi revision tại cutoff. Ca đồng CEO có đủ chứng cứ phải cho kết quả theo cardinality đã duyệt hoặc vào phân xử. |
| Mapping có sau cutoff | Cạnh cần mapping chưa có vào T phải có lý do loại. |
| Tái lập | Cùng đầu vào, cutoff và phiên bản tạo lại cùng dữ liệu canonical và SHA-256. |

### Kiểm cấu trúc và lực đo

Ba snapshot là phép thử hợp đồng và thao tác thời gian. Dùng chúng để đo khoảng giả định cho G1, rồi mới kiểm G12 trên tập dữ liệu đủ phạm vi. Với mỗi chuyển tiếp báo riêng hai tỷ lệ. `p_endpoint` là số đầu cạnh mới liên quan thực thể đã có trước cutoff chia cho hai lần số cạnh mới. `p_fact` là số cạnh mới có ít nhất một thực thể cũ chia cho số cạnh mới. Ghi `UNDEFINED` nếu mẫu số bằng 0. Đếm riêng thực thể cũ có cạnh thêm, mất, thay thế và đổi hàng xóm dù bậc giữ nguyên.

Trên câu hỏi đa bước, dùng `q_id` ổn định theo mẫu câu, thực thể đầu và phạm vi. Mỗi dòng tại T ghi tập đáp án và đường chứng minh bằng FactVersion đã được xét theo cùng cutoff. Báo số câu lặp có đường chứng minh, số chuyển tiếp có đủ hỗ trợ và mức tập trung vào một nhãn hoặc một vài đáp án. Tách đường vòng qua cùng cạnh đối xứng và đường tắt trực tiếp khỏi mẫu dùng để kiểm đa bước. Hiệu chỉnh nhiễu trên cùng snapshot và thiết kế đối chứng dương/âm thuộc bước phép đo. H1 dùng liên hệ có điều kiện giữa median SED⁺ cấp câu hỏi và `RR_B` trên panel đủ hỗ trợ.

Mô phỏng G1 theo số chuyển tiếp, số câu hỏi, mức thay đổi quanh thực thể cũ và biến thiên của RR trong miền hạng hợp lệ. So `MDE₈₀` với SESOI trên cùng thang đo. Mức **0,05 RR/IQR** vẫn là dự thảo có điều kiện theo baseline QA đa bước và mục tiêu ứng dụng đã nêu trong G0. Khóa dải giả định, SESOI và tiêu chí rẽ nhánh trước phép mô phỏng quyết định đầu tư. [Brief G0](2026-11-22-x1-va-dot-du-lieu-moi.md) · [Báo cáo thiết kế](<../../../reports/Thiết kế lại dữ liệu KG.md>)

## 8. Trình tự triển khai và điểm dừng

| Bước | Phụ trách theo vai trò | Đầu ra | Điều kiện để bàn giao bước tiếp |
|---|---|---|---|
| **1. Chốt phạm vi** | Chủ dự án và phụ trách M1 | CQ đã duyệt, tiêu chí miền, quy tắc lấy mẫu và tiêu chí tách khám phá/xác nhận. | Xác định được đơn vị suy rộng, nhóm câu hỏi thiết yếu, giới hạn nguồn và loại bằng chứng chấp nhận. |
| **2. Kiểm kê và khóa mẫu** | Phụ trách M1 và người kiểm độc lập | `frame.parquet`, `sample_manifest.json`, báo cáo loại trừ và hai bộ bài gán giống nhau về nội dung. | Kiểm hash toàn bộ bài, xác suất theo tầng và tái lập danh sách. Các nhóm X1 và nhóm xuyên tập được xử lý trước khi khóa. Nếu ô thiếu, trình thiết kế mẫu sửa. |
| **3. Gán mở và phân xử** | Hai người gán độc lập và người phân xử cho v4 | Hai tệp gốc đã khóa, bản phân xử, bảng bất đồng và báo cáo thời gian gán. | Hai lượt đọc đủ theo manifest, span khớp, từng bất đồng có kết quả hoặc lý do còn mở. Dừng để sửa rubric khi câu hỏi trọng yếu vẫn bị hiểu không nhất quán. |
| **4. Chấm độ phủ và đề xuất nhãn** | Phụ trách ontology và người rà độc lập | Báo cáo có tử số, mẫu số, trọng số và số nhóm độc lập. Hồ sơ giữ/tách/gộp/thêm/hoãn theo nhãn. | Có thể truy mỗi quyết định về mệnh đề và câu hỏi cụ thể. Đề xuất mốc xác nhận, cỡ mẫu và quy tắc G6b trước khi lấy Gold mới. |
| **5. Xác nhận và dựng thử** | Chủ dự án, M1 và người kiểm thời gian | Ontology ứng viên, Gold G6b khi cần, ba snapshot Dev tách run và báo cáo kiểm thời gian. | Ngưỡng xác nhận đã khóa được đáp ứng, đối tượng và cutoff có căn cứ. Cổng temporal, lineage và tái lập trong phạm vi Dev đạt. |
| **6. Quyết định đầu tư** | Chủ dự án, M1 và phụ trách phép đo | Bảng cấu trúc, mô phỏng G1 và đề xuất dùng kho hiện có, thêm nguồn đã khóa hoặc kiểm benchmark tách biệt. | Mở rộng khi khả năng đạt độ phủ và chuẩn thời gian đi cùng vùng cấu trúc và `MDE₈₀` phù hợp. Thiếu điều kiện nào thì nêu rõ ở báo cáo trước khi chọn phương án tiếp. |

Mỗi bước thực khi được yêu cầu sẽ có báo cáo và điểm dừng theo AGENTS §8.2. Tách `IMPLEMENTED`, `TESTED`, `EXECUTED` và `VERIFIED` theo đúng phạm vi. Gate A, G1/G2 production và bàn giao M1 thực vẫn theo hồ sơ của từng run. [Quy tắc verification](../../../AGENTS.md) · [Tiến độ hiện hành](../../PROGRESS.md)

## 9. Artifact, nghiệm thu và giả định còn mở

**Namespace đề xuất** `outputs/v4_relation_pilot/<run_id>/`, gồm danh mục và bộ bài đã khóa, `labels/annotator_a.jsonl`, `labels/annotator_b.jsonl`, `labels/adjudicated.jsonl`, `reports/coverage.json`, `reports/ontology_candidates.json` và manifest. Bản sửa tạo artifact có version hoặc run ID riêng. Mỗi manifest ghi commit, dirty state, hash cấu hình, các hash đầu vào/đầu ra, seed khi có, phạm vi, phiên bản rubric/sampler/parser và quyết định đã duyệt. [Hợp đồng manifest](../../../configs/schemas/experiment_manifest.schema.yaml)

| Kiểm nghiệm trước khi sử dụng kết quả | Bằng chứng phải có |
|---|---|
| Chống lệch mẫu | Bảng `N_h, n_h, pi`, log loại trừ và chạy lại danh sách. Ca kiểm có tầng thiếu và story xuất hiện ở hai nguồn. |
| Gán độc lập và đúng văn bản | Hai bản gốc khóa trước đối chiếu, kiểm offset với dấu tiếng Việt, ca hai đoạn hỗ trợ vai trò khác nhau và ca `NO_ELIGIBLE_CLAIM`. |
| Độ phủ đúng mẫu số | Ca tính tay với hai tầng khác trọng số, nhãn `PARTIAL`, bài rỗng và bộ ca khó. Kết quả phải khớp cách tính ở mục 5. Báo riêng mẫu số bằng 0. |
| Quan hệ và thời gian | Cặp ví dụ phát triển/phát hành, ký/hoàn tất, vai trò hiện tại/cựu vai trò. Replay chuyển trạng thái, bài đính chính muộn và mapping sau cutoff. |
| Chống ảnh hưởng từ kết quả | Hồ sơ chọn nguồn, cửa sổ, nhãn và tiêu chí giữ nhãn liên kết với dữ liệu thượng nguồn và rubric. Kết quả drift, RR, MRR, mẫu Gold X1 và nhãn test đã khóa nằm ngoài các lựa chọn này. |

**Đề xuất để duyệt trước mẫu khám phá.** Ba nhóm chủ đề trong mục 1, danh sách câu hỏi thiết yếu, cách chọn bài đại diện, ba cửa sổ lịch thực tế, quota 24 nếu đủ điều kiện và người gán/phân xử của riêng v4. Điều phối dùng thời gian đọc thử do nhóm đo để dự toán. Nếu mỗi bài mất `t` phút cho một người, hai lượt đọc 24 bài cần `48t` phút-người, cộng ca khó và phân xử.

**Các quyết định trước khi xác nhận hoặc chạy đồ thị.** Phê duyệt phiên bản ontology, luật hiệu lực và căn cứ quan sát, cỡ mẫu xác nhận, độ phủ và CI đích cho câu hỏi thiết yếu, ngưỡng đồng thuận và lỗi nghiêm trọng. Giá trị 0,70 hiện hành thuộc X1. V4 sẽ chốt ngưỡng riêng theo mục đích kiểm và cỡ mẫu. Chốt SESOI, cấu trúc và mô phỏng trước quyết định đầu tư. Mốc 50 cạnh và hiện diện 80% snapshot trong draft chỉ là tham chiếu thiết kế và cần đánh giá cùng số chuyển tiếp thật sự đổi cạnh.

**Đầu việc đầu tiên khi triển khai.** Mở Bước 1 và bàn giao phiếu phạm vi có CQ thiết yếu, hai nguồn, ba cửa sổ và quy tắc lấy mẫu. Kiểm kê khả năng lấp các tầng bằng artifact sẵn có trước khi tạo packet gán. Brief này chưa khởi chạy kiểm kê corpus, gán nhãn, snapshot hay Gold X1.
