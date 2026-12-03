# M1-S46-PREEXEC-01 — Chuẩn bị Stage 4.6 và đánh giá nhu cầu dữ liệu

Ngày: 2026-12-03, Asia/Bangkok. **Đã tạm dừng theo chỉ đạo; không chạy Stage 4.6 production.**

## Kết luận và phạm vi nghiệm thu

- Stage 4.5 đã `EXECUTED / VERIFIED`, xem [báo cáo](../M1-S45-EXEC-01/REPORT.md): 5.147 membership, 4.957 cụm, 1.608 near-duplicate candidates, 218 lineage; parent 5.000 tệp không đổi.
- Stage 4.6 đạt **IMPLEMENTED / TESTED + TECHNICAL_PREFLIGHT_PASS** trên run chuẩn bị `m1_s46_ready_02`, workspace `outputs/m1_s46_preexec_01/workspace`.
- **Scientific readiness vẫn BLOCKED:** gói có 0 review nội dung hoàn tất và chưa có nghiệm thu mẫu accepted/rejected. Gói có thể được thực thi sau khi cấp đúng quyết định, nhưng hiện không thể đạt nghiệm thu khoa học của corpus. Không coi việc hoàn thiện producer là hoàn thành review dữ liệu.
- Không cấp `approve_stage_execution` cho Stage 4.6. Thư mục `runs/m1_s46_ready_02/tables/` rỗng; không gọi producer trên dữ liệu thật; `network_requests=0`. Fixture tests có chạy producer trên dữ liệu tổng hợp riêng.
- Schema hiện **14/23 PASS**; 9 bảng downstream còn BLOCKED. G1/G2, Stage 4.11+, handoff M2 và các gate nghiên cứu không được mở.

## Quy tắc đã được người dùng chốt trực tiếp

1. Cửa sổ 01/03/2025–31/08/2026 áp dụng cho **ngày công bố có căn cứ**, theo ngày UTC+07:00. Không thay bằng capture, ngày crawl, ngày sửa hoặc ngày suy từ URL.
2. Từ khóa chỉ hỗ trợ tìm ứng viên. Domain/relation phải có review nội dung gắn hash và span. Không khớp từ khóa không đồng nghĩa ngoài miền.
3. Thiếu/mâu thuẫn ngày giữ pending; nội dung chưa rõ giữ pending. HOLD/title+sapo không được hợp thức hóa bằng một cờ “đã đọc toàn bộ”.

Các chi tiết triển khai được ghi trong [thiết kế](../../superpowers/specs/2026-12-03-stage46-preexec-design.md). Quyết định mới nối tiếp decision log; prefix lịch sử được tính lại và giữ nguyên ở cả repo và workspace mới. Baseline `config_baseline_s46_preexec_v3` chỉ cho mode `inventory`, không phê duyệt đồng loạt các mode downstream. Baseline cũ lưu nguyên byte ở [prior_config_baseline.json](prior_config_baseline.json).

## Thay đổi mã và kiểm chứng

- `src/kg_pipeline/stage_4_6.py`: kiểm chứng publication thuộc đúng bài; ledger từng membership; projection cụm chỉ chứa membership được chấp nhận; kiểm review/span/hash; audit hash-bound; producer bất biến và preflight chỉ đọc.
- `src/kg_pipeline/acceptance_runner.py`: kích hoạt dispatcher 4.6; khóa ontology/reviews/bundle; bắt buộc parent Stage 4.5 thực, đối chiếu output refs với manifest producer; giữ guard phê duyệt thực thi.
- `src/kg_pipeline/contracts.py`, `config/schema.yaml`: typed contracts/FK cho `filter_decisions` và `corpus_filtered`. Pending có decision null, không biến thành EXCLUDE.
- `config/filter_policy_v2.yaml`: chính sách mới; giữ nguyên v1.
- `scripts/prepare_stage46_package.py`, `scripts/profile_stage46_inputs.py`: tạo gói/preflight và chẩn đoán offline; không tự gọi producer 4.6.
- Bốn tệp test `test_stage46_*.py`: RED→GREEN cho ca biên, hash, review, archive URL, ancestry và immutability. Bộ hồi quy liên quan cuối: **91 passed**; thêm đường bundle gzip đã kiểm trong test tích hợp. Ruff toàn repo PASS; W1 PASS mức scaffold/contracts; G1 code checks 4 passed, không phải scientific G1; W7 exit 0 do chưa có freeze tag.
- Không chạy lại toàn bộ pytest của repo. Chưa commit thay đổi đợt này. [Biên nhận kiểm chứng](verification_receipt.json).

## Khóa gói hiện hành

- [Preflight cuối](ready_02/preflight.json): `technical_status=PASS`, `scientific_status=BLOCKED`, 5.147 membership, 4.957 body variants, 0 content review, producer chưa chạy.
- [Input manifest](ready_02/stage_4_6_inputs_manifest.json), [ArtifactRef](ready_02/input_ref.json): SHA-256 `f821f42e74ebfdd91b2bb0c3c11b38369a82a0d29cd60b01e6a7be3827665e53`.
- Fingerprint mã mới: `5cea528672d3bea94fa51fdd73a843cd4539d7da0ec81cc5c7db2bf1e853e212`.
- Raw gốc: 1.661.538.249 byte. Bundle có transport gzip: 670.971.617 byte, SHA-256 `b485d23d2ad22cbbd7217b31e6e55aac412c9ed0549c9948464e29999955696a`. Hash raw/body tính lại theo bytes gốc, không theo bytes nén.
- Workspace Stage 4.5 cũ giữ fingerprint `a3e2e56c…`; ba output Parquet giữ hash đã nghiệm thu. Không dùng mã mới để thay đổi run lịch sử.
- Run chuẩn bị `m1_s46_ready_01` và preflight ban đầu bị BLOCKED được giữ để đối soát; bản mã của nó lưu tại `outputs/m1_s46_preexec_01/preflight01_code.zip` (`80f5cf4d80050b59efbafba39f678179239640384722280509f29367da24d04b`). Run hiện hành là **ready_02**.

## Thực trạng dữ liệu: số liệu nào được phép kết luận

Nguồn hiện hành là [reviewed_profile/data_profile.json](reviewed_profile/data_profile.json), không dùng bản chẩn đoán ban đầu ở thư mục cha.

| Mục | Kết quả | Diễn giải |
|---|---:|---|
| Membership / body variants | 5.147 / 4.957 | Chưa phải số fact hay cạnh KG |
| VnExpress / Tuổi Trẻ | 3.618 / 1.529 membership | Chỉ hai publisher; không đồng nghĩa hai origin độc lập |
| Ngày công bố có căn cứ theo parser hiện hành | 5.131 / 5.147 | Đây là ngày công bố phục vụ phạm vi, không phải chứng nhận thời gian claim |
| Ngày còn chưa giải được | 16 | 5 JSON-LD không hợp lệ; 11 thiếu hoặc chưa gắn được publication với đúng bài |
| Bản có ngày trong cửa sổ | 5.130 | Chẩn đoán lịch, chưa phải quyết định INCLUDE |
| Bản có ngày tháng 09/2026 | 1 | Ngoài cửa sổ đã đăng ký; không mở rộng cửa sổ để giữ bản này |
| Body khớp / không khớp từ khóa | 2.603 / 2.354 | Cả hai nhóm còn cần đánh giá nội dung; không dùng số này làm độ phủ quan hệ |
| HOLD / title+sapo-only | 4 / 4 | Giữ riêng để kiểm bằng chứng vùng bài |
| Retrieval có archive_datetime | 1.882 / 5.205 | Metadata capture, không tương đương mọi claim có bằng chứng thời gian |
| Review nội dung được bàn giao | 0 | Không được tự điền reviewer/nhãn để mở gate |
| Độ phủ 11 quan hệ, entity lặp, multi-hop QA, anchor/power | Chưa đo | Chưa đủ căn cứ kết luận dữ liệu đủ hoặc nghiên cứu thất bại |

Có bản ghi ở cả 18 tháng trong cửa sổ, nhưng phân bố bài không chứng minh số snapshot khả thi hoặc độ mạnh thống kê. Kết quả Dev 304/319 claim trước đây vẫn chỉ thuộc mẫu Dev đó, không được suy rộng lên corpus này.

## Có cần tăng cường/làm giàu dữ liệu không?

**Cần làm giàu bằng chứng và nhãn trước; chưa có căn cứ cho thu thập đại trà.** Hiện chưa đo được thiếu quan hệ nào hoặc thiếu entity/transition nào, nên tăng số URL có thể chỉ tăng chi phí review và trùng tin.

Thứ tự quyết định tiếp theo:

1. **Khép 24 membership cần đối soát**: 16 ca publication và 8 ca chất lượng body, đã kiểm không giao nhau. Ưu tiên bytes đã lưu. Không tìm được căn cứ thì giữ pending; không thay ngày bằng crawl/capture. Danh sách khóa: [reconciliation_scope.json](reconciliation_scope.json).
2. **Review nội dung theo body variant**, tái sử dụng cho các membership cùng body hash; nguồn/ngày vẫn xét riêng từng membership. [review_queue.jsonl](review_queue.jsonl) có 4.957 dòng ID/hash/body locator và cờ chất lượng. Xem [hướng dẫn](REVIEW_AND_RUN.md). Không bắt buộc sửa toàn bộ nhãn v3; nhãn cũ chỉ được tái sử dụng khi đối chiếu được đúng version/span/ontology.
3. Khi có quyết định đủ căn cứ, khóa gói review mới và chạy đúng Stage 4.6 theo lệnh riêng. Audit cả accepted/rejected; unresolved hoặc bất đồng audit không thành PASS. Giữ mẫu số và ledger đầy đủ.
4. Sau Stage 4.6 PASS, làm pilot Stage 4.7 theo đặc tả (30–50 bài nhiều thời điểm), đánh giá chất lượng entity/relation/evidence. Chỉ từ đó quyết định tái trích xuất/đánh lại nhãn ở các nhóm lỗi cụ thể.
5. **Chỉ mở bổ sung có mục tiêu** nếu bảng coverage cho thấy thiếu quan hệ, thiếu bằng chứng primary-origin, thiếu entity tồn tại qua nhiều mốc hoặc thiếu đường QA. Mỗi đợt khóa nguồn, cửa sổ, đơn vị, ngân sách request và tiêu chí dừng trước khi thu nhận; không lựa theo drift/RR/H1. Chưa cấp ngân sách mạng mới trong đợt này.
6. Tiếp tục các phần CORE sau handoff dữ liệu: canonical snapshots/G1/G2, TransE ba seed, alignment/null calibration, QA panel và thống kê. Kết quả nghiên cứu H1/H2 chưa được tạo hoặc chứng minh bởi đợt chuẩn bị này.

## Giới hạn và điểm dừng

Đã dừng trước production Stage 4.6, không tự chạy Stage 4.7 hoặc mở các gate sau. Gói vẫn local trong `outputs/` và chưa có chứng nhận replay từ clone sạch/kho chia sẻ cho đợt mới; cần đóng gói/commit có kiểm soát sau review. Các thay đổi không liên quan sẵn có của người dùng được giữ nguyên.

Chẩn đoán ban đầu từng báo 1.824 xung đột identity vì chưa giải URL Wayback về original URL; không được dùng con số này để suy ra thiếu dữ liệu. Đã sửa bằng helper hiện có, có test tái hiện, lưu nguyên kết quả cũ và xuất `reviewed_profile/`. Preflight ban đầu cũng so sánh cả `historical_window.rationale`; đã sửa chỉ so sánh start/end, có test phản ánh cấu hình thật. Không hạ ngưỡng hoặc đổi cửa sổ để vượt kiểm tra.
