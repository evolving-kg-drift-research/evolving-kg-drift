"""Comprehensive lightweight fixture tests for independent M2-EXT-P3 (p3_phase2_v1 / r3) H1-H5 analysis.

Runs with pure stdlib unittest + NumPy (zero pytest, zero GPU, zero PyArrow/SciPy, tiny RAM):
    $env:PYTHONDONTWRITEBYTECODE='1'; python -B -m unittest -v tests/test_p3_h1_h5_analysis.py
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PKG_PARENT = REPO_ROOT / "research_notes" / "M2-EXT-P3"
if str(PKG_PARENT) not in sys.path:
    sys.path.insert(0, str(PKG_PARENT))

from analysis_h1_h5.adapter import (  # noqa: E402
    align_checkpoint_pair,
    align_state_to_base_frame,
    fit_orthogonal_procrustes_fit_only,
    load_checkpoint_npz,
    validate_stream_a_checkpoint,
)
from analysis_h1_h5.bootstrap import (  # noqa: E402
    block_mean_bootstrap,
    block_ratio_bootstrap,
    ego_cluster_partition_v1,
    ego_ratio_bootstrap,
    exact_paired_permutation_pvalue,
    exact_wilcoxon_signed_rank,
)
from analysis_h1_h5.contracts import (  # noqa: E402
    CANONICAL_BLOCK_IDS,
    E3_BLOCK_ROLES,
    EXPECTED_STRUCTURAL_TUPLES,
    NEG_MODE_PARITY,
    NEG_MODE_PRIMARY,
    PAIR_ANALYSIS_ARMS,
    PARITY_FIXTURE_ARM,
    PHASE2_SCHEMA_VERSION,
    PINNED_REWIRED_GRAPH_SHA256,
    PINNED_SHA256,
    SEED_PAIR_INDICES,
    SEED_PAIRS,
    ArmRunRecord,
    ContractViolationError,
    compute_structural_audit,
    expected_entity_role,
    sha256_utf8_hex,
    validate_arm_records,
    validate_block_roles,
    validate_dataset_variant,
    validate_lineage,
    validate_neg_mode_pair,
    validate_no_cross_role_leakage,
    validate_role_assignment,
    validate_structural_checkpoint,
)
from analysis_h1_h5.metrics import (  # noqa: E402
    compute_auroc,
    compute_balanced_2x2x2_anova,
    compute_vif_and_cond,
    evaluate_h1_intervention,
    evaluate_h1_observational,
    evaluate_h2_two_step,
    evaluate_h3_h4_h5,
    simpson_decomposition,
    verify_unit_norm_delta_identity,
)
from analysis_h1_h5.pipeline import (  # noqa: E402
    analyze_phase2_bundle,
    canonical_report_sha256,
    evaluate_stop_conditions,
)

# Synthetic valid lineage constants (used ONLY in unit tests)
_MANIFEST_SHA = "1" * 64
_SPECS_SHA = "2" * 64
_GRAPH_SHA = "3" * 64
_GIT_COMMIT = "092eb54abc1234"
_CREATED_AT = "2026-12-23T04:30:00Z"


def _make_synthetic_entities(n_per_role: int = 20) -> tuple[list[str], np.ndarray]:
    """Generate sorted entity IDs with balanced SHA-256 role splits (0=fit, 1=cal, 2=eval)."""
    buckets: dict[int, list[str]] = {0: [], 1: [], 2: []}
    i = 0
    while any(len(v) < n_per_role for v in buckets.values()):
        eid = f"ent_{i:05d}"
        r = expected_entity_role(eid)
        if len(buckets[r]) < n_per_role:
            buckets[r].append(eid)
        i += 1
    ids = sorted(buckets[0] + buckets[1] + buckets[2])
    roles = np.array([expected_entity_role(e) for e in ids], dtype=np.int64)
    return ids, roles


def _roles_json(entity_ids: list[str], roles: np.ndarray) -> dict[str, object]:
    return {
        "role_by_hash": {sha256_utf8_hex(eid): int(r) for eid, r in zip(entity_ids, roles, strict=True)}
    }


def _make_unit_vectors(rng: np.random.Generator, n: int, dim: int) -> np.ndarray:
    x = rng.normal(size=(n, dim))
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def _rotate_toward(z_base: np.ndarray, noise: np.ndarray, step: float) -> np.ndarray:
    v = z_base + step * noise
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def _make_stream_a_checkpoint(
    *,
    dataset_variant: str = "WN18RR_7320",
    arm: str = "P3-Init",
    block_id: int = 0,
    pair_idx: int = 0,
    seed_role: str = "t0",
    entity_ids: list[str],
    e_mat: np.ndarray,
    r_mat: np.ndarray,
    parity_verified: bool = True,
    manifest_sha256: str = _MANIFEST_SHA,
    specs_sha256: str = _SPECS_SHA,
    graph_json_sha256: str = _GRAPH_SHA,
    git_commit: str = _GIT_COMMIT,
    created_at_utc: str = _CREATED_AT,
    neg_mode: str = NEG_MODE_PRIMARY,
    final_loss: float = 0.25,
) -> dict[str, object]:
    sp = SEED_PAIRS[pair_idx]
    seed = sp[0] if seed_role == "t0" else sp[1]
    return {
        "schema_version": PHASE2_SCHEMA_VERSION,
        "dataset_variant": dataset_variant,
        "arm": arm,
        "block_id": block_id,
        "seed": seed,
        "pair_idx": pair_idx,
        "seed_pair": [sp[0], sp[1]],
        "seed_role": seed_role,
        "seed_pairs_overlapping": True,
        "neg_mode": neg_mode,
        "graph_json_sha256": graph_json_sha256,
        "manifest_sha256": manifest_sha256,
        "specs_sha256": specs_sha256,
        "git_commit": git_commit,
        "created_at_utc": created_at_utc,
        "parity_verified": parity_verified,
        "entity_ids": np.array(entity_ids),
        "E": e_mat,
        "R": r_mat,
        "final_loss": final_loss,
        "epochs": 400,
        "kernel_max_seconds": 0.42,
    }


def _build_phase2_records(
    dataset_variant: str = "WN18RR_7320",
    *,
    blocks: tuple[int, ...] = CANONICAL_BLOCK_IDS,
    pair_indices: tuple[int, ...] = SEED_PAIR_INDICES,
    n_entities: int = 60,
    include_2b: bool = False,
    dim: int = 16,
    init_step: float = 0.55,
    neg_step: float = 0.20,
    batch_step: float = 0.12,
    rewire_scale: float = 0.40,
    attach_embeddings: bool = True,
    parity_verified: bool | None = True,
) -> tuple[list[ArmRunRecord], dict[tuple[int, int, int], dict[str, object]]]:
    rng = np.random.default_rng(20261222)
    records: list[ArmRunRecord] = []
    sample_states_8: dict[tuple[int, int, int], dict[str, object]] = {}

    for blk_idx, blk in enumerate(blocks):
        for pidx in pair_indices:
            sp = SEED_PAIRS[pidx]
            s0, s1 = sp
            z0 = _make_unit_vectors(rng, n_entities, dim)
            n_init = rng.normal(size=(n_entities, dim))
            n_neg = rng.normal(size=(n_entities, dim))
            n_batch = rng.normal(size=(n_entities, dim))

            z_init = _rotate_toward(z0, n_init, init_step)
            z_neg = _rotate_toward(z0, n_neg, neg_step)
            z_batch = _rotate_toward(z0, n_batch, batch_step)
            z_in = _rotate_toward(z0, init_step * n_init + neg_step * n_neg, 1.0)
            z_ib = _rotate_toward(z0, init_step * n_init + batch_step * n_batch, 1.0)
            z_nb = _rotate_toward(z0, neg_step * n_neg + batch_step * n_batch, 1.0)
            z_full = _rotate_toward(z0, init_step * n_init + neg_step * n_neg + batch_step * n_batch, 1.0)

            if blk_idx == 0 and pidx == pair_indices[0]:
                fid = f"frame_b{blk}_p{pidx}_test"
                sample_states_8 = {
                    (0, 0, 0): {"z_aligned_unit": z0, "alignment_verified": True, "frame_id": fid},
                    (1, 0, 0): {"z_aligned_unit": z_init, "alignment_verified": True, "frame_id": fid},
                    (0, 1, 0): {"z_aligned_unit": z_neg, "alignment_verified": True, "frame_id": fid},
                    (0, 0, 1): {"z_aligned_unit": z_batch, "alignment_verified": True, "frame_id": fid},
                    (1, 1, 0): {"z_aligned_unit": z_in, "alignment_verified": True, "frame_id": fid},
                    (1, 0, 1): {"z_aligned_unit": z_ib, "alignment_verified": True, "frame_id": fid},
                    (0, 1, 1): {"z_aligned_unit": z_nb, "alignment_verified": True, "frame_id": fid},
                    (1, 1, 1): {"z_aligned_unit": z_full, "alignment_verified": True, "frame_id": fid},
                }

            def _delta(za: np.ndarray) -> np.ndarray:
                return 0.5 * np.sum((za - z0) ** 2, axis=1)

            d_full = _delta(z_full)
            d_edge_ret = d_full * rewire_scale

            arm_specs = [
                ("P3-Base", np.zeros(n_entities), z0),
                ("P3-Init", _delta(z_init), z_init),
                ("P3-Neg", _delta(z_neg), z_neg),
                ("P3-Batch", _delta(z_batch), z_batch),
                ("P3-FullRetrain", d_full, z_full),
                ("P3-Edge-Base", np.zeros(n_entities), z0.copy()),
                ("P3-Edge-Retrain", d_edge_ret, None),
            ]
            if include_2b:
                arm_specs.extend(
                    [
                        ("P3-InitNeg", _delta(z_in), z_in),
                        ("P3-InitBatch", _delta(z_ib), z_ib),
                        ("P3-NegBatch", _delta(z_nb), z_nb),
                    ]
                )
            for arm_name, delta_vec, z_vec in arm_specs:
                records.append(
                    ArmRunRecord(
                        dataset_variant=dataset_variant,
                        arm=arm_name,
                        baseline_arm="P3-Edge-Base" if arm_name == "P3-Edge-Retrain" else "P3-Base",
                        block_id=blk,
                        pair_idx=pidx,
                        seed_pair=sp,
                        seed_t0=s0,
                        seed_t1=s1,
                        neg_mode=NEG_MODE_PRIMARY,
                        epochs=400,
                        dim=dim,
                        delta=delta_vec,
                        schema_version=PHASE2_SCHEMA_VERSION,
                        seed_pairs_overlapping=True,
                        alignment_verified=True,
                        frame_id=f"frame_b{blk}_p{pidx}_test",
                        anchor_split="fit",
                        anchor_count=20,
                        orthogonality_err=1e-14,
                        graph_json_sha256=_GRAPH_SHA,
                        manifest_sha256=_MANIFEST_SHA,
                        specs_sha256=_SPECS_SHA,
                        git_commit=_GIT_COMMIT,
                        created_at_utc=_CREATED_AT,
                        parity_verified=parity_verified,
                        z_aligned_unit=(z_vec if attach_embeddings else None),
                        kernel_max_seconds=0.45,
                        training_loss_finite=True,
                    )
                )
    return records, sample_states_8


class TestMajor1FailClosedStopConditions(unittest.TestCase):
    def test_missing_false_or_mismatched_parity_or_hash_forces_no_go(self) -> None:
        # Calling with NO explicit parity/hash/degree evidence MUST return NO-GO (never GO!)
        res_empty = evaluate_stop_conditions(max_kernel_seconds=0.8, disk_free_gb=15.0)
        self.assertEqual(res_empty["decision"], "NO-GO")
        self.assertTrue(res_empty["stop_triggered"])
        self.assertIn("STOP_PARITY_EVIDENCE_MISSING", res_empty["reasons"])
        self.assertIn("STOP_MANIFEST_HASH_EVIDENCE_MISSING", res_empty["reasons"])
        self.assertIn("STOP_SPECS_HASH_EVIDENCE_MISSING", res_empty["reasons"])
        self.assertIn("STOP_GRAPH_HASH_EVIDENCE_MISSING", res_empty["reasons"])
        self.assertIn("STOP_DEGREE_CONSERVATION_EVIDENCE_MISSING", res_empty["reasons"])

        # Explicit True on all checks -> GO
        res_go = evaluate_stop_conditions(
            max_kernel_seconds=0.8,
            parity_exact_bit_match=True,
            degree_conserved=True,
            manifest_hash_verified=True,
            specs_hash_verified=True,
            graph_hash_verified=True,
            hash_mismatch=False,
            disk_free_gb=15.0,
        )
        self.assertEqual(res_go["decision"], "GO")
        self.assertFalse(res_go["stop_triggered"])

        # False parity -> NO-GO
        res_parity_bad = evaluate_stop_conditions(
            parity_exact_bit_match=False,
            degree_conserved=True,
            manifest_hash_verified=True,
            specs_hash_verified=True,
            graph_hash_verified=True,
            disk_free_gb=15.0,
        )
        self.assertEqual(res_parity_bad["decision"], "NO-GO")
        self.assertIn("STOP_PARITY_BIT_MISMATCH", res_parity_bad["reasons"])

        # Pipeline bundle with missing parity or mismatched expected hash -> NO-GO
        records, _ = _build_phase2_records("WN18RR_7320")
        b = np.array([0] * 20 + [1] * 20 + [2] * 20)
        rep = np.array([i % 2 == 0 for i in range(60)])

        no_evidence = analyze_phase2_bundle(
            dataset_variant="WN18RR_7320",
            records=records,
            bucket_g0=b,
            is_repeat_g0=rep,
            is_repeat_rewired=np.zeros(60, dtype=bool),
            manifest_sha256=_MANIFEST_SHA,
            specs_sha256=_SPECS_SHA,
            graph_json_sha256=_GRAPH_SHA,
            git_commit=_GIT_COMMIT,
            created_at_utc=_CREATED_AT,
            n_boot=256,
        )
        self.assertEqual(no_evidence["stop_conditions"]["decision"], "NO-GO")
        self.assertTrue(no_evidence["stop_conditions"]["stop_triggered"])

        mismatch_bundle = analyze_phase2_bundle(
            dataset_variant="WN18RR_7320",
            records=records,
            bucket_g0=b,
            is_repeat_g0=rep,
            is_repeat_rewired=np.zeros(60, dtype=bool),
            manifest_sha256=_MANIFEST_SHA,
            specs_sha256=_SPECS_SHA,
            graph_json_sha256=_GRAPH_SHA,
            git_commit=_GIT_COMMIT,
            created_at_utc=_CREATED_AT,
            parity_verified=True,
            degree_conserved=True,
            expected_manifest_sha256="9" * 64,  # mismatch!
            expected_specs_sha256=_SPECS_SHA,
            expected_graph_json_sha256=_GRAPH_SHA,
            n_boot=256,
        )
        self.assertEqual(mismatch_bundle["stop_conditions"]["decision"], "NO-GO")
        self.assertIn("STOP_MANIFEST_HASH_MISMATCH", mismatch_bundle["stop_conditions"]["reasons"])


class TestMajor2AdapterAndCanonicalContract(unittest.TestCase):
    def test_unknown_and_legacy_dataset_variants_rejected(self) -> None:
        for ok in ("WN18RR_7320", "WN18RR_1170", "FACT_822"):
            self.assertEqual(validate_dataset_variant(ok), ok)
        for bad in ("WN18RR_primary_7320", "WN18RR_control_1170", "FACT", "WN18RR", "RELATION", ""):
            with self.assertRaisesRegex(ContractViolationError, "non-canonical dataset_variant"):
                validate_dataset_variant(bad)

    def test_fit_only_procrustes_cal_eval_perturbation_invariance(self) -> None:
        rng = np.random.default_rng(123)
        ids, roles = _make_synthetic_entities(n_per_role=12)
        n = len(ids)
        dim = 6
        e0 = rng.normal(size=(n, dim))
        # Build true orthogonal rotation matrix Q_true
        q_true, _ = np.linalg.qr(rng.normal(size=(dim, dim)))
        shift = rng.normal(size=(1, dim))
        e1 = e0 @ q_true.T + shift + 0.02 * rng.normal(size=(n, dim))
        roles_dict = _roles_json(ids, roles)

        res_orig = fit_orthogonal_procrustes_fit_only(e0, e1, ids, roles_dict)
        self.assertTrue(res_orig["alignment_verified"])
        self.assertEqual(res_orig["anchor_split"], "fit")
        self.assertEqual(res_orig["anchor_count"], int(np.sum(roles == 0)))
        self.assertLess(res_orig["orthogonality_err"], 1e-6)
        self.assertAlmostEqual(abs(res_orig["det_q"]), 1.0, places=9)

        # Violently perturb ALL cal (role==1) and eval (role==2) rows in BOTH e0 and e1
        e0_pert = e0.copy()
        e1_pert = e1.copy()
        non_fit = roles != 0
        e0_pert[non_fit] += 1000.0 * rng.normal(size=(int(non_fit.sum()), dim))
        e1_pert[non_fit] -= 5000.0 * rng.normal(size=(int(non_fit.sum()), dim))

        res_pert = fit_orthogonal_procrustes_fit_only(e0_pert, e1_pert, ids, roles_dict)
        # Q, ca, cb MUST be BIT-IDENTICAL because ZERO cal/eval rows ever enter fitting!
        np.testing.assert_array_equal(res_orig["Q"], res_pert["Q"])
        np.testing.assert_array_equal(res_orig["ca"], res_pert["ca"])
        np.testing.assert_array_equal(res_orig["cb"], res_pert["cb"])
        fit_mask = roles == 0
        np.testing.assert_array_equal(res_orig["delta"][fit_mask], res_pert["delta"][fit_mask])

        # Also check proper_rotation_only=True enforces det(Q) == +1
        res_so = fit_orthogonal_procrustes_fit_only(e0, e1, ids, roles_dict, proper_rotation_only=True)
        self.assertAlmostEqual(res_so["det_q"], 1.0, places=9)

    def test_end_to_end_npz_checkpoint_pair_to_h1_h5_pipeline(self) -> None:
        rng = np.random.default_rng(77)
        ids, roles = _make_synthetic_entities(n_per_role=20)
        n = len(ids)
        dim = 8
        n_rel = 4
        roles_dict = _roles_json(ids, roles)
        bucket = np.arange(n) % 3
        is_rep = np.array([i % 2 == 0 for i in range(n)])

        # Round-trip one real cross-arm pair (P3-Base t0 -> P3-Init t1) through NPZ files (allow_pickle=False)
        with tempfile.TemporaryDirectory() as tmp:
            e0 = _make_unit_vectors(rng, n, dim)
            q_rand, _ = np.linalg.qr(rng.normal(size=(dim, dim)))
            e1 = e0 @ q_rand + 0.05 * rng.normal(size=(n, dim))
            r_mat = rng.normal(size=(n_rel, dim))
            p0 = Path(tmp) / "ckpt_t0.npz"
            p1 = Path(tmp) / "ckpt_t1.npz"
            np.savez(p0, **_make_stream_a_checkpoint(arm="P3-Base", block_id=0, pair_idx=0, seed_role="t0", entity_ids=ids, e_mat=e0, r_mat=r_mat))
            np.savez(p1, **_make_stream_a_checkpoint(arm="P3-Init", block_id=0, pair_idx=0, seed_role="t1", entity_ids=ids, e_mat=e1, r_mat=r_mat))
            loaded0 = load_checkpoint_npz(p0)
            loaded1 = load_checkpoint_npz(p1)
            rec_npz, diag_npz = align_checkpoint_pair(loaded0, loaded1, roles_dict)
            self.assertEqual(rec_npz.schema_version, PHASE2_SCHEMA_VERSION)
            self.assertEqual(rec_npz.dataset_variant, "WN18RR_7320")
            self.assertEqual(rec_npz.baseline_arm, "P3-Base")
            self.assertEqual(rec_npz.arm, "P3-Init")
            self.assertEqual(rec_npz.block_id, 0)
            self.assertEqual(rec_npz.pair_idx, 0)
            self.assertEqual(rec_npz.seed_pair, (13, 37))
            self.assertTrue(rec_npz.seed_pairs_overlapping)
            self.assertTrue(rec_npz.alignment_verified)
            self.assertEqual(rec_npz.anchor_split, "fit")
            self.assertLess(diag_npz["orthogonality_err"], 1e-6)
            # Verify unit-norm identity on adapter output
            chk = verify_unit_norm_delta_identity(diag_npz["z_target_unit"], diag_npz["z_source_unit"], rec_npz.delta)
            self.assertTrue(chk["valid"])

        # Build complete 4-block (0..3) x 3 cyclic seed pairs (0..2) x 7 arms via adapter
        rw_sha = PINNED_REWIRED_GRAPH_SHA256["WN18RR_7320"]
        records: list[ArmRunRecord] = []
        for blk in CANONICAL_BLOCK_IDS:
            for pidx in SEED_PAIR_INDICES:
                base_e = _make_unit_vectors(rng, n, dim)
                edge_base_e = _make_unit_vectors(rng, n, dim)
                r_mat = rng.normal(size=(n_rel, dim))
                c0_base = _make_stream_a_checkpoint(arm="P3-Base", block_id=blk, pair_idx=pidx, seed_role="t0", entity_ids=ids, e_mat=base_e, r_mat=r_mat)
                c0_edge = _make_stream_a_checkpoint(arm="P3-Edge-Base", block_id=blk, pair_idx=pidx, seed_role="t0", entity_ids=ids, e_mat=edge_base_e, r_mat=r_mat, graph_json_sha256=rw_sha)
                for arm_name, step in (
                    ("P3-Base", 0.0),
                    ("P3-Init", 0.35),
                    ("P3-Neg", 0.15),
                    ("P3-Batch", 0.10),
                    ("P3-FullRetrain", 0.45),
                ):
                    e_t1 = base_e + step * rng.normal(size=(n, dim))
                    c1 = _make_stream_a_checkpoint(arm=arm_name, block_id=blk, pair_idx=pidx, seed_role="t1", entity_ids=ids, e_mat=e_t1, r_mat=r_mat)
                    rec, _ = align_checkpoint_pair(c0_base, c1, roles_dict)
                    records.append(rec)
                # Edge-Base self-control record + real Edge-Base -> Edge-Retrain pair
                c1_edge_ret = _make_stream_a_checkpoint(arm="P3-Edge-Retrain", block_id=blk, pair_idx=pidx, seed_role="t1", entity_ids=ids, e_mat=edge_base_e + 0.25 * rng.normal(size=(n, dim)), r_mat=r_mat, graph_json_sha256=rw_sha)
                rec_er, _ = align_checkpoint_pair(c0_edge, c1_edge_ret, roles_dict)
                records.append(rec_er)
                c1_edge_self = _make_stream_a_checkpoint(arm="P3-Edge-Base", block_id=blk, pair_idx=pidx, seed_role="t1", entity_ids=ids, e_mat=edge_base_e, r_mat=r_mat, graph_json_sha256=rw_sha)
                rec_eb, _ = align_checkpoint_pair(c0_base, c1_edge_self, roles_dict)
                records.append(rec_eb)

        report = analyze_phase2_bundle(
            dataset_variant="WN18RR_7320",
            records=records,
            expected_blocks=CANONICAL_BLOCK_IDS,
            expected_pair_indices=SEED_PAIR_INDICES,
            bucket_g0=bucket,
            is_repeat_g0=is_rep,
            is_repeat_rewired=np.zeros(n, dtype=bool),
            manifest_sha256=_MANIFEST_SHA,
            specs_sha256=_SPECS_SHA,
            graph_json_sha256=_GRAPH_SHA,
            git_commit=_GIT_COMMIT,
            created_at_utc=_CREATED_AT,
            parity_verified=True,
            degree_conserved=True,
            expected_manifest_sha256=_MANIFEST_SHA,
            expected_specs_sha256=_SPECS_SHA,
            expected_graph_json_sha256=_GRAPH_SHA,
            n_boot=256,
        )
        self.assertEqual(report["schema_version"], "p3_phase2_v1")
        self.assertEqual(report["stop_conditions"]["decision"], "GO")
        self.assertEqual(report["matrix_summary"]["blocks"], [0, 1, 2, 3])
        self.assertEqual(report["matrix_summary"]["seed_pairs"], [[13, 37], [37, 101], [101, 13]])
        self.assertTrue(report["matrix_summary"]["seed_pairs_overlapping"])
        self.assertFalse(report["matrix_summary"]["independent_pair_replicates"])
        self.assertTrue(report["matrix_summary"]["four_blocks_insufficient_for_confirmation"])
        self.assertFalse(report["matrix_summary"]["confirmation_allowed"])
        self.assertTrue(report["results"]["H3_H4_H5"]["seed_pairs_overlapping"])
        self.assertFalse(report["results"]["H3_H4_H5"]["independent_pair_replicates"])
        json.dumps(report, allow_nan=False)

    def test_adapter_rejects_mismatched_pair_and_unsorted_entities(self) -> None:
        ids, roles = _make_synthetic_entities(n_per_role=6)
        roles_dict = _roles_json(ids, roles)
        e0 = np.ones((len(ids), 4))
        r0 = np.ones((2, 4))
        c0 = _make_stream_a_checkpoint(arm="P3-Base", entity_ids=ids, e_mat=e0, r_mat=r0, seed_role="t0")
        c1_bad_hash = _make_stream_a_checkpoint(arm="P3-Init", entity_ids=ids, e_mat=e0, r_mat=r0, seed_role="t1", graph_json_sha256="a" * 64)
        with self.assertRaisesRegex(ContractViolationError, "graph_json_sha256 mismatch"):
            align_checkpoint_pair(c0, c1_bad_hash, roles_dict)

        c_unsorted = _make_stream_a_checkpoint(entity_ids=list(reversed(ids)), e_mat=e0, r_mat=r0, seed_role="t0")
        with self.assertRaisesRegex(ContractViolationError, "strictly sorted"):
            validate_stream_a_checkpoint(c_unsorted)

    def test_cross_arm_production_pairs_and_illegal_pairs(self) -> None:
        rng = np.random.default_rng(314)
        ids, roles = _make_synthetic_entities(n_per_role=16)
        n = len(ids)
        dim = 8
        n_rel = 3
        roles_dict = _roles_json(ids, roles)
        bucket = np.arange(n) % 3
        is_rep = np.array([i % 2 == 0 for i in range(n)])
        g0_sha = _GRAPH_SHA
        rw_sha = PINNED_REWIRED_GRAPH_SHA256["WN18RR_7320"]

        # Real 5 drift pairs from runner_p3.py's 7 models per (block_id, pair_idx)
        records: list[ArmRunRecord] = []
        for blk in CANONICAL_BLOCK_IDS:
            for pidx in SEED_PAIR_INDICES:
                e_base = _make_unit_vectors(rng, n, dim)
                e_edge_base = _make_unit_vectors(rng, n, dim)
                r_mat = rng.normal(size=(n_rel, dim))
                ckpt_base = _make_stream_a_checkpoint(
                    arm="P3-Base", block_id=blk, pair_idx=pidx, seed_role="t0",
                    entity_ids=ids, e_mat=e_base, r_mat=r_mat, graph_json_sha256=g0_sha,
                )
                ckpt_edge_base = _make_stream_a_checkpoint(
                    arm="P3-Edge-Base", block_id=blk, pair_idx=pidx, seed_role="t0",
                    entity_ids=ids, e_mat=e_edge_base, r_mat=r_mat, graph_json_sha256=rw_sha,
                )
                for arm_name, step in (("P3-Init", 0.35), ("P3-Neg", 0.15), ("P3-Batch", 0.10), ("P3-FullRetrain", 0.45)):
                    c1 = _make_stream_a_checkpoint(
                        arm=arm_name, block_id=blk, pair_idx=pidx, seed_role="t1",
                        entity_ids=ids, e_mat=e_base + step * rng.normal(size=(n, dim)),
                        r_mat=r_mat, graph_json_sha256=g0_sha,
                    )
                    rec, diag = align_checkpoint_pair(ckpt_base, c1, roles_dict)
                    self.assertEqual(rec.baseline_arm, "P3-Base")
                    self.assertEqual(rec.arm, arm_name)
                    self.assertEqual(rec.baseline_graph_sha256, g0_sha)
                    self.assertEqual(rec.graph_json_sha256, g0_sha)
                    self.assertEqual(diag["baseline_arm"], "P3-Base")
                    records.append(rec)

                c_edge_ret = _make_stream_a_checkpoint(
                    arm="P3-Edge-Retrain", block_id=blk, pair_idx=pidx, seed_role="t1",
                    entity_ids=ids, e_mat=e_edge_base + 0.25 * rng.normal(size=(n, dim)),
                    r_mat=r_mat, graph_json_sha256=rw_sha,
                )
                rec_edge, _ = align_checkpoint_pair(ckpt_edge_base, c_edge_ret, roles_dict)
                self.assertEqual(rec_edge.baseline_arm, "P3-Edge-Base")
                self.assertEqual(rec_edge.arm, "P3-Edge-Retrain")
                self.assertEqual(rec_edge.baseline_graph_sha256, rw_sha)
                self.assertEqual(rec_edge.graph_json_sha256, rw_sha)
                records.append(rec_edge)

        # A locked perturbed hash cannot legitimize a cross-graph H1 pair.
        c0_b = _make_stream_a_checkpoint(arm="P3-Base", block_id=0, pair_idx=0, seed_role="t0", entity_ids=ids, e_mat=_make_unit_vectors(rng, n, dim), r_mat=rng.normal(size=(n_rel, dim)), graph_json_sha256=g0_sha)
        c1_er = _make_stream_a_checkpoint(arm="P3-Edge-Retrain", block_id=0, pair_idx=0, seed_role="t1", entity_ids=ids, e_mat=_make_unit_vectors(rng, n, dim), r_mat=rng.normal(size=(n_rel, dim)), graph_json_sha256=rw_sha)
        with self.assertRaisesRegex(ContractViolationError, "Illegal cross-arm pairing"):
            align_checkpoint_pair(c0_b, c1_er, roles_dict)

        bundle = {
            "dataset_variant": "WN18RR_7320",
            "expected_blocks": CANONICAL_BLOCK_IDS,
            "expected_pair_indices": SEED_PAIR_INDICES,
            "required_arms": PAIR_ANALYSIS_ARMS,
            "bucket_g0": bucket,
            "is_repeat_g0": is_rep,
            "is_repeat_rewired": np.zeros(n, dtype=bool),
            "manifest_sha256": _MANIFEST_SHA,
            "specs_sha256": _SPECS_SHA,
            "graph_json_sha256": g0_sha,
            "git_commit": _GIT_COMMIT,
            "created_at_utc": _CREATED_AT,
            "parity_verified": True,
            "degree_conserved": True,
            "expected_manifest_sha256": _MANIFEST_SHA,
            "expected_specs_sha256": _SPECS_SHA,
            "expected_graph_json_sha256": g0_sha,
            "n_boot": 256,
        }
        for arm in PAIR_ANALYSIS_ARMS:
            idx = next(i for i, rec in enumerate(records) if rec.arm == arm)
            wrong = "P3-Base" if arm == "P3-Edge-Retrain" else "P3-Edge-Base"
            for baseline in (None, wrong, "P3-Init"):
                with self.subTest(arm=arm, baseline=baseline):
                    invalid = records.copy()
                    invalid[idx] = replace(records[idx], baseline_arm=baseline)
                    with self.assertRaisesRegex(ContractViolationError, "baseline_arm"):
                        analyze_phase2_bundle(records=invalid, **bundle)

        report = analyze_phase2_bundle(records=records, **bundle)
        self.assertEqual(report["stop_conditions"]["decision"], "GO")
        self.assertEqual(report["matrix_summary"]["n_records"], 60)

        # Negative cross-arm pairings MUST fail closed with ContractViolationError
        e_dummy = _make_unit_vectors(rng, n, dim)
        r_dummy = rng.normal(size=(n_rel, dim))
        c_init_t0 = _make_stream_a_checkpoint(arm="P3-Init", block_id=0, pair_idx=0, seed_role="t0", entity_ids=ids, e_mat=e_dummy, r_mat=r_dummy, graph_json_sha256=g0_sha)
        c_full_t1 = _make_stream_a_checkpoint(arm="P3-FullRetrain", block_id=0, pair_idx=0, seed_role="t1", entity_ids=ids, e_mat=e_dummy, r_mat=r_dummy, graph_json_sha256=g0_sha)
        with self.assertRaisesRegex(ContractViolationError, "Illegal cross-arm pairing"):
            align_checkpoint_pair(c_init_t0, c_full_t1, roles_dict)

        c_edge_base_t0 = _make_stream_a_checkpoint(arm="P3-Edge-Base", block_id=0, pair_idx=0, seed_role="t0", entity_ids=ids, e_mat=e_dummy, r_mat=r_dummy, graph_json_sha256=rw_sha)
        c_init_t1 = _make_stream_a_checkpoint(arm="P3-Init", block_id=0, pair_idx=0, seed_role="t1", entity_ids=ids, e_mat=e_dummy, r_mat=r_dummy, graph_json_sha256=g0_sha)
        with self.assertRaisesRegex(ContractViolationError, "Illegal cross-arm pairing"):
            align_checkpoint_pair(c_edge_base_t0, c_init_t1, roles_dict)

        # Edge-perturbed arm with unlocked/wrong graph_json_sha256 -> fail closed
        c1_er_wrong = _make_stream_a_checkpoint(arm="P3-Edge-Retrain", block_id=0, pair_idx=0, seed_role="t1", entity_ids=ids, e_mat=e_dummy, r_mat=r_dummy, graph_json_sha256="f" * 64)
        with self.assertRaisesRegex(ContractViolationError, "Edge pair graph_json_sha256 mismatch"):
            align_checkpoint_pair(c_edge_base_t0, c1_er_wrong, roles_dict)
        c0_edge_wrong = dict(c_edge_base_t0, graph_json_sha256="f" * 64)
        with self.assertRaisesRegex(ContractViolationError, "locked perturbed"):
            align_checkpoint_pair(c0_edge_wrong, c1_er_wrong, roles_dict)

        # Swapped seed_role -> fail closed
        with self.assertRaisesRegex(ContractViolationError, "Expected seed_role"):
            align_checkpoint_pair(c_full_t1, c_init_t0, roles_dict)

        # Mismatched block_id / pair_idx / entity_ids -> fail closed
        c1_bad_blk = _make_stream_a_checkpoint(arm="P3-Init", block_id=1, pair_idx=0, seed_role="t1", entity_ids=ids, e_mat=e_dummy, r_mat=r_dummy, graph_json_sha256=g0_sha)
        with self.assertRaisesRegex(ContractViolationError, "block_id"):
            align_checkpoint_pair(c0_b, c1_bad_blk, roles_dict)

        c1_bad_pidx = _make_stream_a_checkpoint(arm="P3-Init", block_id=0, pair_idx=1, seed_role="t1", entity_ids=ids, e_mat=e_dummy, r_mat=r_dummy, graph_json_sha256=g0_sha)
        with self.assertRaisesRegex(ContractViolationError, "pair_idx"):
            align_checkpoint_pair(c0_b, c1_bad_pidx, roles_dict)

        ids_alt = sorted(ids[:-1] + ["zzz_extra"])
        c1_bad_ids = _make_stream_a_checkpoint(arm="P3-Init", block_id=0, pair_idx=0, seed_role="t1", entity_ids=ids_alt, e_mat=e_dummy, r_mat=r_dummy, graph_json_sha256=g0_sha)
        with self.assertRaisesRegex(ContractViolationError, "entity_ids"):
            align_checkpoint_pair(c0_b, c1_bad_ids, roles_dict)

    def test_load_checkpoint_npz_with_stream_a_receipt_json(self) -> None:
        rng = np.random.default_rng(42)
        ids, _ = _make_synthetic_entities(n_per_role=6)
        e0 = _make_unit_vectors(rng, len(ids), 4)
        r0 = rng.normal(size=(2, 4))
        ckpt = _make_stream_a_checkpoint(arm="P3-Base", block_id=0, pair_idx=0, seed_role="t0", entity_ids=ids, e_mat=e0, r_mat=r0)

        with tempfile.TemporaryDirectory() as tmp:
            npz_path = Path(tmp) / "ckpt.npz"
            rec_path = Path(tmp) / "ckpt.receipt.json"
            np.savez(npz_path, **ckpt)

            # Mirror all 18 overlapping NPZ metadata fields + receipt-only fields
            receipt_ok = {
                "schema_version": PHASE2_SCHEMA_VERSION,
                "dataset_variant": "WN18RR_7320",
                "arm": "P3-Base",
                "block_id": 0,
                "seed": 13,
                "pair_idx": 0,
                "seed_pair": [13, 37],
                "seed_role": "t0",
                "seed_pairs_overlapping": True,
                "neg_mode": NEG_MODE_PRIMARY,
                "graph_json_sha256": _GRAPH_SHA,
                "manifest_sha256": _MANIFEST_SHA,
                "specs_sha256": _SPECS_SHA,
                "git_commit": _GIT_COMMIT,
                "created_at_utc": _CREATED_AT,
                "parity_verified": True,
                "entity_ids": ids,
                "final_loss": 0.25,
                "model_id": "WN18RR__b0__p0__P3-Base",
                "checkpoint_sha256": "4" * 64,
                "execution_backend": "cpu_fixture_export_only",
            }
            rec_path.write_text(json.dumps(receipt_ok), encoding="utf-8")

            # NPZ-only succeeds
            loaded_only = load_checkpoint_npz(npz_path)
            self.assertEqual(validate_stream_a_checkpoint(loaded_only)["arm"], "P3-Base")

            # NPZ + identical overlapping receipt JSON succeeds
            loaded_with_rec = load_checkpoint_npz(npz_path, metadata_path=rec_path)
            self.assertEqual(loaded_with_rec["model_id"], "WN18RR__b0__p0__P3-Base")
            self.assertEqual(validate_stream_a_checkpoint(loaded_with_rec)["arm"], "P3-Base")

            # Conflicting overlapping key -> fail closed
            rec_conflict = dict(receipt_ok, arm="P3-Init")
            rec_path.write_text(json.dumps(rec_conflict), encoding="utf-8")
            with self.assertRaisesRegex(ContractViolationError, "Conflicting value for overlapping key 'arm'"):
                load_checkpoint_npz(npz_path, metadata_path=rec_path)

            # bool vs int mismatch (parity_verified: 1 != True) -> fail closed
            rec_bool_int = dict(receipt_ok, parity_verified=1)
            rec_path.write_text(json.dumps(rec_bool_int), encoding="utf-8")
            with self.assertRaisesRegex(ContractViolationError, "Conflicting value for overlapping key 'parity_verified'"):
                load_checkpoint_npz(npz_path, metadata_path=rec_path)

            # Duplicate JSON key inside receipt text itself -> fail closed
            rec_path.write_text('{"arm": "P3-Base", "arm": "P3-Base"}', encoding="utf-8")
            with self.assertRaisesRegex(ContractViolationError, "Duplicate JSON key"):
                load_checkpoint_npz(npz_path, metadata_path=rec_path)

    def test_block_id_outside_canonical_0_3_rejected(self) -> None:
        records, _ = _build_phase2_records(blocks=(12, 13, 14, 15))
        with self.assertRaisesRegex(ContractViolationError, "outside canonical"):
            validate_arm_records(records, expected_blocks=(12, 13, 14, 15), n_entities=60)


class TestMajor3StrictLineage(unittest.TestCase):
    def test_missing_unspecified_naive_and_1970_lineage_fail_closed(self) -> None:
        valid = dict(
            manifest_sha256=_MANIFEST_SHA,
            specs_sha256=_SPECS_SHA,
            graph_json_sha256=_GRAPH_SHA,
            git_commit=_GIT_COMMIT,
            created_at_utc=_CREATED_AT,
        )
        validate_lineage(**valid)

        bad_cases = [
            {"manifest_sha256": ""},
            {"manifest_sha256": None},
            {"specs_sha256": "not-a-sha"},
            {"graph_json_sha256": "abc123"},
            {"git_commit": "UNSPECIFIED"},
            {"git_commit": ""},
            {"git_commit": "unknown"},
            {"created_at_utc": "1970-01-01T00:00:00Z"},
            {"created_at_utc": "2026-12-23T04:30:00"},  # naive (missing TZ)!
            {"created_at_utc": ""},
        ]
        for patch in bad_cases:
            kwargs = {**valid, **patch}
            with self.assertRaises(ValueError, msg=f"Should reject {patch}"):
                validate_lineage(**kwargs)

        # Also prove analyze_phase2_bundle enforces ValueError on fallback lineage
        records, _ = _build_phase2_records("WN18RR_7320")
        b = np.array([0] * 20 + [1] * 20 + [2] * 20)
        rep = np.array([i % 2 == 0 for i in range(60)])
        with self.assertRaises(ValueError):
            analyze_phase2_bundle(
                dataset_variant="WN18RR_7320",
                records=records,
                bucket_g0=b,
                is_repeat_g0=rep,
                is_repeat_rewired=np.zeros(60, dtype=bool),
                manifest_sha256=_MANIFEST_SHA,
                specs_sha256=_SPECS_SHA,
                graph_json_sha256=_GRAPH_SHA,
                git_commit="UNSPECIFIED",
                created_at_utc="1970-01-01T00:00:00Z",
            )


class TestContractsAndLeakage(unittest.TestCase):
    def test_missing_block_and_missing_pair_fail_closed(self) -> None:
        records, _ = _build_phase2_records(blocks=CANONICAL_BLOCK_IDS)
        missing_blk = [r for r in records if not (r.arm == "P3-Init" and r.block_id == 3)]
        with self.assertRaisesRegex(ContractViolationError, "Missing required"):
            validate_arm_records(missing_blk, expected_blocks=CANONICAL_BLOCK_IDS, n_entities=60)

        missing_pair = [r for r in records if not (r.arm == "P3-Neg" and r.block_id == 0 and r.pair_idx == 2)]
        with self.assertRaisesRegex(ContractViolationError, "Missing required"):
            validate_arm_records(missing_pair, expected_blocks=CANONICAL_BLOCK_IDS, n_entities=60)

    def test_mixed_neg_mode_and_parity_fixture_blocked(self) -> None:
        with self.assertRaisesRegex(ContractViolationError, "forbidden"):
            validate_neg_mode_pair(PARITY_FIXTURE_ARM, NEG_MODE_PARITY, "P3-Base", NEG_MODE_PRIMARY)
        with self.assertRaisesRegex(ContractViolationError, "Invalid neg_mode"):
            validate_neg_mode_pair("P3-Batch", NEG_MODE_PARITY, "P3-Base", NEG_MODE_PRIMARY)

    def test_leakage_detection_roles_and_blocks(self) -> None:
        validate_block_roles(E3_BLOCK_ROLES, require_e3_16=True)
        bad_pair = list(E3_BLOCK_ROLES)
        bad_pair[1] = 1
        with self.assertRaisesRegex(ContractViolationError, "split across roles"):
            validate_block_roles(bad_pair, require_e3_16=False)
        with self.assertRaisesRegex(ContractViolationError, "Block leakage"):
            validate_no_cross_role_leakage([0, 1, 8], [8, 9], [12, 13], [0, 0], [1, 1], [2, 2])
        with self.assertRaisesRegex(ContractViolationError, "Entity role leakage"):
            validate_no_cross_role_leakage([0, 1], [8, 9], [12, 13], [0, 2], [1, 1], [2, 2])
        ids, roles = _make_synthetic_entities(n_per_role=10)
        self.assertTrue(validate_role_assignment(ids, roles)["valid"])
        bad_roles = roles.copy()
        bad_roles[0] = (bad_roles[0] + 1) % 3
        with self.assertRaisesRegex(ContractViolationError, "role hash mismatch"):
            validate_role_assignment(ids, bad_roles)

    def test_structural_checkpoint_tuple_tamper_rejected(self) -> None:
        pin_map = {
            "FACT_822": "fact_822_rewired_g",
            "WN18RR_1170": "wn18rr_1170_rewired_g",
            "WN18RR_7320": "wn18rr_7320_rewired_g",
        }
        for variant, expected_t in EXPECTED_STRUCTURAL_TUPLES.items():
            audit_ok = {
                "valid": True,
                "errors": [],
                "tuple": expected_t,
                "rewired_sha256": PINNED_SHA256[pin_map[variant]],
            }
            validate_structural_checkpoint(
                variant,
                audit_ok,
                require_pinned_sha=True,
                pinned_sha=audit_ok["rewired_sha256"],
            )
            for pos in range(9):
                tampered = list(expected_t)
                tampered[pos] += 1
                with self.assertRaisesRegex(ContractViolationError, "Structural tuple mismatch"):
                    validate_structural_checkpoint(variant, dict(audit_ok, tuple=tuple(tampered)))

    def test_two_step_rewire_preserves_n1_while_changing_n2(self) -> None:
        orig = [
            ("p", "r", "a"),
            ("p", "r", "b"),
            ("a", "r", "x"),
            ("x", "r", "a"),
            ("u", "r", "v"),
        ]
        rewired = [
            ("p", "r", "a"),
            ("p", "r", "b"),
            ("a", "r", "v"),
            ("x", "r", "a"),
            ("u", "r", "x"),
        ]
        audit = compute_structural_audit(orig, rewired, protected_targets={"p"}, eval_entities={"a", "x", "v"})
        self.assertTrue(audit["valid"], msg=audit["errors"])
        self.assertEqual(audit["named"]["targets_changed_2hop"], 1)
        self.assertEqual(audit["named"]["recip_pairs_split"], 1)
        self.assertEqual(audit["named"]["net_orig_triples_changed"], 2)

    def test_cross_dataset_pooling_rejected(self) -> None:
        r_wn, _ = _build_phase2_records("WN18RR_7320", blocks=(0, 1))
        r_fact, _ = _build_phase2_records("FACT_822", blocks=(0, 1))
        with self.assertRaisesRegex(ContractViolationError, "Cross-dataset pooling forbidden"):
            validate_arm_records(r_wn + r_fact, expected_blocks=(0, 1), n_entities=60)


class TestBootstrapAndUncertainty(unittest.TestCase):
    def test_ego_cluster_partition_deterministic_and_capped(self) -> None:
        ids = [f"v{i:03d}" for i in range(80)]
        edges = [(0, i) for i in range(1, 71)] + [(71, 72), (73, 74)]
        active = np.ones(80, dtype=bool)
        l1, m1 = ego_cluster_partition_v1(ids, edges, active, c_max=50)
        l2, m2 = ego_cluster_partition_v1(ids, edges, active, c_max=50)
        np.testing.assert_array_equal(l1, l2)
        self.assertEqual(m1, m2)
        self.assertLessEqual(m1["sizes"][3], 50.0)
        self.assertGreater(m1["K"], 1)

    def test_unstable_cluster_support_and_four_block_warning(self) -> None:
        num = np.array([1.0, 0.0, 1.0, 0.0, 0.0], dtype=np.float64)
        den = np.array([2.0, 2.0, 2.0, 2.0, 2.0], dtype=np.float64)
        _, summary = ego_ratio_bootstrap(num, den, support_clusters=2, n_boot=256)
        self.assertIsNone(summary["ci95"])
        self.assertEqual(summary["flag"], "UNSTABLE_CLUSTER_SUPPORT")

        blk_res = block_ratio_bootstrap(np.array([1, 2, 1, 2]), np.array([10, 10, 10, 10]))
        self.assertEqual(blk_res["method"], "exact_enumeration_4^4")
        self.assertTrue(blk_res["four_blocks_insufficient_for_confirmation"])
        self.assertFalse(blk_res["confirmation_allowed"])

        perm = exact_paired_permutation_pvalue([0.1, 0.2, 0.15, 0.18])
        wilc = exact_wilcoxon_signed_rank([0.1, 0.2, 0.15, 0.18])
        self.assertAlmostEqual(perm["min_attainable_p"], 0.125)
        self.assertAlmostEqual(wilc["min_attainable_p"], 0.125)

    def test_block_pairing_eliminates_block_nuisance_variance(self) -> None:
        rng = np.random.default_rng(7)
        nuisance = np.array([-10.0, 10.0, -5.0, 5.0, -8.0, 8.0, -3.0, 3.0])
        treatment = np.full(8, 0.20) + rng.normal(0.0, 0.01, size=8)
        unpaired_se = block_mean_bootstrap(nuisance + treatment, n_boot=512)["ci"]["se"]
        paired_se = block_mean_bootstrap(treatment, n_boot=512)["ci"]["se"]
        self.assertLess(paired_se, unpaired_se / 100.0)


class TestDegenerateDataAndH1H5Anova(unittest.TestCase):
    def test_degenerate_inputs_fail_closed(self) -> None:
        self.assertIsNone(compute_auroc(np.array([0.1, 0.2]), np.array([True, True])))
        self.assertFalse(compute_vif_and_cond(np.ones((10, 3)))["valid"])

        zeros = np.zeros((4, 30), dtype=np.float64)
        b = np.array([0] * 10 + [1] * 10 + [2] * 10)
        rep = np.array([i % 2 == 0 for i in range(30)])
        res = evaluate_h3_h4_h5(
            delta_init_by_block=zeros + 0.1,
            delta_neg_by_block=zeros,
            delta_batch_by_block=zeros,
            delta_full_by_block=zeros + 1e-9,
            bucket=b,
            is_repeat=rep,
            n_boot=256,
        )
        self.assertIsNone(res["scopes"]["all"]["shift_magnitude_ratio_M_f"]["values"]["Init"])
        self.assertEqual(len(canonical_report_sha256(res)), 64)

        records, _ = _build_phase2_records("WN18RR_7320", blocks=(0, 1))
        bad_delta = records[1].delta.copy()
        bad_delta[0] = math.nan
        r1 = records[1]
        records[1] = ArmRunRecord(
            dataset_variant=r1.dataset_variant,
            arm=r1.arm,
            baseline_arm=r1.baseline_arm,
            block_id=r1.block_id,
            pair_idx=r1.pair_idx,
            seed_pair=r1.seed_pair,
            seed_t0=r1.seed_t0,
            seed_t1=r1.seed_t1,
            neg_mode=r1.neg_mode,
            epochs=r1.epochs,
            dim=r1.dim,
            delta=bad_delta,
        )
        with self.assertRaisesRegex(ContractViolationError, "NON_FINITE_DELTA"):
            validate_arm_records(records, expected_blocks=(0, 1), n_entities=60)

    def test_h1_canonical_dataset_role_policy(self) -> None:
        rng = np.random.default_rng(11)
        n = 90
        m = 4
        b = np.array([0] * 30 + [1] * 30 + [2] * 30)
        ro = np.zeros(n, dtype=bool)
        ro[27:30] = True
        ro[45:60] = True
        ro[63:90] = True
        rr = np.zeros(n, dtype=bool)
        base_curve = np.where(b == 0, 0.35, np.where(b == 1, 0.25, 0.20))
        d_orig = (base_curve + np.where(ro, 0.28, 0.0))[None, :] + rng.normal(0.0, 0.005, size=(m, n))
        d_rew = base_curve[None, :] + rng.normal(0.0, 0.005, size=(m, n))

        self.assertTrue(simpson_decomposition(d_orig.mean(axis=0), b, ro)["simpson_reversal"])

        h1_primary = evaluate_h1_intervention(
            dataset_variant="WN18RR_7320",
            delta_orig_by_block=d_orig,
            delta_rewire_by_block=d_rew,
            bucket_g0=b,
            is_repeat_g0=ro,
            is_repeat_rewired=rr,
        )
        self.assertEqual(h1_primary["verdict"], "STRONG_SUPPORT")
        self.assertTrue(h1_primary["threshold_applied"])
        self.assertFalse(h1_primary["confirmation_allowed"])

        h1_ctrl = evaluate_h1_intervention(
            dataset_variant="WN18RR_1170",
            delta_orig_by_block=d_orig,
            delta_rewire_by_block=d_rew,
            bucket_g0=b,
            is_repeat_g0=ro,
            is_repeat_rewired=rr,
        )
        self.assertEqual(h1_ctrl["verdict"], "STRUCTURE_SENSITIVITY_ONLY")
        self.assertFalse(h1_ctrl["threshold_applied"])

        h1_fact = evaluate_h1_intervention(
            dataset_variant="FACT_822",
            delta_orig_by_block=d_orig,
            delta_rewire_by_block=d_rew,
            bucket_g0=b,
            is_repeat_g0=ro,
            is_repeat_rewired=rr,
        )
        self.assertEqual(h1_fact["verdict"], "EXPLORATORY_ONLY")
        self.assertFalse(h1_fact["threshold_applied"])

        h1_neg = evaluate_h1_intervention(
            dataset_variant="WN18RR_7320",
            delta_orig_by_block=d_orig,
            delta_rewire_by_block=d_orig * 0.99,
            bucket_g0=b,
            is_repeat_g0=ro,
            is_repeat_rewired=ro,
        )
        self.assertEqual(h1_neg["verdict"], "REFUTED_DIRECT_ROLE")

    def test_h1_observational_and_h2_two_step(self) -> None:
        rng = np.random.default_rng(21)
        clusters = np.repeat(np.arange(20), 5)
        pos_res = evaluate_h1_observational(
            dataset="WN18RR_7320",
            pair_rho_shared_edge=0.25 + rng.normal(0.0, 0.02, size=100),
            pair_rho_matched_non_edge=0.05 + rng.normal(0.0, 0.02, size=100),
            shared_edge_clusters=clusters,
            non_edge_clusters=clusters,
            n_boot=512,
        )
        self.assertEqual(pos_res["verdict"], "SUPPORT_OBSERVATIONAL")

        ids, roles = _make_synthetic_entities(n_per_role=90)
        n = len(ids)
        b = np.arange(n) % 3
        degree = np.where(b == 0, 1.0, np.where(b == 1, 4.0, 10.0))
        nr_feat = rng.normal(0.0, 1.0, size=n)
        delta_neg = np.array(
            [0.20 + 0.05 * np.log1p(degree) + 0.15 * nr_feat + rng.normal(0.0, np.where(b == 0, 0.40, np.where(b == 1, 0.20, 0.04))) for _ in range(16)]
        )
        eval_indices = np.flatnonzero(roles == 2)
        tgt_eval = np.zeros((4, n), dtype=bool)
        iv_eval = delta_neg[12:].copy()
        for k, idx in enumerate([i for i in eval_indices if b[i] == 2][:6]):
            tgt_eval[k % 4, idx] = True
            iv_eval[k % 4, idx] += 0.14
        res = evaluate_h2_two_step(
            dataset="FACT_822",
            family="degree",
            x_d=np.log1p(degree)[:, None],
            x_dnr=np.column_stack([np.log1p(degree), nr_feat]),
            delta_neg_blocks=delta_neg,
            delta_iv_eval_blocks=iv_eval,
            target_mask_eval=tgt_eval,
            entity_roles=roles,
            degree=degree,
            bucket=b,
            fit_block_idx=range(0, 8),
            cal_block_idx=range(8, 12),
            eval_block_idx=range(12, 16),
            min_cal_per_bucket=20,
        )
        self.assertTrue(res["within_bucket_invariance_ok"])
        self.assertFalse(res["confirmation_allowed"])

    def test_anova_alignment_frame_and_unit_norm_guards(self) -> None:
        rng = np.random.default_rng(55)
        ids, roles = _make_synthetic_entities(n_per_role=10)
        n = len(ids)
        b = np.arange(n) % 3
        roles_dict = _roles_json(ids, roles)

        # Valid 8 states aligned onto common P3-Base frame via adapter helper
        base_e = _make_unit_vectors(rng, n, 6)
        r_mat = rng.normal(size=(2, 6))
        base_ckpt = _make_stream_a_checkpoint(arm="P3-Base", block_id=0, pair_idx=0, seed_role="t0", entity_ids=ids, e_mat=base_e, r_mat=r_mat)
        states_ok: dict[tuple[int, int, int], dict[str, object]] = {}
        for a in (0, 1):
            for c in (0, 1):
                for e in (0, 1):
                    st_e = base_e + 0.1 * rng.normal(size=(n, 6))
                    st_ckpt = _make_stream_a_checkpoint(arm="P3-Init", block_id=0, pair_idx=0, seed_role="t1", entity_ids=ids, e_mat=st_e, r_mat=r_mat)
                    states_ok[(a, c, e)] = align_state_to_base_frame(base_ckpt, st_ckpt, roles_dict)

        anova_res = compute_balanced_2x2x2_anova(states_ok, b)
        self.assertTrue(anova_res["alignment_verified"])
        self.assertTrue(anova_res["unit_norm_verified"])
        self.assertAlmostEqual(anova_res["scopes"]["all"]["eta2_sum"], 1.0, places=9)

        # 1. Raw unannotated ndarray -> fail closed
        raw_only = {k: v["z_aligned_unit"] for k, v in states_ok.items()}
        with self.assertRaisesRegex(ContractViolationError, "missing alignment metadata"):
            compute_balanced_2x2x2_anova(raw_only, b)

        # 2. alignment_verified=False -> fail closed
        unaligned = dict(states_ok)
        unaligned[(0, 0, 1)] = {**states_ok[(0, 0, 1)], "alignment_verified": False}
        with self.assertRaisesRegex(ContractViolationError, "alignment_verified"):
            compute_balanced_2x2x2_anova(unaligned, b)

        # 3. Mismatched frame_id -> fail closed
        bad_frame = dict(states_ok)
        bad_frame[(1, 0, 0)] = {**states_ok[(1, 0, 0)], "frame_id": "frame_other_wrong"}
        with self.assertRaisesRegex(ContractViolationError, "do not share a single frame_id"):
            compute_balanced_2x2x2_anova(bad_frame, b)

        # 4. Non-unit-norm vector -> fail closed
        bad_norm = dict(states_ok)
        bad_z = np.asarray(states_ok[(0, 1, 0)]["z_aligned_unit"], dtype=np.float64) * 1.5
        bad_norm[(0, 1, 0)] = {**states_ok[(0, 1, 0)], "z_aligned_unit": bad_z}
        with self.assertRaisesRegex(ContractViolationError, "unit-norm check"):
            compute_balanced_2x2x2_anova(bad_norm, b)

    def test_h3_h4_h5_phase2b_trigger_and_refuted_preservation(self) -> None:
        n = 30
        b = np.array([0] * 10 + [1] * 10 + [2] * 10)
        rep = np.array([i % 2 == 0 for i in range(n)])
        full = np.full((4, n), 1.0, dtype=np.float64)
        res = evaluate_h3_h4_h5(
            delta_init_by_block=full * 0.05,
            delta_neg_by_block=full * 0.05,
            delta_batch_by_block=full * 0.05,
            delta_full_by_block=full,
            bucket=b,
            is_repeat=rep,
            n_boot=256,
        )
        self.assertEqual(res["hypotheses"]["H3_init"]["verdict"], "REFUTED")
        self.assertEqual(res["hypotheses"]["H4_neg"]["verdict"], "REFUTED")
        self.assertEqual(res["hypotheses"]["H5_batch"]["verdict"], "REFUTED")
        self.assertTrue(res["phase2b_recommended"])
        self.assertTrue(res["seed_pairs_overlapping"])
        self.assertFalse(res["independent_pair_replicates"])


if __name__ == "__main__":
    unittest.main()
