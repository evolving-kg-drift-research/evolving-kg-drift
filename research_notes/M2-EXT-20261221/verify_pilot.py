"""Independent archive audit. Replay selected E2 models using the scalar sampler and Numba CPU."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np

from backend import schedule, train
from execute import PILOT, binding, catalog, finish, now, sources, validate_manifest
from external import OUT, a, controls, dump, require, sha
from prepare import load


def audit(folder: Path, result: Path, pin: str) -> None:
    result.mkdir()
    validate_manifest(folder)
    reg = json.loads((folder / "registration.json").read_bytes())
    require(
        reg["stage"] == "E2" and sha(folder / "registration.json") == pin, "E2 only"
    )
    require(reg["config"]["code"] == sources(), "source drift")
    data = catalog()
    rows = []
    n_models = n_slots = 0
    for ds in PILOT:
        base = load(OUT / "e1", ds, data["snapshots"][ds])
        domain = f"ext-v1|E2|{ds}"
        if ds.endswith("_S5"):
            cases = [("size", "size", base, 36)]
        else:
            g, meta = controls(base, domain, 0)
            require(
                all(len(info["targets"]) == 12 for info in meta.values()), "coverage"
            )
            cases = [
                ("00_base", "base", base, 12),
                ("00_growth", "random", g["random"], 24),
            ]
        for label, arm, graph, n in cases:
            start = time.perf_counter()
            digests = []
            recs = []
            for t in (0, 1):
                dest = folder / f"{ds}-{label}-{t}"
                path = dest.with_suffix(".npz")
                rec = json.loads(dest.with_suffix(".receipt").read_bytes())
                check = json.loads(dest.with_suffix(".json").read_bytes())
                require(
                    check["binding"] == binding(pin, ds, label, t)
                    and check["sha256"] == sha(path)
                    and sha(dest.with_suffix(".json")) == rec["checkpoint"],
                    "receipt",
                )
                digests.append(check["sha256"])
                recs.append([h for row in rec["stats"] for h in row["schedules"]])
                require(len(recs[-1]) == n and len(set(recs[-1])) == n, "RNG collision")
                steps = sum(
                    s["models"] * s["epochs"] * s["edges"] for s in rec["stats"]
                )
                require(steps == 20 * n * len(graph["triples"]), "step count")
                n_models += n
                n_slots += steps
            require(
                digests[0] == digests[1] and recs[0] == recs[1],
                "file or schedule mismatch",
            )
            # First model uses seed 13, block zero. Independently map IDs and replay all 20 epochs.
            ids = sorted(graph["entities"])
            labels = sorted(graph["relations"])
            eid = {v: i for i, v in enumerate(ids)}
            rid = {v: i for i, v in enumerate(labels)}
            triples = [(eid[h], rid[r], eid[t]) for h, r, t in sorted(graph["triples"])]
            rng_domain = f"{domain}|0|{arm}"
            e = np.array([[a._id_vector(13, rng_domain, "entity", v) for v in ids]])
            r = np.array(
                [[a._id_vector(13, rng_domain, "relation", v) for v in labels]]
            )
            slots = schedule(
                triples,
                len(ids),
                20,
                a.SplitStream(13, rng_domain, list(range(len(ids)))),
            )
            require(
                hashlib.sha256(slots).hexdigest() == recs[0][0], "CPU schedule mismatch"
            )
            cpu = train(e, r, slots[None], backend="numba")
            with np.load(path, allow_pickle=False) as archive:
                for name, table in zip(("e_0", "r_0", "loss_0"), cpu, strict=True):
                    require(
                        archive[name].tobytes() == table[0].tobytes(),
                        f"{label} CPU mismatch {name}",
                    )
            rows.append(
                dict(
                    dataset=ds,
                    label=label,
                    sha256=digests[0],
                    seed=13,
                    edges=len(triples),
                    epochs=20,
                    seconds=time.perf_counter() - start,
                )
            )
            print(ds, label, "bit exact", round(rows[-1]["seconds"], 2), flush=True)
    require(n_models == 360 and len(rows) == 8, "unexpected inventory")
    dump(result / "audit.json", dict(models=n_models, slots=n_slots, cpu_checks=rows))
    reg.update(
        experiment_id=result.name,
        access=dict(state="dev", timestamp=now(), actor_or_runner="verify_pilot.py"),
        audit=dict(
            parent=sha(folder / "manifest.json"),
            code=sha(Path(__file__)),
            reference=sha(
                Path(__file__).resolve().parents[1] / "M2-GPU12-20261220/backend.py"
            ),
        ),
    )
    finish(result, reg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("result")
    parser.add_argument("pin")
    args = parser.parse_args()
    require(args.run.isidentifier() and args.result.isidentifier(), "run names")
    audit(OUT / args.run, OUT / args.result, args.pin)
