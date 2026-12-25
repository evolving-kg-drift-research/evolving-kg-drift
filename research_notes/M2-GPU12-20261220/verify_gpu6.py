"""Validate archived Python weights and both acceleration receipts without scientific scoring."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from typing import Any

from verify_gpu5 import HERE, canonical, check, file_digest

import numpy as np

ROOT = HERE.parents[1]
RUN = ROOT / "outputs/role48_dev_20261220_v1"
BLOCK = "T01_degree_A_0"


def validate() -> dict[str, Any]:
    reg = RUN / "registration.json"
    check(
        file_digest(reg)
        == "46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c",
        "registration",
    )
    header = json.loads(reg.read_bytes())
    b = header["inputs"]
    for path, h in b["code"].items():
        check(file_digest(ROOT / path) == h, path)
    receipt = RUN / (BLOCK + ".json")
    original = json.loads(receipt.read_bytes())
    npz = RUN / (BLOCK + ".npz")
    check(
        file_digest(npz) == original["sha256"]
        and original["config_hash"] == b["config_hash"],
        "registered output",
    )
    jobs = original["jobs"]
    seeds = [13, 37, 101]
    check(len(jobs) == 42, "jobs")
    ref = {}
    with np.load(npz, allow_pickle=False) as raw:
        meta = json.loads(str(raw["meta"]))
        check(
            canonical(meta) == header["schedule"][BLOCK]
            and meta["key"] == original["key"] == ["T01", "degree", "A", 0],
            "schedule",
        )
        check(meta["order"] == [[j["label"], j["seed"]] for j in jobs], "job order")
        check(
            set(raw.files)
            == {"meta"}
            | {f"{i}_{arm}" for i in range(7) for arm in ("base", "growth")},
            "inventory",
        )
        for job in jobs:
            label, s = job["label"], job["seed"]
            arr = raw[label]
            check(arr.shape == (3, 296, 64) and arr.dtype == np.float64, label)
            ref[f"{label}-{s}"] = [
                job["entities"],
                job["relations"],
                hashlib.sha256(arr[seeds.index(s)].tobytes()).hexdigest(),
            ]
    check(len(ref) == 42, "coverage")
    t0 = min(datetime.fromisoformat(j["start"]) for j in jobs)
    t1 = max(datetime.fromisoformat(j["end"]) for j in jobs)
    print(
        "Historical Python span",
        (t1 - t0).total_seconds(),
        "workers",
        len({j["pid"] for j in jobs}),
    )
    common = {}
    artifacts = {
        p.name: file_digest(p)
        for p in (HERE / "verify_gpu5.py", HERE / "verify_gpu6.py")
    }
    for mode in ("numba", "cuda"):
        file = HERE / f"dev6-{mode}.json"
        artifacts[file.name] = file_digest(file)
        d = json.loads(file.read_bytes())
        for k in ("trace", "inputs", "config", "code", "git", "python", "numpy", "os"):
            check(common.setdefault(k, d[k]) == d[k], k)
        check(d["mode"] == mode and d["final"] == ref, mode)
        for path, h in d["code"].items():
            check(file_digest(HERE / path) == h, path)
        inputs = d["inputs"]
        check(
            inputs["registration"] == file_digest(reg)
            and inputs["plan"] == canonical(meta)
            and inputs["receipt"] == file_digest(receipt)
            and inputs["arrays"] == file_digest(npz),
            "bindings",
        )
        base = ROOT / "outputs/m1_prod_dryrun_20261210"
        check(
            inputs["manifest"]
            == file_digest(base / "stage_4_10_to_4_18_manifest.json"),
            "data",
        )
        for sid in ("T01", "T02"):
            check(
                file_digest(base / "snapshots" / sid / "snapshot_edges.parquet")
                == inputs["inputs"][sid]["parquet"]
                == b["snapshot_files"][sid],
                sid,
            )
        cfg = d["config"]
        check(
            d["config_hash"] == canonical(cfg)
            and cfg["key"] == meta["key"]
            and cfg["epochs"] == 400
            and cfg["width"] == 10
            and cfg["seeds"] == seeds,
            "config",
        )
        check(
            set(d["trace"]) == set(ref) and canonical(d["trace"]) == d["trace_hash"],
            "trace",
        )
        for key, rows in d["trace"].items():
            check(
                len(rows) == 40
                and rows[-1][:2] == ref[key][:2]
                and all(
                    len(row) == 3 and all(len(bytes.fromhex(x)) == 32 for x in row)
                    for row in rows
                ),
                key,
            )
        check(
            sum(x["models"] for x in d["stats"]) == 42 and d["wall_s"] > 0, "execution"
        )
        if mode == "numba":
            check(
                len({x["pid"] for x in d["stats"]}) == 2 and len(d["stats"]) == 21,
                "pool",
            )
        else:
            check(
                len(d["stats"]) == 1 and cfg["cuda_batch"] == 21 and d["capacity"] > 0,
                "batch",
            )
        print(
            mode,
            d["setup_s"],
            d["wall_s"],
            d["capacity"],
            d["trace_hash"],
            d["start"],
            d["end"],
        )
        print(
            {
                k: sum(x[k] for x in d["stats"])
                for k in ("cpu_s", "init_s", "schedule_s", "update_s")
            }
        )
    maps = inputs["maps"]
    check(set(maps) == set(meta["graphs"]), "maps")
    return dict(
        experiment_id="gpu6-T01-degree-A-0",
        protocol_version="v1-draft",
        git=d["git"],
        inputs=dict(
            data_hash=inputs["manifest"],
            snapshot_hash=canonical(inputs["inputs"]),
            entity_map_hash=canonical({s: v[0] for s, v in maps.items()}),
            relation_map_hash=canonical({s: v[1] for s, v in maps.items()}),
            config_hash=d["config_hash"],
            query_hash=canonical([]),
            plan=canonical(meta),
            code=d["code"],
            registration=inputs["registration"],
            receipt=inputs["receipt"],
            arrays=inputs["arrays"],
        ),
        seed=None,
        training_seeds=seeds,
        environment=dict(
            python=d["python"],
            os=d["os"],
            numpy=d["numpy"],
            numba="0.61.2",
            cuda="NVRTC 12.9.86",
            driver="621.14",
        ),
        hardware=dict(cpu="Intel Core i5-12450H", ram="16 GB", gpu="RTX 2050"),
        artifacts=dict(hashes=artifacts),
        access=dict(
            actor_or_runner="gpu6.py",
            state="dev",
            timestamp=json.loads((HERE / "dev6-numba.json").read_bytes())["start"],
        ),
        trace_sha256=d["trace_hash"],
        historical_seconds=(t1 - t0).total_seconds(),
    )


if __name__ == "__main__":
    manifest = validate()
    target = HERE / "dev6-manifest.json"
    if sys.argv[1:] == ["--create"]:
        with target.open("x", encoding="utf8") as f:
            json.dump(manifest, f, indent=2)
    check(json.loads(target.read_bytes()) == manifest, "manifest")
