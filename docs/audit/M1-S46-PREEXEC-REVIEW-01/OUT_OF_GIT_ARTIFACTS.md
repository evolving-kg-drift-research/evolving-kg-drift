# Danh sách artifact ngoài Git cho `M1-S46-PREEXEC-01`

**Phân biệt phạm vi bàn giao:**
- **Commit mã/test/config** chỉ khóa mã nguồn, schema, policy, baseline và bài kiểm thử hồi quy trong Git.
- **Commit hồ sơ audit** chỉ khóa báo cáo, manifest, danh sách phạm vi và biên nhận kiểm chứng trong `docs/audit/`.
- **Dữ liệu tái lập cục bộ** (raw blobs, document bundle, Parquet Stage 4.4/4.5, workspace chạy thử) nằm **ngoài Git** trong `outputs/` và không được commit vào kho mã.

## 1. Artifact ngoài Git & SHA-256

| Artifact (đường dẫn tương đối từ repo root) | Dung lượng / quy mô | SHA-256 | Vai trò |
|---|---|---|---|
| `outputs/m1_s46_preexec_01/workspace/inputs_s46/document_bundle.json` | 670.971.617 byte (gzip transport; 1.661.538.249 byte raw gốc) | `b485d23d2ad22cbbd7217b31e6e55aac412c9ed0549c9948464e29999955696a` | Bundle đầu vào Stage 4.6 (5.147 membership / 4.957 body variants) |
| `outputs/m1_s46_preexec_01/workspace/inputs_m1_s46_ready_02/stage_4_6_inputs_manifest.json` | 1.638 byte | `f821f42e74ebfdd91b2bb0c3c11b38369a82a0d29cd60b01e6a7be3827665e53` | Manifest đầu vào run `m1_s46_ready_02` (bản sao đối chiếu có trong Git tại `docs/audit/M1-S46-PREEXEC-01/ready_02/stage_4_6_inputs_manifest.json`) |
| `outputs/m1_s46_preexec_01/workspace/runs/m1_s45_exec_01/tables/document_clusters.parquet` | 4.957 cụm | `9c4feeb9cdb845cf1dd14f9072c2aeea2cfb7562fc83378edf75b9f961bfae1b` | Đầu ra parent Stage 4.5 |
| `outputs/m1_s46_preexec_01/workspace/runs/m1_s45_exec_01/tables/near_duplicate_candidates.parquet` | 1.608 cặp | `6d74df96b877a293b3c22ddb81f1cf5f5c56a7c3e6e1c806708ed2722ba58783` | Đầu ra parent Stage 4.5 |
| `outputs/m1_s46_preexec_01/workspace/runs/m1_s45_exec_01/tables/lineage_edges.parquet` | 218 cạnh | `7b8b0b625fa6e3bec97933241cad26ce7734f630c94d6df465f6b9aedb71594a` | Đầu ra parent Stage 4.5 |
| `outputs/m1_s46_preexec_01/workspace/runs/m1_s45_exec_01/reports/acceptance_c858c06688eb4f6d88c11a380632d08d.json` | Báo cáo nghiệm thu 4.5 | `dad4ef9acad12679055c5b33f575c65ffdd225b52f0eeda0b9c414539a877f59` | Bằng chứng parent Stage 4.5 |
| `outputs/m1_s46_preexec_01/preflight01_code.zip` | Bản lưu mã preflight 01 | `80f5cf4d80050b59efbafba39f678179239640384722280509f29367da24d04b` | Đối soát lịch sử `m1_s46_ready_01` |

## 2. Cách khôi phục trên máy mới

1. Khôi phục kho dữ liệu lịch sử Stage 4.3/4.4/4.5 từ bản sao lưu ngoại tuyến (`evolving-kg-drift.zip` / kho lưu trữ nội bộ của dự án) về `outputs/m1_a005_scope_01/workspace/` và kiểm đối chiếu SHA-256 3 bảng Parquet Stage 4.5 ở bảng trên.
2. Checkout đúng commit mã `M1-S46-PREEXEC-01` (xem lịch sử Git) và tạo workspace/gói mới bằng `scripts/prepare_stage46_package.py` (dùng run ID mới, không ghi đè run cũ).
3. Lưu ý EOL: trên clone sạch (LF theo `.gitattributes`), SHA-256 của `config/schema.yaml` và `package_fingerprint_for_src_root()` sẽ tính theo LF; không dùng lại hash CRLF cũ của `m1_s46_ready_02` cho gói mới.
