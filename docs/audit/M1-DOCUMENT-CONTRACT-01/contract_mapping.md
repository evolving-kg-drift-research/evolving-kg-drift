# M1-DOCUMENT-CONTRACT-01 — Đối chiếu hợp đồng `document_clusters` và `document_memberships`

> Nguyên tắc: Giữ nguyên exact-body clustering đã có như một kết quả kỹ thuật (`IMPLEMENTED_EXACT_ONLY`); không sửa `config/schema.yaml` theo runtime để giả vờ Stage 4.5 đã hoàn thành; không tự suy ra `source_lineage_group_id` hay `is_syndicated_copy`, không điền giá trị giả để vượt schema.

---

## 1. Bảng ánh xạ chi tiết từng trường của `document_clusters`

Nguồn đối chiếu: `config/schema.yaml` (dòng `374–384`), `docs/data_pipeline_spec.md §9` (Stage 4.5, dòng `1029–1056`), `src/kg_pipeline/contracts.py` (dòng `157–165`, `396`, `428`, `430`), `src/kg_pipeline/inventory.py` (dòng `1744–1763`), và kết quả `audit-schema` thực tế.

### 1.1. Các trường trong đặc tả / `config/schema.yaml`

| Trường đặc tả (`schema.yaml` / Stage 4.5) | Trạng thái trong runtime | Tên tương ứng / Producer tạo | Phân tích ngữ nghĩa & Khoảng trống | Consumer sử dụng |
|---|---|---|---|---|
| `document_cluster_id` | Có **tên khác, hẹp nghĩa hơn** (`undeclared`: `cluster_id`) | `inventory.py:1694` tạo `exact_cluster_id = stable_id("cluster", {"type": "EXACT_BODY_SHA256_V1", "body_text_sha256": body_sha256})`, ghi vào `document_clusters.cluster_id` | Chỉ là ID cụm **trùng nội dung chính xác** (`EXACT_BODY`), chưa bao hàm near-duplicate hay source lineage như đặc tả Stage 4.5 | `gates.py` (PK/FK `A-011`); `document_memberships.exact_cluster_id` trỏ FK tới `document_clusters.cluster_id` |
| `raw_source_id` | **Chưa có** trên `document_clusters` | Không có (chỉ có trên `raw_source_versions`) | Một cụm exact (hoặc lineage) có thể gồm `N` `raw_source_id` qua `document_memberships` (`300` cụm cỡ `2`, `42` cụm cỡ `3`, `8` cụm cỡ `4` trên `replay-02`); đặt scalar `raw_source_id` trên bảng cluster sẽ sai lực lượng `1-N` trừ khi chỉ định canonical | Không có trên bảng cluster (`extract/adjudicate/snapshot` nối từ `document_memberships`) |
| `duplicate_cluster_id` | **Chưa có ngữ nghĩa near-dup** | Runtime chỉ có `cluster_id` (`cluster_type="EXACT_BODY"`); `near_duplicate_candidates` đang dừng ở `NOT_RUN_BY_FROZEN_STAGE_A_POLICY` | Exact-body clustering hiện chỉ là lớp kỹ thuật Stage A (`EXACT_BODY_ONLY_STAGE_A_V1`), chưa có near-duplicate clustering có phiên bản | Chưa có consumer downstream |
| `canonical_document_id` | **Chưa có căn cứ tạo** | Không có | Chưa có quy tắc khoa học được phê duyệt để chọn 1 bản đại diện canonical giữa nhiều bản/nhiều nguồn trong cùng cụm (không tự chọn bừa) | Chưa có consumer downstream |
| `source_lineage_group_id` | **Chưa có căn cứ tạo** | Không có (`lineage_edges` đang `0` dòng) | Stage 4.5 lineage / copy-origin chưa chạy. Trùng `exact_cluster_id` (cùng publisher trong `4.739` cụm của `replay-02`: `0` cụm chéo nguồn) **không** chứng minh nguồn gốc sao chép hay độc lập giữa các URL khác | **`support_policy.py`** (`evaluate_evidence_independence`, dòng `228`, `434`) đọc trường này cho đánh giá độc lập nguồn C6 |
| `is_syndicated_copy` | **Chưa có căn cứ tạo** | Không có (`copy_origin_evidence` chưa tồn tại) | Chưa có bằng chứng syndication/reprint có phiên bản. **`support_policy.py`** trả về `UNKNOWN / SYNDICATED_COPY_MISSING_LINEAGE` nếu `True` mà thiếu lineage; điền `False` giả sẽ làm sai lệch kiểm chứng độc lập nguồn | **`support_policy.py`** (dòng `231`, `242`, `435`) |
| `dedup_method` | **Đã có cùng tên** | `inventory.py:1760` gán `"NORMALIZED_BODY_SHA256_V1"` | Hợp lệ cho lớp kỹ thuật exact-body, nhưng chưa đủ cho near-duplicate / syndication của Stage 4.5 | Kiểm toán nội bộ / `inventory.py` |
| `dedup_score` | **Chưa có** | Không có | Stage 4.5 yêu cầu score nếu áp dụng similarity; exact SHA-256 chỉ mang tính nhị phân kỹ thuật và không thay cho similarity score | Chưa có consumer |
| `algorithm_version` | **Chưa có tên cột này** | Runtime có `policy_status="IMPLEMENTED_EXACT_ONLY"` và `dedup_method="NORMALIZED_BODY_SHA256_V1"` (và `body_variants` có `normalization_version` + `parser_version`) | Thiếu trường `algorithm_version` tường minh theo yêu cầu Stage 4.5 (*"Mỗi cluster decision có `algorithm_version`"*) | `audit-schema` phát hiện thiếu |

### 1.2. Các trường chỉ có ở runtime `document_clusters` (ngoài `schema_version`)

| Trường runtime (`contracts.py:157–165`) | Producer tạo như thế nào | Ghi chú thiết kế |
|---|---|---|
| `cluster_id` | `stable_id("cluster", {"type": "EXACT_BODY_SHA256_V1", "body_text_sha256": body_sha256})` | PK kỹ thuật của cụm exact-body; `document_memberships.exact_cluster_id` trỏ FK vào đây |
| `cluster_type` | Hằng `"EXACT_BODY"` (`inventory.py:1754`) | Chỉ phản ánh đúng bản chất exact-body kỹ thuật |
| `body_variant_id` | `members[0]["body_variant_id"]` (FK -> `body_variants.body_variant_id`) | Đúng về mặt kỹ thuật vì mọi thành viên trong cụm đều chung 1 `body_text_sha256` / `body_variant_id` |
| `member_count` | `len(members)` | Đếm số `document_memberships` strict trong cụm exact (`1..4` trên `replay-02`) |
| `member_ids_json` | JSON danh sách `membership_id` đã sắp xếp | Bảo toàn dấu vết thành viên (`4.389` cụm cỡ `1`, `300` cỡ `2`, `42` cỡ `3`, `8` cỡ `4` -> `5.147` thành viên) |
| `policy_status` | Hằng `"IMPLEMENTED_EXACT_ONLY"` (`inventory.py:1761`) | Đánh dấu tường minh Stage A chỉ chạy exact-body, chưa chạy near-duplicate/lineage |

---

## 2. Bản đồ Consumer thực tế

| Consumer | Bảng / Trường đang đọc | Hành vi hiện tại & Tác động |
|---|---|---|
| `src/kg_pipeline/extract.py` (dòng `98–130`) | `document_memberships` (`body_variant_id`, `retrieval_ids_json`) + `body_variants` | Không đọc `document_clusters`; ánh xạ `body_variant_id -> source_id` qua `retrieval_ids_json` |
| `src/kg_pipeline/adjudicate.py` (dòng `222–243`) | `document_memberships` (`membership_id`, `raw_blob_sha256`, `body_variant_id`, `retrieval_ids_json`) | Không đọc `document_clusters`; giải provenance claim qua `document_memberships` + `retrievals` + `source_versions` |
| `src/kg_pipeline/snapshot_runner.py` (dòng `245–268`) | `document_memberships` | Kiểm chéo `claim_provenance` từ `document_memberships`; không đọc `document_clusters` |
| `src/kg_pipeline/gates.py` (dòng `42–43`, `277`) | `document_memberships`, `document_clusters` | Kiểm schema PyArrow + FK `document_memberships.exact_cluster_id -> document_clusters.cluster_id` và `document_clusters.body_variant_id -> body_variants.body_variant_id` |
| `src/kg_pipeline/support_policy.py` (dòng `227–248`, `432–443`) | `source_lineage_group_id`, `is_syndicated_copy`, `upstream_origin_id`, `story_group_id`, `origin_basis_ref` | Dùng ở lớp C6 đánh giá tính độc lập nguồn của claim. Suy diễn hoặc điền giả trên `document_clusters` sẽ làm sai lệch đánh giá C6 |
| `src/kg_pipeline/acceptance_runner.py` (dòng `28`) | Stage `"4.5"` (`dedup_policy`, `copy_origin_evidence` -> `document_clusters`, `lineage_edges`) | Khóa cổng Stage 4.5 theo đúng hợp đồng có phiên bản |
| `scripts/v4_dev_inventory.py`, `scripts/v4_build_story_groups.py` | `document_memberships.exact_cluster_id` | Chỉ dùng cụm exact-body kỹ thuật như tín hiệu phụ; ghi rõ `story_group_id` chưa được xây dựng trên production |

---

## 3. Quyết định thiết kế chốt & Phương án tối thiểu cho Stage 4.5 về sau

1. **Giữ nguyên exact-body clustering đã có như kết quả kỹ thuật (`IMPLEMENTED_EXACT_ONLY`):** `document_clusters` trong `replay-02` (`4.739` cụm từ `5.147` memberships) là cụm **trùng nội dung thân bài chuẩn hóa SHA-256**, hoàn toàn cùng nguồn nội bộ (`0` cụm chéo nguồn giữa `vnexpress_sohoa` và `tuoitre_congnghe`), **không** phải cụm câu chuyện độc lập hay đồ thị source lineage.
2. **Giữ `document_clusters` ở trạng thái `BLOCKED` trong `audit-schema`:** Không sửa `config/schema.yaml` chạy theo runtime chỉ để biến bảng này thành `PASS`; trạng thái `BLOCKED` phản ánh trung thực rằng Stage 4.5 duplicate/lineage chưa có ngữ nghĩa và chính sách được phê duyệt.
3. **Blocker cần mở khóa ở đợt Stage 4.5 riêng (phương án tối thiểu, chưa chạy trong đợt này):**
   - Tách rõ hợp đồng bảng cụm exact-body kỹ thuật (giữ PK `cluster_id` / `exact_cluster_id`, bổ sung `algorithm_version`) với hợp đồng **Stage 4.5 `document_clusters` / `lineage_edges`** (sử dụng bảng cầu `membership` cho quan hệ `N-1` thay vì đặt `raw_source_id` scalar trên cluster nhiều thành viên).
   - Phê duyệt chính sách có phiên bản cho near-duplicate (`dedup_score`, `algorithm_version`), quy tắc chọn `canonical_document_id`, và bằng chứng `copy_origin_evidence` trước khi sinh `source_lineage_group_id` và `is_syndicated_copy`.
   - Không tự suy ra `source_lineage_group_id` hoặc `is_syndicated_copy` từ cùng `exact_cluster_id`, cùng tiêu đề/story hay cùng publisher; không điền giá trị giả.
