# Phụ lục M2 — Ba cặp có thật sự tương đương?

## Đối chứng cùng snapshot nhận diện được gì khi tín hiệu không đổi?

### Takeaway

Dữ liệu cùng snapshot cho biết độ phân tán do huấn luyện lại trên một đồ thị cố định. Muốn suy ra phân phối của độ dịch chuyển theo thời gian khi tín hiệu không đổi, cần thêm giả định về tương quan giữa hai lần huấn luyện và cấu trúc dùng chung checkpoint. [Cách ghép thực tế, dòng 412–504](../../src/experiments/prod_m2_m3_m4.py) · [Công thức M2](M2.md)

### Cited Findings

- [Zhu và cộng sự, Findings EMNLP 2024, tr. 334](https://aclanthology.org/2024.findings-emnlp.19.pdf) ghi nhận 8–39% truy vấn kiểm thử có dự đoán bất đồng giữa các mô hình KGE hiệu năng gần nhau trong thí nghiệm của họ. Khởi tạo, thứ tự mẫu dương và lấy mẫu âm đều có thể thay đổi giữa lần huấn luyện. Đây là cơ sở để lưu kết quả từng seed. Không ngoại suy tỷ lệ đó sang QA đa bước.
- [Schumacher và cộng sự, GEM 2021, phụ lục B–C](https://gem-ecmlpkdd.github.io/papers/GEM_1.pdf) so sánh 435 cặp từ 30 lần chạy cho mỗi thuật toán và đồ thị. Độ ổn định của điểm tổng hợp và của từng dự đoán khác nhau. Nghiên cứu này dùng năm thuật toán node embedding, chưa xác nhận thang điểm SED của TransE.
- [Mã KGE](../../src/kge/model.py) và [ánh xạ](../../src/kge/contract.py) gắn dòng khởi tạo với vị trí ID. Giữ số seed không đảm bảo giữ nguyên chuỗi biến ngẫu nhiên gắn với từng thực thể khi tập ID thay đổi.

### Inferences

**Phản ví dụ tự suy ra.** Giả sử phép căn chỉnh hoàn hảo, anchor cố định và hướng đơn vị sau căn chỉnh của một thực thể luôn là $x_{t,i}=(\sqrt{0.99},0.1 Z_{t,i})$, với $Z=\pm1$ đồng xác suất. Hướng tín hiệu không đổi. Khoảng cách $1-\cos=0.01(1-ZZ')$ bằng 0 hoặc 0,02. Giả sử độc lập giữa các seed, và $\rho=E[Z_{a,i}Z_{b,i}]$ giữa hai thời điểm của cùng seed. Khi đó

$$E[d_\mathrm{time,pair}]=0.01(1-\rho),\qquad E[d_\mathrm{within,pair}]=0.01.$$

Tín hiệu chung triệt tiêu, tương quan của sai số vẫn còn. Với $\rho=1$ như khi tái lập y hệt, cặp theo thời gian cho 0. Với $\rho=0.8$, kỳ vọng 0,002 bằng một phần năm nền 0,01. Nếu $\rho<0$ thì đổi chiều chênh lệch. Đây là kỳ vọng của một cặp, chưa qua trung vị hoặc LTO.

**Ngay khi sáu dấu độc lập** ($\rho=0$ trong mô hình trên), phân phối của từng cặp đã khớp nhưng trung vị khác nhau. [Liệt kê đầy đủ 64 tổ hợp, đã chạy và assert](m2_null_pairs.py) cho kết quả sau.

| Thống kê | Điều kiện trung vị dương | Xác suất |
|---|---|---:|
| 3 cặp cùng seed qua a,b | Ít nhất 2 trong 3 cặp rời khác dấu | 32/64 |
| 3 cặp khác seed trong a | Ba dấu không đồng nhất, đúng 2 cặp khác dấu | 48/64 |
| 6 cặp nội bộ gộp a,b | Cả hai mốc đều có dấu hỗn hợp, đúng 4 cặp khác dấu | 36/64 |

Ba khoảng cách trong một tam giác có thể độc lập từng đôi nhưng phụ thuộc đồng thời. Điều này đủ để thay đổi luật trung vị. Con số trên **không phải FPR** của $SED^+$. Trong ví dụ rời rạc có thể có MAD bằng 0 và phải dừng tính điểm theo [crossfit.py](../../src/drift/crossfit.py). Tái hiện từ thư mục gốc bằng `python -B "research_notes/Kiểm định nhiễu và drift KG/m2_null_pairs.py"`.

**Thứ tự đề xuất.** Giữ [protocol](../../configs/protocol_v1.yaml) với ba seed, sáu khoảng cách và báo cáo $r,SED^+$ như độ vượt nền tương đối theo nhóm. Trước W7, kiểm tra tính xác định bằng phát lại cùng đầu vào và seed. Dùng fixture không đổi cấu trúc nhưng đổi thứ tự ID có ánh xạ ngược để tách ảnh hưởng kỹ thuật. Giữ cố định cạnh, fold, nhóm degree, mã và hyperparameter. Độ lệch phát sinh trong phép đổi nhãn là độ nhạy của pipeline với biểu diễn dữ liệu. Nó không tự xác định lượng đổi nghĩa trong KG thực.

**Nếu cần hiệu chuẩn xác suất**, đề xuất đăng ký riêng đối chứng Dev theo cặp. Mỗi khối gồm hai bản sao cùng KG với yếu tố nhiễu phi ngữ nghĩa xác định trước, ba cặp seed rời giữa hai phía, cùng quy trình căn chỉnh, LTO và lọc thiếu. Lặp trên nhiều khối độc lập theo thiết kế phê duyệt trước, dùng khối khác để kiểm tra tỷ lệ vượt ngưỡng, báo cáo riêng từng nhóm degree và độ nhạy trên can thiệp đã biết. Ưu điểm là giữ cách ghép seed và công thức trung vị. Hạn chế là tốn thêm huấn luyện và kết luận chỉ đúng với cơ chế nhiễu đã mô phỏng. Ghép ba cặp nội mốc rẻ hơn nhưng không khớp phụ thuộc. Việc bổ sung seed, đổi null chính hoặc định nghĩa kiểm định cần phê duyệt trước, không chọn theo kết quả RR hay H1.

### Gaps

Chưa đo $\rho$ thực, độ bất ổn căn chỉnh hoặc FPR trên corpus. Ví dụ chỉ bác bỏ bảo đảm tương đương phổ quát. Không có bằng chứng từ phép tính này rằng chênh lệch luôn cùng dấu hoặc cần thay ngưỡng. Không thay đổi cấu hình, không chạy training hay dữ liệu khóa.
