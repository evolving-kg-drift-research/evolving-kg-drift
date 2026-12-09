# Stage 4.4 · Kiểm byte trực tiếp trên mẫu v3.1

Ngày 27/11/2026. **VERIFIED trong phạm vi byte của 4 blob đã khóa**. Có 8 locator phân biệt theo cặp (source_id, final_url), 10 retrieval strict và 11 retrieval partial trong mẫu. Cả 10 dòng strict khớp hash byte, có nguồn, URL cuối và thời gian UTC. Sáu tệp acquisition log được tham chiếu đều thiếu tại đường dẫn gốc. Phần xác minh độc lập đến từng dòng log còn mở.

| Ca khóa trước khi đọc byte | SHA-256 blob (tiền tố) | Byte | Locator | Strict / partial | Kết quả byte |
|---|---|---:|---:|---:|---|
| Tuổi Trẻ | 000b1651 | 464496 | 1 | 1 / 4 | Khớp |
| VnExpress | 00158935 | 260954 | 1 | 1 / 4 | Khớp |
| Tải lặp một URL archive | 4279245d | 236439 | 1 | 2 / 3 | Khớp |
| Nhiều locator chung hash | c9c89d27 | 160 | 5 | 6 / 0 | Khớp |

Mỗi lần đọc dùng đường dẫn inventory tương đối với gốc repository, trong phạm vi data/raw như raw_blob_reference_manifest quy định. Kích thước và SHA-256 tính từ byte khớp độc lập với inventory, hash audit và raw reference ở cả bốn ca. Hai lần tải của ca thứ ba là 03:19:41 và 03:20:36 UTC ngày 07/09/2026. Ở ca cuối, cùng 160 byte ứng với năm locator. Việc quy nguồn phải giữ retrieval_id và cặp nguồn–URL. Chỉ dùng hash sẽ không phân biệt được năm locator.

## Bằng chứng và tầng trống

[sample.json](sample.json) giữ quy tắc, hash đầu vào, inventory_row_id, raw_candidate_id, hash_audit_id, mọi retrieval_id, mọi đường dẫn và giá trị lịch sử. Đã kiểm kích thước và SHA-256 từng đầu vào được kê trong release_manifest, đối chiếu thêm số dòng, tên bảng, hash vật lý và hash ngữ nghĩa của ba sidecar. Release manifest là gốc tham chiếu cục bộ, hash của chính nó được ghi trong mẫu. [results.json](results.json) ghi đường dẫn đã giải, byte thực đo, ba phép so khớp và chi tiết từng retrieval strict. Mọi ID đã chọn đều được giữ nguyên.

Cả 5.168 hash inventory đều có strict_input_eligible và ít nhất một dòng strict trong retrievals. Tầng blob hoàn toàn thiếu strict provenance có **0 ứng viên** nên chưa thể kiểm byte trên tầng đó từ v3.1. Trong 11 dòng partial của mẫu, 8 dòng thiếu source_id, final_url và retrieved_at_real, 3 dòng thiếu final_url và retrieved_at_real. Kết quả byte không bổ sung các trường còn thiếu.

**S44-V31-001 · HIGH · Bằng chứng acquisition gốc.** Thành phần liên quan là data/evolving_kg_downstream_v3_1/tables/retrievals.parquet và sáu evidence_path trong results.json. Để xác minh độc lập cần mở đúng log, đối chiếu evidence_file_sha256 và record tại evidence_locator với evidence_record_sha256. Ngay ca đầu, log batch 001 Tuổi Trẻ thiếu ở gốc repository. Sáu đường dẫn đều nằm dưới data/stage_4_4_runs, thư mục này vắng mặt và release_manifest không liệt kê các log tương ứng. Chưa xác định được nguyên nhân log vắng mặt hoặc vị trí bản gốc khác. Chỉ bản log có hash đúng mới cho phép hoàn tất phép đối chiếu này. Có thể tái hiện bằng chế độ check bên dưới và xem acquisition_file_present. Không sửa pipeline hoặc thêm test hồi quy cho thiếu artifact. S44-004 vẫn thiếu WAL để đối soát cả các lần thử thất bại. Giữ nguyên trạng thái gate.

## Checkpoint mã và test

Nhánh codex/x1-data-pilot, HEAD bd9be962c04fc044a293eb4eab58ca7e23aa2def. Cây làm việc có sửa đổi tracked và untracked, index người dùng trống. Trong inventory.py, run_inventory vừa tiêu thụ chứng cứ acquisition vừa ghi manifest và cạnh revision. Trong gates.py, các sửa đổi Gate A và kiểm tra cấu trúc đi cùng khối kiểm Stage 4.4. Không có baseline riêng chứng minh quyền sở hữu các hunk phụ thuộc này. Dùng diff nhận diện toàn bộ trạng thái mã trong phạm vi src, tests, config, configs, scripts và pyproject.toml. Diff bao gồm công việc có sẵn, không dùng như bản vá Stage 4.4 riêng. Không tạo commit mới.

- [checkpoint.json](checkpoint.json) ghi HEAD, SHA-256 theo tệp và hash archive đúng byte. [worktree-before.txt](worktree-before.txt) ghi trạng thái Git trước khi tạo hồ sơ.
- [checkpoint.patch](checkpoint.patch) có SHA-256 5484dfe4ac79e2e48500aae0726b4f7c96d7a70e9d13bb7d1df163dc606c535e. Đã kiểm git apply --check --cached trên index tạm từ HEAD và kiểm từng tệp trong [worktree-code.zip](worktree-code.zip) với hash cây đang test.
- SHA-256 của config/schema.yaml đang test là 3b89e051852b0ba27aa50b3043cd3721d88c448e857f1f4e9cbf6773c798fbb7.
- **TESTED** bằng Python 3.11.9. python -m pytest -q tests/kg_pipeline đạt 321 test trong 46,56 giây. python -m ruff check . đạt. [pytest.txt](pytest.txt) · [ruff.txt](ruff.txt).
- Chỉ EXECUTED phép kiểm mẫu đọc trực tiếp. Chưa chạy production inventory hoặc bộ pytest toàn repo trong cuộc kiểm này.

## Tái lập

Dùng checkout riêng tại HEAD nêu trên, giải nén worktree-code.zip vào checkout để khôi phục đúng byte cả tệp mới. Cung cấp gói v3.1 và raw store ở đúng đường dẫn tương đối như trong sample.json, cùng audit.py từ thư mục báo cáo. Dùng Python 3.11.9 và PyArrow 23.0.0. Trong PowerShell tại gốc repository, chọn một thư mục đầu ra mới.

~~~powershell
$a = 'docs/audit/s44_v31_sample_20261127'
$out = Join-Path $env:TEMP ('s44-' + [guid]::NewGuid())
python "$a/audit.py" lock $out
Get-FileHash "$out/sample.json"
python "$a/audit.py" check $out
~~~

SHA-256 mẫu khóa là d9b82dd8c707552ad5348bbea629ed0e07c447f547cda75e7616275db9093cd8. SHA-256 results.json là 68fc46a87c128da19ef3bddd88f2f4514bf536ee8523a6796bb6245015f211fc. Đã tái lập cả hai hash trong thư mục đầu ra mới. Nếu đổi gốc checkout, resolved_path tuyệt đối trong kết quả sẽ đổi. So theo candidate, đường dẫn tương đối, trường thực đo và các trường retrieval.

Dừng ở mẫu đã khóa. Khi có bằng chứng acquisition gốc, kiểm lại sáu log đúng hash trước khi mở phạm vi. Một lượt kiểm riêng về byte sau đó có thể khóa phần còn lại của inventory theo relative_path và SHA-256, đối chiếu ba nguồn kỳ vọng như trên và dừng khi gặp sai lệch đầu tiên. Chưa thực hiện lượt đó. Mẫu chẩn đoán không cung cấp ước lượng tỷ lệ đạt của corpus.
