# M1-SCHEMA-01 — Căn cứ và mâu thuẫn ghi nhận trước khi sửa

Ghi trước mọi chỉnh sửa `src/`, `tests/` và `config/`. Baseline: `baseline/`. Probe chỉ đọc: `case_probe/`.

## Căn cứ đã đối chiếu

- Đặc tả: `docs/data_pipeline_spec.md` §8.2 (định danh blob, content state, retrieval), §8.4 (trường thời gian), §8.9 (HTTP provenance), dòng 1006–1008 (kiểm tối thiểu), dòng 1233–1244 (Q2(a): thời điểm capture của bản lưu).
- Producer: `src/kg_pipeline/inventory.py` (`_recovery_row` 545–608; `scan_acquisition_evidence` 611–649; tạo `source_versions` 824–843); `src/kg_pipeline/acquisition.py` 205–246 (ghi `archive_datetime = null` khi không có bản lưu).
- Runtime: `src/kg_pipeline/contracts.py` 24–25 (helper `_schema`), 75–117 (định nghĩa PyArrow), 384–470 (khóa), 693–715 (`validate_retrieval_rows`).
- Dữ liệu thật, chỉ đọc: `data/evolving_kg_downstream_v3_1/tables/{retrievals,source_versions,raw_inventory}.parquet`. Thư mục này nằm trong `.gitignore`. SHA-256 trong `case_probe/input_hashes.txt`.

## F1 — Nullability vật lý không khớp ngữ nghĩa của định danh và cờ (quyết định chính)

- Runtime khai báo mọi cột của hai bảng là `nullable=True`, vì helper `_schema` đặt mặc định như vậy.
- Producer luôn ghi giá trị cho `retrieval_id`, `raw_blob_sha256`, `provenance_status`, `strict_source_input_eligible`, `evidence_path`, `evidence_locator`, `evidence_file_sha256`, `evidence_record_sha256` (`inventory.py` 591–608, 828–843). Dữ liệu v3.1 có 0 null ở các cột này (`case_probe/probe_retrievals.json`).
- Đổi cờ vật lý sang `nullable=False` sẽ làm `verify_parquet_artifact` từ chối các part đã ghi. Lý do: `storage.py:116` so sánh `table.schema.equals(...)`, và `Schema.equals` phân biệt cờ nullable (đã kiểm: `case_probe/verify_v31.txt`). Gate và run đọc lại artifact qua hàm này: `gates.py:161`, `run.py:381`, `canonical_validation.py:354`, `storage.py:145`.
- Hai part v3.1 (mỗi bảng 20 698 dòng) hiện đang VERIFIED với runtime hiện tại (`case_probe/verify_v31.txt`).
- Tiêu đề `config/schema.yaml` yêu cầu bump phiên bản và tái xử lý khi đổi field sau freeze. Đổi nullable vật lý là quyết định của chủ dữ liệu, không làm trong phiên này.
- Cách xử lý đã chọn: giữ cờ vật lý như runtime; bắt buộc các trường định danh, hash, trạng thái và cờ ở mức dòng (validator), fail-closed trước khi ghi Parquet.

## F2 — Producer gộp mốc revision vào `archive_datetime` (mâu thuẫn ngữ nghĩa, chưa sửa)

- Đặc tả §8.4 và §8.9 coi `archive_or_revision_datetime` là một trường riêng. Dòng 1236–1237 dùng thời điểm capture thực tế của bản lưu cho bằng chứng thời gian.
- Producer `inventory.py:558` lấy `archive_datetime`; nếu thiếu thì lấy `archive_or_revision_datetime` và ghi vào cột `archive_datetime`. Một mốc revision có thể bị hiểu là thời điểm capture.
- Dữ liệu v3.1: không có dòng nào `archive_datetime == retrieved_at_real`. Không kiểm được nhánh fallback có kích hoạt hay không, vì `data/stage_4_3_runs` và `data/stage_4_4_runs` không có trong checkout này.
- Trạng thái: MỞ, cần chủ dữ liệu quyết định. Hợp đồng không đổi, vì cả hai cách hiểu đều là chuỗi nullable.

## F3 — Một `retrieval_id` không phải lúc nào cũng là một lần fetch (mâu thuẫn ngữ nghĩa, chưa sửa)

- Đặc tả §8.2: `retrieval_id` là định danh của một lần quan sát/fetch.
- Producer: mọi bản ghi JSON có trường hash khớp một blob đều thành một dòng `retrievals` (`HASH_FIELDS`, `inventory.py` 57, 512–517, 611–649).
- Dữ liệu v3.1 (20 698 dòng): 5 271 dòng VERIFIED từ `raw_acquisition_log.jsonl` là lần fetch thật. 15 427 dòng không strict đến từ `raw_hash_manifest.json` (15 407), `migration_transfer_report.json` (17) và `discovery_log.jsonl` (3).
- Ảnh hưởng: chỉ dòng strict được tính là bằng chứng thu nhận. Gate A-004 chỉ kiểm trùng `retrieval_id`. Không đổi logic.
- Trạng thái: MỞ.

## F4 — Cùng một sự kiện ở hai file bằng chứng (test ghi nhận hành vi hiện tại, chưa giải quyết)

- `tests/kg_pipeline/test_inventory.py:75–102` khẳng định cùng một bản ghi ở hai log tạo hai dòng `retrievals`. Comment trong test còn ghi "Wait, ...", tức chưa được chốt.
- Đặc tả §8.2 gợi ý một lần fetch tương ứng một `retrieval_id`.
- Trạng thái: MỞ. Không đổi hợp đồng và không sửa test.

## F5 — Tên trường khác giữa đặc tả và bảng (ghi chú)

- Đặc tả dùng `archive_or_revision_datetime`; hai bảng dùng `archive_datetime`. Không đổi tên.

## F6 — `discovered_at_real` được phép làm `recorded_event_time_field` (mức thấp, chưa sửa)

- Docstring của `validate_retrieval_rows` nói không được nâng thời gian khám phá thành bằng chứng thu nhận. Danh sách chặn tại `contracts.py:714` không có `discovered_at_real`.
- Dữ liệu: 3 dòng, đều không strict và có `retrieved_at_real` null, nên chưa có nâng cấp thực tế.
- Trạng thái: ghi nhận; không sửa trong phiên này.

## Kết luận trước khi sửa

- Ca 1 (live crawl thiếu `archive_datetime`): hợp lệ. Chi tiết trong `REPORT.md`.
- Ca 2 (hai retrieval cùng một blob): giữ hai lần thu nhận riêng. Có một lưu ý về F3. Chi tiết trong `REPORT.md`.
- Sửa dự kiến: khai báo `columns`, `primary_key`, `foreign_keys` trong `config/schema.yaml` khớp runtime; thêm kiểm bắt buộc ở mức dòng trong `contracts.py`; test có mục tiêu.
- Không sửa: cờ nullable vật lý, `inventory.py`, `acquisition.py`, `protocol`, `sources.lock.json`, và mọi thứ liên quan production hoặc archive.
