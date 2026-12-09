# S44-004 — Hoàn tất phê duyệt và kiểm chứng lịch sử — 2026-11-28

**VERIFIED — HISTORICAL_TARGET_LEVEL**, chỉ cho archive/plan/log và retrievals
v3.1 khóa hash trong [AMEND-2026-004](../../../amendments/AMEND-2026-004.yaml).
Đây không phải chứng nhận WAL từng attempt. Gate A, G1/G2 và Stage 4.4 production
vẫn **BLOCKED**; không chạy stage tiếp theo.

## Phê duyệt và phạm vi

Đã kiểm 35 quyết định có sẵn, chưa có hai quyết định này; append đúng hai dòng,
giữ nguyên **57.505 byte prefix** của decision log. Không sửa các quyết định cũ.
Căn cứ là phê duyệt trực tiếp của PI trong phiên thực thi và lời xác nhận tiếp tục
của người dùng; không suy ra danh tính cá nhân. `approved_at_real` và
`recorded_at_real` đều là **2026-11-28T10:43:45+00:00**, thời điểm thực ghi nhận,
không phải ngày soạn nháp 27/11 hoặc thời điểm phát ngôn được suy đoán.

- `m1_acquisition_success_v2_approval_20261128`: mọi run cần provenance đầy đủ
  **và** acquisition thành công để cấp strict; thất bại, thiếu/mâu thuẫn outcome
  giữ nguyên retrieval nhưng chặn eligibility và ngắt chuỗi state tương ứng.
- `s44_004_historical_target_level_v1_approval_20261128`: duyệt phương án A cho
  riêng bộ v3.1 khóa hash. Run mới bắt buộc WAL `ATTEMPT_STARTED` /
  `ATTEMPT_OUTCOME` theo `attempt_id`; không được dùng ngoại lệ lịch sử.

Bản nháp YAML và báo cáo reconciliation gốc được giữ nguyên. Hồ sơ trình PI,
giải trình và báo cáo S44-V31-002 có thông báo cập nhật, giữ nội dung cũ làm lịch sử.

## Finding và bản sửa

- **ID / severity:** S44-004 / HIGH.
- **Thành phần:** `src/kg_pipeline/gates.py`, adapter mới
  `src/kg_pipeline/historical_acquisition.py`, CLI reconciliation hiện có.
- **Kỳ vọng:** §8.12 có kết quả tường minh cho mọi target; ngoại lệ lịch sử chỉ
  được áp dụng đúng phạm vi phê duyệt, không thay WAL của run mới.
- **Thực tế / nguyên nhân đã xác nhận:** verifier không đọc định dạng header /
  raw_acquisition / footer lịch sử nên trả `GAP_NO_PRODUCER`; nhánh legacy còn
  cấp `PASS` cho target-only SUCCESS không có `attempt_id`.
- **Tái lập:** test `test_new_run_target_only_success_without_attempt_id_wal_is_blocked`
  trước sửa thất bại với `PASS != FAIL`; test lịch sử chưa import được adapter
  vì nhánh này chưa tồn tại. Không phải giả thuyết từ số lượng blob.
- **Sửa tối thiểu:** chuyển lõi reconciliation sang module dùng chung; CLI và gate
  gọi cùng adapter. Kiểm hash archive, retrievals, báo cáo tham chiếu và 59 member;
  đối chiếu header/footer, plan, tập target, outcome cuối theo thời gian acquisition,
  canonical v2 và song ánh retrieval/locator. Giữ cả hai event của target lặp.
  Gate nhận tham số tường minh `historical_archive`, trả nhãn
  `HISTORICAL_TARGET_LEVEL` và giữ trạng thái tổng thể BLOCKED. Target-only của
  run mới luôn bị chặn.
- **Hồi quy:** sai hash archive/retrieval/reference/member; thiếu header/footer;
  thiếu/thừa target hoặc sai count; outcome thiếu; target lặp; final outcome theo
  thời gian; retrieval locator trùng; run mới không thể tái dùng ngoại lệ lịch sử.
- **Blocker còn lại:** không có cho đối soát mức target trong phạm vi đã duyệt;
  các giới hạn bằng chứng và blocker production bên dưới vẫn còn.

## Bằng chứng theo tầng

| Tầng | Kết quả và giới hạn |
|---|---|
| IMPLEMENTED | Hai quyết định append-only, amendment APPROVED, adapter/gate/CLI, spec §8.12 và regression tests |
| TESTED | Lượt lịch sử + WAL: **20 passed** (13 lịch sử + 7 WAL); lượt cuối sau bổ sung 2 ca lịch sử: **15 passed**. `ruff check .` đạt. Static review độc lập không có finding cụ thể. |
| EXECUTED | Đối soát chỉ đọc archive thật vào thư mục mới; chạy lại phép so sánh eligibility S44-V31-002, không rebuild hoặc acquisition |
| VERIFIED | Bộ kiểm độc lập đọc lại archive, hashes, plans/logs và retrievals: **59 member, 27 log, 5.270 target, 5.271 event**, final **5.210 SUCCESS / 60 FAILURE**, một target có hai event đều giữ nguyên |

Archive: `C:\Users\ducan\AppData\Local\Temp\s44-receipts-5a11679a74a8436f8e000cb3431458a4\kg-data-pre-gate-a-audit-v1.tar.zst`

| Artifact | SHA-256 |
|---|---|
| Archive đầu vào (215.571.355 byte) | `9d72dfce30a63a1048e4e20cc08784a900e3de5d22401f6fe51af96cbedb5184` |
| Retrievals v3.1 | `23d67689080d7c10dfd4db32d409698459c048baa1ed6d281fc74b8cab29e5da` |
| Reconciliation mới, trùng từng byte báo cáo khóa | `764ad2b0f4f66f40910bd4c8bbe778d4bddef56aa0081363954e035582842da3` |
| Eligibility comparison mới, trùng từng byte bản cũ | `d4b84eb8bd5f2b44d12c66eb25d18a7384d558416081afa55b4954501c947aaa` |

Đầu ra mới: [reconciliation](20261128T104345Z/reconciliation/s44_004_reconciliation.json),
[kiểm độc lập](20261128T104345Z/independent_verification.json),
[eligibility impact](20261128T104345Z/eligibility_impact/impact.json) và
[experiment manifest](20261128T104345Z/experiment_manifest.json).
Kiểm độc lập không import adapter; tự đọc archive và tính lại tập target, kết quả
cuối, target lặp và song ánh locator. Archive được hash lại sau kiểm chứng.

Eligibility giữ **5.210** success và chặn **61** failure event; giảm 20 blob,
45 raw state, 4 cạnh và 6 body variant. Claim **1.865**, FactVersion **1.803**
không đổi qua phép nối ID lịch sử; không phải chứng nhận nội dung/temporal của chúng.

## Runtime, lệnh và kiểm tra repo

Sửa kết luận trước: **Python 3.11.9 vẫn tồn tại**, nhưng bị hạn chế truy cập trong
sandbox; ngoài sandbox, Application Control chặn DLL `select`. Python 3.11.9
chính thức có chữ ký import được `select`, nhưng DLL Parquet trong `.venv` tiếp tục
bị chặn. Không tắt hoặc sửa chính sách Windows.

Kiểm thử và đối soát chạy trên **Ubuntu WSL, CPython 3.11.18**, dependency cài
theo `requirements.lock.txt`, runtime riêng tại
`/home/ducan/.cache/s44-004-runtime-20261128/venv/bin/python` (gọi tắt `$PY`).
CWD luôn là chính workspace hiện tại, HEAD `1232c4e734e4f898e3f56925986a28531060bb6a`,
`dirty_state=true`. `$ARCHIVE` là đường dẫn WSL tương ứng với archive nêu trên.

```sh
$PY -m pytest -q tests/kg_pipeline/test_historical_acquisition.py tests/kg_pipeline/test_acquisition_attempts.py --basetemp=.pytest-tmp-s44-targeted
$PY -m pytest -q tests/kg_pipeline/test_historical_acquisition.py --basetemp=.pytest-tmp-s44-final-targeted
PYTHONPATH=src $PY docs/audit/m1_pi_proposals_20261127/s44_004_reconcile.py "$ARCHIVE" docs/audit/S44-004/20261128T104345Z/reconciliation
$PY docs/audit/S44-004/20261128T104345Z/verify_read_only.py "$ARCHIVE" docs/audit/S44-004/20261128T104345Z
PYTHONPATH=src $PY docs/audit/S44-V31-002/impact.py "$ARCHIVE" docs/audit/S44-004/20261128T104345Z/eligibility_impact
$PY -m ruff check .
git diff --check
```

Các lệnh tạo artifact chỉ được chạy với **thư mục đầu ra mới**; không rerun ghi đè
các thư mục đã dẫn. Kiểm tra schema experiment manifest và hash các file ngoài
phạm vi được lưu trong manifest.

Hồi quy toàn repo mở rộng (`pytest -q --basetemp=.pytest-tmp-s44-full`) đã được
dừng bằng SIGINT sau thời gian chờ I/O dài: **926 passed, 10 skipped, 2 failed**
trong 1.416,87 giây; đây là lượt **chưa chạy hết**, không phải full-suite PASS.
[Log đầy đủ](20261128T104345Z/pytest-full.log) ghi hai lỗi ngoài phạm vi:

- `tests/test_m2_measurement_v2.py::test_current_candidate_reports_remaining_registration_without_execution`:
  thiếu `outputs/m2_backbone/20261014T034042Z_65c464ba/experiment_manifest.json`.
- `tests/test_x1_execution.py::test_gold_preflight_reads_live_33_dev_ledger_read_only`:
  `X1_GOLD_LEDGER_MANIFEST_MISMATCH`. Không sửa ledger hoặc semantics X1.

`git diff --check` toàn cây không đạt do whitespace **có sẵn, ngoài phạm vi** ở
`.gitignore:99` và `docs/index.html:133,134,201,202,362,363,369`; hai file giữ
nguyên hash baseline của phiên. Diff các file tracked thuộc S44-004 đạt; file mới
được kiểm tra whitespace riêng. Không commit hoặc hoàn nguyên thay đổi của người dùng.

## Giới hạn vẫn áp dụng và điểm dừng

1. 14 event retry không có outcome riêng của từng HTTP try trung gian.
2. Không thể loại trừ run bỏ dở trước khi ghi log vì thiếu registry độc lập.
3. Bảy failure HTTP 200 thiếu chi tiết lỗi, dù nhãn failure tường minh đã được duyệt.

Chỉ hai quyết định trên được thi hành. Không sửa protocol/source lock, bản nháp
khóa hoặc artifact lịch sử; không truy cập `data/locked_test/`, không acquisition,
không chạy lại Stage 4.3 hoặc tự chuyển stage. Chưa kiểm Python 3.10 và chưa mở
production gate. **STOP sau báo cáo S44-004.**
