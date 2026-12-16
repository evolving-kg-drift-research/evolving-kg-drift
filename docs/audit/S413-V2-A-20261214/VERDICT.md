# Stage 4.13 · PASS theo D19-core_8rel-v1 · 14/12/2026

**PASS giới hạn trong pilot tám quan hệ.** [D19](../../../decisions/decision_log.jsonl#L104) và [quyết định đóng](../../../decisions/decision_log.jsonl#L105). V1 giữ CONDITIONAL_ESCALATE. Dừng trước Stage 4.14, chưa freeze hoặc chứng nhận G1–G5.

## Điểm sau phân xử

[86 dòng R01](../../../outputs/m1_s413_v2_result_20261214/s413_v2_a_86_R01.jsonl) giữ nguyên từng byte. [Sổ nối tiếp](../../../outputs/m1_s413_v2_result_20261214/s413_v2_a_90_adjudicated.jsonl) thêm dòng 87–90 theo thứ tự #9, #17, #41, #56. Tính một nhãn cuối mỗi FactVersion. Không có REVIEW. [Verdict](../../../outputs/m1_s413_v2_result_20261214/s413_v2_verdict.json) · [17 lỗi](../../../outputs/m1_s413_v2_result_20261214/s413_v2_error_taxonomy.csv) · [Manifest](../../../outputs/m1_s413_v2_result_20261214/manifest.json).

| Quan hệ | Đúng / mẫu | N tươi | Precision |
|---|---:|---:|---:|
| developed_by | 9/12 | 3.001 | 75% |
| released_by | 8/12 | 915 | 66,67% |
| works_at | 11/12 | 1.991 | 91,67% |
| partners_with | 10/10 | 448 | 100% |
| integrated_into | 7/10 | 351 | 70% |
| invested_in | 8/10 | 233 | 80% |
| acquired_by | 7/10 | 75 | 70% |
| based_on | 9/10 | 38 | 90% |

HT = 169579/211560 = 80,15646% ≥ 80%. Không trọng số 69/86 = 80,23% ≥ 75%. Tầng thấp nhất 66,67% ≥ 60%. Có 10 lỗi trạng thái, 5 lỗi quan hệ/chiều, 2 lỗi thiếu hỗ trợ. Các kiểm tra §17 không phát hiện vi phạm bất biến không dung sai trong phạm vi đã kiểm chứng. Quy tắc D19 xét ước lượng điểm. SE phân tầng hiệu chỉnh quần thể hữu hạn 6,35 điểm %, khoảng chuẩn 95% [67,70%, 92,61%] bao gồm các giá trị dưới ngưỡng. SE cụm URL 6,41 điểm % dùng tổng phần dư trong tầng nhân Nᵣ/(7.052 nᵣ) theo URL, hiệu chỉnh phương sai CR1 (83/82) × (85/78).

## S413-09 · MEDIUM · Giới hạn phân biệt công bố và phát hành

[Phân xử của chủ dự án](../../../outputs/m1_s413_v2_result_20261214/s413_09_g07_adjudication.json) thay thế đánh giá sơ bộ HIGH. Theo [ontology](../../../config/ontology.yaml#L71), một công bố riêng lẻ chưa chứng minh phát hành có hiệu lực. Tại G07, Gold ghi ANNOUNCED/ANNOUNCER trong khi V5 đã ghi COMPLETED/PUBLISHER cho Z Flip7, Z Flip FE và Galaxy Z Fold7. Tên Z Fold7 trong Gold khiến trường hợp thứ ba không khớp strict. Hai sai khác nằm trong 19 triple khớp có nhãn giai đoạn (17/19 đồng thuận). Stage 4.12 lọc theo trường đầu vào. Không có bằng chứng đổi đồng hồ quan sát. Rủi ro cạnh có hiệu lực quá sớm vẫn tồn tại. Chấp nhận giới hạn này cho pilot, không sửa dữ liệu hoặc thêm regex.

- #9 giữ SUPPORTED vì bài mô tả triển khai và các bước sử dụng Accio Work.
- #17, #41, #56 chuyển WRONG_STAGE_OR_NON_ACTIVE. Dyno mới trình diễn/thử nghiệm, BeeCamera chỉ được giới thiệu tại gian hàng, AFM chưa có xác nhận mở quyền sử dụng thế hệ ba trong bài.

Độ nhạy khi đổi từ 0 đến 4 nhãn SUPPORTED của released_by so với R01, giữ nguyên các tầng khác. Chỉ dòng 3 là kết quả phân xử.

| Số đổi | released_by | Không trọng số | HT |
|---:|---:|---:|---:|
| 0 | 11/12 | 83,72% | 83,40% |
| 1 | 10/12 | 82,56% | 82,32% |
| 2 | 9/12 | 81,40% | 81,24% |
| **3** | **8/12** | **80,23%** | **80,16%** |
| 4 | 7/12 | 79,07% | 79,08% |

## Phạm vi suy rộng và §17

HT chỉ áp dụng cho 7.052 dòng tươi. Với 1.799 dòng ngoài khung, P_all = (7.052 × P_HT + 1.799 × P_out)/8.851. Giả định P_out lần lượt 70%, 80%, 90% cho P_all 78,09%, 80,12%, 82,16%. Biên [63,86%, 84,19%] khi P_out chạy từ 0 đến 1, giữ cố định ước lượng trong khung. Không chứng nhận precision toàn bộ 8.851 dòng.

[Kiểm toán §17](REPORT.md) và [dữ liệu đối chiếu](../../../outputs/m1_s413_v2_blind_20261214/audit.json) được tái lập. Recall Gold-50 V5 strict 82/186 (44,09%), relaxed 94/186 (50,54%). Chỉ 23 bài khớp hash chứa 89 fact, V5 khớp 40 và D19 khớp 38 (42,70%). Không có Gold based_on. Chưa thể suy rộng recall đầu cuối sang 27 bài còn lại. Thiếu bao phủ có thể ảnh hưởng drift.

8.851/8.851 span và trường thời gian khớp lineage, 2.629 chứng từ hợp lệ. 44 cụm mapping và 51 cặp ứng viên phân mảnh. 190 pending bị loại, 118 phủ định, 98 hedged, 20 cách ly. 343/343 twin đang xét cùng URL, không thấy sao chép chéo báo trong danh sách này.

## Kiểm chứng

- IMPLEMENTED / TESTED — 84 pytest đạt, Ruff toàn repo sạch. Kiểm thử gồm D19, Stage 4.11–4.13, temporal snapshot, acceptance và mapping.
- EXECUTED / VERIFIED — tái lập từ artifact khung, audit, sample, HTML, kiểm tra hash sổ V1, đối chiếu sổ R01, nhãn nối tiếp và tính điểm độc lập bằng [verify.py](verify.py). Chạy từ gốc repo bằng `python -B docs/audit/S413-V2-A-20261214/verify.py`.
- Không chạy lại Stage 4.9–4.12, không đổi ngưỡng, không rút thêm mẫu. Stage 4.14–4.18 chưa được phép thực thi.
