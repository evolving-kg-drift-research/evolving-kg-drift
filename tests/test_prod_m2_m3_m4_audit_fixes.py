"""Regression tests for PROD-001 through PROD-009 fixes in prod_m2_m3_m4.py and run_w8_locked.py."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml

from kge.contract import SnapshotDataset
from kg_pipeline.hashing import sha256_json
from scripts import run_w8_locked
from src.experiments import prod_m2_m3_m4


def _write_fact_versions(path: Path, rows: list[dict[str, object]]) -> None:
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, path)


def _sign_cert(doc: dict[str, object]) -> dict[str, object]:
    semantic = {k: v for k, v in doc.items() if k not in ("evaluated_at_utc", "certificate_sha256")}
    out = dict(doc)
    out["evaluated_at_utc"] = "2026-12-25T00:00:00Z"
    out["certificate_sha256"] = sha256_json(semantic)
    return out


def test_prod001_canonical_s418_requires_s412_dir(tmp_path: Path) -> None:
    with pytest.raises(PermissionError, match="s412_dir"):
        prod_m2_m3_m4.run_prod_m2_m3_m4(
            mode="production_certified",
            repo_root=tmp_path,
            out_dir=tmp_path / "out_prod",
            m1_layout="canonical_s418",
            s412_dir=None,
        )

    with pytest.raises(ValueError, match="s412_dir"):
        prod_m2_m3_m4.run_prod_m2_m3_m4(
            mode="dev_dryrun",
            repo_root=tmp_path,
            out_dir=tmp_path / "out_dev",
            m1_layout="canonical_s418",
            s412_dir=None,
        )

    # W8 guard reaches canonical_s418 s412 requirement after draft/clean/tag/verify_w7 pass.
    (tmp_path / "configs").mkdir(parents=True)
    (tmp_path / "configs" / "protocol_v1.yaml").write_text(
        yaml.safe_dump({"protocol_version": "v1.0-frozen"}), encoding="utf-8"
    )
    (tmp_path / "amendments").mkdir(parents=True)
    (tmp_path / "amendments" / "AMEND-2026-013.yaml").write_text(
        yaml.safe_dump({"amendment_id": "AMEND-2026-013", "status": "APPROVED"}), encoding="utf-8"
    )
    freeze = tmp_path / "w7_freeze.yaml"
    freeze.write_text("frozen: true\n", encoding="utf-8")
    cert = tmp_path / "cert.json"
    cert.write_text(
        json.dumps(
            _sign_cert(
                {
                    "mode": "production",
                    "status": "PASS_WITH_DESCRIPTIVE_G2",
                    "m1_layout": "canonical_s418",
                    "amendment_id": "AMEND-2026-013",
                    "g1_status": "PASS",
                    "scientific_certified": False,
                    "blockers": [],
                }
            )
        ),
        encoding="utf-8",
    )

    def _fake_co(cmd: list[str], **kw: object) -> str:
        if "status" in cmd:
            return ""
        if "tag" in cmd:
            return "protocol-v1-frozen\n"
        return "abc123\n"

    with (
        mock.patch.object(run_w8_locked.subprocess, "check_output", side_effect=_fake_co),
        mock.patch.object(run_w8_locked.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="", stderr="")),
    ):
        with pytest.raises(PermissionError, match="--s412-dir"):
            run_w8_locked.assert_w8_locked_prerequisites(
                repo_root=tmp_path,
                freeze_manifest_path=freeze,
                cert_path=cert,
                m1_layout="canonical_s418",
                allow_descriptive_g2=True,
                m1_dir=tmp_path / "m1",
                s412_dir=None,
            )


def test_prod002_m3_auditor_fails_closed_on_missing_or_bad_cutoff(tmp_path: Path) -> None:
    fv_path = tmp_path / "fact_versions.parquet"
    _write_fact_versions(
        fv_path,
        [
            {
                "fact_version_id": "fv_pre",
                "subject_id": "E1",
                "object_id": "E2",
                "evidence_observed_at": "2025-01-01T00:00:00Z",
                "revision_type": "FIRST_ASSERTION",
                "supersedes_version_id": "",
                "assertion_status": "ASSERTED",
                "valid_to": "",
            },
            {
                "fact_version_id": "fv_post",
                "subject_id": "E1",
                "object_id": "E3",
                "evidence_observed_at": "2025-06-01T00:00:00Z",
                "revision_type": "RETRACT",
                "supersedes_version_id": "",
                "assertion_status": "NEGATED",
                "valid_to": "",
            },
        ],
    )
    drift_df = pd.DataFrame(
        [{"transition": "T01->T02", "entity_id": "E1", "available": True, "sed_plus": 3.0}]
    )

    with pytest.raises(ValueError, match="missing cutoff"):
        prod_m2_m3_m4.run_m3_auditor(drift_df, fv_path, cutoffs_by_snapshot={"T01": "2025-01-01T00:00:00Z"})

    with pytest.raises(ValueError, match="unparseable cutoff"):
        prod_m2_m3_m4.run_m3_auditor(drift_df, fv_path, cutoffs_by_snapshot={"T02": "not-a-date"})

    with pytest.raises(ValueError, match="empty"):
        prod_m2_m3_m4.run_m3_auditor(drift_df, fv_path, cutoffs_by_snapshot={})

    # Post-cutoff RETRACT must not enter evidence when cutoff is valid.
    res = prod_m2_m3_m4.run_m3_auditor(drift_df, fv_path, cutoffs_by_snapshot={"T02": "2025-02-01T00:00:00Z"})
    assert res["inv01_cutoff_enforced"] is True
    assert res["audited_and_validated"] == 1
    assert res["label_distribution"] == {"RETAIN": 1}


def test_prod003_refuses_to_overwrite_existing_outputs(tmp_path: Path) -> None:
    for fname in (
        "m2_entity_drift.parquet",
        "m4_qa_panel.parquet",
        "m4_qa_panel_E300.parquet",
        "prod_m2_m3_m4_manifest.json",
    ):
        out_dir = tmp_path / fname.replace(".", "_")
        out_dir.mkdir(parents=True)
        sentinel = out_dir / fname
        sentinel.write_bytes(b"immutable")
        with pytest.raises(FileExistsError, match="overwrite"):
            prod_m2_m3_m4.run_prod_m2_m3_m4(
                mode="dev_dryrun",
                repo_root=tmp_path,
                out_dir=out_dir,
            )
        assert sentinel.read_bytes() == b"immutable"


def test_prod004_positive_control_preserves_edge_count_and_uses_params() -> None:
    ents = [f"e{i:02d}" for i in range(24)]
    triples_a = [(ents[i], "r0", ents[(i + 1) % len(ents)]) for i in range(len(ents))]
    triples_a += [(ents[i], "r1", ents[(i + 3) % len(ents)]) for i in range(len(ents))]
    triples_b = list(triples_a) + [(ents[0], "r0", ents[5])]
    ds = {
        "T01": SnapshotDataset.create("T01", triples_a),
        "T02": SnapshotDataset.create("T02", triples_b),
    }
    res = prod_m2_m3_m4.run_m2_backbone_and_drift(
        ds,
        dimension=4,
        epochs=2,
        workers=1,
        require_all_folds_valid=False,
        max_gap=5.0,
        max_relative_holdout_residual=5.0,
        support_minimum=5,
        run_positive_control=True,
        pos_ctrl_injected_fraction=0.25,
        pos_ctrl_seed=77,
    )
    pc = res["positive_control"]
    assert pc["injected_fraction"] == 0.25
    assert pc["rewire_seed"] == 77
    assert pc["rewired_edge_count"] == pc["original_edge_count"]
    assert pc["rewired_edges"] > 0
    assert "collisions_unrewired" in pc


def test_prod005_resolve_repo_path_prefers_repo_root(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    other = tmp_path / "other"
    (repo / "configs").mkdir(parents=True)
    (other / "configs").mkdir(parents=True)
    (repo / "configs" / "x.yaml").write_text("from: repo\n", encoding="utf-8")
    (other / "configs" / "x.yaml").write_text("from: cwd\n", encoding="utf-8")
    prev = Path.cwd()
    try:
        os.chdir(other)
        resolved = prod_m2_m3_m4._resolve_repo_path(repo, Path("configs/x.yaml"))
    finally:
        os.chdir(prev)
    assert resolved == repo / "configs" / "x.yaml"


def test_prod006_entity_scores_qn_merges_groups_and_fails_closed() -> None:
    rng = np.random.default_rng(13)
    # Insufficient total available entities (< support) must fail closed to NaN.
    delta_small = rng.uniform(0.1, 0.3, size=20)
    null_small = rng.uniform(0.05, 0.15, size=20)
    buckets_small = np.zeros(20, dtype=int)
    res_small = prod_m2_m3_m4._entity_scores_qn(delta_small, null_small, buckets_small, support=50, eps=1e-4)
    assert np.all(np.isnan(res_small))

    # Sparse bucket 0 (5 entities) merges with adjacent bucket 1 (55 entities) to satisfy support=50.
    delta_ok = rng.uniform(0.2, 0.4, size=60)
    null_ok = rng.uniform(0.05, 0.15, size=60)
    buckets_ok = np.array([0] * 5 + [1] * 55, dtype=int)
    res_ok = prod_m2_m3_m4._entity_scores_qn(delta_ok, null_ok, buckets_ok, support=50, eps=1e-4)
    assert np.all(np.isfinite(res_ok))
    # Leave-target-out check: perturbing entity 0's own null leaves entity 0's score unchanged.
    null_pert = null_ok.copy()
    null_pert[0] = 999.0
    res_pert = prod_m2_m3_m4._entity_scores_qn(delta_ok, null_pert, buckets_ok, support=50, eps=1e-4)
    assert res_pert[0] == res_ok[0]


def test_prod007_and_prod008_panel_universe_and_matrix_cache() -> None:
    triples_a = [
        ("e0", "r1", "e1"),
        ("e1", "r2", "e2"),
        ("e2", "r1", "e3"),
        ("e3", "r2", "e4"),
        ("e4", "r1", "e0"),
    ]
    triples_b = list(triples_a) + [("e0", "r1", "e_new"), ("e_new", "r2", "e2")]
    ds = {
        "T01": SnapshotDataset.create("T01", triples_a),
        "T02": SnapshotDataset.create("T02", triples_b),
    }
    models: dict[tuple[str, int], object] = {}
    for sid, d in ds.items():
        for s in (13, 37, 101):
            m, _, _ = prod_m2_m3_m4.train_transe_snapshot(d, seed=s, dimension=4, epochs=3)
            models[(sid, s)] = m

    # PROD-008: cached matrices produce bit-identical RR and Arm C score vectors.
    m_b = models[("T02", 13)]
    ent_mat = np.asarray(m_b.entity_embeddings, dtype=np.float64)  # type: ignore[attr-defined]
    rel_mat = np.asarray(m_b.relation_embeddings, dtype=np.float64)  # type: ignore[attr-defined]
    cands = sorted(ds["T02"].entities)
    rr_plain = prod_m2_m3_m4._score_model_on_candidates(m_b, "e0", ("r1", "r2"), "e2", cands, set())  # type: ignore[arg-type]
    rr_cached = prod_m2_m3_m4._score_model_on_candidates(
        m_b, "e0", ("r1", "r2"), "e2", cands, set(), ent_mat=ent_mat, rel_mat=rel_mat  # type: ignore[arg-type]
    )
    assert rr_plain == rr_cached
    rr_c_plain, fb_p, sc_p = prod_m2_m3_m4._score_arm_c_for_query(
        m_b, triples_b, "e0", ("r1", "r2"), "e2", cands, set(), return_scores=True  # type: ignore[arg-type]
    )
    rr_c_cached, fb_c, sc_c = prod_m2_m3_m4._score_arm_c_for_query(
        m_b, triples_b, "e0", ("r1", "r2"), "e2", cands, set(), return_scores=True, ent_mat=ent_mat, rel_mat=rel_mat  # type: ignore[arg-type]
    )
    assert rr_c_plain == rr_c_cached
    assert fb_p == fb_c
    assert np.array_equal(sc_p, sc_c)

    # PROD-007: generic rr_arm_a and rr_arm_b share Open-World E(T_b) universe.
    drift_rows = [
        {
            "transition": "T01->T02",
            "entity_id": e,
            "available": True,
            "sed_plus": 0.5,
            "signed_excess": 0.01,
            "pseudo_drift_sym_sed": 0.1,
            "sed_plus_knn": 0.5,
            "sed_plus_matched_n3": 0.5,
            "sed_plus_qn": 0.5,
            "sed_plus_affine": 0.5,
            "sed_plus_l2": 0.5,
        }
        for e in sorted(ds["T01"].entities)
    ]
    m4 = prod_m2_m3_m4.run_m4_eval_and_stats(
        ds, models, pd.DataFrame(drift_rows), wcb_draws=19, max_queries_per_head=5  # type: ignore[arg-type]
    )
    panel = m4["panel_df"]
    assert not panel.empty
    assert "rr_arm_b_open" in panel.columns
    assert np.array_equal(panel["rr_arm_a"].to_numpy(), panel["rr_arm_a_open"].to_numpy())
    assert np.array_equal(panel["rr_arm_b"].to_numpy(), panel["rr_arm_b_open"].to_numpy())
    assert "panel_universe_note" in m4


def test_prod009_git_helpers_pass_cwd() -> None:
    fake_repo = Path(tempfile.gettempdir()) / "fake_repo_prod009"
    with mock.patch.object(prod_m2_m3_m4.subprocess, "check_output", return_value="abc123\n") as co:
        assert prod_m2_m3_m4._git_commit(fake_repo) == "abc123"
        assert co.call_args.kwargs["cwd"] == fake_repo
    with mock.patch.object(prod_m2_m3_m4.subprocess, "check_output", return_value="") as co:
        assert prod_m2_m3_m4._git_dirty_state(fake_repo) is False
        assert co.call_args.kwargs["cwd"] == fake_repo
