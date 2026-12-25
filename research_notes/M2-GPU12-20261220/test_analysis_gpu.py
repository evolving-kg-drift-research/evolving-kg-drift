"""Tests for GPU archive analysis pipeline (analysis_gpu.py)."""

from __future__ import annotations

import statistics  # noqa: F401  # load stdlib before repo src/statistics

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROLE_DIR = ROOT / "research_notes/M2-ROLE48-20261220"
for _p in (str(HERE), str(ROLE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import analysis as locked_analysis  # noqa: E402
import analysis_gpu as ag  # noqa: E402
import role48_gpu as g8  # noqa: E402

CPU_RUN = ROOT / "outputs/role48_dev_20261220_v1"


def test_summary_exact_parity_with_locked_analysis() -> None:
    rng = np.random.default_rng(51)
    means = rng.normal(size=(8, 48, 7, 3))
    n = np.array([[250, 33, 13]] * 4 + [[516, 60, 23]] * 4)
    hits = rng.binomial(n[:, None, None, None, :], 0.05, size=(8, 48, 7, 5, 3))
    means[:2, :, 6] += 9
    hits[:2, :, 6, 3, :] = n[:2, None, :]
    assert ag.summary(means, hits) == locked_analysis.summary(means, hits)


def test_residency_and_provenance_guards(tmp_path: Path) -> None:
    # 1. Non-cuda backend rejected
    with pytest.raises(ValueError):
        ag._verify_gpu_residency(
            dict(
                backend="python",
                vram_transfers=dict(weight_h2d=4, weight_dtoh=4, slot_h2d=80, loss_dtoh=2),
            ),
            "blk",
        )
    # 2. Bad VRAM transfer count rejected
    with pytest.raises(ValueError):
        ag._verify_gpu_residency(
            dict(
                backend="cuda_gpu72",
                vram_transfers=dict(weight_h2d=8, weight_dtoh=4, slot_h2d=80, loss_dtoh=2),
            ),
            "blk",
        )
    # 3. Existing dest rejected
    existing = tmp_path / "dest_exists"
    existing.mkdir()
    with pytest.raises(ValueError):
        ag.run_analysis(tmp_path, "0" * 64, existing)
    # 4. Tampered registration pin rejected
    (tmp_path / "registration.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError):
        ag.get_data(tmp_path, "f" * 64)
    # 5. Incomplete manifest (!= 770 artifacts) rejected
    reg_pin = ag.sha256_file(tmp_path / "registration.json")
    (tmp_path / "manifest.json").write_text(
        json.dumps(dict(completed=16128, mode="fresh", inputs={}, artifacts=dict(hashes={}))),
        encoding="utf8",
    )
    with pytest.raises(ValueError):
        ag.get_data(tmp_path, reg_pin)


def test_compare_preserved_cpu_detects_bit_flip(tmp_path: Path) -> None:
    cpu_dir = tmp_path / "cpu"
    gpu_dir = tmp_path / "gpu"
    cpu_dir.mkdir()
    gpu_dir.mkdir()
    for fname in ("registration.json", "T01_degree_A_0.json", "T01_degree_A_0.npz"):
        shutil.copy2(CPU_RUN / fname, cpu_dir / fname)
    for fname in ("T01_degree_A_0.json", "T01_degree_A_0.npz"):
        shutil.copy2(CPU_RUN / fname, gpu_dir / fname)

    res = ag.compare_preserved_cpu(gpu_dir, cpu_dir, g8.SOURCE_REG_PIN)
    assert res["blocks_compared"] == 1
    assert res["bit_exact_matches"] == 42
    assert res["first_block"] == "T01_degree_A_0"

    # Flip 1 bit inside GPU npz array and update json sha256 so comparison catches the value diff
    npz_path = gpu_dir / "T01_degree_A_0.npz"
    with np.load(npz_path, allow_pickle=False) as raw:
        data = {k: raw[k].copy() for k in raw.files}
    view = data["0_base"].view(np.uint64)
    view[0, 0, 0] ^= np.uint64(1)
    with npz_path.open("wb") as f:
        np.savez(f, **data)
    rec = json.loads((gpu_dir / "T01_degree_A_0.json").read_bytes())
    rec["sha256"] = ag.sha256_file(npz_path)
    (gpu_dir / "T01_degree_A_0.json").write_text(json.dumps(rec), encoding="utf8")

    with pytest.raises(ValueError, match="bit mismatch"):
        ag.compare_preserved_cpu(gpu_dir, cpu_dir, g8.SOURCE_REG_PIN)
