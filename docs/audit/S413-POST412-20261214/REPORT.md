# Stage 4.13 · Kiểm toán Chỉ đọc & Gói Chấm Mù Hậu-4.12 (`S413-POST412-V1`) · 14/12/2026

> **Quyết định khóa thiết kế:** `s413_post412_audit_design_lock_20261214` ([decision_log.jsonl](../../../decisions/decision_log.jsonl#L102), bảo toàn `prior_log_sha256 = 3027d871833bf0ce090f6298258c8e96b2becd95b606178b4e890583be5ef0cd`).
> **Trạng thái:** Phần kiểm toán kỹ thuật tự động Stage 4.13 đã **HOÀN TẤT (`PASS`)**; gói chấm mù `100` `FactVersion` hiệu lực đã khóa & sẵn sàng duyệt ngoại tuyến tại [review.html](../../../outputs/m1_s413_post412_blind_20261214/review.html). **Stage 4.13 `PASS`, Stage 4.14 Freeze và Stage 4.15–4.18 tiếp tục `BLOCKED` cho đến khi chấm và chấm điểm xong sổ JSONL 100 ca.**

---

## 1. Kết quả kiểm toán chỉ đọc (`outputs/m1_s413_readiness_20261214/`)

| Hạng mục | Kết quả thực tế | Artifact |
|---|---|---|
| **6 nhóm tiny-snapshot invariants + hồi quy** | ✅ **`70/70 pytest PASS`** (`0` skipped, `0` failed) · `verify_g1.py --ci --code-checks` **`4/4 PASS`** · `ruff` **`0` lỗi** | [stage413_audit.py](../../../src/kg_pipeline/stage413_audit.py) |
| **Schema Authority (`config/schema.yaml`)** | ✅ **`23/23` bảng `PASS`** | [pre_sample_evidence_summary.json](../../../outputs/m1_s413_readiness_20261214/pre_sample_evidence_summary.json) |
| **Entity-linking (`entity_map_v2` đóng băng)** | ✅ **`44/44` cụm gộp** (`0` gộp sai); ghi nhận **`84` cặp ứng viên tách alias** trên nhóm thực thể `≥ 10` lượt nhắc (công bố giới hạn, không sửa `entity_map_v2`) | [entity_linking_44_merges_audit.csv](../../../outputs/m1_s413_readiness_20261214/entity_linking_44_merges_audit.csv) · [entity_linking_fragmentation_audit.json](../../../outputs/m1_s413_readiness_20261214/entity_linking_fragmentation_audit.json) |
| **Source-copying (`twin_pairs_ge_090.jsonl` ↔ Stage 4.12)** | **`0` cặp sao chép chéo báo**; `366/366` cặp twin trong Stage 4.12 đều là cùng `source_url` trên `vnexpress_sohoa` (`806` LFID); trong `1.388` LFID có củng cố: **`922` có ≥ 2 `source_url`**, **`696` có ≥ 2 `source_id`**, `466` chỉ 1 `source_url` (gồm `73` LFID trích nhiều câu trong cùng `body_variant_id`) | [source_copying_audit.json](../../../outputs/m1_s413_readiness_20261214/source_copying_audit.json) |

## 2. Gói chấm mù hậu-Stage-4.12 (`S413-POST412-V1` · `100` `FactVersion`)

- **Giao diện duyệt ngoại tuyến:** [outputs/m1_s413_post412_blind_20261214/review.html](../../../outputs/m1_s413_post412_blind_20261214/review.html) (`html_sha256 = 309dec7c...`) · [sample.json](../../../outputs/m1_s413_post412_blind_20261214/sample.json) (`sample_sha256 = 78dae54e...`) · [receipt.json](../../../outputs/m1_s413_post412_blind_20261214/receipt.json).
- **Thiết kế đã khóa:** `100` `FactVersion` hiệu lực trên `100` `source_url` độc lập (`100` bài phân biệt, **`0` trùng lặp** với Gold-50, `works_at` 134 Dev và R3 72 mù), phân tầng: `developed_by: 12`, `works_at: 12`, `released_by: 12`, `partners_with: 10`, `integrated_into: 10`, `version_of: 10`, `invested_in: 10`, `acquired_by: 10`, `based_on: 8`, `succeeded_by: 6`.
- **Ngưỡng quyết định đã khóa trước khi chấm (`P_HT` = Horvitz-Thompson precision theo trọng số tầng):**
  - **`PASS`:** `P_HT >= 0,80` VÀ unweighted precision `>= 0,75` VÀ `0` vi phạm bất biến nghiêm trọng.
  - **`CONDITIONAL_ESCALATE`:** `0,70 <= P_HT < 0,80` HOẶC bất kỳ quan hệ lớn (`n >= 10`) nào có precision `< 0,60`.
  - **`FAIL`:** `P_HT < 0,70`.
  - **`BLOCKED`:** thiếu ca, sai chuỗi SHA-256, dấu thời gian trước mốc khóa, hoặc còn ca `REVIEW`.
