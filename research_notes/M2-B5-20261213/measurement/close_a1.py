"""Create one immutable addendum from the original screening, without training."""

from __future__ import annotations

import csv
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path

from verify_a1_screening import DEFAULT_OUT, HERE, ROOT, require, sha256_file, verify

from kg_pipeline.hashing import get_git_info, sha256_json


def close(out: Path) -> None:
    result = verify()
    original = json.loads((DEFAULT_OUT / "manifest.json").read_bytes())
    require(
        len(result["errata"]) == 1 and result["gate2_fails"] == 10, "Unexpected replay"
    )
    seconds = round(4125.2 + float(result["elapsed_seconds"]), 2)
    result.update(
        original_gate2_fails=11,
        new_trains=0,
        seconds_864_owner_reported=4125.2,
        seconds_30_resumed=result.pop("elapsed_seconds"),
        total_seconds=seconds,
        total_hours=seconds / 3600,
        stage="Dev screening only",
        scientific_certification=False,
    )
    out.mkdir(exist_ok=False)
    with (out / "addendum.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
    with (
        (DEFAULT_OUT / "gate2_detection_cis.csv").open() as src,
        (out / "gate2_detection_cis.csv").open("x", newline="") as dst,
    ):
        rows = csv.DictReader(src)
        writer = csv.DictWriter(
            dst, fieldnames=[*rows.fieldnames, "sensitivity_screen"]
        )
        writer.writeheader()
        for r in rows:
            key = [r["transition"], r["family"], r["stratum"], "sens"]
            if r["sens_valid"] == "False":
                r["sensitivity_screen"] = "INCONCLUSIVE"
            elif r["stratum"] in ("bucket_0", "bucket_1"):
                r["sensitivity_screen"] = "DESCRIPTIVE"
            else:
                r["sensitivity_screen"] = (
                    "CLEAR_FAIL" if key in result["gate2"] else "NO_CLEAR_FAIL"
                )
            r["clear_fail_sens"] = str(key in result["gate2"])
            writer.writerow(r)
    commit, dirty = get_git_info(ROOT)
    code = {
        p.name: sha256_file(p)
        for p in (
            Path(__file__),
            HERE / "verify_a1_screening.py",
            HERE / "run_a1_screening.py",
        )
    }
    meta = dict(
        experiment_id=out.name,
        protocol_version=original["protocol_version"],
        git=dict(commit=commit, dirty_state=dirty),
        code=code,
        seed=None,
        scientific_certification=False,
        inputs=dict(
            data_hash=sha256_file(DEFAULT_OUT / "manifest.json"),
            config_hash=sha256_json(code),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            design_sha256=original["inputs"]["design_sha256"],
            checkpoints={
                p.name: sha256_file(p)
                for p in sorted((DEFAULT_OUT / "_checkpoints").glob("*.json"))
            },
        ),
        environment=dict(python=platform.python_version(), os=platform.platform()),
        hardware=dict(cpu=platform.processor() or os.cpu_count(), ram=None),
        artifacts=dict(hashes={p.name: sha256_file(p) for p in out.iterdir()}),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="close_a1",
        ),
    )
    with (out / "manifest.json").open("x") as f:
        json.dump(meta, f, sort_keys=True, indent=2)


if __name__ == "__main__":
    close(ROOT / "outputs/m2_b51_a1_closure_20261213")
