# Báo cáo Kiểm định Mù Độc lập `3A-2` (`S3A-BLIND-80-R01`, Phương án A)

- **Ngày khóa chứng cứ:** `2026-12-11`
- **Người chấm độc lập:** `R01` (chấm mù tuyệt đối kèm toàn văn bài báo, ẩn nhãn và lý do hệ thống)
- **Tệp nhãn gốc:** `docs/audit/S3A-BLIND-80-R01/s3a_blind_80_human_labels.jsonl` (`sha256: 7416d0cb6fff728044b05cc0870a13c786c29908f6fa3af0efec5298daa08fe9`)
- **Quyết định quản trị (`approve_s3a_blind_80_r01_option_a_freeze_v1_20261211`):** **Phương án A** — Giữ nguyên `developed_by_stage_norm_v1` (theo `AMEND-2026-007`), **không** tinh chỉnh hậu nghiệm từ điển dựa trên tập mù này để bảo toàn tuyệt đối kỷ luật chống rò rỉ đánh giá (`INV-06`).

## Kết quả định lượng chính (`n = 80`: `60 COMPLETED`, `15 ONGOING`, `5 UNCERTAIN`)
- **Tầng chuyển đổi `Pred = COMPLETED` (`n = 50`, tỷ trọng tổng thể `95,60%`):** `42 / 47 = 89,36%` (Wilson 95% CI `[77,41%, 95,37%]`).
- **Tầng giữ R&D `Pred = ONGOING` (`n = 30`, tỷ trọng tổng thể `4,40%`):** `10 / 28 = 35,71%` (Wilson 95% CI `[20,71%, 54,17%]`) — toàn bộ 18 lỗi là lỗi **bảo thủ** (không bơm cạnh giả vào KGE, chỉ rơi ~`2,8%` cạnh thật).
- **Độ chính xác không trọng số (`n = 75` dứt khoát):** `52 / 75 = 69,33%` (`[58,17%, 78,61%]`).
- **Độ chính xác có trọng số phân tầng Horvitz–Thompson (trên `1.205` mẫu raw `ONGOING` của `1.196` bài):** **`87,00%`** so với baseline Gemini V5 thô **`11,74%`** (**`+75,26` điểm phần trăm**).
- **Tập sống sót sau `B1a-Hotfix` (`68 / 80` mẫu, loại `12` rác self-loop/ontology):** `81,86%` có trọng số (`37/44 = 84,09%` tầng chuyển, `7/21 = 33,33%` tầng giữ).
- **Báo cáo JSON đầy đủ:** `docs/audit/S3A-BLIND-80-R01/s3a_blind_80_R01_evaluation_report.json`.
