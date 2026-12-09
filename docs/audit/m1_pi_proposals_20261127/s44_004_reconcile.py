"""Read-only CLI for AMEND-2026-004; writes only to a fresh output directory.

From the repository root with PYTHONPATH=src:
    python docs/audit/m1_pi_proposals_20261127/s44_004_reconcile.py ARCHIVE OUTPUT_DIRECTORY
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from kg_pipeline.historical_acquisition import REFERENCE_RELATIVE, RETRIEVALS, reconcile_historical_acquisition, sha


def main() -> int:
    archive_path, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    report = reconcile_historical_acquisition(archive_path, RETRIEVALS, Path(REFERENCE_RELATIVE))
    out_dir.mkdir(parents=True, exist_ok=False)
    payload = (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    with (out_dir / "s44_004_reconciliation.json").open("xb") as stream:
        stream.write(payload)
    print(report["status"], "sha256", sha(payload))
    print("targets", report["targets_with_outcome"], "/", report["full_plan_targets"], "| outcome classes", report["outcome_classes"])
    print("v3.1 strict by class", report["v31_strict_by_outcome_class"], "| errors", report["structural_errors"])
    return 0 if not report["structural_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
