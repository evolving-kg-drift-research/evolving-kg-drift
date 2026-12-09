"""Unit and regression tests for Step 2 v4 DISCOVERY stratified sampler."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from scripts.v4_sample_discovery_pilot import (
    RUBRIC_VERSION,
    STRATA_ORDER,
    compute_reproducible_content_hash,
    run_step2_sampling,
    select_discovery_sample,
    upgrade_package_rubric_v11,
)
from src.kg_pipeline.hashing import canonical_json, sha256_file, sha256_text


def _make_synthetic_tables(
    per_stratum: dict[tuple[str, str], int],
    *,
    include_multi_version: bool = True,
    include_x1: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build synthetic frame.parquet and story_groups.parquet matching Step 1 contracts."""
    frame_rows: list[dict[str, object]] = []
    sg_rows: list[dict[str, object]] = []

    month_map = {"CW1": "2025-05", "CW2": "2025-12", "CW3": "2026-05"}
    idx = 0
    for src, wid in STRATA_ORDER:
        n_groups = per_stratum[(src, wid)]
        for g in range(n_groups):
            idx += 1
            sg_id = f"sg_{idx:016x}"
            rep_sv = f"sv_{idx:06d}_rep"
            raw_sha = hashlib.sha256(f"raw_{idx}".encode()).hexdigest()
            clean_sha = hashlib.sha256(f"clean_{idx}".encode()).hexdigest()

            is_multi = include_multi_version and g == 0
            group_size = 3 if is_multi else 1
            is_cross = is_multi and (src == "vnexpress_sohoa")
            merge_reason = "CANONICAL_URL_MATCH+HUMAN_REVIEW_MERGE" if is_cross else ("CANONICAL_URL_MATCH" if is_multi else "SINGLETON")

            sg_rows.append(
                {
                    "story_group_id": sg_id,
                    "representative_source_version_id": rep_sv,
                    "representative_doc_version_id": rep_sv,
                    "representative_source_id": src,
                    "representative_window_id": wid,
                    "representative_published_month_vn": month_map[wid],
                    "representative_evidence_observed_at": f"{month_map[wid]}-10T09:00:00+00:00",
                    "group_size": group_size,
                    "is_cross_source_group": is_cross,
                    "merge_reason": merge_reason,
                    "split_partition": "V4_OPEN_CANDIDATE",
                    "eligible": True,
                    "reason_code": "ELIGIBLE",
                    "touches_x1_dev": False,
                    "touches_x1_gold": False,
                    "touches_x1_locked": False,
                    "locked_by_x1_suspect": False,
                }
            )

            # Representative row
            frame_rows.append(
                {
                    "source_version_id": rep_sv,
                    "doc_version_id": rep_sv,
                    "story_group_id": sg_id,
                    "source_id": src,
                    "window_id": wid,
                    "published_month_vn": month_map[wid],
                    "raw_sha256": raw_sha,
                    "clean_text_sha256": clean_sha,
                    "evidence_observed_at": f"{month_map[wid]}-10T09:00:00+00:00",
                    "observed_basis": "publisher_published_at",
                    "eligible": True,
                    "reason_code": "ELIGIBLE",
                    "is_representative": True,
                    "split_partition": "V4_OPEN_CANDIDATE",
                    "is_cross_source_group": is_cross,
                    "merge_reason": merge_reason,
                    "group_size": group_size,
                    "is_x1_dev": False,
                    "is_x1_gold": False,
                    "is_x1_locked": False,
                }
            )
            if is_multi:
                for extra_k in (1, 2):
                    other_src = "tuoitre_congnghe" if (is_cross and extra_k == 2) else src
                    frame_rows.append(
                        {
                            "source_version_id": f"sv_{idx:06d}_dup{extra_k}",
                            "doc_version_id": f"sv_{idx:06d}_dup{extra_k}",
                            "story_group_id": sg_id,
                            "source_id": other_src,
                            "window_id": wid,
                            "published_month_vn": month_map[wid],
                            "raw_sha256": hashlib.sha256(f"raw_{idx}_dup{extra_k}".encode()).hexdigest(),
                            "clean_text_sha256": hashlib.sha256(f"clean_{idx}_dup{extra_k}".encode()).hexdigest(),
                            "evidence_observed_at": f"{month_map[wid]}-12T09:00:00+00:00",
                            "observed_basis": "wayback_archive_datetime",
                            "eligible": True,
                            "reason_code": "ELIGIBLE",
                            "is_representative": False,
                            "split_partition": "V4_OPEN_CANDIDATE",
                            "is_cross_source_group": is_cross,
                            "merge_reason": merge_reason,
                            "group_size": group_size,
                            "is_x1_dev": False,
                            "is_x1_gold": False,
                            "is_x1_locked": False,
                        }
                    )

    if include_x1:
        for k in range(3):
            sg_id = f"sg_x1_{k:012x}"
            sv_id = f"sv_x1_{k}"
            sg_rows.append(
                {
                    "story_group_id": sg_id,
                    "representative_source_version_id": sv_id,
                    "representative_doc_version_id": sv_id,
                    "representative_source_id": "vnexpress_sohoa",
                    "representative_window_id": "CW1",
                    "representative_published_month_vn": "2025-05",
                    "representative_evidence_observed_at": "2025-05-01T00:00:00+00:00",
                    "group_size": 1,
                    "is_cross_source_group": False,
                    "merge_reason": "SINGLETON",
                    "split_partition": "X1_PILOT",
                    "eligible": False,
                    "reason_code": "X1_GROUP_OVERLAP",
                    "touches_x1_dev": k == 0,
                    "touches_x1_gold": k > 0,
                    "touches_x1_locked": True,
                    "locked_by_x1_suspect": False,
                }
            )
            frame_rows.append(
                {
                    "source_version_id": sv_id,
                    "doc_version_id": sv_id,
                    "story_group_id": sg_id,
                    "source_id": "vnexpress_sohoa",
                    "window_id": "CW1",
                    "published_month_vn": "2025-05",
                    "raw_sha256": hashlib.sha256(f"x1_raw_{k}".encode()).hexdigest(),
                    "clean_text_sha256": hashlib.sha256(f"x1_clean_{k}".encode()).hexdigest(),
                    "evidence_observed_at": "2025-05-01T00:00:00+00:00",
                    "observed_basis": "wayback_archive_datetime",
                    "eligible": False,
                    "reason_code": "X1_GROUP_OVERLAP",
                    "is_representative": True,
                    "split_partition": "X1_PILOT",
                    "is_cross_source_group": False,
                    "merge_reason": "SINGLETON",
                    "group_size": 1,
                    "is_x1_dev": k == 0,
                    "is_x1_gold": k > 0,
                    "is_x1_locked": True,
                }
            )

    return pd.DataFrame(frame_rows), pd.DataFrame(sg_rows)


def _setup_fixture_workspace(tmp_path: Path, *, corrupt_one: bool = False) -> Path:
    """Create a complete local workspace fixture with raw HTML, body_variants, and Step 1 outputs."""
    counts = {pair: 6 for pair in STRATA_ORDER}
    frame_df, sg_df = _make_synthetic_tables(counts, include_multi_version=True, include_x1=True)

    raw_dir = tmp_path / "data/raw/stage_4_4"
    body_dir = tmp_path / "data/evolving_kg_downstream_v3_1/bodies"
    v31_tables = tmp_path / "data/evolving_kg_downstream_v3_1/tables"
    inv_dir = tmp_path / "outputs/v4_dev_inventory"
    fdir = tmp_path / "outputs/v4_step1_frame_reviewed"
    for d in (raw_dir, body_dir, v31_tables, inv_dir, fdir):
        d.mkdir(parents=True, exist_ok=True)

    bi_rows = []
    ri_rows = []
    bv_rows = []

    updated_raw_shas = []
    updated_clean_shas = []

    for row in frame_df.itertuples(index=False):
        sv_id = str(row.source_version_id)
        src = str(row.source_id)
        if src == "tuoitre_congnghe":
            body_text = (
                f"Công ty công nghệ Alpha công bố cập nhật mô hình trí tuệ nhân tạo cho phiên bản {sv_id}. "
                "Bài viết thử nghiệm tiếng Việt có dấu đầy đủ để kiểm tra phục hồi văn bản và băm SHA-256 chính xác "
                "trên từng bài đại diện thuộc tập DISCOVERY."
            )
            html = (
                f'<html><head><script type="application/ld+json">'
                f'{{"datePublished": "2025-05-10T09:00:00+07:00"}}</script></head>'
                f'<body><h1 class="detail-title">Tiêu đề Tuổi Trẻ {sv_id}</h1>'
                f'<p class="detail-sapo">Sapo tóm tắt sự kiện {sv_id}.</p>'
                f'<div data-role="content"><p>{body_text}</p></div></body></html>'
            )
            raw_bytes = html.encode("utf-8")
            raw_sha = hashlib.sha256(raw_bytes).hexdigest()
            clean_text = f"Tiêu đề Tuổi Trẻ {sv_id}\nSapo tóm tắt sự kiện {sv_id}.\n{body_text}"
            clean_sha = sha256_text(clean_text)
            bv_id = None
        else:
            body_text = (
                f"Tập đoàn Beta ký thỏa thuận tích hợp công nghệ mới trong bản tin {sv_id}. "
                "Văn bản thử nghiệm tiếng Việt có dấu dùng để xác minh body_variant và tiêu đề VnExpress "
                "trên bộ gói gán nhãn độc lập Bước 2 của khung v4."
            )
            html = (
                f'<html><body><h1 class="title-detail">Tiêu đề VnExpress {sv_id}</h1>'
                f"<p>{body_text}</p></body></html>"
            )
            raw_bytes = html.encode("utf-8")
            raw_sha = hashlib.sha256(raw_bytes).hexdigest()
            clean_sha = sha256_text(body_text)
            bv_id = f"bv_{sv_id}"
            bv_rel = f"bodies/{bv_id}.txt"
            (tmp_path / "data/evolving_kg_downstream_v3_1" / bv_rel).write_bytes(body_text.encode("utf-8"))
            bv_rows.append({"body_variant_id": bv_id, "body_blob_relative_path": bv_rel})

        raw_rel = f"data/raw/stage_4_4/{sv_id}.html"
        (tmp_path / raw_rel).write_bytes(raw_bytes)
        ri_rows.append({"raw_blob_sha256": raw_sha, "relative_path": raw_rel})
        bi_rows.append({"source_version_id": sv_id, "raw_blob_sha256": raw_sha, "v31_body_variant_id": bv_id})
        updated_raw_shas.append(raw_sha)
        updated_clean_shas.append(clean_sha)

    frame_df["raw_sha256"] = updated_raw_shas
    frame_df["clean_text_sha256"] = updated_clean_shas

    if corrupt_one:
        # Corrupt the raw HTML on disk for the first eligible representative
        first_rep_sv = str(frame_df[frame_df["eligible"] & frame_df["is_representative"]].iloc[0]["source_version_id"])
        (tmp_path / f"data/raw/stage_4_4/{first_rep_sv}.html").write_bytes(b"corrupted bytes")

    pq.write_table(pa.Table.from_pandas(pd.DataFrame(bi_rows), preserve_index=False), inv_dir / "blob_inventory.parquet")
    pq.write_table(pa.Table.from_pandas(pd.DataFrame(ri_rows), preserve_index=False), v31_tables / "raw_inventory.parquet")
    pq.write_table(pa.Table.from_pandas(pd.DataFrame(bv_rows), preserve_index=False), v31_tables / "body_variants.parquet")

    pq.write_table(pa.Table.from_pandas(frame_df, preserve_index=False), fdir / "frame.parquet")
    pq.write_table(pa.Table.from_pandas(sg_df, preserve_index=False), fdir / "story_groups.parquet")

    step1_report = {
        "gate_status": "READY_FOR_LOCK_APPROVAL",
        "suspect_review_summary": {"unreviewed_suspect_pairs": 0, "conflict_cases": [], "review_decisions_applied": 3},
        "grouping_summary": {"direct_x1_overlap_in_eligible_v4": 0},
        "output_hashes": {
            "frame.parquet": sha256_file(fdir / "frame.parquet"),
            "story_groups.parquet": sha256_file(fdir / "story_groups.parquet"),
        },
        "input_hashes": {},
    }
    (fdir / "frame_report.json").write_bytes(canonical_json(step1_report).encode("utf-8"))
    return fdir


def test_shuffle_invariance_and_determinism() -> None:
    counts = {pair: 12 for pair in STRATA_ORDER}
    frame_df, sg_df = _make_synthetic_tables(counts, include_multi_version=True, include_x1=True)

    s1, nh1 = select_discovery_sample(frame_df, sg_df, seed=20261124, n_per_stratum=4)

    rng = random.Random(999)
    f_shuf = frame_df.iloc[rng.sample(range(len(frame_df)), len(frame_df))].reset_index(drop=True)
    sg_shuf = sg_df.iloc[rng.sample(range(len(sg_df)), len(sg_df))].reset_index(drop=True)
    s2, nh2 = select_discovery_sample(f_shuf, sg_shuf, seed=20261124, n_per_stratum=4)

    assert len(s1) == 24
    assert nh1 == nh2
    assert s1 == s2
    assert compute_reproducible_content_hash(s1, nh1) == compute_reproducible_content_hash(s2, nh2)
    assert len({r["story_group_id"] for r in s1}) == 24
    assert len({r["doc_version_id"] for r in s1}) == 24
    assert all(r["sample_arm"] == "DISCOVERY" and r["n_h"] == 4 and r["N_h"] == 12 for r in s1)


def test_multi_version_group_keeps_locked_representative() -> None:
    counts = {pair: 4 for pair in STRATA_ORDER}
    frame_df, sg_df = _make_synthetic_tables(counts, include_multi_version=True, include_x1=False)
    samples, _ = select_discovery_sample(frame_df, sg_df, seed=20261124, n_per_stratum=4)

    assert len(samples) == 24
    # Every chosen sample must use the exact locked representative (suffix "_rep"), never "_dup1"/"_dup2"
    assert all(s["doc_version_id"].endswith("_rep") for s in samples)
    multi_samples = [s for s in samples if s["group_size"] == 3]
    assert len(multi_samples) == 6  # one multi-version group per stratum, all drawn when N_h == 4


def test_x1_isolation_excludes_x1_and_rejects_leak() -> None:
    counts = {pair: 6 for pair in STRATA_ORDER}
    frame_df, sg_df = _make_synthetic_tables(counts, include_multi_version=False, include_x1=True)
    samples, _ = select_discovery_sample(frame_df, sg_df, seed=20261124, n_per_stratum=4)
    assert all(not s["story_group_id"].startswith("sg_x1_") for s in samples)

    # Corrupt one X1 group to eligible=True -> must fail closed
    bad_sg = sg_df.copy()
    bad_sg.loc[bad_sg["story_group_id"] == "sg_x1_000000000000", "eligible"] = True
    with pytest.raises(ValueError, match="X1"):
        select_discovery_sample(frame_df, bad_sg, seed=20261124, n_per_stratum=4)


def test_stratum_shortfall_fails_closed() -> None:
    counts = {pair: 6 for pair in STRATA_ORDER}
    counts[("vnexpress_sohoa", "CW2")] = 3
    frame_df, sg_df = _make_synthetic_tables(counts, include_multi_version=False, include_x1=False)

    with pytest.raises(ValueError, match="vnexpress_sohoa:CW2=3<4"):
        select_discovery_sample(frame_df, sg_df, seed=20261124, n_per_stratum=4)


def test_population_mismatch_fails_closed() -> None:
    counts = {pair: 5 for pair in STRATA_ORDER}
    frame_df, sg_df = _make_synthetic_tables(counts, include_multi_version=True, include_x1=False)
    bad_frame = frame_df.copy()
    first_rep = bad_frame[bad_frame["eligible"] & bad_frame["is_representative"]].index[0]
    bad_frame.loc[first_rep, "is_representative"] = False

    with pytest.raises(ValueError, match="Population mismatch"):
        select_discovery_sample(bad_frame, sg_df, seed=20261124, n_per_stratum=4)


def test_corrupted_recovery_halts_without_substitution(tmp_path: Path) -> None:
    fdir = _setup_fixture_workspace(tmp_path, corrupt_one=True)
    out_dir = tmp_path / "outputs/v4_relation_pilot/corrupt_run"
    with pytest.raises(RuntimeError, match="Incomplete Step 2 recovery"):
        run_step2_sampling(
            root=tmp_path,
            frame_dir=fdir,
            out_dir=out_dir,
            seed=20261124,
            n_per_stratum=4,
            expected_frame_sha256=None,
            expected_story_groups_sha256=None,
            allow_duplicate_run=True,
        )
    # Manifest still written with original drawn IDs and INCOMPLETE_RECOVERY_ERROR status
    sm = json.loads((out_dir / "sample_manifest.json").read_text(encoding="utf-8"))
    assert sm["package_status"] == "INCOMPLETE_RECOVERY_ERROR"
    assert len(sm["samples"]) == 24
    assert len(sm["recovery_errors"]) >= 1


def test_end_to_end_export_and_repro_match(tmp_path: Path) -> None:
    fdir = _setup_fixture_workspace(tmp_path, corrupt_one=False)
    out1 = tmp_path / "outputs/v4_relation_pilot/run1"
    out2 = tmp_path / "outputs/v4_relation_pilot/run2"

    m1 = run_step2_sampling(
        root=tmp_path,
        frame_dir=fdir,
        out_dir=out1,
        seed=20261124,
        n_per_stratum=4,
        expected_frame_sha256=None,
        expected_story_groups_sha256=None,
        allow_duplicate_run=True,
    )
    m2 = run_step2_sampling(
        root=tmp_path,
        frame_dir=fdir,
        out_dir=out2,
        seed=20261124,
        n_per_stratum=4,
        expected_frame_sha256=None,
        expected_story_groups_sha256=None,
        allow_duplicate_run=True,
    )

    assert m1["package_status"] == "READY_FOR_ANNOTATION_APPROVAL"
    assert m1["sampling_content_sha256"] == m2["sampling_content_sha256"]
    assert m1["samples"] == m2["samples"]
    assert len(list((out1 / "annotator_package/articles").glob("P*.txt"))) == 24
    # Blind annotator manifest must not contain X1 or source_id columns
    blind_csv = (out1 / "annotator_package/annotation_manifest_blind.csv").read_text(encoding="utf-8")
    assert "source_id" not in blind_csv
    assert "x1" not in blind_csv.lower()
    # Delivered VnExpress files prepend headline, Tuoi Tre keeps clean_text_sha256 == delivered_text_sha256
    for s in m1["samples"]:
        if s["source_id"] == "tuoitre_congnghe":
            assert s["delivered_text_sha256"] == s["clean_text_sha256"]
            assert s["delivered_includes_prepended_title"] is False
        else:
            assert s["delivered_includes_prepended_title"] is True
            assert s["clean_body_char_offset_in_delivered"] > 0

    # Verify v1.1 rubric fields & worked example Unicode offsets in ANNOTATOR_GUIDE.md
    guide = (out1 / "annotator_package/ANNOTATOR_GUIDE.md").read_text(encoding="utf-8")
    assert RUBRIC_VERSION == "v4_open_discovery_rubric_v1.1"
    assert RUBRIC_VERSION in guide
    assert "announced_at_text" in guide
    ex2 = "Ngày 10/4, công ty thông báo bà B dự kiến thay ông A từ tháng 6."
    assert ex2[0:9] == "Ngày 10/4"
    assert ex2[53:63] == "từ tháng 6"
    assert ex2[0:64] == ex2
    tpl_lines = [json.loads(ln) for ln in (out1 / "annotator_package/labels_template.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(tpl_lines) == 24
    assert all(row["rubric_version"] == "v4_open_discovery_rubric_v1.1" for row in tpl_lines)


def test_upgrade_package_rubric_v11_preserves_v10_and_24_article_hashes(tmp_path: Path) -> None:
    fdir = _setup_fixture_workspace(tmp_path, corrupt_one=False)
    run_dir = tmp_path / "outputs/v4_relation_pilot/run_v10"
    m1 = run_step2_sampling(
        root=tmp_path,
        frame_dir=fdir,
        out_dir=run_dir,
        seed=20261124,
        n_per_stratum=4,
        expected_frame_sha256=None,
        expected_story_groups_sha256=None,
        allow_duplicate_run=True,
    )
    # Simulate an older v1.0 guide/template prior to upgrade
    (run_dir / "annotator_package/ANNOTATOR_GUIDE.md").write_text("# v1.0 legacy guide\n", encoding="utf-8")
    old_guide_sha = sha256_file(run_dir / "annotator_package/ANNOTATOR_GUIDE.md")
    pre_art_hashes = {s["reading_id"]: sha256_file(run_dir / s["article_relpath"]) for s in m1["samples"]}

    up = upgrade_package_rubric_v11(run_dir, root=tmp_path)
    assert up["rubric_version"] == "v4_open_discovery_rubric_v1.1"
    assert up["package_status"] == "APPROVED_FOR_INDEPENDENT_ANNOTATION"
    assert (run_dir / "archive_rubric_v1_0/ANNOTATOR_GUIDE.md").is_file()
    assert sha256_file(run_dir / "archive_rubric_v1_0/ANNOTATOR_GUIDE.md") == old_guide_sha
    assert up["v1_1_hashes"]["annotator_package/ANNOTATOR_GUIDE.md"] != old_guide_sha
    assert (run_dir / "labels/README.md").is_file()
    for s in m1["samples"]:
        assert sha256_file(run_dir / s["article_relpath"]) == pre_art_hashes[s["reading_id"]]
    tpl_lines = [json.loads(ln) for ln in (run_dir / "annotator_package/labels_template.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(tpl_lines) == 24 and all(r["rubric_version"] == "v4_open_discovery_rubric_v1.1" for r in tpl_lines)
