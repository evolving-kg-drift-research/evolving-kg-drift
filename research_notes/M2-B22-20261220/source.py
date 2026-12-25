"""Read only the approved T01 and T02 inputs."""

from __future__ import annotations
import json
import sys
from pathlib import Path
from typing import Any
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, "docs/audit/M2-B20-21-20261220")
import analyze as a  # noqa: E402
from demo import PIN, require  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_bytes())
B = a.B


def inputs() -> dict[str, Path]:
    src = Path("reports/scope_c/sources.json")
    require(a.digest(src) == PIN, "P4")
    files = {}
    for f, h in json.loads(src.read_bytes()).items():
        if f in [
            B + s for s in ("manifest.json", "blocks.json", "summary.json")
        ] or f in [
            f"outputs/m1_prod_dryrun_20261210/snapshots/{t}/snapshot_edges.parquet"
            for t in PLAN["pairs"]
        ]:
            require(a.digest(Path(f)) == h, f)
            files[f] = Path(f)
    require(len(files) == 5 and PLAN["pairs"] == {"T01": "T02", "T02": "T03"}, "scope")
    return files


def extract() -> dict[str, np.ndarray]:
    files = inputs()
    a.PAIRS = PLAN["pairs"]
    data = a.extract(files)
    require(len(data) == 128, "blocks")
    return data


def raw_for(key: str, files: dict[str, Path]) -> dict[str, Any]:
    p = Path(B + key + ".npz")
    hashes = json.loads(files[B + "manifest.json"].read_bytes())["artifacts"]["hashes"]
    require(a.digest(p) == hashes[p.name], key)
    with np.load(p, allow_pickle=False) as f:
        return {k: f[k] for k in ("meta", "positive", "growth")}


if __name__ == "__main__":
    with Path(sys.argv[1]).open("xb") as stream:
        np.savez(stream, **extract())
