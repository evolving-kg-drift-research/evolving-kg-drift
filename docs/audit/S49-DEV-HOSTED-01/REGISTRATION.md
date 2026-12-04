# S49-DEV-HOSTED-01 — Đăng ký thử nghiệm bộ trích xuất Stage 4.9 với Hosted LLM (Meta Muse Spark 1.3 Contributor)

Ngày: 2026-12-04 (Asia/Bangkok).
- Cấu hình đăng ký: [`configs/s49_dev_hosted_extractor_pilot_v1.yaml`](../../../configs/s49_dev_hosted_extractor_pilot_v1.yaml)
- Dòng đăng ký trong decision log: `register_s49_hosted_llm_muse_spark_v1_20261204` (`depends_on`: `approve_hosted_llm_claim_proposer_v1_20261204`, `clarify_hosted_llm_provider_agnostic_v1_20261204`)
- Trạng thái hiện tại: `REGISTERED_AWAITING_SMOKE_TEST` (`GOLD_ONTOLOGY_PENDING`, `network_requests: 0`)

## 1. Model duy nhất (Q1)

- **Provider:** Meta
- **Endpoint:** `https://api.meta.ai/v1/responses`
- **Model ID:** `muse-spark-1.3-contributor`
- **Giới hạn:** Chỉ dùng duy nhất một model này; không đề xuất hay thử thêm ứng viên khác trong pilot S49.
- **Lý do bỏ arm local:** Máy cục bộ dùng GPU `NVIDIA GeForce RTX 2050 (4096 MiB VRAM)`, chưa cài `ollama`; model local lượng tử hóa `<= 3B–4B Q4` gần như chắc chắn `NO-GO` cho nhánh tự động (Gemini Flash-Lite trước đó chỉ đạt `P=0.59 / R=0.53` so với ngưỡng `0.85 / 0.60`).

## 2. Chế độ Contributor & rủi ro (Q2)

- **Chấp nhận kèm ràng buộc cứng:** Ở chế độ Contributor, Meta có quyền dùng prompt và output để huấn luyện các thế hệ model sau.
- **Chỉ được gửi:** Nội dung bài báo công khai, hướng dẫn trích xuất, ontology và schema.
- **Cấm gửi tuyệt đối:** Nhãn gold, nhãn người review, mọi dữ liệu trong `data/locked_test/`, bí mật/API key.
- **Khi chấm trên tập gold:** Chỉ gửi nội dung bài báo; nhãn gold giữ hoàn toàn trên máy cục bộ.
- **Rủi ro ghi nhận trước:** Các thế hệ model sau của Meta có thể đã thấy các bài báo trong corpus gửi đi trong chế độ Contributor.

## 3. Phương án khi `NO-GO` (Q3)

- **Ngưỡng X1 giữ nguyên tuyệt đối** (`precision >= 0.85`, `precision_ci_lower >= 0.75`, `recall >= 0.60`, `>= 2.5` fact đúng/bài, `span_verified >= 0.95`, `<= 2/50` bài lỗi đầu cuối). Cấm sửa ngưỡng sau khi xem kết quả.
- **Nếu `muse-spark-1.3-contributor` không đạt ngưỡng trên gold:** Không thử model khác trên cùng bộ gold đó. Thực hiện theo đúng thứ tự:
  1. **(i)** Dùng `muse-spark-1.3-contributor` để đề xuất claim, rồi **người xác nhận từng claim** (`docs/data_pipeline_spec.md §23` đã cho phép).
  2. **(ii)** Mở amendment mới cho một model khác, đi kèm **bộ gold mới**. Bộ gold cũ đã chấm một lần thì không chấm lại.

## 4. Ngân sách, bảng giá và cấu hình thực thi (Q4–Q5)

- **Trần ngân sách:** `30.0 USD` — cảnh báo tại `80%` (`24.0 USD`), dừng cứng tại `100%` (`30.0 USD`). Smoke test 1 bài cũng tính vào trần này.
- **Bảng giá tham chiếu (ngày `2026-12-04`, nguồn: Meta Model API / OpenRouter listing kiểm tra ngày `2026-12-04`; xác minh lại bằng usage thật từ smoke test):**
  - Input tokens: `$0.10 / 1M tokens`
  - Cached input tokens: `$0.002 / 1M tokens`
  - Output tokens: `$0.20 / 1M tokens`
- **Cấu hình giải mã & thử lại:**
  - `max_output_tokens: 4096`, `reasoning_effort: medium`
  - **Không dựa vào `temperature`:** tái lập dựa trên cache request/response bất biến có SHA-256 (`llm_cache.py`), không dựa vào `temperature = 0`.
  - **Lỗi & thử lại có chặn:** `max_retries = 2` (`N = 2`, tối đa `3` lần gọi). Lỗi `4xx` (trừ `429`) dừng ngay là `FAIL`; lỗi hết hạn mức (`429`), `5xx` và lỗi mạng thử lại tối đa `2` lần rồi `FAIL`. Không thử lại vô hạn.
- **API key:** Đọc duy nhất từ biến môi trường `META_LLM_API_KEY`; code adapter không đọc trực tiếp tệp `.env`.

## 5. Hiện trạng tập Gold (`GOLD_ONTOLOGY_PENDING`)

- Tập gold 50 bài của X1 (`b29f522b…`) được gán nhãn theo **Ontology 1.1** và đã từng được chấm trong pilot X1 (công khai lịch sử tiếp xúc gold).
- Stage 4.9 dùng **Ontology 2.0**. Vì vậy bước chấm gold đang ở trạng thái **`GOLD_ONTOLOGY_PENDING`** (bị chặn) cho tới khi người dùng hoàn tất chuyển nhãn gold sang Ontology 2.0 và prompt đã được khóa.

## 6. Thứ tự gọi API thật (Q6 — dừng và báo cáo sau từng bước)

1. **Bước 1 — Smoke test 1 bài Dev:** Đánh dấu `is_smoke_test: true` (`không dùng cho kết quả`), tính vào trần `30 USD`. Kiểm tra schema output, các trường `usage` (`input`, `cached`, `output`, `reasoning`), và xác nhận Meta API có hỗ trợ Batch API / prompt caching hay không. **DỪNG và báo cáo.**
2. **Bước 2 — 10 bài Dev:** Chỉnh prompt, đo token và chi phí USD thật cho từng bài, khóa prompt. **DỪNG và báo cáo.**
3. **Bước 3 — Chấm gold 1 lần duy nhất:** Chỉ chạy khi `GOLD_ONTOLOGY_PENDING` đã được giải quyết (nhãn gold đã chuyển sang Ontology 2.0) và mọi thứ đã khóa. **DỪNG và báo cáo.**
