# M2-EXT-P3 (`p3_phase2_v1` / `r3`) H1–H5 Independent Analysis Suite — Matrix & Integration Guide

- **Package:** `research_notes/M2-EXT-P3/analysis_h1_h5/` (independent analysis only; zero edits to `engine.py`, protocol files, runners, or D's report).
- **Canonical contract:** **`p3_phase2_v1`** (Coordinated Fix Round 1/2 — aligned with Stream A in `selkie`).
- **Source authority:** `outputs/m2_ext_p3/phase0_20261222_r2/protocol.md` (`m2-ext-p3-phase0-prereg-v2`, SHA-256 `d67b5faf69f5865187cb2daebd1acf6cf85fcdb4a4e1af69864fc33b1fa11324`), `r3` final draft `ctx_9d465f6ce4d4`, and `r3` review `ctx_b4b6d73cb745` (`PASS`, Phase 2 execution still `NO-GO`).
- **Runtime:** Python 3.12 stdlib + NumPy only (no PyArrow/SciPy/CUDA/pytest). Zero pickle (`allow_pickle=False`).
- **Verification status:** `IMPLEMENTED` / `TESTED` (synthetic fixtures only). **NOT `EXECUTED`** on Phase 2 outcomes.

---

## 1. Canonical `p3_phase2_v1` Schema Contract

### Dataset Variant Policy (Exact 3 Canonical Names — Fail-Closed on Unknown)

| `dataset_variant` | Role | GPU Training? | `r2` H1 Threshold Applied? | Allowed to Replace Primary? | Pooling? |
|---|---|---|---|---|---|
| `WN18RR_7320` | `PRIMARY_INTERVENTION` | Yes | Yes (`>=50%` gap drop or Simpson reversal cleared / `<10%` & reversal persists) | Primary | **Forbidden** |
| `WN18RR_1170` | `STRUCTURE_SENSITIVITY_ONLY` | **No** (RAM structure-only control excluded from GPU training) | **No** (descriptive only) | **No** | **Forbidden** |
| `FACT_822` | `EXPLORATORY_ONLY` | Yes | **No** (simultaneous self-loop/recip/connectivity/path changes; never borrows `WN18RR_7320` threshold) | **No** | **Forbidden** |

### Blocks & Cyclic Overlapping Seed Pairs
- **`block_id`**: integer in **`{0, 1, 2, 3}`** (Phase 2 canonical blocks — **NOT** `12..15`, which belong only to the legacy 16-block E3 H2 layout).
- **`pair_idx`**: integer in `{0, 1, 2}` mapped to cyclic seed pairs:
  - `pair_idx=0`: `seed_pair=(13, 37)`
  - `pair_idx=1`: `seed_pair=(37, 101)`
  - `pair_idx=2`: `seed_pair=(101, 13)`
- **`seed_pairs_overlapping = True`** (mandatory caveat): The 3 cyclic pairs share seeds pairwise and **MUST NOT** be treated as 3 independent pair replicates.
- **4-block rule:** With `n_blocks <= 4`, exact paired sign-flip and Wilcoxon signed-rank tests have minimum two-sided `p = 2/16 = 0.125 > 0.05`. Every report, bootstrap, and test explicitly emits `four_blocks_insufficient_for_confirmation = true` and `confirmation_allowed = false`.

### Stream A Model-Level Checkpoint Fields (`p3_phase2_v1`)
Every Stream A checkpoint (`.npz` + optional metadata JSON, loaded with `allow_pickle=False`) must contain:
`schema_version="p3_phase2_v1"`, `dataset_variant`, `arm`, `block_id` (`0..3`), `seed` (scalar `int`), `pair_idx` (`0..2`), `seed_pair` (`[s0, s1]`), `seed_role` (`"t0"` | `"t1"`), `seed_pairs_overlapping=True`, `neg_mode` (`"edge_keyed"` for main arms), `graph_json_sha256`, `manifest_sha256`, `specs_sha256`, `git_commit`, `created_at_utc` (TZ-aware ISO-8601, year `> 1970`), `parity_verified` (`bool`), `entity_ids` (strictly sorted 1D string array aligned with rows of `E`), `E`, `R`, and `final_loss` / `loss_history`.

### Stream C Pair/Drift-Level Record (`ArmRunRecord` / `PairDriftRecord`)
Indexed by **`(dataset_variant, arm, block_id, pair_idx)`**. Preserves `seed_pair: tuple[int, int]`, `seed_t0: int`, `seed_t1: int`, `seed_pairs_overlapping: bool = True`, alignment metadata (`alignment_verified`, `frame_id`, `anchor_split="fit"`, `anchor_count`, `orthogonality_err`), and lineage metadata (`graph_json_sha256`, `manifest_sha256`, `specs_sha256`, `git_commit`, `created_at_utc`, `parity_verified`).

---

## 2. Fit-Only Orthogonal Procrustes Alignment & Cross-Arm Pairing (`adapter.py`)

1. `load_checkpoint_npz(path, metadata_path=...)` loads `.npz` with `allow_pickle=False`. When `metadata_path` points to Stream A's sibling `.receipt.json` (which intentionally mirrors 18 NPZ metadata fields alongside receipt-specific fields such as `binding_sha256`, `checkpoint_sha256`, `payload_sha256`, `spec`, `code_hashes`), overlapping keys are accepted **only when their normalized values match identically** (preserving `bool` vs `int`, rejecting `NaN`/`Inf`, and rejecting duplicate keys inside the JSON text itself); any conflict fails closed with `ContractViolationError`.
2. `validate_stream_a_checkpoint(raw, expected_role="t0"|"t1")` enforces `schema_version="p3_phase2_v1"`, canonical `dataset_variant`, `block_id` in `{0,1,2,3}`, cyclic `seed_pair`, `seed` matching `seed_role`, `seed_pairs_overlapping=True`, `neg_mode="edge_keyed"`, strict lineage, strictly sorted unique `entity_ids`, finite `E`/`R`/`loss`, and boolean `parity_verified`.
3. `align_checkpoint_pair(ckpt_t0, ckpt_t1, roles_source)` enforces exact `runner_p3.py` (`build_plan_168`) pairing semantics:
   - Requires `t0.seed_role == "t0"` and `t1.seed_role == "t1"`.
   - Requires exact equality across `t0`/`t1` on `schema_version`, `dataset_variant`, `block_id`, `pair_idx`, `seed_pair`, `seed_pairs_overlapping`, `neg_mode`, `manifest_sha256`, `specs_sha256`, `git_commit`, `entity_ids`, `dim`, and `R.shape`.
   - **Valid `(t0.arm, t1.arm)` pairings and per-arm `graph_json_sha256` rules:**
     - `P3-Base` → `P3-Base` (same-arm control) or non-edge treatments (`P3-Init`, `P3-Neg`, `P3-Batch`, `P3-FullRetrain`, and optional 2b `P3-InitNeg`/`P3-InitBatch`/`P3-NegBatch`): **`t1.graph_json_sha256 == t0.graph_json_sha256`** (base `G0` hash).
     - `P3-Base` ? `P3-Edge-Base` is a control requiring the locked perturbed hash at `t1`.
     - `P3-Edge-Base` → `P3-Edge-Retrain` (the real H1 rewired drift pair emitted by `runner_p3.py`): **`t0.graph_json_sha256 == t1.graph_json_sha256 == locked perturbed G0_rewire hash`**.
     - All other cross-arm pairs (e.g., `P3-Init -> P3-FullRetrain`, `P3-Edge-Base -> P3-Init`) fail closed with `ContractViolationError`.
   - Both the adapter and the pipeline contract (`validate_arm_records`) require `baseline_arm == "P3-Edge-Base"` for `P3-Edge-Retrain`. They reject `P3-Base` ? `P3-Edge-Retrain` with `ContractViolationError` before H1 aggregation, even with a valid rewired hash. Init, Neg, Batch and FullRetrain require `baseline_arm == "P3-Base"`.
   - Resulting `ArmRunRecord` preserves `arm = t1.arm`, `baseline_arm = t0.arm`, `graph_json_sha256 = t1.graph_json_sha256`, and `baseline_graph_sha256 = t0.graph_json_sha256`.
   - For direct consumption of Stream A's 5 real drift pairs (`P3-Init`, `P3-Neg`, `P3-Batch`, `P3-FullRetrain`, `P3-Edge-Retrain`), pass `required_arms=PAIR_ANALYSIS_ARMS` to `analyze_phase2_bundle`.
4. `fit_orthogonal_procrustes_fit_only(E_t0, E_t1, entity_ids, roles_source)`:
   - Resolves entity roles (`0=fit`, `1=cal`, `2=eval`) from `roles.json` (`role_by_hash`), dict, or array; verifies unsalted SHA-256(UTF-8) hash split (`0-7`/`8-b`/`c-f`) by default.
   - Fits centroids `ca`, `cb` and SVD orthogonal matrix `Q` **STRICTLY on `fit`-split anchor entities (`role == 0`)** — **ZERO `cal` or `eval` rows touch `Q`, `ca`, or `cb`**.
   - Checks `||Q^T Q - I||_max < 1e-6` and `| |det(Q)| - 1 | < 1e-6` (optional `proper_rotation_only=True` enforces `det(Q) = +1`).
   - Normalizes aligned rows to unit L2 norm and computes clamped cosine `delta[i] = max(0, 1 - cos(z_t0[i], z_t1[i]))`.
   - Emits deterministic `frame_id`, `alignment_verified=True`, `anchor_split="fit"`, `anchor_count`, `orthogonality_err`, and `det_q`.
5. `align_state_to_base_frame(base_ckpt, state_ckpt, roles_source)` aligns all 8 optional Phase 2b `2×2×2` states onto the single common `P3-Base` frame. `compute_balanced_2x2x2_anova` strictly fails closed if ANY cell lacks `alignment_verified=True`, disagrees on `frame_id`, or violates `max | ||z_i|| - 1 | < 1e-5`.

---

## 3. Hypotheses, Metrics, Baselines, Seeds, Splits, and Stop Conditions

| Hypothesis | Mechanism | Primary Metric(s) | Baseline / Comparison | `neg_mode` | Seeds & Epochs | Split & Bootstrap | Decision / Stop Rules (unchanged from `r2`/`r3`) |
|---|---|---|---|---|---|---|---|
| **H1 (Phase 1 obs)** | Shared edges, `d > u`, self-loops, `r_k` propagation (`6+/one`) | `mean_rho_shared_edge - mean_rho_matched_non_edge`, `Spearman(resid_6+_one, delta_r)` | Matched bucket non-edge/no-rel pairs (`seed=20261222`) | N/A (legacy E3 diagnostics) | Legacy E3 16 blocks (`0–7` fit, `8–11` cal, `12–15` eval) | `ego_cluster_boot_v1` (`C_max=50`, `B=4096`) + block boot | Support: diff `> 0.05` & CI excludes `0`; Refuted: diff in `[-0.02, 0.02]` & `|rho_s| < 0.10`; else `INCONCLUSIVE`. Observational only. |
| **H1 (Phase 2 `P3-Edge`)** | Degree-preserving rewire separating repeat/reciprocal/self-loop edges | Block-paired `delta(Edge-Base, Edge-Retrain) - delta(Base, FullRetrain)`, `gap_reduction_fraction`, Simpson decomposition (fixed G0 + post-rewire transitions) | `P3-Base` vs `P3-FullRetrain` on G0 (same `block_id`, same `pair_idx`) | **`edge_keyed`** | Cyclic `SEED_PAIRS`, `block_id` `0..3`, 400 ep, FP64 dim 64 | Exact paired permutation + Wilcoxon + exact `M^M` block boot (`M <= 4`) | `WN18RR_7320` only: `>=50%` gap drop or reversal cleared = `STRONG_SUPPORT`; `<10%` & reversal persists = `REFUTED_DIRECT_ROLE`; else `INCONCLUSIVE`. `WN18RR_1170` = `STRUCTURE_SENSITIVITY_ONLY`. `FACT_822` = `EXPLORATORY_ONLY`. |
| **H2 (two-step)** | `H2a` over-absorption of `(N, R)` vs `H2b` inter-bucket additive scale distortion | `AUROC`, `FPR`, `Sensitivity`, `Pinball(tau=0.95)` across `raw`, `resid`, `margin_add`, `margin_std` (IQR), `margin_mad`; `VIF`, `cond`, `partial Spearman`, `Diff_abs` | `D` vs `DNR` (fit-only ridge `lambda=1`; cal-only bucket offset & scale) | N/A (eval residuals) | Legacy E3 16 blocks | `0–7` fit × `role=0`, `8–11` cal × `role=1`, `12–15` eval × `role=2` | Hard invariant: within-bucket AUROC of `resid == margin_add == margin_std == margin_mad` within `1e-12`. |
| **H3 (`Init`)** | Embedding initialization (`init_seed`) | `M_Init(b)` (*non-additive median shift ratio*, NOT variance share) + `V_Init_marg(b)` + `Gamma_int(b)` | `P3-Init` vs `P3-Base` over `P3-FullRetrain` | **`edge_keyed`** | Cyclic `SEED_PAIRS`, `block_id` `0..3`, 400 ep, FP64 dim 64 | Paired block bootstrap across strata (`0-2`, `3-5`, `6+`, `d=u`, `d>u`, `6+_one`) | Support: (`M_Init >= 0.50` w/ CI low `> 0.30` or `M_0-2 - M_6+ > 0.15`) & paired CI dominates `Neg`/`Batch`. Refuted: `M_Init < 0.20` & `V_Init < 0.20` in all buckets. |
| **H4 (`Neg`)** | Negative sampling (`neg_seed`) | `M_Neg(b)` + `V_Neg_marg(b)` + `Gamma_int(b)` | `P3-Neg` vs `P3-Base` over `P3-FullRetrain` | **`edge_keyed`** | Cyclic `SEED_PAIRS`, `block_id` `0..3`, 400 ep, FP64 dim 64 | Paired block bootstrap across strata | Support: (`M_Neg >= 0.40` & dominates `all`) or dominates `d>u`/`6+_one`. Refuted: `M_Neg < 0.15` & `V_Neg < 0.15` in all buckets. |
| **H5 (`Batch`)** | SGD edge traversal order (`batch_seed`) | `M_Batch(b)` + `V_Batch_marg(b)` + `Gamma_int(b)` | `P3-Batch` vs `P3-Base` over `P3-FullRetrain` | **`edge_keyed`** | Cyclic `SEED_PAIRS`, `block_id` `0..3`, 400 ep, FP64 dim 64 | Paired block bootstrap across strata | Support: `M_Batch >= 0.30` (CI low `> 0`) & `M_Batch(d>u) - M_Batch(d=u) >= 0.10`. Refuted: `M_Batch < 0.10` & `V_Batch < 0.10` in all buckets. |
| **Phase 2b (opt)** | True orthogonal variance share | `eta_f^2(b) = SS_f / SS_total` (7 effects sum to `1.000`) | All 8 cells of `{0,1}^3` aligned to common `P3-Base` frame | **`edge_keyed`** | Same as above (+3 arms: `P3-InitNeg`, `P3-InitBatch`, `P3-NegBatch`) | Only triggered if `|Gamma_int| > 0.25` & owner approves | Fails closed on missing cell, `alignment_verified != True`, mismatched `frame_id`, non-unit-norm (`>= 1e-5`), or Parseval err `> 1e-8 * max(1, SS_total)`. |

### Structural Checkpoints (`r3` 9-tuple)
Order: `(target_edges, net_orig_triples_changed, affected_ids, affected_eval_ids, targets_changed_2hop, self_loops_removed, recip_pairs_split, repeat_to_norepeat_ids, repeat_to_norepeat_eval_ids)`

- `FACT_822`: `(671, 822, 1047, 268, 36, 429, 377, 653, 164)` · SHA `7415bd8e2f4bffc9cd893a47cc72a4abd5e6d7c64103d956a642def797087bd8`
- `WN18RR_1170`: `(472, 1170, 2340, 618, 12, 0, 1170, 2340, 618)` · SHA `b59b4740f655f6cad94b2478edc8ed7a108e8b81e833710591d8d952ce657583`
- `WN18RR_7320`: `(472, 7324, 9258, 2333, 30, 0, 7320, 9250, 2328)` · SHA `3fcf774320dccb5f70aa3052309acbcedacf00aeb10fb1a59e297ffcdbaddfcd`

### Fail-Closed Stop Conditions (`evaluate_stop_conditions` → `"NO-GO"` / `"GO"`)
There are **NO** hardcoded `parity=True` or `hash_mismatch=False` defaults. Any missing (`None`), `False`, or mismatched check immediately emits `decision="NO-GO"` and `stop_triggered=True`:
1. `NaN`/`Inf` in `E`, `R`, `delta`, or `loss`.
2. Any CUDA kernel launch `>= 1.5 s` (WDDM guard).
3. `parity_exact_bit_match` is `None` or `False` (Stream A parity evidence missing or failed).
4. `degree_conserved` is `None` or `False` (structural conservation missing or violated).
5. Mixed `neg_mode` or inclusion of `P3-ParityFixture` in H1–H5.
6. `manifest_hash_verified`, `specs_hash_verified`, or `graph_hash_verified` is `None` or `False`, or any record-level lineage mismatch.
7. Disk free `< 10 GB` (when reported).
8. `>= 2` consecutive fix rounds without progress.

### Zero-Fallback Lineage (`analyze_phase2_bundle` raises `ValueError`)
The following keyword arguments are **strictly required with NO defaults**:
- `manifest_sha256` (64-char lowercase hex)
- `specs_sha256` (64-char lowercase hex)
- `graph_json_sha256` (64-char lowercase hex)
- `git_commit` (7–40 lowercase hex chars; rejects `"UNSPECIFIED"`, `"unknown"`, empty)
- `created_at_utc` (timezone-aware ISO-8601; rejects naive timestamps, empty, and year `<= 1970`)

---

## 4. Minimal Integration Pattern (Stream A → Stream C)

```python
import sys
sys.path.insert(0, "research_notes/M2-EXT-P3")

from analysis_h1_h5.adapter import align_checkpoint_pair, load_checkpoint_npz
from analysis_h1_h5.contracts import PAIR_ANALYSIS_ARMS
from analysis_h1_h5.pipeline import analyze_phase2_bundle

records = []
for blk in (0, 1, 2, 3):
    for pair_idx in (0, 1, 2):
        for arm in PAIR_ANALYSIS_ARMS:
            baseline = "P3-Edge-Base" if arm == "P3-Edge-Retrain" else "P3-Base"
            c0 = load_checkpoint_npz(f"{baseline}_b{blk}_p{pair_idx}_t0.npz")
            c1 = load_checkpoint_npz(f"{arm}_b{blk}_p{pair_idx}_t1.npz")
            rec, _diag = align_checkpoint_pair(c0, c1, roles_json)
            records.append(rec)

report = analyze_phase2_bundle(
    dataset_variant="WN18RR_7320",  # canonical: "WN18RR_7320" | "WN18RR_1170" | "FACT_822"
    records=records,
    required_arms=PAIR_ANALYSIS_ARMS,
    expected_blocks=(0, 1, 2, 3),
    expected_pair_indices=(0, 1, 2),
    bucket_g0=bucket_g0,
    is_repeat_g0=is_repeat_g0,
    is_repeat_rewired=is_repeat_rewired,
    is_6plus_one=is_6plus_one,
    manifest_sha256=manifest_sha,
    specs_sha256=specs_sha,
    graph_json_sha256=graph_sha,
    git_commit=git_commit,
    created_at_utc=created_at_utc,
    parity_verified=True,
    expected_manifest_sha256=expected_manifest_sha,
    expected_specs_sha256=expected_specs_sha,
    expected_graph_json_sha256=expected_graph_sha,
    structural_graphs=structural_graphs,
)
```

---

## 5. Verification Command
```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; python -B -m unittest -v tests/test_p3_h1_h5_analysis.py
```
No Phase 2 outcomes have been executed; waiting on Stream A `p3_phase2_v1` outputs, cross-review sign-off, and owner GPU approval.
