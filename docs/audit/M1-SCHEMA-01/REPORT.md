# M1-SCHEMA-01 — Hợp đồng vật lý cho `retrievals` và `source_versions`

- **Trạng thái (AGENTS.md §5.1):** IMPLEMENTED và TESTED. Chưa EXECUTED, chưa VERIFIED.
- **Không làm:** không mở Gate A, không cấp phép production, không chạy stage nào, không gửi request archive (ngân sách 0), không đọc `.env`, không đụng `data/locked_test/`.
- **Chưa commit.** Thay đổi nằm trong working tree, cùng thư mục hồ sơ này.

## Kết quả ngắn

| Mục | Trước sửa | Sau sửa |
|---|---|---|
| `audit-schema`: số bảng PASS | 6/20 | **8/20** (`retrievals`, `source_versions` đạt) |
| `audit-schema`: tổng thể | BLOCKED, exit 2 | BLOCKED, exit 2 (12 bảng khác chưa đổi) |
| Ruff toàn repo | All checks passed | All checks passed |
| 7 file test kg_pipeline liên quan (gồm 2 file contract) | — | 72 passed |
| Suite đầy đủ `tests/` | 2 failed, 994 passed, 10 skipped | 2 failed (cùng 2 lỗi có sẵn), 1005 passed, 10 skipped |
| Part v3.1 của hai bảng qua `verify_parquet_artifact` | VERIFIED | VERIFIED, 20 698 dòng mỗi bảng |

Hai ca đã trả lời bằng bằng chứng (mục 3). Một quyết định về nullability vật lý và một quyết định về phạm vi ràng buộc dòng cần chủ dữ liệu (mục 4 và F7).

## 1. Khóa baseline trước khi sửa

- HEAD: `eaeed913e63f894a320cdcbe440abd5247d5a744`, nhánh `codex/x1-data-pilot`.
- Working tree: 96 mục trong `git status --porcelain`, gồm cả thư mục hồ sơ này (tạo lúc khóa baseline). Chi tiết: `baseline/git_state_before.txt`.
- SHA-256 trước sửa:
  - `config/schema.yaml` = `2609390840c12685606a23f44c875480aeeb7032e8bfbf38b926736021791927`, khớp con số trong yêu cầu.
  - `src/kg_pipeline/contracts.py` = `9270d1c4e8186e12ca9c188aba7c727b2f637d3cde300a2229c8b625cfbca04f`.
  - `src/kg_pipeline/contract_authority.py` = `4f84d550430e331ab7c0784bd67db14869d8cc4d6bc9401f7e51c321ce9a019b`.
- `audit-schema` trước sửa: `baseline/audit_schema_before.json`, exit 2, 6/20 PASS. `retrievals` và `source_versions` cùng bị `PHYSICAL_TYPES_AND_NULLABILITY_UNDECLARED`.
- Môi trường: WSL venv `~/.venv-evolving-kg` (Python 3.11.18, pyarrow 23.0.0, pytest 9.0.2, PyYAML 6.0.3). Venv Windows `.venv` import được pyarrow, nhưng `pyarrow.parquet` bị Application Control chặn (`_parquet`), nên không dùng.
- Suite trước sửa: `baseline/pytest_before.log`: 2 failed, 994 passed, 10 skipped (1 553 s). Hai lỗi có sẵn, không thuộc M1:
  - `tests/test_m2_measurement_v2.py::test_current_candidate_reports_remaining_registration_without_execution` (thiếu `experiment_manifest.json` của một run M2)
  - `tests/test_x1_execution.py::test_gold_preflight_reads_live_33_dev_ledger_read_only` (`X1_GOLD_LEDGER_MANIFEST_MISMATCH`)
- Ruff trước sửa: `baseline/ruff_before.txt`: All checks passed.

## 2. Căn cứ và mâu thuẫn

Ghi trước khi sửa: `findings_before_edit.md`. Ghi sau khi chạy suite: F7 dưới đây.

| Mã | Nội dung | Trạng thái |
|---|---|---|
| F1 | Runtime khai báo mọi cột là nullable. Đặc tả và producer coi định danh, hash, trạng thái và cờ luôn có mặt. Đổi cờ vật lý sẽ làm hai part v3.1 bị từ chối. | Quyết định ở mục 4 |
| F2 | Producer gộp `archive_or_revision_datetime` vào `archive_datetime` (`inventory.py:558`). Đặc tả coi hai khái niệm này khác nhau. | Mở, chờ chủ dữ liệu |
| F3 | Mọi bản ghi JSON khớp hash đều thành một dòng `retrievals`, kể cả manifest và nhật ký khám phá. Đặc tả: `retrieval_id` là định danh của một lần quan sát/fetch. | Mở, chờ chủ dữ liệu |
| F4 | Cùng một sự kiện nằm ở hai file bằng chứng thì thành hai dòng. Test `test_same_event_appears_in_two_places` khẳng định điều này, và comment trong test còn ghi "Wait". | Mở |
| F5 | Đặc tả dùng `archive_or_revision_datetime`, bảng dùng `archive_datetime`. | Ghi chú, không đổi tên |
| F6 | `discovered_at_real` được phép làm `recorded_event_time_field`, trong khi docstring cấm nâng thời gian khám phá thành bằng chứng. Có 3 dòng, đều không strict. | Ghi nhận |
| F7 | Trường bằng chứng (`evidence_path`, `evidence_locator`, hash bằng chứng) và `provenance_status` không được đặc tả yêu cầu ở mức dòng. Producer luôn ghi các trường này. Nhưng 23 test hiện có dựng dòng không có chúng (ví dụ `evidence_path=None` có chủ đích). Thử bắt buộc chúng làm 23 test cũ lỗi (xem mục 6). | Mở, chờ chủ dữ liệu. Hiện giữ nullable |

## 3. Trả lời hai ca

### Ca 1: live crawl thiếu `archive_datetime` có hợp lệ không?

**Có.** Bằng chứng:
- Đặc tả §8.9 coi archive/revision timestamp là trường "lưu khi khả dụng". Dòng 1006 yêu cầu lần thu nhận thành công có `retrieved_at_real`, và không yêu cầu `archive_datetime`.
- Producer `acquisition.py:209–213` ghi `archive_datetime = null` khi không có bản lưu.
- Test `test_inventory.py:662–668` và `682–688`: một bản ghi live không có archive vẫn thành dòng retrieval và dòng raw_source_version.
- Dữ liệu v3.1: 3 344 trên 5 271 dòng `strict` không có `archive_datetime` (`case_probe/probe_retrievals.json`).

Lưu ý: hợp lệ không có nghĩa là bằng chứng thời gian. Theo đặc tả dòng 1239–1244, `retrieved_at_real` là thời điểm crawler tải trang, chỉ là project provenance. Claim chỉ dựa vào live crawl được gắn `TIME_BASIS_UNVERIFIED`. Không được lấp `archive_datetime` từ `retrieved_at_real`. Trong dữ liệu v3.1 không có dòng nào hai giá trị này bằng nhau.

### Ca 2: hai retrieval trỏ cùng raw blob có giữ được hai lần thu nhận riêng không?

**Có, khi chúng là hai sự kiện khác nhau.** Bằng chứng:
- Đặc tả §8.2: "Blob giống nhau có thể dùng chung physical CAS object, nhưng provenance records không được mất."
- Producer: `retrieval_id` băm `raw_blob_sha256`, `evidence_path`, `evidence_locator` và `evidence_record_sha256` (`inventory.py:563–573`). Hai vị trí bằng chứng khác nhau cho hai id khác nhau.
- Test `test_inventory.py:22–38`: một blob, hai retrieval, hai id, một body variant.
- Dữ liệu v3.1: 63 blob có từ hai dòng VERIFIED trở lên. Ví dụ `retrieval_204554d8…` (dòng 157) và `retrieval_6e1eb233…` (dòng 200) cùng URL, cùng `archive_datetime`, khác `retrieved_at_real` (04:06:59 và 04:07:59).

Lưu ý (F3): không phải mọi dòng dưới một blob là một lần fetch. Trong dữ liệu v3.1 có 15 427 dòng không strict đến từ manifest, nhật ký khám phá và báo cáo chuyển dữ liệu. Chỉ 5 271 dòng VERIFIED là bằng chứng thu nhận. Hai dòng giống hệt nhau ở hai file (F4) vẫn thành hai dòng.

## 4. Quyết định về nullability vật lý và phạm vi ràng buộc dòng (cần chủ dữ liệu)

Đặc tả và producer đều coi định danh, hash, trạng thái, cờ và locator là luôn có mặt. Runtime thì khai báo nullable cho mọi cột, vì helper `_schema` đặt mặc định như vậy.

**Phương án A (đã làm):**
- Giữ cờ vật lý như runtime. `config/schema.yaml` khai báo đúng cờ đó, nên audit khớp.
- Ràng buộc non-null ở mức dòng, chỉ cho những gì đặc tả và cơ chế liên kết thật sự cần: `raw_blob_sha256` (cả hai bảng), `retrieval_id` (`source_versions`), và cờ `strict_source_input_eligible` phải là bool. Test chặn các ca vi phạm.
- Trường bằng chứng và `provenance_status` vẫn nullable (F7).
- Lý do về cờ vật lý: `verify_parquet_artifact` (`storage.py:116`) so sánh `table.schema.equals(...)`, và `Schema.equals` phân biệt cờ nullable. Hai part v3.1 hiện VERIFIED. Đổi cờ vật lý sẽ làm chúng bị từ chối. Gate A và các run đọc lại artifact qua hàm này (`gates.py:161`, `run.py:381`, `canonical_validation.py:354`).

**Phương án B (chưa làm, cần chủ dữ liệu quyết định):**
- Đặt cờ non-null vào Parquet cho các trường định danh, hash, trạng thái, cờ và locator.
- Cần nâng `schema_version` theo tiêu đề `config/schema.yaml`. Cần quyết định cách xử lý hai part v3.1: xác minh lại dưới phiên bản mới, hoặc tái xử lý.
- Thay đổi kỹ thuật nhỏ: đổi cờ trong `TABLE_SCHEMAS` và `schema.yaml`. Test `test_retrieval_and_source_version_literal_declaration_passes_then_nullability_drift_blocks` đã khẳng định audit sẽ chặn lệch cờ.

**Vì sao không bắt buộc trường bằng chứng ở mức dòng (F7):** lần đầu tôi thử bắt buộc cả bốn trường bằng chứng và `provenance_status`. Kết quả: 23 test cũ lỗi, vì các fixture của chúng cố ý để `evidence_path=None` hoặc không đặt `provenance_status`. Đặc tả không yêu cầu các trường này ở mức dòng, nên tôi không tự quyết định thay chủ dữ liệu, và thu hẹp về phạm vi ở trên.

## 5. Thay đổi

| Tệp | Thay đổi |
|---|---|
| `config/schema.yaml` | Thêm `columns`, `primary_key`, `foreign_keys` cho `retrievals` và `source_versions`. Cờ nullable khớp runtime. Comment trong file nêu các trường được kiểm ở mức dòng. Công cụ sửa đã ghi tệp với EOL LF. Git chuẩn hóa EOL theo `.gitattributes` (`* text=auto eol=lf`) nên không ảnh hưởng nội dung commit. |
| `src/kg_pipeline/contracts.py` | Thêm `RETRIEVAL_REQUIRED_FIELDS = ("raw_blob_sha256",)` và `SOURCE_VERSION_REQUIRED_FIELDS = ("raw_blob_sha256", "retrieval_id")`; `_require_populated` kiểm không rỗng và cờ strict là bool; `validate_retrieval_rows` kiểm trước khi kiểm strict; `validate_source_version_rows` mới, gọi từ `validate_rows`. `TABLE_SCHEMAS` không đổi. |
| `tests/kg_pipeline/test_c3_contract_temporal.py` | `test_matching_retrieval_contract_round_trip`: đổi kỳ vọng từ BLOCKED/UNDECLARED sang PASS sau khi khai báo. Dòng round-trip giữ nguyên trường gốc. Không nới ngưỡng nào. |
| `tests/kg_pipeline/test_typed_contract_audit.py` | Thêm 11 test: live crawl hợp lệ và ghi được Parquet; hai lần thu nhận cùng blob; trùng `retrieval_id` bị chặn; thiếu `raw_blob_sha256` bị chặn; thiếu `raw_blob_sha256` hoặc `retrieval_id` ở `source_versions` bị chặn; cờ strict không phải bool bị chặn (hai bảng); trường bằng chứng và `provenance_status` vẫn optional (ghim F7); khai báo literal đạt PASS và lệch cờ bị BLOCKED. |

Không đổi: `inventory.py`, `acquisition.py`, `configs/protocol_v1.yaml`, `data/manifests/sources.lock.json`, cờ nullable vật lý, dữ liệu v3.1.

## 6. Nghiệm thu

| Kiểm | Lệnh | Kết quả |
|---|---|---|
| Audit toàn schema | `PYTHONPATH=src python -m kg_pipeline --repo-root . audit-schema` | exit 2; 8/20 PASS; 12 BLOCKED (không đổi). `after/audit_schema_after.json` |
| Lint toàn repo | `ruff check --no-cache .` | All checks passed (`after/ruff_after.txt`) |
| 7 file test liên quan | `pytest` trên `test_typed_contract_audit.py`, `test_c3_contract_temporal.py`, `test_retrieval_timestamps.py`, `test_input_contracts.py`, `test_adjudication_provenance.py`, `test_extraction_provenance.py`, `test_vertical_slice_m1.py` | 72 passed |
| Part v3.1 | `verify_parquet_artifact` trên `retrievals.parquet` và `source_versions.parquet` | VERIFIED, 20 698 dòng mỗi bảng (`after/verify_v31_after.txt`) |
| Suite đầy đủ, lần 1 (ràng buộc đầy đủ, trước khi thu hẹp) | `pytest tests` | 25 failed, 994 passed, 10 skipped. 23 lỗi mới là các test cũ dựng dòng thiếu trường bằng chứng (F7). Log: `after/pytest_after_full_attempt1_25_failed.log` |
| Suite đầy đủ, lần 2 (sau khi thu hẹp) | `pytest tests` | 2 failed, 1005 passed, 10 skipped (3 991 s). Hai lỗi là hai lỗi có sẵn của baseline (M2, X1), không có lỗi mới. Số passed tăng đúng 11 test mới. Log: `after/pytest_after_full.log` |

Hash sau sửa: `after/hashes_after.txt`.

Các lệnh trên chạy trong WSL (`~/.venv-evolving-kg`), vì venv Windows không nạp được `pyarrow.parquet`.

## 7. Việc còn mở

1. **Chủ dữ liệu quyết định phương án A hay B** (mục 4). Phương án A đã làm. Phương án B cần bump phiên bản và xử lý hai part v3.1.
2. **Chủ dữ liệu quyết định F7:** có bắt buộc trường bằng chứng và `provenance_status` ở mức dòng không. Nếu có, cần cập nhật 23 fixture cũ cùng lúc, và báo cho các owner của các test đó.
3. **Quyết định ngữ nghĩa F2, F3, F4** trước khi dùng `retrievals` làm bằng chứng thời gian ở các stage sau.
4. **Hai test lỗi có sẵn** (M2 và X1). Không thuộc M1. Chủ sở hữu module cần xử lý.
5. **Dữ liệu nguồn của v3.1 không có trong checkout này.** `data/stage_4_3_runs` và `data/stage_4_4_runs` không tồn tại, nên không tái dựng được hai bảng từ Git. Hai bảng nằm trong thư mục gitignore `data/evolving_kg_downstream_v3_1/`. Hash đã ghi trong `case_probe/input_hashes.txt`.
6. **Bundle `s410_repro_inputs.zip` (143 mục) chưa có kho chia sẻ.** Hôm nay kiểm lại trên bản gốc: `s410_repro_catalog.py check` đạt, 143/143 thành viên, SHA-256 ZIP `dcd4918a…`. Việc sao lưu sang kho nhóm và kiểm lại trên bản sao thuộc người phụ trách dữ liệu.
7. **Chưa commit.** Các thay đổi nằm trong working tree. `docs/PROGRESS.md` chưa cập nhật.
8. **Thời gian chạy suite.** Lần 2 mất 66 phút, so với 24–26 phút ở baseline và lần 1. Trong lúc chạy, tiến trình pytest chủ yếu chờ các lệnh `git status --porcelain` con, mỗi lệnh vài giây trên ổ `/mnt/d`. Chưa xác định test nào gọi và vì sao chậm hơn. Không làm đổi kết quả test, nhưng cần tính vào lịch chạy.

## 8. Tệp hồ sơ

- `REPORT.md`: tệp này.
- `findings_before_edit.md`: căn cứ và mâu thuẫn, ghi trước khi sửa.
- `baseline/`: `audit_schema_before.json`, `git_state_before.txt`, `hashes_before.txt`, `ruff_before.txt`, `pytest_before.log`.
- `case_probe/`: probe chỉ đọc (`*.py.txt`), kết quả (`*.json`, `verify_v31.txt`), `input_hashes.txt`.
- `after/`: `audit_schema_after.json`, `ruff_after.txt`, `pytest_targeted_after.log` (lần chạy trước khi thu hẹp), `verify_v31_after.txt`, `hashes_after.txt`, `pytest_after_full_attempt1_25_failed.log` (lần 1), `pytest_after_full.log` (lần 2, kết quả cuối).
