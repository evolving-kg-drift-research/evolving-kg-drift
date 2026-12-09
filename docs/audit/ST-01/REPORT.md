# ST-01 — Phê duyệt thứ tự supersession và valid_to — 2026-11-28

**IMPLEMENTED / TESTED** cho ghi nhận phê duyệt, đối chiếu mã–đặc tả và fixture
temporal. **Không EXECUTED / VERIFIED trên production.** Gate A, G1/G2 và Stage
4.4 production vẫn BLOCKED. Dừng tại báo cáo này để trình hợp đồng C3.

## Quyết định và phạm vi

PI phê duyệt trực tiếp trong phiên này đúng năm bước. Quyết định
`st_01_supersession_before_valid_to_approval_20261128` được append vào
`decisions/decision_log.jsonl` lúc **2026-11-28T12:03:55+00:00**. Đây là thời điểm
thực ghi nhận, không suy đoán thời điểm phát ngôn hoặc danh tính cá nhân.
Decision log tăng **37 → 38** mục; giữ nguyên **61.520 byte prefix** có sẵn.
[AMEND-2026-005](../../../amendments/AMEND-2026-005.yaml) ghi phạm vi chính thức,
phiên bản quy tắc `supersession_before_valid_to_v1` và hash mã/test đã đối chiếu.

1. Lọc `evidence_observed_at` và `accepted_into_kg_at` theo `known_at`.
2. Loại revision chưa đến `valid_from`, giữ lineage đã biết.
3. Giải supersession bắc cầu, chặn các nhánh hiệu lực cạnh tranh.
4. Áp dụng retract/tombstone sau khi giải supersession.
5. Lọc hết hạn: `valid_to is null OR valid_at < valid_to`.

**Bản đóng đã hết hạn vẫn supersede bản trước.** Hết hạn chỉ loại cạnh của bản
đóng, không làm bản cũ hồi sinh và không xóa lịch sử.

`valid_from = null`, Q4, Q14 và C6-SUPPORT-01 tiếp tục chờ quyết định C3 riêng.
Không phê duyệt enum `closure`, thay schema, chọn support đại diện hoặc producer
của `accepted_into_kg_at` trong ST-01. Không suy diễn ngày thiếu.

## Đối chiếu và hồi quy

| Bước | Mã/đặc tả/test đã đối chiếu |
|---|---|
| Known-time | `build_snapshot_edges_and_support` lọc evidence rồi acceptance; test strict clock và revision được accepted trong tương lai. `build_snapshot` là helper không có acceptance clock, không dùng làm chứng nhận publication. |
| Validity start | Snapshot builder loại future-effective trước supersession, giữ bản đã known/accepted trong lineage; test replacement/retraction chưa đến hiệu lực và hiệu chỉnh qua intermediate tương lai. |
| Supersession | `_validate_revision_graph`, `_resolve_superseded_versions` và `acceptance_temporal.snapshot_triples` kiểm lineage, giải bắc cầu và từ chối nhánh cạnh tranh. |
| Tombstone | Retraction xử lý sau supersession; test retraction có valid_to và restoration. |
| Validity end | `cutoff >= valid_to` được xử lý sau supersession/tombstone; test tại đúng biên, sau biên, late evidence và chuỗi nhiều bước. |

§4.17 của `docs/data_pipeline_spec.md` đã có thuật toán phù hợp; lượt này bổ sung
căn cứ duyệt, tách tombstone/expiration thành hai bước rõ ràng và ghi các quyết
định còn chờ. Mã và test có sẵn **không cần sửa**.

Trường hợp bắt buộc đã có hồi quy, nên không thêm test trùng:

- `tests/temporal/test_snapshot.py::test_closed_correction_supersedes_open_parent_after_valid_to`
  chạy cả hai builder, kiểm trước khi biết correction, khi còn hiệu lực, tại và
  sau valid_to; kiểm exclusion `SUPERSEDED_BY_REVISION` cho bản cũ và
  `EXPIRED_WORLD_VALIDITY` cho bản đóng.
- `test_late_closed_correction_preserves_past_replay_and_closes_later` giữ replay
  trước khi bằng chứng đóng được quan sát.
- `tests/kg_pipeline/test_acceptance_temporal.py::test_snapshot_triples_closed_correction_and_multistep_chain`
  kiểm tái dựng độc lập, bản đóng hết hạn và successor qua chuỗi nhiều bước.

**Finding ST-01 / HIGH:** khoảng trống phê duyệt ngữ nghĩa đã được xử lý ở phạm
vi quản trị/fixture. Nguy cơ đã xác nhận bằng cấu trúc thuật toán và regression:
nếu lọc valid_to trước, bản đóng có thể bị loại trước khi supersede bản mở.
Không khẳng định đây là lỗi còn tồn tại trong mã hiện hành. Không coi fixture
PASS là scientific gate PASS; chưa đóng phạm vi kiểm chứng production.

## Lệnh và kết quả

CWD: workspace hiện tại; HEAD `1232c4e734e4f898e3f56925986a28531060bb6a`,
`dirty_state=true`. Runtime: Ubuntu WSL, CPython 3.11.18 tại
`/home/ducan/.cache/s44-004-runtime-20261128/venv/bin/python`, dependencies theo
`requirements.lock.txt`. Không thay Application Control của Windows.

```sh
python -m pytest -q tests/temporal/test_snapshot.py tests/kg_pipeline/test_acceptance_temporal.py --basetemp=.pytest-tmp-st01-20261128
python -m ruff check .
git diff --check -- decisions/decision_log.jsonl docs/data_pipeline_spec.md docs/PROGRESS.md
```

- Temporal: **56 passed trong 2,83 giây**, không skip/fail.
- Ruff toàn repository: **All checks passed**.
- Diff-check tracked trong phạm vi: **PASS**; file mới kiểm whitespace riêng.
- Không chạy lại full suite; hai lỗi M2 manifest/X1 ledger và whitespace ngoài
  phạm vi đã ghi tại báo cáo S44-004 không được sửa hoặc coi là đã giải quyết.

Bằng chứng: [pytest](20261128T120355Z/pytest-temporal.log),
[ruff](20261128T120355Z/ruff.log), [diff-check](20261128T120355Z/diff-check.log),
[lineage và kiểm bảo toàn](20261128T120355Z/experiment_manifest.json).

## Tệp thay đổi và điểm dừng

- Append `decisions/decision_log.jsonl`; tạo `amendments/AMEND-2026-005.yaml`.
- Cập nhật `docs/data_pipeline_spec.md`, `docs/PROGRESS.md`; tạo báo cáo và log
  tại `docs/audit/ST-01/`.
- Giữ nguyên hash mã, test, `config/schema.yaml`, bản mapping C3, protocol,
  source lock và artifact S44-004 trong baseline. Không commit hoặc hoàn nguyên
  thay đổi có sẵn. Diff: `git diff -- decisions/decision_log.jsonl docs/data_pipeline_spec.md docs/PROGRESS.md`;
  amendment/báo cáo mới còn untracked.

Không acquisition, rebuild snapshot production, truy cập `data/locked_test/`
hoặc chuyển stage. Chưa kiểm Python 3.10. Hợp đồng
[claims → fact_versions](../m1_pi_proposals_20261127/C3_claims_fact_versions_mapping_DRAFT.md)
vẫn là đề xuất để trình riêng sau ST-01. **STOP.**
