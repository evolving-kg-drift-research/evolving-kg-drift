# M1-S45-INDEPENDENT-REVIEW-02 — Audit đối chiếu lần hai

Phạm vi: kiểm lại artifact Stage 4.4–4.5, bằng chứng lineage, hàng đợi và lô 60 bài. Không chạy producer, không sửa artifact, không gán nhãn, không truy cập mạng trong lần này.

## Kết luận

**Stage 4.5 tiếp tục PASS trong phạm vi kiểm chứng. Finding S46-HANDOFF-01 vẫn OPEN khi sử dụng hàng đợi trong workspace mới. Không phát hiện sai lệch mới trong phạm vi audit.**

Không cần replay upstream để sửa lỗi bàn giao. Nội dung body vẫn tồn tại và khớp hash; đây không phải mất dữ liệu hoặc sai kết quả trích xuất.

## Phương pháp và biên nhận

1. Chạy lại nguyên script `../M1-S45-INDEPENDENT-REVIEW-01/verify_artifacts.py` bằng Python WSL, qua importlib và chuyển `HERE` sang thư mục audit mới để không ghi đè biên nhận cũ. Hash script: `8e3b544bc39c31e09d721bd427bb46d566966dba1a49a7b84d0c2a4782cfab6a`. Kết quả mới: [verification.json](verification.json).
2. So kết quả và toàn bộ danh mục hash với audit lần một: [rerun_receipt.json](rerun_receipt.json). **5.193/5.193 tệp trong phạm vi có hash không đổi**, không thêm/thiếu đường dẫn; kết quả kiểm tương đương lần trước.
3. Kiểm theo cách thứ hai trực tiếp trên Parquet: so multiset đầy đủ trường của retrievals/source_versions/raw_inventory giữa hai run Stage 4.4; nối membership theo mapping; kiểm raw hash, retrieval IDs, body hash và cờ chất lượng; kiểm locator với cả workspace cũ và mới. Biên nhận: [second_method.json](second_method.json).
4. Gọi lại `evaluate_stage_4_5_readiness` từ mã của workspace đã khóa, dùng input manifest thực tế và hash tính lại. Biên nhận: [readiness.json](readiness.json). Hai tiến trình kiểm đều hoàn tất exit 0.

## Kết quả chi tiết

| Kiểm tra | Kết quả lần hai |
|---|---|
| Exact clusters | 4.957/4.957 khớp sau ánh xạ; canonical mới hợp lệ |
| Near duplicates | 1.608/1.608 khớp cặp, score, decision và thuộc tính đối chiếu |
| Lineage | 218/218 khớp cả 13 trường; 0 thiếu/thừa; Parquet cũ/mới giống byte |
| Copy-origin evidence | 218 hồ sơ, 245 hits; raw/body hash và span khớp, không lỗi basis ATTESTED |
| Manifest input/output Parquet | 7/7 physical hash và row count khớp |
| Retrievals Stage 4.4 | 5.205/5.205, mọi trường dữ liệu khớp |
| Source versions Stage 4.4 | 5.205/5.205, mọi trường dữ liệu khớp |
| Raw inventory Stage 4.4 | 5.147/5.147, mọi trường dữ liệu khớp |
| Membership mapping | 5.147 dòng, 0 lỗi đối chiếu, 0 lỗi FK |
| Quality flags | Chỉ 4 longform thay HOLD bằng VERIFIED_EMAGAZINE_REGION; giữ MISSING_TITLE/MISSING_SAPO |
| Queue partition | 4.952 eligible + 1 ngoài cửa sổ + 4 blocked = 4.957 body duy nhất |
| Body ở parent mới | 4.957/4.957 tồn tại, đúng hash |
| Lô hiệu chuẩn | Đúng tập 60 bài; không đổi nội dung sau ánh xạ |
| Stage 4.5 readiness | schema/input/evidence/execution/Gate A PASS, 0 blocker |

## S46-HANDOFF-01 — Tái hiện và làm rõ phạm vi

- **Severity:** HIGH đối với gói bàn giao sử dụng độc lập trong workspace mới; không làm Stage 4.5 thất bại và không phải corruption.
- **Files:** `docs/audit/M1-S45-PARSER-V3-REPLAY-01/review_queue_v3_eligible.jsonl`, `review_queue_v3_out_of_window.jsonl`, `review_queue_v3_blocked.jsonl`; đều tái hiện từ dòng 1.
- **Expected:** locator phải có root/producer rõ ràng, resolve được và khớp hash trong gói bàn giao.
- **Actual:** 4.957 dòng vẫn có `body_file` dưới `runs/m1_gate_a_run_01/`, trong khi workspace mới `outputs/m1_s44_parser_v3_preexec_01/workspace` không chứa run đó. **60/60 bài hiệu chuẩn** cũng không mở được bằng locator này từ workspace mới.
- **Bằng chứng bổ sung:** locator mẫu mở được từ workspace lịch sử `outputs/m1_a005_scope_01/workspace`; body tại đó và body canonical ở parent mới có cùng hash `9f8a2541c3bd3c1cd2f91b47a13371e59f61a327141ec022ef67ecf6c6f2de5b`. Vì thế không được diễn giải “đường dẫn không tồn tại trong workspace mới” thành “body không còn ở đâu cả”.
- **Root cause confirmed:** locator còn thuộc run cũ, ID trong queue đã thuộc run mới. Chưa xác minh mã sinh queue, không gán lỗi cho script cụ thể.
- **Reproduce:** resolve `workspace_mới / queue[0].body_file` (không tồn tại); resolve cùng đường dẫn từ workspace cũ (mẫu tồn tại, hash khớp); tra ID mới trong `body_variants.parquet` để lấy `body_blob_relative_path` và resolve từ parent mới (tồn tại, hash khớp).
- **Minimal fix:** phát hành bản queue mới lấy locator từ Parquet parent mới, kèm manifest khai báo workspace/producer và hash. Một thiết kế khác có thể khai báo phụ thuộc rõ ràng vào workspace lịch sử, nhưng hướng khuyến nghị là bàn giao tự đủ trong workspace mới. Không sửa queue lịch sử hoặc chọn lại 60 bài.
- **Acceptance:** mọi locator tồn tại và đúng hash, tập body/membership và partition giữ nguyên, toàn bộ 60 bài mở được, không sinh nhãn từ template.
- **Status:** REPRODUCED / OPEN; lần này chỉ audit, chưa triển khai fix.
- **Remaining blockers:** locator bàn giao, review nội dung, phê duyệt modality và sao lưu độc lập chưa được xác nhận.

## Giới hạn

Không chạy pytest toàn repo, không kiểm mọi raw blob ngoài phạm vi bằng chứng đã đọc, không human-review 60 bài, không kiểm phục hồi từ kho độc lập, không mở Stage 4.6 hoặc các gate downstream. Không có sửa đổi production code/config/test trong lần audit này. Các artifact và kết quả audit cũ được giữ nguyên. Hồ sơ REVIEW-02 chưa commit.
