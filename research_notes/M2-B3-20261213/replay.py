"""Final Dev-only regression: train T01 and T02 again, run the strict runner, compare the archived first transition."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from kge.contract import SnapshotDataset
from scripts.m2_b3 import PLAN, binding, check, finish, graph, sha256_file
from scripts.m2_b35_panel import OLD
from scripts.m2_dev_pairs import source
from src.experiments.prod_m2_m3_m4 import run_m2_backbone_and_drift


def run(out: Path) -> None:
    manifest = OLD / "prod_m2_m3_m4_manifest.json"
    m = json.loads(manifest.read_bytes())
    archive = OLD / "m2_entity_drift.parquet"
    check(sha256_file(manifest) == PLAN["panel_parent"] and m["mode"] == "dev_dryrun"
          and not m["scientific_certification"] and sha256_file(archive) == m["artifacts"]["hashes"][archive.name],
          "Unbound Dev archive")
    g = {sid: graph(source(sid)[0]) for sid in ("T01", "T02")}
    datasets = {s: SnapshotDataset.create(s, data["triples"]) for s, data in g.items()}
    out.mkdir(parents=True, exist_ok=False)
    result = run_m2_backbone_and_drift(datasets, workers=6, epochs=400)
    diag = result["transition_g3"][0]
    check(diag["all_folds_valid"] and sum(diag["valid_folds_by_comparison"].values()) == 45, "Incomplete")
    current = result["drift_df"].sort_values("entity_id")
    previous = pq.read_table(archive, filters=[("transition", "=", "T01->T02")]).to_pandas().sort_values("entity_id")
    check(len(current) == len(previous) == 296 and set(current.columns) == set(previous.columns), "Inventory")
    for field in current.columns:
        np.testing.assert_array_equal(current[field].to_numpy(), previous[field].to_numpy(), err_msg=field)
    record = dict(columns=list(current.columns), matched=len(current), diagnostics=diag,
                  control=result["positive_control"], purpose="Dev parity only. No G3 or H1 inference.")
    (out / "comparison.json").write_text(json.dumps(record, sort_keys=True, indent=2, allow_nan=False))
    finish(out, "B3.0-replay", "research_notes/M2-B3-20261213/replay.py", [g, sha256_file(archive)],
           **binding(list(g.values())), prior=PLAN["panel_parent"],
           extra_files=["src/experiments/prod_m2_m3_m4.py", "scripts/m2_b35_panel.py"])
    print("Dev comparison complete", len(current), "rows", len(current.columns), "columns")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
