# M1-A007-BASELINE-01 — Đối chiếu Toàn Bộ Cấu Hình Với Baseline Cũ

> Ngày rà soát: 2026-12-02 (`codex/x1-data-pilot` tại `HEAD = e677cfe`)  
> Baseline cũ được bảo toàn: `config_baseline_ticket_a_v1` (`data/manifests/config_baseline.json` cũ; SHA-256 tệp: `03a5af08fcca9a215408ff0e47a6b26032f792e1acafee6695f85ba0040347ec`; bản lưu đối chiếu tại [config_baseline_ticket_a_v1.json](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/docs/audit/M1-A007-BASELINE-01/config_baseline_ticket_a_v1.json))  
> Mục tiêu: Đánh giá đủ 17 tệp trong `CONFIG_CANDIDATES` (`src/kg_pipeline/run.py`) theo nội dung thực tế, quyết định phê duyệt, và ảnh hưởng khoa học trước khi khóa baseline riêng cho phạm vi `inventory`.

---

## 1. Bảng Tổng Hợp 17 Tệp Trong `CONFIG_CANDIDATES`

| # | Tệp | SHA-256 baseline cũ | SHA-256 hiện tại | Tình trạng | Phạm vi sử dụng | Kết luận |
|---|---|---|---|---|---|---|
| 1 | `config/protocol.yaml` | `8de31ee8fa6b68671195d0bb99c2801ce966cf40ef716f150670ff6e4bf9ce99` | `e2b8b1d1675fcbf8df394b4673d3b971a448cc5d14999d1c1e2dd810ae99e559` | Khác hash (`af674fd` chỉ thêm comment A30) | Runtime mapping (không dùng làm fallback khoa học) | **ĐỦ CĂN CỨ (`inventory`)** |
| 2 | `config/ontology.yaml` | `9d3345a3f12e2c4641179710abf3904b1175a3181ea2d63987b022195b7c1262` | `51bb40fbaa29cc8ab76acd4e52787914bccf7c1eea703a9bce0ec171c5f1e9dd` | Nâng lên Ontology 2.0 (`AMEND-2026-003`, `L34`) | Stage 4.9+ (metadata trong bundle) | **ĐỦ CĂN CỨ (`inventory`)** |
| 3 | `config/schema.yaml` | `6eb1a66ffdf19ff7b720e41d61eaab5aa25526fca569c022ccc93465ae71a6f2` | `42148ec276d86d16298263687af141db894b01018449c027215161049b9520bc` | Mở rộng hợp đồng 22 bảng (`12/22` đã khóa ở Stage 4.4–4.5) | Stage 4.4–4.5 (`inventory`) | **ĐỦ CĂN CỨ (`inventory` only)**; 10 bảng Stage 4.9+ vẫn chưa khóa |
| 4 | `config/sources.yaml` | `c4316eb052346484d65b0386dc5335102bc6feeef8554776b3cbd180c0179b1f` | `6629085974cf2d4ab66c9dbd50ffb040d66ce3ee21aaa8c645fb13acb7527abb` | Nội dung giống hệt `c909f1b`; chỉ đổi CRLF → LF | Stage 4.4 (`inventory`) | **ĐỦ CĂN CỨ (`inventory`)** |
| 5 | `config/corpus_scope.yaml` | `270f602d47be902d196eba7351533b8e07f72c3753cf7940b5b0969dce25afee` | `332fb63f9e8f5e70ebce08d22f03353ecfe6553def742611ff7d803da0ab9232` | Không đổi trong git từ `c909f1b` (`2025-03-01..2026-08-31`) | Stage 4.4 (`inventory`) | **ĐỦ CĂN CỨ (`inventory`)** |
| 6 | `config/filter_policy_v1.yaml` | `4f82d794c2f6372e0c36c38933d1dc0198e4e5c6e510ca19374ebb8d72ee75b2` | `4a11ec62d9957ae2a8590862fc39c19cae961b2891acc7b3461191d7a06bbdf8` | Nội dung giống hệt `c909f1b`; chỉ đổi CRLF → LF | Stage 4.4 (`inventory`) | **ĐỦ CĂN CỨ (`inventory`)** |
| 7 | `config/stage_4_3.yaml` | `55493e845106c099a0f52d81df65ec4eae9d68d134a34748b46f1cab8101c9cb` | `55493e845106c099a0f52d81df65ec4eae9d68d134a34748b46f1cab8101c9cb` | Khớp tuyệt đối | Stage 4.3/4.4 (`inventory`) | **ĐỦ CĂN CỨ (`inventory`)** |
| 8 | `config/snapshot_cutoffs.yaml` | `12c81f3c6d0b5447a2c866fc0a0b6668a4cc69a518e2ad9656d67dd1d0247279` | `047d571d082abcb2eb0447f09ff186b3950a68f58513abf4dfbfcbf9bf675a37` | Đổi cửa sổ & cutoffs nháp (`494f7f3`), **không có decision** | Stage 4.16 (downstream) | **THIẾU QUYẾT ĐỊNH — LOẠI KHỎI BASELINE `inventory`** |
| 9 | `config/entity_catalog.yaml` | `(không có trong baseline cũ)` | `04c46d482a5f6dcd24b27a2f1b6b52d7d645beafef5d3dc69c133b85aab88adb` | Thêm mới ở `494f7f3`, chứa fixture `John Doe` / `Acme Corp`, **không có decision** | Stage 4.8+ (downstream) | **CẦN SỬA & THIẾU QUYẾT ĐỊNH — LOẠI KHỎI BASELINE `inventory`** |
| 10 | `config/llm_adapter.yaml` | `(không có trong baseline cũ)` | `null` (chưa cấu hình trên đĩa) | Chỉ bắt buộc cho `mode="extraction"`, không dùng cho `inventory` | Stage 4.9 (`extraction`) | **CHƯA CẤU HÌNH (`null`) — GHI RÕ LÀ TÙY CHỌN CHƯA MỞ** |
| 11 | `requirements.lock.txt` | `066b3b80c84026d4aa495e6731c5069e61ab7ca8b6de18d70ff9ab848d506792` | `7eb50097473de7a25f851307432bf7d4de9e765a38966d01f436fef1a44638d4` | Cập nhật pin `==` cho Python 3.11 (`a715a21`) | Hạ tầng/môi trường (`inventory`) | **ĐỦ CĂN CỨ (`inventory`)** |
| 12 | `pyproject.toml` | `fb8e2d1ada96d5a03ff2303cec5765c923f23d2c1a71abc2bc9d8f20f4c78248` | `4af6978cabab40c070fe5e58efc397f6a431fa5230c98ed79459831a710b0fc5` | Cập nhật `setuptools==81.0.0`, pin phụ thuộc khớp `requirements.lock.txt` (`a715a21`) | Hạ tầng/build (`inventory`) | **ĐỦ CĂN CỨ (`inventory`)** |
| 13 | `configs/protocol_v1.yaml` | `fafd8f347accdbc9f9c1a7a4d0553c297d8f34e5d9e0491d97af0eb9e7b6cf8b` | `fafd8f347accdbc9f9c1a7a4d0553c297d8f34e5d9e0491d97af0eb9e7b6cf8b` | Khớp tuyệt đối (giữ nguyên) | Giao thức khoa học gốc | **ĐỦ CĂN CỨ (`inventory`)** |
| 14 | `configs/data.yaml` | `9f85c14535c2f5a54487167d719a62c274edeb60efbcd0e3e395578d1d4a610d` | `9f85c14535c2f5a54487167d719a62c274edeb60efbcd0e3e395578d1d4a610d` | Khớp tuyệt đối | Cấu hình dữ liệu gốc | **ĐỦ CĂN CỨ (`inventory`)** |
| 15 | `configs/kge.yaml` | `(không có trong baseline cũ)` | `eff3ba360b8bfd21e98effee29a1ac9dcddf313fd2e955e64922977a0db7a5c2` | Chỉ có placeholder `TO_BE_FROZEN_W2/W4` từ `3e867d0` | M2 (`kge` / `drift`) | **CHƯA ĐẾN GIAI ĐOẠN KHÓA — LOẠI KHỎI BASELINE `inventory`** |
| 16 | `configs/statistics.yaml` | `(không có trong baseline cũ)` | `1258e43430732cf94a304b92cbbca052b735ce7c9bc98ee457d31aad51691361` | Chỉ có placeholder `TO_BE_FROZEN_W7` từ `3e867d0` | M4 (`statistics`) | **CHƯA ĐẾN GIAI ĐOẠN KHÓA — LOẠI KHỎI BASELINE `inventory`** |
| 17 | `data/manifests/sources.lock.json` | `f472674e977e8595a4f16eeae0e2560621db68a682f83cba3cd213c870d854df` | `39468ef48f316460d1623eee762dd2ef955ab8a02800f1f554350e0d8f1ce38e` | Cập nhật 2 hash nguồn thực thi theo `AMEND-2026-001` & `decision_log#L7` | Nguồn giao thức gốc | **ĐỦ CĂN CỨ (`inventory`)** |

> [!IMPORTANT]
> **Ghi chú về baseline cũ:** `data/manifests/config_baseline.json` cũ mang `decision_id = "approve_config_baseline_ticket_a_v1"`, nhưng ID quyết định này không tồn tại trong `decisions/decision_log.jsonl`. Ngoài ra, 2 tệp downstream (`config/entity_catalog.yaml` và `config/snapshot_cutoffs.yaml`) chưa có quyết định phê duyệt và 2 tệp M2/M4 (`configs/kge.yaml`, `configs/statistics.yaml`) còn placeholder. Do đó không phê duyệt đồng loạt toàn bộ 17 tệp mà chỉ khóa **baseline phạm vi `inventory`** cho 12 tệp đã có căn cứ + ghi nhận `config/llm_adapter.yaml: null`.

---

## 2. Chi Tiết Đối Chiếu Từng Tệp

### 2.1 Nhóm Khớp Tuyệt Đối Với Baseline Cũ

1. **`config/stage_4_3.yaml`**
   - Hash cũ / hiện tại: `55493e845106c099a0f52d81df65ec4eae9d68d134a34748b46f1cab8101c9cb` (khớp).
   - Thay đổi: không đổi từ `c909f1b`.
   - Ảnh hưởng: không ảnh hưởng phạm vi dữ liệu/thời gian (`expected_blocks: 108`, `aggregate_sha256: 95d01d7ece...`).
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory`.

2. **`configs/protocol_v1.yaml`**
   - Hash cũ / hiện tại: `fafd8f347accdbc9f9c1a7a4d0553c297d8f34e5d9e0491d97af0eb9e7b6cf8b` (khớp).
   - Thay đổi: giữ nguyên từ `1ad90c5`; vượt `scripts/verify_w1.py --ci`.
   - Ảnh hưởng: giữ nguyên toàn bộ tham số giao thức khoa học gốc (`configs/protocol_v1.yaml`).
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory` (tuyệt đối không sửa đổi).

3. **`configs/data.yaml`**
   - Hash cũ / hiện tại: `9f85c14535c2f5a54487167d719a62c274edeb60efbcd0e3e395578d1d4a610d` (khớp).
   - Thay đổi: không đổi từ bootstrap `3e867d0`.
   - Ảnh hưởng: không đổi tham số nghiên cứu.
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory`.

---

### 2.2 Nhóm Thay Đổi Định Dạng / Comment / Hạ Tầng (Không Đổi Phạm Vi Dữ Liệu Hay Tham Số Nghiên Cứu)

4. **`config/sources.yaml`**
   - Hash baseline cũ: `c4316eb052346484d65b0386dc5335102bc6feeef8554776b3cbd180c0179b1f` (trùng với bản CRLF của commit `c909f1b`).
   - Hash hiện tại (LF): `6629085974cf2d4ab66c9dbd50ffb040d66ce3ee21aaa8c645fb13acb7527abb`.
   - Nội dung thay đổi: `git diff c909f1b HEAD -- config/sources.yaml` rỗng; chỉ chuẩn hóa kết thúc dòng CRLF → LF. Vẫn giữ đúng 2 nguồn `vnexpress_sohoa` và `tuoitre_congnghe`.
   - Ảnh hưởng: không ảnh hưởng dữ liệu, thời gian, ontology hay tham số nghiên cứu.
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory`.

5. **`config/filter_policy_v1.yaml`**
   - Hash baseline cũ: `4f82d794c2f6372e0c36c38933d1dc0198e4e5c6e510ca19374ebb8d72ee75b2` (trùng với bản CRLF của commit `c909f1b`).
   - Hash hiện tại (LF): `4a11ec62d9957ae2a8590862fc39c19cae961b2891acc7b3461191d7a06bbdf8`.
   - Nội dung thay đổi: `git diff c909f1b HEAD -- config/filter_policy_v1.yaml` rỗng; chỉ chuẩn hóa CRLF → LF (`filter_version: "1.0.0"`, `2025-03-01..2026-08-31`).
   - Ảnh hưởng: không ảnh hưởng dữ liệu, thời gian, ontology hay tham số nghiên cứu.
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory`.

6. **`config/corpus_scope.yaml`**
   - Hash baseline cũ: `270f602d47be902d196eba7351533b8e07f72c3753cf7940b5b0969dce25afee`.
   - Hash hiện tại: `332fb63f9e8f5e70ebce08d22f03353ecfe6553def742611ff7d803da0ab9232`.
   - Nội dung thay đổi: không có bất kỳ thay đổi nào trong lịch sử git từ `c909f1b` (2026-09-18). `scope_version: "1.0.0"`, `historical_window: 2025-03-01..2026-08-31` khớp với `filter_policy_v1.yaml`. Hash cũ thuộc bản nháp trước commit `c909f1b`.
   - Ảnh hưởng: khớp cửa sổ nghiên cứu `2025-03-01..2026-08-31`.
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory`.

7. **`config/protocol.yaml`**
   - Hash baseline cũ: `8de31ee8fa6b68671195d0bb99c2801ce966cf40ef716f150670ff6e4bf9ce99`.
   - Hash hiện tại: `e2b8b1d1675fcbf8df394b4673d3b971a448cc5d14999d1c1e2dd810ae99e559`.
   - Nội dung thay đổi: từ `c909f1b` sang `af674fd` chỉ thêm 4 dòng ghi chú `# RUNTIME DOMAIN PROTOCOL IMPLEMENTATION` / `# Note (A30): configs/protocol_v1.yaml is the sole authoritative scientific protocol.`. Toàn bộ phần ánh xạ runtime (`domain_name: AI và Công nghệ`, `INV-01..06`) giữ nguyên.
   - Ảnh hưởng: không thay đổi tham số hay ngữ nghĩa khoa học; làm rõ phân cấp thẩm quyền theo A30.
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory`.

8. **`requirements.lock.txt`**
   - Hash baseline cũ: `066b3b80c84026d4aa495e6731c5069e61ab7ca8b6de18d70ff9ab848d506792` (từ `4c24da2`).
   - Hash hiện tại: `7eb50097473de7a25f851307432bf7d4de9e765a38966d01f436fef1a44638d4` (từ `a715a21`, 2026-10-14).
   - Nội dung thay đổi: đồng bộ lại toàn bộ lockfile Python 3.11 với `==` (`numpy==2.2.6`, `pandas==2.3.3`, `pyarrow==23.0.0`, `openai==1.109.1`, `neo4j==5.28.2`, `pytest==9.0.2`, ...). Khớp `validate_dependency_lock()`.
   - Ảnh hưởng: chỉ ảnh hưởng pin gói thực thi, không đổi phạm vi dữ liệu/thời gian/ontology/tham số khoa học.
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory`.

9. **`pyproject.toml`**
   - Hash baseline cũ: `fb8e2d1ada96d5a03ff2303cec5765c923f23d2c1a71abc2bc9d8f20f4c78248` (từ `80897d2`).
   - Hash hiện tại: `4af6978cabab40c070fe5e58efc397f6a431fa5230c98ed79459831a710b0fc5` (từ `a715a21`, 2026-10-14).
   - Nội dung thay đổi: `setuptools==84.0.0` → `81.0.0`, `requires-python >=3.11` → `>=3.10`, pin `==` cho runtime dependencies (`beautifulsoup4==4.14.3`, `pyarrow==23.0.0`, `openai==1.109.1`, `requests==2.32.5`, `neo4j==5.28.2`, `tomli==2.2.1`) khớp với `requirements.lock.txt`.
   - Ảnh hưởng: chỉ ảnh hưởng đóng gói & pin phụ thuộc, tương thích `AGENTS.md §4.8` (Python 3.10/3.11).
   - Kết luận: Đủ căn cứ đưa vào baseline `inventory`.

---

### 2.3 Nhóm Thay Đổi Đã Có Quyết Định / Tu Chính Được Phê Duyệt

10. **`data/manifests/sources.lock.json`**
    - Hash baseline cũ: `f472674e977e8595a4f16eeae0e2560621db68a682f83cba3cd213c870d854df`.
    - Hash hiện tại: `39468ef48f316460d1623eee762dd2ef955ab8a02800f1f554350e0d8f1ce38e`.
    - Nội dung thay đổi: cập nhật `sha256` của `sources/Research_Execution_Plan_v1.0.md` (`c61d08fc...` → `667aa460...`) và `sources/Research_Execution_Plan_v1.1_Patch.md` (`3f1bc9fd...` → `50904646...`) ở commit `1ad90c5`.
    - Quyết định cho phép: `amendments/AMEND-2026-001.yaml` và `decisions/decision_log.jsonl#L7` (`d_source_baseline_amend_20261028`).
    - Ảnh hưởng: đồng bộ checksum của nguồn giao thức; không sửa `sources/`; vượt `inspect_source_lock()` (`PASS`).
    - Kết luận: Đủ căn cứ đưa vào baseline `inventory` (tuyệt đối không sửa tệp để quay về hash cũ).

11. **`config/ontology.yaml`**
    - Hash baseline cũ: `9d3345a3f12e2c4641179710abf3904b1175a3181ea2d63987b022195b7c1262`.
    - Hash hiện tại: `51bb40fbaa29cc8ab76acd4e52787914bccf7c1eea703a9bce0ec171c5f1e9dd`.
    - Nội dung thay đổi: nâng từ Ontology 1.x lên `ontology_version: '2.0'` ở `f68a498` (`+172/-63` dòng).
    - Quyết định cho phép: `amendments/AMEND-2026-003.yaml` và `decisions/decision_log.jsonl#L34` (`ontology_v2_0_approval_post_arm1_pass_arm2_defer_20261125`).
    - Ảnh hưởng: ảnh hưởng ontology cho giai đoạn extraction/KG (Stage 4.9+), không chi phối phép đếm/kiểm chứng `inventory` Stage 4.4 nhưng được đưa vào `resolved_config`/`ontology_rules` của bundle.
    - Kết luận: Đủ căn cứ đưa vào baseline `inventory` (đã có quyết định phê duyệt hợp lệ).

12. **`config/schema.yaml`**
    - Hash baseline cũ: `6eb1a66ffdf19ff7b720e41d61eaab5aa25526fca569c022ccc93465ae71a6f2`.
    - Hash hiện tại: `42148ec276d86d16298263687af141db894b01018449c027215161049b9520bc`.
    - Nội dung thay đổi: mở rộng từ khung tối thiểu lên 22 bảng hợp đồng qua `af674fd`, `494f7f3`, `239b794`, `74de546`, `f34a7b4`, `88e2fd7` (`+820/-10` dòng so với `c909f1b`), bao gồm toàn bộ bảng Stage 4.4 (`raw_inventory`, `retrievals`, `source_versions`, `source_revision_edges`, `body_variants`, `missing_coverage_ledger`, `provenance_recovery_ledger`) và Stage 4.5 (`documents`, `document_memberships`, `exact_duplicate_groups`, `near_duplicate_candidates`, `document_lineage_edges`).
    - Quyết định cho phép: chuỗi quyết định `decisions/decision_log.jsonl#L35..L39`, `#L51..L58` (`m1_c3_*`, `m1_capture_01`, `m1_retrieval_f3_*`, `m1_retrieval_f4_01`, `m1_body_parser_02`, `m1_s45_contract_02`) khóa **12/22** bảng (`audit-schema` `12/22 PASS`).
    - Ảnh hưởng: khóa chặt hợp đồng bảng `inventory` (Stage 4.4–4.5); **10 bảng Stage 4.9+ vẫn chưa khóa và bị chặn ở giai đoạn sau**.
    - Kết luận: Đủ căn cứ đưa vào **baseline phạm vi `inventory`**, với điều kiện tường minh không chứng nhận 10 bảng Stage 4.9+ cho các mode sau.

---

### 2.4 Nhóm Không Thuộc Baseline `inventory` (Thiếu Căn Cứ / Chưa Cấu Hình / Còn Placeholder)

13. **`config/llm_adapter.yaml`**
    - Hash baseline cũ: không có.
    - Hash hiện tại: `null` (tệp không tồn tại trên đĩa).
    - Nội dung & vai trò: định nghĩa local LLM adapter (`init_run(..., mode="extraction")` bắt buộc). `inventory` không gọi LLM (`llm_calls: FORBIDDEN_IN_TICKET_A`).
    - Kết luận: **Không tạo config giả.** Baseline `inventory` ghi nhận tường minh `"config/llm_adapter.yaml": null` trong `unconfigured_optional_files`; baseline này **không bao giờ** cấp quyền `mode="extraction"`, và nếu về sau thêm/sửa `config/llm_adapter.yaml` thì baseline `inventory` tự động mất trạng thái `FROZEN` cho đến khi kiểm chứng lại.

14. **`config/snapshot_cutoffs.yaml`**
    - Hash baseline cũ: `12c81f3c6d0b5447a2c866fc0a0b6668a4cc69a518e2ad9656d67dd1d0247279`.
    - Hash hiện tại: `047d571d082abcb2eb0447f09ff186b3950a68f58513abf4dfbfcbf9bf675a37`.
    - Nội dung thay đổi: ở `494f7f3`, sửa `protocol_version: "v1-draft"`, đổi `corpus_time_window` và đặt `provisional_cutoffs` chỉ từ `SNAP_2025_03` đến `SNAP_2025_12` (thiếu `2026-01..2026-08` trong khi `corpus_time_window.end = 2026-08-31T23:59:59Z`), cùng 3 `fixture_snapshots` (`S1..S3`).
    - Quyết định cho phép: **KHÔNG CÓ** dòng nào trong `decisions/decision_log.jsonl`.
    - Ảnh hưởng: quy định mốc cắt thời gian snapshot Stage 4.16 (ngoài phạm vi `inventory`).
    - Kết luận: **CHƯA ĐỦ CĂN CỨ / THIẾU QUYẾT ĐỊNH — loại khỏi phạm vi phê duyệt của baseline `inventory`** (cần rà soát & khóa trước Stage 4.16).

15. **`config/entity_catalog.yaml`**
    - Hash baseline cũ: không có (tệp thêm mới ở `494f7f3`).
    - Hash hiện tại: `04c46d482a5f6dcd24b27a2f1b6b52d7d645beafef5d3dc69c133b85aab88adb`.
    - Nội dung: chứa sẵn 5 thực thể fixture thử nghiệm ở dòng 28–32 (`John Doe: person_john_doe`, `Acme Corp: org_acme_corp`, `Beta LLC: org_beta_llc`, `Jane Smith: person_jane_smith`, `TechCorp: org_techcorp`).
    - Quyết định cho phép: **KHÔNG CÓ** dòng nào trong `decisions/decision_log.jsonl`.
    - Ảnh hưởng: vi phạm `AGENTS.md §4.3` (mẫu thử trong cấu hình sản xuất) nếu dùng ở Stage 4.8+ thực thể/quan hệ; không dùng trong `inventory` Stage 4.4.
    - Kết luận: **CẦN SỬA & THIẾU QUYẾT ĐỊNH — loại khỏi phạm vi phê duyệt của baseline `inventory`** (phải làm sạch & phê duyệt riêng trước Stage 4.8+).

16. **`configs/kge.yaml`**
    - Hash baseline cũ: không có; hash hiện tại: `eff3ba360b8bfd21e98effee29a1ac9dcddf313fd2e955e64922977a0db7a5c2` (không đổi từ `3e867d0`).
    - Nội dung: tham chiếu `TO_BE_FROZEN_W2` / `TO_BE_FROZEN_W4` theo `configs/protocol_v1.yaml`.
    - Kết luận: **CHƯA ĐẾN GIAI ĐOẠN KHÓA (M2) — loại khỏi baseline `inventory`.**

17. **`configs/statistics.yaml`**
    - Hash baseline cũ: không có; hash hiện tại: `1258e43430732cf94a304b92cbbca052b735ce7c9bc98ee457d31aad51691361` (không đổi từ `3e867d0`).
    - Nội dung: tham chiếu `TO_BE_FROZEN_W7` theo `configs/protocol_v1.yaml`.
    - Kết luận: **CHƯA ĐẾN GIAI ĐOẠN KHÓA (M4) — loại khỏi baseline `inventory`.**
