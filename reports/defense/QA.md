# 26 câu phản biện Scope C (Bản tổng hợp P6)

Mỗi câu mở đầu bằng câu trả lời có thể nói trực tiếp. Khi hội đồng hỏi sâu, dùng [báo cáo C](../REPORT_C.md), [biên bản đối chiếu P5](../../docs/audit/M2-P5-20261220/REPORT.md), [báo cáo E3](../M2-EXT-E3-20261222.md) và [chẩn đoán hậu nghiệm E3](../M2-EXT-DIAGNOSTICS-20261222.md).

## Đóng góp và dữ liệu

**1. Kết quả âm (B1 trượt, RELATION trượt, WN18RR đảo chiều) thì đóng góp khoa học nằm ở đâu?**
Chúng tôi chứng minh được hai điều có giá trị thực tiễn cao: (i) nhiễu học lại theo bậc là có thật nhưng không bất biến khi định nghĩa bậc gộp lẫn cấu trúc láng giềng lặp (WN18RR), và (ii) AUROC/độ nhạy cao không bảo chứng cho hiệu chuẩn Q95 (B1 nội bộ và RELATION E3). Phát hiện sớm khi phép đo chưa hợp lệ giúp tránh kết luận sai về độ trôi thực tế ở tầng QA/downstream.

**2. G1 đã đạt, vì sao còn phải chờ G2?**
G1 kiểm tra tính toàn vẹn thời gian trên 10.783 mục. Một bộ ba có thể xuất hiện đúng thời điểm nhưng gán sai thực thể hoặc sai quan hệ. G2 kiểm tra bằng chứng và chất lượng nhãn. Parity chỉ xác nhận Parquet và Neo4j khớp nhau.

**3. Có dùng G1 của bộ vận hành để bảo chứng cho M2 không?**
Không. A1 và B1 nội bộ dùng chung các tệp snapshot Dev có hash đối chiếu được; E3 dùng ba đồ thị công khai riêng. Chứng nhận G1 thuộc lần chạy production khác.

**4. F1 thấp như vậy còn tin được gì?**
Ở T10, mẫu A có 82 TP, 61 FP và 167 FN (F1 thô 41,84%, F1 có trọng số HT 43,81%). Cả hai còn dựa trên một người chấm (`owner_v1`). Sai sót trích xuất có thể thay đổi bậc và thành phần đồ thị, nhưng đối chứng trên một KG cố định vẫn đo được biến thiên khi học lại chính KG ấy.

**5. Chấm thêm 54 đơn vị có tự động đóng G2?**
Không. Cần lưu độc lập kết quả người thứ hai, đo bất đồng trước phân xử, ghi bằng chứng và lý do cho từng quyết định, rồi khóa phụ lục ngưỡng số được phê duyệt. Không cộng 54 vào 80 bài như một mẫu độc lập mới, không trộn 19 bài nhắm đích của mẫu B vào ước lượng chính.

## Công thức và thiết kế

**6. Vì sao phải căn chỉnh trước khi so sánh hai embedding?**
Hai hệ tọa độ có thể khác nhau dù hình học tương đối tương tự. Trên bốn phần neo, lấy SVD của `Y_cᵀ X_c`, nhân `Y_c` bên phải với `U Vᵀ`. Ma trận trực giao có thể gồm phản xạ và không loại bỏ mọi biến dạng do học lại.

**7. Nút đang xét có tự kéo ngưỡng về phía nó không?**
Nút ở phần giữ lại không tham gia ước lượng tâm hay phép căn chỉnh cho chính nó. Khi tính Q95, loại mọi lượt của ID đích khỏi nền (Leave-Target-Out).

**8. A1 và B1 đều có sáu cặp, vậy khác nhau ở đâu?**
A1 lấy trung vị sáu khoảng cách khác seed theo từng ID trước, rồi mới tính phân vị qua ID. B1 giữ cả sáu khoảng cách tăng trưởng của mỗi ID khác (mỗi khoảng cách là trung vị ba seed). Tại T01 có 295 ID khác, tương ứng 295 giá trị (A1) và 1.770 giá trị (B1). Số giá trị không phải cỡ mẫu độc lập.

**9. Vì sao không dùng SED⁺ ≥ 2 để bật cờ?**
Cờ đã định nghĩa bằng `δ > Q95` (bằng ngưỡng không bật). `SED⁺` dùng trung vị và MAD để chuẩn hóa phần dương phục vụ xếp hạng AUROC. Đổi tiêu chí sau khi xem kết quả sẽ làm mất giá trị đánh giá ban đầu.

**10. Đồ thị tăng trưởng tách rời mà embedding nút cũ vẫn đổi, có hợp lý không?**
Có. Các thành phần dùng chung vector quan hệ, tập ứng viên lấy mẫu âm trên toàn đồ thị và lịch xáo trộn cạnh. Do đó dù không nối cạnh mới vào nút cũ, bài toán tối ưu vẫn thay đổi.

## Thống kê và diễn giải

**11. 48/48 khối nội bộ có chứng minh quy luật chung không?**
Không. 16 khối mỗi mốc đều dùng lại cùng một đồ thị của mốc đó. Bằng chứng E3 cho thấy WN18RR gộp cho 0/16 khối theo thứ tự giảm.

**12. Tại sao dưới 2% cũng trượt khi ít báo sai thường là tốt?**
Mục tiêu hiệu chuẩn có hai biên quanh mức danh nghĩa 5%. Tại T05 random A, 1/768 lượt hub vượt ngưỡng, CI 0,02–0,83% nằm dưới 2%. Nếu mục tiêu vận hành chỉ tối thiểu hóa báo sai thì cần tiêu chí khác được đăng ký trước.

**13. Vì sao không gộp hai lần A/B hoặc đếm lượt thực thể là mẫu độc lập?**
Các thực thể lặp lại qua 16 khối. Quy tắc dùng CI Wilson điều chỉnh Korn–Graubard theo biến thiên giữa khối và xét riêng từng replica A/B.

**14. Có 36 ô B1 và 57 ô E3, sai số nhiều so sánh được xử lý thế nào?**
Đây là quy tắc sàng lọc theo từng CI, không có bảo đảm FWER 95% toàn họ. Không diễn giải số ô như số kiểm định độc lập.

**15. Độ nhạy 100% sao lại chưa kết luận (T05 degree B và RELATION hub)?**
Cả 16/16 khối đều đạt 100% nên phương sai giữa khối bằng 0 (`s ≤ 10⁻¹²`). Bộ tính CI theo quy tắc đã khóa trả về không hợp lệ → `INCONCLUSIVE`.

**16. AUROC cao có mâu thuẫn với thất bại của Q95?**
Không. AUROC so `SED⁺` của mục tiêu với ID cùng nhóm không phải `direct_head`/`direct_target`. Q95 kiểm tra tỷ lệ vượt một ngưỡng trên đối chứng âm. Ở RELATION, AUROC đạt 0,9211–0,9936 nhưng tỷ lệ báo nền bậc ≥6 lên tới 22,83%.

**17. Có chắc gộp bậc là nguyên nhân duy nhất?**
Không. Ở T02 random A, trung bình đánh giá của bậc 3–5 thấp hơn hiệu chuẩn (0,0559 so với 0,0602). Hơn nữa trên RELATION E3, cả ba bậc đều đủ hơn 50 ID nên không phải gộp bậc mà vẫn trượt nặng cả bốn ô tăng trưởng.

**18. Vì sao không chỉnh B1 rồi chạy lại ngay?**
Đổi ngưỡng/nhóm theo kết quả vừa thấy vi phạm bất biến `INV-06` (outcome blindness). Phải đăng ký giả thuyết mới trước khi đánh giá trên dữ liệu độc lập.

## Đối chứng ngoài E3 (WN18RR, FACT, RELATION) và chẩn đoán hậu nghiệm

**19. Vì sao WN18RR có 0/16 khối giảm theo bậc — có phải kết quả RQ1 sai?**
Không sai, đây là phản ví dụ có giá trị (hiệu thấp trừ hub là `−0,01583`, CI `[−0,01670, −0,01495]`). Phân tích hậu nghiệm phát hiện tỷ trọng nút có cạnh lặp hoặc tự nối (`d > u`) tăng mạnh theo bậc (3,39% → 58,03% → 78,95%). Khi tách riêng `d = u` và `d > u`, cả hai tầng đều giảm theo bậc ở **16/16 khối** (nghịch lý Simpson: +0,13182 trong tầng, −0,14765 do cơ cấu).

**20. Vì sao FACT đạt 19/19 ô chính mà RELATION lại trượt 4 ô hiệu chuẩn?**
Ở RELATION bậc ≥6 tăng trưởng ngẫu nhiên, nền học lại cực hẹp (`Q95 ≈ 0,00464`, thấp hơn FACT ~12,6 lần). Khi tăng trưởng 10%, `δ` của RELATION tăng **4,61×** (`0,00160 → 0,00739`), lớn hơn cả `Q95` tăng trưởng (`0,00437`). Giữ nguyên `Q95` học lại vẫn cho **21,74%** báo giả (17,15 / 17,77 điểm phần trăm đến từ dịch chuyển `δ`).

**21. Có thể kết luận nguyên nhân là do số quan hệ (11 vs 49 vs 237)?**
Không. Ba đồ thị E3 khác nhau đồng thời về số nút, số cạnh, số quan hệ và phân bố bậc. Chỉ số Gram quan hệ tăng mạnh ở RELATION (`0,0675 → 0,3457`) chỉ là gợi ý hậu nghiệm, chưa cô lập được kênh nhân quả.

**22. FACT đạt 19/19 thì có thể triển khai A1 ngay chưa?**
Chưa. Kết quả chỉ áp dụng cho 19 ô chính với tăng trưởng tổng hợp 10% trên S1. Tỷ lệ báo xa khác quan hệ sau can thiệp của FACT đạt **11,33%** (random) và **11,87%** (degree), vượt mốc bổ sung 9% theo ước lượng điểm (thiếu CI hợp lệ).

**23. Chẩn đoán hậu nghiệm E3 có chứng minh quan hệ nhân quả không?**
Không. Mọi phân rã `δ`/`Q95`, Gram quan hệ và phân tầng `d = u`/`d > u` được tính sau khi xem E3 trên cùng bộ checkpoint. Muốn kiểm chứng nhân quả cần thí nghiệm can thiệp đăng ký trước (tách lấy mẫu âm, tách cập nhật vector quan hệ).

**24. Giới hạn tái lập `M2-B1-001` và `P35B-NUM-01` ảnh hưởng thế nào?**
`M2-B1-001` chỉ ảnh hưởng nhánh dương `6_positive` của lượt B1 ngày 15/12/2026 (đã vá `sorted(growing_rels)`); cả 7 ô `CLEAR_FAIL` nằm ở nhánh `cal/*` độc lập. `P35B-NUM-01` là sai khác nhỏ FP64 (`≤ 2,09 × 10⁻⁸`) trong kiểm tra CPU mở rộng của phụ lục mô phỏng P3.5b, không đổi cờ quyết định và tách biệt khỏi E3.

**25. Vì sao không mở ngay E4 hoặc chứng nhận G3?**
Giữ nguyên kỷ luật D6–D10 và Scope C. Chưa hoàn tất G2, chưa đánh giá panel QA và chưa có căn cứ khoa học để chứng nhận G3.

**26. Làm thế nào kiểm chứng nhanh tại chỗ mà không huấn luyện lại?**
Chạy `python -B reports/scope_c/check.py` (đã vá P5-01), `python -B scripts/verify_p6_consistency.py` và `python -I -B reports/p6/demo.py --self-test` (kiểm tra 242/242 SHA-256 E3, 960 dòng replay, 57 quyết định và D6–D10).

## Bổ sung phản biện P3 (R2 & R3) và kiểm toán sau R3 (25/12/2026)

### 27. Tại sao có thể tin tưởng bản R3 chạy 3 worker không làm thay đổi số học so với R2 (1 worker)?
Cả 168/168 mô hình trong `runs/p3_full168_r3` đã đối chiếu độc lập với `runs/p3_full168_r2` (`runs/p3_full168_r3_audit_20261225/manifest.json`, SHA-256 `5d9af182...08d9`): `E`, `R`, `loss_history` (67.200 giá trị), `final_loss`, `schedule_sha256` và `binding_sha256` trùng từng bit (`max_abs=0.0`, `diffs=0`), cùng 28/29 tệp `.npy` bên trong mỗi `.npz` trùng CRC32. `native.json` đạt `PASS` với sai khác `0.0` ở cả 3 seed `13/37/101`.

### 28. Vì sao `checkpoint_sha256` của R3 khác R2 ở cả 168 tệp `.npz` dù mảng số học trùng bit?
Kiểm tra trực tiếp toàn bộ 29 thành viên ZIP của cả 168 cặp `.npz` (`npz_member_crc_check.json`) xác nhận tên thành viên trùng `168/168`, `date_time` đều cố định `(1980,1,1,0,0,0)`, và **thành viên duy nhất khác CRC32 là `created_at_utc.npy`** (cùng 7 trường timing/envelope hash trong `.receipt.json`).

### 29. Có được gộp R2 và R3 thành 8 block độc lập để hạ `p` của H1 xuống dưới `0,125` không?
**Tuyệt đối không.** R2 và R3 dùng cùng đồ thị, cùng seed `13/37/101` và cùng lịch lấy mẫu `edge_keyed`. R3 chỉ xác nhận **tính tái lập tất định của pipeline**, không tăng cỡ mẫu thống kê (`n=4` block nên `p` chính xác tối thiểu vẫn là `2/16 = 0,125`).

### 30. Vì sao không chạy R3 trên Kaggle T4×2?
Mã P3 (`torch_p3.py`) khóa cứng `compute_capability == (8, 6)` (RTX 2050), `Python 3.12`, `PyTorch 2.9.1+cu128`, `CUDA 12.8` để khớp R2. Kernel chỉ launch `7 block × 64 thread` trên 1 GPU; T4 (SM 7.5, 40 SM, tỉ lệ FP64 1:64, 4 vCPU Kaggle) vừa không vượt qua guard vừa không nhanh hơn, lại phá tính tái lập R2–R3.

### 31. Nếu mở nhánh W8/M3 trên dữ liệu M1 thật, giới hạn chính là gì?
`s412/manifest.json` có `git.dirty_state: true` và mô hình `D15_append_only_no_supersede` (`0` RETRACT/SUPERSEDE/NEGATED/`valid_to`/`supersedes_version_id`), nên M3 trên dữ liệu thật chỉ sinh `RETAIN/ABSTAIN`. Trước khi benchmark W8 còn cần xử lý các lỗi `PROD-001`..`PROD-009` trong `prod_m2_m3_m4.py` / `run_w8_locked.py` và hoàn tất `G2-R2` (54 đơn vị chấm kép). Với `P35B-NUM-01`, ngoài `flags_changed=0` cũng cần công khai `reps_changed=1` trên kiểm tra CPU mở rộng.
