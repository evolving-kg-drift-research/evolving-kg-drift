# P3 R3 · Bàn giao chạy độc lập trên Windows và WSL2

25/12/2026 02:30 UTC+7 · **Dừng ở bước duyệt** · [Kế hoạch và số đo](R3_OPTIMIZATION_PLAN.md)

Có thể đóng Orca sau khi lưu công việc cá nhân. Không có job P3 cần giữ từ phiên này. Không xóa workspace p3-wsl-e744 khi thoát Orca. Tên thư mục chứa Orca nhưng launcher gọi trực tiếp Git, WSL và Python. Chưa nghiệm thu một phiên thật sau khi đóng Orca. **Không nhấp RUN_P3_FULL168_R3.cmd hiện tại.** Nó đặt sẵn cờ duyệt GPU, mặc định ba worker và tự lặp qua các block.

## Đường dẫn và định danh

- Dự án chính `D:\User\HUCE\HK1_2627\3. MLOps+\Code\evolving-kg-drift`. Junction runs trỏ tới `C:\Users\ducan\evolving-kg-drift-runs`. Xóa qua junction cũng xóa bản gốc. Không dùng chung đầu ra giữa pilot, benchmark, R1, R2 và R3.
- Worktree thực nghiệm `D:\User\HUCE\HK1_2627\Orca\Workspaces\evolving-kg-drift\p3-wsl-e744`. Python Ubuntu `/home/ducan/.venv-p3-e729/bin/python`. Dùng -B, cấm -O. Không đổi .wslconfig, dịch vụ, giới hạn điện hay nhiệt.
- Gọi thư mục `research_notes/M2-EXT-P3/phase2/` trong worktree trên là P2 trong các bảng. Giao thức ở `research_notes/M2-EXT-P3/phase0_r3/protocol.md` và phần kế thừa ở `outputs/m2_ext_p3/phase0_20261222_r2/protocol.md`.
- R3 chính thức chỉ ở `runs/p3_full168_r3`. Log riêng `runs/p3_full168_r3_logs/<UTC>_<attempt>`. Cần đối chiếu lại cả đường dẫn thực Windows và WSL trước khi mở ghi. Chặn alias/symlink trùng R1/R2, thư mục có dữ liệu lạ hoặc không có registration hợp lệ.

| Pin của R2 | Giá trị |
|---|---|
| Git HEAD sạch | `898a39948a77e935499d665918fecc09d5f3906a` |
| phase0_r3/manifest.json | `ca3308a2578ce364821839f06db05280b0a720799920ee5527f0195fb1b38921` |
| Kế hoạch 168 | `1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d` |
| Run pin | `695acde51ac56067d78ca1bd8c06026704427e33f54f56100c2a72f896a47315` |
| Vai trò | `f60c20b5f6f91e7daf0624967a07cb58a085b61bd80a33a3fd3619b2d54701eb` |
| Native R2 | `e4b265b422199d3f094cdd0c522b6722934ea958237f7c6ed17308a7caf7963d` |

Run pin hiện được tạo từ manifest, code_hashes, plan, mode, epoch và HEAD. Không dùng pin chung để nhận diện duy nhất một thư mục. Review ID cũ trong script là lịch sử xét mã. Nó không cấp phép chạy R3.

## Việc làm được ngay, chỉ đọc

Mở PowerShell độc lập từ Windows. Không chạy hai bản. Các lệnh dưới không huấn luyện. Dry-run đánh thức Ubuntu, không tạo thư mục kết quả và không kiểm đủ điều kiện an toàn. Khi đã có phiên đang chạy chỉ kiểm trạng thái.

```powershell
$root = 'C:\Users\ducan\evolving-kg-drift-runs'
$repo = 'D:\User\HUCE\HK1_2627\Orca\Workspaces\evolving-kg-drift\p3-wsl-e744'
Set-Location -LiteralPath $root
git -C $repo status --short --branch
git -C $repo rev-parse HEAD
Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $repo 'research_notes\M2-EXT-P3\phase0_r3\manifest.json')
Get-PSDrive -Name C,D
Get-ChildItem -Path .\p3_full168_r3*
wsl.exe --list --verbose
nvidia-smi
powershell.exe -NoProfile -File .\check_p3_full168_r3.ps1
powershell.exe -NoProfile -File .\run_p3_full168_r3.ps1 -DryRun
```

Nếu WSL, Git, tiến trình hoặc telemetry không phản hồi, dừng. Không diễn giải lỗi truy vấn thành “không có job”. Khi chỉ cần kiểm tra mà Ubuntu đang dừng, có thể bỏ hai lệnh cuối để giữ máy ảo tắt.

## Kết quả kiểm và sửa tối thiểu đề xuất

Đã chạy dry-run Windows PowerShell lúc 02:19. Mã 0, đúng đường dẫn, fresh, RAM chỉ 2,231 GiB. Thử -DryRun -MaxWorkers 0 trả mã 1. Bash -n thành công. Chưa chạy nhánh có GPU, drop_caches, giả lập lỗi ghi, crash hay kiểm thử khóa đồng thời. Năm tệp cũ giữ nguyên SHA trong [manifest kiểm toán](runs/p3_full168_r2_analysis_20261225_v3/manifest.json). Các ca hồi quy dưới đây là đề xuất trừ khi ghi đã thử.

| ID và mức | Tệp, kỳ vọng, thực tế và cách tái hiện | Nguyên nhân, sửa tối thiểu và ca hồi quy | Trạng thái |
|---|---|---|---|
| P3-01 HIGH | runs/run_p3_full168_r3.ps1:64–75,176–211,254. Cần một phiên và một block. Đọc vòng while và continue sau exit 2. Hai cửa sổ có thể cùng vượt pgrep. | Kiểm tra rồi chạy không nguyên tử, lỗi pgrep bị che bởi true. Dùng mutex Windows và khóa độc quyền WSL trước ghi. Xác nhận PID, đường dẫn và giờ tạo. Dừng sau mỗi lần gọi, chỉ tiếp khi được duyệt. Giả lập hai cửa sổ, pgrep lỗi, report cũ, commit thiếu, exit 2 không tiến triển. Chưa quan sát hai phiên thật. | Chờ duyệt |
| P3-02 HIGH | runs/run_p3_full168_r3.ps1:75–80,154–163,197. Cần giữ sàn và dự trữ. Dry-run ở RAM thấp trả 0. Chạy thật gọi root drop_caches và có Y/SkipRamPrompt. preRam giữa block chỉ ghi log. | Loại bỏ thao tác cache toàn hệ thống và đường bỏ qua. Đo 60 s sau WSL, ngưỡng khởi động đề xuất 6 GiB. Giữ runner 2 GiB và đĩa 10 GiB, launcher 15 GiB. Giả lập 1,99 GiB, thiếu đĩa, probe chết, hạ RAM sau tiền kiểm. | Đã thử dry-run, chưa vá |
| P3-03 HIGH | runs/run_p3_full168_r3.ps1:121–128,324. Cần ngăn sleep. Windows PowerShell thực thi `[uint32]0x80000001` báo không chuyển được −2147483647. Script bỏ qua giá trị trả về. | Nguy cơ ép kiểu có dấu. Dùng giá trị UInt32 thập phân 2147483649 và 2147483648 lúc trả, kiểm tra lỗi và kết quả khác 0. Giả lập guard trả 0, ngoại lệ và giải phóng finally. Chưa gọi API đổi trạng thái thật. | Chưa xác minh hiệu lực |
| P3-04 MEDIUM | runs/run_p3_full168_r3.ps1:222 và runs/check_p3_full168_r3.ps1 tính số dòng/9.600. Áp lên R2 cho 103,7%. CHECK có thể in cả lỗi lịch sử và report hoàn tất. | Resume lưu thêm dòng. Tính theo model_id đã xác minh và epoch của lần đang chạy. Tách lỗi theo thời điểm. Kiểm lại 9.954 dòng R2, dòng cụt, resume một phần và lô WN chậm hơn FACT. Không sửa metrics gốc. | Đã tái hiện sai số |
| P3-05 HIGH | runs/RUN_P3_FULL168_R3.cmd, runs/CHECK_P3_FULL168_R3.cmd, runs/run_p3_block.sh, runs/run_p3_full168_r3.ps1:211–260,315–320. Chưa lưu đủ PID, exit ngoài CMD, hash và chứng cứ mới. Summary đếm tệp, chưa chặn lỗi verifier. | Giữ mã trước pause rồi exit /b. Ghi PID PowerShell, wsl.exe, shell và Python, UTC bắt đầu/kết thúc, exit từng tầng, stderr/stdout và hash. Yêu cầu bằng chứng mới đúng block. Kiểm thử exit thiếu, exit khác nhau, JSON lỗi, summary cũ, tiến trình con chết. Giữ tên riêng cho từng lần. | Chờ duyệt |
| P3-06 HIGH | P2/torch_pilot.py:451–523,553. Resume ghi lại commit_block cũ, batch cùng tên có thể thay nếu lô dở. Pilot không cho max-workers 1/2. | Chụp bản sao bất biến có SHA trước từng lần gọi, giữ lịch sử supersession. Chặn nếu không bảo toàn được. Trình đo riêng gọi đúng pilot_specs và train_batch. Thử fixture partial 3/7, receipt sai và kiểm không ghi lại checkpoint tốt. | Không sửa mã đã ghim |
| P3-07 MEDIUM | runs/p3_full168_r2_analysis_20261225_v2/render_extended_report.py:17 và BAO_CAO_PHAN_TICH_R2_V2.md. Đọc UTF-8 vẫn thấy “bá»•”. Thiếu CI và p H1. | Chuỗi hỏng đã nằm trong literal nguồn. Chưa xác định công cụ gây chuyển mã. Renderer v3 mới đọc bảng UTF-8, kiểm log, xuất độc quyền. Đã thử tái tạo trùng byte, chặn ghi đè và kiểm dấu. | IMPLEMENTED, TESTED, EXECUTED, VERIFIED trong phạm vi v3 |
| P3-08 GOVERNANCE | runs/p3_full168_r2_analysis_20261225/run_analysis.py:144–145 và runs/p3_full168_r2_analysis_20261225_v2/extended_analysis.py:40–50. V1 toàn fit và v2 năm phép xoay khác nhau. Δr L2 khác định nghĩa góc Phase 1. | Tái hiện bằng audit_cpu.py. V3 ghi riêng CI, p và hai metric. Đã kiểm 24 hàng chênh, 16 hàng Simpson, 24 hàng chuyển tầng, 576 tỷ số theo cặp, 48 hàng L2 và 52 nhóm FACT. Quy ước báo cáo chính và nghĩa Simpson cần chủ sở hữu xác nhận. | VERIFIED số học, chưa chốt diễn giải |

## Sau khi được duyệt

1. Lưu phiên bản launcher mới tách khỏi năm tệp cũ. Ghim SHA launcher, mã đo và ngữ cảnh phê duyệt. Thử dry-run, các ca lỗi trên thư mục fixture riêng, thử thoát giao diện bằng job giả vô hại. Không dùng thư mục R3 làm fixture. Kiểm manifest thật, tái tạo SHA kế hoạch, mã, Python và môi trường trước GPU.
2. Chạy benchmark theo [kế hoạch](R3_OPTIMIZATION_PLAN.md) sau duyệt. Ghi kết quả thực. Dừng và trình cấu hình thắng. Nếu chưa đạt điều kiện tài nguyên, không chạy bù bằng cách bỏ guard. Không dùng cờ dry-test của shell cho huấn luyện, nó ghi exit 2.
3. Sau phê duyệt R3, cắm sạc, lưu và đóng ứng dụng nặng, thoát Orca, mở console ngoài Orca. Đặt ba biến luồng bằng 1 trong phiên. Xác nhận khóa, guard, RAM, C, VRAM và tính sạch. Giữ cửa sổ foreground mở, không đăng xuất, sleep, đóng nắp hay gọi wsl --shutdown. Chỉ dùng bản launcher đã nghiệm thu, chuyển worker đo được xuống shell. Phiên đầu fresh, các phiên tiếp theo resume với đúng registration, --max-blocks 1. Không dùng mã duyệt cũ thay xác nhận mới.
4. Sau mỗi block, so đúng tập ID từ build_plan_168, hash thân receipt, checkpoint, schedule, 400 loss, native, dữ liệu và giới hạn. Ghi báo cáo rồi dừng. Không cho phép mã 2 tự chuyển block. Bảng dưới dùng chỉ số trong JSON. Mỗi block có 3 cặp × 2 KG × 7 nhánh.

| Block | Cặp seed theo thứ tự | Lô / mô hình lũy kế | Thời gian lô R2 | Trạng thái mong đợi |
|---|---|---|---:|---|
| 0 | 13→37, 37→101, 101→13 | 6 / 42 | 3,86 giờ | exit 2 và FULL_PARTIAL |
| 1 | Như trên | 12 / 84 | 3,90 giờ | exit 2 và FULL_PARTIAL |
| 2 | Như trên | 18 / 126 | 3,77 giờ | exit 2 và FULL_PARTIAL |
| 3 | Như trên | 24 / 168 | 3,84 giờ | exit 0 và FULL_COMPLETED |

## Sự cố và phục hồi

- Nếu gặp NaN/Inf E, R hoặc loss, kernel ≥1,5 s, sai seed, graph, role, parity, hash, mode, probe hoặc tài nguyên, giữ log và dừng. Không sửa một phần receipt, xóa JSONL, thay seed, tắt guard hay ghi vào R2. Nếu mất cửa sổ, xác minh PID và tiến trình WSL trước. Không tự giết tiến trình. Sau hai vòng không tiến triển báo chủ sở hữu.
- Resume chỉ sau chẩn đoán, đủ dự trữ, có phê duyệt và lưu phiên trước. Thiếu registration trong thư mục đã có dữ liệu, tệp đơn lẻ hoặc sai SHA là điểm chặn. Bảo toàn bằng chứng và đánh giá đường dẫn mới nếu cần. Chỉ bỏ qua cặp NPZ/receipt đã qua verifier. Lô dở huấn luyện lại từ epoch 1 cho model thiếu, không nối giữa epoch. Đối chiếu loss với lần hoàn tất. Không đếm cờ resumed như dòng trùng.
- Tiến độ bền vững là số model hợp lệ/168. ETA riêng theo KG, còn bao nhiêu epoch trong lô và số lô chưa chạy, cộng tiền kiểm, tuần tự hóa và xác minh. Chia đoạn metrics khi epoch quay về 1, đối chiếu theo block, pair_idx, dataset và tập model_id, không dùng duy nhất số dòng. Nếu lô dở kết thúc ở 400 nhưng chưa commit, xác minh bằng receipt và thời gian.

## Nghiệm thu cuối

- Dùng trình đọc độc lập với summary của launcher. Kiểm 168 ID duy nhất, 84 mỗi KG, 56 mỗi seed, 4 commit, 24 nhóm logic, đủ 400 epoch/ID, 67.200 loss, 7 nhánh mỗi nhóm, không có WN18RR_1170. Lưu đầy đủ metrics thô. Kiểm cả native fixture slot_indexed ở ba seed với sai khác 0 và edge_keyed ở toàn bộ thí nghiệm. Không so hai mode như cùng RNG.
- Ghép R2/R3 theo model_id. So graph, ID/thứ tự, domain, triplet seed, lịch, cấu hình, dtypes và shapes. Băm từng tệp rồi so byte từng mảng E/R/loss_history/final_loss đúng dtype và thứ tự. Tách thời gian, metadata và bao bì NPZ. Với từng mảng báo số phần tử khác bit, max và trung bình sai lệch tuyệt đối, max tương đối trên mẫu số R2 khác 0, đếm sai khác tại mẫu số 0 riêng. Không tự đặt epsilon để bỏ sai khác.
- Tái tính Procrustes định tâm với cùng fold, ID, tâm, hạng, trực giao, ma trận xoay, holdout, δ cosine, H1 ghép block, Simpson, chuyển tầng, H3–H5 và FACT. Đối chiếu riêng từng phương pháp v1/v2 cùng phiên bản thư viện. Dừng khi hình học suy biến hoặc phép so bắt buộc khác bit. Không gộp thành 8 block, không tăng n, không chọn lại giả thuyết.
- Chỉ lập R3_REPRODUCIBILITY_REPORT.md khi có bằng chứng R3. Lưu manifest đầu vào, cấu hình, hash mã, dirty_state, seed, kết quả và trạng thái IMPLEMENTED / TESTED / EXECUTED / VERIFIED riêng. Không dùng kiểm thử để cấp phép production.
