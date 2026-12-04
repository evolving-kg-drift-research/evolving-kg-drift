# Lệnh thực thi Stage 4.4 Replay (`m1_s44_parser_v3_01`) — Chưa thực thi

**Trạng thái:** Đã đối chiếu trực tiếp với `python -m kg_pipeline inventory --help` trong workspace LF sạch `outputs/m1_s44_parser_v3_preexec_01/workspace` (`cli_has_tuoitre_parser_version_flag = true`). **Chưa chạy lệnh production.**

## 1. Điều kiện tiên quyết trước khi chạy `--scientific-locked`

- Hiện tại `config_approval_inventory.status = "PROPOSED_UNFROZEN"` trên checkout LF sạch của `8a1fa89` do `data/manifests/config_baseline.json` đang khóa hash CRLF cũ (`e599b4f6…`) của `config/schema.yaml`, trong khi bản checkout LF sạch có `config/schema.yaml` thuần LF (`crlf: 0`).
- Trước khi chạy production khóa khoa học (`--scientific-locked`), cần phê duyệt và ghi nhận baseline inventory LF mới vào `data/manifests/config_baseline.json` + `decisions/decision_log.jsonl` (không sửa hash cũ để khớp giả).

## 2. Lệnh chạy Stage 4.4 (`inventory`) trong WSL

```bash
WS="$(pwd)/outputs/m1_s44_parser_v3_preexec_01/workspace"
PYTHONPATH="$WS/src" /home/ducan/.venv-evolving-kg/bin/python -m kg_pipeline \
  --repo-root "$WS" inventory \
  --run m1_s44_parser_v3_01 \
  --verify-inputs \
  --tuoitre-parser-version tuoitre_parser_v3
```

## 3. Lệnh kiểm Gate A sau khi Stage 4.4 hoàn tất

```bash
WS="$(pwd)/outputs/m1_s44_parser_v3_preexec_01/workspace"
PYTHONPATH="$WS/src" /home/ducan/.venv-evolving-kg/bin/python -m kg_pipeline \
  --repo-root "$WS" verify \
  --run m1_s44_parser_v3_01 \
  --gate A
```
