# S410-DEV-02 — Báo cáo phục hồi & kiểm độc lập 149 claim VnExpress

- **Audit ID / Run ID:** `S410-DEV-02` / `arm1_r2_seed20261129_8d5778a0`
- **Trạng thái phân tầng (`AGENTS.md §5.1`):**
  - Đợt phục hồi log lịch sử (`S410-DEV-02`): **`EXECUTED`** trên dữ liệu Dev + archive `S44-004` (`NEW` artifact chỉ đọc dưới `docs/audit/S410-DEV-02/`; không chép log vào `data/stage_4_4_runs/`, không sửa dữ liệu Dev gốc, không gán nhãn lại, không crawl/gọi API, không đụng `data/locked_test/`).
  - Kết quả xác minh độc lập đầy đủ chuỗi **log → capture → raw bytes → văn bản → đoạn trích**: **`149 / 149`** (`100.00%`) trong nhóm phục hồi VnExpress, tức **`149 / 319`** (`46.71%`) trên toàn mẫu Dev đã khóa.
  - Còn lại trên mẫu Dev `319` claim: **`170 / 319`** (`53.29%`) vẫn ở `TIME_BASIS_UNVERIFIED` (`134` Tuổi Trẻ chưa có archive capture trong `v3.1` + `36` VnExpress có bản Wayback nhưng thiếu đoạn trích).
  - Guard [`_approved_temporal_inputs()`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/adjudicate.py#L130), `Gate A`, `G1/G2` và `Stage 4.11` production **tiếp tục đóng / BLOCKED**.

---

## 1. Khóa phạm vi & Nguồn archive đã kiểm hash

- **Archive đầu vào:** `kg-data-pre-gate-a-audit-v1.tar.zst` (`SHA-256: 9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184`, khớp bản khóa `S44-004`).
- **Bản khóa phạm vi:** [scope_lock.json](scope_lock.json) (`SHA-256: 8f095112aef44a3f2201fdb1a1fdd5ebb063fc87706b9e57aefb0eeeb841da96`).
  - Mẫu số gốc toàn mẫu Dev: **`319` claim** (`60` bài / `60` nhóm tin).
  - Nhóm phục hồi được chọn từ DEV-01 (`PRIMARY_NO_CAPTURE_ALT_ARCHIVE_PROOF_FILE_MISSING`): **`149` claim** duy nhất theo `(reading_id, claim_index)` trên **`30` bài `vnexpress_sohoa`**, liên kết tới **`33` phiên bản Wayback ứng viên** (`source_version_id`) qua **`9` file `raw_acquisition_log.jsonl`** (`stage4_4_raw_pilot_v1` và `stage4_4_prod_batch_016..023_historical_vnexpress_v1`).

---

## 2. Kết quả nối log → capture → bytes → đoạn trích (Hai lượt độc lập)

| Chỉ số | Tử số | Mẫu số | Tỷ lệ |
|---|---:|---:|---:|
| Phiên bản Wayback ứng viên nối & xác minh đủ (`sv_recovery_candidates.csv`) | **33** | **33** | 100.00% |
| Log `raw_acquisition_log.jsonl` khớp `evidence_file_sha256` | **9** | **9** | 100.00% |
| **Claim VnExpress xác minh đủ trong nhóm phục hồi (`k / 149`)** | **149** | **149** | **100.00%** |
| **Claim xác minh đủ trên toàn mẫu Dev đã khóa (`k / 319`)** | **149** | **319** | **46.71%** |
| Claim còn thiếu trong nhóm phục hồi (`149 - k`) | **0** | **149** | 0.00% |
| Claim còn thiếu trên toàn mẫu Dev (`319 - k`) | **170** | **319** | 53.29% |
| Vi phạm toàn vẹn (bytes / URL / header / Lượt 1 ≠ Lượt 2) | **0** | **149** | 0.00% |

### Căn cứ xác minh kỹ thuật cho 33 phiên bản & 149 claim
1. **Không dùng thời điểm thay thế:** Toàn bộ `33 / 33` sự kiện trong archive đều mang `event_type = raw_acquisition`, `provenance_status = complete`, `http_status = 200`, `acquisition_mode = historical_wayback_article`, `archive_original_matches_url = true`, `archived_original_url == url`, `final_url` khớp `v3.1`, đồng thời trường `archive_or_revision_datetime` khớp chính xác cả header HTTP **`memento-datetime`** lẫn timestamp `/web/<YYYYMMDDHHMMSS>id_/` trong `final_url`, và khớp `content_hash_sha256` / `content_bytes` với raw `.bin` trên disk. Đặc biệt, trên **`149 / 149` claim**, `probe_target_datetime` khác `archive_or_revision_datetime` nên không bị dùng nhầm.
2. **Kiểm định đoạn trích trên chính bản Wayback (không dùng mù offset `R*.txt`):**
   - Trong `149` claim đạt, có **`104 / 149` claim** dịch chuyển vị trí `[wb_start, wb_end)` trong `body_variant` bản Wayback so với offset `[start, end)` trong `annotator_package/articles/R*.txt`.
   - Do `adjudicated.jsonl` chưa lưu sẵn trường `evidence_text_hash`, **SHA-256 từng đoạn trích (`audit_computed_span_hashes`) được tính trong lượt audit này** từ `R*.txt[start:end]` và đối chiếu khớp tuyệt đối với lát cắt `wb_text[wb_start:wb_end]` trên bản Wayback.
   - Có **`12` claim** xuất hiện trong `>= 2` capture Wayback hợp lệ; cả 2 lượt đều chọn capture sớm nhất có đủ bằng chứng cho claim đó.
   - Trong `30` bài `vnexpress_sohoa`: `12` bài có đủ mọi claim được xác minh; **`18` bài ở trạng thái hỗn hợp** (có `k` claim đạt ở bản Wayback hiện có và phần claim còn lại thuộc nhóm `36` claim thiếu đoạn trích trên bản Wayback đó, chẳng hạn `R12` có `5` claim đạt và `6` claim còn thiếu).

---

## 3. So sánh mốc cũ vs mốc capture xác minh lại & ảnh hưởng tại các cutoff Dev

- Độ trễ `(verified_evidence_observed_at - old_dev_evidence_observed_at)` trên `149` claim đạt (so với mốc `publisher_declared_published_at` cũ trong `Arm 1 R2`): min = **`+0.0219` ngày**, median = **`+1.0900` ngày**, max = **`+55.7186` ngày** (`149 / 149` đều muộn hơn mốc cũ; giữ nguyên artifact Dev gốc).
- Kiểm tra tính đủ điều kiện `observed_at <= cutoff_utc` tại 3 cutoff Dev đã đăng ký trong [`replay_manifest.json`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/outputs/v4_stage7_dev_replay/20261125_v2_0_d1/replay_manifest.json):

| Cutoff Dev đã đăng ký | Không đổi — Đủ điều kiện | Không đổi — Bị loại | **Đổi `ELIGIBLE → EXCLUDED`** | Đổi `EXCLUDED → ELIGIBLE` |
|---|---:|---:|---:|---:|
| **`Dev-T1`** (`2025-08-31T23:59:59+00:00`) | 36 | 108 | **5** (`R12::c003, c006, c007, c008, c009`) | 0 |
| **`Dev-T2`** (`2026-02-28T23:59:59+00:00`) | 84 | 65 | 0 | 0 |
| **`Dev-T3`** (`2026-08-31T23:59:59+00:00`) | 149 | 0 | 0 | 0 |

- **`5` claim đổi trạng thái tại `Dev-T1`** đều thuộc bài **`R12`**: mốc tự khai cũ là `2025-07-15T15:17:15+00:00` (trước `2025-08-31`), nhưng bản lưu Wayback sớm nhất chứng minh được đoạn trích chỉ xuất hiện ngày `2025-09-09T08:32:06+00:00` (sau `Dev-T1`, nên bị loại `FUTURE_EVIDENCE` tại `Dev-T1`).

---

## 4. Điểm dừng & kế hoạch cho 170 claim còn lại

1. **Hoàn tất điểm dừng S410-DEV-02:** Đã xác minh độc lập `k = 149 / 149` claim trong nhóm phục hồi (`149 / 319` mẫu Dev đã khóa, còn `0` claim chưa giải thích trong nhóm `149`); giữ `_approved_temporal_inputs()`, Gate A và Stage 4.11 đóng.
2. **134 claim Tuổi Trẻ (`tuoitre_congnghe`):** Tiếp tục giữ đủ trong mẫu số `319`; bước tiếp theo là xét riêng một đợt tra cứu archive công khai có giới hạn theo danh sách URL đã khóa.
3. **36 claim VnExpress còn lại:** Bản Wayback hiện có thiếu đoạn trích; hướng tiếp theo là tìm **revision khác của cùng bài có chứa đoạn trích**, sau đó mới xác minh log/capture tương ứng cho revision đó.

### Artifact đầu ra của S410-DEV-02
- [scope_lock.json](scope_lock.json) (`SHA-256: 8f095112aef44a3f2201fdb1a1fdd5ebb063fc87706b9e57aefb0eeeb841da96`)
- [sv_recovery_candidates.csv](sv_recovery_candidates.csv) (`33` dòng, `SHA-256: d224589bcbb7b944c30956f3f79ade6ede9a6553fb69b66453952556ce02484a`)
- [recovery_trace.csv](recovery_trace.csv) (`149` dòng, `SHA-256: f5dfc4337f448504c52b7e303833e62fb8b4998be76c03b6fdea26b4a07bfaec`)
- [recovery_summary.json](recovery_summary.json)
