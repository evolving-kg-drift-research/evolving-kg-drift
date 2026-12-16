"""Exploratory sensitivity after the main planning simulation. No change to D6."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import simulate as s


def run(out: Path) -> None:
    parent = s.ROOT/"outputs/m2_b51a_20261213"
    m = json.loads((parent/"manifest.json").read_bytes())
    assert all(s.sha256_file(s.ROOT/name) == digest for name, digest in m["code"].items())
    design = dict(seed=5131205, screen=16, decision=48, icc=.05, rates=[.05, .015, .10, .12],
                  replications=10000, hubs=s.P["development_hubs"])
    rows = []
    for pair in range(3):
        for k, rate in enumerate(design["rates"]):
            if pair and not k:
                continue
            p = np.full(3, .05)
            p[pair] = rate
            for stage in ("screen", "decision"):
                n = design[stage]
                rng = np.random.default_rng([design["seed"], pair, k, n])
                a = 1/design["icc"]-1
                z = rng.beta(p*a, (1-p)*a, size=(design["replications"], n, 3))
                x = rng.binomial(design["hubs"], z)/design["hubs"]
                ci = s.interval(np.concatenate([x, x.mean(axis=2, keepdims=True)], axis=2))
                if stage == "screen":
                    keep = ~ci["outside"].any(axis=1)
            strict = ci["inside"][:, :3].all(axis=1)
            supported = ci["point"] & ci["valid"]
            one = supported[:, 0] & ci["inside"][:, 1:].all(axis=1)
            two = supported[:, :2].all(axis=1) & ci["inside"][:, 2:].all(axis=1)
            rows.append(dict(T01=p[0], T02=p[1], T05=p[2], screened=(~keep).mean(),
                             strict=(keep & strict).mean(), point_T01=(keep & one).mean(),
                             point_T01_T02=(keep & two).mean(),
                             undecided_strict=(keep & ~strict & supported[:, :3].all(axis=1)).mean()))
    out.mkdir(parents=True, exist_ok=False)
    path = out/"stress.csv"
    s.write(path, rows)
    commit, dirty = s.get_git_info(s.ROOT)
    m.update(experiment_id=out.name, seed=design["seed"], config=design, scope=__doc__,
             git=dict(commit=commit, dirty_state=dirty), artifacts=dict(hashes={path.name: s.sha256_file(path)}),
             access=dict(state="dev", actor_or_runner=Path(__file__).name, timestamp=s.utc_now_iso()))
    m["inputs"].update(config_hash=s.sha256_json(design), data_hash=s.sha256_file(parent/"manifest.json"))
    m["code"][Path(__file__).resolve().relative_to(s.ROOT).as_posix()] = s.sha256_file(Path(__file__))
    with (out/"manifest.json").open("x") as f:
        json.dump(m, f, indent=2)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
