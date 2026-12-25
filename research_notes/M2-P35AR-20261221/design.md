# P3.5a-R · Độ bền khi chuyển bộ sinh, một cặp đánh giá

21/12/2026 · Đăng ký trước lượt chính. Mô phỏng tổng hợp Dev độc lập. Giữ D6–D10, không chấm gate, không chạy KG, không đọc T07, tập khóa hoặc QA. Chỉ dùng thống kê ROLE48, mã và đặc trưng mô phỏng đã lưu của P3.5a. Đây là kiểm tra phân loại cấp khối. Không tái ước lượng ngưỡng Q95 hay Wilson của phép đo theo ID.

## Câu hỏi và mẫu

Mô hình đã học trên xung local của P3.5a còn phân biệt được drift khi thay hình dạng xung, nền nhiễu hoặc cho xung và drift đồng thời hay không? Khả năng chuyển giao mô hình đóng băng là kết quả chính. Khớp lại trên miền đích chỉ là đối chiếu.

- Seed mới 20359123 cho cả ID và Philox, thử kỹ thuật 912417. 256 lần lặp ghép cặp, mỗi lần 8 ngữ cảnh ROLE48 × 48 khối, cỡ 13 và 23 ID bậc cao lồng nhau. Tách theo lần lặp 0–127 để học, 128–255 để chấm. 49.152 khối mỗi lớp mỗi nửa mỗi cỡ. Không bỏ khối, không chọn seed. Batch 16, CUDA FP64 nghiêm ngặt theo P3.5a. Kiểm tra byte giữa các batch trên seed thử.
- Dùng cùng ID, hiệu ứng khối, nhiễu cơ sở, vị trí xung và khóa chọn ID giữa nhánh ghép cặp. Mỗi mẫu dùng đúng sáu cặp sạch j=0..5 để khớp EB_smyth và một cặp j=6 để tính 18 đặc trưng P3.5a. Mỗi hàng phân loại chỉ thấy đặc trưng của chính hàng đó.
- Điểm chính là uniform 40%, Δ=0,40 (mã 70 trong 1..81). Phân tích thứ hai là hỗn hợp 81 cấu hình dương P3.5a, chưa biết liều, tỷ lệ hay mẫu. Phân một cấu hình mỗi khối bằng hoán vị cân bằng trong từng nửa bằng NumPy, seed [20359123, 81, nửa]. Mỗi cấu hình xuất hiện 606 hoặc 607 lần mỗi nửa, cùng lịch cho mọi miền và hai cỡ. Lấy số ID như k_table và thứ tự khóa P3.5a. Lớp dương luôn có drift, lớp âm có xung và không drift. Không dùng lớp âm làm ước lượng tỷ lệ xung tự nhiên.

## Miền kiểm tra

Giữ rho theo bậc 0,20 / 0,35 / 0,70, vi và ngưỡng chặn của P3.5a local. Ký hiệu B là nhiễu chung chuẩn, e là nhiễu riêng chuẩn. Trong nền local không có xung, thành phần chung bằng √0,2 B − √0,8 × 0,03/√(0,03 × 0,97). Nếu có xung ở j=6 thì cộng √0,8 × A/√(0,03 × 0,97) trước khi nhân với √(vi rho). Giữ hằng số nền để chỉ thay đổi phần cộng. Giá trị 0,03 là tham số chuẩn hóa của bộ sinh cũ. Tần suất ép xung ở lớp âm là 100%. Drift cộng vào log sau khi chặn như P3.5a rồi chặn lại ở U.

1. legacy dùng đối chứng chính xác theo luật P3.5a, âm local C0E1 và dương none (thành phần chung B). Chỉ dùng cho kiểm tra tái hiện ngoài mẫu.
2. matched dùng cùng nền local cho cả hai lớp. A = chỉ báo nằm trong cung tròn có độ dài Beta(1,5 và 2,5), tâm đều, như P3.5a.
3. smooth thay A bằng Gaussian trơn trên khoảng cách vòng d tới tâm, σ=0,15, nhân biên độ liên tục |N(0,1)| độc lập theo khối. Nhân thêm √[0,375/(σ√π erf(0,5/σ))] để E[A²] = 0,375 như matched trước chặn.
4. graded dùng cùng cung, nhân biên độ theo khối đồng xác suất 0,5 / 1 / 1,5 và chia √(7/6) để giữ E[A²].
5. t5 giữ A như matched, thay nhiễu riêng của mọi ID ở cả bảy cặp và hai lớp bằng e√(3/χ²₅) độc lập theo ID và cặp. Phương sai bằng 1. Không thay nhiễu chung.

Với mỗi miền 2–5 so sánh hai bài toán. separate là drift đơn thuần so với xung đơn thuần. mixed là drift cộng xung so với cùng xung không drift, ghép cặp cùng hiện thực xung. Không coi mixed là ước lượng tỷ lệ đồng xuất hiện thực. Dùng cả hai bài toán để xem ảnh hưởng của hình dạng và đồng xuất hiện riêng rẽ.

## Học và đánh giá

- Source là RBF khớp lại từ **đặc trưng train cũ** P3.5a local (128 lần đầu, không lấy hàng test). Dùng đúng lịch hỗn hợp trên cho nửa train, không lấy mẫu lại. Giữ độ chính xác lưu gốc của đặc trưng trước chuyển sang FP64. Kiểm tra thêm nguồn legacy mới để phân biệt sai lệch do đổi seed. Mỗi mô hình source cố định trên mọi miền trong cùng cỡ và bài toán drift. Target khớp từ 128 lần train mới của từng miền, từng bài toán. Cùng tập test mới cho cả hai. Không chọn siêu tham số theo test.
- F6_p34b và F17_nocorr dùng RBF Nyström ridge theo classify.py, 256 mốc cách đều, γ=1/d, λ=0,01. Thêm F16 (F17 bỏ kurtosis) và kurtosis đơn (chọn chiều bằng AUROC train). Chỉ học chuẩn hóa, mốc, dấu và ngưỡng từ train tương ứng. Không đảo chiều theo test.
- Báo AUROC (hòa 1/2), TPR và FPR test tại ngưỡng phân vị 95% lớp âm train (linear, >). Báo trung bình theo 128 lần test và MCSE = SD mẫu/√128. Đối chiếu ghép cặp target−source, F17−F6, F17−F16 và source−legacy source trên cùng lần lặp. MCSE có điều kiện trên mô hình đã khớp. Báo thêm AUROC gộp trên test để đối chiếu với P3.5a. Không dùng tỷ lệ báo giả phân loại này thay cho D6.
- Tính lại CPU độc lập ít nhất một khối mỗi chunk và cỡ, kiểm tra tất cả đặc trưng (sai số tuyệt đối ≤ 1e−10), đối chiếu riêng với reference P3.5a cho legacy. Kiểm tra toàn bộ SHA-256, kích thước, giá trị hữu hạn, tái tính AUROC bằng cách khác và kiểm tra lại bộ phân loại đối với mẫu lưu. Sai thì dừng và giữ bản gốc. Không đổi thiết kế sau xem kết quả. Không tự mở P3.5b hay chấm G3.
