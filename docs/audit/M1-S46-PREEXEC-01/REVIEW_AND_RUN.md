# Bàn giao review và lệnh thực thi đang giữ

**Chưa chạy lệnh production trong đợt này.** Workspace: `outputs/m1_s46_preexec_01/workspace`. Run chuẩn bị hiện hành: `m1_s46_ready_02`.

## Review nội dung

Đọc `review_queue.jsonl` theo `body_variant_id`; `body_file` tính tương đối với workspace. Đây là index chưa có nhãn, không phải input review đã hoàn thành.

Mỗi record review hợp lệ phải có:

- `body_variant_id`, `body_text_sha256` đúng bytes đang đọc;
- `reviewer_id` thật, `full_body_reviewed=true` sau khi review toàn bộ văn bản;
- `domain_relevant`, `ontology_relation_possible`: boolean có căn cứ;
- `relation_ids`: chỉ tên trong `config/ontology.yaml`; khác rỗng khi relation_possible=true;
- `spans`: từng đoạn có `start`, `end` theo chỉ số ký tự Python và `text_sha256` của chuỗi UTF-8 `body[start:end]`.

Không tạo cờ đã review khi chưa làm. Ca chưa rõ không có record quyết định cuối; vẫn pending. HOLD/title+sapo-only cần đối soát extraction riêng, không dùng review boolean để vượt guard.

Lưu review hoàn tất vào **tệp mới** theo cấu trúc `{"reviews": [...]}`; không sửa tệp rỗng đã khóa trong gói ready_02. Cần lập input manifest phiên bản mới với hash mới và quyết định thực thi gắn đúng manifest đó. Audit accepted/rejected là bước khác: attestation phải gắn hash toàn bộ ledger và danh sách membership được chọn, không phải cờ tự tuyên bố PASS.

## Lệnh đã chuẩn bị, hiện chưa được cấp quyền thực thi

Từ repo root trong WSL, CLI đã có các tham số sau:

```bash
WS="$(pwd)/outputs/m1_s46_preexec_01/workspace"
PYTHONPATH="$WS/src" /home/ducan/.venv-evolving-kg/bin/python -m kg_pipeline \
  --repo-root "$WS" run-stage \
  --run m1_s46_ready_02 --stage 4.6 --phase main \
  --inputs inputs_m1_s46_ready_02/stage_4_6_inputs_manifest.json \
  --inputs-sha256 f821f42e74ebfdd91b2bb0c3c11b38369a82a0d29cd60b01e6a7be3827665e53
```

Gói này tham chiếu `approve_stage_4_6_m1_s46_ready_02_NOT_GRANTED`, chưa tồn tại trong decision log. Lệnh vì vậy phải bị guard chặn. Ngay cả khi được cấp quyết định chính xác cho gói rỗng review, corpus vẫn chưa thể PASS về khoa học. Sau khi bổ sung review, phải dùng đường dẫn/hash manifest mới, không dùng nguyên hash ví dụ trên.

Không dùng `scripts/prepare_stage46_package.py` để ghi đè run đã chuẩn bị. Script từ chối run tồn tại; các đợt tiếp theo dùng run ID/audit directory mới và giữ lịch sử.
