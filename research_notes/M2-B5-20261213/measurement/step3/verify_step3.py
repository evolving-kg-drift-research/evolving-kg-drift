"""Read-only verification of M2-B5.1b Step 3 simulation artifacts and unit invariants."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import sha256_file, sha256_json  # noqa: E402

OUT = ROOT / "outputs/m2_b51b_step3_20261213"


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def verify(folder: Path = OUT) -> dict[str, object]:
    m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    require(m["scientific_certification"] is False, "Scope")
    for rel, expected in m["code"].items():
        require(sha256_file(ROOT / rel) == expected, f"Code hash mismatch: {rel}")
    for rel, expected in m["inputs"]["files"].items():
        require(sha256_file(ROOT / rel) == expected, f"Input hash mismatch: {rel}")
    require(sha256_json(m["inputs"]["files"]) == m["inputs"]["data_hash"], "Data hash mismatch")
    for name, expected in m["artifacts"]["hashes"].items():
        require(sha256_file(folder / name) == expected, f"Artifact hash mismatch: {name}")

    counts: dict[str, int] = {}
    for name in ("block_ci_comparison.csv", "eb_log_mc.csv", "eb_log_b4_empirical.csv", "hierarchical_cal.csv"):
        with (folder / name).open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        require(len(rows) > 0, f"Empty table: {name}")
        counts[name] = len(rows)

    summary = {"verified_tables": counts, "manifest_data_hash": m["inputs"]["data_hash"]}
    print(json.dumps(summary, sort_keys=True))
    return summary


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT)
