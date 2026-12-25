# Báo cáo Đánh giá Phản biện Độc lập (Independent Reviewer Report) — Kết quả P3 R2

- **Phạm vi kiểm toán:** Chỉ đánh giá mã nguồn, protocol khóa (`phase0_r3` kế thừa `phase0_20261222_r2`), và bằng chứng đã lưu của `runs/p3_full168_r2` cùng ba lượt phân tích `v1`, `v2`, `v3` (cập nhật 25/12/2026). **Chưa có dữ liệu R3.**
- **Vai trò:** Independent Scientific Reviewer (không tự chứng nhận G2, G3, W7/W8 hoặc Production).
- **Nguồn đối chiếu chính:**
  - `phase0_r3/protocol.md` (`8bf3d421...`), `phase0_r3/manifest.json` (`ca3308a2...`), `phase0_20261222_r2/protocol.md` (`d67b5faf...`).
  - `runs/p3_full168_r2/` (`registration.json`, `report.json`, `native.json`, `commit_block_0.json`, `runtime.json`, `git_preflight.json`, `p3_full168_r2_handoff_20261224.md`).
  - `runs/p3_full168_r2_analysis_20261225/run_analysis.py` & `summary.json` (**v1**).
  - `runs/p3_full168_r2_analysis_20261225_v2/extended_analysis.py` & `extended_summary.json` (**v2**).
  - `runs/p3_full168_r2_analysis_20261225_v3/audit_cpu.py`, `audit.log`, `BAO_CAO_PHAN_TICH_R2_V3.md`, `DOI_CHIEU_E3.md` (**v3**).

---

## 1. Bảng đối chiếu từng kết luận khoa học với protocol và bằng chứng

| Kết luận / Tuyên bố về R2 | Bằng chứng thực tế đã kiểm | Đối chiếu tiêu chí protocol | Đánh giá Reviewer |
|---|---|---|---|
| **Kỹ thuật R2:** `168/168` mô hình hoàn tất, 4 block, 24 batch, 400 epoch, native `PASS` (`0.0`) | `report.json = FULL_COMPLETED`; `audit.log` xác nhận `PASS 168` (`56` mỗi seed `13/37/101`, `84` mỗi KG); `24` lượt `400` epoch (`9.600` dòng) + `3` lượt dở (`247+76+31 = 354` dòng); `native.json` 12/12 `max_abs_diff = 0.0` | `r3 §§4.4, 6` (lưu ý `batch_*.json` ghi `stats.parity_verified=false` theo `torch_p3.py`, còn bằng chứng native ở `native.json` & receipt) | **ĐƯỢC HỖ TRỢ (tầng `EXECUTED` / `VERIFIED` CPU trên Dev)** — nhưng cần ghi chú rõ `failure.json` lịch sử và `block3.log` 0 byte |
| **H1 (WN18RR_7320, chính):** *"Chưa đủ bằng chứng kết luận"* | v1 `Edge − Control = -0.036135 [-0.042694; -0.029576]`, `p = 0.125`; v2 `= -0.036148 [-0.042748; -0.029547]`, `p = 0.125`. Chênh `d>u − d=u` trên ID G0 cố định: gộp v1 giảm `27.86%` (v2: `27.79%`); từng bậc v2 giảm **`31.7%`** (`0–2`), **`17.6%`** (`3–5`), **`21.2%`** (`6+`) | `r3 §2.1`: ≥ 50% là ủng hộ mạnh; < 10% + vẫn đảo chiều là bác bỏ trực tiếp; còn lại chưa kết luận. Ngoài ra `r3 §2.1` cấm tuyên bố xác nhận từ `4` block | **ĐƯỢC HỖ TRỢ (chính xác và thận trọng)** — tránh nói *"không có hiệu ứng"* vì cả `4/4` block đều giảm nhất quán về dấu (`-0.032` đến `-0.041`), chỉ là **dưới ngưỡng 50%** và **`n = 4` thiếu độ phân giải `p`** |
| **Simpson trên WN18RR:** *"Đổi thứ tự hai đầu 4/4 nhưng giảm đều 0/4"* | `control_G0`: `0.384120 / 0.407432 / 0.391686` (`0-2 − 6+ = -0.007566`, `0/4` low>high, `0/4` giảm đều). `edge_native_rewire`: `0.360855 / 0.364696 / 0.340462` (`0-2 − 6+ = +0.020393`, `4/4` low>high, `0/4` giảm đều; `0-2 < 3-5` ở cả 4 block!) | `r3 §2.1` không định nghĩa tường minh *"xóa đảo chiều Simpson"* là `0-2 > 6+` hay giảm đơn điệu nghiêm ngặt `0-2 > 3-5 > 6+` | **CHƯA ĐỦ BẰNG CHỨNG / MƠ HỒ ĐỊNH NGHĨA** — **tuyệt đối cấm** tuyên bố *"tái nối đã xóa hoàn toàn nghịch lý Simpson"* hoặc chọn nghĩa `0-2 > 6+` hậu nghiệm! Còn thành phần `d=u` so với `d>u` vẫn tạo bậc `3-5` nhô cao hơn `0-2` (`0.3647` vs `0.3609`), và phần `composition` Kitagawa chỉ giảm từ `-0.1684` xuống `-0.0446` (chưa về 0) |
| **Hiệu ứng chuyển tầng `WN18RR`:** vai trò trực tiếp của tách `d>u → d=u` vs lan truyền gián tiếp | `d>u → d=u` (`n_eval=2.328`): **`-0.118939 [-0.127975; -0.109904]`**; `d=u → d=u` (`n_eval=6.261`): **`-0.019134 [-0.026541; -0.011726]`**; **`d>u → d>u` (`n_eval=1.657`): `+0.015882 [+0.010333; +0.021431]`** (`4/4` dương, `p=0.125`) | Không có ngưỡng riêng đăng ký trước; là bằng chứng giải phẫu cơ chế | **DIỄN GIẢI QUÁ MỨC nếu quy kết toàn bộ hiệu ứng cho riêng cạnh đối xứng trực tiếp.** Việc `d=u → d=u` cũng giảm `-0.0191` và đặc biệt `d>u → d>u` lại **TĂNG** `+0.0159` cho thấy tái nối quy mô lớn (`7.320` cặp cạnh) gây **tác động cấu trúc gián tiếp / tái phân bố toàn đồ thị** mà thiết kế hiện tại chưa tách được (chưa có `WN18RR_1170` trên GPU) |
| **H3 (`Init`, WN18RR):** *"Phù hợp về mô tả"* | `M_eval = 0.993969 [0.991085; 0.996154]`, `V_eval = 0.993636`; max trong 8 nhóm `M = 0.995431`. CI ghép `Init−Neg` `[0.9704; 0.9754]`, `Init−Batch` `[0.9895; 0.9944]` (cả hai dương) | `r2 §2.4`: `M_Init >= 0.50`, CI dưới `> 0.30`, vượt trội `Neg` & `Batch` | **ĐƯỢC HỖ TRỢ MÔ TẢ** (tuy nhiên vẫn bị giới hạn ở `n = 4` block, `p = 0.125`, `edge_keyed`, và **không được** gọi `0.994` là *"99,4% phương sai"*) |
| **H4 (`Neg`, WN18RR):** *"Nhỏ nhưng thiếu điều kiện bác bỏ đầy đủ"* | `M_eval = 0.020804 [0.020587; 0.021020]`, `V_eval = 0.024463`; max 8 nhóm `M = 0.027011`, `V = 0.028164`. So với `Batch` (`0.001652`), `Neg` **lớn hơn ~12,6 lần** | `r2 §2.5`: Bác bỏ H4 đòi `M < 0.15`, `V < 0.15` **VÀ** nhỏ hơn rõ rệt so với cả `Init` và `Batch` | **ĐƯỢC HỖ TRỢ (đúng tinh thần protocol)** — nếu viết *"bác bỏ H4 trên WN18RR"* là **sai quy tắc tiền đăng ký** vì `Neg > Batch` |
| **H5 (`Batch`, WN18RR):** *"Phù hợp vùng bác bỏ trên nhóm đã xét"* | `M_eval = 0.001652`, `V_eval = 0.002296`; max trong 8 nhóm `M = 0.002103 < 0.10`, `V = 0.002484 < 0.10` | `r2 §2.6`: Bác bỏ H5 khi `M < 0.10` và `V < 0.10` ở mọi bucket/tầng (dưới `edge_keyed`) | **ĐƯỢC HỖ TRỢ MÔ TẢ (có điều kiện)** — **không** khái quát sang `slot_indexed` hay batch SGD kích thước khác hay optimizer khác! |
| **H3–H5 trên `FACT_822` (thăm dò):** | `Init`: `M = 0.5034 [0.4845; 0.5203]` nhưng **`V = 0.9397`**; `Neg`: **`M = 0.4466 [0.4251; 0.4852]`** nhưng **`V = 0.0936`**; `Batch`: **`M = 0.0981`** (max 8 nhóm **`0.1928 >= 0.10`!**) nhưng `V = 0.0030` (max `0.0142`). CI `Init − Neg` chứa `0` | `r2 §§2.3–2.6`; FACT thăm dò | **CẦN ĐẶC BIỆT THẬN TRỌNG (phân kỳ mạnh giữa `M` và `V`):** Tổng `M_init + M_neg + M_batch = 1.048` (phi cộng tính rõ rệt!). Sự chênh khổng lồ giữa `M_neg = 0.4466` và `V_neg = 0.0936` gợi ý phân bố dịch chuyển thực thể trên FACT lệch đuôi rất mạnh (median bị chi phối bởi nhóm dịch chuyển nhỏ, còn mean bị kéo bởi các thực thể dịch chuyển lớn). **Cấm** kết luận `H5` bị bác bỏ trên FACT hoặc `Init` áp đảo `Neg` theo `M` trên FACT |
| **`FACT_822` `6+/one` & tương quan `Delta_r`:** | `6+/one` (`n_eval=39` / `147` tổng): `delta` tăng `+0.000364` (`0.050678 → 0.051041`), `spearman_rho = 0.979` (control) / `0.983` (edge) với `Delta_r` L2 trung bình | `r2 §2.1`: yêu cầu hồi quy phần dư mô hình `D` + cluster-bootstrap CI (`ego_cluster_boot_v1`) | **CHƯA ĐỦ BẰNG CHỨNG XÁC NHẬN (`NOT_VERIFIED` cho phần CI cụm & mô hình `D`):** `v2` thay phần dư mô hình `D` bằng *phần dư trừ trung vị ô* (`extended_analysis.py:218–221`), trọng số đều theo quan hệ (không theo số cạnh), **chưa tính CI cluster-bootstrap**, và `39` thực thể dùng chung tập con quan hệ nên **không độc lập**! |
| **Hướng thay đổi `Delta_r` (L2 vs `1 − cosine`):** | `WN18RR`: L2 `0.208390 → 0.204933` (**giảm**), `1−cos` `0.398019 → 0.408697` (**tăng**). `FACT`: L2 `0.238120 → 0.233314` (**giảm**), `1−cos` `0.190775 → 0.197304` (**tăng**) | `r2 §2.1` định nghĩa gốc `Delta_r = 1 − cos(r_a, r_b Q)` | **PHÁT HIỆN PHẢN BIỆN QUAN TRỌNG:** `v2` dùng L2, trái ngược hướng với định nghĩa góc `1 − cosine` trong protocol trên **cả hai KG**. Không được suy diễn *"tái nối làm giảm dịch chuyển quan hệ"* chỉ từ số L2! Nguyên nhân tiềm ẩn (giả thuyết chưa kiểm chứng trực tiếp): chuẩn `||r_k||_2` thay đổi khác góc vì trong TransE chỉ thực thể `E` bị chuẩn hóa L2 còn vector quan hệ `R` không ép chuẩn đơn vị — cần kiểm trực tiếp `||R_b||_2 − ||R_a||_2` trong `post_analysis.py` |
| **Đối chiếu E3 (`DOI_CHIEU_E3.md`):** | E3 `slot_indexed` và R2 Control `edge_keyed` cùng hướng `0-2 < 6+` gộp `4/4` block và giảm đều trong `d=u` / `d>u` `4/4` block | `r2 §4.2` (sanity check phân bố biên) | **ĐƯỢC HỖ TRỢ ĐỊNH TÍNH**, **KHÔNG** phải kiểm định tương đương phân bố (E3 dùng trung vị seed + 1 phép xoay ngoài fold; R2 v2 dùng trung bình 3 cặp chồng lấn + trung bình 5 phép xoay trên 80% fit) |

---

## 2. Rà soát khác biệt giữa R2 `v1`, `v2` và `v3` (và các lỗi kỹ thuật/biên tập nhỏ đã phát hiện)

| Khía cạnh | R2 `v1` (`run_analysis.py`) | R2 `v2` (`extended_analysis.py`) | R2 `v3` (`audit_cpu.py` + `render_report_v3.py`) |
|---|---|---|---|
| **Phép khớp Procrustes** | **1 lần** trên toàn bộ tập `fit` (`procrustes_holdout_distance`, `validation.py:169`) | **5-fold** phân tầng trong `fit`; lấy **trung bình 5 giá trị `delta`** trên `eval` | Tái tính **cả hai** riêng biệt (`calc()` kiểm chéo `1e-10`) và không trộn CI v1 với điểm v2 |
| **Kiểm soát suy biến hình học** | **KHÔNG có** kiểm tra `rank_fraction`, `orthogonality_error`, `norm_floor` hay `clip([-1,1])` | Có kiểm `rank_fraction >= 0.90`, `orthogonality_error <= 1e-6`, `norm > 1e-12`, `clip` | Kiểm `s.min() > 1e-10`, `norm(Q^T Q - I) < 1e-6`, không `clip` (dung sai so sánh `1e-10`) |
| **Định nghĩa `Delta_r`** | Không tính | Chỉ tính **L2** (lệch định nghĩa gốc `1 − cos` trong `r2 §2.1`) | Bổ sung **`1 − cos`** cạnh L2 — phát hiện hai thước đo **ngược dấu** trên cả 2 KG |
| **Mã hóa tiếng Việt & đầy đủ CI/p** | Ổn, có CI/p cho H1 tổng thể nhưng thiếu H3–H5, transitions, `6+/one` | **LỖI mã hóa UTF-8** (literal mojibake `"bá»•"` nằm ngay trong `render_extended_report.py:17`, finding `P3-07`); thiếu CI/p cho H1 | Sửa triệt để bằng renderer UTF-8 độc lập, đối chiếu SHA-256 401 đầu vào và 5 đầu ra |
| **Lỗi biên tập nhỏ phát hiện mới** | — | `residual_delta_r` thay phần dư mô hình `D` bằng trừ trung vị ô (không có CI cụm) | Trong `BAO_CAO_PHAN_TICH_R2_V3.md`: tiêu đề bảng dòng 32 ghi *"Giảm theo tỷ số hai trung bình"* nhưng chú thích dòng 35 lại ghi *"trung bình tỷ lệ giảm ghép theo block"* — hai đại lượng này xấp xỉ nhau trên R2 (`27.86%` / `27.79%`) nhưng **không đồng nhất về công thức**! Đã tách rõ hai cột trong `post_analysis.py` |

**Lưu ý quan trọng về phép khớp Procrustes `v1` vs `v2` vs `E3`:**
Cả `v1` lẫn `v2` đều **chưa khớp tuyệt đối** với cách gán 1 phép xoay ngoài fold của `E3` (`crossfit_distances`). Vì `v1` và `v2` cho kết quả H1 gần nhau (`-0.036135` vs `-0.036148` trên WN18RR; `-0.000839` vs `-0.000796` trên FACT), sai khác do chọn biến thể căn chỉnh là rất nhỏ (~`1.3e-5` trên WN18RR, ~`4.3e-5` trên FACT) — **nhưng vẫn phải khóa trước** một phương pháp chính duy nhất cho báo cáo cuối và báo phương pháp kia làm kiểm tra độ nhạy.

---

## 3. Đánh giá thống kê: CI, `exact p`, đơn vị suy luận và khái quát hóa

1. **Giới hạn độ phân giải của `n = 4` block:**
   - Số hoán vị dấu hai phía là `2^4 = 16`, nên **`p` chính xác tối thiểu luôn bằng `2/16 = 0.125`**. Bất kỳ phép kiểm định dấu hay Wilcoxon signed-rank nào ở `n = 4` đều **không bao giờ** đạt `p < 0.05`, dù cả `4/4` block cùng dấu và kích thước hiệu ứng lớn đến đâu.
2. **Khoảng tin cậy `t` (`df = 3`, `t = 3.1824`) và `4^4 = 256` bootstrap:**
   - Khoảng `t` đòi giả định phân bố chuẩn của trung bình block (không kiểm chứng được ở `n = 4`).
   - Exhaustive `4^4` bootstrap chỉ có tối đa `256` giá trị rời rạc, độ phủ thực tế dưới `95%` nghiêm trọng khi `n = 4`. Do đó **chỉ được gọi là khoảng mô tả độ ổn định theo block**, tuyệt đối không diễn giải như khoảng suy luận tiệm cận.
   - Đáng chú ý: trên `FACT`, `v1` CI `[-0.001707; +0.000028]` và `v2` CI `[-0.001655; +0.000063]` đều chứa `0` dù `4/4` block đều âm — phản ánh đúng sự bất định lớn của `FACT`.
3. **Không độc lập giữa các seed và giữa R2 với R3:**
   - Ba cặp `(13,37)`, `(37,101)`, `(101,13)` dùng chung seed tuần hoàn nên trung bình lại thành `1` số/block (đúng quy tắc không lấy `n = 12`).
   - **R2 và R3 không độc lập** (cùng đồ thị, cùng commit, cùng 3 seed, cùng `edge_keyed`). Tuyệt đối **cấm** gộp R2 + R3 thành `n = 8` block để hạ `p` xuống dưới `0.125`!
4. **Hạn chế khái quát hóa (External Validity):**
   - Cả 4 block chia sẻ **cùng một đồ thị cố định** và **cùng tập `eval` cố định** (`10.246` WN18RR / `2.631` FACT). Các con số không phản ánh phương sai giữa các đồ thị hay quần thể thực thể khác.
   - Thiết kế *transductive* (các thực thể `fit`/`cal`/`eval` nối cạnh trực tiếp với nhau).
   - `FACT_822` và `RELATION` trùng `8.708` ID / `8.351` bộ ba → không được xem là hai bằng chứng độc lập nếu đặt cạnh E3.
   - **Kiểm tra độ lệch mô hình chưa làm:** `ego_cluster_boot_v1` (Tầng 2, `r2 §3.3`) chưa được áp dụng cho các tương quan cấp thực thể như `residual_delta_r` (`FACT 6+/one`).
   - **Hiệu ứng chỉ gắn với cấu hình cụ thể:** `TransE-L2`, `d=64`, `FP64`, `400` epoch, `batch_size=1` SGD trên kernel CUDA cố định, `neg_mode=edge_keyed`, và một cách tái nối bảo toàn bậc cụ thể (`WN18RR_7320` gồm `7.320` cặp cạnh — chưa chạy `WN18RR_1170` để kiểm tra liều đáp ứng).

---

## 4. Câu chữ *Results & Discussion* đề xuất (không làm mạnh hơn bằng chứng)

> **Results (đề xuất tiếng Việt):**
> *"Trên lượt chạy Dev hoàn tất R2 (`168/168` mô hình, `TransE-L2` FP64 `d=64`, `400` epoch, `edge_keyed`, `n=4` block độc lập với 3 cặp seed chồng lấn mỗi block), can thiệp tái nối bảo toàn bậc trên `WN18RR_7320` làm thay đổi độ trôi biểu diễn trung bình (Edge − Control) là `−0,036135` (khoảng tin cậy `t` 95% mô tả `[−0,042694; −0,029576]`, `p = 0,125` chính xác hai phía) theo Procrustes toàn tập `fit` (v1) và `−0,036148` (`[−0,042748; −0,029547]`, `p = 0,125`) theo trung bình 5 fold trên `fit` (v2). Khoảng chênh giữa nhóm lặp láng giềng (`d>u`) và không lặp (`d=u`) trên các thực thể G0 cố định giảm `27,86%` khi gộp (v1; `27,79%` ở v2) và giảm `17,6%–31,7%` trong từng tầng bậc (v2), đều nằm dưới ngưỡng `50%` tiền đăng ký cho ủng hộ mạnh H1. Theo phân rã Simpson ở trạng thái sau tái nối, hiệu `0–2` trừ `6+` đổi dấu từ `−0,007566` (`0/4` block dương) sang `+0,020393` (`4/4` block dương), nhưng không có block nào giảm đơn điệu nghiêm ngặt qua ba bậc (`0/4`, do `0–2` đạt `0,3609` thấp hơn `3–5` đạt `0,3647`). Do đó, kết quả H1 được xếp vào mức **chưa đủ bằng chứng kết luận**. Trên 72 checkpoint cô lập nguồn ngẫu nhiên của `WN18RR`, tỷ số dịch chuyển trung vị `M` và tỷ số bình phương dịch chuyển biên `V` của `Init` (`M = 0,9940`, `V = 0,9936`) vượt trội rõ rệt so với `Neg` (`M = 0,0208`, `V = 0,0245`) và `Batch` (`M = 0,0017`, `V = 0,0023`); kết quả phù hợp mô tả với H3 và vùng bác bỏ H5 dưới `edge_keyed`, nhưng chưa thỏa đầy đủ điều kiện bác bỏ H4 do `Neg > Batch`. Hai tỷ số này không cộng thành tỷ trọng phương sai."*

> **Discussion (đề xuất tiếng Việt):**
> *"Các quan sát bổ sung gợi ý hai điểm thận trọng khi diễn giải cơ chế. Thứ nhất, trên `WN18RR`, mức giảm dịch chuyển tập trung mạnh ở nhóm chuyển từ `d>u` sang `d=u` (`−0,118939`, `n=2.328`), song nhóm `d=u → d=u` cũng giảm (`−0,019134`, `n=6.261`) còn nhóm `d>u → d>u` lại tăng nhẹ (`+0,015882`, `n=1.657`), cho thấy phép tái nối tạo thêm ảnh hưởng gián tiếp lên toàn đồ thị thay vì chỉ triệt tiêu tác động cục bộ. Thứ hai, dịch chuyển quan hệ `Delta_r` theo chuẩn L2 và theo góc `1 − cosine` biến thiên ngược chiều nhau trên cả `WN18RR` lẫn `FACT_822` (thăm dò), nhấn mạnh không thể thay thế thước đo góc trong protocol bằng chuẩn L2. Trên `FACT_822`, `Init` và `Neg` cho tỷ số `M` gần nhau (`0,5034` so với `0,4466`, CI hiệu chứa `0`) nhưng tỷ số `V` khác xa (`0,9397` so với `0,0936`), cho thấy cấu trúc đuôi phân bố không đồng nhất giữa hai KG. Với `n=4` block cố định trên dữ liệu đã quan sát ở P1–P4 (đồng thời chưa đóng G2/G3), các kết quả trên chỉ có giá trị chẩn đoán cơ chế và lập giả thuyết; không thay thế xác nhận độc lập quy mô lớn hơn."*

---

## 5. Khuyến nghị ngắn gọn trước khi đóng báo cáo 26/12/2026
1. Khóa quyết định viết bằng log về: (a) chọn `v1` hay `v2` làm con số Procrustes chính (báo bản còn lại ở phụ lục độ nhạy); (b) không chọn hậu nghiệm tiêu chí Simpson yếu (`0-2 > 6+`).
2. Sửa ghi chú tiêu đề bảng dòng 32 của báo cáo v3 trong bản báo cáo tổng hợp cuối (tách rõ *tỷ số hai trung bình* vs *trung bình tỷ lệ theo block*).
3. Khi có R3, chỉ kiểm chứng độ ổn định/tái lập số học so với R2; giữ nguyên `n = 4` cho mọi `p`-value và CI.
4. Giữ rõ trạng thái G2 `SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION` và G3 chưa chứng nhận ở mọi trang tóm tắt/kết luận.
