# M1-S46-PARSER-V3-INTEGRATION-01 — Tích hợp hoàn chỉnh `tuoitre_parser_v3` vào `inventory.py`, CLI và `input_lock.json`

Ngày: 2026-12-03 (Asia/Bangkok). `network_requests: 0`. Chưa chạy lại Stage 4.4/4.5 hay Stage 4.6 production, không sửa artifact lịch sử.

## 1. Thay đổi mã & kiểm thử artifact thực tế

- **[`src/kg_pipeline/inventory.py`](../../../src/kg_pipeline/inventory.py) & [`src/kg_pipeline/cli.py`](../../../src/kg_pipeline/cli.py):**
  - Nối hoàn chỉnh `tuoitre_parser_version` từ CLI (`--tuoitre-parser-version`, mặc định `tuoitre_parser_v2` cho tái lập lịch sử) → `run_inventory()` → `extraction_cache` (`dict[tuple[str, str, str], dict[str, Any]]`, không dùng lẫn giữa v2 và v3) → `extract_body_for_source()` → `_extract_tuoitre_for_inventory()` → `body_variant_id`, `body_variants.parser_version` và `input_lock.json["body_parser_version"]`.
  - Phiên bản không hỗ trợ bị từ chối fail-closed (`ValueError`).
  - Ở `tuoitre_parser_v3`, chỉ giải phóng `UNVERIFIED_ARTICLE_REGION_HOLD` (gắn `VERIFIED_EMAGAZINE_REGION`) nếu khớp bố cục `div.detail-content.contentOuter.sp-detail-content` và `article_region_verified=True`; vẫn giữ `MISSING_TITLE`/`MISSING_SAPO` minh bạch. Vùng rỗng hoặc bố cục không xác định vẫn bị giữ `UNVERIFIED_ARTICLE_REGION_HOLD`.
- **Kiểm thử (`52 passed`, `ruff check --no-cache .`: All checks passed!):**
  - [`tests/kg_pipeline/test_inventory.py`](../../../tests/kg_pipeline/test_inventory.py) (`46 passed`, gồm `test_inventory_runner_and_cli_tuoitre_v3_artifacts_and_input_lock_parity`): chạy thực tế `run_inventory` (v2 mặc định) và CLI `inventory --tuoitre-parser-version tuoitre_parser_v3` trên fixture longform, đọc trực tiếp `body_variants.parquet`, `document_memberships.parquet` và `inputs/input_lock.json`, xác nhận khớp tuyệt đối `body_variants.parser_version == input_lock["body_parser_version"]`, khớp FK, giữ HOLD ở v2 và giải phóng HOLD kèm `VERIFIED_EMAGAZINE_REGION` + `MISSING_TITLE`/`MISSING_SAPO` ở v3.
  - [`tests/kg_pipeline/test_tuoitre_parser_v3_and_calibration.py`](../../../tests/kg_pipeline/test_tuoitre_parser_v3_and_calibration.py) (`6 passed`): xác nhận đường xuyên pipeline sang Stage 4.6 (chờ review, không tự `INCLUDE`), chặn vùng rỗng/không xác định, chặn phiên bản không hỗ trợ, và tái tạo khớp `SHA-256: 6f1e8f63…` lô 60 bài v2.

## 2. Lưu ý bắt buộc khi chuẩn bị replay Stage 4.4/4.5

- `active_parser_version` (`html_body_extract_v2+tuoitre_parser_v3`) áp dụng cho **toàn bộ bộ trích xuất** trong run (kể cả VnExpress), nên chọn `v3` sẽ đổi `body_variant_id` trên toàn bộ đầu ra dù `body_text_sha256` không đổi. Khi chạy lại Stage 4.4/4.5 ở đợt sau (khi được duyệt), phải đối soát ánh xạ `old_body_variant_id -> new_body_variant_id`, FK, cụm và lineage trên **toàn bộ đầu ra**, không chỉ 4 ca HOLD.
- Đề xuất `text_primary_scope_v1` vẫn giữ trạng thái `PROPOSED_AWAITING_EXPLICIT_APPROVAL` tại [text_primary_scope_proposal.md](../M1-S46-CALIBRATION-EXEC-01/text_primary_scope_proposal.md).
