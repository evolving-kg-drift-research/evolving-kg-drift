# M1-S46-READINESS-01 — Khả năng thực thi Stage 4.6

Ngày: 2026-12-03 (Asia/Bangkok). Phạm vi: kiểm tra chỉ đọc mã, cấu hình và đặc tả; không chạy lọc corpus, không request mạng.

## Kết luận

**Stage 4.6: BLOCKED trước thực thi.** Người dùng đã yêu cầu tự nghiệm thu và tiếp tục Stage 4.6. Không cần xin lại quyền chạy chung. Tuy nhiên, quyền chạy không thay thế producer, hợp đồng dữ liệu và quy tắc quyết định tập corpus.

Việc nghiệm thu Stage 4.5 được ghi riêng tại `../M1-S45-EXEC-01/`. Báo cáo này không tự chứng nhận Stage 4.5 hoặc bất kỳ gate downstream nào.

## Finding S46-READY-01

- **Severity:** HIGH.
- **Affected files:** `src/kg_pipeline/acceptance_runner.py`, `config/schema.yaml`.
- **Expected:** Theo `docs/data_pipeline_spec.md §10`, Stage 4.6 tạo `corpus_filtered`, `filter_decisions` và báo cáo audit trên dữ liệu thật sau Stage 4.5 PASS.
- **Actual:** `STAGES["4.6"]` mới khai báo dependency và tên output. `run_one_stage()` chỉ có producer Stage 4.5 và nhánh kiểm tra thành phần Stage 4.13; Stage 4.6 đi tới `PRODUCTION_PRODUCER_NOT_ACTIVATED`. `corpus_filtered` mới có danh sách bốn trường, chưa có hợp đồng kiểu đầy đủ; chưa khai báo bảng `filter_decisions` trong schema công khai.
- **Evidence / reproduction:** Đọc `STAGES`, `_contract_tables_for_stage`, `run_one_stage` trong `acceptance_runner.py`; tìm `corpus_filtered` và `filter_decisions` trong `config/schema.yaml`. Đây là kiểm tra mã tĩnh, không phải kết quả một lần chạy Stage 4.6.
- **Root cause:** Chưa triển khai đường thực thi và hợp đồng đầu ra cho Stage 4.6.
- **Minimal fix:** Bổ sung producer riêng, hợp đồng công khai/runtime tương ứng, dispatcher và validator theo phạm vi Stage 4.6. Không vô hiệu hóa kiểm schema để vượt blocker.
- **Regression coverage required:** Dependency Stage 4.5; hash và run binding; quyết định đầy đủ, không trùng; bảo toàn provenance; fail-closed khi thiếu căn cứ; deterministic rebuild; chặn đặc trưng downstream.
- **Status:** CONFIRMED; chưa IMPLEMENTED / TESTED / EXECUTED / VERIFIED cho Stage 4.6.

## Finding S46-READY-02

- **Severity:** GOVERNANCE.
- **Affected files:** `config/filter_policy_v1.yaml`, `config/corpus_scope.yaml`, `config/ontology.yaml`, `src/kg_pipeline/acceptance_runner.py`.
- **Expected:** Quy tắc lọc có phiên bản, xác định được từ input đã khóa, không phụ thuộc kết quả downstream. Đặc tả §10 yêu cầu ontology làm đầu vào.
- **Actual:** Chính sách nêu `within_time_window`, `domain_relevant`, `ontology_relation_possible` nhưng chưa quy định cách tính đủ để thực thi: dùng trường thời gian nào; căn cứ khẳng định/loại trừ domain và khả năng có quan hệ; xử lý thiếu hoặc mâu thuẫn căn cứ; đơn vị quyết định khi nhiều membership thuộc một cluster. `decision_fields` dùng `document_id`, còn schema dùng `document_cluster_id`. References Stage 4.6 hiện chỉ gồm `filter_policy` và `corpus_scope`, chưa khóa ontology trong hợp đồng stage.
- **Evidence / reproduction:** Đối chiếu nguyên văn ba cấu hình với `docs/data_pipeline_spec.md §10` và `STAGES["4.6"]`.
- **Root cause:** Đặc tả mức chính sách chưa được chuyển thành hợp đồng quyết định vận hành. Không có kết luận rằng các giá trị TRUE trong YAML là kết quả kiểm tra trên từng bài.
- **Minimal fix:** Chốt rubric có phiên bản trước khi tạo quyết định include/exclude; khóa ontology và policy cùng đầu vào; thống nhất đơn vị và khóa quyết định. Ca chưa đủ căn cứ cần được ghi rõ và chặn chứng nhận, không tự coi là ngoài miền hoặc gán ngày fallback.
- **Regression coverage required:** Ngày sát biên và thiếu ngày; cùng cluster nhiều membership; bài nhắc từ khóa nhưng không liên quan; khả năng có quan hệ chưa xác định; HOLD và title/sapo-only; mẫu audit cả accepted và rejected được khóa cách chọn trước khi xem kết quả.
- **Status:** OPEN; không tự bổ sung ngữ nghĩa làm thay đổi quần thể nghiên cứu.

**Mã có thể tái sử dụng:** `matches_domain_keywords()` trong `src/kg_pipeline/tuoitre_parser_v2.py` có kiểm ranh giới từ và phân biệt hoa/thường cho AI/LLM; có test trong `tests/test_x1_pilot.py`. Đây là công cụ dò từ khóa, không tự chứng minh `ontology_relation_possible`. Không sao chép nguyên logic lọc của `scripts/v4_dev_inventory.py`: script Dev còn loại `SHORT_BODY_LT_200_CHARS` và yêu cầu `has_evidence_observed_at`, trong khi phạm vi mới đã giữ bài ngắn/HOLD và không cho hoán đổi các trục thời gian. Muốn áp dụng các tiêu chí đó vào corpus chính phải có căn cứ riêng.

## Thứ tự xử lý đề nghị

1. Hoàn tất nghiệm thu artifact Stage 4.5 và ghi Stage Report riêng.
2. Chốt hợp đồng/rubric Stage 4.6, giữ nguyên lịch sử và không dùng drift, RR, SED+ hay QA để chọn dữ liệu.
3. Triển khai tại `src/kg_pipeline/stage_4_6.py` (tệp mới), nối `acceptance_runner.py`, bổ sung schema/runtime contracts và validator; test tại `tests/kg_pipeline/test_stage46_activation.py` (tệp mới).
4. Khi test và preflight đạt: khóa mã/config/input, tạo phạm vi thực thi mới theo cơ chế run bất biến, chạy đúng một stage, kiểm độc lập hash, provenance, tập quyết định và audit accepted/rejected; ghi báo cáo rồi dừng trước Stage 4.7. Nếu producer mới dùng run con, cần bổ sung và kiểm thử liên kết Stage 4.5 PASS qua ancestry: runner hiện chỉ cho previous-stage report thuộc parent ở Stage 4.5, còn Stage 4.6 yêu cầu cùng run. Không sửa manifest của run Stage 4.5 đã khóa để hợp thức hóa mã mới.

## Hash các đầu vào đã kiểm tra

| Tệp | SHA-256 |
|---|---|
| `src/kg_pipeline/acceptance_runner.py` | `b1a0c005ba8a0451b9e3dcbe757450686a5b97e7ad4401809689b53281eea321` |
| `config/schema.yaml` | `42148ec276d86d16298263687af141db894b01018449c027215161049b9520bc` |
| `config/filter_policy_v1.yaml` | `4a11ec62d9957ae2a8590862fc39c19cae961b2891acc7b3461191d7a06bbdf8` |
| `config/corpus_scope.yaml` | `332fb63f9e8f5e70ebce08d22f03353ecfe6553def742611ff7d803da0ab9232` |
| `config/ontology.yaml` | `51bb40fbaa29cc8ab76acd4e52787914bccf7c1eea703a9bce0ec171c5f1e9dd` |
| `docs/data_pipeline_spec.md` | `5eeed50a3ae87bada90e49e4956b2b8ddc6bbc150af67e92bb4b5f5fa4284760` |

**Mạng:** Stage 4.6 sử dụng dữ liệu đã lưu; đợt này không cần crawl hoặc archive mới. **Không tự mở G1/G2, Stage 4.11, M2 hay locked test.**
