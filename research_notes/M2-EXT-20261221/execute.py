"""Register and run exactly one stage. E3 needs a separate reviewed E2 report."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from external import (
    a,
    require,
    OUT,
    ROOT,
    SETS,
    ARMS,
    Graph,
    controls,
    sha,
    read_checkpoint,
    write_checkpoint,
    dump,
)
from engine import (
    job,
    train,
    gpu,
    capacity,
    free_bytes,
    KERNEL,
    BATCH,
    CHUNK,
    WORKERS,
)
from prepare import load, witness, PINS

HERE = Path(__file__).resolve().parent
CATALOG = "8b929d40ec2a138b9536cd905fd67cffb6ec599cd9bf601808d6da414e7439b0"
PILOT = (*SETS, "FACT_S5", "RELATION_S5")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def catalog() -> Graph:
    here = OUT / "e1" / "catalog.json"
    require(sha(here) == CATALOG, "E1 catalog changed")
    data = json.loads(here.read_bytes())
    for name, pin in PINS.items():
        require(sha(OUT / "archives" / name) == pin, "archive mismatch")
    return data


def sources() -> dict[str, str]:
    measurement = Path(a.__file__).parent
    files = [HERE / k for k in ("engine.py", "external.py", "execute.py", "prepare.py")]
    files.extend(
        [
            KERNEL,
            KERNEL.with_name("device.py"),
            Path(a.__file__),
            measurement / "planning/controls.py",
            measurement / "step3/methods.py",
            measurement.parent / "D6-D10.md",
            ROOT / "docs/M2_EXTERNAL_BENCHMARK_PLAN.md",
            ROOT / "amendments/AMEND-2026-012.yaml",
            ROOT / "configs/protocol_v1.yaml",
            ROOT / "src/kg_pipeline/hashing.py",
            ROOT / "src/kge/model.py",
            ROOT / "src/kge/math_utils.py",
            Path(a.cf.__file__),
        ]
    )
    hashes = {f.relative_to(ROOT).as_posix(): sha(f) for f in files}
    require(
        hashes["research_notes/M2-B5-20261213/D6-D10.md"]
        == "30c86f504f03645b9376b33405bc98944f6cc789878bac084f2eb573191c03fe",
        "D6-D10 changed",
    )
    require(
        hashes["docs/M2_EXTERNAL_BENCHMARK_PLAN.md"]
        == "4f1099049ac29112facb0834827ad6a00ce29de0b3db91a337394aa3c8e5573f",
        "plan changed",
    )
    return hashes


def register(folder: Path, stage: str, review: Path | None = None) -> None:
    import ctypes

    data = catalog()["snapshots"]
    require(stage in ("E1", "E2", "E3"), "stage")
    approval = None
    if stage == "E3":
        require(review is not None and review.is_file(), "E2 review required")
        doc = json.loads(review.read_bytes())
        require(
            doc["ready"] is True
            and doc["catalog"] == CATALOG
            and doc["sources"] == sources(),
            "E2 review mismatch",
        )
        pilot = review.parent
        require(
            sha(pilot / "manifest.json") == doc["manifest"]
            and json.loads((pilot / "registration.json").read_bytes())["stage"] == "E2",
            "pilot mismatch",
        )
        validate_manifest(pilot)
        approval = sha(review)
    if stage != "E1":
        folder.mkdir()

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    gpu_info = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total",
            "--format=csv,noheader",
        ],
        text=True,
    ).strip()
    ram = (ctypes.c_ulonglong * 8)()
    ram[0] = ctypes.sizeof(ram)
    require(
        bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ram))),
        "RAM query",
    )
    cfg = dict(
        stage=stage,
        seeds=list(a.SEEDS),
        batch=BATCH,
        chunk=CHUNK,
        workers=WORKERS,
        repeats=2 if stage == "E2" else 1,
        epochs={"E1": 0, "E2": 20, "E3": 400}[stage],
        growth="1/10",
        dose="1/2",
        review=approval,
        code=sources(),
    )
    reg = dict(
        experiment_id=folder.name,
        protocol_version="v1-draft",
        stage=stage,
        config=cfg,
        seed=None,
        git=dict(
            commit=git("rev-parse", "HEAD"),
            dirty_state=bool(git("status", "--porcelain", "--untracked-files=normal")),
        ),
        inputs=dict(
            data_hash=a.sha256_json(PINS),
            snapshot_hash=CATALOG,
            query_hash=None,
            entity_map_hash=a.sha256_json(
                {k: v["hashes"]["entities.json"] for k, v in data.items()}
            ),
            relation_map_hash=a.sha256_json(
                {k: v["hashes"]["relations.json"] for k, v in data.items()}
            ),
            config_hash=a.sha256_json(cfg),
        ),
        environment=dict(
            python=platform.python_version(),
            os=platform.platform(),
            numpy=np.__version__,
        ),
        hardware=dict(cpu=platform.processor(), ram=int(ram[1]), gpu=gpu_info),
        access=dict(state="dev", timestamp=now(), actor_or_runner="execute.py"),
    )
    dump(folder / "registration.json", reg)
    if stage == "E1":
        finish(folder, reg)
    print(sha(folder / "registration.json"), flush=True)


def finish(folder: Path, reg: Graph) -> None:
    files = {
        f.relative_to(folder).as_posix(): sha(f)
        for f in folder.rglob("*")
        if f.is_file()
    }
    dump(
        folder / "manifest.json",
        dict(**reg, finished=now(), artifacts=dict(hashes=files)),
    )


def validate_manifest(folder: Path) -> None:
    doc = json.loads((folder / "manifest.json").read_bytes())
    for name, digest in doc["artifacts"]["hashes"].items():
        require(sha(folder / name) == digest, "artifact mismatch: " + name)


def batches(ds: str, stage: str, base: Graph, data: Graph) -> Any:
    domain = f"ext-v1|{stage}|{ds}"
    if ds.endswith("_S5"):
        require(stage == "E2", "S5 pilot only")
        yield "size", [(i, "size", base) for i in range(12)], {}
        return
    for first in range(0, 2 if stage == "E2" else 16, 2):
        rows = []
        targets = {}
        for b in (first, first + 1):
            graphs, meta = controls(base, domain, b)
            require(
                witness(graphs, meta) == data["checks"][f"{domain}|{b}"],
                "control mismatch",
            )
            targets[str(b)] = {k: v["targets"] for k, v in meta.items()}
            rows.extend((b, arm, graphs[arm]) for arm in ARMS)
        for group in ("base", "growth"):
            yield (
                f"{first:02}_{group}",
                [r for r in rows if (r[1] in ARMS[:2]) == (group == "base")],
                targets,
            )


def binding(pin: str, ds: str, label: str, trial: int) -> str:
    return a.sha256_json([pin, ds, label, trial])


def run(folder: Path, pin: str) -> None:
    validate_manifest(OUT / "e1")
    data = catalog()
    require(
        sha(folder / "registration.json") == pin
        and not (folder / "manifest.json").exists(),
        "registration or completed run",
    )
    reg = json.loads((folder / "registration.json").read_bytes())
    cfg = reg["config"]
    stage = reg["stage"]
    require(
        stage in ("E2", "E3")
        and cfg["code"] == sources()
        and reg["inputs"]["snapshot_hash"] == CATALOG,
        "registration changed",
    )
    require(stage == "E2" or cfg["review"], "missing E2 review")
    require(
        shutil.disk_usage(folder).free >= (25 if stage == "E3" else 6) * 1024**3, "disk"
    )
    with gpu() as kernel:
        for ds in PILOT if stage == "E2" else SETS:
            base = load(OUT / "e1", ds, data["snapshots"][ds])
            for label, rows, targets in batches(ds, stage, base, data):
                first = None
                for trial in range(cfg["repeats"]):
                    dest = folder / f"{ds}-{label}-{trial}"
                    desc = dest.with_suffix(".receipt")
                    key = binding(pin, ds, label, trial)
                    if desc.exists():
                        rec = json.loads(desc.read_bytes())
                        require(
                            sha(dest.with_suffix(".json")) == rec["checkpoint"],
                            "receipt mismatch",
                        )
                        arrays = read_checkpoint(dest, key)
                        require(
                            payload_hash(arrays) == rec["payload"], "payload mismatch"
                        )
                        del arrays
                    else:
                        require(
                            not dest.with_suffix(".npz").exists(),
                            "incomplete checkpoint, preserve and use fresh run",
                        )
                        print("begin", dest.name, now(), flush=True)
                        t = time.perf_counter()
                        jobs = [
                            job(g, seed, f"ext-v1|{stage}|{ds}|{b}|{arm}")
                            for b, arm, g in rows
                            for seed in a.SEEDS
                        ]
                        j = jobs[0]
                        size = capacity(
                            len(j.ids), len(j.labels), len(j.edges), free_bytes()
                        )
                        stats = []
                        arrays = {}
                        for i in range(0, len(jobs), size):
                            ee, rr, loss, info = train(
                                kernel, jobs[i : i + size], cfg["epochs"]
                            )
                            stats.append(info)
                            for k in range(len(ee)):
                                for prefix, arr in zip(
                                    ("e", "r", "loss"), (ee, rr, loss), strict=True
                                ):
                                    arrays[f"{prefix}_{i + k}"] = arr[k]
                            del ee, rr, loss
                        write_checkpoint(dest, key, arrays)
                        payload = payload_hash(arrays)
                        del jobs, arrays
                        train_s = time.perf_counter() - t
                        require(
                            payload_hash(read_checkpoint(dest, key)) == payload,
                            "round trip",
                        )
                        rec = dict(
                            checkpoint=sha(dest.with_suffix(".json")),
                            payload=payload,
                            seconds=train_s,
                            stats=stats,
                            targets=targets,
                            finished=now(),
                            free_disk=shutil.disk_usage(folder).free,
                        )
                        dump(desc, rec)
                    hashes = (
                        rec["payload"],
                        [h for row in rec["stats"] for h in row["schedules"]],
                    )
                    require(first is None or first == hashes, "pilot replay mismatch")
                    first = hashes
                    print(
                        "done", dest.name, round(rec["seconds"], 2), now(), flush=True
                    )
    require(cfg["code"] == sources(), "code changed during run")
    finish(folder, reg)
    validate_manifest(folder)


def payload_hash(arrays: dict[str, np.ndarray]) -> str:
    h = hashlib.sha256()
    for k in sorted(arrays):
        h.update(k.encode())
        h.update(np.ascontiguousarray(arrays[k]))
    return h.hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["E1", "E2", "E3", "run"])
    parser.add_argument("folder")
    parser.add_argument("--review", type=Path)
    parser.add_argument("--pin")
    args = parser.parse_args()
    require(args.folder.isidentifier(), "invalid run id")
    if args.action == "run":
        run(OUT / args.folder, args.pin)
    else:
        register(OUT / args.folder, args.action, args.review)
