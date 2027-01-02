"""End-to-end orchestrator for independent M2-EXT-P3 (p3_phase2_v1 / r3) H1-H5 analysis.

Fail-closed guarantees (Fix Round 1/2):
- Major 1: ZERO hardcoded parity success, hash match, or unconditional GO emission.
  Missing, None, False, or mismatched parity/manifest/specs/graph hash evidence forces NO-GO.
- Major 2: Canonical ``p3_phase2_v1`` dataset variants (``WN18RR_7320``, ``WN18RR_1170``,
  ``FACT_822``), ``block_id`` in {0,1,2,3}, pair-level key
  ``(dataset_variant, arm, block_id, pair_idx)``, cyclic overlapping ``seed_pairs``.
- Major 3: ``manifest_sha256``, ``specs_sha256``, ``graph_json_sha256``, ``git_commit``,
  and TZ-aware ISO-8601 ``created_at_utc`` are strictly required (zero fallback defaults).
"""

from __future__ import annotations

import hashlib
import json
import platform
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from . import ANALYSIS_SCHEMA_VERSION, BOOTSTRAP_SEED
from .contracts import (
    ASSUMPTIONS_FOR_A_CROSSCHECK,
    CANONICAL_BLOCK_IDS,
    EDGE_PERTURBED_ARMS,
    KERNEL_LIMIT_SECONDS,
    MAIN_ARMS,
    MAX_FIX_ROUNDS,
    MIN_CAL_IDS_PER_BUCKET,
    PHASE2_SCHEMA_VERSION,
    PINNED_REWIRED_GRAPH_SHA256,
    PROTOCOL_REF_R2,
    PROTOCOL_REF_R3,
    REVIEW_REF_R3,
    SEED_PAIR_INDICES,
    SEED_PAIRS,
    ArmRunRecord,
    ContractViolationError,
    build_manifest_envelope,
    compute_structural_audit,
    validate_arm_records,
    validate_dataset_variant,
    validate_lineage,
    validate_sha256_hex,
    validate_structural_checkpoint,
)
from .metrics import (
    evaluate_h1_intervention,
    evaluate_h2_two_step,
    evaluate_h3_h4_h5,
    verify_unit_norm_delta_identity,
)


def evaluate_stop_conditions(
    *,
    has_nan_or_inf: bool = False,
    max_kernel_seconds: float | None = None,
    parity_exact_bit_match: bool | None = None,
    degree_conserved: bool | None = None,
    mixed_neg_mode: bool = False,
    manifest_hash_verified: bool | None = None,
    specs_hash_verified: bool | None = None,
    graph_hash_verified: bool | None = None,
    hash_mismatch: bool | None = None,
    fix_rounds_without_progress: int = 0,
    disk_free_gb: float | None = None,
    min_disk_free_gb: float = 10.0,
) -> dict[str, Any]:
    """Evaluate all r2/r3/p3_phase2_v1 hard stop triggers (fail-closed -> NO-GO).

    Missing (None) or False verification evidence ALWAYS triggers NO-GO.
    """
    reasons: list[str] = []
    if has_nan_or_inf:
        reasons.append("STOP_NON_FINITE_E_R_OR_LOSS")
    if max_kernel_seconds is not None and max_kernel_seconds >= KERNEL_LIMIT_SECONDS:
        reasons.append(f"STOP_WDDM_KERNEL_LIMIT:{max_kernel_seconds:.3f}s>={KERNEL_LIMIT_SECONDS}s")

    # Explicit parity evidence required
    if parity_exact_bit_match is None:
        reasons.append("STOP_PARITY_EVIDENCE_MISSING")
    elif parity_exact_bit_match is not True:
        reasons.append("STOP_PARITY_BIT_MISMATCH")

    # Explicit degree-conservation evidence required
    if degree_conserved is None:
        reasons.append("STOP_DEGREE_CONSERVATION_EVIDENCE_MISSING")
    elif degree_conserved is not True:
        reasons.append("STOP_DEGREE_CONSERVATION_VIOLATED")

    if mixed_neg_mode:
        reasons.append("STOP_MIXED_NEG_MODE")

    # Explicit hash evidence required
    if manifest_hash_verified is None:
        reasons.append("STOP_MANIFEST_HASH_EVIDENCE_MISSING")
    elif manifest_hash_verified is not True:
        reasons.append("STOP_MANIFEST_HASH_MISMATCH")

    if specs_hash_verified is None:
        reasons.append("STOP_SPECS_HASH_EVIDENCE_MISSING")
    elif specs_hash_verified is not True:
        reasons.append("STOP_SPECS_HASH_MISMATCH")

    if graph_hash_verified is None:
        reasons.append("STOP_GRAPH_HASH_EVIDENCE_MISSING")
    elif graph_hash_verified is not True:
        reasons.append("STOP_GRAPH_HASH_MISMATCH")

    if hash_mismatch is True:
        reasons.append("STOP_HASH_OR_CHECKPOINT_MISMATCH")

    if disk_free_gb is not None and disk_free_gb < min_disk_free_gb:
        reasons.append(f"STOP_INSUFFICIENT_DISK:{disk_free_gb:.2f}GB<{min_disk_free_gb:.2f}GB")
    if fix_rounds_without_progress >= MAX_FIX_ROUNDS:
        reasons.append(f"STOP_MAX_FIX_ROUNDS_EXCEEDED:{fix_rounds_without_progress}>={MAX_FIX_ROUNDS}")

    stopped = bool(reasons)
    return {
        "decision": "NO-GO" if stopped else "GO",
        "stop_triggered": stopped,
        "reasons": reasons,
        "fix_rounds_without_progress": int(fix_rounds_without_progress),
    }


def canonical_report_sha256(report: Mapping[str, Any]) -> str:
    """Deterministic SHA-256 of JSON report payload (no BOM, sorted keys)."""
    raw = json.dumps(
        report,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _aggregate_pair_median(
    indexed: Mapping[tuple[str, str, int, int], ArmRunRecord],
    variant: str,
    arm: str,
    blocks: Sequence[int],
    pair_indices: Sequence[int],
) -> np.ndarray:
    """Median across cyclic overlapping seed pairs within each block -> (n_blocks, n_entities)."""
    rows = []
    for blk in blocks:
        pair_stack = np.stack(
            [np.asarray(indexed[(variant, arm, int(blk), int(pidx))].delta, dtype=np.float64) for pidx in pair_indices],
            axis=0,
        )
        rows.append(np.median(pair_stack, axis=0))
    return np.stack(rows, axis=0)


def _verify_hash_match(actual: str, expected: str | None, field_name: str) -> bool | None:
    if expected is None:
        return None
    try:
        exp_clean = validate_sha256_hex(expected, f"expected_{field_name}")
    except ContractViolationError:
        return False
    return actual == exp_clean


def analyze_phase2_bundle(
    *,
    dataset_variant: str,
    records: Sequence[ArmRunRecord],
    bucket_g0: np.ndarray,
    is_repeat_g0: np.ndarray,
    is_repeat_rewired: np.ndarray,
    # Strictly required lineage (Major 3 — ZERO fallback defaults!)
    manifest_sha256: str,
    specs_sha256: str,
    graph_json_sha256: str,
    git_commit: str,
    created_at_utc: str,
    # Canonical block & cyclic seed-pair configuration
    expected_blocks: Sequence[int] = CANONICAL_BLOCK_IDS,
    expected_pair_indices: Sequence[int] = SEED_PAIR_INDICES,
    required_arms: Sequence[str] = MAIN_ARMS,
    enforce_canonical_blocks: bool = True,
    enforce_canonical_seed_pairs: bool = True,
    # Explicit verification evidence (Major 1 — None/False forces NO-GO!)
    parity_verified: bool | None = None,
    expected_manifest_sha256: str | None = None,
    expected_specs_sha256: str | None = None,
    expected_graph_json_sha256: str | None = None,
    expected_edge_graph_sha256: str | None = None,
    degree_conserved: bool | None = None,
    disk_free_gb: float | None = None,
    fix_rounds_without_progress: int = 0,
    # Optional modules & metadata
    is_6plus_one: np.ndarray | None = None,
    structural_graphs: Mapping[str, Any] | None = None,
    require_pinned_structural_tuple: bool = True,
    states_8_for_anova: Mapping[tuple[int, int, int], np.ndarray | Mapping[str, Any]] | None = None,
    anova_alignment_meta: Mapping[tuple[int, int, int], Mapping[str, Any]] | None = None,
    h2_inputs: Mapping[str, Any] | None = None,
    input_hashes: Mapping[str, str] | None = None,
    dirty_state: bool = True,
    actor_or_runner: str = "analysis_h1_h5",
    min_cal_per_bucket: int = MIN_CAL_IDS_PER_BUCKET,
    n_boot: int = 4096,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Run validated H1-H5 analysis on a single canonical ``p3_phase2_v1`` dataset bundle."""
    # Major 3: strictly validate all required lineage fields BEFORE any computation
    variant = validate_dataset_variant(dataset_variant)
    lineage = validate_lineage(
        manifest_sha256=manifest_sha256,
        specs_sha256=specs_sha256,
        graph_json_sha256=graph_json_sha256,
        git_commit=git_commit,
        created_at_utc=created_at_utc,
    )

    n_entities = int(np.asarray(bucket_g0).shape[0])
    # Validate treatment baselines before pooling drift, including for direct ArmRunRecord inputs.
    validation = validate_arm_records(
        records,
        expected_blocks=expected_blocks,
        expected_pair_indices=expected_pair_indices,
        required_arms=required_arms,
        n_entities=n_entities,
        enforce_canonical_blocks=enforce_canonical_blocks,
        enforce_canonical_seed_pairs=enforce_canonical_seed_pairs,
    )
    if validation["dataset_variant"] != variant:
        raise ContractViolationError(
            f"Bundle dataset_variant {variant!r} != records variant {validation['dataset_variant']!r}"
        )

    indexed: Mapping[tuple[str, str, int, int], ArmRunRecord] = validation["indexed"]

    # Check record-level lineage consistency (allowing edge-perturbed arms to carry G0_rewire SHA)
    expected_edge_sha = (
        validate_sha256_hex(expected_edge_graph_sha256, "expected_edge_graph_sha256")
        if expected_edge_graph_sha256 is not None
        else PINNED_REWIRED_GRAPH_SHA256[variant]
    )
    record_hash_mismatch = False
    record_parity_values: list[bool | None] = []
    for rec in indexed.values():
        record_parity_values.append(rec.parity_verified)
        for field_name in ("manifest_sha256", "specs_sha256", "git_commit"):
            rec_val = getattr(rec, field_name)
            if rec_val is not None and rec_val.strip().lower() != lineage[field_name]:
                record_hash_mismatch = True
        if rec.graph_json_sha256 is not None:
            rec_g = rec.graph_json_sha256.strip().lower()
            if rec.arm in EDGE_PERTURBED_ARMS:
                if rec_g != expected_edge_sha:
                    record_hash_mismatch = True
            elif rec_g != lineage["graph_json_sha256"]:
                record_hash_mismatch = True
        if rec.baseline_graph_sha256 is not None:
            rec_bg = rec.baseline_graph_sha256.strip().lower()
            if rec.baseline_arm == "P3-Edge-Base":
                if rec_bg != expected_edge_sha:
                    record_hash_mismatch = True
            elif rec_bg != lineage["graph_json_sha256"]:
                record_hash_mismatch = True

    # Aggregate parity evidence across explicit argument + all records (fail-closed!)
    if parity_verified is None:
        effective_parity: bool | None = None
    elif parity_verified is not True:
        effective_parity = False
    elif any(v is False for v in record_parity_values):
        effective_parity = False
    elif any(v is None for v in record_parity_values):
        effective_parity = None
    else:
        effective_parity = True

    # Verify manifest / specs / graph hashes against explicit expected reference hashes
    manifest_ok = _verify_hash_match(lineage["manifest_sha256"], expected_manifest_sha256, "manifest_sha256")
    specs_ok = _verify_hash_match(lineage["specs_sha256"], expected_specs_sha256, "specs_sha256")
    graph_ok = _verify_hash_match(lineage["graph_json_sha256"], expected_graph_json_sha256, "graph_json_sha256")

    structural_audit: dict[str, Any] | None = None
    if structural_graphs is not None:
        structural_audit = compute_structural_audit(
            structural_graphs["orig_triples"],
            structural_graphs["rewired_triples"],
            structural_graphs["protected_targets"],
            structural_graphs["eval_entities"],
        )
        if require_pinned_structural_tuple:
            validate_structural_checkpoint(
                variant,
                structural_audit,
                require_pinned_sha=bool(structural_graphs.get("require_pinned_sha", False)),
                pinned_sha=structural_graphs.get("pinned_sha"),
            )
        elif not structural_audit["valid"]:
            raise ContractViolationError(
                f"Structural invariants violated for {variant}: {structural_audit['errors']}"
            )
        if graph_ok is True and structural_audit["rewired_sha256"] != lineage["graph_json_sha256"]:
            graph_ok = False
        effective_degree_ok: bool | None = bool(structural_audit["valid"])
    else:
        effective_degree_ok = degree_conserved

    # Unit-norm algebraic identity check whenever z_aligned_unit is attached
    unit_norm_checks: dict[str, Any] = {}
    for blk in expected_blocks:
        for pidx in expected_pair_indices:
            base = indexed.get((variant, "P3-Base", int(blk), int(pidx)))
            if base is None or base.z_aligned_unit is None:
                continue
            for arm in ("P3-Init", "P3-Neg", "P3-Batch", "P3-FullRetrain"):
                rec = indexed[(variant, arm, int(blk), int(pidx))]
                if rec.z_aligned_unit is not None:
                    chk = verify_unit_norm_delta_identity(base.z_aligned_unit, rec.z_aligned_unit, rec.delta)
                    unit_norm_checks[f"{arm}|b{blk}|p{pidx}"] = chk
                    if not chk["valid"]:
                        raise ContractViolationError(
                            f"Unit-norm identity ||z_arm - z_base||^2 == 2*delta failed for {arm}|b{blk}|p{pidx}: {chk}"
                        )

    d_full = _aggregate_pair_median(indexed, variant, "P3-FullRetrain", expected_blocks, expected_pair_indices)
    d_init = _aggregate_pair_median(indexed, variant, "P3-Init", expected_blocks, expected_pair_indices)
    d_neg = _aggregate_pair_median(indexed, variant, "P3-Neg", expected_blocks, expected_pair_indices)
    d_batch = _aggregate_pair_median(indexed, variant, "P3-Batch", expected_blocks, expected_pair_indices)
    d_edge_ret = _aggregate_pair_median(indexed, variant, "P3-Edge-Retrain", expected_blocks, expected_pair_indices)

    h1 = evaluate_h1_intervention(
        dataset_variant=variant,
        delta_orig_by_block=d_full,
        delta_rewire_by_block=d_edge_ret,
        bucket_g0=bucket_g0,
        is_repeat_g0=is_repeat_g0,
        is_repeat_rewired=is_repeat_rewired,
        n_boot=n_boot,
        seed=seed,
    )

    h345 = evaluate_h3_h4_h5(
        delta_init_by_block=d_init,
        delta_neg_by_block=d_neg,
        delta_batch_by_block=d_batch,
        delta_full_by_block=d_full,
        bucket=bucket_g0,
        is_repeat=is_repeat_g0,
        is_6plus_one=is_6plus_one,
        neg_modes={
            a: indexed[(variant, a, int(expected_blocks[0]), int(expected_pair_indices[0]))].neg_mode
            for a in ("P3-Init", "P3-Neg", "P3-Batch", "P3-FullRetrain")
        },
        states_8_for_anova=states_8_for_anova,
        anova_alignment_meta=anova_alignment_meta,
        seed_pairs_overlapping=True,
        n_boot=n_boot,
        seed=seed,
    )

    h2_out: dict[str, Any] | None = None
    if h2_inputs is not None:
        h2_out = evaluate_h2_two_step(
            min_cal_per_bucket=min_cal_per_bucket,
            **h2_inputs,
        )

    stop = evaluate_stop_conditions(
        has_nan_or_inf=False,
        max_kernel_seconds=max(
            (r.kernel_max_seconds for r in records if r.kernel_max_seconds is not None),
            default=None,
        ),
        parity_exact_bit_match=effective_parity,
        degree_conserved=effective_degree_ok,
        mixed_neg_mode=False,
        manifest_hash_verified=manifest_ok,
        specs_hash_verified=specs_ok,
        graph_hash_verified=graph_ok,
        hash_mismatch=record_hash_mismatch,
        fix_rounds_without_progress=fix_rounds_without_progress,
        disk_free_gb=disk_free_gb,
    )

    payload: dict[str, Any] = {
        "schema_version": ANALYSIS_SCHEMA_VERSION,
        "protocol_refs": {
            "contract": PHASE2_SCHEMA_VERSION,
            "r2": PROTOCOL_REF_R2,
            "r3": PROTOCOL_REF_R3,
            "review": REVIEW_REF_R3,
        },
        "dataset_variant": variant,
        "policy": validation["policy"],
        "lineage": lineage,
        "matrix_summary": {
            "n_blocks": validation["n_blocks"],
            "blocks": [int(b) for b in expected_blocks],
            "n_pairs": validation["n_pairs"],
            "pair_indices": [int(p) for p in expected_pair_indices],
            "seed_pairs": [list(SEED_PAIRS[int(p)]) for p in expected_pair_indices],
            "seed_pairs_overlapping": True,
            "independent_pair_replicates": False,
            "n_records": validation["n_records"],
            "has_full_2x2x2": validation["has_full_2x2x2"],
            "structural_audit_supplied": structural_audit is not None,
            "four_blocks_insufficient_for_confirmation": validation["four_blocks_insufficient_for_confirmation"],
            "confirmation_allowed": False,
        },
        "structural_audit": structural_audit,
        "unit_norm_checks_passed": len(unit_norm_checks),
        "stop_conditions": stop,
        "results": {
            "H1": h1,
            "H2": h2_out,
            "H3_H4_H5": h345,
        },
        "assumptions_for_A_crosscheck": list(ASSUMPTIONS_FOR_A_CROSSCHECK),
        "negative_results_note": (
            "All REFUTED, INCONCLUSIVE, NO-GO, and EXPLORATORY_ONLY verdicts are preserved verbatim "
            "without threshold adjustment. Cyclic seed pairs (13,37),(37,101),(101,13) overlap and "
            "are NOT 3 independent pair replicates."
        ),
        "phase2_outcome_executed": False,
    }
    payload_sha = canonical_report_sha256(payload)
    payload["report_sha256"] = payload_sha

    if input_hashes is not None:
        payload["manifest"] = build_manifest_envelope(
            experiment_id=f"p3_phase2_v1_h1h5_{variant}",
            git_commit=lineage["git_commit"],
            dirty_state=dirty_state,
            input_hashes=input_hashes,
            artifact_hashes={"report_json": payload_sha},
            actor_or_runner=actor_or_runner,
            timestamp_iso=lineage["created_at_utc"],
            python_version=platform.python_version(),
            os_name=platform.platform(),
            cpu_info=platform.processor() or "unknown",
            ram_info="lightweight_numpy_only",
            seed=seed,
            access_state="dev",
        )
    return payload
