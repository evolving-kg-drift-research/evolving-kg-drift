"""Input schema contracts, lineage validators, leakage guards, and structural invariants.

Canonical contract: ``p3_phase2_v1`` (Coordinated Fix Round 1/2 — Stream C / Stream A).
Aligned with:
- outputs/m2_ext_p3/phase0_20261222_r2/protocol.md (m2-ext-p3-phase0-prereg-v2)
- r3 draft ctx_9d465f6ce4d4 and final review ctx_b4b6d73cb745
- src/drift/crossfit.py (BUCKETS, degree_bucket)
- configs/schemas/experiment_manifest.schema.yaml (experiment_manifest_v1)
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import numpy as np

# ---------------------------------------------------------------------------
# Locked constants from p3_phase2_v1 / r2 / r3 (DO NOT tune based on eval)
# ---------------------------------------------------------------------------

PHASE2_SCHEMA_VERSION: str = "p3_phase2_v1"
PROTOCOL_REF_R2: str = "m2-ext-p3-phase0-prereg-v2"
PROTOCOL_REF_R3: str = "m2-ext-p3-r3-ctx_9d465f6ce4d4"
REVIEW_REF_R3: str = "ctx_b4b6d73cb745"

CANONICAL_DATASET_VARIANTS: tuple[str, ...] = ("WN18RR_7320", "WN18RR_1170", "FACT_822")
CANONICAL_BLOCK_IDS: tuple[int, ...] = (0, 1, 2, 3)

KGE_SEEDS: tuple[int, ...] = (13, 37, 101)
# Cyclic overlapping seed pairs: NOT 3 independent pair replicates!
SEED_PAIRS: tuple[tuple[int, int], ...] = ((13, 37), (37, 101), (101, 13))
SEED_PAIR_INDICES: tuple[int, ...] = (0, 1, 2)
SEED_PAIRS_OVERLAPPING: bool = True

BOOTSTRAP_SEED: int = 20261222
BOOTSTRAP_B: int = 4096
EGO_C_MAX: int = 50
MIN_BOOT_DEFINED_FRAC: float = 0.90
MIN_POSITIVE_CLUSTERS: int = 10
MIN_CAL_IDS_PER_BUCKET: int = 100
DENOM_EPS: float = 1e-6
SCALE_EPS: float = 1e-12
UNIT_NORM_TOL: float = 1e-5
ORTH_ERR_TOL: float = 1e-6
KERNEL_LIMIT_SECONDS: float = 1.5
MAX_FIX_ROUNDS: int = 2

DEGREE_BUCKETS: tuple[tuple[int, int], ...] = ((0, 2), (3, 5), (6, 10**9))
BUCKET_LABELS: tuple[str, ...] = ("0-2", "3-5", "6+")

# Block roles for legacy 16-block E3 H2 layout (pairs (0,1), ..., (14,15) never split)
E3_BLOCK_ROLES: tuple[int, ...] = (0,) * 8 + (1,) * 4 + (2,) * 4
ROLE_LABELS: tuple[str, ...] = ("fit", "cal", "eval")

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_GIT_COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")
_FORBIDDEN_PLACEHOLDERS = frozenset({"", "unspecified", "unknown", "none", "null", "n/a", "todo", "tbd"})

# Pinned reference SHA-256 digests from r2/r3 (for integration verification)
PINNED_SHA256: dict[str, str] = {
    "phase0_r2_protocol_md": "d67b5faf69f5865187cb2daebd1acf6cf85fcdb4a4e1af69864fc33b1fa11324",
    "phase0_r2_inventory_json": "21277cd2bd8181de7b0db6975b8c00c33d168bdc960c707d8e63260a103d818d",
    "phase0_r2_manifest_json": "1e8c0c2a2ff5cf46ce330cd8bb6a5e24f8ced32f82de97583a5efc8be5529806",
    "phase1_manifest_json": "4defef5608874ead02292ecee77224a20c467f981bfb0ec44f7f6d9c574a457e",
    "roles_json": "f60c20b5f6f91e7daf0624967a07cb58a085b61bd80a33a3fd3619b2d54701eb",
    "fact_822_rewired_g": "7415bd8e2f4bffc9cd893a47cc72a4abd5e6d7c64103d956a642def797087bd8",
    "wn18rr_1170_rewired_g": "b59b4740f655f6cad94b2478edc8ed7a108e8b81e833710591d8d952ce657583",
    "wn18rr_7320_rewired_g": "3fcf774320dccb5f70aa3052309acbcedacf00aeb10fb1a59e297ffcdbaddfcd",
}

# Locked rewired graph SHA-256 per canonical dataset_variant (from r3 / graphs_p3.py)
PINNED_REWIRED_GRAPH_SHA256: dict[str, str] = {
    "FACT_822": PINNED_SHA256["fact_822_rewired_g"],
    "WN18RR_1170": PINNED_SHA256["wn18rr_1170_rewired_g"],
    "WN18RR_7320": PINNED_SHA256["wn18rr_7320_rewired_g"],
}

# Arms trained on perturbed G0_rewire (vs base G0) in runner_p3.py build_plan_168
EDGE_PERTURBED_ARMS: frozenset[str] = frozenset({"P3-Edge-Base", "P3-Edge-Retrain"})
BASE_CONTROL_ARM: str = "P3-Base"
EDGE_BASE_ARM: str = "P3-Edge-Base"
EDGE_RETRAIN_ARM: str = "P3-Edge-Retrain"
# Dataset role counts from r3 (fit, cal, eval) keyed by KG name
EXPECTED_ROLE_COUNTS: dict[str, tuple[int, int, int]] = {
    "FACT": (5192, 2689, 2631),
    "WN18RR": (20213, 10100, 10246),
}

# Structural checkpoint tuples from r3:
# (target_edges, net_orig_triples_changed, affected_ids, affected_eval_ids,
#  targets_changed_2hop, self_loops_removed, recip_pairs_split,
#  repeat_to_norepeat_ids, repeat_to_norepeat_eval_ids)
STRUCTURAL_TUPLE_FIELDS: tuple[str, ...] = (
    "target_edges",
    "net_orig_triples_changed",
    "affected_ids",
    "affected_eval_ids",
    "targets_changed_2hop",
    "self_loops_removed",
    "recip_pairs_split",
    "repeat_to_norepeat_ids",
    "repeat_to_norepeat_eval_ids",
)

EXPECTED_STRUCTURAL_TUPLES: dict[str, tuple[int, ...]] = {
    "FACT_822": (671, 822, 1047, 268, 36, 429, 377, 653, 164),
    "WN18RR_1170": (472, 1170, 2340, 618, 12, 0, 1170, 2340, 618),
    "WN18RR_7320": (472, 7324, 9258, 2333, 30, 0, 7320, 9250, 2328),
}

# Canonical dataset role policy per p3_phase2_v1 / r3 (exact 3 names ONLY)
DATASET_ROLE_POLICY: dict[str, dict[str, Any]] = {
    "WN18RR_7320": {
        "kg": "WN18RR",
        "analysis_role": "PRIMARY_INTERVENTION",
        "gpu_training_allowed": True,
        "allow_r2_h1_thresholds": True,
        "allow_causal_replacement": True,
        "note": "Primary confirmatory H1 intervention per r2/r3; 4 blocks still insufficient for confirmation.",
    },
    "WN18RR_1170": {
        "kg": "WN18RR",
        "analysis_role": "STRUCTURE_SENSITIVITY_ONLY",
        "gpu_training_allowed": False,
        "allow_r2_h1_thresholds": False,
        "allow_causal_replacement": False,
        "note": "RAM structure-only control excluded from GPU training; never replaces WN18RR_7320.",
    },
    "FACT_822": {
        "kg": "FACT",
        "analysis_role": "EXPLORATORY_ONLY",
        "gpu_training_allowed": True,
        "allow_r2_h1_thresholds": False,
        "allow_causal_replacement": False,
        "note": (
            "FACT_822 changes self-loops, reciprocity, connectivity, and paths simultaneously; "
            "exploratory only, no standalone H1 pass/fail threshold, never apply WN18RR_7320 threshold, never pool."
        ),
    },
}

# Main Phase 2 factorial arms (all MUST use neg_mode='edge_keyed')
MAIN_ARMS: tuple[str, ...] = (
    "P3-Base",
    "P3-Init",
    "P3-Neg",
    "P3-Batch",
    "P3-FullRetrain",
    "P3-Edge-Base",
    "P3-Edge-Retrain",
)
# Real drift pairs formed directly from runner_p3.py's 7 models per (block_id, pair_idx):
#   (P3-Base -> Init/Neg/Batch/FullRetrain) and (P3-Edge-Base -> P3-Edge-Retrain)
PAIR_ANALYSIS_ARMS: tuple[str, ...] = (
    "P3-Init",
    "P3-Neg",
    "P3-Batch",
    "P3-FullRetrain",
    "P3-Edge-Retrain",
)
OPTIONAL_2B_ARMS: tuple[str, ...] = (
    "P3-InitNeg",
    "P3-InitBatch",
    "P3-NegBatch",
)
PARITY_FIXTURE_ARM: str = "P3-ParityFixture"
NEG_MODE_PRIMARY: str = "edge_keyed"
NEG_MODE_PARITY: str = "slot_indexed"

# Required fields for Stream A model-level p3_phase2_v1 checkpoint
REQUIRED_CHECKPOINT_FIELDS: tuple[str, ...] = (
    "schema_version",
    "dataset_variant",
    "arm",
    "block_id",
    "seed",
    "pair_idx",
    "seed_pair",
    "seed_role",
    "seed_pairs_overlapping",
    "neg_mode",
    "graph_json_sha256",
    "manifest_sha256",
    "specs_sha256",
    "git_commit",
    "created_at_utc",
    "parity_verified",
    "entity_ids",
    "E",
    "R",
)

# Canonical Stream C pair/drift-level record key fields
REQUIRED_PAIR_RECORD_KEYS: tuple[str, ...] = (
    "schema_version",
    "dataset_variant",
    "arm",
    "block_id",
    "pair_idx",
    "seed_pair",
    "seed_t0",
    "seed_t1",
    "seed_pairs_overlapping",
    "neg_mode",
    "epochs",
    "dim",
    "delta",
)

# Assumptions cross-checked with Stream A under p3_phase2_v1
ASSUMPTIONS_FOR_A_CROSSCHECK: tuple[dict[str, str], ...] = (
    {
        "id": "A-SCHEMA-01",
        "topic": "Stream A model-level p3_phase2_v1 checkpoint",
        "assumption": (
            "Each model checkpoint carries schema_version='p3_phase2_v1', canonical dataset_variant "
            "('WN18RR_7320' | 'WN18RR_1170' | 'FACT_822'), block_id in {0,1,2,3}, scalar seed, "
            "pair_idx in {0,1,2}, seed_pair=[s0,s1], seed_role in {'t0','t1'}, "
            "seed_pairs_overlapping=True, neg_mode='edge_keyed', sorted entity_ids, E, R, "
            "final_loss/loss_history, parity_verified, and full SHA-256/git/UTC lineage."
        ),
    },
    {
        "id": "A-SCHEMA-02",
        "topic": "Cyclic overlapping seed pairs",
        "assumption": (
            "pair_idx 0/1/2 map to cyclic pairs (13,37), (37,101), (101,13) with "
            "seed_pairs_overlapping=True; downstream statistics MUST NOT treat them as 3 "
            "independent pair replicates."
        ),
    },
    {
        "id": "A-SCHEMA-03",
        "topic": "Fit-only Orthogonal Procrustes alignment",
        "assumption": (
            "adapter.py fits centered Orthogonal Procrustes SVD strictly on fit-split anchor "
            "entities (role==0 from unsalted SHA-256 roles.json); zero cal/eval rows enter Q, "
            "ca, or cb. Unit-norm aligned embeddings satisfy ||z_arm - z_base||^2 == 2*delta."
        ),
    },
    {
        "id": "A-SCHEMA-04",
        "topic": "Canonical block_id 0..3 & non-confirmation",
        "assumption": (
            "Phase 2 uses integer block_id in {0, 1, 2, 3} (distinct from legacy E3 H2 blocks "
            "0..15). n_blocks <= 4 ALWAYS flags four_blocks_insufficient_for_confirmation=True "
            "and confirmation_allowed=False."
        ),
    },
    {
        "id": "A-SCHEMA-05",
        "topic": "Dataset exclusion & hash contract",
        "assumption": (
            "WN18RR_1170 is RAM structure-only control (excluded from GPU training); FACT_822 is "
            "exploratory only; WN18RR_7320 is primary. graph_json_sha256 uses compact sorted UTF-8 "
            "JSON triples without BOM/newline."
        ),
    },
    {
        "id": "A-SCHEMA-06",
        "topic": "Zero-fallback lineage & dependency boundary",
        "assumption": (
            "manifest_sha256, specs_sha256, graph_json_sha256, git_commit, and TZ-aware ISO-8601 "
            "created_at_utc are strictly required with zero fallback defaults. Analysis package "
            "uses stdlib + NumPy only (no SciPy/PyArrow/PyTorch/CUDA)."
        ),
    },
)


class ContractViolationError(ValueError):
    """Raised when an analysis input fails a hard p3_phase2_v1 / r2 / r3 invariant."""


def validate_dataset_variant(dataset_variant: str) -> str:
    """Fail-closed validation against the exact 3 canonical p3_phase2_v1 dataset variants."""
    if not isinstance(dataset_variant, str) or dataset_variant not in DATASET_ROLE_POLICY:
        raise ContractViolationError(
            f"Unknown or non-canonical dataset_variant {dataset_variant!r}; "
            f"expected one of {CANONICAL_DATASET_VARIANTS}"
        )
    return dataset_variant


def validate_sha256_hex(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ContractViolationError(f"Missing or non-string {field_name}: {value!r}")
    norm = value.strip().lower()
    if norm in _FORBIDDEN_PLACEHOLDERS or not _SHA256_RE.match(norm):
        raise ContractViolationError(
            f"Invalid {field_name} {value!r}: expected 64-char lowercase hex SHA-256"
        )
    return norm


def validate_git_commit(value: Any) -> str:
    if not isinstance(value, str):
        raise ContractViolationError(f"Missing or non-string git_commit: {value!r}")
    norm = value.strip().lower()
    if norm in _FORBIDDEN_PLACEHOLDERS or not _GIT_COMMIT_RE.match(norm):
        raise ContractViolationError(
            f"Invalid git_commit {value!r}: expected 7..40 hex chars (no placeholder)"
        )
    return norm


def validate_created_at_utc(value: Any) -> str:
    """Require strict timezone-aware ISO-8601 timestamp with year > 1970."""
    if not isinstance(value, str):
        raise ContractViolationError(f"Missing or non-string created_at_utc: {value!r}")
    s = value.strip()
    if s.lower() in _FORBIDDEN_PLACEHOLDERS:
        raise ContractViolationError(f"Placeholder created_at_utc forbidden: {value!r}")
    iso = s[:-1] + "+00:00" if s.endswith("Z") else s
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError as exc:
        raise ContractViolationError(f"Invalid ISO-8601 created_at_utc {value!r}: {exc}") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ContractViolationError(f"created_at_utc must be timezone-aware: {value!r}")
    if dt.year <= 1970:
        raise ContractViolationError(
            f"Epoch/1970 fallback created_at_utc forbidden: {value!r}"
        )
    return s


def validate_lineage(
    *,
    manifest_sha256: Any,
    specs_sha256: Any,
    graph_json_sha256: Any,
    git_commit: Any,
    created_at_utc: Any,
) -> dict[str, str]:
    """Fail-closed validation of all required lineage fields (zero fallback defaults)."""
    return {
        "manifest_sha256": validate_sha256_hex(manifest_sha256, "manifest_sha256"),
        "specs_sha256": validate_sha256_hex(specs_sha256, "specs_sha256"),
        "graph_json_sha256": validate_sha256_hex(graph_json_sha256, "graph_json_sha256"),
        "git_commit": validate_git_commit(git_commit),
        "created_at_utc": validate_created_at_utc(created_at_utc),
    }


def degree_bucket_index(degree: int) -> int:
    for idx, (lo, hi) in enumerate(DEGREE_BUCKETS):
        if lo <= degree <= hi:
            return idx
    raise ContractViolationError(f"degree {degree} outside registered buckets {DEGREE_BUCKETS}")


def sha256_utf8_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def expected_entity_role(entity_id: str) -> int:
    """Deterministic unsalted SHA-256(entity_id UTF-8) role: 0-7 fit, 8-b cal, c-f eval."""
    first = sha256_utf8_hex(entity_id)[0]
    if first < "8":
        return 0
    if first < "c":
        return 1
    return 2


def graph_json_sha256(triples: Iterable[tuple[str, str, str]]) -> str:
    """Canonical r3 H(g): compact sorted JSON UTF-8 triples, no BOM/newline."""
    payload = json.dumps(
        sorted(triples),
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _pair_key(q: tuple[str, str, str]) -> tuple[str, str]:
    return (q[0], q[2]) if q[0] <= q[2] else (q[2], q[0])


def _vertices(g: set[tuple[str, str, str]]) -> set[str]:
    return {v for q in g for v in (q[0], q[2])}


def _touching(g: set[tuple[str, str, str]], protected: set[str]) -> set[tuple[str, str, str]]:
    return {q for q in g if q[0] in protected or q[2] in protected}


def _recip_pairs(g: set[tuple[str, str, str]]) -> set[tuple[str, str, str]]:
    return {q for q in g if q[0] < q[2] and (q[2], q[1], q[0]) in g}


def _self_loops(g: set[tuple[str, str, str]]) -> set[tuple[str, str, str]]:
    return {q for q in g if q[0] == q[2]}


def _undir_multiset(g: set[tuple[str, str, str]]) -> Counter[tuple[str, str]]:
    return Counter(_pair_key(q) for q in g)


def _repeat_entities(g: set[tuple[str, str, str]]) -> set[str]:
    counts = _undir_multiset(g)
    return {v for z, n in counts.items() if n > 1 or z[0] == z[1] for v in z}


def _two_hop(neighbors: Mapping[str, set[str]], node: str) -> set[str]:
    out: set[str] = set()
    for x in neighbors.get(node, ()):
        out.update(neighbors.get(x, ()))
    out.difference_update(neighbors.get(node, ()))
    out.discard(node)
    return out


def compute_structural_audit(
    orig_triples: Iterable[tuple[str, str, str]],
    rewired_triples: Iterable[tuple[str, str, str]],
    protected_targets: Iterable[str],
    eval_entities: Iterable[str],
) -> dict[str, Any]:
    """Verify r3 structural invariants between G0 and G0_rewire and return the 9-tuple."""
    s = set(orig_triples)
    g = set(rewired_triples)
    p = set(protected_targets)
    ev = set(eval_entities)

    errors: list[str] = []
    if len(s) != len(g):
        errors.append(f"edge_count_changed:{len(s)}->{len(g)}")

    t_orig = _touching(s, p)
    t_new = _touching(g, p)
    if t_orig != t_new:
        errors.append("protected_target_incident_edges_changed")

    l_orig, l_new = _self_loops(s), _self_loops(g)
    if not (l_new <= l_orig):
        errors.append("new_self_loop_created")

    p_orig, p_new = _recip_pairs(s), _recip_pairs(g)
    if not (p_new <= p_orig):
        errors.append("new_reciprocal_pair_created")

    removed = s - g
    added = g - s
    for pos in (0, 2):
        c_rem = Counter((q[pos], q[1]) for q in removed)
        c_add = Counter((q[pos], q[1]) for q in added)
        if c_rem != c_add:
            errors.append(f"degree_by_relation_mismatch_pos_{pos}")

    a_orig, a_new = _undir_multiset(s), _undir_multiset(g)
    for q in added:
        pk = _pair_key(q)
        if a_orig[pk] != 0 or a_new[pk] != 1:
            errors.append(f"dyad_collision_or_duplicate_on_added_edge:{q}")
            break

    def _neighbors(triples: set[tuple[str, str, str]]) -> dict[str, set[str]]:
        adj: dict[str, set[str]] = defaultdict(set)
        for u, _, v in triples:
            adj[u].add(v)
            adj[v].add(u)
        return adj

    n_orig, n_new = _neighbors(s), _neighbors(g)
    n1_violations = [v for v in p if n_orig.get(v, set()) != n_new.get(v, set())]
    if n1_violations:
        errors.append(f"protected_n1_changed:{len(n1_violations)}")

    affected_rem = _vertices(removed)
    affected_add = _vertices(added)
    if affected_rem != affected_add:
        errors.append("affected_vertices_asymmetric")
    if affected_rem & p:
        errors.append("protected_target_in_affected_ids")

    r_orig, r_new = _repeat_entities(s), _repeat_entities(g)
    if not (r_new <= r_orig):
        errors.append("new_repeat_entity_created")
    resolved = r_orig - r_new

    changed_2hop = sum(_two_hop(n_orig, v) != _two_hop(n_new, v) for v in p)
    struct_tuple = (
        len(t_orig),
        len(removed),
        len(affected_rem),
        len(affected_rem & ev),
        changed_2hop,
        len(l_orig - l_new),
        len(p_orig - p_new),
        len(resolved),
        len(resolved & ev),
    )
    return {
        "valid": not errors,
        "errors": errors,
        "tuple": struct_tuple,
        "named": dict(zip(STRUCTURAL_TUPLE_FIELDS, struct_tuple, strict=True)),
        "orig_sha256": graph_json_sha256(s),
        "rewired_sha256": graph_json_sha256(g),
        "repeat_orig_count": len(r_orig),
        "repeat_new_count": len(r_new),
        "n1_preserved_note": "Preserving N1 does not rule out 2-hop or relation-vector propagation.",
        "scientific_certification": False,
    }


def validate_structural_checkpoint(
    dataset_variant: str,
    audit: Mapping[str, Any],
    *,
    require_pinned_sha: bool = False,
    pinned_sha: str | None = None,
) -> None:
    """Fail-closed check against r3 structural tuple and optional graph SHA-256."""
    variant = validate_dataset_variant(dataset_variant)
    if not audit.get("valid", False):
        raise ContractViolationError(f"Structural invariants failed for {variant}: {audit.get('errors')}")
    want = EXPECTED_STRUCTURAL_TUPLES[variant]
    got = tuple(audit["tuple"])
    if got != want:
        raise ContractViolationError(
            f"Structural tuple mismatch for {variant}: got {got}, expected {want}"
        )
    if require_pinned_sha:
        if pinned_sha is None:
            raise ContractViolationError("pinned_sha must be provided when require_pinned_sha=True")
        if audit.get("rewired_sha256") != pinned_sha:
            raise ContractViolationError(
                f"Rewired graph SHA mismatch for {variant}: "
                f"got {audit.get('rewired_sha256')}, expected {pinned_sha}"
            )


def validate_role_assignment(
    entity_ids: Sequence[str],
    roles: Sequence[int],
    *,
    dataset_variant: str | None = None,
    enforce_expected_counts: bool = False,
) -> dict[str, Any]:
    """Fail-closed check that entity roles match unsalted SHA-256(UTF-8) 0-7/8-b/c-f."""
    if len(entity_ids) != len(roles):
        raise ContractViolationError(f"entity_ids len {len(entity_ids)} != roles len {len(roles)}")
    if len(set(entity_ids)) != len(entity_ids):
        raise ContractViolationError("Duplicate entity_id detected")
    if list(entity_ids) != sorted(entity_ids):
        raise ContractViolationError("entity_ids must be strictly sorted")

    mismatches: list[str] = []
    seen_hashes: set[str] = set()
    counts = [0, 0, 0]
    for eid, role in zip(entity_ids, roles, strict=True):
        h = sha256_utf8_hex(eid)
        if h in seen_hashes:
            raise ContractViolationError(f"SHA-256 hash collision for entity {eid!r}")
        seen_hashes.add(h)
        exp = 0 if h[0] < "8" else 1 if h[0] < "c" else 2
        if role not in (0, 1, 2):
            raise ContractViolationError(f"Invalid role {role!r} for entity {eid!r}")
        if int(role) != exp:
            mismatches.append(f"{eid}:got={role},exp={exp}")
        counts[int(role)] += 1

    if mismatches:
        sample = ", ".join(mismatches[:5])
        raise ContractViolationError(f"Entity role hash mismatch ({len(mismatches)} total): {sample}")

    if enforce_expected_counts:
        if dataset_variant is None:
            raise ContractViolationError("dataset_variant required when enforce_expected_counts=True")
        variant = validate_dataset_variant(dataset_variant)
        kg = DATASET_ROLE_POLICY[variant]["kg"]
        want = list(EXPECTED_ROLE_COUNTS[kg])
        if counts != want:
            raise ContractViolationError(
                f"Role counts mismatch for {variant} ({kg}): got {counts}, expected {want}"
            )

    return {"valid": True, "counts": tuple(counts), "n_entities": len(entity_ids)}


def validate_block_roles(block_roles: Sequence[int], *, require_e3_16: bool = True) -> None:
    """Validate 16-block split 0-7 fit / 8-11 cal / 12-15 eval with unsplit block pairs."""
    br = tuple(int(x) for x in block_roles)
    if any(x not in (0, 1, 2) for x in br):
        raise ContractViolationError(f"block_roles contains invalid values: {br}")
    if len(br) % 2 != 0:
        raise ContractViolationError(f"block_roles length must be even to preserve pairs, got {len(br)}")
    for i in range(0, len(br), 2):
        if br[i] != br[i + 1]:
            raise ContractViolationError(
                f"Checkpoint block pair ({i}, {i + 1}) is split across roles: {br[i]} vs {br[i + 1]}"
            )
    if require_e3_16 and br != E3_BLOCK_ROLES:
        raise ContractViolationError(f"block_roles mismatch: got {br}, expected {E3_BLOCK_ROLES}")


def validate_no_cross_role_leakage(
    fit_block_indices: Sequence[int],
    cal_block_indices: Sequence[int],
    eval_block_indices: Sequence[int],
    fit_entity_roles: Sequence[int],
    cal_entity_roles: Sequence[int],
    eval_entity_roles: Sequence[int],
) -> None:
    """Fail-closed guard verifying strictly disjoint fit/cal/eval blocks and entity roles."""
    fb, cb, eb = set(fit_block_indices), set(cal_block_indices), set(eval_block_indices)
    if (fb & cb) or (fb & eb) or (cb & eb):
        raise ContractViolationError("Block leakage detected: fit/cal/eval block indices overlap")
    if not fb or not cb or not eb:
        raise ContractViolationError("Empty fit, cal, or eval block split")
    if any(int(r) != 0 for r in fit_entity_roles):
        raise ContractViolationError("Entity role leakage in fit set (expected role=0)")
    if any(int(r) != 1 for r in cal_entity_roles):
        raise ContractViolationError("Entity role leakage in cal set (expected role=1)")
    if any(int(r) != 2 for r in eval_entity_roles):
        raise ContractViolationError("Entity role leakage in eval set (expected role=2)")


def validate_neg_mode_pair(arm_a: str, neg_mode_a: str, arm_b: str, neg_mode_b: str) -> None:
    """MAJ-P0-03: Refuse any cross-neg_mode comparison and block P3-ParityFixture in H1-H5."""
    if arm_a == PARITY_FIXTURE_ARM or arm_b == PARITY_FIXTURE_ARM:
        raise ContractViolationError(
            f"{PARITY_FIXTURE_ARM} ({NEG_MODE_PARITY}) is technical parity-only and forbidden in H1-H5 comparisons"
        )
    if neg_mode_a != NEG_MODE_PRIMARY or neg_mode_b != NEG_MODE_PRIMARY:
        raise ContractViolationError(
            f"Invalid neg_mode for scientific comparison ({arm_a}:{neg_mode_a} vs {arm_b}:{neg_mode_b}); "
            f"all main arms must be '{NEG_MODE_PRIMARY}'"
        )


@dataclass(frozen=True)
class ArmRunRecord:
    """Canonical Stream C pair/drift-level record for ``p3_phase2_v1``.

    Indexed by ``(dataset_variant, arm, block_id, pair_idx)``.
    Preserves cyclic overlapping ``seed_pair=(seed_t0, seed_t1)`` and
    ``seed_pairs_overlapping=True`` (never treated as 3 independent pair replicates).
    """

    dataset_variant: str
    arm: str
    block_id: int
    pair_idx: int
    seed_pair: tuple[int, int]
    seed_t0: int
    seed_t1: int
    neg_mode: str
    epochs: int
    dim: int
    delta: np.ndarray
    schema_version: str = PHASE2_SCHEMA_VERSION
    seed_pairs_overlapping: bool = True
    alignment_verified: bool = False
    frame_id: str | None = None
    anchor_split: str | None = None
    anchor_count: int | None = None
    orthogonality_err: float | None = None
    graph_json_sha256: str | None = None
    baseline_arm: str | None = None
    baseline_graph_sha256: str | None = None
    manifest_sha256: str | None = None
    specs_sha256: str | None = None
    git_commit: str | None = None
    created_at_utc: str | None = None
    parity_verified: bool | None = None
    z_aligned_unit: np.ndarray | None = None
    kernel_max_seconds: float | None = None
    training_loss_finite: bool = True
    metadata: Mapping[str, Any] = field(default_factory=dict)


PairDriftRecord = ArmRunRecord


def validate_arm_records(
    records: Sequence[ArmRunRecord],
    *,
    expected_blocks: Sequence[int] = CANONICAL_BLOCK_IDS,
    expected_pair_indices: Sequence[int] = SEED_PAIR_INDICES,
    required_arms: Sequence[str] = MAIN_ARMS,
    n_entities: int | None = None,
    allow_optional_2b: bool = True,
    enforce_canonical_blocks: bool = True,
    enforce_canonical_seed_pairs: bool = True,
) -> dict[str, Any]:
    """Fail-closed matrix validator for canonical ``p3_phase2_v1`` pair/drift records."""
    if not records:
        raise ContractViolationError("No ArmRunRecord entries supplied")

    allowed_arms = set(required_arms) | (set(OPTIONAL_2B_ARMS) if allow_optional_2b else set())
    by_key: dict[tuple[str, str, int, int], ArmRunRecord] = {}
    variants: set[str] = set()
    stop_triggers: list[str] = []

    for rec in records:
        if rec.schema_version != PHASE2_SCHEMA_VERSION:
            raise ContractViolationError(
                f"schema_version violation: got {rec.schema_version!r}, expected {PHASE2_SCHEMA_VERSION!r}"
            )
        variant = validate_dataset_variant(rec.dataset_variant)
        variants.add(variant)
        if not isinstance(rec.block_id, int) or isinstance(rec.block_id, bool):
            raise ContractViolationError(f"block_id must be int, got {rec.block_id!r}")
        if enforce_canonical_blocks and rec.block_id not in CANONICAL_BLOCK_IDS:
            raise ContractViolationError(
                f"block_id {rec.block_id!r} outside canonical {CANONICAL_BLOCK_IDS}"
            )
        if not isinstance(rec.pair_idx, int) or isinstance(rec.pair_idx, bool) or rec.pair_idx not in SEED_PAIR_INDICES:
            raise ContractViolationError(f"pair_idx must be int in {SEED_PAIR_INDICES}, got {rec.pair_idx!r}")
        if not isinstance(rec.seed_pair, tuple) or len(rec.seed_pair) != 2:
            raise ContractViolationError(f"seed_pair must be 2-tuple of ints, got {rec.seed_pair!r}")
        s0, s1 = rec.seed_pair
        if (
            not isinstance(s0, int)
            or isinstance(s0, bool)
            or not isinstance(s1, int)
            or isinstance(s1, bool)
            or s0 == s1
        ):
            raise ContractViolationError(f"Invalid seed_pair {rec.seed_pair!r}")
        if rec.seed_t0 != s0 or rec.seed_t1 != s1:
            raise ContractViolationError(
                f"seed_t0/seed_t1 ({rec.seed_t0}, {rec.seed_t1}) != seed_pair {rec.seed_pair}"
            )
        if enforce_canonical_seed_pairs and rec.seed_pair != SEED_PAIRS[rec.pair_idx]:
            raise ContractViolationError(
                f"pair_idx={rec.pair_idx} expects cyclic seed_pair {SEED_PAIRS[rec.pair_idx]}, "
                f"got {rec.seed_pair}"
            )
        if rec.seed_pairs_overlapping is not True:
            raise ContractViolationError(
                "seed_pairs_overlapping must be True for cyclic overlapping p3_phase2_v1 seed pairs"
            )
        if rec.arm == PARITY_FIXTURE_ARM:
            raise ContractViolationError(
                f"{PARITY_FIXTURE_ARM} cannot be included in the H1-H5 analysis matrix"
            )
        if rec.arm not in allowed_arms:
            raise ContractViolationError(f"Unexpected arm {rec.arm!r}")
        if rec.arm in PAIR_ANALYSIS_ARMS:
            expected_baseline = EDGE_BASE_ARM if rec.arm == EDGE_RETRAIN_ARM else BASE_CONTROL_ARM
            if rec.baseline_arm != expected_baseline:
                raise ContractViolationError(
                    f"{rec.arm} requires baseline_arm={expected_baseline!r}, got {rec.baseline_arm!r}"
                )
        if rec.neg_mode != NEG_MODE_PRIMARY:
            raise ContractViolationError(
                f"neg_mode violation in {rec.arm} block={rec.block_id} pair_idx={rec.pair_idx}: "
                f"got {rec.neg_mode!r}, expected {NEG_MODE_PRIMARY!r}"
            )
        key = (variant, rec.arm, rec.block_id, rec.pair_idx)
        if key in by_key:
            raise ContractViolationError(f"Duplicate pair record for key={key}")
        delta = np.asarray(rec.delta, dtype=np.float64)
        if delta.ndim != 1:
            raise ContractViolationError(f"delta must be 1D for key={key}, got shape {delta.shape}")
        if n_entities is not None and delta.shape[0] != n_entities:
            raise ContractViolationError(
                f"delta length {delta.shape[0]} != expected n_entities {n_entities} for key={key}"
            )
        if not np.all(np.isfinite(delta)):
            stop_triggers.append(f"NON_FINITE_DELTA:{key}")
        if not rec.training_loss_finite:
            stop_triggers.append(f"NON_FINITE_LOSS:{key}")
        if rec.kernel_max_seconds is not None and (
            not math.isfinite(rec.kernel_max_seconds) or rec.kernel_max_seconds >= KERNEL_LIMIT_SECONDS
        ):
            stop_triggers.append(f"KERNEL_TIME_LIMIT:{key}:{rec.kernel_max_seconds}")
        if rec.z_aligned_unit is not None:
            z = np.asarray(rec.z_aligned_unit, dtype=np.float64)
            if z.ndim != 2 or z.shape[0] != delta.shape[0]:
                raise ContractViolationError(f"z_aligned_unit shape mismatch for key={key}: {z.shape}")
            if not np.all(np.isfinite(z)):
                stop_triggers.append(f"NON_FINITE_EMBEDDING:{key}")
        by_key[key] = rec

    if len(variants) != 1:
        raise ContractViolationError(
            f"Cross-dataset pooling forbidden: got multiple dataset_variants {sorted(variants)}"
        )
    variant = next(iter(variants))

    exp_blocks = [int(x) for x in expected_blocks]
    exp_pairs = [int(p) for p in expected_pair_indices]
    if enforce_canonical_blocks and any(b not in CANONICAL_BLOCK_IDS for b in exp_blocks):
        raise ContractViolationError(f"expected_blocks must be subset of {CANONICAL_BLOCK_IDS}, got {exp_blocks}")
    missing: list[tuple[str, int, int]] = []
    for arm in required_arms:
        for blk in exp_blocks:
            for pidx in exp_pairs:
                if (variant, arm, blk, pidx) not in by_key:
                    missing.append((arm, blk, pidx))
    if missing:
        sample = ", ".join(str(x) for x in missing[:8])
        raise ContractViolationError(
            f"Missing required (arm, block_id, pair_idx) entries ({len(missing)} total): {sample}"
        )

    # Verify seed_pair consistency across arms within each (block_id, pair_idx)
    pair_errors: list[str] = []
    for blk in exp_blocks:
        for pidx in exp_pairs:
            ref_rec = by_key.get((variant, required_arms[0], blk, pidx))
            if ref_rec is None:
                continue
            ref_pair = ref_rec.seed_pair
            for arm_name in allowed_arms:
                rec = by_key.get((variant, arm_name, blk, pidx))
                if rec is not None and rec.seed_pair != ref_pair:
                    pair_errors.append(
                        f"{arm_name} blk={blk} pair_idx={pidx}: seed_pair {rec.seed_pair} != {ref_pair}"
                    )
    if pair_errors:
        raise ContractViolationError("Seed-pair mismatch across arms: " + "; ".join(pair_errors[:6]))

    if stop_triggers:
        raise ContractViolationError(
            f"Hard stop condition triggered ({len(stop_triggers)}): " + "; ".join(stop_triggers[:6])
        )

    has_2b = all(
        (variant, arm, blk, pidx) in by_key
        for arm in OPTIONAL_2B_ARMS
        for blk in exp_blocks
        for pidx in exp_pairs
    )
    return {
        "valid": True,
        "schema_version": PHASE2_SCHEMA_VERSION,
        "dataset_variant": variant,
        "policy": dict(DATASET_ROLE_POLICY[variant]),
        "n_blocks": len(exp_blocks),
        "n_pairs": len(exp_pairs),
        "seed_pairs": [SEED_PAIRS[p] if p < len(SEED_PAIRS) else None for p in exp_pairs],
        "seed_pairs_overlapping": True,
        "independent_pair_replicates": False,
        "n_records": len(by_key),
        "has_full_2x2x2": has_2b,
        "four_blocks_insufficient_for_confirmation": len(exp_blocks) <= 4,
        "confirmation_allowed": False,
        "indexed": by_key,
    }


def build_manifest_envelope(
    *,
    experiment_id: str,
    git_commit: str,
    dirty_state: bool,
    input_hashes: Mapping[str, str],
    artifact_hashes: Mapping[str, str],
    actor_or_runner: str,
    timestamp_iso: str,
    python_version: str,
    os_name: str,
    cpu_info: str,
    ram_info: str,
    seed: int | None = BOOTSTRAP_SEED,
    access_state: str = "dev",
) -> dict[str, Any]:
    """Build manifest dict conforming to configs/schemas/experiment_manifest.schema.yaml."""
    if access_state not in ("dev", "locked"):
        raise ContractViolationError(f"Invalid access_state {access_state!r}")
    commit_clean = validate_git_commit(git_commit)
    ts_clean = validate_created_at_utc(timestamp_iso)
    required_input_keys = (
        "data_hash",
        "snapshot_hash",
        "query_hash",
        "entity_map_hash",
        "relation_map_hash",
        "config_hash",
    )
    missing = [k for k in required_input_keys if not input_hashes.get(k)]
    if missing:
        raise ContractViolationError(f"Manifest missing required input hashes: {missing}")
    return {
        "schema_version": "experiment_manifest_v1",
        "experiment_id": experiment_id,
        "protocol_version": f"{PHASE2_SCHEMA_VERSION}+{PROTOCOL_REF_R2}+{PROTOCOL_REF_R3}",
        "git": {"commit": commit_clean, "dirty_state": bool(dirty_state)},
        "inputs": dict(input_hashes),
        "seed": seed,
        "environment": {"python": python_version, "os": os_name},
        "hardware": {"cpu": cpu_info, "ram": ram_info},
        "artifacts": {"hashes": dict(artifact_hashes)},
        "access": {
            "state": access_state,
            "timestamp": ts_clean,
            "actor_or_runner": actor_or_runner,
        },
    }
