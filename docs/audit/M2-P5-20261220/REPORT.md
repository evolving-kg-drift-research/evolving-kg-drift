# P5 · Biên bản phản biện Scope C · 20/12/2026

**Nhận định đề xuất cho hội đồng.** Có thể bảo vệ kết quả mô tả trên Dev với hai lưu ý phương pháp ở cuối biên bản. Bằng chứng mạnh nhất là thứ tự nhiễu trong 48/48 khối và sai lệch hiệu chuẩn hai chiều ở hub. Chưa có bằng chứng chứng nhận phép đo độ trôi trên dữ liệu vận hành. B1 giữ **CLEAR_FAIL**. G2 còn chờ 54 đơn vị chấm kép, phân xử và phụ lục ngưỡng. G3 chưa được chứng nhận.

Đối tượng chính là [PDF P4](../../../reports/scope_c/scope_c.pdf), [LaTeX](../../../reports/scope_c/scope_c.tex), [bảng](../../../reports/scope_c/tables.tex) và [bản Markdown](../../../reports/REPORT_C.md). Đối chiếu theo [Scope C](../../SCOPE_C.md) và AMEND-2026-008. HTML lịch sử, các mô-đun QA, mô hình mới và suy luận nhân quả nằm ngoài kết luận này. Không can thiệp lần chạy, protocol hay dữ liệu nguồn.

## 1. Chuỗi bằng chứng

| Phát biểu | Vị trí thực thi hoặc chứng từ | Phán xét |
|---|---|---|
| Bằng chứng và ánh xạ phải có sẵn trước hoặc tại cutoff | [Danh mục P4](../../../reports/scope_c/sources.json) dẫn tới certificate G1 và parity_report của m1_s418_production_20261214 | Chứng từ ghi G1 PASS 10.783 mục, parity PASS 4.686 nút, 27.409 cạnh. Đọc lại chứng từ, chưa tái kiểm từng bản ghi hoặc kết nối Neo4j. |
| Chất lượng trích xuất | outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216/g2_owner_v1_score_report.json | T10 mẫu A 80 bài. P = 82/143, R = 82/249, F1 = 164/392 = 41,84%. F1 có trọng số 43,81%, CI 34,95–52,46%. Chưa tính bất đồng R2. Mẫu B 19 bài tách riêng. |
| Quần thể M2 | outputs/m1_prod_dryrun_20261210/snapshots, manifest A1 và B1 | Cùng hash đầu vào Dev, ba cặp T01→T02, T02→T03, T05→T06. Nhãn cặp chỉ mốc thiết kế. Nhánh tăng trưởng kiểm soát không đo biến đổi tự nhiên giữa hai snapshot. |
| Khoảng cách TransE | src/kge/model.py:93,164–170 và manifest B1 | Chuẩn L2 của h+r−t. B1 ghi 64 chiều, 400 epoch, seed 13/37/101. 192 × (6 × 2 + 3) × 3 = 8.640 lượt học. Không huấn luyện lại. |
| Căn chỉnh | src/drift/crossfit.py:21–43,129–130,180 và run_b1.py:51–66 | Chia năm phần theo bậc và hash. Tâm X,Y từ bốn phần khớp. SVD của YcᵀXc cho R = UVᵀ. δ là trung vị qua ba seed của 1 − cos(x, yR) trên phần giữ lại. Kiểm tra riêng hạng và khoảng cách. |
| Nền và cờ | run_a1_screening.py:448–473, run_b1.py:26–46,94–100 | r = δ − median(N). SED⁺ = max(0,r)/(1,4826 MAD + 0,0001). B1 yêu cầu MAD ≥ 10⁻¹². Q95 là phần tử thứ ceil(0,95 × số giá trị), đánh số từ 1. δ = Q95 cho cờ 0. |
| Định vị | run_b1.py:103–120 và run_a1_screening.py:493–495 | Nhánh dương, SED⁺ mục tiêu so với ID không thuộc direct_head hay direct_target trong cùng nhóm. AUROC = P(thắng) + ½ P(hòa). far_isolated có chỉ số riêng. Liều 50% làm tròn lên, có thể đạt 100% ở nút bậc một. |
| Quyết định | verify_a1_screening.py:28–49, verify_b1.py:137–176 | Tái tính 252 ô, gồm cả ô mô tả và ô thiếu CI. Kết luận, giá trị thiếu và trạng thái khớp summary.json. |

Các tệp runner và verifier trong bảng thuộc [research_notes/M2-B5-20261213/measurement](../../../research_notes/M2-B5-20261213/measurement). Không suy diễn công thức của runner từ tên hàm dùng chung.

## 2. Thẩm định thống kê

**RQ1.** Từ neg_control_blocks.csv, chỉ lấy invariant_retrain. Ghép bậc thấp với hub trong cùng khối, lấy trung bình 16 hiệu và CI t hai phía 95% với 15 bậc tự do. Tỷ số là thương hai trung bình. Dữ liệu không cho phép đọc CI như biến thiên giữa các KG độc lập.

| Mốc | 0–2 | 3–5 | Hub ≥6 | Tỷ số thấp/hub | Hiệu và CI 95% |
|---|---:|---:|---:|---:|---|
| T01 | 0,2032 | 0,1143 | 0,0638 | 3,19 | 0,1394 [0,1363, 0,1426] |
| T02 | 0,2855 | 0,1820 | 0,0720 | 3,96 | 0,2134 [0,2107, 0,2162] |
| T05 | 0,3077 | 0,1768 | 0,0859 | 3,58 | 0,2218 [0,2203, 0,2232] |

**RQ2.** Với p là trung bình, s là độ lệch chuẩn mẫu của 16 tỷ lệ khối, n là mẫu số chung mỗi khối, t = 2,13144955, bộ kiểm tra dùng

- n hiệu dụng = 16 × min(n, max(p(1−p), 10⁻¹²)/s²). Đặt k = t²/n hiệu dụng.
- CI Wilson điều chỉnh có tâm (p+k/2)/(1+k), bán kính √(kp(1−p)+k²/4)/(1+k). AUROC dùng p ± ts/4.
- Khi s ≤ 10⁻¹² hoặc mẫu số khác nhau, không cấp CI. Thiếu tỷ lệ thành phần thì không ước lượng ô. Dải hiệu chuẩn là [2%, 9%]. CI nằm trọn dải kể cả biên mới đạt, rời hẳn mới trượt. CI cắt biên hoặc thiếu là chưa kết luận.
- Tiêu chí khác gồm độ nhạy gộp ≥50%, độ nhạy hub ≥30%, AUROC từng bậc ≥0,75 và tỷ lệ far ≤9%. Không đồng nhất 36 ô hiệu chuẩn với toàn bộ 252 ô hoặc 66 dòng phát hiện được chọn cho P3.

**Kết quả.** 3 mốc × 2 cơ chế × 2 lần lặp × 3 bậc = 36 ô hiệu chuẩn, gồm 14 trong dải, 15 chưa kết luận và 7 trượt rõ. [Nhật ký P5](../../../reports/defense/replay.txt) có đầy đủ tử số, mẫu số và CI của bảy ô. T02 random A có 6/960 = 0,625%, làm tròn 0,63% trong Markdown. T05 degree B có độ nhạy gộp 100% nhưng thiếu CI. Cả độ nhạy gộp và độ nhạy hub có 11/12 ô đạt, AUROC có 26/36 ô đạt. Không có bảo đảm bao phủ đồng thời 95% cho cả họ. Không diễn giải số ô như số kiểm định độc lập.

## 3. Phản biện cơ chế

| Giả thuyết | Bằng chứng thuận và giới hạn | Đánh giá |
|---|---|---|
| Gộp bậc làm sai ngưỡng cho hub | T01 degree, hub chiếm 4,39% ID và 13,49% đuôi trên. T05 random tương ứng 23,76% và 1,35%. Gộp A/B để mô tả cho tỷ lệ cờ chung 6,11% và 4,95%, trong khi hub là 17,79% và 0,13%. | Giải thích hướng của sáu ô hub. Chưa cô lập căn nguyên tạo khác biệt phân bố. |
| Chỉ cần bỏ gộp là giải quyết T02 | T02 random A nhóm giữa có P95 nền 0,1020, Q95 áp dụng 0,1066 và trung bình đánh giá 0,0559 so với 0,0602 ở nền. Lần B có 2,19%, CI còn giao dải. | Chưa đủ. Cần phân biệt sai lệch do ngưỡng với biến thiên giữa mẫu đánh giá và mẫu hiệu chuẩn. |
| Hỏng SVD hoặc sai mã tính điểm | Tính độc lập từ vector khớp hai nhánh và đủ hạng trên 23.040 lần khớp. | Không thấy bằng chứng lỗi số học này. Chưa loại ảnh hưởng của hình học ngoài mẫu, tối ưu hoặc lấy mẫu âm. |
| A1 → B1 chứng minh hiệu quả riêng của ghép luồng | Độ nhạy gộp quan sát tăng từ 18,75–48,44% lên 84,38–100%. Nền, cách tổng hợp và ghép ngẫu nhiên cùng thay đổi. | Không định danh tác động riêng. Cần thiết kế tách yếu tố đăng ký trước trên đánh giá độc lập. |

Bằng chứng cơ chế lấy từ [P2](../../../reports/M2-P2-B1-20261220.md) và [bảng P4](../../../reports/scope_c/tables.tex). Dấu vết M2-B1-001 về thứ tự duyệt tập ở nhánh dương vẫn giới hạn tuyên bố tái lập. Tính lại từ vector lưu sẵn không kiểm tra được việc sinh lại chính các vector đó.

## 4. Phát hiện cần theo dõi

### P5-01 · MEDIUM · Mốc đối chiếu có thể được tạo trong lúc kiểm tra

- **Tệp và kỳ vọng.** reports/scope_c/check.py:264–276, reports/scope_c/sources.json và reports/scope_c/tables.tex. Phiên đối chiếu độc lập phải dừng khi thiếu bản tham chiếu.
- **Thực tế và nguyên nhân.** Nhánh target.exists() so nội dung nếu đã có, nhánh else mở chế độ x để sinh bản thiếu. Đây là thiết kế gộp tạo bảng với kiểm tra. Không có bằng chứng P4 bị ghi đè hoặc chỉ số bị sai.
- **Tái hiện.** Đọc đoạn cuối bằng `Get-Content reports/scope_c/check.py -Tail 25`. Không xóa tệp gốc. Ở P5 đã thử thư mục tạm thiếu danh mục và danh mục chỉ chứa {}.
- **Sửa tối thiểu và hồi quy.** Demo P5 ghim SHA-256 của danh mục trước khi đọc các đầu vào và không ghi tệp. Hai thử nghiệm trả FileNotFoundError và ValueError. Thử thay số trong RAM bị chặn đúng khóa. Với P4, đề xuất tách lệnh tạo khi xuất phiên bản sau.
- **Tồn đọng.** P4 giữ nguyên. Khi phát hành phiên bản mới phải đối chiếu lại mã ghim. Hash không xác thực danh tính người phát hành.

### P5-02 · LOW · Thiếu chi tiết về đơn vị nền và đối tượng AUROC

- **Tệp và kỳ vọng.** reports/scope_c/scope_c.tex:110–120,135 và các runner trong bảng 1. Mô tả cần đủ để người khác chọn đúng đơn vị trước khi tính Q95 và AUROC.
- **Thực tế và bằng chứng.** Bản P4 nêu sáu cặp và mô tả xếp hạng tổng quát. So run_a1_screening.py:448–473 với run_b1.py:26–46,103–120 để tái hiện. Ở T01 A1 dùng 295 trung vị, B1 dùng 1.770 giá trị của 295 ID. T02 và T05 gộp riêng nhóm giữa với hub, còn 82 và 201 ID khác cho mục tiêu trong nhóm gộp.
- **Nguyên nhân và khắc phục.** Mô tả rút gọn có thể khiến người đọc dùng chung quy tắc. Slide 6, câu 8 và 16 bổ sung định nghĩa. Khi xuất bản tiếp theo, thêm quy tắc trung vị trước phân vị của A1 và đối tượng so sánh AUROC vào phần phương pháp.
- **Hồi quy và tồn đọng.** verify_vectors.py dựng lại Q95 và AUROC B1. Chưa tính lại A1 từ checkpoint. Chưa sửa PDF lịch sử.

## 5. Phạm vi kiểm chứng và tái hiện

Chạy tại thư mục gốc với PYTHONPATH không chứa src để tránh che thư viện chuẩn statistics. Lệnh thứ ba dùng NumPy 2.3.5 và PyArrow 26.0.1.

```powershell
python -B reports/scope_c/check.py
python -I -B reports/defense/demo.py --self-test
python -B reports/defense/verify_vectors.py
```

- **IMPLEMENTED.** Demo thư viện chuẩn và chương trình kiểm tra vector riêng, không nhập runner M2. Mọi thiết kế cố định chỉ áp dụng cho bộ hash P4 này.
- **TESTED.** Ruff toàn kho và git diff --check đạt. verify_g1.py --ci --code-checks có 4 kiểm thử hỗ trợ đạt. Bộ lọc pytest tests/scientific/ -k "procrustes or drift or null or kge" có 5 đạt, 104 không chọn. Môi trường .venv gặp Windows App Control với _ctypes khi thu thập bộ khoa học, đã chạy bộ lọc bằng Python dự phòng 3.12.16. Không tuyên bố đã chạy toàn bộ test.
- **EXECUTED.** Đã chạy cả ba lệnh đối chiếu trên dữ liệu lưu, không chạy stage production. 30 đầu vào P4 và 387 tệp có hash trong manifest B1 khớp. Các tập tệp có giao nhau.
- **VERIFIED trong phạm vi số học.** Tái dựng bậc từ Parquet, chia phần theo hash, tính 192 × 8 cặp × 3 seed × 5 phần = 23.040 lần khớp. Với 148.288 lượt ID mỗi nhánh, δ, r, SED⁺ và Q95 khớp với dung sai tuyệt đối 10⁻⁹. 296.576 cờ khớp tuyệt đối. 4.032 chỉ số khối khớp, AUROC cho phép một epsilon float64 do cộng điểm hòa trước hoặc sau phép chia. So lại 252 ô tổng hợp với dung sai 10⁻¹⁰ và quyết định chính xác. A1 kiểm từ khối, G1 từ chứng từ. Không cấp chứng nhận nghiên cứu mới.

[Slide và lời dẫn](../../../reports/defense/DEMO.md) · [Phản biện](../../../reports/defense/QA.md) · [Manifest P5](manifest.json)
