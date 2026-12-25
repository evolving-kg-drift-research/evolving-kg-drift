"""Locked independent 48-block Dev role study. Run at repository root."""

from __future__ import annotations

import json
from hashlib import sha256
import os
import platform
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
M = Path("research_notes/M2-B5-20261213/measurement")
D = Path("research_notes/M2-B22-20261220")
OUT = Path("outputs/role48_dev_20261220_v1")
sys.path.insert(0, str(M.resolve()))
import b1_contract as c  # noqa: E402
from b1_contract import a, check, sha256_file, sha256_json  # noqa: E402
import numpy as np  # noqa: E402

Row = dict[str, Any]
CFG = json.loads((HERE / "design.json").read_bytes())
c.PAIRS = CFG["pairs"]
Key = tuple[str, str, str, int]


def save(p: Path, obj: Row) -> None:
    with p.open("x", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, sort_keys=True, indent=2, allow_nan=False)


def keys() -> list[Key]:
    return list(product(CFG["pairs"], CFG["families"], CFG["replicas"], range(48)))


def name(key: Key) -> str:
    return "_".join(map(str, key))


def domains(key: Key) -> list[str]:
    return [
        sha256_json([CFG["version"], *key, "cal" if j < 6 else "eval", j])
        for j in range(7)
    ]


def jobs(specs: Row, key: Key) -> tuple[list, Row]:
    g, n, counts = specs[key[0]]
    plans = []
    meta = dict(key=list(key), domains=domains(key), graphs={}, fallback=[])
    for j, domain in enumerate(meta["domains"]):
        growth, _, fallback = a.build_synthetic_extension_graph(
            g,
            n,
            counts,
            skew=key[1] == "degree",
            ext_domain="topology/" + domain,
            prefix="B1_" + domain,
        )
        meta["fallback"].append(fallback)
        for arm, graph in (("base", g), ("growth", growth)):
            label = f"{j}_{arm}"
            meta["graphs"][label] = sha256_json(graph["triples"])
            for seed in a.SEEDS:
                plans.append((label, graph, seed, domain))
    plans.sort(key=lambda job: sha256_json(["role48-order", *key, job[0], job[2]]))
    meta["order"] = [[j[0], j[2]] for j in plans]
    check(len(plans) == 42 and len(set((j[0], j[2]) for j in plans)) == 42, "jobs")
    return plans, meta


def bind() -> tuple[Row, Row]:
    check(
        CFG["pairs"] == {"T01": "T02", "T02": "T03"}
        and CFG["blocks"] == 48
        and CFG["seeds"] == list(a.SEEDS)
        and a.LR == 0.01
        and a.MARGIN == 2,
        "design",
    )
    specs, b = c.inputs()
    check(
        len(keys()) == len(set(keys())) == 384
        and 42 * len(keys()) == CFG["trains"] == 16128,
        "budget",
    )
    dom = {d for k in keys() for d in domains(k)}
    prior = {c.domain(k, j) for k in keys() if k[-1] < 16 for j in range(7)}
    check(len(dom) == 2688 and not dom.intersection(prior), "domain reuse")
    paths = [
        HERE / "design.json",
        HERE / "run.py",
        D / "models.py",
        D / "source.py",
        D / "plan.json",
        Path("src/kg_pipeline/hashing.py"),
        Path("amendments/AMEND-2026-010.yaml"),
    ]
    b["code"].update(
        {p.resolve().relative_to(Path.cwd()).as_posix(): sha256_file(p) for p in paths}
    )
    b.pop("config_hash")
    b["environment"] = dict(
        python=platform.python_version(),
        numpy=np.__version__,
        pyarrow=sys.modules["pyarrow"].__version__,
        os=platform.platform(),
    )
    b["config_hash"] = sha256_json([CFG, b])
    return specs, b


def train(job: tuple) -> tuple:
    start = a.utc_now_iso()
    label, seed, ent, rel = a.train_worker(job)
    old = job[1]["entities"]
    rows = [i for i, e in enumerate(old) if not e.startswith("B1_" + job[3] + "_")]
    return (
        label,
        seed,
        ent[rows],
        dict(
            start=start,
            end=a.utc_now_iso(),
            pid=os.getpid(),
            label=label,
            seed=seed,
            entities=sha256(ent.tobytes()).hexdigest(),
            relations=sha256(rel.tobytes()).hexdigest(),
        ),
    )


def verify(out: Path, key: Key, b: Row) -> Row:
    path = out / (name(key) + ".npz")
    receipt = json.loads(path.with_suffix(".json").read_bytes())
    check(
        receipt["config_hash"] == b["config_hash"]
        and receipt["sha256"] == sha256_file(path)
        and receipt["key"] == list(key)
        and len(receipt["jobs"]) == 42,
        name(key),
    )
    return receipt


def execute(specs: Row, b: Row, resume: bool) -> None:
    header = json.loads((OUT / "registration.json").read_bytes())
    check(
        header["inputs"] == b
        and header["config"] == CFG
        and not (OUT / "manifest.json").exists(),
        "binding or complete",
    )
    if not resume:
        save(OUT / "started.json", dict(at=a.utc_now_iso(), binding=b["config_hash"]))
    check((OUT / "started.json").exists(), "not started")
    with ProcessPoolExecutor(max_workers=10) as pool:
        for idx, key in enumerate(keys(), 1):
            dest = OUT / (name(key) + ".npz")
            if dest.exists() or dest.with_suffix(".json").exists():
                check(resume, "prior block")
                verify(OUT, key, b)
                continue
            plan, meta = jobs(specs, key)
            check(sha256_json(meta) == header["schedule"][name(key)], "plan changed")
            raw = {}
            receipt = []
            ids = specs[key[0]][0]["entities"]
            for job, result in zip(plan, pool.map(train, plan), strict=True):
                label, seed, matrix, info = result
                check(
                    label == job[0]
                    and seed == job[2]
                    and matrix.shape == (len(ids), 64),
                    "worker",
                )
                check(
                    [
                        e
                        for e in job[1]["entities"]
                        if not e.startswith("B1_" + job[3] + "_")
                    ]
                    == ids,
                    "ID order",
                )
                raw[label, seed] = matrix
                receipt.append(info)
            arrays = {
                label: np.stack([raw[label, s] for s in a.SEEDS])
                for label in sorted(meta["graphs"])
            }
            c.unique_weights(arrays)
            with dest.open("xb") as f:
                np.savez(f, meta=json.dumps(meta, sort_keys=True), **arrays)
            save(
                dest.with_suffix(".json"),
                dict(
                    key=list(key),
                    config_hash=b["config_hash"],
                    sha256=sha256_file(dest),
                    jobs=receipt,
                ),
            )
            print(a.utc_now_iso(), idx, idx * 42, name(key), flush=True)
    check(bind()[1] == b, "inputs changed")
    for key in keys():
        verify(OUT, key, b)
    hashes = {
        p.name: sha256_file(p) for p in OUT.iterdir() if p.suffix in (".json", ".npz")
    }
    save(
        OUT / "manifest.json",
        dict(
            experiment_id=OUT.name,
            protocol_version="v1-draft",
            config=CFG,
            inputs=b,
            seed=None,
            training_seeds=list(a.SEEDS),
            git=header["git"],
            environment=b["environment"],
            hardware=dict(cpu=platform.processor(), ram=None, workers=10),
            access=dict(
                state="dev", timestamp=a.utc_now_iso(), actor_or_runner="run.py"
            ),
            artifacts=dict(hashes=hashes),
            completed=16128,
        ),
    )


if __name__ == "__main__":
    specs, binding = bind()
    action = sys.argv[1]
    if action == "register":
        schedule = {name(k): sha256_json(jobs(specs, k)[1]) for k in keys()}
        OUT.mkdir(exist_ok=False)
        save(
            OUT / "registration.json",
            dict(
                config=CFG,
                inputs=binding,
                git=a.get_git_info(Path.cwd()),
                schedule=schedule,
                registered=a.utc_now_iso(),
            ),
        )
        print(sha256_file(OUT / "registration.json"))
    elif action in ("execute", "resume"):
        check(
            sha256_file(OUT / "registration.json") == sys.argv[2], "registration hash"
        )
        execute(specs, binding, action == "resume")
    else:
        raise ValueError("register/execute/resume")
