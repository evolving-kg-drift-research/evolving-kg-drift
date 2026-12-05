# M1-S46-AI-CALIBRATION-REVIEW-02 — Tóm tắt Review AI Advisory (Rubric v2 + Ontology 2.0)

- **Thời điểm tạo (UTC):** `2026-12-04T16:36:42Z`
- **Phạm vi:** Đọc toàn văn độc lập **60/60** bài từ `docs/audit/M1-S46-RUBRIC-V2-01/calibration_review_template_v2.jsonl` theo `rubric_v2.md` và `config/ontology.yaml` (Ontology 2.0, 11 quan hệ).
- **Vai trò:** `AI_ADVISORY_CONTENT_REVIEW_ONLY` (`production_eligible=false`, `counts_as_human_reviewer=false`, `network_requests=0`).

## 1. Phân bố quyết định (60 bài)

| Quyết định | Số bài |
|---|---:|
| `INCLUDE` | 17 |
| `OUTSIDE_DOMAIN` | 33 |
| `NO_RELEVANT_RELATION` | 2 |
| `PENDING` | 8 |
| **Tổng** | **60** |

## 2. Phân bố theo 4 tầng mẫu

| Tầng mẫu (`calibration_stratum`) | INCLUDE | OUTSIDE_DOMAIN | NO_RELEVANT_RELATION | PENDING | Tổng |
|---|---:|---:|---:|---:|---:|
| `vnexpress_sohoa|kw=True` | 9 | 3 | 1 | 2 | 15 |
| `vnexpress_sohoa|kw=False` | 0 | 14 | 0 | 1 | 15 |
| `tuoitre_congnghe|kw=True` | 8 | 2 | 1 | 4 | 15 |
| `tuoitre_congnghe|kw=False` | 0 | 14 | 0 | 1 | 15 |

## 3. Các bài `PENDING` cần ưu tiên đối chứng (8 bài)

| Bài | Tầng | Lý do chờ (`pending_reason`) |
|---:|---|---|
| 01 | `vnexpress_sohoa|kw=True` | Ranh giới domain chưa rõ: bài về máy quang khắc bán dẫn nói chung, chỉ nhắc AI mang tính bối cảnh ở một câu. |
| 03 | `vnexpress_sohoa|kw=True` | AI chỉ được nhắc ở mức công cụ phụ trợ trong bài cảnh báo lừa đảo tiêu dùng, cần xác định ngưỡng liên quan domain cho chủ đề an ninh mạng/lừa đảo có nhắc AI chung chung. |
| 18 | `vnexpress_sohoa|kw=False` | Bài về robot hình người công nghiệp có năng lực tính toán 275 TOPS và nhận thức thời gian thực nhưng không đề cập tường minh tới AI/ML; cần quyết định ranh giới miền cho robotics không nêu rõ AI. |
| 31 | `tuoitre_congnghe|kw=True` | Ranh giới miền: AI chỉ được đề cập thứ yếu (incidental mention) trong bài báo cáo an ninh mạng tổng quát, không có mô hình/sản phẩm/công ty AI cụ thể. |
| 32 | `tuoitre_congnghe|kw=True` | Ranh giới kép: (1) AI chỉ là một phần chủ đề trong bài thiên về viễn thông/5G; (2) hợp tác với Qualcomm, Intel, AMD mới là dự kiến chưa ký kết. |
| 36 | `tuoitre_congnghe|kw=True` | Thực thể sản phẩm không có tên định danh cụ thể ('chatbot AI của Meta'), gây mơ hồ khi xác lập quan hệ developed_by hoặc integrated_into. |
| 40 | `tuoitre_congnghe|kw=True` | Ranh giới miền: trọng tâm bài là chip RFID chống hàng giả; AI/học máy chỉ được đề cập thứ yếu ở 3 đoạn cuối như giải pháp kết hợp đề xuất. |
| 54 | `tuoitre_congnghe|kw=False` | Ranh giới miền không rõ ràng: trọng tâm là tranh chấp kiểm soát 'thuật toán' TikTok nhưng không đề cập tường minh đến AI/ML. |

## 4. Các bài `NO_RELEVANT_RELATION` (2 bài)

- **Bài 13** (`vnexpress_sohoa|kw=True`): Bài chỉ liệt kê danh mục công nghệ và sản phẩm chiến lược ở mức khái niệm chung, không có cặp thực thể cụ thể (Person/Organization/Product/AI_Model) thỏa mãn 11 quan hệ của Ontology 2.0.
- **Bài 43** (`tuoitre_congnghe|kw=True`): Các hệ thống/ứng dụng AI được nhắc tới (hệ thống cảnh báo lũ của Google AI, bản đồ ngập lụt của Fathom Global, ứng dụng AI của JMA và NASA) đều không có tên định danh cụ thể và không có cặp thực thể hợp lệ cho 11 quan hệ ontology.

## 5. Lưu ý khai báo tiếp xúc AI (`saw_ai_proposals_before_review`)

- Nếu bạn **đã hoàn tất** lượt tự review 60 bài trước khi mở hồ sơ này, lượt tự review gốc của bạn vẫn giữ `saw_ai_proposals_before_review: false` và dùng hồ sơ này để lập ma trận bất đồng / rà soát chặt chẽ hơn.
- Nếu bạn **chưa hoàn tất** và đọc hồ sơ này trước khi chốt nhãn, theo Rubric v2 (D4), phiếu người review cần ghi `saw_ai_proposals_before_review: true` và nêu rõ `ai_exposure_scope`.
- Tệp mẫu trống `docs/audit/M1-S46-RUBRIC-V2-01/calibration_review_template_v2.jsonl` được giữ nguyên vẹn không chỉnh sửa.
