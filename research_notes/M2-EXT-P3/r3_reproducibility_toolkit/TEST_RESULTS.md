# Kết quả Kiểm thử Bộ công cụ Tái lập R2–R3 (`TEST_RESULTS.md`)

- **Ngày chạy:** `25/12/2026` (UTC: `2026-12-24T20:46:28Z`)
- **Môi trường:** Windows · Python `3.12.10` · NumPy `2.5.5` · Matplotlib `3.11.2` (backend `Agg`, không dùng GPU/WSL, không đọc checkpoint thật)
- **Lệnh thực thi:** `python -B -X utf8 research_notes\M2-EXT-P3\r3_reproducibility_toolkit\test_toolkit.py`
- **Tầng kiểm chứng:** **`TESTED` (fixture tổng hợp)** — *không đồng nghĩa xác nhận R3 thật hay chứng nhận cổng G2/G3.*
- **Kết quả:** **`27 / 27 PASS`** (`166,414 s`, `exit code = 0`, 0 lỗi, 0 skip).

## Lỗi phát hiện và đã vá trong lúc kiểm thử
- **Lượt 1 (`23/24 PASS`, `1 ERROR`):** `test_pending_visualize_and_report` phát hiện `report_builder.py` gọi `check_safe_output_dir(out_path.parent, allow_existing_empty=True)`, chặn nhầm việc xuất tệp báo cáo Markdown **mới** vào thư mục an toàn đã có tệp khác.
- **Bản vá:** Thêm `check_safe_output_file(out_file)` trong `toolkit_common.py` (vẫn chặn ghi đè tệp tồn tại và chặn ghi vào `runs/`/R1/R2/R3/`locked_test`/thư mục bảo vệ) và cập nhật `report_builder.py`.
- **Tối ưu test nhẹ tài nguyên:** Chuyển baseline `r2_base` sang `setUpClass` + `copytree` và bổ sung 3 ca kiểm tra khớp 1-1 với `protocol_matrix.json` (`test_extra_orphan_file`, `test_native_parity_fail`, `test_post_analysis_factor_isolation_and_non_pooling`).
- **Lượt 2:** **`27/27 OK`**, thời gian giảm từ `244,223 s` xuống `166,414 s`.

## Danh sách 27 ca kiểm thử đạt
1. `test_bad_hash` — Phát hiện sai `checkpoint_sha256` (`FAIL`).
2. `test_dtype_mismatch` — Phát hiện sai dtype `float32` vs `float64` (`FAIL`).
3. `test_duplicate_model_id` — Phát hiện trùng `model_id` khai báo trong receipt phụ (`FAIL`).
4. `test_extra_orphan_file` — Phát hiện tệp NPZ thừa ngoài kế hoạch 168 (`FAIL`).
5. `test_file_order_independent_pairing` — Ghép theo `model_id` không phụ thuộc thứ tự ghi/tên tệp (`PASS`).
6. `test_identical_pass` — Hai run giống hệt nhau đạt `PASS` (`168/168`), riêng `raw_rng_state_snapshot` giữ `NOT_VERIFIED` (chuyển sang `NOT_VERIFIED` tổng thể khi bật `--strict-all-checks`).
7. `test_incomplete_r3_blocks` — R3 mới xong `2/4` block → `INCOMPLETE` (`84 PASS / 84 INCOMPLETE`, cấm xuất `PASS`).
8. `test_manifest_mismatch` — Phát hiện sai `manifest_sha256` (`FAIL`).
9. `test_missing_model_id` — Phát hiện thiếu cặp NPZ+receipt (`INCOMPLETE`, cấm xuất `PASS`).
10. `test_missing_r3_directory` — Chưa có thư mục R3 → `INCOMPLETE` (`R2 PASS`, `R3 INCOMPLETE`).
11. `test_missing_receipt` — Phát hiện orphan NPZ thiếu receipt (`FAIL`).
12. `test_missing_required_field` — Thiếu trường bắt buộc `plan_sha256` → `NOT_VERIFIED` (chặn `PASS`).
13. `test_nan_inf_detected` — Phát hiện `NaN` trong mảng `E` (`FAIL`).
14. `test_native_parity_fail` — Phát hiện sai khác `1e-15` trong `native.json` (`FAIL`).
15. `test_one_element_diff` — Phát hiện sai một phần tử `1e-12` (`E_n_diff_bits = 1`, `FAIL`, không hạ epsilon).
16. `test_pending_visualize_and_report` — Sinh 6 PNG placeholder đóng dấu `PENDING`, xuất báo cáo `PENDING` không chứa `{{...}}`, chặn ghi đè báo cáo cũ.
17. `test_post_analysis_factor_isolation_and_non_pooling` — Chặn suy biến hình học Procrustes, xác nhận `pooling_performed=False` & `n_independent_blocks_max=4`.
18. `test_post_analysis_kitagawa_and_delta_r` — Bảo toàn đồng nhất thức Kitagawa `1e-12`; xác nhận `Delta_r` L2 và `1 − cosine` tách biệt khi vector chỉ đổi chuẩn.
19. `test_post_analysis_non_pooling_comparison` — Xác nhận đối chiếu R3−R2 không gộp mẫu.
20. `test_post_analysis_procrustes_v1_v2_and_stats` — Khôi phục xoay Procrustes v1/v2 `< 1e-12`, kiểm tra `rank_fraction`, xác nhận `exact p = 0.125` ở `n = 4`.
21. `test_resume_metrics_segmented_properly` — Phân đoạn đúng `24` lượt hoàn tất + `1` lượt gián đoạn do resume (`PASS`).
22. `test_safety_guards_and_no_overwrite` — Chặn ghi vào `runs/p3_full168_r2`, `p3_full168_r3`, `data/locked_test/`, thư mục không rỗng; xác nhận `--dry-run` không tạo tệp.
23. `test_shape_mismatch` — Phát hiện sai shape mảng `R` (`FAIL`).
24. `test_truncated_metrics_incomplete_fail` — Phát hiện `metrics.jsonl` bị cắt cuối / thiếu newline (`FAIL`).
25. `test_verify_outputs_json_and_csv` — Xuất đủ 4 tệp JSON/CSV và chặn ghi đè thư mục đầu ra.
26. `test_volatile_metadata_diff_still_pass` — Khác `created_at_utc`, `workers`, `seconds`, `max_launch_s`, `file_sha256`, `payload_sha256` nhưng trùng số học & schedule → `PASS`.
27. `test_wn18rr_1170_rejected` — Phát hiện rò rỉ tệp `WN18RR_1170` trong thư mục 168 mô hình (`FAIL`).
