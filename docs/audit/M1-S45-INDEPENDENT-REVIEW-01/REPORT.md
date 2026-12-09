# M1-S45-INDEPENDENT-REVIEW-01 — Review độc lập artifact và bàn giao Stage 4.6

Ngày: 2026-12-03 (Asia/Bangkok).
Phạm vi: Stage 4.5 replay, bằng chứng nguồn, hàng đợi review và ánh xạ 60 bài.
Không chạy producer Stage 4.4/4.5/4.6; không sửa artifact lịch sử, policy, decision log hoặc nhãn.
Research-data network requests: 0. Có tra cứu tài liệu W3C PROV trên web; đây không phải thu thập corpus.

## Kết luận

**Stage 4.5: kiểm độc lập PASS trong phạm vi đã kiểm. Bàn giao review Stage 4.6: cần sửa locator trước khi sử dụng trong workspace mới.**
Không cần replay upstream để sửa lỗi locator. Stage 4.6 production vẫn chưa được mở.
Đây là audit kỹ thuật do AI thực hiện, không phải human annotation cho lô 60 bài.

## Bằng chứng được tạo trong đợt này

- `verify_artifacts.py`: script kiểm độc lập bằng Parquet, SHA-256, Counter (không làm mất cạnh trùng như phép so tập), và đối chiếu span.
- `verification.json`: kết quả cùng hash các artifact đã đọc.
- `readiness.json`: gọi lại `evaluate_stage_4_5_readiness` từ đúng mã workspace đã khóa.
- Ruff trên script audit: PASS. Không chạy lại toàn bộ pytest vì không sửa mã pipeline.

Lệnh đã chạy từ repo root, qua Python WSL có pyarrow:
```text
/home/ducan/.venv-evolving-kg/bin/python docs/audit/M1-S45-INDEPENDENT-REVIEW-01/verify_artifacts.py
```
Script ghi `verification.json` bằng chế độ tạo mới (x), từ chối ghi đè kết quả. Khi tái kiểm phải lưu bản script/kết quả vào hồ sơ audit mới; không xóa biên nhận cũ.

## 1. Kết quả đối chiếu trực tiếp

| Hạng mục | Kết quả |
|---|---|
| Mapping | 5.147 membership cũ/mới duy nhất; 4.957 body cũ/mới, ánh xạ nhất quán |
| Exact clusters | 4.957/4.957 khớp membership, body sau ánh xạ và các thuộc tính policy; canonical mới đúng MIN_LEX |
| Near duplicates | 1.608/1.608 khớp cặp sau ánh xạ, score, decision và mọi thuộc tính trừ ID dẫn xuất |
| Lineage | 218/218 khớp **toàn bộ 13 trường**, gồm basis_ref và lineage_edge_id; 0 thiếu, 0 thừa |
| Lineage physical hash | Parquet cũ/mới giống hệt byte |
| Manifest Stage 4.5 | 7/7 input/output Parquet references khớp physical hash và row count |
| Copy-origin evidence | 218 evidence items, 245 hits; raw/body hash và body/raw spans khớp, membership/source-version refs được kiểm; 0 lỗi |
| ATTESTED basis | Không có cạnh ATTESTED thiếu basis hoặc không khớp source-version của evidence item |
| Readiness | schema/input/evidence/execution/Gate A PASS; 0 blockers |
| Queue partition | 4.952 eligible + 1 ngoài cửa sổ + 4 blocked = đủ 4.957 body, không trùng |
| Canonical body files | 4.957/4.957 tồn tại trong parent mới và khớp queue body_text_sha256 |
| Membership refs trong queue | 0 lỗi đối chiếu với bảng parent mới |
| Calibration mapping | 60 ID cũ/mới duy nhất, đúng tập đã khóa và body hash; 0 lỗi |

So 13 trường/byte của lineage mạnh hơn phép so 11 trường báo cáo trước. Điều này kiểm tính tương đương và grounding của artifact; không tự xác nhận các nguồn độc lập hoặc tính đúng của mọi quan hệ nội dung.

## 2. Finding S46-HANDOFF-01

- **Severity:** HIGH đối với tính sử dụng được của bàn giao review; không phủ định kết quả Stage 4.5.
- **Affected files:** `docs/audit/M1-S45-PARSER-V3-REPLAY-01/review_queue_v3_eligible.jsonl`, `review_queue_v3_out_of_window.jsonl`, `review_queue_v3_blocked.jsonl` (bắt đầu từ dòng 1).
- **Expected invariant:** body_file phải resolve trong workspace khai báo của gói, và bytes phải khớp body_text_sha256; reviewer cần truy cập đúng artifact từ locator.
- **Actual:** toàn bộ 4.957 dòng vẫn ghi `runs/m1_gate_a_run_01/body_blobs/...`. Workspace mới `outputs/m1_s44_parser_v3_preexec_01/workspace` không chứa run đó. Số locator thiếu: eligible 4.952, ngoài cửa sổ 1, blocked 4.
- **Evidence:** `verification.json -> queues.*.body_file_missing_in_new_workspace`. Trong cùng phép kiểm, canonical body của `runs/m1_s44_parser_v3_02` tồn tại và khớp hash 4.957/4.957.
- **Root cause vs hypothesis:** xác nhận artifact chứa ID mới nhưng locator thuộc run cũ. Chưa xác định đoạn script nào tạo queue; không suy đoán nguyên nhân ở một dòng mã không được kiểm.
- **Reproduction:** đọc dòng đầu eligible, nối body_file với workspace mới và kiểm tồn tại; kết quả false. Sau đó tra body_variant_id trong Parquet body_variants của parent mới, resolve body_blob_relative_path theo parent run; kết quả tồn tại và khớp hash.
- **Minimal fix:** phát hành queue phiên bản mới, join theo body_variant_id vào Parquet parent đã xác minh. Tạo body_file bằng `runs/m1_s44_parser_v3_02/` + `body_blob_relative_path`. Ghi workspace_root/producer_run_id trong manifest bàn giao mới. Giữ nguyên 3 queue đã khóa và tất cả nội dung/nhãn/mẫu 60 bài.
- **Regression/acceptance:** mọi locator mới tồn tại, hash khớp; body và membership sets giữ nguyên; partition 4.952/1/4 không đổi; mapping 60 bài không đổi nội dung; không tạo review từ template trống. Chạy kiểm riêng cả 60 locator dùng thực tế cho reviewer.
- **Status:** REPRODUCED / OPEN; chưa sửa queue. Không có claim RESOLVED.
- **Remaining blockers:** review thật chưa thực hiện, quyết định modality chưa được phê duyệt, sao lưu độc lập chưa được kiểm chứng.

## 3. Hướng xử lý

1. Sửa bàn giao locator bằng queue mới và manifest hash mới, không replay Stage 4.4/4.5.
2. Cho người review truy cập văn bản thực sự qua gói mới; dùng chính lô 60 nội dung đã khóa. Review của AI, nếu được yêu cầu riêng, phải ghi danh tính AI và không giả human/independent reviewer.
3. Không chuyển 4 bài media sang EXCLUDE khi text_primary_scope_v1 vẫn PROPOSED.
4. Kiểm backup bằng restore + hash tại nơi độc lập khi có đích; đợt audit này không khẳng định đã tồn tại backup.
5. Stage 4.6 cần content reviews và acceptance audit hợp lệ; hiệu chuẩn 60 bài không thay thế việc xử lý 4.952 body.

## 4. Tra cứu và giới hạn

Đã tìm kiếm và đọc [W3C PROV-DM](https://www.w3.org/TR/prov-dm/), đặc biệt derivation, attribution và liên kết entity/activity. Chuẩn này hỗ trợ phân biệt nguồn gốc artifact với diễn giải tính độc lập/chất lượng bằng chứng; không thay thế hợp đồng hay gate của repo.

Không kiểm toàn bộ raw corpus, toàn bộ pytest, mọi gate downstream, hoặc phục hồi trên thiết bị thứ hai. Không human-review 60 bài, không gán nhãn nội dung và không phê duyệt scope thay người phụ trách nghiên cứu. Kiểm hash lịch sử trong lần này không chứng minh mọi file ngoài phạm vi chưa từng bị sửa.
