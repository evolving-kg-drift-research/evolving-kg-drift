# M1-S46-CALIBRATION-PREP-04 — Khóa lô hiệu chuẩn v2 đủ 18 tháng, đường xử lý 8 ca body và kiểm soát hồ sơ

Ngày: 2026-12-03 (Asia/Bangkok). `network_requests: 0`. Chưa chạy Stage 4.4/4.5/4.6 production, chưa tăng thu thập dữ liệu, không tự điền nhãn hay giả tên reviewer.

## 1. Đối chiếu 5 tiêu chí điểm dừng

| # | Tiêu chí điểm dừng | Trạng thái | Bằng chứng |
|---|---|---|---|
| 1 | **Lô v2 khóa đủ 18 tháng** | **HOÀN THÀNH** | [calibration_batch_60_v2.jsonl](calibration_batch_60_v2.jsonl) (`SHA-256: 6f1e8f63…`), [manifest](calibration_batch_60_v2_manifest.json): `60` body (`15` × `4` tầng), phủ đủ **`18/18` tháng** (`2025-03`–`2026-08`, `missing_months = []`), kèm [rubric v1](calibration_review_rubric_v1.md). |
| 2 | **Kết quả review thực tế & đối soát 60 bài (hoặc trạng thái nhân lực)** | **CHỜ NHÂN LỰC REVIEW (0/60)** | `human_review_status = NOT_STARTED_AWAITING_HUMAN_REVIEWERS`, `independent_review_status = NOT_STARTED`, `ai_prelabeling_performed = false`. Không tự tạo reviewer/nhãn bằng AI. |
| 3 | **Hướng xử lý có căn cứ cho 8 ca body** | **HOÀN THÀNH** | [eight_body_cases_plan.md](eight_body_cases_plan.md) & [title_sapo_4_html_audit.json](title_sapo_4_html_audit.json): 4 longform có phương án `tuoitre_parser_v3` ở upstream (`sp-detail-content`, giữ `title/sapo = null`); 4 `TITLE_SAPO_ONLY` xác nhận 4/4 là `NON_TEXT_PRIMARY_MEDIA` (`5`–`238` ký tự + `1`–`6` ảnh), cần quyết định phạm vi nghiên cứu riêng. |
| 4 | **Ước tính công review phần còn lại từ thời gian đo được** | **CHƯA CÓ SỐ ĐO THỰC TẾ** | Phụ thuộc hoàn toàn vào việc hoàn thành ít nhất một phần lô hiệu chuẩn 60 bài bởi người review thật (trường `review_duration_seconds` đã được chuẩn bị sẵn trong `review_template`). |
| 5 | **Hồ sơ đã commit & tình trạng sao lưu độc lập** | **ĐÃ COMMIT HỒ SƠ; CHƯA CÓ SAO LƯU ĐỘC LẬP NGOÀI MÁY** | Toàn bộ hồ sơ `M1-S46-EVIDENCE-RECONCILIATION-01`, `M1-S46-REMEDIATION-02`, `M1-S46-REVIEW-READINESS-03`, `M1-S46-CALIBRATION-PREP-04` và `docs/PROGRESS.md` được commit có kiểm soát (không commit `outputs/`). Artifact ngoài Git (`runs/m1_gate_a_run_01`, `runs/m1_s45_exec_01`, `document_bundle.json`) hiện **chỉ tồn tại trong thư mục làm việc cục bộ `outputs/`** (bản `/tmp` chỉ phục vụ kiểm thử); cần người dùng sao lưu sang ổ đĩa/kho độc lập và đối chiếu SHA-256 theo [OUT_OF_GIT_ARTIFACTS.md](../M1-S46-PREEXEC-REVIEW-01/OUT_OF_GIT_ARTIFACTS.md). |
