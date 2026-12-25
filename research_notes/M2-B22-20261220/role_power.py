"""Synthetic design sensitivity. No KG data, scores, or outcome-based parameter fit."""

from __future__ import annotations
import csv
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

CFG = dict(
    seed=202612202,
    draws=100000,
    alpha=0.05,
    blocks=[16, 48],
    correlations=[0.0, 0.5, 0.9],
    strengths=[0.25, 0.5, 1.0],
    scenarios=["none", "one", "all", "A_only", "reversal"],
    metrics=6,
    contexts=4,
    replicas=2,
    pairs=7,
)


def statistics(z: np.ndarray, rho: float) -> tuple[np.ndarray, np.ndarray]:
    """Input: simulated study x context x replica x endpoint."""
    agree = (z[:, :, 0] * z[:, :, 1] > 0).sum((1, 2))
    avg = z.mean(3) / np.sqrt((1 + 5 * rho) / 6)
    replicated = np.maximum(
        np.minimum(avg[:, :, 0], avg[:, :, 1]), np.minimum(-avg[:, :, 0], -avg[:, :, 1])
    )
    return agree, replicated.max(1)


def study(
    rho: float, seed: list[int], blocks: int, scenario: str, shift: float
) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(np.random.SeedSequence(seed))
    # Normal sample means after differencing one position vs six others.
    z = rng.normal(size=(CFG["draws"], 4, 2, 6)) * np.sqrt(1 - rho)
    z += rng.normal(size=(CFG["draws"], 4, 2, 1)) * np.sqrt(rho)
    mu = shift * np.sqrt(blocks * 6 / 7)
    if scenario == "all":
        z += mu
    elif scenario == "one":
        z[:, 0] += mu
    elif scenario == "A_only":
        z[:, 0, 0] += mu
    elif scenario == "reversal":
        z[:, 0, 0] += mu
        z[:, 0, 1] -= mu
    elif scenario != "none":
        raise ValueError(scenario)
    return statistics(z, rho)


def rate(null: np.ndarray, x: np.ndarray) -> float:
    # Conservative upper tail, with ties and the Monte Carlo +1 correction.
    p = (len(null) + 1 - np.searchsorted(null, x, side="left")) / (len(null) + 1)
    return float(np.mean(p <= CFG["alpha"]))


def main(out: Path) -> None:
    if out.exists():
        raise FileExistsError(out)
    rows = []
    for idx, rho in enumerate(CFG["correlations"]):
        reference = [
            np.sort(v) for v in study(rho, [CFG["seed"], idx, 0], 16, "none", 0)
        ]
        for m in CFG["blocks"]:
            for j, scenario in enumerate(CFG["scenarios"]):
                for k, strength in enumerate(
                    [0.0] if scenario == "none" else CFG["strengths"]
                ):
                    tests = study(
                        rho, [CFG["seed"], idx, 1, m, j, k], m, scenario, strength
                    )
                    for method, x, null in zip(("signs", "max_min"), tests, reference):
                        r = rate(null, x)
                        rows.append(
                            dict(
                                rho=rho,
                                blocks=m,
                                pattern=scenario,
                                shift=strength,
                                method=method,
                                rejection=r,
                                mc_se=np.sqrt(r * (1 - r) / len(x)),
                            )
                        )
    out.mkdir(parents=True, exist_ok=False)
    dest = out / "power.csv"
    with dest.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    h = hashlib.sha256(json.dumps(CFG, sort_keys=True).encode()).hexdigest()
    src = Path(__file__).resolve().relative_to(Path.cwd())
    manifest = dict(
        experiment_id=out.name,
        protocol_version="v1-draft",
        seed=CFG["seed"],
        config=CFG,
        git=dict(
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--short"])),
        ),
        inputs=dict(
            config_hash=h,
            data_hash=h,
            entity_map_hash=None,
            relation_map_hash=None,
            query_hash=None,
            snapshot_hash=None,
            files={src.as_posix(): hashlib.sha256(src.read_bytes()).hexdigest()},
        ),
        environment=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
        ),
        hardware=dict(cpu=platform.processor(), ram=None),
        artifacts=dict(
            hashes={dest.name: hashlib.sha256(dest.read_bytes()).hexdigest()}
        ),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner=src.name,
        ),
    )
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(len(rows), "synthetic results")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
