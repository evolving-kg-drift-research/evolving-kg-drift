"""Synthetic control-matching study only. No real outcomes or calibration inputs."""

from __future__ import annotations
import json
import sys
from pathlib import Path
from datetime import datetime, timezone
import platform
import subprocess

import numpy as np
from scipy.stats import t
from simulate import HERE, CONFIG, C, a, korn_graubard_wilson_ci, pivot, require

PLAN = HERE / "paired.json"
P = json.loads(PLAN.read_bytes())


def paired(
    rng: np.random.Generator, b: np.ndarray, sc: int, evaluation: bool, degree: bool
) -> tuple[np.ndarray, np.ndarray]:
    """Two separate noises and one nuisance source. Neither uses target ranks."""
    n = P["validation_blocks" if evaluation else "bank_blocks"]
    z = rng.standard_normal((2, n, len(b), 7))
    if sc >= 2:
        s = P["skew"]
        z = (np.exp(s * z) - np.exp(s * s / 2)) / np.sqrt(
            np.exp(s * s) * np.expm1(s * s)
        )
        w = P["common_loading"]
        shock = rng.standard_normal((n, 1, 7)) * w
        if sc >= 3 and evaluation:
            shock[:, :, 6] += P["stress_shift_sd"]
        z *= np.sqrt(1 - w * w)
        z[0] += shock
        z[1] += P["matched_loading"][sc] * shock
    if sc > 0:
        z *= (
            np.choose(b, [1.0, 1.25, 0.65])[None, None, :, None]
            * (1 + 0.3 * np.sin(np.arange(len(b))))[None, None, :, None]
        )
    z *= 0.18 if degree else 0.13
    z += rng.normal(-3, 0.3, size=(2, 1, len(b), 1))
    return pivot(z[0] - z[1]), pivot(z[0])


def main(out: Path) -> None:
    require(not out.exists(), "fresh output")
    rows = []
    blocks = []
    for sc, name in enumerate(P["scenarios"]):
        for run in range(P["simulations"]):
            for size, counts in enumerate(C["sizes"]):
                b = np.repeat([0, 1, 2], counts)
                for fam, family in enumerate(C["families"]):
                    for rep, replica in enumerate(C["replicas"]):
                        bank, ev = [
                            paired(
                                np.random.default_rng(
                                    np.random.SeedSequence(
                                        [P["seed"], sc, run, size, fam, rep, phase]
                                    )
                                ),
                                b,
                                sc,
                                bool(phase),
                                bool(fam),
                            )
                            for phase in range(2)
                        ]
                        for arm in P["arms"]:
                            index = int(arm == "unpaired_bank")
                            for k, n in enumerate(counts):
                                values = bank[index][:, b == k].flatten()
                                idx = (95 * (len(values) + 1) + 99) // 100 - 1
                                q = (
                                    t.ppf(0.95, 5)
                                    if arm == "paired_t"
                                    else np.partition(values, idx)[idx]
                                )
                                hits = (ev[index][:, b == k] > q).sum(1)
                                res = korn_graubard_wilson_ci(
                                    hits[None, :, None] / n, np.array([n])
                                )
                                key = dict(
                                    scenario=name,
                                    run=run,
                                    method=arm,
                                    group=f"S{size + 1}/{family}/{replica}",
                                    bucket=k,
                                )
                                rows.append(
                                    dict(
                                        **key,
                                        critical=q,
                                        estimate=hits.mean() / n,
                                        lo=res["left"].item(),
                                        hi=res["right"].item(),
                                        status="INSIDE"
                                        if res["inside"].item()
                                        else "CLEAR_FAIL"
                                        if res["outside"].item()
                                        else "INCONCLUSIVE",
                                    )
                                )
                                blocks.append(
                                    dict(**key, n=n, hits=" ".join(map(str, hits)))
                                )
        print(name, flush=True)
    a.save(out, dict(cells=rows, counts=blocks))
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
            scipy=sys.modules["scipy"].__version__,
        ),
        hardware=dict(cpu=platform.processor(), ram=None),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="paired.py",
        ),
        artifacts=dict(hashes={f.name: a.digest(f) for f in sorted(out.iterdir())}),
    )
    (out / "manifest.json").write_text(json.dumps(doc, indent=2), encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
