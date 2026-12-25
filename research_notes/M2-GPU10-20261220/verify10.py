"""Independent hash and timing audit for GPU.10. No training and no scoring."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from statistics import mean

import numpy as np

from lab9 import OUT, PIN, ROOT, check, registration, sha

HERE = Path(__file__).resolve().parent


def read(p: Path) -> dict:
    return json.loads(p.read_bytes())


def canonical(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def audit() -> tuple:
    h = registration()
    plan = read(HERE / "design-v1.json")
    summary = read(HERE / "summary.json")
    check(
        sha(HERE / "design-v1.json") == summary["design"]
        and plan["registration"] == PIN,
        "design",
    )
    check(canonical(plan["config"]) == plan["config_hash"], "config")
    for name, digest in plan["source"].items():
        check(sha(ROOT / name) == digest, name)
    check(summary["archive"] == sha(OUT / "manifest.json"), "archive")
    m = read(OUT / "manifest.json")
    check(m["completed"] == 16128 and h["inputs"] == m["inputs"], "completion")
    for sid in ("T01", "T02", "T03"):
        pq = (
            ROOT
            / "outputs/m1_prod_dryrun_20261210/snapshots"
            / sid
            / "snapshot_edges.parquet"
        )
        check(
            sha(pq)
            == h["inputs"]["snapshot_files"][sid]
            == plan["inputs"][sid]["parquet"],
            sid,
        )
    artifacts = {name: sha(HERE / name) for name in ("design-v1.json", "summary.json")}
    report = {}
    refs = {}
    for block, p in plan["plans"].items():
        check(p["schedule"] == h["schedule"][block], "schedule")
        for ext in (".npz", ".json"):
            name = block + ext
            check(sha(OUT / name) == m["artifacts"]["hashes"][name], name)
        receipt = read(OUT / (block + ".json"))
        check(
            receipt["config_hash"] == m["inputs"]["config_hash"]
            and receipt["sha256"] == sha(OUT / (block + ".npz")),
            block,
        )
        ref = {}
        with np.load(OUT / (block + ".npz"), allow_pickle=False) as raw:
            meta = json.loads(str(raw["meta"]))
            check(
                canonical(meta) == p["schedule"]
                and meta["order"] == [[j["label"], j["seed"]] for j in receipt["jobs"]],
                "order",
            )
            for j in receipt["jobs"]:
                label, seed = j["label"], j["seed"]
                old = raw[label][[13, 37, 101].index(seed)]
                ref[f"{label}-{seed}"] = [
                    j["entities"],
                    j["relations"],
                    hashlib.sha256(old.tobytes()).hexdigest(),
                ]
        check(len(ref) == 42, "jobs")
        refs[block] = ref
    check(len(summary["records"]) == 8 and len(refs) == 4, "inventory")
    for n, sid in enumerate(("T01", "T02")):
        times = {21: [], 42: []}
        reference = None
        for idx, size in enumerate((21, 42, 42, 21)):
            r = summary["records"][4 * n + idx]
            name = f"trial-{sid}-{idx}.json"
            check(r["file"] == name and r["sha"] == sha(HERE / name), "file")
            artifacts[name] = r["sha"]
            t = read(HERE / name)
            check(
                t["size"] == size == r["size"]
                and t["sid"] == r["sid"] == sid
                and t["wall_s"] == r["seconds"] > 0,
                "timing",
            )
            check(len(t["parts"]) * size == 42, "concurrency")
            for part in t["parts"]:
                check(
                    part["models"] == size and part["cuda"]["windows"] == 80, "stream"
                )
                check(
                    len({w["pid"] for w in part["sampler"]}) == 3
                    and sum(w["pairs"] for w in part["sampler"]) == size,
                    "sampler",
                )
            out = t["results"]
            check(
                canonical(out) == t["output_hash"]
                and set(out) == {f"{sid}_degree_A_{i}" for i in (0, 1)},
                "output",
            )
            for block, row in out.items():
                check(
                    row["npz"] == m["artifacts"]["hashes"][block + ".npz"]
                    and set(row["weights"]) == set(refs[block]),
                    "arrays",
                )
                for k, v in row["weights"].items():
                    check([v["e"], v["r"], v["old"]] == refs[block][k], "reference")
                    check(
                        len(v["losses"]) == 40
                        and all(len(bytes.fromhex(x)) == 32 for x in v["losses"]),
                        "losses",
                    )
            if reference is None:
                reference = out
            check(reference == out, "repeat parity")
            times[size].append(t["wall_s"])
        report[sid] = dict(
            seconds=times,
            mean21=mean(times[21]),
            mean42=mean(times[42]),
            speedup=mean(times[21]) / mean(times[42]),
            hash=canonical(reference),
        )
    a = sum(x["mean21"] for x in report.values())
    b = sum(x["mean42"] for x in report.values())
    report["combined"] = dict(
        seconds21=a, seconds42=b, speedup=a / b, saved_pct=100 * (1 - b / a)
    )
    files = dict(
        experiment_id="gpu10-dev-400",
        protocol_version="v1-draft",
        git=summary["git"],
        inputs=dict(
            data_hash=h["inputs"]["data_hash"],
            snapshot_hash=canonical(plan["inputs"]),
            query_hash=canonical([]),
            entity_map_hash=canonical(
                {k: v["entity_map"] for k, v in plan["plans"].items()}
            ),
            relation_map_hash=canonical(
                {k: v["relation_map"] for k, v in plan["plans"].items()}
            ),
            config_hash=plan["config_hash"],
            source=plan["source"],
            registration=PIN,
        ),
        seed=None,
        training_seeds=[13, 37, 101],
        environment=h["inputs"]["environment"],
        hardware=dict(cpu="Intel Core i5-12450H", ram="16 GB", gpu="RTX 2050"),
        access=dict(
            state="dev", timestamp=summary["start"], actor_or_runner="gpu10.py"
        ),
        artifacts=dict(hashes=artifacts),
    )
    return report, files


if __name__ == "__main__":
    report, manifest = audit()
    print(json.dumps(report, indent=2))
    if sys.argv[1:] == ["--create"]:
        with (HERE / "comparison.json").open("x", encoding="utf8") as f:
            json.dump(report, f, indent=2)
        manifest["artifacts"]["hashes"]["comparison.json"] = sha(
            HERE / "comparison.json"
        )
        with (HERE / "manifest.json").open("x", encoding="utf8") as f:
            json.dump(manifest, f, indent=2)
    manifest["artifacts"]["hashes"]["comparison.json"] = sha(HERE / "comparison.json")
    check(
        canonical(read(HERE / "comparison.json")) == canonical(report)
        and read(HERE / "manifest.json") == manifest,
        "validation",
    )
