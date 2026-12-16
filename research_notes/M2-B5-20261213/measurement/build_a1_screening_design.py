"""Build and verify the pre-registered Stage 1 A1 Screening Design (Step 4, zero KGE training).

Binds exact SHA-256 hashes of D6-D10, preflight feasibility, Step 3 statistical validation,
backbone config, and prototype control code. Fails closed on missing prerequisites.
"""

from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import get_git_info, sha256_file, sha256_json, utc_now_iso  # noqa: E402

PREFLIGHT = ROOT / "outputs/m2_b51_preflight_20261213/feasibility.json"
STEP3_MANIFEST = ROOT / "outputs/m2_b51b_step3_20261213/manifest.json"
D6_D10 = HERE.parent / "D6-D10.md"
PROD_CFG = ROOT / "configs/prod_m2_m3_m4_v1.yaml"
PROTOCOL = ROOT / "configs/protocol_v1.yaml"
CONTROLS_PY = HERE / "planning/controls.py"
METHODS_PY = HERE / "step3/methods.py"
OUT_DESIGN = HERE / "a1_screening_design.json"


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def build_design() -> dict[str, object]:
    for path in (PREFLIGHT, STEP3_MANIFEST, D6_D10, PROD_CFG, PROTOCOL, CONTROLS_PY, METHODS_PY):
        require(path.is_file(), f"Missing prerequisite: {path}")

    preflight = json.loads(PREFLIGHT.read_text(encoding="utf-8"))
    step3_m = json.loads(STEP3_MANIFEST.read_text(encoding="utf-8"))
    require(step3_m["scientific_certification"] is False, "Step 3 scope")
    require([t["pair"] for t in preflight["transitions"]] == [["T01", "T02"], ["T02", "T03"], ["T05", "T06"]], "Pairs")

    commit, dirty = get_git_info(ROOT)
    require(commit != "unknown", "Cannot identify git commit")

    # Compute exact A1 screening run budget using B4 10-worker linear edge scaling
    # B4 reference: 440s for 3 seeds x (12*(291+586) + 18*(460+698)) edges
    scale_hrs_per_edge = 440.0 / (3.0 * (12 * (291 + 586) + 18 * (460 + 698))) / 3600.0
    m1_blocks = 16
    edge_pairs = {"T01->T02": (291, 586), "T02->T03": (586, 874), "T05->T06": (1456, 1727)}
    screen_trains = 0
    screen_hours = 0.0
    per_pair_budget = {}
    for tid, (e_left, e_right) in edge_pairs.items():
        # Per block: 1 base + 1 invariant retrain + 2 growth nulls (random, degree)
        #            + 2 growth+50%-dose interventions = 6 graphs x 3 seeds = 18 trains/block.
        # B = 0 synthetic calibration blocks for A1 (within6 reuses base cross-seed pairs).
        trains_pair = m1_blocks * 3 * (2 + 4)
        hrs_pair = m1_blocks * 3 * scale_hrs_per_edge * (2 * e_left + 4 * e_right)
        screen_trains += trains_pair
        screen_hours += hrs_pair
        per_pair_budget[tid] = {"trains": trains_pair, "est_machine_hours": round(hrs_pair, 3)}

    # Add 2 independent real-Dev replicas (A, B) across T01, T02, T03, T05, T06 for rho_cross & rho_within_fe
    # Real snapshot edge counts: T01=291, T02=586, T03=874, T05=1456, T06=1727
    replica_trains = 5 * 2 * 3
    replica_hours = 2 * 3 * scale_hrs_per_edge * (291 + 586 + 874 + 1456 + 1727)

    # Stage 2 fresh confirmation budget IF A1 survives Stage 1 (M_2 = 48 fresh blocks, no pooling with M_1)
    m2_blocks = 48
    confirm_trains = sum(m2_blocks * 3 * 6 for _ in edge_pairs)
    confirm_hours = sum(m2_blocks * 3 * scale_hrs_per_edge * (2 * el + 4 * er) for el, er in edge_pairs.values())

    code_hashes = {
        p.relative_to(ROOT).as_posix(): sha256_file(p)
        for p in (D6_D10, PROD_CFG, PROTOCOL, CONTROLS_PY, METHODS_PY, Path(__file__))
    }
    input_hashes = {
        PREFLIGHT.relative_to(ROOT).as_posix(): sha256_file(PREFLIGHT),
        STEP3_MANIFEST.relative_to(ROOT).as_posix(): sha256_file(STEP3_MANIFEST),
    }

    design = {
        "design_id": "M2-B5.1-A1-SCREENING-v1",
        "status": "PRE_REGISTERED_NOT_EXECUTED",
        "scientific_certification": False,
        "protocol_version": "v1-draft",
        "created_at": utc_now_iso(),
        "git": {"commit": commit, "dirty_state": dirty},
        "scope_and_guards": {
            "mode": "dev_dryrun_only",
            "allowed_transitions": ["T01->T02", "T02->T03", "T05->T06"],
            "forbidden_transitions": ["T07->T08", "T03->T04", "T04->T05", "T06->T07", "T08->T09", "T09->T10"],
            "forbidden_reads": [
                "observed_RR_on_T05_T06",
                "observed_RR_on_T07_T08",
                "H1_H2_H3a_outcomes",
                "data/locked_test",
            ],
            "protocol_v1_unchanged": True,
            "d6_d10_unchanged": True,
        },
        "candidate": {
            "id": "A1",
            "priority_rank": 1,
            "estimand": "Independent Retraining (D6 Method A)",
            "null_method": "within6_LTO",
            "support_minimum": 50,
            "mad_epsilon": 1.0e-4,
            "mad_threshold": 1.0e-12,
            "backbone": {
                "trainer": "producer_sgd_transe_l2",
                "dimension": 64,
                "sensitivity_dimension_deferred_to_stage2": 32,
                "learning_rate": 0.01,
                "margin": 2.0,
                "epochs": 400,
                "normalize_entities": True,
                "seeds": [13, 37, 101],
            },
            "alignment": {
                "method": "centered_orthogonal_procrustes_crossfit",
                "folds": 5,
                "require_all_folds_valid": True,
                "required_comparisons_per_eval": 9,
                "required_valid_folds_per_eval": 45,
                "max_orthogonality_error": 1.0e-6,
                "min_rank_fraction": 0.90,
                "max_gap": 0.65,
                "max_relative_holdout_residual": 1.50,
            },
            "rng_separation": {
                "id_keyed_init": True,
                "split_streams": ["entity_init", "relation_init", "order", "side", "proposals"],
                "domain_template": "m2-b51-a1-v1|stage={stage}|blk={block}|pair={pair}|arm={arm}|side={side}|rep={rep}",
                "requirement": (
                    "Left snapshot (base) and right snapshot (invariant/growth/intervened) MUST receive "
                    "distinct domain strings so entity_init, relation_init, shuffle order, corruption side, "
                    "and negative proposals are all independently salted across snapshots."
                ),
            },
        },
        "controls_and_interventions": {
            "negative_controls": [
                {"name": "invariant_retrain", "description": "Identical G_t trained independently on left and right"},
                {"name": "growth_random", "generator": "controls.extension(skew=False)", "fresh_topology_per_block": True},
                {"name": "growth_degree", "generator": "controls.extension(skew=True)", "fresh_topology_per_block": True},
            ],
            "positive_control": {
                "primary_dose_rule": "k_i = ceil(0.50 * deg_pre(i))",
                "operation": "same-relation tail swap using growing relations (delta[r] > 0)",
                "target_eligibility_ceilings_from_preflight": {
                    "T01->T02": {"hubs_total": 13, "hubs_tail_eligible_upper_bound": 11},
                    "T02->T03": {"hubs_total": 23, "hubs_tail_eligible_upper_bound": 18},
                    "T05->T06": {"hubs_total": 48, "hubs_tail_eligible_upper_bound": 38},
                },
                "reporting_rules": [
                    "Record realized_dose = k_swapped / deg_pre(i) per target ID.",
                    "Report eligible vs ineligible counts per degree bucket; never extrapolate to ineligible hubs.",
                    "Deduplicate identical post-rounding intervention graphs across doses (bucket 0 dose aliasing).",
                    "Draw fresh independent target sets per outer block; report unique target IDs covered.",
                ],
                "stratification_priority": [
                    "direct_target",
                    "direct_head",
                    "hop_1_2",
                    "shared_relation_far",
                    "far_isolated",
                ],
            },
            "diagnostics": {
                "relation_shift": "controls.relation_shift(r_base, r_later, Q) per matched relation, seed, fold",
                "reliability_cross": "controls.cross_degree(score_A, score_B, bucket) per single transition (T01->T02, T02->T03, T05->T06)",
                "reliability_within_fe": "D7 query+transition FE correlation across T01->T02 + T02->T03 (>=2 transitions); report n_recurring, changed_fraction, P90-P10, top4_share",
                "flags_reported_separately": ["delta > Q95", "SED+ >= 2.0", "TPR@FPR5% (descriptive only)"],
            },
        },
        "inference_and_stopping_rules": {
            "stage1_screen_blocks_M1": m1_blocks,
            "stage2_confirm_blocks_M2_fresh": m2_blocks,
            "no_stage1_stage2_pooling": True,
            "block_ci_method": {
                "name": "korn_graubard_wilson_ci",
                "implementation": "research_notes/M2-B5-20261213/measurement/step3/methods.py:korn_graubard_wilson_ci",
                "floor_deff_one": True,
                "alpha": 0.05,
                "degenerate_sd_guard": 1.0e-12,
                "selection_basis": (
                    "Step 3a 10,000-rep Monte Carlo: achieves 94.2-96.4% coverage at ICC<=0.05 (vs 90.6-93.7% "
                    "for symmetric block_t and 81.1-93.0% for block bootstraps), halves upper-boundary false-pass "
                    "at p=0.09, and cuts Stage 1 false-stop rate at ICC=0.20 from 5.28% to 1.15%."
                ),
            },
            "d6_gates": {
                "gate1_calibration_band": [0.02, 0.09],
                "gate1_strata_required": ["bucket_0 (0-2)", "bucket_1 (3-5)", "bucket_2 (>=6)"],
                "gate1_no_bucket_merging_for_pass": True,
                "gate2_pooled_sensitivity_min": 0.50,
                "gate2_hub_sensitivity_min": 0.30,
                "gate2_localization_auroc_min_per_bucket": 0.75,
                "gate2_query_changed_fraction_min": 0.50,
                "gate2_rho_within_fe_min": 0.80,
                "far_isolated_propagation_check_max": 0.09,
            },
            "stage1_verdicts": {
                "CLEAR_FAIL_GATE1": (
                    "Valid kg_wilson 95% CI strictly disjoint from [0.02, 0.09] on any (transition x bucket x "
                    "negative_control) or equal-transition average -> STOP A1; authorized to prepare CRN (B1/B2)."
                ),
                "CLEAR_FAIL_GATE2": (
                    "Valid 95% CI upper bound strictly below Gate 2 minimum (pooled sens < 0.50, hub sens < 0.30, "
                    "bucket AUROC < 0.75) OR changed_fraction < 0.50 OR rho_within_fe < 0.80 -> STOP A1; "
                    "authorized to prepare CRN (B1/B2)."
                ),
                "ADVANCE_TO_STAGE2_CONFIRMATION": (
                    "No CLEAR_FAIL triggered in Stage 1 -> execute M_2=48 fresh outer blocks for A1 (plus d32 "
                    "check if geometry fails per D4). Never pool Stage 1 and Stage 2 blocks."
                ),
                "INCONCLUSIVE_RULE": (
                    "Per D10, INCONCLUSIVE in Stage 2 does NOT certify PASS and does NOT authorize switching to B1/B2."
                ),
            },
        },
        "contingent_crn_spec_if_a1_fails": {
            "activation_condition": "ONLY after CLEAR_FAIL_GATE1 or CLEAR_FAIL_GATE2 is observed and verified on A1.",
            "b1_spec": "ID-shared CRN + synthetic growth LTO (Growth-Random & Growth-Degree); report A2 diagnostic.",
            "b2_spec_from_step3b": {
                "var_mode": "pooled (degree-smoothed homoscedastic variance; eliminates fixed-d0 & Smyth-kurtosis bias)",
                "quantile_mode": "loo_empirical (distribution-free leave-one-block-out studentized 95th percentile)",
                "epsilon": 1.0e-6,
                "calibration_blocks_B_primary": 6,
                "calibration_blocks_B_sensitivity": 3,
                "status": "PROPOSED_DEV_BRANCH_OUTSIDE_LTO (requires formal amendment before Production)",
            },
            "hierarchical_cal_cost_option_from_step3c": (
                "Evaluate C independent calibration groups x K eval blocks (e.g. hier_16x3 or hier_24x2) with "
                "group-level kg_wilson CI to capture cal uncertainty at ~35-55% of fresh_48x1 cost."
            ),
        },
        "compute_budget_estimate": {
            "reference_scaling": "B4 10-worker linear edge scaling (440s ref)",
            "stage1_a1_screening": {
                "per_transition": per_pair_budget,
                "screening_blocks_trains": screen_trains,
                "real_dev_replicas_trains": replica_trains,
                "total_trains": screen_trains + replica_trains,
                "est_machine_hours": round(screen_hours + replica_hours, 2),
            },
            "stage2_a1_confirmation_if_triggered": {
                "total_trains": confirm_trains,
                "est_machine_hours": round(confirm_hours, 2),
            },
            "comparison_vs_crn_fresh_16_plus_48_B6": {
                "crn_trains": 34560,
                "crn_est_machine_hours": 41.72,
                "stage1_a1_speedup_factor": round(34560 / (screen_trains + replica_trains), 1),
            },
        },
        "bindings": {
            "code_sha256": code_hashes,
            "input_sha256": input_hashes,
            "config_hash": sha256_json(code_hashes),
            "data_hash": sha256_json(input_hashes),
            "environment": {"python": platform.python_version(), "os": platform.platform()},
        },
    }
    return design


def main() -> None:
    design = build_design()
    text = json.dumps(design, indent=2, ensure_ascii=False) + "\n"
    OUT_DESIGN.write_text(text, encoding="utf-8")
    digest = sha256_file(OUT_DESIGN)
    (OUT_DESIGN.parent / f"{OUT_DESIGN.name}.sha256").write_text(f"{digest}  {OUT_DESIGN.name}\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "design_path": OUT_DESIGN.relative_to(ROOT).as_posix(),
                "sha256": digest,
                "canonical_sha256": sha256_json(design),
                "stage1_total_trains": design["compute_budget_estimate"]["stage1_a1_screening"]["total_trains"],
                "stage1_est_hours": design["compute_budget_estimate"]["stage1_a1_screening"]["est_machine_hours"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
