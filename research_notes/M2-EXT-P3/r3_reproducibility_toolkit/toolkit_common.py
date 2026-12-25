"""Shared constants, hashing, JSON I/O, and fail-closed safety guards for the R2-R3 reproducibility toolkit."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np

TOOLKIT_NAME = "m2_ext_p3_r3_reproducibility_toolkit"
TOOLKIT_VERSION = "1.0.0"

# Authoritative locked pins verified from research_notes/M2-EXT-P3/phase0_r3 and runs/p3_full168_r2
EXPECTED_GIT_COMMIT = "898a39948a77e935499d665918fecc09d5f3906a"
EXPECTED_MANIFEST_SHA256 = "ca3308a2578ce364821839f06db05280b0a720799920ee5527f0195fb1b38921"
EXPECTED_PLAN_SHA256 = "1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d"
EXPECTED_PROTOCOL_SHA256 = "8bf3d42125ad902ecef581ae16db3b770eb1f418422381489d607ea20465ed65"
EXPECTED_ROLES_SHA256 = "f60c20b5f6f91e7daf0624967a07cb58a085b61bd80a33a3fd3619b2d54701eb"
EXPECTED_RUN_PIN = "695acde51ac56067d78ca1bd8c06026704427e33f54f56100c2a72f896a47315"
EXPECTED_R2_NATIVE_SHA256 = "e4b265b422199d3f094cdd0c522b6722934ea958237f7c6ed17308a7caf7963d"
EXPECTED_R2_REGISTRATION_SHA256 = "b8c4fc03c6d77f609dd71673bd64c0068443875c7086f2433f9097d85e57e483"

EXPECTED_SCHEMA_VERSION = "p3_phase2_v1"
EXPECTED_BACKEND = "torch_cuda"
EXPECTED_NEG_MODE = "edge_keyed"
EXPECTED_EPOCHS = 400
EXPECTED_DIM = 64
EXPECTED_DTYPE = "float64"
EXPECTED_BLOCKS = (0, 1, 2, 3)
EXPECTED_SEEDS = (13, 37, 101)
EXPECTED_SEED_PAIRS = ((13, 37), (37, 101), (101, 13))
EXPECTED_DATASETS = ("WN18RR", "FACT")
EXPECTED_DATASET_VARIANTS = {
    "WN18RR": "WN18RR_7320",
    "FACT": "FACT_822",
}
EXPECTED_DATASET_ROLES = {
    "WN18RR_7320": "primary",
    "FACT_822": "exploratory",
}
EXPECTED_ROLE_COUNTS = {
    "WN18RR": [20213, 10100, 10246],
    "FACT": [5192, 2689, 2631],
}
EXPECTED_ARMS = (
    "P3-Base",
    "P3-Init",
    "P3-Neg",
    "P3-Batch",
    "P3-FullRetrain",
    "P3-Edge-Base",
    "P3-Edge-Retrain",
)
EXPECTED_TOTAL_MODELS = 168
EXPECTED_BATCHES = 24
EXPECTED_COMPLETED_METRIC_ROWS = EXPECTED_BATCHES * EXPECTED_EPOCHS  # 9,600
EXPECTED_LOSS_ENTRIES = EXPECTED_TOTAL_MODELS * EXPECTED_EPOCHS  # 67,200
MAX_LAUNCH_S_LIMIT = 1.5  # WDDM safety limit from engine_p3.py / protocol r3

# Exact R2 schema keys (from runner_p3.py)
CANONICAL_NPZ_KEYS = frozenset(
    {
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
        "loss_history",
        "final_loss",
        "init_seed",
        "neg_seed",
        "batch_seed",
        "graph_tag",
        "graph_variant",
        "domain",
        "epochs",
        "dim",
    }
)

METRIC_FIELDS = frozenset(
    {
        "utc",
        "mode",
        "block",
        "pair_idx",
        "dataset",
        "epoch",
        "epochs_total",
        "batch_models",
        "loss_min",
        "loss_mean",
        "loss_max",
        "losses",
        "epoch_s",
        "cuda_s_cum",
        "host_wait_s_cum",
        "ram_check_s_cum",
        "max_launch_s",
        "workers",
        "ram_free_gb",
        "disk_free_gb",
        "peak_alloc_mb",
        "peak_res_mb",
        "completed_models_total",
        "planned_models_total",
        "host_probe_respawns",
    }
)
LEGACY_METRIC_FIELDS = METRIC_FIELDS - {"pair_idx", "host_probe_respawns"}

# Fields classified strictly as non-numerical volatile/runtime metadata
VOLATILE_NPZ_KEYS = frozenset({"created_at_utc"})
VOLATILE_RECEIPT_KEYS = frozenset(
    {
        "created_at_utc",
        "finished_utc",
        "seconds",
        "max_launch_s",
        "kernel_max_seconds",
        "checkpoint_sha256",
        "checkpoint_size_bytes",
        "payload_sha256",
        "receipt_body_sha256",
    }
)
NUMERICAL_ARRAY_KEYS = ("E", "R", "loss_history", "final_loss")
INVARIANT_NPZ_PARAM_KEYS = (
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
    "parity_verified",
    "init_seed",
    "neg_seed",
    "batch_seed",
    "graph_tag",
    "graph_variant",
    "domain",
    "epochs",
    "dim",
)

FORBIDDEN_PATH_TOKENS = ("locked_test", "t07", "d6-d10.md")
PROTECTED_OUTPUT_TOKENS = (
    "p3_full168_r1",
    "p3_full168_r2",
    "p3_full168_r3",
    "p3_standalone_v2",
    "p3_stagea_v1",
    "phase0_20261222",
    "phase0_20261222_r2",
    "phase1_20261222",
    "phase0_20261223_r3",
    "ext_20261221_v1",
)

VALID_STATUSES = ("PASS", "FAIL", "INCOMPLETE", "NOT_VERIFIED")
STATUS_PRECEDENCE = {
    "FAIL": 3,
    "INCOMPLETE": 2,
    "NOT_VERIFIED": 1,
    "PASS": 0,
}

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_GIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_BAD_SENTINELS = ("", "unspecified", "unknown", "none", "null", "n/a", "placeholder")

STUDENT_T_95_DF3 = 3.182446305284263


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def numerical_payload_sha256(arrays: dict[str, np.ndarray]) -> str:
    """Hash strictly numerical arrays + entity_ids ordering, excluding volatile timestamps."""
    h = hashlib.sha256()
    for key in ("entity_ids", *NUMERICAL_ARRAY_KEYS):
        if key not in arrays:
            raise KeyError(f"Missing numerical key {key}")
        arr = np.ascontiguousarray(arrays[key])
        if arr.dtype == object:
            raise ValueError(f"Object dtype forbidden for {key}")
        h.update(f"{key}|{arr.dtype.str}|{arr.shape}\n".encode("utf-8"))
        h.update(arr.tobytes())
    return h.hexdigest()


def full_payload_sha256(arrays: dict[str, np.ndarray]) -> str:
    """Exact match to runner_p3.payload_sha256 (hashes all canonical NPZ arrays incl. created_at_utc)."""
    h = hashlib.sha256()
    for key in sorted(arrays):
        arr = np.ascontiguousarray(arrays[key])
        if arr.dtype == object:
            raise ValueError(f"Object dtype forbidden for {key}")
        h.update(f"{key}|{arr.dtype.str}|{arr.shape}\n".encode("utf-8"))
        h.update(arr.tobytes())
    return h.hexdigest()


def read_strict_json(path: Path) -> Any:
    def _reject_constant(tok: str) -> Any:
        raise ValueError(f"Forbidden JSON constant {tok!r} in {path}")

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)


def write_json_exclusive(path: Path, data: Any, *, allow_overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not allow_overwrite and path.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {path}")
    encoded = (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    mode = "wb"
    try:
        with tmp.open(mode) as f:
            f.write(encoded)
            f.flush()
            os.fsync(f.fileno())
        if not allow_overwrite and path.exists():
            raise FileExistsError(f"Refusing to overwrite existing file: {path}")
        os.replace(tmp, path)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def write_text_exclusive(path: Path, text: str, *, allow_overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not allow_overwrite and path.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {path}")
    mode = "w" if allow_overwrite else "x"
    with path.open(mode, encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_csv_exclusive(
    path: Path,
    rows: list[dict[str, Any]],
    fieldnames: list[str] | None = None,
    *,
    allow_overwrite: bool = False,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not allow_overwrite and path.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {path}")
    cols = fieldnames if fieldnames is not None else list(dict.fromkeys(k for r in rows for k in r))
    mode = "w" if allow_overwrite else "x"
    with path.open(mode, encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def check_forbidden_input_path(path: Path) -> None:
    norm = str(path).replace("\\", "/").lower()
    for tok in FORBIDDEN_PATH_TOKENS:
        if tok in norm:
            raise ValueError(f"Forbidden path token {tok!r} detected in {path}")


def check_safe_output_dir(out_dir: Path, *, allow_existing_empty: bool = False) -> None:
    """Fail-closed guard preventing writes into R1/R2/R3, runs/, locked_test, or protected artifacts."""
    _assert_safe_target_path(out_dir)
    if out_dir.exists():
        if not out_dir.is_dir():
            raise FileExistsError(f"Output path exists and is not a directory: {out_dir}")
        if not allow_existing_empty or any(out_dir.iterdir()):
            raise FileExistsError(f"Refusing to overwrite non-empty output directory: {out_dir}")


def check_safe_output_file(out_file: Path) -> None:
    """Fail-closed guard for writing a brand-new output file inside a safe directory."""
    _assert_safe_target_path(out_file)
    if out_file.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {out_file}")


def _assert_safe_target_path(target: Path) -> None:
    raw_norm = str(target).replace("\\", "/").lower()
    res_norm = str(target.resolve()).replace("\\", "/").lower()
    for check_str in (raw_norm, res_norm):
        for tok in FORBIDDEN_PATH_TOKENS:
            if tok in check_str:
                raise ValueError(f"Refusing to write to forbidden path ({tok}): {target}")
        for tok in PROTECTED_OUTPUT_TOKENS:
            if f"/{tok}" in check_str or check_str.endswith(tok):
                raise ValueError(f"Refusing to write inside protected directory ({tok}): {target}")
        if "/evolving-kg-drift-runs" in check_str or "/runs/" in check_str or check_str.endswith("/runs"):
            raise ValueError(
                f"Refusing to write inside runs/ or evolving-kg-drift-runs/: {target}. "
                "Specify an output directory under research_notes/M2-EXT-P3/r3_reproducibility_toolkit/outputs/ "
                "or a fresh scratch directory."
            )


def aggregate_status(statuses: list[str]) -> str:
    """Fail-closed status aggregation: FAIL > INCOMPLETE > NOT_VERIFIED > PASS."""
    if not statuses:
        return "NOT_VERIFIED"
    for s in statuses:
        if s not in STATUS_PRECEDENCE:
            raise ValueError(f"Invalid status {s!r}; expected one of {VALID_STATUSES}")
    return max(statuses, key=lambda s: STATUS_PRECEDENCE[s])


def is_real_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256_RE.match(value))


def is_valid_git_commit(value: Any) -> bool:
    return isinstance(value, str) and value.strip().lower() not in _BAD_SENTINELS and bool(_GIT_SHA_RE.match(value.strip()))


def is_valid_utc_iso(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    if stripped.lower() in _BAD_SENTINELS or stripped.startswith("1970"):
        return False
    iso_norm = stripped[:-1] + "+00:00" if stripped.endswith("Z") else stripped
    try:
        dt = datetime.fromisoformat(iso_norm)
    except ValueError:
        return False
    return dt.tzinfo is not None and dt.utcoffset() == timedelta(0) and dt.year >= 2024


def scalar_value(arr: np.ndarray) -> Any:
    if arr.ndim == 0:
        if arr.dtype.kind == "U":
            return str(arr.item())
        if arr.dtype == np.bool_:
            return bool(arr.item())
        if arr.dtype.kind in ("i", "u"):
            return int(arr.item())
        if arr.dtype.kind == "f":
            val = float(arr.item())
            return val
    return arr.tolist()


def valid_launch_time(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(float(value)) and 0.0 < float(value) < MAX_LAUNCH_S_LIMIT


def build_expected_specs_minimal(
    *,
    epochs: int = EXPECTED_EPOCHS,
    graph_hashes: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Deterministic metadata projection of the 168-model plan without requiring worktree imports."""
    default_hashes = graph_hashes or {
        "WN18RR_G0": "b708bec18cb6dedbd11e8821249eff264284d95e36dda8937df84fadaf010202",
        "WN18RR_7320": "3fcf774320dccb5f70aa3052309acbcedacf00aeb10fb1a59e297ffcdbaddfcd",
        "FACT_G0": "dd6edc6458b8b508380cfb4c950ce9e9c8c0f6076bb0e8dad514e65cc2f5ed41",
        "FACT_822": "7415bd8e2f4bffc9cd893a47cc72a4abd5e6d7c64103d956a642def797087bd8",
    }
    specs: list[dict[str, Any]] = []
    for ds in EXPECTED_DATASETS:
        dv = EXPECTED_DATASET_VARIANTS[ds]
        g0_var = f"{ds}_G0"
        rw_var = dv
        for b in EXPECTED_BLOCKS:
            for p, (s0, s1) in enumerate(EXPECTED_SEED_PAIRS):
                g0_dom = f"p3-v1|{ds}|b{b}|p{p}|G0"
                rw_dom = f"p3-v1|{ds}|b{b}|p{p}|G0_rewire"
                defs = (
                    ("P3-Base", "G0", g0_var, default_hashes[g0_var], g0_dom, "t0", s0, s0, s0, s0),
                    ("P3-Init", "G0", g0_var, default_hashes[g0_var], g0_dom, "t1", s1, s1, s0, s0),
                    ("P3-Neg", "G0", g0_var, default_hashes[g0_var], g0_dom, "t1", s1, s0, s1, s0),
                    ("P3-Batch", "G0", g0_var, default_hashes[g0_var], g0_dom, "t1", s1, s0, s0, s1),
                    ("P3-FullRetrain", "G0", g0_var, default_hashes[g0_var], g0_dom, "t1", s1, s1, s1, s1),
                    ("P3-Edge-Base", "G0_rewire", rw_var, default_hashes[rw_var], rw_dom, "t0", s0, s0, s0, s0),
                    ("P3-Edge-Retrain", "G0_rewire", rw_var, default_hashes[rw_var], rw_dom, "t1", s1, s1, s1, s1),
                )
                for arm, tag, var, ghash, dom, s_role, s_scalar, i_s, n_s, b_s in defs:
                    specs.append(
                        {
                            "model_id": f"{ds}__b{b}__p{p}__{arm}",
                            "dataset": ds,
                            "dataset_variant": dv,
                            "dataset_role": EXPECTED_DATASET_ROLES[dv],
                            "block_id": b,
                            "pair_idx": p,
                            "seed_pair": [s0, s1],
                            "seed_role": s_role,
                            "seed": s_scalar,
                            "seed_pairs_overlapping": True,
                            "arm": arm,
                            "graph_tag": tag,
                            "graph_variant": var,
                            "graph_json_sha256": ghash,
                            "init_seed": i_s,
                            "neg_seed": n_s,
                            "batch_seed": b_s,
                            "neg_mode": EXPECTED_NEG_MODE,
                            "domain": dom,
                            "epochs": epochs,
                            "dim": EXPECTED_DIM,
                            "dtype": EXPECTED_DTYPE,
                        }
                    )
    return specs


def load_config(config_path: Path | None) -> dict[str, Any]:
    if config_path is None:
        return {}
    check_forbidden_input_path(config_path)
    cfg = read_strict_json(config_path)
    if not isinstance(cfg, dict):
        raise ValueError(f"Config must be a JSON object: {config_path}")
    return cfg


def safe_load_npz(path: Path) -> dict[str, np.ndarray]:
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}
