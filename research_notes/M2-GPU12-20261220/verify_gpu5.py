"""Independent read-only comparison of GPU.5 receipts and optional manifest creation."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent


def canonical(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def file_digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate() -> dict:
    reg = Path("outputs/role48_dev_20261220_v1/registration.json")
    binding = json.loads(reg.read_bytes())["inputs"]
    check(
        file_digest(reg)
        == "46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c",
        "registration",
    )
    for path, h in binding["code"].items():
        check(file_digest(Path(path)) == h, path)
    base = Path("outputs/m1_prod_dryrun_20261210")
    common = {}
    files = {}
    for mode in ("python", "numba", "cuda"):
        path = HERE / f"dev5-{mode}.json"
        d = json.loads(path.read_bytes())
        files[path.name] = file_digest(path)
        check(d["mode"] == mode and len(d["runs"]) == 2, mode)
        for key in (
            "git",
            "code",
            "config",
            "inputs",
            "registration",
            "data_hash",
            "trace",
            "python",
            "os",
            "numpy",
        ):
            check(d[key] == common.setdefault(key, d[key]), f"{mode} {key}")
        check(
            d["registration"] == file_digest(reg)
            and d["data_hash"]
            == file_digest(base / "stage_4_10_to_4_18_manifest.json"),
            "inputs",
        )
        check(d["config_hash"] == canonical(d["config"]), "config")
        for filename, h in d["code"].items():
            check(file_digest(HERE / filename) == h, filename)
        cfg = d["config"]
        check(
            cfg["epochs"] == 400
            and cfg["width"] == 10
            and cfg["seeds"] == [13, 37, 101]
            and cfg["snapshots"] == ["T01", "T02"],
            "scope",
        )
        check(
            set(d["trace"])
            == {f"{sid}-{seed}" for sid in cfg["snapshots"] for seed in cfg["seeds"]},
            "seed inventory",
        )
        for sid in cfg["snapshots"]:
            check(
                file_digest(base / "snapshots" / sid / "snapshot_edges.parquet")
                == binding["snapshot_files"][sid]
                == d["inputs"][sid]["parquet"],
                sid,
            )
        for key, records in d["trace"].items():
            check(
                len(records) == 40
                and all(
                    len(row) == 3 and all(len(bytes.fromhex(h)) == 32 for h in row)
                    for row in records
                ),
                key,
            )
        for run in d["runs"]:
            check(
                run["sha256"] == canonical(d["trace"]) and run["wall_s"] > 0,
                "hash or time",
            )
            if mode != "cuda":
                check(len({stat["pid"] for stat in run["stats"]}) == 2, "CPU pool")
        print(
            mode, d["setup_s"], [r["wall_s"] for r in d["runs"]], canonical(d["trace"])
        )
    files["verify_gpu5.py"] = file_digest(Path(__file__))
    return dict(
        experiment_id="gpu5-dev-t01-t02-replay-1",
        protocol_version="v1-draft",
        git=d["git"],
        inputs=dict(
            data_hash=d["data_hash"],
            snapshot_hash=canonical(
                {sid: x["parquet"] for sid, x in d["inputs"].items()}
            ),
            entity_map_hash=canonical(
                {sid: x["entities"] for sid, x in d["inputs"].items()}
            ),
            relation_map_hash=canonical(
                {sid: x["relations"] for sid, x in d["inputs"].items()}
            ),
            query_hash=canonical([]),
            config_hash=d["config_hash"],
            code=d["code"],
            registration=d["registration"],
        ),
        seed=None,
        training_seeds=cfg["seeds"],
        environment=dict(
            python=d["python"],
            os=d["os"],
            numpy=d["numpy"],
            numba="0.61.2",
            cuda="NVRTC 12.9.86",
            driver="621.14",
        ),
        hardware=dict(cpu="Intel Core i5-12450H", gpu="RTX 2050", ram="16 GB"),
        artifacts=dict(hashes=files),
        access=dict(state="dev", timestamp=d["start"], actor_or_runner="gpu5.py"),
        trace_sha256=canonical(d["trace"]),
    )


if __name__ == "__main__":
    result = validate()
    path = HERE / "dev5-manifest.json"
    if sys.argv[1:] == ["--create"]:
        with path.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2)
    if path.exists():
        check(json.loads(path.read_bytes()) == result, "manifest")
