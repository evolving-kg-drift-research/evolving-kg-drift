# C6-SUPPORT-01 — Đề xuất quy tắc độc lập nguồn và ngưỡng bằng chứng theo từng quan hệ

> **Trạng thái:** **`PI APPROVED (S1, S2 = A1, S3, S4)`** · `IMPLEMENTED / TESTED` trong phạm vi chính sách, mã và fixture (`c6_support_01_approval_20261130`, `NEW_RUN_ONLY`; chưa chạy production).  
> **Phạm vi phụ thuộc còn lại trên dữ liệu thật:** `Q7` (`assertion_status`) và bằng chứng thời gian Stage 4.10 ([`_approved_temporal_inputs()`](../../../src/kg_pipeline/adjudicate.py#L130)).  
> **Ranh giới bất biến:** Giữ nguyên `Gate A`, `G1/G2` và `Stage 4.4 / 4.11+` production ở trạng thái `BLOCKED` cho tới khi chốt các phần C3 còn lại và có đủ artifact Stage 4.10. Không sửa `data/evolving_kg_downstream_v3_1/`, `docs/audit/m1_acceptance_design_v2/`, `config/ontology.yaml`, `data/manifests/sources.lock.json`, `data/locked_test/`.

---

## 1. Bối cảnh thực tế trong kho mã & dữ liệu hiện tại

Đề xuất này tổng hợp trực tiếp từ các hợp đồng và số liệu thực tế trong repository:

1. **Khung đề xuất gốc `C6-SUPPORT-01` ([`support_revision.md`](../m1_acceptance_design_v2/support_revision.md)):**
   - Bảo toàn mọi đường dẫn nguồn qua `SourceClaim` / `claim_provenance` (đã chốt ở `Q3(a)`).
   - Hai URL hoặc hai domain không tự động chứng minh hai nguồn độc lập; `unknown independence` không được dùng cho auto-accept.
   - Không dùng embedding similarity để kết luận độc lập hay trùng lặp.
   - Bỏ `WHITELIST_SOURCES` hardcoded (`{"trusted_registry_1", "official_feed"}`) khỏi quyền quyết định production khi rule thay thế được duyệt.
   - Không tự ấn định một số nguồn tối thiểu chung nếu chưa khai báo chính sách theo từng quan hệ (`per-relation policy`).
   - Support bổ sung ghi append-only vào `source_support_events` ([`schema_1_1_candidate.yaml`](../m1_acceptance_design_v3/schema_1_1_candidate.yaml#L1181)), không sửa `supporting_claim_ids` trên `FactVersion` cũ và không tăng cạnh đồ thị KGE (`M1-PKG-007`).
   - Correction/retraction phải có bằng chứng phủ định/thay thế cùng `LogicalFactID`; xung đột thiếu căn cứ giữ `pending` có lý do.

2. **Thực tế nguồn tin trong cấu hình và dữ liệu Stage 4.4 ([`config/sources.yaml`](../../../config/sources.yaml), [`HANDOFF_V4_STEP1_STORY_GROUP_FRAME.md`](../../HANDOFF_V4_STEP1_STORY_GROUP_FRAME.md)):**
   - Registry hiện tại chỉ kích hoạt **2 đầu báo công nghệ tiếng Việt**: `vnexpress_sohoa` (`vnexpress.net`) và `tuoitre_congnghe` (`tuoitre.vn`). Không đầu báo nào nằm trong `WHITELIST_SOURCES`.
   - Trong `1.790` `story_group_id` hợp lệ từ `2.694` blob ở Bước 1 v4 (`outputs/v4_step1_frame_reviewed/`), **chỉ có `3` nhóm xuất hiện ở cả hai báo** (`1.787` nhóm chỉ có 1 đầu báo).
   - Ngay cả trong `3` nhóm chéo nguồn đó, có ca (`pair_3e7444f5341ab03127615d3479d0c5b1`) cả hai báo cùng dẫn lại một nguồn thượng nguồn chung (SCMP).
   - **Đính chính khoa học từ PI (2026-11-30):** Con số `3/1.790` đo mức giao nhau giữa hai đầu báo ở cấp nhóm tin. Nó cho thấy hạn chế của corpus, nhưng **không cho phép kết luận `> 99%` claim sẽ rơi vào `pending`**; tỷ lệ `pending` thực tế cần được đo sau theo từng quan hệ với mẫu số là `claim`.
   - **Lý do PI chọn A1:** Dự án có thể đánh giá trực tiếp một phát ngôn hoặc hồ sơ được bài báo dẫn nguồn, kể cả khi chỉ một đầu báo đưa tin; điều kiện quyết định đối với nhóm nhạy cảm là bằng chứng có trực tiếp xác nhận đúng người, tổ chức, vai trò và trạng thái sự kiện hay không.

3. **Các ràng buộc đã khóa ở `Ontology 2.0` ([`config/ontology.yaml`](../../../config/ontology.yaml)) và kiểm chứng độc lập ([`acceptance_temporal.py`](../../../src/kg_pipeline/acceptance_temporal.py#L33-L57)):**
   - Có **11 quan hệ lõi**: `developed_by`, `released_by`, `is_CEO_of`, `integrated_into`, `acquired_by`, `version_of`, `succeeded_by`, `partners_with`, `invested_in`, `based_on`, `works_at`.
   - Hàm `acceptance_at()` đã khóa yêu cầu mỗi support trong `sufficient_support_claim_ids` phải có `independent_origin_id` khác rỗng và **đôi một phân biệt nhau**, kèm `proof_ref` và `origin_basis_ref`.
   - `C3-Q4-01` (đã chốt) tách rõ bước chọn nguồn đại diện (`select_decisive_fact_support`) ra khỏi bước xác định tập bằng chứng đủ `sufficient_support_claim_ids`. `C6-SUPPORT-01` chính là tầng quyết định tập bằng chứng đủ đó.

---

## 2. Bốn câu hỏi cần PI chốt cho `C6-SUPPORT-01`

### S1 · Khi nào hai nguồn được tính là độc lập (`independent_origin_id`)?

Đề xuất định nghĩa quy tắc xác định danh tính gốc độc lập `independent_origin_id` ở Stage 4.11 (kèm `origin_basis_ref` bắt buộc) theo 3 cấp:

1. **Cụm cùng nguồn gốc trực tiếp (KHÔNG độc lập — gộp về cùng 1 `independent_origin_id`):**
   - Cùng `publisher_source_id` (kể cả re-crawl nhiều `retrieval_id` hoặc khác `source_url` / UTM / trang in lại trong cùng tòa soạn); **hoặc**
   - Cùng `source_lineage_group_id` trong `document_clusters`, hoặc gắn cờ `is_syndicated_copy = true`, hoặc gộp theo `CANONICAL_URL_MATCH` / `PUBLISHER_ARTICLE_ID_MATCH` / `EXACT_V2_TEXT`; **hoặc**
   - Được rà tay ghi `MERGE` là bài tái đăng/cùng bản tin trong hồ sơ duyệt cặp xám (ví dụ `story_group_id` sau duyệt).
2. **Dẫn lại cùng nguồn thượng nguồn duy nhất (KHÔNG tự tính là 2 nguồn độc lập):**
   - Hai bài ở hai đầu báo khác nhau (`vnexpress_sohoa` và `tuoitre_congnghe`) nhưng **cùng dịch/dẫn lại một nguồn thượng nguồn duy nhất** (ví dụ cùng dẫn SCMP, Reuters, Bloomberg, hoặc cùng dịch nguyên văn một bài blog/thông cáo của hãng X) → có cùng chuỗi dẫn nguồn gốc, nên `independent_origin_id` quy về nguồn gốc thượng nguồn đã xác định (tổng số nguồn độc lập = **1**, không phải 2), dù cả hai đường dẫn bài báo vẫn được lưu đủ trong `claim_provenance`.
3. **Hai nguồn độc lập (`independent_origin_count >= 2`):**
   - Chỉ khi các support thuộc các `publisher_source_id` khác nhau, **khác** `source_lineage_group_id`, `is_syndicated_copy = false`, và có `origin_basis_ref` xác nhận **không cùng một dây chuyền dẫn lại/thông cáo/hãng tin duy nhất** (ví dụ: bản tin công bố chính thức của hãng + bài điều tra/xác nhận độc lập từ nguồn thứ hai, hoặc hai đầu báo dẫn hai nguồn/tuyên bố độc lập).
4. **Fail-closed khi chưa rõ nguồn gốc:**
   - Nếu thiếu `origin_basis_ref` hoặc thông tin xác định chuỗi sao chép là `unknown` → đặt trạng thái `origin_independence_status = "UNKNOWN"`, **tuyệt đối không tự tách** thành nhiều `independent_origin_id`.

- **Câu hỏi cho PI (`S1`):** PI có duyệt quy tắc phân biệt 4 mức trên cho `independent_origin_id` và `origin_basis_ref` (trong đó embedding similarity chỉ tạo ứng viên review, không tự kết luận gộp/tách)?
  - **Khuyến nghị:** Duyệt (bắt buộc để ngăn lỗi `"2 URL = 2 nguồn độc lập"` và khóa đúng `story_group` / `source_lineage_group`).

---

### S2 · Bằng chứng nào đủ để nhận fact theo từng quan hệ (`11` quan hệ Ontology 2.0)?

Do corpus hiện tại (`config/sources.yaml`) chủ yếu chỉ có 1 đầu báo trên mỗi sự kiện (`1.787/1.790` nhóm), PI cần chọn **chế độ chấp nhận theo nhóm quan hệ**:

#### Lựa chọn A (Khuyến nghị) — Phân tầng theo bản chất 11 quan hệ + kiểm soát xung đột & giai đoạn

| Nhóm quan hệ | Các quan hệ trong `config/ontology.yaml` | Số nguồn độc lập tối thiểu (`POLICY_AUTO_ACCEPT`) | Điều kiện bắt buộc theo từng quan hệ (ngoài Stage 4.10 & entity mapping) | Nếu thiếu điều kiện hoặc xung đột |
|---|---|---|---|---|
| **Nhóm 1: Sản phẩm, mô hình & quan hệ kỹ thuật công bố** | `developed_by`, `released_by`, `version_of`, `succeeded_by`, `based_on`, `integrated_into` | **`1` origin đã đăng ký** (`source_registry.enabled == true`, đạt `acquisition_success_v2`) | - `assertion_status == ASSERTED` (loại `is_speculative=true`, `is_negative=true`, `HEDGED`, `NEGATED`).<br>- `developed_by`: chỉ auto-accept `FactVersion` có giá trị hợp lệ theo schema; lưu ý `ONGOING` chỉ lưu ở `FactVersion`, chỉ `COMPLETED` mới lên `snapshot_edges`.<br>- `released_by`: đủ `event_stage`, `org_role`, `release_edition_key` (`ANNOUNCED`/`ANNOUNCER` ở `FactVersion`, chỉ `COMPLETED` + `PUBLISHER` lên snapshot).<br>- `integrated_into`: đúng mức tên/phiên bản cụ thể, loại kế hoạch/tin tiếp thị chưa `EFFECTIVE`.<br>- Không có claim phủ định/cạnh tranh mở trên cùng `LogicalFactID`. | Rơi vào `PENDING_REVIEW` (`CONFLICT_PENDING` / `MISSING_REQUIRED_ATTR` / `SPECULATIVE_OR_NEGATIVE`). |
| **Nhóm 2: Tổ chức, nhân sự & giao dịch nhạy cảm** | `is_CEO_of`, `works_at`, `partners_with`, `acquired_by`, `invested_in` | **Cần PI chọn 1 trong 2 mức con:**<br>• **A1:** `1` origin có **trích dẫn/căn cứ sự kiện xác thực** (tuyên bố chính thức/hồ sơ/phát ngôn nêu đích danh được bài báo dẫn lại, không phải tin đồn) + kiểm tra bất biến.<br>• **A2:** `>= 2` origin độc lập (chỉ hạ xuống `1` nếu có nguồn chính thức / `official_feed` hoặc `REVIEWER_ACCEPT`). | - `is_CEO_of`: bắt buộc có `role_qualifier`, `tenure_cycle_id`; kiểm tra không vi phạm bất biến tối đa `1` `REGULAR` CEO mỗi tổ chức tại thời điểm chồng lấn; với `"cựu CEO"` không rõ ngày, không tự suy nhiệm kỳ đang giữ.<br>- `acquired_by`: loại các tin đồn chào mua/đàm phán/hủy (`OFFERED`, `NEGOTIATING`, `CANCELLED` theo ghi chú Arm 2 `DIAG-CQ05`), chỉ nhận giao dịch đã xác lập.<br>- `partners_with`: chuẩn hóa đối xứng `LogicalFactID` (`Q9`).<br>- `invested_in`, `works_at`: `ASSERTED`, không đồn đoán. | Mọi xung đột (ví dụ 2 người cùng là `REGULAR` CEO một công ty cùng lúc, hoặc 1 bài nói đã mua vs 1 bài nói mới đàm phán) → **`PENDING_REVIEW`**, không tự chốt theo bài mới hơn. |

#### Lựa chọn B — Đòi `>= 2` nguồn độc lập đồng loạt cho toàn bộ 11 quan hệ *(Không chọn)*

- **Ưu điểm:** Giảm tối đa rủi ro sai sót từ một bài báo đơn lẻ.
- **Lý do không chọn trên dữ liệu hiện có:** Với chỉ `vnexpress_sohoa` và `tuoitre_congnghe` (`3/1.790` giao nhau ở cấp nhóm tin), việc đòi `>= 2` nguồn đồng loạt không cho phép đánh giá trực tiếp các phát ngôn/hồ sơ được bài báo dẫn nguồn; tỷ lệ `pending` theo từng quan hệ (mẫu số là claim) chưa được đo và không suy diễn từ tỷ lệ nhóm tin.

> **Quyết định PI đã chốt (2026-11-30, `c6_support_01_approval_20261130`):** Duyệt **`S1`**, chọn **`A1` cho `S2`**, duyệt **`S3`**, duyệt **`S4`**. Đã ghi vào `decisions/decision_log.jsonl`, triển khai trong [`configs/c6_support_policy.yaml`](../../../configs/c6_support_policy.yaml), [`src/kg_pipeline/support_policy.py`](../../../src/kg_pipeline/support_policy.py), [`src/kg_pipeline/adjudication.py`](../../../src/kg_pipeline/adjudication.py), [`src/kg_pipeline/adjudicate.py`](../../../src/kg_pipeline/adjudicate.py), và kiểm thử tại [`tests/kg_pipeline/test_c6_support_policy.py`](../../../tests/kg_pipeline/test_c6_support_policy.py). `Q7` (`assertion_status`) và bằng chứng thời gian Stage 4.10 vẫn là phụ thuộc bắt buộc khi chạy dữ liệu thật.

---

### S3 · Thay thế `WHITELIST_SOURCES` & chuẩn hóa đường quyết định ở `adjudicate.py` / `adjudication.py`

Đề xuất:
1. Loại bỏ hằng `WHITELIST_SOURCES = {"trusted_registry_1", "official_feed"}` khỏi quyền quyết định production; thay bằng tệp cấu hình có phiên bản `configs/c6_support_policy.yaml` (tham chiếu tới `source_registry` + quy tắc từng quan hệ ở `S2`), băm SHA-256 gắn vào `adjudication_rule_version` và `adjudication_decisions`.
2. Chuẩn hóa 2 đường cấp quyền hợp lệ để tạo `FactVersion`:
   - `POLICY_AUTO_ACCEPT`: đủ `min_independent_origins` theo quan hệ + đủ `origin_basis_ref` + không xung đột + `ASSERTED` + đủ Stage 4.10 temporal proof.
   - `REVIEWER_ACCEPT`: `reviewer_id` + `basis_ref` + `sufficient_support_claim_ids` (dù `1` hay nhiều nguồn đều phải ghi rõ căn cứ kiểm chứng).
3. Giữ tương thích unit test hiện hữu khi chuyển tiếp bằng tham số chính sách tường minh, không giữ whitelist ngầm trong code production.

---

### S4 · Support bổ sung (`source_support_events`) và luật Revision (`correction` / `closure` / `retraction`)

1. **Support bổ sung cho `FactVersion` đã nhận (cùng `LogicalFactID`, cùng `valid_from`, `valid_to`, `scope`):**
   - **Cấm sửa `FactVersion` cũ (`INV-03`):** Không sửa `supporting_claim_ids` của bản ghi đã ghi vào Parquet (cần thay thế nhánh `replace(prior_fact, ...)` trong [`adjudication.py:411`](../../../src/kg_pipeline/adjudication.py#L411) bằng việc tạo `source_support_events` hoặc gom đủ trước khi phát hành `FactVersion` cho tập đầu vào đồng thời, và luôn dùng `source_support_events` sau khi `FactVersion` đã tồn tại).
   - **Ghi `source_support_events` append-only:** Gồm `support_event_id`, `LogicalFactID`, `claim_ids`, `independent_origin_ids`, `event_type = "CORROBORATION"`, `available_at`, `reviewer_id`, `basis_ref`, `basis_sha256`.
   - **Cô lập KGE (`M1-PKG-007`):** Không sinh `FactVersion` mới và không tăng số cạnh trong `snapshot_edges`.
2. **Thay đổi sự kiện (`correction`, `closure`, `retraction`):**
   - `closure` (đặt `valid_to`): chỉ khi bằng chứng nêu rõ mốc kết thúc/nghỉ nhiệm kỳ; tuân thủ thứ tự `ST-01` (`supersession_before_valid_to_v1`).
   - `correction`: chỉ khi bằng chứng mới bác bỏ/sửa thuộc tính của phiên bản trước trên cùng `LogicalFactID` (kèm `supersedes_version_id`); **cấm suy đoán tự động** theo kiểu `"bài mới hơn tự ghi đè bài cũ"`.
   - `retraction`: tombstone khi bằng chứng rút lại/đính chính phủ nhận toàn bộ sự kiện.
   - Nếu hai bản ghi cạnh tranh chưa rõ cái nào đúng → giữ `adjudication_decisions.decision = "pending"` kèm mã lý do chuẩn hóa.

---

## 3. Tác động downstream nếu PI chốt `C6-SUPPORT-01`

Sau khi PI chốt `S1–S4`:
1. Ghi 1 mục append-only vào `decisions/decision_log.jsonl` + đăng ký `configs/c6_support_policy.yaml` (hoặc amendment tương ứng).
2. Cập nhật `src/kg_pipeline/adjudication.py` + `src/kg_pipeline/adjudicate.py` (xử lý `source_support_events`, bỏ `WHITELIST_SOURCES` ở production, áp luật per-relation `C6-SUPPORT-01`, tích hợp `select_decisive_fact_support()`).
3. Bổ sung bộ test hồi quy đầy đủ theo yêu cầu trong [`support_revision.md`](../m1_acceptance_design_v2/support_revision.md#L34-L36): bài sao chép cùng nguồn gốc, thiếu bằng chứng độc lập, support bổ sung không tăng cạnh KGE, support chéo run, sửa/rút lại hợp lệ vs cạnh tranh, bảo toàn mọi claim trong `adjudication_decisions`.
4. **Lưu ý ranh giới:** Guard [`_approved_temporal_inputs()`](../../../src/kg_pipeline/adjudicate.py#L130) vẫn chỉ mở được hoàn toàn cho production sau khi có thêm **Stage 4.10 temporal normalization artifact contract** và đồng bộ gói schema ứng viên (chốt các mục C3 còn lại như `Q6`, `Q7`, `Q8`, `Q10–Q13`, và giải quyết lệch schema 9/17 bảng).
