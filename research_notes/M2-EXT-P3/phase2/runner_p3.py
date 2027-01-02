"""M2-EXT-P3 Phase 2 runner (canonical p3_phase2_v1 schema, 168 models, atomic per-model checkpoint/receipt, strict resume).

Locked main matrix (Phase 0 r3):
  - Canonical dataset_variant values:
      * "WN18RR_7320" (primary confirmatory, P3-Edge=WN18RR_7320)
      * "WN18RR_1170" (RAM structure-only control, excluded from GPU training / 168 matrix)
      * "FACT_822"    (exploratory only, P3-Edge=FACT_822)
  - 4 blocks (block_id in 0..3) x 3 cyclic overlapping seed pairs ((13,37), (37,101), (101,13))
    x 7 arms = 168 models.
  - seed_pairs_overlapping=True explicitly flags that cyclic overlapping seed pairs are NOT
    3 independent pair replicates.
  - neg_mode='edge_keyed', TransE-L2, dim=64, epochs=400, FP64.
  - Atomic per-model .npz + .receipt.json in canonical p3_phase2_v1 schema; resume ONLY skips
    verified receipt + hash + binding + lineage + schema.
  - Requires explicit --approve-gpu-run + --manifest-pin to invoke CUDA; NO auto-pilot/GPU.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import engine_p3  # noqa: E402
import graphs_p3  # noqa: E402

SCHEMA_VERSION = "p3_phase2_v1"
DATASETS = ("WN18RR", "FACT")
CANONICAL_DATASET_VARIANTS = ("WN18RR_7320", "WN18RR_1170", "FACT_822")
CANONICAL_DATASET_ROLES = {
    "WN18RR_7320": "primary",
    "WN18RR_1170": "ram_only_sensitivity",
    "FACT_822": "exploratory",
}
DATASET_TO_VARIANT = {
    "WN18RR": "WN18RR_7320",
    "FACT": "FACT_822",
}
BLOCKS = (0, 1, 2, 3)
SEEDS = (13, 37, 101)
SEED_PAIRS = ((13, 37), (37, 101), (101, 13))
SEED_PAIRS_OVERLAPPING = True
VALID_SEED_ROLES = ("t0", "t1")
ARMS = (
    "P3-Base",
    "P3-Init",
    "P3-Neg",
    "P3-Batch",
    "P3-FullRetrain",
    "P3-Edge-Base",
    "P3-Edge-Retrain",
)
NEG_MODE = "edge_keyed"
DIM = 64
EPOCHS_FULL = 400
EPOCHS_PILOT = 20
DTYPE = "float64"
EXPECTED_TOTAL_MODELS = 168
MIN_DISK_FREE_GB = 10.0
MIN_RAM_FREE_GB = 2.0
MAX_FIX_ROUNDS = 2
EXPECTED_R3_MANIFEST_SHA = (
    "ca3308a2578ce364821839f06db05280b0a720799920ee5527f0195fb1b38921"
)
FULL_PLAN_SHA = "1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d"
PILOT_PLAN_SHA = "8fc673f18bcf3441b8ad49a6a5ac7db1bdd12267785efcea42d3f9d5fe1b2687"
R3_TRACKED_MANIFEST_REL = "research_notes/M2-EXT-P3/phase0_r3/manifest.json"
FORBIDDEN_SUBSTRINGS = ("t07", "locked_test", "d6-d10.md")
PROTECTED_DIRS = (
    "outputs/m2_ext_p3/phase0_20261222",
    "outputs/m2_ext_p3/phase0_20261222_r2",
    "outputs/m2_ext_p3/phase1_20261222",
)
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_GIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_BAD_SENTINELS = ("", "unspecified", "unknown", "none", "null", "n/a", "placeholder")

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


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _sha256_json(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def _is_real_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def valid_launch(value: Any) -> bool:
    return type(value) in (float, int) and 0 < value < engine_p3.MAX_LAUNCH_S


def _gpu_receipt_error(
    receipt: dict[str, Any],
    epochs: int,
    *,
    expected_specs_sha256: str | None = None,
    expected_manifest_sha256: str | None = None,
) -> str | None:
    backend = receipt.get("execution_backend")
    if backend not in ("cuda", "torch_cuda"):
        return None
    launch = receipt.get("max_launch_s")
    kernel = receipt.get("kernel_max_seconds")
    if not valid_launch(launch) or not valid_launch(kernel) or kernel != launch:
        return "unsafe_launch_time"
    if backend == "torch_cuda":
        spec = receipt.get("spec")
        recorded = spec.get("epochs") if isinstance(spec, dict) else None
        if not _is_real_int(recorded) or recorded != epochs or not 1 <= recorded <= EPOCHS_FULL:
            return "invalid_torch_epochs"
        plan_sha = receipt.get("specs_sha256")
        if expected_specs_sha256 is not None and plan_sha != expected_specs_sha256:
            return "specs_sha_mismatch"
        manifest_sha = receipt.get("manifest_sha256")
        if expected_manifest_sha256 is not None and manifest_sha != expected_manifest_sha256:
            return "manifest_sha_mismatch"
        if recorded > EPOCHS_PILOT:
            if recorded != EPOCHS_FULL or plan_sha != FULL_PLAN_SHA:
                return "invalid_torch_plan"
            if manifest_sha != EXPECTED_R3_MANIFEST_SHA:
                return "manifest_sha_mismatch"
            if receipt.get("parity_verified") is not True or receipt.get("gpu_parity_claimed") is not True:
                return "parity_unverified"
    return None


def validate_sha256_hex(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not _SHA256_RE.match(value):
        raise ValueError(f"Invalid {field_name}: expected 64 lowercase hex chars, got {value!r}")
    return value


def validate_git_commit(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Invalid git_commit type: {type(value).__name__}")
    stripped = value.strip()
    if stripped.lower() in _BAD_SENTINELS or not _GIT_SHA_RE.match(stripped):
        raise ValueError(f"Invalid git_commit: expected 40 lowercase hex SHA, got {value!r}")
    return stripped


def validate_created_at_utc(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Invalid created_at_utc type: {type(value).__name__}")
    stripped = value.strip()
    if stripped.lower() in _BAD_SENTINELS or stripped.startswith("1970"):
        raise ValueError(f"Invalid created_at_utc sentinel: {value!r}")
    iso_norm = stripped[:-1] + "+00:00" if stripped.endswith("Z") else stripped
    try:
        dt = datetime.fromisoformat(iso_norm)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO-8601 created_at_utc: {value!r}") from exc
    if dt.tzinfo is None or dt.utcoffset() != timedelta(0):
        raise ValueError(f"created_at_utc must be timezone-aware UTC: {value!r}")
    if dt.year < 2024:
        raise ValueError(f"created_at_utc year out of bounds (<2024): {value!r}")
    return stripped


def validate_dataset_variant(variant: Any, *, allow_ram_only: bool = True) -> str:
    if not isinstance(variant, str) or variant not in CANONICAL_DATASET_VARIANTS:
        raise ValueError(
            f"Unknown dataset_variant {variant!r}; expected one of {CANONICAL_DATASET_VARIANTS}"
        )
    if not allow_ram_only and variant == "WN18RR_1170":
        raise ValueError(
            "WN18RR_1170 is RAM structure-only control and excluded from GPU training / 168 matrix"
        )
    return variant


def validate_entity_ids(entity_ids: Any, expected_rows: int) -> list[str]:
    if isinstance(entity_ids, np.ndarray):
        if entity_ids.ndim != 1 or entity_ids.dtype.kind not in ("U",):
            raise ValueError(
                f"entity_ids must be 1D unicode array, got ndim={entity_ids.ndim} dtype={entity_ids.dtype}"
            )
        ids_list = [str(x) for x in entity_ids.tolist()]
    elif isinstance(entity_ids, (list, tuple)):
        if not all(isinstance(x, str) and bool(x) for x in entity_ids):
            raise ValueError("entity_ids must contain non-empty strings")
        ids_list = list(entity_ids)
    else:
        raise ValueError(f"Invalid entity_ids container: {type(entity_ids).__name__}")
    if len(ids_list) != expected_rows or expected_rows <= 0:
        raise ValueError(f"entity_ids length mismatch: {len(ids_list)} != E.shape[0]={expected_rows}")
    if ids_list != sorted(set(ids_list)):
        raise ValueError("entity_ids must be strictly sorted and unique")
    return ids_list


def _wsl2() -> bool:
    return sys.platform == "linux" and "microsoft-standard-wsl2" in os.uname().release.lower()


def git_executable() -> str:
    # This worktree has a Windows absolute gitdir pointer on DrvFS.
    return "git.exe" if _wsl2() and REPO_ROOT.as_posix().startswith("/mnt/") else "git"


HOST_PROBE: Any = None


def _windows_host_ram() -> tuple[int, int]:
    if HOST_PROBE is not None:
        return HOST_PROBE.sample()
    raw = subprocess.check_output(
        ["/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
         "-NoProfile", "-NonInteractive", "-Command",
         ("$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName Microsoft.VisualBasic; "
         "$ci = New-Object Microsoft.VisualBasic.Devices.ComputerInfo; "
         "@{free=[uint64]$ci.AvailablePhysicalMemory;total=[uint64]$ci.TotalPhysicalMemory} "
         "| ConvertTo-Json -Compress")],
        text=True, timeout=15,
    )
    data = json.loads(raw)
    total, free = data["total"], data["free"]
    if type(total) is not int or type(free) is not int or not 0 <= free <= total or total <= 0:
        raise RuntimeError("Invalid Windows host memory reading")
    return total, free


def get_git_commit(repo_root: Path = REPO_ROOT) -> str:
    raw = subprocess.check_output([git_executable(), "rev-parse", "HEAD"], cwd=str(repo_root), text=True).strip()
    return validate_git_commit(raw)


def verified_r3_manifest_sha256(repo_root: Path = REPO_ROOT) -> str:
    manifest_path = repo_root / R3_TRACKED_MANIFEST_REL
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing sealed r3 manifest: {manifest_path}")
    got = _sha256_file(manifest_path)
    if got != EXPECTED_R3_MANIFEST_SHA:
        raise ValueError(f"Sealed r3 manifest SHA mismatch: got={got} expected={EXPECTED_R3_MANIFEST_SHA}")
    return got


def payload_sha256(arrays: dict[str, np.ndarray]) -> str:
    """Hash array names, shapes, dtypes, and C-contiguous raw bytes."""
    h = hashlib.sha256()
    for key in sorted(arrays):
        arr = np.ascontiguousarray(arrays[key])
        if arr.dtype == object:
            raise ValueError(f"Object dtype forbidden in checkpoint array {key!r}")
        header = f"{key}|{arr.dtype.str}|{arr.shape}\n".encode("utf-8")
        h.update(header)
        h.update(arr.tobytes())
    return h.hexdigest()


def _write_bytes_atomic(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f"{dest.name}.tmp.{os.getpid()}")
    try:
        with tmp.open("wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def _write_npz_atomic(dest: Path, arrays: dict[str, np.ndarray]) -> None:
    for key, arr in arrays.items():
        if arr.dtype == object:
            raise ValueError(f"Object dtype forbidden in array {key!r}")
        if arr.dtype == np.float64 and not np.isfinite(arr).all():
            raise ValueError(f"Non-finite float64 values in array {key!r}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f"{dest.name}.tmp.{os.getpid()}")
    try:
        with tmp.open("wb") as f:
            np.savez(f, **arrays)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def _scalar_str(arr: np.ndarray, field_name: str) -> str:
    if arr.ndim != 0 or arr.dtype.kind != "U":
        raise ValueError(f"Expected unicode scalar for {field_name}, got shape={arr.shape} dtype={arr.dtype}")
    return str(arr.item())


def _scalar_int(arr: np.ndarray, field_name: str) -> int:
    if arr.ndim != 0 or arr.dtype != np.int64:
        raise ValueError(f"Expected int64 scalar for {field_name}, got shape={arr.shape} dtype={arr.dtype}")
    return int(arr.item())


def _scalar_bool(arr: np.ndarray, field_name: str) -> bool:
    if arr.ndim != 0 or arr.dtype != np.bool_:
        raise ValueError(f"Expected bool scalar for {field_name}, got shape={arr.shape} dtype={arr.dtype}")
    return bool(arr.item())


def check_forbidden_paths(paths: list[str | Path]) -> None:
    for raw in paths:
        s = str(raw).replace("\\", "/").lower()
        for tok in FORBIDDEN_SUBSTRINGS:
            if tok in s:
                raise ValueError(f"Forbidden path token {tok!r} in {raw}")


def check_not_protected_output(out_dir: Path, repo_root: Path = REPO_ROOT) -> None:
    resolved = out_dir.resolve()
    for rel in PROTECTED_DIRS:
        prot = (repo_root / rel).resolve()
        if resolved == prot or prot in resolved.parents:
            raise ValueError(f"Refusing to write inside protected legacy dir: {rel}")


def check_roles_and_leakage(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    pins = graphs_p3.load_pins(repo_root)
    roles = graphs_p3.load_roles(pins, repo_root)
    return {
        "roles_sha256": graphs_p3.EXPECTED_ROLES_SHA,
        "labels": roles["label"],
        "block_roles": roles["block_roles"],
        "counts": roles["counts"],
        "outcome_arrays_read": False,
    }


def query_resources(target_dir: Path) -> dict[str, Any]:
    probe = target_dir if target_dir.exists() else target_dir.parent
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    du = shutil.disk_usage(probe)
    total_ram = free_ram = None
    if _wsl2():
        total_ram, free_ram = _windows_host_ram()
    elif os.name == "nt":
        class _MEMSTAT(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        stat = _MEMSTAT()
        stat.dwLength = ctypes.sizeof(_MEMSTAT)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            total_ram = int(stat.ullTotalPhys)
            free_ram = int(stat.ullAvailPhys)
    return {
        "target_probe": str(probe),
        "disk_total_gb": round(du.total / (1024**3), 3),
        "disk_free_gb": du.free / (1024**3),
        "ram_total_gb": round(total_ram / (1024**3), 3) if total_ram is not None else None,
        "ram_free_gb": free_ram / (1024**3) if free_ram is not None else None,
    }


def check_resources(
    target_dir: Path,
    *,
    min_disk_gb: float = MIN_DISK_FREE_GB,
    min_ram_gb: float = MIN_RAM_FREE_GB,
) -> dict[str, Any]:
    info = query_resources(target_dir)
    if info["disk_free_gb"] < min_disk_gb:
        raise RuntimeError(
            f"Insufficient disk space: {info['disk_free_gb']} GB < {min_disk_gb} GB"
        )
    if info["ram_free_gb"] is None or info["ram_free_gb"] < min_ram_gb:
        raise RuntimeError(
            f"Insufficient free RAM: {info['ram_free_gb']} GB < {min_ram_gb} GB"
        )
    return info


class StopTracker:
    """Enforces the r3 2-round failure stop condition without loosening thresholds."""

    def __init__(self, max_rounds: int = MAX_FIX_ROUNDS) -> None:
        self.max_rounds = max_rounds
        self.consecutive_failures = 0
        self.history: list[str] = []

    def record_failure(self, reason: str) -> None:
        self.consecutive_failures += 1
        self.history.append(reason)
        if self.consecutive_failures >= self.max_rounds:
            raise RuntimeError(
                f"STOP CONDITION TRIGGERED after {self.consecutive_failures} failed rounds: "
                + "; ".join(self.history)
            )

    def record_success(self) -> None:
        self.consecutive_failures = 0


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    dataset: str
    dataset_variant: str
    dataset_role: str
    block_id: int
    pair_idx: int
    seed_pair: tuple[int, int]
    seed_role: str
    seed: int
    seed_pairs_overlapping: bool
    arm: str
    graph_tag: str
    graph_variant: str
    graph_json_sha256: str
    init_seed: int
    neg_seed: int
    batch_seed: int
    neg_mode: str
    domain: str
    epochs: int
    dim: int
    dtype: str

    def to_canonical_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["seed_pair"] = list(self.seed_pair)
        return d

    def key_5tuple(self) -> tuple[str, int, int, int, str]:
        return (self.domain, self.init_seed, self.neg_seed, self.batch_seed, self.neg_mode)

    def binding_sha256(self, run_pin: str) -> str:
        return _sha256_json([run_pin, self.to_canonical_dict()])


def compute_specs_sha256(specs: list[ModelSpec]) -> str:
    return _sha256_json([s.to_canonical_dict() for s in specs])


def default_graph_hashes() -> dict[str, str]:
    return {
        "WN18RR_G0": graphs_p3.EXPECTED_G0_HASHES["WN18RR"],
        "WN18RR_7320": graphs_p3.LOCKED_HASHES["WN18RR_7320"],
        "FACT_G0": graphs_p3.EXPECTED_G0_HASHES["FACT"],
        "FACT_822": graphs_p3.LOCKED_HASHES["FACT_822"],
    }


def validate_h1_comparison_policy(
    left: ModelSpec, right: ModelSpec, *, use_causal_threshold: bool = False
) -> None:
    validate_dataset_variant(left.dataset_variant, allow_ram_only=False)
    validate_dataset_variant(right.dataset_variant, allow_ram_only=False)
    engine_p3.assert_edge_keyed_comparison(left.neg_mode, right.neg_mode)
    if "1170" in left.graph_variant or "1170" in right.graph_variant:
        raise ValueError("WN18RR_1170 is RAM-only sensitivity and cannot replace primary WN18RR_7320")
    if use_causal_threshold:
        if left.dataset_variant != "WN18RR_7320" or right.dataset_variant != "WN18RR_7320":
            raise ValueError(
                "Causal H1 threshold applies ONLY to primary WN18RR_7320, not exploratory FACT_822"
            )


def validate_plan(specs: list[ModelSpec], *, expected_count: int = EXPECTED_TOTAL_MODELS) -> None:
    if len(specs) != expected_count:
        raise ValueError(f"Expected {expected_count} models, got {len(specs)}")
    ids = [s.model_id for s in specs]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate model_id in plan")
    keys = [s.key_5tuple() for s in specs]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate 5-tuple RNG key in plan")
    for s in specs:
        validate_dataset_variant(s.dataset_variant, allow_ram_only=False)
        if "1170" in s.graph_variant:
            raise ValueError(f"WN18RR_1170 forbidden in main plan: {s.model_id}")
        if s.neg_mode != NEG_MODE:
            raise ValueError(f"Non-edge_keyed mode in main plan: {s.model_id} ({s.neg_mode})")
        if not _is_real_int(s.block_id) or s.block_id not in BLOCKS:
            raise ValueError(f"Invalid block_id in {s.model_id}: {s.block_id!r}")
        if not _is_real_int(s.pair_idx) or s.pair_idx not in (0, 1, 2):
            raise ValueError(f"Invalid pair_idx in {s.model_id}: {s.pair_idx!r}")
        expected_pair = SEED_PAIRS[s.pair_idx]
        if tuple(s.seed_pair) != expected_pair:
            raise ValueError(f"seed_pair mismatch in {s.model_id}: {s.seed_pair} != {expected_pair}")
        if s.seed_role not in VALID_SEED_ROLES:
            raise ValueError(f"Invalid seed_role in {s.model_id}: {s.seed_role!r}")
        expected_seed = expected_pair[0] if s.seed_role == "t0" else expected_pair[1]
        if not _is_real_int(s.seed) or s.seed != expected_seed:
            raise ValueError(f"seed mismatch in {s.model_id}: {s.seed!r} != {expected_seed}")
        if s.seed_pairs_overlapping is not True:
            raise ValueError(f"seed_pairs_overlapping must be True for cyclic pairs in {s.model_id}")
        validate_sha256_hex(s.graph_json_sha256, "graph_json_sha256")
        if not _is_real_int(s.epochs) or s.epochs <= 0:
            raise ValueError(f"Invalid epochs in {s.model_id}")
        if not _is_real_int(s.dim) or s.dim != DIM or s.dtype != DTYPE:
            raise ValueError(f"Unexpected dim/dtype in {s.model_id}: {s.dim}/{s.dtype}")
        if any(seed not in SEEDS for seed in (s.init_seed, s.neg_seed, s.batch_seed)):
            raise ValueError(f"Seed outside {SEEDS} in {s.model_id}")
        expected_role = CANONICAL_DATASET_ROLES[s.dataset_variant]
        if s.dataset_role != expected_role:
            raise ValueError(f"Role mismatch in {s.model_id}: {s.dataset_role} != {expected_role}")

    if expected_count == EXPECTED_TOTAL_MODELS:
        by_key = {(s.dataset_variant, s.block_id, s.pair_idx, s.arm): s for s in specs}
        for dv in ("WN18RR_7320", "FACT_822"):
            for b in BLOCKS:
                for p in range(len(SEED_PAIRS)):
                    base = by_key[(dv, b, p, "P3-Base")]
                    p_init = by_key[(dv, b, p, "P3-Init")]
                    p_neg = by_key[(dv, b, p, "P3-Neg")]
                    p_batch = by_key[(dv, b, p, "P3-Batch")]
                    full = by_key[(dv, b, p, "P3-FullRetrain")]
                    eb = by_key[(dv, b, p, "P3-Edge-Base")]
                    er = by_key[(dv, b, p, "P3-Edge-Retrain")]
                    for other in (p_init, p_neg, p_batch, full):
                        engine_p3.assert_edge_keyed_comparison(base.neg_mode, other.neg_mode)
                        if other.domain != base.domain or other.graph_json_sha256 != base.graph_json_sha256:
                            raise ValueError(f"Domain/graph mismatch within G0 block {dv}/{b}/{p}")
                    if not (p_init.init_seed != base.init_seed and p_init.neg_seed == base.neg_seed and p_init.batch_seed == base.batch_seed):
                        raise ValueError("P3-Init isolation violated")
                    if not (p_neg.neg_seed != base.neg_seed and p_neg.init_seed == base.init_seed and p_neg.batch_seed == base.batch_seed):
                        raise ValueError("P3-Neg isolation violated")
                    if not (p_batch.batch_seed != base.batch_seed and p_batch.init_seed == base.init_seed and p_batch.neg_seed == base.neg_seed):
                        raise ValueError("P3-Batch isolation violated")
                    if not (full.init_seed == p_init.init_seed and full.neg_seed == p_neg.neg_seed and full.batch_seed == p_batch.batch_seed):
                        raise ValueError("P3-FullRetrain pairing violated")
                    engine_p3.assert_edge_keyed_comparison(eb.neg_mode, er.neg_mode)
                    if eb.domain != er.domain or eb.graph_json_sha256 != er.graph_json_sha256:
                        raise ValueError("P3-Edge pair domain/graph mismatch")
                    if not (eb.init_seed == eb.neg_seed == eb.batch_seed == base.init_seed):
                        raise ValueError("P3-Edge-Base seed mismatch")
                    if not (er.init_seed == er.neg_seed == er.batch_seed == full.init_seed):
                        raise ValueError("P3-Edge-Retrain seed mismatch")


def build_plan_168(
    *,
    epochs: int = EPOCHS_FULL,
    graph_hashes: dict[str, str] | None = None,
    include_1170: bool = False,
) -> list[ModelSpec]:
    if not _is_real_int(epochs) or not 1 <= epochs <= EPOCHS_FULL:
        raise ValueError("epochs must be an integer in 1..400")
    if include_1170:
        raise ValueError("WN18RR_1170 is RAM-only sensitivity; excluded from 168-model matrix")
    hashes = graph_hashes or default_graph_hashes()
    specs: list[ModelSpec] = []
    for ds in DATASETS:
        dataset_variant = DATASET_TO_VARIANT[ds]
        rewire_variant = dataset_variant
        g0_variant = f"{ds}_G0"
        for b in BLOCKS:
            for p, (s0, s1) in enumerate(SEED_PAIRS):
                g0_domain = f"p3-v1|{ds}|b{b}|p{p}|G0"
                rw_domain = f"p3-v1|{ds}|b{b}|p{p}|G0_rewire"
                arm_defs = (
                    ("P3-Base", "G0", g0_variant, hashes[g0_variant], g0_domain, "t0", s0, s0, s0, s0),
                    ("P3-Init", "G0", g0_variant, hashes[g0_variant], g0_domain, "t1", s1, s1, s0, s0),
                    ("P3-Neg", "G0", g0_variant, hashes[g0_variant], g0_domain, "t1", s1, s0, s1, s0),
                    ("P3-Batch", "G0", g0_variant, hashes[g0_variant], g0_domain, "t1", s1, s0, s0, s1),
                    ("P3-FullRetrain", "G0", g0_variant, hashes[g0_variant], g0_domain, "t1", s1, s1, s1, s1),
                    ("P3-Edge-Base", "G0_rewire", rewire_variant, hashes[rewire_variant], rw_domain, "t0", s0, s0, s0, s0),
                    ("P3-Edge-Retrain", "G0_rewire", rewire_variant, hashes[rewire_variant], rw_domain, "t1", s1, s1, s1, s1),
                )
                for arm, tag, var, ghash, dom, s_role, s_scalar, i_s, n_s, b_s in arm_defs:
                    specs.append(
                        ModelSpec(
                            model_id=f"{ds}__b{b}__p{p}__{arm}",
                            dataset=ds,
                            dataset_variant=dataset_variant,
                            dataset_role=CANONICAL_DATASET_ROLES[dataset_variant],
                            block_id=b,
                            pair_idx=p,
                            seed_pair=(s0, s1),
                            seed_role=s_role,
                            seed=s_scalar,
                            seed_pairs_overlapping=SEED_PAIRS_OVERLAPPING,
                            arm=arm,
                            graph_tag=tag,
                            graph_variant=var,
                            graph_json_sha256=ghash,
                            init_seed=i_s,
                            neg_seed=n_s,
                            batch_seed=b_s,
                            neg_mode=NEG_MODE,
                            domain=dom,
                            epochs=epochs,
                            dim=DIM,
                            dtype=DTYPE,
                        )
                    )
    validate_plan(specs, expected_count=EXPECTED_TOTAL_MODELS)
    return specs


def model_paths(models_dir: Path, model_id: str) -> tuple[Path, Path]:
    return models_dir / f"{model_id}.npz", models_dir / f"{model_id}.receipt.json"


def _build_npz_payload(
    spec: ModelSpec,
    *,
    e: np.ndarray,
    r: np.ndarray,
    loss_history: np.ndarray,
    entity_ids: list[str],
    manifest_sha256: str,
    specs_sha256: str,
    git_commit: str,
    created_at_utc: str,
    parity_verified: bool,
) -> dict[str, np.ndarray]:
    e_arr = np.ascontiguousarray(e, dtype=np.float64)
    r_arr = np.ascontiguousarray(r, dtype=np.float64)
    l_arr = np.ascontiguousarray(loss_history, dtype=np.float64)
    if e_arr.ndim != 2 or r_arr.ndim != 2 or l_arr.ndim != 1:
        raise ValueError("Expected E(2D), R(2D), loss_history(1D)")
    if e_arr.shape[1] != spec.dim or r_arr.shape[1] != spec.dim or l_arr.shape != (spec.epochs,):
        raise ValueError(f"Shape mismatch for {spec.model_id}")
    if not (np.isfinite(e_arr).all() and np.isfinite(r_arr).all() and np.isfinite(l_arr).all()):
        raise ValueError(f"Non-finite values in E/R/loss_history for {spec.model_id}")
    ids_sorted = validate_entity_ids(entity_ids, e_arr.shape[0])
    final_loss_arr = np.asarray(float(l_arr[-1]), dtype=np.float64)
    return {
        "schema_version": np.asarray(SCHEMA_VERSION),
        "dataset_variant": np.asarray(spec.dataset_variant),
        "arm": np.asarray(spec.arm),
        "block_id": np.asarray(spec.block_id, dtype=np.int64),
        "seed": np.asarray(spec.seed, dtype=np.int64),
        "pair_idx": np.asarray(spec.pair_idx, dtype=np.int64),
        "seed_pair": np.asarray(spec.seed_pair, dtype=np.int64),
        "seed_role": np.asarray(spec.seed_role),
        "seed_pairs_overlapping": np.asarray(bool(spec.seed_pairs_overlapping), dtype=np.bool_),
        "neg_mode": np.asarray(spec.neg_mode),
        "graph_json_sha256": np.asarray(spec.graph_json_sha256),
        "manifest_sha256": np.asarray(manifest_sha256),
        "specs_sha256": np.asarray(specs_sha256),
        "git_commit": np.asarray(git_commit),
        "created_at_utc": np.asarray(created_at_utc),
        "parity_verified": np.asarray(bool(parity_verified), dtype=np.bool_),
        "entity_ids": np.asarray(ids_sorted),
        "E": e_arr,
        "R": r_arr,
        "loss_history": l_arr,
        "final_loss": final_loss_arr,
        "init_seed": np.asarray(spec.init_seed, dtype=np.int64),
        "neg_seed": np.asarray(spec.neg_seed, dtype=np.int64),
        "batch_seed": np.asarray(spec.batch_seed, dtype=np.int64),
        "graph_tag": np.asarray(spec.graph_tag),
        "graph_variant": np.asarray(spec.graph_variant),
        "domain": np.asarray(spec.domain),
        "epochs": np.asarray(spec.epochs, dtype=np.int64),
        "dim": np.asarray(spec.dim, dtype=np.int64),
    }


def _validate_lineage(
    *,
    manifest_sha256: str,
    specs_sha256: str,
    git_commit: str,
    created_at_utc: str,
    parity_verified: Any,
) -> None:
    validate_sha256_hex(manifest_sha256, "manifest_sha256")
    validate_sha256_hex(specs_sha256, "specs_sha256")
    validate_git_commit(git_commit)
    validate_created_at_utc(created_at_utc)
    if not isinstance(parity_verified, bool):
        raise ValueError(f"parity_verified must be bool, got {type(parity_verified).__name__}")


def _validate_npz_dict(arrays: dict[str, np.ndarray], *, expect_spec: ModelSpec | None = None) -> dict[str, Any]:
    missing = CANONICAL_NPZ_KEYS - set(arrays.keys())
    if missing:
        raise ValueError(f"Checkpoint missing canonical keys: {sorted(missing)}")
    extra = set(arrays.keys()) - CANONICAL_NPZ_KEYS
    if extra:
        raise ValueError(f"Checkpoint has unexpected keys: {sorted(extra)}")

    schema = _scalar_str(arrays["schema_version"], "schema_version")
    if schema != SCHEMA_VERSION:
        raise ValueError(f"Bad checkpoint schema_version: {schema!r}")
    dv = validate_dataset_variant(_scalar_str(arrays["dataset_variant"], "dataset_variant"))
    arm = _scalar_str(arrays["arm"], "arm")
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm!r}")
    block_id = _scalar_int(arrays["block_id"], "block_id")
    if block_id not in BLOCKS:
        raise ValueError(f"Invalid block_id: {block_id}")
    pair_idx = _scalar_int(arrays["pair_idx"], "pair_idx")
    if pair_idx not in (0, 1, 2):
        raise ValueError(f"Invalid pair_idx: {pair_idx}")
    sp_arr = arrays["seed_pair"]
    if sp_arr.shape != (2,) or sp_arr.dtype != np.int64:
        raise ValueError(f"Invalid seed_pair array: shape={sp_arr.shape} dtype={sp_arr.dtype}")
    seed_pair = [int(sp_arr[0]), int(sp_arr[1])]
    if tuple(seed_pair) != SEED_PAIRS[pair_idx]:
        raise ValueError(f"seed_pair mismatch for pair_idx={pair_idx}: {seed_pair}")
    seed_role = _scalar_str(arrays["seed_role"], "seed_role")
    if seed_role not in VALID_SEED_ROLES:
        raise ValueError(f"Invalid seed_role: {seed_role!r}")
    seed = _scalar_int(arrays["seed"], "seed")
    expected_seed = seed_pair[0] if seed_role == "t0" else seed_pair[1]
    if seed != expected_seed:
        raise ValueError(f"seed mismatch: {seed} != {expected_seed}")
    overlapping = _scalar_bool(arrays["seed_pairs_overlapping"], "seed_pairs_overlapping")
    if overlapping is not True:
        raise ValueError("seed_pairs_overlapping must be True for cyclic seed pairs")
    neg_mode = _scalar_str(arrays["neg_mode"], "neg_mode")
    if neg_mode not in engine_p3.VALID_NEG_MODES:
        raise ValueError(f"Invalid neg_mode: {neg_mode!r}")
    graph_sha = validate_sha256_hex(_scalar_str(arrays["graph_json_sha256"], "graph_json_sha256"), "graph_json_sha256")
    manifest_sha = validate_sha256_hex(_scalar_str(arrays["manifest_sha256"], "manifest_sha256"), "manifest_sha256")
    specs_sha = validate_sha256_hex(_scalar_str(arrays["specs_sha256"], "specs_sha256"), "specs_sha256")
    git_commit = validate_git_commit(_scalar_str(arrays["git_commit"], "git_commit"))
    created_at_utc = validate_created_at_utc(_scalar_str(arrays["created_at_utc"], "created_at_utc"))
    parity_verified = _scalar_bool(arrays["parity_verified"], "parity_verified")
    init_seed = _scalar_int(arrays["init_seed"], "init_seed")
    neg_seed = _scalar_int(arrays["neg_seed"], "neg_seed")
    batch_seed = _scalar_int(arrays["batch_seed"], "batch_seed")
    graph_tag = _scalar_str(arrays["graph_tag"], "graph_tag")
    graph_variant = _scalar_str(arrays["graph_variant"], "graph_variant")
    domain = _scalar_str(arrays["domain"], "domain")
    epochs = _scalar_int(arrays["epochs"], "epochs")
    dim = _scalar_int(arrays["dim"], "dim")
    if dim != DIM or epochs <= 0:
        raise ValueError("Invalid TransE architecture or epochs")

    e_arr = arrays["E"]
    r_arr = arrays["R"]
    l_arr = arrays["loss_history"]
    fl_arr = arrays["final_loss"]
    for name, arr in (("E", e_arr), ("R", r_arr), ("loss_history", l_arr), ("final_loss", fl_arr)):
        if arr.dtype != np.float64 or not np.isfinite(arr).all():
            raise ValueError(f"Invalid float64 array {name}")
    if e_arr.ndim != 2 or r_arr.ndim != 2 or l_arr.ndim != 1 or fl_arr.ndim != 0:
        raise ValueError("Invalid array ranks in checkpoint")
    if e_arr.shape[1] != dim or r_arr.shape[1] != dim or l_arr.shape != (epochs,):
        raise ValueError("E/R/loss_history shape mismatch vs dim/epochs")
    if float(fl_arr.item()) != float(l_arr[-1]):
        raise ValueError("final_loss does not equal loss_history[-1]")
    entity_ids = validate_entity_ids(arrays["entity_ids"], e_arr.shape[0])

    meta = {
        "schema_version": schema,
        "dataset_variant": dv,
        "arm": arm,
        "block_id": block_id,
        "seed": seed,
        "pair_idx": pair_idx,
        "seed_pair": seed_pair,
        "seed_role": seed_role,
        "seed_pairs_overlapping": overlapping,
        "neg_mode": neg_mode,
        "graph_json_sha256": graph_sha,
        "manifest_sha256": manifest_sha,
        "specs_sha256": specs_sha,
        "git_commit": git_commit,
        "created_at_utc": created_at_utc,
        "parity_verified": parity_verified,
        "entity_ids": entity_ids,
        "final_loss": float(fl_arr.item()),
        "init_seed": init_seed,
        "neg_seed": neg_seed,
        "batch_seed": batch_seed,
        "graph_tag": graph_tag,
        "graph_variant": graph_variant,
        "domain": domain,
        "epochs": epochs,
        "dim": dim,
    }

    if expect_spec is not None:
        checks = {
            "dataset_variant": expect_spec.dataset_variant,
            "arm": expect_spec.arm,
            "block_id": expect_spec.block_id,
            "seed": expect_spec.seed,
            "pair_idx": expect_spec.pair_idx,
            "seed_pair": list(expect_spec.seed_pair),
            "seed_role": expect_spec.seed_role,
            "seed_pairs_overlapping": expect_spec.seed_pairs_overlapping,
            "neg_mode": expect_spec.neg_mode,
            "graph_json_sha256": expect_spec.graph_json_sha256,
            "init_seed": expect_spec.init_seed,
            "neg_seed": expect_spec.neg_seed,
            "batch_seed": expect_spec.batch_seed,
            "graph_tag": expect_spec.graph_tag,
            "graph_variant": expect_spec.graph_variant,
            "domain": expect_spec.domain,
            "epochs": expect_spec.epochs,
            "dim": expect_spec.dim,
        }
        for field, expected in checks.items():
            if meta[field] != expected:
                raise ValueError(f"Checkpoint {field} mismatch vs spec: {meta[field]!r} != {expected!r}")
    return meta


def commit_model_atomic(
    models_dir: Path,
    spec: ModelSpec,
    run_pin: str,
    *,
    e: np.ndarray,
    r: np.ndarray,
    loss_history: np.ndarray,
    entity_ids: list[str],
    schedule_sha256: str,
    execution_backend: str,
    gpu_parity_claimed: bool = False,
    parity_verified: bool = False,
    seconds: float,
    max_launch_s: float,
    code_hashes: dict[str, str],
    manifest_sha256: str | None = None,
    specs_sha256: str,
    git_commit: str | None = None,
    created_at_utc: str | None = None,
) -> dict[str, Any]:
    validate_dataset_variant(spec.dataset_variant, allow_ram_only=False)
    if execution_backend in ("cuda", "torch_cuda") and not valid_launch(max_launch_s):
        raise RuntimeError(f"Unsafe WDDM kernel wall time: {max_launch_s}")
    if not _is_real_int(spec.epochs) or not 1 <= spec.epochs <= EPOCHS_FULL:
        raise ValueError("Invalid epochs for backend")
    resolved_manifest_sha = (
        verified_r3_manifest_sha256(REPO_ROOT) if manifest_sha256 is None else manifest_sha256
    )
    resolved_git_commit = get_git_commit(REPO_ROOT) if git_commit is None else git_commit
    resolved_created_at = _utc_now() if created_at_utc is None else created_at_utc
    if execution_backend == "torch_cuda" and spec.epochs > EPOCHS_PILOT and (
        spec.epochs != EPOCHS_FULL or specs_sha256 != FULL_PLAN_SHA
        or resolved_manifest_sha != EXPECTED_R3_MANIFEST_SHA
        or not parity_verified or not gpu_parity_claimed
    ):
        raise ValueError("Full CUDA receipt epochs require pinned 400-epoch plan and verified parity")
    _validate_lineage(
        manifest_sha256=resolved_manifest_sha,
        specs_sha256=specs_sha256,
        git_commit=resolved_git_commit,
        created_at_utc=resolved_created_at,
        parity_verified=parity_verified,
    )
    validate_sha256_hex(schedule_sha256, "schedule_sha256")

    arrays = _build_npz_payload(
        spec,
        e=e,
        r=r,
        loss_history=loss_history,
        entity_ids=entity_ids,
        manifest_sha256=resolved_manifest_sha,
        specs_sha256=specs_sha256,
        git_commit=resolved_git_commit,
        created_at_utc=resolved_created_at,
        parity_verified=parity_verified,
    )
    expected_payload = payload_sha256(arrays)
    ckpt_path, rec_path = model_paths(models_dir, spec.model_id)
    _write_npz_atomic(ckpt_path, arrays)

    # Round-trip check before committing receipt
    with np.load(ckpt_path, allow_pickle=False) as z:
        loaded = {k: z[k] for k in z.files}
    _validate_npz_dict(loaded, expect_spec=spec)
    if payload_sha256(loaded) != expected_payload:
        raise RuntimeError(f"Round-trip verification failed for {spec.model_id}")

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "model_id": spec.model_id,
        "binding_sha256": spec.binding_sha256(run_pin),
        "dataset_variant": spec.dataset_variant,
        "arm": spec.arm,
        "block_id": spec.block_id,
        "seed": spec.seed,
        "pair_idx": spec.pair_idx,
        "seed_pair": list(spec.seed_pair),
        "seed_role": spec.seed_role,
        "seed_pairs_overlapping": spec.seed_pairs_overlapping,
        "neg_mode": spec.neg_mode,
        "graph_json_sha256": spec.graph_json_sha256,
        "manifest_sha256": resolved_manifest_sha,
        "specs_sha256": specs_sha256,
        "git_commit": resolved_git_commit,
        "created_at_utc": resolved_created_at,
        "parity_verified": parity_verified,
        "entity_ids": validate_entity_ids(entity_ids, arrays["E"].shape[0]),
        "final_loss": float(arrays["final_loss"].item()),
        "spec": spec.to_canonical_dict(),
        "checkpoint_file": ckpt_path.name,
        "checkpoint_sha256": _sha256_file(ckpt_path),
        "checkpoint_size_bytes": ckpt_path.stat().st_size,
        "payload_sha256": expected_payload,
        "shapes": {
            "E": list(arrays["E"].shape),
            "R": list(arrays["R"].shape),
            "loss_history": list(arrays["loss_history"].shape),
            "entity_ids": list(arrays["entity_ids"].shape),
        },
        "dtypes": {
            "E": str(arrays["E"].dtype),
            "R": str(arrays["R"].dtype),
            "loss_history": str(arrays["loss_history"].dtype),
            "final_loss": str(arrays["final_loss"].dtype),
        },
        "schedule_sha256": schedule_sha256,
        "execution_backend": execution_backend,
        "gpu_parity_claimed": bool(gpu_parity_claimed),
        "seconds": float(seconds),
        "max_launch_s": float(max_launch_s),
        "code_hashes": dict(sorted(code_hashes.items())),
        "finished_utc": resolved_created_at,
    }
    if execution_backend in ("cuda", "torch_cuda"):
        body["kernel_max_seconds"] = body["max_launch_s"]
    receipt = dict(body)
    receipt["receipt_body_sha256"] = _sha256_json(body)
    _write_bytes_atomic(
        rec_path,
        (
            json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
            + "\n"
        ).encode("utf-8"),
    )
    return receipt


def load_p3_checkpoint(
    ckpt_path: Path,
    *,
    verify_receipt: bool = True,
    expected_run_pin: str | None = None,
) -> dict[str, Any]:
    """Load and strictly validate a canonical p3_phase2_v1 checkpoint (allow_pickle=False)."""
    with np.load(ckpt_path, allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files}
    meta = _validate_npz_dict(arrays)
    receipt = None
    if verify_receipt:
        stem = ckpt_path.name[:-4] if ckpt_path.name.endswith(".npz") else ckpt_path.stem
        rec_path = ckpt_path.with_name(f"{stem}.receipt.json")
        if not rec_path.exists():
            raise RuntimeError(f"Missing sibling receipt: {rec_path}")
        receipt = json.loads(
            rec_path.read_text(encoding="utf-8"),
            parse_constant=lambda x: (_ for _ in ()).throw(ValueError(f"invalid JSON constant {x}")),
        )
        body = {k: v for k, v in receipt.items() if k != "receipt_body_sha256"}
        if receipt.get("receipt_body_sha256") != _sha256_json(body):
            raise RuntimeError("receipt_body_hash_mismatch")
        if receipt.get("schema_version") != SCHEMA_VERSION:
            raise RuntimeError("bad_schema_version")
        error = _gpu_receipt_error(receipt, meta["epochs"])
        if error:
            raise RuntimeError(error)
        if ckpt_path.stat().st_size != receipt.get("checkpoint_size_bytes"):
            raise RuntimeError("checkpoint_size_mismatch")
        if _sha256_file(ckpt_path) != receipt.get("checkpoint_sha256"):
            raise RuntimeError("checkpoint_sha_mismatch")
        if payload_sha256(arrays) != receipt.get("payload_sha256"):
            raise RuntimeError("payload_sha_mismatch")
        for field in (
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
            "final_loss",
        ):
            if _canonical_json(receipt.get(field)) != _canonical_json(meta[field]):
                raise RuntimeError(f"Receipt/checkpoint mismatch on {field}")
        if expected_run_pin is not None:
            spec_obj = ModelSpec(
                **{
                    **receipt["spec"],
                    "seed_pair": tuple(receipt["spec"]["seed_pair"]),
                }
            )
            if receipt.get("binding_sha256") != spec_obj.binding_sha256(expected_run_pin):
                raise RuntimeError("binding_mismatch")
    return {
        **meta,
        "E": arrays["E"],
        "R": arrays["R"],
        "loss_history": arrays["loss_history"],
        "receipt": receipt,
    }


def export_fixture_checkpoint(
    out_dir: Path,
    spec: ModelSpec,
    entity_ids: list[str],
    num_relations: int,
    *,
    run_pin: str = "fixture-pin-v1",
    specs_sha256: str,
    manifest_sha256: str | None = None,
    git_commit: str | None = None,
    created_at_utc: str | None = None,
) -> tuple[Path, Path, dict[str, Any]]:
    """CPU-only, NO-TRAINING helper demonstrating atomic save of a p3_phase2_v1 checkpoint."""
    check_forbidden_paths([out_dir])
    check_not_protected_output(out_dir)
    ids_sorted = validate_entity_ids(entity_ids, len(entity_ids))
    ne = len(ids_sorted)
    if num_relations <= 0:
        raise ValueError("num_relations must be > 0")
    e_dummy = np.zeros((ne, spec.dim), dtype=np.float64)
    e_dummy[:, 0] = 1.0
    r_dummy = np.zeros((num_relations, spec.dim), dtype=np.float64)
    r_dummy[:, 0] = 1.0
    loss_dummy = np.zeros((spec.epochs,), dtype=np.float64)
    models_dir = out_dir / "models"
    rec = commit_model_atomic(
        models_dir,
        spec,
        run_pin,
        e=e_dummy,
        r=r_dummy,
        loss_history=loss_dummy,
        entity_ids=ids_sorted,
        schedule_sha256="0" * 64,
        execution_backend="cpu_fixture_export_only",
        gpu_parity_claimed=False,
        parity_verified=False,
        seconds=0.0,
        max_launch_s=0.0,
        code_hashes=engine_p3.verify_pinned_sources(),
        manifest_sha256=manifest_sha256,
        specs_sha256=specs_sha256,
        git_commit=git_commit,
        created_at_utc=created_at_utc,
    )
    ckpt_path, rec_path = model_paths(models_dir, spec.model_id)
    return ckpt_path, rec_path, rec


def verify_model_receipt(
    models_dir: Path,
    spec: ModelSpec,
    run_pin: str,
    *,
    expected_backend: str,
    expected_manifest_sha256: str | None = None,
    expected_specs_sha256: str | None = None,
    expected_code_hashes: dict[str, str] | None = None,
) -> tuple[bool, str]:
    ckpt_path, rec_path = model_paths(models_dir, spec.model_id)
    if not rec_path.exists():
        if ckpt_path.exists():
            return False, "orphan_checkpoint_without_receipt"
        return False, "missing"
    try:
        receipt = json.loads(
            rec_path.read_text(encoding="utf-8"),
            parse_constant=lambda x: (_ for _ in ()).throw(ValueError(f"invalid JSON constant {x}")),
        )
    except Exception as exc:
        return False, f"corrupt_receipt_json:{exc}"
    if not isinstance(receipt, dict):
        return False, "receipt_not_dict"
    if receipt.get("schema_version") != SCHEMA_VERSION:
        return False, "bad_schema_version"
    recorded_body_sha = receipt.get("receipt_body_sha256")
    body = {k: v for k, v in receipt.items() if k != "receipt_body_sha256"}
    if recorded_body_sha != _sha256_json(body):
        return False, "receipt_body_hash_mismatch"
    if receipt.get("binding_sha256") != spec.binding_sha256(run_pin):
        return False, "binding_mismatch"
    if _canonical_json(receipt.get("spec")) != _canonical_json(spec.to_canonical_dict()):
        return False, "spec_mismatch"
    if expected_code_hashes is not None and receipt.get("code_hashes") != expected_code_hashes:
        return False, "code_hashes_mismatch"
    if receipt.get("execution_backend") != expected_backend:
        return False, "backend_mismatch"
    try:
        _validate_lineage(
            manifest_sha256=receipt.get("manifest_sha256"),
            specs_sha256=receipt.get("specs_sha256"),
            git_commit=receipt.get("git_commit"),
            created_at_utc=receipt.get("created_at_utc"),
            parity_verified=receipt.get("parity_verified"),
        )
    except ValueError as exc:
        return False, f"invalid_lineage:{exc}"
    if expected_manifest_sha256 is not None and receipt.get("manifest_sha256") != expected_manifest_sha256:
        return False, "manifest_sha_mismatch"
    if expected_specs_sha256 is not None and receipt.get("specs_sha256") != expected_specs_sha256:
        return False, "specs_sha_mismatch"
    error = _gpu_receipt_error(
        receipt,
        spec.epochs,
        expected_specs_sha256=expected_specs_sha256,
        expected_manifest_sha256=expected_manifest_sha256,
    )
    if error:
        return False, error
    if not ckpt_path.exists():
        return False, "missing_checkpoint"
    if ckpt_path.stat().st_size != receipt.get("checkpoint_size_bytes"):
        return False, "checkpoint_size_mismatch"
    if _sha256_file(ckpt_path) != receipt.get("checkpoint_sha256"):
        return False, "checkpoint_sha_mismatch"
    try:
        with np.load(ckpt_path, allow_pickle=False) as z:
            arrays = {k: z[k] for k in z.files}
        meta = _validate_npz_dict(arrays, expect_spec=spec)
    except Exception as exc:
        return False, f"corrupt_or_invalid_npz:{exc}"
    for field in (
        "manifest_sha256",
        "specs_sha256",
        "git_commit",
        "created_at_utc",
        "parity_verified",
        "entity_ids",
        "final_loss",
    ):
        if _canonical_json(receipt.get(field)) != _canonical_json(meta[field]):
            return False, f"receipt_npz_mismatch:{field}"
    if payload_sha256(arrays) != receipt.get("payload_sha256"):
        return False, "payload_sha_mismatch"
    return True, "OK"


def run_models_with_resume(
    out_dir: Path,
    specs: list[ModelSpec],
    run_pin: str,
    graph_lookup: dict[str, dict[str, Any]],
    trainer_fn: Callable[[engine_p3.Job, int], tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]],
    *,
    expected_backend: str,
    code_hashes: dict[str, str],
    manifest_sha256: str | None = None,
    specs_sha256: str | None = None,
    git_commit: str | None = None,
) -> dict[str, Any]:
    """Execute specs one-by-one with strict resume (skip ONLY valid p3_phase2_v1 receipt+hash)."""
    check_forbidden_paths([out_dir])
    check_not_protected_output(out_dir)
    models_dir = out_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    keys = [s.key_5tuple() for s in specs]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate 5-tuple keys in run_models_with_resume")

    resolved_manifest_sha = (
        verified_r3_manifest_sha256(REPO_ROOT) if manifest_sha256 is None else manifest_sha256
    )
    resolved_specs_sha = compute_specs_sha256(specs) if specs_sha256 is None else specs_sha256
    resolved_git_commit = get_git_commit(REPO_ROOT) if git_commit is None else git_commit

    skipped = 0
    executed = 0
    results: list[dict[str, Any]] = []
    for spec in specs:
        validate_dataset_variant(spec.dataset_variant, allow_ram_only=False)
        if spec.neg_mode != NEG_MODE:
            raise ValueError(f"Only edge_keyed allowed in runner: {spec.model_id}")
        if "1170" in spec.graph_variant:
            raise ValueError(f"WN18RR_1170 excluded from runner: {spec.model_id}")
        ok, reason = verify_model_receipt(
            models_dir,
            spec,
            run_pin,
            expected_backend=expected_backend,
            expected_manifest_sha256=resolved_manifest_sha,
            expected_specs_sha256=resolved_specs_sha,
            expected_code_hashes=code_hashes,
        )
        if ok:
            skipped += 1
            results.append({"model_id": spec.model_id, "status": "skipped_verified"})
            continue
        if reason != "missing":
            raise RuntimeError(
                f"Resume fail-closed on {spec.model_id}: {reason} (preserve artifact; do not skip or overwrite)"
            )
        g = graph_lookup[spec.graph_variant]
        j = engine_p3.job(
            g,
            init_seed=spec.init_seed,
            neg_seed=spec.neg_seed,
            batch_seed=spec.batch_seed,
            domain=spec.domain,
            neg_mode=spec.neg_mode,
        )
        t0 = time.perf_counter()
        e, r, loss, info = trainer_fn(j, spec.epochs)
        dt = time.perf_counter() - t0
        if info.get("execution_backend") != expected_backend:
            raise RuntimeError(f"Backend mismatch: {info.get('execution_backend')} != {expected_backend}")
        rec = commit_model_atomic(
            models_dir,
            spec,
            run_pin,
            e=e,
            r=r,
            loss_history=loss,
            entity_ids=j.ids,
            schedule_sha256=info["schedules"][0],
            execution_backend=expected_backend,
            gpu_parity_claimed=bool(info.get("gpu_parity_claimed", False)),
            parity_verified=bool(info.get("parity_verified", False)),
            seconds=dt,
            max_launch_s=info.get("max_launch_s", 0.0),
            code_hashes=code_hashes,
            manifest_sha256=resolved_manifest_sha,
            specs_sha256=resolved_specs_sha,
            git_commit=resolved_git_commit,
        )
        executed += 1
        results.append(
            {
                "model_id": spec.model_id,
                "status": "executed",
                "receipt_body_sha256": rec["receipt_body_sha256"],
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "total": len(specs),
        "executed": executed,
        "skipped_verified": skipped,
        "expected_backend": expected_backend,
        "manifest_sha256": resolved_manifest_sha,
        "specs_sha256": resolved_specs_sha,
        "results": results,
    }


def _main() -> None:
    parser = argparse.ArgumentParser(description="M2-EXT-P3 Phase 2 runner (p3_phase2_v1)")
    parser.add_argument(
        "--mode",
        choices=("dry-plan", "check-resources", "run"),
        required=True,
    )
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "outputs/m2_ext_p3/phase2_plan")
    parser.add_argument("--manifest-pin", type=str)
    parser.add_argument("--approve-gpu-run", action="store_true")
    parser.add_argument("--epochs", type=int, default=EPOCHS_FULL)
    args = parser.parse_args()

    check_forbidden_paths([args.out])
    check_not_protected_output(args.out)

    if args.mode == "check-resources":
        info = query_resources(args.out)
        print(json.dumps(info, sort_keys=True, indent=2))
        ok = info["disk_free_gb"] >= MIN_DISK_FREE_GB and (
            info["ram_free_gb"] is not None and info["ram_free_gb"] >= MIN_RAM_FREE_GB
        )
        sys.exit(0 if ok else 2)

    if args.mode == "dry-plan":
        versions = graphs_p3.check_environment()
        code_hashes = engine_p3.verify_pinned_sources()
        manifest_sha = verified_r3_manifest_sha256(REPO_ROOT)
        git_commit = get_git_commit(REPO_ROOT)
        roles_info = check_roles_and_leakage(REPO_ROOT)
        plan = build_plan_168(epochs=args.epochs)
        specs_sha = compute_specs_sha256(plan)
        res = query_resources(args.out)
        doc = {
            "schema_version": SCHEMA_VERSION,
            "manifest_sha256": manifest_sha,
            "git_commit": git_commit,
            "versions": list(versions),
            "total_models": len(plan),
            "neg_mode": NEG_MODE,
            "seed_pairs": [list(p) for p in SEED_PAIRS],
            "seed_pairs_overlapping": SEED_PAIRS_OVERLAPPING,
            "wn18rr_1170_included": False,
            "dataset_variants": CANONICAL_DATASET_ROLES,
            "code_hashes": code_hashes,
            "roles_check": roles_info,
            "resources": res,
            "specs_sha256": specs_sha,
            "specs": [s.to_canonical_dict() for s in plan],
            "gpu_executed": False,
            "pilot_executed": False,
        }
        print(json.dumps({k: v for k, v in doc.items() if k != "specs"}, sort_keys=True, indent=2))
        return

    # Fail-closed guard for real GPU execution
    if not args.approve_gpu_run or not args.manifest_pin:
        raise RuntimeError(
            "GPU run blocked: requires independent review, --manifest-pin, and explicit --approve-gpu-run."
        )
    raise RuntimeError(
        "GPU execution is intentionally not invoked in this milestone; await independent review and pilot approval."
    )


if __name__ == "__main__":
    _main()
