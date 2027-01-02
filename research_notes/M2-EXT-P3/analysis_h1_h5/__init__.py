"""Independent M2-EXT-P3 (r3 / p3_phase2_v1) H1-H5 analysis suite.

Does NOT touch engine.py, protocol files, runners, or D's report.
No Phase 2 outcomes are loaded or executed by this package.
"""

from __future__ import annotations

from .adapter import (
    align_checkpoint_pair,
    align_state_to_base_frame,
    fit_orthogonal_procrustes_fit_only,
    load_checkpoint_npz,
    validate_stream_a_checkpoint,
)
from .contracts import (
    CANONICAL_BLOCK_IDS,
    CANONICAL_DATASET_VARIANTS,
    NEG_MODE_PRIMARY,
    PHASE2_SCHEMA_VERSION,
    SEED_PAIRS,
    SEED_PAIRS_OVERLAPPING,
)

__all__ = [
    "ANALYSIS_SCHEMA_VERSION",
    "BOOTSTRAP_SEED",
    "CANONICAL_BLOCK_IDS",
    "CANONICAL_DATASET_VARIANTS",
    "KGE_SEEDS",
    "NEG_MODE_PRIMARY",
    "PHASE2_SCHEMA_VERSION",
    "SEED_PAIRS",
    "SEED_PAIRS_OVERLAPPING",
    "align_checkpoint_pair",
    "align_state_to_base_frame",
    "fit_orthogonal_procrustes_fit_only",
    "load_checkpoint_npz",
    "validate_stream_a_checkpoint",
]

ANALYSIS_SCHEMA_VERSION = PHASE2_SCHEMA_VERSION
KGE_SEEDS = (13, 37, 101)
BOOTSTRAP_SEED = 20261222
