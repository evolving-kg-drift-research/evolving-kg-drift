# C3 · Đối chiếu trường `claims` và `fact_versions`

**Trạng thái: ĐỀ XUẤT, CHƯA DUYỆT.** Ngày 27/11/2026. Người soạn: Claude Code, để PI xem xét.
Tài liệu này không sửa schema, mã hay artifact. Mọi đề xuất chỉ có hiệu lực sau khi PI duyệt và
quyết định được ghi vào `decisions/decision_log.jsonl`.

## 0. Phạm vi và nguồn đã đối chiếu

Phạm vi: chuỗi liên kết từ bằng chứng đến fact, gồm `claims`, `fact_versions` và các trường liên
kết của `claim_provenance` và `adjudication_decisions`. Định danh (`claim_id`, `FactVersionID`,
`LogicalFactID`) và ba trục thời gian được xét trong cùng chuỗi.

| Nguồn | Vai trò | SHA-256 |
|---|---|---|
| `config/schema.yaml` 1.0.0 | Hợp đồng công khai hiện hành | `3b89e051…98fbb7` |
| `src/kg_pipeline/contracts.py` | Schema runtime `ticket_a_v1` | `3594ff3c…79040` |
| `src/temporal/schema.py` | Dataclass `ClaimCandidate`, `FactVersion` | `50eee24e…503a1` |
| `config/ontology.yaml` 2.0 | Ontology đã duyệt qua AMEND-2026-003 | `51bb40fb…1e9dd` |
| `docs/audit/m1_acceptance_design_v2/contract_field_matrix_v2.yaml` | Đề xuất C3-CONTRACT-01-FIELDS rev 2 (REVIEW_REQUIRED), lập trên schema cũ `48ad42f8…` | `28303791…0ca5a` |
| `docs/data_pipeline_spec.md` §4.9–4.12, §4.17 | Đặc tả vận hành. §4.17 đang có thay đổi chưa commit (ST-01) | — |
| `docs/audit/m1_acceptance_design_v2/{temporal,identity,support_revision}.md` | C3-TEMPORAL-01, C4-IDENTITY-01, C6-SUPPORT-01 (PROPOSED) | — |
| `data/evolving_kg_downstream_v3_1/tables/*.parquet` | Giá trị thật để kiểm khả năng ánh xạ | — |

## 1. Tóm tắt cho PI

- **Audit chính thức hiện tại** (`audit_machine_contract`, schema `3b89e051…`):

  | Bảng | Trạng thái | Chi tiết |
  |---|---|---|
  | `claims` | BLOCKED | Không có bảng runtime tên `claims`. Cả 25 trường khai báo đều thiếu. Chưa khai báo kiểu và nullability. |
  | `fact_versions` | BLOCKED | Runtime thiếu 11 trường khai báo, thừa 7 trường. Dataclass thiếu 10 trường. Chưa khai báo kiểu và nullability. |
  | `claim_provenance` | BLOCKED | Tên trường khớp hoàn toàn; chỉ chưa khai báo kiểu và nullability. |
  | `adjudication_decisions` | BLOCKED | Runtime thiếu 9 trường, thừa 7 trường. |

- **Ma trận v2 là nền tốt nhưng đã lỗi thời** và mâu thuẫn với nguồn đã duyệt ở ba chỗ:
  1. Ma trận đề xuất `valid_from` non-null cho cả `claims` và `fact_versions`. Ontology 2.0 yêu cầu
     *"Keep valid_from = null when … date is unstated; never substitute evidence_observed_at for
     valid_from"*.
  2. Ma trận thiếu toàn bộ trường Ontology 2.0 đã có trong `schema.yaml` hiện hành: `event_stage`,
     `org_role`, `role_qualifier`, `tenure_cycle_id`, `release_edition_key`, `announced_at…`,
     `valid_from_inferred`.
  3. Luật chiếu sang snapshot của Ontology 2.0 dùng `assertion_status == ASSERTED`, nhưng trường
     này không có trong schema, runtime hay ma trận.
- **Fact của v3.1 không thể ánh xạ ngược sang hợp đồng mới.** Mục 8 có chi tiết:
  - `valid_from` bằng `evidence_observed_at` ở 1.784/1.803 dòng;
  - `source_id` chứa `body_variant_id`;
  - `source_url` có dạng `internal://…`;
  - `evidence_text_hash` là hash toàn bài;
  - `entity_map_version = v1_mock`.

  Vì vậy migration phải là `NEW_RUN_ONLY`: artifact v3.1 được giữ nguyên, không backfill.
- **Có 14 câu hỏi cần PI quyết (Q1–Q14, mục 7).** Ba câu cần quyết trước vì các câu khác phụ thuộc:
  - **Q5** (`valid_from` nullable);
  - **Q3/Q4** (lineage nguồn đơn trị hay đa trị);
  - **Q9** (quy tắc `LogicalFactID` có phiên bản).

## 2. Chuỗi bằng chứng → fact

```text
retrievals ──(source_id, raw_blob_sha256, final_url)──► raw_source_versions
    │                                                       ▲
    └─ retrieval_ids ─► document_memberships ─► body_variants
                                                    │
                       Stage 4.9 extraction ────────┘
                                │
           extracted_claims (mention thô, runtime) ──► claims (đã giải entity, public)
                                │                         │  ├─ claim_evidence (span, hash, normalization)
                                │                         │  └─ evidence_time_provenance (Stage 4.10)
                                └──► claim_provenance (mỗi đường nguồn: membership, source_version, retrieval)
                                                          │
                       Stage 4.11 adjudication_decisions ─┘ (candidate/supporting_claim_ids, accepted_into_kg_at)
                                │
                       Stage 4.12 fact_versions (append-only, supersedes chain)
                                │
                       kg_events ─► snapshot_boundaries ─► bitemporal snapshots (§4.17)
```

Mỗi mũi tên phải là khóa ngoại kiểm được. Các tập ID (`supporting_claim_ids`, `candidate_claim_ids`)
cần một phép kiểm khóa ngoại tường minh cho từng phần tử, vì audit hiện chỉ kiểm khóa ngoại đơn trị.

## 3. Ba trục thời gian và các đồng hồ

| Đồng hồ | Trục | Bảng lưu (đề xuất) | Sự kiện sinh ra | Null? | Không bao giờ được thay bằng |
|---|---|---|---|---|---|
| `valid_from`, `valid_to` | Hiệu lực trong thực tế | `claims`, `fact_versions` | Bằng chứng trong văn bản về thời điểm sự việc bắt đầu/kết thúc | Có, khi văn bản không nêu (Ontology 2.0) | `evidence_observed_at`, `published_at_declared`, `retrieved_at_real` |
| `announced_at…` | Thuộc tính sự kiện (`released_by` ANNOUNCED) | `claims` (`announced_at_extracted`), `fact_versions` (`announced_at`) | Bằng chứng về ngày công bố | Có | `valid_from` |
| `evidence_observed_at` | Quan sát bằng chứng (known-time khoa học) | `claims` + bằng chứng ở `evidence_time_provenance`; `fact_versions` | Artifact Stage 4.10 có căn cứ, độ tin cậy, proof | `claims`: có, kèm `evidence_time_basis = TIME_BASIS_UNVERIFIED` (Q2). `fact_versions`: không | `retrieved_at_real` (§4.10), ngày khai báo của nhà xuất bản |
| `accepted_into_kg_at` | Chấp nhận vào KG (known-time khoa học) | `fact_versions`, `adjudication_decisions` | Công thức C3-TEMPORAL-01 mục 4: thời điểm sớm nhất mà tập support và quyết định identity cần thiết đều khả dụng | Không | `adjudicated_at_real` |
| `retrieved_at_real` | Thu thập (kỹ thuật) | `retrievals`, `raw_source_versions`; `fact_versions` chỉ theo Q4 | Lượt fetch thực | Không | — |
| `adjudicated_at_real` | Kỹ thuật | `adjudication_decisions`, `fact_versions` | Lúc quyết định được ghi | Không | `accepted_into_kg_at` |
| `ingested_at_real` | Kỹ thuật | `fact_project_provenance` (theo ma trận v2), không nằm trong `fact_versions` | Lúc ghi vào store | Không | Mọi known-time |

Snapshot (§4.17) đọc `evidence_observed_at` và `accepted_into_kg_at` (đều `<= known_at`), rồi tới
`valid_from`/`valid_to` theo thứ tự của ST-01. ST-01 chưa được duyệt; thứ tự đề xuất là: lọc
`valid_from` → giải chuỗi supersession → tombstone → lọc hết hạn `valid_to`. Quy tắc cho
`valid_from = null` ở bước 2 hiện chưa có trong đặc tả (Q6).

## 4. Đối chiếu `claims`

Ký hiệu cột "Đề xuất 1.1": kiểu Arrow, `N` = non-null, `null` = cho phép null. Mọi mốc thời gian
dùng `string`: ISO-8601 có múi giờ, chuẩn hóa về UTC (cùng quy ước với ma trận v2).

### 4.1 Trường đã khai báo trong `schema.yaml`

| Trường public | Runtime hiện tại (`extracted_claims`) | Ma trận v2 | Đề xuất 1.1 | Ghi chú |
|---|---|---|---|---|
| `claim_id` | `claim_id` | string N | string N | Giữ quy tắc ID hiện tại của extractor. |
| `raw_source_id` | không có | string N, FK `raw_source_versions` | **bỏ khỏi `claims`** | 115/1.865 claim v3.1 nằm trên body variant có >1 locator. Lineage nguồn đi qua `claim_provenance` (đa trị). **Q3** |
| `subject_id` | không có (chỉ có `subject_mention`) | string N | string N | Cần giải entity theo Stage 4.8 có phiên bản. Entity chưa giải được thì đưa vào quarantine, không điền giá trị giả. |
| `relation_id` | không có (chỉ có `relation_name`) | string N | string N | Phải thuộc ontology theo `ontology_version` của dòng. |
| `object_id` | không có (chỉ có `object_mention`) | string null | string null | Bất biến: đúng một trong `object_id`/`object_value` khác null. **Q8** |
| `object_value` | không có | string null | string null | Ontology 2.0 không có quan hệ nào nhận literal, nên hiện luôn null. **Q8** |
| `scope` | không có | string N | **string null** | Chưa có nguồn nào định nghĩa. Cấm hằng giả như `"global"`. **Q8** |
| `evidence_span_start` | `evidence_span_start` | int64 N | int64 N | Offset theo code point trên body text đã chuẩn hóa. |
| `evidence_span_end` | `evidence_span_end` | int64 N | int64 N | `start < end`. |
| `evidence_text_hash` | `evidence_text_hash` | sha256 N | sha256 N, **hash của span** | v3.1: 1.865/1.865 bằng hash toàn bài. Mã hiện hành (`claims.py`) đã dùng hash span. **Q10** |
| `valid_from` | `valid_from_extracted` | string N | **string null** | Ontology 2.0 bắt buộc để null khi văn bản không nêu. v3.1 chỉ có 120/1.865 claim có giá trị. **Q5** |
| `valid_to` | `valid_to_extracted` | string null | string null | v3.1: 15/1.865. |
| `evidence_observed_at` | không có | string N | **string null** + căn cứ | Null chỉ được phép khi `evidence_time_basis = TIME_BASIS_UNVERIFIED`. **Q2** |
| `evidence_time_basis` | không có | string N | string N, enum | Enum theo luật Stage 4.10 đã duyệt, có giá trị `TIME_BASIS_UNVERIFIED`. **Q2** |
| `evidence_time_confidence` | không có | double null | double null | Null nếu chưa có hiệu chuẩn có phiên bản. Cấm hằng mặc định. |
| `valid_from_inferred` | `valid_from_inferred` | bool N | bool N | `True` chỉ khi có `valid_from` và căn cứ suy luận. Guard `acceptance_temporal.py:107` đã chặn trường hợp `True` mà null. |
| `event_stage` | `event_stage` (cột có, extractor không ghi) | — | string null, bắt buộc theo quan hệ | Bắt buộc cho `developed_by`, `released_by`. Xem phát hiện C3-F6. |
| `org_role` | `org_role` (không ghi) | — | string null, bắt buộc theo quan hệ | Bắt buộc cho `released_by`. |
| `role_qualifier` | `role_qualifier` (không ghi) | — | string null, bắt buộc theo quan hệ | Bắt buộc cho `is_CEO_of`. |
| `tenure_cycle_id` | `tenure_cycle_id` (không ghi) | — | string null, bắt buộc theo quan hệ | Bắt buộc cho `is_CEO_of`; nằm trong `logical_key`. |
| `release_edition_key` | `release_edition_key` (không ghi) | — | string null, bắt buộc theo quan hệ | Bắt buộc cho `released_by`; nằm trong `logical_key`. |
| `announced_at_extracted` | `announced_at_extracted` (không ghi) | — | string null | Tách khỏi `valid_from`. |
| `extractor_version` | không có | string N | string N | |
| `ontology_version` | `ontology_version` (cột có, extractor không ghi) | string N | string N | |
| `extraction_confidence` | không có | double null | double null | Cùng nguyên tắc với `evidence_time_confidence`. |

### 4.2 Trường đề xuất thêm vào `claims`

| Trường | Đề xuất | Lý do |
|---|---|---|
| `body_variant_id` | string N, FK `body_variants` | Đơn vị trích xuất thực sự. Ma trận v2 đặt ở `claim_evidence`; cũng chấp nhận được nếu `claim_evidence` 1-1 với `claims`. |
| `assertion_status` | string N, enum | Luật chiếu Ontology 2.0 cần trường này. **Q7** |
| `entity_map_version` | string N | `subject_id`/`object_id` là kết quả của entity mapping. Không ghi phiên bản mapping thì không kiểm được INV-02 ở mức claim. |

### 4.3 Trường runtime không nằm trong `claims`

| Trường runtime | Đề xuất |
|---|---|
| `source_id` (đang chứa ID nguồn, hoặc `body_variant_id` khi tra không được) | Bỏ. Nguồn nhà xuất bản đi qua `claim_provenance.publisher_source_id`. Xem C3-F2. |
| `subject_mention`, `relation_name`, `object_mention`, `is_negative`, `is_speculative` | Giữ trong `extracted_claims`, đăng ký như bảng phụ trợ (danh sách `runtime_auxiliary_tables_to_register` của ma trận v2). `claims` nhận giá trị đã giải và `assertion_status`. |
| `valid_from_extracted`, `valid_to_extracted` | Giữ trong `extracted_claims` (chuỗi gốc). `claims.valid_from`/`valid_to` là giá trị đã chuẩn hóa ở Stage 4.10. |

## 5. Đối chiếu `fact_versions`

### 5.1 Trường đã khai báo trong `schema.yaml`

| Trường public | Runtime / dataclass | Ma trận v2 | Đề xuất 1.1 | Ghi chú |
|---|---|---|---|---|
| `FactVersionID` | `fact_version_id` | string N (alias) | string N | Tên cột: **Q1** |
| `LogicalFactID` | `logical_fact_id` | string N (alias) | string N | Quy tắc có phiên bản: **Q9**. Tên cột: **Q1** |
| `subject_id` | `subject_id` | string N | string N | |
| `relation_id` | `relation_id` | string N | string N | |
| `object_id` | `object_id` | string null | string null | Bất biến như ở `claims`. **Q8** |
| `object_value` | không có | string null | string null | **Q8** |
| `scope` | không có | string N | **string null** | **Q8** |
| `valid_from` | `valid_from` | string N | **string null** | v3.1: 1.784/1.803 dòng bằng `evidence_observed_at` (C3-F1). **Q5** |
| `valid_to` | `valid_to` | string null | string null | Ngữ nghĩa theo ST-01: revision đóng đã hết hạn vẫn supersede các bản trước. **Q12** |
| `evidence_observed_at` | `evidence_observed_at` | string N | string N | Chỉ fact có thời điểm quan sát đã kiểm chứng mới vào store. |
| `accepted_into_kg_at` | không có | string N | string N | Chưa có producer. Adjudication đang chặn fail-closed (`adjudicate.py:129`). **Q14** |
| `retrieved_at_real` | không có | string N | string N theo Q4(b) | Đồng hồ kỹ thuật của support quyết định; snapshot không bao giờ dùng. **Q4** |
| `adjudicated_at_real` | không có | string N | string N | |
| `event_stage`, `org_role`, `role_qualifier`, `tenure_cycle_id`, `release_edition_key` | có trong runtime/dataclass | — | string null, bắt buộc theo quan hệ | Lấy từ claim; không suy diễn thêm ở bước adjudication. |
| `announced_at` | `announced_at` | — | string null | |
| `valid_from_inferred` | `valid_from_inferred` | — | bool N | |
| `supersedes_version_id` | `supersedes_version_id` | string null, FK tự tham chiếu | string null, FK `fact_versions` | Null chỉ khi `revision_type = creation`. |
| `revision_type` | `revision_type` | string N | string N, enum | v3.1 chỉ có `creation`. **Q12** |
| `source_id` | `source_id` (v3.1 chứa `body_variant_id`) | string N, FK `source_registry` | string N theo Q4(b) | C3-F2 |
| `url` | `source_url` (v3.1: `internal://…`) | string N (alias) | string N theo Q4(b) | URL cuối của nhà xuất bản, giữ nguyên URL replay Wayback. Tên cột: **Q1** |
| `raw_source_id` | không có | string N | string N theo Q4(b) | FK `raw_source_versions`. Chỉ trạng thái đủ điều kiện theo `acquisition_success_v2`. |
| `supporting_claim_ids` | `supporting_claim_ids` | list N | `list<string>` N, sắp xếp, không trùng, không rỗng | Kiểm khóa ngoại cho từng phần tử. |
| `extractor_version` | `extractor_version` (v3.1: `v1_local`) | string N | string N | |
| `entity_map_version` | `entity_map_version` (v3.1: `v1_mock`) | string N | string N, phải trỏ tới mapping có phiên bản thật | C3-F5 |
| `ontology_version` | không có trong runtime | string N | string N | |
| `adjudication_rule_version` | không có | string N | string N | |
| `confidence` | `confidence` (v3.1: hằng 0,9) | double null | double null | **Q13** |
| `adjudication_status` | `adjudication_status` (v3.1: `AUTO_ACCEPTED`) | string N | **thay bằng `decision_id`** hoặc enum | **Q12** |

### 5.2 Trường runtime/dataclass không có trong `schema.yaml`

| Trường | Hiện ở | Đề xuất |
|---|---|---|
| `evidence_span_start`, `evidence_span_end`, `evidence_text_hash` | runtime, dataclass | Bỏ khỏi `fact_versions`. Một fact gộp nhiều claim; span thuộc từng claim (`claim_evidence`). **Q11** |
| `ingested_at_real` | runtime, dataclass | Chuyển sang `fact_project_provenance` (ma trận v2). **Q11** |
| `temporal_status`, `evidence_time_basis`, `evidence_time_confidence`, `evidence_time_source` | chỉ dataclass | Thuộc claim/Stage 4.10, không đặt trong `fact_versions`. **Q11** |

### 5.3 Trường đề xuất thêm vào `fact_versions`

| Trường | Đề xuất | Lý do |
|---|---|---|
| `logical_fact_id_rule_version` | string N | §4 mục G yêu cầu version riêng cho quy tắc LogicalFactID. **Q9** |
| `assertion_status` | string N, enum | Cần cho luật chiếu sang snapshot. **Q7** |

## 6. Trường liên kết ở các bảng lân cận

| Bảng.trường | Hiện trạng | Đề xuất |
|---|---|---|
| `claim_provenance.*` | Tên khớp hoàn toàn | Khai báo kiểu: tất cả string N, `raw_blob_sha256` là sha256. Thêm khóa ngoại `publisher_source_id → source_registry` như ma trận v2. Chỉ nhận retrieval đủ điều kiện theo `acquisition_success_v2`. |
| `adjudication_decisions.LogicalFactID` | Runtime không có | Cùng tên và quy tắc với `fact_versions` (Q1, Q9). |
| `adjudication_decisions.candidate_claim_ids`, `supporting_claim_ids` | Runtime chỉ có `claim_id` đơn | `list<string>` N, kiểm khóa ngoại từng phần tử. |
| `adjudication_decisions.decision` | Runtime có `decision_type` | Enum §4.11: accept, reject, pending, correct, retract. |
| `adjudication_decisions.accepted_into_kg_at` | Không có | string null: null với reject/pending; N với accept/correct/retract. |
| `adjudication_decisions.adjudicated_at_real`, `adjudication_rule_version`, `acceptance_basis`, `reviewer_provenance` | Runtime có `evaluated_at_real`, `rule_id`, `decider`, `reason` | Ánh xạ một-một cần PI xác nhận. Ví dụ `rule_id` không nhất thiết là `adjudication_rule_version`. |

## 7. Câu hỏi cho PI

Mỗi câu ghi phương án và khuyến nghị. "Phụ thuộc" nêu điều phải chốt trước.

**Q1 · Tên cột định danh.**
- (a) Giữ `FactVersionID`/`LogicalFactID`/`url` của `schema.yaml`, kèm lớp ánh xạ serializer từ tên
  runtime (ma trận v2).
- (b) Đổi tên có phiên bản sang `fact_version_id`/`logical_fact_id`/`source_url` trong schema 1.1.
- *Khuyến nghị (b).* Mọi cột khác, runtime, dataclass, test và materializer Neo4j đều dùng
  snake_case. Lớp alias là chỗ dễ sinh lỗi im lặng, và C3 package mục 1 đã cấm alias ngầm.

**Q2 · Thời gian Stage 4.10 trong `claims`.**
- (a) `claims` giữ `evidence_observed_at` (null được), `evidence_time_basis` (N, enum có
  `TIME_BASIS_UNVERIFIED`) và `evidence_time_confidence`. Proof nằm ở `evidence_time_provenance`
  (1-1 theo `claim_id`).
- (b) `evidence_observed_at` N; claim chưa có căn cứ thì chuyển sang `extraction_quarantine`.
- *Khuyến nghị (a).* §4.10 yêu cầu "ghi reason; eligibility flag; không im lặng fabricate".
  C6-SUPPORT-01 yêu cầu mọi claim đều có quyết định. Claim chưa có căn cứ thời gian sẽ thành
  `pending` ở adjudication.
- *Trạng thái phê duyệt (2026-11-30):* **PI APPROVED Q2(a)**
  (`c3_q2_stage410_temporal_evidence_approval_20261130`, `NEW_RUN_ONLY`, phạm vi hợp đồng
  artifact + fixture Stage 4.10; giữ nguyên guard `_approved_temporal_inputs()` tại
  `src/kg_pipeline/adjudicate.py`, giữ nguyên `data/evolving_kg_downstream_v3_1` và các gói ứng
  viên đã khóa `m1_acceptance_design_v2` / `m1_acceptance_design_v3`):
  - Giữ toàn bộ `claim_id` 1-1 từ đầu vào sang 3 đầu ra Stage 4.10: `claims_temporal.parquet`,
    `evidence_time_provenance.parquet` (1-1 theo `claim_id`, PK `claim_id`, FK tới
    `claims_temporal.claim_id`) và `temporal_extraction_audit.csv`, cùng gắn `run_id`,
    `input_claims_sha256`, `temporal_policy_sha256` và `temporal_rule_version`.
  - Chỉ ghi `evidence_observed_at` (bắt buộc có múi giờ) khi có bản lưu lịch sử hoặc bản sửa đổi
    công khai với định danh bản ghi và liên kết hash khớp đúng phiên bản nội dung chứa claim
    (với bản lưu lịch sử, dùng thời điểm capture thực tế). Confidence được suy ra từ quy tắc phân
    bậc có phiên bản trong policy theo `basis` được duyệt; không bao giờ thay bằng hằng mặc định
    (như `0.9`).
  - Claim chỉ có ngày tự khai của báo (`published_at_declared`), ngày sự kiện (`valid_from`),
    thời điểm yêu cầu archive replay hoặc thời điểm crawl hiện tại (`retrieved_at_real`): vẫn giữ
    claim, đặt `evidence_observed_at = null`, `evidence_time_basis = TIME_BASIS_UNVERIFIED`,
    `evidence_time_confidence = null`, `temporal_eligible = false` và `temporal_reason_code` tường
    minh.
  - Claim nhiều đường provenance (`claim_provenance`) hoặc nhiều phiên bản cùng URL: chỉ bằng chứng
    khớp đúng phiên bản nội dung (`source_version_id` / `body_sha256`) thực sự chứa claim mới đủ
    điều kiện, và `evidence_time_provenance` phải truy vết đích danh `winning_provenance_id`,
    `source_version_id`, `retrieval_id`, `proof_id`/`proof_path` và `body_sha256`.
  - Lỗi toàn vẹn bằng chứng: artifact/proof khai đã xác minh (`evidence_time_basis !=
    TIME_BASIS_UNVERIFIED`) nhưng thiếu `proof_path`/`proof_ref`, thiếu file, sai `proof_sha256`,
    sai `body_sha256` nội dung, trỏ sang bài/phiên bản khác, hoặc timestamp naive thiếu múi giờ →
    **DỪNG xác thực artifact fail-closed**.
- *Phụ thuộc:* kết hợp C6-SUPPORT-01 ở Stage 4.11 trước khi xem xét mở `_approved_temporal_inputs()`.

**Q3 · `claims.raw_source_id` đơn trị.**
- (a) Bỏ khỏi `claims`; lineage nguồn chỉ qua `claim_provenance`.
- (b) Mỗi đường provenance là một claim riêng (`claim_id` chứa `raw_source_id`).
- (c) Giữ đơn trị với một quy tắc chọn đại diện.
- *Khuyến nghị (a).* Dữ liệu v3.1 có 353 body variant ứng với nhiều locator, và 115 claim nằm trên
  chúng. Phương án (b) nhân bản claim. Phương án (c) làm mất đường nguồn.
- *Trạng thái phê duyệt (2026-11-30):* **PI APPROVED Q3(a)** (ghi cùng chuỗi quyết định nguồn &
  chấp nhận `c3_q3_q4_q14_provenance_and_acceptance_rule_20261130`). Giữ toàn bộ đường dẫn về
  nguồn qua `claim_provenance`; bỏ `raw_source_id` đơn trị khỏi `claims` ở schema đồng bộ `NEW_RUN_ONLY`.
  *Căn cứ phê duyệt: PI phê duyệt trực tiếp trong phiên; chưa có bằng chứng ký/duyệt độc lập ngoài
  phiên (đối soát `decisions/decision_log.jsonl` dòng 44: `support_revision.md` khớp SHA-256;
  riêng `temporal_sha256` ghi 62 ký tự hex nên không khớp SHA-256 thật của `temporal.md` trên disk
  và `m1_acceptance_design_v2/manifest.json`).*

**Q4 · Lineage nguồn đơn trị trong `fact_versions`** (`source_id`, `url`, `raw_source_id`,
`retrieved_at_real`).
- (a) Bỏ; dựng lineage qua `supporting_claim_ids → claim_provenance`.
- (b) Định nghĩa là "support quyết định": support có thời điểm quan sát xác lập
  `accepted_into_kg_at` theo C3-TEMPORAL-01 mục 4. Khi hòa, chọn `retrieval_id` nhỏ nhất.
- (c) Đổi sang cột list.
- *Khuyến nghị (b).* §4.12 đòi "source lineage" ngay trong FactVersion. (b) cho một giá trị
  xác định, gắn với đồng hồ chấp nhận; đường nguồn đầy đủ vẫn nằm ở `claim_provenance`.
- *Phụ thuộc:* Q14, C6-SUPPORT-01.
- *Trạng thái phê duyệt (2026-11-30):* **PI APPROVED Q4(b)** (`c3_q3_q4_q14_provenance_and_acceptance_rule_20261130`,
  đối chiếu `support_revision.md` / `C6-SUPPORT-01` và `temporal.md` / `C3-TEMPORAL-01`). Đường dẫn nguồn
  đầy đủ giữ ở `claim_provenance`; nguồn đại diện trên `fact_versions` lấy từ bằng chứng quyết định
  thời điểm đủ điều kiện `accepted_into_kg_at` (tie-breaker `retrieval_id` nhỏ nhất). `adjudicate.py`
  vẫn giữ nguyên guard fail-closed cho tới khi có luật bằng chứng được duyệt và đầu ra Stage 4.10.
  *Căn cứ phê duyệt: PI phê duyệt trực tiếp trong phiên; chưa có bằng chứng ký/duyệt độc lập ngoài
  phiên (đối soát `decisions/decision_log.jsonl` dòng 44: `support_revision.md` khớp SHA-256;
  riêng `temporal_sha256` ghi 62 ký tự hex nên không khớp SHA-256 thật của `temporal.md` trên disk
  và `m1_acceptance_design_v2/manifest.json`).*
- *Quyết định áp dụng cho fixture và hợp đồng (`C3-Q4-01 · HIGH · ĐÃ QUYẾT ĐỊNH THEO ỦY QUYỀN`):*
  - **Vấn đề phát hiện:** Khi mọi bằng chứng nguồn cần thiết đã quan sát sớm hơn nhưng quyết định ánh xạ
    thực thể bắt buộc đến muộn hơn (ví dụ nguồn quan sát `01/05`, ánh xạ thực thể khả dụng `03/05`,
    không có nguồn mới `03/05`), `select_decisive_fact_support()` trước Bước 3
    kiểm tra `evidence_observed_at == acceptance_time` nên báo lỗi `ContractError` ngay cả với đầu vào hợp lệ.
  - **Phương án Q4 hẹp đã chọn cho `src/kg_pipeline/adjudication.py`:**
    1. *Miền chọn giới hạn đúng tập bằng chứng thực sự cần để chấp nhận fact (`sufficient_support_claim_ids`):*
       chỉ xét các support thuộc tập đủ điều kiện đã xác lập quyết định chấp nhận; cấm chọn tùy ý trong mọi
       nguồn có `evidence_observed_at <= accepted_into_kg_at` (tránh chọn nhầm nguồn phụ/không độc lập,
       chẳng hạn một nguồn `02/05` không góp phần xác lập fact).
    2. *Quy tắc chọn đại diện trong tập đó:* lấy support có `evidence_observed_at` muộn nhất trong tập bằng
       chứng thực sự cần; nếu hòa `evidence_observed_at`, chọn `retrieval_id` nhỏ nhất (hòa tiếp theo
       `provenance_id` để tất định).
    3. *Giữ nguyên mốc nguồn thực và tách khỏi `accepted_into_kg_at`:* các trường nguồn đơn trị ghi vào
       `fact_versions` (`source_id`, `url`, `raw_source_id`, `retrieved_at_real`, `evidence_observed_at`)
       **giữ nguyên mốc thực của nguồn được chọn (`01/05`)**, tuyệt đối không ghi đè thành `03/05`; toàn bộ
       đường dẫn nguồn tiếp tục giữ nguyên trong `claim_provenance`.
    4. *Ghi nhận quyết định ánh xạ làm fact đủ điều kiện tại `03/05`:* quyết định mapping bắt buộc
       (`entity_mapping_id`, `mapping_available_at = 03/05`, `availability_basis_ref`) phải được ghi/liên kết
       trong quyết định adjudication và lineage mapping của fact để giải trình độc lập vì sao
       `accepted_into_kg_at = 03/05 > max(evidence_observed_at)`.
    5. *Điều kiện bảo toàn fail-closed của giao diện hàm (áp dụng theo quyết định ngày 30/11):* để giữ nguyên kiểm tra
       chặn `acceptance_time` vô căn cứ tại `tests/kg_pipeline/test_c3_contract_temporal.py` (nơi truyền
       `acceptance_time = 2025-06-01` [`01/06/2025`] khi chỉ có nguồn tối đa `2025-05-04` [`04/05/2025`] và không có
       mapping `2025-06-01`), hàm `select_decisive_fact_support()` nhận chữ ký:
       `select_decisive_fact_support(supports, *, acceptance_time, mappings=None, sufficient_claim_ids=None, required_mapping_ids=None)`.
       Quy tắc fail-closed đề xuất:
       - Nếu truyền `sufficient_claim_ids`: phải khác rỗng, mọi `claim_id` trong tập này phải có ít nhất một
         bản ghi trong `supports` với `evidence_observed_at <= acceptance_time`; các bản ghi thuộc claim ngoài
         `sufficient_claim_ids` bị loại khỏi miền xét (tránh chọn nhầm nguồn phụ `02/05` hoặc nguồn sau chấp nhận);
         nếu một claim trong `sufficient_claim_ids` có nhiều đường provenance (ví dụ re-crawl muộn hơn
         `acceptance_time`), chỉ xét các đường có `evidence_observed_at <= acceptance_time`.
       - Nếu không truyền `sufficient_claim_ids`: mọi bản ghi trong `supports` phải có `evidence_observed_at <= acceptance_time`.
       - Khi `max(contributing_supports.evidence_observed_at) < acceptance_time`: bắt buộc phải truyền `mappings`
         khác rỗng; nếu có `required_mapping_ids` thì mọi ID phải có mặt trong `mappings` và chỉ xét tập mapping
         bắt buộc đó (tránh lấy nhầm mapping không liên quan). Mỗi bản ghi mapping (`dict` hoặc `EntityMappingVersion`)
         phải có `entity_mapping_id` khác rỗng, `mapping_available_at` có múi giờ, và bằng chứng khả dụng
         (`availability_basis_ref` hoặc `mapping_basis`) khác rỗng, đồng thời `max(required_mappings.mapping_available_at) <= acceptance_time`.
       - Phải thỏa `max(max(contributing_supports.evidence_observed_at), max(required_mappings.mapping_available_at)) == acceptance_time`;
         nếu không (bao gồm ca truyền `mappings=None` với `acceptance_time = 2025-06-01`), phải báo lỗi `ContractError`.
       - Bước 3 đã cập nhật `select_decisive_fact_support()`, cập nhật lời gọi trong
         `test_c3_q4_01_...` sang truyền `mappings=q14_mappings, sufficient_claim_ids=["c_may01"]` (giữ nguyên
         assert `mappings=None` fail-closed tại dòng 626), và kiểm thử đủ 3 tình huống: nguồn đến cuối cùng,
         mapping đến cuối cùng, và hai nguồn hòa thời gian (kèm ca loại nguồn không góp phần).
  - **Bước 3:** Codex đã chọn quy tắc trên theo ủy quyền trực tiếp của người dùng và ghi quyết định `c3_q4_01_mapping_late_support_selection_20261130`. Guard production tiếp tục chặn tới khi có C6-SUPPORT-01 và đầu ra Stage 4.10.

**Q5 · `valid_from` nullable.**
- (a) Nullable ở cả `claims` và `fact_versions`; `valid_from_inferred = True` chỉ khi có giá trị và
  căn cứ.
- (b) Non-null như ma trận v2.
- *Khuyến nghị (a).* Đây là yêu cầu của Ontology 2.0, đã được duyệt qua AMEND-2026-003. Chọn (b)
  sẽ buộc phải điền giá trị giả, chính là lỗi C3-F1.
- *Trạng thái phê duyệt (2026-11-30):* **PI APPROVED Q5(a)** (quyết định nối tiếp
  `c3_q5_valid_from_nullable_approval_20261130` trong `decisions/decision_log.jsonl`).
  Phạm vi `claims → fact_versions` (phân biệt trường đầu vào `valid_from_extracted` với trường
  đầu ra `valid_from`), dẫn Ontology 2.0 (`config/ontology.yaml`, `AMEND-2026-003`) và chỉ áp
  dụng `NEW_RUN_ONLY`. Thiếu ngày bắt đầu thì giữ `evidence_observed_at` + dẫn chứng, đặt
  `valid_from = null`, `valid_from_inferred = false` (không lấy `evidence_observed_at`/ngày
  đăng báo thay cho `valid_from`; truy vấn về việc nhiệm kỳ đã bắt đầu ở mốc trả `UNKNOWN`).
  Tổ hợp `valid_from = null` kèm `valid_from_inferred = true` bị chặn fail-closed. `Q4`, `Q9`,
  `Q14` tiếp tục là các quyết định riêng; `data/evolving_kg_downstream_v3_1` giữ nguyên bất biến.
  *Căn cứ phê duyệt: PI phê duyệt trực tiếp trong phiên; chưa có bằng chứng ký/duyệt độc lập ngoài
  phiên (dòng 43 ghi nhận thông số binding mà không neo SHA-256 file cụ thể).*
- *Cách đồng bộ:* gói `m1_acceptance_design_v2` là artifact bất biến. Gói này do
  `scripts/prepare_m1_acceptance_package.py` sinh bằng `write_yaml_immutable`, `manifest.json` neo
  hash từng tệp, và `acceptance_runner.py` cùng `test_typed_contract_audit.py` đọc trực tiếp
  `schema_1_1_candidate.yaml`. Vì vậy không sửa tay v2. Sinh gói mới `m1_acceptance_design_v3` gồm
  `valid_from` nullable ở `claims` và `fact_versions`, cùng các trường Ontology 2.0 đang thiếu;
  giữ nguyên `assertion_status` chờ Q7 được chốt.

**Q6 · `valid_from = null` ở bước 2 của snapshot.**
- (a) Áp đúng luật chiếu theo từng quan hệ của Ontology 2.0. `developed_by`/`released_by` được qua
  khi `event_stage = COMPLETED`, đúng điều kiện `org_role`, và `evidence_observed_at <= T`.
  `is_CEO_of` trả `UNKNOWN` cho câu hỏi đương nhiệm. Quan hệ không có luật thì loại, kèm lý do.
- (b) Loại mọi fact có `valid_from` null.
- *Khuyến nghị (a)*, ghi vào §4.17 và version của snapshot builder.
- *Phụ thuộc:* ST-01.

**Q7 · `assertion_status`.**
- Đề xuất enum `ASSERTED` / `NEGATED` / `HEDGED`, suy ra tất định từ `is_negative` /
  `is_speculative`. Cả hai cùng `True` thì chặn.
- Cần PI chốt tên giá trị và việc dùng trường này trong luật chiếu.
- *Khuyến nghị:* thêm vào cả `claims` và `fact_versions`.
- *Trạng thái phê duyệt (2026-11-30):* **PI APPROVED Q7** (`c3_q7_assertion_status_approval_20261130`, phạm vi `NEW_RUN_ONLY`):
  - **Giá trị hợp lệ & lưu trữ:** Duyệt đúng ba giá trị `ASSERTED`, `NEGATED`, `HEDGED`, lưu cột `assertion_status` trên cả `claims` (`extracted_claims`) và `fact_versions` của các run mới.
  - **Bảng chân trị tất định từ hai cờ Boolean tường minh (`type(flag) is bool`, cấm dùng `bool(...)` và cấm mặc định `False`):**
    - `is_negative=false`, `is_speculative=false` → `ASSERTED`;
    - `is_negative=true`, `is_speculative=false` → `NEGATED`;
    - `is_negative=false`, `is_speculative=true` → `HEDGED`;
    - `is_negative=true`, `is_speculative=true` → **chặn** do tổ hợp mâu thuẫn;
    - **thiếu, `null`, hoặc sai kiểu** ở một trong hai cờ (ví dụ chuỗi `"false"`) → **ghi lý do và chặn auto-accept** (không tự điền `false`). Nếu đầu vào cũng cung cấp `assertion_status`, giá trị đó phải thuộc enum trên và khớp chính xác với hai cờ.
  - **Ngữ nghĩa chiếu & revision:** `ASSERTED` nghĩa là nguồn khẳng định mệnh đề; để tạo cạnh KGE dương vẫn phải qua C6, kiểm tra thời gian và luật chiếu riêng từng quan hệ (ví dụ `released_by` với `ASSERTED` + `ANNOUNCED` vẫn không tạo cạnh phát hành hoàn tất). `NEGATED` và `HEDGED` phải giữ được claim cùng dẫn chứng; `NEGATED` không tự động thu hồi fact cũ (revision phải có đúng cha trên cùng `LogicalFactID` và căn cứ theo `S4`).
  - **Xử lý artifact cũ & gói khóa:** `data/evolving_kg_downstream_v3_1/` và các gói ứng viên đã khóa (`m1_acceptance_design_v2`, `m1_acceptance_design_v3`) **giữ nguyên bất biến từng byte**. Artifact lịch sử thiếu `assertion_status` hoặc thiếu cờ Boolean tường minh không được tự động suy thành `ASSERTED` hay qua auto-accept ở run mới.
  *Căn cứ phê duyệt: PI phê duyệt trực tiếp trong phiên; chưa có bằng chứng ký/duyệt độc lập ngoài phiên.*

**Q8 · `scope` và `object_value`.**
- (a) Bỏ khỏi hợp đồng 1.1 cho tới khi ontology định nghĩa.
- (b) Giữ, cho phép null, kèm bất biến: `scope` phải null nếu ontology của dòng không khai báo khóa
  scope; đúng một trong `object_id`/`object_value` khác null.
- (c) Định nghĩa `scope` ngay bây giờ.
- *Khuyến nghị (b).* §4.9, §4.11 và §4.12 đều nêu "object/value" và "scope", nên không bỏ. Nhưng
  cũng không được tự chế giá trị. Vai trò ngữ cảnh hiện do `release_edition_key` và
  `tenure_cycle_id` trong `logical_key` đảm nhận.

**Q9 · Quy tắc `LogicalFactID`.**
- Đề xuất `LogicalFactID` = SHA-256 có tiền tố trên
  `(logical_fact_id_rule_version, relation_id, các giá trị logical_key theo đúng thứ tự trong ontology)`.
- `logical_key` lấy theo từng quan hệ trong Ontology 2.0, ví dụ thêm `release_edition_key` cho
  `released_by` và `tenure_cycle_id` cho `is_CEO_of`.
- Quan hệ đối xứng (`partners_with`, `symmetric: true`) phải sắp hai đầu mút theo thứ tự chuẩn
  trước khi băm.
- Thêm cột `logical_fact_id_rule_version`.
- Đổi ontology hoặc quy tắc là một migration ngữ nghĩa, không giữ ID cũ (C4-IDENTITY-01).
- *Phụ thuộc:* C4-IDENTITY-01.
- *Trạng thái phê duyệt (2026-11-30):* **PI APPROVED Q9** (quyết định riêng
  `c3_q9_logical_fact_id_rule_v2_approval_20261130`, dùng `config/ontology.yaml` v2.0 và
  `docs/audit/m1_acceptance_design_v2/identity.md` / `C4-IDENTITY-01`). Phiên bản quy tắc mặc định
  cho run mới: `logical_fact_id_v2`, chuẩn hóa cặp đầu mút cho quan hệ `symmetric: true`, gắn tiền tố
  phiên bản quy tắc (`{rule_version}__{sha256[:24]}`), và ghi `logical_fact_id_rule_version` trên
  `fact_versions` (`NEW_RUN_ONLY`).
  *Căn cứ phê duyệt: PI phê duyệt trực tiếp trong phiên; chưa có bằng chứng ký/duyệt độc lập ngoài
  phiên (đối soát `decisions/decision_log.jsonl` dòng 45: `config/ontology.yaml` và `identity.md`
  đều khớp SHA-256 trên disk).*

**Q10 · Định nghĩa `evidence_text_hash`.** SHA-256 của đúng lát cắt code point
`[evidence_span_start, evidence_span_end)` trên body text đã chuẩn hóa theo
`normalization_version`. Đây là cách `claims.py` hiện làm. *Khuyến nghị:* chốt định nghĩa này và
nâng phiên bản hợp đồng, vì v3.1 dùng hash toàn bài dưới cùng `ticket_a_v1` (C3-F3).

**Q11 · Trường runtime thừa trong `fact_versions`.** *Khuyến nghị:*
- bỏ span và hash khỏi `fact_versions`;
- chuyển `ingested_at_real` sang `fact_project_provenance`;
- không đưa `temporal_status` và nhóm `evidence_time_*` của dataclass vào `fact_versions`.

**Q12 · `revision_type`, `adjudication_status` và ST-01.**
- Đề xuất `revision_type ∈ {creation, correction, closure, retraction}`:
  - `closure` là revision đặt `valid_to`; theo ST-01, nó vẫn supersede các bản trước sau khi hết hạn;
  - `retraction` là tombstone, không phải xóa.
- `fact_versions` chỉ nhận quyết định `accept`, `correct`, `retract`. `reject` và `pending` chỉ nằm
  ở `adjudication_decisions`.
- *Khuyến nghị:* thay `adjudication_status` bằng `decision_id` (khóa ngoại tới
  `adjudication_decisions`) để tránh hai nguồn sự thật.
- *Phụ thuộc:* ST-01.

**Q13 · `confidence`.**
- (a) Nullable; chỉ có giá trị khi một quy trình hiệu chuẩn có phiên bản sinh ra.
- (b) Bỏ cho tới khi có hiệu chuẩn.
- *Khuyến nghị (a).* Hằng 0,9 như v3.1 là giá trị giả; C3-TEMPORAL-01 đã nêu đây là ví dụ không
  hợp lệ.

**Q14 · Producer của `accepted_into_kg_at`.** Duyệt công thức C3-TEMPORAL-01 mục 4: thời điểm sớm
nhất mà tập support và quyết định identity mà luật cần đều quan sát được; không lùi về nguồn sớm
nhất; không lấy ngày máy chạy review.
- *Phụ thuộc:* C6-SUPPORT-01 (luật support theo từng quan hệ) và artifact Stage 4.10.
- Guard fail-closed hiện tại ở `adjudicate.py` giữ nguyên cho tới khi có cả hai.
- *Trạng thái phê duyệt (2026-11-30):* **PI APPROVED công thức Q14 (kèm Q3/Q4)**
  (`c3_q3_q4_q14_provenance_and_acceptance_rule_20261130`), giữ nguyên guard fail-closed ở
  `src/kg_pipeline/adjudicate.py` (`_approved_temporal_inputs`) cho tới khi chốt luật
  `C6-SUPPORT-01` theo từng quan hệ và có đầu ra Stage 4.10. Phần bổ sung hẹp `C3-Q4-01` cho ca
  mapping đến muộn hơn mọi nguồn được nêu ngay dưới đây và liên kết với §Q4 ở trên (đã duyệt theo ủy quyền, phạm vi fixture).
  *Căn cứ phê duyệt: PI phê duyệt trực tiếp trong phiên; chưa có bằng chứng ký/duyệt độc lập ngoài
  phiên (đối soát `decisions/decision_log.jsonl` dòng 44: `support_revision.md` khớp SHA-256;
  riêng `temporal_sha256` ghi 62 ký tự hex nên không khớp SHA-256 thật của `temporal.md` trên disk
  và `m1_acceptance_design_v2/manifest.json`).*
- *Làm rõ `C3-Q4-01` theo quyết định được ủy quyền ngày 30/11:*
  - Q14 tiếp tục xác định `accepted_into_kg_at = max(max(required_supports.evidence_observed_at), max(required_mappings.mapping_available_at))`
    trên **cả tập bằng chứng cần thiết lẫn các quyết định ánh xạ thực thể bắt buộc**.
  - Trong ca mapping đến muộn hơn mọi nguồn (nguồn `01/05`, ánh xạ bắt buộc khả dụng `03/05`, không có
    nguồn mới `03/05`): `accepted_into_kg_at` **giữ nguyên là `03/05`** (tuyệt đối không lùi về `01/05`),
    fact **chưa đủ điều kiện ở cutoff `02/05`**, nguồn `01/05` vẫn mang `evidence_observed_at = 01/05`,
    và quyết định ánh xạ `03/05` được ghi nhận cùng quyết định adjudication.
  - Việc chọn nguồn đại diện đơn trị trên `fact_versions` tách khỏi giả định "tồn tại một nguồn có
    `evidence_observed_at == accepted_into_kg_at`" và tuân theo quy tắc hẹp đề xuất tại §Q4 ở trên
    (trong tập bằng chứng thực sự cần để chấp nhận fact, lấy `max(evidence_observed_at)`, hòa lấy
    `retrieval_id` nhỏ nhất) sau khi PI phê duyệt; guard `_approved_temporal_inputs()` tại
    `src/kg_pipeline/adjudicate.py:130` giữ nguyên không đổi.

## 8. Phát hiện kèm theo

**C3-F1 · HIGH · `valid_from` bị thay bằng thời điểm quan sát trong v3.1.**
- *Thành phần:* `data/evolving_kg_downstream_v3_1/tables/fact_versions.parquet`,
  `extracted_claims.parquet`.
- *Kỳ vọng:* tách ba trục thời gian (AGENTS §3.3); Ontology 2.0 `missing_date_rule`.
- *Thực tế:* `valid_from == evidence_observed_at` ở 1.784/1.803 dòng, trong khi chỉ 120/1.865 claim
  có `valid_from_extracted`.
- *Tái lập:* so sánh hai cột trong bảng.
- *Nguyên nhân:* giả thuyết, chưa xác nhận: producer lịch sử điền `valid_from` từ thời điểm quan sát
  khi thiếu. Mã adjudication hiện hành không sinh được fact vì đang chặn ở đồng hồ thời gian.
- *Sửa:* không backfill v3.1; run mới tuân Q5.
- *Test:* claim có `valid_from` null phải cho fact có `valid_from` null.

**C3-F2 · HIGH · `source_id`/`source_url` mang nghĩa sai và fail-open.**
- *Thành phần:* `src/kg_pipeline/extract.py:216`; các bảng v3.1.
- *Thực tế:*
  - v3.1 ghi `body_variant_id` vào `source_id` và `internal://bodyvariant_…` vào `source_url`;
  - mã hiện hành vẫn dùng `body_to_source.get(bv, bv)`, tức quay về `body_variant_id` khi không tra
    được nguồn;
  - mã chọn nguồn của retrieval đầu tiên trong danh sách, nên với body variant có nhiều nguồn thì
    lựa chọn là tùy ý.
- *Sửa:* chặn fail-closed khi không có retrieval đủ điều kiện; lineage theo Q3/Q4.
- *Test:* body variant không có retrieval đủ điều kiện phải bị chặn, không được ghi ID giả vào
  `source_id`.

**C3-F3 · MEDIUM · Ngữ nghĩa `evidence_text_hash` đổi mà không đổi phiên bản.**
- *Thực tế:* v3.1 là hash toàn bài (1.865/1.865); mã hiện hành băm span. Cả hai đều mang
  `schema_version = ticket_a_v1`, nên không phân biệt được artifact theo phiên bản.
- *Sửa:* nâng phiên bản hợp đồng cùng schema 1.1 (Q10).

**C3-F4 · HIGH · Giá trị giả trên đường production** (AGENTS §4.3). **IMPLEMENTED / TESTED.**
- *Thành phần:* `src/kg_pipeline/snapshot_runner.py` (đoạn dựng lại provenance trong `run_snapshot`).
- *Thực tế trước khi sửa:* thiếu span thì dùng `0`, end không hợp lệ thì thành `start + 1`
  (span `[0,1)`), thiếu hash thì dùng `"a" * 64`, thiếu `body_variant_id` thì dùng `""`. Giá trị này
  không được ghi ra bảng, nhưng che dữ liệu thiếu: snapshot vẫn hoàn tất.
- *Tái hiện:* test `test_snapshot_runner_rejects_supporting_claim_without_real_evidence` (7 ca) chạy
  trên mã cũ cho 6 ca "DID NOT RAISE". Ca thiếu `body_variant_id` bị chặn một cách tình cờ ở
  resolver, bằng lỗi không kế thừa `ValueError` và không nêu tên trường.
- *Sửa:* hàm `_claim_for_provenance` dựng claim đúng từ giá trị đã lưu. Thiếu `body_variant_id`,
  `evidence_text_hash`, `evidence_span_start` hoặc `evidence_span_end`, hash giữ chỗ, hay span rỗng
  hoặc đảo chiều đều dừng với `ValueError` nêu `claim_id` và trường lỗi, trước khi ghi bất kỳ artifact
  nào. Quy tắc kiểm giống quy tắc đang áp cho dòng `fact_versions`.
- *Kiểm chứng:* `tests/kg_pipeline`, `tests/scientific`, `tests/temporal`: 427 passed;
  `ruff check .` sạch. Chưa chạy trên artifact thật.

**C3-F7 · MEDIUM · Bản ghi support giả khi `provenance_map` vắng.**
- *Thành phần:* `src/temporal/snapshot.py:771-786` (`build_snapshot_edges_and_support`).
- *Thực tế:* khi `provenance_map is None`, hàm tự tạo `raw_blob_sha256 = "0" * 64` (khi hash không
  dài 64 ký tự), `claim_id = claim_{fact_version_id}` (khi fact không có claim hỗ trợ),
  `provenance_id = prov_{claim_id}`, và lấy `source_id` của fact làm `source_version_id`.
- *Phạm vi:* `run_snapshot` của production luôn truyền `provenance_map`, nên đường này không ghi ra
  artifact production. Nó được dùng bởi truy vấn Q2 về CEO đương nhiệm (`snapshot.py:986`, bỏ qua bản
  ghi support), `scripts/v4_stage7_dev_replay.py` và các test trong `tests/scientific/`.
- *Sửa đề xuất:* khi không có `provenance_map`, không phát bản ghi support (hoặc dừng nếu người gọi
  yêu cầu support), thay vì tạo bản ghi giả. Cần rà dev replay v4 và test scientific trước khi đổi.
- *Trạng thái:* chưa sửa trong lượt C3-F4 để không đổi hành vi dev replay ngoài phạm vi.

**C3-F5 · MEDIUM · Phiên bản pipeline giữ chỗ trong v3.1.**
- `entity_map_version = v1_mock`, `extractor_version = v1_local`, `confidence = 0.9` ở mọi dòng,
  `adjudication_status = AUTO_ACCEPTED` ở mọi dòng, và chỉ một giá trị `ingested_at_real`.
- Fact v3.1 vì vậy không thể chứng nhận; củng cố quyết định `NEW_RUN_ONLY`.

**C3-F6 · MEDIUM · Extractor hiện hành không ghi trường Ontology 2.0.**
- *Thành phần:* `src/kg_pipeline/claims.py:180-193`, `src/kg_pipeline/extract.py:217-232`.
- *Thực tế:* `ClaimCandidate` và dòng `extracted_claims` không nhận `event_stage`, `org_role`,
  `role_qualifier`, `tenure_cycle_id`, `release_edition_key`, `announced_at_extracted`,
  `valid_from_inferred` hay `ontology_version`, dù các cột đã có trong schema runtime.
- *Ảnh hưởng:* các thuộc tính bắt buộc của `released_by` và `is_CEO_of` không thể thỏa.
- *Sửa:* extractor ghi đủ theo ontology của dòng.
- *Test:* claim `released_by` thiếu `release_edition_key` bị chặn.

## 9. Migration và thứ tự triển khai

1. **Đã xong:** S44-V31-002 (`acquisition_success_v2`), ST-01 (`st_01_supersession_before_valid_to_approval_20261128`), Q5(a) (`c3_q5_valid_from_nullable_approval_20261130` + gói ứng viên `m1_acceptance_design_v3`), Q3(a)/Q4(b)/Q14 khung hướng nguồn & chấp nhận (`c3_q3_q4_q14_provenance_and_acceptance_rule_20261130`, giữ nguyên guard fail-closed ở `adjudicate.py`; phần làm rõ hẹp `C3-Q4-01` cho ca mapping đến muộn đã được triển khai và kiểm thử ở mức fixture), và Q9 (`c3_q9_logical_fact_id_rule_v2_approval_20261130`, `logical_fact_id_v2` + chuẩn hóa đối xứng `partners_with` + cột `logical_fact_id_rule_version`).
2. Còn phải chốt tiếp: C3-TEMPORAL-01 (Q2 còn lại và artifact Stage 4.10), C4-IDENTITY-01 (`entity_map_version` production), cùng Q6, Q8, Q10, Q11, Q12, Q13. (`C6-SUPPORT-01` đã chốt ở `c6_support_01_approval_20261130`, `Q7` `assertion_status` đã chốt ở `c3_q7_assertion_status_approval_20261130`.)
3. Gói ứng viên `m1_acceptance_design_v3` khóa riêng phạm vi Q5(a) + Ontology 2.0 (bất biến cùng `v2`); sau khi chốt phần còn lại của C3 mới phát hành gói v4 và nâng schema 1.1.0 máy đọc.
4. Viết schema 1.1.0 máy đọc: tên, kiểu, nullability, khóa chính, khóa ngoại kể cả khóa ngoại cho
   tập ID. Nâng phiên bản hợp đồng runtime.
5. Sửa producer theo thứ tự stage: 4.8 → 4.9 → 4.10 → 4.11 → 4.12 → events → boundaries →
   snapshots → manifest M2.
6. Chạy audit schema và các test hợp đồng, rồi mới xét C3 hoàn tất.
7. Mọi rebuild tạo run mới và ghi supersession/invalidation; artifact v3.1 giữ nguyên (INV-03).

## 10. Test bắt buộc sau phê duyệt

- Round-trip không mất dữ liệu: tên, kiểu, nullability khớp `schema.yaml` qua PyArrow và serializer.
- Đúng một trong `object_id`/`object_value` khác null; `scope` null khi ontology không khai báo.
- `valid_from` null được giữ null qua claim → fact; `valid_from_inferred = True` mà null thì bị chặn.
- `evidence_observed_at` null chỉ đi cùng `TIME_BASIS_UNVERIFIED`, và claim đó thành `pending`.
- `LogicalFactID` ổn định với cùng đầu vào; đổi `rule_version` hoặc thứ tự `logical_key` thì đổi ID;
  quan hệ đối xứng cho cùng ID khi đảo hai đầu mút.
- Khóa ngoại từng phần tử của `supporting_claim_ids`/`candidate_claim_ids`; chuỗi `supersedes`
  không vòng và trỏ đúng.
- `closure` đã hết hạn vẫn supersede bản trước (ST-01); `retraction` không xóa lịch sử.
- Thuộc tính bắt buộc theo quan hệ (`released_by`, `is_CEO_of`) thiếu thì bị chặn.
- Hồi quy cho C3-F2 và C3-F4 như ở mục 8.

## 11. Giới hạn của bản nháp

- Chưa chạy lại audit schema sau bản nháp (không có thay đổi nào để chạy).
- Số liệu v3.1 lấy từ phép đọc trực tiếp các bảng Parquet trong gói v3.1, chưa đối chiếu với
  artifact Stage 4.10 vì artifact đó chưa tồn tại.
- Nguyên nhân của C3-F1 là giả thuyết; mã producer lịch sử không còn trong cây làm việc để xác nhận.
- Không đề xuất tên cụ thể cho các giá trị enum ngoài những gì đặc tả và ontology đã nêu; PI chốt ở
  Q2, Q7, Q12.
