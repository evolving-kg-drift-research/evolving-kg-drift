# S410-REPRO-01 — Tái lập bảng DEV-06 từ Git và bộ artifact bàn giao

- **Phạm vi:** sửa khả năng tái lập của bảng DEV-06 (319 claim Arm 1 R2) từ commit và danh mục artifact.
- **Trạng thái (`AGENTS.md §5.1`):** `EXECUTED` trong checkout sạch trên máy này. Ngân sách archive: **0 request**. Không gọi Wayback, không dò mạng.
- **Kết quả:** bảng tái tạo đúng SHA-256 `c09e99ea…`. Chốt 304/319 giữ nguyên. Stage 4.11 production và các gate production giữ đóng.
- **Còn mở:** bộ artifact chưa có kho chia sẻ. Xem mục 5.

## 1. Nguyên nhân

- `.gitattributes` có `* text=auto eol=lf`. Ba tệp đầu vào có byte CRLF trên đĩa, khớp manifest DEV-06, nhưng Git lưu blob LF. Một checkout mới nhận byte khác manifest.
- SHA-256 của `request_log.jsonl` (DEV-04) được nhúng trong locator của bảng DEV-06. Vì vậy một byte khác làm đổi toàn bộ Parquet, dù số đếm vẫn giữ nguyên.
- **Đối chứng tại `7bf97eb` (trước khi sửa):** một clone sạch có 3/15 đầu vào lệch (`request_log.jsonl`, `scope_lock.json`, `claim_trace.csv`). Parquet tái tạo có SHA-256 `fe972267…`, khác `c09e99ea…`. Số đếm vẫn 319/304.

## 2. Sửa trong Git

| Commit | Nội dung |
|---|---|
| `59bb7b4` | Thêm `-text` cho đúng ba đường dẫn, theo quy ước đã có cho tệp khóa theo byte (`docs/audit/m1_acceptance_design_v2/**`, `sources/*.md`, `amendments/AMEND-2026-002.yaml`). Blob staged khớp SHA-256 trong manifest và byte trên đĩa ở cả ba tệp. Nội dung tệp không đổi. Không viết lại lịch sử. |
| `5ce9a12` | Thêm `scripts/s410_repro_catalog.py` (`build` và `check`, offline). |
| `0fc1420` | Thêm `docs/audit/S410-REPRO-01/artifact_catalog.json`: 143 mục. |

## 3. Danh mục artifact ngoài Git

- **Bundle:** `outputs/s410_repro_inputs/s410_repro_inputs.zip`, gitignored. 143 thành viên, 15 043 980 byte, SHA-256 `dcd4918a…`. Dựng lại hai lần cho cùng SHA, nên bundle tất định.
- **Nội dung:** replay manifest (1), blob DEV-02 (33), raw DEV-03 (53), raw DEV-04 (28), decoded DEV-04 (28).
- **Nguồn đã kiểm:**
  - Bundle: đọc được; 143/143 thành viên khớp hash.
  - `evolving-kg-drift.zip` (snapshot cục bộ 17/11, không trong Git): đọc được; 33/33 blob DEV-02 khớp hash.
  - Archive S44-004 `kg-data-pre-gate-a-audit-v1.tar.zst` (SHA-256 `9d72dfce…`): **không có trên máy này**. Bảng DEV-06 không đọc archive này; nó chỉ cần cho log chứng cứ DEV-02.
  - Raw DEV-03 và DEV-04: chỉ có trong thư mục làm việc (chưa commit). Đã đưa vào bundle.
- **Đầu vào manifest:** 14/15 khôi phục từ Git blob. Một (replay manifest) khôi phục từ bundle.

## 4. Nghiệm thu trong checkout sạch

Thực hiện trong WSL, với clone HEAD `0fc1420` tại thư mục ngoài repo và môi trường `requirements.lock.txt`:

| Bước | Kết quả |
|---|---|
| Đầu vào trước khi khôi phục | 14/15 khớp; `replay_manifest.json` thiếu (đúng dự kiến) |
| Khôi phục từ bundle | 15/15 khớp |
| `s410_repro_catalog.py check` | đạt; 143 thành viên |
| Tái tạo Parquet vào thư mục mới | SHA-256 `c09e99ea…`: **khớp** |
| Kiểm bảng | 319 dòng, 319 khóa duy nhất; 304 `VERIFIED`; 15 `TIME_BASIS_UNVERIFIED` với mốc null và cả ba cờ false; 5 claim R12 bị loại tại Dev-T1; cờ T1/T2/T3 = 81/203/304 |
| `pytest` (19 test S410) | 19 passed |
| `ruff check --no-cache .` | All checks passed |

**Tiêu chí đóng:** đạt đủ năm tiêu chí của lệnh (SHA-256, 319 khóa, 304 xác minh, 15 null, 5 R12).

## 5. Việc còn mở

1. **Kho chia sẻ cho bundle.** Bundle nằm trong `outputs/` (gitignored) và chỉ có trên máy này. Người phụ trách cần sao bundle (và zip snapshot nếu cần) lên kho chung. Đến khi đó, người khác chưa thể tái tạo bảng từ bộ artifact bàn giao.
2. **Archive S44-004.** Không có trên máy. Không ảnh hưởng bảng DEV-06, nhưng cần để kiểm lại log chứng cứ DEV-02.
3. **Replay DEV-04B và DEV-05.** Bundle có decoded HTML để phục vụ replay. Các replay này chưa được chạy lại trong clone sạch; nằm ngoài phạm vi REPRO-01.

## 6. Lệnh tái lập

```
git clone <repo> && cd <repo> && git checkout <commit>
# khôi phục đầu vào ngoài Git từ bundle (đặt tệp bundle vào outputs/s410_repro_inputs/)
python -c "import zipfile; zipfile.ZipFile('outputs/s410_repro_inputs/s410_repro_inputs.zip').extractall('.')"
python scripts/s410_repro_catalog.py check
python scripts/s410_dev06_consolidate.py --out-dir outputs/s410_dev06_handoff/arm1_r2_seed20261129_8d5778a0
python -m pytest tests/kg_pipeline/test_s410_dev04_probe.py tests/kg_pipeline/test_s410_dev05_offline.py tests/kg_pipeline/test_s410_dev06_consolidate.py -q
ruff check --no-cache .
```

Môi trường đã dùng: Python 3.11.18, `requirements.lock.txt` (pyarrow 23.0.0, beautifulsoup4 4.14.3, pytest 9.0.2, ruff 0.15.20).

## 7. Hash và chuỗi commit

| Mục | SHA-256 / giá trị |
|---|---|
| Parquet DEV-06 (đúng) | `c09e99ea468c9b563f4ccb695c8196ec155d9f84d1f99aa22b4391186abc7bc1` |
| Parquet tái tạo tại `7bf97eb` (đối chứng, sai) | `fe972267a78b2183a97959589fdbfeb529fd2987f15f8b599794e1c8ecc55ced` |
| Bundle | `dcd4918a9cb98535909002367c17a99d7d30264232d375c7d9a9188f462fef9e` |
| `scripts/s410_repro_catalog.py` (bản làm việc) | `f2cd0c2bef595e269959819edcf0d07f114d3421144e1e9eb17db332b263c4e2` |

Chuỗi commit: `7bf97eb` → `59bb7b4` (sửa Git) → `5ce9a12` (script) → `0fc1420` (catalogue).
