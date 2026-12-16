# M1 · Sẵn sàng Stage 4.10 · 13/12/2026

**Đã kiểm tra đầu vào thật. Chưa chạy Stage 4.10 Production.** [Runner độc lập](../../../src/kg_pipeline/stage410_production.py) và [kiểm thử](../../../tests/kg_pipeline/test_stage410_production.py) ở mức IMPLEMENTED / TESTED. [Báo cáo lần đầu](../../../outputs/m1_s410_readiness_20261213/summary.json) và [lần hai](../../../outputs/m1_s410_readiness_20261213_v2/summary.json) đều được giữ nguyên. [Manifest v2](../../../outputs/m1_s410_readiness_20261213_v2/manifest.json) gắn hash tệp đầu vào, cấu hình, mã và đầu ra.

## Nguồn bằng chứng

Đối chiếu bằng ID và hash giữa Stage 4.6, bản bàn giao 4.9, nội dung sạch, các chỉ mục 4.4, hai đợt expansion và HTML lưu cục bộ. Kiểm tra span, ontology, nguồn gốc từng claim và Q7. 1.501 bài gốc có 1.571 liên kết truy xuất. Hai đợt expansion có 1.229 và 396 bài. Tổng 3.196 liên kết, 3.180 hash HTML. 3.064 bài có một đường nguồn, 54 bài có hai và 8 bài có ba.

| Căn cứ dự kiến theo AMEND-2026-007 | Bài | Claim |
|---|---:|---:|
| Wayback đã kiểm Memento và thời điểm capture | 484 | 2.013 |
| Nhà xuất bản, ngày công bố không sau khi tải | 2.642 | 9.196 |
| Thiếu cả hai | 0 | 0 |
| Tổng | 3.126 | 11.209 |

40 bài có cả hai loại đường nguồn. Chọn Wayback trước, trong cùng bậc chọn thời điểm hợp lệ sớm nhất rồi ID truy xuất. Dùng chính nội dung và hash của đường nguồn tương ứng. Mọi liên kết được lưu trong [kiểm toán nguồn](../../../outputs/m1_s410_readiness_20261213_v2/source_audit.json). Trong 3.196 liên kết, 1.999 có dateModified sau datePublished, 340 lệch trên 24 giờ. Theo bài có ít nhất một liên kết như vậy, các số tương ứng là 1.930 và 338. Chỉ báo này không xác định câu trích đã bị sửa. Giữ để kiểm tra độ nhạy theo quy định, không tự loại bài hay dùng dateModified làm thời điểm bằng chứng.

## M1-S410-JSONLD-001 · HIGH

- **Yêu cầu và bằng chứng.** Dùng datePublished khai báo có múi giờ, không suy thời gian từ ngày tải. Bộ đọc chặt trong `src/temporal/evidence_time.py` bỏ qua 23 khối NewsArticle có xuống dòng thô trong headline, description hoặc keywords. Lọc MISSING_OBSERVED_AND_PUBLISHED_TIME ở [bản đầu](../../../outputs/m1_s410_readiness_20261213/source_audit.json) để tái hiện 3 bài Tuổi Trẻ, 20 VietnamNet, 87 claim.
- **Xử lý.** Runner v2 sử dụng `newsarticle_text_crlf_v1` khi bộ đọc gốc không có ngày. Chỉ hỗ trợ một khối chứa datePublished, kiểu NewsArticle, không khóa trùng, không ký tự điều khiển ngoài phần văn bản được phép và ngày có múi giờ. Không sửa HTML, thời điểm hoặc chính sách. [Hàm kiểm tra đồng hồ](../../../src/kg_pipeline/stage410_handoff.py) mặc định vẫn dùng bộ đọc cũ cho fixture.
- **Hồi quy.** Đã kiểm tra trường bị lỗi, thiếu múi giờ, ngày bị ngắt, nhiều khối, dateModified, sai hash, nhiều nguồn và thiếu thời gian. So từng liên kết giữa hai lần chạy cho thấy 3.173 kết quả đã có giữ nguyên, đúng 23 liên kết bổ sung ngày. Cần xác nhận sử dụng v2 khi phê duyệt chạy thật. Không coi độ phủ này là chứng nhận G1.

## Mẫu works_at trước 4.11

[Khung 873 ứng viên](../../../outputs/m1_s410_readiness_20261213_v2/works_at_frame.json) gồm 819 ASSERTED, 39 NEGATED và 15 HEDGED. Trong 288 ca gắn cờ negated_or_speculative_role có 242 ASSERTED, 32 NEGATED và 14 HEDGED. Cờ heuristic và Q7 có chức năng khác nhau. Chưa biết claim nào qua C6.

[Mẫu 146 claim trên 134 bài](../../../outputs/m1_s410_readiness_20261213_v2/works_at_sample.json) chỉ lấy ASSERTED, chia theo tổ hợp nhãn không giao nhau. Xếp SHA-256 trên mảng JSON gồm salt s410-works-at-v1, tầng và claim_id. Lấy tối đa 59 claim mỗi tầng, lựa chọn vận hành cho kiểm toán này. Không dùng M2 hoặc QA. Có 67 claim GenK, 37 VnExpress, 21 Tuổi Trẻ và 21 VietnamNet.

| Tầng | ASSERTED | Mẫu |
|---|---:|---:|
| Chỉ dẫn nguồn | 563 | 59 |
| Chỉ phủ định hoặc nghi vấn | 228 | 59 |
| Chỉ khách mời | 9 | 9 |
| Phủ định và dẫn nguồn | 13 | 13 |
| Khách mời và dẫn nguồn | 5 | 5 |
| Khách mời và phủ định | 1 | 1 |

Cần đọc ngữ cảnh bài gốc theo body_variant_id và span, xác nhận quan hệ theo quy ước affiliation trước 4.11. Mẫu chưa phân xử. Không lấy tỷ lệ lỗi thô để suy rộng ra 2.895 claim. Nếu ước lượng cho 819 ứng viên phải tính trọng số tầng và xét phụ thuộc theo bài.

## Điều kiện chạy

Mặc định `python -m kg_pipeline.stage410_production --out-dir <thư_mục_mới>` với PYTHONPATH=src chỉ kiểm tra readiness. Đường Production đòi cờ thực thi riêng sau phê duyệt. Từ chối ghi đè hoặc thay đổi bộ nguồn đã kiểm tra. Chỉ gọi bộ chuẩn hóa 4.10, kiểm tra độc lập 1–1 trên claims_temporal.parquet, evidence_time_provenance.parquet, temporal_extraction_audit.csv và lưu hồ sơ bằng chứng, manifest, kiểm toán. Dừng trước 4.11. Chưa chạy trên dữ liệu thật ở chế độ Production.
