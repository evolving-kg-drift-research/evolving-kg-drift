"""Read-only by default. Audit hashes without reconstructing Dev training."""

from __future__ import annotations

import hashlib
import json
import sys
from statistics import median

from lab9 import HERE, KEYS, PIN, ROOT, check, registration, sha


def canonical(obj: object) -> str:
    return hashlib.sha256(
        json.dumps(
            obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def validate() -> dict:
    head = registration()
    b = head["inputs"]
    data = {}
    files = {}
    for case in ("matrix", "confirm", "ahead", "batch"):
        path = HERE / (case + ".json")
        files[path.name] = sha(path)
        d = json.loads(path.read_bytes())
        data[case] = d
        check(d["pin"] == PIN and d["keys"] == [list(k) for k in KEYS], case)
        check(
            d["plans"] == [head["schedule"]["_".join(map(str, k))] for k in KEYS],
            "plan",
        )
        check(d["priority"] == "Idle" and d["affinity"] == 0xFAA, "process config")
        # The receipts inventory all siblings, including unrelated scripts under
        # construction. Bind each entry point and every local module it imports.
        deps = {"lab9.py", case + "9.py"}
        if case in ("ahead", "confirm"):
            deps.add("matrix9.py")
        for name in deps:
            check(sha(HERE / name) == d["source"][name], name)
    for sid in ("T01", "T02"):
        check(
            sha(
                ROOT
                / "outputs/m1_prod_dryrun_20261210/snapshots"
                / sid
                / "snapshot_edges.parquet"
            )
            == b["snapshot_files"][sid],
            sid,
        )
    mat = data["matrix"]
    check(
        len(mat["rows"]) == 9
        and {(x["workers"], x["prefetch"]) for x in mat["rows"]}
        == {(w, p) for w in (3, 4, 6) for p in (2, 4, 8)},
        "matrix",
    )
    for cell in mat["rows"]:
        check(
            len(cell["runs"]) == 3
            and all(x["sha"] == mat["oracle"] for x in cell["runs"]),
            "slots",
        )
        print(
            cell["workers"],
            cell["prefetch"],
            median(x["seconds"] for x in cell["runs"]),
        )
    confirm = data["confirm"]["runs"]
    check(len(confirm) == 6 and len({x["sha"] for x in confirm}) == 1, "width 10")
    for w, p in ((3, 2), (3, 8), (6, 2)):
        values = [
            x["seconds"] for x in confirm if (x["workers"], x["prefetch"]) == (w, p)
        ]
        check(len(values) == 2, "confirmation")
        print("width10", w, p, values, median(values))
    ahead = data["ahead"]["runs"]
    check(
        len(ahead) == 6
        and all(
            x["proof"] == ahead[0]["proof"]
            and x["sha"] == canonical(x["proof"])
            and x["proof"][0]["slots"] == mat["oracle"]
            for x in ahead
        ),
        "ahead",
    )
    for active in (False, True):
        rows = [x for x in ahead if x["ahead"] == active]
        check(len(rows) == 3, "repetitions")
        print(
            "ahead",
            active,
            median(x["seconds"] for x in rows),
            median(x["wait"][1] for x in rows),
        )
    batch = data["batch"]
    check(
        len(batch["reference"]) == 84
        and all(
            len(t) == 3 and all(len(bytes.fromhex(h)) == 32 for h in t)
            for t in batch["reference"]
        ),
        "A1",
    )
    check(
        [x["size"] for x in batch["runs"]] == [42, 21, 21, 42, 42, 21, 21, 42], "order"
    )
    for row in batch["runs"]:
        check(
            row["sha"] == canonical(batch["reference"])
            and 0 <= row["age_s"] < 0.14
            and row["elapsed_s"] > 0,
            "trial",
        )
        check(
            len(row["stats"]) * row["size"] == 42
            and all(
                s["slot_h2d_transfers"] == 2 and s["windows"] == 2 for s in row["stats"]
            ),
            "batch size",
        )
    for size in (21, 42):
        values = [x["elapsed_s"] for x in batch["runs"][2:] if x["size"] == size]
        print("CUDA", size, values, median(values))
    print(
        "boundary",
        [(x["boundary"], round(x["age_s"] + x["elapsed_s"], 3)) for x in batch["runs"]],
    )
    code = {p.name: sha(p) for p in HERE.glob("*.py")}
    parent = ROOT / "research_notes/M2-GPU12-20261220"
    code.update(
        {
            p.name: sha(p)
            for p in parent.glob("*.py")
            if p.stem in ("gpu5", "gpu6", "gpu7", "gpu73", "backend")
        }
    )
    configs = {
        case: {
            k: v
            for k, v in record.items()
            if k
            in (
                "epochs",
                "width",
                "warmups",
                "priority",
                "affinity",
                "keys",
                "workers",
                "prefetch",
            )
        }
        for case, record in data.items()
    }
    configs.update(
        matrix_cells=[[w, p] for w in (3, 4, 6) for p in (2, 4, 8)],
        seeds=[13, 37, 101],
        sizes=[21, 42],
    )
    return dict(
        experiment_id="gpu9-t01-micro",
        protocol_version="v1-draft",
        git=batch["git"],
        inputs=dict(
            data_hash=b["data_hash"],
            snapshot_hash=b["snapshot_hash"],
            entity_map_hash=b["entity_map_hash"],
            relation_map_hash=b["relation_map_hash"],
            query_hash=canonical([]),
            config_hash=canonical(configs),
            registration=PIN,
            code=code,
        ),
        seed=None,
        training_seeds=[13, 37, 101],
        config=configs,
        environment=dict(
            python=batch["python"],
            os=b["environment"]["os"],
            cuda=b["environment"]["cuda"],
        ),
        hardware=dict(
            cpu="Intel Core i5-12450H", ram="16 GB", gpu=b["environment"]["gpu_device"]
        ),
        artifacts=dict(hashes=files),
        access=dict(
            state="dev",
            timestamp=batch["finished"],
            actor_or_runner="GPU.9 isolated benchmarks",
        ),
    )


if __name__ == "__main__":
    result = validate()
    dest = HERE / "manifest.json"
    if sys.argv[1:] == ["--create"]:
        with dest.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2)
    check(json.loads(dest.read_bytes()) == result, "manifest")
