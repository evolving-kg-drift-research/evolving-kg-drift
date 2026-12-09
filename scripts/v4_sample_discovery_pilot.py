"""Step 2 (v4 Relation Discovery Pilot): stratified 24-group DISCOVERY sampler & blind annotator package exporter.

Reads the locked Step 1 frame read-only, verifies SHA-256 and population parity between
story_groups.parquet and frame.parquet, draws exactly 4 story groups per stratum (2 sources x 3 windows = 24)
without replacement using a fixed seed and fixed stratum order, recovers exact representative texts from local
Stage 4.4 raw HTML / v3.1 body_variants, verifies raw & clean-text hashes, and writes an auditable package
under outputs/v4_relation_pilot/<run_id>/.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import sys
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import canonical_json, get_git_info, sha256_file, sha256_text  # noqa: E402
from kg_pipeline.tuoitre_parser_v2 import PARSER_VERSION as TUOITRE_PARSER_VERSION, parse_tuoitre  # noqa: E402
from scripts.v4_build_story_groups import extract_vnexpress_title  # noqa: E402

SAMPLER_VERSION = "v4_discovery_stratified_sampler_v1.0"
SAMPLER_ALGORITHM = (
    "stdlib random.Random(seed): per-stratum sorted(story_group_id) -> rng.sample(ids, n_h) "
    "in fixed STRATA_ORDER; then rng.shuffle(drawn) to assign neutral reading IDs P01..P24"
)
RUBRIC_VERSION = "v4_open_discovery_rubric_v1.1"
DEFAULT_SEED = 20261124
DEFAULT_N_PER_STRATUM = 4

LOCKED_FRAME_SHA256 = "8d5778a026bed78e363163173f83f7adc7daf5c1b9ad1dc7166bc39692dbac13"
LOCKED_STORY_GROUPS_SHA256 = "92db8900461eb8401591f0d791fa03f19cc3a56e97a4d0fcd84f20b11e5c0415"

STRATA_ORDER: tuple[tuple[str, str], ...] = (
    ("tuoitre_congnghe", "CW1"),
    ("tuoitre_congnghe", "CW2"),
    ("tuoitre_congnghe", "CW3"),
    ("vnexpress_sohoa", "CW1"),
    ("vnexpress_sohoa", "CW2"),
    ("vnexpress_sohoa", "CW3"),
)

WINDOW_LABELS: dict[str, str] = {
    "CW1": "2025-03..2025-08",
    "CW2": "2025-09..2026-02",
    "CW3": "2026-03..2026-08",
}

APPROVED_CQ_SCOPE: tuple[dict[str, str], ...] = (
    {
        "id": "CQ-01",
        "question": "Ai giữ chức CEO của tổ chức A tại T?",
        "required_data": "Chủ thể, tổ chức, tên vai trò, khoảng hiệu lực, đồng CEO hoặc tạm quyền nếu có bằng chứng.",
    },
    {
        "id": "CQ-02",
        "question": "Tại T đã xác lập được B sẽ thay A hay B đã chính thức nhận chức?",
        "required_data": "Phát ngôn hoặc sự kiện bổ nhiệm, ngày công bố, ngày hiệu lực và căn cứ xác nhận.",
    },
    {
        "id": "CQ-03",
        "question": "Ai phát triển sản phẩm X và ai phát hành bản X.2?",
        "required_data": "Hai vai trò thực hiện, đúng định danh sản phẩm hoặc bản phát hành, mốc sự kiện nếu được nêu.",
    },
    {
        "id": "CQ-04",
        "question": "Tại T, ai là CEO của tổ chức đã phát hành bản kế nhiệm của X?",
        "required_data": "Đường 3 bước qua bằng chứng kế nhiệm, phát hành và chức vụ. Từng cạnh và mapping phải hợp lệ ở cùng cutoff.",
    },
    {
        "id": "CQ-05",
        "question": "Tại T, thương vụ mua lại B đang đàm phán, đã ký, đã hoàn tất hay đã hủy?",
        "required_data": "Hai bên, đối tượng mua, khả năng định danh cùng thương vụ, giai đoạn và bằng chứng về mốc tương ứng.",
    },
    {
        "id": "CQ-06",
        "question": "Tại T, công nghệ X đã được tích hợp vào nền tảng Y hay mới được công bố kế hoạch?",
        "required_data": "Chiều thành phần -> nền tảng, trạng thái, phiên bản liên quan và bằng chứng đủ để phân biệt sử dụng, tương thích và tích hợp.",
    },
)


def validate_locked_population(
    frame_df: pd.DataFrame,
    story_df: pd.DataFrame,
    *,
    expected_nh: dict[str, dict[str, int]] | None = None,
) -> tuple[pd.DataFrame, dict[str, dict[str, int]]]:
    """Cross-check population (a) story_groups[eligible] vs (b) frame[eligible & is_representative] fail-closed."""
    req_sg_cols = {
        "story_group_id",
        "representative_doc_version_id",
        "representative_source_id",
        "representative_window_id",
        "split_partition",
        "eligible",
        "touches_x1_locked",
    }
    req_f_cols = {
        "story_group_id",
        "doc_version_id",
        "source_version_id",
        "source_id",
        "window_id",
        "published_month_vn",
        "raw_sha256",
        "clean_text_sha256",
        "evidence_observed_at",
        "observed_basis",
        "eligible",
        "is_representative",
        "split_partition",
        "is_x1_locked",
        "is_x1_dev",
        "is_x1_gold",
    }
    missing_sg = sorted(req_sg_cols - set(story_df.columns))
    missing_f = sorted(req_f_cols - set(frame_df.columns))
    if missing_sg:
        raise ValueError(f"story_groups.parquet missing required columns: {missing_sg}")
    if missing_f:
        raise ValueError(f"frame.parquet missing required columns: {missing_f}")

    # Hard X1 isolation checks across both tables
    sg_x1_leak = story_df[story_df["eligible"] & (story_df["touches_x1_locked"] | (story_df["split_partition"] != "V4_OPEN_CANDIDATE"))]
    if not sg_x1_leak.empty:
        raise ValueError(f"X1 or non-V4_OPEN_CANDIDATE group marked eligible in story_groups: {len(sg_x1_leak)}")

    f_x1_leak = frame_df[
        frame_df["eligible"]
        & (
            frame_df["is_x1_locked"]
            | frame_df["is_x1_dev"]
            | frame_df["is_x1_gold"]
            | (frame_df["split_partition"] != "V4_OPEN_CANDIDATE")
        )
    ]
    if not f_x1_leak.empty:
        raise ValueError(f"X1 or non-V4_OPEN_CANDIDATE row marked eligible in frame: {len(f_x1_leak)}")

    # Ensure no eligible story_group_id has ANY member touching X1
    elig_sg_ids = set(story_df.loc[story_df["eligible"], "story_group_id"].astype(str))
    member_x1_leak = frame_df[
        frame_df["story_group_id"].astype(str).isin(elig_sg_ids)
        & (frame_df["is_x1_locked"] | frame_df["is_x1_dev"] | frame_df["is_x1_gold"])
    ]
    if not member_x1_leak.empty:
        raise ValueError(f"Eligible story_group_id contains X1 member rows: {len(member_x1_leak)}")

    # Population (a): eligible groups in story_groups.parquet
    pop_a = (
        story_df[story_df["eligible"]][
            [
                "story_group_id",
                "representative_doc_version_id",
                "representative_source_id",
                "representative_window_id",
            ]
        ]
        .rename(
            columns={
                "representative_doc_version_id": "doc_version_id",
                "representative_source_id": "source_id",
                "representative_window_id": "window_id",
            }
        )
        .sort_values("story_group_id")
        .reset_index(drop=True)
    )
    if not pop_a["story_group_id"].is_unique:
        raise ValueError("Duplicate eligible story_group_id found in story_groups.parquet")

    # Population (b): eligible & representative rows in frame.parquet
    rep_rows = frame_df[frame_df["eligible"] & frame_df["is_representative"]].copy()
    if not rep_rows["story_group_id"].is_unique:
        raise ValueError("Multiple eligible representatives found for one story_group_id in frame.parquet")

    pop_b = (
        rep_rows[["story_group_id", "doc_version_id", "source_id", "window_id"]]
        .sort_values("story_group_id")
        .reset_index(drop=True)
    )
    if len(pop_a) != len(pop_b) or not pop_a.equals(pop_b):
        only_a = sorted(set(pop_a["story_group_id"]) - set(pop_b["story_group_id"]))[:5]
        only_b = sorted(set(pop_b["story_group_id"]) - set(pop_a["story_group_id"]))[:5]
        raise ValueError(
            f"Population mismatch between story_groups[eligible] ({len(pop_a)}) and "
            f"frame[eligible & is_representative] ({len(pop_b)}); only_a={only_a}, only_b={only_b}"
        )

    # Also check each eligible group has exactly 1 is_representative row in frame.parquet
    rep_counts = frame_df[frame_df["story_group_id"].astype(str).isin(elig_sg_ids)].groupby("story_group_id")["is_representative"].sum()
    bad_reps = rep_counts[rep_counts != 1]
    if not bad_reps.empty:
        raise ValueError(f"Eligible story groups without exactly 1 representative: {bad_reps.to_dict()}")

    # Count N_h across the 6 registered strata
    nh_matrix: dict[str, dict[str, int]] = {"tuoitre_congnghe": {}, "vnexpress_sohoa": {}}
    for src, wid in STRATA_ORDER:
        cnt = int(((pop_a["source_id"] == src) & (pop_a["window_id"] == wid)).sum())
        nh_matrix[src][wid] = cnt

    total_in_strata = sum(nh_matrix[src][wid] for src, wid in STRATA_ORDER)
    if total_in_strata != len(pop_a):
        raise ValueError(f"Eligible population has rows outside registered 6 strata: {len(pop_a) - total_in_strata}")

    if expected_nh is not None and nh_matrix != expected_nh:
        raise ValueError(f"N_h matrix mismatch: expected {expected_nh}, got {nh_matrix}")

    # Join full metadata from representative frame rows and group_size from story_groups
    enriched = rep_rows.merge(
        story_df[["story_group_id", "group_size", "is_cross_source_group", "merge_reason"]],
        on="story_group_id",
        how="inner",
        suffixes=("", "_sg"),
    ).sort_values("story_group_id").reset_index(drop=True)
    return enriched, nh_matrix


def select_discovery_sample(
    frame_df: pd.DataFrame,
    story_df: pd.DataFrame,
    *,
    seed: int = DEFAULT_SEED,
    n_per_stratum: int = DEFAULT_N_PER_STRATUM,
    expected_nh: dict[str, dict[str, int]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, int]]]:
    """Draw exactly n_per_stratum story groups per stratum deterministically without replacement."""
    if n_per_stratum <= 0:
        raise ValueError(f"n_per_stratum must be positive, got {n_per_stratum}")

    eligible_df, nh_matrix = validate_locked_population(frame_df, story_df, expected_nh=expected_nh)
    shortfalls = [
        f"{src}:{wid}={nh_matrix[src][wid]}<{n_per_stratum}"
        for src, wid in STRATA_ORDER
        if nh_matrix[src][wid] < n_per_stratum
    ]
    if shortfalls:
        raise ValueError(f"Stratum shortfall below n_h={n_per_stratum}: {', '.join(shortfalls)}")

    by_sg = eligible_df.set_index("story_group_id")
    rng = random.Random(seed)
    drawn: list[dict[str, Any]] = []

    for stratum_index, (src, wid) in enumerate(STRATA_ORDER, start=1):
        stratum_ids = sorted(
            eligible_df.loc[
                (eligible_df["source_id"] == src) & (eligible_df["window_id"] == wid),
                "story_group_id",
            ]
            .astype(str)
            .tolist()
        )
        n_cap = len(stratum_ids)
        chosen_ids = rng.sample(stratum_ids, n_per_stratum)
        for draw_rank, sg_id in enumerate(chosen_ids, start=1):
            row = by_sg.loc[sg_id]
            drawn.append(
                {
                    "stratum_index": stratum_index,
                    "stratum_draw_rank": draw_rank,
                    "sample_arm": "DISCOVERY",
                    "story_group_id": str(sg_id),
                    "doc_version_id": str(row["doc_version_id"]),
                    "source_version_id": str(row["source_version_id"]),
                    "source_id": str(row["source_id"]),
                    "window_id": str(row["window_id"]),
                    "published_month_vn": str(row["published_month_vn"]),
                    "evidence_observed_at": str(row["evidence_observed_at"]),
                    "observed_basis": str(row["observed_basis"]),
                    "raw_sha256": str(row["raw_sha256"]),
                    "clean_text_sha256": str(row["clean_text_sha256"]),
                    "group_size": int(row["group_size"]),
                    "is_cross_source_group": bool(row["is_cross_source_group"]),
                    "merge_reason": str(row["merge_reason"]),
                    "N_h": n_cap,
                    "n_h": n_per_stratum,
                    "pi_i": n_per_stratum / float(n_cap),
                    "pi_i_exact": f"{n_per_stratum}/{n_cap}",
                    "w_i": n_cap / float(n_per_stratum),
                    "w_i_exact": f"{n_cap}/{n_per_stratum}",
                }
            )

    # Deterministically permute reading order with the same RNG so neutral IDs P01..P24 do not leak source/window order
    rng.shuffle(drawn)
    for idx, rec in enumerate(drawn, start=1):
        rec["reading_id"] = f"P{idx:02d}"
        rec["article_relpath"] = f"annotator_package/articles/P{idx:02d}.txt"
    return drawn, nh_matrix


def recover_representative_text(
    rec: dict[str, Any],
    *,
    root: Path,
    raw_rel_by_sha: dict[str, str],
    body_abs_by_sv: dict[str, str | None],
) -> dict[str, Any]:
    """Recover exact representative article text from local Stage 4.4 raw HTML / v3.1 body_variants and verify hashes."""
    raw_sha = str(rec["raw_sha256"])
    clean_sha = str(rec["clean_text_sha256"])
    src = str(rec["source_id"])
    sv_id = str(rec["source_version_id"])

    rel = raw_rel_by_sha.get(raw_sha)
    if not rel:
        raise FileNotFoundError(f"raw_sha256 {raw_sha} not found in raw_inventory.parquet for {sv_id}")
    raw_path = root / rel
    if not raw_path.is_file():
        raise FileNotFoundError(f"Raw HTML missing on disk: {raw_path}")

    raw_bytes = raw_path.read_bytes()
    actual_raw_sha = hashlib.sha256(raw_bytes).hexdigest()
    if actual_raw_sha != raw_sha:
        raise ValueError(f"raw_sha256 mismatch for {sv_id}: expected {raw_sha}, got {actual_raw_sha}")

    if src == "tuoitre_congnghe":
        html_str = raw_bytes.decode("utf-8", errors="strict")
        parsed = parse_tuoitre(html_str)
        clean_text = parsed["text"]
        actual_clean_sha = sha256_text(clean_text)
        if actual_clean_sha != clean_sha:
            raise ValueError(f"Tuoi Tre clean_text_sha256 mismatch for {sv_id}: expected {clean_sha}, got {actual_clean_sha}")
        delivered_text = clean_text
        includes_prepended_title = False
        body_char_offset = 0
        recovery_method = f"{TUOITRE_PARSER_VERSION} (raw HTML -> title + sapo + body)"
    elif src == "vnexpress_sohoa":
        body_abs = body_abs_by_sv.get(sv_id)
        if not body_abs or not Path(body_abs).is_file():
            raise FileNotFoundError(f"VnExpress body_variant missing on disk for {sv_id}: {body_abs}")
        body_text = Path(body_abs).read_text(encoding="utf-8")
        actual_clean_sha = sha256_text(body_text)
        if actual_clean_sha != clean_sha:
            raise ValueError(f"VnExpress clean_text_sha256 mismatch for {sv_id}: expected {clean_sha}, got {actual_clean_sha}")
        html_str = raw_bytes.decode("utf-8", errors="replace")
        title = extract_vnexpress_title(html_str).strip()
        if title and not body_text.startswith(title):
            prefix = f"{title}\n\n"
            delivered_text = prefix + body_text
            includes_prepended_title = True
            body_char_offset = len(prefix)
            recovery_method = "v3.1 body_variant + extract_vnexpress_title(raw HTML) prepended"
        else:
            delivered_text = body_text
            includes_prepended_title = False
            body_char_offset = 0
            recovery_method = "v3.1 body_variant"
    else:
        raise ValueError(f"Unsupported source_id for text recovery: {src}")

    if not delivered_text.strip() or len(delivered_text.strip()) < 200:
        raise ValueError(f"Recovered delivered text unexpectedly short ({len(delivered_text)} chars) for {sv_id}")

    return {
        "delivered_text": delivered_text,
        "delivered_text_sha256": sha256_text(delivered_text),
        "delivered_includes_prepended_title": includes_prepended_title,
        "clean_body_char_offset_in_delivered": body_char_offset,
        "char_count": len(delivered_text),
        "recovery_method": recovery_method,
    }


def _render_annotator_guide(run_id: str) -> str:
    cq_rows = "\n".join(
        f"| `{cq['id']}` | {cq['question']} | {cq['required_data']} |" for cq in APPROVED_CQ_SCOPE
    )
    return f"""# Hướng Dẫn Gán Mệnh Đề Mở — Pilot Khám Phá Quan Hệ v4 (`DISCOVERY`, 24 bài)

- **Phiên bản rubric:** `{RUBRIC_VERSION}` · **Mã lượt gói bài:** `{run_id}`
- **Bộ văn bản:** `articles/P01.txt` .. `articles/P24.txt` (mã đọc trung tính; đọc toàn bài theo đúng tệp `.txt` đã băm).
- **Quy tắc gán mù bắt buộc:** Hai người gán đọc độc lập toàn bộ 24 bài và nộp hai tệp riêng (`annotator_a.jsonl` và `annotator_b.jsonl`) trước khi đối chiếu hay phân xử. Không dùng nhãn X1, đầu ra mô hình LLM hoặc dự đoán có sẵn.

---

## 1. Phạm vi 6 nhóm câu hỏi năng lực thiết yếu (`CQ-01..CQ-06`) & `OTHER_RELEVANT`

Một mệnh đề thuộc phạm vi khi có liên hệ với ít nhất một nhóm câu hỏi dưới đây và có đoạn văn hỗ trợ trực tiếp trong bài:

| ID | Câu hỏi năng lực thiết yếu | Dữ liệu cần để trả lời |
|---|---|---|
{cq_rows}
| `OTHER_RELEVANT` | Mệnh đề thuộc miền AI / công nghệ số và hữu ích cho câu hỏi bổ sung ngoài `CQ-01..CQ-06` | **Bắt buộc** điền trường `other_relevant_reason` nêu rõ lý do; nhóm này sẽ được báo cáo tách riêng khi phân tích độ phủ. |

---

## 2. Cấu trúc phiếu nộp (`JSONL` — mỗi dòng là 1 đối tượng JSON cho 1 bài)

Mỗi bài trong 24 bài phải có đúng **1 bản ghi hoàn tất** nộp ở dạng JSONL (tham khảo khung sẵn trong `labels_template.jsonl`):

- `reading_id`: `"P01"` .. `"P24"`
- `delivered_text_sha256`: khớp chính xác mã băm trong `annotation_manifest_blind.csv`
- `annotator_id`: mã người gán (`"A"` hoặc `"B"`)
- `rubric_version`: `"{RUBRIC_VERSION}"`
- `article_status`: một trong `"CLAIMS_FOUND"`, `"NO_ELIGIBLE_CLAIM"`, `"NEEDS_REVIEW"`
- `article_note`: ghi chú tùy chọn (bắt buộc nêu lý do nếu `NO_ELIGIBLE_CLAIM` hoặc `NEEDS_REVIEW`)
- `claims`: danh sách mệnh đề (`[]` nếu `NO_ELIGIBLE_CLAIM`); mỗi phần tử gồm:
  - `claim_index`: số thứ tự `1, 2, ...` trong bài
  - `question_group`: `"CQ-01"`..`"CQ-06"` hoặc `"OTHER_RELEVANT"`
  - `other_relevant_reason`: chuỗi giải thích nếu `question_group == "OTHER_RELEVANT"`, ngược lại `null`
  - `predicate_text`: cụm vị từ bằng chính từ ngữ của bài (không ép vào bộ nhãn cố định)
  - `event_stage`: giai đoạn sự kiện nếu có (vd. `"ANNOUNCED"`, `"NEGOTIATING"`, `"SIGNED"`, `"EFFECTIVE"`, `"COMPLETED"`, `"CANCELLED"`, `"DEPRECATED"`, `"ENDED"`, `"ONGOING"`, `"UNKNOWN"`)
  - `assertion_status`: `"ASSERTED"`, `"SPECULATIVE"`, `"NEGATED"`, hoặc `"UNRESOLVED"`
  - `speaker_text`: người/tổ chức phát ngôn nếu bài quy nguồn phát biểu, ngược lại `null`
  - `participants`: danh sách `{{ "role": "...", "mention_text": "...", "identification_status": "NAMED" | "UNNAMED" | "COREF_UNCLEAR" }}` (dùng vai trò cụ thể như `buyer`, `target`, `developer`, `publisher`, `person`, `organization`, `component`, `platform`...)
  - `evidence_spans`: danh sách đoạn chứng cứ `{{ "start": int, "end": int, "text": "...", "supports": ["predicate", ...] }}` với offset nửa mở `[start, end)` tính theo **ký tự Unicode trên đúng tệp `articles/Pxx.txt`** sao cho `article_text[start:end] == text`
  - `announced_at_text`: nguyên văn cụm chỉ mốc công bố trong bài (vd. `"Ngày 10/4"`), hoặc `null` nếu bài không nêu mốc công bố — tách riêng khỏi mốc bắt đầu hiệu lực
  - `valid_from_text`: nguyên văn cụm chỉ mốc bắt đầu hiệu lực mà bài nêu, **kể cả khi mốc đó còn dự kiến** (vd. `"từ tháng 6"`), hoặc `null` nếu không nêu
  - `valid_to_text`: nguyên văn cụm chỉ mốc kết thúc hiệu lực trong bài hoặc `null`
  - `time_precision`: độ chính xác của mốc hiệu lực (`"EXACT_DATE"`, `"MONTH"`, `"QUARTER"`, `"YEAR"`, `"RELATIVE"`, `"CONDITIONAL"`, hoặc `"UNKNOWN"`)
  - `time_basis_spans`: danh sách span hỗ trợ các mốc thời gian đã ghi (`announced_at_text`, `valid_from_text`, `valid_to_text`; có thể rỗng nếu bài không nêu mốc)

### Ví dụ minh họa 1 — Sự kiện đã ký, chưa rõ mốc hiệu lực (giả lập, không thuộc kho dữ liệu)
Văn bản: `Atlas ký thỏa thuận mua Mira.` (29 ký tự Unicode)
```json
{{
  "question_group": "CQ-05",
  "other_relevant_reason": null,
  "predicate_text": "ký thỏa thuận mua",
  "event_stage": "SIGNED",
  "assertion_status": "ASSERTED",
  "speaker_text": null,
  "participants": [
    {{"role": "buyer", "mention_text": "Atlas", "identification_status": "NAMED"}},
    {{"role": "target", "mention_text": "Mira", "identification_status": "NAMED"}}
  ],
  "evidence_spans": [
    {{"start": 0, "end": 29, "text": "Atlas ký thỏa thuận mua Mira.", "supports": ["predicate", "buyer", "target"]}}
  ],
  "announced_at_text": null,
  "valid_from_text": null,
  "valid_to_text": null,
  "time_precision": "UNKNOWN",
  "time_basis_spans": []
}}
```

### Ví dụ minh họa 2 — Công bố bổ nhiệm / kế nhiệm có hiệu lực dự kiến (giả lập, không thuộc kho dữ liệu)
Văn bản: `Ngày 10/4, công ty thông báo bà B dự kiến thay ông A từ tháng 6.` (64 ký tự Unicode)

> **Lưu ý quan trọng về `assertion_status`:** Câu trên **xác nhận công ty đã thông báo**, còn **việc bà B nhận chức vẫn là dự kiến**. Cách gán `assertion_status` phụ thuộc vào **mệnh đề đang gán**. Khi mệnh đề đang gán là **“B dự kiến thay A”** (`CQ-02`), ghi như sau (tách `announced_at_text` khỏi `valid_from_text`, không tự đổi `"từ tháng 6"` thành `"01/06"`):

```json
{{
  "question_group": "CQ-02",
  "other_relevant_reason": null,
  "predicate_text": "dự kiến thay",
  "event_stage": "ANNOUNCED",
  "assertion_status": "SPECULATIVE",
  "speaker_text": "công ty",
  "participants": [
    {{"role": "incoming_person", "mention_text": "bà B", "identification_status": "NAMED"}},
    {{"role": "outgoing_person", "mention_text": "ông A", "identification_status": "NAMED"}},
    {{"role": "organization", "mention_text": "công ty", "identification_status": "COREF_UNCLEAR"}}
  ],
  "evidence_spans": [
    {{"start": 0, "end": 64, "text": "Ngày 10/4, công ty thông báo bà B dự kiến thay ông A từ tháng 6.", "supports": ["predicate", "incoming_person", "outgoing_person", "organization"]}}
  ],
  "announced_at_text": "Ngày 10/4",
  "valid_from_text": "từ tháng 6",
  "valid_to_text": null,
  "time_precision": "MONTH",
  "time_basis_spans": [
    {{"start": 0, "end": 9, "text": "Ngày 10/4", "supports": ["announced_at_text"]}},
    {{"start": 53, "end": 63, "text": "từ tháng 6", "supports": ["valid_from_text"]}}
  ]
}}
```

---

## 3. Lưu ý giữ nguyên độ trung thực dữ liệu
- **Không bỏ bài ít mệnh đề hoặc thiếu mốc thời gian:** nếu bài không có mệnh đề thuộc phạm vi, ghi `article_status = "NO_ELIGIBLE_CLAIM"` và `claims = []`.
- **Tách mốc công bố với mốc hiệu lực dự kiến:** ghi nguyên văn mốc công bố vào `announced_at_text` (nếu có) và mốc bắt đầu hiệu lực vào `valid_from_text` kể cả khi còn dự kiến (`"tháng 5"`, `"dự kiến cuối năm"`, `"từ tháng 6"`), không tự suy diễn ngày cụ thể.
- **Nhiều đoạn chứng cứ:** nếu chủ thể nằm ở câu đầu và hành động nằm ở câu sau, lưu cả hai span trong `evidence_spans` kèm trường `supports` tương ứng.
"""


def _find_existing_matching_run(
    pilot_root: Path,
    *,
    frame_sha: str,
    sg_sha: str,
    seed: int,
    n_per_stratum: int,
) -> Path | None:
    if not pilot_root.is_dir():
        return None
    for child in sorted(pilot_root.iterdir()):
        manifest_path = child / "sample_manifest.json"
        if not child.is_dir() or not manifest_path.is_file():
            continue
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if (
            data.get("package_status") in {"READY_FOR_ANNOTATION_APPROVAL", "APPROVED_FOR_INDEPENDENT_ANNOTATION"}
            and data.get("sampler_version") == SAMPLER_VERSION
            and data.get("seed") == seed
            and data.get("n_per_stratum") == n_per_stratum
            and data.get("inputs", {}).get("frame_parquet_sha256") == frame_sha
            and data.get("inputs", {}).get("story_groups_parquet_sha256") == sg_sha
        ):
            return child
    return None


def compute_reproducible_content_hash(samples: list[dict[str, Any]], nh_matrix: dict[str, dict[str, int]]) -> str:
    """Hash ONLY the deterministic sample list, strata matrix, and delivered text hashes (excludes timestamps/paths)."""
    payload = {
        "sampler_version": SAMPLER_VERSION,
        "strata_order": [list(pair) for pair in STRATA_ORDER],
        "nh_matrix": nh_matrix,
        "samples": [
            {
                "reading_id": s["reading_id"],
                "stratum_index": s["stratum_index"],
                "stratum_draw_rank": s["stratum_draw_rank"],
                "sample_arm": s["sample_arm"],
                "story_group_id": s["story_group_id"],
                "doc_version_id": s["doc_version_id"],
                "source_id": s["source_id"],
                "window_id": s["window_id"],
                "evidence_observed_at": s["evidence_observed_at"],
                "observed_basis": s["observed_basis"],
                "raw_sha256": s["raw_sha256"],
                "clean_text_sha256": s["clean_text_sha256"],
                "delivered_text_sha256": s.get("delivered_text_sha256"),
                "N_h": s["N_h"],
                "n_h": s["n_h"],
                "pi_i_exact": s["pi_i_exact"],
                "w_i_exact": s["w_i_exact"],
            }
            for s in samples
        ],
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def run_step2_sampling(
    *,
    root: Path = ROOT,
    frame_dir: Path | None = None,
    out_dir: Path | None = None,
    seed: int = DEFAULT_SEED,
    n_per_stratum: int = DEFAULT_N_PER_STRATUM,
    expected_frame_sha256: str | None = LOCKED_FRAME_SHA256,
    expected_story_groups_sha256: str | None = LOCKED_STORY_GROUPS_SHA256,
    expected_nh: dict[str, dict[str, int]] | None = None,
    allow_duplicate_run: bool = False,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Verify locked Step 1 frame, draw 24 DISCOVERY story groups once, recover texts, and emit manifests."""
    fdir = frame_dir or (root / "outputs/v4_step1_frame_reviewed")
    frame_path = fdir / "frame.parquet"
    sg_path = fdir / "story_groups.parquet"
    report_path = fdir / "frame_report.json"

    for req in (frame_path, sg_path, report_path):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required Step 1 artifact: {req}")

    actual_frame_sha = sha256_file(frame_path)
    actual_sg_sha = sha256_file(sg_path)
    actual_report_sha = sha256_file(report_path)

    if expected_frame_sha256 and actual_frame_sha != expected_frame_sha256:
        raise ValueError(f"frame.parquet SHA-256 mismatch: expected {expected_frame_sha256}, got {actual_frame_sha}")
    if expected_story_groups_sha256 and actual_sg_sha != expected_story_groups_sha256:
        raise ValueError(f"story_groups.parquet SHA-256 mismatch: expected {expected_story_groups_sha256}, got {actual_sg_sha}")

    step1_report = json.loads(report_path.read_text(encoding="utf-8"))
    if step1_report.get("gate_status") != "READY_FOR_LOCK_APPROVAL":
        raise ValueError(f"Step 1 gate_status is not READY_FOR_LOCK_APPROVAL: {step1_report.get('gate_status')}")
    sr = step1_report.get("suspect_review_summary", {})
    if int(sr.get("unreviewed_suspect_pairs", -1)) != 0:
        raise ValueError(f"Unreviewed suspect pairs remain: {sr.get('unreviewed_suspect_pairs')}")
    if sr.get("conflict_cases"):
        raise ValueError(f"Step 1 conflict_cases non-empty: {sr.get('conflict_cases')}")
    if int(step1_report.get("grouping_summary", {}).get("direct_x1_overlap_in_eligible_v4", -1)) != 0:
        raise ValueError("Non-zero direct_x1_overlap_in_eligible_v4 in Step 1 report")
    if step1_report.get("output_hashes", {}).get("frame.parquet") != actual_frame_sha:
        raise ValueError("frame.parquet SHA-256 does not match Step 1 frame_report.json")
    if step1_report.get("output_hashes", {}).get("story_groups.parquet") != actual_sg_sha:
        raise ValueError("story_groups.parquet SHA-256 does not match Step 1 frame_report.json")

    pilot_root = root / "outputs/v4_relation_pilot"
    if out_dir is None and not allow_duplicate_run:
        existing = _find_existing_matching_run(
            pilot_root,
            frame_sha=actual_frame_sha,
            sg_sha=actual_sg_sha,
            seed=seed,
            n_per_stratum=n_per_stratum,
        )
        if existing is not None:
            existing_manifest = json.loads((existing / "sample_manifest.json").read_text(encoding="utf-8"))
            existing_manifest["reused_existing_run"] = True
            existing_manifest["run_dir"] = str(existing)
            return existing_manifest

    frame_df = pq.read_table(frame_path).to_pandas()
    story_df = pq.read_table(sg_path).to_pandas()

    samples, nh_matrix = select_discovery_sample(
        frame_df,
        story_df,
        seed=seed,
        n_per_stratum=n_per_stratum,
        expected_nh=expected_nh,
    )

    # Load local provenance tables for exact text recovery
    bi_path = root / "outputs/v4_dev_inventory/blob_inventory.parquet"
    ri_path = root / "data/evolving_kg_downstream_v3_1/tables/raw_inventory.parquet"
    bv_path = root / "data/evolving_kg_downstream_v3_1/tables/body_variants.parquet"
    brief_path = root / "docs/superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md"
    for req in (bi_path, ri_path, bv_path):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required local recovery table: {req}")

    bi = pq.read_table(bi_path).to_pandas()
    ri = pq.read_table(ri_path).to_pandas()
    bv = pq.read_table(bv_path).to_pandas()

    raw_rel_by_sha = dict(zip(ri["raw_blob_sha256"].astype(str), ri["relative_path"].astype(str)))
    bv_rel_by_id = dict(zip(bv["body_variant_id"].astype(str), bv["body_blob_relative_path"].astype(str)))
    body_abs_by_sv: dict[str, str | None] = {}
    for row in bi.itertuples(index=False):
        sv_id = str(row.source_version_id)
        bv_id = row.v31_body_variant_id if isinstance(row.v31_body_variant_id, str) else None
        if bv_id and bv_id in bv_rel_by_id:
            body_abs_by_sv[sv_id] = str(root / "data/evolving_kg_downstream_v3_1" / bv_rel_by_id[bv_id])
        else:
            body_abs_by_sv[sv_id] = None

    # Create output directory
    now_utc = datetime.now(timezone.utc)
    stamp = now_utc.strftime("%Y%m%dT%H%M%SZ")
    run_id = out_dir.name if out_dir is not None else f"{stamp}_seed{seed}_{actual_frame_sha[:8]}"
    run_path = out_dir if out_dir is not None else (pilot_root / run_id)
    if run_path.exists() and not overwrite:
        raise FileExistsError(f"Output directory already exists: {run_path}")

    articles_dir = run_path / "annotator_package" / "articles"
    articles_dir.mkdir(parents=True, exist_ok=True)

    recovery_errors: list[dict[str, str]] = []
    delivered_texts_by_reading_id: dict[str, str] = {}

    for rec in samples:
        try:
            recovered = recover_representative_text(
                rec,
                root=root,
                raw_rel_by_sha=raw_rel_by_sha,
                body_abs_by_sv=body_abs_by_sv,
            )
            rec["delivered_text_sha256"] = recovered["delivered_text_sha256"]
            rec["delivered_includes_prepended_title"] = recovered["delivered_includes_prepended_title"]
            rec["clean_body_char_offset_in_delivered"] = recovered["clean_body_char_offset_in_delivered"]
            rec["char_count"] = recovered["char_count"]
            rec["recovery_method"] = recovered["recovery_method"]
            rec["recovery_status"] = "VERIFIED"
            delivered_texts_by_reading_id[rec["reading_id"]] = recovered["delivered_text"]
        except Exception as exc:
            rec["delivered_text_sha256"] = None
            rec["delivered_includes_prepended_title"] = None
            rec["clean_body_char_offset_in_delivered"] = None
            rec["char_count"] = 0
            rec["recovery_method"] = None
            rec["recovery_status"] = "RECOVERY_FAILED"
            rec["recovery_error"] = str(exc)
            recovery_errors.append(
                {
                    "reading_id": rec["reading_id"],
                    "story_group_id": rec["story_group_id"],
                    "doc_version_id": rec["doc_version_id"],
                    "error": str(exc),
                }
            )

    package_status = "INCOMPLETE_RECOVERY_ERROR" if recovery_errors else "READY_FOR_ANNOTATION_APPROVAL"

    # Write recovered articles & reopen every file to verify exact UTF-8 Vietnamese readability & hash
    if not recovery_errors:
        for rec in samples:
            art_path = run_path / rec["article_relpath"]
            art_path.write_bytes(delivered_texts_by_reading_id[rec["reading_id"]].encode("utf-8"))
            reopened = art_path.read_text(encoding="utf-8", errors="strict")
            if sha256_text(reopened) != rec["delivered_text_sha256"]:
                raise RuntimeError(f"Re-read UTF-8 hash mismatch on {art_path}")
            if "\ufffd" in reopened:
                raise RuntimeError(f"Unicode replacement character found in {art_path}")

        # Write blind annotator guide, blind manifest CSV, and JSONL template
        (run_path / "annotator_package" / "ANNOTATOR_GUIDE.md").write_text(
            _render_annotator_guide(run_id),
            encoding="utf-8",
        )
        with (run_path / "annotator_package" / "annotation_manifest_blind.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["reading_id", "article_file", "char_count", "delivered_text_sha256"],
                lineterminator="\n",
            )
            writer.writeheader()
            for rec in samples:
                writer.writerow(
                    {
                        "reading_id": rec["reading_id"],
                        "article_file": f"articles/{rec['reading_id']}.txt",
                        "char_count": rec["char_count"],
                        "delivered_text_sha256": rec["delivered_text_sha256"],
                    }
                )

        with (run_path / "annotator_package" / "labels_template.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
            for rec in samples:
                tpl = {
                    "reading_id": rec["reading_id"],
                    "delivered_text_sha256": rec["delivered_text_sha256"],
                    "annotator_id": "",
                    "rubric_version": RUBRIC_VERSION,
                    "article_status": "",
                    "article_note": "",
                    "claims": [],
                }
                handle.write(json.dumps(tpl, ensure_ascii=False) + "\n")

    # Write mapping CSV (keeps reading_id <-> source provenance)
    mapping_cols = [
        "reading_id",
        "stratum_index",
        "stratum_draw_rank",
        "sample_arm",
        "story_group_id",
        "doc_version_id",
        "source_version_id",
        "source_id",
        "window_id",
        "published_month_vn",
        "evidence_observed_at",
        "observed_basis",
        "raw_sha256",
        "clean_text_sha256",
        "delivered_text_sha256",
        "delivered_includes_prepended_title",
        "clean_body_char_offset_in_delivered",
        "char_count",
        "N_h",
        "n_h",
        "pi_i",
        "w_i",
        "article_relpath",
        "recovery_status",
    ]
    with (run_path / "reading_id_mapping.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=mapping_cols, lineterminator="\n")
        writer.writeheader()
        for rec in samples:
            writer.writerow({k: rec.get(k) for k in mapping_cols})

    git_commit, git_dirty = get_git_info(root)
    sampler_script_path = Path(__file__).resolve()
    inputs_info: dict[str, Any] = {
        "frame_dir": str(fdir),
        "frame_parquet_sha256": actual_frame_sha,
        "story_groups_parquet_sha256": actual_sg_sha,
        "frame_report_json_sha256": actual_report_sha,
        "blob_inventory_parquet_sha256": sha256_file(bi_path),
        "raw_inventory_parquet_sha256": sha256_file(ri_path),
        "body_variants_parquet_sha256": sha256_file(bv_path),
        "sampler_script_sha256": sha256_file(sampler_script_path),
    }
    if brief_path.is_file():
        inputs_info["pilot_brief_sha256"] = sha256_file(brief_path)
    if step1_report.get("input_hashes", {}).get("review_decisions_csv"):
        inputs_info["step1_review_decisions_csv_sha256"] = step1_report["input_hashes"]["review_decisions_csv"]

    strata_summary = []
    for src, wid in STRATA_ORDER:
        n_cap = nh_matrix[src][wid]
        strata_summary.append(
            {
                "source_id": src,
                "window_id": wid,
                "window_months": WINDOW_LABELS[wid],
                "N_h": n_cap,
                "n_h": n_per_stratum,
                "pi_h": n_per_stratum / float(n_cap),
                "pi_h_exact": f"{n_per_stratum}/{n_cap}",
                "w_h": n_cap / float(n_per_stratum),
                "w_h_exact": f"{n_cap}/{n_per_stratum}",
            }
        )

    content_sha = compute_reproducible_content_hash(samples, nh_matrix)

    # Compute artifact hashes of everything generated so far (before manifest files)
    artifact_hashes = {
        p.relative_to(run_path).as_posix(): sha256_file(p)
        for p in sorted(run_path.rglob("*"))
        if p.is_file()
    }

    sample_manifest: dict[str, Any] = {
        "run_id": run_id,
        "created_at_utc": now_utc.isoformat(),
        "package_status": package_status,
        "scientific_certification": False,
        "decision_lock_id": "v4_step1_frame_and_step2_cq_lock_20261124",
        "sample_arm": "DISCOVERY",
        "sampler_version": SAMPLER_VERSION,
        "sampler_algorithm": SAMPLER_ALGORITHM,
        "rubric_version": RUBRIC_VERSION,
        "tuoitre_parser_version": TUOITRE_PARSER_VERSION,
        "seed": seed,
        "n_per_stratum": n_per_stratum,
        "total_samples": len(samples),
        "strata_order": [list(pair) for pair in STRATA_ORDER],
        "windows": WINDOW_LABELS,
        "cq_scope": {
            "essential_cqs": list(APPROVED_CQ_SCOPE),
            "other_relevant": {
                "enabled": True,
                "reason_required": True,
                "reporting_policy": "REPORT_SEPARATELY_IN_COVERAGE_ANALYSIS",
            },
        },
        "strata_summary": strata_summary,
        "nh_matrix": nh_matrix,
        "sampling_content_sha256": content_sha,
        "recovery_errors": recovery_errors,
        "samples": samples,
        "inputs": inputs_info,
        "git": {"commit": git_commit, "dirty_state": git_dirty},
        "environment": {
            "python": platform.python_version(),
            "os": platform.platform(),
            "pandas": pd.__version__,
            "pyarrow": pa.__version__,
        },
        "artifact_hashes": artifact_hashes,
    }

    sm_path = run_path / "sample_manifest.json"
    sm_bytes = canonical_json(sample_manifest).encode("utf-8")
    sm_path.write_bytes(sm_bytes)
    artifact_hashes["sample_manifest.json"] = hashlib.sha256(sm_bytes).hexdigest()

    # Write verification_report.md
    vr_lines = _render_verification_report_md(sample_manifest)
    vr_path = run_path / "verification_report.md"
    vr_path.write_text("\n".join(vr_lines) + "\n", encoding="utf-8")
    artifact_hashes["verification_report.md"] = sha256_file(vr_path)

    # Write experiment_manifest_v1-aligned run_manifest.json
    run_manifest: dict[str, Any] = {
        "schema_version": "experiment_manifest_v1",
        "experiment_id": f"v4_relation_pilot_step2_{run_id}",
        "protocol_version": "v1-draft+v4-dev-pilot",
        "stage": "v4_step2_discovery_sampling",
        "created_at_utc": now_utc.isoformat(),
        "package_status": package_status,
        "git": {"commit": git_commit, "dirty_state": git_dirty},
        "inputs": {
            "data_hash": actual_frame_sha,
            "snapshot_hash": actual_sg_sha,
            "query_hash": sha256_text(canonical_json(list(APPROVED_CQ_SCOPE))),
            "entity_map_hash": "NOT_APPLICABLE_STEP2_SAMPLING",
            "relation_map_hash": "OPEN_DISCOVERY_UNCONSTRAINED",
            "config_hash": inputs_info["sampler_script_sha256"],
            **inputs_info,
        },
        "seed": seed,
        "environment": sample_manifest["environment"],
        "hardware": {"cpu": platform.processor() or "unknown", "ram": f"cpu_count={os.cpu_count()}"},
        "artifacts": {
            "sampling_content_sha256": content_sha,
            "hashes": dict(sorted(artifact_hashes.items())),
        },
        "access": {
            "state": "dev",
            "timestamp": now_utc.isoformat(),
            "actor_or_runner": "scripts/v4_sample_discovery_pilot.py",
        },
    }
    rm_path = run_path / "run_manifest.json"
    rm_path.write_bytes(canonical_json(run_manifest).encode("utf-8"))

    if recovery_errors:
        raise RuntimeError(
            f"Incomplete Step 2 recovery ({len(recovery_errors)} failed articles); manifest saved at {sm_path}"
        )

    sample_manifest["run_dir"] = str(run_path)
    sample_manifest["reused_existing_run"] = False
    return sample_manifest


def _render_verification_report_md(manifest: dict[str, Any]) -> list[str]:
    lines = [
        f"# Báo cáo Nghiệm thu Bước 2 (v4 DISCOVERY) — `{manifest['run_id']}`",
        "",
        f"- **Trạng thái gói:** **`{manifest['package_status']}`** (`scientific_certification = False`)",
        f"- **Sampler:** `{manifest['sampler_version']}` · **Seed:** `{manifest['seed']}` · **Arm:** `{manifest['sample_arm']}`",
        f"- **Nội dung tái lập (`sampling_content_sha256`):** `{manifest['sampling_content_sha256']}`",
        f"- **Khung đã khóa:** `frame.parquet` (`{manifest['inputs']['frame_parquet_sha256']}`), `story_groups.parquet` (`{manifest['inputs']['story_groups_parquet_sha256']}`)",
        "",
        "## 1. Ma trận 6 tầng (`N_h`, `n_h`, `pi_h`, `w_h`)",
        "",
        "| Nguồn | Cửa sổ | Khoảng tháng | `N_h` | `n_h` | `pi_h` | `w_h` |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for row in manifest["strata_summary"]:
        lines.append(
            f"| `{row['source_id']}` | `{row['window_id']}` | `{row['window_months']}` | "
            f"{row['N_h']} | {row['n_h']} | `{row['pi_h_exact']}` ({row['pi_h']:.6f}) | `{row['w_h_exact']}` ({row['w_h']:.2f}) |"
        )
    lines.extend(
        [
            "",
            "## 2. Danh sách 24 mẫu trung tính (`P01..P24`)",
            "",
            "| Mã đọc | `story_group_id` | `doc_version_id` | Nguồn | Cửa sổ | Ký tự | `clean_text_sha256` (12) | `delivered_text_sha256` (12) |",
            "|---|---|---|---|---|---:|---|---|",
        ]
    )
    for s in manifest["samples"]:
        dsha = (s.get("delivered_text_sha256") or "NONE")[:12]
        lines.append(
            f"| `{s['reading_id']}` | `{s['story_group_id']}` | `{s['doc_version_id']}` | "
            f"`{s['source_id']}` | `{s['window_id']}` | {s['char_count']} | "
            f"`{s['clean_text_sha256'][:12]}` | `{dsha}` |"
        )
    return lines


def upgrade_package_rubric_v11(
    run_dir: Path,
    *,
    root: Path = ROOT,
    decision_id: str = "v4_step2_rubric_v11_and_annotator_roles_20261124",
) -> dict[str, Any]:
    """Archive v1.0 rubric artifacts, upgrade an existing Step 2 package to v1.1, create labels/, and verify all 24 article hashes."""
    sm_path = run_dir / "sample_manifest.json"
    rm_path = run_dir / "run_manifest.json"
    vr_path = run_dir / "verification_report.md"
    guide_path = run_dir / "annotator_package" / "ANNOTATOR_GUIDE.md"
    tpl_path = run_dir / "annotator_package" / "labels_template.jsonl"
    blind_csv_path = run_dir / "annotator_package" / "annotation_manifest_blind.csv"
    mapping_csv_path = run_dir / "reading_id_mapping.csv"

    for req in (sm_path, rm_path, vr_path, guide_path, tpl_path, blind_csv_path, mapping_csv_path):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required Step 2 package file: {req}")

    manifest = json.loads(sm_path.read_text(encoding="utf-8"))
    samples = manifest["samples"]
    if len(samples) != 24:
        raise ValueError(f"Expected 24 samples, got {len(samples)}")

    # Verify all 24 delivered articles and content hash BEFORE touching anything
    expected_content_sha = compute_reproducible_content_hash(samples, manifest["nh_matrix"])
    if expected_content_sha != manifest.get("sampling_content_sha256"):
        raise ValueError("sampling_content_sha256 mismatch before upgrade")
    pre_article_hashes: dict[str, str] = {}
    for rec in samples:
        art_path = run_dir / rec["article_relpath"]
        if not art_path.is_file():
            raise FileNotFoundError(f"Missing article file: {art_path}")
        h = sha256_file(art_path)
        if h != rec["delivered_text_sha256"]:
            raise ValueError(f"Article SHA-256 mismatch for {rec['reading_id']}: expected {rec['delivered_text_sha256']}, got {h}")
        pre_article_hashes[rec["reading_id"]] = h

    blind_sha_before = sha256_file(blind_csv_path)
    mapping_sha_before = sha256_file(mapping_csv_path)

    # Preserve v1.0 files untouched in archive_rubric_v1_0/
    archive_dir = run_dir / "archive_rubric_v1_0"
    v10_files = {
        "ANNOTATOR_GUIDE.md": guide_path,
        "labels_template.jsonl": tpl_path,
        "sample_manifest.json": sm_path,
        "run_manifest.json": rm_path,
        "verification_report.md": vr_path,
    }
    if not archive_dir.exists():
        archive_dir.mkdir(parents=True, exist_ok=False)
        for name, src_file in v10_files.items():
            (archive_dir / name).write_bytes(src_file.read_bytes())

    v10_hashes = {name: sha256_file(archive_dir / name) for name in sorted(v10_files)}

    # Write v1.1 guide and update all 24 rows of labels_template.jsonl
    run_id = str(manifest["run_id"])
    guide_path.write_text(_render_annotator_guide(run_id), encoding="utf-8")

    with tpl_path.open("w", encoding="utf-8", newline="\n") as handle:
        for rec in samples:
            tpl = {
                "reading_id": rec["reading_id"],
                "delivered_text_sha256": rec["delivered_text_sha256"],
                "annotator_id": "",
                "rubric_version": RUBRIC_VERSION,
                "article_status": "",
                "article_note": "",
                "claims": [],
            }
            handle.write(json.dumps(tpl, ensure_ascii=False) + "\n")

    # Create labels/ directory with clear submission contract (zero synthetic/auto labels)
    labels_dir = run_dir / "labels"
    labels_dir.mkdir(parents=True, exist_ok=True)
    (labels_dir / "README.md").write_text(
        "\n".join(
            [
                f"# Thư mục thu bản nộp độc lập — `{run_id}`",
                "",
                f"- **Rubric áp dụng:** `{RUBRIC_VERSION}`",
                "- **Phân công đã khóa (`v4_step2_rubric_v11_and_annotator_roles_20261124`):**",
                "  - Người gán **G** (`annotator_id = \"A\"`) → nộp `annotator_a.jsonl` (đủ `P01..P24`).",
                "  - Người gán **C** (`annotator_id = \"B\"`) → nộp `annotator_b.jsonl` (đủ `P01..P24`).",
                "  - **Chủ đề tài** (người phân xử) → chỉ mở đối chiếu và xuất `adjudicated.jsonl` sau khi cả hai bản nộp đã khóa và vượt kiểm tra hash + offset ký tự.",
                "- **Quy tắc mù:** Không trao đổi giữa G và C trong quá trình gán; không sinh nhãn thay người gán.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    # Re-verify all 24 article hashes and blind/mapping CSVs remain 100% unchanged
    for rec in samples:
        art_path = run_dir / rec["article_relpath"]
        assert sha256_file(art_path) == pre_article_hashes[rec["reading_id"]], f"Article changed during upgrade: {rec['reading_id']}"
    assert sha256_file(blind_csv_path) == blind_sha_before
    assert sha256_file(mapping_csv_path) == mapping_sha_before

    v11_guide_sha = sha256_file(guide_path)
    v11_tpl_sha = sha256_file(tpl_path)

    now_utc = datetime.now(timezone.utc)
    git_commit, git_dirty = get_git_info(root)

    manifest["rubric_version"] = RUBRIC_VERSION
    manifest["package_status"] = "APPROVED_FOR_INDEPENDENT_ANNOTATION"
    manifest["updated_at_utc"] = now_utc.isoformat()
    manifest["annotator_roles"] = {
        "A": "G",
        "B": "C",
        "adjudicator": "project_owner",
        "mode": "independent_blind_24_articles",
        "decision_id": decision_id,
    }
    manifest["rubric_upgrade"] = {
        "from_version": "v4_open_discovery_rubric_v1.0",
        "to_version": RUBRIC_VERSION,
        "decision_id": decision_id,
        "archive_dir": "archive_rubric_v1_0",
        "v1_0_hashes": v10_hashes,
        "v1_1_hashes": {
            "annotator_package/ANNOTATOR_GUIDE.md": v11_guide_sha,
            "annotator_package/labels_template.jsonl": v11_tpl_sha,
        },
        "articles_24_unchanged_verified": True,
    }
    manifest["inputs"]["sampler_script_sha256"] = sha256_file(Path(__file__).resolve())
    manifest["git"] = {"commit": git_commit, "dirty_state": git_dirty}

    # Recompute artifact hashes excluding manifests about to be rewritten
    artifact_hashes = {
        p.relative_to(run_dir).as_posix(): sha256_file(p)
        for p in sorted(run_dir.rglob("*"))
        if p.is_file() and p.name not in {"sample_manifest.json", "run_manifest.json", "verification_report.md"}
    }
    manifest["artifact_hashes"] = artifact_hashes

    sm_bytes = canonical_json(manifest).encode("utf-8")
    sm_path.write_bytes(sm_bytes)
    artifact_hashes["sample_manifest.json"] = hashlib.sha256(sm_bytes).hexdigest()

    vr_lines = _render_verification_report_md(manifest)
    vr_lines.insert(
        4,
        f"- **Rubric:** `{RUBRIC_VERSION}` (bản gốc `v1.0` lưu tại `archive_rubric_v1_0/`) · **Phân công:** `A = G`, `B = C`, phân xử = chủ đề tài",
    )
    vr_path.write_text("\n".join(vr_lines) + "\n", encoding="utf-8")
    artifact_hashes["verification_report.md"] = sha256_file(vr_path)

    run_manifest = json.loads(rm_path.read_text(encoding="utf-8"))
    run_manifest["package_status"] = manifest["package_status"]
    run_manifest["updated_at_utc"] = now_utc.isoformat()
    run_manifest["rubric_version"] = RUBRIC_VERSION
    run_manifest["annotator_roles"] = manifest["annotator_roles"]
    run_manifest["rubric_upgrade"] = manifest["rubric_upgrade"]
    run_manifest["git"] = {"commit": git_commit, "dirty_state": git_dirty}
    run_manifest["inputs"]["config_hash"] = manifest["inputs"]["sampler_script_sha256"]
    run_manifest["inputs"]["sampler_script_sha256"] = manifest["inputs"]["sampler_script_sha256"]
    run_manifest["artifacts"]["hashes"] = dict(sorted(artifact_hashes.items()))
    rm_path.write_bytes(canonical_json(run_manifest).encode("utf-8"))

    return {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "package_status": manifest["package_status"],
        "rubric_version": RUBRIC_VERSION,
        "sampling_content_sha256": manifest["sampling_content_sha256"],
        "articles_24_verified_unchanged": True,
        "v1_0_hashes": v10_hashes,
        "v1_1_hashes": {
            "annotator_package/ANNOTATOR_GUIDE.md": v11_guide_sha,
            "annotator_package/labels_template.jsonl": v11_tpl_sha,
            "annotator_package/annotation_manifest_blind.csv": blind_sha_before,
            "reading_id_mapping.csv": mapping_sha_before,
            "sample_manifest.json": artifact_hashes["sample_manifest.json"],
            "verification_report.md": artifact_hashes["verification_report.md"],
            "run_manifest.json": sha256_file(rm_path),
            "labels/README.md": sha256_file(labels_dir / "README.md"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frame-dir", type=Path, default=ROOT / "outputs/v4_step1_frame_reviewed")
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--n-per-stratum", type=int, default=DEFAULT_N_PER_STRATUM)
    parser.add_argument("--allow-duplicate-run", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--upgrade-rubric-run", type=Path, default=None)
    args = parser.parse_args()

    if args.upgrade_rubric_run is not None:
        up = upgrade_package_rubric_v11(args.upgrade_rubric_run, root=ROOT)
        print(json.dumps(up, ensure_ascii=False, indent=2))
        return 0

    expected_nh = {
        "tuoitre_congnghe": {"CW1": 278, "CW2": 307, "CW3": 285},
        "vnexpress_sohoa": {"CW1": 281, "CW2": 276, "CW3": 304},
    }
    res = run_step2_sampling(
        root=ROOT,
        frame_dir=args.frame_dir,
        out_dir=args.out_dir,
        seed=args.seed,
        n_per_stratum=args.n_per_stratum,
        expected_frame_sha256=LOCKED_FRAME_SHA256,
        expected_story_groups_sha256=LOCKED_STORY_GROUPS_SHA256,
        expected_nh=expected_nh,
        allow_duplicate_run=args.allow_duplicate_run,
        overwrite=args.overwrite,
    )
    print(
        json.dumps(
            {
                "run_id": res["run_id"],
                "run_dir": res.get("run_dir"),
                "reused_existing_run": res.get("reused_existing_run", False),
                "package_status": res["package_status"],
                "seed": res["seed"],
                "total_samples": res["total_samples"],
                "sampling_content_sha256": res["sampling_content_sha256"],
                "nh_matrix": res["nh_matrix"],
                "recovery_errors": len(res.get("recovery_errors", [])),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
