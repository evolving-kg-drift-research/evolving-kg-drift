"""Bind the read-only audit, P2.5, and exploratory P4 with separate research metadata."""
from __future__ import annotations

import platform
from datetime import datetime, timezone

import psutil

from audit import B, E, EXT, HEAD, INT, OUT, ROOT, SEEDS, digest, get, hj, put
from pilot import FILES, LOCK, SPLITS, identity


def main():
    frozen = get(LOCK)
    assert frozen == dict(**identity(), split_sha=digest(SPLITS))
    assert get(OUT/"pilot.json")["lock"] == digest(LOCK)
    inputs = get(OUT/"verified.json")["hashes"]
    parent = []
    for p in [E/"e3/manifest.json", B/"manifest.json"]:
        assert digest(p) == inputs[p.as_posix()]
        parent.append(get(p)["inputs"])
    code = {k: digest(ROOT/k) for k in [*FILES, "check_internal.py", "review.py", "manifest.py"]}
    artifacts = {k: digest(OUT/k) for k in [
        "verified.json", "parquet.json", "p25.json", "internal_check.json", "roles.json", "freeze.json",
        "pilot.json", "absolute_mse.csv", "negative.csv", "evaluation.csv", "REPORT.md", "dev03.json",
        *(ds+".npz" for ds in EXT+INT)]}
    cfg = dict(frozen=frozen["config_hash"], source_hashes=code, split=frozen["split_sha"],
               boot=4096, bootstrap_seed=20261222, KGE_seeds=SEEDS, certification=False)
    config_hash = hj(cfg)
    lineage = {key: hj([m[key] for m in parent]) for key in ("snapshot_hash", "entity_map_hash", "relation_map_hash")}
    lineage.update(config_hash=config_hash, data_hash=hj(inputs), query_hash=None)
    stamp = datetime.now(timezone.utc).isoformat()
    manifest = dict(experiment_id="m2_ext_audit_"+OUT.name, protocol_version="research-only-p4-v1",
                    git=dict(commit=HEAD, dirty_state=True), git_commit=HEAD, dirty_state=True, config=cfg,
                    config_hash=config_hash, inputs=lineage, seed=20261222, kge_seeds=SEEDS,
                    environment=dict(python=platform.python_version(), os=platform.platform(),
                                     numpy=frozen["numpy"], WSL2=get(OUT/"internal_check.json")["python"],
                                     pyarrow=get(OUT/"parquet.json")["pyarrow"]),
                    hardware=dict(cpu=platform.processor(), ram=psutil.virtual_memory().total),
                    access=dict(state="dev", timestamp=stamp, actor_or_runner="Codex e200 task_1a4fb912b431"),
                    artifacts=dict(hashes=artifacts), output_hash=hj(artifacts), certification=False,
                    status="research observations, no production certification")
    put(OUT/"manifest.json", manifest)
    record = get(OUT/"manifest.json")
    assert all(digest(OUT/k) == v for k, v in record["artifacts"]["hashes"].items())
    assert all(digest(ROOT/k) == v for k, v in record["config"]["source_hashes"].items())
    print(digest(OUT/"manifest.json"), record["output_hash"])


if __name__ == "__main__":
    main()
