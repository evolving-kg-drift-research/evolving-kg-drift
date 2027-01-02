"""Pure-NumPy adapter for Stream A ``p3_phase2_v1`` checkpoints -> Stream C H1-H5 records.

Enforces:
- Strict ``p3_phase2_v1`` schema, canonical ``dataset_variant``, ``block_id`` in {0,1,2,3},
  cyclic overlapping ``seed_pair``, ``neg_mode='edge_keyed'``, sorted ``entity_ids``,
  and matching lineage between ``t0`` and ``t1`` checkpoints.
- Centered Orthogonal Procrustes SVD alignment fitted STRICTLY on ``fit``-split anchor
  entities (``role == 0``; ZERO ``cal`` or ``eval`` entities ever enter ``Q``, ``ca``, ``cb``).
- Exact orthogonality check (``||Q^T Q - I||_max < 1e-6``) and proper handling of ``det(Q)``.
- Deterministic ``frame_id`` and explicit ``alignment_verified=True`` metadata.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from .contracts import (
    BASE_CONTROL_ARM,
    CANONICAL_BLOCK_IDS,
    EDGE_BASE_ARM,
    EDGE_PERTURBED_ARMS,
    EDGE_RETRAIN_ARM,
    MAIN_ARMS,
    NEG_MODE_PRIMARY,
    OPTIONAL_2B_ARMS,
    ORTH_ERR_TOL,
    PARITY_FIXTURE_ARM,
    PHASE2_SCHEMA_VERSION,
    PINNED_REWIRED_GRAPH_SHA256,
    SCALE_EPS,
    SEED_PAIR_INDICES,
    SEED_PAIRS,
    ArmRunRecord,
    ContractViolationError,
    expected_entity_role,
    sha256_utf8_hex,
    validate_dataset_variant,
    validate_lineage,
    validate_sha256_hex,
)


def _as_scalar_int(val: Any, name: str) -> int:
    if isinstance(val, np.ndarray):
        if val.ndim == 0:
            val = val.item()
        elif val.size == 1:
            val = val.reshape(()).item()
        else:
            raise ContractViolationError(f"{name} must be scalar int, got shape {val.shape}")
    if isinstance(val, (bool, np.bool_)) or not isinstance(val, (int, np.integer)):
        raise ContractViolationError(f"{name} must be int, got {val!r} ({type(val).__name__})")
    return int(val)


def _as_scalar_bool(val: Any, name: str) -> bool:
    if isinstance(val, np.ndarray):
        if val.ndim == 0:
            val = val.item()
        elif val.size == 1:
            val = val.reshape(()).item()
        else:
            raise ContractViolationError(f"{name} must be scalar bool, got shape {val.shape}")
    if not isinstance(val, (bool, np.bool_)):
        raise ContractViolationError(f"{name} must be bool, got {val!r} ({type(val).__name__})")
    return bool(val)


def _as_scalar_str(val: Any, name: str) -> str:
    if isinstance(val, np.ndarray):
        if val.ndim == 0:
            val = val.item()
        elif val.size == 1:
            val = val.reshape(()).item()
        else:
            raise ContractViolationError(f"{name} must be scalar str, got shape {val.shape}")
    if isinstance(val, bytes):
        val = val.decode("utf-8")
    if not isinstance(val, str):
        raise ContractViolationError(f"{name} must be str, got {val!r} ({type(val).__name__})")
    return val


def _as_seed_pair(val: Any) -> tuple[int, int]:
    if isinstance(val, np.ndarray):
        val = val.tolist()
    if not isinstance(val, (list, tuple)) or len(val) != 2:
        raise ContractViolationError(f"seed_pair must have length 2, got {val!r}")
    s0 = _as_scalar_int(val[0], "seed_pair[0]")
    s1 = _as_scalar_int(val[1], "seed_pair[1]")
    if s0 == s1:
        raise ContractViolationError(f"seed_pair entries must differ, got ({s0}, {s1})")
    return (s0, s1)


def _as_entity_ids(val: Any) -> tuple[str, ...]:
    if isinstance(val, np.ndarray):
        raw_list = val.tolist()
    elif isinstance(val, (list, tuple)):
        raw_list = list(val)
    else:
        raise ContractViolationError(f"entity_ids must be 1D sequence, got {type(val).__name__}")
    out: list[str] = []
    for item in raw_list:
        if isinstance(item, bytes):
            item = item.decode("utf-8")
        if not isinstance(item, str) or not item:
            raise ContractViolationError(f"Invalid entity_id entry: {item!r}")
        out.append(item)
    if len(set(out)) != len(out):
        raise ContractViolationError("Duplicate entries in checkpoint entity_ids")
    if out != sorted(out):
        raise ContractViolationError("Checkpoint entity_ids must be strictly sorted")
    return tuple(out)


def _parse_json_no_duplicate_keys(text: str, path: Path) -> Any:
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                raise ContractViolationError(f"Duplicate JSON key {k!r} inside metadata file {path}")
            obj[k] = v
        return obj

    def _reject_const(token: str) -> Any:
        raise ContractViolationError(f"Invalid JSON constant {token!r} in metadata file {path}")

    return json.loads(text, object_pairs_hook=_hook, parse_constant=_reject_const)


def _normalize_metadata_value(val: Any) -> Any:
    """Canonicalize NPZ/JSON values for strict overlapping-key equality checks."""
    if isinstance(val, np.ndarray):
        if val.ndim == 0:
            return _normalize_metadata_value(val.item())
        return [_normalize_metadata_value(x) for x in val.tolist()]
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        f = float(val)
        if not math.isfinite(f):
            raise ContractViolationError(f"Non-finite float in metadata comparison: {val!r}")
        return f
    if isinstance(val, bytes):
        return val.decode("utf-8")
    if isinstance(val, (list, tuple)):
        return [_normalize_metadata_value(x) for x in val]
    if isinstance(val, Mapping):
        return {str(k): _normalize_metadata_value(v) for k, v in val.items()}
    return val


def _metadata_values_equal(a: Any, b: Any) -> bool:
    """Exact equality preserving bool vs int distinction (True != 1)."""
    na = _normalize_metadata_value(a)
    nb = _normalize_metadata_value(b)
    if isinstance(na, bool) != isinstance(nb, bool):
        return False
    if isinstance(na, list) and isinstance(nb, list):
        return len(na) == len(nb) and all(_metadata_values_equal(x, y) for x, y in zip(na, nb, strict=True))
    if isinstance(na, dict) and isinstance(nb, dict):
        return na.keys() == nb.keys() and all(_metadata_values_equal(na[k], nb[k]) for k in na)
    return type(na) is type(nb) and na == nb or (
        isinstance(na, (int, float))
        and isinstance(nb, (int, float))
        and not isinstance(na, bool)
        and not isinstance(nb, bool)
        and na == nb
    )


def load_checkpoint_npz(path: str | Path, *, metadata_path: str | Path | None = None) -> dict[str, Any]:
    """Load a Stream A ``p3_phase2_v1`` checkpoint from NPZ (no pickle allowed!).

    When ``metadata_path`` points to Stream A's sibling receipt JSON, overlapping keys
    are permitted ONLY when their normalized values match identically; any conflict
    raises ``ContractViolationError``.
    """
    p = Path(path)
    if not p.is_file():
        raise ContractViolationError(f"Checkpoint file not found: {p}")
    data: dict[str, Any] = {}
    with np.load(p, allow_pickle=False) as pack:
        for k in pack.files:
            data[k] = pack[k]
    if metadata_path is not None:
        mp = Path(metadata_path)
        if not mp.is_file():
            raise ContractViolationError(f"Metadata JSON file not found: {mp}")
        meta = _parse_json_no_duplicate_keys(mp.read_text(encoding="utf-8"), mp)
        if not isinstance(meta, Mapping):
            raise ContractViolationError(f"Metadata JSON must be an object: {mp}")
        for k, v in meta.items():
            if k in data:
                if not _metadata_values_equal(data[k], v):
                    raise ContractViolationError(
                        f"Conflicting value for overlapping key {k!r} between NPZ and {mp.name}: "
                        f"npz={_normalize_metadata_value(data[k])!r} vs json={_normalize_metadata_value(v)!r}"
                    )
            else:
                data[k] = v
    return data


def validate_stream_a_checkpoint(
    raw: Mapping[str, Any],
    *,
    expected_role: str | None = None,
    enforce_canonical_blocks: bool = True,
    enforce_canonical_seed_pairs: bool = True,
    allow_parity_fixture: bool = False,
) -> dict[str, Any]:
    """Validate and normalize a single Stream A model-level ``p3_phase2_v1`` checkpoint."""
    required = (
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
    missing = [k for k in required if k not in raw]
    if missing:
        raise ContractViolationError(f"Stream A checkpoint missing required fields: {missing}")

    schema_version = _as_scalar_str(raw["schema_version"], "schema_version")
    if schema_version != PHASE2_SCHEMA_VERSION:
        raise ContractViolationError(
            f"Unsupported checkpoint schema_version {schema_version!r}; expected {PHASE2_SCHEMA_VERSION!r}"
        )

    variant = validate_dataset_variant(_as_scalar_str(raw["dataset_variant"], "dataset_variant"))
    arm = _as_scalar_str(raw["arm"], "arm")
    if arm == PARITY_FIXTURE_ARM and not allow_parity_fixture:
        raise ContractViolationError(f"{PARITY_FIXTURE_ARM} forbidden in H1-H5 adapter")
    if arm not in (set(MAIN_ARMS) | set(OPTIONAL_2B_ARMS) | ({PARITY_FIXTURE_ARM} if allow_parity_fixture else set())):
        raise ContractViolationError(f"Unknown arm in checkpoint: {arm!r}")

    block_id = _as_scalar_int(raw["block_id"], "block_id")
    if enforce_canonical_blocks and block_id not in CANONICAL_BLOCK_IDS:
        raise ContractViolationError(
            f"Checkpoint block_id {block_id} outside canonical {CANONICAL_BLOCK_IDS}"
        )

    pair_idx = _as_scalar_int(raw["pair_idx"], "pair_idx")
    if pair_idx not in SEED_PAIR_INDICES:
        raise ContractViolationError(f"Checkpoint pair_idx {pair_idx} outside {SEED_PAIR_INDICES}")

    seed_pair = _as_seed_pair(raw["seed_pair"])
    if enforce_canonical_seed_pairs and seed_pair != SEED_PAIRS[pair_idx]:
        raise ContractViolationError(
            f"Checkpoint pair_idx={pair_idx} expects cyclic seed_pair {SEED_PAIRS[pair_idx]}, got {seed_pair}"
        )

    seed_role = _as_scalar_str(raw["seed_role"], "seed_role")
    if seed_role not in ("t0", "t1"):
        raise ContractViolationError(f"seed_role must be 't0' or 't1', got {seed_role!r}")
    if expected_role is not None and seed_role != expected_role:
        raise ContractViolationError(f"Expected seed_role {expected_role!r}, got {seed_role!r}")

    seed = _as_scalar_int(raw["seed"], "seed")
    expected_seed = seed_pair[0] if seed_role == "t0" else seed_pair[1]
    if seed != expected_seed:
        raise ContractViolationError(
            f"Checkpoint seed={seed} disagrees with seed_role={seed_role!r} in seed_pair={seed_pair}"
        )

    overlapping = _as_scalar_bool(raw["seed_pairs_overlapping"], "seed_pairs_overlapping")
    if not overlapping:
        raise ContractViolationError("Checkpoint seed_pairs_overlapping must be True")

    neg_mode = _as_scalar_str(raw["neg_mode"], "neg_mode")
    if not allow_parity_fixture and neg_mode != NEG_MODE_PRIMARY:
        raise ContractViolationError(
            f"Checkpoint neg_mode must be {NEG_MODE_PRIMARY!r}, got {neg_mode!r}"
        )

    lineage = validate_lineage(
        manifest_sha256=_as_scalar_str(raw["manifest_sha256"], "manifest_sha256"),
        specs_sha256=_as_scalar_str(raw["specs_sha256"], "specs_sha256"),
        graph_json_sha256=_as_scalar_str(raw["graph_json_sha256"], "graph_json_sha256"),
        git_commit=_as_scalar_str(raw["git_commit"], "git_commit"),
        created_at_utc=_as_scalar_str(raw["created_at_utc"], "created_at_utc"),
    )

    parity_verified = _as_scalar_bool(raw["parity_verified"], "parity_verified")
    entity_ids = _as_entity_ids(raw["entity_ids"])

    e_mat = np.asarray(raw["E"], dtype=np.float64)
    r_mat = np.asarray(raw["R"], dtype=np.float64)
    if e_mat.ndim != 2 or e_mat.shape[0] != len(entity_ids) or e_mat.shape[1] < 1:
        raise ContractViolationError(
            f"Invalid E shape {e_mat.shape} for {len(entity_ids)} entities"
        )
    if r_mat.ndim != 2 or r_mat.shape[1] != e_mat.shape[1]:
        raise ContractViolationError(
            f"Invalid R shape {r_mat.shape} for E dim {e_mat.shape[1]}"
        )
    if not np.all(np.isfinite(e_mat)):
        raise ContractViolationError("Non-finite value in checkpoint E")
    if not np.all(np.isfinite(r_mat)):
        raise ContractViolationError("Non-finite value in checkpoint R")

    # Loss check: require final_loss or loss_history and confirm finite
    training_loss_finite = True
    epochs = _as_scalar_int(raw["epochs"], "epochs") if "epochs" in raw else 400
    if "final_loss" in raw:
        fl = float(np.asarray(raw["final_loss"], dtype=np.float64).reshape(()).item())
        if not math.isfinite(fl):
            training_loss_finite = False
    elif "loss_history" in raw:
        lh = np.asarray(raw["loss_history"], dtype=np.float64)
        if lh.size == 0 or not np.all(np.isfinite(lh)):
            training_loss_finite = False
    else:
        raise ContractViolationError("Checkpoint must contain 'final_loss' or 'loss_history'")

    kernel_max_s: float | None = None
    if "kernel_max_seconds" in raw and raw["kernel_max_seconds"] is not None:
        kernel_max_s = float(np.asarray(raw["kernel_max_seconds"], dtype=np.float64).reshape(()).item())

    return {
        "schema_version": schema_version,
        "dataset_variant": variant,
        "arm": arm,
        "block_id": block_id,
        "seed": seed,
        "pair_idx": pair_idx,
        "seed_pair": seed_pair,
        "seed_role": seed_role,
        "seed_pairs_overlapping": overlapping,
        "neg_mode": neg_mode,
        **lineage,
        "parity_verified": parity_verified,
        "entity_ids": entity_ids,
        "E": e_mat,
        "R": r_mat,
        "epochs": epochs,
        "dim": int(e_mat.shape[1]),
        "training_loss_finite": training_loss_finite,
        "kernel_max_seconds": kernel_max_s,
    }


def _resolve_roles(
    entity_ids: Sequence[str],
    roles_source: Mapping[str, Any] | Sequence[int] | np.ndarray,
    *,
    verify_role_hashes: bool = True,
) -> np.ndarray:
    """Resolve entity role array (0=fit, 1=cal, 2=eval) and optionally verify SHA-256 hashes."""
    n = len(entity_ids)
    if isinstance(roles_source, Mapping):
        if "role_by_hash" in roles_source and isinstance(roles_source["role_by_hash"], Mapping):
            rbh = roles_source["role_by_hash"]
            roles = np.array([int(rbh[sha256_utf8_hex(eid)]) for eid in entity_ids], dtype=np.int64)
        else:
            roles = np.array([int(roles_source[eid]) for eid in entity_ids], dtype=np.int64)
    else:
        roles = np.asarray(roles_source, dtype=np.int64)
        if roles.shape != (n,):
            raise ContractViolationError(f"roles shape {roles.shape} != ({n},)")

    if not np.all(np.isin(roles, (0, 1, 2))):
        raise ContractViolationError("Entity roles must contain only values in {0, 1, 2}")

    if verify_role_hashes:
        mismatches = [
            eid for eid, r in zip(entity_ids, roles.tolist(), strict=True) if r != expected_entity_role(eid)
        ]
        if mismatches:
            raise ContractViolationError(
                f"Role hash mismatch for {len(mismatches)} entities (first: {mismatches[0]!r})"
            )
    return roles


def _row_normalize(mat: np.ndarray, norm_floor: float = SCALE_EPS) -> np.ndarray:
    norms = np.linalg.norm(mat, axis=1)
    out = np.full_like(mat, np.nan, dtype=np.float64)
    valid = np.isfinite(norms) & (norms >= norm_floor)
    if np.any(valid):
        out[valid] = mat[valid] / norms[valid, None]
    return out


def compute_frame_id(
    *,
    dataset_variant: str,
    block_id: int,
    pair_idx: int,
    base_arm: str,
    base_seed: int,
    graph_json_sha256: str,
    anchor_hashes_digest: str,
) -> str:
    """Deterministic frame ID anchored to target base checkpoint + fit-only anchor set."""
    payload = json.dumps(
        {
            "schema_version": PHASE2_SCHEMA_VERSION,
            "dataset_variant": dataset_variant,
            "block_id": int(block_id),
            "pair_idx": int(pair_idx),
            "base_arm": base_arm,
            "base_seed": int(base_seed),
            "graph_json_sha256": graph_json_sha256,
            "anchor_split": "fit",
            "anchor_hashes_digest": anchor_hashes_digest,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return "frame_" + hashlib.sha256(payload).hexdigest()[:24]


def fit_orthogonal_procrustes_fit_only(
    e_target: np.ndarray,
    e_source: np.ndarray,
    entity_ids: Sequence[str],
    roles_source: Mapping[str, Any] | Sequence[int] | np.ndarray,
    *,
    proper_rotation_only: bool = False,
    verify_role_hashes: bool = True,
    orth_err_tol: float = ORTH_ERR_TOL,
    norm_floor: float = SCALE_EPS,
) -> dict[str, Any]:
    """Fit centered Orthogonal Procrustes SVD strictly on ``fit``-split anchors (role == 0).

    ZERO ``cal`` (role == 1) or ``eval`` (role == 2) rows touch ``Q``, ``ca``, or ``cb``.
    Returns aligned unit-norm embeddings ``z_target_unit``, ``z_source_unit``,
    clamped cosine distance ``delta``, rotation matrix ``Q``, centroids ``ca``/``cb``,
    ``det_q``, ``orthogonality_err``, and ``anchor_count``.
    """
    a = np.asarray(e_target, dtype=np.float64)
    b = np.asarray(e_source, dtype=np.float64)
    if a.ndim != 2 or a.shape != b.shape or a.shape[0] != len(entity_ids):
        raise ContractViolationError(f"Embedding shape mismatch: target={a.shape}, source={b.shape}, n_ids={len(entity_ids)}")
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        raise ContractViolationError("Non-finite value in Procrustes input embeddings")

    roles = _resolve_roles(entity_ids, roles_source, verify_role_hashes=verify_role_hashes)
    anchor_idx = np.flatnonzero(roles == 0)
    if anchor_idx.size < 2:
        raise ContractViolationError(
            f"Insufficient fit-split anchors for Procrustes: {anchor_idx.size} < 2"
        )

    # STRICT fit-only slice — cal/eval rows never enter mean() or svd()!
    a_fit = a[anchor_idx]
    b_fit = b[anchor_idx]
    ca = np.mean(a_fit, axis=0)
    cb = np.mean(b_fit, axis=0)

    cross = (b_fit - cb).T @ (a_fit - ca)
    u, _s, vt = np.linalg.svd(cross)
    if proper_rotation_only and float(np.linalg.det(u @ vt)) < 0.0:
        u_corr = u.copy()
        u_corr[:, -1] *= -1.0
        q = u_corr @ vt
    else:
        q = u @ vt

    d = q.shape[0]
    orth_err = float(np.max(np.abs(q.T @ q - np.eye(d))))
    det_q = float(np.linalg.det(q))
    if not math.isfinite(orth_err) or orth_err >= orth_err_tol:
        raise ContractViolationError(
            f"Procrustes orthogonality violation: ||Q^T Q - I||_max={orth_err:.3e} >= {orth_err_tol:.3e}"
        )
    if not math.isfinite(det_q) or abs(abs(det_q) - 1.0) >= 1e-6:
        raise ContractViolationError(f"Procrustes determinant violation: det(Q)={det_q}")

    a_centered = a - ca
    b_aligned = (b - cb) @ q
    z_target_unit = _row_normalize(a_centered, norm_floor=norm_floor)
    z_source_unit = _row_normalize(b_aligned, norm_floor=norm_floor)

    valid = np.all(np.isfinite(z_target_unit), axis=1) & np.all(np.isfinite(z_source_unit), axis=1)
    delta = np.full(a.shape[0], np.nan, dtype=np.float64)
    if np.any(valid):
        cos = np.sum(z_target_unit[valid] * z_source_unit[valid], axis=1)
        delta[valid] = np.maximum(0.0, 1.0 - np.clip(cos, -1.0, 1.0))

    anchor_digest = hashlib.sha256(
        ",".join(sha256_utf8_hex(entity_ids[int(i)]) for i in anchor_idx).encode("utf-8")
    ).hexdigest()

    return {
        "Q": q,
        "ca": ca,
        "cb": cb,
        "det_q": det_q,
        "orthogonality_err": orth_err,
        "anchor_split": "fit",
        "anchor_count": int(anchor_idx.size),
        "anchor_hashes_digest": anchor_digest,
        "proper_rotation_only": bool(proper_rotation_only),
        "z_target_unit": z_target_unit,
        "z_source_unit": z_source_unit,
        "delta": delta,
        "alignment_verified": True,
    }


def validate_checkpoint_arm_pair(
    c0: Mapping[str, Any],
    c1: Mapping[str, Any],
    *,
    enforce_pinned_edge_graph_sha: bool = True,
    expected_edge_graph_sha256: str | None = None,
) -> None:
    """Validate legal baseline->treatment pairing and per-arm graph_json_sha256 rules.

    Permitted pairs (matching runner_p3.py build_plan_168):
    - ``t0.arm == 'P3-Base'`` -> any valid P3 arm except P3-Edge-Retrain (non-edge arms MUST match ``t0``'s base
      ``graph_json_sha256``; edge-perturbed arms MUST carry the locked perturbed
      ``graph_json_sha256`` for ``dataset_variant``).
    - ``t0.arm == 'P3-Edge-Base'`` -> ``t1.arm == 'P3-Edge-Retrain'`` (both on the same
      perturbed ``G0_rewire`` ``graph_json_sha256``).
    All other cross-arm pairs fail closed with ``ContractViolationError``.
    """
    a0 = str(c0["arm"])
    a1 = str(c1["arm"])
    variant = str(c0["dataset_variant"])
    g0 = str(c0["graph_json_sha256"])
    g1 = str(c1["graph_json_sha256"])

    is_base_pair = a0 == BASE_CONTROL_ARM and a1 != EDGE_RETRAIN_ARM
    is_edge_pair = a0 == EDGE_BASE_ARM and a1 == EDGE_RETRAIN_ARM
    if not (is_base_pair or is_edge_pair):
        raise ContractViolationError(
            f"Illegal cross-arm pairing: t0.arm={a0!r} -> t1.arm={a1!r}. "
            f"P3-Edge-Retrain requires P3-Edge-Base. All other arms require P3-Base."
        )

    if expected_edge_graph_sha256 is not None:
        locked_edge_sha = validate_sha256_hex(expected_edge_graph_sha256, "expected_edge_graph_sha256")
    elif enforce_pinned_edge_graph_sha:
        locked_edge_sha = PINNED_REWIRED_GRAPH_SHA256[variant]
    else:
        locked_edge_sha = None

    if is_edge_pair:
        if g0 != g1:
            raise ContractViolationError(
                f"Edge pair graph_json_sha256 mismatch: t0={g0!r} vs t1={g1!r}"
            )
        if locked_edge_sha is not None and g1 != locked_edge_sha:
            raise ContractViolationError(
                f"Edge pair {a0}->{a1} graph_json_sha256 {g1!r} != locked perturbed {locked_edge_sha!r} "
                f"for {variant}"
            )
    elif a1 in EDGE_PERTURBED_ARMS:
        if locked_edge_sha is not None and g1 != locked_edge_sha:
            raise ContractViolationError(
                f"Edge-perturbed treatment {a1} graph_json_sha256 {g1!r} != locked perturbed "
                f"{locked_edge_sha!r} for {variant}"
            )
    else:
        # Non-edge treatment arm MUST match P3-Base's G0 graph_json_sha256 exactly
        if g0 != g1:
            raise ContractViolationError(
                f"Non-edge pair {a0}->{a1} graph_json_sha256 mismatch: t0={g0!r} vs t1={g1!r}"
            )


def align_checkpoint_pair(
    ckpt_t0: Mapping[str, Any],
    ckpt_t1: Mapping[str, Any],
    roles_source: Mapping[str, Any] | Sequence[int] | np.ndarray,
    *,
    proper_rotation_only: bool = False,
    verify_role_hashes: bool = True,
    enforce_canonical_blocks: bool = True,
    enforce_canonical_seed_pairs: bool = True,
    enforce_pinned_edge_graph_sha: bool = True,
    expected_edge_graph_sha256: str | None = None,
    frame_base_arm: str | None = None,
    frame_base_seed: int | None = None,
    attach_z_source_unit: bool = True,
) -> tuple[ArmRunRecord, dict[str, Any]]:
    """Validate paired Stream A ``t0``/``t1`` checkpoints, align fit-only, return ``ArmRunRecord``.

    Supports both same-arm controls (``P3-Base -> P3-Base``) and valid cross-arm
    baseline->treatment pairs (``P3-Base -> P3-Init/Neg/Batch/FullRetrain/...`` and
    ``P3-Edge-Base -> P3-Edge-Retrain``).
    """
    c0 = validate_stream_a_checkpoint(
        ckpt_t0,
        expected_role="t0",
        enforce_canonical_blocks=enforce_canonical_blocks,
        enforce_canonical_seed_pairs=enforce_canonical_seed_pairs,
    )
    c1 = validate_stream_a_checkpoint(
        ckpt_t1,
        expected_role="t1",
        enforce_canonical_blocks=enforce_canonical_blocks,
        enforce_canonical_seed_pairs=enforce_canonical_seed_pairs,
    )

    # Cross-check exact equality on shared pair metadata, entity ordering, and lineage
    match_fields = (
        "schema_version",
        "dataset_variant",
        "block_id",
        "pair_idx",
        "seed_pair",
        "seed_pairs_overlapping",
        "neg_mode",
        "manifest_sha256",
        "specs_sha256",
        "git_commit",
        "entity_ids",
        "dim",
    )
    for field in match_fields:
        if c0[field] != c1[field]:
            raise ContractViolationError(
                f"Checkpoint pair mismatch on {field!r}: t0={c0[field]!r} vs t1={c1[field]!r}"
            )
    if c0["R"].shape != c1["R"].shape:
        raise ContractViolationError(
            f"Checkpoint pair R shape mismatch: t0={c0['R'].shape} vs t1={c1['R'].shape}"
        )

    validate_checkpoint_arm_pair(
        c0,
        c1,
        enforce_pinned_edge_graph_sha=enforce_pinned_edge_graph_sha,
        expected_edge_graph_sha256=expected_edge_graph_sha256,
    )

    aligned = fit_orthogonal_procrustes_fit_only(
        c0["E"],
        c1["E"],
        c0["entity_ids"],
        roles_source,
        proper_rotation_only=proper_rotation_only,
        verify_role_hashes=verify_role_hashes,
    )

    fid = compute_frame_id(
        dataset_variant=c0["dataset_variant"],
        block_id=c0["block_id"],
        pair_idx=c0["pair_idx"],
        base_arm=frame_base_arm or c0["arm"],
        base_seed=c0["seed"] if frame_base_seed is None else int(frame_base_seed),
        graph_json_sha256=c0["graph_json_sha256"],
        anchor_hashes_digest=aligned["anchor_hashes_digest"],
    )

    kernel_vals = [x for x in (c0["kernel_max_seconds"], c1["kernel_max_seconds"]) if x is not None]
    kernel_max = max(kernel_vals) if kernel_vals else None
    parity_ok = bool(c0["parity_verified"] and c1["parity_verified"])
    loss_ok = bool(c0["training_loss_finite"] and c1["training_loss_finite"])
    created_at = max(c0["created_at_utc"], c1["created_at_utc"])

    record = ArmRunRecord(
        dataset_variant=c0["dataset_variant"],
        arm=c1["arm"],
        block_id=c0["block_id"],
        pair_idx=c0["pair_idx"],
        seed_pair=c0["seed_pair"],
        seed_t0=c0["seed"],
        seed_t1=c1["seed"],
        neg_mode=c0["neg_mode"],
        epochs=c1["epochs"],
        dim=c1["dim"],
        delta=aligned["delta"],
        schema_version=PHASE2_SCHEMA_VERSION,
        seed_pairs_overlapping=True,
        alignment_verified=True,
        frame_id=fid,
        anchor_split="fit",
        anchor_count=aligned["anchor_count"],
        orthogonality_err=aligned["orthogonality_err"],
        graph_json_sha256=c1["graph_json_sha256"],
        baseline_arm=c0["arm"],
        baseline_graph_sha256=c0["graph_json_sha256"],
        manifest_sha256=c0["manifest_sha256"],
        specs_sha256=c0["specs_sha256"],
        git_commit=c0["git_commit"],
        created_at_utc=created_at,
        parity_verified=parity_ok,
        z_aligned_unit=(aligned["z_source_unit"] if attach_z_source_unit else None),
        kernel_max_seconds=kernel_max,
        training_loss_finite=loss_ok,
        metadata={
            "det_q": aligned["det_q"],
            "proper_rotation_only": aligned["proper_rotation_only"],
            "baseline_arm": c0["arm"],
            "treatment_arm": c1["arm"],
            "baseline_graph_sha256": c0["graph_json_sha256"],
            "treatment_graph_sha256": c1["graph_json_sha256"],
            "t0_created_at_utc": c0["created_at_utc"],
            "t1_created_at_utc": c1["created_at_utc"],
            "t0_parity_verified": c0["parity_verified"],
            "t1_parity_verified": c1["parity_verified"],
        },
    )
    diag = {
        "frame_id": fid,
        "alignment_verified": True,
        "anchor_split": "fit",
        "anchor_count": aligned["anchor_count"],
        "orthogonality_err": aligned["orthogonality_err"],
        "det_q": aligned["det_q"],
        "baseline_arm": c0["arm"],
        "treatment_arm": c1["arm"],
        "baseline_graph_sha256": c0["graph_json_sha256"],
        "treatment_graph_sha256": c1["graph_json_sha256"],
        "Q": aligned["Q"],
        "ca": aligned["ca"],
        "cb": aligned["cb"],
        "z_target_unit": aligned["z_target_unit"],
        "z_source_unit": aligned["z_source_unit"],
    }
    return record, diag


def align_state_to_base_frame(
    base_ckpt: Mapping[str, Any],
    state_ckpt: Mapping[str, Any],
    roles_source: Mapping[str, Any] | Sequence[int] | np.ndarray,
    *,
    proper_rotation_only: bool = False,
    verify_role_hashes: bool = True,
    enforce_canonical_blocks: bool = True,
    enforce_canonical_seed_pairs: bool = True,
) -> dict[str, Any]:
    """Align a factorial state onto the common ``P3-Base`` frame for 2x2x2 ANOVA."""
    cb = validate_stream_a_checkpoint(
        base_ckpt,
        enforce_canonical_blocks=enforce_canonical_blocks,
        enforce_canonical_seed_pairs=enforce_canonical_seed_pairs,
    )
    cs = validate_stream_a_checkpoint(
        state_ckpt,
        enforce_canonical_blocks=enforce_canonical_blocks,
        enforce_canonical_seed_pairs=enforce_canonical_seed_pairs,
    )
    for field in ("dataset_variant", "block_id", "neg_mode", "graph_json_sha256", "entity_ids", "dim"):
        if cb[field] != cs[field]:
            raise ContractViolationError(
                f"Base/state mismatch on {field!r}: base={cb[field]!r} vs state={cs[field]!r}"
            )
    aligned = fit_orthogonal_procrustes_fit_only(
        cb["E"],
        cs["E"],
        cb["entity_ids"],
        roles_source,
        proper_rotation_only=proper_rotation_only,
        verify_role_hashes=verify_role_hashes,
    )
    fid = compute_frame_id(
        dataset_variant=cb["dataset_variant"],
        block_id=cb["block_id"],
        pair_idx=cb["pair_idx"],
        base_arm=cb["arm"],
        base_seed=cb["seed"],
        graph_json_sha256=cb["graph_json_sha256"],
        anchor_hashes_digest=aligned["anchor_hashes_digest"],
    )
    return {
        "z_aligned_unit": aligned["z_source_unit"],
        "alignment_verified": True,
        "frame_id": fid,
        "anchor_split": "fit",
        "anchor_count": aligned["anchor_count"],
        "orthogonality_err": aligned["orthogonality_err"],
        "det_q": aligned["det_q"],
    }
