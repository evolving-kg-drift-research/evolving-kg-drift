"""A distinct synthetic study using an independent pilot of the evaluation process."""

from __future__ import annotations
import json
import platform
import sys
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from simulate import CONFIG, C, HERE, a, draw, pivot, require, korn_graubard_wilson_ci

PLAN = HERE / "pilot.json"
P = json.loads(PLAN.read_bytes())


def experiment(out: Path) -> None:
    require(not out.exists(), "fresh directory")
    cells = []
    blocks = []
    for sc, name in enumerate(P["scenarios"]):
        scenario = "shift_stress" if name == "new_shift" else name
        for run in range(P["replications"]):
            for size, counts in enumerate(C["sizes"]):
                b = np.repeat([0, 1, 2], counts)
                d = np.concatenate(
                    [
                        np.resize(np.arange(lo, hi), n)
                        for lo, hi, n in zip([1, 3, 6], [3, 6, 24], counts)
                    ]
                )
                x = np.log1p(d)
                for fam, family in enumerate(C["families"]):
                    for rep, replica in enumerate(C["replicas"]):

                        def sample(phase: int) -> np.ndarray:
                            rng = np.random.default_rng(
                                np.random.SeedSequence(
                                    [P["seed"], sc, run, size, fam, rep, phase]
                                )
                            )
                            shock = phase == 2 or (phase == 1 and name != "new_shift")
                            return pivot(
                                draw(
                                    rng,
                                    P[
                                        "validation_blocks"
                                        if phase == 2
                                        else "bank_blocks"
                                    ],
                                    x,
                                    b,
                                    scenario,
                                    bool(fam),
                                    shock,
                                )
                            )

                        cuts = {}
                        for phase, arm in enumerate(("baseline", "role_matched")):
                            z = sample(phase)
                            for k in range(3):
                                v = np.sort(z[:, b == k].ravel())
                                cuts[arm, k] = v[(95 * (len(v) + 1) + 99) // 100 - 1]
                        ev = sample(2)
                        for (arm, k), q in cuts.items():
                            n = counts[k]
                            hits = (ev[:, b == k] > q).sum(1)
                            ci = korn_graubard_wilson_ci(
                                hits[None, :, None] / n, np.array([n])
                            )
                            key = dict(
                                scenario=name,
                                run=run,
                                method=arm,
                                group=f"S{size + 1}/{family}/{replica}",
                                bucket=k,
                            )
                            status = (
                                "INSIDE"
                                if ci["inside"].item()
                                else "CLEAR_FAIL"
                                if ci["outside"].item()
                                else "INCONCLUSIVE"
                            )
                            cells.append(
                                dict(
                                    **key,
                                    critical=q,
                                    estimate=hits.mean() / n,
                                    lo=ci["left"].item(),
                                    hi=ci["right"].item(),
                                    status=status,
                                )
                            )
                            blocks.append(
                                dict(**key, n=n, hits=" ".join(map(str, hits)))
                            )
        print(name, flush=True)
    a.save(out, dict(cells=cells, counts=blocks))
    files = [
        PLAN,
        Path(__file__),
        HERE / "simulate.py",
        CONFIG,
        Path(a.__file__),
        Path("research_notes/M2-B5-20261213/measurement/step3/methods.py"),
    ]
    h = a.sha256(json.dumps([P, C], sort_keys=True).encode()).hexdigest()
    doc = dict(
        experiment_id=out.name,
        protocol_version="v1-draft",
        seed=P["seed"],
        config=P,
        git=dict(
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--short"])),
        ),
        inputs=dict(
            data_hash=h,
            config_hash=h,
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            files={
                p.resolve().relative_to(Path.cwd()).as_posix(): a.digest(p)
                for p in files
            },
        ),
        environment=dict(
            os=platform.platform(),
            python=platform.python_version(),
            numpy=np.__version__,
        ),
        hardware=dict(cpu=platform.processor(), ram=None),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="pilot.py",
        ),
        artifacts=dict(hashes={f.name: a.digest(f) for f in sorted(out.iterdir())}),
    )
    (out / "manifest.json").write_text(json.dumps(doc, indent=2), encoding="utf8")


if __name__ == "__main__":
    experiment(Path(sys.argv[1]))
