"""Prospective synthetic study only. No input from measured outcomes."""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
from source import a, require

sys.path.insert(0, "research_notes/M2-B5-20261213/measurement/step3")
import methods as m  # noqa: E402


def main(out: Path) -> None:
    require(not out.exists(), "fresh directory")
    cfg = dict(
        seed=20261220,
        simulations=20000,
        p=0.05,
        icc=[0, 0.025, 0.1, 0.2],
        sizes=[13, 23, 33, 60, 250, 516],
        blocks=[16, 48, 96],
        band=[0.02, 0.09],
    )
    rng = np.random.default_rng(cfg["seed"])
    rows = []
    for n in cfg["sizes"]:
        for rho in cfg["icc"]:
            p = cfg["p"]
            x = (
                np.full((cfg["simulations"], 96, 1), p)
                if not rho
                else rng.beta(
                    p * (1 / rho - 1),
                    (1 - p) * (1 / rho - 1),
                    (cfg["simulations"], 96, 1),
                )
            )
            v = rng.binomial(n, x) / n
            for blocks in cfg["blocks"]:
                res = m.korn_graubard_wilson_ci(v[:, :blocks], np.array([n]))
                total = blocks * n
                t = m.T975[blocks - 1]
                low = int(np.ceil(0.02 * total + t * np.sqrt(total * 0.02 * 0.98)))
                high = int(np.floor(0.09 * total - t * np.sqrt(total * 0.09 * 0.91)))
                hits = np.rint(v[:, :blocks].sum(1) * n).astype(int)
                require(
                    not (res["inside"] & ((hits < low) | (hits > high))).any(),
                    "Wilson necessary bound",
                )
                inside = res["inside"].mean()
                rows.append(
                    dict(
                        ids=n,
                        icc=rho,
                        blocks=blocks,
                        necessary_hits_min=low,
                        necessary_hits_max=high,
                        inside=inside,
                        mc_se=np.sqrt(inside * (1 - inside) / len(x)),
                        clear_fail=res["outside"].mean(),
                    )
                )
                if n == 13:
                    print(rows[-1], flush=True)
    a.save(out, {"precision": rows})
    digest = a.digest
    h = a.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()
    doc = dict(
        experiment_id=out.name,
        protocol_version="v1-draft",
        config=cfg,
        seed=cfg["seed"],
        git=dict(
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--short"])),
        ),
        inputs=dict(
            snapshot_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            query_hash=None,
            config_hash=h,
            data_hash=h,
            files={
                str(Path(f).resolve().relative_to(Path.cwd()).as_posix()): digest(
                    Path(f)
                )
                for f in (__file__, m.__file__, a.__file__)
            },
        ),
        environment=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
        ),
        hardware=dict(cpu=platform.processor(), ram=None),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="precision.py",
        ),
        artifacts=dict(hashes={"precision.csv": digest(out / "precision.csv")}),
    )
    (out / "manifest.json").write_text(json.dumps(doc, indent=2), encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
