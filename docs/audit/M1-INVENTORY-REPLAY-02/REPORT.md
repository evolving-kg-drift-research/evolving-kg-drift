# M1-INVENTORY-REPLAY-02 — Sửa `M1-REPLAY-FINDING-01` (`vnexpress_soft404_destination_v1`) và chạy lại đối soát trên dữ liệu thật

## 1. Kết luận & Trạng thái (`AGENTS.md §5.1`)

- **Kết luận về `M1-REPLAY-FINDING-01`:** **ĐÃ KHẮC PHỤC VÀ XÁC MINH TRÊN DỮ LIỆU THẬT** trong phạm vi `NEW_RUN_ONLY` (`m1_inventory_replay_02`). Toàn bộ `5/5` bản ghi pilot `https://vnexpress.net/404.html` từ `stage4_4_raw_pilot_v1` đã bị chặn khỏi strict input, khỏi `raw_source_versions` và khỏi `document_memberships` strict; payload trang lỗi HTML `bb508538…` (**62.301 byte**, không trích được thân bài hợp lệ — đính chính lại cách gọi "blob rỗng" ở ghi chú trước) đã bị loại hoàn toàn khỏi hạ nguồn strict trong khi vẫn bảo toàn `14` bản ghi `retrievals` / `source_versions` và `provenance_recovery_ledger`.
- **Trạng thái (`EXECUTED / VERIFIED` cho đợt replay-02):** Đã chạy CLI thật ngoại tuyến (`0` request mạng) trên workspace cô lập mới `outputs/m1_inventory_replay_02/workspace/` với đầu vào khớp 100% `M1-INVENTORY-REPLAY-01`, không ghi đè `outputs/m1_inventory_replay_01/`.
- **Biên dự án giữ nguyên:** `Gate A` (`FAIL` do thiếu Stage 4.3 trong workspace cô lập và `BLOCKED` ở `A-005/A-007/A-010`), `audit-schema` (`8/20 PASS`, `BLOCKED`), `G1/G2`, `Stage 4.10` (`304/319` Dev), `Stage 4.11+`, `v3.1`, và `data/locked_test/` giữ nguyên đóng; không tự chuyển sang extraction hay KGE.

## 2. Bản sửa có phiên bản & khóa đầu vào

- **Quyết định `decisions/decision_log.jsonl` (dòng `56`):** `m1_vnexpress_soft404_destination_v1_20261202` (`NEW_RUN_ONLY`, bảo toàn nguyên vẹn prefix `105.223` byte SHA-256 `a0c04c74…`; hash mới `178bc5d71fd8e7c7ed92655b437cf67f84aba102e5e182cae46c6c860f1ed68e`).
- **Phiên bản hóa hợp đồng & thay đổi mã/test (commit `38a3814094b4921a409343c7cb5084356f04ae33`):**
  - `src/kg_pipeline/inventory.py` (`SHA-256: daf9f3323b8c48385022c55c17450ed06b809cd748099728fdf9251cc92588b8`): Nâng `ELIGIBILITY_RULE = "acquisition_success_v3"`, định nghĩa `SOFT404_DESTINATION_RULE_VERSION = "vnexpress_soft404_destination_v1"` và `is_vnexpress_soft404_destination()` chỉ phân tích `final_url` thực tế (`scheme in {"http", "https"}`, hostname chính xác `vnexpress.net`, path chính xác `/404.html`, bỏ qua query/fragment); bổ sung vào `outcome_block()` (sau nhánh `SOFT404_CANONICAL_V2`) để trả mã `"SOFT404_VNEXPRESS_DESTINATION_V1"`, ghi `rule=vnexpress_soft404_destination_v1` trên dòng `final_url` trong `provenance_recovery_ledger` và ghi `soft404_destination_rule_version` trong `input_lock.json`.
  - `src/kg_pipeline/retrieval_evidence.py` (`SHA-256: 3134c5d37f92e6d0a44bd75c8540af6a19fab0eed884743ffa566c1b47be1fc0`): Dùng chung `outcome_block()` và `is_vnexpress_soft404_destination()` dưới `files=True` để phát hiện mọi dòng soft-404 bị gắn `strict_source_input_eligible=True` sai ngay cả khi file/hash/record khớp 100%.
  - `tests/kg_pipeline/{test_inventory.py, test_retrieval_evidence_files.py, test_source_revision_edges.py}`: Tái hiện ca pilot `vnexpress.net/404.html` (kèm query/fragment), test verifier với bản ghi bị gắn strict sai dù khớp toàn bộ hash, test đối chứng âm (`404` trong slug, host khác, subdomain `cdn.vnexpress.net`, `requested_url=/404.html` với `final_url` hợp lệ), và cập nhật prefix `acquisition_success_v3` tại các assertion hợp đồng eligibility.
- **Khóa đầu vào giống hệt `M1-INVENTORY-REPLAY-01` ([`scope_lock.json`](scope_lock.json), [`input_manifest.json`](input_manifest.json)):** `27/27` log (`20.983.460` byte), `5.168/5.168` blob `.bin` (`1.662.329.089` byte, `blobs_digest_sha256: 20ffcb838194712132f3f4191e9790fc308bb9e6bdad47a5d1a737893f906f85`), `reclassification_decisions.parquet` (`aa16f2e8…`, `9` dòng, không thêm 5 ID pilot), tổng `30` tệp chứng cứ/manifest, `0` tệp dư.

## 3. So sánh đối chứng Replay-01 → Replay-02 & Kết quả CLI

| Chỉ số | Replay-01 | Replay-02 | Sai khác & Giải thích |
|---|---:|---:|---|
| Retrieval tổng (`retrievals`) | 5.271 | **5.271** | Giữ nguyên toàn bộ record để truy vết (`0` mất, `0` dư) |
| Retrieval strict | 5.210 | **5.205** | `-5` (`5` bản ghi pilot `vnexpress.net/404.html` bị chặn) |
| Retrieval bị chặn (`strict=False`) | 61 | **66** | `+5` (`52` `FAILURE_OR_CONFLICT` + `9` `SOFT404_CANONICAL_V2` + `5` `SOFT404_VNEXPRESS_DESTINATION_V1`) |
| Wayback capture adapter cấp | 1.882 | **1.882** | Không đổi (`1.882/1.882` ledger + tính lại độc lập khớp) |
| Live strict, capture `null` | 3.328 | **3.323** | `-5` (đúng `5` bản ghi pilot chuyển từ strict live `null` sang bị chặn) |
| Blob thuộc tập strict (`raw_source_versions`) | 5.148 | **5.147** | `-1` (loại blob HTML lỗi `bb508538…`, **62.301 byte**) |
| `document_memberships` strict | 5.148 | **5.147** | `5.147/5.147` có `body_variant_id` hợp lệ (`0` null, `0` `BODY_EXTRACTION_NOT_READY`) |
| `body_variants` / `document_clusters` | 4.739 | **4.739** | Không đổi (vì `bb508538…` trước đó không trích được thân bài) |
| Blob thuần bất lợi (`raw_inventory` non-strict) | 20 | **21** | `+1` (`bb508538…` nay là `PARTIAL_ACQUISITION_EVIDENCE`, `strict_input_eligible=False`) |
| `verify_retrieval_evidence(..., files=True)` | 0 issue | **0 issue** | Không còn soft-404 lọt qua; thử giả mạo `strict=True` trên bản ghi pilot thật bị chặn ngay bằng `EVIDENCE_OUTCOME_BLOCKED:SOFT404_VNEXPRESS_DESTINATION_V1` |

- **Lệnh CLI (`outputs/m1_inventory_replay_02/cli_logs/`):** `init-run` (`exit 0`, `source_lock_status=PASS`), `inventory --verify-inputs` (`exit 0`, tạo đủ `15/15` bảng Parquet), `verify --gate A` (`exit 2`, `A-002/003/004/006/008/009/011=PASS`, `A-005/007/010=BLOCKED`, `A-001=FAIL`), `audit-schema` (`exit 2`, `8/20 PASS`, `BLOCKED`).
- **Kiểm soát âm trên dữ liệu thật:** Còn `0` bản ghi strict trỏ về `vnexpress.net/404.html`, trong khi `58` URL strict có chứa chuỗi `"404"` ở slug bài hợp lệ hoặc timestamp Wayback vẫn được giữ `strict=True` (xem chi tiết từng dòng trong [`comparison.jsonl`](comparison.jsonl) và [`summary.json`](summary.json)).

## 4. Các giới hạn & blocker giữ nguyên (không nới gate)

1. **Stage 4.3 thiếu trong workspace cô lập:** Là giới hạn phạm vi replay (`A-001=FAIL`); không chạy lại thu thập Stage 4.3.
2. **21 blob thuần bất lợi (`PARTIAL_ACQUISITION_PROVENANCE`):** Vẫn nằm trong `raw_inventory` để truy vết (`A-005=BLOCKED`), không xóa khỏi input lock.
3. **`CONFIG_BASELINE` & `audit-schema` (`12` bảng `BLOCKED`):** Chưa cập nhật/đóng băng ở đợt này; xử lý riêng ở đợt hợp đồng dữ liệu kế tiếp.
4. **`source_revision_edges = 0`:** Ghi nhận để đánh giá tính khả thi nghiên cứu ở chặng sau; không tự tạo revision giả tạo.
5. **Sao lưu độc lập S410 (`DeviceId 0` SSD vật lý duy nhất):** Blocker hạ tầng vẫn mở.
