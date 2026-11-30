# S410-DEV-03 — Báo cáo tra cứu & xác minh bản lưu công khai cho 30 URL Tuổi Trẻ (134 claim)

- **Audit ID / Run ID:** `S410-DEV-03` / `arm1_r2_seed20261129_8d5778a0`
- **Trạng thái phân tầng (`AGENTS.md §5.1`):**
  - Cuộc đối soát Tuổi Trẻ (`S410-DEV-03`): **`EXECUTED`** trong đúng ngân sách **60 lượt dò chính** HTTP GET tới trang replay Wayback/Memento công khai (`https://web.archive.org/web/{ts}id_/{url}`, không dùng search/CDX API, không chạy lại Stage 4.3, không đụng `data/locked_test/`).
  - Kết quả xác minh độc lập hai lượt cho **`tuoitre_congnghe`**: **`29 / 30` URL** truy cập được và **`127 / 134` claim (`94.78%`)** xác minh đủ chuỗi **URL → capture (`Memento-Datetime`) → raw bytes → `tuoitre_parser_v2` → đoạn trích** (`0` vi phạm toàn vẹn).
  - **Độ phủ thời gian mới trên toàn mẫu Dev đã khóa (`319` claim):** **`(149 + 127) / 319 = 276 / 319` (`86.52%`)**, gồm `149 / 185` VnExpress (`S410-DEV-02`) và `127 / 134` Tuổi Trẻ (`S410-DEV-03`).
  - Guard [`_approved_temporal_inputs()`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/adjudicate.py#L130), `Gate A`, `G1/G2` và `Stage 4.11` production **tiếp tục đóng / BLOCKED**.

---

## 1. Khóa phạm vi & Ngân sách dò trước khi gửi request

- **Bản khóa:** [scope_lock.json](scope_lock.json) (`SHA-256: 84682f808fa562327bffbdbdc494a685decb7f90f2228d67999add1920e2b4e9`).
  - Chọn đúng `source_id = tuoitre_congnghe` từ `S410-DEV-01` `claim_trace.csv`: **`30` `primary_url` duy nhất**, **`134` claim**, giữ nguyên mẫu số Dev **`319`**.
  - Hai mốc dò đăng ký trước cho mỗi URL: (`1`) ngày đăng tự khai (`old_dev_evidence_observed_at`) và (`2`) cutoff Dev đầu tiên đã đăng ký kể từ ngày đó (`Dev-T1: 2025-08-31T23:59:59Z`, `Dev-T2: 2026-02-28T23:59:59Z`, `Dev-T3: 2026-08-31T23:59:59Z`). Không có cặp trùng timestamp -> **`60` lượt dò chính** trong ngân sách.

---

## 2. Kết quả truy vấn Wayback/Memento & Nhật ký mạng ([request_log.jsonl](request_log.jsonl))

- **Tổng lượt dò chính đã chạy:** **`60 / 60`** (`66` attempt tính cả `6` lượt retry có giới hạn; `SHA-256 request_log.jsonl`: `cdf671f13838a3db8c410789a223ad06403618a187b92514028f45230a183265`).
  - Lượt chạy đầu (nhịp 1 giây/lượt) lấy đủ `10 / 10` capture cho 5 URL đầu (`R16, R10, R22, R23, R40`), sau đó gặp giới hạn kết nối TCP `Connection refused` ở lượt 11–13 (`R45` cả 2 mốc và `R55` mốc 1) nên ngắt mạch theo quy tắc. Chạy tiếp phần ngân sách còn lại (trong giới hạn 60 lượt chính) với nhịp 5 giây/lượt hoàn tất toàn bộ 60 lượt dò:
    - **`56 / 60`** lượt dò trả về HTTP `200` + `Memento-Datetime` khớp timestamp `/web/<ts>id_/` và `archived_original_url == primary_url`.
    - **`4 / 60`** lượt dò cuối cùng lỗi `NETWORK_OR_ARCHIVE_UNREACHABLE`: lượt 11–12 (`R45` cả 2 mốc bị `Connection refused`), lượt 13 (`R55` mốc 1 bị `Connection refused`, nhưng mốc 2 lượt 14 thành công), lượt 35 (`R36` mốc 1 `timed out`, nhưng mốc 2 lượt 36 thành công).
- **Tổng hợp theo URL (`30` URL Tuổi Trẻ):**
  - Truy cập được và có capture HTTP 200 hợp lệ: **`29 / 30` (`96.67%`)**.
  - Archive từ chối kết nối (chưa kiểm tra được bản lưu): **`1 / 30` (`3.33%` — `R45`: `https://tuoitre.vn/ai-se-no-nhu-bong-bong-dot-com-2025101008022702.htm`)**.

---

## 3. Xác minh từng claim bằng parser & đối chiếu độc lập ([claim_trace.csv](claim_trace.csv))

| Hạng mục (`S410-DEV-03`) | Tử số | Mẫu số | Tỷ lệ |
|---|---:|---:|---:|
| URL Tuổi Trẻ truy cập được (`CAPTURE_FOUND`) | **29** | **30** | 96.67% |
| **Claim Tuổi Trẻ xác minh đủ (`k / 134`)** | **127** | **134** | **94.78%** |
| Missing — Archive không truy cập được (`ARCHIVE_UNREACHABLE_OR_BLOCKED`, bài `R45`) | **7** | **134** | 5.22% |
| Missing — Không thấy capture qua 2 mốc dò (`NO_CAPTURE_IN_PROBED_TIMESTAMPS`) | **0** | **134** | 0.00% |
| Missing — Lỗi parser (`PARSER_ERROR` sau giải nén `gzip`) | **0** | **134** | 0.00% |
| Missing — Capture thiếu đoạn (`CAPTURE_MISSING_CLAIM_SPAN`) | **0** | **134** | 0.00% |
| Vi phạm toàn vẹn (raw bytes / header / URL / Lượt 1 ≠ Lượt 2) | **0** | **134** | 0.00% |

- **Parser & Wire bytes:** Lưu nguyên raw HTTP wire bytes tại `raw_responses/{sha256}.bin`; xử lý giải nén `gzip` (`wire_encoding=gzip` hoặc `identity`), phân tích bằng `tuoitre_parser_v2`, đối chiếu trực tiếp văn bản chuẩn hóa và tính lại SHA-256 từng đoạn trên chính bản Wayback (không mù quáng dùng offset `R*.txt`). Trên toàn bộ `127` claim đạt, `wb_offset_shifted_vs_rtxt = false` (`0 / 127` dịch offset).
- **Độ trễ thời gian & Cutoff Dev trên `127` claim Tuổi Trẻ đạt:**
  - Độ trễ `(verified_capture_at - old_dev_evidence_observed_at)`: min = **`+0.0041` ngày** (~5.9 phút), median = **`+0.0532` ngày** (~1.28 giờ), max = **`+4.8836` ngày**.
  - Kiểm tại 3 cutoff Dev (`Dev-T1`: 38 eligible / 89 excluded; `Dev-T2`: 96 / 31; `Dev-T3`: 127 / 0): **`0 / 127` claim Tuổi Trẻ đổi trạng thái đủ điều kiện**.

---

## 4. Tổng hợp toàn mẫu Dev đã khóa (`319` claim) & Quyết định sau DEV-03

| Đầu báo / Nguồn bằng chứng | Xác minh đủ | Chưa xác minh (`TIME_BASIS_UNVERIFIED`) | Mẫu số | Trạng thái tại cutoff Dev |
|---|---:|---:|---:|---|
| `vnexpress_sohoa` (`S410-DEV-02` — archive S44-004) | **149** | **36** (bản Wayback thiếu đoạn) | **185** | **5** claim `R12` chuyển `ELIGIBLE → EXCLUDED` tại `Dev-T1` (capture `2025-09-09` > `2025-08-31`) |
| `tuoitre_congnghe` (`S410-DEV-03` — Wayback replay HTTP GET) | **127** | **7** (`R45` bị `Connection refused`) | **134** | **0** claim đổi trạng thái tại `Dev-T1 / Dev-T2 / Dev-T3` |
| **Tổng mẫu Dev đã khóa (`Arm 1 R2`)** | **276 (86.52%)** | **43 (13.48%)** | **319** | **5** claim `R12` bị loại tại `Dev-T1` |

### Kết luận & Bước kế tiếp
1. **Không phải thiếu dữ liệu ở Tuổi Trẻ:** `29/30` URL (`127/134` claim) đều có bản capture công khai khớp nguyên văn đoạn trích qua chính `tuoitre_parser_v2`; `7` claim còn lại của `R45` là do archive từ chối kết nối lúc bị giới hạn nhịp 1s (không phải HTTP 404 hay thiếu span).
2. **Hai nhánh xử lý cho `43` claim còn thiếu (tách biệt theo từng báo):**
   - `7` claim Tuổi Trẻ (`R45`): có thể chạy 2 lượt dò bù đơn lẻ với nhịp 5 giây nếu cần đóng 30/30 URL.
   - `36` claim VnExpress (trong `18` bài hỗn hợp): giữ riêng cho đợt tìm **revision khác của cùng bài có chứa đoạn trích**.
3. **Điểm dừng:** Giữ [`_approved_temporal_inputs()`](file:///D:/User/HUCE/HK1_2627/3.%20MLOps+/Code/evolving-kg-drift/src/kg_pipeline/adjudicate.py#L130), `Gate A`, `G1/G2` và `Stage 4.11` production đóng.

### Artifact của S410-DEV-03
- [scope_lock.json](scope_lock.json) (`SHA-256: 84682f808fa562327bffbdbdc494a685decb7f90f2228d67999add1920e2b4e9`)
- [request_log.jsonl](request_log.jsonl) (`66` dòng attempt / `60` primary requests, `SHA-256: cdf671f13838a3db8c410789a223ad06403618a187b92514028f45230a183265`)
- [claim_trace.csv](claim_trace.csv) (`134` dòng, `SHA-256: 36c4aeb66ee07a364c2fa8a5562739d2f1f518363a77285534e63ef495900daf`)
- [dev03_summary.json](dev03_summary.json) & [fetch_summary.json](fetch_summary.json)
