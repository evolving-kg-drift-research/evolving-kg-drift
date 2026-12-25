# P3 R3 · Kế hoạch tối ưu trên RTX 2050 trước khi chạy

25/12/2026 02:29 UTC+7 · Dev · Chờ duyệt · Hạn 26/12/2026 · [Hướng dẫn vận hành](R3_EXECUTION_GUIDE.md) · [Báo cáo R2 v3](runs/p3_full168_r2_analysis_20261225_v3/BAO_CAO_PHAN_TICH_R2_V3.md) · [Đối chiếu E3](runs/p3_full168_r2_analysis_20261225_v3/DOI_CHIEU_E3.md)

**Chưa chạy GPU.** Ưu tiên giảm thời gian GPU phải chờ lịch lấy mẫu, kiểm tra hai worker trước khi tăng lên ba. Chưa chọn cấu hình thắng. Không chạy trực tiếp CMD hiện tại. Hướng dẫn cũ ở PROJECT_STATUS và HANDOFF được giữ làm lịch sử.

## 1. Bằng chứng và phạm vi

| Giai đoạn | Trạng thái tại thời điểm kiểm | Việc còn lại |
|---|---|---|
| Scope C, AMEND-008 | M1 và M2. PROGRESS ghi E3 864/864, P6 có báo cáo. AMEND-009–011 thuộc Dev khác, 012 cho E0–E3 | G2 chưa có bằng chứng đóng 54 đơn vị chấm kép và phân xử. Chưa chứng nhận G3, không mở QA, P5, W7/W8, production hay locked test |
| P3 Phase 0 | Khớp SHA 3 tệp r2, 8 nguồn và 40 đầu vào ghim của manifest r3. Dựng lại đồ thị trên RAM bằng mã đã ghim | Giữ r3 §2.1, §§4.1–4.2, 4.4, 5, 6 và phần r2 được kế thừa. Phân biệt phiên bản protocol r3 với lần lặp R3 |
| Phase 1 | 32/32 hash đầu ra trong manifest khớp, checks ghi PASS. H1 quan sát và H2 có giới hạn theo KG | Không suy diễn kết quả can thiệp từ tương quan |
| Pilot cũ | pilot_e744_r3 thực hiện 14/14, 20 epoch, commit f3c4d7c. Cả 14 chuỗi loss trùng 20 epoch đầu R2 | Tham khảo, chưa phải thử A/B/C đồng điều kiện |
| R1 | 14 NPZ, lưu lỗi probe và RAM 1,962 GiB | Bảo tồn nguyên trạng |
| R2 | EXECUTED, FULL_COMPLETED lúc 21:04:51 ngày 24/12. VERIFIED trong phạm vi kiểm CPU bên dưới | Không lấy failure cũ làm trạng thái cuối. Không ghi đè. Không coi đây là chứng nhận cổng |
| R3 | Chưa tạo thư mục, chưa chọn worker, chưa cấp quyền thực thi | Duyệt thay đổi launcher và benchmark riêng, rồi duyệt chạy chính thức sau đo |

Main ở cf061293b92d2b5525f9273a83cc3cfa8afa4aaf, ahead 2 so với origin/main cục bộ, 8 worktree. Trước kiểm có 14 dòng sửa đổi và 98 dòng chưa theo dõi theo git status --porcelain, gồm .gitattributes, 9 tệp nhị phân audit, decision_log, báo cáo, script, ghi chú và tài liệu. Không reset, stage, commit hoặc push. **Mã chạy nằm trong p3-wsl-e744**, không nằm trong bản Phase 1 của main. Xem đầy đủ pin và đường dẫn trong hướng dẫn vận hành.

Kiểm lại 12 hash mã registration, dựng kế hoạch đúng SHA, so 4 commit, 24 batch, 168 receipt/NPZ với verifier và inventory, từng schedule, 67.200 loss và final loss. Native có 3 × 4 sai khác bằng 0, SHA khớp registration. Kiểm tách vai trò, các hash ID, thứ tự thực thể, graph pin, không dùng kết quả để đổi mẫu. Split fit/cal/eval là 20.213/10.100/10.246 và 5.192/2.689/2.631. Đây là kiểm tra hồ sơ và phép tính trên Dev. Chưa tái chạy native GPU hay chứng minh lịch sử mọi truy cập. Cờ parity trong stats lô là false theo torch_p3.py, chứng cứ native ở native.json, registration và receipt.

### Kết luận khoa học cần giữ khi tái lập

| Đại lượng trên WN18RR eval | R2 | Diễn giải |
|---|---|---|
| V1, xoay một lần trên fit | −0,036135 [−0,042694, −0,029576], p=0,125 | Giảm chênh gộp G0 27,86% |
| V2, trung bình δ từ 5 lần xoay | −0,036148 [−0,042748, −0,029547], p=0,125 | Giảm gộp 27,79%. CI t mô tả, 4 block độc lập, 16 hoán vị dấu |
| Cùng bậc, cố định ID G0 | 31,7% / 17,6% / 21,2% | Từng bậc dưới 50%, trên 10%. Giữ H1 chưa kết luận |
| Simpson theo trạng thái đồ thị | Thấp trừ cao −0,007566 → +0,020393 | Đổi thứ tự hai đầu 4/4, giảm đều 0/4. Không chọn hậu nghiệm một nghĩa của “xóa đảo chiều” |
| 72 checkpoint cô lập Init, Neg, Batch | M lần lượt 0,9940 / 0,0208 / 0,00165 | H3 phù hợp mô tả, thiếu điều kiện bác bỏ đầy đủ H4, H5 ở vùng bác bỏ trên nhóm đã xét. Không cộng các tỷ số thành phương sai |

E3 retrain và R2 Control có cùng hướng Simpson khi xét eval. Nhóm WN chuyển d>u → d=u có 2.328 ID, hiệu −0,118939. Nhóm còn lặp có 1.657 ID, hiệu +0,015882. FACT thăm dò, không gộp. Hiệu FACT v2 lần lượt +0,000632 / −0,002262 / −0,000563 theo bậc, 6+/one có 39 eval và +0,000364. V2 dùng L2 cho quan hệ. V3 bổ sung 1 − cosine, hướng khác L2 trên cả hai KG. Không thay định nghĩa E3 có trọng số và phần dư D bằng số P3.

## 2. Đo phần cứng và môi trường

Kiểm tra tại chỗ 02:18–02:27. Không đổi hệ thống, không đóng ứng dụng. Số nền biến động theo thời điểm.

| Thành phần | Quan sát |
|---|---|
| CPU, RAM | i5-12450H, 8 nhân / 12 luồng. Windows thấy 15,731 GiB. Trước WSL 3,70 GiB trống, dry-run sau khởi động còn 2,231 GiB, sau đó 2,487 GiB. Khi WSL dừng, 6 mẫu 3,81–3,87 GiB |
| WSL2 | Ubuntu 26.04.1 LTS, kernel 6.18.58.1, 12 CPU logic. .wslconfig memory=4GB, autoMemoryReclaim=gradual. Tổng 3.916 MiB, available 3.273 MiB, swap 0/1.024 MiB lúc kiểm. Ubuntu và docker-desktop dừng sau kiểm |
| CUDA | RTX 2050 4.096 MiB, WDDM 621.14, UMD 13.5. R2 Python 3.12.10, torch 2.9.1+cu128, CUDA 12.8, SM 8.6. Metadata venv hiện tại khớp torch, runtime 12.8.90, cuDNN 9.10.2.21, NumPy 2.5.5. Không khởi tạo context CUDA mới |
| GPU nền | 6 mẫu 02:22:15–30, util 28/0/0/27/36/24%, trung bình 19,2%, memory util 34–54%, VRAM dùng 702 MiB, 39,16–39,44 °C, 1,73–1,80 W. Bảng SMI ban đầu báo cap 70 W, truy vấn power.limit riêng trả N/A. WebView2 và DWM dùng engine 3D. Không có pilot. Không thể đo allocated/reserved của phiên đã thoát ngoài số lưu R2 |
| Nền Windows | Tổng working set theo tên có thể trùng trang chia sẻ. WebView2 1.851, ChatGPT 1.436, Brave 1.180, agy 912, Chrome 855, Python 659, Node 646 MiB. Không thấy Orca trong nhóm lớn. Mẫu CPU MSPCManager 308%, System 53%, WMI và WebView2 19% mỗi tiến trình, 100% tương đương một luồng. Chưa quy lỗi dừng cho ứng dụng cụ thể |
| Lưu trữ, điện | C trống 151,595 GiB, D 13,265 GiB. Sáu mẫu bộ đếm nền đọc/ghi C 2,49–21,76 / 0–50,05 MiB/s, D 1,79–6,85 / 0 MiB/s. Đây là lưu lượng thực tại thời điểm kiểm, chưa đo băng thông tối đa hay chi phí DrvFS. R2 2.446.531.198 byte. Balanced, AC, pin 99%, idle sleep AC/DC 0. Kiểm tra lại nguồn, nắp máy và sleep guard trước khi chạy |

## 3. Thời gian thực tế và nguyên nhân

Nguồn là 24 tệp batch_b*.json, metrics.jsonl và mốc UTC trong receipt. Mỗi lô huấn luyện 7 mô hình đồng thời, không nhân wall time thêm 7.

| R2 hoàn tất | Lô | Giờ lô | s/epoch lô | epoch/phút | model-epoch/s | Khởi tạo/lô | Chờ host | CUDA đồng bộ | RAM thấp nhất | Peak allocated / reserved |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| WN18RR | 12 | 10,803 | 8,102 | 7,41 | 0,864 | 12,68 s | 58,86% | 40,20% | 2,335 GiB | 343,3 / 348 MiB |
| FACT | 12 | 4,563 | 3,422 | 17,53 | 2,046 | 4,91 s | 55,84% | 43,15% | 2,393 GiB | 91,1 / 348 MiB |

- Tổng 55.315 s, tức 15 giờ 22 phút trong lô. Từ registration đến report là 20 giờ 49 phút 47 giây, gồm ngắt, thời gian chờ người vận hành và chi phí ngoài lô. Chín thời điểm lỗi RAM khác nhau, thấp nhất 1,488 GiB. Log block cuối rỗng, có receipt, commit và exit. R1 còn có lỗi probe. Chưa xác định nguyên nhân các phiên detached mất tiến trình.
- **Chờ producer chiếm 32.061,52 s (57,96%).** pilot_stream.py:14–80 dùng spawn, Pipe, stack và concatenate. Một worker tạo cả bảy lịch. engine_p3.py:225–309 xáo cạnh, băm khóa theo cạnh/epoch, tạo RNG, thử mẫu và đối chiếu tập dương. Thời gian tạo lịch của một worker cộng được 54.903 s, chồng lên thời gian GPU. Không cộng lại vào wall time. Chưa tách riêng hash, shuffle, IPC và copy.
- **CUDA 22.720,92 s (41,08%).** torch_p3.py:125–205 giữ E/R trên GPU, nạp slots int32 mỗi epoch, kernel TransE cập nhật SGD trực tiếp, 7 block CUDA × 64 thread mỗi launch cho lô đầy đủ. Mỗi chunk tối đa 4.096 cạnh phải đồng bộ và kiểm thời gian. Không có bước autograd forward/backward/optimizer Python riêng. Số CUDA gồm launch và đợi đồng bộ, không suy thành GPU util. Max launch 0,644 s.
- Khởi tạo lô 211,12 s. Kiểm RAM trong epoch 28,56 s (0,052%), respawn tối đa 0. Sau khi trừ chờ, CUDA, khởi tạo và probe còn khoảng 293 s trong lô cho kiểm tra, truyền, ghi log và các phần khác. Tổng khoảng từ mốc batch đến receipt cuối 90,63 s, chỉ là chỉ báo ngoài lô. Dữ liệu đồ thị dựng ở tiền kiểm. Không thấy bằng chứng nút thắt chính là tải đĩa. torch_pilot.py:54–87 flush và fsync từng dòng trên /mnt/c. Không bỏ kiểm tra hoặc giảm bằng chứng.
- **Tín hiệu ba worker** trên chính b0/p0 WN của R2 là 76 epoch dở, 3,79 s/epoch, 54,76 s chờ và 230,87 s CUDA, loss 7/7 trùng tiền tố R2. Sau đó RAM xuống 1,488 GiB. Tách khỏi thống kê hoàn tất. Pilot cũ WN 2 worker 102,22 s/20 epoch gồm 11,70 s khởi tạo, FACT 3 worker 40,66 s gồm 11,14 s. Không ghép hai phép đo khác cấu hình thành ETA đã đạt.

## 4. So sánh phương án

| Ưu tiên | Phương án | Lợi ích, rủi ro và cách quyết định |
|---|---|---|
| A1 | Giữ 7 mô hình/lô, giới hạn producer 1/2/3. OMP_NUM_THREADS, MKL_NUM_THREADS, OPENBLAS_NUM_THREADS đều 1 trong tiến trình | Tác động trực tiếp phần chờ, tránh tranh luồng. Phân nhóm 7, 3+4, 2+2+3 tạo giới hạn do nhóm chậm nhất. Spawn sao chép đồ thị và buffer trong WSL 4 GB. Ghi worker thực tế, kiểm tra thư viện thực dùng một luồng |
| A2 | Đóng ứng dụng sau khi lưu, chạy foreground ngoài Orca, log theo lần thử, theo dõi tăng dần | Giảm RAM và quét lặp metrics. Không xóa cache toàn hệ thống, không tự tắt ứng dụng và không thay power plan |
| A3 | Nếu A1 chưa đạt, đo CPU theo pha, tái dùng dữ liệu chỉ đọc, prefetch tối đa 1 epoch, xem xét producer sống qua lô | Đã có pipeline producer song song. Không có DataLoader để bật persistent_workers. Chỉ thử khi kiểm seed, trạng thái generator và SHA lịch. Ưu tiên giảm IPC, tránh bản sao |
| A4 | Đo riêng H2D, pinned memory, non-blocking và double buffer, tạm Linux native | Chỉ thử khi profiling cho thấy lợi ích sau chi phí RAM. Giữ đầu ra chính thức trên C và fsync. Không thay mã đã ghim trong R3 |
| B | FP16/AMP, Tensor Cores, torch.compile, CUDA Graphs, vector hóa, sinh âm GPU, fused optimizer, batch SGD lớn hơn, tăng số mô hình đồng thời | Hoãn sang đề xuất độc lập. FP16 đổi FP64. Kernel tùy biến không có chuỗi matmul/optimizer thông thường để thay trực tiếp. Graphs có thể làm mất kiểm soát từng launch. RNG, thứ tự cập nhật, làm tròn và phân bố tài nguyên có thể thay đổi. Mọi thay đổi mã, pin hoặc số học phải được duyệt và kiểm parity riêng |

## 5. Benchmark đề xuất sau phê duyệt

**Điểm chặn kỹ thuật.** torch_pilot.py:89–105 và nhánh CLI cuối tệp cố định pilot 20 epoch b0/p0. Pilot từ chối max_workers khác 3 và không truyền tham số đó vào train_batch. Không dùng full làm benchmark. Đề xuất một trình đo riêng ngoài worktree, nhập code đã ghim và gọi train_batch trên pilot_specs, truyền giới hạn trực tiếp, giữ nguyên native, host_probe, guard, callback và kiểm chứng. Chủ sở hữu duyệt trước khi viết/chạy. Không sửa trainer.

| Cấu hình | Worker yêu cầu | Dữ liệu giống nhau | Điều kiện |
|---|---:|---|---|
| A | 1 | WN18RR_7320 và FACT_822, b0/p0, (13,37), đủ bảy nhánh | Chuẩn thời gian và đối chiếu |
| B | 2 | Như A | So với A và tiền tố R2 |
| C | 3 | Như A | Chỉ khi B đủ RAM, không suy từ VRAM đơn thuần |

- Thư mục riêng `runs/p3_bench_<UTC>/<A|B|C>/<lần>/`, tạo mới độc quyền. Lượt đầu A→B→C, lặp C→B→A nếu an toàn. Warm-up 3 epoch đầu mỗi lô, đo 4–20, giữ đủ 20 loss. Ứng viên sát nhau hoặc nhiễu nhiệt thì lặp cặp tương ứng. Không mở rộng số epoch pilot. Cặp 37/101 và 101/13 thuộc full. Không chạy 4 worker khi chưa có dữ liệu ổn định và phê duyệt bổ sung.
- Ghi thời gian tiền kiểm và init, wall toàn lô và từng epoch, throughput epoch/phút và 7×epoch/s, cạnh/s, producer/IPC wait, cuda_s, max launch, probe, I/O. Lấy mẫu 1 giây theo cùng UTC và đồng hồ đơn điệu. Thu GPU util trung bình/P50/P95, memory util, peak VRAM toàn thiết bị và allocated/reserved, °C, W, CPU host/worker, RAM Windows min, WSL used max và available min, swap, disk. Tách theo lô và worker thực. Đo overhead monitor bằng lượt A có/không lấy mẫu phụ, luôn giữ guard. Giá trị thiếu ghi N/A, thiếu tín hiệu an toàn thì dừng.
- Đối chiếu lịch lấy mẫu, loss từng epoch với R2[:20]. A/B/C phải trùng E, R, loss, final và SHA lịch của cùng 20 epoch. R2 chỉ lưu E/R cuối 400 epoch. Không dùng NPZ cuối làm chuẩn E/R epoch 20. Lưu chênh max tuyệt đối, tương đối và số phần tử khác bit. Không dùng độ lớn drift để chọn cấu hình.
- Trước mỗi lượt, mục tiêu Windows còn 6–8 GiB sau WSL, theo dõi 60 s. Khuyến nghị chặn mới dưới 6 GiB, giữ cứng 2 GiB lúc chạy. Dùng sụt RAM lớn nhất của lượt trước và đỉnh bộ nhớ worker để xét lượt sau. Không tăng nếu không chứng minh đủ dự trữ, có swap tăng, probe lỗi hay tràn WSL. VRAM giữ điều kiện engine.capacity là min(2.048 MiB, free−768 MiB). Dùng thêm peak toàn thiết bị và dao động nền đo mới để dự phòng, không coi 348 MiB là toàn bộ VRAM. Worker thực bị giảm tự động thì ghi đúng và không tính là lượt đạt của cấu hình yêu cầu.
- ETA giây = 12 × tổng hai KG của (init + 400 × thời gian epoch ổn định + ghi/kiểm lô) + tổng tiền kiểm và xác minh bốn block. Dùng trung vị các lượt và kịch bản chậm nhất, cộng thời gian phục hồi riêng. Chọn ETA ngắn nhất qua mọi kiểm tra, ưu tiên ít worker khi chưa phân biệt được thời gian. Để đạt 7–10 giờ cần tổng hai thời gian epoch khoảng 5,25–7,50 s trước overhead, so với 11,52 s hiện tại. Riêng CUDA cũ đã 6,31 giờ. Chưa chứng minh đạt mục tiêu.

## 6. Hạn và phê duyệt

Tính bảo thủ đến 00:00 ngày 26/12 giờ Việt Nam. Lúc 02:29 còn 21 giờ 31 phút. Nếu tái diễn thời lượng R2 20 giờ 50 phút thì chỉ dư khoảng 41 phút trước chi phí chuẩn bị và nghiệm thu. Nếu ngân sách 2 giờ cho nghiệm thu, cần khởi chạy trước 06:38 ngày 25/12 với kịch bản một worker không gián đoạn 15 giờ 22 phút, sớm hơn nữa để bù ngoài lô. Nếu đo được 10 giờ, mốc tương ứng là 12:00. Hoàn thành trong ngày 26/12 khả thi hơn. Chưa thể cam kết hạn hoặc đóng G2.

Cần duyệt riêng gói kiểm thử launcher và đo A/B/C, sau đó duyệt cấu hình và từng block R3. Cần quyết định cách diễn giải Simpson và quy tắc fold cho báo cáo chính trước so sánh R3, giữ các phép đã tính dưới nhãn riêng. Không sửa protocol, mở rộng 1170, thay backend hoặc coi R3 là mẫu thống kê mới. Chỉ tạo R3_BENCHMARK_RESULTS.md và R3_REPRODUCIBILITY_REPORT.md khi có số đo tương ứng.
