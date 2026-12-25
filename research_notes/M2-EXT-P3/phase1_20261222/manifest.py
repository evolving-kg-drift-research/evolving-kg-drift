"""Seal only after REPORT.md and checks.json exist. Verify without writing."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

import numpy
import pyarrow
import scipy
from locks import DATA, OUT, SEED, B, S, put, read, sha, verify

CONFIG = dict(
    data=DATA,
    seed=SEED,
    kge_seeds=[13, 37, 101],
    block_roles=[0] * 8 + [1] * 4 + [2] * 4,
    split="SHA256 UTF-8 first hex 0-7/8-b/c-f",
    ridge=1,
    cal="ceil(.95*(n+1))",
    cuts=[3, 6],
    scales=["raw", "resid", "margin_add", "margin_std", "mad"],
    bootstrap="ego_cluster_boot_v1",
    cap=50,
    replicates=B,
    min_support=10,
    min_fraction=0.90,
    block_eval=256,
    block_negative=B,
    pairs_per_sample=50000,
    mc=100000,
    alpha=0.05,
    power=0.80,
    auc0=0.9,
    paired_rho=0.8,
    positive_owns_pairs=True,
)


def digest(obj: object) -> str:
    return hashlib.sha256(
        json.dumps(
            obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()


def collect(folder: Path) -> dict:
    return {
        p.as_posix(): sha(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p != OUT / "manifest.json"
    }


def command(*args: str) -> str:
    return subprocess.check_output(args, encoding="utf-8").rstrip()


def main() -> None:
    assert read(OUT / "checks.json")["status"] == "PASS"
    assert (OUT / "REPORT.md").stat().st_size > 1000
    refs = verify()
    scripts, artifacts = collect(S), collect(OUT)
    assert all(k.endswith(".py") for k in scripts)
    seal = OUT / "manifest.json"
    if not seal.exists():
        commit = command("git", "rev-parse", "HEAD")
        status = command(
            "git",
            "status",
            "--short",
            "--",
            ".",
            ":(exclude)data",
            ":(exclude)**/D6-D10.md",
            ":(exclude)**/*T07*",
        ).splitlines()
        dirty = bool(status)

        def subset(suffix: str) -> str:
            return digest({k: v for k, v in refs.items() if k.endswith(suffix)})

        line = dict(
            experiment_id="m2_ext_p3_phase1_20261222",
            protocol_version="m2-ext-p3-phase0-prereg-v2",
            git_commit=commit,
            dirty_state=dirty,
            git=dict(
                commit=commit,
                dirty_state=dirty,
                status_count=len(status),
                tracked=[x for x in status if not x.startswith("??")],
                exclusions=["data", "**/D6-D10.md", "**/*T07*"],
            ),
            seed=SEED,
            config=CONFIG,
            config_hash=digest(CONFIG),
            output_hash=digest(artifacts),
            inputs=dict(
                hashes=refs,
                data_hash=digest(refs),
                snapshot_hash=subset("/edges.parquet"),
                entity_map_hash=subset("/entities.json"),
                relation_map_hash=subset("/relations.json"),
                query_hash=None,
                config_hash=digest(CONFIG),
            ),
            environment=dict(
                python=platform.python_version(),
                os=platform.platform(),
                numpy=numpy.__version__,
                scipy=scipy.__version__,
                pyarrow=pyarrow.__version__,
                ruff=command(".venv/Scripts/ruff.exe", "--version"),
                pythonpath=os.getenv("PYTHONPATH"),
                openblas_threads=1,
                omp_threads=1,
            ),
            hardware=dict(
                cpu=platform.processor(), ram="15.73 GiB (phase0 inventory)", gpu=None
            ),
            access=dict(
                state="dev",
                timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),
                actor_or_runner="codex model=gpt-6.3-astra effort=high task_407caac3f108",
            ),
            sources=dict(hashes=scripts),
            artifacts=dict(
                hashes=artifacts,
                superseded={
                    ds + "_pairs.json": ds + "_pairs_v2.json"
                    for ds in DATA
                    if (OUT / (ds + "_pairs.json")).is_file()
                },
                reason="Earlier block CI removed a cross-sectional mean. Use only v2 for H1 pairs.",
            ),
            certification=False,
            training=False,
            hash_rule="SHA-256 of exact bytes. Aggregates use sorted compact UTF-8 JSON path-to-hash maps. Manifest excluded from itself and hashed externally.",
        )
        put("manifest.json", line)
    m = read(seal)
    assert scripts == m["sources"]["hashes"] and artifacts == m["artifacts"]["hashes"]
    assert refs == m["inputs"]["hashes"] and digest(refs) == m["inputs"]["data_hash"]
    assert (
        digest(m["config"])
        == m["config_hash"]
        == m["inputs"]["config_hash"]
        == digest(CONFIG)
    )
    assert digest(artifacts) == m["output_hash"]
    print(
        "PASS",
        len(scripts),
        "sources",
        len(artifacts),
        "outputs",
        len(refs),
        "references",
        sha(seal),
    )


if __name__ == "__main__":
    assert len(sys.argv) == 1
    main()
