"""Independent synthetic design stress test. Never reads KG data."""

from __future__ import annotations
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import t
from source import HERE, a, require
from models import fit_eb_log_calibration
from methods import korn_graubard_wilson_ci

CONFIG = HERE / "simulation.json"
C = json.loads(CONFIG.read_bytes())


def draw(
    rng: np.random.Generator,
    count: int,
    x: np.ndarray,
    b: np.ndarray,
    scenario: str,
    degree: bool,
    stress: bool,
) -> np.ndarray:
    """Seven independent pairs per block with an optional common factor in each pair."""
    scale = 0.13 if not degree else 0.18
    loc = -3 + 0.16 * x + 0.28 * np.sin(2 * x) + 0.12 * np.cos(np.arange(len(x)))
    sd = scale * np.ones_like(x)
    if scenario != "normal":
        sd *= np.choose(b, [1.0, 1.25, 0.65]) * (1 + 0.3 * np.sin(np.arange(len(x))))
    eps = rng.standard_normal((count, len(x), 7))
    if scenario in ("skew_common", "shift_stress"):
        c = C["skew"]
        eps = (np.exp(c * eps) - np.exp(c * c / 2)) / np.sqrt(
            np.exp(c * c) * np.expm1(c * c)
        )
        w = C["common_loading"]
        eps = np.sqrt(1 - w * w) * eps + w * rng.standard_normal((count, 1, 7))
    if scenario == "shift_stress" and stress:
        eps[:, :, 6] -= C["shift_sd"]
    return loc[None, :, None] + sd[None, :, None] * eps


def pivot(y: np.ndarray) -> np.ndarray:
    cal = y[:, :, :6]
    s = cal.std(axis=2, ddof=1) * np.sqrt(7 / 6)
    require(bool(np.isfinite(y).all() and (s > 0).all()), "invalid pivot")
    return (y[:, :, 6] - cal.mean(axis=2)) / s


def simulation(out: Path) -> None:
    require(not out.exists(), "new output required")
    rows = []
    blocks = []
    for sc, scenario in enumerate(C["scenarios"]):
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
                    group = f"S{size + 1}/{family}/{replica}"

                    def sample(phase: int, n: int) -> np.ndarray:
                        rng = np.random.default_rng(
                            np.random.SeedSequence(
                                [C["seed"], sc, size, fam, rep, phase]
                            )
                        )
                        return draw(rng, n, x, b, scenario, bool(fam), phase != 0)

                    z = pivot(sample(0, C["bank_blocks"]))
                    q = np.empty(len(x))
                    for k in range(3):
                        v = np.sort(z[:, b == k].ravel())
                        q[b == k] = v[(95 * (len(v) + 1) + 99) // 100 - 1]
                    for phase, label in enumerate(("development", "validation"), 1):
                        n = C[label + "_blocks"]
                        y = sample(phase, n)
                        r = pivot(y)
                        threshold = np.stack(
                            [
                                fit_eb_log_calibration(
                                    block[:, :6],
                                    x,
                                    var_mode="pooled",
                                    quantile_mode="loo_empirical",
                                )["q95_log"]
                                for block in y
                            ]
                        )
                        for method, flags in (
                            ("student", r > t.ppf(0.95, 5)),
                            ("bank", r > q),
                            ("EB", y[:, :, 6] > threshold),
                        ):
                            hits = np.stack(
                                [flags[:, b == k].sum(1) for k in range(3)], axis=1
                            )
                            rates = hits / np.array(counts)
                            ci = korn_graubard_wilson_ci(
                                rates[None, :, :], np.array(counts)
                            )
                            for k in range(3):
                                key = dict(
                                    scenario=scenario,
                                    group=group,
                                    phase=label,
                                    method=method,
                                    bucket=k,
                                )
                                rows.append(
                                    dict(
                                        **key,
                                        estimate=rates[:, k].mean(),
                                        lo=ci["left"][0, k],
                                        hi=ci["right"][0, k],
                                        status="INSIDE"
                                        if ci["inside"][0, k]
                                        else "CLEAR_FAIL"
                                        if ci["outside"][0, k]
                                        else "INCONCLUSIVE",
                                        bank_critical=q[b == k][0]
                                        if method == "bank"
                                        else None,
                                    )
                                )
                                for i in range(n):
                                    blocks.append(
                                        dict(
                                            **key, block=i, hits=hits[i, k], n=counts[k]
                                        )
                                    )
        print(scenario, flush=True)
    a.save(out, dict(cells=rows, blocks=blocks))
    h = a.digest(CONFIG)
    paths = [
        CONFIG,
        Path(__file__),
        HERE / "source.py",
        HERE / "models.py",
        Path(a.__file__),
        Path("research_notes/M2-B5-20261213/measurement/step3/methods.py"),
    ]
    doc = dict(
        experiment_id=out.name,
        protocol_version="v1-draft",
        seed=C["seed"],
        config=C,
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
                for p in paths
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
            actor_or_runner="simulate.py",
        ),
        artifacts=dict(hashes={f.name: a.digest(f) for f in sorted(out.iterdir())}),
    )
    (out / "manifest.json").write_text(json.dumps(doc, indent=2), encoding="utf8")


if __name__ == "__main__":
    simulation(Path(sys.argv[1]))
