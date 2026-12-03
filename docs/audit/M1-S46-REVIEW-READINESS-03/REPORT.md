# M1-S46-REVIEW-READINESS-03 — Thu hẹp parser v3, chứng minh tái lập checkout LF sạch và khóa lô hiệu chuẩn 60 body

Ngày: 2026-12-03 (Asia/Bangkok). `network_requests: 0`. Không chạy Stage 4.6 production, không thu thập dữ liệu mới, giữ nguyên gói `m1_s46_ready_02`, không tự điền nhãn review nội dung.

## 1. Tóm tắt nghiệm thu theo phạm vi

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Thu hẹp parser v3 (`stage_4_6.py`) | **IMPLEMENTED / TESTED** | Bắt buộc đủ cặp `meta.pubdate` + `meta.its_publication` cho nhánh VnExpress; chỉ fallback JSON-LD khi lỗi `"Invalid control character"` và canonical khớp; `33 passed`, Ruff PASS. |
| Đồng bộ đóng gói (`prepare_stage46_package.py`) | **IMPLEMENTED / TESTED** | `load_and_verify_policy()` đối chiếu `config/filter_policy_v3.yaml` == `default_policy()`, chặn mismatch; tách decision ID v3, sửa lỗi trùng baseline ID & ghi lặp khi `root == workspace`. |
| Chẩn đoán chỉ đọc trên 5.147 membership | **EXECUTED (read-only diagnostic)** | `5.147 PASS` (`5.146` trong cửa sổ, `1` ngoài cửa sổ); `16/16` ca mục tiêu đổi trạng thái, `0` thay đổi ngoài 16 ca. Không phải nghiệm thu corpus hay claim time. |
| Tái lập từ checkout LF sạch + khôi phục cục bộ | **VERIFIED (local restore & preflight)** | Commit `c689e10`, 100% LF (`crlf: 0`), khôi phục bản sao vật lý artifact ngoài Git vào `/tmp/clean-s46-replay-c689e10`, `m1_s46_ready_03_lf` đạt `technical_status=PASS`, `scientific_status=BLOCKED`. |
| Hàng đợi review 3 nhánh & lô hiệu chuẩn 60 body | **PREPARED (chờ nhân lực review)** | `4.948` eligible (`2.598` kw=true + `2.350` kw=false, `0` null) + `1` ngoài cửa sổ + `8` blocked = `4.957` body; lô 60 body khóa `SHA-256: 861ca5fe…`. |
| Stage 4.6 production & nghiệm thu khoa học | **BLOCKED (chưa thực thi)** | Chưa có review nội dung (phụ thuộc nhân lực) và `audit["pending"] == 0` vẫn bị chặn thật bởi 8 ca body pending (`4` HOLD longform + `4` `TITLE_SAPO_ONLY`). |

## 2. Chi tiết các bản sửa & kiểm chứng

1. **Thu hẹp parser `publication_content_review_v3` ([`stage_4_6.py`](../../../src/kg_pipeline/stage_4_6.py), commit `c50c08b`):**
   - Nhánh VnExpress chỉ dựa vào metadata mới bắt buộc có **cả** `meta.pubdate` và `meta.its_publication` khớp nhau sau chuyển đổi UTC; chỉ có một trong hai → `PUBLICATION_MISSING_OR_UNOWNED`.
   - Nhánh JSON-LD hỏng chỉ cho phép fallback sang `article:published_time` (khi canonical khớp) nếu lỗi là `json.JSONDecodeError` với `"Invalid control character"`; mọi lỗi cú pháp bất kỳ hoặc trùng khóa JSON-LD → `PUBLICATION_INVALID_JSONLD`.
   - Bộ test hồi quy ([`test_stage46_review_regressions.py`](../../../tests/kg_pipeline/test_stage46_review_regressions.py)): **`33 passed in 35.89s`**, **`ruff check --no-cache .`: All checks passed!**.
   - Chẩn đoán chỉ đọc trên toàn bộ 5.147 membership ([parser_before_after_5147.json](parser_before_after_5147.json)): `16/16` ca mục tiêu đạt `PASS`, `0` thay đổi ngoài 16 ca.

2. **Chứng minh tái lập từ checkout LF sạch ([clean_lf_checkout_receipt.json](clean_lf_checkout_receipt.json), commit `c689e10`):**
   - Giải nén sạch từ Git (`git archive c689e10`) vào `/tmp/clean-s46-replay-c689e10`: `all_checked_files_pure_lf = true` (`crlf: 0` trên toàn bộ mã và config).
   - Khôi phục bản sao vật lý (`copytree`/`copy2`, không symlink) cho `runs/m1_gate_a_run_01`, `runs/m1_s45_exec_01` và `inputs_s46/document_bundle.json`. (Lưu ý: khôi phục cục bộ chỉ chứng minh quy trình hoạt động, chưa thay thế bản sao lưu trên thiết bị/kho độc lập.)
   - Chạy `scripts/prepare_stage46_package.py --run-id m1_s46_ready_03_lf`:
     - `producer_code_fingerprint_sha256_lf`: `d7720d89e87d18418080e2a4afc75f4ade806e797ca23c0514d7ca194b7a81b1`
     - `input_manifest_sha256_lf`: `0bd9cd5e71ef19512431fcf3b8ecb1b99bc30ec3a79d8e6167864ef8f4dca4ec`
     - `preflight`: `technical_status = PASS`, `scientific_status = BLOCKED`, `content_reviews = 0`, `producer_executed = false`, `stage46_tables_empty = true`, `ready_02_untouched = true`.

3. **Hàng đợi review 3 nhánh & lô hiệu chuẩn 60 body:**
   - [review_eligible_queue.jsonl](review_eligible_queue.jsonl): **`4.948` body** (`2.598` `keyword_matched=true`, `2.350` `keyword_matched=false`, `0` null).
   - [review_out_of_window_queue.jsonl](review_out_of_window_queue.jsonl): **`1` body** ngoài cửa sổ thời gian (giữ trong ledger & mẫu audit rejected, không cần review domain).
   - [review_blocked_evidence_queue.jsonl](review_blocked_evidence_queue.jsonl): **`8` body** (`4` HOLD longform + `4` `TITLE_SAPO_ONLY`). **Lưu ý chặn nghiệm thu thật:** `audit_is_accepted()` yêu cầu `audit["pending"] == 0`, nên ngay cả khi review xong 4.948 body eligible, Stage 4.6 vẫn chưa thể PASS khoa học nếu 8 ca này chưa được giải quyết ở upstream/quyết định phạm vi riêng.
   - **Lô hiệu chuẩn 60 body** ([calibration_batch_60.jsonl](calibration_batch_60.jsonl), [calibration_batch_60_manifest.json](calibration_batch_60_manifest.json)): chọn tất định (`seed=20261203`, `stratified_source_keyword_month_round_robin_sha256_v1`), `15` body mỗi tầng × 4 tầng (`vnexpress_sohoa|kw=True/False`, `tuoitre_congnghe|kw=True/False`), trải đều qua các tháng, `SHA-256: 861ca5fe2da0b7a904e779297b5c08318d9869b455426968de9d6b5025a6a3a7`. **Phụ thuộc nhân lực:** 0/60 body đã được người review đọc; không dùng AI tự điền nhãn.
