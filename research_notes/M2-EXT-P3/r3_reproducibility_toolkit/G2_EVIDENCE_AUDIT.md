# Kiểm toán Bằng chứng Cổng G2 (M1 Data/KG Quality)

- **Ngày rà soát:** `25/12/2026`
- **Trạng thái G2 hiện hành:** **`SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION`** (`scientific_certified = false`)
- **Nguyên tắc:** Kiểm toán chỉ đọc hồ sơ hiện có. **KHÔNG** tự chứng nhận G2/G3, **KHÔNG** tạo nhãn hay giả lập người chấm thứ hai, **KHÔNG** khóa phụ lục ngưỡng thay cho chủ dự án và reviewer.

---

## 1. Danh sách kiểm kê bằng chứng (Đầy đủ / Thiếu / Chưa xác minh)

| Hạng mục | Bằng chứng thực tế trong kho | Trạng thái | Ghi chú kiểm toán |
|---|---|---|---|
| **Khóa lấy mẫu (`sampling_lock.json`)** | Được tham chiếu trong `submission_manifest.json` và `G2-R2-20261218/manifest.json` (`sha256 = 0b5edcee69033da8d3eedaa27a10ef2892891182f40dee96c33060efb01fe212`) | **ĐẦY ĐỦ** | Đã khóa trước thời điểm nộp bản `owner_v1` |
| **Gói mẫu trống & toàn vẹn nguồn** | `outputs/g2_annotation/g2_std_v1_owner_v1/`, `g2_std_v1_owner_v2/`, `pack_sha256 = f4d43dab...` (`blank_template_integrity = PASS`) | **ĐẦY ĐỦ** | Lưu ý khác biệt thông tin giữa v1 và v2: mẫu v2 bổ sung căn cứ thời gian C/D và thông tin dự đoán F (`G2-R2-20261218/REPORT.md:7`) — cần ghi nhận khi diễn giải bất đồng! |
| **Bản nộp người chấm 1 (`owner_v1`)** | `outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216/` (`zip_sha256 = 8bbfec62...`, 6 CSV, 99 bài A/B + 426 bộ ba, 122 mục C–F, 0 lỗi schema/ontology, 416/426 khớp trích dẫn nguyên văn + 10 sau chuẩn hóa khoảng trắng) | **ĐẦY ĐỦ (đơn người chấm)** | `semantic_sha256 = ad57c995...`; không thay thế chấm kép |
| **Điểm mô tả người chấm 1 (`score_report`)** | `g2_owner_v1_score_report.json` (`EXECUTED`): Pool A T10 thô `P=57.34%, R=32.93%, F1=41.84%`; HT `P=56.61%, R=35.73%, F1=43.81%`; Pool B-only `F1=55.47%`; C+D temporal `60/63 = 95.24%` (`n>=45`); E rejection `21/32 = 65.62%` (`7/8` lỗi tại `NON_ASSERTED_NEGATED`); F copy `19/20 = 95.0%` (`n>=15`) | **ĐẦY ĐỦ (đơn người chấm)** | Lưu ý 4 tầng `zero_claim` chỉ có `stratum_n = 1` và 18/20 bài `zero_claim` chứa 45 bộ ba gold bị bỏ sót |
| **Đóng gói bộ phát mù R2 (`G2-R2-20261218`)** | `outputs/g2_annotation/G2-R2-20261218/` gồm `01_R2_AB_28.zip` (`921b2f88...`), `02_R2_CDEF_26.zip` (`1129fd15...`), `03_F_AFTER_LOCK.csv` (`c4e3dcee...`), `AB_PRIVATE.csv` (`ca3ff6f7...`), `REGISTER_54.csv` (`cdaaf9b5...`), `ADJUDICATION.csv` (`f472618f...`), `manifest.json`; bản repack tại `runs/G2-R2-20261218-repack-20261224T033628/` | **ĐẦY ĐỦ (chuẩn bị)** | Đúng 54 đơn vị (`A=24, B=4, C=6, D=8, E=8, F=4`). Lưu ý: `G2-R2-20261218/REPORT.md` xác nhận *"chưa gửi gói"* tại ngày 18/12; bản repack 24/12 tồn tại trong `runs/`, nhưng **chưa có biên bản xác nhận đã giao thực tế cho người thứ 2** |
| **Xác nhận độc lập của người chấm 2** | Không tìm thấy biên bản/mã người chấm 2, xác nhận chưa xem nhãn `owner_v1`, hoặc timestamp giao nhận | **THIẾU** | Bắt buộc trước khi ghép R1–R2 |
| **Bài nộp hoàn chỉnh 54 đơn vị của người chấm 2** | Không có thư mục submission thứ 2 trong `outputs/g2_annotation/submissions/` | **THIẾU** | Chưa có CSV A/B (28 bài), C (6), D (8), E (8), F (4), và phiếu `03_F_AFTER_LOCK.csv` sau khóa |
| **Bảng đo đồng thuận trước phân xử (pre-adjudication)** | `outputs/g2_annotation/G2-R2-20261218/REGISTER_54.csv` có **54/54 dòng trống** (`r1_ref`, `r2_ref`, `status`, `case_ids`, `reviewer`, `reviewed_at` đều rỗng) | **THIẾU** | Phải tính riêng theo trường (A/B tập bộ ba, C/D tách NA temporal, E theo loại quyết định, F ma trận 3 nhãn + đúng/sai) |
| **Nhật ký phân xử bất đồng (`ADJUDICATION.csv`)** | `outputs/g2_annotation/G2-R2-20261218/ADJUDICATION.csv` **chỉ có đúng 1 dòng tiêu đề (0 ca)** | **THIẾU** | Chưa có bất kỳ ca phân xử nào; bắt buộc ghi `evidence_ref`, `rule_ref`, `reason`, `final_value`, `adjudicator`, `decided_at`, `supersedes` |
| **Bản gold sau phân xử & chấm lại có phiên bản** | Không có artifact gold adjudicated hay báo cáo điểm so sánh R1 vs adjudicated | **THIẾU** | Phải giữ nguyên bản đơn người chấm và gắn cờ đơn người chấm cho phần ngoài 54 đơn vị |
| **Phụ lục ngưỡng số G2 được phê duyệt & khóa** | `docs/audit/m1_acceptance_design_v3/quality.md` ghi rõ: **`Status: PROPOSED / NOT APPROVED; NUMERIC THRESHOLDS ABSENT`**. Đã rà soát toàn bộ `111` dòng trong `decisions/decision_log.jsonl`: **không có** quyết định khóa phụ lục ngưỡng G2 | **THIẾU (BLOCKER)** | Điểm `owner_v1` đã được xem trước — cần giải trình tính độc lập của ngưỡng, mẫu xác nhận, mẫu số, xử lý NA, độ phủ tối thiểu và thời điểm khóa (cấm ghi lùi ngày) |
| **Kiểm thử pytest cho `score_g2_owner_v1.py`** | `G2-R2-20261218/REPORT.md:47` ghi nhận: pytest cho scorer cũ bị Windows Application Control chặn DLL `_socket` của Python 3.11 trong `.venv` (khi kiểm tra ngày 18/12) | **CHƯA XÁC MINH LẠI** | Lưu ý không ảnh hưởng đến việc kiểm gói offline `verify.py`, nhưng cần chạy lại bằng Python 3.12 nếu muốn xác nhận lại scorer |
| **Truy nguyên nguồn gốc lỗi F1 thấp (Pool A)** | Chưa có báo cáo giải quyết `works_at` (92/167 FN, mất 18/21 TP qua 3B-1), `integrated_into` (0 TP / 22 FN / 3 FP), `developed_by` (39/61 FP) và `7/8` lỗi phủ định Pool E | **CHƯA XÁC MINH / CHỜ SAU KHI KHÓA NHÃN** | Phải chờ khóa nhãn độc lập R2 trước khi mở truy nguyên để tránh lộ đáp án |

---

## 2. Chốt chặn tối thiểu cần hoàn tất để xét G2

1. **Tách quy trình duyệt ngưỡng khỏi nhãn:** Chủ dự án và reviewer ký duyệt phụ lục ngưỡng G2 trong `decisions/decision_log.jsonl` kèm hash và giải trình rõ việc điểm `owner_v1` đã được xem (nếu không chứng minh được độc lập, chỉ giữ kết quả mô tả).
2. **Hoàn tất chấm mù 54 đơn vị (theo đúng thứ tự):**
   - Giao `01_R2_AB_28.zip` trước → nhận & khóa 2 CSV + ghi SHA-256 + timestamp + xác nhận độc lập.
   - Sau khi khóa A/B mới giao `02_R2_CDEF_26.zip` → nhận & khóa 4 CSV.
   - Sau khi khóa F mới giao `03_F_AFTER_LOCK.csv` để đối chiếu 4 mã.
3. **Đo đồng thuận trước phân xử** trên `REGISTER_54.csv` (chốt tổng `AGREED + ADJUDICATED + OPEN == 54`; còn `OPEN` thì dừng chứng nhận).
4. **Phân xử & lưu vết bất biến** trong `ADJUDICATION.csv` và xuất gold + score report phiên bản mới trong thư mục mới (không ghi đè `owner_v1`).
5. **Báo cáo giới hạn hiện hành:** Cho đến khi đủ 4 mục trên, **mọi báo cáo (kể cả báo cáo R3 ngày 26/12/2026) chỉ được phép dẫn G2 ở trạng thái `BLOCKED / SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION`**, và chỉ trình bày kết quả M2/P3 ở phạm vi Dev.

## 3. Liên quan tới gói `G2-R2-20261218-PHANPHAT*.zip` trong `runs/`
Trong `runs/G2-R2-20261218-repack-20261224T033628/` tồn tại các gói repack (`release/`, `release_final/`, `roundtrip*/`, `source_build/`). Sự tồn tại của tệp ZIP repack **không** phải bằng chứng đã phát cho người chấm hay đã nhận bài nộp. Cần xác nhận bằng nhật ký giao nhận thực tế của chủ dự án.
