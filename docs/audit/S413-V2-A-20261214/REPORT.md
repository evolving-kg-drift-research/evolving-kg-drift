# Stage 4.13 · D19 và S413-V2-A · 14/12/2026

**Đã khóa gói, chờ người chấm.** [D19, dòng 104](../../../decisions/decision_log.jsonl#L104) phê duyệt thiết kế. [Kết quả V1](../S413-POST412-20261214/VERDICT.md) vẫn là CONDITIONAL_ESCALATE. Không mở Stage 4.14–4.18.

## Phạm vi

[Chính sách D19 và bộ dựng mẫu](../../../src/kg_pipeline/stage413_v2.py) áp dụng sau điều kiện hiệu lực 3B-1. Giữ nguyên V5, ontology 2.0, entity_map_v2, D14.3, D15–D18, toàn bộ 4.9–4.12 và sổ V1 chính thức. Loại khỏi phép chiếu chính 339 version_of và 22 succeeded_by do lỗi phân biệt ngữ nghĩa, chiều và hiệu lực. Không thêm bộ lọc tương lai. Khi được phép chạy các stage sau, phải đối chiếu chính sách D19 giữa kg_events, snapshot, Neo4j, M2 và M4. Chưa thực thi hoặc chứng nhận các stage này.

Tổng 9.212 → 8.851 FactVersion, 5.269 → 4.978 cạnh, 4.817 → 4.686 thực thể. Tại mốc thử 526 cạnh, ứng viên sau giới hạn mỗi head giảm từ 466 xuống 445 (2-hop) và 256 xuống 216 (3-hop). Đây là chẩn đoán cấu trúc. Cần kiểm chứng LTO và panel trên các snapshot chính thức.

## S413-08 · HIGH · Tính độc lập của khung

Loại chỉ theo ID phiên bản và hash có thể bỏ sót cùng URL đã xem. Bảng nguồn parser v3 và data/evolving_kg_downstream_v3_1/tables nối body_variants, document_memberships và source_versions theo raw_blob_sha256, bổ sung claims_temporal và fact_version_lineage. Với Tuổi Trẻ v2 dùng raw hash trong article_id như scripts/x1_prepare_pilot.py. Từ khung 7.272, loại thêm 153 dòng rồi 67 dòng sau khi đối chiếu đầy đủ Gold. Ánh xạ 50/50 Gold (69 URL) và 306 ID Dev134/R3/V1. Hợp nhất 396 URL loại trừ, loại cả hash và variant liên quan. Không còn giao với các cặp twin đã đăng ký ngưỡng 0,90. Phạm vi kiểm tra giới hạn trong provenance và danh sách twin hiện có.

| Quan hệ | D19 | Tươi | Mẫu |
|---|---:|---:|---:|
| developed_by | 3.514 | 3.001 | 12 |
| released_by | 1.118 | 915 | 12 |
| works_at | 2.718 | 1.991 | 12 |
| partners_with | 549 | 448 | 10 |
| integrated_into | 418 | 351 | 10 |
| invested_in | 356 | 233 | 10 |
| acquired_by | 110 | 75 | 10 |
| based_on | 68 | 38 | 10 |
| Tổng | 8.851 | 7.052 | 86 |

[Manifest khung](../../../outputs/m1_s413_v2_blind_20261214/frame_manifest.json) và salt ngẫu nhiên 256 bit đã khóa lúc 12:55:24 UTC, trước [receipt](../../../outputs/m1_s413_v2_blind_20261214/receipt.json) lúc 12:56:37 UTC. Xếp SHA-256 của `salt|draw|fact_version_id` trong tầng, chọn không hoàn lại, sắp trình bày bằng `salt|order|fact_version_id`. 86 ID phân biệt, 85 phiên bản bài và 83 URL. Không loại trùng URL sau rút. Tệp HTML chứa toàn văn để chấm ngoại tuyến, cần giữ nội bộ.

Xác suất chọn nᵣ/Nᵣ trên khung tươi. Tính HT với trọng số Nᵣ/7.052 và SE phân tầng hiệu chỉnh quần thể hữu hạn, báo cáo thêm SE cụm theo URL. Độ nhạy P_all = (7.052 × P_fresh + 1.799 × P_out) / 8.851, với P_out từ 0 đến 1. Các dòng ngoài khung chưa chắc đều đã được chấm. Không dùng trọng số V1 hoặc dùng riêng phán quyết của hàm chấm V1 để đóng gate.

## Kiểm toán §17

[Chi tiết kiểm tra](../../../outputs/m1_s413_v2_blind_20261214/audit.json) và [manifest](../../../outputs/m1_s413_v2_blind_20261214/manifest.json).

- 8.851/8.851 span khớp tọa độ và hash. Các trường thời gian và assertion khớp Stage 4.10, 2.629 chứng từ khớp hash, URL, nội dung, thời điểm và cơ sở quan sát. Độ đúng ngữ nghĩa cần chấm riêng.
- Gold-50 trong phạm vi tám quan hệ có 186 fact, không có ví dụ based_on. Recall extractor V5 strict 82/186 (44,09%), relaxed 94/186 (50,54%). 23 bài khớp chính xác hash nội dung với Stage 4.6, chứa 89 fact. Trên cùng phần giao, V5 strict khớp 40/89, D19 sau adjudication khớp 38/89 (42,70%) theo tên mention chuẩn hóa khoảng trắng và chữ hoa thường. Tỷ lệ tìm lại trên toàn Gold là 38/186, bao gồm cả thiếu bao phủ. Không có căn cứ gán lỗi trích xuất cho 27 bài ngoài phần giao. Ánh xạ đầy đủ URL để loại trừ không đồng nghĩa khớp văn bản để đánh giá recall.
- 44 cụm mapping theo audit đã có, 51 cặp ứng viên tách alias khi tính tần suất trên D19. 343/343 cặp twin hiện diện cùng URL, 0 chéo báo trong tập này. 1.161 LFID có củng cố, 784 có nhiều URL, 593 có nhiều nguồn. 190 pending không lọt vào D19. Tổng hợp Stage 4.11 có 20 quarantine, 118 phủ định và 98 hedged.

### S413-09 · HIGH · Hai nhãn giai đoạn khác Gold

Đối chiếu `outputs/s49_gold_v20_migration/gold50_v20_canonical.json` (G07), `outputs/m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl` và `outputs/m1_s412_production_20261214/fact_versions.parquet`. Trong 19 triple khớp strict có nhãn event_stage, 17 khớp. Gold ghi ANNOUNCED cho Z Flip7 và Z Flip FE released_by Samsung, trong khi handoff đã ghi COMPLETED/PUBLISHER và D19 giữ lại. Trích dẫn nói Samsung công bố tại Galaxy Unpacked. Đã xác nhận sai khác có từ handoff, chưa phân xử độc lập toàn bài để kết luận hiệu lực thương mại. Giữ nguyên dữ liệu và mẫu. Trước khi xét PASS, cần phân xử riêng G07 và ghi nhận kết luận. Nếu xác nhận lỗi, đề xuất kiểm thử hồi quy phân biệt công bố với phát hành thương mại và xin quyết định remediation. Chưa sửa extractor hoặc bổ sung luật.

## Kiểm chứng và điểm dừng

- IMPLEMENTED / TESTED — [kiểm thử D19](../../../tests/kg_pipeline/test_stage413_v2.py), hồi quy Stage 4.11–4.13, temporal snapshot, acceptance temporal, no-future và mapping. 84 passed, ruff check . sạch. Có kiểm tra sắp lại đầu vào, thiếu tầng, ID trùng, hiệu chỉnh, thu hồi và thời điểm hiệu lực.
- EXECUTED / VERIFIED trong phạm vi gói — kiểm tra hash đầu vào, prefix decision log, dựng lại thứ tự 86 ID bằng phép tính độc lập, đối chiếu gói nhúng với sample.json, span, hash, tập loại trừ và manifest. JavaScript xuất/nhập sổ được thử bằng Node trong bộ nhớ, chưa thao tác trình duyệt thật. Không tạo nhãn chấm thật.
- Tái kiểm tra trong môi trường dự án với PYTHONPATH=src bằng `from kg_pipeline import stage413_v2 as v; f,c,_=v.build_frame(); a,b,m=v.audit(c); rows,html=v.render(f,c,b,m); assert rows==v.json.loads((v.OUT/'sample.json').read_bytes()) and html+'\n'==(v.OUT/'review.html').read_text(encoding='utf8')`. Không sinh salt hoặc ghi đè artifact.
- Chờ 86 nhãn cuối, chuỗi hợp lệ và không còn REVIEW. Giữ ngưỡng D19, không rút lại mẫu trên cùng cấu hình. Nếu tiếp tục escalation, dừng xin quyết định riêng. Không tự động freeze.
